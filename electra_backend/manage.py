"""EtapX Manage: project management next to the electrical model.

- project sheet (project_meta): status, client, affair number, project manager,
  start and due dates, description;
- tasks, milestones and deliverables (manage_items, one JSON record each);
- dashboard indicators per project: folios, elements, DRC findings of the
  current revision (computed once per head revision and cached), revisions,
  last change, open / overdue tasks, next milestone, deliverables issued;
- the change history comes from the revisions (store.get_change_history) and a
  revision is restored with the existing rollback_change tool (new revision);
- versions (kind "version"): a named, dated state of the model. Creating one freezes
  the current head revision (revision_id, never changed afterwards) and its
  indicators; the version can then be exported / printed (?revision_id=), restored
  (rollback_change) or copied into a new project. The dashboard shows the latest
  version and whether the model changed since.

Nothing here touches the schematic: management data is stored beside it.
Dates are ISO strings "YYYY-MM-DD".
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import threading
import time
import uuid

from . import errors as E
from .errors import ApiError

STATUSES = ("draft", "in_progress", "review", "delivered")
META_FIELDS = {"code": 40, "twin": 5, "see": 5, "status": 20, "client": 120, "affair": 60, "manager": 120, "start_date": 10, "due_date": 10, "description": 30000, "version": 20, "category": 60}
# project types (category): presets stored by key (translated by the UI); any other text is a custom type,
# e.g. one the AI assistant proposed. Independent of the schematic flag ("type": design | manage).
# engineering = system engineering (key kept: the projects typed « Engineering » before stay so),
# installation = installation engineering
CATEGORIES = ("management", "engineering", "installation", "manufacturing", "governance", "procurement", "commissioning")
CATEGORY_NAMES = {"management": "Management", "engineering": "System engineering", "installation": "Installation engineering",
                  "manufacturing": "Manufacturing",
                  "governance": "Governance and coordination", "procurement": "Cost Management and Procurement",
                  "commissioning": "Testing and Commissioning"}
KINDS = ("task", "milestone", "deliverable", "version")
ITEM_FIELDS = {
    "task": {"title": 2000, "assignee": 120, "due_date": 10, "status": 20, "milestone_id": 40, "note": 1000},
    "milestone": {"title": 200, "due_date": 10, "status": 20, "note": 1000},
    "deliverable": {"title": 200, "type": 30, "revision": 10, "status": 20, "issued_date": 10, "note": 1000},
    "version": {"label": 20, "title": 200, "status": 20, "author": 120, "note": 1000},
}
# set by the server when the version is created, read-only afterwards
FROZEN = {"version": ("revision_id", "stats", "frozen_at")}
ITEM_STATUSES = {"task": ("todo", "doing", "done"), "milestone": ("planned", "reached"),
                 "deliverable": ("todo", "issued", "approved"), "version": ("draft", "issued", "approved", "obsolete")}
DELIVERABLE_TYPES = ("folios", "bom", "terminals", "wiring", "pdf", "cad", "project", "other")

_stats_cache: dict = {}  # head revision id -> {folios, devices, drc}
_cache_lock = threading.Lock()


def _bad(msg):
    raise ApiError(E.VALIDATION_ERROR, msg)


def _date(v, name):
    if v in (None, ""):
        return ""
    try:
        _dt.date.fromisoformat(str(v))
    except ValueError:
        _bad(f"{name}: date AAAA-MM-JJ attendue")
    return str(v)


# data types beyond design / manage: a flag in the sheet, the project itself has no schematic
#   twin -> digital twin (3D model, EtapX 3DInsight) ; see -> SEE Schematic Studio (.s2z files, HTML viewer)
FLAG_TYPES = ("twin", "see")


def _flag(v) -> str:
    return "1" if str(v).strip().lower() in ("1", "true", "yes", "oui", "on") else ""


def _clean(data: dict, fields: dict, kind: str = "") -> dict:
    if isinstance(data, dict):
        for f in FLAG_TYPES:
            if f in data and f in fields:
                data = dict(data, **{f: _flag(data[f])})
    if not isinstance(data, dict):
        _bad("object expected")
    unknown = [k for k in data if k not in fields]
    if unknown:
        _bad(f"unknown field(s): {unknown}")
    out = {}
    for k, v in data.items():
        if k.endswith("_date"):
            out[k] = _date(v, k)
            continue
        v = "" if v is None else str(v).strip()
        if len(v) > fields[k]:
            _bad(f"{k}: {fields[k]} caractères au plus")
        out[k] = v
    if "status" in out:
        allowed = STATUSES if not kind else ITEM_STATUSES[kind]
        if out["status"] not in allowed:
            _bad(f"status: one of {list(allowed)}")
    if kind == "deliverable" and out.get("type") and out["type"] not in DELIVERABLE_TYPES:
        _bad(f"type: one of {list(DELIVERABLE_TYPES)}")
    return out


# ---- project sheet ----------------------------------------------------------------------------
def get_meta(store, project_id: str) -> dict:
    with store._lock:
        store._require_project(project_id)
        row = store.conn.execute("SELECT data_json, updated_at FROM project_meta WHERE project_id=?", (project_id,)).fetchone()
    meta = {k: "" for k in META_FIELDS}
    meta["status"] = "draft"
    meta["attributes"] = []
    meta["type"], meta["parent_id"] = "design", ""   # see set_meta
    if row:
        meta.update(json.loads(row["data_json"]))
        meta["updated_at"] = row["updated_at"]
    return meta


# ---- the project overview: rich text (the sheet's editor), kept as a small whitelisted HTML -------
RICH_TAGS = {"p", "br", "b", "strong", "i", "em", "u", "s", "strike", "h2", "h3", "ul", "ol", "li", "a", "blockquote", "div"}
_RICH_DROP = {"script", "style", "iframe", "object", "embed", "svg", "math", "template", "noscript", "head", "title"}


def sanitize_rich(text: str) -> str:
    """Whitelist HTML: the tags of the editor's toolbar, no attribute but a safe href (http, https,
    mailto) on links; everything else is escaped or dropped (script / style contents included).
    Plain text (an older overview) passes unchanged."""
    import html
    from html.parser import HTMLParser

    if not text or "<" not in text:
        return text or ""
    out, skip = [], [0]

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag in _RICH_DROP:
                skip[0] += 1
                return
            if skip[0] or tag not in RICH_TAGS:
                return
            if tag == "a":
                href = dict(attrs).get("href") or ""
                if href.strip().lower().startswith(("http://", "https://", "mailto:")):
                    out.append(f'<a href="{html.escape(href.strip(), quote=True)}" target="_blank" rel="noopener noreferrer">')
                else:
                    out.append("<a>")
            else:
                out.append("<br>" if tag == "br" else f"<{tag}>")

        def handle_startendtag(self, tag, attrs):
            if tag == "br" and not skip[0]:
                out.append("<br>")

        def handle_endtag(self, tag):
            if tag in _RICH_DROP:
                skip[0] = max(0, skip[0] - 1)
                return
            if not skip[0] and tag in RICH_TAGS and tag != "br":
                out.append(f"</{tag}>")

        def handle_data(self, data):
            if not skip[0]:
                out.append(html.escape(data, quote=False))

        def handle_entityref(self, name):
            if not skip[0]:
                out.append(f"&{name};")

        def handle_charref(self, name):
            if not skip[0]:
                out.append(f"&#{name};")

    p = P(convert_charrefs=False)
    p.feed(text)
    p.close()
    return "".join(out)


MAX_ATTRS = 100


def clean_attributes(value) -> list:
    """Project attributes, like the characteristics of an equipment: [{name, value, unit}], in order.
    Also accepts {name: value} or {name: {value, unit}}. Empty rows are dropped; a name appears once."""
    if isinstance(value, dict):
        value = [dict(v, name=k) if isinstance(v, dict) else {"name": k, "value": v} for k, v in value.items()]
    if not isinstance(value, list):
        _bad("attributes: list of {name, value, unit} expected")
    out, seen = [], set()
    for a in value:
        if not isinstance(a, dict):
            _bad("attributes: {name, value, unit} expected")
        unknown = [k for k in a if k not in ("name", "value", "unit")]
        if unknown:
            _bad(f"attributes: unknown field(s) {unknown}")
        name, val = str(a.get("name") or "").strip(), str(a.get("value") if a.get("value") is not None else "").strip()
        unit = str(a.get("unit") or "").strip()
        if not name and not val:
            continue
        if not name:
            _bad(f"attribut sans nom (valeur « {val} »)")
        if len(name) > 60 or len(val) > 200 or len(unit) > 20:
            _bad(f"attribut « {name[:60]} » : nom 60, valeur 200, unité 20 caractères au plus")
        if name.lower() in seen:
            _bad(f"attribut « {name} » en double")
        seen.add(name.lower())
        out.append({"name": name, "value": val, "unit": unit})
    if len(out) > MAX_ATTRS:
        _bad(f"{MAX_ATTRS} attributs au plus")
    return out


PROJECT_TYPES = ("design", "manage")  # an EtapX Schematic project (schematic) | a management-only project
MAX_DEPTH = 8


def _check_parent(store, project_id: str, parent_id: str) -> None:
    """A parent must exist, not be the project itself nor one of its sub-projects."""
    if not parent_id:
        return
    if parent_id == project_id:
        _bad("un projet ne peut pas être son propre parent")
    store._require_project(parent_id)
    seen, cur = {project_id}, parent_id
    for _ in range(MAX_DEPTH + 1):
        if cur in seen:
            _bad("ce rattachement créerait une boucle (le parent est un sous-projet de ce projet)")
        seen.add(cur)
        row = store.conn.execute("SELECT data_json FROM project_meta WHERE project_id=?", (cur,)).fetchone()
        cur = (json.loads(row["data_json"]).get("parent_id") if row else "") or ""
        if not cur:
            return
    _bad(f"{MAX_DEPTH} niveaux de sous-projets au plus")


def _code_free(store, code: str, project_id: str = "") -> None:
    """A project code (e.g. DC-001) is unique among the active projects (case-insensitive)."""
    with store._lock:
        rows = store.conn.execute("SELECT m.project_id, m.data_json, p.title FROM project_meta m JOIN projects p ON p.id = m.project_id "
                                  "WHERE p.archived_at IS NULL AND m.project_id<>? AND m.data_json LIKE ?",
                                  (project_id or "", "%" + code.replace("%", "") + "%")).fetchall()
    for r in rows:
        if str(json.loads(r["data_json"]).get("code") or "").strip().lower() == code.strip().lower():
            _bad(f"code « {code} » déjà utilisé par le projet « {r['title']} »")


_LC_FREE = {"order", "parent_id", "status"}  # what a locked state still lets change (moving, ranking, a transition)


def _lifecycle_guard(store, ref: str, otype: str, data, lifecycle: bool) -> None:
    """With a lifecycle applied to the type, the status is its state: it changes only by a transition;
    a locked state makes the object read-only (it can still be moved / ranked)."""
    if lifecycle or not isinstance(data, dict):
        return
    from . import lifecycle as LC

    if not LC.assignments(store).get(otype):
        return
    if "status" in data and data["status"] not in (None, ""):
        try:
            cur = LC.describe(store, ref)["native"]
        except ApiError:
            cur = None
        if data["status"] != cur:
            raise ApiError(E.VALIDATION_ERROR, "le statut suit le cycle de vie : utilisez Promouvoir / Rétrograder "
                                               "(transition) au lieu de modifier le statut")
    if LC.is_locked(store, ref) and any(k not in _LC_FREE for k in data):
        raise ApiError(E.STRUCTURAL_CONFLICT, "objet verrouillé par son état de cycle de vie : rétrogradez-le pour le modifier")


def set_meta(store, project_id: str, data: dict, _lifecycle: bool = False) -> dict:
    data = dict(data) if isinstance(data, dict) else data
    _lifecycle_guard(store, f"project:{project_id}", "project", data, _lifecycle)
    attrs = clean_attributes(data.pop("attributes")) if isinstance(data, dict) and "attributes" in data else None
    ptype = data.pop("type", None) if isinstance(data, dict) else None
    parent = data.pop("parent_id", None) if isinstance(data, dict) else None
    order = data.pop("order", None) if isinstance(data, dict) else None  # manual rank among its siblings (EtapX Manage list)
    if isinstance(data, dict):  # digital twin (3D model, EtapX 3DInsight) / SEE Schematic Studio: "1" or ""
        for f in FLAG_TYPES:
            if f in data:
                data[f] = _flag(data[f])
    clean = _clean(data, META_FIELDS)
    if order is not None:
        try:
            order = float(order)
        except (TypeError, ValueError):
            _bad("order: number expected")
        if order != order or abs(order) > 1e9:
            _bad("order: number expected")
        clean["order"] = int(order) if order == int(order) else order
    if "description" in clean:
        clean["description"] = sanitize_rich(clean["description"])
    if attrs is not None:
        clean["attributes"] = attrs
    # the data type: design (schematic) | manage (no schematic) | twin (digital twin: 3D model)
    # | see (SEE Schematic Studio: .s2z files shown by the HTML viewer) -- one of them only
    if ptype in FLAG_TYPES:
        clean[ptype] = "1"
        for f in FLAG_TYPES:
            if f != ptype:
                clean[f] = ""
        ptype = "manage"
    if ptype is not None:
        if ptype not in PROJECT_TYPES:
            _bad(f"type: one of {list(PROJECT_TYPES) + list(FLAG_TYPES)}")
        clean["type"] = ptype
        if ptype == "design":
            if any(clean.get(f) for f in FLAG_TYPES):
                _bad("a project is either schematic (design), a digital twin (twin) or SEE Schematic Studio (see), only one")
            for f in FLAG_TYPES:
                clean[f] = ""
    elif any(clean.get(f) for f in FLAG_TYPES):
        clean["type"] = "manage"  # a digital twin / SEE project has no EtapX Schematic schematic
        if clean.get("twin") and clean.get("see"):
            _bad("a project is either a digital twin (twin) or SEE Schematic Studio (see), not both")
        on = "twin" if clean.get("twin") else "see"
        clean["see" if on == "twin" else "twin"] = ""
    if parent is not None:
        parent = str(parent or "").strip()
        with store._lock:
            store._require_project(project_id)
            _check_parent(store, project_id, parent)
        clean["parent_id"] = parent
    if clean.get("code"):
        _code_free(store, clean["code"], project_id)
    meta = get_meta(store, project_id)
    meta.pop("updated_at", None)
    meta.update(clean)
    # dates checked when they change (an order / parent update must not be refused because of older dates)
    if ("start_date" in clean or "due_date" in clean) and meta.get("start_date") and meta.get("due_date") \
            and meta["due_date"] < meta["start_date"]:
        _bad("l'échéance précède la date de début")
    with store._lock:
        store.conn.execute("INSERT INTO project_meta(project_id, data_json, updated_at) VALUES (?,?,?) "
                           "ON CONFLICT(project_id) DO UPDATE SET data_json=excluded.data_json, updated_at=excluded.updated_at",
                           (project_id, json.dumps(meta), time.time()))
        store.conn.commit()
    return get_meta(store, project_id)


# ---- tasks / milestones / deliverables ----------------------------------------------------------
def _item_row(r) -> dict:
    d = json.loads(r["data_json"])
    d.update({"id": r["id"], "project_id": r["project_id"], "kind": r["kind"], "position": r["position"],
              "created_at": r["created_at"], "updated_at": r["updated_at"]})
    return d


def list_items(store, project_id: str, kind: str = None) -> list:
    with store._lock:
        store._require_project(project_id)
        sql, args = "SELECT * FROM manage_items WHERE project_id=?", [project_id]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        rows = store.conn.execute(sql + " ORDER BY kind, position, created_at", args).fetchall()
    return [_item_row(r) for r in rows]


def _get_item(store, item_id: str) -> dict:
    row = store.conn.execute("SELECT * FROM manage_items WHERE id=?", (item_id,)).fetchone()
    if row is None:
        raise ApiError(E.NOT_FOUND, f"no such item: {item_id}")
    return _item_row(row)


def _check_milestone(store, project_id, data):
    mid = data.get("milestone_id")
    if mid:
        row = store.conn.execute("SELECT 1 FROM manage_items WHERE id=? AND project_id=? AND kind='milestone'", (mid, project_id)).fetchone()
        if row is None:
            _bad("milestone_id: jalon inconnu dans ce projet")


def _check_label(store, project_id, label, item_id=""):
    for r in store.conn.execute("SELECT id, data_json FROM manage_items WHERE project_id=? AND kind='version'", (project_id,)).fetchall():
        if r["id"] != item_id and json.loads(r["data_json"]).get("label", "").strip().lower() == label.strip().lower():
            _bad(f"la version « {label} » existe déjà")


def add_item(store, project_id: str, kind: str, data: dict) -> dict:
    if kind not in KINDS:
        _bad(f"kind: one of {list(KINDS)}")
    clean = _clean(data, ITEM_FIELDS[kind], kind)
    if kind == "version":
        if not clean.get("label"):
            _bad("label required")
        clean.setdefault("title", "")
    elif not clean.get("title"):
        _bad("title required")
    clean.setdefault("status", ITEM_STATUSES[kind][0])
    if kind == "deliverable":
        clean.setdefault("type", "other")
        clean.setdefault("revision", "A")
    now = time.time()
    iid = f"mi_{uuid.uuid4().hex[:12]}"
    with store._lock:
        store._require_project(project_id)
        _check_milestone(store, project_id, clean)
        if kind == "version":
            if project_type(store, project_id) == "manage":
                _bad("un projet de gestion n'a pas de schéma : pas de version")
            _check_label(store, project_id, clean["label"])
            head = store.get_head_revision_id(project_id)
            clean.update({"revision_id": head, "stats": _model_stats(store, project_id, head), "frozen_at": now})
        pos = store.conn.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM manage_items WHERE project_id=? AND kind=?",
                                 (project_id, kind)).fetchone()[0]
        if clean.get("status") in ("done", "reached"):
            clean["done_at"] = now
        store.conn.execute("INSERT INTO manage_items(id, project_id, kind, data_json, position, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                           (iid, project_id, kind, json.dumps(clean), pos, now, now))
        store.conn.commit()
        return _get_item(store, iid)


def update_item(store, item_id: str, data: dict, _lifecycle: bool = False) -> dict:
    with store._lock:
        cur = _get_item(store, item_id)
        kind = cur["kind"]
        _lifecycle_guard(store, f"item:{item_id}", kind, {k: v for k, v in (data or {}).items() if k != "position"}, _lifecycle)
        position = data.pop("position", None) if isinstance(data, dict) else None
        clean = _clean(data, ITEM_FIELDS[kind], kind)
        if kind == "version":
            if "label" in clean:
                if not clean["label"]:
                    _bad("label required")
                _check_label(store, cur["project_id"], clean["label"], item_id)
        elif "title" in clean and not clean["title"]:
            _bad("title required")
        _check_milestone(store, cur["project_id"], clean)
        rec = {k: cur[k] for k in ITEM_FIELDS[kind] if k in cur}
        rec.update({k: cur[k] for k in ("done_at",) + FROZEN.get(kind, ()) if k in cur})
        was_done = rec.get("status") in ("done", "reached")
        rec.update(clean)
        now = time.time()
        if rec.get("status") in ("done", "reached") and not was_done:
            rec["done_at"] = now
        elif rec.get("status") not in ("done", "reached"):
            rec.pop("done_at", None)
        if position is not None:
            if not isinstance(position, (int, float)) or isinstance(position, bool):
                _bad("position: number expected")
        store.conn.execute("UPDATE manage_items SET data_json=?, updated_at=?, position=COALESCE(?, position) WHERE id=?",
                           (json.dumps(rec), now, position, item_id))
        store.conn.commit()
        return _get_item(store, item_id)


def delete_item(store, item_id: str) -> None:
    with store._lock:
        cur = _get_item(store, item_id)
        store.conn.execute("DELETE FROM manage_items WHERE id=?", (item_id,))
        from . import annotations as A

        A.delete_for_object(store.conn, "item", item_id)  # its annotations go with it
        try:  # and its lifecycle state
            store.conn.execute("DELETE FROM lifecycle_states WHERE ref=?", (f"item:{item_id}",))
        except Exception:
            pass
        if cur["kind"] == "milestone":  # its tasks stay, detached
            for r in store.conn.execute("SELECT * FROM manage_items WHERE project_id=? AND kind='task'", (cur["project_id"],)).fetchall():
                d = json.loads(r["data_json"])
                if d.get("milestone_id") == item_id:
                    d["milestone_id"] = ""
                    store.conn.execute("UPDATE manage_items SET data_json=? WHERE id=?", (json.dumps(d), r["id"]))
        store.conn.commit()


# ---- indicators ---------------------------------------------------------------------------------
_SAME: dict = {}  # (revision a, revision b) -> same model? (revisions never change)


def _stats_key(head: str) -> str:
    """The stored figures of a revision stay valid until the DRC rules change (drc.py modified)."""
    from . import drc

    try:
        sig = int(os.path.getmtime(drc.__file__))
    except OSError:
        sig = 0
    return f"{head}:{sig}"


def _stored_stats(store, key: str):
    """The figures kept in the database (they survive a server restart, e.g. the auto-reload)."""
    try:
        with store._lock:
            r = store.conn.execute("SELECT stats_json FROM model_stats_cache WHERE key=?", (key,)).fetchone()
        return json.loads(r[0]) if r else None
    except Exception:  # noqa: BLE001 — table not created yet
        return None


def _store_stats(store, key: str, out: dict) -> None:
    try:
        with store._lock:
            store.conn.execute("CREATE TABLE IF NOT EXISTS model_stats_cache (key TEXT PRIMARY KEY, stats_json TEXT NOT NULL)")
            store.conn.execute("INSERT OR REPLACE INTO model_stats_cache (key, stats_json) VALUES (?, ?)", (key, json.dumps(out)))
            store.conn.commit()
    except Exception:  # noqa: BLE001 — read-only database: memory only
        pass


def _model_stats(store, project_id: str, head: str) -> dict:
    """Folios, elements and DRC of a project's head revision: loading the model and running the DRC is the
    costly part of the dashboard, so the result is kept per revision — in memory and in the database."""
    with _cache_lock:
        hit = _stats_cache.get(head)
    if hit:
        return hit
    key = _stats_key(head) if head else ""
    stored = _stored_stats(store, key) if key else None
    if stored is not None:
        with _cache_lock:
            _stats_cache[head] = stored
        return stored
    from .drc import run_drc

    try:
        project = store.load_project(project_id, revision_id=head)
    except ApiError:
        return {"folios": 0, "devices": 0, "drc": {"error": 0, "warning": 0, "info": 0}}
    summary = project.get_project()
    drc = {"error": 0, "warning": 0, "info": 0}
    for f in run_drc(project, scope=None):
        drc[f.severity] = drc.get(f.severity, 0) + 1
    out = {"folios": summary["diagram_count"], "devices": summary["device_count"], "drc": drc}
    with _cache_lock:
        if len(_stats_cache) > 500:
            _stats_cache.clear()
        _stats_cache[head] = out
    if key:
        _store_stats(store, key, out)
    return out


def same_state(store, rev_a: str, rev_b: str) -> bool:
    """True when two revisions hold the same model (a restored version is a new revision)."""
    if not rev_a or not rev_b:
        return False
    if rev_a == rev_b:
        return True
    pair = (rev_a, rev_b) if rev_a < rev_b else (rev_b, rev_a)
    with _cache_lock:
        if pair in _SAME:
            return _SAME[pair]
    with store._lock:  # compared by SQLite: the (large) snapshots are not copied into Python
        r = store.conn.execute("SELECT (SELECT snapshot_qet FROM revisions WHERE id=?) = (SELECT snapshot_qet FROM revisions WHERE id=?)",
                               (rev_a, rev_b)).fetchone()
    same = bool(r and r[0])
    with _cache_lock:
        if len(_SAME) > 5000:
            _SAME.clear()
        _SAME[pair] = same
    return same


def mark_current_versions(store, project_id: str, items: list) -> list:
    """Flag (in place) the versions whose state is the current model."""
    head = store.get_head_revision_id(project_id)
    for i in items:
        if i["kind"] == "version":
            i["current"] = same_state(store, i.get("revision_id"), head)
    return items


def _today() -> str:
    return _dt.date.today().isoformat()


def create_project(store, title: str, ptype: str = "manage", parent_id: str = "", meta: dict = None) -> dict:
    """A project created from EtapX Manage. A management project (type "manage") has no schematic: an
    empty model underneath keeps one storage for everything, and EtapX Schematic never lists it."""
    from qet_parser.native import new_project

    title = str(title or "").strip()
    if not title:
        _bad("title required")
    if ptype in FLAG_TYPES:  # a digital twin (3D model) / SEE Schematic Studio (.s2z): no schematic
        ptype, meta = "manage", dict(meta or {}, **{ptype: "1"})
    if ptype not in PROJECT_TYPES:
        _bad(f"type: one of {list(PROJECT_TYPES)}")
    if parent_id:
        store._require_project(parent_id)
    pid = store.create_project(title[:120], new_project(title[:120]))
    try:
        set_meta(store, pid, dict(meta or {}, type=ptype, parent_id=parent_id or ""))
    except ApiError:
        with store._lock:  # nothing half-made
            store.conn.execute("DELETE FROM revisions WHERE project_id=?", (pid,))
            store.conn.execute("DELETE FROM projects WHERE id=?", (pid,))
            store.conn.commit()
        raise
    return project_indicators(store, pid)


def sub_projects(store, project_id: str) -> list:
    """The direct sub-projects (active), [{id, title, type}]."""
    with store._lock:
        rows = store.conn.execute("SELECT m.project_id, m.data_json, p.title FROM project_meta m JOIN projects p ON p.id = m.project_id "
                                  "WHERE p.archived_at IS NULL AND m.data_json LIKE ?", (f'%{project_id}%',)).fetchall()
    out = []
    for r in rows:
        d = json.loads(r["data_json"])
        if d.get("parent_id") == project_id:
            out.append({"id": r["project_id"], "title": r["title"], "type": d.get("type") or "design"})
    return out


def project_type(store, project_id: str) -> str:
    with store._lock:
        row = store.conn.execute("SELECT data_json FROM project_meta WHERE project_id=?", (project_id,)).fetchone()
    return (json.loads(row["data_json"]).get("type") if row else None) or "design"


def _lc_state(store, ref: str):
    """The lifecycle state of an object (None when its type has no lifecycle)."""
    from . import lifecycle as LC

    try:
        r = LC.states_for(store, [ref])
    except ApiError:
        return None
    return r.get(ref)


def project_indicators(store, project_id: str, items=None, annotation_counts=None) -> dict:
    with store._lock:
        row = store.conn.execute("SELECT id, title, head_revision_id, archived_at FROM projects WHERE id=?", (project_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such project: {project_id}")
        rev = store.conn.execute("SELECT COUNT(*) AS n, MAX(created_at) AS last FROM revisions WHERE project_id=?", (project_id,)).fetchone()
    items = list_items(store, project_id) if items is None else items
    today = _today()
    tasks = [i for i in items if i["kind"] == "task"]
    open_tasks = [t for t in tasks if t.get("status") != "done"]
    miles = sorted([m for m in items if m["kind"] == "milestone" and m.get("status") != "reached"],
                   key=lambda m: (m.get("due_date") or "9999-99-99", m["position"]))
    dels = [d for d in items if d["kind"] == "deliverable"]
    vers = [v for v in items if v["kind"] == "version"]
    last = vers[-1] if vers else None
    meta = get_meta(store, project_id)
    design = meta.get("type") != "manage"
    return {
        "id": row["id"], "title": row["title"], "archived": row["archived_at"] is not None,
        "type": meta.get("type") or "design", "parent_id": meta.get("parent_id") or "",
        "meta": meta,
        # a management project has no schematic: no folio / element / DRC figures
        "model": _model_stats(store, project_id, row["head_revision_id"]) if design else None,
        "lifecycle": _lc_state(store, f"project:{project_id}"),
        "env": _env_of(store, project_id),  # its customer environment (EtapX Admin)
        "revisions": rev["n"], "last_change": rev["last"],
        "tasks": {"total": len(tasks), "open": len(open_tasks),
                  "overdue": sum(1 for t in open_tasks if t.get("due_date") and t["due_date"] < today)},
        "next_milestone": ({"id": miles[0]["id"], "title": miles[0]["title"], "due_date": miles[0].get("due_date", ""),
                            "late": bool(miles[0].get("due_date") and miles[0]["due_date"] < today)} if miles else None),
        "deliverables": {"total": len(dels), "issued": sum(1 for d in dels if d.get("status") in ("issued", "approved")),
                         "approved": sum(1 for d in dels if d.get("status") == "approved")},
        # annotations filed under the project (annotations.py): open / overdue ones
        "annotations": (annotation_counts.get(project_id) or {"total": 0, "open": 0, "overdue": 0}) if annotation_counts is not None
                       else _annotation_counts(store, project_id),
        "version": ({"id": last["id"], "label": last["label"], "status": last.get("status", ""), "count": len(vers),
                     "frozen_at": last.get("frozen_at"),
                     "changed_since": not same_state(store, last.get("revision_id"), row["head_revision_id"])}
                    if last else None),
    }


def _env_of(store, project_id: str):
    """The customer environment of a project (EtapX Admin): {id, code, name, status} | None."""
    try:
        with store._lock:
            r = store.conn.execute("SELECT e.id, e.code, e.name, e.status FROM admin_project_env pe "
                                   "JOIN admin_environments e ON e.id=pe.env_id WHERE pe.project_id=?", (project_id,)).fetchone()
    except Exception:  # noqa: BLE001 — a database without the EtapX Admin tables
        return None
    return {"id": r["id"], "code": r["code"], "name": r["name"], "status": r["status"]} if r else None


def _annotation_counts(store, project_id: str) -> dict:
    from . import annotations as A

    return A.project_counts(store, project_id).get(project_id) or {"total": 0, "open": 0, "overdue": 0}


def dashboard(store, include_archived: bool = False, only=None) -> list:
    """Every project's indicators (only: a set of project ids, e.g. the projects shared with an account)."""
    from . import annotations as A

    counts = A.project_counts(store)  # once for the whole list, not once per project
    return [project_indicators(store, p["id"], annotation_counts=counts)
            for p in store.list_projects(include_archived=include_archived, include_manage=True) if only is None or p["id"] in only]


