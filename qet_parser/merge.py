"""Merge folios: put the content of several folios side by side on ONE folio.

QElectroTech has no such command: a user must cut / paste each group of
elements by hand, fix the grid width, then delete the emptied folios --
and cross-folio references (coil on the control folio, poles on the
power folio) are easy to lose on the way. Here it is one operation:

* the first folio is the target; each following folio's content (elements,
  conductors with their saved <segment> paths, independent texts and
  shapes) is moved to the right of what is already there, shifted by a
  whole number of grid columns so everything stays on the grid;
* the target's border grows by as many columns as needed (the folio
  simply becomes wider -- QET prints it on a larger sheet or scaled);
* element uuids, terminal ids and master/slave links are untouched, so
  cross-references and folio reports keep working, and their "%f-%l%c"
  positions are recomputed from the new places;
* the emptied folios are removed and the remaining folios renumbered
  (QET's order = index + 1), and the old -> new ids are returned.

Conductors never cross folios in QET: every conductor already lives on
the same folio as both its ends, so it moves together with them.

share_supply=True then keeps ONE network supply per supply type: each
extra copy (the L1-L2-L3-PE arrival every merged power folio had) is
removed and its wires are re-attached to the same-named terminal of the
first one -- a distribution point, see collection.terminal_capacity --
by extending their saved path horizontally, which draws the common bus.
"""

from __future__ import annotations

import math
from typing import Optional

from .folio import MARGIN, ROWS_HEADER_WIDTH, _renumber_orders, border_of
from .layout import conductor_points, terminal_scene_point
from .model import Diagram, Project, QetParseError

GAP = 60.0  # free space kept between two merged contents (one default column)


def _content_x_range(diagram: Diagram):
    xs = []
    terms = {}
    for dev in diagram.devices:
        xs.append(dev.x)
        for t in dev.terminals:
            terms[t.id] = (dev, t)
            xs.append(terminal_scene_point(dev, t)[0])
    for c in diagram.conductors:
        pts = conductor_points(c, terms) or []
        xs.extend(p[0] for p in pts)
    for child in diagram.passthrough_children:
        if child.tag == "inputs":
            xs.extend(_num(i.get("x")) for i in child)
        elif child.tag == "shapes":
            for s in child:
                xs.extend((_num(s.get("x1")), _num(s.get("x2"))))
    if not xs:
        return None
    return min(xs) - 30.0, max(xs) + 30.0  # symbols and labels extend a bit beyond their anchor / terminals


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:.2f}"


def _shift_passthrough(src: Diagram, dst: Diagram, dx: float) -> int:
    moved = 0
    for tag, keys in (("inputs", ("x",)), ("shapes", ("x1", "x2"))):
        node = next((c for c in src.passthrough_children if c.tag == tag), None)
        if node is None or not len(node):
            continue
        target = next((c for c in dst.passthrough_children if c.tag == tag), None)
        if target is None:
            import xml.etree.ElementTree as ET

            target = ET.SubElement(ET.Element("tmp"), tag)
            dst.passthrough_children.append(target)
        for item in list(node):
            for k in keys:
                if item.get(k) is not None:
                    item.set(k, _fmt(_num(item.get(k)) + dx))
            node.remove(item)
            target.append(item)
            moved += 1
    return moved


SUPPLY_HINT = "110_network_supplies/"


def _segments(c):
    return [ch for ch in c.passthrough_children if ch.tag == "segment"]


def _extend_path(c, at_start: bool, delta: float) -> None:
    """Prepend (at_start) or append a horizontal run of `delta` to a saved path."""
    import xml.etree.ElementTree as ET

    segs = _segments(c)
    if not segs or abs(delta) < 0.01:
        return
    seg = segs[0] if at_start else segs[-1]
    if seg.get("orientation") == "horizontal":
        new_len = _num(seg.get("length")) + delta
        if abs(new_len) < 0.01:
            c.passthrough_children.remove(seg)
        else:
            seg.set("length", _fmt(new_len))
        return
    el = ET.Element("segment", {"length": _fmt(delta), "orientation": "horizontal"})
    idx = c.passthrough_children.index(seg)
    c.passthrough_children.insert(idx if at_start else idx + 1, el)


