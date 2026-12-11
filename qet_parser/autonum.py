"""Auto-numbering -- QET's three contexts (element, conductor, folio).

A numbering is a formula (formula.py) plus sequence parts, as QET stores
them under <newdiagrams>:

    <element_autonums current_autonum="...">
      <element_autonum title="Equipment" formula="%id%prefix%sequ_1">
        <part type="idfolio" value="" increase="1"/>
        <part type="elementprefix" .../>
        <part type="unit" value="9" increase="1"/>     <- %sequ_1, starts at 9
      </element_autonum>
    </element_autonums>
    <conductors_autonums ...><conductor_autonum .../></conductors_autonums>
    <folio_autonums><folio_autonum .../></folio_autonums>

Sequence part types map to formula slots: unit -> %sequ_N, ten ->
%seqt_N, hundred -> %seqh_N, unitfolio/tenfolio/hundredfolio ->
%sequf_N/%seqtf_N/%seqhf_N (restart on each folio). N counts parts of
the same type within the rule.

Behaviour kept from QET:
* conductors are numbered per *potential* -- every wire of one
  potential gets the same number;
* numbering walks folios in order, then left-to-right (x), then
  top-to-bottom (y) -- column by column, as a schematic is read;
* items with a frozen label (freezeLabel="true") are left alone unless
  include_frozen is set.
"""

from __future__ import annotations

from typing import Optional

from . import formula as F
from .folio import folio_index
from .model import Project, QetParseError
from .potentials import compute_potentials, conductor_property

PART_TO_SLOT = {
    "unit": "u", "ten": "t", "hundred": "h",
    "unitfolio": "uf", "tenfolio": "tf", "hundredfolio": "hf",
}
FOLIO_RESET = {"uf", "tf", "hf"}

CONTEXTS = {
    "element": ("element_autonums", "element_autonum"),
    "conductor": ("conductors_autonums", "conductor_autonum"),
    "folio": ("folio_autonums", "folio_autonum"),
}


def list_rules(project: Project) -> dict:
    out = {k: [] for k in CONTEXTS}
    nd = project.newdiagrams_xml
    if nd is None:
        return out
    for ctx, (container_tag, rule_tag) in CONTEXTS.items():
        container = nd.find(container_tag)
        if container is None:
            continue
        for r in container:
            if r.tag != rule_tag:
                continue
            out[ctx].append({
                "title": r.get("title", ""),
                "formula": r.get("formula", ""),
                "current": container.get("current_autonum") == r.get("title"),
                "parts": [dict(p.attrib) for p in r if p.tag == "part"],
            })
    return out


def _rule(project: Project, context: str, title: str) -> dict:
    for r in list_rules(project)[context]:
        if r["title"] == title:
            return r
    raise QetParseError(f"no {context} numbering rule titled '{title}'")


def _slots_from_parts(parts: list, formula: str) -> dict:
    """(kind, N) -> {"start", "increase"}; formula slots with no part
    default to start 1, increase 1."""
    slots = {}
    counters = {}
    for p in parts:
        kind = PART_TO_SLOT.get(p.get("type", ""))
        if kind is None:
            continue
        counters[kind] = counters.get(kind, 0) + 1
        try:
            start = int(p.get("value") or 1)
        except ValueError:
            start = 1
        try:
            inc = int(p.get("increase") or 1)
        except ValueError:
            inc = 1
        slots[(kind, counters[kind])] = {"start": start, "increase": inc}
    for key in F.sequence_slots(formula):
        slots.setdefault(key, {"start": 1, "increase": 1})
    return slots


class _Sequencer:
    def __init__(self, slots: dict):
        self.slots = slots
        self.values = {k: v["start"] for k, v in slots.items()}
        self.folio = None

    def next_for(self, folio_key) -> dict:
        if folio_key != self.folio:
            self.folio = folio_key
            for k, v in self.slots.items():
                if k[0] in FOLIO_RESET:
                    self.values[k] = v["start"]
        current = dict(self.values)
        for k, v in self.slots.items():
            self.values[k] += v["increase"]
        return current