def history(store, project_id: str, limit: int = 200) -> list:
    """The revisions of a project, newest first, in a compact form."""
    out = []
    head = store.get_head_revision_id(project_id)
    for h in store.get_change_history(project_id)[:limit]:
        cmd = h.get("command") or {}
        drc = {"error": 0, "warning": 0}
        for f in h.get("drc_result") or []:
            if f.get("severity") in drc:
                drc[f["severity"]] += 1
        try:
            actor = json.loads(cmd.get("actor_json") or "{}")
        except ValueError:
            actor = {}
        out.append({"revision_id": h["revision_id"], "created_at": h["created_at"], "status": h["status"],
                    "head": h["revision_id"] == head, "tool": cmd.get("tool_name") or ("import" if not h["parent_revision_id"] else ""),
                    "intent": cmd.get("intent_text") or "", "actor": actor.get("name") or actor.get("type") or "",
                    "changes": len(h.get("diff") or []), "drc": drc})
    return out


# ---- project documents ------------------------------------------------------------------------
# Any file describing the project (specification, client brief, offer...). The assistant reads
# the text of docx / xlsx / text files; a pdf or an image is handed to it as an attachment of the
# conversation (route /assistant/sessions/<sid>/attachments/from-project-file).
MAX_DOC_BYTES = 200 * 1024 * 1024  # a zipped project, a 3D model, scans…
MAX_DOCS = 50
# where a document comes from: the content of an engineering project (its raw data: 3D models, schematics,
# anything else) or a file merely attached to the project (specification, offer...: the default)
DOC_SOURCES = ("raw_3d", "raw_schematic", "raw_other", "attached")


