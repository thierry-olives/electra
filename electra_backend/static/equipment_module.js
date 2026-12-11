"use strict";
/* EtapX Catalog — "Équipements" tab: the equipment catalog (server: electra_backend/equipment.py,
 * routes /parts...). Manufacturer components with their class (breakers, contactors, relays,
 * drives, terminals, cables...), IEC 81346-2 letter and characteristics.
 *  - list with search (the catalog's search field), class (left panel) and manufacturer filters;
 *  - sheet (right panel), create / edit form with the class characteristics + free ones;
 *  - import of manufacturer / distributor files the user downloads with his own account:
 *    CSV / Excel (column mapping), BMEcat XML, ETIM xChange JSON; always previewed first;
 *    plus a code -> label dictionary (e.g. ETIM codes) for readable characteristic names;
 *  - EtapX Schematic: in the element inspector, "Matériel" shows the element's part and
 *    "Choisir dans le catalogue…" assigns a catalog part (select_component, one revision).
 * Uses catalog_module.js (window.electraCatalogUI: tab, modal) and app.js globals
 * (state, callTool, handleToolResult, refreshDiagram, fillDeviceExtras).
 */
(function () {
  const UI = window.electraCatalogUI;
  if (!UI) return;
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));
  const $ = (id) => document.getElementById(id);
  const lang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  const isFr = () => lang() === "fr";

  const TXT = {
    fr: { "cat.tab.parts": "Équipements", "cat.new.part": "Nouvel équipement",
      "eq.title": "Catalogue d'équipements", "eq.sub": "Matériel électrique des fabricants, toutes classes, avec leurs caractéristiques. Commun à tous les projets.",
      "eq.allClasses": "Toutes les classes", "eq.allMans": "Tous les fabricants", "eq.import": "Importer…", "eq.loading": "Chargement…",
      "eq.empty": "Le catalogue est vide. Récupérez les références déjà utilisées dans vos projets, importez un fichier fabricant (CSV, Excel, BMEcat, ETIM xChange) ou créez un équipement.",
      "eq.nomatch": "Aucun équipement ne correspond.", "eq.shown": "{n} équipement(s) affiché(s) sur {t}.", "eq.showMore": "Afficher {k} de plus", "eq.showAll": "Tout afficher ({t})", "eq.preview": "Aperçu des {n} premières lignes — les {t} lignes seront toutes importées.",
      "eq.c.man": "Fabricant", "eq.c.ref": "Référence", "eq.c.des": "Désignation", "eq.c.class": "Classe", "eq.c.chars": "Caractéristiques",
      "eq.f.manufacturer": "Fabricant", "eq.f.reference": "Référence fabricant", "eq.f.designation": "Désignation", "eq.f.description": "Description",
      "eq.f.class_id": "Classe", "eq.f.ean": "EAN / GTIN", "eq.f.supplier": "Fournisseur", "eq.f.supplier_reference": "Référence fournisseur",
      "eq.f.etim_class": "Classe ETIM", "eq.f.eclass": "Classe ECLASS", "eq.f.datasheet_url": "Fiche technique (URL)", "eq.f.lifecycle": "Cycle de vie",
      "eq.lc.active": "Commercialisé", "eq.lc.obsolete": "Obsolète", "eq.iec": "IEC 81346-2", "eq.source": "Origine", "eq.source.manual": "Saisie manuelle",
      "eq.chars": "Caractéristiques", "eq.chars.class": "Caractéristiques de la classe", "eq.chars.extra": "Autres caractéristiques",
      "eq.char.name": "Caractéristique", "eq.char.value": "Valeur", "eq.char.unit": "Unité", "eq.char.add": "+ Caractéristique",
      "eq.datasheet": "Ouvrir la fiche technique", "eq.edit": "Modifier", "eq.delete": "Supprimer", "eq.delete.ask": "Supprimer {m} {r} du catalogue ?",
      "eq.new.title": "Nouvel équipement", "eq.edit.title": "Modifier l'équipement", "eq.save": "Enregistrer", "eq.close": "Fermer",
      "eq.yes": "oui", "eq.no": "non",
      "eq.imp.title": "Importer des équipements", "eq.imp.file": "Fichier", "eq.imp.format": "Format",
      "eq.imp.fmt.auto": "Détection automatique", "eq.imp.fmt.csv": "CSV / texte", "eq.imp.fmt.xlsx": "Excel (.xlsx)",
      "eq.imp.fmt.bmecat": "BMEcat XML", "eq.imp.fmt.etim-json": "ETIM xChange (JSON)",
      "eq.imp.help": "Téléchargez les données produits depuis votre espace fabricant ou distributeur (exports CSV/Excel, BMEcat, ETIM xChange), puis importez le fichier ici. Rien n'est récupéré automatiquement sur Internet.",
      "eq.imp.preview": "Aperçu", "eq.imp.refresh": "Actualiser l'aperçu", "eq.imp.go": "Importer",
      "eq.imp.stats": "{rows} ligne(s) lue(s) : {c} nouvelle(s) référence(s), {u} mise(s) à jour, {e} erreur(s).",
      "eq.imp.done": "Import terminé : {c} référence(s) ajoutée(s), {u} mise(s) à jour.", "eq.imp.mapping": "Correspondance des colonnes",
      "eq.imp.ignore": "(ignorer)", "eq.imp.asChar": "Caractéristique « {h} »", "eq.imp.sheet": "Feuille", "eq.imp.detected": "Format détecté : {f}",
      "eq.imp.labels": "Importer un dictionnaire de libellés (CSV code ; libellé, ex. codes ETIM)…", "eq.imp.labels.done": "{n} libellé(s) importé(s).",
      "eq.imp.errors": "Lignes refusées", "eq.imp.nofile": "Choisissez un fichier.",
      "eq.harvest": "Récupérer depuis les projets…", "eq.harvest.title": "Récupérer les références des projets",
      "eq.harvest.help": "Collecte les références fabricant déjà saisies sur les éléments de vos projets, de vos fonctions et des exemples EtapX Catalog. La classe est proposée d'après le symbole et la désignation ; vérifiez-la ensuite.",
      "eq.harvest.none": "Aucune référence fabricant trouvée dans les projets.", "eq.harvest.origin": "Trouvée dans",
      "eq.qet": "Import collection", "eq.qet.title": "Articles fabricants de la collection",
      "eq.qet.help": "Lit les symboles d'articles fabricants de la collection (dossier 20_manufacturers_articles et bibliothèques fabricants) : fabricant, référence, désignation, description. Chaque équipement garde le lien vers son symbole. Licence CC-BY 3.0 : la mention exigée est portée dans la fiche de chaque équipement importé.",
      "eq.qet.none": "Aucun article fabricant trouvé dans {path}.", "eq.qet.path": "Collection : {path} — {n} symbole(s) d'articles lus.",
      "eq.qet.symbol": "Symbole", "eq.attribution": "Source des données",
      "eq.ix.sec": "Matériel", "eq.ix.none": "Aucun équipement affecté.", "eq.ix.pick": "Choisir dans le catalogue…",
      "eq.ix.fromCat": "Équipement du catalogue", "eq.pick.title": "Choisir un équipement", "eq.pick.search": "Rechercher (référence, désignation, caractéristique)…",
      "eq.pick.assign": "Affecter", "eq.pick.done": "{r} affecté à {d}.", "eq.pick.none": "Aucun équipement. Alimentez le catalogue dans EtapX Catalog › Équipements." },
    en: { "cat.tab.parts": "Equipment", "cat.new.part": "New equipment",
      "eq.title": "Equipment catalog", "eq.sub": "Manufacturers' electrical equipment, every class, with its characteristics. Shared by every project.",
      "eq.allClasses": "All classes", "eq.allMans": "All manufacturers", "eq.import": "Import…", "eq.loading": "Loading…",
      "eq.empty": "The catalog is empty. Collect the references already used in your projects, import a manufacturer file (CSV, Excel, BMEcat, ETIM xChange) or create an item.",
      "eq.nomatch": "No matching equipment.", "eq.shown": "{n} item(s) shown out of {t}.", "eq.showMore": "Show {k} more", "eq.showAll": "Show all ({t})", "eq.preview": "Preview of the first {n} rows — all {t} rows will be imported.",
      "eq.c.man": "Manufacturer", "eq.c.ref": "Reference", "eq.c.des": "Designation", "eq.c.class": "Class", "eq.c.chars": "Characteristics",
      "eq.f.manufacturer": "Manufacturer", "eq.f.reference": "Manufacturer reference", "eq.f.designation": "Designation", "eq.f.description": "Description",
      "eq.f.class_id": "Class", "eq.f.ean": "EAN / GTIN", "eq.f.supplier": "Supplier", "eq.f.supplier_reference": "Supplier reference",
      "eq.f.etim_class": "ETIM class", "eq.f.eclass": "ECLASS class", "eq.f.datasheet_url": "Datasheet (URL)", "eq.f.lifecycle": "Lifecycle",
      "eq.lc.active": "Active", "eq.lc.obsolete": "Obsolete", "eq.iec": "IEC 81346-2", "eq.source": "Source", "eq.source.manual": "Manual entry",
      "eq.chars": "Characteristics", "eq.chars.class": "Class characteristics", "eq.chars.extra": "Other characteristics",
      "eq.char.name": "Characteristic", "eq.char.value": "Value", "eq.char.unit": "Unit", "eq.char.add": "+ Characteristic",
      "eq.datasheet": "Open the datasheet", "eq.edit": "Edit", "eq.delete": "Delete", "eq.delete.ask": "Delete {m} {r} from the catalog?",
      "eq.new.title": "New equipment", "eq.edit.title": "Edit equipment", "eq.save": "Save", "eq.close": "Close",
      "eq.yes": "yes", "eq.no": "no",
      "eq.imp.title": "Import equipment", "eq.imp.file": "File", "eq.imp.format": "Format",
      "eq.imp.fmt.auto": "Automatic detection", "eq.imp.fmt.csv": "CSV / text", "eq.imp.fmt.xlsx": "Excel (.xlsx)",
      "eq.imp.fmt.bmecat": "BMEcat XML", "eq.imp.fmt.etim-json": "ETIM xChange (JSON)",
      "eq.imp.help": "Download the product data from your manufacturer or distributor account (CSV/Excel exports, BMEcat, ETIM xChange), then import the file here. Nothing is fetched from the internet automatically.",
      "eq.imp.preview": "Preview", "eq.imp.refresh": "Refresh the preview", "eq.imp.go": "Import",
      "eq.imp.stats": "{rows} row(s) read: {c} new reference(s), {u} updated, {e} error(s).",
      "eq.imp.done": "Import done: {c} reference(s) added, {u} updated.", "eq.imp.mapping": "Column mapping",
      "eq.imp.ignore": "(ignore)", "eq.imp.asChar": "Characteristic \"{h}\"", "eq.imp.sheet": "Sheet", "eq.imp.detected": "Detected format: {f}",
      "eq.imp.labels": "Import a label dictionary (CSV code ; label, e.g. ETIM codes)…", "eq.imp.labels.done": "{n} label(s) imported.",
      "eq.imp.errors": "Rejected rows", "eq.imp.nofile": "Choose a file.",
      "eq.harvest": "Collect from the projects…", "eq.harvest.title": "Collect the projects' references",
      "eq.harvest.help": "Collects the manufacturer references already entered on the elements of your projects, your functions and the EtapX Catalog examples. The class is proposed from the symbol and designation; check it afterwards.",
      "eq.harvest.none": "No manufacturer reference found in the projects.", "eq.harvest.origin": "Found in",
      "eq.qet": "Import collection", "eq.qet.title": "Manufacturer articles of the collection",
      "eq.qet.help": "Reads the manufacturer article symbols of the collection (20_manufacturers_articles folder and manufacturer libraries): manufacturer, reference, designation, description. Each item keeps the link to its symbol. CC-BY 3.0 licence: the required notice is shown in the record of every imported item.",
      "eq.qet.none": "No manufacturer article found in {path}.", "eq.qet.path": "Collection: {path} — {n} article symbol(s) read.",
      "eq.qet.symbol": "Symbol", "eq.attribution": "Data source",
      "eq.ix.sec": "Equipment", "eq.ix.none": "No equipment assigned.", "eq.ix.pick": "Choose from the catalog…",
      "eq.ix.fromCat": "Catalog equipment", "eq.pick.title": "Choose equipment", "eq.pick.search": "Search (reference, designation, characteristic)…",
      "eq.pick.assign": "Assign", "eq.pick.done": "{r} assigned to {d}.", "eq.pick.none": "No equipment. Fill the catalog in EtapX Catalog › Equipment." },
  };
  // other languages: tab names and buttons (the rest falls back to English)
  const SHORT = {
    de: { "cat.tab.parts": "Betriebsmittel", "cat.new.part": "Neues Betriebsmittel", "eq.title": "Betriebsmittelkatalog", "eq.import": "Importieren…",
      "eq.ix.sec": "Betriebsmittel", "eq.ix.pick": "Aus dem Katalog wählen…" },
    es: { "cat.tab.parts": "Equipos", "cat.new.part": "Nuevo equipo", "eq.title": "Catálogo de equipos", "eq.import": "Importar…",
      "eq.ix.sec": "Equipo", "eq.ix.pick": "Elegir en el catálogo…" },
    it: { "cat.tab.parts": "Apparecchiature", "cat.new.part": "Nuova apparecchiatura", "eq.title": "Catalogo apparecchiature", "eq.import": "Importa…",
      "eq.ix.sec": "Apparecchiatura", "eq.ix.pick": "Scegli dal catalogo…" },
    ja: { "cat.tab.parts": "機器", "cat.new.part": "新しい機器", "eq.title": "機器カタログ", "eq.import": "取り込み…", "eq.ix.sec": "機器", "eq.ix.pick": "カタログから選択…" },
    zh: { "cat.tab.parts": "设备", "cat.new.part": "新建设备", "eq.title": "设备目录", "eq.import": "导入…", "eq.ix.sec": "设备", "eq.ix.pick": "从目录中选择…" },
  };
  if (typeof I18N !== "undefined") {
    for (const [l, keys] of Object.entries(TXT)) if (I18N[l]) Object.assign(I18N[l], keys);
    for (const [l, keys] of Object.entries(SHORT)) if (I18N[l]) Object.assign(I18N[l], keys);
  }

  const FIELDS = ["manufacturer", "reference", "designation", "description", "class_id", "ean", "supplier", "supplier_reference",
    "etim_class", "eclass", "datasheet_url", "lifecycle"];
  const EQ = { classes: null, data: null, cls: "", man: "", q: "", selected: null, part: null, labels: {}, timer: 0, loading: false };
  const clsById = (id) => (EQ.classes || []).find((c) => c.id === id) || (EQ.classes || []).find((c) => c.id === "other") || { id: "other", fr: "Autre", en: "Other", iec: "", chars: [] };
  const clsName = (c) => (isFr() ? c.fr : c.en);
  const charLabel = (cls, key) => {
    const d = (cls.chars || []).find((x) => x.key === key);
    return d ? (isFr() ? d.fr : d.en) : (EQ.labels[key] || key);
  };
  async function api(method, url, body, headers) {
    const res = await fetch(url, { method, body, headers: Object.assign(body && !(body instanceof Blob) && typeof body === "string" ? { "Content-Type": "application/json" } : {}, headers || {}) });
    let r = {};
    try { r = await res.json(); } catch (e) { r = { ok: false }; }
    if (!r.ok) throw new Error((r.errors && r.errors[0] && r.errors[0].message) || `HTTP ${res.status}`);
    return r;
  }
  const json = (o) => JSON.stringify(o);

  // ---- data ------------------------------------------------------------------------------------
  async function loadClasses() {
    if (!EQ.classes) EQ.classes = (await api("GET", "/parts/classes")).classes;
  }
  const PAGE = 300;
  async function load(more) {
    const base = more && EQ.data ? EQ.data.parts : [];
    const offset = base.length;
    const want = more === "all" && EQ.data ? Math.max(1, EQ.data.total - offset) : PAGE;
    const parts = [];
    let d;
    do { // the server sends at most 500 rows per call
      const qs = new URLSearchParams({ q: EQ.q, class: EQ.cls, manufacturer: EQ.man,
        limit: String(Math.min(500, want - parts.length)), offset: String(offset + parts.length) });
      d = await api("GET", `/parts?${qs}`);
      parts.push(...d.parts);
    } while (d.parts.length && parts.length < want && offset + parts.length < d.total);
    EQ.data = { ...d, parts: base.concat(parts) };
  }
  async function enter() {
    EQ.loading = true;
    UI.renderGrid();
    try { await loadClasses(); EQ.q = ($("cat-search").value || "").trim(); await load(); } catch (e) { EQ.data = { parts: [], total: 0, all: 0, classes: {}, manufacturers: [] }; }
    EQ.loading = false;
    rerender();
  }
  function rerender() { if (UI.tab() === "parts") { UI.renderSide(); UI.renderGrid(); UI.renderDetail(); } }
  function search(q) {
    EQ.q = (q || "").trim();
    clearTimeout(EQ.timer);
    EQ.timer = setTimeout(async () => { await load(); rerender(); }, 200);
  }

  // ---- side panel: classes ------------------------------------------------------------------------
  function renderSide(ul) {
    const counts = (EQ.data && EQ.data.classes) || {};
    const all = Object.values(counts).reduce((a, b) => a + b, 0);
    const rows = [["", tr("eq.allClasses"), all, ""]].concat((EQ.classes || []).map((c) => [c.id, clsName(c), counts[c.id] || 0, c.iec]));
    ul.innerHTML = rows.map(([id, label, n, iec], i) => `${i === 1 ? '<li class="cat-sep" aria-hidden="true"></li>' : ""}
      <li><button type="button" class="cat-cat${id === EQ.cls ? " on" : ""}${id ? " fam" : ""}${n ? "" : " zero"}" data-eqcls="${h(id)}">
        <span class="eq-iec">${h(iec || (id ? "·" : "∗"))}</span><span>${h(label)}</span><em>${n}</em></button></li>`).join("");
    ul.querySelectorAll("[data-eqcls]").forEach((b) => {
      b.onclick = async () => { EQ.cls = EQ.cls === b.dataset.eqcls ? "" : b.dataset.eqcls; await load(); rerender(); };
    });
  }

  // ---- list ---------------------------------------------------------------------------------------
  function keyChars(p) {
    const cls = clsById(p.class_id);
    const chars = p.chars || {};
    const keys = (cls.chars || []).map((c) => c.key).filter((k) => chars[k]).concat(Object.keys(chars).filter((k) => !(cls.chars || []).some((c) => c.key === k)));
    return keys.slice(0, 3).map((k) => `${charLabel(cls, k)} : ${chars[k].value}${chars[k].unit ? " " + chars[k].unit : ""}`).join(" · ");
  }
  function renderGrid() {
    const grid = $("cat-grid");
    const cls = EQ.cls ? clsById(EQ.cls) : null;
    $("cat-title").textContent = cls ? `${tr("eq.title")} · ${clsName(cls)}` : tr("eq.title");
    const sub = document.querySelector("#cat-functions .cat-sub");
    if (sub) sub.textContent = tr("eq.sub");
    if (EQ.loading || !EQ.data) { grid.innerHTML = `<div class="eq-wrap"><p class="hint">${h(tr("eq.loading"))}</p></div>`; return; }
    const d = EQ.data;
    const bar = `<div class="eq-bar"><select id="eq-man"><option value="">${h(tr("eq.allMans"))}</option>${d.manufacturers.map((m) =>
      `<option value="${h(m.name)}"${m.name === EQ.man ? " selected" : ""}>${h(m.name)} (${m.count})</option>`).join("")}</select>
      <button type="button" class="eq-btn" id="eq-import">${h(tr("eq.import"))}</button>
      <button type="button" class="eq-btn" id="eq-harvest">${h(tr("eq.harvest"))}</button>
      <button type="button" class="eq-btn" id="eq-qet">${h(tr("eq.qet"))}</button></div>`;
    let body;
    if (!d.all) body = `<div class="eq-empty"><p>${h(tr("eq.empty"))}</p>
      <p class="eq-empty-btns"><button type="button" class="primary" id="eq-qet2">${h(tr("eq.qet"))}</button>
        <button type="button" class="primary" id="eq-harvest2">${h(tr("eq.harvest"))}</button></p><p class="eq-help">${h(tr("eq.harvest.help"))}</p></div>`;
    else if (!d.parts.length) body = `<p class="hint">${h(tr("eq.nomatch"))}</p>`;
    else {
      body = `<div class="eq-table-wrap"><table class="eq-table"><thead><tr><th>${h(tr("eq.c.man"))}</th><th>${h(tr("eq.c.ref"))}</th>
        <th>${h(tr("eq.c.des"))}</th><th>${h(tr("eq.c.class"))}</th><th>${h(tr("eq.c.chars"))}</th></tr></thead><tbody>${d.parts.map((p) => {
          const c = clsById(p.class_id);
          return `<tr class="eq-row${p.id === EQ.selected ? " on" : ""}${p.lifecycle === "obsolete" ? " obsolete" : ""}" data-part="${h(p.id)}" tabindex="0">
            <td>${h(p.manufacturer)}</td><td class="eq-ref">${h(p.reference)}</td><td>${h(p.designation || "")}</td>
            <td><span class="eq-cls"><span class="eq-iec">${h(c.iec || "·")}</span>${h(clsName(c))}</span></td><td class="eq-chars">${h(keyChars(p))}</td></tr>`;
        }).join("")}</tbody></table></div>${d.total > d.parts.length ? `<p class="hint eq-more">${h(tr("eq.shown", { n: d.parts.length, t: d.total }))}
          <button type="button" class="eq-btn" id="eq-more">${h(tr("eq.showMore", { k: Math.min(PAGE, d.total - d.parts.length) }))}</button>
          <button type="button" class="eq-btn" id="eq-all">${h(tr("eq.showAll", { t: d.total }))}</button></p>` : ""}`;
    }
    grid.innerHTML = `<div class="eq-wrap">${bar}${body}</div>`;
    $("eq-man").onchange = async (e) => { EQ.man = e.target.value; await load(); rerender(); };
    $("eq-import").onclick = openImport;
    for (const [id, how] of [["eq-more", true], ["eq-all", "all"]]) {
      const b = $(id);
      if (b) b.onclick = async () => {
        const y = (grid.querySelector(".eq-table-wrap") || {}).scrollTop || 0;
        b.disabled = true;
        try { await load(how); } finally { rerender(); const w = $("cat-grid").querySelector(".eq-table-wrap"); if (w) w.scrollTop = y; }
      };
    }
    $("eq-harvest").onclick = openHarvest;
    if ($("eq-harvest2")) $("eq-harvest2").onclick = openHarvest;
    $("eq-qet").onclick = openQet;
    if ($("eq-qet2")) $("eq-qet2").onclick = openQet;
    grid.querySelectorAll("[data-part]").forEach((r) => {
      r.onclick = () => select(r.dataset.part);
      r.onkeydown = (e) => { if (e.key === "Enter") select(r.dataset.part); };
    });
  }

  async function select(id) {
    EQ.selected = id;
    EQ.part = null;
    UI.renderGrid();
    try {
      const r = await api("GET", `/parts/${id}`);
      if (EQ.selected !== id) return;
      EQ.part = r.part;
      EQ.labels = Object.assign(EQ.labels, r.labels || {});
    } catch (e) { EQ.selected = null; }
    UI.renderDetail();
  }

  // ---- sheet (right panel) --------------------------------------------------------------------------
  function renderDetail() {
    const box = $("cat-detail");
    const p = EQ.part;
    UI.view.classList.toggle("has-detail", !!p);
    if (!p) { box.innerHTML = ""; return; }
    const c = clsById(p.class_id);
    const chars = p.chars || {};
    const classKeys = (c.chars || []).map((x) => x.key);
    const row = (k) => `<dt>${h(charLabel(c, k))}${EQ.labels[k] && charLabel(c, k) !== k ? ` <small>${h(k)}</small>` : ""}</dt><dd>${h(chars[k].value)}${chars[k].unit ? ` <span class="eq-unit">${h(chars[k].unit)}</span>` : ""}</dd>`;
    const facts = [["eq.f.ean", p.ean], ["eq.f.etim_class", p.etim_class ? `${p.etim_class}${EQ.labels[p.etim_class] ? " — " + EQ.labels[p.etim_class] : ""}` : ""],
      ["eq.f.eclass", p.eclass], ["eq.f.supplier", p.supplier], ["eq.f.supplier_reference", p.supplier_reference],
      ["eq.source", p.source === "manual" ? tr("eq.source.manual") : (p.source || "").replace(/^import:/, "").replace(/^collection QElectroTech$/, "collection")],
      ["eq.qet.symbol", p.symbol || ""], ["eq.attribution", p.attribution || ""]].filter(([, v]) => v);
    const ordered = classKeys.filter((k) => chars[k]).concat(Object.keys(chars).filter((k) => !classKeys.includes(k)));
    box.innerHTML = `<header class="cat-detail-head">
        <span class="cat-card-ico eq-big-iec">${h(c.iec || "·")}</span>
        <div><h3>${h(p.manufacturer)} ${h(p.reference)}</h3><span class="cat-detail-badges"><span class="cat-chip">${h(clsName(c))}</span>
          ${p.lifecycle === "obsolete" ? `<span class="cat-badge none">${h(tr("eq.lc.obsolete"))}</span>` : ""}</span></div>
        <button type="button" class="cat-close" id="eq-close" title="${h(tr("eq.close"))}" aria-label="${h(tr("eq.close"))}">×</button></header>
      ${p.designation ? `<p class="cat-desc"><strong>${h(p.designation)}</strong></p>` : ""}${p.description ? `<p class="cat-desc">${h(p.description)}</p>` : ""}
      <h4>${h(tr("eq.chars"))}</h4>${ordered.length ? `<dl class="cat-facts eq-facts">${ordered.map(row).join("")}</dl>` : `<p class="hint">—</p>`}
      ${facts.length ? `<dl class="cat-facts">${facts.map(([k, v]) => `<dt>${h(tr(k))}</dt><dd>${h(v)}</dd>`).join("")}</dl>` : ""}
      ${p.datasheet_url && /^https?:\/\//i.test(p.datasheet_url) ? `<p><a href="${h(p.datasheet_url)}" target="_blank" rel="noopener noreferrer">${h(tr("eq.datasheet"))} ↗</a></p>` : ""}
      <div class="cat-actions"><button type="button" class="primary" id="eq-edit">${h(tr("eq.edit"))}</button>
        <button type="button" class="cat-danger" id="eq-del">${h(tr("eq.delete"))}</button></div>`;
    $("eq-close").onclick = () => { EQ.selected = null; EQ.part = null; UI.renderGrid(); renderDetail(); };
    $("eq-edit").onclick = () => editModal(p);
    $("eq-del").onclick = async () => {
      if (!window.confirm(tr("eq.delete.ask", { m: p.manufacturer, r: p.reference }))) return;
      await api("DELETE", `/parts/${p.id}`);
      EQ.selected = null; EQ.part = null;
      await load(); rerender();
    };
  }

  // ---- create / edit form ---------------------------------------------------------------------------
  function charInput(def, cur) {
    const v = cur ? cur.value : "";
    const id = `eq-ch-${def.key}`;
    if (def.type === "enum") return `<select id="${id}" data-ch="${h(def.key)}"><option value=""></option>${def.values.map((x) =>
      `<option${x === v ? " selected" : ""}>${h(x)}</option>`).join("")}${v && !def.values.includes(v) ? `<option selected>${h(v)}</option>` : ""}</select>`;
    if (def.type === "bool") return `<select id="${id}" data-ch="${h(def.key)}"><option value=""></option><option value="oui"${v === "oui" ? " selected" : ""}>${h(tr("eq.yes"))}</option><option value="non"${v === "non" ? " selected" : ""}>${h(tr("eq.no"))}</option></select>`;
    return `<input type="text" id="${id}" data-ch="${h(def.key)}" value="${h(v)}"${def.type === "num" ? ' inputmode="decimal"' : ""}>`;
  }
  function editModal(part) {
    const p = part || { class_id: EQ.cls || "other", chars: {}, lifecycle: "active" };
    let classId = p.class_id || "other";
    const extraRows = (cls) => Object.entries(p.chars || {}).filter(([k]) => !(cls.chars || []).some((c) => c.key === k));
    const body = () => {
      const cls = clsById(classId);
      const f = (k, type, wide) => `<label class="eq-field${wide ? " wide" : ""}"><span>${h(tr("eq.f." + k))}</span>${type === "area"
        ? `<textarea id="eq-f-${k}" rows="2">${h(p[k] || "")}</textarea>` : `<input type="text" id="eq-f-${k}" value="${h(p[k] || "")}">`}</label>`;
      return `<div class="eq-form">
        ${f("manufacturer")}${f("reference")}
        <label class="eq-field"><span>${h(tr("eq.f.class_id"))}</span><select id="eq-f-class_id">${(EQ.classes || []).map((c) =>
          `<option value="${c.id}"${c.id === classId ? " selected" : ""}>${h(c.iec ? c.iec + " — " : "")}${h(clsName(c))}</option>`).join("")}</select></label>
        ${f("designation")}${f("description", "area", true)}
        ${(cls.chars || []).length ? `<h4 class="wide">${h(tr("eq.chars.class"))}</h4>${cls.chars.map((d) => `<label class="eq-field"><span>${h(isFr() ? d.fr : d.en)}${d.unit ? ` (${h(d.unit)})` : ""}</span>${charInput(d, (p.chars || {})[d.key])}</label>`).join("")}` : ""}
        <h4 class="wide">${h(tr("eq.chars.extra"))}</h4>
        <div class="wide eq-extra" id="eq-extra">${extraRows(cls).map(([k, v]) => extraRow(k, v)).join("")}</div>
        <div class="wide"><button type="button" class="eq-btn" id="eq-add-char">${h(tr("eq.char.add"))}</button></div>
        ${f("ean")}${f("supplier")}${f("supplier_reference")}${f("etim_class")}${f("eclass")}
        <label class="eq-field"><span>${h(tr("eq.f.lifecycle"))}</span><select id="eq-f-lifecycle"><option value="active"${p.lifecycle !== "obsolete" ? " selected" : ""}>${h(tr("eq.lc.active"))}</option>
          <option value="obsolete"${p.lifecycle === "obsolete" ? " selected" : ""}>${h(tr("eq.lc.obsolete"))}</option></select></label>
        ${f("datasheet_url", "", true)}</div>`;
    };
    const extraRow = (k, v) => `<div class="eq-xrow"><input type="text" class="eq-xk" placeholder="${h(tr("eq.char.name"))}" value="${h(k || "")}">
      <input type="text" class="eq-xv" placeholder="${h(tr("eq.char.value"))}" value="${h(v ? v.value : "")}">
      <input type="text" class="eq-xu" placeholder="${h(tr("eq.char.unit"))}" value="${h(v ? v.unit : "")}">
      <button type="button" class="eq-x" aria-label="×">×</button></div>`;
    const read = (bd) => {
      const data = {};
      for (const k of FIELDS) { const el = bd.querySelector(`#eq-f-${k}`); if (el) data[k] = el.value.trim(); }
      const chars = {};
      const cls = clsById(classId);
      bd.querySelectorAll("[data-ch]").forEach((el) => {
        const d = cls.chars.find((x) => x.key === el.dataset.ch);
        if (el.value.trim()) chars[el.dataset.ch] = { value: el.value.trim(), unit: d && d.unit ? d.unit : "" };
      });
      bd.querySelectorAll(".eq-xrow").forEach((r) => {
        const k = r.querySelector(".eq-xk").value.trim(), v = r.querySelector(".eq-xv").value.trim();
        if (k && v) chars[k] = { value: v, unit: r.querySelector(".eq-xu").value.trim() };
      });
      data.chars = chars;
      return data;
    };
    const bd = UI.modal(tr(part ? "eq.edit.title" : "eq.new.title"), `<div id="eq-form-wrap">${body()}</div>`, async (b) => {
      try {
        const data = read(b);
        const r = part ? await api("POST", `/parts/${part.id}`, json(data)) : await api("POST", "/parts", json(data));
        EQ.selected = r.part.id;
        EQ.part = r.part;
        await load();
        rerender();
        return null;
      } catch (e) { return String(e.message || e); }
    }, tr("eq.save"));
    bd.querySelector(".modal").classList.add("eq-modal");
    const wire = () => {
      bd.querySelector("#eq-f-class_id").onchange = (e) => {
        Object.assign(p, read(bd));
        classId = e.target.value;
        p.class_id = classId;
        bd.querySelector("#eq-form-wrap").innerHTML = body();
        wire();
      };
      bd.querySelector("#eq-add-char").onclick = () => { bd.querySelector("#eq-extra").insertAdjacentHTML("beforeend", extraRow("", null)); wireX(); };
      wireX();
    };
    const wireX = () => bd.querySelectorAll(".eq-x").forEach((x) => { x.onclick = () => x.parentElement.remove(); });
    wire();
  }
  function newPart() { loadClasses().then(() => editModal(null)); }

  // ---- import -------------------------------------------------------------------------------------
  const MAP_FIELDS = ["manufacturer", "reference", "designation", "description", "class_id", "ean", "supplier", "supplier_reference",
    "etim_class", "eclass", "datasheet_url"];
  function openImport() {
    const st = { file: null, res: null, mapping: null, sheet: "" };
    const bd = UI.modal(tr("eq.imp.title"), `<p class="eq-help">${h(tr("eq.imp.help"))}</p>
      <div class="eq-form">
        <label class="eq-field wide"><span>${h(tr("eq.imp.file"))}</span><input type="file" id="eq-file" accept=".csv,.txt,.tsv,.xlsx,.xml,.json"></label>
        <label class="eq-field"><span>${h(tr("eq.imp.format"))}</span><select id="eq-fmt">${["auto", "csv", "xlsx", "bmecat", "etim-json"].map((f) =>
          `<option value="${f}">${h(tr("eq.imp.fmt." + f))}</option>`).join("")}</select></label>
      </div>
      <div id="eq-prev"></div>
      <p class="eq-help"><a href="#" id="eq-labels">${h(tr("eq.imp.labels"))}</a><input type="file" id="eq-labels-file" accept=".csv,.txt" hidden></p>`,
    async () => {
      if (!st.file) return tr("eq.imp.nofile");
      try {
        const r = await send(false);
        await load();
        rerender();
        if (typeof setStatus === "function") setStatus(tr("eq.imp.done", { c: r.created, u: r.updated }), "ok");
        return null;
      } catch (e) { return String(e.message || e); }
    }, tr("eq.imp.go"));
    bd.querySelector(".modal").classList.add("eq-modal", "eq-imp");
    const err = (m) => { const el = bd.querySelector("#fn-error"); el.hidden = !m; el.textContent = m || ""; };
    async function send(dry) {
      const qs = new URLSearchParams({ format: bd.querySelector("#eq-fmt").value, dry_run: dry ? "1" : "0", sheet: st.sheet });
      const headers = { "X-File-Name": encodeURIComponent(st.file.name), "Content-Type": "application/octet-stream" };
      if (st.mapping) headers["X-Mapping"] = encodeURIComponent(json(st.mapping));
      return api("POST", `/parts/import?${qs}`, st.file, headers);
    }
    async function preview() {
      err("");
      bd.querySelector("#eq-prev").innerHTML = `<p class="hint">${h(tr("eq.loading"))}</p>`;
      try { st.res = await send(true); } catch (e) { bd.querySelector("#eq-prev").innerHTML = ""; err(String(e.message || e)); return; }
      const r = st.res;
      if (r.mapping && !st.mapping) st.mapping = r.mapping;
      if (r.sheet) st.sheet = r.sheet;
      const fieldOpts = (cur, hdr) => `<option value="">${h(tr("eq.imp.ignore"))}</option>` + MAP_FIELDS.map((f) =>
        `<option value="${f}"${cur === f ? " selected" : ""}>${h(tr("eq.f." + f))}</option>`).join("") +
        `<option value="char:${h(hdr)}"${cur && cur.startsWith("char:") ? " selected" : ""}>${h(tr("eq.imp.asChar", { h: hdr }))}</option>`;
      const sampleCols = ["manufacturer", "reference", "designation", "class_id"];
      bd.querySelector("#eq-prev").innerHTML = `<h4>${h(tr("eq.imp.preview"))}</h4>
        <p class="eq-stats"><strong>${h(tr("eq.imp.detected", { f: tr("eq.imp.fmt." + r.format) }))}</strong> — ${h(tr("eq.imp.stats", { rows: r.rows, c: r.created, u: r.updated, e: r.errors.length }))}</p>
        ${r.sheets && r.sheets.length > 1 ? `<label class="eq-field"><span>${h(tr("eq.imp.sheet"))}</span><select id="eq-sheet">${r.sheets.map((s) => `<option${s === st.sheet ? " selected" : ""}>${h(s)}</option>`).join("")}</select></label>` : ""}
        ${r.headers ? `<h4>${h(tr("eq.imp.mapping"))}</h4><div class="eq-map">${r.headers.map((hd, i) => hd ? `<label class="eq-field"><span>${h(hd)}</span>
            <select data-col="${i}">${fieldOpts((st.mapping || {})[String(i)] || "", hd)}</select></label>` : "").join("")}</div>
          <button type="button" class="eq-btn" id="eq-refresh">${h(tr("eq.imp.refresh"))}</button>` : ""}
        ${r.sample.length ? `<div class="eq-table-wrap"><table class="eq-table small"><thead><tr>${sampleCols.map((c) => `<th>${h(tr("eq.f." + c))}</th>`).join("")}<th>${h(tr("eq.chars"))}</th></tr></thead>
          <tbody>${r.sample.map((s) => `<tr>${sampleCols.map((c) => `<td>${h(c === "class_id" ? clsName(clsById(s.class_id || "other")) : s[c] || "")}</td>`).join("")}
          <td class="eq-chars">${h(Object.entries(s.chars || {}).slice(0, 4).map(([k, v]) => `${EQ.labels[k] || k} : ${v.value}${v.unit ? " " + v.unit : ""}`).join(" · "))}</td></tr>`).join("")}</tbody></table></div>` : ""}
        ${r.errors.length ? `<h4>${h(tr("eq.imp.errors"))}</h4><ul class="eq-errs">${r.errors.slice(0, 10).map((e) => `<li>#${e.row} — ${h(e.message)}</li>`).join("")}</ul>` : ""}`;
      bd.querySelectorAll("[data-col]").forEach((s) => { s.onchange = () => { st.mapping = st.mapping || {}; if (s.value) st.mapping[s.dataset.col] = s.value; else delete st.mapping[s.dataset.col]; }; });
      const rf = bd.querySelector("#eq-refresh");
      if (rf) rf.onclick = preview;
      const sh = bd.querySelector("#eq-sheet");
      if (sh) sh.onchange = () => { st.sheet = sh.value; st.mapping = null; preview(); };
    }
    bd.querySelector("#eq-file").onchange = (e) => { st.file = e.target.files[0] || null; st.mapping = null; st.sheet = ""; if (st.file) preview(); };
    bd.querySelector("#eq-fmt").onchange = () => { st.mapping = null; if (st.file) preview(); };
    bd.querySelector("#eq-labels").onclick = (e) => { e.preventDefault(); bd.querySelector("#eq-labels-file").click(); };
    bd.querySelector("#eq-labels-file").onchange = async (e) => {
      const f = e.target.files[0];
      if (!f) return;
      try {
        const r = await api("POST", "/parts/labels", f, { "X-File-Name": encodeURIComponent(f.name), "Content-Type": "text/csv" });
        err("");
        bd.querySelector("#eq-prev").insertAdjacentHTML("afterbegin", `<p class="cat-msg ok">${h(tr("eq.imp.labels.done", { n: r.count }))}</p>`);
      } catch (x) { err(String(x.message || x)); }
    };
    window.electraEquipment._importDialog = { preview, st };
  }

  // ---- references already used in the projects, the library functions and the examples ----------------
  function openHarvest() { sourceImport("/parts/harvest", "eq.harvest.title", "eq.harvest.help", "eq.harvest.none", true); }
  function openQet() { sourceImport("/parts/qet-collection", "eq.qet.title", "eq.qet.help", "eq.qet.none", false); }
  function sourceImport(url, titleKey, helpKey, noneKey, origins) {
    const bd = UI.modal(tr(titleKey), `<p class="eq-help">${h(tr(helpKey))}</p><div id="eq-hv"><p class="hint">${h(tr("eq.loading"))}</p></div>`,
      async () => {
        try {
          const r = await api("POST", `${url}?dry_run=0`);
          await load();
          rerender();
          if (typeof setStatus === "function") setStatus(tr("eq.imp.done", { c: r.created, u: r.updated }), "ok");
          return null;
        } catch (e) { return String(e.message || e); }
      }, tr("eq.imp.go"));
    bd.querySelector(".modal").classList.add("eq-modal");
    api("POST", `${url}?dry_run=1`).then((r) => {
      const box = bd.querySelector("#eq-hv");
      if (!r.rows) { box.innerHTML = `<p class="hint">${h(tr(noneKey, { path: r.path || "" }))}</p>`; bd.querySelector("#fn-ok").disabled = true; return; }
      box.innerHTML = `${r.path ? `<p class="eq-help">${h(tr("eq.qet.path", { path: r.path, n: r.articles }))}</p>` : ""}
        <p class="eq-stats">${h(tr("eq.imp.stats", { rows: r.rows, c: r.created, u: r.updated, e: r.errors.length }))}</p>
        <div class="eq-table-wrap"><table class="eq-table small"><thead><tr><th>${h(tr("eq.c.man"))}</th><th>${h(tr("eq.c.ref"))}</th><th>${h(tr("eq.c.des"))}</th>
          <th>${h(tr("eq.c.class"))}</th><th>${h(tr(origins ? "eq.harvest.origin" : "eq.qet.symbol"))}</th></tr></thead><tbody>${r.sample.map((s) => `<tr><td>${h(s.manufacturer)}</td>
          <td class="eq-ref">${h(s.reference)}</td><td>${h(s.designation || "")}</td><td>${h(clsName(clsById(s.class_id || "other")))}</td>
          <td class="eq-chars">${h(origins ? (s._origins || []).join(", ") : (s.symbol || "").split("/").slice(-2).join("/"))}</td></tr>`).join("")}</tbody></table></div>
        ${r.rows > r.sample.length ? `<p class="hint">${h(tr("eq.preview", { n: r.sample.length, t: r.rows }))}</p>` : ""}`;
    }).catch((e) => { bd.querySelector("#eq-hv").innerHTML = `<p class="cat-msg err">${h(String(e.message || e))}</p>`; bd.querySelector("#fn-ok").disabled = true; });
  }

  // ---- EtapX Schematic: the element's equipment, and the catalog picker ------------------------------------
  function partSection(container, dev) {
    if (typeof callTool !== "function") return;
    const sec = document.createElement("div");
    sec.className = "inspector-field eq-ix";
    sec.innerHTML = `<label>${h(tr("eq.ix.sec"))}</label><div class="eq-ix-body">…</div>
      <button type="button" class="eq-btn" id="eq-ix-pick">${h(tr("eq.ix.pick"))}</button>`;
    const anchor = container.querySelector("#dev-infos");
    const saveBtn = anchor && anchor.nextElementSibling && anchor.nextElementSibling.tagName === "BUTTON" ? anchor.nextElementSibling : anchor;
    if (saveBtn) saveBtn.after(sec); else container.appendChild(sec);
    callTool("get_device", { device_id: dev.id }).then((r) => {
      if (!r.ok) return;
      const info = r.data.informations || {}, pid = r.data.part_id || "";
      const fromCat = /^part_[0-9a-f]{12}$/.test(pid);
      sec.querySelector(".eq-ix-body").innerHTML = info.manufacturer_reference || info.manufacturer
        ? `<strong>${h(info.manufacturer || "")} ${h(info.manufacturer_reference || "")}</strong>${info.designation ? `<small>${h(info.designation)}</small>` : ""}
           ${fromCat ? `<small class="eq-ix-cat">✓ ${h(tr("eq.ix.fromCat"))}</small>` : ""}`
        : `<span class="hint">${h(tr("eq.ix.none"))}</span>`;
    });
    sec.querySelector("#eq-ix-pick").onclick = () => openPicker(dev);
  }

  function openPicker(dev) {
    let q = "", cls = "", timer = 0;
    const bd = UI.modal(tr("eq.pick.title"), `<div class="eq-pick-bar"><input type="search" id="eq-pick-q" class="palette-search" placeholder="${h(tr("eq.pick.search"))}">
        <select id="eq-pick-cls"></select></div><div id="eq-pick-list" class="eq-pick-list"><p class="hint">${h(tr("eq.loading"))}</p></div>`, null);
    bd.querySelector(".modal").classList.add("eq-modal");
    const run = async () => {
      await loadClasses();
      const sel = bd.querySelector("#eq-pick-cls");
      if (!sel.options.length) sel.innerHTML = `<option value="">${h(tr("eq.allClasses"))}</option>` + EQ.classes.map((c) => `<option value="${c.id}">${h(c.iec ? c.iec + " — " : "")}${h(clsName(c))}</option>`).join("");
      const r = await api("GET", `/parts?${new URLSearchParams({ q, class: cls, limit: "100" })}`);
      const list = bd.querySelector("#eq-pick-list");
      if (!r.all) { list.innerHTML = `<p class="hint">${h(tr("eq.pick.none"))}</p>`; return; }
      list.innerHTML = r.parts.length ? r.parts.map((p) => `<div class="eq-pick-row"><div><strong>${h(p.manufacturer)} ${h(p.reference)}</strong>
          <small>${h(p.designation || "")}${keyChars(p) ? " — " + h(keyChars(p)) : ""}</small></div>
          <button type="button" class="primary" data-assign="${h(p.id)}">${h(tr("eq.pick.assign"))}</button></div>`).join("")
        : `<p class="hint">${h(tr("eq.nomatch"))}</p>`;
      list.querySelectorAll("[data-assign]").forEach((b) => {
        b.onclick = async () => {
          const g = await api("GET", `/parts/${b.dataset.assign}`);
          const res = await callTool("select_component", { device_id: dev.id, part: g.fields, part_id: g.part.id });
          if (await handleToolResult(res, tr("eq.pick.done", { r: `${g.part.manufacturer} ${g.part.reference}`, d: dev.reference || dev.id }))) {
            UI.closeModal();
            if (typeof refreshDiagram === "function") await refreshDiagram();
          }
        };
      });
    };
    bd.querySelector("#eq-pick-q").oninput = (e) => { q = e.target.value.trim(); clearTimeout(timer); timer = setTimeout(run, 200); };
    bd.querySelector("#eq-pick-cls").onchange = (e) => { cls = e.target.value; run(); };
    bd.querySelector("#eq-pick-q").focus();
    run();
  }

  if (typeof window.fillDeviceExtras === "function") {
    const orig = window.fillDeviceExtras;
    window.fillDeviceExtras = async function (container, dev) {
      await orig.apply(this, arguments);
      try {
        if (typeof state !== "undefined" && state.selectedDeviceId === dev.id && container.querySelector("#dev-infos") && !container.parentElement.querySelector(".eq-ix")) {
          partSection(container, dev);
        }
      } catch (e) { /* the inspector stays usable */ }
    };
  }

  window.electraEquipment = {
    count: () => (EQ.data ? EQ.data.all : 0), enter, search, renderSide, renderGrid, renderDetail, newPart, openImport, openPicker, openHarvest, openQet,
    state: () => ({ cls: EQ.cls, man: EQ.man, q: EQ.q, selected: EQ.selected, total: EQ.data ? EQ.data.total : null }),
  };
  // the tab count: known as soon as the catalog opens
  loadClasses().then(load).then(() => { if (UI.active()) UI.renderSide(); }).catch(() => {});
  if (typeof onLanguageChange === "function") onLanguageChange(() => rerender());

  (function injectStyles() {
    const css = document.createElement("style");
    css.textContent = `
.eq-iec { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 5px; background: var(--field);
  border: 1px solid var(--line); font-size: 11px; font-weight: 700; color: var(--accent); flex: none; }
.eq-wrap { grid-column: 1 / -1; min-width: 0; }
.eq-bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }
.eq-bar select { font: inherit; font-size: 13px; padding: 5px 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); }
.eq-more { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 10px; }
.eq-btn { padding: 5px 12px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12.5px; cursor: pointer; }
.eq-btn:hover { background: var(--hover); }
.eq-empty-btns { display: flex; gap: 8px; justify-content: center; flex-wrap: wrap; }
.eq-empty { padding: 32px; border: 1px dashed var(--line); border-radius: 10px; text-align: center; color: var(--ink-soft); background: var(--panel); }
.eq-table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
.eq-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.eq-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); padding: 8px 10px; border-bottom: 1px solid var(--line); white-space: nowrap; }
.eq-table td { padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
.eq-table tbody tr:last-child td { border-bottom: none; }
.eq-table.small { font-size: 12px; }
.eq-row { cursor: pointer; }
.eq-row:hover, .eq-row:focus { background: var(--hover); outline: none; }
.eq-row.on { background: var(--accent-soft); }
.eq-row.obsolete td { color: var(--ink-soft); }
.eq-ref { font-weight: 600; white-space: nowrap; }
.eq-cls { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.eq-chars { color: var(--ink-soft); font-size: 12px; }
.eq-big-iec { font-weight: 800; font-size: 18px; color: var(--accent); }
.eq-facts dt small { color: var(--ink-soft); font-weight: 400; }
.eq-unit { color: var(--ink-soft); }
.modal.eq-modal { width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 48px); overflow-y: auto; }
.eq-form { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 14px; }
.eq-form h4 { margin: 8px 0 0; }
.eq-form .wide, .eq-imp .wide { grid-column: 1 / -1; }
.modal .eq-field { display: flex; flex-direction: column; gap: 3px; margin: 0; font-size: 12px; color: var(--ink-soft); }
.modal .eq-field > input, .modal .eq-field > select, .modal .eq-field > textarea { width: 100%; box-sizing: border-box; font: inherit; font-size: 13px; }
.eq-xrow { display: grid; grid-template-columns: 2fr 2fr 1fr 28px; gap: 6px; margin-bottom: 6px; }
.modal .eq-xrow input { width: 100%; box-sizing: border-box; }
.eq-x { border: none; background: none; color: var(--ink-soft); cursor: pointer; font-size: 16px; }
.eq-help { font-size: 12px; color: var(--ink-soft); margin: 0 0 10px; line-height: 1.45; }
.eq-stats { font-size: 12.5px; }
.eq-map { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 8px 12px; margin-bottom: 8px; }
.eq-errs { font-size: 12px; color: var(--error, #c0392b); margin: 4px 0; padding-left: 18px; }
.eq-pick-bar { display: flex; gap: 8px; margin-bottom: 10px; }
.eq-pick-bar input { flex: 1; }
.eq-pick-list { max-height: 55vh; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.eq-pick-row { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border: 1px solid var(--line); border-radius: 8px; }
.eq-pick-row > div { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.eq-pick-row small { color: var(--ink-soft); font-size: 12px; }
.eq-ix-body { display: flex; flex-direction: column; gap: 2px; margin: 4px 0 8px; font-size: 13px; }
.eq-ix-body small { color: var(--ink-soft); }
.eq-ix-body .eq-ix-cat { color: #1d7a45; }
@media (max-width: 700px) { .eq-form { grid-template-columns: 1fr; } }
`;
    document.head.appendChild(css);
  })();
})();
