"""The model (lot 1): one model per hierarchy of projects, its objects, relations and journal."""

import json
import urllib.error
import urllib.request

import pytest

from electra_backend import manage as MG
from electra_backend import model as MD
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.store import Store

ME = {"name": "Ingénieur", "email": "eng@example.com"}


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def _tree(store):
    """KSU (top) > A > A1, and KSU > B; OTHER is another hierarchy."""
    top = MG.create_project(store, "KSU")["id"]
    a = MG.create_project(store, "A", parent_id=top)["id"]
    a1 = MG.create_project(store, "A1", parent_id=a)["id"]
    b = MG.create_project(store, "B", parent_id=top)["id"]
    other = MG.create_project(store, "OTHER")["id"]
    return top, a, a1, b, other


def test_one_model_per_hierarchy_at_its_highest_level_project(store):
    top, a, a1, b, other = _tree(store)
    for p in (top, a, a1, b):  # a sub-project with sub-projects of its own has no model of its own
        root, members = MD.hierarchy(store.conn, p)
        assert root == top and set(members) == {top, a, a1, b}
    assert MD.hierarchy(store.conn, other) == (other, [other])
    with pytest.raises(ApiError):
        MD.hierarchy(store.conn, "proj_000000000000")


def test_contributions_objects_relations_and_their_journal(store):
    top, a, a1, b, other = _tree(store)
    r = MD.apply_changes(store, a1, {"author": ME, "source": "input", "changes": [
        {"op": "add", "object": {"kind": "location", "data": {"code": "+ARM1"}, "ref": "arm"}},
        {"op": "add", "object": {"kind": "equipment", "data": {"code": "Q11", "rating_a": 16}, "ref": "q"}},
        {"op": "add", "object": {"kind": "x_disjoncteurs", "data": {"code": "Q12"}}},  # a sub-category of the environment
        {"op": "add", "relation": {"kind": "located_in", "source": "@q", "target": "@arm"}}]})
    assert r["root_project_id"] == top
    q = r["results"][1]["object"]
    # the same model, seen from any project of the hierarchy
    m = MD.view(store, b)
    assert m["counts"] == {"location": 1, "equipment": 1, "x_disjoncteurs": 1} and len(m["relations"]) == 1
    assert MD.view(store, other)["objects"] == []
    # another project of the hierarchy renames it: the same object, changed (identity kept)
    MD.apply_changes(store, b, {"changes": [{"op": "modify", "object": {"id": q, "data": {"code": "Q12", "rating_a": 20}}}]})
    obj = MD.get_object(store, top, q)
    assert obj["origin_project_id"] == a1 and obj["data"] == {"code": "Q12", "rating_a": 20}
    assert [h["op"] for h in obj["history"]] == ["add", "modify"]
    mod = obj["history"][1]
    assert mod["project_id"] == b and mod["before"]["data"]["code"] == "Q11" and mod["after"]["data"]["code"] == "Q12"
    assert obj["history"][0]["actor"]["email"] == ME["email"] and obj["history"][0]["source"] == "input"
    assert mod["version"] is None  # everything in progress (decision A): nothing published yet
    # a modification that changes nothing is not journalled
    MD.apply_changes(store, b, {"changes": [{"op": "modify", "object": {"id": q, "data": {"rating_a": 20}}}]})
    assert len(MD.get_object(store, top, q)["history"]) == 2
    # deleting an object deletes its relations, journalled
    MD.apply_changes(store, a, {"changes": [{"op": "delete", "object": {"id": q}}]})
    assert MD.view(store, top)["relations"] == []
    ops = [(c["target"], c["op"]) for c in MD.changes(store, top)["changes"][:2]]
    assert ops == [("object", "delete"), ("relation", "delete")]
    assert [c["project_id"] for c in MD.changes(store, a, own=True)["changes"]] == [a, a]
    assert MD.get_object(store, top, q)["deleted_at"]


def test_changes_are_all_or_nothing_and_checked(store):
    top, a, a1, b, other = _tree(store)
    x = MD.apply_changes(store, other, {"changes": [{"op": "add", "object": {"kind": "cable", "data": {"code": "W1"}}}]})["results"][0]["object"]
    bad = [
        [{"op": "add", "object": {"kind": "spaceship"}}],
        [{"op": "add", "object": {"kind": "cable", "data": "W1"}}],
        [{"op": "modify", "object": {"id": x, "data": {"code": "W2"}}}],  # an object of another model
        [{"op": "add", "relation": {"kind": "teleports", "source": x, "target": x}}],
        [{"op": "add", "object": {"kind": "cable", "ref": "c"}}, {"op": "add", "relation": {"kind": "connects", "source": "@c", "target": "@c"}}],
        [{"op": "add", "relation": {"kind": "connects", "source": "@nope", "target": x}}],
        [{"op": "explode", "object": {}}],
    ]
    for changes in bad:
        with pytest.raises(ApiError):
            MD.apply_changes(store, a, {"changes": changes})
    with pytest.raises(ApiError):
        MD.apply_changes(store, a, {"changes": []})
    with pytest.raises(ApiError):
        MD.apply_changes(store, a, {"source": "rumour", "changes": [{"op": "add", "object": {"kind": "cable"}}]})
    assert MD.view(store, top)["objects"] == [] and MD.changes(store, top)["changes"] == []  # nothing half-made


