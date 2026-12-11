"""EtapX Model: functions ("=") and locations ("+") of a project.

IEC 81346 describes every device under independent aspects:
- function "=" -- what it is for: the system or function it belongs to
  (QElectroTech stores it in its "plant" field, hence kind "plant" here);
- location "+" -- where it is mounted: building, room, cabinet;
- product "-" -- the device itself (its reference, K1, Q1...).
A function can have devices in several locations and a location can hold devices
of several functions: the two lists are independent (a location is not inside a
function). The electrical model keeps the truth of the codes each device carries
(its "plant" / "location" informations, else its folio's "plant" / "locmach"
title block fields -- see qet_parser.tables). This module adds the warehouse side:

- the lists merge the codes in use in the model with the ones declared in the
  fl_nodes table (store.py: kind, code, label, description, scene_node), so a
  function / location can exist before any device uses it; each one tells
  where it crosses the other aspect (a function's locations, a location's functions);
- the 3D scene is the one of the project: the EtapX 3DInsight model (.glb)
  associated with the project, else with its nearest parent project (EtapX
  Manage sub-projects). Nothing to pick: each function / location is shown on
  the object of that scene whose name matches its code or label, or on the
  object chosen for it (``scene_node``);
- create / update / delete. Renaming a code that devices or folios use, and
  reassigning them on delete, go through the CommandPipeline tool
  rename_function_location: a Command and a Revision (undo, history, DRC),
  never a direct edit of the model. The person confirms first (``confirm``);
  that confirmation is the approval of a bulk change, so a change held for
  approval is committed right away with commit_change. Deleting a code still in
  use is refused unless its devices are reassigned (``reassign_to``);
- the AI assistant reads them (get_locations) and proposes changes
  (propose_location_changes, validated by validate_actions): nothing is applied
  until the person clicks Apply (apply_actions).
"""

from __future__ import annotations

import bisect
import hashlib
import json
import re
import threading
import time
from collections import OrderedDict
from typing import Optional

from qet_parser import tables

from . import errors as E
from . import scene_identify as SI
from .errors import ApiError

KINDS = ("plant", "location")
MAX_CODE = 100
ACTOR = {"kind": "user", "session_id": None, "on_behalf_of_user": None, "module": "warehouse"}


def _code(v, what="code") -> str:
    v = str(v or "").strip()
    if not v:
        raise ApiError(E.VALIDATION_ERROR, f"{what} must not be empty")
    if len(v) > MAX_CODE:
        raise ApiError(E.VALIDATION_ERROR, f"{what} longer than {MAX_CODE} characters")
    return v


def _kind(v) -> str:
    if v not in KINDS:
        raise ApiError(E.VALIDATION_ERROR, "kind must be 'plant' (function, =) or 'location' (+)")
    return v


def _text(v, n=2000) -> str:
    return str(v or "").strip()[:n]


def _model_info(models: dict, mid: Optional[str]):
    m = models.get(mid) if mid else None
    if not m:
        return None
    return {"id": m["id"], "name": m["name"], "size": m["size"], "counts": m.get("counts"),
            "size_m": m.get("size_m"), "unsupported": m.get("unsupported") or [], "project_id": m.get("project_id")}


def _models_by_id(store, ids) -> dict:
    """The few 3D models named by records (model_id): read alone, not every model of the database
    (a summary can be megabytes)."""
    out = {}
    for mid in sorted({i for i in ids if i}):
        try:
            m = store.get_insight_model(mid)
        except ApiError:
            continue
        sm = m.get("summary") or {}
        out[mid] = {**m, "counts": sm.get("counts"), "size_m": sm.get("size"), "unsupported": sm.get("unsupported") or []}
    return out


# ---- the 3D scene of the project ------------------------------------------------------------
# The named objects of a model, parsed once: a model's summary never changes after the import
# (rename / views / links do not touch it), so (id, size) is a safe key. A few models are kept.
_SCENE_CACHE: "OrderedDict[tuple, dict]" = OrderedDict()
_SCENE_CACHE_MAX = 8
_SCENE_LOCK = threading.Lock()


def _scene_objects(store, model_id: str, size) -> dict:
    key = (model_id, size)
    with _SCENE_LOCK:
        hit = _SCENE_CACHE.get(key)
        if hit is not None:
            _SCENE_CACHE.move_to_end(key)
            return hit
    sm = store.insight_summary(model_id)
    objects = [{"index": e["index"], "name": e["name"]} for e in sm.get("nodes") or [] if e.get("name")][:5000]
    val = {"objects": objects, "counts": sm.get("counts"), "index": _scene_index(objects)}
    with _SCENE_LOCK:
        _SCENE_CACHE[key] = val
        while len(_SCENE_CACHE) > _SCENE_CACHE_MAX:
            _SCENE_CACHE.popitem(last=False)
    return val


def project_scene(store, project_id: str) -> Optional[dict]:
    """The EtapX 3DInsight model of the project (newest first), else of its nearest parent
    project (EtapX Manage sub-projects): {model, owner_project_id, inherited, objects: [{index, name}]}."""
    from . import manage as G

    pid, seen, inherited = project_id, set(), False
    while pid and pid not in seen:
        seen.add(pid)
        with store._lock:  # ids only: the summaries are not read here
            rows = store.conn.execute("SELECT id, name, size FROM insight_models WHERE project_id=? "
                                      "ORDER BY created_at DESC", (pid,)).fetchall()
        if rows:
            m = rows[0]
            sc = _scene_objects(store, m["id"], m["size"])
            info = {"id": m["id"], "name": m["name"], "size": m["size"], "counts": sc["counts"], "others": len(rows) - 1}
            return {"model": info, "owner_project_id": pid, "inherited": inherited, "objects": sc["objects"]}
        try:
            pid = G.get_meta(store, pid).get("parent_id") or ""
        except ApiError:
            pid = ""
        inherited = True
    return None


def _norm(v) -> str:
    return "".join(ch for ch in str(v or "").lower() if ch.isalnum())


def _scene_index(objects: list) -> dict:
    """Lookups for match_object, built once per scene: first object by exact name / normalised name,
    and the lower-case / normalised names joined in one text (searched with str.find, not per object)."""
    by_name, by_norm, offs_l, offs_n, lows, norms = {}, {}, [], [], [], []
    pl = pn = 0
    for i, o in enumerate(objects):
        nm = o["name"]
        lo, no = nm.lower(), _norm(nm)
        by_name.setdefault(nm, i)
        by_norm.setdefault(no, i)
        offs_l.append(pl); lows.append(lo); pl += len(lo) + 1
        offs_n.append(pn); norms.append(no); pn += len(no) + 1
    return {"by_name": by_name, "by_norm": by_norm, "low": "\n".join(lows), "norm": "\n".join(norms),
            "offs_low": offs_l, "offs_norm": offs_n, "lows": lows}


_INDEX_BY_LIST: "OrderedDict[int, tuple]" = OrderedDict()


def _index_of(objects: list) -> dict:
    """The lookups of a scene's objects: those of the cached scene when it is that list, else built once
    per list (kept with the list itself, so an id reused by another list is never mistaken for it)."""
    with _SCENE_LOCK:
        for val in _SCENE_CACHE.values():
            if val["objects"] is objects:
                return val["index"]
        hit = _INDEX_BY_LIST.get(id(objects))
        if hit is not None and hit[0] is objects and hit[1] == len(objects):
            return hit[2]
    ix = _scene_index(objects)
    with _SCENE_LOCK:
        _INDEX_BY_LIST[id(objects)] = (objects, len(objects), ix)
        while len(_INDEX_BY_LIST) > 8:
            _INDEX_BY_LIST.popitem(last=False)
    return ix


def _first_containing(text: str, offs: list, sub: str, ok=None):
    """Index of the first object whose text contains `sub` (and passes `ok(i)`), in object order."""
    if not sub or "\n" in sub:
        return None
    at = text.find(sub)
    while at >= 0:
        i = bisect.bisect_right(offs, at) - 1
        if ok is None or ok(i):
            return i
        nxt = offs[i + 1] if i + 1 < len(offs) else len(text)  # next object: the first one wins
        at = text.find(sub, max(at + 1, nxt))
    return None


def match_object(scene: Optional[dict], code: str, label: str = "", chosen: str = "", plant: str = "") -> Optional[dict]:
    """The object of the scene that shows a function / location: the chosen one (by name), else
    the one named like its code (=A1 -> "A1", "a1"...), else like its label, else (with `plant`)
    the one whose name carries a full designation (=A1+CAB1), else one whose name carries the
    prefixed code (=A1, +CAB1), else one whose name contains the code (3 characters or more).
    {index, name, auto}."""
    if not scene or not code:
        return None
    objs = scene["objects"]
    ix = _index_of(objs)
    if chosen and chosen in ix["by_name"]:
        return {**objs[ix["by_name"][chosen]], "auto": False}
    nc, nl, low = _norm(code), _norm(label), code.lower()
    full = (plant + code).lower() if plant else ""
    i = ix["by_norm"].get(nc)
    if i is None and nl:
        i = ix["by_norm"].get(nl)
    if i is None and full:
        i = _first_containing(ix["low"], ix["offs_low"], full)
    if i is None and low[:1] in "=+" and len(low) >= 2:
        # a prefixed code inside a name -- not a function code that only prefixes a location
        # ("=A1+CAB1 Armoire" is the cabinet +CAB1, it does not show the function =A1)
        rx = re.compile(re.escape(low) + (r"(?![+\w])" if low[:1] == "=" else r"(?!\w)"))
        i = _first_containing(ix["low"], ix["offs_low"], low, lambda k: rx.search(ix["lows"][k]) is not None)
    if i is None and len(nc) >= 3:
        i = _first_containing(ix["norm"], ix["offs_norm"], nc)
    return {**objs[i], "auto": True} if i is not None else None


