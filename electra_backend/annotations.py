"""EtapX annotations: notes, questions, review remarks, reservations, decisions and actions
attached to ANY object EtapX manages -- a project, a folio, a device, a conductor, a function
(=) or location (+), a 3D model or one object of it, a part, a library function, a task...

One annotation is attached to the OBJECT, never to a view: every module showing the object
shows its annotations (EtapX Schematic draws a marker on the device, EtapX 3DInsight a pin on the
3D object, the lists a counter), and the global panel of the title bar lists them all.

Object references (`ref` = "kind:id")
    project:{project_id}         folio:{folio id}            device:{element uuid}
    conductor:{conductor id}     function:{fl node id}       location:{fl node id}
    model:{m3d id}               node:{m3d id}#{node index}  part:{part id}
    libfn:{library function id}  item:{manage item id}       file:{project file id}
  Identities are the stable ones: a device keeps its uuid when it is renamed (K1 -> K5); a
  function / location is its EtapX Model record (declared on first annotation), so
  renaming =A1 keeps its annotations. A folio's id is its order in the project (QET) and moves
  when folios are inserted / moved / deleted: the annotation remembers the revision it was made
  on and follows the "renumber" operations of the revisions since (then the folio title).

Same object, several representations
    A 3D object and the function / location it shows (EtapX Model match), or any two
    references the user links explicitly (object_links: a device and its 3D object...), are
    the SAME object: an annotation made on one is shown on the other, flagged "via".

Rules
    * An annotation is not a change of the electrical model: it creates no revision and does
      not go through the DRC. It has its own history (annotation_events): creation, edits,
      status changes, replies, deletion -- who, when, what.
    * It survives the revisions ("modified_since" says the object changed after it was made),
      but not its object: when the object is deleted (a device, a conductor, a folio, a
      function / location, a 3D model, a part, a library function, a management item, a
      document), its annotations are deleted with it -- no orphan annotation. They stay in the
      history (soft delete, deleted_reason "object") and come back if the object does (undo of
      the deletion in EtapX Schematic).
    * Deleting one is a soft delete (deleted_at), recorded in its history.
    * Visibility "private" annotations are listed only for their author (`viewer`). The
      author is the identity declared in the browser (no authentication yet).
"""

from __future__ import annotations

import json
import re
import threading
import time
import uuid
from typing import Optional

from . import errors as E
from .errors import ApiError

KINDS = ("project", "folio", "device", "conductor", "function", "location", "model", "node",
         "part", "libfn", "item", "file")
TYPES = ("note", "question", "review", "issue", "decision", "action")
STATUSES = ("open", "in_progress", "resolved", "closed")
PRIORITIES = ("low", "normal", "high")
VISIBILITIES = ("team", "private", "client")
OPEN_STATUSES = ("open", "in_progress")
# kinds whose identity lives in a project (the others are shared by every project of the database,
# but an annotation on them may still be filed under a project: a 3D model of a project...)
PROJECT_KINDS = ("project", "folio", "device", "conductor", "function", "location", "item", "file")

SCHEMA = """
CREATE TABLE IF NOT EXISTS annotations (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    target_kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    target_label TEXT NOT NULL DEFAULT '',
    anchor_revision TEXT,
    context_json TEXT NOT NULL DEFAULT '{}',
    type TEXT NOT NULL DEFAULT 'note',
    status TEXT NOT NULL DEFAULT 'open',
    priority TEXT NOT NULL DEFAULT 'normal',
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    author_json TEXT NOT NULL DEFAULT '{}',
    assignee TEXT NOT NULL DEFAULT '',
    due_date TEXT NOT NULL DEFAULT '',
    visibility TEXT NOT NULL DEFAULT 'team',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    deleted_at REAL
);
CREATE INDEX IF NOT EXISTS annotations_target ON annotations(target_kind, target_id);
CREATE INDEX IF NOT EXISTS annotations_project ON annotations(project_id);
CREATE TABLE IF NOT EXISTS annotation_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    annotation_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    actor_json TEXT NOT NULL DEFAULT '{}',
    data_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS annotation_events_a ON annotation_events(annotation_id);
CREATE TABLE IF NOT EXISTS object_links (
    id TEXT PRIMARY KEY,
    project_id TEXT,
    a_kind TEXT NOT NULL,
    a_id TEXT NOT NULL,
    b_kind TEXT NOT NULL,
    b_id TEXT NOT NULL,
    author_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS object_links_a ON object_links(a_kind, a_id);
CREATE INDEX IF NOT EXISTS object_links_b ON object_links(b_kind, b_id);
-- derived, shared by every server instance: "same object" graph of a project ('' = shared objects),
-- valid while `signature` (what it was computed from) still matches the database
CREATE TABLE IF NOT EXISTS annotation_alias_index (
    project_key TEXT PRIMARY KEY,
    signature TEXT NOT NULL,
    graph_json TEXT NOT NULL,
    computed_at REAL NOT NULL
);
"""


def ensure_schema(conn) -> None:
    conn.executescript(SCHEMA)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(annotations)")}
    if "deleted_reason" not in cols:  # "object": deleted with its object (comes back if the object does: undo)
        conn.execute("ALTER TABLE annotations ADD COLUMN deleted_reason TEXT NOT NULL DEFAULT ''")


# ---------------------------------------------------------------------- small helpers

def _now() -> float:
    return time.time()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _text(v, n: int, what: str) -> str:
    if v is None:
        return ""
    if not isinstance(v, str):
        raise ApiError(E.VALIDATION_ERROR, f"{what} must be a string")
    v = v.strip()
    if len(v) > n:
        raise ApiError(E.VALIDATION_ERROR, f"{what} is longer than {n} characters")
    return v


def _choice(v, allowed, what: str, default: str) -> str:
    if v is None or v == "":
        return default
    if v not in allowed:
        raise ApiError(E.VALIDATION_ERROR, f"{what} must be one of {', '.join(allowed)}")
    return v


def _date(v) -> str:
    v = _text(v, 10, "due_date")
    if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        raise ApiError(E.VALIDATION_ERROR, "due_date must be YYYY-MM-DD")
    return v


def _person(v) -> dict:
    """{name, email} declared in the browser (or {kind: "agent", ...} for the assistant)."""
    if not isinstance(v, dict):
        return {}
    out = {}
    for k in ("name", "email", "kind", "session_id"):
        if isinstance(v.get(k), str) and v[k].strip():
            out[k] = v[k].strip()[:200]
    return out


def _who(p: dict) -> str:
    return (p.get("email") or p.get("name") or "").lower()


def parse_ref(ref) -> tuple:
    """'device:{uuid}' | {kind, id} -> (kind, id)."""
    if isinstance(ref, dict):
        kind, oid = ref.get("kind"), ref.get("id")
    elif isinstance(ref, str) and ":" in ref:
        kind, oid = ref.split(":", 1)
    else:
        raise ApiError(E.VALIDATION_ERROR, "target must be 'kind:id' or {kind, id}")
    if kind not in KINDS:
        raise ApiError(E.VALIDATION_ERROR, f"unknown object kind: {kind}")
    if not isinstance(oid, str) or not oid.strip() or len(oid) > 300:
        raise ApiError(E.VALIDATION_ERROR, "object id must be a non-empty string")
    return kind, oid.strip()


def ref_str(kind: str, oid: str) -> str:
    return f"{kind}:{oid}"


def _row(store, aid: str) -> dict:
    r = store.conn.execute("SELECT * FROM annotations WHERE id=?", (aid,)).fetchone()
    if r is None or r["deleted_at"] is not None:
        raise ApiError(E.NOT_FOUND, f"no such annotation: {aid}")
    return dict(r)


def _event(store, aid: str, kind: str, actor: dict, data: dict) -> None:
    store.conn.execute("INSERT INTO annotation_events(annotation_id, kind, actor_json, data_json, created_at) VALUES (?,?,?,?,?)",
                       (aid, kind, json.dumps(actor), json.dumps(data, ensure_ascii=False), _now()))


# ---------------------------------------------------------------------- project snapshots (cached by head)

_cache_lock = threading.Lock()
_project_cache: dict = {}  # project_id -> (head_revision_id, Project)


def _project(store, pid: str):
    """The head state of a project (parsed once per head revision)."""
    if not pid:
        return None
    try:
        head = store.get_head_revision_id(pid)
    except ApiError:
        return None
    with _cache_lock:
        hit = _project_cache.get(pid)
        if hit and hit[0] == head:
            return hit[1]
    try:
        p = store.load_project(pid)
    except ApiError:
        return None
    with _cache_lock:
        if len(_project_cache) > 16:
            _project_cache.clear()
        _project_cache[pid] = (head, p)
    return p


