"""Cross-reference graphics, as QElectroTech draws them.

Port of QET's CrossRefItem (sources/qetgraphicsitem/crossrefitem.cpp)
and of the slave's master-position text:

* under a MASTER (coil, protection, commutator) that has linked slaves,
  according to the project's xref settings (<newdiagrams><xrefs><xref
  type=... displayhas="cross"|"contacts" snapto="bottom"|"label"
  offset showpowerctc .../>):
    - "cross": a cross, NO contacts listed in the left column, NC in the
      right one, a small NO / NC contact pictogram above each column;
    - "contacts": a comb of small contact symbols (NO, NC, changeover,
      power half-circle, delay arcs) each followed by its position;
  placed at the bottom of the folio's grid, centred on the master
  (snapto="bottom", QET's default) or just under the master's outline
  (snapto="label");
* under a SLAVE (contact) linked to a master: the master's position,
  "(%f-%l%c)" by default (slave_label), e.g. "(1-B2)".

Everything is returned as plain primitives in folio coordinates (line,
polyline, arc, text) for the web canvas and the SVG / print rendering.
Positions use the same formulas as the rest of Electra (%f-%l%c...).
"""

from __future__ import annotations

from .folio import element_position, inside_border_rect
from .links import DEFAULT_MASTER_LABEL, DEFAULT_SLAVE_LABEL, master_of, xref_settings
from .model import Project

HEADER = 5
CROSS_MIN_HEIGHT = 33
FONT = 5.0          # QET's xref texts: diagramTextsFont(5)
LINE_H = 7.0        # height of one text line at that size
CHAR_W = 3.0        # average glyph width at that size


def _w(text: str) -> float:
    return len(text) * CHAR_W


def _settings(project: Project, master) -> dict:
    s = xref_settings(project)
    mtype = master.kind_informations.get("type", "")
    return s.get(mtype) or s.get("coil") or {}


def _prefix(setting: dict, slave) -> str:
    t = slave.kind_informations.get("type", "")
    if t == "power":
        return setting.get("powerprefix", "")
    if "delay" in t:
        return setting.get("delayprefix", "")
    if slave.kind_informations.get("state", "") == "SW":
        return setting.get("switchprefix", "")
    return ""


def _terminal_label(slave, setting) -> str:
    if setting.get("showterminalname", "false") != "true":
        return ""
    names = [t.name for t in slave.terminals if t.name and t.name != "_"]
    if slave.kind_informations.get("type") != "power":
        names = names[:2]
    return "[" + "-".join(names) + "] " if names else ""


def _bbox(project: Project, dev):
    d = project.definition_of(dev)
    if d is not None and d.width:
        pts = [(-d.hotspot_x, -d.hotspot_y), (d.width - d.hotspot_x, d.height - d.hotspot_y)]
    else:
        pts = [(-20.0, -20.0), (20.0, 20.0)]
    rp = []
    for x, y in pts:
        for _ in range(dev.orientation % 4):
            x, y = -y, x
        rp.append((dev.x + x, dev.y + y))
    xs, ys = [p[0] for p in rp], [p[1] for p in rp]
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- cross

def _header_contacts(no_x, nc_x):
    """CrossRefItem::buildHeaderContact (local coordinates)."""
    return [
        {"t": "line", "x1": no_x, "y1": 3, "x2": no_x + 5, "y2": 3},
        {"t": "polyline", "pts": [[no_x + 5, 0], [no_x + 10, 3], [no_x + 15, 3]]},
        {"t": "polyline", "pts": [[nc_x, 3], [nc_x + 5, 3], [nc_x + 5, 0]]},
        {"t": "polyline", "pts": [[nc_x + 4, 0], [nc_x + 10, 3], [nc_x + 15, 3]]},
    ]


