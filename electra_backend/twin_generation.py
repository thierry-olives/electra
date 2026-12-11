"""Schematics generated from the digital twin (EtapX Model -> EtapX Schematic).

The functions "=" of a project (identified from the 3D scene or declared by hand) each
point to a reference function of EtapX Catalog, and a reference function may have a
generator recipe (assistant/recipes*.py). This module turns "draw the schematics of the
location +TGBT-A" into ONE pipeline command:

1. ``plan`` (read-only, deterministic): the functions in scope (a location, a list of
   codes, or every function) that have no device yet, grouped by recipe: identical
   feeders of one location become ONE multi-feeder circuit (feeder_breaker count = n),
   every other function its own circuit. Functions without a reference, or whose
   reference has no schematic, are reported as skipped -- with the reason.
2. ``generate`` (the pipeline mutation generate_from_functions): draws the circuits
   with the real recipes and ties every drawn device to its function and location
   (QET element informations "plant" / "location", folio title block "locmach"), so the
   twin and the schematic stay one model. The main device takes the designation read on
   the 3D object when there is one ("Disjoncteur Q11" -> Q11) and it is free.

The pipeline holds it for approval (major tool), runs the DRC, keeps one revision:
the person validates, and can undo it in one step. Values (ratings, sections, powers)
are the recipes' defaults or the caller's ``overrides``: indicative, "à vérifier".
"""

from __future__ import annotations

import re
from typing import Optional

from qet_parser.model import QetParseError

from qet_parser import distribution

from . import errors as E
from . import function_catalog as FC
from .errors import ApiError

# recipes drawing N identical feeders in one circuit: functions of one location are grouped
MULTI = {"feeder_breaker": "count"}
MAX_GROUP = 16
# the device whose designation is read on the 3D object ("Disjoncteur Q11" -> Q11), per recipe
MAIN_ROLE = {"feeder_breaker": "cb_3p", "hvac_unit_feeder": "cb_3p", "main_incomer": "cb_3p"}


def _recipes():
    from .assistant import recipes

    return recipes


def _name(f: dict) -> str:
    return f.get("label") or f["code"]


