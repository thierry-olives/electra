"""Tabular project reports -- the equivalents of QET's project database
views and CSV exports:

* nomenclature()   element_nomenclature_view / "Exporter la nomenclature"
* bill_of_materials()  "Format as bill of materials": grouped + summed,
                       auxiliaries 1-4 expanded, exclude_from_bom honoured
* summary()        project_summary_view / "Ajouter un sommaire" (folio list)
* wiring_list()    wiring_list_view / --export-wiring (from/to per wire)
* conductor_list() conductornumexport ("Exporter les numéros de conducteurs")
* reference_list(), function_location_tree(), function_location_usage(),
  rename_function_location() (cascade of an installation / location rename)
* to_csv()         CSV with the ";" separator QET uses
"""

from __future__ import annotations

import csv
import io
from typing import Optional

from .folio import folio_index, folio_label, grid_position
from .infos import NON_BOM_LINK_TYPES, is_true
from .links import effective_label
from .model import Project
from .potentials import compute_potentials, conductor_property

NOMENCLATURE_COLUMNS = [
    "label", "plant", "location", "folio", "folio_title", "position",
    "designation", "description", "comment", "function", "manufacturer",
    "manufacturer_reference", "machine_manufacturer_reference", "supplier",
    "quantity", "unity", "link_type", "qet_type", "device_id",
]


def _pos(project, diagram, dev) -> str:
    p = grid_position(diagram, dev.x, dev.y)
    return f"{folio_label(project, diagram)}-{p['text']}" if p else folio_label(project, diagram)


def nomenclature(project: Project, include_non_bom: bool = False, columns: Optional[list] = None) -> list:
    rows = []
    for d in project.diagrams:
        for dev in d.devices:
            if not include_non_bom and (dev.link_type in NON_BOM_LINK_TYPES or is_true(dev.informations.get("exclude_from_bom"))):
                continue
            info = dev.informations
            row = {k: info.get(k, "") for k in NOMENCLATURE_COLUMNS}
            row.update({
                "label": effective_label(project, dev),
                "folio": folio_label(project, d),
                "folio_title": d.title,
                "position": _pos(project, d, dev),
                "link_type": dev.link_type,
                "qet_type": dev.qet_type,
                "device_id": dev.id,
            })
            for k, v in info.items():  # extra keys asked for explicitly
                if columns and k in columns and k not in row:
                    row[k] = v
            rows.append({k: row.get(k, "") for k in (columns or NOMENCLATURE_COLUMNS)})
    return rows


def _qty(v) -> float:
    try:
        return float(str(v).replace(",", ".")) if str(v).strip() else 1.0
    except ValueError:
        return 1.0


def bill_of_materials(project: Project, group_by: Optional[list] = None) -> list:
    """One line per distinct part (default key: manufacturer +
    manufacturer_reference, falling back to designation / symbol type
    when no part data exists), quantities summed, labels listed.
    Auxiliary parts 1-4 declared on a device count as their own lines."""
    keys = group_by or ["manufacturer", "manufacturer_reference"]
    groups: dict = {}
    for d in project.diagrams:
        for dev in d.devices:
            info = dev.informations
            if dev.link_type in NON_BOM_LINK_TYPES or is_true(info.get("exclude_from_bom")):
                continue
            label = effective_label(project, dev)
            definition = project.definition_of(dev)
            symbol = definition.display_name() if definition else dev.qet_type.rsplit("/", 1)[-1]
            entries = [("", info)]
            for n in range(1, 5):
                if info.get(f"manufacturer_reference_auxiliary{n}") or info.get(f"designation_auxiliary{n}"):
                    entries.append((f"_auxiliary{n}", info))
            for suffix, src in entries:
                part = {
                    "manufacturer": src.get("manufacturer" + suffix, ""),
                    "manufacturer_reference": src.get("manufacturer_reference" + suffix, ""),
                    "designation": src.get("designation" + suffix, ""),
                    "description": src.get("description" + suffix, ""),
                    "supplier": src.get("supplier" + suffix, ""),
                    "unity": src.get("unity" + suffix, ""),
                    "qet_type": dev.qet_type,
                    "symbol": symbol if not suffix else "",
                }
                key = tuple(part.get(k, info.get(k, "")) for k in keys)
                if not any(key):
                    key = ("(sans référence)", part["designation"] or symbol)
                g = groups.setdefault(key, {**part, "quantity": 0.0, "labels": [], "device_ids": []})
                g["quantity"] += _qty(src.get("quantity" + suffix, ""))
                if label and label not in g["labels"]:
                    g["labels"].append(label)
                g["device_ids"].append(dev.id)
    out = []
    for key, g in sorted(groups.items(), key=lambda kv: [str(x) for x in kv[0]]):
        q = g["quantity"]
        g["quantity"] = int(q) if float(q).is_integer() else q
        g["has_part_reference"] = bool(g["manufacturer_reference"])
        out.append(g)
    return out


