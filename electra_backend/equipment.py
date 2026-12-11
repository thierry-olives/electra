"""EtapX Catalog — equipment catalog (the domain model's "Part": a manufacturer component).

- CLASSES: the equipment classes (breakers, contactors, relays, drives, power supplies,
  terminals, cables, sensors, enclosures...) with their IEC 81346-2 letter (indicative) and
  the characteristics of each class (key, labels, type, unit, allowed values);
- parts: one row per manufacturer reference, unique per (manufacturer, reference), with free
  characteristics (class ones, imported ETIM features EFxxxxxx, anything else);
- imports, from files the user downloads from manufacturers / distributors with his own
  account (no scraping, nothing fetched from the internet here):
    * CSV / Excel (.xlsx) with a column mapping (guessed from the headers, editable);
    * BMEcat XML (1.2 ARTICLE and 2005 PRODUCT), with ETIM / ECLASS features;
    * ETIM xChange JSON (read tolerantly: products with ManufacturerProductNumber...);
  every import can be previewed first (dry run) and upserts by manufacturer + reference;
- labels: a code -> label dictionary (e.g. ETIM feature / class / value codes exported to CSV
  from the ETIM model, which is free under ODC-BY) to show readable names for imported codes;
- part_fields(): what select_component() writes on a schematic element.
"""

from __future__ import annotations

import csv
import io
import json
import re
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile

from . import errors as E
from .errors import ApiError

MAX_IMPORT_BYTES = 100 * 1024 * 1024
MAX_IMPORT_ROWS = 200000


def _c(key, fr, en, typ="num", unit="", values=None):
    d = {"key": key, "fr": fr, "en": en, "type": typ, "unit": unit}
    if values:
        d["values"] = list(values)
    return d


UE = _c("ue", "Tension assignée d'emploi Ue", "Rated operational voltage Ue", unit="V")
POLES = _c("poles", "Pôles", "Poles", "enum", values=["1P", "1P+N", "2P", "3P", "3P+N", "4P"])
COIL = _c("coil_voltage", "Tension de bobine", "Coil voltage", "text")
MOUNT = _c("mounting", "Montage", "Mounting", "enum", values=["rail DIN", "platine", "porte / façade", "socle", "autre"])
WIDTH_MOD = _c("width_modules", "Largeur (modules 17,5 mm)", "Width (17.5 mm modules)")
IP = _c("ip", "Indice de protection IP", "IP rating", "text")