def plan(store, project_id: str, location: Optional[str] = None, codes=None, overrides=None) -> dict:
    """{groups: [{recipe, recipe_name, location, params, functions: [{code, label, object, designation}]}],
    skipped: [{code, reason, reason_en}], location, counts}. Nothing is written."""
    from . import warehouse as W

    if location is not None and not isinstance(location, str):
        raise ApiError(E.VALIDATION_ERROR, "location must be a location code such as +TGBT-A")
    if codes is not None and (not isinstance(codes, list) or not all(isinstance(c, str) for c in codes)):
        raise ApiError(E.VALIDATION_ERROR, "codes must be a list of function codes such as =FDR11")
    overrides = overrides or {}
    R = _recipes()
    if not isinstance(overrides, dict) or not all(k in R.RECIPES and isinstance(v, dict) for k, v in overrides.items()):
        raise ApiError(E.VALIDATION_ERROR, "overrides must be {recipe_id: {param: value}} with known recipes")
    loc = (location or "").strip()
    if loc and not loc.startswith("+"):
        loc = "+" + loc
    wanted = {c.strip() if c.strip().startswith("=") else "=" + c.strip() for c in (codes or []) if c.strip()}
    data = W.list_locations(store, project_id)
    if loc:
        loc = _location_code(data, loc)
    unknown = wanted - {p["code"] for p in data["plants"]}
    if unknown:
        raise ApiError(E.NOT_FOUND, f"no function {', '.join(sorted(unknown))} in this project")

    skipped, chosen = [], []
    for f in data["plants"]:
        locs = [x["code"] for x in f.get("locations") or []]
        if wanted and f["code"] not in wanted:
            continue
        if loc and loc not in locs:
            continue
        f_loc = loc or (locs[0] if len(locs) == 1 else (locs[0] if locs else ""))
        if f["devices"]:
            skipped.append({"code": f["code"], "reason": f"déjà dessinée ({f['devices']} appareil(s))",
                            "reason_en": f"already drawn ({f['devices']} device(s))"})
            continue
        ref = FC.get(f.get("reference_id")) if f.get("reference_id") else None
        if ref is None:
            skipped.append({"code": f["code"], "reason": "aucune fonction de référence choisie (spécifique au projet)",
                            "reason_en": "no reference function chosen (project-specific)"})
            continue
        if not ref.get("recipe"):
            skipped.append({"code": f["code"], "reason": f"« {ref['name']} » n'a pas encore de schéma dans le catalogue",
                            "reason_en": f"“{ref['name_en']}” has no schematic in the catalog yet"})
            continue
        obj = (f.get("object") or {}).get("name") or ""
        # the 3D object's name says more than the reference's generic name ("Climatiseur CRAH CL11 (voie A)")
        chosen.append({"code": f["code"], "label": obj or f.get("label") or ref["name"], "object": obj,
                       "recipe": ref["recipe"], "location": f_loc})

    chosen = _pair_generators(chosen, skipped)
    groups, by_key = [], {}
    for f in chosen:
        rid = f["recipe"]
        if rid in MULTI:
            key = (rid, f["location"])
            g = by_key.get(key)
            if g is None or len(g["functions"]) >= MAX_GROUP:
                g = by_key[key] = {"recipe": rid, "location": f["location"], "functions": []}
                groups.append(g)
        else:
            g = {"recipe": rid, "location": f["location"], "functions": []}
            groups.append(g)
        g["functions"].append({"code": f["code"], "label": f["label"], "object": f["object"],
                               "designation": _designation(f["object"], rid),
                               **({"generator": f["generator"]} if f.get("generator") else {})})
    for g in groups:
        r = R.get(g["recipe"])
        params = dict(overrides.get(g["recipe"]) or {})
        if g["recipe"] in MULTI:
            params[MULTI[g["recipe"]]] = len(g["functions"])
            params.setdefault("function", "Départ")
        elif "function" in r.params:
            params.setdefault("function", f"{g['functions'][0]['code']} {_name(g['functions'][0])}"[:80])
        if g["functions"][0].get("generator") and "generator" in r.params:
            params.setdefault("generator", f"Groupe électrogène {g['functions'][0]['generator']}")
        if "title" in r.params and g["location"]:
            params.setdefault("title", f"{g['location']} – {r.params['title'].get('default') or r.name}")
        r.normalize(params)  # validates the overrides now (QetParseError -> the caller)
        g["params"] = params
        g["recipe_name"], g["recipe_name_en"] = r.name, r.name_en or r.name
    return {"location": loc or None, "groups": groups, "skipped": skipped,
            "counts": {"functions": sum(len(g["functions"]) for g in groups), "circuits": len(groups),
                       "skipped": len(skipped)}}


def _location_code(data: dict, loc: str) -> str:
    """The code of a location given by its code, its code without the case ("+tgbt-a") or its name
    ("Main LV switchboard A")."""
    if loc in {l["code"] for l in data["locations"]}:
        return loc
    key = loc.lstrip("+").strip().lower()
    hit = [l["code"] for l in data["locations"] if key in (l["code"].lstrip("+").lower(), (l["label"] or "").lower())]
    if len(hit) != 1:
        raise ApiError(E.NOT_FOUND, f"no location {loc} in this project")
    return hit[0]


def _pair_generators(chosen: list, skipped: list) -> list:
    """A generator set =GENn and its transfer switch =ATSn share the reference function « Groupe
    électrogène et inverseur de sources »: ONE transfer-switch schematic is drawn, on =ATSn, naming
    =GENn as the standby source -- not two."""
    num = lambda c: (re.search(r"(\d+)$", c) or [None, None])[1]  # noqa: E731
    ats = {num(f["code"]): f for f in chosen if f["recipe"] == "generator_ats" and f["code"].upper().startswith("=ATS")}
    out = []
    for f in chosen:
        if f["recipe"] == "generator_ats" and f["code"].upper().startswith("=GEN") and num(f["code"]) in ats:
            ats[num(f["code"])]["generator"] = f["code"]
            other = ats[num(f["code"])]["code"]
            skipped.append({"code": f["code"], "reason": f"dessinée avec {other} (source secours de l'inverseur)",
                            "reason_en": f"drawn with {other} (standby source of the transfer switch)"})
            continue
        out.append(f)
    return out


def _designation(object_name: str, recipe_id: str) -> str:
    """The designation written on the 3D object for the recipe's main device (Q11 in 'Disjoncteur Q11')."""
    role = MAIN_ROLE.get(recipe_id)
    if not role or not object_name:
        return ""
    from .assistant import library

    prefix = library.get(role).prefix
    m = re.search(rf"\b({re.escape(prefix)}\d{{1,4}})\b", object_name)
    return m.group(1) if m else ""


