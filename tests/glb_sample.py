"""A small industrial layout as a GLB (glTF 2.0 binary), built in memory for
the EtapX 3DInsight tests: a hall with an electrical cabinet, a motor + pump
skid on a frame and a pipe. Boxes only, with normals and uint16 indices;
the node transforms use translation, rotation (quaternion), scale and a
matrix, and one node takes its name from its mesh."""

import json
import math
import struct


def _box(sx, sy, sz):
    """Unit-centred box of size sx, sy, sz -> (positions, normals, indices)."""
    hx, hy, hz = sx / 2, sy / 2, sz / 2
    faces = [((1, 0, 0), [(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)]),
             ((-1, 0, 0), [(-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz), (-hx, -hy, -hz)]),
             ((0, 1, 0), [(-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz)]),
             ((0, -1, 0), [(-hx, -hy, hz), (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz)]),
             ((0, 0, 1), [(hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz), (-hx, -hy, hz)]),
             ((0, 0, -1), [(-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz)])]
    pos, nor, idx = [], [], []
    for n, quad in faces:
        b = len(pos)
        pos += quad
        nor += [n] * 4
        idx += [b, b + 1, b + 2, b, b + 2, b + 3]
    return pos, nor, idx


def build_sample_glb(extensions_required=None, cameras=False) -> bytes:
    shapes = [  # mesh name, size, material
        ("Sol", (20, 0.2, 12), 0),
        ("Armoire", (1.2, 2.0, 0.5), 1),
        ("Moteur", (0.8, 0.5, 0.5), 2),
        ("Pompe", (0.6, 0.6, 0.5), 3),
        ("Chassis", (2.4, 0.15, 1.0), 4),
        ("Tuyau", (4.0, 0.2, 0.2), 3),
    ]
    blob = bytearray()
    views, accessors, meshes = [], [], []

    def add_view(data: bytes, target):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        blob.extend(data)
        return len(views) - 1

    for name, size, mat in shapes:
        pos, nor, idx = _box(*size)
        pv = add_view(struct.pack(f"<{len(pos) * 3}f", *[c for p in pos for c in p]), 34962)
        nv = add_view(struct.pack(f"<{len(nor) * 3}f", *[c for p in nor for c in p]), 34962)
        iv = add_view(struct.pack(f"<{len(idx)}H", *idx), 34963)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": len(pos), "type": "VEC3",
                          "min": [-size[0] / 2, -size[1] / 2, -size[2] / 2], "max": [size[0] / 2, size[1] / 2, size[2] / 2]})
        accessors.append({"bufferView": nv, "componentType": 5126, "count": len(nor), "type": "VEC3"})
        accessors.append({"bufferView": iv, "componentType": 5123, "count": len(idx), "type": "SCALAR"})
        a = len(accessors) - 3
        meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": a, "NORMAL": a + 1}, "indices": a + 2, "material": mat}]})

    s45 = math.sin(math.radians(45) / 2)
    c45 = math.cos(math.radians(45) / 2)
    nodes = [
        {"name": "Atelier", "children": [1, 2, 3, 7]},
        {"name": "Sol", "mesh": 0, "translation": [0, -0.1, 0]},
        {"name": "=A1+CAB1 Armoire électrique", "mesh": 1, "translation": [-6, 1.0, -4]},
        {"name": "Skid pompe P1", "translation": [2, 0, 0], "rotation": [0, s45, 0, c45], "children": [4, 5, 6]},
        {"name": "Châssis", "mesh": 4, "translation": [0, 0.075, 0]},
        {"name": "Moteur M1", "mesh": 2, "translation": [-0.6, 0.4, 0]},
        {"mesh": 3, "translation": [0.6, 0.45, 0]},  # unnamed node: takes the mesh name "Pompe"
        {"name": "Tuyauterie", "mesh": 5, "matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 5, 0.45, 2, 1]},
    ]
    materials = [{"name": "Béton", "pbrMetallicRoughness": {"baseColorFactor": [0.62, 0.62, 0.6, 1]}},
                 {"name": "RAL 7035", "pbrMetallicRoughness": {"baseColorFactor": [0.84, 0.85, 0.83, 1]}},
                 {"name": "Bleu moteur", "pbrMetallicRoughness": {"baseColorFactor": [0.12, 0.3, 0.62, 1]}},
                 {"name": "Inox", "pbrMetallicRoughness": {"baseColorFactor": [0.7, 0.72, 0.75, 1], "metallicFactor": 1}},
                 {"name": "Jaune", "pbrMetallicRoughness": {"baseColorFactor": [0.95, 0.75, 0.1, 1]}}]

    # animations: the motor slides back and forth (LINEAR translation), the pump turns about Y
    # (LINEAR rotation, slerp), the cabinet rises and comes back (CUBICSPLINE translation)
    def anim_acc(values, typ, with_bounds=False):
        flat = [c for v in values for c in (v if isinstance(v, (list, tuple)) else [v])]
        v = add_view(struct.pack(f"<{len(flat)}f", *flat), None)
        del views[v]["target"]
        a = {"bufferView": v, "componentType": 5126, "count": len(values), "type": typ}
        if with_bounds:
            a.update({"min": [min(values)], "max": [max(values)]})
        accessors.append(a)
        return len(accessors) - 1

    def q_y(deg):
        h = math.radians(deg) / 2
        return [0.0, math.sin(h), 0.0, math.cos(h)]

    t3 = anim_acc([0.0, 1.0, 2.0], "SCALAR", True)
    slide = anim_acc([[-0.6, 0.4, 0], [0.4, 0.4, 0], [-0.6, 0.4, 0]], "VEC3")
    t5 = anim_acc([0.0, 1.0, 2.0, 3.0, 4.0], "SCALAR", True)
    turn = anim_acc([q_y(0), q_y(90), q_y(180), q_y(270), q_y(360)], "VEC4")
    t2 = anim_acc([0.0, 2.0], "SCALAR", True)
    lift = anim_acc([[0, 0, 0], [-6, 1.0, -4], [0, 0, 0], [0, 0, 0], [-6, 1.5, -4], [0, 0, 0]], "VEC3")  # in, value, out
    animations = [
        {"name": "Va-et-vient moteur", "samplers": [{"input": t3, "output": slide}],
         "channels": [{"sampler": 0, "target": {"node": 5, "path": "translation"}}]},
        {"name": "Rotation pompe", "samplers": [{"input": t5, "output": turn, "interpolation": "LINEAR"}],
         "channels": [{"sampler": 0, "target": {"node": 6, "path": "rotation"}}]},
        {"name": "Levage armoire", "samplers": [{"input": t2, "output": lift, "interpolation": "CUBICSPLINE"}],
         "channels": [{"sampler": 0, "target": {"node": 2, "path": "translation"}}]},
    ]
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "EtapX tests"}, "scene": 0, "scenes": [{"name": "Atelier", "nodes": [0]}],
           "nodes": nodes, "meshes": meshes, "materials": materials, "accessors": accessors, "animations": animations,
           "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    if cameras:  # the views the model was exported with (glTF cameras, looking down the node's -Z)
        k = len(nodes)
        doc["cameras"] = [{"name": "Entrée atelier", "type": "perspective", "perspective": {"yfov": 0.5, "znear": 0.1, "aspectRatio": 1.6}},
                          {"name": "Vue de dessus", "type": "orthographic", "orthographic": {"xmag": 9, "ymag": 6, "znear": 0.1, "zfar": 100}}]
        nodes.append({"name": "Cam entrée", "camera": 0, "translation": [0, 2, 12]})
        # rotation -90° about X: looking straight down, local +Y (screen up) -> world -Z
        nodes.append({"name": "Cam dessus", "camera": 1, "translation": [0, 25, 0], "rotation": [-0.70710678, 0, 0, 0.70710678]})
        doc["scenes"][0]["nodes"] = [0, k, k + 1]
    if extensions_required:
        doc["extensionsUsed"] = list(extensions_required)
        doc["extensionsRequired"] = list(extensions_required)
    js = json.dumps(doc).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))



