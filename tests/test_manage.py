"""EtapX Manage: project sheet, tasks / milestones / deliverables, indicators, history (manage.py + API)."""

import datetime as dt
import json
import os
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.importer import import_qet_file
from electra_backend.store import Store

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture
def server():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    pid = import_qet_file(store, os.path.join(HERE, "fixtures", "qet_features.qet"))
    other = import_qet_file(store, os.path.join(HERE, "fixtures", "simple_motor_circuit.qet"))
    httpd = serve(store, port=0)
    yield f"http://127.0.0.1:{httpd.server_address[1]}", pid, other, store
    httpd.shutdown()
    store.close()


def _req(url, data=None, method=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, method=method or ("POST" if body else "GET"),
                               headers={"Content-Type": "application/json"} if body else {})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_dashboard_indicators_from_the_model(server):
    base, pid, other, _ = server
    st, body = _req(f"{base}/manage/dashboard")
    assert st == 200 and {p["id"] for p in body["projects"]} == {pid, other}
    p = next(x for x in body["projects"] if x["id"] == pid)
    assert p["model"]["folios"] >= 1 and p["model"]["devices"] >= 4 and set(p["model"]["drc"]) >= {"error", "warning"}
    assert p["revisions"] == 1 and p["meta"]["status"] == "draft" and p["tasks"] == {"total": 0, "open": 0, "overdue": 0}
    assert p["next_milestone"] is None and p["deliverables"]["total"] == 0


def test_sheet_tasks_milestones_deliverables(server):
    base, pid, other, store = server
    st, body = _req(f"{base}/manage/projects/{pid}/meta", {"status": "in_progress", "client": "Usine Nord", "affair": "AF-2026-014",
                                                           "manager": "T. Olives", "start_date": "2026-10-01", "due_date": "2026-12-15"})
    assert st == 200 and body["meta"]["client"] == "Usine Nord" and body["meta"]["status"] == "in_progress"
    assert _req(f"{base}/manage/projects/{pid}/meta", {"status": "bogus"})[0] == 400
    assert _req(f"{base}/manage/projects/{pid}/meta", {"due_date": "15/12/2026"})[0] == 400
    assert _req(f"{base}/manage/projects/{pid}/meta", {"due_date": "2026-09-01"})[0] == 400  # before the start
    assert _req(f"{base}/manage/projects/{pid}/meta", {"colour": "red"})[0] == 400
    # milestone, tasks (one late), deliverable
    yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    ms = _req(f"{base}/manage/projects/{pid}/items", {"kind": "milestone", "title": "Validation client", "due_date": yesterday})[1]["item"]
    t1 = _req(f"{base}/manage/projects/{pid}/items", {"kind": "task", "title": "Schéma puissance", "assignee": "Paul",
                                                      "due_date": yesterday, "milestone_id": ms["id"]})[1]["item"]
    t2 = _req(f"{base}/manage/projects/{pid}/items", {"kind": "task", "title": "Nomenclature"})[1]["item"]
    assert t1["status"] == "todo" and t2["position"] > t1["position"]
    d1 = _req(f"{base}/manage/projects/{pid}/items", {"kind": "deliverable", "title": "Dossier de folios", "type": "folios"})[1]["item"]
    assert d1["revision"] == "A" and d1["status"] == "todo"
    for bad in ({"kind": "task"}, {"kind": "nope", "title": "x"}, {"kind": "task", "title": "x", "status": "issued"},
                {"kind": "deliverable", "title": "x", "type": "video"}, {"kind": "task", "title": "x", "milestone_id": "mi_000000000000"}):
        assert _req(f"{base}/manage/projects/{pid}/items", bad)[0] == 400
    p = _req(f"{base}/manage/projects/{pid}")[1]["project"]
    assert p["tasks"] == {"total": 2, "open": 2, "overdue": 1}
    assert p["next_milestone"]["title"] == "Validation client" and p["next_milestone"]["late"] is True
    # updates: task done (done_at), deliverable issued with a new revision
    t1u = _req(f"{base}/manage/items/{t1['id']}", {"status": "done"})[1]["item"]
    assert t1u["done_at"] and t1u["title"] == "Schéma puissance"
    assert "done_at" not in _req(f"{base}/manage/items/{t1['id']}", {"status": "doing"})[1]["item"]
    _req(f"{base}/manage/items/{t1['id']}", {"status": "done"})
    d1u = _req(f"{base}/manage/items/{d1['id']}", {"status": "issued", "revision": "B", "issued_date": dt.date.today().isoformat()})[1]["item"]
    assert d1u["revision"] == "B" and d1u["type"] == "folios"
    p = _req(f"{base}/manage/projects/{pid}")[1]["project"]
    assert p["tasks"]["overdue"] == 0 and p["deliverables"] == {"total": 1, "issued": 1, "approved": 0}
    # deleting a milestone detaches its tasks
    assert _req(f"{base}/manage/items/{ms['id']}", method="DELETE")[0] == 200
    items = _req(f"{base}/manage/projects/{pid}")[1]["items"]
    assert next(i for i in items if i["id"] == t1["id"])["milestone_id"] == ""
    assert _req(f"{base}/manage/items/{ms['id']}", {"title": "x"})[0] == 404
    # the other project is untouched; purge removes the management data
    assert _req(f"{base}/manage/projects/{other}")[1]["items"] == []
    store.archive_project(pid)
    assert pid not in {x["id"] for x in _req(f"{base}/manage/dashboard")[1]["projects"]}
    assert pid in {x["id"] for x in _req(f"{base}/manage/dashboard?archived=1")[1]["projects"]}
    store.purge_project(pid)
    assert store.conn.execute("SELECT COUNT(*) FROM manage_items WHERE project_id=?", (pid,)).fetchone()[0] == 0


