"""Lot 0 (E2 to E4) with the real store and pipeline: sealing, chaining, provenance, verification."""

import json
from pathlib import Path

import pytest

from electra_backend import integrity as I
from electra_backend import integrity_cli
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store
from qet_parser.native import new_project
from qet_parser.parser import parse_file

FIXTURE = Path(__file__).parent / "fixtures" / "simple_motor_circuit.qet"


@pytest.fixture
def rig():
    store = Store(":memory:")
    pipeline = CommandPipeline(store)
    pid = store.create_project("t", parse_file(FIXTURE))
    yield store, pipeline, pid
    store.close()


def _add(pl, pid, text, **kw):
    r = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": text}, **kw)
    assert r["ok"], r
    return r


def _codes(rep):
    return {p["code"] for p in rep["problems"]}


def _row(store, rid, cols):
    return store.conn.execute(f"SELECT {cols} FROM revisions WHERE id=?", (rid,)).fetchone()


def test_root_revision_of_a_new_project_is_sealed(rig):
    store, _, pid = rig
    head = store.get_head_revision_id(pid)
    rh, parent_hash, ruleset = _row(store, head, "revision_hash, parent_hash, ruleset_hash")
    assert rh.startswith("sha256:") and parent_hash is None and ruleset.startswith("sha256:")
    assert I.verify_project(store.conn, pid)["ok"]


def test_committed_revisions_are_sealed_chained_and_verify(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    first = store.get_head_revision_id(pid)
    _add(pl, pid, "BBB")
    head = store.get_head_revision_id(pid)
    header = json.loads(_row(store, head, "seal_json")[0])
    assert header["parent_hash"] == _row(store, first, "revision_hash")[0]
    assert header["drc"]["ruleset_version"] and header["drc"]["engine_version"]
    rep = I.verify_project(store.conn, pid)
    assert rep["ok"] and rep["checked"] == 3 and not rep["warnings"], rep
    assert I.verify_chain(store.conn, head)["checked"] == 3


def test_intent_and_user_are_not_in_clear_in_the_seal(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA", intent_text="secret intent", actor={"kind": "user", "session_id": None,
                                                             "on_behalf_of_user": "jane@example.com"})
    head = store.get_head_revision_id(pid)
    seal, pub = _row(store, head, "seal_json, command_public_json")
    assert "jane@example.com" not in seal + pub and "secret intent" not in pub
    p = json.loads(pub)
    assert p["actor_ref"].startswith("act_") and p["intent_commitment"].startswith("hmac-sha256:")
    assert I.actor_ref(store.conn, "Jane@Example.com ") == p["actor_ref"]  # same person, same pseudonym


def test_altered_snapshot_is_detected(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    head = store.get_head_revision_id(pid)
    store.conn.execute("UPDATE revisions SET snapshot_qet=replace(snapshot_qet,'AAA','ZZZ') WHERE id=?", (head,))
    store.conn.commit()
    assert "STATE_ALTERED" in _codes(I.verify_project(store.conn, pid))
    assert I.verify_project(store.conn, pid, deep=False)["ok"]  # shallow = seals and columns only


def test_altered_diff_drc_and_columns_are_detected(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    head = store.get_head_revision_id(pid)
    store.conn.execute("UPDATE revisions SET diff_json=replace(diff_json,'AAA','ZZZ'), drc_result_json='[{}]', "
                       "state_root='sha256:00' WHERE id=?", (head,))
    store.conn.commit()
    assert {"DIFF_ALTERED", "DRC_ALTERED", "COLUMN_ALTERED"} <= _codes(I.verify_project(store.conn, pid))


def test_altered_command_row_is_reported(rig):
    store, pl, pid = rig
    r = _add(pl, pid, "AAA")
    store.conn.execute("UPDATE commands SET params_json='{}' WHERE id=?", (r["command_id"],))
    store.conn.commit()
    rep = I.verify_project(store.conn, pid)
    assert rep["ok"] and {w["code"] for w in rep["warnings"]} == {"COMMAND_DRIFT"}


def test_forged_reseal_breaks_the_child_link(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    first = store.get_head_revision_id(pid)
    _add(pl, pid, "BBB")
    # a "clean" forgery: A is changed then resealed consistently
    store.conn.execute("UPDATE revisions SET snapshot_qet=replace(snapshot_qet,'AAA','ZZZ'), "
                       "revision_hash=NULL, seal_json=NULL WHERE id=?", (first,))
    I.seal_revision(store.conn, first)
    store.conn.commit()
    assert "BROKEN_LINK" in _codes(I.verify_project(store.conn, pid))


def test_deleted_parent_is_detected(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    first = store.get_head_revision_id(pid)
    _add(pl, pid, "BBB")
    store.conn.execute("DELETE FROM revisions WHERE id=?", (first,))
    store.conn.commit()
    assert "MISSING_PARENT" in _codes(I.verify_project(store.conn, pid))


def test_proposal_is_sealed_only_when_committed(rig):
    store, pl, pid = rig
    a = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "PPP"}, dry_run=True)
    pending = a["pending_revision_id"]
    assert _row(store, pending, "revision_hash")[0] is None
    assert pl.commit_change(pid, a["command_id"])["ok"]
    rh, parent_hash, parent_id = _row(store, pending, "revision_hash, parent_hash, parent_revision_id")
    assert rh and parent_hash == _row(store, parent_id, "revision_hash")[0]
    assert I.verify_project(store.conn, pid)["ok"]


def test_rejected_proposal_stays_out_of_the_chain(rig):
    store, pl, pid = rig
    a = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "PPP"}, dry_run=True)
    assert pl.reject_change(pid, a["command_id"])["ok"]
    assert _row(store, a["pending_revision_id"], "revision_hash")[0] is None
    with pytest.raises(I.IntegrityError):
        I.seal_revision(store.conn, a["pending_revision_id"])
    assert I.verify_project(store.conn, pid)["ok"]