def _device_ref(dev) -> str:
    try:
        r = dev.reference
        r = r() if callable(r) else r
    except Exception:  # noqa: BLE001 -- a label is best effort
        r = ""
    return r or (dev.informations or {}).get("label") or ""


def _code_used(store, pid: str, fk: str, code: str, ctx: Optional[dict]) -> bool:
    """A function (plant) / location code carried by a device or a folio title block of the project."""
    p = _project(store, pid)
    if p is None:
        return False
    key = "plant" if fk == "plant" else "location"
    for d in p.diagrams:
        if (d.attrs.get("plant" if fk == "plant" else "locmach") or "") == code:
            return True
        for dev in d.devices:
            if ((dev.informations or {}).get(key) or "") == code:
                return True
    return False


def _project_exists(store, pid: str) -> Optional[dict]:
    r = store.conn.execute("SELECT id, title, archived_at, head_revision_id FROM projects WHERE id=?", (pid,)).fetchone()
    return dict(r) if r else None


# ---------------------------------------------------------------------- folio identity across revisions

def _follow_folio(store, pid: str, fid: str, anchor: Optional[str], title: str):
    """The current id of a folio annotated as `fid` at revision `anchor`: the "renumber" /
    "delete" operations of the revisions from the anchor to the head are applied; a folio that
    no longer carries the title it had is looked for by that title. -> (id | None, how)."""
    p = _project(store, pid)
    if p is None:
        return None, "missing"
    ids = {d.id: d for d in p.diagrams}
    cur, how = fid, "same"
    head = _project_exists(store, pid)
    head = head["head_revision_id"] if head else None
    if anchor and head and anchor != head:
        chain, rev, guard = [], head, 0
        while rev and rev != anchor and guard < 5000:
            r = store.conn.execute("SELECT id, parent_revision_id, diff_json FROM revisions WHERE id=?", (rev,)).fetchone()
            if r is None:
                break
            chain.append(r)
            rev, guard = r["parent_revision_id"], guard + 1
        if rev == anchor:  # the anchor is an ancestor of the head: replay the folio operations
            for r in reversed(chain):
                try:
                    ops = json.loads(r["diff_json"] or "[]")
                except ValueError:
                    ops = []
                moves = {}
                for op in ops:
                    if not isinstance(op, dict) or op.get("entity") != "Folio":
                        continue
                    if op.get("op") == "renumber" and isinstance(op.get("after"), dict):
                        moves[str(op.get("id"))] = str(op["after"].get("id"))
                    elif op.get("op") == "delete" and str(op.get("id")) == cur:
                        cur, how = None, "deleted"
                if cur is not None and cur in moves:  # renumbering is simultaneous (a permutation)
                    cur, how = moves[cur], "renumbered"
                if cur is None:
                    break
    d = ids.get(cur) if cur is not None else None
    if d is not None and title and d.title != title:  # undo / rollback: look for the title it had
        same = [x for x in p.diagrams if x.title == title]
        if len(same) == 1:
            return same[0].id, "title"
    if d is not None:
        return cur, how
    if title:
        same = [x for x in p.diagrams if x.title == title]
        if len(same) == 1:
            return same[0].id, "title"
    return None, "deleted"


# ---------------------------------------------------------------------- resolving an object

def resolve(store, pid: Optional[str], kind: str, oid: str, _ctx: Optional[dict] = None) -> dict:
    """What an object reference is now: {ref, kind, id, exists, label, project_id, folio_id?,
    folio_title?, model_id?, node?, views: [{module, ...}]} -- `views` says where it can be
    opened (EtapX Schematic, EtapX 3DInsight, EtapX Model...)."""
    out = {"ref": ref_str(kind, oid), "kind": kind, "id": oid, "exists": False, "label": "", "project_id": pid, "views": []}
    try:
        if kind == "project":
            row = _project_exists(store, oid)
            if row:
                out.update(exists=True, label=row["title"], project_id=oid, archived=row["archived_at"] is not None,
                           views=[{"module": "design", "project_id": oid}, {"module": "manage", "project_id": oid}])
        elif kind == "folio":
            p = _project(store, pid)
            d = next((x for x in p.diagrams if x.id == oid), None) if p else None
            if d is not None:
                idx = p.diagrams.index(d) + 1
                out.update(exists=True, label=d.title or f"Folio {idx}", folio_id=d.id, folio_title=d.title, folio_index=idx,
                           views=[{"module": "design", "project_id": pid, "folio_id": d.id}])
        elif kind == "device":
            p = _project(store, pid)
            dev = p._find_device_by_id(oid) if p else None
            if dev is not None:
                d = next((x for x in p.diagrams if x.id == dev.diagram_id), None)
                info, fa = dev.informations or {}, (d.attrs if d else {}) or {}
                out.update(exists=True, label=_device_ref(dev) or "?", folio_id=dev.diagram_id,
                           folio_title=d.title if d else "",
                           # effective function / location: the device's own, else its folio title block's
                           plant=info.get("plant") or fa.get("plant", ""), location=info.get("location") or fa.get("locmach", ""),
                           views=[{"module": "design", "project_id": pid, "folio_id": dev.diagram_id, "device_id": oid}])
        elif kind == "conductor":
            p = _project(store, pid)
            if p:
                for d in p.diagrams:
                    c = next((x for x in d.conductors if x.id == oid), None)
                    if c is None:
                        continue
                    owner = {}
                    for dev in d.devices:
                        for t in dev.terminals:
                            owner[t.id] = _device_ref(dev)
                    ends = " → ".join(x for x in (owner.get(c.terminal1_id, ""), owner.get(c.terminal2_id, "")) if x)
                    out.update(exists=True, label=(c.num or "") + (f" ({ends})" if ends else "") or oid, folio_id=d.id,
                               folio_title=d.title, views=[{"module": "design", "project_id": pid, "folio_id": d.id, "conductor_id": oid}])
                    break
        elif kind in ("function", "location"):
            r = store.conn.execute("SELECT * FROM fl_nodes WHERE id=?", (oid,)).fetchone()
            if r is None and not oid.startswith("fl_") and pid:  # a code (=A1, +CAB1) not declared in the warehouse yet
                fk = "plant" if kind == "function" else "location"
                r = store.get_fl_node(pid, fk, "", oid)
                if r is None and _code_used(store, pid, fk, oid, _ctx):
                    out.update(exists=True, label=oid, code=oid, project_id=pid,
                               views=[{"module": "warehouse", "project_id": pid, "kind": fk, "code": oid}])
            if r is not None:
                code = (r["plant"] or "") + r["code"] if kind == "location" and r["plant"] else r["code"]
                out.update(exists=True, label=code + (f" — {r['label']}" if r["label"] else ""), code=r["code"],
                           project_id=r["project_id"],
                           views=[{"module": "warehouse", "project_id": r["project_id"], "kind": "plant" if kind == "function" else "location",
                                   "code": r["code"]}])
        elif kind in ("model", "node"):
            mid, _, idx = oid.partition("#")
            models = (_ctx or {}).setdefault("models", {})
            m = models.get(mid)
            if m is None:
                try:
                    m = store.get_insight_model(mid)
                except ApiError:
                    m = False
                models[mid] = m
            if m:
                if kind == "model":
                    out.update(exists=True, label=m["name"], project_id=m.get("project_id") or pid, model_id=mid,
                               views=[{"module": "insight", "model_id": mid}])
                elif idx.isdigit():
                    nodes = (m.get("summary") or {}).get("nodes") or []
                    n = next((x for x in nodes if x.get("index") == int(idx)), None)
                    if n is not None:
                        out.update(exists=True, label=n.get("name") or f"#{idx}", model_id=mid, model_name=m["name"], node=int(idx),
                                   project_id=m.get("project_id") or pid, views=[{"module": "insight", "model_id": mid, "node": int(idx)}])
        elif kind == "part":
            r = store.conn.execute("SELECT * FROM parts WHERE id=?", (oid,)).fetchone()
            if r is not None:
                data = json.loads(r["data_json"] or "{}")
                out.update(exists=True, label=f"{r['manufacturer']} {data.get('reference', '')}".strip(),
                           views=[{"module": "catalog", "part_id": oid}])
        elif kind == "libfn":
            from . import function_library as L

            try:
                f = L.get_function(store, oid)
                out.update(exists=True, label=f.get("name") or oid, views=[{"module": "catalog", "function_id": oid}])
            except ApiError:
                pass
        elif kind == "item":
            r = store.conn.execute("SELECT * FROM manage_items WHERE id=?", (oid,)).fetchone()
            if r is not None:
                data = json.loads(r["data_json"] or "{}")
                out.update(exists=True, label=data.get("title") or oid, project_id=r["project_id"], item_kind=r["kind"],
                           views=[{"module": "manage", "project_id": r["project_id"], "item_id": oid}])
        elif kind == "file":
            r = store.conn.execute("SELECT id, project_id, name FROM project_files WHERE id=?", (oid,)).fetchone()
            if r is not None:
                out.update(exists=True, label=r["name"], project_id=r["project_id"],
                           views=[{"module": "manage", "project_id": r["project_id"], "file_id": oid}])
    except ApiError:
        pass
    return out


