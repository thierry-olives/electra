"""Element-level edits beyond create/connect/rename: element
informations (QET's "Informations" tab), placement, label prefix and
freeze, lifecycle status, and component selection (part data)."""

from __future__ import annotations

from typing import Optional

from .infos import validate_element_info
from .model import Device, Project, QetParseError

STATUSES = ("draft", "validated", "obsolete")
PART_FIELDS = (
    "manufacturer", "manufacturer_reference", "designation", "description",
    "supplier", "unity", "quantity", "machine_manufacturer_reference",
    "model", "category", "voltage_rating", "current_rating",
)


def _dev(project: Project, device_id: str) -> Device:
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    return dev


def set_element_informations(project: Project, device_id: str, informations: dict, allow_custom: bool = False) -> dict:
    """Upsert element informations; a None/"" value clears the key.
    Returns the previous values of the touched keys."""
    dev = _dev(project, device_id)
    for k, v in informations.items():
        err = validate_element_info(k, "" if v is None else str(v), allow_custom=allow_custom)
        if err:
            raise QetParseError(err)
    before = {k: dev.informations.get(k) for k in informations}
    new = dict(dev.informations)
    for k, v in informations.items():
        if v is None or v == "":
            new.pop(k, None)
        else:
            new[k] = str(v)
    dev.informations = new
    return before


def update_device(
    project: Project,
    device_id: str,
    x: Optional[float] = None,
    y: Optional[float] = None,
    orientation: Optional[int] = None,
    prefix: Optional[str] = None,
    freeze_label: Optional[bool] = None,
    status: Optional[str] = None,
    drop_paths: bool = True,
) -> dict:
    dev = _dev(project, device_id)
    before = {}
    if orientation is not None and orientation not in (0, 1, 2, 3):
        raise QetParseError("orientation must be 0, 1, 2 or 3 (x 90 degrees)")
    if status is not None and status not in STATUSES:
        raise QetParseError(f"status must be one of {STATUSES}")
    for name, value in (("x", x), ("y", y), ("orientation", orientation), ("prefix", prefix),
                        ("freeze_label", freeze_label), ("status", status)):
        if value is not None:
            before[name] = getattr(dev, name)
            setattr(dev, name, value)
    if drop_paths and any(k in before and before[k] != getattr(dev, k) for k in ("x", "y", "orientation")):
        _drop_stale_paths(project, dev)
    return before


def _drop_stale_paths(project: Project, dev: Device) -> None:
    """A moved/rotated element invalidates the saved <segment> path of
    its conductors. Drop it so QET (and layout.py) route them again --
    exactly what QET does itself when segments don't match the ends."""
    diagram = project._diagram_of(dev.diagram_id)
    local = {t.id for t in dev.terminals}
    for c in diagram.conductors:
        if c.terminal1_id in local or c.terminal2_id in local:
            c.passthrough_children = [ch for ch in c.passthrough_children if ch.tag != "segment"]


def select_component(project: Project, device_id: str, part: dict, part_id: Optional[str] = None, validate: bool = False) -> dict:
    """Assign a real part to a device: writes QET's part informations
    (manufacturer, manufacturer_reference, designation, supplier...)
    and Electra's part_id; validate=True also moves the device to
    'validated'."""
    dev = _dev(project, device_id)
    unknown = [k for k in part if k not in PART_FIELDS]
    if unknown:
        raise QetParseError(f"unknown part field(s): {unknown}; valid: {list(PART_FIELDS)}")
    if not (part.get("manufacturer_reference") or part_id):
        raise QetParseError("a component needs at least manufacturer_reference or part_id")
    before = set_element_informations(project, device_id, part)
    before["part_id"] = dev.part_id
    dev.part_id = part_id or f"{part.get('manufacturer', '')}:{part.get('manufacturer_reference', '')}"
    if validate:
        before["status"] = dev.status
        dev.status = "validated"
    return before



