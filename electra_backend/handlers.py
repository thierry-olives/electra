"""Tool handlers: the only code that turns a validated tool call into
calls on qet_parser's domain modules.

* QUERY handlers: fn(project, params) -> JSON-able data. Read-only.
* MUTATION handlers: fn(project, params) -> {"data", "diff", "scope",
  "changes"} and run on the pipeline's *scratch copy* of the project;
  a raised QetParseError (STRUCTURAL_CONFLICT / not found) aborts the
  command with no Revision. "changes" is the number of entities touched,
  used by the pipeline for bulk-change approval.
"""

from __future__ import annotations

import functools

from qet_parser import annotations, element_texts, fragments, junctions
from qet_parser import autonum, collection, elements, folio, layout, links, potentials, search as S, tables, terminal_strips
from qet_parser.folio import grid_position
from qet_parser.infos import CONDUCTOR_PROPERTY_KEYS
from qet_parser.model import Device, Project, QetParseError, Terminal


# ---------------------------------------------------------------- dicts


def device_to_dict(d: Device, project: Project = None) -> dict:
    out = {
        "id": d.id,
        "diagram_id": d.diagram_id,
        "qet_type": d.qet_type,
        "type_guess": d.type_guess,
        "link_type": d.link_type,
        "reference": d.reference,
        "x": d.x,
        "y": d.y,
        "orientation": d.orientation,
        "status": d.status,
        "part_id": d.part_id,
        "terminals": [t.id for t in d.terminals],
        "linked_device_uuids": list(d.linked_device_uuids),
    }
    if project is not None:
        try:
            diagram = project._diagram_of(d.diagram_id)
            pos = grid_position(diagram, d.x, d.y)
            out["position"] = f"{folio.folio_label(project, diagram)}-{pos['text']}" if pos else None
        except QetParseError:
            out["position"] = None
    return out


def terminal_to_dict(t: Terminal) -> dict:
    return {"id": t.id, "device_id": t.device_id, "name": t.name, "number": t.number, "uuid": t.uuid, "kind": t.kind}


def conductor_to_dict(c) -> dict:
    return {
        "id": c.id,
        "diagram_id": c.diagram_id,
        "terminal1_id": c.terminal1_id,
        "terminal2_id": c.terminal2_id,
        "device1_id": c.device1_id,
        "device2_id": c.device2_id,
        "num": c.num,
        "type": c.conductor_type,
        "cable": c.cable,
        "function": c.attrs.get("function", ""),
        "tension_protocol": c.attrs.get("tension_protocol", ""),
        "conductor_color": c.attrs.get("conductor_color", ""),
        "conductor_section": c.attrs.get("conductor_section", ""),
        "bus": c.attrs.get("bus", ""),
        "formula": c.attrs.get("formula", ""),
        # every other QET conductor attribute (drawing, text...): the editor reads them
        "attrs": {k: v for k, v in c.attrs.items() if k not in ("function", "tension_protocol", "conductor_color",
                                                                "conductor_section", "bus", "formula")},
    }


def resolve_terminal(project: Project, spec: dict) -> Terminal:
    device_id = spec.get("device_id")
    terminal_id = spec.get("terminal_id")
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    for t in dev.terminals:
        if t.id == terminal_id or (t.uuid and t.uuid == terminal_id):
            return t
    raise QetParseError(f"no such terminal: {terminal_id} on device {device_id}")


def _dev(project, device_id) -> Device:
    dev = project._find_device_by_id(device_id)
    if dev is None:
        raise QetParseError(f"no such device: {device_id}")
    return dev


def _cond(project, conductor_id):
    for _, c in project._all_conductors():
        if c.id == conductor_id:
            return c
    raise QetParseError(f"no such conductor: {conductor_id}")


# ---------------------------------------------------------------- queries


def q_get_device(p, a):
    dev = _dev(p, a["device_id"])
    out = device_to_dict(dev, p)
    definition = p.definition_of(dev)
    out.update({
        "informations": dict(dev.informations),
        "kind_informations": dict(dev.kind_informations),
        "prefix": dev.prefix,
        "freeze_label": dev.freeze_label,
        "symbol_name": definition.display_name() if definition else None,
        "effective_label": links.effective_label(p, dev),
        "terminals": [terminal_to_dict(t) for t in dev.terminals],
        "connections": [conductor_to_dict(c) for c in p.find_connections(device_id=dev.id)],
    })
    if dev.link_type == "slave":
        m = links.master_of(p, dev)
        out["master_id"] = m.id if m else None
    return out


def q_find_device(p, a):
    link_type = a.pop("link_type", None)
    devs = p.find_device(**a)
    if link_type:
        devs = [d for d in devs if d.link_type == link_type]
    return [device_to_dict(d, p) for d in devs]


def q_get_bom(p, a):
    group_by = a.get("group_by", "type_guess")
    if group_by == "part":
        return tables.bill_of_materials(p)
    if group_by not in ("type_guess", "qet_type"):
        raise TypeError("group_by must be 'part', 'type_guess' or 'qet_type'")
    return p.get_bom(group_by=group_by)


def q_list_potentials(p, a):
    out = []
    for pot in potentials.compute_potentials(p):
        if a.get("diagram_id") and a["diagram_id"] not in pot["diagram_ids"]:
            continue
        out.append(potentials.potential_to_dict(p, pot))
    return out


def q_get_potential(p, a):
    return potentials.potential_to_dict(p, potentials.potential_of_conductor(p, a["conductor_id"]))


def q_get_folio(p, a):
    d = p._diagram_of(a["diagram_id"])
    out = folio.folio_to_dict(p, d)
    out["titleblock_variables"] = folio.titleblock_variables(p, d)
    return out


def q_get_grid_position(p, a):
    d = p._diagram_of(a["diagram_id"])
    pos = grid_position(d, a["x"], a["y"])
    return {"cell": pos["text"] if pos else None, "row": pos["row"] if pos else None,
            "column": pos["column"] if pos else None,
            "xref": f"{folio.folio_label(p, d)}-{pos['text']}" if pos else None}


def q_list_element_types(p, a):
    out = []
    for d in p.definitions.values():
        if a.get("link_type") and d.link_type != a["link_type"]:
            continue
        if a.get("text") and a["text"].lower() not in (d.type_uri + " " + " ".join(d.names.values())).lower():
            continue
        out.append(d.to_dict())
    return out