CLASSES = [
    {"id": "breaker", "iec": "Q", "fr": "Disjoncteur", "en": "Circuit breaker", "chars": [
        _c("in", "Courant assigné In", "Rated current In", unit="A"), POLES,
        _c("curve", "Courbe de déclenchement", "Tripping curve", "enum", values=["B", "C", "D", "K", "Z", "MA"]),
        _c("icu", "Pouvoir de coupure Icu", "Breaking capacity Icu", unit="kA"), UE, WIDTH_MOD,
        _c("standard", "Norme", "Standard", "text")]},
    {"id": "motor_breaker", "iec": "Q", "fr": "Disjoncteur moteur", "en": "Motor circuit breaker", "chars": [
        _c("setting_min", "Réglage thermique mini", "Thermal setting min", unit="A"),
        _c("setting_max", "Réglage thermique maxi", "Thermal setting max", unit="A"),
        _c("power_kw", "Puissance moteur (AC-3, 400 V)", "Motor power (AC-3, 400 V)", unit="kW"),
        _c("icu", "Pouvoir de coupure Icu", "Breaking capacity Icu", unit="kA"), UE]},
    {"id": "rcd", "iec": "F", "fr": "Différentiel (interrupteur / disjoncteur)", "en": "Residual current device", "chars": [
        _c("in", "Courant assigné In", "Rated current In", unit="A"), POLES,
        _c("idn", "Sensibilité IΔn", "Sensitivity IΔn", "enum", "mA", values=["10", "30", "100", "300", "500", "1000"]),
        _c("rcd_type", "Type", "Type", "enum", values=["AC", "A", "A-SI", "F", "B", "B+"]),
        _c("with_breaker", "Avec protection magnéto-thermique", "With overcurrent protection", "bool"), UE]},
    {"id": "switch_disconnector", "iec": "Q", "fr": "Interrupteur-sectionneur", "en": "Switch-disconnector", "chars": [
        _c("in", "Courant assigné", "Rated current", unit="A"), POLES,
        _c("category", "Catégorie d'emploi", "Utilisation category", "text"), UE, MOUNT]},
    {"id": "fuse", "iec": "F", "fr": "Fusible / porte-fusible", "en": "Fuse / fuse holder", "chars": [
        _c("in", "Calibre", "Rating", unit="A"),
        _c("size", "Taille", "Size", "enum", values=["8.5x31.5", "10x38", "14x51", "22x58", "NH000", "NH00", "NH1", "NH2", "NH3"]),
        _c("fuse_class", "Classe", "Class", "enum", values=["gG", "aM", "gR", "aR", "gPV"]), UE]},
    {"id": "contactor", "iec": "Q", "fr": "Contacteur", "en": "Contactor", "chars": [
        _c("ie_ac3", "Courant d'emploi AC-3", "Operational current AC-3", unit="A"),
        _c("power_kw", "Puissance AC-3 (400 V)", "AC-3 power (400 V)", unit="kW"),
        _c("poles", "Pôles principaux", "Main poles", "enum", values=["2", "3", "4"]), COIL,
        _c("coil_type", "Type de bobine", "Coil type", "enum", values=["AC", "DC", "AC/DC"]),
        _c("aux", "Contacts auxiliaires", "Auxiliary contacts", "text")]},
    {"id": "relay", "iec": "K", "fr": "Relais / relais auxiliaire", "en": "Relay", "chars": [
        COIL, _c("contacts", "Contacts", "Contacts", "text"),
        _c("contact_rating", "Pouvoir de coupure du contact", "Contact rating", unit="A"), MOUNT]},
    {"id": "timer_relay", "iec": "K", "fr": "Relais temporisé", "en": "Timer relay", "chars": [
        _c("function", "Fonction", "Function", "enum", values=["travail", "repos", "clignotant", "multifonction"]),
        _c("time_range", "Plage de temporisation", "Time range", "text"), COIL, _c("contacts", "Contacts", "Contacts", "text")]},
    {"id": "overload_relay", "iec": "F", "fr": "Relais thermique", "en": "Overload relay", "chars": [
        _c("setting_min", "Réglage mini", "Setting min", unit="A"), _c("setting_max", "Réglage maxi", "Setting max", unit="A"),
        _c("trip_class", "Classe de déclenchement", "Trip class", "enum", values=["10A", "10", "20", "30"])]},
    {"id": "drive", "iec": "T", "fr": "Variateur de vitesse", "en": "Variable speed drive", "chars": [
        _c("power_kw", "Puissance moteur", "Motor power", unit="kW"), _c("input_voltage", "Tension d'alimentation", "Supply voltage", "text"),
        _c("phases", "Phases d'entrée", "Input phases", "enum", values=["1", "3"]),
        _c("output_current", "Courant de sortie", "Output current", unit="A"), _c("fieldbus", "Communication", "Communication", "text")]},
    {"id": "soft_starter", "iec": "Q", "fr": "Démarreur progressif", "en": "Soft starter", "chars": [
        _c("power_kw", "Puissance moteur", "Motor power", unit="kW"), _c("ie", "Courant assigné", "Rated current", unit="A"), UE]},
    {"id": "power_supply", "iec": "T", "fr": "Alimentation", "en": "Power supply", "chars": [
        _c("output_voltage", "Tension de sortie", "Output voltage", unit="V"), _c("output_current", "Courant de sortie", "Output current", unit="A"),
        _c("power_w", "Puissance", "Power", unit="W"), _c("input_voltage", "Tension d'entrée", "Input voltage", "text"), MOUNT]},
    {"id": "transformer", "iec": "T", "fr": "Transformateur", "en": "Transformer", "chars": [
        _c("power_va", "Puissance", "Power", unit="VA"), _c("primary", "Tension primaire", "Primary voltage", "text"),
        _c("secondary", "Tension secondaire", "Secondary voltage", "text"),
        _c("phases", "Phases", "Phases", "enum", values=["1", "3"])]},
    {"id": "plc", "iec": "K", "fr": "Automate / module d'E/S", "en": "PLC / I/O module", "chars": [
        _c("module", "Type de module", "Module type", "enum", values=["CPU", "DI", "DO", "AI", "AO", "mixte", "communication", "alimentation"]),
        _c("channels", "Nombre de voies", "Channels"), _c("voltage", "Tension", "Voltage", "text"),
        _c("fieldbus", "Communication", "Communication", "text")]},
    {"id": "control_unit", "iec": "S", "fr": "Bouton, commutateur, arrêt d'urgence", "en": "Push button, selector, emergency stop", "chars": [
        _c("operator", "Organe de commande", "Operator", "enum", values=["bouton affleurant", "bouton saillant", "coup de poing", "commutateur", "clé", "arrêt d'urgence"]),
        _c("diameter", "Diamètre de perçage", "Mounting hole", unit="mm"), _c("color", "Couleur", "Colour", "text"),
        _c("contacts", "Contacts", "Contacts", "text")]},
    {"id": "pilot_light", "iec": "P", "fr": "Voyant", "en": "Pilot light", "chars": [
        _c("color", "Couleur", "Colour", "text"), _c("voltage", "Tension", "Voltage", "text"), _c("diameter", "Diamètre", "Diameter", unit="mm")]},
    {"id": "meter", "iec": "P", "fr": "Compteur / centrale de mesure", "en": "Energy meter / power meter", "chars": [
        _c("phases", "Phases", "Phases", "enum", values=["1", "3"]), _c("connection", "Raccordement", "Connection", "enum", values=["direct", "TC"]),
        _c("in", "Courant maxi (direct)", "Max current (direct)", unit="A"), _c("accuracy", "Classe de précision", "Accuracy class", "text"),
        _c("fieldbus", "Communication", "Communication", "text")]},
    {"id": "surge_protector", "iec": "F", "fr": "Parafoudre", "en": "Surge protective device", "chars": [
        _c("spd_type", "Type", "Type", "enum", values=["1", "1+2", "2", "3"]), _c("uc", "Tension Uc", "Voltage Uc", unit="V"),
        _c("imax", "Courant Imax", "Current Imax", unit="kA"), _c("up", "Niveau de protection Up", "Protection level Up", unit="kV"), POLES]},
    {"id": "terminal", "iec": "X", "fr": "Borne", "en": "Terminal block", "chars": [
        _c("section", "Section maxi", "Max cross-section", unit="mm²"),
        _c("terminal_type", "Type", "Type", "enum", values=["passage", "terre", "fusible", "sectionnable", "étages", "neutre"]),
        _c("connection", "Raccordement", "Connection", "enum", values=["vis", "ressort", "push-in", "autre"]),
        _c("width", "Largeur", "Width", unit="mm"), _c("current", "Courant assigné", "Rated current", unit="A")]},
    {"id": "socket", "iec": "X", "fr": "Prise / connecteur", "en": "Socket / connector", "chars": [
        _c("in", "Courant assigné", "Rated current", unit="A"), _c("poles_text", "Pôles", "Poles", "text"), IP]},
    {"id": "cable", "iec": "W", "fr": "Câble", "en": "Cable", "chars": [
        _c("cores", "Conducteurs", "Cores"), _c("section", "Section", "Cross-section", unit="mm²"),
        _c("cable_type", "Type", "Type", "text"), _c("voltage", "Tension assignée", "Rated voltage", "text"),
        _c("shielded", "Blindé", "Shielded", "bool")]},
    {"id": "motor", "iec": "M", "fr": "Moteur", "en": "Motor", "chars": [
        _c("power_kw", "Puissance", "Power", unit="kW"), _c("voltage", "Tension", "Voltage", "text"),
        _c("speed", "Vitesse", "Speed", unit="tr/min"), _c("in", "Courant nominal", "Rated current", unit="A"), IP,
        _c("frame", "Hauteur d'axe", "Frame size", "text")]},
    {"id": "sensor", "iec": "B", "fr": "Capteur / détecteur", "en": "Sensor", "chars": [
        _c("principle", "Principe", "Principle", "enum", values=["inductif", "capacitif", "photoélectrique", "ultrason", "pression", "température", "niveau", "fin de course", "autre"]),
        _c("range", "Portée / plage", "Range", "text"), _c("output", "Sortie", "Output", "enum", values=["PNP", "NPN", "contact", "4-20 mA", "0-10 V", "IO-Link"]),
        _c("supply", "Alimentation", "Supply", "text")]},
    {"id": "enclosure", "iec": "U", "fr": "Coffret / armoire", "en": "Enclosure / cabinet", "chars": [
        _c("height", "Hauteur", "Height", unit="mm"), _c("width", "Largeur", "Width", unit="mm"), _c("depth", "Profondeur", "Depth", unit="mm"),
        _c("material", "Matière", "Material", "text"), IP]},
    {"id": "other", "iec": "", "fr": "Autre équipement", "en": "Other equipment", "chars": []},
]
CLASS_BY_ID = {c["id"]: c for c in CLASSES}