# ---------------------------------------------------------------------- same object, several representations

def _alias_graph(store, pid: Optional[str], ctx: dict) -> dict:
    """ref -> set(refs) of the SAME object: explicit links + 3D objects showing a function /
    location (EtapX Model). Read from annotation_alias_index (database), rebuilt there
    when its signature no longer matches; kept in `ctx` for the rest of the request only."""
    key = ("aliases", pid)
    if key in ctx:
        return ctx[key]
    sig = json.dumps(_alias_signature(store, pid), default=str)
    row = store.conn.execute("SELECT signature, graph_json FROM annotation_alias_index WHERE project_key=?", (pid or "",)).fetchone()
    if row is not None and row["signature"] == sig:
        g = {a: set(bs) for a, bs in json.loads(row["graph_json"]).items()}
        ctx[key] = g
        return g
    g: dict = {}

    def tie(a, b):
        if a == b:
            return
        g.setdefault(a, set()).add(b)
        g.setdefault(b, set()).add(a)

    if pid:
        rows = store.conn.execute("SELECT * FROM object_links WHERE project_id=? OR project_id IS NULL", (pid,)).fetchall()
    else:
        rows = store.conn.execute("SELECT * FROM object_links WHERE project_id IS NULL").fetchall()
    for r in rows:
        tie(ref_str(r["a_kind"], r["a_id"]), ref_str(r["b_kind"], r["b_id"]))
    if pid:
        try:
            from . import warehouse as W

            loc = W.list_locations(store, pid, _project(store, pid))  # the parse shared with resolve()
            mid = ((loc.get("scene") or {}).get("model") or {}).get("id")
            for e in (loc.get("plants") or []) + (loc.get("locations") or []):
                obj = e.get("object")
                if obj and mid and isinstance(obj.get("index"), int) and (e.get("id") or e.get("code")):
                    # a record of the warehouse by its id; a code used but not declared yet, by its code
                    tie(ref_str("function" if e.get("kind") == "plant" else "location", e.get("id") or e["code"]),
                        ref_str("node", f"{mid}#{obj['index']}"))
        except Exception:  # noqa: BLE001 -- the warehouse view is a bonus here, never a failure
            pass
    # transitive closure (small graphs)
    for a in list(g):
        seen, todo = set(), [a]
        while todo:
            x = todo.pop()
            for y in g.get(x, ()):
                if y not in seen and y != a:
                    seen.add(y)
                    todo.append(y)
        g[a] = seen
    ctx[key] = g
    store.conn.execute(
        "INSERT INTO annotation_alias_index (project_key, signature, graph_json, computed_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(project_key) DO UPDATE SET signature=excluded.signature, graph_json=excluded.graph_json, "
        "computed_at=excluded.computed_at",
        (pid or "", sig, json.dumps({a: sorted(bs) for a, bs in g.items()}), _now()))
    store.conn.commit()
    return g


def _alias_signature(store, pid: Optional[str]) -> tuple:
    """What the alias graph depends on, read cheaply from the database: the graph stored in
    `annotation_alias_index` is rebuilt (warehouse view of the project: a full parse) only when
    one of these moved -- whichever server instance or user moved it."""
    q = store.conn.execute
    links = tuple(q("SELECT COUNT(*), MAX(created_at) FROM object_links").fetchone())
    if not pid:
        return ("shared", links)
    try:
        head = store.get_head_revision_id(pid)
    except ApiError:
        head = None
    fl = tuple(q("SELECT COUNT(*), MAX(updated_at), GROUP_CONCAT(id || IFNULL(model_id, '') || IFNULL(scene_node, '')) "
                 "FROM fl_nodes WHERE project_id=?", (pid,)).fetchone())
    # any change to the 3D models (added, deleted, re-associated, views / links edited): a counter kept by
    # triggers (store.py) -- reading those columns themselves walks through each model's large summary
    models = tuple(q("SELECT n FROM insight_models_version WHERE id=1").fetchone() or ())
    meta = tuple(q("SELECT COUNT(*), MAX(updated_at) FROM project_meta").fetchone())
    return (head, links, fl, models, meta)


def equivalents(store, pid: Optional[str], kind: str, oid: str, ctx: Optional[dict] = None) -> list:
    ctx = ctx if ctx is not None else {}
    return sorted(_alias_graph(store, pid, ctx).get(ref_str(kind, oid), set()))


def normalize(store, pid: Optional[str], kind: str, oid: str) -> str:
    """A function / location given by its code is the record's id when it has one."""
    if kind in ("function", "location") and pid and not oid.startswith("fl_"):
        nd = store.get_fl_node(pid, "plant" if kind == "function" else "location", "", oid)
        if nd is not None:
            return nd["id"]
    return oid


def _declare_fl(store, pid: str, kind: str, oid: str) -> str:
    """A function / location annotated by its CODE (=A1, +CAB1) gets its EtapX Model
    record (declared if needed): its id is the stable identity, renames included."""
    if oid.startswith("fl_"):
        return oid
    if not pid:
        raise ApiError(E.VALIDATION_ERROR, "a function / location needs its project")
    fk = "plant" if kind == "function" else "location"
    nd = store.get_fl_node(pid, fk, "", oid)
    if nd is None:
        nd = store.insert_fl_node(pid, fk, {"code": oid})
    return nd["id"]


# ---------------------------------------------------------------------- views of an annotation

def _modified_since(store, pid: str, since: float, ids: set) -> dict:
    """{entity id: last time a committed revision touched it} for revisions after `since`."""
    out: dict = {}
    if not pid or not ids:
        return out
    for r in store.conn.execute("SELECT diff_json, created_at FROM revisions WHERE project_id=? AND created_at>? AND status='committed'",
                                (pid, since)).fetchall():
        try:
            ops = json.loads(r["diff_json"] or "[]")
        except ValueError:
            continue
        for op in ops:
            i = op.get("id") if isinstance(op, dict) else None
            if i in ids and r["created_at"] > out.get(i, 0):
                out[i] = r["created_at"]
    return out


def _view(store, row: dict, ctx: dict, viewer: str = "") -> dict:
    a = dict(row)
    a["context"] = json.loads(a.pop("context_json") or "{}")
    a["author"] = json.loads(a.pop("author_json") or "{}")
    a["target"] = ref_str(a["target_kind"], a["target_id"])
    pid = a["project_id"]
    tid = a["target_id"]
    if a["target_kind"] == "folio":
        cur, how = _follow_folio(store, pid, tid, a.get("anchor_revision"), (a["context"] or {}).get("folio_title", ""))
        if cur is not None and cur != tid:  # follow it for good (the annotation now points at the folio's current id)
            store.conn.execute("UPDATE annotations SET target_id=?, anchor_revision=? WHERE id=?",
                               (cur, store.get_head_revision_id(pid), a["id"]))
            store.conn.commit()
            a["target_id"], a["target"] = cur, ref_str("folio", cur)
        tid = cur if cur is not None else "∅"
    res = resolve(store, pid, a["target_kind"], tid, ctx)
    a["resolved"] = res
    a["orphan"] = not res["exists"]
    a["mine"] = bool(viewer) and _who(a["author"]) == viewer
    a["ai_check"] = (a["context"] or {}).get("ai_check") if a["status"] in OPEN_STATUSES else None
    a["open"] = a["status"] in OPEN_STATUSES
    overdue = bool(a["due_date"]) and a["open"] and a["due_date"] < time.strftime("%Y-%m-%d")
    a["overdue"] = overdue
    a["reply_count"] = store.conn.execute("SELECT COUNT(*) FROM annotation_events WHERE annotation_id=? AND kind='reply'",
                                          (a["id"],)).fetchone()[0]
    return a