def test_history_and_restore(server):
    base, pid, _, _ = server
    k1 = _req(f"{base}/projects/{pid}/tools/find_device", {"params": {"reference_pattern": "K1"}})[1]["data"][0]["id"]
    st, r = _req(f"{base}/projects/{pid}/tools/rename_reference", {"params": {"device_id": k1, "new_designation": "K10"},
                                                                    "intent_text": "Renommer K1"})
    assert r.get("ok"), r
    h = _req(f"{base}/manage/projects/{pid}")[1]["history"]
    assert len(h) == 2 and h[0]["head"] and h[0]["tool"] == "rename_reference" and h[0]["intent"] == "Renommer K1"
    assert h[1]["tool"] == "import" and not h[1]["head"]
    # restore the import: a new revision (rollback_change)
    st, r = _req(f"{base}/projects/{pid}/tools/rollback_change", {"params": {"revision_id": h[1]["revision_id"]}})
    assert r.get("ok"), r
    h2 = _req(f"{base}/manage/projects/{pid}")[1]["history"]
    assert len(h2) == 3 and h2[0]["head"] and h2[0]["tool"] == "rollback_change"


def test_versions_freeze_a_revision(server):
    base, pid, _, _ = server
    st, r = _req(f"{base}/manage/projects/{pid}/items", {"kind": "version", "label": "A", "title": "Émis pour approbation", "status": "issued"})
    assert st == 200 and r["ok"], r
    v = r["item"]
    head = _req(f"{base}/manage/projects/{pid}")[1]["history"][0]["revision_id"]
    assert v["revision_id"] == head and v["stats"]["folios"] >= 1 and v["frozen_at"]
    # the label is unique in the project; a version needs one
    assert _req(f"{base}/manage/projects/{pid}/items", {"kind": "version", "label": "a"})[0] == 400
    assert _req(f"{base}/manage/projects/{pid}/items", {"kind": "version", "title": "x"})[0] == 400
    # revision_id / stats cannot be changed by the client
    assert _req(f"{base}/manage/items/{v['id']}", {"revision_id": "rev_x"})[0] == 400
    st, r = _req(f"{base}/manage/items/{v['id']}", {"status": "approved", "note": "ok client"})
    assert r["item"]["revision_id"] == head and r["item"]["stats"] == v["stats"] and r["item"]["status"] == "approved"
    p = _req(f"{base}/manage/projects/{pid}")[1]["project"]
    assert p["version"]["label"] == "A" and p["version"]["count"] == 1 and not p["version"]["changed_since"]
    # the model changes: the version stays on its revision, the dashboard says "changed since"
    k1 = _req(f"{base}/projects/{pid}/tools/find_device", {"params": {"reference_pattern": "K1"}})[1]["data"][0]["id"]
    assert _req(f"{base}/projects/{pid}/tools/rename_reference", {"params": {"device_id": k1, "new_designation": "K10"}})[1]["ok"]
    dash = {x["id"]: x for x in _req(f"{base}/manage/dashboard")[1]["projects"]}
    assert dash[pid]["version"]["changed_since"]
    # the version's file and print page are the frozen state
    with urllib.request.urlopen(f"{base}/projects/{pid}/export?revision_id={head}") as resp:
        old = resp.read().decode()
    with urllib.request.urlopen(f"{base}/projects/{pid}/export") as resp:
        cur = resp.read().decode()
    assert "K10" in cur and "K10" not in old
    with urllib.request.urlopen(f"{base}/projects/{pid}/print?revision_id={head}") as resp:
        assert "K10" not in resp.read().decode()
    # a second version
    st, r = _req(f"{base}/manage/projects/{pid}/items", {"kind": "version", "label": "B"})
    assert r["item"]["revision_id"] != head and r["item"]["status"] == "draft"
    p = _req(f"{base}/manage/projects/{pid}")[1]["project"]
    assert p["version"]["label"] == "B" and p["version"]["count"] == 2 and not p["version"]["changed_since"]