def test_undo_redo_revisions_are_sealed(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    assert pl.undo(pid)["ok"] and pl.redo(pid)["ok"]
    rep = I.verify_project(store.conn, pid)
    assert rep["ok"] and rep["checked"] == 4, rep


def test_sealing_failure_rejects_the_commit(rig, monkeypatch):
    store, pl, pid = rig
    head = store.get_head_revision_id(pid)

    def boom(*args, **kwargs):
        raise I.IntegrityError("test")

    monkeypatch.setattr(I, "seal_revision", boom)
    r = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "XXX"})
    assert not r["ok"]
    assert store.get_head_revision_id(pid) == head
    assert store.get_command(r["command_id"])["status"] == "rejected"
    assert store.conn.execute("SELECT COUNT(*) FROM revisions WHERE project_id=?", (pid,)).fetchone()[0] == 1


def test_sealing_failure_on_approval_keeps_the_proposal_pending(rig, monkeypatch):
    store, pl, pid = rig
    head = store.get_head_revision_id(pid)
    a = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "PPP"}, dry_run=True)

    def boom(*args, **kwargs):
        raise I.IntegrityError("test")

    monkeypatch.setattr(I, "seal_revision", boom)
    r = pl.commit_change(pid, a["command_id"])
    assert not r["ok"] and r["errors"][0]["code"] == "INTERNAL"
    assert store.get_head_revision_id(pid) == head
    assert _row(store, a["pending_revision_id"], "status")[0] == "proposed"


def test_provenance_is_bound_to_the_command(rig):
    store, pl, pid = rig
    with I.provenance(source="assistant", backend="OfflinePlanner", model=None):
        _add(pl, pid, "QQQ")
    _add(pl, pid, "HUMAN")  # outside the context: no provenance = a person through the interface
    rows = store.conn.execute("SELECT command_public_json FROM revisions WHERE project_id=? AND command_id IS NOT "
                              "NULL ORDER BY created_at", (pid,)).fetchall()
    provs = [json.loads(r[0])["provenance"] for r in rows]
    assert provs == [{"source": "assistant", "backend": "OfflinePlanner"}, None]
    assert I.verify_project(store.conn, pid)["ok"]


def test_proposal_keeps_its_provenance_when_applied_later(rig):
    store, pl, pid = rig
    with I.provenance(source="assistant", backend="ClaudeBackend", model="m"):
        a = pl.execute(pid, "add_text", {"diagram_id": "1", "x": 1, "y": 1, "text": "PPP"}, dry_run=True)
    assert pl.commit_change(pid, a["command_id"])["ok"]
    pub = json.loads(_row(store, a["pending_revision_id"], "command_public_json")[0])
    assert pub["provenance"]["backend"] == "ClaudeBackend"