# the raw data an engineering project holds: schematics for system engineering, 3D for installation
# engineering; any other project: attached files only
SOURCES_BY_CATEGORY = {"engineering": ("raw_schematic", "raw_other", "attached"),
                       "installation": ("raw_3d", "raw_other", "attached")}


def doc_sources(store, project_id: str) -> tuple:
    """The sources a project's documents may have (its project type)."""
    return SOURCES_BY_CATEGORY.get(get_meta(store, project_id).get("category") or "", ("attached",))


def _check_source(source, store=None, project_id=None) -> str:
    source = str(source or "attached").strip().lower()
    if source not in DOC_SOURCES:
        _bad(f"source inconnue : {source} (attendu : {', '.join(DOC_SOURCES)})")
    if store is not None and project_id and source not in doc_sources(store, project_id):
        _bad(f"source « {source} » non prévue pour ce type de projet (possibles : {', '.join(doc_sources(store, project_id))})")
    return source


def _doc_kind(name: str, mime: str) -> tuple:
    from .assistant import attachments as A

    try:
        return A.classify(name, mime)
    except A.AttachmentError:  # .doc, .odt, .pptx, .dwg...: kept, downloadable, not readable by the assistant
        return "other", (mime or "application/octet-stream").split(";")[0].strip() or "application/octet-stream"