# ---------------------------------------------------------------------- create / update / reply / delete

def create(store, body: dict) -> dict:
    kind, oid = parse_ref(body.get("target"))
    pid = body.get("project_id") or None
    if pid is not None and not isinstance(pid, str):
        raise ApiError(E.VALIDATION_ERROR, "project_id must be a string")
    with store._lock:
        if kind == "project":
            pid = oid
        if kind in PROJECT_KINDS and not pid:
            raise ApiError(E.VALIDATION_ERROR, f"an annotation on a {kind} needs project_id")
        if pid and not _project_exists(store, pid):
            raise ApiError(E.NOT_FOUND, f"no such project: {pid}")
        if kind in ("function", "location"):
            oid = _declare_fl(store, pid, kind, oid)
        ctx: dict = {}
        res = resolve(store, pid, kind, oid, ctx)
        if not res["exists"]:
            raise ApiError(E.NOT_FOUND, f"no such {kind}: {oid}")
        if kind in ("model", "node") and not pid:
            pid = res.get("project_id") or None
        body_text = _text(body.get("body"), 20000, "body")
        title = _text(body.get("title"), 200, "title")
        if not body_text and not title:
            raise ApiError(E.VALIDATION_ERROR, "an annotation needs a text")
        context = body.get("context") or {}
        if not isinstance(context, dict):
            raise ApiError(E.VALIDATION_ERROR, "context must be an object")
        if kind == "folio":
            context = dict(context, folio_title=res.get("folio_title", ""))
        cj = json.dumps(context, ensure_ascii=False)
        if len(cj) > 8000:
            raise ApiError(E.VALIDATION_ERROR, "context is too large")
        author = _person(body.get("author"))
        aid, now = _new_id("an"), _now()
        anchor = store.get_head_revision_id(pid) if pid and kind in PROJECT_KINDS else None
        store.conn.execute(
            "INSERT INTO annotations(id, project_id, target_kind, target_id, target_label, anchor_revision, context_json, type, status, "
            "priority, title, body, author_json, assignee, due_date, visibility, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (aid, pid, kind, oid, res["label"][:300], anchor, cj, _choice(body.get("type"), TYPES, "type", "note"),
             _choice(body.get("status"), STATUSES, "status", "open"), _choice(body.get("priority"), PRIORITIES, "priority", "normal"),
             title, body_text, json.dumps(author), _text(body.get("assignee"), 200, "assignee"), _date(body.get("due_date")),
             _choice(body.get("visibility"), VISIBILITIES, "visibility", "team"), now, now))
        _event(store, aid, "created", author, {"target": ref_str(kind, oid), "label": res["label"]})
        store.conn.commit()
        return _view(store, _row(store, aid), ctx, _who(author))


_EDITABLE = {"type": TYPES, "status": STATUSES, "priority": PRIORITIES, "visibility": VISIBILITIES}


def update(store, aid: str, body: dict) -> dict:
    with store._lock:
        row = _row(store, aid)
        actor = _person(body.get("author") or body.get("actor"))
        changes = {}
        for k, allowed in _EDITABLE.items():
            if k in body and body[k] is not None:
                v = _choice(body[k], allowed, k, row[k])
                if v != row[k]:
                    changes[k] = v
        for k, n in (("title", 200), ("body", 20000), ("assignee", 200)):
            if k in body and body[k] is not None:
                v = _text(body[k], n, k)
                if v != row[k]:
                    changes[k] = v
        if "due_date" in body and body["due_date"] is not None:
            v = _date(body["due_date"])
            if v != row["due_date"]:
                changes["due_date"] = v
        if "body" in changes and not changes["body"] and not (changes.get("title", row["title"])):
            raise ApiError(E.VALIDATION_ERROR, "an annotation needs a text")
        if changes:
            store.conn.execute(f"UPDATE annotations SET {', '.join(f'{k}=?' for k in changes)}, updated_at=? WHERE id=?",
                               (*changes.values(), _now(), aid))
            if "status" in changes and actor.get("kind") != "agent":  # the person decided: nothing left to check
                ctx = json.loads(row["context_json"] or "{}")
                if ctx.pop("ai_check", None) is not None:
                    store.conn.execute("UPDATE annotations SET context_json=? WHERE id=?", (json.dumps(ctx, ensure_ascii=False), aid))
            if "status" in changes:
                _event(store, aid, "status", actor, {"from": row["status"], "to": changes["status"]})
            rest = {k: {"from": row[k], "to": v} for k, v in changes.items() if k != "status"}
            if rest:
                _event(store, aid, "edited", actor, rest)
            store.conn.commit()
        return get(store, aid, viewer=_who(actor))


def reply(store, aid: str, body: dict) -> dict:
    with store._lock:
        _row(store, aid)
        text = _text(body.get("body"), 20000, "body")
        if not text:
            raise ApiError(E.VALIDATION_ERROR, "a reply needs a text")
        actor = _person(body.get("author"))
        _event(store, aid, "reply", actor, {"body": text})
        st = body.get("status")
        if st:  # "reply and resolve"
            row = _row(store, aid)
            st = _choice(st, STATUSES, "status", row["status"])
            if st != row["status"]:
                store.conn.execute("UPDATE annotations SET status=?, updated_at=? WHERE id=?", (st, _now(), aid))
                _event(store, aid, "status", actor, {"from": row["status"], "to": st})
        store.conn.execute("UPDATE annotations SET updated_at=? WHERE id=?", (_now(), aid))
        store.conn.commit()
        return get(store, aid, viewer=_who(actor))


def delete(store, aid: str, actor=None) -> dict:
    with store._lock:
        _row(store, aid)
        store.conn.execute("UPDATE annotations SET deleted_at=?, updated_at=? WHERE id=?", (_now(), _now(), aid))
        _event(store, aid, "deleted", _person(actor), {})
        store.conn.commit()
        return {"deleted": aid}


def get(store, aid: str, viewer: str = "") -> dict:
    with store._lock:
        ctx: dict = {}
        a = _view(store, _row(store, aid), ctx, (viewer or "").lower())
        evs = store.conn.execute("SELECT * FROM annotation_events WHERE annotation_id=? ORDER BY id", (aid,)).fetchall()
        a["events"] = [{"id": e["id"], "kind": e["kind"], "actor": json.loads(e["actor_json"] or "{}"),
                        "data": json.loads(e["data_json"] or "{}"), "at": e["created_at"]} for e in evs]
        a["replies"] = [{"id": e["id"], "author": e["actor"], "body": e["data"].get("body", ""), "at": e["at"]}
                        for e in a["events"] if e["kind"] == "reply"]
        a["tasks"] = []
        for e in a["events"]:
            if e["kind"] == "task":
                it = store.conn.execute("SELECT id, data_json FROM manage_items WHERE id=?", (e["data"].get("item_id"),)).fetchone()
                if it is not None:
                    d = json.loads(it["data_json"] or "{}")
                    a["tasks"].append({"id": it["id"], "title": d.get("title", ""), "status": d.get("status", "")})
        a["equivalents"] = [resolve(store, a["project_id"], *r.split(":", 1), ctx) for r in
                            equivalents(store, a["project_id"], a["target_kind"], a["target_id"], ctx)]
        if a["project_id"] and a["target_kind"] in ("device", "conductor"):
            mod = _modified_since(store, a["project_id"], a["created_at"], {a["target_id"]})
            a["modified_since"] = bool(mod)
        return a


# ---------------------------------------------------------------------- listing and counters

def _visible(a_row, viewer: str) -> bool:
    if a_row["visibility"] != "private":
        return True
    author = json.loads(a_row["author_json"] or "{}")
    return bool(viewer) and _who(author) == viewer


