"""Folio -> SVG (QET's "Exporter" to SVG, headless).

Draws, in scene coordinates exactly as QET lays them out:
* the border: column numbers / row letters headers and grid frame
  (folio.inside_border_rect), plus a simple title block strip with the
  folio's main fields (title, author, date, folio label, plant, locmach,
  indexrev) -- a generic layout, not the project's own .titleblock
  template;
* each element from its *definition* drawing (collection.py) -- line,
  rect, ellipse, circle, polygon, arc, static text -- rotated by the
  element orientation around its hotspot, plus its label;
* each conductor along its saved <segment> path, starting at terminal 1
  (element position + rotated definition terminal point: verified on
  all 690 segmented conductors of the upstream example corpus), with
  its wire number;
* independent texts (plain text of <inputs>) and basic <shapes>.

Unknown primitives are skipped, never guessed.
"""

from __future__ import annotations

import html
import math
import re
from typing import Optional

from .collection import DOCK_OFFSET
from .folio import (
    COLUMNS_HEADER_HEIGHT, MARGIN, ROWS_HEADER_WIDTH, border_of, folio_label,
    inside_border_rect, row_letter,
)
from .links import effective_label
from .model import Diagram, Project

TITLEBLOCK_HEIGHT = 50.0
_COLOR = {"black": "#000", "white": "#fff", "red": "#d00", "blue": "#00c", "green": "#080", "gray": "#888", "none": "none"}


def _esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def _style(style: str, default_fill: str = "none") -> str:
    d = dict(kv.split(":", 1) for kv in (style or "").split(";") if ":" in kv)
    color = _COLOR.get(d.get("color", "black"), d.get("color", "black"))
    fill = d.get("filling", default_fill)
    fill = _COLOR.get(fill, fill)
    weight = {"none": 0, "thin": 0.5, "normal": 1, "hight": 2, "eleve": 2}.get(d.get("line-weight", "normal"), 1)
    dash = {"dashed": ' stroke-dasharray="4 2"', "dotted": ' stroke-dasharray="1 2"', "dashdotted": ' stroke-dasharray="4 2 1 2"'}.get(d.get("line-style", "normal"), "")
    return f'stroke="{color}" stroke-width="{weight}" fill="{fill}"{dash}'


def _f(el, k, default=0.0) -> float:
    try:
        return float(el.get(k, default))
    except (TypeError, ValueError):
        return default


def _rotate(x, y, orientation):
    for _ in range(orientation % 4):
        x, y = -y, x
    return x, y


def terminal_scene_point(dev, t):
    ox, oy = DOCK_OFFSET.get(t.orientation, (0, 0))
    x, y = _rotate(t.x - ox, t.y - oy, dev.orientation)
    return dev.x + x, dev.y + y


def _primitive(p) -> Optional[str]:
    tag, st = p.tag, _style(p.get("style", ""))
    if tag == "line":
        return f'<line x1="{_f(p,"x1")}" y1="{_f(p,"y1")}" x2="{_f(p,"x2")}" y2="{_f(p,"y2")}" {st}/>'
    if tag == "rect":
        return (f'<rect x="{_f(p,"x")}" y="{_f(p,"y")}" width="{_f(p,"width")}" height="{_f(p,"height")}" '
                f'rx="{_f(p,"rx")}" ry="{_f(p,"ry")}" {st}/>')
    if tag == "ellipse":
        w, h = _f(p, "width"), _f(p, "height")
        return f'<ellipse cx="{_f(p,"x")+w/2}" cy="{_f(p,"y")+h/2}" rx="{w/2}" ry="{h/2}" {st}/>'
    if tag == "circle":
        r = _f(p, "diameter") / 2
        return f'<circle cx="{_f(p,"x")+r}" cy="{_f(p,"y")+r}" r="{r}" {st}/>'
    if tag == "polygon":
        pts = []
        i = 1
        while p.get(f"x{i}") is not None:
            pts.append(f'{_f(p,f"x{i}")},{_f(p,f"y{i}")}')
            i += 1
        el = "polyline" if p.get("closed") == "false" else "polygon"
        return f'<{el} points="{" ".join(pts)}" {st}/>'
    if tag == "arc":
        x, y, w, h = _f(p, "x"), _f(p, "y"), _f(p, "width"), _f(p, "height")
        start, span = _f(p, "start"), _f(p, "angle")
        cx, cy, rx, ry = x + w / 2, y + h / 2, w / 2, h / 2
        a0, a1 = math.radians(start), math.radians(start + span)
        # Qt angles: counter-clockwise, y up -> negate sin for SVG
        x0, y0 = cx + rx * math.cos(a0), cy - ry * math.sin(a0)
        x1, y1 = cx + rx * math.cos(a1), cy - ry * math.sin(a1)
        large = 1 if abs(span) > 180 else 0
        sweep = 0 if span > 0 else 1
        return f'<path d="M{x0:.2f},{y0:.2f} A{rx},{ry} 0 {large} {sweep} {x1:.2f},{y1:.2f}" {st}/>'
    if tag == "text":
        rot = _f(p, "rotation")
        size = _f(p, "size", 9) or 9
        m = re.match(r"[^,]*,(\d+(?:\.\d+)?)", p.get("font", ""))
        if m:
            size = float(m.group(1))
        x, y = _f(p, "x"), _f(p, "y")
        tr = f' transform="rotate({rot} {x} {y})"' if rot else ""
        return f'<text x="{x}" y="{y}" font-size="{size}" font-family="sans-serif"{tr}>{_esc(p.get("text"))}</text>'
    return None


