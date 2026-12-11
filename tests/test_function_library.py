"""EtapX Catalog: the function library (reference catalog + user variants and
schematics), its HTTP API, and every generator recipe drawn through the
pipeline with a DRC that finds no error."""

import json
import os
import urllib.request

import pytest

from electra_backend import function_catalog as C
from electra_backend import function_library as L
from electra_backend.api import serve
from electra_backend.assistant import recipes
from electra_backend.errors import ApiError
from electra_backend.importer import import_qet_file
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "qet_features.qet")
MOTOR = os.path.join(HERE, "fixtures", "simple_motor_circuit.qet")
K1 = "{k1-0000-0000-0000-000000000002}"
S1 = "{s1-0000-0000-0000-000000000001}"


@pytest.fixture
def rig():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, FIXTURE)
    yield store, pipeline, pid
    store.close()


# ---------------------------------------------------------------- reference catalog


def test_reference_catalog_is_consistent():
    fams = {f["id"] for f in C.families()}
    assert len(C.FUNCTIONS) >= 70 and len(fams) == 12
    ids = [f["id"] for f in C.FUNCTIONS]
    assert len(ids) == len(set(ids))
    for f in C.FUNCTIONS:
        assert f["family"] in fams and f["name"] and f["name_en"] and f["description"] and f["iec_class"]
        assert f["recipe"] is None or f["recipe"] in recipes.RECIPES
    # every recipe is reachable from the catalog
    assert {f["recipe"] for f in C.FUNCTIONS if f["recipe"]} == set(recipes.RECIPES)


@pytest.mark.parametrize("recipe_id", sorted(recipes.RECIPES))
def test_every_recipe_draws_without_drc_error(recipe_id):
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, MOTOR)
    r = pipeline.execute(pid, "generate_circuit", {"recipe": recipe_id, "params": {}})
    assert r["ok"], r["errors"]
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    drc = pipeline.run_drc_tool(pid)
    assert drc["errors"] == [], drc["errors"]
    project = store.load_project(pid)
    for f in r["data"]["folios"]:  # everything inside the folio's drawing area
        d = project._diagram_of(f["id"])
        assert all(dev.y <= 660 and dev.x <= 1000 for dev in d.devices), f
    store.close()


# ---------------------------------------------------------------- user library


def test_every_reference_function_says_whether_the_digital_twin_can_deduce_it(rig):
    """The 'deducible from the twin' attribute: yes (visible equipment / terminals), partial (the load
    is visible, not how it is fed or controlled), no (content of a board, invisible circuits)."""
    assert set(C.TWIN) == {f["id"][4:] for f in C.FUNCTIONS}  # every reference function, nothing else
    for f in C.FUNCTIONS:
        assert f["twin"] in C.TWIN_LEVELS and f["twin_note"] and f["twin_note_en"]
    count = {lvl: sum(f["twin"] == lvl for f in C.FUNCTIONS) for lvl in C.TWIN_LEVELS}
    assert count == {"yes": 12, "partial": 26, "no": 40}
    tw = lambda fid: C.get(fid)["twin"]  # noqa: E731
    assert tw("ref.lv_transformer") == tw("ref.ups") == tw("ref.lighting_circuit") == "yes"
    assert tw("ref.dol_starter") == tw("ref.vfd_drive") == tw("ref.main_incomer") == "partial"
    assert tw("ref.feeder_breaker") == tw("ref.rcd_protection") == tw("ref.plc_inputs") == "no"
    assert tw("ref.distribution_diagram") == "no"  # a document, not a function
    # served by the library, and inherited by a variant from its reference function
    store, _, _ = rig
    listed = L.list_all(store)["functions"]
    assert next(f for f in listed if f["id"] == "ref.feeder_breaker")["twin"] == "no"
    fn = L.create(store, {"kind": "variant", "name": "Pompe P2", "family": "motors", "recipe": "pump_level_control",
                          "params": {"power_kw": 4}})
    assert fn["twin"] == "partial" and fn["twin_note"] == C.get("ref.pump_level_control")["twin_note"]


def test_variant_create_update_delete(rig):
    store, _, _ = rig
    fn = L.create(store, {"kind": "variant", "name": "Pompe de relevage 7,5 kW", "family": "motors",
                          "recipe": "pump_level_control", "params": {"power_kw": 7.5, "control_voltage": "24VDC"}})
    assert fn["editable"] and fn["reference_id"] == "ref.pump_level_control" and fn["iec_class"] == "K"
    assert fn["defaults"] == {"power_kw": 7.5, "control_voltage": "24VDC"}
    with pytest.raises(ApiError):
        L.update(store, fn["id"], {"params": {"power_kw": 500}})  # outside the recipe's range
    fn = L.update(store, fn["id"], {"name": "Pompe P1", "params": {"power_kw": 5.5}})
    assert fn["name"] == "Pompe P1" and fn["defaults"] == {"power_kw": 5.5}
    listed = L.list_all(store)
    ref = next(f for f in listed["functions"] if f["id"] == "ref.pump_level_control")
    assert fn["id"] in ref["user_variants"]
    L.delete(store, fn["id"])
    assert all(f["id"] != fn["id"] for f in L.list_all(store)["functions"])
    with pytest.raises(ApiError):
        L.delete(store, "ref.dol_starter")  # read-only


