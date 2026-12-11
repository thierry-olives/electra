"""Domain-level tests for the QElectroTech feature modules, on a
hand-built fixture exercising every QET mechanism at once: embedded
collection definitions (master/slave/report/terminal kinds), uuid-form
conductor ends (QET >= 0.9), cross-reference, folio report pair, title
block + project variables, stored numbering rules, independent text."""

import os

import pytest

from qet_parser import autonum, collection, elements, folio, links, potentials, search, tables, terminal_strips
from qet_parser.exporter import to_string
from qet_parser.model import QetParseError
from qet_parser.parser import parse_file, parse_string
from qet_parser.render_svg import render_folio_svg

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "qet_features.qet")
K1 = "{k1-0000-0000-0000-000000000002}"
C1 = "{c1-0000-0000-0000-000000000005}"
R1 = "{r1-0000-0000-0000-000000000003}"
R2 = "{r2-0000-0000-0000-000000000004}"
S1 = "{s1-0000-0000-0000-000000000001}"
H1 = "{h1-0000-0000-0000-000000000006}"


@pytest.fixture
def p():
    return parse_file(FIXTURE)


def _dev(p, i):
    return p._find_device_by_id(i)


# ---- parser fidelity -----------------------------------------------------

def test_definitions_give_link_types_and_kinds(p):
    kinds = {d.reference or d.id: d.link_type for _, d in p._all_devices()}
    assert kinds["K1"] == "master" and kinds["S1"] == "simple" and kinds["X1:1"] == "terminal"
    assert _dev(p, C1).link_type == "slave" and _dev(p, C1).kind_informations["state"] == "NO"
    assert _dev(p, R1).link_type == "next_report" and _dev(p, R2).link_type == "previous_report"


def test_uuid_form_conductor_is_resolved_and_written_back(p):
    cond = next(c for _, c in p._all_conductors() if c.uuid_endpoints == (True, True))
    assert (cond.device1_id, cond.device2_id) == (K1, R1)
    xml = to_string(p)
    assert 'element1="{k1-0000-0000-0000-000000000002}"' in xml
    assert 'terminal1="{bb000000-0000-0000-0000-00000000a002}"' in xml
    again = parse_string(xml)
    assert [(c.device1_id, c.device2_id) for _, c in again._all_conductors()] == \
           [(c.device1_id, c.device2_id) for _, c in p._all_conductors()]


def test_unknown_top_level_nodes_survive_round_trip(p):
    xml = to_string(p)
    assert "<titleblocktemplates>" in xml and "kept verbatim" in xml
    root_tags = [line.strip()[1:].split(" ")[0].split(">")[0] for line in xml.splitlines() if line.startswith("    <") and not line.startswith("    </") and not line.startswith("     ")]
    assert root_tags.index("titleblocktemplates") < root_tags.index("diagram")


def test_create_device_uses_definition_terminals(p):
    dev = p.create_device("1", "embed://import/demo/bobine.elmt", x=300, y=300, label="K2")
    assert dev.link_type == "master"
    assert [t.name for t in dev.terminals] == ["A1", "A2"]
    assert all(t.uuid for t in dev.terminals)


def test_status_and_part_survive_snapshot(p):
    elements.select_component(p, H1, {"manufacturer": "Schneider", "manufacturer_reference": "XB4BVB3"}, validate=True)
    again = parse_string(to_string(p))
    h = again._find_device_by_id(H1)
    assert h.status == "validated" and h.part_id == "Schneider:XB4BVB3"


# ---- folios / title block / grid -------------------------------------------

def test_grid_position_matches_qet_convert_position(p):
    d = p.diagrams[0]
    assert folio.grid_position(d, 100, 145)["text"] == "B2"
    assert folio.grid_position(d, 26, 26)["text"] == "A1"
    assert folio.grid_position(d, 2, 2) is None  # in the margin: QET prints "-"
    assert folio.row_letter(27) == "AA"
    x, y, w, h = folio.cell_rect(d, "B2")
    assert folio.grid_position(d, x + 1, y + 1)["text"] == "B2"


def test_titleblock_variables_and_project_properties(p):
    v = folio.titleblock_variables(p, p.diagrams[1])
    assert v["folio"] == "2" and v["folio-total"] == "2" and v["previous-folio-num"] == "1"
    assert v["client"] == "ETAP" and v["projecttitle"] == "qet_features"
    assert folio.resolve_titleblock_text("Client %{client} - %{folio-id}/%{folio-total}", v) == "Client ETAP - 2/2"
    folio.set_project_properties(p, {"client": "ETAP SAS", "site": "Paris"})
    assert folio.project_properties(p)["site"] == "Paris"


