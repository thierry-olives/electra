"""EtapX Model: functions ("=") and locations ("+") identified from the 3D scene.

The 3D scene of the project (its EtapX 3DInsight .glb, see warehouse.project_scene) names
its objects ("Atelier", "Skid pompe P1", "=A1+CAB1 Armoire électrique"...). This module
reads those names and the object tree, deterministically (keyword rules, no AI), and
proposes:

- locations "+": rooms, buildings, cabinets, switchboards (a cabinet is always a
  location, never a function -- IEC 81346), or an explicit "+CODE" in a name;
- functions "=": equipment recognised by a keyword (pump, UPS, lighting, charging
  point...) or an explicit "=CODE" in a name. The objects below a recognised function
  are its components (a motor under a pump skid) and add evidence. Each function is
  compared with the reference functions of the catalogue (function_catalog.FUNCTIONS):
  * best candidate >= REF_THRESHOLD -> origin "reference": the reference function is
    taken as is (its name and description);
  * otherwise -> origin "project": a function specific to the project, named after
    the object; the candidate reference functions are kept so the person can choose;
- the location of each function: the nearest location among the parents of its
  object, else the location whose volume contains it.

Tag analysis rules (EtapX Admin, setting `tag_rules` of the customer environment of the project):
when the designation of the 3D model is free, or does not follow IEC 81346, the organisation says
how to read its tags: an ordered list of rules (starts with / ends with / contains / regular
expression -> location, function, component or ignored; the code taken from the tag or generated),
whether "=CODE" / "+CODE" in a name are read as IEC 81346 designations, and whether the keywords
below are still used after the rules. The first rule that matches wins. See TagRules.

Nothing is written by ``identify``: it returns a proposal. ``apply`` creates the
selected items (fl_nodes records, see store.py) with the object of the scene that
shows them (scene_node), the origin, the reference function and the proposal itself
(justification + candidate reference functions, kept in proposal_json).
"""

from __future__ import annotations

import json
import re
import time
import unicodedata
from typing import Optional

from . import errors as E
from . import function_catalog as FC
from .errors import ApiError

REF_THRESHOLD = 0.85
MAX_CANDIDATES = 5


def _ascii(v) -> str:
    """lower case, accents removed, punctuation -> spaces ("Éclairage d'atelier" -> "eclairage d atelier")."""
    s = unicodedata.normalize("NFKD", str(v or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9/]+", " ", s).split())


# ---- functions: (mnemonic, regex on _ascii(name), {reference id: score}) ------------------------
# The more specific rules come first; candidates of all the rules that match are merged (max score).
FUNCTION_RULES = [
    ("PU", r"\b(relevage|puisard|poste de relevement|level pump|sump pump|lift(ing)? station)\b",
     {"ref.pump_level_control": .92, "ref.dol_starter": .5}),
    ("PU", r"\b(surpresseur|surpression|booster)\b", {"ref.booster_pump": .92, "ref.vfd_drive": .5}),
    ("HVAC", r"\b(cta|centrale de traitement d air|chiller|groupe froid|pompe a chaleur|heat pump|climatiseur|"
             r"climatisation|hvac|ahu|rooftop|unite exterieure)\b", {"ref.hvac_unit_feeder": .9}),
    ("PU", r"\b(pompe(?! a chaleur)|pompes|pump(?! station)|pumps|motopompe)\b",
     {"ref.pump_level_control": .7, "ref.booster_pump": .65, "ref.dol_starter": .6, "ref.vfd_drive": .55,
      "ref.soft_starter": .45}),
    ("VFD", r"\b(variateur|vfd|vsd|frequency drive)\b", {"ref.vfd_drive": .9}),
    ("SS", r"\b(demarreur progressif|soft ?starter)\b", {"ref.soft_starter": .92}),
    ("CV", r"\b(convoyeur|convoyeurs|tapis|conveyor|conveyors)\b",
     {"ref.conveyor_limit": .8, "ref.dol_starter": .55, "ref.reversing_starter": .5, "ref.vfd_drive": .45}),
    ("FAN", r"\b(ventilation d armoire|cabinet fan|panel fan)\b", {"ref.cabinet_fan": .92}),
    ("FAN", r"\b(ventilateur|extracteur|fan|exhaust fan)\b",
     {"ref.hvac_unit_feeder": .55, "ref.dol_starter": .5, "ref.vfd_drive": .45}),
    ("CMP", r"\b(compresseur|compressor)\b",
     {"ref.star_delta_starter": .55, "ref.soft_starter": .55, "ref.vfd_drive": .5, "ref.dol_starter": .45}),
    ("MIX", r"\b(agitateur|melangeur|mixer|broyeur|crusher)\b",
     {"ref.dol_starter": .55, "ref.star_delta_starter": .5, "ref.vfd_drive": .5}),
    ("LIFT", r"\b(ascenseur|monte charge|elevator|lift(?! station)|pont roulant|crane|palan|hoist)\b",
     {"ref.reversing_starter": .6, "ref.motor_brake": .6, "ref.two_speed_motor": .5, "ref.vfd_drive": .45}),
    ("MOT", r"\b(moteur|motor|motoreducteur)\b",
     {"ref.dol_starter": .6, "ref.vfd_drive": .55, "ref.star_delta_starter": .45, "ref.soft_starter": .45,
      "ref.reversing_starter": .4}),
    ("EL", r"\b(baes|eclairage de securite|bloc autonome|emergency light\w*|exit sign)\b", {"ref.emergency_lighting": .95}),
    ("LC", r"\b(barriere immaterielle|light curtain)\b", {"ref.light_curtain": .95}),
    ("SL", r"\b(colonne lumineuse|stack light|signal tower)\b", {"ref.stack_light": .93}),
    ("LT", r"\b(eclairage|luminaire|luminaires|lumiere|lampe|projecteur|lighting|light(?! curtain)|lamp)\b",
     {"ref.lighting_circuit": .88, "ref.lighting_impulse": .5, "ref.presence_detection": .45, "ref.dali_dimming": .4,
      "ref.two_way_switching": .35}),
    ("EV", r"\b(borne de recharge|borne recharge|irve|recharge vehicule|ev charg\w*|charging station|wallbox|chargeur ve)\b",
     {"ref.ev_charging": .95}),
    ("SOC", r"\b(prise triphasee|prise 3p|3 phase socket|p17)\b", {"ref.socket_3ph": .92}),
    ("SOC", r"\b(prise|prises|socket|sockets|outlet|outlets|receptacle)\b",
     {"ref.socket_circuit": .85, "ref.socket_3ph": .5, "ref.cabinet_service_socket": .4}),
    ("PV", r"\b(photovoltaique|photovoltaic|panneaux? solaires?|solar|centrale solaire|pv)\b", {"ref.pv_installation": .93}),
    ("PFC", r"\b(compensation|batterie de condensateurs|condensateurs|capacitor bank|pfc)\b",
     {"ref.power_factor_correction": .93}),
    ("BESS", r"\b(batterie(?! de condensateurs)|batteries|stockage d energie|bess|battery|energy storage)\b",
     {"ref.battery_storage": .88, "ref.dc_ups_24v": .3}),
    ("UPS", r"\b(onduleur(?! pv| photovolt)|ups|asi|alimentation sans interruption)\b", {"ref.ups": .95, "ref.dc_ups_24v": .4}),
    ("GEN", r"\b(groupe electrogene|groupe de secours|generator|genset)\b", {"ref.generator_ats": .95}),
    ("ATS", r"\b(inverseur de sources?|ats|transfer switch)\b", {"ref.generator_ats": .9}),
    # MV delivery: no MV reference function in the catalogue -> project-specific, the LV incomer as candidate
    ("HTA", r"\b(arrivee (reseau )?hta|livraison hta|poste de livraison|raccordement hta|mv incomer|mv supply|"
            r"utility mv supply)\b",
     {"ref.main_incomer": .8, "ref.lv_transformer": .5, "ref.energy_metering": .45}),
    ("INC", r"\b(disjoncteur general|arrivee generale|main incomer|main breaker|incomer)\b",
     {"ref.main_incomer": .92, "ref.main_switch": .5}),
    ("RCD", r"\b(disjoncteurs? differentiels?|interrupteurs? differentiels?|ddr|rcd|rcbo|rccb)\b",
     {"ref.rcd_protection": .92, "ref.feeder_breaker": .5}),
    ("FDR", r"\b(disjoncteur|disjoncteurs|circuit breakers?|breakers?|mcb|mccb|acb)\b",
     {"ref.feeder_breaker": .9, "ref.subboard_feeder": .4, "ref.main_incomer": .35}),
    # access control: no reference function in the catalogue -> project-specific, weak candidates only
    ("ACS", r"\b(controle d acces|controle acces|access control|lecteurs? de badges?|badgeuse|gache electrique|"
            r"ventouse electromagnetique)\b",
     {"ref.safety_door": .45, "ref.plc_inputs": .4, "ref.psu_24vdc": .35}),
    ("TC", r"\b(transformateur de commande|control transformer)\b", {"ref.control_transformer": .93}),
    ("TR", r"\b(transformateur(?! de commande)|transfo|transformer|poste de transformation)\b",
     {"ref.lv_transformer": .92, "ref.control_transformer": .35}),
    ("MTR", r"\b(compteur|comptage|meter|metering)\b",
     {"ref.energy_metering": .85, "ref.energy_meter_comm": .6, "ref.hour_counter": .3}),
    ("FIRE", r"\b(incendie|ssi|desenfumage|fire alarm|fire)\b", {"ref.fire_safety_interface": .88}),
    ("ES", r"\b(arret d urgence|e stop|estop|emergency stop)\b", {"ref.emergency_stop": .95}),
    ("SD", r"\b(porte de protection|protecteur|guard door|safety door)\b", {"ref.safety_door": .85}),
    ("RIO", r"\b(e/s deportees|es deportees|entrees sorties deportees|remote i/?o|remote io)\b", {"ref.remote_io": .9}),
    ("PLC", r"\b(automate|plc)\b",
     {"ref.plc_inputs": .6, "ref.plc_outputs": .6, "ref.remote_io": .45, "ref.fieldbus_network": .4}),
    ("HMI", r"\b(ihm|hmi|ecran tactile|touch panel|operator panel)\b", {"ref.hmi": .92}),
    ("VLV", r"\b(electrovanne|electrovannes|solenoid valve)\b", {"ref.solenoid_valve": .92}),
    ("VLV", r"\b(vanne|vannes|valve|valves)\b", {"ref.solenoid_valve": .6}),
    ("WH", r"\b(chauffe eau|ballon d eau chaude|cumulus|water heater)\b", {"ref.water_heater": .92}),
    ("HT", r"\b(tracage|cordon chauffant|trace heating|heat tracing)\b", {"ref.trace_heating": .93}),
    ("HT", r"\b(chauffage|radiateur|convecteur|heater|heating)\b",
     {"ref.heating_thermostat": .8, "ref.anti_condensation": .3, "ref.trace_heating": .3}),
    ("TT", r"\b(sonde de temperature|pt100|thermocouple|temperature sensor)\b", {"ref.temperature_measurement": .9}),
    ("PS", r"\b(alimentation 24 ?v|24 ?vdc|power supply)\b", {"ref.psu_24vdc": .88}),
    ("MACH", r"\b(machine|presse|press|fraiseuse|robot|cnc|centre d usinage)\b",
     {"ref.emergency_stop": .45, "ref.dol_starter": .45, "ref.safety_door": .4, "ref.feeder_breaker": .4}),
]
_FUNCTION_RULES = [(m, re.compile(p), c) for m, p, c in FUNCTION_RULES]

# ---- locations: rooms / buildings / areas, and enclosures (cabinet, switchboard) ------------------
LOCATION_RE = re.compile(
    r"\b(batiment|building|immeuble|usine|factory|site|salle|local|atelier|workshop|hall|hangar|entrepot|warehouse|"
    r"magasin|bureau|bureaux|office|etage|floor|zone|area|room|sous sol|basement|rdc|toiture|toit|roof|parking|"
    r"chaufferie|boiler room|laboratoire|lab|couloir|corridor|"
    r"armoire|armoires|coffret|tableau|tgbt|tgs|td|cabinet|enclosure|switchboard|panel(?! fan)|cellule|baie)\b")
# cables and wires are not functions nor locations (user request 2026-11-04): a cable, a wire, a cable
# tray and what they hold are left out of the identification, with what lies below them in the tree
# ("CHEMIN_UPS_A_SEG0" is a cable route to the UPS, not the UPS; "CHEMIN_TGBT_A_SEG0" is not the TGBT)
CABLE_RE = re.compile(
    r"(?<![a-z])(chemins? de cables?|chemins?|cables?|cablages?|fils?|fileries?|conducteurs?|conduits?|cordons?|brins?"
    r"|wires?|wiring|cable trays?|trays?|harness(es)?|jumpers?"
    # cable types and cross-sections written in the names ("H07V-K 2,5 mm²", "U1000 R2V", "16 AWG")
    r"|h0[57][a-z]*|u1000|r2v|xlpe|nyy|awg|\d+(?: \d+)? ?mm2)(?![a-z])")


# the same words by kind, for the default rules kind by kind (a kind with no rule in EtapX Admin): a cable
# tray / route (mechanic "duct"), a wire, a cable -- in this order ("chemin de câbles" is a tray)
_DUCT_RE = re.compile(r"(?<![a-z])(chemins? de cables?|chemins?|conduits?|cable trays?|trays?)(?![a-z])")
_WIRE_RE = re.compile(r"(?<![a-z])(fils?|fileries?|conducteurs?|brins?|cordons?|wires?|wiring|jumpers?)(?![a-z])")


def _covered(tr_: dict) -> set:
    """The kinds ("domain:kind") that have at least one enabled rule of the organisation: for those, the
    default (built-in) rules are off; for the others they apply (user request 2026-11-05)."""
    cov = tr_.get("covered")
    if cov is None:
        cov = {f"{r.get('domain') or 'system'}:{r['kind']}" for r in tr_.get("rules") or [] if r.get("enabled", True)}
    return set(cov)


def _builtin_cable(name: str, tr_: dict):
    """(domain, kind) of a cable / wire / cable tray by the default rules, for a kind with no rule; else None."""
    if not tr_.get("builtin", True) or not _is_cable(name):
        return None
    cov, low = _covered(tr_), _ascii(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name or ""))
    for dom, kind, rx in (("mechanic", "duct", _DUCT_RE), ("electric", "wire", _WIRE_RE), ("electric", "cable", None)):
        if (rx is None or rx.search(low)) and f"{dom}:{kind}" not in cov:
            return dom, kind
        if rx is not None and rx.search(low):
            return None  # that kind has rules of its own: they decided (no match)
    return None


def _is_cable(name: str) -> bool:
    """A cable, a wire or a cable tray, whatever the case or separators: "WireRun", "FIL_12", "W-cable3",
    "Câble TGBT - TD", "H07V-K 1,5 mm²"."""
    return bool(CABLE_RE.search(_ascii(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name or ""))))


# "=A1", "+CAB1", "+B1.R2", "=PU-01": a "-" followed by a letter starts the product aspect of IEC 81346
# ("=PU1+ARM16-K3": the device -K3 of the function =PU1 in the cabinet +ARM16), it is not part of the code
DESIG_RE = re.compile(r"([=+])([A-Za-z0-9][A-Za-z0-9_.]*(?:-(?=[0-9])[A-Za-z0-9_.]*)*)")
PRODUCT_RE = re.compile(r"(?<=[A-Za-z0-9_.])(-)([A-Za-z][A-Za-z0-9_.]*)")
TAG_RE = re.compile(r"\b[A-Za-z]{1,3}[-_ ]?(\d{1,4})\b")


# ---- tag analysis rules of the organisation (EtapX Admin) --------------------------------------------
# the rules are grouped by domain (EtapX Admin): System = what organises the plant (locations, functions),
# Electric = the electrical objects, Mechanic = the mechanical ones, Accessory = the accessories (a domain of its
# own, at the level of Mechanic -- user request 2026-11-05). Same mechanism in every domain.
# Electromechanical: the devices that move or are moved by electricity (motors, fans, valves, hour counters…), a domain
# at the level of Electrical (user request 2026-12-01)
TAG_DOMAINS = {
    "system": ("location", "function", "ignore"),
    "electric": ("equipment", "terminal_strip", "terminal", "cable", "wire", "connector"),
    "electromech": ("electromech",),
    "mechanic": ("rail", "mounting_plate", "duct"),
    "accessory": ("accessory",),
}
OBJECT_DOMAINS = ("electric", "electromech", "mechanic", "accessory")  # the domains of the objects (not System), in their order
# the order in which their rules apply: Mechanic, Accessory, then Electric LAST (user rule 2026-11-14: a cable channel
# "G03__22" was taken by a broad Electric "Equipment" rule before the Mechanic rule could see it)
# ... and Electromechanical before Electric: a fan is an electrical device too, its own rule must see it first
RULE_ORDER = ("mechanic", "accessory", "electromech", "electric")
DOMAIN_LETTER = {"system": "S", "electric": "E", "electromech": "EM", "mechanic": "M", "accessory": "A"}
TAG_KINDS = tuple(k for ks in TAG_DOMAINS.values() for k in ks) + ("component",)  # component: first version
TAG_MATCH = ("prefix", "suffix", "contains", "regex")
TAG_CODE = ("tag", "generate", "prop")  # prop: the value of a Digital Twin property (code_prop), object rules
DEFAULT_TAG_RULES = {"iec_explicit": True, "keywords": True, "rules": []}
_TOKEN_SPLIT = re.compile(r"[\s/|]+")


# a regular expression typed in a "starts with / ends with / contains" rule: compared as plain text, it never matches
# ("^(?:Cabinet)$" in "starts with": user report 2026-11-26, the enclosures not recognised)
_REGEX_LIKE = re.compile(r"^\^|(?<!\\)\$$|\(\?[:=!<]|\\[dswbDSWB]")
_REGEX_LIKE_MSG = ("pattern « {p} » is a regular expression but the rule compares plain text (starts with / ends with / "
                   "contains): choose « regular expression », or type the text alone")


def _regex_like(pattern: str) -> bool:
    return bool(_REGEX_LIKE.search(pattern or ""))


