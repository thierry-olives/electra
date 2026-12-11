"use strict";
/* EtapX Manufacturing — what the workshop needs to build the cabinets of a project, an entry of
 * the module switcher of the title bar (EtapX Schematic | Catalog | Data Warehouse | 3DInsight |
 * Manage | Manufacturing).
 *
 * Same UI / UX as EtapX Data Warehouse (warehouse_module.js), same CSS classes:
 *   - the side panel (collapsible, resizable): the project explorer, the four views
 *     -- Nomenclature de fabrication, Liste de câblage, Étiquettes, Ordres de fabrication --
 *     and the locations (+) of the project: choosing one filters every view;
 *   - the centre: totals, the view's own controls and its table (or the order cards);
 *     "Exporter CSV" downloads the view as shown;
 *   - the right panel: "Inspecteur" (a manufacturing order: fields, steps, status, what it
 *     covers, "schéma modifié" + resync) and the etap AI assistant docked here (it reads the
 *     views with get_manufacturing).
 * Everything is read from the schematic (the head revision): this module never changes it;
 * corrections are made in EtapX Schematic. Only the orders and the settings (default wire
 * length per location, location prefix on device labels) are stored by this module.
 * API: /manufacturing/projects/{id}/... and /manufacturing/orders/{id} (manufacturing.py).
 *
 * Uses app.js globals: getJSON, postJSON, goToEntity, esc; catalog_module.js:
 * window.electraSetModule / electraRegisterModule; assistant.js: #panel-assistant,
 * window.aiHost, window.aiUseProject.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));

  // ---- labels (7 languages; English is the fallback of t()) ------------------------------
  const TXT = {
    fr: {
      "mod.manufacturing.desc": "Fabrication : nomenclature, câblage, étiquettes, ordres de fabrication",
      "tbar.tagline.manufacturing": "Préparation de la fabrication des armoires, assistée par l’IA.",
      "mf.dock": "Fabrication", "mf.project": "Projet", "mf.noproject": "Aucun projet", "mf.needproject": "Importez ou créez d'abord un projet dans EtapX Schematic.",
      "mf.v.bom": "Nomenclature", "mf.v.wiring": "Câblage", "mf.v.labels": "Étiquettes", "mf.v.orders": "Ordres",
      "mf.title.bom": "Nomenclature de fabrication", "mf.title.wiring": "Liste de câblage", "mf.title.labels": "Étiquettes", "mf.title.orders": "Ordres de fabrication",
      "mf.sub.bom": "Une ligne par article et par localisation, quantités additionnées. Lu dans le schéma : les corrections se font dans EtapX Schematic.",
      "mf.sub.wiring": "Fil par fil : origine, destination, section, embouts et longueur à couper.",
      "mf.sub.labels": "Repères de fils, de bornes et d'appareils à imprimer.",
      "mf.sub.orders": "Un ordre de fabrication par armoire : étapes, avancement, statut et suivi des modifications du schéma.",
      "mf.locs": "Localisations", "mf.loc.all": "Toutes", "mf.loc.none": "(sans localisation)", "mf.loc.counts": "{d} app. · {w} fils",
      "mf.search": "Filtrer…", "mf.export": "Exporter CSV", "mf.print": "Imprimer", "mf.loading": "Chargement…", "mf.empty": "Rien à afficher.",
      "mf.k.lines": "Lignes", "mf.k.qty": "Articles", "mf.k.missing": "Sans référence", "mf.k.locs": "Localisations",
      "mf.k.wires": "Fils", "mf.k.unnumbered": "Sans numéro", "mf.k.nosection": "Sans section", "mf.k.leaving": "Sortent de l'armoire", "mf.k.length": "À couper (m)",
      "mf.k.total": "Étiquettes", "mf.k.wire": "Fils", "mf.k.terminal": "Bornes", "mf.k.device": "Appareils",
      "mf.k.orders": "Ordres", "mf.k.todo": "À faire", "mf.k.in_progress": "En cours", "mf.k.checked": "Contrôlés", "mf.k.stale": "Schéma modifié",
      "mf.c.qty": "Qté", "mf.c.manufacturer": "Fabricant", "mf.c.reference": "Référence", "mf.c.designation": "Désignation", "mf.c.supplier": "Fournisseur", "mf.c.labels": "Repères",
      "mf.c.num": "N°", "mf.c.from": "De", "mf.c.to": "Vers", "mf.c.ferrule": "Embout", "mf.c.section": "Section", "mf.c.color": "Couleur", "mf.c.cable": "Câble", "mf.c.length": "Long. (m)", "mf.c.folio": "Folio",
      "mf.c.kind": "Type", "mf.c.loc": "Localisation", "mf.c.text": "Texte", "mf.c.count": "Qté",
      "mf.missing.tip": "Sans référence fabricant : ne peut pas être commandé tel quel", "mf.leaving.tip": "Sort de l'armoire (bornier ou câble)",
      "mf.unnumbered": "sans n°", "mf.goto": "Ouvrir dans EtapX Schematic",
      "mf.ferrules": "Embouts", "mf.twin": "double",
      "mf.len": "Longueur par défaut (m)", "mf.len.tip": "Pour les fils qui restent dans cette localisation", "mf.len.pick": "Choisissez une localisation pour indiquer une longueur de fil par défaut.", "mf.len.save": "Appliquer", "mf.len.saved": "Longueur enregistrée.",
      "mf.lk.wire": "Fils", "mf.lk.terminal": "Bornes", "mf.lk.device": "Appareils", "mf.prefix": "Préfixer par la localisation (+CAB1-K1)",
      "mf.print.title": "Étiquettes — {p}",
      "mf.new": "Ordre de fabrication", "mf.new.title": "Nouvel ordre de fabrication",
      "mf.f.location": "Localisation", "mf.f.title": "Intitulé", "mf.f.title.ph": "ex. Armoire de commande pompes", "mf.f.assignee": "Responsable", "mf.f.due": "Échéance", "mf.f.comment": "Commentaire", "mf.f.status": "Statut",
      "mf.create": "Créer", "mf.cancel": "Annuler", "mf.save": "Enregistrer", "mf.saved": "Ordre enregistré.", "mf.created": "Ordre {n} créé.",
      "mf.st.todo": "À faire", "mf.st.in_progress": "En cours", "mf.st.checked": "Contrôlé",
      "mf.step.assembly": "Montage mécanique", "mf.step.wiring": "Câblage", "mf.step.marking": "Repérage", "mf.step.test": "Contrôle",
      "mf.steps": "Étapes", "mf.progress": "{p} %", "mf.due": "Échéance {d}", "mf.late": "en retard",
      "mf.stale": "Schéma modifié", "mf.stale.long": "Le schéma a changé depuis la création de cet ordre. Vérifiez les changements, puis prenez en compte la nouvelle révision.",
      "mf.resync": "Prendre en compte la révision", "mf.resynced": "Révision prise en compte.",
      "mf.scope": "Ce que couvre l'ordre", "mf.scope.val": "{l} ligne(s) de nomenclature · {w} fil(s) · {t} étiquette(s)",
      "mf.history": "Historique", "mf.h.created": "Créé", "mf.h.status": "Statut : {v}", "mf.h.resync": "Révision prise en compte",
      "mf.del": "Supprimer", "mf.del.ask": "Supprimer l'ordre {n} ? Le schéma n'est pas modifié.", "mf.deleted": "Ordre {n} supprimé.",
      "mf.orders.none": "Aucun ordre de fabrication. Créez-en un par armoire.",
      "mf.insp": "Inspecteur", "mf.insp.none": "Sélectionnez un ordre de fabrication.", "mf.right.close": "Fermer le panneau",
      "mf.ai": "Assistant IA etap", "mf.ai.welcome": "Bonjour ! Je lis la nomenclature de fabrication, la liste de câblage, les étiquettes et les ordres de fabrication de ce projet. Demandez-moi par exemple les embouts d'une armoire, les lignes sans référence ou l'avancement des ordres.",
      "mf.ai.ph": "Ex. : Combien d'embouts doubles pour +CAB1 ?",
      "mf.ai.sug.sum": "Résume l'état de la fabrication", "mf.ai.sug.ferrules": "Quels embouts faut-il prévoir ?", "mf.ai.sug.missing": "Quelles lignes n'ont pas de référence ?", "mf.ai.sug.orders": "Où en sont les ordres de fabrication ?",
      "mf.err": "Erreur : {e}",
    },
    en: {
      "mod.manufacturing.desc": "Manufacturing: BOM, wiring, labels, manufacturing orders",
      "tbar.tagline.manufacturing": "Cabinet build preparation, AI-assisted.",
      "mf.dock": "Manufacturing", "mf.project": "Project", "mf.noproject": "No project", "mf.needproject": "Import or create a project in EtapX Schematic first.",
      "mf.v.bom": "BOM", "mf.v.wiring": "Wiring", "mf.v.labels": "Labels", "mf.v.orders": "Orders",
      "mf.title.bom": "Manufacturing bill of materials", "mf.title.wiring": "Wiring list", "mf.title.labels": "Labels", "mf.title.orders": "Manufacturing orders",
      "mf.sub.bom": "One line per part and per location, quantities summed. Read from the schematic: corrections are made in EtapX Schematic.",
      "mf.sub.wiring": "Wire by wire: from, to, section, ferrules and cut length.",
      "mf.sub.labels": "Wire, terminal and device markers to print.",
      "mf.sub.orders": "One manufacturing order per cabinet: steps, progress, status and schematic change tracking.",
      "mf.locs": "Locations", "mf.loc.all": "All", "mf.loc.none": "(no location)", "mf.loc.counts": "{d} dev. · {w} wires",
      "mf.search": "Filter…", "mf.export": "Export CSV", "mf.print": "Print", "mf.loading": "Loading…", "mf.empty": "Nothing to show.",
      "mf.k.lines": "Lines", "mf.k.qty": "Parts", "mf.k.missing": "No reference", "mf.k.locs": "Locations",
      "mf.k.wires": "Wires", "mf.k.unnumbered": "No number", "mf.k.nosection": "No section", "mf.k.leaving": "Leave the cabinet", "mf.k.length": "To cut (m)",
      "mf.k.total": "Labels", "mf.k.wire": "Wires", "mf.k.terminal": "Terminals", "mf.k.device": "Devices",
      "mf.k.orders": "Orders", "mf.k.todo": "To do", "mf.k.in_progress": "In progress", "mf.k.checked": "Checked", "mf.k.stale": "Schematic changed",
      "mf.c.qty": "Qty", "mf.c.manufacturer": "Manufacturer", "mf.c.reference": "Reference", "mf.c.designation": "Designation", "mf.c.supplier": "Supplier", "mf.c.labels": "Labels",
      "mf.c.num": "No.", "mf.c.from": "From", "mf.c.to": "To", "mf.c.ferrule": "Ferrule", "mf.c.section": "Section", "mf.c.color": "Colour", "mf.c.cable": "Cable", "mf.c.length": "Len. (m)", "mf.c.folio": "Folio",
      "mf.c.kind": "Kind", "mf.c.loc": "Location", "mf.c.text": "Text", "mf.c.count": "Qty",
      "mf.missing.tip": "No manufacturer reference: cannot be ordered as is", "mf.leaving.tip": "Leaves the cabinet (terminal strip or cable)",
      "mf.unnumbered": "no no.", "mf.goto": "Open in EtapX Schematic",
      "mf.ferrules": "Ferrules", "mf.twin": "twin",
      "mf.len": "Default length (m)", "mf.len.tip": "For the wires that stay inside this location", "mf.len.pick": "Choose a location to set a default wire length.", "mf.len.save": "Apply", "mf.len.saved": "Length saved.",
      "mf.lk.wire": "Wires", "mf.lk.terminal": "Terminals", "mf.lk.device": "Devices", "mf.prefix": "Prefix with location (+CAB1-K1)",
      "mf.print.title": "Labels — {p}",
      "mf.new": "Manufacturing order", "mf.new.title": "New manufacturing order",
      "mf.f.location": "Location", "mf.f.title": "Title", "mf.f.title.ph": "e.g. Pump control cabinet", "mf.f.assignee": "Assignee", "mf.f.due": "Due date", "mf.f.comment": "Comment", "mf.f.status": "Status",
      "mf.create": "Create", "mf.cancel": "Cancel", "mf.save": "Save", "mf.saved": "Order saved.", "mf.created": "Order {n} created.",
      "mf.st.todo": "To do", "mf.st.in_progress": "In progress", "mf.st.checked": "Checked",
      "mf.step.assembly": "Mechanical assembly", "mf.step.wiring": "Wiring", "mf.step.marking": "Marking", "mf.step.test": "Test",
      "mf.steps": "Steps", "mf.progress": "{p} %", "mf.due": "Due {d}", "mf.late": "late",
      "mf.stale": "Schematic changed", "mf.stale.long": "The schematic changed since this order was created. Review the changes, then take the new revision into account.",
      "mf.resync": "Take the revision into account", "mf.resynced": "Revision taken into account.",
      "mf.scope": "What the order covers", "mf.scope.val": "{l} BOM line(s) · {w} wire(s) · {t} label(s)",
      "mf.history": "History", "mf.h.created": "Created", "mf.h.status": "Status: {v}", "mf.h.resync": "Revision taken into account",
      "mf.del": "Delete", "mf.del.ask": "Delete order {n}? The schematic is not changed.", "mf.deleted": "Order {n} deleted.",
      "mf.orders.none": "No manufacturing order. Create one per cabinet.",
      "mf.insp": "Inspector", "mf.insp.none": "Select a manufacturing order.", "mf.right.close": "Close the panel",
      "mf.ai": "etap AI assistant", "mf.ai.welcome": "Hello! I read this project's manufacturing BOM, wiring list, labels and manufacturing orders. Ask me for instance about a cabinet's ferrules, the lines without a reference or the progress of the orders.",
      "mf.ai.ph": "e.g. How many twin ferrules for +CAB1?",
      "mf.ai.sug.sum": "Summarise the manufacturing status", "mf.ai.sug.ferrules": "Which ferrules are needed?", "mf.ai.sug.missing": "Which lines have no reference?", "mf.ai.sug.orders": "How are the manufacturing orders going?",
      "mf.err": "Error: {e}",
    },
  };
  Object.assign(TXT, {
    de: {
      "mod.manufacturing.desc": "Fertigung: Stückliste, Verdrahtung, Etiketten, Fertigungsaufträge",
      "tbar.tagline.manufacturing": "Vorbereitung des Schaltschrankbaus, KI-gestützt.",
      "mf.dock": "Fertigung", "mf.project": "Projekt", "mf.noproject": "Kein Projekt", "mf.needproject": "Importieren oder erstellen Sie zuerst ein Projekt in EtapX Schematic.",
      "mf.v.bom": "Stückliste", "mf.v.wiring": "Verdrahtung", "mf.v.labels": "Etiketten", "mf.v.orders": "Aufträge",
      "mf.title.bom": "Fertigungsstückliste", "mf.title.wiring": "Verdrahtungsliste", "mf.title.labels": "Etiketten", "mf.title.orders": "Fertigungsaufträge",
      "mf.sub.bom": "Eine Zeile pro Artikel und Ort, Mengen summiert. Aus dem Schaltplan gelesen: Korrekturen erfolgen in EtapX Schematic.",
      "mf.sub.wiring": "Ader für Ader: von, nach, Querschnitt, Aderendhülsen und Schnittlänge.",
      "mf.sub.labels": "Ader-, Klemmen- und Gerätekennzeichnungen zum Drucken.",
      "mf.sub.orders": "Ein Fertigungsauftrag pro Schrank: Schritte, Fortschritt, Status und Verfolgung von Schaltplanänderungen.",
      "mf.locs": "Orte", "mf.loc.all": "Alle", "mf.loc.none": "(ohne Ort)", "mf.loc.counts": "{d} Ger. · {w} Adern",
      "mf.search": "Filtern…", "mf.export": "CSV exportieren", "mf.print": "Drucken", "mf.loading": "Laden…", "mf.empty": "Nichts anzuzeigen.",
      "mf.k.lines": "Zeilen", "mf.k.qty": "Artikel", "mf.k.missing": "Ohne Bestellnr.", "mf.k.locs": "Orte",
      "mf.k.wires": "Adern", "mf.k.unnumbered": "Ohne Nummer", "mf.k.nosection": "Ohne Querschnitt", "mf.k.leaving": "Verlassen den Schrank", "mf.k.length": "Zu schneiden (m)",
      "mf.k.total": "Etiketten", "mf.k.wire": "Adern", "mf.k.terminal": "Klemmen", "mf.k.device": "Geräte",
      "mf.k.orders": "Aufträge", "mf.k.todo": "Offen", "mf.k.in_progress": "In Arbeit", "mf.k.checked": "Geprüft", "mf.k.stale": "Schaltplan geändert",
      "mf.c.qty": "Menge", "mf.c.manufacturer": "Hersteller", "mf.c.reference": "Bestellnr.", "mf.c.designation": "Bezeichnung", "mf.c.supplier": "Lieferant", "mf.c.labels": "BMK",
      "mf.c.num": "Nr.", "mf.c.from": "Von", "mf.c.to": "Nach", "mf.c.ferrule": "Hülse", "mf.c.section": "Querschnitt", "mf.c.color": "Farbe", "mf.c.cable": "Kabel", "mf.c.length": "Länge (m)", "mf.c.folio": "Blatt",
      "mf.c.kind": "Art", "mf.c.loc": "Ort", "mf.c.text": "Text", "mf.c.count": "Menge",
      "mf.missing.tip": "Ohne Hersteller-Bestellnummer: so nicht bestellbar", "mf.leaving.tip": "Verlässt den Schrank (Klemmleiste oder Kabel)",
      "mf.unnumbered": "o. Nr.", "mf.goto": "In EtapX Schematic öffnen",
      "mf.ferrules": "Aderendhülsen", "mf.twin": "Zwilling",
      "mf.len": "Standardlänge (m)", "mf.len.tip": "Für Adern, die in diesem Ort bleiben", "mf.len.pick": "Wählen Sie einen Ort, um eine Standard-Aderlänge festzulegen.", "mf.len.save": "Übernehmen", "mf.len.saved": "Länge gespeichert.",
      "mf.lk.wire": "Adern", "mf.lk.terminal": "Klemmen", "mf.lk.device": "Geräte", "mf.prefix": "Ort voranstellen (+CAB1-K1)",
      "mf.print.title": "Etiketten — {p}",
      "mf.new": "Fertigungsauftrag", "mf.new.title": "Neuer Fertigungsauftrag",
      "mf.f.location": "Ort", "mf.f.title": "Titel", "mf.f.title.ph": "z. B. Steuerschrank Pumpen", "mf.f.assignee": "Verantwortlich", "mf.f.due": "Fällig", "mf.f.comment": "Kommentar", "mf.f.status": "Status",
      "mf.create": "Erstellen", "mf.cancel": "Abbrechen", "mf.save": "Speichern", "mf.saved": "Auftrag gespeichert.", "mf.created": "Auftrag {n} erstellt.",
      "mf.st.todo": "Offen", "mf.st.in_progress": "In Arbeit", "mf.st.checked": "Geprüft",
      "mf.step.assembly": "Mechanische Montage", "mf.step.wiring": "Verdrahtung", "mf.step.marking": "Kennzeichnung", "mf.step.test": "Prüfung",
      "mf.steps": "Schritte", "mf.progress": "{p} %", "mf.due": "Fällig {d}", "mf.late": "überfällig",
      "mf.stale": "Schaltplan geändert", "mf.stale.long": "Der Schaltplan wurde seit der Erstellung dieses Auftrags geändert. Prüfen Sie die Änderungen und übernehmen Sie dann die neue Revision.",
      "mf.resync": "Revision übernehmen", "mf.resynced": "Revision übernommen.",
      "mf.scope": "Umfang des Auftrags", "mf.scope.val": "{l} Stücklistenzeile(n) · {w} Ader(n) · {t} Etikett(en)",
      "mf.history": "Verlauf", "mf.h.created": "Erstellt", "mf.h.status": "Status: {v}", "mf.h.resync": "Revision übernommen",
      "mf.del": "Löschen", "mf.del.ask": "Auftrag {n} löschen? Der Schaltplan wird nicht geändert.", "mf.deleted": "Auftrag {n} gelöscht.",
      "mf.orders.none": "Kein Fertigungsauftrag. Legen Sie einen pro Schrank an.",
      "mf.insp": "Inspektor", "mf.insp.none": "Wählen Sie einen Fertigungsauftrag.", "mf.right.close": "Bereich schließen",
      "mf.ai": "etap KI-Assistent", "mf.ai.welcome": "Hallo! Ich lese die Fertigungsstückliste, die Verdrahtungsliste, die Etiketten und die Fertigungsaufträge dieses Projekts. Fragen Sie mich z. B. nach den Aderendhülsen eines Schranks, Zeilen ohne Bestellnummer oder dem Fortschritt der Aufträge.",
      "mf.ai.ph": "z. B. Wie viele Zwillingshülsen für +CAB1?",
      "mf.ai.sug.sum": "Fasse den Fertigungsstand zusammen", "mf.ai.sug.ferrules": "Welche Aderendhülsen werden benötigt?", "mf.ai.sug.missing": "Welche Zeilen haben keine Bestellnummer?", "mf.ai.sug.orders": "Wie stehen die Fertigungsaufträge?",
      "mf.err": "Fehler: {e}",
    },
    es: {
      "mod.manufacturing.desc": "Fabricación: lista de materiales, cableado, etiquetas, órdenes de fabricación",
      "tbar.tagline.manufacturing": "Preparación de la fabricación de armarios, asistida por IA.",
      "mf.dock": "Fabricación", "mf.project": "Proyecto", "mf.noproject": "Ningún proyecto", "mf.needproject": "Importe o cree primero un proyecto en EtapX Schematic.",
      "mf.v.bom": "Materiales", "mf.v.wiring": "Cableado", "mf.v.labels": "Etiquetas", "mf.v.orders": "Órdenes",
      "mf.title.bom": "Lista de materiales de fabricación", "mf.title.wiring": "Lista de cableado", "mf.title.labels": "Etiquetas", "mf.title.orders": "Órdenes de fabricación",
      "mf.sub.bom": "Una línea por artículo y ubicación, cantidades sumadas. Leído del esquema: las correcciones se hacen en EtapX Schematic.",
      "mf.sub.wiring": "Hilo a hilo: origen, destino, sección, punteras y longitud de corte.",
      "mf.sub.labels": "Marcadores de hilos, bornes y aparatos para imprimir.",
      "mf.sub.orders": "Una orden de fabricación por armario: pasos, avance, estado y seguimiento de los cambios del esquema.",
      "mf.locs": "Ubicaciones", "mf.loc.all": "Todas", "mf.loc.none": "(sin ubicación)", "mf.loc.counts": "{d} ap. · {w} hilos",
      "mf.search": "Filtrar…", "mf.export": "Exportar CSV", "mf.print": "Imprimir", "mf.loading": "Cargando…", "mf.empty": "Nada que mostrar.",
      "mf.k.lines": "Líneas", "mf.k.qty": "Artículos", "mf.k.missing": "Sin referencia", "mf.k.locs": "Ubicaciones",
      "mf.k.wires": "Hilos", "mf.k.unnumbered": "Sin número", "mf.k.nosection": "Sin sección", "mf.k.leaving": "Salen del armario", "mf.k.length": "A cortar (m)",
      "mf.k.total": "Etiquetas", "mf.k.wire": "Hilos", "mf.k.terminal": "Bornes", "mf.k.device": "Aparatos",
      "mf.k.orders": "Órdenes", "mf.k.todo": "Pendientes", "mf.k.in_progress": "En curso", "mf.k.checked": "Verificadas", "mf.k.stale": "Esquema modificado",
      "mf.c.qty": "Cant.", "mf.c.manufacturer": "Fabricante", "mf.c.reference": "Referencia", "mf.c.designation": "Designación", "mf.c.supplier": "Proveedor", "mf.c.labels": "Marcas",
      "mf.c.num": "N.º", "mf.c.from": "De", "mf.c.to": "A", "mf.c.ferrule": "Puntera", "mf.c.section": "Sección", "mf.c.color": "Color", "mf.c.cable": "Cable", "mf.c.length": "Long. (m)", "mf.c.folio": "Folio",
      "mf.c.kind": "Tipo", "mf.c.loc": "Ubicación", "mf.c.text": "Texto", "mf.c.count": "Cant.",
      "mf.missing.tip": "Sin referencia del fabricante: no se puede pedir tal cual", "mf.leaving.tip": "Sale del armario (regleta o cable)",
      "mf.unnumbered": "sin n.º", "mf.goto": "Abrir en EtapX Schematic",
      "mf.ferrules": "Punteras", "mf.twin": "doble",
      "mf.len": "Longitud por defecto (m)", "mf.len.tip": "Para los hilos que permanecen en esta ubicación", "mf.len.pick": "Elija una ubicación para indicar una longitud de hilo por defecto.", "mf.len.save": "Aplicar", "mf.len.saved": "Longitud guardada.",
      "mf.lk.wire": "Hilos", "mf.lk.terminal": "Bornes", "mf.lk.device": "Aparatos", "mf.prefix": "Anteponer la ubicación (+CAB1-K1)",
      "mf.print.title": "Etiquetas — {p}",
      "mf.new": "Orden de fabricación", "mf.new.title": "Nueva orden de fabricación",
      "mf.f.location": "Ubicación", "mf.f.title": "Título", "mf.f.title.ph": "p. ej. Armario de control de bombas", "mf.f.assignee": "Responsable", "mf.f.due": "Vencimiento", "mf.f.comment": "Comentario", "mf.f.status": "Estado",
      "mf.create": "Crear", "mf.cancel": "Cancelar", "mf.save": "Guardar", "mf.saved": "Orden guardada.", "mf.created": "Orden {n} creada.",
      "mf.st.todo": "Pendiente", "mf.st.in_progress": "En curso", "mf.st.checked": "Verificada",
      "mf.step.assembly": "Montaje mecánico", "mf.step.wiring": "Cableado", "mf.step.marking": "Marcado", "mf.step.test": "Verificación",
      "mf.steps": "Pasos", "mf.progress": "{p} %", "mf.due": "Vence {d}", "mf.late": "con retraso",
      "mf.stale": "Esquema modificado", "mf.stale.long": "El esquema ha cambiado desde la creación de esta orden. Revise los cambios y luego tenga en cuenta la nueva revisión.",
      "mf.resync": "Tener en cuenta la revisión", "mf.resynced": "Revisión tenida en cuenta.",
      "mf.scope": "Alcance de la orden", "mf.scope.val": "{l} línea(s) de materiales · {w} hilo(s) · {t} etiqueta(s)",
      "mf.history": "Historial", "mf.h.created": "Creada", "mf.h.status": "Estado: {v}", "mf.h.resync": "Revisión tenida en cuenta",
      "mf.del": "Eliminar", "mf.del.ask": "¿Eliminar la orden {n}? El esquema no se modifica.", "mf.deleted": "Orden {n} eliminada.",
      "mf.orders.none": "Ninguna orden de fabricación. Cree una por armario.",
      "mf.insp": "Inspector", "mf.insp.none": "Seleccione una orden de fabricación.", "mf.right.close": "Cerrar el panel",
      "mf.ai": "Asistente IA etap", "mf.ai.welcome": "¡Hola! Leo la lista de materiales de fabricación, la lista de cableado, las etiquetas y las órdenes de fabricación de este proyecto. Pregúnteme, por ejemplo, por las punteras de un armario, las líneas sin referencia o el avance de las órdenes.",
      "mf.ai.ph": "p. ej. ¿Cuántas punteras dobles para +CAB1?",
      "mf.ai.sug.sum": "Resume el estado de la fabricación", "mf.ai.sug.ferrules": "¿Qué punteras hay que prever?", "mf.ai.sug.missing": "¿Qué líneas no tienen referencia?", "mf.ai.sug.orders": "¿Cómo van las órdenes de fabricación?",
      "mf.err": "Error: {e}",
    },
    it: {
      "mod.manufacturing.desc": "Produzione: distinta, cablaggio, etichette, ordini di produzione",
      "tbar.tagline.manufacturing": "Preparazione della costruzione dei quadri, assistita dall’IA.",
      "mf.dock": "Produzione", "mf.project": "Progetto", "mf.noproject": "Nessun progetto", "mf.needproject": "Importare o creare prima un progetto in EtapX Schematic.",
      "mf.v.bom": "Distinta", "mf.v.wiring": "Cablaggio", "mf.v.labels": "Etichette", "mf.v.orders": "Ordini",
      "mf.title.bom": "Distinta di produzione", "mf.title.wiring": "Lista di cablaggio", "mf.title.labels": "Etichette", "mf.title.orders": "Ordini di produzione",
      "mf.sub.bom": "Una riga per articolo e ubicazione, quantità sommate. Letto dallo schema: le correzioni si fanno in EtapX Schematic.",
      "mf.sub.wiring": "Filo per filo: da, a, sezione, puntali e lunghezza di taglio.",
      "mf.sub.labels": "Siglatura di fili, morsetti e apparecchi da stampare.",
      "mf.sub.orders": "Un ordine di produzione per quadro: fasi, avanzamento, stato e tracciamento delle modifiche dello schema.",
      "mf.locs": "Ubicazioni", "mf.loc.all": "Tutte", "mf.loc.none": "(senza ubicazione)", "mf.loc.counts": "{d} app. · {w} fili",
      "mf.search": "Filtra…", "mf.export": "Esporta CSV", "mf.print": "Stampa", "mf.loading": "Caricamento…", "mf.empty": "Niente da mostrare.",
      "mf.k.lines": "Righe", "mf.k.qty": "Articoli", "mf.k.missing": "Senza codice", "mf.k.locs": "Ubicazioni",
      "mf.k.wires": "Fili", "mf.k.unnumbered": "Senza numero", "mf.k.nosection": "Senza sezione", "mf.k.leaving": "Escono dal quadro", "mf.k.length": "Da tagliare (m)",
      "mf.k.total": "Etichette", "mf.k.wire": "Fili", "mf.k.terminal": "Morsetti", "mf.k.device": "Apparecchi",
      "mf.k.orders": "Ordini", "mf.k.todo": "Da fare", "mf.k.in_progress": "In corso", "mf.k.checked": "Collaudati", "mf.k.stale": "Schema modificato",
      "mf.c.qty": "Q.tà", "mf.c.manufacturer": "Costruttore", "mf.c.reference": "Codice", "mf.c.designation": "Designazione", "mf.c.supplier": "Fornitore", "mf.c.labels": "Sigle",
      "mf.c.num": "N.", "mf.c.from": "Da", "mf.c.to": "A", "mf.c.ferrule": "Puntale", "mf.c.section": "Sezione", "mf.c.color": "Colore", "mf.c.cable": "Cavo", "mf.c.length": "Lung. (m)", "mf.c.folio": "Foglio",
      "mf.c.kind": "Tipo", "mf.c.loc": "Ubicazione", "mf.c.text": "Testo", "mf.c.count": "Q.tà",
      "mf.missing.tip": "Senza codice costruttore: non ordinabile così", "mf.leaving.tip": "Esce dal quadro (morsettiera o cavo)",
      "mf.unnumbered": "senza n.", "mf.goto": "Apri in EtapX Schematic",
      "mf.ferrules": "Puntali", "mf.twin": "doppio",
      "mf.len": "Lunghezza predefinita (m)", "mf.len.tip": "Per i fili che restano in questa ubicazione", "mf.len.pick": "Scegliere un'ubicazione per indicare una lunghezza di filo predefinita.", "mf.len.save": "Applica", "mf.len.saved": "Lunghezza salvata.",
      "mf.lk.wire": "Fili", "mf.lk.terminal": "Morsetti", "mf.lk.device": "Apparecchi", "mf.prefix": "Anteporre l'ubicazione (+CAB1-K1)",
      "mf.print.title": "Etichette — {p}",
      "mf.new": "Ordine di produzione", "mf.new.title": "Nuovo ordine di produzione",
      "mf.f.location": "Ubicazione", "mf.f.title": "Titolo", "mf.f.title.ph": "es. Quadro comando pompe", "mf.f.assignee": "Responsabile", "mf.f.due": "Scadenza", "mf.f.comment": "Commento", "mf.f.status": "Stato",
      "mf.create": "Crea", "mf.cancel": "Annulla", "mf.save": "Salva", "mf.saved": "Ordine salvato.", "mf.created": "Ordine {n} creato.",
      "mf.st.todo": "Da fare", "mf.st.in_progress": "In corso", "mf.st.checked": "Collaudato",
      "mf.step.assembly": "Montaggio meccanico", "mf.step.wiring": "Cablaggio", "mf.step.marking": "Siglatura", "mf.step.test": "Collaudo",
      "mf.steps": "Fasi", "mf.progress": "{p} %", "mf.due": "Scadenza {d}", "mf.late": "in ritardo",
      "mf.stale": "Schema modificato", "mf.stale.long": "Lo schema è cambiato dalla creazione di questo ordine. Verificare le modifiche, poi tenere conto della nuova revisione.",
      "mf.resync": "Tenere conto della revisione", "mf.resynced": "Revisione presa in conto.",
      "mf.scope": "Contenuto dell'ordine", "mf.scope.val": "{l} riga(e) di distinta · {w} filo(i) · {t} etichetta(e)",
      "mf.history": "Cronologia", "mf.h.created": "Creato", "mf.h.status": "Stato: {v}", "mf.h.resync": "Revisione presa in conto",
      "mf.del": "Elimina", "mf.del.ask": "Eliminare l'ordine {n}? Lo schema non viene modificato.", "mf.deleted": "Ordine {n} eliminato.",
      "mf.orders.none": "Nessun ordine di produzione. Crearne uno per quadro.",
      "mf.insp": "Ispettore", "mf.insp.none": "Selezionare un ordine di produzione.", "mf.right.close": "Chiudi il pannello",
      "mf.ai": "Assistente IA etap", "mf.ai.welcome": "Buongiorno! Leggo la distinta di produzione, la lista di cablaggio, le etichette e gli ordini di produzione di questo progetto. Chiedetemi ad esempio i puntali di un quadro, le righe senza codice o l'avanzamento degli ordini.",
      "mf.ai.ph": "Es.: Quanti puntali doppi per +CAB1?",
      "mf.ai.sug.sum": "Riassumi lo stato della produzione", "mf.ai.sug.ferrules": "Quali puntali servono?", "mf.ai.sug.missing": "Quali righe non hanno codice?", "mf.ai.sug.orders": "Come procedono gli ordini di produzione?",
      "mf.err": "Errore: {e}",
    },
    ja: {
      "mod.manufacturing.desc": "製造：部品表、配線、ラベル、製造指示",
      "tbar.tagline.manufacturing": "AI を活用した盤製造の準備。",
      "mf.dock": "製造", "mf.project": "プロジェクト", "mf.noproject": "プロジェクトなし", "mf.needproject": "まず EtapX Schematic でプロジェクトをインポートまたは作成してください。",
      "mf.v.bom": "部品表", "mf.v.wiring": "配線", "mf.v.labels": "ラベル", "mf.v.orders": "指示",
      "mf.title.bom": "製造用部品表", "mf.title.wiring": "配線リスト", "mf.title.labels": "ラベル", "mf.title.orders": "製造指示",
      "mf.sub.bom": "部品と設置場所ごとに 1 行、数量は合計。回路図から読み取り：修正は EtapX Schematic で行います。",
      "mf.sub.wiring": "線ごと：接続元、接続先、断面積、圧着端子、切断長。",
      "mf.sub.labels": "印刷する線・端子・機器のマーカー。",
      "mf.sub.orders": "盤ごとに 1 つの製造指示：工程、進捗、状態、回路図変更の追跡。",
      "mf.locs": "設置場所", "mf.loc.all": "すべて", "mf.loc.none": "（設置場所なし）", "mf.loc.counts": "機器 {d} · 線 {w}",
      "mf.search": "絞り込み…", "mf.export": "CSV エクスポート", "mf.print": "印刷", "mf.loading": "読み込み中…", "mf.empty": "表示する項目がありません。",
      "mf.k.lines": "行", "mf.k.qty": "部品数", "mf.k.missing": "型番なし", "mf.k.locs": "設置場所",
      "mf.k.wires": "線", "mf.k.unnumbered": "番号なし", "mf.k.nosection": "断面積なし", "mf.k.leaving": "盤外へ", "mf.k.length": "切断長 (m)",
      "mf.k.total": "ラベル", "mf.k.wire": "線", "mf.k.terminal": "端子", "mf.k.device": "機器",
      "mf.k.orders": "指示", "mf.k.todo": "未着手", "mf.k.in_progress": "作業中", "mf.k.checked": "検査済", "mf.k.stale": "回路図変更あり",
      "mf.c.qty": "数量", "mf.c.manufacturer": "メーカー", "mf.c.reference": "型番", "mf.c.designation": "名称", "mf.c.supplier": "仕入先", "mf.c.labels": "記号",
      "mf.c.num": "番号", "mf.c.from": "接続元", "mf.c.to": "接続先", "mf.c.ferrule": "端子", "mf.c.section": "断面積", "mf.c.color": "色", "mf.c.cable": "ケーブル", "mf.c.length": "長さ (m)", "mf.c.folio": "図面",
      "mf.c.kind": "種類", "mf.c.loc": "設置場所", "mf.c.text": "テキスト", "mf.c.count": "数量",
      "mf.missing.tip": "メーカー型番なし：このままでは発注できません", "mf.leaving.tip": "盤外へ出る（端子台またはケーブル）",
      "mf.unnumbered": "番号なし", "mf.goto": "EtapX Schematic で開く",
      "mf.ferrules": "棒端子", "mf.twin": "ツイン",
      "mf.len": "既定の長さ (m)", "mf.len.tip": "この設置場所内に留まる線用", "mf.len.pick": "既定の線長を設定するには設置場所を選択してください。", "mf.len.save": "適用", "mf.len.saved": "長さを保存しました。",
      "mf.lk.wire": "線", "mf.lk.terminal": "端子", "mf.lk.device": "機器", "mf.prefix": "設置場所を前置（+CAB1-K1）",
      "mf.print.title": "ラベル — {p}",
      "mf.new": "製造指示", "mf.new.title": "新しい製造指示",
      "mf.f.location": "設置場所", "mf.f.title": "件名", "mf.f.title.ph": "例：ポンプ制御盤", "mf.f.assignee": "担当者", "mf.f.due": "期限", "mf.f.comment": "コメント", "mf.f.status": "状態",
      "mf.create": "作成", "mf.cancel": "キャンセル", "mf.save": "保存", "mf.saved": "指示を保存しました。", "mf.created": "指示 {n} を作成しました。",
      "mf.st.todo": "未着手", "mf.st.in_progress": "作業中", "mf.st.checked": "検査済",
      "mf.step.assembly": "機械組立", "mf.step.wiring": "配線", "mf.step.marking": "マーキング", "mf.step.test": "検査",
      "mf.steps": "工程", "mf.progress": "{p} %", "mf.due": "期限 {d}", "mf.late": "遅延",
      "mf.stale": "回路図変更あり", "mf.stale.long": "この指示の作成後に回路図が変更されました。変更を確認してから新しいリビジョンを反映してください。",
      "mf.resync": "リビジョンを反映", "mf.resynced": "リビジョンを反映しました。",
      "mf.scope": "指示の範囲", "mf.scope.val": "部品表 {l} 行 · 線 {w} · ラベル {t}",
      "mf.history": "履歴", "mf.h.created": "作成", "mf.h.status": "状態：{v}", "mf.h.resync": "リビジョンを反映",
      "mf.del": "削除", "mf.del.ask": "指示 {n} を削除しますか？回路図は変更されません。", "mf.deleted": "指示 {n} を削除しました。",
      "mf.orders.none": "製造指示はありません。盤ごとに作成してください。",
      "mf.insp": "インスペクター", "mf.insp.none": "製造指示を選択してください。", "mf.right.close": "パネルを閉じる",
      "mf.ai": "etap AI アシスタント", "mf.ai.welcome": "こんにちは。このプロジェクトの製造用部品表、配線リスト、ラベル、製造指示を読み取ります。盤の棒端子、型番のない行、指示の進捗などをお尋ねください。",
      "mf.ai.ph": "例：+CAB1 のツイン端子はいくつ？",
      "mf.ai.sug.sum": "製造の状況を要約して", "mf.ai.sug.ferrules": "必要な棒端子は？", "mf.ai.sug.missing": "型番のない行は？", "mf.ai.sug.orders": "製造指示の進捗は？",
      "mf.err": "エラー：{e}",
    },
    zh: {
      "mod.manufacturing.desc": "制造：物料清单、接线、标签、生产工单",
      "tbar.tagline.manufacturing": "AI 辅助的电柜制造准备。",
      "mf.dock": "制造", "mf.project": "项目", "mf.noproject": "无项目", "mf.needproject": "请先在 EtapX Schematic 中导入或创建项目。",
      "mf.v.bom": "物料", "mf.v.wiring": "接线", "mf.v.labels": "标签", "mf.v.orders": "工单",
      "mf.title.bom": "生产物料清单", "mf.title.wiring": "接线表", "mf.title.labels": "标签", "mf.title.orders": "生产工单",
      "mf.sub.bom": "每个物料和位置一行，数量合计。读取自原理图：修改请在 EtapX Schematic 中进行。",
      "mf.sub.wiring": "逐根导线：起点、终点、截面、冷压端子和下料长度。",
      "mf.sub.labels": "需打印的导线、端子和设备标记。",
      "mf.sub.orders": "每个电柜一个生产工单：工序、进度、状态和原理图变更跟踪。",
      "mf.locs": "位置", "mf.loc.all": "全部", "mf.loc.none": "（无位置）", "mf.loc.counts": "{d} 设备 · {w} 导线",
      "mf.search": "筛选…", "mf.export": "导出 CSV", "mf.print": "打印", "mf.loading": "加载中…", "mf.empty": "无内容。",
      "mf.k.lines": "行", "mf.k.qty": "物料", "mf.k.missing": "无型号", "mf.k.locs": "位置",
      "mf.k.wires": "导线", "mf.k.unnumbered": "无线号", "mf.k.nosection": "无截面", "mf.k.leaving": "出柜", "mf.k.length": "下料 (m)",
      "mf.k.total": "标签", "mf.k.wire": "导线", "mf.k.terminal": "端子", "mf.k.device": "设备",
      "mf.k.orders": "工单", "mf.k.todo": "待办", "mf.k.in_progress": "进行中", "mf.k.checked": "已检验", "mf.k.stale": "原理图已变更",
      "mf.c.qty": "数量", "mf.c.manufacturer": "制造商", "mf.c.reference": "型号", "mf.c.designation": "名称", "mf.c.supplier": "供应商", "mf.c.labels": "标识",
      "mf.c.num": "线号", "mf.c.from": "起点", "mf.c.to": "终点", "mf.c.ferrule": "端子", "mf.c.section": "截面", "mf.c.color": "颜色", "mf.c.cable": "电缆", "mf.c.length": "长度 (m)", "mf.c.folio": "图页",
      "mf.c.kind": "类型", "mf.c.loc": "位置", "mf.c.text": "文本", "mf.c.count": "数量",
      "mf.missing.tip": "无制造商型号：无法直接订购", "mf.leaving.tip": "离开电柜（端子排或电缆）",
      "mf.unnumbered": "无线号", "mf.goto": "在 EtapX Schematic 中打开",
      "mf.ferrules": "冷压端子", "mf.twin": "双线",
      "mf.len": "默认长度 (m)", "mf.len.tip": "用于留在该位置内的导线", "mf.len.pick": "选择一个位置以设置默认导线长度。", "mf.len.save": "应用", "mf.len.saved": "长度已保存。",
      "mf.lk.wire": "导线", "mf.lk.terminal": "端子", "mf.lk.device": "设备", "mf.prefix": "加位置前缀（+CAB1-K1）",
      "mf.print.title": "标签 — {p}",
      "mf.new": "生产工单", "mf.new.title": "新建生产工单",
      "mf.f.location": "位置", "mf.f.title": "标题", "mf.f.title.ph": "例：水泵控制柜", "mf.f.assignee": "负责人", "mf.f.due": "截止日期", "mf.f.comment": "备注", "mf.f.status": "状态",
      "mf.create": "创建", "mf.cancel": "取消", "mf.save": "保存", "mf.saved": "工单已保存。", "mf.created": "工单 {n} 已创建。",
      "mf.st.todo": "待办", "mf.st.in_progress": "进行中", "mf.st.checked": "已检验",
      "mf.step.assembly": "机械装配", "mf.step.wiring": "接线", "mf.step.marking": "标识", "mf.step.test": "检验",
      "mf.steps": "工序", "mf.progress": "{p} %", "mf.due": "截止 {d}", "mf.late": "逾期",
      "mf.stale": "原理图已变更", "mf.stale.long": "创建此工单后原理图已变更。请检查变更，然后采用新的版本。",
      "mf.resync": "采用该版本", "mf.resynced": "已采用该版本。",
      "mf.scope": "工单范围", "mf.scope.val": "{l} 行物料 · {w} 根导线 · {t} 个标签",
      "mf.history": "历史", "mf.h.created": "已创建", "mf.h.status": "状态：{v}", "mf.h.resync": "已采用版本",
      "mf.del": "删除", "mf.del.ask": "删除工单 {n}？原理图不会改变。", "mf.deleted": "工单 {n} 已删除。",
      "mf.orders.none": "暂无生产工单。请为每个电柜创建一个。",
      "mf.insp": "检查器", "mf.insp.none": "请选择一个生产工单。", "mf.right.close": "关闭面板",
      "mf.ai": "etap AI 助手", "mf.ai.welcome": "您好！我可以读取本项目的生产物料清单、接线表、标签和生产工单。例如，可以问我某个电柜的冷压端子、无型号的行或工单进度。",
      "mf.ai.ph": "例：+CAB1 需要多少双线端子？",
      "mf.ai.sug.sum": "总结制造状态", "mf.ai.sug.ferrules": "需要哪些冷压端子？", "mf.ai.sug.missing": "哪些行没有型号？", "mf.ai.sug.orders": "生产工单进展如何？",
      "mf.err": "错误：{e}",
    },
  });
  if (typeof I18N !== "undefined") {
    for (const [lang, keys] of Object.entries(TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
  }

  // ---- icons (stroke = currentColor, like the catalog) ----------------------------------------
  const ICONS = {
    bom: '<path d="M8 4h11v16H8z"/><path d="M5 7v13h11M11 8h5M11 12h5M11 16h3"/>',
    wiring: '<path d="M4 7h5a3 3 0 0 1 3 3v4a3 3 0 0 0 3 3h5"/><circle cx="4" cy="7" r="1.6"/><circle cx="20" cy="17" r="1.6"/><path d="M4 17h4M16 7h4"/>',
    labels: '<path d="M3.5 12.5 11 5h7.5v7.5L11 20z"/><circle cx="15" cy="9" r="1.4"/>',
    orders: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2.5h6V4M8.5 10l2 2 4-4M8.5 16h7"/>',
    loc: '<path d="M12 21s-6.5-6.2-6.5-11a6.5 6.5 0 0 1 13 0c0 4.8-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    all: '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    dl: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    print: '<path d="M7 9V3h10v6"/><rect x="4" y="9" width="16" height="8" rx="1.5"/><path d="M7 14h10v7H7z"/>',
    go: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  };
  const icon = (k, cls) => `<svg class="${cls || "cat-ico"}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k] || ICONS.all}</svg>`;
  const AI_BRAND = '<em class="mf-etap">etap</em> AI assistant';
  const MOD_ICON = '<path d="M3 21V11l5 3v-3l5 3v-3l5 3V5h3v16z"/><path d="M3 21h18M7 18h2M12 18h2M17 18h2"/>';

  // ---- the view, next to the other module views --------------------------------------------
  const view = document.createElement("section");
  view.id = "manufacturing-view";
  view.hidden = true;
  const anchor = document.getElementById("insight-view") || document.getElementById("warehouse-view") || document.getElementById("catalog-view");
  if (anchor) anchor.after(view); else document.body.appendChild(view);
  const $ = (id) => document.getElementById(id);
  view.innerHTML = `
  <nav class="cat-side dock-panel cat-dock mf-dock" aria-label="Manufacturing">
    <header class="dock-head">
      <span class="dock-grip" aria-hidden="true">⋮⋮</span>
      <span class="dock-title" id="mf-dock-title"></span>
      <button class="dock-btn" data-act="collapse"><svg viewBox="0 0 16 16"><path d="M4 6l4 4 4-4"/></svg></button>
    </header>
    <div class="dock-body cat-dock-body">
      <div class="cat-project"><label><span id="mf-project-lbl"></span><select id="mf-project"></select></label></div>
      <div class="cat-tabs mf-tabs" role="tablist">
        <button type="button" class="cat-tab" data-mf-view="bom" role="tab"></button>
        <button type="button" class="cat-tab" data-mf-view="wiring" role="tab"></button>
        <button type="button" class="cat-tab" data-mf-view="labels" role="tab"></button>
        <button type="button" class="cat-tab" data-mf-view="orders" role="tab"></button>
      </div>
      <input type="text" id="mf-search" class="palette-search">
      <h4 class="mf-side-h" id="mf-locs-h"></h4>
      <ul id="mf-locs" class="cat-categories"></ul>
    </div>
  </nav>
  <div class="col-splitter cat-split" data-split="side" role="separator" aria-orientation="vertical"></div>
  <div class="cat-main">
    <header class="cat-head cat-head-row">
      <div><h2 id="mf-title"></h2><p class="cat-sub" id="mf-sub"></p></div>
      <div class="mf-head-btns">
        <button type="button" class="mf-btn" id="mf-ai-toggle" aria-pressed="false"><span>${AI_BRAND}</span></button>
        <button type="button" class="mf-btn" id="mf-export">${icon("dl", "mf-btn-ico")}<span id="mf-export-lbl"></span></button>
        <button type="button" class="mf-btn" id="mf-print">${icon("print", "mf-btn-ico")}<span id="mf-print-lbl"></span></button>
        <button type="button" class="primary cat-new" id="mf-new">${icon("plus", "")}<span id="mf-new-lbl"></span></button>
      </div>
    </header>
    <div id="mf-stats" class="mf-stats"></div>
    <div id="mf-tools" class="mf-tools"></div>
    <div id="mf-msg"></div>
    <div id="mf-body"></div>
  </div>
  <div class="col-splitter cat-split" data-split="detail" role="separator" aria-orientation="vertical"></div>
  <aside id="mf-right" class="mf-right" hidden>
    <div class="mf-rtabs" role="tablist">
      <button type="button" class="mf-rtab" data-rtab="ai" role="tab" id="mf-rtab-ai">${AI_BRAND}</button>
      <button type="button" class="mf-rtab" data-rtab="inspector" role="tab" id="mf-rtab-inspector"></button>
      <button type="button" class="cat-close" id="mf-right-close">×</button>
    </div>
    <div id="mf-detail" class="cat-detail mf-rpane"></div>
    <div class="mf-ai-slot mf-rpane" id="mf-ai-slot"></div>
  </aside>`;

  const VIEWS = ["bom", "wiring", "labels", "orders"];
  const VIEW_KEY = "electra.manufacturing.view", AI_KEY = "electra.manufacturing.ai", COL_KEY = "electra.manufacturing.cols",
    DOCK_KEY = "electra.manufacturing.dock", KINDS_KEY = "electra.manufacturing.kinds";
  const st = { projectId: null, projects: [], view: "bom", loc: null /* null = all, "" = no location */, overview: null, data: null,
    settings: { lengths: {}, location_prefix: false }, kinds: ["wire", "terminal", "device"], sel: null, scope: null, msg: null,
    detailMsg: null, rightOpen: false, rtab: "inspector", loading: false, collapsed: false };
  try { const v = localStorage.getItem(VIEW_KEY); if (VIEWS.includes(v)) st.view = v; } catch (e) { /* default */ }
  try { if (localStorage.getItem(AI_KEY) === "1") { st.rtab = "ai"; st.rightOpen = true; } } catch (e) { /* closed */ }
  try { const k = JSON.parse(localStorage.getItem(KINDS_KEY) || "null"); if (Array.isArray(k)) st.kinds = k.filter((x) => ["wire", "terminal", "device"].includes(x)); } catch (e) { /* all */ }
  try { st.collapsed = localStorage.getItem(DOCK_KEY) === "collapsed"; } catch (e) { /* open */ }

  // ---- resizable columns (same as the Data Warehouse) -----------------------------------------
  const SPLITS = {
    side: { prop: "--mf-side-w", def: 260, min: 190, max: 520, col: () => view.querySelector(".mf-dock"), dir: 1 },
    detail: { prop: "--mf-right-w", def: 380, min: 290, max: 760, col: () => $("mf-right"), dir: -1 },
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
  const panel = view.querySelector(".mf-dock");
  function applyDock() { panel.classList.toggle("collapsed", st.collapsed); }
  panel.querySelector('[data-act="collapse"]').addEventListener("click", () => {
    st.collapsed = !st.collapsed; applyDock();
    try { localStorage.setItem(DOCK_KEY, st.collapsed ? "collapsed" : "open"); } catch (e) { /* this session only */ }
  });
  applyDock();

  // ---- helpers -----------------------------------------------------------------------------------
  const base = () => `/manufacturing/projects/${encodeURIComponent(st.projectId)}`;
  const locQ = (sep) => (st.loc === null ? "" : `${sep}location=${encodeURIComponent(st.loc)}`);
  const errText = (r) => (r && r.errors && r.errors[0] ? r.errors[0].message : "error");
  const locName = (c) => (c ? c : tr("mf.loc.none"));
  const num = (v) => (typeof v === "number" ? v.toLocaleString(undefined, { maximumFractionDigits: 2 }) : h(v));
  const q = () => ($("mf-search").value || "").trim().toLowerCase();
  const matches = (...vals) => { const s = q(); return !s || vals.some((v) => String(v == null ? "" : v).toLowerCase().includes(s)); };
  const today = () => new Date().toISOString().slice(0, 10);
  async function sendJSON(method, path, body) {
    const res = await fetch(path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
    return res.json();
  }

  // ---- project explorer (EtapX Schematic projects; non-schematic Manage projects have nothing to build) ----
  async function loadProjects() {
    const r = await getJSON("/projects");
    st.projects = ((r && r.projects) || []).filter((p) => p.type !== "manage");
    if (!st.projectId || !st.projects.some((p) => p.id === st.projectId)) st.projectId = st.projects.length ? st.projects[0].id : null;
    renderProjects();
  }
  function renderProjects() {
    $("mf-project-lbl").textContent = tr("mf.project");
    const sel = $("mf-project");
    sel.innerHTML = st.projects.length
      ? st.projects.map((p) => `<option value="${h(p.id)}"${p.id === st.projectId ? " selected" : ""}>${h(p.title || p.id)}</option>`).join("")
      : `<option value="">${h(tr("mf.noproject"))}</option>`;
    sel.disabled = !st.projects.length;
  }

  // ---- data ---------------------------------------------------------------------------------------
  async function loadOverview() {
    if (!st.projectId) { st.overview = null; return; }
    const [o, s] = await Promise.all([getJSON(`${base()}/overview`), getJSON(`${base()}/settings`)]);
    st.overview = o && o.ok ? o : null;
    if (s && s.ok) st.settings = s.settings;
    if (st.loc !== null && st.overview && !st.overview.locations.some((l) => l.code === st.loc)) st.loc = null;
  }
  async function loadView() {
    if (!st.projectId) { st.data = null; return; }
    const v = st.view;
    const extra = v === "labels" ? `${locQ("&") ? locQ("&") : ""}` : "";
    const url = v === "labels" ? `${base()}/labels?kinds=${st.kinds.join(",") || "none"}${extra}` : `${base()}/${v}${locQ("?")}`;
    const r = await getJSON(url);
    if (v !== st.view) return;  // another view was chosen meanwhile
    st.data = r && r.ok ? r : { error: errText(r) };
  }
  async function reload() {
    st.loading = true; render();
    try { await Promise.all([loadOverview(), loadView()]); } finally { st.loading = false; }
    render();
  }

  // ---- side panel: views and locations ---------------------------------------------------------
  function viewCount(v) {
    const o = st.overview;
    if (!o) return "";
    return v === "bom" ? o.bom.lines : v === "wiring" ? o.wiring.wires : v === "labels" ? o.labels.total : o.orders.orders;
  }
  function renderSide() {
    $("mf-dock-title").textContent = tr("mf.dock");
    panel.querySelector('[data-act="collapse"]').title = tr("dock.collapse");
    view.querySelectorAll("[data-mf-view]").forEach((b) => {
      const v = b.dataset.mfView, on = v === st.view;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.title = tr("mf.title." + v);
      b.innerHTML = `${h(tr("mf.v." + v))}<em>${h(viewCount(v))}</em>`;
    });
    $("mf-search").placeholder = tr("mf.search");
    $("mf-locs-h").textContent = tr("mf.locs");
    const locs = (st.overview && st.overview.locations) || [];
    const all = locs.reduce((a, l) => a + l.devices, 0);
    const row = (code, name, sub, n, ico) => `<li><button type="button" class="cat-cat mf-loc${(code === null ? st.loc === null : st.loc === code) ? " on" : ""}"
        data-loc="${code === null ? "\u0000" : h(code)}">${icon(ico)}<span><span class="${code ? "mf-loc-code" : ""}">${h(name)}</span>${sub ? `<small>${h(sub)}</small>` : ""}</span><em>${n}</em></button></li>`;
    $("mf-locs").innerHTML = row(null, tr("mf.loc.all"), "", all, "all") + (locs.length ? '<li class="cat-sep" aria-hidden="true"></li>' : "") +
      locs.map((l) => row(l.code, locName(l.code), [l.label, tr("mf.loc.counts", { d: l.devices, w: l.wires })].filter(Boolean).join(" · "), l.devices, "loc")).join("");
    $("mf-locs").querySelectorAll("[data-loc]").forEach((b) => {
      b.onclick = () => setLocation(b.dataset.loc === "\u0000" ? null : b.dataset.loc);
    });
  }
  async function setLocation(code) {
    if (code === st.loc) return;
    st.loc = code; st.msg = null;
    renderSide();
    await loadView();
    render();
  }
  async function setView(v) {
    if (!VIEWS.includes(v)) return;
    if (v !== st.view) { st.view = v; st.data = null; st.msg = null; }
    try { localStorage.setItem(VIEW_KEY, v); } catch (e) { /* this session only */ }
    render();
    await loadView();
    render();
  }

  // ---- centre: header, totals, tools, table ------------------------------------------------------
  const tile = (label, value, cls, tip) => `<div class="mf-tile${cls ? " " + cls : ""}"${tip ? ` title="${h(tip)}"` : ""}><strong>${h(value)}</strong><span>${h(label)}</span></div>`;
  function renderStats() {
    const d = st.data, box = $("mf-stats");
    if (!d || d.error || !d.totals) { box.innerHTML = ""; return; }
    const tt = d.totals;
    if (st.view === "bom") box.innerHTML = tile(tr("mf.k.lines"), tt.lines) + tile(tr("mf.k.qty"), tt.quantity) +
      tile(tr("mf.k.missing"), tt.missing, tt.missing ? "warn" : "", tr("mf.missing.tip")) + tile(tr("mf.k.locs"), tt.locations);
    else if (st.view === "wiring") box.innerHTML = tile(tr("mf.k.wires"), tt.wires) + tile(tr("mf.k.unnumbered"), tt.unnumbered, tt.unnumbered ? "warn" : "") +
      tile(tr("mf.k.nosection"), tt.no_section, tt.no_section ? "warn" : "") + tile(tr("mf.k.leaving"), tt.leaving, "", tr("mf.leaving.tip")) +
      tile(tr("mf.k.length"), num(tt.length_m));
    else if (st.view === "labels") box.innerHTML = tile(tr("mf.k.total"), tt.total) + tile(tr("mf.k.wire"), tt.wire) + tile(tr("mf.k.terminal"), tt.terminal) + tile(tr("mf.k.device"), tt.device);
    else box.innerHTML = tile(tr("mf.k.orders"), tt.orders) + tile(tr("mf.k.todo"), tt.todo) + tile(tr("mf.k.in_progress"), tt.in_progress) +
      tile(tr("mf.k.checked"), tt.checked, tt.checked ? "ok" : "") + tile(tr("mf.k.stale"), tt.stale, tt.stale ? "warn" : "");
  }
  function renderTools() {
    const box = $("mf-tools");
    const d = st.data;
    if (st.view === "wiring") {
      const f = d && d.totals ? d.totals.ferrules : [];
      const chips = f.length ? `<div class="mf-ferrules"><span>${h(tr("mf.ferrules"))}</span>${f.map((x) => `<span class="cat-chip${x.ferrule.startsWith("2 x") ? " mf-twin" : ""}">${h(x.ferrule)} × ${x.count}</span>`).join("")}</div>` : "";
      const len = st.loc === null ? `<p class="hint mf-len-hint">${h(tr("mf.len.pick"))}</p>`
        : `<label class="mf-len" title="${h(tr("mf.len.tip"))}"><span>${h(tr("mf.len"))} — ${h(locName(st.loc))}</span>
            <input type="number" min="0" max="1000" step="0.05" id="mf-len" value="${h(st.settings.lengths[st.loc] ?? "")}">
            <button type="button" id="mf-len-save">${h(tr("mf.len.save"))}</button></label>`;
      box.innerHTML = chips + len;
      const b = $("mf-len-save");
      if (b) b.onclick = saveLength;
    } else if (st.view === "labels") {
      box.innerHTML = `<div class="mf-kinds">${["wire", "terminal", "device"].map((k) => `<label class="cat-toggle"><input type="checkbox" data-kind="${k}"${st.kinds.includes(k) ? " checked" : ""}><span>${h(tr("mf.lk." + k))}</span></label>`).join("")}
        <label class="cat-toggle"><input type="checkbox" id="mf-prefix"${st.settings.location_prefix ? " checked" : ""}><span>${h(tr("mf.prefix"))}</span></label></div>`;
      box.querySelectorAll("[data-kind]").forEach((c) => {
        c.onchange = async () => {
          st.kinds = [...box.querySelectorAll("[data-kind]:checked")].map((x) => x.dataset.kind);
          try { localStorage.setItem(KINDS_KEY, JSON.stringify(st.kinds)); } catch (e) { /* this session only */ }
          await loadView(); render();
        };
      });
      $("mf-prefix").onchange = async (e) => {
        const r = await postJSON(`${base()}/settings`, { location_prefix: e.target.checked });
        if (r && r.ok) st.settings = r.settings;
        await loadView(); render();
      };
    } else box.innerHTML = "";
  }
  async function saveLength() {
    const v = $("mf-len").value;
    const lengths = Object.assign({}, st.settings.lengths);
    if (v === "") delete lengths[st.loc]; else lengths[st.loc] = v;
    const r = await postJSON(`${base()}/settings`, { lengths });
    if (!r || !r.ok) { st.msg = { kind: "err", text: tr("mf.err", { e: errText(r) }) }; render(); return; }
    st.settings = r.settings;
    st.msg = { kind: "ok", text: tr("mf.len.saved") };
    await Promise.all([loadOverview(), loadView()]);
    render();
  }
  function renderMain() {
    const v = st.view;
    $("mf-title").textContent = tr("mf.title." + v) + (st.loc !== null ? ` · ${locName(st.loc)}` : "");
    $("mf-sub").textContent = tr("mf.sub." + v);
    $("mf-export-lbl").textContent = tr("mf.export");
    $("mf-print-lbl").textContent = tr("mf.print");
    $("mf-new-lbl").textContent = tr("mf.new");
    $("mf-export").hidden = !st.projectId;
    $("mf-print").hidden = v !== "labels" || !st.projectId;
    $("mf-new").hidden = v !== "orders" || !st.projectId;
    $("mf-msg").innerHTML = st.msg ? `<div class="cat-msg ${st.msg.kind}" role="status">${h(st.msg.text)}</div>` : "";
    renderStats();
    renderTools();
    const body = $("mf-body");
    if (!st.projectId) { body.innerHTML = `<div class="cat-empty">${icon(v, "cat-empty-ico")}<p>${h(tr("mf.needproject"))}</p></div>`; return; }
    const d = st.data;
    if (!d) { body.innerHTML = `<p class="hint">${h(tr("mf.loading"))}</p>`; return; }
    if (d.error) { body.innerHTML = `<div class="cat-msg err">${h(tr("mf.err", { e: d.error }))}</div>`; return; }
    if (v === "bom") renderBom(body, d); else if (v === "wiring") renderWiring(body, d); else if (v === "labels") renderLabels(body, d); else renderOrders(body, d);
  }
  const table = (head, rows, cls) => rows.length
    ? `<div class="mf-table-wrap"><table class="mf-table ${cls || ""}"><thead><tr>${head.map((c) => `<th class="${c[1] || ""}">${h(c[0])}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`
    : `<p class="hint">${h(tr("mf.empty"))}</p>`;
  function renderBom(body, d) {
    const rows = [];
    for (const loc of d.locations) {
      const lines = loc.lines.filter((l) => matches(l.manufacturer, l.manufacturer_reference, l.designation, l.symbol, l.supplier, l.labels.join(" ")));
      if (!lines.length) continue;
      if (st.loc === null) rows.push(`<tr class="mf-group"><td colspan="6">${icon("loc", "mf-row-ico")}<strong>${h(locName(loc.code))}</strong>${loc.label ? ` — ${h(loc.label)}` : ""}<em>${loc.lines.length}</em></td></tr>`);
      for (const l of lines) {
        rows.push(`<tr${l.has_part_reference ? "" : ' class="mf-missing"'}><td class="num">${num(l.quantity)}${l.unity ? ` <small>${h(l.unity)}</small>` : ""}</td>
          <td>${h(l.manufacturer)}</td><td class="mf-code">${l.has_part_reference ? h(l.manufacturer_reference) : `<span class="mf-dot" title="${h(tr("mf.missing.tip"))}"></span>—`}</td>
          <td>${h(l.designation || l.symbol)}${l.description ? `<small>${h(l.description)}</small>` : ""}</td><td>${h(l.supplier)}</td>
          <td class="mf-refs">${h(l.labels.join(", "))}</td></tr>`);
      }
    }
    body.innerHTML = table([[tr("mf.c.qty"), "num"], [tr("mf.c.manufacturer")], [tr("mf.c.reference")], [tr("mf.c.designation")], [tr("mf.c.supplier")], [tr("mf.c.labels")]], rows, "mf-bom");
  }
  function renderWiring(body, d) {
    const end = (lbl, term, loc, other) => `${h(lbl)}<span class="mf-term">:${h(term)}</span>${loc !== other || st.loc === null ? `<small>${h(locName(loc))}</small>` : ""}`;
    const rows = d.wires.filter((w) => matches(w.wire_number, w.from_label, w.to_label, w.cable, w.color, w.section, w.from_location, w.to_location)).map((w) =>
      `<tr${w.leaves_location ? ' class="mf-leaving"' : ""}><td class="mf-code">${w.numbered ? h(w.wire_number) : `<span class="mf-dim">${h(tr("mf.unnumbered"))}</span>`}</td>
        <td>${end(w.from_label, w.from_terminal, w.from_location, w.to_location)}</td><td class="mf-fer">${h(w.ferrule_from)}</td>
        <td>${end(w.to_label, w.to_terminal, w.to_location, w.from_location)}${w.leaves_location ? `<span class="cat-chip mf-out" title="${h(tr("mf.leaving.tip"))}">↗</span>` : ""}</td>
        <td class="mf-fer">${h(w.ferrule_to)}</td><td>${h(w.section)}</td><td>${h(w.color)}</td><td>${h(w.cable)}</td>
        <td class="num">${w.length_m == null ? "" : num(w.length_m)}</td><td>${h(w.folio)}</td>
        <td><button type="button" class="mf-go" data-goto="${h(w.conductor_id)}" title="${h(tr("mf.goto"))}">${icon("go", "mf-go-ico")}</button></td></tr>`);
    body.innerHTML = table([[tr("mf.c.num")], [tr("mf.c.from")], [tr("mf.c.ferrule")], [tr("mf.c.to")], [tr("mf.c.ferrule")], [tr("mf.c.section")],
      [tr("mf.c.color")], [tr("mf.c.cable")], [tr("mf.c.length"), "num"], [tr("mf.c.folio")], [""]], rows, "mf-wiring");
    body.querySelectorAll("[data-goto]").forEach((b) => {
      b.onclick = async () => {
        if (window.electraSetModule) await window.electraSetModule("design");
        if (typeof goToEntity === "function") await goToEntity(b.dataset.goto);
      };
    });
  }
  function renderLabels(body, d) {
    const rows = d.labels.filter((l) => matches(l.text, l.location)).map((l) =>
      `<tr><td><span class="cat-chip mf-k-${l.kind}">${h(tr("mf.lk." + l.kind))}</span></td><td>${h(locName(l.location))}</td>
        <td class="mf-code"><span class="mf-label-text">${h(l.text)}</span></td><td class="num">${l.count}</td></tr>`);
    body.innerHTML = table([[tr("mf.c.kind")], [tr("mf.c.loc")], [tr("mf.c.text")], [tr("mf.c.count"), "num"]], rows, "mf-labels");
  }
  const statusBadge = (s) => `<span class="cat-badge mf-st-${s}">${h(tr("mf.st." + s))}</span>`;
  const stepLabel = (s) => s.label || tr("mf.step." + s.key);
  function renderOrders(body, d) {
    const list = d.orders.filter((o) => matches(o.number, o.title, o.location, o.assignee, o.comment));
    if (!d.orders.length) { body.innerHTML = `<div class="cat-empty">${icon("orders", "cat-empty-ico")}<p>${h(tr("mf.orders.none"))}</p></div>`; return; }
    if (!list.length) { body.innerHTML = `<p class="hint">${h(tr("mf.empty"))}</p>`; return; }
    body.innerHTML = `<div class="cat-grid mf-orders">${list.map((o) => {
      const late = o.due && o.due < today() && o.status !== "checked";
      return `<button type="button" class="cat-card mf-order${st.sel === o.id ? " on" : ""}" data-order="${h(o.id)}">
        <div class="cat-card-top"><span class="cat-card-ico">${icon("orders", "cat-card-svg")}</span>${statusBadge(o.status)}</div>
        <div class="cat-card-body"><strong class="mf-code">${h(o.number)}</strong><span>${h(o.title || locName(o.location))}</span></div>
        <div class="mf-progress" title="${h(tr("mf.progress", { p: o.progress }))}"><i style="width:${o.progress}%"></i></div>
        <div class="cat-card-meta"><span class="cat-chip">${h(locName(o.location))}</span>${o.assignee ? `<span class="cat-chip">${h(o.assignee)}</span>` : ""}
          ${o.due ? `<span class="cat-chip${late ? " mf-late" : ""}">${h(tr("mf.due", { d: o.due }))}${late ? " · " + h(tr("mf.late")) : ""}</span>` : ""}
          ${o.stale ? `<span class="cat-chip mf-stale">${h(tr("mf.stale"))}</span>` : ""}</div></button>`;
    }).join("")}</div>`;
    body.querySelectorAll("[data-order]").forEach((b) => { b.onclick = () => selectOrder(b.dataset.order); });
  }

  // ---- inspector: a manufacturing order ----------------------------------------------------------
  const orderOf = (id) => (st.view === "orders" && st.data && st.data.orders ? st.data.orders.find((o) => o.id === id) : null) || (st.scope && st.scope.order.id === id ? st.scope.order : null);
  async function selectOrder(id) {
    st.sel = id; st.detailMsg = null; st.scope = null;
    st.rightOpen = true; st.rtab = "inspector";
    render();
    const r = await getJSON(`/manufacturing/orders/${encodeURIComponent(id)}`);
    if (st.sel !== id) return;
    st.scope = r && r.ok ? r : null;
    renderDetail();
  }
  function renderDetail() {
    const box = $("mf-detail");
    renderRight();
    const o = st.sel ? orderOf(st.sel) : null;
    if (!o) { box.innerHTML = `<div class="mf-empty-insp">${icon("orders", "cat-empty-ico")}<p class="hint">${h(tr("mf.insp.none"))}</p></div>`; return; }
    const locs = (st.overview && st.overview.locations) || [];
    const locOpts = [...new Set([o.location, ...locs.map((l) => l.code)])].map((c) => `<option value="${h(c)}"${c === o.location ? " selected" : ""}>${h(locName(c))}</option>`).join("");
    const sc = st.scope && st.scope.order.id === o.id ? st.scope : null;
    const hist = (o.history || []).slice().reverse().map((e) => {
      const when = new Date(e.at * 1000).toLocaleString();
      const what = e.event === "created" ? tr("mf.h.created") : e.event === "status" ? tr("mf.h.status", { v: tr("mf.st." + e.value) }) : tr("mf.h.resync");
      return `<li><span>${h(what)}</span><small>${h(when)}${e.by ? " · " + h(e.by) : ""}</small></li>`;
    }).join("");
    box.innerHTML = `
      <div class="cat-detail-head"><span class="cat-card-ico">${icon("orders", "cat-card-svg")}</span>
        <div><h3 class="mf-code">${h(o.number)}</h3><div class="cat-detail-badges">${statusBadge(o.status)}${o.stale ? `<span class="cat-chip mf-stale">${h(tr("mf.stale"))}</span>` : ""}</div></div><span></span></div>
      ${o.stale ? `<div class="cat-msg warn mf-stale-box"><p>${h(tr("mf.stale.long"))}</p><button type="button" id="mf-resync">${h(tr("mf.resync"))}</button></div>` : ""}
      <div class="mf-progress big"><i style="width:${o.progress}%"></i></div><p class="mf-progress-lbl">${h(tr("mf.progress", { p: o.progress }))}</p>
      <h4>${h(tr("mf.steps"))}</h4>
      <ul class="mf-steps">${o.steps.map((s, i) => `<li><label class="cat-toggle"><input type="checkbox" data-step="${i}"${s.done ? " checked" : ""}><span>${h(stepLabel(s))}</span></label></li>`).join("")}</ul>
      <div class="cat-form mf-form">
        <label class="cat-field">${h(tr("mf.f.status"))}<select id="mf-o-status">${["todo", "in_progress", "checked"].map((s) => `<option value="${s}"${s === o.status ? " selected" : ""}>${h(tr("mf.st." + s))}</option>`).join("")}</select></label>
        <label class="cat-field">${h(tr("mf.f.title"))}<input type="text" id="mf-o-title" maxlength="200" value="${h(o.title)}"></label>
        <label class="cat-field">${h(tr("mf.f.location"))}<select id="mf-o-loc">${locOpts}</select></label>
        <label class="cat-field">${h(tr("mf.f.assignee"))}<input type="text" id="mf-o-assignee" maxlength="200" value="${h(o.assignee)}"></label>
        <label class="cat-field">${h(tr("mf.f.due"))}<input type="date" id="mf-o-due" value="${h(o.due)}"></label>
        <label class="cat-field">${h(tr("mf.f.comment"))}<textarea id="mf-o-comment" rows="3">${h(o.comment)}</textarea></label>
      </div>
      <div class="cat-actions"><button type="button" class="primary" id="mf-o-save">${h(tr("mf.save"))}</button>
        <button type="button" class="cat-danger" id="mf-o-del">${h(tr("mf.del"))}</button></div>
      <div id="mf-o-msg">${st.detailMsg ? `<div class="cat-msg ${st.detailMsg.kind}">${h(st.detailMsg.text)}</div>` : ""}</div>
      <h4>${h(tr("mf.scope"))}</h4>
      <p class="cat-desc" id="mf-o-scope">${sc ? h(tr("mf.scope.val", { l: sc.bom.lines, w: sc.wiring.wires, t: sc.labels.total })) : h(tr("mf.loading"))}</p>
      ${hist ? `<h4>${h(tr("mf.history"))}</h4><ul class="mf-hist">${hist}</ul>` : ""}`;
    box.querySelectorAll("[data-step]").forEach((c) => {
      c.onchange = () => {
        const steps = o.steps.map((s, i) => Object.assign({}, s, { done: i === +c.dataset.step ? c.checked : s.done }));
        updateOrder(o.id, { steps });
      };
    });
    $("mf-o-save").onclick = () => updateOrder(o.id, {
      status: $("mf-o-status").value, title: $("mf-o-title").value, location: $("mf-o-loc").value,
      assignee: $("mf-o-assignee").value, due: $("mf-o-due").value, comment: $("mf-o-comment").value }, tr("mf.saved"));
    $("mf-o-del").onclick = () => {
      modal(tr("mf.del"), `<p class="cat-sub">${h(tr("mf.del.ask", { n: o.number }))}</p>`, async () => {
        const r = await sendJSON("DELETE", `/manufacturing/orders/${encodeURIComponent(o.id)}`);
        if (!r || !r.ok) return errText(r);
        st.sel = null; st.scope = null; st.msg = { kind: "ok", text: tr("mf.deleted", { n: o.number }) };
        await Promise.all([loadOverview(), loadView()]); render();
        return null;
      }, tr("mf.del"), true);
    };
    const rs = $("mf-resync");
    if (rs) rs.onclick = () => updateOrder(o.id, { resync: true }, tr("mf.resynced"));
  }
  async function updateOrder(id, body, okText) {
    const r = await postJSON(`/manufacturing/orders/${encodeURIComponent(id)}`, Object.assign({ user: currentUser() }, body));
    if (!r || !r.ok) { st.detailMsg = { kind: "err", text: tr("mf.err", { e: errText(r) }) }; renderDetail(); return; }
    st.detailMsg = okText ? { kind: "ok", text: okText } : null;
    await Promise.all([loadOverview(), loadView()]);
    const s = await getJSON(`/manufacturing/orders/${encodeURIComponent(id)}`);
    st.scope = s && s.ok ? s : null;
    render();
  }
  function currentUser() {
    try { return window.electraIdentity ? window.electraIdentity().name || "" : ""; } catch (e) { return ""; }
  }

  // ---- new order (modal, same markup as the catalog's) -------------------------------------------
  function closeModal() { const m = $("fn-backdrop"); if (m) m.remove(); }
  function modal(title, bodyHtml, onOk, okLabel, danger) {
    closeModal();
    const bd = document.createElement("div");
    bd.id = "fn-backdrop";
    bd.innerHTML = `<div class="modal fn-modal" role="dialog" aria-modal="true" aria-labelledby="fn-title">
        <h3 id="fn-title">${h(title)}</h3>${bodyHtml}
        <div class="cat-msg err" id="fn-error" hidden></div>
        <div class="modal-actions"><button type="button" id="fn-cancel">${h(tr("mf.cancel"))}</button>
          ${onOk ? `<button type="button" class="${danger ? "cat-danger" : "primary"}" id="fn-ok">${h(okLabel || tr("mf.create"))}</button>` : ""}</div></div>`;
    document.body.appendChild(bd);
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    bd.querySelector("#fn-cancel").onclick = closeModal;
    if (onOk) {
      bd.querySelector("#fn-ok").onclick = async () => {
        const err = await onOk(bd);
        if (err) { const el = bd.querySelector("#fn-error"); el.hidden = false; el.textContent = err; } else if ($("fn-backdrop") === bd) closeModal();
      };
    }
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); if (e.key === "Enter" && e.target.tagName === "INPUT" && onOk) bd.querySelector("#fn-ok").click(); });
    const first = bd.querySelector("input[type=text], select, textarea");
    if (first) first.focus();
    return bd;
  }
  function openNewOrder() {
    const locs = (st.overview && st.overview.locations) || [];
    const used = new Set(((st.data && st.data.orders) || []).map((o) => o.location));
    const pick = st.loc !== null ? st.loc : (locs.find((l) => !used.has(l.code)) || locs[0] || { code: "" }).code;
    const opts = (locs.length ? locs : [{ code: "" }]).map((l) => `<option value="${h(l.code)}"${l.code === pick ? " selected" : ""}>${h(locName(l.code))}${l.label ? " — " + h(l.label) : ""}</option>`).join("");
    modal(tr("mf.new.title"), `
      <label>${h(tr("mf.f.location"))}<select id="mf-n-loc">${opts}</select></label>
      <label>${h(tr("mf.f.title"))}<input type="text" id="mf-n-title" maxlength="200" placeholder="${h(tr("mf.f.title.ph"))}"></label>
      <label>${h(tr("mf.f.assignee"))}<input type="text" id="mf-n-assignee" maxlength="200"></label>
      <label>${h(tr("mf.f.due"))}<input type="date" id="mf-n-due"></label>
      <label>${h(tr("mf.f.comment"))}<textarea id="mf-n-comment" rows="3"></textarea></label>`, async (bd) => {
      const r = await postJSON(`${base()}/orders`, { location: bd.querySelector("#mf-n-loc").value, title: bd.querySelector("#mf-n-title").value,
        assignee: bd.querySelector("#mf-n-assignee").value, due: bd.querySelector("#mf-n-due").value, comment: bd.querySelector("#mf-n-comment").value,
        user: currentUser() });
      if (!r || !r.ok) return errText(r);
      st.msg = { kind: "ok", text: tr("mf.created", { n: r.order.number }) };
      await Promise.all([loadOverview(), loadView()]);
      await selectOrder(r.order.id);
      return null;
    });
  }

  // ---- export and print ----------------------------------------------------------------------------
  function exportCsv() {
    if (!st.projectId) return;
    const a = document.createElement("a");
    a.href = `${base()}/export?view=${st.view}${locQ("&")}`;
    a.download = "";
    document.body.appendChild(a); a.click(); a.remove();
  }
  function printLabels() {
    const d = st.data;
    if (!d || !d.labels) return;
    const proj = (st.projects.find((p) => p.id === st.projectId) || {}).title || "";
    const cells = [];
    for (const l of d.labels) for (let i = 0; i < l.count; i++) cells.push(`<div class="l ${l.kind}">${h(l.text)}</div>`);
    const w = window.open("", "_blank");
    if (!w) return;
    w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${h(tr("mf.print.title", { p: proj }))}</title><style>
      body { font-family: Arial, sans-serif; margin: 10mm; } h1 { font-size: 12pt; margin: 0 0 6mm; }
      .sheet { display: grid; grid-template-columns: repeat(auto-fill, 24mm); gap: 2mm; }
      .l { height: 8mm; border: .2mm solid #444; border-radius: 1mm; display: flex; align-items: center; justify-content: center;
        font: 600 9pt Consolas, monospace; overflow: hidden; white-space: nowrap; }
      .l.terminal { background: #eef4ff; } .l.device { background: #fff8e6; width: 34mm; }
      @media print { h1 { display: none; } body { margin: 6mm; } }
    </style></head><body><h1>${h(tr("mf.print.title", { p: proj }))}${st.loc !== null ? " · " + h(locName(st.loc)) : ""}</h1><div class="sheet">${cells.join("")}</div>
    <script>window.onload = function () { window.print(); };<\/script></body></html>`);
    w.document.close();
  }

  // ---- the etap AI assistant, docked on the right (the editor's panel, moved here) --------------
  let aiHome = null;
  const aiHostObj = {
    module: "manufacturing",
    projectId: () => st.projectId,
    welcome: () => tr("mf.ai.welcome"),
    suggestions: () => ["mf.ai.sug.sum", "mf.ai.sug.ferrules", "mf.ai.sug.missing", "mf.ai.sug.orders"].map((k) => tr(k)),
    afterTurn: async (turn) => { if ((turn.committed || []).length) await reload(); },
    afterDecide: async (p, approved) => { if (approved) await reload(); },
  };
  function aiTexts() {
    const mine = window.aiHost === aiHostObj;
    const w = document.querySelector("#panel-assistant .ai-welcome"), i = document.getElementById("ai-input");
    if (w) w.textContent = mine ? aiHostObj.welcome() : tr("ai.welcome");
    if (i) i.placeholder = tr(mine ? "mf.ai.ph" : "ai.input.ph");
  }
  function mountAI() {
    const p = document.getElementById("panel-assistant"), slot = $("mf-ai-slot");
    if (!p || !slot || view.hidden) return;
    if (p.parentNode !== slot) {
      if (!aiHome) aiHome = { parent: p.parentNode, next: p.nextSibling };
      slot.appendChild(p);
    }
    p.classList.add("mf-docked");
    window.aiHost = aiHostObj;
    aiTexts();
    if (typeof window.aiUseProject === "function") window.aiUseProject(st.projectId);
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* not ready */ } }
  }
  function unmountAI() {
    const p = document.getElementById("panel-assistant");
    if (aiHome && p) {
      aiHome.parent.insertBefore(p, aiHome.next && aiHome.next.parentNode === aiHome.parent ? aiHome.next : null);
      p.classList.remove("mf-docked");
    }
    aiHome = null;
    if (window.aiHost === aiHostObj) window.aiHost = null;
    aiTexts();
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* editor not ready */ } }
  }
  function showRight(tab) {
    st.rightOpen = true;
    if (tab) st.rtab = tab;
    try { localStorage.setItem(AI_KEY, st.rtab === "ai" ? "1" : "0"); } catch (e) { /* this session only */ }
    renderDetail();
  }
  function closeRight() {
    st.rightOpen = false;
    try { localStorage.setItem(AI_KEY, "0"); } catch (e) { /* this session only */ }
    renderRight();
  }
  function openAI(on) { if (on) showRight("ai"); else if (st.rtab === "ai") closeRight(); }
  function renderRight() {
    const open = st.rightOpen;
    $("mf-right").hidden = !open;
    view.classList.toggle("right-on", open);
    view.querySelectorAll("[data-rtab]").forEach((b) => {
      const on = b.dataset.rtab === st.rtab;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    $("mf-rtab-inspector").textContent = tr("mf.insp");
    $("mf-rtab-ai").title = tr("mf.ai");
    $("mf-detail").hidden = st.rtab !== "inspector";
    $("mf-ai-slot").hidden = st.rtab !== "ai";
    $("mf-right-close").title = tr("mf.right.close");
    $("mf-right-close").setAttribute("aria-label", tr("mf.right.close"));
    const b = $("mf-ai-toggle");
    const aiShown = open && st.rtab === "ai";
    b.classList.toggle("on", aiShown);
    b.setAttribute("aria-pressed", String(aiShown));
    b.title = tr("mf.ai");
    if (aiShown) mountAI();  // stays docked (one conversation) until the module is left
  }

  function render() { renderSide(); renderMain(); renderDetail(); }

  // ---- entry point (called by the module switcher) ------------------------------------------
  async function enter(projectId) {
    if (projectId) st.projectId = projectId;
    await loadProjects();
    st.data = null; st.overview = null;
    render();
    await reload();
  }
  function leave() { unmountAI(); closeModal(); }
  window.electraManufacturing = { enter, projectId: () => st.projectId, setView, setLocation, openAI, selectOrder,
    state: () => ({ view: st.view, loc: st.loc, projectId: st.projectId, sel: st.sel, msg: st.msg, data: st.data, overview: st.overview,
      settings: st.settings, kinds: st.kinds, rightOpen: st.rightOpen, rtab: st.rtab, aiOpen: st.rightOpen && st.rtab === "ai" }) };
  if (window.electraRegisterModule) {
    window.electraRegisterModule({
      id: "manufacturing", name: "EtapX Manufacturing", desc: "mod.manufacturing.desc", tagline: "tbar.tagline.manufacturing",
      viewId: "manufacturing-view", enter, leave, projectId: () => st.projectId, icon: MOD_ICON,
    });
  }

  view.querySelectorAll("[data-mf-view]").forEach((b) => { b.addEventListener("click", () => setView(b.dataset.mfView)); });
  view.querySelectorAll("[data-rtab]").forEach((b) => { b.addEventListener("click", () => showRight(b.dataset.rtab)); });
  $("mf-right-close").addEventListener("click", closeRight);
  $("mf-ai-toggle").addEventListener("click", () => openAI(!(st.rightOpen && st.rtab === "ai")));
  $("mf-new").addEventListener("click", openNewOrder);
  $("mf-export").addEventListener("click", exportCsv);
  $("mf-print").addEventListener("click", printLabels);
  $("mf-project").addEventListener("change", async (e) => {
    st.projectId = e.target.value || null;
    st.loc = null; st.sel = null; st.scope = null; st.msg = null; st.data = null; st.overview = null;
    if (window.aiHost === aiHostObj && typeof window.aiUseProject === "function") window.aiUseProject(st.projectId);
    await reload();
  });
  $("mf-search").addEventListener("input", renderMain);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !view.hidden) closeModal(); });
  if (typeof onLanguageChange === "function") onLanguageChange(() => { if (!view.hidden) { renderProjects(); render(); aiTexts(); } });

  (function injectStyles() {
    const css = document.createElement("style");
    css.textContent = `
body[data-module="manufacturing"] #toolbar, body[data-module="manufacturing"] > main { display: none; }
body[data-module="manufacturing"] .prefs-menu .pref-row:has(#pref-toolbar),
body[data-module="manufacturing"] .prefs-menu .pref-row:has(#pref-junction),
body[data-module="manufacturing"] #dock-reset { display: none; }
/* the same grid as #warehouse-view: side | main | right panel (Inspecteur / etap AI assistant) */
#manufacturing-view { flex: 1; min-height: 0; position: relative; display: grid; background: var(--bg);
  grid-template-columns: var(--mf-side-w, 260px) 0 minmax(0, 1fr) 0 0; }
#manufacturing-view[hidden] { display: none; }
#manufacturing-view.right-on { grid-template-columns: var(--mf-side-w, 260px) 0 minmax(0, 1fr) 0 var(--mf-right-w, 380px); }
:root[data-theme="etap"] #manufacturing-view { background: transparent; }
#manufacturing-view .mf-dock { grid-column: 1; grid-row: 1; }
#manufacturing-view .cat-split[data-split="side"] { grid-column: 2; grid-row: 1; }
#manufacturing-view .cat-main { grid-column: 3; grid-row: 1; }
#manufacturing-view .cat-split[data-split="detail"] { grid-column: 4; grid-row: 1; }
#manufacturing-view .mf-right { grid-column: 5; grid-row: 1; }
#manufacturing-view .cat-split { width: 10px; margin: 0 -5px; position: relative; z-index: 3; cursor: col-resize; }
#manufacturing-view .cat-split::before { content: ""; position: absolute; top: 50%; left: 2px; width: 6px; height: 36px; margin-top: -18px;
  border-radius: 3px; background: var(--panel); border: 1px solid var(--line); box-sizing: border-box;
  background-image: radial-gradient(circle, var(--ink-soft) 1px, transparent 1.3px); background-size: 4px 6px; background-position: center; background-repeat: repeat-y; z-index: 1; }
#manufacturing-view .cat-split:hover::before, #manufacturing-view .cat-split.active::before { border-color: var(--accent); }
#manufacturing-view:not(.right-on) .cat-split[data-split="detail"] { display: none; }
#manufacturing-view .cat-dock { padding: 0; gap: 0; overflow: hidden; }
#manufacturing-view .cat-dock .cat-dock-body { flex: 1; display: flex; flex-direction: column; gap: 10px; padding: 12px; overflow-y: auto; }
#manufacturing-view .cat-dock.collapsed .cat-dock-body { display: none; }
#manufacturing-view .cat-dock.collapsed { align-self: start; }
#manufacturing-view .mf-tabs { grid-template-columns: 1fr 1fr; }
#manufacturing-view .cat-project select { width: 100%; }
#manufacturing-view .mf-side-h { margin: 6px 0 0; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--ink-soft); }
#manufacturing-view .mf-loc > span { display: flex; flex-direction: column; min-width: 0; }
#manufacturing-view .mf-loc small { font-size: 11px; color: var(--ink-soft); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#manufacturing-view .mf-loc-code { font-family: Consolas, "SFMono-Regular", monospace; }
/* the right panel */
#manufacturing-view .mf-right { display: flex; flex-direction: column; min-width: 0; min-height: 0; border-left: 1px solid var(--line); background: var(--panel); overflow: hidden; }
#manufacturing-view .mf-right[hidden] { display: none; }
#manufacturing-view .mf-rtabs { display: flex; align-items: flex-end; gap: 2px; padding: 0 4px; border-bottom: 1px solid var(--line); flex: none; }
#manufacturing-view .mf-rtab { padding: 9px 10px 7px; border: none; border-bottom: 2px solid transparent; background: none; color: var(--ink-soft);
  cursor: pointer; font: inherit; font-size: 13px; white-space: nowrap; }
#manufacturing-view .mf-rtab:hover { color: var(--ink); }
#manufacturing-view .mf-rtab.on { color: var(--ink); border-bottom-color: var(--accent); font-weight: 600; }
#manufacturing-view .mf-rtabs .cat-close { margin: 0 0 4px auto; align-self: center; }
#manufacturing-view .mf-rpane { flex: 1; min-height: 0; }
#manufacturing-view .mf-rpane[hidden] { display: none !important; }
#manufacturing-view .mf-right .cat-detail { display: block; border-left: none; overflow-y: auto; }
#manufacturing-view .mf-empty-insp { text-align: center; padding: 48px 16px; }
#manufacturing-view .mf-ai-slot { flex: 1; min-height: 0; display: flex; flex-direction: column; }
#manufacturing-view #panel-assistant.mf-docked { display: flex; flex-direction: column; flex: 1; min-height: 0; padding: 0; }
:root[data-theme="etap"] #manufacturing-view .mf-right { background: #0b0b0b; border-color: #1c1c1c; }
:root[data-theme="etap"] #manufacturing-view .mf-rtabs { border-bottom-color: #262626; }
:root[data-theme="etap"] #manufacturing-view .mf-rtab { color: #a8a8a8; font-weight: 600; }
:root[data-theme="etap"] #manufacturing-view .mf-rtab.on { color: #fff; border-bottom-color: var(--etap-red); font-weight: 700; }
/* header buttons */
#manufacturing-view .cat-head-row { flex-wrap: wrap; }
#manufacturing-view .cat-head-row > div:first-child { flex: 1 1 260px; min-width: 0; }
#manufacturing-view .mf-head-btns { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; flex: none; }
#manufacturing-view .mf-head-btns [hidden] { display: none; }
#manufacturing-view .mf-btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--field); color: var(--ink); cursor: pointer; font: inherit; font-weight: 600; }
#manufacturing-view .mf-btn:hover { background: var(--hover); }
#manufacturing-view .mf-btn.on { background: var(--accent-soft, var(--hover)); border-color: var(--accent); }
#manufacturing-view .mf-btn-ico { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }
#manufacturing-view .mf-etap { font-style: normal; color: #e4002b; font-weight: 700; }
/* totals */
#manufacturing-view .mf-stats { display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 10px; margin: 0 0 14px; }
#manufacturing-view .mf-tile { display: flex; flex-direction: column; gap: 2px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
#manufacturing-view .mf-tile strong { font-size: 20px; font-variant-numeric: tabular-nums; }
#manufacturing-view .mf-tile span { font-size: 11.5px; color: var(--ink-soft); }
#manufacturing-view .mf-tile.warn strong { color: var(--warn, #b7791f); }
#manufacturing-view .mf-tile.ok strong { color: var(--ok, #2e7d32); }
/* tools */
#manufacturing-view .mf-tools { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 18px; margin: 0 0 12px; }
#manufacturing-view .mf-tools:empty { display: none; }
#manufacturing-view .mf-ferrules { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-soft); }
#manufacturing-view .mf-ferrules .cat-chip { color: var(--ink); }
#manufacturing-view .cat-chip.mf-twin { border-color: var(--accent); }
#manufacturing-view .mf-len { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; color: var(--ink-soft); }
#manufacturing-view .mf-len input { width: 90px; padding: 5px 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; }
#manufacturing-view .mf-len-hint { margin: 0; }
#manufacturing-view .mf-kinds { display: flex; flex-wrap: wrap; gap: 8px 16px; }
/* tables */
#manufacturing-view .mf-table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
#manufacturing-view .mf-table { width: 100%; border-collapse: collapse; font-size: 13px; }
#manufacturing-view .mf-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); font-weight: 600;
  padding: 9px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; background: var(--panel-2, transparent); position: sticky; top: 0; }
#manufacturing-view .mf-table td { padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
#manufacturing-view .mf-table tbody tr:last-child td { border-bottom: none; }
#manufacturing-view .mf-table td small { display: block; font-size: 11px; color: var(--ink-soft); margin-top: 2px; }
#manufacturing-view .mf-table .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
#manufacturing-view .mf-code { font-family: Consolas, "SFMono-Regular", monospace; }
#manufacturing-view .mf-term { color: var(--ink-soft); font-family: Consolas, "SFMono-Regular", monospace; }
#manufacturing-view .mf-refs { color: var(--ink-soft); font-size: 12px; }
#manufacturing-view .mf-fer { white-space: nowrap; font-size: 12px; }
#manufacturing-view .mf-dim { color: var(--ink-soft); font-style: italic; }
#manufacturing-view tr.mf-group td { background: var(--field); font-size: 12.5px; }
#manufacturing-view tr.mf-group em { font-style: normal; margin-left: 8px; color: var(--ink-soft); }
#manufacturing-view .mf-row-ico { width: 14px; height: 14px; fill: none; stroke: var(--accent); stroke-width: 1.8; vertical-align: -2px; margin-right: 6px; }
#manufacturing-view tr.mf-missing td:first-child { box-shadow: inset 3px 0 0 #e08a00; }
#manufacturing-view .mf-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #e08a00; margin-right: 6px; vertical-align: 1px; }
#manufacturing-view tr.mf-leaving td:first-child { box-shadow: inset 3px 0 0 var(--accent); }
#manufacturing-view .cat-chip.mf-out { margin-left: 6px; padding: 0 6px; color: var(--accent); border-color: var(--accent); }
#manufacturing-view .mf-go { display: inline-flex; padding: 3px; border: 1px solid transparent; border-radius: 5px; background: none; color: var(--ink-soft); cursor: pointer; }
#manufacturing-view .mf-go:hover { color: var(--accent); border-color: var(--accent); }
#manufacturing-view .mf-go-ico { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
#manufacturing-view .mf-label-text { display: inline-block; padding: 1px 8px; border: 1px solid var(--line); border-radius: 4px; background: var(--field); }
#manufacturing-view .cat-chip.mf-k-wire { border-color: #7aa7e0; }
#manufacturing-view .cat-chip.mf-k-terminal { border-color: #7cc49a; }
#manufacturing-view .cat-chip.mf-k-device { border-color: #e2b45c; }
/* orders */
#manufacturing-view .mf-order { cursor: pointer; }
#manufacturing-view .mf-order.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
#manufacturing-view .mf-progress { height: 6px; border-radius: 3px; background: var(--line); overflow: hidden; }
#manufacturing-view .mf-progress i { display: block; height: 100%; background: var(--accent); }
#manufacturing-view .mf-progress.big { height: 8px; margin-top: 14px; }
#manufacturing-view .mf-progress-lbl { margin: 4px 0 0; font-size: 12px; color: var(--ink-soft); text-align: right; }
#manufacturing-view .cat-badge.mf-st-todo { background: var(--field); color: var(--ink-soft); border-color: var(--line); }
#manufacturing-view .cat-badge.mf-st-in_progress { background: #e8f0fe; color: #1a4fa0; border-color: #a9c3f0; }
#manufacturing-view .cat-badge.mf-st-checked { background: #e7f3ec; color: #17663a; border-color: #9fd0b3; }
:root[data-theme="dark"] #manufacturing-view .cat-badge.mf-st-in_progress, :root[data-theme="etap"] #manufacturing-view .cat-badge.mf-st-in_progress { background: #13284a; color: #9cc0ff; border-color: #2c4f86; }
:root[data-theme="dark"] #manufacturing-view .cat-badge.mf-st-checked, :root[data-theme="etap"] #manufacturing-view .cat-badge.mf-st-checked { background: #12321f; color: #8fe0ad; border-color: #2b6a43; }
#manufacturing-view .cat-chip.mf-stale { background: #fdf1e3; color: #8a4b08; border-color: #f0c38d; }
:root[data-theme="dark"] #manufacturing-view .cat-chip.mf-stale, :root[data-theme="etap"] #manufacturing-view .cat-chip.mf-stale { background: #3a260d; color: #f3c27f; border-color: #7a5016; }
#manufacturing-view .cat-chip.mf-late { color: var(--error, #c0392b); border-color: currentColor; }
#manufacturing-view .mf-stale-box p { margin: 0 0 8px; }
#manufacturing-view .mf-steps { list-style: none; margin: 0 0 12px; padding: 0; display: flex; flex-direction: column; gap: 6px; }
#manufacturing-view .mf-steps .cat-toggle { font-size: 13px; color: var(--ink); }
#manufacturing-view .mf-form input, #manufacturing-view .mf-form select, #manufacturing-view .mf-form textarea {
  padding: 6px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 13px; }
#manufacturing-view .mf-hist { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }
#manufacturing-view .mf-hist small { display: block; color: var(--ink-soft); font-size: 11px; }
#manufacturing-view .cat-detail h4 { margin: 16px 0 8px; }
@media (max-width: 900px) {
  #manufacturing-view, #manufacturing-view.right-on { grid-template-columns: 1fr; grid-auto-rows: auto; overflow-y: auto; }
  #manufacturing-view > * { grid-column: auto !important; grid-row: auto !important; }
  #manufacturing-view .cat-split { display: none; }
  #manufacturing-view .mf-right { height: 70vh; }
}
`;
    document.head.appendChild(css);
  })();
})();
