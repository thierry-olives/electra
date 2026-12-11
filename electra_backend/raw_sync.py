"""Synchronisation of the raw data of a project (EtapX 3DInsight).

A 3D model (a GLB, raw 3D data of EtapX Manage) is enriched with the data of another raw file of the same
project. First source: SEE Electrical 3D data (.s3d, JSON) -- the same panel as the GLB exported by SEE:

* equipment: the GLB node's ``extras.Id`` is the S3D device's ``name`` (its InternalID) -> its tag, type, the
  object it is mounted on, its terminals, its attributes;
* wires and cables: the GLB draws them as coloured lines without any identifier; the S3D gives each conductor
  (harness branch) its path (segments), From / To, colour, gauge, length, pathways. They are matched on their
  path: the S3D frame (Z up, mm) is turned into the GLB's (Y up, mm or m) -- detected --, each conductor goes to the
  wire whose line is closest (one-to-one), the colours are checked for consistency.

Nothing is written into the GLB (kept once, as imported, in EtapX Manage): the enrichment is stored apart
(model_enrichment), per model, source file and node; it goes when the source file or the model is deleted.
"""
from __future__ import annotations

import json
import math
import re
import struct
import time

from . import errors as E
from . import insight3d as I
from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS model_enrichment (
    model_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    node INTEGER NOT NULL,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    data_json TEXT NOT NULL,
    PRIMARY KEY (model_id, source_id, node)
);
CREATE TABLE IF NOT EXISTS model_syncs (
    model_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    options_json TEXT NOT NULL,
    stats_json TEXT NOT NULL,
    applied_at REAL NOT NULL,
    PRIMARY KEY (model_id, source_id)
);
"""
WHAT = ("devices", "wires")
# "complete": the objects of the model the S3D does not describe created anyway, with their own data read on the GLB (SEE puts
# it on each object) -- an explicit choice, off by default; MODEL_SOURCE: no S3D at all, the model is its own source
# (user decision 2026-12-01: the S3D stays the reference, a completion is marked as such, the rules stay the same)
OPTIONS = ("complete",)
MODEL_SOURCE = "model"
MAX_WIRE_POINTS = 96  # points per GLB wire for the matching, evenly spaced along its segments
MAX_LINE_VERTICES = 20000  # a line primitive bigger than that (not a wire: an edge set): sampled


def ensure_schema(conn) -> None:
    """The tables, once per database: executescript commits any transaction under way (the connection is shared),
    so it only runs when they are missing."""
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='model_syncs'").fetchone() is None:
        conn.executescript(SCHEMA)


def _bad(msg: str):
    raise ApiError(E.VALIDATION_ERROR, msg)


# ---- the source: SEE Electrical 3D data (.s3d) -------------------------------------------------------
def _attr_name(raw: str) -> str:
    """"$Manufacturer$Component Data#Manufacturer" -> "Manufacturer"; "[$Tag]" -> "Tag"."""
    s = str(raw or "")
    if "#" in s:
        s = s.rsplit("#", 1)[1]
    return s.strip("[]$ ") or str(raw)


def _attr_id(raw: str) -> str:
    """"$AssemblyId$Component Data#Assembly Group Name" -> "AssemblyId" (the internal name, a word), else ""."""
    s = str(raw or "")
    if s.startswith("$") and s.count("$") >= 2:
        k = s[1:].split("$", 1)[0]
        if k.isidentifier():
            return k
    return ""


def _attrs(lst) -> dict:
    """The attributes by their label ("Assembly Group Name") and by their internal name when it differs ("AssemblyId")."""
    out = {}
    for a in lst or []:
        if isinstance(a, dict) and a.get("name") is not None:
            v = a.get("value")
            if v is None or not str(v).strip():
                continue
            for k in (_attr_name(a["name"]), _attr_id(a["name"])):
                if k and k not in out:
                    out[k] = str(v).strip()
    return out


def parse_s3d(data: bytes) -> dict:
    try:
        d = json.loads(bytes(data).decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        _bad("fichier .s3d illisible (JSON attendu)")
    if not isinstance(d, dict) or not isinstance(d.get("Devices"), list):
        _bad("fichier .s3d sans équipements (Devices)")
    types = {t.get("id"): t for t in d.get("DeviceTypes") or [] if isinstance(t, dict)}
    devices = []
    for dv in d["Devices"]:
        if not isinstance(dv, dict):
            continue
        t = types.get(dv.get("deviceType")) or {}
        devices.append({"name": str(dv.get("name") or ""), "label": str(dv.get("label") or ""), "parent": str(dv.get("Parent") or "0"),
                        "type": str(t.get("label") or "").lstrip("$"), "attrs": _attrs(dv.get("attributes")),
                        "terminals": [{"label": str(x.get("label") or x.get("name") or ""), "id": str(x.get("name") or ""),
                                       "attrs": _attrs(x.get("attributes"))} for x in dv.get("Extremities") or [] if isinstance(x, dict)]})
    branches, cables = [], []
    htypes = {t.get("id"): str(t.get("name") or "") for t in d.get("HarnessTypes") or [] if isinstance(t, dict)}
    for hz in d.get("Harnesses") or []:
        if not isinstance(hz, dict):
            continue
        # a cable (harness type "See3DPanelCable"): its branches are its cores; its own data (part number…) kept with them
        htype = htypes.get(hz.get("harnessType"), "")
        hattrs = _attrs(hz.get("attributes"))
        if htype.lower().endswith("cable"):  # the cable itself (its sheath, a line of the GLB with the same identifier)
            cables.append({"label": str(hz.get("name") or ""), "harness_label": str(hz.get("label") or ""), "id": str(hattrs.get("InternalID") or ""),
                           "attrs": hattrs, "cores": [str(b.get("label") or "") for b in hz.get("Branches") or [] if isinstance(b, dict)]})
        for b in hz.get("Branches") or []:
            segs = [s for s in b.get("Segments") or [] if isinstance(s, dict)]
            if not segs:
                continue
            pts = [(float(s["X1"]), float(s["Y1"]), float(s["Z1"])) for s in segs if "X1" in s]
            last = segs[-1]
            if "X2" in last:
                pts.append((float(last["X2"]), float(last["Y2"]), float(last["Z2"])))
            branches.append({"label": str(b.get("label") or ""), "id": str(b.get("name") or ""), "harness": str(hz.get("name") or ""),
                             "harness_label": str(hz.get("label") or ""), "harness_type": htype, "harness_attrs": hattrs,
                             "attrs": _attrs(b.get("attributes")), "points": _densify(pts)})
    return {"version": d.get("Version"), "devices": devices, "branches": branches, "cables": cables}


def _along(segs, n):
    """About n points evenly spaced along a set of segments (both ends of each segment kept)."""
    lens = [math.dist(a, b) for a, b in segs]
    total = sum(lens)
    if not segs:
        return []
    if total <= 0:
        return [segs[0][0]]
    out = []
    for (a, b), L in zip(segs, lens):
        k = max(1, round(n * L / total))
        out.extend(tuple(a[j] + (b[j] - a[j]) * s / k for j in range(3)) for s in range(k + 1))
    return out


def _densify(pts, n_max=64):
    """Points along a polyline, about evenly spaced (the S3D gives the corners only)."""
    if len(pts) < 2:
        return list(pts)
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg) or 1.0
    out = []
    for i, L in enumerate(seg):
        k = max(1, round(n_max * L / total))
        a, b = pts[i], pts[i + 1]
        out.extend(tuple(a[j] + (b[j] - a[j]) * s / k for j in range(3)) for s in range(k))
    out.append(pts[-1])
    return out


# ---- the model: its devices (extras.Id) and its wires (line-only objects), in world space --------------
_CT = {5126: ("<f", 4), 5121: ("<B", 1), 5123: ("<H", 2), 5125: ("<I", 4), 5120: ("<b", 1), 5122: ("<h", 2)}
_NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def _read(doc, binary, ai, limit=None):
    a = (doc.get("accessors") or [])[ai]
    if a.get("bufferView") is None:
        return []
    bv = doc["bufferViews"][a["bufferView"]]
    fmt, size = _CT.get(a.get("componentType"), ("<f", 4))
    n = _NC.get(a.get("type"), 1)
    stride = bv.get("byteStride") or n * size
    base = (bv.get("byteOffset") or 0) + (a.get("byteOffset") or 0)
    norm = I.NORM.get(a.get("componentType")) if a.get("normalized") else None
    count = a.get("count", 0)
    if not limit or count <= limit:
        idx = range(count)
    elif limit == 1:
        idx = [0]
    else:  # evenly picked
        idx = [round(k * (count - 1) / (limit - 1)) for k in range(limit)]
    out = []
    for k in idx:
        v = struct.unpack_from("<" + fmt[1] * n, binary, base + k * stride)
        out.append(tuple(x / norm for x in v) if norm else v)
    return out


def read_model(data: bytes) -> dict:
    doc, binary = I.read_glb(data)
    nodes, meshes = doc.get("nodes") or [], doc.get("meshes") or []
    scenes = doc.get("scenes") or []
    roots = list((scenes[doc.get("scene", 0)] if scenes else {}).get("nodes") or [])
    if not roots:
        kids = {c for n in nodes for c in (n.get("children") or [])}
        roots = [i for i in range(len(nodes)) if i not in kids]
    world, stack, seen = {}, [(r, I._ident()) for r in roots], set()
    while stack:
        i, pm = stack.pop()
        if i in seen or not (0 <= i < len(nodes)):
            continue
        seen.add(i)
        world[i] = I._mul(pm, I._local(nodes[i]))
        stack.extend((c, world[i]) for c in nodes[i].get("children") or [])
    devices, wires, see_dev, routes = {}, [], {}, []
    # a route path exported as a group: a node "ComponentType: $RoutePath" whose children are bare lines (user report
    # 2026-12-04: "Simple example Digital Twin", one path shown under its GUID, its 6 segments taken as wires)
    in_group = {}
    for g, n in enumerate(nodes):
        if isinstance(n.get("extras"), dict) and n["extras"].get("ComponentType") == ROUTE_GROUP_TYPE:
            todo = list(n.get("children") or [])
            while todo:
                c = todo.pop()
                if 0 <= c < len(nodes) and c not in in_group:
                    in_group[c] = g
                    todo.extend(nodes[c].get("children") or [])
    for i, n in enumerate(nodes):
        ex = n.get("extras") if isinstance(n.get("extras"), dict) else {}
        if ex.get("Id") not in (None, "") and i in world:
            devices.setdefault(str(ex["Id"]), i)
            if ex.get("type") == "SeeDbEquipment":
                see_dev[i] = ex
        mi = n.get("mesh")
        if not isinstance(mi, int) or not (0 <= mi < len(meshes)) or i not in world:
            continue
        prims = meshes[mi].get("primitives") or []
        mex0 = meshes[mi].get("extras") if isinstance(meshes[mi].get("extras"), dict) else {}
        if mex0.get("type") == "SeeDbWire":
            # a SEE wire drawn as a tube (triangles) -- its data on the mesh (From / To, colour, section…): a wire whatever its
            # shape (user report 2026-12-01: KSU POWER PLANT, 229 wires of the GLB, none found)
            pts = []
            for p in prims:
                pa = (p.get("attributes") or {}).get("POSITION")
                if pa is not None:
                    raw = _read(doc, binary, pa, MAX_LINE_VERTICES)
                    step = max(1, len(raw) // MAX_WIRE_POINTS)
                    pts += [I._apply(world[i], q[:3]) for q in raw[::step]]
            wires.append({"node": i, "points": pts[:MAX_WIRE_POINTS * 2], "colour": None, "id": str(mex0.get("Id") or ""), "see": mex0})
            continue
        if mex0.get("type") == "RoutePathData" or (i in in_group and not mex0):
            g = in_group.get(i)
            if g is not None and not mex0:  # a line of a route group: the group's data
                mex0 = dict(nodes[g]["extras"], group=g)
            # a segment of SEE's cable route paths (theoretical paths, absent from the S3D by nature): its ends, joined
            # into paths later (join_routes -- user request 2026-12-01: KSU POWER PLANT, 275 segments not synchronised)
            ends = []
            for p in prims:
                pa = (p.get("attributes") or {}).get("POSITION")
                if pa is not None:
                    raw = _read(doc, binary, pa, MAX_LINE_VERTICES)
                    ends += [I._apply(world[i], q[:3]) for q in (raw[0], raw[-1])] if raw else []
            if len(ends) >= 2:
                routes.append({"node": i, "a": tuple(ends[0]), "b": tuple(ends[-1]), "data": mex0})
            continue
        lines = [p for p in prims if p.get("mode", 4) in (1, 2, 3)]
        if not lines or any(p.get("mode", 4) in (4, 5, 6) for p in prims) or ex:
            continue  # a wire: an object made of lines only, with no properties of its own
        segs, col = [], None
        for p in lines:
            pa = (p.get("attributes") or {}).get("POSITION")
            if pa is None:
                continue
            raw = [I._apply(world[i], q[:3]) for q in _read(doc, binary, pa, MAX_LINE_VERTICES)]
            order = list(range(len(raw)))
            if p.get("indices") is not None and len(raw) == (doc["accessors"][pa].get("count") or 0):
                order = [int(v[0]) if isinstance(v, tuple) else int(v) for v in _read(doc, binary, p["indices"]) if int(v[0] if isinstance(v, tuple) else v) < len(raw)]
            mode = p.get("mode", 4)
            if mode == 1:
                segs.extend((raw[order[k]], raw[order[k + 1]]) for k in range(0, len(order) - 1, 2))
            else:  # strip / loop
                segs.extend((raw[order[k]], raw[order[k + 1]]) for k in range(len(order) - 1))
                if mode == 2 and len(order) > 2:
                    segs.append((raw[order[-1]], raw[order[0]]))
            ca = (p.get("attributes") or {}).get("COLOR_0")
            if col is None and ca is not None:
                c = _read(doc, binary, ca, 1)
                if c:
                    col = [round(float(x) * (255 if max(c[0][:3]) <= 1.0 else 1)) for x in c[0][:3]]
            if col is None and isinstance(p.get("material"), int):
                m = (doc.get("materials") or [])[p["material"]]
                bc = ((m.get("pbrMetallicRoughness") or {}).get("baseColorFactor") or [1, 1, 1])[:3]
                col = [round(float(x) * 255) for x in bc]
        pts = _along(segs, MAX_WIRE_POINTS)
        if pts:
            # SEE puts the conductor's identifier (the S3D branch's name) on the wire's MESH: extras.Id
            mex = meshes[mi].get("extras") if isinstance(meshes[mi].get("extras"), dict) else {}
            w = {"node": i, "points": pts, "colour": col, "id": str(mex.get("Id") or "")}
            if mex.get("type") == "SeeDbWire":
                w["see"] = mex
            elif mex.get("type") == "SeeDbCable":
                w["see_cable"] = mex
            wires.append(w)
    return {"devices": devices, "wires": wires, "nodes": nodes, "see_dev": see_dev, "routes": routes}


ROUTE_GROUP_TYPE = "$RoutePath"


def join_routes(routes, tol=None):
    """The segments of the route paths joined into paths: [[segment index, ...], ...], each path the segments that touch
    one another end to end (a network of branches is one path: KSU POWER PLANT, 275 segments -> 70 paths).
    tol: the distance under which two ends are the same point (default: 1e-6 of the extent of the segments).
    The grouping is geometric: two paths that cross without a shared end stay two."""
    if not routes:
        return []
    if tol is None:
        xs = [p for r in routes for p in (r["a"], r["b"])]
        ext = max(max(p[j] for p in xs) - min(p[j] for p in xs) for j in range(3))
        tol = max(ext * 1e-6, 1e-9)
    # the ends that are one point: a grid of cells of size tol, each end merged with an end of a neighbouring cell
    grid, par = {}, []

    def point(p):
        c = tuple(math.floor(v / tol) for v in p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for q, k in grid.get((c[0] + dx, c[1] + dy, c[2] + dz), ()):
                        if math.dist(p, q) <= tol:
                            return k
        par.append(len(par))
        grid.setdefault(c, []).append((p, len(par) - 1))
        return len(par) - 1

    def root(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    ends = [(point(r["a"]), point(r["b"])) for r in routes]
    for a, b in ends:
        par[root(a)] = root(b)
    first = {}  # the segments of one route group: one path, touching or not
    for (a, _b), r in zip(ends, routes):
        g = (r.get("data") or {}).get("group")
        if g is not None:
            if g in first:
                par[root(a)] = root(first[g])
            else:
                first[g] = a
    paths = {}
    for si, (a, _b) in enumerate(ends):
        paths.setdefault(root(a), []).append(si)
    return list(paths.values())  # in the order of their first segment


# ---- matching ----------------------------------------------------------------------------------------
# S3D (CAD: Z up) -> GLB frame candidates: as is, or turned to Y up (glTF); same unit, or mm -> m
FRAMES = [("z-up -> y-up", lambda p: (p[0], p[2], -p[1])), ("identique", lambda p: p)]
SCALES = [1.0, 0.001]


def _centroid(pts):
    n = len(pts) or 1
    return tuple(sum(p[j] for p in pts) / n for j in range(3))


def _gap(a, b):
    """Symmetric mean distance between two point sets (each point to the nearest of the other)."""
    def one(x, y):
        return sum(min(math.dist(p, q) for q in y) for p in x) / len(x)
    return max(one(a, b), one(b, a))


def match_wires(branches, wires):
    """-> (frame name, scale, [(branch index, wire index, gap)], stats). One wire per conductor at most."""
    if not branches or not wires:
        return None, 1.0, [], {"gap_median": None}
    wc = [_centroid(w["points"]) for w in wires]
    best = None
    for fname, f in FRAMES:  # the frame whose centroids fit best (median nearest-centroid distance, relative)
        for sc in SCALES:
            bc = [_centroid([tuple(v * sc for v in f(p)) for p in b["points"]]) for b in branches]
            ds = sorted(min(math.dist(c, w) for w in wc) for c in bc)
            ext = max(1e-9, max(math.dist(_centroid(b["points"]), b["points"][0]) for b in branches) * sc)
            score = ds[len(ds) // 2] / ext
            if best is None or score < best[0]:
                best = (score, fname, f, sc)
    _, fname, f, sc = best
    cand = []
    for bi, b in enumerate(branches):
        pts = [tuple(v * sc for v in f(p)) for p in b["points"]]
        c = _centroid(pts)
        near = sorted(range(len(wires)), key=lambda wi: math.dist(c, wc[wi]))[:6]
        size = max(math.dist(p, c) for p in pts) or 1e-9
        for wi in near:
            g = _gap(pts, wires[wi]["points"])
            if g <= 0.5 * size + 1e-9:  # beyond: not the same wire
                cand.append((g, bi, wi))
    cand.sort()
    used_b, used_w, pairs = set(), set(), []
    for g, bi, wi in cand:
        if bi in used_b or wi in used_w:
            continue
        used_b.add(bi); used_w.add(wi)
        pairs.append((bi, wi, g))
    gaps = sorted(g for *_, g in pairs)
    return fname, sc, sorted(pairs), {"gap_median": round(gaps[len(gaps) // 2], 3) if gaps else None,
                                      "gap_max": round(gaps[-1], 3) if gaps else None}


def _colour_check(branches, wires, pairs):
    """Each S3D colour code should map to one GLB colour: the wires that disagree with their code's majority."""
    by_code = {}
    for bi, wi, _ in pairs:
        code, col = branches[bi]["attrs"].get("Color", ""), wires[wi]["colour"]
        if code and col is not None:
            by_code.setdefault(code, []).append((tuple(col), bi))
    warn = []
    for code, lst in by_code.items():
        cnt = {}
        for col, _ in lst:
            cnt[col] = cnt.get(col, 0) + 1
        major = max(cnt, key=cnt.get)
        warn.extend({"label": branches[bi]["label"], "code": code, "colour": list(col), "expected": list(major)}
                    for col, bi in lst if col != major)
    return warn


