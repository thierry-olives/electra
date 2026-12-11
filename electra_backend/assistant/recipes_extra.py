"""More standard circuits (EtapX Catalog, v2).

Same contract as recipes.py: each recipe is a pure function
``build(params, refs) -> CircuitSpec`` using the Builder, the symbol roles of
library.py and the indicative sizing helpers. Registered into
recipes.RECIPES at the end of recipes.py.

Conventions kept from v1:
  * power folios read top -> bottom: supply, protection, switching, load;
  * control folios are ladders: supply + control breaker at the top, one
    column per rung, coils at the bottom, neutral / 0 V back to the supply;
  * master/slave cross-references for every contact of a coil / overload;
  * sizing values are indicative (comments "à vérifier"), never a
    compliance statement -- see recipes.py's docstring.

Safety-related circuits (emergency stop) are drawn as a functional starting
point only: the real safety function must be designed and validated
(ISO 13849-1 / IEC 62061, IEC 60204-1), typically with a certified safety
relay. The recipe says so in its notes.
"""

from __future__ import annotations

import math

from qet_parser.model import QetParseError

from .recipes import (COS_PHI, EFFICIENCY, Builder, _bool, _control, _en, _fmt, _num, _str, motor_current,
                      section_for)

# --------------------------------------------------------------- helpers


def _ctl_props(p):
    cv, color = p["control"]
    return dict(function="Commande", tension_protocol=cv, conductor_color=color,
                conductor_section="1.5" if "230" in cv else "0.75")


def _neutral(ctl):
    return {**ctl, "function": "Neutre"}


def _ctl_head(b, fol, refs, label="Protection commande"):
    """Control supply (L / N) + control breaker at the top of a ladder."""
    Q2 = refs.next("Q")
    b.dev("CSRC", fol, "source_1ph_n", 60, 90)
    b.dev("Q2", fol, "cb_1p", 160, 140, Q2, function=label)
    return Q2


def _power_note(b, M, kw, u, current, section, extra_fr="", extra_en=""):
    b.note(f"{M} : {_fmt(kw)} kW sous {int(u)} V -> In ≈ {_fmt(current)} A (cos φ {COS_PHI}, η {EFFICIENCY}), "
           f"section indicative {section} mm² Cu.{extra_fr} Prédimensionnement à vérifier "
           f"(mode de pose, longueur, chute de tension, IEC 60364-5-52 / NF C 15-100).",
           en=f"{M}: {_en(kw)} kW at {int(u)} V -> In ≈ {_en(current)} A (cos φ {COS_PHI}, η {EFFICIENCY}), "
              f"indicative cross-section {section} mm² Cu.{extra_en} Preliminary sizing to be checked "
              f"(installation method, length, voltage drop, IEC 60364-5-52 / NF C 15-100).")


def _ph(u, section):
    return dict(function="Puissance", tension_protocol=f"{int(u)}VAC", conductor_section=section)


def _supply_3ph(b, fol, Qdev, ph):
    b.dev("SRC", fol, "source_3ph_pe", 60, 60)
    b.net("L1", "SRC.L1", f"{Qdev}.in1", conductor_color="BK", **ph)
    b.net("L2", "SRC.L2", f"{Qdev}.in2", conductor_color="BN", **ph)
    b.net("L3", "SRC.L3", f"{Qdev}.in3", conductor_color="GY", **ph)


def single_phase_current(power_w: float, voltage: float = 230.0, cos_phi: float = 1.0) -> float:
    return power_w / (voltage * cos_phi)


# ============================================================ motors


def recipe_star_delta(p, refs):
    """Star-delta starter: line KM1, star KM2, delta KM3, on-delay timer KT."""
    b = Builder("star_delta_starter")
    kw, u = p["power_kw"], p["voltage"]
    current = motor_current(kw, u)
    # F sits between KM1 and the motor, and KM3 (delta) is tapped DOWNSTREAM of F: in delta F
    # carries the full line current, so it is set to In (not In/√3, which would trip at nominal load)
    section = section_for(current)
    M, Q, F, KM1 = refs.next("M"), refs.next("Q"), refs.next("F"), refs.next("KM")
    KM2, KM3 = refs.next("KM"), refs.next("KM")
    ph = _ph(u, section)
    fol = b.folio("power", f"Puissance {M} (étoile-triangle)")
    b.dev("Q", fol, "motor_cb_3p", 240, 150, Q, function="Protection moteur",
          comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)", description=f"Disjoncteur moteur {M}")
    _supply_3ph(b, fol, "Q", ph)
    b.dev("KM1c", fol, "contactor_power_3p", 240, 250, master="KM1")
    b.dev("F", fol, "thermal_relay_3p", 220, 330, F, function="Protection surcharge",
          comment=f"Réglage indicatif In ≈ {_fmt(current)} A (courant de ligne, à vérifier)")
    b.dev("KM3c", fol, "contactor_power_3p", 460, 450, master="KM3")
    b.dev("M", fol, "motor_6t", 240, 540, M, function=p["function"],
          description=f"Moteur {_fmt(kw)} kW {int(u)} V couplage triangle - In ≈ {_fmt(current)} A (indicatif)")
    b.dev("KM2c", fol, "contactor_power_3p", 700, 610, master="KM2")
    for n in (1, 2, 3):
        b.net(f"P{n}a", f"Q.out{n}", f"KM1c.in{n}", **ph)
        b.net(f"P{n}b", f"KM1c.out{n}", f"F.in{n}", **ph)
    # line side of the windings, also feeding the delta contactor
    b.net("P1c", "F.out1", "KM3c.in1", "M.U1", lane=380, **ph)
    b.net("P2c", "F.out2", "KM3c.in2", "M.V1", lane=390, **ph)
    b.net("P3c", "F.out3", "KM3c.in3", "M.W1", lane=400, **ph)
    # delta: U1-W2, V1-U2, W1-V2 through KM3; star point through KM2
    b.net("D1", "KM3c.out1", "M.W2", "KM2c.in3", lane=566, **ph)
    b.net("D2", "KM3c.out2", "M.U2", "KM2c.in1", lane=574, **ph)
    b.net("D3", "KM3c.out3", "M.V2", "KM2c.in2", lane=582, **ph)
    b.net("Y", "KM2c.out1", "KM2c.out2", "KM2c.out3", lane=645, **ph)  # star point, drawn below the poles
    b.net("PE", "SRC.PE", "M.PE", function="PE", conductor_color="GNYE", conductor_section=section,
          via=[(330, 90), (330, 529)])

    cf = b.folio("control", f"Commande {M} (étoile-triangle)")
    ctl = _ctl_props(p)
    _ctl_head(b, cf, refs)
    S0, S1, KT = refs.next("S"), refs.next("S"), refs.next("KT")
    b.dev("F_nc", cf, "thermal_nc", 160, 210, master="F")
    b.dev("S0", cf, "pb_nc", 160, 280, S0, function="Arrêt")
    b.dev("S1", cf, "pb_no", 160, 360, S1, function="Marche")
    b.dev("KM1_a", cf, "aux_no", 240, 360, master="KM1")
    b.dev("KM1", cf, "coil", 160, 570, KM1, function=f"Ligne {M}")
    b.dev("KT", cf, "timer_coil", 300, 570, KT, function="Temporisation étoile -> triangle",
          comment=f"Réglage indicatif {_fmt(p['delay_s'])} s (à ajuster à la mise en service)")
    b.dev("KT_nc", cf, "aux_nc_delay", 440, 425, master="KT")
    b.dev("KM3_nc", cf, "aux_nc", 440, 495, master="KM3")
    b.dev("KM2", cf, "coil", 440, 570, KM2, function=f"Étoile {M}")
    b.dev("KT_no", cf, "aux_no_delay", 580, 425, master="KT")
    b.dev("KM2_nc", cf, "aux_nc", 580, 495, master="KM2")
    b.dev("KM3", cf, "coil", 580, 570, KM3, function=f"Triangle {M}")
    b.net("C1", "CSRC.L", "Q2.in1", **ctl)
    b.net("C2", "Q2.out1", "F_nc.95", **ctl)
    b.net("C3", "F_nc.96", "S0.in1", **ctl)
    b.net("C4", "S0.out1", "S1.in1", "KM1_a.13", **ctl)
    b.net("C5", "S1.out1", "KM1_a.14", "KM1.A1", "KT.A1", "KT_nc.55", "KT_no.67", lane=395, **ctl)
    b.net("C6", "KT_nc.56", "KM3_nc.21", **ctl)
    b.net("C7", "KM3_nc.22", "KM2.A1", **ctl)
    b.net("C8", "KT_no.68", "KM2_nc.21", **ctl)
    b.net("C9", "KM2_nc.22", "KM3.A1", **ctl)
    members = ["KM1.A2", "KT.A2", "KM2.A2", "KM3.A2"]
    if p["pilot_lamp"]:
        H = refs.next("H")
        b.dev("H", cf, "lamp", 720, 570, H, function=f"Marche {M}")
        b.net("C10", "KM3.A1", "H.A1", **ctl)
        members.append("H.A2")
    b.net("N", *members, "CSRC.N", lane=640, **_neutral(ctl))
    _power_note(b, M, kw, u, current, section,
                f" Relais thermique en ligne, en amont de la prise du contacteur triangle : il voit le courant de "
                f"ligne, réglage In ≈ {_fmt(current)} A (et non In/√3).",
                f" Overload relay in the line, upstream of the delta contactor's tap: it carries the line current, "
                f"set to In ≈ {_en(current)} A (not In/√3).")
    b.note(f"{KM2} (étoile) / {KM3} (triangle) : verrouillage électrique par NF croisés ; un verrouillage mécanique "
           f"est recommandé. Le moteur doit être prévu pour un couplage triangle sous {int(u)} V.",
           en=f"{KM2} (star) / {KM3} (delta): electrical interlock through crossed NC contacts; a mechanical interlock "
              f"is recommended. The motor must be rated for delta connection at {int(u)} V.")
    return b.spec


