"""Power distribution and backup circuits (EtapX Catalog, v3): the schematics behind the
reference functions of a building / data-centre installation that had none.

  feeder_breaker    Départ protégé par disjoncteur      (ref.feeder_breaker)
  hvac_unit_feeder  Alimentation groupe CVC              (ref.hvac_unit_feeder)
  ups               Alimentation sans interruption (ASI)  (ref.ups)
  generator_ats     Groupe électrogène et inverseur       (ref.generator_ats)

Same contract as recipes.py / recipes_extra.py: pure functions
``build(params, refs) -> CircuitSpec`` using the Builder and the symbol roles of
library.py; registered into recipes.RECIPES at the end of recipes.py.

Ratings, cross-sections and powers are the caller's values or indicative
pre-sizing, written as comments "à vérifier" -- never a compliance statement:
breaking capacity, selectivity, voltage drop, installation method and the
applicable standard (IEC 60364 / NF C 15-100, IEC 62040 for UPS, IEC 60947-6-1
for transfer switches) remain the engineer's decision.

Two circuits are drawn as functional starting points and say so in their notes:
  * ups: the UPS is drawn with the generic static-converter symbol (no dedicated
    UPS symbol in the vendored library); its static bypass is internal; the
    maintenance bypass needs a mechanical / key interlock with the output breaker;
  * generator_ats: the mains-presence relay watches one phase only; a real
    automatic transfer uses a dedicated controller (3-phase voltage / frequency
    monitoring, transfer and retransfer delays, generator cool-down).
"""

from __future__ import annotations

import math

from qet_parser.model import QetParseError

from .recipes import Builder, _en, _fmt, _num, _str, section_for

PER_FOLIO = 4  # feeders per folio (fits the default 17-column folio)
SECTIONS = ["1.5", "2.5", "4", "6", "10", "16", "25", "35", "50", "70", "95", "120", "150", "185", "240"]
PH_COLORS = ("BK", "BN", "GY")
HVAC_COS_PHI = 0.85  # indicative power factor of a packaged HVAC unit (compressor + fans)


def _v(v: float, en: bool = False) -> str:
    """A rating / power as written by hand: 250 rather than 250,0; 7,5 (fr) / 7.5 (en) otherwise."""
    if float(v).is_integer():
        return str(int(v))
    return _en(v) if en else _fmt(v)


def _enum(p, name, default, allowed):
    v = _str(p, name, default)
    if v not in allowed:
        raise QetParseError(f"invalid parameter {name}: '{v}' (use one of {', '.join(allowed)})")
    return v


def _ph(section, function="Puissance", u=400):
    return dict(function=function, tension_protocol=f"{int(u)}VAC", conductor_section=section)


def _pe(section):
    return dict(function="PE", conductor_color="GNYE", conductor_section=section)


def three_phase_current(power_kw: float, voltage: float = 400.0, cos_phi: float = 1.0) -> float:
    return power_kw * 1000.0 / (math.sqrt(3) * voltage * cos_phi)


def _outgoing_terminals(b, fol, refs, key, xs, y, function, section, ph, pe_x, src_pe, pe_via_y, sources):
    """Outgoing terminal strip L1 L2 L3 PE under three poles. ``sources`` = the three
    pole outputs feeding L1 L2 L3; PE comes from the supply's PE terminal."""
    X = refs.next_strip("X")
    for k, (name, x) in enumerate(zip(("L1", "L2", "L3"), xs), 1):
        b.dev(f"{key}X{k}", fol, "terminal", x, y, f"{X}:{k}", function=f"{function} {name}")
        b.net(f"{key}O{k}", sources[k - 1], f"{key}X{k}.in1", conductor_color=PH_COLORS[k - 1], **ph)
    b.dev(f"{key}X4", fol, "terminal", pe_x, y, f"{X}:4", function=f"{function} PE")
    b.net(f"{key}PE", src_pe, f"{key}X4.in1", via=[(pe_x, pe_via_y)], **_pe(section))
    return X


# ============================================================ feeder_breaker