def q_trace_impact(p, a):
    if not a.get("device_id") and not a.get("conductor_id"):
        raise TypeError("give device_id or conductor_id")
    pots = potentials.compute_potentials(p)
    touched_pots = []
    linked = []
    if a.get("conductor_id"):
        touched_pots.append(potentials.potential_of_conductor(p, a["conductor_id"], pots))
        root = None
    else:
        root = _dev(p, a["device_id"])
        keys = {(root.diagram_id, t.id) for t in root.terminals}
        touched_pots = [x for x in pots if keys & set(x["terminals"])]
        by_id = {d.id: d for _, d in p._all_devices()}
        linked = [device_to_dict(by_id[u], p) for u in root.linked_device_uuids if u in by_id]
    devices, folios_ = set(), set()
    for x in touched_pots:
        for c in x["conductors"]:
            devices.update(i for i in (c.device1_id, c.device2_id) if i)
        folios_.update(x["diagram_ids"])
    if root is not None:
        devices.discard(root.id)
        folios_.add(root.diagram_id)
    folios_.update(l["diagram_id"] for l in linked)
    return {
        "potentials": [potentials.potential_to_dict(p, x) for x in touched_pots],
        "connected_devices": [device_to_dict(_dev(p, i), p) for i in sorted(devices)],
        "linked_devices": linked,
        "diagram_ids": sorted(folios_),
        "conductor_count": sum(len(x["conductors"]) for x in touched_pots),
    }


QUERY_HANDLERS = {
    "get_project": lambda p, a: p.get_project(),
    "find_device": q_find_device,
    "get_device": q_get_device,
    "find_terminal": lambda p, a: [terminal_to_dict(t) for t in p.find_terminal(**a)],
    "find_unconnected_terminals": lambda p, a: [terminal_to_dict(t) for t in p.find_unconnected_terminals()],
    "find_connections": lambda p, a: [conductor_to_dict(c) for c in p.find_connections(
        device_id=a.get("device_id"), terminal=resolve_terminal(p, a["terminal"]) if a.get("terminal") else None)],
    "get_bom": q_get_bom,
    "get_nomenclature": lambda p, a: tables.nomenclature(p, a.get("include_non_bom", False), a.get("columns")),
    "get_summary": lambda p, a: tables.summary(p),
    "get_wiring_list": lambda p, a: tables.wiring_list(p, a.get("diagram_id")),
    "list_potentials": q_list_potentials,
    "get_potential": q_get_potential,
    "get_conductor_list": lambda p, a: tables.conductor_list(p),
    "list_folios": lambda p, a: [folio.folio_to_dict(p, d) for d in p.diagrams],
    "get_folio": q_get_folio,
    "get_grid_position": q_get_grid_position,
    "get_device_texts": lambda p, a: q_get_device_texts(p, a),
    "get_distribution_links": lambda p, a: q_get_distribution_links(p, a),
    "list_project_symbols": lambda p, a: __import__("qet_parser.element_editor", fromlist=["x"]).list_symbols(p),
    "get_cad_export_info": lambda p, a: _cad_export_info(p, a),
    "get_synoptic": lambda p, a: q_get_synoptic(p, a),
    "get_symbol": lambda p, a: __import__("qet_parser.element_editor", fromlist=["x"]).get_symbol(p, a["uri"]),
    "get_xref_settings": lambda p, a: links.xref_settings(p),
    "get_counterparts": lambda p, a: q_get_counterparts(p, a),
    "get_folio_layout": lambda p, a: layout.get_folio_layout(p, a["diagram_id"]),
    "get_new_folio_defaults": lambda p, a: folio.get_new_folio_defaults(p),
    "get_project_properties": lambda p, a: {"title": p.title, "properties": folio.project_properties(p)},
    "list_element_types": q_list_element_types,
    "list_references": lambda p, a: tables.reference_list(p),
    "get_function_location_tree": lambda p, a: tables.function_location_tree(p),
    "get_xrefs": lambda p, a: links.get_xrefs(p),
    "get_folio_reports": lambda p, a: links.get_folio_reports(p),
    "get_terminal_strips": lambda p, a: terminal_strips.terminal_strips(p, a.get("strip")),
    "search": lambda p, a: S.search(p, **a),
    "list_autonum_rules": lambda p, a: autonum.list_rules(p),
    "trace_impact": q_trace_impact,
    "copy_devices": lambda p, a: fragments.copy_fragment(p, a["device_ids"]),
}


# -------------------------------------------------------------- mutations


def _out(data, diff, scope=None, changes=1):
    return {"data": data, "diff": diff, "scope": scope, "changes": changes}


def _ids_scope(ids):
    return {"entity_ids": list(ids)} if ids else None


MAX_PLACEHOLDER_TERMINALS = 64


def m_create_device(p, a):
    n = a.get("n_terminals")
    if n is not None and not 0 <= n <= MAX_PLACEHOLDER_TERMINALS:
        raise ValueError(f"n_terminals must be between 0 and {MAX_PLACEHOLDER_TERMINALS}")
    if _auto_embed(p, a.get("qet_type")) and str(a.get("qet_type")).startswith("embed://import/"):
        a = {k: v for k, v in a.items() if k != "n_terminals"}  # the real terminals come from the definition
    dev = p.create_device(**a)
    d = device_to_dict(dev, p)
    return _out(d, [{"op": "create", "entity": "Device", "id": dev.id, "after": d}], {"device_id": dev.id})


def _refuse_internal(p, conds, a):
    """No wire inside an element's own outline (it would short it), unless
    the caller asks for a jumper on purpose (allow_internal=true)."""
    if a.get("allow_internal"):
        return
    for c in conds:
        if elements.is_internal_wire(p, c):
            p.disconnect(c)
            dev = p._find_device_by_id(c.device1_id)
            raise QetParseError(f"STRUCTURAL_CONFLICT: this wire would join two terminals of {dev.reference or 'the same element'} "
                                "inside its outline (a short). Draw a jumper on purpose with allow_internal=true.")


def m_connect(p, a):
    cond = p.connect(resolve_terminal(p, a["terminal_a"]), resolve_terminal(p, a["terminal_b"]))
    _refuse_internal(p, [cond], a)
    d = conductor_to_dict(cond)
    return _out(d, [{"op": "create", "entity": "Conductor", "id": cond.id, "after": d}], {"diagram_id": cond.diagram_id})


def _tidy_diff(p, touched):
    """Tidy the junctions left useless by a deletion; diff entries + data."""
    diff, info = [], []
    for t in junctions.tidy_junctions(p, touched):
        j = t["junction"]
        diff.append({"op": "delete", "entity": "Device", "id": j.id, "before": {"qet_type": j.qet_type, "x": j.x, "y": j.y,
                                                                                "reason": "junction " + t["action"]}})
        diff += [{"op": "delete", "entity": "Conductor", "id": c.id, "before": conductor_to_dict(c)} for c in t["conductors_removed"]]
        if t["conductor_created"] is not None:
            d = conductor_to_dict(t["conductor_created"])
            diff.append({"op": "create", "entity": "Conductor", "id": d["id"], "after": d})
        info.append({"junction_id": j.id, "action": t["action"],
                     "conductor_id": t["conductor_created"].id if t["conductor_created"] is not None else None})
    return diff, info