def list_annotations(store, q: dict) -> dict:
    """q: project_id ("" = annotations on shared objects only, absent = all), target ("kind:id"),
    aliases (1: also the annotations of the same object's other representations), status
    (open | done | any status), type, mine, viewer, orphan, q (text), kinds (comma list),
    folio (a folio id: the folio itself and the objects drawn on it), limit."""
    viewer = (q.get("viewer") or "").strip().lower()
    with store._lock:
        sql, args = "SELECT * FROM annotations WHERE deleted_at IS NULL", []
        pid = q.get("project_id")
        tree_ids = None  # "within" the project itself: its sub-projects' annotations are contained too
        if pid and q.get("within") and str(q["within"]).split(":", 1)[0] == "project" and str(q["within"]).split(":", 1)[1:] == [pid]:
            tree_ids = sorted(subtree(store, pid))
        if pid == "":
            sql += " AND project_id IS NULL"
        elif tree_ids:
            sql += f" AND project_id IN ({','.join('?' * len(tree_ids))})"
            args += tree_ids
        elif pid:
            sql += " AND project_id=?"
            args.append(pid)
        ctx: dict = {}
        via: dict = {}
        if q.get("target"):
            kind, oid = parse_ref(q["target"])
            oid = normalize(store, pid or None, kind, oid)
            targets = {ref_str(kind, oid)}
            if str(q.get("aliases", "1")) not in ("0", "false"):
                for r in equivalents(store, pid or None, kind, oid, ctx):
                    targets.add(r)
                    via[r] = True
            sql += " AND (" + " OR ".join("(target_kind=? AND target_id=?)" for _ in targets) + ")"
            for t in sorted(targets):
                k, i = t.split(":", 1)
                args += [k, i]
        if q.get("kinds"):
            ks = [k for k in str(q["kinds"]).split(",") if k in KINDS]
            if ks:
                sql += f" AND target_kind IN ({','.join('?' * len(ks))})"
                args += ks
        st = q.get("status")
        if st == "open":
            sql += " AND status IN ('open','in_progress')"
        elif st == "done":
            sql += " AND status IN ('resolved','closed')"
        elif st in STATUSES:
            sql += " AND status=?"
            args.append(st)
        if q.get("type") in TYPES:
            sql += " AND type=?"
            args.append(q["type"])
        rows = store.conn.execute(sql + " ORDER BY updated_at DESC", args).fetchall()
        rows = [r for r in rows if _visible(r, viewer)]
        text = (q.get("q") or "").strip().lower()
        out = []
        folio = q.get("folio")
        within = None
        if q.get("within") and pid:
            wk, wi = parse_ref(q["within"])
            wi = normalize(store, pid, wk, wi)
            within = (wk, wi, resolve(store, pid, wk, wi, ctx), set(tree_ids or [pid]))
        swept = False
        for r in rows:
            a = _view(store, dict(r), ctx, viewer)
            if a["orphan"]:  # its object is gone: the annotation goes with it (kept in the history)
                store.conn.execute("UPDATE annotations SET deleted_at=?, deleted_reason='object', updated_at=? WHERE id=?",
                                   (_now(), _now(), a["id"]))
                _event(store, a["id"], "object_deleted", {}, {"label": a["target_label"]})
                swept = True
                continue
            if text and text not in " ".join([a["title"], a["body"], a["target_label"], a["resolved"].get("label", ""),
                                               a["assignee"], json.dumps(a["author"], ensure_ascii=False)]).lower():
                continue
            if str(q.get("mine", "")) in ("1", "true") and not (a["mine"] or (viewer and a["assignee"].lower() == viewer)):
                continue
            if folio and not (a["resolved"].get("folio_id") == folio):
                continue
            if str(q.get("to_check", "")) in ("1", "true") and not a.get("ai_check"):
                continue
            if within and not _inside(a, within):
                continue
            a["via"] = bool(via.get(a["target"]))
            out.append(a)
        if swept:
            store.conn.commit()
        if pid:
            mod = _modified_since(store, pid, min((a["created_at"] for a in out), default=_now()),
                                  {a["target_id"] for a in out if a["target_kind"] in ("device", "conductor")})
            for a in out:
                t = mod.get(a["target_id"])
                a["modified_since"] = bool(t and t > a["created_at"]) if a["target_kind"] in ("device", "conductor") else False
        limit = q.get("limit")
        try:
            limit = max(1, min(int(limit), 2000)) if limit else 500
        except (TypeError, ValueError):
            limit = 500
        totals = {"total": len(out), "open": sum(1 for a in out if a["open"]), "overdue": sum(1 for a in out if a["overdue"])}
        return {"annotations": out[:limit], "totals": totals}


def _inside(a: dict, within: tuple) -> bool:
    """Is annotation `a` on the object `within` or on one of its parts? A project holds
    everything filed under it; a folio, its devices and conductors; a function (=) / location
    (+), the devices that carry its code (and itself)."""
    wk, wi, wres = within[:3]
    if a["target_kind"] == wk and a["target_id"] == wi:
        return True
    res = a["resolved"]
    if wk == "project":
        return a["project_id"] in (within[3] if len(within) > 3 else {wi})
    if wk == "folio":
        return res.get("folio_id") == wi
    if wk in ("function", "location"):
        code = wres.get("code") or ""
        return bool(code) and a["target_kind"] == "device" and res.get("plant" if wk == "function" else "location") == code
    return False


_TYPE_RANK = {"issue": 0, "action": 1, "question": 2, "review": 3, "decision": 4, "note": 5}
# the colour of a marker follows the most pressing status of the annotations it counts
_STATUS_RANK = {"open": 0, "in_progress": 1, "resolved": 2, "closed": 3}


def _worst_status(cur, st):
    return st if cur is None or _STATUS_RANK.get(st, 9) < _STATUS_RANK.get(cur, 9) else cur


def summary(store, project_id: Optional[str], viewer: str = "") -> dict:
    """Counters for the markers: {by_ref: {ref: {open, total, type (the most pressing open one),
    via (counted through another representation)}}, totals}. Each annotation counts on its
    object AND on the object's other representations (a 3D object and its function...)."""
    viewer = (viewer or "").strip().lower()
    with store._lock:
        if project_id:
            rows = store.conn.execute("SELECT * FROM annotations WHERE deleted_at IS NULL AND project_id=?", (project_id,)).fetchall()
        else:
            rows = store.conn.execute("SELECT * FROM annotations WHERE deleted_at IS NULL AND project_id IS NULL").fetchall()
        rows = [r for r in rows if _visible(r, viewer)]
        ctx: dict = {}
        g = _alias_graph(store, project_id or None, ctx)
        by: dict = {}
        by_folio: dict = {}
        by_code: dict = {}
        totals = {"total": 0, "open": 0}
        codes = {}  # fl id -> "plant:=A1" / "location:+CAB1"
        if project_id:
            for nd in store.list_fl_nodes(project_id):
                codes[nd["id"]] = f"{nd['kind']}:{nd['code']}"
        for r in rows:
            tid = r["target_id"]
            if r["target_kind"] == "folio":
                cur, _ = _follow_folio(store, project_id, tid, r["anchor_revision"], json.loads(r["context_json"] or "{}").get("folio_title", ""))
                tid = cur or tid
            own = ref_str(r["target_kind"], tid)
            is_open = r["status"] in OPEN_STATUSES
            totals["total"] += 1
            totals["open"] += int(is_open)
            # the folio it is drawn on (a device, a conductor, the folio itself)
            if project_id and r["target_kind"] in ("folio", "device", "conductor"):
                fo = resolve(store, project_id, r["target_kind"], tid, ctx).get("folio_id")
                if fo:
                    f = by_folio.setdefault(fo, {"open": 0, "total": 0, "status": None})
                    f["total"] += 1
                    f["open"] += int(is_open)
                    f["status"] = _worst_status(f["status"], r["status"])
            for ref in [own] + sorted(g.get(own, ())):
                k, i = ref.split(":", 1)
                if k in ("function", "location"):  # the warehouse cards know codes, not record ids
                    ck = codes.get(i) or (f"{'plant' if k == 'function' else 'location'}:{i}" if not i.startswith("fl_") else None)
                    if ck:
                        c = by_code.setdefault(ck, {"open": 0, "total": 0, "type": None, "status": None})
                        c["total"] += 1
                        c["status"] = _worst_status(c["status"], r["status"])
                        c["open"] += int(is_open)
                        if is_open and (c["type"] is None or _TYPE_RANK.get(r["type"], 9) < _TYPE_RANK.get(c["type"], 9)):
                            c["type"] = r["type"]
                e = by.setdefault(ref, {"open": 0, "total": 0, "type": None, "via": 0, "status": None})
                e["total"] += 1
                e["status"] = _worst_status(e["status"], r["status"])
                if ref != own:
                    e["via"] += 1
                if is_open:
                    e["open"] += 1
                    if e["type"] is None or _TYPE_RANK.get(r["type"], 9) < _TYPE_RANK.get(e["type"], 9):
                        e["type"] = r["type"]
        return {"by_ref": by, "by_folio": by_folio, "by_code": by_code, "totals": totals}


