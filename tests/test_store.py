import os
import tempfile

from qet_parser.model import Diagram, Project

from electra_backend.store import Store


def _tiny_project(title="t"):
    return Project(title=title, diagrams=[Diagram(id="d1", title="Folio 1", order="1")])


def test_create_project_seeds_revision_zero():
    store = Store(":memory:")
    project_id = store.create_project("demo", _tiny_project())
    head = store.get_head_revision_id(project_id)
    assert head is not None

    loaded = store.load_project(project_id)
    assert loaded.title == "t"
    store.close()


def test_persistence_survives_reconnect_via_file_db():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = os.path.join(tmp, "electra.sqlite")

        store1 = Store(db_path)
        project_id = store1.create_project("demo", _tiny_project())
        head1 = store1.get_head_revision_id(project_id)
        store1.close()

        store2 = Store(db_path)
        assert store2.get_head_revision_id(project_id) == head1
        assert store2.load_project(project_id).title == "t"
        store2.close()


def test_get_change_history_orders_newest_first_and_includes_status():
    store = Store(":memory:")
    project_id = store.create_project("demo", _tiny_project())
    rev0 = store.get_head_revision_id(project_id)

    project = store.load_project(project_id)
    rev1 = store.insert_revision(
        project_id, rev0, None, diff=[{"op": "noop"}], drc_result=[], project_after=project
    )

    history = store.get_change_history(project_id)
    assert [h["revision_id"] for h in history] == [rev1, rev0]
    assert all(h["status"] == "committed" for h in history)
    store.close()