def clean_tag_rules(raw) -> dict:
    """Validated tag analysis settings (raises ValueError with a readable message)."""
    if raw is None:
        return json.loads(json.dumps(DEFAULT_TAG_RULES))
    if not isinstance(raw, dict):
        raise ValueError("tag_rules must be an object {iec_explicit, keywords, rules}")
    unknown = [k for k in raw if k not in ("iec_explicit", "keywords", "rules", "kinds", "potentials", "hierarchy")]
    if unknown:
        raise ValueError(f"tag_rules: unknown field(s) {unknown}")
    kinds = clean_kinds(raw.get("kinds"))
    custom = {d: {k["id"]: k["label"] for k in ks} for d, ks in kinds.items()}
    rules = raw.get("rules") or []
    if not isinstance(rules, list) or len(rules) > 200:
        raise ValueError("tag_rules.rules: a list of 200 rules at most")
    refs = _refs()
    out, local_no = [], {}
    for i, r in enumerate(rules, 1):
        if not isinstance(r, dict):
            raise ValueError(f"tag rule {i}: an object expected")
        kind, match = r.get("kind") or "location", r.get("match") or "prefix"
        domain = r.get("domain")
        if kind == "component" and domain in (None, "", "electric"):  # first version: a component = an electrical equipment
            domain, kind = "electric", "equipment"
        if kind == "accessory" and domain in (None, "", "mechanic"):  # before 2026-11-05: an accessory was a Mechanic kind
            domain = "accessory"
        if not domain:
            domain = next((d for d, ks in TAG_DOMAINS.items() if kind in ks), "system")
        if domain not in TAG_DOMAINS:
            raise ValueError(f"tag rule {i}: domain must be one of {', '.join(TAG_DOMAINS)}")
        local_no[domain] = local_no.get(domain, 0) + 1  # "E3": the number shown on the card, in its domain
        lab = f"{DOMAIN_LETTER[domain]}{local_no[domain]} ({domain})"
        if kind not in TAG_DOMAINS[domain] and kind not in custom.get(domain, {}):
            raise ValueError(f"tag rule {lab}: kind must be one of {', '.join(list(TAG_DOMAINS[domain]) + list(custom.get(domain, {})))} in the domain {domain}")
        if match not in TAG_MATCH:
            raise ValueError(f"tag rule {lab}: match must be one of {', '.join(TAG_MATCH)}")
        pattern = str(r.get("pattern") or "").strip()
        if not pattern or len(pattern) > 200:
            raise ValueError(f"tag rule {lab}: a pattern (200 characters at most) is required")
        try:
            pattern = canon_placeholders(pattern)
        except ValueError as exc:
            raise ValueError(f"tag rule {lab}: {exc}")
        if domain == "system" and ("{location}" in pattern or "{function}" in pattern):
            raise ValueError(f"tag rule {lab}: {{Location(+)}} / {{Function(=)}} are for the Electric and Mechanic rules "
                             "(the System rules find the locations and functions)")
        if match == "regex":
            try:
                re.compile(pattern.replace("{location}", "x").replace("{function}", "x"), re.I)
            except re.error as exc:
                raise ValueError(f"tag rule {lab}: invalid regular expression ({exc})")
        elif _regex_like(pattern):
            raise ValueError(f"tag rule {lab}: {_REGEX_LIKE_MSG.format(p=pattern)}")
        code = r.get("code") or ("generate" if kind == "ignore" else "tag")
        if code not in TAG_CODE:
            raise ValueError(f"tag rule {lab}: code must be one of {', '.join(TAG_CODE)}")
        code_prop = ""
        sys_prop_ok = domain != "system" or kind in ("location", "function")  # a location / function: also from a property (2026-11-14)
        if code == "prop":
            if not sys_prop_ok:
                raise ValueError(f"tag rule {lab}: the code from a Digital Twin property is for the location / function and the Electric / Mechanic / Accessory rules")
            try:
                code_prop = clean_prop_path(r.get("code_prop"))
            except ValueError as exc:
                raise ValueError(f"tag rule {lab}: {exc}")
            if not code_prop:
                raise ValueError(f"tag rule {lab}: the Digital Twin property giving the code is required")
        mnemonic = re.sub(r"[^A-Z0-9]", "", str(r.get("mnemonic") or "").upper())[:8]
        ref = str(r.get("reference_id") or "")
        if ref and ref not in refs:
            raise ValueError(f"tag rule {lab}: unknown reference function {ref}")
        prop = clean_prop_path(r.get("prop"))
        if prop and not sys_prop_ok:
            raise ValueError(f"tag rule {lab}: a Digital Twin property is for the location / function and the Electric / Mechanic / "
                             "Accessory rules")
        out.append({"domain": domain, "kind": kind, "match": match, "pattern": pattern, "code": code, "mnemonic": mnemonic,
                    "reference_id": ref if kind == "function" else "", "note": str(r.get("note") or "").strip()[:200],
                    "enabled": r.get("enabled", True) is not False})
        # Description, on the same principle as the Code (user request 2026-11-16): none, the tag, or the value of a
        # Digital Twin property; shown on the tiles of EtapX Model
        desc = r.get("desc") or ""
        if desc not in ("", "tag", "prop"):
            raise ValueError(f"tag rule {lab}: description must be one of none, tag, prop")
        if desc == "prop":
            try:
                desc_prop = clean_prop_path(r.get("desc_prop"))
            except ValueError as exc:
                raise ValueError(f"tag rule {lab}: {exc}")
            if not desc_prop:
                raise ValueError(f"tag rule {lab}: the Digital Twin property giving the description is required")
            out[-1].update({"desc": "prop", "desc_prop": desc_prop})
        elif desc == "tag":
            out[-1]["desc"] = "tag"
        if prop:  # the rule reads this property of the GLB object (glTF extras), not its tag
            out[-1]["prop"] = prop
        if code_prop:  # the code of the object: the value of this property
            out[-1]["code_prop"] = code_prop
        strip = str(r.get("strip") or "").strip()
        if strip:  # a terminal: its terminal strip, read from its tag by this regular expression
            if kind != "terminal":
                raise ValueError(f"tag rule {lab}: the terminal strip expression is for the Terminal rules")
            if len(strip) > 200:
                raise ValueError(f"tag rule {lab}: terminal strip expression of 200 characters at most")
            try:
                re.compile(strip, re.I)
            except re.error as exc:
                raise ValueError(f"tag rule {lab}: invalid terminal strip expression ({exc})")
            out[-1]["strip"] = strip
        if r.get("strip_prop"):  # a terminal: its terminal strip, the value of this Digital Twin property
            if kind != "terminal":
                raise ValueError(f"tag rule {lab}: the terminal strip property is for the Terminal rules")
            try:
                out[-1]["strip_prop"] = clean_prop_path(r.get("strip_prop"))
            except ValueError as exc:
                raise ValueError(f"tag rule {lab}: {exc}")
        more = clean_conditions(r, lab, domain)
        if more:  # other conditions, combined with the first one by AND / OR, with parentheses
            out[-1].update(more)
        if kind in custom.get(domain, {}):  # a sub-category of the organisation: its name goes with the rule
            out[-1]["label"] = custom[domain][kind]
    order = list(TAG_DOMAINS)
    out.sort(key=lambda x: order.index(x["domain"]))  # grouped by domain, each in its own order (stable)
    res = {"iec_explicit": raw.get("iec_explicit", True) is not False, "keywords": raw.get("keywords", True) is not False,
           "rules": out}
    if kinds:
        res["kinds"] = kinds
    if raw.get("potentials") not in (None, ""):  # Electric > Equipotentials (scene_potentials.py)
        from . import scene_potentials as SP
        res["potentials"] = SP.clean(raw.get("potentials"))
    if raw.get("hierarchy") not in (None, ""):  # hierarchical location: included in / mounted on (scene_hierarchy.py)
        from . import scene_hierarchy as SH
        res["hierarchy"] = SH.clean(raw.get("hierarchy"))
    return res


# sub-categories of the organisation (EtapX Admin), in the object domains: {domain: [{id "x_…", label}]} -- a
# kind of its own ("Disjoncteurs", "Butées", "Presse-étoupes"…) with its own rules, shown as a category of the
# 3D tree and of the identification (user request 2026-11-05). An electrical sub-category is a component of
# its function (as an equipment); the mechanical / accessory ones are left out of the identification.
CUSTOM_KIND_RE = re.compile(r"^x_[a-z0-9_]{1,40}$")


def clean_kinds(raw) -> dict:
    if raw in (None, "", {}):
        return {}
    if not isinstance(raw, dict):
        raise ValueError("tag_rules.kinds must be an object {domain: [{id, label}]}")
    out = {}
    for d, ks in raw.items():
        if d not in OBJECT_DOMAINS:
            raise ValueError(f"tag_rules.kinds: sub-categories are for the domains {', '.join(OBJECT_DOMAINS)}")
        if not isinstance(ks, list) or len(ks) > 50:
            raise ValueError(f"tag_rules.kinds.{d}: a list of 50 sub-categories at most")
        seen, lst = set(), []
        for k in ks:
            if not isinstance(k, dict):
                raise ValueError(f"tag_rules.kinds.{d}: {{id, label}} expected")
            label = " ".join(str(k.get("label") or "").split())[:60]
            if not label:
                raise ValueError(f"tag_rules.kinds.{d}: a sub-category needs a name")
            kid = str(k.get("id") or "") or "x_" + (re.sub(r"[^a-z0-9]+", "_", _ascii(label)).strip("_")[:40] or "cat")
            if not CUSTOM_KIND_RE.match(kid):
                raise ValueError(f"tag_rules.kinds.{d}: invalid id {kid!r} (x_ + lower-case letters, digits, _)")
            base, n = kid, 2
            while kid in seen:  # two names giving the same id
                kid = f"{base[:37]}_{n}"
                n += 1
            if label.lower() in {x["label"].lower() for x in lst}:
                raise ValueError(f"tag_rules.kinds.{d}: the sub-category {label!r} exists twice")
            seen.add(kid)
            lst.append({"id": kid, "label": label})
            names = k.get("names")
            if names not in (None, "", {}):  # its name in each language of the interface: {lang: name}
                if not isinstance(names, dict) or len(names) > 12:
                    raise ValueError(f"tag_rules.kinds.{d}: names must be an object {{lang: name}}")
                nm = {str(l)[:5]: " ".join(str(v or "").split())[:60] for l, v in names.items()
                      if re.fullmatch(r"[a-z]{2}(?:-[A-Za-z]{2})?", str(l)) and str(v or "").strip()}
                if nm:
                    lst[-1]["names"] = nm
        if lst:
            out[d] = lst
    return out


# placeholders of a pattern (Electric / Mechanic rules): "{Location(+)}" = the name of one of the locations
# found by the System reading, "{Function(=)}" = of one of the functions -- written in any language of the
# interface ("{Localisation(+)}", "{Ort(+)}", "{+}"...), stored as "{location}" / "{function}"
PLACEHOLDER_WORDS = {
    "location": ("location", "localisation", "localization", "loc", "lieu", "emplacement", "ort", "standort", "ubicacion",
                 "localizacion", "ubicazione", "posizione", "localizzazione", "場所", "ロケーション", "位置", "+"),
    "function": ("function", "fonction", "fct", "funktion", "funcion", "funzione", "機能", "功能", "="),
}
_PH_RE = re.compile(r"\{\s*([^{}()\d,][^{}()]*?|[+=])\s*(?:\(\s*([+=])\s*\))?\s*\}")


def canon_placeholders(pattern: str) -> str:
    """"{Localisation(+)}" -> "{location}", "{Fonction(=)}" -> "{function}" (raises ValueError on an unknown one)."""
    def one(m):
        word = unicodedata.normalize("NFKD", m.group(1)).encode("ascii", "ignore").decode().strip().lower() or m.group(1).strip()
        sym = m.group(2) or (m.group(1).strip() if m.group(1).strip() in "+=" else "")
        for key, words in PLACEHOLDER_WORDS.items():
            if word in words or m.group(1).strip() in words or (sym and sym == ("+" if key == "location" else "=") and not word.strip("+=")):
                return "{" + key + "}"
        raise ValueError(f"unknown placeholder {m.group(0)}: use {{Location(+)}} or {{Function(=)}}")
    return _PH_RE.sub(one, pattern or "")


def _ph_variants(rule: dict, values: Optional[dict], own: str) -> list:
    """The rule with its placeholders replaced by the names found ({location} / {function}): one rule (regex:
    an alternation) or several (starts with / ends with / contains: one per name). [] when a placeholder has
    no name; [rule] when there is no placeholder."""
    pat = rule["pattern"]
    keys = [k for k in ("location", "function") if "{" + k + "}" in pat]
    if not keys:
        return [rule]
    vals = {k: sorted({v for v in (values or {}).get(k, ()) if v and v.lower() != (own or "").strip().lower()},
                      key=lambda v: (-len(v), v)) for k in keys}
    if any(not vals[k] for k in keys):
        return []
    if rule["match"] == "regex":
        for k in keys:
            pat = pat.replace("{" + k + "}", "(?:" + "|".join(re.escape(v) for v in vals[k]) + ")")
        return [{**rule, "pattern": pat}]
    pats = [pat]
    for k in keys:
        pats = [x.replace("{" + k + "}", v) for x in pats for v in vals[k]][:5000]
    return [{**rule, "pattern": x} for x in pats]


def clean_prop_path(raw) -> str:
    """A property path of the digital twin objects ("semantique.typeObjet"; "" = the tag). Raises ValueError."""
    p = str(raw or "").strip()
    if p.lower().startswith("extras."):
        p = p[7:]
    if not p:
        return ""
    if len(p) > 120 or not re.fullmatch(r"[^\s{}]+(?: [^\s{}]+)*", p):
        raise ValueError(f"Digital Twin property « {p[:40]} »: a path such as semantique.typeObjet (120 characters at most)")
    return p


COND_OPS = ("and", "or")
MAX_CONDS, MAX_PAREN = 10, 3


def clean_conditions(r: dict, lab: str, domain: str) -> dict:
    """The other conditions of a rule (after its first one: match / pattern / prop of the rule): {more: [{op
    "and" | "or", prop, match, pattern, lp, rp}], lp, rp} -- lp / rp: the "(" before / ")" after a condition
    (the first one: lp / rp of the rule). AND before OR, as usual; the parentheses must be balanced. {} when
    the rule has one condition."""
    more = r.get("more") or []
    if not more:
        return {}
    if domain == "system":
        raise ValueError(f"tag rule {lab}: AND / OR conditions are for the Electric / Mechanic / Accessory rules")
    if not isinstance(more, list) or len(more) > MAX_CONDS:
        raise ValueError(f"tag rule {lab}: {MAX_CONDS} other conditions at most")

    def paren(v, what):
        try:
            n = int(v or 0)
        except (TypeError, ValueError):
            n = -1
        if not 0 <= n <= MAX_PAREN:
            raise ValueError(f"tag rule {lab}: {what} must be 0 to {MAX_PAREN} parentheses")
        return n

    lp0, rp0 = paren(r.get("lp"), "lp"), paren(r.get("rp"), "rp")
    out, depth = [], lp0 - rp0
    if depth < 0:
        raise ValueError(f"tag rule {lab}: a « ) » closes no « ( »")
    for j, c in enumerate(more, 2):
        if not isinstance(c, dict):
            raise ValueError(f"tag rule {lab}, condition {j}: an object expected")
        op = c.get("op") or "and"
        if op not in COND_OPS:
            raise ValueError(f"tag rule {lab}, condition {j}: op must be and / or")
        match = c.get("match") or "contains"
        if match not in TAG_MATCH:
            raise ValueError(f"tag rule {lab}, condition {j}: match must be one of {', '.join(TAG_MATCH)}")
        pattern = str(c.get("pattern") or "").strip()
        if not pattern or len(pattern) > 200:
            raise ValueError(f"tag rule {lab}, condition {j}: a pattern (200 characters at most) is required")
        try:
            pattern = canon_placeholders(pattern)
            prop = clean_prop_path(c.get("prop"))
        except ValueError as exc:
            raise ValueError(f"tag rule {lab}, condition {j}: {exc}")
        if match == "regex":
            try:
                re.compile(pattern.replace("{location}", "x").replace("{function}", "x"), re.I)
            except re.error as exc:
                raise ValueError(f"tag rule {lab}, condition {j}: invalid regular expression ({exc})")
        elif _regex_like(pattern):
            raise ValueError(f"tag rule {lab}, condition {j}: {_REGEX_LIKE_MSG.format(p=pattern)}")
        lp, rp = paren(c.get("lp"), "lp"), paren(c.get("rp"), "rp")
        depth += lp - rp
        if depth < 0:
            raise ValueError(f"tag rule {lab}, condition {j}: a « ) » closes no « ( »")
        item = {"op": op, "match": match, "pattern": pattern, "lp": lp, "rp": rp}
        if prop:
            item["prop"] = prop
        out.append(item)
    if depth:
        raise ValueError(f"tag rule {lab}: {depth} « ( » not closed")
    return {"more": out, "lp": lp0, "rp": rp0}


def eval_conditions(results: list, rule: dict) -> bool:
    """The value of the conditions of a rule (results: the first one, then those of rule["more"]), AND before
    OR, with the parentheses."""
    toks = ["("] * int(rule.get("lp") or 0) + [bool(results[0])] + [")"] * int(rule.get("rp") or 0)
    for c, v in zip(rule.get("more") or [], results[1:]):
        toks += [c["op"]] + ["("] * int(c.get("lp") or 0) + [bool(v)] + [")"] * int(c.get("rp") or 0)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def or_():
        nonlocal pos
        v = and_()
        while peek() == "or":
            pos += 1
            w = and_()
            v = v or w
        return v

    def and_():
        nonlocal pos
        v = atom()
        while peek() == "and":
            pos += 1
            w = atom()
            v = v and w
        return v

    def atom():
        nonlocal pos
        t = peek()
        pos += 1
        if t == "(":
            v = or_()
            if peek() == ")":
                pos += 1
            return v
        return bool(t) if isinstance(t, bool) else False

    return or_()


def _cond_hit(cond: dict, name: str, props: Optional[dict], values: dict):
    """One condition on an object: (hit, code, grouped, text read, placeholder value) -- text: the tag, or the
    value of the property (None: the object has not this property)."""
    text = name
    if cond.get("prop"):
        text = prop_value(props, cond["prop"])
        if text is None:
            return False, "", False, None, ""
    for rv in _ph_variants(cond, values, name):
        hit, tag, _span, grouped = _rule_hit(rv, text)
        if hit:  # the name of the location / function that made the rule match (for the justification)
            low = (text or "").lower()
            used = [v for key in ("location", "function") if "{" + key + "}" in cond["pattern"]
                    for v in sorted((values or {}).get(key, ()), key=len, reverse=True) if v and v.lower() in low][:1]
            return True, tag, grouped, text, used[0] if used else ""
    return False, "", False, text, ""


def prop_value(props: Optional[dict], path: str):
    """The value of a property of an object (letter case ignored), None if it has not this property."""
    if not props or not path:
        return None
    if path in props:
        return props[path]
    low = path.lower()
    return next((v for k, v in props.items() if k.lower() == low), None)


def parse_typed_props(line: str):
    """A tag typed in the test box with its properties: "K1 ; semantique.typeObjet=Equipement ; a.b=2"
    -> ("K1", {"semantique.typeObjet": "Equipement", "a.b": "2"})."""
    parts = [x.strip() for x in str(line or "").split(";")]
    name, props = parts[0], {}
    for x in parts[1:]:
        if "=" in x:
            k, v = x.split("=", 1)
            k = k.strip()
            if k.lower().startswith("extras."):
                k = k[7:]
            if k:
                props[k[:120]] = v.strip()[:200]
        elif x:
            name = f"{name} ; {x}"
    return name, props


_PROPS_CACHE: dict = {}


def model_props(store, mdl: dict) -> dict:
    """{node index: properties} of a 3D model: from its summary, or read again from its GLB (models analysed
    before the properties were kept; cached by model and size) -- plus the data its synchronised raw files give
    each object (raw_sync.py), as "sync.*" properties the rules can read (sync.type, sync.tag, sync.mounted_on...)."""
    base = _glb_props(store, mdl)
    try:
        from . import raw_sync
        extra = raw_sync.sync_props(store, mdl.get("id"))
    except Exception:  # noqa: BLE001 -- no synchronisation: the GLB's properties only
        extra = {}
    if not extra:
        return base
    out = {k: dict(v) for k, v in base.items()}
    for node, props in extra.items():
        out.setdefault(node, {}).update(props)
    return out


def _glb_props(store, mdl: dict) -> dict:
    summary = mdl.get("summary") or {}
    if summary.get("props"):
        return {n["index"]: n["props"] for n in summary.get("nodes") or [] if n.get("props")}
    key = (mdl.get("id"), mdl.get("size") or mdl.get("bytes") or mdl.get("updated_at"))
    if key not in _PROPS_CACHE:
        from . import insight3d as I3
        try:
            data = store.get_insight_model(mdl["id"], with_data=True).get("data") or b""
            _PROPS_CACHE[key] = I3.props_of_glb(data) if data else {}
        except Exception:  # an unreadable file: no property
            _PROPS_CACHE[key] = {}
        if len(_PROPS_CACHE) > 20:
            _PROPS_CACHE.pop(next(iter(_PROPS_CACHE)))
    return _PROPS_CACHE[key]


def _domain_rules(tr_: dict, domain: str) -> list:
    """(local number, rule) of the enabled rules of a domain, in their order: "E2" = 2nd electrical rule."""
    rules = [r for r in (tr_.get("rules") or []) if (r.get("domain") or "system") == domain]
    return [(i, r) for i, r in enumerate(rules, 1) if r.get("enabled", True)]


# the sub-categories of cable route paths (EtapX Admin, proposed from SEE's RoutePath): not equipment, whatever their domain
ROUTE_KINDS = ("x_route_paths",)


