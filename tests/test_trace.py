"""EtapX Trace v1: releases (published versions) and verification, service and HTTP routes."""

import base64
import http.client
import json
from pathlib import Path

import pytest

from electra_backend import integrity as I
from electra_backend.api import serve
from electra_backend.errors import ApiError
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from electra_backend.trace import service as T
from qet_parser.parser import parse_file

FIXTURE = Path(__file__).parent / "fixtures" / "simple_motor_circuit.qet"


@pytest.fixture
def rig():
    store = Store(":memory:")
    T.migrate(store)
    pipeline = CommandPipeline(store)
    pid = store.create_project("Armoire pompes", parse_file(FIXTURE))
    yield store, pipeline, pid
    store.close()


def _publish(store, pid, label="V1", code="ARM-001", **kw):
    body = {"object_code": code, "version_label": label, "user": "Jane Valideur", "confirm": True, **kw}
    return T.publish_release(store, pid, body)


def _clean_project(store, pid):
    """The fixture may carry DRC errors: publish needs none."""
    return not T._drc_errors(store, pid, store.get_head_revision_id(pid))


def test_migrate_is_explicit_and_idempotent():
    store = Store(":memory:")
    with pytest.raises(ApiError):
        T.list_projects(store)  # not created on first use
    assert T.migrate(store) == T.SCHEMA_VERSION == T.migrate(store)
    assert T.list_projects(store) == {"projects": []}


def test_preview_without_confirm_writes_nothing(rig):
    store, _, pid = rig
    out = T.publish_release(store, pid, {"object_code": "ARM-001", "version_label": "V1"})
    assert not out["published"]
    pv = out["preview"]
    assert pv["revision_hash"] == store.get_revision(store.get_head_revision_id(pid))["revision_hash"]
    assert pv["documents"][0]["kind"] == "project" and pv["documents"][1]["kind"] == "folio"
    assert all(d["content_hash"].startswith("sha256:") for d in pv["documents"])
    assert store.conn.execute("SELECT COUNT(*) FROM trace_object_versions").fetchone()[0] == 0


def test_publish_records_release_event_and_documents(rig):
    store, _, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    out = _publish(store, pid, comment="Première diffusion")
    assert out["published"]
    rel = out["release"]
    assert rel["label"] == "ARM-001-V1" and rel["published_by"] == "Jane Valideur"
    d = T.release_detail(store, rel["id"])
    assert d["ok"] and all(d["checks"].values()), d["checks"]
    assert d["event"]["event_type"] == "electra.design.release"
    assert d["event"]["related"][0]["hash"] == rel["release_hash"]
    assert d["header"]["published_by"].startswith("act_") and "Jane" not in json.dumps(d["header"])
    ov = T.project_overview(store, pid)
    assert ov["releases"][0]["id"] == rel["id"] and ov["next_version_label"] == "V2"
    assert ov["revisions"][0]["release"] == "ARM-001-V1"


def test_publish_refuses_duplicates_and_bad_input(rig):
    store, pipeline, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    _publish(store, pid)
    with pytest.raises(ApiError) as e:
        _publish(store, pid)  # same label
    assert e.value.code == "STRUCTURAL_CONFLICT"
    with pytest.raises(ApiError):
        _publish(store, pid, label="V2")  # same revision, same object
    for bad in ({"object_code": "", "version_label": "V1"}, {"object_code": "A B", "version_label": "V1"},
                {"object_code": "A", "version_label": ""}, {"object_code": "A", "version_label": "V1", "confirm": True}):
        with pytest.raises(ApiError):
            T.publish_release(store, pid, bad)
    with pytest.raises(ApiError) as e:
        T.publish_release(store, pid, {"object_code": "A", "version_label": "V1", "revision_id": "rev_nope"})
    assert e.value.code == "NOT_FOUND"


def test_publish_a_pending_revision_is_refused(rig):
    store, pipeline, pid = rig
    a = pipeline.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "PPP"}, dry_run=True)
    with pytest.raises(ApiError):
        _publish(store, pid, revision_id=a["pending_revision_id"])


