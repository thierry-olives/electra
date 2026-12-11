"""Circuit recipes: parameterised standard circuits.

A recipe is a pure function ``build(params, refs) -> CircuitSpec``. It
knows electrical engineering conventions (what a direct-on-line starter
is made of, how it is wired) and folio layout; it knows nothing about
the storage, the pipeline or the LLM. The generator (generator.py)
turns a spec into model mutations, inside ONE command / ONE revision.

Why recipes instead of letting the LLM place every symbol and wire:
the LLM is good at understanding "je veux un départ moteur 5,5 kW avec
inversion de sens" and at choosing parameters; it is not reliable at
emitting 40 coordinates and 30 terminal pairs that are electrically
right. So the LLM picks a recipe and its parameters, and deterministic
code does the placement and wiring -- then the DRC checks the result.

Sizing values (rated current, overload setting, conductor section) are
*indicative pre-sizing* from a simple formula and a copper table. They
are written into the project as comments marked "à vérifier", never as
a compliance statement: the final choice depends on installation
method, length, voltage drop, ambient temperature and the applicable
standard (IEC 60364-5-52 / NF C 15-100), and belongs to the engineer.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from qet_parser.model import QetParseError

# --------------------------------------------------------------- spec types


@dataclass
class DeviceSpec:
    key: str
    folio: str
    role: str
    x: float
    y: float
    label: Optional[str] = None
    master: Optional[str] = None  # key of the master device (slaves)
    informations: dict = field(default_factory=dict)


@dataclass
class NetSpec:
    name: str
    members: list  # ["KEY.port", ...] -- wired as a daisy chain in this order
    properties: dict = field(default_factory=dict)  # QET conductor properties


@dataclass
class FolioSpec:
    key: str
    title: str


@dataclass
class CircuitSpec:
    recipe: str
    folios: list = field(default_factory=list)
    devices: list = field(default_factory=list)
    nets: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    notes_en: list = field(default_factory=list)  # same notes, in English (shown when the UI is not French)


class RefAllocator:
    """Next free designation per prefix, given the labels already used in
    the project -- so a second motor starter becomes KM2, not a second
    KM1 (which the DRC would flag as a duplicate designation)."""

    def __init__(self, used: set):
        self.used = set(used)

    def next(self, prefix: str) -> str:
        n = 1
        while f"{prefix}{n}" in self.used:
            n += 1
        ref = f"{prefix}{n}"
        self.used.add(ref)
        return ref

    def next_strip(self, prefix: str = "X") -> str:
        n = 1
        while any(u == f"{prefix}{n}" or u.startswith(f"{prefix}{n}:") for u in self.used):
            n += 1
        self.used.add(f"{prefix}{n}")
        return f"{prefix}{n}"


class Builder:
    def __init__(self, recipe: str):
        self.spec = CircuitSpec(recipe=recipe)

    def folio(self, key, title):
        self.spec.folios.append(FolioSpec(key, title))
        return key

    def dev(self, key, folio, role, x, y, label=None, master=None, **infos):
        self.spec.devices.append(DeviceSpec(key, folio, role, float(x), float(y), label, master,
                                            {k: str(v) for k, v in infos.items() if v not in (None, "")}))
        return key

    def net(self, name, *members, **props):
        # "via" (waypoints, 2-member nets) and "lane" (y of the horizontal run
        # between two vertical terminals) are routing hints, not QET properties
        self.spec.nets.append(NetSpec(name, list(members), {
            k: (v if k in ("via", "lane") else str(v)) for k, v in props.items() if v not in (None, "")}))

    def note(self, text, en=None):
        self.spec.notes.append(text)
        self.spec.notes_en.append(en or text)


# --------------------------------------------------------------- sizing

# Indicative copper section vs current (PVC, 3 loaded conductors, around
# installation method B/C). Pre-sizing only -- see module docstring.
SECTION_TABLE = [(13.5, "1.5"), (18.0, "2.5"), (24.0, "4"), (31.0, "6"), (42.0, "10"), (57.0, "16"), (75.0, "25"),
                 (92.0, "35"), (110.0, "50")]
COS_PHI, EFFICIENCY = 0.85, 0.88


def motor_current(power_kw: float, voltage: float) -> float:
    return power_kw * 1000.0 / (math.sqrt(3) * voltage * COS_PHI * EFFICIENCY)


def section_for(current: float) -> str:
    for limit, section in SECTION_TABLE:
        if current <= limit:
            return section
    raise QetParseError(f"invalid parameter: {current:.0f} A exceeds the pre-sizing table (max 110 A); size manually")


def _num(params, name, default, lo, hi, integer=False):
    v = params.get(name, default)
    if isinstance(v, str):
        v = v.replace(",", ".").strip()
        try:
            v = float(v)
        except ValueError:
            raise QetParseError(f"invalid parameter {name}: '{params.get(name)}' is not a number") from None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise QetParseError(f"invalid parameter {name}: expected a number")
    if not (lo <= v <= hi):
        raise QetParseError(f"invalid parameter {name}: {v} is outside [{lo}, {hi}]")
    if integer and v != int(v):
        raise QetParseError(f"invalid parameter {name}: {params.get(name)} is not a whole number")
    return int(v) if integer else float(v)


def _bool(params, name, default):
    v = params.get(name, default)
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "oui", "yes", "vrai")
    return bool(v)


def _str(params, name, default, pattern=None):
    v = params.get(name, default)
    if not isinstance(v, str):
        raise QetParseError(f"invalid parameter {name}: expected a string")
    v = v.strip() or default
    if pattern and not re.fullmatch(pattern, v):
        raise QetParseError(f"invalid parameter {name}: '{v}'")
    return v


def _fmt(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _en(v: float) -> str:
    return f"{v:.1f}"


NAMES_EN = {"dol_starter": "Direct-on-line three-phase motor starter", "reversing_starter": "Reversing starter",
            "psu_24vdc": "24 VDC power supply", "lighting": "Lighting circuit"}


CONTROL_VOLTAGES = {"230VAC": "RD", "24VAC": "RD", "24VDC": "BU"}  # usual wire colour conventions (FR)


def _control(params):
    cv = _str(params, "control_voltage", "230VAC").upper().replace(" ", "")
    if cv not in CONTROL_VOLTAGES:
        raise QetParseError(f"invalid parameter control_voltage: '{cv}' (use one of {', '.join(CONTROL_VOLTAGES)})")
    return cv, CONTROL_VOLTAGES[cv]


# ============================================================ recipes


def _motor_power_folio(b, refs, i, p, *, reversing):
    """Shared power part: Q (GV) -> KM(s) -> F (overload) -> M."""
    kw, u = p["power_kw"], p["voltage"]
    current = motor_current(kw, u)
    section = section_for(current)
    M, Q, F, KM = refs.next("M"), refs.next("Q"), refs.next("F"), refs.next("KM")
    KM2 = refs.next("KM") if reversing else None
    fol = b.folio(f"power{i}", f"Puissance {M}" + (" (inverseur)" if reversing else ""))
    ph = dict(function="Puissance", tension_protocol=f"{int(u)}VAC", conductor_section=section)

    b.dev("SRC", fol, "source_3ph_pe", 60, 60)
    b.dev("Q", fol, "motor_cb_3p", 240, 150, Q, function="Protection moteur",
          comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)", description=f"Disjoncteur moteur {M}")
    b.dev("KMc", fol, "contactor_power_3p", 240, 290, master="KM")
    if reversing:
        b.dev("KM2c", fol, "contactor_power_3p", 420, 290, master="KM2")
    b.dev("F", fol, "thermal_relay_3p", 220, 400, F, function="Protection surcharge",
          comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)")
    b.dev("M", fol, "motor_3ph", 240, 540, M, function=p["function"],
          description=f"Moteur {_fmt(kw)} kW {int(u)} V - In ≈ {_fmt(current)} A (indicatif)")

    b.net("L1", "SRC.L1", "Q.in1", conductor_color="BK", **ph)
    b.net("L2", "SRC.L2", "Q.in2", conductor_color="BN", **ph)
    b.net("L3", "SRC.L3", "Q.in3", conductor_color="GY", **ph)
    if not reversing:
        for n in (1, 2, 3):
            b.net(f"P{n}a", f"Q.out{n}", f"KMc.in{n}", **ph)
            b.net(f"P{n}b", f"KMc.out{n}", f"F.in{n}", **ph)
    else:
        for n, lane in ((1, 230), (2, 245), (3, 260)):
            b.net(f"P{n}a", f"Q.out{n}", f"KMc.in{n}", f"KM2c.in{n}", lane=lane, **ph)
        # KM1 keeps phase order, KM2 swaps L1 and L3 -> reverses rotation
        b.net("P1b", "KMc.out1", "F.in1", "KM2c.out3", lane=325, **ph)
        b.net("P2b", "KMc.out2", "F.in2", "KM2c.out2", lane=340, **ph)
        b.net("P3b", "KMc.out3", "F.in3", "KM2c.out1", lane=355, **ph)
    for n, port in ((1, "U1"), (2, "V1"), (3, "W1")):
        b.net(f"P{n}c", f"F.out{n}", f"M.{port}", **ph)
    b.net("PE", "SRC.PE", "M.PE", function="PE", conductor_color="GNYE", conductor_section=section,
          via=[(560 if reversing else 320, 90), (560 if reversing else 320, 530), (261, 530)])

    b.note(f"{M} : {_fmt(kw)} kW sous {int(u)} V -> In ≈ {_fmt(current)} A (cos φ {COS_PHI}, η {EFFICIENCY}), "
           f"section puissance indicative {section} mm² Cu. Prédimensionnement à vérifier "
           f"(mode de pose, longueur, chute de tension, IEC 60364-5-52 / NF C 15-100).",
           en=f"{M}: {_en(kw)} kW at {int(u)} V -> In ≈ {_en(current)} A (cos φ {COS_PHI}, η {EFFICIENCY}), "
              f"indicative power cross-section {section} mm² Cu. Preliminary sizing to be checked "
              f"(installation method, length, voltage drop, IEC 60364-5-52 / NF C 15-100).")
    return dict(M=M, Q=Q, F=F, KM=KM, KM2=KM2, current=current)


GROUP_SIZE = 4  # feeders per folio in the "grouped" layout (fits the default 17-column folio)


def recipe_dol_grouped(p, refs):
    """Up to 4 direct-on-line feeders on ONE power folio, fed by ONE supply
    (L1-L2-L3-PE fanned out from the supply's distribution terminals), and
    their 4 control ladders side by side on ONE control folio. More than 4
    motors -> one more power + control pair per group of 4."""
    b = Builder("dol_starter")
    kw, u = p["power_kw"], p["voltage"]
    current = motor_current(kw, u)
    section = section_for(current)
    cv, color = p["control"]
    ph = dict(function="Puissance", tension_protocol=f"{int(u)}VAC", conductor_section=section)
    ctl = dict(function="Commande", tension_protocol=cv, conductor_color=color, conductor_section="1.5" if "230" in cv else "0.75")
    n = p["count"]
    for g, start in enumerate(range(1, n + 1, GROUP_SIZE), 1):
        group = list(range(start, min(n, start + GROUP_SIZE - 1) + 1))
        feeders = []
        for i in group:  # same designation order as the per-motor layout: M, Q, F, KM, then control Q, S, S, H
            f = {"i": i, "M": refs.next("M"), "Q": refs.next("Q"), "F": refs.next("F"), "KM": refs.next("KM")}
            f.update(Q2=refs.next("Q"), S0=refs.next("S"), S1=refs.next("S"), H=refs.next("H") if p["pilot_lamp"] else None)
            feeders.append(f)
        span = f"{feeders[0]['M']}–{feeders[-1]['M']}" if len(feeders) > 1 else feeders[0]["M"]
        pw = b.folio(f"power_g{g}", f"Puissance {span}")
        cf = b.folio(f"control_g{g}", f"Commande {span}")
        src, csrc = f"SRC#g{g}", f"CSRC#g{g}"
        b.dev(src, pw, "source_3ph_pe", 60, 60)
        b.dev(csrc, cf, "source_1ph_n", 60, 90)
        for k, f in enumerate(feeders):
            i, xc, x0 = f["i"], 240 + 200 * k, 160 + 220 * k
            K = lambda name: f"{name}#{i}"  # noqa: E731
            # ---- power column
            b.dev(K("Q"), pw, "motor_cb_3p", xc, 150, f["Q"], function="Protection moteur",
                  comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)", description=f"Disjoncteur moteur {f['M']}")
            b.dev(K("KMc"), pw, "contactor_power_3p", xc, 290, master=K("KM"))
            b.dev(K("F"), pw, "thermal_relay_3p", xc - 20, 400, f["F"], function="Protection surcharge",
                  comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)")
            b.dev(K("M"), pw, "motor_3ph", xc, 540, f["M"], function=p["function"],
                  description=f"Moteur {_fmt(kw)} kW {int(u)} V - In ≈ {_fmt(current)} A (indicatif)")
            # supply fanned out from the distribution terminals (one wire per feeder, drawn as a bus)
            b.net(K("L1"), f"{src}.L1", f"{K('Q')}.in1", conductor_color="BK", **ph)
            b.net(K("L2"), f"{src}.L2", f"{K('Q')}.in2", conductor_color="BN", **ph)
            b.net(K("L3"), f"{src}.L3", f"{K('Q')}.in3", conductor_color="GY", **ph)
            for m in (1, 2, 3):
                b.net(K(f"P{m}a"), f"{K('Q')}.out{m}", f"{K('KMc')}.in{m}", **ph)
                b.net(K(f"P{m}b"), f"{K('KMc')}.out{m}", f"{K('F')}.in{m}", **ph)
            for m, port in ((1, "U1"), (2, "V1"), (3, "W1")):
                b.net(K(f"P{m}c"), f"{K('F')}.out{m}", f"{K('M')}.{port}", **ph)
            b.net(K("PE"), f"{src}.PE", f"{K('M')}.PE", function="PE", conductor_color="GNYE", conductor_section=section,
                  via=[(xc + 60, 90), (xc + 60, 530), (xc + 21, 530)])
            # ---- control ladder
            b.dev(K("Q2"), cf, "cb_1p", x0, 140, f["Q2"], function=f"Protection commande {f['M']}")
            b.dev(K("F_nc"), cf, "thermal_nc", x0, 230, master=K("F"))
            b.dev(K("S0"), cf, "pb_nc", x0, 320, f["S0"], function=f"Arrêt {f['M']}")
            b.dev(K("S1"), cf, "pb_no", x0, 410, f["S1"], function=f"Marche {f['M']}")
            b.dev(K("KM_a"), cf, "aux_no", x0 + 80, 410, master=K("KM"))
            b.dev(K("KM"), cf, "coil", x0, 520, f["KM"], function=f"Contacteur {f['M']}")
            b.net(K("C1"), f"{csrc}.L", f"{K('Q2')}.in1", **ctl)
            b.net(K("C2"), f"{K('Q2')}.out1", f"{K('F_nc')}.95", **ctl)
            b.net(K("C3"), f"{K('F_nc')}.96", f"{K('S0')}.in1", **ctl)
            b.net(K("C4"), f"{K('S0')}.out1", f"{K('S1')}.in1", f"{K('KM_a')}.13", **ctl)
            members = [f"{K('S1')}.out1", f"{K('KM_a')}.14", f"{K('KM')}.A1"]
            if f["H"]:
                b.dev(K("H"), cf, "lamp", x0 + 160, 520, f["H"], function=f"Marche {f['M']}")
                members.append(f"{K('H')}.A1")
            b.net(K("C5"), *members, **ctl)
            b.net(K("N"), f"{K('KM')}.A2", *([f"{K('H')}.A2"] if f["H"] else []), f"{csrc}.N", **{**ctl, "function": "Neutre"})
        b.note(f"{span} : {len(feeders)} départ(s) {_fmt(kw)} kW sous {int(u)} V sur un folio de puissance commun "
               f"(une arrivée L1-L2-L3-PE) -> In ≈ {_fmt(current)} A par moteur, section indicative {section} mm² Cu. "
               f"L'arrivée commune doit être dimensionnée pour la somme des départs (≈ {_fmt(current * len(feeders))} A). "
               f"Prédimensionnement à vérifier (IEC 60364-5-52 / NF C 15-100).",
               en=f"{span}: {len(feeders)} feeder(s) {_en(kw)} kW at {int(u)} V on a shared power folio "
                  f"(one L1-L2-L3-PE supply) -> In ≈ {_en(current)} A per motor, indicative cross-section {section} mm² Cu. "
                  f"The shared supply must be sized for the sum of the feeders (≈ {_en(current * len(feeders))} A). "
                  f"Preliminary sizing to be checked (IEC 60364-5-52 / NF C 15-100).")
    return b.spec


def recipe_dol_starter(p, refs):
    if p.get("layout") == "grouped":
        return recipe_dol_grouped(p, refs)
    b = Builder("dol_starter")
    for i in range(1, p["count"] + 1):
        r = _motor_power_folio(b, refs, i, p, reversing=False)
        b.spec.devices = [_suffix(d, i) for d in b.spec.devices]
        b.spec.nets = [_suffix_net(n, i) for n in b.spec.nets]
        cv, color = p["control"]
        ctl = dict(function="Commande", tension_protocol=cv, conductor_color=color, conductor_section="1.5" if "230" in cv else "0.75")
        fol = b.folio(f"control{i}", f"Commande {r['M']}")
        Q2, S0, S1 = refs.next("Q"), refs.next("S"), refs.next("S")
        b.dev("CSRC", fol, "source_1ph_n", 60, 90)
        b.dev("Q2", fol, "cb_1p", 160, 140, Q2, function="Protection commande")
        b.dev("F_nc", fol, "thermal_nc", 160, 230, master=f"F#{i}")
        b.dev("S0", fol, "pb_nc", 160, 320, S0, function="Arrêt")
        b.dev("S1", fol, "pb_no", 160, 410, S1, function="Marche")
        b.dev("KM_a", fol, "aux_no", 240, 410, master=f"KM#{i}")
        b.dev("KM", fol, "coil", 160, 520, r["KM"], function=f"Contacteur {r['M']}")
        b.net("C1", "CSRC.L", "Q2.in1", **ctl)
        b.net("C2", "Q2.out1", "F_nc.95", **ctl)
        b.net("C3", "F_nc.96", "S0.in1", **ctl)
        b.net("C4", "S0.out1", "S1.in1", "KM_a.13", **ctl)
        members = ["S1.out1", "KM_a.14", "KM.A1"]
        if p["pilot_lamp"]:
            H = refs.next("H")
            b.dev("H", fol, "lamp", 320, 520, H, function=f"Marche {r['M']}")
            members.append("H.A1")
        b.net("C5", *members, **ctl)
        b.net("N", "KM.A2", *(["H.A2"] if p["pilot_lamp"] else []), "CSRC.N", **{**ctl, "function": "Neutre"})
        b.spec.devices = [_suffix(d, i) for d in b.spec.devices]
        b.spec.nets = [_suffix_net(n, i) for n in b.spec.nets]
    return b.spec


def recipe_reversing_starter(p, refs):
    if p.get("layout") == "grouped":
        raise QetParseError("invalid parameter layout: 'grouped' is only available for dol_starter for now")
    b = Builder("reversing_starter")
    for i in range(1, p["count"] + 1):
        r = _motor_power_folio(b, refs, i, p, reversing=True)
        b.spec.devices = [_suffix(d, i) for d in b.spec.devices]
        b.spec.nets = [_suffix_net(n, i) for n in b.spec.nets]
        cv, color = p["control"]
        ctl = dict(function="Commande", tension_protocol=cv, conductor_color=color, conductor_section="1.5" if "230" in cv else "0.75")
        fol = b.folio(f"control{i}", f"Commande {r['M']} (avant / arrière)")
        Q2, S0, S1, S2 = refs.next("Q"), refs.next("S"), refs.next("S"), refs.next("S")
        b.dev("CSRC", fol, "source_1ph_n", 60, 90)
        b.dev("Q2", fol, "cb_1p", 160, 140, Q2, function="Protection commande")
        b.dev("F_nc", fol, "thermal_nc", 160, 230, master=f"F#{i}")
        b.dev("S0", fol, "pb_nc", 160, 320, S0, function="Arrêt")
        b.dev("S1", fol, "pb_no", 160, 410, S1, function="Marche avant")
        b.dev("KM1_a", fol, "aux_no", 240, 410, master=f"KM#{i}")
        b.dev("S2", fol, "pb_no", 360, 410, S2, function="Marche arrière")
        b.dev("KM2_a", fol, "aux_no", 440, 410, master=f"KM2#{i}")
        b.dev("KM2_nc", fol, "aux_nc", 160, 500, master=f"KM2#{i}")
        b.dev("KM1_nc", fol, "aux_nc", 360, 500, master=f"KM#{i}")
        b.dev("KM", fol, "coil", 160, 590, r["KM"], function=f"{r['M']} avant")
        b.dev("KM2", fol, "coil", 360, 590, r["KM2"], function=f"{r['M']} arrière")
        b.net("C1", "CSRC.L", "Q2.in1", **ctl)
        b.net("C2", "Q2.out1", "F_nc.95", **ctl)
        b.net("C3", "F_nc.96", "S0.in1", **ctl)
        b.net("C4", "S0.out1", "S1.in1", "KM1_a.13", "S2.in1", "KM2_a.13", **ctl)
        b.net("C5", "S1.out1", "KM1_a.14", "KM2_nc.21", **ctl)   # interlock: KM2 NC in KM1's branch
        b.net("C6", "KM2_nc.22", "KM.A1", **ctl)
        b.net("C7", "S2.out1", "KM2_a.14", "KM1_nc.21", **ctl)   # interlock: KM1 NC in KM2's branch
        b.net("C8", "KM1_nc.22", "KM2.A1", **ctl)
        b.net("N", "KM.A2", "KM2.A2", "CSRC.N", **{**ctl, "function": "Neutre"})
        b.note(f"{r['KM']} / {r['KM2']} : verrouillage électrique par contacts NF croisés. "
               f"Un verrouillage mécanique entre les deux contacteurs est recommandé en complément.",
               en=f"{r['KM']} / {r['KM2']}: electrical interlock through crossed NC contacts. "
                  f"A mechanical interlock between the two contactors is also recommended.")
        b.spec.devices = [_suffix(d, i) for d in b.spec.devices]
        b.spec.nets = [_suffix_net(n, i) for n in b.spec.nets]
    return b.spec


def recipe_psu_24vdc(p, refs):
    b = Builder("psu_24vdc")
    fol = b.folio("psu", "Alimentation 24 VDC")
    Q, T, F, X = refs.next("Q"), refs.next("T"), refs.next("F"), refs.next_strip("X")
    ac = dict(function="Alimentation", tension_protocol="230VAC", conductor_section="1.5")
    dc = dict(function="24VDC", tension_protocol="24VDC", conductor_section="1.5")
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("Q", fol, "cb_2p", 200, 150, Q, function="Protection alimentation")
    b.dev("T", fol, "psu_acdc", 360, 300, T, function="Alimentation 24 VDC",
          description=f"Alimentation 230 VAC / 24 VDC {_fmt(p['psu_current'])} A")
    b.dev("F", fol, "fuse_1p", 540, 330, F, function="Protection 24 VDC",
          comment=f"Calibre indicatif {_fmt(p['psu_current'])} A (à vérifier)")
    b.dev("X1", fol, "terminal", 540, 450, f"{X}:1", function="+24V")
    b.dev("X2", fol, "terminal", 440, 450, f"{X}:2", function="0V")
    b.net("L", "SRC.L", "Q.in1", conductor_color="BN", **ac)
    b.net("N", "SRC.N", "Q.in2", conductor_color="BU", **{**ac, "function": "Neutre"})
    b.net("La", "Q.out1", "T.L", conductor_color="BN", **ac)
    b.net("Na", "Q.out2", "T.N", conductor_color="BU", **{**ac, "function": "Neutre"})
    b.net("P24a", "T.L+", "F.in1", conductor_color="BU", **dc)
    b.net("P24", "F.out1", "X1.in1", conductor_color="BU", **dc)
    b.net("M0V", "T.L-", "X2.in1", conductor_color="WHBU", **{**dc, "function": "0V"})
    b.note("Couleurs 24 VDC : bleu foncé (+) / blanc-bleu (0 V), convention usuelle — à adapter au cahier des charges.",
           en="24 VDC colours: dark blue (+) / white-blue (0 V), usual convention — adapt to the specification.")
    return b.spec


def recipe_lighting(p, refs):
    b = Builder("lighting")
    fol = b.folio("light", p.get("title") or "Éclairage")
    Q, S = refs.next("Q"), refs.next("S")
    c = dict(function="Éclairage", tension_protocol="230VAC", conductor_section="1.5")
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("Q", fol, "cb_1pn", 200, 150, Q, function="Protection éclairage")
    b.dev("S", fol, "switch", 170, 280, S, function="Commande éclairage")
    lamps = []
    for k in range(p["lamps"]):
        key = f"H{k + 1}"
        b.dev(key, fol, "lamp", 280 + 80 * k, 400, refs.next("H"), function="Éclairage")
        lamps.append(key)
    b.net("L", "SRC.L", "Q.L_in", conductor_color="BN", **c)
    b.net("N", "SRC.N", "Q.N_in", conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("Lq", "Q.L_out", "S.in1", conductor_color="BN", **c)
    b.net("Ls", "S.out1", *[f"{h}.A1" for h in lamps], conductor_color="BN", **c)
    b.net("Nq", "Q.N_out", *[f"{h}.A2" for h in lamps], conductor_color="BU", **{**c, "function": "Neutre"})
    return b.spec


def _suffix(d: DeviceSpec, i: int) -> DeviceSpec:
    """Make keys unique per motor (KM -> KM#1) once a motor's part is built."""
    if "#" not in d.key:
        d.key = f"{d.key}#{i}"
        d.folio = d.folio
    if d.master and "#" not in d.master:
        d.master = f"{d.master}#{i}"
    return d


def _suffix_net(n: NetSpec, i: int) -> NetSpec:
    if "#" not in n.name:
        n.name = f"{n.name}#{i}"
        n.members = [m if "#" in m.split(".")[0] else m.replace(".", f"#{i}.", 1) for m in n.members]
    return n


# ============================================================ registry


@dataclass(frozen=True)
class Recipe:
    id: str
    name: str
    description: str
    params: dict  # name -> {"type", "default", "description", ...}
    build: Callable
    normalize: Callable
    category: str = "other"   # catalog family (EtapX Catalog): motors, power, circuits, safety, automation...
    name_en: str = ""
    description_en: str = ""


def _motor_params(p):
    return {
        "power_kw": _num(p, "power_kw", 4.0, 0.09, 55.0),
        "voltage": _num(p, "voltage", 400, 200, 690),
        "count": _num(p, "count", 1, 1, 8, integer=True),
        "pilot_lamp": _bool(p, "pilot_lamp", True),
        "function": _str(p, "function", "Moteur"),
        "control": _control(p),
        "layout": _layout(p),
    }


def _layout(p):
    v = _str(p, "layout", "per_motor")
    if v not in ("per_motor", "grouped"):
        raise QetParseError("invalid parameter layout: 'per_motor' (2 folios per motor) or 'grouped' (4 motors per folio)")
    return v


_MOTOR_PARAM_DOC = {
    "power_kw": {"type": "number", "default": 4.0, "description": "Puissance moteur en kW (0,09 à 55)"},
    "voltage": {"type": "number", "default": 400, "description": "Tension réseau triphasé en V"},
    "count": {"type": "integer", "default": 1, "description": "Nombre de départs identiques (1 à 8), 2 folios chacun"},
    "control_voltage": {"type": "string", "default": "230VAC", "enum": list(CONTROL_VOLTAGES)},
    "pilot_lamp": {"type": "boolean", "default": True, "description": "Voyant de marche (direct seulement)"},
    "function": {"type": "string", "default": "Moteur", "description": "Fonction du moteur (ex. 'Pompe P1')"},
    "layout": {"type": "string", "default": "per_motor", "enum": ["per_motor", "grouped"],
               "description": "per_motor : 2 folios par moteur ; grouped : jusqu'à 4 moteurs sur UN folio de puissance "
                              "commun (une seule arrivée) et UN folio de commande (direct seulement)"},
}

RECIPES = {r.id: r for r in [
    Recipe("dol_starter", "Démarrage direct moteur triphasé",
           "Départ moteur direct (DOL): folio puissance (arrivée L1-L2-L3-PE, disjoncteur moteur Q, pôles KM, "
           "relais thermique F, moteur M) + folio commande 1 sens (Q commande, 95-96, arrêt NF, marche NO, "
           "auto-maintien 13-14, bobine KM, voyant). Renvois maître/esclave KM et F posés.",
           _MOTOR_PARAM_DOC, recipe_dol_starter, _motor_params, category="motors",
           name_en="Direct-on-line three-phase motor starter",
           description_en="DOL motor feeder: power folio (L1-L2-L3-PE supply, motor breaker Q, contactor poles KM, "
                          "overload relay F, motor M) + one-direction control folio (control breaker, 95-96, stop NC, "
                          "start NO, 13-14 self-hold, KM coil, pilot lamp). KM and F cross-references set."),
    Recipe("reversing_starter", "Inverseur de sens de marche",
           "Départ moteur 2 sens: 2 contacteurs (inversion L1/L3), verrouillage électrique par NF croisés, "
           "arrêt, marche avant, marche arrière, auto-maintiens.",
           {k: v for k, v in _MOTOR_PARAM_DOC.items() if k != "pilot_lamp"}, recipe_reversing_starter, _motor_params,
           category="motors", name_en="Reversing starter",
           description_en="Two-direction motor feeder: 2 contactors (L1/L3 swap), electrical interlock through crossed "
                          "NC contacts, stop, forward, reverse, self-holds."),
    Recipe("psu_24vdc", "Alimentation 24 VDC",
           "Arrivée 230 VAC, disjoncteur bipolaire, alimentation AC/DC, fusible sur le +24 V, bornier de sortie +24V / 0V.",
           {"psu_current": {"type": "number", "default": 5.0, "description": "Courant de l'alimentation en A"}},
           recipe_psu_24vdc, lambda p: {"psu_current": _num(p, "psu_current", 5.0, 0.5, 40.0)}, category="power",
           name_en="24 VDC power supply",
           description_en="230 VAC supply, two-pole breaker, AC/DC power supply, fuse on +24 V, +24V / 0V output terminals."),
    Recipe("lighting", "Circuit d'éclairage",
           "Disjoncteur 1P+N, interrupteur, 1 à 6 lampes en parallèle.",
           {"lamps": {"type": "integer", "default": 1, "description": "Nombre de lampes (1 à 6)"},
            "title": {"type": "string", "default": "Éclairage"}},
           recipe_lighting, lambda p: {"lamps": _num(p, "lamps", 1, 1, 6, integer=True),
                                       "title": _str(p, "title", "Éclairage")},
           category="circuits", name_en="Lighting circuit",
           description_en="1P+N breaker, switch, 1 to 6 lamps in parallel."),
]}

# v2 (EtapX Catalog): the wider set of standard circuits lives in recipes_extra.py
from .recipes_extra import _entries as _extra_entries  # noqa: E402  (needs the names above)

RECIPES.update({r.id: r for r in _extra_entries()})
# v3 (power distribution / backup: feeder, HVAC unit, UPS, transfer switch) lives in recipes_power.py
from .recipes_power import _entries as _power_entries  # noqa: E402

RECIPES.update({r.id: r for r in _power_entries()})
NAMES_EN.update({r.id: r.name_en for r in RECIPES.values() if r.name_en})


def get(recipe_id: str) -> Recipe:
    if recipe_id not in RECIPES:
        raise QetParseError(f"unknown recipe: {recipe_id} (known: {', '.join(RECIPES)})")
    return RECIPES[recipe_id]


def build(recipe_id: str, params: dict, used_labels: set) -> CircuitSpec:
    r = get(recipe_id)
    unknown = set(params) - set(r.params)
    if unknown:
        raise QetParseError(f"invalid parameter(s) for {recipe_id}: {', '.join(sorted(unknown))}")
    return r.build(r.normalize(params), RefAllocator(used_labels))


def describe() -> list:
    return [{"id": r.id, "name": r.name, "description": r.description, "params": r.params, "category": r.category,
             "name_en": r.name_en or NAMES_EN.get(r.id, r.name), "description_en": r.description_en}
            for r in RECIPES.values()]
