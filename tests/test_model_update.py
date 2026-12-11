"""The update of the model (lot 2): the digital mock-up writes its objects and relations into the model; a gap with
what another source changed goes into an impact report, the person decides."""

import json
import os
import urllib.error
import urllib.request

import pytest

from electra_backend import manage as MG
from electra_backend import model as MD
from electra_backend import raw_sync as RS
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.insight3d import analyse_glb
from electra_backend.store import Store

ME = {"name": "Ingénieur", "email": "eng@example.com"}
GLB = os.path.join(os.path.dirname(__file__), "fixtures", "atelier_demo.glb")


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def _setup(store):
    """KSU > A; A has a 3D mock-up, its classes validated, an S3D synchronised; =CAB and +L1 in EtapX Model."""
    top = MG.create_project(store, "KSU")["id"]
    a = MG.create_project(store, "A", parent_id=top)["id"]
    data = open(GLB, "rb").read()
    mid = store.add_insight_model("a.glb", data, analyse_glb(data), a)["id"]
    store.insert_fl_node(a, "plant", {"code": "=CAB"})
    store.insert_fl_node(a, "location", {"code": "+L1"})
    _validated(store, a, mid, {
        "5": {"name": "-X0", "domain": "electric", "kind": "terminal_strip", "code": "=CAB+L1-X0", "rule": "R1", "at": 1},
        "6": {"name": "-Q1", "domain": "electric", "kind": "equipment", "code": "=CAB+L1-Q1", "rule": "R2", "at": 1},
        "7": {"name": "Rail", "domain": "mechanic", "kind": "rail", "code": "RAIL1", "rule": "R3", "at": 1}})
    _sync(store, mid, {
        6: ("device", "=CAB+L1-Q1", [["tag", "=CAB+L1-Q1"], ["type", "Breaker"], ["mounted_on", "RAIL1"]]),
        8: ("device", "=CAB+L1-X0:1", [["tag", "=CAB+L1-X0:1"], ["type", "Terminal"], ["strip", "=CAB+L1-X0"]]),
        9: ("wire", "W9", [["from", "=CAB+L1-Q1:2"], ["to", "=CAB+L1-X0:1"], ["colour", "BK"]])})
    return top, a, mid


def _validated(store, pid, mid, objects):
    store.set_library_meta(f"scene_objects:{pid}", json.dumps({"model_id": mid, "objects": objects}))


def _sync(store, mid, entries, source="doc_s3d"):
    RS.ensure_schema(store.conn)
    store.conn.execute("DELETE FROM model_enrichment WHERE model_id=?", (mid,))
    for node, (kind, name, fields) in entries.items():
        store.conn.execute("INSERT INTO model_enrichment(model_id, source_id, node, kind, name, data_json) VALUES (?,?,?,?,?,?)",
                           (mid, source, node, kind, name, json.dumps({"kind": kind, "name": name, "fields": fields})))
    store.conn.execute("INSERT OR REPLACE INTO model_syncs(model_id, source_id, options_json, stats_json, applied_at) VALUES (?,?,?,?,?)",
                       (mid, source, "{}", "{}", 1.0))
    store.conn.commit()


def _m3d(store, top):
    return {o["data"]["node"]: o for o in MD.view(store, top)["objects"] if o["data"].get("mockup_id")}


def test_the_mock_up_writes_its_objects_and_relations_into_the_model(store):
    top, a, mid = _setup(store)
    r = MD.update(store, top)
    assert r["totals"]["added"] == 5 and r["totals"]["impacts"] == 0
    objs = _m3d(store, top)
    assert {n: o["kind"] for n, o in objs.items()} == {"5": "terminal_strip", "6": "equipment", "7": "rail", "8": "terminal", "9": "wire"}
    assert all(o["origin_project_id"] == a for o in objs.values())  # the mock-up's project
    assert objs["6"]["data"]["sync"]["type"] == "Breaker" and objs["6"]["data"]["class"] == "equipment"
    model = MD.view(store, top)
    fl = {o["data"]["code"]: o["id"] for o in model["objects"] if o["kind"] in ("function", "location")}
    rels = {(x["kind"], x["source"], x["target"], x["data"].get("end")) for x in model["relations"]}
    q1, x0, rail, t1, w9 = (objs[n]["id"] for n in ("6", "5", "7", "8", "9"))
    assert {("part_of", q1, fl["=CAB"], None), ("located_in", q1, fl["+L1"], None), ("mounted_on", q1, rail, None),
            ("part_of", t1, x0, None), ("connects", w9, q1, "from"), ("connects", w9, t1, "to")} <= rels
    assert len(rels) == 10
    # journalled with the source "model3d"
    assert {c["source"] for c in MD.changes(store, top)["changes"] if c["target_id"] in objs["6"]["id"]} == {"model3d"}
    # again: nothing changes
    r = MD.update(store, top)
    assert r["totals"] == {"added": 0, "modified": 0, "deleted": 0, "impacts": 0, "relations": 0}


