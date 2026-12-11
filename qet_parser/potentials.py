"""Electrical potentials (equipotentials / nets).

QET treats every conductor chained terminal-to-terminal as one
potential, and a linked pair of folio reports (next_report <->
previous_report) carries that potential onto another folio. A potential
never runs *through* an element (a contactor pole, a terminal block...):
the two sides of a device are distinct potentials, exactly as in QET --
except a junction / wiring-aid element (QET's 114_connections: dot, T,
cross, corner), which only joins wires: all its terminals are one node.

Editing a conductor's properties in QET applies them to the whole
potential (num, function, tension/protocol, colour, section...); this
module provides that propagation plus the potential listing used by
autonumbering, the wiring list, DRC and trace_impact.
"""

from __future__ import annotations

from .infos import POTENTIAL_PROPERTY_KEYS
from .model import Conductor, Project, QetParseError

REPORT_TYPES = ("next_report", "previous_report")
CONNECTION_CATEGORY = "/114_connections/"


def is_connection_element(dev) -> bool:
    """A junction / wiring-aid symbol: it joins wires, it is not equipment."""
    return CONNECTION_CATEGORY in (dev.qet_type or "")


class _UF:
    def __init__(self):
        self.parent = {}

    def find(self, k):
        self.parent.setdefault(k, k)
        while self.parent[k] != k:
            self.parent[k] = self.parent[self.parent[k]]
            k = self.parent[k]
        return k

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def conductor_property(cond: Conductor, key: str) -> str:
    if key == "num":
        return cond.num
    if key == "cable":
        return cond.cable
    if key == "type":
        return cond.conductor_type
    return cond.attrs.get(key, "")


def set_conductor_property(cond: Conductor, key: str, value) -> None:
    value = "" if value is None else str(value)
    if key == "num":
        cond.num = value
    elif key == "cable":
        cond.cable = value
    elif key == "type":
        if value not in ("multi", "single"):
            raise QetParseError("conductor type must be 'multi' or 'single'")
        cond.conductor_type = value
    else:
        cond.attrs[key] = value


def compute_potentials(project: Project) -> list:
    """List of potentials, each {"id", "conductors": [Conductor],
    "terminals": [(diagram_id, terminal_id)], "diagram_ids": [...]},
    ordered by first folio / first conductor. Only terminals that carry
    at least one conductor (or a linked report) form a potential."""
    uf = _UF()
    for d in project.diagrams:
        for c in d.conductors:
            uf.union((d.id, c.terminal1_id), (d.id, c.terminal2_id))
    # wiring aids (junction dot, T, cross, corner... from QET's
    # 10_allpole/114_connections): all their terminals are one node
    for _, dev in project._all_devices():
        if is_connection_element(dev):
            for t in dev.terminals[1:]:
                uf.union((dev.diagram_id, dev.terminals[0].id), (dev.diagram_id, t.id))
    # folio reports: every terminal of a linked report pair is the same potential
    by_id = {dev.id: dev for _, dev in project._all_devices()}
    for _, dev in project._all_devices():
        if dev.link_type not in REPORT_TYPES:
            continue
        for other_id in dev.linked_device_uuids:
            other = by_id.get(other_id)
            if other is None or other.link_type not in REPORT_TYPES:
                continue
            for ta in dev.terminals:
                for tb in other.terminals:
                    uf.union((dev.diagram_id, ta.id), (other.diagram_id, tb.id))

    groups: dict = {}
    order = []
    for d in project.diagrams:
        for c in d.conductors:
            root = uf.find((d.id, c.terminal1_id))
            if root not in groups:
                groups[root] = {"conductors": [], "terminals": set()}
                order.append(root)
            groups[root]["conductors"].append(c)
            groups[root]["terminals"].add((d.id, c.terminal1_id))
            groups[root]["terminals"].add((d.id, c.terminal2_id))
    out = []
    diagram_order = {d.id: i for i, d in enumerate(project.diagrams)}
    for n, root in enumerate(order):
        g = groups[root]
        dids = sorted({c.diagram_id for c in g["conductors"]}, key=lambda i: diagram_order.get(i, 0))
        out.append({
            "id": f"P{n + 1}",
            "conductors": g["conductors"],
            "terminals": sorted(g["terminals"]),
            "diagram_ids": dids,
        })
    return out


def potential_of_conductor(project: Project, conductor_id: str, potentials=None) -> dict:
    for p in potentials or compute_potentials(project):
        if any(c.id == conductor_id for c in p["conductors"]):
            return p
    raise QetParseError(f"no such conductor: {conductor_id}")


def potential_to_dict(project: Project, p: dict) -> dict:
    by_id = {dev.id: dev for _, dev in project._all_devices()}
    devices = []
    for c in p["conductors"]:
        for did in (c.device1_id, c.device2_id):
            if did and did not in devices:
                devices.append(did)
    props = {}
    consistent = True
    for key in POTENTIAL_PROPERTY_KEYS:
        values = sorted({conductor_property(c, key) for c in p["conductors"]})
        props[key] = values[0] if len(values) == 1 else values
        if len([v for v in values if v]) > 1:
            consistent = False
    return {
        "id": p["id"],
        "conductor_ids": [c.id for c in p["conductors"]],
        "conductor_count": len(p["conductors"]),
        "diagram_ids": p["diagram_ids"],
        "device_ids": devices,
        "device_references": [by_id[d].reference for d in devices if d in by_id],
        "properties": props,
        # one non-empty value per property across the potential (QET's rule)
        "consistent": consistent,
    }


def set_conductor_properties(project: Project, conductor_id: str, properties: dict, propagate: bool = True,
                             all_keys: bool = False) -> list:
    """Apply `properties` to one conductor, or (propagate=True, QET's
    default) to every conductor of its potential -- only the keys QET
    itself propagates are propagated; drawing keys (colour, thickness...)
    stay on the one conductor. Returns [(conductor, key, old, new)]."""
    target = None
    for _, c in project._all_conductors():
        if c.id == conductor_id:
            target = c
            break
    if target is None:
        raise QetParseError(f"no such conductor: {conductor_id}")
    changes = []
    peers = potential_of_conductor(project, conductor_id)["conductors"] if propagate else [target]
    for key, value in properties.items():
        # all_keys: QET's "apply to every conductor of the potential" for the
        # drawing keys too (colour, thickness, text...); the hand-moved text
        # position always stays on its own wire
        scope = peers if (key in POTENTIAL_PROPERTY_KEYS or (all_keys and key not in ("userx", "usery"))) else [target]
        for c in scope:
            old = conductor_property(c, key)
            if old != ("" if value is None else str(value)):
                set_conductor_property(c, key, value)
                changes.append((c, key, old, "" if value is None else str(value)))
    return changes
