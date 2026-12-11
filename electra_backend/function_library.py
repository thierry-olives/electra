"""EtapX Catalog: the function library, independent of any project.

Three sources, one list:
  * reference functions (function_catalog.py): the standard functions of an
    IEC installation, read-only; those with a generator recipe can be inserted
    directly ("schéma généré"), the others are listed "sans schéma";
  * user variants (kind "variant"): a recipe saved under its own name, family
    and default parameters ("Pompe de relevage 7,5 kW 24 VDC");
  * user schematics (kind "fragment"): a selection saved from the editor
    (electra-fragment/1, symbol definitions included), inserted on a new folio.

User entries live in the store's library_functions table: they are shared by
every project of the database, created / edited / deleted here, never through
a project's pipeline (they are not project data). Inserting one into a project
does go through the pipeline (generate_circuit / insert_fragment), so the
project change is previewed, DRC-checked and undoable like any other.
"""

from __future__ import annotations

import json

from qet_parser.model import QetParseError

from . import errors as E
from . import function_catalog as C
from .errors import ApiError

MAX_FRAGMENT_BYTES = 4_000_000
KINDS = ("variant", "fragment")


def _recipes():
    from .assistant import recipes
    return recipes


def _recipe_doc(recipe_id):
    r = _recipes().RECIPES.get(recipe_id)
    if r is None:
        return None
    return {"id": r.id, "name": r.name, "name_en": r.name_en, "params": r.params}


# ---------------------------------------------------------------- packs (ready-made user functions)

PACKS = ("qet_examples",)