def m_disconnect(p, a):
    cond = _cond(p, a["conductor_id"])
    before = conductor_to_dict(cond)
    touched = junctions.junctions_touched(p, conductors=[cond])
    p.disconnect(cond)
    tdiff, tinfo = _tidy_diff(p, touched)
    data = {"disconnected": cond.id}
    if tinfo:
        data["junctions"] = tinfo
    return _out(data, [{"op": "delete", "entity": "Conductor", "id": cond.id, "before": before}] + tdiff,
                {"diagram_id": cond.diagram_id})


def m_generate_distribution(p, a):
    from .distribution.generator import generate_distribution

    spec = {k: a.get(k) for k in ("title", "source", "incomer", "busbar", "feeders", "conductors") if a.get(k) is not None}
    res = generate_distribution(p, spec, a.get("diagram_id"))
    d = p._diagram_of(res["diagram_id"])
    diff, ndev, ncond, stack = [], 0, 0, [res]
    while stack:  # this folio and the sub-boards' folios (cascade)
        r = stack.pop(0)
        sd = p._diagram_of(r["diagram_id"])
        devs = [device_to_dict(x, p) for x in r["devices"]]
        conds = [conductor_to_dict(c) for c in r["conductors"]]
        diff += ([{"op": "create", "entity": "Folio", "id": sd.id, "after": {"title": sd.title, "type": "distribution"}}]
                 + [{"op": "create", "entity": "Device", "id": x["id"], "after": x} for x in devs]
                 + [{"op": "create", "entity": "Conductor", "id": c["id"], "after": c} for c in conds])
        ndev, ncond = ndev + len(devs), ncond + len(conds)
        stack += r.get("children") or []
    data = {"diagram_id": d.id, "folio": folio.folio_to_dict(p, d), "feeders": res["feeders"],
            "diagram_ids": res["diagram_ids"], "devices": ndev, "conductors": ncond}
    # DRC scope: every device created, on this folio AND the sub-boards' folios
    created = [op["id"] for op in diff if op["entity"] == "Device"]
    return _out(data, diff, {"diagram_id": d.id, "entity_ids": created}, changes=ndev + ncond)


def m_generate_synoptic(p, a):
    from qet_parser import synoptic

    did = a.get("diagram_id")
    if did and not synoptic.synoptic_kind(p._diagram_of(did)) and (p._diagram_of(did).devices or p._diagram_of(did).conductors):
        raise QetParseError("STRUCTURAL_CONFLICT: a synoptic is drawn on its own folio (give a synoptic or an empty folio)")
    kind = a.get("kind") or (synoptic.synoptic_kind(p._diagram_of(did)) if did else None) or "architecture"
    res = synoptic.generate_synoptic(p, kind, did, a.get("title"), a.get("position"), bool(a.get("reset_layout")))
    d = p._diagram_of(res["diagram_id"])
    an = res["analysis"]
    data = {"diagram_id": d.id, "kind": kind, "created": res["created"], "folio": folio.folio_to_dict(p, d),
            "blocks": [{"key": b["key"], "label": b["label"], "devices": len(b["devices"]), "refs": b["refs"][:20],
                        "strips": b["strips"], "folios": b["folios"]} for b in an["blocks"]],
            "links": an["links"]}
    diff = [{"op": "create" if res["created"] else "update", "entity": "Folio", "id": d.id,
             "after": {"title": d.title, "type": "synoptic", "kind": kind, "blocks": len(an["blocks"]), "links": len(an["links"])}}]
    return _out(data, diff, {"diagram_id": d.id}, changes=1)


def m_move_synoptic_block(p, a):
    from qet_parser import synoptic

    res = synoptic.move_block(p, a["diagram_id"], a["block"], a["x"], a["y"])
    d = p._diagram_of(a["diagram_id"])
    return _out({"diagram_id": d.id, "block": a["block"], "x": res["after"][0], "y": res["after"][1],
                 "blocks": synoptic.synoptic_map(d)},
                [{"op": "update", "entity": "SynopticBlock", "id": f"{d.id}:{a['block']}",
                  "before": {"position": list(res["before"]) if res["before"] else None}, "after": {"position": list(res["after"])}}],
                {"diagram_id": d.id})


def q_get_synoptic(p, a):
    from qet_parser import synoptic

    if a.get("diagram_id") and a.get("block"):
        d = p._diagram_of(a["diagram_id"])
        return synoptic.block_targets(p, synoptic.synoptic_kind(d) or a.get("kind") or "architecture", a["block"])
    if a.get("diagram_id"):
        d = p._diagram_of(a["diagram_id"])
        return {"kind": synoptic.synoptic_kind(d), "blocks": synoptic.synoptic_map(d)}
    an = synoptic.analyse(p, a.get("kind") or "architecture")
    return {"kind": an["kind"], "blocks": [{"key": b["key"], "label": b["label"], "devices": len(b["devices"]),
                                            "refs": b["refs"], "strips": b["strips"], "folios": b["folios"]} for b in an["blocks"]],
            "links": an["links"]}


def m_set_xref_settings(p, a):
    before = links.set_xref_settings(p, a["type"], a["settings"])
    return _out(links.xref_settings(p), [{"op": "update", "entity": "Project", "id": "xref_settings:" + a["type"],
                                          "before": before, "after": a["settings"]}])


def m_save_symbol(p, a):
    from qet_parser import element_editor as EE

    res = EE.save_symbol(p, a["uri"], a["symbol"], bool(a.get("drop_connections")))
    n = res["instances"]["devices"]
    return _out({"uri": a["uri"], "symbol": res["after"], "instances": res["instances"]},
                [{"op": "update", "entity": "Symbol", "id": a["uri"], "before": {"parts": len(res["before"]["parts"])},
                  "after": {"parts": len(res["after"]["parts"]), "instances": n}}], None, changes=1 + n)


def m_create_symbol(p, a):
    from qet_parser import element_editor as EE

    uri = EE.create_symbol(p, a["name"], a.get("symbol"), a.get("copy_of"))
    return _out({"uri": uri, "symbol": EE.get_symbol(p, uri)},
                [{"op": "create", "entity": "Symbol", "id": uri, "after": {"name": a["name"]}}])


def m_delete_symbol(p, a):
    from qet_parser import element_editor as EE

    before = EE.delete_symbol(p, a["uri"])
    return _out({"deleted": a["uri"]}, [{"op": "delete", "entity": "Symbol", "id": a["uri"],
                                          "before": {"names": before["names"]}}])