def test_the_mock_up_changes_its_own_objects_directly(store):
    top, a, mid = _setup(store)
    MD.update(store, top)
    _sync(store, mid, {6: ("device", "=CAB+L1-Q1", [["tag", "=CAB+L1-Q1"], ["type", "Contactor"]])})
    _validated(store, a, mid, {"6": {"name": "-Q1", "domain": "electric", "kind": "equipment", "code": "=CAB+L1-Q1", "at": 2}})
    r = MD.update(store, top)["totals"]
    assert (r["modified"], r["deleted"], r["impacts"]) == (1, 4, 0)
    objs = _m3d(store, top)
    assert list(objs) == ["6"] and objs["6"]["data"]["sync"]["type"] == "Contactor"
    assert not [x for x in MD.view(store, top)["relations"] if x["kind"] == "mounted_on"]  # its rail is gone


def test_a_gap_goes_into_an_impact_report_and_the_person_decides(store):
    top, a, mid = _setup(store)
    MD.update(store, top)
    q1 = _m3d(store, top)["6"]["id"]
    MD.apply_changes(store, a, {"changes": [{"op": "modify", "object": {"id": q1, "data": {"note": "checked"}}}], "author": ME})
    _sync(store, mid, {6: ("device", "=CAB+L1-Q1", [["tag", "=CAB+L1-Q1"], ["type", "Contactor"]])})
    r = MD.update(store, top)["totals"]
    assert r["impacts"] == 1 and r["modified"] == 0
    assert _m3d(store, top)["6"]["data"]["note"] == "checked"  # untouched until the person decides
    rep = MD.impacts(store, top)["impacts"]
    assert len(rep) == 1 and rep[0]["mockup"] == "a.glb"
    it = rep[0]["items"][0]
    assert it["op"] == "modify" and it["object_id"] == q1 and it["by"]["source"] == "api"
    assert it["after"]["data"]["sync"]["type"] == "Contactor" and it["before"]["data"]["note"] == "checked"
    # kept: the report closes and the same gap is not proposed again
    out = MD.decide(store, top, rep[0]["id"], {"decisions": {"0": "keep"}, "author": ME})
    assert out["kept"] == 1 and out["impact"]["status"] == "closed"
    assert MD.update(store, top)["totals"]["impacts"] == 0
    # another change of the mock-up: a new gap; applied this time
    _sync(store, mid, {6: ("device", "=CAB+L1-Q1", [["tag", "=CAB+L1-Q1"], ["type", "Motor starter"]])})
    assert MD.update(store, top)["totals"]["impacts"] == 1
    rep = MD.impacts(store, a)["impacts"][0]
    with pytest.raises(ApiError):
        MD.decide(store, top, rep["id"], {"decisions": {"0": "maybe"}})
    out = MD.decide(store, top, rep["id"], {"all": "apply", "author": ME})
    assert out["applied"] == 1 and out["impact"]["status"] == "closed"
    o = _m3d(store, top)["6"]
    assert o["data"]["sync"]["type"] == "Motor starter" and "note" not in o["data"]
    hist = MD.get_object(store, top, q1)["history"]
    assert hist[-1]["source"] == "model3d" and hist[-1]["actor"]["email"] == ME["email"]
    # the object is the mock-up's again: its next change is direct
    _sync(store, mid, {6: ("device", "=CAB+L1-Q1", [["tag", "=CAB+L1-Q1"], ["type", "Relay"]])})
    assert MD.update(store, top)["totals"]["modified"] == 1


def test_an_object_changed_since_the_report_is_not_overwritten(store):
    top, a, mid = _setup(store)
    MD.update(store, top)
    q1 = _m3d(store, top)["6"]["id"]
    MD.apply_changes(store, a, {"changes": [{"op": "modify", "object": {"id": q1, "data": {"note": "1"}}}]})
    _validated(store, a, mid, {})  # -Q1 no longer identified: its deletion is a gap
    _sync(store, mid, {})
    assert MD.update(store, top)["totals"]["impacts"] == 1
    rep = MD.impacts(store, top)["impacts"][0]
    assert [i["op"] for i in rep["items"]] == ["delete"]
    MD.apply_changes(store, a, {"changes": [{"op": "modify", "object": {"id": q1, "data": {"note": "2"}}}]})
    with pytest.raises(ApiError) as exc:
        MD.decide(store, top, rep["id"], {"all": "apply"})
    assert exc.value.code == "CONCURRENT_MODIFICATION"


