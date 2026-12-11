"""Hierarchical location of the Digital twin (EtapX Admin > Rules > Model update, user request
2026-11-16): two rules, both deterministic.

- "Included in" (locations): a location is inside another one (room in a building, cabinet in a room). Read
  from a property of the Digital twin giving the parent (its code or its name), and / or from the 3D tree
  (the nearest location above it); always correctable by hand (EtapX Model, analysis).
- "Mounted on" (business objects and locations): what an object or a location is mounted on (a device on a
  rail, a rail on a mounting plate, a cabinet on a plinth). Read from a property of the Digital twin, and / or
  from the 3D tree (its parent object); correctable by hand.

Settings (tag_rules.hierarchy): {contains: {enabled, prop, tree}, mounted: {enabled, prop, tree, geo}} -- geo: the
support read from the geometry (the face in contact, as EtapX 3DInsight shows it), the last resort.
The choices made by hand are kept per project: {contains: {location code: parent code}, mounted: {key: support}}.
"""
import json
import re
from typing import Optional

DEFAULT = {"contains": {"enabled": True, "prop": "", "tree": True}, "mounted": {"enabled": True, "prop": "", "tree": False, "geo": True}}
# "Mounted on" read from the GEOMETRY (user request 2026-11-16: "Mounted on exists" -- the one EtapX 3DInsight shows): the
# object larger than it that one of its faces touches (within a few centimetres), a rail / plate / back named as such first
SUPPORT_RE = re.compile(r"(rail|din|plaque|platine|fond|chassis|châssis|mounting|plate|panel|panneau|profil|montant|goulotte|tôle|tole|back)", re.I)


# "Mounted on" by KIND (user rule 2026-11-16): what each kind of object is mounted on, in order -- the equipment on the
# rails, the rails on the mounting plates (else the enclosures), the cable channels on the enclosures, the mounting
# plates on the enclosures. The lines of EtapX Admin (tag_rules.hierarchy.mounted.kinds) win for the kinds they name,
# this default for the others. A kind: its id ("rail", "mounting_plate", "duct", "x_enclosure" or "enclosure") or its
# label; "location": a location; "enclosure" also a location (a cabinet).
DEFAULT_KINDS = [
    {"kinds": ["equipment", "terminal_strip"], "on": ["rail"]},
    {"kinds": ["rail"], "on": ["mounting_plate", "enclosure"]},
    {"kinds": ["duct"], "on": ["enclosure"]},
    {"kinds": ["mounting_plate"], "on": ["enclosure"]},
]


def _clean_kinds(raw) -> list:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise ValueError("tag_rules.hierarchy.mounted.kinds must be a list of {kinds: [...], on: [...]}")
    out = []
    for r in raw[:40]:
        if not isinstance(r, dict):
            raise ValueError("tag_rules.hierarchy.mounted.kinds: each line is {kinds: [...], on: [...]}")
        def toks(v):
            if isinstance(v, str):
                v = v.split(",")
            if not isinstance(v, list):
                raise ValueError("tag_rules.hierarchy.mounted.kinds: kinds / on are lists of kinds")
            return [str(x).strip()[:60] for x in v if str(x or "").strip()][:12]
        k, on = toks(r.get("kinds")), toks(r.get("on"))
        if k and on:
            out.append({"kinds": k, "on": on})
    return out


def kind_rules(mounted: dict) -> list:
    """The mounting rules in force: the lines of EtapX Admin, then the default lines of the kinds they do not name."""
    own = list((mounted or {}).get("kinds") or [])
    named = {_key_norm(_bare(k)) for r in own for k in r["kinds"]}
    return own + [r for r in DEFAULT_KINDS if not any(_key_norm(_bare(k)) in named for k in r["kinds"])]


def _bare(k: str) -> str:
    k = str(k or "").strip()
    return k[2:] if k.lower().startswith("x_") else k