def _children(store) -> dict:
    """{parent project id: [sub-project ids]} (active projects, EtapX Manage hierarchy)."""
    kids: dict = {}
    try:
        rows = store.conn.execute("SELECT m.project_id, m.data_json FROM project_meta m JOIN projects p ON p.id = m.project_id "
                                  "WHERE p.archived_at IS NULL").fetchall()
    except Exception:
        return kids
    for r in rows:
        par = (json.loads(r["data_json"] or "{}").get("parent_id") or "")
        if par and par != r["project_id"]:
            kids.setdefault(par, []).append(r["project_id"])
    return kids


def subtree(store, project_id: str, kids: Optional[dict] = None) -> set:
    """The project and its sub-projects at every level."""
    kids = _children(store) if kids is None else kids
    out, stack = {project_id}, [project_id]
    while stack:
        for c in kids.get(stack.pop(), []):
            if c not in out:
                out.add(c)
                stack.append(c)
    return out


def project_counts(store, project_id: Optional[str] = None) -> dict:
    """{project_id: {open, overdue, total, status, own_total, own_open}} for every project (or one): the
    EtapX Manage indicators. A project counts its own annotations AND those of its sub-projects (every
    level); own_* = its own only."""
    today = time.strftime("%Y-%m-%d")
    with store._lock:
        sql = ("SELECT project_id, COUNT(*) AS total, SUM(status IN ('open','in_progress')) AS open, "
               "SUM(status IN ('open','in_progress') AND due_date<>'' AND due_date<?) AS overdue, "
               "SUM(status='open') AS s_open, SUM(status='in_progress') AS s_prog, SUM(status='resolved') AS s_res "
               "FROM annotations WHERE deleted_at IS NULL AND visibility<>'private' AND project_id IS NOT NULL")
        rows = store.conn.execute(sql + " GROUP BY project_id", [today]).fetchall()
        kids = _children(store)
    own = {r["project_id"]: {k: (r[k] or 0) for k in ("total", "open", "overdue", "s_open", "s_prog", "s_res")} for r in rows}
    ids = [project_id] if project_id else set(own) | set(kids) | {c for v in kids.values() for c in v}
    out = {}
    for pid in ids:
        acc = {"total": 0, "open": 0, "overdue": 0, "s_open": 0, "s_prog": 0, "s_res": 0}
        for x in subtree(store, pid, kids):
            for k, v in own.get(x, {}).items():
                acc[k] += v
        if not acc["total"]:
            continue
        status = "open" if acc["s_open"] else "in_progress" if acc["s_prog"] else "resolved" if acc["s_res"] else "closed"
        mine = own.get(pid, {})
        out[pid] = {"total": acc["total"], "open": acc["open"], "overdue": acc["overdue"], "status": status,
                    "own_total": mine.get("total", 0), "own_open": mine.get("open", 0)}
    return out


# ---------------------------------------------------------------------- inbox: what concerns me

def _mentions(text: str, viewer: str, name: str) -> bool:
    t = (text or "").lower()
    keys = {viewer}
    if "@" in viewer:
        keys.add(viewer.split("@", 1)[0])
    if name:
        keys.add(name.lower())
        keys.add(name.lower().replace(" ", ""))
        keys.add(name.lower().split()[0])
    return any(k and ("@" + k) in t for k in keys)


def inbox(store, viewer: str, name: str = "", since: float = 0.0) -> dict:
    """Events since `since` that concern the person (e-mail / name): an annotation assigned to
    them, a reply on one they wrote, a mention @name in a text -- not their own actions.
    {items: [{annotation_id, kind: assigned|reply|mention, by, label, project_id, at}], now}."""
    viewer = (viewer or "").strip().lower()
    name = (name or "").strip()
    now = _now()
    if not viewer and not name:
        return {"items": [], "now": now}
    me = {viewer, name.lower()} - {""}
    out = []
    with store._lock:
        rows = store.conn.execute(
            "SELECT e.*, a.author_json AS a_author, a.assignee, a.target_label, a.project_id, a.body AS a_body, a.title, a.visibility "
            "FROM annotation_events e JOIN annotations a ON a.id = e.annotation_id "
            "WHERE e.created_at>? AND a.deleted_at IS NULL ORDER BY e.id", (since,)).fetchall()
        for r in rows:
            actor = json.loads(r["actor_json"] or "{}")
            if _who(actor) in me or (actor.get("name") or "").lower() in me:
                continue  # my own action
            data = json.loads(r["data_json"] or "{}")
            author = json.loads(r["a_author"] or "{}")
            if r["visibility"] == "private" and _who(author) not in me:
                continue
            kind = None
            if r["kind"] == "created" and (r["assignee"] or "").lower() in me:
                kind = "assigned"
            elif r["kind"] == "edited" and isinstance(data.get("assignee"), dict) and (data["assignee"].get("to") or "").lower() in me:
                kind = "assigned"
            elif r["kind"] == "reply" and (_who(author) in me or (author.get("name") or "").lower() in me):
                kind = "reply"
            if kind is None:
                text = data.get("body", "") if r["kind"] == "reply" else (r["a_body"] + " " + r["title"] if r["kind"] == "created" else "")
                if text and _mentions(text, viewer, name):
                    kind = "mention"
            if kind:
                out.append({"annotation_id": r["annotation_id"], "kind": kind, "by": actor, "label": r["target_label"],
                            "project_id": r["project_id"], "at": r["created_at"]})
    return {"items": out[-50:], "now": now}


# ---------------------------------------------------------------------- an action becomes a task (EtapX Manage)

def to_task(store, aid: str, body: dict) -> dict:
    """Create the EtapX Manage task that carries an annotation out (same title, assignee and
    due date); the annotation keeps the link (history) and goes "in progress"."""
    from . import manage as G

    with store._lock:
        row = _row(store, aid)
        if not row["project_id"]:
            raise ApiError(E.VALIDATION_ERROR, "an annotation on a shared object has no project to put the task in")
        title = (row["title"] or row["body"] or "").strip().splitlines()[0][:200]
        label = row["target_label"]
        item = G.add_item(store, row["project_id"], "task", {
            "title": f"{title} ({label})" if label else title, "assignee": row["assignee"][:120],
            "due_date": row["due_date"], "note": f"Annotation {aid}"})
        actor = _person(body.get("author"))
        _event(store, aid, "task", actor, {"item_id": item["id"], "title": item.get("title", "")})
        if row["status"] == "open":
            store.conn.execute("UPDATE annotations SET status='in_progress', updated_at=? WHERE id=?", (_now(), aid))
            _event(store, aid, "status", actor, {"from": "open", "to": "in_progress"})
        store.conn.commit()
    return {"item": item, "annotation": get(store, aid, _who(actor))}


# ---------------------------------------------------------------------- explicit links (same object)

def link(store, body: dict) -> dict:
    ak, ai = parse_ref(body.get("a"))
    bk, bi = parse_ref(body.get("b"))
    pid = body.get("project_id") or None
    with store._lock:
        if ak in ("function", "location"):
            ai = _declare_fl(store, pid, ak, ai)
        if bk in ("function", "location"):
            bi = _declare_fl(store, pid, bk, bi)
        if ref_str(ak, ai) == ref_str(bk, bi):
            raise ApiError(E.VALIDATION_ERROR, "an object cannot be linked to itself")
        ctx: dict = {}
        for k, i in ((ak, ai), (bk, bi)):
            if not resolve(store, pid, k, i, ctx)["exists"]:
                raise ApiError(E.NOT_FOUND, f"no such {k}: {i}")
        dup = store.conn.execute("SELECT id FROM object_links WHERE (a_kind=? AND a_id=? AND b_kind=? AND b_id=?) OR "
                                 "(a_kind=? AND a_id=? AND b_kind=? AND b_id=?)", (ak, ai, bk, bi, bk, bi, ak, ai)).fetchone()
        if dup:
            return {"link": {"id": dup["id"]}, "existing": True}
        lid = _new_id("ol")
        store.conn.execute("INSERT INTO object_links(id, project_id, a_kind, a_id, b_kind, b_id, author_json, created_at) VALUES (?,?,?,?,?,?,?,?)",
                           (lid, pid, ak, ai, bk, bi, json.dumps(_person(body.get("author"))), _now()))
        store.conn.commit()
        return {"link": {"id": lid, "a": ref_str(ak, ai), "b": ref_str(bk, bi)}, "existing": False}


