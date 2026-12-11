"""Schematics generated from the digital twin (twin_generation.py): functions identified from
the 3D scene -> their reference function's recipe -> ONE pipeline command held for approval,
every drawn device tied to its function "=" and location "+"."""

import json
import os
import struct

import pytest

from electra_backend import scene_identify as SI
from electra_backend import twin_generation as TG
from electra_backend import warehouse as W
from electra_backend.errors import ApiError
from electra_backend.importer import import_qet_file
from electra_backend.insight3d import analyse_glb
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser.native import new_project

MOTOR = os.path.join(os.path.dirname(__file__), "fixtures", "simple_motor_circuit.qet")

# a small data-centre layout: (name, children); every object is a unit box placed side by side
TWIN = ("Bâtiment test", [
    ("Salle électrique", [
        ("TGBT A", [("Disjoncteur Q11", []), ("Disjoncteur Q12", []), ("Disjoncteur Q13", [])]),
        ("Onduleur UPS1 (voie A)", [("Batteries UPS1", [])]),
        ("Transformateur T1 (voie A)", []),
        ("Inverseur de sources ATS1 (voie A)", []),
    ]),
    ("Zone GE extérieure", [("Groupe électrogène G1 (voie A)", [])]),
    ("Local sûreté et services", [("Contrôle d'accès", [])]),
])


def _twin_glb() -> bytes:
    pos = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5),
           (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
    idx = [0, 1, 2, 0, 2, 3, 4, 6, 5, 4, 7, 6, 0, 4, 5, 0, 5, 1, 1, 5, 6, 1, 6, 2, 2, 6, 7, 2, 7, 3, 3, 7, 4, 3, 4, 0]
    blob = b"".join(struct.pack("<3f", *p) for p in pos) + b"".join(struct.pack("<H", i) for i in idx)
    blob += b"\0" * ((4 - len(blob) % 4) % 4)
    nodes = []

    def add(item, x):
        name, kids = item
        i = len(nodes)
        nodes.append({"name": name, "mesh": 0, "translation": [x, 0, 0]})
        ch = [add(k, x + 2 * (n + 1)) for n, k in enumerate(kids)]
        if ch:
            nodes[i]["children"] = ch
        return i

    add(TWIN, 0)
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes,
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
           "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3",
                          "min": [-.5, -.5, -.5], "max": [.5, .5, .5]},
                         {"bufferView": 1, "componentType": 5123, "count": len(idx), "type": "SCALAR"}],
           "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 96},
                           {"buffer": 0, "byteOffset": 96, "byteLength": len(idx) * 2}],
           "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    return (struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
            + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob)


@pytest.fixture
def twin():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = store.create_project("Data center", new_project("Data center"))
    data = _twin_glb()
    store.add_insight_model("dc.glb", data, analyse_glb(data), pid)
    SI.apply(store, pid, {})  # every function / location identified from the 3D scene
    yield store, pipeline, pid
    store.close()


def _commit(pipeline, pid, params):
    r = pipeline.execute(pid, "generate_from_functions", params)
    assert r["ok"], r["errors"]
    assert r["status"] == "pending_approval"  # major tool: the person validates
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    return r


def test_plan_of_a_location_groups_its_feeders(twin):
    store, pipeline, pid = twin
    p = TG.plan(store, pid, "+TGBT-A")
    (g,) = p["groups"]
    assert g["recipe"] == "feeder_breaker" and g["location"] == "+TGBT-A" and g["params"]["count"] == 3
    assert [f["code"] for f in g["functions"]] == ["=FDR11", "=FDR12", "=FDR13"]
    assert [f["designation"] for f in g["functions"]] == ["Q11", "Q12", "Q13"]  # read on the 3D objects
    assert p["skipped"] == [] and W.list_locations(store, pid)["totals"]["devices"] == 0  # nothing written


