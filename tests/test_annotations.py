"""Annotations on any object (annotations.py): identity across revisions, aliases between the
representations of one object, history, visibility, orphans, HTTP API."""

import json
import os
import urllib.request

import pytest

from electra_backend import annotations as A
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.importer import import_qet_file
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "qet_features.qet")
S1 = "{s1-0000-0000-0000-000000000001}"
ME = {"name": "Thierry", "email": "thierry@example.com"}


@pytest.fixture
def rig():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, FIXTURE)
    yield store, pipeline, pid
    store.close()


def _run(pipeline, pid, tool, params):
    r = pipeline.execute(pid, tool, params)
    if r.get("status") == "pending_approval":
        r = pipeline.commit_change(pid, r["command_id"])
    assert r["ok"], r["errors"]
    return r


def test_annotate_a_device_history_and_status(rig):
    store, pipeline, pid = rig
    a = A.create(store, {"project_id": pid, "target": f"device:{S1}", "type": "issue", "body": "Calibre à vérifier",
                         "author": ME, "assignee": "bureau d'études", "due_date": "2000-01-01"})
    assert a["resolved"]["label"] == "S1" and a["open"] and not a["orphan"] and a["overdue"]
    assert a["context"] == {}
    # the device is renamed: same uuid, same annotation, label of today, flagged "modified since"
    _run(pipeline, pid, "rename_reference", {"device_id": S1, "new_designation": "S9"})
    got = A.get(store, a["id"])
    assert got["resolved"]["label"] == "S9" and got["modified_since"] is True
    A.update(store, a["id"], {"status": "resolved", "author": ME})
    A.reply(store, a["id"], {"body": "Corrigé en 16 A", "author": {"name": "Bob"}, "status": "closed"})
    got = A.get(store, a["id"])
    kinds = [e["kind"] for e in got["events"]]
    assert kinds == ["created", "status", "reply", "status"] and got["status"] == "closed"
    assert got["replies"][0]["body"] == "Corrigé en 16 A"
    with pytest.raises(ApiError):
        A.update(store, a["id"], {"status": "nope"})


def test_folio_annotation_follows_renumbering_and_goes_with_its_folio(rig):
    store, pipeline, pid = rig
    a = A.create(store, {"project_id": pid, "target": "folio:2", "body": "Folio à revoir"})
    _run(pipeline, pid, "create_diagram", {"title": "Garde", "position": 0})
    assert [x["target"] for x in A.list_annotations(store, {"project_id": pid})["annotations"]] == ["folio:3"]
    _run(pipeline, pid, "move_diagram", {"diagram_id": "3", "position": 0})
    one = A.list_annotations(store, {"project_id": pid})["annotations"][0]
    assert one["target"] == "folio:1" and one["resolved"]["folio_title"] == a["resolved"]["folio_title"]
    _run(pipeline, pid, "delete_diagram", {"diagram_id": "1"})
    assert A.list_annotations(store, {"project_id": pid})["annotations"] == []  # deleted with its folio
    kinds = [r[0] for r in store.conn.execute("SELECT kind FROM annotation_events WHERE annotation_id=? ORDER BY id", (a["id"],))]
    assert kinds[-1] == "object_deleted"  # kept in the history


def test_no_orphan_annotations_deleted_with_their_object_and_back_on_undo(rig):
    store, pipeline, pid = rig
    from electra_backend import insight3d

    a = A.create(store, {"project_id": pid, "target": f"device:{S1}", "body": "Sur S1"})
    _run(pipeline, pid, "delete_device", {"device_id": S1, "cascade": True})
    assert A.list_annotations(store, {"project_id": pid})["annotations"] == []
    assert A.summary(store, pid)["totals"]["total"] == 0
    with pytest.raises(ApiError):
        A.get(store, a["id"])
    assert pipeline.undo(pid)["ok"]  # the device comes back: so does its annotation
    assert [x["id"] for x in A.list_annotations(store, {"project_id": pid})["annotations"]] == [a["id"]]
    # objects deleted outside the schematic: a 3D model (and its objects), a part, a management item
    data = open(os.path.join(HERE, "fixtures", "atelier_demo.glb"), "rb").read()
    m = store.add_insight_model("a.glb", data, insight3d.analyse_glb(data), pid)
    A.create(store, {"project_id": pid, "target": f"node:{m['id']}#2", "body": "armoire"})
    store.delete_insight_model(m["id"])
    assert all(x["target_kind"] != "node" for x in A.list_annotations(store, {"project_id": pid})["annotations"])
    from electra_backend import manage as G

    it = G.add_item(store, pid, "task", {"title": "Câbler"})
    A.create(store, {"project_id": pid, "target": f"item:{it['id']}", "body": "x"})
    G.delete_item(store, it["id"])
    assert all(x["target_kind"] != "item" for x in A.list_annotations(store, {"project_id": pid})["annotations"])


