"""SQLite-backed persistence for Project/Command/Revision.

This is the piece qet_parser.Project alone does not have: real
storage, and an append-only history a process restart survives. Model
choice: each committed Revision stores a full `.qet` snapshot (via
qet_parser's own parser/exporter, already validated against real
files -- see electra-qet-parser's README) rather than a generic
before/after diff engine. Trade-off, made explicitly rather than by
accident:

  + Reusing parse/export means "restore state as of revision N" and
    "export a specific revision" (S3.3's "every regenerated .qet export
    is rendered from a specific revision") are both just
    `qet_parser.parser.parse_string(snapshot)` -- no separate replay
    logic to get right.
  + rollback_change becomes "commit a new Revision whose snapshot is
    the target's" -- trivially satisfies "never deletes history,
    commits the inverse as a new Revision" (S3.4) without a real
    inverse-diff engine.
  - Command.diff (S3.3) is a human/audit-readable summary computed by
    the pipeline from before/after state, not a mechanically-applied
    diff -- fine for the MVP's audit trail, but a generic patch/replay
    engine is a real gap before this could support very large projects
    or fine-grained concurrent edits (noted in README as a next step
    for whoever owns real Postgres persistence).
"""

from __future__ import annotations

import functools
import json
import sqlite3
import threading
import time
import uuid
from typing import Optional

from qet_parser.exporter import to_string
from qet_parser.model import Project
from qet_parser.parser import parse_string

from . import errors as E
from . import integrity  # lot 0: fingerprints and chained revisions
from . import annotations  # annotations on any object (annotations.py)
from . import admin  # EtapX Admin: environments, users, roles, audit (admin.py)
from . import model  # the model: business objects, relations, journal (model.py)
from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    head_revision_id TEXT
);

