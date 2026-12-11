"use strict";
/* EtapX Manage — project management, fifth entry of the module switcher of the title bar
 * (EtapX Schematic | Catalog | EtapX Model | 3DInsight | Manage).
 *
 *  - dashboard: every project with indicators computed from the electrical model (folios,
 *    elements, DRC findings of the current revision) and from the management data (status,
 *    client, open / late tasks, next milestone, deliverables issued, last change);
 *    The dashboard creates a project (the EtapX Schematic wizard) — importing a .qet is done in EtapX Schematic — and
 *    opens any project in EtapX Schematic;
 *  - project sheet: properties (status, client, affair number, project manager, dates,
 *    description), the project properties of EtapX Schematic (title and variables, clean-up;
 *    restore / delete permanently for a project in the recycle bin), versions (a named state of the model: frozen revision,
 *    exported / printed / restored / copied into a new project), tasks, milestones,
 *    deliverables (type, revision index, state) and the change history of the model, where an
 *    earlier revision can be restored (rollback_change: a new revision, nothing is lost).
 * Server side: electra_backend/manage.py, routes /manage/... (api.py).
 * The module switcher is catalog_module.js (window.electraRegisterModule).
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));

  const TXT = {
    fr: {
      "mod.manage.desc": "Gestion de projet : tableau de bord, versions, tâches, jalons, livrables, historique",
      "tbar.tagline.manage": "Gestion et suivi des projets électriques",
      "mg.title": "Tableau de bord des projets", "mg.sub": "Avancement, qualité du modèle et organisation de chaque projet.",
      "mg.search": "Rechercher un projet, un client, une affaire…", "mg.st.all": "Tous les statuts", "mg.archived": "Corbeille",
      "mg.showArchived": "Afficher la corbeille", "mg.none": "Aucun projet.", "mg.nomatch": "Aucun projet ne correspond.", "mg.loading": "Chargement…",
      "mg.c.project": "Projet", "mg.c.status": "Statut", "mg.c.folios": "Folios", "mg.c.devices": "Éléments", "mg.c.drc": "DRC",
      "mg.c.tasks": "Tâches", "mg.c.next": "Prochain jalon", "mg.c.dels": "Livrables", "mg.c.changed": "Modifié",
      "mg.st.draft": "Brouillon", "mg.st.in_progress": "En cours", "mg.st.review": "En validation", "mg.st.delivered": "Livré",
      "mg.back": "Tableau de bord", "mg.openDesign": "Ouvrir dans EtapX Schematic",
      "mg.k.folios": "Folios", "mg.k.devices": "Éléments", "mg.k.drc": "Anomalies DRC", "mg.k.tasks": "Tâches ouvertes",
      "mg.k.late": "dont {n} en retard", "mg.k.dels": "Livrables émis", "mg.k.revs": "Révisions", "mg.k.drcDetail": "{e} erreur(s), {w} avertissement(s)",
      "mg.tab.sheet": "Fiche", "mg.tab.tasks": "Tâches", "mg.tab.miles": "Jalons", "mg.tab.dels": "Livrables", "mg.tab.history": "Historique",
      "mg.f.status": "Statut", "mg.f.client": "Client", "mg.f.affair": "N° d'affaire", "mg.f.manager": "Chef de projet",
      "mg.f.start": "Début", "mg.f.due": "Échéance", "mg.f.desc": "Présentation du projet", "mg.save": "Enregistrer", "mg.saved": "Enregistré.",
      "mg.f.title": "Intitulé", "mg.f.assignee": "Responsable", "mg.f.milestone": "Jalon", "mg.f.state": "État", "mg.f.type": "Type",
      "mg.f.rev": "Indice", "mg.f.issued": "Émis le", "mg.f.tasksDone": "Tâches", "mg.add": "Ajouter", "mg.del": "Supprimer",
      "mg.del.ask": "Supprimer « {name} » ?", "mg.nextRev": "Indice suivant", "mg.noMilestone": "—",
      "mg.task.ph": "Nouvelle tâche…", "mg.mile.ph": "Nouveau jalon…", "mg.del.ph": "Nouveau livrable…",
      "mg.empty.tasks": "Aucune tâche.", "mg.empty.miles": "Aucun jalon.", "mg.empty.dels": "Aucun livrable.",
      "mg.ts.todo": "À faire", "mg.ts.doing": "En cours", "mg.ts.done": "Terminée", "mg.ms.planned": "Prévu", "mg.ms.reached": "Atteint",
      "mg.ds.todo": "À produire", "mg.ds.issued": "Émis", "mg.ds.approved": "Validé",
      "mg.dt.folios": "Folios", "mg.dt.bom": "Nomenclature", "mg.dt.terminals": "Borniers", "mg.dt.wiring": "Liste de câblage",
      "mg.dt.pdf": "Export PDF", "mg.dt.cad": "Export DXF / DWG", "mg.dt.project": "Fichier projet", "mg.dt.other": "Autre",
      "mg.h.when": "Date", "mg.h.what": "Modification", "mg.h.changes": "Changements", "mg.h.current": "Actuelle", "mg.h.restore": "Restaurer",
      "mg.h.restore.ask": "Revenir à l'état du projet du {d} ? Une nouvelle révision est créée ; rien n'est perdu.",
      "mg.h.import": "Import / création du projet", "mg.h.restored": "Révision restaurée.", "mg.late": "en retard",
      "mg.ai.welcome.pf": "Bonjour ! Je vois l'ensemble de vos projets : avancement, retards, échéances, jalons, types et sous-projets. Demandez-moi un état du portefeuille, les projets en retard ou les priorités de la semaine. Pour agir sur un projet, je l'ouvre et je vous propose les modifications.", "mg.ai.tip.pf": "Ouvrir l'assistant IA pour l'ensemble des projets", "mg.ai.sug.pf.summary": "Résume l'état du portefeuille", "mg.ai.sug.pf.late": "Quels projets sont en retard ?", "mg.ai.sug.pf.soon": "Quels jalons arrivent dans les deux prochaines semaines ?",
      "mg.f.version": "N° de version", "mg.f.version.ph": "ex. V2.1, B",
      "mg.rte.b": "Gras (Ctrl+B)", "mg.rte.i": "Italique (Ctrl+I)", "mg.rte.u": "Souligné (Ctrl+U)", "mg.rte.s": "Barré", "mg.rte.h2": "Titre", "mg.rte.h3": "Sous-titre", "mg.rte.p": "Paragraphe", "mg.rte.ul": "Liste à puces", "mg.rte.ol": "Liste numérotée", "mg.rte.quote": "Citation", "mg.rte.link": "Lien", "mg.rte.clear": "Effacer la mise en forme", "mg.rte.undo": "Annuler", "mg.rte.redo": "Rétablir", "mg.rte.link.ask": "Adresse du lien (https://…, mailto:…) :", "mg.rte.link.bad": "Lien refusé : adresse en https://, http:// ou mailto: attendue.",
      "mg.ai.resize": "Glisser pour redimensionner · double-clic : largeur par défaut",
      "mg.cols": "Colonnes", "mg.drag.tip": "Glisser pour réordonner (au même niveau)", "mg.drag.fail": "Impossible d'enregistrer l'ordre.", "mg.cols.tip": "Afficher / masquer les colonnes", "mg.cols.all": "Tout afficher", "mg.c.type": "Type", "mg.type.design": "Schématique", "mg.type.manage": "Non schématique", "mg.type.design.long": "Schématique — s'ouvre dans EtapX Schematic", "mg.type.manage.long": "Non schématique — sans EtapX Schematic", "mg.f.ptype": "Schéma", "mg.f.parent": "Projet parent", "mg.parent.none": "— Aucun (projet racine)", "mg.tab.subs": "Sous-projets", "mg.subs.new": "Nouveau sous-projet", "mg.subs.attach": "Rattacher un projet existant…", "mg.subs.attachBtn": "Rattacher", "mg.subs.detach": "Détacher de ce projet", "mg.subs.empty": "Aucun sous-projet.", "mg.subs.attached": "Projet rattaché.", "mg.subs.detached": "Projet détaché.", "mg.new.title": "Nouveau projet", "mg.new.sub": "Nouveau sous-projet de « {t} »", "mg.new.titleLbl": "Titre", "mg.new.create": "Créer", "mg.new.cancel": "Annuler", "mg.type.toManage.ask": "Ce projet devient non schématique : son schéma est conservé mais il n'apparaîtra plus dans EtapX Schematic. Continuer ?", "mg.sum.tip": "Y compris les sous-projets", "mg.subs.count": "{n} sous-projet(s)", "mg.expand": "Déplier", "mg.collapse": "Replier",
      "mg.rename": "Renommer le projet", "mg.rename.prompt": "Nouveau titre du projet :", "mg.renamed": "Projet renommé.", "mg.rename.empty": "Le titre ne peut pas être vide.",
      "mg.attrs": "Attributs du projet", "mg.attrs.help": "Caractéristiques libres du projet : tension, puissance, régime de neutre, indice de protection…", "mg.attr.add": "Ajouter un attribut", "mg.attr.name": "Nom", "mg.attr.value": "Valeur", "mg.attr.unit": "Unité", "mg.attrs.empty": "Aucun attribut.",
      "mg.ai.welcome": "Bonjour ! Je connais la fiche, les tâches, jalons, livrables, versions et documents de ce projet. Demandez-moi l'avancement, ce qui est en retard, ou de préparer un planning à partir d'un cahier des charges (bouton « Analyser » sur un document). Je propose les modifications ; vous les appliquez.", "mg.ai.ph": "Ex. : Prépare les jalons et les tâches à partir du cahier des charges",
      "mg.docs": "Documents du projet", "mg.docs.help": "Cahier des charges, descriptif client, offre… L'assistant IA peut les lire et en tirer la fiche, les jalons et les tâches.", "mg.docs.add": "Joindre un document", "mg.docs.hint": "PDF, Word, Excel, texte, images… 200 Mo max par fichier — ou glissez-les ici.", "mg.docs.empty": "Aucun document.", "mg.docs.analyze": "Analyser", "mg.docs.analyze.tip": "Demander à l'assistant IA d'analyser ce document", "mg.docs.noAI": "Format non lu par l'assistant (téléchargement seulement)", "mg.docs.del.ask": "Supprimer le document « {name} » ?", "mg.docs.added": "{n} document(s) joint(s).", "mg.docs.deleted": "Document supprimé.", "mg.docs.prompt": "Analyse le document « {name} » joint : résume-le, puis propose de compléter la fiche projet, les jalons, les tâches et les livrables.", "mg.ai": "Assistant IA", "mg.ai.tip": "Ouvrir l'assistant IA pour ce projet", "mg.ai.close": "Fermer l'assistant IA", "mg.ai.applied": "Modifications de l'assistant appliquées.", "mg.ai.sug.summary": "Résume l'avancement du projet", "mg.ai.sug.late": "Quelles tâches sont en retard ?", "mg.ai.sug.plan": "Propose des jalons et des tâches pour ce projet", "mg.ai.sug.version": "Faut-il créer une nouvelle version ?",
      "mg.new": "Nouveau projet", "mg.new.tip": "Créer un projet (assistant de EtapX Schematic)", "mg.import": "Importer", "mg.import.tip": "Importer un projet existant (.qet)", "mg.imported": "Projet « {name} » importé.", "mg.importFail": "Échec de l'import : fichier .qet invalide.", "mg.created": "Projet créé.", "mg.c.version": "Version", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "modifiée", "mg.k.version": "Version", "mg.k.noVersion": "Aucune", "mg.k.changed": "schéma modifié depuis", "mg.k.upToDate": "à jour", "mg.tab.versions": "Versions", "mg.v.help": "Une version fige l'état actuel du schéma (révision du modèle) : elle peut ensuite être exportée, imprimée, restaurée ou copiée en nouveau projet.", "mg.v.label": "Version", "mg.v.labelPh": "ex. A, V1.0", "mg.v.titlePh": "Objet (ex. Émis pour approbation)", "mg.v.author": "Auteur", "mg.v.create": "Créer la version", "mg.v.date": "Figée le", "mg.v.content": "Contenu", "mg.v.contentVal": "{f} folio(s), {d} élément(s)", "mg.v.subject": "Objet", "mg.vs.draft": "Brouillon", "mg.vs.issued": "Émise", "mg.vs.approved": "Validée", "mg.vs.obsolete": "Obsolète", "mg.v.export": ".qet", "mg.v.export.tip": "Télécharger le projet tel qu'il était à cette version", "mg.v.print": "PDF", "mg.v.print.tip": "Imprimer / PDF de cette version", "mg.v.restore": "Restaurer", "mg.v.restore.ask": "Revenir à la version {v} ? Une nouvelle révision est créée ; rien n'est perdu.", "mg.v.restored": "Version {v} restaurée.", "mg.v.copy": "Copier en projet", "mg.v.copied": "Projet « {t} » créé à partir de la version {v}.", "mg.v.current": "État actuel", "mg.v.empty": "Aucune version.", "mg.v.changed": "Le schéma a été modifié depuis la version {v}.", "mg.v.created": "Version {v} créée.", "mg.p.props": "Propriétés du projet", "mg.p.title": "Titre du projet", "mg.p.vars": "Variables du projet (nom=valeur, une par ligne) — utilisables en %{nom}", "mg.p.save": "Enregistrer les propriétés", "mg.p.saved": "Propriétés du projet enregistrées.", "mg.p.nochange": "Aucune modification.", "mg.p.clean": "Nettoyer le projet", "mg.p.clean.tip": "Retirer de la collection du projet les symboles qui ne sont plus utilisés", "mg.p.cleaned": "Projet nettoyé.", "mg.p.actions": "Actions sur le projet", "mg.p.export": "Exporter", "mg.p.print": "Imprimer / PDF", "mg.p.archive": "Mettre à la corbeille", "mg.p.archive.ask": "Mettre le projet « {t} » à la corbeille ?", "mg.p.archived": "Projet mis à la corbeille.", "mg.p.restore": "Restaurer le projet", "mg.p.restored": "Projet restauré.", "mg.p.purge": "Supprimer définitivement", "mg.p.purge.ask": "Supprimer définitivement « {t} » ? Cette action est irréversible.", "mg.del.subs.ask": "Supprimer le projet « {t} » et ses {n} sous-projet(s) ? Ils partent dans la corbeille et peuvent être restaurés.", "mg.purge.subs.ask": "Supprimer définitivement « {t} » et ses {n} sous-projet(s) ? Cette action est irréversible.", "mg.p.purged": "Projet supprimé définitivement.", "mg.emptyBin": "Vider la corbeille", "mg.emptyBin.ask": "Supprimer définitivement les {n} projet(s) de la corbeille ?", "mg.emptyBin.done": "{n} projet(s) supprimé(s).",
      "mg.f.category": "Type de projet", "mg.cat.ph": "Choisir ou saisir un type…", "mg.cat.add": "Ajouter le type « {t} »", "mg.cat.management": "Management", "mg.cat.engineering": "Ingénierie système", "mg.cat.installation": "Ingénierie installation", "mg.cat.manufacturing": "Fabrication", "mg.cat.governance": "Gouvernance et coordination", "mg.cat.procurement": "Gestion des coûts et achats", "mg.cat.commissioning": "Essais et mise en service",
    },
    en: {
      "mod.manage.desc": "Project management: dashboard, versions, tasks, milestones, deliverables, history",
      "tbar.tagline.manage": "Management and follow-up of electrical projects",
      "mg.title": "Project dashboard", "mg.sub": "Progress, model quality and organisation of every project.",
      "mg.search": "Search a project, a client, an affair…", "mg.st.all": "All statuses", "mg.archived": "Recycle bin",
      "mg.showArchived": "Show the recycle bin", "mg.none": "No project.", "mg.nomatch": "No matching project.", "mg.loading": "Loading…",
      "mg.c.project": "Project", "mg.c.status": "Status", "mg.c.folios": "Folios", "mg.c.devices": "Elements", "mg.c.drc": "DRC",
      "mg.c.tasks": "Tasks", "mg.c.next": "Next milestone", "mg.c.dels": "Deliverables", "mg.c.changed": "Changed",
      "mg.st.draft": "Draft", "mg.st.in_progress": "In progress", "mg.st.review": "In review", "mg.st.delivered": "Delivered",
      "mg.back": "Dashboard", "mg.openDesign": "Open in EtapX Schematic",
      "mg.k.folios": "Folios", "mg.k.devices": "Elements", "mg.k.drc": "DRC findings", "mg.k.tasks": "Open tasks",
      "mg.k.late": "{n} late", "mg.k.dels": "Deliverables issued", "mg.k.revs": "Revisions", "mg.k.drcDetail": "{e} error(s), {w} warning(s)",
      "mg.tab.sheet": "Sheet", "mg.tab.tasks": "Tasks", "mg.tab.miles": "Milestones", "mg.tab.dels": "Deliverables", "mg.tab.history": "History",
      "mg.f.status": "Status", "mg.f.client": "Client", "mg.f.affair": "Affair no.", "mg.f.manager": "Project manager",
      "mg.f.start": "Start", "mg.f.due": "Due", "mg.f.desc": "Project Overview", "mg.save": "Save", "mg.saved": "Saved.",
      "mg.f.title": "Title", "mg.f.assignee": "Owner", "mg.f.milestone": "Milestone", "mg.f.state": "State", "mg.f.type": "Type",
      "mg.f.rev": "Rev.", "mg.f.issued": "Issued on", "mg.f.tasksDone": "Tasks", "mg.add": "Add", "mg.del": "Delete",
      "mg.del.ask": "Delete \"{name}\"?", "mg.nextRev": "Next revision", "mg.noMilestone": "—",
      "mg.task.ph": "New task…", "mg.mile.ph": "New milestone…", "mg.del.ph": "New deliverable…",
      "mg.empty.tasks": "No task.", "mg.empty.miles": "No milestone.", "mg.empty.dels": "No deliverable.",
      "mg.ts.todo": "To do", "mg.ts.doing": "Doing", "mg.ts.done": "Done", "mg.ms.planned": "Planned", "mg.ms.reached": "Reached",
      "mg.ds.todo": "To produce", "mg.ds.issued": "Issued", "mg.ds.approved": "Approved",
      "mg.dt.folios": "Folios", "mg.dt.bom": "Bill of materials", "mg.dt.terminals": "Terminal strips", "mg.dt.wiring": "Wiring list",
      "mg.dt.pdf": "PDF export", "mg.dt.cad": "DXF / DWG export", "mg.dt.project": "Project file", "mg.dt.other": "Other",
      "mg.h.when": "Date", "mg.h.what": "Change", "mg.h.changes": "Changes", "mg.h.current": "Current", "mg.h.restore": "Restore",
      "mg.h.restore.ask": "Go back to the project as of {d}? A new revision is created; nothing is lost.",
      "mg.h.import": "Project import / creation", "mg.h.restored": "Revision restored.", "mg.late": "late",
      "mg.ai.welcome.pf": "Hello! I see all your projects: progress, delays, due dates, milestones, types and sub-projects. Ask me for a portfolio status, the late projects or this week's priorities. To act on a project, I open it and propose the changes.", "mg.ai.tip.pf": "Open the AI assistant for all the projects", "mg.ai.sug.pf.summary": "Summarise the portfolio", "mg.ai.sug.pf.late": "Which projects are late?", "mg.ai.sug.pf.soon": "Which milestones are due in the next two weeks?",
      "mg.f.version": "Version no.", "mg.f.version.ph": "e.g. V2.1, B",
      "mg.rte.b": "Bold (Ctrl+B)", "mg.rte.i": "Italic (Ctrl+I)", "mg.rte.u": "Underline (Ctrl+U)", "mg.rte.s": "Strikethrough", "mg.rte.h2": "Heading", "mg.rte.h3": "Subheading", "mg.rte.p": "Paragraph", "mg.rte.ul": "Bulleted list", "mg.rte.ol": "Numbered list", "mg.rte.quote": "Quote", "mg.rte.link": "Link", "mg.rte.clear": "Clear formatting", "mg.rte.undo": "Undo", "mg.rte.redo": "Redo", "mg.rte.link.ask": "Link address (https://…, mailto:…):", "mg.rte.link.bad": "Link refused: an https://, http:// or mailto: address is expected.",
      "mg.ai.resize": "Drag to resize · double-click: default width",
      "mg.cols": "Columns", "mg.drag.tip": "Drag to reorder (same level)", "mg.drag.fail": "Could not save the order.", "mg.cols.tip": "Show / hide columns", "mg.cols.all": "Show all", "mg.c.type": "Type", "mg.type.design": "Schematic", "mg.type.manage": "Non-schematic", "mg.type.design.long": "Schematic — opens in EtapX Schematic", "mg.type.manage.long": "Non-schematic — no EtapX Schematic", "mg.f.ptype": "Schematic", "mg.f.parent": "Parent project", "mg.parent.none": "— None (top-level project)", "mg.tab.subs": "Sub-projects", "mg.subs.new": "New sub-project", "mg.subs.attach": "Attach an existing project…", "mg.subs.attachBtn": "Attach", "mg.subs.detach": "Detach from this project", "mg.subs.empty": "No sub-project.", "mg.subs.attached": "Project attached.", "mg.subs.detached": "Project detached.", "mg.new.title": "New project", "mg.new.sub": "New sub-project of “{t}”", "mg.new.titleLbl": "Title", "mg.new.create": "Create", "mg.new.cancel": "Cancel", "mg.type.toManage.ask": "This project becomes non-schematic: its schematic is kept but it will no longer appear in EtapX Schematic. Continue?", "mg.sum.tip": "Including the sub-projects", "mg.subs.count": "{n} sub-project(s)", "mg.expand": "Expand", "mg.collapse": "Collapse",
      "mg.rename": "Rename the project", "mg.rename.prompt": "New project title:", "mg.renamed": "Project renamed.", "mg.rename.empty": "The title cannot be empty.",
      "mg.attrs": "Project attributes", "mg.attrs.help": "Free characteristics of the project: voltage, power, earthing system, protection rating…", "mg.attr.add": "Add an attribute", "mg.attr.name": "Name", "mg.attr.value": "Value", "mg.attr.unit": "Unit", "mg.attrs.empty": "No attribute.",
      "mg.ai.welcome": "Hello! I know this project's sheet, tasks, milestones, deliverables, versions and documents. Ask me about progress, what is late, or to prepare a schedule from a specification (“Analyse” button on a document). I propose the changes; you apply them.", "mg.ai.ph": "E.g.: Prepare milestones and tasks from the specification",
      "mg.docs": "Project documents", "mg.docs.help": "Specification, client brief, offer… The AI assistant can read them and derive the sheet, milestones and tasks.", "mg.docs.add": "Attach a document", "mg.docs.hint": "PDF, Word, Excel, text, images… 200 MB max per file — or drop them here.", "mg.docs.empty": "No document.", "mg.docs.analyze": "Analyse", "mg.docs.analyze.tip": "Ask the AI assistant to analyse this document", "mg.docs.noAI": "Format not read by the assistant (download only)", "mg.docs.del.ask": "Delete document “{name}”?", "mg.docs.added": "{n} document(s) attached.", "mg.docs.deleted": "Document deleted.", "mg.docs.prompt": "Analyse the attached document “{name}”: summarise it, then propose to complete the project sheet, milestones, tasks and deliverables.", "mg.ai": "AI assistant", "mg.ai.tip": "Open the AI assistant for this project", "mg.ai.close": "Close the AI assistant", "mg.ai.applied": "Assistant changes applied.", "mg.ai.sug.summary": "Summarise the project's progress", "mg.ai.sug.late": "Which tasks are late?", "mg.ai.sug.plan": "Propose milestones and tasks for this project", "mg.ai.sug.version": "Should we create a new version?",
      "mg.new": "New project", "mg.new.tip": "Create a project (EtapX Schematic wizard)", "mg.import": "Import", "mg.import.tip": "Import an existing project (.qet)", "mg.imported": "Project “{name}” imported.", "mg.importFail": "Import failed: invalid .qet file.", "mg.created": "Project created.", "mg.c.version": "Version", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "changed", "mg.k.version": "Version", "mg.k.noVersion": "None", "mg.k.changed": "schematic changed since", "mg.k.upToDate": "up to date", "mg.tab.versions": "Versions", "mg.v.help": "A version freezes the current state of the schematic (model revision): it can then be exported, printed, restored or copied into a new project.", "mg.v.label": "Version", "mg.v.labelPh": "e.g. A, V1.0", "mg.v.titlePh": "Purpose (e.g. Issued for approval)", "mg.v.author": "Author", "mg.v.create": "Create version", "mg.v.date": "Frozen on", "mg.v.content": "Content", "mg.v.contentVal": "{f} folio(s), {d} element(s)", "mg.v.subject": "Purpose", "mg.vs.draft": "Draft", "mg.vs.issued": "Issued", "mg.vs.approved": "Approved", "mg.vs.obsolete": "Obsolete", "mg.v.export": ".qet", "mg.v.export.tip": "Download the project as it was at this version", "mg.v.print": "PDF", "mg.v.print.tip": "Print / PDF of this version", "mg.v.restore": "Restore", "mg.v.restore.ask": "Go back to version {v}? A new revision is created; nothing is lost.", "mg.v.restored": "Version {v} restored.", "mg.v.copy": "Copy as project", "mg.v.copied": "Project “{t}” created from version {v}.", "mg.v.current": "Current state", "mg.v.empty": "No version.", "mg.v.changed": "The schematic has changed since version {v}.", "mg.v.created": "Version {v} created.", "mg.p.props": "Project properties", "mg.p.title": "Project title", "mg.p.vars": "Project variables (name=value, one per line) — usable as %{name}", "mg.p.save": "Save properties", "mg.p.saved": "Project properties saved.", "mg.p.nochange": "No change.", "mg.p.clean": "Clean up the project", "mg.p.clean.tip": "Remove the symbols no longer used from the project collection", "mg.p.cleaned": "Project cleaned up.", "mg.p.actions": "Project actions", "mg.p.export": "Export", "mg.p.print": "Print / PDF", "mg.p.archive": "Move to recycle bin", "mg.p.archive.ask": "Move project “{t}” to the recycle bin?", "mg.p.archived": "Project moved to the recycle bin.", "mg.p.restore": "Restore project", "mg.p.restored": "Project restored.", "mg.p.purge": "Delete permanently", "mg.p.purge.ask": "Permanently delete “{t}”? This cannot be undone.", "mg.del.subs.ask": "Delete project “{t}” and its {n} sub-project(s)? They go to the recycle bin and can be restored.", "mg.purge.subs.ask": "Permanently delete “{t}” and its {n} sub-project(s)? This cannot be undone.", "mg.p.purged": "Project permanently deleted.", "mg.emptyBin": "Empty recycle bin", "mg.emptyBin.ask": "Permanently delete the {n} project(s) in the recycle bin?", "mg.emptyBin.done": "{n} project(s) deleted.",
      "mg.f.category": "Project type", "mg.cat.ph": "Pick or type a type…", "mg.cat.add": "Add type “{t}”", "mg.cat.management": "Management", "mg.cat.engineering": "System engineering", "mg.cat.installation": "Installation engineering", "mg.cat.manufacturing": "Manufacturing", "mg.cat.governance": "Governance and coordination", "mg.cat.procurement": "Cost Management and Procurement", "mg.cat.commissioning": "Testing and Commissioning",
    },
    de: {
      "mod.manage.desc": "Projektmanagement: Übersicht, Aufgaben, Meilensteine, Lieferungen, Verlauf",
      "tbar.tagline.manage": "Verwaltung und Verfolgung elektrischer Projekte",
      "mg.title": "Projektübersicht", "mg.sub": "Fortschritt, Modellqualität und Organisation jedes Projekts.",
      "mg.search": "Projekt, Kunde, Auftrag suchen…", "mg.st.all": "Alle Status", "mg.archived": "Papierkorb",
      "mg.showArchived": "Papierkorb anzeigen", "mg.none": "Kein Projekt.", "mg.nomatch": "Kein passendes Projekt.", "mg.loading": "Wird geladen…",
      "mg.c.project": "Projekt", "mg.c.status": "Status", "mg.c.folios": "Blätter", "mg.c.devices": "Elemente", "mg.c.drc": "DRC",
      "mg.c.tasks": "Aufgaben", "mg.c.next": "Nächster Meilenstein", "mg.c.dels": "Lieferungen", "mg.c.changed": "Geändert",
      "mg.st.draft": "Entwurf", "mg.st.in_progress": "In Arbeit", "mg.st.review": "In Prüfung", "mg.st.delivered": "Geliefert",
      "mg.back": "Übersicht", "mg.openDesign": "In EtapX Schematic öffnen",
      "mg.k.folios": "Blätter", "mg.k.devices": "Elemente", "mg.k.drc": "DRC-Befunde", "mg.k.tasks": "Offene Aufgaben",
      "mg.k.late": "davon {n} überfällig", "mg.k.dels": "Ausgegebene Lieferungen", "mg.k.revs": "Revisionen", "mg.k.drcDetail": "{e} Fehler, {w} Warnung(en)",
      "mg.tab.sheet": "Steckbrief", "mg.tab.tasks": "Aufgaben", "mg.tab.miles": "Meilensteine", "mg.tab.dels": "Lieferungen", "mg.tab.history": "Verlauf",
      "mg.f.status": "Status", "mg.f.client": "Kunde", "mg.f.affair": "Auftragsnr.", "mg.f.manager": "Projektleiter",
      "mg.f.start": "Beginn", "mg.f.due": "Termin", "mg.f.desc": "Projektübersicht", "mg.save": "Speichern", "mg.saved": "Gespeichert.",
      "mg.f.title": "Bezeichnung", "mg.f.assignee": "Verantwortlich", "mg.f.milestone": "Meilenstein", "mg.f.state": "Zustand", "mg.f.type": "Typ",
      "mg.f.rev": "Index", "mg.f.issued": "Ausgegeben am", "mg.f.tasksDone": "Aufgaben", "mg.add": "Hinzufügen", "mg.del": "Löschen",
      "mg.del.ask": "„{name}“ löschen?", "mg.nextRev": "Nächster Index", "mg.noMilestone": "—",
      "mg.task.ph": "Neue Aufgabe…", "mg.mile.ph": "Neuer Meilenstein…", "mg.del.ph": "Neue Lieferung…",
      "mg.empty.tasks": "Keine Aufgabe.", "mg.empty.miles": "Kein Meilenstein.", "mg.empty.dels": "Keine Lieferung.",
      "mg.ts.todo": "Offen", "mg.ts.doing": "In Arbeit", "mg.ts.done": "Erledigt", "mg.ms.planned": "Geplant", "mg.ms.reached": "Erreicht",
      "mg.ds.todo": "Zu erstellen", "mg.ds.issued": "Ausgegeben", "mg.ds.approved": "Freigegeben",
      "mg.dt.folios": "Schaltplanblätter", "mg.dt.bom": "Stückliste", "mg.dt.terminals": "Klemmenpläne", "mg.dt.wiring": "Verdrahtungsliste",
      "mg.dt.pdf": "PDF-Export", "mg.dt.cad": "DXF-/DWG-Export", "mg.dt.project": "Projektdatei", "mg.dt.other": "Sonstiges",
      "mg.h.when": "Datum", "mg.h.what": "Änderung", "mg.h.changes": "Änderungen", "mg.h.current": "Aktuell", "mg.h.restore": "Wiederherstellen",
      "mg.h.restore.ask": "Zum Projektstand vom {d} zurückkehren? Es wird eine neue Revision angelegt; nichts geht verloren.",
      "mg.h.import": "Import / Anlage des Projekts", "mg.h.restored": "Revision wiederhergestellt.", "mg.late": "überfällig",
      "mg.ai.welcome.pf": "Hallo! Ich sehe alle Ihre Projekte: Fortschritt, Verzug, Termine, Meilensteine, Typen und Unterprojekte. Fragen Sie nach dem Portfoliostand, verspäteten Projekten oder den Prioritäten der Woche. Um ein Projekt zu ändern, öffne ich es und schlage die Änderungen vor.", "mg.ai.tip.pf": "KI-Assistent für alle Projekte öffnen", "mg.ai.sug.pf.summary": "Portfolio zusammenfassen", "mg.ai.sug.pf.late": "Welche Projekte sind im Verzug?", "mg.ai.sug.pf.soon": "Welche Meilensteine stehen in den nächsten zwei Wochen an?",
      "mg.f.version": "Versionsnummer", "mg.f.version.ph": "z. B. V2.1, B",
      "mg.rte.b": "Fett (Strg+B)", "mg.rte.i": "Kursiv (Strg+I)", "mg.rte.u": "Unterstrichen (Strg+U)", "mg.rte.s": "Durchgestrichen", "mg.rte.h2": "Überschrift", "mg.rte.h3": "Unterüberschrift", "mg.rte.p": "Absatz", "mg.rte.ul": "Aufzählung", "mg.rte.ol": "Nummerierte Liste", "mg.rte.quote": "Zitat", "mg.rte.link": "Link", "mg.rte.clear": "Formatierung entfernen", "mg.rte.undo": "Rückgängig", "mg.rte.redo": "Wiederholen", "mg.rte.link.ask": "Linkadresse (https://…, mailto:…):", "mg.rte.link.bad": "Link abgelehnt: https://-, http://- oder mailto:-Adresse erwartet.",
      "mg.ai.resize": "Ziehen zum Ändern der Breite · Doppelklick: Standardbreite",
      "mg.cols": "Spalten", "mg.drag.tip": "Ziehen zum Umsortieren (gleiche Ebene)", "mg.drag.fail": "Reihenfolge konnte nicht gespeichert werden.", "mg.cols.tip": "Spalten ein-/ausblenden", "mg.cols.all": "Alle anzeigen", "mg.c.type": "Typ", "mg.type.design": "Mit Schaltplan", "mg.type.manage": "Ohne Schaltplan", "mg.type.design.long": "Mit Schaltplan — öffnet in EtapX Schematic", "mg.type.manage.long": "Ohne Schaltplan — kein EtapX Schematic", "mg.f.ptype": "Schaltplan", "mg.f.parent": "Übergeordnetes Projekt", "mg.parent.none": "— Keines (Hauptprojekt)", "mg.tab.subs": "Unterprojekte", "mg.subs.new": "Neues Unterprojekt", "mg.subs.attach": "Vorhandenes Projekt zuordnen…", "mg.subs.attachBtn": "Zuordnen", "mg.subs.detach": "Von diesem Projekt lösen", "mg.subs.empty": "Kein Unterprojekt.", "mg.subs.attached": "Projekt zugeordnet.", "mg.subs.detached": "Projekt gelöst.", "mg.new.title": "Neues Projekt", "mg.new.sub": "Neues Unterprojekt von „{t}“", "mg.new.titleLbl": "Titel", "mg.new.create": "Anlegen", "mg.new.cancel": "Abbrechen", "mg.type.toManage.ask": "Dieses Projekt wird ein Projekt ohne Schaltplan: Der Schaltplan bleibt erhalten, erscheint aber nicht mehr in EtapX Schematic. Fortfahren?", "mg.sum.tip": "Einschließlich der Unterprojekte", "mg.subs.count": "{n} Unterprojekt(e)", "mg.expand": "Aufklappen", "mg.collapse": "Zuklappen",
      "mg.rename": "Projekt umbenennen", "mg.rename.prompt": "Neuer Projekttitel:", "mg.renamed": "Projekt umbenannt.", "mg.rename.empty": "Der Titel darf nicht leer sein.",
      "mg.attrs": "Projektattribute", "mg.attrs.help": "Freie Merkmale des Projekts: Spannung, Leistung, Netzform, Schutzart…", "mg.attr.add": "Attribut hinzufügen", "mg.attr.name": "Name", "mg.attr.value": "Wert", "mg.attr.unit": "Einheit", "mg.attrs.empty": "Kein Attribut.",
      "mg.ai.welcome": "Hallo! Ich kenne Steckbrief, Aufgaben, Meilensteine, Lieferungen, Versionen und Dokumente dieses Projekts. Fragen Sie nach dem Fortschritt, nach Überfälligem oder lassen Sie einen Plan aus einem Lastenheft erstellen (Schaltfläche „Analysieren“ an einem Dokument). Ich schlage die Änderungen vor; Sie übernehmen sie.", "mg.ai.ph": "Z. B.: Erstelle Meilensteine und Aufgaben aus dem Lastenheft",
      "mg.docs": "Projektdokumente", "mg.docs.help": "Lastenheft, Kundenbeschreibung, Angebot… Der KI-Assistent kann sie lesen und daraus Steckbrief, Meilensteine und Aufgaben ableiten.", "mg.docs.add": "Dokument anhängen", "mg.docs.hint": "PDF, Word, Excel, Text, Bilder… max. 200 MB pro Datei — oder hierher ziehen.", "mg.docs.empty": "Kein Dokument.", "mg.docs.analyze": "Analysieren", "mg.docs.analyze.tip": "Den KI-Assistenten dieses Dokument analysieren lassen", "mg.docs.noAI": "Format wird vom Assistenten nicht gelesen (nur Download)", "mg.docs.del.ask": "Dokument „{name}“ löschen?", "mg.docs.added": "{n} Dokument(e) angehängt.", "mg.docs.deleted": "Dokument gelöscht.", "mg.docs.prompt": "Analysiere das angehängte Dokument „{name}“: fasse es zusammen und schlage dann vor, Steckbrief, Meilensteine, Aufgaben und Lieferungen zu ergänzen.", "mg.ai": "KI-Assistent", "mg.ai.tip": "KI-Assistent für dieses Projekt öffnen", "mg.ai.close": "KI-Assistent schließen", "mg.ai.applied": "Änderungen des Assistenten übernommen.", "mg.ai.sug.summary": "Fasse den Projektfortschritt zusammen", "mg.ai.sug.late": "Welche Aufgaben sind überfällig?", "mg.ai.sug.plan": "Schlage Meilensteine und Aufgaben für dieses Projekt vor", "mg.ai.sug.version": "Sollten wir eine neue Version anlegen?",
      "mg.new": "Neues Projekt", "mg.new.tip": "Projekt anlegen (Assistent von EtapX Schematic)", "mg.import": "Importieren", "mg.import.tip": "Vorhandenes Projekt importieren (.qet)", "mg.imported": "Projekt „{name}“ importiert.", "mg.importFail": "Import fehlgeschlagen: ungültige .qet-Datei.", "mg.created": "Projekt angelegt.", "mg.c.version": "Version", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "geändert", "mg.k.version": "Version", "mg.k.noVersion": "Keine", "mg.k.changed": "Schaltplan geändert seit", "mg.k.upToDate": "aktuell", "mg.tab.versions": "Versionen", "mg.v.help": "Eine Version friert den aktuellen Stand des Schaltplans ein (Modellrevision): Sie kann dann exportiert, gedruckt, wiederhergestellt oder in ein neues Projekt kopiert werden.", "mg.v.label": "Version", "mg.v.labelPh": "z. B. A, V1.0", "mg.v.titlePh": "Zweck (z. B. Zur Freigabe)", "mg.v.author": "Autor", "mg.v.create": "Version anlegen", "mg.v.date": "Eingefroren am", "mg.v.content": "Inhalt", "mg.v.contentVal": "{f} Blatt/Blätter, {d} Element(e)", "mg.v.subject": "Zweck", "mg.vs.draft": "Entwurf", "mg.vs.issued": "Ausgegeben", "mg.vs.approved": "Freigegeben", "mg.vs.obsolete": "Veraltet", "mg.v.export": ".qet", "mg.v.export.tip": "Projekt im Stand dieser Version herunterladen", "mg.v.print": "PDF", "mg.v.print.tip": "Drucken / PDF dieser Version", "mg.v.restore": "Wiederherstellen", "mg.v.restore.ask": "Zu Version {v} zurückkehren? Es wird eine neue Revision angelegt; nichts geht verloren.", "mg.v.restored": "Version {v} wiederhergestellt.", "mg.v.copy": "Als Projekt kopieren", "mg.v.copied": "Projekt „{t}“ aus Version {v} angelegt.", "mg.v.current": "Aktueller Stand", "mg.v.empty": "Keine Version.", "mg.v.changed": "Der Schaltplan wurde seit Version {v} geändert.", "mg.v.created": "Version {v} angelegt.", "mg.p.props": "Projekteigenschaften", "mg.p.title": "Projekttitel", "mg.p.vars": "Projektvariablen (Name=Wert, eine pro Zeile) — nutzbar als %{Name}", "mg.p.save": "Eigenschaften speichern", "mg.p.saved": "Projekteigenschaften gespeichert.", "mg.p.nochange": "Keine Änderung.", "mg.p.clean": "Projekt bereinigen", "mg.p.clean.tip": "Nicht mehr verwendete Symbole aus der Projektsammlung entfernen", "mg.p.cleaned": "Projekt bereinigt.", "mg.p.actions": "Projektaktionen", "mg.p.export": "Exportieren", "mg.p.print": "Drucken / PDF", "mg.p.archive": "In den Papierkorb", "mg.p.archive.ask": "Projekt „{t}“ in den Papierkorb verschieben?", "mg.p.archived": "Projekt in den Papierkorb verschoben.", "mg.p.restore": "Projekt wiederherstellen", "mg.p.restored": "Projekt wiederhergestellt.", "mg.p.purge": "Endgültig löschen", "mg.p.purge.ask": "„{t}“ endgültig löschen? Dies kann nicht rückgängig gemacht werden.", "mg.del.subs.ask": "Projekt „{t}“ und seine {n} Unterprojekt(e) löschen? Sie kommen in den Papierkorb und können wiederhergestellt werden.", "mg.purge.subs.ask": "„{t}“ und seine {n} Unterprojekt(e) endgültig löschen? Dies kann nicht rückgängig gemacht werden.", "mg.p.purged": "Projekt endgültig gelöscht.", "mg.emptyBin": "Papierkorb leeren", "mg.emptyBin.ask": "Die {n} Projekt(e) im Papierkorb endgültig löschen?", "mg.emptyBin.done": "{n} Projekt(e) gelöscht.",
      "mg.f.category": "Projekttyp", "mg.cat.ph": "Typ wählen oder eingeben…", "mg.cat.add": "Typ „{t}“ hinzufügen", "mg.cat.management": "Management", "mg.cat.engineering": "System-Engineering", "mg.cat.installation": "Anlagen-Engineering", "mg.cat.manufacturing": "Fertigung", "mg.cat.governance": "Governance und Koordination", "mg.cat.procurement": "Kostenmanagement und Beschaffung", "mg.cat.commissioning": "Prüfung und Inbetriebnahme",
    },
    es: {
      "mod.manage.desc": "Gestión de proyecto: panel, tareas, hitos, entregables, historial",
      "tbar.tagline.manage": "Gestión y seguimiento de proyectos eléctricos",
      "mg.title": "Panel de proyectos", "mg.sub": "Avance, calidad del modelo y organización de cada proyecto.",
      "mg.search": "Buscar un proyecto, un cliente, un expediente…", "mg.st.all": "Todos los estados", "mg.archived": "Papelera",
      "mg.showArchived": "Mostrar la papelera", "mg.none": "Ningún proyecto.", "mg.nomatch": "Ningún proyecto coincide.", "mg.loading": "Cargando…",
      "mg.c.project": "Proyecto", "mg.c.status": "Estado", "mg.c.folios": "Folios", "mg.c.devices": "Elementos", "mg.c.drc": "DRC",
      "mg.c.tasks": "Tareas", "mg.c.next": "Próximo hito", "mg.c.dels": "Entregables", "mg.c.changed": "Modificado",
      "mg.st.draft": "Borrador", "mg.st.in_progress": "En curso", "mg.st.review": "En validación", "mg.st.delivered": "Entregado",
      "mg.back": "Panel", "mg.openDesign": "Abrir en EtapX Schematic",
      "mg.k.folios": "Folios", "mg.k.devices": "Elementos", "mg.k.drc": "Anomalías DRC", "mg.k.tasks": "Tareas abiertas",
      "mg.k.late": "{n} con retraso", "mg.k.dels": "Entregables emitidos", "mg.k.revs": "Revisiones", "mg.k.drcDetail": "{e} error(es), {w} aviso(s)",
      "mg.tab.sheet": "Ficha", "mg.tab.tasks": "Tareas", "mg.tab.miles": "Hitos", "mg.tab.dels": "Entregables", "mg.tab.history": "Historial",
      "mg.f.status": "Estado", "mg.f.client": "Cliente", "mg.f.affair": "N.º de expediente", "mg.f.manager": "Jefe de proyecto",
      "mg.f.start": "Inicio", "mg.f.due": "Vencimiento", "mg.f.desc": "Resumen del proyecto", "mg.save": "Guardar", "mg.saved": "Guardado.",
      "mg.f.title": "Título", "mg.f.assignee": "Responsable", "mg.f.milestone": "Hito", "mg.f.state": "Estado", "mg.f.type": "Tipo",
      "mg.f.rev": "Índice", "mg.f.issued": "Emitido el", "mg.f.tasksDone": "Tareas", "mg.add": "Añadir", "mg.del": "Eliminar",
      "mg.del.ask": "¿Eliminar «{name}»?", "mg.nextRev": "Índice siguiente", "mg.noMilestone": "—",
      "mg.task.ph": "Nueva tarea…", "mg.mile.ph": "Nuevo hito…", "mg.del.ph": "Nuevo entregable…",
      "mg.empty.tasks": "Ninguna tarea.", "mg.empty.miles": "Ningún hito.", "mg.empty.dels": "Ningún entregable.",
      "mg.ts.todo": "Pendiente", "mg.ts.doing": "En curso", "mg.ts.done": "Terminada", "mg.ms.planned": "Previsto", "mg.ms.reached": "Alcanzado",
      "mg.ds.todo": "Por producir", "mg.ds.issued": "Emitido", "mg.ds.approved": "Validado",
      "mg.dt.folios": "Folios", "mg.dt.bom": "Lista de materiales", "mg.dt.terminals": "Borneros", "mg.dt.wiring": "Lista de cableado",
      "mg.dt.pdf": "Exportación PDF", "mg.dt.cad": "Exportación DXF / DWG", "mg.dt.project": "Archivo de proyecto", "mg.dt.other": "Otro",
      "mg.h.when": "Fecha", "mg.h.what": "Modificación", "mg.h.changes": "Cambios", "mg.h.current": "Actual", "mg.h.restore": "Restaurar",
      "mg.h.restore.ask": "¿Volver al estado del proyecto del {d}? Se crea una nueva revisión; no se pierde nada.",
      "mg.h.import": "Importación / creación del proyecto", "mg.h.restored": "Revisión restaurada.", "mg.late": "con retraso",
      "mg.ai.welcome.pf": "¡Hola! Veo todos sus proyectos: avance, retrasos, vencimientos, hitos, tipos y subproyectos. Pídame el estado de la cartera, los proyectos con retraso o las prioridades de la semana. Para actuar sobre un proyecto, lo abro y le propongo los cambios.", "mg.ai.tip.pf": "Abrir el asistente IA para todos los proyectos", "mg.ai.sug.pf.summary": "Resume la cartera", "mg.ai.sug.pf.late": "¿Qué proyectos van con retraso?", "mg.ai.sug.pf.soon": "¿Qué hitos vencen en las próximas dos semanas?",
      "mg.f.version": "N.º de versión", "mg.f.version.ph": "p. ej. V2.1, B",
      "mg.rte.b": "Negrita (Ctrl+B)", "mg.rte.i": "Cursiva (Ctrl+I)", "mg.rte.u": "Subrayado (Ctrl+U)", "mg.rte.s": "Tachado", "mg.rte.h2": "Título", "mg.rte.h3": "Subtítulo", "mg.rte.p": "Párrafo", "mg.rte.ul": "Lista con viñetas", "mg.rte.ol": "Lista numerada", "mg.rte.quote": "Cita", "mg.rte.link": "Enlace", "mg.rte.clear": "Borrar formato", "mg.rte.undo": "Deshacer", "mg.rte.redo": "Rehacer", "mg.rte.link.ask": "Dirección del enlace (https://…, mailto:…):", "mg.rte.link.bad": "Enlace rechazado: se espera una dirección https://, http:// o mailto:.",
      "mg.ai.resize": "Arrastrar para redimensionar · doble clic: ancho por defecto",
      "mg.cols": "Columnas", "mg.drag.tip": "Arrastrar para reordenar (mismo nivel)", "mg.drag.fail": "No se pudo guardar el orden.", "mg.cols.tip": "Mostrar / ocultar columnas", "mg.cols.all": "Mostrar todas", "mg.c.type": "Tipo", "mg.type.design": "Esquemático", "mg.type.manage": "No esquemático", "mg.type.design.long": "Esquemático — se abre en EtapX Schematic", "mg.type.manage.long": "No esquemático — sin EtapX Schematic", "mg.f.ptype": "Esquema", "mg.f.parent": "Proyecto padre", "mg.parent.none": "— Ninguno (proyecto raíz)", "mg.tab.subs": "Subproyectos", "mg.subs.new": "Nuevo subproyecto", "mg.subs.attach": "Vincular un proyecto existente…", "mg.subs.attachBtn": "Vincular", "mg.subs.detach": "Desvincular de este proyecto", "mg.subs.empty": "Ningún subproyecto.", "mg.subs.attached": "Proyecto vinculado.", "mg.subs.detached": "Proyecto desvinculado.", "mg.new.title": "Nuevo proyecto", "mg.new.sub": "Nuevo subproyecto de «{t}»", "mg.new.titleLbl": "Título", "mg.new.create": "Crear", "mg.new.cancel": "Cancelar", "mg.type.toManage.ask": "Este proyecto pasa a ser no esquemático: su esquema se conserva pero ya no aparecerá en EtapX Schematic. ¿Continuar?", "mg.sum.tip": "Incluidos los subproyectos", "mg.subs.count": "{n} subproyecto(s)", "mg.expand": "Desplegar", "mg.collapse": "Plegar",
      "mg.rename": "Renombrar el proyecto", "mg.rename.prompt": "Nuevo título del proyecto:", "mg.renamed": "Proyecto renombrado.", "mg.rename.empty": "El título no puede estar vacío.",
      "mg.attrs": "Atributos del proyecto", "mg.attrs.help": "Características libres del proyecto: tensión, potencia, régimen de neutro, grado de protección…", "mg.attr.add": "Añadir un atributo", "mg.attr.name": "Nombre", "mg.attr.value": "Valor", "mg.attr.unit": "Unidad", "mg.attrs.empty": "Ningún atributo.",
      "mg.ai.welcome": "¡Hola! Conozco la ficha, las tareas, los hitos, los entregables, las versiones y los documentos de este proyecto. Pregúnteme por el avance, lo que va con retraso, o pídame preparar una planificación a partir de un pliego (botón «Analizar» en un documento). Yo propongo los cambios; usted los aplica.", "mg.ai.ph": "Ej.: Prepara los hitos y las tareas a partir del pliego de condiciones",
      "mg.docs": "Documentos del proyecto", "mg.docs.help": "Pliego de condiciones, descripción del cliente, oferta… El asistente IA puede leerlos y deducir la ficha, los hitos y las tareas.", "mg.docs.add": "Adjuntar un documento", "mg.docs.hint": "PDF, Word, Excel, texto, imágenes… 200 MB máx. por archivo — o arrástrelos aquí.", "mg.docs.empty": "Ningún documento.", "mg.docs.analyze": "Analizar", "mg.docs.analyze.tip": "Pedir al asistente IA que analice este documento", "mg.docs.noAI": "Formato no leído por el asistente (solo descarga)", "mg.docs.del.ask": "¿Eliminar el documento «{name}»?", "mg.docs.added": "{n} documento(s) adjuntado(s).", "mg.docs.deleted": "Documento eliminado.", "mg.docs.prompt": "Analiza el documento adjunto «{name}»: resúmelo y luego propón completar la ficha del proyecto, los hitos, las tareas y los entregables.", "mg.ai": "Asistente IA", "mg.ai.tip": "Abrir el asistente IA para este proyecto", "mg.ai.close": "Cerrar el asistente IA", "mg.ai.applied": "Cambios del asistente aplicados.", "mg.ai.sug.summary": "Resume el avance del proyecto", "mg.ai.sug.late": "¿Qué tareas van con retraso?", "mg.ai.sug.plan": "Propón hitos y tareas para este proyecto", "mg.ai.sug.version": "¿Conviene crear una nueva versión?",
      "mg.new": "Nuevo proyecto", "mg.new.tip": "Crear un proyecto (asistente de EtapX Schematic)", "mg.import": "Importar", "mg.import.tip": "Importar un proyecto existente (.qet)", "mg.imported": "Proyecto «{name}» importado.", "mg.importFail": "Error de importación: archivo .qet no válido.", "mg.created": "Proyecto creado.", "mg.c.version": "Versión", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "modificada", "mg.k.version": "Versión", "mg.k.noVersion": "Ninguna", "mg.k.changed": "esquema modificado desde", "mg.k.upToDate": "al día", "mg.tab.versions": "Versiones", "mg.v.help": "Una versión congela el estado actual del esquema (revisión del modelo): después puede exportarse, imprimirse, restaurarse o copiarse en un nuevo proyecto.", "mg.v.label": "Versión", "mg.v.labelPh": "p. ej. A, V1.0", "mg.v.titlePh": "Objeto (p. ej. Emitido para aprobación)", "mg.v.author": "Autor", "mg.v.create": "Crear la versión", "mg.v.date": "Congelada el", "mg.v.content": "Contenido", "mg.v.contentVal": "{f} folio(s), {d} elemento(s)", "mg.v.subject": "Objeto", "mg.vs.draft": "Borrador", "mg.vs.issued": "Emitida", "mg.vs.approved": "Validada", "mg.vs.obsolete": "Obsoleta", "mg.v.export": ".qet", "mg.v.export.tip": "Descargar el proyecto tal como estaba en esta versión", "mg.v.print": "PDF", "mg.v.print.tip": "Imprimir / PDF de esta versión", "mg.v.restore": "Restaurar", "mg.v.restore.ask": "¿Volver a la versión {v}? Se crea una nueva revisión; no se pierde nada.", "mg.v.restored": "Versión {v} restaurada.", "mg.v.copy": "Copiar como proyecto", "mg.v.copied": "Proyecto «{t}» creado a partir de la versión {v}.", "mg.v.current": "Estado actual", "mg.v.empty": "Ninguna versión.", "mg.v.changed": "El esquema se ha modificado desde la versión {v}.", "mg.v.created": "Versión {v} creada.", "mg.p.props": "Propiedades del proyecto", "mg.p.title": "Título del proyecto", "mg.p.vars": "Variables del proyecto (nombre=valor, una por línea) — utilizables como %{nombre}", "mg.p.save": "Guardar las propiedades", "mg.p.saved": "Propiedades del proyecto guardadas.", "mg.p.nochange": "Sin cambios.", "mg.p.clean": "Limpiar el proyecto", "mg.p.clean.tip": "Quitar de la colección del proyecto los símbolos que ya no se usan", "mg.p.cleaned": "Proyecto limpiado.", "mg.p.actions": "Acciones del proyecto", "mg.p.export": "Exportar", "mg.p.print": "Imprimir / PDF", "mg.p.archive": "Mover a la papelera", "mg.p.archive.ask": "¿Mover el proyecto «{t}» a la papelera?", "mg.p.archived": "Proyecto movido a la papelera.", "mg.p.restore": "Restaurar el proyecto", "mg.p.restored": "Proyecto restaurado.", "mg.p.purge": "Eliminar definitivamente", "mg.p.purge.ask": "¿Eliminar definitivamente «{t}»? Esta acción es irreversible.", "mg.del.subs.ask": "¿Eliminar el proyecto «{t}» y sus {n} subproyecto(s)? Van a la papelera y pueden restaurarse.", "mg.purge.subs.ask": "¿Eliminar definitivamente «{t}» y sus {n} subproyecto(s)? Esta acción es irreversible.", "mg.p.purged": "Proyecto eliminado definitivamente.", "mg.emptyBin": "Vaciar la papelera", "mg.emptyBin.ask": "¿Eliminar definitivamente los {n} proyecto(s) de la papelera?", "mg.emptyBin.done": "{n} proyecto(s) eliminado(s).",
      "mg.f.category": "Tipo de proyecto", "mg.cat.ph": "Elegir o escribir un tipo…", "mg.cat.add": "Añadir el tipo «{t}»", "mg.cat.management": "Gestión", "mg.cat.engineering": "Ingeniería de sistemas", "mg.cat.installation": "Ingeniería de instalaciones", "mg.cat.manufacturing": "Fabricación", "mg.cat.governance": "Gobernanza y coordinación", "mg.cat.procurement": "Gestión de costes y compras", "mg.cat.commissioning": "Pruebas y puesta en servicio",
    },
    it: {
      "mod.manage.desc": "Gestione progetto: cruscotto, attività, milestone, consegne, cronologia",
      "tbar.tagline.manage": "Gestione e monitoraggio dei progetti elettrici",
      "mg.title": "Cruscotto progetti", "mg.sub": "Avanzamento, qualità del modello e organizzazione di ogni progetto.",
      "mg.search": "Cerca un progetto, un cliente, una commessa…", "mg.st.all": "Tutti gli stati", "mg.archived": "Cestino",
      "mg.showArchived": "Mostra il cestino", "mg.none": "Nessun progetto.", "mg.nomatch": "Nessun progetto corrispondente.", "mg.loading": "Caricamento…",
      "mg.c.project": "Progetto", "mg.c.status": "Stato", "mg.c.folios": "Fogli", "mg.c.devices": "Elementi", "mg.c.drc": "DRC",
      "mg.c.tasks": "Attività", "mg.c.next": "Prossima milestone", "mg.c.dels": "Consegne", "mg.c.changed": "Modificato",
      "mg.st.draft": "Bozza", "mg.st.in_progress": "In corso", "mg.st.review": "In verifica", "mg.st.delivered": "Consegnato",
      "mg.back": "Cruscotto", "mg.openDesign": "Apri in EtapX Schematic",
      "mg.k.folios": "Fogli", "mg.k.devices": "Elementi", "mg.k.drc": "Anomalie DRC", "mg.k.tasks": "Attività aperte",
      "mg.k.late": "{n} in ritardo", "mg.k.dels": "Consegne emesse", "mg.k.revs": "Revisioni", "mg.k.drcDetail": "{e} errore/i, {w} avviso/i",
      "mg.tab.sheet": "Scheda", "mg.tab.tasks": "Attività", "mg.tab.miles": "Milestone", "mg.tab.dels": "Consegne", "mg.tab.history": "Cronologia",
      "mg.f.status": "Stato", "mg.f.client": "Cliente", "mg.f.affair": "N. commessa", "mg.f.manager": "Capo progetto",
      "mg.f.start": "Inizio", "mg.f.due": "Scadenza", "mg.f.desc": "Panoramica del progetto", "mg.save": "Salva", "mg.saved": "Salvato.",
      "mg.f.title": "Titolo", "mg.f.assignee": "Responsabile", "mg.f.milestone": "Milestone", "mg.f.state": "Stato", "mg.f.type": "Tipo",
      "mg.f.rev": "Indice", "mg.f.issued": "Emesso il", "mg.f.tasksDone": "Attività", "mg.add": "Aggiungi", "mg.del": "Elimina",
      "mg.del.ask": "Eliminare «{name}»?", "mg.nextRev": "Indice successivo", "mg.noMilestone": "—",
      "mg.task.ph": "Nuova attività…", "mg.mile.ph": "Nuova milestone…", "mg.del.ph": "Nuova consegna…",
      "mg.empty.tasks": "Nessuna attività.", "mg.empty.miles": "Nessuna milestone.", "mg.empty.dels": "Nessuna consegna.",
      "mg.ts.todo": "Da fare", "mg.ts.doing": "In corso", "mg.ts.done": "Completata", "mg.ms.planned": "Prevista", "mg.ms.reached": "Raggiunta",
      "mg.ds.todo": "Da produrre", "mg.ds.issued": "Emessa", "mg.ds.approved": "Approvata",
      "mg.dt.folios": "Fogli", "mg.dt.bom": "Distinta materiali", "mg.dt.terminals": "Morsettiere", "mg.dt.wiring": "Lista cablaggi",
      "mg.dt.pdf": "Esportazione PDF", "mg.dt.cad": "Esportazione DXF / DWG", "mg.dt.project": "File di progetto", "mg.dt.other": "Altro",
      "mg.h.when": "Data", "mg.h.what": "Modifica", "mg.h.changes": "Modifiche", "mg.h.current": "Attuale", "mg.h.restore": "Ripristina",
      "mg.h.restore.ask": "Tornare allo stato del progetto del {d}? Viene creata una nuova revisione; non si perde nulla.",
      "mg.h.import": "Importazione / creazione del progetto", "mg.h.restored": "Revisione ripristinata.", "mg.late": "in ritardo",
      "mg.ai.welcome.pf": "Ciao! Vedo tutti i tuoi progetti: avanzamento, ritardi, scadenze, milestone, tipi e sottoprogetti. Chiedimi lo stato del portafoglio, i progetti in ritardo o le priorità della settimana. Per agire su un progetto, lo apro e ti propongo le modifiche.", "mg.ai.tip.pf": "Apri l'assistente IA per tutti i progetti", "mg.ai.sug.pf.summary": "Riassumi il portafoglio", "mg.ai.sug.pf.late": "Quali progetti sono in ritardo?", "mg.ai.sug.pf.soon": "Quali milestone scadono nelle prossime due settimane?",
      "mg.f.version": "N. versione", "mg.f.version.ph": "es. V2.1, B",
      "mg.rte.b": "Grassetto (Ctrl+B)", "mg.rte.i": "Corsivo (Ctrl+I)", "mg.rte.u": "Sottolineato (Ctrl+U)", "mg.rte.s": "Barrato", "mg.rte.h2": "Titolo", "mg.rte.h3": "Sottotitolo", "mg.rte.p": "Paragrafo", "mg.rte.ul": "Elenco puntato", "mg.rte.ol": "Elenco numerato", "mg.rte.quote": "Citazione", "mg.rte.link": "Link", "mg.rte.clear": "Cancella formattazione", "mg.rte.undo": "Annulla", "mg.rte.redo": "Ripeti", "mg.rte.link.ask": "Indirizzo del link (https://…, mailto:…):", "mg.rte.link.bad": "Link rifiutato: è atteso un indirizzo https://, http:// o mailto:.",
      "mg.ai.resize": "Trascina per ridimensionare · doppio clic: larghezza predefinita",
      "mg.cols": "Colonne", "mg.drag.tip": "Trascina per riordinare (stesso livello)", "mg.drag.fail": "Impossibile salvare l'ordine.", "mg.cols.tip": "Mostra / nascondi colonne", "mg.cols.all": "Mostra tutte", "mg.c.type": "Tipo", "mg.type.design": "Schematico", "mg.type.manage": "Non schematico", "mg.type.design.long": "Schematico — si apre in EtapX Schematic", "mg.type.manage.long": "Non schematico — senza EtapX Schematic", "mg.f.ptype": "Schema", "mg.f.parent": "Progetto padre", "mg.parent.none": "— Nessuno (progetto radice)", "mg.tab.subs": "Sottoprogetti", "mg.subs.new": "Nuovo sottoprogetto", "mg.subs.attach": "Collega un progetto esistente…", "mg.subs.attachBtn": "Collega", "mg.subs.detach": "Scollega da questo progetto", "mg.subs.empty": "Nessun sottoprogetto.", "mg.subs.attached": "Progetto collegato.", "mg.subs.detached": "Progetto scollegato.", "mg.new.title": "Nuovo progetto", "mg.new.sub": "Nuovo sottoprogetto di «{t}»", "mg.new.titleLbl": "Titolo", "mg.new.create": "Crea", "mg.new.cancel": "Annulla", "mg.type.toManage.ask": "Questo progetto diventa non schematico: lo schema è conservato ma non apparirà più in EtapX Schematic. Continuare?", "mg.sum.tip": "Inclusi i sottoprogetti", "mg.subs.count": "{n} sottoprogetto/i", "mg.expand": "Espandi", "mg.collapse": "Comprimi",
      "mg.rename": "Rinomina il progetto", "mg.rename.prompt": "Nuovo titolo del progetto:", "mg.renamed": "Progetto rinominato.", "mg.rename.empty": "Il titolo non può essere vuoto.",
      "mg.attrs": "Attributi del progetto", "mg.attrs.help": "Caratteristiche libere del progetto: tensione, potenza, sistema di neutro, grado di protezione…", "mg.attr.add": "Aggiungi un attributo", "mg.attr.name": "Nome", "mg.attr.value": "Valore", "mg.attr.unit": "Unità", "mg.attrs.empty": "Nessun attributo.",
      "mg.ai.welcome": "Ciao! Conosco la scheda, le attività, le milestone, le consegne, le versioni e i documenti di questo progetto. Chiedimi l'avanzamento, cosa è in ritardo, o di preparare una pianificazione da un capitolato (pulsante «Analizza» su un documento). Io propongo le modifiche; tu le applichi.", "mg.ai.ph": "Es.: Prepara milestone e attività dal capitolato",
      "mg.docs": "Documenti del progetto", "mg.docs.help": "Capitolato, descrizione del cliente, offerta… L'assistente IA può leggerli e ricavarne scheda, milestone e attività.", "mg.docs.add": "Allega un documento", "mg.docs.hint": "PDF, Word, Excel, testo, immagini… max 200 MB per file — oppure trascinali qui.", "mg.docs.empty": "Nessun documento.", "mg.docs.analyze": "Analizza", "mg.docs.analyze.tip": "Chiedi all'assistente IA di analizzare questo documento", "mg.docs.noAI": "Formato non letto dall'assistente (solo download)", "mg.docs.del.ask": "Eliminare il documento «{name}»?", "mg.docs.added": "{n} documento/i allegato/i.", "mg.docs.deleted": "Documento eliminato.", "mg.docs.prompt": "Analizza il documento allegato «{name}»: riassumilo, poi proponi di completare la scheda progetto, le milestone, le attività e le consegne.", "mg.ai": "Assistente IA", "mg.ai.tip": "Apri l'assistente IA per questo progetto", "mg.ai.close": "Chiudi l'assistente IA", "mg.ai.applied": "Modifiche dell'assistente applicate.", "mg.ai.sug.summary": "Riassumi l'avanzamento del progetto", "mg.ai.sug.late": "Quali attività sono in ritardo?", "mg.ai.sug.plan": "Proponi milestone e attività per questo progetto", "mg.ai.sug.version": "Conviene creare una nuova versione?",
      "mg.new": "Nuovo progetto", "mg.new.tip": "Crea un progetto (procedura guidata di EtapX Schematic)", "mg.import": "Importa", "mg.import.tip": "Importa un progetto esistente (.qet)", "mg.imported": "Progetto «{name}» importato.", "mg.importFail": "Importazione non riuscita: file .qet non valido.", "mg.created": "Progetto creato.", "mg.c.version": "Versione", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "modificata", "mg.k.version": "Versione", "mg.k.noVersion": "Nessuna", "mg.k.changed": "schema modificato dal", "mg.k.upToDate": "aggiornata", "mg.tab.versions": "Versioni", "mg.v.help": "Una versione congela lo stato attuale dello schema (revisione del modello): può poi essere esportata, stampata, ripristinata o copiata in un nuovo progetto.", "mg.v.label": "Versione", "mg.v.labelPh": "es. A, V1.0", "mg.v.titlePh": "Oggetto (es. Emesso per approvazione)", "mg.v.author": "Autore", "mg.v.create": "Crea la versione", "mg.v.date": "Congelata il", "mg.v.content": "Contenuto", "mg.v.contentVal": "{f} foglio/i, {d} elemento/i", "mg.v.subject": "Oggetto", "mg.vs.draft": "Bozza", "mg.vs.issued": "Emessa", "mg.vs.approved": "Approvata", "mg.vs.obsolete": "Obsoleta", "mg.v.export": ".qet", "mg.v.export.tip": "Scarica il progetto com'era in questa versione", "mg.v.print": "PDF", "mg.v.print.tip": "Stampa / PDF di questa versione", "mg.v.restore": "Ripristina", "mg.v.restore.ask": "Tornare alla versione {v}? Viene creata una nuova revisione; non si perde nulla.", "mg.v.restored": "Versione {v} ripristinata.", "mg.v.copy": "Copia come progetto", "mg.v.copied": "Progetto «{t}» creato dalla versione {v}.", "mg.v.current": "Stato attuale", "mg.v.empty": "Nessuna versione.", "mg.v.changed": "Lo schema è stato modificato dopo la versione {v}.", "mg.v.created": "Versione {v} creata.", "mg.p.props": "Proprietà del progetto", "mg.p.title": "Titolo del progetto", "mg.p.vars": "Variabili del progetto (nome=valore, una per riga) — utilizzabili come %{nome}", "mg.p.save": "Salva le proprietà", "mg.p.saved": "Proprietà del progetto salvate.", "mg.p.nochange": "Nessuna modifica.", "mg.p.clean": "Pulisci il progetto", "mg.p.clean.tip": "Rimuovi dalla collezione del progetto i simboli non più usati", "mg.p.cleaned": "Progetto pulito.", "mg.p.actions": "Azioni sul progetto", "mg.p.export": "Esporta", "mg.p.print": "Stampa / PDF", "mg.p.archive": "Sposta nel cestino", "mg.p.archive.ask": "Spostare il progetto «{t}» nel cestino?", "mg.p.archived": "Progetto spostato nel cestino.", "mg.p.restore": "Ripristina il progetto", "mg.p.restored": "Progetto ripristinato.", "mg.p.purge": "Elimina definitivamente", "mg.p.purge.ask": "Eliminare definitivamente «{t}»? L'operazione è irreversibile.", "mg.del.subs.ask": "Eliminare il progetto «{t}» e i suoi {n} sottoprogetto/i? Vanno nel cestino e possono essere ripristinati.", "mg.purge.subs.ask": "Eliminare definitivamente «{t}» e i suoi {n} sottoprogetto/i? L'operazione è irreversibile.", "mg.p.purged": "Progetto eliminato definitivamente.", "mg.emptyBin": "Svuota il cestino", "mg.emptyBin.ask": "Eliminare definitivamente i {n} progetto/i nel cestino?", "mg.emptyBin.done": "{n} progetto/i eliminato/i.",
      "mg.f.category": "Tipo di progetto", "mg.cat.ph": "Scegli o scrivi un tipo…", "mg.cat.add": "Aggiungi il tipo «{t}»", "mg.cat.management": "Management", "mg.cat.engineering": "Ingegneria di sistema", "mg.cat.installation": "Ingegneria degli impianti", "mg.cat.manufacturing": "Produzione", "mg.cat.governance": "Governance e coordinamento", "mg.cat.procurement": "Gestione costi e acquisti", "mg.cat.commissioning": "Collaudo e messa in servizio",
    },
    ja: {
      "mod.manage.desc": "プロジェクト管理：ダッシュボード、タスク、マイルストーン、成果物、履歴",
      "tbar.tagline.manage": "電気プロジェクトの管理と進捗確認",
      "mg.title": "プロジェクト ダッシュボード", "mg.sub": "各プロジェクトの進捗、モデル品質、体制。",
      "mg.search": "プロジェクト、顧客、案件を検索…", "mg.st.all": "すべての状態", "mg.archived": "ごみ箱",
      "mg.showArchived": "ごみ箱を表示", "mg.none": "プロジェクトがありません。", "mg.nomatch": "該当するプロジェクトがありません。", "mg.loading": "読み込み中…",
      "mg.c.project": "プロジェクト", "mg.c.status": "状態", "mg.c.folios": "図面", "mg.c.devices": "要素", "mg.c.drc": "DRC",
      "mg.c.tasks": "タスク", "mg.c.next": "次のマイルストーン", "mg.c.dels": "成果物", "mg.c.changed": "更新",
      "mg.st.draft": "下書き", "mg.st.in_progress": "進行中", "mg.st.review": "検証中", "mg.st.delivered": "納品済み",
      "mg.back": "ダッシュボード", "mg.openDesign": "EtapX Schematic で開く",
      "mg.k.folios": "図面", "mg.k.devices": "要素", "mg.k.drc": "DRC 指摘", "mg.k.tasks": "未完了タスク",
      "mg.k.late": "うち {n} 件遅延", "mg.k.dels": "発行済み成果物", "mg.k.revs": "リビジョン", "mg.k.drcDetail": "エラー {e} 件、警告 {w} 件",
      "mg.tab.sheet": "概要", "mg.tab.tasks": "タスク", "mg.tab.miles": "マイルストーン", "mg.tab.dels": "成果物", "mg.tab.history": "履歴",
      "mg.f.status": "状態", "mg.f.client": "顧客", "mg.f.affair": "案件番号", "mg.f.manager": "プロジェクト責任者",
      "mg.f.start": "開始", "mg.f.due": "期限", "mg.f.desc": "プロジェクト概要", "mg.save": "保存", "mg.saved": "保存しました。",
      "mg.f.title": "件名", "mg.f.assignee": "担当者", "mg.f.milestone": "マイルストーン", "mg.f.state": "状態", "mg.f.type": "種類",
      "mg.f.rev": "版", "mg.f.issued": "発行日", "mg.f.tasksDone": "タスク", "mg.add": "追加", "mg.del": "削除",
      "mg.del.ask": "「{name}」を削除しますか？", "mg.nextRev": "次の版", "mg.noMilestone": "—",
      "mg.task.ph": "新しいタスク…", "mg.mile.ph": "新しいマイルストーン…", "mg.del.ph": "新しい成果物…",
      "mg.empty.tasks": "タスクはありません。", "mg.empty.miles": "マイルストーンはありません。", "mg.empty.dels": "成果物はありません。",
      "mg.ts.todo": "未着手", "mg.ts.doing": "作業中", "mg.ts.done": "完了", "mg.ms.planned": "予定", "mg.ms.reached": "達成",
      "mg.ds.todo": "未作成", "mg.ds.issued": "発行済み", "mg.ds.approved": "承認済み",
      "mg.dt.folios": "図面", "mg.dt.bom": "部品表", "mg.dt.terminals": "端子台表", "mg.dt.wiring": "配線リスト",
      "mg.dt.pdf": "PDF 出力", "mg.dt.cad": "DXF / DWG 出力", "mg.dt.project": "プロジェクトファイル", "mg.dt.other": "その他",
      "mg.h.when": "日時", "mg.h.what": "変更内容", "mg.h.changes": "変更数", "mg.h.current": "現在", "mg.h.restore": "復元",
      "mg.h.restore.ask": "{d} 時点のプロジェクトに戻しますか？新しいリビジョンが作成され、何も失われません。",
      "mg.h.import": "プロジェクトの取り込み / 作成", "mg.h.restored": "リビジョンを復元しました。", "mg.late": "遅延",
      "mg.ai.welcome.pf": "こんにちは。すべてのプロジェクト（進捗、遅延、期限、マイルストーン、種類、サブプロジェクト）を把握しています。ポートフォリオの状況、遅れているプロジェクト、今週の優先事項を尋ねてください。プロジェクトを変更する場合は、開いて変更を提案します。", "mg.ai.tip.pf": "すべてのプロジェクトの AI アシスタントを開く", "mg.ai.sug.pf.summary": "ポートフォリオを要約して", "mg.ai.sug.pf.late": "遅れているプロジェクトは？", "mg.ai.sug.pf.soon": "今後 2 週間のマイルストーンは？",
      "mg.f.version": "バージョン番号", "mg.f.version.ph": "例：V2.1、B",
      "mg.rte.b": "太字 (Ctrl+B)", "mg.rte.i": "斜体 (Ctrl+I)", "mg.rte.u": "下線 (Ctrl+U)", "mg.rte.s": "取り消し線", "mg.rte.h2": "見出し", "mg.rte.h3": "小見出し", "mg.rte.p": "段落", "mg.rte.ul": "箇条書き", "mg.rte.ol": "番号付きリスト", "mg.rte.quote": "引用", "mg.rte.link": "リンク", "mg.rte.clear": "書式をクリア", "mg.rte.undo": "元に戻す", "mg.rte.redo": "やり直し", "mg.rte.link.ask": "リンク先 (https://…, mailto:…)：", "mg.rte.link.bad": "リンクを拒否しました：https://、http://、mailto: のアドレスが必要です。",
      "mg.ai.resize": "ドラッグで幅を変更 · ダブルクリックで既定の幅",
      "mg.cols": "列", "mg.drag.tip": "ドラッグして並べ替え（同じ階層）", "mg.drag.fail": "順序を保存できませんでした。", "mg.cols.tip": "列の表示／非表示", "mg.cols.all": "すべて表示", "mg.c.type": "種類", "mg.type.design": "図面あり", "mg.type.manage": "図面なし", "mg.type.design.long": "図面あり — EtapX Schematic で開く", "mg.type.manage.long": "図面なし — EtapX Schematic なし", "mg.f.ptype": "図面", "mg.f.parent": "親プロジェクト", "mg.parent.none": "— なし（最上位プロジェクト）", "mg.tab.subs": "サブプロジェクト", "mg.subs.new": "新しいサブプロジェクト", "mg.subs.attach": "既存のプロジェクトを関連付け…", "mg.subs.attachBtn": "関連付け", "mg.subs.detach": "このプロジェクトから外す", "mg.subs.empty": "サブプロジェクトはありません。", "mg.subs.attached": "プロジェクトを関連付けました。", "mg.subs.detached": "プロジェクトを外しました。", "mg.new.title": "新規プロジェクト", "mg.new.sub": "「{t}」の新しいサブプロジェクト", "mg.new.titleLbl": "名前", "mg.new.create": "作成", "mg.new.cancel": "キャンセル", "mg.type.toManage.ask": "このプロジェクトは図面なしになります。図面は保持されますが、EtapX Schematic には表示されなくなります。続行しますか？", "mg.sum.tip": "サブプロジェクトを含む", "mg.subs.count": "サブプロジェクト {n} 件", "mg.expand": "展開", "mg.collapse": "折りたたむ",
      "mg.rename": "プロジェクト名を変更", "mg.rename.prompt": "新しいプロジェクト名：", "mg.renamed": "プロジェクト名を変更しました。", "mg.rename.empty": "名前を空にはできません。",
      "mg.attrs": "プロジェクト属性", "mg.attrs.help": "プロジェクトの自由な特性：電圧、電力、接地方式、保護等級など", "mg.attr.add": "属性を追加", "mg.attr.name": "名前", "mg.attr.value": "値", "mg.attr.unit": "単位", "mg.attrs.empty": "属性はありません。",
      "mg.ai.welcome": "こんにちは。このプロジェクトの概要、タスク、マイルストーン、成果物、バージョン、文書を把握しています。進捗や遅延を尋ねたり、仕様書から計画を作成するよう依頼したりできます（文書の「分析」ボタン）。変更は私が提案し、あなたが適用します。", "mg.ai.ph": "例：仕様書からマイルストーンとタスクを作成して",
      "mg.docs": "プロジェクト文書", "mg.docs.help": "仕様書、顧客の説明資料、見積書など。AI アシスタントが読み取り、概要・マイルストーン・タスクを作成できます。", "mg.docs.add": "文書を添付", "mg.docs.hint": "PDF、Word、Excel、テキスト、画像など。1 ファイル最大 200 MB — ここにドロップも可能。", "mg.docs.empty": "文書はありません。", "mg.docs.analyze": "分析", "mg.docs.analyze.tip": "AI アシスタントにこの文書を分析させる", "mg.docs.noAI": "アシスタントが読めない形式です（ダウンロードのみ）", "mg.docs.del.ask": "文書「{name}」を削除しますか？", "mg.docs.added": "{n} 件の文書を添付しました。", "mg.docs.deleted": "文書を削除しました。", "mg.docs.prompt": "添付の文書「{name}」を分析して要約し、プロジェクト概要、マイルストーン、タスク、成果物の補完を提案してください。", "mg.ai": "AI アシスタント", "mg.ai.tip": "このプロジェクトの AI アシスタントを開く", "mg.ai.close": "AI アシスタントを閉じる", "mg.ai.applied": "アシスタントの変更を適用しました。", "mg.ai.sug.summary": "プロジェクトの進捗を要約して", "mg.ai.sug.late": "遅れているタスクは？", "mg.ai.sug.plan": "このプロジェクトのマイルストーンとタスクを提案して", "mg.ai.sug.version": "新しいバージョンを作成すべき？",
      "mg.new": "新規プロジェクト", "mg.new.tip": "プロジェクトを作成（EtapX Schematic のウィザード）", "mg.import": "インポート", "mg.import.tip": "既存のプロジェクトをインポート (.qet)", "mg.imported": "プロジェクト「{name}」をインポートしました。", "mg.importFail": "インポートに失敗しました：無効な .qet ファイルです。", "mg.created": "プロジェクトを作成しました。", "mg.c.version": "バージョン", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "変更あり", "mg.k.version": "バージョン", "mg.k.noVersion": "なし", "mg.k.changed": "以降に図面が変更", "mg.k.upToDate": "最新", "mg.tab.versions": "バージョン", "mg.v.help": "バージョンは図面の現在の状態（モデルのリビジョン）を固定します。後でエクスポート、印刷、復元、新規プロジェクトへのコピーができます。", "mg.v.label": "バージョン", "mg.v.labelPh": "例：A、V1.0", "mg.v.titlePh": "目的（例：承認用に発行）", "mg.v.author": "作成者", "mg.v.create": "バージョンを作成", "mg.v.date": "固定日時", "mg.v.content": "内容", "mg.v.contentVal": "図面 {f} 枚、要素 {d} 個", "mg.v.subject": "目的", "mg.vs.draft": "下書き", "mg.vs.issued": "発行済み", "mg.vs.approved": "承認済み", "mg.vs.obsolete": "廃止", "mg.v.export": ".qet", "mg.v.export.tip": "このバージョン時点のプロジェクトをダウンロード", "mg.v.print": "PDF", "mg.v.print.tip": "このバージョンを印刷 / PDF", "mg.v.restore": "復元", "mg.v.restore.ask": "バージョン {v} に戻しますか？新しいリビジョンが作成され、何も失われません。", "mg.v.restored": "バージョン {v} を復元しました。", "mg.v.copy": "プロジェクトとしてコピー", "mg.v.copied": "バージョン {v} からプロジェクト「{t}」を作成しました。", "mg.v.current": "現在の状態", "mg.v.empty": "バージョンはありません。", "mg.v.changed": "バージョン {v} 以降に図面が変更されています。", "mg.v.created": "バージョン {v} を作成しました。", "mg.p.props": "プロジェクトのプロパティ", "mg.p.title": "プロジェクト名", "mg.p.vars": "プロジェクト変数（名前=値、1 行に 1 つ）— %{名前} で使用可能", "mg.p.save": "プロパティを保存", "mg.p.saved": "プロジェクトのプロパティを保存しました。", "mg.p.nochange": "変更はありません。", "mg.p.clean": "プロジェクトを整理", "mg.p.clean.tip": "使われなくなったシンボルをプロジェクトのコレクションから削除", "mg.p.cleaned": "プロジェクトを整理しました。", "mg.p.actions": "プロジェクトの操作", "mg.p.export": "エクスポート", "mg.p.print": "印刷 / PDF", "mg.p.archive": "ごみ箱に移動", "mg.p.archive.ask": "プロジェクト「{t}」をごみ箱に移動しますか？", "mg.p.archived": "プロジェクトをごみ箱に移動しました。", "mg.p.restore": "プロジェクトを復元", "mg.p.restored": "プロジェクトを復元しました。", "mg.p.purge": "完全に削除", "mg.p.purge.ask": "「{t}」を完全に削除しますか？元に戻せません。", "mg.del.subs.ask": "プロジェクト「{t}」とそのサブプロジェクト {n} 件を削除しますか？ごみ箱に移動し、復元できます。", "mg.purge.subs.ask": "「{t}」とそのサブプロジェクト {n} 件を完全に削除しますか？元に戻せません。", "mg.p.purged": "プロジェクトを完全に削除しました。", "mg.emptyBin": "ごみ箱を空にする", "mg.emptyBin.ask": "ごみ箱の {n} 件のプロジェクトを完全に削除しますか？", "mg.emptyBin.done": "{n} 件のプロジェクトを削除しました。",
      "mg.f.category": "プロジェクトの種類", "mg.cat.ph": "種類を選択または入力…", "mg.cat.add": "種類「{t}」を追加", "mg.cat.management": "マネジメント", "mg.cat.engineering": "システムエンジニアリング", "mg.cat.installation": "設備エンジニアリング", "mg.cat.manufacturing": "製造", "mg.cat.governance": "ガバナンスと調整", "mg.cat.procurement": "コスト管理と調達", "mg.cat.commissioning": "試験と試運転",
    },
    zh: {
      "mod.manage.desc": "项目管理：看板、任务、里程碑、交付物、历史",
      "tbar.tagline.manage": "电气项目的管理与跟踪",
      "mg.title": "项目看板", "mg.sub": "各项目的进度、模型质量与组织安排。",
      "mg.search": "搜索项目、客户、合同号…", "mg.st.all": "全部状态", "mg.archived": "回收站",
      "mg.showArchived": "显示回收站", "mg.none": "没有项目。", "mg.nomatch": "没有匹配的项目。", "mg.loading": "正在加载…",
      "mg.c.project": "项目", "mg.c.status": "状态", "mg.c.folios": "图纸", "mg.c.devices": "元件", "mg.c.drc": "DRC",
      "mg.c.tasks": "任务", "mg.c.next": "下一个里程碑", "mg.c.dels": "交付物", "mg.c.changed": "修改时间",
      "mg.st.draft": "草稿", "mg.st.in_progress": "进行中", "mg.st.review": "审核中", "mg.st.delivered": "已交付",
      "mg.back": "看板", "mg.openDesign": "在 EtapX Schematic 中打开",
      "mg.k.folios": "图纸", "mg.k.devices": "元件", "mg.k.drc": "DRC 问题", "mg.k.tasks": "未完成任务",
      "mg.k.late": "其中 {n} 项逾期", "mg.k.dels": "已发布交付物", "mg.k.revs": "版本", "mg.k.drcDetail": "{e} 个错误，{w} 个警告",
      "mg.tab.sheet": "概况", "mg.tab.tasks": "任务", "mg.tab.miles": "里程碑", "mg.tab.dels": "交付物", "mg.tab.history": "历史",
      "mg.f.status": "状态", "mg.f.client": "客户", "mg.f.affair": "合同号", "mg.f.manager": "项目经理",
      "mg.f.start": "开始", "mg.f.due": "截止", "mg.f.desc": "项目概述", "mg.save": "保存", "mg.saved": "已保存。",
      "mg.f.title": "名称", "mg.f.assignee": "负责人", "mg.f.milestone": "里程碑", "mg.f.state": "状态", "mg.f.type": "类型",
      "mg.f.rev": "版次", "mg.f.issued": "发布日期", "mg.f.tasksDone": "任务", "mg.add": "添加", "mg.del": "删除",
      "mg.del.ask": "删除“{name}”？", "mg.nextRev": "下一版次", "mg.noMilestone": "—",
      "mg.task.ph": "新任务…", "mg.mile.ph": "新里程碑…", "mg.del.ph": "新交付物…",
      "mg.empty.tasks": "没有任务。", "mg.empty.miles": "没有里程碑。", "mg.empty.dels": "没有交付物。",
      "mg.ts.todo": "待办", "mg.ts.doing": "进行中", "mg.ts.done": "已完成", "mg.ms.planned": "计划中", "mg.ms.reached": "已达成",
      "mg.ds.todo": "待制作", "mg.ds.issued": "已发布", "mg.ds.approved": "已批准",
      "mg.dt.folios": "图纸", "mg.dt.bom": "物料清单", "mg.dt.terminals": "端子表", "mg.dt.wiring": "接线表",
      "mg.dt.pdf": "PDF 导出", "mg.dt.cad": "DXF / DWG 导出", "mg.dt.project": "项目文件", "mg.dt.other": "其他",
      "mg.h.when": "日期", "mg.h.what": "修改", "mg.h.changes": "改动数", "mg.h.current": "当前", "mg.h.restore": "恢复",
      "mg.h.restore.ask": "恢复到 {d} 时的项目状态？将创建一个新版本，不会丢失任何内容。",
      "mg.h.import": "项目导入 / 创建", "mg.h.restored": "已恢复该版本。", "mg.late": "逾期",
      "mg.ai.welcome.pf": "你好！我能看到你的所有项目：进度、延误、截止日期、里程碑、类型和子项目。可以问我项目组合的状态、延误的项目或本周的优先事项。要修改某个项目，我会打开它并提出修改建议。", "mg.ai.tip.pf": "为所有项目打开 AI 助手", "mg.ai.sug.pf.summary": "总结项目组合", "mg.ai.sug.pf.late": "哪些项目延误了？", "mg.ai.sug.pf.soon": "未来两周有哪些里程碑？",
      "mg.f.version": "版本号", "mg.f.version.ph": "例如 V2.1、B",
      "mg.rte.b": "粗体 (Ctrl+B)", "mg.rte.i": "斜体 (Ctrl+I)", "mg.rte.u": "下划线 (Ctrl+U)", "mg.rte.s": "删除线", "mg.rte.h2": "标题", "mg.rte.h3": "副标题", "mg.rte.p": "段落", "mg.rte.ul": "项目符号列表", "mg.rte.ol": "编号列表", "mg.rte.quote": "引用", "mg.rte.link": "链接", "mg.rte.clear": "清除格式", "mg.rte.undo": "撤销", "mg.rte.redo": "重做", "mg.rte.link.ask": "链接地址 (https://…, mailto:…)：", "mg.rte.link.bad": "已拒绝链接：需要 https://、http:// 或 mailto: 地址。",
      "mg.ai.resize": "拖动调整宽度 · 双击恢复默认宽度",
      "mg.cols": "列", "mg.drag.tip": "拖动以重新排序（同一层级）", "mg.drag.fail": "无法保存顺序。", "mg.cols.tip": "显示／隐藏列", "mg.cols.all": "全部显示", "mg.c.type": "类型", "mg.type.design": "含图纸", "mg.type.manage": "无图纸", "mg.type.design.long": "含图纸 — 在 EtapX Schematic 中打开", "mg.type.manage.long": "无图纸 — 不使用 EtapX Schematic", "mg.f.ptype": "图纸", "mg.f.parent": "父项目", "mg.parent.none": "— 无（顶层项目）", "mg.tab.subs": "子项目", "mg.subs.new": "新建子项目", "mg.subs.attach": "关联现有项目…", "mg.subs.attachBtn": "关联", "mg.subs.detach": "从此项目移除", "mg.subs.empty": "没有子项目。", "mg.subs.attached": "已关联项目。", "mg.subs.detached": "已移除项目。", "mg.new.title": "新建项目", "mg.new.sub": "“{t}”的新子项目", "mg.new.titleLbl": "名称", "mg.new.create": "创建", "mg.new.cancel": "取消", "mg.type.toManage.ask": "此项目将变为无图纸项目：图纸会保留，但不再显示在 EtapX Schematic 中。是否继续？", "mg.sum.tip": "包括子项目", "mg.subs.count": "{n} 个子项目", "mg.expand": "展开", "mg.collapse": "折叠",
      "mg.rename": "重命名项目", "mg.rename.prompt": "新的项目名称：", "mg.renamed": "项目已重命名。", "mg.rename.empty": "名称不能为空。",
      "mg.attrs": "项目属性", "mg.attrs.help": "项目的自定义特性：电压、功率、接地系统、防护等级等", "mg.attr.add": "添加属性", "mg.attr.name": "名称", "mg.attr.value": "值", "mg.attr.unit": "单位", "mg.attrs.empty": "没有属性。",
      "mg.ai.welcome": "你好！我了解此项目的概况、任务、里程碑、交付物、版本和文档。可以询问进度、逾期事项，或让我根据技术规范制定计划（文档上的“分析”按钮）。我提出修改，由您应用。", "mg.ai.ph": "例如：根据技术规范制定里程碑和任务",
      "mg.docs": "项目文档", "mg.docs.help": "技术规范、客户说明、报价等。AI 助手可以读取它们，并据此填写概况、里程碑和任务。", "mg.docs.add": "附加文档", "mg.docs.hint": "PDF、Word、Excel、文本、图片等，每个文件最大 200 MB — 也可拖放到此处。", "mg.docs.empty": "没有文档。", "mg.docs.analyze": "分析", "mg.docs.analyze.tip": "让 AI 助手分析此文档", "mg.docs.noAI": "助手无法读取此格式（仅可下载）", "mg.docs.del.ask": "删除文档“{name}”？", "mg.docs.added": "已附加 {n} 个文档。", "mg.docs.deleted": "文档已删除。", "mg.docs.prompt": "分析附加的文档“{name}”：先总结，再建议补充项目概况、里程碑、任务和交付物。", "mg.ai": "AI 助手", "mg.ai.tip": "为此项目打开 AI 助手", "mg.ai.close": "关闭 AI 助手", "mg.ai.applied": "已应用助手的修改。", "mg.ai.sug.summary": "总结项目进度", "mg.ai.sug.late": "哪些任务逾期了？", "mg.ai.sug.plan": "为此项目建议里程碑和任务", "mg.ai.sug.version": "是否需要创建新版本？",
      "mg.new": "新建项目", "mg.new.tip": "创建项目（EtapX Schematic 向导）", "mg.import": "导入", "mg.import.tip": "导入现有项目 (.qet)", "mg.imported": "已导入项目“{name}”。", "mg.importFail": "导入失败：无效的 .qet 文件。", "mg.created": "已创建项目。", "mg.c.version": "版本", "mg.c.open": "", "mg.openShort": "Design", "mg.v.changedShort": "已修改", "mg.k.version": "版本", "mg.k.noVersion": "无", "mg.k.changed": "此后图纸已修改", "mg.k.upToDate": "最新", "mg.tab.versions": "版本", "mg.v.help": "版本会冻结图纸的当前状态（模型修订）：之后可导出、打印、恢复或复制为新项目。", "mg.v.label": "版本", "mg.v.labelPh": "例如 A、V1.0", "mg.v.titlePh": "用途（例如 提交审批）", "mg.v.author": "作者", "mg.v.create": "创建版本", "mg.v.date": "冻结时间", "mg.v.content": "内容", "mg.v.contentVal": "{f} 张图纸，{d} 个元件", "mg.v.subject": "用途", "mg.vs.draft": "草稿", "mg.vs.issued": "已发布", "mg.vs.approved": "已批准", "mg.vs.obsolete": "已作废", "mg.v.export": ".qet", "mg.v.export.tip": "下载此版本时的项目", "mg.v.print": "PDF", "mg.v.print.tip": "打印 / 导出此版本的 PDF", "mg.v.restore": "恢复", "mg.v.restore.ask": "恢复到版本 {v}？将创建一个新修订，不会丢失任何内容。", "mg.v.restored": "已恢复版本 {v}。", "mg.v.copy": "复制为项目", "mg.v.copied": "已从版本 {v} 创建项目“{t}”。", "mg.v.current": "当前状态", "mg.v.empty": "没有版本。", "mg.v.changed": "自版本 {v} 以来图纸已修改。", "mg.v.created": "已创建版本 {v}。", "mg.p.props": "项目属性", "mg.p.title": "项目名称", "mg.p.vars": "项目变量（名称=值，每行一个）— 可用作 %{名称}", "mg.p.save": "保存属性", "mg.p.saved": "项目属性已保存。", "mg.p.nochange": "没有修改。", "mg.p.clean": "清理项目", "mg.p.clean.tip": "从项目集合中移除不再使用的符号", "mg.p.cleaned": "项目已清理。", "mg.p.actions": "项目操作", "mg.p.export": "导出", "mg.p.print": "打印 / PDF", "mg.p.archive": "移到回收站", "mg.p.archive.ask": "将项目“{t}”移到回收站？", "mg.p.archived": "项目已移到回收站。", "mg.p.restore": "恢复项目", "mg.p.restored": "项目已恢复。", "mg.p.purge": "永久删除", "mg.p.purge.ask": "永久删除“{t}”？此操作无法撤销。", "mg.del.subs.ask": "删除项目“{t}”及其 {n} 个子项目？它们将移到回收站，可以恢复。", "mg.purge.subs.ask": "永久删除“{t}”及其 {n} 个子项目？此操作无法撤销。", "mg.p.purged": "项目已永久删除。", "mg.emptyBin": "清空回收站", "mg.emptyBin.ask": "永久删除回收站中的 {n} 个项目？", "mg.emptyBin.done": "已删除 {n} 个项目。",
      "mg.f.category": "项目类型", "mg.cat.ph": "选择或输入类型…", "mg.cat.add": "添加类型“{t}”", "mg.cat.management": "管理", "mg.cat.engineering": "系统工程", "mg.cat.installation": "安装工程", "mg.cat.manufacturing": "制造", "mg.cat.governance": "治理与协调", "mg.cat.procurement": "成本管理与采购", "mg.cat.commissioning": "测试与调试",
    },
  };
  if (typeof I18N !== "undefined") {
    for (const [lang, keys] of Object.entries(TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
    const TPL_TXT = {
      fr: { "mg.tpl": "Modèles", "mg.tpl.tip": "Modèles de structure de projet : créer un projet à partir d'un modèle, modifier, supprimer",
        "mg.tpl.title": "Modèles de structure de projet", "mg.tpl.help": "Un modèle reprend un projet, ses sous-projets à tous les niveaux et, au choix, leurs jalons, tâches et livrables (les dates deviennent des décalages en jours depuis le début du projet). Client, affaire, statuts, versions et documents ne sont pas repris.",
        "mg.tpl.none": "Aucun modèle. Ouvrez un projet et cliquez « Enregistrer comme modèle ».", "mg.tpl.counts": "{p} projet(s) · {m} jalon(s) · {t} tâche(s) · {d} livrable(s)",
        "mg.tpl.use": "Créer un projet", "mg.tpl.edit": "Modifier", "mg.tpl.del": "Supprimer", "mg.tpl.del.ask": "Supprimer le modèle « {n} » ? Les projets déjà créés ne changent pas.",
        "mg.tpl.deleted": "Modèle supprimé.", "mg.tpl.save": "Enregistrer comme modèle", "mg.tpl.save.tip": "Enregistrer la structure de ce projet (sous-projets, jalons, tâches, livrables) comme modèle réutilisable",
        "mg.tpl.name": "Nom du modèle", "mg.tpl.desc": "Description", "mg.tpl.items": "Inclure les jalons, tâches et livrables", "mg.tpl.saved": "Modèle « {n} » enregistré.",
        "mg.tpl.close": "Fermer", "mg.tpl.cancel": "Annuler", "mg.tpl.ok": "Enregistrer", "mg.tpl.new.title": "Nouveau projet depuis « {n} »",
        "mg.tpl.new.name": "Titre du projet", "mg.tpl.new.start": "Date de début (les dates du modèle en partent)", "mg.tpl.new.create": "Créer",
        "mg.tpl.created": "Projet « {t} » créé ({n} projet(s)).", "mg.tpl.edit.title": "Modifier le modèle", "mg.tpl.struct": "Structure",
        "mg.tpl.addSub": "+ Sous-projet", "mg.tpl.addItem": "+ Jalon / tâche / livrable", "mg.tpl.rmNode": "Retirer ce sous-projet (et les siens)",
        "mg.tpl.rmItem": "Retirer", "mg.tpl.offset": "J+", "mg.tpl.offset.tip": "Échéance : nombre de jours après le début du projet",
        "mg.tpl.k.milestone": "Jalon", "mg.tpl.k.task": "Tâche", "mg.tpl.k.deliverable": "Livrable", "mg.tpl.updated": "Modèle enregistré.",
        "mg.tpl.pick": "Modèle de structure", "mg.tpl.pick.none": "Aucun (projet vide)", "mg.tpl.newSub": "Nouveau sous-projet", "mg.tpl.newItem": "Nouvel élément" },
      en: { "mg.tpl": "Templates", "mg.tpl.tip": "Project structure templates: create a project from a template, edit, delete",
        "mg.tpl.title": "Project structure templates", "mg.tpl.help": "A template keeps a project, its sub-projects at every level and, optionally, their milestones, tasks and deliverables (dates become offsets in days from the project start). Client, affair, statuses, versions and documents are not kept.",
        "mg.tpl.none": "No template. Open a project and click “Save as template”.", "mg.tpl.counts": "{p} project(s) · {m} milestone(s) · {t} task(s) · {d} deliverable(s)",
        "mg.tpl.use": "Create a project", "mg.tpl.edit": "Edit", "mg.tpl.del": "Delete", "mg.tpl.del.ask": "Delete template “{n}”? Projects already created do not change.",
        "mg.tpl.deleted": "Template deleted.", "mg.tpl.save": "Save as template", "mg.tpl.save.tip": "Save this project's structure (sub-projects, milestones, tasks, deliverables) as a reusable template",
        "mg.tpl.name": "Template name", "mg.tpl.desc": "Description", "mg.tpl.items": "Include milestones, tasks and deliverables", "mg.tpl.saved": "Template “{n}” saved.",
        "mg.tpl.close": "Close", "mg.tpl.cancel": "Cancel", "mg.tpl.ok": "Save", "mg.tpl.new.title": "New project from “{n}”",
        "mg.tpl.new.name": "Project title", "mg.tpl.new.start": "Start date (the template's dates start from it)", "mg.tpl.new.create": "Create",
        "mg.tpl.created": "Project “{t}” created ({n} project(s)).", "mg.tpl.edit.title": "Edit template", "mg.tpl.struct": "Structure",
        "mg.tpl.addSub": "+ Sub-project", "mg.tpl.addItem": "+ Milestone / task / deliverable", "mg.tpl.rmNode": "Remove this sub-project (and its own)",
        "mg.tpl.rmItem": "Remove", "mg.tpl.offset": "D+", "mg.tpl.offset.tip": "Due: number of days after the project start",
        "mg.tpl.k.milestone": "Milestone", "mg.tpl.k.task": "Task", "mg.tpl.k.deliverable": "Deliverable", "mg.tpl.updated": "Template saved.",
        "mg.tpl.pick": "Structure template", "mg.tpl.pick.none": "None (empty project)", "mg.tpl.newSub": "New sub-project", "mg.tpl.newItem": "New item" },
    };
    for (const [lang, keys] of Object.entries(TPL_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
    // customer environment of a project (EtapX Admin, routes /admin/projects/{id})
    const ENV_TXT = {
      fr: { "mg.f.env": "Environnement client", "mg.env.none": "— Aucun", "mg.env.loading": "Chargement…", "mg.env.archived": "(archivé)", "mg.env.suspended": "(suspendu)",
        "mg.env.subs": "Appliquer aussi à ses {n} sous-projet(s), à tous les niveaux", "mg.env.subs.diff": "{n} sous-projet(s) dans un autre environnement",
        "mg.env.saved": "Environnement enregistré ({n} projet(s)).", "mg.env.tip": "Les réglages de l'environnement (langue, unités, normes…) s'appliquent au projet. Les environnements se créent dans EtapX Admin." },
      en: { "mg.f.env": "Customer environment", "mg.env.none": "— None", "mg.env.loading": "Loading…", "mg.env.archived": "(archived)", "mg.env.suspended": "(suspended)",
        "mg.env.subs": "Also apply to its {n} sub-project(s), at every level", "mg.env.subs.diff": "{n} sub-project(s) in another environment",
        "mg.env.saved": "Environment saved ({n} project(s)).", "mg.env.tip": "The environment's settings (language, units, standards…) apply to the project. Environments are created in EtapX Admin." },
      de: { "mg.f.env": "Kundenumgebung", "mg.env.none": "— Keine", "mg.env.loading": "Laden…", "mg.env.archived": "(archiviert)", "mg.env.suspended": "(gesperrt)",
        "mg.env.subs": "Auch auf seine {n} Unterprojekt(e) anwenden, auf allen Ebenen", "mg.env.subs.diff": "{n} Unterprojekt(e) in einer anderen Umgebung",
        "mg.env.saved": "Umgebung gespeichert ({n} Projekt(e)).", "mg.env.tip": "Die Einstellungen der Umgebung (Sprache, Einheiten, Normen…) gelten für das Projekt. Umgebungen werden in EtapX Admin angelegt." },
      es: { "mg.f.env": "Entorno del cliente", "mg.env.none": "— Ninguno", "mg.env.loading": "Cargando…", "mg.env.archived": "(archivado)", "mg.env.suspended": "(suspendido)",
        "mg.env.subs": "Aplicar también a sus {n} subproyecto(s), en todos los niveles", "mg.env.subs.diff": "{n} subproyecto(s) en otro entorno",
        "mg.env.saved": "Entorno guardado ({n} proyecto(s)).", "mg.env.tip": "Los ajustes del entorno (idioma, unidades, normas…) se aplican al proyecto. Los entornos se crean en EtapX Admin." },
      it: { "mg.f.env": "Ambiente cliente", "mg.env.none": "— Nessuno", "mg.env.loading": "Caricamento…", "mg.env.archived": "(archiviato)", "mg.env.suspended": "(sospeso)",
        "mg.env.subs": "Applica anche ai suoi {n} sottoprogetto/i, a tutti i livelli", "mg.env.subs.diff": "{n} sottoprogetto/i in un altro ambiente",
        "mg.env.saved": "Ambiente salvato ({n} progetto/i).", "mg.env.tip": "Le impostazioni dell'ambiente (lingua, unità, norme…) si applicano al progetto. Gli ambienti si creano in EtapX Admin." },
      ja: { "mg.f.env": "顧客環境", "mg.env.none": "— なし", "mg.env.loading": "読み込み中…", "mg.env.archived": "（アーカイブ済み）", "mg.env.suspended": "（停止中）",
        "mg.env.subs": "{n} 件のサブプロジェクト（全階層）にも適用", "mg.env.subs.diff": "{n} 件のサブプロジェクトが別の環境にあります",
        "mg.env.saved": "環境を保存しました（{n} 件）。", "mg.env.tip": "環境の設定（言語、単位、規格…）がプロジェクトに適用されます。環境は EtapX Admin で作成します。" },
      zh: { "mg.f.env": "客户环境", "mg.env.none": "— 无", "mg.env.loading": "加载中…", "mg.env.archived": "（已归档）", "mg.env.suspended": "（已暂停）",
        "mg.env.subs": "同时应用于其 {n} 个子项目（所有层级）", "mg.env.subs.diff": "{n} 个子项目位于其他环境",
        "mg.env.saved": "环境已保存（{n} 个项目）。", "mg.env.tip": "环境的设置（语言、单位、标准…）适用于该项目。环境在 EtapX Admin 中创建。" },
    };
    for (const [lang, keys] of Object.entries(ENV_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
    // the Environment column of the project list
    const ENV_COL = { fr: "Environnement", en: "Environment", de: "Umgebung", es: "Entorno", it: "Ambiente", ja: "環境", zh: "环境" };
    for (const [lang, txt] of Object.entries(ENV_COL)) if (I18N[lang]) I18N[lang]["mg.c.env"] = txt;
    // projects shared with me by another organisation: listed with mine, marked with that organisation
    const SHR_TXT = {
      fr: { "mg.sh.tip": "Partagé avec vous par {org} — rôle : {role}{by}", "mg.sh.by": " (par {who})", "mg.sh.origin": "Origine", "mg.sh.mine": "Mes projets",
        "mg.sh.shared": "Partagés avec moi", "mg.sh.banner": "Projet de {org}, partagé avec vous — rôle : {role}. Ce que vous pouvez y faire dépend de ce rôle.",
        "mg.sh.r.viewer": "lecteur", "mg.sh.r.commenter": "commentateur", "mg.sh.r.contributor": "contributeur", "mg.sh.r.editor": "éditeur" },
      en: { "mg.sh.tip": "Shared with you by {org} — role: {role}{by}", "mg.sh.by": " (by {who})", "mg.sh.origin": "Origin", "mg.sh.mine": "My projects",
        "mg.sh.shared": "Shared with me", "mg.sh.banner": "Project of {org}, shared with you — role: {role}. What you can do in it depends on that role.",
        "mg.sh.r.viewer": "viewer", "mg.sh.r.commenter": "commenter", "mg.sh.r.contributor": "contributor", "mg.sh.r.editor": "editor" },
      de: { "mg.sh.tip": "Von {org} mit Ihnen geteilt — Rolle: {role}{by}", "mg.sh.by": " (von {who})", "mg.sh.origin": "Herkunft", "mg.sh.mine": "Meine Projekte",
        "mg.sh.shared": "Mit mir geteilt", "mg.sh.banner": "Projekt von {org}, mit Ihnen geteilt — Rolle: {role}. Was Sie darin tun können, hängt von dieser Rolle ab.",
        "mg.sh.r.viewer": "Leser", "mg.sh.r.commenter": "Kommentator", "mg.sh.r.contributor": "Mitwirkender", "mg.sh.r.editor": "Bearbeiter" },
      es: { "mg.sh.tip": "Compartido con usted por {org} — rol: {role}{by}", "mg.sh.by": " (por {who})", "mg.sh.origin": "Origen", "mg.sh.mine": "Mis proyectos",
        "mg.sh.shared": "Compartidos conmigo", "mg.sh.banner": "Proyecto de {org}, compartido con usted — rol: {role}. Lo que puede hacer en él depende de ese rol.",
        "mg.sh.r.viewer": "lector", "mg.sh.r.commenter": "comentarista", "mg.sh.r.contributor": "colaborador", "mg.sh.r.editor": "editor" },
      it: { "mg.sh.tip": "Condiviso con te da {org} — ruolo: {role}{by}", "mg.sh.by": " (da {who})", "mg.sh.origin": "Origine", "mg.sh.mine": "I miei progetti",
        "mg.sh.shared": "Condivisi con me", "mg.sh.banner": "Progetto di {org}, condiviso con te — ruolo: {role}. Ciò che puoi fare dipende da questo ruolo.",
        "mg.sh.r.viewer": "lettore", "mg.sh.r.commenter": "commentatore", "mg.sh.r.contributor": "collaboratore", "mg.sh.r.editor": "editor" },
      ja: { "mg.sh.tip": "{org} から共有 — 役割: {role}{by}", "mg.sh.by": "（{who}）", "mg.sh.origin": "出所", "mg.sh.mine": "自分のプロジェクト",
        "mg.sh.shared": "共有されたプロジェクト", "mg.sh.banner": "{org} のプロジェクト（共有）— 役割: {role}。できる操作はこの役割によります。",
        "mg.sh.r.viewer": "閲覧者", "mg.sh.r.commenter": "コメント者", "mg.sh.r.contributor": "貢献者", "mg.sh.r.editor": "編集者" },
      zh: { "mg.sh.tip": "由 {org} 与您共享 — 角色：{role}{by}", "mg.sh.by": "（{who}）", "mg.sh.origin": "来源", "mg.sh.mine": "我的项目",
        "mg.sh.shared": "与我共享", "mg.sh.banner": "{org} 的项目，已与您共享 — 角色：{role}。您可执行的操作取决于该角色。",
        "mg.sh.r.viewer": "查看者", "mg.sh.r.commenter": "评论者", "mg.sh.r.contributor": "贡献者", "mg.sh.r.editor": "编辑者" },
    };
    for (const [lang, keys] of Object.entries(SHR_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
    // a project of mine: the organisations and people it is shared with
    const SO_TXT = {"fr": {"mg.so.title": "Partagé avec", "mg.so.manage": "Gérer", "mg.so.ext": "Sans organisation", "mg.so.via": "via « {p} »", "mg.so.until": "jusqu'au {d}", "mg.so.pending": "invitation en attente", "mg.so.expired": "expiré", "mg.so.tip": "Partagé avec {n} personne(s){orgs}", "mg.so.people": "{n} pers.", "mg.so.count": "{n} personne(s) · {o} organisation(s)"}, "en": {"mg.so.title": "Shared with", "mg.so.manage": "Manage", "mg.so.ext": "No organisation", "mg.so.via": "via “{p}”", "mg.so.until": "until {d}", "mg.so.pending": "invitation pending", "mg.so.expired": "expired", "mg.so.tip": "Shared with {n} person(s){orgs}", "mg.so.people": "{n} pers.", "mg.so.count": "{n} person(s) · {o} organisation(s)"}, "de": {"mg.so.title": "Geteilt mit", "mg.so.manage": "Verwalten", "mg.so.ext": "Ohne Organisation", "mg.so.via": "über „{p}“", "mg.so.until": "bis {d}", "mg.so.pending": "Einladung ausstehend", "mg.so.expired": "abgelaufen", "mg.so.tip": "Geteilt mit {n} Person(en){orgs}", "mg.so.people": "{n} Pers.", "mg.so.count": "{n} Person(en) · {o} Organisation(en)"}, "es": {"mg.so.title": "Compartido con", "mg.so.manage": "Gestionar", "mg.so.ext": "Sin organización", "mg.so.via": "vía «{p}»", "mg.so.until": "hasta el {d}", "mg.so.pending": "invitación pendiente", "mg.so.expired": "caducado", "mg.so.tip": "Compartido con {n} persona(s){orgs}", "mg.so.people": "{n} pers.", "mg.so.count": "{n} persona(s) · {o} organización(es)"}, "it": {"mg.so.title": "Condiviso con", "mg.so.manage": "Gestisci", "mg.so.ext": "Senza organizzazione", "mg.so.via": "tramite «{p}»", "mg.so.until": "fino al {d}", "mg.so.pending": "invito in attesa", "mg.so.expired": "scaduto", "mg.so.tip": "Condiviso con {n} persona/e{orgs}", "mg.so.people": "{n} pers.", "mg.so.count": "{n} persona/e · {o} organizzazione/i"}, "ja": {"mg.so.title": "共有先", "mg.so.manage": "管理", "mg.so.ext": "組織なし", "mg.so.via": "「{p}」経由", "mg.so.until": "{d} まで", "mg.so.pending": "招待保留中", "mg.so.expired": "期限切れ", "mg.so.tip": "{n} 人と共有{orgs}", "mg.so.people": "{n} 人", "mg.so.count": "{n} 人 · {o} 組織"}, "zh": {"mg.so.title": "共享对象", "mg.so.manage": "管理", "mg.so.ext": "无组织", "mg.so.via": "通过“{p}”", "mg.so.until": "截至 {d}", "mg.so.pending": "邀请待接受", "mg.so.expired": "已过期", "mg.so.tip": "已与 {n} 人共享{orgs}", "mg.so.people": "{n} 人", "mg.so.count": "{n} 人 · {o} 个组织"}};
    for (const [lang, keys] of Object.entries(SO_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
    const INSP_TXT = {"fr": {"mg.insp.empty": "Survolez un projet pour voir ses propriétés.", "mg.insp.open": "Ouvrir la fiche du projet"}, "en": {"mg.insp.empty": "Hover a project to see its properties.", "mg.insp.open": "Open the project sheet"}, "de": {"mg.insp.empty": "Zeigen Sie auf ein Projekt, um seine Eigenschaften zu sehen.", "mg.insp.open": "Projektblatt öffnen"}, "es": {"mg.insp.empty": "Pase el ratón sobre un proyecto para ver sus propiedades.", "mg.insp.open": "Abrir la ficha del proyecto"}, "it": {"mg.insp.empty": "Passa il mouse su un progetto per vederne le proprietà.", "mg.insp.open": "Apri la scheda del progetto"}, "ja": {"mg.insp.empty": "プロジェクトにマウスを合わせるとプロパティが表示されます。", "mg.insp.open": "プロジェクトシートを開く"}, "zh": {"mg.insp.empty": "将鼠标悬停在项目上以查看其属性。", "mg.insp.open": "打开项目表"}};
    for (const [lang, keys] of Object.entries(INSP_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
    const FOLD_TXT = {
      fr: { "mg.fold.all": "Tout replier", "mg.unfold.all": "Tout déplier", "mg.fold.all.tip": "Replier tous les projets (n'afficher que les projets racines)",
        "mg.unfold.all.tip": "Déplier tous les projets et sous-projets", "mg.fold.branch": "Clic : replier / déplier · Alt+clic : toute la branche · ← / → au clavier" },
      en: { "mg.fold.all": "Collapse all", "mg.unfold.all": "Expand all", "mg.fold.all.tip": "Collapse every project (show the root projects only)",
        "mg.unfold.all.tip": "Expand every project and sub-project", "mg.fold.branch": "Click: collapse / expand · Alt+click: the whole branch · ← / → on the keyboard" },
    };
    FOLD_TXT.fr["mg.drag.tip"] = "Glisser sur la moitié haute / basse d'une ligne : placer avant / après ; sur le nom d'un projet : en faire un sous-projet";
    FOLD_TXT.en["mg.drag.tip"] = "Drag onto the upper / lower half of a row: place before / after it; onto a project's name: make it a sub-project";
    FOLD_TXT.fr["mg.drop.into"] = "sous-projet"; FOLD_TXT.en["mg.drop.into"] = "sub-project";
    Object.assign(FOLD_TXT.fr, { "mg.f.code": "Code", "mg.f.code.ph": "ex. DC-001 (unique)" });
    FOLD_TXT.fr["mg.f.ptype"] = "Type de données"; FOLD_TXT.en["mg.f.ptype"] = "Data Type";
    if (!I18N.fr["mg.openDesign"]) FOLD_TXT.fr["mg.openDesign"] = "Ouvrir dans EtapX Schematic";
    FOLD_TXT.fr["mg.col.resize"] = "Glisser pour redimensionner la colonne · double-clic : largeur automatique";
    FOLD_TXT.en["mg.col.resize"] = "Drag to resize the column · double-click: automatic width";
    for (const lang of ["de", "es", "it", "ja", "zh"]) if (I18N[lang]) delete I18N[lang]["mg.f.ptype"];  // -> "Data Type"
    Object.assign(FOLD_TXT.fr, { "mg.twin": "Maquette numérique", "mg.twin.long": "Maquette numérique — s'ouvre dans EtapX 3DInsight",
      "mg.twin.no": "Non", "mg.twin.yes": "Oui — s'ouvre dans EtapX 3DInsight", "mg.twin.open": "Ouvrir dans EtapX 3DInsight" });
    Object.assign(FOLD_TXT.en, { "mg.twin": "Digital twin", "mg.twin.long": "Digital twin — opens in EtapX 3DInsight",
      "mg.twin.no": "No", "mg.twin.yes": "Yes — opens in EtapX 3DInsight", "mg.twin.open": "Open in EtapX 3DInsight" });
    Object.assign(FOLD_TXT.fr, { "mg.tpl.exists": "Un modèle « {n} » existe déjà : il sera remplacé par la structure de ce projet.",
      "mg.tpl.replace": "Remplacer le modèle", "mg.tpl.replace.ask": "Le modèle « {n} » existe déjà. Le remplacer par la structure de ce projet ? Les projets déjà créés avec ce modèle ne changent pas.",
      "mg.tpl.replaced": "Modèle « {n} » remplacé." });
    Object.assign(FOLD_TXT.en, { "mg.tpl.exists": "A template “{n}” already exists: it will be replaced by this project's structure.",
      "mg.tpl.replace": "Replace template", "mg.tpl.replace.ask": "Template “{n}” already exists. Replace it with this project's structure? Projects already created from it do not change.",
      "mg.tpl.replaced": "Template “{n}” replaced." });
    Object.assign(FOLD_TXT.en, { "mg.f.code": "Code", "mg.f.code.ph": "e.g. DC-001 (unique)" });
    Object.assign(FOLD_TXT.fr, { "mg.moved.under": "« {t} » est maintenant un sous-projet de « {p} ».", "mg.moved.root": "« {t} » est maintenant un projet racine." });
    Object.assign(FOLD_TXT.en, { "mg.moved.under": "“{t}” is now a sub-project of “{p}”.", "mg.moved.root": "“{t}” is now a root project." });
    for (const lang of ["de", "es", "it", "ja", "zh"]) if (I18N[lang]) delete I18N[lang]["mg.drag.tip"];  // -> the English text
    for (const [lang, keys] of Object.entries(FOLD_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
  }

  const STATUSES = ["draft", "in_progress", "review", "delivered"];
  const TASK_ST = ["todo", "doing", "done"], MILE_ST = ["planned", "reached"], DEL_ST = ["todo", "issued", "approved"];
  const DEL_TYPES = ["folios", "bom", "terminals", "wiring", "pdf", "cad", "project", "other"];
  const VER_ST = ["draft", "issued", "approved", "obsolete"];
  const ICON = '<rect x="5" y="3.5" width="14" height="18" rx="2"/><path d="M9 3.5h6v3H9z"/><path d="M8.5 11l1.5 1.5 3-3M8.5 16.5l1.5 1.5 3-3M15 11.5h1.5M15 17h1.5"/>';

  // ---- the view --------------------------------------------------------------------------------
  const view = document.createElement("section");
  view.id = "manage-view";
  view.hidden = true;
  const anchor = document.getElementById("insight-view") || document.getElementById("warehouse-view") || document.getElementById("catalog-view");
  if (anchor) anchor.after(view); else document.body.appendChild(view);
  view.innerHTML = `<div class="mg-main">
      <div id="mg-dash"><div class="mg-dash-main">
        <header class="cat-head mg-head"><div><h2 id="mg-title"></h2><p class="cat-sub" id="mg-sub"></p></div>
          <div class="mg-head-actions">
            <button type="button" class="mg-btn" id="mg-new"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6M12 12v6M9 15h6"/></svg><span></span></button>
            <button type="button" class="mg-btn mg-ai-btn" id="mg-ai-toggle-d" aria-pressed="false"><span><em class="mg-etap">etap</em> AI assistant</span></button>
            <button type="button" class="mg-btn" id="mg-tpl"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><path d="M6.5 10v4.5a2 2 0 0 0 2 2H14"/></svg><span></span></button>
          </div></header>
        <div class="mg-bar">
          <input type="search" id="mg-search" class="palette-search">
          <select id="mg-filter"></select>
          <label class="mg-chk"><input type="checkbox" id="mg-arch"><span id="mg-arch-lbl"></span></label>
          <span class="mg-origin" id="mg-origin" hidden><label class="mg-chk"><input type="checkbox" id="mg-own-mine" checked><span id="mg-own-mine-lbl"></span></label><label class="mg-chk"><input type="checkbox" id="mg-own-shared" checked><span id="mg-own-shared-lbl"></span></label></span>
          <button type="button" class="mg-btn" id="mg-empty-bin" hidden></button>
          <span class="mg-fold" id="mg-fold" hidden><button type="button" class="mg-btn" id="mg-fold-all"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5-5 5 5M7 19l5-5 5 5"/></svg><span></span></button><button type="button" class="mg-btn" id="mg-unfold-all"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5l5 5 5-5M7 14l5 5 5-5"/></svg><span></span></button></span>
          <div class="mg-cols-wrap"><button type="button" class="mg-btn" id="mg-cols" aria-haspopup="true" aria-expanded="false"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M15 4v16"/></svg><span></span></button>
            <div class="mg-cols-pop" id="mg-cols-pop" hidden></div></div>
        </div>
        <p class="mg-msg" id="mg-dmsg" role="status"></p>
        <div class="mg-table-wrap"><table class="mg-table" id="mg-table"></table></div></div>
        <aside class="mg-ai-dock" id="mg-ai-dock-d" hidden>
          <div class="mg-ai-grip" id="mg-ai-grip-d" role="separator" aria-orientation="vertical"></div>
          <header><nav class="mg-dock-tabs" role="tablist">
            <button type="button" role="tab" class="mg-dock-tab" data-dtab="ai"><em class="mg-etap">etap</em> AI assistant</button>
            <button type="button" role="tab" class="mg-dock-tab" data-dtab="props" id="mg-dtab-props"></button></nav>
            <button type="button" class="mg-x" id="mg-ai-close-d">×</button></header>
          <div class="mg-props mg-peek" id="mg-insp-d"></div>
          <div class="mg-ai-slot" id="mg-ai-slot-d"></div></aside>
      </div>
      <div id="mg-sheet" hidden></div>
    </div>`;
  const $ = (id) => document.getElementById(id);
  const st = { projects: null, q: "", filter: "", archived: false, pid: null, data: null, tab: "subs", msg: "", designPid: null, openPid: null, props: null };

  // ---- helpers -------------------------------------------------------------------------------
  const lang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  const fmtDate = (iso) => { if (!iso) return ""; const d = new Date(iso + "T00:00:00"); return isNaN(d) ? iso : d.toLocaleDateString(lang()); };
  const fmtTs = (ts) => (ts ? new Date(ts * 1000).toLocaleString(lang(), { dateStyle: "short", timeStyle: "short" }) : "");
  const today = () => new Date().toISOString().slice(0, 10);
  const statusChip = (s, archived) => (archived ? `<span class="mg-chip arch">${h(tr("mg.archived"))}</span>`
    : `<span class="mg-chip st-${h(s)}">${h(tr("mg.st." + s))}</span>`);
  const opts = (list, cur, prefix) => list.map((v) => `<option value="${h(v)}"${v === cur ? " selected" : ""}>${h(tr(prefix + v))}</option>`).join("");
  async function api(method, url, body) {
    const res = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    let r = {};
    try { r = await res.json(); } catch (e) { r = { ok: false }; }
    if (!r.ok) throw new Error((r.errors && r.errors[0] && r.errors[0].message) || `HTTP ${res.status}`);
    return r;
  }
  function flash(msg, err) {
    st.msg = msg;
    const el = $("mg-msg") && !$("mg-sheet").hidden ? $("mg-msg") : $("mg-dmsg");
    if (el) { el.textContent = msg; el.classList.toggle("err", !!err); }
  }

  // ---- dashboard -------------------------------------------------------------------------------
  async function loadDashboard() {
    const r = await api("GET", `/manage/dashboard${st.archived ? "?archived=1" : ""}`);
    st.projects = r.projects;
  }
  // ---- project hierarchy (parent / sub-projects, EtapX Manage only) -------------------------------
  const COLLAPSE_KEY = "electra.manage.collapsed";
  // the folded projects are remembered (per browser); focus: the row to give the focus back to
  function saveFold(focus) {
    try { localStorage.setItem(COLLAPSE_KEY, JSON.stringify([...st.collapsed])); } catch (x) { /* this session only */ }
    renderDashboard();
    if (focus) { const r = document.querySelector(`#mg-table tr[data-pid="${CSS.escape(focus)}"]`); if (r) r.focus(); }
  }
  st.collapsed = new Set();
  // origin switches of the project list (remembered per browser): my organisation's projects, those shared with me
  const ORIGIN_KEY = "mg.dash.origin";
  st.showMine = true; st.showShared = true;
  try { const o = JSON.parse(localStorage.getItem(ORIGIN_KEY) || "{}"); st.showMine = o.mine !== false; st.showShared = o.shared !== false; } catch (e) { /* both */ }
  try { st.collapsed = new Set(JSON.parse(localStorage.getItem(COLLAPSE_KEY) || "[]")); } catch (e) { /* none */ }
  // project type (category: a preset key, or a custom type such as one proposed by the AI assistant)
  // and the schematic flag (meta.type: design = schematic -> EtapX Schematic, manage = non-schematic)
  // engineering = system engineering (the key of the former « Engineering » type), installation = installation engineering
  const CATS = ["management", "engineering", "installation", "manufacturing", "governance", "procurement", "commissioning"];
  const CAT_EN = { management: "Management", engineering: "System engineering", installation: "Installation engineering", manufacturing: "Manufacturing",
    governance: "Governance and coordination", procurement: "Cost Management and Procurement", commissioning: "Testing and Commissioning" };
  // the former name, typed in a project type field: still the system engineering type
  const CAT_ALIASES = { engineering: ["engineering", "ingénierie", "ingenierie", "ingeniería", "ingegneria", "エンジニアリング", "工程设计"] };
  const catLabel = (c) => (CATS.includes(c) ? tr("mg.cat." + c) : c || "");
  function catFromInput(v) {
    v = String(v || "").trim();
    const low = v.toLowerCase();
    for (const c of CATS) if (low === c || low === tr("mg.cat." + c).toLowerCase() || low === CAT_EN[c].toLowerCase() || (CAT_ALIASES[c] || []).includes(low)) return c;
    return v;
  }
  // the project type field: an editable combo box. Typing filters the list, the arrow (or a click in an
  // unchanged field) shows every type, and a type not in the list can be typed and added as is.
  // Types offered: the presets, then the custom types already used in the other projects.
  function catList() {
    const custom = [...new Set((st.projects || []).map((p) => p.meta.category).filter((c) => c && !CATS.includes(c)))].sort((a, b) => a.localeCompare(b));
    return CATS.map((c) => tr("mg.cat." + c)).concat(custom);
  }
  const catCombo = (id, value) => `<span class="mg-combo"><input type="text" id="${id}" maxlength="60" value="${h(value)}"
      placeholder="${h(tr("mg.cat.ph"))}" role="combobox" aria-autocomplete="list" aria-expanded="false" autocomplete="off">
    <button type="button" class="mg-combo-btn" tabindex="-1" aria-label="${h(tr("mg.cat.ph"))}">▾</button>
    <ul class="mg-combo-list" role="listbox" hidden></ul></span>`;
  // wire a combo box rendered by catCombo (called once its markup is in the page)
  function wireCombo(input) {
    if (!input) return;
    const box = input.closest(".mg-combo"), list = box.querySelector(".mg-combo-list"), btn = box.querySelector(".mg-combo-btn");
    let items = [], act = -1, all = true;
    const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); act = -1; };
    const pick = (v) => { input.value = v; close(); input.dispatchEvent(new Event("change", { bubbles: true })); };
    const render = () => {
      const q = input.value.trim(), low = q.toLowerCase(), types = catList();
      const shown = all || !q ? types : types.filter((x) => x.toLowerCase().includes(low));
      items = shown.map((v) => ({ v, label: h(v) }));
      if (q && !types.some((x) => x.toLowerCase() === low)) items.push({ v: q, label: h(tr("mg.cat.add", { t: q })), add: true });
      if (!items.length) { close(); return; }
      if (act >= items.length) act = items.length - 1;
      list.innerHTML = items.map((it, i) => `<li role="option" data-i="${i}" class="${it.add ? "add" : ""}${i === act ? " act" : ""}${!it.add && it.v.toLowerCase() === low ? " sel" : ""}">${it.label}</li>`).join("");
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
    };
    const open = (showAll) => { all = showAll; act = -1; render(); };
    input.addEventListener("input", () => open(false));
    input.addEventListener("click", () => { if (list.hidden) open(true); });
    input.addEventListener("focus", () => { if (list.hidden) open(true); });
    input.addEventListener("blur", () => setTimeout(close, 120));
    btn.addEventListener("mousedown", (e) => e.preventDefault());
    btn.addEventListener("click", () => { if (list.hidden) { input.focus(); open(true); } else close(); });
    list.addEventListener("mousedown", (e) => {
      e.preventDefault();  // keep the focus in the field
      const li = e.target.closest("li[data-i]");
      if (li) pick(items[+li.dataset.i].v);
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (list.hidden) { open(true); return; }
        act = (act + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        render();
        const li = list.querySelector("li.act");
        if (li) li.scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" && !list.hidden && act >= 0) {
        e.preventDefault();
        pick(items[act].v);
      } else if (e.key === "Escape" && !list.hidden) {
        e.stopPropagation();
        close();
      }
    });
  }
  const catChip = (p) => { const cat = (p.meta && p.meta.category) || ""; return cat ? `<span class="mg-cat">${h(catLabel(cat))}</span>` : ""; };
  // the schematic flag as a boolean icon: a schematic symbol (on), or the same symbol struck through and greyed (off)
  // the DATA TYPE of a project: design (EtapX Schematic schematic) | manage (no schematic) | twin (digital twin, 3DInsight)
  // | see (SEE Schematic Studio: the project's SEE Electrical .s2z files, shown by the HTML viewer)
  const dataType = (p) => (p && p.meta && p.meta.twin ? "twin" : p && p.meta && p.meta.see ? "see" : p && p.type !== "manage" ? "design" : "manage");
  const DTYPES = ["design", "manage", "twin", "see"];
  const dtypeLabel = (v) => tr(v === "twin" ? "mg.twin.long" : v === "see" ? "mg.see.long" : "mg.type." + v + ".long");
  const SEE_TXT = {
    fr: { "mg.see.long": "SEE Schematic Studio — visionneuse de fichiers S2Z", "mg.see.open": "Ouvrir dans SEE Schematic Studio", "mg.see.view": "Visualiser" },
    en: { "mg.see.long": "SEE Schematic Studio — S2Z file viewer", "mg.see.open": "Open in SEE Schematic Studio", "mg.see.view": "View" },
    de: { "mg.see.long": "SEE Schematic Studio — S2Z-Dateibetrachter", "mg.see.open": "In SEE Schematic Studio öffnen", "mg.see.view": "Anzeigen" },
    es: { "mg.see.long": "SEE Schematic Studio — visor de archivos S2Z", "mg.see.open": "Abrir en SEE Schematic Studio", "mg.see.view": "Ver" },
    it: { "mg.see.long": "SEE Schematic Studio — visualizzatore di file S2Z", "mg.see.open": "Apri in SEE Schematic Studio", "mg.see.view": "Visualizza" },
    ja: { "mg.see.long": "SEE Schematic Studio — S2Z ファイルビューアー", "mg.see.open": "SEE Schematic Studio で開く", "mg.see.view": "表示" },
    zh: { "mg.see.long": "SEE Schematic Studio — S2Z 文件查看器", "mg.see.open": "在 SEE Schematic Studio 中打开", "mg.see.view": "查看" },
  };
  for (const [lang, keys] of Object.entries(SEE_TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
  const isSee = (p) => !!(p && p.meta && p.meta.see);
  const SEE_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M8 13h3M8 16h6M15 13h1"/></svg>';
  function seeIcon() {
    const t = tr("mg.see.long");
    return `<span class="mg-see" data-see="1" title="${h(t)}" aria-label="${h(t)}" role="img">${SEE_SVG}</span>`;
  }
  // the viewer (static/s2z_viewer.html) in a new tab: the project's .s2z files (or one of them)
  function openSeeViewer(pid, fileId) {
    if (!pid) return;
    window.open(`/s2z_viewer.html?project=${encodeURIComponent(pid)}${fileId ? "&file=" + encodeURIComponent(fileId) : ""}`, "etapx-s2z");  // one viewer tab, reused
  }
  window.electraSeeViewer = openSeeViewer;
  function schIcon(p) {
    if (dataType(p) === "twin") return twinIcon(p);
    if (dataType(p) === "see") return seeIcon(p);
    const on = p.type !== "manage", t = tr(on ? "mg.type.design.long" : "mg.type.manage.long");
    return `<span class="mg-sch ${on ? "on" : "off"}" data-schematic="${on}" title="${h(t)}" aria-label="${h(t)}" role="img"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12h4l2-5 3 10 3-10 2 5h6"/>${on ? "" : '<path class="x" d="M4 20 20 4"/>'}</svg></span>`;
  }
  const isTwin = (p) => !!(p && p.meta && p.meta.twin);
  function twinIcon(p) {
    if (!isTwin(p)) return "";
    const t = tr("mg.twin.long");
    return `<span class="mg-twin" data-twin="1" title="${h(t)}" aria-label="${h(t)}" role="img"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8l8 4.6v9.2l-8 4.6-8-4.6V7.4z"/><path d="M4 7.4l8 4.6 8-4.6M12 12v9.2"/></svg></span>`;
  }
  // the data type icon as a button: a schematic project opens in EtapX Schematic, a digital twin in EtapX 3DInsight
  function dtLaunch(p) {
    const dt = dataType(p);
    if (p.archived || dt === "manage") return schIcon(p);
    const tip = tr(dt === "twin" ? "mg.twin.open" : dt === "see" ? "mg.see.open" : "mg.openDesign");
    return `<button type="button" class="mg-dt-open" data-dtopen="${h(p.id)}" data-dt="${dt}" title="${h(tip)}" aria-label="${h(tip)}">${schIcon(p)}</button>`;
  }
  function wireDtLaunch(root) {
    root.querySelectorAll("[data-dtopen]").forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        if (b.dataset.dt === "twin") openInInsight(b.dataset.dtopen);
        else if (b.dataset.dt === "see") openSeeViewer(b.dataset.dtopen);
        else openInDesign(b.dataset.dtopen);
      };
    });
  }
  const typeChips = (p) => catChip(p) + dtLaunch(p);
  // lifecycle: the state replaces the status when the object's type has a lifecycle
  const lcChip = (st_) => (window.electraLifecycle && st_ ? window.electraLifecycle.chip(st_) : "");
  const projStatus = (p) => (p.lifecycle && !p.archived ? lcChip(p.lifecycle) : statusChip(p.meta.status, p.archived));
  // an item's status: its state, a button that opens the Promote / Demote menu
  const itemState = (i, select) => (i.lifecycle
    ? `<button type="button" class="mg-lcbtn" data-lcref="item:${h(i.id)}" title="${h(tr("lc.menu"))}">${lcChip(i.lifecycle)}<span aria-hidden="true">▾</span></button>`
    : select);
  // dashboard columns the user can show or hide (the project name and the row actions always show)
  const COLS = ["project", "code", "env", "type", "schematic", "client", "affair", "status", "version", "folios", "devices", "drc", "tasks", "next", "dels", "changed", "open"];
  const FIXED_COLS = ["project", "open"];
  const HIDE_KEY = "mg.dash.hiddenCols";
  try { st.hiddenCols = new Set(JSON.parse(localStorage.getItem(HIDE_KEY) || "[]").filter((c) => COLS.includes(c) && !FIXED_COLS.includes(c))); } catch (e) { st.hiddenCols = new Set(); }
  const colLabel = (c) => c === "env" ? tr("mg.c.env") : tr(c === "client" || c === "affair" || c === "code" ? "mg.f." + c : c === "schematic" ? "mg.f.ptype" : "mg.c." + c);
  const visCols = () => COLS.filter((c) => !st.hiddenCols.has(c));
  // a project shared with me by another organisation: its marker (organisation code), its tooltip
  const SHR_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="18" cy="19" r="2.6"/><path d="M8.3 10.8l7.4-4.3M8.3 13.2l7.4 4.3"/></svg>';
  const sharedOf = (pid) => { const p = (st.projects || []).find((x) => x.id === pid); return p ? p.shared || null : null; };
  const shTip = (s) => tr("mg.sh.tip", { org: `${s.org.name} (${s.org.code})`, role: tr("mg.sh.r." + s.role), by: s.shared_by ? tr("mg.sh.by", { who: s.shared_by }) : "" });
  // my project shared with other organisations: an outlined chip with the number of people (tooltip: the organisations)
  const soChip = (so) => so ? `<span class="mg-sochip" title="${h(tr("mg.so.tip", { n: so.people, orgs: so.orgs.length ? " — " + so.orgs.join(", ") : "" }))}">${SHR_SVG}<span>${so.people}</span></span>` : "";
  const shChip = (s, big) => s ? `<span class="mg-shchip${big ? " big" : ""}" title="${h(shTip(s))}">${SHR_SVG}<span>${h(s.org.code)}</span></span>` : "";
  function saveHidden() { try { localStorage.setItem(HIDE_KEY, JSON.stringify([...st.hiddenCols])); } catch (e) { /* this session only */ } }
  function renderColsPop() {
    const pop = $("mg-cols-pop");
    pop.innerHTML = `<div class="mg-cols-h">${h(tr("mg.cols.tip"))}</div>${COLS.filter((c) => !FIXED_COLS.includes(c)).map((c) =>
      `<label class="mg-chk"><input type="checkbox" data-col="${c}"${st.hiddenCols.has(c) ? "" : " checked"}><span>${h(colLabel(c))}</span></label>`).join("")}
      <button type="button" class="mg-link" id="mg-cols-all"${st.hiddenCols.size ? "" : " disabled"}>${h(tr("mg.cols.all"))}</button>`;
    pop.querySelectorAll("[data-col]").forEach((cb) => {
      cb.onchange = () => {
        if (cb.checked) st.hiddenCols.delete(cb.dataset.col); else st.hiddenCols.add(cb.dataset.col);
        saveHidden(); renderDashboard(); renderColsPop();
      };
    });
    $("mg-cols-all").onclick = () => { st.hiddenCols.clear(); saveHidden(); renderDashboard(); renderColsPop(); };
  }
  function projectTree() {
    const list = st.projects || [], byId = new Map(list.map((p) => [p.id, p])), kids = new Map();
    for (const p of list) {
      const par = p.parent_id && byId.has(p.parent_id) && p.parent_id !== p.id ? p.parent_id : "";
      if (!kids.has(par)) kids.set(par, []);
      kids.get(par).push(p);
    }
    // siblings in their manual order (meta.order, set by drag and drop); the others after, as listed
    const rank = (p) => (p.meta && typeof p.meta.order === "number" ? p.meta.order : Infinity);
    for (const arr of kids.values()) {
      const idx = new Map(arr.map((p, i) => [p.id, i]));
      arr.sort((a, b) => (rank(a) - rank(b)) || (idx.get(a.id) - idx.get(b.id)));
    }
    const parentOf = (p) => (p.parent_id && byId.has(p.parent_id) && p.parent_id !== p.id ? p.parent_id : "");
    const k = (id) => kids.get(id) || [];
    const sum = (id) => {
      const out = { tasks: { open: 0, total: 0, overdue: 0 }, dels: { issued: 0, total: 0, approved: 0 } };
      const add = (p, seen) => {
        if (seen.has(p.id)) return;
        seen.add(p.id);
        for (const f of ["open", "total", "overdue"]) out.tasks[f] += p.tasks[f] || 0;
        for (const f of ["issued", "total", "approved"]) out.dels[f] += p.deliverables[f] || 0;
        k(p.id).forEach((c) => add(c, seen));
      };
      if (byId.has(id)) add(byId.get(id), new Set());
      return out;
    };
    const ancestors = (id) => {
      const out = [], seen = new Set([id]);
      let cur = byId.get(id);
      while (cur && cur.parent_id && byId.has(cur.parent_id) && !seen.has(cur.parent_id)) {
        seen.add(cur.parent_id);
        cur = byId.get(cur.parent_id);
        out.unshift(cur);
      }
      return out;
    };
    const descendants = (id) => {
      const out = new Set(), stack = [id];
      while (stack.length) for (const c of k(stack.pop())) if (!out.has(c.id)) { out.add(c.id); stack.push(c.id); }
      return out;
    };
    return { roots: k(""), kids: k, sum, ancestors, descendants, byId, parentOf };
  }

  function renderDashboard() {
    $("mg-title").textContent = tr("mg.title");
    $("mg-sub").textContent = tr("mg.sub");
    $("mg-search").placeholder = tr("mg.search");
    $("mg-search").value = st.q;
    const lcStates = [];  // the projects' lifecycle states (in their order), when projects have one
    for (const p of st.projects || []) if (p.lifecycle && !lcStates.some((x) => x.key === p.lifecycle.key)) lcStates.push(p.lifecycle);
    const lcOV = window.electraLifecycle && window.electraLifecycle.assigned("project");
    $("mg-filter").innerHTML = `<option value="">${h(tr("mg.st.all"))}</option>` + (lcOV && lcStates.length
      ? lcStates.map((x) => `<option value="lc:${h(x.key)}"${st.filter === "lc:" + x.key ? " selected" : ""}>${h((window.electraLifecycle ? window.electraLifecycle.label(x) : x.label))}</option>`).join("")
      : opts(STATUSES, st.filter, "mg.st."));
    // origin (my organisation's projects / shared with me): two switches, independent of the status filter
    const anyShared = (st.projects || []).some((p) => p.shared);
    $("mg-origin").hidden = !anyShared;
    $("mg-own-mine").checked = st.showMine;
    $("mg-own-shared").checked = st.showShared;
    $("mg-own-mine-lbl").textContent = tr("mg.sh.mine");
    $("mg-own-shared-lbl").textContent = tr("mg.sh.shared");
    $("mg-origin").title = tr("mg.sh.origin");
    $("mg-arch").checked = st.archived;
    $("mg-arch-lbl").textContent = tr("mg.showArchived");
    $("mg-new").querySelector("span").textContent = tr("mg.new");
    $("mg-tpl").querySelector("span").textContent = tr("mg.tpl");
    $("mg-tpl").title = tr("mg.tpl.tip");
    $("mg-new").title = tr("mg.new.tip");
    const binN = (st.projects || []).filter((p) => p.archived).length;
    $("mg-empty-bin").hidden = !st.archived || !binN;
    $("mg-empty-bin").textContent = `${tr("mg.emptyBin")} (${binN})`;
    const tbl = $("mg-table");
    if (!st.projects) { tbl.innerHTML = `<tbody><tr><td class="hint">${h(tr("mg.loading"))}</td></tr></tbody>`; syncDashDock(); return; }
    const q = st.q.trim().toLowerCase();
    const shown = (p) => (p.shared ? st.showShared : st.showMine) || !anyShared;  // its origin is switched on
    const match = (p) => (!st.filter || (st.filter.startsWith("lc:") ? p.lifecycle && "lc:" + p.lifecycle.key === st.filter : p.meta.status === st.filter))
      && (!q || `${p.title} ${p.meta.code || ""} ${p.meta.client} ${p.meta.affair} ${p.meta.manager} ${catLabel(p.meta.category)} ${p.env ? p.env.code + " " + p.env.name : ""} ${p.shared ? p.shared.org.code + " " + p.shared.org.name : ""}`.toLowerCase().includes(q));
    const VIS = visCols();
    $("mg-cols").querySelector("span").textContent = tr("mg.cols") + (st.hiddenCols.size ? ` (${VIS.length - FIXED_COLS.length}/${COLS.length - FIXED_COLS.length})` : "");
    $("mg-cols").title = tr("mg.cols.tip");
    const head = VIS.map((c) => `<th class="c-${c}" data-col="${c}">${h(colLabel(c))}<span class="mg-colgrip" data-colgrip="${c}" title="${h(tr("mg.col.resize"))}" aria-hidden="true"></span></th>`).join("");
    // the tree: parent -> sub-projects (a project whose parent is not listed shows at the top level);
    // a search or a status filter keeps the tree: the matching projects, under their parents (shown greyed
    // as context when they do not match themselves), every branch unfolded
    const tree = projectTree();
    const flat = !!(q || st.filter);
    const rows = [];
    const walk = (p, depth) => {
      if (!shown(p)) return;  // (a project and its sub-projects have the same origin: the tree stays whole)
      rows.push([p, depth]);
      if (!st.collapsed.has(p.id)) for (const c of tree.kids(p.id)) walk(c, depth + 1);
    };
    if (flat) {
      const hits = new Set(st.projects.filter((p) => match(p) && shown(p)).map((p) => p.id));
      const keep = new Set(hits);
      for (const id of hits) for (const a of tree.ancestors(id)) keep.add(a.id);
      const walkF = (p, depth) => {
        if (!keep.has(p.id)) return;
        rows.push([p, depth, !hits.has(p.id)]);
        for (const c of tree.kids(p.id)) walkF(c, depth + 1);
      };
      tree.roots.forEach((p) => walkF(p, 0));
    } else tree.roots.forEach((p) => walk(p, 0));
    if (!rows.length) {
      tbl.innerHTML = `<thead><tr>${head}</tr></thead><tbody><tr><td colspan="${VIS.length}" class="hint">${h(tr(st.projects.length ? "mg.nomatch" : "mg.none"))}</td></tr></tbody>`;
      syncDashDock();
      return;
    }
    const parents = st.projects.filter((p) => tree.kids(p.id).length);
    $("mg-fold").hidden = flat || !parents.length;
    $("mg-fold-all").querySelector("span").textContent = tr("mg.fold.all");
    $("mg-fold-all").title = tr("mg.fold.all.tip");
    $("mg-unfold-all").querySelector("span").textContent = tr("mg.unfold.all");
    $("mg-unfold-all").title = tr("mg.unfold.all.tip");
    $("mg-fold-all").disabled = parents.every((p) => st.collapsed.has(p.id));
    $("mg-unfold-all").disabled = parents.every((p) => !st.collapsed.has(p.id));
    const dash = '<span class="mg-dim">—</span>';
    tbl.innerHTML = `<thead><tr>${head}</tr></thead><tbody>${rows.map(([p, depth, ctx]) => {
      const nm = p.next_milestone, design = p.type !== "manage", nk = tree.kids(p.id).length;
      const sum = nk ? tree.sum(p.id) : null;  // tasks and deliverables of the whole branch
      const tk = sum ? sum.tasks : p.tasks, dl = sum ? sum.dels : p.deliverables;
      const d = design && p.model ? p.model.drc : null;
      const twisty = !flat && nk ? `<button type="button" class="mg-twisty" data-twisty="${h(p.id)}" aria-expanded="${!st.collapsed.has(p.id)}"
          title="${h(tr(st.collapsed.has(p.id) ? "mg.expand" : "mg.collapse"))}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.5L10.5 8 6 12.5"/></svg></button>` : '<span class="mg-twisty-sp"></span>';
      const cells = {
        project: `<td class="c-project"><div class="mg-tree" style="padding-left:${depth * 20}px">${flat ? "" : `<span class="mg-grip" title="${h(tr("mg.drag.tip"))}" aria-hidden="true">⋮⋮</span>`}${twisty}<strong data-into="${h(tr("mg.drop.into"))}"${nk ? ` title="${h(tr("mg.subs.count", { n: nk }))}"` : ""}>${h(p.title)}</strong>${shChip(p.shared)}${soChip(p.shares_out)}</div></td>`,
        type: `<td class="c-type c-typecell">${catChip(p) || dash}</td>`,
        schematic: `<td class="c-schematic">${dtLaunch(p)}</td>`,
        code: `<td class="c-code">${p.meta.code ? `<span class="mg-code">${h(p.meta.code)}</span>` : dash}</td>`,
        env: `<td class="c-env">${p.env ? `<span class="mg-envchip${p.env.status !== "active" ? " off" : ""}" title="${h(p.env.name + (p.env.status === "archived" ? " " + tr("mg.env.archived") : p.env.status === "suspended" ? " " + tr("mg.env.suspended") : ""))}">${h(p.env.code)}</span>` : dash}</td>`,
        client: `<td class="c-client"${p.meta.client ? ` title="${h(p.meta.client)}"` : ""}>${p.meta.client ? h(p.meta.client) : dash}</td>`,
        affair: `<td class="c-affair"${p.meta.affair ? ` title="${h(p.meta.affair)}"` : ""}>${p.meta.affair ? h(p.meta.affair) : dash}</td>`,
        status: `<td class="c-status">${projStatus(p)}</td>`,
        version: `<td class="c-version">${versionCell(design ? p.version : null, p.meta.version)}</td>`,
        folios: `<td class="num c-folios">${design && p.model ? p.model.folios : dash}</td>`,
        devices: `<td class="num c-devices">${design && p.model ? p.model.devices : dash}</td>`,
        drc: `<td class="num c-drc"${d ? ` title="${h(tr("mg.k.drcDetail", { e: d.error, w: d.warning }))}"` : ""}>${d ? `${d.error ? `<span class="mg-bad">${d.error}</span>` : "0"}${d.warning ? ` <span class="mg-warn">+${d.warning}</span>` : ""}` : dash}</td>`,
        tasks: `<td class="num c-tasks"${sum ? ` title="${h(tr("mg.sum.tip"))}"` : ""}>${sum ? "Σ " : ""}${tk.open}${tk.total ? `<span class="mg-dim">/${tk.total}</span>` : ""}${tk.overdue ? ` <span class="mg-bad" title="${h(tr("mg.k.late", { n: tk.overdue }))}">⚠ ${tk.overdue}</span>` : ""}</td>`,
        next: `<td class="c-next"${nm ? ` title="${h(nm.title + " — " + fmtDate(nm.due_date))}"` : ""}>${nm ? `${h(nm.title)}<small class="${nm.late ? "mg-bad" : ""}">${h(fmtDate(nm.due_date))}${nm.late ? ` · ${h(tr("mg.late"))}` : ""}</small>` : dash}</td>`,
        dels: `<td class="num c-dels"${sum ? ` title="${h(tr("mg.sum.tip"))}"` : ""}>${dl.total ? `${sum ? "Σ " : ""}${dl.issued}<span class="mg-dim">/${dl.total}</span>` : dash}</td>`,
        changed: `<td class="mg-dim c-changed" title="${h(fmtTs(p.last_change))}">${h(p.last_change ? new Date(p.last_change * 1000).toLocaleDateString(lang()) : "")}</td>`,
        open: p.shared ? '<td class="mg-rowact c-open"></td>' : `<td class="mg-rowact c-open"><button type="button" class="mg-x mg-delp" data-delp="${h(p.id)}"
          title="${h(tr(p.archived ? "mg.p.purge" : "ex.archiveProject"))}" aria-label="${h(tr(p.archived ? "mg.p.purge" : "ex.archiveProject"))}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg></button></td>`,
      };
      return `<tr class="mg-row${p.id === st.designPid ? " current" : ""}${depth ? " sub" : ""}${p.shared ? " shared" : ""}${ctx ? " ctx" : ""}" data-pid="${h(p.id)}" tabindex="0"${flat || p.shared ? "" : ' draggable="true"'}>
        ${VIS.map((c) => cells[c]).join("")}</tr>`;
    }).join("")}</tbody>`;
    tbl.querySelectorAll("[data-twisty]").forEach((b) => {
      b.title = `${b.title} — ${tr("mg.fold.branch")}`;
      b.onclick = (e) => {
        e.stopPropagation();
        const id = b.dataset.twisty, close = !st.collapsed.has(id);
        // Alt (or Shift) + click: the project and all its sub-projects together
        const ids = e.altKey || e.shiftKey ? [id, ...tree.descendants(id)] : [id];
        for (const x of ids) if (close) st.collapsed.add(x); else st.collapsed.delete(x);
        saveFold();
      };
    });
    // keyboard on a row: ← collapses, → expands
    tbl.querySelectorAll("tr[data-pid]").forEach((row) => {
      row.addEventListener("keydown", (e) => {
        if ((e.key !== "ArrowLeft" && e.key !== "ArrowRight") || e.target !== row || flat) return;
        const id = row.dataset.pid;
        if (!tree.kids(id).length) return;
        e.preventDefault();
        if (e.key === "ArrowLeft") st.collapsed.add(id); else st.collapsed.delete(id);
        saveFold(id);
      });
    });
    tbl.querySelectorAll("[data-pid]").forEach((tr_) => {
      tr_.addEventListener("mouseenter", () => inspect(tr_.dataset.pid));
      wireDescTip(tr_, tr_.dataset.pid);
      tr_.addEventListener("focus", () => inspect(tr_.dataset.pid));
      tr_.onclick = () => { inspect(tr_.dataset.pid); openSheet(tr_.dataset.pid); };
      tr_.onkeydown = (e) => { if (e.key === "Enter" && e.target === tr_) openSheet(tr_.dataset.pid); };
    });
    tbl.querySelectorAll("[data-open]").forEach((b) => {
      b.onclick = (e) => { e.stopPropagation(); openInDesign(b.dataset.open); };
    });
    wireDtLaunch(tbl);
    if (!flat) wireReorder(tbl, tree);
    tbl.querySelectorAll("[data-renp]").forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        const p = st.projects.find((x) => x.id === b.dataset.renp);
        const title = window.prompt(tr("mg.rename.prompt"), p.title);
        if (title === null || title.trim() === p.title) return;
        try { await renameProject(p.id, title); } catch (x) { flash(String(x.message || x), true); return; }
        await loadDashboard();
        renderDashboard();
        flash(tr("mg.renamed"));
      };
    });
    tbl.querySelectorAll("[data-delp]").forEach((b) => {
      b.onclick = (e) => { e.stopPropagation(); deleteProject(st.projects.find((x) => x.id === b.dataset.delp)); };
    });
    applyColWidths(tbl);
    wireColResize(tbl);
    syncDashDock();
  }
  // ---- resizable columns: drag the right edge of a header (remembered per browser), double-click = automatic width
  const COLW_KEY = "electra.manage.colWidths", COLW_MIN = 44;
  let colW = {};
  try { colW = JSON.parse(localStorage.getItem(COLW_KEY) || "{}") || {}; } catch (e) { colW = {}; }
  const saveColW = () => { try { localStorage.setItem(COLW_KEY, JSON.stringify(colW)); } catch (e) { /* this session only */ } };
  // with widths set, the table switches to a fixed layout: the columns without a width keep the one the
  // automatic layout gave them, the table gets the sum (and scrolls horizontally when wider than the page)
  function applyColWidths(tbl) {
    const ths = [...tbl.querySelectorAll("thead th[data-col]")];
    tbl.classList.remove("mg-fixed");
    tbl.style.width = ""; tbl.style.tableLayout = "";
    ths.forEach((th) => { th.style.width = ""; });
    if (!ths.length || !ths.some((th) => colW[th.dataset.col])) return;
    const auto = ths.map((th) => th.getBoundingClientRect().width);  // measured before fixing
    let total = 0;
    ths.forEach((th, i) => {
      const w = Math.max(COLW_MIN, Math.round(colW[th.dataset.col] || auto[i]));
      th.style.width = w + "px";
      total += w;
    });
    tbl.style.tableLayout = "fixed";
    tbl.style.width = total + "px";
    tbl.classList.add("mg-fixed");
  }
  function wireColResize(tbl) {
    tbl.querySelectorAll("[data-colgrip]").forEach((g) => {
      const col = g.dataset.colgrip;
      g.addEventListener("click", (e) => e.stopPropagation());
      g.addEventListener("dblclick", (e) => {  // back to the automatic width
        e.stopPropagation();
        delete colW[col];
        saveColW();
        applyColWidths(tbl);
      });
      g.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        e.preventDefault(); e.stopPropagation();
        // freeze every column at its current width first, so only this one moves
        const ths = [...tbl.querySelectorAll("thead th[data-col]")];
        ths.forEach((th) => { if (!colW[th.dataset.col]) colW[th.dataset.col] = Math.round(th.getBoundingClientRect().width); });
        applyColWidths(tbl);
        const th = g.closest("th"), x0 = e.clientX, w0 = th.getBoundingClientRect().width;
        g.setPointerCapture(e.pointerId);
        document.body.classList.add("mg-colresizing");
        g.classList.add("active");
        const move = (m) => {
          colW[col] = Math.max(COLW_MIN, Math.round(w0 + m.clientX - x0));
          applyColWidths(tbl);
        };
        const up = () => {
          g.removeEventListener("pointermove", move);
          g.removeEventListener("pointerup", up);
          g.removeEventListener("pointercancel", up);
          document.body.classList.remove("mg-colresizing");
          g.classList.remove("active");
          saveColW();
        };
        g.addEventListener("pointermove", move);
        g.addEventListener("pointerup", up);
        g.addEventListener("pointercancel", up);
      });
    });
  }
  // manual order: drag a row before / after another one of the same level (projects among projects,
  // sub-projects among the sub-projects of the same parent); the rank is kept in the project's meta.order
  // drag and drop of a row: on the upper / lower half of another row = placed before / after it (at that
  // row's level: same parent, or moved to it); on the NAME of a project (its middle) = becomes its sub-project.
  // A project cannot go under itself or under one of its own sub-projects.
  function wireReorder(tbl, tree) {
    let src = null, banned = new Set();
    const clear = () => tbl.querySelectorAll(".drop-before, .drop-after, .drop-into").forEach((r) => r.classList.remove("drop-before", "drop-after", "drop-into"));
    const zone = (row, e) => {
      const r = row.getBoundingClientRect(), y = (e.clientY - r.top) / r.height;
      const name = row.querySelector(".c-project strong"), n = name && name.getBoundingClientRect();
      // into: over the project's name (a little margin around it), in the middle of the row
      if (n && y > 0.2 && y < 0.8 && e.clientX >= n.left - 12 && e.clientX <= n.right + 40) return "into";
      return y < 0.5 ? "before" : "after";
    };
    tbl.querySelectorAll("tr[data-pid][draggable]").forEach((row) => {
      row.addEventListener("dragstart", (e) => {
        src = tree.byId.get(row.dataset.pid);
        banned = new Set([src.id, ...tree.descendants(src.id)]);
        e.dataTransfer.effectAllowed = "move";
        try { e.dataTransfer.setData("text/plain", src.title); } catch (x) { /* some browsers */ }
        row.classList.add("dragging");
      });
      row.addEventListener("dragend", () => { row.classList.remove("dragging"); clear(); src = null; });
      row.addEventListener("dragover", (e) => {
        const dst = src && tree.byId.get(row.dataset.pid);
        if (!dst || banned.has(dst.id) || dst.shared) return;  // a shared project belongs to another organisation
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        clear();
        row.classList.add("drop-" + zone(row, e));
      });
      row.addEventListener("dragleave", (e) => { if (!row.contains(e.relatedTarget)) row.classList.remove("drop-before", "drop-after", "drop-into"); });
      row.addEventListener("drop", (e) => {
        const dst = src && tree.byId.get(row.dataset.pid);
        if (!dst || banned.has(dst.id) || dst.shared) return;
        e.preventDefault();
        const z = zone(row, e);
        clear();
        // just below an EXPANDED project = before its first sub-project (what the eye sees there), not
        // after its whole branch at its own level
        const firstChild = z === "after" && tree.kids(dst.id).length && !st.collapsed.has(dst.id);
        const parent = z === "into" || firstChild ? dst.id : tree.parentOf(dst);
        const ids = tree.kids(parent).filter((p) => !p.shared).map((p) => p.id).filter((id) => id !== src.id);
        if (firstChild) ids.unshift(src.id);
        else if (z === "into") ids.push(src.id);  // last among its new siblings
        else ids.splice(ids.indexOf(dst.id) + (z === "after" ? 1 : 0), 0, src.id);
        moveProject(src, parent, ids);
      });
    });
  }
  // a new parent (meta.parent_id, checked by the server: no loop), then the order of the new siblings
  async function moveProject(p, parent, ids) {
    if ((p.parent_id || "") !== (parent || "")) {
      const was = p.parent_id;
      p.parent_id = parent;
      if (parent) st.collapsed.delete(parent);  // show it where it went
      try {
        await api("POST", `/manage/projects/${encodeURIComponent(p.id)}/meta`, { parent_id: parent });
      } catch (x) {
        p.parent_id = was;
        flash(String(x.message || x), true);
        await loadDashboard();
        renderDashboard();
        return;
      }
      const par = parent && st.projects.find((x) => x.id === parent);
      flash(par ? tr("mg.moved.under", { t: p.title, p: par.title }) : tr("mg.moved.root", { t: p.title }));
    }
    renderDashboard();
    await saveOrder(ids);
  }
  async function saveOrder(ids) {
    const changed = [];
    ids.forEach((id, i) => {
      const p = st.projects.find((x) => x.id === id);
      if (p && p.meta.order !== (i + 1) * 10) { p.meta.order = (i + 1) * 10; changed.push(p); }
    });
    if (!changed.length) return;
    renderDashboard();  // at once; then saved
    try {
      for (const p of changed) await api("POST", `/manage/projects/${encodeURIComponent(p.id)}/meta`, { order: p.meta.order });
    } catch (x) {
      flash(tr("mg.drag.fail") + " " + String(x.message || x), true);
      await loadDashboard();
      renderDashboard();
    }
  }
  // rename: the title kept with the model (EtapX Schematic's project property) and the project list's title
  async function renameProject(pid, title) {
    title = String(title || "").trim();
    if (!title) throw new Error(tr("mg.rename.empty"));
    const p = (st.projects || []).find((x) => x.id === pid) || (st.data && st.data.project.id === pid ? st.data.project : null);
    if (!(p && p.archived)) {
      await api("POST", `/projects/${encodeURIComponent(pid)}/tools/set_project_properties`,
        { params: { title }, intent_text: `EtapX Manage: ${tr("mg.rename")}` });
    }
    await api("POST", `/projects/${encodeURIComponent(pid)}/rename`, { title });
    if (st.pid === pid) st.props = null;
    await syncDesign();
    await reloadDesignIfOpen(pid);
  }
  // new project / sub-project: a title, a type, a parent. An EtapX Schematic project goes on with the editor's
  // wizard (title block, folios...); a management project is created here, with no schematic.
  function newProjectDialog(parentId) {
    const tree = projectTree(), par = parentId ? tree.byId.get(parentId) : null;
    const bd = document.createElement("div");
    bd.className = "mg-bd";
    bd.id = "mg-new-bd";
    bd.innerHTML = `<form class="modal mg-modal" id="mg-new-form" autocomplete="off">
        <h3>${h(par ? tr("mg.new.sub", { t: par.title }) : tr("mg.new.title"))}</h3>
        <label class="mg-field"><span>${h(tr("mg.new.titleLbl"))}</span><input type="text" id="mg-new-t" maxlength="120" required></label>
        <label class="mg-field"><span>${h(tr("mg.f.code"))}</span><input type="text" id="mg-new-code" maxlength="40" placeholder="${h(tr("mg.f.code.ph"))}"></label>
        <label class="mg-field" id="mg-new-tpl-f" hidden><span>${h(tr("mg.tpl.pick"))}</span><select id="mg-new-tpl"></select></label>
        <label class="mg-field"><span>${h(tr("mg.f.category"))}</span>${catCombo("mg-new-cat", "")}</label>
        <fieldset class="mg-types"><legend>${h(tr("mg.f.ptype"))}</legend>
          <label><input type="radio" name="mg-new-type" value="design" checked> ${h(tr("mg.type.design.long"))}</label>
          <label><input type="radio" name="mg-new-type" value="manage"> ${h(tr("mg.type.manage.long"))}</label>
          <label><input type="radio" name="mg-new-type" value="twin"> ${h(tr("mg.twin.long"))}</label>
          <label><input type="radio" name="mg-new-type" value="see"> ${h(tr("mg.see.long"))}</label></fieldset>
        <label class="mg-field"><span>${h(tr("mg.f.parent"))}</span><select id="mg-new-parent">${parentOptions(null, parentId)}</select></label>
        <p class="mg-msg err" id="mg-new-err"></p>
        <div class="mg-actions"><button type="submit" class="primary">${h(tr("mg.new.create"))}</button>
          <button type="button" class="mg-btn" id="mg-new-cancel">${h(tr("mg.new.cancel"))}</button></div></form>`;
    document.body.appendChild(bd);
    const close = () => bd.remove();
    bd.querySelector("#mg-new-cancel").onclick = close;
    bd.addEventListener("pointerdown", (e) => { if (e.target === bd) close(); });
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } });
    bd.querySelector("#mg-new-t").focus();
    wireCombo(bd.querySelector("#mg-new-cat"));
    // an optional structure template: the whole tree is created from it (the type and project type fields are then the template's)
    const tplSel = bd.querySelector("#mg-new-tpl");
    api("GET", "/manage/templates").then((r) => {
      const list = r.templates || [];
      if (!list.length) return;
      tplSel.innerHTML = `<option value="">${h(tr("mg.tpl.pick.none"))}</option>` + list.map((t) => `<option value="${h(t.id)}">${h(t.name)}</option>`).join("");
      bd.querySelector("#mg-new-tpl-f").hidden = false;
      tplSel.onchange = () => {
        const on = !!tplSel.value;
        bd.querySelectorAll('#mg-new-cat, input[name="mg-new-type"]').forEach((x) => { x.disabled = on; });
      };
    }).catch(() => { /* no template list: the plain dialog */ });
    bd.querySelector("#mg-new-form").addEventListener("submit", async (e) => {
      if (!tplSel.value) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      const title = bd.querySelector("#mg-new-t").value.trim();
      if (!title) return;
      try {
        const r = await api("POST", `/manage/templates/${encodeURIComponent(tplSel.value)}/instantiate`,
          { title, code: bd.querySelector("#mg-new-code").value.trim(), parent_id: bd.querySelector("#mg-new-parent").value, start_date: today() });
        close();
        await afterTemplateCreate(r, title);
      } catch (x) { bd.querySelector("#mg-new-err").textContent = String(x.message || x); }
    }, true);
    bd.querySelector("#mg-new-form").onsubmit = async (e) => {
      e.preventDefault();
      const title = bd.querySelector("#mg-new-t").value.trim(), parent = bd.querySelector("#mg-new-parent").value;
      const type = bd.querySelector('input[name="mg-new-type"]:checked').value;
      const category = catFromInput(bd.querySelector("#mg-new-cat").value);
      const code = bd.querySelector("#mg-new-code").value.trim();
      const twin = type === "twin" ? "1" : "";
      if (!title) { bd.querySelector("#mg-new-t").focus(); return; }
      if (type === "design" && typeof openNewProjectWizard === "function") {
        close();
        st.pendingParent = parent || null;
        st.pendingCategory = category || null;
        st.pendingCode = code || null;
        st.pendingTwin = twin || null;
        openNewProjectWizard();
        const t = document.getElementById("np-title");
        if (t) t.value = title;
        return;
      }
      try {
        const r = await api("POST", "/manage/projects", { title, type, parent_id: parent, category, code, twin });
        close();
        await loadDashboard();
        st.tab = "subs"; showPropsDock();  // a new project: its properties to fill in
        await openSheet(r.project.id);
        flash(tr("mg.created"));
      } catch (x) { bd.querySelector("#mg-new-err").textContent = String(x.message || x); }
    };
  }
  // <option>s of the possible parents of a project (not itself, not one of its sub-projects), as an indented tree
  // ---- project structure templates -----------------------------------------------------------------
  function openModal(html, wide) {
    const bd = document.createElement("div");
    bd.className = "mg-bd";
    bd.innerHTML = `<div class="modal mg-modal${wide ? " mg-wide" : ""}">${html}</div>`;
    document.body.appendChild(bd);
    const close = () => bd.remove();
    bd.addEventListener("pointerdown", (e) => { if (e.target === bd) close(); });
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } });
    return { bd, close, q: (sel) => bd.querySelector(sel) };
  }
  async function afterTemplateCreate(r, title) {
    await loadDashboard();
    await syncDesign();
    flash(tr("mg.tpl.created", { t: title, n: r.created }));
    if (r.project_id) await openSheet(r.project_id); else renderDashboard();
  }
  // the list: create a project from one, edit, delete
  async function templatesDialog() {
    const m = openModal(`<h3>${h(tr("mg.tpl.title"))}</h3><p class="mg-dim mg-tpl-help">${h(tr("mg.tpl.help"))}</p>
      <div id="mg-tpl-list" class="mg-tpl-list"><p class="hint">${h(tr("mg.loading"))}</p></div><p class="mg-msg err" id="mg-tpl-err"></p>
      <div class="mg-actions"><button type="button" class="mg-btn" id="mg-tpl-close">${h(tr("mg.tpl.close"))}</button></div>`, true);
    m.q("#mg-tpl-close").onclick = m.close;
    const draw = async () => {
      let list = [];
      try { list = (await api("GET", "/manage/templates")).templates || []; } catch (x) { m.q("#mg-tpl-err").textContent = String(x.message || x); }
      m.q("#mg-tpl-list").innerHTML = list.length ? list.map((t) => `<div class="mg-tpl-row" data-tid="${h(t.id)}">
          <div class="mg-tpl-txt"><strong>${h(t.name)}</strong>${t.description ? `<small>${h(t.description)}</small>` : ""}
            <small class="mg-dim">${h(tr("mg.tpl.counts", { p: t.counts.projects, m: t.counts.milestones, t: t.counts.tasks, d: t.counts.deliverables }))}</small></div>
          <div class="mg-tpl-act"><button type="button" class="primary" data-use>${h(tr("mg.tpl.use"))}</button>
            <button type="button" class="mg-btn" data-edit>${h(tr("mg.tpl.edit"))}</button>
            <button type="button" class="mg-btn danger" data-del>${h(tr("mg.tpl.del"))}</button></div></div>`).join("")
        : `<p class="hint">${h(tr("mg.tpl.none"))}</p>`;
      m.q("#mg-tpl-list").querySelectorAll("[data-tid]").forEach((row) => {
        const t = list.find((x) => x.id === row.dataset.tid);
        row.querySelector("[data-use]").onclick = () => { m.close(); fromTemplateDialog(t, ""); };
        row.querySelector("[data-edit]").onclick = () => editTemplateDialog(t.id, draw);
        row.querySelector("[data-del]").onclick = async () => {
          if (!window.confirm(tr("mg.tpl.del.ask", { n: t.name }))) return;
          try { await api("DELETE", `/manage/templates/${encodeURIComponent(t.id)}`); flash(tr("mg.tpl.deleted")); } catch (x) { m.q("#mg-tpl-err").textContent = String(x.message || x); }
          draw();
        };
      });
    };
    draw();
  }
  // a new project (or sub-project) from a template: a title, a start date, a parent
  function fromTemplateDialog(t, parentId) {
    const m = openModal(`<form id="mg-tplu-form" autocomplete="off" class="mg-modal-form">
        <h3>${h(tr("mg.tpl.new.title", { n: t.name }))}</h3>
        ${t.description ? `<p class="mg-dim">${h(t.description)}</p>` : ""}
        <label class="mg-field"><span>${h(tr("mg.tpl.new.name"))}</span><input type="text" id="mg-tplu-t" maxlength="120" required value="${h(t.root_title || "")}"></label>
        <label class="mg-field"><span>${h(tr("mg.f.code"))}</span><input type="text" id="mg-tplu-c" maxlength="40" placeholder="${h(tr("mg.f.code.ph"))}"></label>
        <label class="mg-field"><span>${h(tr("mg.tpl.new.start"))}</span><input type="date" id="mg-tplu-d" value="${h(today())}"></label>
        <label class="mg-field"><span>${h(tr("mg.f.parent"))}</span><select id="mg-tplu-p">${parentOptions(null, parentId)}</select></label>
        <p class="mg-dim">${h(tr("mg.tpl.counts", { p: t.counts.projects, m: t.counts.milestones, t: t.counts.tasks, d: t.counts.deliverables }))}</p>
        <p class="mg-msg err" id="mg-tplu-err"></p>
        <div class="mg-actions"><button type="submit" class="primary">${h(tr("mg.tpl.new.create"))}</button>
          <button type="button" class="mg-btn" id="mg-tplu-cancel">${h(tr("mg.tpl.cancel"))}</button></div></form>`);
    m.q("#mg-tplu-cancel").onclick = m.close;
    m.q("#mg-tplu-t").select();
    m.q("#mg-tplu-form").onsubmit = async (e) => {
      e.preventDefault();
      const title = m.q("#mg-tplu-t").value.trim();
      try {
        const r = await api("POST", `/manage/templates/${encodeURIComponent(t.id)}/instantiate`,
          { title, code: m.q("#mg-tplu-c").value.trim(), parent_id: m.q("#mg-tplu-p").value, start_date: m.q("#mg-tplu-d").value || today() });
        m.close();
        await afterTemplateCreate(r, title);
      } catch (x) { m.q("#mg-tplu-err").textContent = String(x.message || x); }
    };
  }
  // save the open project's structure as a template
  function saveTemplateDialog(pid, title) {
    const m = openModal(`<form id="mg-tpls-form" autocomplete="off" class="mg-modal-form">
        <h3>${h(tr("mg.tpl.save"))}</h3><p class="mg-dim">${h(tr("mg.tpl.help"))}</p>
        <label class="mg-field"><span>${h(tr("mg.tpl.name"))}</span><input type="text" id="mg-tpls-n" maxlength="120" required value="${h(title)}" list="mg-tpls-names"><datalist id="mg-tpls-names"></datalist></label>
        <p class="mg-warn mg-tpl-exists" id="mg-tpls-x" hidden></p>
        <label class="mg-field"><span>${h(tr("mg.tpl.desc"))}</span><textarea id="mg-tpls-d" rows="3" maxlength="4000"></textarea></label>
        <label class="mg-chk"><input type="checkbox" id="mg-tpls-i" checked> <span>${h(tr("mg.tpl.items"))}</span></label>
        <p class="mg-msg err" id="mg-tpls-err"></p>
        <div class="mg-actions"><button type="submit" class="primary">${h(tr("mg.tpl.ok"))}</button>
          <button type="button" class="mg-btn" id="mg-tpls-cancel">${h(tr("mg.tpl.cancel"))}</button></div></form>`);
    m.q("#mg-tpls-cancel").onclick = m.close;
    m.q("#mg-tpls-n").select();
    // the existing templates: offered as names (to replace one), and a warning when the name is taken
    let existing = [];
    const same = () => { const n = m.q("#mg-tpls-n").value.trim().toLowerCase(); return existing.find((t) => t.name.trim().toLowerCase() === n); };
    const hint = () => {
      const t = same(), x = m.q("#mg-tpls-x");
      x.hidden = !t;
      if (t) x.textContent = tr("mg.tpl.exists", { n: t.name });
      m.q("#mg-tpls-form button[type=submit]").textContent = tr(t ? "mg.tpl.replace" : "mg.tpl.ok");
    };
    api("GET", "/manage/templates").then((r) => {
      existing = r.templates || [];
      m.q("#mg-tpls-names").innerHTML = existing.map((t) => `<option value="${h(t.name)}">`).join("");
      hint();
    }).catch(() => { /* the server says it when saving */ });
    m.q("#mg-tpls-n").addEventListener("input", hint);
    m.q("#mg-tpls-form").onsubmit = async (e) => {
      e.preventDefault();
      const name = m.q("#mg-tpls-n").value.trim(), t = same();
      if (t && !window.confirm(tr("mg.tpl.replace.ask", { n: t.name }))) { m.q("#mg-tpls-n").select(); return; }
      const body = { project_id: pid, name, description: m.q("#mg-tpls-d").value, include_items: m.q("#mg-tpls-i").checked, replace: !!t };
      try {
        await api("POST", "/manage/templates", body);
        m.close();
        flash(tr(t ? "mg.tpl.replaced" : "mg.tpl.saved", { n: name }));
      } catch (x) {
        // created meanwhile by someone else: same question, then replace
        if (/STRUCTURAL_CONFLICT|existe déjà|already exists/i.test(String(x.message || x)) && !t && window.confirm(tr("mg.tpl.replace.ask", { n: name }))) {
          try { await api("POST", "/manage/templates", Object.assign(body, { replace: true })); m.close(); flash(tr("mg.tpl.replaced", { n: name })); return; }
          catch (y) { x = y; }
        }
        m.q("#mg-tpls-err").textContent = String(x.message || x);
      }
    };
  }
  // the editor: name, description and the tree (projects: title, kind; items: kind, title, due offset)
  async function editTemplateDialog(tid, onSaved) {
    let tpl;
    try { tpl = (await api("GET", `/manage/templates/${encodeURIComponent(tid)}`)).template; } catch (x) { flash(String(x.message || x), true); return; }
    const tree = JSON.parse(JSON.stringify(tpl.structure));
    const m = openModal(`<form id="mg-tple-form" autocomplete="off" class="mg-modal-form">
        <h3>${h(tr("mg.tpl.edit.title"))}</h3>
        <label class="mg-field"><span>${h(tr("mg.tpl.name"))}</span><input type="text" id="mg-tple-n" maxlength="120" required value="${h(tpl.name)}"></label>
        <label class="mg-field"><span>${h(tr("mg.tpl.desc"))}</span><textarea id="mg-tple-d" rows="2" maxlength="4000">${h(tpl.description)}</textarea></label>
        <div class="mg-field"><span>${h(tr("mg.tpl.struct"))}</span><div class="mg-tpl-tree" id="mg-tple-tree"></div></div>
        <p class="mg-msg err" id="mg-tple-err"></p>
        <div class="mg-actions"><button type="submit" class="primary">${h(tr("mg.tpl.ok"))}</button>
          <button type="button" class="mg-btn" id="mg-tple-cancel">${h(tr("mg.tpl.cancel"))}</button></div></form>`, true);
    m.q("#mg-tple-cancel").onclick = m.close;
    const kinds = ["milestone", "task", "deliverable"];
    const nodeHtml = (n, path) => `<div class="mg-tn" data-path="${path}">
        <div class="mg-tn-row"><input type="text" class="mg-tn-t" maxlength="120" value="${h(n.title)}">
          <select class="mg-tn-k" title="${h(tr("mg.f.ptype"))}">${DTYPES.map((v) => `<option value="${v}"${(n.fields && n.fields.twin ? "twin" : n.fields && n.fields.see ? "see" : n.type === "design" ? "design" : "manage") === v ? " selected" : ""}>${h(dtypeLabel(v))}</option>`).join("")}</select>
          <button type="button" class="mg-btn small" data-addsub>${h(tr("mg.tpl.addSub"))}</button>
          <button type="button" class="mg-btn small" data-additem>${h(tr("mg.tpl.addItem"))}</button>
          ${path ? `<button type="button" class="mg-x" data-rmnode title="${h(tr("mg.tpl.rmNode"))}" aria-label="${h(tr("mg.tpl.rmNode"))}">×</button>` : ""}</div>
        ${(n.items || []).length ? `<div class="mg-tn-items">${n.items.map((it, i) => `<div class="mg-tn-it" data-i="${i}">
            <select class="mg-ti-k">${kinds.map((k) => `<option value="${k}"${it.kind === k ? " selected" : ""}>${h(tr("mg.tpl.k." + k))}</option>`).join("")}</select>
            <input type="text" class="mg-ti-t" maxlength="2000" value="${h(it.title)}">
            <label class="mg-ti-o" title="${h(tr("mg.tpl.offset.tip"))}">${h(tr("mg.tpl.offset"))}<input type="number" class="mg-ti-d" step="1" value="${it.due_offset == null ? "" : h(it.due_offset)}"></label>
            <button type="button" class="mg-x" data-rmitem title="${h(tr("mg.tpl.rmItem"))}" aria-label="${h(tr("mg.tpl.rmItem"))}">×</button></div>`).join("")}</div>` : ""}
        ${(n.children || []).length ? `<div class="mg-tn-kids">${n.children.map((c, i) => nodeHtml(c, path ? `${path}.${i}` : String(i))).join("")}</div>` : ""}</div>`;
    const at = (path) => (path === "" ? tree : path.split(".").reduce((n, i) => n.children[+i], tree));
    const draw = () => {
      const box = m.q("#mg-tple-tree");
      box.innerHTML = nodeHtml(tree, "");
      box.querySelectorAll(".mg-tn").forEach((el) => {
        const path = el.dataset.path, n = at(path), row = el.querySelector(":scope > .mg-tn-row");
        row.querySelector(".mg-tn-t").oninput = (e) => { n.title = e.target.value; };
        row.querySelector(".mg-tn-k").onchange = (e) => {
          const v = e.target.value;
          n.fields = n.fields || {};
          n.type = v === "design" ? "design" : "manage";
          if (v === "twin") n.fields.twin = "1"; else delete n.fields.twin;
          if (v === "see") n.fields.see = "1"; else delete n.fields.see;
        };
        row.querySelector("[data-addsub]").onclick = () => { (n.children = n.children || []).push({ title: tr("mg.tpl.newSub"), type: "manage", fields: {}, items: [], children: [] }); draw(); };
        row.querySelector("[data-additem]").onclick = () => { (n.items = n.items || []).push({ kind: "task", title: tr("mg.tpl.newItem") }); draw(); };
        const rm = row.querySelector("[data-rmnode]");
        if (rm) rm.onclick = () => { const parts = path.split("."), i = +parts.pop(); at(parts.join(".")).children.splice(i, 1); draw(); };
        el.querySelectorAll(":scope > .mg-tn-items > .mg-tn-it").forEach((r) => {
          const it = n.items[+r.dataset.i];
          r.querySelector(".mg-ti-k").onchange = (e) => { it.kind = e.target.value; if (it.kind !== "task") delete it.milestone; if (it.kind !== "deliverable") delete it.type; };
          r.querySelector(".mg-ti-t").oninput = (e) => { it.title = e.target.value; };
          r.querySelector(".mg-ti-d").oninput = (e) => { const v = e.target.value.trim(); if (v === "") delete it.due_offset; else it.due_offset = Math.round(Number(v)) || 0; };
          r.querySelector("[data-rmitem]").onclick = () => { n.items.splice(+r.dataset.i, 1); draw(); };
        });
      });
    };
    draw();
    m.q("#mg-tple-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await api("POST", `/manage/templates/${encodeURIComponent(tid)}`,
          { name: m.q("#mg-tple-n").value.trim(), description: m.q("#mg-tple-d").value, structure: tree });
        m.close();
        flash(tr("mg.tpl.updated"));
        if (onSaved) onSaved();
      } catch (x) { m.q("#mg-tple-err").textContent = String(x.message || x); }
    };
  }

  function parentOptions(pid, current) {
    const tree = projectTree(), banned = pid ? tree.descendants(pid) : new Set();
    if (pid) banned.add(pid);
    const out = [`<option value="">${h(tr("mg.parent.none"))}</option>`];
    const walk = (p, depth) => {
      if (banned.has(p.id) || p.archived) return;
      out.push(`<option value="${h(p.id)}"${p.id === current ? " selected" : ""}>${"\u00a0\u00a0".repeat(depth)}${h(p.title)}</option>`);
      tree.kids(p.id).forEach((c) => walk(c, depth + 1));
    };
    tree.roots.forEach((p) => walk(p, 0));
    return out.join("");
  }

  // delete from the dashboard, as in EtapX Schematic: to the recycle bin (restorable); from the
  // recycle bin: permanently. Both after a confirmation.
  // the sub-projects of a project, at every level, read from the full list (in the bin or not)
  async function subProjectsOf(pid) {
    let all = st.projects || [];
    try { all = (await api("GET", "/manage/dashboard?archived=1")).projects || all; } catch (e) { /* the list on screen */ }
    const kids = new Map();
    for (const x of all) if (x.parent_id && x.parent_id !== x.id) { if (!kids.has(x.parent_id)) kids.set(x.parent_id, []); kids.get(x.parent_id).push(x); }
    const out = [], seen = new Set([pid]), stack = [pid];
    while (stack.length) for (const c of kids.get(stack.pop()) || []) if (!seen.has(c.id)) { seen.add(c.id); out.push(c); stack.push(c.id); }
    return out;
  }
  // delete a project together with its sub-projects, after the user's confirmation:
  // to the recycle bin (an active project), or for good (one already in the bin)
  async function deleteTree(p, purge) {
    const subs = (await subProjectsOf(p.id)).filter((x) => purge || !x.archived);
    const ask = subs.length
      ? tr(purge ? "mg.purge.subs.ask" : "mg.del.subs.ask", { t: p.title, n: subs.length })
      : (purge ? tr("mg.p.purge.ask", { t: p.title }) : tr("project.confirmArchive", { title: p.title }));
    if (!window.confirm(ask)) return false;
    // the deepest first, the project itself last
    for (const x of subs.reverse().concat([p])) {
      try { await api("DELETE", `/projects/${encodeURIComponent(x.id)}${purge ? "?permanent=1" : ""}`); } catch (e) { flash(String(e.message || e), true); return null; }
      await syncDesign(x.id);
    }
    return true;
  }
  async function deleteProject(p) {
    if (!p) return;
    const purge = p.archived;
    const done = await deleteTree(p, purge);
    if (done === false) return;
    if (done === null) { await loadDashboard(); renderDashboard(); return; }
    await loadDashboard();
    renderDashboard();
    flash(tr(purge ? "mg.p.purged" : "mg.p.archived"));
  }
  function versionCell(v, typed) {
    if (!v) return typed ? `<span class="mg-ver">${h(typed)}</span>` : '<span class="mg-dim">—</span>';
    return `<span class="mg-ver">${h(v.label)}</span>${v.changed_since ? ` <small class="mg-warn" title="${h(tr("mg.v.changed", { v: v.label }))}">${h(tr("mg.v.changedShort"))}</small>` : ""}`;
  }
  // EtapX Schematic opens the given project (the module switcher asks projectId() when leaving)
  // only an EtapX Schematic project opens in the editor (a management project has no schematic)
  function isDesignProject(pid) {
    if (!pid) return false;
    const p = (st.projects || []).find((x) => x.id === pid) || (st.data && st.data.project.id === pid ? st.data.project : null);
    return !p || p.type !== "manage";
  }
  // a digital twin project: EtapX 3DInsight opens on its 3D models (or ready to import one into it)
  function openInInsight(pid) {
    if (!pid || !window.electraSetModule) return;
    if (window.electraInsight && window.electraInsight.showProject) window.electraInsight.showProject(pid);
    window.electraSetModule("insight");
  }
  function openInDesign(pid) {
    if (!isDesignProject(pid)) return;
    st.openPid = pid;
    if (window.electraSetModule) window.electraSetModule("design");
  }
  // keep EtapX Schematic's project list / explorer in step after a create / delete / restore here
  async function syncDesign(removedPid) {
    try {
      if (typeof state !== "undefined" && removedPid && state.projectId === removedPid) {
        state.projectId = null; state.diagramId = null;
        if (typeof refreshProjectList === "function") await refreshProjectList();
        if (!state.projectId && typeof refreshDiagram === "function") await refreshDiagram();
      }
      if (typeof loadExplorer === "function") await loadExplorer();
      if (typeof refreshProjectSelect === "function") await refreshProjectSelect();
    } catch (e) { /* the editor refreshes itself when shown */ }
  }
  async function reloadDesignIfOpen(pid) {
    if (typeof state !== "undefined" && state.projectId === pid && typeof openProject === "function") {
      try { await openProject(pid); } catch (e) { /* idem */ }
    }
  }
  $("mg-search").addEventListener("input", (e) => { st.q = e.target.value; renderDashboard(); });
  function showColsPop(show) {
    const pop = $("mg-cols-pop");
    pop.hidden = !show;
    $("mg-cols").setAttribute("aria-expanded", String(show));
    if (show) renderColsPop();
  }
  $("mg-cols").addEventListener("click", (e) => { e.stopPropagation(); showColsPop($("mg-cols-pop").hidden); });
  document.addEventListener("click", (e) => { if (!$("mg-cols-pop").hidden && !e.target.closest(".mg-cols-wrap")) showColsPop(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("mg-cols-pop").hidden) showColsPop(false); });
  $("mg-filter").addEventListener("change", (e) => { st.filter = e.target.value; renderDashboard(); });
  $("mg-arch").addEventListener("change", async (e) => { st.archived = e.target.checked; await loadDashboard(); renderDashboard(); });
  const saveOrigin = () => { try { localStorage.setItem(ORIGIN_KEY, JSON.stringify({ mine: st.showMine, shared: st.showShared })); } catch (x) { /* this session only */ } };
  $("mg-own-mine").addEventListener("change", (e) => { st.showMine = e.target.checked; saveOrigin(); renderDashboard(); });
  $("mg-own-shared").addEventListener("change", (e) => { st.showShared = e.target.checked; saveOrigin(); renderDashboard(); });
  $("mg-new").addEventListener("click", () => newProjectDialog(""));
  $("mg-tpl").addEventListener("click", () => templatesDialog());
  // a state changed (here or in another module) / lifecycles edited: re-read what is shown
  document.addEventListener("electra:lifecycle", async () => {
    if (view.hidden) return;
    try {
      if (onSheet()) await refresh(st.msg);
      else { await loadDashboard(); renderDashboard(); }
    } catch (e) { /* shown at the next action */ }
  });
  $("mg-fold-all").addEventListener("click", () => {
    const tree = projectTree();
    for (const p of st.projects || []) if (tree.kids(p.id).length) st.collapsed.add(p.id);
    saveFold();
  });
  $("mg-unfold-all").addEventListener("click", () => { st.collapsed.clear(); saveFold(); });
  $("mg-ai-toggle-d").addEventListener("click", () => openAI(!st.aiOpen));  // the panel (tabs: AI assistant | Inspector)
  document.querySelectorAll("#mg-ai-dock-d [data-dtab]").forEach((t) => { t.addEventListener("click", () => { st.dashTab = t.dataset.dtab; syncDashDock(); }); });
  $("mg-ai-close-d").addEventListener("click", () => openAI(false));
  // a project created or imported (here, or in EtapX Schematic): Manage shows its sheet
  document.addEventListener("electra:project-created", async (e) => {
    if (view.hidden || !e.detail || !e.detail.id) return;
    const msg = e.detail.how === "import" && st.importing ? tr("mg.imported", { name: st.importing }) : tr("mg.created");
    if ((st.pendingParent || st.pendingCategory || st.pendingCode || st.pendingTwin) && e.detail.how === "new") {  // made with the editor's wizard: parent and type from Manage
      const meta = {};
      if (st.pendingParent) meta.parent_id = st.pendingParent;
      if (st.pendingCategory) meta.category = st.pendingCategory;
      if (st.pendingCode) meta.code = st.pendingCode;
      if (st.pendingTwin) meta.twin = "1";
      try { await api("POST", `/manage/projects/${encodeURIComponent(e.detail.id)}/meta`, meta); } catch (x) { /* shown at the top level */ }
    }
    st.pendingParent = null; st.pendingCategory = null; st.pendingCode = null; st.pendingTwin = null;
    await loadDashboard();
    st.tab = "subs"; showPropsDock();
    await openSheet(e.detail.id);
    flash(msg);
  });
  $("mg-empty-bin").addEventListener("click", async () => {
    const bin = (st.projects || []).filter((p) => p.archived);
    if (!bin.length || !window.confirm(tr("mg.emptyBin.ask", { n: bin.length }))) return;
    let n = 0, err = null;
    for (const p of bin) {
      try { await api("DELETE", `/projects/${encodeURIComponent(p.id)}?permanent=1`); n++; } catch (x) { err = x; }
    }
    await syncDesign();
    await loadDashboard();
    renderDashboard();
    flash(err ? String(err.message || err) : tr("mg.emptyBin.done", { n }), !!err);
  });

  // ---- project sheet -----------------------------------------------------------------------------
  // ---- the organisations and people a project of mine is shared with (its own shares + its parents' « with sub-projects »)
  function shareOutHtml(list) {
    if (!list.length) return "";
    const groups = new Map();
    for (const s of list) {
      const o = s.grantee.org, key = o ? o.code : "";
      if (!groups.has(key)) groups.set(key, { org: o, people: [] });
      groups.get(key).people.push(s);
    }
    const day = (ts) => (ts ? new Date(ts * 1000).toLocaleDateString(lang()) : "");
    const person = (s) => `<span class="mg-so-p${s.status !== "active" ? " off" : ""}" title="${h(s.grantee.email)}"><b>${h(s.grantee.name || s.grantee.email)}</b>`
      + `<small>${h(tr("mg.sh.r." + s.role))}${s.status === "pending" || s.status === "invite_expired" ? " · " + h(tr("mg.so.pending")) : s.status === "expired" ? " · " + h(tr("mg.so.expired")) : ""}`
      + `${s.expires_at && s.status === "active" ? " · " + h(tr("mg.so.until", { d: day(s.expires_at) })) : ""}${s.inherited_from ? " · " + h(tr("mg.so.via", { p: s.inherited_from.title })) : ""}</small></span>`;
    const orgs = [...groups.values()].sort((a, b) => (!a.org) - (!b.org) || String(a.org && a.org.name).localeCompare(String(b.org && b.org.name)));
    return `<div class="mg-so-head">${SHR_SVG}<strong>${h(tr("mg.so.title"))}</strong><span class="mg-dim">${h(tr("mg.so.count", { n: list.length, o: orgs.filter((g) => g.org).length }))}</span>
      ${window.electraShare && window.electraShare.available() ? `<button type="button" class="mg-btn" id="mg-so-manage">${h(tr("mg.so.manage"))}</button>` : ""}</div>
      <div class="mg-so-groups">${orgs.map((g) => `<div class="mg-so-g"><span class="mg-so-org">${g.org ? `${h(g.org.name)} <small>${h(g.org.code)}</small>` : h(tr("mg.so.ext"))}</span>
        <span class="mg-so-ps">${g.people.map(person).join("")}</span></div>`).join("")}</div>`;
  }
  async function loadSharesOut(pid, title) {
    const box = $("mg-shareout");
    if (!box || !window.ELECTRA_SESSION || window.ELECTRA_SESSION.guest) return;
    let list = [];
    try {
      const r = await api("GET", `/shares?project_id=${encodeURIComponent(pid)}&effective=1`);
      list = (r.shares || []).filter((s) => s.status !== "revoked");
    } catch (e) { return; }  // no right to see the shares
    st.sharesOut = { pid, list };
    const b = $("mg-shareout");
    if (!b || st.pid !== pid) return;
    b.innerHTML = shareOutHtml(list);
    b.hidden = !list.length;
    const m = $("mg-so-manage");
    if (m) m.onclick = () => window.electraShare.open(pid, title, { onClose: () => loadSharesOut(pid, title) });
  }

  async function openSheet(pid) {
    if (pid !== st.pid) st.props = null;
    if (pid !== st.pid) st.dockTab = "props";  // a project chosen: its sheet (Inspector) shows in the right panel
    st.pid = pid;
    st.msg = "";
    $("mg-dash").hidden = true;
    $("mg-sheet").hidden = false;
    $("mg-sheet").innerHTML = `<p class="hint">${h(tr("mg.loading"))}</p>`;
    await loadSheet();
    renderSheet();
  }
  async function loadSheet() {
    // the project list too: breadcrumb, sub-projects and possible parents come from it
    const [data] = await Promise.all([api("GET", `/manage/projects/${encodeURIComponent(st.pid)}`), loadDashboard().catch(() => null)]);
    st.data = data;
  }
  async function closeSheet() {
    unmountAI();
    st.pid = null; st.data = null; st.props = null;
    $("mg-sheet").hidden = true;
    $("mg-dash").hidden = false;
    await loadDashboard();
    renderDashboard();
  }
  const items = (kind) => ((st.data && st.data.items) || []).filter((i) => i.kind === kind);

  function renderSheet() {
    const box = $("mg-sheet");
    if (!st.data) return;
    const p = st.data.project, m = p.meta, design = p.type !== "manage", d = design && p.model ? p.model.drc : null;
    const tree = projectTree(), kids = tree.kids(p.id), path = tree.ancestors(p.id);
    // a management project has no schematic: no versions, no change history of the model
    // (the project's properties — the former « Sheet » tab — are in the side panel, beside the AI assistant)
    const tabs = design ? ["subs", "versions", "tasks", "miles", "dels", "history"] : ["subs", "tasks", "miles", "dels"];
    if (!tabs.includes(st.tab)) st.tab = tabs[0];
    const counts = { subs: kids.length, versions: items("version").length, tasks: p.tasks.open, miles: items("milestone").length, dels: p.deliverables.total, history: st.data.history.length };
    const v = design ? p.version : null;
    const shr = sharedOf(p.id);  // a project of another organisation, shared with me
    unmountAI();  // the panel survives the re-render
    box.classList.toggle("ai-on", !!st.aiOpen);
    box.innerHTML = `<div class="mg-sheet-main">${path.length ? `<nav class="mg-crumbs" aria-label="${h(tr("mg.f.parent"))}">${path.map((a) =>
        `<a href="#" data-goto="${h(a.id)}">${h(a.title)}</a><span aria-hidden="true">›</span>`).join("")}<span>${h(p.title)}</span></nav>` : ""}
      <header class="mg-sheet-head">
        <button type="button" class="mg-back" id="mg-back">← ${h(tr("mg.back"))}</button>
        <div class="mg-sheet-title">${m.code ? `<span class="mg-code big">${h(m.code)}</span>` : ""}<h2 id="mg-title-h">${h(p.title)}</h2>${shr ? shChip(shr, true) : `<button type="button" class="mg-x mg-ren" id="mg-ren"
          title="${h(tr("mg.rename"))}" aria-label="${h(tr("mg.rename"))}">✎</button>`}${projStatus(p)}${typeChips(p)}${!v && m.version ? `<span class="mg-ver big">${h(tr("mg.k.version"))} ${h(m.version)}</span>` : ""}${v ? `<span class="mg-ver big">${h(tr("mg.k.version"))} ${h(v.label)}</span>` : ""}</div>
        <button type="button" class="mg-btn mg-ai-btn${st.aiOpen ? " on" : ""}" id="mg-ai-toggle" aria-pressed="${!!st.aiOpen}"
          title="${h(tr(st.aiOpen ? "mg.ai.close" : "mg.ai.tip"))}">${AI_BRAND}</button>
        ${p.archived || p.parent_id || typeof window.electraRawSync !== "function" ? "" : `<button type="button" class="mg-btn" id="mg-rawsync" title="${h(tr("mg.sync.tip"))}">⇄ ${h(tr("mg.sync.btn"))}</button>`}
        ${p.archived || shr ? "" : `<button type="button" class="mg-btn" id="mg-save-tpl" title="${h(tr("mg.tpl.save.tip"))}">${h(tr("mg.tpl.save"))}</button>`}
        ${p.archived || shr || !(window.electraShare && window.electraShare.available()) ? "" : `<button type="button" class="mg-btn" id="mg-share" title="${h(window.electraShare.tip())}">${h(window.electraShare.label())}</button>`}
        ${p.archived || !isSee(p) ? "" : `<button type="button" class="mg-btn mg-opensee-btn" id="mg-open-see">${SEE_SVG}<span>${h(tr("mg.see.open"))}</span></button>`}
        ${p.archived || !isTwin(p) ? "" : `<button type="button" class="mg-btn mg-open3d-btn" id="mg-open-3d"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.8l8 4.6v9.2l-8 4.6-8-4.6V7.4z"/><path d="M4 7.4l8 4.6 8-4.6M12 12v9.2"/></svg><span>${h(tr("mg.twin.open"))}</span></button>`}
        ${p.archived || !design ? "" : `<button type="button" class="mg-btn" id="mg-open-design">${h(tr("mg.openDesign"))}</button>`}
      </header>${shr ? "" : `<section class="mg-shareout" id="mg-shareout"${st.sharesOut && st.sharesOut.pid === p.id && st.sharesOut.list.length ? "" : " hidden"}>${st.sharesOut && st.sharesOut.pid === p.id ? shareOutHtml(st.sharesOut.list) : ""}</section>`}${shr ? `<p class="mg-shbanner">${SHR_SVG}<span>${h(tr("mg.sh.banner", { org: shr.org.name, role: tr("mg.sh.r." + shr.role) }))}</span></p>` : ""}
      <div class="mg-lc-box" id="mg-lc-box" hidden></div>
      <div class="mg-kpis">
        ${design ? kpi(tr("mg.k.version"), v ? v.label : tr("mg.k.noVersion"), v ? (v.changed_since ? tr("mg.v.changed", { v: v.label }) : tr("mg.k.upToDate")) : "", v && v.changed_since ? "warn" : "") : ""}
        ${design ? kpi(tr("mg.k.folios"), p.model.folios) + kpi(tr("mg.k.devices"), p.model.devices)
          + kpi(tr("mg.k.drc"), d.error + d.warning, tr("mg.k.drcDetail", { e: d.error, w: d.warning }), d.error ? "bad" : d.warning ? "warn" : "") : ""}
        ${kpi(tr("mg.k.tasks"), p.tasks.open, p.tasks.overdue ? tr("mg.k.late", { n: p.tasks.overdue }) : "", p.tasks.overdue ? "bad" : "")}
        ${kpi(tr("mg.k.dels"), `${p.deliverables.issued}/${p.deliverables.total}`)}
        ${kids.length ? (() => { const sm = tree.sum(p.id); return kpi(tr("mg.tab.subs"), kids.length, `Σ ${tr("mg.k.tasks").toLowerCase()} ${sm.tasks.open}${sm.tasks.overdue ? " · " + tr("mg.k.late", { n: sm.tasks.overdue }) : ""}`, sm.tasks.overdue ? "bad" : ""); })() : ""}
        ${design ? kpi(tr("mg.k.revs"), p.revisions) : ""}
      </div>
      <nav class="mg-tabs" role="tablist">${tabs.map((tb) => `<button type="button" role="tab" class="mg-tab${tb === st.tab ? " on" : ""}" data-tab="${tb}"
        aria-selected="${tb === st.tab}">${h(tr("mg.tab." + tb))}${counts[tb] ? `<em>${counts[tb]}</em>` : ""}</button>`).join("")}</nav>
      <p class="mg-msg" id="mg-msg" role="status">${h(st.msg)}</p>
      <div class="mg-pane" id="mg-pane"></div></div>
      <aside class="mg-ai-dock" id="mg-ai-dock" aria-label="${h(tr("mg.ai"))}"${st.aiOpen ? "" : " hidden"}>
        <div class="mg-ai-grip" id="mg-ai-grip" role="separator" aria-orientation="vertical" title="${h(tr("mg.ai.resize"))}"></div>
        <header><nav class="mg-dock-tabs" role="tablist">
          <button type="button" role="tab" class="mg-dock-tab${st.dockTab === "ai" ? " on" : ""}" data-dock="ai" aria-selected="${st.dockTab === "ai"}">${AI_BRAND}</button>
          <button type="button" role="tab" class="mg-dock-tab${st.dockTab === "props" ? " on" : ""}" data-dock="props" aria-selected="${st.dockTab === "props"}">${h(tr("tab.inspector"))}</button></nav>
          <button type="button" class="mg-x" id="mg-ai-close" title="${h(tr("mg.ai.close"))}" aria-label="${h(tr("mg.ai.close"))}">×</button></header>
        <div class="mg-props" id="mg-props"${st.dockTab === "props" ? "" : " hidden"}></div>
        <div class="mg-props mg-peek" id="mg-peek" hidden></div>
        <div class="mg-ai-slot" id="mg-ai-slot"${st.dockTab === "ai" ? "" : " hidden"}></div></aside>`;
    $("mg-back").onclick = closeSheet;
    box.querySelectorAll("[data-goto]").forEach((a) => { a.onclick = (e) => { e.preventDefault(); openSheet(a.dataset.goto); }; });
    $("mg-ai-toggle").onclick = () => openAI(!st.aiOpen);  // the side panel (tabs: AI assistant | Inspector)
    box.querySelectorAll("[data-dock]").forEach((b) => { b.onclick = () => dockTab(b.dataset.dock); });
    if ($("mg-ren")) $("mg-ren").onclick = () => {
      const h2 = $("mg-title-h"), old = p.title;
      const inp = document.createElement("input");
      inp.type = "text"; inp.id = "mg-ren-input"; inp.className = "mg-ren-input"; inp.maxLength = 120; inp.value = old;
      inp.setAttribute("aria-label", tr("mg.rename"));
      h2.replaceWith(inp);
      $("mg-ren").hidden = true;
      inp.focus(); inp.select();
      let done = false;
      const finish = async (save) => {
        if (done) return;
        done = true;
        const title = inp.value.trim();
        if (!save || !title || title === old) { if (save && !title) flash(tr("mg.rename.empty"), true); renderSheet(); return; }
        guarded(() => renameProject(st.pid, title), tr("mg.renamed"));
      };
      inp.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); finish(true); } else if (e.key === "Escape") { e.preventDefault(); finish(false); } };
      inp.onblur = () => finish(true);
    };
    $("mg-ai-close").onclick = () => openAI(false);
    wireAIGrip();
    if ($("mg-open-design")) $("mg-open-design").onclick = () => openInDesign(st.pid);
    if ($("mg-open-3d")) $("mg-open-3d").onclick = () => openInInsight(st.pid);
    if ($("mg-open-see")) $("mg-open-see").onclick = () => openSeeViewer(st.pid);
    if (window.electraLifecycle && p.lifecycle && !p.archived) window.electraLifecycle.mount($("mg-lc-box"), `project:${st.pid}`, {});
    const head_ = document.querySelector("#mg-sheet .mg-sheet-title");
    if (head_) wireDtLaunch(head_);
    if ($("mg-save-tpl")) $("mg-save-tpl").onclick = () => saveTemplateDialog(st.pid, p.title);
    // the synchronisation of the raw data of the whole tree: on the top-level project, in its header (always in sight)
    if ($("mg-rawsync")) $("mg-rawsync").onclick = () => window.electraRawSync(st.pid);
    if ($("mg-share")) $("mg-share").onclick = () => window.electraShare.open(st.pid, p.title, { onClose: () => loadSharesOut(p.id, p.title) });  // other organisations (share.js)
    if (!shr) loadSharesOut(p.id, p.title);
    box.querySelectorAll("[data-tab]").forEach((b) => { b.onclick = () => { st.tab = b.dataset.tab; st.msg = ""; renderSheet(); }; });
    ({ subs: paneSubs, versions: paneVersions, tasks: paneTasks, miles: paneMiles, dels: paneDels, history: paneHistory })[st.tab]();
    if (st.aiOpen && st.dockTab === "props") paneSheet();
    if (st.aiOpen) mountAI();
  }
  // ---- the AI assistant, docked beside the sheet: the editor's own panel (#panel-assistant) is moved
  // here while the sheet shows, then put back -- one conversation, same engine, files and voice
  const AI_KEY = "electra.manage.ai";
  // the same name as the editor's tab: "etap AI assistant", etap in the brand red
  const AI_BRAND = '<em class="mg-etap">etap</em> AI assistant';
  try { st.aiOpen = localStorage.getItem(AI_KEY) === "1"; } catch (e) { st.aiOpen = false; }
  let aiHome = null;
  const onSheet = () => !!(st.pid && !$("mg-sheet").hidden);
  const aiHostObj = {
    get module() { return onSheet() ? "manage" : "manage_portfolio"; },  // a project sheet, or the dashboard (every project)
    projectId: () => (onSheet() ? st.pid : null),
    welcome: () => tr(onSheet() ? "mg.ai.welcome" : "mg.ai.welcome.pf"),
    analyzeDoc: (id) => analyzeDoc(((st.data && st.data.documents) || []).find((d) => d.id === id)),
    suggestions: () => (onSheet() ? ["mg.ai.sug.summary", "mg.ai.sug.late", "mg.ai.sug.plan", "mg.ai.sug.version"]
      : ["mg.ai.sug.pf.summary", "mg.ai.sug.pf.late", "mg.ai.sug.pf.soon"]).map((k) => tr(k)),
    afterTurn: async (turn) => {
      if (!onSheet()) { await loadDashboard(); renderDashboard(); return; }
      if ((turn.committed || []).length && st.pid) await refresh(st.msg);
    },
    afterDecide: async (p, approved) => {
      if (!approved) return;
      if (!onSheet()) {  // a change applied from the dashboard (the assistant opened a project)
        await reloadDesignIfOpen(p.project_id);
        await loadDashboard(); renderDashboard(); flash(tr("mg.ai.applied"));
        return;
      }
      await reloadDesignIfOpen(st.pid);
      await refresh(tr("mg.ai.applied"));
    },
  };
  function mountAI() {
    const panel = document.getElementById("panel-assistant"), slot = onSheet() ? $("mg-ai-slot") : $("mg-ai-slot-d");
    if (!panel || !slot || (!onSheet() && $("mg-dash").hidden)) return;
    if (!aiHome) aiHome = { parent: panel.parentNode, next: panel.nextSibling };
    slot.appendChild(panel);
    panel.classList.add("mg-docked");
    window.aiHost = aiHostObj;
    aiTexts();
    if (typeof window.aiUseProject === "function") window.aiUseProject(onSheet() ? st.pid : null);
    if (typeof window.aiDashboardRefresh === "function") window.aiDashboardRefresh();
  }
  function unmountAI() {
    const panel = document.getElementById("panel-assistant");
    if (!aiHome || !panel) return;
    aiHome.parent.insertBefore(panel, aiHome.next && aiHome.next.parentNode === aiHome.parent ? aiHome.next : null);
    panel.classList.remove("mg-docked");
    aiHome = null;
    if (window.aiHost === aiHostObj) window.aiHost = null;
    aiTexts();
    if (typeof window.aiDashboardRefresh === "function") window.aiDashboardRefresh();
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* editor not ready */ } }
  }
  // welcome message and input hint follow the host (Manage) or the editor
  function aiTexts() {
    const mg = window.aiHost === aiHostObj;
    const w = document.querySelector("#panel-assistant .ai-welcome"), i = document.getElementById("ai-input");
    if (w) w.textContent = mg ? aiHostObj.welcome() : tr("ai.welcome");
    if (i) i.placeholder = tr(mg ? "mg.ai.ph" : "ai.input.ph");
  }
  // the assistant column is resizable: drag its left edge (remembered), double-click for the default
  const AI_W_KEY = "electra.manage.aiWidth", AI_W0 = 360;
  let aiWidth = AI_W0;
  try { aiWidth = Number(localStorage.getItem(AI_W_KEY)) || AI_W0; } catch (e) { /* default */ }
  const clampAI = (w) => {
    const box = onSheet() ? $("mg-sheet") : $("mg-dash");
    const total = (box && box.clientWidth) || window.innerWidth;
    return Math.round(Math.max(300, Math.min(w, Math.max(300, total - 480), 1000)));
  };
  function applyAIWidth() { for (const id of ["mg-sheet", "mg-dash"]) { const b = $(id); if (b) b.style.setProperty("--mg-ai-w", clampAI(aiWidth) + "px"); } }
  function wireAIGrip(gripId) {
    applyAIWidth();
    const grip = $(gripId || "mg-ai-grip");
    if (!grip) return;
    grip.onpointerdown = (e) => {
      e.preventDefault();
      grip.setPointerCapture(e.pointerId);
      const x0 = e.clientX, w0 = clampAI(aiWidth);
      document.body.classList.add("mg-resizing");
      grip.onpointermove = (m) => { aiWidth = clampAI(w0 + (x0 - m.clientX)); applyAIWidth(); };
      grip.onpointerup = grip.onpointercancel = () => {
        grip.onpointermove = grip.onpointerup = grip.onpointercancel = null;
        document.body.classList.remove("mg-resizing");
        try { localStorage.setItem(AI_W_KEY, String(aiWidth)); } catch (x) { /* this session only */ }
      };
    };
    grip.ondblclick = () => { aiWidth = AI_W0; applyAIWidth(); try { localStorage.removeItem(AI_W_KEY); } catch (x) { /* ok */ } };
  }
  window.addEventListener("resize", () => { if (st.aiOpen) applyAIWidth(); });
  // the dashboard's dock: same panel, about every project
  function syncDashDock() {
    if ($("mg-dash").hidden) return;
    $("mg-dash").classList.toggle("ai-on", !!st.aiOpen);
    $("mg-ai-dock-d").hidden = !st.aiOpen;
    const b = $("mg-ai-toggle-d");
    b.classList.toggle("on", !!st.aiOpen);
    b.setAttribute("aria-pressed", st.aiOpen ? "true" : "false");
    b.title = tr(st.aiOpen ? "mg.ai.close" : "mg.ai.tip.pf");
    $("mg-ai-close-d").title = tr("mg.ai.close");
    $("mg-ai-grip-d").title = tr("mg.ai.resize");
    // two tabs, as on a project sheet: the AI assistant (first) and the Inspector (selected by default here)
    $("mg-dtab-props").textContent = tr("tab.inspector");
    $("mg-ai-slot-d").hidden = st.dashTab !== "ai";
    $("mg-insp-d").hidden = st.dashTab !== "props";
    document.querySelectorAll("#mg-ai-dock-d [data-dtab]").forEach((t) => { const on = t.dataset.dtab === st.dashTab; t.classList.toggle("on", on); t.setAttribute("aria-selected", on); });
    if (st.aiOpen && st.dashTab === "props") renderInspector();
    if (st.aiOpen) { mountAI(); wireAIGrip("mg-ai-grip-d"); } else unmountAI();
  }
  // ---- the Inspector of the dashboard (and of a sheet's sub-projects): the properties of the project under
  // the mouse (or the keyboard focus), read only; « Open the sheet » to change them
  st.dashTab = "props";
  st.inspPid = null;
  function peekHtml(p) {
    const dash = '<span class="mg-dim">—</span>';
    if (!p) return `<p class="hint">${h(tr("mg.insp.empty"))}</p>`;
    const m = p.meta || {}, tree = projectTree(), par = p.parent_id && tree.byId.get(p.parent_id);
    const row = (label, val) => `<div class="mg-pk-r"><span>${h(tr(label))}</span><div>${val || dash}</div></div>`;
    const nm = p.next_milestone, tk = p.tasks || { open: 0, total: 0, overdue: 0 }, dl = p.deliverables || { issued: 0, total: 0 };
    const v = p.version ? p.version.label : m.version;
    return `<div class="mg-pk-head">${m.code ? `<span class="mg-code">${h(m.code)}</span>` : ""}<strong>${h(p.title)}</strong>${shChip(p.shared)}${soChip(p.shares_out)}</div>
      <div class="mg-pk">${row("mg.f.status", projStatus(p))}${row("mg.f.client", h(m.client || ""))}${row("mg.f.affair", h(m.affair || ""))}
        ${row("mg.f.manager", h(m.manager || ""))}${row("mg.f.start", h(m.start_date ? fmtDate(m.start_date) : ""))}${row("mg.f.due", h(m.due_date ? fmtDate(m.due_date) : ""))}
        ${row("mg.f.category", h(catLabel(m.category)))}${row("mg.f.ptype", h(dtypeLabel(dataType(p))))}
        ${row("mg.f.parent", par ? h(par.title) : "")}${row("mg.f.env", p.env ? `<span class="mg-envchip">${h(p.env.code)}</span> ${h(p.env.name)}` : "")}
        ${row("mg.f.version", h(v || ""))}
        ${row("mg.c.tasks", `${tk.open}<span class="mg-dim">/${tk.total}</span>${tk.overdue ? ` <span class="mg-bad">⚠ ${tk.overdue}</span>` : ""}`)}
        ${row("mg.c.next", nm ? `${h(nm.title)} <small class="${nm.late ? "mg-bad" : "mg-dim"}">${h(fmtDate(nm.due_date))}</small>` : "")}
        ${row("mg.c.dels", dl.total ? `${dl.issued}<span class="mg-dim">/${dl.total}</span>` : "")}</div>
      ${(m.attributes || []).length ? `<div class="mg-pk-sec"><span>${h(tr("mg.attrs"))}</span>${m.attributes.map((a) => `<div class="mg-pk-r"><span>${h(a.name)}</span><div>${h(a.value || "")}</div></div>`).join("")}</div>` : ""}
      ${st.pid === p.id && onSheet() ? "" : `<div class="mg-pk-act"><button type="button" class="mg-btn" data-peekopen="${h(p.id)}">${h(tr("mg.insp.open"))}</button></div>`}`;
  }
  // the project's overview (rich text) as plain text, its paragraphs kept apart
  function descText(p) {
    const raw = p && p.meta && p.meta.description;
    if (!raw) return "";
    try {
      const html = String(raw).replace(/<br\s*\/?>/gi, "\n").replace(/<\/(p|div|li|h[1-6]|tr|blockquote)>/gi, "$&\n");
      return (new DOMParser().parseFromString(html, "text/html").body.textContent || "").replace(/\n{3,}/g, "\n\n").trim();
    } catch (e) { return ""; }
  }
  // a bubble with the overview, on hovering a project's row (dashboard, sub-projects)
  const descTip = document.createElement("div");
  descTip.className = "mg-desc-tip";
  descTip.hidden = true;
  document.body.appendChild(descTip);
  let tipTimer = null;
  function placeTip(e) {
    const pad = 14, w = descTip.offsetWidth, hh = descTip.offsetHeight;
    let x = e.clientX + pad, y = e.clientY + pad;
    if (x + w > window.innerWidth - 8) x = Math.max(8, e.clientX - w - pad);
    if (y + hh > window.innerHeight - 8) y = Math.max(8, e.clientY - hh - pad);
    descTip.style.left = x + "px"; descTip.style.top = y + "px";
  }
  function wireDescTip(row, pid) {
    let last = null;
    row.addEventListener("mouseenter", (e) => {
      last = e;
      clearTimeout(tipTimer);
      const p = (st.projects || []).find((x) => x.id === pid), txt = descText(p);
      if (!txt) { descTip.hidden = true; return; }
      tipTimer = setTimeout(() => {
        descTip.innerHTML = `<strong>${h(tr("mg.f.desc"))}</strong><p>${h(txt.length > 900 ? txt.slice(0, 900) + "…" : txt)}</p>`;
        descTip.hidden = false;
        placeTip(last);
      }, 450);
    });
    row.addEventListener("mousemove", (e) => { last = e; if (!descTip.hidden) placeTip(e); });
    row.addEventListener("mouseleave", () => { clearTimeout(tipTimer); descTip.hidden = true; });
    row.addEventListener("click", () => { clearTimeout(tipTimer); descTip.hidden = true; });
  }
  function wirePeek(box) {
    box.querySelectorAll("[data-peekopen]").forEach((b) => { b.onclick = () => openSheet(b.dataset.peekopen); });
  }
  function renderInspector() {
    const box = $("mg-insp-d");
    if (!box || !st.projects) return;
    const ids = new Set(st.projects.map((x) => x.id));
    if (!st.inspPid || !ids.has(st.inspPid)) {  // nothing hovered yet: the project open in EtapX Schematic, or the first row
      const first = document.querySelector("#mg-table tr[data-pid]");
      st.inspPid = st.designPid && ids.has(st.designPid) ? st.designPid : first ? first.dataset.pid : null;
    }
    box.innerHTML = peekHtml(st.projects.find((x) => x.id === st.inspPid));
    wirePeek(box);
    document.querySelectorAll("#mg-table tr.insp").forEach((r) => r.classList.remove("insp"));
    const r = st.inspPid && document.querySelector(`#mg-table tr[data-pid="${CSS.escape(st.inspPid)}"]`);
    if (r) r.classList.add("insp");
  }
  function inspect(pid) {
    if (!pid || pid === st.inspPid) return;
    st.inspPid = pid;
    if (st.aiOpen && st.dashTab === "props" && !$("mg-dash").hidden) renderInspector();
  }

  // the sheet's side panel: two tabs, the project's properties (former « Sheet » tab) and the AI assistant
  const DOCK_KEY = "electra.manage.dockTab";
  st.dockTab = "ai";  // the AI assistant is always the first tab
  try { st.dockTab = localStorage.getItem(DOCK_KEY) === "props" ? "props" : "ai"; } catch (e) { /* default: the AI assistant */ }
  const PROPS_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>';
  function showPropsDock() { st.dockTab = "props"; st.aiOpen = true; }
  function dockTab(tab) {  // switch tab without re-drawing: a form being filled in keeps its values
    st.dockTab = tab === "ai" ? "ai" : "props";
    try { localStorage.setItem(DOCK_KEY, st.dockTab); } catch (e) { /* this session only */ }
    if (!$("mg-props")) return;
    $("mg-props").hidden = st.dockTab !== "props";
    $("mg-peek").hidden = true;
    $("mg-ai-slot").hidden = st.dockTab !== "ai";
    document.querySelectorAll("#mg-sheet [data-dock]").forEach((b) => { const on = b.dataset.dock === st.dockTab; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
    if (st.dockTab === "props" && !$("mg-props").firstChild) paneSheet();
    if (st.dockTab === "ai") { const i = document.getElementById("ai-input"); if (i) i.focus(); }
  }

  function openAI(open) {
    st.aiOpen = !!open;
    try { localStorage.setItem(AI_KEY, st.aiOpen ? "1" : "0"); } catch (e) { /* this session only */ }
    if (!onSheet()) { syncDashDock(); if (st.aiOpen) { const i = document.getElementById("ai-input"); if (i) i.focus(); } return; }
    if (st.pid && st.data) renderSheet();
    if (st.aiOpen) { const i = document.getElementById("ai-input"); if (i) i.focus(); }
  }

  function kpi(label, value, sub, cls) {
    return `<div class="mg-kpi ${cls || ""}"><span>${h(label)}</span><strong>${h(value)}</strong>${sub ? `<small>${h(sub)}</small>` : ""}</div>`;
  }
  async function refresh(msg) {
    await loadSheet();
    st.msg = msg ? String(msg) : "";  // a string, or an object whose text is known after the save (toString)
    renderSheet();
  }
  async function guarded(fn, okMsg) {
    try { await fn(); await refresh(okMsg); } catch (e) { flash(String(e.message || e), true); }
  }

  // properties
  function paneSheet() {
    const p = st.data.project, m = p.meta, pid = st.pid, pr = st.props, design = p.type !== "manage";
    const field = (k, label, type) => `<label class="mg-field"><span>${h(tr(label))}</span>${type === "area"
      ? `<textarea id="mg-f-${k}" rows="4" maxlength="2000">${h(m[k] || "")}</textarea>`
      : `<input type="${type || "text"}" id="mg-f-${k}" value="${h(m[k] || "")}" maxlength="120">`}</label>`;
    // the project title (EtapX Schematic's project property) and the project attributes, above the description
    const props = p.archived || !design ? "" : `
        <label class="mg-field wide"><span>${h(tr("mg.p.title"))}</span><input type="text" id="mg-p-title" maxlength="120"
          value="${h(pr ? pr.title : p.title)}"${pr ? "" : " disabled"}></label>`;
    // attribute names already used in the other projects, offered as suggestions
    const known = [...new Set((st.projects || []).flatMap((x) => (x.meta.attributes || []).map((a) => a.name)))].sort();
    const attrs = `<div class="mg-field wide mg-attrs"><span>${h(tr("mg.attrs"))}</span><small class="mg-dim">${h(tr("mg.attrs.help"))}</small>
        <div id="mg-attr-rows">${(m.attributes || []).map(attrRow).join("")}</div>
        ${p.archived ? "" : `<div><button type="button" class="mg-btn" id="mg-attr-add">${h(tr("mg.attr.add"))}</button></div>`}
        <datalist id="mg-attr-names">${known.map((n) => `<option value="${h(n)}">`).join("")}</datalist></div>`;
    $("mg-props").innerHTML = `<form class="mg-form" id="mg-form">
        ${field("code", "mg.f.code")}
        ${p.lifecycle ? `<div class="mg-field"><span>${h(tr("mg.f.status"))}</span><div class="mg-lc-ro">${lcChip(p.lifecycle)}</div></div>`
          : `<label class="mg-field"><span>${h(tr("mg.f.status"))}</span><select id="mg-f-status">${opts(STATUSES, m.status, "mg.st.")}</select></label>`}
        ${field("client", "mg.f.client")}${field("affair", "mg.f.affair")}${field("manager", "mg.f.manager")}
        ${field("start_date", "mg.f.start", "date")}${field("due_date", "mg.f.due", "date")}
        <label class="mg-field"><span>${h(tr("mg.f.category"))}</span>${catCombo("mg-f-category", catLabel(m.category))}</label>
        <label class="mg-field"><span>${h(tr("mg.f.ptype"))}</span><select id="mg-f-type">
          ${DTYPES.map((v) => `<option value="${v}"${dataType(p) === v ? " selected" : ""}>${h(dtypeLabel(v))}</option>`).join("")}</select></label>
        <label class="mg-field"><span>${h(tr("mg.f.parent"))}</span><select id="mg-f-parent"${sharedOf(pid) ? " disabled" : ""}>${parentOptions(pid, p.parent_id)}</select></label>
        <div class="mg-field mg-env" title="${h(tr("mg.env.tip"))}"><label for="mg-f-env">${h(tr("mg.f.env"))}</label>
          <select id="mg-f-env" disabled><option value="">${h(tr("mg.env.loading"))}</option></select>
          <label class="mg-env-subs" id="mg-f-env-subs-l" hidden><input type="checkbox" id="mg-f-env-subs"> <span id="mg-f-env-subs-t"></span></label>
          <small class="mg-dim" id="mg-f-env-diff" hidden></small></div>
        <label class="mg-field"><span>${h(tr("mg.f.version"))}</span><input type="text" id="mg-f-version" maxlength="20" value="${h(m.version || "")}"
          placeholder="${h(tr("mg.f.version.ph"))}"></label>
        ${props}
        <div class="mg-field wide"><span id="mg-f-description-l">${h(tr("mg.f.desc"))}</span>${richEditor(m.description || "", p.archived)}</div>
        ${attrs}
        <div class="mg-actions wide"><button type="submit" class="primary">${h(tr("mg.save"))}</button>
          ${p.archived || !design ? "" : `<button type="button" class="mg-btn" id="mg-p-clean" title="${h(tr("mg.p.clean.tip"))}">${h(tr("mg.p.clean"))}</button>`}</div></form>
      ${p.archived ? `<section class="mg-sec"><div class="mg-actions">
        <button type="button" class="mg-btn" id="mg-p-restore">${h(tr("mg.p.restore"))}</button>
        <button type="button" class="mg-btn danger" id="mg-p-purge">${h(tr("mg.p.purge"))}</button></div></section>` : ""}
      ${docsSection()}`;
    const on = (id, fn) => { const el = $(id); if (el) el.onclick = fn; };
    // restoring a project brings its sub-projects in the bin back with it
    on("mg-p-restore", () => guarded(async () => {
      const subs = (await subProjectsOf(pid)).filter((x) => x.archived);
      for (const x of [p].concat(subs)) await api("POST", `/projects/${encodeURIComponent(x.id)}/restore`, {});
      await syncDesign();
    }, tr("mg.p.restored")));
    on("mg-p-purge", async () => {
      const done = await deleteTree(p, true);
      if (done === false) return;
      if (done === null) { await closeSheet(); return; }
      await closeSheet();
      flash(tr("mg.p.purged"));
    });
    on("mg-p-clean", () => guarded(async () => { await tool("clean_project", {}, `EtapX Manage: ${tr("mg.p.clean")}`); await reloadDesignIfOpen(pid); }, tr("mg.p.cleaned")));
    wireDocs();
    wireRichEditor($("mg-f-description"));
    const wireAttrs = () => $("mg-attr-rows").querySelectorAll("[data-attrdel]").forEach((b) => { b.onclick = () => b.closest(".mg-attr").remove(); });
    wireAttrs();
    on("mg-attr-add", () => {
      $("mg-attr-rows").insertAdjacentHTML("beforeend", attrRow(null));
      wireAttrs();
      const rows = $("mg-attr-rows").querySelectorAll(".mg-attr");
      rows[rows.length - 1].querySelector(".mg-attr-n").focus();
    });
    if (!p.archived && design && !pr) {  // the properties come from the model: filled in place when they arrive
      tool("get_project_properties").then((r) => {
        if (st.pid !== pid) return;
        st.props = { title: r.data.title || p.title, properties: r.data.properties || {} };
        const ti = $("mg-p-title");
        if (ti && ti.disabled) { ti.value = st.props.title; ti.disabled = false; }
      }).catch((e) => flash(String(e.message || e), true));
    }
    wireCombo($("mg-f-category"));
    // the customer environment (EtapX Admin): read here, sent with Save
    let placement = null;
    api("GET", `/admin/projects/${encodeURIComponent(pid)}`).then((r) => {
      const sel = $("mg-f-env");
      if (st.pid !== pid || !sel) return;
      placement = r;
      const sfx = (e) => (e.status === "archived" ? " " + tr("mg.env.archived") : e.status === "suspended" ? " " + tr("mg.env.suspended") : "");
      sel.innerHTML = `<option value="">${h(tr("mg.env.none"))}</option>` + r.environments.filter((e) => e.status !== "archived" || e.id === r.env_id)
        .map((e) => `<option value="${h(e.id)}"${e.id === r.env_id ? " selected" : ""}${e.status === "archived" ? " disabled" : ""}>${h(e.code)} — ${h(e.name)}${h(sfx(e))}</option>`).join("");
      sel.disabled = !!p.archived || $("mg-form").classList.contains("mg-locked");
      if (r.sub_projects) {
        $("mg-f-env-subs-t").textContent = tr("mg.env.subs", { n: r.sub_projects });
        $("mg-f-env-subs-l").hidden = false;
        $("mg-f-env-subs").disabled = sel.disabled;
      }
      if (r.sub_projects_elsewhere) { $("mg-f-env-diff").textContent = tr("mg.env.subs.diff", { n: r.sub_projects_elsewhere }); $("mg-f-env-diff").hidden = false; }
    }).catch(() => { const sel = $("mg-f-env"); if (sel && st.pid === pid) sel.innerHTML = `<option value="">${h(tr("mg.env.none"))}</option>`; });
    // one Save for everything: the sheet, then the title / variables when they changed
    if (p.lifecycle && p.lifecycle.locked) {  // locked by its lifecycle state: read-only until demoted
      $("mg-form").querySelectorAll("input, select, textarea, button").forEach((x) => { x.disabled = true; });
      $("mg-form").classList.add("mg-locked");
      $("mg-form").title = tr("lc.lockedObj", { s: (window.electraLifecycle ? window.electraLifecycle.label(p.lifecycle) : p.lifecycle.label) });
    }
    $("mg-form").onsubmit = (e) => {
      e.preventDefault();
      const data = {};
      for (const k of ["code", "status", "client", "affair", "manager", "start_date", "due_date", "version"]) if ($(`mg-f-${k}`)) data[k] = $(`mg-f-${k}`).value;
      data.description = richValue($("mg-f-description"));
      data.type = $("mg-f-type").value;  // design | manage | twin (the server sets the twin flag)
      data.twin = data.type === "twin" ? "1" : "";
      data.see = data.type === "see" ? "1" : "";
      data.category = catFromInput($("mg-f-category").value);
      if (!sharedOf(st.pid)) data.parent_id = $("mg-f-parent").value;  // a shared project stays where its organisation put it
      if (design && data.type !== "design" && !window.confirm(tr("mg.type.toManage.ask"))) return;
      if (!p.archived) {
        data.attributes = [...$("mg-attr-rows").querySelectorAll(".mg-attr")].map((r) => ({
          name: r.querySelector(".mg-attr-n").value, value: r.querySelector(".mg-attr-v").value, unit: r.querySelector(".mg-attr-u").value }));
      }
      const params = {};
      if (st.props && $("mg-p-title") && !$("mg-p-title").disabled) {
        const title = $("mg-p-title").value.trim();
        if (title && title !== st.props.title) params.title = title;
      }
      const envSel = $("mg-f-env"), envSubs = $("mg-f-env-subs");
      const envBody = placement && envSel && !envSel.disabled && (envSel.value !== placement.env_id || (envSubs && envSubs.checked))
        ? { env_id: envSel.value, descendants: !!(envSubs && envSubs.checked), author: window.electraIdentity ? window.electraIdentity() : {} } : null;
      let envMsg = "";
      guarded(async () => {
        await api("POST", `/manage/projects/${encodeURIComponent(pid)}/meta`, data);
        if (envBody) {
          const r = await api("POST", `/admin/projects/${encodeURIComponent(pid)}`, envBody);
          envMsg = " " + tr("mg.env.saved", { n: r.changed.length });
        }
        if (Object.keys(params).length) {
          await tool("set_project_properties", params, `EtapX Manage: ${tr("mg.p.props")}`);
          if (params.title) await api("POST", `/projects/${encodeURIComponent(pid)}/rename`, { title: params.title });
          st.props = null;
          await syncDesign();
          await reloadDesignIfOpen(pid);
        }
      }, { toString: () => tr("mg.saved") + envMsg });
    };
  }
  // ---- the project overview: a small rich-text editor (toolbar + contenteditable) -------------------
  // The HTML is whitelisted here (shown) and on the server (stored): manage.sanitize_rich.
  const RICH_OK = new Set(["P", "BR", "B", "STRONG", "I", "EM", "U", "S", "STRIKE", "H2", "H3", "UL", "OL", "LI", "A", "BLOCKQUOTE", "DIV"]);
  function richHtml(text) {
    if (!text) return "";
    if (!/<[a-z!/]|&[#a-z0-9]+;/i.test(text)) return h(text).replace(/\n/g, "<br>");  // an older plain-text overview
    const doc = new DOMParser().parseFromString(`<div>${text}</div>`, "text/html");
    const clean = (node) => {
      for (const c of [...node.childNodes]) {
        if (c.nodeType === 3) continue;
        if (c.nodeType !== 1) { c.remove(); continue; }
        if (!RICH_OK.has(c.tagName)) {
          if (["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED", "SVG", "MATH", "TEMPLATE"].includes(c.tagName)) { c.remove(); continue; }
          clean(c);
          c.replaceWith(...c.childNodes);
          continue;
        }
        const href = c.tagName === "A" ? c.getAttribute("href") || "" : "";
        for (const a of [...c.attributes]) c.removeAttribute(a.name);
        if (c.tagName === "A" && /^(https?:|mailto:)/i.test(href.trim())) {
          c.setAttribute("href", href.trim()); c.setAttribute("target", "_blank"); c.setAttribute("rel", "noopener noreferrer");
        }
        clean(c);
      }
    };
    const root = doc.body.firstChild;
    clean(root);
    return root.innerHTML;
  }
  const RTE_TOOLS = [
    ["bold", "B", "mg.rte.b"], ["italic", "I", "mg.rte.i"], ["underline", "U", "mg.rte.u"], ["strikeThrough", "S", "mg.rte.s"], "|",
    ["h2", "H2", "mg.rte.h2"], ["h3", "H3", "mg.rte.h3"], ["p", "¶", "mg.rte.p"], "|",
    ["insertUnorderedList", "•", "mg.rte.ul"], ["insertOrderedList", "1.", "mg.rte.ol"], ["blockquote", "❝", "mg.rte.quote"], "|",
    ["link", "🔗", "mg.rte.link"], ["removeFormat", "⌫", "mg.rte.clear"], "|", ["undo", "↶", "mg.rte.undo"], ["redo", "↷", "mg.rte.redo"],
  ];
  function richEditor(text, readonly) {
    const bar = readonly ? "" : `<div class="mg-rte-bar" role="toolbar" aria-label="${h(tr("mg.f.desc"))}">${RTE_TOOLS.map((t) => t === "|"
      ? '<span class="mg-rte-sep" aria-hidden="true"></span>'
      : `<button type="button" class="mg-rte-btn mg-rte-${t[0]}" data-rte="${t[0]}" title="${h(tr(t[2]))}" aria-label="${h(tr(t[2]))}">${t[1]}</button>`).join("")}</div>`;
    return `<div class="mg-rte${readonly ? " ro" : ""}">${bar}<div class="mg-rte-ed" id="mg-f-description" role="textbox" aria-multiline="true"
      aria-labelledby="mg-f-description-l" ${readonly ? "" : 'contenteditable="true"'}>${richHtml(text)}</div></div>`;
  }
  function richValue(ed) {
    if (!ed) return "";
    const html = ed.innerHTML.trim();
    return ed.textContent.trim() || /<(li|br)/i.test(html) ? html : "";
  }
  function wireRichEditor(ed) {
    if (!ed || !ed.isContentEditable) return;
    const box = ed.closest(".mg-rte");
    try { document.execCommand("defaultParagraphSeparator", false, "p"); } catch (e) { /* older engines */ }
    const run = (cmd) => {
      ed.focus();
      if (cmd === "h2" || cmd === "h3" || cmd === "p" || cmd === "blockquote") {
        document.execCommand("formatBlock", false, cmd === "blockquote" && document.queryCommandValue("formatBlock") === "blockquote" ? "p" : cmd);
      } else if (cmd === "link") {
        const url = window.prompt(tr("mg.rte.link.ask"), "https://");
        if (!url) return;
        if (!/^(https?:|mailto:)/i.test(url.trim())) { flash(tr("mg.rte.link.bad"), true); return; }
        document.execCommand("createLink", false, url.trim());
      } else {
        document.execCommand(cmd, false, null);
      }
      states();
    };
    const states = () => {
      box.querySelectorAll("[data-rte]").forEach((b) => {
        const c = b.dataset.rte;
        let on = false;
        try {
          if (["bold", "italic", "underline", "strikeThrough", "insertUnorderedList", "insertOrderedList"].includes(c)) on = document.queryCommandState(c);
          else if (["h2", "h3", "blockquote"].includes(c)) on = String(document.queryCommandValue("formatBlock")).toLowerCase() === c;
        } catch (e) { on = false; }
        b.classList.toggle("on", on);
      });
    };
    box.querySelectorAll("[data-rte]").forEach((b) => {
      b.addEventListener("mousedown", (e) => e.preventDefault());  // keep the text selection
      b.addEventListener("click", () => run(b.dataset.rte));
    });
    ed.addEventListener("keyup", states);
    ed.addEventListener("mouseup", states);
    ed.addEventListener("keydown", (e) => {
      if (!(e.ctrlKey || e.metaKey)) return;
      const k = e.key.toLowerCase();
      if (k === "b" || k === "i" || k === "u") { e.preventDefault(); run({ b: "bold", i: "italic", u: "underline" }[k]); }
    });
    // pasted text: plain text only (no foreign styles); the structure comes from the toolbar
    ed.addEventListener("paste", (e) => {
      const t = e.clipboardData && e.clipboardData.getData("text/plain");
      if (t == null) return;
      e.preventDefault();
      document.execCommand("insertText", false, t);
    });
  }

  // one attribute row, like a characteristic of an equipment: name, value, unit, ×
  function attrRow(a) {
    const ro = st.data && st.data.project.archived ? " readonly" : "";
    return `<div class="mg-attr"><input type="text" class="mg-attr-n" list="mg-attr-names" maxlength="60" placeholder="${h(tr("mg.attr.name"))}" value="${h(a ? a.name : "")}"${ro}>
      <input type="text" class="mg-attr-v" maxlength="200" placeholder="${h(tr("mg.attr.value"))}" value="${h(a ? a.value : "")}"${ro}>
      <input type="text" class="mg-attr-u" maxlength="20" placeholder="${h(tr("mg.attr.unit"))}" value="${h(a ? a.unit : "")}"${ro}>
      ${ro ? "<span></span>" : `<button type="button" class="mg-x" data-attrdel title="${h(tr("mg.del"))}" aria-label="${h(tr("mg.del"))}">×</button>`}</div>`;
  }
  const tool = (name, params, intent) => api("POST", `/projects/${encodeURIComponent(st.pid)}/tools/${name}`,
    Object.assign({ params: params || {} }, intent ? { intent_text: intent } : {}));

  // ---- project documents (specification, client brief...) -------------------------------------
  const fmtSize = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} Mo` : `${Math.max(1, Math.round(n / 1024))} Ko`);
  const DOC_ICON = { pdf: "PDF", docx: "DOC", xlsx: "XLS", text: "TXT", image: "IMG", qet: "SCH", s2z: "SEE", s3z: "3D", other: "FIC" };
  // the source of a document (manage.DOC_SOURCES): an engineering project tells its content -- raw data 3D,
  // schematic, other -- from the files merely attached to it (others); other projects: attached files only
  const RAW_SOURCES = ["raw_3d", "raw_schematic", "raw_other"], DOC_SOURCES = RAW_SOURCES.concat("attached");
  const SRC_I18N = {
    fr: { "mg.src.content": "Contenu", "mg.src.others": "Autres", "mg.src.raw_3d": "Données brutes 3D", "mg.src.raw_schematic": "Données brutes schéma",
      "mg.src.raw_other": "Données brutes autres", "mg.src.attached": "Fichiers joints", "mg.src.add": "Ajouter…", "mg.src.empty": "Aucun fichier.",
      "mg.src.move": "Déplacer vers…", "mg.src.moved": "Fichier déplacé dans « {s} ».",
      "mg.src.help": "Projet d'ingénierie (système ou installation) : le contenu du projet (ses données brutes : schéma en ingénierie système, 3D en ingénierie installation, autres) est distingué des fichiers simplement joints. Déposez un fichier sur le groupe voulu." },
    en: { "mg.src.content": "Content", "mg.src.others": "Others", "mg.src.raw_3d": "Raw data 3D", "mg.src.raw_schematic": "Raw data schematic",
      "mg.src.raw_other": "Raw data other", "mg.src.attached": "Attached files", "mg.src.add": "Add…", "mg.src.empty": "No file.",
      "mg.src.move": "Move to…", "mg.src.moved": "File moved to “{s}”.",
      "mg.src.help": "Engineering project: the project's content (its raw data: schematic in system engineering, 3D in installation engineering, other) is kept apart from the files merely attached to it. Drop a file on the group it belongs to." },
    de: { "mg.src.content": "Inhalt", "mg.src.others": "Sonstiges", "mg.src.raw_3d": "Rohdaten 3D", "mg.src.raw_schematic": "Rohdaten Schaltplan",
      "mg.src.raw_other": "Sonstige Rohdaten", "mg.src.attached": "Angehängte Dateien", "mg.src.add": "Hinzufügen…", "mg.src.empty": "Keine Datei.",
      "mg.src.move": "Verschieben nach…", "mg.src.moved": "Datei nach „{s}“ verschoben.",
      "mg.src.help": "Engineering-Projekt: Der Inhalt des Projekts (Rohdaten: Schaltplan im System-Engineering, 3D im Anlagen-Engineering, sonstige) wird von den lediglich angehängten Dateien unterschieden. Legen Sie eine Datei auf der passenden Gruppe ab." },
    es: { "mg.src.content": "Contenido", "mg.src.others": "Otros", "mg.src.raw_3d": "Datos brutos 3D", "mg.src.raw_schematic": "Datos brutos esquema",
      "mg.src.raw_other": "Otros datos brutos", "mg.src.attached": "Archivos adjuntos", "mg.src.add": "Añadir…", "mg.src.empty": "Ningún archivo.",
      "mg.src.move": "Mover a…", "mg.src.moved": "Archivo movido a «{s}».",
      "mg.src.help": "Proyecto de ingeniería: el contenido del proyecto (sus datos brutos: esquema en ingeniería de sistemas, 3D en ingeniería de instalaciones, otros) se distingue de los archivos simplemente adjuntos. Suelte un archivo sobre el grupo que corresponda." },
    it: { "mg.src.content": "Contenuto", "mg.src.others": "Altri", "mg.src.raw_3d": "Dati grezzi 3D", "mg.src.raw_schematic": "Dati grezzi schema",
      "mg.src.raw_other": "Altri dati grezzi", "mg.src.attached": "File allegati", "mg.src.add": "Aggiungi…", "mg.src.empty": "Nessun file.",
      "mg.src.move": "Sposta in…", "mg.src.moved": "File spostato in «{s}».",
      "mg.src.help": "Progetto di ingegneria: il contenuto del progetto (dati grezzi: schema nell'ingegneria di sistema, 3D nell'ingegneria degli impianti, altri) è distinto dai file semplicemente allegati. Rilascia un file sul gruppo a cui appartiene." },
    ja: { "mg.src.content": "コンテンツ", "mg.src.others": "その他", "mg.src.raw_3d": "3D 生データ", "mg.src.raw_schematic": "回路図 生データ",
      "mg.src.raw_other": "その他の生データ", "mg.src.attached": "添付ファイル", "mg.src.add": "追加…", "mg.src.empty": "ファイルはありません。",
      "mg.src.move": "移動先…", "mg.src.moved": "ファイルを「{s}」に移動しました。",
      "mg.src.help": "エンジニアリング プロジェクト：プロジェクトのコンテンツ（生データ：システムエンジニアリングでは回路図、設備エンジニアリングでは 3D、その他）を単なる添付ファイルと区別します。該当するグループにファイルをドロップしてください。" },
    zh: { "mg.src.content": "内容", "mg.src.others": "其他", "mg.src.raw_3d": "三维原始数据", "mg.src.raw_schematic": "原理图原始数据",
      "mg.src.raw_other": "其他原始数据", "mg.src.attached": "附件", "mg.src.add": "添加…", "mg.src.empty": "无文件。",
      "mg.src.move": "移动到…", "mg.src.moved": "文件已移至“{s}”。",
      "mg.src.help": "工程项目：项目内容（原始数据：系统工程为原理图，安装工程为三维，以及其他）与仅作为附件的文件分开存放。请将文件拖放到所属分组。" } };
  for (const [lang, o] of Object.entries(SRC_I18N)) if (I18N[lang]) Object.assign(I18N[lang], o);
  // a raw 3D .glb is the EtapX 3DInsight model of the project (kept once): it stays raw 3D, its deletion removes the model
  const MODEL_I18N = { fr: ["Maquette EtapX 3DInsight du projet", "La maquette 3D correspondante sera aussi supprimée d'EtapX 3DInsight (vues, annotations…)."],
    en: ["EtapX 3DInsight model of the project", "The matching 3D model will be deleted from EtapX 3DInsight too (views, annotations…)."],
    de: ["EtapX-3DInsight-Modell des Projekts", "Das zugehörige 3D-Modell wird auch aus EtapX 3DInsight gelöscht (Ansichten, Anmerkungen…)."],
    es: ["Maqueta EtapX 3DInsight del proyecto", "La maqueta 3D correspondiente también se eliminará de EtapX 3DInsight (vistas, anotaciones…)."],
    it: ["Modello EtapX 3DInsight del progetto", "Anche il modello 3D corrispondente sarà eliminato da EtapX 3DInsight (viste, annotazioni…)."],
    ja: ["プロジェクトの EtapX 3DInsight モデル", "対応する 3D モデルも EtapX 3DInsight から削除されます（ビュー、注記など）。"],
    zh: ["项目的 EtapX 3DInsight 模型", "对应的三维模型也将从 EtapX 3DInsight 中删除（视图、批注等）。"] };
  for (const [lang, [a, b]] of Object.entries(MODEL_I18N)) if (I18N[lang]) Object.assign(I18N[lang], { "mg.src.isModel": a, "mg.src.delModel": b });
  // the documents of a project: MAX_DOCS at most (manage.MAX_DOCS), every source together -- said on screen
  const MAX_DOCS = 50;
  const LIMIT_I18N = { fr: ["{n} / {max} fichiers (au plus {max} par projet, toutes catégories confondues)", "Limite atteinte : supprimez un fichier pour en ajouter un autre."],
    en: ["{n} / {max} files ({max} at most per project, all groups together)", "Limit reached: delete a file to add another one."],
    de: ["{n} / {max} Dateien (höchstens {max} pro Projekt, alle Gruppen zusammen)", "Grenze erreicht: Löschen Sie eine Datei, um eine weitere hinzuzufügen."],
    es: ["{n} / {max} archivos (como máximo {max} por proyecto, todos los grupos juntos)", "Límite alcanzado: elimine un archivo para añadir otro."],
    it: ["{n} / {max} file (al massimo {max} per progetto, tutti i gruppi insieme)", "Limite raggiunto: elimina un file per aggiungerne un altro."],
    ja: ["{n} / {max} ファイル（プロジェクトごとに最大 {max}、全グループ合計）", "上限に達しました：ファイルを削除してから追加してください。"],
    zh: ["{n} / {max} 个文件（每个项目最多 {max} 个，所有分组合计）", "已达上限：请先删除文件再添加。"] };
  for (const [lang, [a, b]] of Object.entries(LIMIT_I18N)) if (I18N[lang]) Object.assign(I18N[lang], { "mg.docs.limit": a, "mg.docs.full": b });
  for (const [lang, [a, b, c]] of Object.entries({"fr": ["Synchroniser les données brutes", "Rapprocher les maquettes 3D (GLB) et les fichiers SEE (S3D) de ce projet et de tous ses sous-projets", "Maquettes 3D et fichiers SEE du projet et de ses sous-projets"], "en": ["Synchronise the raw data", "Match the 3D models (GLB) and the SEE files (S3D) of this project and all its sub-projects", "3D models and SEE files of the project and its sub-projects"], "de": ["Rohdaten synchronisieren", "Die 3D-Modelle (GLB) und SEE-Dateien (S3D) dieses Projekts und aller Unterprojekte abgleichen", "3D-Modelle und SEE-Dateien des Projekts und seiner Unterprojekte"], "es": ["Sincronizar los datos brutos", "Relacionar las maquetas 3D (GLB) y los archivos SEE (S3D) de este proyecto y de todos sus subproyectos", "Maquetas 3D y archivos SEE del proyecto y sus subproyectos"], "it": ["Sincronizza i dati grezzi", "Abbinare i modelli 3D (GLB) e i file SEE (S3D) di questo progetto e di tutti i suoi sottoprogetti", "Modelli 3D e file SEE del progetto e dei suoi sottoprogetti"], "ja": ["生データを同期", "このプロジェクトとすべてのサブプロジェクトの 3D モデル（GLB）と SEE ファイル（S3D）を照合", "プロジェクトとサブプロジェクトの 3D モデルと SEE ファイル"], "zh": ["同步原始数据", "匹配本项目及其所有子项目的三维模型（GLB）和 SEE 文件（S3D）", "项目及其子项目的三维模型和 SEE 文件"]})) if (I18N[lang]) Object.assign(I18N[lang], { "mg.sync.btn": a, "mg.sync.tip": b, "mg.sync.hint": c });
  const docsLimit = (n) => `<p class="mg-docs-limit${n >= MAX_DOCS ? " full" : ""}">${h(tr("mg.docs.limit", { n, max: MAX_DOCS }))}${n >= MAX_DOCS ? ` — ${h(tr("mg.docs.full"))}` : ""}</p>`;
  // the raw data of an engineering project (manage.SOURCES_BY_CATEGORY): schematics for system engineering,
  // 3D for installation engineering; a group holding files of another source (the type changed) stays shown
  const RAW_BY_CATEGORY = { engineering: ["raw_schematic", "raw_other"], installation: ["raw_3d", "raw_other"] };
  const projectRaw = () => RAW_BY_CATEGORY[((st.data && st.data.project && st.data.project.meta) || {}).category] || null;
  const isEngineering = () => !!projectRaw();

  function docRow(d, p, eng) {
    const allowed = (projectRaw() || []).concat("attached"), cur = d.source || "attached";
    const opts = allowed.includes(cur) ? allowed : allowed.concat(cur);
    const isModel = !!d.model_id;  // the 3D model of the project in EtapX 3DInsight: stays raw 3D
    const move = eng && !p.archived ? `<select class="mg-src-move" data-docsrc="${h(d.id)}"${isModel ? " disabled" : ""} title="${h(tr(isModel ? "mg.src.isModel" : "mg.src.move"))}" aria-label="${h(tr("mg.src.move"))}">
        ${DOC_SOURCES.filter((s) => opts.includes(s)).map((s) => `<option value="${s}"${cur === s ? " selected" : ""}${allowed.includes(s) ? "" : " disabled"}>${h(tr("mg.src." + s))}</option>`).join("")}</select>` : "";
    return `<tr data-doc="${h(d.id)}">
          <td class="mg-doc-ic"><span class="mg-doc-kind k-${h(d.kind)}">${h(DOC_ICON[d.kind] || "FIC")}</span></td>
          <td><a href="/manage/files/${h(d.id)}" target="_blank" rel="noopener" class="mg-doc-name">${h(d.name)}</a></td>
          <td class="mg-dim num">${h(fmtSize(d.size))}</td><td class="mg-dim">${h(fmtTs(d.created_at))}</td>
          ${eng ? `<td>${move}</td>` : ""}
          <td class="mg-vact">${d.kind === "other" ? `<span class="mg-dim" title="${h(tr("mg.docs.noAI"))}">—</span>`
            : `${/\.s2z$/i.test(d.name) ? `<button type="button" class="mg-btn small" data-s2zview="${h(d.id)}" title="${h(tr("mg.see.open"))}">${h(tr("mg.see.view"))}</button> ` : ""}<button type="button" class="mg-btn small mg-ai-btn" data-analyze="${h(d.id)}" title="${h(tr("mg.docs.analyze.tip"))}">✦ ${h(tr("mg.docs.analyze"))}</button>`}</td>
          <td>${p.archived ? "" : `<button type="button" class="mg-x" data-docdel="${h(d.id)}" title="${h(tr("mg.del"))}" aria-label="${h(tr("mg.del"))}">×</button>`}</td></tr>`;
  }
  function docsSection() {
    const docs = st.data.documents || [], p = st.data.project;
    if (isEngineering()) {
      const raw = projectRaw();
      const group = (s) => {
        const list = docs.filter((d) => (d.source || "attached") === s), ok = s === "attached" || raw.includes(s);
        return `<div class="mg-src${ok ? "" : " legacy"}" data-src="${s}"><div class="mg-src-head"><span class="mg-src-title">${h(tr("mg.src." + s))}</span>
            <span class="mg-dim">${list.length}</span>
            ${p.archived || !ok ? "" : `<label class="mg-btn small">${h(tr("mg.src.add"))}<input type="file" data-src-input="${s}" multiple hidden></label>`}</div>
          ${list.length ? `<table class="mg-items mg-doclist"><tbody>${list.map((d) => docRow(d, p, true)).join("")}</tbody></table>`
            : `<p class="hint">${h(tr("mg.src.empty"))}</p>`}</div>`;
      };
      return `<section class="mg-sec mg-docs mg-docs-eng" id="mg-docs"><h3>${h(tr("mg.docs"))}</h3><p class="mg-help">${h(tr("mg.src.help"))}</p>
        <p class="mg-dim mg-docs-hint">${h(tr("mg.docs.hint"))}</p>${docsLimit(docs.length)}
        <h4 class="mg-src-cat">${h(tr("mg.src.content"))}</h4>${RAW_SOURCES.filter((s) => raw.includes(s) || docs.some((d) => d.source === s)).map(group).join("")}
        <h4 class="mg-src-cat">${h(tr("mg.src.others"))}</h4>${group("attached")}</section>`;
    }
    return `<section class="mg-sec mg-docs" id="mg-docs"><h3>${h(tr("mg.docs"))}</h3><p class="mg-help">${h(tr("mg.docs.help"))}</p>
      ${p.archived ? "" : `<div class="mg-docs-add"><label class="mg-btn" id="mg-doc-add">${h(tr("mg.docs.add"))}
        <input type="file" id="mg-doc-file" multiple hidden></label><span class="mg-dim">${h(tr("mg.docs.hint"))}</span></div>`}
      ${docsLimit(docs.length)}
      ${docs.length ? `<table class="mg-items mg-doclist"><tbody>${docs.map((d) => docRow(d, p, false)).join("")}</tbody></table>`
        : `<p class="hint">${h(tr("mg.docs.empty"))}</p>`}</section>`;
  }
  const MAX_DOC_MB = 200;  // manage.MAX_DOC_BYTES
  const TOOBIG = { fr: "{name} : fichier trop volumineux ({size} Mo, {max} Mo au plus).", en: "{name}: file too large ({size} MB, {max} MB at most).",
    de: "{name}: Datei zu groß ({size} MB, höchstens {max} MB).", es: "{name}: archivo demasiado grande ({size} MB, {max} MB como máximo).",
    it: "{name}: file troppo grande ({size} MB, al massimo {max} MB).", ja: "{name}：ファイルが大きすぎます（{size} MB、最大 {max} MB）。",
    zh: "{name}：文件过大（{size} MB，最多 {max} MB）。" };
  for (const [lang, txt] of Object.entries(TOOBIG)) if (I18N[lang]) I18N[lang]["mg.docs.tooBig"] = txt;
  const NETERR = { fr: "envoi interrompu (serveur arrêté ou redémarré pendant l'envoi ?) — réessayez.", en: "upload interrupted (server stopped or restarted during the upload?) — try again.",
    de: "Hochladen unterbrochen (Server während des Hochladens gestoppt oder neu gestartet?) — bitte erneut versuchen.", es: "envío interrumpido (¿servidor detenido o reiniciado durante el envío?) — inténtelo de nuevo.",
    it: "invio interrotto (server fermato o riavviato durante l'invio?) — riprova.", ja: "送信が中断されました（送信中にサーバーが停止または再起動？）— 再試行してください。",
    zh: "上传中断（上传期间服务器停止或重启？）— 请重试。" };
  for (const [lang, txt] of Object.entries(NETERR)) if (I18N[lang]) I18N[lang]["mg.docs.netErr"] = txt;
  async function uploadDocs(files, source) {
    let n = 0, err = null;
    for (const f of files) {
      if (f.size > MAX_DOC_MB * 1024 * 1024) {  // refused before sending
        err = tr("mg.docs.tooBig", { name: f.name, size: Math.round(f.size / 1048576), max: MAX_DOC_MB });
        continue;
      }
      try {
        const res = await fetch(`/manage/projects/${encodeURIComponent(st.pid)}/files`, { method: "POST",
          headers: { "X-File-Name": encodeURIComponent(f.name), "X-File-Source": source || "attached",
            "Content-Type": f.type || "application/octet-stream" }, body: f });
        const r = await res.json();
        if (!r.ok) throw new Error((r.errors && r.errors[0] && r.errors[0].message) || `HTTP ${res.status}`);
        n++;
      } catch (e) {
        const msg = String(e.message || e);
        err = /failed to fetch|networkerror|load failed/i.test(msg) ? `${f.name} : ${tr("mg.docs.netErr")}` : `${f.name} : ${msg}`;
      }
    }
    await refresh(err && !n ? "" : tr("mg.docs.added", { n }));
    if (err) flash(err, true);
  }
  function wireDocs() {
    const sec = $("mg-docs");
    if (!sec) return;
    const input = $("mg-doc-file");
    if (input) input.onchange = () => { const f = [...input.files]; input.value = ""; if (f.length) uploadDocs(f, "attached"); };
    sec.querySelectorAll("[data-src-input]").forEach((inp) => {
      inp.onchange = () => { const f = [...inp.files]; inp.value = ""; if (f.length) uploadDocs(f, inp.dataset.srcInput); };
    });
    if (!st.data.project.archived) {
      // dropped on a group of an engineering project: that source; anywhere else in the section: attached
      const target = (e) => (e.target && e.target.closest ? e.target.closest(".mg-src") : null);
      sec.addEventListener("dragover", (e) => {
        e.preventDefault(); sec.classList.add("drop");
        sec.querySelectorAll(".mg-src.drop").forEach((g) => g.classList.remove("drop"));
        const g = target(e); if (g) g.classList.add("drop");
      });
      sec.addEventListener("dragleave", (e) => { if (!sec.contains(e.relatedTarget)) { sec.classList.remove("drop"); sec.querySelectorAll(".mg-src.drop").forEach((g) => g.classList.remove("drop")); } });
      sec.addEventListener("drop", (e) => {
        e.preventDefault(); sec.classList.remove("drop");
        const g = target(e);
        sec.querySelectorAll(".mg-src.drop").forEach((x) => x.classList.remove("drop"));
        const f = [...((e.dataTransfer && e.dataTransfer.files) || [])];
        if (f.length) uploadDocs(f, g ? g.dataset.src : "attached");
      });
    }
    sec.querySelectorAll("[data-docsrc]").forEach((sel) => {
      sel.onchange = () => guarded(() => api("POST", `/manage/files/${encodeURIComponent(sel.dataset.docsrc)}`, { source: sel.value }),
        tr("mg.src.moved", { s: tr("mg.src." + sel.value) }));
    });
    sec.querySelectorAll("[data-docdel]").forEach((b) => {
      b.onclick = () => {
        const d = st.data.documents.find((x) => x.id === b.dataset.docdel);
        if (d && window.confirm(tr("mg.docs.del.ask", { name: d.name }) + (d.model_id ? `\n\n${tr("mg.src.delModel")}` : ""))) guarded(() => api("DELETE", `/manage/files/${d.id}`), tr("mg.docs.deleted"));
      };
    });
    sec.querySelectorAll("[data-s2zview]").forEach((b) => { b.onclick = () => openSeeViewer(st.pid, b.dataset.s2zview); });
    sec.querySelectorAll("[data-analyze]").forEach((b) => {
      b.onclick = () => analyzeDoc(st.data.documents.find((x) => x.id === b.dataset.analyze));
    });
  }
  // hand a document to the assistant: joined to a message asking for the analysis
  async function analyzeDoc(d) {
    if (!d || typeof window.aiSend !== "function") return;
    openAI(true);
    try {
      const sess = await window.aiEnsureSession();
      const r = await api("POST", `/assistant/sessions/${encodeURIComponent(sess.id)}/attachments/from-project-file`, { file_id: d.id });
      await window.aiSend(tr("mg.docs.prompt", { name: d.name }), "ui", [r.attachment]);
    } catch (e) { flash(String(e.message || e), true); }
  }

  // ---- sub-projects ------------------------------------------------------------------------------
  function paneSubs() {
    const p = st.data.project, tree = projectTree(), kids = tree.kids(p.id), banned = tree.descendants(p.id);
    tree.ancestors(p.id).forEach((a) => banned.add(a.id));
    banned.add(p.id);
    // projects that can be attached here: not this one, not one of its ancestors / sub-projects
    const cands = (st.projects || []).filter((x) => !banned.has(x.id) && !x.archived && x.parent_id !== p.id);
    const dash = '<span class="mg-dim">—</span>';
    // every level, as a tree (a project and its own sub-projects below it; folding shared with the dashboard)
    const subRows = [];
    const walk = (c, depth) => { subRows.push([c, depth]); if (!st.collapsed.has(c.id)) tree.kids(c.id).forEach((k) => walk(k, depth + 1)); };
    kids.forEach((k) => walk(k, 0));
    $("mg-pane").innerHTML = `${p.archived ? "" : `<div class="mg-add">
        <button type="button" class="primary" id="mg-sub-new">${h(tr("mg.subs.new"))}</button>
        ${cands.length ? `<select id="mg-sub-pick"><option value="">${h(tr("mg.subs.attach"))}</option>${cands.map((x) =>
          `<option value="${h(x.id)}">${h(x.title)}${x.parent_id && tree.byId.has(x.parent_id) ? ` (${h(tree.byId.get(x.parent_id).title)})` : ""}</option>`).join("")}</select>
          <button type="button" class="mg-btn" id="mg-sub-attach" disabled>${h(tr("mg.subs.attachBtn"))}</button>` : ""}</div>`}
      ${kids.length ? `<table class="mg-items mg-subs"><thead><tr><th>${h(tr("mg.c.project"))}</th><th>${h(tr("mg.c.type"))}</th><th>${h(tr("mg.c.status"))}</th>
        <th class="num">${h(tr("mg.c.tasks"))}</th><th>${h(tr("mg.c.next"))}</th><th></th><th></th></tr></thead><tbody>${subRows.map(([c, depth]) => {
          const nk = tree.kids(c.id).length, tk = nk ? tree.sum(c.id).tasks : c.tasks, nm = c.next_milestone, dz = c.type !== "manage";
          const tw = nk ? `<button type="button" class="mg-twisty" data-subtw="${h(c.id)}" aria-expanded="${!st.collapsed.has(c.id)}"
              title="${h(tr(st.collapsed.has(c.id) ? "mg.expand" : "mg.collapse"))}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3.5L10.5 8 6 12.5"/></svg></button>` : '<span class="mg-twisty-sp"></span>';
          return `<tr class="mg-row${depth ? " sub" : ""}" data-sub="${h(c.id)}" tabindex="0"><td><div class="mg-tree" style="padding-left:${depth * 20}px">${tw}<strong>${h(c.title)}</strong>${nk ? ` <small class="mg-dim">${h(tr("mg.subs.count", { n: nk }))}</small>` : ""}</div></td>
            <td class="c-typecell">${typeChips(c)}</td>
            <td>${projStatus(c)}</td>
            <td class="num">${nk ? "Σ " : ""}${tk.open}${tk.total ? `<span class="mg-dim">/${tk.total}</span>` : ""}${tk.overdue ? ` <span class="mg-bad">⚠ ${tk.overdue}</span>` : ""}</td>
            <td>${nm ? `${h(nm.title)}<small class="${nm.late ? "mg-bad" : ""}">${h(fmtDate(nm.due_date))}</small>` : dash}</td>
            <td>${dz && !c.archived ? `<button type="button" class="mg-btn small" data-subopen="${h(c.id)}" title="${h(tr("mg.openDesign"))}">↗ ${h(tr("mg.openShort"))}</button>` : ""}</td>
            <td>${p.archived || depth ? "" : `<button type="button" class="mg-x" data-subdetach="${h(c.id)}" title="${h(tr("mg.subs.detach"))}" aria-label="${h(tr("mg.subs.detach"))}">×</button>`}</td></tr>`;
        }).join("")}</tbody></table>` : `<p class="hint">${h(tr("mg.subs.empty"))}</p>`}`;
    const pane = $("mg-pane");
    if ($("mg-sub-new")) $("mg-sub-new").onclick = () => newProjectDialog(p.id);
    if ($("mg-sub-pick")) {
      $("mg-sub-pick").onchange = () => { $("mg-sub-attach").disabled = !$("mg-sub-pick").value; };
      $("mg-sub-attach").onclick = () => {
        const id = $("mg-sub-pick").value;
        if (id) guarded(() => api("POST", `/manage/projects/${encodeURIComponent(id)}/meta`, { parent_id: p.id }), tr("mg.subs.attached"));
      };
    }
    pane.querySelectorAll("[data-subtw]").forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        const id = b.dataset.subtw;
        if (st.collapsed.has(id)) st.collapsed.delete(id); else st.collapsed.add(id);
        try { localStorage.setItem(COLLAPSE_KEY, JSON.stringify([...st.collapsed])); } catch (x) { /* this session only */ }
        paneSubs();
      };
    });
    // the Inspector shows the sub-project under the mouse; back to this project's form when the mouse leaves
    const peek = (id) => {
      if (!st.aiOpen || st.dockTab !== "props" || !$("mg-peek")) return;
      const x = (st.projects || []).find((q) => q.id === id);
      if (!x) return;
      $("mg-peek").innerHTML = peekHtml(x);
      wirePeek($("mg-peek"));
      $("mg-peek").hidden = false;
      $("mg-props").hidden = true;
    };
    const unpeek = () => { if ($("mg-peek") && !$("mg-peek").hidden) { $("mg-peek").hidden = true; $("mg-props").hidden = st.dockTab !== "props"; } };
    const tblS = pane.querySelector(".mg-subs");
    if (tblS) tblS.addEventListener("mouseleave", unpeek);
    pane.querySelectorAll("[data-sub]").forEach((r) => {
      r.addEventListener("mouseenter", () => peek(r.dataset.sub));
      wireDescTip(r, r.dataset.sub);
      r.addEventListener("focus", () => peek(r.dataset.sub));
      r.onclick = () => openSheet(r.dataset.sub);
      r.onkeydown = (e) => { if (e.key === "Enter" && e.target === r) openSheet(r.dataset.sub); };
    });
    pane.querySelectorAll("[data-subopen]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); openInDesign(b.dataset.subopen); }; });
    pane.querySelectorAll("[data-subdetach]").forEach((b) => {
      b.onclick = (e) => {
        e.stopPropagation();
        guarded(() => api("POST", `/manage/projects/${encodeURIComponent(b.dataset.subdetach)}/meta`, { parent_id: "" }), tr("mg.subs.detached"));
      };
    });
  }

  // ---- versions ------------------------------------------------------------------------------------
  function nextVersion(label) {
    const s_ = String(label || "").trim();
    const m_ = s_.match(/^(.*?)(\d+)$/);
    if (m_) return m_[1] + String(Number(m_[2]) + 1);
    return nextRev(s_);
  }
  function paneVersions() {
    const list = items("version"), p = st.data.project, enc = encodeURIComponent(st.pid);
    const head = (st.data.history.find((r) => r.head) || {}).revision_id;
    const last = list[list.length - 1];
    let who = "";
    try { who = (JSON.parse(localStorage.getItem("electra.identity") || "{}").name || "").trim(); } catch (e) { /* none */ }
    $("mg-pane").innerHTML = `<p class="mg-help">${h(tr("mg.v.help"))}</p>
      ${p.version && p.version.changed_since ? `<p class="mg-note warn">${h(tr("mg.v.changed", { v: p.version.label }))}</p>` : ""}
      ${p.archived ? "" : `<form class="mg-add" id="mg-vadd">
        <input type="text" id="mg-v-label" class="mg-v-label" maxlength="20" value="${h(last ? nextVersion(last.label) : "A")}" placeholder="${h(tr("mg.v.labelPh"))}" title="${h(tr("mg.v.label"))}">
        <input type="text" id="mg-v-title" maxlength="200" placeholder="${h(tr("mg.v.titlePh"))}">
        <input type="text" id="mg-v-author" maxlength="120" placeholder="${h(tr("mg.v.author"))}" value="${h(who)}">
        <select id="mg-v-status" title="${h(tr("mg.f.state"))}">${opts(VER_ST, "issued", "mg.vs.")}</select>
        <button type="submit" class="primary">${h(tr("mg.v.create"))}</button></form>`}
      ${list.length ? `<table class="mg-items mg-versions"><thead><tr><th>${h(tr("mg.v.label"))}</th><th>${h(tr("mg.v.subject"))}</th><th>${h(tr("mg.f.state"))}</th>
        <th>${h(tr("mg.v.author"))}</th><th>${h(tr("mg.v.date"))}</th><th>${h(tr("mg.v.content"))}</th><th></th><th></th></tr></thead><tbody>${list.slice().reverse().map((i) => {
          const cur = i.current === undefined ? i.revision_id === head : i.current, sx = i.stats || { folios: 0, devices: 0, drc: {} };
          const q = `revision_id=${encodeURIComponent(i.revision_id)}`;
          return `<tr data-item="${h(i.id)}" data-kind="version" class="${cur ? "current" : ""}${i.status === "obsolete" ? " obsolete" : ""}">
            <td><input type="text" class="mg-v-label" data-f="label" value="${h(i.label)}" maxlength="20"></td>
            <td><input type="text" data-f="title" value="${h(i.title || "")}" maxlength="200"></td>
            <td>${itemState(i, `<select data-f="status">${opts(VER_ST, i.status, "mg.vs.")}</select>`)}</td>
            <td><input type="text" data-f="author" value="${h(i.author || "")}" maxlength="120"></td>
            <td class="mg-dim">${h(fmtTs(i.frozen_at))}</td>
            <td class="mg-dim">${h(tr("mg.v.contentVal", { f: sx.folios, d: sx.devices }))}${sx.drc && sx.drc.error ? ` <span class="mg-bad">DRC ${sx.drc.error}</span>` : ""}</td>
            <td class="mg-vact">
              ${cur ? `<span class="mg-chip st-delivered">${h(tr("mg.v.current"))}</span>` : ""}
              <a class="mg-btn small" href="/projects/${enc}/export?${q}" download title="${h(tr("mg.v.export.tip"))}">${h(tr("mg.v.export"))}</a>
              <button type="button" class="mg-btn small" data-vprint="${h(i.revision_id)}" title="${h(tr("mg.v.print.tip"))}">${h(tr("mg.v.print"))}</button>
              ${cur || p.archived ? "" : `<button type="button" class="mg-btn small" data-vrestore="${h(i.revision_id)}" data-label="${h(i.label)}">${h(tr("mg.v.restore"))}</button>`}
              <button type="button" class="mg-btn small" data-vcopy="${h(i.revision_id)}" data-label="${h(i.label)}">${h(tr("mg.v.copy"))}</button></td>
            <td>${delBtn}</td></tr>`;
        }).join("")}</tbody></table>` : `<p class="hint">${h(tr("mg.v.empty"))}</p>`}`;
    const add = $("mg-vadd");
    if (add) add.onsubmit = (e) => {
      e.preventDefault();
      const label = $("mg-v-label").value.trim();
      if (!label) { $("mg-v-label").focus(); return; }
      guarded(() => api("POST", `/manage/projects/${enc}/items`, { kind: "version", label, title: $("mg-v-title").value.trim(),
        author: $("mg-v-author").value.trim(), status: $("mg-v-status").value }), tr("mg.v.created", { v: label }));
    };
    const pane = $("mg-pane");
    pane.querySelectorAll("[data-vprint]").forEach((b) => {
      b.onclick = () => window.open(`/projects/${enc}/print?revision_id=${encodeURIComponent(b.dataset.vprint)}`, "etapx-print");
    });
    pane.querySelectorAll("[data-vrestore]").forEach((b) => {
      b.onclick = () => {
        const v = b.dataset.label;
        if (!window.confirm(tr("mg.v.restore.ask", { v }))) return;
        guarded(async () => {
          await tool("rollback_change", { revision_id: b.dataset.vrestore }, `EtapX Manage: ${tr("mg.v.restore")} ${tr("mg.k.version")} ${v}`);
          await reloadDesignIfOpen(st.pid);
        }, tr("mg.v.restored", { v }));
      };
    });
    pane.querySelectorAll("[data-vcopy]").forEach((b) => {
      b.onclick = async () => {
        const v = b.dataset.label, title = `${p.title} — ${v}`;
        b.disabled = true;
        try {
          const res = await fetch(`/projects/${enc}/export?revision_id=${encodeURIComponent(b.dataset.vcopy)}`);
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          const xml = await res.text();
          const r = await fetch("/projects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ qet_xml: xml, title }) });
          const j = await r.json();
          if (!j.project_id) throw new Error((j.errors && j.errors[0] && j.errors[0].message) || `HTTP ${r.status}`);
          await syncDesign();
          flash(tr("mg.v.copied", { t: title, v }));
        } catch (e) { flash(String(e.message || e), true); } finally { b.disabled = false; }
      };
    });
    wireItems(pane);
  }

  // generic list editing: an "add" row and one row per item; any field change saves the item
  function wireItems(pane) {
    pane.querySelectorAll("[data-lcref]").forEach((b) => {
      b.onclick = (e) => { e.stopPropagation(); if (window.electraLifecycle) window.electraLifecycle.menu(b, b.dataset.lcref, () => refresh(st.msg)); };
    });
    pane.querySelectorAll("[data-item]").forEach((row) => {
      const id = row.dataset.item;
      row.querySelectorAll("[data-f]").forEach((el) => {
        el.addEventListener("change", () => {
          const data = { [el.dataset.f]: el.type === "checkbox" ? (el.checked ? "done" : "todo") : el.value };
          if (el.dataset.f === "status" && row.dataset.kind === "deliverable" && el.value !== "todo" && !row.querySelector('[data-f="issued_date"]').value) data.issued_date = today();
          guarded(() => api("POST", `/manage/items/${id}`, data));
        });
      });
      const del = row.querySelector("[data-del]");
      if (del) del.onclick = () => {
        const it = st.data.items.find((i) => i.id === id);
        if (window.confirm(tr("mg.del.ask", { name: it ? (it.kind === "version" ? `${tr("mg.k.version")} ${it.label}` : it.title) : "" }))) guarded(() => api("DELETE", `/manage/items/${id}`));
      };
      const nx = row.querySelector("[data-nextrev]");
      if (nx) nx.onclick = () => {
        const it = st.data.items.find((i) => i.id === id);
        guarded(() => api("POST", `/manage/items/${id}`, { revision: nextRev(it.revision), status: "todo", issued_date: "" }));
      };
    });
  }
  // task title fields: a textarea that grows with its text (the whole text stays readable, up to 2000
  // characters) and can also be stretched by hand; Enter saves (or adds the task), Shift+Enter starts a new line
  function wireGrow(root) {
    root.querySelectorAll("textarea.mg-grow").forEach((ta) => {
      const fit = () => { ta.style.height = "auto"; ta.style.height = ta.scrollHeight + 2 + "px"; };
      ta.addEventListener("input", fit);
      ta.addEventListener("keydown", (e) => {
        if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
        e.preventDefault();
        const f = ta.closest("form.mg-add");
        if (f) f.requestSubmit(); else ta.blur();  // blur fires "change", which saves the item
      });
      let w = 0;  // refit when the column width changes (assistant opened, window resized), not on a manual resize
      if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => { if (ta.clientWidth !== w) { w = ta.clientWidth; fit(); } }).observe(ta);
      fit();
    });
  }
  function nextRev(r) {
    r = String(r || "").trim().toUpperCase();
    if (!r) return "A";
    if (/^\d+$/.test(r)) return String(Number(r) + 1);
    if (/^[A-Y]$/.test(r)) return String.fromCharCode(r.charCodeAt(0) + 1);
    if (r === "Z") return "AA";
    return `${r}1`;
  }
  function addForm(kind, fields) {
    return `<form class="mg-add" id="mg-add">${fields}<button type="submit" class="primary">${h(tr("mg.add"))}</button></form>`;
  }
  function wireAdd(kind, read) {
    $("mg-add").onsubmit = (e) => {
      e.preventDefault();
      const data = read();
      if (!data.title) { $("mg-add").querySelector("input, textarea").focus(); return; }
      guarded(() => api("POST", `/manage/projects/${encodeURIComponent(st.pid)}/items`, Object.assign({ kind }, data)));
    };
  }
  const delBtn = `<button type="button" class="mg-x" data-del title="${h(tr("mg.del"))}" aria-label="${h(tr("mg.del"))}">×</button>`;

  function paneTasks() {
    const miles = items("milestone");
    const mOpts = (cur) => `<option value="">${h(tr("mg.noMilestone"))}</option>` + miles.map((m) => `<option value="${h(m.id)}"${m.id === cur ? " selected" : ""}>${h(m.title)}</option>`).join("");
    const list = items("task");
    const t0 = today();
    $("mg-pane").innerHTML = addForm("task", `<textarea id="mg-n-title" class="mg-grow" rows="1" placeholder="${h(tr("mg.task.ph"))}" maxlength="2000"></textarea>
        <input type="text" id="mg-n-assignee" placeholder="${h(tr("mg.f.assignee"))}" maxlength="120">
        <input type="date" id="mg-n-due" title="${h(tr("mg.f.due"))}"><select id="mg-n-ms" title="${h(tr("mg.f.milestone"))}">${mOpts("")}</select>`)
      + (list.length ? `<table class="mg-items mg-tasks"><colgroup><col class="w-chk"><col><col class="w-who"><col class="w-date"><col class="w-ms"><col class="w-st"><col class="w-x"></colgroup>
        <thead><tr><th></th><th>${h(tr("mg.f.title"))}</th><th>${h(tr("mg.f.assignee"))}</th><th>${h(tr("mg.f.due"))}</th>
        <th>${h(tr("mg.f.milestone"))}</th><th>${h(tr("mg.f.state"))}</th><th></th></tr></thead><tbody>${list.map((i) => {
          const late = i.status !== "done" && i.due_date && i.due_date < t0;
          return `<tr data-item="${h(i.id)}" data-kind="task" class="${i.status === "done" ? "done" : ""}${late ? " late" : ""}">
            <td><input type="checkbox" ${i.lifecycle ? 'disabled title="' + h(tr("lc.menu")) + '"' : 'data-f="status"'}${i.status === "done" ? " checked" : ""} aria-label="${h(tr("mg.ts.done"))}"></td>
            <td><textarea data-f="title" class="mg-grow" rows="1" maxlength="2000">${h(i.title)}</textarea></td>
            <td><input type="text" data-f="assignee" value="${h(i.assignee || "")}" maxlength="120"></td>
            <td><input type="date" data-f="due_date" value="${h(i.due_date || "")}"></td>
            <td><select data-f="milestone_id">${mOpts(i.milestone_id || "")}</select></td>
            <td>${itemState(i, `<select data-f="status">${opts(TASK_ST, i.status, "mg.ts.")}</select>`)}</td><td>${delBtn}</td></tr>`;
        }).join("")}</tbody></table>` : `<p class="hint">${h(tr("mg.empty.tasks"))}</p>`);
    wireAdd("task", () => ({ title: $("mg-n-title").value.trim(), assignee: $("mg-n-assignee").value, due_date: $("mg-n-due").value, milestone_id: $("mg-n-ms").value }));
    wireItems($("mg-pane"));
    wireGrow($("mg-pane"));
  }

  function paneMiles() {
    const list = items("milestone"), tasks = items("task"), t0 = today();
    $("mg-pane").innerHTML = addForm("milestone", `<input type="text" id="mg-n-title" placeholder="${h(tr("mg.mile.ph"))}" maxlength="200">
        <input type="date" id="mg-n-due" title="${h(tr("mg.f.due"))}">`)
      + (list.length ? `<table class="mg-items"><thead><tr><th>${h(tr("mg.f.title"))}</th><th>${h(tr("mg.f.due"))}</th><th>${h(tr("mg.f.state"))}</th>
        <th>${h(tr("mg.f.tasksDone"))}</th><th></th></tr></thead><tbody>${list.map((i) => {
          const mt = tasks.filter((x) => x.milestone_id === i.id), done = mt.filter((x) => x.status === "done").length;
          const late = i.status !== "reached" && i.due_date && i.due_date < t0;
          return `<tr data-item="${h(i.id)}" data-kind="milestone" class="${i.status === "reached" ? "done" : ""}${late ? " late" : ""}">
            <td><input type="text" data-f="title" value="${h(i.title)}" maxlength="200"></td>
            <td><input type="date" data-f="due_date" value="${h(i.due_date || "")}"></td>
            <td>${itemState(i, `<select data-f="status">${opts(MILE_ST, i.status, "mg.ms.")}</select>`)}</td>
            <td class="num">${mt.length ? `${done}/${mt.length}` : "<span class=\"mg-dim\">—</span>"}</td><td>${delBtn}</td></tr>`;
        }).join("")}</tbody></table>` : `<p class="hint">${h(tr("mg.empty.miles"))}</p>`);
    wireAdd("milestone", () => ({ title: $("mg-n-title").value.trim(), due_date: $("mg-n-due").value }));
    wireItems($("mg-pane"));
  }

  function paneDels() {
    const list = items("deliverable");
    $("mg-pane").innerHTML = addForm("deliverable", `<input type="text" id="mg-n-title" placeholder="${h(tr("mg.del.ph"))}" maxlength="200">
        <select id="mg-n-type" title="${h(tr("mg.f.type"))}">${opts(DEL_TYPES, "folios", "mg.dt.")}</select>`)
      + (list.length ? `<table class="mg-items"><thead><tr><th>${h(tr("mg.f.title"))}</th><th>${h(tr("mg.f.type"))}</th><th>${h(tr("mg.f.rev"))}</th>
        <th>${h(tr("mg.f.state"))}</th><th>${h(tr("mg.f.issued"))}</th><th></th><th></th></tr></thead><tbody>${list.map((i) => `
          <tr data-item="${h(i.id)}" data-kind="deliverable" class="${i.status === "approved" ? "done" : ""}">
            <td><input type="text" data-f="title" value="${h(i.title)}" maxlength="200"></td>
            <td><select data-f="type">${opts(DEL_TYPES, i.type, "mg.dt.")}</select></td>
            <td><input type="text" class="mg-rev" data-f="revision" value="${h(i.revision || "")}" maxlength="10"></td>
            <td>${itemState(i, `<select data-f="status">${opts(DEL_ST, i.status, "mg.ds.")}</select>`)}</td>
            <td><input type="date" data-f="issued_date" value="${h(i.issued_date || "")}"></td>
            <td><button type="button" class="mg-btn small" data-nextrev>${h(tr("mg.nextRev"))}</button></td><td>${delBtn}</td></tr>`).join("")}</tbody></table>`
        : `<p class="hint">${h(tr("mg.empty.dels"))}</p>`);
    wireAdd("deliverable", () => ({ title: $("mg-n-title").value.trim(), type: $("mg-n-type").value }));
    wireItems($("mg-pane"));
  }

  function paneHistory() {
    const hist = st.data.history;
    $("mg-pane").innerHTML = `<table class="mg-items mg-history"><thead><tr><th>${h(tr("mg.h.when"))}</th><th>${h(tr("mg.h.what"))}</th>
      <th class="num">${h(tr("mg.h.changes"))}</th><th class="num">DRC</th><th></th></tr></thead><tbody>${hist.map((r) => `
        <tr class="${r.head ? "current" : ""}"><td class="mg-dim">${h(fmtTs(r.created_at))}</td>
          <td>${h(r.tool === "import" ? tr("mg.h.import") : (r.intent || r.tool))}${r.intent && r.tool && r.intent !== r.tool ? `<small>${h(r.tool)}</small>` : ""}</td>
          <td class="num">${r.changes || ""}</td>
          <td class="num">${r.drc.error ? `<span class="mg-bad">${r.drc.error}</span>` : ""}${r.drc.warning ? ` <span class="mg-warn">+${r.drc.warning}</span>` : ""}</td>
          <td>${r.head ? `<span class="mg-chip st-delivered">${h(tr("mg.h.current"))}</span>`
            : `<button type="button" class="mg-btn small" data-restore="${h(r.revision_id)}" data-when="${h(fmtTs(r.created_at))}">${h(tr("mg.h.restore"))}</button>`}</td></tr>`).join("")}</tbody></table>`;
    $("mg-pane").querySelectorAll("[data-restore]").forEach((b) => {
      b.onclick = () => {
        if (!window.confirm(tr("mg.h.restore.ask", { d: b.dataset.when }))) return;
        guarded(async () => {
          const r = await api("POST", `/projects/${encodeURIComponent(st.pid)}/tools/rollback_change`,
            { params: { revision_id: b.dataset.restore }, intent_text: `EtapX Manage: ${tr("mg.h.restore")} ${b.dataset.when}` });
          // the editor shows this project: reload it
          if (typeof state !== "undefined" && state.projectId === st.pid && typeof openProject === "function") await openProject(st.pid);
          return r;
        }, tr("mg.h.restored"));
      };
    });
  }

  // ---- entry point -----------------------------------------------------------------------------
  async function enter(designProjectId) {
    st.designPid = designProjectId || null;
    st.openPid = null;
    if (st.pid) { await refresh(""); return; }  // (renderSheet re-docks the assistant)
    renderDashboard();
    try { await loadDashboard(); } catch (e) { st.projects = []; }
    renderDashboard();
  }
  window.electraManage = { state: () => ({ pid: st.pid, tab: st.tab, projects: st.projects ? st.projects.length : null }), openSheet, closeSheet, openInDesign, openAI,
    // the dashboard reloads (a project was just shared with me); a project sheet on screen stays as it is
    reload: async () => { if (!st.pid && st.projects) { await loadDashboard(); renderDashboard(); } } };
  if (window.electraRegisterModule) {
    window.electraRegisterModule({
      id: "manage", name: "EtapX Manage", desc: "mod.manage.desc", tagline: "tbar.tagline.manage",
      viewId: "manage-view", icon: ICON, enter, projectId: () => { const id = st.openPid || st.pid; return isDesignProject(id) ? id : null; }, first: true, leave: unmountAI,
    });
  }
  if (typeof onLanguageChange === "function") onLanguageChange(() => { if (!view.hidden) { if (st.pid) renderSheet(); else renderDashboard(); } });

  (function injectStyles() {
    const css = document.createElement("style");
    css.textContent = `
body[data-module="manage"] #toolbar, body[data-module="manage"] > main { display: none; }
body[data-module="manage"] .prefs-menu .pref-row:has(#pref-toolbar),
body[data-module="manage"] .prefs-menu .pref-row:has(#pref-junction),
body[data-module="manage"] #dock-reset { display: none; }
#manage-view { flex: 1; min-height: 0; overflow-y: auto; background: var(--bg); }
#manage-view[hidden] { display: none; }
:root[data-theme="etap"] #manage-view { background: transparent; }
#manage-view .mg-main { max-width: none; margin: 0; padding: 16px 20px 32px; }  /* the whole width of the window */
#manage-view .mg-head h2 { margin: 0; }
#manage-view .mg-bar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin: 14px 0 12px; }
#manage-view .mg-bar input[type="search"] { flex: 1 1 260px; max-width: 420px; }
#manage-view .mg-bar input, #manage-view .mg-bar select, #manage-view .mg-add input, #manage-view .mg-add select,
#manage-view .mg-field input, #manage-view .mg-field select, #manage-view .mg-field textarea {
  padding: 6px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 13px; box-sizing: border-box; }
#manage-view .mg-bar input[type="checkbox"] { padding: 0; }
#manage-view .mg-chk { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: var(--ink-soft); }
#manage-view .mg-table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
#manage-view table { width: 100%; border-collapse: collapse; font-size: 13px; }
#manage-view #mg-table thead th { position: relative; }
#manage-view .mg-lc-box { margin: -4px 0 14px; }
#manage-view .mg-lc-ro { min-height: 30px; display: flex; align-items: center; }
#manage-view .mg-lcbtn { display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; padding: 2px; border-radius: 6px; cursor: pointer; color: var(--ink-soft); font-size: 10px; }
#manage-view .mg-lcbtn:hover { background: var(--hover); }
#manage-view .mg-dt-open { border: 0; background: none; padding: 2px; margin: -2px; border-radius: 6px; cursor: pointer; line-height: 0; }
#manage-view .mg-dt-open:hover { background: var(--hover); box-shadow: 0 0 0 1px var(--accent); }
#manage-view .mg-dt-open:hover .mg-sch, #manage-view .mg-dt-open:hover .mg-twin { transform: scale(1.12); }
#manage-view .mg-dt-open .mg-sch, #manage-view .mg-dt-open .mg-twin { transition: transform .1s ease; margin-left: 0; }
/* the deletion column stays visible on the right, like the project column on the left */
#manage-view #mg-table tr > th.c-open, #manage-view #mg-table tr > td.c-open { position: sticky; right: 0; z-index: 1; background: var(--panel); }
#manage-view #mg-table thead tr > th.c-open { z-index: 3; background: linear-gradient(var(--panel-2, transparent), var(--panel-2, transparent)), var(--panel); }
#manage-view #mg-table .mg-row:hover > td.c-open, #manage-view #mg-table .mg-row:focus-visible > td.c-open { background: linear-gradient(var(--hover), var(--hover)), var(--panel); }
#manage-view #mg-table tr.drop-into > td.c-open { background: linear-gradient(var(--accent-soft, rgba(26,86,219,.10)), var(--accent-soft, rgba(26,86,219,.10))), var(--panel); }
#manage-view #mg-table td.c-open, #manage-view #mg-table th.c-open { width: 44px; text-align: center; }
#manage-view #mg-table .mg-colgrip { position: absolute; top: 0; right: -4px; width: 9px; height: 100%; cursor: col-resize; z-index: 1; touch-action: none; }
#manage-view #mg-table .mg-colgrip::after { content: ""; position: absolute; left: 4px; top: 25%; height: 50%; width: 1px; background: var(--line); }
#manage-view #mg-table th:hover .mg-colgrip::after, #manage-view #mg-table .mg-colgrip.active::after { background: var(--accent); width: 2px; left: 3px; top: 0; height: 100%; }
#manage-view #mg-table th:last-child .mg-colgrip { right: 0; }
#manage-view #mg-table.mg-fixed th, #manage-view #mg-table.mg-fixed td { overflow: hidden; text-overflow: ellipsis; }
#manage-view #mg-table.mg-fixed .c-project strong { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; min-width: 0; }
#manage-view #mg-table.mg-fixed .mg-tree { min-width: 0; }
body.mg-colresizing { cursor: col-resize; user-select: none; }
#manage-view th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); font-weight: 600;
  padding: 9px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; background: var(--panel-2, transparent); }
#manage-view td { padding: 8px 10px; border-bottom: 1px solid var(--line); vertical-align: middle; }
#manage-view tbody tr:last-child td { border-bottom: none; }
#manage-view .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
#manage-view th.c-folios, #manage-view th.c-devices, #manage-view th.c-drc, #manage-view th.c-tasks, #manage-view th.c-dels { text-align: right; }
#manage-view .mg-row { cursor: pointer; }
#manage-view .mg-row:hover, #manage-view .mg-row:focus { background: var(--hover); outline: none; }
#manage-view .mg-row.current { box-shadow: inset 3px 0 0 var(--accent); }
#manage-view td small { display: block; font-size: 11.5px; color: var(--ink-soft); margin-top: 2px; }
#manage-view .c-project strong { font-weight: 600; }
#manage-view .mg-dim { color: var(--ink-soft); }
#manage-view .mg-bad { color: var(--error, #c0392b); font-weight: 600; }
#manage-view small.mg-bad { font-weight: 500; }
#manage-view .mg-warn { color: #b7791f; }
#manage-view .mg-chip { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11.5px; font-weight: 600; white-space: nowrap;
  background: var(--field); color: var(--ink-soft); border: 1px solid var(--line); }
#manage-view .mg-chip.st-in_progress { background: #e8f0fe; color: #1a56db; border-color: #c3d5fb; }
#manage-view .mg-chip.st-review { background: #fff4e0; color: #9a5b00; border-color: #f4d8a8; }
#manage-view .mg-chip.st-delivered { background: #e6f6ec; color: #1d7a45; border-color: #bfe6cd; }
#manage-view .mg-chip.arch { background: #f3f3f3; color: #888; }
:root[data-theme="dark"] #manage-view .mg-chip, :root[data-theme="etap"] #manage-view .mg-chip { background: transparent; }
#manage-view .mg-sheet-head { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; margin-bottom: 14px; }
#manage-view .mg-sheet-title { flex: 1 1 240px; flex-wrap: wrap; display: flex; align-items: center; gap: 10px; min-width: 0; }
#manage-view .mg-sheet-title h2 { margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#manage-view .mg-back, #manage-view .mg-btn { padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink);
  font: inherit; font-size: 12.5px; cursor: pointer; white-space: nowrap; }
#manage-view .mg-back:hover, #manage-view .mg-btn:hover { background: var(--hover); }
#manage-view .mg-btn.small { padding: 3px 8px; font-size: 11.5px; }
#manage-view .mg-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 16px; }
#manage-view .mg-kpi { padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); display: flex; flex-direction: column; gap: 2px; }
#manage-view .mg-kpi span { font-size: 11px; color: var(--ink-soft); text-transform: uppercase; letter-spacing: .04em; }
#manage-view .mg-kpi strong { font-size: 22px; font-variant-numeric: tabular-nums; }
#manage-view .mg-kpi small { font-size: 11.5px; color: var(--ink-soft); }
#manage-view .mg-kpi.bad strong, #manage-view .mg-kpi.bad small { color: var(--error, #c0392b); }
#manage-view .mg-kpi.warn strong { color: #b7791f; }
#manage-view .mg-tabs { display: flex; gap: 2px; border-bottom: 1px solid var(--line); margin-bottom: 12px; overflow-x: auto; }
#manage-view .mg-tab { padding: 8px 14px; border: none; border-bottom: 2px solid transparent; background: none; color: var(--ink-soft); font: inherit; font-weight: 600;
  font-size: 13px; cursor: pointer; display: inline-flex; gap: 6px; align-items: center; white-space: nowrap; }
#manage-view .mg-tab.on { color: var(--accent); border-bottom-color: var(--accent); }
#manage-view .mg-tab em { font-style: normal; font-size: 11px; padding: 0 6px; border-radius: 999px; background: var(--field); color: var(--ink-soft); }
#manage-view .mg-msg { margin: 0 0 8px; min-height: 1em; font-size: 12.5px; color: #1d7a45; }
#manage-view .mg-msg:empty { display: none; }
#manage-view .mg-msg.err { color: var(--error, #c0392b); }
#manage-view .mg-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px 16px; max-width: 900px; }
#manage-view .mg-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--ink-soft); }
#manage-view .mg-env-subs { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink); cursor: pointer; }
#manage-view .mg-env-subs input { margin: 0; }
#manage-view .mg-field input, #manage-view .mg-field select, #manage-view .mg-field textarea { font: inherit; font-size: 13px; color: var(--ink); }
#manage-view .wide { grid-column: 1 / -1; }
#manage-view .mg-actions { display: flex; gap: 8px; }
#manage-view .mg-add { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
#manage-view .mg-add input[type="text"]:first-child, #manage-view .mg-add textarea.mg-grow { flex: 1 1 260px; }
#manage-view textarea.mg-grow { white-space: pre-wrap; display: block; width: 100%; box-sizing: border-box; min-height: 30px; resize: vertical; overflow: hidden; line-height: 1.4;
  font: inherit; font-size: 13px; color: var(--ink); padding: 5px 8px; border-radius: 6px; border: 1px solid var(--line); background: var(--field); }
#manage-view .mg-items textarea.mg-grow { border-color: transparent; background: transparent; padding: 4px 6px; border-radius: 5px; }
#manage-view .mg-items textarea.mg-grow:hover { border-color: var(--line); }
#manage-view textarea.mg-grow:focus { border-color: var(--accent); background: var(--field); outline: none; }
#manage-view .mg-items.mg-tasks td { vertical-align: top; }
#manage-view .mg-items { border: 1px solid var(--line); border-radius: 10px; background: var(--panel); overflow: hidden; }
#manage-view .mg-items td { padding: 4px 6px; }
#manage-view .mg-items input[type="text"], #manage-view .mg-items input[type="date"], #manage-view .mg-items select {
  width: 100%; box-sizing: border-box; border: 1px solid transparent; background: transparent; padding: 4px 6px; border-radius: 5px; font: inherit; font-size: 13px; color: var(--ink); }
#manage-view .mg-items input:hover, #manage-view .mg-items select:hover { border-color: var(--line); }
#manage-view .mg-items input:focus, #manage-view .mg-items select:focus { border-color: var(--accent); background: var(--field); outline: none; }
#manage-view .mg-items .mg-rev { width: 60px; }
#manage-view .mg-items tr.done [data-f="title"] { text-decoration: line-through; color: var(--ink-soft); }
#manage-view .mg-items tr.late input[data-f="due_date"] { color: var(--error, #c0392b); font-weight: 600; }
#manage-view .mg-items tr.current td { background: var(--accent-soft); }
#manage-view .mg-x { width: 26px; height: 26px; border: none; border-radius: 5px; background: none; color: var(--ink-soft); cursor: pointer; font-size: 16px; }
#manage-view .mg-x:hover { background: var(--hover); color: var(--error, #c0392b); }
#manage-view .mg-history td { padding: 8px 10px; }
#manage-view .mg-head { display: flex; align-items: flex-start; gap: 16px; flex-wrap: wrap; }
#manage-view .mg-head > div:first-child { flex: 1; min-width: 0; }
#manage-view .mg-head-actions { display: flex; gap: 8px; flex-wrap: wrap; }
#manage-view .mg-head-actions .mg-btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; }
#manage-view .mg-head-actions svg { width: 17px; height: 17px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
#manage-view a.mg-btn { text-decoration: none; display: inline-flex; align-items: center; box-sizing: border-box; line-height: normal; }
#manage-view .mg-btn.danger { color: var(--error, #c0392b); }
#manage-view .mg-btn:disabled { opacity: .55; cursor: default; }
#manage-view .mg-open { white-space: nowrap; }
#manage-view .mg-rowact { white-space: nowrap; text-align: right; }
#manage-view .mg-renp { margin-left: 6px; font-size: 14px; }
#manage-view .mg-ren { font-size: 15px; flex: 0 0 auto; }
#manage-view .mg-ren-input { font: inherit; font-size: 20px; font-weight: 700; padding: 2px 8px; border: 1px solid var(--accent); border-radius: 6px;
  background: var(--field); color: var(--ink); min-width: 0; width: min(520px, 100%); }
#manage-view .mg-rowact > * { vertical-align: middle; }
#manage-view .mg-delp { margin-left: 6px; display: inline-flex; align-items: center; justify-content: center; }
#manage-view .mg-delp svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
#manage-view .mg-ver { display: inline-block; padding: 1px 7px; border-radius: 5px; font-weight: 700; font-size: 12px; border: 1px solid var(--line); background: var(--field); }
#manage-view .mg-ver.big { font-size: 12.5px; padding: 2px 9px; }
#manage-view .mg-sec { margin-top: 22px; max-width: 900px; }
#manage-view .mg-sec h3 { margin: 0 0 10px; font-size: 13px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); }
#manage-view .mg-sec .mg-actions { flex-wrap: wrap; align-items: center; }
#manage-view .mg-sec .mg-actions .mg-btn { display: inline-flex; align-items: center; height: 32px; box-sizing: border-box; margin: 0; }
#manage-view .mg-sec textarea { font-family: ui-monospace, Consolas, monospace; font-size: 12.5px; }
#manage-view .mg-help { margin: 0 0 10px; font-size: 12.5px; color: var(--ink-soft); max-width: 900px; }
#manage-view .mg-note.warn { margin: 0 0 10px; padding: 7px 10px; border-radius: 6px; background: #fff4e0; color: #9a5b00; font-size: 12.5px; }
:root[data-theme="dark"] #manage-view .mg-note.warn { background: transparent; border: 1px solid #b7791f; color: #e0a54a; }
#manage-view .mg-items input.mg-v-label[type="text"], #manage-view .mg-add input.mg-v-label { width: 90px; font-weight: 700; }
#manage-view .mg-add input.mg-v-label:first-child { flex: 0 0 90px; }
#manage-view .mg-vact { white-space: nowrap; }
#manage-view .mg-vact > * { margin: 2px 2px 2px 0; vertical-align: middle; }
#manage-view .mg-versions td:nth-child(5), #manage-view .mg-versions td:nth-child(6) { white-space: nowrap; }
#manage-view .mg-items tr.obsolete input { color: var(--ink-soft); }
#manage-view .mg-pane { overflow-x: auto; }
#manage-view .mg-tasks { table-layout: fixed; }
/* hierarchy and types */
#manage-view .mg-tree { display: flex; align-items: center; gap: 4px; min-width: 170px; }
#manage-view #mg-table td, #manage-view #mg-table th { padding-left: 8px; padding-right: 8px; }
#manage-view .mg-twisty { width: 22px; height: 22px; flex: 0 0 22px; display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--line); background: var(--field, transparent); color: var(--ink); cursor: pointer; padding: 0; border-radius: 5px; }
#manage-view .mg-twisty svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round;
  transition: transform .12s ease; }
#manage-view .mg-twisty[aria-expanded="true"] svg { transform: rotate(90deg); }
#manage-view .mg-twisty:hover { background: var(--hover); border-color: var(--accent); color: var(--accent); }
#manage-view .mg-twin { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 20px; margin-left: 3px; border-radius: 4px;
  border: 1px solid #d7c3f5; background: #f4edfd; color: #6d28d9; vertical-align: middle; }
#manage-view .mg-twin svg, #manage-view .mg-open3d-btn svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; }
:root[data-theme="dark"] #manage-view .mg-twin, :root[data-theme="etap"] #manage-view .mg-twin { background: transparent; color: #b794f6; border-color: #5b3e8f; }
#manage-view .mg-see { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 20px; margin-left: 3px; border-radius: 4px;
  border: 1px solid #f5c9a8; background: #fdf1e7; color: #c2410c; vertical-align: middle; }
#manage-view .mg-see svg, #manage-view .mg-opensee-btn svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; }
:root[data-theme="dark"] #manage-view .mg-see, :root[data-theme="etap"] #manage-view .mg-see { background: transparent; color: #fb923c; border-color: #7c3a12; }
#manage-view .mg-dt-open:hover .mg-see { transform: scale(1.12); } #manage-view .mg-dt-open .mg-see { transition: transform .1s ease; margin-left: 0; }
#manage-view .mg-open3d { color: #6d28d9; }
#manage-view .mg-open3d-btn { display: inline-flex; align-items: center; gap: 6px; color: #6d28d9; }
#manage-view td.c-schematic { white-space: nowrap; }
.mg-tn-twin { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--ink-soft); }
.mg-tn-twin input { width: auto !important; margin: 0; }
.mg-modal .mg-types .mg-twin-opt { border-top: 1px dashed var(--line); padding-top: 6px; }
#manage-view .mg-code { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 12px; font-weight: 600; white-space: nowrap;
  font-family: ui-monospace, SFMono-Regular, Consolas, monospace; color: var(--ink); background: var(--field); border: 1px solid var(--line); }
#manage-view .mg-envchip { display: inline-block; padding: 1px 7px; border-radius: 999px; font-size: 11.5px; font-weight: 600; white-space: nowrap; cursor: default;
  color: #0e7490; background: color-mix(in srgb, #0891b2 12%, transparent); border: 1px solid color-mix(in srgb, #0891b2 35%, transparent); }
#manage-view .mg-envchip.off { opacity: .6; text-decoration: line-through; }
#manage-view .mg-shchip { display: inline-flex; align-items: center; gap: 4px; margin-left: 8px; padding: 1px 7px 1px 5px; border-radius: 999px; vertical-align: 1px;
  font-size: 11px; font-weight: 700; letter-spacing: .02em; white-space: nowrap; cursor: default;
  color: #7c3aed; background: color-mix(in srgb, #7c3aed 11%, transparent); border: 1px solid color-mix(in srgb, #7c3aed 35%, transparent); }
#manage-view .mg-tree .mg-shchip { flex: none; margin-left: 6px; }
#manage-view tr.shared .mg-tree strong { white-space: nowrap; }
#manage-view #mg-table.mg-fixed tr.shared .mg-tree strong { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
#manage-view #mg-table tr.ctx > td { opacity: .55; }
/* one line per project: the same row height everywhere (a long text is cut, its full value in the tooltip) */
#manage-view #mg-table tbody td { white-space: nowrap; vertical-align: middle; }
#manage-view #mg-table tbody td.c-next, #manage-view #mg-table tbody td.c-client, #manage-view #mg-table tbody td.c-affair { max-width: 240px; overflow: hidden; text-overflow: ellipsis; }
#manage-view #mg-table tbody td.c-next small { display: inline; margin: 0 0 0 6px; }
#manage-view #mg-table tbody .c-project strong { white-space: nowrap; }
#manage-view #mg-table tr.ctx:hover > td, #manage-view #mg-table tr.ctx:focus > td { opacity: .85; }
#manage-view .mg-sochip { display: inline-flex; align-items: center; gap: 3px; flex: none; margin-left: 8px; padding: 0 6px 0 4px; border-radius: 999px; font-size: 11px; font-weight: 700;
  line-height: 17px; color: #7c3aed; border: 1px dashed color-mix(in srgb, #7c3aed 50%, transparent); cursor: default; }
#manage-view .mg-sochip svg { width: 11px; height: 11px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; }
#manage-view .mg-shareout { margin: 0 0 12px; padding: 8px 12px; border-radius: 8px; border: 1px solid color-mix(in srgb, #7c3aed 25%, var(--line)); background: var(--panel); font-size: 13px; }
#manage-view .mg-shareout[hidden] { display: none; }
#manage-view .mg-so-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
#manage-view .mg-so-head svg { width: 15px; height: 15px; fill: none; stroke: #7c3aed; stroke-width: 2; stroke-linecap: round; }
#manage-view .mg-so-head .mg-btn { margin-left: auto; padding: 3px 10px; font-size: 12.5px; }
#manage-view .mg-tree:has(.mg-sochip) strong { white-space: nowrap; }
#manage-view .mg-so-groups { display: flex; flex-direction: column; gap: 6px; }
#manage-view .mg-so-g { display: grid; grid-template-columns: minmax(120px, 200px) 1fr; gap: 10px; align-items: start; }
#manage-view .mg-so-org { font-weight: 600; padding-top: 3px; } #manage-view .mg-so-org small { color: var(--ink-soft); font-weight: 500; }
#manage-view .mg-so-ps { display: flex; flex-wrap: wrap; gap: 6px; }
#manage-view .mg-so-p { display: inline-flex; flex-direction: column; padding: 3px 9px; border-radius: 6px; background: var(--field); border: 1px solid var(--line); line-height: 1.3; }
#manage-view .mg-so-p small { color: var(--ink-soft); font-size: 11.5px; }
#manage-view .mg-so-p.off { opacity: .7; border-style: dashed; }
#manage-view .mg-origin { display: inline-flex; align-items: center; gap: 14px; padding-left: 14px; margin-left: 2px; border-left: 1px solid var(--line); }
#manage-view .mg-origin[hidden] { display: none; }
#manage-view .mg-shchip svg { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; }
#manage-view .mg-shchip.big { font-size: 12.5px; padding: 2px 9px 2px 7px; margin-left: 6px; }
#manage-view .mg-shchip.big svg { width: 14px; height: 14px; }
#manage-view #mg-table tr.shared > td.c-project { box-shadow: inset 3px 0 0 color-mix(in srgb, #7c3aed 55%, transparent); }
#manage-view .mg-shbanner { display: flex; align-items: center; gap: 8px; margin: 0 0 12px; padding: 8px 12px; border-radius: 8px; font-size: 13px;
  color: var(--ink); background: color-mix(in srgb, #7c3aed 8%, transparent); border: 1px solid color-mix(in srgb, #7c3aed 25%, transparent); }
#manage-view .mg-shbanner svg { flex: none; width: 16px; height: 16px; fill: none; stroke: #7c3aed; stroke-width: 2; stroke-linecap: round; }
#manage-view .mg-code.big { font-size: 14px; padding: 2px 9px; }
#manage-view td.c-code, #manage-view td.c-env { white-space: nowrap; }
#manage-view .mg-fold { display: inline-flex; gap: 6px; }
#manage-view .mg-fold .mg-btn { display: inline-flex; align-items: center; gap: 5px; }
#manage-view .mg-fold svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
#manage-view .mg-fold .mg-btn:disabled { opacity: .45; cursor: default; }
#manage-view .mg-twisty-sp { display: inline-block; width: 22px; flex: 0 0 22px; }
#manage-view .mg-grip { flex: 0 0 12px; width: 12px; margin-left: -4px; color: var(--ink-soft); font-size: 11px; letter-spacing: -2px; cursor: grab; opacity: 0; user-select: none; }
#manage-view .mg-row:hover .mg-grip { opacity: .7; }
#manage-view .mg-row.dragging { opacity: .45; }
#manage-view #mg-table tr.drop-before > td { box-shadow: inset 0 2px 0 var(--accent); }
#manage-view #mg-table tr.drop-after > td { box-shadow: inset 0 -2px 0 var(--accent); }
#manage-view #mg-table tr.drop-into > td { background: var(--accent-soft, rgba(26,86,219,.10)); box-shadow: inset 0 2px 0 var(--accent), inset 0 -2px 0 var(--accent); }
#manage-view #mg-table tr.drop-into > td:first-child { box-shadow: inset 2px 2px 0 var(--accent), inset 0 -2px 0 var(--accent); }
#manage-view #mg-table tr.drop-into .c-project strong::after { content: "  ↳ " attr(data-into); font-weight: 500; font-size: 11.5px; color: var(--accent); }
#manage-view .mg-nk { display: inline; margin: 0 0 0 6px; }
#manage-view tr.sub .c-project strong { font-weight: 500; }
#manage-view .c-typecell { white-space: nowrap; }
#manage-view .mg-cat { display: inline-block; padding: 1px 7px; margin-right: 4px; border-radius: 4px; font-size: 11px; font-weight: 600; white-space: nowrap;
  color: var(--ink); background: var(--field); border: 1px solid var(--line); }
#manage-view .mg-sch { display: inline-flex; align-items: center; justify-content: center; width: 24px; height: 20px; border-radius: 4px; border: 1px solid var(--line); vertical-align: middle; }
#manage-view .mg-sch svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
#manage-view .mg-sch.on { color: #1a56db; border-color: #c3d5fb; background: #eef3fe; }
#manage-view .mg-sch.off { color: #9aa3b2; border-style: dashed; background: transparent; }
#manage-view .mg-sch.off .x { stroke: #c0392b; }
#manage-view .mg-sch.hd { border: 0; background: transparent; width: auto; height: auto; }
:root[data-theme="dark"] #manage-view .mg-sch.on, :root[data-theme="etap"] #manage-view .mg-sch.on { background: transparent; color: #7aa7ff; border-color: #3b5b9a; }
#manage-view .mg-sch + .mg-ver, #manage-view .mg-cat + .mg-sch { margin-left: 2px; }
#manage-view td.c-schematic, #manage-view th.c-schematic { text-align: center; width: 1%; }
#manage-view .mg-sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
#manage-view .mg-cols-wrap { position: relative; margin-left: auto; }
#manage-view #mg-cols { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
#manage-view #mg-cols svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
#manage-view .mg-cols-pop { position: absolute; right: 0; top: calc(100% + 6px); z-index: 30; min-width: 220px; padding: 10px 12px; display: flex; flex-direction: column; gap: 6px;
  background: var(--panel, #fff); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 8px 24px rgba(0,0,0,.15); }
#manage-view .mg-cols-pop[hidden] { display: none; }
#manage-view .mg-cols-h { font-size: 12px; color: var(--ink-soft); margin-bottom: 2px; }
#manage-view .mg-cols-pop .mg-link { align-self: flex-start; margin-top: 4px; background: none; border: 0; padding: 0; color: var(--accent, #1a56db); cursor: pointer; font-size: 12px; }
#manage-view .mg-cols-pop .mg-link:disabled { color: var(--ink-soft); cursor: default; }
#manage-view .mg-type { display: inline-block; padding: 1px 7px; border-radius: 4px; font-size: 11px; font-weight: 600; white-space: nowrap; border: 1px solid var(--line); }
#manage-view .mg-type.t-design { color: #1a56db; border-color: #c3d5fb; background: #eef3fe; }
#manage-view .mg-type.t-manage { color: #6b4fbb; border-color: #dcd2f5; background: #f5f2fd; }
:root[data-theme="dark"] #manage-view .mg-type, :root[data-theme="etap"] #manage-view .mg-type { background: transparent; }
#manage-view .mg-crumbs { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12.5px; color: var(--ink-soft); margin: -4px 0 8px; }
#manage-view .mg-crumbs a { color: var(--accent); text-decoration: none; }
#manage-view .mg-crumbs a:hover { text-decoration: underline; }
.mg-bd { position: fixed; inset: 0; background: var(--backdrop, rgba(20,26,33,.35)); display: flex; align-items: center; justify-content: center; z-index: 1000; padding: 16px; }
.mg-modal { width: min(520px, 100%); margin: 0; display: flex; flex-direction: column; gap: 12px; }
.mg-modal h3 { margin: 0; }
.mg-modal .mg-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--ink-soft); }
.mg-modal input[type="text"], .mg-modal select { padding: 7px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 13px; }
.mg-modal .mg-types { border: 1px solid var(--line); border-radius: 8px; padding: 6px 12px 10px; margin: 0; display: flex; flex-direction: column; gap: 6px; font-size: 13px; }
.mg-modal .mg-types label { display: flex; align-items: center; gap: 8px; color: var(--ink); cursor: pointer; margin: 0; }
.mg-modal .mg-types input { width: auto; margin: 0; flex: 0 0 auto; }
.mg-modal .mg-types legend { font-size: 12px; color: var(--ink-soft); padding: 0 4px; }
.mg-modal .mg-actions { display: flex; gap: 8px; }
.mg-modal.mg-wide { width: min(860px, 100%); max-height: calc(100vh - 40px); overflow-y: auto; }
.mg-modal .mg-modal-form { display: flex; flex-direction: column; gap: 12px; }
.mg-modal textarea, .mg-modal input[type="date"], .mg-modal input[type="number"] { padding: 7px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 13px; box-sizing: border-box; }
.mg-modal p { margin: 0; font-size: 12.5px; }
.mg-modal .mg-chk { display: flex; align-items: center; justify-content: flex-start; gap: 8px; font-size: 13px; color: var(--ink); }
.mg-modal .mg-chk input { width: auto !important; flex: 0 0 auto; margin: 0; }
.mg-tpl-list { display: flex; flex-direction: column; gap: 8px; }
.mg-modal .mg-tpl-exists { color: #9a5b00; background: #fff4e0; border: 1px solid #f4d8a8; border-radius: 6px; padding: 6px 9px; }
.mg-tpl-row { display: flex; gap: 12px; align-items: center; justify-content: space-between; padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; flex-wrap: wrap; }
.mg-tpl-txt { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1 1 260px; font-size: 13px; }
.mg-tpl-txt small { font-size: 12px; }
.mg-tpl-act { display: flex; gap: 6px; flex-wrap: wrap; }
.mg-tpl-act button { padding: 5px 10px; font-size: 12.5px; }
.mg-tpl-tree { border: 1px solid var(--line); border-radius: 8px; padding: 8px; max-height: 55vh; overflow: auto; }
.mg-tn { display: flex; flex-direction: column; gap: 4px; }
.mg-tn-row, .mg-tn-it { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
.mg-tn-row .mg-tn-t { flex: 1 1 200px; font-weight: 600; }
.mg-tn-row .mg-btn.small { padding: 4px 8px; font-size: 12px; }
.mg-tn-items { display: flex; flex-direction: column; gap: 4px; margin-left: 22px; padding-left: 8px; border-left: 2px dotted var(--line); }
.mg-tn-it .mg-ti-t { flex: 1 1 200px; }
.mg-tn-it select, .mg-tn-row select { padding: 5px 6px; font-size: 12.5px; }
.mg-ti-o { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: var(--ink-soft); }
.mg-ti-o { flex-wrap: nowrap; }
.mg-ti-o input { width: 70px !important; flex: 0 0 70px; padding: 5px 6px !important; }
.mg-tn-kids { display: flex; flex-direction: column; gap: 8px; margin-left: 22px; padding: 4px 0 4px 10px; border-left: 2px solid var(--line); }
.mg-modal .mg-msg.err { color: var(--error, #c0392b); font-size: 12.5px; margin: 0; }
.mg-modal .mg-msg:empty { display: none; }
.mg-modal .mg-btn { padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12.5px; cursor: pointer; }
#manage-view .mg-attrs small { margin-top: -2px; }
#manage-view .mg-rte { border: 1px solid var(--line); border-radius: 6px; background: var(--field); overflow: hidden; }
#manage-view .mg-rte:focus-within { border-color: var(--accent); }
#manage-view .mg-rte-bar { display: flex; flex-wrap: wrap; gap: 2px; align-items: center; padding: 4px 6px; border-bottom: 1px solid var(--line); background: var(--panel-2, var(--panel)); }
#manage-view .mg-rte-btn { min-width: 28px; height: 26px; padding: 0 6px; border: 1px solid transparent; border-radius: 5px; background: none; color: var(--ink);
  font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; }
#manage-view .mg-rte-btn:hover { background: var(--hover); }
#manage-view .mg-rte-btn.on { background: var(--accent-soft, var(--hover)); border-color: var(--accent); color: var(--accent); }
#manage-view .mg-rte-italic { font-style: italic; } #manage-view .mg-rte-underline { text-decoration: underline; }
#manage-view .mg-rte-strikeThrough { text-decoration: line-through; }
#manage-view .mg-rte-sep { width: 1px; height: 18px; background: var(--line); margin: 0 4px; }
#manage-view .mg-rte-ed { min-height: 260px; height: 260px; resize: vertical; overflow: auto; padding: 10px 12px; color: var(--ink); font-size: 13.5px; line-height: 1.5; outline: none; }
#manage-view .mg-rte.ro .mg-rte-ed { height: auto; min-height: 60px; resize: none; }
#manage-view .mg-rte-ed:empty::before { content: attr(data-ph); color: var(--ink-soft); }
#manage-view .mg-rte-ed h2 { font-size: 17px; margin: 10px 0 6px; } #manage-view .mg-rte-ed h3 { font-size: 15px; margin: 8px 0 4px; }
#manage-view .mg-rte-ed p { margin: 0 0 8px; } #manage-view .mg-rte-ed ul, #manage-view .mg-rte-ed ol { margin: 0 0 8px; padding-left: 22px; }
#manage-view .mg-rte-ed blockquote { margin: 0 0 8px; padding: 2px 10px; border-left: 3px solid var(--line); color: var(--ink-soft); }
#manage-view .mg-rte-ed a { color: var(--accent); }
#manage-view .mg-attr { display: grid; grid-template-columns: 2fr 2fr 1fr 28px; gap: 6px; margin-bottom: 6px; align-items: center; }
#manage-view .mg-attr input { width: 100%; }
#manage-view #mg-attr-rows:empty { display: none; }
#manage-view .mg-tasks .w-chk { width: 36px; } #manage-view .mg-tasks .w-who { width: 130px; } #manage-view .mg-tasks .w-date { width: 140px; }
#manage-view .mg-tasks .w-ms { width: 150px; } #manage-view .mg-tasks .w-st { width: 115px; } #manage-view .mg-tasks .w-x { width: 40px; }
@media (max-width: 900px) { #manage-view .mg-tasks { min-width: 820px; } }
/* AI assistant docked beside the sheet */

#manage-view #mg-dash.ai-on { display: grid; grid-template-columns: minmax(0, 1fr) var(--mg-ai-w, 400px); gap: 18px; align-items: start; }
#manage-view .mg-dash-main { min-width: 0; }

#manage-view #mg-sheet.ai-on { display: grid; grid-template-columns: minmax(0, 1fr) var(--mg-ai-w, 400px); gap: 12px; align-items: start; }
#manage-view .mg-ai-grip { position: absolute; left: 0; top: 0; bottom: 0; width: 8px; cursor: col-resize; z-index: 2; }
#manage-view .mg-ai-grip::after { content: ""; position: absolute; left: 2px; top: 50%; width: 3px; height: 36px; margin-top: -18px; border-radius: 2px; background: var(--line); }
#manage-view .mg-ai-grip:hover::after, body.mg-resizing #manage-view .mg-ai-grip::after { background: var(--accent); }
body.mg-resizing { cursor: col-resize; user-select: none; }
#manage-view .mg-sheet-main { min-width: 0; }
#manage-view .mg-ai-dock { position: sticky; top: 0; height: calc(100vh - 110px); min-height: 420px; display: flex; flex-direction: column;
  border: 1px solid var(--line); border-radius: 12px; background: var(--panel); overflow: hidden; }
#manage-view .mg-ai-dock[hidden] { display: none; }
#manage-view .mg-ai-dock > header { display: flex; align-items: center; justify-content: space-between; padding: 8px 8px 8px 12px; border-bottom: 1px solid var(--line); font-size: 13px; }
#manage-view .mg-ai-slot { flex: 1; min-height: 0; display: flex; flex-direction: column; }
#manage-view #panel-assistant.mg-docked { display: flex; flex-direction: column; flex: 1; min-height: 0; padding: 0; }
#manage-view .mg-etap { font-style: normal; color: #e4002b; font-weight: 700; }
#manage-view .mg-ai-btn { color: var(--accent); font-weight: 600; }
#manage-view .mg-props-btn { display: inline-flex; align-items: center; gap: 6px; }
#manage-view .mg-props-btn svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; }
#manage-view .mg-props-btn.on { background: var(--accent-soft, var(--hover)); border-color: var(--accent); color: var(--accent); }
#manage-view .mg-dock-tabs { display: flex; gap: 2px; min-width: 0; }
#manage-view .mg-dock-tab { border: 0; background: none; color: var(--ink-soft); font: inherit; font-size: 13px; font-weight: 600; padding: 5px 10px;
  border-radius: 6px; cursor: pointer; white-space: nowrap; border-bottom: 2px solid transparent; border-radius: 6px 6px 0 0; }
#manage-view .mg-dock-tab:hover { background: var(--hover); color: var(--ink); }
#manage-view .mg-dock-tab.on { color: var(--ink); border-bottom-color: var(--accent); }
#manage-view .mg-props { flex: 1; min-height: 0; overflow: auto; padding: 12px; }
#manage-view .mg-props[hidden], #manage-view .mg-ai-slot[hidden] { display: none; }
#manage-view .mg-peek { font-size: 13px; }
.mg-desc-tip { position: fixed; z-index: 2000; max-width: 420px; padding: 10px 12px; border-radius: 8px; pointer-events: none;
  background: var(--panel, #fff); color: var(--ink, #1b2530); border: 1px solid var(--line, #dde3ea); box-shadow: 0 10px 28px rgba(0,0,0,.18); font-size: 12.5px; }
.mg-desc-tip[hidden] { display: none; }
.mg-desc-tip strong { display: block; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft, #5f6b78); margin-bottom: 4px; }
.mg-desc-tip p { margin: 0; white-space: pre-line; line-height: 1.45; }
/* the panel open: the list keeps as much room as possible */
#manage-view .mg-main:has(.ai-on:not([hidden])) { padding: 14px 16px 24px; }
#manage-view #mg-dash.ai-on { gap: 12px; overflow-x: clip; }
#manage-view #mg-dash.ai-on .mg-head { align-items: center; }
#manage-view #mg-dash.ai-on .mg-head .cat-sub { display: none; }
#manage-view #mg-dash.ai-on .mg-head h2 { font-size: 18px; white-space: nowrap; }
#manage-view #mg-dash.ai-on .mg-head-actions .mg-btn { padding: 6px 10px; }
#manage-view #mg-dash.ai-on .mg-bar { margin: 10px 0 8px; gap: 8px; }
#manage-view #mg-dash.ai-on .mg-bar input[type="search"] { flex-basis: 180px; }
#manage-view #mg-dash.ai-on #mg-table td, #manage-view #mg-dash.ai-on #mg-table th { padding-left: 6px; padding-right: 6px; }
#manage-view .mg-pk-head { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; font-size: 15px; }
#manage-view .mg-pk, #manage-view .mg-pk-sec { display: flex; flex-direction: column; }
#manage-view .mg-pk-r { display: grid; grid-template-columns: minmax(110px, 40%) 1fr; gap: 10px; padding: 5px 0; border-bottom: 1px solid var(--line); align-items: baseline; }
#manage-view .mg-pk-r > span { color: var(--ink-soft); font-size: 12px; }
#manage-view .mg-pk-r > div { min-width: 0; overflow-wrap: anywhere; }
#manage-view .mg-pk-sec { margin-top: 12px; } #manage-view .mg-pk-sec > span { color: var(--ink-soft); font-size: 12px; font-weight: 600; margin-bottom: 4px; }
#manage-view .mg-pk-sec p { margin: 0; white-space: pre-wrap; line-height: 1.45; }
#manage-view .mg-pk-act { margin-top: 14px; }
#manage-view .mg-row:focus:not(:focus-visible) { background: none; }
#manage-view .mg-subs .mg-tree { min-width: 0; }
#manage-view .mg-props .mg-form { grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); max-width: none; }
#manage-view .mg-ai-btn.on { background: var(--accent-soft, var(--hover)); border-color: var(--accent); }
@media (max-width: 1100px) { #manage-view #mg-sheet.ai-on { grid-template-columns: 1fr; } #manage-view .mg-ai-dock { position: static; height: 70vh; } }
/* project type: editable combo box */
.mg-combo { position: relative; display: block; }
.mg-combo > input { width: 100%; padding-right: 30px !important; }
.mg-combo-btn { position: absolute; right: 2px; top: 50%; transform: translateY(-50%); width: 26px; height: 26px; border: 0; background: none;
  color: var(--ink-soft); cursor: pointer; font-size: 12px; border-radius: 4px; }
.mg-combo-btn:hover { background: var(--hover); color: var(--ink); }
.mg-combo-list { position: absolute; left: 0; right: 0; top: calc(100% + 4px); z-index: 50; margin: 0; padding: 4px; list-style: none;
  max-height: 260px; overflow-y: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; box-shadow: 0 8px 24px rgba(0,0,0,.14); }
.mg-combo-list[hidden] { display: none; }
.mg-combo-list li { padding: 6px 10px; border-radius: 5px; cursor: pointer; font-size: 13px; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mg-combo-list li:hover, .mg-combo-list li.act { background: var(--hover); }
.mg-combo-list li.sel { font-weight: 600; }
.mg-combo-list li.add { color: var(--accent, #1a56db); }
.mg-combo-list li.add:not(:first-child) { border-top: 1px solid var(--line); margin-top: 2px; }
/* projects list with the assistant open: the first column pinned, the others scroll */
/* the project column (left) and the deletion column (right) stay visible when the list scrolls */
#manage-view #mg-table { border-collapse: separate; border-spacing: 0; }
#manage-view #mg-table tr > :first-child:not([colspan]) { position: sticky; left: 0; z-index: 1; background: var(--panel); }
#manage-view #mg-table thead tr > th:first-child:not([colspan]) { z-index: 3; background: linear-gradient(var(--panel-2, transparent), var(--panel-2, transparent)), var(--panel); }
#manage-view #mg-table .mg-row:hover > td:first-child, #manage-view #mg-table .mg-row:focus-visible > td:first-child {
  background: linear-gradient(var(--hover), var(--hover)), var(--panel); }
#manage-view #mg-table .mg-row.current > td:first-child { box-shadow: inset 3px 0 0 var(--accent); }
#manage-view #mg-dash.ai-on #mg-table .c-project strong { white-space: nowrap; }
/* project documents */
#manage-view .mg-docs { border: 1px dashed transparent; border-radius: 10px; }
#manage-view .mg-docs.drop { border-color: var(--accent); background: var(--accent-soft, transparent); }
#manage-view .mg-docs-add { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; font-size: 12px; }
#manage-view .mg-docs-add .mg-btn { display: inline-flex; align-items: center; height: 32px; box-sizing: border-box; }
#manage-view .mg-doclist td { padding: 6px 10px; }
#manage-view .mg-doc-ic { width: 46px; }
#manage-view .mg-doc-kind { display: inline-block; min-width: 34px; text-align: center; padding: 2px 4px; border-radius: 4px; font-size: 10px; font-weight: 700;
  letter-spacing: .03em; background: var(--field); border: 1px solid var(--line); color: var(--ink-soft); }
#manage-view .mg-doc-kind.k-pdf { color: #b42318; border-color: #f2c6c2; } #manage-view .mg-doc-kind.k-docx { color: #1a56db; border-color: #c3d5fb; }
#manage-view .mg-doc-kind.k-xlsx { color: #1d7a45; border-color: #bfe6cd; }
#manage-view .mg-docs-limit { margin: 0 0 8px; font-size: 12px; color: var(--ink-soft); }
#manage-view .mg-rawsync { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin: 0 0 10px; }
#manage-view .mg-rawsync .mg-dim { font-size: 12px; }
#manage-view .mg-docs-limit.full { color: #b42318; font-weight: 600; }
#manage-view .mg-docs-eng .mg-src-cat { margin: 14px 0 6px; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); }
#manage-view .mg-docs-eng .mg-docs-hint { margin: 0 0 4px; font-size: 12px; }
#manage-view .mg-src { border: 1px solid var(--line, #e3e6ea); border-radius: 8px; padding: 6px 10px 8px; margin-bottom: 8px; }
#manage-view .mg-src.legacy { opacity: .75; border-style: dashed; }
#manage-view .mg-src.drop { border-color: var(--accent); background: var(--accent-soft, transparent); }
#manage-view .mg-src-head { display: flex; align-items: center; gap: 8px; min-height: 30px; }
#manage-view .mg-src-title { font-weight: 600; font-size: 13px; }
#manage-view .mg-src-head .mg-btn { margin-left: auto; }
#manage-view .mg-src .hint { margin: 2px 0 0; font-size: 12px; }
#manage-view .mg-src-move { font: inherit; font-size: 12px; max-width: 170px; }
#manage-view .mg-doc-name { color: var(--ink); text-decoration: none; font-weight: 500; }
#manage-view .mg-doc-name:hover { color: var(--accent); text-decoration: underline; }
#manage-view .mg-versions { min-width: 900px; }
@media (max-width: 760px) { #manage-view .mg-main { padding: 14px 12px 30px; } }
`;
    document.head.appendChild(css);
  })();
})();
