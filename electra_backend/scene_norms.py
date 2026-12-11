"""Standards for the analysis of a digital twin (EtapX Model, "Identify from the model").

The person selects the standards of their trade when the GLB is analysed (user request 2026-11-12):

    building electrician      IEC 60364, IEC 60898, IEC 61008, NF C 15-100
    panel builder             IEC 61439, IEC 60947, IEC 60445
    industrial automation     IEC 60204-1, IEC 61131, IEC 62061
    electrotechnician         IEC 60034, IEC 60076, IEC 60909
    electrical safety         IEC 61508, IEC 62305, IEC 60079

A standard brings two things, both deterministic (no AI decides):

1. its vocabulary: the words that name a location or a function in its field ("TGBT", "tableau divisionnaire",
   "pupitre", "poste"...) -- the locations and functions are deduced from the standards, not from a property
   of the model;
2. conformity checks on what a 3D model can show: names and designations, the objects found in an enclosure,
   the data carried by the objects (glTF extras), conductor colours when the model gives them. A finding is a
   warning or an information, never a blocking error (user request 2026-11-12). What a model cannot show
   (a calculation, a program, a risk analysis) is said, not guessed.

The checks are EtapX checks inspired by the standards; they do not certify conformity.
"""
import re
import unicodedata
from typing import Optional

TRADES = [
    ("building", {"fr": "Électricien bâtiment", "en": "Building electrician"}),
    ("panel", {"fr": "Câbleur d'armoires électriques", "en": "Control panel wirer"}),
    ("automation", {"fr": "Automaticien industriel", "en": "Industrial automation engineer"}),
    ("electrotech", {"fr": "Électrotechnicien", "en": "Electrotechnician"}),
    ("safety", {"fr": "Ingénieur en sécurité électrique", "en": "Electrical safety engineer"}),
]

# id, code, trade, title fr / en, checks, what the 3D model cannot show (fr / en)
NORMS = [
    ("iec60364", "IEC 60364", "building", "Installations électriques basse tension", "Low-voltage electrical installations",
     ["pe_in_enclosure", "conductor_colours", "rcd_in_board"], "", ""),
    ("iec60898", "IEC 60898", "building", "Disjoncteurs pour installations domestiques", "Circuit-breakers for household installations",
     ["data_breaker"], "", ""),
    ("iec61008", "IEC 61008", "building", "Interrupteurs différentiels", "Residual current circuit-breakers (RCCB)",
     ["data_rcd"], "", ""),
    ("nfc15100", "NF C 15-100", "building", "Installations électriques basse tension (France)", "Low-voltage electrical installations (France)",
     ["pe_in_enclosure", "conductor_colours", "rcd_in_board"], "", ""),
    ("iec61439", "IEC 61439", "panel", "Ensembles d'appareillage basse tension", "Low-voltage switchgear and controlgear assemblies",
     ["pe_in_enclosure", "designation_letter", "terminal_numbering"],
     "Les vérifications de conception (échauffement, tenue au court-circuit, distances) ne se lisent pas dans une maquette 3D.",
     "Design verifications (temperature rise, short-circuit withstand, clearances) cannot be read from a 3D model."),
    ("iec60947", "IEC 60947", "panel", "Appareillage à basse tension", "Low-voltage switchgear and controlgear",
     ["data_switchgear"], "", ""),
    ("iec60445", "IEC 60445", "panel", "Identification des bornes et des conducteurs", "Identification of terminals and conductors",
     ["conductor_colours", "terminal_numbering"], "", ""),
    ("iec60204_1", "IEC 60204-1", "automation", "Équipement électrique des machines", "Electrical equipment of machines",
     ["pe_in_enclosure", "designation_letter", "conductor_colours", "estop_colour", "terminal_numbering"], "", ""),
    ("iec61131", "IEC 61131", "automation", "Automates programmables", "Programmable controllers",
     ["plc_inventory"],
     "La norme porte sur les automates et leur programmation : à vérifier hors de la maquette 3D.",
     "The standard covers the controllers and their programming: to be checked outside the 3D model."),
    ("iec62061", "IEC 62061", "automation", "Sécurité fonctionnelle des machines", "Functional safety of machinery",
     ["safety_level"],
     "Le niveau d'intégrité (SIL) se démontre par une analyse : la maquette ne montre que les données portées par les objets.",
     "The integrity level (SIL) is demonstrated by an analysis: the model only shows the data carried by the objects."),
    ("iec60034", "IEC 60034", "electrotech", "Machines électriques tournantes", "Rotating electrical machines",
     ["data_motor"], "", ""),
    ("iec60076", "IEC 60076", "electrotech", "Transformateurs de puissance", "Power transformers",
     ["data_transformer"], "", ""),
    ("iec60909", "IEC 60909", "electrotech", "Courants de court-circuit", "Short-circuit currents",
     [],
     "Calcul des courants de court-circuit : il se fait sur le réseau (ETAP), pas sur la maquette 3D.",
     "Short-circuit current calculation: done on the network (ETAP), not on the 3D model."),
    ("iec61508", "IEC 61508", "safety", "Sécurité fonctionnelle", "Functional safety",
     ["safety_level"],
     "Le cycle de vie de sécurité et le SIL se démontrent hors de la maquette 3D.",
     "The safety life cycle and the SIL are demonstrated outside the 3D model."),
    ("iec62305", "IEC 62305", "safety", "Protection contre la foudre", "Protection against lightning",
     ["spd_inventory"],
     "L'analyse du risque foudre ne se fait pas sur la maquette : seuls les parafoudres présents sont listés.",
     "The lightning risk analysis is not done on the model: only the surge protective devices present are listed."),
    ("iec60079", "IEC 60079", "safety", "Atmosphères explosives", "Explosive atmospheres",
     ["ex_marking"], "", ""),
]
NORM_BY_ID = {n[0]: n for n in NORMS}