def m_embed_catalog_symbol(p, a):
    from qet_parser import element_editor as EE

    uri = a["uri"]
    entry = _catalog_entry(uri)
    if entry is None and uri not in p.definitions:
        raise QetParseError(f"not in the symbol catalog: {uri}")
    res = EE.embed_from_catalog(p, uri, entry or {})
    n = (res["instances"] or {}).get("devices", 0)
    diff = [{"op": "create", "entity": "Symbol", "id": uri, "after": {"instances": n}}] if res["embedded"] else []
    return _out(res, diff, None, changes=(1 + n) if res["embedded"] else 0)


def m_change_device_symbol(p, a):
    from qet_parser import element_editor as EE

    before = EE.change_device_symbol(p, a["device_id"], a["uri"])
    dev = _dev(p, a["device_id"])
    return _out(device_to_dict(dev, p), [{"op": "update", "entity": "Device", "id": dev.id, "before": before,
                                          "after": {"qet_type": a["uri"]}}], {"device_id": dev.id})


def m_set_folio_type(p, a):
    from qet_parser import distribution, singleline

    kind = a["type"]
    before = distribution.set_folio_kind(p, a["diagram_id"], kind)
    d = p._diagram_of(a["diagram_id"])
    diff = [{"op": "update", "entity": "Folio", "id": d.id, "before": {"type": before}, "after": {"type": kind}}]
    changed = 0
    if a.get("conductors") and kind == distribution.DISTRIBUTION:
        for c in d.conductors:
            b = singleline.set_singleline(c, a["conductors"])
            diff.append({"op": "update", "entity": "Conductor", "id": c.id, "before": b,
                         "after": {"type": "single", "singleline": singleline.get_singleline(c)}})
            changed += 1
    data = folio.folio_to_dict(p, d)
    data["singleline_wires"] = changed
    return _out(data, diff, {"diagram_id": d.id}, changes=1 + changed)


def q_get_distribution_links(p, a):
    """The links, each with "places": {device_id: {diagram_id, folio, position}} -- where to go."""
    from qet_parser import distribution
    from qet_parser.folio import element_position

    links = distribution.distribution_links(p)
    titles = {d.id: (i + 1, d.title or "") for i, d in enumerate(p.diagrams)}
    for link in links:
        places = {}
        for did in link["distribution"] + link["schematic"]:
            dev = p._find_device_by_id(did)
            if dev is None:
                continue
            n, title = titles.get(dev.diagram_id, (0, ""))
            places[did] = {"diagram_id": dev.diagram_id, "folio": f"{n}. {title}".strip(),
                           "position": element_position(p, dev, "%f-%l%c")}
        link["places"] = places
    return links


def q_get_counterparts(p, a):
    from qet_parser import distribution

    return [device_to_dict(_dev(p, i), p) for i in distribution.counterparts(p, a["device_id"])]


def m_set_conductor_singleline(p, a):
    from qet_parser import singleline

    ids = list(dict.fromkeys(([a["conductor_id"]] if a.get("conductor_id") else []) + list(a.get("conductor_ids") or [])))
    if not ids:
        raise TypeError("give conductor_id or conductor_ids")
    diff, out = [], []
    for cid in ids:
        c = _cond(p, cid)
        before = singleline.set_singleline(c, a.get("conductors"), a.get("phases"), a.get("neutral"), a.get("pe"),
                                           a.get("pen"), single=a.get("single", True) is not False)
        after = {"type": c.conductor_type, "singleline": singleline.get_singleline(c)}
        diff.append({"op": "update", "entity": "Conductor", "id": c.id, "before": before, "after": after})
        out.append({"id": c.id, **after})
    return _out(out, diff, None, changes=len(out))


def m_connect_to_conductor(p, a):
    res = junctions.connect_to_conductor(p, resolve_terminal(p, a["terminal"]), a["conductor_id"], a.get("x"), a.get("y"))
    _refuse_internal(p, res["conductors"], a)
    j = res["junction"]
    halves = [conductor_to_dict(c) for c in res["conductors"]]
    data = {"junction_id": j.id, "point": res["point"], "conductors": halves, "removed": res["removed"].id,
            "branch_id": halves[2]["id"]}
    diff = ([{"op": "delete", "entity": "Conductor", "id": res["removed"].id, "before": conductor_to_dict(res["removed"])},
             {"op": "create", "entity": "Device", "id": j.id, "after": device_to_dict(j, p)}]
            + [{"op": "create", "entity": "Conductor", "id": d["id"], "after": d} for d in halves])
    return _out(data, diff, {"diagram_id": j.diagram_id}, changes=1)


def m_delete_device(p, a):
    dev = _dev(p, a["device_id"])
    before = device_to_dict(dev, p)
    links.unlink(p, dev.id)  # no dangling cross-references left behind
    touched = junctions.junctions_touched(p, devices=[dev])
    p.delete_device(dev.id, cascade=a.get("cascade", False))
    tdiff, _ = _tidy_diff(p, touched)
    return _out({"deleted": dev.id}, [{"op": "delete", "entity": "Device", "id": dev.id, "before": before}] + tdiff,
                {"diagram_id": dev.diagram_id})


def m_rename_reference(p, a):
    old = p.rename_reference(a["device_id"], a["new_designation"])
    return _out(
        {"device_id": a["device_id"], "old_designation": old, "new_designation": a["new_designation"]},
        [{"op": "update", "entity": "Reference", "id": a["device_id"], "before": {"designation": old},
          "after": {"designation": a["new_designation"]}}],
        {"device_id": a["device_id"]},
    )


def m_duplicate_device(p, a):
    dev = elements.duplicate_device(p, a["device_id"], a.get("dx", 40), a.get("dy", 0), a.get("diagram_id"), a.get("label"))
    d = device_to_dict(dev, p)
    return _out(d, [{"op": "create", "entity": "Device", "id": dev.id, "after": {**d, "copy_of": a["device_id"]}}],
                {"device_id": dev.id})


def m_delete_devices(p, a):
    befores = [device_to_dict(_dev(p, i), p) for i in dict.fromkeys(a["device_ids"])]
    touched = junctions.junctions_touched(p, devices=[_dev(p, b["id"]) for b in befores]) - {b["id"] for b in befores}
    counts = elements.delete_devices(p, a["device_ids"], a.get("cascade", True))
    tdiff, _ = _tidy_diff(p, touched)
    return _out({"deleted": [b["id"] for b in befores], **counts},
                [{"op": "delete", "entity": "Device", "id": b["id"], "before": b} for b in befores] + tdiff,
                None, changes=len(befores))


def m_duplicate_devices(p, a):
    pairs = elements.duplicate_devices(p, a["device_ids"], a.get("dx", 40), a.get("dy", 0))
    data = [device_to_dict(new, p) for _, new in pairs]
    return _out({"created": data, "mapping": {src.id: new.id for src, new in pairs}},
                [{"op": "create", "entity": "Device", "id": d["id"], "after": {**d, "copy_of": src.id}}
                 for (src, _), d in zip(pairs, data)],
                _ids_scope(d["id"] for d in data), changes=len(data))


