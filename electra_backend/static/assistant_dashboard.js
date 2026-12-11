"use strict";
/* Electra — Agent 6: assistant dashboard (v0.3.6).
 *
 * Four cards at the top of the AI Assistant panel, in the spirit of the
 * etap AI assistant: Suggested queries, Key insights, Recommended actions,
 * Quick prompts. Data: GET /assistant/dashboard?project_id=… — computed
 * deterministically on the server (model counts, DRC, revision history);
 * nothing here changes the project. A click only SENDS A MESSAGE to the
 * assistant (aiSend), so every change still goes through the tools,
 * the pipeline and the Apply / Reject gate.
 *
 * Expanded while the conversation is empty, collapsed to a one-line bar
 * as soon as a message is sent (button in the panel header to reopen).
 * Refreshed after each turn, each Apply / Reject and each project change.
 * Uses globals from app.js / assistant.js: state, aiSend, aiDecide, openProject.
 */

(function assistantDashboard() {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);

  const S = {
    fr: {
      "aid.ins.pf_count.t": "{n} projet(s) actif(s)", "aid.ins.pf_count.d": "{sch} schématique(s) · {non} non schématique(s)", "aid.ins.pf_late.t": "{n} projet(s) avec des tâches en retard", "aid.ins.pf_late.d": "{tasks} tâche(s) en retard au total", "aid.ins.pf_soon.t": "{n} jalon(s) dans les 14 jours", "aid.ins.pf_soon.d": "Prochain jalon de chaque projet", "aid.ins.pf_over.t": "{n} projet(s) à échéance dépassée", "aid.ins.pf_over.d": "Non livrés à la date prévue", "aid.ins.pf_drc.t": "{n} projet(s) schématique(s) avec erreurs DRC", "aid.ins.pf_drc.d": "À corriger avant diffusion", "aid.act.pf_late_project.t": "Faire le point sur « {title} »", "aid.act.pf_late_project.d": "{n} tâche(s) en retard — replanning proposé", "aid.act.pf_overdue.t": "Projets en dépassement", "aid.act.pf_overdue.d": "{n} projet(s) au-delà de leur échéance", "aid.act.pf_loose.t": "Compléter les fiches projet", "aid.act.pf_loose.d": "{n} projet(s) sans chef de projet, échéance ou type", "aid.act.pf_all_good.t": "Portefeuille à jour", "aid.act.pf_all_good.d": "Résumer l'état de tous les projets", "aid.q.pf_q_summary": "Résume l'état du portefeuille", "aid.q.pf_q_late": "Quels projets sont en retard ?", "aid.q.pf_q_soon": "Jalons des deux prochaines semaines", "aid.q.pf_q_drc": "Projets schématiques avec erreurs DRC", "aid.k.pf_quick_report": "Point hebdomadaire", "aid.k.pf_quick_late": "Retards", "aid.k.pf_quick_missing": "Fiches incomplètes",
      "aid.ins.mg_kind.t": "Projet non schématique", "aid.act.mg_category.t": "Définir le type de projet", "aid.act.mg_category.d": "Proposé par l'assistant (Engineering, Manufacturing… ou un nouveau type)", "aid.ins.mg_kind.d": "{n} sous-projet(s)", "aid.ins.mg_tasks.t": "Tâches : {open} ouverte(s) sur {total}", "aid.ins.mg_tasks.d": "{late} en retard", "aid.ins.mg_next.t": "Prochain jalon : {title}", "aid.ins.mg_next.d": "Échéance {date}", "aid.ins.mg_no_next.t": "Aucun jalon en attente", "aid.ins.mg_no_next.d": "Planifiez les étapes clés du projet", "aid.ins.mg_dels.t": "Livrables : {issued} émis sur {total}", "aid.ins.mg_dels.d": "{approved} validé(s)", "aid.ins.mg_version_ok.t": "Version {label} à jour", "aid.ins.mg_version_ok.d": "Le schéma n'a pas changé depuis", "aid.ins.mg_version_changed.t": "Version {label} dépassée", "aid.ins.mg_version_changed.d": "Le schéma a changé depuis cette version", "aid.ins.mg_no_version.t": "Aucune version", "aid.ins.mg_no_version.d": "L'état du schéma n'a jamais été figé", "aid.ins.mg_subs.t": "{n} sous-projet(s)", "aid.ins.mg_subs.d": "Suivis dans l'onglet Sous-projets", "aid.ins.mg_docs.t": "{n} document(s) du projet", "aid.ins.mg_docs.d": "Cahier des charges, offre… lisibles par l'assistant", "aid.act.mg_late.t": "Replanifier les tâches en retard", "aid.act.mg_late.d": "{n} tâche(s) en retard", "aid.act.mg_analyze.t": "Analyser « {name} »", "aid.act.mg_analyze.d": "Résumé, puis fiche, jalons, tâches et livrables proposés", "aid.act.mg_sheet.t": "Compléter la fiche projet", "aid.act.mg_sheet.d": "{n} champ(s) clé(s) vide(s) : client, chef de projet, échéance", "aid.act.mg_plan.t": "Préparer le planning", "aid.act.mg_plan.d": "Jalons et tâches proposés à partir de la fiche et des documents", "aid.act.mg_loose.t": "Compléter les tâches", "aid.act.mg_loose.d": "{n} tâche(s) sans responsable ou sans échéance", "aid.act.mg_dels_plan.t": "Définir les livrables", "aid.act.mg_dels_plan.d": "Folios, nomenclature, borniers, PDF…", "aid.act.mg_next_version.t": "Créer la version suivante ?", "aid.act.mg_next_version.d": "Le schéma a changé depuis la version {label}", "aid.act.mg_first_version.t": "Figer une première version", "aid.act.mg_first_version.d": "Version A de l'état actuel du schéma", "aid.act.mg_all_good.t": "Projet à jour", "aid.act.mg_all_good.d": "Résumer l'avancement du projet", "aid.q.mg_summary": "Résume l'avancement du projet", "aid.q.mg_q_late": "Quelles sont les {n} tâche(s) en retard ?", "aid.q.mg_q_next": "Que reste-t-il pour le jalon « {title} » ?", "aid.q.mg_q_dels": "Où en sont les {n} livrable(s) ?", "aid.q.mg_q_subs": "Point sur les {n} sous-projet(s)", "aid.q.mg_q_risks": "Quels risques sur le planning ?", "aid.q.mg_q_drc": "État du schéma (DRC)", "aid.k.mg_quick_report": "Point d'avancement", "aid.k.mg_quick_plan": "Planning", "aid.k.mg_quick_late": "Retards", "aid.k.mg_quick_dels": "Livrables",
      "aid.title": "Tableau de bord", "aid.toggle.tip": "Afficher / masquer le tableau de bord de l'assistant",
      "aid.fold": "Replier", "aid.foldAll": "Tout replier", "aid.unfoldAll": "Tout déplier", "aid.hide": "Masquer", "aid.unfold": "Déplier", "aid.refresh": "Actualiser", "aid.all": "Voir tout", "aid.less": "Réduire", "aid.loading": "Analyse du projet…",
      "aid.err": "Tableau de bord indisponible : {msg}",
      "aid.sec.queries": "Questions suggérées", "aid.sec.insights": "Indicateurs clés",
      "aid.sec.actions": "Actions recommandées", "aid.sec.quick": "Invites rapides",
      "aid.bar": "{n} action(s) recommandée(s) · {i}",
      "aid.ago.s": "{n} s", "aid.ago.min": "{n} min", "aid.ago.h": "{n} h", "aid.ago.d": "{n} j",
      "aid.ins.no_project.t": "Aucun projet ouvert", "aid.ins.no_project.d": "Créez un projet avec l'assistant ou importez un projet existant.",
      "aid.ins.content.t": "{folios} folio(s) · {devices} élément(s)", "aid.ins.content.d": "{conductors} conducteur(s) dans le projet",
      "aid.ins.drc_errors.t": "DRC : {errors} erreur(s)", "aid.ins.drc_errors.d": "{warnings} avertissement(s) — à corriger avant diffusion",
      "aid.ins.drc_warnings.t": "DRC : {warnings} avertissement(s)", "aid.ins.drc_warnings.d": "Aucune erreur bloquante",
      "aid.ins.drc_ok.t": "DRC : aucune anomalie", "aid.ins.drc_ok.d": "Contrôle déterministe de la dernière révision",
      "aid.ins.wiring.t": "Câblage : {pct} % des bornes raccordées", "aid.ins.wiring.d": "{open} borne(s) libre(s) sur {total}",
      "aid.ins.power.t": "{motors} moteur(s) · {contactors} contacteur(s)", "aid.ins.power.d": "{breakers} appareil(s) de protection (Q…)",
      "aid.ins.parts.t": "Références fabricant : {pct} %", "aid.ins.parts.d": "{missing} élément(s) sans référence",
      "aid.ins.activity.t": "Dernière modification il y a {ago}", "aid.ins.activity.d": "{day} révision(s) en 24 h, dont {agent} par l'assistant",
      "aid.act.pending.t": "{n} proposition(s) en attente", "aid.act.pending.d": "Examinez l'aperçu, puis Appliquer ou Rejeter",
      "aid.act.unconnected.t": "Raccorder les bornes libres", "aid.act.unconnected.d": "{n} borne(s) non raccordée(s)",
      "aid.act.merge_power.t": "Regrouper les folios de puissance", "aid.act.merge_power.d": "{n} folios → 1 folio, arrivée commune",
      "aid.act.number_wires.t": "Numéroter les conducteurs", "aid.act.number_wires.d": "{n} fil(s) sans numéro — un n° par potentiel",
      "aid.act.parts.t": "Compléter la nomenclature", "aid.act.parts.d": "{n} élément(s) sans référence fabricant",
      "aid.act.first_circuit.t": "Ajouter un premier circuit", "aid.act.first_circuit.d": "Départ moteur direct 4 kW",
      "aid.act.create_first.t": "Créer un premier projet", "aid.act.create_first.d": "Projet « Démo » avec un départ moteur",
      "aid.act.all_good.t": "Projet cohérent", "aid.act.all_good.d": "Relancer la DRC et résumer l'état du projet",
      "aid.act.drc_rule.d": "DRC : {n} occurrence(s)", "aid.rule.default": "Traiter la règle {rule}",
      "aid.rule.naming.duplicate_designation": "Corriger les repères en double",
      "aid.rule.connectivity.unconnected_terminal_validated": "Raccorder les éléments validés",
      "aid.rule.connectivity.unresolved_conductor": "Réparer les conducteurs orphelins",
      "aid.rule.documentation.validated_without_part": "Affecter un article aux éléments validés",
      "aid.rule.links.dangling_link": "Réparer les liens maître / esclave",
      "aid.rule.xref.slave_without_master": "Rattacher les contacts à leur bobine",
      "aid.rule.xref.slave_multiple_masters": "Corriger les esclaves à plusieurs maîtres",
      "aid.rule.report.unlinked": "Apparier les renvois de folio",
      "aid.rule.numbering.inconsistent_potential": "Harmoniser les numéros de fil",
      "aid.rule.numbering.duplicate_wire_number": "Corriger les numéros de fil en double",
      "aid.rule.layout.outside_border": "Replacer les éléments hors cadre",
      "aid.q.why_drc": "Pourquoi la DRC signale {n} anomalie(s) ?", "aid.q.motors": "Moteurs du projet ({n}) et leurs protections",
      "aid.q.count_km": "Combien de contacteurs ?", "aid.q.folios": "Liste des folios du projet ({n})",
      "aid.q.unconnected": "Quelles bornes ne sont pas raccordées ?", "aid.q.changes": "Qu'est-ce qui a changé récemment ?",
      "aid.q.potentials": "Explique les potentiels et leurs numéros de fil", "aid.q.what_can": "Que sait faire l'assistant ?",
      "aid.q.how_start": "Comment créer un projet avec des départs moteurs ?",
      "aid.k.dol": "Départ moteur direct", "aid.k.rev": "Inverseur de sens", "aid.k.psu": "Alimentation 24 VDC",
      "aid.k.light": "Éclairage", "aid.k.drc": "Lancer la DRC", "aid.k.bom": "Nomenclature",
      "aid.k.new_demo": "Projet démo", "aid.k.new_pump": "Station de pompage", "aid.k.new_lighting": "Atelier éclairé", "aid.k.help": "Aide",
    },
    en: {
      "aid.ins.pf_count.t": "{n} active project(s)", "aid.ins.pf_count.d": "{sch} schematic · {non} non-schematic", "aid.ins.pf_late.t": "{n} project(s) with late tasks", "aid.ins.pf_late.d": "{tasks} late task(s) in total", "aid.ins.pf_soon.t": "{n} milestone(s) within 14 days", "aid.ins.pf_soon.d": "Next milestone of each project", "aid.ins.pf_over.t": "{n} project(s) past their due date", "aid.ins.pf_over.d": "Not delivered on the planned date", "aid.ins.pf_drc.t": "{n} schematic project(s) with DRC errors", "aid.ins.pf_drc.d": "Fix before issuing", "aid.act.pf_late_project.t": "Review “{title}”", "aid.act.pf_late_project.d": "{n} late task(s) — rescheduling proposed", "aid.act.pf_overdue.t": "Overdue projects", "aid.act.pf_overdue.d": "{n} project(s) past their due date", "aid.act.pf_loose.t": "Complete the project sheets", "aid.act.pf_loose.d": "{n} project(s) without manager, due date or type", "aid.act.pf_all_good.t": "Portfolio up to date", "aid.act.pf_all_good.d": "Summarise the state of all projects", "aid.q.pf_q_summary": "Summarise the portfolio", "aid.q.pf_q_late": "Which projects are late?", "aid.q.pf_q_soon": "Milestones of the next two weeks", "aid.q.pf_q_drc": "Schematic projects with DRC errors", "aid.k.pf_quick_report": "Weekly report", "aid.k.pf_quick_late": "Delays", "aid.k.pf_quick_missing": "Incomplete sheets",
      "aid.ins.mg_kind.t": "Non-schematic project", "aid.act.mg_category.t": "Set the project type", "aid.act.mg_category.d": "Proposed by the assistant (Engineering, Manufacturing… or a new type)", "aid.ins.mg_kind.d": "{n} sub-project(s)", "aid.ins.mg_tasks.t": "Tasks: {open} open out of {total}", "aid.ins.mg_tasks.d": "{late} late", "aid.ins.mg_next.t": "Next milestone: {title}", "aid.ins.mg_next.d": "Due {date}", "aid.ins.mg_no_next.t": "No milestone pending", "aid.ins.mg_no_next.d": "Plan the key steps of the project", "aid.ins.mg_dels.t": "Deliverables: {issued} issued out of {total}", "aid.ins.mg_dels.d": "{approved} approved", "aid.ins.mg_version_ok.t": "Version {label} up to date", "aid.ins.mg_version_ok.d": "The schematic has not changed since", "aid.ins.mg_version_changed.t": "Version {label} outdated", "aid.ins.mg_version_changed.d": "The schematic changed since this version", "aid.ins.mg_no_version.t": "No version", "aid.ins.mg_no_version.d": "The schematic state was never frozen", "aid.ins.mg_subs.t": "{n} sub-project(s)", "aid.ins.mg_subs.d": "Followed in the Sub-projects tab", "aid.ins.mg_docs.t": "{n} project document(s)", "aid.ins.mg_docs.d": "Specification, offer… readable by the assistant", "aid.act.mg_late.t": "Reschedule the late tasks", "aid.act.mg_late.d": "{n} late task(s)", "aid.act.mg_analyze.t": "Analyse “{name}”", "aid.act.mg_analyze.d": "Summary, then proposed sheet, milestones, tasks and deliverables", "aid.act.mg_sheet.t": "Complete the project sheet", "aid.act.mg_sheet.d": "{n} key field(s) empty: client, project manager, due date", "aid.act.mg_plan.t": "Prepare the schedule", "aid.act.mg_plan.d": "Milestones and tasks proposed from the sheet and the documents", "aid.act.mg_loose.t": "Complete the tasks", "aid.act.mg_loose.d": "{n} task(s) without an owner or a due date", "aid.act.mg_dels_plan.t": "Define the deliverables", "aid.act.mg_dels_plan.d": "Folios, bill of materials, terminal strips, PDF…", "aid.act.mg_next_version.t": "Create the next version?", "aid.act.mg_next_version.d": "The schematic changed since version {label}", "aid.act.mg_first_version.t": "Freeze a first version", "aid.act.mg_first_version.d": "Version A of the current schematic", "aid.act.mg_all_good.t": "Project up to date", "aid.act.mg_all_good.d": "Summarise the project's progress", "aid.q.mg_summary": "Summarise the project's progress", "aid.q.mg_q_late": "Which are the {n} late task(s)?", "aid.q.mg_q_next": "What is left for milestone “{title}”?", "aid.q.mg_q_dels": "Where do the {n} deliverable(s) stand?", "aid.q.mg_q_subs": "Review the {n} sub-project(s)", "aid.q.mg_q_risks": "What risks on the schedule?", "aid.q.mg_q_drc": "State of the schematic (DRC)", "aid.k.mg_quick_report": "Progress report", "aid.k.mg_quick_plan": "Schedule", "aid.k.mg_quick_late": "Delays", "aid.k.mg_quick_dels": "Deliverables",
      "aid.title": "Dashboard", "aid.toggle.tip": "Show / hide the assistant dashboard",
      "aid.fold": "Collapse", "aid.foldAll": "Collapse all", "aid.unfoldAll": "Expand all", "aid.hide": "Hide", "aid.unfold": "Expand", "aid.refresh": "Refresh", "aid.all": "See all", "aid.less": "Show less", "aid.loading": "Analysing the project…",
      "aid.err": "Dashboard unavailable: {msg}",
      "aid.sec.queries": "Suggested Queries", "aid.sec.insights": "Key Insights",
      "aid.sec.actions": "Recommended Actions", "aid.sec.quick": "Quick Prompts",
      "aid.bar": "{n} recommended action(s) · {i}",
      "aid.ago.s": "{n} s", "aid.ago.min": "{n} min", "aid.ago.h": "{n} h", "aid.ago.d": "{n} d",
      "aid.ins.no_project.t": "No project open", "aid.ins.no_project.d": "Create a project with the assistant or import an existing project.",
      "aid.ins.content.t": "{folios} folio(s) · {devices} element(s)", "aid.ins.content.d": "{conductors} conductor(s) in the project",
      "aid.ins.drc_errors.t": "DRC: {errors} error(s)", "aid.ins.drc_errors.d": "{warnings} warning(s) — fix before issuing",
      "aid.ins.drc_warnings.t": "DRC: {warnings} warning(s)", "aid.ins.drc_warnings.d": "No blocking error",
      "aid.ins.drc_ok.t": "DRC: no finding", "aid.ins.drc_ok.d": "Deterministic check of the latest revision",
      "aid.ins.wiring.t": "Wiring: {pct}% of terminals connected", "aid.ins.wiring.d": "{open} free terminal(s) out of {total}",
      "aid.ins.power.t": "{motors} motor(s) · {contactors} contactor(s)", "aid.ins.power.d": "{breakers} protective device(s) (Q…)",
      "aid.ins.parts.t": "Manufacturer references: {pct}%", "aid.ins.parts.d": "{missing} element(s) without a reference",
      "aid.ins.activity.t": "Last change {ago} ago", "aid.ins.activity.d": "{day} revision(s) in 24 h, {agent} by the assistant",
      "aid.act.pending.t": "{n} proposal(s) waiting", "aid.act.pending.d": "Review the preview, then Apply or Reject",
      "aid.act.unconnected.t": "Connect the free terminals", "aid.act.unconnected.d": "{n} unconnected terminal(s)",
      "aid.act.merge_power.t": "Group the power folios", "aid.act.merge_power.d": "{n} folios → 1 folio, shared supply",
      "aid.act.number_wires.t": "Number the conductors", "aid.act.number_wires.d": "{n} wire(s) without a number — one per potential",
      "aid.act.parts.t": "Complete the bill of materials", "aid.act.parts.d": "{n} element(s) without a manufacturer reference",
      "aid.act.first_circuit.t": "Add a first circuit", "aid.act.first_circuit.d": "4 kW direct-on-line starter",
      "aid.act.create_first.t": "Create a first project", "aid.act.create_first.d": "“Demo” project with a motor starter",
      "aid.act.all_good.t": "Project is consistent", "aid.act.all_good.d": "Re-run the DRC and summarise the project",
      "aid.act.drc_rule.d": "DRC: {n} occurrence(s)", "aid.rule.default": "Address rule {rule}",
      "aid.rule.naming.duplicate_designation": "Fix duplicate designations",
      "aid.rule.connectivity.unconnected_terminal_validated": "Connect the validated elements",
      "aid.rule.connectivity.unresolved_conductor": "Repair orphan conductors",
      "aid.rule.documentation.validated_without_part": "Assign a part to validated elements",
      "aid.rule.links.dangling_link": "Repair master / slave links",
      "aid.rule.xref.slave_without_master": "Link contacts to their coil",
      "aid.rule.xref.slave_multiple_masters": "Fix slaves with several masters",
      "aid.rule.report.unlinked": "Pair the folio reports",
      "aid.rule.numbering.inconsistent_potential": "Harmonise wire numbers",
      "aid.rule.numbering.duplicate_wire_number": "Fix duplicate wire numbers",
      "aid.rule.layout.outside_border": "Move elements back inside the frame",
      "aid.q.why_drc": "Why does the DRC report {n} finding(s)?", "aid.q.motors": "Project motors ({n}) and their protection",
      "aid.q.count_km": "How many contactors?", "aid.q.folios": "List the project folios ({n})",
      "aid.q.unconnected": "Which terminals are not connected?", "aid.q.changes": "What changed recently?",
      "aid.q.potentials": "Explain the potentials and their wire numbers", "aid.q.what_can": "What can the assistant do?",
      "aid.q.how_start": "How do I create a project with motor starters?",
      "aid.k.dol": "DOL motor starter", "aid.k.rev": "Reversing starter", "aid.k.psu": "24 VDC supply",
      "aid.k.light": "Lighting", "aid.k.drc": "Run the DRC", "aid.k.bom": "Bill of materials",
      "aid.k.new_demo": "Demo project", "aid.k.new_pump": "Pump station", "aid.k.new_lighting": "Lit workshop", "aid.k.help": "Help",
    },
    de: {
      "aid.ins.pf_count.t": "{n} aktive(s) Projekt(e)", "aid.ins.pf_count.d": "{sch} mit Schaltplan · {non} ohne", "aid.ins.pf_late.t": "{n} Projekt(e) mit überfälligen Aufgaben", "aid.ins.pf_late.d": "{tasks} überfällige Aufgabe(n) insgesamt", "aid.ins.pf_soon.t": "{n} Meilenstein(e) in 14 Tagen", "aid.ins.pf_soon.d": "Nächster Meilenstein jedes Projekts", "aid.ins.pf_over.t": "{n} Projekt(e) über dem Termin", "aid.ins.pf_over.d": "Nicht termingerecht geliefert", "aid.ins.pf_drc.t": "{n} Projekt(e) mit DRC-Fehlern", "aid.ins.pf_drc.d": "Vor der Freigabe beheben", "aid.act.pf_late_project.t": "„{title}“ prüfen", "aid.act.pf_late_project.d": "{n} überfällige Aufgabe(n) — Neuplanung vorgeschlagen", "aid.act.pf_overdue.t": "Überfällige Projekte", "aid.act.pf_overdue.d": "{n} Projekt(e) über dem Termin", "aid.act.pf_loose.t": "Steckbriefe vervollständigen", "aid.act.pf_loose.d": "{n} Projekt(e) ohne Leiter, Termin oder Typ", "aid.act.pf_all_good.t": "Portfolio aktuell", "aid.act.pf_all_good.d": "Stand aller Projekte zusammenfassen", "aid.q.pf_q_summary": "Portfolio zusammenfassen", "aid.q.pf_q_late": "Welche Projekte sind im Verzug?", "aid.q.pf_q_soon": "Meilensteine der nächsten zwei Wochen", "aid.q.pf_q_drc": "Projekte mit DRC-Fehlern", "aid.k.pf_quick_report": "Wochenbericht", "aid.k.pf_quick_late": "Verzug", "aid.k.pf_quick_missing": "Unvollständige Steckbriefe",
      "aid.ins.mg_kind.t": "Projekt ohne Schaltplan", "aid.act.mg_category.t": "Projekttyp festlegen", "aid.act.mg_category.d": "Vom Assistenten vorgeschlagen (Engineering, Manufacturing… oder ein neuer Typ)", "aid.ins.mg_kind.d": "{n} Unterprojekt(e)", "aid.ins.mg_tasks.t": "Aufgaben: {open} offen von {total}", "aid.ins.mg_tasks.d": "{late} überfällig", "aid.ins.mg_next.t": "Nächster Meilenstein: {title}", "aid.ins.mg_next.d": "Termin {date}", "aid.ins.mg_no_next.t": "Kein offener Meilenstein", "aid.ins.mg_no_next.d": "Planen Sie die wichtigsten Schritte", "aid.ins.mg_dels.t": "Lieferungen: {issued} von {total} ausgegeben", "aid.ins.mg_dels.d": "{approved} freigegeben", "aid.ins.mg_version_ok.t": "Version {label} aktuell", "aid.ins.mg_version_ok.d": "Schaltplan seitdem unverändert", "aid.ins.mg_version_changed.t": "Version {label} veraltet", "aid.ins.mg_version_changed.d": "Schaltplan seit dieser Version geändert", "aid.ins.mg_no_version.t": "Keine Version", "aid.ins.mg_no_version.d": "Der Schaltplanstand wurde nie eingefroren", "aid.ins.mg_subs.t": "{n} Unterprojekt(e)", "aid.ins.mg_subs.d": "Im Reiter Unterprojekte verfolgt", "aid.ins.mg_docs.t": "{n} Projektdokument(e)", "aid.ins.mg_docs.d": "Lastenheft, Angebot… vom Assistenten lesbar", "aid.act.mg_late.t": "Überfällige Aufgaben neu planen", "aid.act.mg_late.d": "{n} überfällige Aufgabe(n)", "aid.act.mg_analyze.t": "„{name}“ analysieren", "aid.act.mg_analyze.d": "Zusammenfassung, dann Vorschläge für Steckbrief, Meilensteine, Aufgaben, Lieferungen", "aid.act.mg_sheet.t": "Steckbrief vervollständigen", "aid.act.mg_sheet.d": "{n} leere(s) Schlüsselfeld(er)", "aid.act.mg_plan.t": "Planung vorbereiten", "aid.act.mg_plan.d": "Meilensteine und Aufgaben aus Steckbrief und Dokumenten", "aid.act.mg_loose.t": "Aufgaben vervollständigen", "aid.act.mg_loose.d": "{n} Aufgabe(n) ohne Verantwortlichen oder Termin", "aid.act.mg_dels_plan.t": "Lieferungen festlegen", "aid.act.mg_dels_plan.d": "Blätter, Stückliste, Klemmenpläne, PDF…", "aid.act.mg_next_version.t": "Nächste Version anlegen?", "aid.act.mg_next_version.d": "Schaltplan seit Version {label} geändert", "aid.act.mg_first_version.t": "Erste Version einfrieren", "aid.act.mg_first_version.d": "Version A des aktuellen Schaltplans", "aid.act.mg_all_good.t": "Projekt aktuell", "aid.act.mg_all_good.d": "Projektfortschritt zusammenfassen", "aid.q.mg_summary": "Projektfortschritt zusammenfassen", "aid.q.mg_q_late": "Welche {n} Aufgabe(n) sind überfällig?", "aid.q.mg_q_next": "Was fehlt noch für den Meilenstein „{title}“?", "aid.q.mg_q_dels": "Stand der {n} Lieferung(en)?", "aid.q.mg_q_subs": "Überblick über {n} Unterprojekt(e)", "aid.q.mg_q_risks": "Welche Terminrisiken?", "aid.q.mg_q_drc": "Zustand des Schaltplans (DRC)", "aid.k.mg_quick_report": "Fortschrittsbericht", "aid.k.mg_quick_plan": "Planung", "aid.k.mg_quick_late": "Verzug", "aid.k.mg_quick_dels": "Lieferungen",
      "aid.title": "Übersicht", "aid.toggle.tip": "Übersicht des Assistenten ein-/ausblenden",
      "aid.fold": "Einklappen", "aid.foldAll": "Alle einklappen", "aid.unfoldAll": "Alle ausklappen", "aid.hide": "Ausblenden", "aid.unfold": "Ausklappen", "aid.refresh": "Aktualisieren", "aid.all": "Alle anzeigen", "aid.less": "Weniger", "aid.loading": "Projekt wird analysiert…",
      "aid.err": "Übersicht nicht verfügbar: {msg}",
      "aid.sec.queries": "Vorgeschlagene Fragen", "aid.sec.insights": "Kennzahlen",
      "aid.sec.actions": "Empfohlene Aktionen", "aid.sec.quick": "Schnellbefehle",
      "aid.bar": "{n} empfohlene Aktion(en) · {i}",
      "aid.ago.s": "{n} s", "aid.ago.min": "{n} min", "aid.ago.h": "{n} h", "aid.ago.d": "{n} T",
      "aid.ins.no_project.t": "Kein Projekt geöffnet", "aid.ins.no_project.d": "Erstellen Sie ein Projekt mit dem Assistenten oder importieren Sie ein vorhandenes Projekt.",
      "aid.ins.content.t": "{folios} Blatt/Blätter · {devices} Element(e)", "aid.ins.content.d": "{conductors} Leiter im Projekt",
      "aid.ins.drc_errors.t": "DRC: {errors} Fehler", "aid.ins.drc_errors.d": "{warnings} Warnung(en) — vor der Freigabe beheben",
      "aid.ins.drc_warnings.t": "DRC: {warnings} Warnung(en)", "aid.ins.drc_warnings.d": "Kein blockierender Fehler",
      "aid.ins.drc_ok.t": "DRC: keine Befunde", "aid.ins.drc_ok.d": "Deterministische Prüfung der letzten Revision",
      "aid.ins.wiring.t": "Verdrahtung: {pct} % der Klemmen angeschlossen", "aid.ins.wiring.d": "{open} freie Klemme(n) von {total}",
      "aid.ins.power.t": "{motors} Motor(en) · {contactors} Schütz(e)", "aid.ins.power.d": "{breakers} Schutzgerät(e) (Q…)",
      "aid.ins.parts.t": "Herstellerreferenzen: {pct} %", "aid.ins.parts.d": "{missing} Element(e) ohne Referenz",
      "aid.ins.activity.t": "Letzte Änderung vor {ago}", "aid.ins.activity.d": "{day} Revision(en) in 24 h, davon {agent} vom Assistenten",
      "aid.act.pending.t": "{n} Vorschlag/Vorschläge offen", "aid.act.pending.d": "Vorschau prüfen, dann Übernehmen oder Ablehnen",
      "aid.act.unconnected.t": "Freie Klemmen anschließen", "aid.act.unconnected.d": "{n} nicht angeschlossene Klemme(n)",
      "aid.act.merge_power.t": "Leistungsblätter zusammenfassen", "aid.act.merge_power.d": "{n} Blätter → 1 Blatt, gemeinsame Einspeisung",
      "aid.act.number_wires.t": "Leiter nummerieren", "aid.act.number_wires.d": "{n} Leiter ohne Nummer — eine pro Potenzial",
      "aid.act.parts.t": "Stückliste vervollständigen", "aid.act.parts.d": "{n} Element(e) ohne Herstellerreferenz",
      "aid.act.first_circuit.t": "Ersten Stromkreis hinzufügen", "aid.act.first_circuit.d": "Direktanlauf 4 kW",
      "aid.act.create_first.t": "Erstes Projekt erstellen", "aid.act.create_first.d": "Projekt „Demo“ mit Motorabgang",
      "aid.act.all_good.t": "Projekt konsistent", "aid.act.all_good.d": "DRC erneut ausführen und Projekt zusammenfassen",
      "aid.act.drc_rule.d": "DRC: {n} Vorkommen", "aid.rule.default": "Regel {rule} bearbeiten",
      "aid.rule.naming.duplicate_designation": "Doppelte Kennzeichen korrigieren",
      "aid.rule.connectivity.unconnected_terminal_validated": "Freigegebene Elemente anschließen",
      "aid.rule.connectivity.unresolved_conductor": "Verwaiste Leiter reparieren",
      "aid.rule.documentation.validated_without_part": "Freigegebenen Elementen einen Artikel zuweisen",
      "aid.rule.links.dangling_link": "Master-/Slave-Verknüpfungen reparieren",
      "aid.rule.xref.slave_without_master": "Kontakte ihrer Spule zuordnen",
      "aid.rule.xref.slave_multiple_masters": "Slaves mit mehreren Mastern korrigieren",
      "aid.rule.report.unlinked": "Blattverweise paaren",
      "aid.rule.numbering.inconsistent_potential": "Leiternummern vereinheitlichen",
      "aid.rule.numbering.duplicate_wire_number": "Doppelte Leiternummern korrigieren",
      "aid.rule.layout.outside_border": "Elemente in den Rahmen zurücksetzen",
      "aid.q.why_drc": "Warum meldet die DRC {n} Befund(e)?", "aid.q.motors": "Motoren des Projekts ({n}) und ihr Schutz",
      "aid.q.count_km": "Wie viele Schütze?", "aid.q.folios": "Blätter des Projekts auflisten ({n})",
      "aid.q.unconnected": "Welche Klemmen sind nicht angeschlossen?", "aid.q.changes": "Was hat sich zuletzt geändert?",
      "aid.q.potentials": "Potenziale und Leiternummern erklären", "aid.q.what_can": "Was kann der Assistent?",
      "aid.q.how_start": "Wie erstelle ich ein Projekt mit Motorabgängen?",
      "aid.k.dol": "Direktanlauf", "aid.k.rev": "Wendeschaltung", "aid.k.psu": "Netzteil 24 VDC",
      "aid.k.light": "Beleuchtung", "aid.k.drc": "DRC ausführen", "aid.k.bom": "Stückliste",
      "aid.k.new_demo": "Demoprojekt", "aid.k.new_pump": "Pumpstation", "aid.k.new_lighting": "Werkstatt mit Licht", "aid.k.help": "Hilfe",
    },
    es: {
      "aid.ins.pf_count.t": "{n} proyecto(s) activo(s)", "aid.ins.pf_count.d": "{sch} esquemático(s) · {non} no esquemático(s)", "aid.ins.pf_late.t": "{n} proyecto(s) con tareas con retraso", "aid.ins.pf_late.d": "{tasks} tarea(s) con retraso en total", "aid.ins.pf_soon.t": "{n} hito(s) en 14 días", "aid.ins.pf_soon.d": "Próximo hito de cada proyecto", "aid.ins.pf_over.t": "{n} proyecto(s) con el plazo vencido", "aid.ins.pf_over.d": "No entregados en la fecha prevista", "aid.ins.pf_drc.t": "{n} proyecto(s) esquemático(s) con errores DRC", "aid.ins.pf_drc.d": "Corregir antes de emitir", "aid.act.pf_late_project.t": "Revisar «{title}»", "aid.act.pf_late_project.d": "{n} tarea(s) con retraso — replanificación propuesta", "aid.act.pf_overdue.t": "Proyectos vencidos", "aid.act.pf_overdue.d": "{n} proyecto(s) con el plazo vencido", "aid.act.pf_loose.t": "Completar las fichas", "aid.act.pf_loose.d": "{n} proyecto(s) sin jefe, vencimiento o tipo", "aid.act.pf_all_good.t": "Cartera al día", "aid.act.pf_all_good.d": "Resumir el estado de todos los proyectos", "aid.q.pf_q_summary": "Resume la cartera", "aid.q.pf_q_late": "¿Qué proyectos van con retraso?", "aid.q.pf_q_soon": "Hitos de las dos próximas semanas", "aid.q.pf_q_drc": "Proyectos esquemáticos con errores DRC", "aid.k.pf_quick_report": "Informe semanal", "aid.k.pf_quick_late": "Retrasos", "aid.k.pf_quick_missing": "Fichas incompletas",
      "aid.ins.mg_kind.t": "Proyecto no esquemático", "aid.act.mg_category.t": "Definir el tipo de proyecto", "aid.act.mg_category.d": "Propuesto por el asistente (Engineering, Manufacturing… o un tipo nuevo)", "aid.ins.mg_kind.d": "{n} subproyecto(s)", "aid.ins.mg_tasks.t": "Tareas: {open} abiertas de {total}", "aid.ins.mg_tasks.d": "{late} con retraso", "aid.ins.mg_next.t": "Próximo hito: {title}", "aid.ins.mg_next.d": "Vence el {date}", "aid.ins.mg_no_next.t": "Ningún hito pendiente", "aid.ins.mg_no_next.d": "Planifique las etapas clave del proyecto", "aid.ins.mg_dels.t": "Entregables: {issued} emitidos de {total}", "aid.ins.mg_dels.d": "{approved} validado(s)", "aid.ins.mg_version_ok.t": "Versión {label} al día", "aid.ins.mg_version_ok.d": "El esquema no ha cambiado desde entonces", "aid.ins.mg_version_changed.t": "Versión {label} superada", "aid.ins.mg_version_changed.d": "El esquema cambió desde esta versión", "aid.ins.mg_no_version.t": "Ninguna versión", "aid.ins.mg_no_version.d": "El estado del esquema nunca se ha congelado", "aid.ins.mg_subs.t": "{n} subproyecto(s)", "aid.ins.mg_subs.d": "Seguidos en la pestaña Subproyectos", "aid.ins.mg_docs.t": "{n} documento(s) del proyecto", "aid.ins.mg_docs.d": "Pliego, oferta… legibles por el asistente", "aid.act.mg_late.t": "Replanificar las tareas con retraso", "aid.act.mg_late.d": "{n} tarea(s) con retraso", "aid.act.mg_analyze.t": "Analizar «{name}»", "aid.act.mg_analyze.d": "Resumen y propuesta de ficha, hitos, tareas y entregables", "aid.act.mg_sheet.t": "Completar la ficha del proyecto", "aid.act.mg_sheet.d": "{n} campo(s) clave vacío(s)", "aid.act.mg_plan.t": "Preparar la planificación", "aid.act.mg_plan.d": "Hitos y tareas a partir de la ficha y los documentos", "aid.act.mg_loose.t": "Completar las tareas", "aid.act.mg_loose.d": "{n} tarea(s) sin responsable o sin vencimiento", "aid.act.mg_dels_plan.t": "Definir los entregables", "aid.act.mg_dels_plan.d": "Folios, lista de materiales, borneros, PDF…", "aid.act.mg_next_version.t": "¿Crear la versión siguiente?", "aid.act.mg_next_version.d": "El esquema cambió desde la versión {label}", "aid.act.mg_first_version.t": "Congelar una primera versión", "aid.act.mg_first_version.d": "Versión A del esquema actual", "aid.act.mg_all_good.t": "Proyecto al día", "aid.act.mg_all_good.d": "Resumir el avance del proyecto", "aid.q.mg_summary": "Resume el avance del proyecto", "aid.q.mg_q_late": "¿Cuáles son las {n} tarea(s) con retraso?", "aid.q.mg_q_next": "¿Qué falta para el hito «{title}»?", "aid.q.mg_q_dels": "¿Cómo van los {n} entregable(s)?", "aid.q.mg_q_subs": "Revisión de los {n} subproyecto(s)", "aid.q.mg_q_risks": "¿Qué riesgos en la planificación?", "aid.q.mg_q_drc": "Estado del esquema (DRC)", "aid.k.mg_quick_report": "Informe de avance", "aid.k.mg_quick_plan": "Planificación", "aid.k.mg_quick_late": "Retrasos", "aid.k.mg_quick_dels": "Entregables",
      "aid.title": "Panel", "aid.toggle.tip": "Mostrar / ocultar el panel del asistente",
      "aid.fold": "Contraer", "aid.foldAll": "Contraer todo", "aid.unfoldAll": "Desplegar todo", "aid.hide": "Ocultar", "aid.unfold": "Desplegar", "aid.refresh": "Actualizar", "aid.all": "Ver todo", "aid.less": "Ver menos", "aid.loading": "Analizando el proyecto…",
      "aid.err": "Panel no disponible: {msg}",
      "aid.sec.queries": "Preguntas sugeridas", "aid.sec.insights": "Indicadores clave",
      "aid.sec.actions": "Acciones recomendadas", "aid.sec.quick": "Indicaciones rápidas",
      "aid.bar": "{n} acción(es) recomendada(s) · {i}",
      "aid.ago.s": "{n} s", "aid.ago.min": "{n} min", "aid.ago.h": "{n} h", "aid.ago.d": "{n} d",
      "aid.ins.no_project.t": "Ningún proyecto abierto", "aid.ins.no_project.d": "Cree un proyecto con el asistente o importe un proyecto existente.",
      "aid.ins.content.t": "{folios} folio(s) · {devices} elemento(s)", "aid.ins.content.d": "{conductors} conductor(es) en el proyecto",
      "aid.ins.drc_errors.t": "DRC: {errors} error(es)", "aid.ins.drc_errors.d": "{warnings} aviso(s) — corregir antes de emitir",
      "aid.ins.drc_warnings.t": "DRC: {warnings} aviso(s)", "aid.ins.drc_warnings.d": "Ningún error bloqueante",
      "aid.ins.drc_ok.t": "DRC: sin anomalías", "aid.ins.drc_ok.d": "Control determinista de la última revisión",
      "aid.ins.wiring.t": "Cableado: {pct} % de bornes conectados", "aid.ins.wiring.d": "{open} borne(s) libre(s) de {total}",
      "aid.ins.power.t": "{motors} motor(es) · {contactors} contactor(es)", "aid.ins.power.d": "{breakers} aparato(s) de protección (Q…)",
      "aid.ins.parts.t": "Referencias de fabricante: {pct} %", "aid.ins.parts.d": "{missing} elemento(s) sin referencia",
      "aid.ins.activity.t": "Última modificación hace {ago}", "aid.ins.activity.d": "{day} revisión(es) en 24 h, {agent} del asistente",
      "aid.act.pending.t": "{n} propuesta(s) pendiente(s)", "aid.act.pending.d": "Revise la vista previa y luego Aplicar o Rechazar",
      "aid.act.unconnected.t": "Conectar los bornes libres", "aid.act.unconnected.d": "{n} borne(s) sin conectar",
      "aid.act.merge_power.t": "Agrupar los folios de potencia", "aid.act.merge_power.d": "{n} folios → 1 folio, acometida común",
      "aid.act.number_wires.t": "Numerar los conductores", "aid.act.number_wires.d": "{n} hilo(s) sin número — uno por potencial",
      "aid.act.parts.t": "Completar la lista de materiales", "aid.act.parts.d": "{n} elemento(s) sin referencia de fabricante",
      "aid.act.first_circuit.t": "Añadir un primer circuito", "aid.act.first_circuit.d": "Arranque directo 4 kW",
      "aid.act.create_first.t": "Crear un primer proyecto", "aid.act.create_first.d": "Proyecto «Demo» con un arranque de motor",
      "aid.act.all_good.t": "Proyecto coherente", "aid.act.all_good.d": "Volver a ejecutar la DRC y resumir el proyecto",
      "aid.act.drc_rule.d": "DRC: {n} caso(s)", "aid.rule.default": "Tratar la regla {rule}",
      "aid.rule.naming.duplicate_designation": "Corregir referencias duplicadas",
      "aid.rule.connectivity.unconnected_terminal_validated": "Conectar los elementos validados",
      "aid.rule.connectivity.unresolved_conductor": "Reparar conductores huérfanos",
      "aid.rule.documentation.validated_without_part": "Asignar un artículo a los elementos validados",
      "aid.rule.links.dangling_link": "Reparar enlaces maestro / esclavo",
      "aid.rule.xref.slave_without_master": "Vincular los contactos a su bobina",
      "aid.rule.xref.slave_multiple_masters": "Corregir esclavos con varios maestros",
      "aid.rule.report.unlinked": "Emparejar los reenvíos de folio",
      "aid.rule.numbering.inconsistent_potential": "Armonizar los números de hilo",
      "aid.rule.numbering.duplicate_wire_number": "Corregir números de hilo duplicados",
      "aid.rule.layout.outside_border": "Devolver los elementos al marco",
      "aid.q.why_drc": "¿Por qué la DRC señala {n} anomalía(s)?", "aid.q.motors": "Motores del proyecto ({n}) y sus protecciones",
      "aid.q.count_km": "¿Cuántos contactores?", "aid.q.folios": "Lista de folios del proyecto ({n})",
      "aid.q.unconnected": "¿Qué bornes no están conectados?", "aid.q.changes": "¿Qué ha cambiado recientemente?",
      "aid.q.potentials": "Explica los potenciales y sus números de hilo", "aid.q.what_can": "¿Qué sabe hacer el asistente?",
      "aid.q.how_start": "¿Cómo crear un proyecto con arranques de motor?",
      "aid.k.dol": "Arranque directo", "aid.k.rev": "Inversor de giro", "aid.k.psu": "Fuente 24 VDC",
      "aid.k.light": "Alumbrado", "aid.k.drc": "Ejecutar la DRC", "aid.k.bom": "Materiales",
      "aid.k.new_demo": "Proyecto demo", "aid.k.new_pump": "Estación de bombeo", "aid.k.new_lighting": "Taller iluminado", "aid.k.help": "Ayuda",
    },
    it: {
      "aid.ins.pf_count.t": "{n} progetto/i attivo/i", "aid.ins.pf_count.d": "{sch} schematico/i · {non} non schematico/i", "aid.ins.pf_late.t": "{n} progetto/i con attività in ritardo", "aid.ins.pf_late.d": "{tasks} attività in ritardo in totale", "aid.ins.pf_soon.t": "{n} milestone entro 14 giorni", "aid.ins.pf_soon.d": "Prossima milestone di ogni progetto", "aid.ins.pf_over.t": "{n} progetto/i oltre la scadenza", "aid.ins.pf_over.d": "Non consegnati alla data prevista", "aid.ins.pf_drc.t": "{n} progetto/i schematico/i con errori DRC", "aid.ins.pf_drc.d": "Da correggere prima dell'emissione", "aid.act.pf_late_project.t": "Fare il punto su «{title}»", "aid.act.pf_late_project.d": "{n} attività in ritardo — ripianificazione proposta", "aid.act.pf_overdue.t": "Progetti in ritardo", "aid.act.pf_overdue.d": "{n} progetto/i oltre la scadenza", "aid.act.pf_loose.t": "Completare le schede", "aid.act.pf_loose.d": "{n} progetto/i senza capo progetto, scadenza o tipo", "aid.act.pf_all_good.t": "Portafoglio aggiornato", "aid.act.pf_all_good.d": "Riassumere lo stato di tutti i progetti", "aid.q.pf_q_summary": "Riassumi il portafoglio", "aid.q.pf_q_late": "Quali progetti sono in ritardo?", "aid.q.pf_q_soon": "Milestone delle prossime due settimane", "aid.q.pf_q_drc": "Progetti schematici con errori DRC", "aid.k.pf_quick_report": "Report settimanale", "aid.k.pf_quick_late": "Ritardi", "aid.k.pf_quick_missing": "Schede incomplete",
      "aid.ins.mg_kind.t": "Progetto non schematico", "aid.act.mg_category.t": "Definire il tipo di progetto", "aid.act.mg_category.d": "Proposto dall'assistente (Engineering, Manufacturing… o un tipo nuovo)", "aid.ins.mg_kind.d": "{n} sottoprogetto/i", "aid.ins.mg_tasks.t": "Attività: {open} aperte su {total}", "aid.ins.mg_tasks.d": "{late} in ritardo", "aid.ins.mg_next.t": "Prossima milestone: {title}", "aid.ins.mg_next.d": "Scadenza {date}", "aid.ins.mg_no_next.t": "Nessuna milestone in attesa", "aid.ins.mg_no_next.d": "Pianifica le tappe chiave del progetto", "aid.ins.mg_dels.t": "Consegne: {issued} emesse su {total}", "aid.ins.mg_dels.d": "{approved} approvata/e", "aid.ins.mg_version_ok.t": "Versione {label} aggiornata", "aid.ins.mg_version_ok.d": "Lo schema non è cambiato da allora", "aid.ins.mg_version_changed.t": "Versione {label} superata", "aid.ins.mg_version_changed.d": "Lo schema è cambiato dopo questa versione", "aid.ins.mg_no_version.t": "Nessuna versione", "aid.ins.mg_no_version.d": "Lo stato dello schema non è mai stato congelato", "aid.ins.mg_subs.t": "{n} sottoprogetto/i", "aid.ins.mg_subs.d": "Seguiti nella scheda Sottoprogetti", "aid.ins.mg_docs.t": "{n} documento/i del progetto", "aid.ins.mg_docs.d": "Capitolato, offerta… leggibili dall'assistente", "aid.act.mg_late.t": "Ripianificare le attività in ritardo", "aid.act.mg_late.d": "{n} attività in ritardo", "aid.act.mg_analyze.t": "Analizza «{name}»", "aid.act.mg_analyze.d": "Riassunto, poi scheda, milestone, attività e consegne proposte", "aid.act.mg_sheet.t": "Completare la scheda progetto", "aid.act.mg_sheet.d": "{n} campo/i chiave vuoto/i", "aid.act.mg_plan.t": "Preparare la pianificazione", "aid.act.mg_plan.d": "Milestone e attività dalla scheda e dai documenti", "aid.act.mg_loose.t": "Completare le attività", "aid.act.mg_loose.d": "{n} attività senza responsabile o scadenza", "aid.act.mg_dels_plan.t": "Definire le consegne", "aid.act.mg_dels_plan.d": "Fogli, distinta, morsettiere, PDF…", "aid.act.mg_next_version.t": "Creare la versione successiva?", "aid.act.mg_next_version.d": "Lo schema è cambiato dopo la versione {label}", "aid.act.mg_first_version.t": "Congelare una prima versione", "aid.act.mg_first_version.d": "Versione A dello schema attuale", "aid.act.mg_all_good.t": "Progetto aggiornato", "aid.act.mg_all_good.d": "Riassumere l'avanzamento del progetto", "aid.q.mg_summary": "Riassumi l'avanzamento del progetto", "aid.q.mg_q_late": "Quali sono le {n} attività in ritardo?", "aid.q.mg_q_next": "Cosa manca per la milestone «{title}»?", "aid.q.mg_q_dels": "A che punto sono le {n} consegne?", "aid.q.mg_q_subs": "Punto sui {n} sottoprogetti", "aid.q.mg_q_risks": "Quali rischi sulla pianificazione?", "aid.q.mg_q_drc": "Stato dello schema (DRC)", "aid.k.mg_quick_report": "Avanzamento", "aid.k.mg_quick_plan": "Pianificazione", "aid.k.mg_quick_late": "Ritardi", "aid.k.mg_quick_dels": "Consegne",
      "aid.title": "Cruscotto", "aid.toggle.tip": "Mostra / nascondi il cruscotto dell'assistente",
      "aid.fold": "Comprimi", "aid.foldAll": "Comprimi tutto", "aid.unfoldAll": "Espandi tutto", "aid.hide": "Nascondi", "aid.unfold": "Espandi", "aid.refresh": "Aggiorna", "aid.all": "Vedi tutto", "aid.less": "Riduci", "aid.loading": "Analisi del progetto…",
      "aid.err": "Cruscotto non disponibile: {msg}",
      "aid.sec.queries": "Domande suggerite", "aid.sec.insights": "Indicatori chiave",
      "aid.sec.actions": "Azioni consigliate", "aid.sec.quick": "Comandi rapidi",
      "aid.bar": "{n} azione/i consigliata/e · {i}",
      "aid.ago.s": "{n} s", "aid.ago.min": "{n} min", "aid.ago.h": "{n} h", "aid.ago.d": "{n} g",
      "aid.ins.no_project.t": "Nessun progetto aperto", "aid.ins.no_project.d": "Crea un progetto con l'assistente o importa un progetto esistente.",
      "aid.ins.content.t": "{folios} foglio/i · {devices} elemento/i", "aid.ins.content.d": "{conductors} conduttore/i nel progetto",
      "aid.ins.drc_errors.t": "DRC: {errors} errore/i", "aid.ins.drc_errors.d": "{warnings} avviso/i — da correggere prima dell'emissione",
      "aid.ins.drc_warnings.t": "DRC: {warnings} avviso/i", "aid.ins.drc_warnings.d": "Nessun errore bloccante",
      "aid.ins.drc_ok.t": "DRC: nessuna anomalia", "aid.ins.drc_ok.d": "Controllo deterministico dell'ultima revisione",
      "aid.ins.wiring.t": "Cablaggio: {pct} % dei morsetti collegati", "aid.ins.wiring.d": "{open} morsetto/i libero/i su {total}",
      "aid.ins.power.t": "{motors} motore/i · {contactors} contattore/i", "aid.ins.power.d": "{breakers} dispositivo/i di protezione (Q…)",
      "aid.ins.parts.t": "Riferimenti produttore: {pct} %", "aid.ins.parts.d": "{missing} elemento/i senza riferimento",
      "aid.ins.activity.t": "Ultima modifica {ago} fa", "aid.ins.activity.d": "{day} revisione/i in 24 h, {agent} dall'assistente",
      "aid.act.pending.t": "{n} proposta/e in attesa", "aid.act.pending.d": "Esamina l'anteprima, poi Applica o Rifiuta",
      "aid.act.unconnected.t": "Collegare i morsetti liberi", "aid.act.unconnected.d": "{n} morsetto/i non collegato/i",
      "aid.act.merge_power.t": "Raggruppare i fogli di potenza", "aid.act.merge_power.d": "{n} fogli → 1 foglio, alimentazione comune",
      "aid.act.number_wires.t": "Numerare i conduttori", "aid.act.number_wires.d": "{n} filo/i senza numero — uno per potenziale",
      "aid.act.parts.t": "Completare la distinta", "aid.act.parts.d": "{n} elemento/i senza riferimento produttore",
      "aid.act.first_circuit.t": "Aggiungere un primo circuito", "aid.act.first_circuit.d": "Avviamento diretto 4 kW",
      "aid.act.create_first.t": "Creare un primo progetto", "aid.act.create_first.d": "Progetto «Demo» con un avviamento motore",
      "aid.act.all_good.t": "Progetto coerente", "aid.act.all_good.d": "Rieseguire la DRC e riassumere il progetto",
      "aid.act.drc_rule.d": "DRC: {n} occorrenza/e", "aid.rule.default": "Trattare la regola {rule}",
      "aid.rule.naming.duplicate_designation": "Correggere le sigle duplicate",
      "aid.rule.connectivity.unconnected_terminal_validated": "Collegare gli elementi validati",
      "aid.rule.connectivity.unresolved_conductor": "Riparare i conduttori orfani",
      "aid.rule.documentation.validated_without_part": "Assegnare un articolo agli elementi validati",
      "aid.rule.links.dangling_link": "Riparare i collegamenti master / slave",
      "aid.rule.xref.slave_without_master": "Collegare i contatti alla loro bobina",
      "aid.rule.xref.slave_multiple_masters": "Correggere gli slave con più master",
      "aid.rule.report.unlinked": "Accoppiare i rimandi di foglio",
      "aid.rule.numbering.inconsistent_potential": "Armonizzare i numeri di filo",
      "aid.rule.numbering.duplicate_wire_number": "Correggere i numeri di filo duplicati",
      "aid.rule.layout.outside_border": "Riportare gli elementi nel riquadro",
      "aid.q.why_drc": "Perché la DRC segnala {n} anomalia/e?", "aid.q.motors": "Motori del progetto ({n}) e le loro protezioni",
      "aid.q.count_km": "Quanti contattori?", "aid.q.folios": "Elenco dei fogli del progetto ({n})",
      "aid.q.unconnected": "Quali morsetti non sono collegati?", "aid.q.changes": "Cosa è cambiato di recente?",
      "aid.q.potentials": "Spiega i potenziali e i numeri di filo", "aid.q.what_can": "Cosa sa fare l'assistente?",
      "aid.q.how_start": "Come creare un progetto con avviamenti motore?",
      "aid.k.dol": "Avviamento diretto", "aid.k.rev": "Invertitore di marcia", "aid.k.psu": "Alimentatore 24 VDC",
      "aid.k.light": "Illuminazione", "aid.k.drc": "Esegui la DRC", "aid.k.bom": "Distinta",
      "aid.k.new_demo": "Progetto demo", "aid.k.new_pump": "Stazione di pompaggio", "aid.k.new_lighting": "Officina illuminata", "aid.k.help": "Aiuto",
    },
  };
  if (typeof I18N !== "undefined") for (const lang of Object.keys(S)) if (I18N[lang]) Object.assign(I18N[lang], S[lang]);

  // ---- icons: small inline line icons (currentColor), no external assets
  const P = {
    bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2V17h5v-1.1c0-.8.4-1.5 1-2A6 6 0 0 0 12 3z"/>',
    bars: '<path d="M5 20V11M12 20V5M19 20v-6"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
    chat: '<path d="M4 5h16v11H9l-5 4z"/>',
    chevron: '<path d="M9 6l6 6-6 6"/>',
    layers: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
    alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/>',
    warn: '<circle cx="12" cy="12" r="9"/><path d="M12 7v6M12 16v.5"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    plug: '<path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>',
    motor: '<circle cx="12" cy="12" r="8"/><path d="M8.5 15V9l3.5 4 3.5-4v6"/>',
    box: '<path d="M3 7l9-4 9 4v10l-9 4-9-4z"/><path d="M3 7l9 4 9-4M12 11v10"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    folder: '<path d="M3 6h6l2 2h10v11H3z"/>',
    hourglass: '<path d="M6 3h12M6 21h12M7 3c0 5 10 5 10 9s-10 4-10 9M17 3c0 5-10 5-10 9s10 4 10 9"/>',
    tag: '<path d="M3 12V3h9l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    hash: '<path d="M5 9h15M4 15h15M10 3L8 21M16 3l-2 18"/>',
    frame: '<rect x="3" y="4" width="18" height="16" rx="1"/><path d="M3 16h18M14 16v4"/>',
    merge: '<path d="M6 3v6a6 6 0 0 0 6 6h0a6 6 0 0 1 6 6M18 3v6a6 6 0 0 1-6 6M12 15v6"/>',
    plus: '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6"/>',
    spark: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6"/>',
  };
  function icon(name, cls) {
    const span = document.createElement("span");
    span.className = "aid-ic" + (cls ? " " + cls : "");
    span.innerHTML = `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[name] || P.spark}</svg>`;
    return span;
  }

  const css = document.createElement("style");
  css.textContent = `
    #panel-assistant .aid { padding: 8px 10px 4px; display: flex; flex-direction: column; gap: 8px; overflow-y: auto; max-height: 72%; flex: 0 1 auto; min-height: 0;
                            border-bottom: 1px solid var(--line); background: var(--bg); }
    #panel-assistant .aid[hidden] { display: none; }
    #panel-assistant .aid-card { flex: 0 0 auto; background: var(--panel-2, var(--panel)); border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
    #panel-assistant .aid-card > header { display: flex; align-items: center; gap: 8px; padding: 8px 10px; font-weight: 600; font-size: 13px; color: var(--ink); }
    #panel-assistant .aid-card > header .aid-ic { color: var(--accent); }
    #panel-assistant .aid-card > header .aid-grow { flex: 1; }
    #panel-assistant .aid-card > header button.aid-all { background: none; border: none; color: var(--ink-soft); font-size: 11px; cursor: pointer; padding: 0; }
    #panel-assistant .aid-card > header button.aid-all:hover { color: var(--ink); }
    #panel-assistant .aid-card > header { cursor: pointer; user-select: none; }
    #panel-assistant .aid-card > header:hover { background: var(--hover); }
    #panel-assistant .aid-card > header:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
    #panel-assistant .aid-card > header .aid-caret { color: var(--ink-soft); transform: rotate(90deg); transition: transform .15s; }
    #panel-assistant .aid-card > header .aid-caret svg { width: 14px; height: 14px; }
    #panel-assistant .aid-card.folded > header .aid-caret { transform: rotate(0deg); }
    #panel-assistant .aid-card > header .aid-count { font-size: 11px; font-weight: 600; min-width: 18px; text-align: center; padding: 1px 6px;
                            border-radius: 9px; background: var(--accent-soft); color: var(--accent); }
    #panel-assistant .aid-list { display: flex; flex-direction: column; border-top: 1px solid var(--line); }
    #panel-assistant button.aid-row, #panel-assistant div.aid-row { display: flex; align-items: center; gap: 10px; width: 100%; text-align: left;
                            padding: 7px 10px; border: none; border-bottom: 1px solid var(--line); background: transparent; color: var(--ink);
                            font: inherit; font-size: 12px; cursor: pointer; border-radius: 0; }
    #panel-assistant div.aid-row { cursor: default; }
    #panel-assistant .aid-list > :last-child { border-bottom: none; }
    #panel-assistant button.aid-row:hover { background: var(--hover); }
    #panel-assistant button.aid-row:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
    #panel-assistant .aid-row .aid-txt { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
    #panel-assistant .aid-row .aid-t { font-weight: 600; font-size: 12.5px; }
    #panel-assistant .aid-row .aid-d { color: var(--ink-soft); font-size: 11.5px; }
    #panel-assistant .aid-row .aid-go { color: var(--ink-soft); flex: 0 0 auto; }
    #panel-assistant .aid-row.q .aid-go.lead { color: var(--ink-soft); }
    #panel-assistant .aid-ic { display: inline-flex; flex: 0 0 auto; }
    #panel-assistant .tone-good { color: var(--ok); } #panel-assistant .tone-warn { color: var(--warn); }
    #panel-assistant .tone-bad { color: var(--error); } #panel-assistant .tone-info { color: var(--accent); }
    #panel-assistant .aid-quick { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; padding: 8px 10px 10px; border-top: 1px solid var(--line); }
    #panel-assistant button.aid-chip { display: flex; align-items: center; gap: 6px; padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px;
                            background: var(--field); color: var(--ink); font: inherit; font-size: 11.5px; cursor: pointer; text-align: left; min-width: 0; }
    #panel-assistant button.aid-chip span.l { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    #panel-assistant button.aid-chip:hover { border-color: var(--accent); }
    #panel-assistant button.aid-chip .aid-ic svg { width: 14px; height: 14px; }
    #panel-assistant .aid-msg { font-size: 12px; color: var(--ink-soft); padding: 6px 2px; }
    #panel-assistant .aid-bar { display: flex; align-items: center; gap: 6px; padding: 6px 10px; border-bottom: 1px solid var(--line); font-size: 11.5px;
                            color: var(--ink-soft); cursor: pointer; background: var(--bg); }
    #panel-assistant .aid-bar:hover { color: var(--ink); }
    #panel-assistant .aid-bar[hidden] { display: none; }
    #panel-assistant .aid-head-btns { display: flex; gap: 10px; align-items: center; }
    #panel-assistant button.aid-toggle { display: inline-flex; align-items: center; }
    #panel-assistant button.aid-toggle .aid-ic svg, #panel-assistant .aid-bar .aid-ic svg { width: 14px; height: 14px; }
    #panel-assistant.aid-open #ai-suggestions { display: none; }
    #panel-assistant .aid-group { display: flex; align-items: center; gap: 10px; padding: 0 2px; font-size: 11.5px; color: var(--ink-soft); }
    #panel-assistant .aid-group-t { flex: 1; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; font-size: 10.5px; }
    #panel-assistant button.aid-group-btn { display: inline-flex; align-items: center; gap: 3px; background: none; border: none; padding: 2px 4px;
                            color: var(--ink-soft); font: inherit; font-size: 11.5px; cursor: pointer; border-radius: 4px; }
    #panel-assistant button.aid-group-btn:hover { color: var(--ink); background: var(--hover); }
    #panel-assistant button.aid-group-btn .aid-ic svg { width: 12px; height: 12px; }
    #panel-assistant .aid-rot90 { transform: rotate(90deg); }
    #panel-assistant.aid-open.aid-empty .aid { max-height: none; flex: 1 1 auto; }
    #panel-assistant.aid-open.aid-empty .ai-log { display: none; }  /* the dashboard is the welcome screen */
    #panel-assistant button.aid-toggle { padding: 2px 4px; border-radius: 5px; color: var(--ink-soft); }
    #panel-assistant button.aid-toggle.on { color: var(--accent); background: var(--accent-soft); }
    /* composer: the prompt box takes the full panel width, buttons on a slim row below */
    #panel-assistant form.ai-form { display: grid; grid-template-columns: auto auto 1fr auto; align-items: center; gap: 6px; padding: 8px 10px 10px; }
    #panel-assistant form.ai-form > textarea#ai-input { grid-column: 1 / -1; width: 100%; box-sizing: border-box; min-height: 76px; max-height: 45vh;
                            resize: vertical; padding: 8px 10px; font-size: 13px; line-height: 1.45; border-radius: 8px; }
    #panel-assistant form.ai-form > textarea#ai-input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent-soft); }
    #panel-assistant form.ai-form > #ai-attach, #panel-assistant form.ai-form > #ai-mic { height: 30px; min-width: 34px; padding: 0 8px; font-size: 14px; border-radius: 6px; }
    #panel-assistant form.ai-form > #ai-attach { grid-column: 1; }
    #panel-assistant form.ai-form > #ai-mic { grid-column: 2; }
    #panel-assistant form.ai-form > #ai-send { grid-column: 4; height: 30px; padding: 0 18px; border-radius: 6px; }
    .ai-proposal.aid-flash { animation: aidFlash 1.2s ease 2; }
    @keyframes aidFlash { 50% { box-shadow: 0 0 0 3px var(--accent); } }
    :root[data-theme="etap"] #panel-assistant .aid { background: #000; }
    :root[data-theme="etap"] #panel-assistant .aid-card { flex: 0 0 auto; background: var(--etap-card, #1e1e1e); border-color: #2a2a2a; }
    :root[data-theme="etap"] #panel-assistant .aid-card > header .aid-ic { color: var(--etap-red, #e4002b); }
    :root[data-theme="etap"] #panel-assistant button.aid-chip { background: #141414; border-color: #333; }
    :root[data-theme="etap"] #panel-assistant button.aid-chip:hover { border-color: var(--etap-red, #e4002b); }
  `;
  document.head.appendChild(css);

  const panel = document.getElementById("panel-assistant");
  const head = panel && panel.querySelector(".ai-head");
  const log = document.getElementById("ai-log");
  if (!panel || !head || !log) return;

  const box = document.createElement("div");
  box.className = "aid";
  box.id = "ai-dashboard";
  const bar = document.createElement("div");
  bar.className = "aid-bar";
  bar.setAttribute("role", "button");
  bar.tabIndex = 0;
  bar.hidden = true;
  head.after(box);
  box.after(bar);

  // header: [Dashboard] toggle + refresh, next to "New conversation"
  const newBtn = document.getElementById("ai-new-session");
  const btns = document.createElement("span");
  btns.className = "aid-head-btns";
  const toggle = document.createElement("button");
  toggle.type = "button";
  toggle.className = "ai-link aid-toggle";
  const refreshBtn = document.createElement("button");
  refreshBtn.type = "button";
  refreshBtn.className = "ai-link";
  refreshBtn.appendChild(icon("refresh"));
  newBtn.replaceWith(btns);
  btns.append(toggle, refreshBtn, newBtn);

  const hasUserMessages = () => !!log.querySelector(".ai-msg.user");
  const FOLD_KEY = "electra.aid.collapsed";
  function loadCollapsed() {
    try { return new Set(JSON.parse(localStorage.getItem(FOLD_KEY) || "[]")); } catch (e) { return new Set(); }
  }
  function saveCollapsed() {
    try { localStorage.setItem(FOLD_KEY, JSON.stringify([...view.collapsed])); } catch (e) { /* per-browser convenience only */ }
  }
  const view = { collapsed: loadCollapsed(), data: null, open: true, userToggled: false, expanded: {}, loading: false, error: null, pid: undefined };

  function fill(s, params) {
    return tr(s, params);
  }
  function flat(params) {
    const out = {};
    for (const [k, v] of Object.entries(params || {})) {
      out[k] = v && typeof v === "object" && "unit" in v ? tr("aid.ago." + v.unit, { n: v.n }) : v;
    }
    return out;
  }
  function send(prompt) {
    if (!prompt || typeof aiSend !== "function") return;
    aiSend(prompt, "ui");
  }
  function flashProposal() {
    const cards = document.querySelectorAll(".ai-proposal:not(.decided)");
    const card = cards[cards.length - 1];
    if (!card) return;
    setOpen(false);
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.classList.remove("aid-flash");
    void card.offsetWidth;
    card.classList.add("aid-flash");
  }

  function row(opts) {
    const el = document.createElement(opts.onClick ? "button" : "div");
    el.className = "aid-row" + (opts.cls ? " " + opts.cls : "");
    if (opts.onClick) { el.type = "button"; el.addEventListener("click", opts.onClick); }
    if (opts.icon) el.appendChild(icon(opts.icon, opts.tone ? "tone-" + opts.tone : ""));
    const txt = document.createElement("span");
    txt.className = "aid-txt";
    const tt = document.createElement("span");
    tt.className = "aid-t";
    tt.textContent = opts.title;
    txt.appendChild(tt);
    if (opts.detail) {
      const dd = document.createElement("span");
      dd.className = "aid-d";
      dd.textContent = opts.detail;
      txt.appendChild(dd);
    }
    el.appendChild(txt);
    if (opts.onClick) el.appendChild(icon("chevron", "aid-go"));
    if (opts.tip) el.title = opts.tip;
    return el;
  }

  function card(key, iconName, items, limit) {
    const c = document.createElement("section");
    c.className = "aid-card";
    c.dataset.section = key;
    const h = document.createElement("header");
    h.appendChild(icon(iconName));
    const title = document.createElement("span");
    title.className = "aid-grow";
    title.textContent = tr("aid.sec." + key);
    h.appendChild(title);
    const all = !!view.expanded[key];
    const folded = view.collapsed.has(key);
    c.classList.toggle("folded", folded);
    h.tabIndex = 0;
    h.setAttribute("role", "button");
    h.setAttribute("aria-expanded", String(!folded));
    h.title = tr(folded ? "aid.unfold" : "aid.fold");
    const flip = () => {
      if (view.collapsed.has(key)) view.collapsed.delete(key); else view.collapsed.add(key);
      saveCollapsed();
      render();
    };
    h.addEventListener("click", flip);
    h.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } });
    if (folded) {
      const n = document.createElement("span");
      n.className = "aid-count";
      n.textContent = String(items.length);
      h.appendChild(n);
    }
    if (!folded && limit && items.length > limit) {
      const more = document.createElement("button");
      more.type = "button";
      more.className = "aid-all";
      more.textContent = all ? tr("aid.less") : `${tr("aid.all")} (${items.length}) ›`;
      more.addEventListener("click", (e) => { e.stopPropagation(); view.expanded[key] = !all; render(); });
      h.appendChild(more);
    }
    h.appendChild(icon("chevron", "aid-caret"));
    c.appendChild(h);
    if (folded) return c;
    const list = document.createElement("div");
    list.className = key === "quick" ? "aid-quick" : "aid-list";
    for (const it of (limit && !all ? items.slice(0, limit) : items)) list.appendChild(it);
    c.appendChild(list);
    return c;
  }

  function render() {
    box.innerHTML = "";
    toggle.innerHTML = "";
    toggle.appendChild(icon("bars"));
    toggle.classList.toggle("on", view.open);
    toggle.title = tr("aid.toggle.tip");
    toggle.setAttribute("aria-expanded", String(view.open));
    toggle.setAttribute("aria-label", tr("aid.title"));
    panel.classList.toggle("aid-empty", !hasUserMessages());
    refreshBtn.title = tr("aid.refresh");
    refreshBtn.setAttribute("aria-label", tr("aid.refresh"));
    box.hidden = !view.open;
    panel.classList.toggle("aid-open", view.open);

    const d = view.data;
    // collapsed bar: one line summary
    bar.innerHTML = "";
    bar.hidden = view.open || !d;
    if (d) {
      bar.appendChild(icon("bars"));
      const first = d.insights.find((i) => i.tone === "bad" || i.tone === "warn") || d.insights[0];
      const n = d.actions.filter((a) => a.id !== "all_good").length;
      const s = document.createElement("span");
      s.textContent = tr("aid.bar", { n, i: first ? fill(`aid.ins.${first.id}.t`, flat(first.params)) : "" });
      bar.appendChild(s);
    }

    if (!d) {
      const m = document.createElement("div");
      m.className = "aid-msg";
      m.textContent = view.error ? tr("aid.err", { msg: view.error }) : tr("aid.loading");
      box.appendChild(m);
      return;
    }

    const queries = d.queries.map((q) => row({
      cls: "q", icon: "chevron", tone: null, title: fill("aid.q." + q.id, flat(q.params)),
      onClick: () => send(q.prompt), tip: q.prompt,
    }));
    const insights = d.insights.map((i) => row({
      icon: i.icon, tone: i.tone,
      title: fill(`aid.ins.${i.id}.t`, flat(i.params)), detail: fill(`aid.ins.${i.id}.d`, flat(i.params)),
    }));
    const actions = d.actions.map((a) => {
      const p = flat(a.params);
      const title = a.id === "drc_rule"
        ? (I18N_has("aid.rule." + p.rule) ? tr("aid.rule." + p.rule) : tr("aid.rule.default", { rule: p.rule }))
        : fill(`aid.act.${a.id}.t`, p);
      return row({
        icon: a.icon, tone: a.tone, title, detail: fill(`aid.act.${a.id}.d`, p),
        // a project document to analyse (EtapX Manage): the host joins it to the message
        onClick: a.scroll ? flashProposal : a.analyze_doc && window.aiHost && window.aiHost.analyzeDoc
          ? () => window.aiHost.analyzeDoc(a.analyze_doc) : () => send(a.prompt), tip: a.prompt || "",
      });
    });
    const quick = d.quick.map((k) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "aid-chip";
      b.title = k.prompt;
      b.appendChild(icon("chevron"));
      const l = document.createElement("span");
      l.className = "l";
      l.textContent = tr("aid.k." + k.id);
      b.appendChild(l);
      b.addEventListener("click", () => send(k.prompt));
      return b;
    });
    // group bar: fold / unfold the four sections at once, or hide the whole dashboard
    const KEYS = ["queries", "insights", "actions", "quick"];
    const allFolded = KEYS.every((k) => view.collapsed.has(k));
    const grp = document.createElement("div");
    grp.className = "aid-group";
    const gt = document.createElement("span");
    gt.className = "aid-group-t";
    gt.textContent = tr("aid.title");
    const all = document.createElement("button");
    all.type = "button";
    all.className = "aid-group-btn";
    all.appendChild(icon("chevron", allFolded ? "aid-rot0" : "aid-rot90"));
    all.appendChild(document.createTextNode(tr(allFolded ? "aid.unfoldAll" : "aid.foldAll")));
    all.addEventListener("click", () => {
      if (allFolded) KEYS.forEach((k) => view.collapsed.delete(k)); else KEYS.forEach((k) => view.collapsed.add(k));
      saveCollapsed();
      render();
    });
    const hide = document.createElement("button");
    hide.type = "button";
    hide.className = "aid-group-btn";
    hide.textContent = "✕ " + tr("aid.hide");
    hide.title = tr("aid.toggle.tip");
    hide.addEventListener("click", () => setOpen(false, true));
    grp.append(gt, all, hide);
    box.append(grp, card("queries", "bulb", queries, 4), card("insights", "bars", insights, 4),
               card("actions", "gear", actions, 3), card("quick", "chat", quick, 0));
  }

  function I18N_has(key) {
    try {
      const lang = document.documentElement.lang || "fr";
      return !!((I18N[lang] && I18N[lang][key]) || I18N.fr[key]);
    } catch (e) { return false; }
  }

  function setOpen(open, byUser) {
    view.open = open;
    if (byUser) view.userToggled = true;
    render();
  }

  // language of the text a button sends: the UI language when an LLM answers (Claude / LiteLLM
  // understand any language); French or English for the offline planner, the two it reads.
  function promptLang() {
    const ui = (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
    const backend = (typeof ai !== "undefined" && ai.status && ai.status.backend) || "offline";
    if (ui === "fr" || ui === "en") return ui;
    return backend === "offline" ? "en" : ui;
  }

  // the project the panel serves: EtapX Schematic's, or the host module's (EtapX Manage docks this panel)
  const curPid = () => (window.aiHost ? window.aiHost.projectId() : (typeof state !== "undefined" && state.projectId)) || "";
  const curMod = () => (window.aiHost ? window.aiHost.module : "design");
  let timer = null, seq = 0;
  function refresh(delay) {
    clearTimeout(timer);
    timer = setTimeout(load, delay === undefined ? 250 : delay);
  }
  async function load() {
    const pid = curPid(), mod = curMod();
    const my = ++seq;
    view.pid = pid;
    view.mod = mod;
    try {
      const lang = promptLang();
      view.plang = lang;
      const r = await getJSON(`/assistant/dashboard?lang=${encodeURIComponent(lang)}${pid ? "&project_id=" + encodeURIComponent(pid) : ""}${mod !== "design" ? "&module=" + encodeURIComponent(mod) : ""}`);
      if (my !== seq) return;
      if (!r || !r.ok) throw new Error(((r && r.errors) || [{}])[0].message || "?");
      view.data = r;
      view.error = null;
    } catch (e) {
      if (my !== seq) return;
      view.error = e.message;
    }
    render();
  }

  // ---- composer: the prompt box grows with its text (up to 45% of the window)
  const input = document.getElementById("ai-input");
  if (input) {
    const grow = () => {
      if (input.dataset.userSized) return;
      input.style.height = "auto";
      input.style.height = Math.min(input.scrollHeight + 2, Math.round(window.innerHeight * 0.45)) + "px";
    };
    input.addEventListener("input", grow);
    input.addEventListener("mousedown", (e) => {  // manual resize handle wins over auto-grow
      const r = input.getBoundingClientRect();
      if (e.clientX > r.right - 18 && e.clientY > r.bottom - 18) input.dataset.userSized = "1";
    });
    document.getElementById("ai-form").addEventListener("submit", () => setTimeout(() => { delete input.dataset.userSized; input.style.height = ""; }, 0));
  }

  // ---- wiring: collapse once the conversation starts; refresh after changes
  if (typeof window.aiSend === "function") {
    const origSend = window.aiSend;
    window.aiSend = async function (text) {
      if (!view.userToggled) setOpen(false);
      try { return await origSend.apply(this, arguments); } finally { refresh(); }
    };
  }
  if (typeof window.aiDecide === "function") {
    const origDecide = window.aiDecide;
    window.aiDecide = async function () {
      try { return await origDecide.apply(this, arguments); } finally { refresh(); }
    };
  }
  if (typeof window.openProject === "function") {
    const origOpen = window.openProject;
    window.openProject = async function () {
      const r = await origOpen.apply(this, arguments);
      refresh();
      return r;
    };
  }
  // project picked by any other path (explorer, list refresh…): cheap check, no request unless it changed
  setInterval(() => {
    if (curPid() !== view.pid || curMod() !== view.mod || (view.data && promptLang() !== view.plang)) refresh(0);  // project, module or engine changed
  }, 2000);

  window.aiDashboardRefresh = () => refresh(0);  // a host module moved the panel / changed project
  toggle.addEventListener("click", () => setOpen(!view.open, true));
  bar.addEventListener("click", () => setOpen(true, true));
  bar.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setOpen(true, true); } });
  refreshBtn.addEventListener("click", () => refresh(0));
  newBtn.addEventListener("click", () => { view.userToggled = false; setOpen(true); refresh(); });
  if (typeof onLanguageChange === "function") onLanguageChange(() => { render(); refresh(0); });  // prompts follow the UI language

  // a restored conversation starts collapsed; an empty one shows the dashboard
  setTimeout(() => { if (!view.userToggled && hasUserMessages()) setOpen(false); }, 600);
  view.open = !hasUserMessages();
  render();
  load();
})();