def _cable_first(rules: list) -> list:
    """The Cable rules met before the first Wire rule: a core of a cable is a wire too, a Wire rule placed before would
    take it and the cable would never be found (user report 2026-11-30: "the rule exists but the cable is not
    interpreted"). The other rules keep their order, and every rule its number."""
    w = next((k for k, (_, r) in enumerate(rules) if r.get("kind") == "wire"), None)
    if w is None:
        return rules
    late = [x for x in rules[w:] if x[1].get("kind") == "cable"]
    if not late:
        return rules
    return rules[:w] + late + [x for x in rules[w:] if x[1].get("kind") != "cable"]


def _rule_hit(rule: dict, name: str):
    """(matched, code, span, grouped) of one rule on a tag: the code is the token of the tag carrying the
    match (prefix / suffix / contains), or the group "code" / group 1 / the whole match (regex); span =
    (start, end) of the match in the tag; grouped = the regex gave the code by a group."""
    raw = (name or "").strip()
    low, pat = raw.lower(), rule["pattern"].lower()
    toks = [(m.group(0), m.start()) for m in re.finditer(r"[^\s/|]+", raw)]
    if rule["match"] == "regex":
        m = re.search(rule["pattern"], raw, re.I)
        if not m:
            return False, "", None, False
        if "code" in m.re.groupindex and m.group("code"):
            return True, m.group("code").strip(), m.span("code"), True
        if m.re.groups and m.group(1):
            return True, m.group(1).strip(), m.span(1), True
        return True, m.group(0).strip(), m.span(), False
    if rule["match"] == "prefix":
        tok = next(((t, at) for t, at in toks if t.lower().startswith(pat)), None)
        if tok is None and not low.startswith(pat):
            return False, "", None, False
        t, at = tok or (toks[0] if toks else (raw, 0))
        return True, t, (at, at + len(t)), False
    if rule["match"] == "suffix":
        tok = next(((t, at) for t, at in toks if t.lower().endswith(pat)), None)
        if tok is None and not low.endswith(pat):
            return False, "", None, False
        t, at = tok or (toks[-1] if toks else (raw, 0))
        return True, t, (at, at + len(t)), False
    if pat not in low and pat not in _ascii(raw):
        return False, "", None, False
    tok = next(((t, at) for t, at in toks if pat in t.lower()), None)
    at = low.find(pat)
    return True, tok[0] if tok else "", (at, at + len(pat)) if at >= 0 else None, False


def _as_code(sym: str, tag: str) -> str:
    """A code taken from a tag, as a designation: "+" / "=" then letters, digits, _ . - only."""
    c = re.sub(r"[^A-Za-z0-9_.\-]+", "-", (tag or "").strip().lstrip("=+")).strip("-.")[:40]
    return sym + c.upper() if c else ""


def _refs() -> dict:
    return {f["id"]: f for f in FC.FUNCTIONS}


def _strip_desig(name: str) -> str:
    return " ".join(DESIG_RE.sub(" ", name).split())


def _reads_prop(rule: dict) -> bool:
    """The rule reads a Digital Twin property (its first condition or another one)."""
    return bool(rule.get("prop")) or any(c.get("prop") for c in rule.get("more") or [])


def strip_of(rule: dict, name: str) -> str:
    """The terminal strip of a terminal: its "strip" expression on the tag -- group "strip", else group 1, else
    the whole match ("+ARMB05-0-15__1262" -> "B05-0" when the group "strip" catches "B05-0")."""
    rx = rule.get("strip")
    if not rx:
        return ""
    m = re.search(rx, name or "", re.I)
    if not m:
        return ""
    if "strip" in m.re.groupindex and m.group("strip"):
        return m.group("strip").strip()
    if m.re.groups and m.group(1):
        return m.group(1).strip()
    return m.group(0).strip()


def _object_rule(name: str, tr_: dict, values: dict, props: Optional[dict] = None, only_prop: bool = False):
    """The first Mechanic, then Accessory, then Electric rule (in the order of their numbers) that recognises the tag -- or,
    for a rule on a GLB property, the value of that property of the object --, with its placeholders
    resolved: (domain, local number, rule, tag, placeholder value, property value) or None."""
    for domain in RULE_ORDER:
        for i, rule in _cable_first(_domain_rules(tr_, domain)):
            if only_prop and not _reads_prop(rule):
                continue
            hit, tag, grouped, text, used = _cond_hit(rule, name, props, values)
            if rule.get("more"):  # several conditions: AND / OR, parentheses
                others = [_cond_hit(c, name, props, values) for c in rule["more"]]
                if not eval_conditions([hit] + [o[0] for o in others], rule):
                    continue
                if not hit:  # matched by the other conditions: the code is the tag
                    tag, grouped = (name or "").strip(), False
                used = used or next((o[4] for o in others if o[0] and o[4]), "")
            elif not hit:
                continue
            if rule.get("prop") and not grouped:  # the code of the object: its tag (not the property value)
                tag = (name or "").strip()
            return domain, i, rule, tag, used, text if rule.get("prop") else None
    return None


def classify_all(names: list, tag_rules: Optional[dict] = None, props: Optional[list] = None) -> list:
    """The classification of all the tags of a model (one per name, in the same order), in passes:
    0. the default rules of the cables / wires / trays for the kinds with no rule of the organisation;
    1. the System reading of every tag (IEC 81346 parts, the System rules): the names of the locations / functions
       ({location} / {function} of the object rules); a tag a System rule ignores is out of the next passes;
    2. the OBJECTS first (user request 2026-12-05): the Mechanic, Accessory, Electromechanical, then Electric rules, in
       the order of their numbers, on every object -- the first one that matches qualifies it; the object keeps its
       System reading as context: the function / location it is assigned to;
    3. the functions / locations last: an object no object rule recognises is the location / function its System
       reading gives (a System rule, or IEC designations without a product part "-K1"), else the default System
       reading (keywords of the kinds with no rule).
    props: the GLB properties of each object (same order; the rules on a property read them)."""
    tr_ = tag_rules or DEFAULT_TAG_RULES
    # the System rules only, but the kinds covered by ALL the rules (a kind with rules of its own has no default rule)
    sys_only = {**tr_, "rules": [r for r in tr_.get("rules") or [] if (r.get("domain") or "system") == "system"], "_objects": False,
                "covered": sorted(_covered(tr_))}
    n = len(names)
    out, ctx, qual = [None] * n, [None] * n, [False] * n
    for k, name in enumerate(names):
        c = classify(name, {**sys_only, "keywords": False})
        if c.get("object"):  # pass 0: a cable / wire / tray by the default rules
            out[k] = c
            continue
        ctx[k] = c
        product = any(x.startswith("-") for x in _iec_parts(name)) if tr_.get("iec_explicit", True) else False
        # pass 1: a location / function by the System reading -- not a tag with a product part ("=FUNC+ARM16-X1" is a
        # device OF that function / location) -- if no object rule recognises it (pass 2 first)
        qual[k] = bool(c.get("skip") or (not product and (c.get("rules") or (c["kind"] in ("location", "plant") and not _is_cable(name)))))
        if c.get("skip"):  # ignored by a System rule: ignored
            out[k] = c
    # the names of the locations / functions found (for {location} / {function}): the objects qualified, their
    # codes, the IEC parts of every tag, and the locations / functions of the keywords
    values = {"location": set(), "function": set()}
    def add(c, name):
        exp = (c or {}).get("explicit") or {}
        for key, sym in (("location", "+"), ("function", "=")):
            if exp.get(sym):
                values[key].update({exp[sym], exp[sym][1:]})
        if (c or {}).get("kind") == "location" and not exp.get("+"):  # a location named by its object ("Atelier")
            values["location"].add((name or "").strip())
        elif (c or {}).get("kind") == "plant" and not exp.get("="):
            values["function"].add((name or "").strip())
    for k, name in enumerate(names):
        if out[k] is not None and not out[k].get("object"):
            add(out[k], name)
        elif ctx[k] is not None:
            add(ctx[k], name)
            if not qual[k] and tr_.get("keywords", True):
                add(classify(name, sys_only), name)
    # pass 2: the object rules, on every object (a tag the System reading takes for a location / function too: the
    # objects first, user request 2026-12-05), in the order of their numbers; pass 3: the functions / locations
    for k, name in enumerate(names):
        pk = props[k] if props and k < len(props) else None
        if out[k] is not None:  # a cable / wire / tray of pass 0, a tag ignored by a System rule
            continue
        hit = _object_rule(name, tr_, values, pk)
        # a location by the "+" designation it carries: an object rule that matches the tag WITHOUT its location
        # designations still applies -- a business object names the location it is in ("=BORNIER_0VCC+ARMX/--1A__508":
        # a terminal strip of +ARMX; "+ARM491A01__64" alone stays the cabinet) (user rule 2026-11-13)
        if not hit and qual[k] and "+" in name:
            bare = re.sub(r"\+[A-Za-z0-9][A-Za-z0-9_.]*", "", name or "").strip(" _-/")
            if re.search(r"[A-Za-z]", bare):
                hit = _object_rule(bare, tr_, values, pk)
        if not hit and qual[k]:  # pass 3: the location / function its System reading gives
            out[k] = ctx[k]
            continue
        if hit:
            domain, i, rule, tag, phv, pv = hit
            info = {"n": i, "domain": domain, "kind": rule["kind"], "match": rule["match"], "pattern": rule["pattern"],
                    "note": rule.get("note", ""), "tag": tag, "value": phv}
            if rule.get("prop"):
                info.update({"prop": rule["prop"], "prop_value": pv})
            if rule.get("more"):
                info.update({"more": rule["more"], "lp": rule.get("lp", 0), "rp": rule.get("rp", 0)})
            code = (tag or "").strip() if rule["code"] == "tag" else ""
            if rule["code"] == "prop":  # the value of a Digital Twin property (none: the tag)
                cv = prop_value(props[k] if props and k < len(props) else None, rule.get("code_prop", ""))
                code = str(cv).strip()[:80] if cv not in (None, "") else (name or "").strip()
                info.update({"code_prop": rule.get("code_prop", ""), "code_value": "" if cv is None else str(cv)})
            obj = {"domain": domain, "kind": rule["kind"], "label": rule.get("label", ""), "code": code,
                   "rule": info, "via": "rule"}
            if rule.get("strip") or rule.get("strip_prop"):  # a terminal: its terminal strip (tag expression, or property)
                st = strip_of(rule, name) if rule.get("strip") else ""
                if not st and rule.get("strip_prop"):
                    sv = prop_value(pk, rule["strip_prop"])
                    st = str(sv).strip()[:80] if sv not in (None, "") else ""
                if st:
                    obj["strip"] = st
                    info["strip_value"] = st
            # the cables, the wires and their theoretical paths (route paths): left out with what they hold, no component
            wire = rule["kind"] in ("cable", "wire") or rule["kind"] in ROUTE_KINDS
            out[k] = {"kind": None, "keyword": "", "explicit": {}, "keywords": [], "candidates": {}, "mnemonic": None,
                      "rule": info, "object": obj, "context": ctx[k] or {},
                      # equipment, terminal strip, connector: a component of the function above them; cables and
                      # wires: left out with what they hold; a terminal: a part of its terminal strip (not a device
                      # of its own); mechanical objects: left out of the identification
                      "component": rule["kind"] in ("equipment", "terminal_strip", "connector") or domain == "electromech" or (domain == "electric" and rule["kind"].startswith("x_") and rule["kind"] not in ROUTE_KINDS),
                      "skip": domain in ("mechanic", "accessory") or wire or rule["kind"] == "terminal", "cable": wire}
            continue
        out[k] = classify(name, sys_only)
    # the System rules reading a Digital Twin property: the location / function of an object is the value of that
    # property (user request 2026-11-14). An electrical / mechanical object keeps its kind and is IN that location /
    # function ("prop_sys"); any other object is read as that location / function itself.
    if props and any(r.get("prop") and r.get("enabled", True) for r in tr_.get("rules") or [] if (r.get("domain") or "system") == "system"):
        for k, name in enumerate(names):
            pk = props[k] if k < len(props) else None
            hits = _sys_prop_hits(tr_, pk) if pk else {}
            if not hits:
                continue
            c = out[k] or {"kind": None, "keyword": "", "explicit": {}, "keywords": [], "candidates": {}, "mnemonic": None}
            if c.get("object") or c.get("skip"):
                if c.get("object"):
                    c["prop_sys"] = {sym: h["code"] for sym, h in hits.items()}
                continue
            exp = {**(c.get("explicit") or {}), **{sym: h["code"] for sym, h in hits.items()}}
            infos = [h["info"] for h in hits.values()]
            kind = "location" if "+" in hits else "plant"
            out[k] = {**c, "kind": kind, "explicit": exp, "rule": infos[0], "rules": infos, "keyword": "",
                      "mnemonic": c.get("mnemonic") or ("F" if kind == "plant" else None), "prop_sys": {sym: h["code"] for sym, h in hits.items()}}
    # the Description of each object, by the rule that qualified it (none / its tag / a Digital Twin property)
    by_n = {d: dict(_domain_rules(tr_, d)) for d in TAG_DOMAINS}
    for k, name in enumerate(names):
        c = out[k]
        rl = (c or {}).get("rule") or {}
        rule = by_n.get(rl.get("domain") or ("system" if rl else ""), {}).get(rl.get("n")) if rl else None
        if not rule or not rule.get("desc"):
            continue
        pk = props[k] if props and k < len(props) else None
        d = (name or "").strip() if rule["desc"] == "tag" else prop_value(pk, rule.get("desc_prop", ""))
        if d not in (None, ""):
            c["description"] = str(d).strip()[:200]
            if c.get("object"):
                c["object"]["description"] = c["description"]
    return out


def _sys_prop_hits(tr_: dict, pk: dict) -> dict:
    """{"+" | "=": {code, info}}: the location / function the System rules reading a Digital Twin property give to an
    object (the first rule that matches, per aspect). Code: the part of the value the rule recognises, or the value
    of the code property ("Code = Digital Twin property")."""
    out = {}
    for i, rule in _domain_rules(tr_, "system"):
        if not rule.get("prop") or rule["kind"] not in ("location", "function"):
            continue
        sym = "+" if rule["kind"] == "location" else "="
        if sym in out:
            continue
        v = prop_value(pk, rule["prop"])
        if v in (None, ""):
            continue
        hit, tag, _span, _g = _rule_hit(rule, str(v))
        if not hit:
            continue
        raw = tag
        if rule.get("code") == "prop" and rule.get("code_prop"):
            cv = prop_value(pk, rule["code_prop"])
            raw = str(cv) if cv not in (None, "") else tag
        code = _as_code(sym, raw)
        if not code:
            continue
        out[sym] = {"code": code, "info": {"n": i, "domain": "system", "kind": rule["kind"], "match": rule["match"],
                                           "pattern": rule["pattern"], "note": rule.get("note", ""), "tag": tag, "code": code,
                                           "prop": rule["prop"], "prop_value": str(v), **({"code_prop": rule["code_prop"], "code_value": raw}
                                                                                          if rule.get("code") == "prop" else {})}}
    return out


def classify(name: str, tag_rules: Optional[dict] = None) -> dict:
    """{kind: "location"|"plant"|None, keywords: [...], candidates: {ref: (score, keyword)}, mnemonic,
    explicit: {"=": code, "+": code}, rule: {n, ...} | None, skip: bool} for one object name.
    tag_rules (clean_tag_rules), in this order:
    1. IEC 81346 (if allowed): can the tag be read as designations? "=FUNC+ARM15" -> the function =FUNC and
       the location +ARM15 (both kept: the function is in that location);
    2. the rules of the organisation then refine each part: a location rule works on the location part
       ("+ARM15"), a function rule on the function part ("=FUNC"); what the rule extracts becomes the code
       of that part (a regular expression that drops the digits: "+ARM15" -> "+ARM"), the other parts stay; without IEC parts, on the whole tag;
       component / ignore rules work on the whole tag and decide alone;
    3. the keywords (if allowed) when neither IEC nor a rule decided the kind."""
    tr_ = tag_rules or DEFAULT_TAG_RULES
    explicit, segs = {}, []
    if tr_.get("iec_explicit", True):
        segs = [(m.group(1), m.group(1) + m.group(2), m.start(), m.end()) for m in DESIG_RE.finditer((name or "").strip())]
        for sym, code, _a, _b in segs:
            explicit.setdefault(sym, code)
    text = _ascii(_strip_desig(name) if tr_.get("iec_explicit", True) else name)
    if tr_.get("_objects", True):  # one tag alone: read as a model of one object (see classify_all)
        return classify_all([name], tr_)[0]
    bc = _builtin_cable(name, tr_)  # default rule of a kind (tray, wire, cable) with no rule of the organisation
    if bc:  # a cable / wire is never a function nor a location -- before the System rules
        # "FIL_1713_+ARMX/090x1-1.A:1_vers_+ARMX/..." names the cabinets it joins
        return {"kind": None, "keyword": "", "explicit": {}, "keywords": [], "candidates": {}, "mnemonic": None,
                "skip": True, "cable": True, "object": {"domain": bc[0], "kind": bc[1], "code": "", "rule": None, "via": "cable"}}
    # 2. the rules of the organisation, in their order. When the tag was read as IEC 81346, a location /
    # function rule works on each PART of its aspect ("+ARM15" for a location rule, "=FUNC" for a function
    # rule) and refines it: "(?<=\+)[^\d]+" on "+ARM15" -> "+ARM", "=FUNC" unchanged. Otherwise (or for an
    # aspect IEC did not find) it works on the whole tag. Component / ignore rules work on the whole tag
    # and decide alone. The first rule that matches an aspect wins for that aspect.
    refined, infos = {}, []
    sys_rules = [r for r in (tr_.get("rules") or []) if (r.get("domain") or "system") == "system"]
    for i, rule in _domain_rules(tr_, "system"):
        if rule.get("prop"):  # a location / function read in a Digital Twin property: classify_all (not the tag)
            continue
        info = {"n": i, "domain": "system", "kind": rule["kind"], "match": rule["match"], "pattern": rule["pattern"], "note": rule.get("note", "")}
        if rule["kind"] in ("component", "ignore"):
            if refined:  # an aspect was already refined by an earlier rule: the tag is a location / function
                continue
            hit, tag, _span, _g = _rule_hit(rule, name)
            if not hit:
                continue
            return {"kind": None, "keyword": "", "explicit": {}, "keywords": [], "candidates": {}, "mnemonic": None,
                    "rule": {**info, "tag": tag}, "rules": [{**info, "tag": tag}], "skip": rule["kind"] == "ignore",
                    "component": rule["kind"] == "component"}
        sym = "+" if rule["kind"] == "location" else "="
        if sym in refined:
            continue
        parts = [g[1] for g in segs if g[0] == sym]
        if parts:  # each IEC part of this aspect: the regex sees "+ARM15" (then "ARM15"), the others "ARM15"
            tries = [(pt, (pt, pt[1:]) if rule["match"] == "regex" else (pt[1:],)) for pt in parts]
        else:
            tries = [(None, ((name or "").strip(),))]
        for part, texts in tries:
            for txt in texts:
                hit, tag, _span, grouped = _rule_hit(rule, txt)
                if not hit:
                    continue
                if rule["code"] != "tag":
                    code = ""  # generated (mnemonic + number)
                elif part and rule["match"] != "regex":
                    code = part  # starts with / ends with / contains: the rule recognises the part, as is
                else:
                    code = _as_code(sym, tag) if tag else ""
                refined[sym] = code
                infos.append({**info, "tag": tag, "part": part or "", "code": code})
                break
            if sym in refined:
                break
    if refined:
        exp = dict(explicit)
        for sym, code in refined.items():
            if code:
                exp[sym] = code
            else:
                exp.pop(sym, None)
        info = infos[0]
        loc_rule = next((x for x in infos if x["kind"] == "location"), None)
        fn_rule = next((x for x in infos if x["kind"] == "function"), None)
        if "+" in exp or (loc_rule and not fn_rule):
            return {"kind": "location", "keyword": "", "explicit": exp, "keywords": [], "candidates": {}, "mnemonic": None,
                    "rule": loc_rule or info, "rules": infos}
        base = classify(name, {**tr_, "rules": [], "keywords": True, "_objects": False})  # candidates / keywords for the evidence
        rule = sys_rules[fn_rule["n"] - 1] if fn_rule else {}
        cands = dict(base["candidates"])
        if rule.get("reference_id"):
            cands[rule["reference_id"]] = (0.95, f"règle {fn_rule['n']}")
        return {"kind": "plant", "keyword": "", "explicit": exp, "keywords": base["keywords"], "candidates": cands,
                "mnemonic": rule.get("mnemonic") or base["mnemonic"] or "F", "rule": fn_rule or info, "rules": infos}
    if not tr_.get("keywords", True):
        if "+" in explicit:
            return {"kind": "location", "keyword": "", "explicit": explicit, "keywords": [], "candidates": {}, "mnemonic": None}
        if "=" in explicit:
            return {"kind": "plant", "keyword": "", "explicit": explicit, "keywords": [], "candidates": {}, "mnemonic": "F"}
        return {"kind": None, "keyword": "", "explicit": explicit, "keywords": [], "candidates": {}, "mnemonic": None}
    # the built-in keywords, kind by kind: those of the locations if no location rule, those of the
    # functions if no function rule (EtapX Admin)
    cov = _covered(tr_)
    loc = LOCATION_RE.search(text) if "system:location" not in cov else None
    cands, kws, mnemonic, best = {}, [], None, -1.0
    for m, rx, c in (_FUNCTION_RULES if "system:function" not in cov else ()):
        hit = rx.search(text)
        if not hit:
            continue
        kws.append(hit.group(0))
        top = max(c.values())
        if top > best:
            best, mnemonic = top, m
        for rid, sc in c.items():
            if sc > cands.get(rid, (0, ""))[0]:
                cands[rid] = (sc, hit.group(0))
    first = text.split(" ")[0] if text else ""
    if "+" in explicit or (loc and (loc.start() == 0 or not cands)) or (loc and LOCATION_RE.fullmatch(first or "-")):
        return {"kind": "location", "keyword": loc.group(0) if loc else "", "explicit": explicit,
                "keywords": kws, "candidates": cands, "mnemonic": mnemonic}
    if cands or "=" in explicit:
        return {"kind": "plant", "keyword": "", "explicit": explicit, "keywords": kws, "candidates": cands,
                "mnemonic": mnemonic or "F"}
    return {"kind": None, "keyword": "", "explicit": explicit, "keywords": [], "candidates": {}, "mnemonic": None}