def _cross(no_rows, nc_rows):
    """CrossRefItem::setUpCrossBoundingRect + drawAsCross + fillCrossRef."""
    w, h = 40.0, HEADER + CROSS_MIN_HEIGHT
    for rows in (no_rows, nc_rows):
        if rows:
            h = max(h, len(rows) * LINE_H + HEADER)
            w = max(w, 2 * max(_w(r) for r, _ in rows))
    w += 4
    prims = [{"t": "line", "x1": w / 2, "y1": 0, "x2": w / 2, "y2": h},
             {"t": "line", "x1": 0, "y1": HEADER, "x2": w, "y2": HEADER}]
    prims += _header_contacts(w / 4 - 7.5, w * 3 / 4 - 7.5)
    for i, (r, target) in enumerate(no_rows):
        prims.append({"t": "text", "x": 1, "y": HEADER + i * LINE_H + LINE_H - 1.5, "text": r, "anchor": "start",
                      "target": target})
    for i, (r, target) in enumerate(nc_rows):
        prims.append({"t": "text", "x": w - 1, "y": HEADER + i * LINE_H + LINE_H - 1.5, "text": r, "anchor": "end",
                      "target": target})
    return prims, (0.0, 0.0, w, h)


# ---------------------------------------------------------------- contacts

def _contact(state, ctype, offset, text, target=None):
    """CrossRefItem::drawContact for one pole (local coordinates).
    Returns (prims, height used)."""
    o = offset
    p = []
    if state in ("NO", "NC"):
        p += [{"t": "line", "x1": 0, "y1": o + 6, "x2": 8, "y2": o + 6},
              {"t": "line", "x1": 16, "y1": o + 6, "x2": 24, "y2": o + 6}]
        if state == "NO":
            p.append({"t": "line", "x1": 8, "y1": o + 9, "x2": 16, "y2": o + 6})
        else:
            p.append({"t": "polyline", "pts": [[8, o + 6], [9, o + 6], [9, o + 2.5]]})
            p.append({"t": "line", "x1": 8, "y1": o + 3, "x2": 16, "y2": o + 6})
        if ctype == "power":  # half circle
            p.append({"t": "arc", "x": 4, "y": o + 4, "w": 4, "h": 4,
                      "start": 180 if state == "NO" else 0, "angle": 180})
        if ctype.startswith("delay"):
            if state == "NO":
                p.append({"t": "line", "x1": 12, "y1": o + 8, "x2": 12, "y2": o + 11})
                p.append({"t": "arc", "x": 9.5, "y": o + 9, "w": 5, "h": 3,
                          "start": 0 if ctype == "delayOff" else 180, "angle": 180})
            else:
                p.append({"t": "line", "x1": 12.5, "y1": o + 5, "x2": 12.5, "y2": o + 8})
                p.append({"t": "arc", "x": 10, "y": o + 6, "w": 5, "h": 3,
                          "start": 0 if ctype == "delayOff" else 180, "angle": 180})
        if text:
            p.append({"t": "text", "x": 30, "y": o + 7, "text": text, "anchor": "start", "target": target})
        return p, 10
    if state == "SW":
        p += [{"t": "line", "x1": 0, "y1": o + 6, "x2": 8, "y2": o + 6},
              {"t": "polyline", "pts": [[0, o + 16], [8, o + 16], [8, o + 12]]},
              {"t": "polyline", "pts": [[7, o + 14], [16, o + 11], [24, o + 11]]}]
        if text:
            p.append({"t": "text", "x": 30, "y": o + 11, "text": text, "anchor": "start", "target": target})
        return p, 20
    # "Other"
    p += [{"t": "arc", "x": 8, "y": o + 4, "w": 5, "h": 3, "start": 10, "angle": 270},
          {"t": "arc", "x": 11.2, "y": o + 4, "w": 5, "h": 3, "start": 160, "angle": 300}]
    if text:
        p.append({"t": "text", "x": 30, "y": o + 7, "text": text, "anchor": "start", "target": target})
    return p, 10


def _contacts(slaves_rows):
    prims, offset, width = [], 0.0, 24.0
    for state, ctype, poles, text, target in slaves_rows:
        for _ in range(max(1, poles)):
            p, hgt = _contact(state, ctype, offset, text, target)
            prims += p
            offset += hgt
            width = max(width, 30 + _w(text))
    return prims, (-30.0 + 30.0, -4.0, width + 4, offset + 4)


