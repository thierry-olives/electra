import os

import pytest

from electra_backend.importer import import_qet_file
from electra_backend.pipeline import CommandPipeline
from electra_backend.store import Store

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "simple_motor_circuit.qet")


@pytest.fixture
def rig():
    store = Store(":memory:")
    project_id = import_qet_file(store, FIXTURE)
    pipeline = CommandPipeline(store)
    return store, pipeline, project_id


def _device_id(pipeline, project_id, ref):
    result = pipeline.execute(project_id, "find_device", {"reference_pattern": ref})
    assert result["ok"], result
    assert len(result["data"]) == 1
    return result["data"][0]["id"]


# ---- query tools --------------------------------------------------------


def test_get_project_reports_the_imported_state(rig):
    _, pipeline, project_id = rig
    result = pipeline.execute(project_id, "get_project", {})
    assert result["ok"]
    assert result["data"]["device_count"] == 4
    assert result["data"]["conductor_count"] == 3


def test_find_unconnected_terminals_matches_the_known_real_and_synthetic_count(rig):
    _, pipeline, project_id = rig
    result = pipeline.execute(project_id, "find_unconnected_terminals", {})
    assert result["ok"]
    assert len(result["data"]) == 5  # per the fixture's own design (see qet_parser tests)


def test_unknown_tool_is_a_validation_error_not_a_crash(rig):
    _, pipeline, project_id = rig
    result = pipeline.execute(project_id, "delete_the_internet", {})
    assert not result["ok"]
    assert result["errors"][0]["code"] == "VALIDATION_ERROR"


def test_missing_required_param_is_a_validation_error(rig):
    _, pipeline, project_id = rig
    result = pipeline.execute(project_id, "create_device", {"qet_type": "x"})  # missing diagram_id
    assert not result["ok"]
    assert result["errors"][0]["code"] == "VALIDATION_ERROR"
    assert result["command_id"] is None  # never even became a Command


def test_wrong_param_type_is_a_validation_error(rig):
    _, pipeline, project_id = rig
    result = pipeline.execute(project_id, "create_device", {"diagram_id": 12345, "qet_type": "x"})
    assert not result["ok"]
    assert result["errors"][0]["code"] == "VALIDATION_ERROR"


# ---- minor mutations: dry_run and auto-commit ----------------------------


def test_dry_run_does_not_commit_but_returns_a_proposal(rig):
    store, pipeline, project_id = rig
    head_before = store.get_head_revision_id(project_id)
    k1 = _device_id(pipeline, project_id, "K1")

    result = pipeline.execute(
        project_id,
        "create_device",
        {"diagram_id": store.load_project(project_id)._find_device_by_id(k1).diagram_id, "qet_type": "x", "n_terminals": 2},
        dry_run=True,
    )
    assert result["ok"]
    assert result["status"] == "proposed"
    assert result["revision_id"] is None
    assert store.get_head_revision_id(project_id) == head_before  # nothing committed

    # but the proposal can be committed later by command_id (S4.4)
    commit_result = pipeline.commit_change(project_id, result["command_id"])
    assert commit_result["ok"]
    assert store.get_head_revision_id(project_id) != head_before


def test_minor_mutation_auto_commits_when_no_drc_errors(rig):
    store, pipeline, project_id = rig
    head_before = store.get_head_revision_id(project_id)
    diagram_id = store.load_project(project_id).diagrams[0].id

    result = pipeline.execute(
        project_id, "create_device", {"diagram_id": diagram_id, "qet_type": "embed://x.elmt", "label": "K200"}
    )
    assert result["ok"]
    assert result["status"] == "committed"
    assert result["revision_id"] is not None
    assert store.get_head_revision_id(project_id) == result["revision_id"]
    assert store.get_head_revision_id(project_id) != head_before

    found = pipeline.execute(project_id, "find_device", {"reference_pattern": "K200"})
    assert len(found["data"]) == 1


# ---- structural invariants (qet_parser's own STRUCTURAL_CONFLICT) --------


