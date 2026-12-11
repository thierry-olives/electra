"use strict";
/* EtapX — annotations on ANY object (annotations.py on the server).
 *
 * One annotation belongs to the OBJECT, not to a view: every module that shows the object
 * shows its annotations.
 *   - Title bar: the "Annotations" button (open count of the current project) opens the global
 *     panel, in every module: filters, list, detail (status, replies, history), "Open in...".
 *   - EtapX Schematic: a marker on each annotated device / conductor and on the folio; an
 *     "Annotations" section in the Inspector (device, conductor, or the folio when nothing is
 *     selected) with "+ Annotate".
 *   - EtapX 3DInsight: a pin on each annotated 3D object; the same section under the selected
 *     object (or the model).
 *   - window.electraAnnot: open(ref), compose(target), refresh(), summary(), section(el, target)
 *     for the other modules (counters on cards, lists...).
 * The author is the identity declared in the title bar (no authentication yet).
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);

  // ---- texts (7 languages; missing keys fall back to English, then French) ------------------------
  const TXT = {
    fr: {
      "an.tip": "Annotations", "an.title": "Annotations", "an.add": "Annoter", "an.add.long": "+ Annoter",
      "an.scope.project": "Ce projet", "an.scope.all": "Tous les projets", "an.scope.shared": "Objets partagés",
      "an.f.open": "Ouvertes", "an.f.done": "Terminées", "an.f.any": "Toutes", "an.f.alltypes": "Tous les types",
      "an.f.mine": "À moi", "an.f.orphans": "Orphelines", "an.f.search": "Rechercher une annotation…",
      "an.f.markers": "Marqueurs", "an.f.markers.tip": "Afficher les marqueurs sur les schémas et dans la 3D",
      "an.count": "{n} annotation(s) · {o} ouverte(s)", "an.empty": "Aucune annotation pour ce filtre.",
      "an.noproject": "Ouvrez un projet pour voir ses annotations.",
      "an.type.note": "Note", "an.type.question": "Question", "an.type.review": "Remarque de revue", "an.type.issue": "Réserve",
      "an.type.decision": "Décision", "an.type.action": "Action",
      "an.status.open": "Ouverte", "an.status.in_progress": "En cours", "an.status.resolved": "Résolue", "an.status.closed": "Fermée",
      "an.prio.low": "Basse", "an.prio.normal": "Normale", "an.prio.high": "Haute",
      "an.vis.team": "Équipe", "an.vis.private": "Privée", "an.vis.client": "Partageable client",
      "an.kind.project": "Projet", "an.kind.folio": "Folio", "an.kind.device": "Appareil", "an.kind.conductor": "Conducteur",
      "an.kind.function": "Fonction", "an.kind.location": "Localisation", "an.kind.model": "Modèle 3D", "an.kind.node": "Objet 3D",
      "an.kind.part": "Référence matériel", "an.kind.libfn": "Fonction de bibliothèque", "an.kind.item": "Élément de gestion", "an.kind.file": "Document",
      "an.fld.type": "Type", "an.fld.status": "Statut", "an.fld.priority": "Priorité", "an.fld.assignee": "Destinataire",
      "an.fld.due": "Échéance", "an.fld.visibility": "Visibilité", "an.fld.text": "Texte", "an.fld.title": "Titre (facultatif)",
      "an.more": "Plus d'options", "an.save": "Enregistrer", "an.cancel": "Annuler", "an.delete": "Supprimer",
      "an.delete.confirm": "Supprimer cette annotation ? Elle reste dans l'historique.",
      "an.on": "Sur", "an.new.title": "Nouvelle annotation", "an.text.ph": "Votre remarque, question, réserve…",
      "an.assignee.ph": "Nom ou e-mail", "an.created": "Annotation ajoutée.", "an.saved": "Annotation enregistrée.",
      "an.deleted": "Annotation supprimée.", "an.error": "Échec : {msg}",
      "an.reply.ph": "Répondre…", "an.reply": "Répondre", "an.reply.resolve": "Répondre et résoudre",
      "an.replies": "Réponses", "an.history": "Historique", "an.openin": "Ouvrir dans",
      "an.mod.design": "EtapX Schematic", "an.mod.insight": "3DInsight", "an.mod.warehouse": "EtapX Model",
      "an.mod.manage": "EtapX Manage", "an.mod.catalog": "EtapX Catalog",
      "an.orphan": "Orpheline", "an.orphan.tip": "L'objet n'existe plus : l'annotation garde le libellé qu'il avait.",
      "an.modified": "Objet modifié depuis", "an.modified.tip": "L'objet a été modifié après la création de l'annotation.",
      "an.via": "via {kind}", "an.via.tip": "Posée sur une autre représentation du même objet.",
      "an.overdue": "En retard", "an.back": "Retour à la liste", "an.close": "Fermer",
      "an.sec": "Annotations", "an.sec.none": "Aucune annotation.", "an.sec.all": "Tout voir ({n})",
      "an.same": "Même objet", "an.anon": "Anonyme", "an.anon.tip": "Renseignez votre identité dans la barre de titre pour signer vos annotations.",
      "an.ev.created": "a créé l'annotation", "an.ev.status": "statut : {from} → {to}", "an.ev.edited": "a modifié : {fields}",
      "an.ev.reply": "a répondu", "an.ev.deleted": "a supprimé l'annotation",
      "an.ev.object_deleted": "supprimée avec son objet", "an.ev.restored": "rétablie avec son objet",
      "an.ctx.from": "posée depuis {mod}", "an.marker.tip": "{n} annotation(s) ouverte(s) — cliquer pour les voir",
      "an.loading": "Chargement…", "an.project": "Projet", "an.shared": "Objet partagé",
      "an.sub": "Inclure les éléments contenus", "an.sub.tip": "Les annotations des appareils, conducteurs… qu'il contient",
      "an.drc.issue": "Réserve", "an.drc.issue.tip": "Créer une réserve sur cet élément à partir de la constatation DRC",
      "an.task": "Créer une tâche", "an.task.tip": "Créer la tâche EtapX Manage qui traite cette annotation", "an.task.done": "Tâche créée dans EtapX Manage.",
      "an.tasks": "Tâches", "an.ev.task": "a créé la tâche « {title} »",
      "an.link": "Même objet que…", "an.link.tip": "Relier cet objet à sa représentation dans un autre module : ses annotations y seront visibles",
      "an.link.title": "Même objet que…", "an.link.device": "Appareil du schéma", "an.link.node": "Objet de la maquette 3D",
      "an.link.none": "Aucun objet à relier dans ce projet.", "an.link.done": "Objets reliés : leurs annotations sont partagées.",
      "an.link.remove": "Délier", "an.links": "Représentations reliées",
      "an.inbox.assigned": "{who} vous a attribué une annotation sur {label}", "an.inbox.reply": "{who} a répondu à votre annotation sur {label}",
      "an.inbox.mention": "{who} vous a mentionné dans une annotation sur {label}",
      "an.review": "Mode revue", "an.review.tip": "Parcourir les annotations de la liste une à une, dans le module de chaque objet",
      "an.review.prev": "Précédente", "an.review.next": "Suivante", "an.review.pos": "{i} / {n}", "an.review.stop": "Quitter la revue",
      "an.review.resolve": "Résoudre", "an.review.empty": "Aucune annotation à parcourir.",
      "an.bcf.export": "Exporter BCF", "an.bcf.import": "Importer BCF…", "an.bcf.done": "BCF importé : {c} annotation(s) créée(s), {u} mise(s) à jour, {m} commentaire(s).",
      "an.report": "Rapport", "an.report.html": "Rapport imprimable (PDF)", "an.report.csv": "Tableau (CSV / Excel)",
      "an.edit": "Modifier", "an.edit.tip": "Modifier le titre et le texte", "an.edit.save": "Enregistrer", "an.edit.cancel": "Annuler",
      "an.move.tip": "Glisser pour déplacer · double-clic : remettre à sa place · coin en bas à droite : redimensionner",
      "an.legend.tip": "Couleur des marqueurs, pastilles et cartes : le statut (le plus urgent quand un objet a plusieurs annotations)",
      "an.dirty": "Modifications non enregistrées", "an.dirty.tip": "Enregistrez ou annulez vos modifications d'abord",
      "an.dirty.confirm": "Des modifications de l'annotation ne sont pas enregistrées. Les abandonner ?",
      "an.show": "Afficher les annotations", "an.show.tip": "Afficher ou masquer les annotations dans tous les modules : marqueurs du schéma et de la 3D, pastilles, sections de l'Inspecteur (Alt+Maj+A)",
      "an.shown": "Annotations affichées.", "an.hidden": "Annotations masquées — le panneau reste accessible.",
      "an.ai.one": "Traiter avec l'IA", "an.ai.one.tip": "L'assistant réalise cette action dans le schéma ; vous validez chaque modification",
      "an.ai.all": "Traiter les actions avec l'IA ({n})", "an.ai.all.tip": "L'assistant traite les actions ouvertes une par une ; vous validez chaque modification",
      "an.ai.msg.all": "Traite les actions ouvertes du projet (annotations de type Action), une par une.",
      "an.ai.msg.one": "Traite l'action {id} : « {text} »",
      "an.check.title": "À vérifier", "an.check.q": "L'assistant a traité l'annotation sur {label} : {summary}{rev}. Le résultat vous convient-il ?",
      "an.check.rev": " (révision {rev})", "an.check.ok": "Oui, clôturer", "an.check.ko": "Non, rouvrir",
      "an.check.comment": "Commentaire (facultatif)", "an.check.closed": "Annotation clôturée.", "an.check.reopened": "Annotation rouverte : le travail reste à faire.",
      "an.check.flag": "À vérifier", "an.check.flag.tip": "L'assistant a fait une modification pour cette annotation : confirmez pour la clôturer",
      "an.ev.verified": "a vérifié la modification de l'assistant : {res}", "an.ev.ok": "conforme", "an.ev.ko": "non conforme",
      "an.check.undo": "La modification reste dans le schéma : annulez-la (Ctrl+Z) si besoin.",
    },
    en: {
      "an.tip": "Annotations", "an.title": "Annotations", "an.add": "Annotate", "an.add.long": "+ Annotate",
      "an.scope.project": "This project", "an.scope.all": "All projects", "an.scope.shared": "Shared objects",
      "an.f.open": "Open", "an.f.done": "Done", "an.f.any": "All", "an.f.alltypes": "All types",
      "an.f.mine": "Mine", "an.f.orphans": "Orphans", "an.f.search": "Search annotations…",
      "an.f.markers": "Markers", "an.f.markers.tip": "Show the markers on the schematics and in 3D",
      "an.count": "{n} annotation(s) · {o} open", "an.empty": "No annotation for this filter.",
      "an.noproject": "Open a project to see its annotations.",
      "an.type.note": "Note", "an.type.question": "Question", "an.type.review": "Review remark", "an.type.issue": "Reservation",
      "an.type.decision": "Decision", "an.type.action": "Action",
      "an.status.open": "Open", "an.status.in_progress": "In progress", "an.status.resolved": "Resolved", "an.status.closed": "Closed",
      "an.prio.low": "Low", "an.prio.normal": "Normal", "an.prio.high": "High",
      "an.vis.team": "Team", "an.vis.private": "Private", "an.vis.client": "Shareable with client",
      "an.kind.project": "Project", "an.kind.folio": "Folio", "an.kind.device": "Device", "an.kind.conductor": "Conductor",
      "an.kind.function": "Function", "an.kind.location": "Location", "an.kind.model": "3D model", "an.kind.node": "3D object",
      "an.kind.part": "Part", "an.kind.libfn": "Library function", "an.kind.item": "Management item", "an.kind.file": "Document",
      "an.fld.type": "Type", "an.fld.status": "Status", "an.fld.priority": "Priority", "an.fld.assignee": "Assignee",
      "an.fld.due": "Due date", "an.fld.visibility": "Visibility", "an.fld.text": "Text", "an.fld.title": "Title (optional)",
      "an.more": "More options", "an.save": "Save", "an.cancel": "Cancel", "an.delete": "Delete",
      "an.delete.confirm": "Delete this annotation? It stays in the history.",
      "an.on": "On", "an.new.title": "New annotation", "an.text.ph": "Your remark, question, reservation…",
      "an.assignee.ph": "Name or e-mail", "an.created": "Annotation added.", "an.saved": "Annotation saved.",
      "an.deleted": "Annotation deleted.", "an.error": "Failed: {msg}",
      "an.reply.ph": "Reply…", "an.reply": "Reply", "an.reply.resolve": "Reply and resolve",
      "an.replies": "Replies", "an.history": "History", "an.openin": "Open in",
      "an.mod.design": "EtapX Schematic", "an.mod.insight": "3DInsight", "an.mod.warehouse": "EtapX Model",
      "an.mod.manage": "EtapX Manage", "an.mod.catalog": "EtapX Catalog",
      "an.orphan": "Orphan", "an.orphan.tip": "The object no longer exists: the annotation keeps the label it had.",
      "an.modified": "Object changed since", "an.modified.tip": "The object was changed after the annotation was made.",
      "an.via": "via {kind}", "an.via.tip": "Made on another representation of the same object.",
      "an.overdue": "Overdue", "an.back": "Back to the list", "an.close": "Close",
      "an.sec": "Annotations", "an.sec.none": "No annotation.", "an.sec.all": "See all ({n})",
      "an.same": "Same object", "an.anon": "Anonymous", "an.anon.tip": "Fill in your identity in the title bar to sign your annotations.",
      "an.ev.created": "created the annotation", "an.ev.status": "status: {from} → {to}", "an.ev.edited": "changed: {fields}",
      "an.ev.reply": "replied", "an.ev.deleted": "deleted the annotation",
      "an.ev.object_deleted": "deleted with its object", "an.ev.restored": "restored with its object",
      "an.ctx.from": "made from {mod}", "an.marker.tip": "{n} open annotation(s) — click to see them",
      "an.loading": "Loading…", "an.project": "Project", "an.shared": "Shared object",
      "an.sub": "Include what it contains", "an.sub.tip": "The annotations of the devices, conductors… it contains",
      "an.drc.issue": "Reservation", "an.drc.issue.tip": "Create a reservation on this element from the DRC finding",
      "an.task": "Create a task", "an.task.tip": "Create the EtapX Manage task that handles this annotation", "an.task.done": "Task created in EtapX Manage.",
      "an.tasks": "Tasks", "an.ev.task": "created the task “{title}”",
      "an.link": "Same object as…", "an.link.tip": "Link this object to its representation in another module: its annotations will show there",
      "an.link.title": "Same object as…", "an.link.device": "Schematic device", "an.link.node": "3D model object",
      "an.link.none": "No object to link in this project.", "an.link.done": "Objects linked: their annotations are shared.",
      "an.link.remove": "Unlink", "an.links": "Linked representations",
      "an.inbox.assigned": "{who} assigned you an annotation on {label}", "an.inbox.reply": "{who} replied to your annotation on {label}",
      "an.inbox.mention": "{who} mentioned you in an annotation on {label}",
      "an.review": "Review mode", "an.review.tip": "Go through the annotations of the list one by one, in each object's module",
      "an.review.prev": "Previous", "an.review.next": "Next", "an.review.pos": "{i} / {n}", "an.review.stop": "Leave the review",
      "an.review.resolve": "Resolve", "an.review.empty": "No annotation to go through.",
      "an.bcf.export": "Export BCF", "an.bcf.import": "Import BCF…", "an.bcf.done": "BCF imported: {c} annotation(s) created, {u} updated, {m} comment(s).",
      "an.report": "Report", "an.report.html": "Printable report (PDF)", "an.report.csv": "Table (CSV / Excel)",
      "an.edit": "Edit", "an.edit.tip": "Edit the title and the text", "an.edit.save": "Save", "an.edit.cancel": "Cancel",
      "an.move.tip": "Drag to move · double-click: back to its place · bottom-right corner: resize",
      "an.legend.tip": "Colour of the markers, counters and cards: the status (the most pressing one when an object has several annotations)",
      "an.dirty": "Unsaved changes", "an.dirty.tip": "Save or cancel your changes first",
      "an.dirty.confirm": "Changes to the annotation are not saved. Discard them?",
      "an.show": "Show annotations", "an.show.tip": "Show or hide the annotations in every module: schematic and 3D markers, counters, Inspector sections (Alt+Shift+A)",
      "an.shown": "Annotations shown.", "an.hidden": "Annotations hidden — the panel stays available.",
      "an.ai.one": "Process with AI", "an.ai.one.tip": "The assistant carries out this action in the schematic; you approve each change",
      "an.ai.all": "Process the actions with AI ({n})", "an.ai.all.tip": "The assistant processes the open actions one by one; you approve each change",
      "an.ai.msg.all": "Process the open actions of the project (annotations of type Action), one by one.",
      "an.ai.msg.one": "Process the action {id}: “{text}”",
      "an.check.title": "To check", "an.check.q": "The assistant processed the annotation on {label}: {summary}{rev}. Is the result OK?",
      "an.check.rev": " (revision {rev})", "an.check.ok": "Yes, close it", "an.check.ko": "No, reopen",
      "an.check.comment": "Comment (optional)", "an.check.closed": "Annotation closed.", "an.check.reopened": "Annotation reopened: the work is still to do.",
      "an.check.flag": "To check", "an.check.flag.tip": "The assistant made a change for this annotation: confirm to close it",
      "an.ev.verified": "checked the assistant's change: {res}", "an.ev.ok": "OK", "an.ev.ko": "not OK",
      "an.check.undo": "The change stays in the schematic: undo it (Ctrl+Z) if needed.",
    },
    de: {
      "an.tip": "Anmerkungen", "an.title": "Anmerkungen", "an.add": "Anmerken", "an.add.long": "+ Anmerken",
      "an.scope.project": "Dieses Projekt", "an.scope.all": "Alle Projekte", "an.scope.shared": "Gemeinsame Objekte",
      "an.f.open": "Offen", "an.f.done": "Erledigt", "an.f.any": "Alle", "an.f.alltypes": "Alle Typen", "an.f.mine": "Meine",
      "an.f.orphans": "Verwaist", "an.f.search": "Anmerkungen suchen…", "an.f.markers": "Markierungen",
      "an.count": "{n} Anmerkung(en) · {o} offen", "an.empty": "Keine Anmerkung für diesen Filter.",
      "an.type.note": "Notiz", "an.type.question": "Frage", "an.type.review": "Prüfbemerkung", "an.type.issue": "Vorbehalt",
      "an.type.decision": "Entscheidung", "an.type.action": "Aktion",
      "an.status.open": "Offen", "an.status.in_progress": "In Bearbeitung", "an.status.resolved": "Gelöst", "an.status.closed": "Geschlossen",
      "an.kind.device": "Gerät", "an.kind.conductor": "Leiter", "an.kind.folio": "Blatt", "an.kind.project": "Projekt",
      "an.kind.function": "Funktion", "an.kind.location": "Ort", "an.kind.node": "3D-Objekt", "an.kind.model": "3D-Modell",
      "an.save": "Speichern", "an.cancel": "Abbrechen", "an.delete": "Löschen", "an.reply": "Antworten", "an.reply.resolve": "Antworten und lösen",
      "an.replies": "Antworten", "an.history": "Verlauf", "an.openin": "Öffnen in", "an.sec": "Anmerkungen", "an.sec.none": "Keine Anmerkung.",
      "an.new.title": "Neue Anmerkung", "an.orphan": "Verwaist", "an.modified": "Objekt seitdem geändert", "an.overdue": "Überfällig",
    },
    es: {
      "an.tip": "Anotaciones", "an.title": "Anotaciones", "an.add": "Anotar", "an.add.long": "+ Anotar",
      "an.scope.project": "Este proyecto", "an.scope.all": "Todos los proyectos", "an.scope.shared": "Objetos compartidos",
      "an.f.open": "Abiertas", "an.f.done": "Terminadas", "an.f.any": "Todas", "an.f.alltypes": "Todos los tipos", "an.f.mine": "Mías",
      "an.f.orphans": "Huérfanas", "an.f.search": "Buscar anotaciones…", "an.f.markers": "Marcadores",
      "an.count": "{n} anotación(es) · {o} abierta(s)", "an.empty": "Ninguna anotación para este filtro.",
      "an.type.note": "Nota", "an.type.question": "Pregunta", "an.type.review": "Observación de revisión", "an.type.issue": "Reserva",
      "an.type.decision": "Decisión", "an.type.action": "Acción",
      "an.status.open": "Abierta", "an.status.in_progress": "En curso", "an.status.resolved": "Resuelta", "an.status.closed": "Cerrada",
      "an.kind.device": "Aparato", "an.kind.conductor": "Conductor", "an.kind.folio": "Folio", "an.kind.project": "Proyecto",
      "an.kind.function": "Función", "an.kind.location": "Ubicación", "an.kind.node": "Objeto 3D", "an.kind.model": "Modelo 3D",
      "an.save": "Guardar", "an.cancel": "Cancelar", "an.delete": "Eliminar", "an.reply": "Responder", "an.reply.resolve": "Responder y resolver",
      "an.replies": "Respuestas", "an.history": "Historial", "an.openin": "Abrir en", "an.sec": "Anotaciones", "an.sec.none": "Ninguna anotación.",
      "an.new.title": "Nueva anotación", "an.orphan": "Huérfana", "an.modified": "Objeto modificado desde entonces", "an.overdue": "Vencida",
    },
    it: {
      "an.tip": "Annotazioni", "an.title": "Annotazioni", "an.add": "Annota", "an.add.long": "+ Annota",
      "an.scope.project": "Questo progetto", "an.scope.all": "Tutti i progetti", "an.scope.shared": "Oggetti condivisi",
      "an.f.open": "Aperte", "an.f.done": "Concluse", "an.f.any": "Tutte", "an.f.alltypes": "Tutti i tipi", "an.f.mine": "Mie",
      "an.f.orphans": "Orfane", "an.f.search": "Cerca annotazioni…", "an.f.markers": "Indicatori",
      "an.count": "{n} annotazione/i · {o} aperta/e", "an.empty": "Nessuna annotazione per questo filtro.",
      "an.type.note": "Nota", "an.type.question": "Domanda", "an.type.review": "Osservazione di revisione", "an.type.issue": "Riserva",
      "an.type.decision": "Decisione", "an.type.action": "Azione",
      "an.status.open": "Aperta", "an.status.in_progress": "In corso", "an.status.resolved": "Risolta", "an.status.closed": "Chiusa",
      "an.kind.device": "Apparecchio", "an.kind.conductor": "Conduttore", "an.kind.folio": "Foglio", "an.kind.project": "Progetto",
      "an.kind.function": "Funzione", "an.kind.location": "Ubicazione", "an.kind.node": "Oggetto 3D", "an.kind.model": "Modello 3D",
      "an.save": "Salva", "an.cancel": "Annulla", "an.delete": "Elimina", "an.reply": "Rispondi", "an.reply.resolve": "Rispondi e risolvi",
      "an.replies": "Risposte", "an.history": "Cronologia", "an.openin": "Apri in", "an.sec": "Annotazioni", "an.sec.none": "Nessuna annotazione.",
      "an.new.title": "Nuova annotazione", "an.orphan": "Orfana", "an.modified": "Oggetto modificato da allora", "an.overdue": "In ritardo",
    },
    ja: {
      "an.tip": "注釈", "an.title": "注釈", "an.add": "注釈を追加", "an.add.long": "+ 注釈",
      "an.scope.project": "このプロジェクト", "an.scope.all": "すべてのプロジェクト", "an.scope.shared": "共有オブジェクト",
      "an.f.open": "未解決", "an.f.done": "完了", "an.f.any": "すべて", "an.f.alltypes": "すべての種類", "an.f.mine": "自分",
      "an.f.orphans": "孤立", "an.f.search": "注釈を検索…", "an.f.markers": "マーカー",
      "an.count": "注釈 {n} 件 · 未解決 {o} 件", "an.empty": "このフィルターに該当する注釈はありません。",
      "an.type.note": "メモ", "an.type.question": "質問", "an.type.review": "レビュー指摘", "an.type.issue": "保留事項",
      "an.type.decision": "決定", "an.type.action": "アクション",
      "an.status.open": "未解決", "an.status.in_progress": "対応中", "an.status.resolved": "解決済み", "an.status.closed": "クローズ",
      "an.kind.device": "機器", "an.kind.conductor": "導線", "an.kind.folio": "図面", "an.kind.project": "プロジェクト",
      "an.kind.function": "機能", "an.kind.location": "場所", "an.kind.node": "3D オブジェクト", "an.kind.model": "3D モデル",
      "an.save": "保存", "an.cancel": "キャンセル", "an.delete": "削除", "an.reply": "返信", "an.reply.resolve": "返信して解決",
      "an.replies": "返信", "an.history": "履歴", "an.openin": "開く", "an.sec": "注釈", "an.sec.none": "注釈はありません。",
      "an.new.title": "新しい注釈", "an.orphan": "孤立", "an.modified": "作成後に変更あり", "an.overdue": "期限切れ",
    },
    zh: {
      "an.tip": "批注", "an.title": "批注", "an.add": "添加批注", "an.add.long": "+ 批注",
      "an.scope.project": "本项目", "an.scope.all": "所有项目", "an.scope.shared": "共享对象",
      "an.f.open": "未解决", "an.f.done": "已完成", "an.f.any": "全部", "an.f.alltypes": "所有类型", "an.f.mine": "我的",
      "an.f.orphans": "孤立", "an.f.search": "搜索批注…", "an.f.markers": "标记",
      "an.count": "{n} 条批注 · {o} 条未解决", "an.empty": "没有符合此筛选的批注。",
      "an.type.note": "备注", "an.type.question": "问题", "an.type.review": "审查意见", "an.type.issue": "保留意见",
      "an.type.decision": "决定", "an.type.action": "行动",
      "an.status.open": "未解决", "an.status.in_progress": "处理中", "an.status.resolved": "已解决", "an.status.closed": "已关闭",
      "an.kind.device": "设备", "an.kind.conductor": "导线", "an.kind.folio": "图页", "an.kind.project": "项目",
      "an.kind.function": "功能", "an.kind.location": "位置", "an.kind.node": "3D 对象", "an.kind.model": "3D 模型",
      "an.save": "保存", "an.cancel": "取消", "an.delete": "删除", "an.reply": "回复", "an.reply.resolve": "回复并解决",
      "an.replies": "回复", "an.history": "历史", "an.openin": "打开于", "an.sec": "批注", "an.sec.none": "暂无批注。",
      "an.new.title": "新批注", "an.orphan": "孤立", "an.modified": "此后对象已更改", "an.overdue": "已逾期",
    },
  };
  if (typeof I18N === "object") {
    for (const [lang, dict] of Object.entries(TXT)) { if (I18N[lang]) { for (const [k, v] of Object.entries(dict)) if (!(k in I18N[lang])) I18N[lang][k] = v; } }
  }

  const TYPES = ["note", "question", "review", "issue", "decision", "action"];
  const STATUSES = ["open", "in_progress", "resolved", "closed"];
  const PRIOS = ["low", "normal", "high"];
  const VIS = ["team", "private", "client"];
  const MARK_KEY = "electra.annot.markers";

  const AN = {
    summary: {}, totals: { open: 0, total: 0 }, pid: null,
    shared: {}, byFolio: {}, byCode: {}, byProject: {},
    markers: true,
    drawer: { open: false, view: "list", id: null, scope: "project", status: "open", type: "", mine: false, orphans: false, q: "", target: null },
  };
  try { AN.markers = localStorage.getItem(MARK_KEY) !== "0"; } catch (e) { /* default */ }
  // "show annotations" mode (this browser's preference): off hides markers, counters and sections
  // in every module; the title-bar panel stays available
  function setVisible(on, say) {
    AN.markers = !!on;
    try { localStorage.setItem(MARK_KEY, on ? "1" : "0"); } catch (x) { /* session */ }
    document.body.classList.toggle("an-off", !on);
    const eye = $("tbar-annot-eye");
    if (eye) { eye.classList.toggle("off", !on); eye.setAttribute("aria-pressed", on ? "true" : "false"); eye.innerHTML = on ? EYE : EYE_OFF; }
    if ($("an-markers")) $("an-markers").checked = !!on;
    try { paintDesignMarkers(); } catch (x) { /* editor not ready */ }
    if (window.electraInsight) window.electraInsight.redraw();
    if (on) { decorate(); document.querySelectorAll(".an-sec[data-target]").forEach((el) => loadSection(el)); }
    if (say) status(tr(on ? "an.shown" : "an.hidden"), "ok");
  }
  document.addEventListener("keydown", (e) => {
    if (e.altKey && e.shiftKey && !e.ctrlKey && (e.key === "A" || e.key === "a" || e.code === "KeyA")) { e.preventDefault(); setVisible(!AN.markers, true); }
  });

  // ---- helpers ----------------------------------------------------------------------------------
  async function api(method, url, body) {
    const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    let j;
    try { j = await r.json(); } catch (e) { j = { ok: false, errors: [{ message: String(r.status) }] }; }
    return j;
  }
  const errOf = (r) => (r && r.errors && r.errors[0] && r.errors[0].message) || "error";
  const me = () => (typeof window.electraIdentity === "function" ? window.electraIdentity() : {}) || {};
  const lcOn = () => !!(window.electraLifecycle && window.electraLifecycle.assigned("annotation"));
  const viewer = () => ((me().email || me().name || "") + "").toLowerCase();
  const author = () => { const i = me(); return { name: i.name || "", email: i.email || "" }; };
  const status = (msg, kind) => { if (typeof window.setStatus === "function") window.setStatus(msg, kind); };
  const typeLabel = (x) => tr("an.type." + x);
  const kindLabel = (k) => tr("an.kind." + k);
  const modName = (m) => tr("an.mod." + m);
  const locale = () => (typeof currentLocale === "function" ? currentLocale() : undefined);
  const when = (sec) => { try { return new Date(sec * 1000).toLocaleString(locale(), { dateStyle: "short", timeStyle: "short" }); } catch (e) { return ""; } };
  const who = (p) => (p && (p.name || p.email)) || tr("an.anon");
  const parseRef = (ref) => { const i = ref.indexOf(":"); return { kind: ref.slice(0, i), id: ref.slice(i + 1) }; };

  function module() { return document.body.dataset.module || "design"; }
  function currentProject() {
    const m = module();
    try {
      if (m === "insight" && window.electraInsight) return window.electraInsight.state().projectId || null;
      if (m === "warehouse" && window.electraWarehouse) return window.electraWarehouse.state().projectId || null;
      if (m === "manage" && window.electraManage) return window.electraManage.state().pid || null;
      if (m === "manufacturing" && window.electraManufacturing) return window.electraManufacturing.projectId() || null;
      if (m === "trace" && window.electraTrace) return window.electraTrace.projectId() || null;
    } catch (e) { /* fall back to the editor's project */ }
    return typeof state !== "undefined" ? state.projectId || null : null;
  }

  // ---- counters (markers, title-bar badge) ------------------------------------------------------------
  let sumToken = 0;
  // Bursts of refresh() (module switch + project opened + assistant reply...) are merged into one
  // round of requests; whoever awaits gets the counters of the latest round.
  let refreshRun = null, refreshAgain = false;
  function refresh() {
    if (refreshRun) { refreshAgain = true; return refreshRun; }
    refreshRun = (async () => {
      await new Promise((ok) => setTimeout(ok, 60));
      do { refreshAgain = false; await doRefresh(); } while (refreshAgain);
    })().catch(() => {}).finally(() => { refreshRun = null; });
    return refreshRun;
  }
  async function doRefresh() {
    const pid = currentProject();
    const tok = ++sumToken;
    const v = encodeURIComponent(viewer());
    const [r, sh, pr] = await Promise.all([
      pid ? api("GET", `/annotations/summary?project_id=${encodeURIComponent(pid)}&viewer=${v}`) : null,
      api("GET", `/annotations/summary?viewer=${v}`),  // shared objects: library functions, parts, models without project
      api("GET", "/annotations/summary?scope=projects"),
    ]);
    if (tok !== sumToken) return;
    AN.pid = pid;
    AN.summary = (r && r.by_ref) || {};
    AN.byFolio = (r && r.by_folio) || {};
    AN.byCode = (r && r.by_code) || {};
    AN.totals = (r && r.totals) || { open: 0, total: 0 };
    AN.shared = (sh && sh.by_ref) || {};
    AN.byProject = (pr && pr.by_project) || {};
    decorate();
    paintBadge();
    paintDesignMarkers();
    if (window.electraInsight) window.electraInsight.redraw();
    document.querySelectorAll(".an-sec[data-target]").forEach((el) => loadSection(el));
    if (AN.drawer.open && !AN.drawer.dirty) renderDrawer();  // never wipe changes being typed
    document.dispatchEvent(new CustomEvent("electra:annotations", { detail: { projectId: pid, summary: AN.summary } }));
  }
  const countOf = (ref) => AN.summary[ref] || AN.shared[ref] || null;

  // ---- title bar: button + badge --------------------------------------------------------------------
  const ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5A1.5 1.5 0 0 1 5.5 4h13A1.5 1.5 0 0 1 20 5.5v9a1.5 1.5 0 0 1-1.5 1.5H10l-4 3.5V16H5.5A1.5 1.5 0 0 1 4 14.5z"/><path d="M8 8.5h8M8 12h5"/></svg>';
  const EYE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  const EYE_OFF = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/><path d="M4 20 20 4"/></svg>';
  function mountButton() {
    if ($("tbar-annot")) return;
    const notif = $("tbar-notif");
    const slot = document.createElement("div");
    slot.className = "tbar-slot";
    slot.innerHTML = `<button type="button" class="tbar-icon" id="tbar-annot" title="${h(tr("an.tip"))}" data-i18n-title="an.tip">${ICON}<span class="tbar-badge an-badge" hidden>0</span></button>`
      + `<button type="button" class="tbar-icon an-eye${AN.markers ? "" : " off"}" id="tbar-annot-eye" aria-pressed="${AN.markers}" title="${h(tr("an.show.tip"))}">${AN.markers ? EYE : EYE_OFF}</button>`;
    const host = notif ? notif.closest(".tbar-slot") : null;
    if (host) host.before(slot); else { const acts = document.querySelector(".tbar-actions"); if (acts) acts.prepend(slot); }
    $("tbar-annot").addEventListener("click", (e) => { e.stopPropagation(); if (AN.drawer.open) closeDrawer(); else openDrawer({}); });
    $("tbar-annot-eye").addEventListener("click", (e) => { e.stopPropagation(); setVisible(!AN.markers, true); });
  }
  function paintBadge() {
    const b = document.querySelector("#tbar-annot .an-badge");
    if (!b) return;
    const n = AN.totals.open || 0;
    b.hidden = !n;
    b.textContent = n > 99 ? "99+" : String(n);
    $("tbar-annot").title = `${tr("an.tip")}${n ? " — " + tr("an.count", { n: AN.totals.total, o: n }) : ""}`;
  }

  // ---- the drawer: list + detail ----------------------------------------------------------------------
  function drawerEl() {
    let d = $("an-drawer");
    if (d) return d;
    d = document.createElement("aside");
    d.id = "an-drawer";
    d.className = "an-drawer";
    d.hidden = true;
    d.setAttribute("aria-label", tr("an.title"));
    document.body.appendChild(d);
    d.addEventListener("click", (e) => e.stopPropagation());
    return d;
  }
  // a floating window (like the notifications popover): rounded, moved by its header, resized by
  // its corner; position and size are this browser's preference (double-click the header: back home)
  const POP_KEY = "electra.annot.pop";
  let popGeo = null;
  try { popGeo = JSON.parse(localStorage.getItem(POP_KEY) || "null"); } catch (e) { popGeo = null; }
  const savePop = () => { try { localStorage.setItem(POP_KEY, JSON.stringify(popGeo)); } catch (e) { /* session */ } };
  function homeGeo() {
    const tb = $("titlebar"), btn = $("tbar-annot");
    const top = (tb ? tb.getBoundingClientRect().bottom : 46) + 8;
    const w = Math.min(400, window.innerWidth - 16), hgt = Math.min(640, window.innerHeight - top - 12);
    const right = btn ? btn.getBoundingClientRect().right + 8 : window.innerWidth - 8;
    return { x: Math.min(window.innerWidth - w - 8, right - w), y: top, w, h: hgt };
  }
  function placeDrawer() {
    const d = drawerEl();
    d.classList.add("an-pop");
    const g = Object.assign(homeGeo(), popGeo || {});
    const W = window.innerWidth, H = window.innerHeight;
    g.w = Math.max(300, Math.min(g.w, W - 16));
    g.h = Math.max(260, Math.min(g.h, H - 16));
    g.x = Math.max(8, Math.min(g.x, W - g.w - 8));  // always on screen, whole
    g.y = Math.max(8, Math.min(g.y, H - g.h - 8));
    Object.assign(d.style, { left: `${g.x}px`, top: `${g.y}px`, width: `${g.w}px`, height: `${g.h}px` });
  }
  (function dragAndResize() {
    const d = drawerEl();
    let drag = null;
    d.addEventListener("pointerdown", (e) => {
      const head = e.target.closest(".an-head");
      if (!head || e.button !== 0 || e.target.closest("button, input, select, label, a, textarea")) return;
      const r = d.getBoundingClientRect();
      drag = { dx: e.clientX - r.left, dy: e.clientY - r.top, id: e.pointerId };
      head.setPointerCapture(e.pointerId);
      d.classList.add("dragging");
      e.preventDefault();
    });
    d.addEventListener("pointermove", (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const r = d.getBoundingClientRect();
      const x = Math.max(8 - r.width + 80, Math.min(e.clientX - drag.dx, window.innerWidth - 80));  // keep a handle on screen
      const y = Math.max(0, Math.min(e.clientY - drag.dy, window.innerHeight - 40));
      d.style.left = `${x}px`;
      d.style.top = `${y}px`;
    });
    const end = (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      drag = null;
      d.classList.remove("dragging");
      const r = d.getBoundingClientRect();
      popGeo = Object.assign({}, popGeo, { x: r.left, y: r.top });
      savePop();
      placeDrawer();
    };
    d.addEventListener("pointerup", end);
    d.addEventListener("pointercancel", end);
    d.addEventListener("dblclick", (e) => {
      if (!e.target.closest(".an-head") || e.target.closest("button, input, select, label, a")) return;
      popGeo = null;
      savePop();
      placeDrawer();
    });
    if (typeof ResizeObserver === "function") {  // the corner grip (CSS resize) changes the size
      let t;
      new ResizeObserver(() => {
        if (d.hidden || drag) return;
        clearTimeout(t);
        t = setTimeout(() => {
          const r = d.getBoundingClientRect();
          if (!r.width || !r.height) return;
          const cur = Object.assign(homeGeo(), popGeo || {});
          if (Math.abs(r.width - cur.w) < 2 && Math.abs(r.height - cur.h) < 2) return;
          popGeo = Object.assign({}, popGeo, { x: r.left, y: r.top, w: Math.round(r.width), h: Math.round(r.height) });
          savePop();
        }, 200);
      }).observe(d);
    }
  })();
  // unsaved changes in the annotation sheet: nothing is sent before Save; leaving asks first
  function leaveOk() {
    if (!AN.drawer.dirty) return true;
    if (!window.confirm(tr("an.dirty.confirm"))) return false;
    AN.drawer.dirty = false;
    return true;
  }
  window.addEventListener("beforeunload", (e) => { if (AN.drawer.dirty) { e.preventDefault(); e.returnValue = ""; } });
  function openDrawer(opts) {
    if (!leaveOk()) return;
    const D = AN.drawer;
    Object.assign(D, { open: true, view: opts.id ? "detail" : "list", id: opts.id || null });
    if ("target" in opts) D.target = opts.target || null;
    if (opts.target) { D.status = "any"; D.scope = "project"; }
    placeDrawer();
    drawerEl().hidden = false;
    $("tbar-annot") && $("tbar-annot").classList.add("open");
    renderDrawer();
  }
  function closeDrawer() {
    if (!leaveOk()) return;
    AN.drawer.open = false;
    drawerEl().hidden = true;
    $("tbar-annot") && $("tbar-annot").classList.remove("open");
  }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && AN.drawer.open && !$("an-modal")) closeDrawer(); });
  window.addEventListener("resize", () => { if (AN.drawer.open) placeDrawer(); });

  let listToken = 0;
  async function renderDrawer() {
    const D = AN.drawer, d = drawerEl();
    if (D.view === "detail" && D.id) return renderDetail();
    const pid = currentProject();
    const scopes = [["project", tr("an.scope.project")], ["all", tr("an.scope.all")], ["shared", tr("an.scope.shared")]];
    const st = [["open", tr("an.f.open")], ["done", tr("an.f.done")], ["any", tr("an.f.any")]];
    d.innerHTML = `<header class="an-head" title="${h(tr("an.move.tip"))}"><strong>${h(tr("an.title"))}</strong>
        <label class="an-markers" title="${h(tr("an.show.tip"))}"><input type="checkbox" id="an-markers"${AN.markers ? " checked" : ""}> ${h(tr("an.show"))}</label>
        <button type="button" class="an-x" id="an-close" title="${h(tr("an.close"))}">×</button></header>
      <div class="an-filters">
        <div class="an-seg" role="tablist">${scopes.map(([k, l]) => `<button type="button" data-scope="${k}" class="${D.scope === k ? "on" : ""}">${h(l)}</button>`).join("")}</div>
        <div class="an-row">
          <select id="an-f-status">${st.map(([k, l]) => `<option value="${k}"${D.status === k ? " selected" : ""}>${h(l)}</option>`).join("")}</select>
          <select id="an-f-type"><option value="">${h(tr("an.f.alltypes"))}</option>${TYPES.map((x) => `<option value="${x}"${D.type === x ? " selected" : ""}>${h(typeLabel(x))}</option>`).join("")}</select>
        </div>
        <div class="an-row">
          <input type="search" id="an-f-q" placeholder="${h(tr("an.f.search"))}" value="${h(D.q)}">
          <label class="an-chk"><input type="checkbox" id="an-f-mine"${D.mine ? " checked" : ""}> ${h(tr("an.f.mine"))}</label>
        </div>
        ${D.target ? `<div class="an-target-filter"><span>${h(tr("an.on"))} <b id="an-tf-label">${h(D.target)}</b></span><button type="button" id="an-tf-clear">×</button></div>` : ""}
      </div>
      <div class="an-legend" title="${h(tr("an.legend.tip"))}">${STATUSES.map((x) => `<span class="s-${x}"><i></i>${h(tr("an.status." + x))}</span>`).join("")}</div>
      <div class="an-sum"><span id="an-sum"></span><button type="button" class="an-review-btn" id="an-review" title="${h(tr("an.review.tip"))}">▶ ${h(tr("an.review"))}</button></div>
      <div class="an-ai-row" id="an-ai-row" hidden><button type="button" class="an-ai-btn" id="an-ai-all" title="${h(tr("an.ai.all.tip"))}"></button></div>
      <ul class="an-list" id="an-list"><li class="an-empty">${h(tr("an.loading"))}</li></ul>
      ${pid ? `<footer class="an-foot">
        <a class="an-foot-btn" id="an-rep-html" target="_blank" rel="noopener">${h(tr("an.report.html"))}</a>
        <a class="an-foot-btn" id="an-rep-csv">${h(tr("an.report.csv"))}</a>
        <a class="an-foot-btn" id="an-bcf-out">${h(tr("an.bcf.export"))}</a>
        <button type="button" class="an-foot-btn" id="an-bcf-in">${h(tr("an.bcf.import"))}</button>
        <input type="file" id="an-bcf-file" accept=".bcf,.bcfzip,.zip" hidden></footer>` : ""}`;
    $("an-close").onclick = closeDrawer;
    $("an-markers").onchange = (e) => setVisible(e.target.checked, true);
    d.querySelectorAll("[data-scope]").forEach((b) => { b.onclick = () => { D.scope = b.dataset.scope; D.target = null; renderDrawer(); }; });
    $("an-f-status").onchange = (e) => { D.status = e.target.value; loadList(); };
    $("an-f-type").onchange = (e) => { D.type = e.target.value; loadList(); };
    $("an-f-mine").onchange = (e) => { D.mine = e.target.checked; loadList(); };
    let tq;
    $("an-f-q").oninput = (e) => { clearTimeout(tq); tq = setTimeout(() => { D.q = e.target.value; loadList(); }, 250); };
    if ($("an-tf-clear")) $("an-tf-clear").onclick = () => { D.target = null; D.status = "open"; renderDrawer(); };
    $("an-review").onclick = () => startReview();
    if (pid) {  // open actions of the project: hand them to the assistant
      api("GET", `/annotations?project_id=${encodeURIComponent(pid)}&type=action&status=open&limit=1&viewer=${encodeURIComponent(viewer())}`).then((r) => {
        const n = r && r.ok ? r.totals.open : 0;
        const row = $("an-ai-row");
        if (!row) return;
        row.hidden = !n;
        $("an-ai-all").textContent = `✦ ${tr("an.ai.all", { n })}`;
        $("an-ai-all").onclick = () => processWithAI(pid, null);
      });
    }
    if (pid) {
      const lang = typeof PREFS !== "undefined" ? PREFS.lang : "fr";
      const st = D.status === "any" ? "" : D.status;
      const base = `project_id=${encodeURIComponent(pid)}&status=${st}&type=${D.type}&lang=${lang}`;
      $("an-rep-html").href = `/annotations/report?${base}&format=html`;
      $("an-rep-csv").href = `/annotations/report?${base}&format=csv`;
      $("an-bcf-out").href = `/annotations/export.bcf?project_id=${encodeURIComponent(pid)}&status=${st}`;
      $("an-bcf-in").onclick = () => $("an-bcf-file").click();
      $("an-bcf-file").onchange = async (e) => {
        const f = e.target.files[0];
        e.target.value = "";
        if (!f) return;
        const r = await fetch(`/annotations/import?project_id=${encodeURIComponent(pid)}&user=${encodeURIComponent(me().name || "")}`, { method: "POST", body: f });
        const j = await r.json().catch(() => ({ ok: false }));
        if (!j.ok) { status(tr("an.error", { msg: errOf(j) }), "error"); return; }
        status(tr("an.bcf.done", { c: j.created, u: j.updated, m: j.comments }), "ok");
        await refresh();
      };
    }
    if (D.scope === "project" && !pid) { $("an-list").innerHTML = `<li class="an-empty">${h(tr("an.noproject"))}</li>`; return; }
    await loadList();
  }
  async function loadList() {
    const D = AN.drawer, pid = currentProject();
    const q = new URLSearchParams({ viewer: viewer(), status: D.status === "any" ? "" : D.status });
    if (D.scope === "project") q.set("project_id", pid || "");
    else if (D.scope === "shared") q.set("project_id", "");
    if (D.type) q.set("type", D.type);
    if (D.mine) q.set("mine", "1");
    if (D.q) q.set("q", D.q);
    if (D.target) q.set("target", D.target);
    const tok = ++listToken;
    const r = await api("GET", `/annotations?${q}`);
    if (tok !== listToken || !$("an-list")) return;
    if (!r.ok) { $("an-list").innerHTML = `<li class="an-empty">${h(tr("an.error", { msg: errOf(r) }))}</li>`; return; }
    const items = r.annotations || [];
    AN.lastList = items.map((a) => a.id);
    $("an-sum").textContent = tr("an.count", { n: r.totals.total, o: r.totals.open });
    if (D.target && items.length && $("an-tf-label")) {
      const own = items.find((a) => a.target === D.target) || items[0];
      $("an-tf-label").textContent = `${kindLabel(own.target_kind)} ${own.resolved.label || own.target_label}`;
    }
    $("an-list").innerHTML = items.length ? items.map(cardHtml).join("") : `<li class="an-empty">${h(tr("an.empty"))}</li>`;
    $("an-list").querySelectorAll("[data-an]").forEach((li) => {
      li.onclick = (e) => { AN.drawer.edit = !!e.target.closest(".an-card-edit"); openDrawer({ id: li.dataset.an }); };
    });
  }
  function flags(a) {
    const f = [];
    if (a.modified_since) f.push(`<span class="an-flag mod" title="${h(tr("an.modified.tip"))}">${h(tr("an.modified"))}</span>`);
    if (a.overdue) f.push(`<span class="an-flag late">${h(tr("an.overdue"))}</span>`);
    if (a.ai_check) f.push(`<span class="an-flag check" title="${h(tr("an.check.flag.tip"))}">${h(tr("an.check.flag"))}</span>`);
    if (a.via) f.push(`<span class="an-flag via" title="${h(tr("an.via.tip"))}">${h(tr("an.via", { kind: kindLabel(a.target_kind) }))}</span>`);
    if (a.visibility === "private") f.push(`<span class="an-flag priv">${h(tr("an.vis.private"))}</span>`);
    return f.join("");
  }
  function excerpt(a) { const s = (a.title || a.body || "").replace(/\s+/g, " "); return s.length > 140 ? s.slice(0, 137) + "…" : s; }
  function cardHtml(a) {
    const label = a.resolved && a.resolved.exists ? a.resolved.label : a.target_label;
    const where = a.resolved && a.resolved.folio_title ? ` · ${a.resolved.folio_title}` : "";
    return `<li class="an-card s-${h(a.status)}" data-an="${h(a.id)}" tabindex="0">
      <div class="an-card-top"><span class="an-type">${h(typeLabel(a.type))}</span><span class="an-status">${h(tr("an.status." + a.status))}</span>
        <button type="button" class="an-card-edit" title="${h(tr("an.edit.tip"))}" aria-label="${h(tr("an.edit"))}">✎</button>
        ${a.priority === "high" ? `<span class="an-prio">!</span>` : ""}<span class="an-when">${h(when(a.updated_at))}</span></div>
      <div class="an-card-target">${h(kindLabel(a.target_kind))} <b>${h(label)}</b>${h(where)}</div>
      <div class="an-card-text">${h(excerpt(a))}</div>
      <div class="an-card-foot"><span>${h(who(a.author))}</span>${a.assignee ? `<span>→ ${h(a.assignee)}</span>` : ""}${a.due_date ? `<span>${h(a.due_date)}</span>` : ""}
        ${a.reply_count ? `<span>💬 ${a.reply_count}</span>` : ""}${flags(a)}</div></li>`;
  }

  async function renderDetail() {
    const D = AN.drawer, d = drawerEl();
    d.innerHTML = `<header class="an-head" title="${h(tr("an.move.tip"))}"><button type="button" class="an-back" id="an-back" title="${h(tr("an.back"))}">←</button><strong>${h(tr("an.title"))}</strong>
      <button type="button" class="an-x" id="an-close" title="${h(tr("an.close"))}">×</button></header><div class="an-detail" id="an-detail"><p class="an-empty">${h(tr("an.loading"))}</p></div>`;
    $("an-close").onclick = closeDrawer;
    $("an-back").onclick = () => { if (!leaveOk()) return; D.view = "list"; D.id = null; renderDrawer(); };
    D.dirty = false;
    const r = await api("GET", `/annotations/${encodeURIComponent(D.id)}?viewer=${encodeURIComponent(viewer())}`);
    if (!$("an-detail") || D.id == null) return;
    if (!r.ok) { $("an-detail").innerHTML = `<p class="an-empty">${h(tr("an.error", { msg: errOf(r) }))}</p>`; return; }
    const a = r.annotation, res = a.resolved || {};
    const views = (res.views || []).map((v) => ({ v, label: modName(v.module) }));
    for (const eq of a.equivalents || []) for (const v of eq.views || []) views.push({ v, label: `${modName(v.module)} · ${eq.label}` });
    const opt = (list, cur, key) => list.map((x) => `<option value="${x}"${x === cur ? " selected" : ""}>${h(tr(key + x))}</option>`).join("");
    const ctx = a.context && a.context.module ? `<span class="an-ctx">${h(tr("an.ctx.from", { mod: modName(a.context.module) }))}</span>` : "";
    $("an-detail").innerHTML = `
      <div class="an-d-target s-${h(a.status)}"><div class="an-d-kind">${h(kindLabel(a.target_kind))}${a.project_id ? "" : ` · ${h(tr("an.shared"))}`}</div>
        <div class="an-d-label">${h(res.exists ? res.label : a.target_label)}${res.folio_title && a.target_kind !== "folio" ? ` <small>· ${h(res.folio_title)}</small>` : ""}</div>
        <div class="an-d-flags">${flags(a)}${ctx}</div>
        ${(a.equivalents || []).length ? `<div class="an-d-same">${h(tr("an.same"))} : ${(a.equivalents || []).map((e) => `${h(kindLabel(e.kind))} <b>${h(e.label)}</b>`).join(", ")}</div>` : ""}
        ${views.length ? `<div class="an-openin"><span>${h(tr("an.openin"))}</span>${views.map((x, i) => `<button type="button" class="an-open" data-view="${i}">${h(x.label)}</button>`).join("")}</div>` : ""}</div>
      ${a.ai_check ? `<div class="an-check" id="an-check-box">${checkHtml(a)}</div>` : ""}
      <div class="an-d-text" id="an-d-text">
        ${a.title ? `<h3 class="an-d-title">${h(a.title)}</h3>` : ""}
        <div class="an-d-body">${h(a.body).replace(/\n/g, "<br>")}</div>
        <button type="button" class="an-link" id="an-edit" title="${h(tr("an.edit.tip"))}">✎ ${h(tr("an.edit"))}</button>
      </div>
      <div class="an-d-edit" id="an-d-edit" hidden>
        <input type="text" id="an-e-title" maxlength="200" placeholder="${h(tr("an.fld.title"))}" value="${h(a.title)}">
        <textarea id="an-e-body" rows="5">${h(a.body)}</textarea>
      </div>
      ${a.type === "action" && a.open && a.project_id ? `<div><button type="button" class="an-ai-btn" id="an-ai-one" title="${h(tr("an.ai.one.tip"))}">✦ ${h(tr("an.ai.one"))}</button></div>` : ""}
      <div class="an-d-meta">${h(who(a.author))} · ${h(when(a.created_at))}</div>
      ${lcOn() ? `<div class="an-lc" id="an-lc"></div>` : ""}
      <div class="an-grid">
        ${lcOn() ? "" : `<label>${h(tr("an.fld.status"))}<select data-f="status">${opt(STATUSES, a.status, "an.status.")}</select></label>`}
        <label>${h(tr("an.fld.type"))}<select data-f="type">${opt(TYPES, a.type, "an.type.")}</select></label>
        <label>${h(tr("an.fld.priority"))}<select data-f="priority">${opt(PRIOS, a.priority, "an.prio.")}</select></label>
        <label>${h(tr("an.fld.visibility"))}<select data-f="visibility">${opt(VIS, a.visibility, "an.vis.")}</select></label>
        <label>${h(tr("an.fld.assignee"))}<input type="text" data-f="assignee" value="${h(a.assignee)}" placeholder="${h(tr("an.assignee.ph"))}"></label>
        <label>${h(tr("an.fld.due"))}<input type="date" data-f="due_date" value="${h(a.due_date)}"></label>
      </div>
      <div class="an-savebar" id="an-savebar" hidden><span>${h(tr("an.dirty"))}</span><span class="an-spacer"></span>
        <button type="button" id="an-cancel">${h(tr("an.edit.cancel"))}</button>
        <button type="button" class="primary" id="an-save">${h(tr("an.edit.save"))}</button></div>
      ${a.tasks && a.tasks.length ? `<h4>${h(tr("an.tasks"))}</h4><ul class="an-tasks">${a.tasks.map((x) => `<li><span class="an-task-st">${h(x.status)}</span> ${h(x.title)}</li>`).join("")}</ul>` : ""}
      ${a.project_id && a.open ? `<div><button type="button" id="an-task" title="${h(tr("an.task.tip"))}">${h(tr("an.task"))}</button></div>` : ""}
      <h4>${h(tr("an.replies"))}${a.replies.length ? ` (${a.replies.length})` : ""}</h4>
      <ul class="an-replies">${a.replies.map((x) => `<li><div class="an-r-head"><b>${h(who(x.author))}</b> · ${h(when(x.at))}</div><div>${h(x.body).replace(/\n/g, "<br>")}</div></li>`).join("")}</ul>
      <textarea id="an-reply" rows="3" placeholder="${h(tr("an.reply.ph"))}"></textarea>
      <div class="an-actions"><button type="button" class="primary" id="an-reply-go">${h(tr("an.reply"))}</button>
        ${a.open ? `<button type="button" id="an-reply-res">${h(tr("an.reply.resolve"))}</button>` : ""}
        <span class="an-spacer"></span><button type="button" class="an-danger" id="an-del">${h(tr("an.delete"))}</button></div>
      <details class="an-history"><summary>${h(tr("an.history"))}</summary><ul>${a.events.map((e) => `<li><time>${h(when(e.at))}</time> <b>${h(who(e.actor))}</b> ${h(eventText(e))}</li>`).join("")}</ul></details>`;
    const box = $("an-detail");
    // changes are kept here until Save: one request, one history entry
    const pending = {};
    const orig = { title: a.title, body: a.body, status: a.status, type: a.type, priority: a.priority,
                   visibility: a.visibility, assignee: a.assignee, due_date: a.due_date };
    const BUSY = ["an-reply-go", "an-reply-res", "an-task", "an-ai-one", "an-del"];
    const paintDirty = () => {
      const n = Object.keys(pending).length;
      D.dirty = n > 0;
      $("an-savebar").hidden = !n;
      for (const id of BUSY) if ($(id)) { $(id).disabled = n > 0; $(id).title = n > 0 ? tr("an.dirty.tip") : ""; }
      box.querySelectorAll(".an-open, #an-check-box button").forEach((b) => { b.disabled = n > 0; });
    };
    const track = (f, v) => { if (v === (orig[f] == null ? "" : orig[f])) delete pending[f]; else pending[f] = v; paintDirty(); };
    const editMode = (on) => { $("an-d-text").hidden = on; $("an-d-edit").hidden = !on; if (on) $("an-e-body").focus(); };
    $("an-edit").onclick = () => editMode(true);
    $("an-e-title").oninput = (e) => track("title", e.target.value);
    $("an-e-body").oninput = (e) => track("body", e.target.value);
    box.querySelectorAll("[data-f]").forEach((el) => { el.oninput = el.onchange = () => track(el.dataset.f, el.value); });
    const save = async () => {
      if (!Object.keys(pending).length) return;
      const title = "title" in pending ? pending.title : a.title, body = "body" in pending ? pending.body : a.body;
      if (!String(body).trim() && !String(title).trim()) { editMode(true); $("an-e-body").focus(); return; }
      $("an-save").disabled = true;
      const r2 = await api("POST", `/annotations/${a.id}`, Object.assign({}, pending, { author: author() }));
      $("an-save").disabled = false;
      if (!r2.ok) { status(tr("an.error", { msg: errOf(r2) }), "error"); return; }
      D.dirty = false;
      status(tr("an.saved"), "ok");
      await refresh();  // re-renders the sheet with what was saved
    };
    const cancel = () => { D.dirty = false; renderDetail(); };
    $("an-save").onclick = save;
    $("an-cancel").onclick = cancel;
    box.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && D.dirty && e.target.id !== "an-reply") { e.preventDefault(); save(); }
      if (e.key === "Escape" && D.dirty) { e.stopPropagation(); cancel(); }
    });
    if (AN.drawer.edit) { AN.drawer.edit = false; editMode(true); }
    // a lifecycle applied to annotations: its state replaces the status (Promote / Demote)
    if (lcOn() && $("an-lc")) window.electraLifecycle.mount($("an-lc"), `annotation:${a.id}`, { onChange: () => refresh() });
    if ($("an-ai-one")) $("an-ai-one").onclick = () => processWithAI(a.project_id, a);
    if ($("an-check-box")) wireCheck($("an-check-box"), a, () => renderDrawer());
    box.querySelectorAll(".an-open").forEach((b) => { b.onclick = () => openView(views[Number(b.dataset.view)].v); });
    const send = async (resolve) => {
      const text = $("an-reply").value.trim();
      if (!text) { $("an-reply").focus(); return; }
      const r2 = await api("POST", `/annotations/${a.id}/replies`, { body: text, author: author(), status: resolve ? "resolved" : undefined });
      if (!r2.ok) { status(tr("an.error", { msg: errOf(r2) }), "error"); return; }
      await refresh();
    };
    if ($("an-task")) $("an-task").onclick = async () => {
      const r2 = await api("POST", `/annotations/${a.id}/task`, { author: author() });
      if (!r2.ok) { status(tr("an.error", { msg: errOf(r2) }), "error"); return; }
      status(tr("an.task.done"), "ok");
      await refresh();
    };
    $("an-reply-go").onclick = () => send(false);
    if ($("an-reply-res")) $("an-reply-res").onclick = () => send(true);
    $("an-del").onclick = async () => {
      if (!window.confirm(tr("an.delete.confirm"))) return;
      const r2 = await api("DELETE", `/annotations/${a.id}`, { author: author() });
      if (!r2.ok) { status(tr("an.error", { msg: errOf(r2) }), "error"); return; }
      status(tr("an.deleted"), "ok");
      AN.drawer.view = "list"; AN.drawer.id = null;
      await refresh();
      if (AN.drawer.open) renderDrawer();
    };
  }
  function eventText(e) {
    const d = e.data || {};
    if (e.kind === "status") return tr("an.ev.status", { from: tr("an.status." + d.from), to: tr("an.status." + d.to) });
    if (e.kind === "verified") return tr("an.ev.verified", { res: tr(d.ok ? "an.ev.ok" : "an.ev.ko") });
    if (e.kind === "object_deleted") return tr("an.ev.object_deleted");
    if (e.kind === "restored") return tr("an.ev.restored");
    if (e.kind === "task") return tr("an.ev.task", { title: d.title || "" });
    if (e.kind === "edited") return tr("an.ev.edited", { fields: Object.keys(d).map((k) => tr("an.fld." + (k === "due_date" ? "due" : k))).join(", ") });
    return tr("an.ev." + e.kind);
  }

  // ---- review mode: the annotations of the list, one by one, each in its object's module --------
  const RV = { ids: [], i: -1 };
  function reviewBar() {
    let b = $("an-review-bar");
    if (!b) {
      b = document.createElement("div");
      b.id = "an-review-bar";
      b.className = "an-review-bar";
      document.body.appendChild(b);
    }
    return b;
  }
  function stopReview() { RV.ids = []; RV.i = -1; const b = $("an-review-bar"); if (b) b.remove(); }
  async function startReview() {
    RV.ids = (AN.lastList || []).slice();
    if (!RV.ids.length) { status(tr("an.review.empty"), "info"); return; }
    RV.i = -1;
    await reviewStep(1);
  }
  async function reviewStep(d) {
    if (!RV.ids.length || !leaveOk()) return;
    RV.i = Math.max(0, Math.min(RV.ids.length - 1, RV.i + d));
    const id = RV.ids[RV.i];
    const r = await api("GET", `/annotations/${encodeURIComponent(id)}?viewer=${encodeURIComponent(viewer())}`);
    const b = reviewBar();
    b.innerHTML = `<button type="button" data-rv="-1"${RV.i === 0 ? " disabled" : ""}>◀ ${h(tr("an.review.prev"))}</button>
      <span class="an-rv-pos">${h(tr("an.review.pos", { i: RV.i + 1, n: RV.ids.length }))}</span>
      <button type="button" data-rv="1"${RV.i === RV.ids.length - 1 ? " disabled" : ""}>${h(tr("an.review.next"))} ▶</button>
      <button type="button" data-rv="res" class="primary">${h(tr("an.review.resolve"))}</button>
      <button type="button" data-rv="stop" class="an-x" title="${h(tr("an.review.stop"))}">×</button>`;
    b.querySelectorAll("[data-rv]").forEach((x) => {
      x.onclick = async () => {
        const v = x.dataset.rv;
        if (v === "stop") return stopReview();
        if (v === "res") { await api("POST", `/annotations/${id}`, { status: "resolved", author: author() }); await refresh(); return reviewStep(RV.i < RV.ids.length - 1 ? 1 : 0); }
        return reviewStep(Number(v));
      };
    });
    if (r.ok) {
      const a = r.annotation, views = (a.resolved && a.resolved.views) || [];
      // stay in the current module when it shows the object, else the object's first module
      const here = views.find((v) => v.module === module()) || views[0];
      if (here) await openView(here);
      openDrawer({ id });
    }
  }
  document.addEventListener("keydown", (e) => {
    if (!RV.ids.length || !e.altKey) return;
    if (e.key === "ArrowRight") { e.preventDefault(); reviewStep(1); }
    if (e.key === "ArrowLeft") { e.preventDefault(); reviewStep(-1); }
  });

  // an annotations proposal of the assistant was applied: show the new annotations
  if (typeof window.aiDecide === "function") {
    const orig = window.aiDecide;
    window.aiDecide = async function () { const r = await orig.apply(this, arguments); await refresh(); await promptChecks(); return r; };
  }

  // ---- after the assistant's change: "is it OK?" -> close, else reopen -----------------------------
  function checkHtml(a) {
    const c = a.ai_check || {};
    const label = (a.resolved && a.resolved.label) || a.target_label;
    return `<div class="an-check-q"><b>${h(tr("an.check.title"))}</b> — ${h(tr("an.check.q", { label, summary: c.summary || "", rev: c.revision_id ? tr("an.check.rev", { rev: c.revision_id }) : "" }))}</div>
      <input type="text" class="an-check-comment" placeholder="${h(tr("an.check.comment"))}">
      <div class="an-actions"><button type="button" class="primary an-check-ok">✓ ${h(tr("an.check.ok"))}</button>
        <button type="button" class="an-check-ko">✗ ${h(tr("an.check.ko"))}</button></div>`;
  }
  function wireCheck(box, a, after) {
    const go = async (ok) => {
      box.querySelectorAll("button").forEach((b) => { b.disabled = true; });
      const comment = (box.querySelector(".an-check-comment") || {}).value || "";
      const r = await api("POST", `/annotations/${a.id}/verify`, { ok, comment, author: author() });
      if (!r.ok) { status(tr("an.error", { msg: errOf(r) }), "error"); box.querySelectorAll("button").forEach((b) => { b.disabled = false; }); return; }
      const msg = ok ? tr("an.check.closed") : `${tr("an.check.reopened")} ${tr("an.check.undo")}`;
      box.innerHTML = `<div class="an-check-done ${ok ? "ok" : "ko"}">${h(msg)}</div>`;
      status(ok ? tr("an.check.closed") : tr("an.check.reopened"), "ok");
      await refresh();
      if (after) after();
    };
    box.querySelector(".an-check-ok").onclick = () => go(true);
    box.querySelector(".an-check-ko").onclick = () => go(false);
  }
  // in the assistant's conversation: one card per annotation awaiting the person's check
  async function promptChecks() {
    const log = $("ai-log");
    const pid = typeof state !== "undefined" ? state.projectId : null;
    if (!log || !pid) return;
    const r = await api("GET", `/annotations?project_id=${encodeURIComponent(pid)}&to_check=1&status=open&viewer=${encodeURIComponent(viewer())}`);
    for (const a of (r && r.ok && r.annotations) || []) {
      const key = `${a.id}:${(a.ai_check || {}).count || 1}`;
      if (log.querySelector(`.an-check-card[data-key="${CSS.escape(key)}"]`)) continue;
      const card = document.createElement("div");
      card.className = "ai-msg an-check-card an-check";
      card.dataset.key = key;
      card.innerHTML = checkHtml(a);
      log.appendChild(card);
      wireCheck(card, a, null);
      log.scrollTop = log.scrollHeight;
    }
  }
  if (typeof window.aiSend === "function") {
    const origSend = window.aiSend;
    window.aiSend = async function () { const r = await origSend.apply(this, arguments); await refresh(); await promptChecks(); return r; };
  }

  // ---- actions handed to the AI assistant: one change at a time, each approved by the person -----
  async function processWithAI(pid, a) {
    closeDrawer();  // the assistant's panel (proposals to approve) must be visible
    stopReview();
    await openView({ module: "design", project_id: pid });
    if (typeof window.switchPanel === "function") window.switchPanel("assistant");
    if (typeof window.aiSend !== "function") { status(tr("an.error", { msg: "assistant" }), "error"); return; }
    const text = a ? tr("an.ai.msg.one", { id: a.id, text: excerpt(a) }) : tr("an.ai.msg.all");
    await window.aiSend(text, "ui");
    await refresh();
  }

  // ---- "Open in ...": the same object in another module -----------------------------------------
  async function openView(v) {
    const setModule = window.electraSetModule;
    try {
      if (v.module === "design") {
        if (setModule && module() !== "design") await setModule("design");
        if (typeof state !== "undefined" && state.projectId !== v.project_id && typeof openProjectFromExplorer === "function") await openProjectFromExplorer(v.project_id);
        if ((v.device_id || v.conductor_id) && typeof goToEntity === "function") await goToEntity(v.device_id || v.conductor_id);
        else if (v.folio_id && typeof openFolio === "function") await openFolio(v.folio_id);
      } else if (v.module === "insight" && window.electraInsight) {
        window.electraInsight.show(v.model_id, Number.isInteger(v.node) ? v.node : undefined);
        if (setModule) await setModule("insight");
      } else if (v.module === "warehouse" && window.electraWarehouse) {
        if (setModule) await setModule("warehouse");
        if (window.electraWarehouse.show) await window.electraWarehouse.show(v.project_id, v.kind, v.code);
      } else if (v.module === "manage" && setModule) {
        await setModule("manage");
        if (window.electraManage && window.electraManage.openSheet && v.project_id) { try { await window.electraManage.openSheet(v.project_id); } catch (e) { /* the module is open */ } }
      } else if (v.module === "catalog" && setModule) {
        await setModule("catalog", v.function_id ? { select: v.function_id } : {});
      }
    } finally {
      await refresh();
    }
  }

  // ---- composer -------------------------------------------------------------------------------------
  function compose(target) {
    // target = {ref, label, project_id, context}
    const old = $("an-modal");
    if (old) old.remove();
    const id = me();
    const m = document.createElement("div");
    m.id = "an-modal";
    m.className = "an-modal";
    const k = parseRef(target.ref).kind;
    m.innerHTML = `<div class="an-dialog" role="dialog" aria-modal="true" aria-labelledby="an-m-title">
      <header><strong id="an-m-title">${h(tr("an.new.title"))}</strong><button type="button" class="an-x" data-close>×</button></header>
      <div class="an-m-target">${h(tr("an.on"))} ${h(kindLabel(k))} <b>${h(target.label || target.ref)}</b></div>
      <div class="an-m-types">${TYPES.map((x) => `<label class="an-pill t-${x}"><input type="radio" name="an-type" value="${x}"${x === (target.type || "note") ? " checked" : ""}><span>${h(typeLabel(x))}</span></label>`).join("")}</div>
      <textarea id="an-m-text" rows="5" placeholder="${h(tr("an.text.ph"))}">${h(target.body || "")}</textarea>
      <details class="an-m-more"><summary>${h(tr("an.more"))}</summary><div class="an-grid">
        <label>${h(tr("an.fld.title"))}<input type="text" id="an-m-titlef" maxlength="200"></label>
        <label>${h(tr("an.fld.priority"))}<select id="an-m-prio">${PRIOS.map((x) => `<option value="${x}"${x === "normal" ? " selected" : ""}>${h(tr("an.prio." + x))}</option>`).join("")}</select></label>
        <label>${h(tr("an.fld.assignee"))}<input type="text" id="an-m-assignee" placeholder="${h(tr("an.assignee.ph"))}"></label>
        <label>${h(tr("an.fld.due"))}<input type="date" id="an-m-due"></label>
        <label>${h(tr("an.fld.visibility"))}<select id="an-m-vis">${VIS.map((x) => `<option value="${x}">${h(tr("an.vis." + x))}</option>`).join("")}</select></label>
      </div></details>
      ${id.name || id.email ? "" : `<p class="an-hint">${h(tr("an.anon.tip"))}</p>`}
      <p class="an-m-err" id="an-m-err" hidden></p>
      <footer><button type="button" data-close>${h(tr("an.cancel"))}</button><button type="button" class="primary" id="an-m-save">${h(tr("an.save"))}</button></footer></div>`;
    document.body.appendChild(m);
    const close = () => m.remove();
    m.querySelectorAll("[data-close]").forEach((b) => { b.onclick = close; });
    m.addEventListener("click", (e) => { if (e.target === m) close(); });
    m.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) $("an-m-save").click(); });
    $("an-m-text").focus();
    $("an-m-save").onclick = async () => {
      const body = {
        project_id: target.project_id || null, target: target.ref, context: target.context || {},
        type: (m.querySelector('input[name="an-type"]:checked') || {}).value || "note",
        body: $("an-m-text").value, title: $("an-m-titlef").value, priority: $("an-m-prio").value,
        assignee: $("an-m-assignee").value, due_date: $("an-m-due").value, visibility: $("an-m-vis").value, author: author(),
      };
      if (!body.body.trim() && !body.title.trim()) { $("an-m-text").focus(); return; }
      $("an-m-save").disabled = true;
      const r = await api("POST", "/annotations", body);
      $("an-m-save").disabled = false;
      if (!r.ok) { const e = $("an-m-err"); e.hidden = false; e.textContent = tr("an.error", { msg: errOf(r) }); return; }
      close();
      status(tr("an.created"), "ok");
      await refresh();
    };
  }

  // ---- "Annotations" section (inspectors, detail panels) ---------------------------------------------
  // target = {ref, label, project_id, context}
  const CONTAINERS = ["project", "folio", "function", "location"];
  const SUB_KEY = "electra.annot.sub";
  let subOn = false;
  try { subOn = localStorage.getItem(SUB_KEY) === "1"; } catch (e) { /* default */ }
  function sectionHtml(target) {
    const k = parseRef(target.ref).kind;
    const linkable = (k === "device" || k === "node") && target.project_id;
    return `<section class="an-sec" data-target="${h(target.ref)}"><div class="an-sec-head"><span>${h(tr("an.sec"))}</span>
      <span class="an-sec-n"></span><button type="button" class="an-sec-add">${h(tr("an.add.long"))}</button></div>
      ${CONTAINERS.includes(k) ? `<label class="an-sub" title="${h(tr("an.sub.tip"))}"><input type="checkbox" class="an-sub-chk"${subOn ? " checked" : ""}> ${h(tr("an.sub"))}</label>` : ""}
      <ul class="an-sec-list"><li class="an-empty">${h(tr("an.loading"))}</li></ul>
      ${linkable ? `<div class="an-links"></div><button type="button" class="an-link an-link-btn" title="${h(tr("an.link.tip"))}">${h(tr("an.link"))}</button>` : ""}</section>`;
  }
  // the object's lifecycle state (Promote / Demote), above its annotations, when its type has a lifecycle
  const LC_KIND = { project: "project", folio: "folio", function: "function", location: "location", model: "model", part: "part", libfn: "libfn" };
  function lcRef(host, target) {
    const { kind, id } = parseRef(target.ref);
    if (!LC_KIND[kind] || (kind === "project" && host.id === "mg-sheet")) return null;  // Manage shows its own
    if (kind === "folio") return target.project_id ? `folio:${target.project_id}/${id}` : null;
    if ((kind === "function" || kind === "location") && !/^fl_/.test(id)) return null;  // a code nothing declared yet
    return `${kind}:${id}`;
  }
  function lcBox(host, target) {
    const L = window.electraLifecycle;
    let box = host.querySelector(":scope > .an-lcx");
    const ref = L ? lcRef(host, target) : null;
    if (!ref || !L.assigned(LC_KIND[parseRef(target.ref).kind])) { if (box) box.remove(); return; }
    if (box && box.dataset.ref === ref) return;
    if (!box) {
      box = document.createElement("div");
      box.className = "an-lcx";
      const sec = host.querySelector(":scope > .an-sec");
      host.insertBefore(box, sec || null);
    }
    box.dataset.ref = ref;
    L.mount(box, ref, {});
  }
  document.addEventListener("electra:lifecycle", (e) => {  // lifecycles edited / assigned: redraw the boxes
    if (e.detail && e.detail.ref) return;
    document.querySelectorAll(".an-sec").forEach((el) => { if (el._target && el.parentElement) { const b = el.parentElement.querySelector(":scope > .an-lcx"); if (b) b.dataset.ref = ""; lcBox(el.parentElement, el._target); } });
  });
  function section(host, target) {
    if (!host) return null;
    let el = host.querySelector(":scope > .an-sec");
    if (el && el.dataset.target === target.ref) { el._target = target; lcBox(host, target); return el; }
    if (el) el.remove();
    host.insertAdjacentHTML("beforeend", sectionHtml(target));
    el = host.querySelector(":scope > .an-sec");
    lcBox(host, target);
    el._target = target;
    el.querySelector(".an-sec-add").onclick = () => compose(el._target);
    const sub = el.querySelector(".an-sub-chk");
    if (sub) sub.onchange = () => { subOn = sub.checked; try { localStorage.setItem(SUB_KEY, subOn ? "1" : "0"); } catch (e) { /* session */ } loadSection(el); };
    const lk = el.querySelector(".an-link-btn");
    if (lk) lk.onclick = () => linkDialog(el._target);
    loadSection(el);
    return el;
  }
  async function loadSection(el) {
    const tg = el._target;
    if (!tg) return;
    const sub = el.querySelector(".an-sub-chk");
    const q = new URLSearchParams({ viewer: viewer(), aliases: "1" });
    if (sub && sub.checked) q.set("within", tg.ref); else q.set("target", tg.ref);
    if (tg.project_id) q.set("project_id", tg.project_id);
    const tok = (el._tok = (el._tok || 0) + 1);
    const r = await api("GET", `/annotations?${q}`);
    if (tok !== el._tok || !el.isConnected) return;
    const items = (r.ok && r.annotations) || [];
    const open = items.filter((a) => a.open).length;
    el.querySelector(".an-sec-n").textContent = items.length ? `${open}/${items.length}` : "";
    const list = el.querySelector(".an-sec-list");
    const show = items.filter((a) => a.open).concat(items.filter((a) => !a.open)).slice(0, 5);
    list.innerHTML = show.length ? show.map((a) => `<li class="an-mini s-${h(a.status)}" data-an="${h(a.id)}" title="${h(typeLabel(a.type))} · ${h(tr("an.status." + a.status))}">
        <span class="an-dot"></span><span class="an-mini-text">${h(excerpt(a))}</span>${a.via ? `<span class="an-flag via">${h(tr("an.via", { kind: kindLabel(a.target_kind) }))}</span>` : ""}
        <span class="an-mini-who">${h(who(a.author))}</span></li>`).join("") +
      (items.length > show.length ? `<li class="an-more"><button type="button" class="an-link">${h(tr("an.sec.all", { n: items.length }))}</button></li>` : "")
      : `<li class="an-empty">${h(tr("an.sec.none"))}</li>`;
    list.querySelectorAll("[data-an]").forEach((li) => { li.onclick = () => openDrawer({ id: li.dataset.an, target: tg.ref }); });
    const more = list.querySelector(".an-link");
    if (more) more.onclick = () => openDrawer({ target: tg.ref });
    if (el.querySelector(".an-links")) loadLinks(el);
  }
  async function loadLinks(el) {
    const tg = el._target;
    const r = await api("GET", `/objects/links?project_id=${encodeURIComponent(tg.project_id || "")}&target=${encodeURIComponent(tg.ref)}`);
    const box = el.querySelector(".an-links");
    if (!box || !r.ok) return;
    const rows = (r.links || []).map((l) => ({ id: l.id, other: l.a.ref === tg.ref ? l.b : l.a }));
    box.innerHTML = rows.length ? `<div class="an-links-head">${h(tr("an.links"))}</div>` + rows.map((x) => `<div class="an-link-row">
        <span>${h(kindLabel(x.other.kind))} <b>${h(x.other.label || x.other.id)}</b></span>
        <button type="button" class="an-x" data-unlink="${h(x.id)}" title="${h(tr("an.link.remove"))}">×</button></div>`).join("") : "";
    box.querySelectorAll("[data-unlink]").forEach((b) => { b.onclick = async () => { await api("DELETE", `/objects/links/${b.dataset.unlink}`); await refresh(); }; });
  }

  // "Same object as...": a schematic device <-> an object of the project's 3D model
  async function linkDialog(target) {
    const k = parseRef(target.ref).kind, pid = target.project_id;
    let options = [];
    if (k === "node") {  // the devices of the project
      const r = await api("POST", `/projects/${encodeURIComponent(pid)}/tools/find_device`, { params: {} });
      options = ((r && r.data) || []).map((d) => ({ ref: `device:${d.id}`, label: d.reference || d.id }))
        .sort((a, b) => a.label.localeCompare(b.label, undefined, { numeric: true }));
    } else {  // the objects of the project's 3D models
      const ms = await api("GET", `/insight/models?project_id=${encodeURIComponent(pid)}`);
      for (const m of (ms && ms.models) || []) {
        const full = await api("GET", `/insight/models/${m.id}`);
        for (const n of ((full.model || {}).summary || {}).nodes || []) if (n.name) options.push({ ref: `node:${m.id}#${n.index}`, label: `${n.name} — ${m.name}` });
      }
    }
    const old = $("an-modal");
    if (old) old.remove();
    const m = document.createElement("div");
    m.id = "an-modal";
    m.className = "an-modal";
    m.innerHTML = `<div class="an-dialog" role="dialog" aria-modal="true"><header><strong>${h(tr("an.link.title"))}</strong><button type="button" class="an-x" data-close>×</button></header>
      <div class="an-m-target">${h(kindLabel(k))} <b>${h(target.label)}</b></div>
      ${options.length ? `<label class="an-grid1">${h(tr(k === "node" ? "an.link.device" : "an.link.node"))}
        <select id="an-l-other">${options.map((o) => `<option value="${h(o.ref)}">${h(o.label)}</option>`).join("")}</select></label>` : `<p class="an-hint">${h(tr("an.link.none"))}</p>`}
      <footer><button type="button" data-close>${h(tr("an.cancel"))}</button>${options.length ? `<button type="button" class="primary" id="an-l-go">${h(tr("an.save"))}</button>` : ""}</footer></div>`;
    document.body.appendChild(m);
    m.querySelectorAll("[data-close]").forEach((b) => { b.onclick = () => m.remove(); });
    m.addEventListener("click", (e) => { if (e.target === m) m.remove(); });
    if ($("an-l-go")) $("an-l-go").onclick = async () => {
      const r = await api("POST", "/objects/links", { project_id: pid, a: target.ref, b: $("an-l-other").value, author: author() });
      if (!r.ok) { status(tr("an.error", { msg: errOf(r) }), "error"); return; }
      m.remove();
      status(tr("an.link.done"), "ok");
      await refresh();
    };
  }

  // ---- EtapX Schematic: inspector section + markers on the canvas -----------------------------------
  function designTarget() {
    if (typeof state === "undefined" || !state.projectId) return null;
    const pid = state.projectId;
    if (state.selectedConductorId) {
      const c = (state.conductors || []).find((x) => x.id === state.selectedConductorId);
      return { ref: `conductor:${state.selectedConductorId}`, label: (c && c.num) || tr("an.kind.conductor"), project_id: pid,
        context: { module: "design", folio_id: state.diagramId } };
    }
    if (state.selectedDeviceId && state.selection && state.selection.size <= 1) {
      const d = (state.devices || []).find((x) => x.id === state.selectedDeviceId);
      return { ref: `device:${state.selectedDeviceId}`, label: (d && d.reference) || "?", project_id: pid,
        context: { module: "design", folio_id: state.diagramId, x: d ? d.x : null, y: d ? d.y : null } };
    }
    if (state.selection && state.selection.size > 1) return null;
    if (!state.diagramId) return { ref: `project:${pid}`, label: "", project_id: pid, context: { module: "design" } };
    const f = (typeof explorer !== "undefined" && explorer.folios && (explorer.folios[pid] || []).find((x) => x.id === state.diagramId)) || null;
    return { ref: `folio:${state.diagramId}`, label: (f && f.title) || `Folio ${state.diagramId}`, project_id: pid, context: { module: "design", folio_id: state.diagramId } };
  }
  function syncDesignInspector() {
    const panel = $("panel-inspector");
    if (!panel) return;
    const tg = designTarget();
    const cur = panel.querySelector(":scope > .an-sec");
    if (!tg) { if (cur) cur.remove(); const lb = panel.querySelector(":scope > .an-lcx"); if (lb) lb.remove(); return; }
    section(panel, tg);
  }
  const insp = $("panel-inspector");
  if (insp) new MutationObserver(() => { if (!insp.querySelector(":scope > .an-sec") || (designTarget() && insp.querySelector(":scope > .an-sec").dataset.target !== designTarget().ref)) syncDesignInspector(); })
    .observe(insp, { childList: true });

  const RANK = { issue: 0, action: 1, question: 2, review: 3, decision: 4, note: 5 };
  // colour code = status (open, in progress, resolved, closed): the most pressing one counted
  const stOf = (c) => (c && c.status) || (c && c.open ? "open" : "resolved");
  function markerFor(ref) {
    const c = countOf(ref);
    if (!c || !c.total) return null;
    return { n: c.open || c.total, open: c.open > 0, type: c.type || "note", status: stOf(c) };
  }
  function drawMark(layer, x, y, ref, info, label) {
    const g = svgEl(NS, "g", { class: `an-mark s-${info.status}${info.open ? " open" : " done"}`, transform: `translate(${x},${y})`, "data-ref": ref });
    const tip = svgEl(NS, "title", {});
    tip.textContent = `${label} — ${tr("an.marker.tip", { n: info.open ? info.n : 0 })}`;
    g.appendChild(tip);
    g.appendChild(svgEl(NS, "path", { d: "M-8,-7 h16 a2,2 0 0 1 2,2 v8 a2,2 0 0 1 -2,2 h-9 l-4,4 v-4 h-3 a2,2 0 0 1 -2,-2 v-8 a2,2 0 0 1 2,-2 z" }));
    const tx = svgEl(NS, "text", { x: 0, y: 2.5, "text-anchor": "middle" });
    tx.textContent = info.n > 9 ? "9+" : String(info.n);
    g.appendChild(tx);
    g.addEventListener("pointerdown", (e) => { e.stopPropagation(); e.preventDefault(); });
    g.addEventListener("click", (e) => { e.stopPropagation(); openDrawer({ target: ref }); });
    layer.appendChild(g);
  }
  function paintDesignMarkers() {
    const svg = $("canvas");
    if (!svg || typeof state === "undefined") return;
    const old = svg.querySelector("g.an-layer");
    if (old) old.remove();
    if (!AN.markers || !state.projectId || AN.pid !== state.projectId || typeof svgEl !== "function") return;
    const layer = svgEl(NS, "g", { class: "an-layer" });
    for (const d of state.devices || []) {
      const info = markerFor(`device:${d.id}`);
      if (!info) continue;
      const ex = typeof deviceExtent === "function" ? deviceExtent(d) : { x1: d.x + 20, y0: d.y - 20 };
      drawMark(layer, ex.x1 + 4, ex.y0 - 6, `device:${d.id}`, info, d.reference || "");
    }
    for (const c of state.conductors || []) {
      const info = markerFor(`conductor:${c.id}`);
      if (!info || typeof conductorPoints !== "function") continue;
      const pts = conductorPoints(c);
      if (!pts || !pts.length) continue;
      const p = pts[Math.floor(pts.length / 2)], q = pts[Math.max(0, Math.floor(pts.length / 2) - 1)];
      drawMark(layer, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2 - 10, `conductor:${c.id}`, info, c.num || "");
    }
    const fi = state.diagramId ? markerFor(`folio:${state.diagramId}`) : null;
    if (fi) {
      const L = state.layout;
      drawMark(layer, (L ? L.width : 1050) - 18, 14, `folio:${state.diagramId}`, fi, "Folio");
    }
    svg.appendChild(layer);
  }
  if (typeof window.renderCanvas === "function") {
    const orig = window.renderCanvas;
    window.renderCanvas = function () { const r = orig.apply(this, arguments); try { paintDesignMarkers(); } catch (e) { /* markers are a bonus */ } return r; };
  }
  if (typeof window.openProject === "function") {
    const origOpen = window.openProject;
    window.openProject = async function () { const r = await origOpen.apply(this, arguments); refresh(); return r; };
  }

  // ---- EtapX 3DInsight: pins + section in the detail panel -----------------------------------------
  function insightTarget() {
    const I = window.electraInsight;
    if (!I || !I.model) return null;
    const m = I.model();
    if (!m) return null;
    const sel = I.state().selected;
    if (Number.isInteger(sel)) {
      const el = document.querySelector("#in-sel .in-sel-name");
      return { ref: `node:${m.id}#${sel}`, label: el ? el.textContent : `#${sel}`, project_id: m.project_id,
        context: { module: "insight", model_id: m.id, node: sel, cam: I.state().cam } };
    }
    return { ref: `model:${m.id}`, label: m.name, project_id: m.project_id, context: { module: "insight", model_id: m.id } };
  }
  const iview = $("insight-view");
  if (iview) {
    new MutationObserver(() => {
      const host = $("in-sel");
      if (!host) return;
      const tg = insightTarget();
      const cur = host.querySelector(":scope > .an-sec");
      if (!tg) { if (cur) cur.remove(); const lb = host.querySelector(":scope > .an-lcx"); if (lb) lb.remove(); return; }
      if (!cur || cur.dataset.target !== tg.ref) section(host, tg);
    }).observe(iview, { childList: true, subtree: true });
  }
  let pinLayer = null;
  function pins(pv) {
    const I = window.electraInsight, cv = I && I.canvas();
    if (!cv) return;
    if (!pinLayer || !pinLayer.isConnected) {
      pinLayer = document.createElement("div");
      pinLayer.className = "an-pins";
      cv.parentElement.appendChild(pinLayer);
    }
    const m = I.model();
    const refs = m && AN.markers ? Object.keys(AN.summary).filter((r) => r.startsWith(`node:${m.id}#`)) : [];
    const keep = new Set();
    for (const ref of refs) {
      const info = markerFor(ref);
      const i = Number(ref.split("#")[1]);
      const c = info && I.nodeCenter(i);
      if (!c) continue;
      const x = pv[0] * c[0] + pv[4] * c[1] + pv[8] * c[2] + pv[12], y = pv[1] * c[0] + pv[5] * c[1] + pv[9] * c[2] + pv[13],
        w = pv[3] * c[0] + pv[7] * c[1] + pv[11] * c[2] + pv[15];
      let el = pinLayer.querySelector(`[data-ref="${CSS.escape(ref)}"]`);
      if (!el) {
        el = document.createElement("button");
        el.type = "button";
        el.dataset.ref = ref;
        el.addEventListener("pointerdown", (e) => e.stopPropagation());
        el.addEventListener("click", (e) => { e.stopPropagation(); I.select(i); openDrawer({ target: ref }); });
        pinLayer.appendChild(el);
      }
      el.className = `an-pin s-${info.status}${info.open ? " open" : " done"}`;
      el.textContent = info.n > 9 ? "9+" : String(info.n);
      el.title = tr("an.marker.tip", { n: info.open ? info.n : 0 });
      keep.add(el);
      if (w <= 0.05) { el.style.display = "none"; continue; }
      const sx = (x / w * 0.5 + 0.5) * cv.clientWidth, sy = (0.5 - y / w * 0.5) * cv.clientHeight;
      el.style.display = sx < 0 || sy < 0 || sx > cv.clientWidth || sy > cv.clientHeight ? "none" : "";
      el.style.left = `${sx}px`; el.style.top = `${sy}px`;
    }
    pinLayer.querySelectorAll(".an-pin").forEach((el) => { if (!keep.has(el)) el.remove(); });
  }
  if (window.electraInsight && window.electraInsight.onFrame) window.electraInsight.onFrame(pins);

  // ---- counters on the cards / rows / trees of every module ---------------------------------------
  // [selector, (element) -> {open, total, type} | null]: a chip is added to (or removed from) each match
  const isOpenProj = (pid) => typeof state !== "undefined" && state.projectId === pid;
  const DECOR = [
    [".ex-folio .ex-name[data-folio-id]", (el) => (AN.pid && isOpenProj(AN.pid) ? AN.byFolio[el.dataset.folioId] : null)],
    ["#device-list .device-row[data-dev]", (el) => countOf(`device:${el.dataset.dev}`)],
    ["#warehouse-view .cat-card[data-kind][data-code]", (el) => AN.byCode[`${el.dataset.kind}:${el.dataset.code}`]],
    ["#warehouse-view .fl-dev[data-dev]", (el) => countOf(`device:${el.dataset.dev}`)],
    ["#catalog-view .cat-card[data-fn]", (el) => countOf(`libfn:${el.dataset.fn}`)],
    ["#catalog-view tr[data-part] td:first-child", (el) => countOf(`part:${el.closest("tr").dataset.part}`)],
    ["#mg-table tr[data-pid] td:first-child", (el) => AN.byProject[el.closest("tr").dataset.pid]],
    ["tr[data-item] td:first-child", (el) => countOf(`item:${el.closest("tr").dataset.item}`)],
  ];
  function chip(info) {
    const c = document.createElement("span");
    c.className = `an-chip s-${stOf(info)}${info.open ? " open" : " done"}`;
    c.textContent = String(info.open || info.total);
    c.title = tr("an.marker.tip", { n: info.open || 0 });
    return c;
  }
  let decorating = false;
  function decorate() {
    if (decorating) return;
    decorating = true;
    try {
      for (const [sel, get] of DECOR) {
        document.querySelectorAll(sel).forEach((el) => {
          let info = null;
          try { info = get(el); } catch (e) { info = null; }
          const old = el.querySelector(":scope > .an-chip");
          const key = info && info.total ? `${info.open}/${info.total}/${info.type}` : "";
          if (old && old.dataset.k === key) return;
          if (old) old.remove();
          if (!key) return;
          const c = chip(info);
          c.dataset.k = key;
          el.appendChild(c);
        });
      }
    } finally { decorating = false; }
  }
  let decoPending = false;
  new MutationObserver((muts) => {
    if (decorating || decoPending) return;
    if (muts.every((m) => [...m.addedNodes].every((n) => n.nodeType === 1 && n.classList && n.classList.contains("an-chip")))) return;
    decoPending = true;
    requestAnimationFrame(() => { decoPending = false; decorate(); });
  }).observe(document.body, { childList: true, subtree: true });

  // the device list of EtapX Schematic: rows carry their device id (for the chips)
  if (typeof window.renderDeviceList === "function") {
    const orig = window.renderDeviceList;
    window.renderDeviceList = function () {
      const r = orig.apply(this, arguments);
      const rows = document.querySelectorAll("#device-list .device-row");
      (state.devices || []).forEach((d, i) => { if (rows[i]) rows[i].dataset.dev = d.id; });
      return r;
    };
  }

  // ---- DRC finding -> reservation on the element it names ---------------------------------------
  if (typeof window.findingEl === "function") {
    const orig = window.findingEl;
    window.findingEl = function (f, severity) {
      const div = orig.apply(this, arguments);
      const ent = (f && f.entities) || [];
      if (ent.length && typeof state !== "undefined" && state.projectId) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "an-drc-btn";
        b.textContent = tr("an.drc.issue");
        b.title = tr("an.drc.issue.tip");
        b.onclick = async (e) => {
          e.stopPropagation();
          const id = ent[0];
          const dev = (state.devices || []).find((d) => d.id === id);
          const cond = (state.conductors || []).find((c) => c.id === id);
          const res = await api("GET", `/objects/resolve?project_id=${encodeURIComponent(state.projectId)}&ref=${encodeURIComponent(`${cond && !dev ? "conductor" : "device"}:${id}`)}`);
          const obj = res.ok && res.object.exists ? res.object : null;
          if (!obj) { status(tr("an.error", { msg: id }), "error"); return; }
          compose({ ref: obj.ref, label: obj.label, project_id: state.projectId, type: "issue",
            body: `${f.rule_id || f.code || "DRC"} : ${f.message || ""}`, context: { module: "design", folio_id: obj.folio_id, drc: f.rule_id || f.code || "" } });
        };
        div.appendChild(b);
      }
      return div;
    };
  }

  // ---- sections in the other modules' detail panels ----------------------------------------------
  function detailTarget(host) {
    if (host.id === "wh-detail" && window.electraWarehouse) {
      const w = window.electraWarehouse.state();
      if (!w.sel || !w.projectId || w.tab === "tree") return null;
      const k = w.sel.kind === "location" ? "location" : "function";
      return { ref: `${k}:${w.sel.code}`, label: w.sel.code, project_id: w.projectId, context: { module: "warehouse" } };
    }
    if (host.id === "cat-detail") {
      const ui = window.electraCatalogUI;
      if (ui && ui.tab() === "parts" && window.electraEquipment) {
        const pid = window.electraEquipment.state().selected;
        return pid ? { ref: `part:${pid}`, label: (host.querySelector("h3") || {}).textContent || pid, project_id: null, context: { module: "catalog" } } : null;
      }
      const f = typeof window.electraActiveFunction === "function" ? window.electraActiveFunction() : null;
      return f ? { ref: `libfn:${f.id}`, label: f.name, project_id: null, context: { module: "catalog" } } : null;
    }
    if (host.id === "mg-sheet" && window.electraManage) {
      const pid = window.electraManage.state().pid;
      return pid && !host.hidden ? { ref: `project:${pid}`, label: (host.querySelector("h2, h1") || {}).textContent || "", project_id: pid, context: { module: "manage" } } : null;
    }
    return null;
  }
  const watched = new WeakSet();
  function watchDetail(id) {
    const host = $(id);
    if (!host || watched.has(host)) return;
    watched.add(host);
    const sync = () => {
      const tg = detailTarget(host);
      const cur = host.querySelector(":scope > .an-sec");
      if (!tg) { if (cur) cur.remove(); const lb = host.querySelector(":scope > .an-lcx"); if (lb) lb.remove(); return; }
      if (!cur || cur.dataset.target !== tg.ref) section(host, tg);
    };
    new MutationObserver(() => sync()).observe(host, { childList: true });
    sync();
  }
  // the module views are built when their script runs; watch for them
  const watchAll = () => ["wh-detail", "cat-detail", "mg-sheet"].forEach(watchDetail);
  watchAll();
  new MutationObserver(watchAll).observe(document.body, { attributes: true, attributeFilter: ["data-module"] });

  // ---- notifications: assigned to me, replies to mine, mentions -------------------------------------
  const INBOX_KEY = "electra.annot.inbox";
  async function pollInbox() {
    const i = me();
    if (!i.name && !i.email) return;
    let since = 0;
    try { since = Number(localStorage.getItem(INBOX_KEY)) || 0; } catch (e) { /* default */ }
    if (!since) since = Date.now() / 1000 - 7 * 86400;
    const r = await api("GET", `/annotations/inbox?viewer=${encodeURIComponent(viewer())}&name=${encodeURIComponent(i.name || "")}&since=${since}`);
    if (!r || !r.ok) return;
    try { localStorage.setItem(INBOX_KEY, String(r.now)); } catch (e) { /* session */ }
    for (const it of r.items || []) {
      if (typeof window.electraNotify === "function") window.electraNotify(tr("an.inbox." + it.kind, { who: who(it.by), label: it.label }), "warn");
    }
  }
  setTimeout(pollInbox, 3000);
  setInterval(pollInbox, 60000);

  // ---- follow the module and the project ----------------------------------------------------------
  new MutationObserver(() => { refresh(); if (AN.drawer.open) placeDrawer(); }).observe(document.body, { attributes: true, attributeFilter: ["data-module"] });
  if (typeof onLanguageChange === "function") onLanguageChange(() => { paintBadge(); const eye = $("tbar-annot-eye"); if (eye) eye.title = tr("an.show.tip"); if (AN.drawer.open && !AN.drawer.dirty) renderDrawer(); document.querySelectorAll(".an-sec").forEach((el) => { const tg = el._target; const host = el.parentElement; el.remove(); if (tg) section(host, tg); }); });

  window.electraAnnot = {
    open: (opts) => openDrawer(opts || {}), close: closeDrawer, compose, refresh, section,
    summary: () => ({ projectId: AN.pid, byRef: Object.assign({}, AN.summary), totals: Object.assign({}, AN.totals) }),
    count: countOf, state: () => ({ drawer: Object.assign({}, AN.drawer), markers: AN.markers, review: { i: RV.i, n: RV.ids.length } }),
    review: startReview, stopReview, processWithAI, setVisible: (on) => setVisible(on, false), visible: () => AN.markers,
  };
  mountButton();
  setVisible(AN.markers, false);
  refresh();
  setTimeout(refresh, 1500);  // the editor opens its last project after this script runs
})();
