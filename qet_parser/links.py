"""Cross-references (XRef, master <-> slaves) and folio reports (off-page
connectors, next_report <-> previous_report).

Both are stored the same way in a .qet file: symmetric
<links_uuids><link_uuid uuid="..."/></links_uuids> on each linked
element; what the link *means* comes from each element's definition
link_type (see collection.py). Display formats come from
<newdiagrams><xrefs><xref type="coil|protection|commutator" master_label
slave_label displayhas snapto showpowerctc .../> and <report label=.../>
(QET defaults "%f-%l%c" and "(%f-%l%c)").

Rules enforced here mirror QET's link dialogs:
* a master links to slaves only; a slave has at most one master;
* a folio report links to exactly one report of the *opposite* kind on
  a *different* folio.
"""

from __future__ import annotations

from typing import Optional

from .folio import element_position
from .model import Device, Project, QetParseError

DEFAULT_MASTER_LABEL = "%f-%l%c"
DEFAULT_SLAVE_LABEL = "(%f-%l%c)"
DEFAULT_REPORT_LABEL = "%f-%l%c"


def _by_id(project: Project) -> dict:
    return {dev.id: dev for _, dev in project._all_devices()}


def _dev(project: Project, device_id: str) -> Device:
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    return dev


def xref_settings(project: Project) -> dict:
    """{master type: {attr: value}} from <newdiagrams><xrefs>."""
    out = {}
    nd = project.newdiagrams_xml
    xrefs = nd.find("xrefs") if nd is not None else None
    if xrefs is not None:
        for x in xrefs:
            if x.tag == "xref":
                out[x.get("type", "")] = dict(x.attrib)
    return out


def report_label_format(project: Project) -> str:
    nd = project.newdiagrams_xml
    rep = nd.find("report") if nd is not None else None
    return rep.get("label", DEFAULT_REPORT_LABEL) if rep is not None else DEFAULT_REPORT_LABEL


def master_of(project: Project, slave: Device) -> Optional[Device]:
    by_id = _by_id(project)
    for u in slave.linked_device_uuids:
        d = by_id.get(u)
        if d is not None and d.link_type == "master":
            return d
    return None


def effective_label(project: Project, dev: Device) -> str:
    """A slave shows its master's label in QET."""
    if dev.link_type == "slave":
        m = master_of(project, dev)
        if m is not None:
            return m.reference
    return dev.reference


def get_xrefs(project: Project) -> list:
    settings = xref_settings(project)
    by_id = _by_id(project)
    out = []
    for _, m in project._all_devices():
        if m.link_type != "master":
            continue
        mtype = m.kind_informations.get("type", "")
        s = settings.get(mtype) or settings.get("") or {}
        slave_fmt = s.get("slave_label", DEFAULT_SLAVE_LABEL)
        master_fmt = s.get("master_label", DEFAULT_MASTER_LABEL)
        slaves = []
        for u in m.linked_device_uuids:
            sl = by_id.get(u)
            if sl is None or sl.link_type != "slave":
                continue
            slaves.append({
                "id": sl.id,
                "diagram_id": sl.diagram_id,
                "position": element_position(project, sl, master_fmt),
                "state": sl.kind_informations.get("state", ""),
                "type": sl.kind_informations.get("type", ""),
                "contact_number": sl.kind_informations.get("number", ""),
            })
        out.append({
            "master_id": m.id,
            "label": m.reference,
            "master_type": mtype,
            "diagram_id": m.diagram_id,
            "position": element_position(project, m, DEFAULT_MASTER_LABEL),
            "display": s.get("displayhas", "cross"),
            "slaves": slaves,
            # what each slave prints under itself, e.g. "(3-B4)"
            "slave_reference_text": element_position(project, m, slave_fmt),
            "counts": {
                "NO": sum(1 for x in slaves if x["state"] == "NO"),
                "NC": sum(1 for x in slaves if x["state"] == "NC"),
                "SW": sum(1 for x in slaves if x["state"] == "SW"),
            },
        })
    return out


def link_master_slaves(project: Project, master_id: str, slave_ids: list, replace: bool = False) -> list:
    m = _dev(project, master_id)
    if m.link_type != "master":
        raise QetParseError(f"STRUCTURAL_CONFLICT: device {m.reference or m.id} is '{m.link_type}', not a master")
    max_slaves = m.kind_informations.get("max_slaves")
    linked = []
    for sid in slave_ids:
        s = _dev(project, sid)
        if s.link_type != "slave":
            raise QetParseError(f"STRUCTURAL_CONFLICT: device {s.reference or s.id} is '{s.link_type}', not a slave")
        current = master_of(project, s)
        if current is not None and current.id != m.id:
            if not replace:
                raise QetParseError(
                    f"STRUCTURAL_CONFLICT: slave {s.id} is already linked to master {current.reference or current.id}"
                    " (pass replace=true)"
                )
            unlink(project, s.id, current.id)
        if s.id not in m.linked_device_uuids:
            m.linked_device_uuids.append(s.id)
        if m.id not in s.linked_device_uuids:
            s.linked_device_uuids.append(m.id)
        linked.append(s.id)
    if max_slaves and str(max_slaves).isdigit():
        n = sum(1 for u in m.linked_device_uuids if (d := project._find_device_by_id(u)) and d.link_type == "slave")
        if n > int(max_slaves):
            raise QetParseError(f"STRUCTURAL_CONFLICT: master {m.reference} accepts at most {max_slaves} slaves")
    return linked


