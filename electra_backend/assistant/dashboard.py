"""Assistant dashboard (Agent 6, v0.3.6): the four cards shown at the top
of the AI Assistant panel -- Suggested queries, Key insights,
Recommended actions, Quick prompts.

Everything here is computed DETERMINISTICALLY from the project head
(model counts, DRC findings, revision history). No LLM call, nothing
written: a card only ever pre-fills a message for the assistant, which
then goes through the usual tools / pipeline / approval gate.

The response carries message ids + params (the frontend translates them
in the UI language) and, for clickable items, the prompt to send. Prompts
stay in French: the offline planner understands French phrasings, and the
LLM backends understand any language.
"""

from __future__ import annotations

import re
import time
from collections import Counter, defaultdict
from typing import Optional

from ..drc import run_drc

REPORT_LINKS = ("next_report", "previous_report")
SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}

# DRC rule -> (icon, prompt sent to the assistant). Every prompt names "DRC"
# so the offline planner at least re-runs it and lists the findings.
RULE_ACTIONS = {
    "naming.duplicate_designation": ("tag", "Lance la DRC et corrige les repères en double (propose les repères libres suivants)."),
    "connectivity.unconnected_terminal_validated": ("plug", "Lance la DRC et propose les raccordements manquants des éléments validés."),
    "connectivity.unresolved_conductor": ("plug", "Lance la DRC et explique les conducteurs dont une extrémité est introuvable."),
    "documentation.validated_without_part": ("box", "Lance la DRC et propose une référence fabricant pour les éléments validés sans article."),
    "links.dangling_link": ("link", "Lance la DRC et explique les liens maître/esclave cassés."),
    "xref.slave_without_master": ("link", "Lance la DRC et rattache les contacts esclaves sans maître à leur bobine."),
    "xref.slave_multiple_masters": ("link", "Lance la DRC et corrige les esclaves liés à plusieurs maîtres."),
    "report.unlinked": ("link", "Lance la DRC et relie les renvois de folio non appariés."),
    "numbering.inconsistent_potential": ("hash", "Lance la DRC et harmonise les numéros de fil par potentiel."),
    "numbering.duplicate_wire_number": ("hash", "Lance la DRC et corrige les numéros de fil en double."),
    "layout.outside_border": ("frame", "Lance la DRC et replace dans le cadre les éléments hors cartouche."),
}


# English versions of the prompts: a button sends its prompt in the UI language
# (French for a French UI, English otherwise -- the offline planner reads both).
PROMPTS_EN = {
    "Lance la DRC et corrige les esclaves liés à plusieurs maîtres.": "Run the DRC and fix the slaves linked to several masters.",
    "Lance la DRC et corrige les numéros de fil en double.": "Run the DRC and fix the duplicate wire numbers.",
    "Lance la DRC et corrige les repères en double (propose les repères libres suivants).": "Run the DRC and fix the duplicate designations (suggest the next free ones).",
    "Lance la DRC et explique les conducteurs dont une extrémité est introuvable.": "Run the DRC and explain the conductors whose end cannot be found.",
    "Lance la DRC et explique les liens maître/esclave cassés.": "Run the DRC and explain the broken master/slave links.",
    "Lance la DRC et harmonise les numéros de fil par potentiel.": "Run the DRC and harmonise the wire numbers per potential.",
    "Lance la DRC et propose les raccordements manquants des éléments validés.": "Run the DRC and suggest the missing connections of the validated elements.",
    "Lance la DRC et propose une référence fabricant pour les éléments validés sans article.": "Run the DRC and suggest a manufacturer reference for validated elements without a part.",
    "Lance la DRC et rattache les contacts esclaves sans maître à leur bobine.": "Run the DRC and link the slave contacts without a master to their coil.",
    "Lance la DRC et relie les renvois de folio non appariés.": "Run the DRC and pair the unlinked folio reports.",
    "Lance la DRC et replace dans le cadre les éléments hors cartouche.": "Run the DRC and move the elements outside the border back into the frame.",
    "Affiche la nomenclature et propose des références fabricant pour les éléments qui n'en ont pas.": "Show the bill of materials and suggest manufacturer references for the elements without one.",
    "Affiche la nomenclature": "Show the bill of materials",
    "Ajoute un circuit d'éclairage": "Add a lighting circuit",
    "Ajoute un départ moteur direct 4 kW": "Add a direct-on-line motor starter 4 kW",
    "Ajoute un inverseur de sens de marche 2,2 kW": "Add a reversing starter 2.2 kW",
    "Ajoute une alimentation 24 VDC 5 A": "Add a 24 VDC power supply 5 A",
    "Combien de contacteurs ?": "How many contactors?",
    "Comment créer un projet avec des départs moteurs ?": "How do I create a project with motor starters?",
    "Crée un projet « Atelier » avec un circuit d'éclairage et une alimentation 24 VDC 5 A": "Create a project \"Workshop\" with a lighting circuit and a 24 VDC power supply 5 A",
    "Crée un projet « Démo » avec un départ moteur direct 5,5 kW": "Create a project \"Demo\" with a direct-on-line motor starter 5.5 kW",
    "Crée un projet « Station de pompage » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC": "Create a project \"Pump station\" with two direct-on-line motor starters 7.5 kW and a 24 VDC power supply",
    "Explique-moi les potentiels du projet et leurs numéros de fil.": "Explain the potentials of the project and their wire numbers.",
    "Fusionne les folios de puissance sur un seul folio avec une arrivée commune.": "Merge the power folios onto one folio with a shared supply.",
    "Lance la DRC : pourquoi signale-t-elle ces anomalies et par quoi commencer ?": "Run the DRC: why does it report these findings and where should I start?",
    "Lance la DRC et résume l'état du projet.": "Run the DRC and summarise the state of the project.",
    "Lance la DRC": "Run the DRC",
    "Liste les bornes non raccordées et propose les raccordements manquants.": "List the unconnected terminals and suggest the missing connections.",
    "Numérote les conducteurs du projet, un numéro par potentiel.": "Number the conductors of the project, one number per potential.",
    "Qu'est-ce qui a changé dans les dernières révisions ?": "What changed in the latest revisions?",
    "Que sais-tu faire ?": "What can you do?",
    "Quelles sont les bornes non raccordées ?": "Which terminals are unconnected?",
    "Quels sont les folios du projet ?": "List the folios of the project",
    "Quels sont les moteurs du projet, avec leur puissance, leur protection et leur contacteur ?": "What are the motors of the project, with their power, protection and contactor?"
}