def test_folio_create_move_duplicate_delete(p):
    d, _ = folio.create_diagram(p, "Puissance", position=0)
    assert [x.title for x in p.diagrams] == ["Puissance", "Commande", "Signalisation"]
    assert [x.id for x in p.diagrams] == ["1", "2", "3"]
    assert _dev(p, K1).diagram_id == "2"  # ids follow QET's order renumbering
    dup, _ = folio.duplicate_diagram(p, "2")
    assert dup.title == "Commande (copie)" and len(dup.devices) == 4 and len(dup.conductors) == 2
    assert all(dv.id not in {x.id for x in p.diagrams[1].devices} for dv in dup.devices)
    folio.move_diagram(p, dup.id, 0)
    assert p.diagrams[0].title == "Commande (copie)"
    folio.delete_diagram(p, "1")
    assert len(p.diagrams) == 3
    folio.update_folio(p, "1", {"author": "TO", "cols": 20})
    assert p.diagrams[0].attrs["cols"] == "20"
    with pytest.raises(QetParseError):
        folio.update_folio(p, "1", {"nope": 1})


def test_folio_custom_fields(p):
    d = p.diagrams[0]
    assert folio.folio_custom_fields(d) == {"checked_by": "QA"}
    folio.set_folio_custom_fields(d, {"checked_by": None, "approved_by": "TO"})
    assert folio.folio_custom_fields(d) == {"approved_by": "TO"}


# ---- potentials / conductor properties ---------------------------------------

def test_potential_crosses_folios_through_linked_reports(p):
    pots = potentials.compute_potentials(p)
    through = next(x for x in pots if len(x["diagram_ids"]) == 2)
    assert {c.id for c in through["conductors"]} == {"3-4", "0-1"}


def test_set_conductor_properties_propagates_to_potential(p):
    changes = potentials.set_conductor_properties(p, "3-4", {"num": "10", "conductor_section": "1.5", "color": "#ff0000"})
    touched = {(c.id, k) for c, k, _, _ in changes}
    assert ("0-1", "num") in touched and ("0-1", "conductor_section") in touched
    assert ("0-1", "color") not in touched  # drawing colour stays on one wire
    only = potentials.set_conductor_properties(p, "3-4", {"num": "11"}, propagate=False)
    assert [c.id for c, *_ in only] == ["3-4"]


# ---- cross references / folio reports ----------------------------------------

def test_xref_master_lists_slave_with_position(p):
    x = links.get_xrefs(p)[0]
    assert x["label"] == "K1" and x["position"] == "1-B2" and x["slave_reference_text"] == "(1-B2)"
    assert x["slaves"][0]["position"] == "2-B3" and x["counts"]["NO"] == 1
    assert links.effective_label(p, _dev(p, C1)) == "K1"


def test_link_rules(p):
    with pytest.raises(QetParseError, match="STRUCTURAL_CONFLICT"):
        links.link_master_slaves(p, S1, [C1])  # S1 is not a master
    k2 = p.create_device("1", "embed://import/demo/bobine.elmt", x=300, y=300, label="K2")
    with pytest.raises(QetParseError, match="already linked"):
        links.link_master_slaves(p, k2.id, [C1])
    links.link_master_slaves(p, k2.id, [C1], replace=True)
    assert links.master_of(p, _dev(p, C1)).id == k2.id
    assert C1 not in _dev(p, K1).linked_device_uuids


def test_folio_reports(p):
    reps = {r["id"]: r for r in links.get_folio_reports(p)}
    assert reps[R1]["report_text"] == "2-A2" and reps[R2]["report_text"] == "1-B7"
    links.unlink(p, R1)
    with pytest.raises(QetParseError, match="different folios"):
        r3 = p.create_device("1", "embed://import/demo/renvoi_precedent.elmt", x=500, y=500)
        links.link_folio_reports(p, R1, r3.id)
    links.link_folio_reports(p, R1, R2)
    with pytest.raises(QetParseError, match="next_report to a previous_report"):
        links.link_folio_reports(p, S1, R2)


# ---- autonumbering -----------------------------------------------------------