def test_plan_of_the_whole_twin_says_what_is_skipped_and_why(twin):
    store, pipeline, pid = twin
    p = TG.plan(store, pid)
    recipes = sorted(g["recipe"] for g in p["groups"])
    assert recipes == ["feeder_breaker", "generator_ats", "ups"]
    ats = next(g for g in p["groups"] if g["recipe"] == "generator_ats")
    assert [f["code"] for f in ats["functions"]] == ["=ATS1"] and ats["params"]["generator"] == "Groupe électrogène =GEN1"
    why = {s["code"]: s["reason"] for s in p["skipped"]}
    assert "pas encore de schéma" in why["=TR1"]          # reference function without a recipe
    assert "spécifique au projet" in why["=ACS1"]          # no reference function chosen
    assert "dessinée avec =ATS1" in why["=GEN1"]           # one transfer switch, not two
    with pytest.raises(ApiError):
        TG.plan(store, pid, "+NOWHERE")
    with pytest.raises(ApiError):
        TG.plan(store, pid, codes=["=NOPE1"])


def test_generation_ties_devices_to_the_twin_in_one_revision(twin):
    store, pipeline, pid = twin
    r = _commit(pipeline, pid, TG.resolve(store, pid, {"location": "+TGBT-A",
                                                          "overrides": {"feeder_breaker": {"rating": 250, "section": "95"}}}))
    funcs = {f["code"]: f for f in r["data"]["functions"]}
    assert funcs["=FDR11"]["devices"][0] == "Q11" and funcs["=FDR13"]["device_count"] == 5  # Q + 4 terminals
    assert "250 A" in r["data"]["notes"][0]
    assert pipeline.run_drc_tool(pid)["errors"] == []
    project = store.load_project(pid)
    (dg,) = project.diagrams
    assert dg.attrs["locmach"] == "+TGBT-A" and dg.title == "+TGBT-A – Départs Q11–Q13"
    q11 = next(dev for dev in dg.devices if dev.informations.get("plant") == "=FDR11" and "disjonct" in dev.qet_type)
    assert q11.informations["location"] == "+TGBT-A" and q11.informations["function"].startswith("=FDR11")
    d = W.list_locations(store, pid)
    fdr = {f["code"]: f for f in d["plants"]}
    assert all(fdr[c]["devices"] == 5 and fdr[c]["locations"] == [{"code": "+TGBT-A", "devices": 5}]
               for c in ("=FDR11", "=FDR12", "=FDR13"))
    # drawn once: asked again, nothing left to draw in this location
    assert all("déjà dessinée" in s["reason"] for s in TG.plan(store, pid, "+TGBT-A")["skipped"])
    with pytest.raises(ApiError):
        TG.resolve(store, pid, {"location": "+TGBT-A"})
    # one revision: undone in one step
    assert pipeline.undo(pid)["ok"]
    assert not store.load_project(pid).diagrams


def test_whole_twin_drc_clean(twin):
    store, pipeline, pid = twin
    r = _commit(pipeline, pid, TG.resolve(store, pid, {}))
    assert {f["code"] for f in r["data"]["functions"]} == {"=FDR11", "=FDR12", "=FDR13", "=UPS1", "=ATS1"}
    assert pipeline.run_drc_tool(pid)["errors"] == []
    titles = [d.title for d in store.load_project(pid).diagrams]
    assert len(titles) == 1 + 2 + 1 and all(t.startswith("+SALLE-ELECTRIQUE") or t.startswith("+TGBT-A") for t in titles)


def test_a_designation_already_used_is_not_duplicated():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, MOTOR)
    used = {dev.reference for _, dev in store.load_project(pid)._all_devices() if dev.reference}
    taken = sorted(u for u in used if u.startswith("Q"))[0]
    groups = [{"recipe": "feeder_breaker", "location": "+X1", "params": {"count": 1},
               "functions": [{"code": "=F1", "designation": taken}]}]
    r = _commit(pipeline, pid, {"groups": groups})
    assert taken not in r["data"]["functions"][0]["devices"]
    assert pipeline.run_drc_tool(pid)["errors"] == []
    store.close()