def summary(project: Project) -> list:
    rows = []
    for d in project.diagrams:
        a = d.attrs
        rows.append({
            "folio": folio_label(project, d),
            "title": d.title,
            "author": a.get("author", ""),
            "date": a.get("date", ""),
            "plant": a.get("plant", ""),
            "locmach": a.get("locmach", ""),
            "indexrev": a.get("indexrev", ""),
            "pos": folio_index(project, d) + 1,
            "diagram_id": d.id,
        })
    return rows


def _terminal_name(dev, tid) -> str:
    for t in dev.terminals:
        if t.id == tid:
            if t.name not in ("", "_"):
                return t.name
            if t.number not in ("", "_"):
                return t.number
            return tid
    return tid


def wiring_list(project: Project, diagram_id: Optional[str] = None) -> list:
    by_id = {dev.id: dev for _, dev in project._all_devices()}
    pot_of = {}
    for p in compute_potentials(project):
        for c in p["conductors"]:
            pot_of[id(c)] = p["id"]
    rows = []
    for d in project.diagrams:
        if diagram_id and d.id != diagram_id:
            continue
        for c in d.conductors:
            a, b = by_id.get(c.device1_id), by_id.get(c.device2_id)
            rows.append({
                "conductor_id": c.id,
                "wire_number": c.num,
                "potential": pot_of.get(id(c), ""),
                "folio": folio_label(project, d),
                "from_label": effective_label(project, a) if a else "?",
                "from_terminal": _terminal_name(a, c.terminal1_id) if a else c.terminal1_id,
                "from_position": _pos(project, d, a) if a else "",
                "to_label": effective_label(project, b) if b else "?",
                "to_terminal": _terminal_name(b, c.terminal2_id) if b else c.terminal2_id,
                "to_position": _pos(project, d, b) if b else "",
                "function": conductor_property(c, "function"),
                "tension_protocol": conductor_property(c, "tension_protocol"),
                "conductor_color": conductor_property(c, "conductor_color"),
                "conductor_section": conductor_property(c, "conductor_section"),
                "cable": c.cable,
                "type": c.conductor_type,
            })
    return rows


def conductor_list(project: Project) -> list:
    """Distinct wire numbers with their potential and counts
    (conductornumexport)."""
    out = []
    for p in compute_potentials(project):
        nums = sorted({c.num for c in p["conductors"]})
        out.append({
            "potential": p["id"],
            "numbers": nums,
            "conductor_count": len(p["conductors"]),
            "folios": [folio_label(project, project._diagram_of(i)) for i in p["diagram_ids"]],
        })
    return out


def reference_list(project: Project) -> list:
    rows = []
    for d in project.diagrams:
        for dev in d.devices:
            if dev.link_type in ("thumbnail",):
                continue
            rows.append({
                "reference": effective_label(project, dev),
                "own_label": dev.reference,
                "device_id": dev.id,
                "link_type": dev.link_type,
                "plant": dev.informations.get("plant", "") or d.attrs.get("plant", ""),
                "location": dev.informations.get("location", "") or d.attrs.get("locmach", ""),
                "position": _pos(project, d, dev),
                "frozen": dev.freeze_label,
            })
    return rows


def function_location_tree(project: Project) -> dict:
    """IEC 81346-style tree: "=" plant (installation) -> "+" location ->
    device labels. An element without its own plant/location inherits
    its folio's "plant" / "locmach" title block fields (as QET's %M /
    %LM do)."""
    tree: dict = {}
    for d in project.diagrams:
        for dev in d.devices:
            if dev.link_type in ("thumbnail", "next_report", "previous_report"):
                continue
            plant = dev.informations.get("plant", "") or d.attrs.get("plant", "") or "(sans installation)"
            loc = dev.informations.get("location", "") or d.attrs.get("locmach", "") or "(sans localisation)"
            tree.setdefault(plant, {}).setdefault(loc, []).append({
                "reference": effective_label(project, dev),
                "device_id": dev.id,
                "folio": folio_label(project, d),
                "diagram_id": d.id,
                "function": dev.informations.get("function", ""),
            })
    return {
        "plants": [
            {"plant": p, "locations": [{"location": l, "devices": devs} for l, devs in sorted(locs.items())]}
            for p, locs in sorted(tree.items())
        ]
    }


