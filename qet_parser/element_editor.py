"""Symbol (element) editor -- the project side of QElectroTech's element
editor.

A project embeds the definition of every symbol it uses (<collection>,
``embed://import/...``). This module lets a client read one definition as
editable parts, save it back (all the instances on every folio follow:
their terminals are re-synchronised by terminal uuid, like QET does when
you "update the element" from the collection), create a new symbol, copy
one ("save as"), and delete an unused one.

Parts are QET's own XML primitives, kept attribute for attribute so a
saved symbol is a normal .elmt definition QET opens:
``line rect ellipse circle arc polygon text dynamic_text input`` and
``terminal`` (x, y, orientation n/e/s/w, name, type). The definition's
width / height / hotspot are recomputed on save from the parts' extent,
on the 10-unit grid, as QET's editor does.
"""

from __future__ import annotations

import copy
import math
import re
import uuid as _uuid
import xml.etree.ElementTree as ET
from typing import Optional

from .model import Project, QetParseError

PART_TAGS = ("line", "rect", "ellipse", "circle", "arc", "polygon", "text", "dynamic_text", "input", "terminal")
LINK_TYPES = ("simple", "master", "slave", "terminal", "next_report", "previous_report", "thumbnail")
DEFAULT_STYLE = "line-style:normal;line-weight:normal;filling:none;color:black"
USER_CATEGORY = "user"


# ---------------------------------------------------------------- collection helpers

def _element_node(project: Project, uri: str):
    """(parent category node, <element> node) for an embed URI."""
    if project.collection_xml is None or not uri.startswith("embed://"):
        return None, None
    parts = uri[len("embed://"):].split("/")
    node = project.collection_xml
    for cat in parts[:-1]:
        node = next((c for c in node if c.tag == "category" and c.get("name") == cat), None)
        if node is None:
            return None, None
    el = next((c for c in node if c.tag == "element" and c.get("name") == parts[-1]), None)
    return node, el


def _category(project: Project, path: list):
    if project.collection_xml is None:
        project.collection_xml = ET.Element("collection")
        if "collection" not in project.top_level_order:
            project.top_level_order.append("collection")
    node = project.collection_xml
    for cat in path:
        nxt = next((c for c in node if c.tag == "category" and c.get("name") == cat), None)
        if nxt is None:
            nxt = ET.SubElement(node, "category", {"name": cat})
        node = nxt
    return node


def uses(project: Project, uri: str) -> list:
    return [d for _, d in project._all_devices() if d.qet_type == uri]


