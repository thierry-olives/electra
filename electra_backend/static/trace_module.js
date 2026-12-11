"use strict";
/* EtapX Trace — the "as built and maintained" side of the digital thread, an entry of the module
 * switcher of the title bar (… | Manufacturing | Trace). v1: published versions and verification.
 *
 * Same UI / UX as EtapX Manufacturing (manufacturing_module.js) and EtapX Model:
 *   - the side panel (collapsible, resizable): the project, the two views -- Versions publiées, Vérifier --
 *     and the versions of the project (choosing one opens it in the Inspector);
 *   - the centre: totals, the releases table and the committed revisions (sealed, short fingerprint) with
 *     "Publier"; or the verification form (file dropped, fingerprint typed) and its result;
 *   - the right panel: "Inspecteur" (a version: checks, fingerprints, reference documents, proof).
 * A version freezes a committed, sealed revision of EtapX Schematic whose chain verifies and whose DRC has no
 * error. Publishing is a human decision (preview, then confirmation); the schematic is never changed.
 * Signatures (lot 3) and anchoring (lot 4) are shown as "none" until those lots.
 * API: /trace/... (trace/service.py). The assistant tools of Trace come with a later lot.
 *
 * Uses app.js globals: getJSON, esc; catalog_module.js: window.electraSetModule / electraRegisterModule;
 * titlebar.js: window.electraIdentity.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])));

  // ---- labels (7 languages; English is the fallback of t()) ------------------------------
  const TXT = {
    fr: {
      "mod.trace.desc": "Traçabilité : versions scellées du schéma, empreintes, vérification",
      "tbar.tagline.trace": "Le fil numérique, de la conception à la maintenance.",
      "tc.dock": "Traçabilité", "tc.project": "Projet", "tc.noproject": "Aucun projet", "tc.needproject": "Importez ou créez d'abord un projet dans EtapX Schematic.",
      "tc.v.releases": "Versions", "tc.v.verify": "Vérifier",
      "tc.title.releases": "Versions scellées du schéma", "tc.title.verify": "Vérifier un document",
      "tc.sub.releases": "Une version fige une révision du schéma, scellée par son empreinte. Les documents de référence en sont générés à l'identique.",
      "tc.sub.verify": "Déposez un document, un fichier de projet ou une preuve, ou saisissez une empreinte (forme courte imprimée sur les documents).",
      "tc.side.versions": "Versions du projet", "tc.side.none": "Aucune version scellée du schéma.",
      "tc.search": "Filtrer…", "tc.loading": "Chargement…", "tc.empty": "Rien à afficher.",
      "tc.k.releases": "Versions scellées", "tc.k.revisions": "Révisions", "tc.k.last": "Dernière version", "tc.k.integrity": "Intégrité",
      "tc.int.ok": "Intacte", "tc.int.bad": "Altérée", "tc.int.unsealed": "{n} non scellée(s)", "tc.int.check": "Contrôle complet", "tc.int.checking": "Contrôle en cours…",
      "tc.int.done.ok": "Contrôle complet : {n} révision(s) vérifiée(s), aucune altération.", "tc.int.done.bad": "Contrôle complet : {n} problème(s) détecté(s).",
      "tc.c.version": "Version", "tc.c.revision": "Révision", "tc.c.date": "Date", "tc.c.by": "Par", "tc.c.docs": "Documents", "tc.c.status": "Statut",
      "tc.c.change": "Modification", "tc.c.fp": "Empreinte", "tc.c.released": "Scellée",
      "tc.revs": "Révisions validées", "tc.revs.sub": "Les {n} dernières sur {t}. Chaque révision est scellée et chaînée à la précédente.",
      "tc.head": "actuelle", "tc.backfilled": "rattrapée", "tc.backfilled.tip": "Scellée après coup (révision antérieure à la mise en place des empreintes) : prouve l'état à la date du rattrapage.",
      "tc.unsealed": "non scellée", "tc.create": "création",
      "tc.unsigned": "Non signée", "tc.unanchored": "Non ancrée", "tc.unsigned.tip": "La signature du valideur arrive avec un lot ultérieur.", "tc.unanchored.tip": "L'horodatage externe (RFC 3161) arrive avec un lot ultérieur.",
      "tc.publish": "Sceller une version du schéma", "tc.publish.this": "Sceller", "tc.publish.title": "Sceller une version du schéma",
      "tc.f.object": "Objet", "tc.f.object.tip": "Repère de l'ensemble livré, ex. ARM-001", "tc.f.version": "Version", "tc.f.revision": "Révision", "tc.f.comment": "Commentaire", "tc.f.user": "Valideur",
      "tc.preview": "Aperçu", "tc.confirm": "Sceller", "tc.cancel": "Annuler", "tc.close": "Fermer",
      "tc.pv.intro": "Vérifiez avant de sceller : la version ne pourra plus être modifiée ni supprimée.",
      "tc.pv.fp": "Empreinte de la révision", "tc.pv.chain": "Chaîne vérifiée : {n} révision(s)", "tc.pv.docs": "{n} document(s) de référence", "tc.pv.drc": "Contrôle des règles : aucune erreur",
      "tc.pv.blocked": "{n} erreur(s) de règles : corrigez-les dans EtapX Schematic avant de sceller.", "tc.pv.backfilled": "Révision scellée après coup : l'empreinte prouve l'état à la date du rattrapage.",
      "tc.published": "Version {v} scellée.",
      "tc.insp": "Inspecteur", "tc.insp.none": "Sélectionnez une version.", "tc.right.close": "Fermer le panneau",
      "tc.d.checks": "Contrôles", "tc.d.release_hash": "Empreinte de la version", "tc.d.event_hash": "Événement de scellement", "tc.d.revision_hash": "Lien avec la révision", "tc.d.chain": "Chaîne des révisions ({n})",
      "tc.d.fp": "Empreintes", "tc.d.release": "Version", "tc.d.revision": "Révision", "tc.d.state": "Contenu électrique", "tc.d.layout": "Mise en page",
      "tc.d.docs": "Documents de référence", "tc.d.dl": "Télécharger", "tc.d.proof": "Dossier de preuve", "tc.d.open": "Ouvrir le projet dans EtapX Schematic",
      "tc.d.later": "{n} révision(s) validée(s) depuis cette version.", "tc.d.ishead": "Cette version est l'état actuel du schéma.",
      "tc.d.sig": "Signatures", "tc.d.sig.none": "Aucune (lot ultérieur)", "tc.d.anchor": "Ancrage", "tc.d.anchor.none": "Non ancrée (lot ultérieur)", "tc.d.ruleset": "Règles de contrôle", "tc.d.comment": "Commentaire",
      "tc.copy": "Copier", "tc.copied": "Copié.",
      "tc.vf.drop": "Déposez un fichier ici ou cliquez pour le choisir", "tc.vf.drop.sub": "Folio SVG, fichier de projet, dossier de preuve (.json)…", "tc.vf.or": "ou",
      "tc.vf.text": "Empreinte ou identifiant", "tc.vf.text.ph": "ex. 41ab0c9e7d11, sha256:…, rel_…", "tc.vf.go": "Vérifier",
      "tc.vr.ok": "Authentique", "tc.vr.ok.sub": "Correspond à {w}.", "tc.vr.none": "Inconnu", "tc.vr.none.sub": "Aucune version, aucun document ni aucune révision ne correspond. Le fichier a peut-être été modifié.",
      "tc.vr.bad": "Altération détectée", "tc.vr.bad.sub": "Une correspondance existe, mais la chaîne ou la preuve ne se vérifie plus.",
      "tc.vr.input": "Fichier contrôlé", "tc.vr.kind.document": "Document {n} de la version {v}", "tc.vr.kind.release": "Version {v}", "tc.vr.kind.revision": "Révision {r}",
      "tc.vr.kind.state": "Même contenu électrique que la révision {r}", "tc.vr.project": "Projet", "tc.vr.chain.ok": "Chaîne intacte ({n} révision(s))", "tc.vr.chain.bad": "Chaîne altérée",
      "tc.vr.proof": "Preuve", "tc.vr.p.release_hash": "Empreinte de la version", "tc.vr.p.revision_seal": "Sceau de la révision", "tc.vr.p.event_hash": "Événement", "tc.vr.p.event_links_release": "Événement lié à la version", "tc.vr.p.known_here": "Connue de cette base",
      "tc.vr.also": "Scellée comme {v}",
      "tc.err": "Erreur : {e}",
    },
    en: {
      "mod.trace.desc": "Traceability: sealed schematic versions, fingerprints, verification",
      "tbar.tagline.trace": "The digital thread, from design to maintenance.",
      "tc.dock": "Traceability", "tc.project": "Project", "tc.noproject": "No project", "tc.needproject": "Import or create a project in EtapX Schematic first.",
      "tc.v.releases": "Versions", "tc.v.verify": "Verify",
      "tc.title.releases": "Sealed schematic versions", "tc.title.verify": "Verify a document",
      "tc.sub.releases": "A version freezes a revision of the schematic, sealed by its fingerprint. Its reference documents are generated from it, byte for byte.",
      "tc.sub.verify": "Drop a document, a project file or a proof, or type a fingerprint (the short form printed on documents).",
      "tc.side.versions": "Versions of the project", "tc.side.none": "No sealed schematic version.",
      "tc.search": "Filter…", "tc.loading": "Loading…", "tc.empty": "Nothing to show.",
      "tc.k.releases": "Sealed versions", "tc.k.revisions": "Revisions", "tc.k.last": "Latest version", "tc.k.integrity": "Integrity",
      "tc.int.ok": "Intact", "tc.int.bad": "Altered", "tc.int.unsealed": "{n} unsealed", "tc.int.check": "Full check", "tc.int.checking": "Checking…",
      "tc.int.done.ok": "Full check: {n} revision(s) verified, no alteration.", "tc.int.done.bad": "Full check: {n} problem(s) found.",
      "tc.c.version": "Version", "tc.c.revision": "Revision", "tc.c.date": "Date", "tc.c.by": "By", "tc.c.docs": "Documents", "tc.c.status": "Status",
      "tc.c.change": "Change", "tc.c.fp": "Fingerprint", "tc.c.released": "Sealed",
      "tc.revs": "Committed revisions", "tc.revs.sub": "The latest {n} of {t}. Every revision is sealed and chained to the previous one.",
      "tc.head": "current", "tc.backfilled": "backfilled", "tc.backfilled.tip": "Sealed afterwards (revision made before fingerprints were introduced): proves the state at the backfill date.",
      "tc.unsealed": "unsealed", "tc.create": "creation",
      "tc.unsigned": "Unsigned", "tc.unanchored": "Not anchored", "tc.unsigned.tip": "The validator's signature comes with a later lot.", "tc.unanchored.tip": "External timestamping (RFC 3161) comes with a later lot.",
      "tc.publish": "Seal a schematic version", "tc.publish.this": "Seal", "tc.publish.title": "Seal a schematic version",
      "tc.f.object": "Object", "tc.f.object.tip": "Code of the delivered assembly, e.g. ARM-001", "tc.f.version": "Version", "tc.f.revision": "Revision", "tc.f.comment": "Comment", "tc.f.user": "Validator",
      "tc.preview": "Preview", "tc.confirm": "Seal", "tc.cancel": "Cancel", "tc.close": "Close",
      "tc.pv.intro": "Check before sealing: the version can no longer be changed nor deleted.",
      "tc.pv.fp": "Revision fingerprint", "tc.pv.chain": "Chain verified: {n} revision(s)", "tc.pv.docs": "{n} reference document(s)", "tc.pv.drc": "Rule check: no error",
      "tc.pv.blocked": "{n} rule error(s): correct them in EtapX Schematic before sealing.", "tc.pv.backfilled": "Revision sealed afterwards: the fingerprint proves the state at the backfill date.",
      "tc.published": "Version {v} sealed.",
      "tc.insp": "Inspector", "tc.insp.none": "Select a version.", "tc.right.close": "Close the panel",
      "tc.d.checks": "Checks", "tc.d.release_hash": "Version fingerprint", "tc.d.event_hash": "Sealing event", "tc.d.revision_hash": "Link to the revision", "tc.d.chain": "Revision chain ({n})",
      "tc.d.fp": "Fingerprints", "tc.d.release": "Version", "tc.d.revision": "Revision", "tc.d.state": "Electrical content", "tc.d.layout": "Layout",
      "tc.d.docs": "Reference documents", "tc.d.dl": "Download", "tc.d.proof": "Proof file", "tc.d.open": "Open the project in EtapX Schematic",
      "tc.d.later": "{n} revision(s) committed since this version.", "tc.d.ishead": "This version is the current state of the schematic.",
      "tc.d.sig": "Signatures", "tc.d.sig.none": "None (later lot)", "tc.d.anchor": "Anchoring", "tc.d.anchor.none": "Not anchored (later lot)", "tc.d.ruleset": "Rule set", "tc.d.comment": "Comment",
      "tc.copy": "Copy", "tc.copied": "Copied.",
      "tc.vf.drop": "Drop a file here or click to choose it", "tc.vf.drop.sub": "SVG folio, project file, proof file (.json)…", "tc.vf.or": "or",
      "tc.vf.text": "Fingerprint or identifier", "tc.vf.text.ph": "e.g. 41ab0c9e7d11, sha256:…, rel_…", "tc.vf.go": "Verify",
      "tc.vr.ok": "Authentic", "tc.vr.ok.sub": "Matches {w}.", "tc.vr.none": "Unknown", "tc.vr.none.sub": "No version, document or revision matches. The file may have been changed.",
      "tc.vr.bad": "Alteration detected", "tc.vr.bad.sub": "A match exists, but the chain or the proof no longer verifies.",
      "tc.vr.input": "File checked", "tc.vr.kind.document": "Document {n} of version {v}", "tc.vr.kind.release": "Version {v}", "tc.vr.kind.revision": "Revision {r}",
      "tc.vr.kind.state": "Same electrical content as revision {r}", "tc.vr.project": "Project", "tc.vr.chain.ok": "Chain intact ({n} revision(s))", "tc.vr.chain.bad": "Chain altered",
      "tc.vr.proof": "Proof", "tc.vr.p.release_hash": "Version fingerprint", "tc.vr.p.revision_seal": "Revision seal", "tc.vr.p.event_hash": "Event", "tc.vr.p.event_links_release": "Event linked to the version", "tc.vr.p.known_here": "Known to this database",
      "tc.vr.also": "Sealed as {v}",
      "tc.err": "Error: {e}",
    },
  };
  Object.assign(TXT, {
    de: {
      "mod.trace.desc": "Rückverfolgbarkeit: versiegelte Schaltplanversionen, Fingerabdrücke, Prüfung",
      "tbar.tagline.trace": "Der digitale Faden, von der Planung bis zur Wartung.",
      "tc.dock": "Rückverfolgbarkeit", "tc.project": "Projekt", "tc.noproject": "Kein Projekt", "tc.needproject": "Importieren oder erstellen Sie zuerst ein Projekt in EtapX Schematic.",
      "tc.v.releases": "Versionen", "tc.v.verify": "Prüfen",
      "tc.title.releases": "Versiegelte Schaltplanversionen", "tc.title.verify": "Dokument prüfen",
      "tc.sub.releases": "Eine Version friert eine Revision des Schaltplans ein, versiegelt durch ihren Fingerabdruck. Die Referenzdokumente werden daraus bytegenau erzeugt.",
      "tc.sub.verify": "Legen Sie ein Dokument, eine Projektdatei oder einen Nachweis ab, oder geben Sie einen Fingerabdruck ein (Kurzform auf den Dokumenten).",
      "tc.side.versions": "Versionen des Projekts", "tc.side.none": "Keine versiegelte Schaltplanversion.",
      "tc.search": "Filtern…", "tc.loading": "Wird geladen…", "tc.empty": "Nichts anzuzeigen.",
      "tc.k.releases": "Versiegelte Versionen", "tc.k.revisions": "Revisionen", "tc.k.last": "Letzte Version", "tc.k.integrity": "Integrität",
      "tc.int.ok": "Unverändert", "tc.int.bad": "Verändert", "tc.int.unsealed": "{n} nicht versiegelt", "tc.int.check": "Vollprüfung", "tc.int.checking": "Prüfung läuft…",
      "tc.int.done.ok": "Vollprüfung: {n} Revision(en) geprüft, keine Veränderung.", "tc.int.done.bad": "Vollprüfung: {n} Problem(e) gefunden.",
      "tc.c.version": "Version", "tc.c.revision": "Revision", "tc.c.date": "Datum", "tc.c.by": "Von", "tc.c.docs": "Dokumente", "tc.c.status": "Status",
      "tc.c.change": "Änderung", "tc.c.fp": "Fingerabdruck", "tc.c.released": "Versiegelt",
      "tc.revs": "Übernommene Revisionen", "tc.revs.sub": "Die letzten {n} von {t}. Jede Revision ist versiegelt und mit der vorherigen verkettet.",
      "tc.head": "aktuell", "tc.backfilled": "nachträglich", "tc.backfilled.tip": "Nachträglich versiegelt (Revision vor Einführung der Fingerabdrücke): belegt den Stand zum Zeitpunkt der Nacherfassung.",
      "tc.unsealed": "nicht versiegelt", "tc.create": "Erstellung",
      "tc.unsigned": "Nicht signiert", "tc.unanchored": "Nicht verankert", "tc.unsigned.tip": "Die Signatur des Prüfers folgt in einem späteren Paket.", "tc.unanchored.tip": "Der externe Zeitstempel (RFC 3161) folgt in einem späteren Paket.",
      "tc.publish": "Schaltplanversion versiegeln", "tc.publish.this": "Versiegeln", "tc.publish.title": "Schaltplanversion versiegeln",
      "tc.f.object": "Objekt", "tc.f.object.tip": "Kennzeichen der gelieferten Baugruppe, z. B. ARM-001", "tc.f.version": "Version", "tc.f.revision": "Revision", "tc.f.comment": "Kommentar", "tc.f.user": "Prüfer",
      "tc.preview": "Vorschau", "tc.confirm": "Versiegeln", "tc.cancel": "Abbrechen", "tc.close": "Schließen",
      "tc.pv.intro": "Prüfen Sie vor dem Versiegeln: Die Version kann danach weder geändert noch gelöscht werden.",
      "tc.pv.fp": "Fingerabdruck der Revision", "tc.pv.chain": "Kette geprüft: {n} Revision(en)", "tc.pv.docs": "{n} Referenzdokument(e)", "tc.pv.drc": "Regelprüfung: kein Fehler",
      "tc.pv.blocked": "{n} Regelfehler: Korrigieren Sie sie in EtapX Schematic vor dem Versiegeln.", "tc.pv.backfilled": "Nachträglich versiegelte Revision: Der Fingerabdruck belegt den Stand zum Zeitpunkt der Nacherfassung.",
      "tc.published": "Version {v} versiegelt.",
      "tc.insp": "Inspektor", "tc.insp.none": "Wählen Sie eine Version.", "tc.right.close": "Bereich schließen",
      "tc.d.checks": "Prüfungen", "tc.d.release_hash": "Fingerabdruck der Version", "tc.d.event_hash": "Versiegelungsereignis", "tc.d.revision_hash": "Verknüpfung mit der Revision", "tc.d.chain": "Revisionskette ({n})",
      "tc.d.fp": "Fingerabdrücke", "tc.d.release": "Version", "tc.d.revision": "Revision", "tc.d.state": "Elektrischer Inhalt", "tc.d.layout": "Layout",
      "tc.d.docs": "Referenzdokumente", "tc.d.dl": "Herunterladen", "tc.d.proof": "Nachweisdatei", "tc.d.open": "Projekt in EtapX Schematic öffnen",
      "tc.d.later": "{n} Revision(en) seit dieser Version übernommen.", "tc.d.ishead": "Diese Version ist der aktuelle Stand des Schaltplans.",
      "tc.d.sig": "Signaturen", "tc.d.sig.none": "Keine (späteres Paket)", "tc.d.anchor": "Verankerung", "tc.d.anchor.none": "Nicht verankert (späteres Paket)", "tc.d.ruleset": "Regelwerk", "tc.d.comment": "Kommentar",
      "tc.copy": "Kopieren", "tc.copied": "Kopiert.",
      "tc.vf.drop": "Datei hier ablegen oder zum Auswählen klicken", "tc.vf.drop.sub": "SVG-Blatt, Projektdatei, Nachweisdatei (.json)…", "tc.vf.or": "oder",
      "tc.vf.text": "Fingerabdruck oder Kennung", "tc.vf.text.ph": "z. B. 41ab0c9e7d11, sha256:…, rel_…", "tc.vf.go": "Prüfen",
      "tc.vr.ok": "Echt", "tc.vr.ok.sub": "Entspricht {w}.", "tc.vr.none": "Unbekannt", "tc.vr.none.sub": "Keine Version, kein Dokument und keine Revision passt. Die Datei wurde möglicherweise geändert.",
      "tc.vr.bad": "Veränderung erkannt", "tc.vr.bad.sub": "Es gibt eine Übereinstimmung, aber Kette oder Nachweis lassen sich nicht mehr bestätigen.",
      "tc.vr.input": "Geprüfte Datei", "tc.vr.kind.document": "Dokument {n} der Version {v}", "tc.vr.kind.release": "Version {v}", "tc.vr.kind.revision": "Revision {r}",
      "tc.vr.kind.state": "Gleicher elektrischer Inhalt wie Revision {r}", "tc.vr.project": "Projekt", "tc.vr.chain.ok": "Kette unverändert ({n} Revision(en))", "tc.vr.chain.bad": "Kette verändert",
      "tc.vr.proof": "Nachweis", "tc.vr.p.release_hash": "Fingerabdruck der Version", "tc.vr.p.revision_seal": "Siegel der Revision", "tc.vr.p.event_hash": "Ereignis", "tc.vr.p.event_links_release": "Ereignis mit der Version verknüpft", "tc.vr.p.known_here": "In dieser Datenbank bekannt",
      "tc.vr.also": "Versiegelt als {v}",
      "tc.err": "Fehler: {e}",
    },
    es: {
      "mod.trace.desc": "Trazabilidad: versiones selladas del esquema, huellas, verificación",
      "tbar.tagline.trace": "El hilo digital, del diseño al mantenimiento.",
      "tc.dock": "Trazabilidad", "tc.project": "Proyecto", "tc.noproject": "Ningún proyecto", "tc.needproject": "Importe o cree primero un proyecto en EtapX Schematic.",
      "tc.v.releases": "Versiones", "tc.v.verify": "Verificar",
      "tc.title.releases": "Versiones selladas del esquema", "tc.title.verify": "Verificar un documento",
      "tc.sub.releases": "Una versión congela una revisión del esquema, sellada por su huella. Los documentos de referencia se generan a partir de ella, byte a byte.",
      "tc.sub.verify": "Deposite un documento, un archivo de proyecto o una prueba, o escriba una huella (la forma corta impresa en los documentos).",
      "tc.side.versions": "Versiones del proyecto", "tc.side.none": "Ninguna versión sellada del esquema.",
      "tc.search": "Filtrar…", "tc.loading": "Cargando…", "tc.empty": "Nada que mostrar.",
      "tc.k.releases": "Versiones selladas", "tc.k.revisions": "Revisiones", "tc.k.last": "Última versión", "tc.k.integrity": "Integridad",
      "tc.int.ok": "Intacta", "tc.int.bad": "Alterada", "tc.int.unsealed": "{n} sin sellar", "tc.int.check": "Control completo", "tc.int.checking": "Control en curso…",
      "tc.int.done.ok": "Control completo: {n} revisión(es) verificada(s), ninguna alteración.", "tc.int.done.bad": "Control completo: {n} problema(s) detectado(s).",
      "tc.c.version": "Versión", "tc.c.revision": "Revisión", "tc.c.date": "Fecha", "tc.c.by": "Por", "tc.c.docs": "Documentos", "tc.c.status": "Estado",
      "tc.c.change": "Cambio", "tc.c.fp": "Huella", "tc.c.released": "Sellada",
      "tc.revs": "Revisiones validadas", "tc.revs.sub": "Las {n} últimas de {t}. Cada revisión está sellada y encadenada a la anterior.",
      "tc.head": "actual", "tc.backfilled": "recuperada", "tc.backfilled.tip": "Sellada a posteriori (revisión anterior a la introducción de las huellas): prueba el estado en la fecha de recuperación.",
      "tc.unsealed": "sin sellar", "tc.create": "creación",
      "tc.unsigned": "Sin firma", "tc.unanchored": "Sin anclaje", "tc.unsigned.tip": "La firma del validador llega con un lote posterior.", "tc.unanchored.tip": "El sellado de tiempo externo (RFC 3161) llega con un lote posterior.",
      "tc.publish": "Sellar una versión del esquema", "tc.publish.this": "Sellar", "tc.publish.title": "Sellar una versión del esquema",
      "tc.f.object": "Objeto", "tc.f.object.tip": "Código del conjunto entregado, p. ej. ARM-001", "tc.f.version": "Versión", "tc.f.revision": "Revisión", "tc.f.comment": "Comentario", "tc.f.user": "Validador",
      "tc.preview": "Vista previa", "tc.confirm": "Sellar", "tc.cancel": "Cancelar", "tc.close": "Cerrar",
      "tc.pv.intro": "Compruebe antes de sellar: la versión ya no podrá modificarse ni eliminarse.",
      "tc.pv.fp": "Huella de la revisión", "tc.pv.chain": "Cadena verificada: {n} revisión(es)", "tc.pv.docs": "{n} documento(s) de referencia", "tc.pv.drc": "Control de reglas: ningún error",
      "tc.pv.blocked": "{n} error(es) de reglas: corríjalos en EtapX Schematic antes de sellar.", "tc.pv.backfilled": "Revisión sellada a posteriori: la huella prueba el estado en la fecha de recuperación.",
      "tc.published": "Versión {v} sellada.",
      "tc.insp": "Inspector", "tc.insp.none": "Seleccione una versión.", "tc.right.close": "Cerrar el panel",
      "tc.d.checks": "Controles", "tc.d.release_hash": "Huella de la versión", "tc.d.event_hash": "Evento de sellado", "tc.d.revision_hash": "Vínculo con la revisión", "tc.d.chain": "Cadena de revisiones ({n})",
      "tc.d.fp": "Huellas", "tc.d.release": "Versión", "tc.d.revision": "Revisión", "tc.d.state": "Contenido eléctrico", "tc.d.layout": "Maquetación",
      "tc.d.docs": "Documentos de referencia", "tc.d.dl": "Descargar", "tc.d.proof": "Expediente de prueba", "tc.d.open": "Abrir el proyecto en EtapX Schematic",
      "tc.d.later": "{n} revisión(es) validada(s) desde esta versión.", "tc.d.ishead": "Esta versión es el estado actual del esquema.",
      "tc.d.sig": "Firmas", "tc.d.sig.none": "Ninguna (lote posterior)", "tc.d.anchor": "Anclaje", "tc.d.anchor.none": "Sin anclaje (lote posterior)", "tc.d.ruleset": "Reglas de control", "tc.d.comment": "Comentario",
      "tc.copy": "Copiar", "tc.copied": "Copiado.",
      "tc.vf.drop": "Deposite un archivo aquí o haga clic para elegirlo", "tc.vf.drop.sub": "Folio SVG, archivo de proyecto, expediente de prueba (.json)…", "tc.vf.or": "o",
      "tc.vf.text": "Huella o identificador", "tc.vf.text.ph": "p. ej. 41ab0c9e7d11, sha256:…, rel_…", "tc.vf.go": "Verificar",
      "tc.vr.ok": "Auténtico", "tc.vr.ok.sub": "Corresponde a {w}.", "tc.vr.none": "Desconocido", "tc.vr.none.sub": "Ninguna versión, documento ni revisión corresponde. Puede que el archivo se haya modificado.",
      "tc.vr.bad": "Alteración detectada", "tc.vr.bad.sub": "Existe una correspondencia, pero la cadena o la prueba ya no se verifican.",
      "tc.vr.input": "Archivo controlado", "tc.vr.kind.document": "Documento {n} de la versión {v}", "tc.vr.kind.release": "Versión {v}", "tc.vr.kind.revision": "Revisión {r}",
      "tc.vr.kind.state": "Mismo contenido eléctrico que la revisión {r}", "tc.vr.project": "Proyecto", "tc.vr.chain.ok": "Cadena intacta ({n} revisión(es))", "tc.vr.chain.bad": "Cadena alterada",
      "tc.vr.proof": "Prueba", "tc.vr.p.release_hash": "Huella de la versión", "tc.vr.p.revision_seal": "Sello de la revisión", "tc.vr.p.event_hash": "Evento", "tc.vr.p.event_links_release": "Evento vinculado a la versión", "tc.vr.p.known_here": "Conocida en esta base",
      "tc.vr.also": "Sellada como {v}",
      "tc.err": "Error: {e}",
    },
    it: {
      "mod.trace.desc": "Tracciabilità: versioni sigillate dello schema, impronte, verifica",
      "tbar.tagline.trace": "Il filo digitale, dalla progettazione alla manutenzione.",
      "tc.dock": "Tracciabilità", "tc.project": "Progetto", "tc.noproject": "Nessun progetto", "tc.needproject": "Importate o create prima un progetto in EtapX Schematic.",
      "tc.v.releases": "Versioni", "tc.v.verify": "Verifica",
      "tc.title.releases": "Versioni sigillate dello schema", "tc.title.verify": "Verificare un documento",
      "tc.sub.releases": "Una versione congela una revisione dello schema, sigillata dalla sua impronta. I documenti di riferimento ne sono generati in modo identico.",
      "tc.sub.verify": "Depositate un documento, un file di progetto o una prova, oppure digitate un'impronta (la forma breve stampata sui documenti).",
      "tc.side.versions": "Versioni del progetto", "tc.side.none": "Nessuna versione sigillata dello schema.",
      "tc.search": "Filtra…", "tc.loading": "Caricamento…", "tc.empty": "Niente da mostrare.",
      "tc.k.releases": "Versioni sigillate", "tc.k.revisions": "Revisioni", "tc.k.last": "Ultima versione", "tc.k.integrity": "Integrità",
      "tc.int.ok": "Integra", "tc.int.bad": "Alterata", "tc.int.unsealed": "{n} non sigillata/e", "tc.int.check": "Controllo completo", "tc.int.checking": "Controllo in corso…",
      "tc.int.done.ok": "Controllo completo: {n} revisione/i verificata/e, nessuna alterazione.", "tc.int.done.bad": "Controllo completo: {n} problema/i rilevato/i.",
      "tc.c.version": "Versione", "tc.c.revision": "Revisione", "tc.c.date": "Data", "tc.c.by": "Da", "tc.c.docs": "Documenti", "tc.c.status": "Stato",
      "tc.c.change": "Modifica", "tc.c.fp": "Impronta", "tc.c.released": "Sigillata",
      "tc.revs": "Revisioni convalidate", "tc.revs.sub": "Le ultime {n} su {t}. Ogni revisione è sigillata e concatenata alla precedente.",
      "tc.head": "attuale", "tc.backfilled": "recuperata", "tc.backfilled.tip": "Sigillata a posteriori (revisione precedente all'introduzione delle impronte): prova lo stato alla data del recupero.",
      "tc.unsealed": "non sigillata", "tc.create": "creazione",
      "tc.unsigned": "Non firmata", "tc.unanchored": "Non ancorata", "tc.unsigned.tip": "La firma del validatore arriva con un lotto successivo.", "tc.unanchored.tip": "La marcatura temporale esterna (RFC 3161) arriva con un lotto successivo.",
      "tc.publish": "Sigilla una versione dello schema", "tc.publish.this": "Sigilla", "tc.publish.title": "Sigilla una versione dello schema",
      "tc.f.object": "Oggetto", "tc.f.object.tip": "Sigla dell'insieme consegnato, ad es. ARM-001", "tc.f.version": "Versione", "tc.f.revision": "Revisione", "tc.f.comment": "Commento", "tc.f.user": "Validatore",
      "tc.preview": "Anteprima", "tc.confirm": "Sigilla", "tc.cancel": "Annulla", "tc.close": "Chiudi",
      "tc.pv.intro": "Verifica prima di sigillare: la versione non potrà più essere modificata né eliminata.",
      "tc.pv.fp": "Impronta della revisione", "tc.pv.chain": "Catena verificata: {n} revisione/i", "tc.pv.docs": "{n} documento/i di riferimento", "tc.pv.drc": "Controllo delle regole: nessun errore",
      "tc.pv.blocked": "{n} errore/i di regole: correggili in EtapX Schematic prima di sigillare.", "tc.pv.backfilled": "Revisione sigillata a posteriori: l'impronta prova lo stato alla data del recupero.",
      "tc.published": "Versione {v} sigillata.",
      "tc.insp": "Ispettore", "tc.insp.none": "Selezionate una versione.", "tc.right.close": "Chiudi il pannello",
      "tc.d.checks": "Controlli", "tc.d.release_hash": "Impronta della versione", "tc.d.event_hash": "Evento di sigillatura", "tc.d.revision_hash": "Legame con la revisione", "tc.d.chain": "Catena delle revisioni ({n})",
      "tc.d.fp": "Impronte", "tc.d.release": "Versione", "tc.d.revision": "Revisione", "tc.d.state": "Contenuto elettrico", "tc.d.layout": "Impaginazione",
      "tc.d.docs": "Documenti di riferimento", "tc.d.dl": "Scarica", "tc.d.proof": "Fascicolo di prova", "tc.d.open": "Apri il progetto in EtapX Schematic",
      "tc.d.later": "{n} revisione/i convalidata/e da questa versione.", "tc.d.ishead": "Questa versione è lo stato attuale dello schema.",
      "tc.d.sig": "Firme", "tc.d.sig.none": "Nessuna (lotto successivo)", "tc.d.anchor": "Ancoraggio", "tc.d.anchor.none": "Non ancorata (lotto successivo)", "tc.d.ruleset": "Regole di controllo", "tc.d.comment": "Commento",
      "tc.copy": "Copia", "tc.copied": "Copiato.",
      "tc.vf.drop": "Depositate un file qui o fate clic per sceglierlo", "tc.vf.drop.sub": "Foglio SVG, file di progetto, fascicolo di prova (.json)…", "tc.vf.or": "oppure",
      "tc.vf.text": "Impronta o identificativo", "tc.vf.text.ph": "ad es. 41ab0c9e7d11, sha256:…, rel_…", "tc.vf.go": "Verifica",
      "tc.vr.ok": "Autentico", "tc.vr.ok.sub": "Corrisponde a {w}.", "tc.vr.none": "Sconosciuto", "tc.vr.none.sub": "Nessuna versione, documento o revisione corrisponde. Il file potrebbe essere stato modificato.",
      "tc.vr.bad": "Alterazione rilevata", "tc.vr.bad.sub": "Esiste una corrispondenza, ma la catena o la prova non si verificano più.",
      "tc.vr.input": "File controllato", "tc.vr.kind.document": "Documento {n} della versione {v}", "tc.vr.kind.release": "Versione {v}", "tc.vr.kind.revision": "Revisione {r}",
      "tc.vr.kind.state": "Stesso contenuto elettrico della revisione {r}", "tc.vr.project": "Progetto", "tc.vr.chain.ok": "Catena integra ({n} revisione/i)", "tc.vr.chain.bad": "Catena alterata",
      "tc.vr.proof": "Prova", "tc.vr.p.release_hash": "Impronta della versione", "tc.vr.p.revision_seal": "Sigillo della revisione", "tc.vr.p.event_hash": "Evento", "tc.vr.p.event_links_release": "Evento legato alla versione", "tc.vr.p.known_here": "Nota a questo database",
      "tc.vr.also": "Sigillata come {v}",
      "tc.err": "Errore: {e}",
    },
    ja: {
      "mod.trace.desc": "トレーサビリティ：封印済み回路図バージョン、フィンガープリント、検証",
      "tbar.tagline.trace": "設計から保守までをつなぐデジタルスレッド。",
      "tc.dock": "トレーサビリティ", "tc.project": "プロジェクト", "tc.noproject": "プロジェクトなし", "tc.needproject": "まず EtapX Schematic でプロジェクトをインポートまたは作成してください。",
      "tc.v.releases": "バージョン", "tc.v.verify": "検証",
      "tc.title.releases": "封印済み回路図バージョン", "tc.title.verify": "文書を検証",
      "tc.sub.releases": "バージョンは回路図のリビジョンを固定し、そのフィンガープリントで封印します。参照文書はそこからバイト単位で同一に生成されます。",
      "tc.sub.verify": "文書、プロジェクトファイル、証明ファイルをドロップするか、フィンガープリント（文書に印刷された短縮形）を入力してください。",
      "tc.side.versions": "プロジェクトのバージョン", "tc.side.none": "封印済み回路図バージョンはありません。",
      "tc.search": "絞り込み…", "tc.loading": "読み込み中…", "tc.empty": "表示する項目がありません。",
      "tc.k.releases": "封印済みバージョン", "tc.k.revisions": "リビジョン", "tc.k.last": "最新バージョン", "tc.k.integrity": "完全性",
      "tc.int.ok": "改ざんなし", "tc.int.bad": "改ざんあり", "tc.int.unsealed": "未封印 {n} 件", "tc.int.check": "完全チェック", "tc.int.checking": "チェック中…",
      "tc.int.done.ok": "完全チェック：{n} 件のリビジョンを検証、改ざんなし。", "tc.int.done.bad": "完全チェック：{n} 件の問題を検出。",
      "tc.c.version": "バージョン", "tc.c.revision": "リビジョン", "tc.c.date": "日付", "tc.c.by": "担当", "tc.c.docs": "文書", "tc.c.status": "状態",
      "tc.c.change": "変更", "tc.c.fp": "フィンガープリント", "tc.c.released": "封印済み",
      "tc.revs": "確定済みリビジョン", "tc.revs.sub": "{t} 件中の最新 {n} 件。各リビジョンは封印され、前のリビジョンと連鎖しています。",
      "tc.head": "現在", "tc.backfilled": "後付け", "tc.backfilled.tip": "後から封印（フィンガープリント導入前のリビジョン）：後付け時点の状態を証明します。",
      "tc.unsealed": "未封印", "tc.create": "作成",
      "tc.unsigned": "未署名", "tc.unanchored": "未アンカー", "tc.unsigned.tip": "承認者の署名は後続のロットで提供されます。", "tc.unanchored.tip": "外部タイムスタンプ（RFC 3161）は後続のロットで提供されます。",
      "tc.publish": "回路図バージョンを封印", "tc.publish.this": "封印", "tc.publish.title": "回路図バージョンを封印",
      "tc.f.object": "対象", "tc.f.object.tip": "納入する組立品の記号（例：ARM-001）", "tc.f.version": "バージョン", "tc.f.revision": "リビジョン", "tc.f.comment": "コメント", "tc.f.user": "承認者",
      "tc.preview": "プレビュー", "tc.confirm": "封印", "tc.cancel": "キャンセル", "tc.close": "閉じる",
      "tc.pv.intro": "封印する前に確認してください：バージョンは変更も削除もできなくなります。",
      "tc.pv.fp": "リビジョンのフィンガープリント", "tc.pv.chain": "連鎖を検証済み：{n} 件のリビジョン", "tc.pv.docs": "参照文書 {n} 件", "tc.pv.drc": "ルールチェック：エラーなし",
      "tc.pv.blocked": "ルールエラー {n} 件：封印する前に EtapX Schematic で修正してください。", "tc.pv.backfilled": "後から封印されたリビジョン：フィンガープリントは後付け時点の状態を証明します。",
      "tc.published": "バージョン {v} を封印しました。",
      "tc.insp": "インスペクター", "tc.insp.none": "バージョンを選択してください。", "tc.right.close": "パネルを閉じる",
      "tc.d.checks": "チェック", "tc.d.release_hash": "バージョンのフィンガープリント", "tc.d.event_hash": "封印イベント", "tc.d.revision_hash": "リビジョンとの関連", "tc.d.chain": "リビジョンの連鎖（{n}）",
      "tc.d.fp": "フィンガープリント", "tc.d.release": "バージョン", "tc.d.revision": "リビジョン", "tc.d.state": "電気的内容", "tc.d.layout": "レイアウト",
      "tc.d.docs": "参照文書", "tc.d.dl": "ダウンロード", "tc.d.proof": "証明ファイル", "tc.d.open": "EtapX Schematic でプロジェクトを開く",
      "tc.d.later": "このバージョン以降に確定したリビジョン：{n} 件。", "tc.d.ishead": "このバージョンは回路図の現在の状態です。",
      "tc.d.sig": "署名", "tc.d.sig.none": "なし（後続ロット）", "tc.d.anchor": "アンカー", "tc.d.anchor.none": "未アンカー（後続ロット）", "tc.d.ruleset": "ルールセット", "tc.d.comment": "コメント",
      "tc.copy": "コピー", "tc.copied": "コピーしました。",
      "tc.vf.drop": "ここにファイルをドロップ、またはクリックして選択", "tc.vf.drop.sub": "SVG 図面、プロジェクトファイル、証明ファイル（.json）…", "tc.vf.or": "または",
      "tc.vf.text": "フィンガープリントまたは識別子", "tc.vf.text.ph": "例：41ab0c9e7d11、sha256:…、rel_…", "tc.vf.go": "検証",
      "tc.vr.ok": "真正", "tc.vr.ok.sub": "{w} と一致します。", "tc.vr.none": "不明", "tc.vr.none.sub": "一致するバージョン、文書、リビジョンはありません。ファイルが変更された可能性があります。",
      "tc.vr.bad": "改ざんを検出", "tc.vr.bad.sub": "一致する項目はありますが、連鎖または証明が検証できなくなっています。",
      "tc.vr.input": "チェックしたファイル", "tc.vr.kind.document": "バージョン {v} の文書 {n}", "tc.vr.kind.release": "バージョン {v}", "tc.vr.kind.revision": "リビジョン {r}",
      "tc.vr.kind.state": "リビジョン {r} と同じ電気的内容", "tc.vr.project": "プロジェクト", "tc.vr.chain.ok": "連鎖は改ざんなし（{n} 件のリビジョン）", "tc.vr.chain.bad": "連鎖が改ざんされています",
      "tc.vr.proof": "証明", "tc.vr.p.release_hash": "バージョンのフィンガープリント", "tc.vr.p.revision_seal": "リビジョンの封印", "tc.vr.p.event_hash": "イベント", "tc.vr.p.event_links_release": "バージョンに関連付けられたイベント", "tc.vr.p.known_here": "このデータベースに登録済み",
      "tc.vr.also": "{v} として封印済み",
      "tc.err": "エラー：{e}",
    },
    zh: {
      "mod.trace.desc": "可追溯性：已封存的原理图版本、指纹、验证",
      "tbar.tagline.trace": "从设计到维护的数字主线。",
      "tc.dock": "追溯", "tc.project": "项目", "tc.noproject": "无项目", "tc.needproject": "请先在 EtapX Schematic 中导入或创建项目。",
      "tc.v.releases": "版本", "tc.v.verify": "验证",
      "tc.title.releases": "已封存的原理图版本", "tc.title.verify": "验证文档",
      "tc.sub.releases": "版本冻结原理图的一个修订，并以其指纹封存。参考文档由其逐字节一致地生成。",
      "tc.sub.verify": "拖入文档、项目文件或证明文件，或输入指纹（文档上印的简短形式）。",
      "tc.side.versions": "项目的版本", "tc.side.none": "没有已封存的原理图版本。",
      "tc.search": "筛选…", "tc.loading": "加载中…", "tc.empty": "没有可显示的内容。",
      "tc.k.releases": "已封存版本", "tc.k.revisions": "修订", "tc.k.last": "最新版本", "tc.k.integrity": "完整性",
      "tc.int.ok": "完好", "tc.int.bad": "已篡改", "tc.int.unsealed": "{n} 个未封存", "tc.int.check": "完整检查", "tc.int.checking": "检查中…",
      "tc.int.done.ok": "完整检查：已验证 {n} 个修订，未发现篡改。", "tc.int.done.bad": "完整检查：发现 {n} 个问题。",
      "tc.c.version": "版本", "tc.c.revision": "修订", "tc.c.date": "日期", "tc.c.by": "人员", "tc.c.docs": "文档", "tc.c.status": "状态",
      "tc.c.change": "修改", "tc.c.fp": "指纹", "tc.c.released": "已封存",
      "tc.revs": "已提交修订", "tc.revs.sub": "共 {t} 个中的最近 {n} 个。每个修订均已封存并与上一个修订链接。",
      "tc.head": "当前", "tc.backfilled": "补封", "tc.backfilled.tip": "事后封存（引入指纹之前的修订）：证明补封日期时的状态。",
      "tc.unsealed": "未封存", "tc.create": "创建",
      "tc.unsigned": "未签名", "tc.unanchored": "未锚定", "tc.unsigned.tip": "审核人签名将在后续批次中提供。", "tc.unanchored.tip": "外部时间戳（RFC 3161）将在后续批次中提供。",
      "tc.publish": "封存原理图版本", "tc.publish.this": "封存", "tc.publish.title": "封存原理图版本",
      "tc.f.object": "对象", "tc.f.object.tip": "交付组件的代号，例如 ARM-001", "tc.f.version": "版本", "tc.f.revision": "修订", "tc.f.comment": "备注", "tc.f.user": "审核人",
      "tc.preview": "预览", "tc.confirm": "封存", "tc.cancel": "取消", "tc.close": "关闭",
      "tc.pv.intro": "封存前请检查：版本将无法再修改或删除。",
      "tc.pv.fp": "修订指纹", "tc.pv.chain": "链已验证：{n} 个修订", "tc.pv.docs": "{n} 个参考文档", "tc.pv.drc": "规则检查：无错误",
      "tc.pv.blocked": "{n} 个规则错误：封存前请在 EtapX Schematic 中更正。", "tc.pv.backfilled": "事后封存的修订：指纹证明补封日期时的状态。",
      "tc.published": "版本 {v} 已封存。",
      "tc.insp": "检查器", "tc.insp.none": "请选择一个版本。", "tc.right.close": "关闭面板",
      "tc.d.checks": "检查", "tc.d.release_hash": "版本指纹", "tc.d.event_hash": "封存事件", "tc.d.revision_hash": "与修订的关联", "tc.d.chain": "修订链（{n}）",
      "tc.d.fp": "指纹", "tc.d.release": "版本", "tc.d.revision": "修订", "tc.d.state": "电气内容", "tc.d.layout": "布局",
      "tc.d.docs": "参考文档", "tc.d.dl": "下载", "tc.d.proof": "证明文件", "tc.d.open": "在 EtapX Schematic 中打开项目",
      "tc.d.later": "此版本之后已提交 {n} 个修订。", "tc.d.ishead": "此版本即原理图的当前状态。",
      "tc.d.sig": "签名", "tc.d.sig.none": "无（后续批次）", "tc.d.anchor": "锚定", "tc.d.anchor.none": "未锚定（后续批次）", "tc.d.ruleset": "规则集", "tc.d.comment": "备注",
      "tc.copy": "复制", "tc.copied": "已复制。",
      "tc.vf.drop": "将文件拖到此处或点击选择", "tc.vf.drop.sub": "SVG 图纸、项目文件、证明文件（.json）…", "tc.vf.or": "或",
      "tc.vf.text": "指纹或标识符", "tc.vf.text.ph": "例如 41ab0c9e7d11、sha256:…、rel_…", "tc.vf.go": "验证",
      "tc.vr.ok": "真实", "tc.vr.ok.sub": "与 {w} 一致。", "tc.vr.none": "未知", "tc.vr.none.sub": "没有匹配的版本、文档或修订。文件可能已被修改。",
      "tc.vr.bad": "检测到篡改", "tc.vr.bad.sub": "存在匹配项，但链或证明已无法验证。",
      "tc.vr.input": "已检查的文件", "tc.vr.kind.document": "版本 {v} 的文档 {n}", "tc.vr.kind.release": "版本 {v}", "tc.vr.kind.revision": "修订 {r}",
      "tc.vr.kind.state": "与修订 {r} 的电气内容相同", "tc.vr.project": "项目", "tc.vr.chain.ok": "链完好（{n} 个修订）", "tc.vr.chain.bad": "链已被篡改",
      "tc.vr.proof": "证明", "tc.vr.p.release_hash": "版本指纹", "tc.vr.p.revision_seal": "修订封印", "tc.vr.p.event_hash": "事件", "tc.vr.p.event_links_release": "事件与版本关联", "tc.vr.p.known_here": "本数据库中已知",
      "tc.vr.also": "已封存为 {v}",
      "tc.err": "错误：{e}",
    },
  });
  if (typeof I18N !== "undefined") {
    for (const [lang, keys] of Object.entries(TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
  }

  // ---- icons (stroke = currentColor, like the other modules) --------------------------------
  const ICONS = {
    releases: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
    verify: '<path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    rev: '<circle cx="12" cy="12" r="3"/><path d="M12 3v6M12 15v6"/>',
    doc: '<path d="M7 3h7l4 4v14H7z"/><path d="M14 3v4h4M10 12h5M10 16h5"/>',
    dl: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    go: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    ok: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    bad: '<path d="M6 6l12 12M18 6L6 18"/>',
    copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
    up: '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
  };
  const icon = (k, cls) => `<svg class="${cls || "cat-ico"}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k] || ICONS.releases}</svg>`;
  const MOD_ICON = '<path d="M4 6h4v4H4zM16 14h4v4h-4zM10 10h4v4h-4z"/><path d="M8 8h2.5a1.5 1.5 0 0 1 1.5 1.5V10M14 14v.5a1.5 1.5 0 0 0 1.5 1.5H16"/>';

  // ---- the view, next to the other module views --------------------------------------------
  const view = document.createElement("section");
  view.id = "trace-view";
  view.hidden = true;
  const anchor = document.getElementById("manufacturing-view") || document.getElementById("insight-view") || document.getElementById("catalog-view");
  if (anchor) anchor.after(view); else document.body.appendChild(view);
  const $ = (id) => document.getElementById(id);
  view.innerHTML = `
  <nav class="cat-side dock-panel cat-dock tc-dock" aria-label="Trace">
    <header class="dock-head">
      <span class="dock-grip" aria-hidden="true">⋮⋮</span>
      <span class="dock-title" id="tc-dock-title"></span>
      <button class="dock-btn" data-act="collapse"><svg viewBox="0 0 16 16"><path d="M4 6l4 4 4-4"/></svg></button>
    </header>
    <div class="dock-body cat-dock-body">
      <div class="cat-project"><label><span id="tc-project-lbl"></span><select id="tc-project"></select></label></div>
      <div class="cat-tabs tc-tabs" role="tablist">
        <button type="button" class="cat-tab" data-tc-view="releases" role="tab"></button>
        <button type="button" class="cat-tab" data-tc-view="verify" role="tab"></button>
      </div>
      <input type="text" id="tc-search" class="palette-search">
      <h4 class="tc-side-h" id="tc-side-h"></h4>
      <ul id="tc-side-list" class="cat-categories"></ul>
    </div>
  </nav>
  <div class="col-splitter cat-split" data-split="side" role="separator" aria-orientation="vertical"></div>
  <div class="cat-main">
    <header class="cat-head cat-head-row">
      <div><h2 id="tc-title"></h2><p class="cat-sub" id="tc-sub"></p></div>
      <div class="tc-head-btns">
        <button type="button" class="tc-btn" id="tc-check">${icon("verify", "tc-btn-ico")}<span id="tc-check-lbl"></span></button>
        <button type="button" class="primary cat-new" id="tc-new">${icon("plus", "")}<span id="tc-new-lbl"></span></button>
      </div>
    </header>
    <div id="tc-stats" class="tc-stats"></div>
    <div id="tc-msg"></div>
    <div id="tc-body"></div>
  </div>
  <div class="col-splitter cat-split" data-split="detail" role="separator" aria-orientation="vertical"></div>
  <aside id="tc-right" class="tc-right" hidden>
    <div class="tc-rtabs" role="tablist">
      <button type="button" class="tc-rtab on" role="tab" id="tc-rtab-inspector" aria-selected="true"></button>
      <button type="button" class="cat-close" id="tc-right-close">×</button>
    </div>
    <div id="tc-detail" class="cat-detail tc-rpane"></div>
  </aside>`;

  const VIEWS = ["releases", "verify"];
  const VIEW_KEY = "electra.trace.view", COL_KEY = "electra.trace.cols", DOCK_KEY = "electra.trace.dock";
  const st = { projectId: null, projects: [], view: "releases", data: null, integrity: null, sel: null, detail: null, msg: null,
    rightOpen: false, collapsed: false, verifyResult: null, verifying: false, checking: false };
  try { const v = localStorage.getItem(VIEW_KEY); if (VIEWS.includes(v)) st.view = v; } catch (e) { /* default */ }
  try { st.collapsed = localStorage.getItem(DOCK_KEY) === "collapsed"; } catch (e) { /* open */ }

  // ---- resizable columns (same as Manufacturing) ------------------------------------------------
  const SPLITS = {
    side: { prop: "--tc-side-w", def: 260, min: 190, max: 520, col: () => view.querySelector(".tc-dock"), dir: 1 },
    detail: { prop: "--tc-right-w", def: 400, min: 300, max: 760, col: () => $("tc-right"), dir: -1 },
  };
  let colWidths = {};
  try { colWidths = JSON.parse(localStorage.getItem(COL_KEY) || "{}") || {}; } catch (e) { colWidths = {}; }
  const applyCol = (id, w) => (w == null ? view.style.removeProperty(SPLITS[id].prop) : view.style.setProperty(SPLITS[id].prop, w + "px"));
  const saveCols = () => { try { localStorage.setItem(COL_KEY, JSON.stringify(colWidths)); } catch (e) { /* this session only */ } };
  Object.keys(SPLITS).forEach((id) => { if (typeof colWidths[id] === "number") applyCol(id, colWidths[id]); });
  view.querySelectorAll(".cat-split").forEach((sp) => {
    const id = sp.dataset.split, s = SPLITS[id];
    sp.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      const startX = e.clientX, startW = s.col().getBoundingClientRect().width;
      sp.setPointerCapture(e.pointerId);
      sp.classList.add("active");
      document.body.classList.add("col-resizing");
      const move = (ev) => {
        colWidths[id] = Math.round(Math.max(s.min, Math.min(s.max, view.clientWidth - 320, startW + s.dir * (ev.clientX - startX))));
        applyCol(id, colWidths[id]);
      };
      const up = () => {
        sp.removeEventListener("pointermove", move); sp.removeEventListener("pointerup", up); sp.removeEventListener("pointercancel", up);
        sp.classList.remove("active"); document.body.classList.remove("col-resizing"); saveCols();
      };
      sp.addEventListener("pointermove", move); sp.addEventListener("pointerup", up); sp.addEventListener("pointercancel", up);
    });
    sp.addEventListener("dblclick", () => { delete colWidths[id]; applyCol(id, null); saveCols(); });
  });
  const panel = view.querySelector(".tc-dock");
  function applyDock() { panel.classList.toggle("collapsed", st.collapsed); }
  panel.querySelector('[data-act="collapse"]').addEventListener("click", () => {
    st.collapsed = !st.collapsed; applyDock();
    try { localStorage.setItem(DOCK_KEY, st.collapsed ? "collapsed" : "open"); } catch (e) { /* this session only */ }
  });
  applyDock();

  // ---- helpers -----------------------------------------------------------------------------------
  const errText = (r) => (r && r.errors && r.errors[0] ? r.errors[0].message : "error");
  const when = (ts) => (ts ? new Date(ts * 1000).toLocaleString() : "");
  const q = () => ($("tc-search").value || "").trim().toLowerCase();
  const matches = (...vals) => { const s = q(); return !s || vals.some((v) => String(v == null ? "" : v).toLowerCase().includes(s)); };
  const fp = (full, shortForm) => `<code class="tc-fp" title="${h(full || "")}">${h(shortForm || "—")}</code>`;
  const okIco = (ok) => `<span class="tc-chk ${ok ? "ok" : "bad"}">${icon(ok ? "ok" : "bad", "tc-chk-ico")}</span>`;
  async function api(method, path, body) {
    try {
      const res = await fetch(path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
      return await res.json();
    } catch (e) { return { ok: false, errors: [{ message: String(e) }] }; }
  }
  const currentUser = () => { try { return (window.electraIdentity && window.electraIdentity().name) || ""; } catch (e) { return ""; } };

  // ---- project explorer --------------------------------------------------------------------------
  async function loadProjects() {
    const r = await api("GET", "/trace/projects");
    st.projects = (r && r.projects) || [];
    if (!st.projectId || !st.projects.some((p) => p.id === st.projectId)) st.projectId = st.projects.length ? st.projects[0].id : null;
    renderProjects();
  }
  function renderProjects() {
    $("tc-project-lbl").textContent = tr("tc.project");
    const sel = $("tc-project");
    sel.innerHTML = st.projects.length
      ? st.projects.map((p) => `<option value="${h(p.id)}"${p.id === st.projectId ? " selected" : ""}>${h(p.title || p.id)}${p.releases ? ` (${p.releases})` : ""}</option>`).join("")
      : `<option value="">${h(tr("tc.noproject"))}</option>`;
    sel.disabled = !st.projects.length;
  }

  // ---- data ---------------------------------------------------------------------------------------
  const base = () => `/trace/projects/${encodeURIComponent(st.projectId)}`;
  async function reload() {
    if (!st.projectId) { st.data = null; st.integrity = null; render(); return; }
    st.data = null; render();
    const [o, i] = await Promise.all([api("GET", base()), api("GET", `${base()}/integrity`)]);
    st.data = o && o.ok ? o : { error: errText(o) };
    st.integrity = i && i.ok ? i.report : null;
    if (st.sel && !(st.data.releases || []).some((r) => r.id === st.sel)) { st.sel = null; st.detail = null; }
    render();
  }
  async function selectRelease(id) {
    st.sel = id; st.detail = null; st.rightOpen = true;
    render();
    const r = await api("GET", `/trace/releases/${encodeURIComponent(id)}`);
    if (st.sel !== id) return;
    st.detail = r && r.ok ? r : { error: errText(r) };
    renderDetail();
  }

  // ---- side panel ----------------------------------------------------------------------------------
  function renderSide() {
    $("tc-dock-title").textContent = tr("tc.dock");
    panel.querySelector('[data-act="collapse"]').title = tr("dock.collapse");
    view.querySelectorAll("[data-tc-view]").forEach((b) => {
      const v = b.dataset.tcView, on = v === st.view;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.title = tr("tc.title." + v);
      const n = v === "releases" && st.data && st.data.releases ? st.data.releases.length : "";
      b.innerHTML = `${h(tr("tc.v." + v))}<em>${h(n)}</em>`;
    });
    $("tc-search").placeholder = tr("tc.search");
    $("tc-search").hidden = st.view !== "releases";
    $("tc-side-h").textContent = tr("tc.side.versions");
    const rels = (st.data && st.data.releases) || [];
    $("tc-side-list").innerHTML = rels.length ? rels.map((r) => `<li><button type="button" class="cat-cat tc-rel${st.sel === r.id ? " on" : ""}" data-rel="${h(r.id)}">
        ${icon("releases")}<span><span class="tc-code">${h(r.label)}</span><small>${h(when(r.published_at))}</small></span><em>${h(r.short.slice(0, 6))}</em></button></li>`).join("")
      : `<li class="hint tc-side-none">${h(tr("tc.side.none"))}</li>`;
    $("tc-side-list").querySelectorAll("[data-rel]").forEach((b) => { b.onclick = () => selectRelease(b.dataset.rel); });
  }
  async function setView(v) {
    if (!VIEWS.includes(v)) return;
    st.view = v; st.msg = null;
    try { localStorage.setItem(VIEW_KEY, v); } catch (e) { /* this session only */ }
    render();
  }

  // ---- centre --------------------------------------------------------------------------------------
  const tile = (label, value, cls, tip) => `<div class="tc-tile${cls ? " " + cls : ""}"${tip ? ` title="${h(tip)}"` : ""}><strong>${h(value)}</strong><span>${h(label)}</span></div>`;
  function renderStats() {
    const box = $("tc-stats"), d = st.data;
    if (st.view !== "releases" || !d || d.error) { box.innerHTML = ""; return; }
    const integ = st.integrity;
    const unsealed = integ ? integ.problems.filter((p) => p.code === "UNSEALED").length : 0;
    const bad = integ ? integ.problems.length - unsealed : 0;
    const iv = !integ ? "…" : bad ? tr("tc.int.bad") : unsealed ? tr("tc.int.unsealed", { n: unsealed }) : tr("tc.int.ok");
    box.innerHTML = tile(tr("tc.k.releases"), d.releases.length) + tile(tr("tc.k.revisions"), d.revisions_total) +
      tile(tr("tc.k.last"), d.releases[0] ? d.releases[0].label : "—") +
      tile(tr("tc.k.integrity"), iv, !integ ? "" : bad ? "bad" : unsealed ? "warn" : "ok");
  }
  function renderMain() {
    const v = st.view;
    $("tc-title").textContent = tr("tc.title." + v);
    $("tc-sub").textContent = tr("tc.sub." + v);
    $("tc-new-lbl").textContent = tr("tc.publish");
    $("tc-check-lbl").textContent = st.checking ? tr("tc.int.checking") : tr("tc.int.check");
    $("tc-new").hidden = v !== "releases" || !st.projectId;
    $("tc-check").hidden = v !== "releases" || !st.projectId;
    $("tc-check").disabled = st.checking;
    $("tc-msg").innerHTML = st.msg ? `<div class="cat-msg ${st.msg.kind}" role="status">${h(st.msg.text)}</div>` : "";
    renderStats();
    const body = $("tc-body");
    if (v === "verify") { renderVerify(body); return; }
    if (!st.projectId) { body.innerHTML = `<div class="cat-empty">${icon("releases", "cat-empty-ico")}<p>${h(tr("tc.needproject"))}</p></div>`; return; }
    const d = st.data;
    if (!d) { body.innerHTML = `<p class="hint">${h(tr("tc.loading"))}</p>`; return; }
    if (d.error) { body.innerHTML = `<div class="cat-msg err">${h(tr("tc.err", { e: d.error }))}</div>`; return; }
    renderReleases(body, d);
  }
  const table = (head, rows) => rows.length
    ? `<div class="tc-table-wrap"><table class="tc-table"><thead><tr>${head.map((c) => `<th class="${c[1] || ""}">${h(c[0])}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`
    : `<p class="hint">${h(tr("tc.empty"))}</p>`;
  const statusChips = () => `<span class="cat-chip tc-pending" title="${h(tr("tc.unsigned.tip"))}">${h(tr("tc.unsigned"))}</span><span class="cat-chip tc-pending" title="${h(tr("tc.unanchored.tip"))}">${h(tr("tc.unanchored"))}</span>`;
  function renderReleases(body, d) {
    const rels = d.releases.filter((r) => matches(r.label, r.published_by, r.short, r.revision_short, r.comment));
    const relRows = rels.map((r) => `<tr class="tc-row${st.sel === r.id ? " on" : ""}" data-rel="${h(r.id)}">
        <td><strong class="tc-code">${h(r.label)}</strong>${r.comment ? `<small>${h(r.comment)}</small>` : ""}</td>
        <td>${fp(r.release_hash, r.short)}<small>${h(tr("tc.c.revision"))} ${fp(r.revision_hash, r.revision_short)}</small></td>
        <td>${h(when(r.published_at))}</td><td>${h(r.published_by)}</td><td class="num">${r.documents}</td><td>${statusChips()}</td></tr>`);
    const revRows = d.revisions.filter((r) => matches(r.short, r.tool, r.release)).map((r) => `<tr>
        <td>${h(when(r.created_at))}${r.head ? ` <span class="cat-chip tc-head">${h(tr("tc.head"))}</span>` : ""}</td>
        <td>${h(r.tool === "create" ? tr("tc.create") : r.tool || "—")}</td>
        <td>${r.sealed ? fp(r.revision_hash, r.short) : `<span class="tc-dim">${h(tr("tc.unsealed"))}</span>`}${r.backfilled ? ` <span class="cat-chip tc-backfilled" title="${h(tr("tc.backfilled.tip"))}">${h(tr("tc.backfilled"))}</span>` : ""}</td>
        <td>${r.release ? `<span class="cat-chip tc-rel-chip">${h(r.release)}</span>` : ""}</td>
        <td class="num">${r.release ? "" : `<button type="button" class="tc-btn tc-small" data-pub="${h(r.id)}">${h(tr("tc.publish.this"))}</button>`}</td></tr>`);
    body.innerHTML = table([[tr("tc.c.version")], [tr("tc.c.fp")], [tr("tc.c.date")], [tr("tc.c.by")], [tr("tc.c.docs"), "num"], [tr("tc.c.status")]], relRows) +
      `<h3 class="tc-h3">${h(tr("tc.revs"))}</h3><p class="cat-sub">${h(tr("tc.revs.sub", { n: d.revisions.length, t: d.revisions_total }))}</p>` +
      table([[tr("tc.c.date")], [tr("tc.c.change")], [tr("tc.c.fp")], [tr("tc.c.released")], ["", "num"]], revRows);
    body.querySelectorAll("tr[data-rel]").forEach((tr_) => { tr_.onclick = () => selectRelease(tr_.dataset.rel); });
    body.querySelectorAll("[data-pub]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); openPublish(b.dataset.pub); }; });
  }
  async function fullCheck() {
    if (!st.projectId || st.checking) return;
    st.checking = true; renderMain();
    const r = await api("GET", `${base()}/integrity?deep=1`);
    st.checking = false;
    if (!r || !r.ok) st.msg = { kind: "err", text: tr("tc.err", { e: errText(r) }) };
    else {
      st.integrity = r.report;
      st.msg = r.report.ok ? { kind: "ok", text: tr("tc.int.done.ok", { n: r.report.checked }) }
        : { kind: "err", text: tr("tc.int.done.bad", { n: r.report.problems.length }) + " " + r.report.problems.slice(0, 3).map((p) => `${p.code} (${p.revision_id})`).join(", ") };
    }
    render();
  }

  // ---- verification -------------------------------------------------------------------------------
  function renderVerify(body) {
    if (!body.querySelector("#tc-drop")) {
      body.innerHTML = `<div class="tc-verify">
        <label class="tc-drop" id="tc-drop" tabindex="0">${icon("up", "tc-drop-ico")}<strong id="tc-drop-t"></strong><span id="tc-drop-s"></span>
          <input type="file" id="tc-file" hidden></label>
        <div class="tc-or" id="tc-or"></div>
        <form class="tc-text" id="tc-text-form"><label><span id="tc-text-lbl"></span><input type="text" id="tc-text" autocomplete="off" spellcheck="false"></label>
          <button type="submit" class="primary" id="tc-go"></button></form>
        <div id="tc-vresult"></div></div>`;
      const drop = $("tc-drop"), file = $("tc-file");
      file.onchange = () => { if (file.files[0]) verifyFile(file.files[0]); file.value = ""; };
      drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
      drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
      drop.addEventListener("dragleave", () => drop.classList.remove("over"));
      drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); const f = e.dataTransfer.files[0]; if (f) verifyFile(f); });
      $("tc-text-form").onsubmit = (e) => { e.preventDefault(); const v = $("tc-text").value.trim(); if (v) runVerify({ text: v }); };
    }
    $("tc-drop-t").textContent = tr("tc.vf.drop");
    $("tc-drop-s").textContent = tr("tc.vf.drop.sub");
    $("tc-or").textContent = tr("tc.vf.or");
    $("tc-text-lbl").textContent = tr("tc.vf.text");
    $("tc-text").placeholder = tr("tc.vf.text.ph");
    $("tc-go").textContent = tr("tc.vf.go");
    renderVerifyResult();
  }
  function verifyFile(f) {
    const rd = new FileReader();
    rd.onload = () => { const s = String(rd.result || ""); runVerify({ data: s.slice(s.indexOf(",") + 1), name: f.name }); };
    rd.readAsDataURL(f);
  }
  async function runVerify(body) {
    st.verifying = true; st.verifyResult = null; renderVerifyResult();
    const r = await api("POST", "/trace/verify", body);
    st.verifying = false;
    st.verifyResult = r && r.ok ? r : { error: errText(r) };
    renderVerifyResult();
  }
  function matchTitle(m) {
    const v = m.release ? m.release.label : "";
    if (m.kind === "document") return tr("tc.vr.kind.document", { n: m.name, v });
    if (m.kind === "release") return tr("tc.vr.kind.release", { v });
    if (m.kind === "state") return tr("tc.vr.kind.state", { r: m.revision_short || m.revision_id });
    return tr("tc.vr.kind.revision", { r: m.revision_short || m.revision_id });
  }
  function renderVerifyResult() {
    const box = $("tc-vresult");
    if (!box) return;
    const r = st.verifyResult;
    if (st.verifying) { box.innerHTML = `<p class="hint">${h(tr("tc.loading"))}</p>`; return; }
    if (!r) { box.innerHTML = ""; return; }
    if (r.error) { box.innerHTML = `<div class="cat-msg err">${h(tr("tc.err", { e: r.error }))}</div>`; return; }
    const kind = r.ok ? "ok" : r.found ? "bad" : "none";
    const first = r.matches[0];
    const sub = kind === "ok" ? tr("tc.vr.ok.sub", { w: matchTitle(first) }) : tr("tc.vr." + kind + ".sub");
    const inp = r.input || {};
    const inputLine = inp.kind === "text" ? `<code>${h(inp.text)}</code>` : `${h(inp.name || "")} · ${fp(inp.content_hash, inp.short)}`;
    const proof = r.proof ? `<h4>${h(tr("tc.vr.proof"))}</h4><ul class="tc-checks">${Object.entries(r.proof.checks).map(([k, ok]) => `<li>${okIco(ok)}<span>${h(tr("tc.vr.p." + k))}</span></li>`).join("")}</ul>` : "";
    const ms = r.matches.map((m) => {
      const chain = m.chain ? `<li>${okIco(m.chain.ok)}<span>${h(m.chain.ok ? tr("tc.vr.chain.ok", { n: m.chain.checked }) : tr("tc.vr.chain.bad"))}</span></li>` : "";
      const also = (m.releases || []).map((x) => `<span class="cat-chip tc-rel-chip">${h(tr("tc.vr.also", { v: x.label }))}</span>`).join("");
      const rel = m.release;
      return `<div class="tc-match">
        <div class="tc-match-h">${icon(m.kind === "document" ? "doc" : m.kind === "release" ? "releases" : "rev", "tc-row-ico")}<strong>${h(matchTitle(m))}</strong>${also}</div>
        <dl class="tc-dl">${m.project_title ? `<dt>${h(tr("tc.vr.project"))}</dt><dd>${h(m.project_title)}</dd>` : ""}
          ${rel ? `<dt>${h(tr("tc.c.date"))}</dt><dd>${h(when(rel.published_at))}${rel.published_by ? " · " + h(rel.published_by) : ""}</dd>
          <dt>${h(tr("tc.d.release"))}</dt><dd>${fp(rel.release_hash, rel.short)}</dd>` : ""}
          ${m.revision_id ? `<dt>${h(tr("tc.d.revision"))}</dt><dd>${fp("", m.revision_short)} <small>${h(when(m.revision_created_at))}</small></dd>` : ""}</dl>
        <ul class="tc-checks">${chain}</ul>
        ${rel ? `<button type="button" class="tc-btn tc-small" data-open-rel="${h(rel.id)}" data-pid="${h(rel.project_id)}">${h(tr("tc.insp"))}</button>` : ""}</div>`;
    }).join("");
    box.innerHTML = `<div class="tc-verdict ${kind}">${icon(kind === "ok" ? "ok" : "bad", "tc-verdict-ico")}<div><strong>${h(tr("tc.vr." + kind))}</strong><p>${h(sub)}</p></div></div>
      <p class="tc-input"><span>${h(tr("tc.vr.input"))}</span> ${inputLine}</p>${proof}${ms}
      <ul class="tc-checks tc-pend"><li><span class="tc-dim">${h(tr("tc.d.sig"))} : ${h(tr("tc.d.sig.none"))}</span></li><li><span class="tc-dim">${h(tr("tc.d.anchor"))} : ${h(tr("tc.d.anchor.none"))}</span></li></ul>`;
    box.querySelectorAll("[data-open-rel]").forEach((b) => {
      b.onclick = async () => {
        if (b.dataset.pid && b.dataset.pid !== st.projectId && st.projects.some((p) => p.id === b.dataset.pid)) { st.projectId = b.dataset.pid; renderProjects(); }
        st.view = "releases";
        await reload();
        selectRelease(b.dataset.openRel);
      };
    });
  }

  // ---- publish (modal: preview, then confirmation) -------------------------------------------------
  function closeModal() { const m = $("fn-backdrop"); if (m) m.remove(); }
  function openPublish(revisionId) {
    const d = st.data;
    if (!d || d.error) return;
    closeModal();
    const revs = d.revisions.filter((r) => !r.release || r.id === revisionId);
    const pick = revisionId || d.project.head_revision_id;
    const opts = revs.map((r) => `<option value="${h(r.id)}"${r.id === pick ? " selected" : ""}>${h(when(r.created_at))} · ${h(r.short || r.id)}${r.head ? " · " + h(tr("tc.head")) : ""}</option>`).join("");
    const bd = document.createElement("div");
    bd.id = "fn-backdrop";
    bd.innerHTML = `<div class="modal fn-modal tc-modal" role="dialog" aria-modal="true" aria-labelledby="fn-title">
      <h3 id="fn-title">${h(tr("tc.publish.title"))}</h3>
      <div class="tc-form">
        <label title="${h(tr("tc.f.object.tip"))}">${h(tr("tc.f.object"))}<input type="text" id="tc-p-obj" maxlength="60" list="tc-p-objs" value="${h(d.default_object_code)}"></label>
        <datalist id="tc-p-objs">${d.objects.map((o) => `<option value="${h(o)}">`).join("")}</datalist>
        <label>${h(tr("tc.f.version"))}<input type="text" id="tc-p-ver" maxlength="40" value="${h(d.next_version_label)}"></label>
        <label class="wide">${h(tr("tc.f.revision"))}<select id="tc-p-rev">${opts}</select></label>
        <label class="wide">${h(tr("tc.f.user"))}<input type="text" id="tc-p-user" maxlength="200" value="${h(currentUser())}"></label>
        <label class="wide">${h(tr("tc.f.comment"))}<textarea id="tc-p-comment" rows="2" maxlength="2000"></textarea></label>
      </div>
      <div id="tc-p-preview"></div>
      <div class="cat-msg err" id="fn-error" hidden></div>
      <div class="modal-actions"><button type="button" id="fn-cancel">${h(tr("tc.cancel"))}</button>
        <button type="button" id="tc-p-prev">${h(tr("tc.preview"))}</button>
        <button type="button" class="primary" id="fn-ok" disabled>${h(tr("tc.confirm"))}</button></div></div>`;
    document.body.appendChild(bd);
    const err = (m) => { const el = bd.querySelector("#fn-error"); el.hidden = !m; el.textContent = m || ""; };
    const form = () => ({ object_code: bd.querySelector("#tc-p-obj").value, version_label: bd.querySelector("#tc-p-ver").value,
      revision_id: bd.querySelector("#tc-p-rev").value, user: bd.querySelector("#tc-p-user").value, comment: bd.querySelector("#tc-p-comment").value });
    let previewed = null;
    const invalidate = () => { previewed = null; bd.querySelector("#fn-ok").disabled = true; bd.querySelector("#tc-p-preview").innerHTML = ""; };
    bd.querySelectorAll("input, select, textarea").forEach((el) => el.addEventListener("input", invalidate));
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    bd.querySelector("#fn-cancel").onclick = closeModal;
    bd.querySelector("#tc-p-prev").onclick = async () => {
      err(null);
      const f = form();
      const r = await api("POST", `${base()}/releases`, f);
      if (!r || !r.ok) { err(tr("tc.err", { e: errText(r) })); return; }
      const pv = r.preview;
      const lines = [`<li>${okIco(true)}<span>${h(tr("tc.pv.fp"))} ${fp(pv.revision_hash, pv.short)}</span></li>`,
        `<li>${okIco(true)}<span>${h(tr("tc.pv.chain", { n: pv.chain_checked }))}</span></li>`,
        `<li>${okIco(!r.blocked)}<span>${h(r.blocked ? tr("tc.pv.blocked", { n: pv.drc_errors.length }) : tr("tc.pv.drc"))}</span></li>`,
        `<li>${okIco(true)}<span>${h(tr("tc.pv.docs", { n: pv.documents.length }))}</span></li>`];
      bd.querySelector("#tc-p-preview").innerHTML = `<div class="tc-preview"><p class="cat-sub">${h(tr("tc.pv.intro"))}</p><ul class="tc-checks">${lines.join("")}</ul>
        ${pv.backfilled ? `<p class="hint">${h(tr("tc.pv.backfilled"))}</p>` : ""}
        ${r.blocked ? `<ul class="tc-drc">${pv.drc_errors.slice(0, 8).map((e) => `<li>${h(e.message)}</li>`).join("")}</ul>` : ""}</div>`;
      previewed = r.blocked ? null : f;
      bd.querySelector("#fn-ok").disabled = !previewed;
    };
    bd.querySelector("#fn-ok").onclick = async () => {
      if (!previewed) return;
      err(null);
      const r = await api("POST", `${base()}/releases`, Object.assign({}, previewed, { confirm: true }));
      if (!r || !r.ok || !r.published) { err(tr("tc.err", { e: errText(r) })); return; }
      closeModal();
      st.msg = { kind: "ok", text: tr("tc.published", { v: r.release.label }) };
      await loadProjects();
      await reload();
      selectRelease(r.release.id);
    };
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); });
    bd.querySelector("#tc-p-obj").focus();
  }

  // ---- inspector ----------------------------------------------------------------------------------
  function renderRight() {
    $("tc-right").hidden = !st.rightOpen;
    view.classList.toggle("right-on", st.rightOpen);
    $("tc-rtab-inspector").textContent = tr("tc.insp");
    $("tc-right-close").title = tr("tc.right.close");
    $("tc-right-close").setAttribute("aria-label", tr("tc.right.close"));
  }
  function renderDetail() {
    renderRight();
    const box = $("tc-detail"), d = st.detail;
    if (!st.sel) { box.innerHTML = `<div class="tc-empty-insp">${icon("releases", "cat-empty-ico")}<p class="hint">${h(tr("tc.insp.none"))}</p></div>`; return; }
    if (!d) { box.innerHTML = `<p class="hint tc-pad">${h(tr("tc.loading"))}</p>`; return; }
    if (d.error) { box.innerHTML = `<div class="cat-msg err">${h(tr("tc.err", { e: d.error }))}</div>`; return; }
    const r = d.release, hd = d.header, rid = encodeURIComponent(r.id);
    const checks = [["release_hash", d.checks.release_hash], ["event_hash", d.checks.event_hash], ["revision_hash", d.checks.revision_hash],
      ["chain", d.checks.chain]].map(([k, ok]) => `<li>${okIco(ok)}<span>${h(tr("tc.d." + k, { n: d.chain.checked }))}</span></li>`).join("");
    const docs = hd.documents.map((doc) => `<li><a href="/trace/releases/${rid}/documents/${doc.n}" download>${icon("doc", "tc-row-ico")}<span>${h(doc.name)}</span></a>
        <code class="tc-fp" title="${h(doc.content_hash)}">${h(doc.content_hash.slice(7, 19))}</code></li>`).join("");
    const fpRow = (label, full) => `<dt>${h(label)}</dt><dd><code class="tc-fp-full">${h(full || "—")}</code>${full ? `<button type="button" class="tc-copy" data-copy="${h(full)}" title="${h(tr("tc.copy"))}">${icon("copy", "tc-copy-ico")}</button>` : ""}</dd>`;
    box.innerHTML = `
      <div class="cat-detail-head"><span class="cat-card-ico">${icon("releases", "cat-card-svg")}</span>
        <div><h3 class="tc-code">${h(r.label)}</h3><div class="cat-detail-badges">${d.ok ? `<span class="cat-badge tc-ok">${h(tr("tc.int.ok"))}</span>` : `<span class="cat-badge tc-bad">${h(tr("tc.int.bad"))}</span>`}${statusChips()}</div></div><span></span></div>
      <p class="cat-desc">${h(when(r.published_at))}${r.published_by ? " · " + h(r.published_by) : ""}</p>
      ${r.comment ? `<p class="cat-desc"><strong>${h(tr("tc.d.comment"))} :</strong> ${h(r.comment)}</p>` : ""}
      <div class="cat-msg ${d.is_head ? "ok" : "warn"}">${h(d.is_head ? tr("tc.d.ishead") : tr("tc.d.later", { n: d.later_revisions }))}</div>
      <h4>${h(tr("tc.d.checks"))}</h4><ul class="tc-checks">${checks}</ul>
      <h4>${h(tr("tc.d.fp"))}</h4>
      <dl class="tc-dl tc-fps">${fpRow(tr("tc.d.release"), r.release_hash)}${fpRow(tr("tc.d.revision"), r.revision_hash)}
        ${fpRow(tr("tc.d.state"), hd.revision.state_root)}${fpRow(tr("tc.d.layout"), hd.revision.layout_root)}
        <dt>${h(tr("tc.d.ruleset"))}</dt><dd>${h(hd.drc.ruleset_version || "—")} <code class="tc-fp">${h((hd.drc.ruleset_hash || "").slice(7, 19))}</code></dd>
        <dt>${h(tr("tc.d.sig"))}</dt><dd class="tc-dim">${h(tr("tc.d.sig.none"))}</dd>
        <dt>${h(tr("tc.d.anchor"))}</dt><dd class="tc-dim">${h(tr("tc.d.anchor.none"))}</dd></dl>
      <h4>${h(tr("tc.d.docs"))}</h4><ul class="tc-docs">${docs}</ul>
      <div class="cat-actions"><a class="tc-btn" href="/trace/releases/${rid}/proof" download>${icon("dl", "tc-btn-ico")}<span>${h(tr("tc.d.proof"))}</span></a>
        <button type="button" class="tc-btn" id="tc-open-design">${icon("go", "tc-btn-ico")}<span>${h(tr("tc.d.open"))}</span></button></div>`;
    box.querySelectorAll("[data-copy]").forEach((b) => {
      b.onclick = async () => { try { await navigator.clipboard.writeText(b.dataset.copy); b.classList.add("done"); b.title = tr("tc.copied"); } catch (e) { /* no clipboard */ } };
    });
    $("tc-open-design").onclick = () => { if (window.electraSetModule) window.electraSetModule("design"); };
  }

  function render() { renderSide(); renderMain(); renderDetail(); }

  // ---- entry point (called by the module switcher) ------------------------------------------
  async function enter(projectId) {
    if (projectId) st.projectId = projectId;
    await loadProjects();
    render();
    await reload();
  }
  function leave() { closeModal(); }
  window.electraTrace = { enter, projectId: () => st.projectId, setView, selectRelease, reload, verify: runVerify,
    state: () => ({ view: st.view, projectId: st.projectId, sel: st.sel, msg: st.msg, data: st.data, detail: st.detail,
      integrity: st.integrity, verifyResult: st.verifyResult, rightOpen: st.rightOpen }) };
  if (window.electraRegisterModule) {
    window.electraRegisterModule({
      id: "trace", name: "EtapX Trace", desc: "mod.trace.desc", tagline: "tbar.tagline.trace",
      viewId: "trace-view", enter, leave, projectId: () => st.projectId, icon: MOD_ICON,
    });
  }

  view.querySelectorAll("[data-tc-view]").forEach((b) => { b.addEventListener("click", () => setView(b.dataset.tcView)); });
  $("tc-right-close").addEventListener("click", () => { st.rightOpen = false; renderRight(); });
  $("tc-new").addEventListener("click", () => openPublish(null));
  $("tc-check").addEventListener("click", fullCheck);
  $("tc-project").addEventListener("change", async (e) => {
    st.projectId = e.target.value || null;
    st.sel = null; st.detail = null; st.msg = null;
    await reload();
  });
  $("tc-search").addEventListener("input", () => { renderSide(); renderMain(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !view.hidden) closeModal(); });
  if (typeof onLanguageChange === "function") onLanguageChange(() => { if (!view.hidden) { renderProjects(); render(); } });

  (function injectStyles() {
    const css = document.createElement("style");
    css.textContent = `
body[data-module="trace"] #toolbar, body[data-module="trace"] > main { display: none; }
body[data-module="trace"] .prefs-menu .pref-row:has(#pref-junction), body[data-module="trace"] #dock-reset { display: none; }
#trace-view { flex: 1; min-height: 0; position: relative; display: grid; background: var(--bg);
  grid-template-columns: var(--tc-side-w, 260px) 0 minmax(0, 1fr) 0 0; }
#trace-view[hidden] { display: none; }
#trace-view.right-on { grid-template-columns: var(--tc-side-w, 260px) 0 minmax(0, 1fr) 0 var(--tc-right-w, 400px); }
:root[data-theme="etap"] #trace-view { background: transparent; }
#trace-view .tc-dock { grid-column: 1; grid-row: 1; }
#trace-view .cat-split[data-split="side"] { grid-column: 2; grid-row: 1; }
#trace-view .cat-main { grid-column: 3; grid-row: 1; }
#trace-view .cat-split[data-split="detail"] { grid-column: 4; grid-row: 1; }
#trace-view .tc-right { grid-column: 5; grid-row: 1; }
#trace-view .cat-split { width: 10px; margin: 0 -5px; position: relative; z-index: 3; cursor: col-resize; }
#trace-view .cat-split::before { content: ""; position: absolute; top: 50%; left: 2px; width: 6px; height: 36px; margin-top: -18px;
  border-radius: 3px; background: var(--panel); border: 1px solid var(--line); box-sizing: border-box;
  background-image: radial-gradient(circle, var(--ink-soft) 1px, transparent 1.3px); background-size: 4px 6px; background-position: center; background-repeat: repeat-y; z-index: 1; }