# ---- the enrichment of each object -----------------------------------------------------------------
DEVICE_KEYS = ("FunctionalDescription", "Equipment", "EquipmentDescription", "EquipmentClass", "Manufacturer", "ExternalID")
WIRE_KEYS = ("SignalName", "SignalType", "PartNumber", "Manufacturer", "BundleGroup", "Remark")


def strip_of_tag(tag: str) -> str:
    """The terminal strip of a terminal's tag: what comes before its terminal number ("=CAB+L1-X0:PE" -> "=CAB+L1-X0")."""
    tag = str(tag or "").strip()
    return tag.rsplit(":", 1)[0] if ":" in tag and tag.rsplit(":", 1)[0] else ""


def compare_strips(devices) -> dict:
    """The terminal strips of the terminals by their tag and by AssemblyId: {by_tag, by_assembly, same_grouping, codes}.
    same_grouping: the two give the same sets of terminals; codes: [tag strip, assembly strip] of each strip."""
    by_tag, by_asm, pair = {}, {}, {}
    for d in devices:
        if "terminal" not in d["type"].lower():
            continue
        t, a = strip_of_tag(d["label"]), d["attrs"].get("AssemblyId", "")
        if t:
            by_tag.setdefault(t, set()).add(d["label"])
        if a:
            by_asm.setdefault(a, set()).add(d["label"])
        if t and a:
            pair.setdefault(t, a)
    if not by_tag and not by_asm:
        return {}
    same = sorted(map(sorted, by_tag.values())) == sorted(map(sorted, by_asm.values())) if by_tag and by_asm else None
    return {"by_tag": len(by_tag), "by_assembly": len(by_asm), "same_grouping": same,
            "codes": [[t, pair.get(t, "")] for t in sorted(by_tag)],
            "terminals": {t: len(v) for t, v in sorted(by_tag.items())}}


