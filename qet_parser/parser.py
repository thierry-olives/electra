"""`.qet` XML -> Project.

Known tags/attributes (xml_schema.py) are parsed into the structured
model; everything else is kept as an opaque `xml.etree.ElementTree`
node in a `passthrough_children` / `attrs` / `extra_attrs` bag so that
exporter.py can re-emit it, instead of silently dropping data the
model doesn't understand yet (title-block cosmetics, the embedded
symbol collection, wire-styling attributes, ...).
"""

from __future__ import annotations

import uuid as _uuid
import xml.etree.ElementTree as ET

from . import xml_schema as S
from .model import Conductor, Device, Diagram, Project, QetParseError, Terminal

# Deterministic namespace for synthesizing a stable uuid when an
# <element> has none -- confirmed to happen on real files saved by very
# old QET versions (schema version="0.3", predating the uuid attribute
# entirely; examples/schema_indus.qet in the upstream repo is one).
# Re-parsing the same legacy file twice yields the same synthetic ids.
_LEGACY_UUID_NAMESPACE = _uuid.UUID("2f6a6d4a-30c1-4e0c-9f34-9f6a2f0b6a11")


def parse_file(path: str) -> Project:
    with open(path, "rb") as f:
        return parse_bytes(f.read())


def parse_string(xml_text: str) -> Project:
    return parse_bytes(xml_text.encode("utf-8"))


def parse_bytes(xml_bytes: bytes) -> Project:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise QetParseError(f"not well-formed XML: {exc}") from exc

    if root.tag != S.TAG_PROJECT:
        raise QetParseError(f"expected root <{S.TAG_PROJECT}>, got <{root.tag}>")

    project = Project(
        title=root.get(S.ATTR_PROJECT_TITLE, ""),
        version=root.get(S.ATTR_PROJECT_VERSION, "0.80"),
        attrs={k: v for k, v in root.attrib.items()
               if k not in (S.ATTR_PROJECT_TITLE, S.ATTR_PROJECT_VERSION)},
    )

    seen_diagrams = False
    for child in root:
        if child.tag == S.TAG_PROPERTIES:
            project.properties_xml = child
            project.top_level_order.append("properties")
        elif child.tag == S.TAG_NEWDIAGRAMS:
            project.newdiagrams_xml = child
            project.top_level_order.append("newdiagrams")
        elif child.tag == S.TAG_COLLECTION:
            project.collection_xml = child
            project.top_level_order.append("collection")
        elif child.tag == S.TAG_DIAGRAM:
            project.diagrams.append(_parse_diagram(child, len(project.diagrams)))
            if not seen_diagrams:
                project.top_level_order.append("diagrams")
                seen_diagrams = True
        else:
            # <titleblocktemplates>, <usage>, <terminal_strips>, anything a
            # future QET adds: kept verbatim, in place.
            project.top_level_order.append(f"extra:{len(project.extra_top_level)}")
            project.extra_top_level.append(child)

    _dedupe_diagram_ids(project)
    _apply_definitions(project)
    _resolve_conductor_endpoints(project)
    return project


def _dedupe_diagram_ids(project: Project) -> None:
    """Diagram ids must be unique (they key every folio lookup). A
    duplicated `order` attribute (hand-edited / concatenated files) gets
    a deterministic suffix; the order attribute itself is untouched."""
    seen = set()
    for d in project.diagrams:
        if d.id in seen:
            n = 2
            while f"{d.id}~{n}" in seen:
                n += 1
            new = f"{d.id}~{n}"
            d.id = new
            for dev in d.devices:
                dev.diagram_id = new
            for c in d.conductors:
                c.diagram_id = new
        seen.add(d.id)


def _parse_diagram(elem: ET.Element, position: int = 0) -> Diagram:
    attrs = dict(elem.attrib)
    title = attrs.pop(S.ATTR_DIAGRAM_TITLE, "")
    order = attrs.pop(S.ATTR_DIAGRAM_ORDER, None)
    # no order attribute (very old files): QET orders folios by position,
    # so use the 1-based position -- deterministic across re-parses
    # (previously the memory address of the XML node). Kept as the order
    # so the exported file carries it; duplicates are fixed afterwards.
    if order is None:
        order = str(position + 1)
    diagram_id = order

    diagram = Diagram(id=diagram_id, title=title, order=order, attrs=attrs)

    for child in elem:
        if child.tag == S.TAG_ELEMENTS:
            for index, el in enumerate(e for e in child if e.tag == S.TAG_ELEMENT):
                diagram.devices.append(_parse_element(el, diagram_id, index))
        elif child.tag == S.TAG_CONDUCTORS:
            for cd in child:
                if cd.tag == S.TAG_CONDUCTOR:
                    diagram.conductors.append(_parse_conductor(cd, diagram_id))
        else:
            # <defaultconductor>, <images>, and anything else future
            # QET versions add: preserved verbatim, original order.
            diagram.passthrough_children.append(child)

    return diagram


