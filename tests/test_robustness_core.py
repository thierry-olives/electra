"""Regression tests for the core robustness fixes: head compare-and-set
(no lost updates), XML-illegal characters, orphan commands, export
headers, override audit, request validation and HTTP status codes."""

import http.client
import json
import os
import threading

import pytest

from electra_backend import handlers
from electra_backend.api import serve
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser.exporter import to_string
from qet_parser.parser import parse_file

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "simple_motor_circuit.qet")
Q1 = "{q1-0000-0000-0000-000000000001}"
K1 = "{k1-0000-0000-0000-000000000002}"


@pytest.fixture
def rig():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = store.create_project("t", parse_file(FIXTURE))
    yield store, pipeline, pid
    store.close()


@pytest.fixture
def server():
    store = Store(":memory:")
    httpd = serve(store, port=0)
    yield httpd, store
    httpd.shutdown()
    store.close()


def _raw(httpd, method, path, body=b"", headers=None):
    host, port = httpd.server_address[:2]
    c = http.client.HTTPConnection(host, port, timeout=20)
    h = {"Content-Type": "application/json"}
    h.update(headers or {})
    c.putrequest(method, path)
    for k, v in h.items():
        c.putheader(k, v)
    if "Content-Length" not in h:
        c.putheader("Content-Length", str(len(body)))
    c.endheaders()
    if body:
        c.send(body)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, r.headers, data


def _post(httpd, path, obj):
    return _raw(httpd, "POST", path, json.dumps(obj).encode())


def _new_project(httpd):
    with open(FIXTURE, encoding="utf-8") as f:
        st, _, body = _post(httpd, "/projects", {"qet_xml": f.read()})
    assert st == 200
    return json.loads(body)["project_id"]


def _head_xml(store, pid):
    return to_string(store.load_project(pid))


# ------------------------------------------------- #1 / #2 compare-and-set on head


def test_mutation_losing_the_head_race_is_rejected_not_lost(rig):
    store, pl, pid = rig
    real_load = store.load_project
    fired = []

    def load_then_someone_else_commits(project_id, revision_id=None):
        project = real_load(project_id, revision_id=revision_id)
        if not fired:  # between "read head" and "write head", another request commits
            fired.append(1)
            r = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "OTHER"})
            assert r["status"] == "committed"
        return project

    store.load_project = load_then_someone_else_commits
    try:
        r = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "MINE"})
    finally:
        store.load_project = real_load
    assert not r["ok"] and r["errors"][0]["code"] == "CONCURRENT_MODIFICATION"
    assert store.get_command(r["command_id"])["status"] == "rejected"
    xml = _head_xml(store, pid)
    assert "OTHER" in xml and "MINE" not in xml


def test_concurrent_mutations_never_lose_a_committed_change(rig):
    store, pl, pid = rig
    out, n = [], 8
    barrier = threading.Barrier(n)

    def worker(i):
        barrier.wait()
        out.append((i, pl.execute(pid, "add_text", {"diagram_id": "1", "x": 10 * i, "y": 10, "text": f"TXT{i}"})))

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    xml = _head_xml(store, pid)
    for i, r in out:
        if r["ok"]:
            assert f"TXT{i}" in xml  # every change reported committed is really there
        else:
            assert r["errors"][0]["code"] == "CONCURRENT_MODIFICATION"


def test_commit_change_losing_the_race_rejects_cleanly(rig):
    store, pl, pid = rig
    a = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "AAA"}, dry_run=True)
    b = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "BBB"}, dry_run=True)
    real = store.get_head_revision_id
    fired = []

    def head_then_b_commits(project_id):
        head = real(project_id)
        if not fired:
            fired.append(1)
            assert pl.commit_change(pid, b["command_id"])["ok"]
        return head  # stale for the caller

    store.get_head_revision_id = head_then_b_commits
    try:
        r = pl.commit_change(pid, a["command_id"])
    finally:
        store.get_head_revision_id = real
    assert not r["ok"] and r["errors"][0]["code"] == "CONCURRENT_MODIFICATION"
    assert store.get_command(a["command_id"])["status"] == "rejected"
    assert store.get_revision(a["pending_revision_id"])["status"] == "rejected"
    xml = _head_xml(store, pid)
    assert "BBB" in xml and "AAA" not in xml


def test_double_commit_of_one_proposal_commits_once(rig):
    store, pl, pid = rig
    a = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "AAA"}, dry_run=True)
    real = store.get_head_revision_id
    fired = []

    def head_then_same_commit(project_id):
        head = real(project_id)
        if not fired:
            fired.append(1)
            assert pl.commit_change(pid, a["command_id"])["ok"]
        return head

    store.get_head_revision_id = head_then_same_commit
    try:
        r = pl.commit_change(pid, a["command_id"])
    finally:
        store.get_head_revision_id = real
    assert not r["ok"]
    assert store.get_command(a["command_id"])["status"] == "committed"
    undo, _ = store._nav(pid)
    assert len(undo) == len(set(undo)) == 1