def _f(v, d=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return d


# ---------------------------------------------------------------- read

def list_symbols(project: Project) -> list:
    out = []
    for uri, d in sorted(project.definitions.items()):
        if d is None or d.xml is None:
            continue
        n = len(uses(project, uri))
        out.append({"uri": uri, "name": d.display_name(), "names": d.names, "link_type": d.link_type,
                    "terminals": len(d.terminals), "uses": n, "user": f"/{USER_CATEGORY}/" in uri})
    return out


def get_symbol(project: Project, uri: str) -> dict:
    d = project.definitions.get(uri)
    if d is None or d.xml is None:
        raise QetParseError(f"no embedded symbol: {uri}")
    x = d.xml
    parts = []
    desc = x.find("description")
    for p in (desc if desc is not None else []):
        if p.tag not in PART_TAGS:
            continue
        item = {"tag": p.tag, "attrs": dict(p.attrib)}
        if len(p):  # dynamic_text: <text>, <info_name>, <composite_text>...
            item["inner"] = "".join(ET.tostring(c, encoding="unicode") for c in p)
        parts.append(item)
    infos = x.find("informations")
    return {
        "uri": uri, "names": dict(d.names), "link_type": d.link_type,
        "kind_informations": dict(d.kind_informations), "default_informations": dict(d.default_informations),
        "informations": (infos.text or "") if infos is not None else "",
        "width": d.width, "height": d.height, "hotspot_x": d.hotspot_x, "hotspot_y": d.hotspot_y,
        "parts": parts, "uses": len(uses(project, uri)),
    }


# ---------------------------------------------------------------- geometry

def _part_points(tag, a, inner=""):
    if tag == "line":
        return [(_f(a.get("x1")), _f(a.get("y1"))), (_f(a.get("x2")), _f(a.get("y2")))]
    if tag in ("rect", "ellipse", "arc"):
        x, y, w, h = _f(a.get("x")), _f(a.get("y")), _f(a.get("width")), _f(a.get("height"))
        return [(x, y), (x + w, y + h)]
    if tag == "circle":
        x, y, d = _f(a.get("x")), _f(a.get("y")), _f(a.get("diameter"))
        return [(x, y), (x + d, y + d)]
    if tag == "polygon":
        pts, i = [], 1
        while a.get(f"x{i}") is not None:
            pts.append((_f(a.get(f"x{i}")), _f(a.get(f"y{i}"))))
            i += 1
        return pts
    if tag in ("text", "input"):
        size = _f(a.get("size"), 9) or 9
        m = re.match(r"[^,]*,(\d+(?:\.\d+)?)", a.get("font", ""))
        if m:
            size = float(m.group(1))
        x, y = _f(a.get("x")), _f(a.get("y"))
        w = len(a.get("text", "") or "x") * size * 0.6
        return [(x, y - size), (x + w, y)]
    if tag == "dynamic_text":
        x, y = _f(a.get("x")), _f(a.get("y"))
        return [(x, y), (x + 20, y + 12)]
    if tag == "terminal":
        return [(_f(a.get("x")), _f(a.get("y")))]
    return []


def extent(parts) -> tuple:
    pts = []
    for p in parts:
        pts += _part_points(p["tag"], p.get("attrs") or {}, p.get("inner", ""))
    if not pts:
        return -10.0, -10.0, 10.0, 10.0
    xs, ys = [x for x, _ in pts], [y for _, y in pts]
    x0 = math.floor((min(xs) - 1) / 10) * 10
    y0 = math.floor((min(ys) - 1) / 10) * 10
    x1 = math.ceil((max(xs) + 1) / 10) * 10
    y1 = math.ceil((max(ys) + 1) / 10) * 10
    return x0, y0, max(x1, x0 + 10), max(y1, y0 + 10)


# ---------------------------------------------------------------- write

def _validate(data: dict):
    if data.get("link_type", "simple") not in LINK_TYPES:
        raise QetParseError(f"link_type must be one of {LINK_TYPES}")
    parts = data.get("parts")
    if not isinstance(parts, list):
        raise QetParseError("parts must be a list")
    for i, p in enumerate(parts):
        if not isinstance(p, dict) or p.get("tag") not in PART_TAGS:
            raise QetParseError(f"part {i}: tag must be one of {PART_TAGS}")
        if not isinstance(p.get("attrs") or {}, dict):
            raise QetParseError(f"part {i}: attrs must be an object")
        if p["tag"] == "terminal" and (p.get("attrs") or {}).get("orientation", "n") not in ("n", "e", "s", "w"):
            raise QetParseError(f"part {i}: terminal orientation must be n, e, s or w")
    names = data.get("names") or {}
    if not any(str(v).strip() for v in names.values()):
        raise QetParseError("give the symbol a name (names: {lang: name})")


def build_definition(data: dict, old=None) -> ET.Element:
    _validate(data)
    parts = data["parts"]
    x0, y0, x1, y1 = extent(parts)
    defn = ET.Element("definition", {
        "version": (old.get("version") if old is not None else None) or "0.100.0", "type": "element",
        "link_type": data.get("link_type", "simple"),
        "width": f"{x1 - x0:g}", "height": f"{y1 - y0:g}", "hotspot_x": f"{-x0:g}", "hotspot_y": f"{-y0:g}",
    })
    old_uuid = old.find("uuid") if old is not None else None
    ET.SubElement(defn, "uuid", {"uuid": old_uuid.get("uuid") if old_uuid is not None else "{" + str(_uuid.uuid4()) + "}"})
    names = ET.SubElement(defn, "names")
    for lang, name in sorted((data.get("names") or {}).items()):
        if str(name).strip():
            ET.SubElement(names, "name", {"lang": lang}).text = str(name).strip()
    kinds = data.get("kind_informations") or {}
    if kinds:
        k = ET.SubElement(defn, "kindInformations")
        for name, value in kinds.items():
            ET.SubElement(k, "kindInformation", {"name": name}).text = str(value)
    dinfo = data.get("default_informations") or {}
    if dinfo:
        e = ET.SubElement(defn, "elementInformations")
        for name, value in dinfo.items():
            ET.SubElement(e, "elementInformation", {"name": name, "show": "1"}).text = str(value)
    ET.SubElement(defn, "informations").text = data.get("informations") or "edited with EtapX Schematic"
    desc = ET.SubElement(defn, "description")
    for p in parts:
        attrs = {k: str(v) for k, v in (p.get("attrs") or {}).items()}
        if p["tag"] == "terminal":
            attrs.setdefault("uuid", "{" + str(_uuid.uuid4()) + "}")
            attrs.setdefault("type", "Generic")
            attrs.setdefault("name", "")
        elif p["tag"] in ("line", "rect", "ellipse", "circle", "arc", "polygon"):
            attrs.setdefault("style", DEFAULT_STYLE)
            attrs.setdefault("antialias", "false")
        node = ET.SubElement(desc, p["tag"], attrs)
        if p.get("inner"):
            for child in ET.fromstring(f"<x>{p['inner']}</x>"):
                node.append(child)
        elif p["tag"] == "dynamic_text":
            ET.SubElement(node, "text").text = ""
            ET.SubElement(node, "info_name").text = "label"
    return defn


def _sync_instances(project: Project, uri: str, drop_connections: bool) -> dict:
    """Instances follow the new definition: terminals matched by uuid keep
    their id (and their wires); new ones are added; removed ones go (their
    wires too when drop_connections, else the save is refused)."""
    from .collection import terminal_capacity
    from .elements import _drop_stale_paths
    from .model import Terminal

    d = project.definitions.get(uri)
    report = {"devices": 0, "terminals_added": 0, "terminals_removed": 0, "wires_removed": 0}
    for diagram, dev in [(dg, x) for dg, x in project._all_devices() if x.qet_type == uri]:
        by_uuid = {t.uuid: t for t in dev.terminals if t.uuid}
        # terminals without uuid (old definitions): matched by rank with the
        # definition terminals no uuid claimed
        loose = [t for t in dev.terminals if not t.uuid or t.uuid not in {dt.uuid for dt in d.terminals}]
        for dt in d.terminals:
            if dt.uuid not in by_uuid and loose and not loose[0].uuid:
                by_uuid[dt.uuid] = loose.pop(0)
        keep, matched = [], {id(t) for t in by_uuid.values()}
        gone = [t for t in dev.terminals if id(t) not in matched or
                not any(by_uuid.get(dt.uuid) is t for dt in d.terminals)]
        wired = [c for c in diagram.conductors if any(t.id in (c.terminal1_id, c.terminal2_id) for t in gone)]
        if wired and not drop_connections:
            raise QetParseError(
                f"STRUCTURAL_CONFLICT: {dev.reference or dev.id} has wires on terminals this version removes "
                f"({len(wired)} wire(s)); pass drop_connections=true to remove them")
        if wired:
            diagram.conductors = [c for c in diagram.conductors if c not in wired]
            report["wires_removed"] += len(wired)
        new_defs = [dt for dt in d.terminals if dt.uuid not in by_uuid]
        new_ids = iter(project._next_local_terminal_id_block(len(new_defs))) if new_defs else iter(())
        for dt in d.terminals:
            t = by_uuid.get(dt.uuid)
            if t is None:
                t = Terminal(id=next(new_ids), device_id=dev.id, x=dt.x, y=dt.y, orientation=dt.orientation,
                             uuid=dt.uuid, kind=dt.type, name=dt.name or "_",
                             max_connections=terminal_capacity(d))
                report["terminals_added"] += 1
            else:
                t.x, t.y, t.orientation, t.kind, t.uuid = dt.x, dt.y, dt.orientation, dt.type, dt.uuid
                t.name = dt.name or t.name
            keep.append(t)
        report["terminals_removed"] += len(gone)
        dev.terminals = keep
        dev.link_type = d.link_type
        dev.kind_informations = dict(d.kind_informations)
        _drop_stale_paths(project, dev)
        report["devices"] += 1
    return report


def data_from_catalog(entry: dict) -> dict:
    """Editable symbol data (the shape save_symbol takes) from an entry of
    the web symbol catalog (static/symbols_catalog.json: names, kind,
    terminals {x, y, orientation}, compact primitives). The catalog keeps
    the drawing and the terminals of the QET element, not its link type:
    it is rebuilt from the kind informations (state -> slave contact;
    coil / protection / commutator -> master), as QET's kinds imply."""
    parts = []
    for p in entry.get("primitives") or []:
        t = p.get("t")
        if t == "line":
            parts.append({"tag": "line", "attrs": {k: p[k] for k in ("x1", "y1", "x2", "y2")}})
        elif t in ("rect", "ellipse"):
            parts.append({"tag": t, "attrs": {"x": p["x"], "y": p["y"], "width": p["w"], "height": p["h"]}})
        elif t == "arc":
            parts.append({"tag": "arc", "attrs": {"x": p["x"], "y": p["y"], "width": p["w"], "height": p["h"],
                                                  "start": p.get("start", 0), "angle": p.get("angle", 0)}})
        elif t == "polygon":
            a = {}
            for i, (x, y) in enumerate(p.get("pts") or [], 1):
                a[f"x{i}"], a[f"y{i}"] = x, y
            if not p.get("closed", True):
                a["closed"] = "false"
            parts.append({"tag": "polygon", "attrs": a})
        elif t == "text" and p.get("text"):
            parts.append({"tag": "text", "attrs": {"x": p["x"], "y": p["y"], "text": p["text"],
                                                   "size": p.get("size", 9), "rotation": p.get("rotation", 0)}})
    for i, term in enumerate(entry.get("terminals") or []):
        parts.append({"tag": "terminal", "attrs": {"x": term["x"], "y": term["y"],
                                                   "orientation": term.get("orientation", "n"), "name": ""}})
    kind = dict(entry.get("kind") or {})
    if kind.get("state"):
        link = "slave"
    elif kind.get("type") in ("coil", "protection", "commutator"):
        link = "master"
    else:
        link = "simple"
    names = dict(entry.get("names") or {})
    if not names:
        names = {"fr": entry.get("name_fr") or entry.get("id", "symbole"), "en": entry.get("name_en") or ""}
    return {"names": names, "link_type": link, "kind_informations": kind, "parts": parts,
            "informations": "Symbol rebuilt from the EtapX Schematic catalog"}


def embed_from_catalog(project: Project, uri: str, entry: dict) -> dict:
    """Embed the definition of a symbol placed from the web catalog (its
    elements have no definition in the project yet, only placeholder
    terminals), then let its instances follow: their terminals take the
    real positions, by rank. Nothing happens when the project already
    embeds the symbol."""
    from .native import embed_definition

    if uri in project.definitions:
        return {"embedded": False, "uri": uri, "instances": None}
    if not uri.startswith("embed://import/"):
        raise QetParseError(f"not a catalog symbol URI: {uri}")
    defn = build_definition(data_from_catalog(entry))
    got = embed_definition(project, uri[len("embed://import/"):], ET.tostring(defn, encoding="unicode"))
    project.invalidate_definitions()
    report = _sync_instances(project, got, drop_connections=False)
    return {"embedded": True, "uri": got, "instances": report}


def save_symbol(project: Project, uri: str, data: dict, drop_connections: bool = False) -> dict:
    """Replace an embedded symbol's definition; every instance follows."""
    parent, el = _element_node(project, uri)
    if el is None:
        raise QetParseError(f"no embedded symbol: {uri}")
    old = el.find("definition")
    before = get_symbol(project, uri)
    new = build_definition(data, old)
    snapshot = copy.deepcopy(el)
    if old is not None:
        el.remove(old)
    el.append(new)
    project.invalidate_definitions()
    try:
        report = _sync_instances(project, uri, drop_connections)
    except QetParseError:
        parent.remove(el)
        parent.append(snapshot)
        project.invalidate_definitions()
        raise
    return {"before": before, "after": get_symbol(project, uri), "instances": report}


def _slug(name: str) -> str:
    import unicodedata

    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "_", plain.lower()).strip("_") or "symbole"
    return s[:40]