# ------------------------------------------------------------ pipeline mutation


def _check_groups(groups) -> list:
    R = _recipes()
    if not isinstance(groups, list) or not groups:
        raise TypeError("groups must be a non-empty list (see plan_generation / generate_from_functions with a location)")
    for g in groups:
        if not isinstance(g, dict) or g.get("recipe") not in R.RECIPES:
            raise TypeError("each group needs a known recipe")
        fs = g.get("functions")
        if not isinstance(fs, list) or not fs or not all(isinstance(f, dict) and isinstance(f.get("code"), str)
                                                       and f["code"].startswith("=") for f in fs):
            raise TypeError("each group needs functions: [{code: '=...'}]")
        if not isinstance(g.get("params") or {}, dict) or not isinstance(g.get("location") or "", str):
            raise TypeError("group params must be an object and location a string")
        n = (g.get("params") or {}).get(MULTI.get(g["recipe"], ""), None)
        if g["recipe"] in MULTI and n != len(fs):
            raise TypeError(f"{g['recipe']}: {MULTI[g['recipe']]} must equal the number of functions ({len(fs)})")
        if g["recipe"] not in MULTI and len(fs) != 1:
            raise TypeError(f"{g['recipe']}: one function per circuit")
    return groups


def generate(project, groups) -> dict:
    """Mutation handler body (handlers.m_generate_from_functions): every group drawn, its devices
    tied to their function / location, in the caller's single command."""
    from .assistant import generator

    R = _recipes()
    groups = _check_groups(groups)
    used = generator.used_labels(project)
    wanted = [f.get("designation") for g in groups for f in g["functions"] if f.get("designation")]
    # a designation shown ONLY on a distribution diagram (single-line) is the same device: it is reused
    # on the wiring folios (qet_parser.distribution links both sides by designation), never avoided
    dist = distribution.distribution_diagram_ids(project)
    on_dist = {dev.reference for dg, dev in project._all_devices() if dev.reference and dg.id in dist}
    on_wiring = {dev.reference for dg, dev in project._all_devices() if dev.reference and dg.id not in dist}
    shared = on_dist - on_wiring
    reserved = {d for d in wanted if wanted.count(d) == 1 and (d not in used or d in shared)}
    parts, ties = [], []
    for g in groups:
        spec = R.build(g["recipe"], dict(g.get("params") or {}), used | reserved)
        loc, fs = g.get("location") or "", g["functions"]
        _tie(spec, g["recipe"], fs, loc, reserved)
        fields = {"locmach": loc} if loc else {}
        if len(fs) == 1:
            fields["plant"] = fs[0]["code"]
        part = generator.apply_spec(project, spec, folio_fields=fields or None)
        used |= set(part["data"]["labels"])
        parts.append(part)
        ids = {d["id"] for d in part["data"]["devices"]}
        drawn = {dev.id: dev for _, dev in project._all_devices() if dev.id in ids}
        rows = {d["id"]: d for d in part["data"]["devices"]}
        for f in fs:
            mine = [i for i, dev in drawn.items() if dev.informations.get("plant") == f["code"]]
            ties.append({"code": f["code"], "location": loc, "recipe": g["recipe"],
                         "devices": sorted({rows[i]["label"] for i in mine if rows[i]["label"]}, key=generator._natural),
                         "device_count": len(mine), "folios": [x["title"] for x in part["data"]["folios"]]})
    data = {
        "functions": ties,
        "folios": [f for x in parts for f in x["data"]["folios"]],
        "devices": [d for x in parts for d in x["data"]["devices"]],
        "conductor_count": sum(x["data"]["conductor_count"] for x in parts),
        "labels": [l for x in parts for l in x["data"]["labels"]],
        "notes": [n for x in parts for n in x["data"]["notes"]],
        "notes_en": [n for x in parts for n in x["data"].get("notes_en", x["data"]["notes"])],
        "summary": (f"Schémas générés depuis le jumeau : {len(ties)} fonction(s), {len(parts)} circuit(s), "
                    f"{sum(len(x['data']['folios']) for x in parts)} folio(s) — " + " + ".join(x["data"]["summary"] for x in parts)),
        "summary_en": (f"Schematics generated from the twin: {len(ties)} function(s), {len(parts)} circuit(s), "
                       f"{sum(len(x['data']['folios']) for x in parts)} folio(s) — "
                       + " + ".join(x["data"].get("summary_en", x["data"]["summary"]) for x in parts)),
    }
    return {"data": data, "diff": [op for x in parts for op in x["diff"]],
            "scope": {"entity_ids": [i for x in parts for i in x["scope"]["entity_ids"]]},
            "changes": sum(x["changes"] for x in parts)}


