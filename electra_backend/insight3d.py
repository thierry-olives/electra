"""EtapX 3DInsight: 3D layout models (glTF 2.0 binary, .glb).

A GLB file is read here without any dependency: 12-byte header, a JSON chunk
(the glTF document) and an optional BIN chunk (the geometry). The server keeps
the file as is (the browser draws it, static/insight_module.js) and extracts a
structured summary used by the UI and, later, by the analysis tools:

- the node tree of the default scene (name, parent, mesh, triangle count),
- the world-space bounding box of every node, from the POSITION accessors'
  min / max (mandatory in glTF 2.0) and the node transforms,
- the materials, the totals, the generator and the required extensions.

Geometry compressed with Draco or meshopt cannot be drawn by the built-in
viewer: the summary says so (``unsupported``) instead of failing silently.
glTF units are metres, +Y up.
"""

from __future__ import annotations

import json
import struct

from .errors import ApiError
from . import errors as E

MAGIC = 0x46546C67  # b"glTF"
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
MAX_BYTES = 200 * 1024 * 1024
NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}  # normalised integer component types
UNSUPPORTED_EXT = {
    "KHR_draco_mesh_compression": "géométrie compressée Draco",
    "EXT_meshopt_compression": "géométrie compressée meshopt",
    "KHR_meshopt_compression": "géométrie compressée meshopt",
}


def _bad(msg: str):
    raise ApiError(E.VALIDATION_ERROR, msg)


def read_glb(data: bytes):
    """-> (gltf dict, bin bytes or b""). Raises ApiError on a malformed file."""
    if len(data) < 20:
        _bad("fichier trop court pour un GLB")
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != MAGIC:
        _bad("ce n'est pas un fichier GLB (glTF binaire)")
    if version != 2:
        _bad(f"glTF version {version} non prise en charge (version 2 attendue)")
    if length > len(data):
        _bad("fichier GLB tronqué")
    off, doc, binary = 12, None, b""
    while off + 8 <= length:
        clen, ctype = struct.unpack_from("<II", data, off)
        off += 8
        if off + clen > length:
            _bad("bloc GLB tronqué")
        chunk = data[off:off + clen]
        off += clen
        if ctype == CHUNK_JSON and doc is None:
            try:
                doc = json.loads(chunk.decode("utf-8").rstrip(" \x00"))
            except (UnicodeDecodeError, ValueError):
                _bad("bloc JSON du GLB illisible")
        elif ctype == CHUNK_BIN and not binary:
            binary = chunk
    if not isinstance(doc, dict):
        _bad("bloc JSON absent du GLB")
    if str((doc.get("asset") or {}).get("version", "")).split(".")[0] != "2":
        _bad("asset.version glTF 2.0 attendu")
    return doc, binary


# ---- 4x4 matrices, column-major like glTF ---------------------------------------------------
def _ident():
    return [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]


def _mul(a, b):
    out = [0.0] * 16
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4))
    return out


def _local(node):
    if isinstance(node.get("matrix"), list) and len(node["matrix"]) == 16:
        return [float(v) for v in node["matrix"]]
    tx, ty, tz = (node.get("translation") or [0, 0, 0])[:3]
    qx, qy, qz, qw = (node.get("rotation") or [0, 0, 0, 1])[:4]
    sx, sy, sz = (node.get("scale") or [1, 1, 1])[:3]
    r = [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy + qz * qw), 2 * (qx * qz - qy * qw),
         2 * (qx * qy - qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz + qx * qw),
         2 * (qx * qz + qy * qw), 2 * (qy * qz - qx * qw), 1 - 2 * (qx * qx + qy * qy)]
    return [r[0] * sx, r[1] * sx, r[2] * sx, 0, r[3] * sy, r[4] * sy, r[5] * sy, 0,
            r[6] * sz, r[7] * sz, r[8] * sz, 0, tx, ty, tz, 1]