def recipe_feeder_breaker(p, refs):
    """N identical three-pole feeders, 4 per folio, each fed from the folio's supply:
    Q (3P breaker) -> outgoing strip X (L1 L2 L3 PE) towards the load."""
    b = Builder("feeder_breaker")
    n, rating, section, fn = p["count"], p["rating"], p["section"], p["function"]
    ph = _ph(section)
    for g, start in enumerate(range(1, n + 1, PER_FOLIO), 1):
        group = list(range(start, min(n, start + PER_FOLIO - 1) + 1))
        qs = [refs.next("Q") for _ in group]
        span = f"{qs[0]}–{qs[-1]}" if len(qs) > 1 else qs[0]
        fol = b.folio(f"feeders{g}", f"{p['title']} {span}")
        src = f"SRC#g{g}"
        b.dev(src, fol, "source_3ph_pe", 60, 60)
        for k, (i, Q) in enumerate(zip(group, qs)):
            xc = 240 + 200 * k
            key = f"F{i}_"
            label = fn if n == 1 else f"{fn} {i}"
            b.dev(f"{key}Q", fol, "cb_3p", xc, 170, Q, function=label,
                  comment=f"Calibre {_v(rating)} A (à vérifier : courbe, pouvoir de coupure, sélectivité)",
                  description=f"Disjoncteur départ {label}")
            for m in (1, 2, 3):
                b.net(f"{key}L{m}", f"{src}.L{m}", f"{key}Q.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
            _outgoing_terminals(b, fol, refs, key, (xc - 20, xc, xc + 20), 340, label, section, ph,
                                xc + 60, f"{src}.PE", 90, [f"{key}Q.out{m}" for m in (1, 2, 3)])
    b.note(f"{n} départ(s) tripolaire(s) {_v(rating)} A, section indicative {section} mm² Cu, {PER_FOLIO} départs par folio. "
           "Calibre, courbe et pouvoir de coupure à vérifier (courant d'emploi, Icc présumé, sélectivité, chute de tension, "
           "IEC 60364-4-43 / NF C 15-100). Départ 3P+PE : pour distribuer le neutre, prévoir un appareil tétrapolaire.",
           en=f"{n} three-pole feeder(s) {_v(rating, True)} A, indicative cross-section {section} mm² Cu, {PER_FOLIO} feeders per folio. "
              "Rating, curve and breaking capacity to be checked (design current, prospective short-circuit current, "
              "selectivity, voltage drop, IEC 60364-4-43). 3P+PE feeder: use a four-pole device to distribute the neutral.")
    return b.spec


# ============================================================ hvac_unit_feeder


def recipe_hvac_unit_feeder(p, refs):
    """Supply of a packaged HVAC unit (CRAH, chiller, heat pump): breaker -> outgoing strip,
    plus the usual dry-contact interface: run enable (selector) and unit fault lamp."""
    b = Builder("hvac_unit_feeder")
    kw, u, fn = p["power_kw"], p["voltage"], p["function"]
    current = three_phase_current(kw, u, HVAC_COS_PHI)
    section = section_for(current)
    Q = refs.next("Q")
    fol = b.folio("hvac", f"{p['title']} {Q}")
    ph = _ph(section, u=u)
    b.dev("SRC", fol, "source_3ph_pe", 60, 60)
    b.dev("Q", fol, "cb_3p", 240, 170, Q, function=f"Protection {fn}",
          comment=f"Calibre ≥ {_fmt(current)} A ; courbe et pointe de démarrage selon la notice du groupe (à vérifier)",
          description=f"Disjoncteur {fn}")
    for m in (1, 2, 3):
        b.net(f"L{m}", f"SRC.L{m}", f"Q.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
    X = _outgoing_terminals(b, fol, refs, "P", (220, 240, 260), 340, fn, section, ph, 300, "SRC.PE", 90,
                            [f"Q.out{m}" for m in (1, 2, 3)])
    # ---- control interface (230 VAC): run enable to the unit, fault return from the unit
    ctl = dict(function="Commande", tension_protocol="230VAC", conductor_color="RD", conductor_section="1.5")
    Q2, S, H = refs.next("Q"), refs.next("S"), refs.next("H")
    b.dev("CSRC", fol, "source_1ph_n", 500, 90)
    b.dev("Q2", fol, "cb_1p", 600, 140, Q2, function=f"Protection commande {fn}")
    b.dev("XE1", fol, "terminal", 760, 220, f"{X}:5", function=f"Autorisation de marche {fn}")
    b.dev("S", fol, "switch", 740, 330, S, function=f"Marche / arrêt {fn}")
    b.dev("XE2", fol, "terminal", 760, 440, f"{X}:6", function=f"Autorisation de marche {fn} (retour)")
    b.dev("XF1", fol, "terminal", 600, 330, f"{X}:7", function=f"Défaut {fn} (commun)")
    b.dev("XF2", fol, "terminal", 600, 440, f"{X}:8", function=f"Défaut {fn}")
    b.dev("H", fol, "lamp", 600, 540, H, function=f"Défaut {fn}")
    b.net("C1", "CSRC.L", "Q2.in1", **ctl)
    b.net("C2", "Q2.out1", "XF1.in1", **ctl)          # to the unit's fault contact (closes on fault)...
    b.net("C3", "XF2.in1", "H.A1", **ctl)             # ...back from it to the fault lamp
    b.net("C4", "H.A2", "CSRC.N", **{**ctl, "function": "Neutre", "conductor_color": "BU"})
    b.net("E1", "XE1.out1", "S.in1", **{**ctl, "function": "Autorisation de marche"})   # dry contact to the unit
    b.net("E2", "S.out1", "XE2.in1", **{**ctl, "function": "Autorisation de marche"})
    b.note(f"{fn} : {_v(kw)} kW sous {int(u)} V (cos φ {HVAC_COS_PHI} indicatif) -> I ≈ {_fmt(current)} A, "
           f"section indicative {section} mm² Cu. Calibre, courbe et section à vérifier avec la notice du groupe "
           "(courant maximal, pointe de démarrage des compresseurs) et IEC 60364-5-52 / NF C 15-100. "
           f"Bornes {X}:5-6 : contact sec d'autorisation de marche ; {X}:7-8 : retour du contact de défaut du groupe.",
           en=f"{fn}: {_v(kw, True)} kW at {int(u)} V (indicative cos φ {HVAC_COS_PHI}) -> I ≈ {_en(current)} A, "
              f"indicative cross-section {section} mm² Cu. Check rating, curve and cross-section with the unit's manual "
              "(maximum current, compressor inrush) and IEC 60364-5-52. "
              f"Terminals {X}:5-6: run-enable dry contact; {X}:7-8: return of the unit's fault contact.")
    return b.spec


# ============================================================ ups


def recipe_ups(p, refs):
    """Double-conversion UPS: input breaker -> UPS (static converter) -> output breaker -> outgoing
    strip; external maintenance bypass breaker in parallel; battery through two-pole fuses."""
    b = Builder("ups")
    kva, rating, section, fn = p["power_kva"], p["rating"], p["section"], p["function"]
    current = kva * 1000.0 / (math.sqrt(3) * 400.0)
    Q1, T, Q3, Q2, F = refs.next("Q"), refs.next("T"), refs.next("Q"), refs.next("Q"), refs.next("F")
    fol = b.folio("ups", f"{p['title']} {T}")
    ph = _ph(section, "Puissance ASI")
    b.dev("SRC", fol, "source_3ph_pe", 60, 60)
    b.dev("Q1", fol, "cb_3p", 200, 170, Q1, function=f"Entrée redresseur {T}",
          comment=f"Calibre {_v(rating)} A (à vérifier avec la notice de l'ASI)")
    b.dev("T", fol, "vfd", 400, 330, T, function=fn,
          description=f"ASI double conversion {_v(kva)} kVA, autonomie {int(p['autonomy_min'])} min (indicatif)")
    b.dev("Q3", fol, "cb_3p", 620, 450, Q3, function=f"Sortie {T}",
          comment=f"Calibre {_v(rating)} A (à vérifier) ; verrouillage avec le by-pass de maintenance")
    b.dev("Q2", fol, "cb_3p", 840, 170, Q2, function=f"By-pass de maintenance {T}",
          comment="Verrouillage mécanique / à clé avec la sortie (à prévoir)")
    b.dev("F", fol, "fuse_2p", 200, 500, F, function=f"Protection batterie {T}",
          comment="Calibre selon la notice de l'ASI et du parc batterie (à vérifier)")
    for m in (1, 2, 3):
        b.net(f"L{m}", "SRC.L{}".format(m), f"Q1.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
        b.net(f"B{m}", "SRC.L{}".format(m), f"Q2.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
    # Q1 -> UPS input (west terminals, top to bottom): nested L-shapes, no crossing
    for m, w in ((3, 1), (2, 2), (1, 3)):
        b.net(f"I{m}", f"Q1.out{m}", f"T.w{w}", conductor_color=PH_COLORS[m - 1], **ph)
    # UPS output (east terminals) -> Q3 inputs
    for e, m in ((3, 1), (2, 2), (1, 3)):
        b.net(f"U{m}", f"T.e{e}", f"Q3.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
    X = _outgoing_terminals(b, fol, refs, "O", (600, 620, 640), 590, f"Sortie {T}", section, ph, 700, "SRC.PE", 90,
                            [f"Q3.out{m}" for m in (1, 2, 3)])
    # maintenance bypass joins the outgoing terminals (2nd wire on each terminal)
    for m in (1, 2, 3):
        b.net(f"M{m}", f"Q2.out{m}", f"OX{m}.in1", lane=560 - 10 * m, conductor_color=PH_COLORS[m - 1],
              **{**ph, "function": "By-pass de maintenance"})
    # battery: UPS DC terminals -> fuses -> battery terminals
    dc = dict(function="Batterie", tension_protocol="DC", conductor_section=section)
    XB = refs.next_strip("X")
    b.dev("XB1", fol, "terminal", 200, 620, f"{XB}:1", function=f"Batterie {T} +")
    b.dev("XB2", fol, "terminal", 240, 620, f"{XB}:2", function=f"Batterie {T} -")
    b.net("D1", "T.w4", "F.in1", conductor_color="RD", **dc)
    b.net("D2", "T.w5", "F.in2", conductor_color="BU", **{**dc, "function": "Batterie -"})
    b.net("D3", "F.out1", "XB1.in1", conductor_color="RD", **dc)
    b.net("D4", "F.out2", "XB2.in1", conductor_color="BU", **{**dc, "function": "Batterie -"})
    b.note(f"{T} : ASI {_v(kva)} kVA (≈ {_fmt(current)} A sous 400 V), autonomie {int(p['autonomy_min'])} min, "
           f"appareils {_v(rating)} A, section indicative {section} mm² Cu : valeurs à vérifier avec la notice de l'ASI "
           "(courant d'entrée redresseur + recharge batterie, IEC 62040). Le symbole est celui d'un convertisseur statique "
           "générique (bornes DC utilisées pour la batterie). By-pass statique interne à l'ASI ; le by-pass de maintenance "
           f"{Q2} doit être verrouillé mécaniquement avec la sortie {Q3}. Sortie {X} vers le tableau critique.",
           en=f"{T}: {_v(kva, True)} kVA UPS (≈ {_en(current)} A at 400 V), {int(p['autonomy_min'])} min autonomy, "
              f"{_v(rating, True)} A devices, indicative cross-section {section} mm² Cu: check against the UPS manual "
              "(rectifier input + battery charging current, IEC 62040). Drawn with the generic static-converter symbol "
              "(its DC terminals are used for the battery). Static bypass is internal to the UPS; the maintenance bypass "
              f"{Q2} must be mechanically interlocked with the output {Q3}. Output {X} to the critical board.")
    return b.spec


# ============================================================ generator_ats


def recipe_generator_ats(p, refs):
    """Automatic mains / generator transfer: two protected sources, two contactors KM1 (mains)
    and KM2 (generator) electrically interlocked, a mains-presence relay KA that selects the
    source and gives the generator start order (dry contact)."""
    b = Builder("generator_ats")
    rating, section, fn, gen = p["rating"], p["section"], p["function"], p["generator"]
    ph = _ph(section)
    Q1, Q2, KM1, KM2 = refs.next("Q"), refs.next("Q"), refs.next("KM"), refs.next("KM")
    pw = b.folio("power", f"{p['title']} – puissance {KM1}/{KM2}")
    cf = b.folio("control", f"{p['title']} – commande {KM1}/{KM2}")
    # ---- power folio
    b.dev("SRC1", pw, "source_3ph_pe", 60, 60, function="Réseau")
    b.dev("SRC2", pw, "source_3ph_pe", 480, 60, function=gen, description=f"{gen} (source secours)")
    b.dev("Q1", pw, "cb_3p", 240, 170, Q1, function="Protection source réseau",
          comment=f"Calibre {_v(rating)} A (à vérifier : Icc, sélectivité)")
    b.dev("Q2", pw, "cb_3p", 660, 170, Q2, function=f"Protection source {gen}",
          comment=f"Calibre {_v(rating)} A (à vérifier avec le groupe)")
    b.dev("KM1c", pw, "contactor_power_3p", 240, 300, master="KM1")
    b.dev("KM2c", pw, "contactor_power_3p", 660, 300, master="KM2")
    for m in (1, 2, 3):
        b.net(f"N{m}", f"SRC1.L{m}", f"Q1.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
        b.net(f"G{m}", f"SRC2.L{m}", f"Q2.in{m}", conductor_color=PH_COLORS[m - 1], **ph)
        b.net(f"N{m}b", f"Q1.out{m}", f"KM1c.in{m}", **ph)
        b.net(f"G{m}b", f"Q2.out{m}", f"KM2c.in{m}", **ph)
    X = refs.next_strip("X")
    for k, x in enumerate((430, 450, 470), 1):
        b.dev(f"X{k}", pw, "terminal", x, 580, f"{X}:{k}", function=f"Sortie inverseur L{k}")
    b.dev("X4", pw, "terminal", 120, 580, f"{X}:4", function="PE réseau")
    b.dev("X5", pw, "terminal", 880, 580, f"{X}:5", function=f"PE {gen}")
    for m in (1, 2, 3):  # both contactors land on the outgoing terminals (2 wires per terminal)
        b.net(f"S{m}a", f"KM1c.out{m}", f"X{m}.in1", lane=430 + 15 * (3 - m), conductor_color=PH_COLORS[m - 1], **ph)
        b.net(f"S{m}b", f"KM2c.out{m}", f"X{m}.in1", lane=490 + 15 * m, conductor_color=PH_COLORS[m - 1], **ph)
    b.net("PE", "SRC1.PE", "X4.in1", via=[(120, 90)], **_pe(section))
    b.net("PEg", "SRC2.PE", "X5.in1", via=[(880, 90)], **_pe(section))
    # ---- control folio (230 VAC): KA = mains presence, KM1 on mains, KM2 on generator
    ctl = dict(function="Commande", tension_protocol="230VAC", conductor_color="RD", conductor_section="1.5")
    neu = {**ctl, "function": "Neutre", "conductor_color": "BU"}
    Q3, Q4, KA, H1, H2 = refs.next("Q"), refs.next("Q"), refs.next("KA"), refs.next("H"), refs.next("H")
    b.dev("CSRC1", cf, "source_1ph_n", 60, 90, function="Commande réseau")
    b.dev("CSRC2", cf, "source_1ph_n", 460, 90, function=f"Commande {gen}")
    b.dev("Q3", cf, "cb_1p", 160, 140, Q3, function="Protection commande réseau")
    b.dev("Q4", cf, "cb_1p", 580, 140, Q4, function=f"Protection commande {gen}")
    b.dev("KA", cf, "relay_coil", 160, 520, KA, function="Présence tension réseau")
    b.dev("KA_no", cf, "aux_no", 300, 300, master="KA")
    b.dev("KM2_nc", cf, "aux_nc", 300, 400, master="KM2")
    b.dev("KM1", cf, "coil", 300, 520, KM1, function="Contacteur source réseau")
    b.dev("H1", cf, "lamp", 380, 520, H1, function="Alimentation par le réseau")
    b.dev("KA_nc", cf, "aux_nc", 580, 300, master="KA")
    b.dev("KM1_nc", cf, "aux_nc", 580, 400, master="KM1")
    b.dev("KM2", cf, "coil", 580, 520, KM2, function=f"Contacteur source {gen}")
    b.dev("H2", cf, "lamp", 660, 520, H2, function=f"Alimentation par {gen}")
    XS = refs.next_strip("X")
    b.dev("XS1", cf, "terminal", 820, 200, f"{XS}:1", function=f"Ordre de démarrage {gen}")
    b.dev("KA_nc2", cf, "aux_nc", 820, 320, master="KA")
    b.dev("XS2", cf, "terminal", 820, 440, f"{XS}:2", function=f"Ordre de démarrage {gen} (retour)")
    b.net("C1", "CSRC1.L", "Q3.in1", **ctl)
    b.net("C2", "Q3.out1", "KA.A1", **ctl)
    b.net("C3", "Q3.out1", "KA_no.13", **ctl)
    b.net("C4", "KA_no.14", "KM2_nc.21", **ctl)          # mains present AND KM2 open -> KM1
    b.net("C5", "KM2_nc.22", "KM1.A1", "H1.A1", **ctl)
    b.net("C6", "CSRC1.N", "KA.A2", "KM1.A2", "H1.A2", **neu)
    b.net("G1", "CSRC2.L", "Q4.in1", **ctl)
    b.net("G2", "Q4.out1", "KA_nc.21", **ctl)
    b.net("G3", "KA_nc.22", "KM1_nc.21", **ctl)          # mains absent AND KM1 open -> KM2
    b.net("G4", "KM1_nc.22", "KM2.A1", "H2.A1", **ctl)
    b.net("G5", "CSRC2.N", "KM2.A2", "H2.A2", **neu)
    dry = {**ctl, "function": f"Démarrage {gen}"}
    b.net("D1", "XS1.out1", "KA_nc2.21", **dry)          # dry contact: closes when the mains is lost
    b.net("D2", "KA_nc2.22", "XS2.in1", **dry)
    b.note(f"{fn} : sources réseau ({Q1}) et {gen} ({Q2}) {_v(rating)} A, section indicative {section} mm² Cu (à vérifier). "
           f"{KM1} / {KM2} verrouillés électriquement par contacts NF croisés ; un verrouillage mécanique est recommandé "
           f"(IEC 60947-6-1). {KA} surveille une seule phase : schéma fonctionnel de principe — un inverseur automatique réel "
           "utilise un automate de couplage (surveillance tension / fréquence des 3 phases, temporisations de transfert et "
           f"de retour, refroidissement du groupe). Bornes {XS}:1-2 : contact sec d'ordre de démarrage du groupe. "
           "Le neutre n'est pas commuté sur ce schéma (3P+PE) : à adapter au schéma des liaisons à la terre.",
           en=f"{fn}: mains ({Q1}) and {gen} ({Q2}) sources {_v(rating, True)} A, indicative cross-section {section} mm² Cu (to be checked). "
              f"{KM1} / {KM2} electrically interlocked through crossed NC contacts; a mechanical interlock is recommended "
              f"(IEC 60947-6-1). {KA} watches one phase only: functional principle schematic — a real automatic transfer "
              "switch uses a dedicated controller (3-phase voltage / frequency monitoring, transfer and retransfer delays, "
              f"generator cool-down). Terminals {XS}:1-2: generator start dry contact. "
              "The neutral is not switched on this schematic (3P+PE): adapt to the earthing system.")
    return b.spec


# ============================================================ registry

_RATING = lambda d, hi=630: {"type": "number", "default": d, "description": f"Calibre des appareils (A, 1 à {hi})"}  # noqa: E731
_SECTION = lambda d: {"type": "string", "default": d, "enum": SECTIONS, "description": "Section des conducteurs (mm²)"}  # noqa: E731
_TITLE = lambda d: {"type": "string", "default": d, "description": "Titre du folio"}  # noqa: E731


def _entries():
    from .recipes import Recipe
    R = Recipe
    return [
        R("feeder_breaker", "Départ protégé par disjoncteur",
          "1 à 16 départs tripolaires identiques, 4 par folio : arrivée L1-L2-L3-PE, disjoncteur Q, bornier de départ "
          "L1 L2 L3 PE vers la charge.",
          {"count": {"type": "integer", "default": 1, "description": "Nombre de départs (1 à 16), 4 par folio"},
           "rating": _RATING(32), "section": _SECTION("6"),
           "function": {"type": "string", "default": "Départ", "description": "Fonction / destination du départ"},
           "title": _TITLE("Départs")},
          recipe_feeder_breaker,
          lambda p: {"count": _num(p, "count", 1, 1, 16, integer=True), "rating": _num(p, "rating", 32, 1, 630),
                     "section": _enum(p, "section", "6", SECTIONS), "function": _str(p, "function", "Départ"),
                     "title": _str(p, "title", "Départs")},
          category="power", name_en="Circuit-breaker feeder",
          description_en="1 to 16 identical three-pole feeders, 4 per folio: L1-L2-L3-PE supply, breaker Q, outgoing "
                         "terminals L1 L2 L3 PE to the load."),
        R("hvac_unit_feeder", "Alimentation groupe CVC",
          "Départ d'un groupe de climatisation (CRAH, groupe froid, pompe à chaleur) : disjoncteur tripolaire, bornier "
          "L1 L2 L3 PE, contact sec d'autorisation de marche et voyant de défaut du groupe.",
          {"power_kw": {"type": "number", "default": 15, "description": "Puissance électrique absorbée du groupe (kW, 0,5 à 60)"},
           "voltage": {"type": "number", "default": 400, "description": "Tension réseau triphasé en V"},
           "function": {"type": "string", "default": "Groupe CVC", "description": "Fonction (ex. 'CRAH CL11')"},
           "title": _TITLE("Alimentation CVC")},
          recipe_hvac_unit_feeder,
          lambda p: {"power_kw": _num(p, "power_kw", 15, 0.5, 60), "voltage": _num(p, "voltage", 400, 200, 690),
                     "function": _str(p, "function", "Groupe CVC"), "title": _str(p, "title", "Alimentation CVC")},
          category="power", name_en="HVAC unit feeder",
          description_en="Supply of an air-conditioning unit (CRAH, chiller, heat pump): three-pole breaker, L1 L2 L3 PE "
                         "terminals, run-enable dry contact and unit fault lamp."),
        R("ups", "Alimentation sans interruption (ASI)",
          "ASI double conversion : disjoncteur d'entrée redresseur, ASI, disjoncteur de sortie, by-pass de maintenance "
          "externe, batterie protégée par fusibles, bornier de sortie vers le tableau critique.",
          {"power_kva": {"type": "number", "default": 100, "description": "Puissance de l'ASI (kVA, 1 à 1000)"},
           "rating": _RATING(160, 1600), "section": _SECTION("70"),
           "autonomy_min": {"type": "number", "default": 10, "description": "Autonomie batterie visée (min)"},
           "function": {"type": "string", "default": "Alimentation sans interruption", "description": "Fonction"},
           "title": _TITLE("ASI")},
          recipe_ups,
          lambda p: {"power_kva": _num(p, "power_kva", 100, 1, 1000), "rating": _num(p, "rating", 160, 1, 1600),
                     "section": _enum(p, "section", "70", SECTIONS), "autonomy_min": _num(p, "autonomy_min", 10, 1, 240),
                     "function": _str(p, "function", "Alimentation sans interruption"), "title": _str(p, "title", "ASI")},
          category="power", name_en="Uninterruptible power supply (UPS)",
          description_en="Double-conversion UPS: rectifier input breaker, UPS, output breaker, external maintenance bypass, "
                         "battery protected by fuses, output terminals to the critical board."),
        R("generator_ats", "Inverseur de sources réseau / groupe électrogène",
          "Deux sources protégées (réseau, groupe électrogène), contacteurs KM réseau / KM groupe verrouillés, relais de "
          "présence tension réseau, ordre de démarrage du groupe (contact sec), voyants ; folio puissance + folio commande.",
          {"rating": _RATING(250, 1600), "section": _SECTION("95"),
           "generator": {"type": "string", "default": "Groupe électrogène", "description": "Nom de la source secours"},
           "function": {"type": "string", "default": "Inverseur de sources", "description": "Fonction"},
           "title": _TITLE("Inverseur de sources")},
          recipe_generator_ats,
          lambda p: {"rating": _num(p, "rating", 250, 1, 1600), "section": _enum(p, "section", "95", SECTIONS),
                     "generator": _str(p, "generator", "Groupe électrogène"),
                     "function": _str(p, "function", "Inverseur de sources"),
                     "title": _str(p, "title", "Inverseur de sources")},
          category="power", name_en="Mains / generator transfer switch",
          description_en="Two protected sources (mains, generator), interlocked mains / generator contactors, mains "
                         "presence relay, generator start order (dry contact), pilot lamps; power folio + control folio."),
    ]