def test_autonumber_devices_with_stored_rule(p):
    changes = autonum.autonumber_devices(p, rule="Equipment", link_types=["simple", "master"])
    assert [(o, n) for _, o, n in changes] == [("S1", "S10"), ("K1", "K11"), ("H1", "H12")]
    assert _dev(p, K1).informations["formula"] == "%prefix%sequ_1"


def test_autonumber_formula_variables(p):
    changes = autonum.autonumber_devices(p, formula="%M%LM-%prefix%f%l%c-%sequf_1", link_types=["simple"])
    assert [n for _, _, n in changes] == ["=A1+CAB1-S1A2-1", "=A1+CAB1-H2D3-1"]


def test_autonumber_conductors_one_number_per_potential(p):
    changes = autonum.autonumber_conductors(p, rule="Wire")
    nums = {c.id: c.num for _, c in p._all_conductors()}
    assert nums["3-4"] == nums["0-1"]  # same potential across the report
    assert len({nums["1-2"], nums["3-4"], nums["2-3"], nums["4-5"]}) == 4
    assert nums["1-2"] == "101"  # %f=1 then %seqt_1 starting at 1 -> "01"


def test_autonumber_respects_frozen_labels(p):
    _dev(p, S1).freeze_label = True
    changes = autonum.autonumber_devices(p, formula="Z%sequ_1", link_types=["simple"])
    assert S1 not in [d.id for d, _, _ in changes]


def test_autonumber_folios_and_rules(p):
    autonum.autonumber_folios(p, "F%seqt_1", start=5)
    assert [d.attrs["folio"] for d in p.diagrams] == ["F05", "F06"]
    autonum.upsert_rule(p, "element", "Relais", "KA%sequ_1", [{"type": "unit", "value": 1, "increase": 1}], make_current=True)
    rules = autonum.list_rules(p)["element"]
    assert any(r["title"] == "Relais" and r["current"] for r in rules)
    with pytest.raises(QetParseError):
        autonum.upsert_rule(p, "element", "Bad", "x", [{"type": "nope"}])


# ---- tables ------------------------------------------------------------------

def test_bom_groups_parts_and_counts_auxiliaries(p):
    bom = {(r["manufacturer"], r["manufacturer_reference"]): r for r in tables.bill_of_materials(p)}
    assert bom[("Schneider", "XB4BVB3")]["quantity"] == 2
    assert bom[("Schneider", "LADN11")]["labels"] == ["K1"]  # auxiliary1 of K1
    elements.set_element_informations(p, H1, {"exclude_from_bom": "true"})
    assert ("Schneider", "XB4BVB3") not in {(r["manufacturer"], r["manufacturer_reference"]) for r in tables.bill_of_materials(p)}


def test_nomenclature_excludes_slaves_and_reports(p):
    labels = [r["label"] for r in tables.nomenclature(p)]
    assert "K1" in labels and len(labels) == 5  # S1 K1 X1:1 H1 X1:2
    assert len(tables.nomenclature(p, include_non_bom=True)) == 8


def test_wiring_list_from_to(p):
    rows = {r["conductor_id"]: r for r in tables.wiring_list(p)}
    r = rows["2-3"]
    assert (r["from_label"], r["from_terminal"], r["to_label"], r["to_terminal"]) == ("K1", "14", "H1", "X1")
    assert r["cable"] == "W1" and r["conductor_section"] == "1.5"


def test_summary_references_and_function_location(p):
    assert [r["folio"] for r in tables.summary(p)] == ["1", "2"]
    tree = tables.function_location_tree(p)
    assert tree["plants"][0]["plant"] == "=A1"
    assert tree["plants"][0]["locations"][0]["location"] == "+CAB1"
    csv = tables.to_csv(tables.summary(p))
    assert csv.splitlines()[0].startswith("folio;title;author")


# ---- terminal strips ---------------------------------------------------------

def test_terminal_strip_view_and_renumber(p):
    strip = terminal_strips.terminal_strips(p)[0]
    assert strip["strip"] == "X1" and [t["number"] for t in strip["terminals"]] == ["1", "2"]
    t2 = strip["terminals"][1]
    assert t2["sides"][0]["connections"][0]["to_label"] == "H1"
    assert strip["unconnected_count"] == 1
    changes = terminal_strips.renumber_terminal_strip(p, "X1", start=5, new_name="X2")
    assert sorted(n for _, _, n in changes) == ["X2:5", "X2:6"]