# What the schematic says (devices per (function, location), folio title blocks), per revision: the
# model is parsed once per head revision, not at every listing (a big project takes seconds to parse).
_CODES_CACHE: "OrderedDict[tuple, tuple]" = OrderedDict()
_CODES_CACHE_MAX = 32


def _model_codes(store, project_id: str, project=None) -> tuple:
    """(usage {(function, location): devices}, [(folio function, folio location)]) of the project."""
    if project is not None:  # a model given by the caller (possibly not committed): never cached
        return tables.function_location_usage(project), [(d.attrs.get("plant", ""), d.attrs.get("locmach", ""))
                                                         for d in project.diagrams]
    with store._lock:
        row = store.conn.execute("SELECT head_revision_id FROM projects WHERE id=?", (project_id,)).fetchone()
    head = row["head_revision_id"] if row else None
    key = (project_id, head)
    with _SCENE_LOCK:
        hit = _CODES_CACHE.get(key) if head else None
        if hit is not None:
            _CODES_CACHE.move_to_end(key)
            return hit
    project = store.load_project(project_id)  # NOT_FOUND for an unknown project
    val = (tables.function_location_usage(project),
           [(d.attrs.get("plant", ""), d.attrs.get("locmach", "")) for d in project.diagrams])
    if head:
        with _SCENE_LOCK:
            _CODES_CACHE[key] = val
            while len(_CODES_CACHE) > _CODES_CACHE_MAX:
                _CODES_CACHE.popitem(last=False)
    return val


def list_locations(store, project_id: str, project=None) -> dict:
    """{plants: [function], locations: [location], unassigned, scene, scene_objects, totals}.
    function = {kind "plant", code, label, description, declared, id, devices, folios, scene_node,
    model, object, locations: [{code, devices}]}; location = {kind "location", plant "", code, ...,
    plants: [{code, devices}]}. devices = devices using it (effective value), folios = folio
    title blocks naming it; unassigned = devices without function / without location."""
    usage, folio_codes = _model_codes(store, project_id, project)
    nodes = store.list_fl_nodes(project_id)
    models = _models_by_id(store, (nd.get("model_id") for nd in nodes))
    scene = project_scene(store, project_id)
    ent = {"plant": {}, "location": {}}

    def entry(kind, code):
        return ent[kind].setdefault(code, {
            "kind": kind, "plant": "", "code": code, "label": "", "description": "", "model": None, "declared": False,
            "id": None, "devices": 0, "folios": 0, "scene_node": "", "cross": {},
            "origin": "", "reference_id": "", "reference": None, "proposal": None, "planned": [], "source": ""})

    unassigned = {"plant_devices": 0, "location_devices": 0}
    for (pp, ll), n in usage.items():
        if pp:
            e = entry("plant", pp)
            e["devices"] += n
            if ll:
                e["cross"][ll] = e["cross"].get(ll, 0) + n
        else:
            unassigned["plant_devices"] += n
        if ll:
            e = entry("location", ll)
            e["devices"] += n
            if pp:
                e["cross"][pp] = e["cross"].get(pp, 0) + n
        else:
            unassigned["location_devices"] += n
    for fp, fl in folio_codes:  # a folio title block names a function / location too, even an empty folio
        if fp:
            entry("plant", fp)["folios"] += 1
        if fl:
            entry("location", fl)["folios"] += 1
    for nd in nodes:
        if not nd["code"]:
            continue
        e = entry(nd["kind"], nd["code"])
        e.update({"declared": True, "id": nd["id"], "label": nd["label"], "description": nd["description"],
                  "model": _model_info(models, nd["model_id"]), "scene_node": nd.get("scene_node") or "",
                  "source": nd.get("source") or "", **SI.node_view(nd)})
    for nd in nodes:  # the location planned by the identification from the 3D scene (no device yet)
        loc = ((SI.node_view(nd).get("proposal") or {}).get("location") or "") if nd["kind"] == "plant" else ""
        if loc and nd["code"]:
            entry("location", loc)
            pe, le = ent["plant"][nd["code"]], ent["location"][loc]
            pe["planned"] = sorted(set(pe.get("planned", [])) | {loc})
            le["planned"] = sorted(set(le.get("planned", [])) | {nd["code"]})
            pe["cross"].setdefault(loc, 0)
            le["cross"].setdefault(nd["code"], 0)
    out = {}
    for kind, other in (("plant", "locations"), ("location", "plants")):
        rows = []
        for code in sorted(ent[kind], key=str.lower):
            e = ent[kind][code]
            planned = set(e.get("planned") or [])
            e[other] = [{"code": c, "devices": n, **({"planned": True} if c in planned and not n else {})}
                        for c, n in sorted(e.pop("cross").items(), key=lambda kv: kv[0].lower())]
            e["object"] = match_object(scene, e["code"], e["label"], e["scene_node"])
            e["sources"] = sources_of(e)
            rows.append(e)
        out[kind] = rows
    return {"plants": out["plant"], "locations": out["location"], "unassigned": unassigned,
            "scene": scene and {k: v for k, v in scene.items() if k != "objects"},
            "scene_objects": scene["objects"] if scene else [],
            "totals": {"plants": len(out["plant"]), "locations": len(out["location"]), "devices": sum(usage.values())}}


SOURCES = ("schematic", "scene3d", "manual", "assistant", "other")


def sources_of(e: dict) -> list:
    """Where a function / location comes from (shown on its card), in this order:
    schematic (devices or folio title blocks carry the code), scene3d (identified from the 3D scene),
    manual (created in EtapX Model), assistant (an etap AI assistant proposal the person applied),
    other (unknown: made before the origin was kept -- 2026-11-10 --, by an annotation, an import...).
    Records made before the origin was kept: a function with a "scene3d" proposal, or a location
    associated with a 3D object, count as scene3d."""
    out = []
    if e.get("devices") or e.get("folios"):
        out.append("schematic")
    src = e.get("source") or ""
    if src in SOURCES:
        out.append(src)
    elif e.get("declared"):
        legacy3d = ((e.get("proposal") or {}).get("source") == "scene3d") if e.get("kind") == "plant" else bool(e.get("scene_node"))
        if legacy3d:
            out.append("scene3d")
        elif not out:
            out.append("other")
    elif e.get("planned"):
        out.append("scene3d")  # the location planned by a function identified from the 3D scene
    return [s for i, s in enumerate(out) if s not in out[:i]] or ["other"]


_MEMBERS_CACHE: dict = {}
# the progress of the analysis of the tree, per project: {percent, step, running} (GET .../members/progress)
PROGRESS: dict = {}


_MEMBERS_LOCKS: dict = {}  # project -> lock: one analysis at a time per project (the others wait, then read the cache)


def warm_members(store, project_id: str) -> None:
    """The analysis of the tree started in the background as soon as EtapX Model lists the functions / locations of
    a project: ready (or well under way) when the person opens the tree (user report 2026-11-16: "Loading the tree"
    very long). Nothing when it is running already."""
    lk = _MEMBERS_LOCKS.setdefault(project_id, threading.Lock())
    if lk.locked() or (PROGRESS.get(project_id) or {}).get("running"):
        return

    def run():
        try:
            scene_members(store, project_id)
        except Exception:  # noqa: BLE001 -- a warm-up: the tree's own request reports any error
            pass
    threading.Thread(target=run, name=f"tree-warmup-{project_id}", daemon=True).start()


def members_progress(project_id: str) -> dict:
    return dict(PROGRESS.get(project_id) or {"percent": 0, "step": "", "running": False})
LOC_OK = ("in_progress", "review", "done")  # a location state at least "in progress" (lifecycle categories)


def _location_states(store, locations: list):
    """code -> lifecycle state {label, labels, color, category} of a location; {"none": True, category None} when
    locations follow no lifecycle (no status at all: nothing is attached to them). A location with no record yet
    is in the initial state of the lifecycle."""
    from . import lifecycle as LC

    try:
        lc = LC.lifecycle_for_type(store, "location")
    except Exception:  # noqa: BLE001 -- lifecycle tables not there: no state
        lc = None
    if not lc:  # no lifecycle for the locations: no location has a status yet (user 2026-11-13: "ARM has no status yet")
        return lambda code: {"key": "", "label": "", "labels": {}, "color": "", "category": None, "none": True}
    ids = {e["code"]: e.get("id") for e in locations}
    refs = [f"location:{i}" for i in ids.values() if i]
    try:
        got = LC.states_for(store, refs)
    except Exception:  # noqa: BLE001
        got = {}
    init = next((s for s in lc["states"] if s.get("initial")), lc["states"][0] if lc["states"] else None)

    def of(code):
        i = ids.get(code)
        st = got.get(f"location:{i}") if i else None
        if st:
            return st
        return {"label": init["label"], "labels": init.get("labels") or {}, "color": init.get("color", ""), "category": init["category"]} if init else None
    return of