# ------------------------------------------------- #3 / #4 illegal characters, orphans


@pytest.mark.parametrize("tool,params", [
    ("add_text", {"diagram_id": "1", "x": 0, "y": 0, "text": "a\x01b"}),
    ("set_project_properties", {"title": "bad\x00"}),
    ("rename_reference", {"device_id": Q1, "new_designation": "K\x0b"}),
    ("set_element_info", {"device_id": Q1, "informations": {"function": "x\x1fy"}}),
    ("add_text", {"diagram_id": "1", "x": 0, "y": 0, "text": "\ud800"}),
])
def test_xml_illegal_characters_are_refused_and_project_stays_loadable(rig, tool, params):
    store, pl, pid = rig
    head = store.get_head_revision_id(pid)
    r = pl.execute(pid, tool, params)
    assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"
    assert store.get_head_revision_id(pid) == head
    store.load_project(pid)
    assert pl.execute(pid, "get_project", {})["ok"]


def test_snapshot_write_failure_leaves_no_orphan_command(rig, monkeypatch):
    store, pl, pid = rig
    head = store.get_head_revision_id(pid)

    def boom(project):
        raise UnicodeEncodeError("utf-8", "x", 0, 1, "simulated")

    monkeypatch.setattr("electra_backend.store.to_string", boom)
    r = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 0, "y": 0, "text": "ok"})
    assert not r["ok"] and r["errors"][0]["code"] == "INTERNAL"
    assert store.get_command(r["command_id"])["status"] == "rejected"
    assert store.get_head_revision_id(pid) == head
    n = store.conn.execute("SELECT count(*) FROM commands WHERE status='proposed'").fetchone()[0]
    assert n == 0


# ------------------------------------------------- #5 Content-Disposition


@pytest.mark.parametrize("title", ["Moteur 3φ – €", 'a"b\r\nX-Evil: 1', 'a"; filename="evil.exe'])
def test_export_filename_header_is_safe(server, title):
    httpd, _ = server
    pid = _new_project(httpd)
    st, _, _ = _post(httpd, f"/projects/{pid}/tools/set_project_properties", {"params": {"title": title}})
    assert st == 200
    for fmt in ("qet", "bom", "dxf"):
        st, headers, _ = _raw(httpd, "GET", f"/projects/{pid}/export?format={fmt}")
        assert st == 200
        cd = headers["Content-Disposition"]
        assert headers.get("X-Evil") is None and "\r" not in cd and "\n" not in cd
        assert cd.startswith("attachment; filename=\"") and "filename*=UTF-8''" in cd
        assert cd.count('"') == 2  # the ASCII fallback is the only quoted string


# ------------------------------------------------- #6 override audit


def test_override_justification_is_stored_and_overridden_errors_returned(rig):
    store, pl, pid = rig
    r = pl.execute(pid, "rename_reference", {"device_id": K1, "new_designation": "Q1"},
                   override_justification="legacy plant numbering")
    assert r["ok"] and r["status"] == "committed"
    assert store.get_command(r["command_id"])["override_justification"] == "legacy plant numbering"
    assert [e["rule_id"] for e in r["overridden_errors"]] == ["naming.duplicate_designation"]


# ------------------------------------------------- #8 bounds


def test_n_terminals_is_bounded(rig):
    store, pl, pid = rig
    for n in (10 ** 9, -1, 65):
        r = pl.execute(pid, "create_device", {"diagram_id": "1", "qet_type": "x", "n_terminals": n})
        assert not r["ok"] and r["errors"][0]["code"] == "VALIDATION_ERROR"
    assert pl.execute(pid, "create_device", {"diagram_id": "1", "qet_type": "x", "n_terminals": 4})["ok"]


def test_oversized_body_is_refused_with_413(server):
    httpd, _ = server
    st, _, body = _raw(httpd, "POST", "/projects", headers={"Content-Length": str(30 * 1024 * 1024)})
    assert st == 413 and json.loads(body)["errors"][0]["code"] == "PAYLOAD_TOO_LARGE"


# ------------------------------------------------- #9 / #10 malformed requests