# ---- search & replace --------------------------------------------------------

def test_search_all_scopes(p):
    assert {h["entity"] for h in search.search(p, "schneider")} == {"Device"}
    assert search.search(p, "Armoire")[0]["entity"] == "Text"
    assert search.search(p, "24V", scopes=["conductor"])[0]["field"] == "tension_protocol"
    assert search.search(p, "Commande", scopes=["folio"])[0]["field"] == "title"
    assert search.search(p, r"^K\d$", regex=True, fields=["label"])[0]["value"] == "K1"
    with pytest.raises(QetParseError):
        search.search(p, "x", scopes=["nowhere"])


def test_replace_is_one_batch(p):
    changes = search.replace(p, "Schneider", "Schneider Electric", scopes=["element"], whole_word=True)
    assert len(changes) == 4  # S1, K1 (+ its auxiliary1 manufacturer), H1
    assert _dev(p, K1).informations["manufacturer"] == "Schneider Electric"


# ---- collection / rendering ---------------------------------------------------

def test_clean_project_removes_unused_symbols(p):
    removed = collection.remove_unused_definitions(p)
    assert removed == ["embed://import/demo/inutilise.elmt"]
    assert "embed://import/demo/inutilise.elmt" not in p.definitions


def test_svg_render_draws_folio(p):
    svg = render_folio_svg(p, "1")
    assert svg.startswith("<svg") and svg.count('class="element"') == 4 and svg.count('class="conductor"') == 2
    assert ">K1<" in svg and ">Commande<" in svg
    # the segmented conductor ends exactly on terminal 2 (K1.A2 -> R1)
    assert 'points="100.0,165.0 100.0,185.0 400.0,185.0 400.0,125.0"' in svg


# ---- optional: the real upstream QET example corpus ---------------------------

QET_EXAMPLES = os.environ.get("QET_EXAMPLES_DIR")


def test_new_folio_defaults_apply_to_new_folios_and_round_trip():
    from qet_parser.native import new_project

    np_ = new_project("Station 3", author="TO", properties={"client": "ETAP"})
    before = folio.set_new_folio_defaults(np_, border={"cols": 12, "rows": 6},
                                          inset={"plant": "A1", "locmach": "CAB1", "indexrev": "B", "folio": "F%id"})
    assert before["border"]["cols"] == "17"
    d, _ = folio.create_diagram(np_, "Puissance")
    folio.create_diagram(np_, "Commande")
    assert folio.border_of(d)["cols"] == 12 and folio.border_of(d)["rows"] == 6
    assert d.attrs["plant"] == "A1" and d.attrs["indexrev"] == "B" and d.attrs["author"] == "TO"
    assert folio.folio_label(np_, np_.diagrams[1]) == "F2"
    back = parse_string(to_string(np_))
    assert folio.get_new_folio_defaults(back)["inset"]["locmach"] == "CAB1"
    assert folio.border_of(back.diagrams[0])["cols"] == 12
    with pytest.raises(QetParseError):
        folio.set_new_folio_defaults(np_, border={"cols": 0})
    with pytest.raises(QetParseError):
        folio.set_new_folio_defaults(np_, inset={"bogus": "x"})


def test_element_texts_move_add_and_round_trip(p):
    from qet_parser import element_texts as ETX

    texts = ETX.list_device_texts(p, _dev(p, K1))
    assert [t["id"] for t in texts] == [ETX.DEFAULT_ID] and texts[0]["value"] == "K1"
    res = ETX.move_device_text(p, K1, "label", dx=-30, dy=10)
    assert res["materialized"] and res["after"]["scene_x"] == texts[0]["scene_x"] - 30
    assert res["after"]["scene_y"] == texts[0]["scene_y"] + 10
    fn = ETX.add_device_text(p, K1, info_name="function")
    free = ETX.add_device_text(p, K1, text="Moteur %{label}")
    assert free["source"] == "composite" and free["value"] == "Moteur K1" and fn["scene_y"] < free["scene_y"]
    ETX.update_device_text(p, K1, free["id"], size=12)
    back = parse_string(to_string(p))
    got = ETX.list_device_texts(back, back._find_device_by_id(K1))
    assert [(t["info_name"] or t["text"]) for t in got] == ["label", "function", "Moteur %{label}"]
    assert got[0]["scene_x"] == res["after"]["scene_x"] and got[2]["size"] == 12
    # a rotated element: scene offsets are turned back into element coordinates
    dev = back._find_device_by_id(K1)
    dev.orientation = 1
    before = ETX.list_device_texts(back, dev)[0]
    after = ETX.move_device_text(back, K1, before["id"], dx=5, dy=0)["after"]
    assert (after["scene_x"], after["scene_y"]) == (before["scene_x"] + 5, before["scene_y"])
    # copies keep the layout with fresh uuids; delete / reset
    dup = elements.duplicate_device(back, K1)
    dtexts = ETX.list_device_texts(back, dup)
    assert len(dtexts) == 3 and {t["id"] for t in dtexts}.isdisjoint({t["id"] for t in got})
    ETX.delete_device_text(back, K1, got[1]["id"])
    assert len(ETX.list_device_texts(back, dev)) == 2
    ETX.reset_device_texts(back, K1)
    assert ETX.list_device_texts(back, dev)[0]["default"]
    with pytest.raises(QetParseError):
        ETX.add_device_text(back, K1, info_name="nope")
    with pytest.raises(QetParseError):
        ETX.move_device_text(back, K1, "comment", dx=1)