def _doc_row(r) -> dict:
    return {"id": r["id"], "project_id": r["project_id"], "name": r["name"], "mime": r["mime"], "kind": r["kind"],
            "size": r["size"], "created_at": r["created_at"], "has_text": bool(r["text"]),
            "chars": len(r["text"] or ""), "source": r["source"] or "attached",
            "model_id": (r["model_id"] if "model_id" in r.keys() else None) or None}


def add_document(store, project_id: str, name: str, mime: str, data: bytes, source: str = "attached",
                 any_type: bool = False) -> dict:
    """any_type: the source is not checked against the project type (a GLB imported for a project through the
    3DInsight API: a raw 3D file whatever the project's type)."""
    from .assistant import attachments as A

    source = _check_source(source, None if any_type else store, project_id)
    name = A.safe_name(name)
    if not data:
        _bad("fichier vide")
    if len(data) > MAX_DOC_BYTES:
        _bad(f"fichier trop volumineux ({len(data) // 1024} Ko > {MAX_DOC_BYTES // (1024 * 1024)} Mo)")
    kind, mime = _doc_kind(name, mime)
    text = None
    if kind in READ_KINDS:
        try:
            text = A.extract_text(kind, data)
        except A.AttachmentError:
            text = None  # kept anyway; the assistant just cannot read it
    did = f"pf_{uuid.uuid4().hex[:12]}"
    with store._lock:
        store._require_project(project_id)
        n = store.conn.execute("SELECT COUNT(*) FROM project_files WHERE project_id=?", (project_id,)).fetchone()[0]
        if n >= MAX_DOCS:
            _bad(f"{MAX_DOCS} documents au plus par projet")
        store.conn.execute("INSERT INTO project_files(id, project_id, name, mime, kind, size, data, text, created_at, source) "
                           "VALUES (?,?,?,?,?,?,?,?,?,?)", (did, project_id, name, mime, kind, len(data), data, text, time.time(), source))
        store.conn.commit()
    if source == "raw_3d":  # a .glb: a model of EtapX 3DInsight too
        sync_raw_3d(store, project_id)
    return get_document(store, did)


def sync_raw_3d(store, project_id=None) -> int:
    """The raw 3D files (.glb) of EtapX Manage are the models of EtapX 3DInsight: each one not handled yet becomes
    a model of its project, whose file stays the document (kept once). -> the number of models added.
    project_id None: every project."""
    from . import insight3d as I

    with store._lock:  # the index (source, model_id, project_id): the files themselves are not read here
        sql, args = "SELECT id, project_id FROM project_files WHERE source='raw_3d' AND model_id IS NULL", []
        if project_id:
            sql += " AND project_id=?"
            args.append(project_id)
        todo = store.conn.execute(sql, args).fetchall()
    added = 0
    for t in todo:
        with store._lock:
            r = store.conn.execute("SELECT name, size, data FROM project_files WHERE id=?", (t["id"],)).fetchone()
        if r is None:
            continue
        mid = ""
        if str(r["name"]).lower().endswith(".glb") and r["size"] <= I.MAX_BYTES:
            try:
                summary = I.analyse_glb(bytes(r["data"]))
                with store._lock:  # the model and its tie to the document together
                    mid = store.add_insight_model(r["name"], bytes(r["data"]), summary, t["project_id"], keep_data=False)["id"]
                    store.conn.execute("UPDATE project_files SET model_id=? WHERE id=?", (mid, t["id"]))
                    store.conn.commit()
                added += 1
                continue
            except Exception:  # noqa: BLE001 -- not a readable GLB: kept in EtapX Manage only
                mid = ""
        with store._lock:
            store.conn.execute("UPDATE project_files SET model_id=? WHERE id=?", (mid, t["id"]))
            store.conn.commit()
    return added


def set_document_source(store, doc_id: str, source: str) -> dict:
    """Move a document to another source (e.g. a file dropped in the wrong group)."""
    doc = get_document(store, doc_id)  # 404 first
    source = _check_source(source, store, doc["project_id"])
    if doc.get("model_id") and source != "raw_3d":
        _bad("ce fichier est une maquette EtapX 3DInsight : il reste dans les données brutes 3D")
    with store._lock:
        store.conn.execute("UPDATE project_files SET source=? WHERE id=?", (source, doc_id))
        store.conn.commit()
    if source == "raw_3d":
        sync_raw_3d(store, doc["project_id"])
    return get_document(store, doc_id)


READ_KINDS = ("text", "xlsx", "docx", "s2z", "s3z")  # project documents whose text the assistant reads


def _reclassify(store, project_id: str) -> None:
    """Documents kept as « other » before their format was read (.s2z, .s3z...): read them now."""
    from .assistant import attachments as A

    with store._lock:
        rows = store.conn.execute("SELECT id, name, mime FROM project_files WHERE project_id=? AND kind='other'", (project_id,)).fetchall()
    for r in rows:
        kind, mime = _doc_kind(r["name"], r["mime"])
        if kind not in READ_KINDS:
            continue
        with store._lock:
            data = store.conn.execute("SELECT data FROM project_files WHERE id=?", (r["id"],)).fetchone()["data"]
        try:
            text = A.extract_text(kind, data)
        except A.AttachmentError:
            text = None
        with store._lock:
            store.conn.execute("UPDATE project_files SET kind=?, mime=?, text=? WHERE id=?", (kind, mime, text, r["id"]))
            store.conn.commit()


def list_documents(store, project_id: str) -> list:
    _reclassify(store, project_id)
    with store._lock:
        store._require_project(project_id)
        rows = store.conn.execute("SELECT id, project_id, name, mime, kind, size, text, created_at, source, model_id FROM project_files "
                                  "WHERE project_id=? ORDER BY created_at", (project_id,)).fetchall()
    return [_doc_row(r) for r in rows]


def get_document(store, doc_id: str, with_data: bool = False) -> dict:
    with store._lock:
        r = store.conn.execute("SELECT * FROM project_files WHERE id=?", (doc_id,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"no such document: {doc_id}")
    out = _doc_row(r)
    if with_data:
        out["data"], out["text"] = r["data"], r["text"]
    return out


# ---- SEE Schematic Studio: the .s2z files of a project, for the HTML viewer (static/s2z_viewer.html)
S2Z_IMAGE_MIMES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "bmp": "image/bmp"}


def _s2z_doc(store, doc_id: str):
    d = get_document(store, doc_id, with_data=True)
    if not str(d["name"]).lower().endswith(".s2z"):
        _bad("not a SEE .s2z file")
    return d


def s2z_view(store, doc_id: str) -> dict:
    """The content of a .s2z (SEE Electrical export: zip of JSON) for the viewer: folder attributes,
    settings, layers, components, blocks {name: entities}, pages, image entries."""
    from .assistant import attachments as A

    d = _s2z_doc(store, doc_id)
    try:
        with A._open_zip(d["data"], A.MAX_S2Z_UNZIPPED) as z:
            names = z.namelist()
            j = lambda n: A._s2z_json(z, n) or {}  # noqa: E731
            meta, drawing, settings, layers = j("Metadata.json"), j("Drawing.json"), j("Settings.json"), j("Layers.json")
            comps, blocks, pages = j("Components.json"), j("Blocks.json"), j("Pages.json")
    except A.AttachmentError as exc:
        _bad(str(exc))
    except Exception as exc:  # noqa: BLE001 — a damaged archive
        _bad(f"fichier .s2z illisible : {exc}")
    return {"id": d["id"], "name": d["name"], "project_id": d["project_id"], "size": d["size"],
            "attributes": (meta.get("metaAttributes") or []) or (drawing.get("attributes") or []),
            "settings": settings.get("settings") or {}, "defaults": settings.get("defaults") or {},
            "layers": layers.get("layers") or [],
            "components": (comps.get("components") or []) if isinstance(comps, dict) else [],
            "blocks": {b.get("name"): b.get("entities") or [] for b in (blocks.get("blocks") or []) if isinstance(b, dict)},
            "pages": pages.get("pages") or [],
            "images": [n for n in names if n.rsplit(".", 1)[-1].lower() in S2Z_IMAGE_MIMES]}


def s2z_entry(store, doc_id: str, entry: str) -> tuple:
    """An image of a .s2z (logo, picture of a page) -> (bytes, mime)."""
    from .assistant import attachments as A

    d = _s2z_doc(store, doc_id)
    ext = entry.rsplit(".", 1)[-1].lower()
    if ext not in S2Z_IMAGE_MIMES or "/" in entry or "\\" in entry:
        _bad("image entries only")
    with A._open_zip(d["data"], A.MAX_S2Z_UNZIPPED) as z:
        if entry not in z.namelist():
            raise ApiError(E.NOT_FOUND, f"no such entry: {entry}")
        return A._read_entry(z, entry), S2Z_IMAGE_MIMES[ext]


def delete_document(store, doc_id: str) -> None:
    """A raw 3D file that is a model of EtapX 3DInsight: the model goes with it (one file)."""
    doc = get_document(store, doc_id)  # 404 first
    if doc.get("model_id"):  # a released 3D model: not deleted (user request 2026-12-05)
        from . import warehouse as W

        try:
            W.ensure_model_unlocked(store, doc["model_id"])
        except ApiError as exc:
            if exc.code != E.NOT_FOUND:
                raise
    with store._lock:
        store.conn.execute("DELETE FROM project_files WHERE id=?", (doc_id,))
        if doc.get("model_id"):
            try:
                store._delete_model_rows(doc["model_id"])
            except ApiError:
                pass  # already gone
        from . import annotations as A
        from . import raw_sync

        A.delete_for_object(store.conn, "file", doc_id)
        try:  # the 3D models it gave data to (their model objects follow: "Mise à jour du modèle")
            fed = [r[0] for r in store.conn.execute("SELECT DISTINCT model_id FROM model_enrichment WHERE source_id=?", (doc_id,))]
        except Exception:  # noqa: BLE001 -- no synchronisation ever
            fed = []
        raw_sync.forget(store.conn, source_id=doc_id)  # the enrichment of 3D models it gave
        from . import model as MD

        for mid in fed:
            MD.update_from_mockup(store.conn, mid, "source_deleted", commit=False)
        store.conn.commit()