def _next_free(seq: _Sequencer, folio_key, make, used: set) -> str:
    """Next sequence value whose result is not already taken by an item
    this run leaves alone (frozen, filtered out, already numbered with
    only_unlabeled / only_unnumbered...): QET never hands out a number
    twice. Stops when the formula does not depend on the sequence."""
    new = make(seq.next_for(folio_key))
    for _ in range(len(used) + 1):
        if not new or new not in used:
            break
        nxt = make(seq.next_for(folio_key))
        if nxt == new:
            break
        new = nxt
    return new


def _resolve_formula(project, context, formula, rule_title, start):
    if rule_title:
        r = _rule(project, context, rule_title)
        formula = formula or r["formula"]
        slots = _slots_from_parts(r["parts"], formula)
    else:
        if not formula:
            raise QetParseError("give a formula or a rule title")
        slots = _slots_from_parts([], formula)
    if start is not None:
        for v in slots.values():
            v["start"] = start
    return formula, slots


def autonumber_devices(
    project: Project,
    formula: Optional[str] = None,
    rule: Optional[str] = None,
    device_ids: Optional[list] = None,
    diagram_ids: Optional[list] = None,
    link_types: Optional[list] = None,
    only_unlabeled: bool = False,
    include_frozen: bool = False,
    start: Optional[int] = None,
) -> list:
    """Returns [(device, old_label, new_label)] for devices whose label
    changed. Default link_types: simple, master, terminal (slaves and
    reports take their text from what they link to)."""
    formula, slots = _resolve_formula(project, "element", formula, rule, start)
    link_types = link_types or ["simple", "master", "terminal"]
    seq = _Sequencer(slots)

    def eligible(d, dev) -> bool:
        if diagram_ids and d.id not in diagram_ids:
            return False
        if device_ids and dev.id not in device_ids:
            return False
        if dev.link_type not in link_types:
            return False
        if dev.freeze_label and not include_frozen:
            return False
        if only_unlabeled and dev.reference:
            return False
        return True

    # labels kept by the items this run does not renumber
    used = {dev.reference for d in project.diagrams for dev in d.devices
            if dev.link_type in link_types and dev.reference and not eligible(d, dev)}
    changes = []
    for d in project.diagrams:
        if diagram_ids and d.id not in diagram_ids:
            continue
        idx = folio_index(project, d)
        for dev in sorted(d.devices, key=lambda v: (v.x, v.y)):
            if not eligible(d, dev):
                continue
            new = _next_free(seq, idx, lambda values, d=d, dev=dev: F.evaluate(
                formula, project, d, dev.x, dev.y, dev.informations, dev.prefix, sequences=values), used)
            old = dev.reference
            if new != old or dev.informations.get("formula") != formula:
                dev.informations = {**dev.informations, "label": new, "formula": formula}
                changes.append((dev, old, new))
    return changes


def _conductor_xy(project: Project, cond) -> tuple:
    try:
        return float(cond.attrs.get("x", "")), float(cond.attrs.get("y", ""))
    except ValueError:
        pass
    dev = project._find_device_by_id(cond.device1_id) if cond.device1_id else None
    return (dev.x, dev.y) if dev else (0.0, 0.0)