def _device_entry(dv, by_name):
    par = by_name.get(dv["parent"])
    fields = [["tag", dv["label"]], ["type", dv["type"]]]
    if par:
        fields.append(["mounted_on", par["label"] or par["type"]])
    for k in DEVICE_KEYS:
        if dv["attrs"].get(k):
            fields.append([k, dv["attrs"][k]])
    if dv["terminals"]:
        fields.append(["terminals", ", ".join(t["label"] for t in dv["terminals"][:60])])
    # a terminal: its terminal strip (not an object of the S3D nor of the GLB), two ways -- its tag before the last ":"
    # (=CAB+L1-X0:1 -> =CAB+L1-X0) and SEE's assembly group (AssemblyId, =F1+L1-X0): same strips, the function aspect
    # may differ (user request 2026-11-27: both, compared)
    if "terminal" in dv["type"].lower():
        st = strip_of_tag(dv["label"])
        if st:
            fields.append(["strip", st])
        if dv["attrs"].get("AssemblyId"):
            fields.append(["strip_assembly", dv["attrs"]["AssemblyId"]])
    return {"kind": "device", "name": dv["label"] or dv["type"], "fields": fields,
            "parent": par["label"] if par else "", "terminals": dv["terminals"][:200], "attrs": dv["attrs"]}


def _wire_entry(b):
    a = b["attrs"]
    # a core of a cable: its harness is a cable (SEE "See3DPanelCable"), its label is its number only
    # the harness type says it when the S3D gives it ("See3DPanelCable"); else a label that is not a tag ("1", "2")
    # (KSU POWER PLANT: "BL1" of the harness "Wires" is a wire, not a core -- user report 2026-12-01)
    ht = b.get("harness_type", "")
    is_cable = ht.lower().endswith("cable") if ht else not b["label"].startswith(("=", "+", "-"))
    cable = b["harness"] if is_cable and b["harness"] else ""
    name = f"{cable} · {b['label']}" if cable else b["label"]
    fields = [["from", a.get("From", "")], ["to", a.get("To", "")], ["colour", a.get("Color", "")],
              ["gauge", a.get("Gauge", "")], ["length", a.get("Length", "")],
              ["pathways", "; ".join(x for x in a.get("NameOfPathway", "").split(";") if x)],
              ["harness", f"{b['harness']} ({b['harness_label']})" if b["harness_label"] else b["harness"]]]
    fields += [[k, a[k]] for k in WIRE_KEYS if a.get(k) and a[k] not in ("@", "Default")]  # SEE's empty defaults
    if cable:  # the cable the core belongs to, and its reference
        ha = b.get("harness_attrs") or {}
        fields += [["cable", cable], ["cable_part", ha.get("PartNumber", "")]]
    return {"kind": "wire", "name": name, "fields": [f for f in fields if f[1]], "from": a.get("From", ""), "to": a.get("To", ""),
            "attrs": a, "cable": cable}


def _tag_aspects(tag: str) -> dict:
    """The function and location of a tag: "=CAB+L1-Q1" -> {Function: =CAB, Location: +L1}."""
    m = re.match(r"^(=[^+\-]*)?(\+[^\-]*)?", tag or "")
    return {k: v for k, v in (("Function", (m.group(1) or "") if m else ""), ("Location", (m.group(2) or "") if m else "")) if v}


def _glb_device_entry(x):
    """A device the S3D does not describe, with its SEE data on the GLB: the same form as a synchronised one (the rules read
    the same properties), marked as completed from the model."""
    g = lambda k: str(x.get(k) if x.get(k) is not None else "").strip()
    tag, typ = g("deviceLabel") or g("FullTag") or g("Tag"), g("ComponentType").lstrip("$")  # the S3D's label first
    attrs = {k: g(k) for k in ("FullTag", "Tag", "FunctionalDescription", "PartNumber", "PartNumberDescription", "Manufacturer",
                               "AssemblyId") if g(k)}
    attrs.update(_tag_aspects(tag))
    fields = [["tag", tag], ["type", typ]] + [[k, attrs[k]] for k in DEVICE_KEYS if attrs.get(k)]
    # its terminals: SEE's connection points on the GLB (an electrical device has some, a mechanical part none)
    terms = [{"label": str(c.get("Text") or "")} for c in x.get("Connections") or [] if isinstance(c, dict) and c.get("Text")]
    if terms:
        fields.append(["terminals", ", ".join(t["label"] for t in terms[:60])])
    if "terminal" in typ.lower():
        st = strip_of_tag(tag)
        if st:
            fields.append(["strip", st])
    return {"kind": "device", "name": tag or typ, "fields": [f for f in fields if f[1]], "parent": "", "terminals": terms[:200],
            "attrs": attrs, "origin": "model"}


def _glb_cable_entry(x):
    """A cable the S3D does not describe (its sheath), with its SEE data on the GLB."""
    g = lambda k: str(x.get(k) if x.get(k) is not None else "").strip()
    c = {"label": g("FullTag") or g("Tag"), "attrs": {"PartNumber": g("PartNumber"), "From": g("SourceFullName"), "To": g("TargetFullName"),
         "Length": g("Length"), "OuterDiameter": g("OuterDiameter")},
         "cores": [str(k.get("Number") or "") for k in x.get("CableCores") or [] if isinstance(k, dict)]}
    e = _cable_entry(c)
    e["origin"] = "model"
    return e


def _glb_wire_entry(x, cables=None):
    """A SEE wire the S3D does not describe (its mesh's data): as a wire of the S3D -- From / To, colour, section, length;
    a core of a cable: named "-W1 · 1" with its cable. Marked as completed from the model."""
    g = lambda k: str(x.get(k) if x.get(k) is not None else "").strip()
    a = {"From": g("SourceName"), "To": g("TargetName"), "Color": g("Color"), "Gauge": g("CrossSection"), "Length": g("Length"),
         "Number": g("Number"), "PartNumber": g("PartNumber"), "InternalID": g("Id")}
    a = {k: v for k, v in a.items() if v}
    # named as SEE names it in the S3D: its number when it has a real one ("BL1"), else "From / To" ("_1": a placeholder)
    num = a.get("Number", "")
    name = num if num and not num.startswith("_") else (f"{a.get('From', '')} / {a.get('To', '')}" if a.get("From") or a.get("To") else num)
    fields = [["from", a.get("From", "")], ["to", a.get("To", "")], ["colour", a.get("Color", "")], ["gauge", a.get("Gauge", "")],
              ["length", a.get("Length", "")], ["number", a.get("Number", "")], ["PartNumber", a.get("PartNumber", "")]]
    cab = (cables or {}).get(g("CableId"), "") if x.get("IsCableCore") else ""
    if cab:
        name = f"{cab} · {a.get('Number', '')}"
        fields.append(["cable", cab])
    return {"kind": "wire", "name": name, "fields": [f for f in fields if f[1]], "from": a.get("From", ""), "to": a.get("To", ""),
            "attrs": a, "by": "glb", "origin": "model", "cable": cab}