# ---- what the AI assistant sees and may propose ----------------------------------------------------
def snapshot(store, project_id: str) -> dict:
    """Everything the assistant needs to answer about the project's management (read only)."""
    items = mark_current_versions(store, project_id, list_items(store, project_id))
    ind = project_indicators(store, project_id, items)
    keep = ("id", "title", "label", "assignee", "due_date", "status", "milestone_id", "type", "revision", "issued_date",
            "author", "note", "current")
    by_kind = {k: [{f: i[f] for f in keep if i.get(f) not in (None, "")} for i in items if i["kind"] == k] for k in KINDS}
    kids = sub_projects(store, project_id)
    return {"project_id": project_id, "title": ind["title"], "archived": ind["archived"], "today": _today(),
            "type": ind["type"], "parent_id": ind["parent_id"], "sub_projects": kids,
            "sheet": {k: v for k, v in ind["meta"].items() if k != "updated_at"},
            "indicators": {"model": ind["model"], "revisions": ind["revisions"], "tasks": ind["tasks"],
                           "next_milestone": ind["next_milestone"], "deliverables": ind["deliverables"],
                           "version": ind["version"]},
            "tasks": by_kind["task"], "milestones": by_kind["milestone"], "deliverables": by_kind["deliverable"],
            "versions": by_kind["version"],
            "documents": [{k: d[k] for k in ("id", "name", "kind", "size", "has_text", "chars")}
                          for d in list_documents(store, project_id)],
            "allowed": {"status": list(STATUSES), "category_presets": CATEGORY_NAMES, "task_status": list(ITEM_STATUSES["task"]),
                        "milestone_status": list(ITEM_STATUSES["milestone"]),
                        "deliverable_status": list(ITEM_STATUSES["deliverable"]),
                        "deliverable_types": list(DELIVERABLE_TYPES), "version_status": list(ITEM_STATUSES["version"])}}


def portfolio(store) -> dict:
    """All the active projects in a compact form (the AI assistant on the EtapX Manage dashboard)."""
    rows = dashboard(store)
    out = []
    for p in rows:
        m = p["meta"]
        cat = m.get("category") or ""
        out.append({"id": p["id"], "title": p["title"], "schematic": p["type"] != "manage",
                    "type": CATEGORY_NAMES.get(cat, cat), "parent_id": p["parent_id"], "status": m.get("status"),
                    "lifecycle_state": (p.get("lifecycle") or {}).get("label"),
                    "code": m.get("code") or "", "environment": (p.get("env") or {}).get("code") or "",
                    "digital_twin": bool(m.get("twin")), "see_schematic_studio": bool(m.get("see")), "client": m.get("client") or "", "affair": m.get("affair") or "",
                    "manager": m.get("manager") or "",
                    "due_date": m.get("due_date") or "", "version": (p["version"] or {}).get("label") or m.get("version") or "",
                    "tasks": p["tasks"], "next_milestone": p["next_milestone"], "deliverables": p["deliverables"],
                    "drc_errors": (p["model"] or {}).get("drc", {}).get("error", 0) if p["model"] else None})
    return {"today": _today(), "count": len(out), "projects": out}


def portfolio_line(store) -> str:
    pf = portfolio(store)
    late = [p for p in pf["projects"] if p["tasks"]["overdue"]]
    over = [p for p in pf["projects"] if p["due_date"] and p["due_date"] < pf["today"] and p["status"] != "delivered"]
    return (f"{pf['count']} projet(s) actif(s), {len(late)} avec des tâches en retard"
            + (f" ({', '.join('« ' + p['title'] + ' »' for p in late[:6])})" if late else "")
            + f", {len(over)} à échéance dépassée")


def summary_line(store, project_id: str) -> str:
    """One line for the assistant's context."""
    s = snapshot(store, project_id)
    m, ind = s["sheet"], s["indicators"]
    cat = m.get("category") or ""
    parts = ([f"code {m['code']}"] if m.get("code") else []) + (["maquette numérique (EtapX 3DInsight)"] if m.get("twin") else []) + (["SEE Schematic Studio (fichiers .s2z, visionneuse)"] if m.get("see") else []) + [("schématique (projet EtapX Schematic)" if s["type"] == "design" else "non schématique (pas de schéma EtapX Schematic)"),
             f"type de projet {CATEGORY_NAMES.get(cat, cat) or 'non renseigné'}", f"statut {m.get('status')}"]
    if s["parent_id"]:
        try:
            parts.append(f"sous-projet de « {store.project_title(s['parent_id'])} »")
        except ApiError:
            pass
    if s["sub_projects"]:
        parts.append("sous-projets : " + ", ".join(f"« {k['title']} »" for k in s["sub_projects"][:10]))
    for k, lbl in (("client", "client"), ("affair", "affaire"), ("version", "n° de version"), ("manager", "chef de projet"), ("due_date", "échéance")):
        if m.get(k):
            parts.append(f"{lbl} {m[k]}")
    if m.get("attributes"):
        parts.append("attributs : " + ", ".join(f"{a['name']} = {a['value']}{(' ' + a['unit']) if a['unit'] else ''}"
                                                for a in m["attributes"][:15]))
    parts.append(f"{ind['tasks']['open']} tâche(s) ouverte(s) dont {ind['tasks']['overdue']} en retard")
    parts.append(f"{len(s['milestones'])} jalon(s), {len(s['deliverables'])} livrable(s)")
    if ind["version"]:
        parts.append(f"dernière version {ind['version']['label']}" + (" (schéma modifié depuis)" if ind["version"]["changed_since"] else ""))
    if s["documents"]:
        parts.append("documents : " + ", ".join(f"{d['id']} « {d['name']} » ({d['kind']})" for d in s["documents"][:10]))
    return "; ".join(parts)


MAX_ACTIONS = 200
_OPS = ("set_meta", "add_task", "add_milestone", "add_deliverable", "update_item", "delete_item", "create_version",
        "add_project", "add_sub_project", "from_template", "save_template", "update_template", "delete_template",
        "move_project", "rename_project", "archive_project", "restore_project")
_ITEM_OPS = ("set_meta", "add_task", "add_milestone", "add_deliverable")


def _fmt(fields: dict) -> str:
    def val(k, v):
        if k == "attributes":
            return "[" + "; ".join(f"{a['name']} = {a['value']}{(' ' + a['unit']) if a['unit'] else ''}" for a in v) + "]"
        return v
    return ", ".join(f"{k} = {val(k, v)}" for k, v in fields.items() if v not in (None, ""))


def find_project(store, value, what="project", include_archived=False) -> str:
    """A project by id, or by its title (case-insensitive, it must be unique) -> its id."""
    v = str(value or "").strip()
    if not v:
        _bad(f"{what} required (id or title)")
    arch = "" if include_archived else " AND archived_at IS NULL"
    with store._lock:
        r = store.conn.execute("SELECT id FROM projects WHERE id=?" + arch, (v,)).fetchone()
        rows = [] if r else store.conn.execute("SELECT id FROM projects WHERE lower(trim(title))=lower(?)" + arch, (v,)).fetchall()
    if r:
        return r["id"]
    if not rows:  # by project code
        with store._lock:
            cand = store.conn.execute("SELECT m.project_id, m.data_json FROM project_meta m JOIN projects p ON p.id = m.project_id"
                                      + (" WHERE p.archived_at IS NULL" if not include_archived else "")).fetchall()
        rows = [{"id": c["project_id"]} for c in cand
                if str(json.loads(c["data_json"]).get("code") or "").strip().lower() == v.lower()]
    if len(rows) == 1:
        return rows[0]["id"]
    if len(rows) > 1:
        _bad(f"{what} « {v} »: several projects have this title, give its id (get_portfolio)")
    _bad(f"{what} « {v} »: no such project (neither a ref of this proposal, nor a project id or title)")


def _move_action(store, pid, parent, position, target) -> dict:
    """move_project, checked: the new parent exists and is not the project itself or one of its sub-projects."""
    if parent in (None, "", "-", "root", "none"):
        new = ""
    else:
        key = target(parent, "parent")
        if key[0] != "id":
            _bad("parent: an existing project (a project created in this proposal does not exist yet: create it "
                 "first in another proposal, or create the sub-project directly under it)")
        new = key[1]
    if new and (new == pid or new in _descendants(store, pid)):
        _bad("a project cannot be moved under itself or under one of its own sub-projects")
    if position not in (None, ""):
        try:
            position = max(0, int(position))
        except (TypeError, ValueError):
            _bad("position: a number (0 = first)")
    else:
        position = None
    name, pname = store.project_title(pid), (store.project_title(new) if new else "")
    where_fr = f"sous « {pname} »" if new else "au premier niveau (projet racine)"
    where_en = f"under “{pname}”" if new else "to the top level (root project)"
    pos = "" if position is None else f", position {position + 1}"
    return {"action": {"op": "move_project", "project": pid, "parent": new, "position": position},
            "fr": f"Déplacer « {name} » {where_fr}{pos}", "en": f"Move “{name}” {where_en}{pos}"}


def _place(store, pid, parent, position):
    """Rank a moved project among its new siblings (meta.order): at `position`, or last."""
    with store._lock:
        rows = store.conn.execute("SELECT m.project_id, m.data_json, p.rowid AS rid FROM project_meta m JOIN projects p "
                                  "ON p.id = m.project_id WHERE p.archived_at IS NULL").fetchall()
    sib = []
    for r in rows:
        d = json.loads(r["data_json"])
        if (d.get("parent_id") or "") == (parent or "") and r["project_id"] != pid:
            sib.append((d.get("order") if isinstance(d.get("order"), (int, float)) else float("inf"), -r["rid"], r["project_id"]))
    ids = [x[2] for x in sorted(sib)]
    ids.insert(len(ids) if position is None else min(position, len(ids)), pid)
    for i, x in enumerate(ids):
        set_meta(store, x, {"order": (i + 1) * 10})


def _descendants(store, project_id: str, include_archived: bool = False) -> set:
    """Ids of the sub-projects of a project, at every level (active ones, or all)."""
    with store._lock:
        rows = store.conn.execute("SELECT m.project_id, m.data_json FROM project_meta m JOIN projects p ON p.id = m.project_id"
                                  + ("" if include_archived else " WHERE p.archived_at IS NULL")).fetchall()
    kids = {}
    for r in rows:
        par = json.loads(r["data_json"]).get("parent_id") or ""
        if par:
            kids.setdefault(par, []).append(r["project_id"])
    out, stack = set(), [project_id]
    while stack:
        for c in kids.get(stack.pop(), []):
            if c not in out and c != project_id:
                out.add(c)
                stack.append(c)
    return out