MAX_MEMBERS = 2000


def scene_members(store, project_id: str, refresh: bool = False) -> dict:
    """The 3D objects of each EXISTING function / location of the project and of its sub-projects, read from
    each project's own 3D scene by the deterministic identification (scene_identify.identify, nothing
    written): the objects carrying a location, the object and components of a function, the electrical /
    mechanical objects with the function / location they are in. For the tree of EtapX Model (user request
    2026-11-12: "the tree must show the identified objects, by function or location").
    {members: {"plant": {code: [m]}, "location": {code: [m]}}, truncated: bool}
    m = {name, index, kind ("object" | "component" | electric / mechanic kind), domain, model_id, project_id,
    location (for a function's objects), function (for an object in a location)}.
    The tree is a view of the MODEL (user request 2026-12-11: "le Tree devrait être une vue de la base de données"):
    its objects and their relations (part_of a function, located_in a location, mounted_on, a terminal part_of its
    strip), written at validation (refresh_attachments + model.update_from_mockup) and from the schematics
    (model.sync_schematic: "plants", the schematic's devices). refresh ("Re-run the analysis"): the validated objects
    attached again by the interpretation, and the model updated."""
    from . import model as MD

    ids = [project_id] + [d["id"] for d in descendants(store, project_id)]
    with _MEMBERS_LOCKS.setdefault(project_id, threading.Lock()):  # a refresh running: wait for it
        PROGRESS[project_id] = {"percent": 1, "step": "start", "running": True}
        try:
            if refresh:
                n_ids = len(ids)
                for k_id, pid in enumerate(ids):
                    base, span = 100 * k_id / n_ids, 100 / n_ids  # each project of the tree: its share of the bar

                    def tick(pct, step, base=base, span=span):
                        PROGRESS[project_id] = {"percent": max(1, min(99, int(base + span * pct / 100))), "step": step, "running": True}
                    if refresh_attachments(store, pid, refresh=True, tick=tick) is not None:
                        sc = project_scene(store, pid)
                        MD.after_mockup_change(store, sc["model"]["id"], "update")
            for pid in ids:
                ensure_schematic(store, pid)
            return model_members(store, project_id, ids)
        finally:
            PROGRESS[project_id] = {"percent": 100, "step": "done", "running": False}


def ensure_schematic(store, project_id: str) -> int:
    """The schematic of the project in the model (its devices, their function / location): written again when its
    head revision or the functions / locations of the model changed. -> number of changes."""
    from . import model as MD

    with store._lock:
        row = store.conn.execute("SELECT head_revision_id FROM projects WHERE id=?", (project_id,)).fetchone()
    if row is None or not row["head_revision_id"]:
        return 0
    with store._lock:
        try:
            _, members = MD.hierarchy(store.conn, project_id)
        except ApiError:
            return 0
        fl = sorted(r[0] for r in store.conn.execute(
            f"SELECT kind || ':' || COALESCE(json_extract(data_json, '$.code'), '') FROM model_objects WHERE deleted_at IS NULL "
            f"AND kind IN ('function','location') AND link LIKE 'fl:%' AND origin_project_id IN ({','.join('?' * len(members))})", members))
    sig = hashlib.sha1(json.dumps([MD.SCHEMATIC_VERSION, row["head_revision_id"], fl]).encode()).hexdigest()
    key = f"model_schematic:{project_id}"
    if store.get_library_meta(key) == sig:
        return 0
    try:
        project = store.load_project(project_id)
    except Exception:  # noqa: BLE001 -- no schematic to read (a Manage project...)
        return 0
    rows = []
    for p in tables.function_location_tree(project)["plants"]:
        for l in p["locations"]:
            for dv in l["devices"]:
                rows.append({**dv, "plant": "" if p["plant"].startswith("(") else p["plant"],
                             "location": "" if l["location"].startswith("(") else l["location"]})
    with store._lock:
        n = MD.sync_schematic(store.conn, project_id, rows)
    store.set_library_meta(key, sig)
    return n


def model_members(store, project_id: str, ids: list) -> dict:
    """The tree of EtapX Model read from the model (see scene_members)."""
    from . import model as MD

    out = {"plant": {}, "location": {}, "none": []}
    truncated = False
    with store._lock:
        marks = ",".join("?" * len(ids))
        rows = store.conn.execute(f"SELECT * FROM model_objects WHERE deleted_at IS NULL AND origin_project_id IN ({marks})", ids).fetchall()
        try:
            _, hier = MD.hierarchy(store.conn, project_id)
        except ApiError:
            hier = ids
        rels = store.conn.execute(f"SELECT kind, source_id, target_id, data_json FROM model_relations WHERE deleted_at IS NULL "
                                  f"AND origin_project_id IN ({','.join('?' * len(hier))})", hier).fetchall()
        attach = {pid: store.get_library_meta(_attach_key(pid)) for pid in ids}
    objs = {r["id"]: (r, json.loads(r["data_json"] or "{}")) for r in rows}
    # the functions / locations of the tree: those of the model of the project and its sub-projects
    codes = {"plant": set(), "location": set()}
    fl_ids = []
    code_of = {}
    for oid, (r, d) in objs.items():
        if r["kind"] in ("function", "location") and d.get("code"):
            codes["plant" if r["kind"] == "function" else "location"].add(d["code"])
            code_of[oid] = d["code"]
            if r["kind"] == "location":
                fl_ids.append({"code": d["code"], "id": (r["link"] or "")[3:] if (r["link"] or "").startswith("fl:") else None})
    out_of = {}  # object id -> {part_of_fn, located_in, strip}
    parents = {}
    for kind, src, dst, dj in rels:
        if src not in objs:
            continue
        sk, tk = objs[src][0]["kind"], (objs[dst][0]["kind"] if dst in objs else "")
        if kind == "located_in" and sk == "location" and tk == "location":  # "Included in"
            parents[code_of.get(src)] = code_of.get(dst)
        elif kind == "part_of" and tk == "function":
            out_of.setdefault(src, {}).setdefault("function", code_of.get(dst))
        elif kind == "located_in" and tk == "location":
            out_of.setdefault(src, {}).setdefault("location", code_of.get(dst))
    parents = {k: v for k, v in parents.items() if k and v}
    loc_state = _location_states(store, fl_ids)

    def loc_reason(tl):
        if not tl:
            return {"code": "no_tag"}
        if tl not in codes["location"]:
            return {"code": "missing", "location": tl}
        st = loc_state(tl)
        if st.get("none"):
            return {"code": "nostatus", "location": tl}
        if st["category"] in LOC_OK:
            return None
        return {"code": "state", "location": tl, "state": st["label"], "labels": st.get("labels") or {}, "color": st.get("color", "")}
    part = {"plant": {}, "location": {}, "none": []}
    pos = {}

    def add(kind, code, m):
        if code in codes[kind]:
            lst = part[kind].setdefault(code, [])
            at = pos.setdefault((kind, code), {})
            i = at.get(m["name"])
            if i is None:
                at[m["name"]] = len(lst)
                lst.append(m)
            elif lst[i]["kind"] == "component" and m["kind"] != "component":
                lst[i] = {**lst[i], **m}
    # the 3D objects carrying a function / location code, and the components of a function (the interpretation, kept
    # at validation with the functions / locations it validated)
    for pid in ids:
        try:
            a = json.loads(attach.get(pid) or "{}")
        except (ValueError, TypeError):
            a = {}
        for kind in ("plant", "location"):
            for code, lst in ((a.get("items") or {}).get(kind) or {}).items():
                why = loc_reason(code) if kind == "location" else None
                for m in lst:
                    m = {**m, "model_id": a.get("model_id"), "project_id": pid}
                    if why is None:
                        add(kind, code, m)
                    elif code in codes["location"]:
                        part["none"].append({**m, "function": "", "location": code, "reason": why})
    # the objects of the mock-ups, placed by their relations
    in_strip = set()
    placed = []
    for oid, (r, d) in objs.items():
        if not (r["link"] or "").startswith("m3d:"):
            continue
        v = d.get("view")
        if not v:  # an object without what the interpretation said of it (a synchronised object alone...)
            node = d.get("node")
            v = {"name": d.get("name") or node, "index": int(node) if str(node or "").isdigit() else None,
                 "kind": d.get("class") or r["kind"], "domain": d.get("domain") or "", "label": d.get("code") or d.get("name") or node,
                 "description": "", "code": d.get("code") or ""}
        m = {**v, "model_id": d.get("mockup_id"), "project_id": r["origin_project_id"], "object_id": oid}
        for x in m.get("parts") or []:
            if x.get("index") != m.get("index"):
                in_strip.add(x.get("index"))
        rel = out_of.get(oid) or {}
        placed.append((m, rel.get("function") or "", rel.get("location") or d.get("location") or ""))
    for m, fn, tl in placed:
        if m.get("kind") == "terminal" and m.get("index") in in_strip:
            continue  # shown inside its terminal strip
        if fn and fn in codes["plant"]:
            add("plant", fn, {**m, "location": tl})
        reason = loc_reason(tl)
        if reason is None:
            add("location", tl, {**m, "function": fn})
        else:
            part["none"].append({**m, "function": fn, "location": tl, "reason": reason})
    room = MAX_MEMBERS * 5
    if len(part["none"]) > room:
        truncated = True
    out["none"] = part["none"][:room]
    for kind in ("plant", "location"):
        for code, lst in part[kind].items():
            if len(lst) > MAX_MEMBERS:
                truncated = True
            out[kind][code] = lst[:MAX_MEMBERS]
    # the schematic's devices, by function / location (EtapX Schematic): the model's too
    plants = {}
    for oid, (r, d) in objs.items():
        if not (r["link"] or "").startswith("sch:"):
            continue
        rel = out_of.get(oid) or {}
        p = rel.get("function") or "(sans installation)"
        l = rel.get("location") or "(sans localisation)"
        plants.setdefault((r["origin_project_id"], p), {}).setdefault(l, []).append(
            {"reference": d.get("reference") or "", "device_id": d.get("device_id") or "", "folio": d.get("folio") or "",
             "diagram_id": d.get("diagram_id") or "", "function": d.get("designation") or "", "object_id": oid})
    tree = [{"plant": p, "project_id": pid, "locations": [{"location": l, "devices": sorted(devs, key=lambda x: x["reference"])}
                                                          for l, devs in sorted(locs.items())]}
            for (pid, p), locs in sorted(plants.items(), key=lambda kv: (ids.index(kv[0][0]) if kv[0][0] in ids else 99, kv[0][1]))]
    # the sub-categories of the organisation (EtapX Admin, "+ New category…": "x_enclosure" -> "Enclosure"): the tree
    # names their groups by their label, never by their id (user report 2026-11-16)
    kinds = {}
    try:
        for ks in (SI.project_tag_rules(store, project_id).get("kinds") or {}).values():
            for k in ks or []:
                if k.get("id"):
                    kinds[k["id"]] = k.get("label") or k["id"]
    except Exception:  # noqa: BLE001 -- no rules: the built-in kinds only
        pass
    return {"members": out, "truncated": truncated, "kinds": kinds, "parents": parents, "plants": tree, "source": "model"}