def next_free_designation(project: Project, ref: str) -> str:
    """K1 -> K2 (or K3... if taken); "" stays ""; no trailing number -> ref2."""
    import re

    if not ref:
        return ""
    used = {d.reference for _, d in project._all_devices()}
    m = re.match(r"^(.*?)(\d+)$", ref)
    stem, n = (m.group(1), int(m.group(2))) if m else (ref, 1)
    while True:
        n += 1
        cand = f"{stem}{n}"
        if cand not in used:
            return cand


def duplicate_device(project: Project, device_id: str, dx: float = 40, dy: float = 0,
                     diagram_id: Optional[str] = None, label: Optional[str] = None) -> Device:
    """QET's copy/paste (Ctrl+D): same symbol, orientation, prefix and
    element informations, placed at an offset; new terminals (no
    conductors, no cross-reference links are copied). The label gets the
    next free designation (K1 -> K2) so the copy never creates a
    duplicate-designation DRC error; a frozen label is kept frozen."""
    src = _dev(project, device_id)
    target = diagram_id or src.diagram_id
    infos = {k: v for k, v in src.informations.items() if k not in ("label", "formula")}
    new_label = label if label is not None else next_free_designation(project, src.reference)
    definition = project.definition_of(src)
    dev = project.create_device(
        target, src.qet_type, x=src.x + dx, y=src.y + dy, z=src.z, orientation=src.orientation,
        n_terminals=None if definition is not None else len(src.terminals),
        label=new_label or None, informations=infos,
    )
    if definition is None:  # keep the source's terminal names / geometry
        for t_new, t_src in zip(dev.terminals, src.terminals):
            t_new.name, t_new.number = t_src.name, t_src.number
            t_new.x, t_new.y, t_new.orientation = t_src.x, t_src.y, t_src.orientation
            t_new.kind, t_new.uuid = t_src.kind, t_src.uuid
        dev.link_type = src.link_type
        dev.kind_informations = dict(src.kind_informations)
    dev.prefix = src.prefix
    dev.freeze_label = src.freeze_label
    dev.extra_attrs = {k: v for k, v in src.extra_attrs.items()}
    from .element_texts import copy_texts

    copy_texts(src, dev)  # same text layout (label placement...) as QET's copy
    return dev



# ---- multi-selection (QET: rubber-band / Ctrl+click, then Suppr / Ctrl+D) --


def _unique(ids) -> list:
    out = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


def delete_devices(project: Project, device_ids: list, cascade: bool = True) -> dict:
    """Delete several devices at once (their conductors too when cascade,
    and every cross-reference / report link pointing at them)."""
    from .links import unlink

    ids = _unique(device_ids)
    for i in ids:
        _dev(project, i)  # all must exist before anything changes
    n_cond = 0
    for i in ids:
        dev = _dev(project, i)
        diagram = project._diagram_of(dev.diagram_id)
        local = {t.id for t in dev.terminals}
        n_cond += sum(1 for c in diagram.conductors if c.terminal1_id in local or c.terminal2_id in local)
        unlink(project, i)
        project.delete_device(i, cascade=cascade)
    return {"devices": len(ids), "conductors": n_cond}