def test_command_attached_to_the_root_is_resealed():
    store = Store(":memory:")
    pid = store.create_project("p", new_project("p"))
    head = store.get_head_revision_id(pid)
    before = _row(store, head, "revision_hash")[0]
    with I.provenance(source="assistant", backend="OfflinePlanner"):
        cmd = store.insert_command(pid, {"kind": "agent", "session_id": "s", "on_behalf_of_user": None}, "crée p",
                                   "create_project", {"title": "p"}, None, status="committed")
        store.attach_command_to_revision(head, cmd)
    after, cmd_hash = _row(store, head, "revision_hash, command_hash")
    assert after != before and cmd_hash
    assert I.verify_project(store.conn, pid)["ok"]


def test_assistant_turn_records_the_offline_planner():
    from electra_backend.assistant.agent import Assistant

    store = Store(":memory:")
    a = Assistant(store, CommandPipeline(store))
    sid = a.open_session(None, "u@example.com")["id"]
    a.send(sid, "Crée le projet « Armoire A »")
    pid = store.list_projects()[0]["id"]
    rep = I.verify_project(store.conn, pid)
    assert rep["ok"], rep
    pub = json.loads(_row(store, store.get_head_revision_id(pid), "command_public_json")[0])
    assert pub["provenance"]["backend"] == "OfflinePlanner" and pub["provenance"]["planner_version"]
    assert pub["actor_kind"] == "agent" and pub["actor_ref"].startswith("act_")


def test_purge_removes_the_salts(rig):
    store, pl, pid = rig
    r = _add(pl, pid, "AAA", intent_text="why")
    store.archive_project(pid)
    store.purge_project(pid)
    assert store.conn.execute("SELECT COUNT(*) FROM integrity_command_secrets WHERE command_id=?",
                              (r["command_id"],)).fetchone()[0] == 0


def test_backfill_of_a_pre_lot0_database(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    _add(pl, pid, "BBB")
    store.conn.execute("UPDATE revisions SET revision_hash=NULL, seal_json=NULL, parent_hash=NULL, "
                       "command_public_json=NULL WHERE project_id=?", (pid,))
    store.conn.commit()
    assert "UNSEALED" in _codes(I.verify_project(store.conn, pid))
    assert I.seal_all(store.conn, pid) == 3
    rep = I.verify_project(store.conn, pid)
    assert rep["ok"], rep["problems"]
    assert rep["backfilled"] == rep["checked"] == 3
    assert json.loads(_row(store, store.get_head_revision_id(pid), "seal_json")[0])["drc"]["ruleset_hash"] is None


def test_first_commit_after_upgrade_backfills_the_ancestors(rig):
    store, pl, pid = rig
    _add(pl, pid, "AAA")
    store.conn.execute("UPDATE revisions SET revision_hash=NULL, seal_json=NULL WHERE project_id=?", (pid,))
    store.conn.commit()
    _add(pl, pid, "BBB")
    rep = I.verify_project(store.conn, pid)
    assert rep["ok"] and rep["backfilled"] == 2 and rep["checked"] == 3, rep


def test_fingerprint_and_entity_proof(rig):
    store, pl, pid = rig
    head = store.get_head_revision_id(pid)
    key = next(k for k in I.snapshot_entities(_row(store, head, "snapshot_qet")[0]) if "/element[" in k)
    fp = I.get_fingerprint(store.conn, head, key)
    assert I.verify_merkle_proof(key, fp["entity"]["hash"], fp["entity"]["proof"], fp["state_root"])


def test_cli_backfill_and_verify(tmp_path, capsys):
    db = str(tmp_path / "e.sqlite")
    store = Store(db)
    pl = CommandPipeline(store)
    pid = store.create_project("t", parse_file(FIXTURE))
    _add(pl, pid, "AAA", actor={"kind": "user", "session_id": None, "on_behalf_of_user": "u@example.com"})
    store.conn.execute("UPDATE revisions SET revision_hash=NULL, seal_json=NULL")
    store.conn.commit()
    store.close()
    assert integrity_cli.main(["--db", db, "verify", "--project", pid]) == 1
    assert integrity_cli.main(["--db", db, "backfill"]) == 0
    assert integrity_cli.main(["--db", db, "verify", "--project", pid]) == 0
    assert integrity_cli.main(["--db", db, "verify", "--project", "nope"]) == 2
    assert (tmp_path / "electra-integrity.key").exists()
    capsys.readouterr()