def test_malformed_requests_get_400_json(server):
    httpd, _ = server
    pid = _new_project(httpd)
    tool = f"/projects/{pid}/tools/get_device"
    cases = [
        _raw(httpd, "POST", "/projects", b"{bad"),
        _raw(httpd, "POST", "/projects", b"[1]"),
        _raw(httpd, "POST", tool, b"{}", headers={"Content-Length": "abc"}),
        _post(httpd, tool, {"params": "device_id"}),
        _post(httpd, f"/projects/{pid}/tools/run_drc", {"params": {"scope": "x"}}),
        _post(httpd, f"/projects/{pid}/tools/run_drc", {"params": {"scope": {"entity_ids": 5}}}),
        _post(httpd, f"/projects/{pid}/tools/add_text",
              {"params": {"diagram_id": "1", "x": 0, "y": 0, "text": "t"}, "intent_text": {"a": 1}}),
        _post(httpd, "/projects", {"new": {"title": "x"}, "title": {"a": 1}}),
        _post(httpd, "/projects", {"qet_xml": 5}),
    ]
    for st, _, body in cases:
        assert st == 400, (st, body)
        assert json.loads(body)["ok"] is False
    st, _, body = _post(httpd, f"/projects/{pid}/tools/get_project", {"params": None})
    assert st == 200 and json.loads(body)["ok"]


def test_unexpected_error_is_500_json_not_a_dropped_connection(server, monkeypatch):
    httpd, _ = server
    pid = _new_project(httpd)
    monkeypatch.setitem(handlers.QUERY_HANDLERS, "get_summary", lambda p, a: 1 / 0)
    st, _, body = _post(httpd, f"/projects/{pid}/tools/get_summary", {})
    assert st == 500 and json.loads(body)["errors"][0]["code"] == "INTERNAL"


# ------------------------------------------------- #11 handler bug -> rejected command


def test_handler_bug_gives_rejected_command_with_internal_code(rig, monkeypatch):
    store, pl, pid = rig

    def buggy(p, a):
        raise AttributeError("'str' object has no attribute 'get'")

    monkeypatch.setitem(handlers.MUTATION_HANDLERS, "add_text", buggy)
    head = store.get_head_revision_id(pid)
    r = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 0, "y": 0, "text": "t"})
    assert not r["ok"] and r["errors"][0]["code"] == "INTERNAL"
    assert store.get_command(r["command_id"])["status"] == "rejected"
    assert store.get_head_revision_id(pid) == head


# ------------------------------------------------- #12 print page


def test_print_page_unknown_folio_is_404(server):
    httpd, _ = server
    pid = _new_project(httpd)
    st, _, body = _raw(httpd, "GET", f"/projects/{pid}/print?diagram_id=nope")
    assert st == 404 and json.loads(body)["errors"][0]["code"] == "NOT_FOUND"


# ------------------------------------------------- #14 leftovers and status codes


def test_stale_commit_marks_the_revision_rejected(rig):
    store, pl, pid = rig
    d = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "D"}, dry_run=True)
    pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "E"})
    r = pl.commit_change(pid, d["command_id"])
    assert r["errors"][0]["code"] == "CONCURRENT_MODIFICATION"
    assert store.get_revision(d["pending_revision_id"])["status"] == "rejected"
    assert store.get_pending_revision_for_command(d["command_id"])["status"] == "rejected"


def test_purge_deletes_the_undo_stacks(rig):
    store, pl, pid = rig
    pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "x"})
    assert store.conn.execute("SELECT count(*) FROM project_nav WHERE project_id=?", (pid,)).fetchone()[0] == 1
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.conn.execute("SELECT count(*) FROM project_nav WHERE project_id=?", (pid,)).fetchone()[0] == 0


def test_http_status_codes(server):
    httpd, _ = server
    pid = _new_project(httpd)
    assert _post(httpd, "/projects/nope/tools/get_project", {})[0] == 404
    assert _post(httpd, "/projects/nope/tools/get_nav_state", {})[0] == 404
    assert _raw(httpd, "GET", "/projects/nope/history")[0] == 404
    assert _raw(httpd, "GET", "/projects/nope")[0] == 404
    assert _post(httpd, f"/projects/{pid}/tools/get_device", {"params": {"device_id": "nope"}})[0] == 404
    st, _, _ = _post(httpd, f"/projects/{pid}/tools/add_text",
                     {"params": {"diagram_id": "1", "x": 0, "y": 0, "text": "t"}, "based_on_revision": "rev_old"})
    assert st == 409
    assert _post(httpd, f"/projects/{pid}/tools/undo", {})[0] == 400  # nothing to undo is not "not found"
    assert _post(httpd, f"/projects/{pid}/tools/add_text", {"params": {"diagram_id": "1"}})[0] == 400


def test_docs_search_bad_limit(server):
    httpd, _ = server
    st, _, body = _raw(httpd, "GET", "/docs/search?q=folio&limit=abc")
    assert st == 200 and json.loads(body)["ok"]