# German / Spanish / Italian prompts, keyed by the English one: sent when the UI is in that
# language and an LLM backend answers (the offline planner reads French and English only).
PROMPTS_OTHER = {
    "de": {
        "Run the DRC and fix the slaves linked to several masters.": "Führe die DRC aus und korrigiere die Slaves, die mit mehreren Mastern verknüpft sind.",
        "Run the DRC and fix the duplicate wire numbers.": "Führe die DRC aus und korrigiere die doppelten Leiternummern.",
        "Run the DRC and fix the duplicate designations (suggest the next free ones).": "Führe die DRC aus und korrigiere die doppelten Kennzeichen (schlage die nächsten freien vor).",
        "Run the DRC and explain the conductors whose end cannot be found.": "Führe die DRC aus und erkläre die Leiter, deren Ende nicht gefunden wird.",
        "Run the DRC and explain the broken master/slave links.": "Führe die DRC aus und erkläre die defekten Master-/Slave-Verknüpfungen.",
        "Run the DRC and harmonise the wire numbers per potential.": "Führe die DRC aus und vereinheitliche die Leiternummern je Potenzial.",
        "Run the DRC and suggest the missing connections of the validated elements.": "Führe die DRC aus und schlage die fehlenden Anschlüsse der freigegebenen Elemente vor.",
        "Run the DRC and suggest a manufacturer reference for validated elements without a part.": "Führe die DRC aus und schlage eine Herstellerreferenz für freigegebene Elemente ohne Artikel vor.",
        "Run the DRC and link the slave contacts without a master to their coil.": "Führe die DRC aus und ordne die Hilfskontakte ohne Master ihrer Spule zu.",
        "Run the DRC and pair the unlinked folio reports.": "Führe die DRC aus und paare die nicht verknüpften Blattverweise.",
        "Run the DRC and move the elements outside the border back into the frame.": "Führe die DRC aus und setze die Elemente außerhalb des Rahmens zurück in den Rahmen.",
        "Show the bill of materials and suggest manufacturer references for the elements without one.": "Zeige die Stückliste und schlage Herstellerreferenzen für die Elemente ohne Referenz vor.",
        "Show the bill of materials": "Zeige die Stückliste",
        "Add a lighting circuit": "Füge einen Beleuchtungsstromkreis hinzu",
        "Add a direct-on-line motor starter 4 kW": "Füge einen Direktanlauf-Motorabgang 4 kW hinzu",
        "Add a reversing starter 2.2 kW": "Füge eine Wendeschaltung 2,2 kW hinzu",
        "Add a 24 VDC power supply 5 A": "Füge ein Netzteil 24 VDC 5 A hinzu",
        "How many contactors?": "Wie viele Schütze gibt es?",
        "How do I create a project with motor starters?": "Wie erstelle ich ein Projekt mit Motorabgängen?",
        "Create a project \"Workshop\" with a lighting circuit and a 24 VDC power supply 5 A": "Erstelle ein Projekt „Werkstatt“ mit einem Beleuchtungsstromkreis und einem Netzteil 24 VDC 5 A",
        "Create a project \"Demo\" with a direct-on-line motor starter 5.5 kW": "Erstelle ein Projekt „Demo“ mit einem Direktanlauf-Motorabgang 5,5 kW",
        "Create a project \"Pump station\" with two direct-on-line motor starters 7.5 kW and a 24 VDC power supply": "Erstelle ein Projekt „Pumpstation“ mit zwei Direktanlauf-Motorabgängen 7,5 kW und einem Netzteil 24 VDC",
        "Explain the potentials of the project and their wire numbers.": "Erkläre die Potenziale des Projekts und ihre Leiternummern.",
        "Merge the power folios onto one folio with a shared supply.": "Fasse die Leistungsblätter auf einem Blatt mit gemeinsamer Einspeisung zusammen.",
        "Run the DRC: why does it report these findings and where should I start?": "Führe die DRC aus: Warum meldet sie diese Befunde und womit soll ich anfangen?",
        "Run the DRC and summarise the state of the project.": "Führe die DRC aus und fasse den Zustand des Projekts zusammen.",
        "Run the DRC": "Führe die DRC aus",
        "List the unconnected terminals and suggest the missing connections.": "Liste die nicht angeschlossenen Klemmen auf und schlage die fehlenden Anschlüsse vor.",
        "Number the conductors of the project, one number per potential.": "Nummeriere die Leiter des Projekts, eine Nummer pro Potenzial.",
        "What changed in the latest revisions?": "Was hat sich in den letzten Revisionen geändert?",
        "What can you do?": "Was kannst du?",
        "Which terminals are unconnected?": "Welche Klemmen sind nicht angeschlossen?",
        "List the folios of the project": "Liste die Blätter des Projekts auf",
        "What are the motors of the project, with their power, protection and contactor?": "Welche Motoren hat das Projekt, mit Leistung, Schutz und Schütz?"
    },
    "es": {
        "Run the DRC and fix the slaves linked to several masters.": "Ejecuta la DRC y corrige los esclavos vinculados a varios maestros.",
        "Run the DRC and fix the duplicate wire numbers.": "Ejecuta la DRC y corrige los números de hilo duplicados.",
        "Run the DRC and fix the duplicate designations (suggest the next free ones).": "Ejecuta la DRC y corrige las referencias duplicadas (propón las siguientes libres).",
        "Run the DRC and explain the conductors whose end cannot be found.": "Ejecuta la DRC y explica los conductores cuyo extremo no se encuentra.",
        "Run the DRC and explain the broken master/slave links.": "Ejecuta la DRC y explica los enlaces maestro/esclavo rotos.",
        "Run the DRC and harmonise the wire numbers per potential.": "Ejecuta la DRC y armoniza los números de hilo por potencial.",
        "Run the DRC and suggest the missing connections of the validated elements.": "Ejecuta la DRC y propón las conexiones que faltan en los elementos validados.",
        "Run the DRC and suggest a manufacturer reference for validated elements without a part.": "Ejecuta la DRC y propón una referencia de fabricante para los elementos validados sin artículo.",
        "Run the DRC and link the slave contacts without a master to their coil.": "Ejecuta la DRC y vincula los contactos esclavos sin maestro a su bobina.",
        "Run the DRC and pair the unlinked folio reports.": "Ejecuta la DRC y empareja los reenvíos de folio no vinculados.",
        "Run the DRC and move the elements outside the border back into the frame.": "Ejecuta la DRC y devuelve al marco los elementos que están fuera.",
        "Show the bill of materials and suggest manufacturer references for the elements without one.": "Muestra la lista de materiales y propón referencias de fabricante para los elementos que no la tienen.",
        "Show the bill of materials": "Muestra la lista de materiales",
        "Add a lighting circuit": "Añade un circuito de alumbrado",
        "Add a direct-on-line motor starter 4 kW": "Añade un arranque directo de motor de 4 kW",
        "Add a reversing starter 2.2 kW": "Añade un inversor de giro de 2,2 kW",
        "Add a 24 VDC power supply 5 A": "Añade una fuente de alimentación 24 VDC 5 A",
        "How many contactors?": "¿Cuántos contactores hay?",
        "How do I create a project with motor starters?": "¿Cómo creo un proyecto con arranques de motor?",
        "Create a project \"Workshop\" with a lighting circuit and a 24 VDC power supply 5 A": "Crea un proyecto «Taller» con un circuito de alumbrado y una fuente de alimentación 24 VDC 5 A",
        "Create a project \"Demo\" with a direct-on-line motor starter 5.5 kW": "Crea un proyecto «Demo» con un arranque directo de motor de 5,5 kW",
        "Create a project \"Pump station\" with two direct-on-line motor starters 7.5 kW and a 24 VDC power supply": "Crea un proyecto «Estación de bombeo» con dos arranques directos de motor de 7,5 kW y una fuente de alimentación 24 VDC",
        "Explain the potentials of the project and their wire numbers.": "Explica los potenciales del proyecto y sus números de hilo.",
        "Merge the power folios onto one folio with a shared supply.": "Fusiona los folios de potencia en un solo folio con una acometida común.",
        "Run the DRC: why does it report these findings and where should I start?": "Ejecuta la DRC: ¿por qué señala estas anomalías y por dónde empiezo?",
        "Run the DRC and summarise the state of the project.": "Ejecuta la DRC y resume el estado del proyecto.",
        "Run the DRC": "Ejecuta la DRC",
        "List the unconnected terminals and suggest the missing connections.": "Enumera los bornes sin conectar y propón las conexiones que faltan.",
        "Number the conductors of the project, one number per potential.": "Numera los conductores del proyecto, un número por potencial.",
        "What changed in the latest revisions?": "¿Qué ha cambiado en las últimas revisiones?",
        "What can you do?": "¿Qué sabes hacer?",
        "Which terminals are unconnected?": "¿Qué bornes no están conectados?",
        "List the folios of the project": "Enumera los folios del proyecto",
        "What are the motors of the project, with their power, protection and contactor?": "¿Cuáles son los motores del proyecto, con su potencia, protección y contactor?"
    },
    "it": {
        "Run the DRC and fix the slaves linked to several masters.": "Esegui la DRC e correggi gli slave collegati a più master.",
        "Run the DRC and fix the duplicate wire numbers.": "Esegui la DRC e correggi i numeri di filo duplicati.",
        "Run the DRC and fix the duplicate designations (suggest the next free ones).": "Esegui la DRC e correggi le sigle duplicate (proponi le successive libere).",
        "Run the DRC and explain the conductors whose end cannot be found.": "Esegui la DRC e spiega i conduttori di cui non si trova un'estremità.",
        "Run the DRC and explain the broken master/slave links.": "Esegui la DRC e spiega i collegamenti master/slave interrotti.",
        "Run the DRC and harmonise the wire numbers per potential.": "Esegui la DRC e armonizza i numeri di filo per potenziale.",
        "Run the DRC and suggest the missing connections of the validated elements.": "Esegui la DRC e proponi i collegamenti mancanti degli elementi validati.",
        "Run the DRC and suggest a manufacturer reference for validated elements without a part.": "Esegui la DRC e proponi un riferimento produttore per gli elementi validati senza articolo.",
        "Run the DRC and link the slave contacts without a master to their coil.": "Esegui la DRC e collega i contatti slave senza master alla loro bobina.",
        "Run the DRC and pair the unlinked folio reports.": "Esegui la DRC e accoppia i rimandi di foglio non collegati.",
        "Run the DRC and move the elements outside the border back into the frame.": "Esegui la DRC e riporta nel riquadro gli elementi che ne sono fuori.",
        "Show the bill of materials and suggest manufacturer references for the elements without one.": "Mostra la distinta e proponi riferimenti produttore per gli elementi che non ne hanno.",
        "Show the bill of materials": "Mostra la distinta",
        "Add a lighting circuit": "Aggiungi un circuito di illuminazione",
        "Add a direct-on-line motor starter 4 kW": "Aggiungi un avviamento diretto motore da 4 kW",
        "Add a reversing starter 2.2 kW": "Aggiungi un invertitore di marcia da 2,2 kW",
        "Add a 24 VDC power supply 5 A": "Aggiungi un alimentatore 24 VDC 5 A",
        "How many contactors?": "Quanti contattori ci sono?",
        "How do I create a project with motor starters?": "Come creo un progetto con avviamenti motore?",
        "Create a project \"Workshop\" with a lighting circuit and a 24 VDC power supply 5 A": "Crea un progetto «Officina» con un circuito di illuminazione e un alimentatore 24 VDC 5 A",
        "Create a project \"Demo\" with a direct-on-line motor starter 5.5 kW": "Crea un progetto «Demo» con un avviamento diretto motore da 5,5 kW",
        "Create a project \"Pump station\" with two direct-on-line motor starters 7.5 kW and a 24 VDC power supply": "Crea un progetto «Stazione di pompaggio» con due avviamenti diretti motore da 7,5 kW e un alimentatore 24 VDC",
        "Explain the potentials of the project and their wire numbers.": "Spiega i potenziali del progetto e i loro numeri di filo.",
        "Merge the power folios onto one folio with a shared supply.": "Unisci i fogli di potenza in un solo foglio con un'alimentazione comune.",
        "Run the DRC: why does it report these findings and where should I start?": "Esegui la DRC: perché segnala queste anomalie e da dove comincio?",
        "Run the DRC and summarise the state of the project.": "Esegui la DRC e riassumi lo stato del progetto.",
        "Run the DRC": "Esegui la DRC",
        "List the unconnected terminals and suggest the missing connections.": "Elenca i morsetti non collegati e proponi i collegamenti mancanti.",
        "Number the conductors of the project, one number per potential.": "Numera i conduttori del progetto, un numero per potenziale.",
        "What changed in the latest revisions?": "Cosa è cambiato nelle ultime revisioni?",
        "What can you do?": "Cosa sai fare?",
        "Which terminals are unconnected?": "Quali morsetti non sono collegati?",
        "List the folios of the project": "Elenca i fogli del progetto",
        "What are the motors of the project, with their power, protection and contactor?": "Quali sono i motori del progetto, con potenza, protezione e contattore?"
    }
}
RULE_PROMPT = {"en": "Run the DRC, explain the {rule} findings, then suggest a fix.",
               "de": "Führe die DRC aus, erkläre die Befunde {rule} und schlage eine Korrektur vor.",
               "es": "Ejecuta la DRC, explica las anomalías {rule} y propón una corrección.",
               "it": "Esegui la DRC, spiega le anomalie {rule} e proponi una correzione."}