def _glb_route_entry(code, k, n, x):
    """A segment of a cable route path (SEE "RoutePathData", in the model only): segment k of the n of path `code`
    ("RP3"), its SEE data (segregation code, extra length). Type "RoutePath": the rule of the route paths classes it
    (sync.type), its code (sync.tag) the path -- its segments one object."""
    g = lambda key: str(x.get(key) if x.get(key) is not None else "").strip()
    attrs = {key: g(key) for key in ("SegregationCode", "ExtraLengthType", "ExtraLengthFixed", "ExtraLengthPercentage") if g(key)}
    fields = [["tag", code], ["type", "RoutePath"], ["segments", str(n)], ["segment", f"{k}/{n}"]] + [[key, v] for key, v in attrs.items()]
    return {"kind": "route", "name": f"{code} · {k}" if n > 1 else code, "fields": fields, "parent": "", "terminals": [],
            "attrs": attrs, "origin": "model", "route": code}


def _cable_entry(c):
    """A cable itself (its sheath): its tag, part number, From / To, length, outer diameter, cores."""
    a = c["attrs"]
    fields = [["tag", c["label"]], ["cable_part", a.get("PartNumber", "")], ["from", a.get("From", "")], ["to", a.get("To", "")],
              ["length", a.get("Length", "")], ["outer_diameter", a.get("OuterDiameter", "") if a.get("OuterDiameter") not in ("0", "0.00") else ""],
              ["cores", ", ".join(x for x in c["cores"] if x)]]
    return {"kind": "cable", "name": c["label"], "fields": [f for f in fields if f[1]], "from": a.get("From", ""), "to": a.get("To", ""),
            "attrs": a, "cable": c["label"]}


# ---- what a project can synchronise, the preview, the application ------------------------------------
def _project_of_model(store, model_id):
    m = store.get_insight_model(model_id)
    if not m.get("project_id"):
        _bad("maquette sans projet")
    return m


def project_tree(store, project_id: str):
    """The top-level project of a project (its first parent) and every project under it: (root id, [ids], {id: title}).
    The synchronisation of the raw data is done there, in EtapX Manage, for the models and files of the whole tree
    (user request 2026-12-01)."""
    from . import manage as G, warehouse as W

    seen, cur = set(), project_id
    while cur and cur not in seen:
        seen.add(cur)
        try:
            par = G.get_meta(store, cur).get("parent_id") or ""
        except Exception:  # noqa: BLE001 -- an unknown project: the chain stops there
            par = ""
        if not par or par in seen:
            break
        cur = par
    ids = [cur] + [d["id"] for d in W.descendants(store, cur) if d["id"] != cur]
    with store._lock:
        titles = {r[0]: r[1] for r in store.conn.execute(
            f"SELECT id, title FROM projects WHERE id IN ({','.join('?' * len(ids))})", ids)}
    return cur, ids, titles


def _source(store, source_id, project_id):
    from . import manage as G

    d = G.get_document(store, source_id, with_data=True)
    if d["project_id"] not in project_tree(store, project_id)[1]:
        _bad("le fichier source n'est pas du même projet que la maquette")
    if not str(d["name"]).lower().endswith(".s3d"):
        _bad("source non prise en charge (fichier .s3d de SEE Electrical attendu)")
    return d


def candidates(store, project_id: str) -> dict:
    """The models (GLB) and the sources (.s3d) of a project, and the synchronisations applied."""
    from . import manage as G

    ensure_schema(store.conn)
    # the whole tree of the project: its top-level project and its sub-projects (each model / file with its project)
    root, ids, titles = project_tree(store, project_id)
    models, sources = [], []
    for pid in ids:
        models += [{"id": m["id"], "name": m["name"], "project_id": pid, "project": titles.get(pid, "")} for m in store.list_insight_models(pid)]
        sources += [{"id": d["id"], "name": d["name"], "source": d["source"], "size": d["size"], "project_id": pid, "project": titles.get(pid, "")}
                    for d in G.list_documents(store, pid) if str(d["name"]).lower().endswith(".s3d")]
    names = {x["id"]: x["name"] for x in models + sources}
    names[MODEL_SOURCE] = ""  # no S3D: the model's own data (named by the interface)
    with store._lock:
        rows = store.conn.execute("SELECT * FROM model_syncs").fetchall()
    syncs = [{"model_id": r["model_id"], "source_id": r["source_id"], "model": names[r["model_id"]], "source": names[r["source_id"]],
              "options": json.loads(r["options_json"]), "stats": json.loads(r["stats_json"]), "applied_at": r["applied_at"]}
             for r in rows if r["model_id"] in names and r["source_id"] in names]
    return {"models": models, "sources": sources, "syncs": syncs, "root": root, "root_title": titles.get(root, "")}


def _compute(store, model_id, source_id, what):
    asked = list(what or WHAT)
    opts = [o for o in OPTIONS if o in asked]
    what = [w for w in asked if w in WHAT] or ([] if what and not opts else list(WHAT))
    if not what:
        _bad("rien à synchroniser (devices et / ou wires)")
    m = _project_of_model(store, model_id)
    if source_id == MODEL_SOURCE:  # no S3D: the model's own data, explicitly
        src, s3d, opts = {"name": ""}, {"devices": [], "branches": [], "cables": []}, ["complete"]
    else:
        src = _source(store, source_id, m["project_id"])
        s3d = parse_s3d(src["data"])
    complete = "complete" in opts
    glb = read_model(store.get_insight_model(model_id, with_data=True)["data"])
    entries, stats = {}, {"source": src["name"], "model": m["name"], "complete": complete, "model_source": source_id == MODEL_SOURCE}
    if "devices" in what:
        by_name = {d["name"]: d for d in s3d["devices"]}
        hit = [d for d in s3d["devices"] if d["name"] in glb["devices"]]
        for d in hit:
            entries[glb["devices"][d["name"]]] = _device_entry(d, by_name)
        cmp = compare_strips(s3d["devices"])
        if cmp:
            stats["strips"] = cmp
        only_model = sorted(set(glb["devices"]) - set(by_name))
        n_dev = 0
        if complete:  # the devices of the model the S3D does not describe: their SEE data on the GLB
            for k in only_model:
                ex = glb["see_dev"].get(glb["devices"][k])
                if ex:
                    entries[glb["devices"][k]] = _glb_device_entry(ex)
                    n_dev += 1
        stats["devices"] = {"source": len(s3d["devices"]), "model": len(glb["devices"]), "matched": len(hit),
                            "only_source": [d["label"] or d["type"] for d in s3d["devices"] if d["name"] not in glb["devices"]][:50],
                            "only_source_n": sum(1 for d in s3d["devices"] if d["name"] not in glb["devices"]),
                            "only_model": [(glb["see_dev"].get(glb["devices"][k]) or {}).get("FullTag") or k for k in only_model][:50],
                            "only_model_n": len(only_model), "from_glb": n_dev}
    if "wires" in what:
        br, ws = s3d["branches"], glb["wires"]
        # 1. by identifier: the wire's mesh extras.Id is the conductor's name (SEE exports)
        by_id = {}
        for wi, w in enumerate(ws):
            if w["id"]:
                by_id.setdefault(w["id"], wi)
        pairs = [(bi, by_id[b["id"]], 0.0) for bi, b in enumerate(br) if b["id"] and b["id"] in by_id]
        n_id = len(pairs)
        # 2. the others by their path (files without identifiers on the wires)
        rest_b = [bi for bi in range(len(br)) if bi not in {p[0] for p in pairs}]
        rest_w = [wi for wi in range(len(ws)) if wi not in {p[1] for p in pairs}]
        fname, sc, sub, gs = match_wires([br[i] for i in rest_b], [ws[i] for i in rest_w])
        pairs += [(rest_b[bi], rest_w[wi], g) for bi, wi, g in sub]
        for bi, wi, g in pairs:
            e = _wire_entry(br[bi])
            e["gap"] = round(g, 3)
            e["by"] = "id" if g == 0.0 and bi < len(br) and br[bi]["id"] == ws[wi]["id"] else "path"
            entries[ws[wi]["node"]] = e
        # 3. the cables themselves: their sheath, by its identifier (user request 2026-12-01: node 973 was "-W1")
        used = {ws[wi]["node"] for _, wi, _ in pairs}
        n_cab = 0
        for c in s3d.get("cables") or []:
            wi = by_id.get(c["id"]) if c["id"] else None
            if wi is not None and ws[wi]["node"] not in used:
                entries[ws[wi]["node"]] = _cable_entry(c)
                n_cab += 1
        # 4. completion (chosen): the SEE wires and cables of the model the S3D does not describe, with their own data
        done_nodes = {ws[wi]["node"] for _, wi, _ in pairs} | {n for n, e in entries.items() if e["kind"] == "cable"}
        miss = [w for w in ws if (w.get("see") or w.get("see_cable")) and w["node"] not in done_nodes]
        n_glb = 0
        if complete:
            tags = {str(w["see_cable"].get("Id") or ""): str(w["see_cable"].get("FullTag") or w["see_cable"].get("Tag") or "")
                    for w in ws if w.get("see_cable")}
            for w in miss:
                entries[w["node"]] = _glb_cable_entry(w["see_cable"]) if w.get("see_cable") else _glb_wire_entry(w["see"], tags)
                n_glb += 1
        got = {bi for bi, _, _ in pairs}
        stats["wires"] = {"source": len(s3d["branches"]), "model": len(glb["wires"]), "matched": len(pairs),
                          "by_id": n_id, "by_path": len(pairs) - n_id, "cables": n_cab,
                          "frame": fname if sub else None, "scale": sc, **gs,
                          "only_source": [s3d["branches"][i]["label"] for i in range(len(s3d["branches"])) if i not in got][:50],
                          "only_model": len(miss), "from_glb": n_glb,
                          "colour_warnings": _colour_check(br, ws, pairs)[:50]}
    # the cable route paths (SEE "RoutePathData"): theoretical paths, in the model only -- never in the S3D, so no
    # incoherence; reported apart, created with the completion only, the touching segments joined into paths ("RP1"…)
    # (user request 2026-12-01: KSU POWER PLANT's 275 segments)
    rts = glb.get("routes") or []
    if rts:
        paths = join_routes(rts)
        if complete:
            for pi, segs in enumerate(paths, 1):
                for k, si in enumerate(sorted(segs, key=lambda s: rts[s]["node"]), 1):
                    if rts[si]["node"] not in entries:
                        entries[rts[si]["node"]] = _glb_route_entry(f"RP{pi}", k, len(segs), rts[si]["data"])
        # the group node of a path exported as a group (known by the S3D as "RoutePath", its tag empty): the path's code,
        # so that it and its segments are one path, named as the others (not its GUID)
        for pi, segs in enumerate(paths, 1):
            for g in {rts[si]["data"].get("group") for si in segs} - {None}:
                e = entries.get(g)
                if e is not None and not next((v for k_, v in e.get("fields") or [] if k_ == "tag"), ""):
                    e["fields"] = [["tag", f"RP{pi}"]] + [f for f in e.get("fields") or [] if f[0] != "tag"]
                    e["name"], e["route"] = f"RP{pi}", f"RP{pi}"
        stats["routes"] = {"segments": len(rts), "paths": len(paths), "from_glb": len(rts) if complete else 0}
    return what + opts, entries, stats


