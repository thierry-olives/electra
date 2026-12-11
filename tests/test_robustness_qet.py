"""Regression tests for parser / exporter / editing robustness fixes:
round-trip data loss, folio merge terminal ids, literal replace, BOM
counts, autonumber collisions, folio duplication and legacy diagram ids.

Synthetic tests always run; corpus tests need QET_EXAMPLES_DIR
(qelectrotech-source-mirror/examples) and skip cleanly otherwise."""

import collections
import glob
import os
import xml.etree.ElementTree as ET

import pytest

from qet_parser import autonum, exporter, folio, merge, parser, potentials, search

EXAMPLES = os.environ.get("QET_EXAMPLES_DIR", "")


def _example(name):
    path = os.path.join(EXAMPLES, name) if EXAMPLES else ""
    if not path or not os.path.exists(path):
        pytest.skip("set QET_EXAMPLES_DIR to qelectrotech-source-mirror/examples")
    return path


def _rt(p):
    return parser.parse_string(exporter.to_string(p))


SYNTH = """<project title="T &amp; &lt;x&gt; é 中" version="0.90" uuid="{proj-uuid}">
<diagram title="F1" order="1">
<elements>
<element type="embed://import/a.elmt" uuid="{e1}" x="100" y="100" orientation="0">
 <terminals><terminal id="0" x="0" y="-10" orientation="0"/><terminal id="1" x="0" y="10" orientation="2"/></terminals>
 <elementInformations><elementInformation name="label" show="1">K1</elementInformation><elementInformation name="comment" show="0">line1&#13;
line2</elementInformation></elementInformations>
</element>
<element type="embed://import/a.elmt" uuid="{e2}" x="200" y="100" orientation="0">
 <terminals><terminal id="2" x="0" y="-10" orientation="0"/><terminal id="3" x="0" y="10" orientation="2"/></terminals>
 <elementInformations/>
</element>
</elements>
<conductors><conductor terminal1="1" terminal2="3" num="1"/></conductors>
</diagram>
<diagram title="F2" order="2">
<elements>
<element type="embed://import/a.elmt" uuid="{e3}" x="100" y="100" orientation="0">
 <terminals><terminal id="0" x="0" y="-10" orientation="0"/><terminal id="1" x="0" y="10" orientation="2"/></terminals>
 <elementInformations><elementInformation name="label" show="1">K2</elementInformation></elementInformations>
</element>
<element type="embed://import/a.elmt" uuid="{e4}" x="200" y="100" orientation="0">
 <terminals><terminal id="2" x="0" y="-10" orientation="0"/><terminal id="3" x="0" y="10" orientation="2"/></terminals>
</element>
</elements>
<conductors><conductor terminal1="0" terminal2="2" num="2"/></conductors>
</diagram>
</project>"""


# ------------------------------------------------------------ round trip

def test_project_attributes_survive_round_trip():
    q = _rt(parser.parse_string(SYNTH))
    assert q.attrs.get("uuid") == "{proj-uuid}"
    assert q.title == "T & <x> é 中"
    root = ET.fromstring(exporter.to_string(q))
    assert root.get("uuid") == "{proj-uuid}"


def test_information_show_flag_and_empty_node_survive():
    s = exporter.to_string(_rt(parser.parse_string(SYNTH)))
    root = ET.fromstring(s)
    infos = {(i.get("name"), i.text): i.get("show") for i in root.iter("elementInformation")}
    assert infos[("label", "K1")] == "1"
    assert infos[("comment", "line1\r\nline2")] == "0"
    e2 = next(e for e in root.iter("element") if e.get("uuid") == "{e2}")
    assert e2.find("elementInformations") is not None


def test_carriage_return_in_text_survives():
    p = parser.parse_string(SYNTH)
    dev = next(d for _, d in p._all_devices() if d.id == "{e1}")
    assert dev.informations["comment"] == "line1\r\nline2"
    s = exporter.to_string(p)
    assert "&#13;" in s
    assert next(d for _, d in _rt(p)._all_devices() if d.id == "{e1}").informations["comment"] == "line1\r\nline2"


def test_new_information_defaults_to_shown():
    p = parser.parse_string(SYNTH)
    dev = next(d for _, d in p._all_devices() if d.id == "{e2}")
    p.rename_reference(dev.id, "K9")
    root = ET.fromstring(exporter.to_string(p))
    e2 = next(e for e in root.iter("element") if e.get("uuid") == "{e2}")
    assert e2.find("elementInformations/elementInformation").get("show") == "1"


def _canon(e, path=""):
    out = collections.Counter()
    p = path + "/" + e.tag
    for k, v in e.attrib.items():
        out[(p, "@" + k, v)] += 1
    t = (e.text or "").strip()
    if t:
        out[(p, "#text", t)] += 1
    out[(p, "#node", "")] += 1
    for c in e:
        out.update(_canon(c, p))
    return out