def duplicate_devices(project: Project, device_ids: list, dx: float = 40, dy: float = 0) -> list:
    """Copy a group of devices by the same offset, like QET's copy/paste of
    a selection: the conductors running *between* two selected devices are
    copied too (with their properties; their path is re-routed), and a
    cross-reference link between two selected devices is re-created
    between the copies. Each copy gets the next free designation."""
    import copy as _copy

    from .model import Conductor
    import uuid as _uuid

    ids = _unique(device_ids)
    srcs = [_dev(project, i) for i in ids]
    mapping, term_map = {}, {}
    for src in srcs:
        new = duplicate_device(project, src.id, dx, dy)
        mapping[src.id] = new
        for t_old, t_new in zip(src.terminals, new.terminals):
            term_map[(src.id, t_old.id)] = t_new.id
    # conductors fully inside the selection (same folio)
    for src in srcs:
        diagram = project._diagram_of(src.diagram_id)
        for c in list(diagram.conductors):
            if c.device1_id == src.id and c.device2_id in mapping and c.device2_id != "":
                a = term_map.get((c.device1_id, c.terminal1_id))
                b = term_map.get((c.device2_id, c.terminal2_id))
                if a is None or b is None:
                    continue
                nc = Conductor(
                    id=f"{a}-{b}", diagram_id=diagram.id, terminal1_id=a, terminal2_id=b,
                    conductor_type=c.conductor_type, num=c.num, cable=c.cable,
                    attrs=_copy.deepcopy(c.attrs),
                    passthrough_children=[ch for ch in _copy.deepcopy(c.passthrough_children) if ch.tag != "segment"],
                    device1_id=mapping[c.device1_id].id, device2_id=mapping[c.device2_id].id,
                )
                diagram.conductors.append(nc)
    # links (xref / reports) between two selected devices
    for src in srcs:
        for u in src.linked_device_uuids:
            if u in mapping and mapping[u].id not in mapping[src.id].linked_device_uuids:
                mapping[src.id].linked_device_uuids.append(mapping[u].id)
    return [(src, mapping[src.id]) for src in srcs]


def move_devices(project: Project, moves: list) -> list:
    """moves = [{"device_id", "x", "y", "orientation"?}, ...] in one go.

    A conductor whose two ends are translated by the SAME offset (both
    elements moved together, none rotated) keeps its saved path -- moving
    a whole selection translates the wiring as drawn, as QET does. The
    path of a conductor with only one moved end, or a rotated end, is
    dropped and routed again."""
    out, delta = [], {}
    for m in moves:
        if not isinstance(m, dict) or "device_id" not in m:
            raise QetParseError("each move needs device_id (and x/y and/or orientation)")
        before = update_device(project, m["device_id"], x=m.get("x"), y=m.get("y"),
                               orientation=m.get("orientation"), drop_paths=False)
        dev = _dev(project, m["device_id"])
        rotated = "orientation" in before and before["orientation"] != dev.orientation
        delta[dev.id] = (None if rotated else
                         (dev.x - before.get("x", dev.x), dev.y - before.get("y", dev.y)))
        out.append((m["device_id"], before))
    moved = {d for d, v in delta.items() if v != (0, 0)}
    for diagram in project.diagrams:
        for c in diagram.conductors:
            if c.device1_id not in moved and c.device2_id not in moved:
                continue
            d1 = delta.get(c.device1_id, (0, 0))
            d2 = delta.get(c.device2_id, (0, 0))
            if d1 is None or d2 is None or d1 != d2:
                c.passthrough_children = [ch for ch in c.passthrough_children if ch.tag != "segment"]
    return out


def is_internal_wire(project: Project, cond) -> bool:
    """True for a conductor joining two terminals of the SAME element and
    drawn entirely inside that element's outline (it shorts the element:
    e.g. the two sides of a terminal joined straight through the box)."""
    from .layout import conductor_points

    if not cond.device1_id or cond.device1_id != cond.device2_id:
        return False
    dev = project._find_device_by_id(cond.device1_id)
    d = project.definition_of(dev) if dev is not None else None
    if d is None or d.xml is None or not d.width:
        return False
    terms = {t.id: (dev, t) for t in dev.terminals}
    pts = conductor_points(cond, terms)
    if not pts:
        return False
    xs, ys = [], []
    for x, y in ((-d.hotspot_x, -d.hotspot_y), (d.width - d.hotspot_x, d.height - d.hotspot_y)):
        for _ in range(dev.orientation % 4):
            x, y = -y, x
        xs.append(dev.x + x)
        ys.append(dev.y + y)
    x0, x1, y0, y1 = min(xs) - 1, max(xs) + 1, min(ys) - 1, max(ys) + 1
    return all(x0 <= px <= x1 and y0 <= py <= y1 for px, py in pts)
