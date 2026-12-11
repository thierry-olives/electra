"""EtapX Model: functions "=" (QET "plant") and locations "+", two independent
IEC 81346 aspects (create, edit, delete), the project's 3D scene and the AI assistant.
Renames / reassignments of codes in use run through the pipeline tool
rename_function_location (Command + Revision, undoable)."""

import json
import os
import urllib.error
import urllib.request

import pytest

from electra_backend import warehouse as W
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.importer import import_qet_file
from electra_backend.insight3d import analyse_glb
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "qet_features.qet")
GLB = os.path.join(HERE, "fixtures", "atelier_demo.glb")
K1 = "{k1-0000-0000-0000-000000000002}"
H1 = "{h1-0000-0000-0000-000000000006}"


def _members(store, pid):
    """EtapX Model's tree reads the model (user report 2026-12-05): the objects "By rules" validates -- validated here
    as 3DInsight's "By rules" does, then the tree."""
    from electra_backend import scene_identify as SI

    p = SI.identify(store, pid, max_objects=None, potentials=False)
    keys = [o["key"] for o in p.get("objects") or [] if o.get("status") != "validated"]
    if keys:
        SI.apply(store, pid, {"keys": keys})
    return W.scene_members(store, pid)


@pytest.fixture
def rig():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, FIXTURE)
    yield store, pipeline, pid
    store.close()


def _fns(store, pid):
    return {p["code"]: p for p in W.list_locations(store, pid)["plants"]}


def _locs(store, pid):
    return {l["code"]: l for l in W.list_locations(store, pid)["locations"]}


def _eff(store, pid):
    """(effective function, effective location) of every element, by reference."""
    out = {}
    for d in store.load_project(pid).diagrams:
        for dev in d.devices:
            if dev.reference:
                out[dev.reference] = (dev.informations.get("plant", "") or d.attrs.get("plant", ""),
                                      dev.informations.get("location", "") or d.attrs.get("locmach", ""))
    return out


def _glb(store, pid=None):
    data = open(GLB, "rb").read()
    return store.add_insight_model("atelier.glb", data, analyse_glb(data), pid)


def test_two_independent_lists(rig):
    store, pipeline, pid = rig
    d = W.list_locations(store, pid)
    assert [p["code"] for p in d["plants"]] == ["=A1"] and [l["code"] for l in d["locations"]] == ["+CAB1"]
    a1, cab1 = d["plants"][0], d["locations"][0]
    assert a1["devices"] == 6 and a1["folios"] == 2 and not a1["declared"]
    assert a1["locations"] == [{"code": "+CAB1", "devices": 6}] and cab1["plants"] == [{"code": "=A1", "devices": 6}]
    # a location holds devices of several functions: H1 belongs to another function, same cabinet
    assert pipeline.execute(pid, "set_element_info", {"device_id": H1, "informations": {"plant": "=SECOURS"}})["ok"]
    cab1 = _locs(store, pid)["+CAB1"]
    assert cab1["plants"] == [{"code": "=A1", "devices": 5}, {"code": "=SECOURS", "devices": 1}] and cab1["devices"] == 6
    # a function / location can exist before any device uses it; no function needed for a location
    W.create(store, pid, {"kind": "plant", "code": "=REFROID", "label": "Refroidissement"})
    W.create(store, pid, {"kind": "location", "code": "+TGBT", "plant": "=IGNORED", "description": "Local TGBT"})
    assert _fns(store, pid)["=REFROID"]["declared"] and _fns(store, pid)["=REFROID"]["devices"] == 0
    assert _locs(store, pid)["+TGBT"]["description"] == "Local TGBT" and "=IGNORED" not in _fns(store, pid)


def test_create_validation(rig):
    store, _, pid = rig
    W.create(store, pid, {"kind": "plant", "code": "=B2"})
    with pytest.raises(ApiError, match="already exists"):
        W.create(store, pid, {"kind": "plant", "code": " =B2 "})
    W.create(store, pid, {"kind": "location", "code": "=B2"})  # another aspect: allowed
    with pytest.raises(ApiError, match="must not be empty"):
        W.create(store, pid, {"kind": "plant", "code": "  "})
    with pytest.raises(ApiError, match="kind"):
        W.create(store, pid, {"kind": "zone", "code": "Z"})


def test_rename_location_everywhere_needs_confirm_and_is_a_revision(rig):
    store, pipeline, pid = rig
    assert pipeline.execute(pid, "set_element_info", {"device_id": H1, "informations": {"plant": "=SECOURS"}})["ok"]
    head = store.get_head_revision_id(pid)
    body = {"kind": "location", "code": "+CAB1", "changes": {"code": "+CAB9"}}
    with pytest.raises(ApiError) as e:
        W.update(store, pipeline, pid, body)
    assert e.value.code == "APPROVAL_REQUIRED" and store.get_head_revision_id(pid) == head
    out = W.update(store, pipeline, pid, {**body, "confirm": True})
    assert out["change"]["status"] == "committed" and out["change"]["folios"] == 2
    eff = _eff(store, pid)
    assert {l for _, l in eff.values()} == {"+CAB9"}  # every function: the place is renamed
    assert eff["H1"] == ("=SECOURS", "+CAB9") and eff["K1"] == ("=A1", "+CAB9")  # functions untouched
    assert set(_locs(store, pid)) == {"+CAB9"} and _locs(store, pid)["+CAB9"]["declared"]
    assert store.get_change_history(pid)[0]["command"]["tool_name"] == "rename_function_location"
    pipeline.undo(pid)
    assert {l for _, l in _eff(store, pid).values()} == {"+CAB1"}


def test_rename_function_keeps_locations(rig):
    store, pipeline, pid = rig
    assert pipeline.execute(pid, "set_element_info", {"device_id": K1, "informations": {"location": "+CAB2"}})["ok"]
    W.update(store, pipeline, pid, {"kind": "plant", "code": "=A1", "changes": {"code": "=POMPAGE"}, "confirm": True})
    eff = _eff(store, pid)
    assert {p for p, _ in eff.values()} == {"=POMPAGE"} and eff["K1"][1] == "+CAB2" and eff["S1"][1] == "+CAB1"


def test_rename_into_an_existing_code_is_refused(rig):
    store, pipeline, pid = rig
    W.create(store, pid, {"kind": "location", "code": "+CAB2"})
    with pytest.raises(ApiError, match="already exists"):
        W.update(store, pipeline, pid, {"kind": "location", "code": "+CAB1", "changes": {"code": "+CAB2"}, "confirm": True})


def test_rename_declared_code_not_in_use_changes_no_model(rig):
    store, pipeline, pid = rig
    W.create(store, pid, {"kind": "plant", "code": "=B2"})
    head = store.get_head_revision_id(pid)
    out = W.update(store, pipeline, pid, {"kind": "plant", "code": "=B2", "changes": {"code": "=B3", "label": "Bât"}})
    assert out["change"] is None and out["node"]["code"] == "=B3" and store.get_head_revision_id(pid) == head


def test_delete(rig):
    store, pipeline, pid = rig
    W.create(store, pid, {"kind": "plant", "code": "=B2"})
    W.create(store, pid, {"kind": "location", "code": "+L1"})
    W.delete(store, pipeline, pid, {"kind": "location", "code": "+L1"})
    W.delete(store, pipeline, pid, {"kind": "plant", "code": "=B2"})
    assert "=B2" not in _fns(store, pid) and "+L1" not in _locs(store, pid)
    with pytest.raises(ApiError) as e:
        W.delete(store, pipeline, pid, {"kind": "plant", "code": "=B2"})
    assert e.value.code == "NOT_FOUND"


def test_delete_in_use_needs_reassignment(rig):
    store, pipeline, pid = rig
    W.update(store, pipeline, pid, {"kind": "location", "code": "+CAB1", "changes": {"label": "Armoire 1"}})
    W.create(store, pid, {"kind": "location", "code": "+CAB2"})
    with pytest.raises(ApiError) as e:
        W.delete(store, pipeline, pid, {"kind": "location", "code": "+CAB1"})
    assert e.value.code == "STRUCTURAL_CONFLICT" and "reassign" in e.value.message
    body = {"kind": "location", "code": "+CAB1", "reassign_to": {"code": "+CAB2"}}
    with pytest.raises(ApiError) as e:
        W.delete(store, pipeline, pid, body)
    assert e.value.code == "APPROVAL_REQUIRED"
    assert W.delete(store, pipeline, pid, {**body, "confirm": True})["change"]["status"] == "committed"
    locs = _locs(store, pid)
    assert "+CAB1" not in locs and locs["+CAB2"]["devices"] == 6 and locs["+CAB2"]["label"] == "Armoire 1"  # merged


def test_old_records_filed_under_a_function_become_plain_locations(tmp_path):
    path = str(tmp_path / "db.sqlite")
    store = Store(path)
    pid = import_qet_file(store, FIXTURE)
    store.insert_fl_node(pid, "location", {"plant": "=A1", "code": "+CAB1", "label": "Armoire"})
    store.insert_fl_node(pid, "location", {"plant": "=B2", "code": "+CAB1", "description": "même armoire"})
    store.close()
    store = Store(path)  # migration at start-up
    rows = [r for r in store.list_fl_nodes(pid) if r["kind"] == "location"]
    assert [(r["plant"], r["code"], r["label"], r["description"]) for r in rows] == [("", "+CAB1", "Armoire", "même armoire")]
    store.close()


def test_rename_tool_is_bulk_and_validated(rig):
    store, pipeline, pid = rig
    r = pipeline.execute(pid, "rename_function_location", {"kind": "plant", "old": "=NOPE", "new": "=X"})
    assert not r["ok"] and r["errors"][0]["code"] == "NOT_FOUND"
    r = pipeline.execute(pid, "rename_function_location", {"kind": "plant", "old": "=A1", "new": " "})
    assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"
    r = pipeline.execute(pid, "rename_function_location", {"kind": "plant", "old": "=A1", "new": "=X"})
    assert r["status"] == "committed" and r["data"]["folios"] == ["1", "2"]
    r = pipeline.execute(pid, "rename_function_location", {"kind": "location", "old": "+CAB1", "new": "+C", "all_plants": True})
    assert r["status"] == "committed" and {l for _, l in _eff(store, pid).values()} == {"+C"}


def test_purge_removes_the_nodes(rig):
    store, _, pid = rig
    W.create(store, pid, {"kind": "plant", "code": "=B2"})
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.list_fl_nodes(pid) == []


# ---- the project's 3D scene (no GLB to pick) ------------------------------------------------


def test_scene_is_the_project_model_or_its_parents(rig):
    store, _, pid = rig
    assert W.list_locations(store, pid)["scene"] is None
    from electra_backend import manage as G

    dc = G.create_project(store, "DC-001", "manage")["id"]
    G.set_meta(store, pid, {"parent_id": dc})
    m = _glb(store, dc)  # associated with the parent project only
    d = W.list_locations(store, pid)
    assert d["scene"]["model"]["id"] == m["id"] and d["scene"]["inherited"] and d["scene"]["owner_project_id"] == dc
    own = _glb(store, pid)  # the project's own model wins
    d = W.list_locations(store, pid)
    assert d["scene"]["model"]["id"] == own["id"] and not d["scene"]["inherited"]
    assert "=A1+CAB1 Armoire électrique" in [o["name"] for o in d["scene_objects"]]
    loc = _locs(store, pid)["+CAB1"]
    assert loc["object"]["name"] == "=A1+CAB1 Armoire électrique" and loc["object"]["auto"]
    W.update(store, None, pid, {"kind": "location", "code": "+CAB1", "changes": {"scene_node": "Moteur M1"}})
    loc = _locs(store, pid)["+CAB1"]
    assert loc["object"]["name"] == "Moteur M1" and not loc["object"]["auto"]
    W.create(store, pid, {"kind": "plant", "code": "=ZZ"})
    assert _fns(store, pid)["=ZZ"]["object"] is None
    # deleting the 3D models: the records stay
    store.delete_insight_model(own["id"])
    store.delete_insight_model(m["id"])
    assert W.list_locations(store, pid)["scene"] is None and _locs(store, pid)["+CAB1"]["declared"]


def test_match_object_rules():
    sc = {"objects": [{"index": i, "name": n} for i, n in enumerate(["Atelier", "TGBT", "=A1+CAB1 Armoire", "Skid pompe P101"])]}
    assert W.match_object(sc, "+TGBT")["name"] == "TGBT"
    assert W.match_object(sc, "=B", label="Atelier")["name"] == "Atelier"
    assert W.match_object(sc, "+CAB1")["name"] == "=A1+CAB1 Armoire"
    assert W.match_object(sc, "=A1") is None  # the cabinet object is not the function =A1
    assert W.match_object(sc, "+P101")["name"] == "Skid pompe P101"
    assert W.match_object(sc, "+X1") is None and W.match_object(None, "=A1") is None


# ---- the AI assistant: proposals applied by the person -------------------------------------


