"""Folios (QET "diagrams"): border/grid geometry, grid positions
("B3"), folio labels, title-block variables, project properties, and
the folio-level operations (add / delete / reorder / duplicate /
edit title block).

Geometry is a direct port of BorderTitleBlock::insideBorderRect() and
::convertPosition() from the QET source: Diagram::margin = 5, row header
width and column header height = 20 by default, columns are numbered
from 1 (QET's "border-columns_0" off), rows are lettered A, B, ... Z,
AA, AB...
"""

from __future__ import annotations

import copy
import math
import uuid as _uuid
import xml.etree.ElementTree as ET
from typing import Optional

from .infos import BORDER_KEYS, FOLIO_INFO_KEYS, is_true
from .model import Conductor, Device, Diagram, Project, QetParseError, Terminal

MARGIN = 5.0
ROWS_HEADER_WIDTH = 20.0
COLUMNS_HEADER_HEIGHT = 20.0
DEFAULT_BORDER = {"cols": 17, "colsize": 60, "rows": 8, "rowsize": 80}


# ---------------------------------------------------------------- geometry


def _f(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return float(default)


def border_of(diagram: Diagram) -> dict:
    a = diagram.attrs
    return {
        "cols": int(_f(a.get("cols"), DEFAULT_BORDER["cols"])),
        "colsize": _f(a.get("colsize"), DEFAULT_BORDER["colsize"]),
        "rows": int(_f(a.get("rows"), DEFAULT_BORDER["rows"])),
        "rowsize": _f(a.get("rowsize"), DEFAULT_BORDER["rowsize"]),
        "displaycols": a.get("displaycols", "true") != "false",
        "displayrows": a.get("displayrows", "true") != "false",
    }


def inside_border_rect(diagram: Diagram):
    b = border_of(diagram)
    left, top = MARGIN, MARGIN
    width, height = b["colsize"] * b["cols"], b["rowsize"] * b["rows"]
    if b["displayrows"]:
        left += ROWS_HEADER_WIDTH
    else:
        width += ROWS_HEADER_WIDTH
    if b["displaycols"]:
        top += COLUMNS_HEADER_HEIGHT
    else:
        height += COLUMNS_HEADER_HEIGHT
    return left, top, width, height


def increment_letters(s: str) -> str:
    if not s:
        return "A"
    if s[-1] != "Z":
        return s[:-1] + chr(ord(s[-1]) + 1)
    return increment_letters(s[:-1]) + "A"


def row_letter(n: int) -> str:
    letter = "A"
    for _ in range(1, n):
        letter = increment_letters(letter)
    return letter


def grid_position(diagram: Diagram, x: float, y: float) -> Optional[dict]:
    """{"row": "B", "column": 3, "text": "B3"} or None if outside the
    border (QET displays "-")."""
    left, top, width, height = inside_border_rect(diagram)
    if not (left <= x < left + width and top <= y < top + height):
        return None
    b = border_of(diagram)
    column = int(math.ceil((x - left) / b["colsize"]))
    row = int(math.ceil((y - top) / b["rowsize"]))
    if column < 1 or row < 1:  # exactly on the inside border edge
        column, row = max(column, 1), max(row, 1)
    letter = row_letter(row)
    return {"row": letter, "column": column, "text": f"{letter}{column}"}


def cell_rect(diagram: Diagram, cell: str):
    """Reverse of grid_position ("B3" -> x, y, w, h), None if invalid."""
    import re

    m = re.match(r"^\s*([A-Za-z]+)\s*(\d{1,4})\s*$", cell or "")
    if not m:
        return None
    b = border_of(diagram)
    row = 0
    for c in m.group(1).upper():
        row = row * 26 + (ord(c) - ord("A") + 1)
    column = int(m.group(2))
    if not (1 <= row <= b["rows"] and 1 <= column <= b["cols"]):
        return None
    left, top, _, _ = inside_border_rect(diagram)
    return (
        left + (column - 1) * b["colsize"],
        top + (row - 1) * b["rowsize"],
        b["colsize"],
        b["rowsize"],
    )


# ------------------------------------------------------------ folio labels


def folio_index(project: Project, diagram: Diagram) -> int:
    for i, d in enumerate(project.diagrams):
        if d is diagram or d.id == diagram.id:
            return i
    raise QetParseError(f"no such diagram: {diagram.id}")


def folio_label(project: Project, diagram: Diagram) -> str:
    """The resolved "folio" field (%F): QET's default "%id" becomes the
    1-based folio index, "%total" the folio count."""
    raw = diagram.attrs.get("folio", "%id")
    idx = folio_index(project, diagram) + 1
    total = len(project.diagrams)
    return (
        raw.replace("%autonum", str(idx))
        .replace("%total", str(total))
        .replace("%id", str(idx))
    )


def element_position(project: Project, device: Device, fmt: str = "%f-%l%c") -> str:
    """A device's cross-reference position string, QET's XRef/report
    default label "%f-%l%c" -> e.g. "3-B4"."""
    diagram = project._diagram_of(device.diagram_id)
    pos = grid_position(diagram, device.x, device.y)
    from .formula import assign_position_variables

    return assign_position_variables(fmt, project, diagram, pos)


# ---------------------------------------------------------- project props


def project_properties(project: Project) -> dict:
    out = {}
    if project.properties_xml is not None:
        for p in project.properties_xml:
            if p.tag == "property" and p.get("name"):
                out[p.get("name")] = p.text or ""
    return out


def set_project_properties(project: Project, values: dict) -> dict:
    """Upsert project variables (usable as %{name} in title blocks and
    formulas). A value of None deletes the key. Returns the old values."""
    if project.properties_xml is None:
        project.properties_xml = ET.Element("properties")
    before = project_properties(project)
    existing = {p.get("name"): p for p in project.properties_xml if p.tag == "property"}
    for name, value in values.items():
        node = existing.get(name)
        if value is None:
            if node is not None:
                project.properties_xml.remove(node)
            continue
        if node is None:
            node = ET.SubElement(project.properties_xml, "property", {"show": "1", "name": name})
        node.text = str(value)
    return {k: before.get(k) for k in values}


def titleblock_variables(project: Project, diagram: Diagram) -> dict:
    idx = folio_index(project, diagram)
    total = len(project.diagrams)
    v = {k: diagram.attrs.get(k, "") for k in FOLIO_INFO_KEYS}
    v["title"] = diagram.title
    v["folio"] = folio_label(project, diagram)
    v["folio-id"] = str(idx + 1)
    v["folio-total"] = str(total)
    v["previous-folio-num"] = folio_label(project, project.diagrams[idx - 1]) if idx > 0 else ""
    v["next-folio-num"] = folio_label(project, project.diagrams[idx + 1]) if idx + 1 < total else ""
    v["projecttitle"] = project.title
    for k, val in project_properties(project).items():
        v.setdefault(k, val)
    return v


def resolve_titleblock_text(text: str, variables: dict) -> str:
    import re

    return re.sub(r"%\{([^}]+)\}", lambda m: variables.get(m.group(1), ""), text or "")


def folio_to_dict(project: Project, diagram: Diagram) -> dict:
    b = border_of(diagram)
    return {
        "id": diagram.id,
        "index": folio_index(project, diagram),
        "folio_label": folio_label(project, diagram),
        "title": diagram.title,
        "fields": {k: diagram.attrs.get(k, "") for k in FOLIO_INFO_KEYS if k != "title"},
        "custom_fields": folio_custom_fields(diagram),
        "kind": __import__("qet_parser.distribution", fromlist=["x"]).folio_kind(diagram),
        "titleblock_template": diagram.attrs.get("titleblocktemplate", ""),
        "border": b,
        "device_count": len(diagram.devices),
        "conductor_count": len(diagram.conductors),
    }


# -------------------------------------------------------------- mutations


def _newdiagram_defaults(project: Project) -> dict:
    attrs = {}
    nd = project.newdiagrams_xml
    if nd is not None:
        border = nd.find("border")
        if border is not None:
            attrs.update(border.attrib)
        inset = nd.find("inset")
        if inset is not None:
            attrs.update({k: v for k, v in inset.attrib.items() if k != "title"})
    for k, v in DEFAULT_BORDER.items():
        attrs.setdefault(k, str(v))
    attrs.setdefault("folio", "%id")
    return attrs


def _renumber_orders(project: Project) -> dict:
    """QET writes order = index + 1 on save. Diagram ids here ARE the
    order attribute (see parser), so renumbering moves ids too; returns
    {old_id: new_id} for every diagram whose id changed."""
    mapping = {}
    for i, d in enumerate(project.diagrams):
        new = str(i + 1)
        if d.id != new:
            mapping[d.id] = new
    if not mapping:
        return mapping
    for i, d in enumerate(project.diagrams):
        new = str(i + 1)
        d.id = new
        d.order = new
        for dev in d.devices:
            dev.diagram_id = new
        for c in d.conductors:
            c.diagram_id = new
    return mapping


def create_diagram(project: Project, title: str = "", position: Optional[int] = None, fields: Optional[dict] = None) -> tuple:
    attrs = _newdiagram_defaults(project)
    for k, v in (fields or {}).items():
        if k not in FOLIO_INFO_KEYS + BORDER_KEYS:
            raise QetParseError(f"unknown folio field: {k}")
        attrs[k] = str(v)
    attrs.pop("order", None)
    d = Diagram(id="__new__", title=title, order=None, attrs=attrs)
    nd = project.newdiagrams_xml
    default_cond = nd.find("conductors") if nd is not None else None
    d.passthrough_children.append(
        ET.Element("defaultconductor", dict(default_cond.attrib) if default_cond is not None else {"type": "multi"})
    )
    if position is None or position >= len(project.diagrams):
        project.diagrams.append(d)
    else:
        project.diagrams.insert(max(position, 0), d)
    mapping = _renumber_orders(project)
    return d, mapping


def delete_diagram(project: Project, diagram_id: str) -> tuple:
    d = project._diagram_of(diagram_id)
    removed_ids = {dev.id for dev in d.devices}
    project.diagrams = [x for x in project.diagrams if x is not d]
    # drop dangling cross-folio links (xref / folio reports) to its devices
    for _, dev in project._all_devices():
        dev.linked_device_uuids = [u for u in dev.linked_device_uuids if u not in removed_ids]
    mapping = _renumber_orders(project)
    return d, mapping


def move_diagram(project: Project, diagram_id: str, new_position: int) -> dict:
    d = project._diagram_of(diagram_id)
    rest = [x for x in project.diagrams if x is not d]
    new_position = max(0, min(new_position, len(rest)))
    rest.insert(new_position, d)
    project.diagrams = rest
    return _renumber_orders(project)


def duplicate_diagram(project: Project, diagram_id: str, title: Optional[str] = None) -> tuple:
    """QET 0.101 "duplicate folio": copy with all metadata, devices and
    conductors; new uuids and terminal ids; links between copied devices
    are remapped, links pointing outside the folio are dropped."""
    src = project._diagram_of(diagram_id)
    new = Diagram(
        id="__dup__",
        title=title if title is not None else f"{src.title} (copie)",
        attrs=copy.deepcopy(src.attrs),
        passthrough_children=copy.deepcopy(src.passthrough_children),
    )
    if "uuid" in new.attrs:  # a folio uuid must stay unique (QET >= 0.100)
        new.attrs["uuid"] = "{" + str(_uuid.uuid4()) + "}"
    n_terms = sum(len(d.terminals) for d in src.devices)
    new_tids = iter(project._next_local_terminal_id_block(n_terms))
    dev_map, term_map = {}, {}
    for dev in src.devices:
        dev_map[dev.id] = "{" + str(_uuid.uuid4()) + "}"
    for dev in src.devices:
        nd = copy.deepcopy(dev)
        nd.id = dev_map[dev.id]
        nd.diagram_id = new.id
        nd.linked_device_uuids = [dev_map[u] for u in dev.linked_device_uuids if u in dev_map]
        for t in nd.terminals:
            nt = next(new_tids)
            term_map[t.id] = nt
            t.id = nt
            t.device_id = nd.id
        new.devices.append(nd)
    for c in src.conductors:
        nc = copy.deepcopy(c)
        nc.terminal1_id = term_map.get(c.terminal1_id, c.terminal1_id)
        nc.terminal2_id = term_map.get(c.terminal2_id, c.terminal2_id)
        nc.device1_id = dev_map.get(c.device1_id)
        nc.device2_id = dev_map.get(c.device2_id)
        nc.id = f"{nc.terminal1_id}-{nc.terminal2_id}"
        new.conductors.append(nc)
    idx = project.diagrams.index(src)
    project.diagrams.insert(idx + 1, new)
    mapping = _renumber_orders(project)
    for dev in new.devices:
        dev.diagram_id = new.id
    for c in new.conductors:
        c.diagram_id = new.id
    return new, mapping


def update_folio(project: Project, diagram_id: str, fields: dict) -> dict:
    """Edit title-block fields and/or border settings. Returns old values."""
    d = project._diagram_of(diagram_id)
    before = {}
    for k, v in fields.items():
        if k == "title":
            before[k] = d.title
            d.title = str(v)
            continue
        if k not in FOLIO_INFO_KEYS + BORDER_KEYS + ["titleblocktemplate"]:
            raise QetParseError(f"unknown folio field: {k}")
        if k in ("cols", "rows") and int(float(v)) < 1:
            raise QetParseError(f"STRUCTURAL_CONFLICT: {k} must be >= 1")
        before[k] = d.attrs.get(k)
        d.attrs[k] = str(v)
    return before


def folio_custom_fields(diagram: Diagram) -> dict:
    """Folio-level additional title block fields (<diagram><properties>)."""
    out = {}
    for child in diagram.passthrough_children:
        if child.tag == "properties":
            for p in child:
                if p.tag == "property" and p.get("name"):
                    out[p.get("name")] = p.text or ""
    return out


def set_folio_custom_fields(diagram: Diagram, values: dict) -> dict:
    node = next((c for c in diagram.passthrough_children if c.tag == "properties"), None)
    if node is None:
        node = ET.Element("properties")
        diagram.passthrough_children.append(node)
    before = folio_custom_fields(diagram)
    existing = {p.get("name"): p for p in node if p.tag == "property"}
    for name, value in values.items():
        p = existing.get(name)
        if value is None:
            if p is not None:
                node.remove(p)
            continue
        if p is None:
            p = ET.SubElement(node, "property", {"show": "1", "name": name})
        p.text = str(value)
    return {k: before.get(k) for k in values}


def clear_diagram(project: Project, diagram_id: str) -> tuple:
    """Remove every device and conductor of one folio (the folio itself,
    its title block and border stay). Links from other folios to the
    removed devices (cross-references, folio reports) are dropped too.
    Returns (devices removed, conductors removed)."""
    d = project._diagram_of(diagram_id)
    removed = {dev.id for dev in d.devices}
    n_dev, n_cond = len(d.devices), len(d.conductors)
    d.devices = []
    d.conductors = []
    for _, dev in project._all_devices():
        dev.linked_device_uuids = [u for u in dev.linked_device_uuids if u not in removed]
    return n_dev, n_cond


# ---------------------------------------------------------------- new-folio defaults
# QET "Propriétés du projet > Nouveaux folios": the <newdiagrams> node holds
# the border, title block (inset) and conductor defaults that every folio
# created afterwards starts from.

INSET_DEFAULT_KEYS = [k for k in FOLIO_INFO_KEYS if k != "title"]
CONDUCTOR_DEFAULT_KEYS = ["type", "num", "formula", "function", "tension_protocol", "conductor_color", "conductor_section"]


def get_new_folio_defaults(project: Project) -> dict:
    nd = project.newdiagrams_xml
    out = {"border": {k: str(v) for k, v in DEFAULT_BORDER.items()}, "inset": {}, "conductors": {}}
    if nd is None:
        return out
    for tag, key in (("border", "border"), ("inset", "inset"), ("conductors", "conductors")):
        node = nd.find(tag)
        if node is not None:
            out[key].update(dict(node.attrib))
    out["inset"].pop("title", None)
    return out


def set_new_folio_defaults(project: Project, border: Optional[dict] = None, inset: Optional[dict] = None,
                           conductors: Optional[dict] = None) -> dict:
    """Change the defaults used by create_diagram. Returns the old values."""
    if not (border or inset or conductors):
        raise QetParseError("give border, inset and/or conductors")
    checks = {"border": (border, BORDER_KEYS), "inset": (inset, INSET_DEFAULT_KEYS),
              "conductors": (conductors, CONDUCTOR_DEFAULT_KEYS)}
    for name, (values, allowed) in checks.items():
        for k, v in (values or {}).items():
            if k not in allowed:
                raise QetParseError(f"unknown {name} default: {k}")
            if name == "border" and k in ("cols", "rows", "colsize", "rowsize"):
                try:
                    n = float(v)
                except (TypeError, ValueError):
                    raise QetParseError(f"invalid {k}: {v!r}")
                if n < 1 or (k in ("colsize", "rowsize") and n < 10):
                    raise QetParseError(f"STRUCTURAL_CONFLICT: {k} out of range: {v}")
    before = get_new_folio_defaults(project)
    if project.newdiagrams_xml is None:
        project.newdiagrams_xml = ET.Element("newdiagrams")
        if "newdiagrams" not in project.top_level_order:
            project.top_level_order.insert(min(1, len(project.top_level_order)), "newdiagrams")
    nd = project.newdiagrams_xml
    for tag, values in (("border", border), ("inset", inset), ("conductors", conductors)):
        if not values:
            continue
        node = nd.find(tag)
        if node is None:
            node = ET.SubElement(nd, tag)
        for k, v in values.items():
            node.set(k, "" if v is None else str(v))
    return before