def preview(store, model_id: str, source_id: str, what=None) -> dict:
    what, entries, stats = _compute(store, model_id, source_id, what)
    sample = [{"node": n, "kind": e["kind"], "name": e["name"], "fields": e["fields"][:6]} for n, e in sorted(entries.items())[:40]]
    return {"what": what, "stats": stats, "sample": sample}


def apply(store, model_id: str, source_id: str, what=None) -> dict:
    what, entries, stats = _compute(store, model_id, source_id, what)
    ensure_schema(store.conn)
    with store._lock:
        store.conn.execute("DELETE FROM model_enrichment WHERE model_id=? AND source_id=?", (model_id, source_id))
        store.conn.executemany(
            "INSERT INTO model_enrichment(model_id, source_id, node, kind, name, data_json) VALUES (?,?,?,?,?,?)",
            [(model_id, source_id, n, e["kind"], e["name"], json.dumps(e, ensure_ascii=False)) for n, e in entries.items()])
        store.conn.execute("INSERT OR REPLACE INTO model_syncs(model_id, source_id, options_json, stats_json, applied_at) VALUES (?,?,?,?,?)",
                           (model_id, source_id, json.dumps({"what": what}), json.dumps(stats, ensure_ascii=False), time.time()))
        store.conn.commit()
    from . import model as MD

    upd = MD.after_mockup_change(store, model_id, "sync")  # "Mise à jour du modèle"
    return {"what": what, "stats": stats, "written": len(entries), **({"model": upd} if upd else {})}


def remove(store, model_id: str, source_id: str, update_model: bool = True) -> None:
    ensure_schema(store.conn)
    with store._lock:
        store.conn.execute("DELETE FROM model_enrichment WHERE model_id=? AND source_id=?", (model_id, source_id))
        store.conn.execute("DELETE FROM model_syncs WHERE model_id=? AND source_id=?", (model_id, source_id))
        store.conn.commit()
    if update_model:
        from . import model as MD

        MD.after_mockup_change(store, model_id, "sync_removed")


def forget(conn, model_id: str = None, source_id: str = None) -> None:
    """A model or a source file deleted: its synchronisations go (no commit; tables may not exist yet)."""
    try:
        if model_id:
            conn.execute("DELETE FROM model_enrichment WHERE model_id=?", (model_id,))
            conn.execute("DELETE FROM model_syncs WHERE model_id=?", (model_id,))
        if source_id:
            conn.execute("DELETE FROM model_enrichment WHERE source_id=?", (source_id,))
            conn.execute("DELETE FROM model_syncs WHERE source_id=?", (source_id,))
    except Exception:  # noqa: BLE001 -- no synchronisation ever: no table
        pass


def cable_of(e: dict) -> str:
    """The cable a synchronised wire is a core of ("-W1"), else "": given by the synchronisation, or -- applied before
    -- read in its name "-W1 · 1" and its harness "-W1 (Cable1)"."""
    if e.get("kind") == "cable":  # the cable itself
        return str(e.get("cable") or e.get("name") or "")
    if e.get("kind") != "wire":
        return ""
    if e.get("cable") is not None:
        return str(e.get("cable") or "")
    hz = next((str(v) for k, v in e.get("fields") or [] if k == "harness"), "")
    h = hz.split(" (")[0].strip()
    return h if h and str(e.get("name") or "").startswith(h + " · ") else ""


# SEE's generic types: "$Mechanical" holds mechanical parts (supports, brackets) AND electrical devices of no type of their
# own (a distribution block, LGY410028 of KSU POWER PLANT -- user report 2026-12-01): the type alone cannot class them;
# their terminals do -- with terminals an electrical device, without a mechanical part (property sync.type_conn)
GENERIC_TYPES = ("mechanical",)


def generic_type(t: str) -> bool:
    return str(t or "").strip().lstrip("$").lower() in GENERIC_TYPES


def type_conn(e: dict) -> str:
    """"Mechanical/terminals" or "Mechanical/no-terminals": the generic type of a device and whether it has terminals."""
    t = next((str(v) for k, v in e.get("fields") or [] if k == "type"), "")
    has = bool(e.get("terminals")) or any(k == "terminals" and v for k, v in e.get("fields") or [])
    return f"{t}/{'terminals' if has else 'no-terminals'}"


def sync_props(store, model_id) -> dict:
    """{node index: {"sync.kind", "sync.name", "sync.<field>", "sync.attr.<attribute>"}}: the synchronised data of a
    model's objects as properties, for the tag analysis rules (scene_identify.model_props)."""
    if not model_id:
        return {}
    return {int(node): entry_props(e) for node, e in enrichment(store, model_id).items()}


def entry_props(e: dict) -> dict:
    """The properties of one synchronised object (sync_props)."""
    p = {"sync.kind": e.get("kind", ""), "sync.name": e.get("name", ""), "sync.source": e.get("source", "")}
    for k, v in e.get("fields") or []:
        if v not in (None, ""):
            p[f"sync.{k}"] = str(v)
    if cable_of(e):
        p["sync.cable"] = cable_of(e)
    if e.get("kind") == "device" and generic_type(p.get("sync.type", "")):
        p["sync.type_conn"] = type_conn(e)
    for k, v in (e.get("attrs") or {}).items():
        p[f"sync.attr.{k}"[:120]] = str(v)[:200]
    return p


# ---- rules proposed from a synchronised model (EtapX Admin › Rules › Model › Model update) ----------------
# the S3D type of an object -> the rule's (domain, kind); not listed: an electrical equipment
TYPE_RULES = [
    (("mounting plate", "plate"), ("mechanic", "mounting_plate")),
    (("cable channel", "channel", "duct", "wireduct", "trunking"), ("mechanic", "duct")),
    (("rail",), ("mechanic", "rail")),
    (("cablegland", "cable gland", "gland"), ("accessory", "accessory")),
    (("terminal",), ("electric", "terminal")),
    (("connector", "plug", "socket"), ("electric", "connector")),
]
# the cabinet / enclosure: no object rule -- the System rule on its Location property makes it that location
CONTAINER_TYPES = ("cabinet", "enclosure")
SKIP_TYPES = ("routepath", "route path")  # cable route helpers: not objects of the plant
DESC_KEYS = ("EquipmentDescription", "FunctionalDescription", "Equipment")