# keywords (fr / en / de) -> proposed class, for imported products without a known class
_GUESS = [
    ("sensor", r"pr[ée]+ss?ostat|pressure switch|druckschalter|thermostat|hygrostat"),
    ("rcd", r"diff[ée]rentiel|residual current|\brcd\b|\brcbo\b|\brccb\b|fehlerstrom|\bfi[- ]schutz"),
    ("motor_breaker", r"disjoncteur[- ]moteur|motor (circuit[- ])?breaker|motor protection circuit|motorschutzschalter|\bgv2|\bgv3"),
    ("overload_relay", r"relais thermique|overload relay|thermal overload|motorschutzrelais|überlastrelais"),
    ("breaker", r"disjoncteur|disjuntor|circuit[- ]breaker|\bmcb\b|\bmccb\b|leitungsschutzschalter|leistungsschalter"),
    ("fuse", r"fusible|porte[- ]fusi|sectionneur[- ]fusi|\bfuse\b|sicherung"),
    ("switch_disconnector", r"interrupteur[- ]sectionneur|switch[- ]disconnector|isolator|lasttrennschalter|hauptschalter"),
    ("meter", r"compteur|centrale de mesure|energy meter|power meter|zähler"),
    ("contactor", r"contacteur|contactor|contator|schütz|schuetz|\blc1[ -]?d|\bbobine\b"),
    ("relay", r"blocs? de s[ée]curit[ée]|module de surveillance|safety (relay|module)|sicherheitsrelais|\bxps\b"),
    ("timer_relay", r"temporis|timer relay|time relay|zeitrelais"),
    ("relay", r"\brelais\b|\brelay\b"),
    ("drive", r"variateur|frequency (inverter|converter)|variable speed|\bvfd\b|frequenzumrichter|\bdrive\b|inversor|frequency drives?|\batv\d|\bcfw\d"),
    ("soft_starter", r"d[ée]marreur progressif|soft[- ]?start(er)?|sanftanlauf|\bssw\d"),
    ("power_supply", r"alimentation|power supply|stromversorgung|netzteil|\bfonte\b|fuente"),
    ("transformer", r"transformateur|transformer|transformator"),
    ("plc", r"automate|\bplc\b|\bcpu\b|module d'?e/?s|i/o module|steuerung|\bsps\b|\bwago 750|\b750[- ]\d{3}"),
    ("control_unit", r"bouton|poussoir|commutateur|arr[êe]t d'urgence|push[- ]?button|selector switch|emergency stop|drucktaster|not-?halt"),
    ("pilot_light", r"voyant|lampe|verrine|pilot light|indicator light|signal tower|leuchtmelder"),
    ("surge_protector", r"parafoudre|surge protect|\bspd\b|überspannung"),
    ("terminal", r"\bborne|terminal block|reihenklemme|durchgangsklemme"),
    ("socket", r"\bprise\b|socket|connecteur|steckdose"),
    ("cable", r"c[âa]ble|\bcable\b|leitung|kabel"),
    ("motor", r"\bmoteur\b|\bmotor\b"),
    ("sensor", r"capteur|d[ée]tecteur|sensor|fin de course|limit switch|näherungsschalter"),
    ("enclosure", r"coffret|armoire|enclosure|cabinet|schaltschrank|gehäuse"),
]
_GUESS = [(k, re.compile(p, re.I)) for k, p in _GUESS]


def guess_class(text: str) -> str:
    for key, rx in _GUESS:
        if rx.search(text or ""):
            return key
    return "other"


def _bad(msg):
    raise ApiError(E.VALIDATION_ERROR, msg)


FIELDS = {"manufacturer": 120, "reference": 120, "designation": 300, "description": 4000, "class_id": 40, "etim_class": 20,
          "eclass": 40, "ean": 20, "supplier": 120, "supplier_reference": 120, "datasheet_url": 1000, "lifecycle": 20,
          "symbol": 400,  # symbol: QElectroTech collection path of the article's symbol (.elmt)
          "attribution": 300}  # where the data comes from, as its licence asks (e.g. CC-BY: credit the authors)


def _norm_key(manufacturer, reference):
    ref = re.sub(r"\s+", " ", (reference or "").strip().lower())
    return (manufacturer or "").strip().lower() + "|" + ref


def clean_part(data: dict, partial=False) -> dict:
    if not isinstance(data, dict):
        _bad("object expected")
    data = {k: v for k, v in data.items() if not str(k).startswith("_")}  # import flags (_class_guessed)
    unknown = [k for k in data if k not in FIELDS and k != "chars"]
    if unknown:
        _bad(f"unknown field(s): {unknown}")
    out = {}
    for k, mx in FIELDS.items():
        if k in data:
            v = "" if data[k] is None else str(data[k]).strip()
            if len(v) > mx:
                _bad(f"{k}: {mx} caractères au plus")
            out[k] = v
    if "class_id" in out and out["class_id"] and out["class_id"] not in CLASS_BY_ID:
        _bad(f"class_id: one of {list(CLASS_BY_ID)}")
    if "lifecycle" in out and out["lifecycle"] not in ("", "active", "obsolete"):
        _bad("lifecycle: active | obsolete")
    if "datasheet_url" in out and out["datasheet_url"] and not re.match(r"^(https?://|/|\./|[\w.-]+\.(pdf|PDF)$)", out["datasheet_url"]):
        _bad("datasheet_url: http(s) URL expected")
    if "chars" in data:
        ch = data["chars"]
        if not isinstance(ch, dict) or len(ch) > 300:
            _bad("chars: object (300 entries max)")
        clean = {}
        for k, v in ch.items():
            k = str(k).strip()[:80]
            if not k:
                continue
            if isinstance(v, dict):  # {value, unit}
                val, unit = v.get("value"), v.get("unit", "")
            else:
                val, unit = v, ""
            if val is None or (isinstance(val, str) and not val.strip()):
                continue
            if isinstance(val, bool):
                val = "oui" if val else "non"
            clean[k] = {"value": str(val).strip()[:300], "unit": str(unit or "").strip()[:20]}
        out["chars"] = clean
    if not partial:
        if not out.get("manufacturer") or not out.get("reference"):
            _bad("manufacturer and reference required")
        out.setdefault("class_id", "other")
        out.setdefault("lifecycle", "active")
    return out


# ---- storage --------------------------------------------------------------------------------
def _row(r) -> dict:
    d = json.loads(r["data_json"])
    d.update({"id": r["id"], "created_at": r["created_at"], "updated_at": r["updated_at"], "source": r["source"]})
    c = CLASS_BY_ID.get(d.get("class_id") or "other") or CLASS_BY_ID["other"]
    d["iec_class"] = c["iec"]
    return d