def test_element_texts_of_real_qet_files():
    from qet_parser import element_texts as ETX

    q = parse_file(os.path.join(os.environ.get("QET_EXAMPLES_DIR", ""), "741.qet")) \
        if os.environ.get("QET_EXAMPLES_DIR") else None
    if q is None:
        pytest.skip("QET examples not available")
    dev = next(d for _, d in q._all_devices() if ETX._nodes(d))
    t0 = ETX.list_device_texts(q, dev)[0]
    assert not t0["default"] and t0["id"].startswith("{")
    ETX.move_device_text(q, dev.id, t0["id"], dx=10, dy=-4)
    again = ETX.list_device_texts(parse_string(to_string(q)), next(d for _, d in parse_string(to_string(q))._all_devices() if d.id == dev.id))[0]
    assert (again["scene_x"], again["scene_y"]) == (t0["scene_x"] + 10, t0["scene_y"] - 4)


def test_moving_a_whole_selection_translates_the_wiring(p):
    from qet_parser import layout

    d = next(d for d in p.diagrams if any(any(ch.tag == "segment" for ch in c.passthrough_children) for c in d.conductors))
    before = {c["id"]: c["points"] for c in layout.get_folio_layout(p, d.id)["conductors"]}
    elements.move_devices(p, [{"device_id": x.id, "x": x.x + 60, "y": x.y + 30} for x in d.devices])
    after = {c["id"]: c["points"] for c in layout.get_folio_layout(p, d.id)["conductors"]}
    for cid, pts in before.items():
        if pts:
            assert after[cid] == [[x + 60, y + 30] for x, y in pts], cid
    assert any(any(ch.tag == "segment" for ch in c.passthrough_children) for c in d.conductors)  # paths kept
    # moving only ONE end still re-routes that wire
    c = next(c for c in d.conductors if any(ch.tag == "segment" for ch in c.passthrough_children))
    dev = _dev(p, c.device1_id)
    elements.move_devices(p, [{"device_id": dev.id, "x": dev.x + 20, "y": dev.y}])
    assert not any(ch.tag == "segment" for ch in c.passthrough_children)


def test_singleline_marks_follow_qet_and_round_trip(p):
    from qet_parser import singleline

    c = next(c for _, c in p._all_conductors() if c.id == "3-4")
    singleline.set_singleline(c, "3P+N+PE")
    m = singleline.marks([[0, 0], [100, 0]], singleline.get_singleline(c))
    # QET SingleLineProperties::draw: 24x24 box centred on the middle of the
    # middle segment, 5 strokes, PE bar on the 1st, neutral dot on the 2nd
    lines = [x for x in m if x["t"] == "line"]
    dots = [x for x in m if x["t"] == "dot"]
    assert len(lines) == 6 and len(dots) == 1
    assert lines[0] == {"t": "line", "x1": 44.0, "y1": 6.0, "x2": 40.0, "y2": -6.0}  # rx=38, il=4, sw=2
    assert lines[1] == {"t": "line", "x1": 38.0, "y1": -6.0, "x2": 42.0, "y2": -6.0}  # PE bar
    assert dots[0]["cx"] == 44.0 and dots[0]["r"] == 1.5
    back = parse_string(to_string(p))
    c2 = next(c for _, c in back._all_conductors() if c.id == "3-4")
    assert singleline.get_singleline(c2)["preset"] == "3P+N+PE"
    assert singleline.marks([[0, 0], [0, 100]], {"phases": 0, "neutral": False, "ground": False, "pen": False}) == []