def test_function_by_code_keeps_its_identity_and_aliases(rig):
    store, _, pid = rig
    a = A.create(store, {"project_id": pid, "target": "function:=A1", "body": "Fonction critique"})
    assert a["target"].startswith("function:fl_") and a["resolved"]["label"].startswith("=A1")
    fid = a["target_id"]
    # renamed in the warehouse record: same id, same annotation
    store.update_fl_node(fid, {"code": "=B7"})
    assert A.get(store, a["id"])["resolved"]["label"].startswith("=B7")
    # explicit link: the device S1 is the same object as the function (for the test)
    A.link(store, {"project_id": pid, "a": f"device:{S1}", "b": f"function:{fid}"})
    on_dev = A.list_annotations(store, {"project_id": pid, "target": f"device:{S1}"})["annotations"]
    assert [x["id"] for x in on_dev] == [a["id"]] and on_dev[0]["via"]
    s = A.summary(store, pid)["by_ref"]
    assert s[f"device:{S1}"]["via"] == 1 and s[f"function:{fid}"]["open"] == 1
    # merged into another record on delete: the annotation follows
    other = store.insert_fl_node(pid, "plant", {"code": "=C1"})
    store.merge_fl_node(store.get_fl_node(pid, "plant", "", "=B7"), "", "=C1")
    assert A.get(store, a["id"])["target_id"] == other["id"]


def test_private_visibility_text_search_and_delete(rig):
    store, _, pid = rig
    A.create(store, {"project_id": pid, "target": f"project:{pid}", "body": "Note privée", "visibility": "private", "author": ME})
    pub = A.create(store, {"project_id": pid, "target": f"project:{pid}", "type": "question", "body": "Qui valide ?"})
    assert len(A.list_annotations(store, {"project_id": pid})["annotations"]) == 1
    assert len(A.list_annotations(store, {"project_id": pid, "viewer": ME["email"]})["annotations"]) == 2
    assert [x["id"] for x in A.list_annotations(store, {"project_id": pid, "q": "valide"})["annotations"]] == [pub["id"]]
    A.delete(store, pub["id"], ME)
    assert A.list_annotations(store, {"project_id": pid})["annotations"] == []
    with pytest.raises(ApiError):
        A.get(store, pub["id"])
    with pytest.raises(ApiError):
        A.create(store, {"project_id": pid, "target": "device:{nope}", "body": "x"})
    with pytest.raises(ApiError):
        A.create(store, {"project_id": pid, "target": f"device:{S1}", "body": "  "})


def test_purge_removes_a_projects_annotations(rig):
    store, _, pid = rig
    A.create(store, {"project_id": pid, "target": f"device:{S1}", "body": "x"})
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.conn.execute("SELECT COUNT(*) FROM annotations").fetchone()[0] == 0