def _text_scope(p, device_id):
    return {"device_id": device_id}


def _texts_dev(p, a):
    dev = p._find_device_by_id(a["device_id"])
    if dev is None:
        raise QetParseError(f"no such device: {a['device_id']}")
    return dev


def q_get_device_texts(p, a):
    return element_texts.list_device_texts(p, _texts_dev(p, a))


def m_move_device_text(p, a):
    res = element_texts.move_device_text(p, a["device_id"], a["text_id"], a.get("x"), a.get("y"), a.get("dx"),
                                         a.get("dy"), a.get("scene_x"), a.get("scene_y"), a.get("rotation"))
    return _out(res["after"], [{"op": "update", "entity": "DeviceText", "id": res["after"]["id"], "device_id": a["device_id"],
                                "before": res["before"], "after": res["after"]}], _text_scope(p, a["device_id"]))


def m_add_device_text(p, a):
    t = element_texts.add_device_text(p, a["device_id"], a.get("info_name"), a.get("text"), a.get("x"), a.get("y"),
                                      size=a.get("size"), rotation=a.get("rotation") or 0)
    return _out(t, [{"op": "create", "entity": "DeviceText", "id": t["id"], "device_id": a["device_id"], "after": t}],
                _text_scope(p, a["device_id"]))


def m_update_device_text(p, a):
    if a.get("size") is None and a.get("text") is None:
        raise TypeError("give size and/or text")
    res = element_texts.update_device_text(p, a["device_id"], a["text_id"], a.get("size"), a.get("text"))
    return _out(res["after"], [{"op": "update", "entity": "DeviceText", "id": res["after"]["id"], "device_id": a["device_id"],
                                "before": res["before"], "after": res["after"]}], _text_scope(p, a["device_id"]))


def m_delete_device_text(p, a):
    before = element_texts.delete_device_text(p, a["device_id"], a["text_id"])
    return _out({"deleted": before["id"]}, [{"op": "delete", "entity": "DeviceText", "id": before["id"],
                                             "device_id": a["device_id"], "before": before}], _text_scope(p, a["device_id"]))


def m_reset_device_texts(p, a):
    before = element_texts.reset_device_texts(p, a["device_id"])
    after = element_texts.list_device_texts(p, _texts_dev(p, a))
    return _out(after, [{"op": "update", "entity": "Device", "id": a["device_id"], "before": {"texts": before},
                         "after": {"texts": after}}], _text_scope(p, a["device_id"]))


def m_move_devices(p, a):
    done = elements.move_devices(p, a["moves"])
    diff = []
    for did, before in done:
        dev = _dev(p, did)
        diff.append({"op": "update", "entity": "Device", "id": did, "before": before,
                     "after": {k: getattr(dev, k) for k in before}})
    return _out({"moved": [d for d, _ in done]}, diff, _ids_scope(d for d, _ in done), changes=len(done))


def m_paste_devices(p, a):
    res = fragments.paste_fragment(p, a["diagram_id"], a["fragment"], a.get("x"), a.get("y"), a.get("dx"), a.get("dy"))
    data = [device_to_dict(d, p) for d in res["created"]]
    return _out({"created": data, "mapping": res["mapping"], "imported_types": res["imported_types"]},
                [{"op": "create", "entity": "Device", "id": d["id"], "after": d} for d in data],
                _ids_scope(d["id"] for d in data), changes=len(data))


def m_insert_fragment(p, a):
    """A library schematic on a new folio (EtapX Catalog)."""
    from qet_parser import folio as F

    frag = a["fragment"]
    name = a.get("function_name") or a.get("title") or "Fonction"
    d, _ = F.create_diagram(p, a.get("title") or name, None, None)
    res = fragments.paste_fragment(p, d.id, frag, dx=0, dy=0)
    data = [device_to_dict(x, p) for x in res["created"]]
    labels = sorted({x.get("reference") or "" for x in data} - {""})
    shown = ", ".join(labels[:12]) + (" …" if len(labels) > 12 else "")
    n_wires = len(frag.get("conductors") or [])
    return _out({"folios": [{"id": d.id, "title": d.title}], "created": data, "mapping": res["mapping"],
                 "imported_types": res["imported_types"], "function_id": a.get("function_id"),
                 "summary": f"{name} : 1 folio, {len(data)} symboles, {n_wires} conducteurs ({shown})",
                 "summary_en": f"{name}: 1 folio, {len(data)} symbols, {n_wires} conductors ({shown})",
                 "notes": [], "notes_en": []},
                [{"op": "create", "entity": "Folio", "id": d.id, "after": {"title": d.title}}]
                + [{"op": "create", "entity": "Device", "id": x["id"], "after": x} for x in data],
                _ids_scope(x["id"] for x in data), changes=len(data) + 1)


def m_add_text(p, a):
    tid = annotations.add_text(p, a["diagram_id"], a["x"], a["y"], a["text"], a.get("size", 9))
    return _out({"text_id": tid}, [{"op": "create", "entity": "Text", "id": tid, "after": {"text": a["text"]}}],
                {"diagram_id": a["diagram_id"]})


def m_update_text(p, a):
    before = annotations.update_text(p, a["text_id"], a.get("text"), a.get("x"), a.get("y"), a.get("size"))
    return _out({"text_id": a["text_id"]}, [{"op": "update", "entity": "Text", "id": a["text_id"], "before": before,
                 "after": {k: a[k] for k in ("text", "x", "y", "size") if a.get(k) is not None}}])


def m_delete_text(p, a):
    before = annotations.delete_text(p, a["text_id"])
    return _out({"deleted": a["text_id"]}, [{"op": "delete", "entity": "Text", "id": a["text_id"], "before": before}])


def m_add_shape(p, a):
    sid = annotations.add_shape(p, a["diagram_id"], a["type"], a["x1"], a["y1"], a["x2"], a["y2"],
                                a.get("color", "#000000"), a.get("width", 1.0))
    return _out({"shape_id": sid}, [{"op": "create", "entity": "Shape", "id": sid, "after": {"type": a["type"]}}])


def m_update_shape(p, a):
    before = annotations.update_shape(p, a["shape_id"], **{k: a.get(k) for k in ("x1", "y1", "x2", "y2", "color", "width")})
    return _out({"shape_id": a["shape_id"]}, [{"op": "update", "entity": "Shape", "id": a["shape_id"], "before": before}])


def m_delete_shape(p, a):
    before = annotations.delete_shape(p, a["shape_id"])
    return _out({"deleted": a["shape_id"]}, [{"op": "delete", "entity": "Shape", "id": a["shape_id"], "before": before}])