def recipe_two_speed(p, refs):
    """Dahlander two-speed motor: low speed KM1, high speed KM2 + star bridge KM3."""
    b = Builder("two_speed_dahlander")
    kw, u = p["power_kw"], p["voltage"]
    current = motor_current(kw, u)  # high speed rating
    low = motor_current(p["power_low_kw"], u)
    section = section_for(current)
    M, Q = refs.next("M"), refs.next("Q")
    F1, F2 = refs.next("F"), refs.next("F")
    KM1, KM2, KM3 = refs.next("KM"), refs.next("KM"), refs.next("KM")
    ph = _ph(u, section)
    fol = b.folio("power", f"Puissance {M} (2 vitesses)")
    b.dev("Q", fol, "motor_cb_3p", 240, 150, Q, function="Protection moteur",
          comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)")
    _supply_3ph(b, fol, "Q", ph)
    b.dev("KM1c", fol, "contactor_power_3p", 240, 270, master="KM1")
    b.dev("KM2c", fol, "contactor_power_3p", 460, 270, master="KM2")
    b.dev("F1", fol, "thermal_relay_3p", 220, 350, F1, function="Surcharge petite vitesse",
          comment=f"Réglage indicatif {_fmt(low)} A (à vérifier)")
    b.dev("F2", fol, "thermal_relay_3p", 440, 350, F2, function="Surcharge grande vitesse",
          comment=f"Réglage indicatif {_fmt(current)} A (à vérifier)")
    b.dev("M", fol, "motor_dahlander", 240, 540, M, function=p["function"],
          description=f"Moteur Dahlander {_fmt(p['power_low_kw'])} / {_fmt(kw)} kW {int(u)} V (indicatif)")
    b.dev("KM3c", fol, "contactor_power_3p", 680, 470, master="KM3")
    for n, lane in ((1, 215), (2, 225), (3, 235)):
        b.net(f"P{n}a", f"Q.out{n}", f"KM1c.in{n}", f"KM2c.in{n}", lane=lane, **ph)
        b.net(f"P{n}b", f"KM1c.out{n}", f"F1.in{n}", **ph)
        b.net(f"P{n}c", f"KM2c.out{n}", f"F2.in{n}", **ph)
    # low speed on 1U 1V 1W; in high speed KM3 shorts 1U 1V 1W (star point)
    b.net("LS1", "F1.out1", "M.1U", "KM3c.in1", lane=410, **ph)
    b.net("LS2", "F1.out2", "M.1V", "KM3c.in2", lane=420, **ph)
    b.net("LS3", "F1.out3", "M.1W", "KM3c.in3", lane=430, **ph)
    b.net("Y", "KM3c.out1", "KM3c.out2", "KM3c.out3", lane=505, **ph)  # star bridge, drawn below the poles
    b.net("HS1", "F2.out1", "M.2U", lane=590, **ph)
    b.net("HS2", "F2.out2", "M.2V", lane=600, **ph)
    b.net("HS3", "F2.out3", "M.2W", lane=610, **ph)
    b.net("PE", "SRC.PE", "M.PE", function="PE", conductor_color="GNYE", conductor_section=section,
          via=[(330, 90), (330, 529)])

    cf = b.folio("control", f"Commande {M} (2 vitesses)")
    ctl = _ctl_props(p)
    _ctl_head(b, cf, refs)
    S0, S1, S2 = refs.next("S"), refs.next("S"), refs.next("S")
    b.dev("F1_nc", cf, "thermal_nc", 160, 210, master="F1")
    b.dev("F2_nc", cf, "thermal_nc", 160, 270, master="F2")
    b.dev("S0", cf, "pb_nc", 160, 330, S0, function="Arrêt")
    b.dev("S1", cf, "pb_no", 160, 420, S1, function="Petite vitesse")
    b.dev("KM1_a", cf, "aux_no", 240, 420, master="KM1")
    b.dev("S2", cf, "pb_no", 380, 420, S2, function="Grande vitesse")
    b.dev("KM2_a", cf, "aux_no", 460, 420, master="KM2")
    b.dev("KM2_nc", cf, "aux_nc", 160, 490, master="KM2")
    b.dev("KM1_nc", cf, "aux_nc", 380, 490, master="KM1")
    b.dev("KM1", cf, "coil", 160, 570, KM1, function=f"{M} petite vitesse")
    b.dev("KM2", cf, "coil", 380, 570, KM2, function=f"{M} grande vitesse")
    b.dev("KM3", cf, "coil", 520, 570, KM3, function=f"{M} pont étoile grande vitesse")
    b.net("C1", "CSRC.L", "Q2.in1", **ctl)
    b.net("C2", "Q2.out1", "F1_nc.95", **ctl)
    b.net("C3", "F1_nc.96", "F2_nc.95", **ctl)
    b.net("C4", "F2_nc.96", "S0.in1", **ctl)
    b.net("C5", "S0.out1", "S1.in1", "KM1_a.13", "S2.in1", "KM2_a.13", lane=380, **ctl)
    b.net("C6", "S1.out1", "KM1_a.14", "KM2_nc.21", **ctl)
    b.net("C7", "KM2_nc.22", "KM1.A1", **ctl)
    b.net("C8", "S2.out1", "KM2_a.14", "KM1_nc.21", **ctl)
    b.net("C9", "KM1_nc.22", "KM2.A1", "KM3.A1", **ctl)
    b.net("N", "KM1.A2", "KM2.A2", "KM3.A2", "CSRC.N", lane=640, **_neutral(ctl))
    _power_note(b, M, kw, u, current, section)
    b.note("Passage d'une vitesse à l'autre : appui sur Arrêt puis sur l'autre vitesse (verrouillage par NF croisés). "
           "Vérifier sur la plaque du moteur le couplage Dahlander (petite vitesse triangle, grande vitesse double étoile).",
           en="Changing speed: press Stop, then the other speed (crossed NC interlock). Check the Dahlander connection "
              "on the motor plate (low speed delta, high speed double star).")
    return b.spec


