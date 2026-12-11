"""The model: the business objects of an installation and their relations (lot 1, the foundation).

See GLOSSARY.md, docs/adr/0001 and 0002, docs/conception/modele.md.

- ONE model per hierarchy of projects: it belongs to the highest-level project (the root, no parent;
  project_meta.parent_id). No sub-project has a model of its own: every project of the hierarchy brings
  a contribution (objects and relations added, modified, deleted -- including objects another project
  created) and every object keeps its project of origin. The model of a project is therefore read from
  the objects whose project of origin is in the same hierarchy: moving a project under another parent
  moves its objects with it.
- An object keeps its identity whatever changes (renamed, new characteristics: the same object).
- Storage: the current state (model_objects, model_relations; deleted_at = deleted) and the journal of
  every change (model_changes: who, when, from which source, before -> after), append-only. The change
  report, the impact report and the conflicts between contributions (lot 3) are read from the journal.
  model_changes.version stays NULL: lot 1 is the "everything in progress" mode (decision A) -- every
  project writes straight into the common model; publishing starts with lot 3.
- The functions ("=") and locations ("+") of EtapX Model (fl_nodes, warehouse.py) are mirrored here:
  each write of fl_nodes reconciles the objects of its project (sync_fl_nodes); link "fl:<id>".
- Lot 2, "Mise à jour du modèle": the digital mock-ups (3D models) write their objects and relations
  (update_from_mockup, link "m3d:<mock-up>:<node>"); a gap with what another source changed goes into an
  impact report (model_impacts) the person decides.

Every function runs under the store's lock and commits (or rolls back) on its own.
"""

from __future__ import annotations

import json
import re
import secrets
import time
from typing import Optional