def _slug(name: str, n=24) -> str:
    s = re.sub(r"[^A-Z0-9]+", "-", _ascii(_strip_desig(name)).upper()).strip("-")
    return s[:n].strip("-") or "OBJ"


# ---- location names in the language of the person (labels of the locations created) -----------------
# One entry per kind of place: keywords (ascii, lower case) by language, and the name in each language
# of the interface. A name already written in the language asked is kept as is; otherwise the label is
# the name of the kind of place in that language + the identifiers of the name ("Salle électrique 2"
# -> "Electrical room 2"), and the original name in parentheses when other words would be lost.
LANGS = ("fr", "en", "de", "es", "it", "ja", "zh")
LOCATION_TYPES = [
    # specific places first (a data centre, a utility building): the first type found wins
    ({"fr": ["batiment data center", "batiment datacenter"], "en": ["data center building", "data centre building"]},
     {"fr": "Bâtiment data center", "en": "Data center building", "de": "Rechenzentrumsgebäude",
      "es": "Edificio del centro de datos", "it": "Edificio data center", "ja": "データセンター棟", "zh": "数据中心大楼"}),
    ({"fr": ["salle informatique", "salle serveurs", "salle des serveurs"], "en": ["data hall", "server room", "it room"],
      "de": ["serverraum"], "es": ["sala de servidores"], "it": ["sala server"]},
     {"fr": "Salle informatique", "en": "Data hall", "de": "Serverraum", "es": "Sala de servidores", "it": "Sala server",
      "ja": "サーバールーム", "zh": "机房"}),
    ({"fr": ["zone baies", "rangee de baies", "rangee"], "en": ["rack row", "rack area"], "de": ["rackreihe"],
      "es": ["fila de racks"], "it": ["fila di rack"]},
     {"fr": "Rangée de baies", "en": "Rack row", "de": "Rackreihe", "es": "Fila de racks", "it": "Fila di rack",
      "ja": "ラック列", "zh": "机柜列"}),
    ({"fr": ["zone ge exterieure", "zone ge", "zone groupes electrogenes", "zone groupe electrogene"],
      "en": ["generator yard", "generator area"]},
     {"fr": "Zone groupes électrogènes", "en": "Generator yard", "de": "Aggregatebereich",
      "es": "Zona de grupos electrógenos", "it": "Area gruppi elettrogeni", "ja": "発電機エリア", "zh": "发电机区域"}),
    ({"fr": ["local technique froid", "local froid", "salle des groupes froid"], "en": ["cooling plant room", "chiller room"],
      "de": ["kaltezentrale", "kaeltezentrale"], "es": ["sala de enfriadoras"], "it": ["centrale frigorifera"]},
     {"fr": "Local technique froid", "en": "Cooling plant room", "de": "Kältezentrale", "es": "Sala de enfriadoras",
      "it": "Centrale frigorifera", "ja": "冷凍機室", "zh": "冷冻站"}),
    ({"fr": ["local surete et services", "local surete"], "en": ["security and services room", "security room"]},
     {"fr": "Local sûreté et services", "en": "Security and services room", "de": "Sicherheits- und Technikraum",
      "es": "Sala de seguridad y servicios", "it": "Locale sicurezza e servizi", "ja": "防災・設備室", "zh": "安防及设备间"}),
    ({"fr": ["local hta", "poste hta"], "en": ["mv room", "mv substation"]},
     {"fr": "Local HTA", "en": "MV room", "de": "Mittelspannungsraum", "es": "Sala de media tensión",
      "it": "Locale media tensione", "ja": "高圧室", "zh": "中压室"}),
    ({"fr": ["cellule hta"], "en": ["mv cubicle"]},
     {"fr": "Cellule HTA", "en": "MV cubicle", "de": "Mittelspannungsfeld", "es": "Celda de media tensión",
      "it": "Cella media tensione", "ja": "高圧キュービクル", "zh": "中压开关柜"}),
    ({"fr": ["td services generaux", "tableau services generaux"], "en": ["general services board"]},
     {"fr": "TD services généraux", "en": "General services board", "de": "Unterverteilung Allgemeinbereich",
      "es": "Cuadro de servicios generales", "it": "Quadro servizi generali", "ja": "共用分電盤", "zh": "公共服务配电箱"}),
    ({"fr": ["td eclairage de secours", "tableau eclairage de secours"], "en": ["emergency lighting board"]},
     {"fr": "TD éclairage de secours", "en": "Emergency lighting board", "de": "Sicherheitsbeleuchtungsverteiler",
      "es": "Cuadro de alumbrado de emergencia", "it": "Quadro illuminazione di emergenza", "ja": "非常照明分電盤",
      "zh": "应急照明配电箱"}),
    ({"fr": ["td critique", "tableau critique"], "en": ["critical distribution board", "critical board"]},
     {"fr": "TD critique", "en": "Critical distribution board", "de": "Verteilung kritische Lasten", "es": "Cuadro crítico",
      "it": "Quadro carichi critici", "ja": "重要負荷分電盤", "zh": "关键负载配电箱"}),
    ({"fr": ["td froid", "tableau froid"], "en": ["cooling distribution board", "cooling board"]},
     {"fr": "TD froid", "en": "Cooling distribution board", "de": "Verteilung Kälte", "es": "Cuadro de refrigeración",
      "it": "Quadro raffreddamento", "ja": "冷却設備分電盤", "zh": "制冷配电箱"}),
    ({"fr": ["armoire pdu"], "en": ["pdu cabinet"], "de": ["pdu schrank"]},
     {"fr": "Armoire PDU", "en": "PDU cabinet", "de": "PDU-Schrank", "es": "Armario PDU", "it": "Armadio PDU",
      "ja": "PDU盤", "zh": "PDU柜"}),
    ({"fr": ["tgbt", "tableau general basse tension"], "en": ["main lv switchboard", "main switchboard", "msb"],
      "de": ["nshv", "niederspannungshauptverteilung"], "es": ["cuadro general"], "it": ["quadro generale"]},
     {"fr": "TGBT", "en": "Main LV switchboard", "de": "NSHV", "es": "Cuadro general BT", "it": "Quadro generale BT",
      "ja": "低圧主配電盤", "zh": "低压总配电柜"}),
    ({"fr": ["tableau divisionnaire", "td"], "en": ["sub distribution board", "distribution board", "sdb"],
      "de": ["unterverteilung"], "es": ["cuadro secundario"], "it": ["quadro secondario"]},
     {"fr": "Tableau divisionnaire", "en": "Sub-distribution board", "de": "Unterverteilung", "es": "Cuadro secundario",
      "it": "Quadro secondario", "ja": "分電盤", "zh": "分配电箱"}),
    ({"fr": ["tableau electrique", "tableau"], "en": ["switchboard", "panel"], "de": ["verteilung", "schaltanlage"],
      "es": ["cuadro electrico", "cuadro"], "it": ["quadro elettrico", "quadro"]},
     {"fr": "Tableau électrique", "en": "Switchboard", "de": "Verteilung", "es": "Cuadro eléctrico", "it": "Quadro elettrico",
      "ja": "配電盤", "zh": "配电柜"}),
    ({"fr": ["armoire electrique", "armoires", "armoire"], "en": ["electrical cabinet", "control cabinet", "cabinet", "enclosure"],
      "de": ["schaltschrank"], "es": ["armario electrico", "armario"], "it": ["armadio elettrico", "armadio"]},
     {"fr": "Armoire électrique", "en": "Electrical cabinet", "de": "Schaltschrank", "es": "Armario eléctrico",
      "it": "Armadio elettrico", "ja": "電気盤", "zh": "电气柜"}),
    ({"fr": ["coffret"], "en": ["box"], "de": ["kleinverteiler"], "es": ["caja"], "it": ["cassetta"]},
     {"fr": "Coffret", "en": "Enclosure", "de": "Kleinverteiler", "es": "Caja", "it": "Cassetta", "ja": "ボックス", "zh": "配电箱"}),
    ({"fr": ["cellule"], "en": ["cubicle"], "de": ["schaltfeld"], "es": ["celda"], "it": ["cella"]},
     {"fr": "Cellule", "en": "Cubicle", "de": "Schaltfeld", "es": "Celda", "it": "Cella", "ja": "キュービクル", "zh": "开关柜"}),
    ({"fr": ["baie"], "en": ["rack"], "de": ["rack"], "es": ["rack"], "it": ["rack"]},
     {"fr": "Baie", "en": "Rack", "de": "Rack", "es": "Rack", "it": "Rack", "ja": "ラック", "zh": "机柜"}),
    ({"fr": ["salle electrique", "local electrique"], "en": ["electrical room", "switch room"], "de": ["elektroraum"],
      "es": ["sala electrica"], "it": ["locale elettrico", "cabina elettrica"]},
     {"fr": "Local électrique", "en": "Electrical room", "de": "Elektroraum", "es": "Sala eléctrica", "it": "Locale elettrico",
      "ja": "電気室", "zh": "电气室"}),
    ({"fr": ["local technique"], "en": ["technical room", "plant room"], "de": ["technikraum"], "es": ["sala tecnica"],
      "it": ["locale tecnico"]},
     {"fr": "Local technique", "en": "Technical room", "de": "Technikraum", "es": "Sala técnica", "it": "Locale tecnico",
      "ja": "機械室", "zh": "设备间"}),
    ({"fr": ["chaufferie"], "en": ["boiler room"], "de": ["heizraum"], "es": ["sala de calderas"], "it": ["centrale termica"]},
     {"fr": "Chaufferie", "en": "Boiler room", "de": "Heizraum", "es": "Sala de calderas", "it": "Centrale termica",
      "ja": "ボイラー室", "zh": "锅炉房"}),
    ({"fr": ["atelier"], "en": ["workshop"], "de": ["werkstatt"], "es": ["taller"], "it": ["officina"]},
     {"fr": "Atelier", "en": "Workshop", "de": "Werkstatt", "es": "Taller", "it": "Officina", "ja": "作業場", "zh": "车间"}),
    ({"fr": ["hangar", "hall"], "en": ["hall"], "de": ["halle"], "es": ["nave"], "it": ["capannone"]},
     {"fr": "Hall", "en": "Hall", "de": "Halle", "es": "Nave", "it": "Capannone", "ja": "ホール", "zh": "厂房"}),
    ({"fr": ["entrepot", "magasin"], "en": ["warehouse", "store"], "de": ["lager"], "es": ["almacen"], "it": ["magazzino"]},
     {"fr": "Entrepôt", "en": "Warehouse", "de": "Lager", "es": "Almacén", "it": "Magazzino", "ja": "倉庫", "zh": "仓库"}),
    ({"fr": ["bureaux", "bureau"], "en": ["offices", "office"], "de": ["buro", "buero"], "es": ["oficinas", "oficina"],
      "it": ["uffici", "ufficio"]},
     {"fr": "Bureaux", "en": "Offices", "de": "Büro", "es": "Oficinas", "it": "Uffici", "ja": "事務所", "zh": "办公室"}),
    ({"fr": ["laboratoire"], "en": ["laboratory", "lab"], "de": ["labor"], "es": ["laboratorio"], "it": ["laboratorio"]},
     {"fr": "Laboratoire", "en": "Laboratory", "de": "Labor", "es": "Laboratorio", "it": "Laboratorio", "ja": "実験室", "zh": "实验室"}),
    ({"fr": ["couloir"], "en": ["corridor"], "de": ["flur"], "es": ["pasillo"], "it": ["corridoio"]},
     {"fr": "Couloir", "en": "Corridor", "de": "Flur", "es": "Pasillo", "it": "Corridoio", "ja": "廊下", "zh": "走廊"}),
    ({"fr": ["salle"], "en": ["room"], "de": ["raum"], "es": ["sala"], "it": ["sala"]},
     {"fr": "Salle", "en": "Room", "de": "Raum", "es": "Sala", "it": "Sala", "ja": "室", "zh": "房间"}),
    ({"fr": ["local"], "en": [], "de": [], "es": ["local"], "it": ["locale"]},
     {"fr": "Local", "en": "Room", "de": "Raum", "es": "Local", "it": "Locale", "ja": "室", "zh": "房间"}),
    ({"fr": ["batiment", "immeuble"], "en": ["building"], "de": ["gebaude", "gebaeude"], "es": ["edificio"], "it": ["edificio"]},
     {"fr": "Bâtiment", "en": "Building", "de": "Gebäude", "es": "Edificio", "it": "Edificio", "ja": "建物", "zh": "建筑"}),
    ({"fr": ["usine"], "en": ["factory", "plant"], "de": ["werk", "fabrik"], "es": ["fabrica"], "it": ["stabilimento"]},
     {"fr": "Usine", "en": "Factory", "de": "Werk", "es": "Fábrica", "it": "Stabilimento", "ja": "工場", "zh": "工厂"}),
    ({"fr": ["site"], "en": ["site"], "de": ["standort"], "es": ["emplazamiento"], "it": ["sito"]},
     {"fr": "Site", "en": "Site", "de": "Standort", "es": "Emplazamiento", "it": "Sito", "ja": "サイト", "zh": "厂区"}),
    ({"fr": ["sous sol"], "en": ["basement"], "de": ["untergeschoss", "keller"], "es": ["sotano"], "it": ["seminterrato"]},
     {"fr": "Sous-sol", "en": "Basement", "de": "Untergeschoss", "es": "Sótano", "it": "Seminterrato", "ja": "地下", "zh": "地下室"}),
    ({"fr": ["rdc", "rez de chaussee"], "en": ["ground floor"], "de": ["erdgeschoss"], "es": ["planta baja"], "it": ["piano terra"]},
     {"fr": "Rez-de-chaussée", "en": "Ground floor", "de": "Erdgeschoss", "es": "Planta baja", "it": "Piano terra",
      "ja": "1階", "zh": "一层"}),
    ({"fr": ["etage"], "en": ["floor", "level"], "de": ["etage", "geschoss"], "es": ["planta"], "it": ["piano"]},
     {"fr": "Étage", "en": "Floor", "de": "Geschoss", "es": "Planta", "it": "Piano", "ja": "階", "zh": "楼层"}),
    ({"fr": ["toiture", "toit"], "en": ["roof"], "de": ["dach"], "es": ["cubierta"], "it": ["copertura"]},
     {"fr": "Toiture", "en": "Roof", "de": "Dach", "es": "Cubierta", "it": "Copertura", "ja": "屋上", "zh": "屋顶"}),
    ({"fr": ["parking"], "en": ["car park", "parking"], "de": ["parkplatz"], "es": ["aparcamiento"], "it": ["parcheggio"]},
     {"fr": "Parking", "en": "Car park", "de": "Parkplatz", "es": "Aparcamiento", "it": "Parcheggio", "ja": "駐車場", "zh": "停车场"}),
    ({"fr": ["zone"], "en": ["area", "zone"], "de": ["bereich", "zone"], "es": ["zona"], "it": ["zona"]},
     {"fr": "Zone", "en": "Area", "de": "Bereich", "es": "Zona", "it": "Zona", "ja": "エリア", "zh": "区域"}),
]
_FILLER = {"de", "du", "des", "la", "le", "les", "l", "d", "the", "of", "der", "die", "das", "del", "di", "dei", "et", "and"}
_ACRONYM_RE = re.compile(r"^[A-Z]{2,6}\d{0,3}$")


def _lang(v) -> str:
    v = str(v or "fr").lower()[:2]
    return v if v in LANGS else "en"


def location_label(name: str, lang: str = "fr") -> dict:
    """{label, code_base, translated, kind_name} of a location named `name` (an object of the scene),
    in the language `lang` of the person. See LOCATION_TYPES."""
    lang = _lang(lang)
    orig = _strip_desig(name) or name
    text = _ascii(orig)
    hit = None
    for words, names in LOCATION_TYPES:
        for lg, kws in words.items():
            for kw in sorted(kws, key=len, reverse=True):
                if re.search(r"\b" + re.escape(kw) + r"\b", text):
                    hit = hit or (words, names, kw)
        if hit:
            break
    tokens = orig.split()
    # an acronym (+ identifiers) is the code in every language: "TGBT A" -> +TGBT-A, label "Main LV switchboard A"
    acronym = bool(tokens) and bool(_ACRONYM_RE.match(tokens[0])) and all(
        any(ch.isdigit() for ch in tk) or (len(tk) <= 3 and tk.isupper()) or len(_ascii(tk)) == 1 for tk in tokens[1:])
    if not hit:
        return {"label": orig, "code_base": _slug(orig) if acronym else _slug(orig), "translated": False}
    words, names, kw = hit
    native = any(re.search(r"\b" + re.escape(k) + r"\b", text) for k in words.get(lang, []))
    if native or names[lang] == orig:
        return {"label": orig, "code_base": _slug(orig) if acronym else _slug(orig), "translated": False}
    kw_words = set(kw.split())
    ids, lost = [], []
    for tk in tokens:
        a = _ascii(tk)
        if not a or a in kw_words:
            continue
        if any(ch.isdigit() for ch in tk) or (len(tk) <= 3 and tk.isupper()) or len(a) == 1:
            ids.append(tk)
        elif a not in _FILLER and not any(a in k.split() for kws in words.values() for k in kws):
            lost.append(tk)
    label = " ".join([names[lang]] + ids)
    if lost:
        label += f" ({orig})"
    base_lang = lang if lang in ("fr", "en", "de", "es", "it") else "en"
    # a translated name is longer than a native one ("Critical distribution board A"): not cut at 24
    code_base = _slug(orig) if acronym else _slug(" ".join([names[base_lang]] + ids), 40)
    return {"label": label[:200], "code_base": code_base, "translated": True}