def recipe_vfd(p, refs):
    """Variable-frequency drive: breaker, optional line contactor, VFD, motor."""
    b = Builder("vfd_drive")
    kw, u = p["power_kw"], p["voltage"]
    current = motor_current(kw, u)
    section = section_for(current)
    M, Q, T = refs.next("M"), refs.next("Q"), refs.next("T")
    KM = refs.next("KM") if p["line_contactor"] else None
    ph = _ph(u, section)
    fol = b.folio("power", f"Puissance {M} (variateur)")
    b.dev("Q", fol, "cb_3p", 240, 150, Q, function="Protection variateur",
          comment="Calibre selon la notice du variateur (à vérifier)")
    _supply_3ph(b, fol, "Q", ph)
    feed = "Q"
    if KM:
        b.dev("KMc", fol, "contactor_power_3p", 240, 290, master="KM")
        for n in (1, 2, 3):
            b.net(f"P{n}a", f"Q.out{n}", f"KMc.in{n}", **ph)
        feed = "KMc"
    b.dev("T", fol, "vfd", 320, 420, T, function=f"Variateur {M}",
          description=f"Variateur de fréquence {_fmt(kw)} kW {int(u)} V (indicatif)")
    for n, port in ((1, "L1"), (2, "L2"), (3, "L3")):
        b.net(f"P{n}b", f"{feed}.out{n}", f"T.{port}", **ph)
    b.dev("M", fol, "motor_3ph", 560, 560, M, function=p["function"],
          description=f"Moteur {_fmt(kw)} kW {int(u)} V - In ≈ {_fmt(current)} A (indicatif)")
    for n, (a, m) in enumerate((("U", "U1"), ("V", "V1"), ("W", "W1")), 1):
        b.net(f"P{n}c", f"T.{a}", f"M.{m}", **{**ph, "cable": "câble blindé"})
    b.net("PE", "SRC.PE", "M.PE", function="PE", conductor_color="GNYE", conductor_section=section,
          via=[(700, 90), (700, 530), (581, 530)])
    if KM:
        cf = b.folio("control", f"Commande {M} (variateur)")
        ctl = _ctl_props(p)
        _ctl_head(b, cf, refs)
        S0, S1, H = refs.next("S"), refs.next("S"), refs.next("H")
        b.dev("S0", cf, "pb_nc", 160, 260, S0, function="Arrêt / mise hors tension variateur")
        b.dev("S1", cf, "pb_no", 160, 360, S1, function="Mise sous tension variateur")
        b.dev("KM_a", cf, "aux_no", 240, 360, master="KM")
        b.dev("KM", cf, "coil", 160, 500, KM, function=f"Contacteur de ligne {T}")
        b.dev("H", cf, "lamp", 320, 500, H, function=f"{T} sous tension")
        b.net("C1", "CSRC.L", "Q2.in1", **ctl)
        b.net("C2", "Q2.out1", "S0.in1", **ctl)
        b.net("C3", "S0.out1", "S1.in1", "KM_a.13", **ctl)
        b.net("C4", "S1.out1", "KM_a.14", "KM.A1", "H.A1", **ctl)
        b.net("N", "KM.A2", "H.A2", "CSRC.N", **_neutral(ctl))
    _power_note(b, M, kw, u, current, section)
    b.note("Marche / arrêt et consigne de vitesse par les bornes de commande du variateur (selon notice). "
           "Câble moteur blindé, blindage raccordé à 360° des deux côtés ; aucun organe de coupure entre variateur et "
           "moteur sans accord du constructeur ; filtre CEM et inductance de ligne selon la notice.",
           en="Run / stop and speed reference through the drive's control terminals (see its manual). "
              "Shielded motor cable, 360° shield bonding at both ends; no switching device between drive and motor "
              "without the manufacturer's approval; EMC filter and line choke as per the manual.")
    return b.spec


def recipe_single_phase_motor(p, refs):
    b = Builder("single_phase_motor")
    kw = p["power_kw"]
    current = kw * 1000.0 / (230.0 * COS_PHI * EFFICIENCY)
    section = section_for(current)
    M, Q, KM, S0, S1 = refs.next("M"), refs.next("Q"), refs.next("KM"), refs.next("S"), refs.next("S")
    fol = b.folio("motor1", f"Moteur monophasé {M}")
    pw = dict(function="Puissance", tension_protocol="230VAC", conductor_section=section)
    ctl = dict(function="Commande", tension_protocol="230VAC", conductor_color="RD", conductor_section="1.5")
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("Q", fol, "cb_1pn", 200, 150, Q, function="Protection moteur",
          comment=f"Calibre indicatif ≥ {_fmt(current)} A, courbe D (à vérifier)")
    b.dev("KMc", fol, "contactor_power_3p", 220, 300, master="KM")
    b.dev("M", fol, "motor_1ph", 230, 480, M, function=p["function"],
          description=f"Moteur monophasé {_fmt(kw)} kW 230 V - In ≈ {_fmt(current)} A (indicatif)")
    b.dev("S0", fol, "pb_nc", 460, 250, S0, function="Arrêt")
    b.dev("S1", fol, "pb_no", 460, 340, S1, function="Marche")
    b.dev("KM_a", fol, "aux_no", 540, 340, master="KM")
    b.dev("KM", fol, "coil", 460, 460, KM, function=f"Contacteur {M}")
    b.net("L", "SRC.L", "Q.L_in", conductor_color="BN", **pw)
    b.net("N", "SRC.N", "Q.N_in", conductor_color="BU", **{**pw, "function": "Neutre"})
    b.net("La", "Q.L_out", "KMc.in1", conductor_color="BN", **pw)
    b.net("Na", "Q.N_out", "KMc.in2", conductor_color="BU", **{**pw, "function": "Neutre"})
    b.net("Lm", "KMc.out1", "M.L", conductor_color="BN", **pw)
    b.net("Nm", "KMc.out2", "M.N", conductor_color="BU", **{**pw, "function": "Neutre"})
    b.net("C1", "Q.L_out", "S0.in1", **ctl)
    b.net("C2", "S0.out1", "S1.in1", "KM_a.13", **ctl)
    b.net("C3", "S1.out1", "KM_a.14", "KM.A1", **ctl)
    b.net("C4", "KM.A2", "Q.N_out", **_neutral(ctl))
    b.note(f"{M} : {_fmt(kw)} kW sous 230 V -> In ≈ {_fmt(current)} A, section indicative {section} mm² Cu. "
           "La protection contre les surcharges est assurée par le disjoncteur (ou une protection intégrée au moteur) : "
           "à vérifier selon la plaque du moteur.",
           en=f"{M}: {_en(kw)} kW at 230 V -> In ≈ {_en(current)} A, indicative cross-section {section} mm² Cu. "
              "Overload protection by the breaker (or a protection built into the motor): check against the motor plate.")
    return b.spec


def recipe_pump_level(p, refs):
    """Emptying pump: DOL power + Auto / 0 / Manu selector, high / low level floats."""
    from .recipes import _motor_power_folio  # shared power part of the DOL starter
    b = Builder("pump_level_control")
    q = dict(p, count=1)
    r = _motor_power_folio(b, refs, 1, q, reversing=False)
    cf = b.folio("control", f"Commande {r['M']} (niveaux)")
    ctl = _ctl_props(p)
    _ctl_head(b, cf, refs)
    S0, SA, B1, B2 = refs.next("S"), refs.next("S"), refs.next("B"), refs.next("B")
    b.dev("F_nc", cf, "thermal_nc", 160, 210, master="F")
    b.dev("S0", cf, "pb_nc", 160, 280, S0, function="Arrêt")
    b.dev("SA", cf, "selector_3pos", 160, 360, SA, function="Auto / 0 / Manu")
    b.dev("B1", cf, "level_no", 210, 440, B1, function="Niveau bas (fermé au-dessus)")
    b.dev("B2", cf, "level_no", 210, 510, B2, function="Niveau haut (démarrage)")
    b.dev("KM_a", cf, "aux_no", 290, 510, master="KM")
    b.dev("KM", cf, "coil", 420, 580, r["KM"], function=f"Contacteur {r['M']}")
    b.net("C1", "CSRC.L", "Q2.in1", **ctl)
    b.net("C2", "Q2.out1", "F_nc.95", **ctl)
    b.net("C3", "F_nc.96", "S0.in1", **ctl)
    b.net("C4", "S0.out1", "SA.M_in", "SA.A_in", lane=322, **ctl)
    b.net("C5", "SA.A_out", "B1.in1", **ctl)
    b.net("C6", "B1.out1", "B2.in1", "KM_a.13", **ctl)
    members = ["B2.out1", "KM_a.14", "KM.A1"]
    if p["pilot_lamp"]:
        H = refs.next("H")
        b.dev("H", cf, "lamp", 560, 580, H, function=f"Marche {r['M']}")
        members.append("H.A1")
    b.net("C7", *members, "SA.M_out", **ctl)
    b.net("N", "KM.A2", *(["H.A2"] if p["pilot_lamp"] else []), "CSRC.N", **_neutral(ctl))
    b.note("Mode Auto : la pompe démarre au niveau haut et s'arrête au niveau bas (auto-maintien entre les deux). "
           "Mode Manu : marche forcée sans contrôle de niveau — prévoir une sécurité manque d'eau si nécessaire.",
           en="Auto: the pump starts at the high level and stops at the low level (self-hold in between). "
              "Manual: forced run without level control — add a dry-run protection if needed.")
    return b.spec