def _localize(obj, lang):
    if lang == "fr":
        return obj
    if isinstance(obj, list):
        return [_localize(x, lang) for x in obj]
    if isinstance(obj, dict):
        out = {k: _localize(v, lang) for k, v in obj.items()}
        if isinstance(obj.get("prompt"), str):
            fr = obj["prompt"]
            m = re.match(r"Lance la DRC et explique les anomalies (\S+), puis propose une correction\.$", fr)
            mp = re.match(r"Ouvre le projet « (.+) » : fais le point sur ses tâches en retard et propose un replanning\.$", fr)
            if mp:
                out["prompt"] = f"Open the project “{mp.group(1)}”: review its late tasks and propose a rescheduling."
            elif m:
                out["prompt"] = RULE_PROMPT.get(lang, RULE_PROMPT["en"]).format(rule=m.group(1))
            else:
                en = PROMPTS_EN.get(fr) or fr
                out["prompt"] = PROMPTS_OTHER.get(lang, {}).get(en, en)
        return out
    return obj


def _pending_count(store, project_id: str) -> int:
    row = store.conn.execute(
        "SELECT COUNT(*) FROM commands WHERE project_id=? AND status='pending_approval'", (project_id,)
    ).fetchone()
    return int(row[0]) if row else 0


def _revisions(store, project_id: str) -> list:
    rows = store.conn.execute(
        "SELECT r.created_at, c.actor_json FROM revisions r LEFT JOIN commands c ON c.id = r.command_id "
        "WHERE r.project_id=? AND r.status='committed' ORDER BY r.created_at DESC", (project_id,)
    ).fetchall()
    return [(float(r[0]), r[1] or "") for r in rows]


