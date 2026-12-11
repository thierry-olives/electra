"""Copy / cut / paste (QET's Ctrl+C / Ctrl+X / Ctrl+V), including between
folios and between projects.

copy_fragment() serializes a selection into a self-contained, JSON-able
"fragment": the devices (symbol type, placement, informations, terminals),
the conductors running between two selected devices, the links between
two selected devices, and the XML *definition* of every symbol used, so
the fragment can be pasted into a project whose embedded collection does
not contain that symbol yet (paste imports it, as QET does).

paste_fragment() recreates it on a folio: fresh uuids and terminal ids;
a label is kept when it is still free in the target project (so cut +
paste keeps K1 as K1) and otherwise gets the next free designation (copy
+ paste in the same project gives K2).
"""

from __future__ import annotations

import copy
import uuid as _uuid
import xml.etree.ElementTree as ET

from .element_texts import texts_from_xml, texts_to_xml
from .elements import next_free_designation
from .model import Conductor, Device, Project, QetParseError, Terminal


def _definition_element_xml(project: Project, type_uri: str):
    """The <element name="..."> node (with its <definition>) for a type URI."""
    if project.collection_xml is None or not type_uri.startswith("embed://"):
        return None
    parts = type_uri[len("embed://"):].split("/")
    node = project.collection_xml
    for cat in parts[:-1]:
        node = next((c for c in node if c.tag == "category" and c.get("name") == cat), None)
        if node is None:
            return None
    return next((c for c in node if c.tag == "element" and c.get("name") == parts[-1]), None)


def copy_fragment(project: Project, device_ids: list) -> dict:
    ids = list(dict.fromkeys(device_ids))
    devs = []
    for i in ids:
        d = project._find_device_by_id(i)
        if d is None:
            raise QetParseError(f"no such device: {i}")
        devs.append(d)
    if not devs:
        raise QetParseError("nothing to copy")
    sel = {d.id for d in devs}
    out_devs, definitions = [], {}
    for d in devs:
        out_devs.append({
            "key": d.id, "qet_type": d.qet_type, "x": d.x, "y": d.y, "z": d.z, "orientation": d.orientation,
            "prefix": d.prefix, "freeze_label": d.freeze_label, "informations": dict(d.informations),
            "link_type": d.link_type, "kind_informations": dict(d.kind_informations),
            "part_id": d.part_id, "status": d.status,
            "texts_xml": texts_to_xml(d),
            "terminals": [{"id": t.id, "name": t.name, "number": t.number, "x": t.x, "y": t.y,
                           "orientation": t.orientation, "uuid": t.uuid, "kind": t.kind, "name_hidden": t.name_hidden}
                          for t in d.terminals],
        })
        if d.qet_type not in definitions:
            el = _definition_element_xml(project, d.qet_type)
            if el is not None:
                definitions[d.qet_type] = ET.tostring(el, encoding="unicode")
    conductors = []
    for diag, c in project._all_conductors():
        if c.device1_id in sel and c.device2_id in sel:
            conductors.append({
                "a": [c.device1_id, c.terminal1_id], "b": [c.device2_id, c.terminal2_id],
                "num": c.num, "type": c.conductor_type, "cable": c.cable, "attrs": dict(c.attrs),
            })
    links = []
    for d in devs:
        for u in d.linked_device_uuids:
            if u in sel and [u, d.id] not in links:
                links.append([d.id, u])
    return {
        "format": "electra-fragment/1",
        "source_project": project.title,
        "origin": {"x": min(d.x for d in devs), "y": min(d.y for d in devs)},
        "devices": out_devs, "conductors": conductors, "links": links, "definitions": definitions,
    }


def _import_definition(project: Project, type_uri: str, xml_text: str) -> bool:
    if project.definitions.get(type_uri) is not None or not type_uri.startswith("embed://"):
        return False
    if project.collection_xml is None:
        project.collection_xml = ET.Element("collection")
    parts = type_uri[len("embed://"):].split("/")
    node = project.collection_xml
    for cat in parts[:-1]:
        nxt = next((c for c in node if c.tag == "category" and c.get("name") == cat), None)
        if nxt is None:
            nxt = ET.SubElement(node, "category", {"name": cat})
        node = nxt
    node.append(ET.fromstring(xml_text))
    project.invalidate_definitions()
    return True