# ---- project-specific function names in the language of the person ------------------------------
# A function matched to a reference function takes the reference's name (fr / en). A project-specific
# one is named after its 3D object, which is written in the model's own language: its label is given in
# the interface language like the locations (location_label): the name of the kind of function in that
# language + the identifiers of the object name ("Pompe eau glacée P2 (voie B)" -> "Chilled water pump
# P2 (path B)"), and the original name in parentheses when other words would be lost.
FUNCTION_SUBTYPES = [  # specific kinds first: (keywords, ascii lower case, any language), names
    (["pompe eau glacee", "pompe d eau glacee", "pompe eau froide", "chilled water pump", "chw pump"],
     {"fr": "Pompe eau glacée", "en": "Chilled water pump", "de": "Kaltwasserpumpe", "es": "Bomba de agua helada",
      "it": "Pompa acqua refrigerata", "ja": "冷水ポンプ", "zh": "冷冻水泵"}),
    (["arrivee reseau hta", "arrivee hta", "livraison hta", "poste de livraison", "raccordement hta", "mv incomer",
      "mv utility incomer", "mv supply", "utility mv supply"],
     {"fr": "Arrivée réseau HTA", "en": "MV utility incomer", "de": "Mittelspannungseinspeisung",
      "es": "Acometida de media tensión", "it": "Arrivo media tensione", "ja": "高圧受電", "zh": "中压进线"}),
    (["controle d acces", "controle acces", "access control", "lecteur de badges", "badgeuse"],
     {"fr": "Contrôle d'accès", "en": "Access control", "de": "Zutrittskontrolle", "es": "Control de acceso",
      "it": "Controllo accessi", "ja": "入退室管理", "zh": "门禁系统"}),
    (["automate de supervision", "supervision gtb", "gtb", "gtc", "bms controller", "building management"],
     {"fr": "Automate de supervision GTB", "en": "BMS controller", "de": "GLT-Steuerung", "es": "Controlador BMS",
      "it": "Controllore BMS", "ja": "BMSコントローラ", "zh": "楼宇管理控制器"}),
]
FUNCTION_NAMES = {  # rule mnemonic (FUNCTION_RULES) -> name of the kind of function per language
    "PU": {"fr": "Pompe", "en": "Pump", "de": "Pumpe", "es": "Bomba", "it": "Pompa", "ja": "ポンプ", "zh": "泵"},
    "HVAC": {"fr": "Groupe CVC", "en": "HVAC unit", "de": "Klimagerät", "es": "Unidad HVAC", "it": "Unità HVAC",
             "ja": "空調機", "zh": "空调机组"},
    "VFD": {"fr": "Variateur", "en": "Variable-frequency drive", "de": "Frequenzumrichter", "es": "Variador",
            "it": "Inverter", "ja": "インバータ", "zh": "变频器"},
    "SS": {"fr": "Démarreur progressif", "en": "Soft starter", "de": "Sanftanlasser", "es": "Arrancador suave",
           "it": "Avviatore statico", "ja": "ソフトスタータ", "zh": "软启动器"},
    "CV": {"fr": "Convoyeur", "en": "Conveyor", "de": "Förderband", "es": "Transportador", "it": "Trasportatore",
           "ja": "コンベヤ", "zh": "输送机"},
    "FAN": {"fr": "Ventilateur", "en": "Fan", "de": "Lüfter", "es": "Ventilador", "it": "Ventilatore", "ja": "ファン", "zh": "风机"},
    "CMP": {"fr": "Compresseur", "en": "Compressor", "de": "Kompressor", "es": "Compresor", "it": "Compressore",
            "ja": "コンプレッサ", "zh": "压缩机"},
    "MIX": {"fr": "Agitateur", "en": "Mixer", "de": "Rührwerk", "es": "Agitador", "it": "Agitatore", "ja": "撹拌機", "zh": "搅拌机"},
    "LIFT": {"fr": "Levage", "en": "Lifting equipment", "de": "Hebezeug", "es": "Elevación", "it": "Sollevamento",
             "ja": "昇降機", "zh": "起重设备"},
    "MOT": {"fr": "Moteur", "en": "Motor", "de": "Motor", "es": "Motor", "it": "Motore", "ja": "モータ", "zh": "电机"},
    "EL": {"fr": "Éclairage de sécurité", "en": "Emergency lighting", "de": "Sicherheitsbeleuchtung",
           "es": "Alumbrado de emergencia", "it": "Illuminazione di emergenza", "ja": "非常照明", "zh": "应急照明"},
    "LC": {"fr": "Barrière immatérielle", "en": "Light curtain", "de": "Lichtvorhang", "es": "Cortina de luz",
           "it": "Barriera fotoelettrica", "ja": "ライトカーテン", "zh": "光幕"},
    "SL": {"fr": "Colonne lumineuse", "en": "Stack light", "de": "Signalsäule", "es": "Columna luminosa",
           "it": "Colonna luminosa", "ja": "積層表示灯", "zh": "信号灯柱"},
    "LT": {"fr": "Éclairage", "en": "Lighting", "de": "Beleuchtung", "es": "Alumbrado", "it": "Illuminazione",
           "ja": "照明", "zh": "照明"},
    "EV": {"fr": "Borne de recharge", "en": "EV charging point", "de": "Ladestation", "es": "Punto de recarga",
           "it": "Punto di ricarica", "ja": "EV充電器", "zh": "充电桩"},
    "SOC": {"fr": "Prises de courant", "en": "Socket outlets", "de": "Steckdosen", "es": "Tomas de corriente",
            "it": "Prese", "ja": "コンセント", "zh": "插座"},
    "PV": {"fr": "Installation photovoltaïque", "en": "PV installation", "de": "PV-Anlage", "es": "Instalación fotovoltaica",
           "it": "Impianto fotovoltaico", "ja": "太陽光発電", "zh": "光伏系统"},
    "PFC": {"fr": "Compensation d'énergie réactive", "en": "Power factor correction", "de": "Blindleistungskompensation",
            "es": "Compensación de reactiva", "it": "Rifasamento", "ja": "力率改善", "zh": "无功补偿"},
    "BESS": {"fr": "Stockage par batteries", "en": "Battery storage", "de": "Batteriespeicher", "es": "Baterías",
             "it": "Accumulo a batterie", "ja": "蓄電池", "zh": "电池储能"},
    "UPS": {"fr": "Onduleur", "en": "UPS", "de": "USV", "es": "SAI", "it": "UPS", "ja": "UPS", "zh": "UPS"},
    "GEN": {"fr": "Groupe électrogène", "en": "Generator set", "de": "Stromaggregat", "es": "Grupo electrógeno",
            "it": "Gruppo elettrogeno", "ja": "発電機", "zh": "发电机组"},
    "ATS": {"fr": "Inverseur de sources", "en": "Transfer switch", "de": "Netzumschaltung", "es": "Conmutador de redes",
            "it": "Commutatore di rete", "ja": "切替開閉器", "zh": "双电源切换"},
    "HTA": {"fr": "Arrivée HTA", "en": "MV incomer", "de": "MS-Einspeisung", "es": "Acometida MT", "it": "Arrivo MT",
            "ja": "高圧受電", "zh": "中压进线"},
    "INC": {"fr": "Arrivée générale", "en": "Main incomer", "de": "Haupteinspeisung", "es": "Acometida general",
            "it": "Arrivo generale", "ja": "主幹", "zh": "总进线"},
    "RCD": {"fr": "Protection différentielle", "en": "Residual current protection", "de": "Fehlerstromschutz",
            "es": "Protección diferencial", "it": "Protezione differenziale", "ja": "漏電保護", "zh": "漏电保护"},
    "FDR": {"fr": "Départ", "en": "Feeder", "de": "Abgang", "es": "Salida", "it": "Partenza", "ja": "分岐回路", "zh": "馈线"},
    "ACS": {"fr": "Contrôle d'accès", "en": "Access control", "de": "Zutrittskontrolle", "es": "Control de acceso",
            "it": "Controllo accessi", "ja": "入退室管理", "zh": "门禁系统"},
    "TC": {"fr": "Transformateur de commande", "en": "Control transformer", "de": "Steuertransformator",
           "es": "Transformador de mando", "it": "Trasformatore di comando", "ja": "制御用変圧器", "zh": "控制变压器"},
    "TR": {"fr": "Transformateur", "en": "Transformer", "de": "Transformator", "es": "Transformador", "it": "Trasformatore",
           "ja": "変圧器", "zh": "变压器"},
    "MTR": {"fr": "Comptage", "en": "Metering", "de": "Zählung", "es": "Medida", "it": "Misura", "ja": "計量", "zh": "计量"},
    "FIRE": {"fr": "Sécurité incendie", "en": "Fire safety", "de": "Brandschutz", "es": "Protección contra incendios",
             "it": "Antincendio", "ja": "防災設備", "zh": "消防系统"},
    "ES": {"fr": "Arrêt d'urgence", "en": "Emergency stop", "de": "Not-Halt", "es": "Parada de emergencia",
           "it": "Arresto di emergenza", "ja": "非常停止", "zh": "急停"},
    "SD": {"fr": "Porte de protection", "en": "Safety door", "de": "Schutztür", "es": "Puerta de protección",
           "it": "Porta di protezione", "ja": "安全扉", "zh": "安全门"},
    "RIO": {"fr": "E/S déportées", "en": "Remote I/O", "de": "Dezentrale E/A", "es": "E/S remotas", "it": "I/O remoti",
            "ja": "リモートI/O", "zh": "远程I/O"},
    "PLC": {"fr": "Automate", "en": "PLC", "de": "SPS", "es": "Autómata", "it": "PLC", "ja": "PLC", "zh": "PLC"},
    "HMI": {"fr": "IHM", "en": "HMI", "de": "Bediengerät", "es": "HMI", "it": "HMI", "ja": "HMI", "zh": "人机界面"},
    "VLV": {"fr": "Vanne", "en": "Valve", "de": "Ventil", "es": "Válvula", "it": "Valvola", "ja": "バルブ", "zh": "阀门"},
    "WH": {"fr": "Chauffe-eau", "en": "Water heater", "de": "Warmwasserbereiter", "es": "Calentador de agua",
           "it": "Scaldacqua", "ja": "給湯器", "zh": "热水器"},
    "HT": {"fr": "Chauffage", "en": "Heating", "de": "Heizung", "es": "Calefacción", "it": "Riscaldamento", "ja": "暖房", "zh": "加热"},
    "TT": {"fr": "Mesure de température", "en": "Temperature measurement", "de": "Temperaturmessung",
           "es": "Medida de temperatura", "it": "Misura di temperatura", "ja": "温度計測", "zh": "温度测量"},
    "PS": {"fr": "Alimentation 24 V", "en": "24 V power supply", "de": "24-V-Netzteil", "es": "Fuente 24 V",
           "it": "Alimentatore 24 V", "ja": "24V電源", "zh": "24V电源"},
    "MACH": {"fr": "Machine", "en": "Machine", "de": "Maschine", "es": "Máquina", "it": "Macchina", "ja": "機械", "zh": "机器"},
}
_QUALIFIER_RE = re.compile(r"\(?\b(voie|path|ligne|line|cote|side)\s+([A-Za-z0-9]{1,3})\b\)?", re.I)
_QUALIFIER = {"fr": "voie", "en": "path", "de": "Pfad", "es": "vía", "it": "via", "ja": "系統", "zh": "路"}


def function_label(name: str, lang: str = "fr") -> dict:
    """{label, translated} of a project-specific function named after its 3D object `name`, in the
    language `lang` of the person. See FUNCTION_SUBTYPES / FUNCTION_NAMES."""
    lang = _lang(lang)
    orig = _strip_desig(name) or name
    text = _ascii(orig)
    names, kws = None, []
    for words, nm in FUNCTION_SUBTYPES:
        hit = [w for w in words if re.search(r"\b" + re.escape(w) + r"\b", text)]
        if hit:
            names, kws = nm, hit
            break
    if names is None:
        c = classify(orig)
        names = FUNCTION_NAMES.get(c.get("mnemonic") or "")
        kws = c.get("keywords") or []
    if not names:
        return {"label": orig, "translated": False}
    target = names.get(lang) or names["en"]
    t_ascii = _ascii(target)
    if t_ascii in text or orig == target or any(k in t_ascii for k in kws):
        return {"label": orig, "translated": False}  # already written in that language
    q = _QUALIFIER_RE.search(orig)
    qual = f"({_QUALIFIER.get(lang, 'path')} {q.group(2)})" if q else ""
    rest = _QUALIFIER_RE.sub(" ", orig) if q else orig
    kw_words = {w for k in kws for w in k.split()}
    ids, lost = [], []
    for tk in rest.replace("(", " ").replace(")", " ").split():
        a = _ascii(tk)
        if not a or all(w in kw_words or w in _FILLER for w in a.split()):
            continue
        if any(ch.isdigit() for ch in tk) or (len(tk) <= 4 and tk.isupper()) or len(a) == 1:
            if tk not in target.split():
                ids.append(tk)
        else:
            lost.append(tk)
    label = " ".join([target] + ids + ([qual] if qual else []))
    if lost:
        label += f" ({orig})"
    return {"label": label[:200], "translated": True}


def _center(box):
    return [(box[0][i] + box[1][i]) / 2 for i in range(3)] if box else None


def _inside(p, box) -> bool:
    return bool(p and box) and all(box[0][i] - 1e-6 <= p[i] <= box[1][i] + 1e-6 for i in range(3))


def _volume(box) -> float:
    return (box[1][0] - box[0][0]) * (box[1][1] - box[0][1]) * (box[1][2] - box[0][2]) if box else float("inf")


def _pct(v) -> str:
    return f"{round(v * 100)} %"


def _project_env(store, project_id: str):
    """The customer environment of a project (EtapX Admin), else of its nearest parent project (EtapX Manage
    sub-projects), else None."""
    from . import admin as AD

    pid, seen = project_id, set()
    while pid and pid not in seen:
        seen.add(pid)
        env = AD.project_environment(store, pid)
        if env:
            return env
        if not _has_table(store, "project_meta"):
            return None
        with store._lock:
            row = store.conn.execute("SELECT data_json FROM project_meta WHERE project_id=?", (pid,)).fetchone()
        try:
            pid = (json.loads(row["data_json"]).get("parent_id") if row else "") or ""
        except (ValueError, TypeError):
            pid = ""
    return None


def _has_table(store, name: str) -> bool:
    with store._lock:
        return store.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def project_tag_rules(store, project_id: str) -> dict:
    """The tag analysis rules that apply to a project: those of its customer environment (EtapX Admin, the
    project's or its nearest parent's), and the default (built-in) rules for each KIND that has no enabled
    rule there (user request 2026-11-05): no wire rule -> the built-in wire names; no function rule -> the
    built-in function keywords... Extra fields: covered ["domain:kind"], source "environment" (at least one
    enabled rule) | "default", env {id, code, name} | None, count (enabled rules)."""
    env = _project_env(store, project_id) if project_id else None
    try:
        rules = clean_tag_rules(((env or {}).get("settings") or {}).get("tag_rules"))
    except ValueError:
        rules = clean_tag_rules(None)
    n = sum(1 for r in rules["rules"] if r.get("enabled", True))
    envv = {"id": env.get("id"), "code": env.get("code"), "name": env.get("name")} if env else None
    # the default rules apply kind by kind: for a kind (wire, location, function...) with no rule of the
    # environment (keywords on: the "keywords" setting of the first version is no longer used)
    return {**rules, "keywords": True, "builtin": True, "covered": sorted(_covered(rules)),
            "source": "environment" if n else "default", "env": envv, "count": n}


def _iec_parts(name: str) -> list:
    """The IEC 81346 parts of a tag, in their order: "=FUNC+ARM16-X1" -> ["=FUNC", "+ARM16", "-X1"]."""
    raw = (name or "").strip()
    parts = [(m.start(), m.group(1) + m.group(2)) for m in DESIG_RE.finditer(raw)]
    if parts:  # a product part only after a designation (else "Pompe-P1" would be one)
        parts += [(m.start(), m.group(1) + m.group(2)) for m in PRODUCT_RE.finditer(raw) if m.start() > parts[0][0]]
    return [x for _, x in sorted(parts)]


def _aspects(kind: str, codes: dict, iec: list, c: dict) -> list:
    """One result per aspect of a tag (EtapX Admin test box): the location, then the function, each with
    how it was found -- {kind, code, part (the IEC part), via "iec" | "iec+rule" | "rule" | "keyword", rule
    {n, match, pattern, note} | None, keyword}."""
    if kind not in ("location", "function"):
        return []
    rules = {("location" if x["kind"] == "location" else "function"): x for x in c.get("rules") or []
             if x["kind"] in ("location", "function")}
    out = []
    for asp, sym in (("location", "+"), ("function", "=")):
        part = next((d for d in iec if d.startswith(sym)), "")
        rl = rules.get(asp)
        code = codes.get(asp, "")
        if not (code or part or rl or asp == kind):
            continue
        via = ("iec+rule" if part and rl else "rule" if rl else "iec" if part else "keyword")
        out.append({"kind": asp, "domain": "system", "code": code, "part": part, "via": via,
                    "rule": {k: rl.get(k, "") for k in ("n", "domain", "match", "pattern", "note")} if rl else None,
                    "keyword": c.get("keyword") or (c["keywords"][0] if c.get("keywords") else "") if via == "keyword" else ""})
    return out


def explain_all(names: list, tag_rules: Optional[dict] = None, props: Optional[list] = None) -> list:
    """How the tags of a model are read together ({location} / {function} are the names of the model);
    props: the GLB properties of each object (same order)."""
    tr_ = tag_rules or DEFAULT_TAG_RULES
    return [explain(n, tr_, c) for n, c in zip(names, classify_all(names, tr_, props))]


def explain(name: str, tag_rules: Optional[dict] = None, c: Optional[dict] = None) -> dict:
    """How one tag is read (EtapX Admin "test" box): {kind, code, codes {function, location}, iec [designations
    read], via "iec" | "iec+rule" | "rule" | "keyword" | "cable" | "", rule, keyword}."""
    tr_ = tag_rules or DEFAULT_TAG_RULES
    c = c if c is not None else classify(name, tr_)
    if c.get("object"):  # an electrical / mechanical object: its row, then the system reading of its tag
        o, ctx = c["object"], c.get("context") or {}
        iec = _iec_parts(name) if tr_.get("iec_explicit", True) else []
        exp = ctx.get("explicit") or {}
        codes = {"function": exp.get("=", ""), "location": exp.get("+", "")}
        prod = next((x for x in iec if x.startswith("-")), "")
        row = {"kind": o["kind"], "domain": o["domain"], "code": o["code"], "part": prod, "via": ("iec+rule" if prod and o["via"] == "rule" else o["via"]),
               "rule": {k: o["rule"].get(k, "") for k in ("n", "domain", "match", "pattern", "note", "value", "prop", "prop_value", "more", "lp", "rp", "code_prop", "code_value", "strip_value")} if o.get("rule") else None,
               "keyword": ""}
        context = [a for a in _aspects("location" if codes["location"] else "function", codes, iec, ctx) if a["code"] or a["part"]]
        return {"name": name, "kind": o["kind"], "domain": o["domain"], "code": o["code"], "codes": codes, "iec": iec,
                "via": o["via"], "rule": row["rule"], "rules": [], "aspects": [row] + context, "keyword": "", "mnemonic": None}
    kind = ("ignore" if c.get("skip") else "component" if c.get("component") else
            {"location": "location", "plant": "function"}.get(c["kind"], "unrecognized"))
    exp = c.get("explicit") or {}
    codes = {"function": exp.get("=", ""), "location": exp.get("+", "")} if kind in ("location", "function") else {"function": "", "location": ""}
    code = codes["location" if kind == "location" else "function"] if kind in ("location", "function") else ""
    iec = _iec_parts(name) if tr_.get("iec_explicit", True) else []
    if c.get("cable"):
        via = "cable"
    elif c.get("rule"):
        via = "iec+rule" if iec and kind in ("location", "function") else "rule"
    else:
        via = "iec" if any(codes.values()) else "keyword" if kind != "unrecognized" else ""
    return {"name": name, "kind": kind, "domain": "system" if kind in ("location", "function", "ignore") else "", "code": code,
            "codes": codes, "iec": iec, "via": via, "rule": c.get("rule"),
            "rules": [{"n": x["n"], "kind": x["kind"], "part": x.get("part", ""), "code": x.get("code", "")} for x in c.get("rules") or []],
            "aspects": _aspects(kind, codes, iec, c),
            "keyword": c.get("keyword") or (c["keywords"][0] if c.get("keywords") else ""), "mnemonic": c.get("mnemonic")}