def _counts(project) -> dict:
    devices = []
    for _, dev in project._all_devices():
        if dev.link_type in REPORT_LINKS:
            continue
        devices.append(dev)
    kinds = Counter(d.type_guess for d in devices)
    prefixes = Counter(re.match(r"[A-Za-z]*", d.reference or "").group(0).upper() for d in devices if d.reference)
    terminals = unconnected = 0
    for d in devices:
        terms = list(d.terminals)
        terminals += len(terms)
        if terms:
            unconnected += len(project.find_terminal(device_id=d.id, unconnected_only=True))
    labelled = [d for d in devices if d.reference]
    with_part = [d for d in labelled if d.part_id or (d.informations.get("manufacturer_reference") or "").strip()]
    conductors = [c for dg in project.diagrams for c in dg.conductors]
    return {
        "folios": len(project.diagrams),
        "devices": len(devices),
        "conductors": len(conductors),
        "unnumbered": sum(1 for c in conductors if not (c.num or "").strip()),
        "motors": kinds.get("motor", 0) + (prefixes.get("M", 0) if not kinds.get("motor") else 0),
        "contactors": prefixes.get("KM", 0) or kinds.get("contactor", 0),
        "breakers": prefixes.get("Q", 0) + prefixes.get("QF", 0) + prefixes.get("QM", 0),
        "terminals": terminals,
        "unconnected": unconnected,
        "labelled": len(labelled),
        "with_part": len(with_part),
    }


def _power_folios(project) -> list:
    """Folios whose title says 'puissance' / 'power' (candidates to merge)."""
    return [d for d in project.diagrams if re.search(r"puissance|power", d.title or "", re.I)]