def test_corpus_round_trip_loses_nothing():
    _example("industrial.qet")
    files = sorted(glob.glob(os.path.join(EXAMPLES, "*.qet")))
    assert files
    for f in files:
        raw = open(f, "rb").read()
        before = _canon(ET.fromstring(raw))
        after = _canon(ET.fromstring(exporter.to_string(parser.parse_bytes(raw))))
        lost = before - after
        assert not lost, (os.path.basename(f), list(lost)[:5])


# ------------------------------------------------------------ diagram ids

LEGACY = """<project title="t" version="0.3">
<diagram title="a"><elements><element type="x.elmt" x="1" y="2" orientation="0">
<terminals><terminal id="1" x="0" y="0" orientation="0"/></terminals></element></elements><conductors/></diagram>
<diagram title="b"><elements/><conductors/></diagram>
<diagram title="c" order="2"><elements/><conductors/></diagram>
</project>"""


def test_missing_order_gives_deterministic_unique_ids():
    a, b = parser.parse_string(LEGACY), parser.parse_string(LEGACY)
    assert [d.id for d in a.diagrams] == [d.id for d in b.diagrams]
    assert a.diagrams[0].devices[0].id == b.diagrams[0].devices[0].id
    ids = [d.id for d in a.diagrams]
    assert len(set(ids)) == len(ids)
    for d in a.diagrams:
        assert a._diagram_of(d.id) is d
        assert all(dev.diagram_id == d.id for dev in d.devices)
    # ids stay stable across a save / reload
    assert [d.id for d in _rt(a).diagrams] == ids


# ------------------------------------------------------------ merge

def _assert_wiring_kept(p, q, target_id):
    t, t2 = p._diagram_of(target_id), q._diagram_of(target_id)
    ids = [tt.id for dev in t.devices for tt in dev.terminals]
    assert len(ids) == len(set(ids)), "duplicate terminal ids on the merged folio"
    assert [(c.device1_id, c.device2_id) for c in t.conductors] == \
           [(c.device1_id, c.device2_id) for c in t2.conductors]


def test_merge_remaps_reused_terminal_ids():
    p = parser.parse_string(SYNTH)
    ends_before = sorted((c.device1_id, c.device2_id) for _, c in p._all_conductors())
    r = merge.merge_diagrams(p, ["1", "2"])
    q = _rt(p)
    _assert_wiring_kept(p, q, r["target_id"])
    assert sorted((c.device1_id, c.device2_id) for _, c in q._all_conductors()) == ends_before
    assert ("{e3}", "{e4}") in ends_before


def test_merge_real_folios_keeps_wiring():
    p = parser.parse_file(_example("industrial.qet"))
    cand = [d.id for d in p.diagrams if d.conductors][:2]
    before = {id(c): (c.device1_id, c.device2_id) for d in p.diagrams if d.id in cand for c in d.conductors}
    r = merge.merge_diagrams(p, cand)
    t = p._diagram_of(r["target_id"])
    assert all(before[id(c)] == (c.device1_id, c.device2_id) for c in t.conductors)
    _assert_wiring_kept(p, _rt(p), r["target_id"])


# ------------------------------------------------------------ search / replace

def test_literal_replace_is_literal():
    p = parser.parse_string(SYNTH)
    ch = search.replace(p, "K1", r"C:\data\K1", scopes=["element"], fields=["label"])
    assert [c["after"] for c in ch] == [r"C:\data\K1"]
    ch = search.replace(p, "K2", r"X\g<0>", scopes=["element"], fields=["label"])
    assert [c["after"] for c in ch] == [r"X\g<0>"]
    # regex mode keeps template syntax
    p2 = parser.parse_string(SYNTH)
    ch = search.replace(p2, r"K(\d)", r"Q\1", scopes=["element"], fields=["label"], regex=True)
    assert sorted(c["after"] for c in ch) == ["Q1", "Q2"]


# ------------------------------------------------------------ BOM

def test_get_bom_skips_reports_slaves_and_excluded():
    p = parser.parse_string(SYNTH)
    devs = [d for _, d in p._all_devices()]
    devs[0].link_type = "next_report"
    devs[1].link_type = "slave"
    devs[2].informations = {**devs[2].informations, "exclude_from_bom": "true"}
    bom = p.get_bom()
    assert sum(g["quantity"] for g in bom) == 1
    assert bom[0]["device_ids"] == [devs[3].id]


def test_get_bom_real_project_matches_part_bom_population():
    p = parser.parse_file(_example("industrial.qet"))
    from qet_parser.infos import NON_BOM_LINK_TYPES

    n = sum(1 for _, d in p._all_devices() if d.link_type not in NON_BOM_LINK_TYPES)
    total = sum(g["quantity"] for g in p.get_bom())
    assert 0 < total <= n


