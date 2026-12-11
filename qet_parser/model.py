"""Qt-independent electrical domain model for Electra.

Implements the entities from the project's target domain model
(Project / Diagram / Device / Terminal / Connection / Conductor /
Reference) as plain dataclasses, plus the read/mutate primitives named
in the project instructions' tool list: find_device, find_terminal,
find_connections, create_device, connect, rename_reference, get_bom
-- plus find_unconnected_terminals, which the roadmap's DRC-adjacent
demo ("Trouve toutes les bornes non raccordees") needs.

Design note -- what is simplified here vs. the fuller Agent 2 model
(claude/electrical-domain-model.md in the Electra project):

* Connection and Conductor are merged into one `Conductor` dataclass.
  In every real .qet file inspected, a <conductor> element IS the
  logical link between exactly two terminals AND the drawn wire in one
  step; splitting them only pays off once multiple logical nets need to
  share one physical multi-core cable, which is a P1 roadmap item, not
  MVP. `net_id` is kept on the dataclass so that later work can group
  conductors without a schema change.
* Representation is not a separate entity. A QET <element> is placed on
  exactly one diagram with one position; Device carries `diagram_id`,
  `x`, `y`, `z`, `orientation` directly. Multi-sheet placement of one
  logical device (Agent 2 section 2.2) would need a real Representation
  split -- QET itself models "a contactor's poles vs. its aux contacts"
  as *separate* <element> instances linked via <links_uuids>, which is
  why Device.linked_device_uuids exists (see xml_schema.py).
* Reference is not a separate historized entity yet -- it is a computed
  property (`Device.reference`) read from
  elementInformations["label"], with rename_reference() writing back to
  that same key and returning the previous value as "history" for the
  caller to keep. Promoting this to a first-class historized entity is
  straightforward once the Backend Agent owns real persistence and
  revisions (see the Command/Revision model in Agent 2's document).
* Part/Document/Function-Location are out of scope for this parser --
  QET's format has no first-class equivalent (the reverse-engineering
  report confirms "Reference"/"Function/Location" are just well-known
  informations keys). select_component() and the catalog live with a
  later agent.

Every mutating method on `Project` is the *only* way to change the
model -- this is what lets an eventual AI/agent layer call these
methods instead of ever touching XML or scene objects directly, per the
project's core principle.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, replace
from typing import Optional


class QetParseError(Exception):
    """Raised for malformed / unrecognized .qet XML, instead of letting a
    bare ElementTree.ParseError or KeyError escape."""


# --------------------------------------------------------------------------
# Entities
# --------------------------------------------------------------------------


@dataclass
class Terminal:
    id: str  # document-local numeric id as a string, e.g. "308" -- NOT a
    # stable cross-file identity (see module docstring / xml_schema.py).
    device_id: str  # Device.id (a real uuid) this terminal belongs to
    x: float = 0.0
    y: float = 0.0
    orientation: int = 0
    name: str = "_"
    number: str = "_"
    name_hidden: bool = False
    max_connections: int = 1
    extra: dict = field(default_factory=dict)  # unmodeled passthrough attrs
    # Resolved from the element *definition* (embedded collection) at
    # parse time by matching dock positions, exactly as QET's own
    # Terminal::fromXml does. QET >= 0.9 conductors reference terminals
    # by this uuid (element1/terminal1="{uuid}") instead of the local id.
    # Never emitted on the instance <terminal> (QET doesn't store it there).
    uuid: Optional[str] = None
    kind: str = "Generic"  # definition terminal type: Generic|Inner|Outer|...


@dataclass
class Device:
    id: str  # uuid (matches the QET <element uuid="...">, or a fresh
    # uuid4 for devices created natively, never QET-imported)
    diagram_id: str
    qet_type: str  # raw "type" URI, e.g. "embed://import/elements/.../Voyant Vert.elmt"
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    orientation: int = 0
    prefix: str = ""
    freeze_label: bool = False
    informations: dict = field(default_factory=dict)  # elementInformations, incl. "label"
    linked_device_uuids: list = field(default_factory=list)
    terminals: list = field(default_factory=list)  # list[Terminal]
    part_id: Optional[str] = None
    status: str = "draft"
    electrical_properties: dict = field(default_factory=dict)
    extra_attrs: dict = field(default_factory=dict)  # unmodeled <element> attributes, passthrough
    passthrough_children: list = field(default_factory=list)  # opaque ET.Element list
    # From the element definition (collection) -- QET's ElementData::Type:
    # simple | master | slave | next_report | previous_report | terminal |
    # thumbnail. Derived, never exported (the definition stays authoritative).
    link_type: str = "simple"
    kind_informations: dict = field(default_factory=dict)
    # elementInformation "show" flag per key, as read from the file
    # (written back verbatim; keys absent here are written show="1")
    informations_show: dict = field(default_factory=dict)
    # the file had an <elementInformations> node even if it was empty
    has_informations_node: bool = False

    @property
    def reference(self) -> str:
        """The device's current designation (Electra's Reference,
        free_text scheme), read from elementInformations["label"]."""
        return self.informations.get("label", "")

    @property
    def type_guess(self) -> str:
        """Best-effort simplified category derived from the raw QET type
        URI, purely a convenience for filters/BOM grouping -- never
        load-bearing (the QET type URI stays authoritative)."""
        path = self.qet_type.rsplit("/", 1)[-1].lower()
        for needle, guess in (
            ("contact", "contactor"),
            ("disjoncteur", "breaker"),
            ("breaker", "breaker"),
            ("relais", "relay"),
            ("relay", "relay"),
            ("moteur", "motor"),
            ("motor", "motor"),
            ("bouton", "push_button"),
            ("voyant", "indicator_light"),
            ("bornier", "terminal_block"),
        ):
            if needle in path:
                return guess
        return "generic"


@dataclass
class Conductor:
    """Merged Connection+Conductor -- see module docstring."""

    id: str
    diagram_id: str
    terminal1_id: str  # document-local terminal id (raw)
    terminal2_id: str
    conductor_type: str = "multi"
    num: str = ""
    cable: str = ""
    net_id: Optional[str] = None
    # True for an endpoint the source file wrote in QET >= 0.9 uuid form
    # (element1="{elmt uuid}" terminal1="{terminal uuid}"); the exporter
    # writes it back the same way.
    uuid_endpoints: tuple = (False, False)
    attrs: dict = field(default_factory=dict)  # every other real attribute, passthrough
    passthrough_children: list = field(default_factory=list)  # <segment>, <sequentialNumbers>, ...

    # resolved at parse/build time by Project, for the query API:
    device1_id: Optional[str] = None
    device2_id: Optional[str] = None


@dataclass
class Diagram:
    id: str
    title: str = ""
    order: Optional[str] = None
    attrs: dict = field(default_factory=dict)  # every other real attribute, passthrough
    passthrough_children: list = field(default_factory=list)  # <defaultconductor>, <images>
    devices: list = field(default_factory=list)  # list[Device]
    conductors: list = field(default_factory=list)  # list[Conductor]


@dataclass
class Project:
    title: str = ""
    version: str = "0.80"
    # every other <project> attribute (uuid, ...), passthrough
    attrs: dict = field(default_factory=dict)
    diagrams: list = field(default_factory=list)  # list[Diagram]
    # opaque, round-tripped verbatim (see xml_schema.py):
    properties_xml: Optional[object] = None
    newdiagrams_xml: Optional[object] = None
    collection_xml: Optional[object] = None
    # Top-level children other than the three above and <diagram>
    # (<titleblocktemplates>, <usage>, <terminal_strips>, future tags):
    # kept verbatim, and `top_level_order` remembers where every child
    # sat so export reproduces the original layout. Earlier versions of
    # this parser silently DROPPED these (caught on the upstream example
    # corpus: industrial.qet's embedded title block templates).
    extra_top_level: list = field(default_factory=list)
    top_level_order: list = field(default_factory=list)
    _definitions_cache: Optional[dict] = field(default=None, repr=False, compare=False)

    # ---- element definitions (embedded collection) ------------------------

    @property
    def definitions(self) -> dict:
        """type URI -> collection.ElementDefinition, parsed lazily from
        collection_xml. Call invalidate_definitions() after changing it."""
        if self._definitions_cache is None:
            from .collection import parse_definitions

            self._definitions_cache = parse_definitions(self.collection_xml)
        return self._definitions_cache

    def invalidate_definitions(self) -> None:
        self._definitions_cache = None

    def definition_of(self, device: "Device"):
        return self.definitions.get(device.qet_type)

    # ---- internal helpers -------------------------------------------------

    def _all_devices(self):
        for d in self.diagrams:
            for dev in d.devices:
                yield d, dev

    def _all_conductors(self):
        for d in self.diagrams:
            for c in d.conductors:
                yield d, c

    def _find_device_by_id(self, device_id: str) -> Optional[Device]:
        for _, dev in self._all_devices():
            if dev.id == device_id:
                return dev
        return None

    def _diagram_of(self, diagram_id: str) -> Diagram:
        for d in self.diagrams:
            if d.id == diagram_id:
                return d
        raise QetParseError(f"no such diagram: {diagram_id}")

    def _next_local_terminal_id_block(self, count: int) -> list:
        """`count` fresh document-local terminal ids, unique across the
        whole project (see model.py docstring on Terminal.id). Returns
        them as a block computed up front, rather than one at a time,
        so that assigning several ids to a device under construction
        (not yet attached to any Diagram) can't collide with itself."""
        used = {
            int(t.id)
            for _, dev in self._all_devices()
            for t in dev.terminals
            if t.id.lstrip("-").isdigit()
        }
        start = (max(used) + 1) if used else 0
        return [str(start + i) for i in range(count)]

    # ---- query API (project instructions' tool list) -----------------------

    def get_project(self) -> dict:
        n_devices = sum(1 for _ in self._all_devices())
        n_conductors = sum(1 for _ in self._all_conductors())
        n_terminals = sum(len(dev.terminals) for _, dev in self._all_devices())
        return {
            "title": self.title,
            "version": self.version,
            "diagram_count": len(self.diagrams),
            "device_count": n_devices,
            "conductor_count": n_conductors,
            "terminal_count": n_terminals,
            "diagrams": [
                {"id": d.id, "title": d.title, "order": d.order,
                 "kind": __import__("qet_parser.distribution", fromlist=["x"]).folio_kind(d)} for d in self.diagrams
            ],
        }

    def find_device(
        self,
        type: Optional[str] = None,
        reference_pattern: Optional[str] = None,
        diagram_id: Optional[str] = None,
        text: Optional[str] = None,
    ) -> list:
        out = []
        for d, dev in self._all_devices():
            if diagram_id is not None and d.id != diagram_id:
                continue
            if type is not None and dev.type_guess != type:
                continue
            if reference_pattern is not None and reference_pattern not in dev.reference:
                continue
            if text is not None:
                haystack = " ".join([dev.reference, dev.qet_type, *dev.informations.values()])
                if text.lower() not in haystack.lower():
                    continue
            out.append(dev)
        return out

    def find_terminal(
        self,
        device_id: Optional[str] = None,
        unconnected_only: bool = False,
    ) -> list:
        connected_keys = self._connected_local_terminal_keys()
        out = []
        for d, dev in self._all_devices():
            if device_id is not None and dev.id != device_id:
                continue
            for t in dev.terminals:
                if unconnected_only and (d.id, t.id) in connected_keys:
                    continue
                out.append(t)
        return out

    def _connected_local_terminal_keys(self) -> set:
        """(diagram_id, local_terminal_id) pairs that have a Conductor.

        Terminal.id is only unique WITHIN one diagram/folio -- confirmed
        against real QElectroTech files, where the same small integer id
        (0, 1, 2, ...) is reused across every diagram. Matching on the
        bare id alone (without the diagram) silently conflates unrelated
        terminals from different folios and was caught by exactly that:
        running find_unconnected_terminals() against a real multi-folio
        file (tests/fixtures/real_grafcet.qet) returned zero results
        where a diagram-scoped, ElementTree-independent count showed
        several. See test_real_corpus.py."""
        keys = set()
        for d, c in self._all_conductors():
            keys.add((d.id, c.terminal1_id))
            keys.add((d.id, c.terminal2_id))
        return keys

    def find_unconnected_terminals(self) -> list:
        """The roadmap demo: "Trouve toutes les bornes non raccordees"."""
        return self.find_terminal(unconnected_only=True)

    def find_connections(
        self,
        device_id: Optional[str] = None,
        terminal: Optional[Terminal] = None,
    ) -> list:
        """`device_id` is a real uuid and safe to match globally.
        `terminal`, if given, must be the actual Terminal object (as
        returned by find_terminal/create_device) rather than a bare id
        string: Terminal.id is only unique within its own diagram (see
        _connected_local_terminal_keys), so matching a bare id across
        the whole project can match an unrelated terminal in another
        folio that happens to reuse the same small integer id."""
        term_diagram_id = None
        if terminal is not None:
            owner = self._find_device_by_id(terminal.device_id)
            term_diagram_id = owner.diagram_id if owner is not None else None

        out = []
        for d, c in self._all_conductors():
            if device_id is not None and device_id not in (c.device1_id, c.device2_id):
                continue
            if terminal is not None:
                if d.id != term_diagram_id:
                    continue
                if terminal.id not in (c.terminal1_id, c.terminal2_id):
                    continue
            out.append(c)
        return out

    def get_bom(self, group_by: str = "type_guess") -> list:
        """Bill of materials: (group key, count, [device ids]).
        group_by is "type_guess" (default) or "qet_type"."""
        from .infos import NON_BOM_LINK_TYPES, is_true

        groups: dict = {}
        for _, dev in self._all_devices():
            # folio reports, slave contacts and thumbnails are not parts
            # (same rule as tables.bill_of_materials)
            if dev.link_type in NON_BOM_LINK_TYPES or is_true(dev.informations.get("exclude_from_bom")):
                continue
            key = dev.type_guess if group_by == "type_guess" else dev.qet_type
            groups.setdefault(key, []).append(dev.id)
        return [
            {"group": key, "quantity": len(ids), "device_ids": ids}
            for key, ids in sorted(groups.items())
        ]

    # ---- mutation API (the ONLY way this model may change) -----------------

    def create_device(
        self,
        diagram_id: str,
        qet_type: str,
        x: float = 0.0,
        y: float = 0.0,
        z: float = 0.0,
        orientation: int = 0,
        n_terminals: Optional[int] = None,
        label: Optional[str] = None,
        parent_device_id: Optional[str] = None,
        informations: Optional[dict] = None,
    ) -> Device:
        """If `qet_type` names a definition in the embedded collection
        (see list_element_types), the device gets that definition's real
        terminals (dock position, orientation, uuid), link_type, kind
        informations and default element informations -- the same thing
        QET does when a symbol is dropped on a folio. Otherwise it gets
        `n_terminals` (default 2) placeholder terminals."""
        diagram = self._diagram_of(diagram_id)
        dev_id = str(uuid.uuid4())
        from .collection import terminal_capacity

        definition = self.definitions.get(qet_type)
        infos = {}
        if definition is not None:
            infos.update({k: v for k, v in definition.default_informations.items() if v})
        infos.update(informations or {})
        if label:
            infos["label"] = label
        dev = Device(
            id=dev_id,
            diagram_id=diagram_id,
            qet_type=qet_type,
            x=x,
            y=y,
            z=z,
            orientation=orientation,
            informations=infos,
        )
        if definition is not None and n_terminals is None:
            dev.link_type = definition.link_type
            dev.kind_informations = dict(definition.kind_informations)
            ids = self._next_local_terminal_id_block(len(definition.terminals))
            for t_id, dt in zip(ids, definition.terminals):
                dev.terminals.append(
                    Terminal(id=t_id, device_id=dev_id, x=dt.x, y=dt.y, orientation=dt.orientation,
                             uuid=dt.uuid, kind=dt.type, name=dt.name or "_",
                             max_connections=terminal_capacity(definition))
                )
        else:
            if definition is not None:
                dev.link_type = definition.link_type
                dev.kind_informations = dict(definition.kind_informations)
            for t_id in self._next_local_terminal_id_block(2 if n_terminals is None else n_terminals):
                dev.terminals.append(Terminal(id=t_id, device_id=dev_id))
        if parent_device_id is not None:
            parent = self._find_device_by_id(parent_device_id)
            if parent is None:
                raise QetParseError(f"no such device: {parent_device_id}")
            dev.linked_device_uuids.append(parent_device_id)
            parent.linked_device_uuids.append(dev_id)
        diagram.devices.append(dev)
        return dev

    def connect(self, terminal_a: Terminal, terminal_b: Terminal) -> Conductor:
        """Create a Conductor linking two Terminal objects (as returned by
        find_terminal/create_device). Both terminals must already be at
        or under `max_connections`, and belong to devices in the same
        diagram (QET conductors do not cross folios)."""
        if terminal_a.id == terminal_b.id and terminal_a.device_id == terminal_b.device_id:
            raise QetParseError("cannot connect a terminal to itself")

        dev_a = self._find_device_by_id(terminal_a.device_id)
        dev_b = self._find_device_by_id(terminal_b.device_id)
        if dev_a is None or dev_b is None:
            raise QetParseError("terminal belongs to an unknown device")
        if dev_a.diagram_id != dev_b.diagram_id:
            raise QetParseError(
                "STRUCTURAL_CONFLICT: cannot connect terminals across two different diagrams"
            )

        diagram = self._diagram_of(dev_a.diagram_id)
        for t in (terminal_a, terminal_b):
            # scoped to this diagram: Terminal.id is only unique within
            # its own folio (see _connected_local_terminal_keys)
            occupied = sum(
                1
                for c in diagram.conductors
                if t.id in (c.terminal1_id, c.terminal2_id)
            )
            if occupied >= t.max_connections:
                raise QetParseError(
                    f"STRUCTURAL_CONFLICT: terminal {t.id} is already at max_connections"
                )

        cond = Conductor(
            id=str(uuid.uuid4()),
            diagram_id=diagram.id,
            terminal1_id=terminal_a.id,
            terminal2_id=terminal_b.id,
            device1_id=dev_a.id,
            device2_id=dev_b.id,
        )
        diagram.conductors.append(cond)
        return cond

    def disconnect(self, conductor: Conductor) -> None:
        diagram = self._diagram_of(conductor.diagram_id)
        diagram.conductors = [c for c in diagram.conductors if c.id != conductor.id]

    def delete_device(self, device_id: str, cascade: bool = False) -> None:
        dev = self._find_device_by_id(device_id)
        if dev is None:
            raise QetParseError(f"no such device: {device_id}")
        diagram = self._diagram_of(dev.diagram_id)
        # scoped to this diagram: Terminal.id is only unique within its
        # own folio (see _connected_local_terminal_keys)
        local_ids = {t.id for t in dev.terminals}
        still_wired = [
            c for c in diagram.conductors
            if c.terminal1_id in local_ids or c.terminal2_id in local_ids
        ]
        if still_wired and not cascade:
            raise QetParseError(
                "STRUCTURAL_CONFLICT: device has connected terminals; pass cascade=True"
            )
        if cascade:
            wired_ids = {c.id for c in still_wired}
            diagram.conductors = [c for c in diagram.conductors if c.id not in wired_ids]
        diagram.devices = [d for d in diagram.devices if d.id != device_id]

    def rename_reference(self, device_id: str, new_designation: str) -> str:
        """Roadmap demo: "Renomme K1 en K101." Returns the OLD designation
        (the caller/history layer is responsible for keeping it, per the
        Reference entity design -- see module docstring)."""
        dev = self._find_device_by_id(device_id)
        if dev is None:
            raise QetParseError(f"no such device: {device_id}")
        old = dev.reference
        dev.informations = {**dev.informations, "label": new_designation}
        return old