def _attach_key(project_id: str) -> str:
    return f"scene_attach:{project_id}"


def attachments(store, project_id: str, model_id: str) -> Optional[dict]:
    """What the interpretation said of the validated objects of the project's mock-up when they were validated
    (refresh_attachments), or None: {model_id, objects: {record key: {view, function, location}}, items, parents}."""
    try:
        d = json.loads(store.get_library_meta(_attach_key(project_id)) or "{}")
    except (ValueError, TypeError):
        return None
    return d if d.get("model_id") == model_id else None


def refresh_hierarchy(store, project_id: str) -> None:
    """Before "Mettre à jour le modèle": the validated objects of every project of the hierarchy attached again by the
    interpretation, and the schematics written into the model."""
    from . import model as MD

    with store._lock:
        _, members = MD.hierarchy(store.conn, project_id)
    for pid in members:
        refresh_attachments(store, pid)
        ensure_schematic(store, pid)


def refresh_attachments(store, project_id: str, refresh: bool = False, tick=None) -> Optional[dict]:
    """The validated objects of the project's own digital mock-up, attached as the interpretation attaches them (its
    function =, its location + -- by the enclosing volume, the parent object, "Mounted on", the tag rules --, its
    support, the parts of a strip / the cores of a cable, how the tree shows it), kept for the model (model.mockup_state
    writes them as relations). Run at each validation and by "Mettre à jour le modèle": the model is fed after
    validation only (user decision 2026-12-11). None: no scene of its own."""
    sc = project_scene(store, project_id)
    if not sc or sc.get("owner_project_id") != project_id:
        return None
    mid = sc["model"]["id"]
    got = _project_part(store, project_id, refresh, tick or (lambda pct, step: None))
    rec = {"model_id": mid, "objects": {}, "items": {"plant": {}, "location": {}}, "parents": {}, "at": time.time()}
    if got is not None:
        part, parents = got
        rec["parents"] = parents
        hide = ("model_id", "project_id", "function", "location", "reason", "_key")

        def view(m):
            return {k: v for k, v in m.items() if k not in hide}

        def item(kind, code, m):
            lst = rec["items"][kind].setdefault(code, [])
            if all(x.get("name") != m.get("name") for x in lst):
                lst.append({**view(m), **({"location": m["location"]} if kind == "plant" and m.get("location") else {})})
        for kind in ("plant", "location"):  # the 3D objects carrying a code, the components (a component that is an
            for code, lst in part[kind].items():  # electrical / mechanical object is that object: not an item)
                for m in lst:
                    if m.get("kind") in ("object", "component"):
                        item(kind, code, m)
        for kind, code, m in part["all"]:
            if m.get("kind") in ("object", "component"):
                continue
            a = rec["objects"].setdefault(m.get("_key") or str(m.get("index")), {})
            a["view"] = view(m)
            a["function" if kind == "plant" else "location"] = code
            if kind == "location" and m.get("function") and not a.get("function"):
                a["function"] = m["function"]  # a function the project does not have (yet): kept, no relation
        for m in part["none"]:  # attached to a location not yet "in progress" (or to none): the relation all the same
            if m.get("kind") in ("object", "component"):
                if m.get("location"):
                    item("location", m["location"], m)
                continue
            a = rec["objects"].setdefault(m.get("_key") or str(m.get("index")), {})
            a.setdefault("view", view(m))
            if m.get("location"):
                a["location"] = m["location"]
            if m.get("function") and not a.get("function"):
                a["function"] = m["function"]
    store.set_library_meta(_attach_key(project_id), json.dumps(rec, ensure_ascii=False, default=str))
    return rec