def _tie(spec, recipe_id: str, functions: list, location: str, reserved: set) -> None:
    """Before drawing: each device spec gets its function "=" and location "+" (QET element
    informations plant / location), the main device the designation read on the 3D object,
    and the folio titles the location."""
    role = MAIN_ROLE.get(recipe_id)
    multi = recipe_id in MULTI
    for ds in spec.devices:
        if multi:
            m = re.match(r"F(\d+)_", ds.key)  # feeder_breaker keys: F{i}_Q, F{i}_X1... (recipes_power.py)
            f = functions[int(m.group(1)) - 1] if m and int(m.group(1)) <= len(functions) else None
        else:
            f = functions[0]
        if location:
            ds.informations["location"] = location
        if f is None:  # the shared supply of a multi-feeder folio: the location only
            continue
        ds.informations["plant"] = f["code"]
        if role and ds.role == role and ds.label and f.get("designation") in reserved:
            ds.label = f["designation"]
            ds.informations["function"] = f"{f['code']} {_name(f)}"[:120]
            reserved.discard(f["designation"])
    if multi:
        for fol in spec.folios:
            labels = [ds.label for ds in spec.devices if ds.folio == fol.key and ds.role == role and ds.label]
            span = f"{labels[0]}–{labels[-1]}" if len(labels) > 1 else (labels[0] if labels else "")
            fol.title = f"{location + ' – ' if location else ''}Départs {span}".strip()
    elif location:
        for fol in spec.folios:
            if not fol.title.startswith(location):
                fol.title = f"{location} – {fol.title}"


def compact_plan(p: dict, en: bool = False) -> list:
    """Human-readable lines of a plan (assistant replies, proposal notes)."""
    lines = []
    for g in p["groups"]:
        codes = ", ".join(f["code"] for f in g["functions"])
        name = g["recipe_name_en"] if en else g["recipe_name"]
        lines.append(f"{name} ({g['location'] or '-'}) : {codes}" if not en else f"{name} ({g['location'] or '-'}): {codes}")
    for s in p["skipped"]:
        lines.append(f"{s['code']} — " + (f"skipped: {s['reason_en']}" if en else f"non dessinée : {s['reason']}"))
    return lines


def resolve(store, project_id: str, params: dict) -> dict:
    """Tool params {location?, codes?, overrides?} -> {groups} for the pipeline (or an ApiError
    explaining why nothing can be drawn)."""
    if params.get("groups"):
        return {"groups": params["groups"]}
    try:
        p = plan(store, project_id, params.get("location"), params.get("codes"), params.get("overrides"))
    except QetParseError as exc:
        raise ApiError(E.VALIDATION_ERROR, str(exc)) from None
    if not p["groups"]:
        why = "; ".join(f"{s['code']}: {s['reason']}" for s in p["skipped"][:12]) or "aucune fonction dans ce périmètre"
        raise ApiError(E.VALIDATION_ERROR, f"rien à dessiner — {why}")
    return {"groups": p["groups"]}


# ------------------------------------------------------------ distribution diagram from the twin
#
# "Generate the distribution diagram of +TGBT-A": the single-line of a switchboard read from the twin.
# Its feeders are the feeder functions located in it (reference functions below), each with the
# designation of its 3D object (Q11 in "Disjoncteur Q11"); its source is the transformer function of
# the same path ("Transformateur T1 (voie A)" for +TGBT-A) when the twin has one. The spec goes to the
# existing pipeline tool generate_distribution: one command held for approval. The single-line's
# devices carry no function "=" (they would count as the function drawn): the wiring schematics
# generated afterwards reuse the same designations, and the DRC links both sides by designation.

FEEDER_PROTECTION = {"ref.feeder_breaker": "breaker", "ref.subboard_feeder": "breaker",
                     "ref.rcd_protection": "rcd", "ref.fuse_feeder": "fuse"}
