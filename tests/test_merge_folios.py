"""Distribution points, grouped multi-motor folios and folio merging
(the "4 motors on one power folio" structural need)."""

import pytest

from electra_backend.assistant import generator, library
from electra_backend.assistant.agent import Assistant
from electra_backend.assistant.offline import OfflinePlanner
from electra_backend.drc import run_drc
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser import annotations, folio, links, potentials
from qet_parser.collection import DISTRIBUTION_TERMINAL_CAPACITY, is_distribution_point
from qet_parser.exporter import to_string
from qet_parser.layout import conductor_points, terminal_scene_point
from qet_parser.merge import merge_diagrams
from qet_parser.model import QetParseError
from qet_parser.native import new_project
from qet_parser.parser import parse_string


def _reload(p):
    return parse_string(to_string(p))


def _paths_end_on_terminal_2(p):
    for d in p.diagrams:
        terms = {t.id: (dev, t) for dev in d.devices for t in dev.terminals}
        for c in d.conductors:
            pts = conductor_points(c, terms)
            end = terminal_scene_point(*terms[c.terminal2_id])
            assert abs(pts[-1][0] - end[0]) < 0.01 and abs(pts[-1][1] - end[1]) < 0.01, c.id


def _pot(p, pots, dev, idx):
    t = dev.terminals[idx]
    return next(i for i, x in enumerate(pots) if (dev.diagram_id, t.id) in x["terminals"])


def _supplies(d):
    return [x for x in d.devices if x.qet_type == library.get("source_3ph_pe").type_uri]


# ------------------------------------------------------------ distribution points


def test_network_supply_is_a_distribution_point_other_terminals_keep_two():
    assert is_distribution_point(library.get("source_3ph_pe").type_uri)
    assert not is_distribution_point(library.get("coil").type_uri)
    p = new_project("t")
    folio.create_diagram(p, "f")
    src = p.create_device("1", generator.embed_definition(p, library.get("source_3ph_pe").path,
                                                          library.definition_xml("source_3ph_pe")), 60, 60)
    lamps = [p.create_device("1", generator.embed_definition(p, library.get("lamp").path, library.definition_xml("lamp")),
                             200 + 60 * i, 200) for i in range(4)]
    l1 = src.terminals[library.port_index("source_3ph_pe", "L1")]
    assert l1.max_connections == DISTRIBUTION_TERMINAL_CAPACITY
    for lamp in lamps:  # four wires on ONE supply terminal: allowed
        p.connect(l1, lamp.terminals[0])
    q = _reload(p)  # the capacity survives a .qet round trip (it comes from the definition)
    assert next(t for d in q.diagrams for x in d.devices for t in x.terminals if t.id == l1.id).max_connections == 32
    a1 = lamps[0].terminals[0]
    p.connect(a1, lamps[1].terminals[1])  # 2nd wire on a lamp terminal: allowed (daisy chain)
    with pytest.raises(QetParseError, match="max_connections"):
        p.connect(a1, lamps[2].terminals[1])  # 3rd: refused


# ------------------------------------------------------------ grouped layout


def test_grouped_layout_puts_four_feeders_on_one_power_folio_with_one_supply():
    p = new_project("Pump station")
    out = generator.generate(p, "dol_starter", {"power_kw": 7.5, "count": 4, "layout": "grouped"})
    q = _reload(p)
    assert [d.title for d in q.diagrams] == ["Puissance M1–M4", "Commande M1–M4"]
    power, control = q.diagrams
    assert len(_supplies(power)) == 1 and len([x for x in power.devices if x.link_type == "slave"]) == 4
    assert [f for f in run_drc(q) if f.severity in ("error", "warning")] == []
    _paths_end_on_terminal_2(q)
    pots = potentials.compute_potentials(q)
    motor_cb = [x for x in power.devices if x.reference in ("Q1", "Q3", "Q5", "Q7")]
    assert len({_pot(q, pots, cb, library.port_index("motor_cb_3p", "in1")) for cb in motor_cb}) == 1  # common L1
    for n in range(1, 5):  # every coil on the control folio drives its own poles on the power folio
        km = next(x for x in control.devices if x.reference == f"KM{n}")
        assert sorted(s.diagram_id for _, s in q._all_devices() if s.link_type == "slave" and links.master_of(q, s) is km) == ["1", "2"]
    assert "somme des départs" in out["data"]["notes"][0]


def test_grouped_layout_splits_by_four():
    p = new_project("t")
    generator.generate(p, "dol_starter", {"count": 5, "layout": "grouped"})
    assert [d.title for d in p.diagrams] == ["Puissance M1–M4", "Commande M1–M4", "Puissance M5", "Commande M5"]
    with pytest.raises(QetParseError, match="only available for dol_starter"):
        generator.generate(p, "reversing_starter", {"layout": "grouped"})
    with pytest.raises(QetParseError, match="layout"):
        generator.generate(p, "dol_starter", {"layout": "diagonal"})


# ------------------------------------------------------------ merge


