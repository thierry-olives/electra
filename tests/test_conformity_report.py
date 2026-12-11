"""The conformity report of a project's digital mock-up (conformity_report.py): its content, every format, the HTTP route."""

import csv
import io
import json
import os
import urllib.error
import urllib.request
import zipfile

import pytest

from electra_backend import conformity_report as CR
from electra_backend import manage as MG
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.insight3d import analyse_glb
from electra_backend.store import Store

ME = {"name": "Ingénieur Test", "email": "eng@example.com"}
GLB = os.path.join(os.path.dirname(__file__), "fixtures", "atelier_demo.glb")
NORMS = ["iec60364", "iec61439", "iec60204-1", "iec60909"]


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()


def _project(store):
    top = MG.create_project(store, "Usine")["id"]
    a = MG.create_project(store, "Armoire A", parent_id=top)["id"]
    data = open(GLB, "rb").read()
    store.add_insight_model("atelier.glb", data, analyse_glb(data), a)
    return top, a


def _validate_all(store, pid):
    """The interpretation of the mock-up run (as by its button: the report follows it)."""
    from electra_backend import scene_identify as SI

    r = SI.identify(store, pid, "fr", NORMS, potentials=False)
    SI.mark_analysed(store, pid, r["scene"]["model"]["id"])


def test_a_mock_up_not_interpreted_since_its_reset_gives_an_empty_report(store):
    from electra_backend import scene_identify as SI
    from electra_backend import warehouse as W

    _, a = _project(store)  # never interpreted: empty
    rep = CR.build(store, a, "fr", ME, norms=NORMS)
    assert rep["status"] == "empty" and rep["findings"] == [] and rep["scope"]["objects"] == 0
    assert rep["norms"] and all(n["status"] == "na" for n in rep["norms"])
    assert "Modèle vide" in CR.render(rep, "html").decode("utf-8")
    _validate_all(store, a)  # interpreted: the report shows what the interpretation computed
    rep = CR.build(store, a, "fr", ME, norms=NORMS)
    assert rep["status"] != "empty" and rep["scope"]["analysed_at"]
    mid = rep["mockup"]["id"]
    W.reset_model(store, mid)  # reset: empty again until the next interpretation
    assert SI.analysed(store, a, mid) is None
    assert CR.build(store, a, "fr", ME, norms=NORMS)["status"] == "empty"


def test_the_report_gives_the_context_the_status_and_one_line_per_standard(store):
    top, a = _project(store)
    _validate_all(store, a)
    rep = CR.build(store, a, "fr", ME, "ETAP", norms=NORMS)
    assert rep["status"] != "empty"
    assert rep["product"] == "EtapX" and rep["version"] and rep["module"] == "EtapX Model"
    assert rep["organisation"] == "ETAP" and rep["author"] == ME
    assert rep["project"]["title"] == "Armoire A" and rep["top_project"]["title"] == "Usine"
    assert rep["mockup"]["name"] == "atelier.glb" and rep["reference"].startswith("CR-")
    known = [n for n in NORMS if n in {x["id"] for x in rep["norms"]}]
    assert [n["id"] for n in rep["norms"]] == known and known
    c = rep["counts"]
    assert rep["status"] == ("ko" if c["errors"] else "warn" if c["warnings"] else "ok")
    for n in rep["norms"]:  # the status of a standard: red error, orange warnings only, green none, grey not checkable
        assert n["status"] in ("ok", "warn", "ko", "na")
        assert (n["status"] == "warn") == (not n["errors"] and n["warnings"] > 0)
    assert all(f["severity"] in ("warning", "info", "error") and f["message"] for f in rep["findings"])
    en = CR.build(store, a, "de", ME, norms=NORMS)  # a language without report texts: English
    assert en["lang"] == "en"


def test_every_format_is_a_valid_file(store):
    _, a = _project(store)
    _validate_all(store, a)
    rep = CR.build(store, a, "fr", ME, "ETAP", norms=NORMS)
    pdf = CR.render(rep, "pdf")
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF") and b"/Type /Page " in pdf
    assert b"Rapport de conformit\xe9 du mod\xe8le" in pdf  # WinAnsi text
    html = CR.render(rep, "html").decode("utf-8")
    assert "<html" in html and "Ingénieur Test" in html and rep["reference"] in html
    with zipfile.ZipFile(io.BytesIO(CR.render(rep, "xlsx"))) as z:
        assert {"xl/workbook.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml", "[Content_Types].xml"} <= set(z.namelist())
        assert "Armoire A" in z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    rows = list(csv.reader(io.StringIO(CR.render(rep, "csv").decode("utf-8-sig")), delimiter=";"))
    assert rows[0] == ["Rapport de conformité du modèle"] and ["Projet", "Armoire A"] in rows
    assert json.loads(CR.render(rep, "json"))["reference"] == rep["reference"]
    assert CR.filename(rep, "pdf").endswith("_Armoire_A.pdf")
    with pytest.raises(ApiError):
        CR.render(rep, "docx")


def test_a_project_without_mock_up_has_no_report(store):
    p = MG.create_project(store, "Vide")["id"]
    with pytest.raises(ApiError):
        CR.build(store, p, "fr", ME)


def test_the_report_over_http(store):
    _, a = _project(store)
    srv = serve(store, port=0)
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/warehouse/projects/{a}/conformity-report"
        req = urllib.request.Request(url, json.dumps({"format": "pdf", "lang": "en", "author": ME}).encode(),
                                     {"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req) as res:
            assert res.headers["Content-Type"] == "application/pdf"
            assert "attachment" in res.headers["Content-Disposition"] and ".pdf" in res.headers["Content-Disposition"]
            assert res.read().startswith(b"%PDF")
        bad = urllib.request.Request(url, json.dumps({"format": "doc"}).encode(), {"Content-Type": "application/json"}, method="POST")
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad)
        assert exc.value.code == 400
    finally:
        srv.shutdown()