def _norms_key(project_id: str) -> str:
    return f"scene_norms:{project_id}"


def project_norms(store, project_id: str) -> list:
    """The standards selected for the analysis of the digital twin of a project (kept from one analysis to the next)."""
    from . import scene_norms as SN
    try:
        return SN.clean(json.loads(store.get_library_meta(_norms_key(project_id)) or "[]"))
    except (ValueError, TypeError):
        return []


MAX_OBJECTS_DEFAULT = 3000  # per kind, in the identification window


def identify(store, project_id: str, lang: str = "fr", norms: Optional[list] = None, max_objects: Optional[int] = MAX_OBJECTS_DEFAULT,
             potentials: bool = True, progress=None) -> dict:
    """The proposal (nothing is written): {scene, items: [item], unrecognized: [names], counts}.
    item = {key, kind, code, label, description, status "new"|"exists"|"linked", object {index, name},
    origin, reference_id, reference, candidates [{id, name, name_en, family, score, why, why_en}],
    location (functions) / functions (locations), components, keywords, justification, justification_en}."""
    # progress(percent, step) of a long analysis (the tree's "Re-run the analysis": a progress bar, user 2026-11-14)
    tick = progress if callable(progress) else (lambda pct, step: None)
    from . import warehouse as W
    from . import scene_norms as SN

    if norms is None:  # the standards chosen at the previous analysis
        norms = project_norms(store, project_id)
    else:  # chosen now (EtapX Model, "Identify from the model"): kept for the next analyses
        norms = SN.clean(norms)
        store.set_library_meta(_norms_key(project_id), json.dumps(norms))
    data = W.list_locations(store, project_id)
    scene = W.project_scene(store, project_id)
    if not scene:
        raise ApiError(E.NOT_FOUND, "no 3D scene: associate a 3D model (.glb) with the project in EtapX 3DInsight")
    pmap = model_props(store, store.get_insight_model(scene["model"]["id"]))  # GLB properties (rules on a property)
    nodes = sync_named((store.get_insight_model(scene["model"]["id"]).get("summary") or {}).get("nodes") or [], pmap)
    by_idx = {n["index"]: n for n in nodes}
    refs = _refs()
    existing = {"plant": {p["code"]: p for p in data["plants"]}, "location": {l["code"]: l for l in data["locations"]}}
    shown = {}  # object index -> (kind, code) of an existing function / location shown on it
    for kind in ("plant", "location"):
        for e in existing[kind].values():
            if e.get("object"):
                shown.setdefault((kind, e["object"]["index"]), e["code"])
    used = {k: set(v) for k, v in existing.items()}

    def free(kind, base, digits=None):
        sym = "=" if kind == "plant" else "+"
        if digits:
            code = f"{sym}{base}{digits}"
            if code not in used[kind]:
                return code
        if kind == "location" and f"{sym}{base}" not in used[kind]:
            return f"{sym}{base}"
        i = 1
        while f"{sym}{base}{i}" in used[kind]:
            i += 1
        return f"{sym}{base}{i}"

    rules = project_tag_rules(store, project_id)
    aliases = chosen_codes(store, project_id)  # the person's earlier choices: proposed code -> code chosen instead
    named = [n for n in nodes if n.get("name")]
    tick(8, "classify")
    cls = dict(zip((n["index"] for n in named), classify_all([n["name"] for n in named], rules, [pmap.get(n["index"]) for n in named])))
    # the locations / functions deduced from the vocabulary of the selected standards (names left unrecognised)
    voc, by_norm = SN.vocabulary(norms), {}
    if voc["location"] or voc["function"]:
        for n in named:
            c = cls.get(n["index"])
            if not c or c.get("kind") or c.get("object") or c.get("skip") or c.get("component") or c.get("cable"):
                continue
            d = SN.deduce(n["name"], voc)
            if not d:
                continue
            by_norm[n["index"]] = d
            if d["kind"] == "location":
                cls[n["index"]] = {**c, "kind": "location", "keyword": d["word"]}
            else:
                cls[n["index"]] = {**c, "kind": "plant", "keywords": [d["word"]], "candidates": d["candidates"], "mnemonic": d["mnemonic"]}

    def under_cable(n):  # a cable, or an object inside a cable / cable tray
        k = n["index"]
        while k is not None and k in by_idx:
            if (cls.get(k) or {}).get("cable"):
                return True
            k = by_idx[k].get("parent")
        return False

    cables = [n["name"] for n in nodes if (cls.get(n["index"]) or {}).get("cable")
              and not (n.get("parent") is not None and under_cable(by_idx.get(n["parent"], {"index": None})))]

    def func_ancestor(n):
        p = n.get("parent")
        while p is not None and p in by_idx:
            c = cls.get(p)
            if c and c["kind"] == "plant":
                return p
            p = by_idx[p].get("parent")
        return None

    items, unrecognized, loc_items = [], [], {}
    by_code = {}  # location code found in this scene -> its item: one location, however many objects carry it
    tick(45, "locations")
    # 1. locations
    for n in nodes:
        c = cls.get(n["index"])
        if not c or c["kind"] != "location" or under_cable(n):
            continue
        loc_name = location_label(n["name"], lang)  # the label in the language of the person
        code = shown.get(("location", n["index"])) or c["explicit"].get("+")
        if not code:
            code = free("location", loc_name["code_base"])
        alias_from = ""
        if not shown.get(("location", n["index"])) and aliases["location"].get(code, code) != code:
            alias_from, code = code, aliases["location"][code]  # validated before: "+ARMBPC" -> "+ARM_BPC"
        if code and code in by_code:
            # "+ARM491A01__64", "+ARM420A03__107"... read as "+ARM" by a rule: the same location, one more object
            # (user report 2026-11-05: 301 lines "+ARM" for one location)
            it = by_code[code]
            it["objects"].append({"index": n["index"], "name": n["name"]})
            loc_items[n["index"]] = it
            continue
        if alias_from or (c["explicit"].get("+") == code and loc_name["label"].startswith("+")):
            # the name is only a designation (or the code was chosen by the person): the label is the code
            # without its sign ("+ARM" -> "ARM")
            loc_name = {**loc_name, "label": code[1:], "translated": False}
        status = "linked" if shown.get(("location", n["index"])) == code else "exists" if code in used["location"] else "new"
        used["location"].add(code)
        if status != "new":  # an existing location keeps its own label (never overwritten)
            loc_name = {**loc_name, "label": (existing["location"].get(code) or {}).get("label") or loc_name["label"],
                        "translated": False}
        rl = c.get("rule")
        why = (f"règle d'analyse des tags {rule_label(rl)} ({_rule_text(rl)})" if rl
               else f"désignation explicite {c['explicit']['+']} dans le nom" if "+" in c["explicit"]
               else f"mot-clé « {c['keyword']} » (bâtiment, salle, zone ou armoire)")
        why_en = (f"tag analysis rule {rule_label(rl)} ({_rule_text(rl, 'en')})" if rl
                  else f"explicit designation {c['explicit']['+']} in the name" if "+" in c["explicit"]
                  else f"keyword “{c['keyword']}” (building, room, area or cabinet)")
        it = {"key": f"location:{n['index']}", "kind": "location", "code": code,
              "label": loc_name["label"], "label_en": loc_name["label"], "description": c.get("description") or "", "status": status,
              "object": {"index": n["index"], "name": n["name"]}, "objects": [{"index": n["index"], "name": n["name"]}],
              "origin": "", "reference_id": "", "reference": None,
              "candidates": [], "functions": [], "components": [], "keywords": [c["keyword"]] if c["keyword"] else [],
              "justification": f"Objet 3D « {n['name']} » : {why}. Un bâtiment, une salle ou une armoire est une localisation (+)."
                               + (f" Libellé dans la langue de l'interface : « {loc_name['label']} »." if loc_name["translated"] else ""),
              "justification_en": f"3D object “{n['name']}”: {why_en}. A building, a room or a cabinet is a location (+)."
                                  + (f" Label in the interface language: “{loc_name['label']}”." if loc_name["translated"] else "")}
        if alias_from:
            _aliased(it, alias_from)
        items.append(it)
        loc_items[n["index"]] = it
        by_code[code] = it
    for it in items:  # a location carried by several objects says so
        if len(it.get("objects") or []) > 1:
            k = len(it["objects"])
            names = ", ".join(o["name"] for o in it["objects"][:5]) + ("…" if k > 5 else "")
            it["justification"] += f" {k} objets 3D portent ce code et sont regroupés dans cette seule localisation : {names}."
            it["justification_en"] += f" {k} 3D objects carry this code and are grouped in this one location: {names}."

    def location_of(n):
        p = n.get("parent")
        while p is not None and p in by_idx:
            if p in loc_items:
                return loc_items[p], "parent"
            p = by_idx[p].get("parent")
        ctr = _center(n.get("subtree_bbox") or n.get("bbox"))
        best = None
        for idx, it in loc_items.items():
            box = by_idx[idx].get("subtree_bbox") or by_idx[idx].get("bbox")
            if idx != n["index"] and _inside(ctr, box) and (best is None or _volume(box) < best[0]):
                best = (_volume(box), it)
        return (best[1], "volume") if best else (None, "")

    tick(60, "functions")
    # 2. functions (an object under a recognised function is one of its components)
    for n in nodes:
        c = cls.get(n["index"])
        if not c or under_cable(n):  # cables and what they hold: never a function
            continue
        if c["kind"] is None:
            if c.get("skip") or c.get("component"):  # rules of the organisation: ignored, or a component
                continue
            if func_ancestor(n) is None:  # an object under a recognised function is one of its components
                unrecognized.append(n["name"])
            continue
        if c["kind"] == "location" and "=" in c["explicit"]:
            # "=A1+CAB1 Armoire": the function =A1 has devices in the cabinet +CAB1 (not shown by it)
            code = c["explicit"]["="]
            if code not in {i["code"] for i in items if i["kind"] == "plant"}:
                loc = loc_items.get(n["index"])
                items.append(_function_item(n, c, code, existing, shown, refs, loc, "designation", [], by_object=False))
                used["plant"].add(code)
            continue
        if c["kind"] != "plant" or func_ancestor(n) is not None:
            continue
        comps = []
        stack = list(n.get("children") or [])
        while stack:
            k = stack.pop(0)
            kn = by_idx.get(k)
            if not kn:
                continue
            if under_cable(kn):  # a cable leaving the equipment is not one of its components
                continue
            if kn.get("name") and k not in loc_items and not (cls.get(k) or {}).get("skip"):
                comps.append(kn["name"])
                kc = cls.get(k)
                for rid, (sc, kw) in (kc["candidates"].items() if kc else []):
                    sc = round(sc * .85, 3)  # a component is evidence, weaker than the object's own name
                    if sc > c["candidates"].get(rid, (0, ""))[0]:
                        c["candidates"][rid] = (sc, f"{kw} @ {kn['name']}")
            stack.extend(kn.get("children") or [])
        code = shown.get(("plant", n["index"])) or c["explicit"].get("=")
        if not code:
            m = TAG_RE.search(_strip_desig(n["name"]))
            code = free("plant", c["mnemonic"], m.group(1) if m else None)
        alias_from = ""
        if not shown.get(("plant", n["index"])) and aliases["plant"].get(code, code) != code:
            alias_from, code = code, aliases["plant"][code]
        loc, how = location_of(n)
        items.append(_function_item(n, c, code, existing, shown, refs, loc, how, comps))
        if alias_from:
            _aliased(items[-1], alias_from)
        used["plant"].add(code)
    # 2b. the functions and locations read in a Digital Twin property of the OBJECTS (a System rule on a property, e.g.
    # sync.attr.Function / sync.attr.Location of a synchronised model): proposed even when no object IS that function /
    # location -- the motor "=F1+L2-M1" makes =F1 and +L2 exist; its objects are the function's components
    # (user report 2026-11-26: "only the locations", "the enclosures were not identified")
    prop_objs = {"+": {}, "=": {}}
    for n in nodes:
        c = cls.get(n["index"])
        if not c or not c.get("object") or under_cable(n):
            continue
        for sym, pcode in (c.get("prop_sys") or {}).items():
            if pcode and sym in prop_objs:
                prop_objs[sym].setdefault(pcode, []).append(n)

    def _shown(o):  # an object by its code when a rule gave it one (a synchronised tag), else by its name
        return (((cls.get(o["index"]) or {}).get("object") or {}).get("code") or o["name"]).strip()

    def _names(objs):
        return ", ".join(_shown(o) for o in objs[:6]) + ("…" if len(objs) > 6 else "")
    for pcode, objs in prop_objs["+"].items():
        if pcode in by_code:
            continue
        status = "exists" if pcode in used["location"] else "new"
        used["location"].add(pcode)
        label = (existing["location"].get(pcode) or {}).get("label") or pcode[1:]
        it = {"key": f"location:prop:{pcode}", "kind": "location", "code": pcode, "label": label, "label_en": label,
              "description": "", "status": status, "object": None, "source_object": {"index": objs[0]["index"], "name": objs[0]["name"]},
              "objects": [], "origin": "", "reference_id": "", "reference": None, "candidates": [], "functions": [], "components": [],
              "keywords": [],
              "justification": f"Localisation {pcode} lue dans une propriété du jumeau numérique de {len(objs)} objet(s) 3D : {_names(objs)}.",
              "justification_en": f"Location {pcode} read in a Digital Twin property of {len(objs)} 3D object(s): {_names(objs)}."}
        items.append(it)
        by_code[pcode] = it
    plant_codes = {i["code"] for i in items if i["kind"] == "plant"}
    for pcode, objs in prop_objs["="].items():
        if pcode in plant_codes:
            continue
        locs = {((cls.get(o["index"]) or {}).get("prop_sys") or {}).get("+") for o in objs} - {None, ""}
        lcode = next(iter(locs)) if len(locs) == 1 else ""
        fc = {"candidates": {}, "keywords": [], "description": ""}
        it = _function_item(objs[0], fc, pcode, existing, shown, refs, None, "property", [_shown(o) for o in objs], by_object=False)
        it["key"] = f"plant:prop:{pcode}"
        it["location"] = lcode
        it["justification"] = (f"Fonction {pcode} lue dans une propriété du jumeau numérique de {len(objs)} objet(s) 3D, ses composants : "
                               f"{_names(objs)}" + (f" ; localisation {lcode}" if lcode else "") + " ; fonction spécifique au projet.")
        it["justification_en"] = (f"Function {pcode} read in a Digital Twin property of {len(objs)} 3D object(s), its components: "
                                  f"{_names(objs)}" + (f"; location {lcode}" if lcode else "") + "; project-specific function.")
        items.append(it)
        used["plant"].add(pcode)
        plant_codes.add(pcode)
    for it in items:  # the locations list their functions
        if it["kind"] == "plant" and it.get("location"):
            for li in items:
                if li["kind"] == "location" and li["code"] == it["location"] and it["code"] not in li["functions"]:
                    li["functions"].append(it["code"])
    for it in items:  # a project-specific function named after its object: its label in the person's language
        if it["kind"] == "plant" and it["origin"] == "project" and it.get("object") and it["status"] == "new":
            fl = function_label(it["object"]["name"], lang)
            if fl["translated"]:
                it["label"] = it["label_en"] = fl["label"]
                it["justification"] = it["justification"][:-1] + f" ; libellé dans la langue de l'interface : « {fl['label']} »."
                it["justification_en"] = it["justification_en"][:-1] + f"; label in the interface language: “{fl['label']}”."
    items.sort(key=lambda i: (0 if i["kind"] == "location" else 1, (i.get("object") or i.get("source_object"))["index"]))
    # 3. the electrical and mechanical objects (rules of the organisation, or the default rules for the
    # cables, wires and cable trays): listed with their justification, to be validated by the person
    # (the validated classification is kept, nothing is created in the electrical model)
    fn_by_obj = {i["object"]["index"]: i["code"] for i in items if i["kind"] == "plant" and i.get("object")}
    done = validated_objects(store, project_id, scene["model"]["id"])
    desig_loc = {}

    def loc_by_name(name):
        """The first location designation of the name ("+ARMX/090x1" -> "+ARMX", refined by the location rules of the
        organisation) that is a location of this analysis -- for a wire running between two cabinets: the first one."""
        for mt in DESIG_RE.finditer(name or ""):
            if mt.group(1) != "+":
                continue
            raw = mt.group(1) + mt.group(2)
            if raw not in desig_loc:
                got = None
                for cand in ((classify(raw, rules).get("explicit") or {}).get("+"), raw):
                    cand = aliases["location"].get(cand, cand) if cand else cand
                    if cand and cand in by_code:
                        got = by_code[cand]
                        break
                desig_loc[raw] = got
            if desig_loc[raw]:
                return desig_loc[raw]
        return None
    tag_code = {}
    strip_codes = []  # the terminal strips of the scene (filled once they are known, below)
    cut_memo = {}

    def tag_location(name, own=()):
        """The location code its tag names (first "+" designation, refined by the location rules and the person's
        choices), whether that location exists or not ("" = none): a business object is attached to its location
        by its tag (user rule 2026-11-13). `own`: the object's own codes (a terminal strip's code, a terminal's
        strip): a designation that carries one of them names the location BEFORE it -- "+ARMBGE" for the terminal
        strip BGE is the location +ARM, "+ARMB01-2-90" for a terminal of B01-2 too (user 2026-11-13: "ARM is a
        location and BGE a terminal strip: BGE is a terminal strip of the location ARM")."""
        for mt in DESIG_RE.finditer(name or ""):
            if mt.group(1) != "+":
                continue
            raw = mt.group(1) + mt.group(2)
            # the object's own codes, then every terminal strip of the scene: what precedes a strip name is the
            # location ("+ARMB01-2-90" -> +ARM, never "+ARMB": user 2026-11-13); the earliest one in the designation
            ck = (raw, tuple(own), len(strip_codes))
            if ck not in cut_memo:
                best, up = None, raw.upper()
                for c in list(own) + list(strip_codes):
                    c = (c or "").strip().lstrip("-+=")
                    at = up.find(c.upper(), 2) if len(c) >= 2 else -1
                    if at > 1 and (best is None or at < best):
                        best = at
                # the separators left before the code go too ("+ARM_BGE" -> +ARM, never "+ARM_": user report 2026-11-16)
                cut_memo[ck] = raw[:best].rstrip("_-./ ") if best is not None else raw
            raw = cut_memo[ck]
            if raw not in tag_code:
                ref = (classify(raw, rules).get("explicit") or {}).get("+") or raw
                ref = aliases["location"].get(ref, ref)
                alt = aliases["location"].get(raw, raw)
                got = ref if ref in by_code or alt not in by_code else alt
                known = set(by_code) | set(existing["location"])
                if got not in known:
                    # a designation that does not name a location of the project, but STARTS with one: that location
                    # ("+ARMC-10" -> +ARM when +ARMC does not exist; the longest one: +ARMX before +ARM) -- what follows
                    # the location is the object, never a location of its own (user reports 2026-11-13 / 16)
                    up = raw.upper()
                    pre = max((k for k in known if len(k) >= 2 and up.startswith(k.upper()) and len(up) > len(k)), key=len, default="")
                    if pre:
                        got = pre
                tag_code[raw] = got
            return tag_code[raw]
        return ""
    objects = []
    per_kind = {}  # the window lists at most max_objects objects PER KIND (thousands of wires must not hide the
    # terminal strips: user report 2026-11-12); the tree (warehouse.scene_members) reads them all (None)
    tick(70, "objects")
    n_nodes = max(1, len(nodes))
    for n_i, n in enumerate(nodes):
        if n_i % 500 == 0 and n_i:
            tick(70 + int(22 * n_i / n_nodes), "objects")
        c = cls.get(n["index"])
        o = (c or {}).get("object")
        if not o:
            continue
        if max_objects is not None and per_kind.get(o["kind"], 0) >= max_objects:
            continue
        per_kind[o["kind"]] = per_kind.get(o["kind"], 0) + 1
        fa = func_ancestor(n)
        loc, _how = location_of(n)
        if not loc:  # neither under nor inside a location: the location named in its tag ("FIL_12_+ARMX/…_vers_+ARMY/…")
            loc = loc_by_name(n["name"])
        prev = done.get(str(n["index"]))
        status = "validated" if prev and prev.get("name") == n["name"] and prev.get("domain") == o["domain"] and prev.get("kind") == o["kind"] else "new"
        # its function: the one above it in the 3D tree, else the one read in its Digital Twin property (System rule)
        fn = (fn_by_obj.get(fa, "") if fa is not None else "") or (((c or {}).get("prop_sys") or {}).get("=") or "")
        objects.append(_object_item(n, o, fn, loc["code"] if loc else "", status))
        if o.get("strip"):
            objects[-1]["strip"] = o["strip"]
        # its own code cuts the designation: a terminal strip's, or any code read in a Digital Twin property ("+ARMXR02"
        # with semantique.groupeAssemblage = XR02 is the equipment XR02 in +ARM -- user report 2026-11-14)
        own_code = o.get("code") if o["kind"] == "terminal_strip" or "code_prop" in (o.get("rule") or {}) else ""
        ploc = ((c or {}).get("prop_sys") or {}).get("+")  # its location read in a Digital Twin property: it wins
        if ploc:
            ploc = aliases["location"].get(ploc, ploc)
            objects[-1]["prop_location"] = True
        objects[-1]["tag_location"] = ploc or tag_location(n["name"], [own_code, o.get("strip") or ""])
    tick(93, "strips")
    objects = _grouped_strips(objects, done)
    objects += _deduced_strips(objects, done)
    # the terminal strips known now: the location of every object read again, what precedes a strip name being the
    # location ("+ARMBGE" = the strip BGE in +ARM, "+ARMB" cannot exist -- user 2026-11-13)
    strip_codes[:] = sorted({(o.get("code") or "").strip() for o in objects if o["kind"] == "terminal_strip"}
                            | {(o.get("strip") or "").strip() for o in objects if o["kind"] == "terminal"} - {""}, key=len, reverse=True)
    if strip_codes:
        for o in objects:
            if o.get("deduced") or o.get("prop_location"):
                continue
            o["tag_location"] = tag_location(o["name"], [o.get("code") if o["kind"] == "terminal_strip" or o.get("code_prop") else "",
                                                         o.get("strip") or ""])
        first = {o["index"]: o["tag_location"] for o in objects if not o.get("deduced")}
        for o in objects:
            if o.get("deduced") and o.get("terminals"):
                o["tag_location"] = first.get(o["terminals"][0]["index"], o.get("tag_location", ""))
    for it in items:  # deduced from the vocabulary of a standard: said in the justification
        d = by_norm.get((it.get("object") or it.get("source_object") or {}).get("index"))
        if d:
            it["norm"] = d["norms"]
            it["justification"] = it["justification"].rstrip(".") + f" ; « {d['word']} » : vocabulaire de {d['norms']}."
            it["justification_en"] = it["justification_en"].rstrip(".") + f"; “{d['word']}”: vocabulary of {d['norms']}."
    # the norms check the locations that ARE a 3D object (enclosures...); one read in a property of objects has none
    conformity = SN.check(norms, nodes, objects, [i for i in items if i["kind"] == "location" and i.get("object")], pmap, lang) if norms else None
    # hierarchical location (EtapX Admin rules "Included in" / "Mounted on", and the choices made by hand)
    from . import scene_hierarchy as SH
    hier = SH.compute(nodes, pmap, [i for i in items if i["kind"] == "location"], objects, rules.get("hierarchy"),
                      SH.manual(store, project_id), (SH.stored3d(store, project_id, scene["model"]["id"]).get("mounted") or None),
                      SH.stored3d(store, project_id, scene["model"]["id"]).get("cands") or None)
    hs = hier["settings"]
    for it in items:
        r = hier["contains"].get(it["code"]) if it["kind"] == "location" else None
        if r and r.get("parent"):
            it["parent"], it["parent_via"] = r["parent"], r["via"]
            it["justification"] = it["justification"].rstrip(".") + f" ; incluse dans {r['parent']} ({SH.why(r, hs['contains']['prop'])})."
            it["justification_en"] = it["justification_en"].rstrip(".") + f"; included in {r['parent']} ({SH.why(r, hs['contains']['prop'], 'en')})."
        m = hier["mounted"].get(f"location:{it['code']}") if it["kind"] == "location" else None
        if m and not m.get("unknown"):
            it["mounted_on"], it["mounted_via"] = m["on"], m["via"]
    for o in objects:
        m = hier["mounted"].get(o["key"])
        if m and not m.get("unknown"):
            o["mounted_on"], o["mounted_kind"], o["mounted_via"] = m["on"], m["on_kind"], m["via"]
            o["justification"] = o["justification"].rstrip(".") + f" Monté sur {m['on']} ({SH.why(m, hs['mounted']['prop'])})."
            o["justification_en"] = o["justification_en"].rstrip(".") + f" Mounted on {m['on']} ({SH.why(m, hs['mounted']['prop'], 'en')})."
    return {"scene": {k: v for k, v in scene.items() if k != "objects"}, "items": items,
            "unrecognized": unrecognized[:200], "cables": cables[:200], "threshold": REF_THRESHOLD,
            # electrical / mechanical objects recognised by the rules of the organisation (nothing created for them)
            # electrical / mechanical objects: {key "object:<index>", domain, kind, code, rule, object, function,
            # location, status "new"|"validated", justification, justification_en} (nothing created for them)
            "objects": objects,
            # the standards of the analysis (selected by the person) and the conformity of the model with them:
            # warnings and information only, never blocking (scene_norms.py)
            "norms": {"selected": norms, "catalog": SN.catalog(lang)}, "conformity": conformity,
            "hierarchy": {"contains": hier["contains"], "mounted": hier["mounted"]},
            "kinds": rules.get("kinds", {}),  # the sub-categories of the organisation: {domain: [{id, label}]}
            # Electric > Equipotentials: the potentials of the wires of the model (scene_potentials.py)
            "potentials": _potentials_of(named, cls, rules) if potentials else None,  # (not for the tree: it is slow)
            "rules": {"source": rules.get("source", "default"), "count": rules.get("count", 0),
                      "env_code": (rules.get("env") or {}).get("code", ""), "env_name": (rules.get("env") or {}).get("name", "")},
            "counts": {"objects": len(nodes), "cables": len(cables),
                       "electric": sum(1 for o in objects if o["domain"] == "electric"),
                       "electromech": sum(1 for o in objects if o["domain"] == "electromech"),
                       "mechanic": sum(1 for o in objects if o["domain"] == "mechanic"),
                       "accessory": sum(1 for o in objects if o["domain"] == "accessory"), "functions": sum(1 for i in items if i["kind"] == "plant"),
                       "locations": sum(1 for i in items if i["kind"] == "location"),
                       "reference": sum(1 for i in items if i["origin"] == "reference"),
                       "project": sum(1 for i in items if i["origin"] == "project"),
                       "new": sum(1 for i in items if i["status"] == "new")}}