CHECK_TEXT = {
    "pe_in_enclosure": ("Conducteur de protection (PE) dans chaque armoire / tableau", "Protective conductor (PE) in each cabinet / board"),
    "conductor_colours": ("Couleurs des conducteurs (PE vert-jaune, N bleu)", "Conductor colours (PE green-yellow, N blue)"),
    "rcd_in_board": ("Dispositif différentiel dans chaque tableau", "Residual current device in each board"),
    "designation_letter": ("Lettre de la désignation cohérente avec le type d'objet (IEC 81346-2)", "Designation letter consistent with the kind of object (IEC 81346-2)"),
    "terminal_numbering": ("Numérotation des bornes (doublons, trous)", "Terminal numbering (duplicates, gaps)"),
    "estop_colour": ("Arrêt d'urgence rouge sur fond jaune", "Emergency stop red on a yellow background"),
    "data_breaker": ("Disjoncteurs : calibre et courbe renseignés", "Circuit-breakers: rated current and curve given"),
    "data_rcd": ("Différentiels : calibre et sensibilité renseignés", "RCDs: rated current and sensitivity given"),
    "data_switchgear": ("Appareillage : courant assigné renseigné", "Switchgear: rated current given"),
    "data_motor": ("Moteurs : puissance et tension renseignées", "Motors: power and voltage given"),
    "data_transformer": ("Transformateurs : puissance et tensions renseignées", "Transformers: power and voltages given"),
    "safety_level": ("Organes de sécurité : niveau SIL / PL renseigné", "Safety devices: SIL / PL level given"),
    "plc_inventory": ("Automates et modules d'entrées / sorties trouvés", "Controllers and I/O modules found"),
    "spd_inventory": ("Parafoudres trouvés par tableau", "Surge protective devices found by board"),
    "ex_marking": ("Matériel en zone ATEX : marquage Ex renseigné", "Equipment in an ATEX zone: Ex marking given"),
}