def _parse_element(elem: ET.Element, diagram_id: str, index: int) -> Device:
    attrs = dict(elem.attrib)
    qet_type = attrs.pop(S.ATTR_ELEMENT_TYPE, "")
    x = _num(attrs.pop(S.ATTR_ELEMENT_X, 0))
    y = _num(attrs.pop(S.ATTR_ELEMENT_Y, 0))

    raw_uuid = attrs.pop(S.ATTR_ELEMENT_UUID, "")
    if raw_uuid:
        dev_id = raw_uuid
    else:
        # Legacy file predating the uuid attribute (schema version <
        # 0.80, e.g. version="0.3" -- confirmed on a real file). QET
        # itself assigns a uuid to these on next save; we synthesize a
        # deterministic one so the model always has a stable identity
        # instead of hard-failing on files a user may still have lying
        # around. Flagged via Device.extra_attrs so a caller can tell.
        dev_id = str(
            _uuid.uuid5(_LEGACY_UUID_NAMESPACE, f"{diagram_id}:{index}:{qet_type}:{x}:{y}")
        )

    dev = Device(
        id=dev_id,
        diagram_id=diagram_id,
        qet_type=qet_type,
        x=x,
        y=y,
        z=_num(attrs.pop(S.ATTR_ELEMENT_Z, 0)),
        orientation=int(_num(attrs.pop(S.ATTR_ELEMENT_ORIENTATION, 0))),
        prefix=attrs.pop(S.ATTR_ELEMENT_PREFIX, ""),
        freeze_label=_bool(attrs.pop(S.ATTR_ELEMENT_FREEZE_LABEL, "false")),
    )
    # Electra-only lifecycle fields, persisted as namespaced attributes so
    # they survive the .qet snapshot each Revision stores.
    dev.status = attrs.pop("electra_status", "draft") or "draft"
    dev.part_id = attrs.pop("electra_part_id", None) or None
    dev.extra_attrs = attrs  # whatever's left over
    if not raw_uuid:
        dev.electrical_properties["_synthesized_uuid"] = True

    for child in elem:
        if child.tag == S.TAG_TERMINALS:
            for t in child:
                if t.tag == S.TAG_TERMINAL:
                    dev.terminals.append(_parse_terminal(t, dev.id))
        elif child.tag == S.TAG_ELEMENT_INFORMATIONS:
            dev.has_informations_node = True
            for info in child:
                if info.tag == S.TAG_ELEMENT_INFORMATION:
                    name = info.get(S.ATTR_INFO_NAME)
                    if name is not None:
                        dev.informations[name] = info.text or ""
                        show = info.get("show")
                        if show is not None:
                            dev.informations_show[name] = show
        elif child.tag == S.TAG_LINKS_UUIDS:
            for lu in child:
                if lu.tag == S.TAG_LINK_UUID:
                    u = lu.get(S.ATTR_LINK_UUID)
                    if u:
                        dev.linked_device_uuids.append(u)
        else:
            # <inputs>, <dynamic_texts>, <texts_groups>, future additions
            dev.passthrough_children.append(child)

    return dev


def _parse_terminal(elem: ET.Element, device_id: str) -> Terminal:
    attrs = dict(elem.attrib)
    t = Terminal(
        id=attrs.pop(S.ATTR_TERMINAL_ID, ""),
        device_id=device_id,
        x=_num(attrs.pop(S.ATTR_TERMINAL_X, 0)),
        y=_num(attrs.pop(S.ATTR_TERMINAL_Y, 0)),
        orientation=int(_num(attrs.pop(S.ATTR_TERMINAL_ORIENTATION, 0))),
        name=attrs.pop(S.ATTR_TERMINAL_NAME, "_"),
        number=attrs.pop(S.ATTR_TERMINAL_NUMBER, "_"),
        name_hidden=_bool(attrs.pop(S.ATTR_TERMINAL_NAME_HIDDEN, "0")),
    )
    t.extra = attrs
    if t.id == "":
        raise QetParseError(f"<terminal> on device {device_id} missing required id attribute")
    return t