def share_supplies(diagram: Diagram) -> dict:
    supplies = sorted((d for d in diagram.devices if SUPPLY_HINT in (d.qet_type or "").lower()), key=lambda d: (d.x, d.y))
    by_type, removed, rewired, skipped = {}, [], 0, []
    for d in supplies:
        by_type.setdefault(d.qet_type, []).append(d)
    for lst in by_type.values():
        keep = lst[0]
        by_name = {t.name: t for t in keep.terminals}
        for extra in lst[1:]:
            if abs(extra.y - keep.y) > 0.01 or extra.orientation != keep.orientation:
                skipped.append(extra.id)  # not on the same line: left as it is
                continue
            dx = extra.x - keep.x
            ids = [t.id for t in extra.terminals]
            for c in diagram.conductors:
                for end in (1, 2):
                    if (c.device1_id if end == 1 else c.device2_id) != extra.id:
                        continue
                    et = extra.terminals[ids.index(c.terminal1_id if end == 1 else c.terminal2_id)]
                    nt = by_name.get(et.name) if et.name and et.name != "_" else None
                    nt = nt or keep.terminals[ids.index(et.id)]
                    if end == 1:
                        c.terminal1_id, c.device1_id = nt.id, keep.id
                        _extend_path(c, True, dx)
                    else:
                        c.terminal2_id, c.device2_id = nt.id, keep.id
                        _extend_path(c, False, -dx)
                    rewired += 1
            diagram.devices = [d for d in diagram.devices if d.id != extra.id]
            removed.append(extra.id)
    return {"removed_supplies": removed, "rewired_conductors": rewired, "skipped": skipped}


def merge_diagrams(project: Project, diagram_ids: list, title: Optional[str] = None,
                   share_supply: bool = False) -> dict:
    if not isinstance(diagram_ids, list) or len(diagram_ids) < 2:
        raise QetParseError("invalid diagram_ids: give at least two folios (the first one receives the others)")
    if len(set(diagram_ids)) != len(diagram_ids):
        raise QetParseError("invalid diagram_ids: a folio is listed twice")
    folios = [project._diagram_of(str(i)) for i in diagram_ids]  # raises "no such diagram"
    target, sources = folios[0], folios[1:]
    b = border_of(target)
    colsize = b["colsize"]
    left = MARGIN + (ROWS_HEADER_WIDTH if b["displayrows"] else 0.0)

    placed = []
    moved_devices = moved_conductors = moved_items = 0
    for src in sources:
        cur = _content_x_range(target)
        rng = _content_x_range(src)
        if rng is None:
            placed.append({"from": src.id, "title": src.title, "dx": 0, "empty": True})
            continue
        right_edge = cur[1] if cur else left
        dx = math.ceil((right_edge + GAP - rng[0]) / colsize) * colsize
        dx = max(dx, 0.0)
        # terminal ids are only unique within one folio (real files reuse
        # 0, 1, 2... on every folio): give the incoming terminals fresh
        # project-wide ids and remap their conductors, or the merged folio
        # would hold duplicate ids and wires would resolve to the wrong
        # terminals on the next load.
        n_terms = sum(len(dev.terminals) for dev in src.devices)
        new_tids = iter(project._next_local_terminal_id_block(n_terms))
        term_map = {}
        for dev in src.devices:
            for t in dev.terminals:
                nt = next(new_tids)
                term_map[t.id] = nt
                t.id = nt
        for c in src.conductors:
            c.terminal1_id = term_map.get(c.terminal1_id, c.terminal1_id)
            c.terminal2_id = term_map.get(c.terminal2_id, c.terminal2_id)
            c.id = f"{c.terminal1_id}-{c.terminal2_id}"
        for dev in src.devices:
            dev.x += dx
            dev.diagram_id = target.id
            target.devices.append(dev)
        for c in src.conductors:  # saved segments are relative to terminal 1: they move with it
            c.diagram_id = target.id
            target.conductors.append(c)
        moved_devices += len(src.devices)
        moved_conductors += len(src.conductors)
        moved_items += _shift_passthrough(src, target, dx)
        placed.append({"from": src.id, "title": src.title, "dx": dx, "devices": len(src.devices)})
        src.devices, src.conductors = [], []

    shared = share_supplies(target) if share_supply else None

    # widen the grid so every element stays inside the border (layout.outside_border)
    rng = _content_x_range(target)
    cols_before = b["cols"]
    if rng is not None:
        need = int(math.ceil((rng[1] - left) / colsize))
        if need > cols_before:
            target.attrs["cols"] = str(need)
    if title is not None:
        if not isinstance(title, str) or not title.strip():
            raise QetParseError("invalid title: empty")
        target.title = title.strip()

    removed = [d.id for d in sources]
    project.diagrams = [d for d in project.diagrams if d not in sources]
    mapping = _renumber_orders(project)
    return {
        "target_id": target.id,
        "title": target.title,
        "removed": removed,
        "renumbered": {k: v for k, v in mapping.items() if not k.startswith("__")},
        "placed": placed,
        "cols": {"before": cols_before, "after": int(target.attrs.get("cols", cols_before))},
        "moved": {"devices": moved_devices, "conductors": moved_conductors, "texts_shapes": moved_items},
        "shared_supply": shared,
    }