def links(store, project_id: Optional[str], target: Optional[str] = None) -> dict:
    with store._lock:
        rows = store.conn.execute("SELECT * FROM object_links WHERE project_id IS ?" if not project_id else
                                  "SELECT * FROM object_links WHERE project_id=?", (project_id or None,)).fetchall()
        ctx: dict = {}
        out = []
        for r in rows:
            a, b = ref_str(r["a_kind"], r["a_id"]), ref_str(r["b_kind"], r["b_id"])
            if target and target not in (a, b):
                continue
            out.append({"id": r["id"], "a": resolve(store, project_id, r["a_kind"], r["a_id"], ctx),
                        "b": resolve(store, project_id, r["b_kind"], r["b_id"], ctx), "created_at": r["created_at"]})
        return {"links": out}


def unlink(store, link_id: str) -> dict:
    with store._lock:
        n = store.conn.execute("DELETE FROM object_links WHERE id=?", (link_id,)).rowcount
        store.conn.commit()
        if not n:
            raise ApiError(E.NOT_FOUND, f"no such link: {link_id}")
        return {"deleted": link_id}


# ---------------------------------------------------------------------- no orphan: annotations go with their object

MODEL_KINDS = ("folio", "device", "conductor", "function", "location")


def _exists_now(store, pid: str, r, ctx: dict) -> bool:
    if r["target_kind"] == "folio":
        cur, _ = _follow_folio(store, pid, r["target_id"], r["anchor_revision"], json.loads(r["context_json"] or "{}").get("folio_title", ""))
        if cur is not None and cur != r["target_id"]:
            store.conn.execute("UPDATE annotations SET target_id=?, anchor_revision=? WHERE id=?", (cur, store.get_head_revision_id(pid), r["id"]))
        return cur is not None
    return resolve(store, pid, r["target_kind"], r["target_id"], ctx)["exists"]


def sync_project(store, pid: str) -> dict:
    """After the project's head moved (a change, an undo, a redo, a restore): the annotations of
    objects that no longer exist are deleted with them; those of objects that exist again (undo
    of the deletion) come back. -> {deleted, restored}."""
    with store._lock:
        rows = store.conn.execute(
            f"SELECT * FROM annotations WHERE project_id=? AND target_kind IN ({','.join('?' * len(MODEL_KINDS))}) "
            "AND (deleted_at IS NULL OR deleted_reason='object')", (pid, *MODEL_KINDS)).fetchall()
        if not rows:
            return {"deleted": 0, "restored": 0}
        ctx: dict = {}
        gone, back = 0, 0
        for r in rows:
            alive = _exists_now(store, pid, r, ctx)
            if r["deleted_at"] is None and not alive:
                store.conn.execute("UPDATE annotations SET deleted_at=?, deleted_reason='object', updated_at=? WHERE id=?", (_now(), _now(), r["id"]))
                _event(store, r["id"], "object_deleted", {}, {"label": r["target_label"]})
                gone += 1
            elif r["deleted_at"] is not None and alive:
                store.conn.execute("UPDATE annotations SET deleted_at=NULL, deleted_reason='', updated_at=? WHERE id=?", (_now(), r["id"]))
                _event(store, r["id"], "restored", {}, {"label": r["target_label"]})
                back += 1
        store.conn.commit()
        return {"deleted": gone, "restored": back}


def delete_for_object(conn, kind: str, oid: str, prefix: bool = False) -> int:
    """An object deleted outside the schematic (a 3D model and its objects, a part, a library
    function, a management item, a document, a warehouse record): its annotations go with it
    (soft delete, kept in the history), its links too. `prefix`: every id starting with oid."""
    now = _now()
    cond, arg = ("target_id LIKE ?", oid + "%") if prefix else ("target_id=?", oid)
    ids = [r[0] for r in conn.execute(f"SELECT id FROM annotations WHERE target_kind=? AND {cond} AND deleted_at IS NULL",
                                      (kind, arg)).fetchall()]
    for i in ids:
        conn.execute("UPDATE annotations SET deleted_at=?, deleted_reason='object', updated_at=? WHERE id=?", (now, now, i))
        conn.execute("INSERT INTO annotation_events(annotation_id, kind, actor_json, data_json, created_at) VALUES (?,?,?,?,?)",
                     (i, "object_deleted", "{}", "{}", now))
    conn.execute(f"DELETE FROM object_links WHERE (a_kind=? AND {cond.replace('target_id', 'a_id')}) OR (b_kind=? AND {cond.replace('target_id', 'b_id')})",
                 (kind, arg, kind, arg))
    return len(ids)


# ---------------------------------------------------------------------- store hooks

def retarget(conn, kind_set, old_id: str, new_id: str) -> None:
    """A record merged into another (EtapX Model delete with reassignment): its
    annotations and links follow it."""
    ks = tuple(kind_set)
    q = ",".join("?" * len(ks))
    conn.execute(f"UPDATE annotations SET target_id=? WHERE target_kind IN ({q}) AND target_id=?", (new_id, *ks, old_id))
    conn.execute(f"UPDATE object_links SET a_id=? WHERE a_kind IN ({q}) AND a_id=?", (new_id, *ks, old_id))
    conn.execute(f"UPDATE object_links SET b_id=? WHERE b_kind IN ({q}) AND b_id=?", (new_id, *ks, old_id))


def purge_project(conn, project_id: str) -> None:
    ids = [r[0] for r in conn.execute("SELECT id FROM annotations WHERE project_id=?", (project_id,)).fetchall()]
    for i in ids:
        conn.execute("DELETE FROM annotation_events WHERE annotation_id=?", (i,))
    conn.execute("DELETE FROM annotations WHERE project_id=?", (project_id,))
    conn.execute("DELETE FROM object_links WHERE project_id=?", (project_id,))
    conn.execute("DELETE FROM annotation_alias_index WHERE project_key=?", (project_id,))


# ---------------------------------------------------------------------- the AI assistant

def _target_from_text(store, pid: str, text) -> tuple:
    """What the assistant names: 'device:{uuid}' / 'folio:2' / 'node:{m3d}#3' (references), a
    designation ('K1'), a function / location code ('=A1', '+CAB1'), a folio title, 'project'."""
    if isinstance(text, dict):
        return parse_ref(text)
    text = str(text or "").strip()
    if not text or text.lower() in ("project", "projet"):
        return "project", pid
    if ":" in text and text.split(":", 1)[0] in KINDS:
        k, i = parse_ref(text)
        return k, normalize(store, pid, k, i)
    if text[:1] in "=+":
        k = "function" if text[0] == "=" else "location"
        return k, normalize(store, pid, k, text)
    p = _project(store, pid)
    if p is not None:
        devs = [d for _, d in p._all_devices() if _device_ref(d).lower() == text.lower()]
        if len(devs) == 1:
            return "device", devs[0].id
        if len(devs) > 1:
            raise ApiError(E.VALIDATION_ERROR, f"several devices are named {text}: give device:<id>")
        fol = [d for d in p.diagrams if (d.title or "").lower() == text.lower()]
        if len(fol) == 1:
            return "folio", fol[0].id
    raise ApiError(E.NOT_FOUND, f"no object named {text} in the project")


def compact(store, pid: str, params: dict) -> dict:
    """get_annotations for the assistant: short rows, the open ones first."""
    q = {"project_id": pid, "status": params.get("status") or "open"}
    if q["status"] == "all":
        q["status"] = ""
    for k in ("type", "q"):
        if params.get(k):
            q[k] = params[k]
    if params.get("target"):
        k, i = _target_from_text(store, pid, params["target"])
        q["within" if params.get("include_contents") else "target"] = ref_str(k, i)
    out = list_annotations(store, q)
    rows = [{"id": a["id"], "type": a["type"], "status": a["status"], "priority": a["priority"],
             "on": f"{a['target_kind']} {a['resolved'].get('label') or a['target_label']}"
                   + (f" (folio {a['resolved'].get('folio_title')})" if a["resolved"].get("folio_title") and a["target_kind"] != "folio" else ""),
             "text": (a["title"] + " — " if a["title"] else "") + a["body"][:400], "author": who_text(a["author"]),
             "assignee": a["assignee"], "due_date": a["due_date"], "replies": a["reply_count"], "created_at": round(a["created_at"]),
             "flags": [f for f, on in (("orphan", a["orphan"]), ("overdue", a["overdue"]), ("modified_since", a.get("modified_since"))) if on]}
            for a in out["annotations"][:60]]
    return {"totals": out["totals"], "annotations": rows,
            "types": list(TYPES), "statuses": list(STATUSES)}


def who_text(p: dict) -> str:
    return (p or {}).get("name") or (p or {}).get("email") or ""