def create_symbol(project: Project, name: str, data: Optional[dict] = None, copy_of: Optional[str] = None) -> str:
    """A new embedded symbol under import/user/; from `data`, a copy of
    `copy_of` ("save as"), or a starter (a box with two terminals)."""
    if not name or not str(name).strip():
        raise QetParseError("give the new symbol a name")
    if copy_of:
        src = get_symbol(project, copy_of)
        data = {**src, **(data or {})}
        data["parts"] = [{**p, "attrs": {k: v for k, v in p["attrs"].items() if k != "uuid"}} if p["tag"] == "terminal"
                         else p for p in data["parts"]]
    if not data or not data.get("parts"):
        data = {**(data or {}), "link_type": (data or {}).get("link_type", "simple"), "parts": [
            {"tag": "rect", "attrs": {"x": "-10", "y": "-20", "width": "20", "height": "40", "style": DEFAULT_STYLE}},
            {"tag": "dynamic_text", "attrs": {"x": "12", "y": "-22", "text_from": "ElementInfo", "Halignment": "AlignLeft",
                                              "Valignment": "AlignTop", "frame": "false", "rotation": "0",
                                              "keep_visual_rotation": "true", "text_width": "-1",
                                              "font": "Sans Serif,9,-1,5,0,0,0,0,0,0,normal",
                                              "uuid": "{" + str(_uuid.uuid4()) + "}"},
             "inner": "<text></text><info_name>label</info_name>"},
            {"tag": "terminal", "attrs": {"x": "0", "y": "-20", "orientation": "n", "name": "1"}},
            {"tag": "terminal", "attrs": {"x": "0", "y": "20", "orientation": "s", "name": "2"}},
        ]}
    data["names"] = {**(data.get("names") or {}), "fr": str(name).strip()}
    data["names"].setdefault("en", str(name).strip())
    cat = _category(project, ["import", USER_CATEGORY])
    base = _slug(name)
    fname, n = f"{base}.elmt", 1
    while any(c.tag == "element" and c.get("name") == fname for c in cat):
        n += 1
        fname = f"{base}_{n}.elmt"
    el = ET.SubElement(cat, "element", {"name": fname})
    el.append(build_definition(data))
    project.invalidate_definitions()
    return f"embed://import/{USER_CATEGORY}/{fname}"