def test_ai_actions_validate_and_apply(rig):
    store, pipeline, pid = rig
    acts = [{"op": "create", "kind": "plant", "code": "=REFROID", "label": "Refroidissement"},
            {"op": "create", "kind": "location", "code": "+TGBT"},
            {"op": "update", "kind": "location", "code": "+CAB1", "changes": {"label": "Armoire 1"}}]
    notes = W.validate_actions(store, pid, acts)
    assert [n["fr"] for n in notes][:2] == ["Créer la fonction =REFROID « Refroidissement »", "Créer la localisation +TGBT"]
    assert "=REFROID" not in _fns(store, pid)  # nothing applied by the validation
    with pytest.raises(ApiError, match="already exists"):
        W.validate_actions(store, pid, [{"op": "create", "kind": "plant", "code": "=A1"}])
    with pytest.raises(ApiError, match="reassign_to"):
        W.validate_actions(store, pid, [{"op": "delete", "kind": "location", "code": "+CAB1"}])
    with pytest.raises(ApiError, match="op must be"):
        W.validate_actions(store, pid, [{"op": "drop", "kind": "plant", "code": "=A1"}])
    W.apply_actions(store, pipeline, pid, acts)
    assert _fns(store, pid)["=REFROID"]["label"] == "Refroidissement" and _locs(store, pid)["+CAB1"]["label"] == "Armoire 1"
    W.apply_actions(store, pipeline, pid, [{"op": "delete", "kind": "location", "code": "+CAB1",
                                            "reassign_to": {"code": "+TGBT"}}],
                    actor={"kind": "agent", "session_id": "s1", "on_behalf_of_user": None})
    assert {l for _, l in _eff(store, pid).values()} == {"+TGBT"}
    assert json.loads(store.get_change_history(pid)[0]["command"]["actor_json"])["kind"] == "agent"


def test_assistant_tools_offline(rig):
    from electra_backend.assistant.agent import Assistant

    store, pipeline, pid = rig
    a = Assistant(store, pipeline)
    sid = a.open_session(pid, "u")["id"]
    out = a.send(sid, "Quelles sont les fonctions et les localisations ?", module="warehouse")
    assert "Fonctions (=)" in out["reply"] and "+CAB1" in out["reply"] and not out["proposals"]
    out = a.send(sid, "Crée la fonction =REFROID « Refroidissement »", module="warehouse")
    (p,) = out["proposals"]
    assert p["kind"] == "warehouse" and p["notes"] == ["Créer la fonction =REFROID « Refroidissement »"]
    assert "=REFROID" not in _fns(store, pid)  # a proposal only
    assert a.decide(sid, p["command_id"], True)["result"]["ok"] and _fns(store, pid)["=REFROID"]["label"] == "Refroidissement"
    with pytest.raises(ApiError):
        a.decide(sid, p["command_id"], True)  # decided once
    out = a.send(sid, "Crée la localisation +TGBT", module="warehouse")
    assert out["proposals"][0]["notes"] == ["Créer la localisation +TGBT"]
    out = a.send(sid, "Renomme la localisation +CAB1 en +CAB9", module="warehouse")
    (p,) = out["proposals"]
    assert "6 appareil(s) et 2 folio(s)" in p["notes"][0]
    assert a.decide(sid, p["command_id"], False)["result"]["ok"]  # rejected: nothing changes
    assert "+CAB1" in _locs(store, pid)
    # "fonction" without an "=" code is not taken for a function of the project (catalog functions)
    out = a.send(sid, "Crée la fonction de pompage", module="warehouse")
    assert not out["proposals"]


def test_assistant_tool_definitions():
    from electra_backend.assistant.agent import tool_definitions

    tools = {t["name"]: t for t in tool_definitions()}
    assert {"get_locations", "propose_location_changes"} <= set(tools)
    assert "never a function" in tools["get_locations"]["description"]


# ---- HTTP -------------------------------------------------------------------


@pytest.fixture
def server(rig):
    store, pipeline, pid = rig
    httpd = serve(store, port=0)
    yield f"http://127.0.0.1:{httpd.server_address[1]}", store, pid
    httpd.shutdown()