def m_reset_conductors(p, a):
    n = annotations.reset_conductors(p, a.get("diagram_id"), a.get("conductor_ids"))
    return _out({"reset": n}, [{"op": "update", "entity": "Conductor", "id": a.get("diagram_id") or "*",
                                "after": {"path": "auto", "count": n}}], changes=n)


def m_update_device(p, a):
    before = elements.update_device(p, **a)
    dev = _dev(p, a["device_id"])
    after = {k: getattr(dev, k) for k in before}
    return _out(device_to_dict(dev, p), [{"op": "update", "entity": "Device", "id": dev.id, "before": before, "after": after}],
                {"device_id": dev.id})


def m_set_element_info(p, a):
    before = elements.set_element_informations(p, a["device_id"], a["informations"], a.get("allow_custom", False))
    return _out({"device_id": a["device_id"], "informations": a["informations"]},
                [{"op": "update", "entity": "Device", "id": a["device_id"], "before": before, "after": a["informations"]}],
                {"device_id": a["device_id"]})


def m_rename_function_location(p, a):
    """EtapX Model: rename / move / merge a function "=" or a location "+"
    on every element and folio title block that uses it (tables.rename_function_location)."""
    r = tables.rename_function_location(p, a["kind"], a["old"], a["new"], a.get("plant", ""), a.get("new_plant"),
                                        bool(a.get("all_plants")))
    n = len(r["devices"]) + len(r["folios"])
    if not n:
        raise QetParseError(f"no such {'installation' if a['kind'] == 'plant' else 'location'} in use: {a['old']}")
    return _out({"kind": a["kind"], "old": a["old"], "new": a["new"], "devices": r["devices"], "folios": r["folios"]},
                r["diff"], _ids_scope(r["devices"]), changes=n)


def m_select_component(p, a):
    before = elements.select_component(p, a["device_id"], a["part"], a.get("part_id"), a.get("validate", False))
    dev = _dev(p, a["device_id"])
    return _out({"device_id": dev.id, "part_id": dev.part_id, "status": dev.status},
                [{"op": "update", "entity": "Device", "id": dev.id, "before": before,
                  "after": {**a["part"], "part_id": dev.part_id, "status": dev.status}}],
                {"device_id": dev.id})


def m_set_conductor_properties(p, a):
    unknown = [k for k in a["properties"] if k not in CONDUCTOR_PROPERTY_KEYS]
    if unknown:
        raise QetParseError(f"unknown conductor propert(y/ies): {unknown}; valid: {CONDUCTOR_PROPERTY_KEYS}")
    changes = potentials.set_conductor_properties(p, a["conductor_id"], a["properties"], a.get("propagate", True),
                                                  all_keys=bool(a.get("apply_all")))
    ids = sorted({c.id for c, *_ in changes})
    diff = [{"op": "update", "entity": "Conductor", "id": c.id, "before": {k: old}, "after": {k: new}}
            for c, k, old, new in changes]
    return _out({"updated_conductors": ids, "changes": len(changes)}, diff,
                {"diagram_id": _cond(p, a["conductor_id"]).diagram_id}, changes=len(ids))


def _mapping_diff(mapping):
    return [{"op": "renumber", "entity": "Folio", "id": old, "after": {"id": new}} for old, new in mapping.items()
            if not old.startswith("__")]


def m_create_diagram(p, a):
    d, mapping = folio.create_diagram(p, a.get("title", ""), a.get("position"), a.get("fields"))
    data = folio.folio_to_dict(p, d)
    data["renumbered"] = {k: v for k, v in mapping.items() if not k.startswith("__")}
    return _out(data, [{"op": "create", "entity": "Folio", "id": d.id, "after": {"title": d.title}}] + _mapping_diff(mapping))


def m_delete_diagram(p, a):
    d, mapping = folio.delete_diagram(p, a["diagram_id"])
    return _out({"deleted": a["diagram_id"], "renumbered": mapping},
                [{"op": "delete", "entity": "Folio", "id": a["diagram_id"],
                  "before": {"title": d.title, "devices": len(d.devices), "conductors": len(d.conductors)}}] + _mapping_diff(mapping))


def m_clear_diagram(p, a):
    d = p._diagram_of(a["diagram_id"])
    before = {"devices": [x.id for x in d.devices], "conductors": [c.id for c in d.conductors]}
    n_dev, n_cond = folio.clear_diagram(p, a["diagram_id"])
    return _out({"diagram_id": d.id, "devices_removed": n_dev, "conductors_removed": n_cond},
                [{"op": "clear", "entity": "Folio", "id": d.id, "before": before}],
                changes=n_dev + n_cond)


def m_move_diagram(p, a):
    mapping = folio.move_diagram(p, a["diagram_id"], a["position"])
    return _out({"renumbered": mapping, "order": [d.id for d in p.diagrams]}, _mapping_diff(mapping) or
                [{"op": "update", "entity": "Folio", "id": a["diagram_id"], "after": {"position": a["position"]}}])


def m_duplicate_diagram(p, a):
    d, mapping = folio.duplicate_diagram(p, a["diagram_id"], a.get("title"))
    data = folio.folio_to_dict(p, d)
    data["renumbered"] = {k: v for k, v in mapping.items() if not k.startswith("__")}
    return _out(data, [{"op": "create", "entity": "Folio", "id": d.id, "after": {"copy_of": a["diagram_id"],
                        "devices": len(d.devices), "conductors": len(d.conductors)}}] + _mapping_diff(mapping),
                {"diagram_id": d.id})


def m_update_folio(p, a):
    if not a.get("fields") and not a.get("custom_fields"):
        raise TypeError("give fields and/or custom_fields")
    before = folio.update_folio(p, a["diagram_id"], a.get("fields") or {})
    d = p._diagram_of(a["diagram_id"])
    if a.get("custom_fields"):
        before["custom_fields"] = folio.set_folio_custom_fields(d, a["custom_fields"])
    return _out(folio.folio_to_dict(p, d), [{"op": "update", "entity": "Folio", "id": d.id, "before": before,
                                              "after": {**(a.get("fields") or {}), **({"custom_fields": a["custom_fields"]} if a.get("custom_fields") else {})}}],
                {"diagram_id": d.id})


def m_set_new_folio_defaults(p, a):
    before = folio.set_new_folio_defaults(p, a.get("border"), a.get("inset"), a.get("conductors"))
    after = {k: a[k] for k in ("border", "inset", "conductors") if a.get(k)}
    return _out(folio.get_new_folio_defaults(p),
                [{"op": "update", "entity": "Project", "id": "new_folio_defaults",
                  "before": {k: {f: before[k].get(f) for f in v} for k, v in after.items()}, "after": after}])