def delete_symbol(project: Project, uri: str) -> dict:
    used = uses(project, uri)
    if used:
        refs = ", ".join(sorted({d.reference or "?" for d in used}))
        raise QetParseError(f"STRUCTURAL_CONFLICT: the symbol is used by {len(used)} element(s) ({refs}); "
                            "delete or change them first")
    parent, el = _element_node(project, uri)
    if el is None:
        raise QetParseError(f"no embedded symbol: {uri}")
    before = get_symbol(project, uri)
    parent.remove(el)
    project.invalidate_definitions()
    return before


def change_device_symbol(project: Project, device_id: str, uri: str) -> dict:
    """Give one element another symbol (terminals rebuilt; its wires stay on
    terminals of the same index when the new symbol has them)."""
    from .collection import terminal_capacity
    from .elements import _drop_stale_paths
    from .model import Terminal

    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    d = project.definitions.get(uri)
    if d is None:
        raise QetParseError(f"no embedded symbol: {uri}")
    diagram = project._diagram_of(dev.diagram_id)
    before = {"qet_type": dev.qet_type, "terminals": len(dev.terminals)}
    old = list(dev.terminals)
    if len(d.terminals) < len(old):
        lost = {t.id for t in old[len(d.terminals):]}
        if any(c.terminal1_id in lost or c.terminal2_id in lost for c in diagram.conductors):
            raise QetParseError("STRUCTURAL_CONFLICT: the new symbol has fewer terminals and the extra ones are wired")
    extra = iter(project._next_local_terminal_id_block(max(0, len(d.terminals) - len(old))))
    dev.terminals = []
    for i, dt in enumerate(d.terminals):
        tid = old[i].id if i < len(old) else next(extra)
        dev.terminals.append(Terminal(id=tid, device_id=dev.id, x=dt.x, y=dt.y, orientation=dt.orientation,
                                      uuid=dt.uuid, kind=dt.type, name=dt.name or "_",
                                      max_connections=terminal_capacity(d)))
    dev.qet_type = uri
    dev.link_type = d.link_type
    dev.kind_informations = dict(d.kind_informations)
    _drop_stale_paths(project, dev)
    return before
