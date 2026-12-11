"""Manufacturing operations: what the workshop does to build a cabinet, by trade.

Two levels, like the functions of EtapX Catalog:

- the catalog (EtapX Catalog > "Opérations de fabrication"): the default operations shipped with
  EtapX (read-only, ids ``op.<category>.<name>``), classified by trade -- mechanical, electrical,
  assembly -- plus the organisation's own operations (table ``mfg_operations``, ids ``mop_...``),
  created, edited and deleted in the catalog;
- each customer environment (EtapX Admin > Rules > Manufacturing > Operations): the operations it
  uses, taken from the catalog, with some removed and some of its own added. Stored in the
  environment's settings (``settings.operations``). An environment that never chose keeps the
  default operations of the catalog, so nobody starts from scratch.

``settings.operations`` is ``None`` (not chosen: the default operations) or
``{"items": [...]}``, an ordered list where each item is either
``{"op": "<catalog id>"}`` (an operation of the catalog, shown as the catalog says) or
``{"id": "eop_...", "category", "name", "description"}`` (an operation of this environment only).

Nothing here touches a schematic; the list of operations is reference data only.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import Optional

from . import errors as E
from .errors import ApiError

CATEGORIES = ("mechanical", "electrical", "assembly")
CATEGORY_NAMES = {
    "mechanical": ("Mécanique", "Mechanical"),
    "electrical": ("Électrique", "Electrical"),
    "assembly": ("Assemblage", "Assembly"),
}
MAX_NAME, MAX_DESC = 160, 2000
MAX_ENV_ITEMS = 300

# (category, key, name fr, name en, description fr, description en) -- usual cabinet-building practice,
# ordered as they are usually done; the tests of IEC 61439-1 are named without their detail
_DEFAULTS = [
    # ---- mechanical: the enclosure and what is fixed to it
    ("mechanical", "enclosure_check", "Réception et contrôle de l'enveloppe", "Enclosure receipt and check",
     "Vérifier le modèle, les dimensions, l'indice de protection et l'état de l'armoire ou du coffret reçu.",
     "Check the model, dimensions, degree of protection and condition of the cabinet or box received."),
    ("mechanical", "enclosure_cutouts", "Découpes et perçages de l'enveloppe", "Enclosure cut-outs and drilling",
     "Découper et percer portes, toit, fond et côtés : appareils de façade, passages de câbles, ventilation.",
     "Cut and drill doors, roof, base and sides: door-mounted devices, cable entries, ventilation."),
    ("mechanical", "plate_machining", "Usinage de la plaque de montage", "Mounting plate machining",
     "Percer et tarauder la plaque de montage d'après le plan d'implantation.",
     "Drill and tap the mounting plate according to the layout drawing."),
    ("mechanical", "din_rails", "Coupe et pose des rails DIN", "DIN rails cutting and fitting",
     "Couper les rails à longueur et les fixer sur la plaque.",
     "Cut the rails to length and fix them on the plate."),
    ("mechanical", "ducts", "Coupe et pose des goulottes", "Wiring ducts cutting and fitting",
     "Couper les goulottes et leurs couvercles à longueur, les fixer sur la plaque.",
     "Cut the ducts and their covers to length, fix them on the plate."),
    ("mechanical", "busbars", "Usinage et pose du jeu de barres", "Busbar machining and fitting",
     "Couper, percer et cintrer les barres de cuivre, poser les supports et les barres.",
     "Cut, drill and bend the copper bars, fit the supports and the bars."),
    ("mechanical", "glands", "Pose des presse-étoupes et passe-câbles", "Cable glands and entries fitting",
     "Monter les presse-étoupes, plaques passe-câbles et obturateurs.",
     "Fit the cable glands, cable entry plates and blanking plugs."),
    ("mechanical", "climate", "Pose de la ventilation et de la climatisation", "Ventilation and cooling fitting",
     "Monter ventilateurs, grilles filtrantes, climatiseur ou résistance de chauffage.",
     "Fit fans, filter grilles, air conditioner or anti-condensation heater."),
    ("mechanical", "enclosure_accessories", "Pose des accessoires de l'enveloppe", "Enclosure accessories fitting",
     "Serrures, poignées, socle, éclairage d'armoire, porte-documents.",
     "Locks, handles, plinth, cabinet lighting, document pocket."),
    # ---- electrical: wires, connections, tests
    ("electrical", "wire_prep", "Préparation des fils", "Wire preparation",
     "Couper les fils à longueur et les dénuder, d'après la liste de câblage.",
     "Cut the wires to length and strip them, according to the wiring list."),
    ("electrical", "crimping", "Sertissage des embouts et cosses", "Ferrule and lug crimping",
     "Sertir les embouts (simples ou doubles) et les cosses adaptés à la section.",
     "Crimp the ferrules (single or twin) and lugs suited to the cross-section."),
    ("electrical", "power_wiring", "Câblage puissance", "Power wiring",
     "Câbler les circuits de puissance : arrivée, protections, départs.",
     "Wire the power circuits: incoming supply, protective devices, outgoing feeders."),
    ("electrical", "control_wiring", "Câblage commande", "Control wiring",
     "Câbler les circuits de commande et de signalisation.",
     "Wire the control and signalling circuits."),
    ("electrical", "door_wiring", "Câblage des appareils de porte", "Door devices wiring",
     "Câbler boutons, voyants, IHM et appareils de mesure de la porte, avec le passage de charnière.",
     "Wire the door push buttons, pilot lights, HMI and meters, with the hinge crossing."),
    ("electrical", "terminal_wiring", "Raccordement des borniers", "Terminal strip wiring",
     "Raccorder les fils internes sur les borniers d'interface.",
     "Connect the internal wires to the interface terminal strips."),
    ("electrical", "earthing", "Raccordement des conducteurs de protection", "Protective conductors connection",
     "Raccorder PE, masses et liaisons équipotentielles (porte, plaque, enveloppe).",
     "Connect PE, exposed conductive parts and bonding (door, plate, enclosure)."),
    ("electrical", "field_cables", "Raccordement des câbles extérieurs", "External cables connection",
     "Raccorder les câbles d'arrivée et de départ quand ils sont posés en atelier.",
     "Connect the incoming and outgoing cables when they are laid in the workshop."),
    ("electrical", "marking", "Repérage des fils et câbles", "Wire and cable marking",
     "Poser les repères de fils (aux deux extrémités) et de câbles.",
     "Fit the wire markers (at both ends) and the cable markers."),
    ("electrical", "torque_check", "Contrôle des serrages", "Tightening check",
     "Vérifier le serrage des connexions aux couples prescrits.",
     "Check the connections are tightened to the specified torques."),
    ("electrical", "continuity_test", "Contrôle de continuité", "Continuity test",
     "Vérifier le câblage point à point et la continuité du circuit de protection.",
     "Check the wiring point to point and the continuity of the protective circuit."),
    ("electrical", "insulation_test", "Mesure d'isolement", "Insulation measurement",
     "Mesurer la résistance d'isolement des circuits.",
     "Measure the insulation resistance of the circuits."),
    ("electrical", "dielectric_test", "Essai diélectrique", "Dielectric test",
     "Essai de tenue diélectrique, parmi les vérifications individuelles de série (IEC 61439-1).",
     "Dielectric withstand test, among the routine verifications (IEC 61439-1)."),
    ("electrical", "functional_test", "Essais fonctionnels sous tension", "Powered functional tests",
     "Mettre sous tension et vérifier le fonctionnement de chaque circuit.",
     "Power up and check that each circuit works."),
    # ---- assembly: the kit, the devices, the finish
    ("assembly", "kitting", "Préparation du kit", "Kitting",
     "Prélever les composants d'après la nomenclature de fabrication et vérifier les références.",
     "Pick the components from the manufacturing bill of materials and check the references."),
    ("assembly", "devices_mounting", "Montage des appareils", "Device mounting",
     "Monter les appareils sur rails et plaque d'après le plan d'implantation.",
     "Mount the devices on the rails and plate according to the layout drawing."),
    ("assembly", "terminal_strips", "Montage des borniers", "Terminal strip assembly",
     "Monter les bornes, cloisons, butées et ponts des borniers.",
     "Assemble the terminals, partitions, end stops and bridges of the strips."),
    ("assembly", "door_devices", "Montage des appareils de porte", "Door devices mounting",
     "Monter boutons, voyants, IHM et appareils de mesure sur la porte.",
     "Mount push buttons, pilot lights, HMI and meters on the door."),
    ("assembly", "plate_install", "Mise en place de la plaque équipée", "Equipped plate installation",
     "Poser la plaque de montage équipée dans l'enveloppe et la fixer.",
     "Put the equipped mounting plate in the enclosure and fix it."),
    ("assembly", "device_labels", "Étiquetage des appareils", "Device labelling",
     "Poser les repères d'appareils et les étiquettes de façade.",
     "Fit the device markers and the door labels."),
    ("assembly", "nameplate", "Plaque signalétique", "Nameplate",
     "Poser la plaque signalétique de l'ensemble (constructeur, caractéristiques assignées).",
     "Fit the assembly's nameplate (manufacturer, ratings)."),
    ("assembly", "cleaning", "Nettoyage de l'armoire", "Cabinet cleaning",
     "Retirer copeaux, chutes de fils et poussières ; refermer les goulottes.",
     "Remove swarf, wire offcuts and dust; close the ducts."),
    ("assembly", "final_inspection", "Contrôle visuel final", "Final visual inspection",
     "Vérifier la conformité aux plans, le repérage, les protections et l'indice de protection.",
     "Check conformity with the drawings, marking, guards and degree of protection."),
    ("assembly", "documentation", "Dossier de l'armoire", "Cabinet documentation",
     "Joindre les schémas à jour et le rapport d'essais dans le porte-documents.",
     "Put the up-to-date drawings and the test report in the document pocket."),
    ("assembly", "packing", "Emballage et expédition", "Packing and shipping",
     "Protéger, emballer et préparer l'armoire pour le transport.",
     "Protect, pack and prepare the cabinet for transport."),
]

DEFAULTS = [{"id": f"op.{c}.{k}", "category": c, "name": nf, "name_en": ne, "description": df, "description_en": de,
             "editable": False, "origin": "reference"} for c, k, nf, ne, df, de in _DEFAULTS]
_BY_ID = {o["id"]: o for o in DEFAULTS}

SCHEMA = """
CREATE TABLE IF NOT EXISTS mfg_operations (
    id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
"""
_ID = re.compile(r"^mop_[0-9a-f]{12}$")
_ENV_ID = re.compile(r"^eop_[0-9a-f]{12}$")


def _ensure_schema(store) -> None:
    """The table of the organisation's operations, created on first use (no change to store.py)."""
    if getattr(store, "_mop_schema", False):
        return
    with store._lock:
        store.conn.executescript(SCHEMA)
        store.conn.commit()
    store._mop_schema = True


def _bad(msg: str):
    raise ApiError(E.VALIDATION_ERROR, msg)


def _text(v, n: int, what: str, required: bool = False) -> str:
    if v is None:
        v = ""
    if not isinstance(v, str):
        _bad(f"{what} must be a string")
    v = v.strip()
    if len(v) > n:
        _bad(f"{what} is too long (max {n})")
    if required and not v:
        _bad(f"{what} must not be empty")
    return v


def _category(v) -> str:
    if v not in CATEGORIES:
        _bad(f"category must be one of {', '.join(CATEGORIES)}")
    return v


def _author(v) -> str:
    if isinstance(v, dict):
        v = v.get("name") or v.get("email") or ""
    return str(v or "").strip()[:120]


def _row_view(r) -> dict:
    return {"id": r["id"], "category": r["category"], "name": r["name"], "name_en": "", "description": r["description"] or "",
            "description_en": "", "editable": True, "origin": "catalog", "author": r["author"] or "",
            "created_at": r["created_at"], "updated_at": r["updated_at"]}


# ---------------------------------------------------------------------- the catalog


def categories() -> list:
    return [{"id": c, "name": CATEGORY_NAMES[c][0], "name_en": CATEGORY_NAMES[c][1]} for c in CATEGORIES]


def list_catalog(store) -> dict:
    """The default operations then the organisation's own, each with its category."""
    _ensure_schema(store)
    with store._lock:
        rows = store.conn.execute("SELECT * FROM mfg_operations ORDER BY created_at, id").fetchall()
    ops = [dict(o) for o in DEFAULTS] + [_row_view(r) for r in rows]
    return {"categories": categories(), "operations": ops}


def get(store, op_id: str) -> dict:
    if op_id in _BY_ID:
        return dict(_BY_ID[op_id])
    _ensure_schema(store)
    with store._lock:
        r = store.conn.execute("SELECT * FROM mfg_operations WHERE id=?", (op_id,)).fetchone() if _ID.match(op_id or "") else None
    if r is None:
        raise ApiError(E.NOT_FOUND, f"no such operation: {op_id}")
    return _row_view(r)


def create(store, body: dict) -> dict:
    if not isinstance(body, dict):
        _bad("JSON object expected")
    _ensure_schema(store)
    cat = _category(body.get("category"))
    name = _text(body.get("name"), MAX_NAME, "name", required=True)
    desc = _text(body.get("description"), MAX_DESC, "description")
    oid, now = "mop_" + uuid.uuid4().hex[:12], time.time()
    with store._lock:
        store.conn.execute("INSERT INTO mfg_operations (id, category, name, description, author, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                           (oid, cat, name, desc, _author(body.get("author")), now, now))
        store.conn.commit()
    return get(store, oid)


def update(store, op_id: str, body: dict) -> dict:
    if op_id in _BY_ID:
        _bad("default operations are read-only: create an operation of your own instead")
    cur = get(store, op_id)
    if not isinstance(body, dict):
        _bad("JSON object expected")
    cat = _category(body["category"]) if "category" in body else cur["category"]
    name = _text(body["name"], MAX_NAME, "name", required=True) if "name" in body else cur["name"]
    desc = _text(body["description"], MAX_DESC, "description") if "description" in body else cur["description"]
    with store._lock:
        store.conn.execute("UPDATE mfg_operations SET category=?, name=?, description=?, updated_at=? WHERE id=?",
                           (cat, name, desc, time.time(), op_id))
        store.conn.commit()
    return get(store, op_id)


def usage(store, op_id: str) -> list:
    """The environments whose list names this catalog operation: [{id, code, name}]."""
    with store._lock:
        if not store.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='admin_environments'").fetchone():
            return []
        rows = store.conn.execute("SELECT id, code, name, settings_json FROM admin_environments").fetchall()
    out = []
    for r in rows:
        try:
            ops = (json.loads(r["settings_json"] or "{}") or {}).get("operations")
        except (ValueError, TypeError):
            ops = None
        if isinstance(ops, dict) and any(isinstance(i, dict) and i.get("op") == op_id for i in ops.get("items") or []):
            out.append({"id": r["id"], "code": r["code"], "name": r["name"]})
    return out


def delete(store, op_id: str) -> dict:
    """Deletes an operation of the organisation. The environments that used it simply no longer
    show it (their lists keep the other operations); the answer names them."""
    if op_id in _BY_ID:
        _bad("default operations cannot be deleted: remove them from an environment instead")
    get(store, op_id)
    used = usage(store, op_id)
    with store._lock:
        store.conn.execute("DELETE FROM mfg_operations WHERE id=?", (op_id,))
        store.conn.commit()
    return {"environments": used}


# ---------------------------------------------------------------------- per environment


def clean_env_operations(raw, store=None):
    """Validates ``settings.operations`` (see the module docstring). ``None`` = the defaults.
    Catalog ids must exist (when a store is given); an operation appears once."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("items"), list):
        _bad("operations: {items: [...]} or null expected")
    items = raw["items"]
    if len(items) > MAX_ENV_ITEMS:
        _bad(f"operations: {MAX_ENV_ITEMS} at most")
    known = None
    if store is not None:
        _ensure_schema(store)
        with store._lock:
            known = {r[0] for r in store.conn.execute("SELECT id FROM mfg_operations").fetchall()} | set(_BY_ID)
    out, seen = [], set()
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            _bad(f"operations[{i}]: object expected")
        if it.get("op"):
            oid = it["op"]
            if not isinstance(oid, str) or not (oid in _BY_ID or _ID.match(oid)):
                _bad(f"operations[{i}]: unknown operation {oid!r}")
            if known is not None and oid not in known:
                _bad(f"operations[{i}]: unknown operation {oid!r}")
            if oid in seen:
                continue
            seen.add(oid)
            out.append({"op": oid})
        else:
            eid = it.get("id") or ("eop_" + uuid.uuid4().hex[:12])
            if not isinstance(eid, str) or not _ENV_ID.match(eid):
                _bad(f"operations[{i}]: invalid id")
            if eid in seen:
                continue
            seen.add(eid)
            out.append({"id": eid, "category": _category(it.get("category")),
                        "name": _text(it.get("name"), MAX_NAME, f"operations[{i}].name", required=True),
                        "description": _text(it.get("description"), MAX_DESC, f"operations[{i}].description")})
    return {"items": out}


def resolve(store, setting) -> dict:
    """The operations an environment uses, in its order: {configured, operations: [{id, category,
    name, name_en, description, description_en, origin: reference|catalog|environment}], missing}.
    ``missing``: catalog operations the list names but that were deleted since (not shown)."""
    cat = {o["id"]: o for o in list_catalog(store)["operations"]}
    if not isinstance(setting, dict):
        return {"configured": False, "operations": [dict(o) for o in DEFAULTS], "missing": []}
    ops, missing = [], []
    for it in setting.get("items") or []:
        if it.get("op"):
            o = cat.get(it["op"])
            if o is None:
                missing.append(it["op"])
            else:
                ops.append(dict(o))
        elif it.get("id"):
            ops.append({"id": it["id"], "category": it.get("category"), "name": it.get("name") or "", "name_en": "",
                        "description": it.get("description") or "", "description_en": "", "editable": True, "origin": "environment"})
    return {"configured": True, "operations": ops, "missing": missing}


def for_environment(store, env_id: str) -> dict:
    from . import admin as A

    env = A.get_environment(store, env_id)
    out = resolve(store, (env.get("settings") or {}).get("operations"))
    out["environment"] = {"id": env["id"], "code": env["code"], "name": env["name"]}
    return out


def for_project(store, project_id: str) -> dict:
    """The operations of the project's environment (the defaults when it has none)."""
    from . import admin as A

    try:
        env = A.project_environment(store, project_id)
    except Exception:  # no EtapX Admin tables yet
        env = None
    out = resolve(store, ((env or {}).get("settings") or {}).get("operations"))
    out["environment"] = {"id": env["id"], "code": env["code"], "name": env["name"]} if env else None
    return out