MAX_OBJECTS = 3000
KIND_TEXT = {  # the kinds of the Electric / Mechanic domains (EtapX Admin), for the justifications
    "equipment": ("équipement", "equipment"), "terminal_strip": ("bornier", "terminal strip"), "terminal": ("borne", "terminal"), "cable": ("câble", "cable"),
    "wire": ("fil", "wire"), "connector": ("connecteur", "connector"), "rail": ("rail", "rail"),
    "mounting_plate": ("plaque de montage", "mounting plate"), "duct": ("chemin de câbles / goulotte", "cable channel"),
    "accessory": ("accessoire", "accessory"), "electromech": ("appareil électromécanique", "electromechanical device")}


def _potentials_of(named: list, cls: dict, rules: dict) -> dict:
    from . import scene_potentials as SP
    classes = []
    for n in named:
        c = cls.get(n["index"]) or {}
        o = c.get("object") or {}
        classes.append({"kind": o.get("kind") or {"location": "location", "plant": "function"}.get(c.get("kind"), ""),
                        "code": o.get("code", "")})
    return SP.compute([n["name"] for n in named], rules.get("potentials"), classes)


def _strip_key(code: str) -> str:
    return re.sub(r"\s+", "", (code or "").lstrip("-")).upper()


def _grouped_strips(objects: list, done: dict) -> list:
    """The objects recognised as the same terminal strip (same code: "B05-0" from semantique.groupeAssemblage on
    each of its pieces) make one item, with its objects (members): one terminal strip proposed, not one per piece."""
    # ... and the cores of a cable (same code: the cable's tag "-W1"): ONE cable of 4 wires, not 4 cables (user report
    # 2026-11-30)
    out, first = [], {}
    for o in objects:
        # ... and the segments of a cable route path (same code "RP3"): one path (user request 2026-12-01)
        gk = "route" if o["kind"] in ROUTE_KINDS else o["kind"]
        key = (gk + ":" + _strip_key(o.get("code") or "")) if gk in ("terminal_strip", "cable", "route") and o.get("code") else ""
        if not key:
            out.append(o)
            continue
        if key not in first:
            first[key] = o
            o["members"] = [{"index": o["index"], "name": o["name"]}]
            out.append(o)
            continue
        g = first[key]
        g["members"].append({"index": o["index"], "name": o["name"]})
        if o["status"] != "validated":
            g["status"] = "new"
    for g in first.values():
        n = len(g["members"])
        if n > 1:
            lst = ", ".join(m["name"] for m in g["members"][:5]) + ("…" if n > 5 else "")
            if g["kind"] in ROUTE_KINDS:
                g["key"] = f"route:{_strip_key(g['code'])}"
                g["justification"] += f" Chemin théorique « {g['code']} » de {n} segments."
                g["justification_en"] += f" Route path “{g['code']}” of {n} segments."
            elif g["kind"] == "cable":
                # its cores: the members but the cable itself (its sheath, named by its tag)
                cores = [m["name"] for m in g["members"] if _strip_key(m["name"]) != _strip_key(g["code"])]
                nc, lc = len(cores), ", ".join(cores[:5]) + ("…" if len(cores) > 5 else "")
                g["key"] = f"cable:{_strip_key(g['code'])}"
                g["justification"] += f" Câble « {g['code']} » de {nc} conducteurs ({lc})."
                g["justification_en"] += f" Cable “{g['code']}” of {nc} cores ({lc})."
            else:
                g["key"] = f"strip:{_strip_key(g['code'])}"
                g["justification"] += f" Bornier « {g['code']} » formé de {n} objets de la maquette ({lst})."
                g["justification_en"] += f" Terminal strip “{g['code']}” made of {n} objects of the model ({lst})."
            prev = done.get(g["key"])
            if prev and prev.get("kind") == g["kind"] and prev.get("code") == g["code"]:
                g["status"] = "validated"
        else:
            del g["members"]
    return out


def _deduced_strips(objects: list, done: dict) -> list:
    """The terminal strips deduced from their terminals ("strip" of a Terminal rule), one per strip, when no
    object of the model is that terminal strip: {key "strip:<code>", kind terminal_strip, code, terminals,
    deduced} -- the first terminal locates it in 3D."""
    have = {_strip_key(o["code"]) for o in objects if o["kind"] == "terminal_strip" and o.get("code")}
    groups = {}
    for o in objects:
        if o["kind"] == "terminal" and o.get("strip") and _strip_key(o["strip"]) not in have:
            groups.setdefault(_strip_key(o["strip"]), []).append(o)
    out = []
    for key, terms in sorted(groups.items()):
        t0, code = terms[0], terms[0]["strip"]
        names = [t["name"] for t in terms]
        lst = ", ".join(names[:5]) + ("…" if len(names) > 5 else "")
        prev = done.get(f"strip:{key}")
        rules = sorted({t["rule"] for t in terms if t.get("rule")})
        out.append({"key": f"strip:{key}", "kind": "terminal_strip", "label": "", "domain": "electric", "code": code,
                    "rule": ", ".join(rules), "via": "deduced", "deduced": True, "index": t0["index"], "name": code,
                    "object": {"index": t0["index"], "name": t0["name"]}, "rec_key": f"strip:{key}",
                    "terminals": [{"index": t["index"], "name": t["name"], "code": t["code"]} for t in terms],
                    "function": t0.get("function", ""), "location": t0.get("location", ""), "tag_location": t0.get("tag_location", ""),
                    "status": "validated" if prev and prev.get("kind") == "terminal_strip" and prev.get("code") == code else "new",
                    "justification": f"Bornier « {code} » déduit de ses {len(terms)} borne(s) ({lst}) : expression « bornier » "
                                     f"de la règle {', '.join(rules)} sur leur tag. Aucun objet de la maquette n'est ce bornier.",
                    "justification_en": f"Terminal strip “{code}” deduced from its {len(terms)} terminal(s) ({lst}): “terminal strip” "
                                        f"expression of the rule {', '.join(rules)} on their tags. No object of the model is this terminal strip."})
    return out


def _object_item(n, o, function, location, status) -> dict:
    """One electrical / mechanical object of the proposal, with the reason of its classification."""
    kfr, ken = KIND_TEXT.get(o["kind"], (o.get("label") or o["kind"], o.get("label") or o["kind"]))
    dfr, den = {"electric": ("électrique", "electrical"), "electromech": ("électromécanique", "electromechanical"), "accessory": ("accessoire", "accessory")}.get(o["domain"], ("mécanique", "mechanical"))
    rl = o.get("rule")
    if rl:
        why = f"règle d'analyse des tags {rule_label(rl)} ({_rule_text(rl)})"
        why_en = f"tag analysis rule {rule_label(rl)} ({_rule_text(rl, 'en')})"
    else:
        m = CABLE_RE.search(_ascii(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n["name"] or "")))
        w = m.group(1) if m else ""
        why = f"mot « {w} » dans le nom (règle par défaut : aucune règle de l'organisation pour ce type)"
        why_en = f"word “{w}” in the name (default rule: no rule of the organisation for this kind)"
    ctx = (f" Composant de la fonction {function}." if function else "") + (f" Dans la localisation {location}." if location else "")
    ctx_en = (f" Component of the function {function}." if function else "") + (f" In the location {location}." if location else "")
    return {"key": f"object:{n['index']}", "kind": o["kind"], "label": o.get("label", ""), "domain": o["domain"], "code": o.get("code") or "",
            "rule": rule_label(rl) if rl else "", "via": o.get("via", ""), "index": n["index"], "name": n["name"],
            # its code is the value of a Digital Twin property (e.g. semantique.groupeAssemblage = "B01-4"), not its tag
            "code_prop": bool(rl and "code_prop" in rl),
            "description": o.get("description") or "",
            "object": {"index": n["index"], "name": n["name"]},
            "function": function, "location": location, "status": status,
            "justification": f"Objet 3D « {n['name']} » : {why}. Objet {dfr} ({kfr}) : ni une fonction ni une localisation, "
                             f"rien n'est créé dans le modèle électrique ; la validation enregistre sa classification.{ctx}",
            "justification_en": f"3D object “{n['name']}”: {why_en}. A {den} object ({ken}): neither a function nor a location, "
                                f"nothing is created in the electrical model; validating records its classification.{ctx_en}"}


def _aliases_key(project_id: str) -> str:
    return f"scene_aliases:{project_id}"


def chosen_codes(store, project_id: str) -> dict:
    """{"location": {proposed code: code chosen}, "plant": {...}}: the codes the person chose instead of the
    proposed ones (identification window, "Associate with…"), applied to the next identifications."""
    try:
        raw = json.loads(store.get_library_meta(_aliases_key(project_id)) or "{}")
    except (ValueError, TypeError):
        raw = {}
    return {k: {a: b for a, b in (raw.get(k) or {}).items() if isinstance(a, str) and isinstance(b, str)} for k in ("location", "plant")}


def _aliased(it: dict, alias_from: str) -> None:
    """An item whose code comes from an earlier choice of the person says so."""
    it["chosen_from"] = alias_from
    it["justification"] += f" Code choisi par l'utilisateur lors d'une identification précédente : {alias_from} → {it['code']}."
    it["justification_en"] += f" Code chosen by the user in an earlier identification: {alias_from} → {it['code']}."


def _objects_key(project_id: str) -> str:
    return f"scene_objects:{project_id}"


def _analysed_key(project_id: str) -> str:
    return f"scene_analysed:{project_id}"


def mark_analysed(store, project_id: str, model_id: str) -> None:
    """The interpretation of the digital mock-up was run (EtapX Model): the conformity report follows it; a reset
    (warehouse.reset_model) clears it -- user request 2026-12-11."""
    import time as _time

    store.set_library_meta(_analysed_key(project_id), json.dumps({"model_id": model_id, "at": _time.time()}))


def analysed(store, project_id: str, model_id: str) -> Optional[dict]:
    """{model_id, at} of the last interpretation of this mock-up since its last reset, or None."""
    try:
        d = json.loads(store.get_library_meta(_analysed_key(project_id)) or "{}")
    except (ValueError, TypeError):
        return None
    return d if d.get("model_id") == model_id else None


def is_reset(store, project_id: str, model_id: str) -> bool:
    """The model was reset (EtapX 3DInsight "Reset") and no object has been validated since: unclassified."""
    if not project_id:
        return False
    try:
        raw = json.loads(store.get_library_meta(_objects_key(project_id)) or "{}")
    except (ValueError, TypeError):
        return False
    return bool(raw.get("reset") and raw.get("model_id") == model_id)


def validated_objects(store, project_id: str, model_id: str) -> dict:
    """{str(object index): {name, domain, kind, code, at}} validated for this 3D model of the project."""
    try:
        raw = json.loads(store.get_library_meta(_objects_key(project_id)) or "{}")
    except (ValueError, TypeError):
        return {}
    return (raw.get("objects") or {}) if raw.get("model_id") == model_id else {}