def build_variant_glb() -> bytes:
    """Other layouts of the same data, as exporters write them: interleaved
    position + normal (byteStride), no indices, no normals, uint8 and uint32
    indices, quantised positions (KHR_mesh_quantization, normalised uint16),
    a textured material. Four boxes of 12 triangles each, side by side."""
    pos, nor, idx = _box(1, 1, 1)
    blob = bytearray()
    views, accessors, meshes = [], [], []

    def add(data: bytes, **extra):
        while len(blob) % 4:
            blob.append(0)
        views.append(dict({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}, **extra))
        blob.extend(data)
        return len(views) - 1

    def acc(view, ctype, count, typ, **extra):
        accessors.append(dict({"bufferView": view, "componentType": ctype, "count": count, "type": typ}, **extra))
        return len(accessors) - 1

    mm = {"min": [-0.5, -0.5, -0.5], "max": [0.5, 0.5, 0.5]}
    # 1. interleaved position + normal, no indices (36 vertices)
    flat = [i for i in idx]
    inter = b"".join(struct.pack("<6f", *pos[i], *nor[i]) for i in flat)
    v = add(inter, byteStride=24, target=34962)
    p1 = acc(v, 5126, 36, "VEC3", **mm)
    accessors.append({"bufferView": v, "byteOffset": 12, "componentType": 5126, "count": 36, "type": "VEC3"})
    meshes.append({"name": "Entrelacé", "primitives": [{"attributes": {"POSITION": p1, "NORMAL": p1 + 1}, "material": 0}]})
    # 2. no normals, uint8 indices
    pv = acc(add(struct.pack(f"<{len(pos) * 3}f", *[c for q in pos for c in q])), 5126, len(pos), "VEC3", **mm)
    iv = acc(add(struct.pack(f"<{len(idx)}B", *idx)), 5121, len(idx), "SCALAR")
    meshes.append({"name": "Sans normales", "primitives": [{"attributes": {"POSITION": pv}, "indices": iv, "material": 1}]})
    # 3. uint32 indices, textured material (texture not drawn)
    iv32 = acc(add(struct.pack(f"<{len(idx)}I", *idx)), 5125, len(idx), "SCALAR")
    meshes.append({"name": "Index 32 bits", "primitives": [{"attributes": {"POSITION": pv}, "indices": iv32, "material": 2}]})
    # 4. quantised positions: normalised uint16 in [0, 1] (scaled by the node)
    qpos = [tuple(int(round((c + 0.5) * 65535)) for c in q) for q in pos]
    qv = acc(add(b"".join(struct.pack("<3H", *q) + b"\0\0" for q in qpos), byteStride=8), 5123, len(qpos), "VEC3",
             normalized=True, min=[0, 0, 0], max=[65535, 65535, 65535])
    ivq = acc(add(struct.pack(f"<{len(idx)}H", *idx)), 5123, len(idx), "SCALAR")
    meshes.append({"name": "Quantifié", "primitives": [{"attributes": {"POSITION": qv}, "indices": ivq, "material": 1}]})
    while len(blob) % 4:
        blob.append(0)
    nodes = [{"name": "Variantes", "children": [1, 2, 3, 4]},
             {"name": "A", "mesh": 0, "translation": [-3, 0.5, 0]},
             {"name": "B", "mesh": 1, "translation": [-1, 0.5, 0]},
             {"name": "C", "mesh": 2, "translation": [1, 0.5, 0]},
             {"name": "D", "mesh": 3, "translation": [2.5, 0, -0.5]}]
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes, "meshes": meshes,
           "materials": [{"name": "Rouge", "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.1, 0.1, 1]}},
                         {"name": "Vert", "pbrMetallicRoughness": {"baseColorFactor": [0.1, 0.6, 0.2, 1]}},
                         {"name": "Texturé", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
           "textures": [{"source": 0}], "images": [{"mimeType": "image/png", "uri": "data:image/png;base64,"}],
           "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))

if __name__ == "__main__":  # write tests/fixtures/atelier_demo.glb
    import os
    out = os.path.join(os.path.dirname(__file__), "fixtures", "atelier_demo.glb")
    with open(out, "wb") as f:
        f.write(build_sample_glb())
    print(out)


def build_boxes_glb(items) -> bytes:
    """A GLB of boxes: items = [(name or None, size or None, translation, extras or None, [children...]), ...]
    (nodes numbered depth first, in the order given)."""
    blob = bytearray()
    views, accessors, meshes, nodes = [], [], [], []

    def add_view(data: bytes, target):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        blob.extend(data)
        return len(views) - 1

    def mesh(size):
        pos, nor, idx = _box(*size)
        pv = add_view(struct.pack(f"<{len(pos) * 3}f", *[c for p in pos for c in p]), 34962)
        nv = add_view(struct.pack(f"<{len(nor) * 3}f", *[c for p in nor for c in p]), 34962)
        iv = add_view(struct.pack(f"<{len(idx)}H", *idx), 34963)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": len(pos), "type": "VEC3",
                          "min": [-s / 2 for s in size], "max": [s / 2 for s in size]})
        accessors.append({"bufferView": nv, "componentType": 5126, "count": len(nor), "type": "VEC3"})
        accessors.append({"bufferView": iv, "componentType": 5123, "count": len(idx), "type": "SCALAR"})
        a = len(accessors) - 3
        meshes.append({"primitives": [{"attributes": {"POSITION": a, "NORMAL": a + 1}, "indices": a + 2}]})
        return len(meshes) - 1

    def add(it):
        name, size, tr, extras, kids = it
        i = len(nodes)
        nd = {"translation": list(tr)}
        if name:
            nd["name"] = name
        if size:
            nd["mesh"] = mesh(size)
        if extras:
            nd["extras"] = extras
        nodes.append(nd)
        ch = [add(k) for k in kids]
        if ch:
            nd["children"] = ch
        return i
    roots = [add(it) for it in items]
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "EtapX tests"}, "scene": 0, "scenes": [{"nodes": roots}],
           "nodes": nodes, "meshes": meshes, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