def clean(raw) -> dict:
    """Validated settings (raises ValueError)."""
    from .scene_identify import clean_prop_path
    if raw in (None, ""):
        return json.loads(json.dumps(DEFAULT))
    if not isinstance(raw, dict):
        raise ValueError("tag_rules.hierarchy must be an object {contains, mounted}")
    out = {}
    for k in ("contains", "mounted"):
        r = raw.get(k) or {}
        if not isinstance(r, dict):
            raise ValueError(f"tag_rules.hierarchy.{k} must be an object {{enabled, prop, tree}}")
        try:
            prop = clean_prop_path(r.get("prop"))
        except ValueError as exc:
            raise ValueError(f"tag_rules.hierarchy.{k}: {exc}")
        out[k] = {"enabled": r.get("enabled", True) is not False, "prop": prop,
                  "tree": bool(r.get("tree", DEFAULT[k]["tree"]))}
        if k == "mounted":
            out[k]["geo"] = bool(r.get("geo", True))
            out[k]["kinds"] = _clean_kinds(r.get("kinds"))
    return out


def _norm(v) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip().lstrip("+=-").upper()


def manual_key(project_id: str) -> str:
    return f"scene_hierarchy:{project_id}"


def manual(store, project_id: str) -> dict:
    try:
        raw = json.loads(store.get_library_meta(manual_key(project_id)) or "{}")
    except (ValueError, TypeError):
        raw = {}
    return {k: {str(a): str(b) for a, b in (raw.get(k) or {}).items() if isinstance(b, str)} for k in ("contains", "mounted")}


def save_manual(store, project_id: str, changes: dict) -> dict:
    """changes {contains: {location code: parent code ("" = not set by hand)}, mounted: {key: support}}."""
    cur = manual(store, project_id)
    for k in ("contains", "mounted"):
        for a, b in ((changes or {}).get(k) or {}).items():
            a, b = str(a)[:200], str(b or "")[:200]
            if b:
                cur[k][a] = b
            else:
                cur[k].pop(a, None)
    store.set_library_meta(manual_key(project_id), json.dumps(cur, ensure_ascii=False))
    return cur


def mounted3d_key(project_id: str) -> str:
    return f"scene_mounted3d:{project_id}"


def stored3d(store, project_id: str, model_id: str = None) -> dict:
    """The "Mounted on" computed by EtapX 3DInsight when the model was loaded (rays on the surfaces) and stored with
    the project: {model_id, version, mounted: {node index: support name}} -- {} if none (or for another model)."""
    try:
        raw = json.loads(store.get_library_meta(mounted3d_key(project_id)) or "{}")
    except (ValueError, TypeError):
        raw = {}
    if (not isinstance(raw, dict) or not raw.get("mounted")) and model_id:
        # stored with the project the model belongs to (EtapX 3DInsight) -- the scene may be read from its parent project
        try:
            owner = (store.get_insight_model(model_id) or {}).get("project_id")
        except Exception:  # noqa: BLE001 -- the model removed meanwhile
            owner = None
        if owner and owner != project_id:
            try:
                raw = json.loads(store.get_library_meta(mounted3d_key(owner)) or "{}")
            except (ValueError, TypeError):
                raw = {}
    if not isinstance(raw, dict) or (model_id and raw.get("model_id") != model_id):
        return {}
    return raw


def save_stored3d(store, project_id: str, body: dict) -> dict:
    """Stored as computed by EtapX 3DInsight (user decision 2026-11-16): {model_id, version, mounted {index: name}}."""
    mid = str((body or {}).get("model_id") or "")[:80]
    if not mid:
        raise ValueError("model_id required")
    m = (body or {}).get("mounted") or {}
    if not isinstance(m, dict):
        raise ValueError("mounted must be an object {node index: support name}")
    clean_m = {}
    for k, v in list(m.items())[:20000]:
        try:
            clean_m[str(int(k))] = str(v or "")[:200]
        except (TypeError, ValueError):
            continue
    rec = {"model_id": mid, "version": int((body or {}).get("version") or 0), "mounted": {k: v for k, v in clean_m.items() if v}}
    # the other supports the rays met, nearest first (the mounting rules choose among them by kind)
    cands = (body or {}).get("cands") or {}
    if isinstance(cands, dict):
        cc = {}
        for k, v in list(cands.items())[:20000]:
            try:
                key = str(int(k))
            except (TypeError, ValueError):
                continue
            if isinstance(v, list):
                names = [str(x)[:200] for x in v[:8] if x]
                if names:
                    cc[key] = names
        if cc:
            rec["cands"] = cc
    store.set_library_meta(mounted3d_key(project_id), json.dumps(rec, ensure_ascii=False))
    return {"model_id": mid, "version": rec["version"], "count": len(rec["mounted"])}


