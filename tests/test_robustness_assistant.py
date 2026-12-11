"""Regression tests: assistant / catalog robustness (secrets, zip bombs,
recipe sizing, offline parsing, distribution designations, tool inputs)."""

import io
import os
import stat
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from electra_backend.assistant import attachments as A
from electra_backend.assistant import generator, recipes
from electra_backend.assistant import settings as S
from electra_backend.assistant.agent import Assistant
from electra_backend.assistant.offline import OfflinePlanner, _norm
from electra_backend.drc import run_drc
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser.model import QetParseError
from qet_parser.native import new_project


# ------------------------------------------------------------ secrets


class _Recorder:
    """Local HTTP server recording the Authorization header it receives."""

    def __init__(self):
        seen = self.seen = []

        class H(BaseHTTPRequestHandler):
            def _answer(self):
                seen.append(self.headers.get("Authorization"))
                n = int(self.headers.get("Content-Length") or 0)
                if n:
                    self.rfile.read(n)
                body = b'{"data": [], "text": ""}'
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = _answer

            def log_message(self, *a):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()


@pytest.fixture
def cfg(monkeypatch, tmp_path):
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", str(tmp_path))
    for var in ("ELECTRA_LITELLM_TOKEN", "ELECTRA_LITELLM_URL", "ELECTRA_WHISPER_TOKEN", "ELECTRA_WHISPER_URL"):
        monkeypatch.delenv(var, raising=False)
    return tmp_path


def test_saved_tokens_are_never_sent_to_another_url(cfg):
    S.update_litellm(url="http://legit.example:4000", token="sk-litellm-secret", model="m")
    S.update_whisper(url="http://legit.example:9000", token="sk-whisper-secret")
    rec = _Recorder()
    try:
        S.test_litellm(url=rec.url)
        S.test_whisper(url=rec.url)
        assert rec.seen and all(h is None for h in rec.seen)
        # a token given with the new URL is used (testing a new gateway before saving it)
        S.test_litellm(url=rec.url, token="sk-new-token")
        assert rec.seen[-1] == "Bearer sk-new-token"
    finally:
        rec.httpd.shutdown()


def test_saved_token_still_used_for_the_saved_url(cfg):
    rec = _Recorder()
    try:
        S.update_litellm(url=rec.url + "/", token="sk-litellm-secret", model="m")
        S.test_litellm()
        S.test_litellm(url=rec.url)
        assert rec.seen == ["Bearer sk-litellm-secret"] * 2
    finally:
        rec.httpd.shutdown()


def test_changing_the_url_clears_the_saved_token(cfg):
    S.update_litellm(url="http://a.example", token="sk-litellm-secret", model="m")
    S.update_litellm(url="http://a.example/", model="m")  # same address: kept
    assert S.effective()["litellm"]["token"] == "sk-litellm-secret"
    S.update_litellm(url="http://b.example")
    assert S.effective()["litellm"]["token"] is None
    S.update_litellm(url="http://c.example", token="sk-other")  # new address with its own token
    assert S.effective()["litellm"]["token"] == "sk-other"
    S.update_whisper(url="http://w.example", token="sk-whisper-secret")
    S.update_whisper(url="http://x.example")
    assert S.effective()["whisper"]["token"] is None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_settings_file_is_created_owner_only(cfg):
    old = os.umask(0o022)
    try:
        S.update_litellm(url="http://a.example", token="sk-litellm-secret")
    finally:
        os.umask(old)
    mode = stat.S_IMODE(os.stat(S.config_path()).st_mode)
    assert mode == 0o600


# ------------------------------------------------------------ attachments


