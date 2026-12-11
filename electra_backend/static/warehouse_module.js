"use strict";
/* EtapX Model — the project data module of the module switcher of the
 * title bar (EtapX Schematic | EtapX Catalog | EtapX Model | ...).
 *
 * Same UI / UX as EtapX Catalog (catalog_module.js), same CSS classes:
 *   - a dockable panel (left / right / floating, collapsible) with the project
 *     explorer (the same as EtapX 3DInsight: EtapX Schematic ▣ and non-schematic
 *     EtapX Manage ○ projects, sub-projects under their parent), three tabs
 *     -- Fonctions (=, what a device is for; QElectroTech's "plant" field),
 *     Localisations (+, where it is mounted: building, room, cabinet), Arbre --
 *     the search and the categories of the tab. Functions and locations are
 *     independent IEC 81346 aspects: each record lists where it crosses the other;
 *   - cards in the centre, a "Nouvelle fonction / localisation" button
 *     (a modal, like "Nouvelle fonction");
 *   - the detail panel on the right: facts, the 3D scene, "Modifier" (edit form,
 *     delete), resizable columns;
 *   - the etap AI assistant docked on the right (the editor's own panel, moved
 *     here like in EtapX Manage): it reads the functions / locations
 *     (get_locations) and proposes changes that the person applies.
 * The 3D scene is never asked for: it is the EtapX 3DInsight model (.glb)
 * associated with the project (else with its parent project); each function /
 * location is shown on the object of that scene named like it (or the one chosen
 * in "Modifier"). API: /warehouse/projects/{id}/locations (warehouse.py).
 * Renaming / moving a code in use, or deleting it with reassignment, is a pipeline
 * change (rename_function_location: a revision, undoable) confirmed first.
 *
 * Uses app.js globals: state, getJSON, postJSON, goToEntity, openProject, esc;
 * catalog_module.js: window.electraSetModule / electraRegisterModule;
 * insight_module.js: window.electraInsight.show; assistant.js: #panel-assistant,
 * window.aiHost, window.aiUseProject.
 */
(function () {
  const view = document.getElementById("warehouse-view");
  if (!view) return;
  const $ = (id) => document.getElementById(id);
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));

  // ---- labels (7 languages; English is the fallback of t()) ------------------------------
  const TXT = {
    fr: {
      "mod.warehouse.desc": "Données des projets : installations, localisations, arbre", "mod.catalog.desc": "Bibliothèque de fonctions",
      "tbar.tagline.warehouse": "Modèle électrique du projet, assisté par l’IA.",
      "wh.dock": "Données du projet", "wh.project": "Projet", "wh.noproject": "Aucun projet",
      "wh.needproject": "Importez ou créez d'abord un projet dans EtapX Schematic.",
      "wh.tab.plants": "Installations", "wh.tab.locs": "Localisations", "wh.tab.tree": "Arbre",
      "wh.v.tree": "Arbre fonctionnel",
      "wh.search.plants": "Rechercher une installation…", "wh.search.locs": "Rechercher une localisation…", "wh.search.tree": "Filtrer (repère, fonction)…",
      "wh.title.plants": "Installations (=)", "wh.title.locs": "Localisations (+)", "wh.title.tree": "Arbre fonctionnel (IEC 81346)",
      "wh.sub.plants": "Les installations du projet : celles utilisées dans le schéma et celles créées ici. Chacune est montrée dans la scène 3D du projet.",
      "wh.sub.locs": "Les localisations du projet, rangées par installation. Chacune est montrée dans la scène 3D du projet.",
      "wh.sub.tree": "Installation (=) → Localisation (+) → appareils. Cliquez un appareil pour l'ouvrir dans l'éditeur schématique.",
      "wh.cat.allplants": "Toutes les installations", "wh.cat.alllocs": "Toutes les localisations", "wh.cat.used": "Utilisées dans le schéma",
      "wh.cat.unused": "Sans appareil", "wh.cat.in3d": "Visibles dans la scène 3D", "wh.cat.noplant": "Sans installation",
      "wh.new.plant": "Nouvelle installation", "wh.new.loc": "Nouvelle localisation",
      "wh.f.code": "Code", "wh.f.plant": "Installation", "wh.f.label": "Libellé", "wh.f.desc": "Description", "wh.f.object": "Objet de la scène 3D",
      "wh.f.object.auto": "Automatique (objet nommé comme le code ou le libellé)",
      "wh.noplant": "(aucune installation)", "wh.f.code.plant.ph": "=A1", "wh.f.code.loc.ph": "+CAB1",
      "wh.k.plant": "Installation", "wh.k.loc": "Localisation",
      "wh.uses": "{d} appareil(s)", "wh.folios": "{f} folio(s)", "wh.nlocs": "{n} localisation(s)", "wh.unused": "Sans appareil",
      "wh.undeclared": "Sans fiche", "wh.undeclared.tip": "Utilisé dans le schéma, sans fiche : modifiez-le pour en créer une",
      "wh.facts.devices": "Appareils", "wh.facts.folios": "Folios", "wh.facts.locs": "Localisations", "wh.facts.object": "Objet 3D",
      "wh.scene": "Scène 3D", "wh.scene.project": "Scène 3D du projet : {name}", "wh.scene.inherited": "Scène 3D de « {project} » : {name}",
      "wh.scene.none": "Aucune scène 3D n'est associée à ce projet : associez-lui un fichier .glb dans EtapX 3DInsight.",
      "wh.scene.open": "Ouvrir dans 3DInsight", "wh.scene.goto": "Associer dans 3DInsight",
      "wh.scene.obj": "Montré sur l'objet « {name} »", "wh.scene.obj.auto": "trouvé automatiquement", "wh.scene.obj.none": "Aucun objet de la scène ne porte ce code : la scène s'ouvre en entier. Choisissez un objet dans « Modifier ».",
      "wh.scene.badge": "Voir dans la scène 3D : {name}",
      "wh.edit": "Modifier", "wh.save": "Enregistrer", "wh.create": "Créer", "wh.cancel": "Annuler", "wh.delete": "Supprimer", "wh.close": "Fermer",
      "wh.saved": "Enregistré.", "wh.created": "« {code} » créé.", "wh.deleted": "« {code} » supprimé.",
      "wh.confirm.title": "Confirmer la modification",
      "wh.confirm.rename": "{d} appareil(s) et {f} folio(s) utilisent « {code} » : ils seront mis à jour (révision annulable dans EtapX Schematic).",
      "wh.confirm.go": "Confirmer",
      "wh.del.title": "Supprimer « {code} »",
      "wh.del.inuse": "{d} appareil(s) et {f} folio(s) utilisent ce code. Choisissez où les réaffecter : la fiche (libellé, description) est fusionnée dans la cible.",
      "wh.del.target": "Réaffecter à", "wh.del.confirm": "Supprimer et réaffecter", "wh.del.notarget": "Aucune autre {what} dans le projet : créez-en une d'abord.",
      "wh.del.ask": "Supprimer « {code} » ?", "wh.del.plantlocs": "Ses {n} localisation(s) sans appareil seront aussi supprimées.",
      "wh.empty.plants": "Aucune installation. Créez-en une ou demandez-la à l'assistant.", "wh.empty.locs": "Aucune localisation. Créez-en une ou demandez-la à l'assistant.",
      "wh.nomatch": "Aucun résultat.", "wh.manage.tree": "Projet non schématique : pas de schéma dans EtapX Schematic.",
      "wh.ai": "Assistant IA", "wh.ai.close": "Fermer l'assistant",
      "wh.ai.welcome": "Bonjour ! Je gère les installations (=) et localisations (+) de ce projet : je les liste, et je propose des créations, renommages ou suppressions que vous appliquez. La scène 3D est celle du projet.",
      "wh.ai.ph": "Ex. : Crée l'installation =B2 « Bâtiment B » avec les localisations +TGBT et +TD1",
      "wh.ai.sug.list": "Quelles sont les installations et localisations ?", "wh.ai.sug.plant": "Crée l'installation =B2 « Bâtiment B »",
      "wh.ai.sug.loc": "Crée la localisation +TGBT dans =B2", "wh.ai.sug.check": "Quelles localisations ne sont pas visibles dans la scène 3D ?",
      "wh.ai.applied": "Proposition de l'assistant appliquée.",
    },
    en: {
      "mod.warehouse.desc": "Project data: plants, locations, tree", "mod.catalog.desc": "Function library",
      "tbar.tagline.warehouse": "The project's electrical model, AI-assisted.",
      "wh.dock": "Project data", "wh.project": "Project", "wh.noproject": "No project",
      "wh.needproject": "Import or create a project in EtapX Schematic first.",
      "wh.tab.plants": "Plants", "wh.tab.locs": "Locations", "wh.tab.tree": "Tree", "wh.v.tree": "Functional tree",
      "wh.search.plants": "Search a plant…", "wh.search.locs": "Search a location…", "wh.search.tree": "Filter (reference, function)…",
      "wh.title.plants": "Plants (=)", "wh.title.locs": "Locations (+)", "wh.title.tree": "Functional tree (IEC 81346)",
      "wh.sub.plants": "The plants of the project: those used in the schematic and those created here. Each one is shown in the project's 3D scene.",
      "wh.sub.locs": "The locations of the project, by plant. Each one is shown in the project's 3D scene.",
      "wh.sub.tree": "Plant (=) → Location (+) → devices. Click a device to open it in the schematic editor.",
      "wh.cat.allplants": "All plants", "wh.cat.alllocs": "All locations", "wh.cat.used": "Used in the schematic",
      "wh.cat.unused": "No device", "wh.cat.in3d": "Visible in the 3D scene", "wh.cat.noplant": "No plant",
      "wh.new.plant": "New plant", "wh.new.loc": "New location",
      "wh.f.code": "Code", "wh.f.plant": "Plant", "wh.f.label": "Label", "wh.f.desc": "Description", "wh.f.object": "Object of the 3D scene",
      "wh.f.object.auto": "Automatic (object named like the code or label)",
      "wh.noplant": "(no plant)", "wh.f.code.plant.ph": "=A1", "wh.f.code.loc.ph": "+CAB1",
      "wh.k.plant": "Plant", "wh.k.loc": "Location",
      "wh.uses": "{d} device(s)", "wh.folios": "{f} folio(s)", "wh.nlocs": "{n} location(s)", "wh.unused": "No device",
      "wh.undeclared": "No record", "wh.undeclared.tip": "Used in the schematic, no record yet: edit it to create one",
      "wh.facts.devices": "Devices", "wh.facts.folios": "Folios", "wh.facts.locs": "Locations", "wh.facts.object": "3D object",
      "wh.scene": "3D scene", "wh.scene.project": "Project 3D scene: {name}", "wh.scene.inherited": "3D scene of “{project}”: {name}",
      "wh.scene.none": "No 3D scene is associated with this project: associate a .glb file with it in EtapX 3DInsight.",
      "wh.scene.open": "Open in 3DInsight", "wh.scene.goto": "Associate in 3DInsight",
      "wh.scene.obj": "Shown on the object “{name}”", "wh.scene.obj.auto": "found automatically", "wh.scene.obj.none": "No object of the scene carries this code: the whole scene opens. Choose an object in “Edit”.",
      "wh.scene.badge": "See in the 3D scene: {name}",
      "wh.edit": "Edit", "wh.save": "Save", "wh.create": "Create", "wh.cancel": "Cancel", "wh.delete": "Delete", "wh.close": "Close",
      "wh.saved": "Saved.", "wh.created": "“{code}” created.", "wh.deleted": "“{code}” deleted.",
      "wh.confirm.title": "Confirm the change",
      "wh.confirm.rename": "{d} device(s) and {f} folio(s) use “{code}”: they will be updated (a revision you can undo in EtapX Schematic).",
      "wh.confirm.go": "Confirm",
      "wh.del.title": "Delete “{code}”",
      "wh.del.inuse": "{d} device(s) and {f} folio(s) use this code. Choose where to reassign them: the record (label, description) is merged into the target.",
      "wh.del.target": "Reassign to", "wh.del.confirm": "Delete and reassign", "wh.del.notarget": "No other {what} in the project: create one first.",
      "wh.del.ask": "Delete “{code}”?", "wh.del.plantlocs": "Its {n} location(s) without devices will be deleted too.",
      "wh.empty.plants": "No plant. Create one or ask the assistant.", "wh.empty.locs": "No location. Create one or ask the assistant.",
      "wh.nomatch": "No result.", "wh.manage.tree": "Non-schematic project: no schematic in EtapX Schematic.",
      "wh.ai": "AI assistant", "wh.ai.close": "Close the assistant",
      "wh.ai.welcome": "Hello! I manage the plants (=) and locations (+) of this project: I list them and propose creations, renames or deletions that you apply. The 3D scene is the project's.",
      "wh.ai.ph": "E.g.: Create the plant =B2 “Building B” with the locations +TGBT and +TD1",
      "wh.ai.sug.list": "Which plants and locations are there?", "wh.ai.sug.plant": "Create the plant =B2 “Building B”",
      "wh.ai.sug.loc": "Create the location +TGBT in =B2", "wh.ai.sug.check": "Which locations are not visible in the 3D scene?",
      "wh.ai.applied": "Assistant proposal applied.",
    },
    de: {
      "mod.warehouse.desc": "Projektdaten: Anlagen, Orte, Baum", "mod.catalog.desc": "Funktionsbibliothek",
      "tbar.tagline.warehouse": "Elektrisches Projektmodell, KI-gestützt.",
      "wh.dock": "Projektdaten", "wh.project": "Projekt", "wh.noproject": "Kein Projekt",
      "wh.needproject": "Importieren oder erstellen Sie zuerst ein Projekt in EtapX Schematic.",
      "wh.tab.plants": "Anlagen", "wh.tab.locs": "Orte", "wh.tab.tree": "Baum", "wh.v.tree": "Funktionsbaum",
      "wh.search.plants": "Anlage suchen…", "wh.search.locs": "Ort suchen…", "wh.search.tree": "Filtern (Kennzeichen, Funktion)…",
      "wh.title.plants": "Anlagen (=)", "wh.title.locs": "Orte (+)", "wh.title.tree": "Funktionsbaum (IEC 81346)",
      "wh.sub.plants": "Die Anlagen des Projekts: im Schaltplan verwendete und hier angelegte. Jede wird in der 3D-Szene des Projekts gezeigt.",
      "wh.sub.locs": "Die Orte des Projekts, nach Anlage. Jeder wird in der 3D-Szene des Projekts gezeigt.",
      "wh.sub.tree": "Anlage (=) → Ort (+) → Geräte. Klicken Sie ein Gerät an, um es im Schaltplaneditor zu öffnen.",
      "wh.cat.allplants": "Alle Anlagen", "wh.cat.alllocs": "Alle Orte", "wh.cat.used": "Im Schaltplan verwendet",
      "wh.cat.unused": "Ohne Gerät", "wh.cat.in3d": "In der 3D-Szene sichtbar", "wh.cat.noplant": "Ohne Anlage",
      "wh.new.plant": "Neue Anlage", "wh.new.loc": "Neuer Ort",
      "wh.f.code": "Code", "wh.f.plant": "Anlage", "wh.f.label": "Bezeichnung", "wh.f.desc": "Beschreibung", "wh.f.object": "Objekt der 3D-Szene",
      "wh.f.object.auto": "Automatisch (Objekt mit dem Code oder der Bezeichnung als Name)", "wh.noplant": "(keine Anlage)",
      "wh.k.plant": "Anlage", "wh.k.loc": "Ort",
      "wh.uses": "{d} Gerät(e)", "wh.folios": "{f} Blatt/Blätter", "wh.nlocs": "{n} Ort(e)", "wh.unused": "Ohne Gerät",
      "wh.undeclared": "Ohne Datensatz", "wh.undeclared.tip": "Im Schaltplan verwendet, ohne Datensatz: bearbeiten, um einen anzulegen",
      "wh.facts.devices": "Geräte", "wh.facts.folios": "Blätter", "wh.facts.locs": "Orte", "wh.facts.object": "3D-Objekt",
      "wh.scene": "3D-Szene", "wh.scene.project": "3D-Szene des Projekts: {name}", "wh.scene.inherited": "3D-Szene von „{project}“: {name}",
      "wh.scene.none": "Diesem Projekt ist keine 3D-Szene zugeordnet: ordnen Sie ihm in EtapX 3DInsight eine .glb-Datei zu.",
      "wh.scene.open": "In 3DInsight öffnen", "wh.scene.goto": "In 3DInsight zuordnen",
      "wh.scene.obj": "Gezeigt am Objekt „{name}“", "wh.scene.obj.auto": "automatisch gefunden", "wh.scene.obj.none": "Kein Objekt der Szene trägt diesen Code: die ganze Szene wird geöffnet. Wählen Sie unter „Bearbeiten“ ein Objekt.",
      "wh.scene.badge": "In der 3D-Szene ansehen: {name}",
      "wh.edit": "Bearbeiten", "wh.save": "Speichern", "wh.create": "Anlegen", "wh.cancel": "Abbrechen", "wh.delete": "Löschen", "wh.close": "Schließen",
      "wh.saved": "Gespeichert.", "wh.created": "„{code}“ angelegt.", "wh.deleted": "„{code}“ gelöscht.",
      "wh.confirm.title": "Änderung bestätigen",
      "wh.confirm.rename": "{d} Gerät(e) und {f} Blatt/Blätter verwenden „{code}“: sie werden aktualisiert (Revision, in EtapX Schematic rückgängig zu machen).",
      "wh.confirm.go": "Bestätigen", "wh.del.title": "„{code}“ löschen",
      "wh.del.inuse": "{d} Gerät(e) und {f} Blatt/Blätter verwenden diesen Code. Wählen Sie eine neue Zuordnung: der Datensatz wird mit dem Ziel zusammengeführt.",
      "wh.del.target": "Neu zuordnen zu", "wh.del.confirm": "Löschen und neu zuordnen", "wh.del.notarget": "Kein(e) andere(r) {what} im Projekt: zuerst anlegen.",
      "wh.del.ask": "„{code}“ löschen?", "wh.del.plantlocs": "Ihre {n} Orte ohne Geräte werden ebenfalls gelöscht.",
      "wh.empty.plants": "Keine Anlage. Legen Sie eine an oder fragen Sie den Assistenten.", "wh.empty.locs": "Kein Ort. Legen Sie einen an oder fragen Sie den Assistenten.",
      "wh.nomatch": "Kein Ergebnis.", "wh.manage.tree": "Projekt ohne Schaltplan: kein Schaltplan in EtapX Schematic.",
      "wh.ai": "KI-Assistent", "wh.ai.close": "Assistent schließen",
      "wh.ai.welcome": "Hallo! Ich verwalte die Anlagen (=) und Orte (+) dieses Projekts: ich liste sie auf und schlage Anlagen, Umbenennungen oder Löschungen vor, die Sie anwenden. Die 3D-Szene ist die des Projekts.",
      "wh.ai.ph": "Z. B.: Lege die Anlage =B2 „Gebäude B“ mit den Orten +TGBT und +TD1 an",
      "wh.ai.sug.list": "Welche Anlagen und Orte gibt es?", "wh.ai.sug.plant": "Lege die Anlage =B2 „Gebäude B“ an",
      "wh.ai.sug.loc": "Lege den Ort +TGBT in =B2 an", "wh.ai.sug.check": "Welche Orte sind in der 3D-Szene nicht sichtbar?",
      "wh.ai.applied": "Vorschlag des Assistenten angewendet.",
    },
    es: {
      "mod.warehouse.desc": "Datos de los proyectos: instalaciones, ubicaciones, árbol", "mod.catalog.desc": "Biblioteca de funciones",
      "tbar.tagline.warehouse": "Modelo eléctrico del proyecto, asistido por IA.",
      "wh.dock": "Datos del proyecto", "wh.project": "Proyecto", "wh.noproject": "Ningún proyecto",
      "wh.needproject": "Importe o cree primero un proyecto en EtapX Schematic.",
      "wh.tab.plants": "Instalaciones", "wh.tab.locs": "Ubicaciones", "wh.tab.tree": "Árbol", "wh.v.tree": "Árbol funcional",
      "wh.search.plants": "Buscar una instalación…", "wh.search.locs": "Buscar una ubicación…", "wh.search.tree": "Filtrar (referencia, función)…",
      "wh.title.plants": "Instalaciones (=)", "wh.title.locs": "Ubicaciones (+)", "wh.title.tree": "Árbol funcional (IEC 81346)",
      "wh.sub.plants": "Las instalaciones del proyecto: las usadas en el esquema y las creadas aquí. Cada una se muestra en la escena 3D del proyecto.",
      "wh.sub.locs": "Las ubicaciones del proyecto, por instalación. Cada una se muestra en la escena 3D del proyecto.",
      "wh.sub.tree": "Instalación (=) → Ubicación (+) → aparatos. Haga clic en un aparato para abrirlo en el editor de esquemas.",
      "wh.cat.allplants": "Todas las instalaciones", "wh.cat.alllocs": "Todas las ubicaciones", "wh.cat.used": "Usadas en el esquema",
      "wh.cat.unused": "Sin aparato", "wh.cat.in3d": "Visibles en la escena 3D", "wh.cat.noplant": "Sin instalación",
      "wh.new.plant": "Nueva instalación", "wh.new.loc": "Nueva ubicación",
      "wh.f.code": "Código", "wh.f.plant": "Instalación", "wh.f.label": "Nombre", "wh.f.desc": "Descripción", "wh.f.object": "Objeto de la escena 3D",
      "wh.f.object.auto": "Automático (objeto con el nombre del código o del nombre)", "wh.noplant": "(sin instalación)",
      "wh.k.plant": "Instalación", "wh.k.loc": "Ubicación",
      "wh.uses": "{d} aparato(s)", "wh.folios": "{f} folio(s)", "wh.nlocs": "{n} ubicación(es)", "wh.unused": "Sin aparato",
      "wh.undeclared": "Sin ficha", "wh.undeclared.tip": "Usado en el esquema, sin ficha: edítelo para crearla",
      "wh.facts.devices": "Aparatos", "wh.facts.folios": "Folios", "wh.facts.locs": "Ubicaciones", "wh.facts.object": "Objeto 3D",
      "wh.scene": "Escena 3D", "wh.scene.project": "Escena 3D del proyecto: {name}", "wh.scene.inherited": "Escena 3D de «{project}»: {name}",
      "wh.scene.none": "Ninguna escena 3D está asociada a este proyecto: asóciele un archivo .glb en EtapX 3DInsight.",
      "wh.scene.open": "Abrir en 3DInsight", "wh.scene.goto": "Asociar en 3DInsight",
      "wh.scene.obj": "Mostrado en el objeto «{name}»", "wh.scene.obj.auto": "encontrado automáticamente", "wh.scene.obj.none": "Ningún objeto de la escena lleva este código: se abre la escena entera. Elija un objeto en «Editar».",
      "wh.scene.badge": "Ver en la escena 3D: {name}",
      "wh.edit": "Editar", "wh.save": "Guardar", "wh.create": "Crear", "wh.cancel": "Cancelar", "wh.delete": "Eliminar", "wh.close": "Cerrar",
      "wh.saved": "Guardado.", "wh.created": "«{code}» creado.", "wh.deleted": "«{code}» eliminado.",
      "wh.confirm.title": "Confirmar el cambio",
      "wh.confirm.rename": "{d} aparato(s) y {f} folio(s) usan «{code}»: se actualizarán (revisión que se puede deshacer en EtapX Schematic).",
      "wh.confirm.go": "Confirmar", "wh.del.title": "Eliminar «{code}»",
      "wh.del.inuse": "{d} aparato(s) y {f} folio(s) usan este código. Elija dónde reasignarlos: la ficha se fusiona en el destino.",
      "wh.del.target": "Reasignar a", "wh.del.confirm": "Eliminar y reasignar", "wh.del.notarget": "No hay otra {what} en el proyecto: cree una primero.",
      "wh.del.ask": "¿Eliminar «{code}»?", "wh.del.plantlocs": "Sus {n} ubicación(es) sin aparatos también se eliminarán.",
      "wh.empty.plants": "Ninguna instalación. Cree una o pídala al asistente.", "wh.empty.locs": "Ninguna ubicación. Cree una o pídala al asistente.",
      "wh.nomatch": "Ningún resultado.", "wh.manage.tree": "Proyecto no esquemático: sin esquema en EtapX Schematic.",
      "wh.ai": "Asistente IA", "wh.ai.close": "Cerrar el asistente",
      "wh.ai.welcome": "¡Hola! Gestiono las instalaciones (=) y ubicaciones (+) de este proyecto: las listo y propongo creaciones, cambios de nombre o eliminaciones que usted aplica. La escena 3D es la del proyecto.",
      "wh.ai.ph": "Ej.: Crea la instalación =B2 «Edificio B» con las ubicaciones +TGBT y +TD1",
      "wh.ai.sug.list": "¿Qué instalaciones y ubicaciones hay?", "wh.ai.sug.plant": "Crea la instalación =B2 «Edificio B»",
      "wh.ai.sug.loc": "Crea la ubicación +TGBT en =B2", "wh.ai.sug.check": "¿Qué ubicaciones no son visibles en la escena 3D?",
      "wh.ai.applied": "Propuesta del asistente aplicada.",
    },
    it: {
      "mod.warehouse.desc": "Dati dei progetti: impianti, ubicazioni, albero", "mod.catalog.desc": "Libreria di funzioni",
      "tbar.tagline.warehouse": "Modello elettrico del progetto, assistito dall’IA.",
      "wh.dock": "Dati del progetto", "wh.project": "Progetto", "wh.noproject": "Nessun progetto",
      "wh.needproject": "Importa o crea prima un progetto in EtapX Schematic.",
      "wh.tab.plants": "Impianti", "wh.tab.locs": "Ubicazioni", "wh.tab.tree": "Albero", "wh.v.tree": "Albero funzionale",
      "wh.search.plants": "Cerca un impianto…", "wh.search.locs": "Cerca un'ubicazione…", "wh.search.tree": "Filtra (sigla, funzione)…",
      "wh.title.plants": "Impianti (=)", "wh.title.locs": "Ubicazioni (+)", "wh.title.tree": "Albero funzionale (IEC 81346)",
      "wh.sub.plants": "Gli impianti del progetto: quelli usati nello schema e quelli creati qui. Ognuno è mostrato nella scena 3D del progetto.",
      "wh.sub.locs": "Le ubicazioni del progetto, per impianto. Ognuna è mostrata nella scena 3D del progetto.",
      "wh.sub.tree": "Impianto (=) → Ubicazione (+) → apparecchi. Fai clic su un apparecchio per aprirlo nell'editor degli schemi.",
      "wh.cat.allplants": "Tutti gli impianti", "wh.cat.alllocs": "Tutte le ubicazioni", "wh.cat.used": "Usati nello schema",
      "wh.cat.unused": "Senza apparecchi", "wh.cat.in3d": "Visibili nella scena 3D", "wh.cat.noplant": "Senza impianto",
      "wh.new.plant": "Nuovo impianto", "wh.new.loc": "Nuova ubicazione",
      "wh.f.code": "Codice", "wh.f.plant": "Impianto", "wh.f.label": "Nome", "wh.f.desc": "Descrizione", "wh.f.object": "Oggetto della scena 3D",
      "wh.f.object.auto": "Automatico (oggetto con il nome del codice o del nome)", "wh.noplant": "(nessun impianto)",
      "wh.k.plant": "Impianto", "wh.k.loc": "Ubicazione",
      "wh.uses": "{d} apparecchio/i", "wh.folios": "{f} foglio/i", "wh.nlocs": "{n} ubicazione/i", "wh.unused": "Senza apparecchi",
      "wh.undeclared": "Senza scheda", "wh.undeclared.tip": "Usato nello schema, senza scheda: modificalo per crearne una",
      "wh.facts.devices": "Apparecchi", "wh.facts.folios": "Fogli", "wh.facts.locs": "Ubicazioni", "wh.facts.object": "Oggetto 3D",
      "wh.scene": "Scena 3D", "wh.scene.project": "Scena 3D del progetto: {name}", "wh.scene.inherited": "Scena 3D di «{project}»: {name}",
      "wh.scene.none": "Nessuna scena 3D è associata a questo progetto: associagli un file .glb in EtapX 3DInsight.",
      "wh.scene.open": "Apri in 3DInsight", "wh.scene.goto": "Associa in 3DInsight",
      "wh.scene.obj": "Mostrato sull'oggetto «{name}»", "wh.scene.obj.auto": "trovato automaticamente", "wh.scene.obj.none": "Nessun oggetto della scena porta questo codice: si apre l'intera scena. Scegli un oggetto in «Modifica».",
      "wh.scene.badge": "Vedi nella scena 3D: {name}",
      "wh.edit": "Modifica", "wh.save": "Salva", "wh.create": "Crea", "wh.cancel": "Annulla", "wh.delete": "Elimina", "wh.close": "Chiudi",
      "wh.saved": "Salvato.", "wh.created": "«{code}» creato.", "wh.deleted": "«{code}» eliminato.",
      "wh.confirm.title": "Conferma la modifica",
      "wh.confirm.rename": "{d} apparecchio/i e {f} foglio/i usano «{code}»: saranno aggiornati (revisione annullabile in EtapX Schematic).",
      "wh.confirm.go": "Conferma", "wh.del.title": "Elimina «{code}»",
      "wh.del.inuse": "{d} apparecchio/i e {f} foglio/i usano questo codice. Scegli dove riassegnarli: la scheda viene unita alla destinazione.",
      "wh.del.target": "Riassegna a", "wh.del.confirm": "Elimina e riassegna", "wh.del.notarget": "Nessun altro {what} nel progetto: creane uno prima.",
      "wh.del.ask": "Eliminare «{code}»?", "wh.del.plantlocs": "Anche le sue {n} ubicazioni senza apparecchi saranno eliminate.",
      "wh.empty.plants": "Nessun impianto. Creane uno o chiedilo all'assistente.", "wh.empty.locs": "Nessuna ubicazione. Creane una o chiedila all'assistente.",
      "wh.nomatch": "Nessun risultato.", "wh.manage.tree": "Progetto non schematico: nessuno schema in EtapX Schematic.",
      "wh.ai": "Assistente IA", "wh.ai.close": "Chiudi l'assistente",
      "wh.ai.welcome": "Ciao! Gestisco gli impianti (=) e le ubicazioni (+) di questo progetto: li elenco e propongo creazioni, rinomine o eliminazioni che applichi tu. La scena 3D è quella del progetto.",
      "wh.ai.ph": "Es.: Crea l'impianto =B2 «Edificio B» con le ubicazioni +TGBT e +TD1",
      "wh.ai.sug.list": "Quali impianti e ubicazioni ci sono?", "wh.ai.sug.plant": "Crea l'impianto =B2 «Edificio B»",
      "wh.ai.sug.loc": "Crea l'ubicazione +TGBT in =B2", "wh.ai.sug.check": "Quali ubicazioni non sono visibili nella scena 3D?",
      "wh.ai.applied": "Proposta dell'assistente applicata.",
    },
    ja: {
      "mod.warehouse.desc": "プロジェクトデータ：設備、場所、ツリー", "mod.catalog.desc": "機能ライブラリ",
      "tbar.tagline.warehouse": "AI支援によるプロジェクトの電気モデル。",
      "wh.dock": "プロジェクトデータ", "wh.project": "プロジェクト", "wh.noproject": "プロジェクトなし",
      "wh.needproject": "まず EtapX Schematic でプロジェクトをインポートまたは作成してください。",
      "wh.tab.plants": "設備", "wh.tab.locs": "場所", "wh.tab.tree": "ツリー", "wh.v.tree": "機能ツリー",
      "wh.search.plants": "設備を検索…", "wh.search.locs": "場所を検索…", "wh.search.tree": "絞り込み（記号、機能）…",
      "wh.title.plants": "設備 (=)", "wh.title.locs": "場所 (+)", "wh.title.tree": "機能ツリー (IEC 81346)",
      "wh.sub.plants": "プロジェクトの設備：回路図で使われているものと、ここで作成したもの。それぞれプロジェクトの 3D シーンに表示されます。",
      "wh.sub.locs": "プロジェクトの場所（設備別）。それぞれプロジェクトの 3D シーンに表示されます。",
      "wh.sub.tree": "設備 (=) → 場所 (+) → 機器。機器をクリックすると回路図エディタで開きます。",
      "wh.cat.allplants": "すべての設備", "wh.cat.alllocs": "すべての場所", "wh.cat.used": "回路図で使用中",
      "wh.cat.unused": "機器なし", "wh.cat.in3d": "3D シーンに表示", "wh.cat.noplant": "設備なし",
      "wh.new.plant": "新しい設備", "wh.new.loc": "新しい場所",
      "wh.f.code": "コード", "wh.f.plant": "設備", "wh.f.label": "名称", "wh.f.desc": "説明", "wh.f.object": "3D シーンのオブジェクト",
      "wh.f.object.auto": "自動（コードまたは名称と同じ名前のオブジェクト）", "wh.noplant": "（設備なし）",
      "wh.k.plant": "設備", "wh.k.loc": "場所",
      "wh.uses": "機器 {d}", "wh.folios": "フォリオ {f}", "wh.nlocs": "場所 {n}", "wh.unused": "機器なし",
      "wh.undeclared": "レコードなし", "wh.undeclared.tip": "回路図で使用中、レコードなし：編集すると作成されます",
      "wh.facts.devices": "機器", "wh.facts.folios": "フォリオ", "wh.facts.locs": "場所", "wh.facts.object": "3D オブジェクト",
      "wh.scene": "3D シーン", "wh.scene.project": "プロジェクトの 3D シーン：{name}", "wh.scene.inherited": "「{project}」の 3D シーン：{name}",
      "wh.scene.none": "このプロジェクトには 3D シーンが関連付けられていません。EtapX 3DInsight で .glb ファイルを関連付けてください。",
      "wh.scene.open": "3DInsight で開く", "wh.scene.goto": "3DInsight で関連付け",
      "wh.scene.obj": "オブジェクト「{name}」に表示", "wh.scene.obj.auto": "自動検出", "wh.scene.obj.none": "このコードを持つオブジェクトがありません：シーン全体が開きます。「編集」でオブジェクトを選んでください。",
      "wh.scene.badge": "3D シーンで見る：{name}",
      "wh.edit": "編集", "wh.save": "保存", "wh.create": "作成", "wh.cancel": "キャンセル", "wh.delete": "削除", "wh.close": "閉じる",
      "wh.saved": "保存しました。", "wh.created": "「{code}」を作成しました。", "wh.deleted": "「{code}」を削除しました。",
      "wh.confirm.title": "変更の確認",
      "wh.confirm.rename": "機器 {d} 件とフォリオ {f} 件が「{code}」を使用しています。更新されます（EtapX Schematic で元に戻せるリビジョン）。",
      "wh.confirm.go": "確認", "wh.del.title": "「{code}」を削除",
      "wh.del.inuse": "機器 {d} 件とフォリオ {f} 件がこのコードを使用しています。再割り当て先を選んでください。レコードは割り当て先に統合されます。",
      "wh.del.target": "再割り当て先", "wh.del.confirm": "削除して再割り当て", "wh.del.notarget": "プロジェクトに他の{what}がありません：先に作成してください。",
      "wh.del.ask": "「{code}」を削除しますか？", "wh.del.plantlocs": "機器のない場所 {n} 件も削除されます。",
      "wh.empty.plants": "設備がありません。作成するか、アシスタントに依頼してください。", "wh.empty.locs": "場所がありません。作成するか、アシスタントに依頼してください。",
      "wh.nomatch": "該当なし。", "wh.manage.tree": "図面なしのプロジェクト：EtapX Schematic に図面はありません。",
      "wh.ai": "AI アシスタント", "wh.ai.close": "アシスタントを閉じる",
      "wh.ai.welcome": "こんにちは。このプロジェクトの設備 (=) と場所 (+) を管理します。一覧を示し、作成・名前変更・削除を提案します。適用するのはあなたです。3D シーンはプロジェクトのものです。",
      "wh.ai.ph": "例：設備 =B2「B 棟」を場所 +TGBT と +TD1 付きで作成",
      "wh.ai.sug.list": "設備と場所の一覧は？", "wh.ai.sug.plant": "設備 =B2「B 棟」を作成", "wh.ai.sug.loc": "=B2 に場所 +TGBT を作成",
      "wh.ai.sug.check": "3D シーンに表示されない場所は？", "wh.ai.applied": "アシスタントの提案を適用しました。",
    },
    zh: {
      "mod.warehouse.desc": "项目数据：装置、位置、树", "mod.catalog.desc": "功能库",
      "tbar.tagline.warehouse": "AI 辅助的项目电气模型。",
      "wh.dock": "项目数据", "wh.project": "项目", "wh.noproject": "没有项目",
      "wh.needproject": "请先在 EtapX Schematic 中导入或创建项目。",
      "wh.tab.plants": "装置", "wh.tab.locs": "位置", "wh.tab.tree": "树", "wh.v.tree": "功能树",
      "wh.search.plants": "搜索装置…", "wh.search.locs": "搜索位置…", "wh.search.tree": "筛选（标识、功能）…",
      "wh.title.plants": "装置 (=)", "wh.title.locs": "位置 (+)", "wh.title.tree": "功能树 (IEC 81346)",
      "wh.sub.plants": "项目的装置：原理图中使用的和在此创建的。每个都显示在项目的 3D 场景中。",
      "wh.sub.locs": "项目的位置，按装置分组。每个都显示在项目的 3D 场景中。",
      "wh.sub.tree": "装置 (=) → 位置 (+) → 设备。单击设备可在原理图编辑器中打开。",
      "wh.cat.allplants": "全部装置", "wh.cat.alllocs": "全部位置", "wh.cat.used": "原理图中使用", "wh.cat.unused": "无设备",
      "wh.cat.in3d": "在 3D 场景中可见", "wh.cat.noplant": "无装置",
      "wh.new.plant": "新装置", "wh.new.loc": "新位置",
      "wh.f.code": "代码", "wh.f.plant": "装置", "wh.f.label": "名称", "wh.f.desc": "说明", "wh.f.object": "3D 场景中的对象",
      "wh.f.object.auto": "自动（名称与代码或名称相同的对象）", "wh.noplant": "（无装置）",
      "wh.k.plant": "装置", "wh.k.loc": "位置",
      "wh.uses": "{d} 个设备", "wh.folios": "{f} 个图页", "wh.nlocs": "{n} 个位置", "wh.unused": "无设备",
      "wh.undeclared": "无记录", "wh.undeclared.tip": "在原理图中使用，尚无记录：编辑即可创建",
      "wh.facts.devices": "设备", "wh.facts.folios": "图页", "wh.facts.locs": "位置", "wh.facts.object": "3D 对象",
      "wh.scene": "3D 场景", "wh.scene.project": "项目 3D 场景：{name}", "wh.scene.inherited": "“{project}”的 3D 场景：{name}",
      "wh.scene.none": "此项目未关联 3D 场景：请在 EtapX 3DInsight 中为其关联 .glb 文件。",
      "wh.scene.open": "在 3DInsight 中打开", "wh.scene.goto": "在 3DInsight 中关联",
      "wh.scene.obj": "显示于对象“{name}”", "wh.scene.obj.auto": "自动找到", "wh.scene.obj.none": "场景中没有带此代码的对象：将打开整个场景。请在“编辑”中选择对象。",
      "wh.scene.badge": "在 3D 场景中查看：{name}",
      "wh.edit": "编辑", "wh.save": "保存", "wh.create": "创建", "wh.cancel": "取消", "wh.delete": "删除", "wh.close": "关闭",
      "wh.saved": "已保存。", "wh.created": "已创建“{code}”。", "wh.deleted": "已删除“{code}”。",
      "wh.confirm.title": "确认修改",
      "wh.confirm.rename": "{d} 个设备和 {f} 个图页使用“{code}”：它们将被更新（可在 EtapX Schematic 中撤销的修订）。",
      "wh.confirm.go": "确认", "wh.del.title": "删除“{code}”",
      "wh.del.inuse": "{d} 个设备和 {f} 个图页使用此代码。请选择重新分配的目标：记录将合并到目标中。",
      "wh.del.target": "重新分配到", "wh.del.confirm": "删除并重新分配", "wh.del.notarget": "项目中没有其他{what}：请先创建。",
      "wh.del.ask": "删除“{code}”？", "wh.del.plantlocs": "其下 {n} 个无设备的位置也将被删除。",
      "wh.empty.plants": "没有装置。请创建一个或询问助手。", "wh.empty.locs": "没有位置。请创建一个或询问助手。",
      "wh.nomatch": "无结果。", "wh.manage.tree": "无图纸项目：在 EtapX Schematic 中没有图纸。",
      "wh.ai": "AI 助手", "wh.ai.close": "关闭助手",
      "wh.ai.welcome": "您好！我管理此项目的装置 (=) 和位置 (+)：列出它们，并提出创建、重命名或删除的建议，由您应用。3D 场景为项目的场景。",
      "wh.ai.ph": "例如：创建装置 =B2“B 楼”，包含位置 +TGBT 和 +TD1",
      "wh.ai.sug.list": "有哪些装置和位置？", "wh.ai.sug.plant": "创建装置 =B2“B 楼”", "wh.ai.sug.loc": "在 =B2 中创建位置 +TGBT",
      "wh.ai.sug.check": "哪些位置在 3D 场景中不可见？", "wh.ai.applied": "已应用助手的建议。",
    },
  };
  // IEC 81346: "=" is the FUNCTION aspect (what a device is for: system, function) -- QElectroTech
  // stores it in its "plant" field; "+" is the LOCATION aspect (where it is mounted: building,
  // room, cabinet). Independent: a function spans several locations, a location holds several functions.
  const TXT2 = {
    fr: {
      "wh.insp": "Inspecteur", "wh.insp.none": "Sélectionnez une fonction ou une localisation pour l’afficher ici.", "wh.right.close": "Fermer le panneau",
      "mod.warehouse.desc": "Données des projets : fonctions (=), localisations (+), arbre",
      "wh.tab.plants": "Fonctions", "wh.tab.locs": "Localisations", "wh.tab.tree": "Arbre",
      "wh.tip.plants": "Fonctions (=) : à quoi servent les appareils (système, fonction)",
      "wh.tip.locs": "Localisations (+) : où les appareils sont montés (bâtiment, salle, armoire)",
      "wh.tip.tree": "Arbre fonction (=) → localisation (+) → appareils",
      "wh.search.plants": "Rechercher une fonction…",
      "wh.title.plants": "Fonctions (=)", "wh.title.locs": "Localisations (+)", "wh.title.tree": "Arbre fonctionnel (IEC 81346)",
      "wh.sub.plants": "À quoi servent les appareils : système ou fonction (aspect « = » de l'IEC 81346). Une fonction peut avoir des appareils dans plusieurs localisations.",
      "wh.sub.locs": "Où les appareils sont montés : bâtiment, salle, armoire (aspect « + » de l'IEC 81346). Une localisation peut contenir des appareils de plusieurs fonctions.",
      "wh.sub.tree": "Fonction (=) → localisation (+) → appareils. Cliquez un appareil pour l'ouvrir dans l'éditeur schématique.",
      "wh.cat.allplants": "Toutes les fonctions", "wh.cat.alllocs": "Toutes les localisations",
      "wh.cat.inloc": "Présentes dans {code}", "wh.cat.offn": "Contenant {code}",
      "wh.new.plant": "Nouvelle fonction", "wh.new.loc": "Nouvelle localisation",
      "wh.k.plant": "Fonction", "wh.k.loc": "Localisation", "wh.noplant": "(sans fonction)",
      "wh.empty.plants": "Aucune fonction. Créez-en une ou demandez-la à l'assistant.",
      "wh.chip.loc": "{d} appareil(s) dans {code}", "wh.chip.fn": "{d} appareil(s) de {code}",
      "wh.facts.aspect": "Aspect", "wh.aspect.plant": "Fonction (=) : à quoi ça sert", "wh.aspect.loc": "Localisation (+) : où c'est monté",
      "wh.cross.locs": "Localisations où elle a des appareils", "wh.cross.fns": "Fonctions présentes ici",
      "wh.cross.locs.none": "Aucun appareil de cette fonction n'a de localisation.", "wh.cross.fns.none": "Aucun appareil de cette localisation n'a de fonction.",
      "wh.def.plant": "Une fonction dit à quoi servent les appareils : un système ou une fonction (pompage, refroidissement, éclairage…). Une armoire ou une salle est une localisation.",
      "wh.def.loc": "Une localisation dit où les appareils sont montés : bâtiment, salle, armoire… Elle peut contenir des appareils de plusieurs fonctions.",
      "wh.f.code.plant.ph": "=POMPAGE", "wh.f.code.loc.ph": "+CAB1",
      "wh.f.label.plant.ph": "Station de pompage", "wh.f.label.loc.ph": "Armoire 1",
      "wh.tree.sum": "{p} fonction(s) · {l} localisation(s) · {d} appareil(s)",
      "wh.ai.welcome": "Bonjour ! Je gère les fonctions (=, à quoi servent les appareils) et les localisations (+, où ils sont montés) de ce projet : je les liste, et je propose des créations, renommages ou suppressions que vous appliquez. La scène 3D est celle du projet.",
      "wh.ai.ph": "Ex. : Crée la fonction =REFROID « Refroidissement » et la localisation +TGBT",
      "wh.ai.sug.list": "Quelles sont les fonctions et les localisations ?", "wh.ai.sug.plant": "Crée la fonction =REFROID « Refroidissement »",
      "wh.ai.sug.loc": "Crée la localisation +TGBT « Tableau général »", "wh.ai.sug.check": "Quelles localisations ne sont pas visibles dans la scène 3D ?",
      "wh.del.notarget": "Aucune autre {what} dans le projet : créez-en une d'abord.",
    },
    en: {
      "wh.insp": "Inspector", "wh.insp.none": "Select a function or a location to show it here.", "wh.right.close": "Close the panel",
      "mod.warehouse.desc": "Project data: functions (=), locations (+), tree",
      "wh.tab.plants": "Functions", "wh.tab.locs": "Locations", "wh.tab.tree": "Tree",
      "wh.tip.plants": "Functions (=): what the devices are for (system, function)",
      "wh.tip.locs": "Locations (+): where the devices are mounted (building, room, cabinet)",
      "wh.tip.tree": "Tree function (=) → location (+) → devices",
      "wh.search.plants": "Search a function…",
      "wh.title.plants": "Functions (=)", "wh.title.locs": "Locations (+)", "wh.title.tree": "Functional tree (IEC 81346)",
      "wh.sub.plants": "What the devices are for: system or function (IEC 81346 “=” aspect). A function can have devices in several locations.",
      "wh.sub.locs": "Where the devices are mounted: building, room, cabinet (IEC 81346 “+” aspect). A location can hold devices of several functions.",
      "wh.sub.tree": "Function (=) → location (+) → devices. Click a device to open it in the schematic editor.",
      "wh.cat.allplants": "All functions", "wh.cat.alllocs": "All locations",
      "wh.cat.inloc": "Present in {code}", "wh.cat.offn": "Holding {code}",
      "wh.new.plant": "New function", "wh.new.loc": "New location",
      "wh.k.plant": "Function", "wh.k.loc": "Location", "wh.noplant": "(no function)",
      "wh.empty.plants": "No function. Create one or ask the assistant.",
      "wh.chip.loc": "{d} device(s) in {code}", "wh.chip.fn": "{d} device(s) of {code}",
      "wh.facts.aspect": "Aspect", "wh.aspect.plant": "Function (=): what it is for", "wh.aspect.loc": "Location (+): where it is mounted",
      "wh.cross.locs": "Locations where it has devices", "wh.cross.fns": "Functions present here",
      "wh.cross.locs.none": "No device of this function has a location.", "wh.cross.fns.none": "No device of this location has a function.",
      "wh.def.plant": "A function tells what the devices are for: a system or a function (pumping, cooling, lighting…). A cabinet or a room is a location.",
      "wh.def.loc": "A location tells where the devices are mounted: building, room, cabinet… It can hold devices of several functions.",
      "wh.f.code.plant.ph": "=PUMPING", "wh.f.code.loc.ph": "+CAB1",
      "wh.f.label.plant.ph": "Pumping station", "wh.f.label.loc.ph": "Cabinet 1",
      "wh.tree.sum": "{p} function(s) · {l} location(s) · {d} device(s)",
      "wh.ai.welcome": "Hello! I manage the functions (=, what the devices are for) and locations (+, where they are mounted) of this project: I list them and propose creations, renames or deletions that you apply. The 3D scene is the project's.",
      "wh.ai.ph": "E.g.: Create the function =COOLING “Cooling” and the location +MSB",
      "wh.ai.sug.list": "Which functions and locations are there?", "wh.ai.sug.plant": "Create the function =COOLING “Cooling”",
      "wh.ai.sug.loc": "Create the location +MSB “Main switchboard”", "wh.ai.sug.check": "Which locations are not visible in the 3D scene?",
      "wh.del.notarget": "No other {what} in the project: create one first.",
    },
    de: {
      "wh.insp": "Inspektor", "wh.insp.none": "Wählen Sie eine Funktion oder einen Ort, um sie hier anzuzeigen.", "wh.right.close": "Bereich schließen",
      "mod.warehouse.desc": "Projektdaten: Funktionen (=), Orte (+), Baum",
      "wh.tab.plants": "Funktionen", "wh.tab.locs": "Orte", "wh.tab.tree": "Baum",
      "wh.tip.plants": "Funktionen (=): wozu die Geräte dienen (System, Funktion)", "wh.tip.locs": "Orte (+): wo die Geräte eingebaut sind (Gebäude, Raum, Schrank)",
      "wh.tip.tree": "Baum Funktion (=) → Ort (+) → Geräte", "wh.search.plants": "Funktion suchen…",
      "wh.title.plants": "Funktionen (=)", "wh.title.locs": "Orte (+)", "wh.title.tree": "Funktionsbaum (IEC 81346)",
      "wh.sub.plants": "Wozu die Geräte dienen: System oder Funktion (Aspekt „=“ der IEC 81346). Eine Funktion kann Geräte an mehreren Orten haben.",
      "wh.sub.locs": "Wo die Geräte eingebaut sind: Gebäude, Raum, Schrank (Aspekt „+“ der IEC 81346). Ein Ort kann Geräte mehrerer Funktionen enthalten.",
      "wh.sub.tree": "Funktion (=) → Ort (+) → Geräte. Klicken Sie ein Gerät an, um es im Schaltplaneditor zu öffnen.",
      "wh.cat.allplants": "Alle Funktionen", "wh.cat.alllocs": "Alle Orte", "wh.cat.inloc": "Vorhanden in {code}", "wh.cat.offn": "Mit {code}",
      "wh.new.plant": "Neue Funktion", "wh.new.loc": "Neuer Ort", "wh.k.plant": "Funktion", "wh.k.loc": "Ort", "wh.noplant": "(ohne Funktion)",
      "wh.empty.plants": "Keine Funktion. Legen Sie eine an oder fragen Sie den Assistenten.",
      "wh.chip.loc": "{d} Gerät(e) in {code}", "wh.chip.fn": "{d} Gerät(e) von {code}",
      "wh.facts.aspect": "Aspekt", "wh.aspect.plant": "Funktion (=): wozu es dient", "wh.aspect.loc": "Ort (+): wo es eingebaut ist",
      "wh.cross.locs": "Orte mit Geräten dieser Funktion", "wh.cross.fns": "Hier vorhandene Funktionen",
      "wh.cross.locs.none": "Kein Gerät dieser Funktion hat einen Ort.", "wh.cross.fns.none": "Kein Gerät dieses Orts hat eine Funktion.",
      "wh.def.plant": "Eine Funktion sagt, wozu die Geräte dienen: ein System oder eine Funktion (Pumpen, Kühlung, Beleuchtung…). Ein Schrank oder ein Raum ist ein Ort.",
      "wh.def.loc": "Ein Ort sagt, wo die Geräte eingebaut sind: Gebäude, Raum, Schrank… Er kann Geräte mehrerer Funktionen enthalten.",
      "wh.f.code.plant.ph": "=PUMPEN", "wh.f.label.plant.ph": "Pumpstation", "wh.f.label.loc.ph": "Schrank 1",
      "wh.tree.sum": "{p} Funktion(en) · {l} Ort(e) · {d} Gerät(e)",
      "wh.ai.welcome": "Hallo! Ich verwalte die Funktionen (=, wozu die Geräte dienen) und Orte (+, wo sie eingebaut sind) dieses Projekts: ich liste sie auf und schlage Änderungen vor, die Sie anwenden. Die 3D-Szene ist die des Projekts.",
      "wh.ai.ph": "Z. B.: Lege die Funktion =KUEHLUNG „Kühlung“ und den Ort +HV an",
      "wh.ai.sug.list": "Welche Funktionen und Orte gibt es?", "wh.ai.sug.plant": "Lege die Funktion =KUEHLUNG „Kühlung“ an",
      "wh.ai.sug.loc": "Lege den Ort +HV „Hauptverteilung“ an", "wh.ai.sug.check": "Welche Orte sind in der 3D-Szene nicht sichtbar?",
      "wh.del.notarget": "Kein(e) andere(r) {what} im Projekt: zuerst anlegen.",
    },
    es: {
      "wh.insp": "Inspector", "wh.insp.none": "Seleccione una función o una ubicación para mostrarla aquí.", "wh.right.close": "Cerrar el panel",
      "mod.warehouse.desc": "Datos de los proyectos: funciones (=), ubicaciones (+), árbol",
      "wh.tab.plants": "Funciones", "wh.tab.locs": "Ubicaciones", "wh.tab.tree": "Árbol",
      "wh.tip.plants": "Funciones (=): para qué sirven los aparatos (sistema, función)", "wh.tip.locs": "Ubicaciones (+): dónde están montados (edificio, sala, armario)",
      "wh.tip.tree": "Árbol función (=) → ubicación (+) → aparatos", "wh.search.plants": "Buscar una función…",
      "wh.title.plants": "Funciones (=)", "wh.title.locs": "Ubicaciones (+)", "wh.title.tree": "Árbol funcional (IEC 81346)",
      "wh.sub.plants": "Para qué sirven los aparatos: sistema o función (aspecto «=» de la IEC 81346). Una función puede tener aparatos en varias ubicaciones.",
      "wh.sub.locs": "Dónde están montados los aparatos: edificio, sala, armario (aspecto «+» de la IEC 81346). Una ubicación puede contener aparatos de varias funciones.",
      "wh.sub.tree": "Función (=) → ubicación (+) → aparatos. Haga clic en un aparato para abrirlo en el editor de esquemas.",
      "wh.cat.allplants": "Todas las funciones", "wh.cat.alllocs": "Todas las ubicaciones", "wh.cat.inloc": "Presentes en {code}", "wh.cat.offn": "Que contienen {code}",
      "wh.new.plant": "Nueva función", "wh.new.loc": "Nueva ubicación", "wh.k.plant": "Función", "wh.k.loc": "Ubicación", "wh.noplant": "(sin función)",
      "wh.empty.plants": "Ninguna función. Cree una o pídala al asistente.",
      "wh.chip.loc": "{d} aparato(s) en {code}", "wh.chip.fn": "{d} aparato(s) de {code}",
      "wh.facts.aspect": "Aspecto", "wh.aspect.plant": "Función (=): para qué sirve", "wh.aspect.loc": "Ubicación (+): dónde está montado",
      "wh.cross.locs": "Ubicaciones donde tiene aparatos", "wh.cross.fns": "Funciones presentes aquí",
      "wh.cross.locs.none": "Ningún aparato de esta función tiene ubicación.", "wh.cross.fns.none": "Ningún aparato de esta ubicación tiene función.",
      "wh.def.plant": "Una función indica para qué sirven los aparatos: un sistema o una función (bombeo, refrigeración, alumbrado…). Un armario o una sala es una ubicación.",
      "wh.def.loc": "Una ubicación indica dónde están montados los aparatos: edificio, sala, armario… Puede contener aparatos de varias funciones.",
      "wh.f.code.plant.ph": "=BOMBEO", "wh.f.label.plant.ph": "Estación de bombeo", "wh.f.label.loc.ph": "Armario 1",
      "wh.tree.sum": "{p} función(es) · {l} ubicación(es) · {d} aparato(s)",
      "wh.ai.welcome": "¡Hola! Gestiono las funciones (=, para qué sirven los aparatos) y las ubicaciones (+, dónde están montados) de este proyecto: las listo y propongo cambios que usted aplica. La escena 3D es la del proyecto.",
      "wh.ai.ph": "Ej.: Crea la función =REFRIG «Refrigeración» y la ubicación +CGBT",
      "wh.ai.sug.list": "¿Qué funciones y ubicaciones hay?", "wh.ai.sug.plant": "Crea la función =REFRIG «Refrigeración»",
      "wh.ai.sug.loc": "Crea la ubicación +CGBT «Cuadro general»", "wh.ai.sug.check": "¿Qué ubicaciones no son visibles en la escena 3D?",
      "wh.del.notarget": "No hay otra {what} en el proyecto: cree una primero.",
    },
    it: {
      "wh.insp": "Ispettore", "wh.insp.none": "Seleziona una funzione o un’ubicazione per mostrarla qui.", "wh.right.close": "Chiudi il pannello",
      "mod.warehouse.desc": "Dati dei progetti: funzioni (=), ubicazioni (+), albero",
      "wh.tab.plants": "Funzioni", "wh.tab.locs": "Ubicazioni", "wh.tab.tree": "Albero",
      "wh.tip.plants": "Funzioni (=): a cosa servono gli apparecchi (sistema, funzione)", "wh.tip.locs": "Ubicazioni (+): dove sono montati (edificio, sala, quadro)",
      "wh.tip.tree": "Albero funzione (=) → ubicazione (+) → apparecchi", "wh.search.plants": "Cerca una funzione…",
      "wh.title.plants": "Funzioni (=)", "wh.title.locs": "Ubicazioni (+)", "wh.title.tree": "Albero funzionale (IEC 81346)",
      "wh.sub.plants": "A cosa servono gli apparecchi: sistema o funzione (aspetto «=» della IEC 81346). Una funzione può avere apparecchi in più ubicazioni.",
      "wh.sub.locs": "Dove sono montati gli apparecchi: edificio, sala, quadro (aspetto «+» della IEC 81346). Un'ubicazione può contenere apparecchi di più funzioni.",
      "wh.sub.tree": "Funzione (=) → ubicazione (+) → apparecchi. Fai clic su un apparecchio per aprirlo nell'editor degli schemi.",
      "wh.cat.allplants": "Tutte le funzioni", "wh.cat.alllocs": "Tutte le ubicazioni", "wh.cat.inloc": "Presenti in {code}", "wh.cat.offn": "Che contengono {code}",
      "wh.new.plant": "Nuova funzione", "wh.new.loc": "Nuova ubicazione", "wh.k.plant": "Funzione", "wh.k.loc": "Ubicazione", "wh.noplant": "(senza funzione)",
      "wh.empty.plants": "Nessuna funzione. Creane una o chiedila all'assistente.",
      "wh.chip.loc": "{d} apparecchio/i in {code}", "wh.chip.fn": "{d} apparecchio/i di {code}",
      "wh.facts.aspect": "Aspetto", "wh.aspect.plant": "Funzione (=): a cosa serve", "wh.aspect.loc": "Ubicazione (+): dove è montato",
      "wh.cross.locs": "Ubicazioni con apparecchi di questa funzione", "wh.cross.fns": "Funzioni presenti qui",
      "wh.cross.locs.none": "Nessun apparecchio di questa funzione ha un'ubicazione.", "wh.cross.fns.none": "Nessun apparecchio di questa ubicazione ha una funzione.",
      "wh.def.plant": "Una funzione dice a cosa servono gli apparecchi: un sistema o una funzione (pompaggio, raffreddamento, illuminazione…). Un quadro o una sala è un'ubicazione.",
      "wh.def.loc": "Un'ubicazione dice dove sono montati gli apparecchi: edificio, sala, quadro… Può contenere apparecchi di più funzioni.",
      "wh.f.code.plant.ph": "=POMPAGGIO", "wh.f.label.plant.ph": "Stazione di pompaggio", "wh.f.label.loc.ph": "Quadro 1",
      "wh.tree.sum": "{p} funzione/i · {l} ubicazione/i · {d} apparecchio/i",
      "wh.ai.welcome": "Ciao! Gestisco le funzioni (=, a cosa servono gli apparecchi) e le ubicazioni (+, dove sono montati) di questo progetto: le elenco e propongo modifiche che applichi tu. La scena 3D è quella del progetto.",
      "wh.ai.ph": "Es.: Crea la funzione =RAFFR «Raffreddamento» e l'ubicazione +QGBT",
      "wh.ai.sug.list": "Quali funzioni e ubicazioni ci sono?", "wh.ai.sug.plant": "Crea la funzione =RAFFR «Raffreddamento»",
      "wh.ai.sug.loc": "Crea l'ubicazione +QGBT «Quadro generale»", "wh.ai.sug.check": "Quali ubicazioni non sono visibili nella scena 3D?",
      "wh.del.notarget": "Nessun'altra {what} nel progetto: creane una prima.",
    },
    ja: {
      "wh.insp": "インスペクター", "wh.insp.none": "機能または場所を選択すると、ここに表示されます。", "wh.right.close": "パネルを閉じる",
      "mod.warehouse.desc": "プロジェクトデータ：機能 (=)、場所 (+)、ツリー",
      "wh.tab.plants": "機能", "wh.tab.locs": "場所", "wh.tab.tree": "ツリー",
      "wh.tip.plants": "機能 (=)：機器の用途（システム、機能）", "wh.tip.locs": "場所 (+)：機器の設置場所（建物、部屋、盤）",
      "wh.tip.tree": "ツリー 機能 (=) → 場所 (+) → 機器", "wh.search.plants": "機能を検索…",
      "wh.title.plants": "機能 (=)", "wh.title.locs": "場所 (+)", "wh.title.tree": "機能ツリー (IEC 81346)",
      "wh.sub.plants": "機器の用途：システムまたは機能（IEC 81346 の「=」アスペクト）。1 つの機能が複数の場所に機器を持てます。",
      "wh.sub.locs": "機器の設置場所：建物、部屋、盤（IEC 81346 の「+」アスペクト）。1 つの場所に複数の機能の機器が入ります。",
      "wh.sub.tree": "機能 (=) → 場所 (+) → 機器。機器をクリックすると回路図エディタで開きます。",
      "wh.cat.allplants": "すべての機能", "wh.cat.alllocs": "すべての場所", "wh.cat.inloc": "{code} にある", "wh.cat.offn": "{code} を含む",
      "wh.new.plant": "新しい機能", "wh.new.loc": "新しい場所", "wh.k.plant": "機能", "wh.k.loc": "場所", "wh.noplant": "（機能なし）",
      "wh.empty.plants": "機能がありません。作成するか、アシスタントに依頼してください。",
      "wh.chip.loc": "{code} に機器 {d}", "wh.chip.fn": "{code} の機器 {d}",
      "wh.facts.aspect": "アスペクト", "wh.aspect.plant": "機能 (=)：用途", "wh.aspect.loc": "場所 (+)：設置場所",
      "wh.cross.locs": "この機能の機器がある場所", "wh.cross.fns": "ここにある機能",
      "wh.cross.locs.none": "この機能の機器には場所がありません。", "wh.cross.fns.none": "この場所の機器には機能がありません。",
      "wh.def.plant": "機能は機器の用途を表します：システムまたは機能（ポンプ、冷却、照明…）。盤や部屋は場所です。",
      "wh.def.loc": "場所は機器の設置場所を表します：建物、部屋、盤… 複数の機能の機器を含められます。",
      "wh.f.code.plant.ph": "=PUMP", "wh.f.label.plant.ph": "ポンプ場", "wh.f.label.loc.ph": "盤 1",
      "wh.tree.sum": "機能 {p} · 場所 {l} · 機器 {d}",
      "wh.ai.welcome": "こんにちは。このプロジェクトの機能 (=、機器の用途) と場所 (+、設置場所) を管理します。一覧を示し、変更を提案します。適用するのはあなたです。3D シーンはプロジェクトのものです。",
      "wh.ai.ph": "例：機能 =COOL「冷却」と場所 +MSB を作成",
      "wh.ai.sug.list": "機能と場所の一覧は？", "wh.ai.sug.plant": "機能 =COOL「冷却」を作成", "wh.ai.sug.loc": "場所 +MSB「主配電盤」を作成",
      "wh.ai.sug.check": "3D シーンに表示されない場所は？", "wh.del.notarget": "プロジェクトに他の{what}がありません：先に作成してください。",
    },
    zh: {
      "wh.insp": "检查器", "wh.insp.none": "选择一个功能或位置以在此显示。", "wh.right.close": "关闭面板",
      "mod.warehouse.desc": "项目数据：功能 (=)、位置 (+)、树",
      "wh.tab.plants": "功能", "wh.tab.locs": "位置", "wh.tab.tree": "树",
      "wh.tip.plants": "功能 (=)：设备的用途（系统、功能）", "wh.tip.locs": "位置 (+)：设备的安装位置（建筑、房间、柜）",
      "wh.tip.tree": "树 功能 (=) → 位置 (+) → 设备", "wh.search.plants": "搜索功能…",
      "wh.title.plants": "功能 (=)", "wh.title.locs": "位置 (+)", "wh.title.tree": "功能树 (IEC 81346)",
      "wh.sub.plants": "设备的用途：系统或功能（IEC 81346 的“=”方面）。一个功能可在多个位置有设备。",
      "wh.sub.locs": "设备的安装位置：建筑、房间、柜（IEC 81346 的“+”方面）。一个位置可包含多个功能的设备。",
      "wh.sub.tree": "功能 (=) → 位置 (+) → 设备。单击设备可在原理图编辑器中打开。",
      "wh.cat.allplants": "全部功能", "wh.cat.alllocs": "全部位置", "wh.cat.inloc": "位于 {code}", "wh.cat.offn": "包含 {code}",
      "wh.new.plant": "新功能", "wh.new.loc": "新位置", "wh.k.plant": "功能", "wh.k.loc": "位置", "wh.noplant": "（无功能）",
      "wh.empty.plants": "没有功能。请创建一个或询问助手。",
      "wh.chip.loc": "{code} 中有 {d} 个设备", "wh.chip.fn": "{code} 的 {d} 个设备",
      "wh.facts.aspect": "方面", "wh.aspect.plant": "功能 (=)：用途", "wh.aspect.loc": "位置 (+)：安装位置",
      "wh.cross.locs": "该功能设备所在的位置", "wh.cross.fns": "此处的功能",
      "wh.cross.locs.none": "该功能的设备没有位置。", "wh.cross.fns.none": "该位置的设备没有功能。",
      "wh.def.plant": "功能说明设备的用途：系统或功能（泵送、冷却、照明…）。柜或房间属于位置。",
      "wh.def.loc": "位置说明设备的安装地点：建筑、房间、柜… 可包含多个功能的设备。",
      "wh.f.code.plant.ph": "=PUMP", "wh.f.label.plant.ph": "泵站", "wh.f.label.loc.ph": "1 号柜",
      "wh.tree.sum": "{p} 个功能 · {l} 个位置 · {d} 个设备",
      "wh.ai.welcome": "您好！我管理此项目的功能 (=，设备的用途) 和位置 (+，安装位置)：列出它们并提出修改建议，由您应用。3D 场景为项目的场景。",
      "wh.ai.ph": "例如：创建功能 =COOL“冷却”和位置 +MSB",
      "wh.ai.sug.list": "有哪些功能和位置？", "wh.ai.sug.plant": "创建功能 =COOL“冷却”", "wh.ai.sug.loc": "创建位置 +MSB“主配电柜”",
      "wh.ai.sug.check": "哪些位置在 3D 场景中不可见？", "wh.del.notarget": "项目中没有其他{what}：请先创建。",
    },
  };
  // ---- identification of functions / locations from the 3D scene (scene_identify.py) -------------
  const TXT3 = {
    fr: {
      "wh.id.btn": "Interprétation de la maquette numérique", "wh.id.title": "Fonctions et localisations identifiées dans la scène 3D",
      "wh.id.intro": "Analyse des noms et de l’arborescence des objets de « {name} ». Une fonction reconnue avec certitude (≥ {pct} %) est une fonction de référence du catalogue, reprise telle quelle ; les autres sont créées comme fonctions spécifiques au projet, avec les fonctions de référence possibles (vous pourrez choisir). Chaque élément est associé à son objet 3D.",
      "wh.id.locs": "Localisations (+)", "wh.id.fns": "Fonctions (=)", "wh.id.none": "Aucune fonction ni localisation reconnue dans la scène 3D.",
      "wh.id.unrec": "Objets non reconnus : {list}", "wh.id.st.new": "Nouvelle", "wh.id.st.exists": "Existe déjà : sera complétée",
      "wh.id.st.linked": "Déjà associée", "wh.id.apply": "Créer la sélection", "wh.id.done": "{c} créée(s), {u} complétée(s) depuis la scène 3D.",
      "wh.id.nosel": "Sélectionnez au moins un élément.", "wh.id.obj": "Objet 3D : {name}", "wh.id.loc": "Localisation : {code}",
      "wh.id.cands": "Fonctions de référence possibles", "wh.id.why": "Justification", "wh.id.loading": "Analyse de la scène 3D…",
      "wh.id.noscene": "Associez d’abord une scène 3D (.glb) au projet dans EtapX 3DInsight.",
      "wh.origin.ref": "Référence", "wh.origin.proj": "Spécifique projet",
      "wh.origin.ref.tip": "Fonction de référence du catalogue, reprise telle quelle", "wh.origin.proj.tip": "Fonction spécifique au projet",
      "wh.cat.ref": "Fonctions de référence", "wh.cat.proj": "Spécifiques au projet", "wh.facts.origin": "Origine",
      "wh.prop": "Proposition (scène 3D)", "wh.prop.ref": "Fonction de référence : {name}", "wh.prop.choose": "Choisir",
      "wh.prop.chosen": "Choisie", "wh.prop.none": "Aucune : spécifique au projet",
      "wh.prop.choose.tip": "Prendre cette fonction de référence telle quelle (son nom et sa description remplacent le libellé et la description)",
      "wh.prop.date": "Identifiée le {date} depuis « {model} »", "wh.prop.nocands": "Aucune fonction de référence du catalogue ne correspond.",
      "wh.prop.chosen.msg": "Fonction de référence « {name} » choisie.", "wh.prop.unset.msg": "Fonction spécifique au projet.",
      "wh.planned": "prévue (scène 3D)", "wh.planned.tip": "Associée par l’identification de la scène 3D ; aucun appareil pour l’instant",
      "wh.ai.sug.identify": "Identifie les fonctions et localisations de la scène 3D",
    },
    en: {
      "wh.id.btn": "Digital model interpretation", "wh.id.title": "Functions and locations identified in the 3D scene",
      "wh.id.intro": "Analysis of the names and tree of the objects of “{name}”. A function recognised with certainty (≥ {pct} %) is a reference function of the catalogue, taken as is; the others are created as project-specific functions, with the possible reference functions (you can choose). Each item is linked to its 3D object.",
      "wh.id.locs": "Locations (+)", "wh.id.fns": "Functions (=)", "wh.id.none": "No function or location recognised in the 3D scene.",
      "wh.id.unrec": "Objects not recognised: {list}", "wh.id.st.new": "New", "wh.id.st.exists": "Already exists: will be completed",
      "wh.id.st.linked": "Already linked", "wh.id.apply": "Create the selection", "wh.id.done": "{c} created, {u} completed from the 3D scene.",
      "wh.id.nosel": "Select at least one item.", "wh.id.obj": "3D object: {name}", "wh.id.loc": "Location: {code}",
      "wh.id.cands": "Possible reference functions", "wh.id.why": "Justification", "wh.id.loading": "Analysing the 3D scene…",
      "wh.id.noscene": "First associate a 3D scene (.glb) with the project in EtapX 3DInsight.",
      "wh.origin.ref": "Reference", "wh.origin.proj": "Project-specific",
      "wh.origin.ref.tip": "Reference function of the catalogue, taken as is", "wh.origin.proj.tip": "Function specific to the project",
      "wh.cat.ref": "Reference functions", "wh.cat.proj": "Project-specific", "wh.facts.origin": "Origin",
      "wh.prop": "Proposal (3D scene)", "wh.prop.ref": "Reference function: {name}", "wh.prop.choose": "Choose",
      "wh.prop.chosen": "Chosen", "wh.prop.none": "None: project-specific",
      "wh.prop.choose.tip": "Take this reference function as is (its name and description replace the label and description)",
      "wh.prop.date": "Identified on {date} from “{model}”", "wh.prop.nocands": "No reference function of the catalogue matches.",
      "wh.prop.chosen.msg": "Reference function “{name}” chosen.", "wh.prop.unset.msg": "Project-specific function.",
      "wh.planned": "planned (3D scene)", "wh.planned.tip": "Linked by the identification of the 3D scene; no device yet",
      "wh.ai.sug.identify": "Identify the functions and locations of the 3D scene",
    },
    de: {
      "wh.id.btn": "Interpretation des digitalen Modells", "wh.id.title": "In der 3D-Szene erkannte Funktionen und Orte",
      "wh.id.intro": "Analyse der Namen und der Struktur der Objekte von „{name}“. Eine sicher erkannte Funktion (≥ {pct} %) ist eine Referenzfunktion des Katalogs und wird unverändert übernommen; die anderen werden als projektspezifische Funktionen angelegt, mit den möglichen Referenzfunktionen (zur Auswahl). Jedes Element wird mit seinem 3D-Objekt verknüpft.",
      "wh.id.locs": "Orte (+)", "wh.id.fns": "Funktionen (=)", "wh.id.none": "Keine Funktion und kein Ort in der 3D-Szene erkannt.",
      "wh.id.unrec": "Nicht erkannte Objekte: {list}", "wh.id.st.new": "Neu", "wh.id.st.exists": "Existiert bereits: wird ergänzt",
      "wh.id.st.linked": "Bereits verknüpft", "wh.id.apply": "Auswahl anlegen", "wh.id.done": "{c} angelegt, {u} ergänzt aus der 3D-Szene.",
      "wh.id.nosel": "Wählen Sie mindestens ein Element.", "wh.id.obj": "3D-Objekt: {name}", "wh.id.loc": "Ort: {code}",
      "wh.id.cands": "Mögliche Referenzfunktionen", "wh.id.why": "Begründung", "wh.id.loading": "3D-Szene wird analysiert…",
      "wh.id.noscene": "Verknüpfen Sie zuerst eine 3D-Szene (.glb) mit dem Projekt in EtapX 3DInsight.",
      "wh.origin.ref": "Referenz", "wh.origin.proj": "Projektspezifisch",
      "wh.origin.ref.tip": "Referenzfunktion des Katalogs, unverändert übernommen", "wh.origin.proj.tip": "Projektspezifische Funktion",
      "wh.cat.ref": "Referenzfunktionen", "wh.cat.proj": "Projektspezifisch", "wh.facts.origin": "Herkunft",
      "wh.prop": "Vorschlag (3D-Szene)", "wh.prop.ref": "Referenzfunktion: {name}", "wh.prop.choose": "Wählen",
      "wh.prop.chosen": "Gewählt", "wh.prop.none": "Keine: projektspezifisch",
      "wh.prop.choose.tip": "Diese Referenzfunktion unverändert übernehmen (Name und Beschreibung ersetzen Bezeichnung und Beschreibung)",
      "wh.prop.date": "Erkannt am {date} aus „{model}“", "wh.prop.nocands": "Keine Referenzfunktion des Katalogs passt.",
      "wh.prop.chosen.msg": "Referenzfunktion „{name}“ gewählt.", "wh.prop.unset.msg": "Projektspezifische Funktion.",
      "wh.planned": "geplant (3D-Szene)", "wh.planned.tip": "Durch die Erkennung der 3D-Szene verknüpft; noch kein Gerät",
      "wh.ai.sug.identify": "Erkenne die Funktionen und Orte der 3D-Szene",
    },
    es: {
      "wh.id.btn": "Interpretación de la maqueta digital", "wh.id.title": "Funciones y ubicaciones identificadas en la escena 3D",
      "wh.id.intro": "Análisis de los nombres y del árbol de los objetos de «{name}». Una función reconocida con certeza (≥ {pct} %) es una función de referencia del catálogo, tomada tal cual; las demás se crean como funciones específicas del proyecto, con las funciones de referencia posibles (podrá elegir). Cada elemento se asocia a su objeto 3D.",
      "wh.id.locs": "Ubicaciones (+)", "wh.id.fns": "Funciones (=)", "wh.id.none": "Ninguna función ni ubicación reconocida en la escena 3D.",
      "wh.id.unrec": "Objetos no reconocidos: {list}", "wh.id.st.new": "Nueva", "wh.id.st.exists": "Ya existe: se completará",
      "wh.id.st.linked": "Ya asociada", "wh.id.apply": "Crear la selección", "wh.id.done": "{c} creada(s), {u} completada(s) desde la escena 3D.",
      "wh.id.nosel": "Seleccione al menos un elemento.", "wh.id.obj": "Objeto 3D: {name}", "wh.id.loc": "Ubicación: {code}",
      "wh.id.cands": "Funciones de referencia posibles", "wh.id.why": "Justificación", "wh.id.loading": "Analizando la escena 3D…",
      "wh.id.noscene": "Asocie primero una escena 3D (.glb) al proyecto en EtapX 3DInsight.",
      "wh.origin.ref": "Referencia", "wh.origin.proj": "Específica del proyecto",
      "wh.origin.ref.tip": "Función de referencia del catálogo, tomada tal cual", "wh.origin.proj.tip": "Función específica del proyecto",
      "wh.cat.ref": "Funciones de referencia", "wh.cat.proj": "Específicas del proyecto", "wh.facts.origin": "Origen",
      "wh.prop": "Propuesta (escena 3D)", "wh.prop.ref": "Función de referencia: {name}", "wh.prop.choose": "Elegir",
      "wh.prop.chosen": "Elegida", "wh.prop.none": "Ninguna: específica del proyecto",
      "wh.prop.choose.tip": "Tomar esta función de referencia tal cual (su nombre y descripción sustituyen la etiqueta y la descripción)",
      "wh.prop.date": "Identificada el {date} desde «{model}»", "wh.prop.nocands": "Ninguna función de referencia del catálogo corresponde.",
      "wh.prop.chosen.msg": "Función de referencia «{name}» elegida.", "wh.prop.unset.msg": "Función específica del proyecto.",
      "wh.planned": "prevista (escena 3D)", "wh.planned.tip": "Asociada por la identificación de la escena 3D; aún sin equipos",
      "wh.ai.sug.identify": "Identifica las funciones y ubicaciones de la escena 3D",
    },
    it: {
      "wh.id.btn": "Interpretazione del modello digitale", "wh.id.title": "Funzioni e ubicazioni identificate nella scena 3D",
      "wh.id.intro": "Analisi dei nomi e dell’albero degli oggetti di «{name}». Una funzione riconosciuta con certezza (≥ {pct} %) è una funzione di riferimento del catalogo, ripresa così com’è; le altre sono create come funzioni specifiche del progetto, con le funzioni di riferimento possibili (potrà scegliere). Ogni elemento è associato al suo oggetto 3D.",
      "wh.id.locs": "Ubicazioni (+)", "wh.id.fns": "Funzioni (=)", "wh.id.none": "Nessuna funzione né ubicazione riconosciuta nella scena 3D.",
      "wh.id.unrec": "Oggetti non riconosciuti: {list}", "wh.id.st.new": "Nuova", "wh.id.st.exists": "Esiste già: sarà completata",
      "wh.id.st.linked": "Già associata", "wh.id.apply": "Crea la selezione", "wh.id.done": "{c} creata/e, {u} completata/e dalla scena 3D.",
      "wh.id.nosel": "Selezioni almeno un elemento.", "wh.id.obj": "Oggetto 3D: {name}", "wh.id.loc": "Ubicazione: {code}",
      "wh.id.cands": "Funzioni di riferimento possibili", "wh.id.why": "Motivazione", "wh.id.loading": "Analisi della scena 3D…",
      "wh.id.noscene": "Associ prima una scena 3D (.glb) al progetto in EtapX 3DInsight.",
      "wh.origin.ref": "Riferimento", "wh.origin.proj": "Specifica del progetto",
      "wh.origin.ref.tip": "Funzione di riferimento del catalogo, ripresa così com’è", "wh.origin.proj.tip": "Funzione specifica del progetto",
      "wh.cat.ref": "Funzioni di riferimento", "wh.cat.proj": "Specifiche del progetto", "wh.facts.origin": "Origine",
      "wh.prop": "Proposta (scena 3D)", "wh.prop.ref": "Funzione di riferimento: {name}", "wh.prop.choose": "Scegli",
      "wh.prop.chosen": "Scelta", "wh.prop.none": "Nessuna: specifica del progetto",
      "wh.prop.choose.tip": "Riprendere questa funzione di riferimento così com’è (nome e descrizione sostituiscono etichetta e descrizione)",
      "wh.prop.date": "Identificata il {date} da «{model}»", "wh.prop.nocands": "Nessuna funzione di riferimento del catalogo corrisponde.",
      "wh.prop.chosen.msg": "Funzione di riferimento «{name}» scelta.", "wh.prop.unset.msg": "Funzione specifica del progetto.",
      "wh.planned": "prevista (scena 3D)", "wh.planned.tip": "Associata dall’identificazione della scena 3D; ancora nessun apparecchio",
      "wh.ai.sug.identify": "Identifica le funzioni e le ubicazioni della scena 3D",
    },
    ja: {
      "wh.id.btn": "デジタルモデルの解釈", "wh.id.title": "3D シーンで識別された機能と位置",
      "wh.id.intro": "「{name}」のオブジェクトの名前とツリーを解析します。確実に認識された機能 (≥ {pct} %) はカタログの参照機能としてそのまま採用され、それ以外はプロジェクト固有の機能として、候補となる参照機能 (選択可能) とともに作成されます。各要素は 3D オブジェクトに関連付けられます。",
      "wh.id.locs": "位置 (+)", "wh.id.fns": "機能 (=)", "wh.id.none": "3D シーンで機能も位置も認識されませんでした。",
      "wh.id.unrec": "認識されなかったオブジェクト：{list}", "wh.id.st.new": "新規", "wh.id.st.exists": "既存：補完されます",
      "wh.id.st.linked": "関連付け済み", "wh.id.apply": "選択を作成", "wh.id.done": "3D シーンから {c} 件作成、{u} 件補完しました。",
      "wh.id.nosel": "少なくとも 1 つ選択してください。", "wh.id.obj": "3D オブジェクト：{name}", "wh.id.loc": "位置：{code}",
      "wh.id.cands": "候補となる参照機能", "wh.id.why": "根拠", "wh.id.loading": "3D シーンを解析中…",
      "wh.id.noscene": "まず EtapX 3DInsight でプロジェクトに 3D シーン (.glb) を関連付けてください。",
      "wh.origin.ref": "参照", "wh.origin.proj": "プロジェクト固有",
      "wh.origin.ref.tip": "カタログの参照機能 (そのまま採用)", "wh.origin.proj.tip": "プロジェクト固有の機能",
      "wh.cat.ref": "参照機能", "wh.cat.proj": "プロジェクト固有", "wh.facts.origin": "由来",
      "wh.prop": "提案 (3D シーン)", "wh.prop.ref": "参照機能：{name}", "wh.prop.choose": "選択",
      "wh.prop.chosen": "選択済み", "wh.prop.none": "なし：プロジェクト固有",
      "wh.prop.choose.tip": "この参照機能をそのまま採用 (名前と説明がラベルと説明を置き換えます)",
      "wh.prop.date": "{date} に「{model}」から識別", "wh.prop.nocands": "一致するカタログの参照機能はありません。",
      "wh.prop.chosen.msg": "参照機能「{name}」を選択しました。", "wh.prop.unset.msg": "プロジェクト固有の機能です。",
      "wh.planned": "予定 (3D シーン)", "wh.planned.tip": "3D シーンの識別で関連付け済み；まだ機器なし",
      "wh.ai.sug.identify": "3D シーンの機能と位置を識別して",
    },
    zh: {
      "wh.id.btn": "数字模型解读", "wh.id.title": "在 3D 场景中识别的功能和位置",
      "wh.id.intro": "分析“{name}”中对象的名称和层级。确定识别的功能 (≥ {pct} %) 是目录中的参考功能，按原样采用；其他功能作为项目专用功能创建，并列出可能的参考功能（可供选择）。每个元素都关联到其 3D 对象。",
      "wh.id.locs": "位置 (+)", "wh.id.fns": "功能 (=)", "wh.id.none": "3D 场景中未识别到功能或位置。",
      "wh.id.unrec": "未识别的对象：{list}", "wh.id.st.new": "新建", "wh.id.st.exists": "已存在：将补充",
      "wh.id.st.linked": "已关联", "wh.id.apply": "创建所选项", "wh.id.done": "已从 3D 场景创建 {c} 个，补充 {u} 个。",
      "wh.id.nosel": "请至少选择一项。", "wh.id.obj": "3D 对象：{name}", "wh.id.loc": "位置：{code}",
      "wh.id.cands": "可能的参考功能", "wh.id.why": "依据", "wh.id.loading": "正在分析 3D 场景…",
      "wh.id.noscene": "请先在 EtapX 3DInsight 中为项目关联 3D 场景 (.glb)。",
      "wh.origin.ref": "参考", "wh.origin.proj": "项目专用",
      "wh.origin.ref.tip": "目录中的参考功能，按原样采用", "wh.origin.proj.tip": "项目专用功能",
      "wh.cat.ref": "参考功能", "wh.cat.proj": "项目专用", "wh.facts.origin": "来源",
      "wh.prop": "提案（3D 场景）", "wh.prop.ref": "参考功能：{name}", "wh.prop.choose": "选择",
      "wh.prop.chosen": "已选择", "wh.prop.none": "无：项目专用",
      "wh.prop.choose.tip": "按原样采用此参考功能（其名称和描述将替换标签和描述）",
      "wh.prop.date": "于 {date} 从“{model}”识别", "wh.prop.nocands": "目录中没有匹配的参考功能。",
      "wh.prop.chosen.msg": "已选择参考功能“{name}”。", "wh.prop.unset.msg": "项目专用功能。",
      "wh.planned": "计划（3D 场景）", "wh.planned.tip": "由 3D 场景识别关联；尚无设备",
      "wh.ai.sug.identify": "识别 3D 场景中的功能和位置",
    },
  };
  const TXT4 = {
 "fr": {
  "wh.edit.plant": "Modifier la fonction {code}",
  "wh.edit.loc": "Modifier la localisation {code}",
  "wh.del.title.plant": "Supprimer la fonction {code}",
  "wh.del.title.loc": "Supprimer la localisation {code}",
  "wh.del.unused": "Aucun appareil ni folio ne l’utilise : seule sa fiche est supprimée (objet 3D, proposition comprise).",
  "wh.f.ref": "Fonction de référence",
  "wh.f.ref.none": "Aucune — fonction spécifique au projet",
  "wh.f.ref.proposed": "Proposées par la scène 3D",
  "wh.f.ref.hint": "Une fonction de référence est reprise telle quelle : son nom et sa description remplacent le libellé et la description.",
  "wh.f.code.hint": "Renommer un code utilisé met à jour ses appareils et ses folios (révision annulable, confirmation demandée).",
  "wh.act.edit": "Modifier",
  "wh.act.del": "Supprimer"
 },
 "en": {
  "wh.edit.plant": "Edit the function {code}",
  "wh.edit.loc": "Edit the location {code}",
  "wh.del.title.plant": "Delete the function {code}",
  "wh.del.title.loc": "Delete the location {code}",
  "wh.del.unused": "No device or folio uses it: only its record is deleted (3D object and proposal included).",
  "wh.f.ref": "Reference function",
  "wh.f.ref.none": "None — project-specific function",
  "wh.f.ref.proposed": "Proposed by the 3D scene",
  "wh.f.ref.hint": "A reference function is taken as is: its name and description replace the label and description.",
  "wh.f.code.hint": "Renaming a code in use updates its devices and folios (undoable revision, confirmation asked).",
  "wh.act.edit": "Edit",
  "wh.act.del": "Delete"
 },
 "de": {
  "wh.edit.plant": "Funktion {code} bearbeiten",
  "wh.edit.loc": "Ort {code} bearbeiten",
  "wh.del.title.plant": "Funktion {code} löschen",
  "wh.del.title.loc": "Ort {code} löschen",
  "wh.del.unused": "Kein Gerät und kein Blatt verwendet sie: nur der Datensatz wird gelöscht (einschließlich 3D-Objekt und Vorschlag).",
  "wh.f.ref": "Referenzfunktion",
  "wh.f.ref.none": "Keine — projektspezifische Funktion",
  "wh.f.ref.proposed": "Von der 3D-Szene vorgeschlagen",
  "wh.f.ref.hint": "Eine Referenzfunktion wird unverändert übernommen: Name und Beschreibung ersetzen Bezeichnung und Beschreibung.",
  "wh.f.code.hint": "Das Umbenennen eines verwendeten Codes aktualisiert Geräte und Blätter (rückgängig machbare Revision, mit Bestätigung).",
  "wh.act.edit": "Bearbeiten",
  "wh.act.del": "Löschen"
 },
 "es": {
  "wh.edit.plant": "Editar la función {code}",
  "wh.edit.loc": "Editar la ubicación {code}",
  "wh.del.title.plant": "Eliminar la función {code}",
  "wh.del.title.loc": "Eliminar la ubicación {code}",
  "wh.del.unused": "Ningún equipo ni folio la usa: solo se elimina su ficha (objeto 3D y propuesta incluidos).",
  "wh.f.ref": "Función de referencia",
  "wh.f.ref.none": "Ninguna — función específica del proyecto",
  "wh.f.ref.proposed": "Propuestas por la escena 3D",
  "wh.f.ref.hint": "Una función de referencia se toma tal cual: su nombre y descripción sustituyen la etiqueta y la descripción.",
  "wh.f.code.hint": "Renombrar un código en uso actualiza sus equipos y folios (revisión reversible, con confirmación).",
  "wh.act.edit": "Editar",
  "wh.act.del": "Eliminar"
 },
 "it": {
  "wh.edit.plant": "Modifica la funzione {code}",
  "wh.edit.loc": "Modifica l’ubicazione {code}",
  "wh.del.title.plant": "Elimina la funzione {code}",
  "wh.del.title.loc": "Elimina l’ubicazione {code}",
  "wh.del.unused": "Nessun apparecchio né foglio la usa: viene eliminata solo la scheda (oggetto 3D e proposta compresi).",
  "wh.f.ref": "Funzione di riferimento",
  "wh.f.ref.none": "Nessuna — funzione specifica del progetto",
  "wh.f.ref.proposed": "Proposte dalla scena 3D",
  "wh.f.ref.hint": "Una funzione di riferimento è ripresa così com’è: nome e descrizione sostituiscono etichetta e descrizione.",
  "wh.f.code.hint": "Rinominare un codice in uso aggiorna apparecchi e fogli (revisione annullabile, con conferma).",
  "wh.act.edit": "Modifica",
  "wh.act.del": "Elimina"
 },
 "ja": {
  "wh.edit.plant": "機能 {code} を編集",
  "wh.edit.loc": "位置 {code} を編集",
  "wh.del.title.plant": "機能 {code} を削除",
  "wh.del.title.loc": "位置 {code} を削除",
  "wh.del.unused": "機器や図面で使用されていません：レコードのみ削除されます (3D オブジェクトと提案を含む)。",
  "wh.f.ref": "参照機能",
  "wh.f.ref.none": "なし — プロジェクト固有の機能",
  "wh.f.ref.proposed": "3D シーンからの提案",
  "wh.f.ref.hint": "参照機能はそのまま採用されます：名前と説明がラベルと説明を置き換えます。",
  "wh.f.code.hint": "使用中のコードの名前を変更すると機器と図面が更新されます (元に戻せるリビジョン、確認あり)。",
  "wh.act.edit": "編集",
  "wh.act.del": "削除"
 },
 "zh": {
  "wh.edit.plant": "编辑功能 {code}",
  "wh.edit.loc": "编辑位置 {code}",
  "wh.del.title.plant": "删除功能 {code}",
  "wh.del.title.loc": "删除位置 {code}",
  "wh.del.unused": "没有设备或图页使用它：仅删除其记录（包括 3D 对象和提案）。",
  "wh.f.ref": "参考功能",
  "wh.f.ref.none": "无 — 项目专用功能",
  "wh.f.ref.proposed": "3D 场景建议",
  "wh.f.ref.hint": "参考功能按原样采用：其名称和描述将替换标签和描述。",
  "wh.f.code.hint": "重命名使用中的代码会更新其设备和图页（可撤销的修订，需确认）。",
  "wh.act.edit": "编辑",
  "wh.act.del": "删除"
 }
};
  const TXT5 = {
 "fr": {
  "wh.sel.count": "{n} sélectionné(s)",
  "wh.sel.detail": "{p} fonction(s), {l} localisation(s)",
  "wh.sel.all": "Tout sélectionner",
  "wh.sel.none": "Désélectionner",
  "wh.sel.del": "Supprimer la sélection",
  "wh.sel.tip": "Sélectionner (Ctrl+clic sur la carte)",
  "wh.sel.title": "Supprimer {n} élément(s)",
  "wh.sel.unused": "{n} sans appareil ni folio : supprimé(s) avec leur fiche (objet 3D et proposition compris).",
  "wh.sel.used": "{n} utilisé(s) par des appareils ou des folios :",
  "wh.sel.target.plant": "Fonctions utilisées : réaffecter leurs appareils à",
  "wh.sel.target.loc": "Localisations utilisées : réaffecter leurs appareils à",
  "wh.sel.keep": "Ne pas les supprimer (les garder)",
  "wh.sel.revisions": "Chaque réaffectation est une révision, annulable dans EtapX Schematic.",
  "wh.sel.done": "{d} élément(s) supprimé(s).",
  "wh.sel.kept": " {k} gardé(s) car utilisé(s).",
  "wh.sel.confirm": "Supprimer"
 },
 "en": {
  "wh.sel.count": "{n} selected",
  "wh.sel.detail": "{p} function(s), {l} location(s)",
  "wh.sel.all": "Select all",
  "wh.sel.none": "Clear selection",
  "wh.sel.del": "Delete the selection",
  "wh.sel.tip": "Select (Ctrl+click on the card)",
  "wh.sel.title": "Delete {n} item(s)",
  "wh.sel.unused": "{n} with no device or folio: deleted with their record (3D object and proposal included).",
  "wh.sel.used": "{n} used by devices or folios:",
  "wh.sel.target.plant": "Functions in use: reassign their devices to",
  "wh.sel.target.loc": "Locations in use: reassign their devices to",
  "wh.sel.keep": "Do not delete them (keep them)",
  "wh.sel.revisions": "Each reassignment is a revision, undoable in EtapX Schematic.",
  "wh.sel.done": "{d} item(s) deleted.",
  "wh.sel.kept": " {k} kept because in use.",
  "wh.sel.confirm": "Delete"
 },
 "de": {
  "wh.sel.count": "{n} ausgewählt",
  "wh.sel.detail": "{p} Funktion(en), {l} Ort(e)",
  "wh.sel.all": "Alle auswählen",
  "wh.sel.none": "Auswahl aufheben",
  "wh.sel.del": "Auswahl löschen",
  "wh.sel.tip": "Auswählen (Strg+Klick auf die Karte)",
  "wh.sel.title": "{n} Element(e) löschen",
  "wh.sel.unused": "{n} ohne Gerät und Blatt: mit ihrem Datensatz gelöscht (einschließlich 3D-Objekt und Vorschlag).",
  "wh.sel.used": "{n} von Geräten oder Blättern verwendet:",
  "wh.sel.target.plant": "Verwendete Funktionen: Geräte neu zuordnen zu",
  "wh.sel.target.loc": "Verwendete Orte: Geräte neu zuordnen zu",
  "wh.sel.keep": "Nicht löschen (behalten)",
  "wh.sel.revisions": "Jede Neuzuordnung ist eine Revision, in EtapX Schematic rückgängig zu machen.",
  "wh.sel.done": "{d} Element(e) gelöscht.",
  "wh.sel.kept": " {k} behalten, da verwendet.",
  "wh.sel.confirm": "Löschen"
 },
 "es": {
  "wh.sel.count": "{n} seleccionado(s)",
  "wh.sel.detail": "{p} función(es), {l} ubicación(es)",
  "wh.sel.all": "Seleccionar todo",
  "wh.sel.none": "Quitar selección",
  "wh.sel.del": "Eliminar la selección",
  "wh.sel.tip": "Seleccionar (Ctrl+clic en la tarjeta)",
  "wh.sel.title": "Eliminar {n} elemento(s)",
  "wh.sel.unused": "{n} sin equipos ni folios: eliminado(s) con su ficha (objeto 3D y propuesta incluidos).",
  "wh.sel.used": "{n} usado(s) por equipos o folios:",
  "wh.sel.target.plant": "Funciones usadas: reasignar sus equipos a",
  "wh.sel.target.loc": "Ubicaciones usadas: reasignar sus equipos a",
  "wh.sel.keep": "No eliminarlos (conservarlos)",
  "wh.sel.revisions": "Cada reasignación es una revisión, reversible en EtapX Schematic.",
  "wh.sel.done": "{d} elemento(s) eliminado(s).",
  "wh.sel.kept": " {k} conservado(s) por estar en uso.",
  "wh.sel.confirm": "Eliminar"
 },
 "it": {
  "wh.sel.count": "{n} selezionato/i",
  "wh.sel.detail": "{p} funzione/i, {l} ubicazione/i",
  "wh.sel.all": "Seleziona tutto",
  "wh.sel.none": "Deseleziona",
  "wh.sel.del": "Elimina la selezione",
  "wh.sel.tip": "Seleziona (Ctrl+clic sulla scheda)",
  "wh.sel.title": "Elimina {n} elemento/i",
  "wh.sel.unused": "{n} senza apparecchi né fogli: eliminato/i con la scheda (oggetto 3D e proposta compresi).",
  "wh.sel.used": "{n} usato/i da apparecchi o fogli:",
  "wh.sel.target.plant": "Funzioni usate: riassegnare i loro apparecchi a",
  "wh.sel.target.loc": "Ubicazioni usate: riassegnare i loro apparecchi a",
  "wh.sel.keep": "Non eliminarli (conservarli)",
  "wh.sel.revisions": "Ogni riassegnazione è una revisione, annullabile in EtapX Schematic.",
  "wh.sel.done": "{d} elemento/i eliminato/i.",
  "wh.sel.kept": " {k} conservato/i perché in uso.",
  "wh.sel.confirm": "Elimina"
 },
 "ja": {
  "wh.sel.count": "{n} 件選択",
  "wh.sel.detail": "機能 {p} 件、位置 {l} 件",
  "wh.sel.all": "すべて選択",
  "wh.sel.none": "選択を解除",
  "wh.sel.del": "選択を削除",
  "wh.sel.tip": "選択 (カードを Ctrl+クリック)",
  "wh.sel.title": "{n} 件を削除",
  "wh.sel.unused": "機器・図面のない {n} 件：レコードごと削除されます (3D オブジェクトと提案を含む)。",
  "wh.sel.used": "機器または図面で使用中の {n} 件：",
  "wh.sel.target.plant": "使用中の機能：機器の再割り当て先",
  "wh.sel.target.loc": "使用中の位置：機器の再割り当て先",
  "wh.sel.keep": "削除しない (残す)",
  "wh.sel.revisions": "各再割り当てはリビジョンとなり、EtapX Schematic で元に戻せます。",
  "wh.sel.done": "{d} 件を削除しました。",
  "wh.sel.kept": " 使用中のため {k} 件を残しました。",
  "wh.sel.confirm": "削除"
 },
 "zh": {
  "wh.sel.count": "已选择 {n} 项",
  "wh.sel.detail": "{p} 个功能，{l} 个位置",
  "wh.sel.all": "全选",
  "wh.sel.none": "取消选择",
  "wh.sel.del": "删除所选",
  "wh.sel.tip": "选择（在卡片上 Ctrl+单击）",
  "wh.sel.title": "删除 {n} 项",
  "wh.sel.unused": "{n} 项没有设备或图页：连同记录一起删除（包括 3D 对象和提案）。",
  "wh.sel.used": "{n} 项被设备或图页使用：",
  "wh.sel.target.plant": "使用中的功能：将其设备重新分配到",
  "wh.sel.target.loc": "使用中的位置：将其设备重新分配到",
  "wh.sel.keep": "不删除（保留）",
  "wh.sel.revisions": "每次重新分配都是一个修订，可在 EtapX Schematic 中撤销。",
  "wh.sel.done": "已删除 {d} 项。",
  "wh.sel.kept": " 因被使用保留 {k} 项。",
  "wh.sel.confirm": "删除"
 }
};
  const TXT6 = {
 "fr": {
  "wh.search.any": "Rechercher une fonction ou une localisation…",
  "wh.search.clear": "Effacer la recherche",
  "wh.search.tip": "Code, libellé, description, objet 3D, fonction de référence, codes liés — touche / pour rechercher, Entrée pour ouvrir le premier résultat, Échap pour effacer",
  "wh.search.sum": "{n} résultat(s) pour « {q} »",
  "wh.search.other": "{n} résultat(s) dans l’onglet {tab}",
  "wh.search.show": "Afficher",
  "wh.search.none": "Aucune fonction ni localisation ne correspond à « {q} »."
 },
 "en": {
  "wh.search.any": "Search a function or a location…",
  "wh.search.clear": "Clear the search",
  "wh.search.tip": "Code, label, description, 3D object, reference function, linked codes — press / to search, Enter to open the first result, Esc to clear",
  "wh.search.sum": "{n} result(s) for “{q}”",
  "wh.search.other": "{n} result(s) in the {tab} tab",
  "wh.search.show": "Show",
  "wh.search.none": "No function or location matches “{q}”."
 },
 "de": {
  "wh.search.any": "Funktion oder Ort suchen…",
  "wh.search.clear": "Suche löschen",
  "wh.search.tip": "Code, Bezeichnung, Beschreibung, 3D-Objekt, Referenzfunktion, verknüpfte Codes — / zum Suchen, Enter öffnet das erste Ergebnis, Esc löscht",
  "wh.search.sum": "{n} Ergebnis(se) für „{q}“",
  "wh.search.other": "{n} Ergebnis(se) im Reiter {tab}",
  "wh.search.show": "Anzeigen",
  "wh.search.none": "Keine Funktion und kein Ort passt zu „{q}“."
 },
 "es": {
  "wh.search.any": "Buscar una función o una ubicación…",
  "wh.search.clear": "Borrar la búsqueda",
  "wh.search.tip": "Código, nombre, descripción, objeto 3D, función de referencia, códigos vinculados — / para buscar, Intro abre el primer resultado, Esc borra",
  "wh.search.sum": "{n} resultado(s) para «{q}»",
  "wh.search.other": "{n} resultado(s) en la pestaña {tab}",
  "wh.search.show": "Mostrar",
  "wh.search.none": "Ninguna función ni ubicación coincide con «{q}»."
 },
 "it": {
  "wh.search.any": "Cerca una funzione o un’ubicazione…",
  "wh.search.clear": "Cancella la ricerca",
  "wh.search.tip": "Codice, etichetta, descrizione, oggetto 3D, funzione di riferimento, codici collegati — / per cercare, Invio apre il primo risultato, Esc cancella",
  "wh.search.sum": "{n} risultato/i per «{q}»",
  "wh.search.other": "{n} risultato/i nella scheda {tab}",
  "wh.search.show": "Mostra",
  "wh.search.none": "Nessuna funzione né ubicazione corrisponde a «{q}»."
 },
 "ja": {
  "wh.search.any": "機能または位置を検索…",
  "wh.search.clear": "検索をクリア",
  "wh.search.tip": "コード、ラベル、説明、3D オブジェクト、参照機能、関連コード — / で検索、Enter で最初の結果を開く、Esc でクリア",
  "wh.search.sum": "「{q}」の結果 {n} 件",
  "wh.search.other": "{tab} タブに {n} 件",
  "wh.search.show": "表示",
  "wh.search.none": "「{q}」に一致する機能・位置はありません。"
 },
 "zh": {
  "wh.search.any": "搜索功能或位置…",
  "wh.search.clear": "清除搜索",
  "wh.search.tip": "代码、标签、描述、3D 对象、参考功能、关联代码 — 按 / 搜索，Enter 打开第一个结果，Esc 清除",
  "wh.search.sum": "“{q}”共 {n} 个结果",
  "wh.search.other": "{tab} 选项卡中有 {n} 个结果",
  "wh.search.show": "显示",
  "wh.search.none": "没有与“{q}”匹配的功能或位置。"
 }
};
  const TXT7 = {
 "fr": {
  "wh.sub.chip": "Sous-projet : {p}",
  "wh.sub.more": "+{n} sous-projet(s)",
  "wh.sub.more.tip": "Aussi dans : {list}",
  "wh.sub.note": "Avec les fonctions et localisations de {n} sous-projet(s).",
  "wh.sub.readonly": "Définie dans le sous-projet « {p} » : modifiez-la dans ce projet.",
  "wh.sub.open": "Ouvrir le sous-projet",
  "wh.sub.projects": "Projets",
  "wh.sub.this": "ce projet",
  "wh.cat.thisproj": "Ce projet",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "Aucune scène 3D pour ce projet ; scènes de ses sous-projets : {list}.",
  "wh.subp.tree": "Sous-projet : {p}"
 },
 "en": {
  "wh.sub.chip": "Sub-project: {p}",
  "wh.sub.more": "+{n} sub-project(s)",
  "wh.sub.more.tip": "Also in: {list}",
  "wh.sub.note": "Including the functions and locations of {n} sub-project(s).",
  "wh.sub.readonly": "Defined in the sub-project “{p}”: edit it in that project.",
  "wh.sub.open": "Open the sub-project",
  "wh.sub.projects": "Projects",
  "wh.sub.this": "this project",
  "wh.cat.thisproj": "This project",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "No 3D scene for this project; scenes of its sub-projects: {list}.",
  "wh.subp.tree": "Sub-project: {p}"
 },
 "de": {
  "wh.sub.chip": "Teilprojekt: {p}",
  "wh.sub.more": "+{n} Teilprojekt(e)",
  "wh.sub.more.tip": "Auch in: {list}",
  "wh.sub.note": "Mit den Funktionen und Orten von {n} Teilprojekt(en).",
  "wh.sub.readonly": "Im Teilprojekt „{p}“ definiert: dort bearbeiten.",
  "wh.sub.open": "Teilprojekt öffnen",
  "wh.sub.projects": "Projekte",
  "wh.sub.this": "dieses Projekt",
  "wh.cat.thisproj": "Dieses Projekt",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "Keine 3D-Szene für dieses Projekt; Szenen der Teilprojekte: {list}.",
  "wh.subp.tree": "Teilprojekt: {p}"
 },
 "es": {
  "wh.sub.chip": "Subproyecto: {p}",
  "wh.sub.more": "+{n} subproyecto(s)",
  "wh.sub.more.tip": "También en: {list}",
  "wh.sub.note": "Con las funciones y ubicaciones de {n} subproyecto(s).",
  "wh.sub.readonly": "Definida en el subproyecto «{p}»: edítela en ese proyecto.",
  "wh.sub.open": "Abrir el subproyecto",
  "wh.sub.projects": "Proyectos",
  "wh.sub.this": "este proyecto",
  "wh.cat.thisproj": "Este proyecto",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "Ninguna escena 3D para este proyecto; escenas de sus subproyectos: {list}.",
  "wh.subp.tree": "Subproyecto: {p}"
 },
 "it": {
  "wh.sub.chip": "Sottoprogetto: {p}",
  "wh.sub.more": "+{n} sottoprogetto/i",
  "wh.sub.more.tip": "Anche in: {list}",
  "wh.sub.note": "Con le funzioni e le ubicazioni di {n} sottoprogetto/i.",
  "wh.sub.readonly": "Definita nel sottoprogetto «{p}»: modificala in quel progetto.",
  "wh.sub.open": "Apri il sottoprogetto",
  "wh.sub.projects": "Progetti",
  "wh.sub.this": "questo progetto",
  "wh.cat.thisproj": "Questo progetto",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "Nessuna scena 3D per questo progetto; scene dei sottoprogetti: {list}.",
  "wh.subp.tree": "Sottoprogetto: {p}"
 },
 "ja": {
  "wh.sub.chip": "サブプロジェクト：{p}",
  "wh.sub.more": "+サブプロジェクト {n} 件",
  "wh.sub.more.tip": "他の所在：{list}",
  "wh.sub.note": "サブプロジェクト {n} 件の機能と位置を含みます。",
  "wh.sub.readonly": "サブプロジェクト「{p}」で定義：そのプロジェクトで編集してください。",
  "wh.sub.open": "サブプロジェクトを開く",
  "wh.sub.projects": "プロジェクト",
  "wh.sub.this": "このプロジェクト",
  "wh.cat.thisproj": "このプロジェクト",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "このプロジェクトに 3D シーンはありません。サブプロジェクトのシーン：{list}。",
  "wh.subp.tree": "サブプロジェクト：{p}"
 },
 "zh": {
  "wh.sub.chip": "子项目：{p}",
  "wh.sub.more": "+{n} 个子项目",
  "wh.sub.more.tip": "也在：{list}",
  "wh.sub.note": "包括 {n} 个子项目的功能和位置。",
  "wh.sub.readonly": "在子项目“{p}”中定义：请在该项目中编辑。",
  "wh.sub.open": "打开子项目",
  "wh.sub.projects": "项目",
  "wh.sub.this": "本项目",
  "wh.cat.thisproj": "本项目",
  "wh.cat.subproj": "{p}",
  "wh.sub.scenes": "本项目没有 3D 场景；其子项目的场景：{list}。",
  "wh.subp.tree": "子项目：{p}"
 }
};
  const TXT8 = {
 "fr": {
  "wh.loading": "Chargement des fonctions et localisations…",
  "wh.loading.tree": "Chargement de l’arbre…",
  "wh.err.load": "Impossible de charger les fonctions et localisations : {e}",
  "wh.retry": "Réessayer",
  "wh.nodata.title": "Aucune donnée à afficher",
  "wh.nodata.own": "Ce projet n’a encore ni fonction (=) ni localisation (+) : aucun appareil ni folio n’en porte, et aucune n’a été créée ici.",
  "wh.nodata.subs": "Ni ce projet ni ses {n} sous-projet(s) n’ont de fonction (=) ou de localisation (+) : aucun appareil ni folio n’en porte, et aucune n’a été créée.",
  "wh.nodata.hint": "Créez-en une, identifiez-les depuis la scène 3D ou demandez à l’assistant.",
  "wh.nodata.hint2": "Créez-en une ou demandez à l’assistant.",
  "wh.nodata.tree": "Aucune donnée à afficher : aucun appareil ne porte de fonction ou de localisation."
 },
 "en": {
  "wh.loading": "Loading the functions and locations…",
  "wh.loading.tree": "Loading the tree…",
  "wh.err.load": "The functions and locations could not be loaded: {e}",
  "wh.retry": "Retry",
  "wh.nodata.title": "No data to show",
  "wh.nodata.own": "This project has no function (=) or location (+) yet: no device or folio carries one, and none was created here.",
  "wh.nodata.subs": "Neither this project nor its {n} sub-project(s) have a function (=) or location (+): no device or folio carries one, and none was created.",
  "wh.nodata.hint": "Create one, identify them from the 3D scene or ask the assistant.",
  "wh.nodata.hint2": "Create one or ask the assistant.",
  "wh.nodata.tree": "No data to show: no device carries a function or a location."
 },
 "de": {
  "wh.loading": "Funktionen und Orte werden geladen…",
  "wh.loading.tree": "Baum wird geladen…",
  "wh.err.load": "Funktionen und Orte konnten nicht geladen werden: {e}",
  "wh.retry": "Erneut versuchen",
  "wh.nodata.title": "Keine Daten anzuzeigen",
  "wh.nodata.own": "Dieses Projekt hat noch keine Funktion (=) und keinen Ort (+): kein Gerät und kein Blatt trägt einen, und hier wurde keiner angelegt.",
  "wh.nodata.subs": "Weder dieses Projekt noch seine {n} Teilprojekt(e) haben eine Funktion (=) oder einen Ort (+): kein Gerät und kein Blatt trägt einen, und keiner wurde angelegt.",
  "wh.nodata.hint": "Legen Sie einen an, erkennen Sie sie aus der 3D-Szene oder fragen Sie den Assistenten.",
  "wh.nodata.hint2": "Legen Sie einen an oder fragen Sie den Assistenten.",
  "wh.nodata.tree": "Keine Daten anzuzeigen: kein Gerät trägt eine Funktion oder einen Ort."
 },
 "es": {
  "wh.loading": "Cargando las funciones y ubicaciones…",
  "wh.loading.tree": "Cargando el árbol…",
  "wh.err.load": "No se pudieron cargar las funciones y ubicaciones: {e}",
  "wh.retry": "Reintentar",
  "wh.nodata.title": "No hay datos que mostrar",
  "wh.nodata.own": "Este proyecto aún no tiene función (=) ni ubicación (+): ningún equipo ni folio la lleva y no se creó ninguna aquí.",
  "wh.nodata.subs": "Ni este proyecto ni sus {n} subproyecto(s) tienen función (=) o ubicación (+): ningún equipo ni folio la lleva y no se creó ninguna.",
  "wh.nodata.hint": "Cree una, identifíquelas desde la escena 3D o pregunte al asistente.",
  "wh.nodata.hint2": "Cree una o pregunte al asistente.",
  "wh.nodata.tree": "No hay datos que mostrar: ningún equipo lleva función o ubicación."
 },
 "it": {
  "wh.loading": "Caricamento di funzioni e ubicazioni…",
  "wh.loading.tree": "Caricamento dell’albero…",
  "wh.err.load": "Impossibile caricare funzioni e ubicazioni: {e}",
  "wh.retry": "Riprova",
  "wh.nodata.title": "Nessun dato da mostrare",
  "wh.nodata.own": "Questo progetto non ha ancora funzioni (=) né ubicazioni (+): nessun apparecchio o foglio ne porta e qui non ne è stata creata nessuna.",
  "wh.nodata.subs": "Né questo progetto né i suoi {n} sottoprogetto/i hanno funzioni (=) o ubicazioni (+): nessun apparecchio o foglio ne porta e non ne è stata creata nessuna.",
  "wh.nodata.hint": "Creane una, identificale dalla scena 3D o chiedi all’assistente.",
  "wh.nodata.hint2": "Creane una o chiedi all’assistente.",
  "wh.nodata.tree": "Nessun dato da mostrare: nessun apparecchio porta una funzione o un’ubicazione."
 },
 "ja": {
  "wh.loading": "機能と位置を読み込み中…",
  "wh.loading.tree": "ツリーを読み込み中…",
  "wh.err.load": "機能と位置を読み込めませんでした：{e}",
  "wh.retry": "再試行",
  "wh.nodata.title": "表示するデータがありません",
  "wh.nodata.own": "このプロジェクトにはまだ機能 (=) も位置 (+) もありません。機器や図面にも設定されておらず、ここでも作成されていません。",
  "wh.nodata.subs": "このプロジェクトにも {n} 件のサブプロジェクトにも機能 (=) や位置 (+) はありません。",
  "wh.nodata.hint": "作成するか、3D シーンから識別するか、アシスタントに依頼してください。",
  "wh.nodata.hint2": "作成するか、アシスタントに依頼してください。",
  "wh.nodata.tree": "表示するデータがありません：機能や位置を持つ機器はありません。"
 },
 "zh": {
  "wh.loading": "正在加载功能和位置…",
  "wh.loading.tree": "正在加载树…",
  "wh.err.load": "无法加载功能和位置：{e}",
  "wh.retry": "重试",
  "wh.nodata.title": "没有可显示的数据",
  "wh.nodata.own": "本项目还没有功能 (=) 或位置 (+)：没有设备或图页使用，也未在此创建。",
  "wh.nodata.subs": "本项目及其 {n} 个子项目都没有功能 (=) 或位置 (+)。",
  "wh.nodata.hint": "请创建一个、从 3D 场景识别，或询问助手。",
  "wh.nodata.hint2": "请创建一个或询问助手。",
  "wh.nodata.tree": "没有可显示的数据：没有设备带有功能或位置。"
 }
};
  const TXT9 = {
 "fr": {
  "wh.diag.title": "Projets inclus",
  "wh.diag.project": "Projet",
  "wh.diag.devices": "Appareils",
  "wh.diag.fns": "Fonctions",
  "wh.diag.locs": "Localisations",
  "wh.diag.scene": "Scène 3D",
  "wh.diag.yes": "oui",
  "wh.diag.no": "—",
  "wh.diag.open": "Ouvrir",
  "wh.diag.identify": "Identifier depuis sa scène 3D",
  "wh.diag.uncoded": "{d} appareil(s) dans les schémas, mais aucun ne porte de fonction (=) ni de localisation (+).",
  "wh.diag.uncoded.some": "{d} appareil(s) sans fonction (=) ni localisation (+).",
  "wh.diag.tree": "Ces {d} appareil(s) n’ont ni fonction (=) ni localisation (+) : ils sont rangés sous « sans fonction » / « sans localisation ». Renseignez-les dans EtapX Schematic ou créez les fonctions et localisations ici.",
  "wh.diag.this": "(ce projet)"
 },
 "en": {
  "wh.diag.title": "Projects included",
  "wh.diag.project": "Project",
  "wh.diag.devices": "Devices",
  "wh.diag.fns": "Functions",
  "wh.diag.locs": "Locations",
  "wh.diag.scene": "3D scene",
  "wh.diag.yes": "yes",
  "wh.diag.no": "—",
  "wh.diag.open": "Open",
  "wh.diag.identify": "Identify from its 3D scene",
  "wh.diag.uncoded": "{d} device(s) in the schematics, but none carries a function (=) or a location (+).",
  "wh.diag.uncoded.some": "{d} device(s) without function (=) or location (+).",
  "wh.diag.tree": "These {d} device(s) have no function (=) or location (+): they are filed under “no function” / “no location”. Fill them in EtapX Schematic or create the functions and locations here.",
  "wh.diag.this": "(this project)"
 },
 "de": {
  "wh.diag.title": "Einbezogene Projekte",
  "wh.diag.project": "Projekt",
  "wh.diag.devices": "Geräte",
  "wh.diag.fns": "Funktionen",
  "wh.diag.locs": "Orte",
  "wh.diag.scene": "3D-Szene",
  "wh.diag.yes": "ja",
  "wh.diag.no": "—",
  "wh.diag.open": "Öffnen",
  "wh.diag.identify": "Aus seiner 3D-Szene erkennen",
  "wh.diag.uncoded": "{d} Gerät(e) in den Schaltplänen, aber keines trägt eine Funktion (=) oder einen Ort (+).",
  "wh.diag.uncoded.some": "{d} Gerät(e) ohne Funktion (=) und Ort (+).",
  "wh.diag.tree": "Diese {d} Gerät(e) haben weder Funktion (=) noch Ort (+). Ergänzen Sie sie in EtapX Schematic oder legen Sie die Funktionen und Orte hier an.",
  "wh.diag.this": "(dieses Projekt)"
 },
 "es": {
  "wh.diag.title": "Proyectos incluidos",
  "wh.diag.project": "Proyecto",
  "wh.diag.devices": "Equipos",
  "wh.diag.fns": "Funciones",
  "wh.diag.locs": "Ubicaciones",
  "wh.diag.scene": "Escena 3D",
  "wh.diag.yes": "sí",
  "wh.diag.no": "—",
  "wh.diag.open": "Abrir",
  "wh.diag.identify": "Identificar desde su escena 3D",
  "wh.diag.uncoded": "{d} equipo(s) en los esquemas, pero ninguno lleva función (=) ni ubicación (+).",
  "wh.diag.uncoded.some": "{d} equipo(s) sin función (=) ni ubicación (+).",
  "wh.diag.tree": "Estos {d} equipo(s) no tienen función (=) ni ubicación (+). Complételos en EtapX Schematic o cree aquí las funciones y ubicaciones.",
  "wh.diag.this": "(este proyecto)"
 },
 "it": {
  "wh.diag.title": "Progetti inclusi",
  "wh.diag.project": "Progetto",
  "wh.diag.devices": "Apparecchi",
  "wh.diag.fns": "Funzioni",
  "wh.diag.locs": "Ubicazioni",
  "wh.diag.scene": "Scena 3D",
  "wh.diag.yes": "sì",
  "wh.diag.no": "—",
  "wh.diag.open": "Apri",
  "wh.diag.identify": "Identifica dalla sua scena 3D",
  "wh.diag.uncoded": "{d} apparecchio/i negli schemi, ma nessuno porta una funzione (=) o un’ubicazione (+).",
  "wh.diag.uncoded.some": "{d} apparecchio/i senza funzione (=) né ubicazione (+).",
  "wh.diag.tree": "Questi {d} apparecchi non hanno funzione (=) né ubicazione (+). Completali in EtapX Schematic o crea qui funzioni e ubicazioni.",
  "wh.diag.this": "(questo progetto)"
 },
 "ja": {
  "wh.diag.title": "含まれるプロジェクト",
  "wh.diag.project": "プロジェクト",
  "wh.diag.devices": "機器",
  "wh.diag.fns": "機能",
  "wh.diag.locs": "位置",
  "wh.diag.scene": "3D シーン",
  "wh.diag.yes": "あり",
  "wh.diag.no": "—",
  "wh.diag.open": "開く",
  "wh.diag.identify": "その 3D シーンから識別",
  "wh.diag.uncoded": "図面に機器が {d} 件ありますが、機能 (=) や位置 (+) を持つものはありません。",
  "wh.diag.uncoded.some": "機能 (=) も位置 (+) もない機器 {d} 件。",
  "wh.diag.tree": "これら {d} 件の機器には機能 (=) も位置 (+) もありません。EtapX Schematic で設定するか、ここで作成してください。",
  "wh.diag.this": "(このプロジェクト)"
 },
 "zh": {
  "wh.diag.title": "包含的项目",
  "wh.diag.project": "项目",
  "wh.diag.devices": "设备",
  "wh.diag.fns": "功能",
  "wh.diag.locs": "位置",
  "wh.diag.scene": "3D 场景",
  "wh.diag.yes": "有",
  "wh.diag.no": "—",
  "wh.diag.open": "打开",
  "wh.diag.identify": "从其 3D 场景识别",
  "wh.diag.uncoded": "图纸中有 {d} 个设备，但都没有功能 (=) 或位置 (+)。",
  "wh.diag.uncoded.some": "{d} 个设备没有功能 (=) 和位置 (+)。",
  "wh.diag.tree": "这 {d} 个设备没有功能 (=) 和位置 (+)。请在 EtapX Schematic 中填写，或在此创建功能和位置。",
  "wh.diag.this": "(本项目)"
 }
};
  const TXT10 = {"fr": {"wh.id.cables": "Câbles, fils et chemins de câbles ignorés ({n}) : {list}"}, "en": {"wh.id.cables": "Cables, wires and cable trays left out ({n}): {list}"}, "de": {"wh.id.cables": "Kabel, Leitungen und Kabeltrassen ausgelassen ({n}): {list}"}, "es": {"wh.id.cables": "Cables, hilos y bandejas ignorados ({n}): {list}"}, "it": {"wh.id.cables": "Cavi, fili e passerelle ignorati ({n}): {list}"}, "ja": {"wh.id.cables": "除外したケーブル・電線・ケーブルラック ({n})：{list}"}, "zh": {"wh.id.cables": "已忽略的电缆、导线和桥架 ({n})：{list}"}};
  // identification dialog by domain (System / Electric / Mechanic), multiple selection (user request 2026-11-05)
  const TXT11 = {
    fr: { "wh.id.dom.accessory": "Accessoires", "wh.id.dom.accessory.sub": "accessoires : leur classification est enregistrée", "wh.id.objs": "{n} objets 3D : {list}", "wh.id.dom.system": "Système", "wh.id.dom.electric": "Électrique", "wh.id.dom.mechanic": "Mécanique",
      "wh.id.dom.system.sub": "localisations (+) et fonctions (=) : créées ou complétées dans le modèle",
      "wh.id.dom.electric.sub": "objets électriques : leur classification est enregistrée",
      "wh.id.dom.mechanic.sub": "objets mécaniques : leur classification est enregistrée",
      "wh.id.k.equipment": "Équipements", "wh.id.k.terminal_strip": "Borniers", "wh.id.k.terminal": "Bornes", "wh.id.in": "Incluse dans", "wh.id.in.none": "— aucune —", "wh.id.on": "Monté sur", "wh.id.via.manual": "à la main", "wh.id.via.prop": "propriété", "wh.id.via.tree": "arborescence 3D", "wh.id.members": "{n} objet(s) : {list}", "wh.env": "Environnement", "wh.env.none": "aucun (règles par défaut)", "wh.env.inh": "hérité du projet parent", "wh.env.tip": "L'environnement client du projet (EtapX Admin) : ses règles d'analyse du jumeau numérique s'appliquent. Il se change dans EtapX Manage.", "wh.id.close": "Fermer l'analyse", "wh.id.back": "Revenir aux fonctions / localisations", "wh.id.norms": "Normes de l'analyse", "wh.id.norms.none": "aucune", "wh.id.norms.run": "Relancer l'analyse avec ces normes", "wh.id.norms.help": "Les normes cochées apportent leur vocabulaire (localisations et fonctions de votre métier) et des contrôles de conformité. Le choix est gardé pour les analyses suivantes du projet.", "wh.id.conf": "Conformité aux normes", "wh.id.conf.counts": "{w} avertissement(s) · {i} information(s)", "wh.id.conf.nonblock": "Ne bloque pas la validation : les écarts sont signalés pour être corrigés dans la maquette ou le projet.", "wh.id.conf.ok": "Aucun écart trouvé par les contrôles des normes sélectionnées.", "wh.id.conf.off": "Aucune norme sélectionnée : pas de contrôle de conformité.", "wh.id.conf.out": "Hors maquette 3D", "wh.id.conf.disclaimer": "Contrôles EtapX inspirés des normes : ils ne valent pas certification.", "wh.id.conf.w": "Avertissement", "wh.id.conf.i": "Information", "wh.id.strip.terms": "{n} borne(s) : {list}", "wh.id.strip.rule": "déduit des bornes", "wh.id.k.cable": "Câbles", "wh.id.k.wire": "Fils",
      "wh.id.k.connector": "Connecteurs", "wh.id.k.rail": "Rails", "wh.id.k.mounting_plate": "Plaques de montage",
      "wh.id.k.duct": "Chemins de câbles / goulottes", "wh.id.k.accessory": "Accessoires",
      "wh.id.q": "Filtrer : code, nom, objet 3D…", "wh.id.all": "Tout sélectionner", "wh.id.clear": "Tout désélectionner",
      "wh.id.prop": "Sélection proposée", "wh.id.hideold": "Masquer les éléments existants ou validés",
      "wh.id.sel": "{n} sélectionné(s) sur {t}", "wh.id.validate": "Valider la sélection ({n})", "wh.id.st.validated": "Déjà validé",
      "wh.id.rule.def": "règle par défaut", "wh.id.fn": "Fonction : {code}",
      "wh.id.tip": "Proposition : les éléments nouveaux sont cochés. Maj+clic coche ou décoche une plage ; un clic sur la ligne coche ou décoche ; la case d'un groupe agit sur tous ses éléments visibles.",
      "wh.id.nomatch": "Aucun élément ne correspond au filtre.", "wh.id.domnone": "Aucun objet reconnu dans ce domaine.",
      "wh.id.done2": "{c} créée(s), {u} complétée(s), {v} objet(s) validé(s) depuis la scène 3D.", "wh.id.selgrp": "Sélectionner le groupe {name}" },
    en: { "wh.id.dom.accessory": "Accessories", "wh.id.dom.accessory.sub": "accessories: their classification is recorded", "wh.id.objs": "{n} 3D objects: {list}", "wh.id.dom.system": "System", "wh.id.dom.electric": "Electric", "wh.id.dom.mechanic": "Mechanic",
      "wh.id.dom.system.sub": "locations (+) and functions (=): created or completed in the model",
      "wh.id.dom.electric.sub": "electrical objects: their classification is recorded",
      "wh.id.dom.mechanic.sub": "mechanical objects: their classification is recorded",
      "wh.id.k.equipment": "Equipment", "wh.id.k.terminal_strip": "Terminal strips", "wh.id.k.terminal": "Terminals", "wh.id.in": "Included in", "wh.id.in.none": "— none —", "wh.id.on": "Mounted on", "wh.id.via.manual": "by hand", "wh.id.via.prop": "property", "wh.id.via.tree": "3D tree", "wh.id.members": "{n} object(s): {list}", "wh.env": "Environment", "wh.env.none": "none (default rules)", "wh.env.inh": "inherited from the parent project", "wh.env.tip": "The customer environment of the project (EtapX Admin): its digital twin analysis rules apply. It is changed in EtapX Manage.", "wh.id.close": "Close the analysis", "wh.id.back": "Back to the functions / locations", "wh.id.norms": "Standards of the analysis", "wh.id.norms.none": "none", "wh.id.norms.run": "Run the analysis again with these standards", "wh.id.norms.help": "The ticked standards bring their vocabulary (locations and functions of your trade) and conformity checks. The choice is kept for the next analyses of the project.", "wh.id.conf": "Conformity with the standards", "wh.id.conf.counts": "{w} warning(s) · {i} information(s)", "wh.id.conf.nonblock": "Does not block the validation: the deviations are reported to be corrected in the model or the project.", "wh.id.conf.ok": "No deviation found by the checks of the selected standards.", "wh.id.conf.off": "No standard selected: no conformity check.", "wh.id.conf.out": "Outside the 3D model", "wh.id.conf.disclaimer": "EtapX checks inspired by the standards: they are not a certification.", "wh.id.conf.w": "Warning", "wh.id.conf.i": "Information", "wh.id.strip.terms": "{n} terminal(s): {list}", "wh.id.strip.rule": "deduced from terminals", "wh.id.k.cable": "Cables", "wh.id.k.wire": "Wires",
      "wh.id.k.connector": "Connectors", "wh.id.k.rail": "Rails", "wh.id.k.mounting_plate": "Mounting plates",
      "wh.id.k.duct": "Cable channels", "wh.id.k.accessory": "Accessories",
      "wh.id.q": "Filter: code, name, 3D object…", "wh.id.all": "Select all", "wh.id.clear": "Deselect all",
      "wh.id.prop": "Proposed selection", "wh.id.hideold": "Hide the existing or validated items",
      "wh.id.sel": "{n} selected of {t}", "wh.id.validate": "Validate the selection ({n})", "wh.id.st.validated": "Already validated",
      "wh.id.rule.def": "default rule", "wh.id.fn": "Function: {code}",
      "wh.id.tip": "Proposal: the new items are checked. Shift+click checks or unchecks a range; a click on the row checks or unchecks it; a group's box acts on all its visible items.",
      "wh.id.nomatch": "No item matches the filter.", "wh.id.domnone": "No object recognised in this domain.",
      "wh.id.done2": "{c} created, {u} completed, {v} object(s) validated from the 3D scene.", "wh.id.selgrp": "Select the group {name}" },
    de: { "wh.id.dom.accessory": "Zubehör", "wh.id.dom.accessory.sub": "Zubehör: seine Klassifizierung wird gespeichert", "wh.id.objs": "{n} 3D-Objekte: {list}", "wh.id.dom.system": "System", "wh.id.dom.electric": "Elektrisch", "wh.id.dom.mechanic": "Mechanisch",
      "wh.id.dom.system.sub": "Orte (+) und Funktionen (=): im Modell angelegt oder ergänzt",
      "wh.id.dom.electric.sub": "elektrische Objekte: ihre Klassifizierung wird gespeichert",
      "wh.id.dom.mechanic.sub": "mechanische Objekte: ihre Klassifizierung wird gespeichert",
      "wh.id.k.equipment": "Betriebsmittel", "wh.id.k.terminal_strip": "Klemmleisten", "wh.id.k.terminal": "Klemmen", "wh.id.in": "Enthalten in", "wh.id.on": "Montiert auf", "wh.id.members": "{n} Objekt(e): {list}", "wh.env": "Umgebung", "wh.env.none": "keine (Standardregeln)", "wh.env.inh": "vom übergeordneten Projekt geerbt", "wh.id.strip.terms": "{n} Klemme(n): {list}", "wh.id.strip.rule": "aus Klemmen abgeleitet", "wh.id.k.cable": "Kabel", "wh.id.k.wire": "Adern",
      "wh.id.k.connector": "Steckverbinder", "wh.id.k.rail": "Schienen", "wh.id.k.mounting_plate": "Montageplatten",
      "wh.id.k.duct": "Kabeltrassen / Kanäle", "wh.id.k.accessory": "Zubehör",
      "wh.id.q": "Filtern: Code, Name, 3D-Objekt…", "wh.id.all": "Alle auswählen", "wh.id.clear": "Auswahl aufheben",
      "wh.id.prop": "Vorgeschlagene Auswahl", "wh.id.hideold": "Vorhandene oder bestätigte Elemente ausblenden",
      "wh.id.sel": "{n} von {t} ausgewählt", "wh.id.validate": "Auswahl bestätigen ({n})", "wh.id.st.validated": "Bereits bestätigt",
      "wh.id.rule.def": "Standardregel", "wh.id.fn": "Funktion: {code}",
      "wh.id.tip": "Vorschlag: neue Elemente sind angehakt. Umschalt+Klick wählt einen Bereich; ein Klick auf die Zeile hakt sie an oder ab; das Kästchen einer Gruppe wirkt auf alle sichtbaren Elemente.",
      "wh.id.nomatch": "Kein Element entspricht dem Filter.", "wh.id.domnone": "Kein Objekt in diesem Bereich erkannt.",
      "wh.id.done2": "{c} angelegt, {u} ergänzt, {v} Objekt(e) bestätigt aus der 3D-Szene.", "wh.id.selgrp": "Gruppe {name} auswählen" },
    es: { "wh.id.dom.accessory": "Accesorios", "wh.id.dom.accessory.sub": "accesorios: se registra su clasificación", "wh.id.objs": "{n} objetos 3D: {list}", "wh.id.dom.system": "Sistema", "wh.id.dom.electric": "Eléctrico", "wh.id.dom.mechanic": "Mecánico",
      "wh.id.dom.system.sub": "ubicaciones (+) y funciones (=): creadas o completadas en el modelo",
      "wh.id.dom.electric.sub": "objetos eléctricos: se registra su clasificación",
      "wh.id.dom.mechanic.sub": "objetos mecánicos: se registra su clasificación",
      "wh.id.k.equipment": "Equipos", "wh.id.k.terminal_strip": "Regletas", "wh.id.k.terminal": "Bornes", "wh.id.in": "Incluida en", "wh.id.on": "Montado sobre", "wh.id.members": "{n} objeto(s): {list}", "wh.env": "Entorno", "wh.env.none": "ninguno (reglas por defecto)", "wh.env.inh": "heredado del proyecto padre", "wh.id.strip.terms": "{n} borne(s): {list}", "wh.id.strip.rule": "deducida de los bornes", "wh.id.k.cable": "Cables", "wh.id.k.wire": "Hilos",
      "wh.id.k.connector": "Conectores", "wh.id.k.rail": "Carriles", "wh.id.k.mounting_plate": "Placas de montaje",
      "wh.id.k.duct": "Bandejas / canaletas", "wh.id.k.accessory": "Accesorios",
      "wh.id.q": "Filtrar: código, nombre, objeto 3D…", "wh.id.all": "Seleccionar todo", "wh.id.clear": "Deseleccionar todo",
      "wh.id.prop": "Selección propuesta", "wh.id.hideold": "Ocultar los elementos existentes o validados",
      "wh.id.sel": "{n} seleccionado(s) de {t}", "wh.id.validate": "Validar la selección ({n})", "wh.id.st.validated": "Ya validado",
      "wh.id.rule.def": "regla por defecto", "wh.id.fn": "Función: {code}",
      "wh.id.tip": "Propuesta: los elementos nuevos están marcados. Mayús+clic marca o desmarca un rango; un clic en la fila la marca o desmarca; la casilla de un grupo actúa sobre todos sus elementos visibles.",
      "wh.id.nomatch": "Ningún elemento corresponde al filtro.", "wh.id.domnone": "Ningún objeto reconocido en este dominio.",
      "wh.id.done2": "{c} creada(s), {u} completada(s), {v} objeto(s) validado(s) desde la escena 3D.", "wh.id.selgrp": "Seleccionar el grupo {name}" },
    it: { "wh.id.dom.accessory": "Accessori", "wh.id.dom.accessory.sub": "accessori: la loro classificazione viene registrata", "wh.id.objs": "{n} oggetti 3D: {list}", "wh.id.dom.system": "Sistema", "wh.id.dom.electric": "Elettrico", "wh.id.dom.mechanic": "Meccanico",
      "wh.id.dom.system.sub": "ubicazioni (+) e funzioni (=): create o completate nel modello",
      "wh.id.dom.electric.sub": "oggetti elettrici: la loro classificazione viene registrata",
      "wh.id.dom.mechanic.sub": "oggetti meccanici: la loro classificazione viene registrata",
      "wh.id.k.equipment": "Apparecchiature", "wh.id.k.terminal_strip": "Morsettiere", "wh.id.k.terminal": "Morsetti", "wh.id.in": "Inclusa in", "wh.id.on": "Montato su", "wh.id.members": "{n} oggetto/i: {list}", "wh.env": "Ambiente", "wh.env.none": "nessuno (regole predefinite)", "wh.env.inh": "ereditato dal progetto padre", "wh.id.strip.terms": "{n} morsetto/i: {list}", "wh.id.strip.rule": "dedotta dai morsetti", "wh.id.k.cable": "Cavi", "wh.id.k.wire": "Fili",
      "wh.id.k.connector": "Connettori", "wh.id.k.rail": "Guide", "wh.id.k.mounting_plate": "Piastre di montaggio",
      "wh.id.k.duct": "Passerelle / canaline", "wh.id.k.accessory": "Accessori",
      "wh.id.q": "Filtra: codice, nome, oggetto 3D…", "wh.id.all": "Seleziona tutto", "wh.id.clear": "Deseleziona tutto",
      "wh.id.prop": "Selezione proposta", "wh.id.hideold": "Nascondi gli elementi esistenti o convalidati",
      "wh.id.sel": "{n} selezionati su {t}", "wh.id.validate": "Convalida la selezione ({n})", "wh.id.st.validated": "Già convalidato",
      "wh.id.rule.def": "regola predefinita", "wh.id.fn": "Funzione: {code}",
      "wh.id.tip": "Proposta: gli elementi nuovi sono selezionati. Maiusc+clic seleziona o deseleziona un intervallo; un clic sulla riga la seleziona o deseleziona; la casella di un gruppo agisce su tutti i suoi elementi visibili.",
      "wh.id.nomatch": "Nessun elemento corrisponde al filtro.", "wh.id.domnone": "Nessun oggetto riconosciuto in questo dominio.",
      "wh.id.done2": "{c} create, {u} completate, {v} oggetti convalidati dalla scena 3D.", "wh.id.selgrp": "Seleziona il gruppo {name}" },
    ja: { "wh.id.dom.accessory": "付属品", "wh.id.dom.accessory.sub": "付属品：分類を記録します", "wh.id.objs": "3D オブジェクト {n} 件：{list}", "wh.id.dom.system": "システム", "wh.id.dom.electric": "電気", "wh.id.dom.mechanic": "機械",
      "wh.id.dom.system.sub": "場所 (+) と機能 (=)：モデルに作成または補完",
      "wh.id.dom.electric.sub": "電気オブジェクト：分類を記録します",
      "wh.id.dom.mechanic.sub": "機械オブジェクト：分類を記録します",
      "wh.id.k.equipment": "機器", "wh.id.k.terminal_strip": "端子台", "wh.id.k.terminal": "端子", "wh.id.in": "含まれる場所", "wh.id.on": "取付先", "wh.id.members": "オブジェクト {n} 個: {list}", "wh.env": "環境", "wh.env.none": "なし（既定のルール）", "wh.env.inh": "親プロジェクトから継承", "wh.id.strip.terms": "端子 {n} 個: {list}", "wh.id.strip.rule": "端子から推定", "wh.id.k.cable": "ケーブル", "wh.id.k.wire": "電線",
      "wh.id.k.connector": "コネクタ", "wh.id.k.rail": "レール", "wh.id.k.mounting_plate": "取付板",
      "wh.id.k.duct": "ケーブルラック／ダクト", "wh.id.k.accessory": "付属品",
      "wh.id.q": "絞り込み：コード、名前、3D オブジェクト…", "wh.id.all": "すべて選択", "wh.id.clear": "すべて解除",
      "wh.id.prop": "提案された選択", "wh.id.hideold": "既存または検証済みの項目を隠す",
      "wh.id.sel": "{t} 件中 {n} 件を選択", "wh.id.validate": "選択を検証 ({n})", "wh.id.st.validated": "検証済み",
      "wh.id.rule.def": "既定のルール", "wh.id.fn": "機能：{code}",
      "wh.id.tip": "提案：新しい項目がチェックされています。Shift+クリックで範囲を選択／解除、行のクリックで選択／解除、グループのボックスは表示中のすべての項目に作用します。",
      "wh.id.nomatch": "フィルターに一致する項目はありません。", "wh.id.domnone": "この領域で認識されたオブジェクトはありません。",
      "wh.id.done2": "3D シーンから {c} 件作成、{u} 件補完、{v} 件のオブジェクトを検証しました。", "wh.id.selgrp": "グループ {name} を選択" },
    zh: { "wh.id.dom.accessory": "附件", "wh.id.dom.accessory.sub": "附件：记录其分类", "wh.id.objs": "{n} 个 3D 对象：{list}", "wh.id.dom.system": "系统", "wh.id.dom.electric": "电气", "wh.id.dom.mechanic": "机械",
      "wh.id.dom.system.sub": "位置 (+) 和功能 (=)：在模型中创建或补全",
      "wh.id.dom.electric.sub": "电气对象：记录其分类",
      "wh.id.dom.mechanic.sub": "机械对象：记录其分类",
      "wh.id.k.equipment": "设备", "wh.id.k.terminal_strip": "端子排", "wh.id.k.terminal": "端子", "wh.id.in": "包含于", "wh.id.on": "安装于", "wh.id.members": "{n} 个对象：{list}", "wh.env": "环境", "wh.env.none": "无（默认规则）", "wh.env.inh": "继承自父项目", "wh.id.strip.terms": "{n} 个端子：{list}", "wh.id.strip.rule": "由端子推断", "wh.id.k.cable": "电缆", "wh.id.k.wire": "导线",
      "wh.id.k.connector": "连接器", "wh.id.k.rail": "导轨", "wh.id.k.mounting_plate": "安装板",
      "wh.id.k.duct": "桥架 / 线槽", "wh.id.k.accessory": "附件",
      "wh.id.q": "筛选：代码、名称、3D 对象…", "wh.id.all": "全选", "wh.id.clear": "全部取消",
      "wh.id.prop": "建议的选择", "wh.id.hideold": "隐藏已存在或已验证的项",
      "wh.id.sel": "已选 {n} / {t}", "wh.id.validate": "验证所选 ({n})", "wh.id.st.validated": "已验证",
      "wh.id.rule.def": "默认规则", "wh.id.fn": "功能：{code}",
      "wh.id.tip": "建议：新项已勾选。Shift+单击选择或取消一个范围；单击行可勾选或取消；组的复选框作用于其所有可见项。",
      "wh.id.nomatch": "没有符合筛选的项。", "wh.id.domnone": "此领域未识别到对象。",
      "wh.id.done2": "已从 3D 场景创建 {c} 个、补全 {u} 个、验证 {v} 个对象。", "wh.id.selgrp": "选择组 {name}" },
  };
  // the empty state and the list of the projects included, redone (user request 2026-11-05: "not clear nor optimised")
  const TXT12 = {
    fr: { "wh.e.title": "Aucune fonction ni localisation", "wh.e.own": "« {name} » n’a pas encore de fonction (=) ni de localisation (+).",
      "wh.e.subs": "Ni « {name} » ni ses {n} sous-projet(s) n’ont encore de fonction (=) ou de localisation (+).",
      "wh.e.why": "Elles viennent des codes = et + des appareils du schéma, de la scène 3D, ou d’une création ici.",
      "wh.e.identify.in": "Interprétation de la maquette numérique de « {name} »", "wh.e.ai": "Demander à l’assistant", "wh.e.this": "ce projet",
      "wh.e.noscene": "Aucune scène 3D", "wh.e.nothing": "Vide", "wh.e.dev": "{n} appareil(s)", "wh.e.fns": "{n} fonction(s)",
      "wh.e.locs": "{n} localisation(s)", "wh.e.identify": "Identifier", "wh.e.scene": "Scène 3D : {name}" },
    en: { "wh.e.title": "No function or location", "wh.e.own": "“{name}” has no function (=) or location (+) yet.",
      "wh.e.subs": "Neither “{name}” nor its {n} sub-project(s) have a function (=) or location (+) yet.",
      "wh.e.why": "They come from the = and + codes of the schematic's devices, from the 3D scene, or from creating them here.",
      "wh.e.identify.in": "Digital model interpretation of “{name}”", "wh.e.ai": "Ask the assistant", "wh.e.this": "this project",
      "wh.e.noscene": "No 3D scene", "wh.e.nothing": "Empty", "wh.e.dev": "{n} device(s)", "wh.e.fns": "{n} function(s)",
      "wh.e.locs": "{n} location(s)", "wh.e.identify": "Identify", "wh.e.scene": "3D scene: {name}" },
    de: { "wh.e.title": "Keine Funktion und kein Ort", "wh.e.own": "„{name}“ hat noch keine Funktion (=) und keinen Ort (+).",
      "wh.e.subs": "Weder „{name}“ noch seine {n} Teilprojekt(e) haben bisher eine Funktion (=) oder einen Ort (+).",
      "wh.e.why": "Sie stammen aus den Codes = und + der Geräte im Schaltplan, aus der 3D-Szene oder werden hier angelegt.",
      "wh.e.identify.in": "Interpretation des digitalen Modells von „{name}“", "wh.e.ai": "Den Assistenten fragen", "wh.e.this": "dieses Projekt",
      "wh.e.noscene": "Keine 3D-Szene", "wh.e.nothing": "Leer", "wh.e.dev": "{n} Gerät(e)", "wh.e.fns": "{n} Funktion(en)",
      "wh.e.locs": "{n} Ort(e)", "wh.e.identify": "Erkennen", "wh.e.scene": "3D-Szene: {name}" },
    es: { "wh.e.title": "Ninguna función ni ubicación", "wh.e.own": "«{name}» aún no tiene función (=) ni ubicación (+).",
      "wh.e.subs": "Ni «{name}» ni sus {n} subproyecto(s) tienen aún función (=) o ubicación (+).",
      "wh.e.why": "Provienen de los códigos = y + de los equipos del esquema, de la escena 3D o de crearlas aquí.",
      "wh.e.identify.in": "Interpretación de la maqueta digital de «{name}»", "wh.e.ai": "Preguntar al asistente", "wh.e.this": "este proyecto",
      "wh.e.noscene": "Sin escena 3D", "wh.e.nothing": "Vacío", "wh.e.dev": "{n} equipo(s)", "wh.e.fns": "{n} función(es)",
      "wh.e.locs": "{n} ubicación(es)", "wh.e.identify": "Identificar", "wh.e.scene": "Escena 3D: {name}" },
    it: { "wh.e.title": "Nessuna funzione né ubicazione", "wh.e.own": "«{name}» non ha ancora funzioni (=) né ubicazioni (+).",
      "wh.e.subs": "Né «{name}» né i suoi {n} sottoprogetti hanno ancora funzioni (=) o ubicazioni (+).",
      "wh.e.why": "Provengono dai codici = e + degli apparecchi dello schema, dalla scena 3D o dalla creazione qui.",
      "wh.e.identify.in": "Interpretazione del modello digitale di «{name}»", "wh.e.ai": "Chiedi all’assistente", "wh.e.this": "questo progetto",
      "wh.e.noscene": "Nessuna scena 3D", "wh.e.nothing": "Vuoto", "wh.e.dev": "{n} apparecchi", "wh.e.fns": "{n} funzioni",
      "wh.e.locs": "{n} ubicazioni", "wh.e.identify": "Identifica", "wh.e.scene": "Scena 3D: {name}" },
    ja: { "wh.e.title": "機能も場所もありません", "wh.e.own": "「{name}」にはまだ機能 (=) も場所 (+) もありません。",
      "wh.e.subs": "「{name}」とその {n} 件のサブプロジェクトには、まだ機能 (=) も場所 (+) もありません。",
      "wh.e.why": "回路図の機器の = と + のコード、3D シーン、またはここでの作成から得られます。",
      "wh.e.identify.in": "「{name}」のデジタルモデルの解釈", "wh.e.ai": "アシスタントに依頼", "wh.e.this": "このプロジェクト",
      "wh.e.noscene": "3D シーンなし", "wh.e.nothing": "空", "wh.e.dev": "機器 {n}", "wh.e.fns": "機能 {n}",
      "wh.e.locs": "場所 {n}", "wh.e.identify": "識別", "wh.e.scene": "3D シーン：{name}" },
    zh: { "wh.e.title": "没有功能或位置", "wh.e.own": "“{name}”还没有功能 (=) 或位置 (+)。",
      "wh.e.subs": "“{name}”及其 {n} 个子项目都还没有功能 (=) 或位置 (+)。",
      "wh.e.why": "它们来自原理图设备的 = 和 + 代码、3D 场景，或在此创建。",
      "wh.e.identify.in": "“{name}”的数字模型解读", "wh.e.ai": "询问助手", "wh.e.this": "本项目",
      "wh.e.noscene": "无 3D 场景", "wh.e.nothing": "空", "wh.e.dev": "{n} 个设备", "wh.e.fns": "{n} 个功能",
      "wh.e.locs": "{n} 个位置", "wh.e.identify": "识别", "wh.e.scene": "3D 场景：{name}" },
  };
  // where a function / location comes from, on its card and in the inspector (user request 2026-11-10)
  const TXT13 = {
    fr: { "wh.src.label": "Origine", "wh.src.schematic": "Schéma", "wh.src.scene3d": "Digital twin", "wh.src.manual": "Création",
      "wh.src.assistant": "Assistant IA", "wh.src.other": "Autre",
      "wh.src.schematic.tip": "Le code est porté par des appareils ou des cartouches de folio du schéma",
      "wh.src.scene3d.tip": "Identifiée depuis le digital twin (scène 3D du projet, « Interprétation de la maquette numérique »)",
      "wh.src.manual.tip": "Créée à la main dans EtapX Model", "wh.src.assistant.tip": "Créée par l’etap AI assistant (proposition validée)",
      "wh.src.other.tip": "Origine non enregistrée : créée avant le suivi de l’origine, par une annotation ou un import" },
    en: { "wh.src.label": "Origin", "wh.src.schematic": "Schematic", "wh.src.scene3d": "Digital twin", "wh.src.manual": "Created",
      "wh.src.assistant": "AI assistant", "wh.src.other": "Other",
      "wh.src.schematic.tip": "The code is carried by devices or folio title blocks of the schematic",
      "wh.src.scene3d.tip": "Identified from the digital twin (the project's 3D scene, \"Digital model interpretation\")",
      "wh.src.manual.tip": "Created by hand in EtapX Model", "wh.src.assistant.tip": "Created by the etap AI assistant (proposal validated)",
      "wh.src.other.tip": "Origin not recorded: made before the origin was kept, by an annotation or an import" },
    de: { "wh.src.label": "Herkunft", "wh.src.schematic": "Schaltplan", "wh.src.scene3d": "Digital twin", "wh.src.manual": "Angelegt",
      "wh.src.assistant": "KI-Assistent", "wh.src.other": "Sonstige",
      "wh.src.schematic.tip": "Der Code steht an Geräten oder Schriftfeldern des Schaltplans",
      "wh.src.scene3d.tip": "Aus der 3D-Szene erkannt", "wh.src.manual.tip": "Von Hand in EtapX Model angelegt",
      "wh.src.assistant.tip": "Vom etap AI assistant angelegt (bestätigter Vorschlag)",
      "wh.src.other.tip": "Herkunft nicht gespeichert: vor der Erfassung der Herkunft, über eine Anmerkung oder einen Import angelegt" },
    es: { "wh.src.label": "Origen", "wh.src.schematic": "Esquema", "wh.src.scene3d": "Digital twin", "wh.src.manual": "Creación",
      "wh.src.assistant": "Asistente IA", "wh.src.other": "Otro",
      "wh.src.schematic.tip": "El código lo llevan equipos o cajetines de folio del esquema",
      "wh.src.scene3d.tip": "Identificada desde la escena 3D", "wh.src.manual.tip": "Creada a mano en EtapX Model",
      "wh.src.assistant.tip": "Creada por el etap AI assistant (propuesta validada)",
      "wh.src.other.tip": "Origen no registrado: creada antes del seguimiento del origen, por una anotación o una importación" },
    it: { "wh.src.label": "Origine", "wh.src.schematic": "Schema", "wh.src.scene3d": "Digital twin", "wh.src.manual": "Creazione",
      "wh.src.assistant": "Assistente IA", "wh.src.other": "Altro",
      "wh.src.schematic.tip": "Il codice è portato da apparecchi o cartigli di foglio dello schema",
      "wh.src.scene3d.tip": "Identificata dalla scena 3D", "wh.src.manual.tip": "Creata a mano in EtapX Model",
      "wh.src.assistant.tip": "Creata dall’etap AI assistant (proposta convalidata)",
      "wh.src.other.tip": "Origine non registrata: creata prima del tracciamento dell’origine, da un’annotazione o un’importazione" },
    ja: { "wh.src.label": "由来", "wh.src.schematic": "回路図", "wh.src.scene3d": "Digital twin", "wh.src.manual": "作成",
      "wh.src.assistant": "AI アシスタント", "wh.src.other": "その他",
      "wh.src.schematic.tip": "回路図の機器または図面の表題欄にコードがあります", "wh.src.scene3d.tip": "3D シーンから識別",
      "wh.src.manual.tip": "EtapX Model で手動作成", "wh.src.assistant.tip": "etap AI assistant が作成（承認済みの提案）",
      "wh.src.other.tip": "由来の記録なし：由来の記録開始前、注釈またはインポートで作成" },
    zh: { "wh.src.label": "来源", "wh.src.schematic": "原理图", "wh.src.scene3d": "Digital twin", "wh.src.manual": "手动创建",
      "wh.src.assistant": "AI 助手", "wh.src.other": "其他",
      "wh.src.schematic.tip": "代码由原理图的设备或图页标题栏携带", "wh.src.scene3d.tip": "从 3D 场景识别",
      "wh.src.manual.tip": "在 EtapX Model 中手动创建", "wh.src.assistant.tip": "由 etap AI assistant 创建（已验证的建议）",
      "wh.src.other.tip": "未记录来源：在记录来源之前创建，或由注释、导入创建" },
  };
  // identification window: associate a proposal with another known function / location (user request 2026-11-10)
  const TXT14 = {
    fr: { "wh.id.assoc": "Associer à", "wh.id.assoc.prop": "Proposition de l’analyse : {code}", "wh.id.assoc.back": "Revenir à la proposition de l’analyse : {code}",
      "wh.id.assoc.existing": "Existantes dans le projet", "wh.id.assoc.others": "Autres propositions de cette analyse", "wh.id.assoc.other": "Autre code…",
      "wh.id.assoc.done": "Associée à {code} : sera validé", "wh.id.chosen": "Choix précédent : {from} → {code}",
      "wh.id.assoc.tip": "Associer les objets 3D de cette proposition à une autre fonction ou localisation connue. Le choix validé est retenu pour les prochaines identifications." },
    en: { "wh.id.assoc": "Associate with", "wh.id.assoc.prop": "Proposal of the analysis: {code}", "wh.id.assoc.back": "Back to the proposal of the analysis: {code}",
      "wh.id.assoc.existing": "Existing in the project", "wh.id.assoc.others": "Other proposals of this analysis", "wh.id.assoc.other": "Another code…",
      "wh.id.assoc.done": "Associated with {code}: will be validated", "wh.id.chosen": "Earlier choice: {from} → {code}",
      "wh.id.assoc.tip": "Associate the 3D objects of this proposal with another known function or location. The validated choice is kept for the next identifications." },
    de: { "wh.id.assoc": "Zuordnen zu", "wh.id.assoc.prop": "Vorschlag der Analyse: {code}", "wh.id.assoc.back": "Zurück zum Vorschlag der Analyse: {code}",
      "wh.id.assoc.existing": "Im Projekt vorhanden", "wh.id.assoc.others": "Weitere Vorschläge dieser Analyse", "wh.id.assoc.other": "Anderer Code…",
      "wh.id.assoc.done": "Zugeordnet zu {code}: wird bestätigt", "wh.id.chosen": "Frühere Wahl: {from} → {code}",
      "wh.id.assoc.tip": "Die 3D-Objekte dieses Vorschlags einer anderen bekannten Funktion oder einem anderen Ort zuordnen. Die bestätigte Wahl wird für die nächsten Erkennungen gemerkt." },
    es: { "wh.id.assoc": "Asociar a", "wh.id.assoc.prop": "Propuesta del análisis: {code}", "wh.id.assoc.back": "Volver a la propuesta del análisis: {code}",
      "wh.id.assoc.existing": "Existentes en el proyecto", "wh.id.assoc.others": "Otras propuestas de este análisis", "wh.id.assoc.other": "Otro código…",
      "wh.id.assoc.done": "Asociada a {code}: se validará", "wh.id.chosen": "Elección anterior: {from} → {code}",
      "wh.id.assoc.tip": "Asociar los objetos 3D de esta propuesta a otra función o ubicación conocida. La elección validada se recuerda para las próximas identificaciones." },
    it: { "wh.id.assoc": "Associa a", "wh.id.assoc.prop": "Proposta dell’analisi: {code}", "wh.id.assoc.back": "Torna alla proposta dell’analisi: {code}",
      "wh.id.assoc.existing": "Esistenti nel progetto", "wh.id.assoc.others": "Altre proposte di questa analisi", "wh.id.assoc.other": "Altro codice…",
      "wh.id.assoc.done": "Associata a {code}: sarà convalidata", "wh.id.chosen": "Scelta precedente: {from} → {code}",
      "wh.id.assoc.tip": "Associa gli oggetti 3D di questa proposta a un’altra funzione o ubicazione nota. La scelta convalidata viene ricordata per le prossime identificazioni." },
    ja: { "wh.id.assoc": "関連付け先", "wh.id.assoc.prop": "分析の提案：{code}", "wh.id.assoc.back": "分析の提案に戻す：{code}",
      "wh.id.assoc.existing": "プロジェクトに既存", "wh.id.assoc.others": "この分析の他の提案", "wh.id.assoc.other": "別のコード…",
      "wh.id.assoc.done": "{code} に関連付け：検証されます", "wh.id.chosen": "以前の選択：{from} → {code}",
      "wh.id.assoc.tip": "この提案の 3D オブジェクトを既知の別の機能または場所に関連付けます。検証した選択は次回の識別でも使われます。" },
    zh: { "wh.id.assoc": "关联到", "wh.id.assoc.prop": "分析建议：{code}", "wh.id.assoc.back": "恢复为分析建议：{code}",
      "wh.id.assoc.existing": "项目中已有", "wh.id.assoc.others": "本次分析的其他建议", "wh.id.assoc.other": "其他代码…",
      "wh.id.assoc.done": "已关联到 {code}：将被验证", "wh.id.chosen": "先前的选择：{from} → {code}",
      "wh.id.assoc.tip": "将此建议的 3D 对象关联到另一个已知的功能或位置。验证后的选择会在下次识别时沿用。" },
  };
  // records of a sub-project edited / deleted from the parent project (user request 2026-11-10)
  const TXT15 = {
    fr: { "wh.sub.write": "Cette fiche appartient au sous-projet « {p} » : la modification ou la suppression s’appliquera à ce sous-projet.",
      "wh.sub.write.many": "La sélection contient des fiches de sous-projets ({p}) : elles seront supprimées dans ces sous-projets.",
      "wh.sub.editable": "Définie dans le sous-projet « {p} » : Modifier et Supprimer s’appliquent à ce sous-projet." },
    en: { "wh.sub.write": "This record belongs to the sub-project “{p}”: the change or deletion will apply to that sub-project.",
      "wh.sub.write.many": "The selection holds records of sub-projects ({p}): they will be deleted in those sub-projects.",
      "wh.sub.editable": "Defined in the sub-project “{p}”: Edit and Delete apply to that sub-project." },
    de: { "wh.sub.write": "Dieser Eintrag gehört zum Teilprojekt „{p}“: Änderung oder Löschung gelten für dieses Teilprojekt.",
      "wh.sub.write.many": "Die Auswahl enthält Einträge von Teilprojekten ({p}): Sie werden in diesen Teilprojekten gelöscht.",
      "wh.sub.editable": "Im Teilprojekt „{p}“ definiert: Bearbeiten und Löschen gelten für dieses Teilprojekt." },
    es: { "wh.sub.write": "Esta ficha pertenece al subproyecto «{p}»: la modificación o eliminación se aplicará a ese subproyecto.",
      "wh.sub.write.many": "La selección contiene fichas de subproyectos ({p}): se eliminarán en esos subproyectos.",
      "wh.sub.editable": "Definida en el subproyecto «{p}»: Modificar y Eliminar se aplican a ese subproyecto." },
    it: { "wh.sub.write": "Questa scheda appartiene al sottoprogetto «{p}»: la modifica o l’eliminazione si applicherà a quel sottoprogetto.",
      "wh.sub.write.many": "La selezione contiene schede di sottoprogetti ({p}): saranno eliminate in quei sottoprogetti.",
      "wh.sub.editable": "Definita nel sottoprogetto «{p}»: Modifica ed Elimina si applicano a quel sottoprogetto." },
    ja: { "wh.sub.write": "このレコードはサブプロジェクト「{p}」に属します。変更や削除はそのサブプロジェクトに適用されます。",
      "wh.sub.write.many": "選択にはサブプロジェクト（{p}）のレコードが含まれます。それらのサブプロジェクトで削除されます。",
      "wh.sub.editable": "サブプロジェクト「{p}」で定義：編集と削除はそのサブプロジェクトに適用されます。" },
    zh: { "wh.sub.write": "此记录属于子项目“{p}”：修改或删除将应用于该子项目。",
      "wh.sub.write.many": "所选内容包含子项目（{p}）的记录：将在这些子项目中删除。",
      "wh.sub.editable": "在子项目“{p}”中定义：编辑和删除将应用于该子项目。" },
  };
  // the tree with the identified 3D objects, by function or by location (user request 2026-11-12)
  const TXT16 = {
    fr: { "wh.tree.why.notag": "Aucune localisation (+) dans le tag", "wh.tree.why.missing": "Localisation {loc} inexistante dans le projet", "wh.tree.why.state": "Localisation {loc} : « {state} » — au moins « En cours » requis", "wh.tree.striptip": "Voir tout le bornier dans EtapX 3DInsight (toutes ses bornes en surbrillance)", "wh.tree.parts": "{n} borne(s) / pièce(s)", "wh.tree.none": "Objets non rattachés à une localisation", "wh.tree.none.tip": "rattachés par la localisation de leur tag, si elle existe et est au moins « En cours »", "wh.tree.g.devices": "Appareils du schéma", "wh.tree.g.object": "Objets 3D portant le code", "wh.tree.g.component": "Composants", "wh.tree.byfn": "Par fonction (=)", "wh.tree.byloc": "Par localisation (+)", "wh.tree.mode": "Hiérarchie de l’arbre",
      "wh.tree.sum2": "{p} fonction(s) · {l} localisation(s) · {d} appareil(s) du schéma · {o} objet(s) 3D",
      "wh.tree.obj": "Objet 3D", "wh.tree.comp": "Composant", "wh.tree.more": "Afficher les {n} autres", "wh.tree.objtip": "Ouvrir l’objet dans EtapX 3DInsight",
      "wh.tree.noloc": "(sans localisation)", "wh.tree.nofn": "(sans fonction)", "wh.tree.loading3d": "lecture des objets 3D…",
      "wh.tree.trunc": "Liste limitée aux 2000 premiers objets 3D par fonction ou localisation.",
      "wh.sub.tree": "Vue du modèle — Fonction (=) → Localisation (+) → appareils du schéma et objets 3D identifiés (jumeau numérique, création, validation), ou l’inverse. Cliquez un appareil pour l’ouvrir dans EtapX Schematic, un objet 3D pour le voir dans EtapX 3DInsight." },
    en: { "wh.tree.why.notag": "No location (+) in the tag", "wh.tree.why.missing": "Location {loc} does not exist in the project", "wh.tree.why.state": "Location {loc}: “{state}” — at least “in progress” required", "wh.tree.striptip": "See the whole terminal strip in EtapX 3DInsight (all its terminals highlighted)", "wh.tree.parts": "{n} terminal(s) / piece(s)", "wh.tree.none": "Objects not attached to a location", "wh.tree.none.tip": "attached by the location of their tag, when it exists and is at least “in progress”", "wh.tree.g.devices": "Schematic devices", "wh.tree.g.object": "3D objects carrying the code", "wh.tree.g.component": "Components", "wh.tree.byfn": "By function (=)", "wh.tree.byloc": "By location (+)", "wh.tree.mode": "Hierarchy of the tree",
      "wh.tree.sum2": "{p} function(s) · {l} location(s) · {d} schematic device(s) · {o} 3D object(s)",
      "wh.tree.obj": "3D object", "wh.tree.comp": "Component", "wh.tree.more": "Show the {n} others", "wh.tree.objtip": "Open the object in EtapX 3DInsight",
      "wh.tree.noloc": "(no location)", "wh.tree.nofn": "(no function)", "wh.tree.loading3d": "reading the 3D objects…",
      "wh.tree.trunc": "List limited to the first 2000 3D objects per function or location.",
      "wh.sub.tree": "View of the model — Function (=) → Location (+) → schematic devices and identified 3D objects (digital twin, created, validated), or the other way round. Click a device to open it in EtapX Schematic, a 3D object to see it in EtapX 3DInsight." },
    de: { "wh.tree.why.notag": "Kein Ort (+) im Tag", "wh.tree.why.missing": "Ort {loc} existiert im Projekt nicht", "wh.tree.why.state": "Ort {loc}: „{state}“ — mindestens „in Bearbeitung“ erforderlich", "wh.tree.striptip": "Die ganze Klemmleiste in EtapX 3DInsight zeigen (alle Klemmen hervorgehoben)", "wh.tree.parts": "{n} Klemme(n) / Teil(e)", "wh.tree.none": "Keinem Ort zugeordnete Objekte", "wh.tree.none.tip": "über den Ort ihres Tags zugeordnet, wenn er existiert und mindestens „in Bearbeitung“ ist", "wh.tree.g.devices": "Geräte des Schaltplans", "wh.tree.g.object": "3D-Objekte mit dem Code", "wh.tree.g.component": "Bauteile", "wh.tree.byfn": "Nach Funktion (=)", "wh.tree.byloc": "Nach Ort (+)", "wh.tree.mode": "Hierarchie des Baums",
      "wh.tree.sum2": "{p} Funktion(en) · {l} Ort(e) · {d} Gerät(e) des Schaltplans · {o} 3D-Objekt(e)",
      "wh.tree.obj": "3D-Objekt", "wh.tree.comp": "Bauteil", "wh.tree.more": "Die {n} weiteren anzeigen", "wh.tree.objtip": "Objekt in EtapX 3DInsight öffnen",
      "wh.tree.noloc": "(ohne Ort)", "wh.tree.nofn": "(ohne Funktion)", "wh.tree.loading3d": "3D-Objekte werden gelesen…",
      "wh.tree.trunc": "Liste auf die ersten 2000 3D-Objekte je Funktion oder Ort begrenzt.",
      "wh.sub.tree": "Ansicht des Modells — Funktion (=) → Ort (+) → Geräte des Schaltplans und erkannte 3D-Objekte (digitaler Zwilling, angelegt, bestätigt), oder umgekehrt." },
    es: { "wh.tree.why.notag": "Ninguna ubicación (+) en el tag", "wh.tree.why.missing": "La ubicación {loc} no existe en el proyecto", "wh.tree.why.state": "Ubicación {loc}: «{state}» — se requiere al menos «en curso»", "wh.tree.striptip": "Ver toda la regleta en EtapX 3DInsight (todos sus bornes resaltados)", "wh.tree.parts": "{n} borne(s) / pieza(s)", "wh.tree.none": "Objetos no asociados a una ubicación", "wh.tree.none.tip": "asociados por la ubicación de su tag, si existe y está al menos «en curso»", "wh.tree.g.devices": "Equipos del esquema", "wh.tree.g.object": "Objetos 3D con el código", "wh.tree.g.component": "Componentes", "wh.tree.byfn": "Por función (=)", "wh.tree.byloc": "Por ubicación (+)", "wh.tree.mode": "Jerarquía del árbol",
      "wh.tree.sum2": "{p} función(es) · {l} ubicación(es) · {d} equipo(s) del esquema · {o} objeto(s) 3D",
      "wh.tree.obj": "Objeto 3D", "wh.tree.comp": "Componente", "wh.tree.more": "Mostrar los {n} restantes", "wh.tree.objtip": "Abrir el objeto en EtapX 3DInsight",
      "wh.tree.noloc": "(sin ubicación)", "wh.tree.nofn": "(sin función)", "wh.tree.loading3d": "leyendo los objetos 3D…",
      "wh.tree.trunc": "Lista limitada a los primeros 2000 objetos 3D por función o ubicación.",
      "wh.sub.tree": "Vista del modelo — Función (=) → Ubicación (+) → equipos del esquema y objetos 3D identificados (gemelo digital, creación, validación), o al revés." },
    it: { "wh.tree.why.notag": "Nessuna ubicazione (+) nel tag", "wh.tree.why.missing": "L’ubicazione {loc} non esiste nel progetto", "wh.tree.why.state": "Ubicazione {loc}: «{state}» — richiesto almeno «in corso»", "wh.tree.striptip": "Vedi tutta la morsettiera in EtapX 3DInsight (tutti i morsetti evidenziati)", "wh.tree.parts": "{n} morsetti / pezzi", "wh.tree.none": "Oggetti non associati a un’ubicazione", "wh.tree.none.tip": "associati tramite l’ubicazione del loro tag, se esiste ed è almeno «in corso»", "wh.tree.g.devices": "Apparecchi dello schema", "wh.tree.g.object": "Oggetti 3D con il codice", "wh.tree.g.component": "Componenti", "wh.tree.byfn": "Per funzione (=)", "wh.tree.byloc": "Per ubicazione (+)", "wh.tree.mode": "Gerarchia dell’albero",
      "wh.tree.sum2": "{p} funzioni · {l} ubicazioni · {d} apparecchi dello schema · {o} oggetti 3D",
      "wh.tree.obj": "Oggetto 3D", "wh.tree.comp": "Componente", "wh.tree.more": "Mostra gli altri {n}", "wh.tree.objtip": "Apri l’oggetto in EtapX 3DInsight",
      "wh.tree.noloc": "(senza ubicazione)", "wh.tree.nofn": "(senza funzione)", "wh.tree.loading3d": "lettura degli oggetti 3D…",
      "wh.tree.trunc": "Elenco limitato ai primi 2000 oggetti 3D per funzione o ubicazione.",
      "wh.sub.tree": "Vista del modello — Funzione (=) → Ubicazione (+) → apparecchi dello schema e oggetti 3D identificati (gemello digitale, creazione, convalida), o viceversa." },
    ja: { "wh.tree.why.notag": "タグに場所 (+) がありません", "wh.tree.why.missing": "場所 {loc} はプロジェクトに存在しません", "wh.tree.why.state": "場所 {loc}：「{state}」— 少なくとも「進行中」が必要", "wh.tree.striptip": "端子台全体を EtapX 3DInsight で表示（すべての端子を強調）", "wh.tree.parts": "端子・部品 {n} 個", "wh.tree.none": "場所に関連付けられていないオブジェクト", "wh.tree.none.tip": "タグの場所が存在し、少なくとも「進行中」の場合に関連付けられます", "wh.tree.g.devices": "回路図の機器", "wh.tree.g.object": "コードを持つ 3D オブジェクト", "wh.tree.g.component": "部品", "wh.tree.byfn": "機能別 (=)", "wh.tree.byloc": "場所別 (+)", "wh.tree.mode": "ツリーの階層",
      "wh.tree.sum2": "機能 {p} · 場所 {l} · 回路図の機器 {d} · 3D オブジェクト {o}",
      "wh.tree.obj": "3D オブジェクト", "wh.tree.comp": "部品", "wh.tree.more": "残り {n} 件を表示", "wh.tree.objtip": "EtapX 3DInsight でオブジェクトを開く",
      "wh.tree.noloc": "（場所なし）", "wh.tree.nofn": "（機能なし）", "wh.tree.loading3d": "3D オブジェクトを読み込み中…",
      "wh.tree.trunc": "機能または場所ごとに最初の 2000 個の 3D オブジェクトに制限されています。",
      "wh.sub.tree": "モデルのビュー — 機能 (=) → 場所 (+) → 回路図の機器と識別された 3D オブジェクト（デジタルツイン、作成、検証）、またはその逆。" },
    zh: { "wh.tree.why.notag": "标签中没有位置 (+)", "wh.tree.why.missing": "项目中不存在位置 {loc}", "wh.tree.why.state": "位置 {loc}：“{state}”——至少需要“进行中”", "wh.tree.striptip": "在 EtapX 3DInsight 中查看整个端子排（所有端子高亮）", "wh.tree.parts": "{n} 个端子 / 部件", "wh.tree.none": "未关联到位置的对象", "wh.tree.none.tip": "通过其标签中的位置关联（该位置须存在且至少为“进行中”）", "wh.tree.g.devices": "原理图设备", "wh.tree.g.object": "带有该代码的 3D 对象", "wh.tree.g.component": "部件", "wh.tree.byfn": "按功能 (=)", "wh.tree.byloc": "按位置 (+)", "wh.tree.mode": "树的层级",
      "wh.tree.sum2": "{p} 个功能 · {l} 个位置 · {d} 个原理图设备 · {o} 个 3D 对象",
      "wh.tree.obj": "3D 对象", "wh.tree.comp": "部件", "wh.tree.more": "显示其余 {n} 个", "wh.tree.objtip": "在 EtapX 3DInsight 中打开对象",
      "wh.tree.noloc": "（无位置）", "wh.tree.nofn": "（无功能）", "wh.tree.loading3d": "正在读取 3D 对象…",
      "wh.tree.trunc": "每个功能或位置最多列出前 2000 个 3D 对象。",
      "wh.sub.tree": "模型视图 — 功能 (=) → 位置 (+) → 原理图设备和已识别的 3D 对象（数字孪生、创建、验证），或反之。" },
  };
  // status of the functions / locations / business objects (user requests 2026-11-13)
  const TXT17 = {
    fr: {"wh.lc.label": "Statut", "wh.lc.tip": "Changer le statut (cycle de vie : promouvoir / rétrograder)", "wh.lc.none": "Aucun statut", "wh.lc.initial": "État initial", "wh.lc.none.title": "Aucun cycle de vie", "wh.lc.none.fn": "Aucun cycle de vie n’est affecté aux fonctions : elles n’ont pas de statut. Affectez-leur un cycle de vie, puis changez le statut ici.", "wh.lc.none.loc": "Aucun cycle de vie n’est affecté aux localisations : elles n’ont pas de statut, et aucun objet ne peut leur être rattaché. Affectez-leur un cycle de vie, puis passez la localisation au moins « En cours ».", "wh.lc.none.go": "Affecter un cycle de vie", "wh.lc.change": "Changer le statut", "wh.tree.why.nostatus": "Localisation {loc} : aucun statut — au moins « En cours » requis"},
    en: {"wh.lc.label": "Status", "wh.lc.tip": "Change the status (lifecycle: promote / demote)", "wh.lc.none": "No status", "wh.lc.initial": "Initial state", "wh.lc.none.title": "No lifecycle", "wh.lc.none.fn": "No lifecycle is applied to the functions: they have no status. Apply a lifecycle to them, then change the status here.", "wh.lc.none.loc": "No lifecycle is applied to the locations: they have no status, and no object can be attached to them. Apply a lifecycle to them, then move the location to at least “in progress”.", "wh.lc.none.go": "Apply a lifecycle", "wh.lc.change": "Change the status", "wh.tree.why.nostatus": "Location {loc}: no status — at least “in progress” required"},
    de: {"wh.lc.label": "Status", "wh.lc.tip": "Status ändern (Lebenszyklus: hochstufen / zurückstufen)", "wh.lc.none": "Kein Status", "wh.lc.initial": "Anfangszustand", "wh.lc.none.title": "Kein Lebenszyklus", "wh.lc.none.fn": "Den Funktionen ist kein Lebenszyklus zugewiesen: Sie haben keinen Status. Weisen Sie ihnen einen Lebenszyklus zu und ändern Sie dann hier den Status.", "wh.lc.none.loc": "Den Orten ist kein Lebenszyklus zugewiesen: Sie haben keinen Status, und ihnen kann kein Objekt zugeordnet werden. Weisen Sie ihnen einen Lebenszyklus zu und setzen Sie den Ort mindestens auf „in Bearbeitung“.", "wh.lc.none.go": "Lebenszyklus zuweisen", "wh.lc.change": "Status ändern", "wh.tree.why.nostatus": "Ort {loc}: kein Status — mindestens „in Bearbeitung“ erforderlich"},
    es: {"wh.lc.label": "Estado", "wh.lc.tip": "Cambiar el estado (ciclo de vida: promover / retroceder)", "wh.lc.none": "Sin estado", "wh.lc.initial": "Estado inicial", "wh.lc.none.title": "Sin ciclo de vida", "wh.lc.none.fn": "Ningún ciclo de vida está aplicado a las funciones: no tienen estado. Aplíqueles un ciclo de vida y cambie el estado aquí.", "wh.lc.none.loc": "Ningún ciclo de vida está aplicado a las ubicaciones: no tienen estado y no se les puede asociar ningún objeto. Aplíqueles un ciclo de vida y pase la ubicación al menos a «en curso».", "wh.lc.none.go": "Aplicar un ciclo de vida", "wh.lc.change": "Cambiar el estado", "wh.tree.why.nostatus": "Ubicación {loc}: sin estado — se requiere al menos «en curso»"},
    it: {"wh.lc.label": "Stato", "wh.lc.tip": "Cambia lo stato (ciclo di vita: promuovi / retrocedi)", "wh.lc.none": "Nessuno stato", "wh.lc.initial": "Stato iniziale", "wh.lc.none.title": "Nessun ciclo di vita", "wh.lc.none.fn": "Nessun ciclo di vita è applicato alle funzioni: non hanno stato. Applica loro un ciclo di vita, poi cambia lo stato qui.", "wh.lc.none.loc": "Nessun ciclo di vita è applicato alle ubicazioni: non hanno stato e nessun oggetto può esservi associato. Applica loro un ciclo di vita, poi porta l’ubicazione almeno a «in corso».", "wh.lc.none.go": "Applica un ciclo di vita", "wh.lc.change": "Cambia lo stato", "wh.tree.why.nostatus": "Ubicazione {loc}: nessuno stato — richiesto almeno «in corso»"},
    ja: {"wh.lc.label": "ステータス", "wh.lc.tip": "ステータスを変更（ライフサイクル：昇格／降格）", "wh.lc.none": "ステータスなし", "wh.lc.initial": "初期状態", "wh.lc.none.title": "ライフサイクルなし", "wh.lc.none.fn": "機能にライフサイクルが適用されていないため、ステータスがありません。ライフサイクルを適用してから、ここでステータスを変更してください。", "wh.lc.none.loc": "場所にライフサイクルが適用されていないため、ステータスがなく、オブジェクトを関連付けられません。ライフサイクルを適用し、場所を少なくとも「進行中」にしてください。", "wh.lc.none.go": "ライフサイクルを適用", "wh.lc.change": "ステータスを変更", "wh.tree.why.nostatus": "場所 {loc}：ステータスなし — 少なくとも「進行中」が必要"},
    zh: {"wh.lc.label": "状态", "wh.lc.tip": "更改状态（生命周期：升级／降级）", "wh.lc.none": "无状态", "wh.lc.initial": "初始状态", "wh.lc.none.title": "无生命周期", "wh.lc.none.fn": "功能未应用生命周期：它们没有状态。请先为其应用生命周期，再在此更改状态。", "wh.lc.none.loc": "位置未应用生命周期：它们没有状态，也无法关联任何对象。请为其应用生命周期，并将位置至少设为“进行中”。", "wh.lc.none.go": "应用生命周期", "wh.lc.change": "更改状态", "wh.tree.why.nostatus": "位置 {loc}：无状态——至少需要“进行中”"},
  };
  const TXT18 = {
    fr: { "wh.tree.g.support": "Supports (objets 3D sans règle)", "wh.tree.support": "Support (objet 3D)", "wh.tree.support.desc": "Objet 3D non reconnu par les règles : support lu par EtapX 3DInsight", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "géométrie", "wh.id.via.rule": "règle de montage", "wh.tree.mounted": "{n} objet(s) monté(s) dessus", "wh.desc.none": "Description inconnue", "wh.tree.piecestip": "Ses pièces portent le même tag : toutes affichées ensemble dans EtapX 3DInsight", "wh.rerun.running": "Analyse en cours", "wh.rerun.step.start": "Démarrage", "wh.rerun.step.scene": "Lecture de la maquette", "wh.rerun.step.classify": "Analyse des tags", "wh.rerun.step.locations": "Localisations", "wh.rerun.step.functions": "Fonctions", "wh.rerun.step.objects": "Objets électriques et mécaniques", "wh.rerun.step.strips": "Borniers", "wh.rerun.step.done": "Terminé", "wh.rerun": "Relancer l’analyse", "wh.rerun.tip": "Analyser de nouveau le jumeau numérique (règles de tag, borniers, localisations) et redessiner l’arbre", "wh.wire.wire": "Fil", "wh.wire.cable": "Câble" },
    en: { "wh.tree.g.support": "Supports (3D objects with no rule)", "wh.tree.support": "Support (3D object)", "wh.tree.support.desc": "3D object no rule recognises: support read by EtapX 3DInsight", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "geometry", "wh.id.via.rule": "mounting rule", "wh.tree.mounted": "{n} object(s) mounted on it", "wh.desc.none": "Unknown description", "wh.tree.piecestip": "Its pieces carry the same tag: all shown together in EtapX 3DInsight", "wh.rerun.running": "Analysis in progress", "wh.rerun.step.start": "Starting", "wh.rerun.step.scene": "Reading the model", "wh.rerun.step.classify": "Analysing the tags", "wh.rerun.step.locations": "Locations", "wh.rerun.step.functions": "Functions", "wh.rerun.step.objects": "Electrical and mechanical objects", "wh.rerun.step.strips": "Terminal strips", "wh.rerun.step.done": "Done", "wh.rerun": "Re-run the analysis", "wh.rerun.tip": "Analyse the Digital twin again (tag rules, terminal strips, locations) and redraw the tree", "wh.wire.wire": "Wire", "wh.wire.cable": "Cable" },
    de: { "wh.tree.g.support": "Träger (3D-Objekte ohne Regel)", "wh.tree.support": "Träger (3D-Objekt)", "wh.tree.support.desc": "Von keiner Regel erkanntes 3D-Objekt: Träger aus EtapX 3DInsight", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "Geometrie", "wh.id.via.rule": "Montageregel", "wh.tree.mounted": "{n} darauf montierte(s) Objekt(e)", "wh.desc.none": "Unbekannte Beschreibung", "wh.tree.piecestip": "Seine Teile tragen denselben Tag: alle zusammen in EtapX 3DInsight gezeigt", "wh.rerun.running": "Analyse läuft", "wh.rerun.step.start": "Start", "wh.rerun.step.scene": "Modell wird gelesen", "wh.rerun.step.classify": "Tags werden analysiert", "wh.rerun.step.locations": "Orte", "wh.rerun.step.functions": "Funktionen", "wh.rerun.step.objects": "Elektrische und mechanische Objekte", "wh.rerun.step.strips": "Klemmleisten", "wh.rerun.step.done": "Fertig", "wh.rerun": "Analyse erneut starten", "wh.rerun.tip": "Den digitalen Zwilling erneut analysieren (Tag-Regeln, Klemmleisten, Orte) und den Baum neu zeichnen", "wh.wire.wire": "Ader", "wh.wire.cable": "Kabel" },
    es: { "wh.tree.g.support": "Soportes (objetos 3D sin regla)", "wh.tree.support": "Soporte (objeto 3D)", "wh.tree.support.desc": "Objeto 3D no reconocido por las reglas: soporte leído por EtapX 3DInsight", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "geometría", "wh.id.via.rule": "regla de montaje", "wh.tree.mounted": "{n} objeto(s) montado(s) encima", "wh.desc.none": "Descripción desconocida", "wh.tree.piecestip": "Sus piezas llevan el mismo tag: todas mostradas juntas en EtapX 3DInsight", "wh.rerun.running": "Análisis en curso", "wh.rerun.step.start": "Inicio", "wh.rerun.step.scene": "Lectura de la maqueta", "wh.rerun.step.classify": "Análisis de los tags", "wh.rerun.step.locations": "Ubicaciones", "wh.rerun.step.functions": "Funciones", "wh.rerun.step.objects": "Objetos eléctricos y mecánicos", "wh.rerun.step.strips": "Regletas", "wh.rerun.step.done": "Terminado", "wh.rerun": "Relanzar el análisis", "wh.rerun.tip": "Analizar de nuevo el gemelo digital (reglas de tag, regletas, ubicaciones) y redibujar el árbol", "wh.wire.wire": "Hilo", "wh.wire.cable": "Cable" },
    it: { "wh.tree.g.support": "Supporti (oggetti 3D senza regola)", "wh.tree.support": "Supporto (oggetto 3D)", "wh.tree.support.desc": "Oggetto 3D non riconosciuto dalle regole: supporto letto da EtapX 3DInsight", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "geometria", "wh.id.via.rule": "regola di montaggio", "wh.tree.mounted": "{n} oggetto/i montato/i sopra", "wh.desc.none": "Descrizione sconosciuta", "wh.tree.piecestip": "I suoi pezzi portano lo stesso tag: tutti mostrati insieme in EtapX 3DInsight", "wh.rerun.running": "Analisi in corso", "wh.rerun.step.start": "Avvio", "wh.rerun.step.scene": "Lettura del modello", "wh.rerun.step.classify": "Analisi dei tag", "wh.rerun.step.locations": "Ubicazioni", "wh.rerun.step.functions": "Funzioni", "wh.rerun.step.objects": "Oggetti elettrici e meccanici", "wh.rerun.step.strips": "Morsettiere", "wh.rerun.step.done": "Fatto", "wh.rerun": "Rilancia l’analisi", "wh.rerun.tip": "Analizza di nuovo il gemello digitale (regole di tag, morsettiere, ubicazioni) e ridisegna l’albero", "wh.wire.wire": "Filo", "wh.wire.cable": "Cavo" },
    ja: { "wh.tree.g.support": "取付先（ルールのない 3D 物体）", "wh.tree.support": "取付先（3D 物体）", "wh.tree.support.desc": "ルールで認識されない 3D 物体：EtapX 3DInsight が読んだ取付先", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "形状", "wh.id.via.rule": "取付ルール", "wh.tree.mounted": "取付けられた物体 {n} 個", "wh.desc.none": "説明不明", "wh.tree.piecestip": "同じタグの部品：EtapX 3DInsight でまとめて表示", "wh.rerun.running": "分析中", "wh.rerun.step.start": "開始", "wh.rerun.step.scene": "モデルを読み込み中", "wh.rerun.step.classify": "タグを分析中", "wh.rerun.step.locations": "場所", "wh.rerun.step.functions": "機能", "wh.rerun.step.objects": "電気・機械オブジェクト", "wh.rerun.step.strips": "端子台", "wh.rerun.step.done": "完了", "wh.rerun": "分析を再実行", "wh.rerun.tip": "デジタルツインを再分析（タグルール、端子台、場所）してツリーを再描画", "wh.wire.wire": "電線", "wh.wire.cable": "ケーブル" },
    zh: { "wh.tree.g.support": "支撑（无规则的 3D 对象）", "wh.tree.support": "支撑（3D 对象）", "wh.tree.support.desc": "规则未识别的 3D 对象：由 EtapX 3DInsight 读取的支撑", "wh.id.via.3d": "3DInsight", "wh.id.via.geo": "几何", "wh.id.via.rule": "安装规则", "wh.tree.mounted": "安装在其上的对象 {n} 个", "wh.desc.none": "描述未知", "wh.tree.piecestip": "其部件带有相同标签：在 EtapX 3DInsight 中一起显示", "wh.rerun.running": "正在分析", "wh.rerun.step.start": "开始", "wh.rerun.step.scene": "读取模型", "wh.rerun.step.classify": "分析标签", "wh.rerun.step.locations": "位置", "wh.rerun.step.functions": "功能", "wh.rerun.step.objects": "电气和机械对象", "wh.rerun.step.strips": "端子排", "wh.rerun.step.done": "完成", "wh.rerun": "重新分析", "wh.rerun.tip": "重新分析数字孪生（标签规则、端子排、位置）并重绘树", "wh.wire.wire": "导线", "wh.wire.cable": "电缆" },
  };
  for (const [lang, keys] of Object.entries(TXT18)) Object.assign(TXT17[lang], keys);
  for (const [lang, keys] of Object.entries(TXT17)) Object.assign(TXT16[lang], keys);
  for (const [lang, keys] of Object.entries(TXT16)) Object.assign(TXT15[lang], keys);
  for (const [lang, keys] of Object.entries(TXT15)) Object.assign(TXT14[lang], keys);
  for (const [lang, keys] of Object.entries(TXT14)) Object.assign(TXT13[lang], keys);
  for (const [lang, keys] of Object.entries(TXT13)) Object.assign(TXT12[lang], keys);
  for (const [lang, keys] of Object.entries(TXT12)) Object.assign(TXT11[lang], keys);
  for (const [lang, keys] of Object.entries(TXT11)) Object.assign(TXT10[lang], keys);
  for (const [lang, keys] of Object.entries(TXT10)) Object.assign(TXT9[lang], keys);
  for (const [lang, keys] of Object.entries(TXT9)) Object.assign(TXT8[lang], keys);
  for (const [lang, keys] of Object.entries(TXT8)) Object.assign(TXT7[lang], keys);
  for (const [lang, keys] of Object.entries(TXT7)) Object.assign(TXT6[lang], keys);
  for (const [lang, keys] of Object.entries(TXT6)) Object.assign(TXT5[lang], keys);
  for (const [lang, keys] of Object.entries(TXT5)) Object.assign(TXT4[lang], keys);
  for (const [lang, keys] of Object.entries(TXT4)) Object.assign(TXT3[lang], keys);
  for (const [lang, keys] of Object.entries(TXT3)) Object.assign(TXT2[lang], keys);
  for (const [lang, keys] of Object.entries(TXT2)) Object.assign(TXT[lang], keys);
  // the whole model reset, from the highest-level project (warehouse.reset_hierarchy -- user request 2026-12-08)
  const TXT_RESETALL = {
    fr: { "wh.resetall": "Réinitialiser tout le modèle", "wh.resetall.tip": "Réinitialiser toutes les maquettes numériques de ce projet et de tous ses sous-projets",
      "wh.resetall.title": "Réinitialiser tout le modèle de « {p} »", "wh.resetall.body": "Toutes les maquettes numériques de ce projet et de ses sous-projets, à tous les niveaux, redeviennent comme si aucune règle ne leur avait été appliquée : les classes validées de leurs objets, les fonctions et localisations créées depuis leur scène 3D (celles qu'un appareil ou un folio utilise sont conservées) et les codes choisis sont effacés. Si l'une d'elles est verrouillée par son cycle de vie, rien n'est réinitialisé. Relancez ensuite « Par règles » dans chaque projet.",
      "wh.resetall.ok": "Tout réinitialiser", "wh.resetall.done": "Modèle réinitialisé : {m} maquette(s) dans {p} projet(s) — {o} objet(s) validé(s) effacé(s), {d} fonction(s) / localisation(s) supprimée(s), {k} conservée(s) (utilisées), {s} synchronisation(s) retirée(s)." },
    en: { "wh.resetall": "Reset the whole model", "wh.resetall.tip": "Reset every digital mock-up of this project and of all its sub-projects",
      "wh.resetall.title": "Reset the whole model of “{p}”", "wh.resetall.body": "Every digital mock-up of this project and of its sub-projects, at every level, becomes as if no rule had been applied to it: the validated classes of its objects, the functions and locations created from its 3D scene (those a device or a folio uses are kept) and the chosen codes are cleared. If one of them is locked by its lifecycle, nothing is reset. Then run “By rules” again in each project.",
      "wh.resetall.ok": "Reset everything", "wh.resetall.done": "Model reset: {m} mock-up(s) in {p} project(s) — {o} validated object(s) cleared, {d} function(s) / location(s) deleted, {k} kept (in use), {s} synchronisation(s) removed." },
    de: { "wh.resetall": "Gesamtes Modell zurücksetzen", "wh.resetall.tip": "Alle digitalen Modelle dieses Projekts und aller seiner Unterprojekte zurücksetzen",
      "wh.resetall.title": "Gesamtes Modell von „{p}“ zurücksetzen", "wh.resetall.body": "Alle digitalen Modelle dieses Projekts und seiner Unterprojekte, auf allen Ebenen, werden so, als wäre keine Regel angewendet worden: die bestätigten Klassen ihrer Objekte, die aus ihrer 3D-Szene erstellten Funktionen und Orte (die von einem Gerät oder Blatt verwendeten bleiben erhalten) und die gewählten Codes werden gelöscht. Ist eines davon durch seinen Lebenszyklus gesperrt, wird nichts zurückgesetzt. Danach in jedem Projekt erneut „Nach Regeln“ ausführen.",
      "wh.resetall.ok": "Alles zurücksetzen", "wh.resetall.done": "Modell zurückgesetzt: {m} Modell(e) in {p} Projekt(en) — {o} bestätigte(s) Objekt(e) gelöscht, {d} Funktion(en) / Ort(e) gelöscht, {k} beibehalten (in Verwendung), {s} Synchronisation(en) entfernt." },
    es: { "wh.resetall": "Reinicializar todo el modelo", "wh.resetall.tip": "Reinicializar todas las maquetas digitales de este proyecto y de todos sus subproyectos",
      "wh.resetall.title": "Reinicializar todo el modelo de «{p}»", "wh.resetall.body": "Todas las maquetas digitales de este proyecto y de sus subproyectos, en todos los niveles, vuelven a quedar como si no se les hubiera aplicado ninguna regla: se borran las clases validadas de sus objetos, las funciones y localizaciones creadas desde su escena 3D (se conservan las que usa un aparato o un folio) y los códigos elegidos. Si una de ellas está bloqueada por su ciclo de vida, no se reinicializa nada. Después vuelva a lanzar «Por reglas» en cada proyecto.",
      "wh.resetall.ok": "Reinicializar todo", "wh.resetall.done": "Modelo reinicializado: {m} maqueta(s) en {p} proyecto(s) — {o} objeto(s) validado(s) borrado(s), {d} función(es) / localización(es) eliminada(s), {k} conservada(s) (en uso), {s} sincronización(es) retirada(s)." },
    it: { "wh.resetall": "Reinizializza tutto il modello", "wh.resetall.tip": "Reinizializzare tutti i modelli digitali di questo progetto e di tutti i suoi sottoprogetti",
      "wh.resetall.title": "Reinizializza tutto il modello di «{p}»", "wh.resetall.body": "Tutti i modelli digitali di questo progetto e dei suoi sottoprogetti, a tutti i livelli, tornano come se non fosse stata applicata alcuna regola: vengono cancellate le classi validate dei loro oggetti, le funzioni e le localizzazioni create dalla loro scena 3D (quelle usate da un apparecchio o da un foglio sono conservate) e i codici scelti. Se uno di essi è bloccato dal suo ciclo di vita, nulla viene reinizializzato. Poi rilancia «Per regole» in ogni progetto.",
      "wh.resetall.ok": "Reinizializza tutto", "wh.resetall.done": "Modello reinizializzato: {m} modello/i in {p} progetto/i — {o} oggetto/i validato/i cancellato/i, {d} funzione/i / localizzazione/i eliminata/e, {k} conservata/e (in uso), {s} sincronizzazione/i rimossa/e." },
    ja: { "wh.resetall": "モデル全体をリセット", "wh.resetall.tip": "このプロジェクトとすべてのサブプロジェクトのデジタルモックアップをすべてリセット",
      "wh.resetall.title": "「{p}」のモデル全体をリセット", "wh.resetall.body": "このプロジェクトとすべての階層のサブプロジェクトのデジタルモックアップが、ルールを一度も適用していない状態に戻ります。オブジェクトの確定済みクラス、3D シーンから作成された機能とロケーション（機器またはシートで使用中のものは保持）、選択したコードが消去されます。いずれかがライフサイクルでロックされている場合は、何もリセットされません。その後、各プロジェクトで「ルールで」を再実行してください。",
      "wh.resetall.ok": "すべてリセット", "wh.resetall.done": "モデルをリセットしました：{p} 件のプロジェクトのモックアップ {m} 件 — 確定済みオブジェクト {o} 件を消去、機能 / ロケーション {d} 件を削除、{k} 件を保持（使用中）、同期 {s} 件を解除。" },
    zh: { "wh.resetall": "重置整个模型", "wh.resetall.tip": "重置此项目及其所有子项目的全部数字样机",
      "wh.resetall.title": "重置“{p}”的整个模型", "wh.resetall.body": "此项目及其各级子项目的所有数字样机将恢复为从未应用任何规则的状态：清除其对象的已确认类别、从其 3D 场景创建的功能和位置（被设备或图纸页使用的予以保留）以及所选代码。如果其中任何一个被生命周期锁定，则不会重置任何内容。之后请在每个项目中重新运行“按规则”。",
      "wh.resetall.ok": "全部重置", "wh.resetall.done": "模型已重置：{p} 个项目中的 {m} 个样机 — 清除 {o} 个已确认对象，删除 {d} 个功能 / 位置，保留 {k} 个（使用中），移除 {s} 个同步。" } };
  for (const [lang, keys] of Object.entries(TXT_RESETALL)) Object.assign(TXT[lang] || (TXT[lang] = {}), keys);
  // lot 2, "Mise à jour du modèle": the digital mock-up writes into the model; the gaps go into an impact report
  const TXT_MUPD = {
    fr: { "wh.upd": "Mettre à jour le modèle", "wh.upd.tip": "Écrire dans le modèle les objets des maquettes numériques (classes validées, données synchronisées) et leurs relations ; les écarts avec ce que d'autres ont modifié vont dans un rapport d'impact",
      "wh.upd.done": "Modèle mis à jour : {a} objet(s) ajouté(s), {m} modifié(s), {d} supprimé(s), {r} relation(s) changée(s) ; {i} écart(s) dans le rapport d'impact.",
      "wh.imp.banner": "Rapport d'impact : {n} écart(s) entre la maquette numérique et le modèle, à décider.", "wh.imp.open": "Examiner",
      "wh.imp.title": "Rapport d'impact", "wh.imp.intro": "La maquette numérique propose ces changements sur des objets que d'autres ont modifiés depuis. Pour chacun : appliquer le changement de la maquette, ou garder le modèle tel qu'il est (le même écart ne sera plus proposé).",
      "wh.imp.mockup": "Maquette numérique « {m} »", "wh.imp.op.add": "Remettre", "wh.imp.op.modify": "Modifier", "wh.imp.op.delete": "Supprimer",
      "wh.imp.by": "modifié par {who} ({src}) le {d}", "wh.imp.apply": "Appliquer", "wh.imp.keep": "Garder le modèle", "wh.imp.undecided": "À décider",
      "wh.imp.allapply": "Tout appliquer", "wh.imp.allkeep": "Tout garder", "wh.imp.ok": "Valider les choix", "wh.imp.none": "Aucun choix fait.",
      "wh.imp.done": "Rapport d'impact : {a} écart(s) appliqué(s), {k} gardé(s)." },
    en: { "wh.upd": "Update the model", "wh.upd.tip": "Write into the model the objects of the digital mock-ups (validated classes, synchronised data) and their relations; the gaps with what others changed go into an impact report",
      "wh.upd.done": "Model updated: {a} object(s) added, {m} modified, {d} deleted, {r} relation(s) changed; {i} gap(s) in the impact report.",
      "wh.imp.banner": "Impact report: {n} gap(s) between the digital mock-up and the model, to decide.", "wh.imp.open": "Review",
      "wh.imp.title": "Impact report", "wh.imp.intro": "The digital mock-up proposes these changes to objects others have changed since. For each: apply the mock-up's change, or keep the model as it is (the same gap will not be proposed again).",
      "wh.imp.mockup": "Digital mock-up “{m}”", "wh.imp.op.add": "Put back", "wh.imp.op.modify": "Modify", "wh.imp.op.delete": "Delete",
      "wh.imp.by": "changed by {who} ({src}) on {d}", "wh.imp.apply": "Apply", "wh.imp.keep": "Keep the model", "wh.imp.undecided": "To decide",
      "wh.imp.allapply": "Apply all", "wh.imp.allkeep": "Keep all", "wh.imp.ok": "Confirm the choices", "wh.imp.none": "No choice made.",
      "wh.imp.done": "Impact report: {a} gap(s) applied, {k} kept." },
    de: { "wh.upd": "Modell aktualisieren", "wh.upd.tip": "Die Objekte der digitalen Modelle (bestätigte Klassen, synchronisierte Daten) und ihre Beziehungen in das Modell schreiben; Abweichungen von dem, was andere geändert haben, kommen in einen Auswirkungsbericht",
      "wh.upd.done": "Modell aktualisiert: {a} Objekt(e) hinzugefügt, {m} geändert, {d} gelöscht, {r} Beziehung(en) geändert; {i} Abweichung(en) im Auswirkungsbericht.",
      "wh.imp.banner": "Auswirkungsbericht: {n} Abweichung(en) zwischen digitalem Modell und Modell, zu entscheiden.", "wh.imp.open": "Prüfen",
      "wh.imp.title": "Auswirkungsbericht", "wh.imp.intro": "Das digitale Modell schlägt diese Änderungen an Objekten vor, die andere inzwischen geändert haben. Für jede: die Änderung übernehmen oder das Modell unverändert lassen (dieselbe Abweichung wird nicht erneut vorgeschlagen).",
      "wh.imp.mockup": "Digitales Modell „{m}“", "wh.imp.op.add": "Wiederherstellen", "wh.imp.op.modify": "Ändern", "wh.imp.op.delete": "Löschen",
      "wh.imp.by": "geändert von {who} ({src}) am {d}", "wh.imp.apply": "Übernehmen", "wh.imp.keep": "Modell behalten", "wh.imp.undecided": "Zu entscheiden",
      "wh.imp.allapply": "Alle übernehmen", "wh.imp.allkeep": "Alle behalten", "wh.imp.ok": "Auswahl bestätigen", "wh.imp.none": "Keine Auswahl getroffen.",
      "wh.imp.done": "Auswirkungsbericht: {a} Abweichung(en) übernommen, {k} behalten." },
    es: { "wh.upd": "Actualizar el modelo", "wh.upd.tip": "Escribir en el modelo los objetos de las maquetas digitales (clases validadas, datos sincronizados) y sus relaciones; las diferencias con lo que otros modificaron van a un informe de impacto",
      "wh.upd.done": "Modelo actualizado: {a} objeto(s) añadido(s), {m} modificado(s), {d} eliminado(s), {r} relación(es) cambiada(s); {i} diferencia(s) en el informe de impacto.",
      "wh.imp.banner": "Informe de impacto: {n} diferencia(s) entre la maqueta digital y el modelo, por decidir.", "wh.imp.open": "Examinar",
      "wh.imp.title": "Informe de impacto", "wh.imp.intro": "La maqueta digital propone estos cambios en objetos que otros han modificado desde entonces. Para cada uno: aplicar el cambio de la maqueta o conservar el modelo tal cual (la misma diferencia no se volverá a proponer).",
      "wh.imp.mockup": "Maqueta digital «{m}»", "wh.imp.op.add": "Restaurar", "wh.imp.op.modify": "Modificar", "wh.imp.op.delete": "Eliminar",
      "wh.imp.by": "modificado por {who} ({src}) el {d}", "wh.imp.apply": "Aplicar", "wh.imp.keep": "Conservar el modelo", "wh.imp.undecided": "Por decidir",
      "wh.imp.allapply": "Aplicar todo", "wh.imp.allkeep": "Conservar todo", "wh.imp.ok": "Validar las elecciones", "wh.imp.none": "Ninguna elección hecha.",
      "wh.imp.done": "Informe de impacto: {a} diferencia(s) aplicada(s), {k} conservada(s)." },
    it: { "wh.upd": "Aggiorna il modello", "wh.upd.tip": "Scrivere nel modello gli oggetti dei modelli digitali (classi validate, dati sincronizzati) e le loro relazioni; le differenze con ciò che altri hanno modificato vanno in un rapporto d'impatto",
      "wh.upd.done": "Modello aggiornato: {a} oggetto/i aggiunto/i, {m} modificato/i, {d} eliminato/i, {r} relazione/i cambiata/e; {i} differenza/e nel rapporto d'impatto.",
      "wh.imp.banner": "Rapporto d'impatto: {n} differenza/e tra il modello digitale e il modello, da decidere.", "wh.imp.open": "Esamina",
      "wh.imp.title": "Rapporto d'impatto", "wh.imp.intro": "Il modello digitale propone queste modifiche su oggetti che altri hanno modificato nel frattempo. Per ciascuna: applicare la modifica o mantenere il modello com'è (la stessa differenza non sarà più proposta).",
      "wh.imp.mockup": "Modello digitale «{m}»", "wh.imp.op.add": "Ripristinare", "wh.imp.op.modify": "Modificare", "wh.imp.op.delete": "Eliminare",
      "wh.imp.by": "modificato da {who} ({src}) il {d}", "wh.imp.apply": "Applica", "wh.imp.keep": "Mantieni il modello", "wh.imp.undecided": "Da decidere",
      "wh.imp.allapply": "Applica tutto", "wh.imp.allkeep": "Mantieni tutto", "wh.imp.ok": "Conferma le scelte", "wh.imp.none": "Nessuna scelta fatta.",
      "wh.imp.done": "Rapporto d'impatto: {a} differenza/e applicata/e, {k} mantenuta/e." },
    ja: { "wh.upd": "モデルを更新", "wh.upd.tip": "デジタルモックアップのオブジェクト（確定済みクラス、同期データ）とその関係をモデルに書き込みます。他の人が変更した内容との差異は影響レポートに入ります",
      "wh.upd.done": "モデルを更新しました：オブジェクト {a} 件追加、{m} 件変更、{d} 件削除、関係 {r} 件変更。影響レポートに差異 {i} 件。",
      "wh.imp.banner": "影響レポート：デジタルモックアップとモデルの間に判断待ちの差異が {n} 件あります。", "wh.imp.open": "確認",
      "wh.imp.title": "影響レポート", "wh.imp.intro": "デジタルモックアップは、その後他の人が変更したオブジェクトに対してこれらの変更を提案しています。それぞれについて、モックアップの変更を適用するか、モデルをそのまま保持するかを選んでください（同じ差異は再提案されません）。",
      "wh.imp.mockup": "デジタルモックアップ「{m}」", "wh.imp.op.add": "復元", "wh.imp.op.modify": "変更", "wh.imp.op.delete": "削除",
      "wh.imp.by": "{who}（{src}）が {d} に変更", "wh.imp.apply": "適用", "wh.imp.keep": "モデルを保持", "wh.imp.undecided": "未決定",
      "wh.imp.allapply": "すべて適用", "wh.imp.allkeep": "すべて保持", "wh.imp.ok": "選択を確定", "wh.imp.none": "選択されていません。",
      "wh.imp.done": "影響レポート：差異 {a} 件を適用、{k} 件を保持。" },
    zh: { "wh.upd": "更新模型", "wh.upd.tip": "将数字样机的对象（已确认类别、同步数据）及其关系写入模型；与他人修改内容之间的差异进入影响报告",
      "wh.upd.done": "模型已更新：新增 {a} 个对象，修改 {m} 个，删除 {d} 个，变更 {r} 个关系；影响报告中有 {i} 个差异。",
      "wh.imp.banner": "影响报告：数字样机与模型之间有 {n} 个差异待决定。", "wh.imp.open": "查看",
      "wh.imp.title": "影响报告", "wh.imp.intro": "数字样机对他人此后修改过的对象提出了这些变更。请逐一选择：应用样机的变更，或保持模型不变（同一差异不会再次提出）。",
      "wh.imp.mockup": "数字样机“{m}”", "wh.imp.op.add": "恢复", "wh.imp.op.modify": "修改", "wh.imp.op.delete": "删除",
      "wh.imp.by": "由 {who}（{src}）于 {d} 修改", "wh.imp.apply": "应用", "wh.imp.keep": "保持模型", "wh.imp.undecided": "待决定",
      "wh.imp.allapply": "全部应用", "wh.imp.allkeep": "全部保持", "wh.imp.ok": "确认选择", "wh.imp.none": "未做任何选择。",
      "wh.imp.done": "影响报告：已应用 {a} 个差异，保持 {k} 个。" } };
  for (const [lang, keys] of Object.entries(TXT_MUPD)) Object.assign(TXT[lang] || (TXT[lang] = {}), keys);
  // the conformity with the standards: a section of its own, filtered by severity (user request 2026-12-10)
  const TXT_CONF = {
    fr: { "wh.tree.list": "Liste des objets", "wh.tab.objs": "Objets", "wh.tip.objs": "Les autres objets du modèle : appareils, bornes, fils, câbles, rails…", "wh.title.objs": "Objets du modèle", "wh.sub.objs": "Tous les objets du modèle de la hiérarchie, hors fonctions et localisations, avec leur projet d'origine et leurs relations. Ils viennent des maquettes numériques (objets validés, synchronisations) et des schémas.", "wh.cat.allobjs": "Tous les objets", "wh.objs.loading": "Lecture du modèle…", "wh.objs.none": "Le modèle ne contient encore aucun objet en dehors des fonctions et localisations : validez l'interprétation de la maquette, puis cliquez sur « Mettre à jour le modèle ».", "wh.objs.count": "{n} objet(s) affiché(s) sur {t}", "wh.objs.more": "… et {n} de plus : affinez la recherche ou choisissez un type.", "wh.objs.c.kind": "Type", "wh.objs.c.code": "Code / nom", "wh.objs.c.origin": "Projet d'origine", "wh.objs.c.rels": "Relations", "wh.objs.3d": "3D", "wh.objs.3d.tip": "Voir l'objet dans EtapX 3DInsight", "wh.objs.k.link": "Liaisons", "wh.objs.k.potential": "Potentiels", "wh.rel.mounted_on": "monté sur", "wh.rel.located_in": "situé dans", "wh.rel.part_of": "fait partie de", "wh.rel.connects": "relie", "wh.rel.member_of": "potentiel", "wh.objs.end.from": "de", "wh.objs.end.to": "vers", "wh.rep": "Rapport de conformité", "wh.rep.tip": "Générer le rapport de conformité du modèle aux normes de l'analyse (PDF, HTML, Excel, CSV, JSON)", "wh.rep.title": "Rapport de conformité du modèle", "wh.rep.intro": "L'analyse de la maquette numérique est relancée avec les normes choisies pour le projet, puis mise en forme : produit et version, organisation, projet, environnement, maquette, date, personne qui lance le rapport, référence, statut général, résultat par norme et écarts par contrôle.", "wh.rep.fmt": "Format", "wh.rep.go": "Générer le rapport", "wh.rep.running": "Génération…", "wh.rep.lang": "Le rapport est rédigé en anglais (les constats des contrôles existent en français et en anglais).", "wh.rep.done": "Rapport téléchargé : {name}", "wh.rep.f.pdf": "PDF (document)", "wh.rep.f.html": "HTML (page imprimable)", "wh.rep.f.xlsx": "Excel (.xlsx)", "wh.rep.f.csv": "CSV (séparateur ;)", "wh.rep.f.json": "JSON (données)", "wh.id.gst.warn": "Respect des normes avec avertissements", "wh.id.nflag.warn": "Respectée, à vérifier : {w} avertissement(s), {i} information(s)", "wh.id.gst.ok": "Respect des normes", "wh.id.gst.ko": "Non-respect des normes", "wh.id.nflag.ko": "Non respectée : {e} erreur(s), {w} avertissement(s), {i} information(s)", "wh.id.nflag.ok": "Conforme : aucun avertissement ({i} information(s))", "wh.id.nflag.na": "Rien de cette norme ne se lit dans la maquette 3D : à vérifier hors maquette", "wh.id.shown": "{s} affiché(s)", "wh.id.q.tip": "Cherche dans le code, le nom, l'objet 3D, la règle et l'explication de chaque élément, et dans les titres des groupes et des domaines (« Localisations », « Électrique »…) : tout le groupe s'affiche. Majuscules et accents ignorés.", "wh.id.conf.fw": "Avertissements ({n})", "wh.id.conf.fi": "Informations ({n})", "wh.id.conf.fnone": "Aucun écart avec ce filtre.",
      "wh.id.hideold.n": "{n} élément(s) existant(s) ou validé(s)", "wh.id.hideold.none": "Aucun élément existant ou validé : tout est nouveau." },
    en: { "wh.tree.list": "Object list", "wh.tab.objs": "Objects", "wh.tip.objs": "The other objects of the model: devices, terminals, wires, cables, rails…", "wh.title.objs": "Objects of the model", "wh.sub.objs": "Every object of the model of the hierarchy, other than functions and locations, with its project of origin and its relations. They come from the digital mock-ups (validated objects, synchronisations) and the schematics.", "wh.cat.allobjs": "All objects", "wh.objs.loading": "Reading the model…", "wh.objs.none": "The model has no object yet other than functions and locations: validate the interpretation of the mock-up, then click \"Update the model\".", "wh.objs.count": "{n} object(s) shown out of {t}", "wh.objs.more": "… and {n} more: refine the search or choose a type.", "wh.objs.c.kind": "Type", "wh.objs.c.code": "Code / name", "wh.objs.c.origin": "Project of origin", "wh.objs.c.rels": "Relations", "wh.objs.3d": "3D", "wh.objs.3d.tip": "Show the object in EtapX 3DInsight", "wh.objs.k.link": "Links", "wh.objs.k.potential": "Potentials", "wh.rel.mounted_on": "mounted on", "wh.rel.located_in": "located in", "wh.rel.part_of": "part of", "wh.rel.connects": "connects", "wh.rel.member_of": "potential", "wh.objs.end.from": "from", "wh.objs.end.to": "to", "wh.rep": "Conformity report", "wh.rep.tip": "Generate the conformity report of the model with the standards of the analysis (PDF, HTML, Excel, CSV, JSON)", "wh.rep.title": "Model conformity report", "wh.rep.intro": "The analysis of the digital mock-up is run again with the standards chosen for the project, then laid out: product and version, organisation, project, environment, mock-up, date, person who runs the report, reference, general status, result per standard and deviations by check.", "wh.rep.fmt": "Format", "wh.rep.go": "Generate the report", "wh.rep.running": "Generating…", "wh.rep.lang": "The report is written in English (the findings of the checks exist in French and English).", "wh.rep.done": "Report downloaded: {name}", "wh.rep.f.pdf": "PDF (document)", "wh.rep.f.html": "HTML (printable page)", "wh.rep.f.xlsx": "Excel (.xlsx)", "wh.rep.f.csv": "CSV (; separator)", "wh.rep.f.json": "JSON (data)", "wh.id.gst.warn": "Standards respected with warnings", "wh.id.nflag.warn": "Respected, to check: {w} warning(s), {i} information", "wh.id.gst.ok": "Standards respected", "wh.id.gst.ko": "Standards not respected", "wh.id.nflag.ko": "Not respected: {e} error(s), {w} warning(s), {i} information", "wh.id.nflag.ok": "Compliant: no warning ({i} information)", "wh.id.nflag.na": "Nothing of this standard can be read in the 3D model: to check outside the model", "wh.id.shown": "{s} shown", "wh.id.q.tip": "Searches the code, name, 3D object, rule and explanation of each item, and the titles of the groups and domains (\"Locations\", \"Electric\"…): the whole group is shown. Case and accents ignored.", "wh.id.conf.fw": "Warnings ({n})", "wh.id.conf.fi": "Information ({n})", "wh.id.conf.fnone": "No deviation with this filter.",
      "wh.id.hideold.n": "{n} existing or validated item(s)", "wh.id.hideold.none": "No existing or validated item: everything is new." },
    de: { "wh.tree.list": "Objektliste", "wh.tab.objs": "Objekte", "wh.tip.objs": "Die übrigen Objekte des Modells: Geräte, Klemmen, Drähte, Kabel, Schienen…", "wh.title.objs": "Objekte des Modells", "wh.sub.objs": "Alle Objekte des Modells der Hierarchie außer Funktionen und Orten, mit Ursprungsprojekt und Beziehungen. Sie stammen aus den digitalen Modellen (validierte Objekte, Synchronisationen) und den Schaltplänen.", "wh.cat.allobjs": "Alle Objekte", "wh.objs.loading": "Modell wird gelesen…", "wh.objs.none": "Das Modell enthält noch keine Objekte außer Funktionen und Orten: bestätigen Sie die Interpretation des Modells und klicken Sie dann auf „Modell aktualisieren“.", "wh.objs.count": "{n} von {t} Objekt(en) angezeigt", "wh.objs.more": "… und {n} weitere: Suche verfeinern oder einen Typ wählen.", "wh.objs.c.kind": "Typ", "wh.objs.c.code": "Code / Name", "wh.objs.c.origin": "Ursprungsprojekt", "wh.objs.c.rels": "Beziehungen", "wh.objs.3d": "3D", "wh.objs.3d.tip": "Objekt in EtapX 3DInsight anzeigen", "wh.objs.k.link": "Verbindungen", "wh.objs.k.potential": "Potentiale", "wh.rel.mounted_on": "montiert auf", "wh.rel.located_in": "befindet sich in", "wh.rel.part_of": "gehört zu", "wh.rel.connects": "verbindet", "wh.rel.member_of": "Potential", "wh.objs.end.from": "von", "wh.objs.end.to": "nach", "wh.rep": "Konformitätsbericht", "wh.rep.tip": "Konformitätsbericht des Modells mit den Normen der Analyse erzeugen (PDF, HTML, Excel, CSV, JSON)", "wh.rep.title": "Konformitätsbericht des Modells", "wh.rep.intro": "Die Analyse des digitalen Modells wird mit den für das Projekt gewählten Normen erneut ausgeführt und aufbereitet: Produkt und Version, Organisation, Projekt, Umgebung, Modell, Datum, ausführende Person, Referenz, Gesamtstatus, Ergebnis je Norm und Abweichungen je Prüfung.", "wh.rep.fmt": "Format", "wh.rep.go": "Bericht erzeugen", "wh.rep.running": "Wird erzeugt…", "wh.rep.lang": "Der Bericht wird auf Englisch verfasst (die Befunde der Prüfungen gibt es auf Französisch und Englisch).", "wh.rep.done": "Bericht heruntergeladen: {name}", "wh.rep.f.pdf": "PDF (Dokument)", "wh.rep.f.html": "HTML (druckbare Seite)", "wh.rep.f.xlsx": "Excel (.xlsx)", "wh.rep.f.csv": "CSV (Trennzeichen ;)", "wh.rep.f.json": "JSON (Daten)", "wh.id.gst.warn": "Normen eingehalten mit Warnungen", "wh.id.nflag.warn": "Eingehalten, zu prüfen: {w} Warnung(en), {i} Information(en)", "wh.id.gst.ok": "Normen eingehalten", "wh.id.gst.ko": "Normen nicht eingehalten", "wh.id.nflag.ko": "Nicht eingehalten: {e} Fehler, {w} Warnung(en), {i} Information(en)", "wh.id.nflag.ok": "Konform: keine Warnung ({i} Information(en))", "wh.id.nflag.na": "Nichts aus dieser Norm ist im 3D-Modell lesbar: außerhalb des Modells zu prüfen", "wh.id.shown": "{s} angezeigt", "wh.id.q.tip": "Sucht in Code, Name, 3D-Objekt, Regel und Erklärung jedes Elements sowie in den Titeln der Gruppen und Bereiche („Orte“, „Elektrisch“…): die ganze Gruppe wird angezeigt. Groß-/Kleinschreibung und Akzente werden ignoriert.", "wh.id.conf.fw": "Warnungen ({n})", "wh.id.conf.fi": "Informationen ({n})", "wh.id.conf.fnone": "Keine Abweichung mit diesem Filter.",
      "wh.id.hideold.n": "{n} vorhandene oder bestätigte Element(e)", "wh.id.hideold.none": "Kein vorhandenes oder bestätigtes Element: alles ist neu." },
    es: { "wh.tree.list": "Lista de objetos", "wh.tab.objs": "Objetos", "wh.tip.objs": "Los demás objetos del modelo: aparatos, bornes, hilos, cables, carriles…", "wh.title.objs": "Objetos del modelo", "wh.sub.objs": "Todos los objetos del modelo de la jerarquía, salvo funciones y ubicaciones, con su proyecto de origen y sus relaciones. Proceden de las maquetas digitales (objetos validados, sincronizaciones) y de los esquemas.", "wh.cat.allobjs": "Todos los objetos", "wh.objs.loading": "Leyendo el modelo…", "wh.objs.none": "El modelo aún no contiene objetos aparte de funciones y ubicaciones: valide la interpretación de la maqueta y luego pulse «Actualizar el modelo».", "wh.objs.count": "{n} objeto(s) mostrado(s) de {t}", "wh.objs.more": "… y {n} más: afine la búsqueda o elija un tipo.", "wh.objs.c.kind": "Tipo", "wh.objs.c.code": "Código / nombre", "wh.objs.c.origin": "Proyecto de origen", "wh.objs.c.rels": "Relaciones", "wh.objs.3d": "3D", "wh.objs.3d.tip": "Ver el objeto en EtapX 3DInsight", "wh.objs.k.link": "Enlaces", "wh.objs.k.potential": "Potenciales", "wh.rel.mounted_on": "montado en", "wh.rel.located_in": "situado en", "wh.rel.part_of": "forma parte de", "wh.rel.connects": "conecta", "wh.rel.member_of": "potencial", "wh.objs.end.from": "de", "wh.objs.end.to": "a", "wh.rep": "Informe de conformidad", "wh.rep.tip": "Generar el informe de conformidad del modelo con las normas del análisis (PDF, HTML, Excel, CSV, JSON)", "wh.rep.title": "Informe de conformidad del modelo", "wh.rep.intro": "El análisis de la maqueta digital se ejecuta de nuevo con las normas elegidas para el proyecto y se presenta: producto y versión, organización, proyecto, entorno, maqueta, fecha, persona que lo lanza, referencia, estado general, resultado por norma y desviaciones por control.", "wh.rep.fmt": "Formato", "wh.rep.go": "Generar el informe", "wh.rep.running": "Generando…", "wh.rep.lang": "El informe se redacta en inglés (las constataciones de los controles existen en francés e inglés).", "wh.rep.done": "Informe descargado: {name}", "wh.rep.f.pdf": "PDF (documento)", "wh.rep.f.html": "HTML (página imprimible)", "wh.rep.f.xlsx": "Excel (.xlsx)", "wh.rep.f.csv": "CSV (separador ;)", "wh.rep.f.json": "JSON (datos)", "wh.id.gst.warn": "Normas respetadas con advertencias", "wh.id.nflag.warn": "Respetada, a verificar: {w} advertencia(s), {i} información(es)", "wh.id.gst.ok": "Normas respetadas", "wh.id.gst.ko": "Normas no respetadas", "wh.id.nflag.ko": "No respetada: {e} error(es), {w} advertencia(s), {i} información(es)", "wh.id.nflag.ok": "Conforme: ninguna advertencia ({i} información(es))", "wh.id.nflag.na": "Nada de esta norma se lee en la maqueta 3D: a verificar fuera de la maqueta", "wh.id.shown": "{s} mostrado(s)", "wh.id.q.tip": "Busca en el código, el nombre, el objeto 3D, la regla y la explicación de cada elemento, y en los títulos de los grupos y dominios («Ubicaciones», «Eléctrico»…): se muestra todo el grupo. Sin distinguir mayúsculas ni acentos.", "wh.id.conf.fw": "Advertencias ({n})", "wh.id.conf.fi": "Informaciones ({n})", "wh.id.conf.fnone": "Ninguna desviación con este filtro.",
      "wh.id.hideold.n": "{n} elemento(s) existente(s) o validado(s)", "wh.id.hideold.none": "Ningún elemento existente o validado: todo es nuevo." },
    it: { "wh.tree.list": "Elenco degli oggetti", "wh.tab.objs": "Oggetti", "wh.tip.objs": "Gli altri oggetti del modello: apparecchi, morsetti, fili, cavi, guide…", "wh.title.objs": "Oggetti del modello", "wh.sub.objs": "Tutti gli oggetti del modello della gerarchia, tranne funzioni e ubicazioni, con il progetto di origine e le relazioni. Provengono dai modelli digitali (oggetti validati, sincronizzazioni) e dagli schemi.", "wh.cat.allobjs": "Tutti gli oggetti", "wh.objs.loading": "Lettura del modello…", "wh.objs.none": "Il modello non contiene ancora oggetti oltre a funzioni e ubicazioni: convalida l'interpretazione del modello, poi fai clic su «Aggiorna il modello».", "wh.objs.count": "{n} oggetto/i visualizzato/i su {t}", "wh.objs.more": "… e altri {n}: affina la ricerca o scegli un tipo.", "wh.objs.c.kind": "Tipo", "wh.objs.c.code": "Codice / nome", "wh.objs.c.origin": "Progetto di origine", "wh.objs.c.rels": "Relazioni", "wh.objs.3d": "3D", "wh.objs.3d.tip": "Mostra l'oggetto in EtapX 3DInsight", "wh.objs.k.link": "Collegamenti", "wh.objs.k.potential": "Potenziali", "wh.rel.mounted_on": "montato su", "wh.rel.located_in": "situato in", "wh.rel.part_of": "fa parte di", "wh.rel.connects": "collega", "wh.rel.member_of": "potenziale", "wh.objs.end.from": "da", "wh.objs.end.to": "a", "wh.rep": "Rapporto di conformità", "wh.rep.tip": "Genera il rapporto di conformità del modello alle norme dell'analisi (PDF, HTML, Excel, CSV, JSON)", "wh.rep.title": "Rapporto di conformità del modello", "wh.rep.intro": "L'analisi del modello digitale viene rieseguita con le norme scelte per il progetto e impaginata: prodotto e versione, organizzazione, progetto, ambiente, modello, data, persona che lo avvia, riferimento, stato generale, risultato per norma e scostamenti per controllo.", "wh.rep.fmt": "Formato", "wh.rep.go": "Genera il rapporto", "wh.rep.running": "Generazione…", "wh.rep.lang": "Il rapporto è redatto in inglese (i rilievi dei controlli esistono in francese e inglese).", "wh.rep.done": "Rapporto scaricato: {name}", "wh.rep.f.pdf": "PDF (documento)", "wh.rep.f.html": "HTML (pagina stampabile)", "wh.rep.f.xlsx": "Excel (.xlsx)", "wh.rep.f.csv": "CSV (separatore ;)", "wh.rep.f.json": "JSON (dati)", "wh.id.gst.warn": "Norme rispettate con avvertenze", "wh.id.nflag.warn": "Rispettata, da verificare: {w} avvertenza/e, {i} informazione/i", "wh.id.gst.ok": "Norme rispettate", "wh.id.gst.ko": "Norme non rispettate", "wh.id.nflag.ko": "Non rispettata: {e} errore/i, {w} avvertenza/e, {i} informazione/i", "wh.id.nflag.ok": "Conforme: nessuna avvertenza ({i} informazione/i)", "wh.id.nflag.na": "Nulla di questa norma si legge nel modello 3D: da verificare fuori dal modello", "wh.id.shown": "{s} visualizzato/i", "wh.id.q.tip": "Cerca nel codice, nome, oggetto 3D, regola e spiegazione di ogni elemento, e nei titoli dei gruppi e dei domini («Ubicazioni», «Elettrico»…): viene mostrato tutto il gruppo. Maiuscole e accenti ignorati.", "wh.id.conf.fw": "Avvertenze ({n})", "wh.id.conf.fi": "Informazioni ({n})", "wh.id.conf.fnone": "Nessuno scostamento con questo filtro.",
      "wh.id.hideold.n": "{n} elemento/i esistente/i o convalidato/i", "wh.id.hideold.none": "Nessun elemento esistente o convalidato: è tutto nuovo." },
    ja: { "wh.tree.list": "オブジェクト一覧", "wh.tab.objs": "オブジェクト", "wh.tip.objs": "モデルのその他のオブジェクト：機器、端子、電線、ケーブル、レールなど", "wh.title.objs": "モデルのオブジェクト", "wh.sub.objs": "階層のモデルに含まれる、機能とロケーション以外のすべてのオブジェクト（元のプロジェクトと関係付き）。デジタルモックアップ（検証済みオブジェクト、同期）と回路図から取り込まれます。", "wh.cat.allobjs": "すべてのオブジェクト", "wh.objs.loading": "モデルを読み込み中…", "wh.objs.none": "モデルには機能とロケーション以外のオブジェクトがまだありません。モックアップの解釈を確定してから「モデルを更新」をクリックしてください。", "wh.objs.count": "{t} 件中 {n} 件を表示", "wh.objs.more": "…ほか {n} 件：検索を絞り込むか種類を選んでください。", "wh.objs.c.kind": "種類", "wh.objs.c.code": "コード / 名前", "wh.objs.c.origin": "元のプロジェクト", "wh.objs.c.rels": "関係", "wh.objs.3d": "3D", "wh.objs.3d.tip": "EtapX 3DInsight でオブジェクトを表示", "wh.objs.k.link": "リンク", "wh.objs.k.potential": "電位", "wh.rel.mounted_on": "取付先", "wh.rel.located_in": "所在", "wh.rel.part_of": "所属", "wh.rel.connects": "接続", "wh.rel.member_of": "電位", "wh.objs.end.from": "始点", "wh.objs.end.to": "終点", "wh.rep": "適合性レポート", "wh.rep.tip": "分析の規格に対するモデルの適合性レポートを生成（PDF、HTML、Excel、CSV、JSON）", "wh.rep.title": "モデルの適合性レポート", "wh.rep.intro": "プロジェクトで選択した規格でデジタルモックアップの分析を再実行し、製品とバージョン、組織、プロジェクト、環境、モックアップ、日付、実行者、参照番号、全体ステータス、規格ごとの結果、チェックごとの逸脱をまとめます。", "wh.rep.fmt": "形式", "wh.rep.go": "レポートを生成", "wh.rep.running": "生成中…", "wh.rep.lang": "レポートは英語で作成されます（チェックの所見はフランス語と英語のみ）。", "wh.rep.done": "レポートをダウンロードしました：{name}", "wh.rep.f.pdf": "PDF（文書）", "wh.rep.f.html": "HTML（印刷用ページ）", "wh.rep.f.xlsx": "Excel（.xlsx）", "wh.rep.f.csv": "CSV（区切り ;）", "wh.rep.f.json": "JSON（データ）", "wh.id.gst.warn": "規格に適合（警告あり）", "wh.id.nflag.warn": "適合・要確認：警告 {w} 件、情報 {i} 件", "wh.id.gst.ok": "規格に適合", "wh.id.gst.ko": "規格に不適合", "wh.id.nflag.ko": "不適合：エラー {e} 件、警告 {w} 件、情報 {i} 件", "wh.id.nflag.ok": "適合：警告なし（情報 {i} 件）", "wh.id.nflag.na": "この規格の内容は 3D モデルからは読み取れません：モデル外で確認してください", "wh.id.shown": "{s} 件表示", "wh.id.q.tip": "各項目のコード、名前、3D オブジェクト、ルール、説明、およびグループと領域の見出し（「ロケーション」「電気」など）を検索します。見出しに一致するとグループ全体が表示されます。大文字小文字とアクセントは区別しません。", "wh.id.conf.fw": "警告（{n}）", "wh.id.conf.fi": "情報（{n}）", "wh.id.conf.fnone": "このフィルターに該当する逸脱はありません。",
      "wh.id.hideold.n": "既存または検証済みの項目 {n} 件", "wh.id.hideold.none": "既存または検証済みの項目はありません：すべて新規です。" },
    zh: { "wh.tree.list": "对象列表", "wh.tab.objs": "对象", "wh.tip.objs": "模型中的其他对象：设备、端子、导线、电缆、导轨等", "wh.title.objs": "模型对象", "wh.sub.objs": "层级模型中除功能和位置以外的所有对象，附其来源项目和关系。它们来自数字样机（已验证的对象、同步）和原理图。", "wh.cat.allobjs": "全部对象", "wh.objs.loading": "正在读取模型…", "wh.objs.none": "模型中除功能和位置外尚无其他对象：请确认样机解释，然后点击“更新模型”。", "wh.objs.count": "显示 {n} / {t} 个对象", "wh.objs.more": "…还有 {n} 个：请细化搜索或选择类型。", "wh.objs.c.kind": "类型", "wh.objs.c.code": "代码 / 名称", "wh.objs.c.origin": "来源项目", "wh.objs.c.rels": "关系", "wh.objs.3d": "3D", "wh.objs.3d.tip": "在 EtapX 3DInsight 中查看对象", "wh.objs.k.link": "连接", "wh.objs.k.potential": "电位", "wh.rel.mounted_on": "安装于", "wh.rel.located_in": "位于", "wh.rel.part_of": "属于", "wh.rel.connects": "连接", "wh.rel.member_of": "电位", "wh.objs.end.from": "从", "wh.objs.end.to": "到", "wh.rep": "符合性报告", "wh.rep.tip": "生成模型相对于分析标准的符合性报告（PDF、HTML、Excel、CSV、JSON）", "wh.rep.title": "模型符合性报告", "wh.rep.intro": "使用为项目选择的标准重新运行数字样机分析，并整理为报告：产品及版本、组织、项目、环境、样机、日期、运行人、编号、总体状态、各标准结果及各检查的偏差。", "wh.rep.fmt": "格式", "wh.rep.go": "生成报告", "wh.rep.running": "正在生成…", "wh.rep.lang": "报告以英文编写（检查结果仅有法文和英文）。", "wh.rep.done": "报告已下载：{name}", "wh.rep.f.pdf": "PDF（文档）", "wh.rep.f.html": "HTML（可打印页面）", "wh.rep.f.xlsx": "Excel（.xlsx）", "wh.rep.f.csv": "CSV（分隔符 ;）", "wh.rep.f.json": "JSON（数据）", "wh.id.gst.warn": "符合标准（有警告）", "wh.id.nflag.warn": "符合，需检查：{w} 个警告，{i} 条信息", "wh.id.gst.ok": "符合标准", "wh.id.gst.ko": "不符合标准", "wh.id.nflag.ko": "不符合：{e} 个错误，{w} 个警告，{i} 条信息", "wh.id.nflag.ok": "符合：无警告（{i} 条信息）", "wh.id.nflag.na": "此标准的内容无法从 3D 模型中读取：需在模型之外检查", "wh.id.shown": "显示 {s} 项", "wh.id.q.tip": "在每一项的代码、名称、3D 对象、规则和说明中搜索，也在组和领域的标题（“位置”“电气”等）中搜索：匹配标题时显示整个组。不区分大小写和重音。", "wh.id.conf.fw": "警告（{n}）", "wh.id.conf.fi": "信息（{n}）", "wh.id.conf.fnone": "此筛选下没有偏差。",
      "wh.id.hideold.n": "{n} 个已存在或已验证的项", "wh.id.hideold.none": "没有已存在或已验证的项：全部为新项。" } };
  for (const [lang, keys] of Object.entries(TXT_CONF)) Object.assign(TXT[lang] || (TXT[lang] = {}), keys);
  if (typeof I18N !== "undefined") {
    for (const [lang, [d, sub, k]] of Object.entries({"fr": ["Électromécanique", "appareils électromécaniques : leur classification est enregistrée", "Appareils électromécaniques"], "en": ["Electromechanical", "electromechanical devices: their classification is recorded", "Electromechanical devices"], "de": ["Elektromechanik", "elektromechanische Geräte: ihre Klassifizierung wird gespeichert", "Elektromechanische Geräte"], "es": ["Electromecánica", "aparatos electromecánicos: se registra su clasificación", "Aparatos electromecánicos"], "it": ["Elettromeccanica", "apparecchi elettromeccanici: la loro classificazione viene registrata", "Apparecchi elettromeccanici"], "ja": ["電気機械", "電気機械機器：分類を記録します", "電気機械機器"], "zh": ["机电", "机电设备：记录其分类", "机电设备"]})) if (TXT[lang]) Object.assign(TXT[lang], { "wh.id.dom.electromech": d, "wh.id.dom.electromech.sub": sub, "wh.id.k.electromech": k });
    for (const [lang, keys] of Object.entries(TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys);
  }

  // ---- icons (stroke = currentColor, like the catalog) ----------------------------------------
  const ICONS = {
    plant: '<path d="M3 21V10l5 3V10l5 3V7l8 4v10z"/><path d="M3 21h18M7 17h2M12 17h2M17 17h2"/>',
    location: '<path d="M12 21s-6.5-6.2-6.5-11a6.5 6.5 0 0 1 13 0c0 4.8-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    tree: '<path d="M12 3v5M12 8H6v4M12 8h6v4M6 12v3M18 12v3"/><rect x="9" y="1.5" width="6" height="4" rx="1"/><rect x="3" y="15" width="6" height="4" rx="1"/><rect x="15" y="15" width="6" height="4" rx="1"/>',
    all: '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
    used: '<path d="M4 20h16"/><rect x="4" y="4" width="16" height="12" rx="1.5"/><path d="M8 12h3l1.5-3 1.5 3h2"/>',
    unused: '<rect x="4" y="4" width="16" height="16" rx="2" stroke-dasharray="3 2"/>',
    cube: '<path d="M12 2.5 3.5 7v10L12 21.5 20.5 17V7z"/><path d="M3.5 7 12 11.5 20.5 7M12 11.5v10"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    edit: '<path d="M4 20l4.5-1L19 8.5 15.5 5 5 15.5z"/>',
    trash: '<path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v6M14 11v6"/>',
    ref: '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3z"/><path d="M5 17a3 3 0 0 1 3-3h11M9 8h6"/>',
    proj: '<path d="M4 20l4.5-1L19 8.5 15.5 5 5 15.5z"/><path d="M13.5 7 17 10.5"/>',
    scan: '<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/><path d="M12 7.5 8 9.7v4.6l4 2.2 4-2.2V9.7z"/>',
  };
  const lang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  const isFr = () => lang() === "fr";
  const icon = (k, cls) => `<svg class="${cls || "cat-ico"}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k] || ICONS.all}</svg>`;
  const AI_BRAND = '<em class="wh-etap">etap</em> AI assistant';

  // ---- the view: the same structure as #catalog-view -------------------------------------------
  view.innerHTML = `
  <nav class="cat-side dock-panel cat-dock wh-dock" aria-label="EtapX Model">
    <header class="dock-head">
      <span class="dock-grip" aria-hidden="true">⋮⋮</span>
      <span class="dock-title" id="wh-dock-title"></span>
      <button class="dock-btn" data-act="collapse"><svg viewBox="0 0 16 16"><path d="M4 6l4 4 4-4"/></svg></button>
      <button class="dock-btn" data-act="float"><svg viewBox="0 0 16 16"><rect x="5" y="2.5" width="8.5" height="7" rx="1"/><path d="M3 6v6.5a1 1 0 0 0 1 1h6.5"/></svg></button>
    </header>
    <div class="dock-body cat-dock-body">
      <div class="cat-project"><label><span id="wh-project-lbl"></span><select id="wh-project"></select></label>
        <p class="wh-env" id="wh-env" hidden></p>
        <button type="button" class="primary cat-new wh-id-btn wh-interp" id="wh-identify">${icon("scan", "")}<span id="wh-identify-lbl"></span></button>
        <button type="button" class="wh-reset" id="wh-reset" hidden>↺ <span id="wh-reset-lbl"></span></button>
        <button type="button" class="wh-reset" id="wh-reset-all" hidden>↺ <span id="wh-reset-all-lbl"></span></button>
        <button type="button" class="wh-reset" id="wh-update" hidden>⟳ <span id="wh-update-lbl"></span></button>
        <button type="button" class="wh-reset" id="wh-report" hidden>📄 <span id="wh-report-lbl"></span></button></div>
      <div class="cat-tabs" id="wh-views" role="tablist">
        <button type="button" class="cat-tab" data-wh-view="plants" role="tab"></button>
        <button type="button" class="cat-tab" data-wh-view="locs" role="tab"></button>
        <button type="button" class="cat-tab" data-wh-view="tree" role="tab"></button>
      </div>
      <div class="wh-search-box"><input type="search" id="wh-search" class="palette-search" autocomplete="off" spellcheck="false">
        <button type="button" class="wh-search-clear" id="wh-search-clear" hidden>×</button></div>
      <ul id="wh-categories" class="cat-categories"></ul>
    </div>
  </nav>
  <div class="col-splitter cat-split" data-split="side" role="separator" aria-orientation="vertical"></div>
  <div class="cat-main">
    <header class="cat-head cat-head-row">
      <div><h2 id="wh-title"></h2><p class="cat-sub" id="wh-sub"></p></div>
      <div class="wh-head-btns">
        <button type="button" class="wh-ai-btn" id="wh-ai-toggle" aria-pressed="false"><span>${AI_BRAND}</span></button>
        <button type="button" class="primary cat-new" id="wh-new">${icon("plus", "")}<span id="wh-new-lbl"></span></button>
      </div>
    </header>
    <div id="wh-scene-bar" class="cat-msg info wh-scene-bar"></div>
    <div id="wh-msg"></div>
    <section id="wh-analysis" class="wh-id-modal wh-id-panel" hidden aria-labelledby="wh-id-ptitle"></section>
    <div id="wh-selbar" class="wh-selbar" hidden></div>
    <div id="wh-search-sum" class="wh-search-sum" hidden></div>
    <div id="wh-grid" class="cat-grid"></div>
    <div id="wh-tree" class="cat-pane"><div id="wh-tree-body" class="cat-tree-body"></div></div>
    <div id="wh-objs" class="cat-pane"></div>
  </div>
  <div class="col-splitter cat-split" data-split="detail" role="separator" aria-orientation="vertical"></div>
  <aside id="wh-right" class="wh-right" hidden>
    <div class="wh-rtabs" role="tablist">
      <button type="button" class="wh-rtab" data-rtab="ai" role="tab" id="wh-rtab-ai">${AI_BRAND}</button>
      <button type="button" class="wh-rtab" data-rtab="inspector" role="tab" id="wh-rtab-inspector"></button>
      <button type="button" class="cat-close" id="wh-right-close">×</button>
    </div>
    <div id="wh-detail" class="cat-detail wh-rpane"></div>
    <div class="wh-ai-slot wh-rpane" id="wh-ai-slot"></div>
  </aside>`;

  const TABS = ["plants", "locs", "tree"];  // the list of the objects of the model: a view of the tree (user request 2026-12-11)
  const TAB_KEY = "electra.warehouse.tab", AI_KEY = "electra.warehouse.ai";
  const wh = { projectId: null, projects: [], tab: "plants", cat: null, tree: null, locs: null,
    sel: null,          // {kind, plant, code} of the card shown in the detail panel
    msg: null,          // {kind: ok|err|info, text}: message above the cards
    detailMsg: null,    // message in the detail panel
    editOpen: false, busy: false, picked: new Set(),  // multi-selection: "kind|code" (both aspects)
    members: null, treeMode: "fn",  // tree: 3D objects of each function / location; hierarchy by function or location
    // the right panel: tabs "Inspecteur" (the selected function / location) and "etap AI assistant",
    // like the editor's right panel; rtab = the tab shown, rightOpen = the panel shown
    rtab: "inspector", rightOpen: false };
  try { const v = localStorage.getItem("electra.wh.treeMode"); if (v === "loc" || v === "list") wh.treeMode = v; } catch (e) { /* default: by function */ }
  try { const v = localStorage.getItem(TAB_KEY); if (TABS.includes(v)) wh.tab = v; else if (v === "objs") { wh.tab = "tree"; wh.treeMode = "list"; } } catch (e) { /* default */ }
  // what the centre shows: the tree's list mode is the list of the objects of the model ("objs")
  const curView = () => (wh.tab === "tree" && wh.treeMode === "list" ? "objs" : wh.tab);
  try { const v = localStorage.getItem(AI_KEY); if (v === "1") { wh.rtab = "ai"; wh.rightOpen = true; } } catch (e) { /* closed */ }

  // ---- resizable columns (same as the catalog): side panel, right panel (inspector / assistant) -------------------------
  const SPLIT_KEY = "electra.warehouse.cols";
  const SPLITS = {
    side: { prop: "--wh-side-w", def: 260, min: 190, max: 520, col: () => view.querySelector(".wh-dock"), dir: () => (view.classList.contains("dock-right") ? -1 : 1) },
    detail: { prop: "--wh-right-w", def: 380, min: 290, max: 760, col: () => $("wh-right"), dir: -1 },
  };
  let colWidths = {};
  try { colWidths = JSON.parse(localStorage.getItem(SPLIT_KEY) || "{}") || {}; } catch (e) { colWidths = {}; }
  const applyCol = (id, w) => (w == null ? view.style.removeProperty(SPLITS[id].prop) : view.style.setProperty(SPLITS[id].prop, w + "px"));
  const saveCols = () => { try { localStorage.setItem(SPLIT_KEY, JSON.stringify(colWidths)); } catch (e) { /* this session only */ } };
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
        const dir = typeof s.dir === "function" ? s.dir() : s.dir;
        colWidths[id] = Math.round(Math.max(s.min, Math.min(s.max, view.clientWidth - 320, startW + dir * (ev.clientX - startX))));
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

  // ---- the dockable panel (same behaviour as the functions panel of the catalog) ----------------
  const DOCK_KEY = "electra.warehouse.dock";
  const panel = view.querySelector(".wh-dock");
  const DOCK_DEF = () => ({ mode: "left", collapsed: false, side: "left", x: null, y: null, w: 280, h: 480 });
  let dock = DOCK_DEF();
  try { const sv = JSON.parse(localStorage.getItem(DOCK_KEY) || "null"); if (sv && typeof sv === "object") dock = Object.assign(dock, sv); } catch (e) { /* default */ }
  if (!["left", "right", "float"].includes(dock.mode)) dock.mode = "left";
  if (!["left", "right"].includes(dock.side)) dock.side = "left";
  const saveDock = () => { try { localStorage.setItem(DOCK_KEY, JSON.stringify(dock)); } catch (e) { /* this session only */ } };
  function clampFloat() {
    const vw = window.innerWidth, vh = window.innerHeight, r = view.getBoundingClientRect();
    dock.w = Math.min(Math.max(dock.w || 280, 200), Math.max(200, vw - 20));
    dock.h = Math.min(Math.max(dock.h || 480, 120), Math.max(120, vh - 20));
    if (dock.x == null) dock.x = Math.round(r.left + 24);
    if (dock.y == null) dock.y = Math.round(r.top + 24);
    dock.x = Math.min(Math.max(dock.x, 0), vw - 80);
    dock.y = Math.min(Math.max(dock.y, 0), vh - 40);
  }
  function applyDock() {
    view.classList.toggle("dock-right", dock.mode === "right");
    view.classList.toggle("dock-float", dock.mode === "float");
    panel.classList.toggle("floating", dock.mode === "float");
    panel.classList.toggle("collapsed", !!dock.collapsed);
    panel.dataset.mode = dock.mode;
    if (dock.mode === "float") {
      clampFloat();
      Object.assign(panel.style, { left: dock.x + "px", top: dock.y + "px", width: dock.w + "px", height: dock.collapsed ? "" : dock.h + "px" });
    } else ["left", "top", "width", "height"].forEach((k) => panel.style.removeProperty(k));
  }
  function toggleFloat() {
    if (dock.mode === "float") dock.mode = dock.side; else { dock.side = dock.mode; dock.mode = "float"; }
    applyDock(); saveDock();
  }
  (function wireDock() {
    const head = panel.querySelector(".dock-head");
    panel.querySelector('[data-act="collapse"]').addEventListener("click", () => { dock.collapsed = !dock.collapsed; applyDock(); saveDock(); });
    panel.querySelector('[data-act="float"]').addEventListener("click", toggleFloat);
    head.addEventListener("dblclick", (e) => { if (!e.target.closest(".dock-btn")) toggleFloat(); });
    const EDGE = 48;
    const dropSide = (x) => { const r = view.getBoundingClientRect(); return x < r.left + EDGE ? "left" : x > r.right - EDGE ? "right" : null; };
    head.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest(".dock-btn")) return;
      const start = { x: e.clientX, y: e.clientY }, r0 = panel.getBoundingClientRect();
      let moving = false;
      head.setPointerCapture(e.pointerId);
      const move = (ev) => {
        if (!moving) {
          if (Math.abs(ev.clientX - start.x) + Math.abs(ev.clientY - start.y) < 5) return;
          moving = true;
          if (dock.mode !== "float") { dock.side = dock.mode; dock.mode = "float"; dock.x = r0.left; dock.y = r0.top; dock.w = Math.max(220, r0.width); dock.h = Math.min(r0.height, 560); }
          applyDock(); panel.classList.add("dragging");
        }
        dock.x = Math.round(r0.left + ev.clientX - start.x); dock.y = Math.round(r0.top + ev.clientY - start.y);
        clampFloat();
        panel.style.left = dock.x + "px"; panel.style.top = dock.y + "px";
        const ds = dropSide(ev.clientX);
        view.classList.toggle("drop-left", ds === "left"); view.classList.toggle("drop-right", ds === "right");
      };
      const up = (ev) => {
        head.removeEventListener("pointermove", move); head.removeEventListener("pointerup", up); head.removeEventListener("pointercancel", up);
        view.classList.remove("drop-left", "drop-right"); panel.classList.remove("dragging");
        if (!moving) return;
        const ds = ev.type === "pointerup" ? dropSide(ev.clientX) : null;
        if (ds) { dock.mode = ds; dock.side = ds; }
        applyDock(); saveDock();
      };
      head.addEventListener("pointermove", move); head.addEventListener("pointerup", up); head.addEventListener("pointercancel", up);
    });
    if (typeof ResizeObserver === "function") {
      let tmr = null;
      new ResizeObserver(() => {
        if (dock.mode !== "float" || dock.collapsed || panel.classList.contains("dragging") || view.hidden) return;
        const r = panel.getBoundingClientRect();
        if (!r.width || !r.height) return;
        dock.w = Math.round(r.width); dock.h = Math.round(r.height);
        clearTimeout(tmr); tmr = setTimeout(saveDock, 200);
      }).observe(panel);
    }
    window.addEventListener("resize", () => { if (dock.mode === "float") applyDock(); });
    applyDock();
  })();

  // ---- project explorer: the same as EtapX 3DInsight's ------------------------------------------
  const projOf = (id) => wh.projects.find((p) => p.id === id) || null;
  const isDesignProject = (id) => { const p = projOf(id); return !!p && p.type !== "manage"; };
  function projTree(cur) {
    const list = wh.projects, byId = new Map(list.map((p) => [p.id, p])), kids = new Map();
    for (const p of list) {
      const par = p.parent_id && p.parent_id !== p.id && byId.has(p.parent_id) ? p.parent_id : "";
      if (!kids.has(par)) kids.set(par, []);
      kids.get(par).push(p);
    }
    const out = [], seen = new Set();
    const walk = (p, depth) => {
      if (seen.has(p.id)) return;
      seen.add(p.id);
      const manage = p.type === "manage", pad = "    ".repeat(depth) + (depth ? "└ " : "");
      out.push(`<option value="${h(p.id)}"${p.id === cur ? " selected" : ""} class="${manage ? "wh-opt-manage" : "wh-opt-design"}">${pad}${manage ? "○" : "▣"} ${h(p.title || p.id)}${
        manage ? ` — ${h(tr("in.grp.manage.tag"))}` : ""}</option>`);
      for (const c of kids.get(p.id) || []) walk(c, depth + 1);
    };
    for (const p of kids.get("") || []) walk(p, 0);
    for (const p of list) walk(p, 0);
    return `<optgroup label="${h(tr("in.grp.tree"))}">${out.join("")}</optgroup>`;
  }
  // the environment of the project (EtapX Admin; its own or that of a parent project): its rules apply
  let envReq = 0;
  async function renderEnv() {
    const el = $("wh-env"), pid = wh.projectId, n = ++envReq;
    if (!el) return;
    if (!pid) { el.hidden = true; return; }
    const r = await getJSON(`/admin/projects/${encodeURIComponent(pid)}`).catch(() => null);
    if (n !== envReq) return;
    const e = r && (r.effective !== undefined ? r.effective : (r.placement || {}).effective);
    if (!r || e === undefined) { el.hidden = true; return; }
    el.title = tr("wh.env.tip");
    el.innerHTML = `<span>${h(tr("wh.env"))}</span> ` + (e ? `<b>${h(e.code)}</b> ${h(e.name && e.name !== e.code ? "— " + e.name : "")}${e.inherited ? ` <em>(${h(tr("wh.env.inh"))})</em>` : ""}`
      : `<em>${h(tr("wh.env.none"))}</em>`);
    el.hidden = false;
  }
  function renderProjects() {
    renderEnv();
    $("wh-project-lbl").textContent = tr("wh.project");
    const sel = $("wh-project");
    sel.innerHTML = wh.projects.length ? projTree(wh.projectId) : `<option value="">${h(tr("wh.noproject"))}</option>`;
    sel.disabled = !wh.projects.length;
    sel.title = wh.projectId && !isDesignProject(wh.projectId) ? tr("in.grp.manage.one") : "";
  }
  async function loadProjects() {
    const r = await getJSON("/projects?include_manage=1");
    wh.projects = (r && r.projects) || [];
    if (!wh.projectId || !projOf(wh.projectId)) {
      const first = wh.projects.find((p) => p.type !== "manage") || wh.projects[0];
      wh.projectId = first ? first.id : null;
    }
    renderProjects();
  }

  // ---- data ------------------------------------------------------------------------------------
  async function loadTree() {
    if (!wh.projectId) { wh.tree = null; return; }
    // the tree is a view of the model (user request 2026-12-11): the schematic's devices and the 3D objects, one read
    await loadMembers();
  }
  // the objects of the model of each function / location (project + sub-projects), for the tree
  async function loadMembers(refresh) {
    const pid = wh.projectId;
    if (!pid) { wh.members = null; return; }
    let r;
    try { r = await getJSON(`/warehouse/projects/${encodeURIComponent(pid)}/members${refresh ? "?refresh=1" : ""}`); } catch (e) { r = null; }
    if (pid !== wh.projectId) return;
    wh.members = r && r.ok ? { members: r.members, truncated: r.truncated, kinds: r.kinds || {}, parents: r.parents || {} } : { members: { plant: {}, location: {} }, truncated: false };
    // the schematic's devices of the model, each plant node with its project (null: this one)
    const projFor = (id) => (id === pid ? null : (subProjects().find((sp) => sp.id === id) || { id, title: "" }));
    wh.tree = ((r && r.ok && r.plants) || []).map((p) => ({ plant: p.plant, locations: p.locations, _project: projFor(p.project_id) }));
    if (refresh) wh.objs = null;  // the list of the objects of the model read again
    if (wh.tab === "tree") renderTree();  // shown as soon as read; the statuses of the objects are painted after
    loadObjStates().then(() => { if (wh.tab === "tree" && pid === wh.projectId) renderTree(); });
  }
  // ---- status of the business objects of the Digital twin (equipment, terminal strips, wires, rails, accessories…),
  // when their kind follows a lifecycle (user request 2026-11-13); ref object:<3D model>/<kind>/<name>
  const OBJ_KINDS = ["equipment", "terminal_strip", "terminal", "cable", "wire", "connector", "rail", "mounting_plate", "duct", "accessory", "electromech"];
  const objRefOf = (m) => (m && m.model_id && OBJ_KINDS.includes(m.kind) ? `object:${m.model_id}/${m.kind}/${m.name}` : null);
  // one lifecycle type "business_object" for all of them (another session, 2026-11-13); the former per-kind types still read
  const objAssigned = (m) => { const L = window.electraLifecycle; return !!(L && m && OBJ_KINDS.includes(m.kind) && (L.assigned("business_object") || L.assigned(m.kind))); };
  async function loadObjStates() {
    const L = window.electraLifecycle;
    wh.objSt = {};
    if (!L || !wh.members || !wh.members.members) return;
    try { await L.overview(); } catch (e) { return; }
    if (!L.assigned("business_object") && !OBJ_KINDS.some((k) => L.assigned(k))) return;
    const mm = wh.members.members, refs = new Set();
    const take = (lst) => { for (const m of lst || []) if (objAssigned(m)) refs.add(objRefOf(m)); };
    for (const k of ["plant", "location"]) for (const lst of Object.values(mm[k] || {})) take(lst);
    take(mm.none);
    if (refs.size) wh.objSt = await L.states([...refs].slice(0, 2000));
  }
  function objStatusHtml(m) {
    if (!objAssigned(m)) return "";
    const st = (wh.objSt || {})[objRefOf(m)] || (wh.lcInit || {})[m.kind] || (wh.lcInit || {}).business_object;
    return `<span class="wh-lc fl-objlc" role="button" tabindex="0" data-olc="${h(objRefOf(m))}" title="${h(tr("wh.lc.tip"))}">${st
      ? window.electraLifecycle.chip(st) : `<span class="wh-lc-init">${h(tr("wh.lc.initial"))}</span>`}<span aria-hidden="true">▾</span></span>`;
  }
  async function objStatusChanged() {
    await loadObjStates();
    if (wh.tab === "tree") renderTree();
  }
  let locsSeq = 0;
  // the open impact reports of the model (lot 2): a banner, then a window to decide each gap
  async function loadImpacts() {
    const pid = wh.projectId;
    let r = null;
    try { r = pid ? await getJSON(`/model/projects/${encodeURIComponent(pid)}/impacts`) : null; } catch (e) { r = null; }
    if (pid === wh.projectId) wh.impacts = r && r.ok ? r.impacts : [];
  }
  async function loadLocs() {
    wh.objs = null;  // the objects of the model are read again when their tab is shown
    if (!wh.projectId) { wh.locs = null; wh.locsError = null; return; }
    const seq = ++locsSeq, pid = wh.projectId;
    let r;
    try { r = await getJSON(`/warehouse/projects/${encodeURIComponent(pid)}/locations`); } catch (e) { r = { ok: false, errors: [{ message: String((e && e.message) || e) }] }; }
    if (seq !== locsSeq || pid !== wh.projectId) return;  // another project was chosen meanwhile
    wh.locsError = r && r.ok ? null : errText(r);
    wh.locs = r && r.ok ? r : { plants: [], locations: [], scene: null, scene_objects: [], sub_projects: [],
      totals: { plants: 0, locations: 0, devices: 0 } };
    await Promise.all([loadStates(), loadImpacts()]);
  }
  // ---- status (lifecycle state) of the functions / locations (user request 2026-11-13: "change the status of a
  // function and a location"); a location's objects are attached to it only once it is at least "in progress"
  const LCT = { plant: "function", location: "location" };
  const lcRefOf = (n) => (n && n.id ? `${LCT[n.kind]}:${n.id}` : null);
  async function loadStates() {
    const L = window.electraLifecycle;
    wh.lcSt = {};
    if (!L || !wh.locs) return;
    let ov;
    try { ov = await L.overview(); } catch (e) { return; }
    // the initial state of each type's lifecycle: the status of an object with no state written yet
    wh.lcInit = {};
    for (const [type, id] of Object.entries(ov.assignments || {})) {
      const lc = (ov.lifecycles || []).find((x) => x.id === id);
      const s0 = lc && (lc.states.find((x) => x.initial) || lc.states[0]);
      if (s0) wh.lcInit[type] = Object.assign({ lifecycle: lc.name, lifecycle_names: lc.names }, s0);
    }
    const refs = [...(wh.locs.plants || []), ...(wh.locs.locations || [])].map(lcRefOf).filter(Boolean);
    if (refs.length && (L.assigned("function") || L.assigned("location"))) wh.lcSt = await L.states(refs);
  }
  // the status chip of a function / location: a button opening Promote / Demote ("No status" when its type follows
  // no lifecycle; the initial state for a record not written yet)
  function statusHtml(n, cls) {
    const L = window.electraLifecycle;
    if (!L || !n) return "";
    const tip = h(tr("wh.lc.tip"));
    if (!L.assigned(LCT[n.kind])) {
      return `<span class="wh-lc none${cls ? " " + cls : ""}" role="button" tabindex="0" data-lc="${n.kind}|${h(n.code)}" title="${tip}">${h(tr("wh.lc.none"))}<span aria-hidden="true">▾</span></span>`;
    }
    const st = (wh.lcSt || {})[lcRefOf(n)];
    return `<span class="wh-lc${cls ? " " + cls : ""}" role="button" tabindex="0" data-lc="${n.kind}|${h(n.code)}" title="${tip}">${st || (wh.lcInit || {})[LCT[n.kind]] ? L.chip(st || wh.lcInit[LCT[n.kind]]) : `<span class="wh-lc-init">${h(tr("wh.lc.initial"))}</span>`}<span aria-hidden="true">▾</span></span>`;
  }
  const nodeOfLc = (v) => { const i = v.indexOf("|"); return findNode({ kind: v.slice(0, i), code: v.slice(i + 1) }); };
  async function openStatus(n, anchor) {
    const L = window.electraLifecycle;
    if (!L || !n) return;
    await L.overview();
    if (!L.assigned(LCT[n.kind])) {  // no lifecycle for this type: say so, and open the assignments
      modal(tr("wh.lc.none.title"), `<p class="cat-sub">${h(tr(n.kind === "plant" ? "wh.lc.none.fn" : "wh.lc.none.loc"))}</p>`,
        async () => { L.openEditor({ tab: "asg" }); return null; }, tr("wh.lc.none.go"));
      return;
    }
    let ref = lcRefOf(n);
    if (!ref) {  // a function / location of the schematic or of the 3D scene, not written yet: write it first
      const r = await call("update", { kind: n.kind, code: n.code, changes: {}, _pid: pidOf(n) });
      if (!r || !r.ok || !r.node) { wh.msg = { kind: "err", text: errText(r) }; render(); return; }
      ref = `${LCT[n.kind]}:${r.node.id}`;
      n.id = r.node.id;
    }
    await L.menu(anchor, ref, () => statusChanged());
  }
  document.addEventListener("electra:lifecycle", (e) => {  // lifecycles edited / assigned elsewhere: statuses and attachments again
    if ((e.detail && e.detail.ref) || !wh.projectId || !wh.locs) return;
    statusChanged();
  });
  async function statusChanged() {
    wh.members = null;
    await loadLocs();
    render();
    await loadMembers();
    render();
  }
  function wireStatus(root) {
    root.querySelectorAll("[data-lc]").forEach((b) => {
      const go = (e) => { e.preventDefault(); e.stopPropagation(); openStatus(nodeOfLc(b.dataset.lc), b); };
      b.onclick = go;
      b.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") go(e); };
    });
  }
  // the lists first (shown at once), then the tree (one request per schematic project)
  const reloadAll = async () => { await loadLocs(); render(); await loadTree(); };
  const subProjects = () => (wh.locs && wh.locs.sub_projects) || [];
  const isOwn = (n) => !n || n.own !== false;  // false only for an entry of a sub-project only
  // the project a record is written in: the current one, or the sub-project that holds it
  const pidOf = (n) => (isOwn(n) ? wh.projectId : n.project_id);
  const subNote = (n) => (isOwn(n) ? "" : `<div class="cat-msg warn wh-sub-write">${h(tr("wh.sub.write", { p: n.project_title }))}</div>`);
  const totalDev = (n) => (n.total_devices != null ? n.total_devices : n.devices);
  async function openProject(id) {  // a sub-project, in the warehouse
    const sel = $("wh-project");
    if (!id || !sel) return;
    if (![...sel.options].some((o) => o.value === id)) { wh.projectId = id; await enter(id); return; }
    sel.value = id;
    await switchProject(id);
  }
  // what each project of the view holds: why the lists are empty, and what to do about it
  function projectsSummaryHtml() {
    const rows = [wh.locs && wh.locs.project_summary].concat(subProjects()).filter(Boolean);
    if (!rows.length) return "";
    const ownScene = (r) => r.scene && r.scene.owner_project_id === r.id;
    const uncoded = rows.reduce((a, r) => a + ((r.unassigned && r.unassigned.plant_devices) || 0), 0);
    const devs = rows.reduce((a, r) => a + (r.devices || 0), 0);
    const note = devs && uncoded === devs && !plants().length && !locations().length ? tr("wh.diag.uncoded", { d: devs })
      : uncoded ? tr("wh.diag.uncoded.some", { d: uncoded }) : "";
    const stats = (r) => [r.devices ? tr("wh.e.dev", { n: r.devices }) : "", r.plants ? tr("wh.e.fns", { n: r.plants }) : "",
      r.locations ? tr("wh.e.locs", { n: r.locations }) : ""].filter(Boolean);
    // one row per project: name, its 3D scene, what it holds (only what is there), its actions
    return `${note ? `<p class="wh-diag-note">${h(note)}</p>` : ""}
      <section class="wh-plist" id="wh-diag" aria-labelledby="wh-plist-title"><h4 id="wh-plist-title">${h(tr("wh.diag.title"))} <em>${rows.length}</em></h4>
      <ul>${rows.map((r) => { const st = stats(r); return `<li class="wh-prow" data-pid="${h(r.id)}" style="--d:${r.depth || 0}">
        <div class="wh-prow-name"><strong title="${h(r.title)}">${h(r.title)}</strong>${r.depth ? "" : ` <span class="cat-badge none">${h(tr("wh.e.this"))}</span>`}</div>
        <div class="wh-prow-scene${ownScene(r) ? "" : " none"}"${ownScene(r) ? ` title="${h(tr("wh.e.scene", { name: r.scene.model.name }))}"` : ""}>${icon("cube", "wh-prow-ico")}<span>${h(ownScene(r) ? r.scene.model.name : tr("wh.e.noscene"))}</span></div>
        <div class="wh-prow-stats${st.length ? "" : " none"}">${h(st.length ? st.join(" · ") : tr("wh.e.nothing"))}</div>
        <div class="wh-prow-acts">${r.depth ? `<button type="button" class="wh-ai-btn wh-id-btn wh-btn-sm" data-diag-open="${h(r.id)}">${h(tr("wh.diag.open"))}</button>` : ""}</div></li>`; }).join("")}</ul></section>`;
  }
  // nothing to show: say it in one sentence, offer the actions that fill the lists, then the projects included
  function emptyStateHtml() {
    const ps = (wh.locs && wh.locs.project_summary) || null, subs = subProjects(), n = subs.length;
    const name = (ps && ps.title) || (wh.projects.find((p) => p.id === wh.projectId) || {}).title || "";
    // the interpretation of the digital model is the button under the project and its environment (not repeated here)
    return `<div class="wh-empty2">
      <div class="wh-empty-head">${icon("unused", "wh-empty-ico")}<div>
        <h3>${h(tr("wh.e.title"))}</h3><p>${h(n ? tr("wh.e.subs", { name, n }) : tr("wh.e.own", { name }))}</p>
        <p class="hint">${h(tr("wh.e.why"))}</p></div></div>
      <div class="wh-empty-acts"><button type="button" class="wh-ai-btn wh-id-btn" data-empty-new>${icon("plus", "wh-prow-ico")}${h(tr(wh.tab === "locs" ? "wh.new.loc" : "wh.new.plant"))}</button></div>
      ${projectsSummaryHtml()}</div>`;
  }
  function wireSummary(box) {
    box.querySelectorAll("[data-empty-new]").forEach((b) => { b.onclick = openNewModal; });
    box.querySelectorAll("[data-empty-ai]").forEach((b) => { b.onclick = () => openAI(true); });
    box.querySelectorAll("[data-diag-open]").forEach((b) => { b.onclick = () => openProject(b.dataset.diagOpen); });
    box.querySelectorAll("[data-diag-identify]").forEach((b) => {
      b.onclick = async () => {
        if (b.dataset.diagIdentify !== wh.projectId) await openProject(b.dataset.diagIdentify);
        if (wh.tab === "tree") setTab("plants");
        openIdentify();
      };
    });
  }

  // functions (=, kind "plant": QElectroTech's field) and locations (+): two independent lists
  const plants = () => (wh.locs ? wh.locs.plants : []);
  const locations = () => (wh.locs ? wh.locs.locations || [] : []);
  const listOf = (kind) => (kind === "plant" ? plants() : locations());
  const crossOf = (n) => (n.kind === "plant" ? n.locations : n.plants) || [];
  const findNode = (s) => (s ? listOf(s.kind).find((x) => x.code === s.code) || null : null);
  const keyOf = (n) => ({ kind: n.kind, code: n.code });
  const sameKey = (a, b) => a && b && a.kind === b.kind && a.code === b.code;
  const kindOfTab = (tb) => (tb === "locs" ? "location" : "plant");
  const errText = (r) => (r && r.errors && r.errors[0] ? r.errors[0].message : "error");
  const scene = () => (wh.locs && wh.locs.scene) || null;

  // ---- the 3D scene: the project's own (EtapX 3DInsight) ---------------------------------------
  async function openScene(node) {
    const sc = scene();
    const mid = (node && node.object && node.object.model_id) || (sc && sc.model.id);  // a sub-project's own scene
    if (!mid) return;
    const obj = node && node.object ? node.object.index : null;
    if (window.electraInsight && window.electraInsight.show) window.electraInsight.show(mid, obj);
    if (window.electraSetModule) await window.electraSetModule("insight");
  }
  function renderSceneBar() {
    const bar = $("wh-scene-bar"), sc = scene();
    bar.hidden = !wh.projectId || !wh.locs;
    if (bar.hidden) return;
    const subScenes = subProjects().filter((sp) => sp.scene && sp.scene.owner_project_id === sp.id);
    if (!sc && subScenes.length) {
      bar.innerHTML = `${icon("cube")}<span>${h(tr("wh.sub.scenes", { list: subScenes.map((sp) => `${sp.title} (${sp.scene.model.name})`).join(", ") }))}</span>`;
      return;
    }
    if (!sc) {
      bar.innerHTML = `${icon("cube")}<span>${h(tr("wh.scene.none"))}</span><button type="button" class="cat-link" id="wh-scene-goto">${h(tr("wh.scene.goto"))}</button>`;
      $("wh-scene-goto").onclick = async () => { if (window.electraSetModule) await window.electraSetModule("insight"); };
      return;
    }
    const owner = projOf(sc.owner_project_id);
    const txt = sc.inherited ? tr("wh.scene.inherited", { project: owner ? owner.title : sc.owner_project_id, name: sc.model.name })
      : tr("wh.scene.project", { name: sc.model.name });
    bar.innerHTML = `${icon("cube")}<span>${h(txt)}</span><button type="button" class="cat-link" id="wh-scene-open">${h(tr("wh.scene.open"))}</button>`;
    $("wh-scene-open").onclick = () => openScene(null);
  }

  // ---- side bar: tabs + categories --------------------------------------------------------------
  const q = () => ($("wh-search").value || "").trim().toLowerCase();
  // search: every word, accents and case ignored, in the code, label, description, 3D object, reference
  // function and the codes of the other aspect; works on both tabs at once (functions and locations)
  const fold = (v) => String(v == null ? "" : v).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const terms = () => fold($("wh-search").value).split(/\s+/).filter(Boolean);
  const hay = (n) => fold([n.code, n.label, n.description, n.object && n.object.name, n.scene_node,
    n.reference && n.reference.name, n.reference && n.reference.name_en, n.reference_id, ...crossOf(n).map((x) => x.code),
    ...((n.projects || []).filter((p) => !p.own).map((p) => p.title))].join(" "));
  const hit = (n) => { const ts = terms(); if (!ts.length) return true; const s = hay(n); return ts.every((t) => s.includes(t)); };
  function markHtml(text) {  // the searched words highlighted (accent-insensitive)
    const ts = terms(), str = String(text == null ? "" : text);
    if (!ts.length || !str) return h(str);
    const chars = [...str], map = [];
    let folded = "";
    chars.forEach((c, i) => { const f = fold(c); for (let k = 0; k < f.length; k++) map.push(i); folded += f; });
    const on = new Array(chars.length).fill(false);
    for (const t of ts) {
      let at = folded.indexOf(t);
      while (at >= 0) { for (let k = at; k < at + t.length; k++) on[map[k]] = true; at = folded.indexOf(t, at + t.length); }
    }
    let out = "", open = false;
    chars.forEach((c, i) => {
      if (on[i] && !open) { out += "<mark>"; open = true; }
      if (!on[i] && open) { out += "</mark>"; open = false; }
      out += h(c);
    });
    return out + (open ? "</mark>" : "");
  }
  const inCat = (n) => {
    const c = wh.cat;
    if (!c) return true;
    if (c === "used") return n.devices || n.folios;
    if (c === "unused") return !n.devices && !n.folios;
    if (c === "in3d") return !!n.object;
    if (c === "ref") return n.origin === "reference";
    if (c === "proj") return n.origin === "project";
    if (c.startsWith("x:")) return crossOf(n).some((x) => x.code === c.slice(2));
    if (c === "p:own") return isOwn(n);
    if (c.startsWith("p:")) return (n.projects || []).some((p) => p.id === c.slice(2));
    return true;
  };
  function catsOf(tab) {
    if (tab === "tree" && wh.treeMode === "list") tab = "objs";
    if (tab === "objs") {  // the kinds of the objects of the model
      const by = {};
      for (const o of modelObjs()) by[o.kind] = (by[o.kind] || 0) + 1;
      return [["", tr("wh.cat.allobjs"), "all", modelObjs().length], null,
        ...Object.keys(by).sort((a, b) => objKindName(a).localeCompare(objKindName(b))).map((k) => ["k:" + k, objKindName(k), "cube", by[k]])];
    }
    if (tab === "tree") {
      if (wh.treeMode === "loc") {
        const rows = [["", tr("wh.cat.alllocs"), "all", locations().length], null];
        for (const l of locations()) rows.push(["y:" + l.code, l.code + (l.label ? ` · ${l.label}` : ""), "location", l.devices]);
        return rows;
      }
      const rows = [["", tr("wh.cat.allplants"), "all", plants().length], null];
      for (const p of plants()) rows.push(["x:" + p.code, p.code + (p.label ? ` · ${p.label}` : ""), "plant", p.devices]);
      return rows;
    }
    const kind = kindOfTab(tab), other = kind === "plant" ? "location" : "plant";
    const ns = listOf(kind).filter(hit);
    const rows = [["", tr(kind === "plant" ? "wh.cat.allplants" : "wh.cat.alllocs"), "all", ns.length], null,
      ["used", tr("wh.cat.used"), "used", ns.filter((n) => n.devices || n.folios).length],
      ["unused", tr("wh.cat.unused"), "unused", ns.filter((n) => !n.devices && !n.folios).length],
      ["in3d", tr("wh.cat.in3d"), "cube", ns.filter((n) => n.object).length]];
    if (kind === "plant") {
      rows.push(["ref", tr("wh.cat.ref"), "ref", ns.filter((n) => n.origin === "reference").length],
        ["proj", tr("wh.cat.proj"), "proj", ns.filter((n) => n.origin === "project").length]);
    }
    if (subProjects().length) {  // where they are defined: this project, each sub-project
      rows.push(null, ["p:own", tr("wh.cat.thisproj"), "all", ns.filter(isOwn).length]);
      for (const sp of subProjects()) {
        rows.push(["p:" + sp.id, "\u2003".repeat(Math.max(0, (sp.depth || 1) - 1)) + tr("wh.cat.subproj", { p: sp.title }), "proj",
          ns.filter((n) => (n.projects || []).some((p) => p.id === sp.id)).length]);
      }
    }
    const others = listOf(other);
    if (others.length) {
      rows.push(null);
      for (const o of others) {
        rows.push(["x:" + o.code, tr(kind === "plant" ? "wh.cat.inloc" : "wh.cat.offn", { code: o.code }), other === "plant" ? "plant" : "location",
          ns.filter((n) => crossOf(n).some((x) => x.code === o.code)).length]);
      }
    }
    return rows;
  }
  function renderSide() {
    $("wh-dock-title").textContent = tr("wh.dock");
    panel.querySelector('[data-act="collapse"]').title = tr("dock.collapse");
    panel.querySelector('[data-act="float"]').title = tr("dock.float");
    view.querySelectorAll("[data-wh-view]").forEach((b) => {
      const tb = b.dataset.whView, on = tb === wh.tab;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.title = tr("wh.tip." + tb);
      const n = tb === "plants" ? plants().length : tb === "locs" ? locations().length : tb === "objs" ? modelObjs().length : treeCount();
      const found = tb !== "tree" && tb !== "objs" && terms().length ? listOf(kindOfTab(tb)).filter(hit).length : null;
      b.classList.toggle("wh-found", found !== null && found > 0);
      b.innerHTML = `${h(tr("wh.tab." + tb))}<em>${found === null ? n : `${found}/${n}`}</em>`;
    });
    $("wh-search").placeholder = tr(wh.tab === "tree" ? "wh.search.tree" : "wh.search.any");
    $("wh-search").title = wh.tab === "tree" ? "" : tr("wh.search.tip");
    $("wh-search-clear").hidden = !$("wh-search").value;
    $("wh-search-clear").title = tr("wh.search.clear");
    $("wh-search-clear").setAttribute("aria-label", tr("wh.search.clear"));
    const rows = catsOf(wh.tab);
    if (!rows.some((r) => r && r[0] === (wh.cat || ""))) wh.cat = null;
    const ul = $("wh-categories");
    ul.innerHTML = rows.map((r) => (r ? `<li><button type="button" class="cat-cat${(r[0] || null) === (wh.cat || null) ? " on" : ""}${r[3] ? "" : " zero"}" data-cat="${h(r[0])}">
        ${icon(r[2])}<span>${h(r[1])}</span><em>${r[3]}</em></button></li>` : '<li class="cat-sep" aria-hidden="true"></li>')).join("");
    ul.querySelectorAll("[data-cat]").forEach((b) => {
      b.onclick = () => { const id = b.dataset.cat || null; wh.cat = id && wh.cat !== id ? id : null; renderSide(); renderMain(); };
    });
  }
  function setTab(tb, keepCat) {
    closeIdentify();
    if (!TABS.includes(tb)) return;
    if (wh.tab !== tb) { wh.tab = tb; if (!keepCat) wh.cat = null; wh.msg = null; }
    try { localStorage.setItem(TAB_KEY, tb); } catch (e) { /* this session only */ }
    if (tb === "tree" || tb === "objs" || (wh.sel && wh.sel.kind !== kindOfTab(tb))) wh.sel = null;
    render();
  }

  // ---- centre: cards (functions / locations) or the functional tree -----------------------------
  // alphanumeric order ("+A2" before "+A10"), for the cards and the tiles of the tree (user request 2026-11-15)
  const NAT = new Intl.Collator(undefined, { numeric: true, sensitivity: "base" });
  const visibleCards = () => listOf(kindOfTab(wh.tab)).filter(hit).filter(inCat).sort((a, b) => NAT.compare(a.code || "", b.code || ""));
  function usageBadge(n) {
    const d = totalDev(n);
    return d ? `<span class="cat-badge ok">${h(tr("wh.uses", { d }))}</span>` : `<span class="cat-badge none">${h(tr("wh.unused"))}</span>`;
  }
  function projectBadge(n) {  // where it is defined, when the project has sub-projects
    const others = (n.projects || []).filter((p) => !p.own);
    if (!isOwn(n)) {
      const more = others.length > 1 ? ` +${others.length - 1}` : "";
      return `<span class="cat-badge wh-subp" title="${h(others.map((p) => p.title).join(", "))}">${h(tr("wh.sub.chip", { p: n.project_title }))}${more}</span>`;
    }
    return others.length ? `<span class="cat-badge wh-subp" title="${h(tr("wh.sub.more.tip", { list: others.map((p) => p.title).join(", ") }))}">${h(tr("wh.sub.more", { n: others.length }))}</span>` : "";
  }
  function originBadge(n) {
    if (n.origin === "reference") return `<span class="cat-badge wh-ref" title="${h(tr("wh.origin.ref.tip"))}">${icon("ref", "wh-3d-ico")}${h(tr("wh.origin.ref"))}</span>`;
    if (n.origin === "project") return `<span class="cat-badge wh-proj" title="${h(tr("wh.origin.proj.tip"))}">${icon("proj", "wh-3d-ico")}${h(tr("wh.origin.proj"))}</span>`;
    return "";
  }
  const chipTip = (n, x) => (x.planned ? tr("wh.planned.tip") : tr(n.kind === "plant" ? "wh.chip.loc" : "wh.chip.fn", { code: x.code, d: x.devices }));
  function badges(n, card) {
    const cross = crossOf(n), more = cross.length > 3 ? `<span class="cat-chip">+${cross.length - 3}</span>` : "";
    // a card no longer says "+N sub-project(s)" (user request 2026-11-16): the Inspector lists the projects
    return (card && isOwn(n) ? "" : projectBadge(n)) + originBadge(n) + usageBadge(n) + (n.declared || !isOwn(n) ? "" : `<span class="cat-badge mine" title="${h(tr("wh.undeclared.tip"))}">${h(tr("wh.undeclared"))}</span>`) +
      cross.slice(0, 3).map((x) => `<span class="cat-chip${x.planned ? " wh-planned" : ""}" title="${h(chipTip(n, x))}">${h(x.code)}</span>`).join("") + more +
      (n.object && !twinLinked(n) ? `<span class="cat-chip wh-3d" data-scene="1" title="${h(tr("wh.scene.badge", { name: n.object.name }))}">${icon("cube", "wh-3d-ico")}3D</span>` : "");
  }
  // the origin of the identification: schematic, 3D scene, created, AI assistant, other
  const SRC_ICO = { schematic: "plant", scene3d: "cube", manual: "edit", assistant: "scan", other: "unused" };
  // identified in the Digital twin and linked to its 3D object: the "Digital twin" chip opens it, no separate "3D" chip
  // (user 2026-11-13: "2 redundant menus, keep only Digital twin")
  const twinLinked = (n) => !!(n && n.object && (n.sources || []).includes("scene3d"));
  function srcHtml(n, cls) {
    const ss = n.sources && n.sources.length ? n.sources : ["other"];
    const open = (s) => (s === "scene3d" && twinLinked(n)
      ? ` data-scene="1" data-scene-kind="${h(n.kind)}" data-scene-code="${h(n.code)}" role="button" tabindex="0"` : "");
    return `<span class="wh-src${cls ? " " + cls : ""}" aria-label="${h(tr("wh.src.label"))}">${ss.map((s) =>
      `<span class="wh-src-chip ${h(s)}${open(s) ? " wh-src-open" : ""}" data-src="${h(s)}"${open(s)} title="${h(open(s) ? tr(`wh.src.${s}.tip`) + " — " + tr("wh.scene.badge", { name: n.object.name }) : tr(`wh.src.${s}.tip`))}">${icon(SRC_ICO[s] || "unused", "wh-src-ico")}${h(tr(`wh.src.${s}`))}</span>`).join("")}</span>`;
  }
  function cardHtml(n) {
    const sub = n.description || (n.devices || n.folios ? `${tr("wh.uses", { d: n.devices })} · ${tr("wh.folios", { f: n.folios })}` : "");
    const pk = wh.picked.has(pickKey(n)), own = isOwn(n);
    return `<button type="button" class="cat-card${sameKey(keyOf(n), wh.sel) ? " on" : ""}${pk ? " picked" : ""}${own ? "" : " wh-foreign"}" data-kind="${n.kind}" data-code="${h(n.code)}">
      <span class="wh-pick" role="checkbox" data-act="pick" aria-checked="${pk}" title="${h(tr("wh.sel.tip"))}" aria-label="${h(tr("wh.sel.tip"))}"></span>
      <span class="cat-card-top"><span class="cat-card-ico">${icon(n.kind === "plant" ? "plant" : "location", "cat-card-svg")}</span>
        <span class="cat-iec-tag"><span class="cat-iec-lbl">${h(tr(n.kind === "plant" ? "wh.k.plant" : "wh.k.loc"))}</span><span class="cat-iec wh-code">${markHtml(n.code)}</span></span></span>
      <span class="cat-card-body"><strong>${markHtml(n.label || n.code)}</strong><small>${markHtml(sub)}</small>${srcHtml(n)}</span>
      <span class="cat-card-meta">${statusHtml(n)}${badges(n, true)}</span>
      <span class="wh-card-acts"><span class="wh-card-act" role="button" data-act="edit" title="${h(tr("wh.act.edit"))}" aria-label="${h(tr("wh.act.edit"))}">${icon("edit", "wh-act-ico")}</span>
        <span class="wh-card-act danger" role="button" data-act="del" title="${h(tr("wh.act.del"))}" aria-label="${h(tr("wh.act.del"))}">${icon("trash", "wh-act-ico")}</span></span></button>`;
  }
  function renderGrid() {
    const grid = $("wh-grid");
    if (!wh.projectId) { grid.innerHTML = `<p class="hint">${h(tr("wh.needproject"))}</p>`; return; }
    if (!wh.locs) { $("wh-search-sum").hidden = true; grid.innerHTML = `<div class="cat-empty wh-loading"><span class="wh-spinner" aria-hidden="true"></span><p>${h(tr("wh.loading"))}</p></div>`; return; }
    if (wh.locsError) {
      $("wh-search-sum").hidden = true;
      grid.innerHTML = `<div class="cat-msg err wh-load-err" role="alert"><span>${h(tr("wh.err.load", { e: wh.locsError }))}</span>
        <button type="button" class="cat-link" id="wh-retry">${h(tr("wh.retry"))}</button></div>`;
      $("wh-retry").onclick = async () => { wh.locs = null; wh.locsError = null; render(); await reloadAll(); render(); };
      return;
    }
    if (!plants().length && !locations().length) {  // nothing at all: say so plainly
      $("wh-search-sum").hidden = true;
      const n = subProjects().length;
      grid.innerHTML = emptyStateHtml();
      wireSummary(grid);
      return;
    }
    const list = visibleCards(), kind = kindOfTab(wh.tab);
    const ts = terms(), other = wh.tab === "plants" ? "locs" : "plants";
    const otherHits = ts.length ? listOf(kindOfTab(other)).filter(hit).length : 0;
    const sum = $("wh-search-sum");
    sum.hidden = !ts.length;
    if (ts.length) {
      const qs = $("wh-search").value.trim();
      sum.innerHTML = `<span>${h(tr("wh.search.sum", { n: list.length, q: qs }))}</span>` + (otherHits
        ? `<button type="button" class="cat-link" data-goto-tab="${other}">${h(tr("wh.search.other", { n: otherHits, tab: tr("wh.tab." + other) }))} — ${h(tr("wh.search.show"))}</button>` : "");
      const b = sum.querySelector("[data-goto-tab]");
      if (b) b.onclick = () => setTab(b.dataset.gotoTab, true);
    }
    const emptyText = ts.length && !otherHits ? tr("wh.search.none", { q: $("wh-search").value.trim() })
      : tr(listOf(kind).length ? "wh.nomatch" : kind === "plant" ? "wh.empty.plants" : "wh.empty.locs");
    grid.innerHTML = list.length ? list.map(cardHtml).join("")
      : `<div class="cat-empty">${icon(kind === "plant" ? "plant" : "location", "cat-empty-ico")}<p>${h(emptyText)}</p></div>`;
    wireStatus(grid);
    grid.querySelectorAll(".cat-card").forEach((b) => {
      b.onclick = (e) => {
        const k = { kind: b.dataset.kind, code: b.dataset.code };
        if (e.target.closest("[data-lc]")) return;
        if (e.target.closest("[data-scene]")) { openScene(findNode(k)); return; }
        if ((e.target.closest('[data-act="pick"]') || e.ctrlKey || e.metaKey) && findNode(k)) { togglePick(k); return; }
        const act = e.target.closest("[data-act]");
        select(k);
        if (act && findNode(k)) { if (act.dataset.act === "edit") openEditModal(findNode(k)); else removeNode(findNode(k)); }
      };
    });
    renderSelBar();
  }
  // ---- multi-selection: delete several functions / locations at once -----------------------------
  const pickKey = (n) => `${n.kind}|${n.code}`;
  const pickedNodes = () => [...wh.picked].map((s) => { const i = s.indexOf("|"); return findNode({ kind: s.slice(0, i), code: s.slice(i + 1) }); }).filter(Boolean);
  function togglePick(k) {
    const key = pickKey(k);
    if (wh.picked.has(key)) wh.picked.delete(key); else wh.picked.add(key);
    renderGrid();
  }
  function renderSelBar() {
    const bar = $("wh-selbar");
    for (const s of [...wh.picked]) {  // drop what no longer exists (deleted, renamed, other project)
      const i = s.indexOf("|");
      if (!findNode({ kind: s.slice(0, i), code: s.slice(i + 1) })) wh.picked.delete(s);
    }
    const ns = pickedNodes();
    $("warehouse-view").classList.toggle("wh-picking", ns.length > 0);
    bar.hidden = !ns.length || wh.tab === "tree" || wh.tab === "objs";
    if (bar.hidden) { bar.innerHTML = ""; return; }
    const p = ns.filter((n) => n.kind === "plant").length;
    bar.innerHTML = `<strong>${h(tr("wh.sel.count", { n: ns.length }))}</strong><span class="wh-sel-detail">${h(tr("wh.sel.detail", { p, l: ns.length - p }))}</span>
      <button type="button" class="cat-link" id="wh-sel-all">${h(tr("wh.sel.all"))}</button>
      <button type="button" class="cat-link" id="wh-sel-none">${h(tr("wh.sel.none"))}</button>
      <button type="button" class="cat-danger" id="wh-sel-del">${icon("trash", "wh-act-ico")}<span>${h(tr("wh.sel.del"))}</span></button>`;
    $("wh-sel-all").onclick = () => { visibleCards().forEach((n) => wh.picked.add(pickKey(n))); renderGrid(); };
    $("wh-sel-none").onclick = () => { wh.picked.clear(); renderGrid(); };
    $("wh-sel-del").onclick = () => removePicked();
  }
  function removePicked() {
    const ns = pickedNodes();
    if (!ns.length) return;
    const used = ns.filter((n) => n.devices || n.folios), free = ns.length - used.length;
    const keys = new Set(ns.map(pickKey));
    const target = (kind) => {
      const mine = used.filter((n) => n.kind === kind);
      if (!mine.length) return "";
      const others = listOf(kind).filter((x) => !keys.has(pickKey(x)));
      return `<label>${h(tr(kind === "plant" ? "wh.sel.target.plant" : "wh.sel.target.loc"))}
        <select id="wh-sel-to-${kind}"><option value="">${h(tr("wh.sel.keep"))}</option>${others.map((x) =>
          `<option value="${h(x.code)}">${h(x.code)}${x.label ? ` — ${h(x.label)}` : ""}</option>`).join("")}</select></label>`;
    };
    const line = (n) => `<li><span class="wh-code">${h(n.code)}</span> ${h(n.label || "")}${isOwn(n) ? "" : ` <em class="wh-auto">(${h(n.project_title)})</em>`}${n.devices || n.folios
      ? ` <span class="cat-chip">${h(tr("wh.uses", { d: n.devices }))} · ${h(tr("wh.folios", { f: n.folios }))}</span>` : ""}</li>`;
    const subs = [...new Set(ns.filter((n) => !isOwn(n)).map((n) => n.project_title))];
    modal(tr("wh.sel.title", { n: ns.length }), `${subs.length ? `<div class="cat-msg warn wh-sub-write">${h(tr("wh.sub.write.many", { p: subs.join(", ") }))}</div>` : ""}
      <ul class="wh-sel-list">${ns.map(line).join("")}</ul>
      ${free ? `<p class="cat-sub">${h(tr("wh.sel.unused", { n: free }))}</p>` : ""}
      ${used.length ? `<p class="cat-sub">${h(tr("wh.sel.used", { n: used.length }))}</p>${target("plant")}${target("location")}
        <p class="hint">${h(tr("wh.sel.revisions"))}</p>` : ""}`,
    async (bd) => {
      const reassign = {};
      for (const kind of ["plant", "location"]) {
        const sel = bd.querySelector(`#wh-sel-to-${kind}`);
        if (sel && sel.value) reassign[kind] = sel.value;
      }
      // one call per project: the current one and each sub-project whose records are selected
      const byPid = new Map();
      for (const n of ns) { const p = pidOf(n); if (!byPid.has(p)) byPid.set(p, []); byPid.get(p).push(keyOf(n)); }
      const r = { ok: true, deleted: [], kept: [], changes: [] };
      for (const [p, items] of byPid) {
        const one = await call("delete_many", { items, reassign_to: reassign, keep_used: true, confirm: true, _pid: p });
        if (!one) return null;
        if (!one.ok) {
          if (r.deleted.length) await afterChange(null, tr("wh.sel.done", { d: r.deleted.length }), r.changes.length > 0);
          return errText(one);
        }
        r.deleted.push(...one.deleted); r.kept.push(...one.kept); r.changes.push(...one.changes);
      }
      wh.picked.clear();
      if (wh.sel && r.deleted.some((x) => sameKey(x, wh.sel))) wh.sel = null;
      await afterChange(null, tr("wh.sel.done", { d: r.deleted.length }) + (r.kept.length ? tr("wh.sel.kept", { k: r.kept.length }) : ""),
        r.changes.length > 0);
      return null;
    }, tr("wh.sel.confirm"), true);
  }

  // ---- the tree: functions / locations with the schematic's devices AND the objects identified in the 3D scenes
  // (twin, created, validated), by function (= → + → …) or by location (+ → = → …) (user request 2026-11-12)
  const TREE_MAX = 30;  // leaves shown at first under a node ("Show the N others")
  // a wire's name read: "FIL_1649_+ARM410A01:86_vers_+ARMBL06-1-177:1__2210" -> mark "1649", from "+ARM410A01:86",
  // to "+ARMBL06-1-177:1" (the same reading as EtapX 3DInsight); null when the name does not say both ends
  function wireParts(name) {
    const nm = String(name || "").replace(/__\d+$/, "");
    const m = /^(.*?)[\s_]+(?:vers|to|->|→)[\s_]+(.+)$/i.exec(nm);
    if (!m) return null;
    const pick = (x) => { const k = x.search(/[+=][A-Za-z0-9]/); return (k >= 0 ? x.slice(k) : x).replace(/^[\s_]+|[\s_]+$/g, ""); };
    const from = pick(m[1]), to = pick(m[2]);
    if (!from || !to) return null;
    let mk = m[1];
    const k = mk.search(/[+=][A-Za-z0-9]/);
    if (k > 0) mk = mk.slice(0, k);
    mk = mk.replace(/^[\s_\-:.]+|[\s_\-:.]+$/g, "");
    const w = /^(?:fils?|wires?|c[aâ]bles?|cbl|conducteurs?|conductors?)[\s_\-:.]*(.+)$/i.exec(mk);
    mk = (w ? w[1] : mk).replace(/^[\s_\-:.]+|[\s_\-:.]+$/g, "");
    const kind = /^c[aâ]ble|^cbl/i.test(m[1]) ? tr("wh.wire.cable") : tr("wh.wire.wire");
    return { mark: mk && mk.length <= 40 ? `${kind} ${mk}` : "", from, to };
  }
  // a sub-category of the organisation ("x_enclosure"): its label in EtapX Admin (user report 2026-11-16)
  const customKind = (k) => (wh.members && wh.members.kinds && wh.members.kinds[k]) || (/^x_/.test(k || "") ? k.slice(2).replace(/_/g, " ") : k);
  // the Description of a tile; none: "Unknown description" in the language of the interface (user request 2026-11-16)
  const descHtml = (m) => (m.description ? `<span class="fl-obj-desc" title="${h(m.description)}">${h(m.description)}</span>`
    : `<span class="fl-obj-desc none">${h(tr("wh.desc.none"))}</span>`);
  const memberKind = (m) => (m.kind === "support" ? tr("wh.tree.support") : m.kind === "object" ? tr("wh.tree.obj") : m.kind === "component" ? tr("wh.tree.comp")
    : (tr(`wh.id.k.${m.kind}`) !== `wh.id.k.${m.kind}` ? tr(`wh.id.k.${m.kind}`) : customKind(m.kind)));
  // the tree tab's count: the schematic's devices and the 3D objects under the functions / locations
  // ---- the objects of the model other than functions / locations (model.py: equipment, terminals, wires, rails...),
  // their project of origin and relations; "3D" shows the object in EtapX 3DInsight (user request 2026-12-11)
  const OBJ_SKIP = new Set(["function", "location"]);
  const modelObjs = () => (wh.objs && wh.objs.pid === wh.projectId ? wh.objs.objects : []);
  const objKindName = (k) => {
    const x = tr("wh.id.k." + k);
    if (x !== "wh.id.k." + k) return x;
    const y = tr("wh.objs.k." + k);
    if (y !== "wh.objs.k." + k) return y;
    const sub = wh.objs && wh.objs.kindNames && wh.objs.kindNames[k];  // a sub-category of the organisation: its name
    if (sub) return (sub.names || {})[lang()] || sub.label || k;
    const s = k.replace(/^x_/, "").replace(/_/g, " ");
    return s.charAt(0).toUpperCase() + s.slice(1);
  };
  let objsSeq = 0;
  async function loadObjs(force) {
    const pid = wh.projectId;
    if (!pid) { wh.objs = null; return; }
    if (!force && wh.objs && wh.objs.pid === pid) return;
    const seq = ++objsSeq;
    wh.objsLoading = true;
    let r;
    try { r = await getJSON(`/model/projects/${encodeURIComponent(pid)}`); } catch (e) { r = null; }
    if (seq !== objsSeq || pid !== wh.projectId) return;
    wh.objsLoading = false;
    const m = r && r.ok ? r.model : null;
    if (!m) { wh.objs = { pid, objects: [], rels: [], byId: {}, error: errText(r) }; return; }
    const byId = {};
    for (const o of m.objects) byId[o.id] = o;
    wh.objs = { pid, objects: m.objects.filter((o) => !OBJ_SKIP.has(o.kind)), rels: m.relations, byId, kindNames: m.kind_names || {}, error: null };
  }
  const objLabel = (o) => { const d = (o && o.data) || {}; return d.code || d.tag || d.name || (o ? o.id : ""); };
  function renderObjs() {
    const box = $("wh-objs");
    if (!wh.objs || wh.objs.pid !== wh.projectId) {
      box.innerHTML = treeModeBar("list") + "</div>" + `<p class="hint">${h(tr("wh.objs.loading"))}</p>`;
      wireTreeMode(box);
      loadObjs().then(() => { if (curView() === "objs") { renderSide(); renderObjs(); } });
      return;
    }
    if (wh.objs.error) { box.innerHTML = treeModeBar("list") + "</div>" + `<div class="cat-msg err">${h(wh.objs.error)}</div>`; wireTreeMode(box); return; }
    const all = modelObjs();
    if (!all.length) { box.innerHTML = treeModeBar("list") + "</div>" + `<div class="cat-msg info">${h(tr("wh.objs.none"))}</div>`; wireTreeMode(box); return; }
    const kind = wh.cat && wh.cat.startsWith("k:") ? wh.cat.slice(2) : null, ts = terms();
    const rels = {};  // id -> its relations (as source)
    for (const r of wh.objs.rels) (rels[r.source] = rels[r.source] || []).push(r);
    const relTxt = (o) => (rels[o.id] || []).map((r) => {
      const tg = wh.objs.byId[r.target];
      const end = r.data && r.data.end ? ` (${tr("wh.objs.end." + r.data.end)})` : "";
      return `${tr("wh.rel." + r.kind)} ${tg ? objLabel(tg) : "?"}${end}`;
    });
    const txt = (o) => fold([objLabel(o), (o.data || {}).name || "", objKindName(o.kind), ...relTxt(o)].join(" "));
    const list = all.filter((o) => (!kind || o.kind === kind) && (!ts.length || ts.every((x) => txt(o).includes(x))));
    const MAX = 500, shown = list.slice(0, MAX);
    const projName = (id) => { const p = projOf(id); return p ? p.title : id; };
    box.innerHTML = treeModeBar("list") + "</div>" + `<p class="hint">${h(tr("wh.objs.count", { n: list.length, t: all.length }))}</p>
      <table class="wh-objs-t"><thead><tr><th>${h(tr("wh.objs.c.kind"))}</th><th>${h(tr("wh.objs.c.code"))}</th><th>${h(tr("wh.objs.c.origin"))}</th>
        <th>${h(tr("wh.objs.c.rels"))}</th><th></th></tr></thead><tbody>${shown.map((o) => {
        const d = o.data || {}, rs = relTxt(o);
        return `<tr><td><span class="cat-badge none">${h(objKindName(o.kind))}</span></td>
          <td><b>${h(objLabel(o))}</b>${d.name && d.name !== objLabel(o) ? `<br><small>${h(d.name)}</small>` : ""}</td>
          <td>${h(projName(o.origin_project_id))}</td>
          <td class="wh-objs-rels">${rs.length ? rs.map((x) => `<span>${h(x)}</span>`).join("") : "—"}</td>
          <td>${d.mockup_id && d.node != null ? `<button type="button" class="ad-link wh-objs-3d" data-m="${h(d.mockup_id)}" data-n="${h(d.node)}" title="${h(tr("wh.objs.3d.tip"))}">${h(tr("wh.objs.3d"))}</button>` : ""}</td></tr>`;
      }).join("")}</tbody></table>${list.length > MAX ? `<p class="hint">${h(tr("wh.objs.more", { n: list.length - MAX }))}</p>` : ""}`;
    wireTreeMode(box);
    box.querySelectorAll(".wh-objs-3d").forEach((b) => {
      b.onclick = () => openScene({ object: { model_id: b.dataset.m, index: Number(b.dataset.n) } });
    });
  }
  // the views of the tree: by function, by location, the list of the objects of the model
  const treeModeBar = (mode) => `<div class="wh-tree-bar"><div class="cat-tabs wh-tree-mode" role="group" aria-label="${h(tr("wh.tree.mode"))}">
      ${["fn", "loc", "list"].map((k) => `<button type="button" class="cat-tab${mode === k ? " on" : ""}" data-tree-mode="${k}" aria-pressed="${mode === k}">${h(tr(k === "fn" ? "wh.tree.byfn" : k === "loc" ? "wh.tree.byloc" : "wh.tree.list"))}</button>`).join("")}</div>`;
  function wireTreeMode(root) {
    root.querySelectorAll("[data-tree-mode]").forEach((b) => {
      b.onclick = () => {
        wh.treeMode = b.dataset.treeMode;
        wh.cat = null;
        try { localStorage.setItem("electra.wh.treeMode", wh.treeMode); } catch (e) { /* this session only */ }
        renderSide();
        render();
      };
    });
  }
  function treeCount() {
    const devs = wh.locs ? wh.locs.totals.devices : 0;
    if (!wh.members) return devs;
    const names = new Set();
    for (const kind of ["plant", "location"]) for (const lst of Object.values(wh.members.members[kind] || {})) for (const m of lst) names.add(`${m.model_id}|${m.name}`);
    for (const m of wh.members.members.none || []) names.add(`${m.model_id}|${m.name}`);
    return devs + names.size;
  }
  function renderTree() {
    const body = $("wh-tree-body");
    if (!wh.projectId) { body.innerHTML = `<p class="hint">${h(tr("wh.needproject"))}</p>`; return; }
    if (!wh.tree && !wh.members) { body.innerHTML = `<div class="cat-empty wh-loading"><span class="wh-spinner" aria-hidden="true"></span><p>${h(tr("wh.loading.tree"))}</p></div>`; return; }
    const mode = wh.treeMode === "loc" ? "loc" : "fn";
    const qq = q();
    const real = (v) => (v === "(sans installation)" || v === "(sans localisation)" ? "" : v || "");
    const mem = (wh.members && wh.members.members) || { plant: {}, location: {} };
    // schematic devices by (function, location)
    const devs = new Map(), devKey = (f, l) => `${f}\u0001${l}`;
    for (const p of wh.tree || []) for (const l of p.locations || []) for (const d of l.devices || []) {
      const k = devKey(real(p.plant), real(l.location));
      if (!devs.has(k)) devs.set(k, []);
      devs.get(k).push({ ...d, _project: p._project });
    }
    const hitDev = (d) => !qq || `${d.reference} ${d.function}`.toLowerCase().includes(qq);
    const hitObj = (m) => !qq || `${m.name} ${memberKind(m)}`.toLowerCase().includes(qq);
    const fnCodes = new Set(plants().map((n) => n.code)), locCodes = new Set(locations().map((n) => n.code));
    for (const k of devs.keys()) { const [f, l] = k.split("\u0001"); if (f) fnCodes.add(f); if (l) locCodes.add(l); }
    // the leaves under (function f, location l); f or l "" = without
    const leaves = (f, l) => {
      const ds = [];
      if (f !== null && l !== null) ds.push(...(devs.get(devKey(f, l)) || []));
      else if (f !== null) for (const [k, v] of devs) { if (k.startsWith(f + "\u0001")) ds.push(...v); }
      else for (const [k, v] of devs) { if (k.endsWith("\u0001" + l)) ds.push(...v); }
      const os = [], seen = new Set();
      const add = (m) => { if (!seen.has(m.name)) { seen.add(m.name); os.push(m); } };
      if (f) (mem.plant[f] || []).filter((m) => l === null || (m.location || "") === l).forEach(add);
      if (l && (f === null || f === "")) (mem.location[l] || []).filter((m) => f === null || !m.function).forEach(add);
      if (l && f) (mem.location[l] || []).filter((m) => m.function === f).forEach(add);
      return { ds: ds.filter(hitDev), os: os.filter(hitObj) };
    };
    // the leaves, classified: the schematic's devices, then the 3D objects by kind (objects carrying the code,
    // equipment, terminal strips, connectors, cables, wires, rails, plates, trays, accessories, components)
    // (user request 2026-11-12)
    const KIND_ORDER = ["object", "equipment", "electromech", "terminal_strip", "connector", "cable", "wire", "rail", "mounting_plate", "duct", "accessory", "component"];
    const groupLbl = (k) => (k === "support" ? tr("wh.tree.g.support") : k === "devices" ? tr("wh.tree.g.devices") : k === "object" ? tr("wh.tree.g.object") : k === "component" ? tr("wh.tree.g.component")
      : tr(`wh.id.k.${k}`) !== `wh.id.k.${k}` ? tr(`wh.id.k.${k}`) : customKind(k));
    // the leaves past the first TREE_MAX are built only when asked ("Show the N others"): thousands of wires no longer
    // make the tree slow to show (user report 2026-11-14); a leaf is its HTML, or a function that builds it
    const more = (wh.treeMore = []);
    const leaf = (x) => (typeof x === "function" ? x() : x);
    const listHtml = (all) => {
      if (all.length <= TREE_MAX) return `<ul class="fl-devs fl-grid">${all.map(leaf).join("")}</ul>`;
      more.push(all.slice(TREE_MAX));
      return `<ul class="fl-devs fl-grid">${all.slice(0, TREE_MAX).map(leaf).join("")}<li class="fl-more-li"><button type="button" class="cat-link fl-more" data-more="${more.length - 1}">${
        h(tr("wh.tree.more", { n: all.length - TREE_MAX }))}</button></li></ul>`;
    };
    const leafHtml = (lv) => {
      const groups = [];
      // tiles sorted in alphanumeric order, by what they show ("Fil 2" before "Fil 10") -- user request 2026-11-15
      const tileKey = (m) => { const wp = m.kind === "wire" || m.kind === "cable" ? wireParts(m.name) : null; return (wp && wp.mark) || m.label || m.name || ""; };
      const byTile = (a, b) => NAT.compare(tileKey(a), tileKey(b));
      if (lv.ds.length) groups.push(["devices", [...lv.ds].sort((a, b) => NAT.compare(a.reference || "", b.reference || "")).map((d) => `<li><button type="button" class="fl-dev" data-dev="${h(d.device_id)}" data-dev-project="${h(d._project ? d._project.id : "")}" title="${h(tr("qt.goto"))}">
          <strong>${h(d.reference || "?")}</strong><span>${h(d.function || "")}</span><em>${h(tr("qt.folio", { f: d.folio }))}</em></button></li>`)]);
      const byKind = new Map();
      // the terminals of a terminal strip listed here are shown inside it, not a second time on their own
      const inStrip = new Set();
      for (const m of lv.os) for (const x of m.parts || []) if (x.index !== m.index) inStrip.add(x.index);
      // "Mounted on" (EtapX Admin, hierarchical location): an object mounted on another object of the same place is shown
      // INSIDE it -- a device on its rail, a rail on its mounting plate (user request 2026-11-16)
      const normC = (v) => String(v || "").replace(/\s+/g, " ").trim().replace(/^[+=-]+/, "").toUpperCase();
      const support = new Map();
      for (const m of lv.os) for (const v of [m.code, m.label, m.name]) if (v && !support.has(normC(v))) support.set(normC(v), m);
      const onIt = new Map(), mountedObj = new Set();
      // a support no rule recognises (a 3D object "Gc01.v__23" read by EtapX 3DInsight): a tile of its own, in the
      // "Supports" group, with what is mounted on it -- the hierarchy is shown all the same (user report 2026-11-16)
      const virt = new Map();
      for (const m of lv.os) {
        if (!m.mounted_on || m.mounted_kind === "location") continue;
        let sp = support.get(normC(m.mounted_on));
        if (sp === m) continue;
        if (!sp && m.mounted_kind === "object") continue;  // a recognised object of another place: stays in its group
        if (!sp) {
          const key = normC(m.mounted_on);
          if (!virt.has(key)) virt.set(key, { name: m.mounted_on, label: m.mounted_on, kind: "support", domain: "mechanic", index: null,
            model_id: m.model_id, project_id: m.project_id, virtual: true });
          sp = virt.get(key);
        }
        if (!onIt.has(sp)) onIt.set(sp, []);
        onIt.get(sp).push(m);
        mountedObj.add(m);
      }
      // a loop (A on B on A): its objects stay in their groups
      for (const m of [...mountedObj]) { let q = m, n = 0; while (q && mountedObj.has(q) && n < 50) { q = support.get(normC(q.mounted_on)); n++; } if (q === m || n >= 50) mountedObj.delete(m); }
      for (const v of virt.values()) {  // a support of no rule: its tile groups what is mounted on it (all lit in 3D)
        const idx = [];
        const walk = (x, d) => { for (const k of onIt.get(x) || []) { if (k.index != null) idx.push(k.index); if (d < 8) walk(k, d + 1); } };
        walk(v, 0);
        v.pieces = idx.length ? idx : null;
        v.description = tr("wh.tree.support.desc");
        if (!byKind.has("support")) byKind.set("support", []);
        byKind.get("support").push(v);
      }
      for (const m of lv.os) {
        if (m.kind === "terminal" && inStrip.has(m.index)) continue;
        if (mountedObj.has(m)) continue;  // shown inside its support
        if (!byKind.has(m.kind)) byKind.set(m.kind, []);
        byKind.get(m.kind).push(m);
      }
      for (const [k, lst] of byKind) {
        lst.sort(byTile);
        // several 3D objects with the same tag (the pieces of one connector, "ARMC-10" twice): ONE tile, all its pieces
        // shown at once in 3D (user report 2026-11-16)
        const one = [], at = new Map();
        for (const m of lst) {
          const key = tileKey(m);
          const first = !(m.parts && m.parts.length) && key ? at.get(key) : null;
          if (first && !(first.parts && first.parts.length)) {
            if (m.index != null) first.pieces.push(m.index);
            first.count = first.pieces.length;
            continue;
          }
          if (m.virtual) { one.push({ ...m, src: m }); continue; }  // a support of no rule: its pieces are what it holds
          const c = { ...m, pieces: m.index != null ? [m.index] : [], src: m };
          if (key) at.set(key, c);
          one.push(c);
        }
        for (const c of one) if (c.virtual) { /* kept */ } else if (c.pieces.length < 2) { delete c.pieces; } else c.count = c.pieces.length;
        byKind.set(k, one);
      }
      const kinds = [...byKind.keys()].sort((a, b) => (KIND_ORDER.indexOf(a) < 0 ? 99 : KIND_ORDER.indexOf(a)) - (KIND_ORDER.indexOf(b) < 0 ? 99 : KIND_ORDER.indexOf(b)) || a.localeCompare(b));
      const objBtn = (m, group, onSup) => {
        // onSup: the support it is mounted on (shown right after it, same size: "↳ U105")
        const head = `<button type="button" class="fl-dev fl-obj${m.domain ? " " + h(m.domain) : ""}" data-obj-model="${h(m.model_id)}" data-obj-index="${m.index == null ? "" : m.index}"${
          group ? ` data-obj-group="${h(group.join(","))}"` : ""}${onSup ? ` data-mounted-on="${h(onSup)}"` : ""}`;
        const wp = m.kind === "wire" || m.kind === "cable" ? wireParts(m.name) : null;
        if (wp) {  // a wire: its mark, then where it leaves from and where it goes, each on its own line (user 2026-11-14)
          return `${head.replace("fl-obj", "fl-obj fl-wire")} title="${h(m.name + " — " + tr("wh.tree.objtip"))}">
            <span class="fl-wire-top"><strong>${icon("cube", "wh-3d-ico")}${h(wp.mark || m.name)}</strong>${objStatusHtml(m)}</span>
            ${descHtml(m)}
            <span class="fl-wire-end"><b>▶</b>${h(wp.from)}</span><span class="fl-wire-end"><b>◀</b>${h(wp.to)}</span></button>`;
        }
        return `${head.replace("fl-obj", "fl-obj fl-wire")} title="${h(m.name + " — " + tr(group ? (m.kind === "terminal_strip" ? "wh.tree.striptip" : "wh.tree.piecestip") : "wh.tree.objtip"))}">
          <span class="fl-wire-top"><strong>${icon("cube", "wh-3d-ico")}${h(m.label || m.name)}</strong>${objStatusHtml(m)}</span>
          ${descHtml(m)}
          <span class="fl-obj-kind">${onSup ? `<span class="fl-on-sup" title="${h(tr("wh.tree.mounted", { n: 1 }))}">↳ ${h(onSup)}</span> · ` : ""}${h(memberKind(m))}${m.count ? ` · ${m.count}` : ""}</span></button>`;
      };
      for (const k of kinds) {
        // what is mounted on a tile is folded inside it: unfolded ("▸ N"), it shows UNDER its support, indented -- the
        // hierarchy (user request 2026-11-16: "Déplier en dessous, non à côté"); the tiles keep one size
        const leafOf = (m, depth, onSup) => {
          const parts = (m.parts || []).filter((x) => x.index !== m.index).sort(byTile);
          const on = depth < 8 ? [...(onIt.get(m.src || m) || [])].sort(byTile) : [];
          const sup = m.label || m.name || m.code || "";
          const cls = [on.length ? "fl-sup" : "", onSup ? "fl-on" : "", parts.length ? "fl-strip" : ""].filter(Boolean).join(" ");
          const tile = objBtn(m, parts.length ? [m.index, ...parts.map((x) => x.index)].filter((x) => x != null) : (m.pieces || null), onSup);
          const head = on.length ? `<div class="fl-sup-head">${tile}<button type="button" class="fl-sup-tg" aria-expanded="false" title="${
            h(tr("wh.tree.mounted", { n: on.length }))}">▸ ${on.length}</button></div>` : tile;
          // a terminal strip: the whole strip at once (all its terminals highlighted in 3D), and its terminals listed
          const strip = parts.length ? `<details class="fl-parts"><summary>${h(tr("wh.tree.parts", { n: parts.length }))}</summary>
            <ul class="fl-devs fl-grid">${parts.map((x) => `<li>${objBtn({ ...x, kind: "terminal", domain: m.domain, model_id: m.model_id })}</li>`).join("")}</ul></details>` : "";
          // unfolded: what is mounted on it by category (Enclosure, Cable channels, Mounting plates, Rails...), in the order
          // of the groups of the tree -- user request 2026-11-16 ("organiser les tuiles par catégorie")
          const byK = new Map();
          for (const x of on) { const kk = x.kind || "object"; if (!byK.has(kk)) byK.set(kk, []); byK.get(kk).push(x); }
          // the supports first (enclosures and sub-categories, plates, rails, channels), then what they carry
          const SUB_ORDER = ["mounting_plate", "rail", "duct", "equipment", "electromech", "terminal_strip", "connector", "accessory", "cable", "wire", "object", "component"];
          const kOrd = (a) => (/^x_/.test(a) ? -1 : SUB_ORDER.indexOf(a) < 0 ? 99 : SUB_ORDER.indexOf(a));
          const sub = on.length ? `<div class="fl-sub" hidden>${[...byK.keys()].sort((a, b) => kOrd(a) - kOrd(b) || a.localeCompare(b)).map((kk) =>
            `<div class="fl-subgrp" data-group="${h(kk)}"><span class="fl-subgrp-lbl">${h(groupLbl(kk))}<em>${byK.get(kk).length}</em></span>
              <ul class="fl-devs fl-grid">${byK.get(kk).map((x) => leafOf(x, depth + 1, sup)).join("")}</ul></div>`).join("")}</div>` : "";
          return `<li${cls ? ` class="${cls}"` : ""}>${head}${strip}${sub}</li>`;
        };
        groups.push([k, byKind.get(k).map((m) => () => leafOf(m, 0))]);  // built when shown
      }
      if (!groups.length) return "";
      return groups.map(([k, items]) => `<details class="fl-grp" data-group="${h(k)}"${items.length > 200 ? "" : " open"}><summary><span class="fl-grp-lbl">${h(groupLbl(k))}</span><em>${items.length}</em></summary>${listHtml(items)}</details>`).join("");
    };
    const count = (lv) => lv.ds.length + lv.os.length;
    const nodeOf = (kind, code) => findNode({ kind, code });
    const badge3d = (n) => (n && n.object && !twinLinked(n) ? `<button type="button" class="cat-chip wh-3d" data-scene-kind="${n.kind}" data-scene-code="${h(n.code)}" title="${h(tr("wh.scene.badge", { name: n.object.name }))}">${icon("cube", "wh-3d-ico")}3D</button>` : "");
    const head = (kind, code) => {
      const n = code ? nodeOf(kind, code) : null;
      return `<span class="fl-code ${kind === "plant" ? "fl-plant" : "fl-loc"}">${h(code || (kind === "plant" ? tr("wh.tree.nofn") : tr("wh.tree.noloc")))}</span>${
        n && n.label && n.label !== code.slice(1) ? `<span class="fl-lbl">${h(n.label)}</span>` : ""}<span class="fl-kind">${h(tr(kind === "plant" ? "wh.k.plant" : "wh.k.loc"))}</span>${
        n && !isOwn(n) ? `<span class="cat-badge wh-subp">${h(tr("wh.subp.tree", { p: n.project_title }))}</span>` : ""}${n ? statusHtml(n, "fl-lc") : ""}${n ? srcHtml(n, "fl-src") : ""}${badge3d(n)}`;
    };
    const textHit = (kind, code) => { const n = nodeOf(kind, code); return !qq || `${code} ${n ? n.label || "" : ""}`.toLowerCase().includes(qq); };
    // top level and second level, by mode
    const [K1, K2] = mode === "fn" ? ["plant", "location"] : ["location", "plant"];
    const top = [...(mode === "fn" ? fnCodes : locCodes)].sort((a, b) => a.localeCompare(b));
    const seconds = (c) => {
      const s = new Set();
      const n = nodeOf(K1, c);
      for (const x of (n ? crossOf(n) : [])) s.add(x.code);
      for (const k of devs.keys()) { const [f, l] = k.split("\u0001"); if (mode === "fn" && f === c && l) s.add(l); if (mode === "loc" && l === c && f) s.add(f); }
      if (mode === "fn") (mem.plant[c] || []).forEach((m) => { if (m.location) s.add(m.location); });
      else (mem.location[c] || []).forEach((m) => { if (m.function) s.add(m.function); });
      return [...s].sort((a, b) => a.localeCompare(b));
    };
    const catOk = (c) => !wh.cat || wh.cat === (mode === "fn" ? "x:" : "y:") + c;
    let nF = 0, nL = 0, nD = 0, nO = 0;
    const parts = [];
    // "Included in" (EtapX Admin, hierarchical location): by location, a location is shown inside the one it is included
    // in -- a cabinet in its room, a room in its building (user request 2026-11-16)
    const incl = (mode === "loc" && wh.members && wh.members.parents) || {};
    const inTop = new Set(top), kidsOf = new Map();
    for (const c of top) {
      const p0 = incl[c];
      if (p0 && p0 !== c && inTop.has(p0)) { if (!kidsOf.has(p0)) kidsOf.set(p0, []); kidsOf.get(p0).push(c); }
    }
    const roots = wh.cat ? top.filter(catOk) : top.filter((c) => !(incl[c] && incl[c] !== c && inTop.has(incl[c])));
    const nodeHtml = (c, depth) => {
      const childHtml = depth < 12 && !wh.cat ? (kidsOf.get(c) || []).map((k) => nodeHtml(k, depth + 1)).join("") : "";
      const subs = seconds(c).map((c2) => {
        const lv = mode === "fn" ? leaves(c, c2) : leaves(c2, c);
        return { c2, lv, show: count(lv) || textHit(K2, c2) };
      }).filter((x) => x.show && (count(x.lv) || !qq || textHit(K2, x.c2)));
      const own = mode === "fn" ? leaves(c, "") : leaves("", c);  // without the other aspect
      if (!(subs.length || count(own) || textHit(K1, c) || childHtml)) return "";
      const lvCount = subs.reduce((a, x) => a + count(x.lv), 0) + count(own);
      for (const x of subs) { nD += x.lv.ds.length; nO += x.lv.os.length; }
      nD += own.ds.length; nO += own.os.length;
      return `<details class="fl-node fl-big${depth ? " fl-inloc" : ""}" open><summary>${head(K1, c)}<span class="fl-count">${lvCount}</span></summary>` +
        childHtml +
        (count(own) ? `<div class="fl-own">${leafHtml(own)}</div>` : "") +
        subs.map((x) => `<details class="fl-node" open><summary>${head(K2, x.c2)}<span class="fl-count">${count(x.lv)}</span></summary>${leafHtml(x.lv)}</details>`).join("") +
        "</details>";
    };
    for (const c of roots) { const x = nodeHtml(c, 0); if (x) parts.push(x); }
    // the devices / objects with none of the top aspect: "(without function)" / "(without location)"
    const orphan = mode === "fn" ? [...locCodes].map((l) => ({ c2: l, lv: leaves("", l) })) : [...fnCodes].map((f) => ({ c2: f, lv: leaves(f, "") }));
    const orph = (wh.cat ? [] : orphan).filter((x) => count(x.lv) && (mode === "fn" ? (devs.get(devKey("", x.c2)) || []).length : (devs.get(devKey(x.c2, "")) || []).length));
    const bare = (devs.get(devKey("", "")) || []).filter(hitDev);  // devices with neither a function nor a location
    if (orph.length || (bare.length && !wh.cat)) {
      nD += bare.length;
      parts.push(`<details class="fl-node fl-big" open><summary>${head(K1, "")}</summary>` + (bare.length && !wh.cat
        ? `<details class="fl-node" open><summary>${head(K2, "")}<span class="fl-count">${bare.length}</span></summary>${leafHtml({ ds: bare, os: [] })}</details>` : "") + orph.map((x) => {
        const lv = { ds: mode === "fn" ? (devs.get(devKey("", x.c2)) || []).filter(hitDev) : (devs.get(devKey(x.c2, "")) || []).filter(hitDev), os: [] };
        nD += lv.ds.length;
        return lv.ds.length ? `<details class="fl-node" open><summary>${head(K2, x.c2)}<span class="fl-count">${lv.ds.length}</span></summary>${leafHtml(lv)}</details>` : "";
      }).join("") + "</details>");
    }
    // the electrical / mechanical objects with no existing function / location: still shown
    const none = wh.cat ? [] : (mem.none || []).filter(hitObj);
    if (none.length) {
      nO += none.length;
      // grouped by reason: no location in the tag / the location does not exist / not "in progress" yet (rule 2026-11-13)
      const why = new Map();
      for (const x of none) {
        const r = x.reason || { code: "missing", location: x.location || "" };
        const k = `${r.code}|${r.location || ""}`;
        if (!why.has(k)) why.set(k, { r, os: [] });
        why.get(k).os.push(x);
      }
      const whyLbl = (r) => (r.code === "no_tag" ? tr("wh.tree.why.notag") : r.code === "state"
        ? tr("wh.tree.why.state", { loc: r.location, state: (r.labels && (r.labels[lang()] || r.labels.en)) || r.state })
        : r.code === "nostatus" ? tr("wh.tree.why.nostatus", { loc: r.location })
        : r.location ? tr("wh.tree.why.missing", { loc: r.location }) : tr("wh.tree.why.notag"));
      const order = (r) => (r.code === "nostatus" || r.code === "state" ? 0 : r.code === "missing" ? 1 : 2);
      const whyAct = (r) => ((r.code === "state" || r.code === "nostatus") && findNode({ kind: "location", code: r.location })
        ? `<span class="wh-why-act" role="button" tabindex="0" data-lc="location|${h(r.location)}" title="${h(tr("wh.lc.tip"))}">${h(tr("wh.lc.change"))}</span>` : "");
      parts.push(`<details class="fl-node fl-big wh-tree-none" open><summary><span class="fl-code">${h(tr("wh.tree.none"))}</span>
        <span class="fl-kind">${h(tr("wh.tree.none.tip"))}</span><span class="fl-count">${none.length}</span></summary>${
        [...why.values()].sort((a, b) => order(a.r) - order(b.r) || (a.r.location || "").localeCompare(b.r.location || "")).map((g) =>
          `<details class="fl-node wh-why" data-why="${h(g.r.code)}" open><summary><span class="wh-why-lbl">${h(whyLbl(g.r))}</span>${whyAct(g.r)}<span class="fl-count">${g.os.length}</span></summary>${leafHtml({ ds: [], os: g.os })}</details>`).join("")}</details>`);
    }
    nF = fnCodes.size; nL = locCodes.size;
    const modeBar = treeModeBar(mode) + `
      <p class="cat-tree-sum">${h(tr("wh.tree.sum2", { p: nF, l: nL, d: nD, o: nO }))}${!wh.members ? ` — ${h(tr("wh.tree.loading3d"))}` : ""}</p>
      ${scene() || subProjects().some((sp) => sp.scene && sp.scene.owner_project_id === sp.id) ? `<button type="button" class="cat-link wh-rerun" id="wh-rerun" title="${h(tr("wh.rerun.tip"))}"${!wh.members ? " disabled" : ""}>↻ ${h(tr("wh.rerun"))}</button>` : ""}</div>` +
      rerunHtml() + (wh.members && wh.members.truncated ? `<p class="hint">${h(tr("wh.tree.trunc"))}</p>` : "");
    const uncodedTree = !plants().length && !locations().length && (wh.tree || []).length
      && wh.tree.every((p) => !real(p.plant) && p.locations.every((l) => !real(l.location)));
    const diag = uncodedTree ? `<div class="cat-msg info wh-diag-tree">${h(tr("wh.diag.tree", {
      d: wh.tree.reduce((a, p) => a + p.locations.reduce((b, l) => b + l.devices.length, 0), 0) }))}</div>` : "";
    if (!parts.length) {
      body.innerHTML = modeBar + diag + (!isDesignProject(wh.projectId) && !fnCodes.size && !locCodes.size && !subProjects().length
        ? `<p class="hint">${h(tr("wh.manage.tree"))}</p>` : `<p class="hint">${h(tr(qq ? "cat.nomatch" : "wh.nodata.tree"))}</p>${qq ? "" : projectsSummaryHtml()}`);
    } else {
      body.innerHTML = modeBar + diag + parts.join("");
    }
    wireSummary(body);
    wireStatus(body);
    wireTreeMode(body);
    body.querySelectorAll(".fl-more").forEach((b) => {
      b.onclick = () => {
        const li = b.closest("li"), rest = (wh.treeMore || [])[+b.dataset.more] || [];
        li.insertAdjacentHTML("beforebegin", rest.map((x) => (typeof x === "function" ? x() : x)).join(""));
        const ul = li.closest("ul");
        li.remove();
        wireTreeLeaves(ul);
      };
    });
    wireTreeLeaves(body);
    const rr = $("wh-rerun");  // the analysis of the Digital twin run again (user request 2026-11-14)
    if (rr) rr.onclick = async () => {
      wh.members = null;
      wh.rerun = { percent: 0, step: "" };
      renderTree();
      // the progress bar: the server says how far the analysis is (GET .../members/progress), read every 400 ms
      const pid = wh.projectId;
      const timer = setInterval(async () => {
        try {
          const r = await getJSON(`/warehouse/projects/${encodeURIComponent(pid)}/members/progress`);
          if (wh.rerun && r && r.ok && r.progress.running) { wh.rerun = r.progress; paintRerun(); }
        } catch (e) { /* the next one */ }
      }, 400);
      try { await Promise.all([loadLocs(), loadMembers(true)]); }
      finally { clearInterval(timer); wh.rerun = null; }
      render();
    };
  }
  function rerunHtml() {
    if (!wh.rerun) return "";
    // in progress, without a percentage (an estimate was not faithful: user 2026-11-14): a turning wheel, a bar that
    // runs, and the step the server is at
    return `<div class="wh-rerun-bar" role="status" aria-busy="true">
      <span class="wh-spinner wh-rerun-spin" aria-hidden="true"></span>
      <div class="wh-rerun-track"><div class="wh-rerun-run"></div></div>
      <span class="wh-rerun-txt">${h(tr("wh.rerun.running"))} · ${h(tr("wh.rerun.step." + (wh.rerun.step || "start")) || "")}</span></div>`;
  }
  function paintRerun() {
    const el = document.querySelector("#wh-tree-body .wh-rerun-bar");
    if (el) el.outerHTML = rerunHtml();
  }
  // the leaves of the tree (also those added by "Show the N others"): schematic devices, 3D objects, status chips
  function wireTreeLeaves(root) {
    if (!root) return;
    wireStatus(root);
    // a support unfolded: what is mounted on it appears under it (folded again: hidden, with its own levels)
    root.querySelectorAll(".fl-sup-tg").forEach((b) => {
      b.onclick = (ev) => {
        ev.stopPropagation();
        const li = b.closest("li.fl-sup"), sub = li.querySelector(":scope > .fl-sub"), open = b.getAttribute("aria-expanded") !== "true";
        sub.hidden = !open;
        li.classList.toggle("open", open);
        b.setAttribute("aria-expanded", open ? "true" : "false");
        b.textContent = b.textContent.replace(open ? "▸" : "▾", open ? "▾" : "▸");
      };
    });
    root.querySelectorAll("[data-dev]").forEach((b) => {
      b.onclick = async () => {
        if (b.dataset.devProject) wh.projectId = b.dataset.devProject;  // a device of a sub-project: open that project
        if (window.electraSetModule) await window.electraSetModule("design");
        if (typeof goToEntity === "function") await goToEntity(b.dataset.dev);
      };
    });
    root.querySelectorAll("[data-obj-model]").forEach((b) => {  // a 3D object: shown in EtapX 3DInsight
      b.onclick = async (e) => {
        const lc = e.target.closest("[data-olc]");
        if (lc) {  // its status (lifecycle of its kind): Promote / Demote
          e.preventDefault(); e.stopPropagation();
          if (window.electraLifecycle) window.electraLifecycle.menu(lc, lc.dataset.olc, () => objStatusChanged());
          return;
        }
        const idx = b.dataset.objIndex === "" ? null : Number(b.dataset.objIndex);
        const grp = b.dataset.objGroup ? b.dataset.objGroup.split(",").map(Number).filter(Number.isInteger) : null;
        if (window.electraInsight && window.electraInsight.show) window.electraInsight.show(b.dataset.objModel, idx, grp);
        if (window.electraSetModule) await window.electraSetModule("insight");
      };
    });
    root.querySelectorAll("[data-scene-code]").forEach((b) => {
      b.onclick = (e) => { e.preventDefault(); e.stopPropagation(); openScene(findNode({ kind: b.dataset.sceneKind, code: b.dataset.sceneCode })); };
    });
    }
  function renderMain() {
    const tb = curView();
    const catLabel = wh.cat ? (catsOf(tb).find((r) => r && r[0] === wh.cat) || [])[1] : null;
    $("wh-title").textContent = tr("wh.title." + tb) + (catLabel ? ` · ${catLabel}` : "");
    $("wh-sub").textContent = tr("wh.sub." + tb) + (subProjects().length ? " " + tr("wh.sub.note", { n: subProjects().length }) : "");
    $("wh-new").hidden = tb === "tree" || tb === "objs" || !wh.projectId;
    // the interpretation of the digital model: under the project and its environment, whatever the tab
    $("wh-identify").hidden = !wh.projectId || !scene();
    $("wh-identify-lbl").textContent = tr("wh.id.btn");
    // the model as if no rule had been applied (as in EtapX 3DInsight -- user request 2026-12-05): its own scene only
    $("wh-reset").hidden = !wh.projectId || !scene() || !!scene().inherited;
    $("wh-reset-lbl").textContent = tr("in.id.reset");
    $("wh-reset").title = tr("in.id.reset.tip");
    // the whole model (every mock-up of the hierarchy): from the highest-level project, when it has sub-projects
    const cur = projOf(wh.projectId), isTop = !!cur && !(cur.parent_id && cur.parent_id !== cur.id && projOf(cur.parent_id));
    $("wh-reset-all").hidden = !isTop || !subProjects().length;
    $("wh-reset-all-lbl").textContent = tr("wh.resetall");
    $("wh-reset-all").title = tr("wh.resetall.tip");
    $("wh-new-lbl").textContent = tr(tb === "locs" ? "wh.new.loc" : "wh.new.plant");
    // "Mise à jour du modèle" (lot 2): wherever the hierarchy has a digital mock-up
    $("wh-update").hidden = !wh.projectId || (!scene() && !subProjects().length);
    $("wh-update-lbl").textContent = tr("wh.upd");
    $("wh-report").hidden = !wh.projectId || !scene();  // the conformity report needs the project's 3D mock-up
    $("wh-report-lbl").textContent = tr("wh.rep");
    $("wh-report").title = tr("wh.rep.tip");
    $("wh-update").title = tr("wh.upd.tip");
    const nImp = (wh.impacts || []).reduce((n, r) => n + r.items.filter((i) => !i.decision).length, 0);
    $("wh-msg").innerHTML = (wh.msg ? `<div class="cat-msg ${wh.msg.kind}" role="status">${h(wh.msg.text)}</div>` : "")
      + (nImp ? `<div class="cat-msg warn" role="status" style="display:flex;align-items:center;gap:10px">${h(tr("wh.imp.banner", { n: nImp }))}
          <button type="button" id="wh-imp-open" style="margin-left:auto">${h(tr("wh.imp.open"))}</button></div>` : "");
    $("wh-grid").hidden = tb === "tree" || tb === "objs";
    $("wh-tree").classList.toggle("active", tb === "tree");  // (the list of the objects: "objs", a view of the tree)
    $("wh-objs").classList.toggle("active", tb === "objs");
    renderSceneBar();
    if (tb === "tree") { renderTree(); $("wh-selbar").hidden = true; $("wh-search-sum").hidden = true; }
    else if (tb === "objs") { renderObjs(); $("wh-selbar").hidden = true; $("wh-search-sum").hidden = true; } else renderGrid();
  }

  // ---- detail panel (same structure as the catalog's) -------------------------------------------
  function select(k) {
    const changed = !sameKey(k, wh.sel);
    wh.sel = k; wh.detailMsg = null;
    if (changed) wh.editOpen = false;
    wh.rightOpen = true; wh.rtab = "inspector";
    renderGrid(); renderDetail();
    if (changed) $("wh-detail").scrollTop = 0;
  }
  function objectOptions(cur) {
    const objs = (wh.locs && wh.locs.scene_objects) || [];
    return `<option value="">${h(tr("wh.f.object.auto"))}</option>` +
      objs.map((o) => `<option value="${h(o.name)}"${o.name === cur ? " selected" : ""}>${h(o.name)}</option>`).join("");
  }
  function renderDetail() {
    const box = $("wh-detail");
    const n = wh.tab === "tree" ? null : findNode(wh.sel);
    renderRight();
    if (!n) { box.innerHTML = `<div class="wh-empty-insp">${icon(wh.tab === "locs" ? "location" : "plant", "cat-empty-ico")}<p class="hint">${h(tr("wh.insp.none"))}</p></div>`; return; }
    const isLoc = n.kind === "location";
    const sc = scene();
    const cross = crossOf(n);
    const facts = [
      [tr("wh.facts.aspect"), h(tr(isLoc ? "wh.aspect.loc" : "wh.aspect.plant"))],
      [tr("wh.lc.label"), statusHtml(n, "wh-lc-facts")],
      [tr("wh.src.label"), srcHtml(n, "wh-src-facts")],
      [tr("wh.facts.devices"), h(totalDev(n))], [tr("wh.facts.folios"), h(n.total_folios != null ? n.total_folios : n.folios)],
      n.origin ? [tr("wh.facts.origin"), originBadge(n)] : null,
      sc ? [tr("wh.facts.object"), n.object ? `${h(n.object.name)}${n.object.auto ? ` <em class="wh-auto">(${h(tr("wh.scene.obj.auto"))})</em>` : ""}` : "—"] : null,
    ].filter(Boolean);
    let html = `<header class="cat-detail-head">
        <span class="cat-card-ico">${icon(isLoc ? "location" : "plant", "cat-card-svg")}</span>
        <div><h3>${h(n.code)}${n.label ? ` — ${h(n.label)}` : ""}</h3><span class="cat-detail-badges">${badges(n)}</span></div>
        <button type="button" class="cat-close" id="wh-close" title="${h(tr("wh.close"))}" aria-label="${h(tr("wh.close"))}">×</button>
      </header>
      ${isOwn(n) ? "" : `<div class="cat-msg info wh-foreign-msg">${h(tr("wh.sub.editable", { p: n.project_title }))}
        <button type="button" class="cat-link" data-open-project="${h(n.project_id)}">${h(tr("wh.sub.open"))}</button></div>`}
      <div class="wh-acts">
        <button type="button" class="primary" id="wh-act-edit">${icon("edit", "wh-act-ico")}<span>${h(tr("wh.act.edit"))}</span></button>
        <button type="button" class="cat-danger" id="wh-act-del">${icon("trash", "wh-act-ico")}<span>${h(tr("wh.act.del"))}</span></button>
      </div>
      ${(n.projects || []).length > 1 || !isOwn(n) ? `<h4>${h(tr("wh.sub.projects"))}</h4><ul class="cat-variants wh-projects">${n.projects.map((p) =>
        `<li>${p.own ? `<span>${h(projOf(p.id) ? projOf(p.id).title : p.title)} <em class="wh-auto">(${h(tr("wh.sub.this"))})</em></span>`
          : `<button type="button" class="cat-link" data-open-project="${h(p.id)}">${h(p.title)}</button>`}
          <span class="cat-chip">${h(tr("wh.uses", { d: p.devices }))} · ${h(tr("wh.folios", { f: p.folios }))}</span></li>`).join("")}</ul>` : ""}
      ${n.description ? `<p class="cat-desc">${h(n.description)}</p>` : ""}
      <div id="wh-result">${wh.detailMsg ? `<div class="cat-msg ${wh.detailMsg.kind}">${h(wh.detailMsg.text)}</div>` : ""}</div>
      <section class="wh-scene-sec"><h4>${h(tr("wh.scene"))}</h4>`;
    if (sc) {
      html += `<div class="wh-scene" id="wh-scene">${icon("cube", "wh-scene-ico")}<div><strong>${h(sc.model.name)}</strong>
          <small>${h(n.object ? tr("wh.scene.obj", { name: n.object.name }) + (n.object.auto ? ` (${tr("wh.scene.obj.auto")})` : "") : tr("wh.scene.obj.none"))}</small></div></div>
        <div class="cat-actions"><button type="button" class="primary" id="wh-scene-show">${h(tr("wh.scene.open"))}</button></div>`;
    } else {
      html += `<div class="cat-msg info">${h(tr("wh.scene.none"))}</div>`;
    }
    html += `</section><dl class="cat-facts">${facts.map(([k, v]) => `<dt>${h(k)}</dt><dd>${v}</dd>`).join("")}</dl>`;
    // the other aspect: where this function has devices / which functions have devices here
    html += `<h4>${h(tr(isLoc ? "wh.cross.fns" : "wh.cross.locs"))}</h4>`;
    html += cross.length ? `<ul class="cat-variants" id="wh-cross">${cross.map((x) => {
      const o = findNode({ kind: isLoc ? "plant" : "location", code: x.code });
      return `<li><button type="button" class="cat-link" data-goto="${h(x.code)}">${icon(isLoc ? "plant" : "location")}<span>${h(x.code)}${o && o.label ? ` — ${h(o.label)}` : ""}</span></button>
        <span class="cat-chip${x.planned ? " wh-planned" : ""}" title="${h(chipTip(n, x))}">${h(x.planned ? tr("wh.planned") : tr("wh.uses", { d: x.devices }))}</span></li>`;
    }).join("")}</ul>` : `<p class="hint">${h(tr(isLoc ? "wh.cross.fns.none" : "wh.cross.locs.none"))}</p>`;
    if (!isLoc) html += proposalHtml(n);
    box.innerHTML = html;
    wireStatus(box);
    $("wh-close").onclick = () => { wh.sel = null; renderGrid(); renderDetail(); };
    if ($("wh-scene-show")) $("wh-scene-show").onclick = () => openScene(n);
    box.querySelectorAll("[data-scene]").forEach((b) => { b.onclick = () => openScene(n); });
    box.querySelectorAll("[data-goto]").forEach((b) => {
      b.onclick = () => { wh.sel = { kind: isLoc ? "plant" : "location", code: b.dataset.goto }; wh.cat = null; setTab(isLoc ? "plants" : "locs"); };
    });
    if ($("wh-act-edit")) $("wh-act-edit").onclick = () => openEditModal(n);
    if ($("wh-act-del")) $("wh-act-del").onclick = () => removeNode(n);
    box.querySelectorAll("[data-open-project]").forEach((b) => { b.onclick = () => openProject(b.dataset.openProject); });
    box.querySelectorAll("[data-ref]").forEach((b) => { b.onclick = () => chooseReference(n, b.dataset.ref); });
  }

  // ---- the proposal kept with a function identified from the 3D scene ----------------------------
  const refName = (c) => (c ? (isFr() ? c.name : c.name_en || c.name) : "");
  function proposalHtml(n) {
    const p = n.proposal;
    if (!p && !n.reference) return "";
    let html = `<section class="wh-prop" id="wh-prop"><h4>${h(tr("wh.prop"))}</h4>`;
    if (n.reference) html += `<p class="wh-prop-ref">${icon("ref", "wh-3d-ico")}${h(tr("wh.prop.ref", { name: refName(n.reference) }))}</p>`;
    if (p) {
      const d = p.date ? new Date(p.date * 1000).toLocaleDateString(typeof currentLocale === "function" ? currentLocale() : undefined) : "";
      html += `<p class="cat-sub wh-prop-date">${h(tr("wh.prop.date", { date: d, model: (p.model && p.model.name) || "" }))}</p>
        <details class="wh-prop-why" open><summary>${h(tr("wh.id.why"))}</summary><p>${h(isFr() ? p.justification : p.justification_en || p.justification)}</p></details>`;
      const cands = p.candidates || [];
      html += `<h5>${h(tr("wh.id.cands"))}</h5>`;
      html += cands.length ? `<ul class="wh-cands" id="wh-cands">${cands.map((c) => {
        const on = n.reference_id === c.id;
        return `<li class="${on ? "on" : ""}"><div class="wh-cand-main"><strong>${h(refName(c))}</strong>
            <small>${h(isFr() ? c.why : c.why_en || c.why)} · ${h(c.id)}</small></div>
          <span class="wh-score" title="${Math.round(c.score * 100)} %"><i style="width:${Math.round(c.score * 100)}%"></i></span><em>${Math.round(c.score * 100)} %</em>
          <button type="button" class="${on ? "" : "primary "}wh-choose" data-ref="${h(c.id)}" title="${h(tr("wh.prop.choose.tip"))}"${on ? " disabled" : ""}>${h(tr(on ? "wh.prop.chosen" : "wh.prop.choose"))}</button></li>`;
      }).join("")}</ul>` : `<p class="hint">${h(tr("wh.prop.nocands"))}</p>`;
    }
    if (n.origin === "reference") html += `<div class="cat-actions"><button type="button" class="cat-link" data-ref="">${h(tr("wh.prop.none"))}</button></div>`;
    return html + "</section>";
  }
  async function chooseReference(n, refId) {
    const r = await call("update", { kind: n.kind, code: n.code, changes: { reference_id: refId }, lang: lang(), _pid: pidOf(n) });
    if (!r) return;
    if (!r.ok) { showDetailError(errText(r)); return; }
    const c = ((n.proposal && n.proposal.candidates) || []).find((x) => x.id === refId);
    await afterChange(keyOf(r.node), refId ? tr("wh.prop.chosen.msg", { name: refName(c) || refId }) : tr("wh.prop.unset.msg"), false);
  }

  // ---- identification of functions / locations from the 3D scene ----------------------------------
  // identification from the 3D scene: every identified object by domain -- System (locations, functions),
  // Electric, Mechanic -- with its justification; the proposal is pre-selected (new items), the person
  // validates the selection (multiple selection: group boxes, Shift+click ranges, filter, row click)
  const ID_KINDS = { electric: ["equipment", "terminal_strip", "terminal", "connector", "cable", "wire"], mechanic: ["rail", "mounting_plate", "duct"],
    accessory: ["accessory"],  // Accessory: a domain at the level of Mechanic (user request 2026-11-05)
    electromech: ["electromech"] };  // Electromechanical: a domain at the level of Electric (user request 2026-12-01)
  // the analysis of the digital twin is shown in the main page, in place of the cards (not in a pop-up: user
  // request 2026-11-12); "Close" goes back to the functions / locations
  let idRun = 0;
  function closeIdentify() {
    const p = $("wh-analysis");
    if (!p || p.hidden) return;
    idRun++;
    p.hidden = true; p.innerHTML = "";
    view.classList.remove("wh-analysing");
  }
  const idHead = () => `<div class="wh-id-phead"><h3 id="wh-id-ptitle">${h(tr("wh.id.title"))}</h3>
      <button type="button" class="cat-close" id="wh-id-close" title="${h(tr("wh.id.close"))}" aria-label="${h(tr("wh.id.close"))}">×</button></div>`;
  async function openIdentify(norms) {  // norms: the standards chosen in the page (undefined: those of the last analysis)
    if (!wh.projectId || wh.busy) return;
    if (!Array.isArray(norms)) norms = undefined;  // a click event
    const panel = $("wh-analysis"), run = ++idRun, pid = wh.projectId;
    panel.hidden = false;
    view.classList.add("wh-analysing");
    panel.innerHTML = idHead() + `<p class="hint" id="wh-id-body">${h(tr("wh.id.loading"))}</p>`;
    panel.querySelector("#wh-id-close").onclick = closeIdentify;
    panel.scrollIntoView({ block: "start" });
    const r = await postJSON(`/warehouse/projects/${encodeURIComponent(pid)}/identify`, norms ? { lang: lang(), norms } : { lang: lang() });
    if (run !== idRun || pid !== wh.projectId) return;  // closed or started again meanwhile
    if (!r || !r.ok) {
      panel.querySelector("#wh-id-body").outerHTML = `<div class="cat-msg err">${h(r && r.errors && r.errors[0] && r.errors[0].code === "NOT_FOUND" ? tr("wh.id.noscene") : errText(r))}</div>`;
      return;
    }
    const items = r.items || [], objs = r.objects || [];
    const byKey = new Map([...items, ...objs].map((i) => [i.key, i]));
    const proposed = (it) => it.status === "new";        // the proposal: what is new
    const locked = (it) => it.status === "linked";       // nothing to do
    const old = (it) => it.status !== "new";             // existing / linked / validated
    const why = (it) => (isFr() ? it.justification : it.justification_en || it.justification) || "";
    // hierarchical location (EtapX Admin rules): "Included in" for a location, "Mounted on" for an object; each one
    // can be changed by hand (saved at once, the manual choice wins over the rules)
    const locCodes = [...new Set(items.filter((i) => i.kind === "location").map((i) => i.code))].sort();
    const viaB = (v) => (v ? `<span class="cat-badge none wh-id-via" data-via="${h(v)}">${h(tr("wh.id.via." + v))}</span>` : "");
    const inLine = (it) => `<div class="wh-id-hier"><label>${h(tr("wh.id.in"))} <select class="wh-id-in" data-code="${h(it.code)}">
        <option value="">${h(tr("wh.id.in.none"))}</option>${locCodes.filter((c) => c !== it.code).map((c) => `<option value="${h(c)}"${c === it.parent ? " selected" : ""}>${h(c)}</option>`).join("")}</select></label>${viaB(it.parent_via)}</div>`;
    const onLine = (it) => (it.deduced ? "" : `<div class="wh-id-hier"><label>${h(tr("wh.id.on"))} <input class="wh-id-on wh-code" list="wh-id-supports" data-key="${h(it.key)}" maxlength="200"
        value="${h(it.mounted_on || "")}" placeholder="—"></label>${viaB(it.mounted_via)}</div>`);
    const sysRow = (it) => {
      const st = it.status === "new" ? "" : `<span class="cat-badge none">${h(tr(it.status === "linked" ? "wh.id.st.linked" : "wh.id.st.exists"))}</span>`;
      const cands = it.kind === "plant" && it.origin !== "reference" && it.candidates.length
        ? `<small class="wh-id-cands">${h(tr("wh.id.cands"))} : ${it.candidates.slice(0, 3).map((c) => `${h(refName(c))} (${Math.round(c.score * 100)} %)`).join(", ")}</small>` : "";
      const lbl = isFr() ? it.label : it.label_en || it.label;
      return `<input type="text" class="wh-id-code wh-code" maxlength="100" value="${h(it.code)}"${it.status === "new" ? "" : " readonly"} aria-label="${h(tr("wh.f.code"))}">
          <strong>${h(lbl)}</strong>${it.kind === "plant" && it.status === "new" ? originBadge(it) : ""}${st}</div>
          <small>${h([(it.objects || []).length > 1 ? tr("wh.id.objs", { n: it.objects.length, list: it.objects.slice(0, 3).map((o) => o.name).join(", ") + (it.objects.length > 3 ? "…" : "") })
            : it.object ? tr("wh.id.obj", { name: it.object.name }) : "", it.location ? tr("wh.id.loc", { code: it.location }) : ""].filter(Boolean).join(" · "))}</small>${cands}${
          it.chosen_from ? `<small class="wh-id-chosen">${h(tr("wh.id.chosen", { from: it.chosen_from, code: it.code }))}</small>` : ""}${
          it.kind === "location" ? inLine(it) : ""}${
          locked(it) ? "" : `<div class="wh-id-assoc-line"><label class="wh-id-assoc-lbl" title="${h(tr("wh.id.assoc.tip"))}">${h(tr("wh.id.assoc"))}
            <select class="wh-id-assoc" data-kind="${h(it.kind)}"><option value="">${h(tr("wh.id.assoc.prop", { code: it.code }))}</option></select></label>
            <span class="cat-badge wh-id-assoc-done" hidden></span></div>`}`;
    };
    // a terminal strip deduced from its terminals (EtapX Admin, Terminal rule): its terminals instead of an object
    const stripTerms = (it) => tr("wh.id.strip.terms", { n: it.terminals.length, list: it.terminals.slice(0, 4).map((t) => t.name).join(", ") + (it.terminals.length > 4 ? "…" : "") });
    const objRow = (it) => `${it.code ? `<code class="wh-id-tag">${h(it.code)}</code>` : ""}<strong>${h(it.deduced ? stripTerms(it) : it.members ? tr("wh.id.members", { n: it.members.length, list: it.members.slice(0, 4).map((x) => x.name).join(", ") + (it.members.length > 4 ? "…" : "") }) : it.object.name)}</strong>
          <span class="cat-badge wh-id-rule" title="${h(it.deduced ? it.rule : it.rule ? "" : tr("wh.id.rule.def"))}">${h(it.deduced ? tr("wh.id.strip.rule") : it.rule || tr("wh.id.rule.def"))}</span>${
          it.status === "validated" ? `<span class="cat-badge none">${h(tr("wh.id.st.validated"))}</span>` : ""}</div>
          <small>${h([it.function ? tr("wh.id.fn", { code: it.function }) : "", it.location ? tr("wh.id.loc", { code: it.location }) : ""].filter(Boolean).join(" · "))}</small>${onLine(it)}`;
    const row = (it) => `<li class="wh-id-row${old(it) ? " old" : ""}" data-key="${h(it.key)}">
        <input type="checkbox" class="wh-id-check" aria-label="${h(it.code || (it.object && it.object.name) || it.key)}"${proposed(it) ? " checked" : ""}${locked(it) ? " disabled" : ""}>
        <div class="wh-id-main"><div class="wh-id-line">${it.domain ? objRow(it) : sysRow(it)}
          <details class="wh-id-why"><summary>${h(tr("wh.id.why"))}</summary><p>${h(why(it))}</p></details>
        </div></li>`;
    // domains -> groups -> rows
    const doms = [
      { id: "system", groups: [{ id: "locs", title: tr("wh.id.locs"), rows: items.filter((i) => i.kind === "location") },
        { id: "fns", title: tr("wh.id.fns"), rows: items.filter((i) => i.kind === "plant") }] },
      ...["electric", "electromech", "mechanic", "accessory"].map((d) => {
        const mine = objs.filter((o) => o.domain === d), kinds = [...ID_KINDS[d], ...new Set(mine.map((o) => o.kind).filter((k) => !ID_KINDS[d].includes(k)))];
        // + the sub-categories of the organisation (EtapX Admin): their own name
        const sub = ((r.kinds || {})[d] || []), subName = (k) => (((sub.find((x) => x.id === k) || {}).names || {})[(typeof PREFS !== "undefined" && PREFS.lang) || "fr"] || (sub.find((x) => x.id === k) || {}).label || (mine.find((o) => o.kind === k && o.label) || {}).label || k);
        return { id: d, groups: kinds.map((k) => ({ id: `${d}-${k}`, title: tr(`wh.id.k.${k}`) === `wh.id.k.${k}` ? subName(k) : tr(`wh.id.k.${k}`), rows: mine.filter((o) => o.kind === k) })).filter((g) => g.rows.length) };
      })];
    const total = items.length + objs.length;
    // a group: its box selects its visible items, its title folds it (groups of more than 150 items start folded)
    const grp = (g) => `<div class="wh-id-grp${g.rows.length > 150 ? " folded" : ""}" data-g="${h(g.id)}">
        <div class="wh-id-gh"><input type="checkbox" class="wh-id-gchk" aria-label="${h(tr("wh.id.selgrp", { name: g.title }))}">
          <button type="button" class="wh-id-gfold" aria-expanded="${g.rows.length <= 150}" aria-controls="wh-id-${h(g.id)}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 4l4 4-4 4"/></svg><span class="wh-id-gt">${h(g.title)}</span></button>
          <em class="wh-id-gn"></em></div>
        <ul class="wh-id-list" id="wh-id-${h(g.id)}">${g.rows.map(row).join("")}</ul></div>`;
    const dom = (d) => {
      const n = d.groups.reduce((a, g) => a + g.rows.length, 0);
      return `<section class="wh-id-dom" data-dom="${d.id}"><h4><input type="checkbox" class="wh-id-dchk" aria-label="${h(tr("wh.id.selgrp", { name: tr(`wh.id.dom.${d.id}`) }))}"${n ? "" : " disabled"}>
        <span>${h(tr(`wh.id.dom.${d.id}`))}</span> <em class="wh-id-dn">${n}</em><small>${h(tr(`wh.id.dom.${d.id}.sub`))}</small></h4>
        ${n ? d.groups.filter((g) => g.rows.length).map(grp).join("") : `<p class="hint wh-id-domnone">${h(tr("wh.id.domnone"))}</p>`}</section>`;
    };
    const sc = r.scene && r.scene.model ? r.scene.model.name : "";
    const rs = r.rules || {};  // the rules used: the environment's (EtapX Admin) or the default ones (3DInsight texts)
    const srcTxt = rs.source === "environment" ? tr("in.cls.src.env", { env: rs.env_code || rs.env_name || "", n: rs.count || 0 }) : tr("in.cls.src.def");
    // the standards of the analysis, by trade (scene_norms.py), and the conformity of the model with them
    const ns = r.norms || { selected: [], catalog: { trades: [] } }, sel = new Set(ns.selected || []);
    const codes = ns.catalog.trades.flatMap((t) => t.norms).filter((n) => sel.has(n.id)).map((n) => n.code);
    // per standard of the analysis: its deviations and a flag -- red: warnings, green: none (information only does not
    // fail it), grey: nothing it asks can be read in the 3D model (user request 2026-12-10)
    const perNorm = {};
    for (const f of (r.conformity && r.conformity.findings) || []) for (const c of f.norms || []) {
      const p = perNorm[c] || (perNorm[c] = { e: 0, w: 0, i: 0 });
      if (f.severity === "error") p.e++; else if (f.severity === "warning") p.w++; else p.i++;
    }
    // per standard: a status (red: not respected, green: respected = no warning; grey: nothing of it readable in the
    // 3D model), its warnings in orange and its information in blue (user request 2026-12-10)
    const flag = (n) => {
      if (!sel.has(n.id) || !r.conformity) return "";
      // red only for an error (not respected); warnings alone: orange (respected, to check) -- user 2026-12-10
      const p = perNorm[n.code] || { e: 0, w: 0, i: 0 };
      const st = p.e ? "ko" : p.w ? "warn" : n.checks.length ? "ok" : "na";
      const tip = st === "na" ? tr("wh.id.nflag.na") : tr("wh.id.nflag." + st, { e: p.e, w: p.w, i: p.i });
      return `<span class="wh-id-nflag" title="${h(tip)}" aria-label="${h(tip)}">${st === "warn" || (st === "ok" && p.i) ? "" : `<i class="wh-id-nst ${st}">${st === "ko" ? "✖" : st === "ok" ? "✔" : "—"}</i>`}${
        p.w ? `<i class="wh-id-nc w">⚠ ${p.w}</i>` : ""}${p.i ? `<i class="wh-id-nc i">ℹ ${p.i}</i>` : ""}</span>`;
    };
    // the general status: red as soon as one standard has a warning, else green
    const gst = !r.conformity ? "" : (() => {
      const fs = r.conformity.findings, st = fs.some((f) => f.severity === "error") ? "ko" : fs.some((f) => f.severity === "warning") ? "warn" : "ok";
      return `<span class="wh-id-gst ${st}">${st === "ko" ? "✖" : st === "warn" ? "!" : "✔"} ${h(tr("wh.id.gst." + st))}</span>`;
    })();
    const normsHtml = `<details class="wh-id-norms"${sel.size ? "" : " open"}><summary>${h(tr("wh.id.norms"))} ${gst}<span class="wh-id-ncodes"> : <b>${h(codes.join(", ") || tr("wh.id.norms.none"))}</b></span></summary>
        <p class="hint">${h(tr("wh.id.norms.help"))}</p><div class="wh-id-ngrid">${ns.catalog.trades.map((t) => `<fieldset><legend>${h(t.name)}</legend>${t.norms.map((n) =>
          `<label title="${h([...n.checks, n.out_of_model].filter(Boolean).join(" · "))}"><input type="checkbox" data-norm="${h(n.id)}"${sel.has(n.id) ? " checked" : ""}> <b>${h(n.code)}</b> <span>${h(n.title)}</span>${flag(n)}</label>`).join("")}</fieldset>`).join("")}</div>
        <button type="button" id="wh-id-norms-run">${h(tr("wh.id.norms.run"))}</button></details>`;
    const cf = r.conformity, cfMsg = (f) => (isFr() ? f.message : f.message_en || f.message);
    const confHtml = !cf ? `<p class="hint wh-id-conf-off">${h(tr("wh.id.conf.off"))}</p>` : (() => {
      const groups = new Map();
      for (const f of cf.findings) { if (!groups.has(f.check)) groups.set(f.check, []); groups.get(f.check).push(f); }
      const ico = (sv) => `<span class="wh-id-sev ${sv}" title="${h(tr(sv === "warning" ? "wh.id.conf.w" : "wh.id.conf.i"))}">${sv === "warning" ? "⚠" : "ℹ"}</span>`;
      // a section of its own (folds like the standards above), its findings filtered by severity (user request 2026-12-10)
      const nW = cf.counts.warning || 0, nI = cf.counts.info || 0;
      const chip = (sv, n) => `<label class="wh-id-cf ${sv}"><input type="checkbox" data-cf="${sv}" checked${n ? "" : " disabled"}> ${ico(sv)} ${h(tr(sv === "warning" ? "wh.id.conf.fw" : "wh.id.conf.fi", { n }))}</label>`;
      return `<details class="wh-id-conf" open><summary><b>${h(tr("wh.id.conf"))}</b> <em>${h(tr("wh.id.conf.counts", { w: nW, i: nI }))}</em></summary>
        <p class="hint">${h(tr("wh.id.conf.nonblock"))} ${h(tr("wh.id.conf.disclaimer"))}</p>
        <p><button type="button" id="wh-id-report">📄 ${h(tr("wh.rep"))}</button></p>
        ${cf.findings.length ? `<div class="wh-id-cfbar" role="group" aria-label="${h(tr("wh.id.conf"))}">${chip("warning", nW)}${chip("info", nI)}</div>
          <p class="hint wh-id-cfnone" hidden>${h(tr("wh.id.conf.fnone"))}</p>` +
          [...groups.entries()].map(([k, fs]) => `<details class="wh-id-cgrp"${fs.some((f) => f.severity === "warning") ? " open" : ""}><summary>${ico(fs.some((f) => f.severity === "warning") ? "warning" : "info")}
            <b>${h(isFr() ? fs[0].title : fs[0].title_en || fs[0].title)}</b> <small>${h(fs[0].norms.join(", "))}</small> <em class="wh-id-cgn">${fs.length}</em></summary>
            <ul>${fs.slice(0, 200).map((f) => `<li data-sev="${h(f.severity)}">${ico(f.severity)} ${h(cfMsg(f))}</li>`).join("")}</ul></details>`).join("")
          : `<div class="cat-msg ok">${h(tr("wh.id.conf.ok"))}</div>`}
        ${(cf.out_of_model || []).map((o) => `<p class="hint wh-id-out"><b>${h(o.code)}</b> — ${h(tr("wh.id.conf.out"))} : ${h(isFr() ? o.message : o.message_en || o.message)}</p>`).join("")}</details>`;
    })();
    const body = `<p class="cat-sub">${h(tr("wh.id.intro", { name: sc, pct: Math.round((r.threshold || 0.85) * 100) }))}</p>` +
      `<p class="hint in-id-src${rs.source === "environment" ? " env" : ""}">${h(srcTxt)}</p>` + normsHtml + confHtml +
      (total ? `<div class="wh-id-bar" role="toolbar">
          <input type="search" id="wh-id-q" placeholder="${h(tr("wh.id.q"))}" aria-label="${h(tr("wh.id.q"))}" title="${h(tr("wh.id.q.tip"))}" autocomplete="off" spellcheck="false">
          <button type="button" data-id-act="all">${h(tr("wh.id.all"))}</button><button type="button" data-id-act="none">${h(tr("wh.id.clear"))}</button>
          <button type="button" data-id-act="prop">${h(tr("wh.id.prop"))}</button>
          ${(() => {  // the number of items it hides; disabled when everything is new (nothing to hide)
            const nOld = [...items, ...objs].filter(old).length;
            return `<label class="wh-id-hide" title="${h(tr(nOld ? "wh.id.hideold.n" : "wh.id.hideold.none", { n: nOld }))}"><input type="checkbox" id="wh-id-hideold"${nOld ? "" : " disabled"}> ${h(tr("wh.id.hideold"))} (${nOld})</label>`;
          })()}
          <span class="wh-id-count" id="wh-id-count" aria-live="polite"></span></div>
        <p class="hint wh-id-tip">${h(tr("wh.id.tip"))}</p>
        <div class="cat-msg info" id="wh-id-nomatch" hidden>${h(tr("wh.id.nomatch"))}</div>
        ${doms.map(dom).join("")}`
        : `<div class="cat-msg info">${h(tr("wh.id.none"))}</div>`) +
      ((r.unrecognized || []).length ? `<p class="hint wh-id-unrec">${h(tr("wh.id.unrec", { list: r.unrecognized.slice(0, 20).join(", ") + (r.unrecognized.length > 20 ? "…" : "") }))}</p>` : "");
    const onApply = [...items, ...objs].some((i) => !locked(i)) ? async (b) => {
      const keys = [], codes = {};
      b.querySelectorAll(".wh-id-row").forEach((li) => {
        const cb = li.querySelector(".wh-id-check");
        if (!cb.checked || cb.disabled) return;
        keys.push(li.dataset.key);
        const it = byKey.get(li.dataset.key), ci = li.querySelector(".wh-id-code");
        const v = ci ? ci.value.trim() : "";
        if (it && !it.domain && v && v !== it.code) codes[it.key] = v;
      });
      if (!keys.length) return tr("wh.id.nosel");
      const r2 = await call("/identify/apply", { keys, codes, lang: lang() });
      if (!r2 || !r2.ok) return errText(r2);
      await afterChange(null, tr("wh.id.done2", { c: r2.created.length, u: r2.updated.length, v: (r2.validated || []).length }), false);
      { const sc = scene(); if (sc && sc.model) window.dispatchEvent(new CustomEvent("electra:model-changed", { detail: { model_id: sc.model.id, from: "model" } })); }  // 3DInsight reads the model again
      return null;
    } : null;
    panel.innerHTML = idHead() + body + `<div class="cat-msg err" id="wh-id-error" hidden></div>
      <div class="wh-id-actions"><button type="button" id="wh-id-close2">${h(tr("wh.id.back"))}</button>
        ${onApply ? `<button type="button" class="primary" id="wh-id-ok">${h(tr("wh.id.apply"))}</button>` : ""}</div>`;
    const m = panel;
    m.querySelector("#wh-id-close").onclick = closeIdentify;
    m.querySelector("#wh-id-close2").onclick = closeIdentify;
    const ok = m.querySelector("#wh-id-ok");
    if (ok) ok.onclick = async () => {
      const err = m.querySelector("#wh-id-error");
      ok.disabled = true; err.hidden = true;
      const e = await onApply(m);
      if (e) { err.textContent = e; err.hidden = false; ok.disabled = false; return; }
      openIdentify();  // the analysis again: the statuses of what was just validated
    };
    m._byKey = byKey;
    // the supports one can choose for "Mounted on": the objects and the locations of the analysis
    const dl = document.createElement("datalist");
    dl.id = "wh-id-supports";
    dl.innerHTML = [...new Set([...objs.filter((o) => !o.deduced).map((o) => o.code || o.name), ...locCodes])].slice(0, 3000)
      .map((v) => `<option value="${h(v)}"></option>`).join("");
    m.appendChild(dl);
    const saveHier = async (el, body) => {
      const r3 = await call("/identify/apply", { keys: [], hierarchy: body, lang: lang() });
      const wrap = el.closest(".wh-id-hier");
      let b = wrap.querySelector(".wh-id-via");
      if (!b) { b = document.createElement("span"); b.className = "cat-badge none wh-id-via"; wrap.appendChild(b); }
      if (r3 && r3.ok) { b.dataset.via = "manual"; b.textContent = tr("wh.id.via.manual"); } else { b.textContent = errText(r3); }
    };
    m.querySelectorAll(".wh-id-in").forEach((sel) => { sel.addEventListener("click", (e) => e.stopPropagation());
      sel.addEventListener("change", () => saveHier(sel, { contains: { [sel.dataset.code]: sel.value } })); });
    m.querySelectorAll(".wh-id-on").forEach((inp) => { inp.addEventListener("click", (e) => e.stopPropagation());
      inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); inp.blur(); } });
      inp.addEventListener("change", () => saveHier(inp, { mounted: { [inp.dataset.key]: inp.value.trim() } })); });
    const nr = m.querySelector("#wh-id-norms-run");
    if (nr) nr.onclick = () => openIdentify([...m.querySelectorAll("[data-norm]:checked")].map((x) => x.dataset.norm));
    const cfBar = m.querySelector(".wh-id-cfbar");
    if (cfBar) cfBar.addEventListener("change", () => {  // conformity: show the warnings and / or the information
      const on = new Set([...cfBar.querySelectorAll("[data-cf]:checked")].map((x) => x.dataset.cf));
      let any = false;
      m.querySelectorAll(".wh-id-cgrp").forEach((g) => {
        const lis = [...g.querySelectorAll("li[data-sev]")];
        lis.forEach((li) => { li.hidden = !on.has(li.dataset.sev); });
        const n = lis.filter((li) => !li.hidden).length;
        g.hidden = !n;
        g.querySelector(".wh-id-cgn").textContent = n;
        any = any || !!n;
      });
      m.querySelector(".wh-id-cfnone").hidden = any;
    });
    if (total) wireIdentify(m, total);
  }
  function wireIdentify(m, total) {
    const rows = [...m.querySelectorAll(".wh-id-row")];
    const okBtn = m.querySelector("#wh-id-ok");
    let last = null;  // the last row clicked: Shift+click selects the range from it
    const visible = (li) => !li.hidden && !li.closest(".wh-id-grp").hidden;
    const fold1 = (g, on) => { g.classList.toggle("folded", on); g.querySelector(".wh-id-gfold").setAttribute("aria-expanded", String(!on)); };
    const enabled = (li) => !li.querySelector(".wh-id-check").disabled;
    const setRows = (list, on) => list.forEach((li) => { if (enabled(li)) li.querySelector(".wh-id-check").checked = on; });
    const sync = () => {  // counters and tri-state boxes of the groups and domains
      let n = 0;
      for (const li of rows) { const on = li.querySelector(".wh-id-check").checked; li.classList.toggle("on", on); if (on) n++; }
      const tri = (box, list) => {
        const en = list.filter((li) => visible(li) && enabled(li)), on = en.filter((li) => li.querySelector(".wh-id-check").checked).length;
        box.checked = !!en.length && on === en.length;
        box.indeterminate = on > 0 && on < en.length;
        box.disabled = !en.length;
        return on;
      };
      m.querySelectorAll(".wh-id-grp").forEach((g) => {
        const list = [...g.querySelectorAll(".wh-id-row")];
        tri(g.querySelector(".wh-id-gchk"), list);
        g.querySelector(".wh-id-gn").textContent = `${list.filter((li) => li.querySelector(".wh-id-check").checked).length} / ${list.filter(visible).length}`;
      });
      m.querySelectorAll(".wh-id-dom").forEach((d) => { const b = d.querySelector(".wh-id-dchk"); if (b) tri(b, [...d.querySelectorAll(".wh-id-row")]); });
      // the rows shown (filter / hidden items) besides the selection, which counts the hidden rows still ticked too
      const shown = rows.filter(visible).length;
      m.querySelector("#wh-id-count").textContent = (shown < total ? tr("wh.id.shown", { s: shown }) + " · " : "") + tr("wh.id.sel", { n, t: total });
      if (okBtn) { okBtn.textContent = tr("wh.id.validate", { n }); okBtn.disabled = !n; }
    };
    const filter = () => {
      const q = fold(m.querySelector("#wh-id-q").value.trim()), hide = m.querySelector("#wh-id-hideold").checked;
      let any = false;
      for (const li of rows) {
        // the row's text (code, name, 3D object, rule, why) and the titles of its group and domain ("Locations",
        // "Electric"…: the whole group) -- user request 2026-12-10
        const ctx = (sel, inner) => { const e = li.closest(sel); return e ? (e.querySelector(inner) || {}).textContent || "" : ""; };
        const show = (!hide || !li.classList.contains("old")) && (!q || fold(li.querySelector(".wh-id-line").textContent + " " + li.querySelector(".wh-id-why p").textContent + " " + ((li.querySelector(".wh-id-code") || {}).value || "")
          + " " + ctx(".wh-id-grp", ".wh-id-gt") + " " + ctx(".wh-id-dom", "h4 > span")).includes(q));
        li.hidden = !show;
        any = any || show;
      }
      m.querySelectorAll(".wh-id-grp").forEach((g) => {
        const has = [...g.querySelectorAll(".wh-id-row")].some((li) => !li.hidden);
        g.hidden = !has;
        if (q && has) fold1(g, false);
      });
      m.querySelector("#wh-id-nomatch").hidden = any;
      sync();
    };
    m.querySelector(".wh-id-bar").addEventListener("click", (e) => {
      const b = e.target.closest("[data-id-act]");
      if (!b) return;
      const act = b.dataset.idAct;
      if (act === "prop") rows.forEach((li) => { if (enabled(li)) li.querySelector(".wh-id-check").checked = byStatusNew(li); });
      else setRows(rows.filter(visible), act === "all");
      sync();
    });
    const byStatusNew = (li) => !li.classList.contains("old");
    m.querySelector("#wh-id-q").addEventListener("input", filter);
    m.querySelector("#wh-id-q").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); } });
    m.querySelector("#wh-id-hideold").addEventListener("change", filter);
    m.addEventListener("click", (e) => {
      const fb = e.target.closest(".wh-id-gfold");
      if (fb) { const g = fb.closest(".wh-id-grp"); fold1(g, !g.classList.contains("folded")); return; }
      const gb = e.target.closest(".wh-id-gchk, .wh-id-dchk");
      if (gb) {  // a group / domain box: every visible item of it (the box does not fold the group)
        e.stopPropagation();
        const scope = gb.classList.contains("wh-id-gchk") ? gb.closest(".wh-id-grp") : gb.closest(".wh-id-dom");
        setRows([...scope.querySelectorAll(".wh-id-row")].filter(visible), gb.checked);
        sync();
        return;
      }
      const li = e.target.closest(".wh-id-row");
      if (!li || e.target.closest("summary, details p, input[type=text], a, button, select, .wh-id-assoc-line")) return;
      if (String(window.getSelection ? window.getSelection() : "") && !e.shiftKey && e.target !== li.querySelector(".wh-id-check")) return;  // selecting text
      const cb = li.querySelector(".wh-id-check");
      if (cb.disabled) return;
      if (e.target !== cb) cb.checked = !cb.checked;  // a click on the row toggles it
      if (e.shiftKey && last && last !== li) {  // Shift+click: the range takes the state of the clicked row
        const vis = rows.filter((x) => visible(x) && !x.closest(".wh-id-grp").classList.contains("folded")), a = vis.indexOf(last), b = vis.indexOf(li);
        if (a >= 0 && b >= 0) setRows(vis.slice(Math.min(a, b), Math.max(a, b) + 1), cb.checked);
        window.getSelection && window.getSelection().removeAllRanges();
      }
      last = li;
      sync();
    });
    m.addEventListener("mousedown", (e) => { if (e.shiftKey && e.target.closest(".wh-id-row")) e.preventDefault(); });  // no text selection
    // "Associate with…": the codes known for that kind -- existing in the project, proposed by this analysis --
    // built when the list is opened (a few hundred rows x a few hundred codes would be heavy up front)
    const byKey = m._byKey, known = {};
    const knownOf = (kind) => known[kind] || (known[kind] = {
      existing: [...new Set(listOf(kind).filter((n) => isOwn(n)).map((n) => n.code))].sort((a, b) => a.localeCompare(b)),
      proposed: [...new Set(rows.map((li) => byKey.get(li.dataset.key)).filter((it) => it && !it.domain && it.kind === kind).map((it) => it.code))].sort((a, b) => a.localeCompare(b)),
    });
    const fill = (sel) => {
      if (sel.dataset.filled) return;
      const it = byKey.get(sel.closest(".wh-id-row").dataset.key), k = knownOf(it.kind);
      const opt = (c) => `<option value="${h(c)}">${h(c)}</option>`;
      const ex = k.existing.filter((c) => c !== it.code), pr = k.proposed.filter((c) => c !== it.code && !k.existing.includes(c));
      sel.insertAdjacentHTML("beforeend", (it.chosen_from ? `<option value="${h(it.chosen_from)}">${h(tr("wh.id.assoc.back", { code: it.chosen_from }))}</option>` : "") +
        (ex.length ? `<optgroup label="${h(tr("wh.id.assoc.existing"))}">${ex.map(opt).join("")}</optgroup>` : "") +
        (pr.length ? `<optgroup label="${h(tr("wh.id.assoc.others"))}">${pr.map(opt).join("")}</optgroup>` : "") +
        `<option value="__other">${h(tr("wh.id.assoc.other"))}</option>`);
      sel.dataset.filled = "1";
    };
    const mark1 = (li) => {
      const it = byKey.get(li.dataset.key), code = li.querySelector(".wh-id-code"), done = li.querySelector(".wh-id-assoc-done");
      const changed = code.value.trim() !== it.code;
      li.classList.toggle("changed", changed);
      if (done) { done.hidden = !changed; done.textContent = changed ? tr("wh.id.assoc.done", { code: code.value.trim() }) : ""; }
      return changed;
    };
    m.querySelectorAll(".wh-id-assoc").forEach((sel) => {
      ["focus", "mousedown", "keydown"].forEach((ev) => sel.addEventListener(ev, () => fill(sel)));
      sel.addEventListener("change", () => {
        const li = sel.closest(".wh-id-row"), it = byKey.get(li.dataset.key), code = li.querySelector(".wh-id-code");
        if (sel.value === "__other") {  // a code typed by the person
          code.readOnly = false;
          code.focus();
          code.select();
        } else {
          code.value = sel.value || it.code;
          code.readOnly = it.status !== "new" && !sel.value;
        }
        if (mark1(li)) li.querySelector(".wh-id-check").checked = true;
        sync();
      });
    });
    m.querySelectorAll(".wh-id-row .wh-id-code").forEach((inp) => inp.addEventListener("input", () => mark1(inp.closest(".wh-id-row"))));
    sync();
  }

  // ---- writes ------------------------------------------------------------------------------------
  // body._pid: the project the change applies to -- a sub-project for its own records, edited from the parent
  // (user request 2026-11-10); default: the current project
  async function call(op, body) {
    if (wh.busy) return null;
    wh.busy = true;
    const path = op.startsWith("/") ? op : `/locations/${op}`;  // "/identify/apply": identification from the 3D scene
    const { _pid, ...data } = body || {};
    try { return await postJSON(`/warehouse/projects/${encodeURIComponent(_pid || wh.projectId)}${path}`, data); }
    finally { wh.busy = false; }
  }
  const countsOf = (msg) => { const m = /(\d+) element\(s\) and (\d+) folio/.exec(msg || ""); return m ? { d: +m[1], f: +m[2] } : { d: 0, f: 0 }; };
  async function afterChange(sel, msg, schematicChanged) {
    wh.sel = sel;
    wh.members = null;
    await Promise.all([loadLocs(), schematicChanged ? loadTree() : loadMembers()]);
    if (sel && findNode(sel)) wh.detailMsg = msg ? { kind: "ok", text: msg } : null;
    else wh.msg = msg ? { kind: "ok", text: msg } : null;
    render();
  }
  function showDetailError(text) {
    wh.detailMsg = { kind: "err", text };
    const box = $("wh-result");
    if (box) box.innerHTML = `<div class="cat-msg err">${h(text)}</div>`;
  }
  // ---- edit (modal): code, label, description, 3D object, reference function -------------------
  async function loadRefs() {
    if (wh.refs) return wh.refs;
    try {
      const r = await getJSON("/library");
      const fams = {};
      for (const f of r.families || []) fams[f.id] = f;
      wh.refs = { fams, list: (r.functions || []).filter((f) => f.kind === "reference") };
    } catch (e) { wh.refs = { fams: {}, list: [] }; }
    return wh.refs;
  }
  function refOptions(n, refs) {
    const cur = n.reference_id || "";
    const opt = (f) => `<option value="${h(f.id)}"${f.id === cur ? " selected" : ""}>${h(refName(f))}</option>`;
    const proposed = ((n.proposal && n.proposal.candidates) || []).filter((c) => refs.list.some((f) => f.id === c.id));
    let html = `<option value=""${cur ? "" : " selected"}>${h(tr("wh.f.ref.none"))}</option>`;
    if (proposed.length) {
      html += `<optgroup label="${h(tr("wh.f.ref.proposed"))}">${proposed.map((c) =>
        `<option value="${h(c.id)}"${c.id === cur ? " selected" : ""}>${h(refName(c))} (${Math.round(c.score * 100)} %)</option>`).join("")}</optgroup>`;
    }
    const by = {};
    for (const f of refs.list) if (!proposed.some((c) => c.id === f.id)) (by[f.family] = by[f.family] || []).push(f);
    for (const [fam, fs] of Object.entries(by)) {
      const fm = refs.fams[fam];
      html += `<optgroup label="${h(fm ? (isFr() ? fm.name : fm.name_en || fm.name) : fam)}">${fs.map(opt).join("")}</optgroup>`;
    }
    return html;
  }
  async function openEditModal(n) {
    const isLoc = n.kind === "location", sc = isOwn(n) ? scene() : null;  // a sub-project's record: not the objects of this scene
    const refs = isLoc ? null : await loadRefs();
    modal(tr(isLoc ? "wh.edit.loc" : "wh.edit.plant", { code: n.code }), `${subNote(n)}
      <label>${h(tr("wh.f.code"))}<input type="text" id="wh-e-code" maxlength="100" value="${h(n.code)}"></label>
      ${n.devices || n.folios ? `<p class="hint wh-e-hint">${h(tr("wh.f.code.hint"))}</p>` : ""}
      <label>${h(tr("wh.f.label"))}<input type="text" id="wh-e-label" maxlength="200" value="${h(n.label)}"></label>
      <label>${h(tr("wh.f.desc"))}<textarea id="wh-e-desc" rows="3">${h(n.description)}</textarea></label>
      ${sc ? `<label>${h(tr("wh.f.object"))}<select id="wh-e-object">${objectOptions(n.scene_node)}</select></label>` : ""}
      ${refs ? `<label>${h(tr("wh.f.ref"))}<select id="wh-e-ref">${refOptions(n, refs)}</select></label>
        <p class="hint wh-e-hint">${h(tr("wh.f.ref.hint"))}</p>` : ""}`,
    async (bd) => {
      const changes = {};
      const code = bd.querySelector("#wh-e-code").value.trim();
      if (!code) return tr("wh.f.code") + " ?";
      if (code !== n.code) changes.code = code;
      if (bd.querySelector("#wh-e-label").value !== (n.label || "")) changes.label = bd.querySelector("#wh-e-label").value;
      if (bd.querySelector("#wh-e-desc").value !== (n.description || "")) changes.description = bd.querySelector("#wh-e-desc").value;
      const ob = bd.querySelector("#wh-e-object");
      if (ob && ob.value !== (n.scene_node || "")) changes.scene_node = ob.value;
      const rf = bd.querySelector("#wh-e-ref");
      if (rf && rf.value !== (n.reference_id || "") && (rf.value || n.origin === "reference")) changes.reference_id = rf.value;
      if (!Object.keys(changes).length && n.declared) { wh.detailMsg = { kind: "ok", text: tr("wh.saved") }; renderDetail(); return null; }
      return runUpdate({ kind: n.kind, code: n.code, changes, lang: lang(), _pid: pidOf(n) });
    }, tr("wh.save"));
  }
  // returns an error text (shown in the modal), null (done: the modal closes) or false (another modal took over)
  async function runUpdate(body) {
    const r = await call("update", body);
    if (!r) return null;
    if (!r.ok && r.errors[0].code === "APPROVAL_REQUIRED") {
      const c = countsOf(r.errors[0].message);
      modal(tr("wh.confirm.title"), `<p class="cat-sub">${h(tr("wh.confirm.rename", { d: c.d, f: c.f, code: body.code }))}</p>`,
        async () => {
          const r2 = await call("update", { ...body, confirm: true });
          if (!r2 || !r2.ok) return errText(r2);
          await afterChange(keyOf(r2.node), tr("wh.saved"), true);
          return null;
        }, tr("wh.confirm.go"));
      return false;
    }
    if (!r.ok) return errText(r);
    await afterChange(keyOf(r.node), tr("wh.saved"), !!r.change);
    return null;
  }
  async function removeNode(n) {
    const body = { kind: n.kind, code: n.code, _pid: pidOf(n) };
    if (n.devices || n.folios) { reassignModal(n, body); return; }
    modal(tr(n.kind === "plant" ? "wh.del.title.plant" : "wh.del.title.loc", { code: n.code }),
      `${subNote(n)}<p class="cat-sub">${h(tr("wh.del.ask", { code: n.code }))}</p><p class="hint">${h(tr("wh.del.unused"))}</p>`,
      async () => {
        const r = await call("delete", body);
        if (!r) return null;
        if (!r.ok && r.errors[0].code === "STRUCTURAL_CONFLICT") { reassignModal(n, body); return false; }
        if (!r.ok) return errText(r);
        await afterChange(null, tr("wh.deleted", { code: n.code }), false);
        return null;
      }, tr("wh.del.confirm"), true);
  }
  function reassignModal(n, body) {
    const targets = listOf(n.kind).filter((x) => x.code !== n.code);
    const what = tr(n.kind === "plant" ? "wh.k.plant" : "wh.k.loc").toLowerCase();
    modal(tr("wh.del.title", { code: n.code }), `${subNote(n)}
      <p class="cat-sub">${h(tr("wh.del.inuse", { d: n.devices, f: n.folios }))}</p>
      ${targets.length ? `<label>${h(tr("wh.del.target"))}<select id="wh-del-target">${targets.map((x) =>
        `<option value="${h(x.code)}">${h(x.code)}${x.label ? ` — ${h(x.label)}` : ""}</option>`).join("")}</select></label>`
        : `<div class="cat-msg warn">${h(tr("wh.del.notarget", { what }))}</div>`}`,
    targets.length ? async (bd) => {
      const r = await call("delete", { ...body, reassign_to: { code: bd.querySelector("#wh-del-target").value }, confirm: true });
      if (!r || !r.ok) return errText(r);
      await afterChange(null, tr("wh.deleted", { code: n.code }), true);
      return null;
    } : null, tr("wh.del.confirm"));
  }

  // ---- modals (same markup and classes as the catalog's) ---------------------------------------
  function closeModal() { const m = $("fn-backdrop"); if (m) m.remove(); }
  function modal(title, bodyHtml, onOk, okLabel, danger) {
    closeModal();
    const bd = document.createElement("div");
    bd.id = "fn-backdrop";
    bd.innerHTML = `<div class="modal fn-modal" role="dialog" aria-modal="true" aria-labelledby="fn-title">
        <h3 id="fn-title">${h(title)}</h3>${bodyHtml}
        <div class="cat-msg err" id="fn-error" hidden></div>
        <div class="modal-actions"><button type="button" id="fn-cancel">${h(tr("wh.cancel"))}</button>
          ${onOk ? `<button type="button" class="${danger ? "cat-danger" : "primary"}" id="fn-ok">${h(okLabel || tr("wh.create"))}</button>` : ""}</div></div>`;
    document.body.appendChild(bd);
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    bd.querySelector("#fn-cancel").onclick = closeModal;
    if (onOk) {
      bd.querySelector("#fn-ok").onclick = async () => {
        const err = await onOk(bd);
        if (err === false) return;  // another modal (confirmation, reassignment) replaced this one
        if (err) { const el = bd.querySelector("#fn-error"); el.hidden = false; el.textContent = err; } else if ($("fn-backdrop") === bd) closeModal();
      };
    }
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") closeModal(); if (e.key === "Enter" && e.target.tagName === "INPUT" && onOk) bd.querySelector("#fn-ok").click(); });
    const first = bd.querySelector("input[type=text], select, textarea");
    if (first) first.focus();
    return bd;
  }
  function openNewModal() {
    const isLoc = wh.tab === "locs";
    modal(tr(isLoc ? "wh.new.loc" : "wh.new.plant"), `
      <p class="cat-sub">${h(tr(isLoc ? "wh.def.loc" : "wh.def.plant"))}</p>
      <label>${h(tr("wh.f.code"))}<input type="text" id="fn-code" maxlength="100" placeholder="${h(tr(isLoc ? "wh.f.code.loc.ph" : "wh.f.code.plant.ph"))}"></label>
      <label>${h(tr("wh.f.label"))}<input type="text" id="fn-label" maxlength="200" placeholder="${h(tr(isLoc ? "wh.f.label.loc.ph" : "wh.f.label.plant.ph"))}"></label>
      <label>${h(tr("wh.f.desc"))}<textarea id="fn-desc" rows="3"></textarea></label>`,
    async (bd) => {
      const code = bd.querySelector("#fn-code").value.trim();
      if (!code) return tr("wh.f.code") + " ?";
      const r = await call("create", { kind: isLoc ? "location" : "plant", code, label: bd.querySelector("#fn-label").value,
        description: bd.querySelector("#fn-desc").value });
      if (!r || !r.ok) return errText(r);
      await afterChange(keyOf(r.node), tr("wh.created", { code: r.node.code }), false);
      return null;
    }, tr("wh.create"));
  }

  // ---- the etap AI assistant, docked on the right (the editor's panel, moved here) --------------
  let aiHome = null;
  const aiHostObj = {
    module: "warehouse",
    projectId: () => wh.projectId,
    welcome: () => tr("wh.ai.welcome"),
    suggestions: () => ["wh.ai.sug.list", "wh.ai.sug.identify", "wh.ai.sug.plant", "wh.ai.sug.loc", "wh.ai.sug.check"].map((k) => tr(k)),
    afterTurn: async (turn) => { if ((turn.committed || []).length) { await reloadAll(); render(); } },
    afterDecide: async (p, approved) => {
      if (!approved) return;
      await reloadAll();
      wh.msg = { kind: "ok", text: tr("wh.ai.applied") };
      render();
    },
  };
  function aiTexts() {
    const mine = window.aiHost === aiHostObj;
    const w = document.querySelector("#panel-assistant .ai-welcome"), i = document.getElementById("ai-input");
    if (w) w.textContent = mine ? aiHostObj.welcome() : tr("ai.welcome");
    if (i) i.placeholder = tr(mine ? "wh.ai.ph" : "ai.input.ph");
  }
  function mountAI() {
    const p = document.getElementById("panel-assistant"), slot = $("wh-ai-slot");
    if (!p || !slot || view.hidden) return;
    if (p.parentNode !== slot) {
      if (!aiHome) aiHome = { parent: p.parentNode, next: p.nextSibling };
      slot.appendChild(p);
    }
    p.classList.add("wh-docked");
    window.aiHost = aiHostObj;
    aiTexts();
    if (typeof window.aiUseProject === "function") window.aiUseProject(wh.projectId);
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* not ready */ } }
  }
  function unmountAI() {
    const p = document.getElementById("panel-assistant");
    if (aiHome && p) {
      aiHome.parent.insertBefore(p, aiHome.next && aiHome.next.parentNode === aiHome.parent ? aiHome.next : null);
      p.classList.remove("wh-docked");
    }
    aiHome = null;
    if (window.aiHost === aiHostObj) window.aiHost = null;
    aiTexts();
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* editor not ready */ } }
  }
  // ---- the right panel: "Inspecteur" and "etap AI assistant" tabs ------------------------------
  function showRight(tab) {
    wh.rightOpen = true;
    if (tab) wh.rtab = tab;
    try { localStorage.setItem(AI_KEY, wh.rtab === "ai" ? "1" : "0"); } catch (e) { /* this session only */ }
    renderRight();
  }
  function closeRight() {
    wh.rightOpen = false;
    try { localStorage.setItem(AI_KEY, "0"); } catch (e) { /* this session only */ }
    renderRight();
  }
  function openAI(on) { if (on) showRight("ai"); else if (wh.rtab === "ai") closeRight(); }
  function renderRight() {
    const open = wh.rightOpen;
    $("wh-right").hidden = !open;
    view.classList.toggle("right-on", open);
    view.querySelectorAll("[data-rtab]").forEach((b) => {
      const on = b.dataset.rtab === wh.rtab;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    $("wh-rtab-inspector").textContent = tr("wh.insp");
    $("wh-rtab-ai").title = tr("wh.ai");
    $("wh-detail").hidden = wh.rtab !== "inspector";
    $("wh-ai-slot").hidden = wh.rtab !== "ai";
    $("wh-right-close").title = tr("wh.right.close");
    $("wh-right-close").setAttribute("aria-label", tr("wh.right.close"));
    const b = $("wh-ai-toggle");
    const aiShown = open && wh.rtab === "ai";
    b.classList.toggle("on", aiShown);
    b.setAttribute("aria-pressed", String(aiShown));
    b.title = tr("wh.ai");
    if (aiShown) mountAI();  // stays docked (one conversation) until the module is left
  }
  function renderAI() { renderRight(); }
  $("wh-ai-toggle").addEventListener("click", () => openAI(!(wh.rightOpen && wh.rtab === "ai")));
  view.querySelectorAll("[data-rtab]").forEach((b) => { b.addEventListener("click", () => showRight(b.dataset.rtab)); });
  $("wh-right-close").addEventListener("click", closeRight);

  function render() { renderSide(); renderMain(); renderDetail(); }

  // ---- entry point (called by the module switcher) ----------------------------------------
  async function enter(projectId) {
    if (projectId) wh.projectId = projectId;
    await loadProjects();
    wh.tree = null; wh.locs = null;
    render();
    renderAI();
    await reloadAll();
    render();
  }
  function leave() { unmountAI(); closeModal(); }
  const designProjectId = () => (wh.projectId && isDesignProject(wh.projectId) ? wh.projectId : null);
  window.electraWarehouse = { enter, projectId: designProjectId,
    state: () => ({ tab: wh.tab, cat: wh.cat, projectId: wh.projectId, sel: wh.sel, msg: wh.msg, locs: wh.locs,
      aiOpen: wh.rightOpen && wh.rtab === "ai", rightOpen: wh.rightOpen, rtab: wh.rtab }),
    setView: (v) => setTab(v === "locs" || v === "plants" || v === "tree" ? v : "plants"), openAI,
    // open on a project and show one installation (kind "plant") / location (annotations.js "Open in")
    show: async (projectId, kind, code) => { await enter(projectId); setTab(kind === "location" ? "locs" : "plants", true); if (findNode({ kind, code })) select({ kind, code }); },
    dock: { state: () => Object.assign({}, dock), set: (mode) => { if (["left", "right", "float"].includes(mode)) { if (mode !== "float") dock.side = mode; dock.mode = mode; applyDock(); saveDock(); } } } };
  if (window.electraRegisterModule) {
    window.electraRegisterModule({
      id: "warehouse", name: "EtapX Model", desc: "mod.warehouse.desc", tagline: "tbar.tagline.warehouse",
      viewId: "warehouse-view", enter, leave, projectId: designProjectId,
      icon: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.5"/><path d="M4.5 5.5v6c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5v-6"/><path d="M4.5 11.5v6c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5v-6"/>',
    });
  }

  view.querySelectorAll("[data-wh-view]").forEach((b) => { b.addEventListener("click", () => setTab(b.dataset.whView)); });
  $("wh-new").addEventListener("click", openNewModal);
  $("wh-identify").addEventListener("click", () => openIdentify());
  $("wh-reset").addEventListener("click", () => {
    const sc = scene(), mid = sc && sc.model && sc.model.id, pid = wh.projectId;
    if (!mid) return;
    modal(tr("in.id.reset.title", { m: sc.model.name }), `<p>${h(tr("in.id.reset.body"))}</p>
      <label style="display:flex;align-items:flex-start;gap:8px;margin-top:8px;cursor:pointer"><input type="checkbox" id="wh-reset-sync" style="width:auto;flex:none;margin:3px 0 0"><span>${h(tr("in.id.reset.sync"))}</span></label>`,
    async (bd) => {
      const r = await postJSON(`/insight/models/${encodeURIComponent(mid)}/reset`, { sync: !!bd.querySelector("#wh-reset-sync").checked });
      if (!r || !r.ok) return (r && r.errors && r.errors[0] && r.errors[0].message) || "error";
      wh.msg = { kind: "ok", text: tr("in.id.reset.done", { o: r.objects, d: r.deleted.length, k: r.kept.length, s: r.syncs }) };
      window.dispatchEvent(new CustomEvent("electra:model-changed", { detail: { model_id: mid, from: "model" } }));  // 3DInsight reads the model again, without F5 (user report 2026-12-05)
      if (pid === wh.projectId) { wh.objs = null; await Promise.all([loadLocs(), loadMembers()]); render(); }
      return null;
    }, tr("in.id.reset.ok"), true);
  });
  $("wh-reset-all").addEventListener("click", () => {
    const pid = wh.projectId, p = projOf(pid);
    if (!pid) return;
    modal(tr("wh.resetall.title", { p: (p && p.title) || pid }), `<p>${h(tr("wh.resetall.body"))}</p>
      <label style="display:flex;align-items:flex-start;gap:8px;margin-top:8px;cursor:pointer"><input type="checkbox" id="wh-reset-all-sync" style="width:auto;flex:none;margin:3px 0 0"><span>${h(tr("in.id.reset.sync"))}</span></label>`,
    async (bd) => {
      const r = await postJSON(`/warehouse/projects/${encodeURIComponent(pid)}/reset`, { sync: !!bd.querySelector("#wh-reset-all-sync").checked });
      if (!r || !r.ok) return (r && r.errors && r.errors[0] && r.errors[0].message) || "error";
      const t = r.totals;
      wh.msg = { kind: "ok", text: tr("wh.resetall.done", { m: r.models.length, p: r.projects, o: t.objects, d: t.deleted, k: t.kept, s: t.syncs }) };
      for (const m of r.models) window.dispatchEvent(new CustomEvent("electra:model-changed", { detail: { model_id: m.model_id, from: "model" } }));
      if (pid === wh.projectId) { wh.objs = null; await Promise.all([loadLocs(), loadMembers()]); render(); }
      return null;
    }, tr("wh.resetall.ok"), true);
  });
  $("wh-update").addEventListener("click", async () => {
    const pid = wh.projectId;
    if (!pid) return;
    $("wh-update").disabled = true;
    let r;
    try { r = await postJSON(`/model/projects/${encodeURIComponent(pid)}/update`, {}); } finally { $("wh-update").disabled = false; }
    if (pid !== wh.projectId) return;
    const t = r && r.ok ? r.totals : null;
    wh.msg = t ? { kind: "ok", text: tr("wh.upd.done", { a: t.added, m: t.modified, d: t.deleted, r: t.relations, i: t.impacts }) } : { kind: "err", text: errText(r) };
    wh.objs = null;  // the tree and the list of the objects: views of the model, read again
    await Promise.all([loadImpacts(), loadMembers()]);
    render();
  });
  // the conformity report of the model (conformity_report.py): the analysis run again with the project's standards,
  // laid out with the product, project, environment, mock-up, date and the person; pdf / html / xlsx / csv / json
  // (user request 2026-12-10)
  function openReport() {
    const pid = wh.projectId;
    if (!pid) return;
    const fmts = ["pdf", "html", "xlsx", "csv", "json"];
    modal(tr("wh.rep.title"), `<p class="cat-sub">${h(tr("wh.rep.intro"))}</p>
      <label class="wh-rep-fmt">${h(tr("wh.rep.fmt"))} <select id="wh-rep-fmt">${fmts.map((f) => `<option value="${f}">${h(tr("wh.rep.f." + f))}</option>`).join("")}</select></label>
      ${["fr", "en"].includes(lang()) ? "" : `<p class="hint">${h(tr("wh.rep.lang"))}</p>`}`, async (bd) => {
      const fmt = bd.querySelector("#wh-rep-fmt").value, ok = bd.querySelector("#fn-ok");
      ok.disabled = true; ok.textContent = tr("wh.rep.running");
      let who = {};
      try { who = window.electraIdentity ? window.electraIdentity() || {} : {}; } catch (e) { who = {}; }
      try {
        const res = await fetch(`/warehouse/projects/${encodeURIComponent(pid)}/conformity-report`, {
          method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
          body: JSON.stringify({ format: fmt, lang: lang(), author: { name: who.name || "", email: who.email || "" } }) });
        if (!res.ok) { let j = null; try { j = await res.json(); } catch (e) { j = null; } return errText(j); }
        const cd = res.headers.get("Content-Disposition") || "";
        const m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="?([^";]+)"?/i.exec(cd);
        const name = m ? decodeURIComponent(m[1]) : `conformity.${fmt}`;
        const url = URL.createObjectURL(await res.blob()), a = document.createElement("a");
        a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        wh.msg = { kind: "ok", text: tr("wh.rep.done", { name }) };
        render();
        return null;
      } catch (e) {
        return String(e && e.message || e);
      } finally { ok.disabled = false; ok.textContent = tr("wh.rep.go"); }
    }, tr("wh.rep.go"));
  }
  $("wh-report").addEventListener("click", openReport);
  document.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("#wh-id-report")) openReport(); });
  const impName = (it) => { const d = ((it.before || it.after || {}).data) || {}; return d.code || d.tag || d.name || it.link; };
  const impVal = (v) => (v == null ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v));
  function impDiff(it) {  // what the mock-up changes: "key: before → after" (a few)
    const b = ((it.before || {}).data) || {}, a = ((it.after || {}).data) || {}, out = [];
    if (it.before && it.after && it.before.kind !== it.after.kind) out.push(`kind: ${it.before.kind} → ${it.after.kind}`);
    const flat = (o, pre = "") => Object.entries(o).reduce((m, [k, v]) => (v && typeof v === "object" && !Array.isArray(v) ? Object.assign(m, flat(v, pre + k + ".")) : (m[pre + k] = v, m)), {});
    const fb = flat(b), fa = flat(a);
    for (const k of [...new Set([...Object.keys(fb), ...Object.keys(fa)])].sort()) {
      if (impVal(fb[k]) !== impVal(fa[k])) out.push(`${k}: ${impVal(fb[k])} → ${impVal(fa[k])}`);
    }
    return out;
  }
  $("wh-msg").addEventListener("click", (e) => {
    if (!e.target.closest("#wh-imp-open")) return;
    const pid = wh.projectId, reps = (wh.impacts || []).filter((r) => r.items.some((i) => !i.decision));
    if (!pid || !reps.length) return;
    const when = (t) => (t ? new Date(t * 1000).toLocaleString(lang()) : "");
    const rows = reps.map((rep) => `<h4 style="margin:12px 0 6px">${h(tr("wh.imp.mockup", { m: rep.mockup || rep.mockup_id }))}</h4>`
      + rep.items.filter((i) => !i.decision).map((it) => {
        const by = it.by || {}, who = (by.actor && (by.actor.name || by.actor.email || by.actor.module)) || by.project_id || "?";
        const diff = it.op === "modify" ? impDiff(it) : [];
        return `<div class="wh-imp-row" style="border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:6px 0">
          <div style="display:flex;gap:10px;align-items:center"><b>${h(tr("wh.imp.op." + it.op))}</b> <span>${h(impName(it))}</span>
            <select data-imp="${h(rep.id)}" data-n="${it.n}" style="margin-left:auto;width:auto">
              <option value="">${h(tr("wh.imp.undecided"))}</option><option value="apply">${h(tr("wh.imp.apply"))}</option><option value="keep">${h(tr("wh.imp.keep"))}</option></select></div>
          <div class="cat-sub" style="margin-top:4px">${h(tr("wh.imp.by", { who, src: by.source || "", d: when(by.at) }))}</div>
          ${diff.length ? `<ul style="margin:4px 0 0 16px;font-size:12px">${diff.slice(0, 8).map((x) => `<li>${h(x)}</li>`).join("")}${diff.length > 8 ? "<li>…</li>" : ""}</ul>` : ""}</div>`;
      }).join("")).join("");
    const bd = modal(tr("wh.imp.title"), `<p class="cat-sub">${h(tr("wh.imp.intro"))}</p>
      <div style="display:flex;gap:8px;margin:6px 0"><button type="button" id="wh-imp-all-apply">${h(tr("wh.imp.allapply"))}</button>
        <button type="button" id="wh-imp-all-keep">${h(tr("wh.imp.allkeep"))}</button></div>
      <div style="max-height:55vh;overflow:auto">${rows}</div>`, async (b) => {
      const by = {};
      b.querySelectorAll("select[data-imp]").forEach((s) => { if (s.value) (by[s.dataset.imp] || (by[s.dataset.imp] = {}))[s.dataset.n] = s.value; });
      if (!Object.keys(by).length) return tr("wh.imp.none");
      let a = 0, k = 0;
      for (const [id, decisions] of Object.entries(by)) {
        const r = await postJSON(`/model/projects/${encodeURIComponent(pid)}/impacts/${encodeURIComponent(id)}`, { decisions, author: {} });
        if (!r || !r.ok) { await loadImpacts(); render(); return errText(r); }
        a += r.applied; k += r.kept;
      }
      wh.msg = { kind: "ok", text: tr("wh.imp.done", { a, k }) };
      await loadImpacts();
      render();
      return null;
    }, tr("wh.imp.ok"));
    const all = (v) => bd.querySelectorAll("select[data-imp]").forEach((s) => { s.value = v; });
    bd.querySelector("#wh-imp-all-apply").onclick = () => all("apply");
    bd.querySelector("#wh-imp-all-keep").onclick = () => all("keep");
  });
  // a model reset / classified in EtapX 3DInsight: this tree read again
  window.addEventListener("electra:model-changed", async (e) => {
    const d = e.detail || {}, sc = scene();
    if (d.from === "model" || !wh.projectId || !sc || !sc.model || sc.model.id !== d.model_id) return;
    wh.objs = null;  // the model changed: its tree and its list read again (the attachments were written at validation)
    try { await Promise.all([loadLocs(), loadMembers()]); render(); } catch (err) { /* at the next display */ }
  });
  $("wh-project").addEventListener("change", (e) => { closeIdentify(); switchProject(e.target.value || null); });
  async function switchProject(id) {
    wh.projectId = id;
    wh.tree = null; wh.members = null; wh.locs = null; wh.sel = null; wh.msg = null; wh.cat = null; wh.picked.clear();
    renderProjects();
    render();
    if (window.aiHost === aiHostObj && typeof window.aiUseProject === "function") window.aiUseProject(wh.projectId);
    await reloadAll();
    render();
  }
  $("wh-search").addEventListener("input", () => { renderSide(); renderMain(); });
  $("wh-search").addEventListener("keydown", (e) => {
    if (e.key === "Escape" && $("wh-search").value) { e.preventDefault(); e.stopPropagation(); $("wh-search").value = ""; renderSide(); renderMain(); }
    if (e.key === "Enter" && wh.tab !== "tree" && wh.tab !== "objs") {  // open the first result in the inspector
      e.preventDefault();
      let first = visibleCards()[0];
      if (!first && terms().length) {
        const other = wh.tab === "plants" ? "locs" : "plants";
        if (listOf(kindOfTab(other)).some(hit)) { setTab(other, true); first = visibleCards()[0]; }
      }
      if (first) select(keyOf(first));
    }
  });
  $("wh-search-clear").addEventListener("click", () => { $("wh-search").value = ""; renderSide(); renderMain(); $("wh-search").focus(); });
  document.addEventListener("keydown", (e) => {  // "/" focuses the search, as in many apps
    if (e.key !== "/" || view.hidden || e.ctrlKey || e.metaKey || e.altKey || $("fn-backdrop")) return;
    const tg = e.target;
    if (tg && (tg.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(tg.tagName))) return;
    e.preventDefault();
    $("wh-search").focus();
    $("wh-search").select();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !view.hidden) closeModal(); });
  if (typeof onLanguageChange === "function") {
    onLanguageChange(() => { if (!view.hidden) { renderProjects(); render(); renderAI(); } });
  }

  (function injectStyles() {
    const st = document.createElement("style");
    st.textContent = `
body[data-module="warehouse"] #toolbar, body[data-module="warehouse"] > main { display: none; }
body[data-module="warehouse"] .prefs-menu .pref-row:has(#pref-toolbar),
body[data-module="warehouse"] .prefs-menu .pref-row:has(#pref-junction),
body[data-module="warehouse"] #dock-reset { display: none; }
/* the same grid as #catalog-view: side | main | right panel (tabs Inspecteur / etap AI assistant) */
#warehouse-view { flex: 1; min-height: 0; position: relative; display: grid; background: var(--bg);
  grid-template-columns: var(--wh-side-w, 260px) 0 minmax(0, 1fr) 0 0; }
#warehouse-view[hidden] { display: none; }
#warehouse-view.right-on { grid-template-columns: var(--wh-side-w, 260px) 0 minmax(0, 1fr) 0 var(--wh-right-w, 380px); }
:root[data-theme="etap"] #warehouse-view { background: transparent; }
#warehouse-view .wh-dock { grid-column: 1; grid-row: 1; }
#warehouse-view .cat-split[data-split="side"] { grid-column: 2; grid-row: 1; }
#warehouse-view .cat-main { grid-column: 3; grid-row: 1; }
#warehouse-view .cat-split[data-split="detail"] { grid-column: 4; grid-row: 1; }
#warehouse-view .wh-right { grid-column: 5; grid-row: 1; }
#warehouse-view .cat-split { width: 10px; margin: 0 -5px; position: relative; z-index: 3; cursor: col-resize; }
#warehouse-view .cat-split::before { content: ""; position: absolute; top: 50%; left: 2px; width: 6px; height: 36px; margin-top: -18px;
  border-radius: 3px; background: var(--panel); border: 1px solid var(--line); box-sizing: border-box;
  background-image: radial-gradient(circle, var(--ink-soft) 1px, transparent 1.3px); background-size: 4px 6px; background-position: center; background-repeat: repeat-y; z-index: 1; }
#warehouse-view .cat-split:hover::before, #warehouse-view .cat-split.active::before { border-color: var(--accent); }
#warehouse-view:not(.right-on) .cat-split[data-split="detail"] { display: none; }
/* the right panel: tabs like the editor's right panel */
#warehouse-view .wh-right { display: flex; flex-direction: column; min-width: 0; min-height: 0; border-left: 1px solid var(--line); background: var(--panel); overflow: hidden; }
#warehouse-view .wh-right[hidden] { display: none; }
#warehouse-view .wh-rtabs { display: flex; align-items: flex-end; gap: 2px; padding: 0 4px; border-bottom: 1px solid var(--line); flex: none; }
#warehouse-view .wh-rtab { padding: 9px 10px 7px; border: none; border-bottom: 2px solid transparent; background: none; color: var(--ink-soft);
  cursor: pointer; font: inherit; font-size: 13px; white-space: nowrap; }
#warehouse-view .wh-rtab:hover { color: var(--ink); }
#warehouse-view .wh-rtab.on { color: var(--ink); border-bottom-color: var(--accent); font-weight: 600; }
#warehouse-view .wh-rtabs .cat-close { margin: 0 0 4px auto; align-self: center; }
#warehouse-view .wh-rpane { flex: 1; min-height: 0; }
#warehouse-view .wh-rpane[hidden] { display: none !important; }
#warehouse-view .wh-right .cat-detail { display: block; border-left: none; overflow-y: auto; }
#warehouse-view .wh-empty-insp { text-align: center; padding: 48px 16px; }
:root[data-theme="etap"] #warehouse-view .wh-right { background: #0b0b0b; border-color: #1c1c1c; }
:root[data-theme="etap"] #warehouse-view .wh-rtabs { border-bottom-color: #262626; }
:root[data-theme="etap"] #warehouse-view .wh-rtab { color: #a8a8a8; font-weight: 600; }
:root[data-theme="etap"] #warehouse-view .wh-rtab.on { color: #fff; border-bottom-color: var(--etap-red); font-weight: 700; }
/* the panel: docked left (default), right or floating -- as in the catalog */
#warehouse-view .cat-dock { padding: 0; gap: 0; overflow: hidden; }
#warehouse-view .cat-dock .cat-dock-body { flex: 1; display: flex; flex-direction: column; gap: 10px; padding: 12px; overflow-y: auto; }
#warehouse-view .cat-dock.collapsed .cat-dock-body { display: none; }
#warehouse-view.dock-right { grid-template-columns: minmax(0, 1fr) 0 0 0 var(--wh-side-w, 260px); }
#warehouse-view.dock-right.right-on { grid-template-columns: minmax(0, 1fr) 0 var(--wh-right-w, 380px) 0 var(--wh-side-w, 260px); }
#warehouse-view.dock-right .cat-main { grid-column: 1; }
#warehouse-view.dock-right .cat-split[data-split="detail"] { grid-column: 2; }
#warehouse-view.dock-right .wh-right { grid-column: 3; }
#warehouse-view.dock-right .cat-split[data-split="side"] { grid-column: 4; }
#warehouse-view.dock-right .wh-dock { grid-column: 5; border-right: none; border-left: 1px solid var(--line); }
#warehouse-view.dock-float { grid-template-columns: 0 0 minmax(0, 1fr) 0 0; }
#warehouse-view.dock-float.right-on { grid-template-columns: 0 0 minmax(0, 1fr) 0 var(--wh-right-w, 380px); }
#warehouse-view.dock-float .cat-split[data-split="side"] { display: none; }
#warehouse-view .cat-dock.floating { position: fixed; z-index: 40; border: 1px solid var(--line); }
#warehouse-view .cat-dock.dragging { opacity: .85; user-select: none; }
#warehouse-view.drop-left::after, #warehouse-view.drop-right::after { content: ""; position: absolute; top: 0; bottom: 0; width: 6px; z-index: 39;
  background: var(--accent, #2563eb); opacity: .7; pointer-events: none; }
#warehouse-view.drop-left::after { left: 0; }
#warehouse-view.drop-right::after { right: 0; }
#warehouse-view .cat-tabs { grid-template-columns: repeat(3, 1fr); }
#warehouse-view .cat-project select { width: 100%; }
#warehouse-view .wh-opt-manage { color: #6b4fbb; }
#warehouse-view .cat-cat.zero { opacity: .55; }
#warehouse-view .cat-pane { display: none; }
#warehouse-view .cat-pane.active { display: block; }
.wh-objs-t { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.wh-objs-t th { text-align: left; font-size: 11.5px; color: var(--ink-soft, #777); border-bottom: 1px solid var(--line); padding: 4px 6px; position: sticky; top: 0; background: var(--bg, #fff); }
.wh-objs-t td { border-bottom: 1px solid var(--line); padding: 4px 6px; vertical-align: top; }
.wh-objs-rels span { display: inline-block; margin: 0 6px 2px 0; padding: 0 6px; border-radius: 8px; background: var(--line); font-size: 11.5px; }
#warehouse-view .cat-head-row { flex-wrap: wrap; }
#warehouse-view .cat-head-row > div:first-child { flex: 1 1 260px; min-width: 0; }
#warehouse-view .wh-head-btns { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; flex: none; }
#warehouse-view .wh-head-btns [hidden] { display: none; }
#warehouse-view .wh-ai-btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--field); color: var(--ink); cursor: pointer; font: inherit; font-weight: 600; }
#warehouse-view .wh-ai-btn:hover { background: var(--hover); }
#warehouse-view .wh-ai-btn.on { background: var(--accent-soft, var(--hover)); border-color: var(--accent); }
#warehouse-view .wh-etap { font-style: normal; color: #e4002b; font-weight: 700; }
#warehouse-view .wh-scene-bar { display: flex; align-items: center; gap: 8px; margin: 0 0 14px; }
#warehouse-view .wh-scene-bar[hidden] { display: none; }
#warehouse-view .wh-scene-bar .cat-ico { flex: none; }
#warehouse-view .wh-scene-bar .cat-link { margin-left: auto; white-space: nowrap; }
#warehouse-view .wh-code { font-family: Consolas, "SFMono-Regular", monospace; min-width: 0; padding: 0 6px; }
#warehouse-view .cat-iec-tag { margin-left: auto; }
#warehouse-view .wh-3d { display: inline-flex; align-items: center; gap: 3px; color: var(--accent); border-color: var(--accent); cursor: pointer; font-weight: 600; }
#warehouse-view .wh-src-open { cursor: pointer; }
#warehouse-view .wh-src-open:hover { border-color: var(--accent); color: var(--accent); }
#warehouse-view .wh-3d-ico { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; }
#warehouse-view .fl-node .wh-3d { font-size: 10px; padding: 0 6px; }
#warehouse-view .wh-scene { display: grid; grid-template-columns: 36px 1fr; gap: 10px; align-items: center; padding: 10px; border: 1px solid var(--line); border-radius: 8px; background: var(--field); }
#warehouse-view .wh-scene-ico { width: 36px; height: 36px; fill: none; stroke: var(--accent); stroke-width: 1.4; stroke-linejoin: round; }
#warehouse-view .wh-scene strong { display: block; overflow-wrap: anywhere; }
#warehouse-view .wh-scene small { display: block; color: var(--ink-soft); font-size: 11.5px; line-height: 1.35; }
#warehouse-view .wh-auto { font-style: normal; color: var(--ink-soft); font-size: 11px; }
#warehouse-view .cat-badge.wh-ref, .wh-id-modal .cat-badge.wh-ref { display: inline-flex; align-items: center; gap: 3px; background: #e7f3ec; color: #17663a; border-color: #9fd0b3; }
#warehouse-view .cat-badge.wh-proj, .wh-id-modal .cat-badge.wh-proj { display: inline-flex; align-items: center; gap: 3px; background: #fdf1e3; color: #8a4b08; border-color: #f0c38d; }
:root[data-theme="dark"] #warehouse-view .cat-badge.wh-ref, :root[data-theme="etap"] #warehouse-view .cat-badge.wh-ref { background: #12321f; color: #8fe0ad; border-color: #2b6a43; }
:root[data-theme="dark"] #warehouse-view .cat-badge.wh-proj, :root[data-theme="etap"] #warehouse-view .cat-badge.wh-proj { background: #3a260d; color: #f3c27f; border-color: #7a5016; }
#warehouse-view .cat-chip.wh-planned { border-style: dashed; color: var(--ink-soft); }
#warehouse-view .wh-prop { margin: 14px 0; padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--field); }
#warehouse-view .wh-prop h4 { margin-top: 0; }
#warehouse-view .wh-prop h5 { margin: 10px 0 6px; font-size: 12px; color: var(--ink-soft); text-transform: uppercase; letter-spacing: .04em; }
#warehouse-view .wh-prop-ref { display: flex; align-items: center; gap: 6px; font-weight: 600; margin: 0 0 6px; }
#warehouse-view .wh-prop-why p, .wh-id-why p { margin: 6px 0 0; font-size: 12.5px; line-height: 1.45; white-space: pre-wrap; }
#warehouse-view .wh-cands { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
#warehouse-view .wh-cands li { display: grid; grid-template-columns: minmax(0, 1fr) 38px auto; gap: 4px 8px; align-items: center; padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); }
#warehouse-view .wh-cands li.on { border-color: var(--accent); }
#warehouse-view .wh-cand-main { grid-column: 1 / -1; }
#warehouse-view .wh-cand-main strong { display: block; font-size: 13px; overflow-wrap: anywhere; }
#warehouse-view .wh-cand-main small { display: block; color: var(--ink-soft); font-size: 11px; overflow-wrap: anywhere; }
#warehouse-view .wh-score { height: 6px; border-radius: 3px; background: var(--line); overflow: hidden; }
#warehouse-view .wh-score i { display: block; height: 100%; background: var(--accent); }
#warehouse-view .wh-cands em { font-style: normal; font-size: 11px; color: var(--ink-soft); text-align: right; }
#warehouse-view .wh-choose { padding: 3px 10px; font-size: 12px; }
#warehouse-view .wh-id-btn { display: inline-flex; align-items: center; gap: 6px; }
#warehouse-view .wh-id-btn svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; }
.wh-id-modal { width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 64px); overflow-y: auto; }
.wh-id-modal h4 { margin: 14px 0 6px; }
.wh-id-modal h4 em { font-style: normal; color: var(--ink-soft); font-weight: 400; }
.wh-id-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.wh-id-row { display: grid; grid-template-columns: 20px minmax(0, 1fr); gap: 8px; align-items: start; padding: 8px; border: 1px solid var(--line); border-radius: 6px; }
.wh-id-row > input { margin-top: 6px; }
.wh-id-line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.wh-id-line .cat-badge { display: inline-flex; align-items: center; gap: 3px; }
.wh-id-line .wh-3d-ico { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 1.8; }
.wh-id-code { width: 130px; font-family: Consolas, "SFMono-Regular", monospace; }
.wh-id-code[readonly] { opacity: .7; }
.wh-id-main small { display: block; color: var(--ink-soft); font-size: 11.5px; margin-top: 3px; overflow-wrap: anywhere; }
.wh-id-why summary { cursor: pointer; font-size: 12px; color: var(--accent); margin-top: 4px; }
.wh-id-unrec { margin-top: 10px; font-size: 12px; }
.wh-id-hier { display: flex; align-items: center; gap: 6px; margin-top: 3px; font-size: 12px; color: var(--ink-soft, #777); }
.wh-id-hier label { display: inline-flex; flex-direction: row; align-items: center; gap: 6px; margin: 0; font-size: 12px; }
.wh-id-hier select, .wh-id-hier input { width: auto; min-width: 140px; max-width: 260px; font-size: 12px; padding: 2px 6px; }
.wh-id-via[data-via="manual"] { background: #fdf1e3; color: #8a4b08; }
#warehouse-view .wh-env { margin: 4px 2px 0; font-size: 12px; color: var(--ink-soft, #777); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#warehouse-view .wh-env b { color: var(--ink, #222); font-weight: 600; }
#warehouse-view .wh-env em { font-style: italic; }
#warehouse-view .wh-interp { margin: 8px 2px 2px; width: calc(100% - 4px); justify-content: center; }
#warehouse-view .wh-interp[hidden] { display: none; }
#warehouse-view .wh-reset { margin: 4px 2px 2px; width: calc(100% - 4px); padding: 5px 10px; border: 1px solid var(--line, #cbd5e1); border-radius: 6px;
  background: var(--panel); color: var(--ink-soft); font: inherit; font-size: 12px; cursor: pointer; }
#warehouse-view .wh-reset:hover { color: #b91c1c; border-color: #b91c1c; }
#warehouse-view .wh-reset[hidden] { display: none; }
#warehouse-view.wh-analysing #wh-grid, #warehouse-view.wh-analysing #wh-tree, #warehouse-view.wh-analysing #wh-selbar,
#warehouse-view.wh-analysing #wh-search-sum { display: none !important; }
.wh-id-panel.wh-id-modal { width: auto; max-height: none; overflow: visible; background: var(--panel, #fff); border: 1px solid var(--line);
  border-radius: 10px; padding: 12px 16px 0; margin: 8px 0 16px; }
.wh-id-phead { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.wh-id-phead h3 { margin: 0; font-size: 16px; }
.wh-id-actions { position: sticky; bottom: 0; display: flex; justify-content: flex-end; gap: 8px; padding: 10px 0 12px; margin-top: 8px;
  background: var(--panel, #fff); border-top: 1px solid var(--line); z-index: 2; }
.wh-id-norms { margin: 8px 0; border: 1px solid var(--line); border-radius: 8px; padding: 6px 10px; }
.wh-id-norms > summary { cursor: pointer; font-size: 13px; }
.wh-id-ngrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; margin: 6px 0 8px; }
.wh-id-ngrid fieldset { border: 1px solid var(--line); border-radius: 6px; padding: 4px 8px 6px; margin: 0; min-width: 0; }
.wh-id-ngrid legend { font-size: 12px; font-weight: 600; padding: 0 4px; }
.wh-id-ngrid label { display: grid; grid-template-columns: auto auto 1fr; gap: 6px; align-items: baseline; font-size: 12px; padding: 2px 0; text-align: left; }
.wh-id-ngrid input { width: auto; margin: 0; }
.wh-id-ngrid label b { white-space: nowrap; }
.wh-id-ngrid label span { color: var(--ink-soft, #777); }
.wh-id-ngrid label:has(.wh-id-nflag) { grid-template-columns: auto auto 1fr auto; }
.wh-id-ngrid label span.wh-id-nflag { display: inline-flex; gap: 3px; white-space: nowrap; color: inherit; }
.wh-id-nflag i, .wh-id-gst { font-style: normal; font-size: 11px; font-weight: 600; border-radius: 9px; padding: 0 6px; line-height: 17px; color: #fff; }
.wh-id-nst.ko, .wh-id-gst.ko { background: #c62828; }
.wh-id-nst.ok, .wh-id-gst.ok { background: #2e7d32; }
.wh-id-nst.warn, .wh-id-gst.warn { background: #ef8a00; }
.wh-id-nst.na { background: var(--line); color: var(--ink-soft, #777); }
.wh-id-nc.w { background: #ef8a00; }
.wh-id-nc.i { background: #1e6fd0; }
.wh-id-gst { display: inline-block; margin-left: 6px; font-size: 12px; vertical-align: 1px; }
.wh-id-norms[open] > summary .wh-id-ncodes { display: none; }
.wh-id-conf { margin: 8px 0 12px; border-left: 3px solid #d9a400; padding: 2px 0 2px 10px; }
.wh-id-conf > summary { cursor: pointer; margin: 4px 0; font-size: 14px; }
.wh-id-cfbar { display: flex; gap: 6px; flex-wrap: wrap; margin: 4px 0 6px; }
.wh-id-cf { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; border: 1px solid var(--line); border-radius: 12px; padding: 2px 9px; cursor: pointer; user-select: none; }
.wh-id-cf:has(input:checked) { background: var(--accent-soft, rgba(37, 99, 235, .06)); border-color: var(--accent); }
.wh-id-cf:has(input:disabled) { opacity: .5; cursor: default; }
.wh-id-cgrp[hidden], .wh-id-cgrp li[hidden], .wh-id-cfnone[hidden] { display: none; }
.wh-id-conf > summary em { font-style: normal; font-weight: 400; font-size: 12px; color: var(--ink-soft, #777); margin-left: 6px; }
.wh-id-cgrp > summary { cursor: pointer; font-size: 12.5px; padding: 3px 0; }
.wh-id-cgrp > summary small { color: var(--ink-soft, #777); }
.wh-id-cgrp > summary em { font-style: normal; font-size: 11px; background: var(--line); border-radius: 8px; padding: 0 6px; }
.wh-id-cgrp ul { margin: 2px 0 6px 18px; padding: 0; font-size: 12px; max-height: 220px; overflow: auto; }
.wh-id-cgrp li { list-style: none; padding: 1px 0; }
.wh-id-sev.warning { color: #c27c00; }
.wh-id-sev.info { color: #2f6fb3; }
.wh-id-out { font-size: 11.5px; margin: 2px 0; }
/* identification by domain (System / Electric / Mechanic), multiple selection */
.wh-id-modal { width: min(900px, calc(100vw - 32px)); }
.wh-id-bar { position: sticky; top: -18px; z-index: 2; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 10px 0 4px; padding: 8px 0; background: var(--panel, #fff); border-bottom: 1px solid var(--line); }
.wh-id-bar input[type=search] { flex: 1 1 220px; min-width: 160px; min-height: 30px; padding: 4px 9px; border: 1px solid var(--line); border-radius: 6px; background: var(--field, #fff); color: var(--ink); font: inherit; }
.wh-id-bar button { min-height: 30px; padding: 3px 10px; font-size: 12.5px; }
.wh-id-modal .wh-id-bar label.wh-id-hide { display: inline-flex; flex-direction: row; align-items: center; gap: 5px; margin: 0; font-size: 12.5px; color: var(--ink-soft); }
.wh-id-modal .wh-id-bar label.wh-id-hide input { width: auto; margin: 0; }
.wh-id-count { margin-left: auto; font-size: 12.5px; font-weight: 600; color: var(--ink); }
.wh-id-tip { margin: 2px 0 6px; font-size: 11.5px; }
.wh-id-dom { margin-top: 12px; }
.wh-id-dom > h4 { display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px; margin: 0 0 6px; padding-bottom: 4px; border-bottom: 2px solid var(--line); font-size: 14px; }
.wh-id-dom > h4 input { align-self: center; margin: 0; }
.wh-id-dom > h4 small { flex-basis: 100%; margin-left: 22px; font-weight: 400; font-size: 11.5px; color: var(--ink-soft); }
.wh-id-domnone { margin: 2px 0 0 22px; font-size: 12px; }
.wh-id-grp { margin: 4px 0 8px; }
.wh-id-grp[hidden] { display: none; }
.wh-id-gh { display: flex; align-items: center; gap: 6px; padding: 2px 0; }
.wh-id-gh input { margin: 0; }
.wh-id-gfold { display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px; border: 0; background: none; color: var(--ink); font: inherit; font-weight: 600; cursor: pointer; min-height: 0; }
.wh-id-gfold svg { width: 12px; height: 12px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; transform: rotate(90deg); transition: transform .12s ease; }
.wh-id-grp.folded .wh-id-gfold svg { transform: none; }
.wh-id-grp.folded > .wh-id-list { display: none; }
.wh-id-gn { font-style: normal; font-size: 12px; color: var(--ink-soft); }
.wh-id-grp > .wh-id-list { gap: 3px; margin-left: 18px; }
.wh-id-row { padding: 5px 8px; cursor: pointer; user-select: none; }
.wh-id-row[hidden] { display: none; }
.wh-id-row > input { margin-top: 4px; cursor: pointer; }
.wh-id-row.on { border-color: var(--accent); background: var(--accent-soft, rgba(37, 99, 235, .06)); }
.wh-id-row.old:not(.on) { opacity: .78; }
.wh-id-row input[type=text], .wh-id-row .wh-id-why p { user-select: text; cursor: auto; }
.wh-id-row .wh-id-code { height: 26px; padding: 2px 6px; }
.wh-id-tag { padding: 1px 5px; border-radius: 4px; background: var(--hover, #f1f1f1); font-size: 12px; }
.wh-id-rule { font-family: Consolas, "SFMono-Regular", monospace; }
.wh-id-why { margin-top: 2px; }
/* the tree: mode, labels, origin, 3D objects */
#warehouse-view .wh-tree-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 10px; }
#warehouse-view .wh-tree-mode { display: inline-flex; width: auto; }
#warehouse-view .wh-tree-bar .cat-tree-sum { margin: 0; }
#warehouse-view .fl-lbl { color: var(--ink); font-weight: 500; margin-left: 4px; }
#warehouse-view .fl-node summary .wh-src.fl-src { display: inline-flex; margin: 0 0 0 6px; vertical-align: middle; }
#warehouse-view .fl-obj strong { display: inline-flex; align-items: center; gap: 4px; }
#warehouse-view .fl-obj { border-style: dashed; }
/* object leaves: the name never runs under the status chip (ellipsis, full name in the tooltip) */
#warehouse-view .fl-grid .fl-obj { grid-template-columns: minmax(0, 1fr) auto auto; align-items: center; }
#warehouse-view .fl-obj strong { min-width: 0; }
#warehouse-view .fl-obj-name { color: inherit; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
#warehouse-view .fl-obj .wh-3d-ico { flex: none; }
/* a wire: its mark and status on top, then From / To, one per line */
#warehouse-view .fl-grid .fl-obj.fl-wire { display: flex; flex-direction: column; align-items: stretch; gap: 2px; }
#warehouse-view .fl-wire-top { display: flex; align-items: center; gap: 6px; min-width: 0; color: inherit; overflow: visible; }
#warehouse-view .fl-wire-top strong { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#warehouse-view .fl-wire-top .fl-objlc { margin-left: auto; flex: none; }
#warehouse-view .fl-wire-end { display: flex; gap: 6px; align-items: baseline; font: 11.5px/1.35 ui-monospace, SFMono-Regular, Consolas, monospace;
  color: var(--ink-soft); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#warehouse-view .fl-wire-end b { flex: none; font-size: 9px; color: #2e7d32; }
#warehouse-view .fl-wire-end + .fl-wire-end b { color: #c62828; }
#warehouse-view .wh-rerun { margin-left: auto; white-space: nowrap; }
#warehouse-view .wh-rerun-bar { display: flex; align-items: center; gap: 10px; margin: 0 0 10px; }
#warehouse-view .wh-rerun-track { flex: 1; max-width: 420px; height: 6px; border-radius: 999px; background: var(--hover); overflow: hidden; }
#warehouse-view .wh-rerun-track { position: relative; }
#warehouse-view .wh-rerun-run { position: absolute; top: 0; bottom: 0; width: 35%; border-radius: 999px; background: var(--accent);
  animation: wh-rerun-run 1.2s ease-in-out infinite; }
@keyframes wh-rerun-run { 0% { left: -35%; } 100% { left: 100%; } }
#warehouse-view .wh-rerun-bar .wh-spinner.wh-rerun-spin { width: 16px; height: 16px; border-width: 2px; flex: none; margin: 0; }
@media (prefers-reduced-motion: reduce) { #warehouse-view .wh-rerun-run { animation-duration: 3s; } }
#warehouse-view .wh-rerun-txt { font-size: 12px; color: var(--ink-soft); white-space: nowrap; }
#warehouse-view .wh-rerun[disabled] { opacity: .5; cursor: progress; }
/* the Description of its rule (a Digital Twin property, the tag...): under the reference -- user request 2026-11-16 */
#warehouse-view .fl-obj-desc.none { font-style: italic; color: var(--ink-soft); }
#warehouse-view .fl-obj-desc { font-size: 12px; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#warehouse-view .fl-obj-kind { font-size: 11.5px; color: var(--ink-soft); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#warehouse-view .fl-obj.electric strong { color: #1f5fbf; }
#warehouse-view .fl-obj.mechanic strong, #warehouse-view .fl-obj.accessory strong { color: #8a4b08; }
#warehouse-view .fl-own { margin: 4px 0 6px 18px; }
#warehouse-view .fl-grp { margin: 2px 0 6px 18px; }
#warehouse-view .wh-why > summary .wh-why-lbl { font-weight: 600; color: #8a4b08; }
#warehouse-view .wh-why[data-why="no_tag"] > summary .wh-why-lbl { color: var(--ink-soft); }
/* a terminal strip: a tile of the same size as the wires; opened (its terminals), it takes the whole row (user 2026-11-14) */
#warehouse-view .fl-strip { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
#warehouse-view .fl-strip > .fl-obj { border-style: solid; }
#warehouse-view .fl-strip:has(> .fl-parts[open]) { grid-column: 1 / -1; }
#warehouse-view .fl-mounted > summary { color: var(--ink-soft); }
/* mounted on the tile before it: same size, same line, marked "↳ support" (user request 2026-11-16) */
#warehouse-view .fl-sup-head { position: relative; min-width: 0; }
#warehouse-view .fl-sup-head > .fl-obj { border-style: solid; width: 100%; }
/* unfolded: the support keeps its column (same size), what is mounted on it comes on the lines below, indented */
#warehouse-view li.fl-sup.open { grid-column: 1 / -1; display: grid; grid-template-columns: subgrid; row-gap: 6px; }
#warehouse-view li.fl-sup.open > .fl-sup-head { grid-column: 1; }
#warehouse-view li.fl-sup.open > .fl-parts, #warehouse-view li.fl-sup.open > .fl-sub { grid-column: 1 / -1; }
#warehouse-view .fl-sub { margin: 0 0 4px 22px; padding-left: 10px; border-left: 2px solid var(--accent); display: flex; flex-direction: column; gap: 4px; }
#warehouse-view .fl-subgrp > .fl-devs { margin: 2px 0 2px 0; }
#warehouse-view .fl-subgrp-lbl { font-size: 12px; font-weight: 600; color: var(--ink-soft); }
#warehouse-view .fl-subgrp-lbl em { font-style: normal; font-weight: 400; margin-left: 6px; padding: 0 6px; border-radius: 999px; background: var(--hover); }
#warehouse-view .fl-sub[hidden] { display: none; }
#warehouse-view .fl-strip:has(> .fl-parts[open]) > .fl-sup-head { max-width: 420px; }
#warehouse-view .fl-sup-tg { position: absolute; bottom: 6px; right: 6px; border: 1px solid var(--line); border-radius: 999px; background: var(--card, #fff);
  color: var(--accent); font: 600 11.5px/1 inherit; padding: 3px 7px; cursor: pointer; }
#warehouse-view .fl-sup-tg:hover { background: var(--hover); }
#warehouse-view .fl-sup-tg[aria-expanded="true"] { background: var(--accent); color: #fff; border-color: var(--accent); }
#warehouse-view .fl-on-sup { color: var(--accent); font-weight: 600; }
#warehouse-view .fl-inloc { margin-left: 18px; }
#warehouse-view .fl-strip:has(> .fl-parts[open]) > .fl-obj { max-width: 420px; }
#warehouse-view .fl-parts { margin-left: 10px; }
#warehouse-view .fl-parts > summary { font-size: 11.5px; padding: 0; }
#warehouse-view .fl-parts > summary { cursor: pointer; font-size: 12px; color: var(--ink-soft); }
#warehouse-view .fl-grp > summary { cursor: pointer; font-size: 12px; font-weight: 600; color: var(--ink-soft); padding: 2px 0; }
#warehouse-view .fl-grp > summary em { font-style: normal; font-weight: 400; margin-left: 6px; padding: 0 6px; border-radius: 999px; background: var(--hover); }
#warehouse-view .fl-grp[data-group="wire"] > summary, #warehouse-view .fl-grp[data-group="cable"] > summary,
#warehouse-view .fl-grp[data-group="equipment"] > summary, #warehouse-view .fl-grp[data-group="terminal_strip"] > summary,
#warehouse-view .fl-grp[data-group="connector"] > summary { color: #1f5fbf; }
#warehouse-view .fl-grp[data-group="rail"] > summary, #warehouse-view .fl-grp[data-group="mounting_plate"] > summary,
#warehouse-view .fl-grp[data-group="duct"] > summary, #warehouse-view .fl-grp[data-group="accessory"] > summary { color: #8a4b08; }
.wh-id-assoc-line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 4px; cursor: auto; }
.wh-id-modal label.wh-id-assoc-lbl { display: inline-flex; flex-direction: row; align-items: center; gap: 6px; margin: 0; font-size: 12px; color: var(--ink-soft); white-space: nowrap; }
.wh-id-assoc { max-width: 320px; min-height: 26px; padding: 2px 6px; font-size: 12px; }
.wh-id-assoc-done { background: #fdf1e3; color: #8a4b08; border-color: #f0c38d; }
.wh-id-row.changed { border-style: dashed; }
.wh-id-chosen { color: #8a4b08 !important; }
@media (prefers-reduced-motion: reduce) { .wh-id-gfold svg { transition: none; } }
#warehouse-view .cat-badge.wh-subp { background: #efe9fb; color: #5b3fa8; border-color: #cdbff0; }
:root[data-theme="dark"] #warehouse-view .cat-badge.wh-subp, :root[data-theme="etap"] #warehouse-view .cat-badge.wh-subp { background: #2a2140; color: #c9b8f5; border-color: #4a3a75; }
#warehouse-view .cat-empty.wh-nodata { max-width: 780px; width: 100%; margin: 0 auto; }
#warehouse-view .wh-diag { margin: 18px auto 0; border-collapse: collapse; font-size: 13px; text-align: left; min-width: min(640px, 100%); }
#warehouse-view .wh-diag caption { text-align: left; font-weight: 600; margin-bottom: 6px; }
#warehouse-view .wh-diag th, #warehouse-view .wh-diag td { padding: 6px 8px; border-bottom: 1px solid var(--line); }
#warehouse-view .wh-diag th { color: var(--ink-soft); font-weight: 600; font-size: 12px; }
#warehouse-view .wh-diag td:nth-child(n+2):nth-child(-n+4) { text-align: right; font-variant-numeric: tabular-nums; }
#warehouse-view .wh-diag-acts { white-space: nowrap; }
#warehouse-view .wh-diag-acts .cat-link + .cat-link { margin-left: 10px; }
#warehouse-view .wh-diag-note { font-weight: 600; }
#warehouse-view .wh-diag-tree { margin-bottom: 10px; }
#warehouse-view .wh-spinner { width: 28px; height: 28px; border-radius: 50%; border: 3px solid var(--line); border-top-color: var(--accent);
  animation: wh-spin .8s linear infinite; margin: 0 auto 10px; display: block; }
@keyframes wh-spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { #warehouse-view .wh-spinner { animation-duration: 2.4s; } }
#warehouse-view .wh-nodata h3 { margin: 6px 0 4px; font-size: 16px; }
/* origin of the identification (card + inspector) */
#warehouse-view .wh-src { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
#warehouse-view .wh-src-chip { display: inline-flex; align-items: center; gap: 3px; padding: 1px 7px 1px 5px; border-radius: 999px; border: 1px solid var(--line);
  font-size: 11px; line-height: 17px; color: var(--ink-soft); background: var(--panel); white-space: nowrap; }
#warehouse-view .wh-src-ico { width: 11px; height: 11px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linejoin: round; }
#warehouse-view .wh-src-chip.schematic { color: #1f5fbf; border-color: #b9cff2; background: #eef4fd; }
#warehouse-view .wh-src-chip.scene3d { color: #8a4b08; border-color: #f0c38d; background: #fdf1e3; }
#warehouse-view .wh-src-chip.manual { color: #17663a; border-color: #9fd0b3; background: #e7f3ec; }
#warehouse-view .wh-src-chip.assistant { color: #5b3fa8; border-color: #cdbff0; background: #efe9fb; }
:root[data-theme="dark"] #warehouse-view .wh-src-chip:not(.other) { background: transparent; }
#warehouse-view .wh-src-facts { margin-top: 0; }
/* status (lifecycle state) of functions / locations / business objects */
#warehouse-view .wh-lc { display: inline-flex; align-items: center; gap: 3px; border-radius: 6px; padding: 1px 3px; cursor: pointer; font-size: 10px; color: var(--ink-soft); }
#warehouse-view .wh-lc:hover, #warehouse-view .wh-lc:focus-visible { background: var(--hover); outline: none; }
#warehouse-view .wh-lc.none { border: 1px dashed var(--line, #cbd5e1); padding: 1px 6px; font-style: italic; }
#warehouse-view .wh-lc-init { font-style: italic; }
#warehouse-view .fl-lc { margin-left: 6px; }
#warehouse-view .fl-objlc { margin-left: auto; }
#warehouse-view .wh-why-act { margin-left: 8px; font-size: 11px; color: var(--accent); cursor: pointer; text-decoration: underline; }
/* empty state + projects included (one row per project) */
#warehouse-view .wh-empty2 { grid-column: 1 / -1; width: 100%; max-width: 980px; margin: 8px auto; text-align: left; }
#warehouse-view .wh-empty-head { display: flex; align-items: flex-start; gap: 14px; }
#warehouse-view .wh-empty-ico { flex: none; width: 40px; height: 40px; fill: none; stroke: var(--accent); stroke-width: 1.6; }
#warehouse-view .wh-empty-head h3 { margin: 2px 0 4px; font-size: 17px; }
#warehouse-view .wh-empty-head p { margin: 2px 0; padding: 0; max-width: 680px; }
#warehouse-view .wh-empty-acts { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 6px 54px; }
#warehouse-view .wh-empty-acts button { display: inline-flex; align-items: center; gap: 6px; }
#warehouse-view .wh-prow-ico { flex: none; width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linejoin: round; }
#warehouse-view .wh-plist { margin-top: 22px; }
#warehouse-view .wh-plist h4 { margin: 0 0 8px; font-size: 13px; }
#warehouse-view .wh-plist h4 em { font-style: normal; font-weight: 400; color: var(--ink-soft); }
#warehouse-view .wh-plist ul { list-style: none; margin: 0; padding: 0; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
#warehouse-view .wh-prow { display: grid; grid-template-columns: minmax(150px, 1.1fr) minmax(0, 1.6fr) 150px 190px; align-items: center; gap: 12px;
  padding: 9px 12px; border-top: 1px solid var(--line); background: var(--panel); }
#warehouse-view .wh-prow:first-child { border-top: 0; }
#warehouse-view .wh-prow-name { display: flex; align-items: center; gap: 6px; min-width: 0; padding-left: calc(var(--d, 0) * 20px); }
#warehouse-view .wh-prow-name strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#warehouse-view .wh-prow-name .cat-badge { flex: none; }
#warehouse-view .wh-prow-scene { display: flex; align-items: center; gap: 6px; min-width: 0; font-size: 12.5px; color: var(--ink); }
#warehouse-view .wh-prow-scene span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#warehouse-view .wh-prow-scene.none, #warehouse-view .wh-prow-stats.none { color: var(--ink-soft); }
#warehouse-view .wh-prow-stats { font-size: 12.5px; white-space: nowrap; font-variant-numeric: tabular-nums; }
#warehouse-view .wh-prow-acts { display: flex; gap: 6px; justify-content: flex-end; }
#warehouse-view .wh-btn-sm { display: inline-flex; align-items: center; gap: 5px; min-height: 28px; padding: 3px 10px; font-size: 12.5px; white-space: nowrap; }
@media (max-width: 760px) {
  #warehouse-view .wh-prow { grid-template-columns: minmax(0, 1fr) auto; }
  #warehouse-view .wh-prow-scene, #warehouse-view .wh-prow-stats { grid-column: 1; }
  #warehouse-view .wh-prow-acts { grid-column: 2; grid-row: 1 / span 3; }
  #warehouse-view .wh-empty-acts { margin-left: 0; }
}
#warehouse-view .wh-nodata p { max-width: 520px; margin: 4px auto; }
#warehouse-view .wh-load-err { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
#warehouse-view .cat-card.wh-foreign { border-style: dashed; }
#warehouse-view .wh-foreign-msg { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 2px 0 12px; }
#warehouse-view .wh-projects li { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
#warehouse-view .wh-search-box { position: relative; }
#warehouse-view .wh-search-box input { width: 100%; box-sizing: border-box; padding-right: 26px; }
#warehouse-view .wh-search-box input::-webkit-search-cancel-button { display: none; }
#warehouse-view .wh-search-clear { position: absolute; right: 4px; top: 50%; transform: translateY(-50%); border: none; background: none;
  color: var(--ink-soft); font-size: 16px; line-height: 1; cursor: pointer; padding: 2px 6px; }
#warehouse-view .wh-search-clear[hidden] { display: none; }
#warehouse-view .wh-search-clear:hover { color: var(--ink); }
#warehouse-view .cat-tab.wh-found:not(.on) em { background: var(--accent); color: #fff; }
#warehouse-view .wh-search-sum { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin: 0 0 10px; font-size: 13px; color: var(--ink-soft); }
#warehouse-view .wh-search-sum[hidden] { display: none; }
#warehouse-view .cat-card mark { background: #fde68a; color: inherit; border-radius: 2px; padding: 0 1px; }
:root[data-theme="dark"] #warehouse-view .cat-card mark, :root[data-theme="etap"] #warehouse-view .cat-card mark { background: #7c5e10; }
#warehouse-view .wh-pick { position: absolute; left: 8px; top: 8px; width: 18px; height: 18px; border-radius: 4px; z-index: 2;
  border: 1.5px solid var(--ink-soft); background: var(--panel); cursor: pointer; opacity: 0; transition: opacity .12s; box-sizing: border-box; }
#warehouse-view .cat-card:hover .wh-pick, #warehouse-view.wh-picking .wh-pick, #warehouse-view .cat-card.picked .wh-pick { opacity: 1; }
#warehouse-view .cat-card.picked { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent-soft, rgba(37,99,235,.18)); }
#warehouse-view .cat-card.picked .wh-pick { background: var(--accent); border-color: var(--accent); }
#warehouse-view .cat-card.picked .wh-pick::after { content: ""; position: absolute; left: 5px; top: 1px; width: 5px; height: 10px;
  border: solid #fff; border-width: 0 2px 2px 0; transform: rotate(45deg); }
#warehouse-view .wh-selbar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin: 0 0 12px; padding: 8px 12px;
  border: 1px solid var(--accent); border-radius: 8px; background: var(--accent-soft, var(--field)); }
#warehouse-view .wh-selbar[hidden] { display: none; }
#warehouse-view .wh-selbar .wh-sel-detail { color: var(--ink-soft); font-size: 12.5px; }
#warehouse-view .wh-selbar .cat-danger { margin-left: auto; display: inline-flex; align-items: center; gap: 6px; }
#fn-backdrop .wh-sel-list { list-style: none; margin: 0 0 10px; padding: 0; max-height: 220px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; font-size: 13px; }
#fn-backdrop .wh-sel-list .wh-code { font-family: Consolas, "SFMono-Regular", monospace; font-weight: 600; }
@media (hover: none) { #warehouse-view .wh-pick { opacity: 1; } }
#warehouse-view .wh-acts { display: flex; flex-wrap: wrap; gap: 8px; margin: 2px 0 12px; }
#warehouse-view .wh-acts button { display: inline-flex; align-items: center; gap: 6px; }
.wh-act-ico { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; flex: none; }
#warehouse-view .cat-card { position: relative; }
#warehouse-view .cat-card .cat-card-meta { padding-right: 62px; }
#warehouse-view .wh-card-acts { position: absolute; right: 8px; bottom: 8px; display: flex; gap: 4px; opacity: 0; transition: opacity .12s; }
#warehouse-view .cat-card:hover .wh-card-acts, #warehouse-view .cat-card:focus-within .wh-card-acts, #warehouse-view .cat-card.on .wh-card-acts { opacity: 1; }
#warehouse-view .wh-card-act { display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; border-radius: 6px;
  border: 1px solid var(--line); background: var(--panel); color: var(--ink-soft); cursor: pointer; }
#warehouse-view .wh-card-act:hover { color: var(--accent); border-color: var(--accent); }
#warehouse-view .wh-card-act.danger:hover { color: #c62828; border-color: #c62828; }
#fn-backdrop .wh-e-hint { margin: -4px 0 8px; font-size: 12px; }
@media (hover: none) { #warehouse-view .wh-card-acts { opacity: 1; } }
#warehouse-view .wh-ai-slot { flex: 1; min-height: 0; display: flex; flex-direction: column; }
#warehouse-view #panel-assistant.wh-docked { display: flex; flex-direction: column; flex: 1; min-height: 0; padding: 0; }
@media (max-width: 900px) {
  #warehouse-view, #warehouse-view.right-on, #warehouse-view.dock-right.right-on, #warehouse-view.dock-float.right-on,
  #warehouse-view.dock-right, #warehouse-view.dock-float { grid-template-columns: 1fr; grid-auto-rows: auto; overflow-y: auto; }
  #warehouse-view > * { grid-column: auto !important; grid-row: auto !important; }
  #warehouse-view .cat-split { display: none; }
  #warehouse-view .wh-right { height: 70vh; }
}
`;
    document.head.appendChild(st);
  })();
})();
