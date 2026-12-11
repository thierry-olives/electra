"""Embedded element collection (<project><collection>) -> element
definitions.

QET stores a copy of every symbol a project uses under <collection>, as
nested <category name="..."> nodes ending in <element name="x.elmt">
<definition ...>. An instance on a folio points at one with its type
URI, e.g. ``embed://import/10_electric/.../disjonct-m.elmt`` -- the
category names joined by "/" after ``embed://``.

The definition is where QET keeps what an instance does NOT repeat:

* ``link_type`` (ElementData::Type): simple, master, slave,
  next_report, previous_report, terminal, thumbnail -- what makes
  cross-references and folio reports work;
* ``<kindInformations>``: master type (coil/protection/commutator),
  slave state (NO/NC/SW) and type (simple/power/delayOn...), contact
  number, terminal kind (generic/fuse/sectional/diode/ground)...;
* terminal uuids -- QET >= 0.9 conductors reference ``terminal1="{uuid}"``;
* default ``<elementInformations>`` and the drawing (``<description>``).

Validated against the 24 example projects shipped with QElectroTech
(qelectrotech-source-mirror/examples): every instance terminal of every
element matches exactly one definition terminal by dock position.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# definition terminal orientation letter -> QET instance orientation int
ORIENTATION = {"n": 0, "e": 1, "s": 2, "w": 3}
# instance terminal ("dock" point) = definition terminal point + this
# offset: QET stores the point where the wire attaches, 4px inside the
# drawn terminal end. Confirmed on the whole upstream example corpus.
DOCK_OFFSET = {0: (0.0, 4.0), 1: (-4.0, 0.0), 2: (0.0, -4.0), 3: (4.0, 0.0)}

# Wires a terminal of a real (definition-backed) symbol accepts. QET
# itself sets no limit; Electra keeps a hard structural cap (domain model
# S2.2 "Terminal.max_connections") but at 2, not 1: a schematic node
# joining N terminals is drawn as a daisy chain (a-b, b-c), which needs
# two wires on the middle terminals -- the usual "repiquage" of two
# wires per screw terminal. Placeholder terminals (no definition) keep 1.
DEFINED_TERMINAL_CAPACITY = 2

# Distribution points (domain model S2.2: "max_connections > 1 for terminal
# blocks / busbars declared as distribution points"): a network supply, a
# distribution point or a busbar feeds several circuits from one terminal
# -- e.g. one L1-L2-L3-PE supply feeding four motor feeders on the same
# power folio. QET itself sets no limit; Electra keeps a (high) cap.
DISTRIBUTION_TERMINAL_CAPACITY = 32
_DISTRIBUTION_HINTS = ("110_network_supplies/", "barre", "barette", "barrette", "busbar", "distribution",
                       "repartiteur", "répartiteur")


def is_distribution_point(type_uri: str) -> bool:
    uri = (type_uri or "").lower()
    return any(h in uri for h in _DISTRIBUTION_HINTS)


def terminal_capacity(definition) -> int:
    """Wires one terminal of this real symbol may take."""
    if definition is not None and is_distribution_point(definition.type_uri):
        return DISTRIBUTION_TERMINAL_CAPACITY
    return DEFINED_TERMINAL_CAPACITY

LINK_TYPES = (
    "simple",
    "master",
    "slave",
    "next_report",
    "previous_report",
    "terminal",
    "thumbnail",
)


@dataclass
class DefinitionTerminal:
    uuid: Optional[str]
    name: str
    x: float  # dock point (instance coordinates)
    y: float
    orientation: int
    type: str = "Generic"


@dataclass
class ElementDefinition:
    type_uri: str
    link_type: str = "simple"
    names: dict = field(default_factory=dict)  # lang -> name
    kind_informations: dict = field(default_factory=dict)
    default_informations: dict = field(default_factory=dict)
    terminals: list = field(default_factory=list)  # list[DefinitionTerminal]
    width: float = 0.0
    height: float = 0.0
    hotspot_x: float = 0.0
    hotspot_y: float = 0.0
    xml: object = None  # the <definition> ET node (for rendering)

    def display_name(self, lang: str = "fr") -> str:
        for key in (lang, "en", "fr"):
            if self.names.get(key):
                return self.names[key]
        if self.names:
            return next(iter(self.names.values()))
        return self.type_uri.rsplit("/", 1)[-1]

    def to_dict(self) -> dict:
        return {
            "type_uri": self.type_uri,
            "name": self.display_name(),
            "names": self.names,
            "link_type": self.link_type,
            "kind_informations": self.kind_informations,
            "default_informations": self.default_informations,
            "terminal_count": len(self.terminals),
            "terminals": [
                {"uuid": t.uuid, "name": t.name, "x": t.x, "y": t.y, "orientation": t.orientation, "type": t.type}
                for t in self.terminals
            ],
            "width": self.width,
            "height": self.height,
        }


def _num(v, default=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def parse_definition(type_uri: str, definition) -> ElementDefinition:
    d = ElementDefinition(
        type_uri=type_uri,
        link_type=definition.get("link_type", "simple") or "simple",
        width=_num(definition.get("width")),
        height=_num(definition.get("height")),
        hotspot_x=_num(definition.get("hotspot_x")),
        hotspot_y=_num(definition.get("hotspot_y")),
        xml=definition,
    )
    names = definition.find("names")
    if names is not None:
        for n in names:
            if n.tag == "name" and n.get("lang"):
                d.names[n.get("lang")] = (n.text or "").strip()
    kinds = definition.find("kindInformations")
    if kinds is not None:
        for k in kinds:
            if k.get("name"):
                d.kind_informations[k.get("name")] = (k.text or "").strip()
    infos = definition.find("elementInformations")
    if infos is not None:
        for i in infos:
            if i.get("name"):
                d.default_informations[i.get("name")] = (i.text or "").strip()
    desc = definition.find("description")
    if desc is not None:
        for t in desc.iter("terminal"):
            o = ORIENTATION.get((t.get("orientation") or "n").lower()[:1], 0)
            dx, dy = DOCK_OFFSET[o]
            d.terminals.append(
                DefinitionTerminal(
                    uuid=t.get("uuid"),
                    name=t.get("name", ""),
                    x=_num(t.get("x")) + dx,
                    y=_num(t.get("y")) + dy,
                    orientation=o,
                    type=t.get("type", "Generic") or "Generic",
                )
            )
    return d


def parse_definitions(collection_xml) -> dict:
    out: dict = {}
    if collection_xml is None:
        return out

    def walk(node, path):
        for child in node:
            if child.tag == "category":
                walk(child, path + [child.get("name", "")])
            elif child.tag == "element":
                definition = child.find("definition")
                if definition is None:
                    continue
                uri = "embed://" + "/".join(path + [child.get("name", "")])
                # duplicated top-level <category name="import"> nodes occur in
                # real files; first definition wins, like QET's own lookup.
                out.setdefault(uri, parse_definition(uri, definition))

    walk(collection_xml, [])
    return out


def match_definition_terminal(definition: ElementDefinition, x: float, y: float, orientation: int):
    """The definition terminal whose dock point is (x, y) with the same
    orientation -- QET's own matching rule. None if nothing matches."""
    for t in definition.terminals:
        if abs(t.x - x) < 0.01 and abs(t.y - y) < 0.01 and t.orientation == orientation:
            return t
    return None


def used_type_uris(project) -> set:
    return {dev.qet_type for _, dev in project._all_devices()}


def remove_unused_definitions(project) -> list:
    """QET's "Nettoyer le projet": drop <element> definitions (and then
    empty categories) no folio uses. Returns the removed type URIs."""
    if project.collection_xml is None:
        return []
    used = used_type_uris(project)
    removed = []

    def walk(node, path):
        for child in list(node):
            if child.tag == "category":
                walk(child, path + [child.get("name", "")])
                if not any(c.tag in ("category", "element") for c in child):
                    node.remove(child)
            elif child.tag == "element":
                uri = "embed://" + "/".join(path + [child.get("name", "")])
                if uri not in used:
                    node.remove(child)
                    removed.append(uri)

    walk(project.collection_xml, [])
    project.invalidate_definitions()
    return removed
