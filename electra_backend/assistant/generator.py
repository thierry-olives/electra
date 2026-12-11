"""CircuitSpec -> model mutations (deterministic).

Runs inside a pipeline mutation handler, i.e. on the pipeline's scratch
copy of the project: every step below uses qet_parser's own domain
operations (embed a definition, create a folio, place a symbol, link
master/slave, connect two terminals), so every structural invariant
still applies -- a terminal already at capacity, a slave with another
master, a cross-folio wire all raise STRUCTURAL_CONFLICT and abort the
whole command with no revision.
"""

from __future__ import annotations

from typing import Optional

import xml.etree.ElementTree as ET

from qet_parser import folio as F
from qet_parser import links
from qet_parser.layout import terminal_scene_point
from qet_parser.native import embed_definition
from qet_parser.model import Project, QetParseError

from . import library, recipes


def used_labels(project: Project) -> set:
    return {dev.reference for _, dev in project._all_devices() if dev.reference}


def generate(project: Project, recipe_id: str, params: dict, diagram_id: Optional[str] = None,
             folio_fields: Optional[dict] = None) -> dict:
    spec = recipes.build(recipe_id, params or {}, used_labels(project))
    return apply_spec(project, spec, diagram_id=diagram_id, folio_fields=folio_fields)


def apply_spec(project: Project, spec: recipes.CircuitSpec, diagram_id: Optional[str] = None,
               folio_fields: Optional[dict] = None) -> dict:
    # 1. symbols: embed each real definition once (QET does the same on drop)
    type_uri = {}
    for role in sorted({d.role for d in spec.devices}):
        type_uri[role] = embed_definition(project, library.get(role).path, library.definition_xml(role))

    # 2. folios
    if diagram_id is not None and len(spec.folios) != 1:
        raise QetParseError(f"invalid diagram_id: recipe '{spec.recipe}' draws {len(spec.folios)} folios; "
                            "omit diagram_id to create them")
    folio_ids, created_folios = {}, []
    for fs in spec.folios:
        if diagram_id is not None:
            d = project._diagram_of(diagram_id)
            if d.devices:
                raise QetParseError(f"STRUCTURAL_CONFLICT: folio {diagram_id} is not empty; "
                                    "generate on a new folio (omit diagram_id) or clear it first")
        else:
            d, _ = F.create_diagram(project, fs.title, None, folio_fields or None)
            created_folios.append(d)
        folio_ids[fs.key] = d
    if diagram_id is not None and not folio_ids[spec.folios[0].key].title:
        folio_ids[spec.folios[0].key].title = spec.folios[0].title

    # 3. symbols on folios
    devices = {}
    for ds in spec.devices:
        d = folio_ids[ds.folio]
        infos = dict(ds.informations)
        dev = project.create_device(d.id, type_uri[ds.role], x=ds.x, y=ds.y, label=ds.label, informations=infos)
        sym = library.get(ds.role)
        if sym.prefix and ds.label:
            dev.prefix = sym.prefix
        devices[ds.key] = (dev, ds)

    # 4. cross-references (coil -> power poles / aux contacts, overload -> 95-96)
    by_master = {}
    for key, (dev, ds) in devices.items():
        if ds.master:
            if ds.master not in devices:
                raise QetParseError(f"recipe error: {key} refers to unknown master {ds.master}")
            by_master.setdefault(ds.master, []).append(dev.id)
    for master_key, slave_ids in by_master.items():
        links.link_master_slaves(project, devices[master_key][0].id, slave_ids)

    # 5. wiring: each net is a daisy chain a-b, b-c... (see collection.DEFINED_TERMINAL_CAPACITY)
    conductors = []
    devices_by_id = {dev.id: dev for dev, _ in devices.values()}
    for net in spec.nets:
        terms = [_terminal(devices, m) for m in net.members]
        props = dict(net.properties)
        via = props.pop("via", None)
        lane = props.pop("lane", None)
        for (ta, ma), (tb, mb) in zip(terms, terms[1:]):
            cond = project.connect(ta, tb)
            cond.attrs.update(props)
            dev_a, dev_b = devices_by_id[ta.device_id], devices_by_id[tb.device_id]
            pts = route(terminal_scene_point(dev_a, ta), _ori(dev_a, ta),
                        terminal_scene_point(dev_b, tb), _ori(dev_b, tb),
                        via if len(terms) == 2 else None, lane)
            cond.passthrough_children = [ch for ch in cond.passthrough_children if ch.tag != "segment"]
            cond.passthrough_children.extend(segments(pts))
            conductors.append({"id": cond.id, "net": net.name.split("#")[0], "from": ma, "to": mb})

    # 6. result
    dev_rows = [{"key": k.split("#")[0], "id": dev.id, "label": links.effective_label(project, dev) or "",
                 "role": ds.role, "diagram_id": dev.diagram_id} for k, (dev, ds) in devices.items()]
    folios = [{"id": d.id, "title": d.title} for d in folio_ids.values()]
    entity_ids = [r["id"] for r in dev_rows]
    labels = sorted({r["label"] for r in dev_rows if r["label"]}, key=_natural)
    data = {
        "recipe": spec.recipe,
        "folios": folios,
        "devices": dev_rows,
        "conductor_count": len(conductors),
        "labels": labels,
        "notes": spec.notes,
        "notes_en": spec.notes_en,
        "summary": (f"{recipes.get(spec.recipe).name}: {len(folios)} folio(s), {len(dev_rows)} symboles, "
                    f"{len(conductors)} conducteurs ({', '.join(labels)})"),
        "summary_en": (f"{recipes.NAMES_EN.get(spec.recipe, recipes.get(spec.recipe).name)}: {len(folios)} folio(s), "
                       f"{len(dev_rows)} symbols, {len(conductors)} conductors ({', '.join(labels)})"),
    }
    diff = ([{"op": "create", "entity": "Folio", "id": d.id, "after": {"title": d.title}} for d in created_folios]
            + [{"op": "create", "entity": "Device", "id": r["id"], "after": r} for r in dev_rows]
            + [{"op": "create", "entity": "Conductor", "id": c["id"], "after": c} for c in conductors])
    return {"data": data, "diff": diff, "scope": {"entity_ids": entity_ids},
            "changes": len(dev_rows) + len(conductors) + len(created_folios)}