def test_annotations_http_api(rig):
    store, _, pid = rig
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None):
        req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    try:
        st, out = call("POST", "/annotations", {"project_id": pid, "target": f"device:{S1}", "body": "API", "type": "action", "author": ME})
        assert st == 200
        aid = out["annotation"]["id"]
        st, out = call("GET", f"/annotations?project_id={pid}&status=open")
        assert st == 200 and out["totals"] == {"total": 1, "open": 1, "overdue": 0}
        st, out = call("GET", f"/annotations/summary?project_id={pid}")
        assert out["by_ref"][f"device:{S1}"]["type"] == "action"
        st, out = call("POST", f"/annotations/{aid}/replies", {"body": "Fait", "status": "resolved"})
        assert st == 200 and out["annotation"]["status"] == "resolved"
        st, out = call("GET", f"/objects/resolve?project_id={pid}&ref=device:{S1}")
        assert st == 200 and out["object"]["views"][0]["module"] == "design"
        st, out = call("POST", "/annotations", {"project_id": pid, "target": "bogus:1", "body": "x"})
        assert st == 400
        st, out = call("DELETE", f"/annotations/{aid}", {})
        assert st == 200
        st, out = call("GET", f"/annotations/{aid}")
        assert st == 404
        st, _ = call("GET", "/annotations.js")
    except json.JSONDecodeError:
        pass  # /annotations.js is served as text
    finally:
        httpd.shutdown()


# ---------------------------------------------------------------- lot 2: aggregation, counters, inbox, tasks


def test_sub_objects_counters_and_codes(rig):
    store, _, pid = rig
    A.create(store, {"project_id": pid, "target": f"device:{S1}", "body": "sur S1"})
    A.create(store, {"project_id": pid, "target": "folio:1", "body": "sur le folio"})
    A.create(store, {"project_id": pid, "target": "location:+CAB1", "type": "question", "body": "place ?"})
    within = lambda ref: {x["target_kind"] for x in A.list_annotations(store, {"project_id": pid, "within": ref})["annotations"]}
    assert within("folio:1") == {"device", "folio"}
    assert within("location:+CAB1") == {"device", "location"}  # S1 is mounted in +CAB1 (folio title block)
    assert within(f"project:{pid}") == {"device", "folio", "location"}
    s = A.summary(store, pid)
    assert s["by_folio"]["1"]["total"] == 2 and s["by_code"]["location:+CAB1"]["type"] == "question"
    assert A.project_counts(store)[pid]["open"] == 3


def test_inbox_assignment_reply_mention(rig):
    store, _, pid = rig
    me = {"name": "Thierry Olives", "email": "thierry@etap.com"}
    a = A.create(store, {"project_id": pid, "target": f"device:{S1}", "body": "Pour toi", "assignee": "thierry@etap.com", "author": {"name": "Bob"}})
    mine = A.create(store, {"project_id": pid, "target": "folio:1", "body": "Ma question", "author": me})
    A.reply(store, mine["id"], {"body": "Réponse", "author": {"name": "Bob"}})
    A.create(store, {"project_id": pid, "target": "folio:2", "body": "Avis de @thierry ?", "author": {"name": "Ann"}})
    A.reply(store, mine["id"], {"body": "moi-même", "author": me})  # my own action: not in my inbox
    kinds = sorted(i["kind"] for i in A.inbox(store, me["email"], me["name"])["items"])
    assert kinds == ["assigned", "mention", "reply"]
    later = A.inbox(store, me["email"], me["name"], since=A._now() + 1)
    assert later["items"] == []
    assert a["id"]


def test_action_becomes_a_manage_task(rig):
    store, _, pid = rig
    from electra_backend import manage as G

    a = A.create(store, {"project_id": pid, "target": f"device:{S1}", "type": "action", "body": "Remplacer le bouton",
                         "assignee": "atelier", "due_date": "2030-01-15"})
    out = A.to_task(store, a["id"], {"author": ME})
    assert out["item"]["kind"] == "task" and out["item"]["due_date"] == "2030-01-15" and out["item"]["assignee"] == "atelier"
    assert out["annotation"]["status"] == "in_progress" and out["annotation"]["tasks"][0]["id"] == out["item"]["id"]
    assert G.project_indicators(store, pid)["annotations"]["open"] == 1


# ---------------------------------------------------------------- lot 3: assistant, BCF, report