def validate_actions(store, project_id: str, actions) -> list:
    """Check a list of proposed management changes WITHOUT applying anything.
    project_id: the current project, or "" on the dashboard (then only new projects can be created).
    A proposal can build a whole structure: add_project / add_sub_project {ref, title, type, parent, fields}
    create projects (a ref names it for the later actions), and set_meta / add_task / add_milestone /
    add_deliverable take an optional `project` (the ref of a project created above, or the id of the
    current project or one of its sub-projects).
    -> [{"action": normalized, "fr": text, "en": text}]. Raises ApiError (VALIDATION_ERROR)."""
    if not isinstance(actions, list) or not actions:
        _bad("actions: non-empty list expected")
    if len(actions) > MAX_ACTIONS:
        _bad(f"{MAX_ACTIONS} actions au plus par proposition")
    project_id = str(project_id or "")
    if project_id:
        store._require_project(project_id)
    allowed_ids = ({project_id} | _descendants(store, project_id)) if project_id else set()
    scopes = {}  # ("id", pid) | ("ref", ref) -> {items, miles, new_miles, labels, title}

    def scope(key):
        if key not in scopes:
            if key[0] == "id":
                its = {i["id"]: i for i in list_items(store, key[1])}
                scopes[key] = {"items": its, "title": store.project_title(key[1]),
                               "miles": {i["title"].strip().lower(): i["id"] for i in its.values() if i["kind"] == "milestone"},
                               "labels": {(i.get("label") or "").strip().lower() for i in its.values() if i["kind"] == "version"},
                               "new_miles": set()}
            else:
                scopes[key] = {"items": {}, "miles": {}, "labels": set(), "new_miles": set(), "title": refs[key[1]]}
        return scopes[key]

    refs = {}  # ref -> title of a project created earlier in the proposal
    new_codes = set()

    def target(value, what="project"):
        """A `project` / `parent` value -> ("ref", ref) | ("id", pid)."""
        if value in (None, ""):
            if not project_id:
                _bad(f"{what}: no current project here (dashboard): give the ref of a project created above")
            return ("id", project_id)
        v = str(value).strip()
        if v in refs:
            return ("ref", v)
        if v in allowed_ids:
            return ("id", v)
        return ("id", find_project(store, v, what=what))

    def where(key):
        t = scope(key)["title"]
        return (f" — « {t} »", f" — “{t}”") if key != ("id", project_id) else ("", "")

    # from_template: replaced by the add_project / add_sub_project / items it stands for
    expanded = []
    for n, a in enumerate(actions, 1):
        if isinstance(a, dict) and a.get("op") == "from_template":
            try:
                tpl = get_template(store, a.get("template"))
                expanded.extend(template_actions(tpl, a.get("title"), a.get("parent") or None, a.get("start_date"),
                                                 prefix=f"t{n}.", root_ref=a.get("ref"), code=a.get("code")))
            except ApiError as exc:
                raise ApiError(E.VALIDATION_ERROR, f"action {n} (from_template): {exc.message}") from None
        else:
            expanded.append(a)
    actions = expanded
    if len(actions) > MAX_ACTIONS:
        _bad(f"{MAX_ACTIONS} actions au plus par proposition (modèle compris)")
    tpl_names = {t["name"].strip().lower(): t["id"] for t in list_templates(store)}
    out = []
    for n, a in enumerate(actions, 1):
        if not isinstance(a, dict) or a.get("op") not in _OPS:
            _bad(f"action {n}: op one of {list(_OPS)}")
        op, a = a["op"], {k: v for k, v in a.items() if k != "op"}
        try:
            if op == "move_project":
                key = target(a.get("project"))
                if key[0] != "id":
                    _bad("project: an existing project (give the parent directly in add_sub_project for a new one)")
                out.append(_move_action(store, key[1], a.get("parent"), a.get("position"), target))
                continue
            if op == "rename_project":
                key = target(a.get("project"))
                if key[0] != "id":
                    _bad("project: an existing project")
                title = str(a.get("title") or "").strip()
                if not title or len(title) > 120:
                    _bad("title required (120 characters at most)")
                if project_type(store, key[1]) != "manage":
                    _bad("an EtapX Schematic project (with a schematic) is renamed in EtapX Schematic: open_project then "
                         "set_project_properties {title}, or the rename button of EtapX Manage")
                old = store.project_title(key[1])
                out.append({"action": {"op": op, "project": key[1], "title": title},
                            "fr": f"Renommer le projet « {old} » en « {title} »", "en": f"Rename project “{old}” to “{title}”"})
                continue
            if op in ("archive_project", "restore_project"):
                arch = op == "archive_project"
                pid_ = find_project(store, a.get("project"), include_archived=not arch)
                subs = a.get("include_sub_projects", True) is not False
                tree = _descendants(store, pid_, include_archived=not arch) if subs else set()
                with store._lock:
                    rows = {r["id"]: r for r in store.conn.execute("SELECT id, archived_at FROM projects").fetchall()}
                tree = {x for x in tree if (rows[x]["archived_at"] is None) == arch}
                if (rows[pid_]["archived_at"] is None) != arch:
                    _bad("this project is already " + ("in the recycle bin" if arch else "active"))
                name = store.project_title(pid_)
                more_fr = f" et ses {len(tree)} sous-projet(s)" if tree else ""
                more_en = f" and its {len(tree)} sub-project(s)" if tree else ""
                out.append({"action": {"op": op, "project": pid_, "projects": [pid_] + sorted(tree)},
                            "fr": (f"Mettre à la corbeille « {name} »{more_fr} (restaurable)" if arch
                                   else f"Restaurer « {name} »{more_fr}"),
                            "en": (f"Move “{name}”{more_en} to the recycle bin (can be restored)" if arch
                                   else f"Restore “{name}”{more_en}")})
                continue
            if op == "save_template":
                key = target(a.get("project"))
                if key[0] != "id":
                    _bad("project: an existing project (a project created in this proposal does not exist yet)")
                name, desc = _tpl_text(a.get("name"), a.get("description"))
                repl = a.get("replace") is True
                exists = name.lower() in tpl_names
                if exists and not repl:
                    _bad(f"le modèle « {name} » existe déjà : replace: true pour le remplacer (après accord de la "
                         f"personne), ou un autre nom")
                tpl_names[name.lower()] = "new"
                inc = a.get("include_items", True) is not False
                verb_fr = "Remplacer le modèle" if exists else "Enregistrer comme modèle"
                verb_en = "Replace template" if exists else "Save as template"
                out.append({"action": {"op": op, "project": key[1], "name": name, "description": desc, "include_items": inc,
                                       "replace": exists},
                            "fr": f"{verb_fr} « {name} » avec la structure de « {scope(key)['title']} »"
                                  + ("" if inc else " (sans jalons, tâches ni livrables)"),
                            "en": f"{verb_en} “{name}” with the structure of “{scope(key)['title']}”"
                                  + ("" if inc else " (without milestones, tasks or deliverables)")})
                continue
            if op in ("update_template", "delete_template"):
                tpl = get_template(store, a.get("template"))
                if op == "delete_template":
                    out.append({"action": {"op": op, "template": tpl["id"]}, "fr": f"Supprimer le modèle « {tpl['name']} »",
                                "en": f"Delete template “{tpl['name']}”"})
                    continue
                ch = {}
                if "name" in a or "description" in a:
                    name, desc = _tpl_text(a.get("name", tpl["name"]), a.get("description", tpl["description"]))
                    if name.lower() != tpl["name"].strip().lower() and name.lower() in tpl_names:
                        _bad(f"le modèle « {name} » existe déjà")
                    ch.update(name=name, description=desc)
                if "structure" in a:
                    ch["structure"] = clean_structure(a["structure"])
                if not ch:
                    _bad("name, description or structure required")
                out.append({"action": {"op": op, "template": tpl["id"], "fields": ch},
                            "fr": f"Modifier le modèle « {tpl['name']} » : " + ", ".join(ch),
                            "en": f"Change template “{tpl['name']}”: " + ", ".join(ch)})
                continue
            if op in ("add_project", "add_sub_project"):
                title = str(a.get("title") or "").strip()
                if not title:
                    _bad("title required")
                if len(title) > 120:
                    _bad("title: 120 caractères au plus")
                ptype = str(a.get("type") or "manage")
                if ptype in FLAG_TYPES:
                    a = dict(a, fields=dict(a.get("fields") or {}, **{ptype: "1"}))
                    ptype = "manage"
                if ptype not in PROJECT_TYPES:
                    _bad(f"type: one of {list(PROJECT_TYPES) + list(FLAG_TYPES)}")
                ref = str(a.get("ref") or f"#{n}").strip()
                if ref in refs:
                    _bad(f"ref {ref!r} already used in this proposal")
                raw = dict(a.get("fields") or {})
                attrs = clean_attributes(raw.pop("attributes")) if "attributes" in raw else None
                f = _clean(raw, META_FIELDS)
                if "description" in f:
                    f["description"] = sanitize_rich(f["description"])
                if attrs is not None:
                    f["attributes"] = attrs
                if f.get("start_date") and f.get("due_date") and f["due_date"] < f["start_date"]:
                    _bad("l'échéance précède la date de début")
                if f.get("code"):
                    _code_free(store, f["code"])
                    if f["code"].strip().lower() in new_codes:
                        _bad(f"code « {f['code']} » utilisé deux fois dans la proposition")
                    new_codes.add(f["code"].strip().lower())
                if op == "add_project":
                    parent, pname = None, ""
                else:
                    parent = target(a.get("parent"), "parent")
                    pname = scope(parent)["title"]
                refs[ref] = title
                kind_fr = "projet EtapX Schematic" if ptype == "design" else "projet de gestion"
                kind_en = "EtapX Schematic project" if ptype == "design" else "management project"
                extra = _fmt({k: v for k, v in f.items() if k != "description"})
                out.append({"action": {"op": op, "ref": ref, "title": title, "type": ptype,
                                       "parent": list(parent) if parent else None, "fields": f},
                            "fr": (f"Créer le sous-projet « {title} » sous « {pname} »" if parent else f"Créer le projet « {title} »")
                                  + f" ({kind_fr}" + (f", {extra}" if extra else "") + ")",
                            "en": (f"Create sub-project “{title}” under “{pname}”" if parent else f"Create project “{title}”")
                                  + f" ({kind_en}" + (f", {extra}" if extra else "") + ")"})
            elif op == "set_meta":
                key = target(a.get("project"))
                raw = dict(a.get("fields") or {})
                if "parent_id" in raw or "parent" in raw:  # changing the parent = moving the project
                    newp = raw.pop("parent_id", raw.pop("parent", None))
                    if key[0] != "id":
                        _bad("parent: give the parent in add_sub_project for a project created in this proposal")
                    out.append(_move_action(store, key[1], newp, None, target))
                    if not raw:
                        continue
                attrs = clean_attributes(raw.pop("attributes")) if "attributes" in raw else None
                f = _clean(raw, META_FIELDS)
                if attrs is not None:
                    f["attributes"] = attrs
                if not f:
                    _bad("fields required")
                if key[0] == "id":
                    _lifecycle_guard(store, f"project:{key[1]}", "project", f, False)
                w = where(key)
                out.append({"action": {"op": op, "target": list(key), "fields": f},
                            "fr": f"Fiche{w[0]} : {_fmt(f)}", "en": f"Sheet{w[1]}: {_fmt(f)}"})
            elif op in ("add_task", "add_milestone", "add_deliverable"):
                kind = op[4:]
                key = target(a.pop("project", None))
                sc = scope(key)
                ms = a.pop("milestone", None) if kind == "task" else None
                f = _clean(a, ITEM_FIELDS[kind], kind)
                if not f.get("title"):
                    _bad("title required")
                if ms:
                    mkey = str(ms).strip().lower()
                    if str(ms) in sc["items"] and sc["items"][str(ms)]["kind"] == "milestone":
                        f["milestone_id"] = str(ms)
                    elif mkey in sc["miles"]:
                        f["milestone_id"] = sc["miles"][mkey]
                    elif mkey in sc["new_miles"]:
                        f["_milestone_title"] = str(ms).strip()
                    else:
                        _bad(f"milestone « {ms} » inconnu dans ce projet (ni existant, ni ajouté plus haut dans la proposition)")
                elif f.get("milestone_id"):
                    if key[0] == "ref":
                        _bad("milestone_id: use milestone (the title) for a project created in this proposal")
                    _check_milestone(store, key[1], f)
                if kind == "milestone":
                    sc["new_miles"].add(f["title"].strip().lower())
                lbl = {"task": ("la tâche", "task"), "milestone": ("le jalon", "milestone"),
                       "deliverable": ("le livrable", "deliverable")}[kind]
                extra = _fmt({k: v for k, v in f.items() if k not in ("title", "milestone_id", "_milestone_title")})
                if f.get("_milestone_title") or f.get("milestone_id"):
                    mt = f.get("_milestone_title") or sc["items"][f["milestone_id"]]["title"]
                    extra = (extra + ", " if extra else "") + f"jalon « {mt} »"
                w = where(key)
                out.append({"action": {"op": op, "target": list(key), "fields": f},
                            "fr": f"Ajouter {lbl[0]} « {f['title']} »" + (f" ({extra})" if extra else "") + w[0],
                            "en": f"Add {lbl[1]} “{f['title']}”" + (f" ({extra})" if extra else "") + w[1]})
            elif op in ("update_item", "delete_item"):
                iid = str(a.get("id") or "")
                cur = owner = None
                for pid_ in ([project_id] if project_id else []) + sorted(allowed_ids - {project_id}):
                    its = scope(("id", pid_))["items"]
                    if iid in its:
                        cur, owner = its[iid], pid_
                        break
                if cur is None:
                    _bad(f"unknown item id {iid!r} (use the ids of get_project_management)")
                name = cur.get("title") or cur.get("label") or iid
                if op == "delete_item":
                    out.append({"action": {"op": op, "id": iid}, "fr": f"Supprimer « {name} » ({cur['kind']})",
                                "en": f"Delete “{name}” ({cur['kind']})"})
                else:
                    labels = scope(("id", owner))["labels"]
                    f = _clean(a.get("fields") or {}, ITEM_FIELDS[cur["kind"]], cur["kind"])
                    if not f:
                        _bad("fields required")
                    _lifecycle_guard(store, f"item:{iid}", cur["kind"], f, False)
                    if "title" in f and not f["title"] and cur["kind"] != "version":
                        _bad("title required")
                    if cur["kind"] == "version" and "label" in f:
                        if not f["label"]:
                            _bad("label required")
                        if f["label"].strip().lower() in labels - {(cur.get("label") or "").strip().lower()}:
                            _bad(f"la version « {f['label']} » existe déjà")
                    _check_milestone(store, owner, f)
                    out.append({"action": {"op": op, "id": iid, "fields": f}, "fr": f"Modifier « {name} » : {_fmt(f)}",
                                "en": f"Change “{name}”: {_fmt(f)}"})
            elif op == "create_version":
                if not project_id:
                    _bad("no current project")
                labels = scope(("id", project_id))["labels"]
                f = _clean(a, ITEM_FIELDS["version"], "version")
                if not f.get("label"):
                    _bad("label required")
                if f["label"].strip().lower() in labels:
                    _bad(f"la version « {f['label']} » existe déjà")
                labels.add(f["label"].strip().lower())
                out.append({"action": {"op": op, "fields": f},
                            "fr": f"Créer la version {f['label']} (état actuel du schéma)" + (f" — {f['title']}" if f.get("title") else ""),
                            "en": f"Create version {f['label']} (current schematic state)" + (f" — {f['title']}" if f.get("title") else "")})
        except ApiError as exc:
            raise ApiError(E.VALIDATION_ERROR, f"action {n} ({op}): {exc.message}") from None
    return out


