"""Independent texts and basic shapes on a folio (QET's "Ajouter un champ
de texte", "Ajouter une ligne / un rectangle / une ellipse").

Stored exactly where QET stores them, as <diagram> children:

    <inputs><input x=".." y=".." text=".." rotation="0" font="Sans Serif,9,..."/></inputs>
    <shapes><shape type="Line|Rectangle|Ellipse" x1 y1 x2 y2 z="0" closed="0"
                   rx="0" ry="0" is_movable="1">
              <pen color="#000000" widthF="1" style="SolidLine"/>
              <brush color="#000000" style="NoBrush"/></shape></shapes>

Ids are positional ("<diagram>:text:<n>", "<diagram>:shape:<n>") -- the
same scheme search.py uses for texts -- and are valid for the revision
they were read from.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .model import Diagram, Project, QetParseError

SHAPE_TYPES = ("Line", "Rectangle", "Ellipse")
DEFAULT_FONT = "Sans Serif,9,-1,5,50,0,0,0,0,0"


def _container(diagram: Diagram, tag: str, create: bool = False):
    node = next((c for c in diagram.passthrough_children if c.tag == tag), None)
    if node is None and create:
        node = ET.Element(tag)
        diagram.passthrough_children.append(node)
    return node


def _parse_id(project: Project, item_id: str, kind: str):
    try:
        diagram_id, k, n = item_id.rsplit(":", 2)
        n = int(n)
    except ValueError:
        raise QetParseError(f"no such {kind}: {item_id}")
    if k != kind:
        raise QetParseError(f"no such {kind}: {item_id}")
    d = project._diagram_of(diagram_id)
    node = _container(d, "inputs" if kind == "text" else "shapes")
    items = [c for c in (node if node is not None else []) if c.tag == ("input" if kind == "text" else "shape")]
    if not 0 <= n < len(items):
        raise QetParseError(f"no such {kind}: {item_id}")
    return d, node, items[n]


def _f(el, k, default=0.0):
    try:
        return float(el.get(k, default))
    except (TypeError, ValueError):
        return default


def list_texts(project: Project, diagram_id: str) -> list:
    from .search import _plain

    d = project._diagram_of(diagram_id)
    node = _container(d, "inputs")
    out = []
    for n, inp in enumerate(c for c in (node if node is not None else []) if c.tag == "input"):
        font = inp.get("font", DEFAULT_FONT).split(",")
        try:
            size = float(font[1])
        except (IndexError, ValueError):
            size = 9.0
        out.append({"id": f"{d.id}:text:{n}", "x": _f(inp, "x"), "y": _f(inp, "y"),
                    "text": _plain(inp.get("text", "")), "size": size, "rotation": _f(inp, "rotation")})
    return out


def add_text(project: Project, diagram_id: str, x: float, y: float, text: str, size: float = 9) -> str:
    if not str(text).strip():
        raise QetParseError("text must not be empty")
    d = project._diagram_of(diagram_id)
    node = _container(d, "inputs", create=True)
    n = sum(1 for c in node if c.tag == "input")
    font = DEFAULT_FONT.split(",")
    font[1] = str(int(size) if float(size).is_integer() else size)
    ET.SubElement(node, "input", {"x": str(x), "y": str(y), "text": str(text), "rotation": "0", "font": ",".join(font)})
    return f"{d.id}:text:{n}"


def update_text(project: Project, text_id: str, text=None, x=None, y=None, size=None) -> dict:
    _, _, inp = _parse_id(project, text_id, "text")
    before = {"text": inp.get("text"), "x": inp.get("x"), "y": inp.get("y"), "font": inp.get("font")}
    if text is not None:
        if not str(text).strip():
            raise QetParseError("text must not be empty (use delete_text)")
        inp.set("text", str(text))  # rich text becomes plain text
    if x is not None:
        inp.set("x", str(x))
    if y is not None:
        inp.set("y", str(y))
    if size is not None:
        font = inp.get("font", DEFAULT_FONT).split(",")
        while len(font) < 2:
            font.append("9")
        font[1] = str(int(size) if float(size).is_integer() else size)
        inp.set("font", ",".join(font))
    return before


def delete_text(project: Project, text_id: str) -> dict:
    _, node, inp = _parse_id(project, text_id, "text")
    before = dict(inp.attrib)
    node.remove(inp)
    return before


def list_shapes(project: Project, diagram_id: str) -> list:
    d = project._diagram_of(diagram_id)
    node = _container(d, "shapes")
    out = []
    for n, sh in enumerate(c for c in (node if node is not None else []) if c.tag == "shape"):
        pen = sh.find("pen")
        out.append({"id": f"{d.id}:shape:{n}", "type": sh.get("type", ""),
                    "x1": _f(sh, "x1"), "y1": _f(sh, "y1"), "x2": _f(sh, "x2"), "y2": _f(sh, "y2"),
                    "color": pen.get("color", "#000000") if pen is not None else "#000000",
                    "width": _f(pen, "widthF", 1.0) if pen is not None else 1.0})
    return out


def add_shape(project: Project, diagram_id: str, type: str, x1, y1, x2, y2, color: str = "#000000", width: float = 1.0) -> str:
    if type not in SHAPE_TYPES:
        raise QetParseError(f"shape type must be one of {SHAPE_TYPES}")
    d = project._diagram_of(diagram_id)
    node = _container(d, "shapes", create=True)
    n = sum(1 for c in node if c.tag == "shape")
    sh = ET.SubElement(node, "shape", {"type": type, "x1": str(x1), "y1": str(y1), "x2": str(x2), "y2": str(y2),
                                       "z": "0", "closed": "0", "rx": "0", "ry": "0", "is_movable": "1"})
    ET.SubElement(sh, "pen", {"color": color, "widthF": str(width), "style": "SolidLine"})
    ET.SubElement(sh, "brush", {"color": "#000000", "style": "NoBrush"})
    return f"{d.id}:shape:{n}"


def update_shape(project: Project, shape_id: str, **coords) -> dict:
    _, _, sh = _parse_id(project, shape_id, "shape")
    before = {k: sh.get(k) for k in ("x1", "y1", "x2", "y2")}
    for k in ("x1", "y1", "x2", "y2"):
        if coords.get(k) is not None:
            sh.set(k, str(coords[k]))
    pen = sh.find("pen")
    if pen is not None:
        if coords.get("color"):
            pen.set("color", coords["color"])
        if coords.get("width") is not None:
            pen.set("widthF", str(coords["width"]))
    return before


def delete_shape(project: Project, shape_id: str) -> dict:
    _, node, sh = _parse_id(project, shape_id, "shape")
    before = dict(sh.attrib)
    node.remove(sh)
    return before


def reset_conductors(project: Project, diagram_id: str = None, conductor_ids: list = None) -> int:
    """QET's "Réinitialiser les conducteurs": drop saved paths so they are
    routed again automatically."""
    n = 0
    for d, c in project._all_conductors():
        if diagram_id and d.id != diagram_id:
            continue
        if conductor_ids and c.id not in conductor_ids:
            continue
        before = len(c.passthrough_children)
        c.passthrough_children = [ch for ch in c.passthrough_children if ch.tag != "segment"]
        n += before != len(c.passthrough_children)
    return n