def test_upstream_example_corpus_round_trips():
    if not QET_EXAMPLES or not os.path.isdir(QET_EXAMPLES):
        pytest.skip("set QET_EXAMPLES_DIR to qelectrotech-source-mirror/examples")
    import glob

    for f in sorted(glob.glob(os.path.join(QET_EXAMPLES, "*.qet"))):
        proj = parse_file(f)
        unresolved = [c.id for _, c in proj._all_conductors() if c.device1_id is None or c.device2_id is None]
        assert not unresolved, f
        again = parse_string(to_string(proj))
        assert [(c.device1_id, c.device2_id) for _, c in again._all_conductors()] == \
               [(c.device1_id, c.device2_id) for _, c in proj._all_conductors()], f
        for d in proj.diagrams:
            render_folio_svg(proj, d.id)
        tables.wiring_list(proj); tables.bill_of_materials(proj); links.get_xrefs(proj)
        terminal_strips.terminal_strips(proj); potentials.compute_potentials(proj)


def test_symbol_editor_save_create_copy_delete(p):
    from qet_parser import element_editor as EE

    uri = "embed://import/demo/bobine.elmt"
    k1 = _dev(p, K1)
    ids_before = [t.id for t in k1.terminals]
    s = EE.get_symbol(p, uri)
    assert s["uses"] == 1 and [x["tag"] for x in s["parts"]].count("terminal") == 2
    s["parts"].append({"tag": "terminal", "attrs": {"x": "30", "y": "0", "orientation": "e", "name": "X"}})
    s["parts"].append({"tag": "ellipse", "attrs": {"x": "20", "y": "-5", "width": "10", "height": "10"}})
    r = EE.save_symbol(p, uri, s)
    assert r["instances"] == {"devices": 1, "terminals_added": 1, "terminals_removed": 0, "wires_removed": 0}
    assert [t.id for t in k1.terminals][:2] == ids_before and len(k1.terminals) == 3  # wires kept
    after = EE.get_symbol(p, uri)
    assert after["width"] >= 40 and after["hotspot_x"] >= 10
    # removing a WIRED terminal is refused unless drop_connections
    wired = next(t for t in k1.terminals if any(t.id in (c.terminal1_id, c.terminal2_id) for _, c in p._all_conductors()))
    s2 = EE.get_symbol(p, uri)
    s2["parts"] = [x for x in s2["parts"] if not (x["tag"] == "terminal" and x["attrs"].get("uuid") == wired.uuid)]
    with pytest.raises(QetParseError):
        EE.save_symbol(p, uri, s2)
    assert len(k1.terminals) == 3 and EE.get_symbol(p, uri)["parts"] == after["parts"]  # rolled back
    new = EE.create_symbol(p, "Capteur spécial")
    assert new == "embed://import/user/capteur_special.elmt"
    dev = p.create_device(p.diagrams[0].id, new, x=300, y=300, label="B1")
    assert len(dev.terminals) == 2 and dev.link_type == "simple"
    cp = EE.create_symbol(p, "Bobine bis", copy_of=uri)
    assert EE.get_symbol(p, cp)["names"]["fr"] == "Bobine bis"
    back = parse_string(to_string(p))
    assert EE.get_symbol(back, new)["names"]["fr"] == "Capteur spécial"
    with pytest.raises(QetParseError):
        EE.delete_symbol(back, new)  # used by B1
    EE.delete_symbol(back, cp)
    assert cp not in back.definitions
    other = EE.create_symbol(back, "Trois bornes", {"parts": [
        {"tag": "rect", "attrs": {"x": "-10", "y": "-10", "width": "20", "height": "20"}},
        {"tag": "terminal", "attrs": {"x": "0", "y": "-10", "orientation": "n"}},
        {"tag": "terminal", "attrs": {"x": "0", "y": "10", "orientation": "s"}},
        {"tag": "terminal", "attrs": {"x": "10", "y": "0", "orientation": "e"}}]})
    EE.change_device_symbol(back, dev.id, other)
    d2 = back._find_device_by_id(dev.id)
    assert d2.qet_type == other and len(d2.terminals) == 3