@pytest.mark.parametrize("groups", [
    [],
    [{"recipe": "nope", "functions": [{"code": "=A1"}]}],
    [{"recipe": "feeder_breaker", "params": {"count": 2}, "functions": [{"code": "=A1"}]}],  # count != functions
    [{"recipe": "ups", "functions": [{"code": "=A1"}, {"code": "=A2"}]}],                   # one function per circuit
    [{"recipe": "ups", "functions": [{"code": "A1"}]}],                                       # not a function code
])
def test_malformed_groups_are_rejected(twin, groups):
    store, pipeline, pid = twin
    r = pipeline.execute(pid, "generate_from_functions", {"groups": groups})
    assert not r["ok"]


def test_assistant_offline_draws_a_location_from_the_twin(twin):
    from electra_backend.assistant.agent import Assistant, tool_definitions

    store, pipeline, pid = twin
    assert "generate_from_functions" in {t["name"] for t in tool_definitions()}
    a = Assistant(store, pipeline)
    sid = a.open_session(pid, "u")["id"]
    out = a.send(sid, "Génère les schémas de +TGBT-A", module="warehouse")
    (p,) = out["proposals"]
    assert p["tool"] == "generate_from_functions" and "=FDR11" in out["reply"] and "Q11" in out["reply"]
    assert not store.load_project(pid).diagrams  # a proposal only
    assert a.decide(sid, p["command_id"], True)["result"]["ok"]
    assert len(store.load_project(pid).diagrams) == 1
    out = a.send(sid, "Génère les schémas de +TGBT-A", module="warehouse")  # nothing left to draw: says why
    assert not out["proposals"] and "déjà dessinée" in out["reply"]


def test_assistant_offline_reads_rating_and_section(twin):
    from electra_backend.assistant.agent import Assistant

    store, pipeline, pid = twin
    a = Assistant(store, pipeline)
    sid = a.open_session(pid, "u")["id"]
    out = a.send(sid, "Génère les schémas de +TGBT-A avec des départs 250 A, section 95 mm²", module="warehouse")
    (p,) = out["proposals"]
    assert p["params"]["groups"][0]["params"]["rating"] == 250 and p["params"]["groups"][0]["params"]["section"] == "95"
    assert any("250 A" in n and "95 mm²" in n for n in p["notes"])


def test_http_plan_and_generate():
    import tempfile
    import urllib.error
    import urllib.request

    from electra_backend.api import serve

    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    pid = store.create_project("Data center", new_project("Data center"))
    data = _twin_glb()
    store.add_insight_model("dc.glb", data, analyse_glb(data), pid)
    SI.apply(store, pid, {})
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def post(path, body):
        req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    try:
        st, plan = post(f"/warehouse/projects/{pid}/generate/plan", {"location": "+TGBT-A"})
        assert st == 200 and plan["counts"]["functions"] == 3 and not store.load_project(pid).diagrams
        st, r = post(f"/warehouse/projects/{pid}/generate", {"location": "+TGBT-A"})
        assert st == 200 and r["status"] == "pending_approval" and r["command_id"]
        st, r = post(f"/warehouse/projects/{pid}/generate", {"location": "+NOWHERE"})
        assert st == 404 or st == 400
    finally:
        httpd.shutdown()
        store.close()



def test_a_location_can_be_named_by_its_label(twin):
    store, pipeline, pid = twin
    label = next(l["label"] for l in W.list_locations(store, pid)["locations"] if l["code"] == "+TGBT-A")
    assert TG.plan(store, pid, label)["location"] == "+TGBT-A"
    assert TG.plan(store, pid, "tgbt-a")["location"] == "+TGBT-A"


def _distribution(pipeline, pid, spec):
    r = pipeline.execute(pid, "generate_distribution", spec)
    assert r["ok"], r["errors"]
    assert r["status"] == "pending_approval"
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    return r