def _function_item(n, c, code, existing, shown, refs, loc, how, comps, by_object=True) -> dict:
    ranked = sorted(((rid, sc, kw) for rid, (sc, kw) in c["candidates"].items() if rid in refs),
                    key=lambda x: (-x[1], x[0]))[:MAX_CANDIDATES]
    cands = []
    for rid, sc, kw in ranked:
        f = refs[rid]
        if " @ " in kw:
            k, comp = kw.split(" @ ", 1)
            why, why_en = f"composant « {comp} » (mot-clé « {k} »)", f"component “{comp}” (keyword “{k}”)"
        else:
            why, why_en = f"mot-clé « {kw} » dans le nom", f"keyword “{kw}” in the name"
        cands.append({"id": rid, "name": f["name"], "name_en": f["name_en"], "family": f["family"],
                      "score": round(sc, 2), "why": why, "why_en": why_en})
    top = cands[0] if cands else None
    is_ref = bool(top and top["score"] >= REF_THRESHOLD)
    status = ("linked" if by_object and shown.get(("plant", n["index"])) == code
              else "exists" if code in existing["plant"] else "new")
    name = _strip_desig(n["name"]) or n["name"]
    if not by_object:  # a designation "=A1" carried by the name of another object (a cabinet)
        name = (existing["plant"].get(code) or {}).get("label") or code
    obj_fr, obj_en = f"Objet 3D « {n['name']} »", f"3D object “{n['name']}”"
    kw_fr = ", ".join(f"« {k} »" for k in c["keywords"])
    kw_en = ", ".join(f"“{k}”" for k in c["keywords"])
    if how == "designation":
        j = [f"{obj_fr} : désignation explicite {code} dans le nom (ses appareils sont dans cette localisation ; "
             f"l'objet montre la localisation, pas la fonction)"]
        j_en = [f"{obj_en}: explicit designation {code} in the name (its devices are in this location; the object "
                f"shows the location, not the function)"]
    elif c.get("rule"):
        rl = c["rule"]
        j = [f"{obj_fr} : règle d'analyse des tags {rule_label(rl)} ({_rule_text(rl)})"]
        j_en = [f"{obj_en}: tag analysis rule {rule_label(rl)} ({_rule_text(rl, 'en')})"]
    else:
        j = [f"{obj_fr} : mot(s)-clé(s) {kw_fr}" if kw_fr else f"{obj_fr} : désignation explicite {code}"]
        j_en = [f"{obj_en}: keyword(s) {kw_en}" if kw_en else f"{obj_en}: explicit designation {code}"]
    if comps:
        j.append("composants : " + ", ".join(comps[:8]))
        j_en.append("components: " + ", ".join(comps[:8]))
    if is_ref:
        j.append(f"correspond à la fonction de référence « {top['name']} » (confiance {_pct(top['score'])}) : "
                 "reprise telle quelle du catalogue")
        j_en.append(f"matches the reference function “{top['name_en']}” (confidence {_pct(top['score'])}): "
                    "taken as is from the catalogue")
    elif top:
        j.append(f"aucune fonction de référence ne correspond avec certitude (la plus proche : « {top['name']} », "
                 f"{_pct(top['score'])} < {_pct(REF_THRESHOLD)}) : fonction spécifique au projet ; "
                 f"{len(cands)} fonction(s) de référence possible(s) à choisir")
        j_en.append(f"no reference function matches with certainty (closest: “{top['name_en']}”, "
                    f"{_pct(top['score'])} < {_pct(REF_THRESHOLD)}): project-specific function; "
                    f"{len(cands)} possible reference function(s) to choose from")
    else:
        j.append("aucune fonction de référence du catalogue ne correspond : fonction spécifique au projet")
        j_en.append("no reference function of the catalogue matches: project-specific function")
    if loc:
        src = {"parent": "objet parent", "volume": "volume qui le contient", "designation": "même objet"}.get(how, "")
        src_en = {"parent": "parent object", "volume": "enclosing volume", "designation": "same object"}.get(how, "")
        j.append(f"localisation {loc['code']} ({src} « {loc['object']['name']} »)")
        j_en.append(f"location {loc['code']} ({src_en} “{loc['object']['name']}”)")
    ref = refs[top["id"]] if is_ref else None
    return {"key": f"plant:{n['index']}" + ("" if by_object else ":="), "kind": "plant", "code": code,
            "label": ref["name"] if ref else name, "label_en": ref["name_en"] if ref else name,
            "description": ref["description"] if ref else (c.get("description") or ""),  # the rule's Description
            "description_en": ref["description_en"] if ref else (c.get("description") or ""),
            "status": status, "object": {"index": n["index"], "name": n["name"]} if by_object else None,
            "source_object": {"index": n["index"], "name": n["name"]},
            "origin": "reference" if ref else "project", "reference_id": ref["id"] if ref else "",
            "reference": {"id": ref["id"], "name": ref["name"], "name_en": ref["name_en"], "family": ref["family"]} if ref else None,
            "candidates": cands, "location": loc["code"] if loc else "", "components": comps,
            "keywords": c["keywords"], "justification": " ; ".join(j) + ".", "justification_en": "; ".join(j_en) + "."}


def _rule_text(rl: dict, lang: str = "fr") -> str:
    how = {"fr": {"prefix": "commence par", "suffix": "finit par", "contains": "contient", "regex": "expression"},
           "en": {"prefix": "starts with", "suffix": "ends with", "contains": "contains", "regex": "expression"}}[lang]
    ops = {"fr": {"and": "ET", "or": "OU"}, "en": {"and": "AND", "or": "OR"}}[lang]

    def one(c, value=None):
        prop = ""
        if c.get("prop"):
            what = "propriété du jumeau numérique" if lang == "fr" else "Digital Twin property"
            prop = f"{what} {c['prop']}" + (f" = « {value} »" if value not in (None, "") else "") + (" : " if lang == "fr" else ": ")
        return prop + f"{how[c['match']]} « {c['pattern']} »"

    text = "(" * int(rl.get("lp") or 0) + one(rl, rl.get("prop_value")) + ")" * int(rl.get("rp") or 0)
    for c in rl.get("more") or []:
        text += f" {ops[c['op']]} " + "(" * int(c.get("lp") or 0) + one(c) + ")" * int(c.get("rp") or 0)
    if rl.get("strip_value"):
        text += (" ; bornier " if lang == "fr" else "; terminal strip ") + f"« {rl['strip_value']} »"
    if rl.get("code_prop"):  # the code: the value of a property
        what = "code : propriété" if lang == "fr" else "code: property"
        text += f" ; {what} {rl['code_prop']}" + (f" = « {rl['code_value']} »" if rl.get("code_value") else "")
    return text + (f" — {rl['note']}" if rl.get("note") else "")


def rule_label(rl: dict) -> str:
    """"S1", "E2", "M1": the domain letter and the number of the rule in its domain."""
    return DOMAIN_LETTER.get(rl.get("domain") or "system", "S") + str(rl.get("n", ""))


def _proposal(it: dict, scene: dict) -> dict:
    return {"source": "scene3d", "method": "keywords", "model": {"id": scene["model"]["id"], "name": scene["model"]["name"]},
            "object": it.get("source_object") or it.get("object"), "origin": it["origin"],
            "reference_id": it["reference_id"], "threshold": REF_THRESHOLD, "location": it.get("location", ""),
            "components": it.get("components", []), "keywords": it.get("keywords", []),
            "justification": it["justification"], "justification_en": it["justification_en"],
            "candidates": it["candidates"], "date": time.time()}


def apply(store, project_id: str, body: dict) -> dict:
    """body: {keys: [item key] (default: every "new" item), codes?: {key: code} (codes edited by the
    person), lang?: "fr"|"en"...}. The proposal is computed again here (deterministic), so only
    what the rules found can be written. Locations first, then functions.
    Keys "object:<index>" (electrical / mechanical objects) record their classification (validated).
    Returns {created: [codes], updated: [codes], skipped: [codes], validated: [object names]}."""
    from . import warehouse as W

    if isinstance(body.get("hierarchy"), dict):  # "Included in" / "Mounted on" chosen by hand (hierarchical location)
        from . import scene_hierarchy as SH
        SH.save_manual(store, project_id, body["hierarchy"])
    prop = identify(store, project_id, body.get("lang") or "fr")
    scene = W.project_scene(store, project_id)
    keys = body.get("keys")
    if keys is None:
        keys = [i["key"] for i in prop["items"] if i["status"] == "new"]
    if not isinstance(keys, list):
        raise ApiError(E.VALIDATION_ERROR, "keys must be a list of item keys")
    keys = list(keys)
    codes = body.get("codes") or {}
    if not isinstance(codes, dict):
        raise ApiError(E.VALIDATION_ERROR, "codes must be an object {key: code}")
    en = str(body.get("lang") or "fr")[:2] != "fr"
    by_key = {i["key"]: i for i in prop["items"]}
    objs = {o["key"]: o for o in prop.get("objects") or []}
    unknown = [k for k in keys if k not in by_key and k not in objs]
    if unknown:
        raise ApiError(E.NOT_FOUND, f"not in the proposal of the 3D scene: {', '.join(map(str, unknown[:5]))}")
    # electrical / mechanical objects: their classification is recorded (traceable, nothing else written)
    validated = []
    okeys = [k for k in keys if k in objs]
    if okeys:
        mid = prop["scene"]["model"]["id"]
        rec = {"model_id": mid, "objects": dict(validated_objects(store, project_id, mid))}
        for k in okeys:
            o = objs[k]
            for mb in (o.get("members") or [])[1:] if not o.get("deduced") else []:  # the other pieces of a grouped strip
                rec["objects"][str(mb["index"])] = {"name": mb["name"], "domain": o["domain"], "kind": o["kind"], "code": o["code"],
                                                    "rule": o["rule"], "at": time.time()}
            if o.get("members"):
                rec["objects"][o["key"]] = {"name": o["code"], "domain": o["domain"], "kind": o["kind"], "code": o["code"],
                                            "rule": o["rule"], "at": time.time(), "members": [mb["name"] for mb in o["members"]]}
            rec["objects"][o.get("rec_key") or str(o["object"]["index"])] = {
                "name": o["name"] if o.get("deduced") else o["object"]["name"], "domain": o["domain"], "kind": o["kind"],
                "code": o["code"], "rule": o["rule"], "at": time.time(), **({"terminals": [t["name"] for t in o["terminals"]]} if o.get("deduced") else {})}
            validated.append(o["name"] if o.get("deduced") else o["object"]["name"])
        store.set_library_meta(_objects_key(project_id), json.dumps(rec, ensure_ascii=False))
    keys = [k for k in keys if k in by_key]
    for k in list(keys):  # the location of a chosen function comes with it when it is new
        loc = by_key[k].get("location") if by_key[k]["kind"] == "plant" else ""
        lk = next((i["key"] for i in prop["items"] if i["kind"] == "location" and i["code"] == loc and i["status"] == "new"), None)
        if lk and lk not in keys:
            keys.append(lk)
    chosen = [by_key[k] for k in keys]
    proposed_label = {(i["kind"], i["code"]): i["label"] for i in prop["items"]}
    renamed = {}
    aliases = chosen_codes(store, project_id)
    for it in chosen:  # codes edited / chosen by the person ("Associate with…"): same prefix
        new = str(codes.get(it["key"]) or "").strip()
        if new and new != it["code"]:
            sym = "=" if it["kind"] == "plant" else "+"
            new = new if new.startswith(sym) else sym + new.lstrip("=+")
            W._code(new)
            renamed[(it["kind"], it["code"])] = new
            src = it.get("chosen_from") or it["code"]
            if new == src:  # back to the proposed code: the earlier choice is forgotten
                aliases[it["kind"]].pop(src, None)
            else:
                aliases[it["kind"]][src] = new  # remembered for the next identifications
            it["renamed_from"] = it["code"]
            it["code"] = new
            # the label of the chosen function / location: its own (existing, or proposed by its own item), else the code
            ex = store.get_fl_node(project_id, it["kind"], "", new)
            it["label"] = it["label_en"] = (ex or {}).get("label") or proposed_label.get((it["kind"], new)) or new[1:]
    if renamed:
        store.set_library_meta(_aliases_key(project_id), json.dumps(aliases, ensure_ascii=False))
    for it in chosen:
        if it["kind"] == "plant" and ("location", it.get("location")) in renamed:
            it["location"] = renamed[("location", it["location"])]
    created, updated, skipped = [], [], []
    # locations first; an item moved onto another code after the item that proposes that code
    for it in sorted(chosen, key=lambda i: (0 if i["kind"] == "location" else 1, 1 if i.get("renamed_from") else 0)):
        kind, code = it["kind"], it["code"]
        label = it.get("label_en") if en and it.get("label_en") else it["label"]
        desc = it.get("description_en") if en and it.get("description_en") else it.get("description", "")
        fields = {"scene_node": it["object"]["name"] if it.get("object") else ""}
        if kind == "plant":
            fields.update({"origin": it["origin"], "reference_id": it["reference_id"],
                           "proposal_json": json.dumps(_proposal(it, scene), ensure_ascii=False)})
        nd = store.get_fl_node(project_id, kind, "", code)
        if nd is None and (it["status"] == "new" or it.get("renamed_from")):
            if not it.get("renamed_from") and (W._usage(store, project_id, kind, code) or W._folio_use(store, project_id, kind, code)):
                raise ApiError(E.STRUCTURAL_CONFLICT, f"already exists: {code}")
            store.insert_fl_node(project_id, kind, {"plant": "", "code": code, "label": W._text(label, 200),
                                                    "description": W._text(desc), "source": "scene3d", **fields})
            created.append(code)
            continue
        nd = nd or store.insert_fl_node(project_id, kind, {"plant": "", "code": code, "source": "scene3d"})
        upd = {}
        if not nd.get("source"):  # completed from the 3D scene: it now also comes from there
            upd["source"] = "scene3d"
        if not nd.get("scene_node") and fields["scene_node"]:
            upd["scene_node"] = fields["scene_node"]
        if not nd.get("label"):
            upd["label"] = W._text(label, 200)
        if kind == "plant" and not nd.get("proposal_json"):
            upd["proposal_json"] = fields["proposal_json"]
            if not nd.get("origin"):
                upd.update({"origin": fields["origin"], "reference_id": fields["reference_id"]})
        if upd:
            store.update_fl_node(nd["id"], upd)
            updated.append(code)
        else:
            skipped.append(code)
    out = {"created": created, "updated": updated, "skipped": skipped, "validated": validated}
    if scene and scene.get("model"):  # the identified objects and their functions / locations into the model
        from . import model as MD

        try:  # each validated object attached as the interpretation attaches it: its relations in the model (2026-12-11)
            W.refresh_attachments(store, project_id)
        except Exception:  # noqa: BLE001 -- the model then takes the = / + of the codes; "Mettre à jour le modèle" runs it again
            import logging

            logging.getLogger(__name__).exception("attachments of the validated objects of %s failed", project_id)
        upd = MD.after_mockup_change(store, scene["model"]["id"], "identify")
        if upd:
            out["model"] = upd
    return out


def choose_reference(store, project_id: str, code: str, reference_id: str, lang: str = "fr") -> dict:
    """The person picks one of the reference functions of the proposal for a function (or none:
    reference_id "" makes it project-specific again). A reference function is taken as is: its
    name and description replace the label and description."""
    from . import warehouse as W

    nd = store.get_fl_node(project_id, "plant", "", code) or store.insert_fl_node(project_id, "plant", {"plant": "", "code": code})
    prop = json.loads(nd.get("proposal_json") or "{}") if nd.get("proposal_json") else {}
    if reference_id:
        ref = FC.get(reference_id)
        if not ref or ref.get("kind", "reference") != "reference":
            raise ApiError(E.NOT_FOUND, f"no such reference function: {reference_id}")
        en = str(lang or "fr")[:2] != "fr"
        fields = {"origin": "reference", "reference_id": ref["id"],
                  "label": W._text(ref["name_en"] if en else ref["name"], 200),
                  "description": W._text(ref["description_en"] if en else ref["description"])}
    else:
        fields = {"origin": "project", "reference_id": ""}
    if prop:
        prop["chosen"] = {"reference_id": reference_id or "", "date": time.time()}
        fields["proposal_json"] = json.dumps(prop, ensure_ascii=False)
    return store.update_fl_node(nd["id"], fields)


def node_view(nd: Optional[dict]) -> dict:
    """origin / reference / proposal of an fl_nodes record, for the lists (warehouse.list_locations)."""
    if not nd:
        return {"origin": "", "reference_id": "", "reference": None, "proposal": None}
    ref = FC.get(nd.get("reference_id")) if nd.get("reference_id") else None
    try:
        prop = json.loads(nd["proposal_json"]) if nd.get("proposal_json") else None
    except ValueError:
        prop = None
    return {"origin": nd.get("origin") or "", "reference_id": nd.get("reference_id") or "",
            "reference": {"id": ref["id"], "name": ref["name"], "name_en": ref["name_en"], "family": ref["family"]} if ref else None,
            "proposal": prop}


def sync_named(nodes: list, pmap: dict) -> list:
    """The nodes, an unnamed one named by its synchronised data (its tag, else its name -- a wire "From / To"): the
    wires of a SEE GLB have no name, the rules never saw them (user report 2026-11-30)."""
    out = []
    for n in nodes:
        if not n.get("name"):
            p = pmap.get(n["index"]) or {}
            nm = str(p.get("sync.tag") or p.get("sync.name") or "").strip()
            if nm:
                n = {**n, "name": nm}
        out.append(n)
    return out


def model_classes(store, model_id: str, live: bool = False) -> dict:
    """The classes of the objects of a 3D model (EtapX 3DInsight TREE filter) by the rules of the customer
    environment of its project and, for the kinds without rules there, the default ones: {source, env, count,
    covered ["domain:kind" with rules], classes {index: [domain, kind, rule ("E2", "" = default rule), via]}} --
    domain "electric" | "electromech" | "mechanic" | "accessory" only (no System class in the TREE).
    The explorer reads the MODEL (user request 2026-12-05): the classes validated on its objects ("By rules" /
    "Identify"), as validated -- not a live reading of the rules; a model never classified, or reset since, has none
    ("unclassified": true, the viewer adds no default class either). live: what the rules give today, validated or not
    (a preview of the rules)."""
    mdl = store.get_insight_model(model_id)
    rules = project_tag_rules(store, mdl.get("project_id") or "")
    out = {"source": rules["source"], "env": rules.get("env"), "count": rules.get("count", 0),
           "covered": rules.get("covered", []), "kinds": rules.get("kinds", {}), "classes": {}}
    pid = mdl.get("project_id") or ""
    if not live and is_reset(store, pid, model_id):  # reset: no class until "By rules" again ("reset": true)
        return {**out, "reset": True, "unclassified": True}
    done = validated_objects(store, pid, model_id)
    if not done and not live:  # never classified: the explorer reads the model -- nothing applied to it yet
        return {**out, "unclassified": True}
    letter = lambda r: (f"{DOMAIN_LETTER.get(r.get('domain') or 'system', 'S')}{r['n']}" if r and r.get("n") else "")
    pmap = model_props(store, mdl)  # GLB properties (rules on a property)
    named = [n for n in sync_named((mdl.get("summary") or {}).get("nodes") or [], pmap) if n.get("name")]
    names = [n["name"] for n in named]

    def source_of(value: str, own: str) -> str:
        """The object that gave a {location} / {function} value (the TREE tooltip shows where it comes from):
        named so, or carrying it as a designation (+VALUE / =VALUE)."""
        v = (value or "").strip().lower()
        if not v:
            return ""
        for nm in names:
            if nm != own and nm.strip().lower() == v:
                return nm
        bare = v.lstrip("+=")
        for nm in names:
            low = nm.lower()
            if nm != own and (f"+{bare}" in low or f"={bare}" in low):
                return nm
        return ""

    for n, c in zip(named, classify_all(names, rules, [pmap.get(n["index"]) for n in named])):
        o = c.get("object")
        # [domain, kind, rule ("E2"; "" = default rule), via "rule" | "default" (cable names) | "keyword" | "iec",
        #  match, pattern, placeholder value, object that gave the value] -- the last four: the TREE tooltip
        if o:
            rl = o.get("rule") or {}
            val = rl.get("value") or ""
            out["classes"][n["index"]] = [o["domain"], o["kind"], letter(rl), "rule" if rl else "default",
                                          rl.get("match", ""), rl.get("pattern", ""), val, source_of(val, n["name"]) if val else "",
                                          # a terminal: its terminal strip (rule "Terminal strip": tag expression or property)
                                          o.get("strip") or "",
                                          # a core of a cable: its cable (the code of the Cable rule, "-W1") -- the cores of
                                          # one cable shown under it in the TREE (user report 2026-11-30)
                                          # ... and a segment of a route path: its path ("RP3", user request 2026-12-01)
                                          (o.get("code") or "") if o["kind"] == "cable" or o["kind"] in ROUTE_KINDS else ""]
        # no System class (user request 2026-11-05): the TREE shows electrical / mechanical objects; a location or a
        # function (rule, keyword or IEC designation) is not one -- left "unidentified" in the TREE
    # the classes validated on the model, as validated: an object not validated has none; one validated under another
    # class than the rules give today keeps its validated class (its rule details then unknown)
    if live:
        return out
    kept = {}
    for idx, v in done.items():
        if not str(idx).isdigit() or not isinstance(v, dict) or v.get("domain") not in ("electric", "electromech", "mechanic", "accessory"):
            continue
        cur = out["classes"].get(int(idx))
        kept[int(idx)] = cur if cur and cur[:2] == [v["domain"], v["kind"]] else [v["domain"], v["kind"], "", "validated", "", "", "", "", "", ""]
    out["classes"] = kept
    return out