def _project_part(store, pid, refresh, tick):
    """The analysis of one project's own scene: (part {plant: {code: [m]}, location: {code: [m]}, none: [m]}, parents)
    or None (no scene of its own)."""
    parents = {}  # location code -> the location it is included in (EtapX Admin "Included in")
    if True:
        tick(2, "scene")
        sc = project_scene(store, pid)
        if not sc or sc.get("owner_project_id") != pid:
            return None
        mid = sc["model"]["id"]
        # the analysis of the scene (the slow part) is kept while what it reads is unchanged: the model, the tag rules,
        # the functions / locations of the project, the person's choices (validations, associations) -- no longer
        # thrown away at every write of the database (a status changed, an annotation...): user report 2026-11-14
        d = list_locations(store, pid)
        codes = {"plant": {e["code"] for e in d["plants"]}, "location": {e["code"] for e in d["locations"]}}
        try:
            with store._lock:
                meta = store.conn.execute("SELECT key, value FROM library_meta WHERE key LIKE ? AND key NOT LIKE 'scene_attach:%' "
                                          "AND key NOT LIKE 'scene_analysed:%' ORDER BY key", (f"%{pid}%",)).fetchall()
            sig = hashlib.sha1(json.dumps([mid, SI.project_tag_rules(store, pid), sorted(codes["plant"]), sorted(codes["location"]),
                                           [(r[0], r[1]) for r in meta]], sort_keys=True, default=str).encode()).hexdigest()
        except Exception:  # noqa: BLE001 -- no signature: analysed again
            sig = None
        got = None if refresh else _MEMBERS_CACHE.get(pid)  # refresh: the person asked for the analysis again
        if sig and got and got[0] == sig:
            p = got[1]
        else:
            try:
                p = SI.identify(store, pid, max_objects=None, potentials=False, progress=tick)  # every object, not the window's sample
            except ApiError:
                return None
            _MEMBERS_CACHE[pid] = (sig, p)
        # EtapX Model reads the model, as the explorer of EtapX 3DInsight (user report 2026-12-05: "the model is reset in
        # 3DInsight, not in Model"): the objects whose class was validated ("By rules" / "Identify") -- none for a model
        # never classified or reset since
        done = {} if SI.is_reset(store, pid, mid) else SI.validated_objects(store, pid, mid)
        p = {**p, "objects": [o for o in p.get("objects") or []
                              if str(o.get("index")) in done or o.get("key") in done or o.get("rec_key") in done]}
        if True:  # attaching the objects (fast): done each time, the statuses of the locations may have changed
            part = {"plant": {}, "location": {}, "none": [], "all": []}
            by_name = {o.get("name"): o.get("index") for o in sc.get("objects") or [] if isinstance(o, dict)}
            pos = {}  # (kind, code) -> {name: position in its list}: no linear search (thousands of wires)

            def add(kind, code, m):
                if code in codes[kind]:
                    part["all"].append((kind, code, m))  # every placement, also of objects named alike (the attachments)
                    lst = part[kind].setdefault(code, [])
                    at = pos.setdefault((kind, code), {})
                    i = at.get(m["name"])
                    if i is None:
                        at[m["name"]] = len(lst)
                        lst.append({**m, "model_id": mid, "project_id": pid})
                    elif lst[i]["kind"] == "component" and m["kind"] != "component":  # its electrical / mechanical kind
                        lst[i] = {**lst[i], **m}
            # a business object is attached to the location its TAG names, if that location exists and is at least
            # "in progress" in its lifecycle (user rule 2026-11-13); otherwise it is reported, nothing is blocked.
            # The same for the 3D objects carrying a location code (user 2026-11-13: "these objects should not be in
            # ARM, ARM has no status yet").
            loc_state = _location_states(store, d["locations"])

            def loc_reason(tl):
                if not tl:
                    return {"code": "no_tag"}
                if tl not in codes["location"]:
                    return {"code": "missing", "location": tl}
                st = loc_state(tl)
                if st.get("none"):
                    return {"code": "nostatus", "location": tl}
                if st["category"] in LOC_OK:
                    return None
                return {"code": "state", "location": tl, "state": st["label"], "labels": st.get("labels") or {}, "color": st.get("color", "")}
            for it in p["items"]:  # "Included in": the location tree of the project (user request 2026-11-16)
                if it["kind"] == "location" and it.get("parent") and it["code"] in codes["location"] and it["parent"] in codes["location"]:
                    parents[it["code"]] = it["parent"]
            for it in p["items"]:
                objs = it.get("objects") or ([it["object"]] if it.get("object") else [])
                why = loc_reason(it["code"]) if it["kind"] == "location" else None
                for o in objs:
                    m = {"name": o["name"], "index": o["index"], "kind": "object", "domain": "system"}
                    if it["kind"] == "plant":
                        m["location"] = it.get("location") or ""
                    if why is None:
                        add(it["kind"], it["code"], m)
                    elif it["code"] in codes["location"]:  # a location not yet "in progress": reported, not attached
                        part["none"].append({**m, "model_id": mid, "project_id": pid, "function": "", "location": it["code"], "reason": why})
                    by_name[o["name"]] = o["index"]
                if it["kind"] == "plant":
                    for name in it.get("components") or []:
                        add("plant", it["code"], {"name": name, "index": by_name.get(name), "kind": "component", "domain": "",
                                                  "location": it.get("location") or ""})
            # the terminals of each terminal strip (by the strip code of a Terminal rule): shown with it, in the tree and in 3D
            skey = lambda v: "".join((v or "").lstrip("-").split()).upper()
            terms_of = {}
            for o in p.get("objects") or []:
                if o["kind"] == "terminal" and o.get("strip"):
                    terms_of.setdefault(skey(o["strip"]), []).append({"index": o["index"], "name": o["name"]})
            # the label of a tile: the object's Tag = Code (a Digital Twin property of its rule), else its designation
            # without the location and the "__1158" suffix ("+ARMB01-2-90__1158" in +ARM -> "B01-2-90") -- the full name
            # stays in the tooltip (user request 2026-11-14)
            def short(o, nm=None, not_code=""):
                nm = nm or o["name"]
                if o.get("code_prop") and o.get("code") and nm == o["name"] and o["kind"] != "terminal_strip" \
                        and skey(o["code"]) != skey(not_code):
                    return o["code"]
                t = re.sub(r"__\d+$", "", nm or "")
                tl = o.get("tag_location") or ""
                if tl and t.upper().startswith(tl.upper()) and len(t) > len(tl):
                    t = t[len(tl):].lstrip("-_/ .")
                return t or nm
            # the 3D objects by index -- not the terminal strips deduced from their terminals: such a strip takes the index of
            # its first terminal, and would hide it (its parts were then shown by their raw names, user report 2026-11-27)
            obj_of = {o["index"]: o for o in p.get("objects") or [] if not o.get("deduced")}
            in_strip = set()
            for o in p.get("objects") or []:
                # a terminal strip (grouped pieces, or deduced from its terminals) is shown by its code, with its parts
                # -- also a strip of ONE piece whose code is a property of the twin: "B01-4" made of "+ARMB01-4-173__1194"
                # alone is shown as B01-4 (user report 2026-11-13); a code that is only its tag keeps the object's name
                strip = o["kind"] == "terminal_strip" and o.get("code") and (o.get("members") or o.get("deduced") or o.get("code_prop"))
                parts = []
                if o["kind"] == "terminal_strip":
                    seen = set()
                    for x in (o.get("members") or []) + (o.get("terminals") or []) + terms_of.get(skey(o.get("code")), []):
                        if x["index"] not in seen:
                            seen.add(x["index"])
                            parts.append({"index": x["index"], "name": x["name"], "label": short(obj_of.get(x["index"]) or {"name": x["name"], "kind": "terminal", "tag_location": o.get("tag_location")},
                                                                                                       x["name"], o.get("code") or "")})
                    in_strip.update(x["index"] for x in parts)
                # a core of a cable: shown as its cable ("-W1"), its cores one tile together -- ONE cable of 4 wires, not
                # 4 cables (user report 2026-11-30)
                # ... and a cable route path ("RP3"): its segments one tile together (user request 2026-12-01)
                cab = (o["kind"] == "cable" or o["kind"] == "x_route_paths") and o.get("code")
                if cab and o.get("members"):  # its cores (interpretation: one cable, its cores as members): "-W1 · 1" -> 1
                    parts = [{"index": x["index"], "name": x["name"],
                              "label": x["name"].split(" · ", 1)[1] if " · " in x["name"] else x["name"]} for x in o["members"]]
                m = {"name": o["code"] if strip or cab else o["name"], "index": o["index"], "kind": o["kind"], "domain": o["domain"],
                     "count": len(parts) or None, "label": o["code"] if strip or cab else short(o), "description": o.get("description") or "",
                     "code": o.get("code") or "", "_key": o.get("rec_key") or str(o["index"])}
                if parts:
                    m["parts"] = parts[:1000]
                # "Mounted on" (EtapX Admin, hierarchical location): an object mounted on another one is shown inside it
                # in the tree; mounted on a location, it is in that location (user request 2026-11-16)
                if o.get("mounted_on"):
                    m["mounted_on"], m["mounted_kind"] = o["mounted_on"], o.get("mounted_kind") or ""
                placed = False
                if o.get("function") and o["function"] in codes["plant"]:
                    add("plant", o["function"], {**m, "location": o.get("location") or ""})
                    placed = True
                tl = o.get("tag_location") or ""
                if o.get("mounted_kind") == "location" and o.get("mounted_on") in codes["location"]:
                    tl = o["mounted_on"]  # mounted on that location: it is there, whatever its tag says
                reason = loc_reason(tl)
                if reason is None:
                    add("location", tl, {**m, "function": o.get("function") or ""})
                else:  # reported, under "(not attached)", with the reason -- also under its function if it has one
                    part["none"].append({**m, "model_id": mid, "project_id": pid, "function": o.get("function") or "",
                                         "location": tl, "reason": reason})
            # (the terminals shown inside their terminal strip are left out by the tree itself: model_members)
    return part, parents


def descendants(store, project_id: str, max_depth: int = 8) -> list:
    """The sub-projects of a project, at any depth (EtapX Manage), depth-first:
    [{id, title, type, depth, parent_id}]. Archived ones are left out; cycles are ignored."""
    from . import manage as G

    out, seen = [], {project_id}

    def walk(pid, depth):
        if depth > max_depth:
            return
        for sp in sorted(G.sub_projects(store, pid), key=lambda x: (x["title"] or "").lower()):
            if sp["id"] in seen:
                continue
            seen.add(sp["id"])
            out.append({**sp, "depth": depth, "parent_id": pid})
            walk(sp["id"], depth + 1)

    walk(project_id, 1)
    return out


def list_locations_tree(store, project_id: str) -> dict:
    """What EtapX Model shows for a project: its own functions / locations (list_locations)
    and those of its sub-projects at any depth, merged by code (read here, never written).
    Each entry keeps the counts of its "home" project (the current one when it has the code, else the
    first sub-project that has it) in devices / folios -- the edits and deletions of the warehouse
    only act on the current project -- and adds:
      own: the current project has it; project_id / project_title: its home project;
      projects: [{id, title, devices, folios, declared, own}] every project that has it;
      total_devices / total_folios: summed over those projects; object.model_id: the 3D model
      the object belongs to (each project's own scene).
    The cross lists (a function's locations, a location's functions) are merged (device counts summed).
    Adds sub_projects: [{id, title, type, depth, parent_id, plants, locations, scene}]."""
    base = list_locations(store, project_id)
    title = store.project_title(project_id) if hasattr(store, "project_title") else project_id
    subs = descendants(store, project_id)

    def tag(e, pid, ptitle, own, scene):
        if e.get("object") and scene:
            e["object"] = {**e["object"], "model_id": scene["model"]["id"]}
        e["projects"] = [{"id": pid, "title": ptitle, "devices": e["devices"], "folios": e["folios"],
                          "declared": e["declared"], "own": own}]
        e.update({"own": own, "project_id": pid, "project_title": ptitle,
                  "total_devices": e["devices"], "total_folios": e["folios"]})
        return e

    merged = {"plant": {}, "location": {}}
    for kind, key in (("plant", "plants"), ("location", "locations")):
        for e in base[key]:
            merged[kind][e["code"]] = tag(e, project_id, title, True, base["scene"])
    totals_dev = base["totals"]["devices"]
    unassigned = dict(base["unassigned"])
    sub_rows = []
    for sp in subs:
        try:
            d = list_locations(store, sp["id"])
        except ApiError:
            continue
        sub_rows.append({**sp, "plants": len(d["plants"]), "locations": len(d["locations"]),
                         "devices": d["totals"]["devices"], "scene": d["scene"], "unassigned": d["unassigned"]})
        totals_dev += d["totals"]["devices"]
        for k in unassigned:
            unassigned[k] += d["unassigned"].get(k, 0)
        for kind, key, other in (("plant", "plants", "locations"), ("location", "locations", "plants")):
            for e in d[key]:
                cur = merged[kind].get(e["code"])
                if cur is None:
                    merged[kind][e["code"]] = tag(e, sp["id"], sp["title"], False, d["scene"])
                    continue
                cur["projects"].append({"id": sp["id"], "title": sp["title"], "devices": e["devices"],
                                        "folios": e["folios"], "declared": e["declared"], "own": False})
                cur["total_devices"] += e["devices"]
                cur["total_folios"] += e["folios"]
                cur["sources"] = [s for s in SOURCES if s in set(cur.get("sources") or []) | set(e.get("sources") or [])]
                for fld in ("label", "description"):
                    if not cur.get(fld) and e.get(fld):
                        cur[fld] = e[fld]
                if not cur.get("object") and e.get("object") and d["scene"]:
                    cur["object"] = {**e["object"], "model_id": d["scene"]["model"]["id"]}
                cross = {x["code"]: dict(x) for x in cur[other]}
                for x in e[other]:
                    if x["code"] in cross:
                        cross[x["code"]]["devices"] += x["devices"]
                        if x["devices"]:
                            cross[x["code"]].pop("planned", None)
                    else:
                        cross[x["code"]] = dict(x)
                cur[other] = sorted(cross.values(), key=lambda x: x["code"].lower())
    plants = sorted(merged["plant"].values(), key=lambda e: e["code"].lower())
    locs = sorted(merged["location"].values(), key=lambda e: e["code"].lower())
    own_row = {"id": project_id, "title": title, "depth": 0, "plants": len(base["plants"]), "locations": len(base["locations"]),
               "devices": base["totals"]["devices"], "scene": base["scene"], "unassigned": base["unassigned"]}
    return {**base, "plants": plants, "locations": locs, "unassigned": unassigned, "sub_projects": sub_rows,
            "project_summary": own_row,
            "totals": {"plants": len(plants), "locations": len(locs), "devices": totals_dev,
                       "own_plants": len(base["plants"]), "own_locations": len(base["locations"])}}