from . import errors as E
from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS model_objects (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    origin_project_id TEXT NOT NULL,
    link TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    deleted_at REAL
);
CREATE INDEX IF NOT EXISTS model_objects_origin ON model_objects(origin_project_id);
CREATE UNIQUE INDEX IF NOT EXISTS model_objects_link ON model_objects(link) WHERE link <> '';
CREATE TABLE IF NOT EXISTS model_relations (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    origin_project_id TEXT NOT NULL,
    data_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    deleted_at REAL
);
CREATE INDEX IF NOT EXISTS model_relations_source ON model_relations(source_id);
CREATE INDEX IF NOT EXISTS model_relations_target ON model_relations(target_id);
CREATE INDEX IF NOT EXISTS model_relations_origin ON model_relations(origin_project_id);
CREATE TABLE IF NOT EXISTS model_changes (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    project_id TEXT NOT NULL,
    target TEXT NOT NULL,
    target_id TEXT NOT NULL,
    op TEXT NOT NULL,
    before_json TEXT,
    after_json TEXT,
    actor_json TEXT NOT NULL DEFAULT '{}',
    source TEXT NOT NULL DEFAULT '',
    command_id TEXT NOT NULL DEFAULT '',
    version INTEGER
);
CREATE INDEX IF NOT EXISTS model_changes_project ON model_changes(project_id, seq);
CREATE INDEX IF NOT EXISTS model_changes_target ON model_changes(target_id, seq);
CREATE TABLE IF NOT EXISTS model_impacts (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    mockup_id TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open',
    items_json TEXT NOT NULL DEFAULT '[]',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    closed_at REAL
);
CREATE INDEX IF NOT EXISTS model_impacts_project ON model_impacts(project_id, status);
CREATE INDEX IF NOT EXISTS model_impacts_mockup ON model_impacts(mockup_id, status);
"""

# the kinds of business objects (GLOSSARY.md), and the sub-categories of an environment (x_..., scene_identify)
OBJECT_KINDS = ("function", "location", "equipment", "terminal_strip", "terminal", "cable", "wire", "connector",
                "rail", "mounting_plate", "duct", "accessory", "link", "potential")
_SUBCATEGORY = re.compile(r"^x_[a-z0-9_]{1,40}$")
# relation kinds: source -> target
RELATION_KINDS = ("mounted_on",   # an object mounted on a support (equipment -> rail)
                  "located_in",   # an object in a location
                  "part_of",      # an object part of a function (or of another object: a terminal of its strip)
                  "connects",     # a link / wire / cable -> one of its connection points
                  "member_of")    # a connection point -> its potential
SOURCES = ("", "input", "model3d", "s3d", "study", "schematic", "fl_nodes", "assistant", "api")
OPS = ("add", "modify", "delete")
MAX_DATA = 20000
MAX_CHANGES = 2000


def ensure_schema(conn) -> None:
    fresh = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='model_objects'").fetchone() is None
    conn.executescript(SCHEMA)
    if fresh and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fl_nodes'").fetchone():
        # a database made before the model: its functions and locations become objects of the model
        for (pid,) in conn.execute("SELECT DISTINCT project_id FROM fl_nodes").fetchall():
            sync_fl_nodes(conn, pid, commit=False)
    conn.commit()


def _bad(msg: str):
    raise ApiError(E.VALIDATION_ERROR, msg)


def _new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(6)}"


def _dumps(v) -> Optional[str]:
    return None if v is None else json.dumps(v, ensure_ascii=False, sort_keys=True)


# ---------------------------------------------------------------------- the hierarchy

def _parents(conn) -> dict:
    """{project_id: parent_id} of every project (EtapX Manage, project_meta.parent_id)."""
    out = {r[0]: "" for r in conn.execute("SELECT id FROM projects")}
    try:
        rows = conn.execute("SELECT project_id, data_json FROM project_meta").fetchall()
    except Exception:  # noqa: BLE001 -- a database without project_meta
        rows = []
    for pid, data in rows:
        try:
            out[pid] = (json.loads(data or "{}") or {}).get("parent_id") or ""
        except (ValueError, TypeError, AttributeError):
            out[pid] = ""
    return out


def hierarchy(conn, project_id: str) -> tuple:
    """-> (root project id, [every project of its hierarchy]): the model of project_id is the model of root."""
    parents = _parents(conn)
    if project_id not in parents:
        raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
    root, seen = project_id, {project_id}
    while parents.get(root) and parents[root] in parents and parents[root] not in seen:
        root = parents[root]
        seen.add(root)
    kids: dict = {}
    for p, par in parents.items():
        kids.setdefault(par, []).append(p)
    members, todo = [], [root]
    while todo:
        p = todo.pop()
        if p in members:
            continue
        members.append(p)
        todo.extend(k for k in kids.get(p, []) if k != p)
    return root, members


# ---------------------------------------------------------------------- views

def _obj_view(r) -> dict:
    return {"id": r["id"], "kind": r["kind"], "origin_project_id": r["origin_project_id"],
            "data": json.loads(r["data_json"] or "{}"), "created_at": r["created_at"], "updated_at": r["updated_at"],
            **({"deleted_at": r["deleted_at"]} if r["deleted_at"] else {})}


def _rel_view(r) -> dict:
    return {"id": r["id"], "kind": r["kind"], "source": r["source_id"], "target": r["target_id"],
            "origin_project_id": r["origin_project_id"], "data": json.loads(r["data_json"] or "{}"),
            "created_at": r["created_at"], "updated_at": r["updated_at"],
            **({"deleted_at": r["deleted_at"]} if r["deleted_at"] else {})}


def _obj_state(r) -> dict:  # what the journal keeps of an object (before / after)
    return {"kind": r["kind"], "origin_project_id": r["origin_project_id"], "data": json.loads(r["data_json"] or "{}")}


def _rel_state(r) -> dict:
    return {"kind": r["kind"], "source": r["source_id"], "target": r["target_id"],
            "origin_project_id": r["origin_project_id"], "data": json.loads(r["data_json"] or "{}")}


def _in(members) -> str:
    return ",".join("?" * len(members))


def view(store, project_id: str, kinds=None, include_deleted: bool = False) -> dict:
    """The model a project belongs to: every object and relation of its hierarchy."""
    with store._lock:
        root, members = hierarchy(store.conn, project_id)
        live = "" if include_deleted else " AND deleted_at IS NULL"
        q, args = f"SELECT * FROM model_objects WHERE origin_project_id IN ({_in(members)}){live}", list(members)
        if kinds:
            q += f" AND kind IN ({_in(kinds)})"
            args += list(kinds)
        objects = [_obj_view(r) for r in store.conn.execute(q + " ORDER BY kind, created_at", args)]
        rels = [_rel_view(r) for r in store.conn.execute(
            f"SELECT * FROM model_relations WHERE origin_project_id IN ({_in(members)}){live} ORDER BY kind, created_at", members)]
        if kinds:
            ids = {o["id"] for o in objects}
            rels = [r for r in rels if r["source"] in ids or r["target"] in ids]
        counts: dict = {}
        for o in objects:
            if "deleted_at" not in o:
                counts[o["kind"]] = counts.get(o["kind"], 0) + 1
        return {"root_project_id": root, "projects": members, "counts": counts, "objects": objects, "relations": rels}


def _change_view(r) -> dict:
    return {"seq": r["seq"], "at": r["at"], "project_id": r["project_id"], "target": r["target"], "target_id": r["target_id"],
            "op": r["op"], "before": json.loads(r["before_json"]) if r["before_json"] else None,
            "after": json.loads(r["after_json"]) if r["after_json"] else None, "actor": json.loads(r["actor_json"] or "{}"),
            "source": r["source"], "command_id": r["command_id"], "version": r["version"]}


def object_by_link(store, project_id: str, link: str) -> Optional[dict]:
    """The object of the model a source object is linked to ("m3d:<mock-up>:<node>": a 3D object of EtapX 3DInsight),
    with its relations, its history and the objects at the other end of its relations {id: {kind, label}} -- or None
    (not in the model: not validated, or reset). User request 2026-12-11: "la vue 3D doit lire le modèle"."""
    with store._lock:
        _, members = hierarchy(store.conn, project_id)
        r = store.conn.execute(f"SELECT id FROM model_objects WHERE link=? AND deleted_at IS NULL AND origin_project_id IN ({_in(members)})",
                               (link, *members)).fetchone()
    if r is None:
        return None
    out = get_object(store, project_id, r[0])
    ends = {x["target"] for x in out["relations"]} | {x["source"] for x in out["relations"]}
    ends.discard(r[0])
    rel = {}
    with store._lock:
        for e in sorted(ends):
            o = store.conn.execute("SELECT id, kind, origin_project_id, data_json FROM model_objects WHERE id=?", (e,)).fetchone()
            if o is not None:
                d = json.loads(o["data_json"] or "{}")
                rel[e] = {"kind": o["kind"], "origin_project_id": o["origin_project_id"],
                          "label": d.get("code") or d.get("reference") or d.get("tag") or (d.get("view") or {}).get("label") or d.get("name") or e,
                          "name": d.get("label") or d.get("name") or "", "mockup_id": d.get("mockup_id"),
                          # its 3D node -- a terminal strip deduced from its terminals ("strip:<code>") has none of its own:
                          # its first terminal shows it
                          "node": d.get("node") if str(d.get("node") or "").isdigit() else (d.get("view") or {}).get("index")}
    out["related"] = rel
    return out


def object_by_links(store, project_id: str, links: list) -> tuple:
    """The first of links (the node clicked in EtapX 3DInsight, then its parents) that is an object of the model:
    (object, link) or (None, None) -- a click on a piece of an object shows the object (user report 2026-12-11)."""
    for link in [x for x in links if x][:16]:
        got = object_by_link(store, project_id, link)
        if got is not None:
            return got, link
    return None, None


def get_object(store, project_id: str, object_id: str) -> dict:
    """An object of the model of project_id, its relations and its history (oldest first)."""
    with store._lock:
        _, members = hierarchy(store.conn, project_id)
        r = store.conn.execute("SELECT * FROM model_objects WHERE id=?", (object_id,)).fetchone()
        if r is None or r["origin_project_id"] not in members:
            raise ApiError(E.NOT_FOUND, f"no such object in this model: {object_id}")
        out = _obj_view(r)
        out["relations"] = [_rel_view(x) for x in store.conn.execute(
            "SELECT * FROM model_relations WHERE (source_id=? OR target_id=?) AND deleted_at IS NULL ORDER BY kind", (object_id, object_id))]
        out["history"] = [_change_view(x) for x in store.conn.execute(
            "SELECT * FROM model_changes WHERE target_id=? ORDER BY seq", (object_id,))]
        return out


def changes(store, project_id: str, own: bool = False, since: int = 0, limit: int = 200) -> dict:
    """The journal of the model of project_id (newest first); own: the contribution of project_id only."""
    with store._lock:
        root, members = hierarchy(store.conn, project_id)
        who = [project_id] if own else members
        rows = store.conn.execute(
            f"SELECT * FROM model_changes WHERE project_id IN ({_in(who)}) AND seq > ? ORDER BY seq DESC LIMIT ?",
            [*who, int(since or 0), max(1, min(int(limit or 200), 2000))]).fetchall()
        return {"root_project_id": root, "changes": [_change_view(r) for r in rows]}


# ---------------------------------------------------------------------- writes

def _kind(v) -> str:
    if v in OBJECT_KINDS or (isinstance(v, str) and _SUBCATEGORY.match(v)):
        return v
    _bad(f"object kind must be one of {', '.join(OBJECT_KINDS)} or a sub-category x_...")


def _data(v, what: str) -> dict:
    if v is None:
        return {}
    if not isinstance(v, dict):
        _bad(f"{what}: data must be an object")
    if len(json.dumps(v, ensure_ascii=False)) > MAX_DATA:
        _bad(f"{what}: data larger than {MAX_DATA} characters")
    return v


def _merge(cur: dict, patch: dict) -> dict:
    out = dict(cur)
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = v
    return out


def _journal(conn, project_id, target, target_id, op, before, after, actor, source, command_id, now) -> None:
    conn.execute("INSERT INTO model_changes(at, project_id, target, target_id, op, before_json, after_json, actor_json, source, command_id) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?)",
                 (now, project_id, target, target_id, op, _dumps(before), _dumps(after),
                  json.dumps(actor or {}, ensure_ascii=False), source, command_id or ""))


def _apply(conn, project_id: str, members, items, actor: dict, source: str, command_id: str) -> list:
    """The changes, in order, in the current transaction (no commit). Objects added in the batch may be
    named by their "ref" ("@ref") in the next changes."""
    now, refs, out = time.time(), {}, []

    def ref(v, what):
        if isinstance(v, str) and v.startswith("@"):
            if v[1:] not in refs:
                _bad(f"{what}: unknown reference {v}")
            return refs[v[1:]]
        return v

    def live_obj(oid, what):
        r = conn.execute("SELECT * FROM model_objects WHERE id=?", (oid,)).fetchone()
        if r is None or r["origin_project_id"] not in members or r["deleted_at"]:
            _bad(f"{what}: no such object in this model: {oid}")
        return r

    for n, it in enumerate(items, 1):
        what = f"change {n}"
        if not isinstance(it, dict) or it.get("op") not in OPS or ("object" in it) == ("relation" in it):
            _bad(f"{what}: {{op: add | modify | delete, object | relation}} expected")
        op = it["op"]
        if "object" in it:
            o = it["object"] if isinstance(it["object"], dict) else _bad(f"{what}: object must be an object")
            if op == "add":
                kind, data = _kind(o.get("kind")), _data(o.get("data"), what)
                oid = _new_id("mo")
                conn.execute("INSERT INTO model_objects(id, kind, origin_project_id, link, data_json, created_at, updated_at) "
                             "VALUES (?,?,?,?,?,?,?)", (oid, kind, project_id, "", _dumps(data), now, now))
                after = {"kind": kind, "origin_project_id": project_id, "data": data}
                _journal(conn, project_id, "object", oid, "add", None, after, actor, source, command_id, now)
                if o.get("ref"):
                    refs[str(o["ref"])] = oid
                out.append({"op": op, "object": oid})
                continue
            r = live_obj(ref(o.get("id"), what), what)
            before = _obj_state(r)
            if op == "modify":
                kind = _kind(o["kind"]) if "kind" in o else r["kind"]
                data = _merge(before["data"], _data(o.get("data"), what))
                if kind == r["kind"] and data == before["data"]:
                    out.append({"op": op, "object": r["id"], "unchanged": True})
                    continue
                conn.execute("UPDATE model_objects SET kind=?, data_json=?, updated_at=? WHERE id=?", (kind, _dumps(data), now, r["id"]))
                _journal(conn, project_id, "object", r["id"], "modify", before, {**before, "kind": kind, "data": data},
                         actor, source, command_id, now)
            else:  # delete: its relations go with it
                for rel in conn.execute("SELECT * FROM model_relations WHERE (source_id=? OR target_id=?) AND deleted_at IS NULL",
                                        (r["id"], r["id"])).fetchall():
                    conn.execute("UPDATE model_relations SET deleted_at=?, updated_at=? WHERE id=?", (now, now, rel["id"]))
                    _journal(conn, project_id, "relation", rel["id"], "delete", _rel_state(rel), None, actor, source, command_id, now)
                conn.execute("UPDATE model_objects SET deleted_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
                _journal(conn, project_id, "object", r["id"], "delete", before, None, actor, source, command_id, now)
            out.append({"op": op, "object": r["id"]})
            continue
        rl = it["relation"] if isinstance(it["relation"], dict) else _bad(f"{what}: relation must be an object")
        if op == "add":
            kind = rl.get("kind")
            if kind not in RELATION_KINDS:
                _bad(f"{what}: relation kind must be one of {', '.join(RELATION_KINDS)}")
            src, dst = live_obj(ref(rl.get("source"), what), what), live_obj(ref(rl.get("target"), what), what)
            if src["id"] == dst["id"]:
                _bad(f"{what}: a relation links two different objects")
            data, rid = _data(rl.get("data"), what), _new_id("mr")
            conn.execute("INSERT INTO model_relations(id, kind, source_id, target_id, origin_project_id, data_json, created_at, updated_at) "
                         "VALUES (?,?,?,?,?,?,?,?)", (rid, kind, src["id"], dst["id"], project_id, _dumps(data), now, now))
            _journal(conn, project_id, "relation", rid, "add", None,
                     {"kind": kind, "source": src["id"], "target": dst["id"], "origin_project_id": project_id, "data": data},
                     actor, source, command_id, now)
            out.append({"op": op, "relation": rid})
            continue
        r = conn.execute("SELECT * FROM model_relations WHERE id=?", (rl.get("id"),)).fetchone()
        if r is None or r["origin_project_id"] not in members or r["deleted_at"]:
            _bad(f"{what}: no such relation in this model: {rl.get('id')}")
        before = _rel_state(r)
        if op == "modify":
            data = _merge(before["data"], _data(rl.get("data"), what))
            if data == before["data"]:
                out.append({"op": op, "relation": r["id"], "unchanged": True})
                continue
            conn.execute("UPDATE model_relations SET data_json=?, updated_at=? WHERE id=?", (_dumps(data), now, r["id"]))
            _journal(conn, project_id, "relation", r["id"], "modify", before, {**before, "data": data}, actor, source, command_id, now)
        else:
            conn.execute("UPDATE model_relations SET deleted_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
            _journal(conn, project_id, "relation", r["id"], "delete", before, None, actor, source, command_id, now)
        out.append({"op": op, "relation": r["id"]})
    return out


def apply_changes(store, project_id: str, body: dict) -> dict:
    """POST /model/projects/{pid}/changes {changes: [...], source?, author?, command_id?}: the contribution of
    project_id, all or nothing. Any project of the hierarchy may change any object of the model."""
    items = body.get("changes")
    if not isinstance(items, list) or not items:
        _bad("changes: a non-empty list")
    if len(items) > MAX_CHANGES:
        _bad(f"{MAX_CHANGES} changes at most per call")
    source = body.get("source") or "api"
    if source not in SOURCES:
        _bad(f"source must be one of {', '.join(s for s in SOURCES if s)}")
    a = body.get("author") or body.get("actor") or {}
    actor = {"name": str((a or {}).get("name") or "")[:120], "email": str((a or {}).get("email") or "")[:200]} if isinstance(a, dict) else {}
    with store._lock:
        root, members = hierarchy(store.conn, project_id)
        try:
            results = _apply(store.conn, project_id, members, items, actor, source, str(body.get("command_id") or "")[:64])
        except Exception:
            store.conn.rollback()
            raise
        store.conn.commit()
    return {"root_project_id": root, "results": results}


# ---------------------------------------------------------------------- EtapX Model (fl_nodes) mirrored

_FL_KIND = {"plant": "function", "location": "location"}
_FL_DATA = (("code", "code"), ("label", "label"), ("description", "description"), ("plant", "plant"),
            ("reference_id", "reference_id"), ("origin", "origin"), ("model_id", "model3d_id"),
            ("scene_node", "scene_node"), ("source", "identified_from"))


def _fl_state(r) -> tuple:
    data = {k2: r[k1] for k1, k2 in _FL_DATA if r[k1] not in (None, "")}
    if r["kind"] != "location":
        data.pop("plant", None)
    return _FL_KIND.get(r["kind"], "function"), data


def sync_fl_nodes(conn, project_id: str, commit: bool = True) -> int:
    """The functions / locations of project_id (fl_nodes) -> objects of the model (added, modified, deleted,
    journalled with the source "fl_nodes"). -> number of changes."""
    now, actor, n = time.time(), {"module": "warehouse"}, 0
    want = {f"fl:{r['id']}": r for r in conn.execute("SELECT * FROM fl_nodes WHERE project_id=?", (project_id,)).fetchall()}
    have = {r["link"]: r for r in conn.execute(
        "SELECT * FROM model_objects WHERE origin_project_id=? AND link LIKE 'fl:%' AND deleted_at IS NULL", (project_id,)).fetchall()}
    for link, fl in want.items():
        kind, data = _fl_state(fl)
        cur = have.get(link)
        if cur is None:
            old = conn.execute("SELECT id FROM model_objects WHERE link=?", (link,)).fetchone()
            if old is not None:  # a link deleted then back (should not happen): a new object, the old link freed
                conn.execute("UPDATE model_objects SET link='' WHERE id=?", (old[0],))
            oid = _new_id("mo")
            conn.execute("INSERT INTO model_objects(id, kind, origin_project_id, link, data_json, created_at, updated_at) "
                         "VALUES (?,?,?,?,?,?,?)", (oid, kind, project_id, link, _dumps(data), now, now))
            _journal(conn, project_id, "object", oid, "add", None, {"kind": kind, "origin_project_id": project_id, "data": data},
                     actor, "fl_nodes", "", now)
            n += 1
        else:
            before = _obj_state(cur)
            if before["kind"] != kind or before["data"] != data:
                conn.execute("UPDATE model_objects SET kind=?, data_json=?, updated_at=? WHERE id=?", (kind, _dumps(data), now, cur["id"]))
                _journal(conn, project_id, "object", cur["id"], "modify", before, {**before, "kind": kind, "data": data},
                         actor, "fl_nodes", "", now)
                n += 1
    gone = [r for link, r in have.items() if link not in want]
    for r in gone:
        _apply_delete(conn, project_id, r, actor, now)
        n += 1
    if commit and n:
        conn.commit()
    return n


# ---------------------------------------------------------------------- the schematic (EtapX Schematic) in the model
# Every interpretation feeds the model (user decision 2026-12-11): the devices of a project's schematic are objects of
# the model, part of their function and located in their location, so that the tree of EtapX Model is a view of the model.

SCHEMATIC_SOURCE = "schematic"
SCHEMATIC_VERSION = 1  # warehouse.ensure_schematic writes the schematic again when this changes


def _fl_ids(conn, members: list) -> dict:
    """(kind, code) -> id of the function / location objects of the model (a declared one first)."""
    out: dict = {}
    for r in conn.execute(f"SELECT id, kind, link, data_json FROM model_objects WHERE kind IN ('function','location') AND deleted_at IS NULL "
                          f"AND origin_project_id IN ({_in(members)}) ORDER BY CASE WHEN link LIKE 'fl:%' THEN 0 ELSE 1 END, created_at",
                          members).fetchall():
        c = (json.loads(r["data_json"] or "{}") or {}).get("code")
        if c:
            out.setdefault((r["kind"], c), r["id"])
    return out


def sync_schematic(conn, project_id: str, rows: list, commit: bool = True) -> int:
    """rows: [{device_id, reference, folio, diagram_id, function, plant, location}] (qet_parser.tables) -> the objects of
    the model (link "sch:<project>:<device>", kind equipment), part_of their function, located_in their location. A
    function / location the schematic names and the model does not have -> an object of its own
    ("schfl:<project>:<kind>:<code>"), gone once declared (fl_nodes). -> number of changes."""
    now, actor, n = time.time(), {"module": "schematic"}, 0
    _, members = hierarchy(conn, project_id)
    declared = {k for k, _ in conn.execute(f"SELECT kind || ':' || COALESCE(json_extract(data_json, '$.code'), ''), 1 FROM model_objects "
                                            f"WHERE deleted_at IS NULL AND link LIKE 'fl:%' AND origin_project_id IN ({_in(members)})", members)}
    want: dict = {}
    for dv in rows:
        if not dv.get("device_id"):
            continue
        data = {k2: dv.get(k1) for k1, k2 in (("reference", "reference"), ("device_id", "device_id"), ("diagram_id", "diagram_id"),
                                                ("folio", "folio"), ("function", "designation"), ("plant", "function"),
                                                ("location", "location")) if dv.get(k1) not in (None, "")}
        want[f"sch:{project_id}:{dv['device_id']}"] = ("equipment", data)
        for kind, code in (("function", dv.get("plant") or ""), ("location", dv.get("location") or "")):
            if code and f"{kind}:{code}" not in declared:
                want[f"schfl:{project_id}:{kind}:{code}"] = (kind, {"code": code, "source": SCHEMATIC_SOURCE})
    have = {r["link"]: r for r in conn.execute("SELECT * FROM model_objects WHERE deleted_at IS NULL AND (link LIKE ? OR link LIKE ?)",
                                               (f"sch:{project_id}:%", f"schfl:{project_id}:%")).fetchall()}
    for link, (kind, data) in want.items():
        r = have.get(link)
        if r is None:
            _add_object(conn, project_id, link, kind, data, actor, SCHEMATIC_SOURCE, now)
            n += 1
        elif r["kind"] != kind or json.loads(r["data_json"] or "{}") != data:
            _modify_object(conn, project_id, r, kind, data, actor, SCHEMATIC_SOURCE, now)
            n += 1
    for link, r in have.items():
        if link not in want:
            _delete_object(conn, project_id, r, actor, SCHEMATIC_SOURCE, now)
            n += 1
    # its relations (marked {"schematic": project})
    fl = _fl_ids(conn, members)
    live = {r["link"]: r["id"] for r in conn.execute("SELECT id, link FROM model_objects WHERE deleted_at IS NULL AND link LIKE ?",
                                                     (f"sch:{project_id}:%",)).fetchall()}
    mark = _dumps({"schematic": project_id})
    wantr = set()
    for link, (kind, data) in want.items():
        if not link.startswith("sch:") or link not in live:
            continue
        for rk, tk in (("part_of", "function"), ("located_in", "location")):
            dst = fl.get((tk, data.get(tk) or ""))
            if dst:
                wantr.add((rk, live[link], dst))
    haver = {(r["kind"], r["source_id"], r["target_id"]): r for r in conn.execute(
        "SELECT * FROM model_relations WHERE deleted_at IS NULL AND data_json=?", (mark,)).fetchall()}
    for key in wantr - set(haver):
        rid = _new_id("mr")
        conn.execute("INSERT INTO model_relations(id, kind, source_id, target_id, origin_project_id, data_json, created_at, updated_at) "
                     "VALUES (?,?,?,?,?,?,?,?)", (rid, key[0], key[1], key[2], project_id, mark, now, now))
        _journal(conn, project_id, "relation", rid, "add", None, {"kind": key[0], "source": key[1], "target": key[2],
                                                                  "origin_project_id": project_id, "data": {"schematic": project_id}},
                 actor, SCHEMATIC_SOURCE, "", now)
        n += 1
    for key, r in haver.items():
        if key not in wantr:
            conn.execute("UPDATE model_relations SET deleted_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
            _journal(conn, project_id, "relation", r["id"], "delete", _rel_state(r), None, actor, SCHEMATIC_SOURCE, "", now)
            n += 1
    if commit and n:
        conn.commit()
    return n


def _apply_delete(conn, project_id, r, actor, now) -> None:
    for rel in conn.execute("SELECT * FROM model_relations WHERE (source_id=? OR target_id=?) AND deleted_at IS NULL",
                            (r["id"], r["id"])).fetchall():
        conn.execute("UPDATE model_relations SET deleted_at=?, updated_at=? WHERE id=?", (now, now, rel["id"]))
        _journal(conn, project_id, "relation", rel["id"], "delete", _rel_state(rel), None, actor, "fl_nodes", "", now)
    conn.execute("UPDATE model_objects SET deleted_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
    _journal(conn, project_id, "object", r["id"], "delete", _obj_state(r), None, actor, "fl_nodes", "", now)


# ---------------------------------------------------------------------- lot 2: the update of the model
# ("Mise à jour du modèle"): the digital mock-up of a project -- its 3D objects identified by the rules (scene_identify,
# validated classes) and the data its synchronisations gave them (raw_sync, S3D) -- writes its objects and relations into
# the model (source "model3d"). An object stays the mock-up's while nothing else changed it: the mock-up then adds,
# modifies and deletes it directly. An object another source or another project changed since is a gap: the change the
# mock-up brings goes into an impact report and the person decides (apply / keep) -- user decision 2026-12-08 ("si écart
# on fait un rapport d'impact et l'utilisateur décide").

MOCKUP_SOURCE = "model3d"
_SCENE_KIND = {"electromech": "equipment"}  # an identified class -> the kind of the object
_SYNC_KIND = {"device": "equipment", "wire": "wire", "cable": "cable"}  # a synchronised object without a class (routes: no)
_ASPECTS = re.compile(r"^(=[^+\-]*)?(\+[^\-]*)?")


def _m3d_prefix(mockup_id: str) -> str:
    return f"m3d:{mockup_id}:"


def _aspects(tag: str) -> tuple:
    """"=CAB+L1-Q1" -> ("=CAB", "+L1")."""
    m = _ASPECTS.match(str(tag or ""))
    return ((m.group(1) or "") if m else "", (m.group(2) or "") if m else "")


def _object_kind(k) -> str:
    k = _SCENE_KIND.get(k, k)
    return k if k in OBJECT_KINDS or (isinstance(k, str) and _SUBCATEGORY.match(k)) else "equipment"


def _table(conn, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def mockup_state(conn, mockup_id: str) -> tuple:
    """What a digital mock-up (a 3D model, insight_models) says of the model -> (its project or None, {link: (kind, data)},
    [(relation kind, source link, (target kind, target key), data)]). The target of a relation is another object of the
    mock-up ("tag", a tag / code) or a function / location of the model ("function" / "location", a code)."""
    r = conn.execute("SELECT project_id FROM insight_models WHERE id=?", (mockup_id,)).fetchone()
    if r is None or not r[0]:
        return None, {}, []
    pid, pre, objs = r[0], _m3d_prefix(mockup_id), {}
    # a mock-up reset (warehouse.reset_model: its record marked "reset", until "By rules" / "Identify" validates objects
    # again) gives the model nothing, not even the objects of its synchronisations (kept or not) -- user decision
    # 2026-12-10: "un reset doit vider le modèle"
    reset = False
    att_of: dict = {}  # link -> what the interpretation said of it at validation (warehouse.refresh_attachments)
    parents: dict = {}  # location code -> the location it is included in
    # 1. the classes validated by the rules, by every project that identified this mock-up (its own, or a sub-project
    #    that inherits its scene)
    for (mkey, raw) in conn.execute("SELECT key, value FROM library_meta WHERE key LIKE 'scene_objects:%'").fetchall():
        try:
            rec = json.loads(raw or "{}")
        except (ValueError, TypeError):
            continue
        if rec.get("model_id") != mockup_id:
            continue
        recs = rec.get("objects") or {}
        att = _attachments(conn, mkey.split(":", 1)[1], mockup_id) if recs else None
        if att is not None:
            parents.update({k: v for k, v in (att.get("parents") or {}).items() if k and v})
        reset = reset or (bool(rec.get("reset")) and not recs)
        # a strip grouped from several 3D pieces: one object, its first piece (the others and the group's own record skipped)
        groups = {v.get("code"): list(v["members"]) for v in recs.values() if isinstance(v, dict) and v.get("members")}
        # the piece that stands for a group: the first one named like its first member (the lowest node) -- pieces may all
        # bear the same name (the segments "RP1" of a cable route path): one object, not none
        lead = {}
        for key, v in recs.items():
            if isinstance(v, dict) and not v.get("members") and groups.get(v.get("code")) and v.get("name") == groups[v["code"]][0]:
                rank = int(key) if str(key).isdigit() else float("inf")
                if v["code"] not in lead or rank < lead[v["code"]][0]:
                    lead[v["code"]] = (rank, str(key))
        for key, v in sorted(recs.items()):
            if not isinstance(v, dict) or v.get("members"):
                continue
            mem = groups.get(v.get("code"))
            if mem and v.get("name") in mem and str(key) != lead.get(v.get("code"), (0, None))[1]:
                continue
            data = {k: v[k] for k in ("name", "code", "domain", "rule") if v.get(k) not in (None, "")}
            data.update({"class": v.get("kind") or "", "node": str(key), "mockup_id": mockup_id})
            if mem and str(key) == lead.get(v.get("code"), (0, None))[1]:
                data["members"] = mem
            a = (att.get("objects") or {}).get(str(key)) if att else None
            if a:  # its function / location as the interpretation attached it, and how the tree shows it
                att_of[pre + str(key)] = a
                data.update({k: a[k] for k in ("function", "location") if a.get(k)})
                if a.get("view"):
                    data["view"] = a["view"]
            objs[pre + str(key)] = [_object_kind(v.get("kind")), data]
    # 2. the data of the synchronisations (S3D), the latest applied last
    if _table(conn, "model_enrichment") and _table(conn, "model_syncs"):
        rows = conn.execute("SELECT e.node, e.kind, e.name, e.data_json, e.source_id FROM model_enrichment e "
                            "LEFT JOIN model_syncs s ON s.model_id=e.model_id AND s.source_id=e.source_id "
                            "WHERE e.model_id=? ORDER BY COALESCE(s.applied_at, 0), e.node", (mockup_id,)).fetchall()
        for node, kind, name, dj, src in rows:
            if kind not in _SYNC_KIND:
                continue
            try:
                e = json.loads(dj or "{}")
            except (ValueError, TypeError):
                continue
            fields = {str(f[0]): str(f[1]) for f in e.get("fields") or [] if isinstance(f, (list, tuple)) and len(f) == 2 and f[1] not in (None, "")}
            link = pre + str(node)
            if link not in objs:
                if reset:  # reset: a synchronised object alone does not come back into the model
                    continue
                typ = fields.get("type", "")
                k = "terminal" if kind == "device" and "terminal" in typ.lower() else _SYNC_KIND[kind]
                objs[link] = [k, {"name": name, "node": str(node), "mockup_id": mockup_id}]
            sync = {"source_id": src, **fields}
            if e.get("origin") == "model":
                sync["completed_from_model"] = "1"
            objs[link][1]["sync"] = sync
            if fields.get("tag"):
                objs[link][1]["tag"] = fields["tag"]
    # 3. the relations: those the interpretation gave at validation (its function, its location -- by the enclosing
    #    volume, the parent object, "Mounted on", the tag rules --, its support, the parts of a strip), else those the
    #    = and + aspects of its tag / code say (user request 2026-12-11: "les objets doivent être reliés aux fonctions et
    #    aux localisations")
    rels = []
    for link, (kind, d) in objs.items():
        s = d.get("sync") or {}
        a = att_of.get(link)
        if a is not None:
            fn, loc = a.get("function") or "", a.get("location") or ""
            v = a.get("view") or {}
            if v.get("mounted_on") and v.get("mounted_kind") != "location":
                rels.append(("mounted_on", link, ("tag", v["mounted_on"]), {}))
            for x in (v.get("parts") or []) if d.get("class") == "terminal_strip" else []:  # the terminals of a strip
                if str(x.get("index")) != d.get("node") and x.get("index") is not None:
                    rels.append(("part_of", pre + str(x["index"]), ("link", link), {}))
        else:
            fn, loc = _aspects(d.get("tag") or d.get("code") or "")
            if kind in ("wire", "cable"):
                fn = loc = ""
        if fn:
            rels.append(("part_of", link, ("function", fn), {}))
        if loc:
            rels.append(("located_in", link, ("location", loc), {}))
        if s.get("mounted_on") and not (a and (a.get("view") or {}).get("mounted_on")):
            rels.append(("mounted_on", link, ("tag", s["mounted_on"]), {}))
        if kind == "terminal" and s.get("strip"):
            rels.append(("part_of", link, ("tag", s["strip"]), {}))
        for end in ("from", "to"):
            if kind in ("wire", "cable") and s.get(end):
                rels.append(("connects", link, ("point", s[end]), {"end": end}))
    for child, parent in sorted(parents.items()):  # "Included in": a location in another one
        rels.append(("located_in", ("location", child), ("location", parent), {"included": True}))
    return pid, {k: (v[0], v[1]) for k, v in objs.items()}, rels


def _attachments(conn, project_id: str, mockup_id: str) -> Optional[dict]:
    r = conn.execute("SELECT value FROM library_meta WHERE key=?", (f"scene_attach:{project_id}",)).fetchone()
    try:
        d = json.loads((r[0] if r else "") or "{}")
    except (ValueError, TypeError):
        return None
    return d if d.get("model_id") == mockup_id else None


def _last_change(conn, target_id: str):
    return conn.execute("SELECT * FROM model_changes WHERE target_id=? ORDER BY seq DESC LIMIT 1", (target_id,)).fetchone()


def _ours(conn, target_id: str) -> bool:
    """The last change of the object came from the mock-up: nothing else touched it since."""
    c = _last_change(conn, target_id)
    return c is None or c["source"] == MOCKUP_SOURCE


def _by_of(c) -> dict:
    """Who changed an object last (the gap of an impact)."""
    if c is None:
        return {}
    return {"project_id": c["project_id"], "source": c["source"], "at": c["at"], "actor": json.loads(c["actor_json"] or "{}")}


def _kept(conn, mockup_id: str) -> dict:
    """{(object id or link, op, proposed state): decided at} the person chose to keep (not proposed again while the
    object has not changed since)."""
    out = {}
    for (items,) in conn.execute("SELECT items_json FROM model_impacts WHERE mockup_id=?", (mockup_id,)).fetchall():
        for it in json.loads(items or "[]"):
            if it.get("decision") == "keep":
                out[(it.get("object_id") or it.get("link"), it["op"], _dumps(it.get("after")))] = it.get("decided_at") or 0
    return out


def _add_object(conn, pid, link, kind, data, actor, source, now, journal_pid=None) -> str:
    old = conn.execute("SELECT id FROM model_objects WHERE link=?", (link,)).fetchone()
    if old is not None:  # an object of this link deleted earlier: a new object, the link freed
        conn.execute("UPDATE model_objects SET link='' WHERE id=?", (old[0],))
    oid = _new_id("mo")
    conn.execute("INSERT INTO model_objects(id, kind, origin_project_id, link, data_json, created_at, updated_at) "
                 "VALUES (?,?,?,?,?,?,?)", (oid, kind, pid, link, _dumps(data), now, now))
    _journal(conn, journal_pid or pid, "object", oid, "add", None, {"kind": kind, "origin_project_id": pid, "data": data},
             actor, source, "", now)
    return oid


def _delete_object(conn, pid, r, actor, source, now) -> None:
    for rel in conn.execute("SELECT * FROM model_relations WHERE (source_id=? OR target_id=?) AND deleted_at IS NULL",
                            (r["id"], r["id"])).fetchall():
        conn.execute("UPDATE model_relations SET deleted_at=?, updated_at=? WHERE id=?", (now, now, rel["id"]))
        _journal(conn, pid, "relation", rel["id"], "delete", _rel_state(rel), None, actor, source, "", now)
    conn.execute("UPDATE model_objects SET deleted_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
    _journal(conn, pid, "object", r["id"], "delete", _obj_state(r), None, actor, source, "", now)


def _modify_object(conn, pid, r, kind, data, actor, source, now) -> None:
    before = _obj_state(r)
    conn.execute("UPDATE model_objects SET kind=?, data_json=?, updated_at=? WHERE id=?", (kind, _dumps(data), now, r["id"]))
    _journal(conn, pid, "object", r["id"], "modify", before, {**before, "kind": kind, "data": data}, actor, source, "", now)


def _sync_relations(conn, pid, mockup_id, rels, actor, now) -> dict:
    """The relations the mock-up gives (marked {"mockup": id}): added, and those it no longer gives deleted."""
    pre = _m3d_prefix(mockup_id)
    live = {r["link"]: r for r in conn.execute("SELECT id, link, kind, data_json FROM model_objects WHERE link LIKE ? AND deleted_at IS NULL",
                                               (pre + "%",)).fetchall()}
    by_tag: dict = {}
    for r in live.values():
        d = json.loads(r["data_json"] or "{}")
        for t in {d.get("tag"), d.get("code"), d.get("name")} - {None, ""}:
            by_tag.setdefault(t, r["id"])
    try:
        _, members = hierarchy(conn, pid)
    except ApiError:  # its project is being deleted
        members = [pid]
    fl: dict = {}
    for r in conn.execute(f"SELECT id, kind, data_json FROM model_objects WHERE kind IN ('function','location') AND deleted_at IS NULL "
                          f"AND origin_project_id IN ({_in(members)})", members).fetchall():
        c = (json.loads(r["data_json"] or "{}") or {}).get("code")
        if c:
            fl.setdefault((r["kind"], c), r["id"])
    want = {}
    for kind, src_link, (tk, tv), data in rels:
        if isinstance(src_link, tuple):  # a function / location of the model ("Included in")
            sid = fl.get(src_link)
            src = {"id": sid} if sid else None
        else:
            src = live.get(src_link)
        if src is None:
            continue
        if tk in ("function", "location"):
            dst = fl.get((tk, tv))
        elif tk == "link":  # another object of the mock-up (a terminal part of its strip)
            dst = (live.get(tv) or {"id": None})["id"]
        elif tk == "point":  # a connection point "=A+B-Q1:13": the terminal itself, else its device
            dst = by_tag.get(tv) or by_tag.get(tv.rsplit(":", 1)[0] if ":" in tv else tv)
            data = {**data, "point": tv}
        else:
            dst = by_tag.get(tv)
        if dst and dst != src["id"]:
            d = {**data, "mockup": mockup_id}
            want[(kind, src["id"], dst, _dumps(d))] = d
    have = {}
    for r in conn.execute("SELECT * FROM model_relations WHERE deleted_at IS NULL AND data_json LIKE ?", (f'%"mockup": "{mockup_id}"%',)).fetchall():
        have[(r["kind"], r["source_id"], r["target_id"], r["data_json"])] = r
    n_add = n_del = 0
    for key, d in want.items():
        if key in have:
            continue
        rid = _new_id("mr")
        conn.execute("INSERT INTO model_relations(id, kind, source_id, target_id, origin_project_id, data_json, created_at, updated_at) "
                     "VALUES (?,?,?,?,?,?,?,?)", (rid, key[0], key[1], key[2], pid, key[3], now, now))
        _journal(conn, pid, "relation", rid, "add", None, {"kind": key[0], "source": key[1], "target": key[2], "origin_project_id": pid, "data": d},
                 actor, MOCKUP_SOURCE, "", now)
        n_add += 1
    for key, r in have.items():
        if key not in want:
            conn.execute("UPDATE model_relations SET deleted_at=?, updated_at=? WHERE id=?", (now, now, r["id"]))
            _journal(conn, pid, "relation", r["id"], "delete", _rel_state(r), None, actor, MOCKUP_SOURCE, "", now)
            n_del += 1
    return {"added": n_add, "deleted": n_del}


def update_from_mockup(conn, mockup_id: str, trigger: str = "", actor: Optional[dict] = None, commit: bool = True) -> dict:
    """The update of the model from a digital mock-up: its objects added / modified / deleted directly while they are
    the mock-up's, the gaps into its open impact report (replaced). A mock-up deleted: its objects go the same way.
    -> {project_id, added, modified, deleted, relations: {added, deleted}, impacts: n, impact_id}."""
    ensure_schema_impacts(conn)
    now = time.time()
    actor = {"module": "model_update", **({"trigger": trigger} if trigger else {}), **(actor or {})}
    pid, want, rels = mockup_state(conn, mockup_id)
    pre = _m3d_prefix(mockup_id)
    rows = conn.execute("SELECT * FROM model_objects WHERE link LIKE ?", (pre + "%",)).fetchall()
    have = {r["link"]: r for r in rows}
    if pid is None:  # the mock-up is gone: its objects go with it, in its project of origin
        pid = next((r["origin_project_id"] for r in rows), None)
        if pid is None:
            return {"project_id": None, "added": 0, "modified": 0, "deleted": 0, "relations": {"added": 0, "deleted": 0}, "impacts": 0}
    kept = _kept(conn, mockup_id)
    out = {"project_id": pid, "added": 0, "modified": 0, "deleted": 0}
    impacts = []

    def gap(r, op, after, link):
        key = (r["id"] if r is not None else link, op, _dumps(after))
        if key in kept and (r is None or (r["updated_at"] or 0) <= kept[key]):
            return  # the person kept the model as it is, nothing changed since
        c = _last_change(conn, r["id"]) if r is not None else None
        impacts.append({"op": op, "link": link, "object_id": r["id"] if r is not None else "",
                        "before": _obj_state(r) if r is not None and not r["deleted_at"] else None,
                        "after": after, "by": _by_of(c)})

    for link, (kind, data) in want.items():
        r = have.get(link)
        if r is None:
            _add_object(conn, pid, link, kind, data, actor, MOCKUP_SOURCE, now)
            out["added"] += 1
        elif r["deleted_at"]:
            if _ours(conn, r["id"]):
                _add_object(conn, pid, link, kind, data, actor, MOCKUP_SOURCE, now)
                out["added"] += 1
            else:  # deleted by someone else: put back?
                gap(r, "add", {"kind": kind, "origin_project_id": pid, "data": data}, link)
        elif r["kind"] != kind or json.loads(r["data_json"] or "{}") != data:
            if _ours(conn, r["id"]):
                _modify_object(conn, pid, r, kind, data, actor, MOCKUP_SOURCE, now)
                out["modified"] += 1
            else:
                gap(r, "modify", {**_obj_state(r), "kind": kind, "data": data}, link)
    for link, r in have.items():
        if link not in want and not r["deleted_at"]:
            if _ours(conn, r["id"]):
                _delete_object(conn, pid, r, actor, MOCKUP_SOURCE, now)
                out["deleted"] += 1
            else:
                gap(r, "delete", None, link)
    out["relations"] = _sync_relations(conn, pid, mockup_id, rels, actor, now)
    # the impact report of the mock-up: one open at a time, replaced by the latest update
    op = conn.execute("SELECT id FROM model_impacts WHERE mockup_id=? AND status='open'", (mockup_id,)).fetchone()
    if impacts:
        for n, it in enumerate(impacts):
            it["n"] = n
        if op:
            conn.execute("UPDATE model_impacts SET items_json=?, updated_at=?, project_id=? WHERE id=?",
                         (_dumps(impacts), now, pid, op[0]))
            out["impact_id"] = op[0]
        else:
            out["impact_id"] = _new_id("mi")
            conn.execute("INSERT INTO model_impacts(id, project_id, mockup_id, source, status, items_json, created_at, updated_at) "
                         "VALUES (?,?,?,?,?,?,?,?)", (out["impact_id"], pid, mockup_id, MOCKUP_SOURCE, "open", _dumps(impacts), now, now))
    elif op:  # no gap left
        conn.execute("DELETE FROM model_impacts WHERE id=?", (op[0],))
    out["impacts"] = len(impacts)
    if commit:
        conn.commit()
    return out


def ensure_schema_impacts(conn) -> None:
    if not _table(conn, "model_impacts"):
        conn.executescript(SCHEMA)


def mockups_of(conn, project_id: str) -> list:
    """The digital mock-ups (3D models) of the hierarchy of project_id."""
    _, members = hierarchy(conn, project_id)
    return [r[0] for r in conn.execute(f"SELECT id FROM insight_models WHERE project_id IN ({_in(members)}) ORDER BY created_at", members)]


def update(store, project_id: str, mockup_id: str = "", trigger: str = "update", actor: Optional[dict] = None) -> dict:
    """POST /model/projects/{pid}/update {mockup_id?}: "Mise à jour du modèle" from every mock-up of the hierarchy (or one)."""
    with store._lock:
        ids = mockups_of(store.conn, project_id)
        if mockup_id:
            if mockup_id not in ids:
                raise ApiError(E.NOT_FOUND, f"no such digital mock-up in this model: {mockup_id}")
            ids = [mockup_id]
        res = []
        try:
            for mid in ids:
                res.append({"mockup_id": mid, **update_from_mockup(store.conn, mid, trigger, actor, commit=False)})
        except Exception:
            store.conn.rollback()
            raise
        store.conn.commit()
    tot = {k: sum(r[k] for r in res) for k in ("added", "modified", "deleted", "impacts")}
    tot["relations"] = sum(r["relations"]["added"] + r["relations"]["deleted"] for r in res)
    return {"mockups": res, "totals": tot}


def after_mockup_change(store, mockup_id: str, trigger: str) -> Optional[dict]:
    """The mock-up changed (identified, synchronised, reset): the model follows. Never blocks what triggered it."""
    import logging

    try:
        with store._lock:
            return update_from_mockup(store.conn, mockup_id, trigger)
    except Exception:  # noqa: BLE001 -- the update can be run again ("Mise à jour du modèle")
        logging.getLogger(__name__).exception("model update from the mock-up %s failed", mockup_id)
        try:
            store.conn.rollback()
        except Exception:  # noqa: BLE001
            pass
        return None


def _impact_view(r) -> dict:
    return {"id": r["id"], "project_id": r["project_id"], "mockup_id": r["mockup_id"], "source": r["source"], "status": r["status"],
            "items": json.loads(r["items_json"] or "[]"), "created_at": r["created_at"], "updated_at": r["updated_at"],
            **({"closed_at": r["closed_at"]} if r["closed_at"] else {})}


def impacts(store, project_id: str, status: str = "open") -> dict:
    """GET /model/projects/{pid}/impacts?status=open|closed|all: the impact reports of the model."""
    with store._lock:
        ensure_schema_impacts(store.conn)
        root, members = hierarchy(store.conn, project_id)
        q, args = f"SELECT * FROM model_impacts WHERE project_id IN ({_in(members)})", list(members)
        if status in ("open", "closed"):
            q += " AND status=?"
            args.append(status)
        rows = store.conn.execute(q + " ORDER BY updated_at DESC LIMIT 200", args).fetchall()
        names = {r[0]: r[1] for r in store.conn.execute("SELECT id, name FROM insight_models")}
        out = []
        for r in rows:
            v = _impact_view(r)
            v["mockup"] = names.get(r["mockup_id"], "")
            out.append(v)
        return {"root_project_id": root, "impacts": out}


def decide(store, project_id: str, impact_id: str, body: dict) -> dict:
    """POST /model/projects/{pid}/impacts/{id} {decisions: {n: "apply" | "keep"} | all: "apply" | "keep", author?}:
    the person decides each gap. Applied: the mock-up's change written (it was checked the object did not change
    since the report). The report is closed when every gap is decided."""
    a = body.get("author") or {}
    actor = {"name": str(a.get("name") or "")[:120], "email": str(a.get("email") or "")[:200]} if isinstance(a, dict) else {}
    with store._lock:
        ensure_schema_impacts(store.conn)
        _, members = hierarchy(store.conn, project_id)
        r = store.conn.execute("SELECT * FROM model_impacts WHERE id=?", (impact_id,)).fetchone()
        if r is None or r["project_id"] not in members:
            raise ApiError(E.NOT_FOUND, f"no such impact report in this model: {impact_id}")
        if r["status"] != "open":
            _bad("this impact report is closed")
        items = json.loads(r["items_json"] or "[]")
        dec = body.get("decisions")
        if body.get("all") in ("apply", "keep"):
            dec = {str(it["n"]): body["all"] for it in items if not it.get("decision")}
        if not isinstance(dec, dict) or not dec:
            _bad("decisions: {item number: apply | keep} or all: apply | keep")
        conn, now, done = store.conn, time.time(), {"applied": 0, "kept": 0}
        pid = r["project_id"]
        try:
            for it in items:
                d = dec.get(str(it["n"]))
                if d is None or it.get("decision"):
                    continue
                if d not in ("apply", "keep"):
                    _bad(f"item {it['n']}: apply or keep")
                if d == "apply":
                    cur = conn.execute("SELECT * FROM model_objects WHERE id=?", (it["object_id"],)).fetchone() if it.get("object_id") else None
                    now_state = _obj_state(cur) if cur is not None and not cur["deleted_at"] else None
                    if now_state != it.get("before"):
                        raise ApiError(E.CONCURRENT_MODIFICATION, f"item {it['n']}: the object changed since the report -- run the update again")
                    who = {**actor, "impact": impact_id}
                    if it["op"] == "add":
                        _add_object(conn, it["after"]["origin_project_id"], it["link"], it["after"]["kind"], it["after"]["data"],
                                    who, MOCKUP_SOURCE, now, journal_pid=project_id)
                    elif it["op"] == "modify":
                        _modify_object(conn, project_id, cur, it["after"]["kind"], it["after"]["data"], who, MOCKUP_SOURCE, now)
                    else:
                        _delete_object(conn, project_id, cur, who, MOCKUP_SOURCE, now)
                    done["applied"] += 1
                else:
                    done["kept"] += 1
                it.update({"decision": d, "decided_at": now, "decided_by": actor})
            closed = all(it.get("decision") for it in items)
            conn.execute("UPDATE model_impacts SET items_json=?, updated_at=?, status=?, closed_at=? WHERE id=?",
                         (_dumps(items), now, "closed" if closed else "open", now if closed else None, impact_id))
            if done["applied"]:  # the relations of the objects put back or deleted
                _, _, rels = mockup_state(conn, r["mockup_id"])
                _sync_relations(conn, pid, r["mockup_id"], rels, {"module": "model_update", "impact": impact_id}, now)
        except Exception:
            conn.rollback()
            raise
        conn.commit()
        return {**done, "impact": _impact_view(conn.execute("SELECT * FROM model_impacts WHERE id=?", (impact_id,)).fetchone())}


def purge_project(conn, project_id: str) -> None:
    """A project deleted for good: its contribution goes (objects, relations, journal)."""
    ids = [r[0] for r in conn.execute("SELECT id FROM model_objects WHERE origin_project_id=?", (project_id,))]
    for oid in ids:
        conn.execute("UPDATE model_relations SET deleted_at=COALESCE(deleted_at, ?) WHERE source_id=? OR target_id=?", (time.time(), oid, oid))
    conn.execute("DELETE FROM model_relations WHERE origin_project_id=?", (project_id,))
    conn.execute("DELETE FROM model_objects WHERE origin_project_id=?", (project_id,))
    conn.execute("DELETE FROM model_changes WHERE project_id=?", (project_id,))
    conn.execute("DELETE FROM model_impacts WHERE project_id=?", (project_id,))