def test_schematic_saved_from_a_selection_is_inserted_on_a_new_folio(rig):
    store, pipeline, pid = rig
    frag = pipeline.execute(pid, "copy_devices", {"device_ids": [S1, K1]})["data"]
    fn = L.create(store, {"kind": "fragment", "name": "Commande S1 / K1", "family": "control",
                          "description": "Bouton et bobine", "fragment": frag})
    assert fn["kind"] == "fragment" and fn["has_schema"]
    full = L.get_function(store, fn["id"], with_fragment=True)
    folios = len(store.load_project(pid).diagrams)
    r = pipeline.execute(pid, "insert_fragment", {"fragment": full["fragment"], "function_id": fn["id"],
                                                 "function_name": fn["name"]}, dry_run=True)
    assert r["ok"] and r["status"] == "pending_approval" and r["pending_revision_id"]
    assert len(store.load_project(pid).diagrams) == folios  # preview only
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    project = store.load_project(pid)
    assert len(project.diagrams) == folios + 1
    new = project.diagrams[-1]
    assert len(new.devices) == 2 and new.title == "Commande S1 / K1"
    with pytest.raises(ApiError):
        L.create(store, {"kind": "fragment", "name": "x", "family": "control", "fragment": {"format": "nope"}})


def test_library_http_api(rig):
    store, pipeline, pid = rig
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
        st, lib = call("GET", "/library")
        assert st == 200 and len(lib["families"]) == 12
        # reference functions + the QElectroTech examples pack, imported once on first use
        n_examples = len(L.load_pack("qet_examples")["functions"])
        assert len(lib["functions"]) == len(C.FUNCTIONS) + n_examples
        assert lib["packs"] == [{"id": "qet_examples", "title": "Exemples EtapX Catalog", "count": n_examples}]
        st, again = call("POST", "/library/packs/qet_examples/import")
        assert st == 200 and again["added"] == 0  # already there
        st, out = call("POST", "/library/functions", {"kind": "variant", "name": "DOL 11 kW", "family": "motors",
                                                       "recipe": "dol_starter", "params": {"power_kw": 11}})
        assert st == 200 and out["function"]["name"] == "DOL 11 kW"
        fid = out["function"]["id"]
        st, out = call("POST", f"/library/functions/{fid}", {"description": "Convoyeur principal"})
        assert st == 200 and out["function"]["description"] == "Convoyeur principal"
        st, out = call("POST", "/library/functions/ref.dol_starter", {"name": "x"})
        assert st == 400
        st, out = call("DELETE", f"/library/functions/{fid}")
        assert st == 200
        st, out = call("GET", f"/library/functions/{fid}")
        assert st == 404
    finally:
        httpd.shutdown()


def test_examples_pack_functions_insert_cleanly(rig):
    """Every function of the QElectroTech examples pack inserts on a new folio
    without introducing a DRC error."""
    store, pipeline, pid = rig
    for f in L.load_pack("qet_examples")["functions"]:
        r = pipeline.execute(pid, "insert_fragment", {"fragment": f["fragment"], "function_name": f["name"]}, dry_run=True)
        assert r["ok"] and r["errors"] == [], (f["name"], r["errors"])
        pipeline.reject_change(pid, r["command_id"])


def test_deleted_example_is_not_reimported_automatically(rig):
    store, _, _ = rig
    lib = L.list_all(store)
    ex = next(f for f in lib["functions"] if f.get("source", "").startswith("Exemple EtapX Catalog"))
    L.delete(store, ex["id"])
    assert all(f["id"] != ex["id"] for f in L.list_all(store)["functions"])
    assert not any(f["name"] == ex["name"] and f.get("source") == ex["source"] for f in L.list_all(store)["functions"])


def test_preview_draws_without_touching_any_project(rig):
    store, pipeline, pid = rig
    folios = len(store.load_project(pid).diagrams)
    out = L.preview(store, "ref.star_delta_starter", {"power_kw": 22})
    assert len(out["folios"]) == 2 and all(f["svg"].lstrip().startswith("<") for f in out["folios"])
    assert out["summary"]
    assert L.preview(store, "ref.soft_starter")["folios"] == []  # no schematic
    ex = next(f for f in L.list_all(store)["functions"] if f["kind"] == "fragment")
    assert len(L.preview(store, ex["id"])["folios"]) == 1
    assert len(store.load_project(pid).diagrams) == folios
    assert [p["id"] for p in store.list_projects()] == [pid]


def test_preview_http_endpoint(rig):
    store, _, _ = rig
    httpd = serve(store, port=0)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        req = urllib.request.Request(base + "/library/functions/ref.psu_24vdc/preview", method="POST",
                                     data=json.dumps({"params": {"psu_current": 10}}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            body = json.loads(r.read())
        assert len(body["folios"]) == 1
    finally:
        httpd.shutdown()


def test_old_example_labels_are_migrated_once(rig):
    store, _, _ = rig
    L.list_all(store)  # seed
    ex = next(f for f in L.list_all(store)["functions"] if f["kind"] == "fragment")
    store.replace_in_library_texts("Exemple EtapX Catalog", "Exemple QElectroTech")  # an older database
    with store.conn:
        store.conn.execute("DELETE FROM library_meta WHERE key = 'labels.examples'")
    again = next(f for f in L.list_all(store)["functions"] if f["id"] == ex["id"])
    assert again["source"].startswith("Exemple EtapX Catalog")
