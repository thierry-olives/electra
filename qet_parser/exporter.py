"""Project -> `.qet` XML (the "reverse export" half of the mission).

Reconstructs a well-formed .qet document: known fields come from the
structured model, everything captured as passthrough by parser.py is
re-emitted from the original ElementTree nodes. Child order is
canonicalized (see model.py's Device/Diagram docstrings) rather than
byte-for-byte preserved -- QET's own loader resolves children by tag
name, not position, so this does not affect round-trip correctness,
only cosmetic diffing against the original file.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from . import xml_schema as S
from .model import Conductor, Device, Diagram, Project, Terminal


def to_string(project: Project) -> str:
    root = _build_project(project)
    ET.indent(root, space="    ")
    # ElementTree escapes CR in attributes but writes it raw in text,
    # where the next XML parse normalizes it away: keep it as &#13; like
    # QET (attribute CRs are already escaped, so any raw CR left is text).
    return ET.tostring(root, encoding="unicode").replace("\r", "&#13;")


def to_bytes(project: Project) -> bytes:
    return to_string(project).encode("utf-8")


def write_file(project: Project, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_string(project))


DEFAULT_TOP_LEVEL_ORDER = ["properties", "newdiagrams", "diagrams", "collection"]


def _build_project(project: Project) -> ET.Element:
    root = ET.Element(
        S.TAG_PROJECT,
        {**project.attrs, S.ATTR_PROJECT_TITLE: project.title, S.ATTR_PROJECT_VERSION: project.version},
    )
    order = list(project.top_level_order) or list(DEFAULT_TOP_LEVEL_ORDER)
    # a node created after parsing (e.g. newdiagrams on a native project)
    # still has to be written even though the original order lacks it
    for key in DEFAULT_TOP_LEVEL_ORDER:
        if key not in order:
            order.insert(order.index("collection") if "collection" in order and key != "collection" else len(order), key)
    for i in range(len(project.extra_top_level)):
        if f"extra:{i}" not in order:
            order.append(f"extra:{i}")

    for key in order:
        if key == "properties" and project.properties_xml is not None:
            root.append(project.properties_xml)
        elif key == "newdiagrams" and project.newdiagrams_xml is not None:
            root.append(project.newdiagrams_xml)
        elif key == "collection" and project.collection_xml is not None:
            root.append(project.collection_xml)
        elif key == "diagrams":
            for diagram in project.diagrams:
                root.append(_build_diagram(diagram))
        elif key.startswith("extra:"):
            idx = int(key.split(":", 1)[1])
            if idx < len(project.extra_top_level):
                root.append(project.extra_top_level[idx])
    return root


def _build_diagram(diagram: Diagram) -> ET.Element:
    attrib = dict(diagram.attrs)
    attrib[S.ATTR_DIAGRAM_TITLE] = diagram.title
    if diagram.order is not None:
        attrib[S.ATTR_DIAGRAM_ORDER] = diagram.order
    elem = ET.Element(S.TAG_DIAGRAM, attrib)

    for child in diagram.passthrough_children:
        elem.append(child)

    elements_el = ET.SubElement(elem, S.TAG_ELEMENTS)
    for dev in diagram.devices:
        elements_el.append(_build_element(dev))

    conductors_el = ET.SubElement(elem, S.TAG_CONDUCTORS)
    terminals_by_local = {
        t.id: (dev.id, t) for dev in diagram.devices for t in dev.terminals
    }
    for cond in diagram.conductors:
        conductors_el.append(_build_conductor(cond, terminals_by_local))

    return elem


def _build_element(dev: Device) -> ET.Element:
    attrib = dict(dev.extra_attrs)
    attrib.update(
        {
            S.ATTR_ELEMENT_TYPE: dev.qet_type,
            S.ATTR_ELEMENT_UUID: dev.id,
            S.ATTR_ELEMENT_X: _fmt_num(dev.x),
            S.ATTR_ELEMENT_Y: _fmt_num(dev.y),
            S.ATTR_ELEMENT_Z: _fmt_num(dev.z),
            S.ATTR_ELEMENT_ORIENTATION: _fmt_num(dev.orientation),
            S.ATTR_ELEMENT_PREFIX: dev.prefix,
            S.ATTR_ELEMENT_FREEZE_LABEL: "true" if dev.freeze_label else "false",
        }
    )
    if dev.status and dev.status != "draft":
        attrib["electra_status"] = dev.status
    if dev.part_id:
        attrib["electra_part_id"] = dev.part_id
    elem = ET.Element(S.TAG_ELEMENT, attrib)

    terminals_el = ET.SubElement(elem, S.TAG_TERMINALS)
    for t in dev.terminals:
        terminals_el.append(_build_terminal(t))

    if dev.informations or dev.has_informations_node:
        info_el = ET.SubElement(elem, S.TAG_ELEMENT_INFORMATIONS)
        for name, value in dev.informations.items():
            child = ET.SubElement(info_el, S.TAG_ELEMENT_INFORMATION, {
                S.ATTR_INFO_NAME: name,
                "show": dev.informations_show.get(name, "1"),
            })
            child.text = value

    if dev.linked_device_uuids:
        links_el = ET.SubElement(elem, S.TAG_LINKS_UUIDS)
        for u in dev.linked_device_uuids:
            ET.SubElement(links_el, S.TAG_LINK_UUID, {S.ATTR_LINK_UUID: u})

    for child in dev.passthrough_children:
        elem.append(child)

    return elem


def _build_terminal(t: Terminal) -> ET.Element:
    attrib = dict(t.extra)
    attrib.update(
        {
            S.ATTR_TERMINAL_ID: t.id,
            S.ATTR_TERMINAL_NAME: t.name,
            S.ATTR_TERMINAL_NUMBER: t.number,
            S.ATTR_TERMINAL_X: _fmt_num(t.x),
            S.ATTR_TERMINAL_Y: _fmt_num(t.y),
            S.ATTR_TERMINAL_ORIENTATION: _fmt_num(t.orientation),
            S.ATTR_TERMINAL_NAME_HIDDEN: "1" if t.name_hidden else "0",
        }
    )
    return ET.Element(S.TAG_TERMINAL, attrib)


def _build_conductor(cond: Conductor, terminals_by_local: dict = None) -> ET.Element:
    attrib = dict(cond.attrs)
    ends = {}
    for i, local in ((1, cond.terminal1_id), (2, cond.terminal2_id)):
        ends[i] = (None, local)
        if cond.uuid_endpoints[i - 1] and terminals_by_local:
            owner = terminals_by_local.get(local)
            if owner is not None and owner[1].uuid:
                ends[i] = (owner[0], owner[1].uuid)
    attrib.update(
        {
            S.ATTR_CONDUCTOR_TERMINAL1: ends[1][1],
            S.ATTR_CONDUCTOR_TERMINAL2: ends[2][1],
            S.ATTR_CONDUCTOR_TYPE: cond.conductor_type,
            S.ATTR_CONDUCTOR_NUM: cond.num,
            S.ATTR_CONDUCTOR_CABLE: cond.cable,
        }
    )
    for i in (1, 2):
        if ends[i][0] is not None:
            attrib[f"element{i}"] = ends[i][0]
    elem = ET.Element(S.TAG_CONDUCTOR, attrib)
    for child in cond.passthrough_children:
        elem.append(child)
    return elem


def _fmt_num(v) -> str:
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)