def test_structural_conflict_is_rejected_with_no_revision(rig):
    store, pipeline, project_id = rig
    head_before = store.get_head_revision_id(project_id)
    q1 = _device_id(pipeline, project_id, "Q1")
    k1 = _device_id(pipeline, project_id, "K1")

    project = store.load_project(project_id)
    q1_terminal = next(t for t in project._find_device_by_id(q1).terminals if t.id == "1")  # already connected
    k1_terminal = next(t for t in project._find_device_by_id(k1).terminals if t.id == "6")

    result = pipeline.execute(
        project_id,
        "connect",
        {
            "terminal_a": {"device_id": q1, "terminal_id": q1_terminal.id},
            "terminal_b": {"device_id": k1, "terminal_id": k1_terminal.id},
        },
    )
    assert not result["ok"]
    assert result["errors"][0]["code"] == "STRUCTURAL_CONFLICT"
    assert store.get_head_revision_id(project_id) == head_before


# ---- major mutation: always pending_approval -----------------------------


def test_delete_device_is_always_major_even_as_dry_run(rig):
    store, pipeline, project_id = rig
    head_before = store.get_head_revision_id(project_id)
    m1 = _device_id(pipeline, project_id, "M1")

    result = pipeline.execute(project_id, "delete_device", {"device_id": m1, "cascade": True}, dry_run=True)
    assert result["ok"]
    assert result["status"] == "pending_approval"
    assert store.get_head_revision_id(project_id) == head_before

    commit_result = pipeline.commit_change(project_id, result["command_id"])
    assert commit_result["ok"]
    assert store.get_head_revision_id(project_id) != head_before

    gone = pipeline.execute(project_id, "find_device", {"reference_pattern": "M1"})
    assert gone["data"] == []


# ---- DRC blocking + override ----------------------------------------------


def test_drc_error_blocks_commit_unless_overridden(rig):
    store, pipeline, project_id = rig
    k1 = _device_id(pipeline, project_id, "K1")

    # renaming Q1 to K1 creates a duplicate designation -> DRC error
    q1 = _device_id(pipeline, project_id, "Q1")
    result = pipeline.execute(project_id, "rename_reference", {"device_id": q1, "new_designation": "K1"})
    assert result["ok"]
    assert result["status"] == "pending_approval"
    assert any(e["rule_id"] == "naming.duplicate_designation" for e in result["errors"])

    # overriding commits despite the DRC error (S5.3: override + justification)
    override_result = pipeline.execute(
        project_id,
        "rename_reference",
        {"device_id": q1, "new_designation": "K1"},
        override_justification="intentional duplicate for this test",
    )
    assert override_result["ok"]
    assert override_result["status"] == "committed"


# ---- concurrency (CONCURRENT_MODIFICATION) --------------------------------


def test_stale_based_on_revision_is_rejected(rig):
    store, pipeline, project_id = rig
    stale_revision = store.get_head_revision_id(project_id)
    diagram_id = store.load_project(project_id).diagrams[0].id

    # move the project forward
    pipeline.execute(project_id, "create_device", {"diagram_id": diagram_id, "qet_type": "x"})

    result = pipeline.execute(
        project_id,
        "create_device",
        {"diagram_id": diagram_id, "qet_type": "y"},
        based_on_revision=stale_revision,
    )
    assert not result["ok"]
    assert result["errors"][0]["code"] == "CONCURRENT_MODIFICATION"


# ---- rollback --------------------------------------------------------------


def test_rollback_restores_state_as_a_new_revision_keeping_history(rig):
    store, pipeline, project_id = rig
    rev_before_delete = store.get_head_revision_id(project_id)
    m1 = _device_id(pipeline, project_id, "M1")

    delete_result = pipeline.execute(project_id, "delete_device", {"device_id": m1, "cascade": True})
    assert delete_result["status"] == "pending_approval"
    commit = pipeline.commit_change(project_id, delete_result["command_id"])
    assert commit["ok"]
    rev_after_delete = store.get_head_revision_id(project_id)
    assert rev_after_delete != rev_before_delete

    assert pipeline.execute(project_id, "find_device", {"reference_pattern": "M1"})["data"] == []

    rollback_result = pipeline.rollback_change(project_id, rev_before_delete)
    assert rollback_result["ok"]
    rev_after_rollback = rollback_result["revision_id"]
    assert rev_after_rollback not in (rev_before_delete, rev_after_delete)  # new revision, not a rewrite

    assert len(pipeline.execute(project_id, "find_device", {"reference_pattern": "M1"})["data"]) == 1

    # history keeps every revision, including the ones that came "before"
    history = pipeline.get_change_history(project_id)["data"]["history"]
    revision_ids = {h["revision_id"] for h in history}
    assert {rev_after_delete, rev_after_rollback}.issubset(revision_ids)