# the categories the analysis can propose besides the standard kinds (user request 2026-11-27: "Door"…): a sub-category
# of the environment (EtapX Admin, id x_…) for the S3D types holding these words (lower case, no spaces), with its rule;
# the person ticks the ones wanted. Electrical ones first ("TouchPanel" is a control device, not a panel)
SUBCATS = [
    ("electric", "x_protection", ("circuitbreaker", "breaker", "overload", "fuse", "mcb", "rcd"),
     {"fr": "Protections", "en": "Protective devices", "de": "Schutzgeräte", "es": "Protecciones", "it": "Protezioni", "ja": "保護機器", "zh": "保护器件"}),
    ("electric", "x_relays", ("relay", "contactor"),
     {"fr": "Relais et contacteurs", "en": "Relays and contactors", "de": "Relais und Schütze", "es": "Relés y contactores", "it": "Relè e contattori", "ja": "リレー・コンタクタ", "zh": "继电器和接触器"}),
    ("electric", "x_plc", ("plc", "controller", "communication", "iomodule"),
     {"fr": "Automates et communication", "en": "PLCs and communication", "de": "SPS und Kommunikation", "es": "Autómatas y comunicación", "it": "PLC e comunicazione", "ja": "PLC・通信", "zh": "PLC 与通信"}),
    ("electric", "x_hmi", ("pushbutton", "selectorswitch", "signal", "light", "touchpanel", "hmi", "pilot"),
     {"fr": "Commande et signalisation", "en": "Control and signalling", "de": "Bedienen und Melden", "es": "Mando y señalización", "it": "Comando e segnalazione", "ja": "操作・表示機器", "zh": "控制与信号"}),
    ("electric", "x_power", ("voltagesource", "generator", "powersupply", "transformer"),
     {"fr": "Alimentations", "en": "Power supplies", "de": "Stromversorgungen", "es": "Fuentes de alimentación", "it": "Alimentatori", "ja": "電源", "zh": "电源"}),
    ("electric", "x_sensors", ("sensor", "detector"),
     {"fr": "Capteurs", "en": "Sensors", "de": "Sensoren", "es": "Sensores", "it": "Sensori", "ja": "センサー", "zh": "传感器"}),
    ("mechanic", "x_doors", ("door",),
     {"fr": "Portes", "en": "Doors", "de": "Türen", "es": "Puertas", "it": "Porte", "ja": "扉", "zh": "门"}),
    ("mechanic", "x_gland_plates", ("glandplate",),
     {"fr": "Plaques presse-étoupes", "en": "Gland plates", "de": "Kabeleinführungsplatten", "es": "Placas pasacables", "it": "Piastre passacavi", "ja": "グランドプレート", "zh": "密封板"}),
    ("mechanic", "x_end_stops", ("endstop", "endclamp"),
     {"fr": "Butées", "en": "End stops", "de": "Endhalter", "es": "Topes", "it": "Fermi", "ja": "エンドストッパー", "zh": "终端固定件"}),
    ("mechanic", "x_end_plates", ("endsepplate", "endplate", "separatorplate", "partition"),
     {"fr": "Cloisons et flasques", "en": "End and separator plates", "de": "Abschluss- und Trennplatten", "es": "Tapas y separadores", "it": "Piastrine terminali e separatori", "ja": "エンドプレート・仕切り板", "zh": "端板和隔板"}),
    ("mechanic", "x_covers", ("sidecover", "cover", "roof"),
     {"fr": "Capots", "en": "Covers", "de": "Abdeckungen", "es": "Cubiertas", "it": "Coperture", "ja": "カバー", "zh": "盖板"}),
    ("mechanic", "x_lifting", ("transportlug", "lifting", "eyebolt"),
     {"fr": "Anneaux de levage", "en": "Lifting lugs", "de": "Transportösen", "es": "Cáncamos de elevación", "it": "Golfari di sollevamento", "ja": "吊り金具", "zh": "吊耳"}),
    # SEE's route paths: the theoretical paths of the cables, not equipment -- no standard rule; a category of their own,
    # electrical (user requests 2026-12-01: "why no rule for the route paths?", "route paths go in Electrical"), named
    # "theoretical paths": not to be confused with the mechanical ones, the ducts (user request 2026-12-05)
    ("electric", "x_route_paths", ("routepath",),
     {"fr": "Chemins théoriques", "en": "Theoretical paths", "de": "Theoretische Pfade", "es": "Recorridos teóricos", "it": "Percorsi teorici", "ja": "理論経路", "zh": "理论路径"}),
    # the mechanical parts of a generic type (SEE "$Mechanical" without terminals): no standard mechanical kind fits
    ("mechanic", "x_mech_parts", ("mechanicalpart",),
     {"fr": "Pièces mécaniques", "en": "Mechanical parts", "de": "Mechanische Teile", "es": "Piezas mecánicas", "it": "Parti meccaniche", "ja": "機械部品", "zh": "机械零件"}),
    ("accessory", "x_markings", ("marking", "label"),
     {"fr": "Repérage", "en": "Markings", "de": "Beschriftungen", "es": "Marcado", "it": "Marcature", "ja": "マーキング", "zh": "标记"}),
]


def _subcat_of(t: str):
    """The category proposed for an S3D type (SUBCATS entry), or None."""
    low = re.sub(r"[\s_\-]+", "", t.lower())
    if "routepath" in low:
        return next(c for c in SUBCATS if c[1] == "x_route_paths")
    if any(s.replace(" ", "") in low for s in SKIP_TYPES + CONTAINER_TYPES):
        return None
    return next((c for c in SUBCATS if any(k in low for k in c[2])), None)


def _type_pattern(types) -> str:
    return "^(?:" + "|".join(re.escape(t).replace("\\ ", " ") for t in types) + ")$"


# ---- what an electrical object is, read in ALL its data (user request 2026-12-01: "recognise all the objects from all
# their data, not only their type"): its descriptions, its type, its SEE class. Keywords (French / English, case and
# accents tolerated) of each category, in the order of priority; the proposed rules carry the same keywords (OR on the
# properties), so that they class the objects of other projects too
DATA_PROPS = ("sync.EquipmentDescription", "sync.FunctionalDescription", "sync.attr.PartNumberDescription")
DATA_KW = {
    "x_protection": ("disjonct", "breaker", "fusib", r"\bfuses?\b", "sectionn", "interrupteur", "disconnect", "parafoudre", "surge",
                     "diff[ée]rentiel", r"\brcd\b", r"\bmcb\b", r"\bmccb\b"),
    "x_relays": ("relais", "relay", "contacteur", "contactor", "t[ée]l[ée]rupteur", "minuterie", "timer"),
    "x_plc": ("automate", r"\bplc\b", r"\bapi\b", "carte e/?s", "entr[ée]es?.sorties", r"\bi/o\b", "ethernet", "profinet", "profibus",
              "modbus", "passerelle", "gateway", "r[ée]gulat", "controller", "contr[ôo]leur"),
    "x_hmi": ("bouton", "poussoir", "push.?button", "voyant", "pilot", "signalisation", "s[ée]lecteur", "selector", "arr[eê]t d.?urgence",
              "emergency", "ronfleur", "buzzer", "avertisseur", "sir[eè]ne", r"\bihm\b", r"\bhmi\b", "tactile", "touch", "amp[eè]rem[eè]tre",
              "voltm[eè]tre", "fr[ée]quencem[eè]tre", "ammeter", "voltmeter", "afficheur", "display", "indicat", "[ée]clairage", "lamp"),
    "x_power": ("alimentation", "power supply", "chargeur", "charger", "onduleur", r"\bups\b", "transfo", "transformer", "batterie",
                "battery", "convertisseur", "converter", "redresseur", "rectifier"),
    "x_sensors": ("capteur", "sensor", "d[ée]tecteur", "detector", "thermostat", "sonde", "probe", "pressostat", "fin de course",
                  "limit switch", "hygrostat", "transmetteur", "transmitter"),
}
# Electromechanical (a domain): what moves or is moved -- not a breaker / starter / relay of a motor
EM_KW = ("moteur", "motor", "servo", "v[ée]rin", "actuat", "actionn", "frein", "brake", "pompe", "pump", "ventilat", "ventilo",
         r"\bfans?\b", "vanne", "valve", "solenoid", "[ée]lectro.?aimant", "electromagnet", "compteur horaire", "hour.?(?:meter|counter)",
         "horam[eè]tre", "[ée]lectrom[ée]cani", "electromechan")
EM_NOT = r"^(?!.*(?:disjonct|protec|overload|d[ée]marr|contact|relai|relay|breaker|starter|variat|drive|grille|filtre|filter))"
CLASS_SHARE = 0.75  # a SEE class whose objects are, for 75 % at least (2 objects at least), of one category: that category


def _kw_patterns(words, head=""):
    """Regular expressions of the keywords, each within the 200 characters of a rule's condition."""
    def one(ws):
        return f"{head}.*(?:{'|'.join(ws)})" if head else f"(?:{'|'.join(ws)})"
    out, cur = [], []
    for w in words:
        if cur and len(one(cur + [w])) > PATTERN_MAX:
            out.append(one(cur))
            cur = []
        cur.append(w)
    if cur:
        out.append(one(cur))
    return out


def _kw_hit(props: dict, pats, keys=DATA_PROPS) -> str:
    """The property of the object one of the patterns finds (its first one), or ""."""
    for k in keys:
        v = props.get(k)
        if v and any(re.search(pt, v, re.I) for pt in pats):
            return k
    return ""


def _or_rule(dom, kind, conds, note, and_conds=()):
    """A rule of several conditions [(prop, pattern)]: (c1 OR c2 OR ...) AND a1 AND ..."""
    (p0, pt0), rest = conds[0], conds[1:]
    r = {"domain": dom, "kind": kind, "match": "regex", "prop": p0, "pattern": pt0, "code": "prop", "code_prop": "sync.tag",
         "enabled": True, "note": note}
    more = [{"op": "or", "prop": pp, "match": "regex", "pattern": pt} for pp, pt in rest]
    if and_conds and more:
        r["lp"], more[-1]["rp"] = 1, 1
    more += [{"op": "and", "prop": pp, "match": "regex", "pattern": pt} for pp, pt in and_conds]
    if more:
        r["more"] = more
    return r


HINT_KEYS = ("FunctionalDescription", "PartNumber", "EquipmentDescription")  # where a mechanical object says what it is
PATTERN_MAX = 200  # the length of a rule's pattern (scene_identify.clean_tag_rules)


def _type_chunks(types):
    """The types split so that the pattern of each part fits in a rule."""
    parts, cur = [], []
    for t in types:
        if cur and len(_type_pattern(cur + [t])) > PATTERN_MAX:
            parts.append(cur)
            cur = []
        cur.append(t)
    if cur:
        parts.append(cur)
    return parts


def _rule_of_type(t: str):
    low = t.lower()
    if any(s in low for s in SKIP_TYPES) or any(s in low for s in CONTAINER_TYPES):
        return None
    for keys, dk in TYPE_RULES:
        # a word start: "duct" is no "Semiconductor"
        if any(re.search(r"(?:^|[^a-z])" + re.escape(k) if k == "duct" else re.escape(k), low) for k in keys):
            return dk
    return ("electric", "equipment")