def apply_actions(store, project_id: str, raw_actions: list) -> list:
    """Apply proposed actions in order (a human clicked Apply). They are validated again first:
    the projects may have changed since the proposal. -> one result per action.
    The projects created here go after their existing siblings, in the proposal's order."""
    actions = validate_actions(store, project_id, raw_actions)
    ref_ids, new_ms, results, next_order = {}, {}, [], {}

    def resolve(t):
        if not t:
            return project_id
        return ref_ids[t[1]] if t[0] == "ref" else t[1]

    def order_after(parent):
        if parent not in next_order:
            with store._lock:
                rows = store.conn.execute("SELECT m.data_json FROM project_meta m JOIN projects p ON p.id = m.project_id "
                                          "WHERE p.archived_at IS NULL").fetchall()
            ranks = [d.get("order") for d in (json.loads(r["data_json"]) for r in rows)
                     if (d.get("parent_id") or "") == parent and isinstance(d.get("order"), (int, float))]
            next_order[parent] = int(max(ranks)) if ranks else 0
        next_order[parent] += 10
        return next_order[parent]

    for a in actions:
        act = a["action"]
        op, f = act["op"], dict(act.get("fields") or {})
        if op in ("add_project", "add_sub_project"):
            parent = resolve(act["parent"]) if act.get("parent") else ""
            p = create_project(store, act["title"], act["type"], parent, dict(f, order=order_after(parent)))
            ref_ids[act["ref"]] = p["id"]
            results.append({"op": op, "id": p["id"], "ref": act["ref"]})
        elif op == "set_meta":
            pid_ = resolve(act.get("target"))
            set_meta(store, pid_, f)
            results.append({"op": op, "project_id": pid_})
        elif op in ("add_task", "add_milestone", "add_deliverable", "create_version"):
            kind = "version" if op == "create_version" else op[4:]
            pid_ = resolve(act.get("target"))
            mt = f.pop("_milestone_title", None)
            if mt:
                f["milestone_id"] = new_ms[(pid_, mt.lower())]
            it = add_item(store, pid_, kind, f)
            if kind == "milestone":
                new_ms[(pid_, it["title"].strip().lower())] = it["id"]
            results.append({"op": op, "id": it["id"], "project_id": pid_})
        elif op == "update_item":
            update_item(store, act["id"], f)
            results.append({"op": op, "id": act["id"]})
        elif op == "delete_item":
            delete_item(store, act["id"])
            results.append({"op": op, "id": act["id"]})
        elif op == "move_project":
            set_meta(store, act["project"], {"parent_id": act["parent"]})
            _place(store, act["project"], act["parent"], act.get("position"))
            results.append({"op": op, "id": act["project"], "parent_id": act["parent"]})
        elif op == "rename_project":
            store.rename_project(act["project"], act["title"])
            results.append({"op": op, "id": act["project"]})
        elif op in ("archive_project", "restore_project"):
            for x in act["projects"]:
                (store.archive_project if op == "archive_project" else store.restore_project)(x)
            results.append({"op": op, "id": act["project"], "count": len(act["projects"])})
        elif op == "save_template":
            t = save_template(store, act["project"], act["name"], act["description"], act["include_items"],
                              replace=bool(act.get("replace")))
            results.append({"op": op, "id": t["id"]})
        elif op == "update_template":
            update_template(store, act["template"], act["fields"])
            results.append({"op": op, "id": act["template"]})
        elif op == "delete_template":
            delete_template(store, act["template"])
            results.append({"op": op, "id": act["template"]})
    return results


# ---- project structure templates ------------------------------------------------------------------
# A template = a project tree (the project, its sub-projects at every level, and optionally their
# milestones, tasks and deliverables) saved under a name, to create new projects from. What is
# specific to one project (client, affair, manager, status, versions, documents, done / issued
# states) is not kept; dates are kept as offsets in days from the root project's start date.
TPL_KEEP_META = ("category", "description", "attributes", "twin", "see")
TPL_MAX_NODES, TPL_MAX_ITEMS, TPL_MAX_DEPTH = 300, 3000, 10


def _tpl_table(store):
    with store._lock:
        store.conn.execute("CREATE TABLE IF NOT EXISTS project_templates (id TEXT PRIMARY KEY, name TEXT NOT NULL, "
                           "description TEXT NOT NULL DEFAULT '', data_json TEXT NOT NULL, created_at REAL, updated_at REAL)")
        store.conn.commit()


def _tpl_text(name, description):
    name = str(name or "").strip()
    desc = str(description or "").strip()
    if not name:
        _bad("name required")
    if len(name) > 120:
        _bad("name: 120 caractères au plus")
    if len(desc) > 4000:
        _bad("description: 4000 caractères au plus")
    return name, desc


def _days(a, b):
    try:
        return (_dt.date.fromisoformat(a) - _dt.date.fromisoformat(b)).days
    except (TypeError, ValueError):
        return None


def _children_map(store):
    with store._lock:
        rows = store.conn.execute("SELECT m.project_id, m.data_json, p.title FROM project_meta m JOIN projects p ON p.id = m.project_id "
                                  "WHERE p.archived_at IS NULL").fetchall()
    kids = {}
    for r in rows:
        d = json.loads(r["data_json"])
        if d.get("parent_id"):
            kids.setdefault(d["parent_id"], []).append((d.get("order") if isinstance(d.get("order"), (int, float)) else 1e12,
                                                       r["title"], r["project_id"]))
    for v in kids.values():
        v.sort()
    return {k: [x[2] for x in v] for k, v in kids.items()}


def project_structure(store, project_id: str, include_items: bool = True) -> dict:
    """The tree of a project, in the template form (see above)."""
    store._require_project(project_id)
    kids = _children_map(store)
    root_meta = get_meta(store, project_id)
    dates = [root_meta.get("start_date")]
    seen = set()

    def collect(pid):  # the reference date: the root's start, else the earliest date of the tree
        if pid in seen:
            return
        seen.add(pid)
        m = get_meta(store, pid)
        dates.extend([m.get("start_date"), m.get("due_date")])
        if include_items:
            dates.extend(i.get("due_date") for i in list_items(store, pid))
        for c in kids.get(pid, []):
            collect(c)
    collect(project_id)
    known = sorted(d for d in dates if d)
    ref = root_meta.get("start_date") or (known[0] if known else "")
    seen = set()

    def node(pid, depth):
        seen.add(pid)
        m = get_meta(store, pid)
        n = {"title": store.project_title(pid), "type": m.get("type") or "design",
             "fields": {k: m[k] for k in TPL_KEEP_META if m.get(k)}, "items": [], "children": []}
        for k in ("start_date", "due_date"):
            off = _days(m.get(k), ref) if ref else None
            if off is not None:
                n[k.replace("_date", "_offset")] = off
        if include_items:
            its = list_items(store, pid)
            miles = {i["id"]: i["title"] for i in its if i["kind"] == "milestone"}
            for i in its:
                if i["kind"] == "version":
                    continue
                it = {"kind": i["kind"], "title": i["title"]}
                for k in ("note", "assignee", "type"):
                    if i.get(k) and k in ITEM_FIELDS[i["kind"]]:
                        it[k] = i[k]
                if i["kind"] == "task" and i.get("milestone_id") in miles:
                    it["milestone"] = miles[i["milestone_id"]]
                off = _days(i.get("due_date"), ref) if ref else None
                if off is not None:
                    it["due_offset"] = off
                n["items"].append(it)
        if depth < TPL_MAX_DEPTH:
            n["children"] = [node(c, depth + 1) for c in kids.get(pid, []) if c not in seen]
        return n
    return node(project_id, 1)