def test_publish_is_refused_when_the_chain_is_altered(rig):
    store, pipeline, pid = rig
    pipeline.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "AAA"})
    head = store.get_head_revision_id(pid)
    store.conn.execute("UPDATE revisions SET snapshot_qet=replace(snapshot_qet,'AAA','ZZZ') WHERE id=?", (head,))
    store.conn.commit()
    with pytest.raises(ApiError) as e:
        _publish(store, pid)
    assert "STATE_ALTERED" in e.value.message


def test_publish_is_blocked_by_drc_errors(rig, monkeypatch):
    store, _, pid = rig
    monkeypatch.setattr(T, "_drc_errors", lambda *a: [{"rule_id": "X", "severity": "error", "message": "m"}])
    out = _publish(store, pid)
    assert not out["published"] and out["blocked"] and out["errors"][0]["code"] == "DRC_BLOCKING"
    assert store.conn.execute("SELECT COUNT(*) FROM trace_object_versions").fetchone()[0] == 0


def test_releases_and_events_are_append_only(rig):
    store, _, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    rel = _publish(store, pid)["release"]
    import sqlite3

    for sql in ("UPDATE trace_object_versions SET version_label='V9'", "DELETE FROM trace_object_versions",
                "UPDATE trace_events SET event_hash='x'", "DELETE FROM trace_events", "DELETE FROM trace_evidence"):
        with pytest.raises(sqlite3.DatabaseError):
            store.conn.execute(sql)
    store.conn.rollback()
    assert T.release_detail(store, rel["id"])["ok"]


def test_events_are_chained_per_subject(rig):
    store, pipeline, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    r1 = _publish(store, pid)["release"]
    pipeline.execute(pid, "add_text", {"diagram_id": "1", "x": 5, "y": 5, "text": "rev B"})
    r2 = _publish(store, pid, label="V2")["release"]
    e1, e2 = T.release_detail(store, r1["id"])["event"], T.release_detail(store, r2["id"])["event"]
    assert e1["prev_event_hash"] is None and e2["prev_event_hash"] == e1["event_hash"]
    assert T.release_detail(store, r1["id"])["later_revisions"] == 1


def test_documents_are_reproducible_and_verifiable(rig):
    store, _, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    rel = _publish(store, pid)["release"]
    header = T.release_detail(store, rel["id"])["header"]
    for d in header["documents"]:
        data, mime, name = T.release_document(store, rel["id"], d["n"])
        assert I.digest(data) == d["content_hash"] and name == d["name"]
        v = T.verify(store, {"data": base64.b64encode(data).decode(), "name": name})
        assert v["found"] and v["ok"] and v["matches"][0]["kind"] == "document"
        assert v["matches"][0]["release"]["label"] == "ARM-001-V1"
    with pytest.raises(ApiError):
        T.release_document(store, rel["id"], 99)


def test_verify_by_fingerprint_short_form_and_id(rig):
    store, _, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    rel = _publish(store, pid)["release"]
    for text in (rel["release_hash"], rel["short"], rel["short"].upper(), rel["id"], rel["revision_short"]):
        v = T.verify(store, {"text": text})
        assert v["found"] and v["ok"], text
    assert not T.verify(store, {"text": "deadbeefdeadbeef"})["found"]
    with pytest.raises(ApiError):
        T.verify(store, {"text": "abc"})  # too short
    with pytest.raises(ApiError):
        T.verify(store, {})


def test_verify_a_modified_document_finds_nothing(rig):
    store, _, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    rel = _publish(store, pid)["release"]
    data, _, _ = T.release_document(store, rel["id"], 1)
    v = T.verify(store, {"data": base64.b64encode(data.replace(b"</svg>", b"<!-- x --></svg>")).decode()})
    assert not v["found"] and not v["ok"]


def test_verify_a_reformatted_project_file_by_its_electrical_content(rig):
    store, _, pid = rig
    head = store.get_head_revision_id(pid)
    snap = store.get_revision(head)["snapshot_qet"]
    other = snap.replace("\n", "\r\n")  # same content, other bytes
    v = T.verify(store, {"data": base64.b64encode(other.encode()).decode(), "name": "x.qet"})
    assert v["found"] and v["matches"][0]["kind"] == "state" and v["matches"][0]["revision_id"] == head


