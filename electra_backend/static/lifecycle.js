/*
 * Object lifecycles (lifecycle.py): the editor (opened from EtapX Manage), the state chip and the
 * Promote / Demote widget used by every module (Manage projects and items, annotations, catalog parts,
 * library functions, functions / locations, 3D models, folios).
 *
 *   window.electraLifecycle = {
 *     openEditor(),                       the editor: lifecycles, states (ID, labels per language), transitions
 *                                         (ID, labels), a diagram whose states and relations can be dragged,
 *                                         assignments to object types
 *     mount(el, ref, {compact, onChange}) state + transitions + history of one object (hidden when the
 *                                         object's type has no lifecycle)
 *     menu(anchor, ref, onDone)           a small Promote / Demote menu (rows of a list)
 *     chip(state), label(state), states(refs), assigned(type), overview(), refresh(), typeLabel(type)
 *   }
 * Labels follow the interface language (PREFS.lang): state.labels[lang], else state.label.
 * A transition done here dispatches the document event "electra:lifecycle" {ref, state}.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])));
  const LANGS = ["fr", "en", "de", "es", "it", "ja", "zh"];
  const LANG_NAMES = { fr: "Français", en: "English", de: "Deutsch", es: "Español", it: "Italiano", ja: "日本語", zh: "中文" };
  const ui = () => { const l = (typeof PREFS !== "undefined" && PREFS.lang) || "fr"; return LANGS.includes(l) ? l : "en"; };
  // the label of a state / transition / type / condition in the interface language
  const pick = (x, lg) => { if (!x) return ""; lg = lg || ui(); return (x.labels && (x.labels[lg] || x.labels.en || x.labels.fr)) || x.label || x.key || ""; };
  const pickL = (labels, fallback) => (labels && (labels[ui()] || labels.en || labels.fr)) || fallback || "";
  const langOf = (x) => x[ui()] || x.en || x.fr || x.key;

  const TXT = {
    fr: {
      "lc.title": "Cycles de vie", "lc.tip": "Cycles de vie des objets : statuts, transitions (promouvoir / rétrograder), affectation aux types d'objets",
      "lc.help": "Un cycle de vie est une suite d'états et les transitions permises entre eux. Affecté à un type d'objet, il remplace le statut de ce type : l'état ne change que par Promouvoir / Rétrograder, avec les contrôles de la transition.",
      "lc.list": "Cycles", "lc.new": "+ Nouveau", "lc.dup": "Dupliquer", "lc.del": "Supprimer", "lc.save": "Enregistrer", "lc.close": "Fermer",
      "lc.name": "Nom", "lc.desc": "Description", "lc.states": "États", "lc.trans": "Transitions", "lc.assign": "Affectation aux types d'objets",
      "lc.diagram": "Diagramme", "lc.addState": "+ État", "lc.addTrans": "+ Transition", "lc.autoTrans": "Transitions standard",
      "lc.autoTrans.tip": "Ajoute, entre états successifs, une promotion vers le suivant et une rétrogradation vers le précédent",
      "lc.label": "Libellé", "lc.cat": "Catégorie", "lc.color": "Couleur", "lc.initial": "Initial", "lc.final": "Final", "lc.locked": "Verrouillé",
      "lc.locked.tip": "Objet en lecture seule dans cet état (il peut encore être déplacé ; rétrograder pour le modifier)",
      "lc.from": "De", "lc.to": "Vers", "lc.kind": "Sens", "lc.promote": "Promouvoir", "lc.demote": "Rétrograder", "lc.comment": "Commentaire obligatoire",
      "lc.conds": "Contrôles", "lc.noconds": "Aucun", "lc.type": "Type d'objet", "lc.cycle": "Cycle de vie", "lc.own": "— Statut propre (pas de cycle) —",
      "lc.assign.ask": "Appliquer « {lc} » aux {type} ? Leur statut suivra désormais ce cycle de vie (l'état de chaque objet est déduit de son statut actuel).",
      "lc.unassign.ask": "Retirer le cycle de vie des {type} ? Ils retrouvent leur statut propre.",
      "lc.assigned": "Affectation enregistrée.", "lc.saved": "Cycle de vie enregistré.", "lc.deleted": "Cycle de vie supprimé.",
      "lc.del.ask": "Supprimer le cycle de vie « {n} » ?", "lc.dirty": "Modifications non enregistrées : les abandonner ?",
      "lc.cat.new": "Nouveau", "lc.cat.in_progress": "En cours", "lc.cat.review": "En revue", "lc.cat.done": "Terminé", "lc.cat.cancelled": "Annulé",
      "lc.cat.tip": "La catégorie fait suivre le statut d'origine du type (ex. un projet « Terminé » est Livré, une tâche Terminée)",
      "lc.usedBy": "Utilisé par", "lc.unused": "non affecté", "lc.state": "État", "lc.history": "Historique", "lc.noHistory": "Aucun changement d'état.",
      "lc.noTrans": "Aucune transition depuis cet état.", "lc.blocked": "Bloqué : {why}", "lc.commentPh": "Commentaire (motif, décision…)",
      "lc.confirm": "{verb} « {obj} » : {from} → {to}", "lc.apply": "Appliquer", "lc.cancel": "Annuler", "lc.done": "« {obj} » : {to}.",
      "lc.lockedObj": "Verrouillé dans l'état « {s} » : rétrogradez pour modifier.", "lc.newName": "Nouveau cycle de vie",
      "lc.rmState": "Retirer cet état", "lc.rmTrans": "Retirer cette transition", "lc.up": "Monter", "lc.down": "Descendre",
      "lc.by": "par {who}", "lc.menu": "Changer l'état (promouvoir / rétrograder)", "lc.objects": "objets",
      "lc.id": "ID", "lc.sid.tip": "Identifiant de l'état (lettres, chiffres, _ . -). Le changer : les objets dans cet état et leur historique le suivent.",
      "lc.tid.tip": "Identifiant de la transition (lettres, chiffres, _ . -). Vide : t_<de>__<vers>, qui suit les ID des états.",
      "lc.editLang": "Langue des libellés", "lc.editLang.tip": "Les libellés des états et des transitions sont saisis dans cette langue ; une langue sans libellé affiche le libellé par défaut.",
      "lc.langs": "Langues", "lc.langs.tip": "Langues renseignées : {l}", "lc.default": "Par défaut : {l}",
      "lc.layout": "Disposition automatique", "lc.layout.tip": "Replace les états en ligne et redresse les relations",
      "lc.diag.tip": "Glissez un état pour le déplacer, la poignée d'une relation pour la courber. Double-clic sur une poignée : forme par défaut.",
      "lc.badId": "ID « {id} » invalide : lettres, chiffres, _ . - (40 caractères au plus, commence par une lettre ou un chiffre).",
      "lc.dupId": "ID « {id} » utilisé deux fois.", "lc.s.draft": "Brouillon", "lc.s.wip": "En cours", "lc.s.done": "Terminé", "lc.s.new": "État {n}",
      "lc.lang.note": "Libellés saisis en {l} (langue de l'interface)", "ad.s.lifecycles": "Cycles de vie", "ad.sub.lifecycles": "Les cycles de vie des objets (états, transitions promouvoir / rétrograder, contrôles) et leur affectation aux types d'objets. Un cycle affecté remplace le statut du type.",
      "lc.openEditor": "Ouvrir l'éditeur", "lc.editAssign": "Modifier les affectations", "lc.c.trans": "Transitions", "lc.c.types": "Types d'objets",
    },
    en: {
      "lc.title": "Lifecycles", "lc.tip": "Object lifecycles: statuses, transitions (promote / demote), assignment to object types",
      "lc.help": "A lifecycle is a series of states and the transitions allowed between them. Assigned to an object type, it replaces that type's status: the state only changes by Promote / Demote, with the transition's checks.",
      "lc.list": "Lifecycles", "lc.new": "+ New", "lc.dup": "Duplicate", "lc.del": "Delete", "lc.save": "Save", "lc.close": "Close",
      "lc.name": "Name", "lc.desc": "Description", "lc.states": "States", "lc.trans": "Transitions", "lc.assign": "Assignment to object types",
      "lc.diagram": "Diagram", "lc.addState": "+ State", "lc.addTrans": "+ Transition", "lc.autoTrans": "Standard transitions",
      "lc.autoTrans.tip": "Adds, between successive states, a promotion to the next one and a demotion to the previous one",
      "lc.label": "Label", "lc.cat": "Category", "lc.color": "Color", "lc.initial": "Initial", "lc.final": "Final", "lc.locked": "Locked",
      "lc.locked.tip": "Object read-only in this state (it can still be moved; demote it to change it)",
      "lc.from": "From", "lc.to": "To", "lc.kind": "Direction", "lc.promote": "Promote", "lc.demote": "Demote", "lc.comment": "Comment required",
      "lc.conds": "Checks", "lc.noconds": "None", "lc.type": "Object type", "lc.cycle": "Lifecycle", "lc.own": "— Own status (no lifecycle) —",
      "lc.assign.ask": "Apply “{lc}” to {type}? Their status will follow this lifecycle (each object's state is derived from its current status).",
      "lc.unassign.ask": "Remove the lifecycle of {type}? They get their own status back.",
      "lc.assigned": "Assignment saved.", "lc.saved": "Lifecycle saved.", "lc.deleted": "Lifecycle deleted.",
      "lc.del.ask": "Delete lifecycle “{n}”?", "lc.dirty": "Unsaved changes: discard them?",
      "lc.cat.new": "New", "lc.cat.in_progress": "In progress", "lc.cat.review": "In review", "lc.cat.done": "Done", "lc.cat.cancelled": "Cancelled",
      "lc.cat.tip": "The category drives the type's original status (e.g. a project “Done” is Delivered, a task Done)",
      "lc.usedBy": "Used by", "lc.unused": "not assigned", "lc.state": "State", "lc.history": "History", "lc.noHistory": "No state change.",
      "lc.noTrans": "No transition from this state.", "lc.blocked": "Blocked: {why}", "lc.commentPh": "Comment (reason, decision…)",
      "lc.confirm": "{verb} “{obj}”: {from} → {to}", "lc.apply": "Apply", "lc.cancel": "Cancel", "lc.done": "“{obj}”: {to}.",
      "lc.lockedObj": "Locked in state “{s}”: demote it to change it.", "lc.newName": "New lifecycle",
      "lc.rmState": "Remove this state", "lc.rmTrans": "Remove this transition", "lc.up": "Move up", "lc.down": "Move down",
      "lc.by": "by {who}", "lc.menu": "Change the state (promote / demote)", "lc.objects": "objects",
      "lc.id": "ID", "lc.sid.tip": "State identifier (letters, digits, _ . -). Changing it: the objects in this state and their history follow.",
      "lc.tid.tip": "Transition identifier (letters, digits, _ . -). Empty: t_<from>__<to>, which follows the state IDs.",
      "lc.editLang": "Label language", "lc.editLang.tip": "State and transition labels are entered in this language; a language without a label shows the default label.",
      "lc.langs": "Languages", "lc.langs.tip": "Languages filled in: {l}", "lc.default": "Default: {l}",
      "lc.layout": "Automatic layout", "lc.layout.tip": "Puts the states back in a row and straightens the relations",
      "lc.diag.tip": "Drag a state to move it, a relation's handle to bend it. Double-click a handle: default shape.",
      "lc.badId": "Invalid ID “{id}”: letters, digits, _ . - (40 characters at most, starting with a letter or a digit).",
      "lc.dupId": "ID “{id}” used twice.", "lc.s.draft": "Draft", "lc.s.wip": "In progress", "lc.s.done": "Done", "lc.s.new": "State {n}",
      "lc.lang.note": "Labels entered in {l} (the interface language)", "ad.s.lifecycles": "Lifecycles", "ad.sub.lifecycles": "Object lifecycles (states, promote / demote transitions, checks) and their assignment to object types. An assigned lifecycle replaces the type's status.",
      "lc.openEditor": "Open the editor", "lc.editAssign": "Edit the assignments", "lc.c.trans": "Transitions", "lc.c.types": "Object types",
    },
    de: {
      "lc.title": "Lebenszyklen", "lc.tip": "Lebenszyklen der Objekte: Status, Übergänge (hochstufen / zurückstufen), Zuordnung zu Objekttypen",
      "lc.help": "Ein Lebenszyklus ist eine Folge von Zuständen und den zwischen ihnen erlaubten Übergängen. Einem Objekttyp zugeordnet, ersetzt er dessen Status: Der Zustand ändert sich nur durch Hochstufen / Zurückstufen, mit den Prüfungen des Übergangs.",
      "lc.list": "Lebenszyklen", "lc.new": "+ Neu", "lc.dup": "Duplizieren", "lc.del": "Löschen", "lc.save": "Speichern", "lc.close": "Schließen",
      "lc.name": "Name", "lc.desc": "Beschreibung", "lc.states": "Zustände", "lc.trans": "Übergänge", "lc.assign": "Zuordnung zu Objekttypen",
      "lc.diagram": "Diagramm", "lc.addState": "+ Zustand", "lc.addTrans": "+ Übergang", "lc.autoTrans": "Standardübergänge",
      "lc.autoTrans.tip": "Fügt zwischen aufeinanderfolgenden Zuständen ein Hochstufen zum nächsten und ein Zurückstufen zum vorherigen hinzu",
      "lc.label": "Bezeichnung", "lc.cat": "Kategorie", "lc.color": "Farbe", "lc.initial": "Anfang", "lc.final": "Ende", "lc.locked": "Gesperrt",
      "lc.locked.tip": "Objekt in diesem Zustand schreibgeschützt (es kann noch verschoben werden; zum Ändern zurückstufen)",
      "lc.from": "Von", "lc.to": "Nach", "lc.kind": "Richtung", "lc.promote": "Hochstufen", "lc.demote": "Zurückstufen", "lc.comment": "Kommentar erforderlich",
      "lc.conds": "Prüfungen", "lc.noconds": "Keine", "lc.type": "Objekttyp", "lc.cycle": "Lebenszyklus", "lc.own": "— Eigener Status (kein Zyklus) —",
      "lc.assign.ask": "„{lc}“ auf {type} anwenden? Ihr Status folgt dann diesem Lebenszyklus (der Zustand jedes Objekts wird aus seinem aktuellen Status abgeleitet).",
      "lc.unassign.ask": "Lebenszyklus von {type} entfernen? Sie erhalten ihren eigenen Status zurück.",
      "lc.assigned": "Zuordnung gespeichert.", "lc.saved": "Lebenszyklus gespeichert.", "lc.deleted": "Lebenszyklus gelöscht.",
      "lc.del.ask": "Lebenszyklus „{n}“ löschen?", "lc.dirty": "Nicht gespeicherte Änderungen: verwerfen?",
      "lc.cat.new": "Neu", "lc.cat.in_progress": "In Arbeit", "lc.cat.review": "In Prüfung", "lc.cat.done": "Erledigt", "lc.cat.cancelled": "Abgebrochen",
      "lc.cat.tip": "Die Kategorie steuert den ursprünglichen Status des Typs (z. B. ein Projekt „Erledigt“ ist Geliefert, eine Aufgabe Erledigt)",
      "lc.usedBy": "Verwendet von", "lc.unused": "nicht zugeordnet", "lc.state": "Zustand", "lc.history": "Verlauf", "lc.noHistory": "Keine Zustandsänderung.",
      "lc.noTrans": "Kein Übergang aus diesem Zustand.", "lc.blocked": "Gesperrt: {why}", "lc.commentPh": "Kommentar (Grund, Entscheidung…)",
      "lc.confirm": "{verb} „{obj}“: {from} → {to}", "lc.apply": "Anwenden", "lc.cancel": "Abbrechen", "lc.done": "„{obj}“: {to}.",
      "lc.lockedObj": "Gesperrt im Zustand „{s}“: zum Ändern zurückstufen.", "lc.newName": "Neuer Lebenszyklus",
      "lc.rmState": "Diesen Zustand entfernen", "lc.rmTrans": "Diesen Übergang entfernen", "lc.up": "Nach oben", "lc.down": "Nach unten",
      "lc.by": "von {who}", "lc.menu": "Zustand ändern (hochstufen / zurückstufen)", "lc.objects": "Objekte",
      "lc.id": "ID", "lc.sid.tip": "Kennung des Zustands (Buchstaben, Ziffern, _ . -). Bei Änderung folgen die Objekte in diesem Zustand und ihr Verlauf.",
      "lc.tid.tip": "Kennung des Übergangs (Buchstaben, Ziffern, _ . -). Leer: t_<von>__<nach>, folgt den Zustands-IDs.",
      "lc.editLang": "Sprache der Bezeichnungen", "lc.editLang.tip": "Bezeichnungen von Zuständen und Übergängen werden in dieser Sprache eingegeben; eine Sprache ohne Bezeichnung zeigt die Standardbezeichnung.",
      "lc.langs": "Sprachen", "lc.langs.tip": "Ausgefüllte Sprachen: {l}", "lc.default": "Standard: {l}",
      "lc.layout": "Automatisches Layout", "lc.layout.tip": "Ordnet die Zustände wieder in einer Reihe an und begradigt die Beziehungen",
      "lc.diag.tip": "Zustand ziehen zum Verschieben, Griff einer Beziehung ziehen zum Biegen. Doppelklick auf einen Griff: Standardform.",
      "lc.badId": "Ungültige ID „{id}“: Buchstaben, Ziffern, _ . - (höchstens 40 Zeichen, beginnt mit Buchstabe oder Ziffer).",
      "lc.dupId": "ID „{id}“ doppelt verwendet.", "lc.s.draft": "Entwurf", "lc.s.wip": "In Arbeit", "lc.s.done": "Erledigt", "lc.s.new": "Zustand {n}",
      "lc.lang.note": "Bezeichnungen in {l} (Sprache der Oberfläche)", "ad.s.lifecycles": "Lebenszyklen", "ad.sub.lifecycles": "Lebenszyklen der Objekte (Zustände, Übergänge hochstufen / zurückstufen, Prüfungen) und ihre Zuordnung zu Objekttypen. Ein zugeordneter Zyklus ersetzt den Status des Typs.",
      "lc.openEditor": "Editor öffnen", "lc.editAssign": "Zuordnungen bearbeiten", "lc.c.trans": "Übergänge", "lc.c.types": "Objekttypen",
    },
    es: {
      "lc.title": "Ciclos de vida", "lc.tip": "Ciclos de vida de los objetos: estados, transiciones (promover / degradar), asignación a tipos de objeto",
      "lc.help": "Un ciclo de vida es una serie de estados y las transiciones permitidas entre ellos. Asignado a un tipo de objeto, sustituye el estado de ese tipo: el estado solo cambia mediante Promover / Degradar, con los controles de la transición.",
      "lc.list": "Ciclos", "lc.new": "+ Nuevo", "lc.dup": "Duplicar", "lc.del": "Eliminar", "lc.save": "Guardar", "lc.close": "Cerrar",
      "lc.name": "Nombre", "lc.desc": "Descripción", "lc.states": "Estados", "lc.trans": "Transiciones", "lc.assign": "Asignación a tipos de objeto",
      "lc.diagram": "Diagrama", "lc.addState": "+ Estado", "lc.addTrans": "+ Transición", "lc.autoTrans": "Transiciones estándar",
      "lc.autoTrans.tip": "Añade, entre estados sucesivos, una promoción al siguiente y una degradación al anterior",
      "lc.label": "Etiqueta", "lc.cat": "Categoría", "lc.color": "Color", "lc.initial": "Inicial", "lc.final": "Final", "lc.locked": "Bloqueado",
      "lc.locked.tip": "Objeto de solo lectura en este estado (aún puede moverse; degradarlo para modificarlo)",
      "lc.from": "De", "lc.to": "A", "lc.kind": "Sentido", "lc.promote": "Promover", "lc.demote": "Degradar", "lc.comment": "Comentario obligatorio",
      "lc.conds": "Controles", "lc.noconds": "Ninguno", "lc.type": "Tipo de objeto", "lc.cycle": "Ciclo de vida", "lc.own": "— Estado propio (sin ciclo) —",
      "lc.assign.ask": "¿Aplicar «{lc}» a {type}? Su estado seguirá este ciclo de vida (el estado de cada objeto se deduce de su estado actual).",
      "lc.unassign.ask": "¿Quitar el ciclo de vida de {type}? Recuperan su estado propio.",
      "lc.assigned": "Asignación guardada.", "lc.saved": "Ciclo de vida guardado.", "lc.deleted": "Ciclo de vida eliminado.",
      "lc.del.ask": "¿Eliminar el ciclo de vida «{n}»?", "lc.dirty": "Cambios sin guardar: ¿descartarlos?",
      "lc.cat.new": "Nuevo", "lc.cat.in_progress": "En curso", "lc.cat.review": "En revisión", "lc.cat.done": "Terminado", "lc.cat.cancelled": "Cancelado",
      "lc.cat.tip": "La categoría determina el estado original del tipo (p. ej. un proyecto «Terminado» está Entregado, una tarea Terminada)",
      "lc.usedBy": "Usado por", "lc.unused": "sin asignar", "lc.state": "Estado", "lc.history": "Historial", "lc.noHistory": "Ningún cambio de estado.",
      "lc.noTrans": "Ninguna transición desde este estado.", "lc.blocked": "Bloqueado: {why}", "lc.commentPh": "Comentario (motivo, decisión…)",
      "lc.confirm": "{verb} «{obj}»: {from} → {to}", "lc.apply": "Aplicar", "lc.cancel": "Cancelar", "lc.done": "«{obj}»: {to}.",
      "lc.lockedObj": "Bloqueado en el estado «{s}»: degrádelo para modificarlo.", "lc.newName": "Nuevo ciclo de vida",
      "lc.rmState": "Quitar este estado", "lc.rmTrans": "Quitar esta transición", "lc.up": "Subir", "lc.down": "Bajar",
      "lc.by": "por {who}", "lc.menu": "Cambiar el estado (promover / degradar)", "lc.objects": "objetos",
      "lc.id": "ID", "lc.sid.tip": "Identificador del estado (letras, cifras, _ . -). Al cambiarlo, los objetos en este estado y su historial lo siguen.",
      "lc.tid.tip": "Identificador de la transición (letras, cifras, _ . -). Vacío: t_<de>__<a>, que sigue los ID de los estados.",
      "lc.editLang": "Idioma de las etiquetas", "lc.editLang.tip": "Las etiquetas de estados y transiciones se introducen en este idioma; un idioma sin etiqueta muestra la etiqueta por defecto.",
      "lc.langs": "Idiomas", "lc.langs.tip": "Idiomas completados: {l}", "lc.default": "Por defecto: {l}",
      "lc.layout": "Disposición automática", "lc.layout.tip": "Vuelve a colocar los estados en fila y endereza las relaciones",
      "lc.diag.tip": "Arrastre un estado para moverlo y el tirador de una relación para curvarla. Doble clic en un tirador: forma por defecto.",
      "lc.badId": "ID «{id}» no válido: letras, cifras, _ . - (40 caracteres como máximo, empieza por una letra o una cifra).",
      "lc.dupId": "ID «{id}» usado dos veces.", "lc.s.draft": "Borrador", "lc.s.wip": "En curso", "lc.s.done": "Terminado", "lc.s.new": "Estado {n}",
      "lc.lang.note": "Etiquetas en {l} (idioma de la interfaz)", "ad.s.lifecycles": "Ciclos de vida", "ad.sub.lifecycles": "Ciclos de vida de los objetos (estados, transiciones promover / degradar, controles) y su asignación a tipos de objeto. Un ciclo asignado sustituye el estado del tipo.",
      "lc.openEditor": "Abrir el editor", "lc.editAssign": "Modificar las asignaciones", "lc.c.trans": "Transiciones", "lc.c.types": "Tipos de objeto",
    },
    it: {
      "lc.title": "Cicli di vita", "lc.tip": "Cicli di vita degli oggetti: stati, transizioni (promuovi / retrocedi), assegnazione ai tipi di oggetto",
      "lc.help": "Un ciclo di vita è una serie di stati e delle transizioni consentite tra loro. Assegnato a un tipo di oggetto, ne sostituisce lo stato: lo stato cambia solo con Promuovi / Retrocedi, con i controlli della transizione.",
      "lc.list": "Cicli", "lc.new": "+ Nuovo", "lc.dup": "Duplica", "lc.del": "Elimina", "lc.save": "Salva", "lc.close": "Chiudi",
      "lc.name": "Nome", "lc.desc": "Descrizione", "lc.states": "Stati", "lc.trans": "Transizioni", "lc.assign": "Assegnazione ai tipi di oggetto",
      "lc.diagram": "Diagramma", "lc.addState": "+ Stato", "lc.addTrans": "+ Transizione", "lc.autoTrans": "Transizioni standard",
      "lc.autoTrans.tip": "Aggiunge, tra stati successivi, una promozione al successivo e una retrocessione al precedente",
      "lc.label": "Etichetta", "lc.cat": "Categoria", "lc.color": "Colore", "lc.initial": "Iniziale", "lc.final": "Finale", "lc.locked": "Bloccato",
      "lc.locked.tip": "Oggetto in sola lettura in questo stato (può ancora essere spostato; retrocederlo per modificarlo)",
      "lc.from": "Da", "lc.to": "A", "lc.kind": "Direzione", "lc.promote": "Promuovi", "lc.demote": "Retrocedi", "lc.comment": "Commento obbligatorio",
      "lc.conds": "Controlli", "lc.noconds": "Nessuno", "lc.type": "Tipo di oggetto", "lc.cycle": "Ciclo di vita", "lc.own": "— Stato proprio (nessun ciclo) —",
      "lc.assign.ask": "Applicare «{lc}» a {type}? Il loro stato seguirà questo ciclo di vita (lo stato di ogni oggetto è dedotto dal suo stato attuale).",
      "lc.unassign.ask": "Rimuovere il ciclo di vita di {type}? Ritrovano il loro stato proprio.",
      "lc.assigned": "Assegnazione salvata.", "lc.saved": "Ciclo di vita salvato.", "lc.deleted": "Ciclo di vita eliminato.",
      "lc.del.ask": "Eliminare il ciclo di vita «{n}»?", "lc.dirty": "Modifiche non salvate: annullarle?",
      "lc.cat.new": "Nuovo", "lc.cat.in_progress": "In corso", "lc.cat.review": "In revisione", "lc.cat.done": "Completato", "lc.cat.cancelled": "Annullato",
      "lc.cat.tip": "La categoria determina lo stato originale del tipo (es. un progetto «Completato» è Consegnato, un'attività Completata)",
      "lc.usedBy": "Usato da", "lc.unused": "non assegnato", "lc.state": "Stato", "lc.history": "Cronologia", "lc.noHistory": "Nessun cambio di stato.",
      "lc.noTrans": "Nessuna transizione da questo stato.", "lc.blocked": "Bloccato: {why}", "lc.commentPh": "Commento (motivo, decisione…)",
      "lc.confirm": "{verb} «{obj}»: {from} → {to}", "lc.apply": "Applica", "lc.cancel": "Annulla", "lc.done": "«{obj}»: {to}.",
      "lc.lockedObj": "Bloccato nello stato «{s}»: retrocedere per modificare.", "lc.newName": "Nuovo ciclo di vita",
      "lc.rmState": "Rimuovi questo stato", "lc.rmTrans": "Rimuovi questa transizione", "lc.up": "Su", "lc.down": "Giù",
      "lc.by": "da {who}", "lc.menu": "Cambia lo stato (promuovi / retrocedi)", "lc.objects": "oggetti",
      "lc.id": "ID", "lc.sid.tip": "Identificativo dello stato (lettere, cifre, _ . -). Se cambiato, gli oggetti in questo stato e la loro cronologia lo seguono.",
      "lc.tid.tip": "Identificativo della transizione (lettere, cifre, _ . -). Vuoto: t_<da>__<a>, che segue gli ID degli stati.",
      "lc.editLang": "Lingua delle etichette", "lc.editLang.tip": "Le etichette di stati e transizioni si inseriscono in questa lingua; una lingua senza etichetta mostra l'etichetta predefinita.",
      "lc.langs": "Lingue", "lc.langs.tip": "Lingue compilate: {l}", "lc.default": "Predefinita: {l}",
      "lc.layout": "Disposizione automatica", "lc.layout.tip": "Rimette gli stati in fila e raddrizza le relazioni",
      "lc.diag.tip": "Trascina uno stato per spostarlo, la maniglia di una relazione per curvarla. Doppio clic su una maniglia: forma predefinita.",
      "lc.badId": "ID «{id}» non valido: lettere, cifre, _ . - (al massimo 40 caratteri, inizia con una lettera o una cifra).",
      "lc.dupId": "ID «{id}» usato due volte.", "lc.s.draft": "Bozza", "lc.s.wip": "In corso", "lc.s.done": "Completato", "lc.s.new": "Stato {n}",
      "lc.lang.note": "Etichette in {l} (lingua dell'interfaccia)", "ad.s.lifecycles": "Cicli di vita", "ad.sub.lifecycles": "Cicli di vita degli oggetti (stati, transizioni promuovi / retrocedi, controlli) e loro assegnazione ai tipi di oggetto. Un ciclo assegnato sostituisce lo stato del tipo.",
      "lc.openEditor": "Apri l'editor", "lc.editAssign": "Modifica le assegnazioni", "lc.c.trans": "Transizioni", "lc.c.types": "Tipi di oggetto",
    },
    ja: {
      "lc.title": "ライフサイクル", "lc.tip": "オブジェクトのライフサイクル：ステータス、遷移（昇格／降格）、オブジェクト種別への割り当て",
      "lc.help": "ライフサイクルは状態の並びと、その間で許可される遷移です。オブジェクト種別に割り当てると、その種別のステータスを置き換えます。状態は遷移のチェックを経た昇格／降格によってのみ変わります。",
      "lc.list": "ライフサイクル", "lc.new": "+ 新規", "lc.dup": "複製", "lc.del": "削除", "lc.save": "保存", "lc.close": "閉じる",
      "lc.name": "名前", "lc.desc": "説明", "lc.states": "状態", "lc.trans": "遷移", "lc.assign": "オブジェクト種別への割り当て",
      "lc.diagram": "ダイアグラム", "lc.addState": "+ 状態", "lc.addTrans": "+ 遷移", "lc.autoTrans": "標準遷移",
      "lc.autoTrans.tip": "連続する状態の間に、次への昇格と前への降格を追加します",
      "lc.label": "ラベル", "lc.cat": "カテゴリ", "lc.color": "色", "lc.initial": "初期", "lc.final": "最終", "lc.locked": "ロック",
      "lc.locked.tip": "この状態ではオブジェクトは読み取り専用（移動は可能。変更するには降格）",
      "lc.from": "元", "lc.to": "先", "lc.kind": "方向", "lc.promote": "昇格", "lc.demote": "降格", "lc.comment": "コメント必須",
      "lc.conds": "チェック", "lc.noconds": "なし", "lc.type": "オブジェクト種別", "lc.cycle": "ライフサイクル", "lc.own": "— 独自ステータス（サイクルなし）—",
      "lc.assign.ask": "「{lc}」を{type}に適用しますか？ステータスはこのライフサイクルに従います（各オブジェクトの状態は現在のステータスから決まります）。",
      "lc.unassign.ask": "{type}のライフサイクルを解除しますか？独自のステータスに戻ります。",
      "lc.assigned": "割り当てを保存しました。", "lc.saved": "ライフサイクルを保存しました。", "lc.deleted": "ライフサイクルを削除しました。",
      "lc.del.ask": "ライフサイクル「{n}」を削除しますか？", "lc.dirty": "未保存の変更があります。破棄しますか？",
      "lc.cat.new": "新規", "lc.cat.in_progress": "進行中", "lc.cat.review": "レビュー中", "lc.cat.done": "完了", "lc.cat.cancelled": "キャンセル",
      "lc.cat.tip": "カテゴリは種別の元のステータスを決めます（例：「完了」のプロジェクトは納品済み、タスクは完了）",
      "lc.usedBy": "使用先", "lc.unused": "未割り当て", "lc.state": "状態", "lc.history": "履歴", "lc.noHistory": "状態の変更はありません。",
      "lc.noTrans": "この状態からの遷移はありません。", "lc.blocked": "ブロック：{why}", "lc.commentPh": "コメント（理由、決定…）",
      "lc.confirm": "{verb}「{obj}」：{from} → {to}", "lc.apply": "適用", "lc.cancel": "キャンセル", "lc.done": "「{obj}」：{to}。",
      "lc.lockedObj": "状態「{s}」でロックされています。変更するには降格してください。", "lc.newName": "新しいライフサイクル",
      "lc.rmState": "この状態を削除", "lc.rmTrans": "この遷移を削除", "lc.up": "上へ", "lc.down": "下へ",
      "lc.by": "{who} による", "lc.menu": "状態を変更（昇格／降格）", "lc.objects": "オブジェクト",
      "lc.id": "ID", "lc.sid.tip": "状態の識別子（英数字、_ . -）。変更すると、この状態のオブジェクトとその履歴も追従します。",
      "lc.tid.tip": "遷移の識別子（英数字、_ . -）。空欄：t_<元>__<先>（状態の ID に追従）。",
      "lc.editLang": "ラベルの言語", "lc.editLang.tip": "状態と遷移のラベルはこの言語で入力します。ラベルのない言語では既定のラベルを表示します。",
      "lc.langs": "言語", "lc.langs.tip": "入力済みの言語：{l}", "lc.default": "既定：{l}",
      "lc.layout": "自動レイアウト", "lc.layout.tip": "状態を一列に並べ直し、関係線をまっすぐにします",
      "lc.diag.tip": "状態をドラッグして移動、関係線のハンドルをドラッグして曲げます。ハンドルをダブルクリック：既定の形。",
      "lc.badId": "無効な ID「{id}」：英数字、_ . -（最大 40 文字、英数字で始まる）。",
      "lc.dupId": "ID「{id}」が重複しています。", "lc.s.draft": "下書き", "lc.s.wip": "進行中", "lc.s.done": "完了", "lc.s.new": "状態 {n}",
      "lc.lang.note": "ラベルは {l}（インターフェースの言語）で入力", "ad.s.lifecycles": "ライフサイクル", "ad.sub.lifecycles": "オブジェクトのライフサイクル（状態、昇格／降格の遷移、チェック）とオブジェクト種別への割り当て。割り当てたサイクルは種別のステータスを置き換えます。",
      "lc.openEditor": "エディターを開く", "lc.editAssign": "割り当てを編集", "lc.c.trans": "遷移", "lc.c.types": "オブジェクト種別",
    },
    zh: {
      "lc.title": "生命周期", "lc.tip": "对象生命周期：状态、转换（升级／降级）、分配给对象类型",
      "lc.help": "生命周期是一系列状态及其间允许的转换。分配给某对象类型后，它将取代该类型的状态：状态只能通过升级／降级改变，并执行转换的检查。",
      "lc.list": "生命周期", "lc.new": "+ 新建", "lc.dup": "复制", "lc.del": "删除", "lc.save": "保存", "lc.close": "关闭",
      "lc.name": "名称", "lc.desc": "描述", "lc.states": "状态", "lc.trans": "转换", "lc.assign": "分配给对象类型",
      "lc.diagram": "图示", "lc.addState": "+ 状态", "lc.addTrans": "+ 转换", "lc.autoTrans": "标准转换",
      "lc.autoTrans.tip": "在相邻状态之间添加到下一个状态的升级和到上一个状态的降级",
      "lc.label": "标签", "lc.cat": "类别", "lc.color": "颜色", "lc.initial": "初始", "lc.final": "最终", "lc.locked": "锁定",
      "lc.locked.tip": "此状态下对象为只读（仍可移动；降级后方可修改）",
      "lc.from": "从", "lc.to": "到", "lc.kind": "方向", "lc.promote": "升级", "lc.demote": "降级", "lc.comment": "必须填写备注",
      "lc.conds": "检查", "lc.noconds": "无", "lc.type": "对象类型", "lc.cycle": "生命周期", "lc.own": "— 自有状态（无生命周期）—",
      "lc.assign.ask": "将“{lc}”应用于{type}？其状态将遵循此生命周期（每个对象的状态由其当前状态推导）。",
      "lc.unassign.ask": "移除{type}的生命周期？它们将恢复自有状态。",
      "lc.assigned": "分配已保存。", "lc.saved": "生命周期已保存。", "lc.deleted": "生命周期已删除。",
      "lc.del.ask": "删除生命周期“{n}”？", "lc.dirty": "有未保存的修改：放弃吗？",
      "lc.cat.new": "新建", "lc.cat.in_progress": "进行中", "lc.cat.review": "审核中", "lc.cat.done": "完成", "lc.cat.cancelled": "已取消",
      "lc.cat.tip": "类别决定该类型的原始状态（例如“完成”的项目为已交付，任务为已完成）",
      "lc.usedBy": "使用者", "lc.unused": "未分配", "lc.state": "状态", "lc.history": "历史", "lc.noHistory": "无状态变更。",
      "lc.noTrans": "此状态没有可用转换。", "lc.blocked": "已阻止：{why}", "lc.commentPh": "备注（原因、决定…）",
      "lc.confirm": "{verb}“{obj}”：{from} → {to}", "lc.apply": "应用", "lc.cancel": "取消", "lc.done": "“{obj}”：{to}。",
      "lc.lockedObj": "已锁定在状态“{s}”：降级后方可修改。", "lc.newName": "新生命周期",
      "lc.rmState": "移除此状态", "lc.rmTrans": "移除此转换", "lc.up": "上移", "lc.down": "下移",
      "lc.by": "由 {who}", "lc.menu": "更改状态（升级／降级）", "lc.objects": "对象",
      "lc.id": "ID", "lc.sid.tip": "状态标识（字母、数字、_ . -）。修改后，处于此状态的对象及其历史随之更新。",
      "lc.tid.tip": "转换标识（字母、数字、_ . -）。留空：t_<从>__<到>，随状态 ID 更新。",
      "lc.editLang": "标签语言", "lc.editLang.tip": "状态和转换的标签以此语言输入；没有标签的语言显示默认标签。",
      "lc.langs": "语言", "lc.langs.tip": "已填写的语言：{l}", "lc.default": "默认：{l}",
      "lc.layout": "自动布局", "lc.layout.tip": "将状态重新排成一行并拉直关系线",
      "lc.diag.tip": "拖动状态可移动，拖动关系线的控制点可弯曲。双击控制点：恢复默认形状。",
      "lc.badId": "无效的 ID“{id}”：字母、数字、_ . -（最多 40 个字符，以字母或数字开头）。",
      "lc.dupId": "ID“{id}”重复使用。", "lc.s.draft": "草稿", "lc.s.wip": "进行中", "lc.s.done": "完成", "lc.s.new": "状态 {n}",
      "lc.lang.note": "标签以{l}输入（界面语言）", "ad.s.lifecycles": "生命周期", "ad.sub.lifecycles": "对象生命周期（状态、升级／降级转换、检查）及其对象类型分配。已分配的生命周期取代该类型的状态。",
      "lc.openEditor": "打开编辑器", "lc.editAssign": "编辑分配", "lc.c.trans": "转换", "lc.c.types": "对象类型",
    },
  };
  // a lifecycle assigned to object types from its own page (user request 2026-11-13: "associate a lifecycle with
  // each business object, from the list of lifecycles")
  const TXT2 = {
    fr: { "lc.cmtOpt": "Commentaire (facultatif)", "lc.grp.twin": "Objets métier du jumeau numérique (règles de tag)", "lc.apply": "Appliquer ce cycle aux objets", "lc.apply.help": "Cochez les types d'objets qui suivent ce cycle de vie. Un type ne suit qu'un cycle : le cocher ici le retire de son cycle actuel.",
      "lc.apply.save": "Enregistrez d'abord le cycle de vie pour l'affecter.", "lc.apply.other": "actuellement : {lc}", "lc.apply.none": "statut propre",
      "lc.grp.business": "Objets métier", "lc.grp.manage": "Gestion de projet", "lc.grp.all": "Annotations" },
    en: { "lc.cmtOpt": "Comment (optional)", "lc.grp.twin": "Digital twin business objects (tag rules)", "lc.apply": "Apply this lifecycle to objects", "lc.apply.help": "Tick the object types that follow this lifecycle. A type follows one lifecycle only: ticking it here takes it from its current lifecycle.",
      "lc.apply.save": "Save the lifecycle first to assign it.", "lc.apply.other": "currently: {lc}", "lc.apply.none": "own status",
      "lc.grp.business": "Business objects", "lc.grp.manage": "Project management", "lc.grp.all": "Annotations" },
    de: { "lc.cmtOpt": "Kommentar (optional)", "lc.grp.twin": "Fachobjekte des digitalen Zwillings (Tag-Regeln)", "lc.apply": "Diesen Lebenszyklus auf Objekte anwenden", "lc.apply.help": "Kreuzen Sie die Objekttypen an, die diesem Lebenszyklus folgen. Ein Typ folgt nur einem Lebenszyklus: Hier angekreuzt, verlässt er seinen aktuellen.",
      "lc.apply.save": "Speichern Sie den Lebenszyklus zuerst, um ihn zuzuordnen.", "lc.apply.other": "derzeit: {lc}", "lc.apply.none": "eigener Status",
      "lc.grp.business": "Fachobjekte", "lc.grp.manage": "Projektmanagement", "lc.grp.all": "Anmerkungen" },
    es: { "lc.cmtOpt": "Comentario (opcional)", "lc.grp.twin": "Objetos de negocio del gemelo digital (reglas de tag)", "lc.apply": "Aplicar este ciclo a los objetos", "lc.apply.help": "Marque los tipos de objeto que siguen este ciclo de vida. Un tipo sigue un solo ciclo: marcarlo aquí lo quita de su ciclo actual.",
      "lc.apply.save": "Guarde primero el ciclo de vida para asignarlo.", "lc.apply.other": "actualmente: {lc}", "lc.apply.none": "estado propio",
      "lc.grp.business": "Objetos de negocio", "lc.grp.manage": "Gestión de proyecto", "lc.grp.all": "Anotaciones" },
    it: { "lc.cmtOpt": "Commento (facoltativo)", "lc.grp.twin": "Oggetti di business del gemello digitale (regole di tag)", "lc.apply": "Applica questo ciclo agli oggetti", "lc.apply.help": "Spunta i tipi di oggetto che seguono questo ciclo di vita. Un tipo segue un solo ciclo: spuntarlo qui lo toglie dal ciclo attuale.",
      "lc.apply.save": "Salva prima il ciclo di vita per assegnarlo.", "lc.apply.other": "attualmente: {lc}", "lc.apply.none": "stato proprio",
      "lc.grp.business": "Oggetti di business", "lc.grp.manage": "Gestione di progetto", "lc.grp.all": "Annotazioni" },
    ja: { "lc.cmtOpt": "コメント（任意）", "lc.grp.twin": "デジタルツインの業務オブジェクト（タグルール）", "lc.apply": "このライフサイクルをオブジェクトに適用", "lc.apply.help": "このライフサイクルに従うオブジェクト種別にチェックを入れます。種別は 1 つのライフサイクルにのみ従います。ここでチェックすると現在のライフサイクルから外れます。",
      "lc.apply.save": "割り当てる前にライフサイクルを保存してください。", "lc.apply.other": "現在：{lc}", "lc.apply.none": "独自のステータス",
      "lc.grp.business": "業務オブジェクト", "lc.grp.manage": "プロジェクト管理", "lc.grp.all": "注釈" },
    zh: { "lc.cmtOpt": "备注（可选）", "lc.grp.twin": "数字孪生业务对象（标签规则）", "lc.apply": "将此生命周期应用于对象", "lc.apply.help": "勾选遵循此生命周期的对象类型。每种类型只遵循一个生命周期：在此勾选会将其从当前生命周期移出。",
      "lc.apply.save": "请先保存生命周期再进行分配。", "lc.apply.other": "当前：{lc}", "lc.apply.none": "自有状态",
      "lc.grp.business": "业务对象", "lc.grp.manage": "项目管理", "lc.grp.all": "注释" },
  };
  for (const [l, keys] of Object.entries(TXT2)) Object.assign(TXT[l], keys);
  if (typeof I18N !== "undefined") for (const [l, keys] of Object.entries(TXT)) if (I18N[l]) Object.assign(I18N[l], keys);
  // a text in every language (labels of the states a new lifecycle starts with)
  const allLangs = (k, p) => Object.fromEntries(LANGS.map((lg) => [lg, String((TXT[lg] || TXT.en)[k] || "").replace(/\{(\w+)\}/g, (_, n) => (p && p[n] != null ? p[n] : ""))]));
  const CATS = ["new", "in_progress", "review", "done", "cancelled"];

  async function api(method, url, body) {
    const res = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    let r = {};
    try { r = await res.json(); } catch (e) { r = { ok: false }; }
    if (!r.ok) throw new Error((r.errors && r.errors[0] && r.errors[0].message) || `HTTP ${res.status}`);
    return r;
  }
  const me = () => { try { return (typeof window.electraIdentity === "function" && window.electraIdentity()) || {}; } catch (e) { return {}; } };
  let OV = null;  // overview cache: lifecycles, assignments, types, conditions
  async function overview(force) {
    if (!OV || force) OV = await api("GET", "/lifecycles");
    return OV;
  }
  const assigned = (type) => !!(OV && OV.assignments && OV.assignments[type]);
  const typeLabel = (k) => { const x = OV && OV.types.find((t) => t.key === k); return x ? langOf(x) : k; };
  const condLabel = (k) => { const x = OV && OV.conditions.find((c) => c.key === k); return x ? langOf(x) : k; };
  const checkLabel = (c) => pickL(c.labels, ui() === "fr" ? c.label : c.label_en || c.label);

  // ---- the chip ----------------------------------------------------------------------------------
  function chip(st, extra) {
    if (!st) return "";
    const lb = pick(st);
    return `<span class="lcx-chip${st.locked ? " locked" : ""}" style="--lc:${h(st.color || "#64748b")}" title="${h((st.lifecycle ? pickL(st.lifecycle_names, st.lifecycle) + " — " : "") + lb + (st.key ? ` [${st.key}]` : ""))}">`
      + `<i></i>${h(lb)}${st.locked ? ' <svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3.5" y="7" width="9" height="6.5" rx="1.2"/><path d="M5.5 7V5a2.5 2.5 0 0 1 5 0v2"/></svg>' : ""}${extra || ""}</span>`;
  }
  async function states(refs) {
    if (!refs.length) return {};
    try { return (await api("POST", "/lifecycles/states", { refs })).states || {}; } catch (e) { return {}; }
  }

  // ---- transition (with its comment dialog) -------------------------------------------------------
  function modal(html, cls) {
    const bd = document.createElement("div");
    bd.className = "lcx-bd";
    bd.innerHTML = `<div class="lcx-modal ${cls || ""}" role="dialog">${html}</div>`;
    document.body.appendChild(bd);
    const close = () => { bd.remove(); if (bd.onClosed) bd.onClosed(); };
    bd.addEventListener("pointerdown", (e) => { if (e.target === bd && !bd.dataset.sticky) close(); });
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); if (!bd.onEsc || bd.onEsc() !== false) close(); } });
    // the dialog moves by its title bar (.lcx-drag), kept inside the window
    const box = bd.firstElementChild, off = { x: 0, y: 0 };
    bd.addEventListener("pointerdown", (e) => {
      const bar = e.target.closest(".lcx-drag");
      if (!bar || e.button !== 0 || e.target.closest("button, input, select, textarea, a")) return;
      e.preventDefault();
      const x0 = e.clientX - off.x, y0 = e.clientY - off.y, r = box.getBoundingClientRect(), bx = r.left - off.x, by = r.top - off.y;
      const mv = (ev) => {
        off.x = Math.max(-bx + 8 - r.width + 120, Math.min(window.innerWidth - bx - 120, ev.clientX - x0));
        off.y = Math.max(-by + 4, Math.min(window.innerHeight - by - 40, ev.clientY - y0));
        box.style.transform = `translate(${off.x}px, ${off.y}px)`;
      };
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); bd.classList.remove("moving"); };
      bd.classList.add("moving");
      window.addEventListener("pointermove", mv);
      window.addEventListener("pointerup", up);
    });
    return { bd, close, q: (s) => bd.querySelector(s) };
  }
  const trLabel = (t) => pickL(t.labels, t.label);
  const toLabel = (t) => pickL(t.to_labels, t.to_label);
  // no comment required and no check blocking: the transition is done at once, no dialog (user 2026-11-13);
  // otherwise -- or if the server refuses it -- the dialog (comment, checks, error)
  async function transitionDialog(obj, t) {
    if (!t.comment_required && t.allowed !== false && !(t.checks || []).some((c) => !c.ok)) {
      try {
        const r = await api("POST", `/lifecycles/objects/${encodeURIComponent(obj.ref)}/transition`, { transition: t.id, comment: "", actor: me() });
        document.dispatchEvent(new CustomEvent("electra:lifecycle", { detail: { ref: obj.ref, state: r.object.state } }));
        if (typeof window.electraToast === "function") window.electraToast(tr("lc.done", { obj: obj.label, to: pick(r.object.state) }));
        return r.object;
      } catch (x) {
        return transitionForm(obj, t, String(x.message || x));
      }
    }
    return transitionForm(obj, t, "");
  }
  function transitionForm(obj, t, err) {
    return new Promise((resolve) => {
      const verb = tr(t.kind === "promote" ? "lc.promote" : "lc.demote");
      const m = modal(`<form class="lcx-form">
          <h3 class="lcx-drag">${h(trLabel(t) || verb)}</h3>
          <p>${h(tr("lc.confirm", { verb, obj: obj.label, from: pick(obj.state), to: toLabel(t) }))}</p>
          ${t.checks.length ? `<ul class="lcx-checks">${t.checks.map((c) => `<li class="${c.ok ? "ok" : "ko"}">${c.ok ? "✓" : "✗"} ${h(checkLabel(c))}${c.detail ? ` — ${h(c.detail)}` : ""}</li>`).join("")}</ul>` : ""}
          <label class="lcx-field"><span>${h(t.comment_required ? tr("lc.comment") + " *" : tr("lc.cmtOpt"))}</span>
            <textarea rows="3" id="lcx-cm" placeholder="${h(tr("lc.commentPh"))}"${t.comment_required ? " required" : ""}></textarea></label>
          <p class="lcx-err" id="lcx-err">${h(err || "")}</p>
          <div class="lcx-actions"><button type="submit" class="primary">${h(verb)}</button><button type="button" class="lcx-btn" id="lcx-cancel">${h(tr("lc.cancel"))}</button></div></form>`);
      m.q("#lcx-cancel").onclick = () => { m.close(); resolve(null); };
      setTimeout(() => m.q("#lcx-cm").focus(), 0);
      m.q("form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          const r = await api("POST", `/lifecycles/objects/${encodeURIComponent(obj.ref)}/transition`,
            { transition: t.id, comment: m.q("#lcx-cm").value, actor: me() });
          m.close();
          document.dispatchEvent(new CustomEvent("electra:lifecycle", { detail: { ref: obj.ref, state: r.object.state } }));
          if (typeof window.electraToast === "function") window.electraToast(tr("lc.done", { obj: obj.label, to: pick(r.object.state) }));
          resolve(r.object);
        } catch (x) { m.q("#lcx-err").textContent = String(x.message || x); }
      };
    });
  }
  const blockedWhy = (t) => t.checks.filter((c) => !c.ok).map((c) => `${checkLabel(c)}${c.detail ? " (" + c.detail + ")" : ""}`).join(" ; ");
  function transButtons(obj) {
    if (!obj.transitions.length) return `<span class="lcx-dim">${h(tr("lc.noTrans"))}</span>`;
    return obj.transitions.map((t, i) => {
      const lb = trLabel(t), to = toLabel(t);
      const tip = t.allowed ? `${tr(t.kind === "promote" ? "lc.promote" : "lc.demote")} → ${to}` : tr("lc.blocked", { why: blockedWhy(t) });
      return `<button type="button" class="lcx-tr ${t.kind}${t.allowed ? "" : " blocked"}" data-lct="${i}" title="${h(tip)}" style="--lc:${h(t.to_color)}">`
        + `${t.kind === "promote" ? "▲" : "▼"} ${h(lb || to)}${lb ? ` <small>→ ${h(to)}</small>` : ""}</button>`;
    }).join("");
  }
  function fmtTs(ts) { try { return new Date(ts * 1000).toLocaleString(typeof currentLocale === "function" ? currentLocale() : undefined); } catch (e) { return ""; } }

  // ---- the widget: state + Promote / Demote + history ---------------------------------------------
  const MOUNTED = new Set();  // widgets on screen: redrawn on a language change
  async function mount(el, ref, opts) {
    opts = opts || {};
    if (!el) return null;
    let obj;
    try { obj = (await api("GET", `/lifecycles/objects/${encodeURIComponent(ref)}`)).object; } catch (e) { el.hidden = true; return null; }
    if (!obj.lifecycle_id) { el.hidden = true; el.innerHTML = ""; return obj; }
    el.hidden = false;
    el.classList.add("lcx-box");
    const draw = () => {
      el.innerHTML = `<div class="lcx-row"><span class="lcx-lbl">${h(tr("lc.state"))}</span>${chip(Object.assign({ lifecycle: obj.lifecycle, lifecycle_names: obj.lifecycle_names }, obj.state))}
          <span class="lcx-trs">${transButtons(obj)}</span>
          ${opts.compact ? "" : `<button type="button" class="lcx-link" data-lch>${h(tr("lc.history"))} (${obj.history.length})</button>`}</div>
        ${obj.state.locked && !opts.compact ? `<p class="lcx-lock">${h(tr("lc.lockedObj", { s: pick(obj.state) }))}</p>` : ""}
        <div class="lcx-hist" hidden>${obj.history.length ? `<ol>${obj.history.map((x) => `<li><b>${h(pickL(x.from_labels, x.from_label) || "—")} → ${h(pickL(x.to_labels, x.to_label))}</b>
          <small>${h(fmtTs(x.at))}${x.actor && x.actor.name ? " · " + h(tr("lc.by", { who: x.actor.name })) : ""}</small>${x.comment ? `<q>${h(x.comment)}</q>` : ""}</li>`).join("")}</ol>` : `<p class="lcx-dim">${h(tr("lc.noHistory"))}</p>`}</div>`;
      el.querySelectorAll("[data-lct]").forEach((b) => {
        b.onclick = async (e) => {
          e.stopPropagation();
          const t = obj.transitions[+b.dataset.lct];
          const r = await transitionDialog(obj, t);
          if (r) { obj = r; draw(); if (opts.onChange) opts.onChange(r); }
        };
      });
      const hb = el.querySelector("[data-lch]");
      if (hb) hb.onclick = () => { const x = el.querySelector(".lcx-hist"); x.hidden = !x.hidden; };
    };
    el._lcxDraw = draw;
    MOUNTED.add(el);
    draw();
    return obj;
  }
  // a menu next to a row (lists): the transitions of that object
  async function menu(anchor, ref, onDone) {
    document.querySelectorAll(".lcx-menu").forEach((x) => x.remove());
    let obj;
    try { obj = (await api("GET", `/lifecycles/objects/${encodeURIComponent(ref)}`)).object; } catch (e) { return; }
    if (!obj.lifecycle_id) return;
    const pop = document.createElement("div");
    pop.className = "lcx-menu";
    pop.innerHTML = `<div class="lcx-menu-h">${chip(Object.assign({ lifecycle: obj.lifecycle, lifecycle_names: obj.lifecycle_names }, obj.state))}</div>${transButtons(obj)}`;
    document.body.appendChild(pop);
    const r = anchor.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(window.innerWidth - pop.offsetWidth - 8, r.left)) + "px";
    pop.style.top = (r.bottom + 4 + pop.offsetHeight > window.innerHeight ? r.top - pop.offsetHeight - 4 : r.bottom + 4) + "px";
    const off = (e) => { if (!pop.contains(e.target)) { pop.remove(); document.removeEventListener("pointerdown", off, true); } };
    setTimeout(() => document.addEventListener("pointerdown", off, true), 0);
    pop.querySelectorAll("[data-lct]").forEach((b) => {
      b.onclick = async () => {
        pop.remove();
        const res = await transitionDialog(obj, obj.transitions[+b.dataset.lct]);
        if (res && onDone) onDone(res);
      };
    });
  }

  // ---- the editor --------------------------------------------------------------------------------
  const ID_RE = /^[A-Za-z0-9][A-Za-z0-9_.\-]{0,39}$/;
  const slug = (s) => (String(s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/[^\x00-\x7f]/g, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40)) || "state";
  const uid = () => "u" + Math.random().toString(36).slice(2, 10);
  const NW = 150, NH = 40, GAP = 46, ROW_Y = 70;  // diagram: box size, row layout
  let EDITOR = null;  // the open editor (redrawn on a language change)

  // opts: {lifecycle: id (the one to show), tab: "asg" (the assignments)}
  async function openEditor(opts) {
    opts = opts || {};
    if (EDITOR) { EDITOR.close(); if (EDITOR) return; }  // one editor at a time
    await overview(true);
    // labels are edited in the language of the interface (the title bar's menu)
    let cur = null, dirty = false, tab = opts.tab === "asg" ? "asg" : "def", editLang = ui(), sel = null;
    const m = modal("", "lcx-wide");
    m.bd.dataset.sticky = "1";
    const leave = () => !dirty || window.confirm(tr("lc.dirty"));
    m.bd.onEsc = () => { if (!leave()) return false; refresh(); return true; };
    m.bd.onClosed = () => { EDITOR = null; };

    // the lifecycle being edited: states get a stable _uid (transitions point to it), their ID (key) can change
    const load = (l) => {
      if (!l) return null;
      const c = JSON.parse(JSON.stringify(l)), byKey = {};
      c.names = c.names || {}; c.descriptions = c.descriptions || {};
      if (!Object.keys(c.names).length && c.name) c.names[editLang] = c.name;  // a lifecycle named in one language
      if (!Object.keys(c.descriptions).length && c.description) c.descriptions[editLang] = c.description;
      c.states.forEach((s) => { s._uid = uid(); s.orig = s.key; s.keyAuto = false; s.labels = s.labels || {}; byKey[s.key] = s._uid; });
      c.transitions.forEach((t) => {
        t.idAuto = !t.id || t.id === `t_${t.from}__${t.to}`;
        t.from = byKey[t.from]; t.to = byKey[t.to]; t.labels = t.labels || {};
      });
      return c;
    };
    const sOf = (u) => cur.states.find((s) => s._uid === u);
    const kOf = (u) => (sOf(u) || {}).key || "";
    const tid = (t) => (t.idAuto ? `t_${kOf(t.from)}__${kOf(t.to)}` : t.id);
    const uniqueKey = (base, self) => { let k = base, n = 2; while (cur.states.some((s) => s !== self && s.key === k)) k = `${base}_${n++}`.slice(0, 40); return k; };
    const lbl = (x) => (x.labels && x.labels[editLang]) || pick(x);  // shown in the editor (diagram, selects)

    function frame() {
      m.q(".lcx-modal").innerHTML = `<header class="lcx-titlebar lcx-drag"><strong>${h(tr("lc.title"))}</strong><span class="lcx-dim">${h(tr("lc.lang.note", { l: LANG_NAMES[editLang] }))}</span>
          <button type="button" class="lcx-x" id="lcx-close" title="${h(tr("lc.close"))}" aria-label="${h(tr("lc.close"))}">×</button></header><div class="lcx-ed">
        <aside class="lcx-side"><div class="lcx-side-h"><strong>${h(tr("lc.list"))}</strong><button type="button" class="lcx-btn small" id="lcx-new">${h(tr("lc.new"))}</button></div>
          <div id="lcx-list" class="lcx-list"></div>
          <button type="button" class="lcx-tab" id="lcx-tab-asg">${h(tr("lc.assign"))}</button></aside>
        <section class="lcx-main" id="lcx-main"></section></div>`;
      m.q("#lcx-close").onclick = () => { if (leave()) { m.close(); refresh(); } };
      m.q("#lcx-new").onclick = () => {
        if (!leave()) return;
        tab = "def";
        const st = (k, category, color, extra) => Object.assign({ _uid: uid(), key: "", keyAuto: true, labels: allLangs(k), category, color }, extra);
        cur = { id: null, name: tr("lc.newName"), names: allLangs("lc.newName"), description: "", descriptions: {}, used_by: [], transitions: [],
          states: [st("lc.s.draft", "new", "#64748b", { initial: true }), st("lc.s.wip", "in_progress", "#2563eb"), st("lc.s.done", "done", "#16a34a", { final: true })] };
        cur.states.forEach((s) => { s.label = s.labels.fr || s.labels.en; s.key = uniqueKey(slug(s.labels.en), s); });
        autoTrans();
        dirty = true; drawList(); drawMain();
      };
      m.q("#lcx-tab-asg").onclick = () => { if (!leave()) return; tab = "asg"; cur = null; dirty = false; drawList(); drawMain(); };
    }
    const drawList = () => {
      m.q("#lcx-list").innerHTML = OV.lifecycles.map((l) => `<button type="button" class="lcx-item${cur && cur.id === l.id && tab === "def" ? " on" : ""}" data-lid="${h(l.id)}">
          <strong>${h(pickL(l.names, l.name))}</strong><span class="lcx-mini">${l.states.map((s) => `<i style="background:${h(s.color)}" title="${h(pick(s))}"></i>`).join("")}</span>
          <small>${l.used_by.length ? h(l.used_by.map(typeLabel).join(", ")) : `<em>${h(tr("lc.unused"))}</em>`}</small></button>`).join("");
      m.q("#lcx-tab-asg").classList.toggle("on", tab === "asg");
      m.q("#lcx-list").querySelectorAll("[data-lid]").forEach((b) => {
        b.onclick = () => { if (!leave()) return; tab = "def"; select(OV.lifecycles.find((l) => l.id === b.dataset.lid)); };
      });
    };
    const select = (l) => { cur = load(l); sel = null; dirty = false; drawList(); drawMain(); };
    function autoTrans() {
      const us = cur.states.map((s) => s._uid), have = new Set(cur.transitions.map((t) => `${t.from}>${t.to}`));
      for (let i = 0; i < us.length - 1; i++) {
        if (cur.states[i].category === "cancelled" || cur.states[i + 1].category === "cancelled") continue;
        if (!have.has(`${us[i]}>${us[i + 1]}`)) cur.transitions.push({ from: us[i], to: us[i + 1], kind: "promote", idAuto: true, id: "", label: "", labels: {}, conditions: [], comment_required: false });
        if (!have.has(`${us[i + 1]}>${us[i]}`)) cur.transitions.push({ from: us[i + 1], to: us[i], kind: "demote", idAuto: true, id: "", label: "", labels: {}, conditions: [], comment_required: true });
      }
    }

    // ---- the diagram: boxes at x / y (a row by default), quadratic curves bent by {dx, dy} -------------
    const pos = (s, i) => (s.x != null && s.y != null ? { x: +s.x, y: +s.y } : { x: 20 + i * (NW + GAP), y: ROW_Y });
    const place = () => { const P = new Map(); cur.states.forEach((s, i) => P.set(s._uid, pos(s, i))); return P; };
    // where the line from a box's centre towards a point leaves the box
    const clip = (c, toward, gap) => {
      const dx = toward.x - c.x, dy = toward.y - c.y, L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L;
      const k = Math.min(ux ? (NW / 2 + gap) / Math.abs(ux) : Infinity, uy ? (NH / 2 + gap) / Math.abs(uy) : Infinity);
      return { x: c.x + ux * k, y: c.y + uy * k };
    };
    function edge(t, P) {
      const a = P.get(t.from), b = P.get(t.to);
      if (!a || !b) return null;
      const A = { x: a.x + NW / 2, y: a.y + NH / 2 }, B = { x: b.x + NW / 2, y: b.y + NH / 2 };
      const dx = B.x - A.x, dy = B.y - A.y, L = Math.hypot(dx, dy) || 1, M = { x: (A.x + B.x) / 2, y: (A.y + B.y) / 2 };
      const k = 26 + 0.12 * L;  // by default: bent to the left of its direction (a promote above, its demote below)
      const bend = t.bend || { dx: (dy / L) * k, dy: (-dx / L) * k };
      const H = { x: M.x + bend.dx / 2, y: M.y + bend.dy / 2 };  // the handle: the curve's middle
      const C0 = { x: M.x + bend.dx, y: M.y + bend.dy };
      const S = clip(A, C0, 2), E = clip(B, C0, 5);
      const C = { x: 2 * H.x - (S.x + E.x) / 2, y: 2 * H.y - (S.y + E.y) / 2 };  // the clipped curve passes the handle
      return { S, E, C, H, M };
    }
    let VB = null;  // the viewBox kept while dragging
    function bounds(P, E) {
      let x0 = 0, y0 = 0, x1 = 600, y1 = 190;
      for (const p of P.values()) { x1 = Math.max(x1, p.x + NW + 24); y1 = Math.max(y1, p.y + NH + 40); }
      for (const e of E) if (e) { x0 = Math.min(x0, e.H.x - 30); y0 = Math.min(y0, e.H.y - 24); x1 = Math.max(x1, e.H.x + 30); y1 = Math.max(y1, e.H.y + 24); }
      return { x: Math.floor(x0), y: Math.floor(y0), w: Math.ceil(x1 - x0), h: Math.ceil(y1 - y0) };
    }
    function diagram() {
      const P = place(), E = cur.transitions.map((t) => edge(t, P));
      const vb = VB || bounds(P, E);
      const arrows = cur.transitions.map((t, i) => {
        const e = E[i];
        if (!e) return "";
        const up = t.kind === "promote", col = up ? "#2563eb" : "#d97706", tl = (t.labels && t.labels[editLang]) || pick(t);
        const d = `M${e.S.x.toFixed(1)} ${e.S.y.toFixed(1)} Q ${e.C.x.toFixed(1)} ${e.C.y.toFixed(1)} ${e.E.x.toFixed(1)} ${e.E.y.toFixed(1)}`;
        const ttl = `${tid(t)} — ${tl ? tl + " : " : ""}${lbl(sOf(t.from))} → ${lbl(sOf(t.to))}`;
        return `<g class="lcx-edge${t.bend ? " bent" : ""}${sel === t ? " sel" : ""}" data-ti="${i}"><path class="lcx-hit" d="${d}"/><path d="${d}" fill="none" stroke="${col}" stroke-width="1.6" marker-end="url(#lcx-a-${up ? "p" : "d"})"${t.conditions.length || t.comment_required ? ' stroke-dasharray="5 3"' : ""}/>
          ${tl ? `<text class="lcx-elbl" x="${e.H.x.toFixed(1)}" y="${(e.H.y - 9).toFixed(1)}" text-anchor="middle">${h(tl.length > 22 ? tl.slice(0, 21) + "…" : tl)}</text>` : ""}
          <title>${h(ttl)}</title></g>`;
      }).join("");
      const handles = cur.transitions.map((t, i) => {  // above everything: always reachable
        const e = E[i];
        if (!e) return "";
        const tl = (t.labels && t.labels[editLang]) || pick(t);
        return `<circle class="lcx-hd${t.bend ? " bent" : ""}${sel === t ? " sel" : ""}" data-tix="${i}" cx="${e.H.x.toFixed(1)}" cy="${e.H.y.toFixed(1)}" r="5.5" fill="${t.kind === "promote" ? "#2563eb" : "#d97706"}"><title>${h(`${tid(t)} — ${tl ? tl + " : " : ""}${lbl(sOf(t.from))} → ${lbl(sOf(t.to))}`)}</title></circle>`;
      }).join("");
      const nodes = cur.states.map((s, i) => {
        const p = P.get(s._uid), name = lbl(s);
        return `<g class="lcx-node${sel === s ? " sel" : ""}" data-uid="${h(s._uid)}"><title>${h(`${s.key} — ${name}`)}</title><rect x="${p.x}" y="${p.y}" width="${NW}" height="${NH}" rx="9" fill="${h(s.color)}" fill-opacity=".14" stroke="${h(s.color)}" stroke-width="${s.initial ? 2.6 : 1.4}"/>
          ${s.final ? `<rect x="${p.x + 3}" y="${p.y + 3}" width="${NW - 6}" height="${NH - 6}" rx="7" fill="none" stroke="${h(s.color)}" stroke-width="1"/>` : ""}
          <text x="${p.x + NW / 2}" y="${p.y + NH / 2 + 4}" text-anchor="middle">${h(name.length > 18 ? name.slice(0, 17) + "…" : name)}${s.locked ? " 🔒" : ""}</text></g>`;
      }).join("");
      return `<svg class="lcx-svg" viewBox="${vb.x} ${vb.y} ${vb.w} ${vb.h}" width="${vb.w}" height="${vb.h}" role="img"><defs>
          <marker id="lcx-a-p" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#2563eb"/></marker>
          <marker id="lcx-a-d" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#d97706"/></marker></defs>${arrows}${nodes}${handles}</svg>`;
    }
    const paint = () => { const d = m.q(".lcx-diag"); if (d) d.innerHTML = diagram(); };
    // the selection: a state or a transition, shown in the diagram and in its table at the same time
    function setSel(x, fromDiagram) {
      sel = x || null;
      paint();
      const main = m.q("#lcx-main");
      main.querySelectorAll("tr.lcx-sel").forEach((r) => r.classList.remove("lcx-sel"));
      if (!sel) return;
      const row = sel._uid ? main.querySelector(`tr[data-uid="${sel._uid}"]`) : main.querySelector(`tr[data-ti="${cur.transitions.indexOf(sel)}"]`);
      if (!row) return;
      row.classList.add("lcx-sel");
      if (fromDiagram) {
        // the diagram stays on top of the editor: the row is brought below it (or up from the bottom)
        const dw = main.querySelector(".lcx-diagwrap"), r = row.getBoundingClientRect(), mr = main.getBoundingClientRect();
        const topLimit = (dw ? dw.getBoundingClientRect().bottom : mr.top) + 30;
        if (r.top < topLimit) main.scrollBy({ top: r.top - topLimit, behavior: "smooth" });
        else if (r.bottom > mr.bottom - 8) main.scrollBy({ top: r.bottom - mr.bottom + 16, behavior: "smooth" });
        const inp = row.querySelector('input[data-f="label"]');
        if (inp) { inp.focus({ preventScroll: true }); inp.select(); }
      }
    }
    // drag a box (moves it) or a handle (bends the relation); a click without moving goes to its row
    function wireDiagram(main) {
      const box = main.querySelector(".lcx-diag");
      const svgPt = (ev) => {
        const svg = m.q(".lcx-diag svg"), mx = svg.getScreenCTM().inverse();  // looked up again: a blur may redraw
        return { x: ev.clientX * mx.a + ev.clientY * mx.c + mx.e, y: ev.clientX * mx.b + ev.clientY * mx.d + mx.f };
      };
      box.onpointerdown = (e) => {
        if (e.button !== 0) return;
        const hd = e.target.closest("[data-tix]"), node = hd ? null : e.target.closest("[data-uid]");
        const line = hd || node ? null : e.target.closest(".lcx-edge[data-ti]");
        if (line) { e.preventDefault(); setSel(cur.transitions[+line.dataset.ti], true); return; }  // a click on a relation
        if (!hd && !node) return;
        e.preventDefault();
        if (document.activeElement && main.contains(document.activeElement)) document.activeElement.blur();  // its change first
        const P = place(), E = cur.transitions.map((t) => edge(t, P));
        VB = bounds(P, E);
        const p0 = svgPt(e);
        let moved = false, s = null, t = null, off = null;
        if (node) {
          cur.states.forEach((x, i) => { const p = P.get(x._uid); x.x = p.x; x.y = p.y; });  // the row layout becomes positions
          s = sOf(node.dataset.uid);
          off = { x: p0.x - s.x, y: p0.y - s.y };
        } else t = cur.transitions[+hd.dataset.tix];
        const mv = (ev) => {
          const p = svgPt(ev);
          if (!moved && Math.hypot(p.x - p0.x, p.y - p0.y) < 3) return;
          moved = true;
          if (s) {
            s.x = Math.max(0, Math.round((p.x - off.x) / 5) * 5);
            s.y = Math.max(0, Math.round((p.y - off.y) / 5) * 5);
          } else {
            const g = edge(t, place());
            t.bend = { dx: Math.round(2 * (p.x - g.M.x)), dy: Math.round(2 * (p.y - g.M.y)) };
          }
          const bx = m.q(".lcx-diag");
          bx.innerHTML = diagram();
          bx.classList.add("dragging");
        };
        const up = () => {
          window.removeEventListener("pointermove", mv);
          window.removeEventListener("pointerup", up);
          m.q(".lcx-diag").classList.remove("dragging");
          VB = null;
          if (moved) dirty = true;
          setSel(s || t, true);  // selected in the diagram: its row in the tables too
        };
        window.addEventListener("pointermove", mv);
        window.addEventListener("pointerup", up);
      };
      box.ondblclick = (e) => {
        const hd = e.target.closest("[data-tix]");
        if (!hd) return;
        delete cur.transitions[+hd.dataset.tix].bend;
        dirty = true; paint();
      };
    }

    // ---- the object types this lifecycle applies to, ticked on its own page (business objects first) ----------
    const GROUPS = [["business", ["part", "libfn", "function", "location", "model", "folio"]],
      ["twin", ["business_object"]], ["manage", ["project", "task", "milestone", "deliverable", "version"]], ["all", ["annotation"]]];
    function applyHtml() {
      const types = OV.types || [];
      const known = new Set([].concat(...GROUPS.map((g) => g[1])));
      const groups = GROUPS.map(([g, keys]) => [g, keys.map((k) => types.find((t) => t.key === k)).filter(Boolean)])
        .concat([["other", types.filter((t) => !known.has(t.key))]]).filter((g) => g[1].length);
      const row = (t) => {
        const lid = OV.assignments[t.key] || "", mine = cur.id && lid === cur.id, other = lid && !mine ? OV.lifecycles.find((l) => l.id === lid) : null;
        return `<label class="lcx-apply-t${mine ? " on" : ""}"><input type="checkbox" data-apply="${h(t.key)}"${mine ? " checked" : ""}${cur.id ? "" : " disabled"}>
          <span>${h(langOf(t))}</span><small>${h(mine ? "" : other ? tr("lc.apply.other", { lc: pickL(other.names, other.name) }) : tr("lc.apply.none"))}</small></label>`;
      };
      return `<h4>${h(tr("lc.apply"))}</h4><p class="lcx-help">${h(tr(cur.id ? "lc.apply.help" : "lc.apply.save"))}</p>
        <div class="lcx-apply-grid">${groups.map(([g, ts]) => `<div class="lcx-apply-g" data-group="${g}"><strong>${h(g === "other" ? tr("lc.type") : tr("lc.grp." + g))}</strong>${ts.map(row).join("")}</div>`).join("")}</div>`;
    }
    function wireApply(main) {
      main.querySelectorAll("[data-apply]").forEach((cb) => {
        cb.onchange = async () => {
          const type = cb.dataset.apply, on = cb.checked;
          const lower = (x) => (ui() === "de" ? x : x.toLowerCase());
          const ask = on ? tr("lc.assign.ask", { lc: pickL(cur.names, cur.name), type: lower(typeLabel(type)) }) : tr("lc.unassign.ask", { type: lower(typeLabel(type)) });
          if (!window.confirm(ask)) { cb.checked = !on; return; }
          try {
            await api("POST", "/lifecycles/assign", { object_type: type, lifecycle_id: on ? cur.id : "" });
            await overview(true);
            const fresh = OV.lifecycles.find((l) => l.id === cur.id);
            if (fresh) cur.used_by = fresh.used_by;
            drawList();
            const box = main.querySelector("#lcx-apply");
            if (box) { box.innerHTML = applyHtml(); wireApply(main); }
            flash(tr("lc.assigned"));
          } catch (x) { main.querySelector("#lcx-err").textContent = String(x.message || x); cb.checked = !on; }
        };
      });
    }
    function drawMain() {
      const main = m.q("#lcx-main");
      if (tab === "asg") return drawAssign(main);
      if (!cur) { main.innerHTML = `<p class="lcx-help">${h(tr("lc.help"))}</p>`; return; }
      const stOpts = (v) => cur.states.map((s) => `<option value="${h(s._uid)}"${s._uid === v ? " selected" : ""}>${h(lbl(s))} [${h(s.key)}]</option>`).join("");
      const langsOf = (x) => LANGS.filter((lg) => x.labels && x.labels[lg]);
      const langBadge = (x) => { const ls = langsOf(x); return `<span class="lcx-langs" title="${h(tr("lc.langs.tip", { l: ls.map((lg) => `${LANG_NAMES[lg]} : ${x.labels[lg]}`).join(" · ") || "—" }))}"><b class="${ls.length === LANGS.length ? "all" : ls.includes(editLang) ? "" : "miss"}">${ls.length}/${LANGS.length}</b></span>`; };
      const labelPh = (x) => tr("lc.default", { l: pick(x) || "" });
      main.innerHTML = `<div class="lcx-head"><label class="lcx-field grow"><span>${h(tr("lc.name"))}</span><input type="text" id="lcx-n" maxlength="80" value="${h(cur.names[editLang] || "")}" placeholder="${h(tr("lc.default", { l: cur.name }))}"></label>
          <div class="lcx-actions">${cur.id ? `<button type="button" class="lcx-btn" id="lcx-dup">${h(tr("lc.dup"))}</button><button type="button" class="lcx-btn danger" id="lcx-del">${h(tr("lc.del"))}</button>` : ""}
            <button type="button" class="primary" id="lcx-save">${h(tr("lc.save"))}</button></div></div>
        <label class="lcx-field"><span>${h(tr("lc.desc"))}</span><textarea id="lcx-d" rows="2" maxlength="2000" placeholder="${h(cur.description ? tr("lc.default", { l: cur.description }) : "")}">${h(cur.descriptions[editLang] || "")}</textarea></label>
        <section class="lcx-apply" id="lcx-apply">${applyHtml()}</section>
        <p class="lcx-err" id="lcx-err"></p>
        <div class="lcx-diagwrap"><h4>${h(tr("lc.diagram"))} <button type="button" class="lcx-btn small" id="lcx-layout" title="${h(tr("lc.layout.tip"))}">${h(tr("lc.layout"))}</button>
          <span class="lcx-dim lcx-hint">${h(tr("lc.diag.tip"))}</span></h4><div class="lcx-diag">${diagram()}</div></div>
        <h4>${h(tr("lc.states"))} <button type="button" class="lcx-btn small" id="lcx-add-s">${h(tr("lc.addState"))}</button></h4>
        <table class="lcx-tbl"><thead><tr><th></th><th>${h(tr("lc.color"))}</th><th title="${h(tr("lc.sid.tip"))}">${h(tr("lc.id"))}</th><th>${h(tr("lc.label"))} (${h(editLang)})</th><th>${h(tr("lc.langs"))}</th><th title="${h(tr("lc.cat.tip"))}">${h(tr("lc.cat"))}</th>
          <th>${h(tr("lc.initial"))}</th><th>${h(tr("lc.final"))}</th><th title="${h(tr("lc.locked.tip"))}">${h(tr("lc.locked"))}</th><th></th></tr></thead><tbody>
          ${cur.states.map((s, i) => `<tr data-si="${i}" data-uid="${h(s._uid)}"><td class="lcx-mv"><button type="button" data-up title="${h(tr("lc.up"))}"${i ? "" : " disabled"}>↑</button><button type="button" data-dn title="${h(tr("lc.down"))}"${i < cur.states.length - 1 ? "" : " disabled"}>↓</button></td>
            <td><input type="color" data-f="color" value="${h(s.color)}"></td>
            <td><input type="text" class="lcx-id${s.keyAuto ? " auto" : ""}" data-f="key" maxlength="40" spellcheck="false" value="${h(s.key)}" title="${h(tr("lc.sid.tip"))}"></td>
            <td><input type="text" data-f="label" maxlength="60" value="${h((s.labels && s.labels[editLang]) || "")}" placeholder="${h(labelPh(s))}"></td><td>${langBadge(s)}</td>
            <td><select data-f="category">${CATS.map((c) => `<option value="${c}"${s.category === c ? " selected" : ""}>${h(tr("lc.cat." + c))}</option>`).join("")}</select></td>
            <td class="c"><input type="radio" name="lcx-init" data-f="initial"${s.initial ? " checked" : ""}></td><td class="c"><input type="checkbox" data-f="final"${s.final ? " checked" : ""}></td>
            <td class="c"><input type="checkbox" data-f="locked"${s.locked ? " checked" : ""}></td>
            <td><button type="button" class="lcx-x2" data-rm title="${h(tr("lc.rmState"))}"${cur.states.length > 1 ? "" : " disabled"}>×</button></td></tr>`).join("")}</tbody></table>
        <h4>${h(tr("lc.trans"))} <button type="button" class="lcx-btn small" id="lcx-add-t">${h(tr("lc.addTrans"))}</button>
          <button type="button" class="lcx-btn small" id="lcx-auto-t" title="${h(tr("lc.autoTrans.tip"))}">${h(tr("lc.autoTrans"))}</button></h4>
        <table class="lcx-tbl"><thead><tr><th title="${h(tr("lc.tid.tip"))}">${h(tr("lc.id"))}</th><th>${h(tr("lc.from"))}</th><th>${h(tr("lc.to"))}</th><th>${h(tr("lc.kind"))}</th><th>${h(tr("lc.label"))} (${h(editLang)})</th><th>${h(tr("lc.langs"))}</th>
          <th>${h(tr("lc.comment"))}</th><th>${h(tr("lc.conds"))}</th><th></th></tr></thead><tbody>
          ${cur.transitions.map((t, i) => `<tr data-ti="${i}"><td><input type="text" class="lcx-id${t.idAuto ? " auto" : ""}" data-f="id" maxlength="40" spellcheck="false" value="${h(tid(t))}" title="${h(tr("lc.tid.tip"))}"></td>
            <td><select data-f="from">${stOpts(t.from)}</select></td><td><select data-f="to">${stOpts(t.to)}</select></td>
            <td><select data-f="kind"><option value="promote"${t.kind === "promote" ? " selected" : ""}>▲ ${h(tr("lc.promote"))}</option><option value="demote"${t.kind === "demote" ? " selected" : ""}>▼ ${h(tr("lc.demote"))}</option></select></td>
            <td><input type="text" data-f="label" maxlength="60" value="${h((t.labels && t.labels[editLang]) || "")}" placeholder="${h(pick(t) ? labelPh(t) : "")}"></td><td>${langBadge(t)}</td>
            <td class="c"><input type="checkbox" data-f="comment_required"${t.comment_required ? " checked" : ""}></td>
            <td><details class="lcx-conds"><summary>${t.conditions.length ? h(t.conditions.map(condLabel).join(" · ")) : h(tr("lc.noconds"))}</summary>
              ${OV.conditions.map((c) => `<label><input type="checkbox" data-cond="${h(c.key)}"${t.conditions.includes(c.key) ? " checked" : ""}> ${h(langOf(c))}${c.types ? ` <small>(${h(c.types.map(typeLabel).join(", "))})</small>` : ""}</label>`).join("")}</details></td>
            <td><button type="button" class="lcx-x2" data-rm title="${h(tr("lc.rmTrans"))}">×</button></td></tr>`).join("")}</tbody></table>`;
      wireApply(main);
      const touch = () => { dirty = true; };
      const refreshIds = () => main.querySelectorAll("tr[data-ti]").forEach((row) => {
        const t = cur.transitions[+row.dataset.ti], inp = row.querySelector('[data-f="id"]');
        if (t.idAuto && document.activeElement !== inp) inp.value = tid(t);
      });
      // a label typed in the editing language; the default label (label) is the French one, else the first one
      const setLabel = (x, v) => {
        v = v.trim();
        if (v) x.labels[editLang] = v; else delete x.labels[editLang];
        x.label = x.labels.fr || x.labels.en || LANGS.map((lg) => x.labels[lg]).find(Boolean) || (x.from ? "" : x.label);
      };
      // name / description in the editing language; the default ones (name: unique) are the French, else the first, ones
      const setText = (map, v, def) => { v = v.trim(); if (v) map[editLang] = v; else delete map[editLang]; return map.fr || map.en || LANGS.map((lg) => map[lg]).find(Boolean) || def; };
      main.querySelector("#lcx-n").oninput = (e) => { cur.name = setText(cur.names, e.target.value, cur.name); touch(); };
      main.querySelector("#lcx-d").oninput = (e) => { cur.description = setText(cur.descriptions, e.target.value, ""); touch(); };
      // a row clicked or focused: its state / transition selected in the diagram
      main.querySelectorAll("tr[data-si], tr[data-ti]").forEach((row) => {
        const x = row.dataset.si != null ? cur.states[+row.dataset.si] : cur.transitions[+row.dataset.ti];
        row.addEventListener("focusin", () => { if (sel !== x) setSel(x); });
        row.addEventListener("pointerdown", () => { if (sel !== x) setSel(x); });
      });
      main.querySelectorAll("tr[data-si]").forEach((row) => {
        const i = +row.dataset.si, s = cur.states[i];
        row.querySelectorAll("[data-f]").forEach((el) => {
          const f = el.dataset.f;
          if (f === "label") {
            el.oninput = () => {
              setLabel(s, el.value);
              if (s.keyAuto) { s.key = uniqueKey(slug(s.labels.en || s.label || el.value), s); row.querySelector('[data-f="key"]').value = s.key; refreshIds(); }
              touch(); paint();
            };
            el.onchange = () => drawMain();
            return;
          }
          if (f === "key") {
            el.oninput = () => { s.key = el.value.trim(); s.keyAuto = false; el.classList.remove("auto"); el.classList.toggle("bad", !ID_RE.test(s.key)); refreshIds(); touch(); paint(); };
            el.onchange = () => { if (!s.key) { s.keyAuto = true; s.key = uniqueKey(slug(s.labels.en || s.label), s); } drawMain(); };
            return;
          }
          el.onchange = () => {
            if (f === "initial") cur.states.forEach((x, j) => { x.initial = j === i; });
            else s[f] = el.type === "checkbox" ? el.checked : el.value;
            touch(); drawMain();
          };
        });
        const mv = (d) => { const j = i + d; [cur.states[i], cur.states[j]] = [cur.states[j], cur.states[i]]; touch(); drawMain(); };
        row.querySelector("[data-up]").onclick = () => mv(-1);
        row.querySelector("[data-dn]").onclick = () => mv(1);
        row.querySelector("[data-rm]").onclick = () => {
          cur.states.splice(i, 1);
          cur.transitions = cur.transitions.filter((t) => t.from !== s._uid && t.to !== s._uid);
          if (!cur.states.some((x) => x.initial)) cur.states[0].initial = true;
          touch(); drawMain();
        };
      });
      main.querySelectorAll("tr[data-ti]").forEach((row) => {
        const t = cur.transitions[+row.dataset.ti];
        row.querySelectorAll("[data-f]").forEach((el) => {
          const f = el.dataset.f;
          if (f === "label") { el.oninput = () => { setLabel(t, el.value); touch(); paint(); }; el.onchange = () => drawMain(); return; }
          if (f === "id") {
            el.oninput = () => {
              const v = el.value.trim();
              t.idAuto = !v; t.id = v;
              el.classList.toggle("auto", t.idAuto); el.classList.toggle("bad", !!v && !ID_RE.test(v)); touch(); paint();
            };
            el.onchange = () => drawMain();
            return;
          }
          el.onchange = () => {
            t[f] = el.type === "checkbox" ? el.checked : el.value;
            if (f === "from" || f === "to") {
              const us = cur.states.map((s) => s._uid);
              t.kind = us.indexOf(t.to) > us.indexOf(t.from) ? "promote" : "demote";
              delete t.bend;
            }
            touch(); drawMain();
          };
        });
        row.querySelectorAll("[data-cond]").forEach((el) => {
          el.onchange = () => {
            t.conditions = t.conditions.filter((c) => c !== el.dataset.cond);
            if (el.checked) t.conditions.push(el.dataset.cond);
            touch();
            row.querySelector("summary").textContent = t.conditions.length ? t.conditions.map(condLabel).join(" · ") : tr("lc.noconds");
            paint();
          };
        });
        row.querySelector("[data-rm]").onclick = () => { cur.transitions.splice(+row.dataset.ti, 1); touch(); drawMain(); };
      });
      main.querySelector("#lcx-add-s").onclick = () => {
        const n = cur.states.length + 1, labels = allLangs("lc.s.new", { n });
        const s = { _uid: uid(), key: "", keyAuto: true, labels, label: labels.fr, category: "in_progress", color: "#7c3aed" };
        s.key = uniqueKey(slug(labels.en), s);
        const P = place(), last = cur.states.length ? P.get(cur.states[cur.states.length - 1]._uid) : null;
        if (cur.states.some((x) => x.x != null)) { s.x = last ? last.x + NW + GAP : 20; s.y = last ? last.y : ROW_Y; }
        cur.states.push(s);
        touch(); drawMain();
      };
      main.querySelector("#lcx-add-t").onclick = () => {
        const us = cur.states.map((s) => s._uid), used = new Set(cur.transitions.map((t) => `${t.from}>${t.to}`));
        let pair = null;
        for (let a = 0; a < us.length && !pair; a++) for (let b = 0; b < us.length && !pair; b++) if (a !== b && !used.has(`${us[a]}>${us[b]}`)) pair = [a, b];
        if (!pair) return;
        cur.transitions.push({ from: us[pair[0]], to: us[pair[1]], kind: pair[1] > pair[0] ? "promote" : "demote", idAuto: true, id: "", label: "", labels: {}, conditions: [], comment_required: false });
        touch(); drawMain();
      };
      main.querySelector("#lcx-auto-t").onclick = () => { autoTrans(); touch(); drawMain(); };
      main.querySelector("#lcx-layout").onclick = () => {
        cur.states.forEach((s) => { delete s.x; delete s.y; });
        cur.transitions.forEach((t) => { delete t.bend; });
        touch(); paint();
      };
      wireDiagram(main);
      if (sel && !cur.states.includes(sel) && !cur.transitions.includes(sel)) sel = null;
      if (sel) { const r = sel._uid ? main.querySelector(`tr[data-uid="${sel._uid}"]`) : main.querySelector(`tr[data-ti="${cur.transitions.indexOf(sel)}"]`); if (r) r.classList.add("lcx-sel"); }
      main.querySelector("#lcx-save").onclick = async () => {
        const err = main.querySelector("#lcx-err");
        const seen = new Set(), tseen = new Set();
        for (const s of cur.states) {
          if (!ID_RE.test(s.key)) { err.textContent = tr("lc.badId", { id: s.key }); return; }
          if (seen.has(s.key)) { err.textContent = tr("lc.dupId", { id: s.key }); return; }
          seen.add(s.key);
        }
        for (const t of cur.transitions) {
          if (t.idAuto) continue;
          if (!ID_RE.test(t.id)) { err.textContent = tr("lc.badId", { id: t.id }); return; }
          if (tseen.has(t.id)) { err.textContent = tr("lc.dupId", { id: t.id }); return; }
          tseen.add(t.id);
        }
        const P = place(), anyPos = cur.states.some((s) => s.x != null);
        const body = { name: cur.name, description: cur.description, names: cur.names, descriptions: cur.descriptions,
          states: cur.states.map((s) => Object.assign({ key: s.key, label: s.label || LANGS.map((lg) => s.labels[lg]).find(Boolean) || "", labels: s.labels,
            category: s.category, color: s.color, initial: !!s.initial, final: !!s.final, locked: !!s.locked, description: s.description || "" },
            s.orig && s.orig !== s.key ? { was: s.orig } : {}, anyPos ? { x: P.get(s._uid).x, y: P.get(s._uid).y } : {})),
          transitions: cur.transitions.map((t) => Object.assign({ id: t.idAuto ? "" : t.id, from: kOf(t.from), to: kOf(t.to), kind: t.kind,
            label: t.label || LANGS.map((lg) => t.labels[lg]).find(Boolean) || "", labels: t.labels, comment_required: !!t.comment_required, conditions: t.conditions },
            t.bend ? { bend: t.bend } : {})) };
        try {
          const r = cur.id ? await api("POST", `/lifecycles/${cur.id}`, body) : await api("POST", "/lifecycles", body);
          await overview(true);
          select(OV.lifecycles.find((l) => l.id === r.lifecycle.id));
          flash(tr("lc.saved"));
        } catch (x) { err.textContent = String(x.message || x); }
      };
      const dup = main.querySelector("#lcx-dup");
      if (dup) dup.onclick = async () => {
        if (!leave()) return;
        const r = await api("POST", `/lifecycles/${cur.id}/duplicate`, {});
        await overview(true); select(OV.lifecycles.find((l) => l.id === r.lifecycle.id));
      };
      const del = main.querySelector("#lcx-del");
      if (del) del.onclick = async () => {
        if (!window.confirm(tr("lc.del.ask", { n: pickL(cur.names, cur.name) }))) return;
        try { await api("DELETE", `/lifecycles/${cur.id}`); await overview(true); select(null); flash(tr("lc.deleted")); }
        catch (x) { main.querySelector("#lcx-err").textContent = String(x.message || x); }
      };
    }
    function drawAssign(main) {
      main.innerHTML = `<h3>${h(tr("lc.assign"))}</h3><p class="lcx-help">${h(tr("lc.help"))}</p><p class="lcx-err" id="lcx-err"></p>
        <table class="lcx-tbl lcx-asg"><thead><tr><th>${h(tr("lc.type"))}</th><th>${h(tr("lc.cycle"))}</th><th></th></tr></thead><tbody>
        ${OV.types.map((t) => { const lid = OV.assignments[t.key] || "", lc = OV.lifecycles.find((l) => l.id === lid);
          return `<tr data-type="${h(t.key)}"><td>${h(langOf(t))}</td><td><select>${`<option value="">${h(tr("lc.own"))}</option>`}${OV.lifecycles.map((l) => `<option value="${h(l.id)}"${l.id === lid ? " selected" : ""}>${h(pickL(l.names, l.name))}</option>`).join("")}</select></td>
            <td class="lcx-mini">${lc ? lc.states.map((s) => `<i style="background:${h(s.color)}" title="${h(pick(s))}"></i>`).join("") : ""}</td></tr>`; }).join("")}</tbody></table>`;
      main.querySelectorAll("tr[data-type] select").forEach((sel) => {
        sel.onchange = async () => {
          const type = sel.closest("tr").dataset.type, lc = OV.lifecycles.find((l) => l.id === sel.value);
          const lower = (s) => (ui() === "de" ? s : s.toLowerCase());
          const ask = lc ? tr("lc.assign.ask", { lc: pickL(lc.names, lc.name), type: lower(typeLabel(type)) }) : tr("lc.unassign.ask", { type: lower(typeLabel(type)) });
          if (!window.confirm(ask)) { sel.value = OV.assignments[type] || ""; return; }
          try { await api("POST", "/lifecycles/assign", { object_type: type, lifecycle_id: sel.value }); await overview(true); drawList(); drawMain(); flash(tr("lc.assigned")); }
          catch (x) { main.querySelector("#lcx-err").textContent = String(x.message || x); sel.value = OV.assignments[type] || ""; }
        };
      });
    }
    function flash(msg) {
      let f = m.q(".lcx-flash");
      if (!f) { f = document.createElement("div"); f.className = "lcx-flash"; m.q(".lcx-modal").appendChild(f); }
      f.textContent = msg; f.hidden = false;
      clearTimeout(flash.t); flash.t = setTimeout(() => { f.hidden = true; }, 2500);
    }
    frame();
    drawList();
    if (tab === "asg") drawMain();
    else select(OV.lifecycles.find((l) => l.id === opts.lifecycle) || OV.lifecycles[0] || null);
    // a language change: the editor's texts (the edits in progress are kept); labels edited in the new language
    EDITOR = { relang: () => { editLang = ui(); frame(); drawList(); drawMain(); }, close: () => { if (leave()) { m.close(); } } };
  }
  // after the editor: the modules re-read the states
  async function refresh() {
    await overview(true);
    document.dispatchEvent(new CustomEvent("electra:lifecycle", { detail: { ref: null } }));
  }
  if (typeof onLanguageChange === "function") onLanguageChange(() => {
    if (EDITOR) EDITOR.relang();
    for (const el of [...MOUNTED]) { if (!el.isConnected) MOUNTED.delete(el); else if (el._lcxDraw) el._lcxDraw(); }
    document.dispatchEvent(new CustomEvent("electra:lifecycle", { detail: { ref: null, lang: true } }));
  });

  window.electraLifecycle = { openEditor, mount, menu, chip, label: pick, states, assigned, overview, refresh, typeLabel };
  overview().catch(() => { /* the server says it when used */ });
  const css = document.createElement("style");
  css.textContent = `
.lcx-chip { --lc: #64748b; display: inline-flex; align-items: center; gap: 5px; padding: 2px 9px 2px 7px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
  white-space: nowrap; color: var(--lc); background: color-mix(in srgb, var(--lc) 12%, transparent); border: 1px solid color-mix(in srgb, var(--lc) 40%, transparent); }
.lcx-chip > i { width: 7px; height: 7px; border-radius: 50%; background: var(--lc); }
.lcx-chip svg { width: 11px; height: 11px; fill: none; stroke: currentColor; stroke-width: 1.6; }
.lcx-box { display: flex; flex-direction: column; gap: 6px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); }
.lcx-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12.5px; }
.lcx-lbl { font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); font-weight: 600; }
.lcx-trs { display: inline-flex; gap: 6px; flex-wrap: wrap; }
.lcx-tr { --lc: #2563eb; display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border-radius: 6px; font: inherit; font-size: 12px; font-weight: 600; cursor: pointer;
  border: 1px solid color-mix(in srgb, var(--lc) 55%, transparent); background: color-mix(in srgb, var(--lc) 10%, var(--panel)); color: var(--ink); }
.lcx-tr.demote { border-style: dashed; }
.lcx-tr small { font-weight: 500; color: var(--ink-soft); }
.lcx-tr:hover { background: color-mix(in srgb, var(--lc) 22%, var(--panel)); }
.lcx-tr.blocked { opacity: .55; }
.lcx-link { border: 0; background: none; color: var(--accent, #1a56db); cursor: pointer; font: inherit; font-size: 12px; padding: 0; margin-left: auto; }
.lcx-lock { margin: 0; font-size: 12px; color: #9a5b00; }
.lcx-hist ol { margin: 4px 0 0; padding-left: 18px; font-size: 12px; display: flex; flex-direction: column; gap: 4px; }
.lcx-hist small { color: var(--ink-soft); margin-left: 6px; }
.lcx-hist q { display: block; color: var(--ink-soft); font-style: italic; }
.lcx-dim { color: var(--ink-soft); font-size: 12px; }
.lcx-apply { margin: 6px 0 4px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); }
.lcx-apply h4 { margin: 0 0 4px; }
.lcx-apply .lcx-help { margin: 0 0 8px; }
.lcx-apply-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px 18px; }
.lcx-apply-g > strong { display: block; font-size: 11.5px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); margin-bottom: 4px; }
.lcx-apply-t { display: flex; align-items: baseline; gap: 6px; padding: 2px 0; cursor: pointer; font-size: 13px; }
.lcx-apply-t input { margin: 0; align-self: center; }
.lcx-apply-t small { color: var(--ink-soft); font-size: 11.5px; }
.lcx-apply-t.on span { font-weight: 600; }
.lcx-menu { position: fixed; z-index: 1300; display: flex; flex-direction: column; gap: 5px; padding: 8px; min-width: 200px; border-radius: 8px;
  background: var(--panel); border: 1px solid var(--line); box-shadow: 0 10px 28px rgba(0,0,0,.18); }
.lcx-menu-h { padding-bottom: 4px; border-bottom: 1px solid var(--line); margin-bottom: 2px; }
.lcx-menu .lcx-tr { justify-content: flex-start; }
.lcx-bd { position: fixed; inset: 0; z-index: 1200; display: flex; align-items: center; justify-content: center; padding: 16px; background: var(--backdrop, rgba(20,26,33,.35)); }
.lcx-modal { position: relative; width: min(520px, 100%); max-height: calc(100vh - 32px); overflow: auto; padding: 18px 20px; border-radius: 12px;
  background: var(--panel); color: var(--ink); border: 1px solid var(--line); box-shadow: 0 18px 48px rgba(0,0,0,.25); }
.lcx-modal.lcx-wide { width: min(1240px, 100%); height: min(860px, calc(100vh - 32px)); padding: 0; overflow: hidden; display: flex; flex-direction: column; }
.lcx-wide > .lcx-ed { flex: 1; min-height: 0; }
.lcx-drag { cursor: move; user-select: none; }
.lcx-bd.moving, .lcx-bd.moving * { cursor: move !important; user-select: none; }
.lcx-titlebar { display: flex; align-items: center; gap: 12px; padding: 10px 52px 10px 16px; border-bottom: 1px solid var(--line); background: var(--panel-2, var(--panel)); position: relative; }
.lcx-titlebar strong { font-size: 14px; } .lcx-titlebar .lcx-dim { font-size: 12px; }
.lcx-titlebar .lcx-x { top: 50%; transform: translateY(-50%); cursor: pointer; }
.lcx-modal h3 { margin: 0 0 6px; } .lcx-modal h4 { margin: 16px 0 6px; font-size: 13px; display: flex; align-items: center; gap: 8px; }
.lcx-form { display: flex; flex-direction: column; gap: 10px; } .lcx-form p { margin: 0; font-size: 13px; }
.lcx-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--ink-soft); }
.lcx-field.grow { flex: 1 1 260px; }
.lcx-modal input[type="text"], .lcx-modal textarea, .lcx-modal select { padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--field, var(--panel));
  color: var(--ink); font: inherit; font-size: 13px; box-sizing: border-box; }
.lcx-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.lcx-btn { padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); color: var(--ink); cursor: pointer; font: inherit; font-size: 12.5px; }
.lcx-btn.small { padding: 3px 9px; font-size: 12px; font-weight: 500; }
.lcx-btn.danger { color: var(--error, #c0392b); }
.lcx-modal .primary { padding: 6px 14px; border-radius: 6px; border: 1px solid var(--accent, #1a56db); background: var(--accent, #1a56db); color: #fff; cursor: pointer; font: inherit; font-size: 12.5px; font-weight: 600; }
.lcx-err { color: var(--error, #c0392b); font-size: 12.5px; margin: 0; min-height: 0; }
.lcx-err:empty { display: none; }
.lcx-checks { margin: 0; padding-left: 4px; list-style: none; font-size: 12.5px; display: flex; flex-direction: column; gap: 3px; }
.lcx-checks .ok { color: #1d7a45; } .lcx-checks .ko { color: var(--error, #c0392b); }
.lcx-ed { display: grid; grid-template-columns: 270px minmax(0, 1fr); height: 100%; }
.lcx-side { border-right: 1px solid var(--line); display: flex; flex-direction: column; min-height: 0; background: var(--panel-2, var(--panel)); }
.lcx-side-h { display: flex; align-items: center; justify-content: space-between; padding: 14px 12px 10px; }
.lcx-list { flex: 1; overflow: auto; display: flex; flex-direction: column; gap: 4px; padding: 0 8px 8px; }
.lcx-item { text-align: left; display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; border-radius: 8px; border: 1px solid transparent; background: none; color: var(--ink); cursor: pointer; font: inherit; font-size: 13px; }
.lcx-item:hover { background: var(--hover); } .lcx-item.on { border-color: var(--accent, #1a56db); background: var(--panel); }
.lcx-item small { color: var(--ink-soft); font-size: 11.5px; }
.lcx-mini { display: inline-flex; gap: 3px; } .lcx-mini i { width: 16px; height: 6px; border-radius: 3px; display: inline-block; }
.lcx-tab { margin: 8px; padding: 9px 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--panel); color: var(--ink); cursor: pointer; font: inherit; font-size: 13px; font-weight: 600; text-align: left; }
.lcx-tab.on { border-color: var(--accent, #1a56db); color: var(--accent, #1a56db); }
.lcx-main { overflow: auto; padding: 16px 22px 24px; }
.lcx-head { display: flex; gap: 12px; align-items: flex-end; flex-wrap: wrap; margin-bottom: 8px; padding-right: 30px; }
.lcx-help { color: var(--ink-soft); font-size: 13px; max-width: 760px; }
.lcx-x { position: absolute; top: 8px; right: 10px; width: 30px; height: 30px; border: 0; background: none; font-size: 22px; color: var(--ink-soft); cursor: pointer; border-radius: 6px; z-index: 2; }
.lcx-x:hover { background: var(--hover); color: var(--ink); }
.lcx-diag { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; background: var(--field, var(--panel)); }
.lcx-svg text { font-size: 12.5px; fill: var(--ink); font-weight: 600; font-family: inherit; pointer-events: none; }
.lcx-node { cursor: grab; } .lcx-diag.dragging, .lcx-diag.dragging * { cursor: grabbing !important; user-select: none; }
.lcx-diag { touch-action: none; max-height: 38vh; overflow: auto; }
.lcx-diagwrap { position: sticky; top: -16px; z-index: 3; background: var(--panel); padding: 2px 0 8px; margin-top: -2px; }
.lcx-diagwrap h4 { margin-top: 8px; }
.lcx-edge .lcx-hit { fill: none; stroke: transparent; stroke-width: 10; }
.lcx-hd { cursor: move; opacity: .45; stroke: var(--panel, #fff); stroke-width: 1.5; transition: opacity .12s; }
.lcx-hd:hover, .lcx-hd.bent, .lcx-diag.dragging .lcx-hd { opacity: .95; }
.lcx-svg text.lcx-elbl { font-size: 10.5px; font-weight: 500; fill: var(--ink-soft); paint-order: stroke; stroke: var(--field, var(--panel, #fff)); stroke-width: 3px; }
.lcx-hint { font-weight: 400; font-size: 11.5px; }
.lcx-id { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace !important; font-size: 12px !important; min-width: 110px; }
.lcx-id.auto { color: var(--ink-soft) !important; font-style: italic; }
.lcx-id.bad { border-color: var(--error, #c0392b) !important; }
.lcx-langs { display: inline-flex; cursor: help; }
.lcx-langs b { font-size: 11px; font-weight: 600; padding: 1px 6px; border-radius: 4px; background: var(--hover, #eef1f4); color: var(--ink-soft); white-space: nowrap; }
.lcx-langs b.all { color: #1d7a45; } .lcx-langs b.miss { color: #9a5b00; background: color-mix(in srgb, #d97706 14%, transparent); }
.lcx-tbl tr.lcx-sel td { background: color-mix(in srgb, var(--accent, #1a56db) 11%, transparent); }
.lcx-tbl tr.lcx-sel td:first-child { box-shadow: inset 3px 0 0 var(--accent, #1a56db); }
.lcx-node.sel rect:first-of-type { stroke-width: 3.2px; fill-opacity: .26; filter: drop-shadow(0 0 3px color-mix(in srgb, var(--accent, #1a56db) 70%, transparent)); }
.lcx-edge.sel path:not(.lcx-hit) { stroke-width: 3px; }
.lcx-edge.sel text.lcx-elbl { fill: var(--ink); font-weight: 700; }
.lcx-hd.sel { opacity: 1; r: 7px; stroke: var(--ink); stroke-width: 1.5px; }
.lcx-edge .lcx-hit { cursor: pointer; }
.lcx-tbl { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.lcx-tbl th { text-align: left; font-size: 10.5px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); padding: 5px 6px; border-bottom: 1px solid var(--line); white-space: nowrap; }
.lcx-tbl td { padding: 4px 6px; border-bottom: 1px solid var(--line); vertical-align: middle; }
.lcx-tbl td.c { text-align: center; }
.lcx-tbl input[type="text"] { width: 100%; }
.lcx-tbl input[data-f="label"] { min-width: 150px; } .lcx-tbl input.lcx-id { min-width: 130px; }
.lcx-tbl input[type="color"] { width: 34px; height: 26px; padding: 0; border: 1px solid var(--line); border-radius: 5px; background: none; cursor: pointer; }
.lcx-mv { white-space: nowrap; } .lcx-mv button, .lcx-x2 { border: 0; background: none; cursor: pointer; color: var(--ink-soft); font-size: 13px; padding: 2px 4px; border-radius: 4px; }
.lcx-mv button:hover, .lcx-x2:hover { background: var(--hover); color: var(--ink); } .lcx-mv button:disabled, .lcx-x2:disabled { opacity: .3; cursor: default; }
.lcx-conds summary { cursor: pointer; font-size: 12px; color: var(--ink); max-width: 320px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lcx-conds[open] { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 6px 8px; }
.lcx-conds label { display: flex; gap: 6px; align-items: flex-start; font-size: 12px; padding: 2px 0; color: var(--ink); }
.lcx-conds small { color: var(--ink-soft); }
.lcx-asg select { min-width: 280px; }
.lcx-flash { position: absolute; bottom: 14px; right: 18px; padding: 8px 14px; border-radius: 8px; background: #1d7a45; color: #fff; font-size: 13px; box-shadow: 0 6px 18px rgba(0,0,0,.2); }
.lcx-flash[hidden] { display: none; }
.an-lcx { margin: 10px 0 8px; }
@media (max-width: 760px) { .lcx-ed { grid-template-columns: 1fr; } .lcx-side { max-height: 220px; } }`;
  document.head.appendChild(css);
})();