def _search_text(d) -> str:
    chars = " ".join(f"{k} {v.get('value', '')}" for k, v in (d.get("chars") or {}).items())
    return " ".join(str(d.get(k) or "") for k in ("manufacturer", "reference", "designation", "description", "ean",
                                                   "supplier_reference", "etim_class", "eclass")).lower() + " " + chars.lower()


def create(store, data: dict, source="manual") -> dict:
    d = clean_part(data)
    key = _norm_key(d["manufacturer"], d["reference"])
    now = time.time()
    with store._lock:
        if store.conn.execute("SELECT 1 FROM parts WHERE key=?", (key,)).fetchone():
            _bad(f"{d['manufacturer']} {d['reference']} existe déjà dans le catalogue")
        pid = f"part_{uuid.uuid4().hex[:12]}"
        store.conn.execute("INSERT INTO parts(id, key, class_id, manufacturer, data_json, search, source, created_at, updated_at) "
                           "VALUES (?,?,?,?,?,?,?,?,?)",
                           (pid, key, d["class_id"], d["manufacturer"], json.dumps(d), _search_text(d), source, now, now))
        store.conn.commit()
        return get(store, pid)


def get(store, part_id: str) -> dict:
    with store._lock:
        r = store.conn.execute("SELECT * FROM parts WHERE id=?", (part_id,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"no such part: {part_id}")
    return _row(r)


def update(store, part_id: str, data: dict) -> dict:
    patch = clean_part(data, partial=True)
    with store._lock:
        cur = get(store, part_id)
        d = {k: cur.get(k) for k in list(FIELDS) + ["chars"] if k in cur}
        d.update(patch)
        if not d.get("manufacturer") or not d.get("reference"):
            _bad("manufacturer and reference required")
        key = _norm_key(d["manufacturer"], d["reference"])
        other = store.conn.execute("SELECT id FROM parts WHERE key=? AND id<>?", (key, part_id)).fetchone()
        if other:
            _bad(f"{d['manufacturer']} {d['reference']} existe déjà dans le catalogue")
        store.conn.execute("UPDATE parts SET key=?, class_id=?, manufacturer=?, data_json=?, search=?, updated_at=? WHERE id=?",
                           (key, d.get("class_id") or "other", d["manufacturer"], json.dumps(d), _search_text(d), time.time(), part_id))
        store.conn.commit()
    return get(store, part_id)


def delete(store, part_id: str) -> None:
    with store._lock:
        if store.conn.execute("DELETE FROM parts WHERE id=?", (part_id,)).rowcount == 0:
            raise ApiError(E.NOT_FOUND, f"no such part: {part_id}")
        from . import annotations as A

        A.delete_for_object(store.conn, "part", part_id)  # its annotations go with it
        store.conn.commit()


def search(store, q="", class_id="", manufacturer="", limit=100, offset=0) -> dict:
    where, args = [], []
    for word in (q or "").lower().split()[:8]:
        where.append("search LIKE ?")
        args.append(f"%{word}%")
    if class_id:
        where.append("class_id=?")
        args.append(class_id)
    if manufacturer:
        where.append("manufacturer=?")
        args.append(manufacturer)
    w = (" WHERE " + " AND ".join(where)) if where else ""
    limit = max(1, min(int(limit or 100), 500))
    offset = max(0, int(offset or 0))
    with store._lock:
        total = store.conn.execute(f"SELECT COUNT(*) FROM parts{w}", args).fetchone()[0]
        rows = store.conn.execute(f"SELECT * FROM parts{w} ORDER BY manufacturer COLLATE NOCASE, key LIMIT ? OFFSET ?",
                                  args + [limit, offset]).fetchall()
        # facets (over the text search only, so the class / manufacturer lists keep their other entries)
        tw = [x for x in where if x.startswith("search")]
        ta = args[:len(tw)]
        tws = (" WHERE " + " AND ".join(tw)) if tw else ""
        classes = {r[0]: r[1] for r in store.conn.execute(f"SELECT class_id, COUNT(*) FROM parts{tws} GROUP BY class_id", ta)}
        mans = [{"name": r[0], "count": r[1]} for r in store.conn.execute(
            f"SELECT manufacturer, COUNT(*) FROM parts{tws} GROUP BY manufacturer ORDER BY manufacturer COLLATE NOCASE", ta)]
        all_total = store.conn.execute("SELECT COUNT(*) FROM parts").fetchone()[0]
    return {"parts": [_row(r) for r in rows], "total": total, "all": all_total, "classes": classes, "manufacturers": mans}


def labels(store, codes) -> dict:
    codes = [c for c in codes if c][:2000]
    if not codes:
        return {}
    out = {}
    with store._lock:
        for i in range(0, len(codes), 500):
            chunk = codes[i:i + 500]
            for r in store.conn.execute(f"SELECT code, label FROM part_labels WHERE code IN ({','.join('?' * len(chunk))})", chunk):
                out[r[0]] = r[1]
    return out


def import_labels(store, data: bytes) -> int:
    """CSV (or TSV / ;) with two columns: code, label -- e.g. ETIM EF / EC / EV codes and their names."""
    rows = _read_csv(data)
    n = 0
    with store._lock:
        for row in rows[1:] if rows and not re.match(r"^E[CFGUV]\d{6}$", (rows[0][0] if rows[0] else "").strip()) else rows:
            if len(row) < 2:
                continue
            code, label = row[0].strip(), row[1].strip()
            if not code or not label:
                continue
            store.conn.execute("INSERT INTO part_labels(code, label) VALUES (?, ?) ON CONFLICT(code) DO UPDATE SET label=excluded.label",
                               (code[:40], label[:300]))
            n += 1
        store.conn.commit()
    return n


# ---- file readers ---------------------------------------------------------------------------
def _decode(data: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _read_csv(data: bytes) -> list:
    text = _decode(data)
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
    except csv.Error:
        dialect = csv.excel
        dialect.delimiter = ";" if sample.count(";") > sample.count(",") else ","
    return [r for r in csv.reader(io.StringIO(text), dialect) if any(c.strip() for c in r)]


def _read_xlsx(data: bytes, sheet: str = "") -> tuple:
    """Rows of one sheet of an .xlsx -> (rows, sheet names, sheet read). Without a sheet name,
    the sheet with the most rows (a "Notes" or cover tab first in the workbook is skipped)."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        _bad("fichier Excel illisible (.xlsx attendu)")
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    targets = {r.get("Id"): r.get("Target") for r in rels}
    sheets = [(s.get("name"), targets.get(s.get(f"{{{ns['r']}}}id"))) for s in wb.find("m:sheets", ns)]
    if not sheets:
        _bad("classeur sans feuille")
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{ns['m']}}}t")))
    def read(target):
        target = (target or "").lstrip("/")
        return _sheet_rows(z.read(target if target.startswith("xl/") else f"xl/{target}"), shared, ns)

    if sheet:
        name, target = next(((n, t) for n, t in sheets if n == sheet), (None, None))
        if name is None:
            _bad(f"feuille inconnue : {sheet}")
        return read(target), [n for n, _ in sheets], name
    best = max(((read(t), n) for n, t in sheets), key=lambda x: len(x[0]))
    return best[0], [n for n, _ in sheets], best[1]


def _sheet_rows(xml: bytes, shared: list, ns: dict) -> list:
    rows = []
    for row in ET.fromstring(xml).iter(f"{{{ns['m']}}}row"):
        cells = {}
        for c in row.findall("m:c", ns):
            ref = c.get("r") or ""
            col = 0
            for ch in re.match(r"[A-Z]*", ref).group(0):
                col = col * 26 + (ord(ch) - 64)
            col = max(col - 1, len(cells))
            t, v = c.get("t"), c.find("m:v", ns)
            if t == "s" and v is not None:
                val = shared[int(v.text)] if v.text and int(v.text) < len(shared) else ""
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{{{ns['m']}}}t"))
            else:
                val = v.text if v is not None and v.text is not None else ""
                if re.match(r"^-?\d+\.0$", val):
                    val = val[:-2]
            cells[col] = val
        if cells:
            out = [""] * (max(cells) + 1)
            for k, v in cells.items():
                out[k] = v
            if any(x.strip() for x in out):
                rows.append(out)
        if len(rows) > MAX_IMPORT_ROWS:
            break
    return rows


# column headers -> fields (guessed mapping, editable in the import dialog)
_HEADER_GUESS = [
    ("manufacturer", r"^(fabricant|constructeur|marque|manufacturer|brand|hersteller|manufacturer[ _]?name)$"),
    ("reference", r"^(r[ée]f[ée]rence( fabricant| commerciale| produit)?|r[ée]f\.?|code article|manufacturer[ _]?(pid|reference|part ?number|product ?number)|part ?number|article ?number|order ?number|artikelnummer|bestellnummer|ref)$"),
    ("designation", r"^(d[ée]signation|libell[ée]( court)?|description courte|short description|description[ _]short|name|product name|kurztext|bezeichnung)$"),
    ("description", r"^(description( longue)?|long description|description[ _]long|langtext|beschreibung)$"),
    ("ean", r"^(ean|gtin|ean13|code ean|ean code)$"),
    ("supplier", r"^(fournisseur|distributeur|supplier|lieferant)$"),
    ("supplier_reference", r"^(r[ée]f[ée]rence fournisseur|supplier[ _]?(pid|reference)|code fournisseur)$"),
    ("class_id", r"^(classe|cat[ée]gorie|famille|class|category|type)$"),
    ("etim_class", r"^(classe etim|etim[ _]?class|etim class code|etim)$"),
    ("eclass", r"^(eclass|ecl@ss|eclass code)$"),
    ("datasheet_url", r"^(fiche technique|datasheet|data ?sheet|url|lien|link|pdf)$"),
]
_HEADER_GUESS = [(f, re.compile(p, re.I)) for f, p in _HEADER_GUESS]


def guess_mapping(headers: list) -> dict:
    mapping, used = {}, set()
    for i, h in enumerate(headers):
        hn = re.sub(r"\s+", " ", (h or "").strip())
        for field, rx in _HEADER_GUESS:
            if field not in used and rx.match(hn):
                mapping[str(i)] = field
                used.add(field)
                break
        else:
            if hn:
                mapping[str(i)] = f"char:{hn[:60]}"
    return mapping


def _class_of(value: str) -> str:
    v = (value or "").strip()
    if not v:
        return ""
    if v in CLASS_BY_ID:
        return v
    for c in CLASSES:
        if v.lower() in (c["fr"].lower(), c["en"].lower()):
            return c["id"]
    return guess_class(v)


def _from_table(rows: list, mapping: dict, header_row=True) -> tuple:
    if not rows:
        return [], []
    headers = rows[0] if header_row else [f"Col {i + 1}" for i in range(len(rows[0]))]
    mapping = mapping or guess_mapping(headers)
    items = []
    for row in rows[1:] if header_row else rows:
        d = {"chars": {}}
        for col, field in mapping.items():
            try:
                v = row[int(col)].strip()
            except (IndexError, ValueError):
                continue
            if not v or not field:
                continue
            if field.startswith("char:"):
                m = re.match(r"^(.*?)\s*\(([^()]{1,12})\)\s*$", field[5:])  # "Courant (A)" -> unit A
                d["chars"][(m.group(1) if m else field[5:]).strip()] = {"value": v, "unit": m.group(2) if m else ""}
            elif field == "class_id":
                d["class_id"] = _class_of(v)
            elif field in FIELDS:
                d[field] = v
        if not d.get("class_id") or d["class_id"] == "other":
            g = guess_class(f"{d.get('designation', '')} {d.get('description', '')}")
            if g != "other" or not d.get("class_id"):
                d["class_id"], d["_class_guessed"] = g, True
        if d.get("reference") or d.get("manufacturer"):
            items.append(d)
    return items, headers


def _strip_ns(root):
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.split("}", 1)[1]
    return root


def _txt(el, *paths):
    for p in paths:
        x = el.find(p)
        if x is not None and (x.text or "").strip():
            return x.text.strip()
    return ""


def _from_bmecat(data: bytes) -> list:
    if re.search(rb"<!(DOCTYPE|ENTITY)[^>]*(ENTITY|SYSTEM|PUBLIC)", data[:200000], re.I) or b"<!ENTITY" in data[:200000]:
        _bad("BMEcat : les déclarations d'entités XML ne sont pas acceptées")
    try:
        root = _strip_ns(ET.fromstring(data))
    except ET.ParseError as exc:
        _bad(f"BMEcat : XML illisible ({exc})")
    if root.tag != "BMECAT":
        _bad("BMEcat : élément racine BMECAT attendu")
    header_supplier = _txt(root, "HEADER/SUPPLIER/SUPPLIER_NAME", "HEADER/SUPPLIER_NAME")
    items = []
    for prod in list(root.iter("PRODUCT")) + list(root.iter("ARTICLE")):
        det = prod.find("PRODUCT_DETAILS")
        if det is None:
            det = prod.find("ARTICLE_DETAILS")
        if det is None:
            det = prod
        d = {"manufacturer": _txt(det, "MANUFACTURER_NAME") or header_supplier,
             "reference": _txt(det, "MANUFACTURER_PID", "MANUFACTURER_AID") or _txt(prod, "SUPPLIER_PID", "SUPPLIER_AID"),
             "designation": _txt(det, "DESCRIPTION_SHORT"), "description": _txt(det, "DESCRIPTION_LONG"),
             "supplier_reference": _txt(prod, "SUPPLIER_PID", "SUPPLIER_AID"),
             "supplier": header_supplier, "chars": {}}
        for ip in det.findall("INTERNATIONAL_PID"):
            if (ip.text or "").strip() and (ip.get("type") or "gtin").lower() in ("gtin", "ean", "gtin13"):
                d["ean"] = ip.text.strip()
                break
        if not d.get("ean"):
            d["ean"] = _txt(det, "EAN")
        for feats in list(prod.findall("PRODUCT_FEATURES")) + list(prod.findall("ARTICLE_FEATURES")):
            system = _txt(feats, "REFERENCE_FEATURE_SYSTEM_NAME").upper()
            group = _txt(feats, "REFERENCE_FEATURE_GROUP_ID")
            if group and "ETIM" in system:
                d["etim_class"] = group
            elif group and ("ECLASS" in system or "ECL@SS" in system):
                d["eclass"] = group
            for f in feats.findall("FEATURE"):
                name = _txt(f, "FNAME")
                vals = [v.text.strip() for v in f.findall("FVALUE") if (v.text or "").strip()]
                if name and vals:
                    d["chars"][name] = {"value": " – ".join(vals) if len(vals) == 2 and system.startswith("ETIM") and _num(vals[0]) and _num(vals[1]) else ", ".join(vals),
                                        "unit": _txt(f, "FUNIT")}
        for mime in prod.iter("MIME"):
            if _txt(mime, "MIME_PURPOSE").lower() in ("data_sheet", "datasheet") and not d.get("datasheet_url"):
                src = _txt(mime, "MIME_SOURCE")
                if src.lower().startswith(("http://", "https://")):
                    d["datasheet_url"] = src
        d["class_id"], d["_class_guessed"] = guess_class(f"{d['designation']} {d['description']}"), True
        if d["reference"]:
            items.append(d)
        if len(items) > MAX_IMPORT_ROWS:
            break
    return items


def _num(v):
    try:
        float(str(v).replace(",", "."))
        return True
    except ValueError:
        return False


def _from_etim_json(data: bytes) -> list:
    """ETIM xChange (JSON): products are read wherever they sit, by their well-known keys
    (ManufacturerProductNumber / ManufacturerIdNumber..., ProductDescriptions, EtimClassification
    with EtimFeatures). Tolerant on purpose: to be checked against real supplier files."""
    try:
        doc = json.loads(_decode(data))
    except ValueError as exc:
        _bad(f"JSON illisible ({exc})")
    items = []

    def first(o, *keys):
        for k in keys:
            v = o.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
        return ""

    def walk(o, supplier):
        if isinstance(o, dict):
            supplier = first(o, "SupplierName") or supplier
            ident = o.get("ProductIdentification") if isinstance(o.get("ProductIdentification"), dict) else o
            ref = first(ident, "ManufacturerProductNumber", "ManufacturerProductId")
            if ref:
                d = {"reference": ref, "manufacturer": first(ident, "ManufacturerName", "BrandName") or supplier,
                     "supplier": supplier, "chars": {}}
                gt = ident.get("ProductGtin")
                if isinstance(gt, list) and gt:
                    d["ean"] = str(gt[0])
                elif isinstance(gt, str):
                    d["ean"] = gt
                det = o.get("ProductDetails") if isinstance(o.get("ProductDetails"), dict) else {}
                descs = det.get("ProductDescriptions") or o.get("ProductDescriptions") or []
                if isinstance(descs, list) and descs:
                    pick = next((x for x in descs if isinstance(x, dict) and str(x.get("DescriptionLanguage", "")).lower().startswith("fr")), None) \
                        or next((x for x in descs if isinstance(x, dict)), {})
                    d["designation"] = first(pick, "MinimalProductDescription", "UniqueMainProductDescription", "ProductDescription")
                    d["description"] = first(pick, "FullProductDescription", "UniqueMainProductDescription")
                for cl in o.get("EtimClassification") or []:
                    if not isinstance(cl, dict):
                        continue
                    if cl.get("EtimClassCode"):
                        d["etim_class"] = str(cl["EtimClassCode"])
                    for f in cl.get("EtimFeatures") or []:
                        if not isinstance(f, dict) or not f.get("EtimFeatureCode"):
                            continue
                        val = ""
                        for k in ("EtimValueCode", "EtimValueNumeric", "EtimValueLogical", "EtimValueDetails"):
                            if f.get(k) not in (None, ""):
                                val = f[k]
                                break
                        if f.get("EtimValueRangeLower") is not None or f.get("EtimValueRangeUpper") is not None:
                            val = f"{f.get('EtimValueRangeLower', '')} – {f.get('EtimValueRangeUpper', '')}"
                        if isinstance(val, bool):
                            val = "oui" if val else "non"
                        if val != "":
                            d["chars"][str(f["EtimFeatureCode"])] = {"value": str(val), "unit": str(f.get("EtimUnitCode") or "")}
                attach = o.get("ProductAttachments") or []
                for a in attach if isinstance(attach, list) else []:
                    if isinstance(a, dict) and str(a.get("AttachmentType", "")).upper() in ("ATX001", "DATASHEET") and \
                            str(a.get("AttachmentUri", "")).lower().startswith("http"):
                        d["datasheet_url"] = a["AttachmentUri"]
                        break
                d["class_id"], d["_class_guessed"] = guess_class(f"{d.get('designation', '')} {d.get('description', '')}"), True
                items.append(d)
                return
            for v in o.values():
                walk(v, supplier)
        elif isinstance(o, list):
            for v in o:
                walk(v, supplier)
                if len(items) > MAX_IMPORT_ROWS:
                    return

    walk(doc, "")
    return items


def detect_format(name: str, data: bytes) -> str:
    n = (name or "").lower()
    head = data[:4096].lstrip()
    if data[:2] == b"PK" or n.endswith((".xlsx", ".xlsm")):
        return "xlsx"
    if head.startswith(b"<") or n.endswith(".xml"):
        return "bmecat"
    if head[:1] in (b"{", b"[") or n.endswith(".json"):
        return "etim-json"
    return "csv"


def read_file(name: str, data: bytes, fmt: str = "auto", mapping=None, sheet: str = "") -> dict:
    if not data:
        _bad("fichier vide")
    if len(data) > MAX_IMPORT_BYTES:
        _bad(f"fichier > {MAX_IMPORT_BYTES // (1024 * 1024)} Mo")
    fmt = detect_format(name, data) if fmt in ("", "auto", None) else fmt
    headers, sheets = None, None
    if fmt == "csv":
        items, headers = _from_table(_read_csv(data), mapping)
    elif fmt == "xlsx":
        rows, sheets, sheet = _read_xlsx(data, sheet)
        items, headers = _from_table(rows, mapping)
    elif fmt == "bmecat":
        items = _from_bmecat(data)
    elif fmt == "etim-json":
        items = _from_etim_json(data)
    else:
        _bad("format: auto | csv | xlsx | bmecat | etim-json")
    return {"format": fmt, "items": items, "headers": headers, "sheets": sheets, "sheet": sheet if fmt == "xlsx" else None,
            "mapping": (mapping or guess_mapping(headers)) if headers is not None else None}


def import_items(store, items: list, source: str, dry_run: bool = True) -> dict:
    """Upsert by (manufacturer, reference): new references are created, known ones updated
    (fields present in the file replace the stored ones, characteristics are merged)."""
    created = updated = 0
    errors = []
    now = time.time()
    seen = set()
    with store._lock:
        for i, raw in enumerate(items):
            try:
                d = clean_part(raw)
            except ApiError as exc:
                if len(errors) < 50:
                    errors.append({"row": i + 1, "message": exc.message})
                continue
            key = _norm_key(d["manufacturer"], d["reference"])
            if key in seen:
                continue
            seen.add(key)
            row = store.conn.execute("SELECT * FROM parts WHERE key=?", (key,)).fetchone()
            if row is None:
                created += 1
                if not dry_run:
                    store.conn.execute("INSERT INTO parts(id, key, class_id, manufacturer, data_json, search, source, created_at, updated_at) "
                                       "VALUES (?,?,?,?,?,?,?,?,?)",
                                       (f"part_{uuid.uuid4().hex[:12]}", key, d["class_id"], d["manufacturer"], json.dumps(d),
                                        _search_text(d), source, now, now))
            else:
                updated += 1
                if not dry_run:
                    cur = json.loads(row["data_json"])
                    chars = dict(cur.get("chars") or {})
                    chars.update(d.get("chars") or {})
                    merged = dict(cur)
                    merged.update({k: v for k, v in d.items() if v not in ("", None) and k != "chars"})
                    if cur.get("class_id") and cur["class_id"] != "other" and (raw.get("_class_guessed") or raw.get("class_id") in (None, "", "other")):
                        merged["class_id"] = cur["class_id"]  # a guessed class never replaces a known one
                    merged["chars"] = chars
                    store.conn.execute("UPDATE parts SET class_id=?, manufacturer=?, data_json=?, search=?, updated_at=? WHERE id=?",
                                       (merged.get("class_id") or "other", merged["manufacturer"], json.dumps(merged),
                                        _search_text(merged), now, row["id"]))
        if not dry_run:
            store.conn.commit()
    return {"created": created, "updated": updated, "errors": errors, "rows": len(items)}


# ---- link with the schematics ------------------------------------------------------------------
_RATING_KEYS = {"voltage_rating": ("ue", "voltage", "uc", "output_voltage", "input_voltage"),
                "current_rating": ("in", "ie_ac3", "ie", "current", "output_current")}


def part_fields(part: dict) -> dict:
    """What select_component() writes on an element (QET part informations)."""
    c = CLASS_BY_ID.get(part.get("class_id") or "other") or CLASS_BY_ID["other"]
    out = {"manufacturer": part.get("manufacturer", ""), "manufacturer_reference": part.get("reference", ""),
           "designation": part.get("designation", ""), "description": (part.get("description") or "")[:500],
           "supplier": part.get("supplier", ""), "category": c["fr"]}
    chars = part.get("chars") or {}
    for field, keys in _RATING_KEYS.items():
        for k in keys:
            if k in chars and chars[k].get("value"):
                out[field] = f"{chars[k]['value']} {chars[k].get('unit') or ''}".strip()
                break
    return {k: v for k, v in out.items() if v}


# ---- references already used in the projects ----------------------------------------------------
UNKNOWN_MANUFACTURER = "(fabricant non renseigné)"


def _info_item(info: dict, origin: str, symbol: str = "") -> dict:
    ref = str(info.get("manufacturer_reference") or "").strip()
    if not ref:
        return None
    d = {"manufacturer": str(info.get("manufacturer") or "").strip() or UNKNOWN_MANUFACTURER, "reference": ref,
         "designation": str(info.get("designation") or "").strip(), "description": str(info.get("description") or "").strip(),
         "supplier": str(info.get("supplier") or "").strip(), "chars": {}, "_origin": origin}
    for k, name in (("voltage_rating", "Tension assignée"), ("current_rating", "Courant assigné"), ("model", "Modèle")):
        if str(info.get(k) or "").strip():
            d["chars"][name] = {"value": str(info[k]).strip()[:300], "unit": ""}
    # the class: from the designation, else from what the element is (its comment, its symbol)
    sym = re.sub(r"[_/.-]+", " ", (symbol or "").replace("embed://", ""))
    for text in (f"{d['designation']} {d['description']} {info.get('category', '')}", f"{info.get('comment', '')} {sym}"):
        g = guess_class(text)
        if g != "other":
            break
    d["class_id"], d["_class_guessed"] = g, True
    return d


def harvest(store) -> list:
    """Manufacturer references found on the elements of every project (current revision), of the
    user's library functions and of the EtapX Catalog examples pack: catalog import items."""
    items = []

    def walk(o, origin, symbol=""):
        if isinstance(o, dict):
            symbol = str(o.get("qet_type") or symbol)
            if "manufacturer_reference" in o:
                it = _info_item(o, origin, symbol)
                if it:
                    items.append(it)
            for v in o.values():
                walk(v, origin, symbol)
        elif isinstance(o, list):
            for v in o:
                walk(v, origin)

    for p in store.list_projects():
        try:
            project = store.load_project(p["id"])
        except ApiError:
            continue
        for _, dev in project._all_devices():
            it = _info_item(dev.informations or {}, f"projet {p['title']}", dev.qet_type or "")
            if it:
                items.append(it)
    with store._lock:
        rows = store.conn.execute("SELECT name, fragment_json FROM library_functions WHERE fragment_json IS NOT NULL").fetchall()
    for r in rows:
        try:
            walk(json.loads(r["fragment_json"]), f"fonction {r['name']}")
        except ValueError:
            continue
    try:
        from .function_library import load_pack
        walk(load_pack("qet_examples"), "exemples EtapX Catalog")
    except ApiError:
        pass
    # one item per reference: the first designation found wins, characteristics are merged
    merged = {}
    for it in items:
        key = _norm_key(it["manufacturer"], it["reference"])
        if key not in merged:
            merged[key] = it
            merged[key]["_origins"] = [it["_origin"]]
        else:
            m = merged[key]
            for k in ("designation", "description", "supplier"):
                if not m.get(k) and it.get(k):
                    m[k] = it[k]
            for k, v in it["chars"].items():
                m["chars"].setdefault(k, v)
            if it["_origin"] not in m["_origins"]:
                m["_origins"].append(it["_origin"])
    out = list(merged.values())
    for it in out:
        it.pop("_origin", None)
    return sorted(out, key=lambda x: (x["manufacturer"].lower(), x["reference"].lower()))


# ---- QElectroTech collection: manufacturer articles ------------------------------------------------
# The collection's "20_manufacturers_articles" folder (and manufacturer libraries such as the WEG
# one) has one symbol (.elmt) per product, its article data in <elementInformations>
# (manufacturer, designation = the part number, description, comment). Elements license:
# http://qelectrotech.org/wiki/doc/elements_license (to be checked for reuse).
QET_ATTRIBUTION = "Collection QElectroTech — © The QElectroTech team — licence CC-BY 3.0"
QET_MANUFACTURERS = {
    "schneider_electric": "Schneider Electric", "schneider": "Schneider Electric", "legrand": "Legrand", "hager": "Hager",
    "wago": "WAGO", "weg": "WEG", "eaton_moeller": "Eaton", "eaton": "Eaton", "moeller": "Eaton", "phoenix_contact": "Phoenix Contact",
    "johson_controls": "Johnson Controls", "johnson_controls": "Johnson Controls", "sofrel": "Sofrel", "bwo": "BWO", "shelly": "Shelly",
    "danfoss": "Danfoss", "balluff": "Balluff", "siemens": "Siemens", "abb": "ABB", "omron": "Omron", "finder": "Finder",
}
# manufacturer names written differently in the files -> one name in the catalog
_MAN_ALIASES = {"schneider": "Schneider Electric", "schneider electric": "Schneider Electric", "telemecanique": "Schneider Electric",
                "legrand": "Legrand", "hager": "Hager", "wago": "WAGO", "weg": "WEG", "eaton": "Eaton", "moeller": "Eaton",
                "phoenix contact": "Phoenix Contact", "johnson controls": "Johnson Controls", "shelly": "Shelly",
                "shelly europe ltd.": "Shelly Europe Ltd."}


def default_qet_elements_dir() -> str:
    import os
    env = os.environ.get("ELECTRA_QET_ELEMENTS")
    if env:
        return env
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "BDD", "elements")


def _qet_article(path: str, rel: str) -> dict:
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return None
    if root.tag != "definition":
        return None
    names = {}
    for n in root.iter("name"):
        if n.get("lang") and (n.text or "").strip():
            names.setdefault(n.get("lang"), n.text.strip())
    info = {}
    for e in root.iter("elementInformation"):
        if e.get("name") and (e.text or "").strip():
            info.setdefault(e.get("name"), e.text.strip())
    parts = rel.replace("\\", "/").split("/")
    folder_man = ""
    if "20_manufacturers_articles" in parts:
        i = parts.index("20_manufacturers_articles")
        if i + 1 < len(parts) - 1:
            folder_man = QET_MANUFACTURERS.get(parts[i + 1].lower(), parts[i + 1].replace("_", " ").title())
    elif any("weg" in x.lower() for x in parts[:-1]):
        folder_man = "WEG"
    man = info.get("manufacturer", "")
    man = _MAN_ALIASES.get(man.lower(), man) or folder_man
    if not man:
        return None  # a generic symbol, not a manufacturer article
    label = names.get("fr") or names.get("en") or next(iter(names.values()), "")
    if label and label == info.get("designation") and names.get("en") and names["en"] != label:
        label = names["en"]  # the French name is just the reference: the English one says what it is
    # the part number: QET's "designation" field, else a reference given in the name, else the name / file name
    ref = info.get("designation") or info.get("manufacturer_reference") or ""
    if not ref:
        m = re.search(r"\(([A-Z0-9][A-Z0-9.\-/ ]{3,})\)\s*$", label or "")
        ref = m.group(1) if m else ""
    if not ref:
        base = names.get("en") or label or parts[-1][:-5]
        stripped = re.sub(r"(?i)^(" + re.escape(man) + r"|" + re.escape(man.split()[0]) + r")\s+", "", base).strip()
        ref = stripped if stripped[:1].isdigit() else base  # "Wago 750-553" -> 750-553, "Shelly Dimmer 2" stays
    designation = label if label and label != ref else (info.get("description") or "")
    d = {"manufacturer": man, "reference": ref[:120], "designation": designation[:300],
         "description": info.get("description", "") if info.get("description") != designation else "",
         "symbol": rel.replace("\\", "/")[:400], "attribution": QET_ATTRIBUTION, "chars": {}}
    if info.get("comment"):
        d["chars"]["Remarque"] = {"value": info["comment"][:300], "unit": ""}
    kind = root.find("kindInformations")
    sym_kind = " ".join((x.text or "") for x in kind) if kind is not None else ""
    folder_text = re.sub(r"[_/.\-]+", " ", "/".join(parts[:-1]))
    d["class_id"] = guess_class(f"{designation} {d['description']} {' '.join(names.values())} {ref} {folder_text} {parts[-1]} {sym_kind}")
    d["_class_guessed"] = True
    return d


def qet_collection_items(root_dir: str) -> dict:
    """Manufacturer articles of a QElectroTech elements folder -> import items + counts."""
    import os
    if not root_dir or not os.path.isdir(root_dir):
        raise ApiError(E.NOT_FOUND, f"dossier de la collection introuvable : {root_dir}")
    items, scanned = [], 0
    for dirpath, _dirs, files in os.walk(root_dir):
        rel_dir = os.path.relpath(dirpath, root_dir)
        low = rel_dir.lower().replace("\\", "/")
        manufacturer_dir = "manufacturers_articles" in low or "weg" in low
        for f in files:
            if not f.lower().endswith(".elmt"):
                continue
            scanned += 1
            if not manufacturer_dir:
                continue  # generic symbols (10_allpole, en_60617...) are not products
            rel = os.path.normpath(os.path.join(rel_dir, f)).replace("\\", "/")
            it = _qet_article(os.path.join(dirpath, f), rel)
            if it:
                items.append(it)
            if len(items) > MAX_IMPORT_ROWS:
                break
    # several symbols of one product (e.g. power part + auxiliary contacts): one catalog entry
    merged = {}
    for it in items:
        key = _norm_key(it["manufacturer"], it["reference"])
        if key not in merged:
            it["_symbols"] = [it["symbol"]]
            merged[key] = it
        else:
            merged[key]["_symbols"].append(it["symbol"])
            for k, v in it["chars"].items():
                merged[key]["chars"].setdefault(k, v)
    out = sorted(merged.values(), key=lambda x: (x["manufacturer"].lower(), x["reference"].lower()))
    return {"items": out, "scanned": scanned, "articles": len(items)}
