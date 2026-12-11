"""Branching a wire on another wire (T-junction), and tidying junctions.

A QElectroTech conductor always runs terminal to terminal, so a branch
on the middle of a wire goes through a junction element. This module:

* ``connect_to_conductor``: places a junction dot on the wire (at the
  point given, snapped to the grid along the wire), splits the wire in
  two at the dot -- both halves keep the wire's number and properties
  and its drawn path -- and wires the given terminal to the dot. All
  three wires are on the same potential.
* ``tidy_junctions``: a junction left with a single wire is useless: it
  is removed (with that wire, which then led nowhere); a junction left
  with exactly two wires is a mere pass-through: the two wires are
  merged back into one and the junction removed. Called after a wire or
  an element is deleted.

The junction symbol is QElectroTech's own "connexion" dot
(10_electric/10_allpole/114_connections/bod.elmt, from the official
element collection -- free to use, see its ELEMENTS.LICENSE), embedded
in the project on first use like any symbol dropped in QET.
"""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from typing import Optional

from .layout import conductor_points, terminal_scene_point
from .model import Project, QetParseError

JUNCTION_PATH = "10_electric/10_allpole/114_connections/bod.elmt"
JUNCTION_TYPE = "embed://import/" + JUNCTION_PATH
GRID = 10.0

# QET element collection, 114_connections/bod.elmt (unmodified content)
JUNCTION_XML = """<definition version="0.100.0" type="element" link_type="simple" width="20" height="20" hotspot_x="10" hotspot_y="10">
    <uuid uuid="{eabcfb99-4237-b605-8f98-a4a9b35ca287}"/>
    <names>
        <name lang="de">Verbindung</name>
        <name lang="en">connection</name>
        <name lang="es">conexión</name>
        <name lang="fr">connexion</name>
        <name lang="it">connessione</name>
    </names>
    <informations>edited with "QET_ElementScaler"</informations>
    <description>
        <ellipse x="-2" y="-2" width="4" height="4" style="line-style:normal;line-weight:normal;filling:black;color:black" antialias="false"/>
        <dynamic_text x="-11" y="-14.5" z="2" text_width="-1" Halignment="AlignLeft" Valignment="AlignTop" frame="false" rotation="0" keep_visual_rotation="false" text_from="ElementInfo" uuid="{2aef950d-c62d-4d3c-939b-3e81653d5244}" font="Liberation Sans,9,-1,5,50,0,0,0,0,0,Regular">
            <text></text>
            <info_name>label</info_name>
        </dynamic_text>
        <terminal uuid="{9cc2fc56-976f-49ac-a0f8-63eb85f716c2}" name="4" x="2" y="0" orientation="e" type="Generic"/>
        <terminal uuid="{3c4b4f5e-98a2-4daa-9a47-40b8e018166e}" name="3" x="-2" y="0" orientation="w" type="Generic"/>
        <terminal uuid="{8d99aa04-def0-4573-a0e8-41229ed2f1dc}" name="2" x="0" y="2" orientation="s" type="Generic"/>
        <terminal uuid="{f2e49ff6-ee59-492e-a6ad-82708479afd6}" name="1" x="0" y="-2" orientation="n" type="Generic"/>
    </description>
</definition>"""

JUNCTION_SUFFIXES = ("114_connections/bod.elmt",)


def is_junction(dev) -> bool:
    return bool(dev.qet_type) and dev.qet_type.endswith(JUNCTION_SUFFIXES)


# ---------------------------------------------------------------- geometry helpers

def _terminals_map(project: Project, diagram) -> dict:
    out = {}
    for dev in diagram.devices:
        d = project.definition_of(dev)
        if d is None or d.xml is None:
            continue
        for t in dev.terminals:
            out[t.id] = (dev, t)
    return out


def _point(dev, t):
    return terminal_scene_point(dev, t)


def _nearest_on_polyline(pts, x, y):
    """(index of the segment, point) of the polyline closest to (x, y)."""
    best = None
    for i in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        u = 0.0 if L2 == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
        px, py = ax + u * dx, ay + u * dy
        d2 = (px - x) ** 2 + (py - y) ** 2
        if best is None or d2 < best[0]:
            best = (d2, i, px, py)
    return best[1], best[2], best[3]


def _snap_on_segment(a, b, px, py, margin=4.0):
    """Snap the point to the grid ALONG an axis-aligned segment, keeping
    it on the segment and away from its ends."""
    (ax, ay), (bx, by) = a, b
    if abs(ay - by) < 0.01:  # horizontal
        lo, hi = sorted((ax, bx))
        x = round(px / GRID) * GRID
        if not lo + margin <= x <= hi - margin:
            x = px if lo + margin <= px <= hi - margin else (lo + hi) / 2
        return x, ay, "h"
    if abs(ax - bx) < 0.01:  # vertical
        lo, hi = sorted((ay, by))
        y = round(py / GRID) * GRID
        if not lo + margin <= y <= hi - margin:
            y = py if lo + margin <= py <= hi - margin else (lo + hi) / 2
        return ax, y, "v"
    return px, py, "d"  # diagonal (not drawn by QET, but stay safe)