def m_set_project_properties(p, a):
    before = {}
    if a.get("title") is not None:
        before["title"] = p.title
        p.title = a["title"]
    if a.get("properties"):
        before["properties"] = folio.set_project_properties(p, a["properties"])
    if not before:
        raise TypeError("give properties and/or title")
    return _out({"title": p.title, "properties": folio.project_properties(p)},
                [{"op": "update", "entity": "Project", "id": "project", "before": before,
                  "after": {k: a[k] for k in ("title", "properties") if a.get(k) is not None}}])


def m_link_master_slave(p, a):
    linked = links.link_master_slaves(p, a["master_id"], a["slave_ids"], a.get("replace", False))
    return _out({"master_id": a["master_id"], "linked": linked},
                [{"op": "link", "entity": "XRef", "id": a["master_id"], "after": {"slaves": linked}}],
                _ids_scope([a["master_id"], *linked]), changes=len(linked))


def m_link_folio_reports(p, a):
    links.link_folio_reports(p, a["report_a"], a["report_b"])
    return _out({"linked": [a["report_a"], a["report_b"]]},
                [{"op": "link", "entity": "FolioReport", "id": a["report_a"], "after": {"linked_to": a["report_b"]}}],
                _ids_scope([a["report_a"], a["report_b"]]))


def m_unlink_devices(p, a):
    done = links.unlink(p, a["device_id"], a.get("other_id"))
    if not done:
        raise QetParseError(f"device {a['device_id']} has no such link")
    return _out({"device_id": a["device_id"], "unlinked": done},
                [{"op": "unlink", "entity": "Link", "id": a["device_id"], "before": {"linked": done}}],
                _ids_scope([a["device_id"], *done]), changes=len(done))


def m_autonumber_devices(p, a):
    changes = autonum.autonumber_devices(p, **a)
    diff = [{"op": "update", "entity": "Reference", "id": d.id, "before": {"designation": o}, "after": {"designation": n}}
            for d, o, n in changes]
    return _out({"renamed": [{"device_id": d.id, "old": o, "new": n} for d, o, n in changes]}, diff,
                _ids_scope(d.id for d, _, _ in changes), changes=len(changes))


def m_autonumber_conductors(p, a):
    changes = autonum.autonumber_conductors(p, **a)
    diff = [{"op": "update", "entity": "Potential", "id": pid, "before": {"num": old}, "after": {"num": new},
             "conductors": ids} for pid, ids, old, new in changes]
    return _out({"numbered": [{"potential": pid, "conductor_ids": ids, "old": old, "new": new}
                              for pid, ids, old, new in changes]}, diff, None, changes=len(changes))


def m_autonumber_folios(p, a):
    changes = autonum.autonumber_folios(p, a.get("formula", "%sequ_1"), a.get("start", 1), a.get("diagram_ids"))
    diff = [{"op": "update", "entity": "Folio", "id": d.id, "before": {"folio": o}, "after": {"folio": n}} for d, o, n in changes]
    return _out({"folios": [{"diagram_id": d.id, "old": o, "new": n} for d, o, n in changes]}, diff, None, changes=len(changes))


def m_save_autonum_rule(p, a):
    old = autonum.upsert_rule(p, a["context"], a["title"], a["formula"], a.get("parts") or [], a.get("make_current", False))
    return _out({"context": a["context"], "title": a["title"], "replaced": old is not None},
                [{"op": "update" if old else "create", "entity": "NumberingRule", "id": f"{a['context']}:{a['title']}",
                  "before": old, "after": {"formula": a["formula"], "parts": a.get("parts") or []}}])


def m_renumber_terminal_strip(p, a):
    changes = terminal_strips.renumber_terminal_strip(p, a["strip"], a.get("start", 1), a.get("separator", ":"), a.get("new_name"))
    diff = [{"op": "update", "entity": "Reference", "id": d.id, "before": {"designation": o}, "after": {"designation": n}}
            for d, o, n in changes]
    return _out({"renamed": [{"device_id": d.id, "old": o, "new": n} for d, o, n in changes]}, diff,
                _ids_scope(d.id for d, _, _ in changes), changes=len(changes))


def m_search_replace(p, a):
    changes = S.replace(p, **a)
    diff = [{"op": "update", "entity": c["entity"], "id": c["id"], "field": c["field"],
             "before": c["before"], "after": c["after"]} for c in changes]
    return _out({"replaced": len(changes), "changes": changes}, diff, None, changes=len(changes))


def m_clean_project(p, a):
    removed = collection.remove_unused_definitions(p)
    return _out({"removed_types": removed}, [{"op": "delete", "entity": "ElementDefinition", "id": u} for u in removed],
                changes=len(removed))


# ------------------------------------------------ Agent 6: generation tools


@functools.lru_cache(maxsize=1)
def _catalog_index():
    import json
    from pathlib import Path

    f = Path(__file__).parent / "static" / "symbols_catalog.json"
    try:
        return {e["id"]: e for e in json.loads(f.read_text(encoding="utf-8"))}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _cad_export_info(p, a):
    from .cad_export import converter_info

    did = a.get("diagram_id") or (p.diagrams[0].id if p.diagrams else None)
    if did is None:
        raise QetParseError("the project has no folio")
    p._diagram_of(did)
    base = "/projects/{project_id}/export?diagram_id=" + did + "&format="
    return {"diagram_id": did, "dxf_url": base + "dxf", "dwg_url": base + "dwg", "dwg": converter_info(),
            "note": "DXF R12, 1 DXF unit = 1 drawing unit, symbols as blocks, one layer per kind of object."}


def _catalog_entry(uri):
    """The web catalog entry of an embed://import/<path> URI, or None."""
    if not uri or not uri.startswith("embed://import/"):
        return None
    return _catalog_index().get(uri[len("embed://import/"):])


def _auto_embed(p, qet_type):
    """A symbol of the vendored generation library that the project does
    not embed yet is embedded on first use, like a QET drop."""
    from qet_parser.native import embed_definition

    from .assistant import library

    if not qet_type or qet_type in p.definitions:
        return None
    for sym in library.SYMBOLS.values():
        if sym.type_uri == qet_type:
            return embed_definition(p, sym.path, library.definition_xml(sym.role))
    entry = _catalog_entry(qet_type)
    if entry is not None:  # a symbol of the web catalog: embedded like a QET drop
        from qet_parser import element_editor as EE

        return EE.embed_from_catalog(p, qet_type, entry)["uri"]
    return None


def q_list_recipes(p, a):
    from .assistant import recipes

    return recipes.describe()


def q_list_library_symbols(p, a):
    from .assistant import library

    rows = library.describe(a.get("text"))
    embedded = set(p.definitions)
    for r in rows:
        r["embedded"] = r["type_uri"] in embedded
    return rows


