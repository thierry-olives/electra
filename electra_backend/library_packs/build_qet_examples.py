"""Build qet_examples.json: library functions taken from QElectroTech's example
projects (the `examples/*.qet` files shipped with QElectroTech), shown in
EtapX Catalog as "Exemple EtapX Catalog".

Each pick is one folio of an example: all its elements, the wires between them
and their cross-references become an electra-fragment/1 (symbol definitions
included), with a name, a family and the reference function it implements.
Folios that are not reusable functions (title pages, bills of materials,
panel layouts, terminal plans, electronics / automotive drawings) are left out.

    python -m electra_backend.library_packs.build_qet_examples <examples dir>
"""

from __future__ import annotations

import json
import os
import sys

from qet_parser.fragments import copy_fragment
from qet_parser.parser import parse_file

# (file, folio id, name, family, reference function, description)
PICKS = [
    ("Projet_vierge.qet", "2", "Arrivée puissance d'armoire", "incoming", "ref.main_incomer",
     "Arrivée réseau, sectionneur général et distribution vers les départs (exemple « Zone stockage grain »)."),
    ("Projet_vierge.qet", "3", "Départs moteurs", "motors", "ref.dol_starter",
     "Départs moteurs directs depuis la distribution de l'armoire (exemple « Zone stockage grain »)."),
    ("industrial.qet", "4", "Alimentation réseau principale", "incoming", "ref.main_incomer",
     "Arrivée triphasée, protection générale et distribution (exemple industriel)."),
    ("industrial.qet", "5", "Alimentation auxiliaire", "control", "ref.control_transformer",
     "Alimentations auxiliaires des circuits de commande (exemple industriel)."),
    ("industrial.qet", "6", "Circuit d'arrêt d'urgence", "safety", "ref.emergency_stop",
     "Chaîne d'arrêt d'urgence avec module de sécurité (exemple industriel)."),
    ("industrial.qet", "7", "Puissance coupée par l'arrêt d'urgence", "safety", "ref.emergency_switching_off",
     "Coupure de la puissance par les contacteurs de sécurité (exemple industriel)."),
    ("industrial.qet", "8", "Commande de vanne motorisée (VX)", "automation", None,
     "Commande d'une vanne / porte motorisée avec fins de course (exemple industriel)."),
    ("industrial.qet", "9", "Commande de vanne motorisée (V1)", "automation", None,
     "Commande d'une vanne motorisée ouverture / fermeture, signalisations (exemple industriel)."),
    ("industrial.qet", "16", "Implantation automate (rack)", "automation", "ref.remote_io",
     "Rack automate : alimentation, CPU, modules d'E/S (exemple industriel)."),
    ("industrial.qet", "17", "Module d'entrées TOR", "automation", "ref.plc_inputs",
     "Câblage d'un module d'entrées tout-ou-rien (exemple industriel)."),
    ("industrial.qet", "18", "Module de sorties TOR", "automation", "ref.plc_outputs",
     "Câblage d'un module de sorties tout-ou-rien (exemple industriel)."),
    ("industrial.qet", "21", "Module de sorties TOR vers relais", "automation", "ref.plc_outputs",
     "Sorties automate pilotant des relais d'interface (exemple industriel)."),
    ("industrial.qet", "31", "Module d'entrées analogiques", "automation", "ref.analog_input",
     "Câblage de capteurs 4-20 mA sur module analogique (exemple industriel)."),
    ("industrial.qet", "40", "Communication Modbus TCP", "automation", "ref.fieldbus_network",
     "Liaisons réseau Modbus TCP entre équipements (exemple industriel)."),
    ("m_000.qet", "2", "Alimentation 230 / 400 V AC de machine", "incoming", "ref.main_incomer",
     "Distribution 230 / 400 V AC d'une machine (exemple « Machine no 000 »)."),
    ("m_000.qet", "3", "Alimentation 24 V DC de machine", "control", "ref.psu_24vdc",
     "Distribution 24 V DC protégée (exemple « Machine no 000 »)."),
    ("m_000.qet", "4", "Circuit de sécurité (1/2)", "safety", "ref.emergency_stop",
     "Circuit de sécurité machine : arrêts d'urgence, protecteurs, module de sécurité (exemple « Machine no 000 »)."),
    ("m_000.qet", "6", "Circuit principal de machine", "motors", None,
     "Circuit principal : départs moteurs et commande (exemple « Machine no 000 »)."),
    ("m_000.qet", "8", "Entrées analogiques", "automation", "ref.analog_input",
     "Câblage des entrées analogiques (exemple « Machine no 000 »)."),
    ("m_000.qet", "10", "Entrées numériques", "automation", "ref.plc_inputs",
     "Câblage des entrées numériques (exemple « Machine no 000 »)."),
    ("m_000.qet", "13", "Sorties numériques", "automation", "ref.plc_outputs",
     "Câblage des sorties numériques (exemple « Machine no 000 »)."),
    ("affuteuse_250h.qet", "2", "Puissance de machine-outil", "motors", None,
     "Circuit de puissance d'une affûteuse : arrivée, départs moteurs (exemple « affûteuse »)."),
    ("affuteuse_250h.qet", "3", "Commande générale", "control", "ref.control_transformer",
     "Alimentation et commande générale de la machine (exemple « affûteuse »)."),
    ("affuteuse_250h.qet", "4", "Module de sécurité (Preventa)", "safety", "ref.emergency_stop",
     "Arrêt d'urgence avec module de sécurité (exemple « affûteuse »)."),
    ("affuteuse_250h.qet", "7", "Signalisation des défauts", "control", "ref.fault_alarm",
     "Voyants et report des défauts (exemple « affûteuse »)."),
    ("schema_indus.qet", "1", "Équipement d'un volet roulant", "motors", "ref.reversing_starter",
     "Moteur de volet roulant deux sens avec fins de course et commande (exemple « schémas industriels »)."),
    ("tremie_vibrante.qet", "1", "Couloir vibrant — puissance", "motors", None,
     "Alimentation d'un couloir vibrant (exemple « trémie vibrante »)."),
    ("tremie_vibrante.qet", "2", "Couloir vibrant — commande", "control", None,
     "Commande d'un couloir vibrant (exemple « trémie vibrante »)."),
    ("perceuse.qet", "3", "Schéma électrique d'une perceuse", "motors", None,
     "Schéma complet d'une perceuse : puissance et commande (exemple « perceuse »)."),
    ("2612_ats_singlephase.qet", "1", "Inverseur de sources monophasé (ATS)", "backup", "ref.generator_ats",
     "Basculement automatique entre deux sources monophasées (exemple « 2612 ATS »)."),
    ("2612_ats_singlephase.qet", "3", "Inverseur de sources triphasé (ATS)", "backup", "ref.generator_ats",
     "Basculement automatique entre deux sources triphasées (exemple « 2612 ATS »)."),
    ("Habitat-Schemas_developpes.qet", "1", "Éclairage en simple allumage", "lighting", "ref.lighting_circuit",
     "Circuit d'éclairage commandé par un interrupteur (exemple « Habitat »)."),
    ("Habitat-Schemas_developpes.qet", "2", "Éclairage en double allumage", "lighting", "ref.lighting_circuit",
     "Deux points lumineux commandés séparément (exemple « Habitat »)."),
    ("Habitat-Schemas_developpes.qet", "3", "Éclairage en va-et-vient", "lighting", "ref.two_way_switching",
     "Éclairage commandé depuis deux points (exemple « Habitat »)."),
    ("Habitat-Schemas_developpes.qet", "4", "Éclairage par télérupteur et BAES", "lighting", "ref.lighting_impulse",
     "Télérupteur commandé par boutons poussoirs et bloc autonome d'éclairage de sécurité (exemple « Habitat »)."),
    ("Habitat-Schemas_developpes.qet", "5", "Éclairage avec minuterie", "lighting", "ref.staircase_timer",
     "Éclairage temporisé par minuterie (exemple « Habitat »)."),
    ("cablage-eclairages_sikli-v5.qet", "1", "Câblage d'éclairages (plusieurs commandes)", "lighting", None,
     "Câblage de plusieurs circuits d'éclairage et de leurs commandes (exemple « éclairages »)."),
    ("Habitat-Unifilaire.qet", "1", "Tableau de répartition (cuisine et salle de bain)", "incoming",
     "ref.distribution_diagram", "Schéma unifilaire des circuits d'un tableau domestique (exemple « Habitat »)."),
    ("tableau_domestique.qet", "2", "Tableau domestique — 1re rangée", "incoming", "ref.subboard_feeder",
     "Rangée de tableau : différentiel et disjoncteurs divisionnaires (exemple « tableau domestique »)."),
    ("tableau_domestique.qet", "3", "Tableau domestique — 2e rangée", "incoming", "ref.subboard_feeder",
     "Rangée de tableau : différentiel et disjoncteurs divisionnaires (exemple « tableau domestique »)."),
    ("tableau_domestique.qet", "4", "Tableau domestique — 3e rangée", "incoming", "ref.subboard_feeder",
     "Rangée de tableau : différentiel et disjoncteurs divisionnaires (exemple « tableau domestique »)."),
    ("photovoltaique.qet", "1", "Installation photovoltaïque (unifilaire)", "energy", "ref.pv_installation",
     "Schéma unifilaire d'une installation photovoltaïque raccordée (exemple « PV »)."),
    ("schema_unifilaire_voltaique2.qet", "1", "Installation photovoltaïque (variante)", "energy", "ref.pv_installation",
     "Schéma unifilaire d'une installation photovoltaïque, autre variante (exemple)."),
]