AI_OPS = ("create", "update", "reply")
AI_STATUSES = ("open", "in_progress")  # closing / resolving stays a human decision


def validate_ai_actions(store, pid: str, actions) -> list:
    """The assistant's proposal, checked now, applied only when the person clicks Apply:
    [{fr, en}] one line per action."""
    if not isinstance(actions, list) or not actions:
        raise ApiError(E.VALIDATION_ERROR, "actions: a non-empty list")
    if len(actions) > 50:
        raise ApiError(E.VALIDATION_ERROR, "at most 50 actions per proposal")
    out = []
    for a in actions:
        if not isinstance(a, dict) or a.get("op") not in AI_OPS:
            raise ApiError(E.VALIDATION_ERROR, f"op: one of {', '.join(AI_OPS)}")
        if a["op"] == "create":
            k, i = _target_from_text(store, pid, a.get("target"))
            res = resolve(store, pid, k, i)
            if not res["exists"] and k not in ("function", "location"):
                raise ApiError(E.NOT_FOUND, f"no such {k}: {i}")
            typ = _choice(a.get("type"), TYPES, "type", "note")
            text = _text(a.get("text") or a.get("body"), 20000, "text")
            if not text:
                raise ApiError(E.VALIDATION_ERROR, "text required")
            _choice(a.get("priority"), PRIORITIES, "priority", "normal")
            _date(a.get("due_date"))
            out.append({"fr": f"Annotation « {typ} » sur {kind_fr(k)} {res['label'] or i} : {text[:120]}",
                        "en": f"{typ} annotation on {k} {res['label'] or i}: {text[:120]}"})
        else:
            row = _row(store, str(a.get("id") or ""))
            if row["project_id"] != pid:
                raise ApiError(E.NOT_FOUND, f"no such annotation in the project: {a.get('id')}")
            if a["op"] == "reply":
                text = _text(a.get("text") or a.get("body"), 20000, "text")
                if not text:
                    raise ApiError(E.VALIDATION_ERROR, "text required")
                out.append({"fr": f"Réponse à l'annotation sur {row['target_label']} : {text[:120]}",
                            "en": f"Reply to the annotation on {row['target_label']}: {text[:120]}"})
            else:
                ch = a.get("changes") or {}
                if not isinstance(ch, dict) or not ch:
                    raise ApiError(E.VALIDATION_ERROR, "changes required")
                if "status" in ch and ch["status"] not in AI_STATUSES:
                    raise ApiError(E.VALIDATION_ERROR, "the assistant does not resolve or close an annotation: the person does")
                unknown = set(ch) - {"status", "type", "priority", "assignee", "due_date", "title"}
                if unknown:
                    raise ApiError(E.VALIDATION_ERROR, f"unknown changes: {', '.join(sorted(unknown))}")
                out.append({"fr": f"Modifier l'annotation sur {row['target_label']} : " + ", ".join(f"{k} = {v}" for k, v in ch.items()),
                            "en": f"Change the annotation on {row['target_label']}: " + ", ".join(f"{k} = {v}" for k, v in ch.items())})
    return out


def kind_fr(k: str) -> str:
    return {"project": "le projet", "folio": "le folio", "device": "l'appareil", "conductor": "le conducteur",
            "function": "la fonction", "location": "la localisation", "model": "le modèle 3D", "node": "l'objet 3D"}.get(k, k)


def apply_ai_actions(store, pid: str, actions, actor: dict) -> list:
    validate_ai_actions(store, pid, actions)
    done = []
    author = {"kind": "agent", "name": "etap AI assistant", **{k: v for k, v in (actor or {}).items() if k in ("session_id",)}}
    for a in actions:
        if a["op"] == "create":
            k, i = _target_from_text(store, pid, a.get("target"))
            r = create(store, {"project_id": pid, "target": ref_str(k, i), "type": a.get("type") or "note",
                               "body": a.get("text") or a.get("body"), "title": a.get("title") or "",
                               "priority": a.get("priority"), "assignee": a.get("assignee"), "due_date": a.get("due_date"),
                               "context": {"module": "assistant"}, "author": author})
            done.append({"op": "create", "id": r["id"]})
        elif a["op"] == "reply":
            reply(store, a["id"], {"body": a.get("text") or a.get("body"), "author": author})
            done.append({"op": "reply", "id": a["id"]})
        else:
            update(store, a["id"], {**a["changes"], "author": author})
            done.append({"op": "update", "id": a["id"]})
    return done


def start_work(store, pid: str, aid: str) -> dict:
    """The assistant starts on an annotation (an action, usually): what it is about, for the model."""
    with store._lock:
        row = _row(store, aid)
        if row["project_id"] != pid:
            raise ApiError(E.NOT_FOUND, f"no such annotation in the project: {aid}")
        if row["status"] not in OPEN_STATUSES:
            raise ApiError(E.VALIDATION_ERROR, f"annotation {aid} is {row['status']}: nothing to do")
        a = _view(store, row, {}, "")
        return {"id": aid, "type": a["type"], "status": a["status"], "title": a["title"], "text": a["body"],
                "on": {"kind": a["target_kind"], "id": a["target_id"], "label": a["resolved"].get("label") or a["target_label"],
                       "folio_id": a["resolved"].get("folio_id"), "folio": a["resolved"].get("folio_title")},
                "assignee": a["assignee"], "due_date": a["due_date"],
                "replies": [e["body"] for e in get(store, aid)["replies"]][-5:]}


def verify_ai_change(store, aid: str, body: dict) -> dict:
    """The person checks what the assistant did for an annotation: ok -> the annotation is closed;
    not ok -> it goes back to open (with the reason as a reply; the change itself stays in the
    schematic, undo it there if needed). Either way the "to check" mark goes."""
    ok = body.get("ok")
    if not isinstance(ok, bool):
        raise ApiError(E.VALIDATION_ERROR, "ok: true or false")
    actor = _person(body.get("author"))
    comment = _text(body.get("comment"), 4000, "comment")
    with store._lock:
        row = _row(store, aid)
        ctx = json.loads(row["context_json"] or "{}")
        check = ctx.pop("ai_check", None)
        if not check:
            raise ApiError(E.VALIDATION_ERROR, "nothing to check: the assistant made no change for this annotation")
        to = "closed" if ok else "open"
        store.conn.execute("UPDATE annotations SET context_json=?, status=?, updated_at=? WHERE id=?",
                           (json.dumps(ctx, ensure_ascii=False), to, _now(), aid))
        _event(store, aid, "verified", actor, {"ok": ok, "revision_id": check.get("revision_id"), "comment": comment})
        if comment:
            _event(store, aid, "reply", actor, {"body": comment})
        if row["status"] != to:
            _event(store, aid, "status", actor, {"from": row["status"], "to": to})
        store.conn.commit()
    return get(store, aid, _who(actor))


def record_ai_change(store, aid: str, summary: str, revision_id: Optional[str], applied: bool, session_id: str = "") -> None:
    """A change of the schematic made for an annotation: its history says so (a reply signed by the
    assistant, with the revision); applied -> the annotation goes "in progress". Resolving it
    stays the person's decision."""
    author = {"kind": "agent", "name": "etap AI assistant", "session_id": session_id}
    with store._lock:
        try:
            row = _row(store, aid)
        except ApiError:
            return
        if applied:
            text = f"Modification appliquée : {summary}" + (f" (révision {revision_id})" if revision_id else "") + \
                   ". À vérifier : confirmez pour clôturer l'annotation."
            ctx = json.loads(row["context_json"] or "{}")
            checks = ctx.get("ai_check") or {}
            ctx["ai_check"] = {"revision_id": revision_id, "summary": summary[:300], "at": _now(),
                               "count": int(checks.get("count", 0)) + 1 if isinstance(checks, dict) else 1}
            store.conn.execute("UPDATE annotations SET context_json=? WHERE id=?", (json.dumps(ctx, ensure_ascii=False), aid))
        else:
            text = f"Modification proposée refusée : {summary}"
        _event(store, aid, "reply", author, {"body": text, "revision_id": revision_id, "ai_change": True})
        if applied and row["status"] == "open":
            store.conn.execute("UPDATE annotations SET status='in_progress', updated_at=? WHERE id=?", (_now(), aid))
            _event(store, aid, "status", author, {"from": "open", "to": "in_progress"})
        store.conn.execute("UPDATE annotations SET updated_at=? WHERE id=?", (_now(), aid))
        store.conn.commit()
