"""Deterministic rules engine (Electra domain model spec, S5).

Rules are plain functions project -> [DrcFinding]; run_drc() is the
only integration point (the pipeline never knows individual rules).
Besides the original three, the QET-derived rules check what QET's own
editors enforce or warn about -- cross-reference links, folio report
pairing, potential numbering consistency, unresolved conductor ends --
and populate `suggested_fix` (a ready-to-run tool call) where a fix is
deterministic, so the AI layer can *propose* it and the pipeline still
decides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from collections import Counter

from qet_parser.model import Project

# Version of the rule set, sealed with every committed revision (lot 0, E4). Bump it whenever a rule
# changes; the fingerprint of this file (integrity.drc_ruleset()["ruleset_hash"]) changes anyway.
RULESET_VERSION = "2026.10.29"

INFO = "info"
WARNING = "warning"
ERROR = "error"


@dataclass
class DrcFinding:
    rule_id: str
    severity: str  # info | warning | error
    entities: list
    message: str
    suggested_fix: Optional[dict] = None

    def to_dict(self) -> dict:
        d = {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "entities": self.entities,
            "message": self.message,
        }
        if self.suggested_fix is not None:
            d["suggested_fix"] = self.suggested_fix
        return d


def _rule_unconnected_terminal_on_validated_device(project: Project) -> list:
    findings = []
    for _, dev in project._all_devices():
        if dev.status != "validated":
            continue
        unconnected = [t for t in project.find_terminal(device_id=dev.id, unconnected_only=True)]
        for t in unconnected:
            findings.append(
                DrcFinding(
                    rule_id="connectivity.unconnected_terminal_validated",
                    severity=WARNING,
                    entities=[dev.id, t.id],
                    message=(
                        f"Device {dev.reference or dev.id} is validated but terminal "
                        f"{t.id} ({t.name}/{t.number}) is not connected."
                    ),
                )
            )
    return findings


# element kinds whose label legitimately repeats another's: a slave shows
# its master's label, a folio report pair shares a potential name, a
# thumbnail is drawing only.
_NOT_A_DESIGNATION = {"slave", "next_report", "previous_report", "thumbnail"}


def _next_free_designation(ref: str, used: set) -> str:
    import re

    m = re.match(r"^(.*?)(\d+)$", ref)
    stem, n = (m.group(1), int(m.group(2))) if m else (ref, 1)
    while True:
        n += 1
        cand = f"{stem}{n}"
        if cand not in used:
            return cand


def _rule_duplicate_designation(project: Project) -> list:
    from qet_parser.distribution import distribution_diagram_ids

    # a distribution diagram shows the same devices as the schematic folios
    # (Q2 there IS Q2 here): each side is checked on its own
    dist = distribution_diagram_ids(project)
    by_ref: dict = {}
    for diagram, dev in project._all_devices():
        ref = dev.reference
        if not ref or dev.link_type in _NOT_A_DESIGNATION:
            continue
        by_ref.setdefault((ref, diagram.id in dist), []).append(dev)

    used = {ref for ref, _ in by_ref}
    findings = []
    for (ref, _side), devs in by_ref.items():
        # devices linked to each other (multi-part symbols) share a label on purpose
        ids = [d.id for d in devs]
        linked = all(any(u in ids for u in d.linked_device_uuids) for d in devs)
        if len(devs) > 1 and not linked:
            fix_name = _next_free_designation(ref, used)
            used.add(fix_name)
            findings.append(
                DrcFinding(
                    rule_id="naming.duplicate_designation",
                    severity=ERROR,
                    entities=ids,
                    message=(
                        f"Designation '{ref}' is used by {len(ids)} devices "
                        f"({', '.join(ids)}); a Reference must be unique within the project."
                    ),
                    suggested_fix={"tool": "rename_reference",
                                   "params": {"device_id": ids[-1], "new_designation": fix_name}},
                )
            )
    return findings


def _rule_validated_without_part(project: Project) -> list:
    findings = []
    for _, dev in project._all_devices():
        if dev.status == "validated" and dev.part_id is None:
            findings.append(
                DrcFinding(
                    rule_id="documentation.validated_without_part",
                    severity=WARNING,
                    entities=[dev.id],
                    message=(
                        f"Device {dev.reference or dev.id} is validated but has no Part "
                        "assigned (select_component() not yet called)."
                    ),
                )
            )
    return findings


def _rule_unresolved_conductor(project: Project) -> list:
    out = []
    for d, c in project._all_conductors():
        if c.device1_id is None or c.device2_id is None:
            out.append(DrcFinding(
                rule_id="connectivity.unresolved_conductor",
                severity=ERROR,
                entities=[c.id],
                message=f"Conductor {c.id} on folio {d.id} has an end that matches no terminal.",
                suggested_fix={"tool": "disconnect", "params": {"conductor_id": c.id}},
            ))
    return out


def _rule_xref_links(project: Project) -> list:
    by_id = {dev.id: dev for _, dev in project._all_devices()}
    out = []
    for _, dev in project._all_devices():
        for u in dev.linked_device_uuids:
            if u not in by_id:
                out.append(DrcFinding(
                    rule_id="links.dangling_link", severity=WARNING, entities=[dev.id],
                    message=f"{dev.reference or dev.id} links to {u}, which no longer exists.",
                    suggested_fix={"tool": "unlink_devices", "params": {"device_id": dev.id, "other_id": u}},
                ))
        if dev.link_type == "slave":
            masters = [by_id[u] for u in dev.linked_device_uuids if u in by_id and by_id[u].link_type == "master"]
            if not masters:
                out.append(DrcFinding(
                    rule_id="xref.slave_without_master", severity=WARNING, entities=[dev.id],
                    message=f"Contact {dev.id} ({dev.kind_informations.get('state', '?')}) is not linked to any "
                            "master: its cross-reference cannot be shown.",
                ))
            elif len(masters) > 1:
                out.append(DrcFinding(
                    rule_id="xref.slave_multiple_masters", severity=ERROR, entities=[dev.id] + [m.id for m in masters],
                    message=f"Contact {dev.id} is linked to {len(masters)} masters; a slave has exactly one.",
                ))
    return out


def _rule_folio_reports(project: Project) -> list:
    by_id = {dev.id: dev for _, dev in project._all_devices()}
    out = []
    for _, dev in project._all_devices():
        if dev.link_type not in ("next_report", "previous_report"):
            continue
        partners = [by_id[u] for u in dev.linked_device_uuids if u in by_id]
        if not partners:
            out.append(DrcFinding(
                rule_id="report.unlinked", severity=WARNING, entities=[dev.id],
                message=f"Folio report {dev.reference or dev.id} ({dev.link_type}) on folio {dev.diagram_id} "
                        "is not linked: the potential stops here.",
            ))
    return out


def _rule_potential_numbering(project: Project) -> list:
    from qet_parser.potentials import compute_potentials

    from qet_parser.distribution import distribution_diagram_ids

    dist = distribution_diagram_ids(project)
    out = []
    num_to_pots: dict = {}
    for p in compute_potentials(project):
        if dist and all(c.diagram_id in dist for c in p["conductors"]):
            continue  # a distribution line's "number" names a cable (5G16 mm²...), not a potential
        nums = [c.num for c in p["conductors"] if c.num]
        distinct = sorted(set(nums))
        if len(distinct) > 1:
            best = Counter(nums).most_common(1)[0][0]
            out.append(DrcFinding(
                rule_id="numbering.inconsistent_potential", severity=WARNING,
                entities=[c.id for c in p["conductors"]],
                message=f"Potential {p['id']} carries several wire numbers {distinct}; Electra gives one "
                        "number per potential.",
                suggested_fix={"tool": "set_conductor_properties",
                               "params": {"conductor_id": p["conductors"][0].id, "properties": {"num": best},
                                          "propagate": True}},
            ))
        for n in distinct:
            num_to_pots.setdefault(n, []).append(p)
    for n, pots in num_to_pots.items():
        if len(pots) > 1:
            out.append(DrcFinding(
                rule_id="numbering.duplicate_wire_number", severity=WARNING,
                entities=[p["conductors"][0].id for p in pots],
                message=f"Wire number '{n}' is used by {len(pots)} different potentials.",
            ))
    return out


def _rule_outside_border(project: Project) -> list:
    from qet_parser.folio import grid_position

    out = []
    for d in project.diagrams:
        for dev in d.devices:
            if dev.link_type == "thumbnail":
                continue
            if grid_position(d, dev.x, dev.y) is None:
                out.append(DrcFinding(
                    rule_id="layout.outside_border", severity=INFO, entities=[dev.id],
                    message=f"{dev.reference or dev.id} is outside folio {d.id}'s grid: its cross-reference "
                            "position prints as '-'.",
                ))
    return out


def _rule_distribution_links(project: Project) -> list:
    """Distribution diagram <-> schematic folios, linked by designation."""
    from qet_parser.distribution import distribution_links

    out = []
    for link in distribution_links(project):
        ref = link["designation"]
        if link["status"] == "missing_in_schematic" and link["has_schematic_folios"]:
            out.append(DrcFinding(
                rule_id="distribution.missing_in_schematic", severity=WARNING, entities=link["distribution"],
                message=f"{ref} is on the distribution diagram but on no schematic folio.",
            ))
        elif link["status"] == "missing_in_distribution":
            out.append(DrcFinding(
                rule_id="distribution.missing_in_distribution", severity=INFO, entities=link["schematic"],
                message=f"{ref} is on a schematic folio but not on the distribution diagram.",
            ))
        for m in link["mismatches"]:
            out.append(DrcFinding(
                rule_id="distribution.mismatch", severity=WARNING,
                entities=link["distribution"][:1] + link["schematic"][:1],
                message=(f"{ref}: {m['key']} differs between the distribution diagram ('{m['distribution']}') "
                         f"and the schematic ('{m['schematic']}')."),
                suggested_fix={"tool": "set_element_info",
                               "params": {"device_id": link["schematic"][0], "informations": {m["key"]: m["distribution"]}}},
            ))
    return out


def _rule_internal_short(project: Project) -> list:
    """A wire between two terminals of the SAME element drawn entirely
    inside its outline shorts the element. New ones are refused at
    connection time (unless allow_internal); this reports those already in
    a project (imported QET files sometimes draw jumpers that way)."""
    from qet_parser.elements import is_internal_wire

    out = []
    for _, c in project._all_conductors():
        if is_internal_wire(project, c):
            dev = project._find_device_by_id(c.device1_id)
            out.append(DrcFinding(
                rule_id="connectivity.internal_short", severity=WARNING, entities=[c.id, dev.id],
                message=(f"A wire joins two terminals of {dev.reference or 'the same element'} without leaving "
                         "its outline: it shorts the element."),
                suggested_fix={"tool": "disconnect", "params": {"conductor_id": c.id}},
            ))
    return out


RULES = [
    _rule_unconnected_terminal_on_validated_device,
    _rule_duplicate_designation,
    _rule_validated_without_part,
    _rule_unresolved_conductor,
    _rule_xref_links,
    _rule_folio_reports,
    _rule_potential_numbering,
    _rule_outside_border,
    _rule_distribution_links,
    _rule_internal_short,
]


def finding_key(f: DrcFinding) -> tuple:
    return (f.rule_id, tuple(sorted(f.entities)))


def run_drc(project: Project, scope: Optional[dict] = None) -> list:
    """scope: optional {"device_id": ..., "diagram_id": ...} to restrict
    findings to entities touched by one device/diagram -- used by the
    pipeline to DRC-check just the device(s) a Command touched, and by
    the standalone run_drc tool for a broader/whole-project sweep when
    scope is None."""
    findings = []
    for rule in RULES:
        findings.extend(rule(project))

    if not scope:
        return findings

    device_id = scope.get("device_id")
    diagram_id = scope.get("diagram_id")
    entity_ids = set(scope.get("entity_ids") or [])
    if device_id is None and diagram_id is None and not entity_ids:
        return findings

    out = []
    for f in findings:
        if device_id is not None and device_id in f.entities:
            out.append(f)
            continue
        if entity_ids and entity_ids.intersection(f.entities):
            out.append(f)
            continue
        if diagram_id is not None:
            dev = project._find_device_by_id(f.entities[0]) if f.entities else None
            if dev is not None and dev.diagram_id == diagram_id:
                out.append(f)
    return out