def test_proof_is_self_contained_and_detects_tampering(rig):
    store, _, pid = rig
    if not _clean_project(store, pid):
        pytest.skip("fixture has DRC errors")
    rel = _publish(store, pid)["release"]
    p = T.proof(store, rel["id"])
    assert I.hash_obj(p["release"]) == p["release_hash"]
    assert I.hash_obj(p["revision_seal"]) == p["release"]["revision"]["revision_hash"]
    v = T.verify(store, {"data": base64.b64encode(json.dumps(p).encode()).decode(), "name": "preuve.json"})
    assert v["ok"] and all(v["proof"]["checks"].values())
    p["release"]["version_label"] = "V9"
    v = T.verify(store, {"data": base64.b64encode(json.dumps(p).encode()).decode()})
    assert not v["proof"]["checks"]["release_hash"] and not v["ok"]


# ------------------------------------------------------------------ HTTP


@pytest.fixture
def server():
    store = Store(":memory:")
    httpd = serve(store, port=0)
    yield httpd, store
    httpd.shutdown()
    store.close()


def _req(httpd, method, path, body=None, origin=True):
    host, port = httpd.server_address[:2]
    c = http.client.HTTPConnection(host, port, timeout=20)
    headers = {"Content-Type": "application/json"}
    if not origin:
        headers["Origin"] = "http://evil.example"
    c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=headers)
    r = c.getresponse()
    data = r.read()
    ctype = r.getheader("Content-Type") or ""
    c.close()
    return r.status, (json.loads(data) if ctype.startswith("application/json") and not
                      (r.getheader("Content-Disposition") or "") else data)


def test_http_routes(server):
    httpd, store = server
    pid = store.create_project("Armoire HTTP", parse_file(FIXTURE))
    st, out = _req(httpd, "GET", "/trace/projects")
    assert st == 200 and out["projects"][0]["id"] == pid
    st, out = _req(httpd, "GET", f"/trace/projects/{pid}")
    assert st == 200 and out["revisions"][0]["sealed"] and out["default_object_code"] == "ARMOIRE-HTTP"
    st, out = _req(httpd, "GET", f"/trace/projects/{pid}/integrity?deep=1")
    assert st == 200 and out["report"]["ok"]
    body = {"object_code": "ARM-001", "version_label": "V1", "user": "J"}
    st, out = _req(httpd, "POST", f"/trace/projects/{pid}/releases", body, origin=False)
    assert st == 403
    st, out = _req(httpd, "POST", f"/trace/projects/{pid}/releases", body)
    assert st == 200 and (out.get("needs_confirm") or out.get("blocked"))
    if out.get("blocked"):
        return
    st, out = _req(httpd, "POST", f"/trace/projects/{pid}/releases", dict(body, confirm=True))
    assert st == 200 and out["published"]
    rid = out["release"]["id"]
    st, out = _req(httpd, "GET", f"/trace/releases/{rid}")
    assert st == 200 and out["ok"]
    st, data = _req(httpd, "GET", f"/trace/releases/{rid}/documents/1")
    assert st == 200 and data.startswith(b"<svg")
    st, data = _req(httpd, "GET", f"/trace/releases/{rid}/proof")
    assert st == 200 and json.loads(data)["format"] == T.PROOF_FORMAT
    st, out = _req(httpd, "POST", "/trace/verify", {"text": out_short(store, rid)})
    assert st == 200 and out["found"]
    st, out = _req(httpd, "POST", f"/trace/projects/{pid}/releases", dict(body, confirm=True))
    assert st == 409
    st, out = _req(httpd, "GET", "/trace/releases/rel_000000000000")
    assert st == 404
    st, out = _req(httpd, "DELETE", f"/trace/releases/{rid}")
    assert st in (404, 405)


def out_short(store, rid):
    return T.release_detail(store, rid)["release"]["short"]


def test_trace_module_is_served_and_registered():
    static = Path(__file__).resolve().parent.parent / "electra_backend" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    assert html.index("/trace_module.js") > html.index("/catalog_module.js")  # after electraRegisterModule
    js = (static / "trace_module.js").read_text(encoding="utf-8")
    for lang in ("fr", "en", "de", "es", "it", "ja", "zh"):
        assert f"\n    {lang}: {{" in js, lang
    assert "QElectroTech" not in js and "QET" not in js.replace(".qet", "")
    order = (static / "catalog_module.js").read_text(encoding="utf-8")
    assert '"manufacturing", "trace"]' in order
