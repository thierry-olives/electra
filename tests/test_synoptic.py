"""Synoptic folios (qet_parser.synoptic) and the distribution cascade."""

import os

from electra_backend.distribution.generator import generate_distribution
from electra_backend.importer import import_qet_file
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser import annotations, synoptic
from qet_parser.distribution import folio_kind
from qet_parser.exporter import to_string
from qet_parser.links import get_folio_reports
from qet_parser.parser import parse_file, parse_string

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "qet_features.qet")


def _located(p):
    for _, dev in p._all_devices():
        r = dev.reference or ""
        dev.informations["location"] = "PUP1" if r.startswith(("S", "H")) else "CAB1"
        dev.informations["plant"] = "A1" if r.startswith(("K", "S")) else "A2"
    return p


def test_architecture_and_function_analysis():
    p = _located(parse_file(FIXTURE))
    a = synoptic.analyse(p, "architecture")
    blocks = {b["key"]: b for b in a["blocks"]}
    assert set(blocks) == {"+CAB1", "+PUP1"}
    assert "K1" in blocks["+CAB1"]["refs"] and blocks["+CAB1"]["strips"] == ["X1"]
    assert {"S1", "H1"} <= set(blocks["+PUP1"]["refs"])
    assert len(a["links"]) == 1 and a["links"][0]["potentials"] >= 1  # S1 -> K1 ... are wired across
    f = synoptic.analyse(p, "function")
    assert {b["key"] for b in f["blocks"]} == {"=A1", "=A2"} and f["links"]


def test_generate_redraw_and_roundtrip():
    p = _located(parse_file(FIXTURE))
    n_dev = sum(1 for _ in p._all_devices())
    r = synoptic.generate_synoptic(p, "architecture")
    d = p._diagram_of(r["diagram_id"])
    assert r["created"] and folio_kind(d) == "synoptic" and not d.devices and not d.conductors
    assert sum(1 for _ in p._all_devices()) == n_dev  # no element added: BOM unchanged
    texts = [t["text"] for t in annotations.list_texts(p, d.id)]
    assert "+CAB1" in texts and "+PUP1" in texts and any("cond." in t for t in texts)
    assert {b["key"] for b in synoptic.synoptic_map(d)} == {"+CAB1", "+PUP1"}
    n_shapes = len(annotations.list_shapes(p, d.id))
    # the schematic changes, the synoptic is redrawn in place (not duplicated)
    k1 = next(dev for _, dev in p._all_devices() if dev.reference == "K1")
    k1.informations["location"] = "CAB2"
    r2 = synoptic.generate_synoptic(p, "architecture", d.id)
    assert not r2["created"] and r2["blocks"] == 3
    assert len(annotations.list_shapes(p, d.id)) > n_shapes - 1
    tgt = synoptic.block_targets(p, "architecture", "+CAB2")
    assert tgt["devices"] == [k1.id] and tgt["folios"][0]["id"] == k1.diagram_id
    back = parse_string(to_string(p))  # QET keeps the folio properties
    assert folio_kind(back._diagram_of(d.id)) == "synoptic" and synoptic.synoptic_map(back._diagram_of(d.id))


def test_distribution_cascade_linked_by_folio_reports():
    p = parse_file(FIXTURE)
    spec = {"title": "TGBT", "source": {"designation": "T1"}, "incomer": {"designation": "Q0"},
            "feeders": [{"designation": "Q1", "load": {"kind": "subpanel", "designation": "TD1", "feeders": [
                {"load": {"kind": "lighting"}}, {"load": {"kind": "motor", "power": "7,5 kW"}},
                {"load": {"kind": "subpanel", "designation": "TD11", "feeders": [{"load": {"kind": "heating"}}]}}]}},
                        {"designation": "Q2", "load": {"kind": "motor", "designation": "M2"}}]}
    r = generate_distribution(p, spec)
    assert len(r["diagram_ids"]) == 3 and all(folio_kind(p._diagram_of(i)) == "distribution" for i in r["diagram_ids"])
    refs = {dev.reference for i in r["diagram_ids"] for dev in p._diagram_of(i).devices if dev.reference}
    assert {"TD1-Q0", "TD1-Q1", "TD1-Q2", "TD1-KM2", "TD1-M2", "TD11-Q0", "TD11-Q1"} <= refs
    reps = [x for x in get_folio_reports(p) if x["diagram_id"] in r["diagram_ids"]]
    assert len(reps) == 4 and all(x["linked_to"] for x in reps)


def test_tools_through_the_pipeline():
    store = Store(":memory:")
    pid = import_qet_file(store, FIXTURE)
    pl = CommandPipeline(store)
    r = pl.execute(pid, "generate_synoptic", {"kind": "function"})
    assert r["ok"], r
    did = r["data"]["diagram_id"]
    q = pl.execute(pid, "get_synoptic", {"diagram_id": did})
    assert q["ok"] and q["data"]["kind"] == "function" and q["data"]["blocks"]
    assert pl.execute(pid, "generate_synoptic", {"diagram_id": did})["ok"]  # redraw
    assert not pl.execute(pid, "generate_synoptic", {"diagram_id": "1"})["ok"]  # a schematic folio: refused
    store.close()


def test_move_block_keeps_layout_and_reroutes():
    p = _located(parse_file(FIXTURE))
    did = synoptic.generate_synoptic(p, "architecture")["diagram_id"]
    d = p._diagram_of(did)
    res = synoptic.move_block(p, did, "+PUP1", 303, 347)
    assert res["after"] == (300, 350)
    blk = {b["key"]: b for b in synoptic.synoptic_map(d)}
    assert (blk["+PUP1"]["x"], blk["+PUP1"]["y"]) == (300, 350)
    # redrawn from the schematic: the moved box stays, the other one too
    synoptic.generate_synoptic(p, "architecture", did)
    blk2 = {b["key"]: b for b in synoptic.synoptic_map(d)}
    assert blk2 == blk
    # the link is now a vertical Z (one box under the other): no horizontal lane below the row
    assert any(abs(s["x1"] - s["x2"]) < 1e-6 for s in annotations.list_shapes(p, did) if s["type"] == "Line")
    synoptic.generate_synoptic(p, "architecture", did, reset_layout=True)
    assert synoptic.synoptic_positions(d) == {}
    assert len({b["y"] for b in synoptic.synoptic_map(d)}) == 1  # one row again