def m_generate_circuit(p, a):
    """One recipe (recipe + params) or several (circuits: [{recipe, params}]),
    always in ONE command / revision -> one approval, one rollback."""
    from .assistant import generator

    circuits = a.get("circuits")
    if circuits is None:
        if not a.get("recipe"):
            raise TypeError("give recipe (+ params) or circuits: [{recipe, params}]")
        return generator.generate(p, a["recipe"], a.get("params") or {}, a.get("diagram_id"), a.get("folio_fields"))
    if a.get("recipe") or a.get("params") or a.get("diagram_id"):
        raise TypeError("circuits excludes recipe / params / diagram_id")
    if not circuits or not all(isinstance(c, dict) and isinstance(c.get("recipe"), str) for c in circuits):
        raise TypeError("circuits must be a non-empty list of {recipe, params}")
    parts = [generator.generate(p, c["recipe"], c.get("params") or {}, None, a.get("folio_fields")) for c in circuits]
    data = {
        "recipe": [x["data"]["recipe"] for x in parts],
        "folios": [f for x in parts for f in x["data"]["folios"]],
        "devices": [d for x in parts for d in x["data"]["devices"]],
        "conductor_count": sum(x["data"]["conductor_count"] for x in parts),
        "labels": [l for x in parts for l in x["data"]["labels"]],
        "notes": [n for x in parts for n in x["data"]["notes"]],
        "notes_en": [n for x in parts for n in x["data"].get("notes_en", x["data"]["notes"])],
        "summary": " + ".join(x["data"]["summary"] for x in parts),
        "summary_en": " + ".join(x["data"].get("summary_en", x["data"]["summary"]) for x in parts),
    }
    return {"data": data, "diff": [op for x in parts for op in x["diff"]],
            "scope": {"entity_ids": [i for x in parts for i in x["scope"]["entity_ids"]]},
            "changes": sum(x["changes"] for x in parts)}


def m_generate_from_functions(p, a):
    """EtapX Model -> EtapX Schematic: the schematics of the twin's functions (groups
    resolved by twin_generation.plan), each drawn device tied to its function "=" and location "+",
    in ONE command / revision."""
    from . import twin_generation as TG

    if not a.get("groups"):
        raise TypeError("groups is required here: callers resolve {location | codes} with twin_generation.resolve")
    return TG.generate(p, a["groups"])


def m_merge_diagrams(p, a):
    from qet_parser.merge import merge_diagrams

    ids = [str(i) for i in a["diagram_ids"]]
    data = merge_diagrams(p, ids, a.get("title"), bool(a.get("share_supply", False)))
    diff = ([{"op": "move", "entity": "Folio", "id": pl["from"], "into": ids[0], "dx": pl["dx"]} for pl in data["placed"]]
            + [{"op": "delete", "entity": "Folio", "id": i} for i in data["removed"]]
            + _mapping_diff(data["renumbered"]))
    moved = data["moved"]
    return _out(data, diff, {"diagram_id": data["target_id"]},
                changes=moved["devices"] + moved["conductors"] + moved["texts_shapes"] + len(data["removed"]))


def m_embed_symbol(p, a):
    from qet_parser.native import embed_definition

    from .assistant import library

    sym = library.get(a["role"])
    already = sym.type_uri in p.definitions
    uri = embed_definition(p, sym.path, library.definition_xml(sym.role))
    d = p.definitions[uri].to_dict()
    return _out({"type_uri": uri, "already_embedded": already, "definition": d},
                [] if already else [{"op": "create", "entity": "ElementDefinition", "id": uri}], changes=0 if already else 1)


QUERY_HANDLERS["list_recipes"] = q_list_recipes
QUERY_HANDLERS["list_library_symbols"] = q_list_library_symbols


MUTATION_HANDLERS = {
    "generate_circuit": m_generate_circuit,
    "generate_from_functions": m_generate_from_functions,
    "embed_symbol": m_embed_symbol,
    "merge_diagrams": m_merge_diagrams,
    "create_device": m_create_device,
    "connect": m_connect,
    "disconnect": m_disconnect,
    "delete_device": m_delete_device,
    "rename_reference": m_rename_reference,
    "duplicate_device": m_duplicate_device,
    "delete_devices": m_delete_devices,
    "duplicate_devices": m_duplicate_devices,
    "move_devices": m_move_devices,
    "connect_to_conductor": m_connect_to_conductor,
    "set_conductor_singleline": m_set_conductor_singleline,
    "set_folio_type": m_set_folio_type,
    "save_symbol": m_save_symbol,
    "create_symbol": m_create_symbol,
    "delete_symbol": m_delete_symbol,
    "change_device_symbol": m_change_device_symbol,
    "embed_catalog_symbol": m_embed_catalog_symbol,
    "generate_synoptic": m_generate_synoptic,
    "move_synoptic_block": m_move_synoptic_block,
    "set_xref_settings": m_set_xref_settings,
    "generate_distribution": m_generate_distribution,
    "move_device_text": m_move_device_text,
    "add_device_text": m_add_device_text,
    "update_device_text": m_update_device_text,
    "delete_device_text": m_delete_device_text,
    "reset_device_texts": m_reset_device_texts,
    "paste_devices": m_paste_devices,
    "insert_fragment": m_insert_fragment,
    "add_text": m_add_text,
    "update_text": m_update_text,
    "delete_text": m_delete_text,
    "add_shape": m_add_shape,
    "update_shape": m_update_shape,
    "delete_shape": m_delete_shape,
    "reset_conductors": m_reset_conductors,
    "update_device": m_update_device,
    "set_element_info": m_set_element_info,
    "select_component": m_select_component,
    "rename_function_location": m_rename_function_location,
    "set_conductor_properties": m_set_conductor_properties,
    "create_diagram": m_create_diagram,
    "delete_diagram": m_delete_diagram,
    "clear_diagram": m_clear_diagram,
    "move_diagram": m_move_diagram,
    "duplicate_diagram": m_duplicate_diagram,
    "update_folio": m_update_folio,
    "set_project_properties": m_set_project_properties,
    "set_new_folio_defaults": m_set_new_folio_defaults,
    "link_master_slave": m_link_master_slave,
    "link_folio_reports": m_link_folio_reports,
    "unlink_devices": m_unlink_devices,
    "autonumber_devices": m_autonumber_devices,
    "autonumber_conductors": m_autonumber_conductors,
    "autonumber_folios": m_autonumber_folios,
    "save_autonum_rule": m_save_autonum_rule,
    "renumber_terminal_strip": m_renumber_terminal_strip,
    "search_replace": m_search_replace,
    "clean_project": m_clean_project,
}

# tools whose change count decides approval (catalog.BULK_THRESHOLD)
BULK_TOOLS = {
    "autonumber_devices", "autonumber_conductors", "autonumber_folios", "renumber_terminal_strip",
    "search_replace", "set_conductor_properties", "rename_function_location",
}