def test_restored_version_is_current_again(server):
    base, pid, _, _ = server
    v = _req(f"{base}/manage/projects/{pid}/items", {"kind": "version", "label": "A"})[1]["item"]
    k1 = _req(f"{base}/projects/{pid}/tools/find_device", {"params": {"reference_pattern": "K1"}})[1]["data"][0]["id"]
    assert _req(f"{base}/projects/{pid}/tools/rename_reference", {"params": {"device_id": k1, "new_designation": "K10"}})[1]["ok"]
    r = _req(f"{base}/manage/projects/{pid}")[1]
    assert r["project"]["version"]["changed_since"] and not r["items"][0]["current"]
    assert _req(f"{base}/projects/{pid}/tools/rollback_change", {"params": {"revision_id": v["revision_id"]}})[1]["ok"]
    r = _req(f"{base}/manage/projects/{pid}")[1]
    assert not r["project"]["version"]["changed_since"] and r["items"][0]["current"]


def _docx(paragraphs):
    import io
    import zipfile

    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr("word/document.xml", '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
                                        f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    return buf.getvalue()


def _upload(base, pid, name, data, mime="application/octet-stream"):
    r = urllib.request.Request(f"{base}/manage/projects/{pid}/files", data=data, method="POST",
                               headers={"X-File-Name": urllib.parse.quote(name), "Content-Type": mime})
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_project_documents(server):
    import urllib.parse  # noqa: F401

    base, pid, other, store = server
    st, r = _upload(base, pid, "Cahier des charges.docx", _docx(["Client : SOREL", "Mise en service le 2026-12-15"]))
    assert st == 200 and r["document"]["kind"] == "docx" and r["document"]["has_text"], r
    doc = r["document"]
    st, r = _upload(base, pid, "offre.pdf", b"%PDF-1.4 fake", "application/pdf")
    assert r["document"]["kind"] == "pdf" and not r["document"]["has_text"]
    st, r = _upload(base, pid, "plan.dwg", b"AC1027 binary")  # any file is kept, the assistant just cannot read it
    assert r["document"]["kind"] == "other"
    assert _upload(base, pid, "vide.txt", b"")[0] == 400
    docs = _req(f"{base}/manage/projects/{pid}")[1]["documents"]
    assert [d["name"] for d in docs] == ["Cahier des charges.docx", "offre.pdf", "plan.dwg"]
    with urllib.request.urlopen(f"{base}/manage/files/{docs[1]['id']}") as resp:
        assert resp.read() == b"%PDF-1.4 fake" and "inline" in resp.headers["Content-Disposition"]
    # a foreign origin cannot upload
    req = urllib.request.Request(f"{base}/manage/projects/{pid}/files", data=b"x", method="POST",
                                 headers={"X-File-Name": "a.txt", "Origin": "http://evil.example"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 403
    assert _req(f"{base}/manage/files/{docs[2]['id']}", method="DELETE")[1]["ok"]
    assert len(_req(f"{base}/manage/projects/{pid}/files")[1]["documents"]) == 2
    # the documents leave with the project
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.conn.execute("SELECT COUNT(*) FROM project_files WHERE project_id=?", (pid,)).fetchone()[0] == 0
    assert doc["id"]


def test_document_sources(server):
    """Engineering projects: the content (raw data) apart from the attached files -- schematics in system
    engineering, 3D in installation engineering, other raw data in both; any other project: attached only."""
    base, pid, _, _ = server
    assert _req(f"{base}/manage/projects/{pid}/meta", {"category": "installation"})[0] == 200

    def up(name, source=None):
        h = {"X-File-Name": urllib.parse.quote(name), "Content-Type": "application/octet-stream"}
        if source is not None:
            h["X-File-Source"] = source
        r = urllib.request.Request(f"{base}/manage/projects/{pid}/files", data=b"data", method="POST", headers=h)
        try:
            with urllib.request.urlopen(r) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())
    # installation engineering: 3D, no schematic
    assert up("armoire.glb", "raw_3d")[1]["document"]["source"] == "raw_3d"
    assert up("schema.qet", "raw_schematic")[0] == 400
    assert up("mesures.csv", "raw_other")[1]["document"]["source"] == "raw_other"
    assert up("offre.pdf")[1]["document"]["source"] == "attached"  # no header: attached, as before
    assert up("x.bin", "nope")[0] == 400
    # system engineering: schematic, no 3D
    assert _req(f"{base}/manage/projects/{pid}/meta", {"category": "engineering"})[0] == 200
    assert up("schema.qet", "raw_schematic")[1]["document"]["source"] == "raw_schematic"
    assert up("maquette.glb", "raw_3d")[0] == 400
    docs = {d["name"]: d for d in _req(f"{base}/manage/projects/{pid}/files")[1]["documents"]}
    assert {n: d["source"] for n, d in docs.items()} == {"armoire.glb": "raw_3d", "schema.qet": "raw_schematic",
                                                        "mesures.csv": "raw_other", "offre.pdf": "attached"}
    # a file dropped in the wrong group is moved -- to a source of the project's type only
    st, r = _req(f"{base}/manage/files/{docs['offre.pdf']['id']}", {"source": "raw_other"})
    assert st == 200 and r["document"]["source"] == "raw_other"
    assert _req(f"{base}/manage/files/{docs['offre.pdf']['id']}", {"source": "raw_3d"})[0] == 400
    assert _req(f"{base}/manage/files/{docs['offre.pdf']['id']}", {"source": "bogus"})[0] == 400
    assert _req(f"{base}/manage/files/pf_000000000000", {"source": "attached"})[0] == 404
    # any other project type: attached files only
    assert _req(f"{base}/manage/projects/{pid}/meta", {"category": "manufacturing"})[0] == 200
    assert up("y.csv", "raw_other")[0] == 400 and up("y.csv")[0] == 200


def test_raw_3d_files_are_insight_models(server):
    """A .glb put in « Raw data 3D » (installation engineering) is a model of EtapX 3DInsight for the project,
    its file kept once (the EtapX Manage document); deleting the document deletes the model."""
    from glb_sample import build_sample_glb, build_variant_glb

    base, pid, _, store = server
    from electra_backend import manage as G
    G.set_meta(store, pid, {"category": "installation"})
    a, b = build_sample_glb(), build_variant_glb()
    da = G.add_document(store, pid, "a.glb", "model/gltf-binary", a, "raw_3d")
    models = {m["id"]: m for m in _req(f"{base}/insight/models?project_id={pid}")[1]["models"]}
    assert list(models) == [da["model_id"]] and models[da["model_id"]]["name"] == "a.glb" and models[da["model_id"]]["managed"]
    n_data = lambda: store.conn.execute("SELECT COUNT(*) FROM insight_model_data").fetchone()[0]  # noqa: E731
    assert n_data() == 0  # not stored twice
    with urllib.request.urlopen(f"{base}/insight/models/{da['model_id']}/glb") as resp:
        assert resp.read() == a
    # not a GLB, or not raw 3D: EtapX Manage only
    G.add_document(store, pid, "notes.glb", "", b"not a glb", "raw_3d")
    G.add_document(store, pid, "plan.pdf", "application/pdf", b"%PDF-1.4", "attached")
    assert len(_req(f"{base}/insight/models?project_id={pid}")[1]["models"]) == 1
    # a model is a raw 3D file: it stays in that group
    assert _req(f"{base}/manage/files/{da['id']}", {"source": "raw_other"})[0] == 400
    # the document deleted: the model with it
    assert _req(f"{base}/manage/files/{da['id']}", method="DELETE")[0] == 200
    assert _req(f"{base}/insight/models?project_id={pid}")[1]["models"] == []
    # a model of the project imported before (its file in 3DInsight): moved into EtapX Manage, once
    old = store.add_insight_model("ancien.glb", b, {}, pid)  # the former way: file kept by 3DInsight
    assert n_data() == 1
    store._glb_once()
    assert n_data() == 0
    docs = [d for d in G.list_documents(store, pid) if d["model_id"] == old["id"]]
    assert len(docs) == 1 and docs[0]["source"] == "raw_3d" and docs[0]["name"] == "ancien.glb"
    with urllib.request.urlopen(f"{base}/insight/models/{old['id']}/glb") as resp:
        assert resp.read() == b
    # the same file already among the project's documents: tied to it, not added again
    same = G.add_document(store, pid, "copie.glb", "", a, "attached")
    old2 = store.add_insight_model("a-3d.glb", a, {}, pid)
    store._glb_once()
    assert G.get_document(store, same["id"])["model_id"] == old2["id"] and n_data() == 0
    assert len([d for d in G.list_documents(store, pid) if d["size"] == len(a)]) == 1


def test_older_documents_become_attached():
    import sqlite3
    path = os.path.join(tempfile.mkdtemp(), "old.sqlite")
    Store(path).close()
    con = sqlite3.connect(path)  # a database made before the column: rebuilt without it
    con.executescript("ALTER TABLE project_files RENAME TO pf_old; CREATE TABLE project_files (id TEXT PRIMARY KEY, project_id TEXT NOT NULL, "
                      "name TEXT NOT NULL, mime TEXT NOT NULL, kind TEXT NOT NULL, size INTEGER NOT NULL, data BLOB NOT NULL, text TEXT, "
                      "created_at REAL NOT NULL); DROP TABLE pf_old; "
                      "INSERT INTO project_files VALUES ('pf_000000000001', 'proj_x', 'cdc.pdf', 'application/pdf', 'pdf', 1, x'00', NULL, 0);")
    con.commit()
    con.close()
    store = Store(path)
    assert store.conn.execute("SELECT source FROM project_files").fetchone()[0] == "attached"
    store.close()


class _Scripted:
    """A backend that plays fixed tool calls (stands in for the LLM)."""
    name = "scripted"
    history_role = "llm"

    def __init__(self, calls):
        self.calls, self.results = calls, []

    def run(self, history, user_text, execute, context):
        self.context = context
        for name, params in self.calls:
            self.results.append(execute(name, params))
        return "ok", []


def test_assistant_reads_and_proposes_management_changes(server):
    from electra_backend.assistant.agent import Assistant
    from electra_backend import manage as G

    base, pid, _, store = server
    doc = G.add_document(store, pid, "cdc.docx", "", _docx(["Armoire de pompage", "Livraison 2026-12-15"]))
    ms = G.add_item(store, pid, "milestone", {"title": "FAT"})
    backend = _Scripted([
        ("get_project_management", {}),
        ("read_project_document", {"document_id": doc["id"]}),
        ("propose_management_changes", {"summary": "Planning initial", "actions": [
            {"op": "set_meta", "fields": {"client": "SOREL", "due_date": "2026-12-15", "status": "in_progress"}},
            {"op": "add_milestone", "title": "Mise en service", "due_date": "2026-12-15"},
            {"op": "add_task", "title": "Schéma de puissance", "assignee": "Paul", "milestone": "Mise en service"},
            {"op": "add_task", "title": "Essais usine", "milestone": "FAT"},
            {"op": "add_deliverable", "title": "Dossier électrique", "type": "pdf"},
            {"op": "create_version", "label": "A", "title": "Avant-projet"}]}),
        ("propose_management_changes", {"actions": [{"op": "add_task", "title": "x", "milestone": "Inconnu"}]}),
    ])
    a = Assistant(store, backend=backend)
    sid = a.open_session(pid)["id"]
    out = a.send(sid, "Analyse le cahier des charges et prépare le planning", module="manage")
    snap, text, prop, bad = backend.results
    assert snap["ok"] and snap["data"]["milestones"][0]["title"] == "FAT" and snap["data"]["documents"][0]["has_text"]
    assert "Livraison 2026-12-15" in text["data"]["text"]
    assert "EtapX Manage" in backend.context and "cdc.docx" in backend.context
    assert prop["ok"] and prop["status"] == "pending_approval"
    assert not bad["ok"] and "Inconnu" in bad["errors"][0]["message"]
    # nothing applied yet
    assert G.get_meta(store, pid)["client"] == "" and len(G.list_items(store, pid)) == 1
    [p] = out["proposals"]
    assert p["kind"] == "manage" and p["summary"] == "Planning initial" and len(p["notes"]) == 6
    assert any("Mise en service" in n and "jalon" in n for n in p["notes"])
    # the person applies it
    r = a.decide(sid, p["command_id"], True)
    assert r["result"]["ok"], r
    meta, items = G.get_meta(store, pid), G.list_items(store, pid)
    assert meta["client"] == "SOREL" and meta["status"] == "in_progress"
    by = {(i["kind"], i.get("label") if i["kind"] == "version" else i.get("title")): i for i in items}
    mes = by[("milestone", "Mise en service")]
    assert by[("task", "Schéma de puissance")]["milestone_id"] == mes["id"]
    assert by[("task", "Essais usine")]["milestone_id"] == ms["id"]
    assert ("deliverable", "Dossier électrique") in by and by[("version", "A")]["revision_id"]
    # once only
    with pytest.raises(Exception):
        a.decide(sid, p["command_id"], True)


def test_manage_proposal_rejected_and_offline_summary(server):
    from electra_backend.assistant.agent import Assistant
    from electra_backend.assistant.offline import OfflinePlanner
    from electra_backend import manage as G

    base, pid, _, store = server
    backend = _Scripted([("propose_management_changes", {"actions": [{"op": "add_task", "title": "Câblage"}]})])
    a = Assistant(store, backend=backend)
    sid = a.open_session(pid)["id"]
    p = a.send(sid, "ajoute une tâche", module="manage")["proposals"][0]
    assert a.decide(sid, p["command_id"], False)["result"]["ok"]
    assert G.list_items(store, pid) == []
    # offline: progress from the management data
    G.add_item(store, pid, "task", {"title": "Câblage armoire", "due_date": "2020-01-01"})
    off = Assistant(store, backend=OfflinePlanner())
    sid = off.open_session(pid)["id"]
    reply = off.send(sid, "Quel est l'avancement du projet ?", module="manage")["reply"]
    assert "1 en retard" in reply and "Câblage armoire" in reply
    reply = off.send(sid, "Which tasks are late?", module="manage")["reply"]
    assert "1 late" in reply


def test_project_attributes(server):
    base, pid, _, store = server
    st, r = _req(f"{base}/manage/projects/{pid}/meta", {"attributes": [
        {"name": "Tension", "value": "400", "unit": "V"}, {"name": "Régime de neutre", "value": "TT"}, {"name": "", "value": ""}]})
    assert st == 200 and r["meta"]["attributes"] == [{"name": "Tension", "value": "400", "unit": "V"},
                                                      {"name": "Régime de neutre", "value": "TT", "unit": ""}]
    # other fields keep the attributes; a duplicate name or a nameless value is refused
    r = _req(f"{base}/manage/projects/{pid}/meta", {"client": "SOREL"})[1]
    assert len(r["meta"]["attributes"]) == 2 and r["meta"]["client"] == "SOREL"
    assert _req(f"{base}/manage/projects/{pid}/meta", {"attributes": [{"name": "a", "value": "1"}, {"name": "A", "value": "2"}]})[0] == 400
    assert _req(f"{base}/manage/projects/{pid}/meta", {"attributes": [{"name": "", "value": "1"}]})[0] == 400
    assert _req(f"{base}/manage/projects/{pid}/meta", {"attributes": [{"name": "x", "value": "1", "color": "red"}]})[0] == 400
    dash = {x["id"]: x for x in _req(f"{base}/manage/dashboard")[1]["projects"]}
    assert dash[pid]["meta"]["attributes"][0]["name"] == "Tension"
    # the assistant sees them and may propose new ones (the list replaces the current one)
    from electra_backend import manage as G

    assert "Tension = 400 V" in G.summary_line(store, pid)
    acts = [{"op": "set_meta", "fields": {"attributes": [{"name": "Tension", "value": "690", "unit": "V"},
                                                         {"name": "Icc", "value": "25", "unit": "kA"}]}}]
    assert "Icc = 25 kA" in G.validate_actions(store, pid, acts)[0]["fr"]
    G.apply_actions(store, pid, acts)
    assert [a["value"] for a in G.get_meta(store, pid)["attributes"]] == ["690", "25"]


def test_project_hierarchy_and_types(server):
    base, pid, other, store = server
    # a management-only project, parent of a Design project and of a new sub-project
    st, r = _req(f"{base}/manage/projects", {"title": "Site Usine Nord", "type": "manage", "client": "SOREL"})
    assert st == 200 and r["project"]["type"] == "manage" and r["project"]["model"] is None, r
    site = r["project"]["id"]
    assert r["project"]["meta"]["client"] == "SOREL"
    r = _req(f"{base}/manage/projects", {"title": "Génie civil", "type": "manage", "parent_id": site})[1]
    gc = r["project"]["id"]
    assert r["project"]["parent_id"] == site
    assert _req(f"{base}/manage/projects/{pid}/meta", {"parent_id": site})[1]["meta"]["parent_id"] == site
    # EtapX Schematic never lists the management projects
    ids = {p["id"] for p in _req(f"{base}/projects")[1]["projects"]}
    assert pid in ids and other in ids and site not in ids and gc not in ids
    dash = {p["id"]: p for p in _req(f"{base}/manage/dashboard")[1]["projects"]}
    assert dash[site]["type"] == "manage" and dash[pid]["type"] == "design" and dash[pid]["parent_id"] == site
    assert dash[pid]["model"]["folios"] >= 1
    # no loop, no self parent, unknown parent refused; a type is design or manage
    assert _req(f"{base}/manage/projects/{site}/meta", {"parent_id": gc})[0] == 400
    assert _req(f"{base}/manage/projects/{site}/meta", {"parent_id": site})[0] == 400
    assert _req(f"{base}/manage/projects/{gc}/meta", {"parent_id": "nope"})[0] == 404
    assert _req(f"{base}/manage/projects/{gc}/meta", {"type": "other"})[0] == 400
    assert _req(f"{base}/manage/projects", {"title": "", "type": "manage"})[0] == 400
    # detach
    assert _req(f"{base}/manage/projects/{gc}/meta", {"parent_id": ""})[1]["meta"]["parent_id"] == ""
    # a management project has no schematic: no version; it becomes a Design project by changing its type
    assert _req(f"{base}/manage/projects/{site}/items", {"kind": "version", "label": "A"})[0] == 400
    from electra_backend import manage as G

    snap = G.snapshot(store, site)
    assert snap["type"] == "manage" and [k["id"] for k in snap["sub_projects"]] == [pid]
    assert "non schématique" in G.summary_line(store, site)
    assert _req(f"{base}/manage/projects/{gc}/meta", {"type": "design"})[1]["meta"]["type"] == "design"
    assert gc in {p["id"] for p in _req(f"{base}/projects")[1]["projects"]}


def test_assistant_refuses_schematic_changes_on_a_management_project(server):
    from electra_backend.assistant.agent import Assistant
    from electra_backend import manage as G

    base, pid, _, store = server
    site = G.create_project(store, "Site", "manage")["id"]
    backend = _Scripted([("create_diagram", {"title": "Puissance"}), ("get_project_management", {})])
    a = Assistant(store, backend=backend)
    sid = a.open_session(site)["id"]
    a.send(sid, "ajoute un folio", module="manage")
    bad, ok = backend.results
    assert not bad["ok"] and bad["errors"][0]["code"] == "NO_SCHEMATIC" and ok["ok"]


def test_assistant_dashboard_for_manage(server):
    base, pid, _, store = server
    from electra_backend import manage as G

    site = G.create_project(store, "Site", "manage")["id"]
    G.set_meta(store, pid, {"parent_id": site})
    G.add_item(store, site, "task", {"title": "Fouilles", "due_date": "2020-01-01"})
    G.add_document(store, site, "cdc.txt", "text/plain", b"Cahier des charges")
    d = _req(f"{base}/assistant/dashboard?project_id={site}&module=manage&lang=fr")[1]
    ins = [i["id"] for i in d["insights"]]
    acts = {a["id"]: a for a in d["actions"]}
    assert d["module"] == "manage" and ins[0] == "mg_kind" and "mg_tasks" in ins and "mg_subs" in ins and "content" not in ins
    assert "mg_late" in acts and acts["mg_analyze"]["analyze_doc"] and "mg_plan" in acts
    assert any(q["id"] == "mg_q_subs" for q in d["queries"])
    # an EtapX Schematic project also shows its schematic (content, DRC, version)
    d = _req(f"{base}/assistant/dashboard?project_id={pid}&module=manage&lang=en")[1]
    ins = [i["id"] for i in d["insights"]]
    assert "content" in ins and "mg_no_version" in ins and any(a["id"] == "mg_first_version" for a in d["actions"])
    assert d["queries"][0]["prompt"] == "Summarise the project's progress."
    # without module: the editor's dashboard, unchanged
    d = _req(f"{base}/assistant/dashboard?project_id={pid}&lang=fr")[1]
    assert "module" not in d and not any(i["id"].startswith("mg_") for i in d["insights"])


def test_overview_html_is_whitelisted(server):
    base, pid, _, store = server
    from electra_backend.manage import sanitize_rich as S

    assert S("plain\ntext") == "plain\ntext" and S("plain\ntext <3") == "plain\ntext &lt;3"
    assert S('<p onclick="x()">Hi <b>bold</b><script>alert(1)</script></p>') == "<p>Hi <b>bold</b></p>"
    assert S('<a href="javascript:alert(1)">x</a>') == "<a>x</a>"
    assert S('<a href="https://etap.com">e</a>') == '<a href="https://etap.com" target="_blank" rel="noopener noreferrer">e</a>'
    assert S('<img src=x onerror=alert(1)><h2>T</h2><style>p{}</style><ul><li>a &amp; b</li></ul>') == "<h2>T</h2><ul><li>a &amp; b</li></ul>"
    r = _req(f"{base}/manage/projects/{pid}/meta", {"description": "<h3>Lot</h3><iframe src=x></iframe><ol><li>1</li></ol>"})[1]
    assert r["meta"]["description"] == "<h3>Lot</h3><ol><li>1</li></ol>"


def test_typed_version_number(server):
    base, pid, _, store = server
    from electra_backend import manage as G

    site = G.create_project(store, "Site", "manage")["id"]
    r = _req(f"{base}/manage/projects/{site}/meta", {"version": "V2.1"})[1]
    assert r["meta"]["version"] == "V2.1"
    assert _req(f"{base}/manage/projects/{site}/meta", {"version": "x" * 21})[0] == 400
    assert "n° de version V2.1" in G.summary_line(store, site)
    # the assistant may propose it
    G.apply_actions(store, site, [{"op": "set_meta", "fields": {"version": "V3"}}])
    assert G.get_meta(store, site)["version"] == "V3"


def test_portfolio_assistant(server):
    from electra_backend.assistant.agent import Assistant
    from electra_backend.assistant.offline import OfflinePlanner
    from electra_backend import manage as G

    base, pid, other, store = server
    site = G.create_project(store, "Site Nord", "manage", meta={"category": "governance"})["id"]
    G.add_item(store, site, "task", {"title": "Fouilles", "due_date": "2020-01-01"})
    pf = G.portfolio(store)
    by = {p["id"]: p for p in pf["projects"]}
    assert pf["count"] == 3 and by[site]["type"] == "Governance and coordination" and not by[site]["schematic"] and by[pid]["schematic"]
    # the dashboard cards of the whole portfolio
    d = _req(f"{base}/assistant/dashboard?module=manage_portfolio&lang=fr")[1]
    ids = [i["id"] for i in d["insights"]]
    assert d["module"] == "manage_portfolio" and ids[:4] == ["pf_count", "pf_late", "pf_soon", "pf_over"]
    assert any(a["id"] == "pf_late_project" and a["params"]["title"] == "Site Nord" for a in d["actions"])
    d = _req(f"{base}/assistant/dashboard?module=manage_portfolio&lang=en")[1]
    assert d["actions"][0]["prompt"].startswith("Open the project “Site Nord”")
    # the tool, without any open project, and the context
    backend = _Scripted([("get_portfolio", {})])
    a = Assistant(store, backend=backend)
    sid = a.open_session(None)["id"]
    a.send(sid, "état du portefeuille", module="manage_portfolio")
    assert backend.results[0]["ok"] and backend.results[0]["data"]["count"] == 3
    assert "TABLEAU DE BORD" in backend.context and "Site Nord" in backend.context
    # offline
    off = Assistant(store, backend=OfflinePlanner())
    sid = off.open_session(None)["id"]
    reply = off.send(sid, "Quels projets sont en retard ?", module="manage_portfolio")["reply"]
    assert "Site Nord (1)" in reply and "3 projet(s) actif(s)" in reply