# ---- vocabulary of the trades: locations and functions deduced from the standards ---------------------------
# location words (a cabinet, a board, a room of the trade) and function words -> reference functions
VOCAB = {
    "building": {
        "location": r"tableau general|tableau divisionnaire|tableau electrique|tableau de distribution|gaine technique|gtl|"
                    r"local technique|local electrique|logement|appartement|niveau|etage|cellier|garage|tgbt|tgs|td\d*",
        "function": [("ECL", r"eclairage|lighting|luminaire", {"ref.lighting_circuit": .8}),
                     ("PC", r"prises?(?: de courant)?|sockets?|pc ?16", {"ref.socket_circuit": .8}),
                     ("CHF", r"chauffage|radiateur|heating|plancher chauffant", {"ref.heating_thermostat": .7}),
                     ("ECS", r"chauffe[ -]?eau|ballon|ecs|water heater", {"ref.water_heater": .8}),
                     ("IRVE", r"irve|borne de recharge|wallbox|ev charger", {"ref.ev_charging": .85})],
    },
    "panel": {
        "location": r"armoire|coffret|enveloppe|cellule|colonne|baie|pupitre|cabinet|enclosure|switchboard|cubicle",
        "function": [("ARR", r"arrivee|incomer|incoming", {"ref.main_incomer": .8}),
                     ("DEP", r"depart|feeder|outgoing", {"ref.feeder_breaker": .75}),
                     ("JDB", r"jeu de barres|busbar|repartiteur", {"ref.busbar_distribution": .8})],
    },
    "automation": {
        "location": r"armoire de commande|pupitre|boite a boutons|boitier de commande|poste operateur|machine|ilot|cellule robotisee|"
                    r"control panel|operator station|pendant",
        "function": [("CONV", r"convoyeur|conveyor|tapis", {"ref.conveyor_limit": .75}),
                     ("AU", r"arret d.urgence|emergency stop|e-stop|au\d*", {"ref.emergency_stop": .85}),
                     ("IHM", r"ihm|hmi|ecran operateur|operator panel", {"ref.hmi": .85}),
                     ("IO", r"entrees? sorties?|i/o|remote io|e/s deportees?", {"ref.remote_io": .75})],
    },
    "electrotech": {
        "location": r"poste de transformation|poste hta|poste|salle electrique|salle des machines|local hta|sous-station|substation",
        "function": [("TR", r"transformateur|transformer|trafo", {"ref.lv_transformer": .85}),
                     ("MOT", r"moteur|motor", {"ref.dol_starter": .6}),
                     ("VAR", r"variateur|drive|vfd", {"ref.vfd_drive": .8}),
                     ("GE", r"groupe electrogene|generator|genset", {"ref.generator_ats": .8})],
    },
    "safety": {
        "location": r"zone atex|zone ex|zone 0|zone 1|zone 2|zone 20|zone 21|zone 22",
        "function": [("PF", r"parafoudre|spd|surge", {"ref.surge_protection": .85}),
                     ("AU", r"arret d.urgence|emergency stop|e-stop", {"ref.emergency_stop": .85}),
                     ("PAR", r"paratonnerre|lightning rod|descente de terre", {"ref.equipotential_bonding": .6})],
    },
}


def _ascii(s: str) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[_\-./]+", " ", s)


def catalog(lang: str = "fr") -> dict:
    """The trades and their standards, for the selection: {trades: [{id, name, norms: [{id, code, title, checks, out_of_model}]}]}."""
    en = lang != "fr"
    return {"trades": [{"id": t, "name": names["en" if en else "fr"],
                        "norms": [{"id": n[0], "code": n[1], "title": n[4] if en else n[3],
                                   "checks": [CHECK_TEXT[c][1 if en else 0] for c in n[5]], "out_of_model": n[7] if en else n[6]}
                                  for n in NORMS if n[2] == t]} for t, names in TRADES]}