def load_pack(name: str) -> dict:
    import os
    if name not in PACKS:
        raise ApiError(E.NOT_FOUND, f"no such library pack: {name}")
    path = os.path.join(os.path.dirname(__file__), "library_packs", f"{name}.json")
    if not os.path.exists(path):
        raise ApiError(E.NOT_FOUND, f"library pack not built: {name}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# examples were first labelled "Exemple QElectroTech"; they are now "Exemple EtapX Catalog"
_OLD_EXAMPLE = ("Exemple QElectroTech", "Exemples QElectroTech")
_NEW_EXAMPLE = ("Exemple EtapX Catalog", "Exemples EtapX Catalog")


def _relabel(text: str) -> str:
    for old, new in zip(_OLD_EXAMPLE, _NEW_EXAMPLE):
        text = (text or "").replace(old, new)
    return text


def import_pack(store, name: str) -> dict:
    """Add the pack's functions to the user library (editable / deletable like any
    other); functions already imported from it (same source) are skipped."""
    pack = load_pack(name)
    have = {_relabel(u.get("source")) for u in store.list_library_functions()}
    added = 0
    for f in pack["functions"]:
        if f["source"] in have:
            continue
        store.create_library_function({
            "kind": "fragment", "family": f["family"], "name": f["name"], "description": f.get("description", ""),
            "iec_class": (C.get(f["reference_id"]) or {}).get("iec_class", "") if f.get("reference_id") else "",
            "reference_id": f.get("reference_id"), "fragment_json": json.dumps(f["fragment"]),
            "source": f["source"], "author": pack.get("title", ""),
        })
        added += 1
    store.set_library_meta(f"pack.{name}", "imported")
    return {"pack": name, "title": pack.get("title"), "added": added, "total": len(pack["functions"])}


def _seed(store) -> None:
    """First use of a database: the example packs are imported once (deleting
    them afterwards is respected -- they are not re-added automatically).
    Databases seeded with the first labels are relabelled once."""
    if store.get_library_meta("labels.examples") != "etapx":
        for old, new in zip(_OLD_EXAMPLE, _NEW_EXAMPLE):
            store.replace_in_library_texts(old, new)
        store.set_library_meta("labels.examples", "etapx")
    for name in PACKS:
        if store.get_library_meta(f"pack.{name}") is None:
            try:
                import_pack(store, name)
            except ApiError:
                store.set_library_meta(f"pack.{name}", "unavailable")


def list_all(store) -> dict:
    """Families + every function (reference and user), without fragment bodies."""
    _seed(store)
    user = store.list_library_functions()
    by_ref = {}
    for u in user:
        if u.get("reference_id"):
            by_ref.setdefault(u["reference_id"], []).append(u["id"])
    functions = []
    for f in C.FUNCTIONS:
        doc = _recipe_doc(f["recipe"]) if f["recipe"] else None
        functions.append({**f, "editable": False, "has_schema": bool(doc),
                          "params": doc["params"] if doc else {}, "defaults": {},
                          "user_variants": by_ref.get(f["id"], [])})
    for u in user:
        functions.append(_user_view(u))
    packs = []
    for name in PACKS:
        try:
            pk = load_pack(name)
            packs.append({"id": name, "title": pk.get("title"), "count": len(pk["functions"])})
        except ApiError:
            pass
    return {"families": C.families(), "functions": functions, "packs": packs}


def _user_view(u: dict) -> dict:
    doc = _recipe_doc(u.get("recipe")) if u.get("recipe") else None
    defaults = json.loads(u["params_json"]) if u.get("params_json") else {}
    ref = C.get(u["reference_id"]) if u.get("reference_id") else None
    return {
        "id": u["id"], "kind": u["kind"], "family": u["family"], "iec_class": u.get("iec_class") or "",
        "name": u["name"], "name_en": "", "description": u.get("description") or "", "description_en": "",
        "components": ref["components"] if ref else "", "standards": ref["standards"] if ref else "",
        "twin": ref["twin"] if ref else None, "twin_note": ref["twin_note"] if ref else "",
        "twin_note_en": ref["twin_note_en"] if ref else "",
        "recipe": u.get("recipe"), "reference_id": u.get("reference_id"),
        "editable": True, "has_schema": u["kind"] == "fragment" or bool(doc),
        "params": doc["params"] if doc and u["kind"] == "variant" else {}, "defaults": defaults,
        "source": u.get("source") or "", "author": u.get("author") or "",
        "created_at": u.get("created_at"), "updated_at": u.get("updated_at"),
        "fragment_size": u.get("fragment_size"),
    }


def get_function(store, function_id: str, with_fragment: bool = False) -> dict:
    if function_id.startswith("ref."):
        f = C.get(function_id)
        if f is None:
            raise ApiError(E.NOT_FOUND, f"no such function: {function_id}")
        doc = _recipe_doc(f["recipe"]) if f["recipe"] else None
        return {**f, "editable": False, "has_schema": bool(doc), "params": doc["params"] if doc else {}, "defaults": {}}
    u = store.get_library_function(function_id)
    out = _user_view({**u, "fragment_size": len(u["fragment_json"] or "")})
    if with_fragment and u.get("fragment_json"):
        out["fragment"] = json.loads(u["fragment_json"])
    return out


# ---------------------------------------------------------------- validation


def _err(msg):
    return ApiError(E.VALIDATION_ERROR, msg)


def _clean(body: dict, creating: bool) -> dict:
    out = {}
    families = {f[0] for f in C.FAMILIES}
    if creating or "kind" in body:
        kind = body.get("kind")
        if kind not in KINDS:
            raise _err(f"kind must be one of {', '.join(KINDS)}")
        out["kind"] = kind
    for key, limit in (("name", 120), ("description", 4000), ("iec_class", 4), ("source", 200), ("author", 120)):
        if key in body:
            v = body[key]
            if not isinstance(v, str):
                raise _err(f"{key} must be a string")
            v = v.strip()
            if len(v) > limit:
                raise _err(f"{key} is too long (max {limit})")
            out[key] = v
    if creating and not out.get("name"):
        raise _err("name must not be empty")
    if "name" in out and not out["name"]:
        raise _err("name must not be empty")
    if "family" in body or creating:
        fam = body.get("family") or "control"
        if fam not in families:
            raise _err(f"unknown family: {fam}")
        out["family"] = fam
    if "reference_id" in body:
        ref = body.get("reference_id") or None
        if ref is not None and C.get(ref) is None:
            raise _err(f"unknown reference function: {ref}")
        out["reference_id"] = ref
    return out


def _check_variant(recipe_id, params):
    recipes = _recipes()
    if recipe_id not in recipes.RECIPES:
        raise _err(f"unknown recipe: {recipe_id}")
    if not isinstance(params, dict):
        raise _err("params must be an object")
    r = recipes.RECIPES[recipe_id]
    unknown = set(params) - set(r.params)
    if unknown:
        raise _err(f"invalid parameter(s) for {recipe_id}: {', '.join(sorted(unknown))}")
    try:
        r.normalize(params)  # same checks as the generator (ranges, enums)
    except QetParseError as exc:
        raise _err(str(exc)) from None


def _check_fragment(fragment):
    if not isinstance(fragment, dict) or fragment.get("format") != "electra-fragment/1":
        raise _err("fragment must be an Electra clipboard fragment (copy_devices)")
    if not fragment.get("devices"):
        raise _err("the fragment is empty")
    raw = json.dumps(fragment)
    if len(raw) > MAX_FRAGMENT_BYTES:
        raise _err("the fragment is too large")
    return raw


def create(store, body: dict) -> dict:
    fields = _clean(body, creating=True)
    if fields["kind"] == "variant":
        recipe, params = body.get("recipe"), body.get("params") or {}
        if not recipe and fields.get("reference_id"):
            recipe = C.get(fields["reference_id"])["recipe"]
        _check_variant(recipe, params)
        fields.update(recipe=recipe, params_json=json.dumps(params))
        if not fields.get("reference_id"):
            ref = next((f for f in C.FUNCTIONS if f["recipe"] == recipe), None)
            fields["reference_id"] = ref["id"] if ref else None
        if not fields.get("iec_class") and fields.get("reference_id"):
            fields["iec_class"] = C.get(fields["reference_id"])["iec_class"]
    else:
        fields["fragment_json"] = _check_fragment(body.get("fragment"))
        if not fields.get("iec_class") and fields.get("reference_id"):
            fields["iec_class"] = C.get(fields["reference_id"])["iec_class"]
    fid = store.create_library_function(fields)
    return get_function(store, fid)


def update(store, function_id: str, body: dict) -> dict:
    if function_id.startswith("ref."):
        raise ApiError(E.VALIDATION_ERROR, "reference functions are read-only: save a variant instead")
    current = store.get_library_function(function_id)
    fields = _clean({k: v for k, v in body.items() if k != "kind"}, creating=False)
    if current["kind"] == "variant" and "params" in body:
        _check_variant(current["recipe"], body["params"] or {})
        fields["params_json"] = json.dumps(body["params"] or {})
    if current["kind"] == "fragment" and "fragment" in body:
        fields["fragment_json"] = _check_fragment(body["fragment"])
    store.update_library_function(function_id, fields)
    return get_function(store, function_id)


def delete(store, function_id: str) -> None:
    if function_id.startswith("ref."):
        raise ApiError(E.VALIDATION_ERROR, "reference functions cannot be deleted")
    store.delete_library_function(function_id)


# ---------------------------------------------------------------- preview (no project involved)

_PREVIEW_CACHE: "dict" = {}
_PREVIEW_CACHE_MAX = 64


def preview(store, function_id: str, params=None) -> dict:
    """Draw a library function on a scratch project and return its folios as SVG,
    so EtapX Catalog can show a function before any project is touched:
    {"folios": [{"title", "svg"}], "summary", "summary_en", "notes", "notes_en"}.
    Recipes use the given parameters (else the function's defaults); saved
    schematics are pasted as they are. Nothing is stored."""
    from qet_parser.fragments import paste_fragment
    from qet_parser.model import QetParseError
    from qet_parser.native import new_project
    from qet_parser import folio as F
    from qet_parser.render_svg import render_folio_svg

    f = get_function(store, function_id)
    if not f.get("has_schema"):
        return {"folios": [], "summary": "", "summary_en": "", "notes": [], "notes_en": []}
    if params is not None and not isinstance(params, dict):
        raise _err("params must be an object")
    values = dict(f.get("defaults") or {})
    values.update(params or {})
    key = (function_id, f.get("updated_at"), json.dumps(values, sort_keys=True, default=str))
    if key in _PREVIEW_CACHE:
        return _PREVIEW_CACHE[key]
    project = new_project("Aperçu")
    try:
        if f["kind"] == "fragment":
            full = get_function(store, function_id, with_fragment=True)
            d, _ = F.create_diagram(project, f["name"], None, None)
            res = paste_fragment(project, d.id, full["fragment"], dx=0, dy=0)
            n = len(res["created"])
            data = {"folios": [{"id": d.id, "title": d.title}],
                    "summary": f"{f['name']} : 1 folio, {n} symboles",
                    "summary_en": f"{f['name']}: 1 folio, {n} symbols", "notes": [], "notes_en": []}
        else:
            from .assistant import generator
            data = generator.generate(project, f["recipe"], values)["data"]
    except QetParseError as exc:
        raise _err(str(exc)) from None
    out = {"folios": [{"title": fo["title"], "svg": render_folio_svg(project, fo["id"])} for fo in data["folios"]],
           "summary": data.get("summary", ""), "summary_en": data.get("summary_en", ""),
           "notes": data.get("notes", []), "notes_en": data.get("notes_en", [])}
    if len(_PREVIEW_CACHE) >= _PREVIEW_CACHE_MAX:
        _PREVIEW_CACHE.pop(next(iter(_PREVIEW_CACHE)))
    _PREVIEW_CACHE[key] = out
    return out