FL_SKIP_LINK_TYPES = ("thumbnail", "next_report", "previous_report")


def function_location_usage(project: Project) -> dict:
    """{(plant, location): device count} with the effective values of
    function_location_tree ("" when neither the element nor its folio has one)."""
    usage: dict = {}
    for d in project.diagrams:
        for dev in d.devices:
            if dev.link_type in FL_SKIP_LINK_TYPES:
                continue
            key = (dev.informations.get("plant", "") or d.attrs.get("plant", ""),
                   dev.informations.get("location", "") or d.attrs.get("locmach", ""))
            usage[key] = usage.get(key, 0) + 1
    return usage


def rename_function_location(project: Project, kind: str, old: str, new: str, plant: str = "",
                             new_plant: Optional[str] = None, all_plants: bool = False) -> dict:
    """Renames (or merges into another) a function "=" (QET's "plant" field) or a location "+".

    kind "plant": every element whose effective function is `old` gets `new`.
    kind "location": every element whose effective location is `old` gets location
    `new` -- whatever its function when `all_plants` (IEC 81346: the two aspects are
    independent), else only in function `plant` (and function `new_plant` when given:
    the location moves to another function).

    Effective values follow function_location_tree: the element's own
    "plant" / "location" information, else its folio's "plant" / "locmach"
    title block field. A folio field is changed only when it carries the old
    value for this very installation; an element that inherited it but must
    keep the old value gets it as its own information, and an element that
    must change but whose folio keeps the old value gets the new one as its
    own information -- so after the change every element's effective
    value is exactly what was asked, and no other element moves.
    Returns {"devices": [...ids], "folios": [...ids], "diff": [...]}."""
    if kind not in ("plant", "location"):
        raise ValueError("kind must be 'plant' or 'location'")
    old, new, plant = (old or "").strip(), (new or "").strip(), (plant or "").strip()
    to_plant = plant if new_plant is None else new_plant.strip()
    if not old:
        raise ValueError("old code must not be empty")
    if not new:
        raise ValueError("new code must not be empty")
    diff, devs_changed, folios_changed = [], [], []

    def matches(pp, ll):
        if kind == "plant":
            return pp == old
        return ll == old and (all_plants or pp == plant)

    for d in project.diagrams:
        fp, fl = d.attrs.get("plant", ""), d.attrs.get("locmach", "")
        nfp, nfl = fp, fl
        if kind == "plant" and fp == old:
            nfp = new
        elif kind == "location" and fl == old and all_plants:
            nfl = new
        elif kind == "location" and fl == old and fp == plant:
            nfp, nfl = to_plant, new  # the folio documents this location: it follows it
        for dev in d.devices:
            own_p, own_l = dev.informations.get("plant", ""), dev.informations.get("location", "")
            pp, ll = own_p or fp, own_l or fl
            if matches(pp, ll):
                tp, tl = (new, ll) if kind == "plant" else (pp if all_plants else to_plant, new)
            else:
                tp, tl = pp, ll
            before, after = {}, {}
            for key, own, folio_new, target in (("plant", own_p, nfp, tp), ("location", own_l, nfl, tl)):
                # an explicit value stays explicit; an inherited one stays inherited when the folio gives it
                want = target if (own or folio_new != target) else ""
                if want != own:
                    before[key], after[key] = own, want
                    if want:
                        dev.informations[key] = want
                    else:
                        dev.informations.pop(key, None)
            if after:
                devs_changed.append(dev.id)
                diff.append({"op": "update", "entity": "Device", "id": dev.id, "before": before, "after": after})
        if (nfp, nfl) != (fp, fl):
            before = {k: v for k, v, n in (("plant", fp, nfp), ("locmach", fl, nfl)) if v != n}
            after = {k: n for k, v, n in (("plant", fp, nfp), ("locmach", fl, nfl)) if v != n}
            d.attrs.update(after)
            folios_changed.append(d.id)
            diff.append({"op": "update", "entity": "Folio", "id": d.id, "before": before, "after": after})
    return {"devices": devs_changed, "folios": folios_changed, "diff": diff}


def to_csv(rows: list, columns: Optional[list] = None, delimiter: str = ";") -> str:
    if not rows:
        return ""
    columns = columns or list(rows[0].keys())
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delimiter, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([", ".join(map(str, v)) if isinstance(v, list) else v for v in (r.get(c, "") for c in columns)])
    return buf.getvalue()