CREATE TABLE IF NOT EXISTS commands (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    actor_json TEXT NOT NULL,
    intent_text TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    params_json TEXT NOT NULL,
    based_on_revision TEXT,
    status TEXT NOT NULL,
    override_justification TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS project_nav (
    project_id TEXT PRIMARY KEY,
    undo_json TEXT NOT NULL,
    redo_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS revisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    parent_revision_id TEXT,
    command_id TEXT,
    diff_json TEXT NOT NULL,
    drc_result_json TEXT NOT NULL,
    snapshot_qet TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at REAL NOT NULL
);

-- Agent 6: AI assistant conversations. Stored for traceability: what the
-- user asked, which tools the assistant called with which parameters,
-- and what it answered sit next to the Commands/Revisions they produced.
CREATE TABLE IF NOT EXISTS assistant_sessions (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    user TEXT,
    backend TEXT NOT NULL,
    created_at REAL NOT NULL
);

-- v0.3.4: files attached to assistant messages (bytes + extracted text)
CREATE TABLE IF NOT EXISTS assistant_attachments (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    name TEXT NOT NULL,
    mime TEXT NOT NULL,
    kind TEXT NOT NULL,
    size INTEGER NOT NULL,
    data BLOB NOT NULL,
    text TEXT,
    created_at REAL NOT NULL
);

-- EtapX Catalog: the user's function library, shared by every project of this
-- database (not tied to a project). kind "variant" = a generator recipe with
-- its own name / defaults; kind "fragment" = a schematic saved from a selection
-- (electra-fragment/1 JSON, symbol definitions included).
CREATE TABLE IF NOT EXISTS library_functions (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    family TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    iec_class TEXT NOT NULL DEFAULT '',
    reference_id TEXT,
    recipe TEXT,
    params_json TEXT,
    fragment_json TEXT,
    source TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

-- EtapX 3DInsight: 3D layout models (.glb, kept as is) and their summary
-- (insight3d.summarize); shared by every project of this database.
CREATE TABLE IF NOT EXISTS insight_models (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    size INTEGER NOT NULL,
    data BLOB NOT NULL,
    summary_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    project_id TEXT,
    views_json TEXT NOT NULL DEFAULT '[]',
    links_json TEXT NOT NULL DEFAULT '[]'
);
-- the .glb files themselves, apart: kept in insight_models.data, a model's bytes (up to hundreds of MB)
-- sat before its other columns, so reading any of them (project_id, views, links, summary...) walked
-- through the whole file -- seconds per query, under the store's single lock. insight_models.data
-- stays (NOT NULL) and holds an empty blob.
CREATE TABLE IF NOT EXISTS insight_model_data (
    model_id TEXT PRIMARY KEY,
    data BLOB NOT NULL
);
-- a model's summary_json can weigh tens of MB and sits before project_id / views_json / links_json:
-- "did any model change" (annotations._alias_signature) is answered by this counter, kept by the
-- triggers below, instead of a scan of every model's row
CREATE TABLE IF NOT EXISTS insight_models_version (id INTEGER PRIMARY KEY CHECK (id = 1), n INTEGER NOT NULL);
INSERT OR IGNORE INTO insight_models_version (id, n) VALUES (1, 0);
CREATE TRIGGER IF NOT EXISTS insight_models_v_ins AFTER INSERT ON insight_models
    BEGIN UPDATE insight_models_version SET n = n + 1 WHERE id = 1; END;
CREATE TRIGGER IF NOT EXISTS insight_models_v_upd AFTER UPDATE ON insight_models
    BEGIN UPDATE insight_models_version SET n = n + 1 WHERE id = 1; END;
CREATE TRIGGER IF NOT EXISTS insight_models_v_del AFTER DELETE ON insight_models
    BEGIN UPDATE insight_models_version SET n = n + 1 WHERE id = 1; END;

-- EtapX Manage: project management data (manage.py), next to the electrical model
CREATE TABLE IF NOT EXISTS project_meta (
    project_id TEXT PRIMARY KEY,
    data_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);
-- tasks, milestones and deliverables of a project (kind = task | milestone | deliverable)
CREATE TABLE IF NOT EXISTS manage_items (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    data_json TEXT NOT NULL,
    position REAL NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS manage_items_project ON manage_items(project_id, kind);
-- the revisions and commands of one project (dashboard, history, versions): without them every lookup
-- reads the whole table
CREATE INDEX IF NOT EXISTS revisions_project ON revisions(project_id, created_at);
CREATE INDEX IF NOT EXISTS commands_project ON commands(project_id, created_at);
-- project documents (specification, client brief...): any file, kept with the project;
-- text = what the assistant can read of it (docx / xlsx / text), NULL for pdf / images / others
CREATE TABLE IF NOT EXISTS project_files (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    mime TEXT NOT NULL,
    kind TEXT NOT NULL,
    size INTEGER NOT NULL,
    data BLOB NOT NULL,
    text TEXT,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS project_files_project ON project_files(project_id);

-- EtapX Catalog: equipment catalog (equipment.py), the domain model's Part, shared by every project
CREATE TABLE IF NOT EXISTS parts (
    id TEXT PRIMARY KEY,
    key TEXT NOT NULL UNIQUE,
    class_id TEXT NOT NULL,
    manufacturer TEXT NOT NULL,
    data_json TEXT NOT NULL,
    search TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS parts_class ON parts(class_id);
-- readable names for imported codes (e.g. ETIM EF / EC / EV codes)
CREATE TABLE IF NOT EXISTS part_labels (
    code TEXT PRIMARY KEY,
    label TEXT NOT NULL
);

-- EtapX Model: installations ("=", kind plant) and locations ("+", kind location,
-- inside installation `plant`) declared for a project, with a label, a description and an
-- optional 3D scene (an EtapX 3DInsight model, .glb). The codes the elements and folios
-- actually carry stay in the electrical model; this table adds what the model has no
-- place for, and lets an installation / location exist before any element uses it.
CREATE TABLE IF NOT EXISTS fl_nodes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    plant TEXT NOT NULL DEFAULT '',
    code TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    model_id TEXT,
    scene_node TEXT NOT NULL DEFAULT '',
    origin TEXT NOT NULL DEFAULT '',
    reference_id TEXT NOT NULL DEFAULT '',
    proposal_json TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS fl_nodes_key ON fl_nodes(project_id, kind, plant, code);

CREATE TABLE IF NOT EXISTS library_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assistant_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content_json TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _locked(method):
    """Serializes every Store method behind one lock. Needed because
    api.py's ThreadingHTTPServer hands each request its own thread, all
    sharing one Store/sqlite3 connection (check_same_thread=False)."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


class Store:
    """Fine at this demo's scale; a real deployment would use a
    connection pool (or Postgres, per the domain model doc's own
    persistence sketch) instead of one lock around a single sqlite3
    connection."""

    def __init__(self, path: str = ":memory:"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self.conn.executescript(SCHEMA)
            # v0.2: recycle bin -- migrate databases created before it existed
            cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(projects)")}
            if "archived_at" not in cols:
                self.conn.execute("ALTER TABLE projects ADD COLUMN archived_at REAL")
            # EtapX 3DInsight: a 3D model can be associated with a project
            im_cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(insight_models)")}
            if "project_id" not in im_cols:
                self.conn.execute("ALTER TABLE insight_models ADD COLUMN project_id TEXT")
            if "views_json" not in im_cols:  # viewpoints / guided tour of a model
                self.conn.execute("ALTER TABLE insight_models ADD COLUMN views_json TEXT NOT NULL DEFAULT '[]'")
            fl_cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(fl_nodes)")}
            if "scene_node" not in fl_cols:  # the object of the project's 3D scene showing it
                self.conn.execute("ALTER TABLE fl_nodes ADD COLUMN scene_node TEXT NOT NULL DEFAULT ''")
            # functions identified from the 3D scene: "reference" (a function of the catalogue, taken as
            # is) or "project" (specific to the project), the reference function and the proposal kept
            for col in ("origin", "reference_id", "proposal_json"):
                if col not in fl_cols:
                    self.conn.execute(f"ALTER TABLE fl_nodes ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
            if "source" not in fl_cols:  # how the record was made: scene3d | manual | assistant ("" = before 2026-11-10)
                self.conn.execute("ALTER TABLE fl_nodes ADD COLUMN source TEXT NOT NULL DEFAULT ''")
            # IEC 81346: a location (+) does not belong to a function (=): records made when locations were
            # filed under an installation become plain locations (same code in several functions: merged)
            for r in self.conn.execute("SELECT * FROM fl_nodes WHERE kind='location' AND plant<>'' ORDER BY created_at").fetchall():
                self._move_fl_location(dict(r), "", r["code"])
            if "links_json" not in im_cols:  # objects of a model linked to another (detailed) model
                self.conn.execute("ALTER TABLE insight_models ADD COLUMN links_json TEXT NOT NULL DEFAULT '[]'")
            self._move_model_files()
            self._move_model_summaries()
            # EtapX Manage: where a project document comes from -- raw_3d / raw_schematic / raw_other (the content
            # of an engineering project) or attached (any other file joined to the project: the documents before)
            pf_cols = {r["name"] for r in self.conn.execute("PRAGMA table_info(project_files)")}
            if "source" not in pf_cols:
                self.conn.execute("ALTER TABLE project_files ADD COLUMN source TEXT NOT NULL DEFAULT 'attached'")
            # a raw 3D file (.glb) of EtapX Manage is also a model of EtapX 3DInsight: the model it became (or matched),
            # NULL = not handled yet, "" = none (not a readable GLB, or its model was deleted in 3DInsight: not again)
            if "model_id" not in pf_cols:
                self.conn.execute("ALTER TABLE project_files ADD COLUMN model_id TEXT")
            # these columns come after the file itself in each row: an index answers "which raw 3D files are not
            # handled yet" without reading the files
            self.conn.execute("CREATE INDEX IF NOT EXISTS project_files_raw3d ON project_files(source, model_id, project_id)")
            # every model of a project: its file kept once, in EtapX Manage (raw 3D data of the project)
            self._glb_once()
            integrity.ensure_schema(self.conn)  # lot 0: seal columns on revisions + 2 tables
            annotations.ensure_schema(self.conn)  # annotations on any object + their history + object links
            admin.ensure_schema(self.conn)  # EtapX Admin: customer environments, users, memberships, audit
            model.ensure_schema(self.conn)  # the model (lot 1): its functions / locations come from fl_nodes
            self.conn.commit()

    def _move_model_files(self) -> None:
        """Databases made before insight_model_data: each model's file moves there, one model at a time
        (the pages freed by one are reused by the next: the file grows by one model at most)."""
        # length() of a BLOB is read from the record header: this does not read the files themselves
        ids = [r[0] for r in self.conn.execute("SELECT id FROM insight_models WHERE length(data) > 0")]
        for mid in ids:
            self.conn.execute("INSERT OR REPLACE INTO insight_model_data(model_id, data) "
                              "SELECT id, data FROM insight_models WHERE id=?", (mid,))
            self.conn.execute("UPDATE insight_models SET data=X'' WHERE id=?", (mid,))
            self.conn.commit()

    @staticmethod
    def _model_brief(summary: dict) -> dict:
        """The figures a list of models shows (insight_models.brief_json), out of a full summary."""
        return {"counts": summary.get("counts"), "size": summary.get("size"),
                "unsupported": summary.get("unsupported") or [], "animations": len(summary.get("animations") or [])}

    def _move_model_summaries(self) -> None:
        """A model's summary (every node of the scene: up to tens of MB) moves to insight_model_summary;
        insight_models keeps its key figures (brief_json) and an empty summary_json, so listing the
        models -- and reading project_id / views / links, stored after it -- no longer reads them all."""
        self.conn.execute("CREATE TABLE IF NOT EXISTS insight_model_summary (model_id TEXT PRIMARY KEY, summary_json TEXT NOT NULL)")
        if "brief_json" not in {r["name"] for r in self.conn.execute("PRAGMA table_info(insight_models)")}:
            self.conn.execute("ALTER TABLE insight_models ADD COLUMN brief_json TEXT NOT NULL DEFAULT '{}'")
        ids = [r[0] for r in self.conn.execute(
            "SELECT id FROM insight_models WHERE id NOT IN (SELECT model_id FROM insight_model_summary)")]
        for mid in ids:  # one model at a time: pages freed by one are reused by the next
            raw = self.conn.execute("SELECT summary_json FROM insight_models WHERE id=?", (mid,)).fetchone()[0]
            try:
                brief = self._model_brief(json.loads(raw or "{}"))
            except ValueError:
                brief = self._model_brief({})
            self.conn.execute("INSERT INTO insight_model_summary(model_id, summary_json) VALUES (?,?)", (mid, raw or "{}"))
            self.conn.execute("UPDATE insight_models SET summary_json='{}', brief_json=? WHERE id=?", (json.dumps(brief), mid))
            self.conn.commit()

    def close(self):
        self.conn.close()

    # ---- projects -----------------------------------------------------

    @_locked
    def create_project(self, title: str, initial_project: Project) -> str:
        project_id = _new_id("proj")
        rev_id = _new_id("rev")
        snapshot = to_string(initial_project)
        now = time.time()
        try:
            self.conn.execute(
                "INSERT INTO revisions(id, project_id, parent_revision_id, command_id, "
                "diff_json, drc_result_json, snapshot_qet, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (rev_id, project_id, None, None, "[]", "[]", snapshot, "committed", now),
            )
            self.conn.execute(
                "INSERT INTO projects(id, title, head_revision_id) VALUES (?,?,?)",
                (project_id, title, rev_id),
            )
            integrity.seal_revision(self.conn, rev_id)  # lot 0: root of the chain
            self.conn.commit()
        except integrity.IntegrityError as exc:
            self.conn.rollback()
            raise ApiError(E.INTERNAL, f"integrity seal failed: {exc}") from exc
        except Exception:
            self.conn.rollback()
            raise
        return project_id

    @_locked
    def get_head_revision_id(self, project_id: str) -> str:
        row = self.conn.execute(
            "SELECT head_revision_id FROM projects WHERE id=?", (project_id,)
        ).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
        return row["head_revision_id"]

    @_locked
    def load_project(self, project_id: str, revision_id: Optional[str] = None) -> Project:
        rev_id = revision_id
        if rev_id is None:
            row = self.conn.execute(
                "SELECT head_revision_id FROM projects WHERE id=?", (project_id,)
            ).fetchone()
            if row is None:
                raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
            rev_id = row["head_revision_id"]
        row = self.conn.execute(
            "SELECT snapshot_qet, project_id FROM revisions WHERE id=?", (rev_id,)
        ).fetchone()
        if row is None or row["project_id"] != project_id:
            raise ApiError(E.NOT_FOUND, f"no such revision: {rev_id} for project {project_id}")
        return parse_string(row["snapshot_qet"])

    @_locked
    def list_projects(self, include_archived: bool = False, include_manage: bool = False) -> list:
        """Active projects (newest first); include_archived adds the ones
        in the recycle bin, flagged by a non-null archived_at. The management-only
        projects of EtapX Manage (type "manage": no schematic) are left out unless
        include_manage -- EtapX Schematic never shows them."""
        import json as _json

        where = "" if include_archived else " WHERE archived_at IS NULL"
        rows = self.conn.execute(
            "SELECT id, title, head_revision_id, archived_at FROM projects" + where + " ORDER BY rowid DESC"
        ).fetchall()
        metas = {}
        for pid_, data in self.conn.execute("SELECT project_id, data_json FROM project_meta").fetchall():
            try:
                metas[pid_] = _json.loads(data or "{}")
            except ValueError:
                metas[pid_] = {}
        if not include_manage:
            rows = [r for r in rows if metas.get(r["id"], {}).get("type") != "manage"]
        out = []
        for row in rows:
            d, m = dict(row), metas.get(row["id"], {})
            # project tree (set in EtapX Manage): EtapX Schematic nests its projects with it
            d["parent_id"] = m.get("parent_id") or ""
            d["order"] = m.get("order") if isinstance(m.get("order"), (int, float)) else None
            out.append(d)
        return out

    def _require_project(self, project_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
        return dict(row)

    @_locked
    def rename_project(self, project_id: str, title: str) -> None:
        self._require_project(project_id)
        if not title.strip():
            raise ApiError(E.VALIDATION_ERROR, "title must not be empty")
        self.conn.execute("UPDATE projects SET title=? WHERE id=?", (title.strip(), project_id))
        self.conn.commit()

    @_locked
    def archive_project(self, project_id: str) -> None:
        """"Delete" = move to the recycle bin. Nothing is lost: every
        revision stays, restore_project() brings it back."""
        self._require_project(project_id)
        self.conn.execute("UPDATE projects SET archived_at=? WHERE id=?", (time.time(), project_id))
        self.conn.commit()

    @_locked
    def restore_project(self, project_id: str) -> None:
        self._require_project(project_id)
        self.conn.execute("UPDATE projects SET archived_at=NULL WHERE id=?", (project_id,))
        self.conn.commit()

    @_locked
    def purge_project(self, project_id: str) -> None:
        """Permanent deletion -- only from the recycle bin, never directly."""
        row = self._require_project(project_id)
        if row.get("archived_at") is None:
            raise ApiError(E.APPROVAL_REQUIRED, "move the project to the recycle bin first")
        integrity.purge_project(self.conn, project_id)  # lot 0: salts and provenance follow the commands
        annotations.purge_project(self.conn, project_id)
        admin.purge_project(self.conn, project_id)
        model.purge_project(self.conn, project_id)
        self.conn.execute("DELETE FROM revisions WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM commands WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM project_nav WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM projects WHERE id=?", (project_id,))
        # the models whose file is a document of the project go with it; the others (none since the files are kept
        # in EtapX Manage) stay, without a project
        for r in self.conn.execute("SELECT model_id FROM project_files WHERE source='raw_3d' AND project_id=? AND model_id<>''",
                                   (project_id,)).fetchall():
            try:
                self._delete_model_rows(r["model_id"])
            except ApiError:
                pass  # already gone
        self.conn.execute("UPDATE insight_models SET project_id=NULL WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM project_meta WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM manage_items WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM project_files WHERE project_id=?", (project_id,))
        self.conn.execute("DELETE FROM fl_nodes WHERE project_id=?", (project_id,))
        self.conn.commit()

    @_locked
    def project_title(self, project_id: str) -> str:
        row = self.conn.execute(
            "SELECT title FROM projects WHERE id=?", (project_id,)
        ).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
        return row["title"]

    # ---- commands / revisions -----------------------------------------

    @_locked
    def insert_command(
        self,
        project_id: str,
        actor: dict,
        intent_text: str,
        tool_name: str,
        params: dict,
        based_on_revision: Optional[str],
        status: str,
        override_justification: Optional[str] = None,
    ) -> str:
        cmd_id = _new_id("cmd")
        self.conn.execute(
            "INSERT INTO commands(id, project_id, actor_json, intent_text, tool_name, "
            "params_json, based_on_revision, status, override_justification, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                cmd_id,
                project_id,
                json.dumps(actor),
                intent_text,
                tool_name,
                json.dumps(params),
                based_on_revision,
                status,
                override_justification,
                time.time(),
            ),
        )
        self.conn.commit()
        return cmd_id

    @_locked
    def update_command_status(self, command_id: str, status: str) -> None:
        self.conn.execute("UPDATE commands SET status=? WHERE id=?", (status, command_id))
        self.conn.commit()

    @_locked
    def get_command(self, command_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM commands WHERE id=?", (command_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such command: {command_id}")
        return dict(row)

    @_locked
    def insert_revision(
        self,
        project_id: str,
        parent_revision_id: Optional[str],
        command_id: Optional[str],
        diff: list,
        drc_result: list,
        project_after: Project,
        status: str = "committed",
        set_as_head: bool = True,
        nav: str = "push",
    ) -> str:
        """nav (only when set_as_head): "push" = a normal new state (the
        previous head goes on the undo stack, redo is cleared); "undo" /
        "redo" = moving along the stacks (see undo_target/redo_target)."""
        rev_id = _new_id("rev")
        prev_head = self._head(project_id) if set_as_head else None
        if set_as_head and prev_head != parent_revision_id:
            # compare-and-set under the lock: another request moved the head
            # since this change was computed -- never overwrite its work
            raise ApiError(E.CONCURRENT_MODIFICATION,
                           f"project has moved on to {prev_head} since this change was computed "
                           f"against {parent_revision_id}; re-run the command")
        snapshot = to_string(project_after)  # may raise: nothing written yet
        try:
            if set_as_head:
                self._materialize_nav(project_id)
            self.conn.execute(
                "INSERT INTO revisions(id, project_id, parent_revision_id, command_id, "
                "diff_json, drc_result_json, snapshot_qet, status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    rev_id,
                    project_id,
                    parent_revision_id,
                    command_id,
                    json.dumps(diff),
                    json.dumps(drc_result),
                    snapshot,
                    status,
                    time.time(),
                ),
            )
            integrity.capture_provenance(self.conn, command_id)  # lot 0: AI provenance bound to the command
            if status == "committed":
                integrity.seal_revision(self.conn, rev_id)  # lot 0: fails closed (rollback below)
            if set_as_head:
                self.conn.execute(
                    "UPDATE projects SET head_revision_id=? WHERE id=?", (rev_id, project_id)
                )
                self._record_nav(project_id, prev_head, nav)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        if set_as_head:
            self._sync_annotations(project_id)
        return rev_id

    def _sync_annotations(self, project_id: str) -> None:
        """The head moved: annotations of deleted objects go with them (and come back on undo)."""
        try:
            annotations.sync_project(self, project_id)
        except Exception:  # noqa: BLE001 -- annotations never block a change of the model
            import traceback

            traceback.print_exc()

    @_locked
    def mark_revision_committed(self, revision_id: str, project_id: str) -> None:
        """Compare-and-set: the revision must still be pending and based on
        the current head, checked under the same lock as the head move."""
        prev_head = self._head(project_id)
        row = self.conn.execute(
            "SELECT status, parent_revision_id FROM revisions WHERE id=? AND project_id=?", (revision_id, project_id)
        ).fetchone()
        if row is None or row["status"] in ("committed", "rejected"):
            raise ApiError(E.VALIDATION_ERROR, f"revision {revision_id} is not pending (already decided)")
        if row["parent_revision_id"] != prev_head:
            raise ApiError(E.CONCURRENT_MODIFICATION,
                           f"project has moved on to {prev_head} since this change was proposed "
                           f"against {row['parent_revision_id']}; re-propose the command")
        try:
            self._materialize_nav(project_id)
            self._record_nav(project_id, prev_head, "push")
            self.conn.execute("UPDATE revisions SET status='committed' WHERE id=?", (revision_id,))
            self.conn.execute(
                "UPDATE projects SET head_revision_id=? WHERE id=?", (revision_id, project_id)
            )
            integrity.seal_revision(self.conn, revision_id)  # lot 0: hashed only now (its parent is final)
            self.conn.commit()
        except integrity.IntegrityError as exc:
            self.conn.rollback()
            raise ApiError(E.INTERNAL, f"integrity seal failed: {exc}") from exc
        except Exception:
            self.conn.rollback()
            raise
        self._sync_annotations(project_id)

    # ---- undo / redo stacks (Ctrl+Z / Ctrl+Y) ------------------------------
    # Each stack holds revision ids whose *snapshot* is a state to go back
    # (undo) or forward (redo) to. Moving creates a NEW revision with that
    # snapshot -- history is never rewritten, exactly like rollback_change.

    def _head(self, project_id: str):
        row = self.conn.execute("SELECT head_revision_id FROM projects WHERE id=?", (project_id,)).fetchone()
        return row["head_revision_id"] if row else None

    def _nav(self, project_id: str) -> tuple:
        row = self.conn.execute("SELECT undo_json, redo_json FROM project_nav WHERE project_id=?", (project_id,)).fetchone()
        if row is not None:
            return json.loads(row["undo_json"]), json.loads(row["redo_json"])
        # first use on an existing project: rebuild the undo stack from the
        # committed history (every committed revision was head in turn)
        head = self._head(project_id)
        rows = self.conn.execute(
            "SELECT id FROM revisions WHERE project_id=? AND status='committed' ORDER BY created_at", (project_id,)
        ).fetchall()
        undo = [r["id"] for r in rows if r["id"] != head][-200:]
        return undo, []

    def _materialize_nav(self, project_id: str) -> None:
        """Build the stacks from history BEFORE the head moves (see _nav)."""
        if self.conn.execute("SELECT 1 FROM project_nav WHERE project_id=?", (project_id,)).fetchone() is None:
            undo, redo = self._nav(project_id)
            self._save_nav(project_id, undo, redo)

    def _save_nav(self, project_id: str, undo: list, redo: list) -> None:
        self.conn.execute(
            "INSERT INTO project_nav(project_id, undo_json, redo_json) VALUES (?,?,?) "
            "ON CONFLICT(project_id) DO UPDATE SET undo_json=excluded.undo_json, redo_json=excluded.redo_json",
            (project_id, json.dumps(undo[-200:]), json.dumps(redo[-200:])),
        )

    def _record_nav(self, project_id: str, prev_head, nav: str) -> None:
        if prev_head is None or nav is None:
            return
        undo, redo = self._nav(project_id)
        if nav == "push":
            undo.append(prev_head)
            redo = []
        elif nav == "undo":
            if undo:
                undo.pop()
            redo.append(prev_head)
        elif nav == "redo":
            if redo:
                redo.pop()
            undo.append(prev_head)
        self._save_nav(project_id, undo, redo)

    @_locked
    def undo_target(self, project_id: str):
        undo, _ = self._nav(project_id)
        return undo[-1] if undo else None

    @_locked
    def redo_target(self, project_id: str):
        _, redo = self._nav(project_id)
        return redo[-1] if redo else None

    @_locked
    def nav_counts(self, project_id: str) -> dict:
        undo, redo = self._nav(project_id)
        return {"can_undo": len(undo), "can_redo": len(redo)}

    @_locked
    def attach_command_to_revision(self, revision_id: str, command_id: str) -> None:
        try:
            cur = self.conn.execute("UPDATE revisions SET command_id=? WHERE id=? AND command_id IS NULL",
                                    (command_id, revision_id))
            if cur.rowcount:  # lot 0: the root revision is resealed with its command (nothing built on it yet)
                integrity.capture_provenance(self.conn, command_id)
                integrity.reseal_root(self.conn, revision_id)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    @_locked
    def mark_revision_rejected(self, revision_id: str) -> None:
        self.conn.execute("UPDATE revisions SET status='rejected' WHERE id=?", (revision_id,))
        self.conn.commit()

    # ---- function library (EtapX Catalog) -------------------------------

    _LIB_FIELDS = ("kind", "family", "name", "description", "iec_class", "reference_id", "recipe", "params_json",
                   "fragment_json", "source", "author")

    @_locked
    def create_library_function(self, fields: dict) -> str:
        fid = _new_id("fn")
        now = time.time()
        row = {k: fields.get(k) for k in self._LIB_FIELDS}
        for k in ("description", "iec_class", "source", "author"):
            row[k] = row[k] or ""
        self.conn.execute(
            f"INSERT INTO library_functions(id, {', '.join(self._LIB_FIELDS)}, created_at, updated_at) "
            f"VALUES (?, {', '.join('?' for _ in self._LIB_FIELDS)}, ?, ?)",
            (fid, *[row[k] for k in self._LIB_FIELDS], now, now),
        )
        self.conn.commit()
        return fid

    @_locked
    def update_library_function(self, function_id: str, fields: dict) -> None:
        self.get_library_function(function_id)
        sets = {k: v for k, v in fields.items() if k in self._LIB_FIELDS and k != "kind"}
        if not sets:
            return
        self.conn.execute(
            f"UPDATE library_functions SET {', '.join(f'{k}=?' for k in sets)}, updated_at=? WHERE id=?",
            (*sets.values(), time.time(), function_id),
        )
        self.conn.commit()

    @_locked
    def delete_library_function(self, function_id: str) -> None:
        self.get_library_function(function_id)
        self.conn.execute("DELETE FROM library_functions WHERE id=?", (function_id,))
        annotations.delete_for_object(self.conn, "libfn", function_id)
        self.conn.commit()

    @_locked
    def get_library_function(self, function_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM library_functions WHERE id=?", (function_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such library function: {function_id}")
        return dict(row)

    @_locked
    def replace_in_library_texts(self, old: str, new: str) -> None:
        """Relabel the source / author of library functions (one-off migrations)."""
        self.conn.execute("UPDATE library_functions SET source=replace(source, ?, ?), author=replace(author, ?, ?)",
                          (old, new, old, new))
        self.conn.commit()

    @_locked
    def get_library_meta(self, key: str):
        row = self.conn.execute("SELECT value FROM library_meta WHERE key=?", (key,)).fetchone()
        return row["value"] if row else None

    @_locked
    def set_library_meta(self, key: str, value: str) -> None:
        self.conn.execute("INSERT INTO library_meta(key, value) VALUES (?, ?) "
                          "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        self.conn.commit()

    @_locked
    def list_library_functions(self) -> list:
        rows = self.conn.execute(
            "SELECT id, kind, family, name, description, iec_class, reference_id, recipe, params_json, source, author, "
            "created_at, updated_at, length(fragment_json) AS fragment_size FROM library_functions ORDER BY name"
        ).fetchall()
        return [dict(r) for r in rows]

    # ---- assistant sessions (Agent 6) -----------------------------------

    @_locked
    def create_assistant_session(self, project_id: Optional[str], user: Optional[str], backend: str) -> str:
        sid = _new_id("chat")
        self.conn.execute(
            "INSERT INTO assistant_sessions(id, project_id, user, backend, created_at) VALUES (?,?,?,?,?)",
            (sid, project_id, user, backend, time.time()),
        )
        self.conn.commit()
        return sid

    @_locked
    def get_assistant_session(self, session_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM assistant_sessions WHERE id=?", (session_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such assistant session: {session_id}")
        return dict(row)

    @_locked
    def set_assistant_session_project(self, session_id: str, project_id: str) -> None:
        self.conn.execute("UPDATE assistant_sessions SET project_id=? WHERE id=?", (project_id, session_id))
        self.conn.commit()

    @_locked
    def append_assistant_message(self, session_id: str, role: str, content) -> None:
        self.conn.execute(
            "INSERT INTO assistant_messages(session_id, role, content_json, created_at) VALUES (?,?,?,?)",
            (session_id, role, json.dumps(content), time.time()),
        )
        self.conn.commit()

    @_locked
    def add_assistant_attachment(self, session_id: str, name: str, mime: str, kind: str, data: bytes,
                                 text: Optional[str]) -> dict:
        aid = _new_id("att")
        self.conn.execute(
            "INSERT INTO assistant_attachments(id, session_id, name, mime, kind, size, data, text, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (aid, session_id, name, mime, kind, len(data), sqlite3.Binary(data), text, time.time()),
        )
        self.conn.commit()
        return {"id": aid, "session_id": session_id, "name": name, "mime": mime, "kind": kind, "size": len(data),
                "text": text}

    @_locked
    def get_assistant_attachment(self, attachment_id: str, with_data: bool = False) -> dict:
        cols = "id, session_id, name, mime, kind, size, text" + (", data" if with_data else "")
        row = self.conn.execute(f"SELECT {cols} FROM assistant_attachments WHERE id=?", (attachment_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such attachment: {attachment_id}")
        out = dict(row)
        if with_data:
            out["data"] = bytes(out["data"])
        return out

    # ---- EtapX 3DInsight models ------------------------------------------------
    # A model may be associated with one project (project_id, NULL = none); the
    # association survives the project's recycle bin and is cleared on purge.

    _INSIGHT_COLS = ("m.id, m.name, m.size, m.brief_json, m.created_at, m.project_id, m.views_json, m.links_json, "
                     "p.title AS project_title, p.archived_at AS project_archived_at")

    def insight_summary(self, model_id: str) -> dict:
        """A model's full summary (every node of its scene): insight_model_summary."""
        with self._lock:
            r = self.conn.execute("SELECT summary_json FROM insight_model_summary WHERE model_id=?", (model_id,)).fetchone()
        return json.loads(r[0]) if r else {}

    @_locked
    def set_insight_summary(self, model_id: str, summary: dict) -> None:
        """Replace a model's summary (and the key figures the lists show)."""
        self.conn.execute("INSERT OR REPLACE INTO insight_model_summary(model_id, summary_json) VALUES (?,?)",
                          (model_id, json.dumps(summary)))
        self.conn.execute("UPDATE insight_models SET brief_json=? WHERE id=?", (json.dumps(self._model_brief(summary)), model_id))
        self.conn.commit()

    # A model of a project is a raw 3D file of EtapX Manage (project_files, source raw_3d, model_id): its bytes are
    # kept there only, once; it is added, renamed and deleted in EtapX Manage. insight_model_data keeps the files
    # of the models without a project (imported before), until one is associated with a project.
    def _doc_of_model(self, model_id: str):
        """The EtapX Manage document holding a model's file (index source, model_id), or None."""
        return self.conn.execute("SELECT id, project_id, name FROM project_files WHERE source='raw_3d' AND model_id=?",
                                 (model_id,)).fetchone()

    def _model_to_doc(self, model_id: str) -> None:
        """Move a project model's file into EtapX Manage (a raw 3D document of its project) -- or tie it to the
        same file already there -- so that it is kept once. No commit."""
        m = self.conn.execute("SELECT id, name, size, created_at, project_id FROM insight_models WHERE id=?", (model_id,)).fetchone()
        if m is None or not m["project_id"] or self._doc_of_model(model_id) is not None:
            if m is not None and self._doc_of_model(model_id) is not None:
                self.conn.execute("DELETE FROM insight_model_data WHERE model_id=?", (model_id,))
            return
        if self.conn.execute("SELECT 1 FROM insight_model_data WHERE model_id=?", (model_id,)).fetchone() is None:
            return  # no file to move
        # the same file in the project's documents (size first: the files are compared by SQLite, not loaded)
        same = self.conn.execute(
            "SELECT id FROM project_files WHERE project_id=? AND size=? AND (model_id IS NULL OR model_id='') "
            "AND data = (SELECT data FROM insight_model_data WHERE model_id=?) LIMIT 1",
            (m["project_id"], m["size"], model_id)).fetchone()
        if same is not None:
            self.conn.execute("UPDATE project_files SET source='raw_3d', model_id=? WHERE id=?", (model_id, same["id"]))
        else:
            from .manage import _doc_kind

            kind, mime = _doc_kind(m["name"], "model/gltf-binary")
            self.conn.execute(
                "INSERT INTO project_files(id, project_id, name, mime, kind, size, data, text, created_at, source, model_id) "
                "SELECT ?, ?, ?, ?, ?, ?, data, NULL, ?, 'raw_3d', ? FROM insight_model_data WHERE model_id=?",
                (_new_id("pf"), m["project_id"], m["name"], mime, kind, m["size"], m["created_at"], model_id, model_id))
        self.conn.execute("DELETE FROM insight_model_data WHERE model_id=?", (model_id,))

    def _glb_once(self) -> None:
        """Databases made before: every model of a project gets its file into EtapX Manage, one at a time (the
        pages freed by one are reused by the next: the database grows by one file at most)."""
        ids = [r[0] for r in self.conn.execute(
            "SELECT m.id FROM insight_models m JOIN insight_model_data d ON d.model_id = m.id WHERE m.project_id IS NOT NULL")]
        for mid in ids:
            self._model_to_doc(mid)
            self.conn.commit()

    def _insight_row(self, r, with_summary: bool) -> dict:
        out = {"id": r["id"], "name": r["name"], "size": r["size"], "created_at": r["created_at"],
               "project_id": r["project_id"], "project_title": r["project_title"],
               "project_archived": r["project_archived_at"] is not None,
               # its file is a raw 3D document of EtapX Manage: added, renamed, deleted there only
               "managed": self._doc_of_model(r["id"]) is not None}
        if with_summary:
            out["summary"] = self.insight_summary(r["id"])
            out["views"] = json.loads(r["views_json"] or "[]")
            out["links"] = json.loads(r["links_json"] or "[]")
        else:
            b = json.loads(r["brief_json"] or "{}")
            out.update({"counts": b.get("counts"), "size_m": b.get("size"), "unsupported": b.get("unsupported") or [],
                        "animations": b.get("animations") or 0, "views": len(json.loads(r["views_json"] or "[]"))})
        return out

    @_locked
    def add_insight_model(self, name: str, data: bytes, summary: dict, project_id: Optional[str] = None,
                          keep_data: bool = True) -> dict:
        """keep_data False: the file is the EtapX Manage document the caller ties to the model (not stored twice)."""
        if project_id:
            self._require_project(project_id)
        mid = _new_id("m3d")
        self.conn.execute(
            "INSERT INTO insight_models(id, name, size, data, summary_json, brief_json, created_at, project_id) "
            "VALUES (?,?,?,X'','{}',?,?,?)",
            (mid, name, len(data), json.dumps(self._model_brief(summary)), time.time(), project_id or None),
        )
        if keep_data:
            self.conn.execute("INSERT INTO insight_model_data(model_id, data) VALUES (?,?)", (mid, sqlite3.Binary(data)))
        self.conn.execute("INSERT INTO insight_model_summary(model_id, summary_json) VALUES (?,?)", (mid, json.dumps(summary)))
        self.conn.commit()
        return self.get_insight_model(mid)

    @_locked
    def list_insight_models(self, project_id: Optional[str] = None) -> list:
        """Every model, or those of one project (project_id), or those without a project ("none")."""
        sql = f"SELECT {self._INSIGHT_COLS} FROM insight_models m LEFT JOIN projects p ON p.id = m.project_id"
        args: tuple = ()
        if project_id == "none":
            sql += " WHERE m.project_id IS NULL"
        elif project_id:
            sql += " WHERE m.project_id = ?"
            args = (project_id,)
        rows = self.conn.execute(sql + " ORDER BY m.created_at DESC", args).fetchall()
        return [self._insight_row(r, False) for r in rows]

    @_locked
    def get_insight_model(self, model_id: str, with_data: bool = False) -> dict:
        row = self.conn.execute(
            f"SELECT {self._INSIGHT_COLS} FROM insight_models m "
            "LEFT JOIN projects p ON p.id = m.project_id WHERE m.id=?", (model_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such 3D model: {model_id}")
        out = self._insight_row(row, True)
        if with_data:
            d = self.conn.execute("SELECT data FROM insight_model_data WHERE model_id=?", (model_id,)).fetchone()
            if d is None:  # a project model: its file is the EtapX Manage document
                d = self.conn.execute("SELECT data FROM project_files WHERE source='raw_3d' AND model_id=?", (model_id,)).fetchone()
            out["data"] = bytes(d["data"]) if d else b""
        return out

    @_locked
    def update_insight_model(self, model_id: str, name: Optional[str] = None, project_id=..., views=None, links=None) -> dict:
        """Rename, (re)associate (project_id = a project id, or None to detach) and / or replace the
        viewpoints (views, already validated by insight3d.clean_views) and / or the object links
        (links, validated by insight3d.clean_links: an object of this model -> another model).
        A model whose file is in EtapX Manage keeps its name and project there; a model without a project associated
        with one has its file moved into EtapX Manage."""
        self.get_insight_model(model_id)
        if (name is not None or project_id is not ...) and self._doc_of_model(model_id) is not None:
            raise ApiError(E.VALIDATION_ERROR, "maquette gérée dans EtapX Manage (Données brutes 3D du projet) : nom et projet s'y modifient")
        if links is not None:
            known = {r["id"] for r in self.conn.execute("SELECT id FROM insight_models")}
            links = [ln for ln in links if ln["model_id"] in known and ln["model_id"] != model_id]
            self.conn.execute("UPDATE insight_models SET links_json=? WHERE id=?", (json.dumps(links), model_id))
        if name is not None:
            if not name.strip():
                raise ApiError(E.VALIDATION_ERROR, "name must not be empty")
            self.conn.execute("UPDATE insight_models SET name=? WHERE id=?", (name.strip()[:200], model_id))
        if views is not None:
            self.conn.execute("UPDATE insight_models SET views_json=? WHERE id=?", (json.dumps(views), model_id))
        if project_id is not ...:
            if project_id:
                self._require_project(project_id)
            self.conn.execute("UPDATE insight_models SET project_id=? WHERE id=?", (project_id or None, model_id))
            if project_id:
                self._model_to_doc(model_id)
        self.conn.commit()
        return self.get_insight_model(model_id)

    @_locked
    def delete_insight_model(self, model_id: str) -> None:
        self._delete_model_rows(model_id)
        self.conn.commit()

    def _delete_model_rows(self, model_id: str) -> None:
        """A model and everything about it (not its EtapX Manage document). No commit."""
        if self.conn.execute("DELETE FROM insight_models WHERE id=?", (model_id,)).rowcount == 0:
            raise ApiError(E.NOT_FOUND, f"no such 3D model: {model_id}")
        self.conn.execute("DELETE FROM insight_model_data WHERE model_id=?", (model_id,))
        # a raw 3D file of EtapX Manage that became this model: not imported again
        self.conn.execute("UPDATE project_files SET model_id='' WHERE source='raw_3d' AND model_id=?", (model_id,))  # (index)
        self.conn.execute("DELETE FROM insight_model_summary WHERE model_id=?", (model_id,))
        self.conn.execute("UPDATE fl_nodes SET model_id=NULL WHERE model_id=?", (model_id,))  # scene gone, node stays
        annotations.delete_for_object(self.conn, "model", model_id)
        annotations.delete_for_object(self.conn, "node", model_id + "#", prefix=True)
        from . import raw_sync  # its synchronisations with other raw data (EtapX 3DInsight)

        raw_sync.forget(self.conn, model_id=model_id)
        model.update_from_mockup(self.conn, model_id, "deleted", commit=False)  # its objects leave the model

    # ---- EtapX Model: installations / locations (warehouse.py) ----------------

    _FL_FIELDS = ("plant", "code", "label", "description", "model_id", "scene_node", "origin", "reference_id", "proposal_json", "source")

    @_locked
    def list_fl_nodes(self, project_id: str) -> list:
        rows = self.conn.execute("SELECT * FROM fl_nodes WHERE project_id=? ORDER BY kind, plant, code",
                                 (project_id,)).fetchall()
        return [dict(r) for r in rows]

    @_locked
    def get_fl_node(self, project_id: str, kind: str, plant: str, code: str) -> Optional[dict]:
        row = self.conn.execute("SELECT * FROM fl_nodes WHERE project_id=? AND kind=? AND plant=? AND code=?",
                                (project_id, kind, plant, code)).fetchone()
        return dict(row) if row else None

    @_locked
    def insert_fl_node(self, project_id: str, kind: str, fields: dict) -> dict:
        self._require_project(project_id)
        if fields.get("model_id"):
            self.get_insight_model(fields["model_id"])
        nid, now = _new_id("fl"), time.time()
        try:
            self.conn.execute(
                "INSERT INTO fl_nodes(id, project_id, kind, plant, code, label, description, model_id, scene_node, "
                "origin, reference_id, proposal_json, source, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (nid, project_id, kind, fields.get("plant", ""), fields["code"], fields.get("label", ""),
                 fields.get("description", ""), fields.get("model_id") or None, fields.get("scene_node", ""),
                 fields.get("origin", ""), fields.get("reference_id", ""), fields.get("proposal_json", ""),
                 fields.get("source", ""), now, now))
        except sqlite3.IntegrityError:
            raise ApiError(E.STRUCTURAL_CONFLICT, f"already exists: {fields['code']}")
        self.conn.commit()
        model.sync_fl_nodes(self.conn, project_id)  # the model follows (model.py)
        return dict(self.conn.execute("SELECT * FROM fl_nodes WHERE id=?", (nid,)).fetchone())

    @_locked
    def update_fl_node(self, node_id: str, fields: dict) -> dict:
        sets = {k: v for k, v in fields.items() if k in self._FL_FIELDS}
        if sets.get("model_id"):
            self.get_insight_model(sets["model_id"])
        if "model_id" in sets:
            sets["model_id"] = sets["model_id"] or None
        if sets:
            try:
                self.conn.execute(f"UPDATE fl_nodes SET {', '.join(f'{k}=?' for k in sets)}, updated_at=? WHERE id=?",
                                  (*sets.values(), time.time(), node_id))
            except sqlite3.IntegrityError:
                raise ApiError(E.STRUCTURAL_CONFLICT, f"already exists: {sets.get('code')}")
            self.conn.commit()
        row = self.conn.execute("SELECT * FROM fl_nodes WHERE id=?", (node_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such installation / location: {node_id}")
        if sets:
            model.sync_fl_nodes(self.conn, row["project_id"])
        return dict(row)

    @_locked
    def rename_fl_plant(self, project_id: str, old: str, new: str) -> None:
        """The locations of installation `old` follow it to `new` (a location already
        declared there absorbs the moved one, keeping its own scene if it has one)."""
        for r in self.conn.execute("SELECT * FROM fl_nodes WHERE project_id=? AND kind='location' AND plant=?",
                                   (project_id, old)).fetchall():
            self._move_fl_location(dict(r), new, r["code"])
        self.conn.commit()
        model.sync_fl_nodes(self.conn, project_id)

    def _move_fl_location(self, node: dict, plant: str, code: str) -> None:
        other = self.conn.execute("SELECT * FROM fl_nodes WHERE project_id=? AND kind='location' AND plant=? AND code=?",
                                  (node["project_id"], plant, code)).fetchone()
        if other is not None and other["id"] != node["id"]:
            merged = {k: other[k] or node[k] for k in ("label", "description", "model_id", "scene_node", "origin", "reference_id", "proposal_json", "source")}
            self.conn.execute("UPDATE fl_nodes SET label=?, description=?, model_id=?, scene_node=?, origin=?, reference_id=?, proposal_json=?, source=?, "
                              "updated_at=? WHERE id=?", (*merged.values(), time.time(), other["id"]))
            self.conn.execute("DELETE FROM fl_nodes WHERE id=?", (node["id"],))
            annotations.retarget(self.conn, ("function", "location"), node["id"], other["id"])
        else:
            self.conn.execute("UPDATE fl_nodes SET plant=?, code=?, updated_at=? WHERE id=?",
                              (plant, code, time.time(), node["id"]))

    @_locked
    def merge_fl_node(self, node: dict, plant: str, code: str) -> None:
        """Reassignment on delete: `node` disappears into (plant, code) of the same kind."""
        if node["kind"] == "location":
            self._move_fl_location(node, plant, code)
        else:
            other = self.conn.execute("SELECT * FROM fl_nodes WHERE project_id=? AND kind='plant' AND code=?",
                                      (node["project_id"], code)).fetchone()
            if other is None:
                self.conn.execute("UPDATE fl_nodes SET code=?, updated_at=? WHERE id=?", (code, time.time(), node["id"]))
            else:
                merged = {k: other[k] or node[k] for k in ("label", "description", "model_id", "scene_node", "origin", "reference_id", "proposal_json")}
                self.conn.execute("UPDATE fl_nodes SET label=?, description=?, model_id=?, scene_node=?, origin=?, reference_id=?, proposal_json=?, "
                                  "updated_at=? WHERE id=?", (*merged.values(), time.time(), other["id"]))
                self.conn.execute("DELETE FROM fl_nodes WHERE id=?", (node["id"],))
                annotations.retarget(self.conn, ("function", "location"), node["id"], other["id"])
        self.conn.commit()
        model.sync_fl_nodes(self.conn, node["project_id"])

    @_locked
    def delete_fl_node(self, node_id: str) -> None:
        row = self.conn.execute("SELECT * FROM fl_nodes WHERE id=?", (node_id,)).fetchone()
        self.conn.execute("DELETE FROM fl_nodes WHERE id=?", (node_id,))
        if row is not None:
            # the record goes; a code the schematic still uses keeps its annotations (by code), else they go too
            annotations.retarget(self.conn, ("function", "location"), node_id, row["code"])
        self.conn.commit()
        if row is not None:
            model.sync_fl_nodes(self.conn, row["project_id"])
            self._sync_annotations(row["project_id"])

    @_locked
    def delete_fl_locations_of(self, project_id: str, plant: str) -> None:
        for r in self.conn.execute("SELECT id, code FROM fl_nodes WHERE project_id=? AND kind='location' AND plant=?", (project_id, plant)).fetchall():
            annotations.retarget(self.conn, ("function", "location"), r["id"], r["code"])
        self.conn.execute("DELETE FROM fl_nodes WHERE project_id=? AND kind='location' AND plant=?", (project_id, plant))
        self.conn.commit()
        model.sync_fl_nodes(self.conn, project_id)
        self._sync_annotations(project_id)

    @_locked
    def get_assistant_messages(self, session_id: str) -> list:
        rows = self.conn.execute(
            "SELECT role, content_json, created_at FROM assistant_messages WHERE session_id=? ORDER BY id",
            (session_id,),
        ).fetchall()
        return [{"role": r["role"], "content": json.loads(r["content_json"]), "created_at": r["created_at"]} for r in rows]

    @_locked
    def get_pending_revision_for_command(self, command_id: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM revisions WHERE command_id=? AND status!='committed'",
            (command_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    @_locked
    def get_revision(self, revision_id: str) -> dict:
        row = self.conn.execute("SELECT * FROM revisions WHERE id=?", (revision_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such revision: {revision_id}")
        return dict(row)

    @_locked
    def get_change_history(self, project_id: str, entity_id: Optional[str] = None) -> list:
        rows = self.conn.execute(
            "SELECT * FROM revisions WHERE project_id=? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            diff = json.loads(d["diff_json"])
            if entity_id is not None:
                touched = {op.get("id") for op in diff}
                if entity_id not in touched:
                    continue
            command = None
            if d["command_id"]:
                cmd_row = self.conn.execute(
                    "SELECT * FROM commands WHERE id=?", (d["command_id"],)
                ).fetchone()
                command = dict(cmd_row) if cmd_row is not None else None
            out.append(
                {
                    "revision_id": d["id"],
                    "parent_revision_id": d["parent_revision_id"],
                    "command_id": d["command_id"],
                    "status": d["status"],
                    "diff": diff,
                    "drc_result": json.loads(d["drc_result_json"]),
                    "created_at": d["created_at"],
                    "command": command,
                }
            )
        return out