def _parse_conductor(elem: ET.Element, diagram_id: str) -> Conductor:
    attrs = dict(elem.attrib)
    t1 = attrs.pop(S.ATTR_CONDUCTOR_TERMINAL1, None)
    t2 = attrs.pop(S.ATTR_CONDUCTOR_TERMINAL2, None)
    if t1 is None or t2 is None:
        raise QetParseError("<conductor> missing terminal1/terminal2")

    e1 = attrs.pop(S.ATTR_CONDUCTOR_ELEMENT1, None)
    e2 = attrs.pop(S.ATTR_CONDUCTOR_ELEMENT2, None)
    cond = Conductor(
        id=f"{t1}-{t2}",
        diagram_id=diagram_id,
        terminal1_id=t1,
        terminal2_id=t2,
        conductor_type=attrs.pop(S.ATTR_CONDUCTOR_TYPE, "multi"),
        num=attrs.pop(S.ATTR_CONDUCTOR_NUM, ""),
        cable=attrs.pop(S.ATTR_CONDUCTOR_CABLE, ""),
        uuid_endpoints=(e1 is not None, e2 is not None),
    )
    # uuid-form endpoints (QET >= 0.9): remember the element uuid until
    # _resolve_conductor_endpoints maps the terminal uuid to a local id.
    cond.device1_id = e1
    cond.device2_id = e2
    cond.attrs = attrs
    cond.passthrough_children = list(elem)
    return cond


def _apply_definitions(project: Project) -> None:
    """Copy link_type / kind informations from each device's definition
    and give every instance terminal its definition uuid + kind, matched
    by dock position (collection.match_definition_terminal)."""
    from .collection import match_definition_terminal, terminal_capacity

    defs = project.definitions
    missing = []  # (device, definition terminal) the instance lacks
    for diagram in project.diagrams:
        for dev in diagram.devices:
            definition = defs.get(dev.qet_type)
            if definition is None:
                continue
            dev.link_type = definition.link_type
            dev.kind_informations = dict(definition.kind_informations)
            matched = set()
            for t in dev.terminals:
                dt = match_definition_terminal(definition, t.x, t.y, t.orientation)
                if dt is not None:
                    t.uuid = dt.uuid
                    t.kind = dt.type
                    t.max_connections = max(t.max_connections, terminal_capacity(definition))
                    matched.add(id(dt))
            for dt in definition.terminals:
                if id(dt) not in matched and dt.uuid:
                    missing.append((dev, dt, definition))
    # QET builds an element's terminals from its *definition*; the
    # instance <terminals> list can lag behind a definition that gained
    # a terminal later (seen on a real upstream example, where 12
    # conductors pointed at such terminals). Materialize them, like QET
    # does on its next save, so those conductors resolve.
    if missing:
        new_ids = project._next_local_terminal_id_block(len(missing))
        for (dev, dt, definition), new_id in zip(missing, new_ids):
            dev.terminals.append(
                Terminal(
                    id=new_id, device_id=dev.id, x=dt.x, y=dt.y,
                    orientation=dt.orientation, uuid=dt.uuid, kind=dt.type,
                    max_connections=terminal_capacity(definition),
                )
            )


def _resolve_conductor_endpoints(project: Project) -> None:
    """Fill in Conductor.device1_id/device2_id and normalize terminal ids
    to the document-local id, within the same diagram (QET conductors
    never cross folios). Two endpoint encodings exist in real files:
    ``terminal1="118"`` (local id, every version) and
    ``element1="{elmt uuid}" terminal1="{terminal uuid}"`` (QET >= 0.9,
    ~700 conductors in the upstream examples). Before this fix the
    second form was left unresolved."""
    for diagram in project.diagrams:
        by_local_id = {}
        by_uuid = {}
        for dev in diagram.devices:
            for t in dev.terminals:
                by_local_id[t.id] = dev.id
                if t.uuid:
                    by_uuid[(dev.id, t.uuid)] = t.id
        for cond in diagram.conductors:
            for i in (1, 2):
                uuid_form = cond.uuid_endpoints[i - 1]
                raw_t = getattr(cond, f"terminal{i}_id")
                if uuid_form:
                    elmt = getattr(cond, f"device{i}_id")
                    local = by_uuid.get((elmt, raw_t))
                    if local is not None:
                        setattr(cond, f"terminal{i}_id", local)
                        setattr(cond, f"device{i}_id", elmt)
                    else:
                        setattr(cond, f"device{i}_id", None)
                else:
                    setattr(cond, f"device{i}_id", by_local_id.get(raw_t))
            cond.id = f"{cond.terminal1_id}-{cond.terminal2_id}"


def _num(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return 0


def _bool(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes")