# ============================================================ power / supply


def recipe_control_transformer(p, refs):
    b = Builder("control_transformer")
    prim, sec, va = p["primary"], p["secondary"], p["power_va"]
    fol = b.folio("tr", f"Transformateur de commande {prim}/{sec}")
    F1, T, F2, X = refs.next("F"), refs.next("T"), refs.next("F"), refs.next_strip("X")
    i1, i2 = va / float(prim[:-1]), va / float(sec[:-3])
    pr = dict(function="Primaire", tension_protocol=prim + "AC", conductor_section="1.5")
    sc = dict(function="Secondaire", tension_protocol=sec, conductor_section="1.5" if i2 > 6 else "0.75")
    b.dev("F1", fol, "fuse_2p", 200, 150, F1, function="Protection primaire",
          comment=f"Calibre indicatif ≈ {_fmt(i1 * 2)} A aM (pointe d'enclenchement, à vérifier)")
    if prim == "400V":
        b.dev("SRC", fol, "source_3ph_pe", 60, 60)
        b.net("L1", "SRC.L1", "F1.in1", conductor_color="BK", **pr)
        b.net("L2", "SRC.L2", "F1.in2", conductor_color="BN", **pr)
    else:
        b.dev("SRC", fol, "source_1ph_n", 60, 90)
        b.dev("PE", fol, "earth", 60, 520)
        b.net("L1", "SRC.L", "F1.in1", conductor_color="BN", **pr)
        b.net("L2", "SRC.N", "F1.in2", conductor_color="BU", **pr)
    b.dev("T", fol, "transformer_1ph", 200, 300, T, function="Transformateur de commande",
          description=f"Transformateur {prim} / {sec} {int(va)} VA (indicatif)")
    b.dev("F2", fol, "fuse_1p", 360, 420, F2, function="Protection secondaire",
          comment=f"Calibre indicatif ≈ {_fmt(i2)} A (à vérifier)")
    b.dev("X1", fol, "terminal", 360, 540, f"{X}:1", function=f"{sec} (L)")
    b.dev("X2", fol, "terminal", 200, 540, f"{X}:2", function=f"{sec} (0 / N)")
    b.net("P1", "F1.out1", "T.P1", **pr)
    b.net("P2", "F1.out2", "T.P2", **pr)
    b.net("S1", "T.S2", "F2.in1", **sc)
    b.net("S1b", "F2.out1", "X1.in1", **sc)
    b.net("S2", "T.S1", "X2.in1", **{**sc, "function": "0V"})
    b.net("PEt", "SRC.PE" if prim == "400V" else "PE.PE", "T.w1", function="PE", conductor_color="GNYE",
          conductor_section="2.5")
    b.note(f"Transformateur {prim}/{sec} {int(va)} VA : primaire ≈ {_fmt(i1)} A, secondaire ≈ {_fmt(i2)} A. "
           "Une borne du secondaire est généralement reliée au PE (IEC 60204-1 §9.4.3) — à confirmer selon le schéma "
           "des liaisons à la terre. Puissance à vérifier avec la somme des appels des bobines.",
           en=f"Transformer {prim}/{sec} {int(va)} VA: primary ≈ {_en(i1)} A, secondary ≈ {_en(i2)} A. "
              "One secondary terminal is usually bonded to PE (IEC 60204-1 §9.4.3) — confirm with the earthing system. "
              "Check the rating against the sum of the coils' inrush.")
    return b.spec


def recipe_main_incomer(p, refs):
    b = Builder("main_incomer")
    fol = b.folio("inc", "Arrivée générale")
    Q0, X = refs.next("Q"), refs.next_strip("X")
    ph = dict(function="Arrivée", tension_protocol="400VAC", conductor_section=p["section"])
    b.dev("Q0", fol, "cb_3p", 240, 160, Q0, function="Disjoncteur / interrupteur général",
          comment=f"Calibre {int(p['rating'])} A (à vérifier : Icc, sélectivité)")
    _supply_3ph(b, fol, "Q0", ph)
    xs = []
    for k, name in enumerate(("L1", "L2", "L3", "PE")):
        key = f"X{k + 1}"
        b.dev(key, fol, "terminal", 220 + 20 * k if k < 3 else 360, 320, f"{X}:{k + 1}", function=name)
        xs.append(key)
    b.net("D1", "Q0.out1", "X1.in1", conductor_color="BK", **ph)
    b.net("D2", "Q0.out2", "X2.in1", conductor_color="BN", **ph)
    b.net("D3", "Q0.out3", "X3.in1", conductor_color="GY", **ph)
    b.net("PE", "SRC.PE", "X4.in1", function="PE", conductor_color="GNYE", conductor_section=p["section"],
          via=[(360, 90)])
    b.note(f"Arrivée {int(p['rating'])} A, section indicative {p['section']} mm² Cu : à vérifier avec le courant de "
           "court-circuit présumé, la longueur et la sélectivité amont.",
           en=f"Incomer {int(p['rating'])} A, indicative cross-section {p['section']} mm² Cu: check against the "
              "prospective short-circuit current, length and upstream selectivity.")
    return b.spec


# ============================================================ final circuits