def _usage(store, project_id: str, kind: str, code: str) -> int:
    usage = tables.function_location_usage(store.load_project(project_id))
    return sum(n for (pp, ll), n in usage.items() if (pp if kind == "plant" else ll) == code)


def _folio_use(store, project_id: str, kind: str, code: str) -> int:
    """Folios whose title block carries the code (they count as "in use" even when empty)."""
    key = "plant" if kind == "plant" else "locmach"
    return sum(1 for d in store.load_project(project_id).diagrams if d.attrs.get(key, "") == code)


def _cascade(pipeline, project_id: str, params: dict, intent: str, actor: Optional[dict] = None) -> dict:
    """Runs rename_function_location through the pipeline; a change held for
    approval (bulk) is committed: the person confirmed it in the UI."""
    r = pipeline.execute(project_id, "rename_function_location", params, actor=actor or ACTOR, intent_text=intent)
    if not r.get("ok"):
        raise ApiError((r.get("errors") or [{}])[0].get("code", E.VALIDATION_ERROR),
                       (r.get("errors") or [{}])[0].get("message", "change refused"))
    if r.get("status") == "pending_approval":
        if r.get("errors"):  # DRC errors introduced by the change: never forced from here
            raise ApiError(E.DRC_BLOCKING, "; ".join(e.get("message", "") for e in r["errors"]) or "DRC errors")
        c = pipeline.commit_change(project_id, r["command_id"])
        if not c.get("ok"):
            raise ApiError((c.get("errors") or [{}])[0].get("code", E.VALIDATION_ERROR),
                           (c.get("errors") or [{}])[0].get("message", "commit refused"))
        r = {**r, "status": "committed", "revision_id": c.get("revision_id")}
    return {"command_id": r.get("command_id"), "revision_id": r.get("revision_id"), "status": r.get("status"),
            "devices": len((r.get("data") or {}).get("devices") or []), "folios": len((r.get("data") or {}).get("folios") or [])}


def _rename_params(kind, old, new):
    p = {"kind": kind, "old": old, "new": new}
    if kind == "location":
        p["all_plants"] = True  # a location is the same place whatever the function of its devices
    return p


def _need_confirm(n_dev: int, n_fol: int):
    raise ApiError(E.APPROVAL_REQUIRED, f"confirm: {n_dev} element(s) and {n_fol} folio(s) will be changed")


def _sym(kind):
    return "=" if kind == "plant" else "+"


def create(store, project_id: str, body: dict) -> dict:
    kind = _kind(body.get("kind"))
    code = _code(body.get("code"))
    if store.get_fl_node(project_id, kind, "", code):
        raise ApiError(E.STRUCTURAL_CONFLICT, f"already exists: {code}")
    return store.insert_fl_node(project_id, kind, {
        "plant": "", "code": code, "label": _text(body.get("label"), 200),
        "description": _text(body.get("description")), "model_id": body.get("model_id") or None,
        "source": body.get("source") if body.get("source") in ("manual", "assistant") else "manual"})


def _node_or_declare(store, project_id, kind, code) -> dict:
    nd = store.get_fl_node(project_id, kind, "", code)
    if nd is None:
        nd = store.insert_fl_node(project_id, kind, {"plant": "", "code": code})
    return nd


def update(store, pipeline, project_id: str, body: dict, actor: Optional[dict] = None) -> dict:
    """body: {kind, code (current key), changes: {code?, label?, description?, scene_node? (name of
    the object of the project scene, "" = found automatically), model_id? (another 3D model, API
    only; null = the project's), reference_id? (a function: reference function of the catalogue,
    taken as is; "" = specific to the project)}, confirm?, lang?}."""
    if "reference_id" in (body.get("changes") or {}) and body["changes"]["reference_id"]:
        from . import function_catalog as FC

        if not FC.get(body["changes"]["reference_id"]):  # NOT_FOUND before anything changes
            raise ApiError(E.NOT_FOUND, f"no such reference function: {body['changes']['reference_id']}")
    kind = _kind(body.get("kind"))
    code = _code(body.get("code"))
    ch = body.get("changes") or {}
    if not isinstance(ch, dict):
        raise ApiError(E.VALIDATION_ERROR, "changes must be an object")
    new_code = _code(ch["code"]) if "code" in ch else code
    if "model_id" in ch and ch["model_id"]:
        store.get_insight_model(ch["model_id"])  # NOT_FOUND before anything changes
    change = None
    if new_code != code:
        if store.get_fl_node(project_id, kind, "", new_code) or _usage(store, project_id, kind, new_code) \
                or _folio_use(store, project_id, kind, new_code):
            raise ApiError(E.STRUCTURAL_CONFLICT, f"already exists: {new_code} (delete with reassignment to merge)")
        n_dev, n_fol = _usage(store, project_id, kind, code), _folio_use(store, project_id, kind, code)
        if n_dev or n_fol:
            if not body.get("confirm"):
                _need_confirm(n_dev, n_fol)
            change = _cascade(pipeline, project_id, _rename_params(kind, code, new_code),
                              f"EtapX Model: {_sym(kind)}{code} -> {new_code}", actor)
    nd = _node_or_declare(store, project_id, kind, code)
    fields = {k: _text(ch[k], 200 if k == "label" else 2000) for k in ("label", "description") if k in ch}
    if "model_id" in ch:
        fields["model_id"] = ch["model_id"] or None
    if "scene_node" in ch:
        fields["scene_node"] = _text(ch["scene_node"], 300)
    if new_code != code:
        fields["code"] = new_code
    node = store.update_fl_node(nd["id"], fields)
    if "reference_id" in ch:  # a function: one of the reference functions of the catalogue, or none
        if kind != "plant":
            raise ApiError(E.VALIDATION_ERROR, "reference_id: only a function (=) has a reference function")
        node = SI.choose_reference(store, project_id, node["code"], str(ch["reference_id"] or ""), body.get("lang") or "fr")
    return {"node": node, "change": change}


def delete(store, pipeline, project_id: str, body: dict, actor: Optional[dict] = None) -> dict:
    """body: {kind, code, reassign_to?: {code}, confirm?}. A function / location in use needs
    reassign_to (another one of the same kind); its record is then merged into the target."""
    kind = _kind(body.get("kind"))
    code = _code(body.get("code"))
    nd = store.get_fl_node(project_id, kind, "", code)
    n_dev, n_fol = _usage(store, project_id, kind, code), _folio_use(store, project_id, kind, code)
    target = body.get("reassign_to")
    if n_dev or n_fol:
        if not isinstance(target, dict) or not str(target.get("code") or "").strip():
            raise ApiError(E.STRUCTURAL_CONFLICT, f"in use by {n_dev} element(s) and {n_fol} folio(s): reassign them first")
        t_code = _code(target["code"])
        if t_code == code:
            raise ApiError(E.VALIDATION_ERROR, "cannot reassign to itself")
        if not body.get("confirm"):
            _need_confirm(n_dev, n_fol)
        change = _cascade(pipeline, project_id, _rename_params(kind, code, t_code),
                          f"EtapX Model: delete {_sym(kind)}{code}, reassigned to {t_code}", actor)
        if nd:
            store.merge_fl_node(nd, "", t_code)
        return {"deleted": True, "change": change}
    if nd is None:
        raise ApiError(E.NOT_FOUND, f"no such {'function' if kind == 'plant' else 'location'}: {code}")
    store.delete_fl_node(nd["id"])
    return {"deleted": True, "change": None}