def _terminal(devices: dict, member: str):
    key, _, port = member.rpartition(".")
    if key not in devices:
        raise QetParseError(f"recipe error: net member {member} refers to unknown device {key}")
    dev, ds = devices[key]
    idx = library.port_index(ds.role, port)
    if idx >= len(dev.terminals):
        raise QetParseError(f"recipe error: {member} -> terminal {idx} missing on {dev.id}")
    return dev.terminals[idx], f"{ds.label or key.split('#')[0]}.{port}"


def _natural(s):
    import re
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", s)]


# ------------------------------------------------------------ routing
#
# Generated conductors carry an explicit orthogonal <segment> path, so
# the folio looks the same in Electra and in QElectroTech (QET would
# otherwise compute its own default route on open). The path starts at
# terminal 1's end point, the rule verified on the QET corpus (Agent 4).

_DIR = {0: (0, -1), 1: (1, 0), 2: (0, 1), 3: (-1, 0)}
STUB = 10.0


def _ori(dev, t) -> int:
    return (t.orientation + dev.orientation) % 4


def route(a, oa, b, ob, via=None, lane=None) -> list:
    (xa, ya), (xb, yb) = a, b
    if via:
        pts = [a]
        for p in list(via) + [b]:
            px, py = pts[-1]
            if px != p[0] and py != p[1]:
                pts.append((p[0], py))
            pts.append(tuple(p))
        return _clean(pts)
    va, vb = oa in (0, 2), ob in (0, 2)
    if va and vb:
        if abs(xa - xb) < 0.01:
            return _clean([a, b])
        if lane is not None:
            mid = float(lane)
        elif oa == 0 and ob == 0:
            mid = min(ya, yb) - STUB
        elif oa == 2 and ob == 2:
            mid = max(ya, yb) + STUB
        else:
            mid = (ya + yb) / 2
        return _clean([a, (xa, mid), (xb, mid), b])
    if not va and not vb:
        if abs(ya - yb) < 0.01:
            return _clean([a, b])
        if oa == 1 and ob == 1:
            mid = max(xa, xb) + STUB
        elif oa == 3 and ob == 3:
            mid = min(xa, xb) - STUB
        else:
            mid = (xa + xb) / 2
        return _clean([a, (mid, ya), (mid, yb), b])
    if not va and vb:  # horizontal leaving a, vertical arriving at b
        arrives_ok = (ob == 0 and ya <= yb) or (ob == 2 and ya >= yb)
        if arrives_ok:
            return _clean([a, (xb, ya), b])
        dx, _ = _DIR[oa]
        lane = yb - STUB if ob == 0 else yb + STUB
        return _clean([a, (xa + dx * STUB, ya), (xa + dx * STUB, lane), (xb, lane), b])
    return list(reversed(route(b, ob, a, oa)))


def _clean(pts) -> list:
    out = []
    for p in pts:
        p = (round(p[0], 2), round(p[1], 2))
        if out and p == out[-1]:
            continue
        if len(out) >= 2 and (out[-2][0] == out[-1][0] == p[0] or out[-2][1] == out[-1][1] == p[1]):
            out[-1] = p
            continue
        out.append(p)
    return out


def segments(pts) -> list:
    segs = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if x1 != x2:
            segs.append(ET.Element("segment", {"length": _n(x2 - x1), "orientation": "horizontal"}))
        elif y1 != y2:
            segs.append(ET.Element("segment", {"length": _n(y2 - y1), "orientation": "vertical"}))
    return segs


def _n(v) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:.2f}"