def _apply(m, p):
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def _merge(a, b):
    if a is None:
        return b
    if b is None:
        return a
    return [[min(a[0][i], b[0][i]) for i in range(3)], [max(a[1][i], b[1][i]) for i in range(3)]]


def _box_world(m, lo, hi):
    pts = [_apply(m, (x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return [[min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]]


def _r(v):
    return [[round(x, 6) for x in v[0]], [round(x, 6) for x in v[1]]] if v else None


def summarize(doc: dict, bin_size: int = 0) -> dict:
    """Structured summary of a glTF document (see the module docstring)."""
    nodes = doc.get("nodes") or []
    meshes = doc.get("meshes") or []
    accessors = doc.get("accessors") or []
    materials = doc.get("materials") or []
    scenes = doc.get("scenes") or []
    si = doc.get("scene", 0)
    roots = list((scenes[si] if 0 <= si < len(scenes) else {}).get("nodes") or [])
    if not scenes:  # no scene: every node that is nobody's child is a root
        kids = {c for n in nodes for c in (n.get("children") or [])}
        roots = [i for i in range(len(nodes)) if i not in kids]

    def mesh_info(mi):
        tri, box, mats = 0, None, set()
        if not (0 <= mi < len(meshes)):
            return 0, None, mats
        for p in meshes[mi].get("primitives") or []:
            mode = p.get("mode", 4)
            pa = (p.get("attributes") or {}).get("POSITION")
            acc = accessors[pa] if isinstance(pa, int) and 0 <= pa < len(accessors) else None
            ia = p.get("indices")
            n = (accessors[ia]["count"] if isinstance(ia, int) and 0 <= ia < len(accessors) else (acc or {}).get("count", 0))
            tri += n // 3 if mode == 4 else max(0, n - 2) if mode in (5, 6) else 0
            if acc and isinstance(acc.get("min"), list) and isinstance(acc.get("max"), list):
                lo, hi = [float(v) for v in acc["min"][:3]], [float(v) for v in acc["max"][:3]]
                k = NORM.get(acc.get("componentType")) if acc.get("normalized") else None
                if k:  # quantised positions (KHR_mesh_quantization): min / max are raw integers
                    lo, hi = [max(v / k, -1.0) for v in lo], [max(v / k, -1.0) for v in hi]
                box = _merge(box, [lo, hi])
            if isinstance(p.get("material"), int):
                mats.add(p["material"])
        return tri, box, mats

    out_nodes, seen = [], set()
    total_tri, scene_box = 0, None

    def walk(i, parent, m_parent, depth):
        nonlocal total_tri, scene_box
        if not (0 <= i < len(nodes)) or i in seen or depth > 256:
            return None
        seen.add(i)
        n = nodes[i]
        m = _mul(m_parent, _local(n))
        entry = {"index": i, "name": str(n.get("name") or ""), "parent": parent, "children": [],
                 "mesh": n.get("mesh") if isinstance(n.get("mesh"), int) else None, "triangles": 0, "bbox": None}
        props = node_props(n, meshes)
        if props:  # the properties of the object (glTF extras: "semantique.typeObjet"...), for the tag rules
            entry["props"] = props
        if entry["mesh"] is not None:
            tri, box, mats = mesh_info(entry["mesh"])
            entry["triangles"] = tri
            entry["materials"] = sorted(mats)
            if box:
                entry["bbox"] = _box_world(m, *box)
            if not entry["name"] and 0 <= entry["mesh"] < len(meshes):
                entry["name"] = str(meshes[entry["mesh"]].get("name") or "")
        out_nodes.append(entry)
        own_box = entry["bbox"]
        for c in n.get("children") or []:
            ce = walk(c, i, m, depth + 1)
            if ce:
                entry["children"].append(c)
                entry["subtree_triangles"] = entry.get("subtree_triangles", entry["triangles"]) + ce.get("subtree_triangles", ce["triangles"])
                own_box = _merge(own_box, ce.get("subtree_bbox") or ce["bbox"])
        entry["subtree_bbox"] = own_box
        total_tri += entry["triangles"]
        return entry

    for r in roots:
        walk(r, None, _ident(), 0)
    for e in out_nodes:
        if e["parent"] is None:
            scene_box = _merge(scene_box, e.get("subtree_bbox"))
        e["bbox"] = _r(e["bbox"])
        e["subtree_bbox"] = _r(e.get("subtree_bbox"))
        e.setdefault("subtree_triangles", e["triangles"])
    out_nodes.sort(key=lambda e: e["index"])
    required = [str(x) for x in doc.get("extensionsRequired") or []]
    used = [str(x) for x in doc.get("extensionsUsed") or []]
    unsupported = [f"{x} ({UNSUPPORTED_EXT[x]})" for x in required if x in UNSUPPORTED_EXT]
    size = None
    if scene_box:
        size = [round(scene_box[1][k] - scene_box[0][k], 6) for k in range(3)]
    asset = doc.get("asset") or {}
    return {
        "generator": str(asset.get("generator") or ""),
        "copyright": str(asset.get("copyright") or ""),
        "roots": [r for r in roots if r in seen],
        "nodes": out_nodes,
        "counts": {"nodes": len(nodes), "meshes": len(meshes), "materials": len(materials),
                   "named_nodes": sum(1 for e in out_nodes if e["name"]),
                   "mesh_nodes": sum(1 for e in out_nodes if e["mesh"] is not None),
                   "triangles": total_tri, "textures": len(doc.get("textures") or []), "bin_bytes": bin_size},
        "materials": [{"index": i, "name": str(m.get("name") or ""),
                       "color": [round(float(c), 4) for c in ((m.get("pbrMetallicRoughness") or {}).get("baseColorFactor") or [1, 1, 1, 1])][:4]}
                      for i, m in enumerate(materials)],
        "bbox": _r(scene_box),
        "size": size,
        "units": "m",
        "up": "+Y",
        "extensions_required": required,
        "extensions_used": used,
        "unsupported": unsupported,
        "animations": _animations(doc),
        "props": True,  # the nodes carry their properties (extras) -- older summaries: see props_of_glb
    }


PROPS_MAX, PROP_LEN = 60, 200


def _flatten(value, prefix: str, out: dict, depth: int = 0):
    """The extras of a glTF object as dotted keys: {"semantique": {"typeObjet": "X"}} -> {"semantique.typeObjet": "X"}
    (lists: their values joined by " | "; at most PROPS_MAX keys of PROP_LEN characters)."""
    if len(out) >= PROPS_MAX or depth > 6:
        return
    if isinstance(value, dict):
        for k, v in value.items():
            _flatten(v, f"{prefix}.{k}" if prefix else str(k), out, depth + 1)
    elif isinstance(value, list):
        if all(not isinstance(v, (dict, list)) for v in value):
            if prefix:
                out[prefix[:120]] = " | ".join("" if v is None else str(v) for v in value)[:PROP_LEN]
        else:
            for k, v in enumerate(value):
                _flatten(v, f"{prefix}.{k}", out, depth + 1)
    elif prefix and value is not None:
        out[prefix[:120]] = (("true" if value else "false") if isinstance(value, bool) else str(value))[:PROP_LEN]


def node_props(n: dict, meshes: list) -> dict:
    """The properties of a node: its extras, then those of its mesh for the keys it has not (exporters put the
    custom properties on one or the other)."""
    out = {}
    _flatten(n.get("extras") if isinstance(n.get("extras"), dict) else {}, "", out)
    mi = n.get("mesh")
    if isinstance(mi, int) and 0 <= mi < len(meshes) and isinstance(meshes[mi].get("extras"), dict):
        more = {}
        _flatten(meshes[mi]["extras"], "", more)
        for k, v in more.items():
            if k not in out and len(out) < PROPS_MAX:
                out[k] = v
    return out


def props_of_glb(data: bytes) -> dict:
    """{node index: properties} of a GLB (the models analysed before the properties were kept)."""
    doc, _bin = read_glb(data)
    nodes, meshes = doc.get("nodes") or [], doc.get("meshes") or []
    out = {}
    for i, n in enumerate(nodes):
        p = node_props(n, meshes) if isinstance(n, dict) else {}
        if p:
            out[i] = p
    return out


def _animations(doc: dict) -> list:
    """The animations of the file: name, duration (s, from the input accessors' max), animated
    nodes and paths. Morph-target weights are listed but not played by the viewer."""
    accessors = doc.get("accessors") or []
    out = []
    for i, a in enumerate(doc.get("animations") or []):
        samplers = a.get("samplers") or []
        dur, targets, paths = 0.0, set(), set()
        for ch in a.get("channels") or []:
            tgt = ch.get("target") or {}
            if isinstance(tgt.get("node"), int):
                targets.add(tgt["node"])
            if tgt.get("path"):
                paths.add(str(tgt["path"]))
            si = ch.get("sampler")
            if isinstance(si, int) and 0 <= si < len(samplers):
                ia = samplers[si].get("input")
                acc = accessors[ia] if isinstance(ia, int) and 0 <= ia < len(accessors) else {}
                mx = acc.get("max")
                if isinstance(mx, list) and mx:
                    dur = max(dur, float(mx[0]))
        out.append({"index": i, "name": str(a.get("name") or ""), "duration": round(dur, 4),
                    "channels": len(a.get("channels") or []), "nodes": sorted(targets), "paths": sorted(paths)})
    return out


def clean_views(views) -> list:
    """Viewpoints saved with a model (EtapX 3DInsight): validated, at most 200."""
    if not isinstance(views, list):
        _bad("views must be a list")
    if len(views) > 200:
        _bad("200 points de vue au plus")
    out = []

    def num(v, lo=-1e7, hi=1e7):
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not (lo <= float(v) <= hi):
            _bad("point de vue : nombre invalide")
        return float(v)

    for v in views:
        if not isinstance(v, dict):
            _bad("point de vue invalide")
        tgt = v.get("target")
        if not (isinstance(tgt, list) and len(tgt) == 3):
            _bad("point de vue : target [x, y, z] attendu")
        out.append({"id": str(v.get("id") or f"v{len(out) + 1}")[:40], "name": str(v.get("name") or "").strip()[:120] or f"Vue {len(out) + 1}",
                    "mode": "walk" if v.get("mode") == "walk" else "orbit", "target": [num(c) for c in tgt],
                    "dist": num(v.get("dist", 1), 1e-6, 1e7), "yaw": num(v.get("yaw", 0)), "pitch": num(v.get("pitch", 0), -2, 2),
                    **({"fov": num(v["fov"], 0.05, 3)} if v.get("fov") is not None else {})})
    return out


def clean_links(links) -> list:
    """Objects of a model linked to another model of the base (EtapX 3DInsight: the detailed model of a
    cabinet / machine of a layout): [{node, name, model_id}], at most 5000, one per node."""
    if not isinstance(links, list):
        _bad("links must be a list")
    if len(links) > 5000:
        _bad("5000 liaisons au plus")
    out, seen = [], set()
    for ln in links:
        if not isinstance(ln, dict):
            _bad("liaison invalide")
        node, mid = ln.get("node"), ln.get("model_id")
        if not isinstance(node, int) or isinstance(node, bool) or node < 0 or not isinstance(mid, str) or not mid.strip():
            _bad("liaison : node (entier) et model_id attendus")
        if node in seen:
            continue
        seen.add(node)
        out.append({"node": node, "name": str(ln.get("name") or "")[:200], "model_id": mid.strip()[:80]})
    return out


def analyse_glb(data: bytes) -> dict:
    if len(data) > MAX_BYTES:
        _bad(f"fichier > {MAX_BYTES // (1024 * 1024)} Mo")
    doc, binary = read_glb(data)
    return summarize(doc, len(binary))