def clean(norms) -> list:
    """The known standard ids, in the catalog order."""
    want = {str(x) for x in (norms or []) if isinstance(x, (str, int))}
    return [n[0] for n in NORMS if n[0] in want]


# ---- deduction of locations / functions from the vocabulary of the selected standards ----------------------
def vocabulary(norms: list) -> dict:
    """{location: [(regex, code)], function: [(mnemonic, regex, candidates, code)]} of the trades of the standards."""
    out = {"location": [], "function": []}
    for t in dict.fromkeys(NORM_BY_ID[n][2] for n in norms if n in NORM_BY_ID):
        v = VOCAB.get(t) or {}
        codes = ", ".join(NORM_BY_ID[n][1] for n in norms if NORM_BY_ID.get(n, ("",) * 3)[2] == t)
        if v.get("location"):
            out["location"].append((re.compile(r"(?<![a-z0-9])(" + v["location"] + r")(?![a-z0-9])"), codes))
        for m, rx, cands in v.get("function") or []:
            out["function"].append((m, re.compile(r"(?<![a-z0-9])(" + rx + r")(?![a-z0-9])"), cands, codes))
    return out


def deduce(name: str, voc: dict) -> Optional[dict]:
    """The reading of an unrecognised name by the vocabulary of the standards: {kind "location"|"plant", word,
    norms, mnemonic, candidates} or None."""
    text = _ascii(name)
    for rx, codes in voc.get("location") or []:
        m = rx.search(text)
        if m:
            return {"kind": "location", "word": m.group(1), "norms": codes}
    for mn, rx, cands, codes in voc.get("function") or []:
        m = rx.search(text)
        if m:
            return {"kind": "plant", "word": m.group(1), "norms": codes, "mnemonic": mn,
                    "candidates": {ref: (score, m.group(1)) for ref, score in cands.items()}}
    return None


# ---- conformity --------------------------------------------------------------------------------------------
TYPE_WORDS = [  # the kind of an object by the words of its name / properties (first match wins)
    ("rcd", r"differentiel|ddr|rccb|rcbo|rcd|residual current|id \d+ ?ma|30 ?ma"),
    ("spd", r"parafoudre|spd|surge"),
    ("estop", r"arret d.urgence|coup de poing|emergency stop|e stop|estop"),
    ("safety_relay", r"relais de securite|module de securite|safety relay|safety module|barriere immaterielle|light curtain|interverrouillage|interlock"),
    ("breaker", r"disjoncteur|breaker|mcb|mccb|acb"),
    ("fuse", r"fusible|fuse"),
    ("switch", r"sectionneur|interrupteur sectionneur|isolator|disconnector|switch disconnector"),
    ("contactor", r"contacteur|contactor"),
    ("plc", r"automate|plc|api|cpu|controleur programmable"),
    ("io", r"module (?:d.)?entrees?|module (?:de )?sorties?|carte e s|i o module|remote io"),
    ("relay", r"relais|relay"),
    ("motor", r"moteur|motor"),
    ("transformer", r"transformateur|transformer|trafo"),
    ("lamp", r"voyant|lampe|indicator|pilot light"),
    ("button", r"bouton|poussoir|push ?button|selecteur|selector"),
    ("sensor", r"capteur|detecteur|sensor|sonde|probe"),
    ("pe", r"(?<![a-z0-9])(pe|pen|terre|earth|ground|malt|barre de terre|earth bar)(?![a-z0-9])"),
]
_TYPE_RX = [(k, re.compile(r"(?<![a-z0-9])(" + rx + r")(?![a-z0-9])")) for k, rx in TYPE_WORDS]
# IEC 81346-2 letter codes expected for the kinds of objects (2009 edition and its usual practice)
LETTER = {"terminal_strip": "X", "terminal": "X", "connector": "X", "cable": "W", "wire": "W",
          "breaker": "Q", "switch": "Q", "contactor": "Q", "rcd": "Q", "fuse": "F", "spd": "F", "relay": "K", "plc": "K",
          "io": "K", "safety_relay": "K", "motor": "M", "transformer": "T", "lamp": "P", "button": "S", "estop": "S", "sensor": "B"}