def test_moving_a_project_moves_its_contribution_and_a_purge_removes_it(store):
    top, a, a1, b, other = _tree(store)
    w = MD.apply_changes(store, a1, {"changes": [{"op": "add", "object": {"kind": "wire", "data": {"code": "1"}}}]})["results"][0]["object"]
    MG.set_meta(store, a, {"parent_id": other})  # A (and A1 under it) now belong to OTHER's hierarchy
    assert MD.view(store, top)["objects"] == []
    assert [o["id"] for o in MD.view(store, other)["objects"]] == [w]
    store.archive_project(a1)
    store.purge_project(a1)
    assert MD.view(store, other)["objects"] == [] and MD.changes(store, other)["changes"] == []


def test_functions_and_locations_of_etapx_model_are_objects_of_the_model(store):
    top, a, a1, b, other = _tree(store)
    f = store.insert_fl_node(a, "plant", {"code": "=PUMP1", "label": "Pompe 1", "origin": "reference", "reference_id": "pump"})
    loc = store.insert_fl_node(a, "location", {"code": "+ARM1", "plant": "=PUMP1"})
    m = MD.view(store, b)
    got = {o["data"]["code"]: o for o in m["objects"]}
    assert got["=PUMP1"]["kind"] == "function" and got["=PUMP1"]["data"]["reference_id"] == "pump"
    assert got["+ARM1"]["kind"] == "location" and got["+ARM1"]["data"]["plant"] == "=PUMP1" and got["+ARM1"]["origin_project_id"] == a
    fid = got["=PUMP1"]["id"]
    store.update_fl_node(f["id"], {"label": "Pompe de relevage"})
    hist = MD.get_object(store, top, fid)["history"]
    assert [h["op"] for h in hist] == ["add", "modify"] and hist[1]["source"] == "fl_nodes"
    assert MD.get_object(store, top, fid)["data"]["label"] == "Pompe de relevage"  # the same object
    store.delete_fl_node(loc["id"])
    assert [o["data"]["code"] for o in MD.view(store, top)["objects"]] == ["=PUMP1"]
    # a database made before the model: its functions and locations become objects when it opens
    store.conn.executescript("DROP TABLE model_objects; DROP TABLE model_relations; DROP TABLE model_changes;")
    MD.ensure_schema(store.conn)
    assert [o["data"]["code"] for o in MD.view(store, top)["objects"]] == ["=PUMP1"]


def test_the_model_over_http(store):
    top, a, a1, b, other = _tree(store)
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
        st, r = call("POST", f"/model/projects/{a1}/changes", {"changes": [{"op": "add", "object": {"kind": "cable", "data": {"code": "W1"}}}]})
        assert st == 200 and r["root_project_id"] == top
        oid = r["results"][0]["object"]
        st, r = call("GET", f"/model/projects/{b}?kinds=cable")
        assert st == 200 and [o["id"] for o in r["model"]["objects"]] == [oid]
        st, r = call("GET", f"/model/projects/{top}/objects/{oid}")
        assert st == 200 and r["object"]["history"][0]["op"] == "add"
        st, r = call("GET", f"/model/projects/{other}/objects/{oid}")
        assert st == 404
        st, r = call("GET", f"/model/projects/{top}/changes?limit=5")
        assert st == 200 and len(r["changes"]) == 1
        st, r = call("POST", f"/model/projects/{a}/changes", {"changes": [{"op": "add", "object": {"kind": "nope"}}]})
        assert st == 400
        st, r = call("DELETE", f"/model/projects/{a}", {})
        assert st in (404, 405)
    finally:
        httpd.shutdown()


def test_the_whole_model_is_reset_from_its_highest_level_project(store):
    """Every 3D mock-up of the hierarchy reset at once (warehouse.reset_hierarchy), from the top project only."""
    import os

    from electra_backend import warehouse as W
    from electra_backend.insight3d import analyse_glb

    top, a, a1, b, other = _tree(store)
    data = open(os.path.join(os.path.dirname(__file__), "fixtures", "atelier_demo.glb"), "rb").read()
    for p in (a, b):
        store.add_insight_model(f"{p}.glb", data, analyse_glb(data), p)
    store.insert_fl_node(a, "plant", {"code": "=P1", "source": "scene3d"})
    store.insert_fl_node(b, "location", {"code": "+R1", "source": "scene3d"})
    store.insert_fl_node(b, "location", {"code": "+HAND"})  # typed by hand: not from the scene, kept
    with pytest.raises(ApiError):  # not from a sub-project
        W.reset_hierarchy(store, a)
    r = W.reset_hierarchy(store, top)
    assert r["projects"] == 4 and len(r["models"]) == 2 and r["totals"]["deleted"] == 2
    assert {m["project_id"] for m in r["models"]} == {a, b}
    assert [o["data"]["code"] for o in MD.view(store, top)["objects"]] == ["+HAND"]  # the model follows
    assert W.reset_hierarchy(store, other)["models"] == []