def paste_fragment(project: Project, diagram_id: str, fragment: dict, x=None, y=None, dx=None, dy=None) -> dict:
    """Paste at (x, y) = where the fragment's top-left device goes, or at
    an offset (dx, dy) from where it was copied. Returns
    {"created": [Device], "mapping": {old id: new id}, "imported_types": [...]}."""
    if not isinstance(fragment, dict) or fragment.get("format") != "electra-fragment/1":
        raise QetParseError("not an Electra clipboard fragment")
    diagram = project._diagram_of(diagram_id)
    ox, oy = fragment["origin"]["x"], fragment["origin"]["y"]
    if x is not None and y is not None:
        offx, offy = x - ox, y - oy
    else:
        offx, offy = (dx or 0), (dy or 0)
    imported = [u for u, xml in (fragment.get("definitions") or {}).items() if _import_definition(project, u, xml)]

    specs = fragment.get("devices") or []
    n_terms = sum(len(s["terminals"]) for s in specs)
    new_tids = iter(project._next_local_terminal_id_block(n_terms))
    mapping, term_map, created = {}, {}, []
    used = {d.reference for _, d in project._all_devices() if d.reference}
    for s in specs:
        new_id = "{" + str(_uuid.uuid4()) + "}"
        infos = dict(s.get("informations") or {})
        label = infos.get("label", "")
        if label and label in used:
            label = next_free_designation(project, label)
            while label in used:
                label = next_free_designation(project, label)
        if label:
            infos["label"] = label
            used.add(label)
        if label != (s.get("informations") or {}).get("label"):
            infos.pop("formula", None)  # the numbering formula no longer describes the new label
        dev = Device(
            id=new_id, diagram_id=diagram.id, qet_type=s["qet_type"],
            x=s["x"] + offx, y=s["y"] + offy, z=s.get("z", 0), orientation=s.get("orientation", 0),
            prefix=s.get("prefix", ""), freeze_label=bool(s.get("freeze_label")), informations=infos,
            link_type=s.get("link_type", "simple"), kind_informations=dict(s.get("kind_informations") or {}),
            part_id=s.get("part_id"), status=s.get("status", "draft"),
        )
        texts_from_xml(dev, s.get("texts_xml"))
        for t in s["terminals"]:
            nt = next(new_tids)
            term_map[(s["key"], t["id"])] = nt
            dev.terminals.append(Terminal(
                id=nt, device_id=new_id, x=t["x"], y=t["y"], orientation=t["orientation"], name=t.get("name", "_"),
                number=t.get("number", "_"), name_hidden=bool(t.get("name_hidden")), uuid=t.get("uuid"),
                kind=t.get("kind", "Generic"),
            ))
        diagram.devices.append(dev)
        mapping[s["key"]] = dev
        created.append(dev)
    for c in fragment.get("conductors") or []:
        a = term_map.get(tuple(c["a"]))
        b = term_map.get(tuple(c["b"]))
        if a is None or b is None:
            continue
        diagram.conductors.append(Conductor(
            id=f"{a}-{b}", diagram_id=diagram.id, terminal1_id=a, terminal2_id=b,
            conductor_type=c.get("type", "multi"), num=c.get("num", ""), cable=c.get("cable", ""),
            attrs=copy.deepcopy(c.get("attrs") or {}),
            device1_id=mapping[c["a"][0]].id, device2_id=mapping[c["b"][0]].id,
        ))
    for k1, k2 in fragment.get("links") or []:
        if k1 in mapping and k2 in mapping:
            a, b = mapping[k1], mapping[k2]
            if b.id not in a.linked_device_uuids:
                a.linked_device_uuids.append(b.id)
            if a.id not in b.linked_device_uuids:
                b.linked_device_uuids.append(a.id)
    return {"created": created, "mapping": {k: v.id for k, v in mapping.items()}, "imported_types": imported}
