"""Power distribution / backup recipes (recipes_power.py): circuit-breaker feeders, HVAC unit
feeder, UPS, mains / generator transfer switch -- the schematics of the reference functions
ref.feeder_breaker, ref.hvac_unit_feeder, ref.ups and ref.generator_ats.
(Every recipe is also drawn with its default parameters and a DRC without error by
test_function_library.test_every_recipe_draws_without_drc_error.)"""

import os

import pytest

from electra_backend import function_catalog as C
from electra_backend.assistant import recipes
from electra_backend.importer import import_qet_file
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser import links
from qet_parser.model import QetParseError

MOTOR = os.path.join(os.path.dirname(__file__), "fixtures", "simple_motor_circuit.qet")
POWER = ("feeder_breaker", "hvac_unit_feeder", "ups", "generator_ats")


def _generate(recipe_id, params):
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = import_qet_file(store, MOTOR)
    r = pipeline.execute(pid, "generate_circuit", {"recipe": recipe_id, "params": params})
    assert r["ok"], r["errors"]
    assert pipeline.commit_change(pid, r["command_id"])["ok"]
    drc = pipeline.run_drc_tool(pid)
    assert drc["errors"] == [], drc["errors"]
    return store, pid, r["data"]


def test_reference_functions_now_have_a_schematic():
    for fid, rid in (("ref.feeder_breaker", "feeder_breaker"), ("ref.hvac_unit_feeder", "hvac_unit_feeder"),
                     ("ref.ups", "ups"), ("ref.generator_ats", "generator_ats")):
        assert C.get(fid)["recipe"] == rid and rid in recipes.RECIPES
        r = recipes.get(rid)
        assert r.category == "power" and r.name_en and r.description_en


def test_feeders_four_per_folio():
    store, pid, d = _generate("feeder_breaker", {"count": 8, "rating": 250, "section": "95", "function": "Départ TGBT A"})
    assert len(d["folios"]) == 2
    qs = [x for x in d["devices"] if x["role"] == "cb_3p"]
    assert len(qs) == 8 and len({q["label"] for q in qs}) == 8
    assert sum(1 for x in d["devices"] if x["role"] == "terminal") == 32  # L1 L2 L3 PE per feeder
    project = store.load_project(pid)
    for f in d["folios"]:
        dg = project._diagram_of(f["id"])
        assert sum(1 for dev in dg.devices if dev.qet_type.endswith("disjonct-m_3f.elmt")) == 4
        assert all(dev.x <= 1000 and dev.y <= 660 for dev in dg.devices)
    assert "250 A" in d["notes"][0] and "95 mm²" in d["notes"][0] and "à vérifier" in d["notes"][0]
    store.close()


@pytest.mark.parametrize("params", [{"count": 0}, {"count": 17}, {"rating": 0}, {"section": "3"}, {"count": 2.5}])
def test_feeder_parameters_are_validated(params):
    with pytest.raises(QetParseError):
        recipes.build("feeder_breaker", params, set())


def test_hvac_unit_feeder_sizing_and_interface():
    store, pid, d = _generate("hvac_unit_feeder", {"power_kw": 15, "function": "CRAH CL11"})
    roles = sorted(x["role"] for x in d["devices"])
    assert roles.count("cb_3p") == 1 and roles.count("cb_1p") == 1 and "switch" in roles and "lamp" in roles
    assert roles.count("terminal") == 8  # L1 L2 L3 PE + run enable (2) + fault return (2)
    assert "25,5 A" in d["notes"][0] and "6 mm²" in d["notes"][0]  # 15 kW / (√3 × 400 V × 0.85)
    assert "25.5 A" in d["notes_en"][0]
    store.close()
    with pytest.raises(QetParseError):
        recipes.build("hvac_unit_feeder", {"power_kw": 80}, set())  # beyond the pre-sizing table: size manually


def test_ups_bypass_battery_and_notes():
    store, pid, d = _generate("ups", {"power_kva": 200, "rating": 400, "section": "185"})
    roles = [x["role"] for x in d["devices"]]
    assert roles.count("cb_3p") == 3 and roles.count("vfd") == 1 and roles.count("fuse_2p") == 1
    assert roles.count("terminal") == 6  # output L1 L2 L3 PE + battery + / -
    note = d["notes"][0]
    assert "200 kVA" in note and "by-pass de maintenance" in note and "verrouillé" in note and "IEC 62040" in note
    assert "à vérifier" in note
    store.close()


def test_generator_ats_interlock_and_start_contact():
    store, pid, d = _generate("generator_ats", {"rating": 400, "section": "185", "generator": "G1"})
    assert len(d["folios"]) == 2
    project = store.load_project(pid)
    km = [x for x in d["devices"] if x["role"] == "coil"]
    ka = [x for x in d["devices"] if x["role"] == "relay_coil"]
    assert len(km) == 2 and len(ka) == 1
    # every slave contact is linked to its coil (power poles, crossed NC interlocks, KA contacts)
    slaves = [x for x in d["devices"] if x["role"] in ("contactor_power_3p", "aux_no", "aux_nc")]
    assert len(slaves) == 2 + 1 + 4  # KM1 / KM2 poles, KA NO, KA NC x2, KM1 NC, KM2 NC
    masters = {x["id"] for x in km + ka}
    for s in slaves:
        dev = next(dv for dg in project.diagrams for dv in dg.devices if dv.id == s["id"])
        m = links.master_of(project, dev)
        assert m is not None and m.id in masters
    notes = d["notes"][0]
    assert "verrouillage mécanique" in notes and "schéma fonctionnel de principe" in notes and "G1" in notes
    store.close()


@pytest.mark.parametrize("recipe_id", POWER)
def test_power_recipes_are_listed_for_the_assistant(recipe_id):
    ids = {r["id"] for r in recipes.describe()}
    assert recipe_id in ids
