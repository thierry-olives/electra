"""Curated symbol library for schematic generation.

A small, *real* subset of the QElectroTech element library
(github.com/qelectrotech/qelectrotech-elements, commit b50bdd8,
2026-09-28) is vendored under ``symbols/`` with the same relative paths
as upstream -- the raw ``.elmt`` files, unmodified, plus the upstream
``ELEMENTS.LICENSE``. Each is given a *role* (what the recipes and the
assistant ask for: "coil", "pb_no", "motor_3ph"...) and a map of
*ports* (stable names for its terminals).

Why a curated set and not the 1565-symbol frontend catalog:
the catalog JSON (Agent 5 SS11) keeps drawing primitives only, not the
definition XML, link type or terminal uuids. Generating a schematic
needs the full definition embedded in the project (QET export, real
terminals, master/slave cross-references), so the generator uses
files it can embed verbatim.

Ports are resolved from terminal *geometry*, which is how the symbols
are actually drawn (most upstream terminals have no name):
    in1..inN   terminals facing north (top), left to right
    out1..outN terminals facing south (bottom), left to right
    e1..eN / w1..wN  east / west facing, top to bottom
plus every non-empty terminal name (A1, U1, L1, PE, IN.1...), plus the
role's own aliases (13/14 for an NO contact, 95/96 for an overload NC).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

from qet_parser.collection import parse_definition
from qet_parser.model import QetParseError

import xml.etree.ElementTree as ET

SYMBOLS_DIR = Path(__file__).parent / "symbols"
UPSTREAM = "github.com/qelectrotech/qelectrotech-elements@b50bdd8d (2026-09-28)"

_A = "10_electric/10_allpole/"


@dataclass(frozen=True)
class Symbol:
    role: str
    path: str  # relative path in the QET element library
    prefix: str  # IEC 81346-2 / usual French letter code for the designation
    description: str
    aliases: dict = field(default_factory=dict)  # alias port -> geometric/named port
    file: Optional[str] = None  # vendored file under symbols/ when it differs from path (see symbols/extra)

    @property
    def type_uri(self) -> str:
        return "embed://import/" + self.path


def _x(role, path, prefix, description, aliases=None):
    """A symbol vendored flat under symbols/extra/ (see NOTICE.md there)."""
    return Symbol(role, path, prefix, description, aliases or {}, file="extra/" + path.rsplit("/", 1)[-1])


SYMBOLS = {s.role: s for s in [
    Symbol("source_3ph_pe", _A + "110_network_supplies/src_3ppe.elmt", "",
           "Arrivée réseau triphasé + PE (L1 L2 L3 PE)"),
    Symbol("source_1ph_n", _A + "110_network_supplies/src_1pn.elmt", "",
           "Arrivée monophasée phase + neutre (L N)"),
    Symbol("earth", _A + "110_network_supplies/terre.elmt", "", "Terre (PE)"),
    Symbol("motor_cb_3p", _A + "200_fuses_protective_gears/12_magneto_thermal_circuit_breakers/gv2p.elmt", "Q",
           "Disjoncteur moteur magnéto-thermique tripolaire (type GV2)"),
    Symbol("cb_1p", _A + "200_fuses_protective_gears/11_circuit_breakers/disjonct-m_1f.elmt", "Q",
           "Disjoncteur unipolaire"),
    Symbol("cb_1pn", _A + "200_fuses_protective_gears/11_circuit_breakers/disjonct-m_1fn.elmt", "Q",
           "Disjoncteur phase + neutre (1P+N)", {"L_in": "IN.1", "N_in": "IN.3", "L_out": "OUT.2", "N_out": "OUT.4"}),
    Symbol("cb_2p", _A + "200_fuses_protective_gears/11_circuit_breakers/disjonct-m_2f.elmt", "Q",
           "Disjoncteur bipolaire"),
    Symbol("fuse_1p", _A + "200_fuses_protective_gears/10_fuses/pojistka1p.elmt", "F", "Fusible unipolaire"),
    Symbol("thermal_relay_3p", _A + "200_fuses_protective_gears/30_thermal_relays/relais_therm4.elmt", "F",
           "Relais thermique de surcharge tripolaire (maître des contacts 95-96)"),
    Symbol("contactor_power_3p", _A + "310_relays_contactors_contacts/02_contacts_cross_referencing/02_power_contacts/com_puiss4.elmt",
           "", "Pôles de puissance de contacteur 3 NO (esclave de la bobine)"),
    Symbol("aux_no", _A + "310_relays_contactors_contacts/02_contacts_cross_referencing/01_auxiliary_contacts/con_simple.elmt",
           "", "Contact auxiliaire NO (esclave)", {"13": "in1", "14": "out1"}),
    Symbol("aux_nc", _A + "310_relays_contactors_contacts/02_contacts_cross_referencing/01_auxiliary_contacts/con_simple_nf.elmt",
           "", "Contact auxiliaire NF (esclave)", {"21": "in1", "22": "out1"}),
    Symbol("thermal_nc", _A + "310_relays_contactors_contacts/02_contacts_cross_referencing/15_protection_contacts/contact_relais_nf_esclave.elmt",
           "", "Contact NF de relais thermique 95-96 (esclave)", {"95": "in1", "96": "out1"}),
    Symbol("coil", _A + "310_relays_contactors_contacts/01_coils/bobine3.elmt", "KM", "Bobine de contacteur / relais (A1-A2)"),
    Symbol("pb_no", _A + "380_signaling_operating/20_push_buttons/poussoir.elmt", "S", "Bouton poussoir NO (marche)",
           {"13": "in1", "14": "out1"}),
    Symbol("pb_nc", _A + "380_signaling_operating/20_push_buttons/poussoir_nf.elmt", "S", "Bouton poussoir NF (arrêt)",
           {"11": "in1", "12": "out1"}),
    Symbol("switch", _A + "380_signaling_operating/21_selector_switches/contact_001.elmt", "S", "Interrupteur / commutateur"),
    Symbol("lamp", _A + "380_signaling_operating/11_optical_signaling/lampe2.elmt", "H", "Voyant / lampe (A1-A2)"),
    Symbol("motor_3ph", _A + "391_consumers_actuators/10_engines/moteur_tri.elmt", "M", "Moteur asynchrone triphasé (U1 V1 W1 PE)"),
    Symbol("psu_acdc", _A + "330_transformers_power_supplies/30_power_supplies/ac2_dc.elmt", "T",
           "Alimentation AC/DC (L N -> L+ L-)"),
    Symbol("terminal", _A + "130_terminals_terminal_strips/borne_continuite.elmt", "X", "Borne de passage (bornier)"),
    Symbol("report_in", _A + "100_folio_referencing/01coming_arrow.elmt", "", "Renvoi de folio (arrivée)"),
    Symbol("report_out", _A + "100_folio_referencing/02going_arrow.elmt", "", "Renvoi de folio (départ)"),
    # ---- v2: symbols for the wider recipe set (rebuilt from the web catalog, see symbols/extra/NOTICE.md)
    _x("cb_3p", _A + "200_fuses_protective_gears/11_circuit_breakers/disjonct-m_3f.elmt", "Q", "Disjoncteur tripolaire"),
    _x("rcd_2p", _A + "200_fuses_protective_gears/50_residual_current_circuit_breaker/int_diff2.elmt", "Q",
       "Interrupteur différentiel 2P (30 mA)", {"L_in": "in1", "N_in": "in2", "L_out": "out1", "N_out": "out2"}),
    _x("fuse_3p", _A + "200_fuses_protective_gears/10_fuses/pojistka3p.elmt", "F", "Fusibles tripolaires"),
    _x("fuse_2p", _A + "200_fuses_protective_gears/10_fuses/pojistka2p.elmt", "F", "Fusibles bipolaires"),
    _x("timer_coil", _A + "310_relays_contactors_contacts/01_coils/bobine_tempo_travail.elmt", "KT",
       "Bobine de relais temporisé travail (A1-A2)", {"A1": "in1", "A2": "out1"}),
    _x("aux_no_delay", _A + "310_relays_contactors_contacts/02_contacts_cross_referencing/11_delayed_contacts/con_simple_tmp_t.elmt",
       "", "Contact temporisé travail NO (esclave)", {"67": "in1", "68": "out1"}),
    _x("aux_nc_delay", _A + "310_relays_contactors_contacts/02_contacts_cross_referencing/11_delayed_contacts/con_simple_nf_tmp_t.elmt",
       "", "Contact temporisé travail NF (esclave)", {"55": "in1", "56": "out1"}),
    _x("impulse_relay", _A + "310_relays_contactors_contacts/01_coils/telerupteur.elmt", "KL",
       "Bobine de télérupteur (A1-A2)", {"A1": "in1", "A2": "out1"}),
    _x("estop", _A + "380_signaling_operating/20_push_buttons/au.elmt", "S", "Arrêt d'urgence coup de poing NF",
       {"11": "in1", "12": "out1"}),
    _x("selector_3pos", _A + "380_signaling_operating/21_selector_switches/commut_3_pos.elmt", "S",
       "Commutateur 3 positions (Auto / 0 / Manu) -- contact 1 = Manu, contact 2 = Auto",
       {"M_in": "in1", "M_out": "out1", "A_in": "in2", "A_out": "out2"}),
    _x("level_no", _A + "390_sensors_instruments/12_sensors_level/niv_liquide_no.elmt", "B", "Contact de niveau NO (flotteur)"),
    _x("level_nc", _A + "390_sensors_instruments/12_sensors_level/niv_liquide_nf.elmt", "B", "Contact de niveau NF (flotteur)"),
    _x("thermostat_no", _A + "390_sensors_instruments/15_sensors_temperature/thermostat_01.elmt", "B", "Thermostat NO"),
    _x("pressure_no", _A + "390_sensors_instruments/13_sensors_pressure/pressostat.elmt", "B", "Pressostat NO"),
    _x("limit_nc", _A + "390_sensors_instruments/41_limit_switches/fin_course_nc.elmt", "S", "Fin de course NF"),
    _x("vfd", _A + "340_converters_inverters/10_converters/static_freq_converter.elmt", "T",
       "Variateur de fréquence (L1 L2 L3 -> U V W)",
       {"L1": "w1", "L2": "w2", "L3": "w3", "U": "e1", "V": "e2", "W": "e3"}),
    _x("motor_6t", _A + "391_consumers_actuators/10_engines/induction_motor_6_terminals.elmt", "M",
       "Moteur triphasé 6 bornes (U1 V1 W1 / U2 V2 W2, PE)",
       {"U1": "in1", "V1": "in2", "W1": "in3", "U2": "out1", "V2": "out2", "W2": "out3", "PE": "e1"}),
    _x("motor_dahlander", _A + "391_consumers_actuators/10_engines/dahlander_motor_6_terminals.elmt", "M",
       "Moteur Dahlander 2 vitesses (1U 1V 1W petite vitesse / 2U 2V 2W grande vitesse, PE)",
       {"1U": "in1", "1V": "in2", "1W": "in3", "2U": "out1", "2V": "out2", "2W": "out3", "PE": "e1"}),
    _x("motor_1ph", _A + "391_consumers_actuators/10_engines/moteur_mono.elmt", "M", "Moteur monophasé (L N)",
       {"L": "in1", "N": "in2"}),
    _x("heater", "10_electric/91_en_60617/en_60617_04/en_60617_04_01/en_60617_04_01_12.elmt", "E", "Élément chauffant",
       {"a": "w1", "b": "e1"}),
    _x("transformer_1ph", _A + "330_transformers_power_supplies/10_transformers/transfo_mono.elmt", "T",
       "Transformateur monophasé (primaire P1 P2 / secondaire S1 S2)",
       {"P1": "in1", "P2": "in2", "S1": "out1", "S2": "out2"}),
    _x("horn", _A + "380_signaling_operating/12_acoustic_signaling/avertisseur.elmt", "P", "Avertisseur sonore",
       {"A1": "in1", "A2": "out1"}),
    _x("valve", _A + "391_consumers_actuators/20_valves/electrovanne.elmt", "Y", "Électrovanne (bobine A1-A2)",
       {"A1": "in1", "A2": "out1"}),
    _x("plc_in8", _A + "395_electronics_semiconductors/41_PLC_controllers/cart_univ_entr.elmt", "A",
       "Carte d'entrées automate 8 voies (in1..in8 = voies, in9 / in10 = communs)"),
    _x("plc_out8", _A + "395_electronics_semiconductors/41_PLC_controllers/cart_univ_sort.elmt", "A",
       "Carte de sorties automate 8 voies (out1..out8 = voies, out9 / out10 = communs)"),
    _x("socket_1ph", _A + "140_connectors_plugs/20_socket_outlets/pc_mono_armoire.elmt", "XS",
       "Prise de courant 2P+T (L N PE)", {"L": "in1", "N": "in2", "PE": "out1"}),
    _x("socket_3ph", _A + "140_connectors_plugs/20_socket_outlets/pc_tetra.elmt", "XS",
       "Prise de courant 3P+N+T (L1 L2 L3 N PE)", {"L1": "in1", "L2": "in2", "L3": "in3", "N": "in4", "PE": "out1"}),
    _x("socket_tri", _A + "140_connectors_plugs/20_socket_outlets/pc_tri.elmt", "XS",
       "Prise de courant 3P+T (L1 L2 L3 PE)", {"L1": "in1", "L2": "in2", "L3": "in3", "PE": "out1"}),
    Symbol("relay_coil", _A + "310_relays_contactors_contacts/01_coils/bobine3.elmt", "KA", "Bobine de relais auxiliaire (A1-A2)"),
]}


@lru_cache(maxsize=None)
def definition_xml(role: str) -> str:
    sym = get(role)
    path = SYMBOLS_DIR / (sym.file or sym.path)
    if not path.exists():
        raise QetParseError(f"symbol file missing from the vendored library: {sym.path}")
    return path.read_text(encoding="utf-8")


def get(role: str) -> Symbol:
    try:
        return SYMBOLS[role]
    except KeyError:
        raise QetParseError(f"unknown symbol role: {role} (known: {', '.join(sorted(SYMBOLS))})") from None


@lru_cache(maxsize=None)
def ports(role: str) -> dict:
    """port name -> index into the definition's terminal list (the same
    order create_device uses to build the instance terminals)."""
    sym = get(role)
    definition = parse_definition(sym.type_uri, ET.fromstring(definition_xml(role)))
    idx = list(enumerate(definition.terminals))
    out = {}
    for key, orient, sort in (("in", 0, lambda t: t[1].x), ("out", 2, lambda t: t[1].x),
                              ("e", 1, lambda t: t[1].y), ("w", 3, lambda t: t[1].y)):
        for n, (i, _) in enumerate(sorted([p for p in idx if p[1].orientation == orient], key=sort), 1):
            out[f"{key}{n}"] = i
    for i, t in idx:
        if t.name and t.name != "_":
            out.setdefault(t.name, i)
    for alias, target in sym.aliases.items():
        if target in out:
            out[alias] = out[target]
    return out


def port_index(role: str, port: str) -> int:
    p = ports(role)
    if port not in p:
        raise QetParseError(f"symbol '{role}' has no port '{port}' (ports: {', '.join(sorted(p))})")
    return p[port]


def describe(text: Optional[str] = None) -> list:
    out = []
    for s in SYMBOLS.values():
        if text and text.lower() not in (s.role + " " + s.description).lower():
            continue
        out.append({"role": s.role, "type_uri": s.type_uri, "prefix": s.prefix,
                    "description": s.description, "ports": sorted(ports(s.role))})
    return out