def test_assistant_reads_and_proposes_but_never_closes(rig):
    store, _, pid = rig
    from electra_backend.assistant.agent import Assistant
    from electra_backend.assistant.offline import OfflinePlanner

    ai = Assistant(store, backend=OfflinePlanner())
    s = ai.open_session(pid)
    r = ai.send(s["id"], "Ajoute une réserve sur K1 : le calibre du contacteur est à confirmer")
    assert [p["kind"] for p in r["proposals"]] == ["annotations"]
    assert A.list_annotations(store, {"project_id": pid})["annotations"] == []  # nothing before Apply
    ai.decide(s["id"], r["proposals"][0]["command_id"], True)
    rows = A.list_annotations(store, {"project_id": pid})["annotations"]
    assert len(rows) == 1 and rows[0]["type"] == "issue" and rows[0]["author"]["kind"] == "agent"
    assert "K1" in ai.send(s["id"], "Quelles réserves sont ouvertes ?")["reply"]
    with pytest.raises(ApiError):
        A.validate_ai_actions(store, pid, [{"op": "update", "id": rows[0]["id"], "changes": {"status": "closed"}}])


def test_bcf_round_trip_and_report(rig):
    import io
    import zipfile

    from electra_backend import annotations_bcf as B

    store, _, pid = rig
    a = A.create(store, {"project_id": pid, "target": f"device:{S1}", "type": "issue", "priority": "high", "body": "Calibre", "author": ME})
    A.reply(store, a["id"], {"body": "Vu", "author": {"name": "Bob"}})
    blob = B.export_bcf(store, pid)
    names = zipfile.ZipFile(io.BytesIO(blob)).namelist()
    assert {"bcf.version", "extensions.xml", "project.bcfp"} <= set(names) and any(n.endswith("/markup.bcf") for n in names)
    assert B.import_bcf(store, pid, blob)["created"] == 0  # our own export: already there
    other = import_qet_file(store, FIXTURE)
    out = B.import_bcf(store, other, blob)
    assert out == {"created": 1, "updated": 0, "comments": 1, "topics": 1}
    got = A.list_annotations(store, {"project_id": other})["annotations"][0]
    assert got["target"] == f"device:{S1}" and got["type"] == "issue" and got["priority"] == "high" and got["reply_count"] == 1
    html, ctype, _ = B.report(store, pid, "html")
    assert "Calibre" in html and ctype.startswith("text/html")
    text, ctype, name = B.report(store, pid, "csv", lang="en")
    assert text.startswith("﻿Object;") and name.endswith(".csv")
    with pytest.raises(ApiError):
        B.import_bcf(store, pid, b"not a zip")


def test_assistant_processes_the_actions_one_at_a_time(rig):
    import time as _t

    store, _, pid = rig
    from electra_backend.assistant.agent import Assistant
    from electra_backend.assistant.offline import OfflinePlanner

    K1 = "{k1-0000-0000-0000-000000000002}"
    ren = A.create(store, {"project_id": pid, "target": f"device:{K1}", "type": "action", "body": "renomme K1 en KM101"})
    _t.sleep(1.05)
    vague = A.create(store, {"project_id": pid, "target": "folio:1", "type": "action", "body": "Vérifier la sélectivité avec le fournisseur"})
    _t.sleep(1.05)
    light = A.create(store, {"project_id": pid, "target": "folio:1", "type": "action", "body": "Ajoute un éclairage avec 3 lampes"})
    ai = Assistant(store, backend=OfflinePlanner())
    s = ai.open_session(pid)
    r = ai.send(s["id"], "Traite les actions ouvertes du projet (annotations de type Action), une par une.")
    assert r["committed"] and "KM101" in r["reply"]  # a minor change: committed, recorded on the annotation
    got = A.get(store, ren["id"])
    assert got["status"] == "in_progress" and "KM101" in got["replies"][-1]["body"]
    r = ai.send(s["id"], "Traite l'action suivante")  # cannot be done offline: said, nothing changed
    assert not r["proposals"] and not r["committed"] and A.get(store, vague["id"])["status"] == "open"
    r = ai.send(s["id"], "Traite l'action suivante")  # a major change: a proposal linked to the annotation
    assert [p.get("annotation_id") for p in r["proposals"]] == [light["id"]]
    assert A.get(store, light["id"])["status"] == "open"  # nothing before Apply
    ai.decide(s["id"], r["proposals"][0]["command_id"], True)
    got = A.get(store, light["id"])
    assert got["status"] == "in_progress" and got["replies"][-1]["author"]["kind"] == "agent"
    # editing an annotation's title and text: recorded in its history
    A.update(store, vague["id"], {"title": "Sélectivité", "body": "Vérifier avec le fournisseur du TGBT", "author": ME})
    got = A.get(store, vague["id"])
    assert got["title"] == "Sélectivité" and got["events"][-1]["kind"] == "edited" and set(got["events"][-1]["data"]) == {"title", "body"}