# ---------------------------------------------------------------- public

def xref_items(project: Project, diagram) -> list:
    """Cross-reference drawings of one folio: [{"device_id", "role":
    "master"|"slave", "display", "prims": [... in folio coordinates]}]."""
    out = []
    by_id = {d.id: d for _, d in project._all_devices()}
    left, top, w, h = inside_border_rect(diagram)
    border_bottom = top + h
    for dev in diagram.devices:
        if dev.link_type == "master":
            slaves = [by_id[u] for u in dev.linked_device_uuids if u in by_id and by_id[u].link_type == "slave"]
            if not slaves:
                continue  # QET: a free master draws nothing
            s = _settings(project, dev)
            fmt = s.get("master_label", DEFAULT_MASTER_LABEL)
            show_power = s.get("showpowerctc", "true") != "false"
            slaves.sort(key=lambda x: (project.diagrams.index(project._diagram_of(x.diagram_id)), x.x, x.y))
            display = s.get("displayhas", "cross")
            if display == "contacts":
                rows = []
                for sl in slaves:
                    ki = sl.kind_informations
                    if ki.get("type") == "power" and not show_power:
                        continue
                    try:
                        poles = int(ki.get("number", 1) or 1)
                    except ValueError:
                        poles = 1
                    rows.append((ki.get("state", "NO") or "NO", ki.get("type", "simple"), poles,
                                 _prefix(s, sl) + element_position(project, sl, fmt), sl.id))
                prims, (bx0, by0, bx1, by1) = _contacts(rows)
            else:
                no_rows, nc_rows = [], []
                for sl in slaves:
                    ki = sl.kind_informations
                    if ki.get("type") == "power" and not show_power:
                        continue
                    txt = _terminal_label(sl, s) + _prefix(s, sl) + element_position(project, sl, fmt)
                    (nc_rows if ki.get("state") == "NC" else no_rows).append((txt, sl.id))
                    if ki.get("state") == "SW":
                        nc_rows.append((txt, sl.id))  # a changeover has both an NO and an NC side
                if not no_rows and not nc_rows:
                    continue
                prims, (bx0, by0, bx1, by1) = _cross(no_rows, nc_rows)
            ex0, ey0, ex1, ey1 = _bbox(project, dev)
            cx = (ex0 + ex1) / 2
            bw, bh = bx1 - bx0, by1 - by0
            if s.get("snapto", "bottom") == "label":
                ox, oy = cx - bw / 2 - bx0, ey1 - by0
            else:
                try:
                    off = float(s.get("offset", 0) or 0)
                except ValueError:
                    off = 0.0
                off = 5.0 if off <= 40 else off
                ox, oy = cx - bw / 2 - bx0, border_bottom - bh - off - by0
            out.append({"device_id": dev.id, "role": "master", "display": display,
                        "prims": [_shift(p, ox, oy) for p in prims]})
        elif dev.link_type == "slave":
            m = master_of(project, dev)
            if m is None:
                continue
            s = _settings(project, m)
            text = element_position(project, m, s.get("slave_label", DEFAULT_SLAVE_LABEL))
            ex0, ey0, ex1, ey1 = _bbox(project, dev)
            out.append({"device_id": dev.id, "role": "slave", "display": "position",
                        "prims": [{"t": "text", "x": (ex0 + ex1) / 2, "y": ey1 + 8, "text": text,
                                   "anchor": "middle", "size": 7, "target": m.id}]})
    return out


def _shift(p, dx, dy):
    q = dict(p)
    r = lambda v: round(v, 2)  # noqa: E731
    if p["t"] == "line":
        q.update(x1=r(p["x1"] + dx), y1=r(p["y1"] + dy), x2=r(p["x2"] + dx), y2=r(p["y2"] + dy))
    elif p["t"] == "polyline":
        q["pts"] = [[r(x + dx), r(y + dy)] for x, y in p["pts"]]
    elif p["t"] in ("arc", "text"):
        q.update(x=r(p["x"] + dx), y=r(p["y"] + dy))
    q.setdefault("size", FONT) if p["t"] == "text" else None
    return q