def delete_many(store, pipeline, project_id: str, body: dict, actor: Optional[dict] = None) -> dict:
    """Deletes a selection of functions and locations.
    body: {items: [{kind, code}], reassign_to?: {plant?: code, location?: code}, keep_used?, confirm?}.
    - an item that no device / folio uses is deleted with its record;
    - an item in use is reassigned to reassign_to[kind] (an existing code of the same aspect, outside
      the selection) through the pipeline (one revision per code, undoable) -- or, with keep_used and
      no target for its aspect, kept as is. Without either: STRUCTURAL_CONFLICT naming the items in use.
    Everything is checked before anything changes; a reassignment needs confirm (APPROVAL_REQUIRED).
    Returns {deleted: [{kind, code}], kept: [{kind, code, devices, folios}], changes: [...]}."""
    items = body.get("items")
    if not isinstance(items, list) or not items:
        raise ApiError(E.VALIDATION_ERROR, "items must be a non-empty list of {kind, code}")
    if len(items) > 1000:
        raise ApiError(E.VALIDATION_ERROR, "at most 1000 items at once")
    targets = body.get("reassign_to") or {}
    if not isinstance(targets, dict):
        raise ApiError(E.VALIDATION_ERROR, "reassign_to must be {plant?: code, location?: code}")
    d = list_locations(store, project_id)
    known = {("plant", p["code"]): p for p in d["plants"]}
    known.update({("location", l["code"]): l for l in d["locations"]})
    sel, seen = [], set()
    for i, it in enumerate(items, 1):
        if not isinstance(it, dict):
            raise ApiError(E.VALIDATION_ERROR, f"item {i}: {{kind, code}} expected")
        key = (_kind(it.get("kind")), _code(it.get("code")))
        if key in seen:
            continue
        if key not in known:
            raise ApiError(E.NOT_FOUND, f"no such {'function' if key[0] == 'plant' else 'location'}: {key[1]}")
        seen.add(key)
        sel.append(key)
    used = [k for k in sel if known[k]["devices"] or known[k]["folios"]]
    keep = bool(body.get("keep_used"))
    tgt = {}
    for kind in KINDS:
        mine = [k for k in used if k[0] == kind]
        t = str(targets.get(kind) or "").strip()
        if not mine or (keep and not t):  # kept: keep_used and no target for this aspect
            continue
        if not t:
            raise ApiError(E.STRUCTURAL_CONFLICT, f"in use: {', '.join(c for _, c in mine)} -- give reassign_to.{kind} or keep_used")
        if (kind, t) not in known or (kind, t) in seen:
            raise ApiError(E.VALIDATION_ERROR, f"reassign_to.{kind} must be an existing code outside the selection: {t}")
        tgt[kind] = t
    moved = [k for k in used if k[0] in tgt]
    if moved and not body.get("confirm"):
        _need_confirm(sum(known[k]["devices"] for k in moved), sum(known[k]["folios"] for k in moved))
    deleted, kept, changes = [], [], []
    for kind, code in sel:
        e = known[(kind, code)]
        if (kind, code) in used:
            if kind not in tgt:
                kept.append({"kind": kind, "code": code, "devices": e["devices"], "folios": e["folios"]})
                continue
            r = delete(store, pipeline, project_id, {"kind": kind, "code": code, "reassign_to": {"code": tgt[kind]},
                                                     "confirm": True}, actor)
            changes.append({"kind": kind, "code": code, "to": tgt[kind], **(r.get("change") or {})})
        else:
            nd = store.get_fl_node(project_id, kind, "", code)
            if nd:
                store.delete_fl_node(nd["id"])
        deleted.append({"kind": kind, "code": code})
    return {"deleted": deleted, "kept": kept, "changes": changes}


# ---- a 3D model reset (user request 2026-12-05) ----------------------------------------------------------
def ensure_model_unlocked(store, model_id: str) -> None:
    """A model in a locked state of its lifecycle (released, approved...) is not modifiable: no reset, no
    synchronisation, no deletion -- demote it first."""
    from . import lifecycle as LC

    if LC.is_locked(store, f"model:{model_id}"):
        raise ApiError(E.STRUCTURAL_CONFLICT, "maquette verrouillée par son état de cycle de vie (release) : "
                                              "rétrogradez-la pour la réinitialiser, la synchroniser ou la supprimer")


def reset_model(store, model_id: str, sync: bool = False) -> dict:
    """The model as if no rule had been applied to it: the classes validated on its objects ("By rules" / "Identify"),
    the codes chosen in earlier identifications, the functions / locations created from the 3D scene (those a device
    or a folio uses are kept, reported) -- and, with sync, the data its synchronisations gave its objects.
    -> {objects, deleted: [{kind, code}], kept: [{kind, code, devices, folios}], aliases, syncs}."""
    from . import raw_sync as RS

    m = store.get_insight_model(model_id)  # 404 first
    ensure_model_unlocked(store, model_id)
    out = {"objects": 0, "deleted": [], "kept": [], "aliases": 0, "syncs": 0}
    pid = m.get("project_id")
    sc = project_scene(store, pid) if pid else None
    if pid and sc and sc["model"]["id"] == model_id and sc["owner_project_id"] == pid:  # the project's own scene
        raw = json.loads(store.get_library_meta(SI._objects_key(pid)) or "{}")
        if raw.get("model_id") == model_id or not raw.get("model_id"):
            out["objects"] = len(raw.get("objects") or {})
            # "reset": unclassified until "By rules" validates objects again (scene_identify.apply writes a new record)
            store.set_library_meta(SI._objects_key(pid), json.dumps({"model_id": model_id, "objects": {}, "reset": True}))
        store.set_library_meta(SI._analysed_key(pid), "{}")  # not interpreted since: the conformity report is empty
        store.set_library_meta(_attach_key(pid), "{}")  # nothing validated, nothing attached
        al = json.loads(store.get_library_meta(SI._aliases_key(pid)) or "{}")
        out["aliases"] = sum(len(v or {}) for v in al.values() if isinstance(v, dict))
        if out["aliases"]:
            store.set_library_meta(SI._aliases_key(pid), "{}")
        with store._lock:
            rows = store.conn.execute("SELECT kind, code FROM fl_nodes WHERE project_id=? AND source='scene3d'", (pid,)).fetchall()
        if rows:
            r = delete_many(store, None, pid, {"items": [{"kind": k, "code": c} for k, c in rows], "keep_used": True})
            out["deleted"], out["kept"] = r["deleted"], r["kept"]
    if sync:
        RS.ensure_schema(store.conn)
        with store._lock:
            srcs = [r[0] for r in store.conn.execute("SELECT source_id FROM model_syncs WHERE model_id=?", (model_id,)).fetchall()]
            if not srcs and store.conn.execute("SELECT 1 FROM model_enrichment WHERE model_id=? LIMIT 1", (model_id,)).fetchone():
                srcs = [r[0] for r in store.conn.execute("SELECT DISTINCT source_id FROM model_enrichment WHERE model_id=?", (model_id,)).fetchall()]
        for s in srcs:
            RS.remove(store, model_id, s, update_model=False)
        out["syncs"] = len(srcs)
    _MEMBERS_CACHE.pop(pid, None)
    from . import model as MD

    upd = MD.after_mockup_change(store, model_id, "reset")  # its objects leave the model ("Mise à jour du modèle")
    if upd:
        out["model"] = upd
    return out


def reset_hierarchy(store, project_id: str, sync: bool = False) -> dict:
    """The whole model reset, from the highest-level project only (the model belongs to it, model.py): every 3D
    mock-up of every project of the hierarchy reset as reset_model does (its own scene, the functions / locations
    created from it -- those in use kept --, the codes chosen; with sync its synchronisations). All or nothing: a
    mock-up locked by its lifecycle refuses the whole reset (none is reset).
    -> {projects, models: [{model_id, name, project_id, project_title, ...reset_model}], totals}."""
    from . import model as MD

    with store._lock:
        root, members = MD.hierarchy(store.conn, project_id)
        if root != project_id:
            raise ApiError(E.VALIDATION_ERROR, "la réinitialisation de tout le modèle se fait depuis le projet de plus haut niveau")
        marks = ",".join("?" * len(members))
        rows = store.conn.execute(
            f"SELECT m.id, m.name, m.project_id, p.title FROM insight_models m JOIN projects p ON p.id=m.project_id "
            f"WHERE m.project_id IN ({marks}) ORDER BY p.title COLLATE NOCASE, m.name COLLATE NOCASE", members).fetchall()
    for r in rows:  # locked first: nothing reset if one of them cannot be
        ensure_model_unlocked(store, r[0])
    out = {"projects": len(members), "models": [], "totals": {"objects": 0, "deleted": 0, "kept": 0, "aliases": 0, "syncs": 0}}
    for mid, name, pid, title in rows:
        r = reset_model(store, mid, sync)
        out["models"].append({"model_id": mid, "name": name, "project_id": pid, "project_title": title, **r})
        for k in ("objects", "aliases", "syncs"):
            out["totals"][k] += r[k]
        out["totals"]["deleted"] += len(r["deleted"])
        out["totals"]["kept"] += len(r["kept"])
    return out


# ---- AI assistant: a proposal of changes, applied only by the person -----------------------------
AI_OPS = ("create", "update", "delete", "identify")