def test_the_person_checks_the_assistants_change_then_it_is_closed(rig):
    store, _, pid = rig
    from electra_backend.assistant.agent import Assistant
    from electra_backend.assistant.offline import OfflinePlanner

    K1 = "{k1-0000-0000-0000-000000000002}"
    a = A.create(store, {"project_id": pid, "target": f"device:{K1}", "type": "action", "body": "renomme K1 en KM101"})
    with pytest.raises(ApiError):  # nothing done by the assistant yet: nothing to check
        A.verify_ai_change(store, a["id"], {"ok": True})
    ai = Assistant(store, backend=OfflinePlanner())
    s = ai.open_session(pid)
    ai.send(s["id"], "Traite les actions")
    todo = A.list_annotations(store, {"project_id": pid, "to_check": "1"})["annotations"]
    assert [x["id"] for x in todo] == [a["id"]] and todo[0]["ai_check"]["revision_id"]
    out = A.verify_ai_change(store, a["id"], {"ok": False, "comment": "Il fallait KM1", "author": ME})
    assert out["status"] == "open" and out["ai_check"] is None and out["replies"][-1]["body"] == "Il fallait KM1"
    A.record_ai_change(store, a["id"], "KM101 renommé en KM1", "rev_x", True)  # the assistant tries again
    assert A.get(store, a["id"])["ai_check"]["count"] == 1 and A.get(store, a["id"])["status"] == "in_progress"
    out = A.verify_ai_change(store, a["id"], {"ok": True, "author": ME})
    assert out["status"] == "closed" and [e["kind"] for e in out["events"]].count("verified") == 2


def test_same_object_index_is_shared_through_the_database(tmp_path):
    """Two server instances on one database (multi-user, cloud): the "same object" index lives
    in the database, so a link made through one instance is seen at once by the other."""
    db = str(tmp_path / "shared.sqlite")
    one = Store(db)
    pid = import_qet_file(one, FIXTURE)
    two = Store(db)
    a = A.create(one, {"project_id": pid, "target": "function:=A1", "body": "Fonction critique"})
    fid = a["target_id"]
    assert A.summary(two, pid)["by_ref"].get(f"device:{S1}") is None  # index built and stored by instance two
    assert two.conn.execute("SELECT COUNT(*) FROM annotation_alias_index WHERE project_key=?", (pid,)).fetchone()[0] == 1
    A.link(one, {"project_id": pid, "a": f"device:{S1}", "b": f"function:{fid}"})  # through instance one
    assert A.summary(two, pid)["by_ref"][f"device:{S1}"]["via"] == 1  # instance two sees it
    on_dev = A.list_annotations(two, {"project_id": pid, "target": f"device:{S1}"})["annotations"]
    assert [x["id"] for x in on_dev] == [a["id"]]
    one.close()
    two.close()


def test_markers_take_the_most_pressing_status(rig):
    store, _, pid = rig
    a = A.create(store, {"project_id": pid, "target": f"device:{S1}", "type": "note", "body": "a"})
    b = A.create(store, {"project_id": pid, "target": f"device:{S1}", "type": "issue", "body": "b"})
    A.update(store, a["id"], {"status": "resolved"})
    A.update(store, b["id"], {"status": "in_progress"})
    e = A.summary(store, pid)["by_ref"][f"device:{S1}"]
    assert e["status"] == "in_progress"  # in progress beats resolved
    A.update(store, b["id"], {"status": "closed"})
    e = A.summary(store, pid)["by_ref"][f"device:{S1}"]
    assert e["status"] == "resolved" and e["open"] == 0
    folio = next(iter(A.summary(store, pid)["by_folio"].values()))
    assert folio["status"] == "resolved"