def _element_svg(project: Project, dev) -> str:
    definition = project.definition_of(dev)
    parts = []
    if definition is not None and definition.xml is not None:
        desc = definition.xml.find("description")
        for prim in (desc if desc is not None else []):
            s = _primitive(prim)
            if s:
                parts.append(s)
    else:  # no definition: a labelled placeholder box around the terminals
        parts.append('<rect x="-15" y="-15" width="30" height="30" stroke="#888" stroke-dasharray="3 2" fill="none"/>')
    body = "".join(parts)
    # displayed texts (label, informations, free texts) at their saved place
    from .element_texts import list_device_texts

    texts = []
    for tx in list_device_texts(project, dev):
        if not tx["value"]:
            continue
        x, y = tx["scene_x"] + 3, tx["scene_y"] + 3
        tr = f' transform="rotate({tx["rotation"]:g} {tx["scene_x"]} {tx["scene_y"]})"' if tx["rotation"] else ""
        texts.append(f'<text x="{x}" y="{y}" font-size="{tx["size"]:g}" font-family="sans-serif" '
                     f'dominant-baseline="hanging" fill="#1a4d8f"{tr}>{_esc(tx["value"])}</text>')
    label_svg = "".join(texts)
    return (f'<g class="element" data-id="{_esc(dev.id)}" transform="translate({dev.x} {dev.y}) rotate({90 * (dev.orientation % 4)})">'
            f'{body}</g>{label_svg}')