def recipe_sockets(p, refs):
    b = Builder("socket_circuit")
    fol = b.folio("sock", p.get("title") or "Prises de courant")
    QR, Q = refs.next("Q"), refs.next("Q")
    rating = int(p["rating"])
    sec = "2.5" if rating <= 20 else "4"
    c = dict(function="Prises", tension_protocol="230VAC", conductor_section=sec)
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("PE", fol, "earth", 60, 560)
    b.dev("QR", fol, "rcd_2p", 200, 150, QR, function="Protection différentielle 30 mA",
          comment="Interrupteur différentiel 30 mA type A (à vérifier)")
    b.dev("Q", fol, "cb_1pn", 200, 290, Q, function="Protection prises", comment=f"Calibre {rating} A")
    b.net("L", "SRC.L", "QR.L_in", conductor_color="BN", **c)
    b.net("N", "SRC.N", "QR.N_in", conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("La", "QR.L_out", "Q.L_in", conductor_color="BN", **c)
    b.net("Na", "QR.N_out", "Q.N_in", conductor_color="BU", **{**c, "function": "Neutre"})
    socks = []
    for k in range(p["count"]):
        key = f"XS{k + 1}"
        b.dev(key, fol, "socket_1ph", 330 + 90 * k, 440, refs.next("XS"), function=f"Prise {rating} A")
        socks.append(key)
    b.net("Ls", "Q.L_out", *[f"{s}.L" for s in socks], conductor_color="BN", lane=380, **c)
    b.net("Ns", "Q.N_out", *[f"{s}.N" for s in socks], conductor_color="BU", lane=395, **{**c, "function": "Neutre"})
    b.net("PEs", "PE.PE", *[f"{s}.PE" for s in socks], function="PE", conductor_color="GNYE", conductor_section=sec)
    b.note(f"Circuit prises {rating} A : section indicative {sec} mm² Cu, protection différentielle 30 mA obligatoire "
           "(NF C 15-100 / IEC 60364-4-41). Nombre de prises par circuit selon la norme applicable.",
           en=f"Socket circuit {rating} A: indicative cross-section {sec} mm² Cu, 30 mA RCD protection required "
              "(IEC 60364-4-41). Number of outlets per circuit as per the applicable standard.")
    return b.spec


def recipe_socket_3ph(p, refs):
    b = Builder("socket_3ph")
    fol = b.folio("s3", p.get("title") or "Prise triphasée")
    Q, XS = refs.next("Q"), refs.next("XS")
    rating = int(p["rating"])
    sec = "2.5" if rating <= 16 else "6"
    c = dict(function="Prise 400V", tension_protocol="400VAC", conductor_section=sec)
    b.dev("Q", fol, "cb_3p", 240, 160, Q, function="Protection prise", comment=f"Calibre {rating} A")
    _supply_3ph(b, fol, "Q", c)
    b.dev("XS", fol, "socket_tri", 260, 340, XS, function=f"Prise 3P+T {rating} A")
    b.net("L1s", "Q.out1", "XS.L1", conductor_color="BK", **c)
    b.net("L2s", "Q.out2", "XS.L2", conductor_color="BN", **c)
    b.net("L3s", "Q.out3", "XS.L3", conductor_color="GY", **c)
    b.net("PE", "SRC.PE", "XS.PE", function="PE", conductor_color="GNYE", conductor_section=sec,
          via=[(360, 90), (360, 380)])
    b.note(f"Prise 3P+T {rating} A, section indicative {sec} mm² Cu. Protection différentielle 30 mA requise pour "
           "les prises ≤ 32 A (IEC 60364-4-41) : ajouter un dispositif différentiel 4P en amont.",
           en=f"3P+E socket {rating} A, indicative cross-section {sec} mm² Cu. 30 mA RCD protection required for "
              "sockets ≤ 32 A (IEC 60364-4-41): add a 4-pole RCD upstream.")
    return b.spec


def recipe_lighting_impulse(p, refs):
    b = Builder("lighting_impulse")
    fol = b.folio("li", p.get("title") or "Éclairage par télérupteur")
    Q, KL = refs.next("Q"), refs.next("KL")
    c = dict(function="Éclairage", tension_protocol="230VAC", conductor_section="1.5")
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("Q", fol, "cb_1pn", 200, 150, Q, function="Protection éclairage")
    b.net("L", "SRC.L", "Q.L_in", conductor_color="BN", **c)
    b.net("N", "SRC.N", "Q.N_in", conductor_color="BU", **{**c, "function": "Neutre"})
    btns = []
    for k in range(p["buttons"]):
        key = f"S{k + 1}"
        b.dev(key, fol, "pb_no", 160 + 80 * k, 300, refs.next("S"), function="Bouton poussoir éclairage")
        btns.append(key)
    xk = 160 + 80 * len(btns) + 40
    b.dev("KL", fol, "impulse_relay", 200, 430, KL, function="Télérupteur éclairage")
    b.dev("KL_c", fol, "aux_no", xk, 300, master="KL")
    lamps = []
    for k in range(p["lamps"]):
        key = f"H{k + 1}"
        b.dev(key, fol, "lamp", xk + 80 * k, 430, refs.next("H"), function="Éclairage")
        lamps.append(key)
    b.net("Lb", "Q.L_out", *[f"{s}.in1" for s in btns], conductor_color="BN", lane=240, **c)
    b.net("Lk", *[f"{s}.out1" for s in btns], "KL.A1", conductor_color="OG", lane=370, **c)
    b.net("Lc", f"{btns[-1]}.in1", "KL_c.13", conductor_color="BN", lane=240, **c)
    b.net("Lh", "KL_c.14", *[f"{h}.A1" for h in lamps], conductor_color="BN", **c)
    b.net("Nk", "Q.N_out", "KL.A2", conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("Nh", "KL.A2", *[f"{h}.A2" for h in lamps], conductor_color="BU", lane=480, **{**c, "function": "Neutre"})
    return b.spec


def recipe_heating(p, refs):
    b = Builder("heating_thermostat")
    n, pw = p["heaters"], p["power_w"]
    total = n * pw
    current = single_phase_current(total)
    section = section_for(current)
    fol = b.folio("heat", p.get("title") or "Chauffage")
    Q, KM, B = refs.next("Q"), refs.next("KM"), refs.next("B")
    c = dict(function="Chauffage", tension_protocol="230VAC", conductor_section=section)
    ctl = dict(function="Commande", tension_protocol="230VAC", conductor_color="RD", conductor_section="1.5")
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("Q", fol, "cb_1pn", 200, 150, Q, function="Protection chauffage",
          comment=f"Calibre indicatif ≥ {_fmt(current)} A (à vérifier)")
    b.dev("KMc", fol, "contactor_power_3p", 220, 300, master="KM")
    heaters = []
    for k in range(n):
        key = f"E{k + 1}"
        b.dev(key, fol, "heater", 260, 430 + 50 * k, refs.next("E"), function="Résistance chauffante",
              description=f"{int(pw)} W 230 V (indicatif)")
        heaters.append(key)
    b.dev("B", fol, "thermostat_no", 460, 300, B, function="Thermostat d'ambiance")
    b.dev("KM", fol, "coil", 460, 430, KM, function="Contacteur chauffage")
    b.net("L", "SRC.L", "Q.L_in", conductor_color="BN", **c)
    b.net("N", "SRC.N", "Q.N_in", conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("La", "Q.L_out", "KMc.in1", conductor_color="BN", **c)
    b.net("Na", "Q.N_out", "KMc.in2", conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("Le", "KMc.out1", *[f"{h}.a" for h in heaters], conductor_color="BN", **c)
    b.net("Ne", "KMc.out2", *[f"{h}.b" for h in heaters], conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("C1", "Q.L_out", "B.in1", **ctl)
    b.net("C2", "B.out1", "KM.A1", **ctl)
    b.net("C3", "KM.A2", "Q.N_out", **_neutral(ctl))
    b.note(f"{n} × {int(pw)} W = {int(total)} W sous 230 V -> I ≈ {_fmt(current)} A, section indicative {section} mm² Cu "
           "(à vérifier). Prévoir un limiteur de température de sécurité si l'application l'exige.",
           en=f"{n} × {int(pw)} W = {int(total)} W at 230 V -> I ≈ {_en(current)} A, indicative cross-section {section} mm² Cu "
              "(to be checked). Add a safety temperature limiter if the application requires it.")
    return b.spec


def recipe_cabinet_fan(p, refs):
    b = Builder("cabinet_fan")
    fol = b.folio("fan", "Ventilation d'armoire")
    Q, B, M = refs.next("Q"), refs.next("B"), refs.next("M")
    c = dict(function="Ventilation", tension_protocol="230VAC", conductor_section="1.5")
    b.dev("SRC", fol, "source_1ph_n", 60, 110)
    b.dev("Q", fol, "cb_1pn", 200, 150, Q, function="Protection ventilation")
    b.dev("B", fol, "thermostat_no", 195, 300, B, function="Thermostat ventilation",
          comment=f"Consigne indicative {int(p['setpoint'])} °C")
    b.dev("M", fol, "motor_1ph", 210, 460, M, function="Ventilateur d'armoire")
    b.net("L", "SRC.L", "Q.L_in", conductor_color="BN", **c)
    b.net("N", "SRC.N", "Q.N_in", conductor_color="BU", **{**c, "function": "Neutre"})
    b.net("Lt", "Q.L_out", "B.in1", conductor_color="BN", **c)
    b.net("Lm", "B.out1", "M.L", conductor_color="BN", **c)
    b.net("Nm", "Q.N_out", "M.N", conductor_color="BU", **{**c, "function": "Neutre"})
    return b.spec


# ============================================================ safety / signalling


def recipe_emergency_stop(p, refs):
    b = Builder("emergency_stop")
    fol = b.folio("au", "Arrêt d'urgence")
    ctl = _ctl_props(p)
    _ctl_head(b, fol, refs)
    stops = []
    y = 230
    for k in range(p["count"]):
        key = f"AU{k + 1}"
        b.dev(key, fol, "estop", 160, y, refs.next("S"), function=f"Arrêt d'urgence {k + 1}")
        stops.append(key)
        y += 80
    SR, KA, H = refs.next("S"), refs.next("KA"), refs.next("H")
    b.dev("SR", fol, "pb_no", 160, y, SR, function="Réarmement")
    b.dev("KA_a", fol, "aux_no", 240, y, master="KA")
    b.dev("KA", fol, "relay_coil", 160, y + 110, KA, function="Relais d'arrêt d'urgence")
    b.dev("KA_nc", fol, "aux_nc", 420, y, master="KA")
    b.dev("H", fol, "lamp", 420, y + 110, H, function="Arrêt d'urgence déclenché")
    b.net("C1", "CSRC.L", "Q2.in1", **ctl)
    b.net("C2", "Q2.out1", f"{stops[0]}.11", "KA_nc.21", lane=190, **ctl)
    for a, c in zip(stops, stops[1:]):
        b.net(f"C_{a}", f"{a}.12", f"{c}.11", **ctl)
    b.net("C3", f"{stops[-1]}.12", "SR.in1", "KA_a.13", **ctl)
    b.net("C4", "SR.out1", "KA_a.14", "KA.A1", **ctl)
    b.net("C5", "KA_nc.22", "H.A1", **ctl)
    b.net("N", "KA.A2", "H.A2", "CSRC.N", **_neutral(ctl))
    b.note("Schéma fonctionnel de principe uniquement. Une fonction d'arrêt d'urgence doit être conçue et validée "
           "selon l'appréciation du risque (ISO 13849-1 / IEC 62061, IEC 60204-1 §10.7), en général avec un module de "
           "sécurité certifié à canaux redondants. Les contacts de KA coupent les bobines des contacteurs de puissance.",
           en="Functional principle only. An emergency-stop function must be designed and validated from the risk "
              "assessment (ISO 13849-1 / IEC 62061, IEC 60204-1 §10.7), usually with a certified dual-channel safety "
              "relay. KA's contacts break the power contactors' coils.")
    return b.spec


def recipe_fault_alarm(p, refs):
    b = Builder("fault_alarm")
    fol = b.folio("al", "Signalisation de défaut")
    ctl = _ctl_props(p)
    _ctl_head(b, fol, refs)
    SF, SK, KA, H, P = refs.next("S"), refs.next("S"), refs.next("KA"), refs.next("H"), refs.next("P")
    b.dev("SF", fol, "switch", 160, 230, SF, function="Contact de défaut (à raccorder)")
    b.dev("H", fol, "lamp", 160, 460, H, function="Défaut")
    b.dev("KA_nc", fol, "aux_nc", 300, 340, master="KA")
    b.dev("P", fol, "horn", 300, 460, P, function="Avertisseur sonore")
    b.dev("SK", fol, "pb_no", 440, 340, SK, function="Acquittement")
    b.dev("KA_a", fol, "aux_no", 520, 340, master="KA")
    b.dev("KA", fol, "relay_coil", 440, 460, KA, function="Mémoire d'acquittement")
    b.net("C1", "CSRC.L", "Q2.in1", **ctl)
    b.net("C2", "Q2.out1", "SF.in1", **ctl)
    b.net("C3", "SF.out1", "H.A1", "KA_nc.21", "SK.in1", "KA_a.13", lane=290, **ctl)
    b.net("C4", "KA_nc.22", "P.A1", **ctl)
    b.net("C5", "SK.out1", "KA_a.14", "KA.A1", **ctl)
    b.net("N", "H.A2", "P.A2", "KA.A2", "CSRC.N", lane=510, **_neutral(ctl))
    b.note("Le voyant reste allumé tant que le défaut est présent ; l'acquittement coupe l'avertisseur. "
           "Remplacer le contact SF par le contact de défaut réel (relais thermique, capteur, automate…).",
           en="The lamp stays on while the fault is present; acknowledging silences the horn. "
              "Replace contact SF with the real fault contact (overload, sensor, PLC…).")
    return b.spec


# ============================================================ automation


SENSOR_ROLES = {"pushbutton": ("pb_no", "S"), "limit_switch": ("limit_nc", "S"), "level": ("level_no", "B"),
                "pressure": ("pressure_no", "B"), "thermostat": ("thermostat_no", "B")}
OUTPUT_ROLES = {"relay": "relay_coil", "lamp": "lamp", "valve": "valve"}


def recipe_plc_inputs(p, refs):
    b = Builder("plc_inputs")
    fol = b.folio("di", p.get("title") or "Entrées automate")
    A, X = refs.next("A"), refs.next_strip("X")
    role, _ = SENSOR_ROLES[p["sensor"]]
    io = dict(function="Entrées TOR", tension_protocol="24VDC", conductor_color="BU", conductor_section="0.75")
    b.dev("XP", fol, "terminal", 60, 200, f"{X}:1", function="+24V")
    b.dev("XM", fol, "terminal", 60, 600, f"{X}:2", function="0V")
    b.dev("A", fol, "plc_in8", 120, 480, A, function="Carte d'entrées TOR 24 VDC")
    sensors = []
    for k in range(p["channels"]):
        key = f"B{k + 1}"
        b.dev(key, fol, role, 130 + 80 * k, 300, refs.next(SENSOR_ROLES[p["sensor"]][1]), function=f"Entrée I{k}")
        sensors.append(key)
        b.net(f"I{k}", f"{key}.out1", f"A.in{k + 1}", **io)
    b.net("P24", "XP.out1", *[f"{s}.in1" for s in sensors], lane=250, **{**io, "function": "+24V"})
    b.note("Brochage de la carte d'entrées (voies, communs 0 V / +24 V) à adapter à la référence réelle de "
           "l'automate ; l'alimentation 24 VDC est fournie par la fonction « Alimentation 24 VDC ».",
           en="Input card pin-out (channels, 0 V / +24 V commons) to be adapted to the actual PLC reference; "
              "the 24 VDC supply comes from the '24 VDC power supply' function.")
    return b.spec


def recipe_plc_outputs(p, refs):
    b = Builder("plc_outputs")
    fol = b.folio("do", p.get("title") or "Sorties automate")
    A, X = refs.next("A"), refs.next_strip("X")
    role = OUTPUT_ROLES[p["load"]]
    prefix = {"relay": "KA", "lamp": "H", "valve": "Y"}[p["load"]]
    io = dict(function="Sorties TOR", tension_protocol="24VDC", conductor_color="BU", conductor_section="0.75")
    b.dev("A", fol, "plc_out8", 120, 150, A, function="Carte de sorties TOR 24 VDC")
    b.dev("XM", fol, "terminal", 60, 560, f"{X}:1", function="0V")
    loads = []
    for k in range(p["channels"]):
        key = f"L{k + 1}"
        b.dev(key, fol, role, 130 + 80 * k, 330, refs.next(prefix), function=f"Sortie Q{k}")
        loads.append(key)
        b.net(f"Q{k}", f"A.out{k + 1}", f"{key}.A1", **io)
    b.net("M0V", "XM.in1", *[f"{l}.A2" for l in loads], lane=420, **{**io, "function": "0V", "conductor_color": "WHBU"})
    b.note("Brochage de la carte de sorties (voies, communs) à adapter à la référence réelle ; prévoir une diode de "
           "roue libre sur les charges inductives en 24 VDC si la carte ne l'intègre pas.",
           en="Output card pin-out (channels, commons) to be adapted to the actual reference; add a freewheeling diode "
              "on inductive 24 VDC loads if the card has none.")
    return b.spec


def recipe_solenoid_valve(p, refs):
    b = Builder("solenoid_valve")
    fol = b.folio("yv", p.get("title") or "Électrovannes")
    dc = p["voltage"] == "24VDC"
    c = dict(function="Électrovannes", tension_protocol=p["voltage"], conductor_section="0.75" if dc else "1.5",
             conductor_color="BU" if dc else "RD")
    if dc:
        X = refs.next_strip("X")
        b.dev("XP", fol, "terminal", 60, 160, f"{X}:1", function="+24V")
        b.dev("XM", fol, "terminal", 60, 520, f"{X}:2", function="0V")
        F = refs.next("F")
        b.dev("F", fol, "fuse_1p", 160, 160, F, function="Protection électrovannes")
        b.net("P", "XP.out1", "F.in1", **c)
        head, ret = "F.out1", "XM.in1"
    else:
        Q = refs.next("Q")
        b.dev("SRC", fol, "source_1ph_n", 60, 110)
        b.dev("Q", fol, "cb_1pn", 160, 150, Q, function="Protection électrovannes")
        b.net("L", "SRC.L", "Q.L_in", **c)
        b.net("N", "SRC.N", "Q.N_in", **{**c, "function": "Neutre"})
        head, ret = "Q.L_out", "Q.N_out"
    sw, valves = [], []
    for k in range(p["count"]):
        s, y = f"S{k + 1}", f"Y{k + 1}"
        b.dev(s, fol, "switch", 260 + 100 * k, 300, refs.next("S"), function=f"Commande électrovanne {k + 1}")
        b.dev(y, fol, "valve", 260 + 100 * k, 430, refs.next("Y"), function=f"Électrovanne {k + 1}")
        b.net(f"V{k}", f"{s}.out1", f"{y}.A1", **c)
        sw.append(s)
        valves.append(y)
    b.net("Ls", head, *[f"{s}.in1" for s in sw], lane=250, **c)
    b.net("Ns", ret, *[f"{y}.A2" for y in valves], lane=480, **{**c, "function": "0V" if dc else "Neutre"})
    b.note("Commande manuelle par interrupteur ; remplacer par une sortie automate (fonction « Sorties automate ») "
           "si la vanne est pilotée par l'automate.",
           en="Manual control by switch; replace with a PLC output ('PLC outputs' function) when the valve is driven "
              "by the PLC.")
    return b.spec


# ============================================================ registry


def _motor(p, lo=0.09, hi=55.0, default=4.0):
    return {
        "power_kw": _num(p, "power_kw", default, lo, hi),
        "voltage": _num(p, "voltage", 400, 200, 690),
        "pilot_lamp": _bool(p, "pilot_lamp", True),
        "function": _str(p, "function", "Moteur"),
        "control": _control(p),
    }


def _enum(p, name, default, allowed):
    v = _str(p, name, default)
    if v not in allowed:
        raise QetParseError(f"invalid parameter {name}: '{v}' (use one of {', '.join(allowed)})")
    return v


_CV = {"type": "string", "default": "230VAC", "enum": ["230VAC", "24VAC", "24VDC"], "description": "Tension de commande"}
_KW = {"type": "number", "default": 7.5, "description": "Puissance moteur en kW"}
_U = {"type": "number", "default": 400, "description": "Tension réseau triphasé en V"}
_FN = {"type": "string", "default": "Moteur", "description": "Fonction (ex. 'Pompe P1')"}
_LAMP = {"type": "boolean", "default": True, "description": "Voyant de marche"}
_TITLE = lambda d: {"type": "string", "default": d, "description": "Titre du folio"}  # noqa: E731


def _entries():
    from .recipes import Recipe
    R = Recipe
    return [
        # ---- motors
        R("star_delta_starter", "Démarrage étoile-triangle",
          "Départ moteur étoile-triangle : contacteurs ligne, étoile et triangle, relais thermique en "
          "ligne (réglé à In), moteur 6 bornes ; commande avec temporisation étoile -> triangle et verrouillages croisés.",
          {"power_kw": {**_KW, "default": 15.0, "description": "Puissance moteur en kW (4 à 55)"}, "voltage": _U,
           "control_voltage": _CV, "delay_s": {"type": "number", "default": 6, "description": "Temporisation étoile -> triangle (s)"},
           "pilot_lamp": _LAMP, "function": _FN},
          recipe_star_delta, lambda p: {**_motor(p, 4.0, 55.0, 15.0), "delay_s": _num(p, "delay_s", 6, 1, 60)},
          category="motors", name_en="Star-delta starter",
          description_en="Star-delta motor feeder: line, star and delta contactors, overload relay in the line (set to In), "
                         "6-terminal motor; control with star -> delta timer and crossed interlocks."),
        R("two_speed_dahlander", "Moteur 2 vitesses (Dahlander)",
          "Moteur Dahlander : contacteur petite vitesse, contacteurs grande vitesse + pont étoile, deux relais "
          "thermiques ; commande petite / grande vitesse verrouillée.",
          {"power_low_kw": {"type": "number", "default": 2.2, "description": "Puissance petite vitesse (kW)"},
           "power_kw": {**_KW, "default": 3.0, "description": "Puissance grande vitesse (kW)"}, "voltage": _U,
           "control_voltage": _CV, "function": _FN},
          recipe_two_speed, lambda p: {**_motor(p, 0.09, 55.0, 3.0), "power_low_kw": _num(p, "power_low_kw", 2.2, 0.06, 55.0)},
          category="motors", name_en="Two-speed motor (Dahlander)",
          description_en="Dahlander motor: low-speed contactor, high-speed contactor + star bridge, two overload "
                         "relays; interlocked low / high speed control."),
        R("vfd_drive", "Départ moteur sur variateur",
          "Disjoncteur, contacteur de ligne (option), variateur de fréquence, câble blindé vers le moteur ; "
          "commande de mise sous tension du variateur.",
          {"power_kw": {**_KW, "description": "Puissance moteur en kW (0,09 à 55)"}, "voltage": _U,
           "line_contactor": {"type": "boolean", "default": True, "description": "Contacteur de ligne en amont"},
           "control_voltage": _CV, "function": _FN},
          recipe_vfd, lambda p: {**_motor(p), "line_contactor": _bool(p, "line_contactor", True)},
          category="motors", name_en="Motor on variable-frequency drive",
          description_en="Breaker, optional line contactor, frequency drive, shielded cable to the motor; drive "
                         "power-on control."),
        R("single_phase_motor", "Moteur monophasé",
          "Disjoncteur 1P+N, contacteur, moteur monophasé, commande marche / arrêt avec auto-maintien sur le même folio.",
          {"power_kw": {"type": "number", "default": 0.75, "description": "Puissance moteur en kW (0,09 à 3)"},
           "function": _FN},
          recipe_single_phase_motor, lambda p: {"power_kw": _num(p, "power_kw", 0.75, 0.09, 3.0),
                                                "function": _str(p, "function", "Moteur")},
          category="motors", name_en="Single-phase motor",
          description_en="1P+N breaker, contactor, single-phase motor, start / stop control with self-hold on the same folio."),
        R("pump_level_control", "Pompe à commande par niveaux",
          "Départ moteur direct + commande Auto / 0 / Manu : en Auto, démarrage au niveau haut et arrêt au niveau bas "
          "(flotteurs), en Manu marche forcée.",
          {"power_kw": {**_KW, "default": 4.0, "description": "Puissance de la pompe en kW"}, "voltage": _U,
           "control_voltage": _CV, "pilot_lamp": _LAMP, "function": {**_FN, "default": "Pompe"}},
          recipe_pump_level, lambda p: {**_motor(p, 0.09, 55.0, 4.0), "function": _str(p, "function", "Pompe")},
          category="motors", name_en="Level-controlled pump",
          description_en="DOL feeder + Auto / 0 / Manual control: in Auto, start at high level and stop at low level "
                         "(floats), in Manual forced run."),
        # ---- power
        R("main_incomer", "Arrivée générale",
          "Arrivée réseau 3P+PE, disjoncteur / interrupteur général, bornier de distribution L1 L2 L3 PE.",
          {"rating": {"type": "number", "default": 63, "description": "Calibre de l'appareil général (A)"},
           "section": {"type": "string", "default": "16", "enum": ["6", "10", "16", "25", "35", "50", "70", "95"],
                       "description": "Section des conducteurs d'arrivée (mm²)"}},
          recipe_main_incomer, lambda p: {"rating": _num(p, "rating", 63, 6, 630),
                                          "section": _enum(p, "section", "16", ["6", "10", "16", "25", "35", "50", "70", "95"])},
          category="power", name_en="Main incomer",
          description_en="3P+PE supply, main breaker / switch, L1 L2 L3 PE distribution terminals."),
        R("control_transformer", "Transformateur de commande",
          "Fusibles primaire, transformateur monophasé, fusible secondaire, bornier de sortie ; écran / masse au PE.",
          {"primary": {"type": "string", "default": "400V", "enum": ["400V", "230V"], "description": "Tension primaire"},
           "secondary": {"type": "string", "default": "230VAC", "enum": ["230VAC", "24VAC"], "description": "Tension secondaire"},
           "power_va": {"type": "number", "default": 250, "description": "Puissance (VA)"}},
          recipe_control_transformer,
          lambda p: {"primary": _enum(p, "primary", "400V", ["400V", "230V"]),
                     "secondary": _enum(p, "secondary", "230VAC", ["230VAC", "24VAC"]),
                     "power_va": _num(p, "power_va", 250, 25, 5000)},
          category="power", name_en="Control transformer",
          description_en="Primary fuses, single-phase transformer, secondary fuse, output terminals; screen to PE."),
        # ---- final circuits
        R("socket_circuit", "Circuit prises de courant 230 V",
          "Interrupteur différentiel 30 mA, disjoncteur 1P+N, 1 à 6 prises 2P+T.",
          {"count": {"type": "integer", "default": 2, "description": "Nombre de prises (1 à 6)"},
           "rating": {"type": "string", "default": "16", "enum": ["16", "20"], "description": "Calibre (A)"},
           "title": _TITLE("Prises de courant")},
          recipe_sockets, lambda p: {"count": _num(p, "count", 2, 1, 6, integer=True),
                                     "rating": _enum(p, "rating", "16", ["16", "20"]),
                                     "title": _str(p, "title", "Prises de courant")},
          category="circuits", name_en="230 V socket circuit",
          description_en="30 mA RCD, 1P+N breaker, 1 to 6 2P+E sockets."),
        R("socket_3ph", "Prise triphasée 400 V",
          "Disjoncteur tripolaire et prise 3P+T 400 V.",
          {"rating": {"type": "string", "default": "16", "enum": ["16", "32"], "description": "Calibre (A)"},
           "title": _TITLE("Prise triphasée")},
          recipe_socket_3ph, lambda p: {"rating": _enum(p, "rating", "16", ["16", "32"]),
                                        "title": _str(p, "title", "Prise triphasée")},
          category="circuits", name_en="400 V three-phase socket",
          description_en="Three-pole breaker and 3P+E 400 V socket."),
        R("lighting_impulse", "Éclairage par télérupteur",
          "Disjoncteur 1P+N, 1 à 4 boutons poussoirs en parallèle, télérupteur, 1 à 6 points lumineux.",
          {"buttons": {"type": "integer", "default": 2, "description": "Nombre de boutons poussoirs (1 à 4)"},
           "lamps": {"type": "integer", "default": 2, "description": "Nombre de lampes (1 à 6)"},
           "title": _TITLE("Éclairage par télérupteur")},
          recipe_lighting_impulse, lambda p: {"buttons": _num(p, "buttons", 2, 1, 4, integer=True),
                                              "lamps": _num(p, "lamps", 2, 1, 6, integer=True),
                                              "title": _str(p, "title", "Éclairage par télérupteur")},
          category="circuits", name_en="Lighting with impulse relay",
          description_en="1P+N breaker, 1 to 4 push buttons in parallel, impulse relay, 1 to 6 lights."),
        R("heating_thermostat", "Chauffage avec thermostat",
          "Disjoncteur 1P+N, contacteur commandé par thermostat, 1 à 4 résistances chauffantes en parallèle.",
          {"heaters": {"type": "integer", "default": 1, "description": "Nombre de résistances (1 à 4)"},
           "power_w": {"type": "number", "default": 2000, "description": "Puissance par résistance (W)"},
           "title": _TITLE("Chauffage")},
          recipe_heating, lambda p: {"heaters": _num(p, "heaters", 1, 1, 4, integer=True),
                                     "power_w": _num(p, "power_w", 2000, 100, 6000),
                                     "title": _str(p, "title", "Chauffage")},
          category="circuits", name_en="Heating with thermostat",
          description_en="1P+N breaker, thermostat-controlled contactor, 1 to 4 heaters in parallel."),
        R("cabinet_fan", "Ventilation d'armoire",
          "Disjoncteur 1P+N, thermostat, ventilateur monophasé.",
          {"setpoint": {"type": "number", "default": 35, "description": "Consigne du thermostat (°C)"}},
          recipe_cabinet_fan, lambda p: {"setpoint": _num(p, "setpoint", 35, 5, 60)},
          category="circuits", name_en="Cabinet ventilation",
          description_en="1P+N breaker, thermostat, single-phase fan."),
        # ---- safety / signalling
        R("emergency_stop", "Chaîne d'arrêt d'urgence",
          "1 à 4 arrêts d'urgence en série, réarmement, relais KA auto-maintenu, voyant « AU déclenché » "
          "(schéma de principe, à valider en sécurité machine).",
          {"count": {"type": "integer", "default": 2, "description": "Nombre d'arrêts d'urgence (1 à 4)"},
           "control_voltage": _CV},
          recipe_emergency_stop, lambda p: {"count": _num(p, "count", 2, 1, 4, integer=True), "control": _control(p)},
          category="safety", name_en="Emergency-stop chain",
          description_en="1 to 4 emergency stops in series, reset, self-held KA relay, 'E-stop tripped' lamp "
                         "(principle only, to be validated for machine safety)."),
        R("fault_alarm", "Signalisation de défaut avec avertisseur",
          "Contact de défaut, voyant, avertisseur sonore coupé par acquittement (relais mémoire).",
          {"control_voltage": _CV},
          recipe_fault_alarm, lambda p: {"control": _control(p)},
          category="safety", name_en="Fault signalling with horn",
          description_en="Fault contact, lamp, horn silenced by acknowledgement (memory relay)."),
        # ---- automation
        R("plc_inputs", "Entrées automate TOR",
          "Carte d'entrées 8 voies 24 VDC, 1 à 8 capteurs (boutons, fins de course, niveaux, pressostats, "
          "thermostats) alimentés en +24 V.",
          {"channels": {"type": "integer", "default": 4, "description": "Nombre de voies (1 à 8)"},
           "sensor": {"type": "string", "default": "pushbutton", "enum": list(SENSOR_ROLES), "description": "Type de capteur"},
           "title": _TITLE("Entrées automate")},
          recipe_plc_inputs, lambda p: {"channels": _num(p, "channels", 4, 1, 8, integer=True),
                                        "sensor": _enum(p, "sensor", "pushbutton", list(SENSOR_ROLES)),
                                        "title": _str(p, "title", "Entrées automate")},
          category="automation", name_en="PLC digital inputs",
          description_en="8-channel 24 VDC input card, 1 to 8 sensors (buttons, limit switches, levels, pressure "
                         "switches, thermostats) fed with +24 V."),
        R("plc_outputs", "Sorties automate TOR",
          "Carte de sorties 8 voies 24 VDC, 1 à 8 charges (relais, voyants, électrovannes) avec retour 0 V.",
          {"channels": {"type": "integer", "default": 4, "description": "Nombre de voies (1 à 8)"},
           "load": {"type": "string", "default": "relay", "enum": list(OUTPUT_ROLES), "description": "Type de charge"},
           "title": _TITLE("Sorties automate")},
          recipe_plc_outputs, lambda p: {"channels": _num(p, "channels", 4, 1, 8, integer=True),
                                         "load": _enum(p, "load", "relay", list(OUTPUT_ROLES)),
                                         "title": _str(p, "title", "Sorties automate")},
          category="automation", name_en="PLC digital outputs",
          description_en="8-channel 24 VDC output card, 1 to 8 loads (relays, lamps, solenoid valves) with 0 V return."),
        R("solenoid_valve", "Électrovannes",
          "1 à 4 électrovannes commandées par interrupteur, en 24 VDC (fusible) ou 230 VAC (disjoncteur).",
          {"count": {"type": "integer", "default": 2, "description": "Nombre d'électrovannes (1 à 4)"},
           "voltage": {"type": "string", "default": "24VDC", "enum": ["24VDC", "230VAC"], "description": "Tension des bobines"},
           "title": _TITLE("Électrovannes")},
          recipe_solenoid_valve, lambda p: {"count": _num(p, "count", 2, 1, 4, integer=True),
                                            "voltage": _enum(p, "voltage", "24VDC", ["24VDC", "230VAC"]),
                                            "title": _str(p, "title", "Électrovannes")},
          category="automation", name_en="Solenoid valves",
          description_en="1 to 4 switch-controlled solenoid valves, 24 VDC (fuse) or 230 VAC (breaker)."),
    ]