def autonumber_conductors(
    project: Project,
    formula: Optional[str] = None,
    rule: Optional[str] = None,
    diagram_ids: Optional[list] = None,
    only_unnumbered: bool = False,
    include_frozen: bool = False,
    start: Optional[int] = None,
) -> list:
    """One number per potential. Returns [(potential_id, [conductor ids],
    old_nums, new_num)]."""
    formula, slots = _resolve_formula(project, "conductor", formula, rule, start)
    seq = _Sequencer(slots)
    diag_idx = {d.id: i for i, d in enumerate(project.diagrams)}
    diag_by_id = {d.id: d for d in project.diagrams}
    from .distribution import distribution_diagram_ids

    dist = distribution_diagram_ids(project)
    pots = []
    for p in compute_potentials(project):
        conds = p["conductors"]
        if diagram_ids and not any(c.diagram_id in diagram_ids for c in conds):
            continue
        if dist and all(c.diagram_id in dist for c in conds):
            continue  # distribution lines carry cable names, not potential numbers
        first = min(conds, key=lambda c: (diag_idx.get(c.diagram_id, 0), *_conductor_xy(project, c)))
        pots.append((diag_idx.get(first.diagram_id, 0), *_conductor_xy(project, first), p, first))
    pots.sort(key=lambda t: t[:3])

    def skipped(conds) -> bool:
        return ((not include_frozen and any(c.attrs.get("freezeLabel") == "true" for c in conds))
                or (only_unnumbered and any(c.num for c in conds)))

    # numbers kept by the potentials this run leaves alone (skipped here,
    # or outside the diagram_ids / distribution filters)
    renumbered = {id(c) for _, _, _, p, _ in pots if not skipped(p["conductors"]) for c in p["conductors"]}
    used = {c.num for _, c in project._all_conductors() if c.num and id(c) not in renumbered}
    changes = []
    for idx, x, y, p, first in pots:
        conds = p["conductors"]
        if skipped(conds):
            continue
        props = {k: conductor_property(first, k) for k in ("function", "tension_protocol", "conductor_color", "conductor_section")}
        new = _next_free(seq, idx, lambda values: F.evaluate(
            formula, project, diag_by_id[first.diagram_id], x, y, conductor_props=props, sequences=values), used)
        old = sorted({c.num for c in conds})
        if old != [new]:
            for c in conds:
                c.num = new
                c.attrs["formula"] = formula
            changes.append((p["id"], [c.id for c in conds], old, new))
    return changes


def autonumber_folios(project: Project, formula: str = "%sequ_1", start: int = 1, diagram_ids: Optional[list] = None) -> list:
    """Sets each folio's "folio" title-block field. Returns
    [(diagram, old, new)]."""
    slots = _slots_from_parts([], formula)
    for v in slots.values():
        v["start"] = start
    seq = _Sequencer(slots)
    changes = []
    for d in project.diagrams:
        if diagram_ids and d.id not in diagram_ids:
            continue
        values = seq.next_for(None)
        new = F.evaluate(formula, project, d, sequences=values)
        old = d.attrs.get("folio", "")
        if new != old:
            d.attrs["folio"] = new
            changes.append((d, old, new))
    return changes


def upsert_rule(project: Project, context: str, title: str, formula: str, parts: list, make_current: bool = False) -> Optional[dict]:
    """Create or replace a stored numbering rule in <newdiagrams>, so it
    shows up in QET's autonumbering panel too."""
    import xml.etree.ElementTree as ET

    if context not in CONTEXTS:
        raise QetParseError(f"context must be one of {sorted(CONTEXTS)}")
    for p in parts:
        if p.get("type") not in set(PART_TO_SLOT) | {"string", "idfolio", "folio", "plant", "locmach", "elementline", "elementcolumn", "elementprefix", "alpha", "wrap"}:
            raise QetParseError(f"unknown numbering part type: {p.get('type')}")
    if project.newdiagrams_xml is None:
        project.newdiagrams_xml = ET.Element("newdiagrams")
    container_tag, rule_tag = CONTEXTS[context]
    container = project.newdiagrams_xml.find(container_tag)
    if container is None:
        container = ET.SubElement(project.newdiagrams_xml, container_tag)
    old = None
    for r in list(container):
        if r.tag == rule_tag and r.get("title") == title:
            old = {"formula": r.get("formula", ""), "parts": [dict(p.attrib) for p in r]}
            container.remove(r)
    node = ET.SubElement(container, rule_tag, {"title": title, "formula": formula})
    for p in parts:
        ET.SubElement(node, "part", {"type": p["type"], "value": str(p.get("value", "")), "increase": str(p.get("increase", 1))})
    if make_current and context != "folio":
        container.set("current_autonum", title)
    return old