def _segments(points) -> list:
    """<segment> nodes for an axis-aligned polyline (zero lengths dropped,
    consecutive same-direction pieces merged)."""
    out = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if abs(x1 - x0) > 0.01 and abs(y1 - y0) > 0.01:
            return []  # not orthogonal: let the router draw it
        if abs(x1 - x0) > 0.01:
            o, ln = "horizontal", x1 - x0
        elif abs(y1 - y0) > 0.01:
            o, ln = "vertical", y1 - y0
        else:
            continue
        if out and out[-1][0] == o:
            out[-1] = (o, out[-1][1] + ln)
        else:
            out.append((o, ln))
    return [ET.Element("segment", {"orientation": o, "length": f"{round(ln, 2):g}"}) for o, ln in out if abs(ln) > 0.01]


def _with_path(cond, points):
    cond.passthrough_children = [c for c in cond.passthrough_children if c.tag != "segment"] + _segments(points)


def _stable_id(c):
    """The id the parser gives a conductor ("t1-t2"): stays valid after the
    project is saved and reloaded (ids returned to the caller can be reused)."""
    c.id = f"{c.terminal1_id}-{c.terminal2_id}"
    return c


def _copy_props(src, dst):
    dst.conductor_type = src.conductor_type
    dst.num = src.num
    dst.cable = src.cable
    dst.attrs = copy.deepcopy(src.attrs)
    dst.passthrough_children = [copy.deepcopy(c) for c in src.passthrough_children if c.tag != "segment"]


def _wires_on(diagram, dev):
    local = {t.id for t in dev.terminals}
    return [c for c in diagram.conductors if c.terminal1_id in local or c.terminal2_id in local]


# ---------------------------------------------------------------- branch on a wire

def connect_to_conductor(project: Project, terminal, conductor_id: str, x: Optional[float] = None,
                         y: Optional[float] = None) -> dict:
    """Wire `terminal` (a Terminal) to the middle of conductor
    `conductor_id`, at (x, y) on the folio (the nearest point of the wire,
    snapped to the grid) or, without a point, at the point of the wire
    nearest to the terminal. Returns {"junction", "conductors": [half1,
    half2, branch], "removed": old conductor id, "point"}."""
    from .native import embed_definition

    cond = next((c for _, c in project._all_conductors() if c.id == conductor_id), None)
    if cond is None:
        raise QetParseError(f"no such conductor: {conductor_id}")
    diagram = project._diagram_of(cond.diagram_id)
    src_dev = project._find_device_by_id(terminal.device_id)
    if src_dev is None or src_dev.diagram_id != diagram.id:
        raise QetParseError("STRUCTURAL_CONFLICT: the terminal and the wire must be on the same folio")
    if terminal.id in (cond.terminal1_id, cond.terminal2_id) and src_dev.id in (cond.device1_id, cond.device2_id):
        raise QetParseError("the terminal is already an end of this wire")

    embed_definition(project, JUNCTION_PATH, JUNCTION_XML)
    tmap = _terminals_map(project, diagram)
    pts = conductor_points(cond, tmap)
    if not pts or len(pts) < 2:
        raise QetParseError("this wire has no drawn path (an end has no symbol geometry): connect to a terminal instead")
    if x is None or y is None:
        x, y = _point(src_dev, terminal) if terminal.id in tmap else (pts[0][0], pts[0][1])
    i, px, py = _nearest_on_polyline(pts, float(x), float(y))
    jx, jy, axis = _snap_on_segment(pts[i], pts[i + 1], px, py)
    # a straight branch when the terminal faces the wire near that point:
    # put the junction in line with the terminal rather than on the grid
    if terminal.id in tmap:
        tx, ty = _point(src_dev, terminal)
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        if axis == "h" and min(ax, bx) + 4 <= tx <= max(ax, bx) - 4 and abs(tx - jx) <= 3 * GRID:
            jx = tx
        elif axis == "v" and min(ay, by) + 4 <= ty <= max(ay, by) - 4 and abs(ty - jy) <= 3 * GRID:
            jy = ty

    j = project.create_device(diagram.id, JUNCTION_TYPE, x=jx, y=jy)
    tj = {"n": None, "e": None, "s": None, "w": None}
    for t in j.terminals:  # orientation 0..3 = n e s w
        tj["nesw"[t.orientation % 4]] = t
    # side of the junction facing each end of the old wire
    (ax, ay), (bx, by) = pts[i], pts[i + 1]
    if axis == "v":
        side_a, side_b = ("n", "s") if ay < by else ("s", "n")
    else:
        side_a, side_b = ("w", "e") if ax < bx else ("e", "w")
    t_a, t_b = tj[side_a], tj[side_b]
    remaining = [k for k in "nesw" if k not in (side_a, side_b)]
    sx, sy = _point(src_dev, terminal) if terminal.id in tmap else (jx, jy)
    if axis == "v":
        side_c = "w" if sx < jx else "e"
    else:
        side_c = "n" if sy < jy else "s"
    if side_c not in remaining:
        side_c = remaining[0]
    t_c = tj[side_c]

    # the old wire's two ends
    end1 = tmap.get(cond.terminal1_id)
    end2 = tmap.get(cond.terminal2_id)
    old = cond
    project.disconnect(old)
    try:
        h1 = project.connect(end1[1], t_a)
        h2 = project.connect(t_b, end2[1])
        br = project.connect(terminal, t_c)
    except QetParseError:
        diagram.conductors.append(old)
        diagram.devices = [d for d in diagram.devices if d.id != j.id]
        raise
    for c in (h1, h2, br):
        _copy_props(old, c)
        _stable_id(c)
    # keep the drawn path of both halves
    pa = _point(j, t_a)
    pb = _point(j, t_b)
    _with_path(h1, pts[: i + 1] + [[pa[0], pa[1]]])
    _with_path(h2, [[pb[0], pb[1]]] + pts[i + 1:])
    return {"junction": j, "conductors": [h1, h2, br], "removed": old, "point": [round(jx, 2), round(jy, 2)]}