def test_distribution_of_a_location_is_read_from_the_twin(twin):
    store, pipeline, pid = twin
    p = TG.plan_distribution(store, pid, "+TGBT-A", {"rating": "250 A", "source_rating": "1600 kVA"})
    assert p["location"] == "+TGBT-A" and [f["designation"] for f in p["feeders"]] == ["Q11", "Q12", "Q13"]
    spec = p["spec"]
    assert spec["title"].startswith("+TGBT-A")
    assert spec["source"] == {"rating": "1600 kVA", "designation": "T1", "description": "=TR1"}  # same path (voie A)
    assert [f["designation"] for f in spec["feeders"]] == ["Q11", "Q12", "Q13"]
    assert all(f["rating"] == "250 A" and f["load"]["description"].startswith("=FDR") for f in spec["feeders"])
    assert not store.load_project(pid).diagrams  # nothing written
    with pytest.raises(ApiError):
        TG.plan_distribution(store, pid, "+NOWHERE")
    with pytest.raises(ApiError):
        TG.plan_distribution(store, pid, "+SALLE-ELECTRIQUE")  # no feeder there
    with pytest.raises(ApiError):
        TG.plan_distribution(store, pid, "+TGBT-A", {"colour": "red"})


def test_wiring_reuses_the_designations_of_the_distribution_diagram(twin):
    from qet_parser import distribution

    store, pipeline, pid = twin
    _distribution(pipeline, pid, TG.resolve_distribution(store, pid, {"location": "+TGBT-A"}))
    project = store.load_project(pid)
    dist = distribution.distribution_diagram_ids(project)
    assert len(dist) == 1
    on_dist = {dev.reference for dg, dev in project._all_devices() if dg.id in dist and dev.reference}
    assert {"Q11", "Q12", "Q13"} <= on_dist
    # the twin's functions are still to be drawn: the single-line does not count as their schematic
    assert [g["recipe"] for g in TG.plan(store, pid, "+TGBT-A")["groups"]] == ["feeder_breaker"]
    r = _commit(pipeline, pid, TG.resolve(store, pid, {"location": "+TGBT-A"}))
    funcs = {f["code"]: f for f in r["data"]["functions"]}
    assert [funcs[c]["devices"][0] for c in ("=FDR11", "=FDR12", "=FDR13")] == ["Q11", "Q12", "Q13"]  # not Q14..
    drc = pipeline.run_drc_tool(pid)
    assert drc["errors"] == []
    assert not [w for w in drc.get("warnings", []) if "Q11" in json.dumps(w) and "missing" in json.dumps(w).lower()]
    # a designation used twice on wiring folios is still never duplicated
    project = store.load_project(pid)
    wiring = [dev.reference for dg, dev in project._all_devices() if dg.id not in dist and dev.reference]
    assert wiring.count("Q11") == 1


def test_assistant_offline_generates_the_distribution_diagram_from_the_twin(twin):
    from electra_backend.assistant.agent import Assistant, tool_definitions

    store, pipeline, pid = twin
    assert "generate_distribution_from_twin" in {t["name"] for t in tool_definitions()}
    a = Assistant(store, pipeline)
    sid = a.open_session(pid, "u")["id"]
    out = a.send(sid, "Generate the distribution diagram of +TGBT-A, 1600 kVA, 250 A feeders", module="design")
    (p,) = out["proposals"]
    assert p["tool"] == "generate_distribution" and "Q11" in out["reply"]
    assert p["params"]["source"]["rating"] == "1600 kVA" and p["params"]["feeders"][0]["rating"] == "250 A"
    assert not store.load_project(pid).diagrams
    assert a.decide(sid, p["command_id"], True)["result"]["ok"]
    assert len(store.load_project(pid).diagrams) == 1
    out = a.send(sid, "Generate the schematics of +TGBT-A", module="warehouse")  # wiring, not distribution
    (p,) = out["proposals"]
    assert p["tool"] == "generate_from_functions"


def test_http_generate_distribution(twin):
    import urllib.error
    import urllib.request

    from electra_backend.api import serve

    store, pipeline, pid = twin
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"

    def post(path, body):
        req = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    try:
        st, r = post(f"/warehouse/projects/{pid}/generate/distribution", {"location": "+TGBT-A"})
        assert st == 200 and r["status"] == "pending_approval" and r["command_id"]
        st, r = post(f"/warehouse/projects/{pid}/generate/distribution", {"location": "+NOWHERE"})
        assert st in (400, 404)
    finally:
        httpd.shutdown()
