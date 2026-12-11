"""Folio geometry for interactive clients (the web canvas).

get_folio_layout() returns, in QET scene coordinates:
* the border/grid (so the client draws the real folio frame),
* for every device: position, orientation, its symbol's drawing
  primitives from the embedded collection definition (local
  coordinates, the same compact shape as static/symbols_catalog.json:
  {"t": "line"|"rect"|"ellipse"|"arc"|"polygon"|"text", ...}) and the
  scene point of each terminal,
* for every conductor: its polyline (saved <segment> path when present
  and still consistent, otherwise a simple orthogonal route).

Devices whose type has no definition in the project (e.g. created from
the frontend's own symbol catalog) come back with primitives=None and
terminal points=None: the client draws them from its catalog instead.
"""

from __future__ import annotations

from .collection import DOCK_OFFSET
from .folio import COLUMNS_HEADER_HEIGHT, MARGIN, ROWS_HEADER_WIDTH, border_of, folio_label, inside_border_rect
from .links import effective_label
from .element_texts import list_device_texts
from .singleline import get_singleline, marks
from .model import Project

TITLEBLOCK_HEIGHT = 50.0


def _f(el, k, default=0.0):
    try:
        return float(el.get(k, default))
    except (TypeError, ValueError):
        return default


def rotate(x, y, orientation):
    for _ in range(orientation % 4):
        x, y = -y, x
    return x, y


def terminal_scene_point(dev, t):
    ox, oy = DOCK_OFFSET.get(t.orientation, (0, 0))
    x, y = rotate(t.x - ox, t.y - oy, dev.orientation)
    return dev.x + x, dev.y + y


def definition_primitives(definition) -> list:
    out = []
    desc = definition.xml.find("description") if definition is not None and definition.xml is not None else None
    if desc is None:
        return out
    for p in desc:
        t = p.tag
        if t == "line":
            out.append({"t": "line", "x1": _f(p, "x1"), "y1": _f(p, "y1"), "x2": _f(p, "x2"), "y2": _f(p, "y2")})
        elif t == "rect":
            out.append({"t": "rect", "x": _f(p, "x"), "y": _f(p, "y"), "w": _f(p, "width"), "h": _f(p, "height")})
        elif t == "ellipse":
            out.append({"t": "ellipse", "x": _f(p, "x"), "y": _f(p, "y"), "w": _f(p, "width"), "h": _f(p, "height")})
        elif t == "circle":
            d = _f(p, "diameter")
            out.append({"t": "ellipse", "x": _f(p, "x"), "y": _f(p, "y"), "w": d, "h": d})
        elif t == "arc":
            out.append({"t": "arc", "x": _f(p, "x"), "y": _f(p, "y"), "w": _f(p, "width"), "h": _f(p, "height"),
                        "start": _f(p, "start"), "angle": _f(p, "angle")})
        elif t == "polygon":
            pts, i = [], 1
            while p.get(f"x{i}") is not None:
                pts.append([_f(p, f"x{i}"), _f(p, f"y{i}")])
                i += 1
            out.append({"t": "polygon", "pts": pts, "closed": p.get("closed") != "false"})
        elif t == "text" and p.get("text"):
            out.append({"t": "text", "x": _f(p, "x"), "y": _f(p, "y"), "text": p.get("text"),
                        "size": _f(p, "size", 9) or 9, "rotation": _f(p, "rotation")})
    return out


def conductor_points(c, terminals: dict):
    """Polyline for a conductor, or None when an end has no geometry."""
    a, b = terminals.get(c.terminal1_id), terminals.get(c.terminal2_id)
    if a is None or b is None:
        return None
    x, y = terminal_scene_point(*a)
    bx, by = terminal_scene_point(*b)
    segs = [s for s in c.passthrough_children if s.tag == "segment"]
    pts = [(x, y)]
    if segs:
        for s in segs:
            ln = _f(s, "length")
            if s.get("orientation") == "horizontal":
                x += ln
            else:
                y += ln
            pts.append((x, y))
        # a saved path that no longer ends on terminal 2 (device moved
        # outside QET) is replaced by an automatic route, as QET does
        if abs(x - bx) < 1.5 and abs(y - by) < 1.5:
            return [[round(px, 2), round(py, 2)] for px, py in pts]
        pts = [pts[0]]
    x, y = pts[0]
    if abs(x - bx) < 0.01 or abs(y - by) < 0.01:
        pts.append((bx, by))
    else:
        mid = (y + by) / 2
        pts += [(x, mid), (bx, mid), (bx, by)]
    return [[round(px, 2), round(py, 2)] for px, py in pts]


