"""EtapX Trace v1: published versions (releases) and verification.

The digital thread (see the documents "Fil numérique industriel" and "EtapX — évolutions d'Electra et module
EtapX Trace"): EtapX Schematic keeps the truth of the *as designed* model in chained, sealed revisions
(integrity.py, lot 0). EtapX Trace carries the *as built and maintained* side. v1 covers:

- **Releases** ("Versions publiées"): a person freezes a committed revision of a project as a version of an
  object (ARM-001 / V1). Refused unless the revision is sealed, its whole chain verifies and the full DRC finds
  no error. The release records the revision_hash, the Merkle roots and the content_hash of the reference
  documents (the project file and one SVG per folio, regenerated from the revision, byte for byte reproducible).
  Publishing writes the event ``electra.design.release`` (stable envelope, event_hash chained per subject).
  A release is an explicit human action (``confirm``), never an assistant tool; the model is not changed.
- **Verification** ("Vérifier"): a file (document, project file, proof), a fingerprint (full or the short form
  printed on documents) or a release id -> which release / revision it is, whether its chain is intact,
  signatures and anchoring (none yet: lots 3 and 4).

Not in v1 (later lots): physical instances, journal, deviations, registry, signatures, RFC 3161 anchoring,
assistant tools. Storage: tables ``trace_*`` created by an explicit migration (``migrate``, run when the server
starts), not on first use, since their schema is part of the proof. Releases and events are append-only
(SQLite triggers). Every access goes through ``store._lock``.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Optional

from .. import errors as E
from .. import integrity as I
from ..errors import ApiError

SCHEMA_VERSION = 1
RELEASE_FORMAT = "etapx.release/1"
PROOF_FORMAT = "etapx.proof/1"
EVENT_RELEASE = "electra.design.release"
EVENT_TYPE_VERSION = "1.0.0"
MAX_CODE = 60
MAX_LABEL = 40
MIN_PREFIX = 8  # hex digits of a short fingerprint accepted by verify (the documents print 12)
MAX_VERIFY_BYTES = 15 * 1024 * 1024

SCHEMA = """
CREATE TABLE IF NOT EXISTS trace_schema (
    version INTEGER PRIMARY KEY,
    applied_at REAL NOT NULL
);
-- an object of the digital thread: v1 = the definition of a deliverable (level N3: cabinet, switchboard)
CREATE TABLE IF NOT EXISTS trace_objects (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    code TEXT NOT NULL,
    kind TEXT NOT NULL,
    level TEXT NOT NULL,
    created_at REAL NOT NULL,
    UNIQUE (project_id, code)
);
-- a published version (release) of an object = one sealed revision of EtapX Schematic
CREATE TABLE IF NOT EXISTS trace_object_versions (
    id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    version_label TEXT NOT NULL,
    revision_id TEXT NOT NULL,
    revision_hash TEXT NOT NULL,
    header_json TEXT NOT NULL,
    release_hash TEXT NOT NULL UNIQUE,
    event_id TEXT NOT NULL,
    comment TEXT NOT NULL DEFAULT '',
    published_at REAL NOT NULL,
    UNIQUE (object_id, version_label)
);
-- lifecycle events: stable envelope, event_hash chained per subject
CREATE TABLE IF NOT EXISTS trace_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    envelope_json TEXT NOT NULL,
    prev_event_hash TEXT,
    event_hash TEXT NOT NULL UNIQUE,
    recorded_at REAL NOT NULL
);
-- evidence (v1: the reference documents of a release, by content hash; the bytes are regenerated)
CREATE TABLE IF NOT EXISTS trace_evidence (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    release_id TEXT NOT NULL,
    n INTEGER NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    mime TEXT NOT NULL,
    size INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    diagram_id TEXT
);
CREATE INDEX IF NOT EXISTS trace_evidence_hash ON trace_evidence(content_hash);
CREATE INDEX IF NOT EXISTS trace_versions_project ON trace_object_versions(project_id);
-- actor_ref -> name shown in the interface: kept apart, erasable (GDPR) without breaking any fingerprint
CREATE TABLE IF NOT EXISTS trace_actors (
    actor_ref TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TRIGGER IF NOT EXISTS trace_versions_no_update BEFORE UPDATE ON trace_object_versions
BEGIN SELECT RAISE(ABORT, 'trace_object_versions is append-only'); END;
CREATE TRIGGER IF NOT EXISTS trace_versions_no_delete BEFORE DELETE ON trace_object_versions
BEGIN SELECT RAISE(ABORT, 'trace_object_versions is append-only'); END;
CREATE TRIGGER IF NOT EXISTS trace_events_no_update BEFORE UPDATE ON trace_events
BEGIN SELECT RAISE(ABORT, 'trace_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS trace_events_no_delete BEFORE DELETE ON trace_events
BEGIN SELECT RAISE(ABORT, 'trace_events is append-only'); END;
CREATE TRIGGER IF NOT EXISTS trace_evidence_no_update BEFORE UPDATE ON trace_evidence
BEGIN SELECT RAISE(ABORT, 'trace_evidence is append-only'); END;
CREATE TRIGGER IF NOT EXISTS trace_evidence_no_delete BEFORE DELETE ON trace_evidence
BEGIN SELECT RAISE(ABORT, 'trace_evidence is append-only'); END;
"""


# ------------------------------------------------------------------ migration

def migrate(store) -> int:
    """Explicit migration (server start). Idempotent; returns the schema version."""
    with store._lock:
        store.conn.executescript(SCHEMA)
        row = store.conn.execute("SELECT MAX(version) FROM trace_schema").fetchone()
        if not row or row[0] is None:
            store.conn.execute("INSERT INTO trace_schema(version, applied_at) VALUES (?,?)", (SCHEMA_VERSION, time.time()))
        store.conn.commit()
    return SCHEMA_VERSION


def _require_schema(store) -> None:
    if store.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='trace_schema'").fetchone() is None:
        raise ApiError(E.INTERNAL, "EtapX Trace tables missing: run trace.service.migrate (done at server start)")


# ------------------------------------------------------------------ helpers

def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _bad(msg: str, code: str = E.VALIDATION_ERROR):
    raise ApiError(code, msg)


def _clean(v, n: int, what: str, required: bool = True) -> str:
    v = re.sub(r"\s+", " ", str(v or "")).strip()
    if required and not v:
        _bad(f"{what} must not be empty")
    if len(v) > n:
        _bad(f"{what} longer than {n} characters")
    if any(ord(c) < 0x20 for c in v):
        _bad(f"{what}: control characters not allowed")
    return v


def _safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "_", s or "").strip(" .") or "projet"


def default_object_code(title: str) -> str:
    """ARM-001 style code proposed from the project title (the person can change it)."""
    s = re.sub(r"[^A-Za-z0-9]+", "-", (title or "").upper()).strip("-")
    return (s[:MAX_CODE].strip("-") or "OBJ")


def _project(store, project_id: str) -> dict:
    row = store.conn.execute("SELECT id, title, head_revision_id, archived_at FROM projects WHERE id=?",
                             (project_id,)).fetchone()
    if row is None:
        raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
    return dict(row)


def _actor_name(store, actor_ref: Optional[str]) -> str:
    if not actor_ref:
        return ""
    row = store.conn.execute("SELECT display_name FROM trace_actors WHERE actor_ref=?", (actor_ref,)).fetchone()
    return row[0] if row else ""


def _documents(snapshot: str, title: str) -> list:
    """The reference documents of a revision, regenerated from its snapshot: deterministic bytes."""
    from qet_parser.parser import parse_string
    from qet_parser.render_svg import render_folio_svg

    project = parse_string(snapshot)
    base = _safe_name(title)
    data = snapshot.encode("utf-8")
    docs = [{"n": 0, "name": f"{base}.qet", "kind": "project", "mime": "application/xml", "diagram_id": None,
             "data": data}]
    for i, d in enumerate(project.diagrams, start=1):
        svg = render_folio_svg(project, d.id).encode("utf-8")
        label = _safe_name(d.title or f"folio {i}")
        docs.append({"n": i, "name": f"{base} - {i:02d} {label}.svg", "kind": "folio", "mime": "image/svg+xml",
                     "diagram_id": d.id, "data": svg})
    for d in docs:
        d["size"] = len(d["data"])
        d["content_hash"] = I.digest(d["data"])
    return docs


def _public_doc(d: dict) -> dict:
    return {k: d[k] for k in ("n", "name", "kind", "mime", "diagram_id", "size", "content_hash")} | \
        {"short": I.short(d["content_hash"])}


def _drc_errors(store, project_id: str, revision_id: str) -> list:
    from ..drc import run_drc

    project = store.load_project(project_id, revision_id=revision_id)
    return [f.to_dict() for f in run_drc(project, None) if f.severity == "error"]


def _event_envelope(event_id: str, subject: dict, related: list, actor_ref: str, payload: dict, evidence: list,
                    prev_hash: Optional[str], occurred: float, recorded: float) -> dict:
    env = {
        "event_id": event_id,
        "event_type": EVENT_RELEASE,
        "type_version": EVENT_TYPE_VERSION,
        "occurred_at": _iso(occurred),
        "recorded_at": _iso(recorded),
        "subject": subject,
        "related": related,
        "actor_ref": actor_ref,
        "payload": payload,
        "payload_hash": I.hash_obj(payload),
        "evidence": evidence,
        "prev_event_hash": prev_hash,
    }
    env["event_hash"] = event_hash(env)
    env["signatures"] = []  # lot 3
    return env


def event_hash(envelope: dict) -> str:
    """Computed on the canonical envelope without event_hash and signatures (document §6.2)."""
    return I.hash_obj({k: v for k, v in envelope.items() if k not in ("event_hash", "signatures")})


# ------------------------------------------------------------------ reads

def _release_row(store, release_id: str) -> dict:
    row = store.conn.execute("SELECT * FROM trace_object_versions WHERE id=?", (release_id,)).fetchone()
    if row is None:
        raise ApiError(E.NOT_FOUND, f"no such release: {release_id}")
    return dict(row)


def _release_summary(store, r: dict) -> dict:
    h = json.loads(r["header_json"])
    return {
        "id": r["id"], "project_id": r["project_id"], "object_code": h["object"]["code"],
        "version_label": r["version_label"], "label": f'{h["object"]["code"]}-{r["version_label"]}',
        "revision_id": r["revision_id"], "revision_hash": r["revision_hash"], "release_hash": r["release_hash"],
        "short": I.short(r["release_hash"]), "revision_short": I.short(r["revision_hash"]),
        "published_at": r["published_at"], "published_by": _actor_name(store, h.get("published_by")),
        "published_by_ref": h.get("published_by"), "documents": len(h.get("documents") or []),
        "comment": r["comment"], "signatures": 0, "anchoring": "none",
    }


def list_projects(store) -> dict:
    with store._lock:
        _require_schema(store)
        projects = store.list_projects()
        counts = {r[0]: (r[1], r[2]) for r in store.conn.execute(
            "SELECT project_id, COUNT(*), MAX(published_at) FROM trace_object_versions GROUP BY project_id")}
    out = []
    for p in projects:
        n, last = counts.get(p["id"], (0, None))
        out.append({"id": p["id"], "title": p["title"], "releases": n, "last_release_at": last})
    return {"projects": out}


def project_overview(store, project_id: str, limit: int = 50) -> dict:
    """Releases, recent committed revisions (with their seal) and the head fingerprint of a project."""
    with store._lock:
        _require_schema(store)
        p = _project(store, project_id)
        rels = [_release_summary(store, dict(r)) for r in store.conn.execute(
            "SELECT * FROM trace_object_versions WHERE project_id=? ORDER BY published_at DESC", (project_id,))]
        released = {r["revision_id"]: r["label"] for r in rels}
        rows = store.conn.execute(
            "SELECT r.id, r.created_at, r.revision_hash, r.backfilled, r.parent_revision_id, c.tool_name "
            "FROM revisions r LEFT JOIN commands c ON c.id = r.command_id "
            "WHERE r.project_id=? AND r.status='committed' ORDER BY r.created_at DESC, r.rowid DESC LIMIT ?",
            (project_id, max(1, min(int(limit), 500)))).fetchall()
        total = store.conn.execute("SELECT COUNT(*) FROM revisions WHERE project_id=? AND status='committed'",
                                   (project_id,)).fetchone()[0]
        objects = [r[0] for r in store.conn.execute("SELECT code FROM trace_objects WHERE project_id=? ORDER BY code",
                                                    (project_id,))]
    revisions = [{"id": r["id"], "created_at": r["created_at"], "tool": r["tool_name"] or ("create" if not
                  r["parent_revision_id"] else ""), "revision_hash": r["revision_hash"],
                  "short": I.short(r["revision_hash"]), "sealed": bool(r["revision_hash"]),
                  "backfilled": bool(r["backfilled"]), "head": r["id"] == p["head_revision_id"],
                  "release": released.get(r["id"])} for r in rows]
    return {"project": {"id": p["id"], "title": p["title"], "head_revision_id": p["head_revision_id"],
                        "archived": p["archived_at"] is not None},
            "releases": rels, "revisions": revisions, "revisions_total": total, "objects": objects,
            "default_object_code": objects[0] if objects else default_object_code(p["title"]),
            "next_version_label": _next_label(rels, objects[0] if objects else default_object_code(p["title"]))}


def _next_label(rels: list, code: str) -> str:
    nums = [int(m.group(1)) for r in rels if r["object_code"] == code
            for m in [re.fullmatch(r"V(\d+)", r["version_label"])] if m]
    return f"V{max(nums) + 1 if nums else 1}"


def integrity_report(store, project_id: str, deep: bool = False) -> dict:
    with store._lock:
        _project(store, project_id)
        try:
            return I.verify_project(store.conn, project_id, deep=deep)
        except I.IntegrityError as exc:
            raise ApiError(E.INTERNAL, str(exc)) from exc


def release_detail(store, release_id: str) -> dict:
    with store._lock:
        _require_schema(store)
        r = _release_row(store, release_id)
        header = json.loads(r["header_json"])
        ev = store.conn.execute("SELECT envelope_json, event_hash FROM trace_events WHERE id=?",
                                (r["event_id"],)).fetchone()
        envelope = json.loads(ev[0]) if ev else None
        chain = I.verify_chain(store.conn, r["revision_id"], deep=True)
        head = _project(store, r["project_id"])["head_revision_id"]
        later = store.conn.execute("SELECT COUNT(*) FROM revisions WHERE project_id=? AND status='committed' AND "
                                   "created_at > (SELECT created_at FROM revisions WHERE id=?)",
                                   (r["project_id"], r["revision_id"])).fetchone()[0]
        summary = _release_summary(store, r)
    checks = {
        "release_hash": I.hash_obj(header) == r["release_hash"],
        "event_hash": bool(envelope) and event_hash(envelope) == envelope.get("event_hash") == (ev[1] if ev else None),
        "revision_hash": header.get("revision", {}).get("revision_hash") == r["revision_hash"],
        "chain": chain["ok"],
    }
    return {"release": summary, "header": header, "event": envelope, "checks": checks, "ok": all(checks.values()),
            "chain": chain, "head_revision_id": head, "is_head": head == r["revision_id"], "later_revisions": later,
            "signatures": [], "anchoring": {"status": "none", "note": "RFC 3161 anchoring arrives in lot 4"}}


def list_releases(store, project_id: str) -> dict:
    with store._lock:
        _require_schema(store)
        _project(store, project_id)
        return {"releases": [_release_summary(store, dict(r)) for r in store.conn.execute(
            "SELECT * FROM trace_object_versions WHERE project_id=? ORDER BY published_at DESC", (project_id,))]}


def release_document(store, release_id: str, n: int) -> tuple:
    """(bytes, mime, file name) of a reference document, regenerated and checked against the release."""
    with store._lock:
        _require_schema(store)
        r = _release_row(store, release_id)
        header = json.loads(r["header_json"])
        snap = store.conn.execute("SELECT snapshot_qet FROM revisions WHERE id=?", (r["revision_id"],)).fetchone()
        title = header["project"]["title"]
    if snap is None:
        raise ApiError(E.NOT_FOUND, "the released revision no longer exists")
    recorded = {d["n"]: d for d in header["documents"]}
    if n not in recorded:
        raise ApiError(E.NOT_FOUND, f"no document {n} in release {release_id}")
    doc = next((d for d in _documents(snap[0], title) if d["n"] == n), None)
    if doc is None or doc["content_hash"] != recorded[n]["content_hash"]:
        raise ApiError(E.STRUCTURAL_CONFLICT, "the document regenerated from the revision no longer matches the "
                                              "fingerprint recorded at publication (revision or generator changed)")
    return doc["data"], doc["mime"], recorded[n]["name"]


def proof(store, release_id: str) -> dict:
    """Self-contained proof of a release: release header, sealed header of the revision, event envelope.
    Each fingerprint can be recomputed with integrity.py alone (RFC 8785 + SHA-256)."""
    with store._lock:
        _require_schema(store)
        r = _release_row(store, release_id)
        seal = store.conn.execute("SELECT seal_json FROM revisions WHERE id=?", (r["revision_id"],)).fetchone()
        ev = store.conn.execute("SELECT envelope_json FROM trace_events WHERE id=?", (r["event_id"],)).fetchone()
    return {
        "format": PROOF_FORMAT,
        "release_id": r["id"],
        "release_hash": r["release_hash"],
        "release": json.loads(r["header_json"]),
        "revision_seal": json.loads(seal[0]) if seal and seal[0] else None,
        "event": json.loads(ev[0]) if ev else None,
        "anchors": [],
        "how_to_verify": "release_hash = sha256(JCS(release)); release.revision.revision_hash = "
                         "sha256(JCS(revision_seal)); event.event_hash = sha256(JCS(event without event_hash and "
                         "signatures)); each document: sha256(bytes) = release.documents[i].content_hash",
    }


# ------------------------------------------------------------------ publication

def publish_release(store, project_id: str, body: dict) -> dict:
    """Freezes a committed revision as a version of an object. Without ``confirm`` nothing is written: the
    preview (fingerprints, documents, DRC) is returned with APPROVAL_REQUIRED semantics (``needs_confirm``)."""
    if not isinstance(body, dict):
        _bad("JSON object expected")
    code = _clean(body.get("object_code"), MAX_CODE, "object_code")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+=/-]*", code):
        _bad("object_code: letters, digits and . _ + = / - only (e.g. ARM-001)")
    label = _clean(body.get("version_label"), MAX_LABEL, "version_label")
    comment = _clean(body.get("comment"), 2000, "comment", required=False)
    user = _clean(body.get("user"), 200, "user", required=False)
    confirm = body.get("confirm") is True
    if confirm and not user:
        _bad("the name of the person who publishes is required (validator)")

    with store._lock:
        _require_schema(store)
        p = _project(store, project_id)
        if p["archived_at"] is not None:
            _bad("project in the recycle bin")
        revision_id = body.get("revision_id") or p["head_revision_id"]
        rev = store.conn.execute("SELECT id, project_id, status, snapshot_qet, revision_hash, seal_json FROM "
                                 "revisions WHERE id=?", (revision_id,)).fetchone()
        if rev is None or rev["project_id"] != project_id:
            raise ApiError(E.NOT_FOUND, f"no such revision in this project: {revision_id}")
        if rev["status"] != "committed":
            _bad(f"revision {revision_id} is {rev['status']}: only a committed revision can be published")
        if not rev["revision_hash"]:  # database older than lot 0 and never backfilled
            try:
                I.seal_revision(store.conn, revision_id)
                store.conn.commit()
            except I.IntegrityError as exc:
                store.conn.rollback()
                raise ApiError(E.INTERNAL, f"revision cannot be sealed: {exc}") from exc
            rev = store.conn.execute("SELECT id, project_id, status, snapshot_qet, revision_hash, seal_json FROM "
                                     "revisions WHERE id=?", (revision_id,)).fetchone()
        chain = I.verify_chain(store.conn, revision_id, deep=True)
        obj = store.conn.execute("SELECT id FROM trace_objects WHERE project_id=? AND code=?",
                                 (project_id, code)).fetchone()
        if obj is not None and store.conn.execute("SELECT 1 FROM trace_object_versions WHERE object_id=? AND "
                                                  "version_label=?", (obj["id"], label)).fetchone():
            raise ApiError(E.STRUCTURAL_CONFLICT, f"{code}-{label} is already published: choose another version")
        if store.conn.execute("SELECT 1 FROM trace_object_versions WHERE revision_id=? AND object_id IN "
                              "(SELECT id FROM trace_objects WHERE code=? AND project_id=?)",
                              (revision_id, code, project_id)).fetchone():
            raise ApiError(E.STRUCTURAL_CONFLICT, f"this revision is already published as a version of {code}")
        snapshot, revision_hash = rev["snapshot_qet"], rev["revision_hash"]
        seal = json.loads(rev["seal_json"])
    if not chain["ok"]:
        raise ApiError(E.STRUCTURAL_CONFLICT, "integrity check failed: " +
                       "; ".join(f'{x["code"]} ({x["revision_id"]})' for x in chain["problems"][:5]))
    errors = _drc_errors(store, project_id, revision_id)
    docs = _documents(snapshot, p["title"])
    ruleset = I.drc_ruleset()
    preview = {
        "object_code": code, "version_label": label, "label": f"{code}-{label}", "revision_id": revision_id,
        "revision_hash": revision_hash, "short": I.short(revision_hash), "state_root": seal.get("state_root"),
        "layout_root": seal.get("layout_root"), "chain_checked": chain["checked"],
        "backfilled": bool(seal.get("backfilled")), "drc_errors": errors, "documents": [_public_doc(d) for d in docs],
    }
    if errors:
        return {"published": False, "blocked": True, "preview": preview,
                "errors": [{"code": E.DRC_BLOCKING, "message": f"{len(errors)} DRC error(s): correct them in "
                                                                 "EtapX Schematic, then publish a new revision"}]}
    if not confirm:
        return {"published": False, "needs_confirm": True, "preview": preview}

    now = time.time()
    with store._lock:
        try:
            ref = I.actor_ref(store.conn, user)
            obj = store.conn.execute("SELECT id FROM trace_objects WHERE project_id=? AND code=?",
                                     (project_id, code)).fetchone()  # again, under the lock
            if obj is None:
                obj_id = _id("tobj")
                store.conn.execute("INSERT INTO trace_objects(id, project_id, code, kind, level, created_at) "
                                   "VALUES (?,?,?,?,?,?)", (obj_id, project_id, code, "definition", "N3", now))
            else:
                obj_id = obj["id"]
            if store.conn.execute("SELECT 1 FROM trace_object_versions WHERE object_id=? AND version_label=?",
                                  (obj_id, label)).fetchone():
                raise ApiError(E.STRUCTURAL_CONFLICT, f"{code}-{label} is already published")
            if store.conn.execute("SELECT head_revision_id FROM projects WHERE id=?", (project_id,)).fetchone() \
                    is None:
                raise ApiError(E.NOT_FOUND, "project deleted meanwhile")
            store.conn.execute(
                "INSERT INTO trace_actors(actor_ref, display_name, updated_at) VALUES (?,?,?) ON CONFLICT(actor_ref) "
                "DO UPDATE SET display_name=excluded.display_name, updated_at=excluded.updated_at", (ref, user, now))
            release_id, event_id = _id("rel"), _id("evt")
            header = {
                "v": RELEASE_FORMAT,
                "release_id": release_id,
                "object": {"code": code, "kind": "definition", "level": "N3"},
                "version_label": label,
                "project": {"id": project_id, "title": p["title"]},
                "revision": {"id": revision_id, "revision_hash": revision_hash,
                             "state_root": seal.get("state_root"), "layout_root": seal.get("layout_root"),
                             "entity_count": seal.get("entity_count"), "backfilled": bool(seal.get("backfilled"))},
                "scope": {"kind": "project"},
                "documents": [{k: d[k] for k in ("n", "name", "kind", "mime", "diagram_id", "size", "content_hash")}
                              for d in docs],
                "drc": {"errors": 0, "ruleset_version": ruleset["ruleset_version"],
                        "ruleset_hash": ruleset["ruleset_hash"]},
                "generator_version": I.engine_version(),
                "published_by": ref,
                "published_at": _iso(now),
                "comment_hash": I.hash_obj(comment) if comment else None,
            }
            release_hash = I.hash_obj(header)
            prev = store.conn.execute("SELECT event_hash FROM trace_events WHERE subject_id=? ORDER BY seq DESC "
                                      "LIMIT 1", (code_subject(project_id, code),)).fetchone()
            evidence = []
            for d in docs:
                evd = _id("evd")
                evidence.append({"evidence_id": evd, "hash": d["content_hash"]})
                store.conn.execute(
                    "INSERT INTO trace_evidence(id, event_id, release_id, n, name, kind, mime, size, content_hash, "
                    "diagram_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (evd, event_id, release_id, d["n"], d["name"], d["kind"], d["mime"], d["size"],
                     d["content_hash"], d["diagram_id"]))
            envelope = _event_envelope(
                event_id, {"object_id": code, "level": "N3", "project_id": project_id},
                [{"role": "approved_version", "ref": f"{code}-{label}", "hash": release_hash},
                 {"role": "revision", "ref": revision_id, "hash": revision_hash}],
                ref, {"release_id": release_id, "version_label": label, "documents": len(docs)},
                evidence, prev[0] if prev else None, now, now)
            store.conn.execute(
                "INSERT INTO trace_events(id, event_type, subject_id, envelope_json, prev_event_hash, event_hash, "
                "recorded_at) VALUES (?,?,?,?,?,?,?)",
                (event_id, EVENT_RELEASE, code_subject(project_id, code), I.canonical_text(envelope),
                 envelope["prev_event_hash"], envelope["event_hash"], now))
            store.conn.execute(
                "INSERT INTO trace_object_versions(id, object_id, project_id, version_label, revision_id, "
                "revision_hash, header_json, release_hash, event_id, comment, published_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (release_id, obj_id, project_id, label, revision_id, revision_hash, I.canonical_text(header),
                 release_hash, event_id, comment, now))
            store.conn.commit()
        except Exception:
            store.conn.rollback()
            raise
    return {"published": True, "release": release_detail(store, release_id)["release"], "preview": preview}


def code_subject(project_id: str, code: str) -> str:
    return f"{project_id}/{code}"


# ------------------------------------------------------------------ verification

_HEX = re.compile(r"(?:sha256:)?([0-9a-f]{%d,64})" % MIN_PREFIX)


def _match_hash(store, value: str, exact: bool) -> list:
    """Releases, documents and revisions whose fingerprint is (or starts with) value."""
    like = value if exact else value + "%"
    op = "=" if exact else "LIKE"
    out = []
    for r in store.conn.execute(f"SELECT * FROM trace_object_versions WHERE release_hash {op} ?", (like,)):
        out.append({"kind": "release", "release_id": r["id"]})
    for r in store.conn.execute(f"SELECT release_id, n, name, content_hash FROM trace_evidence WHERE content_hash "
                                f"{op} ?", (like,)):
        out.append({"kind": "document", "release_id": r["release_id"], "n": r["n"], "name": r["name"],
                    "content_hash": r["content_hash"]})
    for r in store.conn.execute(f"SELECT id, project_id FROM revisions WHERE revision_hash {op} ?", (like,)):
        out.append({"kind": "revision", "revision_id": r["id"], "project_id": r["project_id"]})
    return out


def _match_state(store, state_root: str) -> list:
    out = []
    for r in store.conn.execute("SELECT id, project_id FROM revisions WHERE state_root=? AND status='committed' "
                                "ORDER BY created_at", (state_root,)):
        out.append({"kind": "state", "revision_id": r["id"], "project_id": r["project_id"]})
    return out


def _verify_proof(store, doc: dict) -> dict:
    checks = {}
    rel = doc.get("release") or {}
    checks["release_hash"] = I.hash_obj(rel) == doc.get("release_hash")
    seal = doc.get("revision_seal")
    checks["revision_seal"] = bool(seal) and I.hash_obj(seal) == (rel.get("revision") or {}).get("revision_hash")
    ev = doc.get("event") or {}
    checks["event_hash"] = bool(ev) and event_hash(ev) == ev.get("event_hash")
    checks["event_links_release"] = any(x.get("hash") == doc.get("release_hash") for x in ev.get("related") or [])
    row = store.conn.execute("SELECT id FROM trace_object_versions WHERE release_hash=?",
                             (doc.get("release_hash") or "",)).fetchone()
    checks["known_here"] = row is not None
    return {"checks": checks, "release_id": row[0] if row else None}


def _describe(store, m: dict) -> dict:
    """Adds what a person needs to read a match: release label, date, project, chain status."""
    if m.get("release_id"):
        r = _release_row(store, m["release_id"])
        m["release"] = _release_summary(store, r)
        m["revision_id"] = r["revision_id"]
        m["project_id"] = r["project_id"]
    rid = m.get("revision_id")
    if rid:
        rev = store.conn.execute("SELECT created_at, revision_hash, project_id FROM revisions WHERE id=?",
                                 (rid,)).fetchone()
        if rev is not None:
            m["revision_created_at"] = rev["created_at"]
            m["revision_short"] = I.short(rev["revision_hash"])
            pt = store.conn.execute("SELECT title FROM projects WHERE id=?", (rev["project_id"],)).fetchone()
            m["project_title"] = pt[0] if pt else ""
            if not m.get("release"):
                rels = [_release_summary(store, dict(x)) for x in store.conn.execute(
                    "SELECT * FROM trace_object_versions WHERE revision_id=?", (rid,))]
                if rels:
                    m["releases"] = rels
            chain = I.verify_chain(store.conn, rid, deep=True)
            m["chain"] = {"ok": chain["ok"], "checked": chain["checked"], "problems": chain["problems"][:10]}
    return m


def verify(store, body: dict) -> dict:
    """What is this? ``data`` (base64 of a file: document, project file, proof .json) or ``text`` (a
    fingerprint, its short form, a release id). Signatures and anchoring: none in v1 (lots 3, 4)."""
    if not isinstance(body, dict):
        _bad("JSON object expected")
    text = body.get("text")
    data_b64 = body.get("data")
    name = _clean(body.get("name"), 255, "name", required=False)
    if not text and not data_b64:
        _bad("give a file (data) or a fingerprint (text)")
    result = {"input": {"name": name}, "matches": [], "proof": None, "signatures": [],
              "anchoring": {"status": "none", "note": "RFC 3161 anchoring arrives in lot 4"}}
    with store._lock:
        _require_schema(store)
        if data_b64:
            if not isinstance(data_b64, str):
                _bad("data must be base64 text")
            try:
                data = base64.b64decode(data_b64, validate=True)
            except (binascii.Error, ValueError):
                _bad("data is not valid base64")
            if len(data) > MAX_VERIFY_BYTES:
                _bad(f"file larger than {MAX_VERIFY_BYTES // (1024 * 1024)} MB")
            h = I.digest(data)
            result["input"].update(kind="file", size=len(data), content_hash=h, short=I.short(h))
            result["matches"] = _match_hash(store, h, exact=True)
            parsed = None
            if data[:1] in (b"{", b"[") or data[:3] == b"\xef\xbb\xbf":
                try:
                    parsed = json.loads(data.decode("utf-8-sig"))
                except (UnicodeDecodeError, ValueError):
                    parsed = None
            if isinstance(parsed, dict) and parsed.get("format") == PROOF_FORMAT:
                result["input"]["kind"] = "proof"
                pv = _verify_proof(store, parsed)
                result["proof"] = pv
                if pv["release_id"]:
                    result["matches"].append({"kind": "release", "release_id": pv["release_id"]})
            elif not result["matches"] and b"<project" in data[:4096]:
                # a project file that is not byte-identical: compare the electrical content (state_root)
                try:
                    from qet_parser.exporter import to_string
                    from qet_parser.parser import parse_string

                    roots = I.snapshot_roots(to_string(parse_string(data.decode("utf-8-sig"))))[1]
                    result["input"]["state_root"] = roots["state_root"]
                    result["matches"] = _match_state(store, roots["state_root"])
                except Exception:  # not a readable project: simply no match
                    pass
        else:
            if not isinstance(text, str):
                _bad("text must be a string")
            t = text.strip()
            result["input"].update(kind="text", text=t[:200])
            low = t.lower()
            if re.fullmatch(r"rel_[0-9a-f]{12}", low):
                if store.conn.execute("SELECT 1 FROM trace_object_versions WHERE id=?", (low,)).fetchone():
                    result["matches"] = [{"kind": "release", "release_id": low}]
            else:
                m = _HEX.search(low)
                if not m:
                    _bad(f"not a fingerprint: give at least {MIN_PREFIX} hexadecimal characters, or a release id")
                hexpart = m.group(1)
                full = len(hexpart) == 64
                result["matches"] = _match_hash(store, I.HASH_PREFIX + hexpart, exact=full)
        seen, uniq = set(), []
        for mt in result["matches"]:
            key = (mt["kind"], mt.get("release_id"), mt.get("revision_id"), mt.get("n"))
            if key not in seen:
                seen.add(key)
                uniq.append(_describe(store, dict(mt)))
        result["matches"] = uniq[:20]
    result["found"] = bool(result["matches"])
    ok_chain = all(m.get("chain", {}).get("ok", True) for m in result["matches"])
    ok_proof = result["proof"] is None or all(v for k, v in result["proof"]["checks"].items() if k != "known_here")
    result["ok"] = result["found"] and ok_chain and ok_proof
    return result