def build(examples_dir: str) -> dict:
    out, skipped = [], []
    cache = {}
    for fname, fid, name, family, ref, desc in PICKS:
        path = os.path.join(examples_dir, fname)
        if not os.path.exists(path):
            skipped.append(f"{fname}: missing")
            continue
        if fname not in cache:
            cache[fname] = parse_file(path)
        project = cache[fname]
        d = next((x for x in project.diagrams if x.id == fid), None)
        if d is None or not d.devices:
            skipped.append(f"{fname} folio {fid}: empty")
            continue
        frag = copy_fragment(project, [dev.id for dev in d.devices])
        out.append({
            "key": f"qet-example:{fname}#{fid}", "kind": "fragment", "name": name, "family": family,
            "reference_id": ref, "description": desc,
            "source": f"Exemple EtapX Catalog : {fname}, folio {fid} « {d.title} »",
            "fragment": frag,
        })
    return {"format": "electra-library-pack/1", "name": "qet_examples",
            "title": "Exemples EtapX Catalog", "functions": out, "skipped": skipped}


if __name__ == "__main__":
    pack = build(sys.argv[1] if len(sys.argv) > 1 else "examples")
    target = os.path.join(os.path.dirname(__file__), "qet_examples.json")
    with open(target, "w", encoding="utf-8") as f:
        json.dump(pack, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(pack['functions'])} functions -> {target} ({os.path.getsize(target) // 1024} KB); skipped: {pack['skipped']}")