def clean_structure(tree) -> dict:
    """Check a template tree given by the editor or the assistant -> the normalized tree."""
    count = {"nodes": 0, "items": 0}

    def node(n, depth):
        if not isinstance(n, dict):
            _bad("structure: object expected")
        if depth > TPL_MAX_DEPTH:
            _bad(f"structure: {TPL_MAX_DEPTH} niveaux au plus")
        count["nodes"] += 1
        if count["nodes"] > TPL_MAX_NODES:
            _bad(f"structure: {TPL_MAX_NODES} projets au plus")
        title = str(n.get("title") or "").strip()
        if not title or len(title) > 120:
            _bad("structure: every project needs a title (120 characters at most)")
        ptype = str(n.get("type") or "manage")
        if ptype in FLAG_TYPES:
            n = dict(n, fields=dict(n.get("fields") or {}, **{ptype: "1"}))
            ptype = "manage"
        if ptype not in PROJECT_TYPES:
            _bad(f"structure « {title} »: type one of {list(PROJECT_TYPES) + list(FLAG_TYPES)}")
        raw = {k: v for k, v in dict(n.get("fields") or {}).items() if k in TPL_KEEP_META}
        attrs = clean_attributes(raw.pop("attributes")) if "attributes" in raw else None
        f = _clean(raw, META_FIELDS)
        if "description" in f:
            f["description"] = sanitize_rich(f["description"])
        if attrs:
            f["attributes"] = attrs
        out = {"title": title, "type": ptype, "fields": {k: v for k, v in f.items() if v}, "items": [], "children": []}
        for k in ("start_offset", "due_offset"):
            if n.get(k) not in (None, ""):
                try:
                    out[k] = int(n[k])
                except (TypeError, ValueError):
                    _bad(f"structure « {title} »: {k} must be a number of days")
        miles = set()
        for it in n.get("items") or []:
            if not isinstance(it, dict) or it.get("kind") not in ("milestone", "task", "deliverable"):
                _bad(f"structure « {title} »: item kind one of milestone, task, deliverable")
            count["items"] += 1
            if count["items"] > TPL_MAX_ITEMS:
                _bad(f"structure: {TPL_MAX_ITEMS} jalons / tâches / livrables au plus")
            kind = it["kind"]
            keep = {k: it[k] for k in ("title", "note", "assignee", "type") if k in ITEM_FIELDS[kind] and it.get(k) not in (None, "")}
            f = _clean(keep, ITEM_FIELDS[kind], kind)
            if not f.get("title"):
                _bad(f"structure « {title} »: every {kind} needs a title")
            o = {"kind": kind, **f}
            if kind == "milestone":
                miles.add(f["title"].strip().lower())
            if kind == "task" and it.get("milestone"):
                o["milestone"] = str(it["milestone"]).strip()
            if it.get("due_offset") not in (None, ""):
                try:
                    o["due_offset"] = int(it["due_offset"])
                except (TypeError, ValueError):
                    _bad(f"structure « {title} »: due_offset must be a number of days")
            out["items"].append(o)
        for o in out["items"]:  # a task's milestone must be one of the same project
            if o.get("milestone") and o["milestone"].lower() not in miles:
                o.pop("milestone")
        out["children"] = [node(c, depth + 1) for c in n.get("children") or []]
        return out
    return node(tree, 1)


def _tpl_counts(tree) -> dict:
    c = {"projects": 0, "milestones": 0, "tasks": 0, "deliverables": 0, "depth": 0}

    def walk(n, d):
        c["projects"] += 1
        c["depth"] = max(c["depth"], d)
        for it in n.get("items") or []:
            c[it["kind"] + "s"] += 1
        for ch in n.get("children") or []:
            walk(ch, d + 1)
    walk(tree, 1)
    return c


def _tpl_row(r, with_structure=False) -> dict:
    tree = json.loads(r["data_json"])
    out = {"id": r["id"], "name": r["name"], "description": r["description"], "root_title": tree.get("title", ""),
           "counts": _tpl_counts(tree), "created_at": r["created_at"], "updated_at": r["updated_at"]}
    if with_structure:
        out["structure"] = tree
    return out


def list_templates(store) -> list:
    _tpl_table(store)
    with store._lock:
        rows = store.conn.execute("SELECT * FROM project_templates ORDER BY name COLLATE NOCASE").fetchall()
    return [_tpl_row(r) for r in rows]


def get_template(store, ref) -> dict:
    """A template by id, or by name (case-insensitive), with its structure."""
    _tpl_table(store)
    ref = str(ref or "").strip()
    if not ref:
        _bad("template required (id or name)")
    with store._lock:
        r = store.conn.execute("SELECT * FROM project_templates WHERE id=?", (ref,)).fetchone() or \
            store.conn.execute("SELECT * FROM project_templates WHERE lower(name)=lower(?)", (ref,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"no such project template: {ref}")
    return _tpl_row(r, with_structure=True)


def _tpl_name_free(store, name, except_id=""):
    with store._lock:
        r = store.conn.execute("SELECT id FROM project_templates WHERE lower(name)=lower(?) AND id<>?", (name, except_id)).fetchone()
    if r:
        _bad(f"le modèle « {name} » existe déjà")


def _tpl_by_name(store, name):
    with store._lock:
        return store.conn.execute("SELECT id, description FROM project_templates WHERE lower(name)=lower(?)", (name,)).fetchone()


def save_template(store, project_id: str, name: str, description: str = "", include_items: bool = True,
                  structure: dict = None, replace: bool = False) -> dict:
    """Save a project's structure (or a given tree) as a new template. A template of the same name is
    refused (STRUCTURAL_CONFLICT), or replaced when replace: same id, new structure, the new
    description (or the old one when none is given)."""
    import uuid

    _tpl_table(store)
    name, description = _tpl_text(name, description)
    tree = clean_structure(structure) if structure is not None else clean_structure(project_structure(store, project_id, include_items))
    old = _tpl_by_name(store, name)
    if old and not replace:
        raise ApiError(E.STRUCTURAL_CONFLICT, f"le modèle « {name} » existe déjà (replace pour le remplacer)")
    if old:
        with store._lock:
            store.conn.execute("UPDATE project_templates SET name=?, description=?, data_json=?, updated_at=? WHERE id=?",
                               (name, description or old["description"], json.dumps(tree), time.time(), old["id"]))
            store.conn.commit()
        return get_template(store, old["id"])
    tid, now = f"tpl_{uuid.uuid4().hex[:12]}", time.time()
    with store._lock:
        store.conn.execute("INSERT INTO project_templates(id, name, description, data_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                           (tid, name, description, json.dumps(tree), now, now))
        store.conn.commit()
    return get_template(store, tid)


def update_template(store, template_id: str, data: dict) -> dict:
    """Rename / describe a template, or replace its structure (the template editor)."""
    tpl = get_template(store, template_id)
    if not isinstance(data, dict):
        _bad("object expected")
    unknown = [k for k in data if k not in ("name", "description", "structure")]
    if unknown:
        _bad(f"unknown field(s): {unknown}")
    name, desc = _tpl_text(data.get("name", tpl["name"]), data.get("description", tpl["description"]))
    _tpl_name_free(store, name, tpl["id"])
    tree = clean_structure(data["structure"]) if "structure" in data else tpl["structure"]
    with store._lock:
        store.conn.execute("UPDATE project_templates SET name=?, description=?, data_json=?, updated_at=? WHERE id=?",
                           (name, desc, json.dumps(tree), time.time(), tpl["id"]))
        store.conn.commit()
    return get_template(store, tpl["id"])


def delete_template(store, template_id: str) -> None:
    tpl = get_template(store, template_id)
    with store._lock:
        store.conn.execute("DELETE FROM project_templates WHERE id=?", (tpl["id"],))
        store.conn.commit()


def template_actions(tpl: dict, title=None, parent=None, start_date=None, prefix="t.", root_ref=None, code=None) -> list:
    """The management actions (validate_actions / apply_actions) that create a project from a template:
    the root as a top-level project (parent None) or as a sub-project of `parent`, then its tree."""
    base = _date(start_date, "start_date") or _today()
    b = _dt.date.fromisoformat(base)
    when = lambda off: (b + _dt.timedelta(days=int(off))).isoformat()  # noqa: E731
    acts, n = [], [0]

    def node(t, parent_ref, root):
        ref = (str(root_ref).strip() if root and root_ref else f"{prefix}{n[0]}")
        n[0] += 1
        f = dict(t.get("fields") or {})
        if root:
            f["start_date"] = when(t.get("start_offset", 0))
            if code and str(code).strip():
                f["code"] = str(code).strip()
        elif t.get("start_offset") is not None:
            f["start_date"] = when(t["start_offset"])
        if t.get("due_offset") is not None:
            f["due_date"] = when(t["due_offset"])
        if f.get("start_date") and f.get("due_date") and f["due_date"] < f["start_date"]:
            f.pop("due_date")
        a = {"op": "add_sub_project" if (parent_ref or not root) else "add_project", "ref": ref,
             "title": (str(title).strip() if root and title and str(title).strip() else t["title"]),
             "type": t.get("type") or "manage", "fields": f}
        if a["op"] == "add_sub_project":
            a["parent"] = parent_ref
        acts.append(a)
        for it in sorted(t.get("items") or [], key=lambda i: i["kind"] != "milestone"):  # milestones before tasks
            x = {"op": "add_" + it["kind"], "project": ref,
                 **{k: it[k] for k in ("title", "note", "assignee", "type", "milestone") if it.get(k)}}
            if it.get("due_offset") is not None:
                x["due_date"] = when(it["due_offset"])
            acts.append(x)
        for c in t.get("children") or []:
            node(c, ref, False)
    node(tpl["structure"], parent, True)
    return acts


def instantiate_template(store, template_id: str, title: str = None, parent_id: str = "", start_date: str = None,
                         code: str = None) -> dict:
    """Create a project (and its whole tree) from a template -> {project_id, created}."""
    tpl = get_template(store, template_id)
    parent_id = str(parent_id or "")
    acts = template_actions(tpl, title, parent_id or None, start_date, code=code)
    res = apply_actions(store, parent_id, acts)
    return {"project_id": res[0]["id"], "created": sum(1 for r in res if r["op"] in ("add_project", "add_sub_project")),
            "results": res}