def _key_norm(k: str) -> str:
    return re.sub(r"[^0-9a-z]+", "", str(k or "").lower())


def hier_prop(props: Optional[dict], path: str):
    """The value of the property named in a hierarchy rule: its full path ("harness.Mounted on"), else -- the name of
    the property alone ("Mounted on", "mounted_on") -- the property of that name in any group of the Digital twin
    (user report 2026-11-16: "U105 Mounted on (harness) = U103" not read by a rule "Mounted on")."""
    from .scene_identify import prop_value
    if not props or not path:
        return None
    path = str(path).strip()
    if path.lower().startswith("extras."):
        path = path[7:]
    v = prop_value(props, path)
    if v not in (None, ""):
        return v
    want = _key_norm(path)
    if not want:
        return None
    for k, val in props.items():  # the last part(s) of the key: "harness.Mounted on" ends with "Mounted on"
        if val in (None, ""):
            continue
        parts = str(k).split(".")
        if any(_key_norm(".".join(parts[i:])) == want for i in range(1, len(parts))):
            return val
    return None


def compute(nodes: list, props: dict, locations: list, objects: list, settings: Optional[dict], hand: Optional[dict] = None,
            mounted3d: Optional[dict] = None, cands3d: Optional[dict] = None) -> dict:
    """{contains: {location code: {parent, via "manual"|"prop"|"tree", value}}, mounted: {key: {on, on_kind
    "object"|"location", via, value}}} -- key of a mounted object: its item key ("object:12", "strip:B05-0"),
    of a location: "location:<code>"."""
    from .scene_identify import prop_value
    st = clean(settings) if not isinstance(settings, dict) or "contains" not in settings else settings
    hand = hand or {"contains": {}, "mounted": {}}
    by_idx = {n["index"]: n for n in nodes}
    loc_of_node, loc_by_norm = {}, {}
    for l in locations:
        for o in l.get("objects") or ([l["object"]] if l.get("object") else []):
            loc_of_node[o["index"]] = l
        for v in (l["code"], l.get("label"), (l.get("object") or {}).get("name")):
            if v:
                loc_by_norm.setdefault(_norm(v), l)
    obj_of_node, obj_by_norm = {}, {}
    for o in objects:
        if o.get("index") is not None and not o.get("deduced"):
            obj_of_node.setdefault(o["index"], o)
        for v in (o.get("name"), o.get("code")):
            if v:
                obj_by_norm.setdefault(_norm(v), o)

    def ancestor(idx, pick):
        p = (by_idx.get(idx) or {}).get("parent")
        while p is not None and p in by_idx:
            hit = pick(p)
            if hit:
                return hit
            p = by_idx[p].get("parent")
        return None

    contains = {}
    rc = st["contains"]
    if rc["enabled"]:
        for l in locations:
            code, idx = l["code"], (l.get("object") or {}).get("index")
            got = None
            if hand["contains"].get(code):
                got = {"parent": hand["contains"][code], "via": "manual", "value": ""}
            if not got and rc["prop"] and idx is not None:
                v = hier_prop(props.get(idx), rc["prop"])
                p = loc_by_norm.get(_norm(v)) if v not in (None, "") else None
                if p and p["code"] != code:
                    got = {"parent": p["code"], "via": "prop", "value": str(v)}
                elif v not in (None, ""):
                    got = {"parent": "", "via": "prop", "value": str(v), "unknown": True}
            if (not got or got.get("unknown")) and rc["tree"] and idx is not None:
                p = ancestor(idx, lambda k: loc_of_node.get(k) if loc_of_node.get(k) and loc_of_node[k]["code"] != code else None)
                if p:
                    got = {"parent": p["code"], "via": "tree", "value": ""}
            if got:
                contains[code] = got
        # no cycle: a location is never inside itself (the last link of a loop is dropped)
        for code in list(contains):
            seen, c = {code}, contains[code].get("parent")
            while c and c in contains:
                if c in seen:
                    contains.pop(code, None)
                    break
                seen.add(c)
                c = contains[c].get("parent")

    # ---- the support read from the geometry: boxes of the 3D model (world), as EtapX 3DInsight "Mounted on"
    def box(idx):
        n = by_idx.get(idx) or {}
        b = n.get("subtree_bbox") or n.get("bbox")
        return b if b and len(b) == 2 and len(b[0]) == 3 else None
    loc_list = list(locations)
    cands = []  # (box, volume, named support, item): the objects and locations a thing can be mounted on
    for o in objects:
        if o.get("deduced") or o.get("index") is None or o.get("kind") in ("wire", "cable", "terminal"):
            continue
        b = box(o["index"])
        if b:
            cands.append((b, _vol(b), bool(SUPPORT_RE.search(str(o.get("name") or ""))), o))
    for l in locations:
        idx = (l.get("object") or {}).get("index")
        b = box(idx) if idx is not None else None
        if b:
            cands.append((b, _vol(b), bool(SUPPORT_RE.search(str((l.get("object") or {}).get("name") or ""))), l))
    geo_memo = {}

    def geo_support(idx):
        if idx in geo_memo:
            return geo_memo[idx]
        b = box(idx)
        best = None
        if b:
            lo, hi = b
            size = [hi[k] - lo[k] for k in range(3)]
            vol, diag = _vol(b), (size[0] ** 2 + size[1] ** 2 + size[2] ** 2) ** 0.5
            reach = max(0.03, diag * 0.15)
            own_anc = set()
            p = (by_idx.get(idx) or {}).get("parent")
            while p is not None and p in by_idx and len(own_anc) < 64:
                own_anc.add(p)
                p = by_idx[p].get("parent")
            for cb, cv, named, it in cands:
                cidx = it.get("index") if "index" in it else (it.get("object") or {}).get("index")
                ext = max(cb[1][k] - cb[0][k] for k in range(3))
                if cidx == idx or ext < max(size):  # a support is larger than what it holds (a long thin rail too)
                    continue
                clo, chi = cb
                if all(clo[k] <= lo[k] and chi[k] >= hi[k] for k in range(3)) and cidx in own_anc:
                    continue  # what holds it in the tree (its cabinet, its room): not what it is mounted on
                for a in range(3):
                    gap = max(lo[a] - chi[a], clo[a] - hi[a])  # > 0: apart along this axis; <= 0: overlapping
                    if gap > reach or gap < -max(0.002, 0.05 * size[a]):
                        continue  # not a face against it (too far, or deep inside it)
                    u, w = (a + 1) % 3, (a + 2) % 3
                    ou = min(hi[u], chi[u]) - max(lo[u], clo[u])
                    ow = min(hi[w], chi[w]) - max(lo[w], clo[w])
                    if ou <= 0 or ow <= 0:
                        continue
                    face = max(1e-9, size[u] * size[w])
                    # the nearest face first (what a ray from the object meets first), then a support named as such,
                    # then the largest contact, then the smallest object
                    score = (-round(max(gap, 0), 3), 1 if named else 0, min(1.0, ou * ow / face), -cv)
                    if best is None or score > best[0]:
                        best = (score, it)
                    break
        geo_memo[idx] = best[1] if best else None
        return geo_memo[idx]

    # ---- the mounting rules by kind (rail on mounting plate...): a support of an allowed kind, in their order
    from .scene_identify import KIND_TEXT

    def kind_toks(it):
        if it in loc_list:
            return {"location", "enclosure"}
        k = str(it.get("kind") or "")
        toks = {_key_norm(_bare(k))}
        for v in KIND_TEXT.get(k, ()):
            toks.add(_key_norm(v))
        if k.startswith("x_") and it.get("label"):
            toks.add(_key_norm(it["label"]))
        return toks - {""}

    rules_k = [({_key_norm(_bare(k)) for k in r["kinds"]}, [_key_norm(_bare(x)) for x in r["on"]], r) for r in kind_rules(st["mounted"])]

    def allowed_for(it):
        t = kind_toks(it)
        return next(((on, r) for ks, on, r in rules_k if t & ks), (None, None))

    by_tok = {}

    def cands_by_tok():  # the candidate supports by kind token, built once
        if not by_tok and cands:
            for c in cands:
                for t in kind_toks(c[3]):
                    by_tok.setdefault(t, []).append(c)
            by_tok.setdefault("", [])
        return by_tok

    def geo_kind(idx, tok, it):  # the nearest box of that kind touching / holding the object (a cabinet holds its plate)
        b = box(idx)
        if not b:
            return None
        lo, hi = b
        size = [hi[k] - lo[k] for k in range(3)]
        reach = max(0.03, (size[0] ** 2 + size[1] ** 2 + size[2] ** 2) ** 0.5 * 0.15)
        best = None
        for cb, cv, _named, c in cands_by_tok().get(tok, ()):
            if c is it:
                continue
            cidx = c.get("index") if "index" in c else (c.get("object") or {}).get("index")
            if cidx == idx or max(cb[1][k] - cb[0][k] for k in range(3)) < max(size):
                continue
            d = max(max(lo[k] - cb[1][k], cb[0][k] - hi[k], 0) for k in range(3))
            if d > reach:
                continue
            sc = (-round(d, 3), -cv)
            if best is None or sc > best[0]:
                best = (sc, c)
        return best[1] if best else None

    def by_rule(it, idx, name3d):
        allowed, r = allowed_for(it)
        if not allowed:
            return None
        names = list((cands3d or {}).get(str(idx)) or []) or ([name3d] if name3d else [])
        txt = f"{', '.join(r['kinds'])} → {', '.join(r['on'])}"
        for tok in allowed:
            for nm in names:  # the supports the rays of EtapX 3DInsight met, nearest first
                c = obj_by_norm.get(_norm(nm)) or loc_by_norm.get(_norm(nm))
                if c and c is not it and tok in kind_toks(c):
                    return {"on": c.get("code") or c.get("name"), "on_kind": "location" if c in loc_list else "object",
                            "via": "rule", "value": txt}
            g = geo_kind(idx, tok, it) if idx is not None else None
            if g:
                return {"on": g.get("code") or g.get("name"), "on_kind": "location" if g in loc_list else "object",
                        "via": "rule", "value": txt}
        return None

    mounted = {}
    rm = st["mounted"]
    # the property "Mounted on" / "Monté sur" that the object has not: the field of that name in the panel of EtapX
    # 3DInsight -- its geometry (the face in contact), even with the geometry box unticked (user 2026-11-16: "On voit
    # bien que U103 est monté sur U105", the panel showing "Mounted on U105__6 (10 mm away)")
    use3d = bool(rm.get("geo")) or _key_norm(rm.get("prop")) in ("mountedon", "montesur", "montsur")
    if rm["enabled"]:
        targets = [(o["key"], o.get("index"), o.get("name"), o) for o in objects if not o.get("deduced")]
        targets += [(f"location:{l['code']}", (l.get("object") or {}).get("index"), l["code"], l) for l in locations]
        for key, idx, own, it in targets:
            got = None
            if hand["mounted"].get(key):
                hv = hand["mounted"][key]  # typed by hand: an object, a location, or a 3D object no rule recognises
                o, l = obj_by_norm.get(_norm(hv)), loc_by_norm.get(_norm(hv))
                got = {"on": (o.get("code") or o["name"]) if o else (l["code"] if l else hv),
                       "on_kind": "object" if o else ("location" if l else ""), "via": "manual", "value": hv}
            if not got and rm["prop"] and idx is not None:
                v = hier_prop(props.get(idx), rm["prop"])
                if v not in (None, ""):
                    o = obj_by_norm.get(_norm(v))
                    l = loc_by_norm.get(_norm(v))
                    if o and o is not it:
                        got = {"on": o.get("code") or o["name"], "on_kind": "object", "via": "prop", "value": str(v)}
                    elif l and l is not it:
                        got = {"on": l["code"], "on_kind": "location", "via": "prop", "value": str(v)}
                    else:
                        got = {"on": str(v), "on_kind": "", "via": "prop", "value": str(v), "unknown": True}
            # the geometry, as computed by EtapX 3DInsight when the model was loaded and stored (rays on the surfaces)
            name3d = (mounted3d or {}).get(str(idx)) if idx is not None and use3d else None
            # the mounting rule of its kind first (a rail on its mounting plate, not on the duct beside it); none of an
            # allowed kind near it: the geometry as it is (a pilot light on its door)
            if (not got or got.get("unknown")) and use3d:
                got = by_rule(it, idx, name3d) or got
            if (not got or got.get("unknown")) and name3d:
                o, l = obj_by_norm.get(_norm(name3d)), loc_by_norm.get(_norm(name3d))
                if o and o is not it:
                    got = {"on": o.get("code") or o["name"], "on_kind": "object", "via": "3d", "value": name3d}
                elif l and l is not it:
                    got = {"on": l["code"], "on_kind": "location", "via": "3d", "value": name3d}
                elif not o and not l:
                    got = {"on": name3d, "on_kind": "", "via": "3d", "value": name3d}  # a 3D object no rule recognises
            if (not got or got.get("unknown")) and rm["tree"] and idx is not None:
                p = (by_idx.get(idx) or {}).get("parent")
                if p is not None:
                    o, l = obj_of_node.get(p), loc_of_node.get(p)
                    if o and o is not it:
                        got = {"on": o.get("code") or o["name"], "on_kind": "object", "via": "tree", "value": ""}
                    elif l and l is not it:
                        got = {"on": l["code"], "on_kind": "location", "via": "tree", "value": ""}
            if (not got or got.get("unknown")) and use3d and idx is not None and not mounted3d:
                g = geo_support(idx)  # the model not opened in EtapX 3DInsight yet: its boxes, as a first estimate
                if g and g is not it:
                    if g in loc_list:
                        got = {"on": g["code"], "on_kind": "location", "via": "geo", "value": ""}
                    else:
                        got = {"on": g.get("code") or g["name"], "on_kind": "object", "via": "geo", "value": ""}
            if got:
                mounted[key] = got
    return {"contains": contains, "mounted": mounted, "settings": st}


def _vol(b) -> float:
    return max(1e-12, (b[1][0] - b[0][0]) * (b[1][1] - b[0][1]) * (b[1][2] - b[0][2]))


VIA_FR = {"rule": "règle de montage ({v})", "manual": "choisi à la main", "prop": "propriété {p} = « {v} »", "tree": "arborescence de la maquette 3D",
          "geo": "géométrie de la maquette 3D (face en contact)", "3d": "EtapX 3DInsight (face en contact)"}
VIA_EN = {"rule": "mounting rule ({v})", "manual": "chosen by hand", "prop": "property {p} = “{v}”", "tree": "tree of the 3D model",
          "geo": "geometry of the 3D model (face in contact)", "3d": "EtapX 3DInsight (face in contact)"}


def why(r: dict, prop: str, lang: str = "fr") -> str:
    t = (VIA_FR if lang == "fr" else VIA_EN)[r["via"]]
    return t.format(p=prop, v=r.get("value", ""))