# ------------------------------------------------------------ autonumbering

def test_only_unnumbered_does_not_reuse_numbers():
    p = parser.parse_string(SYNTH)
    autonum.autonumber_conductors(p, formula="W%sequ_1")
    pots = potentials.compute_potentials(p)
    nums = sorted(c.num for _, c in p._all_conductors())
    assert nums == ["W1", "W2"]
    cleared = next(q for q in pots if q["conductors"][0].num == "W2")
    for c in cleared["conductors"]:
        c.num = ""
    kept = {c.num for _, c in p._all_conductors() if c.num}
    assert kept == {"W1"}
    ch = autonum.autonumber_conductors(p, formula="W%sequ_1", only_unnumbered=True)
    assert len(ch) == 1 and ch[0][3] not in kept


def test_only_unlabeled_does_not_reuse_labels():
    p = parser.parse_string(SYNTH)
    ch = autonum.autonumber_devices(p, formula="K%sequ_1", only_unlabeled=True)
    new = [n for _, _, n in ch]
    assert len(new) == 2
    assert not ({"K1", "K2"} & set(new))
    labels = [d.reference for _, d in p._all_devices()]
    assert len(labels) == len(set(labels))


def test_frozen_label_is_not_handed_out_again():
    p = parser.parse_string(SYNTH)
    devs = [d for _, d in p._all_devices()]
    devs[3].informations = {**devs[3].informations, "label": "K1"}
    devs[3].freeze_label = True
    autonum.autonumber_devices(p, formula="K%sequ_1")
    labels = [d.reference for d in devs]
    assert labels.count("K1") == 1 and devs[3].reference == "K1"


def test_full_renumber_unchanged_without_conflicts():
    p = parser.parse_string(SYNTH)
    autonum.autonumber_devices(p, formula="K%sequ_1")
    assert sorted(d.reference for _, d in p._all_devices()) == ["K1", "K2", "K3", "K4"]


def test_only_unnumbered_on_real_project():
    p = parser.parse_file(_example("industrial.qet"))
    autonum.autonumber_conductors(p, formula="W%sequ_1", include_frozen=True)
    pots = potentials.compute_potentials(p)
    for c in pots[-1]["conductors"]:
        c.num = ""
    used = {c.num for _, c in p._all_conductors() if c.num}
    ch = autonum.autonumber_conductors(p, formula="W%sequ_1", only_unnumbered=True, include_frozen=True)
    assert ch and ch[0][3] not in used


# ------------------------------------------------------------ folio duplication

def test_duplicate_folio_gets_fresh_uuid():
    xml = SYNTH.replace('<diagram title="F1" order="1">', '<diagram title="F1" order="1" uuid="{d-1}">')
    p = parser.parse_string(xml)
    new, _ = folio.duplicate_diagram(p, "1")
    uuids = [d.attrs.get("uuid") for d in p.diagrams if d.attrs.get("uuid")]
    assert len(uuids) == 2 and len(set(uuids)) == 2
    assert p.diagrams[0].attrs["uuid"] == "{d-1}"


# ------------------------------------------------------------ materialized terminals

DEFS = """<project title="t" version="0.90">
<diagram title="F1" order="1"><elements>
<element type="embed://import/supply.elmt" uuid="{s}" x="100" y="100" orientation="0"><terminals/></element>
<element type="embed://import/plain.elmt" uuid="{p}" x="200" y="100" orientation="0"><terminals/></element>
</elements><conductors/></diagram>
<collection><category name="import">
<element name="supply.elmt"><definition type="element" width="20" height="20" hotspot_x="10" hotspot_y="10" link_type="simple">
<description><terminal x="0" y="-10" orientation="n" uuid="{t-s}"/></description></definition></element>
<element name="plain.elmt"><definition type="element" width="20" height="20" hotspot_x="10" hotspot_y="10" link_type="simple">
<description><terminal x="0" y="-10" orientation="n" uuid="{t-p}"/></description></definition></element>
</category></collection>
</project>"""


def test_materialized_terminal_capacity_uses_its_own_definition(monkeypatch):
    from qet_parser import collection

    # make "supply" a distribution point so the two definitions differ
    monkeypatch.setattr(collection, "is_distribution_point", lambda uri: "supply" in (uri or ""))
    p = parser.parse_string(DEFS)
    devs = {d.id: d for _, d in p._all_devices()}
    assert len(devs["{s}"].terminals) == 1 and len(devs["{p}"].terminals) == 1
    assert devs["{s}"].terminals[0].max_connections == collection.DISTRIBUTION_TERMINAL_CAPACITY
    assert devs["{p}"].terminals[0].max_connections == collection.DEFINED_TERMINAL_CAPACITY