def compact(store, project_id: str) -> dict:
    """get_locations for the assistant: both lists without the scene objects (only the matched one)."""
    d = list_locations(store, project_id)
    keep = ("code", "label", "description", "declared", "devices", "folios")
    obj = lambda e: e["object"]["name"] if e.get("object") else None  # noqa: E731
    return {"functions": [{**{k: p[k] for k in keep}, "scene_object": obj(p), "origin": p.get("origin") or "",
                           "reference_id": p.get("reference_id") or "",
                           "candidates": [c["id"] for c in ((p.get("proposal") or {}).get("candidates") or [])],
                           "locations": [f"{x['code']} ({x['devices']})" for x in p["locations"]]} for p in d["plants"]],
            "locations": [{**{k: l[k] for k in keep}, "scene_object": obj(l),
                           "functions": [f"{x['code']} ({x['devices']})" for x in l["plants"]]} for l in d["locations"]],
            "unassigned": d["unassigned"], "scene": d["scene"],
            "scene_objects": [o["name"] for o in d["scene_objects"][:300]], "totals": d["totals"],
            # read only: the sub-projects' own functions / locations (changes are made in each sub-project)
            "sub_projects": [{"project": sp["title"], "project_id": sp["id"],
                              "functions": [p["code"] for p in sd["plants"]][:200],
                              "locations": [l["code"] for l in sd["locations"]][:200]}
                             for sp, sd in _sub_lists(store, project_id)]}


def _sub_lists(store, project_id):
    for sp in descendants(store, project_id):
        try:
            yield sp, list_locations(store, sp["id"])
        except ApiError:
            continue


def _lbl(kind, code, en):
    """'the function =A1' / 'la fonction =A1', 'the location +CAB1' / 'la localisation +CAB1'."""
    if kind == "plant":
        return f"{'the function' if en else 'la fonction'} {code}"
    return f"{'the location' if en else 'la localisation'} {code}"


def validate_actions(store, project_id: str, actions) -> list:
    """Checks a proposal of the assistant against the current data, without changing anything.
    Returns one {fr, en} note per action; raises ApiError on the first invalid action."""
    if not isinstance(actions, list) or not actions:
        raise ApiError(E.VALIDATION_ERROR, "actions must be a non-empty list")
    d = list_locations(store, project_id)
    used = {("plant", p["code"]): (p["devices"], p["folios"]) for p in d["plants"]}
    used.update({("location", l["code"]): (l["devices"], l["folios"]) for l in d["locations"]})
    known = set(used)
    notes = []
    for i, a in enumerate(actions, 1):
        if not isinstance(a, dict) or a.get("op") not in AI_OPS:
            raise ApiError(E.VALIDATION_ERROR, f"action {i}: op must be one of {', '.join(AI_OPS)}")
        if a["op"] == "identify":  # functions / locations identified from the 3D scene (scene_identify)
            prop = SI.identify(store, project_id, a.get("lang") or "fr")
            by_key = {it["key"]: it for it in prop["items"]}
            keys = a.get("keys")
            keys = [k for k, it in by_key.items() if it["status"] == "new"] if keys is None else keys
            if not isinstance(keys, list) or not keys:
                raise ApiError(E.VALIDATION_ERROR, f"action {i}: keys must be a non-empty list of item keys")
            keys = list(keys)
            for k in list(keys):  # the location of a chosen function comes with it when it is new (SI.apply)
                f = by_key.get(k) or {}
                lk = next((x["key"] for x in prop["items"] if f.get("kind") == "plant" and x["kind"] == "location"
                           and x["code"] == f.get("location") and x["status"] == "new"), None)
                if lk and lk not in keys:
                    keys.insert(0, lk)
            for k in keys:
                it = by_key.get(k)
                if it is None:
                    raise ApiError(E.NOT_FOUND, f"action {i}: {k} is not in the proposal of the 3D scene")
                obj = (it.get("object") or {}).get("name")
                if it["kind"] == "location":
                    fr_, en_ = "", ""
                else:
                    fr_ = " — fonction de référence" if it["origin"] == "reference" else " — spécifique au projet"
                    en_ = " — reference function" if it["origin"] == "reference" else " — project-specific"
                verb_fr, verb_en = ("Créer", "Create") if it["status"] == "new" else ("Compléter", "Complete")
                notes.append({"fr": f"{verb_fr} {_lbl(it['kind'], it['code'], False)} « {it['label']} »{fr_}"
                                    + (f", objet 3D « {obj} »" if obj else "")
                                    + (f", localisation {it['location']}" if it.get("location") else ""),
                              "en": f"{verb_en} {_lbl(it['kind'], it['code'], True)} “{it.get('label_en') or it['label']}”{en_}"
                                    + (f", 3D object “{obj}”" if obj else "")
                                    + (f", location {it['location']}" if it.get("location") else "")})
                known.add((it["kind"], it["code"]))
            continue
        kind = _kind(a.get("kind"))
        code = _code(a.get("code"))
        key = (kind, code)
        what_fr, what_en = _lbl(kind, code, False), _lbl(kind, code, True)
        noun = "function" if kind == "plant" else "location"
        if a["op"] == "create":
            if key in known:
                raise ApiError(E.STRUCTURAL_CONFLICT, f"action {i}: {noun} {code} already exists")
            known.add(key)
            lab = _text(a.get("label"), 200)
            notes.append({"fr": f"Créer {what_fr}" + (f" « {lab} »" if lab else ""),
                          "en": f"Create {what_en}" + (f" “{lab}”" if lab else "")})
            continue
        if key not in known:
            raise ApiError(E.NOT_FOUND, f"action {i}: no such {noun} {code}")
        n_dev, n_fol = used.get(key, (0, 0))
        if a["op"] == "update":
            ch = a.get("changes") or {}
            if not isinstance(ch, dict) or not ch:
                raise ApiError(E.VALIDATION_ERROR, f"action {i}: changes required")
            unknown = set(ch) - {"code", "label", "description", "scene_node"}
            if unknown:
                raise ApiError(E.VALIDATION_ERROR, f"action {i}: unknown change(s) {sorted(unknown)}")
            parts_fr, parts_en = [], []
            new_code = _code(ch["code"]) if "code" in ch else code
            if new_code != code:
                if (kind, new_code) in known:
                    raise ApiError(E.STRUCTURAL_CONFLICT, f"action {i}: {new_code} already exists (delete with reassignment to merge)")
                known.discard(key); known.add((kind, new_code))
                parts_fr.append(f"renommer en {new_code}"); parts_en.append(f"rename to {new_code}")
                if n_dev or n_fol:
                    parts_fr.append(f"{n_dev} appareil(s) et {n_fol} folio(s) mis à jour")
                    parts_en.append(f"{n_dev} device(s) and {n_fol} folio(s) updated")
            for k, fr_, en_ in (("label", "libellé", "label"), ("description", "description", "description"),
                                ("scene_node", "objet 3D", "3D object")):
                if k in ch:
                    parts_fr.append(f"{fr_} : « {_text(ch[k], 80)} »"); parts_en.append(f"{en_}: “{_text(ch[k], 80)}”")
            notes.append({"fr": f"Modifier {what_fr} : " + ", ".join(parts_fr),
                          "en": f"Edit {what_en}: " + ", ".join(parts_en)})
            continue
        tgt = a.get("reassign_to")
        if n_dev or n_fol:
            if not isinstance(tgt, dict) or not str(tgt.get("code") or "").strip():
                raise ApiError(E.STRUCTURAL_CONFLICT,
                               f"action {i}: {noun} {code} is used by {n_dev} device(s) and {n_fol} folio(s): give reassign_to")
            t_code = _code(tgt["code"])
            if (kind, t_code) not in known or t_code == code:
                raise ApiError(E.NOT_FOUND, f"action {i}: reassign_to must be another existing {noun}")
            notes.append({"fr": f"Supprimer {what_fr} et réaffecter ses {n_dev} appareil(s) et {n_fol} folio(s) à {t_code}",
                          "en": f"Delete {what_en}, reassigning its {n_dev} device(s) and {n_fol} folio(s) to {t_code}"})
        else:
            notes.append({"fr": f"Supprimer {what_fr}", "en": f"Delete {what_en}"})
        known.discard(key)
    return notes


def apply_actions(store, pipeline, project_id: str, actions, actor: Optional[dict] = None) -> list:
    """Applies an assistant proposal the person approved (in order; the changes already
    applied stay if a later one fails, and the error says which)."""
    validate_actions(store, project_id, actions)
    done = []
    for i, a in enumerate(actions, 1):
        try:
            if a["op"] == "identify":
                r = SI.apply(store, project_id, {"keys": a.get("keys"), "codes": a.get("codes") or {}, "lang": a.get("lang")})
                done.append(f"identify {len(r['created'])} created, {len(r['updated'])} completed")
                continue
            base = {"kind": a["kind"], "code": a["code"]}
            if a["op"] == "create":
                create(store, project_id, {**base, "label": a.get("label"), "description": a.get("description"), "source": "assistant"})
            elif a["op"] == "update":
                update(store, pipeline, project_id, {**base, "changes": a.get("changes") or {}, "confirm": True}, actor)
            else:
                delete(store, pipeline, project_id, {**base, "reassign_to": a.get("reassign_to"), "confirm": True}, actor)
        except ApiError as exc:
            raise ApiError(exc.code, f"action {i} ({a['op']} {a.get('code', '')}): {exc.message}"
                           + (f" -- {len(done)} earlier action(s) applied" if done else ""))
        done.append(f"{a['op']} {a['code']}")
    return done
