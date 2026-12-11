"""Texts displayed next to an element: its reference (label), and any
other element information (function, location, comment, manufacturer
reference...), a free text, or a composite text -- QElectroTech's
"dynamic element texts".

Storage is QET's own: ``<dynamic_texts><dynamic_elmt_text x y rotation
font uuid text_from ...>`` inside the ``<element>`` instance, kept in
``Device.passthrough_children`` so every other attribute QET writes
(alignment, frame, colour...) survives a round trip untouched. x / y are
QET's: the text's top-left corner in the *element's* coordinate system
(they turn with the element), rotation is the text's own angle.

An element that has no dynamic text yet (drawn by Electra, or by an old
QET) still shows its label at a default place (right of the symbol);
the first move of that label materializes it as a real
``dynamic_elmt_text`` -- so the moved position is saved in the .qet and
QET shows it at the same place.

Text ids: the QET uuid of the text, or ``default:label`` for the not yet
materialized label. Tools may also designate a text by its information
name ("label", "function", ...).
"""

from __future__ import annotations

import copy
import uuid as _uuid
import xml.etree.ElementTree as ET
from typing import Optional

from .model import Device, Project, QetParseError

DEFAULT_ID = "default:label"
DEFAULT_FONT_SIZE = 9.0
# element informations QET can display as a dynamic text
INFO_NAMES = [
    "label", "function", "location", "plant", "comment", "description", "designation",
    "manufacturer", "manufacturer_reference", "supplier", "quantity", "unity",
    "machine_manufacturer_reference", "auxiliary1", "auxiliary2", "auxiliary3", "auxiliary4",
]


# ---------------------------------------------------------------- helpers

def _rotate(x, y, orientation):
    for _ in range(orientation % 4):
        x, y = -y, x
    return x, y


def _unrotate(x, y, orientation):
    return _rotate(x, y, (4 - orientation % 4) % 4)