def _pump_station():
    p = new_project("Pump station")
    for _ in range(4):
        generator.generate(p, "dol_starter", {"power_kw": 7.5})
        generator.generate(p, "psu_24vdc", {})
    return p  # folios: 1 P-M1, 2 C-M1, 3 PSU, 4 P-M2, 5 C-M2, 6 PSU, 7 P-M3 ...


def test_merge_power_folios_side_by_side_keeps_links_and_widens_grid():
    p = _pump_station()
    annotations.add_text(p, "4", 100, 600, "Pompe P2")
    out = merge_diagrams(p, ["1", "4", "7", "10"], title="Puissance M1–M4")
    assert out["removed"] == ["4", "7", "10"] and out["cols"]["after"] > out["cols"]["before"] == 17
    assert out["renumbered"] == {"5": "4", "6": "5", "8": "6", "9": "7", "11": "8", "12": "9"}
    q = _reload(p)
    assert [d.title for d in q.diagrams][:3] == ["Puissance M1–M4", "Commande M1", "Alimentation 24 VDC"]
    power = q.diagrams[0]
    assert len(_supplies(power)) == 4 and len([x for x in power.devices if x.reference.startswith("M")]) == 4
    assert [t["text"] for t in annotations.list_texts(q, "1")] == ["Pompe P2"]
    km2 = next(x for _, x in q._all_devices() if x.reference == "KM2")
    assert km2.diagram_id == "4"  # Commande M2, renumbered 5 -> 4
    assert sorted(s.diagram_id for _, s in q._all_devices() if s.link_type == "slave" and links.master_of(q, s) is km2) == ["1", "4"]
    assert [f for f in run_drc(q) if f.severity in ("error", "warning")] == []
    _paths_end_on_terminal_2(q)


def test_merge_with_share_supply_builds_one_common_bus():
    p = _pump_station()
    out = merge_diagrams(p, ["1", "4", "7", "10"], share_supply=True)
    assert len(out["shared_supply"]["removed_supplies"]) == 3 and out["shared_supply"]["rewired_conductors"] == 12
    q = _reload(p)
    power = q.diagrams[0]
    (src,) = _supplies(power)
    pots = potentials.compute_potentials(q)
    cbs = [x for x in power.devices if x.qet_type == library.get("motor_cb_3p").type_uri]
    for port in ("in1", "in2", "in3"):
        assert len({_pot(q, pots, cb, library.port_index("motor_cb_3p", port)) for cb in cbs}) == 1
    motors = [x for x in power.devices if x.qet_type == library.get("motor_3ph").type_uri]
    pe = {_pot(q, pots, m, library.port_index("motor_3ph", "PE")) for m in motors}
    assert pe == {_pot(q, pots, src, library.port_index("source_3ph_pe", "PE"))}
    assert [f for f in run_drc(q) if f.severity in ("error", "warning")] == []
    _paths_end_on_terminal_2(q)


def test_merge_validation():
    p = _pump_station()
    with pytest.raises(QetParseError, match="at least two"):
        merge_diagrams(p, ["1"])
    with pytest.raises(QetParseError, match="twice"):
        merge_diagrams(p, ["1", "1"])
    with pytest.raises(QetParseError, match="no such diagram"):
        merge_diagrams(p, ["1", "99"])


def test_merge_is_one_major_revision_and_rolls_back():
    store = Store(":memory:")
    pid = store.create_project("PS", _pump_station())
    pl = CommandPipeline(store)
    head = store.get_head_revision_id(pid)
    r = pl.execute(pid, "merge_diagrams", {"diagram_ids": ["1", "4", "7", "10"], "share_supply": True})
    assert r["ok"] and r["status"] == "pending_approval" and store.get_head_revision_id(pid) == head
    assert pl.commit_change(pid, r["command_id"])["ok"]
    assert len(store.load_project(pid).diagrams) == 9
    assert pl.rollback_change(pid, head)["ok"] and len(store.load_project(pid).diagrams) == 12


def test_offline_planner_groups_and_merges():
    a = Assistant(Store(":memory:"), backend=OfflinePlanner())
    s = a.open_session()
    t = a.send(s["id"], 'Crée un projet "P" avec quatre départs moteurs directs 7,5 kW sur un seul folio')
    assert t["steps"][1]["input"]["params"]["layout"] == "grouped"
    a.decide(s["id"], t["proposals"][0]["command_id"], True)
    s2 = a.open_session()
    t = a.send(s2["id"], 'Crée un projet "Q" avec deux départs moteurs directs 4 kW')
    a.decide(s2["id"], t["proposals"][0]["command_id"], True)
    t = a.send(s2["id"], "fusionne les folios de puissance")
    step = t["steps"][-1]
    assert step["tool"] == "merge_diagrams" and step["input"]["diagram_ids"] == ["1", "3"]
    assert step["input"]["share_supply"] is True and t["proposals"][0]["previews"][0]["diagram_id"] == "1"
    a.decide(s2["id"], t["proposals"][0]["command_id"], True)
    assert [d.title for d in a.store.load_project(t["project_id"]).diagrams] == ["Puissance M1–M2", "Commande M1", "Commande M2"]