def unlink(project: Project, device_id: str, other_id: Optional[str] = None) -> list:
    """Remove the link(s) between device_id and other_id (or all of
    device_id's links). Returns the ids that were unlinked."""
    dev = _dev(project, device_id)
    targets = [other_id] if other_id else list(dev.linked_device_uuids)
    done = []
    for t in targets:
        if t in dev.linked_device_uuids:
            dev.linked_device_uuids.remove(t)
            done.append(t)
        other = project._find_device_by_id(t)
        if other is not None and dev.id in other.linked_device_uuids:
            other.linked_device_uuids.remove(dev.id)
    return done


def get_folio_reports(project: Project) -> list:
    fmt = report_label_format(project)
    by_id = _by_id(project)
    out = []
    for _, r in project._all_devices():
        if r.link_type not in ("next_report", "previous_report"):
            continue
        partner = next((by_id[u] for u in r.linked_device_uuids if u in by_id and by_id[u].link_type in ("next_report", "previous_report")), None)
        out.append({
            "id": r.id,
            "kind": r.link_type,
            "diagram_id": r.diagram_id,
            "position": element_position(project, r, DEFAULT_REPORT_LABEL),
            "label": r.reference,
            "function": r.informations.get("function", ""),
            "linked_to": partner.id if partner else None,
            # the text QET prints on the report: where the other end is
            "report_text": element_position(project, partner, fmt) if partner else "",
        })
    return out


def link_folio_reports(project: Project, report_a: str, report_b: str) -> None:
    a, b = _dev(project, report_a), _dev(project, report_b)
    kinds = {a.link_type, b.link_type}
    if kinds != {"next_report", "previous_report"}:
        raise QetParseError(
            "STRUCTURAL_CONFLICT: a folio report links a next_report to a previous_report "
            f"(got {a.link_type} and {b.link_type})"
        )
    if a.diagram_id == b.diagram_id:
        raise QetParseError("STRUCTURAL_CONFLICT: linked folio reports must be on different folios")
    for r, other in ((a, b), (b, a)):
        existing = [u for u in r.linked_device_uuids if u != other.id]
        if existing:
            raise QetParseError(f"STRUCTURAL_CONFLICT: report {r.id} is already linked to {existing[0]}; unlink it first")
    if b.id not in a.linked_device_uuids:
        a.linked_device_uuids.append(b.id)
    if a.id not in b.linked_device_uuids:
        b.linked_device_uuids.append(a.id)


XREF_KEYS = ("displayhas", "snapto", "offset", "master_label", "slave_label", "showpowerctc",
             "powerprefix", "delayprefix", "switchprefix", "showterminalname")
XREF_TYPES = ("coil", "protection", "commutator")


def set_xref_settings(project: Project, xref_type: str, values: dict) -> dict:
    """QET "Propriétés du projet > Références croisées" for one master type
    (coil, protection, commutator): displayhas cross|contacts, snapto
    bottom|label, offset, master_label / slave_label formats (%f %l %c...),
    showpowerctc, power / delay / switch prefixes. Returns the old values."""
    import xml.etree.ElementTree as ET

    if xref_type not in XREF_TYPES:
        raise QetParseError(f"xref type must be one of {XREF_TYPES}")
    bad = [k for k in values if k not in XREF_KEYS]
    if bad:
        raise QetParseError(f"unknown xref setting(s): {bad}; valid: {list(XREF_KEYS)}")
    if "displayhas" in values and values["displayhas"] not in ("cross", "contacts"):
        raise QetParseError("displayhas must be 'cross' or 'contacts'")
    if "snapto" in values and values["snapto"] not in ("bottom", "label"):
        raise QetParseError("snapto must be 'bottom' or 'label'")
    if project.newdiagrams_xml is None:
        project.newdiagrams_xml = ET.Element("newdiagrams")
        if "newdiagrams" not in project.top_level_order:
            project.top_level_order.insert(min(1, len(project.top_level_order)), "newdiagrams")
    nd = project.newdiagrams_xml
    xrefs = nd.find("xrefs")
    if xrefs is None:
        xrefs = ET.SubElement(nd, "xrefs")
    node = next((x for x in xrefs if x.tag == "xref" and x.get("type") == xref_type), None)
    if node is None:
        node = ET.SubElement(xrefs, "xref", {"type": xref_type, "displayhas": "cross", "snapto": "bottom",
                                              "showpowerctc": "true", "master_label": DEFAULT_MASTER_LABEL,
                                              "slave_label": DEFAULT_SLAVE_LABEL, "offset": "0"})
    before = {k: node.get(k) for k in values}
    for k, v in values.items():
        node.set(k, ("true" if v else "false") if isinstance(v, bool) else str(v))
    return before