def _zip(entries: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def test_docx_zip_bomb_is_refused_before_inflating():
    bomb = _zip({"word/document.xml": f'<w:document xmlns:w="{W}"><!--'.encode() + b"a" * (60 * 1024 * 1024)
                 + b"--></w:document>"})
    assert len(bomb) < 1024 * 1024
    with pytest.raises(A.AttachmentError, match="volumineuse|suspecte"):
        A.extract_text("docx", bomb)


def test_high_ratio_entry_is_refused():
    bomb = _zip({"word/document.xml": f'<w:document xmlns:w="{W}"><!--'.encode() + b"a" * (5 * 1024 * 1024)
                 + b"--></w:document>"})
    with pytest.raises(A.AttachmentError, match="suspecte"):
        A.extract_text("docx", bomb)


def test_normal_docx_still_reads():
    doc = _zip({"word/document.xml": f'<w:document xmlns:w="{W}"><w:body><w:p><w:r><w:t>Moteur M1 7,5 kW'
                                     f'</w:t></w:r></w:p></w:body></w:document>'})
    assert A.extract_text("docx", doc) == "Moteur M1 7,5 kW"


def _xlsx(sheet_xml: str) -> bytes:
    m = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    return _zip({
        "xl/workbook.xml": f'<workbook xmlns="{m}" xmlns:r="{r}"><sheets><sheet name="S" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                      '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{m}"><sheetData>{sheet_xml}</sheetData></worksheet>',
    })


def test_xlsx_far_away_columns_do_not_make_huge_rows():
    rows = "".join(f'<row r="{i}"><c r="A{i}" t="inlineStr"><is><t>M{i}</t></is></c>'
                   f'<c r="XFD{i}"><v>1</v></c></row>' for i in range(1, 200))
    text = A.extract_text("xlsx", _xlsx(rows))
    assert "M1" in text and len(text) < 10_000


def test_extracted_text_is_capped():
    text = A.extract_text("text", b"x" * (A.MAX_EXTRACTED_CHARS + 1000))
    assert len(text) < A.MAX_EXTRACTED_CHARS + 200


# ------------------------------------------------------------ recipes


def test_star_delta_overload_is_set_to_line_current():
    p = new_project("t")
    r = generator.generate(p, "star_delta_starter", {"power_kw": 15, "voltage": 400})
    In = recipes.motor_current(15, 400)
    f = next(d for _, d in p._all_devices() if d.reference == "F1")
    assert f"{In:.1f}".replace(".", ",") in f.informations.get("comment", "")
    assert "In/√3 ≈" not in f.informations.get("comment", "")
    assert not any("In/√3 ≈" in n for n in r["data"]["notes"] + r["data"]["notes_en"])


def test_fractional_integer_parameters_are_refused():
    p = new_project("t")
    with pytest.raises(QetParseError, match="whole number"):
        generator.generate(p, "dol_starter", {"count": "2.9"})
    with pytest.raises(QetParseError, match="whole number"):
        generator.generate(p, "lighting", {"lamps": 1.5})
    assert generator.generate(p, "lighting", {"lamps": 2.0})["data"]["recipe"] == "lighting"


# ------------------------------------------------------------ offline planner


def _parse(text):
    return OfflinePlanner()._circuits(_norm(text))


def test_offline_ratings_are_not_counts():
    assert _parse("add a 7.5 kW motor starter") == [("dol_starter", {"power_kw": 7.5})]
    assert _parse("add a 7,5 kW DOL starter") == [("dol_starter", {"power_kw": 7.5})]
    assert _parse("ajoute départ 7,5 kW direct") == [("dol_starter", {"power_kw": 7.5})]
    assert _parse("add a 400 V motor starter 11 kW") == [("dol_starter", {"power_kw": 11.0, "voltage": 400})]
    assert _parse("add a 30 kW motor starter") == [("dol_starter", {"power_kw": 30.0})]
    assert _parse("ajoute deux départs moteurs directs 7,5 kW")[0][1]["count"] == 2
    assert _parse("ajoute 3 départs moteurs 4 kW")[0][1]["count"] == 3


def test_offline_control_voltage_is_not_the_supply_voltage():
    (rid, p), = _parse("ajoute un départ moteur 4 kW commande 230 V")
    assert "voltage" not in p and p["control_voltage"] == "230VAC"
    (rid, p), = _parse("ajoute un départ moteur 4 kW 400 V commande 230 V")
    assert p["voltage"] == 400 and p["control_voltage"] == "230VAC"
    (rid, p), = _parse("add a 30 kW motor starter with 24 V DC control")
    assert p["control_voltage"] == "24VDC"
    # "with" still splits a following power supply / lighting circuit
    assert [c[0] for c in _parse("add a motor starter 4 kW with a 24 VDC power supply")] == ["dol_starter", "psu_24vdc"]


def test_offline_number_words_and_watts():
    assert _parse("ajoute dix départs moteurs")[0][1]["count"] == 10
    assert _parse("ajoute dix-sept départs moteurs")[0][1]["count"] == 17
    assert _parse("add twelve motor starters")[0][1]["count"] == 12
    assert _parse("add 1 motor starter 750 W")[0][1]["power_kw"] == 0.75


# ------------------------------------------------------------ distribution


def _dist_pipeline():
    st = Store(":memory:")
    pl = CommandPipeline(st)
    return st, pl, st.create_project("t", new_project("t"))


SUB = {"kind": "subpanel", "feeders": [{"load": {"kind": "lighting"}}]}


def test_distribution_default_designations_are_unique():
    st, pl, pid = _dist_pipeline()
    spec = {"feeders": [{"load": dict(SUB)}, {"load": dict(SUB)}]}
    for _ in range(2):
        r = pl.execute(pid, "generate_distribution", spec)
        assert r["ok"] and r["errors"] == []
        assert pl.commit_change(pid, r["command_id"])["ok"]
    dup = [f for f in run_drc(st.load_project(pid)) if f.rule_id == "naming.duplicate_designation"]
    assert dup == []
    refs = {d.reference for _, d in st.load_project(pid)._all_devices() if d.reference}
    assert {"T1", "Q0", "TD1", "TD2", "TD3", "TD4", "TD1-Q0", "TD4-Q1"} <= refs


def test_distribution_proposal_reports_duplicates_on_every_folio():
    st, pl, pid = _dist_pipeline()
    spec = {"feeders": [{"designation": "Q1", "load": {"kind": "motor", "designation": "M1"}},
                        {"load": {"kind": "subpanel", "designation": "TD9", "feeders": [{"load": {"kind": "heating"}}]}}]}
    r = pl.execute(pid, "generate_distribution", spec)
    assert pl.commit_change(pid, r["command_id"])["ok"]
    r = pl.execute(pid, "generate_distribution", spec)  # same explicit designations again
    msgs = " ".join(e["message"] for e in r["errors"])
    assert "'Q1'" in msgs and "'TD9-Q1'" in msgs  # the sub-board folio is checked too


@pytest.mark.parametrize("spec", [{"feeders": ["x"]}, {"feeders": [{"load": "motor"}]},
                                  {"feeders": [{"load": {"kind": "subpanel", "feeders": [3]}}]},
                                  {"feeders": [{"load": {"kind": "subpanel", "incomer": "Q0",
                                                         "feeders": [{"load": {"kind": "lighting"}}]}}]}])
def test_distribution_malformed_spec_is_a_validation_error(spec):
    st, pl, pid = _dist_pipeline()
    r = pl.execute(pid, "generate_distribution", spec)
    assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"


# ------------------------------------------------------------ agent tool inputs


class _Backend:
    name, history_role = "fake", "llm"

    def __init__(self, calls):
        self.calls, self.results = calls, []

    def run(self, history, user, execute, ctx):
        self.results = [execute(n, p) for n, p in self.calls]
        return "done", []


def test_malformed_tool_inputs_do_not_abort_the_turn(cfg):
    b = _Backend([("search_docs", {"query": "drc", "limit": "abc"}),
                  ("search_docs", {"query": "drc", "limit": 10 ** 9, "lang": 5}),
                  ("create_project", {"title": "T", "author": 5}),
                  ("create_project", {"title": "T"}),
                  ("generate_circuit", {"recipe": "lighting", "params": {"lamps": 2}})])
    a = Assistant(Store(":memory:"), backend=b)
    s = a.open_session()
    out = a.send(s["id"], "go")
    assert out["reply"] == "done"
    assert b.results[0]["ok"] and b.results[1]["ok"]
    assert not b.results[2]["ok"] and b.results[2]["errors"][0]["code"] == "VALIDATION_ERROR"
    assert b.results[3]["ok"] and b.results[4]["ok"]
    assert [m["role"] for m in a.transcript(s["id"])] == ["user_text", "turn"]
