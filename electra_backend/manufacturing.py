"""EtapX Manufacturing: what the workshop needs to build the cabinets of a project.

Everything here is READ from the electrical model (the head revision of the project,
or a given revision): nothing in this module changes the schematic. Four views, each
grouped by location "+" (IEC 81346: where a device is mounted, usually a cabinet):

- bill of materials for manufacturing (``bom``): one line per part and per location,
  quantities summed, auxiliary parts 1-4 counted, devices without a manufacturer
  reference flagged (they cannot be ordered as is);
- wiring list (``wiring``): wire by wire, from -> to (device:terminal), wire number,
  section, colour, cable, the ferrule each end needs (single, or twin when two wires
  share a terminal) and, when a default length is set for the location, the cut
  length. A wire whose ends sit in two locations is flagged (it leaves the cabinet:
  through a terminal strip or a cable);
- labels (``labels``): wire markers (one per wire end), terminal markers and device
  markers, ready for a label printer (CSV, one row per label);
- manufacturing orders (``orders``): one order per cabinet / location, with steps
  (assembly, wiring, marking, test), a status (todo, in_progress, checked), an
  assignee, a due date and a comment. An order records the revision of the schematic
  it was made from: when the project changes after that, the order says so
  (``stale``) until someone takes the new revision into account (``resync``).

The location of a device is its effective one, as in the functional tree: its own
"location" information, else its folio's "locmach" title block field.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import Optional

from qet_parser import tables
from qet_parser.folio import folio_label
from qet_parser.infos import NON_BOM_LINK_TYPES, is_true
from qet_parser.links import effective_label

from . import errors as E
from .errors import ApiError

NO_LOCATION = ""  # devices with no location (shown as "(sans localisation)" by the UI)
STATUSES = ("todo", "in_progress", "checked")
DEFAULT_STEPS = ("assembly", "wiring", "marking", "test")
SKIP_LINK_TYPES = ("thumbnail", "next_report", "previous_report")
MAX_TEXT = 2000

SCHEMA = """
CREATE TABLE IF NOT EXISTS mfg_orders (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    number TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL,
    revision_id TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS mfg_orders_project ON mfg_orders(project_id);
CREATE TABLE IF NOT EXISTS mfg_settings (
    project_id TEXT PRIMARY KEY,
    data_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""


def _ensure_schema(store) -> None:
    """The two tables of this module, created on first use (no change to store.py)."""
    if getattr(store, "_mfg_schema", False):
        return
    with store._lock:
        store.conn.executescript(SCHEMA)
        store.conn.commit()
    store._mfg_schema = True


def _locked(fn):
    """Runs fn(store, ...) under the store's lock: api.py serves each request on its own thread and
    they all share one sqlite3 connection (see store._locked)."""
    import functools

    @functools.wraps(fn)
    def wrapper(store, *args, **kwargs):
        with store._lock:
            return fn(store, *args, **kwargs)

    return wrapper


def _text(v, n=MAX_TEXT) -> str:
    return str(v if v is not None else "").strip()[:n]


def _natural(s: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", s or "")]


def _load(store, project_id: str, revision_id: Optional[str] = None):
    with store._lock:
        store._require_project(project_id)
    return store.load_project(project_id, revision_id)


def _loc_of(dev, d) -> str:
    return dev.informations.get("location", "") or d.attrs.get("locmach", "") or NO_LOCATION


def _plant_of(dev, d) -> str:
    return dev.informations.get("plant", "") or d.attrs.get("plant", "")


def _labels(store, project_id: str) -> dict:
    """{location code: label} from EtapX Model records."""
    try:
        return {n["code"]: n.get("label", "") for n in store.list_fl_nodes(project_id) if n["kind"] == "location"}
    except Exception:  # an older database without fl_nodes
        return {}


def _match(loc: str, wanted: Optional[str]) -> bool:
    return wanted is None or loc == wanted


# ---- settings (default wire length per location) -----------------------------------------------
@_locked
def get_settings(store, project_id: str) -> dict:
    _ensure_schema(store)
    store._require_project(project_id)
    row = store.conn.execute("SELECT data_json FROM mfg_settings WHERE project_id=?", (project_id,)).fetchone()
    data = json.loads(row["data_json"]) if row else {}
    return {"lengths": data.get("lengths") or {}, "location_prefix": bool(data.get("location_prefix", False))}


def set_settings(store, project_id: str, body: dict) -> dict:
    cur = get_settings(store, project_id)
    if "lengths" in body:
        lengths = {}
        for k, v in (body.get("lengths") or {}).items():
            if v in (None, ""):
                continue
            try:
                f = float(str(v).replace(",", "."))
            except ValueError:
                raise ApiError(E.VALIDATION_ERROR, f"length of {k or '(no location)'} must be a number (m)")
            if f < 0 or f > 1000:
                raise ApiError(E.VALIDATION_ERROR, "length must be between 0 and 1000 m")
            lengths[_text(k, 100)] = f
        cur["lengths"] = lengths
    if "location_prefix" in body:
        cur["location_prefix"] = bool(body["location_prefix"])
    with store._lock:
        store.conn.execute("INSERT INTO mfg_settings(project_id, data_json, updated_at) VALUES (?,?,?) "
                           "ON CONFLICT(project_id) DO UPDATE SET data_json=excluded.data_json, updated_at=excluded.updated_at",
                           (project_id, json.dumps(cur), time.time()))
        store.conn.commit()
    return cur


# ---- locations ----------------------------------------------------------------------------------
def locations(store, project_id: str, project=None) -> list:
    """[{code, label, devices, wires}] of the locations in use, natural order, "" (none) last."""
    p = project or _load(store, project_id)
    labels = _labels(store, project_id)
    devs, wires = {}, {}
    by_id = {}
    for d in p.diagrams:
        for dev in d.devices:
            by_id[dev.id] = (dev, d)
            if dev.link_type in SKIP_LINK_TYPES:
                continue
            loc = _loc_of(dev, d)
            devs[loc] = devs.get(loc, 0) + 1
    for d in p.diagrams:
        for c in d.conductors:
            for did in {c.device1_id, c.device2_id}:
                if did in by_id:
                    loc = _loc_of(*by_id[did])
                    wires[loc] = wires.get(loc, 0) + 1
    codes = sorted(set(devs) | set(wires), key=lambda c: (c == NO_LOCATION, _natural(c)))
    return [{"code": c, "label": labels.get(c, ""), "devices": devs.get(c, 0), "wires": wires.get(c, 0)} for c in codes]


# ---- bill of materials for manufacturing ---------------------------------------------------------
def _qty(v) -> float:
    try:
        return float(str(v).replace(",", ".")) if str(v).strip() else 1.0
    except ValueError:
        return 1.0


def bom(store, project_id: str, location: Optional[str] = None, revision_id: Optional[str] = None, project=None) -> dict:
    """{locations: [{code, label, lines: [line], quantity, missing}], totals}.
    line = {manufacturer, manufacturer_reference, designation, description, supplier, unity,
    symbol, quantity, labels, device_ids, has_part_reference}."""
    p = project or _load(store, project_id, revision_id)
    labels = _labels(store, project_id)
    groups: dict = {}
    for d in p.diagrams:
        for dev in d.devices:
            info = dev.informations
            if dev.link_type in NON_BOM_LINK_TYPES or is_true(info.get("exclude_from_bom")):
                continue
            loc = _loc_of(dev, d)
            if not _match(loc, location):
                continue
            label = effective_label(p, dev)
            definition = p.definition_of(dev)
            symbol = definition.display_name() if definition else dev.qet_type.rsplit("/", 1)[-1]
            entries = [""] + [f"_auxiliary{n}" for n in range(1, 5)
                              if info.get(f"manufacturer_reference_auxiliary{n}") or info.get(f"designation_auxiliary{n}")]
            for sfx in entries:
                part = {k: info.get(k + sfx, "") for k in ("manufacturer", "manufacturer_reference", "designation",
                                                           "description", "supplier", "unity")}
                part["symbol"] = symbol if not sfx else ""
                key = (part["manufacturer"], part["manufacturer_reference"])
                if not any(key):
                    key = ("", "", part["designation"] or symbol)
                g = groups.setdefault(loc, {}).setdefault(key, {**part, "quantity": 0.0, "labels": [], "device_ids": []})
                g["quantity"] += _qty(info.get("quantity" + sfx, ""))
                if label and label not in g["labels"]:
                    g["labels"].append(label)
                if dev.id not in g["device_ids"]:
                    g["device_ids"].append(dev.id)
    out, tot_q, tot_l, tot_m = [], 0.0, 0, 0
    for loc in sorted(groups, key=lambda c: (c == NO_LOCATION, _natural(c))):
        lines = []
        for key, g in sorted(groups[loc].items(), key=lambda kv: [str(x).lower() for x in kv[0]]):
            q = g["quantity"]
            g["quantity"] = int(q) if float(q).is_integer() else round(q, 3)
            g["has_part_reference"] = bool(g["manufacturer_reference"])
            g["labels"].sort(key=_natural)
            lines.append(g)
        q = sum(float(l["quantity"]) for l in lines)
        missing = sum(1 for l in lines if not l["has_part_reference"])
        out.append({"code": loc, "label": labels.get(loc, ""), "lines": lines,
                    "quantity": int(q) if q.is_integer() else round(q, 3), "missing": missing})
        tot_q, tot_l, tot_m = tot_q + q, tot_l + len(lines), tot_m + missing
    return {"locations": out, "totals": {"lines": tot_l, "quantity": int(tot_q) if float(tot_q).is_integer() else round(tot_q, 3),
                                         "missing": tot_m, "locations": len(out)}}


# ---- wiring list ---------------------------------------------------------------------------------
def _term_name(dev, tid) -> str:
    for t in dev.terminals:
        if t.id == tid:
            for v in (t.name, t.number):
                if v not in ("", "_", None):
                    return v
            return tid
    return tid


def _section(v) -> str:
    s = _text(v, 40).replace(",", ".").lower().replace("mm²", "").replace("mm2", "").strip()
    return s


def ferrule(section: str, twin: bool) -> str:
    """'1.5 mm²' / '2 x 1.5 mm²' (twin ferrule), '' when the section is unknown."""
    s = _section(section)
    if not s:
        return ""
    try:
        f = float(s)
        s = f"{f:g}"
    except ValueError:
        pass
    return f"2 x {s} mm²" if twin else f"{s} mm²"


def wiring(store, project_id: str, location: Optional[str] = None, revision_id: Optional[str] = None, project=None) -> dict:
    """{wires: [wire], totals}. wire = {conductor_id, wire_number, folio, from_label, from_terminal,
    from_location, to_label, to_terminal, to_location, section, color, cable, function,
    ferrule_from, ferrule_to, length_m, leaves_location, numbered}. A wire is listed for
    `location` when one of its ends is there."""
    p = project or _load(store, project_id, revision_id)
    lengths = get_settings(store, project_id)["lengths"]
    by_id = {}
    for d in p.diagrams:
        for dev in d.devices:
            by_id[dev.id] = (dev, d)
    ends: dict = {}  # (device_id, terminal_id) -> number of wires on it (twin ferrule at 2)
    for d in p.diagrams:
        for c in d.conductors:
            for k in ((c.device1_id, c.terminal1_id), (c.device2_id, c.terminal2_id)):
                ends[k] = ends.get(k, 0) + 1
    wires = []
    for d in p.diagrams:
        for c in d.conductors:
            a, b = by_id.get(c.device1_id), by_id.get(c.device2_id)
            la, lb = (_loc_of(*a) if a else NO_LOCATION), (_loc_of(*b) if b else NO_LOCATION)
            if location is not None and location not in (la, lb):
                continue
            section = c.attrs.get("conductor_section", "")
            ln = lengths.get(la) if la == lb else None
            wires.append({
                "conductor_id": c.id,
                "wire_number": c.num,
                "numbered": bool(_text(c.num)),
                "folio": folio_label(p, d),
                "diagram_id": d.id,
                "from_label": effective_label(p, a[0]) if a else "?",
                "from_terminal": _term_name(a[0], c.terminal1_id) if a else c.terminal1_id,
                "from_location": la,
                "to_label": effective_label(p, b[0]) if b else "?",
                "to_terminal": _term_name(b[0], c.terminal2_id) if b else c.terminal2_id,
                "to_location": lb,
                "section": section,
                "color": c.attrs.get("conductor_color", ""),
                "cable": c.cable,
                "function": c.attrs.get("function", ""),
                "ferrule_from": ferrule(section, ends.get((c.device1_id, c.terminal1_id), 0) >= 2),
                "ferrule_to": ferrule(section, ends.get((c.device2_id, c.terminal2_id), 0) >= 2),
                "length_m": ln,
                "leaves_location": la != lb,
            })
    wires.sort(key=lambda w: (not w["numbered"], _natural(w["wire_number"]), _natural(w["from_label"]),
                              _natural(w["from_terminal"])))
    ferrules: dict = {}
    for w in wires:
        for f in (w["ferrule_from"], w["ferrule_to"]):
            if f:
                ferrules[f] = ferrules.get(f, 0) + 1
    total_len = sum(w["length_m"] or 0 for w in wires)
    return {"wires": wires, "totals": {
        "wires": len(wires), "unnumbered": sum(1 for w in wires if not w["numbered"]),
        "no_section": sum(1 for w in wires if not _section(w["section"])),
        "leaving": sum(1 for w in wires if w["leaves_location"]),
        "length_m": round(total_len, 2),
        "ferrules": [{"ferrule": k, "count": v} for k, v in sorted(ferrules.items(), key=lambda kv: _natural(kv[0]))]}}


# ---- labels ----------------------------------------------------------------------------------------
LABEL_KINDS = ("wire", "terminal", "device")


def labels(store, project_id: str, location: Optional[str] = None, kinds=None, revision_id: Optional[str] = None,
           project=None) -> dict:
    """{labels: [{kind, text, location, count}], totals: {wire, terminal, device, total}}.
    wire: one marker per wire end (2 per numbered wire), grouped by number;
    terminal: one per terminal of a strip ("XE:2"); device: one per device (not terminals,
    reports, slaves), prefixed by its location ("+CAB1-K1") when the setting is on."""
    p = project or _load(store, project_id, revision_id)
    kinds = [k for k in (kinds or LABEL_KINDS) if k in LABEL_KINDS]
    prefix = get_settings(store, project_id)["location_prefix"]
    by_id = {dev.id: (dev, d) for d in p.diagrams for dev in d.devices}
    acc: dict = {}

    def add(kind, text, loc, n=1):
        if not text:
            return
        k = (kind, loc, text)
        acc[k] = acc.get(k, 0) + n

    if "wire" in kinds:
        for d in p.diagrams:
            for c in d.conductors:
                num = _text(c.num, 100)
                if not num:
                    continue
                for did in (c.device1_id, c.device2_id):
                    loc = _loc_of(*by_id[did]) if did in by_id else NO_LOCATION
                    if _match(loc, location):
                        add("wire", num, loc)
    for d in p.diagrams:
        for dev in d.devices:
            if dev.link_type in NON_BOM_LINK_TYPES:
                continue
            loc = _loc_of(dev, d)
            if not _match(loc, location):
                continue
            if dev.link_type == "terminal":
                if "terminal" in kinds:
                    add("terminal", dev.reference, loc)
            elif "device" in kinds and not is_true(dev.informations.get("exclude_from_bom")):
                lbl = effective_label(p, dev)
                if lbl and prefix and loc and not lbl.startswith("+"):
                    lbl = f"{loc}{lbl}" if lbl.startswith("-") else f"{loc}-{lbl}"
                add("device", lbl, loc)
    order = {k: i for i, k in enumerate(LABEL_KINDS)}
    rows = [{"kind": k, "location": loc, "text": t, "count": n}
            for (k, loc, t), n in sorted(acc.items(), key=lambda kv: (order[kv[0][0]], kv[0][1] == NO_LOCATION,
                                                                      _natural(kv[0][1]), _natural(kv[0][2])))]
    totals = {k: sum(r["count"] for r in rows if r["kind"] == k) for k in LABEL_KINDS}
    totals["total"] = sum(totals.values())
    return {"labels": rows, "totals": totals}


# ---- manufacturing orders ------------------------------------------------------------------------
def _new_id() -> str:
    return f"mo_{uuid.uuid4().hex[:12]}"


def _order_out(store, row, head: Optional[str] = None) -> dict:
    data = json.loads(row["data_json"])
    steps = data.get("steps") or []
    done = sum(1 for s in steps if s.get("done"))
    head = head if head is not None else store.get_head_revision_id(row["project_id"])
    return {"id": row["id"], "project_id": row["project_id"], "number": row["number"], "location": row["location"],
            "title": data.get("title", ""), "status": data.get("status", "todo"), "assignee": data.get("assignee", ""),
            "due": data.get("due", ""), "comment": data.get("comment", ""), "steps": steps,
            "progress": round(100 * done / len(steps)) if steps else 0,
            "revision_id": row["revision_id"], "stale": bool(row["revision_id"]) and row["revision_id"] != head,
            "history": data.get("history") or [], "created_at": row["created_at"], "updated_at": row["updated_at"]}


@_locked
def list_orders(store, project_id: str, location: Optional[str] = None) -> dict:
    _ensure_schema(store)
    store._require_project(project_id)
    head = store.get_head_revision_id(project_id)
    rows = store.conn.execute("SELECT * FROM mfg_orders WHERE project_id=? ORDER BY created_at", (project_id,)).fetchall()
    orders = [_order_out(store, r, head) for r in rows if _match(r["location"], location)]
    by = {s: sum(1 for o in orders if o["status"] == s) for s in STATUSES}
    return {"orders": orders, "totals": {"orders": len(orders), **by, "stale": sum(1 for o in orders if o["stale"])}}


@_locked
def get_order(store, order_id: str) -> dict:
    _ensure_schema(store)
    row = store.conn.execute("SELECT * FROM mfg_orders WHERE id=?", (order_id,)).fetchone()
    if row is None:
        raise ApiError(E.NOT_FOUND, f"no such manufacturing order: {order_id}")
    return _order_out(store, row)


def _status(v) -> str:
    if v not in STATUSES:
        raise ApiError(E.VALIDATION_ERROR, f"status must be one of {', '.join(STATUSES)}")
    return v


def _steps(v) -> list:
    if not isinstance(v, list):
        raise ApiError(E.VALIDATION_ERROR, "steps must be a list")
    out = []
    for s in v[:50]:
        s = s if isinstance(s, dict) else {"key": "", "label": str(s)}
        key, label = _text(s.get("key"), 40), _text(s.get("label"), 200)
        if not key and not label:
            continue
        out.append({"key": key, "label": label, "done": bool(s.get("done"))})
    return out


def _due(v) -> str:
    v = _text(v, 10)
    if v and not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
        raise ApiError(E.VALIDATION_ERROR, "due must be a date YYYY-MM-DD")
    return v


def create_order(store, project_id: str, body: dict, user: str = "") -> dict:
    """{location, title?, assignee?, due?, comment?, steps?} -> the order (number OF-0001...,
    status todo, default steps, the current head revision)."""
    _ensure_schema(store)
    loc = _text(body.get("location"), 100)
    with store._lock:
        store._require_project(project_id)
        n = 1 + max([int(m.group(1)) for (num,) in store.conn.execute(
            "SELECT number FROM mfg_orders WHERE project_id=?", (project_id,)).fetchall()
            for m in [re.match(r"^OF-(\d+)$", num)] if m] or [0])
        data = {"title": _text(body.get("title"), 200), "status": _status(body.get("status") or "todo"),
                "assignee": _text(body.get("assignee"), 200), "due": _due(body.get("due")),
                "comment": _text(body.get("comment")),
                "steps": _steps(body["steps"]) if "steps" in body else [{"key": k, "label": "", "done": False} for k in DEFAULT_STEPS],
                "history": [{"at": time.time(), "by": _text(user, 200), "event": "created"}]}
        oid, now = _new_id(), time.time()
        store.conn.execute("INSERT INTO mfg_orders(id, project_id, number, location, data_json, revision_id, created_at, updated_at) "
                           "VALUES (?,?,?,?,?,?,?,?)", (oid, project_id, f"OF-{n:04d}", loc, json.dumps(data),
                                                        store.get_head_revision_id(project_id), now, now))
        store.conn.commit()
    return get_order(store, oid)


def update_order(store, order_id: str, body: dict, user: str = "") -> dict:
    """{title?, status?, assignee?, due?, comment?, steps?, location?, resync?}. resync takes the
    current head revision of the project as the order's reference (clears `stale`)."""
    _ensure_schema(store)
    with store._lock:
        row = store.conn.execute("SELECT * FROM mfg_orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise ApiError(E.NOT_FOUND, f"no such manufacturing order: {order_id}")
        data = json.loads(row["data_json"])
        events = []
        for k in ("title", "assignee", "comment"):
            if k in body:
                data[k] = _text(body[k], 200 if k != "comment" else MAX_TEXT)
        if "due" in body:
            data["due"] = _due(body["due"])
        if "steps" in body:
            data["steps"] = _steps(body["steps"])
        if "status" in body and body["status"] != data.get("status"):
            data["status"] = _status(body["status"])
            events.append({"event": "status", "value": data["status"]})
        loc, rev = row["location"], row["revision_id"]
        if "location" in body:
            loc = _text(body["location"], 100)
        if body.get("resync"):
            rev = store.get_head_revision_id(row["project_id"])
            events.append({"event": "resync", "value": rev})
        hist = data.setdefault("history", [])
        for e in events:
            hist.append({"at": time.time(), "by": _text(user, 200), **e})
        del hist[:-100]
        store.conn.execute("UPDATE mfg_orders SET data_json=?, location=?, revision_id=?, updated_at=? WHERE id=?",
                           (json.dumps(data), loc, rev, time.time(), order_id))
        store.conn.commit()
    return get_order(store, order_id)


@_locked
def delete_order(store, order_id: str) -> None:
    get_order(store, order_id)
    with store._lock:
        store.conn.execute("DELETE FROM mfg_orders WHERE id=?", (order_id,))
        store.conn.commit()


def order_scope(store, order_id: str) -> dict:
    """What the order covers, at the project's head: counts of its location's BOM, wires, labels."""
    o = get_order(store, order_id)
    p = _load(store, o["project_id"])
    b = bom(store, o["project_id"], o["location"], project=p)["totals"]
    w = wiring(store, o["project_id"], o["location"], project=p)["totals"]
    lb = labels(store, o["project_id"], o["location"], project=p)["totals"]
    return {"order": o, "bom": b, "wiring": {k: w[k] for k in ("wires", "unnumbered", "no_section", "leaving", "length_m")},
            "labels": lb}


# ---- overview and CSV exports ----------------------------------------------------------------------
def overview(store, project_id: str) -> dict:
    """{locations, bom totals, wiring totals, label totals, orders totals} for the module's header."""
    p = _load(store, project_id)
    w = wiring(store, project_id, project=p)["totals"]
    return {"locations": locations(store, project_id, p), "bom": bom(store, project_id, project=p)["totals"],
            "wiring": {k: w[k] for k in ("wires", "unnumbered", "no_section", "leaving", "length_m")},
            "labels": labels(store, project_id, project=p)["totals"], "orders": list_orders(store, project_id)["totals"],
            "head_revision_id": store.get_head_revision_id(project_id)}


EXPORT_VIEWS = ("bom", "wiring", "labels", "orders")


def export_csv(store, project_id: str, view: str, location: Optional[str] = None) -> tuple:
    """(csv text, file name). labels: one row per label to print (count expanded)."""
    if view not in EXPORT_VIEWS:
        raise ApiError(E.VALIDATION_ERROR, f"view must be one of {', '.join(EXPORT_VIEWS)}")
    title = store.project_title(project_id) or "project"
    rows = []
    if view == "bom":
        for loc in bom(store, project_id, location)["locations"]:
            for l in loc["lines"]:
                rows.append({"location": loc["code"], "quantity": l["quantity"], "unity": l["unity"],
                             "manufacturer": l["manufacturer"], "manufacturer_reference": l["manufacturer_reference"],
                             "designation": l["designation"] or l["symbol"], "description": l["description"],
                             "supplier": l["supplier"], "labels": ", ".join(l["labels"]),
                             "missing_reference": "" if l["has_part_reference"] else "x"})
    elif view == "wiring":
        for w in wiring(store, project_id, location)["wires"]:
            rows.append({k: w[k] for k in ("wire_number", "from_location", "from_label", "from_terminal", "ferrule_from",
                                           "to_location", "to_label", "to_terminal", "ferrule_to", "section", "color",
                                           "cable", "function", "folio")}
                        | {"length_m": "" if w["length_m"] is None else w["length_m"],
                           "leaves_location": "x" if w["leaves_location"] else ""})
    elif view == "labels":
        for l in labels(store, project_id, location)["labels"]:
            rows.extend({"kind": l["kind"], "location": l["location"], "text": l["text"]} for _ in range(l["count"]))
    else:
        for o in list_orders(store, project_id, location)["orders"]:
            rows.append({"number": o["number"], "location": o["location"], "title": o["title"], "status": o["status"],
                         "progress": o["progress"], "assignee": o["assignee"], "due": o["due"],
                         "stale": "x" if o["stale"] else "", "comment": o["comment"]})
    safe = re.sub(r"[^A-Za-z0-9.-]+", "_", title).strip("_") or "project"
    loc = re.sub(r"[^A-Za-z0-9.-]+", "_", location or "").strip("_")
    return tables.to_csv(rows) if rows else "", f"{safe}-fab-{view}{'-' + loc if loc else ''}.csv"


# ---- the AI assistant (get_manufacturing): a compact, read-only view --------------------------------
ASSISTANT_VIEWS = ("overview", "bom", "wiring", "labels", "orders")
MAX_ROWS = 200


def compact(store, project_id: str, view: str = "overview", location: Optional[str] = None) -> dict:
    """What the assistant reads: the overview (per-location counts and totals), or one view filtered
    by location, rows cut at MAX_ROWS (``truncated`` says how many were left out)."""
    view = view or "overview"
    if view not in ASSISTANT_VIEWS:
        raise ApiError(E.VALIDATION_ERROR, f"view must be one of {', '.join(ASSISTANT_VIEWS)}")
    if view == "overview":
        o = overview(store, project_id)
        o.pop("head_revision_id", None)
        return o

    def cut(rows):
        return rows[:MAX_ROWS], max(0, len(rows) - MAX_ROWS)

    if view == "bom":
        b = bom(store, project_id, location)
        rows = [{"location": loc["code"], "quantity": l["quantity"], "manufacturer": l["manufacturer"],
                 "reference": l["manufacturer_reference"], "designation": l["designation"] or l["symbol"],
                 "labels": l["labels"][:20], "missing_reference": not l["has_part_reference"]}
                for loc in b["locations"] for l in loc["lines"]]
        rows, more = cut(rows)
        return {"lines": rows, "truncated": more, "totals": b["totals"]}
    if view == "wiring":
        w = wiring(store, project_id, location)
        keep = ("wire_number", "from_label", "from_terminal", "from_location", "to_label", "to_terminal", "to_location",
                "section", "color", "cable", "ferrule_from", "ferrule_to", "length_m", "leaves_location")
        rows, more = cut([{k: x[k] for k in keep} for x in w["wires"]])
        return {"wires": rows, "truncated": more, "totals": w["totals"]}
    if view == "labels":
        lb = labels(store, project_id, location)
        rows, more = cut(lb["labels"])
        return {"labels": rows, "truncated": more, "totals": lb["totals"]}
    o = list_orders(store, project_id, location)
    keep = ("number", "location", "title", "status", "progress", "assignee", "due", "stale", "comment")
    return {"orders": [{k: x[k] for k in keep} | {"steps": [{"key": s["key"], "label": s["label"], "done": s["done"]}
                                                           for s in x["steps"]]} for x in o["orders"]],
            "totals": o["totals"]}