def _ago(ts: float, now: float) -> dict:
    s = max(0, int(now - ts))
    if s < 60:
        return {"unit": "s", "n": s}
    if s < 3600:
        return {"unit": "min", "n": s // 60}
    if s < 86400:
        return {"unit": "h", "n": s // 3600}
    return {"unit": "d", "n": s // 86400}


def build(store, project_id: Optional[str], now: Optional[float] = None, lang: str = "fr", module: Optional[str] = None) -> dict:
    if module in ("manage", "manage_portfolio"):
        data = _build_manage(store, project_id, now) if project_id and module == "manage" else _build_portfolio(store, now)
    else:
        data = _build(store, project_id, now)
    return _localize(data, lang if lang in ("fr", "en", "de", "es", "it") else "en")


# ---- EtapX Manage: the same four cards, about the project's management ----------------------------
MANAGE_PROMPTS_EN = {
    "Résume l'avancement du projet.": "Summarise the project's progress.",
    "Quelles tâches sont en retard ?": "Which tasks are late?",
    "Quel est le prochain jalon et que reste-t-il à faire pour l'atteindre ?": "What is the next milestone and what is left to do to reach it?",
    "Où en sont les livrables du projet ?": "Where do the project deliverables stand?",
    "Fais le point sur les sous-projets : avancement, tâches en retard, prochains jalons.": "Review the sub-projects: progress, late tasks, next milestones.",
    "Les tâches en retard : propose un replanning réaliste (nouvelles échéances) et dis ce qui bloque.": "The late tasks: propose a realistic rescheduling (new due dates) and say what is blocking.",
    "Propose des jalons et des tâches pour ce projet à partir de sa fiche et de ses documents.": "Propose milestones and tasks for this project from its sheet and its documents.",
    "Liste les tâches sans responsable ou sans échéance et propose de les compléter.": "List the tasks without an owner or a due date and propose to complete them.",
    "Complète la fiche projet (client, chef de projet, échéance, description) à partir des documents du projet.": "Complete the project sheet (client, project manager, due date, description) from the project documents.",
    "Le schéma a changé depuis la dernière version : faut-il créer la version suivante ? Propose-la si c'est justifié.": "The schematic changed since the latest version: should we create the next version? Propose it if justified.",
    "Le projet n'a pas encore de version : propose de créer la version A de l'état actuel du schéma.": "The project has no version yet: propose to create version A of the current schematic.",
    "Propose les livrables attendus pour ce projet (folios, nomenclature, borniers, PDF…).": "Propose the deliverables expected for this project (folios, bill of materials, terminal strips, PDF…).",
    "Rédige un point d'avancement hebdomadaire du projet (fait, en cours, en retard, prochaines étapes).": "Write a weekly progress report of the project (done, in progress, late, next steps).",
    "Quels sont les risques sur le planning du projet ?": "What are the risks on the project schedule?",
    "Lance la DRC et résume l'état du schéma.": "Run the DRC and summarise the state of the schematic.",
    "Quel type de projet correspond à ce projet (Management, System engineering, Installation engineering, Manufacturing, Governance and coordination, Cost Management and Procurement, Testing and Commissioning) ? Propose de le renseigner, ou un nouveau type si aucun ne convient.": "Which project type fits this project (Management, System engineering, Installation engineering, Manufacturing, Governance and coordination, Cost Management and Procurement, Testing and Commissioning)? Propose to set it, or a new type if none fits.",
}
PROMPTS_EN.update(MANAGE_PROMPTS_EN)
PORTFOLIO_PROMPTS_EN = {
    "Résume l'état du portefeuille de projets : avancement, retards, échéances et priorités.": "Summarise the project portfolio: progress, delays, due dates and priorities.",
    "Quels projets ont des tâches en retard, et que faut-il faire en priorité ?": "Which projects have late tasks, and what should be done first?",
    "Quels jalons arrivent dans les deux prochaines semaines, tous projets confondus ?": "Which milestones are due in the next two weeks, across all projects?",
    "Quels projets n'ont pas de chef de projet, d'échéance ou de type de projet ?": "Which projects have no project manager, due date or project type?",
    "Quels projets ont dépassé leur échéance sans être livrés ?": "Which projects are past their due date and not delivered?",
    "Rédige un point d'avancement hebdomadaire de l'ensemble des projets.": "Write a weekly progress report of all the projects.",
    "Quels projets schématiques ont des erreurs DRC ?": "Which schematic projects have DRC errors?"
}
PROMPTS_EN.update(PORTFOLIO_PROMPTS_EN)


def _project_prompt(title: str) -> str:
    return f"Ouvre le projet « {title} » : fais le point sur ses tâches en retard et propose un replanning."


def _build_portfolio(store, now: Optional[float] = None) -> dict:
    """Cards for the AI assistant on the EtapX Manage dashboard: the whole portfolio."""
    import datetime as _dt
    from .. import manage as G

    pf = G.portfolio(store)
    projects, today = pf["projects"], pf["today"]
    soon = (_dt.date.fromisoformat(today) + _dt.timedelta(days=14)).isoformat()
    late = sorted([p for p in projects if p["tasks"]["overdue"]], key=lambda p: -p["tasks"]["overdue"])
    over = [p for p in projects if p["due_date"] and p["due_date"] < today and p["status"] != "delivered"]
    near = [p for p in projects if p["next_milestone"] and today <= (p["next_milestone"].get("due_date") or "9999") <= soon]
    loose = [p for p in projects if not p["manager"] or not p["due_date"] or not p["type"]]
    drc = [p for p in projects if p["schematic"] and p["drc_errors"]]
    schematic = sum(1 for p in projects if p["schematic"])
    insights = [{"id": "pf_count", "icon": "layers", "tone": "info",
                 "params": {"n": len(projects), "sch": schematic, "non": len(projects) - schematic}},
                {"id": "pf_late", "icon": "alert" if late else "check", "tone": "bad" if late else "good",
                 "params": {"n": len(late), "tasks": sum(p["tasks"]["overdue"] for p in late)}},
                {"id": "pf_soon", "icon": "clock", "tone": "warn" if near else "info", "params": {"n": len(near)}},
                {"id": "pf_over", "icon": "hourglass", "tone": "bad" if over else "good", "params": {"n": len(over)}}]
    if drc:
        insights.append({"id": "pf_drc", "icon": "alert", "tone": "bad", "params": {"n": len(drc)}})
    actions = [{"id": "pf_late_project", "icon": "alert", "tone": "bad", "params": {"title": p["title"], "n": p["tasks"]["overdue"]},
                "prompt": _project_prompt(p["title"])} for p in late[:3]]
    if over:
        actions.append({"id": "pf_overdue", "icon": "hourglass", "tone": "bad", "params": {"n": len(over)},
                        "prompt": "Quels projets ont dépassé leur échéance sans être livrés ?"})
    if loose:
        actions.append({"id": "pf_loose", "icon": "tag", "tone": "info", "params": {"n": len(loose)},
                        "prompt": "Quels projets n'ont pas de chef de projet, d'échéance ou de type de projet ?"})
    if not actions:
        actions.append({"id": "pf_all_good", "icon": "check", "tone": "good", "params": {},
                        "prompt": "Résume l'état du portefeuille de projets : avancement, retards, échéances et priorités."})
    queries = [{"id": "pf_q_summary", "params": {}, "prompt": "Résume l'état du portefeuille de projets : avancement, retards, échéances et priorités."},
               {"id": "pf_q_late", "params": {}, "prompt": "Quels projets ont des tâches en retard, et que faut-il faire en priorité ?"},
               {"id": "pf_q_soon", "params": {}, "prompt": "Quels jalons arrivent dans les deux prochaines semaines, tous projets confondus ?"}]
    if drc:
        queries.append({"id": "pf_q_drc", "params": {}, "prompt": "Quels projets schématiques ont des erreurs DRC ?"})
    quick = [{"id": "pf_quick_report", "prompt": "Rédige un point d'avancement hebdomadaire de l'ensemble des projets."},
             {"id": "pf_quick_late", "prompt": "Quels projets ont des tâches en retard, et que faut-il faire en priorité ?"},
             {"id": "pf_quick_missing", "prompt": "Quels projets n'ont pas de chef de projet, d'échéance ou de type de projet ?"}]
    return {"project": None, "module": "manage_portfolio", "insights": insights, "queries": queries, "actions": actions, "quick": quick}


def _analyze_prompt(name: str) -> str:
    return (f"Analyse le document « {name} » joint : résume-le, puis propose de compléter la fiche projet, "
            "les jalons, les tâches et les livrables.")


def _build_manage(store, project_id: str, now: Optional[float] = None) -> dict:
    """Cards for the AI assistant docked in EtapX Manage: management first (tasks, milestones,
    deliverables, documents, sub-projects), plus the schematic for an EtapX Schematic project."""
    from .. import manage as G

    snap = G.snapshot(store, project_id)
    design = snap["type"] != "manage"
    ind, sheet, today = snap["indicators"], snap["sheet"], snap["today"]
    tasks = snap["tasks"]
    open_t = [t for t in tasks if t.get("status") != "done"]
    late = [t for t in open_t if t.get("due_date") and t["due_date"] < today]
    loose = [t for t in open_t if not t.get("assignee") or not t.get("due_date")]
    nm, dl, ver = ind["next_milestone"], ind["deliverables"], ind["version"]
    subs = snap["sub_projects"]
    docs = snap["documents"]
    analysed = set()
    for r in store.conn.execute("SELECT a.name FROM assistant_attachments a JOIN assistant_sessions s ON s.id = a.session_id "
                                "WHERE s.project_id=?", (project_id,)).fetchall():
        analysed.add(r[0])

    insights, actions, queries = [], [], []
    if design:
        base = _build(store, project_id, now)
        insights.extend([i for i in base["insights"] if i["id"] in ("content", "drc_errors", "drc_warnings", "drc_ok")])
        pend = [a for a in base["actions"] if a["id"] == "pending"]
        actions.extend(pend)
        actions.extend([a for a in base["actions"] if a["id"] == "drc_rule" and a["tone"] == "bad"][:2])
    else:
        insights.append({"id": "mg_kind", "icon": "folder", "tone": "info", "params": {"n": len(subs)}})
    insights.append({"id": "mg_tasks", "icon": "check" if not late else "alert", "tone": "bad" if late else "good" if tasks else "info",
                     "params": {"open": len(open_t), "total": len(tasks), "late": len(late)}})
    if nm:
        insights.append({"id": "mg_next", "icon": "clock", "tone": "bad" if nm.get("late") else "info",
                         "params": {"title": nm["title"], "date": nm.get("due_date") or "—"}})
    else:
        insights.append({"id": "mg_no_next", "icon": "clock", "tone": "info", "params": {}})
    insights.append({"id": "mg_dels", "icon": "box", "tone": "good" if dl["total"] and dl["approved"] == dl["total"] else "info",
                     "params": {"issued": dl["issued"], "total": dl["total"], "approved": dl["approved"]}})
    if design:
        if ver:
            insights.append({"id": "mg_version_changed" if ver["changed_since"] else "mg_version_ok", "icon": "tag",
                             "tone": "warn" if ver["changed_since"] else "good", "params": {"label": ver["label"]}})
        else:
            insights.append({"id": "mg_no_version", "icon": "tag", "tone": "info", "params": {}})
    if subs:
        insights.append({"id": "mg_subs", "icon": "layers", "tone": "info", "params": {"n": len(subs)}})
    insights.append({"id": "mg_docs", "icon": "folder", "tone": "info", "params": {"n": len(docs)}})

    # recommended actions, the most useful first
    if late:
        actions.append({"id": "mg_late", "icon": "alert", "tone": "bad", "params": {"n": len(late)},
                        "prompt": "Les tâches en retard : propose un replanning réaliste (nouvelles échéances) et dis ce qui bloque."})
    for d in [d for d in docs if d["kind"] != "other" and d["name"] not in analysed][:2]:
        actions.append({"id": "mg_analyze", "icon": "spark", "tone": "info", "params": {"name": d["name"]},
                        "analyze_doc": d["id"], "prompt": _analyze_prompt(d["name"])})
    if not sheet.get("category"):
        actions.append({"id": "mg_category", "icon": "tag", "tone": "info", "params": {},
                        "prompt": "Quel type de projet correspond à ce projet (Management, System engineering, Installation engineering, Manufacturing, Governance and coordination, Cost Management and Procurement, Testing and Commissioning) ? Propose de le renseigner, ou un nouveau type si aucun ne convient."})
    missing = [k for k in ("client", "manager", "due_date") if not sheet.get(k)]
    if missing:
        actions.append({"id": "mg_sheet", "icon": "tag", "tone": "info", "params": {"n": len(missing)},
                        "prompt": "Complète la fiche projet (client, chef de projet, échéance, description) à partir des documents du projet."})
    if not snap["milestones"]:
        actions.append({"id": "mg_plan", "icon": "plus", "tone": "info", "params": {},
                        "prompt": "Propose des jalons et des tâches pour ce projet à partir de sa fiche et de ses documents."})
    if loose:
        actions.append({"id": "mg_loose", "icon": "hourglass", "tone": "warn", "params": {"n": len(loose)},
                        "prompt": "Liste les tâches sans responsable ou sans échéance et propose de les compléter."})
    if not snap["deliverables"]:
        actions.append({"id": "mg_dels_plan", "icon": "box", "tone": "info", "params": {},
                        "prompt": "Propose les livrables attendus pour ce projet (folios, nomenclature, borniers, PDF…)."})
    if design and ind["model"] and ind["model"]["folios"]:
        if ver and ver["changed_since"]:
            actions.append({"id": "mg_next_version", "icon": "tag", "tone": "warn", "params": {"label": ver["label"]},
                            "prompt": "Le schéma a changé depuis la dernière version : faut-il créer la version suivante ? Propose-la si c'est justifié."})
        elif not ver:
            actions.append({"id": "mg_first_version", "icon": "tag", "tone": "info", "params": {},
                            "prompt": "Le projet n'a pas encore de version : propose de créer la version A de l'état actuel du schéma."})
    if not actions:
        actions.append({"id": "mg_all_good", "icon": "check", "tone": "good", "params": {}, "prompt": "Résume l'avancement du projet."})

    queries.append({"id": "mg_summary", "params": {}, "prompt": "Résume l'avancement du projet."})
    if late:
        queries.append({"id": "mg_q_late", "params": {"n": len(late)}, "prompt": "Quelles tâches sont en retard ?"})
    if nm:
        queries.append({"id": "mg_q_next", "params": {"title": nm["title"]},
                        "prompt": "Quel est le prochain jalon et que reste-t-il à faire pour l'atteindre ?"})
    if dl["total"]:
        queries.append({"id": "mg_q_dels", "params": {"n": dl["total"]}, "prompt": "Où en sont les livrables du projet ?"})
    if subs:
        queries.append({"id": "mg_q_subs", "params": {"n": len(subs)},
                        "prompt": "Fais le point sur les sous-projets : avancement, tâches en retard, prochains jalons."})
    queries.append({"id": "mg_q_risks", "params": {}, "prompt": "Quels sont les risques sur le planning du projet ?"})
    if design:
        queries.append({"id": "mg_q_drc", "params": {}, "prompt": "Lance la DRC et résume l'état du schéma."})

    quick = [
        {"id": "mg_quick_report", "prompt": "Rédige un point d'avancement hebdomadaire du projet (fait, en cours, en retard, prochaines étapes)."},
        {"id": "mg_quick_plan", "prompt": "Propose des jalons et des tâches pour ce projet à partir de sa fiche et de ses documents."},
        {"id": "mg_quick_late", "prompt": "Quelles tâches sont en retard ?"},
        {"id": "mg_quick_dels", "prompt": "Propose les livrables attendus pour ce projet (folios, nomenclature, borniers, PDF…)."},
    ]
    pending = _pending_count(store, project_id) if design else 0
    return {"project": {"id": project_id, "title": snap["title"], "revision_count": ind["revisions"], "pending": pending,
                        "type": snap["type"]},
            "module": "manage", "insights": insights, "queries": queries, "actions": actions, "quick": quick}


def _build(store, project_id: Optional[str], now: Optional[float] = None) -> dict:
    now = now or time.time()
    quick_empty = [
        {"id": "new_demo", "prompt": "Crée un projet « Démo » avec un départ moteur direct 5,5 kW"},
        {"id": "new_pump", "prompt": "Crée un projet « Station de pompage » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC"},
        {"id": "new_lighting", "prompt": "Crée un projet « Atelier » avec un circuit d'éclairage et une alimentation 24 VDC 5 A"},
        {"id": "help", "prompt": "Que sais-tu faire ?"},
    ]
    if not project_id:
        return {
            "project": None,
            "insights": [{"id": "no_project", "icon": "folder", "tone": "info", "params": {}}],
            "queries": [
                {"id": "what_can", "prompt": "Que sais-tu faire ?"},
                {"id": "how_start", "prompt": "Comment créer un projet avec des départs moteurs ?"},
            ],
            "actions": [{"id": "create_first", "icon": "plus", "tone": "info", "params": {},
                         "prompt": quick_empty[0]["prompt"]}],
            "quick": quick_empty,
        }

    project = store.load_project(project_id)
    c = _counts(project)
    findings = [f.to_dict() for f in run_drc(project)]
    by_sev = Counter(f["severity"] for f in findings)
    pending = _pending_count(store, project_id)
    revs = _revisions(store, project_id)
    last24 = sum(1 for ts, _ in revs if now - ts < 86400)
    agent24 = sum(1 for ts, actor in revs if now - ts < 86400 and '"agent"' in actor)

    # ---------------------------------------------------------- key insights
    insights = [{"id": "content", "icon": "layers", "tone": "info",
                 "params": {"folios": c["folios"], "devices": c["devices"], "conductors": c["conductors"]}}]
    if by_sev.get("error"):
        insights.append({"id": "drc_errors", "icon": "alert", "tone": "bad",
                         "params": {"errors": by_sev["error"], "warnings": by_sev.get("warning", 0)}})
    elif by_sev.get("warning"):
        insights.append({"id": "drc_warnings", "icon": "warn", "tone": "warn", "params": {"warnings": by_sev["warning"]}})
    else:
        insights.append({"id": "drc_ok", "icon": "check", "tone": "good", "params": {"infos": by_sev.get("info", 0)}})
    if c["terminals"]:
        pct = round(100 * (c["terminals"] - c["unconnected"]) / c["terminals"])
        insights.append({"id": "wiring", "icon": "plug", "tone": "good" if c["unconnected"] == 0 else "warn" if pct >= 70 else "bad",
                         "params": {"pct": pct, "open": c["unconnected"], "total": c["terminals"]}})
    if c["motors"] or c["contactors"]:
        insights.append({"id": "power", "icon": "motor", "tone": "info",
                         "params": {"motors": c["motors"], "contactors": c["contactors"], "breakers": c["breakers"]}})
    if c["labelled"]:
        pct = round(100 * c["with_part"] / c["labelled"])
        insights.append({"id": "parts", "icon": "box", "tone": "good" if pct == 100 else "warn" if pct >= 50 else "info",
                         "params": {"pct": pct, "missing": c["labelled"] - c["with_part"]}})
    if revs:
        insights.append({"id": "activity", "icon": "clock", "tone": "info",
                         "params": {"ago": _ago(revs[0][0], now), "day": last24, "agent": agent24}})

    # ----------------------------------------------------- recommended actions
    actions = []
    if pending:
        actions.append({"id": "pending", "icon": "hourglass", "tone": "warn", "params": {"n": pending}, "scroll": "proposal"})
    groups = defaultdict(list)
    for f in findings:
        groups[f["rule_id"]].append(f)
    for rule, items in sorted(groups.items(), key=lambda kv: (SEVERITY_ORDER.get(kv[1][0]["severity"], 3), -len(kv[1]))):
        icon, prompt = RULE_ACTIONS.get(rule, ("alert", f"Lance la DRC et explique les anomalies {rule}, puis propose une correction."))
        sev = items[0]["severity"]
        actions.append({"id": "drc_rule", "icon": icon, "tone": "bad" if sev == "error" else "warn" if sev == "warning" else "info",
                        "params": {"rule": rule, "n": len(items)}, "prompt": prompt})
    if c["unconnected"] and "connectivity.unconnected_terminal_validated" not in groups:
        actions.append({"id": "unconnected", "icon": "plug", "tone": "warn", "params": {"n": c["unconnected"]},
                        "prompt": "Liste les bornes non raccordées et propose les raccordements manquants."})
    power = _power_folios(project)
    if len(power) >= 2 and len(power) <= 8:
        actions.append({"id": "merge_power", "icon": "merge", "tone": "info", "params": {"n": len(power)},
                        "prompt": "Fusionne les folios de puissance sur un seul folio avec une arrivée commune."})
    if c["unnumbered"] and c["conductors"]:
        actions.append({"id": "number_wires", "icon": "hash", "tone": "info", "params": {"n": c["unnumbered"]},
                        "prompt": "Numérote les conducteurs du projet, un numéro par potentiel."})
    if c["labelled"] and c["with_part"] < c["labelled"] and "documentation.validated_without_part" not in groups:
        actions.append({"id": "parts", "icon": "box", "tone": "info", "params": {"n": c["labelled"] - c["with_part"]},
                        "prompt": "Affiche la nomenclature et propose des références fabricant pour les éléments qui n'en ont pas."})
    if c["folios"] == 0:
        actions.append({"id": "first_circuit", "icon": "plus", "tone": "info", "params": {},
                        "prompt": "Ajoute un départ moteur direct 4 kW"})
    if not actions:
        actions.append({"id": "all_good", "icon": "check", "tone": "good", "params": {},
                        "prompt": "Lance la DRC et résume l'état du projet."})

    # ------------------------------------------------------- suggested queries
    queries = []
    if by_sev.get("error") or by_sev.get("warning"):
        queries.append({"id": "why_drc", "params": {"n": by_sev.get("error", 0) + by_sev.get("warning", 0)},
                        "prompt": "Lance la DRC : pourquoi signale-t-elle ces anomalies et par quoi commencer ?"})
    if c["motors"]:
        queries.append({"id": "motors", "params": {"n": c["motors"]},
                        "prompt": "Quels sont les moteurs du projet, avec leur puissance, leur protection et leur contacteur ?"})
    if c["contactors"]:
        queries.append({"id": "count_km", "params": {}, "prompt": "Combien de contacteurs ?"})
    if c["folios"]:
        queries.append({"id": "folios", "params": {"n": c["folios"]}, "prompt": "Quels sont les folios du projet ?"})
    if c["unconnected"]:
        queries.append({"id": "unconnected", "params": {"n": c["unconnected"]}, "prompt": "Quelles sont les bornes non raccordées ?"})
    if revs and len(revs) > 1:
        queries.append({"id": "changes", "params": {}, "prompt": "Qu'est-ce qui a changé dans les dernières révisions ?"})
    queries.append({"id": "potentials", "params": {}, "prompt": "Explique-moi les potentiels du projet et leurs numéros de fil."})

    quick = [
        {"id": "dol", "prompt": "Ajoute un départ moteur direct 4 kW"},
        {"id": "rev", "prompt": "Ajoute un inverseur de sens de marche 2,2 kW"},
        {"id": "psu", "prompt": "Ajoute une alimentation 24 VDC 5 A"},
        {"id": "light", "prompt": "Ajoute un circuit d'éclairage"},
        {"id": "drc", "prompt": "Lance la DRC"},
        {"id": "bom", "prompt": "Affiche la nomenclature"},
    ]

    return {
        "project": {"id": project_id, "title": project.title, "revision_count": len(revs), "pending": pending},
        "insights": insights,
        "queries": queries,
        "actions": actions,
        "quick": quick,
    }
