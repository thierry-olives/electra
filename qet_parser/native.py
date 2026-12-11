"""Native (from-scratch) projects and symbol embedding.

Until Agent 6 every Electra project came from a ``.qet`` import. The AI
assistant must also *create* projects, so this module builds the
smallest project QElectroTech itself would write on "Nouveau projet":
``<properties>``, ``<newdiagrams>`` (border, title block defaults,
conductor defaults, report / xref formats) and an empty embedded
``<collection>``. The result exports to a ``.qet`` file QET opens, and
parses back through the normal parser (tested).

``embed_definition()`` copies one real ``.elmt`` definition into the
project's embedded collection, under ``import/<category path>``, which
is exactly what QET does when a symbol is dropped on a folio. After
that, ``create_device(qet_type="embed://import/...")`` gets the
symbol's real terminals (dock points, uuids), link type and kind
informations.
"""

from __future__ import annotations

import datetime
import xml.etree.ElementTree as ET
from typing import Optional

from .model import Project, QetParseError

QET_VERSION = "0.100.0"

DEFAULT_XREF = {
    "type": "coil", "displayhas": "contacts", "snapto": "bottom", "showpowerctc": "true",
    "master_label": "%f-%l%c", "slave_label": "(%f-%l%c)", "offset": "0",
    "xrefpos": "AlignBaseline", "powerprefix": "", "delayprefix": "", "switchprefix": "",
}


def new_project(
    title: str,
    author: str = "",
    properties: Optional[dict] = None,
    border: Optional[dict] = None,
    indexrev: str = "A",
) -> Project:
    """An empty, QET-valid project (no folio yet: add them with
    folio.create_diagram, which reads the <newdiagrams> defaults here)."""
    if not isinstance(title, str) or not title.strip():
        raise QetParseError("invalid project title: must be a non-empty string")
    project = Project(title=title.strip(), version=QET_VERSION)

    props = ET.Element("properties")
    for name, value in (properties or {}).items():
        p = ET.SubElement(props, "property", {"show": "1", "name": str(name)})
        p.text = str(value)
    saved = ET.SubElement(props, "property", {"show": "1", "name": "savedfilename"})
    saved.text = project.title
    project.properties_xml = props

    b = {"rows": "8", "cols": "17", "rowsize": "80", "colsize": "60", "displaycols": "true", "displayrows": "true"}
    b.update({k: str(v) for k, v in (border or {}).items()})
    nd = ET.Element("newdiagrams")
    ET.SubElement(nd, "border", b)
    ET.SubElement(nd, "inset", {
        "title": "", "author": author, "date": datetime.date.today().strftime("%Y%m%d"), "folio": "%id", "plant": "", "locmach": "",
        "indexrev": indexrev, "version": "", "filename": "", "auto_page_num": "",
    })
    ET.SubElement(nd, "conductors", {
        "type": "multi", "num": "", "formula": "", "function": "", "tension_protocol": "",
        "conductor_color": "", "conductor_section": "",
    })
    ET.SubElement(nd, "report", {"label": "%f-%l%c"})
    xrefs = ET.SubElement(nd, "xrefs")
    for t in ("coil", "protection", "commutator"):
        ET.SubElement(xrefs, "xref", {**DEFAULT_XREF, "type": t})
    project.newdiagrams_xml = nd

    coll = ET.Element("collection")
    ET.SubElement(coll, "category", {"name": "import"})
    project.collection_xml = coll
    project.top_level_order = ["properties", "newdiagrams", "diagrams", "collection"]
    project.invalidate_definitions()
    return project


def embed_definition(project: Project, library_path: str, definition_xml: str) -> str:
    """Embed a real .elmt definition under ``import/<library_path>``.

    ``library_path`` is the path inside the QElectroTech element
    library, e.g. ``10_electric/10_allpole/.../bobine3.elmt``.
    Idempotent: an already embedded definition is left untouched.
    Returns the type URI to pass to create_device."""
    parts = [p for p in library_path.replace("\\", "/").split("/") if p]
    if not parts or not parts[-1].endswith(".elmt") or any(p in (".", "..") for p in parts):
        raise QetParseError(f"invalid library path: {library_path}")
    uri = "embed://import/" + "/".join(parts)
    if uri in project.definitions:
        return uri
    try:
        definition = ET.fromstring(definition_xml)
    except ET.ParseError as exc:
        raise QetParseError(f"invalid element definition {library_path}: {exc}") from exc
    if definition.tag != "definition":
        raise QetParseError(f"invalid element definition {library_path}: root is <{definition.tag}>")

    if project.collection_xml is None:
        project.collection_xml = ET.Element("collection")
        if "collection" not in project.top_level_order and project.top_level_order:
            project.top_level_order.append("collection")
    node = _child_category(project.collection_xml, "import")
    for cat in parts[:-1]:
        node = _child_category(node, cat)
    element = ET.SubElement(node, "element", {"name": parts[-1]})
    element.append(definition)
    project.invalidate_definitions()
    return uri


def _child_category(parent, name: str):
    for child in parent:
        if child.tag == "category" and child.get("name") == name:
            return child
    return ET.SubElement(parent, "category", {"name": name})