def _conductor_svg(diagram: Diagram, c, terminals: dict) -> str:
    from .layout import conductor_points
    from .singleline import get_singleline, marks

    raw = conductor_points(c, terminals)
    if not raw:
        return ""
    pts = [(px, py) for px, py in raw]
    color = c.attrs.get("color", "#000") or "#000"
    d = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    mid = pts[len(pts) // 2]
    num = (f'<text x="{mid[0] + 3}" y="{mid[1] - 3}" font-size="7" font-family="sans-serif" fill="#444">{_esc(c.num)}</text>'
           if c.num and c.attrs.get("displaytext", "1") != "0" else "")
    sl = ""
    for m in marks(raw, get_singleline(c)):  # single-line conductor: phase / N / PE marks
        if m["t"] == "line":
            sl += f'<line x1="{m["x1"]}" y1="{m["y1"]}" x2="{m["x2"]}" y2="{m["y2"]}" stroke="{_esc(color)}" stroke-width="1"/>'
        else:
            sl += f'<circle cx="{m["cx"]}" cy="{m["cy"]}" r="{m["r"]}" fill="{_esc(color)}"/>'
    return (f'<polyline class="conductor" data-id="{_esc(c.id)}" points="{d}" stroke="{_esc(color)}" stroke-width="1" fill="none"/>'
            f'{sl}{num}')


def _border_svg(project: Project, diagram: Diagram) -> tuple:
    b = border_of(diagram)
    left, top, w, h = inside_border_rect(diagram)
    out = [f'<rect x="{MARGIN}" y="{MARGIN}" width="{w + (left - MARGIN)}" height="{h + (top - MARGIN)}" fill="none" stroke="#000"/>']
    if b["displaycols"]:
        for i in range(b["cols"]):
            x = left + i * b["colsize"]
            out.append(f'<rect x="{x}" y="{MARGIN}" width="{b["colsize"]}" height="{COLUMNS_HEADER_HEIGHT}" fill="none" stroke="#000"/>'
                       f'<text x="{x + b["colsize"] / 2}" y="{MARGIN + 14}" font-size="9" text-anchor="middle" font-family="sans-serif">{i + 1}</text>')
    if b["displayrows"]:
        for j in range(b["rows"]):
            y = top + j * b["rowsize"]
            out.append(f'<rect x="{MARGIN}" y="{y}" width="{ROWS_HEADER_WIDTH}" height="{b["rowsize"]}" fill="none" stroke="#000"/>'
                       f'<text x="{MARGIN + 10}" y="{y + b["rowsize"] / 2 + 3}" font-size="9" text-anchor="middle" font-family="sans-serif">{row_letter(j + 1)}</text>')
    # title block strip
    ty = top + h
    width = w + (left - MARGIN)
    a = diagram.attrs
    cells = [
        ("Titre", diagram.title, 0.34), ("Auteur", a.get("author", ""), 0.14), ("Date", a.get("date", ""), 0.12),
        ("Installation", a.get("plant", ""), 0.12), ("Localisation", a.get("locmach", ""), 0.1),
        ("Indice", a.get("indexrev", ""), 0.06), ("Folio", folio_label(project, diagram), 0.12),
    ]
    x = MARGIN
    for name, val, frac in cells:
        cw = width * frac
        out.append(f'<rect x="{x}" y="{ty}" width="{cw}" height="{TITLEBLOCK_HEIGHT}" fill="none" stroke="#000"/>'
                   f'<text x="{x + 4}" y="{ty + 12}" font-size="7" fill="#666" font-family="sans-serif">{name}</text>'
                   f'<text x="{x + 4}" y="{ty + 32}" font-size="11" font-family="sans-serif">{_esc(val)}</text>')
        x += cw
    return "".join(out), MARGIN + width + MARGIN, ty + TITLEBLOCK_HEIGHT + MARGIN


def _texts_and_shapes(diagram: Diagram) -> str:
    from .search import _plain

    out = []
    for child in diagram.passthrough_children:
        if child.tag == "inputs":
            for inp in child:
                txt = _plain(inp.get("text", ""))
                if not txt:
                    continue
                x, y = _f(inp, "x"), _f(inp, "y")
                for k, line in enumerate(txt.splitlines()):
                    out.append(f'<text x="{x}" y="{y + 10 + 11 * k}" font-size="9" font-family="sans-serif">{_esc(line)}</text>')
        elif child.tag == "shapes":
            for sh in child:
                t = sh.get("type")
                x1, y1, x2, y2 = _f(sh, "x1"), _f(sh, "y1"), _f(sh, "x2"), _f(sh, "y2")
                if t == "Line":
                    out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#000"/>')
                elif t == "Rectangle":
                    out.append(f'<rect x="{min(x1,x2)}" y="{min(y1,y2)}" width="{abs(x2-x1)}" height="{abs(y2-y1)}" fill="none" stroke="#000"/>')
                elif t == "Ellipse":
                    out.append(f'<ellipse cx="{(x1+x2)/2}" cy="{(y1+y2)/2}" rx="{abs(x2-x1)/2}" ry="{abs(y2-y1)/2}" fill="none" stroke="#000"/>')
    return "".join(out)


def render_folio_svg(project: Project, diagram_id: str) -> str:
    diagram = project._diagram_of(diagram_id)
    border, width, height = _border_svg(project, diagram)
    terminals = {t.id: (dev, t) for dev in diagram.devices for t in dev.terminals}
    body = [border, _texts_and_shapes(diagram)]
    body += [_conductor_svg(diagram, c, terminals) for c in diagram.conductors]
    body += [_xref_svg(x) for x in __import__("qet_parser.xref_graphics", fromlist=["x"]).xref_items(project, diagram)]
    body += [_element_svg(project, dev) for dev in diagram.devices]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">'
            f'<rect width="100%" height="100%" fill="#fff"/>{"".join(body)}</svg>')


def _arc_path(p) -> str:
    import math as _m

    rx, ry = p["w"] / 2, p["h"] / 2
    cx, cy = p["x"] + rx, p["y"] + ry
    a0, a1 = _m.radians(p["start"]), _m.radians(p["start"] + p["angle"])
    x0, y0 = cx + rx * _m.cos(a0), cy - ry * _m.sin(a0)
    x1, y1 = cx + rx * _m.cos(a1), cy - ry * _m.sin(a1)
    large = 1 if abs(p["angle"]) > 180 else 0
    sweep = 0 if p["angle"] > 0 else 1
    return f'M{x0:.2f},{y0:.2f} A{rx},{ry} 0 {large} {sweep} {x1:.2f},{y1:.2f}'


def _xref_svg(item) -> str:
    """Cross-reference drawing (QET CrossRefItem / slave position text)."""
    out = []
    for p in item["prims"]:
        if p["t"] == "line":
            out.append(f'<line x1="{p["x1"]}" y1="{p["y1"]}" x2="{p["x2"]}" y2="{p["y2"]}" stroke="#000" stroke-width="0.5"/>')
        elif p["t"] == "polyline":
            pts = " ".join(f"{x},{y}" for x, y in p["pts"])
            out.append(f'<polyline points="{pts}" fill="none" stroke="#000" stroke-width="0.5"/>')
        elif p["t"] == "arc":
            out.append(f'<path d="{_arc_path(p)}" fill="none" stroke="#000" stroke-width="0.5"/>')
        elif p["t"] == "text":
            out.append(f'<text x="{p["x"]}" y="{p["y"]}" font-size="{p.get("size", 5)}" font-family="sans-serif" '
                       f'text-anchor="{p.get("anchor", "start")}">{_esc(p["text"])}</text>')
    return f'<g class="xref" data-id="{_esc(item["device_id"])}">{"".join(out)}</g>'