def test_identification_sync_reset_and_deletion_update_the_model(store):
    from electra_backend import warehouse as W

    top, a, mid = _setup(store)
    MD.update(store, top)
    assert sorted(_m3d(store, top)) == ["5", "6", "7", "8", "9"]
    # the reset empties the model, even with the synchronisations kept (user decision 2026-12-10)
    W.reset_model(store, mid)
    assert _m3d(store, top) == {}
    _sync(store, mid, {6: ("device", "=CAB+L1-Q1", [["tag", "=CAB+L1-Q1"]]), 9: ("wire", "W9", [["from", "A"], ["to", "B"]])})
    MD.update(store, top)  # synchronised again, still nothing validated: still empty
    assert _m3d(store, top) == {}
    # validated again ("By rules" / "Identify" writes a record without "reset"): the mock-up feeds the model again
    _validated(store, a, mid, {"6": {"name": "-Q1", "domain": "electric", "kind": "equipment", "code": "=CAB+L1-Q1", "at": 3}})
    MD.update(store, top)
    assert sorted(_m3d(store, top)) == ["6", "9"]
    RS.remove(store, mid, "doc_s3d")  # its synchronisation removed: the wire leaves, the validated -Q1 stays
    assert list(_m3d(store, top)) == ["6"]
    store.delete_insight_model(mid)  # the mock-up deleted: its objects leave the model
    assert _m3d(store, top) == {}
    assert all(o["kind"] in ("function", "location") for o in MD.view(store, top)["objects"])


def test_update_and_impacts_over_http(store):
    top, a, mid = _setup(store)
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def call(method, path, body=None):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read())

    try:
        st, r = call("POST", f"/model/projects/{a}/update", {})
        assert st == 200 and r["totals"]["added"] == 5
        st, r = call("POST", f"/model/projects/{a}/update", {"mockup_id": "nope"})
        assert st == 404
        # the model with its objects and the names of the sub-categories (EtapX Model, "Objects" tab)
        st, r = call("GET", f"/model/projects/{top}")
        assert st == 200 and isinstance(r["model"]["kind_names"], dict)
        assert {o["kind"] for o in r["model"]["objects"]} >= {"equipment", "terminal", "wire", "rail"}
        st, r = call("GET", f"/model/projects/{top}/impacts")
        assert st == 200 and r["impacts"] == []
        st, r = call("POST", f"/model/projects/{top}/impacts/mi_000000000000", {"all": "apply"})
        assert st == 404
    finally:
        httpd.shutdown()


def test_the_interpretation_attaches_the_objects_and_groups_of_same_named_pieces(store):
    """User request 2026-12-11: the relations of a validated object are those the interpretation gave at validation
    (warehouse.refresh_attachments: scene_attach), not only the = / + of its code; the "Included in" of the locations
    too. A group whose pieces bear the same name (a cable route path "RP1") is one object of the model, not none."""
    top, a, mid = _setup(store)
    store.insert_fl_node(a, "location", {"code": "+ARM"})
    _validated(store, a, mid, {
        "6": {"name": "-Q1", "domain": "electric", "kind": "equipment", "code": "Q1", "rule": "R2", "at": 1},
        "route:RP1": {"name": "RP1", "domain": "mechanic", "kind": "x_route_paths", "code": "RP1", "rule": "M7", "at": 1,
                      "members": ["RP1", "RP1", "RP1"]},
        "12": {"name": "RP1", "domain": "mechanic", "kind": "x_route_paths", "code": "RP1", "rule": "M7", "at": 1},
        "10": {"name": "RP1", "domain": "mechanic", "kind": "x_route_paths", "code": "RP1", "rule": "M7", "at": 1},
        "11": {"name": "RP1", "domain": "mechanic", "kind": "x_route_paths", "code": "RP1", "rule": "M7", "at": 1}})
    _sync(store, mid, {})
    store.set_library_meta(f"scene_attach:{a}", json.dumps({"model_id": mid, "parents": {"+L1": "+ARM"}, "items": {}, "objects": {
        "6": {"function": "=CAB", "location": "+L1", "view": {"name": "-Q1", "index": 6, "kind": "equipment", "label": "Q1"}}}}))
    MD.update(store, top)
    objs = _m3d(store, top)
    assert sorted(objs) == ["10", "6"] and objs["10"]["data"]["members"] == ["RP1", "RP1", "RP1"]
    model = MD.view(store, top)
    fl = {o["data"]["code"]: o["id"] for o in model["objects"] if o["kind"] in ("function", "location")}
    rels = {(x["kind"], x["source"], x["target"]) for x in model["relations"]}
    q1 = objs["6"]["id"]
    assert {("part_of", q1, fl["=CAB"]), ("located_in", q1, fl["+L1"]), ("located_in", fl["+L1"], fl["+ARM"])} <= rels
    assert objs["6"]["data"]["view"]["label"] == "Q1"
