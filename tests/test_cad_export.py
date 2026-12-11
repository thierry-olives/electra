"""Folio -> DXF (qet_parser.render_dxf) and -> DWG (electra_backend.cad_export)."""

import os
import stat
import sys
import tempfile
import urllib.error
import urllib.request

import pytest

from electra_backend.api import serve
from electra_backend.importer import import_qet_file
from electra_backend.store import Store
from qet_parser.parser import parse_file
from qet_parser.render_dxf import aci, render_folio_dxf

HERE = os.path.dirname(__file__)
FIXTURE = os.path.join(HERE, "fixtures", "qet_features.qet")


def _pairs(txt):
    lines = txt.split("\n")
    assert lines[-1] == "" and len(lines) % 2 == 1, "DXF must be code/value line pairs"
    return [(int(lines[i]), lines[i + 1]) for i in range(0, len(lines) - 1, 2)]


def _entities(pairs, section):
    out, inside, cur = [], False, None
    for i, (c, v) in enumerate(pairs):
        if c == 0 and v == "SECTION":
            inside = pairs[i + 1][1] == section
            continue
        if not inside:
            continue
        if c == 0:
            if v == "ENDSEC":
                break
            cur = {"type": v, "g": {}}
            out.append(cur)
        elif cur is not None:
            cur["g"].setdefault(c, v)
    return out


def test_folio_dxf_structure_blocks_layers_and_flip():
    p = parse_file(FIXTURE)
    d = p.diagrams[0]
    txt = render_folio_dxf(p, d.id)
    txt.encode("ascii")  # R12 text is ASCII (\U+XXXX escapes)
    pairs = _pairs(txt)
    assert pairs[0] == (0, "SECTION") and pairs[-1] == (0, "EOF")
    assert (1, "AC1009") in pairs
    layers = {e["g"][2] for e in _entities(pairs, "TABLES") if e["type"] == "LAYER"}
    assert {"CADRE", "CARTOUCHE", "SYMBOLES", "CONDUCTEURS", "TEXTES_ELEMENTS", "REFERENCES_CROISEES"} <= layers
    blocks = [e for e in _entities(pairs, "BLOCKS") if e["type"] == "BLOCK"]
    ents = _entities(pairs, "ENTITIES")
    inserts = [e for e in ents if e["type"] == "INSERT"]
    # one block per symbol, one insert per element, at the element (y flipped)
    assert len(blocks) == len({dev.qet_type for dev in d.devices}) and len(inserts) == len(d.devices)
    height = float(txt.split("$EXTMAX\n 10\n")[1].split("\n")[2])
    k1 = next(dev for dev in d.devices if dev.reference == "K1")
    ins = next(e for e in inserts if abs(float(e["g"][10]) - k1.x) < 1e-6 and abs(float(e["g"][20]) - (height - k1.y)) < 1e-6)
    assert ins["g"][8] == "SYMBOLES"
    texts = [e["g"][1] for e in ents if e["type"] == "TEXT"]
    assert "K1" in texts and "S1" in texts and "Commande" in texts  # labels and title block
    assert any(e["type"] == "POLYLINE" and e["g"][8] == "CONDUCTEURS" for e in ents)
    assert any(e["g"].get(8) == "REFERENCES_CROISEES" for e in ents)  # K1 has a linked contact


def test_dxf_rotation_colours_and_every_example_folio():
    p = parse_file(FIXTURE)
    d = p.diagrams[0]
    k1 = next(dev for dev in d.devices if dev.reference == "K1")
    k1.orientation = 1
    pairs = _pairs(render_folio_dxf(p, d.id))
    ins = [e for e in _entities(pairs, "ENTITIES") if e["type"] == "INSERT"]
    assert any(e["g"].get(50) == "270" for e in ins)  # QET quarter turn clockwise = -90 deg in DXF
    assert aci("red") == 1 and aci("#0000ff") == 5 and aci("black") is None and aci("#000000") is None
    ex = os.environ.get("QET_EXAMPLES_DIR")
    if ex and os.path.isdir(ex):
        n = 0
        for f in sorted(os.listdir(ex)):
            if f.endswith(".qet"):
                pr = parse_file(os.path.join(ex, f))
                for dg in pr.diagrams:
                    _pairs(render_folio_dxf(pr, dg.id))
                    n += 1
        assert n > 50


@pytest.fixture
def server():
    tmp = tempfile.mkdtemp()
    store = Store(os.path.join(tmp, "s.sqlite"))
    pid = import_qet_file(store, FIXTURE)
    httpd = serve(store, port=0)
    yield f"http://127.0.0.1:{httpd.server_address[1]}", pid, tmp
    httpd.shutdown()
    store.close()


def _get(url):
    try:
        with urllib.request.urlopen(url) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def test_export_endpoint_dxf_and_dwg(server, monkeypatch):
    base, pid, tmp = server
    st, h, body = _get(f"{base}/projects/{pid}/export?format=dxf&diagram_id=1")
    assert st == 200 and body.startswith(b"  0\nSECTION") and ".dxf" in h["Content-Disposition"]
    assert "F1-Commande" in h["Content-Disposition"]
    # no converter: a clear 501, the DXF stays available
    monkeypatch.setenv("ELECTRA_ODA_CONVERTER", os.path.join(tmp, "missing.exe"))
    monkeypatch.setenv("ELECTRA_DXF2DWG", os.path.join(tmp, "missing"))
    st, _, body = _get(f"{base}/projects/{pid}/export?format=dwg&diagram_id=1")
    assert st == 501 and b"CONVERTER_MISSING" in body
    if os.name == "nt":
        return
    # a converter (stand-in for LibreDWG's dxf2dwg: same command line)
    fake = os.path.join(tmp, "dxf2dwg")
    with open(fake, "w") as f:
        f.write(f"#!{sys.executable}\nimport sys\nargs = sys.argv[1:]\nsrc = open(args[-1]).read()\n"
                "assert 'AC1009' in src\nopen(args[args.index('-o') + 1], 'wb').write(b'AC1015-fake-dwg')\n")
    os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ELECTRA_DXF2DWG", fake)
    st, h, body = _get(f"{base}/projects/{pid}/export?format=dwg&diagram_id=1")
    assert st == 200 and body == b"AC1015-fake-dwg" and h["Content-Type"] == "application/acad"
    assert ".dwg" in h["Content-Disposition"]