def propose_rules(store, project_id: str, lang: str = "fr") -> dict:
    """Tag analysis rules proposed from the synchronised models of a project: the objects grouped by their S3D type,
    one rule per kind (on the property sync.type, code = the synchronised tag), the wires (sync.kind = wire), the
    "Mounted on" hierarchy read in sync.mounted_on. Each rule says how many objects it recognises. Nothing is saved."""
    import re

    from . import scene_identify as SI

    ensure_schema(store.conn)
    with store._lock:
        mids = [r[0] for r in store.conn.execute(
            "SELECT DISTINCT s.model_id FROM model_syncs s JOIN insight_models m ON m.id = s.model_id WHERE m.project_id=?", (project_id,))]
    if not mids:
        _bad("aucune maquette synchronisée dans ce projet : synchronisez d'abord ses données brutes (EtapX 3DInsight)")
    groups, wires, mounted, sources, strips, cats, cables, generic = {}, [], 0, set(), [], {}, {}, {}
    em = {"n": 0, "types": {}, "examples": [], "by": {}}  # the electromechanical devices
    vague = set()  # the types that say nothing of their objects ("Component"): the data rules are for them only
    by_class = {}  # SEE class -> {category or "": objects} (the electrical objects)
    pats = {cid: _kw_patterns(kw) for cid, kw in DATA_KW.items()}
    em_pats = _kw_patterns(EM_KW, EM_NOT)
    aspects = {"Function": {}, "Location": {}}  # IEC 81346 aspects of the objects (S3D attributes): value -> objects
    for mid in mids:
        for node, e in enrichment(store, mid).items():
            sources.add(e.get("source", ""))
            if e["kind"] == "wire":
                cb = cable_of(e)
                if cb:
                    cables.setdefault(cb, []).append(e["name"])
                else:
                    wires.append(e["name"])
                continue
            for a in aspects:
                v = str((e.get("attrs") or {}).get(a) or "").strip()
                if v:
                    aspects[a][v] = aspects[a].get(v, 0) + 1
            t = next((v for k, v in e.get("fields") or [] if k == "type"), "")
            if generic_type(t):  # with terminals: an electrical device; without: a mechanical part (rule on sync.type_conn)
                tc = type_conn(e)
                if tc.endswith("/terminals"):
                    gg = generic.setdefault(("electric", "equipment"), {"types": {}, "examples": [], "desc": {}})
                else:
                    sc = next(c for c in SUBCATS if c[1] == "x_mech_parts")
                    gg = cats.setdefault(sc[1], {"sc": sc, "types": {}, "examples": [], "desc": {}, "n": 0, "base": {}, "by": {}, "prop": "sync.type_conn"})
                    gg["n"] += 1
                gg["types"][tc] = gg["types"].get(tc, 0) + 1
                if len(gg["examples"]) < 4:
                    gg["examples"].append(e["name"])
                for k in DESC_KEYS:
                    if (e.get("attrs") or {}).get(k):
                        gg["desc"][k] = gg["desc"].get(k, 0) + 1
                continue
            dk = _rule_of_type(t) if t else None
            if not dk:
                rp = _subcat_of(t) if t else None
                if rp and rp[1] == "x_route_paths":  # no standard kind: its category only
                    cg = cats.setdefault(rp[1], {"sc": rp, "types": {}, "examples": [], "desc": {}, "n": 0, "base": {}, "by": {}})
                    cg["types"][t] = cg["types"].get(t, 0) + 1
                    cg["n"] += 1
                    if len(cg["examples"]) < 4:
                        cg["examples"].append(e["name"])
                continue
            sc, by = _subcat_of(t), None
            if dk == ("electric", "equipment") and (not sc or sc[0] == "electric"):
                ep = entry_props(e)
                if not sc:
                    vague.add(t)
                # electromechanical: its descriptions or its type, and terminals (an electrical device) -- only when its
                # type says nothing (a "SignalDevice" reading "motor running" is an indicator)
                hk = _kw_hit(ep, em_pats, DATA_PROPS + ("sync.type",)) if ep.get("sync.terminals") and not sc else ""
                if hk:
                    em["n"] += 1
                    em["types"][t] = em["types"].get(t, 0) + 1
                    em["by"][hk] = em["by"].get(hk, 0) + 1
                    if len(em["examples"]) < 4:
                        em["examples"].append(e["name"])
                    continue
                # a category read in its data, its type saying nothing ("Component": a breaker, a contactor, a charger...)
                dc = sc[1] if sc else next((cid for cid, pp in pats.items() if _kw_hit(ep, pp)), "")
                cls_ = ep.get("sync.EquipmentClass", "")
                if cls_:
                    by_class.setdefault(cls_, {})
                    by_class[cls_][dc] = by_class[cls_].get(dc, 0) + 1
                if dc and not sc:
                    cd = next(c for c in SUBCATS if c[1] == dc)
                    cg = cats.setdefault(dc, {"sc": cd, "types": {}, "examples": [], "desc": {}, "n": 0, "base": {}, "by": {}})
                    cg["data"] = cg.get("data", 0) + 1
                    cg["n"] += 1
                    if len(cg["examples"]) < 4:
                        cg["examples"].append(e["name"])
            if not sc and dk[0] != "electric":
                # a mechanical object whose type says nothing ("Mounting Plate") but whose description or part number does
                # ("Door": SEE models a door as a plate -- user report 2026-11-27)
                for k in HINT_KEYS:
                    v = str((e.get("attrs") or {}).get(k) or "").strip()
                    sc = _subcat_of(v) if v and len(v) <= 60 else None
                    if sc and sc[0] != "electric":
                        by = (k, v)
                        break
                    sc = None
            if sc:  # a category to propose as well: its types, examples, descriptions, and the standard kind of each type
                cg = cats.setdefault(sc[1], {"sc": sc, "types": {}, "examples": [], "desc": {}, "n": 0, "base": {}, "by": {}})
                if by:
                    cg["by"].setdefault(by[0], {})
                    cg["by"][by[0]][by[1]] = cg["by"][by[0]].get(by[1], 0) + 1
                else:
                    cg["types"][t] = cg["types"].get(t, 0) + 1
                    cg["base"][t] = list(dk)
                cg["n"] += 1
                if len(cg["examples"]) < 4:
                    cg["examples"].append(e["name"])
                for k in DESC_KEYS:
                    if (e.get("attrs") or {}).get(k):
                        cg["desc"][k] = cg["desc"].get(k, 0) + 1
            g = groups.setdefault(dk, {"types": {}, "examples": [], "desc": {}, "loc": 0, "n": 0})
            g["types"][t] = g["types"].get(t, 0) + 1
            g["n"] += 1
            if len(g["examples"]) < 4:
                g["examples"].append(e["name"])
            for k in DESC_KEYS:
                if (e.get("attrs") or {}).get(k):
                    g["desc"][k] = g["desc"].get(k, 0) + 1
            if (e.get("attrs") or {}).get("Location"):
                g["loc"] += 1
            if any(k == "mounted_on" for k, _ in e.get("fields") or []):
                mounted += 1
            fd = dict((k, v) for k, v in e.get("fields") or [])
            if fd.get("strip"):
                g["strip"] = g.get("strip", 0) + 1
            if fd.get("strip") or fd.get("strip_assembly"):
                strips.append((e["name"], fd.get("strip", ""), fd.get("strip_assembly", "")))
    src = ", ".join(sorted(s for s in sources if s))
    # the SEE classes of one category (75 % of their objects at least): the class, a condition of the category's rule
    for cls_, cnt in by_class.items():
        tot, (best, nb) = sum(cnt.values()), max(cnt.items(), key=lambda kv: kv[1])
        if best and tot >= 2 and nb / tot >= CLASS_SHARE and best in cats:
            cats[best].setdefault("classes", {})[cls_] = tot
            cats[best]["n"] += cnt.get("", 0)  # the objects of that class no keyword found
    order = ["system", "electromech", "mechanic", "accessory", "electric"]
    rules, counts = [], []
    # System: the function (=) and the location (+) of each object, read in its synchronised IEC 81346 aspects -- an
    # electrical / mechanical object keeps its kind and is IN them; the cabinet (no object rule) is the location itself;
    # "Identify from the 3D scene" then creates these functions and locations
    for a, kind, sym in (("Function", "function", "="), ("Location", "location", "+")):
        vals = {v: n for v, n in aspects[a].items() if v.startswith(sym) and len(v) > 1}
        if not vals:
            continue
        n_obj = sum(vals.values())
        codes = sorted(vals, key=lambda v: -vals[v])
        rules.append({"domain": "system", "kind": kind, "match": "regex", "prop": f"sync.attr.{a}", "pattern": "^" + re.escape(sym),
                      "code": "prop", "code_prop": f"sync.attr.{a}", "enabled": True,
                      "note": (f"Proposée depuis {src} : {len(vals)} {'fonction' if kind == 'function' else 'localisation'}(s) pour {n_obj} objet(s) — "
                               if lang == "fr" else f"Proposed from {src}: {len(vals)} {kind}(s) for {n_obj} object(s) — ") + ", ".join(codes[:6])})
        counts.append({"objects": n_obj, "types": {v: vals[v] for v in codes}, "examples": codes[:4], "codes": codes})
    for (dom, kind), g in sorted(groups.items(), key=lambda kv: (order.index(kv[0][0]), kv[0][1])):
        types = sorted(g["types"], key=lambda t: -g["types"][t])
        # many types (an "Equipment" of 30 S3D types): several rules, each pattern within the 200 characters of a rule
        for part in _type_chunks(types):
            n = sum(g["types"][t] for t in part)
            r = {"domain": dom, "kind": kind, "match": "regex", "prop": "sync.type", "pattern": _type_pattern(part), "code": "prop",
                 "code_prop": "sync.attr.Location" if dom == "system" and g["loc"] == g["n"] else "sync.tag", "enabled": True,
                 "note": (f"Proposée depuis {src} : {n} objet(s) — " if lang == "fr" else f"Proposed from {src}: {n} object(s) — ")
                         + ", ".join(part[:6])}
            if g["desc"]:
                r.update(desc="prop", desc_prop="sync.attr." + max(g["desc"], key=g["desc"].get))
            if kind == "terminal" and g.get("strip"):
                # the terminal strip of each terminal (its tag before the number): the terminals of a strip form one terminal
                # strip, proposed with its terminals (scene_identify: "Terminal strip" = a Digital Twin property)
                r["strip_prop"] = "sync.strip"
            rules.append(r)
            counts.append({"objects": n, "types": {t: g["types"][t] for t in part},
                           "examples": g["examples"] if len(part) == len(types) else []})
    # Electromechanical: its keywords in the descriptions or the type, and terminals (an electrical device)
    if em["n"]:  # one rule per group of keywords (the conditions of a rule are limited)
        note = ((f"Proposée depuis {src} : {em['n']} appareil(s) électromécanique(s) reconnu(s) par leurs données — " if lang == "fr"
                 else f"Proposed from {src}: {em['n']} electromechanical device(s) recognised by their data — ") + ", ".join(em["examples"]))
        # its descriptions, for the objects of a type that says nothing (a "SignalDevice" reading "motor running" is an
        # indicator); its type itself, whatever it is ("Motor"); terminals in both (an electrical device)
        vt = ("sync.type", _type_pattern(sorted(vague))) if vague else None
        first = True
        for pt in em_pats:
            two = ([_or_rule("electromech", "electromech", [(k, pt) for k in DATA_PROPS], note, and_conds=[("sync.terminals", "."), vt])] if vt else []) + \
                [_or_rule("electromech", "electromech", [("sync.type", pt)], note, and_conds=[("sync.terminals", ".")])]
            for r in two:
                r.update(desc="prop", desc_prop="sync.EquipmentDescription")
                rules.append(r)
                counts.append({"objects": em["n"] if first else 0, "types": dict(em["types"]) if first else {}, "examples": em["examples"] if first else []})
                first = False
    # the objects of a generic type with terminals: electrical devices, on the property sync.type_conn
    for (dom, kind), gg in sorted(generic.items()):
        n = sum(gg["types"].values())
        r = {"domain": dom, "kind": kind, "match": "regex", "prop": "sync.type_conn", "pattern": _type_pattern(sorted(gg["types"])), "code": "prop",
             "code_prop": "sync.tag", "enabled": True,
             "note": (f"Proposée depuis {src} : {n} objet(s) de type générique avec bornes — " if lang == "fr"
                      else f"Proposed from {src}: {n} object(s) of a generic type with terminals — ") + ", ".join(gg["examples"])}
        if gg["desc"]:
            r.update(desc="prop", desc_prop="sync.attr." + max(gg["desc"], key=gg["desc"].get))
        rules.append(r)
        counts.append({"objects": n, "types": dict(gg["types"]), "examples": gg["examples"]})
    # the cores of a cable (SEE harness "See3DPanelCable": "-W1 · 1"…): a Cable rule on the property sync.cable, code = the
    # cable's tag -- before the Wire rule, the first rule met wins (user request 2026-11-30)
    if cables:
        ncore = sum(len(v) for v in cables.values())
        rules.append({"domain": "electric", "kind": "cable", "match": "regex", "prop": "sync.cable", "pattern": ".", "code": "prop",
                      "code_prop": "sync.cable", "enabled": True,
                      "note": (f"Proposée depuis {src} : {len(cables)} câble(s), {ncore} conducteur(s) — " if lang == "fr"
                               else f"Proposed from {src}: {len(cables)} cable(s), {ncore} core(s) — ") + ", ".join(sorted(cables)[:3])})
        counts.append({"objects": ncore, "types": {f"cable {c}": len(v) for c, v in sorted(cables.items())},
                       "examples": [n for v in cables.values() for n in v][:4]})
    # the wires: one rule on sync.kind, code = their synchronised name "From / To" (the GLB wires have no name of their
    # own: named by their synchronised data -- scene_identify.sync_named); classified as wires, left out of the
    # identification of the functions (user request 2026-11-30)
    if wires:
        rules.append({"domain": "electric", "kind": "wire", "match": "regex", "prop": "sync.kind", "pattern": "^wire$", "code": "prop",
                      "code_prop": "sync.name", "enabled": True,
                      "note": (f"Proposée depuis {src} : {len(wires)} fil(s) synchronisé(s) — " if lang == "fr"
                               else f"Proposed from {src}: {len(wires)} synchronised wire(s) — ") + ", ".join(wires[:3])})
        counts.append({"objects": len(wires), "types": {"wire": len(wires)}, "examples": wires[:4]})
    # the categories proposed besides (Doors, End stops, Relays…), not ticked by default: a category ticked takes its types
    # out of the standard rule above (EtapX Admin), an unticked one leaves them there
    categories = []
    # in the order of SUBCATS (the order of priority of their keywords: the first rule met wins)
    for cid, cg in sorted(cats.items(), key=lambda kv: (order.index(kv[1]["sc"][0]), [c[1] for c in SUBCATS].index(kv[0]))):
        dom, _cid, _keys, names = cg["sc"]
        types = sorted(cg["types"], key=lambda t: -cg["types"][t])
        crs = []
        for k, vals in sorted(cg["by"].items()):  # the objects recognised by their description: a rule on that property
            vs = sorted(vals, key=lambda v: -vals[v])
            for part in _type_chunks(vs):
                r = {"domain": dom, "kind": cid, "match": "regex", "prop": f"sync.attr.{k}", "pattern": _type_pattern(part), "code": "prop",
                     "code_prop": "sync.tag", "enabled": True,
                     "note": (f"Proposée depuis {src} : {k} = " if lang == "fr" else f"Proposed from {src}: {k} = ") + ", ".join(part[:6])}
                crs.append(r)
        for part in _type_chunks(types):
            r = {"domain": dom, "kind": cid, "match": "regex", "prop": cg.get("prop") or "sync.type", "pattern": _type_pattern(part), "code": "prop",
                 "code_prop": "sync.tag", "enabled": True,
                 "note": (f"Proposée depuis {src} : {cg['n']} objet(s) — " if lang == "fr" else f"Proposed from {src}: {cg['n']} object(s) — ")
                         + ", ".join(cg["examples"])}
            if cg["desc"]:
                r.update(desc="prop", desc_prop="sync.attr." + max(cg["desc"], key=cg["desc"].get))
            crs.append(r)
        # the objects read in their data (descriptions, SEE class): one rule, OR on these properties
        if cid in DATA_KW and (cg.get("data") or cg.get("classes")):
            note = (f"Proposée depuis {src} : reconnus par leurs données (description, classe SEE) — " if lang == "fr"
                    else f"Proposed from {src}: recognised by their data (description, SEE class) — ") + ", ".join(cg["examples"])
            for j, pt in enumerate(pats[cid]):  # one rule per group of keywords (the conditions of a rule are limited)
                conds = [(k, pt) for k in DATA_PROPS]
                if j == 0 and cg.get("classes"):
                    conds.append(("sync.EquipmentClass", _type_pattern(sorted(cg["classes"]))))
                # for the objects of a type that says nothing: a terminal "à couteau de sectionnement" stays a terminal
                crs.append(_or_rule(dom, cid, conds, note, and_conds=[("sync.type", _type_pattern(sorted(vague)))] if vague else ()))
            if cg.get("classes"):
                cg["by"]["EquipmentClass"] = dict(cg["classes"])
        if not crs:
            continue
        categories.append({"domain": dom, "id": cid, "label": names.get(lang) or names["en"], "names": names, "rule": crs[0], "rules": crs,
                           "objects": cg["n"], "types": {t: cg["types"][t] for t in types}, "examples": cg["examples"],
                           "base": cg["base"], "by": cg["by"]})
    kinds = {}
    for c in categories:
        kinds.setdefault(c["domain"], []).append({"id": c["id"], "label": c["label"]})
    # the proposal is valid as the editor would save it
    SI.clean_tag_rules({"rules": rules + [r for c in categories for r in c["rules"]], "kinds": kinds})
    out = {"project_id": project_id, "models": len(mids), "sources": sorted(s for s in sources if s), "rules": rules, "counts": counts,
           "wires": len(wires), "categories": categories}
    if mounted:
        out["hierarchy"] = {"mounted": {"enabled": True, "prop": "sync.mounted_on"}, "mounted_objects": mounted}
    if strips:  # the terminal strips by the tag and by AssemblyId: the same groups of terminals?
        by_t, by_a = {}, {}
        for name, t, a in strips:
            if t:
                by_t.setdefault(t, set()).add(name)
            if a:
                by_a.setdefault(a, set()).add(name)
        pair = {}
        for _n, t, a in strips:
            if t and a:
                pair.setdefault(t, a)
        out["strips"] = {"by_tag": len(by_t), "by_assembly": len(by_a),
                         "same_grouping": (sorted(map(sorted, by_t.values())) == sorted(map(sorted, by_a.values()))) if by_t and by_a else None,
                         "codes": [[t, pair.get(t, ""), len(by_t[t])] for t in sorted(by_t)]}
    return out


def enrichment(store, model_id: str) -> dict:
    """{node: {source_id, source, kind, name, fields, ...}} of a model (several sources: the latest applied wins)."""
    ensure_schema(store.conn)
    with store._lock:
        rows = store.conn.execute(
            "SELECT e.node, e.source_id, e.data_json, s.applied_at FROM model_enrichment e JOIN model_syncs s "
            "ON s.model_id = e.model_id AND s.source_id = e.source_id WHERE e.model_id=? ORDER BY s.applied_at", (model_id,)).fetchall()
        names = {r["id"]: r["name"] for r in store.conn.execute(
            "SELECT id, name FROM project_files WHERE id IN (SELECT source_id FROM model_syncs WHERE model_id=?)", (model_id,))}
    out = {}
    for r in rows:
        e = json.loads(r["data_json"])
        e.update(source_id=r["source_id"], source=names.get(r["source_id"], ""))
        out[str(r["node"])] = e
    return out