def _f(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _container(dev: Device, create: bool):
    for child in dev.passthrough_children:
        if child.tag == "dynamic_texts":
            return child
    if not create:
        return None
    node = ET.Element("dynamic_texts")
    # QET order: ... <dynamic_texts> before <texts_groups>
    idx = next((i for i, c in enumerate(dev.passthrough_children) if c.tag == "texts_groups"),
               len(dev.passthrough_children))
    dev.passthrough_children.insert(idx, node)
    return node


def _nodes(dev: Device) -> list:
    c = _container(dev, False)
    return [n for n in c if n.tag == "dynamic_elmt_text"] if c is not None else []


def _font_size(node) -> float:
    parts = (node.get("font") or "").split(",")
    return _f(parts[1], DEFAULT_FONT_SIZE) if len(parts) > 1 else DEFAULT_FONT_SIZE


def _set_font_size(node, size: float):
    parts = (node.get("font") or "Sans Serif,9,-1,5,0,0,0,0,0,0,normal").split(",")
    while len(parts) < 2:
        parts.append("")
    parts[1] = f"{size:g}"
    node.set("font", ",".join(parts))


def _child_text(node, tag) -> str:
    c = node.find(tag)
    return (c.text or "") if c is not None else ""


def _value(project: Project, dev: Device, source: str, info_name: str, text: str) -> str:
    from .links import effective_label

    def info(name):
        if name == "label":
            return effective_label(project, dev) or ""
        return dev.informations.get(name, "")

    if source == "ElementInfo":
        return info(info_name)
    if source == "CompositeText":
        out = text
        for name in INFO_NAMES + sorted(dev.informations):
            out = out.replace("%{" + name + "}", info(name))
        return out
    return text


def default_label_position(project: Project, dev: Device) -> tuple:
    """Where Electra draws a label that has no dynamic text: just right of
    the (rotated) symbol, near its top -- in element coordinates."""
    d = project.definition_of(dev)
    if d is not None and d.width:
        x0, y0 = -d.hotspot_x, -d.hotspot_y
        x1, y1 = d.width - d.hotspot_x, d.height - d.hotspot_y
    else:
        x0 = y0 = -20.0
        x1 = y1 = 20.0
    pts = [_rotate(x, y, dev.orientation) for x, y in ((x0, y0), (x1, y1))]
    right = max(p[0] for p in pts)
    top = min(p[1] for p in pts)
    return _unrotate(right + 1, top - 2, dev.orientation)


# ---------------------------------------------------------------- queries

def list_device_texts(project: Project, dev: Device) -> list:
    """Every displayed text: id, source, info_name, value shown, position
    (element coordinates x/y and folio coordinates scene_x/scene_y),
    rotation, font size."""
    out = []
    for n in _nodes(dev):
        src = n.get("text_from") or "UserText"
        info_name = _child_text(n, "info_name") if src == "ElementInfo" else ""
        raw = _child_text(n, "composite_text") if src == "CompositeText" else _child_text(n, "text")
        x, y = _f(n.get("x")), _f(n.get("y"))
        sx, sy = _rotate(x, y, dev.orientation)
        out.append({
            "id": n.get("uuid") or "", "source": {"ElementInfo": "info", "CompositeText": "composite"}.get(src, "user"),
            "info_name": info_name, "text": raw if src != "ElementInfo" else "",
            "value": _value(project, dev, src, info_name, raw),
            "x": x, "y": y, "scene_x": round(dev.x + sx, 2), "scene_y": round(dev.y + sy, 2),
            "rotation": _f(n.get("rotation")), "size": _font_size(n), "default": False,
        })
    if not out:
        x, y = default_label_position(project, dev)
        sx, sy = _rotate(x, y, dev.orientation)
        from .links import effective_label

        out.append({
            "id": DEFAULT_ID, "source": "info", "info_name": "label", "text": "",
            "value": effective_label(project, dev) or "",
            "x": round(x, 2), "y": round(y, 2), "scene_x": round(dev.x + sx, 2), "scene_y": round(dev.y + sy, 2),
            "rotation": 0.0, "size": DEFAULT_FONT_SIZE, "default": True,
        })
    return out


def _find(project: Project, dev: Device, text_id: str, create_default: bool = True):
    """The <dynamic_elmt_text> node for an id / uuid / info name. The
    default label is materialized on demand."""
    if not text_id:
        raise QetParseError("give text_id (a text uuid, 'default:label' or an information name such as 'label')")
    nodes = _nodes(dev)
    for n in nodes:
        if n.get("uuid") == text_id:
            return n
    for n in nodes:
        if n.get("text_from") == "ElementInfo" and _child_text(n, "info_name") == text_id:
            return n
    if text_id in (DEFAULT_ID, "label") and not nodes and create_default:
        x, y = default_label_position(project, dev)
        return _new_node(dev, "ElementInfo", "label", "", x, y)
    raise QetParseError(f"no text '{text_id}' on element {dev.reference or dev.id}")


def _new_node(dev, source, info_name, text, x, y, rotation=0.0, size=DEFAULT_FONT_SIZE):
    node = ET.SubElement(_container(dev, True), "dynamic_elmt_text", {
        "x": f"{x:g}", "y": f"{y:g}", "rotation": f"{rotation:g}", "text_from": source,
        "uuid": "{" + str(_uuid.uuid4()) + "}", "Halignment": "AlignLeft", "Valignment": "AlignTop",
        "frame": "false", "text_width": "-1", "keep_visual_rotation": "true",
    })
    _set_font_size(node, size)
    ET.SubElement(node, "text").text = text if source == "UserText" else ""
    if source == "ElementInfo":
        ET.SubElement(node, "info_name").text = info_name
    elif source == "CompositeText":
        ET.SubElement(node, "composite_text").text = text
    return node


def _snapshot(project, dev, node) -> dict:
    uid = node.get("uuid")
    return next(t for t in list_device_texts(project, dev) if t["id"] == uid)


# ---------------------------------------------------------------- mutations

def move_device_text(project: Project, device_id: str, text_id: str, x=None, y=None, dx=None, dy=None,
                     scene_x=None, scene_y=None, rotation=None) -> dict:
    """Move one displayed text of an element. Give either x/y (element
    coordinates, QET's), scene_x/scene_y (folio coordinates) or dx/dy (an
    offset, in folio coordinates). Returns {"before", "after"}."""
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    materialized = text_id in (DEFAULT_ID, "label") and not _nodes(dev)
    before = next((t for t in list_device_texts(project, dev)
                   if t["id"] == text_id or (t["info_name"] == text_id and t["source"] == "info")), None)
    node = _find(project, dev, text_id)
    cx, cy = _f(node.get("x")), _f(node.get("y"))
    if scene_x is not None and scene_y is not None:
        nx, ny = _unrotate(float(scene_x) - dev.x, float(scene_y) - dev.y, dev.orientation)
    elif x is not None and y is not None:
        nx, ny = float(x), float(y)
    elif dx is not None or dy is not None:
        ox, oy = _unrotate(float(dx or 0), float(dy or 0), dev.orientation)
        nx, ny = cx + ox, cy + oy
    elif rotation is None:
        raise QetParseError("give x/y, scene_x/scene_y, dx/dy or rotation")
    else:
        nx, ny = cx, cy
    for v in (nx, ny):
        if abs(v) > 2000:
            raise QetParseError("STRUCTURAL_CONFLICT: a text must stay near its element (|offset| <= 2000)")
    node.set("x", f"{round(nx, 2):g}")
    node.set("y", f"{round(ny, 2):g}")
    if rotation is not None:
        node.set("rotation", f"{float(rotation) % 360:g}")
    return {"before": before, "after": _snapshot(project, dev, node), "materialized": materialized}


def add_device_text(project: Project, device_id: str, info_name: Optional[str] = None, text: Optional[str] = None,
                    x=None, y=None, dx=None, dy=None, size=None, rotation=0.0) -> dict:
    """Show one more text next to an element: an element information
    (info_name, e.g. 'function', 'comment', 'manufacturer_reference') or a
    free text (text; '%{function}'-style variables make it a composite
    text). Without a position it goes under the element's last text."""
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    if bool(info_name) == bool(text):
        raise QetParseError("give exactly one of info_name or text")
    if info_name and info_name not in INFO_NAMES and info_name not in dev.informations:
        raise QetParseError(f"unknown element information: {info_name} (known: {', '.join(INFO_NAMES)})")
    existing = list_device_texts(project, dev)
    if not _nodes(dev):  # keep the current label where it is shown
        d = existing[0]
        _new_node(dev, "ElementInfo", "label", "", d["x"], d["y"])
        existing = list_device_texts(project, dev)
    if x is None or y is None:
        last = max(existing, key=lambda t: t["scene_y"])
        sx, sy = last["scene_x"] + float(dx or 0), last["scene_y"] + (last["size"] + 4) + float(dy or 0)
        x, y = _unrotate(sx - dev.x, sy - dev.y, dev.orientation)
    size = float(size) if size else DEFAULT_FONT_SIZE
    if not 2 <= size <= 72:
        raise QetParseError("STRUCTURAL_CONFLICT: size must be between 2 and 72")
    if info_name:
        node = _new_node(dev, "ElementInfo", info_name, "", float(x), float(y), float(rotation or 0), size)
    else:
        src = "CompositeText" if "%{" in text else "UserText"
        node = _new_node(dev, src, "", text, float(x), float(y), float(rotation or 0), size)
    return _snapshot(project, dev, node)


def update_device_text(project: Project, device_id: str, text_id: str, size=None, text=None) -> dict:
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    node = _find(project, dev, text_id)
    before = _snapshot(project, dev, node)
    if size is not None:
        size = float(size)
        if not 2 <= size <= 72:
            raise QetParseError("STRUCTURAL_CONFLICT: size must be between 2 and 72")
        _set_font_size(node, size)
    if text is not None:
        if node.get("text_from") == "ElementInfo":
            raise QetParseError("an information text shows the element's value: change the information instead")
        src = "CompositeText" if "%{" in text else "UserText"
        node.set("text_from", src)
        for tag in ("text", "composite_text"):
            c = node.find(tag)
            if c is not None:
                node.remove(c)
        ET.SubElement(node, "text").text = text if src == "UserText" else ""
        if src == "CompositeText":
            ET.SubElement(node, "composite_text").text = text
    return {"before": before, "after": _snapshot(project, dev, node)}


def delete_device_text(project: Project, device_id: str, text_id: str) -> dict:
    """Stop displaying one text (the information itself is kept)."""
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    node = _find(project, dev, text_id, create_default=False)
    before = _snapshot(project, dev, node)
    c = _container(dev, False)
    c.remove(node)
    return before


def reset_device_texts(project: Project, device_id: str) -> list:
    """Back to the default: only the label, at its default place."""
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    before = list_device_texts(project, dev)
    dev.passthrough_children = [c for c in dev.passthrough_children if c.tag != "dynamic_texts"]
    return before


def copy_texts(src: Device, dst: Device) -> None:
    """Give a copy the same text layout (fresh uuids), as QET's copy/paste."""
    c = _container(src, False)
    if c is None:
        return
    new = copy.deepcopy(c)
    for n in new:
        if n.tag == "dynamic_elmt_text":
            n.set("uuid", "{" + str(_uuid.uuid4()) + "}")
    dst.passthrough_children = [x for x in dst.passthrough_children if x.tag != "dynamic_texts"] + [new]


def texts_to_xml(dev: Device) -> Optional[str]:
    c = _container(dev, False)
    return ET.tostring(c, encoding="unicode") if c is not None and len(c) else None


def texts_from_xml(dev: Device, xml_text: Optional[str]) -> None:
    if not xml_text:
        return
    node = ET.fromstring(xml_text)
    for n in node:
        if n.tag == "dynamic_elmt_text":
            n.set("uuid", "{" + str(_uuid.uuid4()) + "}")
    dev.passthrough_children = [x for x in dev.passthrough_children if x.tag != "dynamic_texts"] + [node]