#trace-view .cat-split:hover::before, #trace-view .cat-split.active::before { border-color: var(--accent); }
#trace-view:not(.right-on) .cat-split[data-split="detail"] { display: none; }
#trace-view .cat-dock { padding: 0; gap: 0; overflow: hidden; }
#trace-view .cat-dock .cat-dock-body { flex: 1; display: flex; flex-direction: column; gap: 10px; padding: 12px; overflow-y: auto; }
#trace-view .cat-dock.collapsed .cat-dock-body { display: none; }
#trace-view .cat-dock.collapsed { align-self: start; }
#trace-view .tc-tabs { grid-template-columns: 1fr 1fr; }
#trace-view .cat-project select { width: 100%; }
#trace-view .tc-side-h { margin: 6px 0 0; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--ink-soft); }
#trace-view .tc-rel > span { display: flex; flex-direction: column; min-width: 0; }
#trace-view .tc-rel small { font-size: 11px; color: var(--ink-soft); }
#trace-view .tc-rel em { font-family: Consolas, "SFMono-Regular", monospace; font-size: 11px; }
#trace-view .tc-side-none { padding: 4px 2px; list-style: none; }
#trace-view .tc-code { font-family: Consolas, "SFMono-Regular", monospace; }
#trace-view .tc-right { display: flex; flex-direction: column; min-width: 0; min-height: 0; border-left: 1px solid var(--line); background: var(--panel); overflow: hidden; }
#trace-view .tc-right[hidden] { display: none; }
#trace-view .tc-rtabs { display: flex; align-items: flex-end; gap: 2px; padding: 0 4px; border-bottom: 1px solid var(--line); flex: none; }
#trace-view .tc-rtab { padding: 9px 10px 7px; border: none; border-bottom: 2px solid var(--accent); background: none; color: var(--ink); font: inherit; font-size: 13px; font-weight: 600; }
#trace-view .tc-rtabs .cat-close { margin: 0 0 4px auto; align-self: center; }
#trace-view .tc-rpane { flex: 1; min-height: 0; }
#trace-view .tc-right .cat-detail { display: block; border-left: none; overflow-y: auto; }
#trace-view .tc-empty-insp { text-align: center; padding: 48px 16px; }
#trace-view .tc-pad { padding: 16px; }
:root[data-theme="etap"] #trace-view .tc-right { background: #0b0b0b; border-color: #1c1c1c; }
:root[data-theme="etap"] #trace-view .tc-rtabs { border-bottom-color: #262626; }
:root[data-theme="etap"] #trace-view .tc-rtab { color: #fff; border-bottom-color: var(--etap-red); font-weight: 700; }
#trace-view .cat-head-row { flex-wrap: wrap; }
#trace-view .cat-head-row > div:first-child { flex: 1 1 260px; min-width: 0; }
#trace-view .tc-head-btns { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; flex: none; }
#trace-view .tc-head-btns [hidden] { display: none; }
#trace-view .tc-btn, .tc-modal .tc-btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--field); color: var(--ink); cursor: pointer; font: inherit; font-weight: 600; text-decoration: none; }
#trace-view .tc-btn:hover { background: var(--hover); }
#trace-view .tc-btn:disabled { opacity: .6; cursor: default; }
#trace-view .tc-btn.tc-small { padding: 3px 9px; font-size: 12px; }
#trace-view .tc-btn-ico { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }
#trace-view .tc-stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; margin: 0 0 14px; }
#trace-view .tc-stats:empty { display: none; }
#trace-view .tc-tile { display: flex; flex-direction: column; gap: 2px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
#trace-view .tc-tile strong { font-size: 20px; font-variant-numeric: tabular-nums; }
#trace-view .tc-tile span { font-size: 11.5px; color: var(--ink-soft); }
#trace-view .tc-tile.ok strong { color: var(--ok, #2e7d32); }
#trace-view .tc-tile.warn strong { color: var(--warn, #b7791f); }
#trace-view .tc-tile.bad strong { color: var(--error, #c0392b); }
#trace-view .tc-h3 { margin: 22px 0 2px; font-size: 15px; }
#trace-view .tc-table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); margin-top: 8px; }
#trace-view .tc-table { width: 100%; border-collapse: collapse; font-size: 13px; }
#trace-view .tc-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); font-weight: 600;
  padding: 9px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; position: sticky; top: 0; background: var(--panel); }