def get_folio_layout(project: Project, diagram_id: str) -> dict:
    d = project._diagram_of(diagram_id)
    b = border_of(d)
    left, top, w, h = inside_border_rect(d)
    has_geometry = {}
    terminals = {}
    devices = []
    for dev in d.devices:
        definition = project.definition_of(dev)
        geo = definition is not None and definition.xml is not None
        has_geometry[dev.id] = geo
        tlist = []
        for t in dev.terminals:
            pt = None
            if geo:
                terminals[t.id] = (dev, t)
                sx, sy = terminal_scene_point(dev, t)
                pt = [round(sx, 2), round(sy, 2)]
            tlist.append({"id": t.id, "name": t.name, "point": pt})
        devices.append({
            "id": dev.id,
            "x": dev.x,
            "y": dev.y,
            "orientation": dev.orientation,
            "label": effective_label(project, dev),
            "link_type": dev.link_type,
            "qet_type": dev.qet_type,
            "symbol_name": definition.display_name() if definition else None,
            "primitives": definition_primitives(definition) if geo else None,
            "bbox": ({"x0": -definition.hotspot_x, "y0": -definition.hotspot_y,
                      "x1": definition.width - definition.hotspot_x, "y1": definition.height - definition.hotspot_y}
                     if geo and definition.width else None),
            "terminals": tlist,
            "texts": list_device_texts(project, dev),
        })
    conductors = []
    from .conductor_look import appearance, text_placement
    from .potentials import compute_potentials

    pot_of = {}
    if any(str(c.attrs.get("onetextperfolio", "")).lower() in ("1", "true") for c in d.conductors):
        for pot in compute_potentials(project):
            for pc in pot["conductors"]:
                pot_of[pc.id] = pot["id"]
    pts_by_id = {c.id: conductor_points(c, terminals) for c in d.conductors}
    texts = text_placement([(c, pts_by_id[c.id]) for c in d.conductors], pot_of)
    for c in d.conductors:
        conductors.append({
            "id": c.id,
            "device1_id": c.device1_id, "terminal1_id": c.terminal1_id,
            "device2_id": c.device2_id, "terminal2_id": c.terminal2_id,
            "num": c.num,
            "color": c.attrs.get("color", ""),
            "points": (pts := pts_by_id[c.id]),
            "look": appearance(c),
            "text": texts[c.id],
            "type": c.conductor_type,
            "size": c.attrs.get("condsize", ""),
            "singleline": (sl := get_singleline(c)),
            "marks": marks(pts, sl) if pts else [],
        })
    return {
        "diagram_id": d.id,
        "title": d.title,
        "folio_label": folio_label(project, d),
        "border": {**b, "margin": MARGIN, "rows_header_width": ROWS_HEADER_WIDTH,
                   "columns_header_height": COLUMNS_HEADER_HEIGHT,
                   "inside": {"x": left, "y": top, "w": w, "h": h}},
        "width": MARGIN + w + (left - MARGIN) + MARGIN,
        "height": top + h + TITLEBLOCK_HEIGHT + MARGIN,
        "titleblock": {"y": top + h, "h": TITLEBLOCK_HEIGHT,
                       "fields": {k: d.attrs.get(k, "") for k in ("author", "date", "indexrev", "plant", "locmach")}},
        "grid_step": 10,
        "texts": __import__("qet_parser.annotations", fromlist=["x"]).list_texts(project, d.id),
        "shapes": __import__("qet_parser.annotations", fromlist=["x"]).list_shapes(project, d.id),
        "devices": devices,
        "conductors": conductors,
        "xrefs": __import__("qet_parser.xref_graphics", fromlist=["x"]).xref_items(project, d),
    }
