"""Distribution diagrams (schéma de distribution, single-line) and their
link with the multi-line schematic folios.

A folio is marked as a distribution diagram by a folio custom field
(``<diagram><properties><property name="etap_folio_type">distribution``),
which QElectroTech keeps (it is an ordinary folio variable).

The two representations are linked by DESIGNATION: Q2 on the
distribution diagram and Q2 on a schematic folio are the same device.
Consequences, all deterministic:

* the same designation on a distribution folio AND on a schematic folio
  is not a duplicate (the DRC rule looks at each side separately);
* ``distribution_links`` lists, per designation, the devices on each
  side and the characteristics that differ;
* DRC rules: a device of the distribution diagram missing from the
  schematic folios, a schematic device (same family of letters as the
  distribution devices: Q, KM, M...) missing from the distribution
  diagram, and differing characteristics (designation, manufacturer,
  manufacturer reference, description, plus the wire numbers / cable of
  the distribution line are NOT compared: they name cables there).
"""

from __future__ import annotations

import re
from typing import Optional

from .model import Project, QetParseError

KIND_FIELD = "etap_folio_type"
DISTRIBUTION = "distribution"
COMPARED_INFOS = ("designation", "manufacturer", "manufacturer_reference", "description")
_NOT_A_DEVICE = {"slave", "next_report", "previous_report", "thumbnail"}


def folio_kind(diagram) -> str:
    from .folio import folio_custom_fields

    fields = folio_custom_fields(diagram)
    if fields.get("etap_synoptic"):
        return "synoptic"  # a synoptic folio (qet_parser.synoptic): drawing only
    return DISTRIBUTION if fields.get(KIND_FIELD) == DISTRIBUTION else "schematic"


def is_distribution(diagram) -> bool:
    return folio_kind(diagram) == DISTRIBUTION


def set_folio_kind(project: Project, diagram_id: str, kind: str) -> str:
    from .folio import set_folio_custom_fields

    if kind not in (DISTRIBUTION, "schematic"):
        raise QetParseError("kind must be 'distribution' or 'schematic'")
    d = project._diagram_of(diagram_id)
    before = folio_kind(d)
    set_folio_custom_fields(d, {KIND_FIELD: DISTRIBUTION if kind == DISTRIBUTION else None})
    return before


def distribution_diagram_ids(project: Project) -> set:
    return {d.id for d in project.diagrams if is_distribution(d)}


def _is_connection(dev) -> bool:
    return "/114_connections/" in (dev.qet_type or "")


def _family(ref: str) -> str:
    m = re.match(r"^[-=+]*([A-Za-z]+)", ref or "")
    return m.group(1).upper() if m else ""


def distribution_links(project: Project) -> list:
    """[{"designation", "distribution": [device ids], "schematic": [device
    ids], "status": "linked"|"missing_in_schematic"|"missing_in_distribution",
    "mismatches": [{"key", "distribution", "schematic"}]}] -- empty when the
    project has no distribution folio."""
    dist = distribution_diagram_ids(project)
    if not dist:
        return []
    sides: dict = {}
    for diagram, dev in project._all_devices():
        ref = dev.reference
        if not ref or dev.link_type in _NOT_A_DEVICE or _is_connection(dev):
            continue
        side = "distribution" if diagram.id in dist else "schematic"
        sides.setdefault(ref, {"distribution": [], "schematic": []})[side].append(dev)
    families = {_family(r) for r, s in sides.items() if s["distribution"]}
    has_schematic = any(s["schematic"] for s in sides.values())
    out = []
    for ref, s in sorted(sides.items()):
        d, sch = s["distribution"], s["schematic"]
        if d and sch:
            status = "linked"
        elif d:
            status = "missing_in_schematic"
        elif _family(ref) in families:
            status = "missing_in_distribution"
        else:
            continue  # a schematic-only device of another kind (S1, H1...): not a distribution item
        mismatches = []
        if d and sch:
            for key in COMPARED_INFOS:
                dv = next((x.informations.get(key, "") for x in d if x.informations.get(key)), "")
                sv = next((x.informations.get(key, "") for x in sch if x.informations.get(key)), "")
                if dv and sv and dv.strip() != sv.strip():
                    mismatches.append({"key": key, "distribution": dv, "schematic": sv})
        out.append({"designation": ref, "distribution": [x.id for x in d], "schematic": [x.id for x in sch],
                    "status": status, "mismatches": mismatches, "has_schematic_folios": has_schematic})
    return out


def counterparts(project: Project, device_id: str) -> list:
    """Devices representing the same item on the other kind of folio."""
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    for link in distribution_links(project):
        if dev.id in link["distribution"]:
            return link["schematic"]
        if dev.id in link["schematic"]:
            return link["distribution"]
    return []