KIND_FR = {"terminal_strip": "bornier", "terminal": "borne", "connector": "connecteur", "cable": "câble", "wire": "fil",
           "breaker": "disjoncteur", "switch": "sectionneur", "contactor": "contacteur", "rcd": "différentiel", "fuse": "fusible",
           "spd": "parafoudre", "relay": "relais", "plc": "automate", "io": "module d'entrées / sorties", "safety_relay": "relais de sécurité",
           "motor": "moteur", "transformer": "transformateur", "lamp": "voyant", "button": "bouton", "estop": "arrêt d'urgence", "sensor": "capteur"}
ENCLOSURE_RX = re.compile(r"(?<![a-z0-9])(armoire|coffret|tableau|tgbt|tgs|td\d*|cabinet|enclosure|switchboard|board|panel|cellule|pupitre|baie)(?![a-z0-9])")
COLOUR_KEY = re.compile(r"couleur|colou?r|farbe", re.I)
GREEN_YELLOW = re.compile(r"vert[ -]?jaune|green[ -]?yellow|gn ?ye|ye ?gn|vj|gnge|grun ?gelb")
BLUE = re.compile(r"(?<![a-z])(bleu|blue|bu|bl|blau)(?![a-z])")
RED = re.compile(r"(?<![a-z])(rouge|red|rd|rot)(?![a-z])")
DATA = {  # property names (keys) or values that carry a datum
    "rated_current": re.compile(r"(?<![a-z])(calibre|courant assigne|courant nominal|rated current|in|ir|ie|amperage)(?![a-z])|(?<![a-z0-9])\d+(?:[.,]\d+)? ?a(?![a-z])"),
    # "courbe C", "curve D", "type B", "C16" (a curve letter B / C / D then the rating; "-K3" is a designation, not a curve)
    "curve": re.compile(r"courbe|curve|(?<![a-z])type [bcdk](?![a-z])|(?<![a-z0-9])[bcd] ?\d{1,3} ?a?(?![a-z0-9])"),
    "sensitivity": re.compile(r"sensibilit|i ?delta|idn|(?<![a-z0-9])\d+ ?ma(?![a-z])"),
    "power": re.compile(r"puissance|power|(?<![a-z0-9])\d+(?:[.,]\d+)? ?(kw|kva|w|mva)(?![a-z])"),
    "voltage": re.compile(r"tension|voltage|(?<![a-z0-9])\d+(?:[.,]\d+)? ?(v|kv)(?![a-z])"),
    "safety_level": re.compile(r"(?<![a-z])(sil ?[1-4]|pl ?[a-e]|sil|performance level|niveau de performance)(?![a-z0-9])"),
    "ex": re.compile(r"(?<![a-z])(ex ?(d|e|i|ia|ib|n|p|t)|atex|ii ?[123] ?[gd])(?![a-z])"),
    "zone": re.compile(r"(?<![a-z])zone ?(0|1|2|20|21|22)(?![0-9])"),
}


def _text(name: str, props: Optional[dict]) -> str:
    return _ascii(" ".join([name or ""] + [f"{k} {v}" for k, v in (props or {}).items()]))


def obj_type(name: str, props: Optional[dict]) -> str:
    t = _text(name, props)
    for k, rx in _TYPE_RX:
        if rx.search(t):
            return k
    return ""


def _colour(name: str, props: Optional[dict]) -> str:
    """The colour of a conductor: from a property "couleur" / "color" / "colour", else from its name ("" unknown)."""
    for k, v in (props or {}).items():
        if COLOUR_KEY.search(k):
            return _ascii(v)
    t = _ascii(name)
    return t if (GREEN_YELLOW.search(t) or BLUE.search(t) or RED.search(t)) else ""


