"""Terminal strips (borniers) -- derived from terminal elements.

In a .qet file a terminal ("borne") is an element whose definition has
link_type="terminal"; its label carries strip and number, e.g. "XE:2"
or "XP.N" (strip XE / XP, terminal 2 / N) -- the convention QET's own
element numbering formulas produce (e.g. "%prefixE:%sequ_1" in the
upstream industrial.qet). Kind informations give the terminal type
(generic, fuse, sectional, diode, ground) and function (generic, phase,
neutral).

terminal_strips() rebuilds QET's terminal-strip editor view: strip ->
terminals in natural order -> for each side, the wire number and the
device/terminal it goes to. renumber_terminal_strip() is the "renumber"
action. QET 0.100's stored <terminal_strips> (physical grouping,
levels, bridges) is preserved verbatim by the parser but not edited
here.
"""

from __future__ import annotations

import re
from typing import Optional

from .folio import folio_label, grid_position
from .links import effective_label
from .model import Project, QetParseError

_SPLIT_RE = re.compile(r"^(?P<strip>[^:.]+)[:.](?P<num>.+)$")


def split_label(label: str) -> tuple:
    m = _SPLIT_RE.match(label or "")
    if m:
        return m.group("strip"), m.group("num")
    return (label or ""), ""


def _natural(s: str):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", s or "")]


def terminal_strips(project: Project, strip: Optional[str] = None) -> list:
    by_id = {dev.id: dev for _, dev in project._all_devices()}
    strips: dict = {}
    for d in project.diagrams:
        for dev in d.devices:
            if dev.link_type != "terminal":
                continue
            name, num = split_label(dev.reference)
            name = name or "(sans repère)"
            if strip and name != strip:
                continue
            sides = []
            for t in dev.terminals:
                conns = []
                for c in d.conductors:
                    if t.id not in (c.terminal1_id, c.terminal2_id):
                        continue
                    other_dev_id, other_tid = (c.device2_id, c.terminal2_id) if c.terminal1_id == t.id else (c.device1_id, c.terminal1_id)
                    other = by_id.get(other_dev_id)
                    other_term = next((x for x in other.terminals if x.id == other_tid), None) if other else None
                    conns.append({
                        "conductor_id": c.id,
                        "wire_number": c.num,
                        "cable": c.cable,
                        "section": c.attrs.get("conductor_section", ""),
                        "color": c.attrs.get("conductor_color", ""),
                        "to_label": effective_label(project, other) if other else "?",
                        "to_terminal": (other_term.name if other_term and other_term.name not in ("", "_") else other_tid),
                    })
                sides.append({"terminal_id": t.id, "orientation": t.orientation, "connections": conns})
            pos = grid_position(d, dev.x, dev.y)
            strips.setdefault(name, []).append({
                "device_id": dev.id,
                "label": dev.reference,
                "number": num,
                "type": dev.kind_informations.get("type", "generic"),
                "function": dev.kind_informations.get("function", "generic"),
                "led": dev.kind_informations.get("led", ""),
                "plant": dev.informations.get("plant", ""),
                "location": dev.informations.get("location", ""),
                "folio": folio_label(project, d),
                "position": f"{folio_label(project, d)}-{pos['text']}" if pos else "",
                "sides": sides,
                "connected": any(s["connections"] for s in sides),
            })
    out = []
    for name in sorted(strips, key=_natural):
        terms = sorted(strips[name], key=lambda t: _natural(t["number"]))
        out.append({
            "strip": name,
            "terminal_count": len(terms),
            "unconnected_count": sum(1 for t in terms if not t["connected"]),
            "terminals": terms,
        })
    return out


def renumber_terminal_strip(project: Project, strip: str, start: int = 1, separator: str = ":", new_name: Optional[str] = None) -> list:
    """Renumber the terminals of `strip` 1..n in drawing order (folio,
    then left-to-right, then top-to-bottom). Returns [(device, old, new)]."""
    members = []
    for fi, d in enumerate(project.diagrams):
        for dev in d.devices:
            if dev.link_type == "terminal" and split_label(dev.reference)[0] == strip:
                members.append((fi, dev.x, dev.y, dev))
    if not members:
        raise QetParseError(f"no terminal strip named '{strip}'")
    members.sort(key=lambda m: m[:3])
    name = new_name or strip
    changes = []
    for n, (_, _, _, dev) in enumerate(members, start=start):
        new = f"{name}{separator}{n}"
        old = dev.reference
        if new != old and not dev.freeze_label:
            dev.informations = {**dev.informations, "label": new}
            changes.append((dev, old, new))
    return changes