#trace-view .tc-table td { padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
#trace-view .tc-table tbody tr:last-child td { border-bottom: none; }
#trace-view .tc-table td small { display: block; font-size: 11px; color: var(--ink-soft); margin-top: 2px; }
#trace-view .tc-table .num { text-align: right; white-space: nowrap; }
#trace-view tr.tc-row { cursor: pointer; }
#trace-view tr.tc-row:hover td { background: var(--hover); }
#trace-view tr.tc-row.on td { background: var(--accent-soft, var(--hover)); }
#trace-view .tc-fp { font-family: Consolas, "SFMono-Regular", monospace; font-size: 12px; padding: 0 5px; border: 1px solid var(--line); border-radius: 4px; background: var(--field); }
#trace-view .tc-fp-full { font-family: Consolas, "SFMono-Regular", monospace; font-size: 11px; word-break: break-all; }
#trace-view .tc-dim { color: var(--ink-soft); font-style: italic; }
#trace-view .cat-chip { margin-right: 4px; }
#trace-view .cat-chip.tc-pending { color: var(--ink-soft); border-style: dashed; }
#trace-view .cat-chip.tc-head { color: var(--accent); border-color: var(--accent); }
#trace-view .cat-chip.tc-backfilled { color: var(--warn, #b7791f); border-color: currentColor; }
#trace-view .cat-chip.tc-rel-chip { font-family: Consolas, "SFMono-Regular", monospace; border-color: var(--ok, #2e7d32); }
#trace-view .cat-badge.tc-ok { background: #e7f3ec; color: #17663a; border-color: #9fd0b3; }
#trace-view .cat-badge.tc-bad { background: #fdecea; color: #a12a1c; border-color: #f0b0a8; }
:root[data-theme="dark"] #trace-view .cat-badge.tc-ok, :root[data-theme="etap"] #trace-view .cat-badge.tc-ok { background: #12321f; color: #8fe0ad; border-color: #2b6a43; }
:root[data-theme="dark"] #trace-view .cat-badge.tc-bad, :root[data-theme="etap"] #trace-view .cat-badge.tc-bad { background: #3a1410; color: #f3a297; border-color: #7a2a20; }
#trace-view .tc-checks, .tc-modal .tc-checks { list-style: none; margin: 0 0 10px; padding: 0; display: flex; flex-direction: column; gap: 6px; font-size: 13px; }
#trace-view .tc-checks li, .tc-modal .tc-checks li { display: flex; align-items: center; gap: 8px; }
.tc-chk { display: inline-flex; width: 18px; height: 18px; border-radius: 50%; align-items: center; justify-content: center; flex: none; }
.tc-chk.ok { background: #e7f3ec; color: #17663a; } .tc-chk.bad { background: #fdecea; color: #a12a1c; }
.tc-chk-ico { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 2.6; stroke-linecap: round; stroke-linejoin: round; }
#trace-view .tc-dl { display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 6px 12px; margin: 0 0 10px; font-size: 12.5px; }
#trace-view .tc-dl dt { color: var(--ink-soft); }
#trace-view .tc-dl dd { margin: 0; display: flex; align-items: flex-start; gap: 6px; min-width: 0; }
#trace-view .tc-copy { flex: none; padding: 2px; border: 1px solid transparent; border-radius: 4px; background: none; color: var(--ink-soft); cursor: pointer; }
#trace-view .tc-copy:hover, #trace-view .tc-copy.done { color: var(--accent); border-color: var(--accent); }
#trace-view .tc-copy-ico { width: 13px; height: 13px; fill: none; stroke: currentColor; stroke-width: 1.8; }
#trace-view .tc-docs { list-style: none; margin: 0 0 12px; padding: 0; display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }
#trace-view .tc-docs li { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
#trace-view .tc-docs a { display: inline-flex; align-items: center; gap: 6px; color: var(--ink); text-decoration: none; min-width: 0; }
#trace-view .tc-docs a span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#trace-view .tc-docs a:hover { color: var(--accent); }
#trace-view .tc-row-ico { width: 15px; height: 15px; fill: none; stroke: var(--accent); stroke-width: 1.8; flex: none; }
#trace-view .cat-detail h4 { margin: 16px 0 8px; }
#trace-view .tc-verify { max-width: 760px; display: flex; flex-direction: column; gap: 14px; }
#trace-view .tc-drop { display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 28px 16px; border: 2px dashed var(--line); border-radius: 12px;
  background: var(--panel); cursor: pointer; text-align: center; }