def _product_letter(name: str) -> str:
    m = re.search(r"(?:^|[=+][A-Za-z0-9_.]*|\s)-([A-Za-z])[A-Za-z]*\d", name or "")
    return m.group(1).upper() if m else ""


def check(selected: list, nodes: list, objects: list, locations: list, props: dict, lang: str = "fr") -> dict:
    """Conformity of a digital twin with the selected standards: {norms, findings [{check, title, norms, severity
    "warning"|"info", object {index, name} | None, location, message, message_en}], counts {warning, info},
    out_of_model [{code, message}]} -- warnings only, never blocking."""
    norms = [NORM_BY_ID[n] for n in selected if n in NORM_BY_ID]
    by_check = {}
    for n in norms:
        for c in n[5]:
            by_check.setdefault(c, []).append(n[1])
    by_idx = {n["index"]: n for n in nodes}
    findings = []

    def add(chk, sev, obj, loc, fr, en):
        findings.append({"check": chk, "title": CHECK_TEXT[chk][0], "title_en": CHECK_TEXT[chk][1], "norms": by_check[chk],
                         "severity": sev, "object": obj, "location": loc or "", "message": fr, "message_en": en})

    named = [n for n in nodes if n.get("name")]
    types = {n["index"]: obj_type(n["name"], props.get(n["index"])) for n in named}
    obj_of = {o["index"]: o for o in objects if not o.get("deduced")}
    loc_of_obj = {o["index"]: o.get("location") or "" for o in objects if not o.get("deduced")}

    # the objects of each location: the object items (their location) + the named nodes below / inside it
    def members(loc):
        out = set()
        for idx in [x["index"] for x in loc.get("objects") or [loc["object"]]]:
            stack = list((by_idx.get(idx) or {}).get("children") or [])
            while stack:
                k = stack.pop()
                out.add(k)
                stack.extend((by_idx.get(k) or {}).get("children") or [])
        out |= {i for i, l in loc_of_obj.items() if l == loc["code"]}
        return out

    enclosures = [l for l in locations if ENCLOSURE_RX.search(_ascii(f"{l.get('label', '')} {l['object']['name']} {l['code']}"))]

    if "pe_in_enclosure" in by_check:
        for l in enclosures:
            m = members(l)
            if m and not any(types.get(k) == "pe" for k in m):
                add("pe_in_enclosure", "warning", l["object"], l["code"],
                    f"{l['code']} : aucune borne ou barre de terre (PE) trouvée dans cette armoire / ce tableau.",
                    f"{l['code']}: no earth terminal or bar (PE) found in this cabinet / board.")
    if "rcd_in_board" in by_check:
        for l in enclosures:
            m = members(l)
            if m and not any(types.get(k) == "rcd" for k in m):
                add("rcd_in_board", "warning", l["object"], l["code"],
                    f"{l['code']} : aucun dispositif différentiel (DDR / interrupteur différentiel) trouvé.",
                    f"{l['code']}: no residual current device found.")
    if "conductor_colours" in by_check:
        wires = [o for o in objects if o["kind"] in ("wire", "cable") and not o.get("deduced")]
        known = 0
        for o in wires:
            nm, pr = o["name"], props.get(o["index"])
            col = _colour(nm, pr)
            if not col:
                continue
            known += 1
            t = _ascii(nm)
            is_pe = bool(re.search(r"(?<![a-z0-9])(pe|terre|earth)(?![a-z0-9])", t))
            is_n = bool(re.search(r"(?<![a-z0-9])(n|neutre|neutral)(?![a-z0-9])", t))
            gy = bool(GREEN_YELLOW.search(col))
            if is_pe and not gy:
                add("conductor_colours", "warning", {"index": o["index"], "name": nm}, o.get("location"),
                    f"{nm} : conducteur de protection de couleur « {col} » (vert-jaune attendu).",
                    f"{nm}: protective conductor coloured “{col}” (green-yellow expected).")
            elif gy and not is_pe:
                add("conductor_colours", "warning", {"index": o["index"], "name": nm}, o.get("location"),
                    f"{nm} : vert-jaune réservé au conducteur de protection (PE).",
                    f"{nm}: green-yellow is reserved for the protective conductor (PE).")
            elif is_n and not BLUE.search(col):
                add("conductor_colours", "warning", {"index": o["index"], "name": nm}, o.get("location"),
                    f"{nm} : neutre de couleur « {col} » (bleu attendu).", f"{nm}: neutral coloured “{col}” (blue expected).")
        if wires and not known:
            add("conductor_colours", "info", None, "",
                f"Aucune couleur de conducteur dans la maquette ({len(wires)} fil(s) / câble(s)) : couleurs non vérifiées.",
                f"No conductor colour in the model ({len(wires)} wire(s) / cable(s)): colours not checked.")
    if "designation_letter" in by_check:
        for n in named:  # the objects recognised by the rules, and the devices named by their kind ("-K3 Disjoncteur")
            o = obj_of.get(n["index"])
            kind = o["kind"] if o and o["kind"] in LETTER else types.get(n["index"], "")
            want, got = LETTER.get(kind, ""), _product_letter(n["name"])
            if want and got and got != want:
                kt = KIND_FR.get(kind, kind)
                add("designation_letter", "warning", {"index": n["index"], "name": n["name"]}, loc_of_obj.get(n["index"]),
                    f"{n['name']} : désignation en « -{got}… » pour un objet de type {kt} (« -{want}… » attendu selon l'IEC 81346-2).",
                    f"{n['name']}: designation “-{got}…” for an object of kind {kind.replace('_', ' ')} (“-{want}…” expected per IEC 81346-2).")
    if "terminal_numbering" in by_check:
        strips = {}
        for o in objects:
            if o["kind"] == "terminal" and o.get("strip"):
                m = re.search(r"[:\-](\d+)(?:__\d+)?\s*$", o["name"])
                if m:
                    strips.setdefault(o["strip"], []).append((int(m.group(1)), o))
        for st, terms in sorted(strips.items()):
            nums = [n for n, _ in terms]
            dup = sorted({n for n in nums if nums.count(n) > 1})
            if dup:
                add("terminal_numbering", "warning", None, "", f"Bornier {st} : borne(s) en double {', '.join(map(str, dup))}.",
                    f"Terminal strip {st}: duplicate terminal(s) {', '.join(map(str, dup))}.")
            gaps = [n for n in range(min(nums), max(nums) + 1) if n not in nums] if nums else []
            if gaps:
                add("terminal_numbering", "info", None, "",
                    f"Bornier {st} : numéros absents {', '.join(map(str, gaps[:20]))}{'…' if len(gaps) > 20 else ''} (bornes non modélisées ?).",
                    f"Terminal strip {st}: missing numbers {', '.join(map(str, gaps[:20]))}{'…' if len(gaps) > 20 else ''} (terminals not modelled?).")
    if "estop_colour" in by_check:
        for n in named:
            if types[n["index"]] != "estop":
                continue
            col = _colour(n["name"], props.get(n["index"]))
            if col and not RED.search(col):
                add("estop_colour", "warning", {"index": n["index"], "name": n["name"]}, loc_of_obj.get(n["index"]),
                    f"{n['name']} : arrêt d'urgence de couleur « {col} » (rouge sur fond jaune attendu).",
                    f"{n['name']}: emergency stop coloured “{col}” (red on a yellow background expected).")
    datum = {"data_breaker": (("breaker",), ("rated_current", "curve")), "data_rcd": (("rcd",), ("rated_current", "sensitivity")),
             "data_switchgear": (("breaker", "switch", "contactor"), ("rated_current",)), "data_motor": (("motor",), ("power", "voltage")),
             "data_transformer": (("transformer",), ("power", "voltage")), "safety_level": (("estop", "safety_relay"), ("safety_level",))}
    names_fr = {"rated_current": "calibre / courant assigné", "curve": "courbe", "sensitivity": "sensibilité",
                "power": "puissance", "voltage": "tension", "safety_level": "niveau SIL / PL"}
    names_en = {"rated_current": "rated current", "curve": "curve", "sensitivity": "sensitivity",
                "power": "power", "voltage": "voltage", "safety_level": "SIL / PL level"}
    for chk, (kinds, data) in datum.items():
        if chk not in by_check:
            continue
        for n in named:
            if types[n["index"]] not in kinds:
                continue
            t = _text(n["name"], props.get(n["index"]))
            miss = [d for d in data if not DATA[d].search(t)]
            if miss:
                add(chk, "warning", {"index": n["index"], "name": n["name"]}, loc_of_obj.get(n["index"]),
                    f"{n['name']} : {', '.join(names_fr[d] for d in miss)} non renseigné(s) dans la maquette.",
                    f"{n['name']}: {', '.join(names_en[d] for d in miss)} not given in the model.")
    if "plc_inventory" in by_check:
        plc = [n["name"] for n in named if types[n["index"]] == "plc"]
        io = [n["name"] for n in named if types[n["index"]] == "io"]
        add("plc_inventory", "info", None, "", f"{len(plc)} automate(s), {len(io)} module(s) d'entrées / sorties trouvés"
            + (f" : {', '.join((plc + io)[:6])}" if plc or io else "") + ".",
            f"{len(plc)} controller(s), {len(io)} I/O module(s) found" + (f": {', '.join((plc + io)[:6])}" if plc or io else "") + ".")
    if "spd_inventory" in by_check:
        for l in enclosures:
            spd = [by_idx[k]["name"] for k in members(l) if types.get(k) == "spd" and k in by_idx]
            add("spd_inventory", "info", l["object"], l["code"],
                f"{l['code']} : " + (f"{len(spd)} parafoudre(s) ({', '.join(spd[:4])})." if spd else "aucun parafoudre."),
                f"{l['code']}: " + (f"{len(spd)} surge protective device(s) ({', '.join(spd[:4])})." if spd else "no surge protective device."))
    if "ex_marking" in by_check:
        zoned = 0
        for n in named:
            t = _text(n["name"], props.get(n["index"]))
            if not DATA["zone"].search(t):
                continue
            zoned += 1
            if types[n["index"]] not in ("", "pe") and not DATA["ex"].search(t):
                add("ex_marking", "warning", {"index": n["index"], "name": n["name"]}, loc_of_obj.get(n["index"]),
                    f"{n['name']} : en zone ATEX sans marquage Ex renseigné.", f"{n['name']}: in an ATEX zone with no Ex marking given.")
        if not zoned:
            add("ex_marking", "info", None, "", "Aucune zone ATEX renseignée dans la maquette.", "No ATEX zone given in the model.")
    order = {"warning": 0, "info": 1}
    findings.sort(key=lambda f: (order[f["severity"]], f["check"]))
    return {"norms": [{"id": n[0], "code": n[1], "title": n[3], "title_en": n[4], "trade": n[2]} for n in norms],
            "findings": findings[:1000],
            "counts": {"warning": sum(1 for f in findings if f["severity"] == "warning"),
                       "info": sum(1 for f in findings if f["severity"] == "info")},
            "checks": [{"id": c, "title": CHECK_TEXT[c][0], "title_en": CHECK_TEXT[c][1], "norms": by_check[c]} for c in by_check],
            "out_of_model": [{"code": n[1], "message": n[6], "message_en": n[7]} for n in norms if n[6]]}