# ---------------------------------------------------------------- tidy up

def junctions_touched(project: Project, conductors=(), devices=()) -> set:
    """Junction ids at the end of the given conductors / wired to the
    given devices (to tidy after they are deleted)."""
    out = set()
    by_id = {d.id: d for _, d in project._all_devices()}
    for c in conductors:
        for did in (c.device1_id, c.device2_id):
            d = by_id.get(did)
            if d is not None and is_junction(d):
                out.add(d.id)
    for dev in devices:
        diagram = project._diagram_of(dev.diagram_id)
        for c in _wires_on(diagram, dev):
            for did in (c.device1_id, c.device2_id):
                d = by_id.get(did)
                if d is not None and is_junction(d) and d.id != dev.id:
                    out.add(d.id)
    return out


def tidy_junctions(project: Project, junction_ids) -> list:
    """Remove the junctions that no longer branch anything. Returns a
    list of {"junction", "action": "removed"|"merged", "conductors_removed",
    "conductor_created"} for the diff."""
    out = []
    for jid in list(junction_ids):
        j = project._find_device_by_id(jid)
        if j is None or not is_junction(j):
            continue
        diagram = project._diagram_of(j.diagram_id)
        wires = _wires_on(diagram, j)
        if len(wires) >= 3:
            continue
        if len(wires) == 2:
            w1, w2 = wires
            tmap = _terminals_map(project, diagram)
            local = {t.id for t in j.terminals}

            def far(c):
                return (c.terminal2_id if c.terminal1_id in local else c.terminal1_id)

            def path_from_far(c):
                p = conductor_points(c, tmap) or []
                return p if c.terminal1_id not in local else list(reversed(p))  # far end -> junction

            fa, fb = tmap.get(far(w1)), tmap.get(far(w2))
            if fa is None or fb is None or (fa[0].id == fb[0].id and fa[1].id == fb[1].id):
                continue
            pa, pb = path_from_far(w1), list(reversed(path_from_far(w2)))
            diagram.conductors = [c for c in diagram.conductors if c not in (w1, w2)]
            diagram.devices = [d for d in diagram.devices if d.id != j.id]
            try:
                merged = project.connect(fa[1], fb[1])
            except QetParseError:
                diagram.conductors += [w1, w2]
                diagram.devices.append(j)
                continue
            _copy_props(w1, merged)
            _stable_id(merged)
            if len(pa) > 1 and len(pb) > 1:
                # through the junction centre (its terminals are 2 px off it)
                _with_path(merged, pa[:-1] + [[j.x, j.y]] + pb[1:])
            out.append({"junction": j, "action": "merged", "conductors_removed": [w1, w2], "conductor_created": merged})
        else:
            diagram.conductors = [c for c in diagram.conductors if c not in wires]
            diagram.devices = [d for d in diagram.devices if d.id != j.id]
            out.append({"junction": j, "action": "removed", "conductors_removed": wires, "conductor_created": None})
    return out