def _req(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_http_routes(server):
    base, store, pid = server
    url = f"{base}/warehouse/projects/{pid}/locations"
    st, r = _req(url)
    assert st == 200 and r["plants"][0]["code"] == "=A1" and r["locations"][0]["code"] == "+CAB1" and r["totals"]["devices"] == 6
    st, r = _req(url + "/create", {"kind": "plant", "code": "=B2"})
    assert st == 200 and r["node"]["code"] == "=B2"
    st, r = _req(url + "/create", {"kind": "plant", "code": "=B2"})
    assert st == 409
    st, r = _req(url + "/update", {"kind": "plant", "code": "=A1", "changes": {"code": "=A9"}})
    assert st == 400 and r["errors"][0]["code"] == "APPROVAL_REQUIRED"
    st, r = _req(url + "/update", {"kind": "plant", "code": "=A1", "changes": {"code": "=A9"}, "confirm": True})
    assert st == 200 and r["change"]["status"] == "committed"
    st, r = _req(url + "/delete", {"kind": "plant", "code": "=B2"})
    assert st == 200 and r["deleted"]
    st, r = _req(f"{base}/warehouse/projects/proj_nope/locations")
    assert st == 404


# ---- functions / locations identified from the 3D scene (scene_identify.py) ----------------------


def test_classify_object_names():
    from electra_backend.scene_identify import classify

    assert classify("=A1+CAB1 Armoire électrique")["kind"] == "location"  # a cabinet is never a function
    assert classify("Atelier")["kind"] == "location" and classify("TGBT")["kind"] == "location"
    assert classify("Local onduleur")["kind"] == "location"  # a room named after what it holds
    ups = classify("Onduleur salle serveur")
    assert ups["kind"] == "plant" and ups["candidates"]["ref.ups"][0] >= 0.85
    assert max(classify("Pompe à chaleur")["candidates"].items(), key=lambda kv: kv[1][0])[0] == "ref.hvac_unit_feeder"
    assert "ref.power_factor_correction" in classify("Batterie de condensateurs")["candidates"]
    assert "ref.battery_storage" not in classify("Batterie de condensateurs")["candidates"]
    assert classify("Sol")["kind"] is None and classify("Tuyauterie")["kind"] is None

    def best(name):
        return max(classify(name)["candidates"].items(), key=lambda kv: kv[1][0])

    # breakers: a feeder function; a residual-current breaker / the main breaker are more specific
    q = classify("Disjoncteur Q11")
    assert q["kind"] == "plant" and q["mnemonic"] == "FDR" and best("Disjoncteur Q11") == ("ref.feeder_breaker", (0.9, "disjoncteur"))
    assert best("Disjoncteur différentiel 30 mA")[0] == "ref.rcd_protection"
    assert best("Disjoncteur général")[0] == "ref.main_incomer" and classify("Disjoncteur général")["mnemonic"] == "INC"
    assert classify("TGBT")["kind"] == "location"  # the switchboard stays a location
    # MV delivery and access control: no reference function with certainty -> project-specific
    hta = classify("Arrivée réseau HTA")
    assert hta["kind"] == "plant" and hta["mnemonic"] == "HTA" and best("Arrivée réseau HTA")[0] == "ref.main_incomer"
    assert best("Arrivée réseau HTA")[1][0] < 0.85
    assert classify("Local HTA")["kind"] == "location" and classify("Cellule HTA RMU")["kind"] == "location"
    acs = classify("Contrôle d'accès")
    assert acs["kind"] == "plant" and acs["mnemonic"] == "ACS" and best("Contrôle d'accès")[1][0] < 0.85


def test_identify_from_the_scene_is_a_proposal(rig):
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    with pytest.raises(ApiError):
        SI.identify(store, pid)  # no 3D scene
    _glb(store, pid)
    before = W.list_locations(store, pid)
    p = SI.identify(store, pid)
    items = {i["key"]: i for i in p["items"]}
    assert W.list_locations(store, pid)["plants"] == before["plants"]  # nothing written
    atelier, cab, pump, a1 = items["location:0"], items["location:2"], items["plant:3"], items["plant:2:="]
    assert (atelier["code"], atelier["status"], atelier["object"]["name"]) == ("+ATELIER", "new", "Atelier")
    assert cab["code"] == "+CAB1" and cab["status"] == "linked"  # the existing location already shown on it
    assert a1["code"] == "=A1" and a1["status"] == "exists" and a1["object"] is None and a1["location"] == "+CAB1"
    # the pump skid: no reference function with certainty -> project-specific, with the candidates
    assert pump["code"] == "=PU1" and pump["origin"] == "project" and pump["reference_id"] == ""
    assert pump["label"] == "Skid pompe P1" and pump["location"] == "+ATELIER"
    assert [c["id"] for c in pump["candidates"]][:2] == ["ref.pump_level_control", "ref.booster_pump"]
    assert all(c["score"] < SI.REF_THRESHOLD for c in pump["candidates"]) and len(pump["candidates"]) <= 5
    assert "Moteur M1" in pump["components"] and "spécifique au projet" in pump["justification"]
    assert "Moteur M1" not in p["unrecognized"] and "Sol" in p["unrecognized"]  # a component is not "unknown"
    assert atelier["functions"] == ["=PU1"]


def test_identify_apply_creates_marks_and_links_to_the_3d_objects(rig):
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    r = SI.apply(store, pid, {"keys": ["plant:3"], "codes": {"plant:3": "POMPAGE"}})
    assert r["created"] == ["+ATELIER", "=POMPAGE"]  # its new location comes with it
    fn, loc = _fns(store, pid)["=POMPAGE"], _locs(store, pid)["+ATELIER"]
    assert fn["origin"] == "project" and fn["scene_node"] == "Skid pompe P1" and fn["object"]["name"] == "Skid pompe P1"
    assert loc["scene_node"] == "Atelier" and loc["object"]["index"] == 0
    assert fn["locations"] == [{"code": "+ATELIER", "devices": 0, "planned": True}]
    assert loc["plants"] == [{"code": "=POMPAGE", "devices": 0, "planned": True}]
    prop = fn["proposal"]  # the proposal is kept with the function
    assert prop["source"] == "scene3d" and prop["object"]["name"] == "Skid pompe P1" and prop["candidates"][0]["id"] == "ref.pump_level_control"
    assert "justification" in prop and prop["model"]["name"] == "atelier.glb"
    # identified again: everything is there
    again = {i["key"]: i for i in SI.identify(store, pid)["items"]}
    assert again["plant:3"]["status"] == "linked" and again["plant:3"]["code"] == "=POMPAGE"
    assert again["location:0"]["status"] == "linked"
    with pytest.raises(ApiError):
        SI.apply(store, pid, {"keys": ["plant:99"]})
    # the person picks one of the reference functions: taken as is
    r = W.update(store, pipeline, pid, {"kind": "plant", "code": "=POMPAGE", "changes": {"reference_id": "ref.booster_pump"}})
    fn = _fns(store, pid)["=POMPAGE"]
    assert fn["origin"] == "reference" and fn["reference"]["id"] == "ref.booster_pump" and fn["label"] == "Surpresseur sur pressostat"
    assert fn["proposal"]["chosen"]["reference_id"] == "ref.booster_pump" and len(fn["proposal"]["candidates"]) == 5
    W.update(store, pipeline, pid, {"kind": "plant", "code": "=POMPAGE", "changes": {"reference_id": ""}})
    assert _fns(store, pid)["=POMPAGE"]["origin"] == "project"
    with pytest.raises(ApiError):
        W.update(store, pipeline, pid, {"kind": "plant", "code": "=POMPAGE", "changes": {"reference_id": "ref.nope"}})
    with pytest.raises(ApiError):
        W.update(store, pipeline, pid, {"kind": "location", "code": "+ATELIER", "changes": {"reference_id": "ref.ups"}})


def test_identify_takes_a_reference_function_as_is(rig):
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    # an object named like an equipment with a certain reference function (renamed in the summary)
    nodes[5]["name"] = "Onduleur ASI 1"
    nodes[5]["parent"] = 0
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    it = next(i for i in SI.identify(store, pid)["items"] if i.get("object") and i["object"]["name"] == "Onduleur ASI 1")
    assert it["origin"] == "reference" and it["reference_id"] == "ref.ups" and it["code"] == "=UPS1"
    assert it["label"] == "Alimentation sans interruption (onduleur)" and it["description"]
    SI.apply(store, pid, {"keys": [it["key"]], "lang": "en"})
    fn = _fns(store, pid)["=UPS1"]
    assert fn["origin"] == "reference" and fn["label"] == "Uninterruptible power supply (UPS)"


def test_ai_identify_action(rig):
    from electra_backend.assistant.agent import Assistant, tool_definitions

    store, pipeline, pid = rig
    _glb(store, pid)
    notes = W.validate_actions(store, pid, [{"op": "identify", "keys": ["plant:3"]}])
    assert notes[0]["fr"].startswith("Créer la localisation +ATELIER") and "spécifique au projet" in notes[1]["fr"]
    with pytest.raises(ApiError):
        W.validate_actions(store, pid, [{"op": "identify", "keys": ["plant:42"]}])
    assert "identify_scene_functions" in {t["name"] for t in tool_definitions()}
    a = Assistant(store, pipeline)
    sid = a.open_session(pid, "u")["id"]
    out = a.send(sid, "Identifie les fonctions de la scène 3D", module="warehouse")
    assert "=PU1" in out["reply"] and "+ATELIER" in out["reply"]
    (p,) = out["proposals"]
    assert "=PU1" not in _fns(store, pid)  # a proposal only
    assert a.decide(sid, p["command_id"], True)["result"]["ok"]
    assert _fns(store, pid)["=PU1"]["origin"] == "project" and _locs(store, pid)["+ATELIER"]["declared"]


def test_http_identify(server):
    base, store, pid = server
    st, r = _req(f"{base}/warehouse/projects/{pid}/identify", {})
    assert st == 404  # no 3D scene yet
    _glb(store, pid)
    st, r = _req(f"{base}/warehouse/projects/{pid}/identify", {})
    assert st == 200 and r["counts"]["functions"] == 2 and r["threshold"] == 0.85
    st, r = _req(f"{base}/warehouse/projects/{pid}/identify/apply", {"keys": ["location:0"]})
    assert st == 200 and r["created"] == ["+ATELIER"]


def test_location_labels_follow_the_language_of_the_person():
    from electra_backend.scene_identify import location_label as L

    assert L("Atelier", "fr") == {"label": "Atelier", "code_base": "ATELIER", "translated": False}  # already French
    assert L("Atelier", "en")["label"] == "Workshop" and L("Atelier", "en")["code_base"] == "WORKSHOP"
    assert L("Salle électrique 2", "en")["label"] == "Electrical room 2"
    assert L("Electrical room 2", "fr")["label"] == "Local électrique 2" and L("Electrical room 2", "en")["label"] == "Electrical room 2"
    assert L("Bâtiment A", "de")["label"] == "Gebäude A" and L("Bâtiment A", "es")["label"] == "Edificio A"
    assert L("=A1+CAB1 Armoire électrique", "it")["label"] == "Armadio elettrico"
    assert L("TGBT", "en") == {"label": "Main LV switchboard", "code_base": "TGBT", "translated": True}  # the acronym stays the code
    ja = L("Atelier", "ja")
    assert ja["label"] == "作業場" and ja["code_base"] == "WORKSHOP"  # codes stay in latin letters
    # words that cannot be translated are kept, in parentheses, with the original name
    assert L("Atelier mécanique nord", "en")["label"] == "Workshop (Atelier mécanique nord)"
    assert L("Skid pompe P1", "en")["label"] == "Skid pompe P1"  # not a kind of place: unchanged


def test_identify_creates_the_locations_in_the_current_language(rig):
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    items = {i["key"]: i for i in SI.identify(store, pid, "en")["items"]}
    assert (items["location:0"]["code"], items["location:0"]["label"]) == ("+WORKSHOP", "Workshop")
    assert "Label in the interface language: “Workshop”" in items["location:0"]["justification_en"]
    assert items["plant:3"]["location"] == "+WORKSHOP"
    assert SI.identify(store, pid)["items"][0]["label"] == "Atelier"  # French by default
    r = SI.apply(store, pid, {"keys": ["plant:3"], "lang": "de"})
    assert r["created"] == ["+WERKSTATT", "=PU1"]
    loc = _locs(store, pid)["+WERKSTATT"]
    assert loc["label"] == "Werkstatt" and loc["object"]["name"] == "Atelier"
    assert _fns(store, pid)["=PU1"]["locations"] == [{"code": "+WERKSTATT", "devices": 0, "planned": True}]
    # the assistant's identify action carries the language too; an object already shown keeps its location
    notes = W.validate_actions(store, pid, [{"op": "identify", "keys": ["location:0"], "lang": "es"}])
    assert notes[0]["fr"] == "Compléter la localisation +WERKSTATT « Werkstatt », objet 3D « Atelier »"


def test_delete_a_selection_of_functions_and_locations(rig):
    store, pipeline, pid = rig
    for kind, code in (("plant", "=B1"), ("plant", "=B2"), ("location", "+L1"), ("location", "+L2"), ("location", "+TGBT")):
        W.create(store, pid, {"kind": kind, "code": code})
    # unused ones: deleted with their record, both aspects in one call
    r = W.delete_many(store, pipeline, pid, {"items": [{"kind": "plant", "code": "=B1"}, {"kind": "location", "code": "+L1"},
                                                        {"kind": "location", "code": "+L1"}]})
    assert r["deleted"] == [{"kind": "plant", "code": "=B1"}, {"kind": "location", "code": "+L1"}] and not r["changes"]
    assert "=B1" not in _fns(store, pid) and "+L1" not in _locs(store, pid)
    sel = [{"kind": "plant", "code": "=B2"}, {"kind": "location", "code": "+CAB1"}, {"kind": "location", "code": "+L2"}]
    before = W.list_locations(store, pid)
    # +CAB1 is used: nothing changes without a target or keep_used, or without confirmation
    with pytest.raises(ApiError) as e:
        W.delete_many(store, pipeline, pid, {"items": sel})
    assert e.value.code == "STRUCTURAL_CONFLICT" and "+CAB1" in e.value.message
    with pytest.raises(ApiError) as e:
        W.delete_many(store, pipeline, pid, {"items": sel, "reassign_to": {"location": "+TGBT"}})
    assert e.value.code == "APPROVAL_REQUIRED"
    with pytest.raises(ApiError):  # the target must be outside the selection
        W.delete_many(store, pipeline, pid, {"items": sel, "reassign_to": {"location": "+L2"}, "confirm": True})
    with pytest.raises(ApiError):
        W.delete_many(store, pipeline, pid, {"items": sel + [{"kind": "plant", "code": "=NOPE"}], "keep_used": True})
    assert W.list_locations(store, pid)["locations"] == before["locations"]  # checked before anything changed
    # keep_used: the unused ones go, the used one stays
    r = W.delete_many(store, pipeline, pid, {"items": sel, "keep_used": True})
    assert [x["code"] for x in r["deleted"]] == ["=B2", "+L2"] and r["kept"][0]["code"] == "+CAB1" and r["kept"][0]["devices"] == 6
    # with a target: the devices and folios are reassigned through the pipeline (a revision)
    r = W.delete_many(store, pipeline, pid, {"items": [{"kind": "location", "code": "+CAB1"}],
                                             "reassign_to": {"location": "+TGBT"}, "confirm": True})
    assert r["deleted"] == [{"kind": "location", "code": "+CAB1"}] and r["changes"][0]["status"] == "committed"
    locs = _locs(store, pid)
    assert "+CAB1" not in locs and locs["+TGBT"]["devices"] == 6
    assert all(l == "+TGBT" for _, l in _eff(store, pid).values())
    with pytest.raises(ApiError):
        W.delete_many(store, pipeline, pid, {"items": []})


def test_http_delete_many(server):
    base, store, pid = server
    url = f"{base}/warehouse/projects/{pid}/locations"
    _req(url + "/create", {"kind": "plant", "code": "=B1"})
    _req(url + "/create", {"kind": "location", "code": "+L1"})
    st, r = _req(url + "/delete_many", {"items": [{"kind": "plant", "code": "=B1"}, {"kind": "location", "code": "+CAB1"}]})
    assert st == 409
    st, r = _req(url + "/delete_many", {"items": [{"kind": "plant", "code": "=B1"}, {"kind": "location", "code": "+L1"},
                                                  {"kind": "location", "code": "+CAB1"}], "keep_used": True})
    assert st == 200 and len(r["deleted"]) == 2 and r["kept"][0]["code"] == "+CAB1"


def test_project_specific_function_labels_follow_the_language_of_the_person():
    from electra_backend.scene_identify import function_label as F

    assert F("Pompe eau glacée P2 (voie B)", "en") == {"label": "Chilled water pump P2 (path B)", "translated": True}
    assert F("Pompe eau glacée P2 (voie B)", "fr")["translated"] is False  # already French
    assert F("Pompe eau glacée P2 (voie B)", "de")["label"] == "Kaltwasserpumpe P2 (Pfad B)"
    assert F("Arrivée réseau HTA", "en")["label"] == "MV utility incomer"
    assert F("Contrôle d'accès", "en")["label"] == "Access control"
    assert F("Automate de supervision BMS", "en")["label"] == "BMS controller"
    assert F("Chilled water pump P1 (path A)", "fr")["label"] == "Pompe eau glacée P1 (voie A)"
    # words that cannot be translated are kept, in parentheses, with the original name
    assert F("Skid pompe P1", "en")["label"] == "Pump P1 (Skid pompe P1)"
    assert F("Tuyauterie", "en") == {"label": "Tuyauterie", "translated": False}  # not a kind of function


def test_data_centre_places_are_named_in_the_language_of_the_person():
    from electra_backend.scene_identify import location_label as L

    assert L("Salle informatique", "en")["label"] == "Data hall"
    assert L("Zone baies R01", "en")["label"] == "Rack row R01"
    assert L("Zone GE extérieure", "en")["label"] == "Generator yard"
    assert L("Local technique froid", "en")["label"] == "Cooling plant room"
    assert L("TD critique A", "en") == {"label": "Critical distribution board A",
                                       "code_base": "CRITICAL-DISTRIBUTION-BOARD-A", "translated": True}  # not cut at 24
    assert L("TD critique A", "fr")["label"] == "TD critique A" and L("Data hall", "fr")["label"] == "Salle informatique"


def test_an_acronym_stays_the_location_code_in_every_language():
    from electra_backend.scene_identify import location_label as L

    en = L("TGBT A", "en")
    assert en["label"] == "Main LV switchboard A" and en["code_base"] == "TGBT-A"  # same code in every language
    assert L("TGBT A", "fr") == {"label": "TGBT A", "code_base": "TGBT-A", "translated": False}
    assert L("TGBT A", "de")["code_base"] == "TGBT-A"
    assert L("TD critique A", "en")["code_base"] == "CRITICAL-DISTRIBUTION-BOARD-A"  # words, not an acronym


def test_a_project_shows_the_functions_and_locations_of_its_sub_projects(rig):
    from electra_backend import manage as G

    store, pipeline, schem = rig  # a schematic project (=A1, +CAB1, 6 devices)
    parent = G.create_project(store, "Data Center", "manage")["id"]
    twin = G.create_project(store, "Data Center - Twin", "twin", parent_id=parent)["id"]
    G.set_meta(store, schem, {"parent_id": twin})  # a grandchild: any depth
    W.create(store, parent, {"kind": "location", "code": "+SITE", "label": "Site"})
    W.create(store, twin, {"kind": "plant", "code": "=UPS1", "label": "Onduleur"})
    W.create(store, twin, {"kind": "location", "code": "+CAB1", "label": "Armoire 1"})  # also in the schematic
    _glb(store, twin)
    assert [(d["id"], d["depth"], d["parent_id"]) for d in W.descendants(store, parent)] == [(twin, 1, parent), (schem, 2, twin)]
    d = W.list_locations_tree(store, parent)
    fns, locs = {p["code"]: p for p in d["plants"]}, {l["code"]: l for l in d["locations"]}
    assert set(fns) == {"=A1", "=UPS1"} and set(locs) == {"+SITE", "+CAB1"}
    assert locs["+SITE"]["own"] and not fns["=UPS1"]["own"] and fns["=UPS1"]["project_id"] == twin
    cab = locs["+CAB1"]  # merged: the twin's record + the schematic's devices
    assert not cab["own"] and cab["project_id"] == twin and cab["label"] == "Armoire 1"
    assert sorted(p["id"] for p in cab["projects"]) == sorted([twin, schem]) and cab["total_devices"] == 6
    assert cab["plants"] == [{"code": "=A1", "devices": 6}]
    assert cab["object"]["model_id"] and cab["object"]["name"] == "=A1+CAB1 Armoire électrique"  # the twin's scene
    assert d["totals"]["plants"] == 2 and d["totals"]["devices"] == 6 and d["totals"]["own_locations"] == 1
    assert [sp["id"] for sp in d["sub_projects"]] == [twin, schem] and d["sub_projects"][0]["scene"]
    assert W.list_locations(store, parent)["plants"] == []  # the project's own data is unchanged
    assert d["project_summary"]["id"] == parent and d["project_summary"]["locations"] == 1
    assert d["sub_projects"][1]["unassigned"] == {"plant_devices": 0, "location_devices": 0}
    # the warehouse only changes the current project: a sub-project's code is not one of its own
    with pytest.raises(ApiError):
        W.delete_many(store, pipeline, parent, {"items": [{"kind": "plant", "code": "=UPS1"}]})
    assert W.compact(store, parent)["sub_projects"][0]["functions"] == ["=UPS1"]


def test_http_locations_with_sub_projects(server):
    from electra_backend import manage as G

    base, store, pid = server
    parent = G.create_project(store, "Parent", "manage")["id"]
    G.set_meta(store, pid, {"parent_id": parent})
    st, r = _req(f"{base}/warehouse/projects/{parent}/locations")
    assert st == 200 and [p["code"] for p in r["plants"]] == ["=A1"] and r["sub_projects"][0]["id"] == pid
    st, r = _req(f"{base}/warehouse/projects/{parent}/locations?scope=own")
    assert st == 200 and r["plants"] == [] and "sub_projects" not in r


def test_match_object_is_fast_and_unchanged_on_a_big_scene():
    import random
    import time

    def reference(objs, code, label="", chosen="", plant=""):  # the former object-by-object version
        import re as _re
        if chosen:
            for o in objs:
                if o["name"] == chosen:
                    return o["index"]
        nc, nl, low = W._norm(code), W._norm(label), code.lower()
        full = (plant + code).lower() if plant else ""
        tests = ((lambda o: W._norm(o) == nc), (lambda o: bool(nl) and W._norm(o) == nl),
                 (lambda o: bool(full) and full in o.lower()),
                 (lambda o: low[:1] in "=+" and len(low) >= 2 and _re.search(
                     _re.escape(low) + (r"(?![+\w])" if low[:1] == "=" else r"(?!\w)"), o.lower()) is not None),
                 (lambda o: len(nc) >= 3 and nc in W._norm(o)))
        for test in tests:
            for o in objs:
                if test(o["name"]):
                    return o["index"]
        return None

    random.seed(7)
    words = ["Disjoncteur", "TD critique", "=A1+CAB1 Armoire", "Pompe", "+TGBT-A", "UPS", "Salle", "=FDR1"]
    objs = [{"index": i, "name": f"{random.choice(words)} {random.choice(['Q', 'P', 'A', ''])}{random.randint(1, 400)}"}
            for i in range(5000)]
    scene = {"objects": objs}
    cases = [(c, l, ch, pl) for c, l, ch, pl in (
        ("=A1", "", "", ""), ("+CAB1", "", "", "=A1"), ("Q12", "", "", ""), ("+TGBT-A", "", "", ""), ("=FDR1", "", "", ""),
        ("XYZ", "pompe p3", "", ""), ("+NOPE", "", "", ""), ("=Z", "", objs[42]["name"], ""), ("CRITIQUE", "", "", ""))]
    for c, l, ch, pl in cases:
        got = W.match_object(scene, c, l, ch, pl)
        assert (got["index"] if got else None) == reference(objs, c, l, ch, pl), c
    t = time.time()
    for i in range(400):
        W.match_object(scene, f"=FDR{i}", f"Item {i}")
    assert time.time() - t < 3  # was ~ 80 s for 400 records on 5000 objects


def test_identify_follows_the_tag_rules_of_the_environment(rig):
    """EtapX Admin, setting tag_rules of the customer environment: the organisation's rules come first."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"designation": "free", "tag_rules": {
        "iec_explicit": False, "keywords": True, "rules": [
            {"kind": "function", "match": "contains", "pattern": "skid", "code": "generate", "mnemonic": "skd",
             "reference_id": "ref.booster_pump", "note": "skids = fonctions"},
            {"kind": "ignore", "match": "prefix", "pattern": "sol"},
        ]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    items = {i["key"]: i for i in SI.identify(store, pid)["items"]}
    pump = items["plant:3"]
    assert pump["code"] == "=SKD1" and pump["origin"] == "reference" and pump["reference_id"] == "ref.booster_pump"
    assert "règle d'analyse des tags S1" in pump["justification"] and "skids = fonctions" in pump["justification"]
    p = SI.identify(store, pid)
    assert "Sol" not in p["unrecognized"]  # ignored by rule 2
    # IEC 81346 designations no longer read: "=A1+CAB1 Armoire" is a cabinet found by its keyword
    assert not any(i["code"] == "=A1" and i.get("object") is None for i in p["items"])
    # the same project without environment: the default reading
    AD.place_project(store, pid, {"env_id": ""})
    assert {i["key"]: i for i in SI.identify(store, pid)["items"]}["plant:3"]["code"] == "=PU1"


def test_objects_read_as_the_same_location_give_one_location(rig):
    """"+ARM491A01__64", "+ARM420A03__107"... read as "+ARM" by a rule of the organisation: ONE location +ARM
    (label "ARM"), carried by all those 3D objects -- not one item per object (user report 2026-11-05)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    names = {0: "+ARM491A01__64", 1: "+ARM420A03__107", 7: "+ARM422A03__182"}
    for i, nm in names.items():
        nodes[i]["name"] = nm
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "SOREL", "name": "SOREL", "settings": {"tag_rules": {"rules": [
        {"domain": "system", "kind": "location", "match": "regex", "pattern": r"(?<=\+)[^\d]+", "code": "tag"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    arm = [i for i in p["items"] if i["kind"] == "location" and i["code"] == "+ARM"]
    assert len(arm) == 1, [i["code"] for i in p["items"]]
    arm = arm[0]
    assert arm["label"] == "ARM" and arm["status"] == "new"
    assert sorted(o["name"] for o in arm["objects"]) == sorted(names.values())
    assert "3 objets 3D portent ce code" in arm["justification"]
    r = SI.apply(store, pid, {"keys": [arm["key"]]})
    assert r["created"] == ["+ARM"]
    p2 = SI.identify(store, pid)
    assert len([i for i in p2["items"] if i["kind"] == "location" and i["code"] == "+ARM"]) == 1


def test_each_function_and_location_says_where_it_comes_from(rig):
    """Cards and inspector show the origin of the identification: schematic, 3D scene, created by hand,
    AI assistant, other (user request 2026-11-10)."""
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    d = W.list_locations(store, pid)
    assert d["plants"][0]["sources"] == ["schematic"] and d["locations"][0]["sources"] == ["schematic"]  # =A1, +CAB1
    W.create(store, pid, {"kind": "location", "code": "+MAN1"})
    W.apply_actions(store, pipeline, pid, [{"op": "create", "kind": "plant", "code": "=AI1", "label": "Par l'assistant"}])
    _glb(store, pid)
    p = SI.identify(store, pid)
    new = [i["key"] for i in p["items"] if i["status"] == "new"]
    SI.apply(store, pid, {"keys": new})
    store.insert_fl_node(pid, "location", {"plant": "", "code": "+OLD"})  # made before the origin was kept
    by = {(e["kind"], e["code"]): e["sources"] for k in ("plants", "locations") for e in W.list_locations(store, pid)[k]}
    assert by[("location", "+MAN1")] == ["manual"] and by[("plant", "=AI1")] == ["assistant"]
    assert by[("location", "+OLD")] == ["other"]
    created = [i for i in p["items"] if i["status"] == "new"]
    assert created and all(by[(i["kind"], i["code"])] == ["scene3d"] for i in created)
    tree = W.list_locations_tree(store, pid)
    assert {e["code"]: e["sources"] for e in tree["locations"]}["+MAN1"] == ["manual"]


def test_the_person_can_associate_a_proposal_with_another_known_code(rig):
    """Identification window: "+ARMBPC" (13 objects) proposed, the person associates it with the known
    location "+ARM_BPC" instead; the choice is validated, applied and remembered for the next
    identifications, and can be undone (user request 2026-11-10)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    for i, nm in {0: "+ARMBPC01__1101", 1: "+ARMBpc01-1__1102", 7: "+ARM_BPC01_14__1138"}.items():
        nodes[i]["name"] = nm
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "SOREL2", "name": "SOREL2", "settings": {"tag_rules": {"rules": [
        {"domain": "system", "kind": "location", "match": "regex", "pattern": r"(?<=\+)[A-Za-z_]+(?=\d)", "code": "tag"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    locs = {i["code"]: i for i in SI.identify(store, pid)["items"] if i["kind"] == "location"}
    assert {"+ARMBPC", "+ARM_BPC"} <= set(locs), sorted(locs)
    bpc = next(i for c, i in locs.items() if c.upper() == "+ARMBPC")
    r = SI.apply(store, pid, {"keys": [bpc["key"], locs["+ARM_BPC"]["key"]], "codes": {bpc["key"]: "+ARM_BPC"}})
    assert r["created"] == ["+ARM_BPC"]  # one location, not two
    assert store.get_fl_node(pid, "location", "", bpc["code"]) is None
    assert store.get_fl_node(pid, "location", "", "+ARM_BPC")["label"] == "ARM_BPC"
    # remembered: the next identification proposes +ARM_BPC for those objects, and says why
    again = [i for i in SI.identify(store, pid)["items"] if i["kind"] == "location" and i["code"] == "+ARM_BPC"]
    assert len(again) == 1 and again[0]["status"] != "new"
    assert sorted(o["name"] for o in again[0]["objects"]) == ["+ARMBPC01__1101", "+ARMBpc01-1__1102", "+ARM_BPC01_14__1138"]
    assert SI.chosen_codes(store, pid)["location"] == {bpc["code"]: "+ARM_BPC"}
    # back to the proposal: the choice is forgotten
    first = next(i for i in again if i.get("chosen_from")) if any(i.get("chosen_from") for i in again) else None
    assert first is None or first["chosen_from"] == bpc["code"]
    SI.apply(store, pid, {"keys": [again[0]["key"]], "codes": {again[0]["key"]: bpc["code"]}})
    assert SI.chosen_codes(store, pid)["location"] == {}


def _locations_in_progress(store):
    """The locations follow a lifecycle whose initial state is "in progress": the business objects and the 3D
    objects of an existing location are attached to it (rule 2026-11-13: a location with no status gets nothing)."""
    from electra_backend import lifecycle as LC

    lc = LC.create_lifecycle(store, {"name": "Loc wip", "states": [
        {"key": "wip", "label": "En cours", "category": "in_progress", "initial": True},
        {"key": "done", "label": "Terminé", "category": "done"}],
        "transitions": [{"from": "wip", "to": "done", "kind": "promote"}]})
    LC.assign(store, "location", lc["id"])


def test_the_tree_gets_the_3d_objects_of_each_function_and_location(rig):
    """Tree of EtapX Model: the objects identified in the 3D scene, under the functions / locations that exist
    (validated, created or from the schematic) -- nothing for a mere proposal (user request 2026-11-12)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    _locations_in_progress(store)
    assert _members(store, pid)["members"]["location"].get("+ATELIER") is None  # proposed, not created
    env = AD.create_environment(store, {"code": "TREE", "name": "TREE", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "equipment", "match": "prefix", "pattern": "moteur"},
        {"domain": "system", "kind": "function", "match": "contains", "pattern": "pompe"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    SI.apply(store, pid, {"keys": [i["key"] for i in p["items"] if i["status"] == "new"]})
    m = _members(store, pid)["members"]
    assert [x["name"] for x in m["location"]["+ATELIER"]][0] == "Atelier"
    pump = next(i for i in SI.identify(store, pid)["items"] if i["key"] == "plant:3")
    fn = {x["name"]: x for x in m["plant"][pump["code"]]}
    assert fn["Skid pompe P1"]["kind"] == "object" and fn["Moteur M1"]["kind"] == "equipment"
    assert fn["Moteur M1"]["domain"] == "electric" and fn["Skid pompe P1"]["location"] == "+ATELIER"
    assert fn["Châssis"]["kind"] == "component" and fn["Châssis"]["index"] is not None
    assert m["location"]["+CAB1"][0]["name"] == "=A1+CAB1 Armoire électrique"  # from the schematic, linked to its object


def test_the_3d_objects_carrying_a_location_code_wait_for_its_status(rig):
    """User 2026-11-13 ("these objects should not be in ARM, ARM has no status yet"): the 3D objects carrying a
    location code are attached to it only when the location is at least "in progress", like the business objects."""
    from electra_backend import lifecycle as LC
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    p = SI.identify(store, pid)
    SI.apply(store, pid, {"keys": [i["key"] for i in p["items"] if i["status"] == "new"]})
    m = _members(store, pid)["members"]
    assert not m["location"].get("+ATELIER")  # no lifecycle on the locations: no status, nothing attached
    r = next(x for x in m["none"] if x["name"] == "Atelier")
    assert r["reason"] == {"code": "nostatus", "location": "+ATELIER"} and r["kind"] == "object"
    lc = LC.create_lifecycle(store, {"name": "Loc", "states": [
        {"key": "draft", "label": "Brouillon", "category": "new", "initial": True},
        {"key": "wip", "label": "En cours", "category": "in_progress"}],
        "transitions": [{"from": "draft", "to": "wip", "kind": "promote"}]})
    LC.assign(store, "location", lc["id"])
    m = _members(store, pid)["members"]
    assert not m["location"].get("+ATELIER")
    assert next(x for x in m["none"] if x["name"] == "Atelier")["reason"]["code"] == "state"
    at = next(e for e in W.list_locations(store, pid)["locations"] if e["code"] == "+ATELIER")
    LC.apply_transition(store, f"location:{at['id']}", to="wip")  # the person changes its status: attached
    m = _members(store, pid)["members"]
    assert [x["name"] for x in m["location"]["+ATELIER"]][0] == "Atelier"
    assert not any(x["name"] == "Atelier" for x in m["none"])


def test_the_tree_classifies_the_objects_and_files_a_wire_by_its_tag(rig):
    """Tree: the 3D objects come with their kind (wire, equipment, terminal strip...) and a wire outside every
    location is filed under the location named in its tag (user request 2026-11-12)."""
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    w = nodes[7]
    w["name"] = "FIL_12_+CAB1/X1-1_vers_+CAB2/X3-4"
    if w.get("parent") is not None:  # out of the tree of the locations, and far from them
        par = next(n for n in nodes if n["index"] == w["parent"])
        par["children"] = [c for c in par.get("children") or [] if c != w["index"]]
        w["parent"] = None
    for k in ("bbox", "subtree_bbox"):
        if w.get(k):
            w[k] = {"min": [900, 900, 900], "max": [901, 901, 901]} if isinstance(w[k], dict) else [[900, 900, 900], [901, 901, 901]]
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    objs = {o["name"]: o for o in SI.identify(store, pid)["objects"]}
    assert objs[w["name"]]["kind"] == "wire" and objs[w["name"]]["location"] == "+CAB1"
    _locations_in_progress(store)
    cab = {x["name"]: x for x in _members(store, pid)["members"]["location"]["+CAB1"]}
    assert cab[w["name"]]["kind"] == "wire" and cab[w["name"]]["domain"] == "electric"


def test_the_tree_shows_the_terminal_strips_of_a_rule_even_among_many_wires(rig):
    """Terminal strips recognised by an Electric rule (E2) are in the tree: under their location, or under
    "not attached" -- and thousands of wires no longer hide them (cap per kind) (user report 2026-11-12)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    nodes[7]["name"] = "BORNIER_X5"  # no location in its tag
    nodes[1]["name"] = "BORNIER_X1_+CAB1"  # in the cabinet +CAB1, named in its tag
    old = next((n for n in nodes if n["index"] == nodes[1].get("parent")), None)
    if old:
        old["children"] = [c for c in old.get("children") or [] if c != nodes[1]["index"]]
    nodes[1]["parent"] = 2
    nodes[2]["children"] = list(nodes[2].get("children") or []) + [nodes[1]["index"]]
    base = max(n["index"] for n in nodes) + 1
    for i in range(6):  # wires first in the file
        nodes.insert(0, {"index": base + i, "name": f"FIL_{i}_+CAB1/X1-{i}", "parent": None, "children": []})
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "E2T", "name": "E2T", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "wire", "match": "prefix", "pattern": "FIL_"},
        {"domain": "electric", "kind": "terminal_strip", "match": "prefix", "pattern": "BORNIER"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    kinds = [o["kind"] for o in SI.identify(store, pid, max_objects=2)["objects"]]
    assert kinds.count("wire") == 2 and kinds.count("terminal_strip") == 2  # per kind: the strips are not hidden
    _locations_in_progress(store)
    mem = _members(store, pid)
    cab = {x["name"]: x for x in mem["members"]["location"]["+CAB1"]}
    assert cab["BORNIER_X1_+CAB1"]["kind"] == "terminal_strip" and len([x for x in cab.values() if x["kind"] == "wire"]) == 6
    strips = [x for lst in mem["members"]["location"].values() for x in lst if x["kind"] == "terminal_strip"] + \
        [x for x in mem["members"]["none"] if x["kind"] == "terminal_strip"]
    assert {x["name"] for x in strips} == {"BORNIER_X1_+CAB1", "BORNIER_X5"}
    # no location in its tag: reported under "not attached", with the reason
    x5 = next(x for x in mem["members"]["none"] if x["kind"] == "terminal_strip")
    assert x5["name"] == "BORNIER_X5" and x5["reason"]["code"] == "no_tag"


def test_a_terminal_strip_in_the_tree_brings_all_its_terminals(rig):
    """Tree: a terminal strip made of several objects of the model comes with all of them (parts), so that the
    whole strip is shown in the tree and highlighted at once in 3D (user request 2026-11-13)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    base = max(n["index"] for n in nodes) + 1
    cab = next(n for n in nodes if n["index"] == 2)
    for i in range(4):  # the pieces of the terminal strip X1, in the cabinet +CAB1
        nodes.append({"index": base + i, "name": f"X1 borne {i + 1} +CAB1", "parent": 2, "children": []})
        cab["children"] = list(cab.get("children") or []) + [base + i]
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "STRIP", "name": "STRIP", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "terminal_strip", "match": "regex", "pattern": r"^X\d+"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    strips = [o for o in SI.identify(store, pid)["objects"] if o["kind"] == "terminal_strip"]
    assert len(strips) == 1 and strips[0]["code"] == "X1" and len(strips[0]["members"]) == 4
    _locations_in_progress(store)
    x1 = next(x for x in _members(store, pid)["members"]["location"]["+CAB1"] if x["kind"] == "terminal_strip")
    assert x1["name"] == "X1" and x1["count"] == 4
    assert sorted(p["index"] for p in x1["parts"]) == [base, base + 1, base + 2, base + 3]


def test_a_terminal_strip_of_one_piece_is_shown_by_its_code(rig):
    """User report 2026-11-13: "+ARMB01-4-173__1194" is the only piece of the terminal strip B01-4 (code from
    semantique.groupeAssemblage) -- the tree shows the strip B01-4, like B01-2 made of several pieces."""
    from electra_backend import admin as AD

    store, pipeline, pid = rig
    piece = lambda g: {"semantique": {"famille": "Terminal", "groupeAssemblage": g}}
    glb = _glb_of([("+ARM", None, [("+ARMB05-0-15__1262", piece("B05-0"), []), ("+ARMB05-0-16__1263", piece("B05-0"), []),
                                    ("+ARMB05-1-1__1300", piece("B05-1"), []), ("+ARMBGE-1__1400", piece("BGE"), []),
                                    ("FIL_7_+ARMB05-0:15_vers_+ARMBGE:1", None, []),
                                    ("+ARMXR02", {"semantique": {"famille": "Component", "groupeAssemblage": "XR02"}}, []),
                                    ("+ARM_XR03", {"semantique": {"famille": "Component", "groupeAssemblage": "XR03"}}, []),
                                    ("+ARMC-10__77", {"semantique": {"famille": "Connecteur"}}, []),
                                    ("+ARMC-10__78", {"semantique": {"famille": "Connecteur"}}, [])])])
    store.add_insight_model("armoire.glb", glb, analyse_glb(glb), pid)
    env = AD.create_environment(store, {"code": "B05S", "name": "B05S", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "terminal_strip", "match": "contains", "pattern": "Terminal", "prop": "semantique.famille",
         "code": "prop", "code_prop": "semantique.groupeAssemblage"},
        {"domain": "electric", "kind": "wire", "match": "prefix", "pattern": "FIL_"},
        {"domain": "electric", "kind": "connector", "match": "contains", "pattern": "Connecteur", "prop": "semantique.famille"},
        {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "Component", "prop": "semantique.famille",
         "code": "prop", "code_prop": "semantique.groupeAssemblage"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    mem = _members(store, pid)["members"]
    # what precedes a strip name is the location, for every object: the wire to B05-0 is in +ARM, "+ARMB" cannot exist
    assert {x["location"] for x in mem["none"]} == {"+ARM"}, {x["name"]: x["location"] for x in mem["none"]}
    strips = [x for lst in mem["location"].values() for x in lst if x["kind"] == "terminal_strip"] + \
        [x for x in mem["none"] if x["kind"] == "terminal_strip"]
    assert sorted(x["name"] for x in strips) == ["B05-0", "B05-1", "BGE"]
    assert next(x for x in strips if x["name"] == "B05-0")["count"] == 2
    # "+ARMBGE" for the strip BGE names the location +ARM (user 2026-11-13: "BGE is a terminal strip of ARM")
    W.create(store, pid, {"kind": "location", "code": "+ARM"})
    _locations_in_progress(store)
    mem = _members(store, pid)["members"]
    assert sorted(x["name"] for x in mem["location"]["+ARM"] if x["kind"] == "terminal_strip") == ["B05-0", "B05-1", "BGE"]
    # tiles: the Tag = Code, or the designation without the location (user request 2026-11-14)
    b0 = next(x for x in mem["location"]["+ARM"] if x["name"] == "B05-0")
    assert b0["label"] == "B05-0" and sorted(x["label"] for x in b0["parts"]) == ["B05-0-15", "B05-0-16"]
    assert any(x["kind"] == "wire" for x in mem["location"]["+ARM"])
    # an equipment whose code is a property of the twin: "+ARMXR02" (XR02) is in +ARM, not in "+ARMXR02" (user 2026-11-14)
    assert sorted(x["label"] for x in mem["location"]["+ARM"] if x["kind"] == "equipment") == ["XR02", "XR03"]  # "+ARM_XR03": +ARM
    # "+ARMC-10": +ARMC does not exist, the designation starts with +ARM -> in +ARM (user report 2026-11-16)
    assert {x["name"] for x in mem["location"]["+ARM"] if x["kind"] == "connector"} == {"+ARMC-10__77", "+ARMC-10__78"}


def test_a_business_object_is_attached_to_the_location_of_its_tag_when_in_progress(rig):
    """User rule 2026-11-13: a business object is attached to the location its TAG names, when that location
    exists and is at least "in progress" in its lifecycle; otherwise it is reported (nothing blocked)."""
    from electra_backend import admin as AD
    from electra_backend import lifecycle as LC

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    nodes[7]["name"] = "BORNIER_X7_+CAB1"
    nodes[1]["name"] = "BORNIER_X8_+NOWHERE"
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "BO", "name": "BO", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "terminal_strip", "match": "prefix", "pattern": "BORNIER"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    cab1 = W.create(store, pid, {"kind": "location", "code": "+CAB1"})
    # no lifecycle on the locations: +CAB1 has no status yet, nothing is attached to it (user 2026-11-13)
    mem = _members(store, pid)["members"]
    assert not mem["location"].get("+CAB1")
    assert next(x for x in mem["none"] if x["name"] == "BORNIER_X7_+CAB1")["reason"] == {"code": "nostatus", "location": "+CAB1"}
    assert next(x for x in mem["none"] if x["name"] == "BORNIER_X8_+NOWHERE")["reason"] == {"code": "missing", "location": "+NOWHERE"}
    # a lifecycle on the locations: +CAB1 must be at least "in progress"
    lc = LC.create_lifecycle(store, {"name": "Loc test", "states": [
        {"key": "draft", "label": "Brouillon", "category": "new", "initial": True},
        {"key": "wip", "label": "En cours", "category": "in_progress"}],
        "transitions": [{"from": "draft", "to": "wip", "kind": "promote"}]})
    LC.assign(store, "location", lc["id"])
    mem = _members(store, pid)["members"]
    assert not any(x["name"] == "BORNIER_X7_+CAB1" for x in mem["location"].get("+CAB1", []))
    r = next(x for x in mem["none"] if x["name"] == "BORNIER_X7_+CAB1")["reason"]
    assert r["code"] == "state" and r["location"] == "+CAB1" and r["state"] == "Brouillon"
    LC.apply_transition(store, f"location:{cab1['id']}", to="wip")
    mem = _members(store, pid)["members"]
    assert any(x["name"] == "BORNIER_X7_+CAB1" for x in mem["location"]["+CAB1"])


def test_cables_and_wires_are_not_functions_nor_locations(rig):
    from electra_backend import scene_identify as SI
    from electra_backend.scene_identify import classify

    for name in ("CHEMIN_UPS_A_SEG0", "CHEMIN_TGBT_B_SEG0", "Chemins de câbles", "Câble TGBT A - TD critique A",
                 "Fil de terre", "Cable tray R01", "Wiring UPS1", "RAIL_CHEMIN_7.5_0.21"):
        c = classify(name)
        assert c["kind"] is None and c.get("cable"), name
    assert classify("Onduleur UPS1 (voie A)")["kind"] == "plant" and classify("TGBT A")["kind"] == "location"
    assert classify("Arrivée réseau HTA")["kind"] == "plant"  # a network that is not a cable stays
    # wires of a cabinet model, even when a location rule of the organisation matches their "+..." part
    rules = SI.clean_tag_rules({"rules": [{"kind": "location", "match": "contains", "pattern": "+ARM", "code": "tag"}]})
    for name in ("FIL_1713_+ARMX/090x1-1.A:1_vers_+ARMX/090x1/P1-1.A:2", "FIL_1714_+ARM095P15:1_vers_+ARMX/090x1/P1-1.A:1",
                 "WireRun_12", "Wire001", "H07V-K 2,5 mm²", "U1000 R2V 4G16"):
        assert classify(name, rules).get("cable") and classify(name, rules)["kind"] is None, name
    assert classify("+ARM095 Armoire", rules)["kind"] == "location"  # the rule still works on a cabinet
    assert classify("Profil alu")["kind"] is None and not classify("Profil alu").get("cable")
    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    nodes[3]["name"] = "Chemin de câbles pompe P1"  # its children (motor, pump) are inside the cable route
    nodes[5]["name"] = "Câble moteur M1"
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    p = SI.identify(store, pid)
    assert not [i for i in p["items"] if i["kind"] == "plant" and i.get("object")]  # no function from a cable
    assert p["cables"] == ["Chemin de câbles pompe P1"] and p["counts"]["cables"] == 1
    assert "Pompe" not in p["unrecognized"] and "Chemin de câbles pompe P1" not in p["unrecognized"]

def test_identify_lists_the_electric_and_mechanic_objects_of_the_rules(rig):
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "equipment", "match": "prefix", "pattern": "moteur"},
        {"domain": "mechanic", "kind": "accessory", "match": "prefix", "pattern": "châssis"},
        # rules of its own: only them (no built-in keyword) -- the pump skid needs its rule
        {"domain": "system", "kind": "function", "match": "contains", "pattern": "pompe"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    assert p["rules"]["source"] == "environment" and p["rules"]["env_code"] == "ACME" and p["rules"]["count"] == 3
    objs = {o["name"]: o for o in p["objects"]}
    assert (objs["Moteur M1"]["domain"], objs["Moteur M1"]["kind"], objs["Moteur M1"]["rule"]) == ("electric", "equipment", "E1")
    # an accessory rule of the first version (domain Mechanic): read in the Accessory domain (rule A1)
    assert (objs["Châssis"]["domain"], objs["Châssis"]["kind"], objs["Châssis"]["rule"]) == ("accessory", "accessory", "A1")
    assert p["counts"]["electric"] == 1 and p["counts"]["accessory"] == 1 and p["counts"]["mechanic"] == 0
    pump = {i["key"]: i for i in p["items"]}["plant:3"]
    assert "Moteur M1" in pump["components"] and "Châssis" not in pump["components"]  # an equipment is a component
    assert not any(i.get("object") and i["object"]["name"] in ("Moteur M1", "Châssis") for i in p["items"])


def test_identify_justifies_and_validates_the_electric_and_mechanic_objects(rig):
    """The dialog lists every identified object by domain (System, Electric, Mechanic) with its justification;
    validating an electrical / mechanical object records its classification only (user request 2026-11-05)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    env = AD.create_environment(store, {"code": "ACME2", "name": "ACME2", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "equipment", "match": "prefix", "pattern": "moteur"},
        {"domain": "mechanic", "kind": "accessory", "match": "prefix", "pattern": "châssis"},
        {"domain": "system", "kind": "function", "match": "contains", "pattern": "pompe"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    objs = {o["name"]: o for o in p["objects"]}
    m1 = objs["Moteur M1"]
    assert m1["key"] == f"object:{m1['index']}" and m1["status"] == "new"
    assert "E1" in m1["justification"] and "électrique" in m1["justification"] and "E1" in m1["justification_en"]
    assert m1["function"]  # the motor is a component of the pump function
    before = len(store.list_fl_nodes(pid)) if hasattr(store, "list_fl_nodes") else None
    r = SI.apply(store, pid, {"keys": [m1["key"], objs["Châssis"]["key"]]})
    assert sorted(r["validated"]) == ["Châssis", "Moteur M1"] and r["created"] == []
    if before is not None:
        assert len(store.list_fl_nodes(pid)) == before  # nothing created in the electrical model
    p2 = SI.identify(store, pid)
    assert {o["name"]: o["status"] for o in p2["objects"]} == {"Moteur M1": "validated", "Châssis": "validated"}
    import pytest
    with pytest.raises(Exception):
        SI.apply(store, pid, {"keys": ["object:99999"]})


def test_default_rules_kind_by_kind(rig):
    """The default (built-in) rules apply to each kind (wire, cable, location, function...) that has no enabled
    rule in the environment of the project (or of its parent); a kind with rules of its own uses only them
    (user request 2026-11-05)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    m = _glb(store, pid)
    tr_ = SI.project_tag_rules(store, pid)
    assert tr_["source"] == "default" and tr_["covered"] == [] and tr_["env"] is None
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME"})
    AD.place_project(store, pid, {"env_id": env["id"]})
    assert SI.project_tag_rules(store, pid)["env"]["code"] == "ACME"
    AD.update_environment(store, env["id"], {"settings": {"tag_rules": {"rules": [
        {"domain": "mechanic", "kind": "accessory", "match": "prefix", "pattern": "châssis"},
        {"domain": "system", "kind": "function", "match": "prefix", "pattern": "zz"},
        {"domain": "system", "kind": "ignore", "match": "prefix", "pattern": "yy", "enabled": False}]}}, "version": 1})
    tr_ = SI.project_tag_rules(store, pid)
    assert (tr_["source"], tr_["count"], tr_["covered"]) == ("environment", 2, ["accessory:accessory", "system:function"])
    p = SI.identify(store, pid)
    assert p["rules"] == {"source": "environment", "count": 2, "env_code": "ACME", "env_name": "ACME"}
    # a function rule exists: the function keywords are off ("Skid pompe P1" is no longer a function)
    assert not [i for i in p["items"] if i["kind"] == "plant" and i.get("object")]
    # no location rule: the location keywords and the IEC reading still apply
    assert any(i["kind"] == "location" for i in p["items"])
    assert (SI.classify("Câble TGBT", tr_).get("object") or {}).get("kind") == "cable"  # no cable rule: default
    c = SI.model_classes(store, m["id"], live=True)
    names = {n["index"]: n["name"] for n in store.get_insight_model(m["id"])["summary"]["nodes"]}
    got = {names[int(k)]: v for k, v in c["classes"].items()}
    assert c["covered"] == ["accessory:accessory", "system:function"] and got["Châssis"][:6] == ["accessory", "accessory", "A1", "rule", "prefix", "châssis"]


def test_tree_tooltip_tells_the_placeholder_value_and_its_object(rig):
    """A rule with {Function(=)}: the TREE class carries the value that made it match and the object that gave it
    ("MC-P1" taken as a wire because it contains "P1", the code of the function "=P1 pompe")."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    m = _glb(store, pid)
    model = store.get_insight_model(m["id"])
    nodes = model["summary"]["nodes"]
    nodes[3]["name"], nodes[4]["name"] = "MC-P1__3", "=P1 pompe"
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "wire", "match": "contains", "pattern": "{Function(=)}"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    c = SI.model_classes(store, m["id"], live=True)
    # (the last item: the terminal strip of a terminal, none here)
    assert c["classes"][nodes[3]["index"]] == ["electric", "wire", "E1", "rule", "contains", "{function}", "P1", "=P1 pompe", "", ""]


def test_accessory_domain_and_sub_categories_of_the_organisation(rig):
    """Accessories: a domain at the level of Mechanic (A1, A2...); sub-categories of the organisation in the object
    domains, with rules of their own, shown with their name (user requests 2026-11-05)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    m = _glb(store, pid)
    tr_ = SI.clean_tag_rules({"kinds": {"accessory": [{"label": "Châssis et cadres"}], "electric": [{"label": "Disjoncteurs"}]},
                              "rules": [{"domain": "accessory", "kind": "x_chassis_et_cadres", "match": "prefix", "pattern": "châssis"},
                                        {"domain": "mechanic", "kind": "accessory", "match": "prefix", "pattern": "plinthe"}]})
    assert tr_["kinds"]["accessory"] == [{"id": "x_chassis_et_cadres", "label": "Châssis et cadres"}]
    assert [(r["domain"], r["kind"]) for r in tr_["rules"]] == [("accessory", "x_chassis_et_cadres"), ("accessory", "accessory")]
    with pytest.raises(ValueError):  # a sub-category of another domain
        SI.clean_tag_rules({"kinds": {"electric": [{"label": "Disjoncteurs"}]}, "rules": [{"domain": "accessory", "kind": "x_disjoncteurs", "pattern": "Q"}]})
    with pytest.raises(ValueError):  # no sub-category in System
        SI.clean_tag_rules({"kinds": {"system": [{"label": "Zones"}]}})
    env = AD.create_environment(store, {"code": "ACME", "name": "ACME", "settings": {"tag_rules": tr_}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    c = SI.model_classes(store, m["id"], live=True)
    names = {n["index"]: n["name"] for n in store.get_insight_model(m["id"])["summary"]["nodes"]}
    got = {names[int(k)]: v for k, v in c["classes"].items()}
    assert got["Châssis"][:3] == ["accessory", "x_chassis_et_cadres", "A1"] and c["kinds"]["electric"][0]["label"] == "Disjoncteurs"
    p = SI.identify(store, pid)
    o = {x["name"]: x for x in p["objects"]}["Châssis"]
    assert (o["domain"], o["kind"], o["label"], o["rule"]) == ("accessory", "x_chassis_et_cadres", "Châssis et cadres", "A1")
    assert "Châssis et cadres" in o["justification"] and p["kinds"]["accessory"][0]["id"] == "x_chassis_et_cadres"


def _glb_of(tree):
    """A GLB of named nodes (no geometry): tree = [(name, extras or None, [children...]), ...]."""
    import json as _j
    import struct as _s
    nodes, roots = [], []

    def add(t):
        name, extras, kids = t
        i = len(nodes)
        nodes.append({"name": name})
        if extras:
            nodes[i]["extras"] = extras
        ch = [add(k) for k in kids]
        if ch:
            nodes[i]["children"] = ch
        return i
    roots = [add(t) for t in tree]
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": roots}], "nodes": nodes}
    js = _j.dumps(doc).encode("utf-8")
    js += b" " * (-len(js) % 4)
    body = _s.pack("<II", len(js), 0x4E4F534A) + js
    return _s.pack("<III", 0x46546C67, 2, 12 + len(body)) + body


def test_the_standards_selected_for_the_analysis_deduce_and_check(rig):
    """The person selects standards of their trade when the GLB is analysed: their vocabulary deduces locations /
    functions (no property for them), their checks give warnings, never blocking (user request 2026-11-12)."""
    from electra_backend import scene_identify as SI
    from electra_backend import scene_norms as SN

    store, pipeline, pid = rig
    glb = _glb_of([("Bâtiment B", None, [
        ("Tableau divisionnaire étage 1", None, [
            ("-Q1 Disjoncteur 16A courbe C", None, []),
            ("-K3 Disjoncteur", {"semantique": {"calibre": "20A"}}, []),
            ("Interrupteur différentiel 30mA", None, []),
        ]),
        ("Circuit éclairage bureaux", None, []),
        ("Logement A12", None, []),
    ])])
    store.add_insight_model("batiment.glb", glb, analyse_glb(glb), pid)
    cat = SN.catalog("fr")
    assert [t["id"] for t in cat["trades"]] == ["building", "panel", "automation", "electrotech", "safety"]
    assert [n["code"] for n in cat["trades"][0]["norms"]] == ["IEC 60364", "IEC 60898", "IEC 61008", "NF C 15-100"]
    # no standard: "Circuit éclairage bureaux" is a function by the default keywords, no conformity
    p0 = SI.identify(store, pid, norms=[])
    assert p0["conformity"] is None and p0["norms"]["selected"] == []
    p = SI.identify(store, pid, norms=["nfc15100", "iec60898", "iec61439", "unknown"])
    assert p["norms"]["selected"] == ["iec60898", "nfc15100", "iec61439"]
    assert SI.identify(store, pid)["norms"]["selected"] == ["iec60898", "nfc15100", "iec61439"]  # kept for the next analysis
    assert "Logement A12" in p0["unrecognized"]  # not a location without a standard of the building trade
    lg = next(i for i in p["items"] if i["kind"] == "location" and i["object"]["name"] == "Logement A12")
    assert lg["norm"] == "IEC 60898, NF C 15-100" and "« logement » : vocabulaire de IEC 60898, NF C 15-100" in lg["justification"]
    conf = p["conformity"]
    by = {}
    for f in conf["findings"]:
        by.setdefault(f["check"], []).append(f)
    assert all(f["severity"] in ("warning", "info") for f in conf["findings"])  # never blocking
    assert any("aucune borne ou barre de terre" in f["message"] for f in by["pe_in_enclosure"])
    assert not by.get("rcd_in_board")  # the board has its RCD
    assert [f["object"]["name"] for f in by["data_breaker"]] == ["-K3 Disjoncteur"]  # its curve is not given
    assert any("courbe" in f["message"] for f in by["data_breaker"])
    assert [f["object"]["name"] for f in by["designation_letter"]] == ["-K3 Disjoncteur"]  # a breaker is a -Q (IEC 81346-2)


def test_the_pieces_of_a_terminal_strip_make_one_strip(rig):
    """Rule "Terminal strip if semantique.famille contains Terminal, code = semantique.groupeAssemblage": the
    pieces of B05-0 make ONE terminal strip proposed with its objects; a Terminal rule can also take the strip of
    a terminal from a property (user rule E2 2026-11-12)."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    piece = lambda g: {"semantique": {"famille": "Terminal", "groupeAssemblage": g}}
    glb = _glb_of([("+ARMB05", None, [("+ARMB05-0-15__1262", piece("B05-0"), []), ("+ARMB05-0-16__1263", piece("B05-0"), []),
                                       ("+ARMB05-1-1__1300", piece("B05-1"), [])])])
    store.add_insight_model("armoire.glb", glb, analyse_glb(glb), pid)
    env = AD.create_environment(store, {"code": "B05", "name": "B05", "settings": {"tag_rules": {"rules": [
        {"domain": "system", "kind": "location", "match": "regex", "pattern": r"(?<=\+)[^\d]+"},
        {"domain": "electric", "kind": "terminal_strip", "match": "contains", "pattern": "Terminal", "prop": "semantique.famille",
         "code": "prop", "code_prop": "semantique.groupeAssemblage"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    strips = [o for o in SI.identify(store, pid)["objects"] if o["kind"] == "terminal_strip"]
    assert [(o["key"], o["code"], len(o.get("members") or [o])) for o in strips] == [("strip:B05-0", "B05-0", 2), ("object:3", "B05-1", 1)]
    assert "formé de 2 objets" in strips[0]["justification"]
    SI.apply(store, pid, {"keys": ["strip:B05-0"]})
    strips = {o["code"]: o for o in SI.identify(store, pid)["objects"] if o["kind"] == "terminal_strip"}
    assert strips["B05-0"]["status"] == "validated" and strips["B05-1"]["status"] == "new"
    # the same pieces as terminals, their strip from the property: the strips deduced from their terminals
    AD.update_environment(store, env["id"], {"settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "terminal", "match": "contains", "pattern": "Terminal", "prop": "semantique.famille",
         "strip_prop": "semantique.groupeAssemblage"}]}}, "version": AD.get_environment(store, env["id"])["version"]})
    p = SI.identify(store, pid)
    ded = {o["code"]: o for o in p["objects"] if o.get("deduced")}
    assert sorted(ded) == ["B05-0", "B05-1"] and len(ded["B05-0"]["terminals"]) == 2


def test_a_business_object_of_the_digital_twin_follows_the_lifecycle_of_its_kind(rig):
    """User 2026-11-13: the kinds of the tag rules (equipment, terminal strips, wires, rails, accessories…) are
    business objects -- ONE lifecycle type "Business objects" for all of them, each object then has its own status."""
    from electra_backend import admin as AD
    from electra_backend import lifecycle as LC

    store, pipeline, pid = rig
    _glb(store, pid)
    m = store.list_insight_models(pid)[0]
    model = store.get_insight_model(m["id"])
    model["summary"]["nodes"][7]["name"] = "BORNIER_X7_+CAB1"
    store.set_insight_summary(m["id"], model["summary"])
    store.conn.commit()
    env = AD.create_environment(store, {"code": "BOL", "name": "BOL", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "terminal_strip", "match": "prefix", "pattern": "BORNIER"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    assert set(LC.OBJECT_KINDS) == {"equipment", "terminal_strip", "terminal", "cable", "wire", "connector", "rail",
                                    "mounting_plate", "duct", "accessory", "electromech"}
    lc = LC.create_lifecycle(store, {"name": "BO", "states": [
        {"key": "draft", "label": "Brouillon", "category": "new", "initial": True},
        {"key": "ok", "label": "Validé", "category": "done"}],
        "transitions": [{"from": "draft", "to": "ok", "kind": "promote"}]})
    LC.assign(store, "business_object", lc["id"])
    obj = next(x for x in _members(store, pid)["members"]["none"] if x["name"] == "BORNIER_X7_+CAB1")
    ref = f"object:{obj['model_id']}/{obj['kind']}/{obj['name']}"
    assert LC.describe(store, ref)["project_id"] == pid and LC.describe(store, ref)["type"] == "business_object"
    assert LC.describe(store, ref)["kind"] == "terminal_strip"
    assert LC.states_for(store, [ref])[ref]["key"] == "draft"
    LC.apply_transition(store, ref, to="ok")
    assert LC.states_for(store, [ref])[ref]["key"] == "ok"
    with pytest.raises(Exception):
        LC.describe(store, f"object:{obj['model_id']}/nope/{obj['name']}")


def test_one_lifecycle_type_for_the_business_objects_of_the_digital_twin(rig):
    """The objects of the Digital twin (equipment, terminal strips, terminals, cables...) are ONE object type,
    "Business objects", for the lifecycles; an assignment made to one of the former types is kept (2026-11-13)."""
    from electra_backend import lifecycle as LC

    store = rig[0]
    LC._schema(store)
    assert [k for k, v in LC.TYPES.items() if v[3] == "twin"] == ["business_object"]
    lc = LC.list_lifecycles(store)[0]
    store.conn.execute("INSERT INTO lifecycle_assignments VALUES ('terminal_strip', ?, 1)", (lc["id"],))
    store.conn.commit()
    LC._ready.clear()
    LC._schema(store)
    assert LC.assignments(store).get("business_object") == lc["id"] and "terminal_strip" not in LC.assignments(store)


def test_the_tree_reads_the_model_and_can_be_run_again(rig, monkeypatch):
    """The tree is a view of the model (user request 2026-12-11): reading it runs no analysis of the scene; "Re-run the
    analysis" (refresh) attaches the validated objects again by the interpretation and updates the model."""
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    _members(store, pid)
    W._MEMBERS_CACHE.clear()
    calls = []
    real = SI.identify
    monkeypatch.setattr(SI, "identify", lambda *a, **k: calls.append(1) or real(*a, **k))
    W.scene_members(store, pid)
    W.scene_members(store, pid)
    assert calls == []  # read from the model
    seen = []
    monkeypatch.setattr(SI, "identify", lambda *a, **k: (k.get("progress") and seen.append(1)) or real(*a, **k))
    W.scene_members(store, pid, refresh=True)
    assert seen  # the analysis reports its progress
    assert W.members_progress(pid) == {"percent": 100, "step": "done", "running": False}


def test_a_location_rule_reads_a_digital_twin_property(rig):
    """User request 2026-11-14: a System location rule can read a Digital Twin property. An object carrying it IS that
    location (the cabinet); an electrical object carrying it is IN that location, whatever its tag says."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    cab = {"semantique": {"famille": "Armoire", "localisation": "ARM"}}
    eq = {"semantique": {"famille": "Component", "localisation": "ARM", "groupeAssemblage": "XR02"}}
    glb = _glb_of([("Armoire principale", cab, [("PEIGNE 27358", eq, [])])])
    store.add_insight_model("arm.glb", glb, analyse_glb(glb), pid)
    env = AD.create_environment(store, {"code": "LOCP", "name": "LOCP", "settings": {"tag_rules": {"rules": [
        {"domain": "system", "kind": "location", "match": "regex", "pattern": ".+", "prop": "semantique.localisation"},
        {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "Component", "prop": "semantique.famille",
         "code": "prop", "code_prop": "semantique.groupeAssemblage"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    locs = [i for i in p["items"] if i["kind"] == "location"]
    assert [i["code"] for i in locs] == ["+ARM"] and locs[0]["object"]["name"] == "Armoire principale"
    assert "semantique.localisation" in str(locs[0]["justification"]) or locs[0]["code"] == "+ARM"
    xr = next(o for o in p["objects"] if o["kind"] == "equipment")
    assert xr["tag_location"] == "+ARM" and xr["code"] == "XR02"
    W.create(store, pid, {"kind": "location", "code": "+ARM"})
    _locations_in_progress(store)
    assert any(x.get("label") == "XR02" for x in _members(store, pid)["members"]["location"]["+ARM"])


def test_the_tree_names_a_sub_category_by_its_label(rig):
    """User report 2026-11-16: a sub-category of the organisation ("x_enclosure", created in EtapX Admin) is named in
    the tree by its label, not by its id."""
    from electra_backend import admin as AD

    store, pipeline, pid = rig
    _glb(store, pid)
    env = AD.create_environment(store, {"code": "KND", "name": "KND", "settings": {"tag_rules": {
        "kinds": {"accessory": [{"id": "x_enclosure", "label": "Enveloppe"}]},
        "rules": [{"domain": "accessory", "kind": "x_enclosure", "match": "contains", "pattern": "Châssis"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    r = W.scene_members(store, pid)
    assert r["kinds"].get("x_enclosure") == "Enveloppe"


def test_hierarchical_location_included_in_and_mounted_on(rig):
    """EtapX Admin rules "Included in" (a parent property and / or the 3D tree, or by hand) and "Mounted on"
    (a property of the Digital twin and / or the 3D tree, or by hand) -- user request 2026-11-16."""
    from electra_backend import admin as AD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    glb = _glb_of([("Bâtiment B", None, [
        ("Salle électrique", {"semantique": {"parent": "Bâtiment B"}}, []),
        ("Armoire A1", {"semantique": {"parent": "Salle électrique"}}, [
            ("RAIL_DIN_1", None, [("Moteur M1", None, [])]),
            ("Disjoncteur Q1", {"semantique": {"support": "RAIL_DIN_1"}}, [])]),
    ])])
    store.add_insight_model("b.glb", glb, analyse_glb(glb), pid)
    env = AD.create_environment(store, {"code": "HIER", "name": "HIER", "settings": {"tag_rules": {
        "rules": [{"domain": "mechanic", "kind": "rail", "match": "prefix", "pattern": "RAIL"},
                  {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "M1"},
                  {"domain": "electric", "kind": "equipment", "match": "contains", "pattern": "Q1"}],
        "hierarchy": {"contains": {"prop": "semantique.parent", "tree": True}, "mounted": {"prop": "extras.semantique.support", "tree": True}}}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    locs = {i["object"]["name"]: i for i in p["items"] if i["kind"] == "location"}
    sal, arm, bat = locs["Salle électrique"], locs["Armoire A1"], locs["Bâtiment B"]
    assert sal["parent"] == bat["code"] and sal["parent_via"] == "prop" and "incluse dans" in sal["justification"]
    assert arm["parent"] == sal["code"] and arm["parent_via"] == "prop"
    objs = {o["name"]: o for o in p["objects"]}
    assert objs["Disjoncteur Q1"]["mounted_on"] == "RAIL_DIN_1" and objs["Disjoncteur Q1"]["mounted_via"] == "prop"
    assert objs["Moteur M1"]["mounted_on"] == "RAIL_DIN_1" and objs["Moteur M1"]["mounted_via"] == "tree"
    assert objs["RAIL_DIN_1"]["mounted_on"] == arm["code"] and objs["RAIL_DIN_1"]["mounted_kind"] == "location"
    # by hand: the cabinet is in the building, the motor on nothing else than... the cabinet
    SI.apply(store, pid, {"keys": [], "hierarchy": {"contains": {arm["code"]: bat["code"]}, "mounted": {objs["Moteur M1"]["key"]: arm["code"]}}})
    p = SI.identify(store, pid)
    arm = next(i for i in p["items"] if i["kind"] == "location" and i["object"]["name"] == "Armoire A1")
    assert arm["parent"] == bat["code"] and arm["parent_via"] == "manual"
    assert next(o for o in p["objects"] if o["name"] == "Moteur M1")["mounted_via"] == "manual"
    # a loop is never kept
    SI.apply(store, pid, {"keys": [], "hierarchy": {"contains": {bat["code"]: arm["code"]}}})
    c = SI.identify(store, pid)["hierarchy"]["contains"]
    assert not (c.get(bat["code"], {}).get("parent") == arm["code"] and c.get(arm["code"], {}).get("parent") == bat["code"])


def test_the_tree_follows_included_in_and_mounted_on(rig):
    """User request 2026-11-16: the hierarchical location of EtapX Admin is used by the tree -- a location inside the
    one it is included in, an object inside the one it is mounted on."""
    from electra_backend import admin as AD

    store, pipeline, pid = rig
    glb = _glb_of([("+BAT", None, [("+ARM", None, [("RAIL_1", None, [("K1_EQ", None, [])])])])])
    store.add_insight_model("bat.glb", glb, analyse_glb(glb), pid)
    env = AD.create_environment(store, {"code": "HIER", "name": "HIER", "settings": {"tag_rules": {
        "hierarchy": {"contains": {"enabled": True, "tree": True}, "mounted": {"enabled": True, "tree": True}},
        "rules": [{"domain": "mechanic", "kind": "rail", "match": "prefix", "pattern": "RAIL_"},
                  {"domain": "electric", "kind": "equipment", "match": "suffix", "pattern": "_EQ"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    for code in ("+BAT", "+ARM"):
        W.create(store, pid, {"kind": "location", "code": code})
    _locations_in_progress(store)
    r = _members(store, pid)
    assert r["parents"].get("+ARM") == "+BAT"
    allm = [x for lst in r["members"]["location"].values() for x in lst] + r["members"]["none"]
    eq = next(x for x in allm if x["kind"] == "equipment")
    assert eq["mounted_on"] == "RAIL_1" and eq["mounted_kind"] == "object", eq


def test_mounted_on_is_read_from_the_geometry(rig):
    """User 2026-11-16 ("Mounted on exists" in EtapX 3DInsight): with no property, the support of an object is the larger
    object one of its faces touches -- a device on its DIN rail, the rail on its mounting plate."""
    from electra_backend import scene_hierarchy as SH

    nodes = [
        {"index": 1, "name": "PLAQUE_1", "parent": None, "children": [], "bbox": [[0, 0, 0], [0.6, 0.8, 0.003]]},
        {"index": 2, "name": "RAIL_1", "parent": None, "children": [], "bbox": [[0.05, 0.4, 0.003], [0.55, 0.435, 0.0105]]},
        {"index": 3, "name": "U105", "parent": None, "children": [], "bbox": [[0.1, 0.38, 0.0105], [0.13, 0.46, 0.08]]},
        {"index": 4, "name": "LOIN", "parent": None, "children": [], "bbox": [[2, 2, 2], [2.1, 2.1, 2.1]]}]
    objs = [{"key": f"object:{n['index']}", "index": n["index"], "name": n["name"], "code": n["name"],
             "kind": {1: "mounting_plate", 2: "rail", 3: "equipment", 4: "equipment"}[n["index"]]} for n in nodes]
    r = SH.compute(nodes, {}, [], objs, None)
    m = r["mounted"]
    assert m["object:3"]["on"] == "RAIL_1" and m["object:3"]["via"] == "rule"  # the default mounting rule: equipment on a rail
    assert m["object:2"]["on"] == "PLAQUE_1"
    assert "object:4" not in m  # far from everything: mounted on nothing
    assert SH.clean({"mounted": {"geo": False}})["mounted"]["geo"] is False


def test_mounted_on_computed_by_3dinsight_is_stored_and_used(rig):
    """User decision 2026-11-16: "Mounted on" is computed by EtapX 3DInsight when the model is loaded (rays on the
    surfaces, as its panel shows it) and stored with the project; the hierarchy uses it before the box estimate."""
    from electra_backend import scene_hierarchy as SH

    store, pipeline, pid = rig
    nodes = [
        {"index": 1, "name": "MC-P1", "parent": None, "children": [], "bbox": [[0, 0, 0.09], [0.6, 0.8, 0.1]]},  # a door, in front
        {"index": 2, "name": "Gc01.v__23", "parent": None, "children": [], "bbox": [[0.05, 0.4, 0.0], [0.55, 0.435, 0.01]]},
        {"index": 3, "name": "U105__6", "parent": None, "children": [], "bbox": [[0.1, 0.38, 0.01], [0.13, 0.46, 0.08]]}]
    objs = [{"key": "object:1", "index": 1, "name": "MC-P1", "code": "MC-P1", "kind": "x_enclosure"},
            {"key": "object:3", "index": 3, "name": "U105__6", "code": "U105", "kind": "equipment"}]
    with pytest.raises(ValueError):
        SH.save_stored3d(store, pid, {"mounted": {}})
    rec = SH.save_stored3d(store, pid, {"model_id": "m3d_x", "version": 1, "mounted": {"3": "Gc01.v__23", "x": "bad"}})
    assert rec == {"model_id": "m3d_x", "version": 1, "count": 1}
    assert SH.stored3d(store, pid, "m3d_other") == {}  # another model: nothing
    got = SH.compute(nodes, {}, [], objs, None, None, SH.stored3d(store, pid, "m3d_x")["mounted"])["mounted"]
    assert got["object:3"] == {"on": "Gc01.v__23", "on_kind": "", "via": "3d", "value": "Gc01.v__23"}  # not the door


def test_mounted_on_reads_the_property_in_any_group_of_the_digital_twin(rig):
    """User report 2026-11-16: "U105 Mounted on (harness) = U103" -- the rule names the property "Mounted on", the
    Digital twin has it in its "harness" group: read all the same, before the geometry."""
    from electra_backend import scene_hierarchy as SH

    nodes = [{"index": 1, "name": "U103", "parent": None, "children": [], "bbox": [[0, 0, 0], [0.2, 0.2, 0.1]]},
             {"index": 2, "name": "U105", "parent": None, "children": [], "bbox": [[0, 0, 0.1], [0.1, 0.1, 0.15]]}]
    objs = [{"key": f"object:{n['index']}", "index": n["index"], "name": n["name"], "code": n["name"], "kind": "equipment"} for n in nodes]
    props = {2: {"harness.Mounted on": "U103", "harness.Other": "x"}}
    for rule in ("Mounted on", "mounted_on", "harness.Mounted on", "extras.harness.Mounted on"):
        got = SH.compute(nodes, props, [], objs, {"mounted": {"enabled": True, "prop": rule}}, None, {"2": "MC-P2__2"})["mounted"]
        assert got["object:2"]["on"] == "U103" and got["object:2"]["via"] == "prop", (rule, got)
    assert SH.hier_prop({"a.Mounted on": ""}, "Mounted on") is None
    assert SH.hier_prop({"harness.Mounted onto": "X"}, "Mounted on") is None  # another property


def test_the_property_mounted_on_absent_is_the_field_of_3dinsight(rig):
    """User 2026-11-16 (rule H2 "Digital Twin property = Mounted on", geometry unticked; the 3DInsight panel shows
    "U103__4 Mounted on U105__6"): the object has no such property -- the field of that name in 3DInsight is used."""
    from electra_backend import scene_hierarchy as SH

    nodes = [{"index": 4, "name": "U103__4", "parent": None, "children": [], "bbox": [[0, 0, 0], [0.09, 0.04, 0.22]]},
             {"index": 6, "name": "U105__6", "parent": None, "children": [], "bbox": [[0, 0.05, 0], [0.2, 0.3, 0.3]]}]
    objs = [{"key": "object:4", "index": 4, "name": "U103__4", "code": "U103", "kind": "equipment"},
            {"key": "object:6", "index": 6, "name": "U105__6", "code": "U105", "kind": "equipment"}]
    rule = {"mounted": {"enabled": True, "prop": "Mounted on", "tree": False, "geo": False}}
    got = SH.compute(nodes, {}, [], objs, rule, None, {"4": "U105__6"})["mounted"]
    assert got["object:4"]["on"] == "U105" and got["object:4"]["via"] == "3d", got
    # the property, when the object has it, first
    got = SH.compute(nodes, {4: {"harness.Mounted on": "U105"}}, [], objs, rule, None, {"4": "X"})["mounted"]
    assert got["object:4"]["via"] == "prop"
    # another property name, geometry unticked: the geometry is not used
    rule2 = {"mounted": {"enabled": True, "prop": "support", "tree": False, "geo": False}}
    assert "object:4" not in SH.compute(nodes, {}, [], objs, rule2, None, {"4": "U105__6"})["mounted"]


def test_mounted_on_follows_the_mounting_rules_by_kind(rig):
    """User rule 2026-11-16: by default the equipment is mounted on the rails, the rails on the mounting plates, the
    cable channels and the mounting plates on the enclosures; a rule of EtapX Admin wins for the kinds it names."""
    from electra_backend import scene_hierarchy as SH

    nodes = [
        {"index": 1, "name": "ARMOIRE", "parent": None, "children": [], "bbox": [[0, 0, 0], [0.8, 1.2, 0.4]]},
        {"index": 2, "name": "PLAQUE", "parent": None, "children": [], "bbox": [[0.05, 0.05, 0.0], [0.75, 1.15, 0.003]]},
        {"index": 3, "name": "RAIL", "parent": None, "children": [], "bbox": [[0.1, 0.5, 0.003], [0.7, 0.535, 0.0105]]},
        {"index": 4, "name": "GOULOTTE", "parent": None, "children": [], "bbox": [[0.1, 0.6, 0.003], [0.7, 0.66, 0.063]]},
        {"index": 5, "name": "K1", "parent": None, "children": [], "bbox": [[0.2, 0.48, 0.0105], [0.25, 0.56, 0.08]]},
        {"index": 6, "name": "H1", "parent": None, "children": [], "bbox": [[0.3, 0.9, 0.38], [0.33, 0.93, 0.43]]}]
    kinds = {1: "x_enclosure", 2: "mounting_plate", 3: "rail", 4: "duct", 5: "equipment", 6: "equipment"}
    objs = [{"key": f"object:{n['index']}", "index": n["index"], "name": n["name"], "code": n["name"], "kind": kinds[n["index"]],
             "label": "Enclosure" if n["index"] == 1 else n["name"]} for n in nodes]
    # EtapX 3DInsight met the duct first for the rail and for K1 (nearest), the door-like enclosure for H1
    cands = {"3": ["GOULOTTE", "PLAQUE"], "5": ["GOULOTTE", "RAIL"], "6": ["ARMOIRE"]}
    first = {k: v[0] for k, v in cands.items()}
    m = SH.compute(nodes, {}, [], objs, None, None, first, cands)["mounted"]
    assert m["object:5"]["on"] == "RAIL" and m["object:5"]["via"] == "rule", m["object:5"]
    assert m["object:3"]["on"] == "PLAQUE" and m["object:3"]["via"] == "rule"
    assert m["object:2"]["on"] == "ARMOIRE" and m["object:2"]["via"] == "rule"  # the enclosure holding it (boxes)
    assert m["object:4"]["on"] == "ARMOIRE"
    assert m["object:6"]["on"] == "ARMOIRE"  # no rail near it: the geometry as it is
    assert "règle de montage" in SH.why(m["object:5"], "", "fr")
    # EtapX Admin: the rails on the enclosure directly -- wins for the rails, the default stays for the others
    st = SH.clean({"mounted": {"kinds": [{"kinds": ["rail"], "on": ["enclosure"]}]}})
    m = SH.compute(nodes, {}, [], objs, st, None, first, cands)["mounted"]
    assert m["object:3"]["on"] == "ARMOIRE" and m["object:5"]["on"] == "RAIL"
    assert [r["kinds"] for r in SH.kind_rules(st["mounted"])] == [["rail"], ["equipment", "terminal_strip"], ["duct"], ["mounting_plate"]]
    with pytest.raises(ValueError):
        SH.clean({"mounted": {"kinds": "rail"}})
    assert SH.clean({"mounted": {"kinds": [{"kinds": "rail, duct", "on": ["enclosure"]}, {"kinds": [], "on": ["x"]}]}})["mounted"]["kinds"] == [
        {"kinds": ["rail", "duct"], "on": ["enclosure"]}]


def test_mounted_on_typed_by_hand_wins_and_keeps_an_unknown_support(rig):
    """User request 2026-11-16: "Mounted on" not computable -> a value typed by hand (EtapX 3DInsight panel), kept with
    the project, winning over the rules; a support no rule recognises is kept as typed."""
    from electra_backend import scene_hierarchy as SH

    store, pipeline, pid = rig
    nodes = [{"index": 1, "name": "U103", "parent": None, "children": [], "bbox": [[0, 0, 0], [0.1, 0.1, 0.1]]},
             {"index": 2, "name": "U105", "parent": None, "children": [], "bbox": [[5, 5, 5], [5.2, 5.2, 5.2]]}]
    objs = [{"key": f"object:{n['index']}", "index": n["index"], "name": n["name"], "code": n["name"], "kind": "equipment"} for n in nodes]
    SH.save_manual(store, pid, {"mounted": {"object:1": "U105", "object:2": "Châssis 7"}})
    m = SH.compute(nodes, {}, [], objs, None, SH.manual(store, pid), {"1": "X"})["mounted"]
    assert m["object:1"] == {"on": "U105", "on_kind": "object", "via": "manual", "value": "U105"}
    assert m["object:2"]["on"] == "Châssis 7" and m["object:2"]["on_kind"] == ""
    SH.save_manual(store, pid, {"mounted": {"object:2": ""}})  # empty: back to the calculation
    assert "object:2" not in SH.manual(store, pid)["mounted"]


def test_the_tree_is_a_view_of_the_model(rig):
    """User request 2026-12-11: every interpretation feeds the model -- the validated 3D objects with their function and
    location as the interpretation attaches them (not only the = / + of their code), the schematic's devices -- and the
    tree of EtapX Model is a view of the model: a relation removed from the model moves the object in the tree."""
    import json as _json

    from electra_backend import admin as AD
    from electra_backend import model as MD
    from electra_backend import scene_identify as SI

    store, pipeline, pid = rig
    _glb(store, pid)
    _locations_in_progress(store)
    env = AD.create_environment(store, {"code": "TREEM", "name": "TREEM", "settings": {"tag_rules": {"rules": [
        {"domain": "electric", "kind": "equipment", "match": "prefix", "pattern": "moteur"},
        {"domain": "system", "kind": "function", "match": "contains", "pattern": "pompe"}]}}})
    AD.place_project(store, pid, {"env_id": env["id"]})
    p = SI.identify(store, pid)
    SI.apply(store, pid, {"keys": [i["key"] for i in p["items"] if i["status"] == "new"]})
    tree = _members(store, pid)
    assert tree["source"] == "model"
    pump = next(i for i in SI.identify(store, pid)["items"] if i["key"] == "plant:3")["code"]
    motor = next(x for x in tree["members"]["plant"][pump] if x["name"] == "Moteur M1")
    # in the model: the motor, part of the pump function (found by the 3D tree, its name has no "=")
    view = MD.view(store, pid)
    by_id = {o["id"]: o for o in view["objects"]}
    mo = by_id[motor["object_id"]]
    assert mo["data"]["view"]["name"] == "Moteur M1" and mo["data"]["function"] == pump
    rel = next(r for r in view["relations"] if r["source"] == mo["id"] and r["kind"] == "part_of")
    assert by_id[rel["target"]]["kind"] == "function" and by_id[rel["target"]]["data"]["code"] == pump
    # the schematic's devices are objects of the model too, part of =A1 and in +CAB1
    plants = {x["plant"]: x for x in tree["plants"]}
    assert "=A1" in plants and sum(len(l["devices"]) for l in plants["=A1"]["locations"]) == 6
    assert [l["location"] for l in plants["=A1"]["locations"]] == ["+CAB1"]
    sch = [o for o in view["objects"] if o["data"].get("device_id")]
    assert len(sch) >= 6 and all(any(r["source"] == o["id"] and r["kind"] == "located_in" for r in view["relations"]) for o in sch)
    # EtapX 3DInsight reads the model of the selected 3D object: its function at the end of its relation
    got = MD.object_by_link(store, pid, f"m3d:{motor['model_id']}:{motor['index']}")
    assert got["id"] == mo["id"] and got["related"][rel["target"]]["label"] == pump
    assert MD.object_by_link(store, pid, f"m3d:{motor['model_id']}:999999") is None
    # a click on a piece of the motor (not in the model): its parent, the motor, is found
    got, link = MD.object_by_links(store, pid, [f"m3d:{motor['model_id']}:999999", f"m3d:{motor['model_id']}:{motor['index']}"])
    assert got["id"] == mo["id"] and link.endswith(f":{motor['index']}")
    assert MD.object_by_links(store, pid, [f"m3d:{motor['model_id']}:999999"]) == (None, None)
    # the relation removed from the model: the motor leaves the function in the tree
    MD.apply_changes(store, pid, {"changes": [{"op": "delete", "relation": {"id": rel["id"]}}]})
    again = W.scene_members(store, pid)["members"]["plant"].get(pump) or []
    assert "Moteur M1" not in [x["name"] for x in again]
    # a reset empties the model: no 3D object left in the tree, the schematic's devices stay
    mid = store.list_insight_models(pid)[0]["id"]
    W.reset_model(store, mid)
    after = W.scene_members(store, pid)
    objs = [x for lst in after["members"]["location"].values() for x in lst] + after["members"]["none"]
    assert not [x for x in objs if x.get("object_id")]
    assert sum(len(l["devices"]) for p in after["plants"] for l in p["locations"]) >= 6
    assert _json.loads(store.get_library_meta(f"scene_attach:{pid}") or "{}") == {}