#trace-view .tc-drop:hover, #trace-view .tc-drop.over, #trace-view .tc-drop:focus { border-color: var(--accent); outline: none; }
#trace-view .tc-drop span { font-size: 12px; color: var(--ink-soft); }
#trace-view .tc-drop-ico { width: 30px; height: 30px; fill: none; stroke: var(--accent); stroke-width: 1.6; }
#trace-view .tc-or { text-align: center; font-size: 12px; color: var(--ink-soft); }
#trace-view .tc-text { display: flex; gap: 8px; align-items: flex-end; }
#trace-view .tc-text label { flex: 1; display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--ink-soft); }
#trace-view .tc-text input { padding: 7px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: 13px Consolas, "SFMono-Regular", monospace; }
#trace-view .tc-verdict { display: flex; gap: 12px; align-items: center; padding: 14px 16px; border-radius: 12px; border: 1px solid var(--line); }
#trace-view .tc-verdict strong { font-size: 18px; }
#trace-view .tc-verdict p { margin: 2px 0 0; font-size: 13px; }
#trace-view .tc-verdict.ok { background: #e7f3ec; border-color: #9fd0b3; color: #17663a; }
#trace-view .tc-verdict.bad { background: #fdecea; border-color: #f0b0a8; color: #a12a1c; }
#trace-view .tc-verdict.none { background: var(--field); color: var(--ink); }
:root[data-theme="dark"] #trace-view .tc-verdict.ok, :root[data-theme="etap"] #trace-view .tc-verdict.ok { background: #12321f; color: #8fe0ad; border-color: #2b6a43; }
:root[data-theme="dark"] #trace-view .tc-verdict.bad, :root[data-theme="etap"] #trace-view .tc-verdict.bad { background: #3a1410; color: #f3a297; border-color: #7a2a20; }
#trace-view .tc-verdict-ico { width: 30px; height: 30px; fill: none; stroke: currentColor; stroke-width: 2.4; flex: none; }
#trace-view .tc-input { font-size: 12.5px; margin: 10px 0; }
#trace-view .tc-input > span { color: var(--ink-soft); margin-right: 6px; }
#trace-view .tc-match { padding: 12px 14px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); margin: 10px 0; }
#trace-view .tc-match-h { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }
#trace-view .tc-pend { margin-top: 12px; }
.tc-modal .tc-form { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 12px; }
.tc-modal .tc-form label { display: flex; flex-direction: column; gap: 4px; font-size: 12px; }
.tc-modal .tc-form label.wide { grid-column: 1 / -1; }
.tc-modal .tc-form input, .tc-modal .tc-form select, .tc-modal .tc-form textarea { padding: 6px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 13px; }
.tc-modal .tc-preview { margin-top: 12px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--field); }
.tc-modal .tc-preview .tc-fp { font-family: Consolas, "SFMono-Regular", monospace; font-size: 12px; }
.tc-modal .tc-drc { margin: 6px 0 0; padding-left: 18px; font-size: 12px; color: var(--error, #c0392b); }
@media (max-width: 900px) {
  #trace-view, #trace-view.right-on { grid-template-columns: 1fr; grid-auto-rows: auto; overflow-y: auto; }
  #trace-view > * { grid-column: auto !important; grid-row: auto !important; }
  #trace-view .cat-split { display: none; }
  #trace-view .tc-right { height: 70vh; }
}
`;
    document.head.appendChild(css);
  })();
})();