SOURCE_REFS = ("ref.lv_transformer",)
_PATH_RE = re.compile(r"\b(?:voie|path|line|ligne|side|cote|côté)\s+([A-Za-z0-9]{1,3})\b", re.I)


def _natural_key(s: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", s or "")]


def _path_of(name: str) -> str:
    m = _PATH_RE.search(name or "")
    return m.group(1).upper() if m else ""


def _tag(object_name: str, prefix: str) -> str:
    m = re.search(rf"\b({re.escape(prefix)}\d{{1,4}})\b", object_name or "")
    return m.group(1) if m else ""


def plan_distribution(store, project_id: str, location: str, overrides=None) -> dict:
    """{location, spec: {title, source, incomer, feeders}, feeders: [{code, designation}], source_function}
    for the location's single-line. Nothing is written. overrides (strings shown on the diagram):
    rating (feeders, "250 A"), source_rating ("1600 kVA"), incomer ("Q10"), incomer_rating ("2500 A")."""
    from . import warehouse as W

    if not isinstance(location, str) or not location.strip():
        raise ApiError(E.VALIDATION_ERROR, "location is required, e.g. +TGBT-A")
    ov = overrides or {}
    if not isinstance(ov, dict) or not all(k in ("rating", "source_rating", "incomer", "incomer_rating")
                                           and isinstance(v, (str, int, float)) for k, v in ov.items()):
        raise ApiError(E.VALIDATION_ERROR, "overrides: {rating?, source_rating?, incomer?, incomer_rating?}")
    ov = {k: str(v).strip() for k, v in ov.items()}
    loc = location.strip()
    data = W.list_locations(store, project_id)
    loc = _location_code(data, loc if loc.startswith("+") else "+" + loc)
    label = next((l["label"] for l in data["locations"] if l["code"] == loc), "") or loc
    feeders = []
    for f in data["plants"]:
        if loc not in [x["code"] for x in f.get("locations") or []]:
            continue
        prot = FEEDER_PROTECTION.get(f.get("reference_id") or "")
        if not prot:
            continue
        obj = (f.get("object") or {}).get("name") or ""
        feeders.append({"code": f["code"], "designation": _tag(obj, "Q"), "protection": prot})
    if not feeders:
        raise ApiError(E.VALIDATION_ERROR, f"no feeder function (circuit-breaker / fuse / RCD feeder) in {loc}: "
                                           "identify the functions first, or give the feeders by hand")
    if len(feeders) > 24:
        raise ApiError(E.VALIDATION_ERROR, f"{len(feeders)} feeders in {loc}: at most 24 on one distribution diagram")
    feeders.sort(key=lambda x: _natural_key(x["designation"] or x["code"]))
    # the source: the transformer function of the same path (+TGBT-A <- "Transformateur T1 (voie A)")
    board_path = (re.search(r"-([A-Za-z0-9]{1,3})$", loc) or [None, ""])[1].upper()
    trs = [f for f in data["plants"] if (f.get("reference_id") or "") in SOURCE_REFS]
    same = [f for f in trs if board_path and _path_of((f.get("object") or {}).get("name") or "") == board_path]
    src_fn = same[0] if len(same) == 1 else (trs[0] if len(trs) == 1 else None)
    source = {"rating": ov.get("source_rating", "")}
    if src_fn is not None:
        source.update(designation=_tag((src_fn.get("object") or {}).get("name") or "", "T"), description=src_fn["code"])
    spec = {"title": f"{loc} – {label}" if label != loc else loc,
            "source": {k: v for k, v in source.items() if v},
            "incomer": {k: v for k, v in (("designation", ov.get("incomer", "")),
                                          ("rating", ov.get("incomer_rating", ""))) if v},
            "feeders": [{"protection": x["protection"], **({"designation": x["designation"]} if x["designation"] else {}),
                         **({"rating": ov["rating"]} if ov.get("rating") else {}),
                         "load": {"kind": "load", "description": x["code"]}} for x in feeders]}
    return {"location": loc, "spec": spec, "feeders": [{"code": x["code"], "designation": x["designation"]} for x in feeders],
            "source_function": src_fn["code"] if src_fn else None}


def resolve_distribution(store, project_id: str, params: dict) -> dict:
    """Tool params {location, overrides?} -> the params of the pipeline tool generate_distribution."""
    return plan_distribution(store, project_id, params.get("location") or "", params.get("overrides"))["spec"]
