"use strict";
/* EtapX Catalog — "Opérations" tab: the manufacturing operations (server: electra_backend/manufacturing_ops.py,
 * routes /library/operations...), classified by trade: mechanical, electrical, assembly.
 *  - the default operations shipped with EtapX (read-only, "Par défaut") and the organisation's own
 *    operations (created, edited, deleted here);
 *  - each customer environment chooses its operations (takes some, removes some, adds its own) in
 *    EtapX Admin › Rules › Manufacturing › Operations; an environment that never chose uses the defaults.
 * Same structure as the equipment tab: catalog_module.js (window.electraCatalogUI) calls count / enter /
 * renderSide / renderGrid / renderDetail / search / newOp.
 */
(function () {
  const UI = window.electraCatalogUI;
  if (!UI) return;
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));
  const $ = (id) => document.getElementById(id);
  const lang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";

  const TXT = {
    fr: { "cat.tab.ops": "Opérations", "cat.new.op": "Nouvelle opération",
      "op.title": "Opérations de fabrication", "op.sub": "Ce que fait l'atelier pour construire une armoire, par métier. Les opérations par défaut évitent de partir de zéro ; chaque environnement client choisit les siennes dans EtapX Admin.",
      "op.cat.all": "Toutes les opérations", "op.cat.mechanical": "Mécanique", "op.cat.electrical": "Électrique", "op.cat.assembly": "Assemblage",
      "op.cat.mechanical.tip": "Enveloppe, plaque, rails, goulottes, jeu de barres, ventilation",
      "op.cat.electrical.tip": "Préparation des fils, câblage, raccordements, repérage, essais",
      "op.cat.assembly.tip": "Kit, montage des appareils, borniers, étiquetage, contrôle final, expédition",
      "op.b.default": "Par défaut", "op.b.org": "Organisation", "op.b.env": "Environnement",
      "op.loading": "Chargement…", "op.nomatch": "Aucune opération ne correspond.",
      "op.f.category": "Métier", "op.f.name": "Nom", "op.f.desc": "Description", "op.f.origin": "Origine", "op.f.author": "Créée par", "op.f.updated": "Modifiée le", "op.f.en": "En anglais",
      "op.origin.reference": "Opération par défaut d'EtapX (lecture seule)", "op.origin.catalog": "Opération de l'organisation",
      "op.readonly": "Lecture seule", "op.edit": "Modifier", "op.save": "Enregistrer", "op.delete": "Supprimer", "op.close": "Fermer",
      "op.copy": "Créer une opération à partir de celle-ci", "op.copy.name": "{n} (copie)",
      "op.delete.ask": "Supprimer l'opération « {n} » du catalogue ?\nLes environnements qui l'utilisent ne la montreront plus.",
      "op.deleted": "Opération supprimée.", "op.deleted.envs": "Opération supprimée ; elle n'apparaît plus dans {n} environnement(s) : {codes}.",
      "op.saved": "Opération enregistrée.", "op.created": "Opération créée.",
      "op.new.title": "Nouvelle opération de fabrication", "op.create": "Créer", "op.err.name": "Donnez un nom à l'opération.",
      "op.env.hint": "Les opérations utilisées par un environnement client se choisissent dans",
      "op.env.link": "EtapX Admin › Règles › Fabrication › Opérations" },
    en: { "cat.tab.ops": "Operations", "cat.new.op": "New operation",
      "op.title": "Manufacturing operations", "op.sub": "What the workshop does to build a cabinet, by trade. The default operations save starting from scratch; each customer environment chooses its own in EtapX Admin.",
      "op.cat.all": "All operations", "op.cat.mechanical": "Mechanical", "op.cat.electrical": "Electrical", "op.cat.assembly": "Assembly",
      "op.cat.mechanical.tip": "Enclosure, plate, rails, ducts, busbars, ventilation",
      "op.cat.electrical.tip": "Wire preparation, wiring, connections, marking, tests",
      "op.cat.assembly.tip": "Kit, device mounting, terminal strips, labelling, final inspection, shipping",
      "op.b.default": "Default", "op.b.org": "Organisation", "op.b.env": "Environment",
      "op.loading": "Loading…", "op.nomatch": "No matching operation.",
      "op.f.category": "Trade", "op.f.name": "Name", "op.f.desc": "Description", "op.f.origin": "Origin", "op.f.author": "Created by", "op.f.updated": "Modified", "op.f.en": "In French",
      "op.origin.reference": "Default EtapX operation (read-only)", "op.origin.catalog": "Operation of the organisation",
      "op.readonly": "Read-only", "op.edit": "Edit", "op.save": "Save", "op.delete": "Delete", "op.close": "Close",
      "op.copy": "Create an operation from this one", "op.copy.name": "{n} (copy)",
      "op.delete.ask": "Delete the operation \"{n}\" from the catalog?\nThe environments using it will no longer show it.",
      "op.deleted": "Operation deleted.", "op.deleted.envs": "Operation deleted; it no longer appears in {n} environment(s): {codes}.",
      "op.saved": "Operation saved.", "op.created": "Operation created.",
      "op.new.title": "New manufacturing operation", "op.create": "Create", "op.err.name": "Give the operation a name.",
      "op.env.hint": "The operations a customer environment uses are chosen in",
      "op.env.link": "EtapX Admin › Rules › Manufacturing › Operations" },
    de: { "cat.tab.ops": "Arbeitsgänge", "cat.new.op": "Neuer Arbeitsgang", "op.title": "Fertigungsarbeitsgänge",
      "op.sub": "Was die Werkstatt für den Bau eines Schaltschranks tut, nach Gewerk. Die Standardarbeitsgänge ersparen den Start bei null; jede Kundenumgebung wählt ihre eigenen in EtapX Admin.",
      "op.cat.all": "Alle Arbeitsgänge", "op.cat.mechanical": "Mechanik", "op.cat.electrical": "Elektrik", "op.cat.assembly": "Montage",
      "op.b.default": "Standard", "op.b.org": "Organisation", "op.b.env": "Umgebung", "op.readonly": "Schreibgeschützt",
      "op.edit": "Bearbeiten", "op.save": "Speichern", "op.delete": "Löschen", "op.close": "Schließen", "op.f.category": "Gewerk", "op.f.name": "Name", "op.f.desc": "Beschreibung",
      "op.new.title": "Neuer Fertigungsarbeitsgang", "op.create": "Anlegen", "op.copy": "Arbeitsgang daraus erstellen",
      "op.env.hint": "Die Arbeitsgänge einer Kundenumgebung werden gewählt in", "op.env.link": "EtapX Admin › Regeln › Fertigung › Arbeitsgänge" },
    es: { "cat.tab.ops": "Operaciones", "cat.new.op": "Nueva operación", "op.title": "Operaciones de fabricación",
      "op.sub": "Lo que hace el taller para construir un armario, por oficio. Las operaciones por defecto evitan empezar de cero; cada entorno cliente elige las suyas en EtapX Admin.",
      "op.cat.all": "Todas las operaciones", "op.cat.mechanical": "Mecánica", "op.cat.electrical": "Eléctrica", "op.cat.assembly": "Montaje",
      "op.b.default": "Por defecto", "op.b.org": "Organización", "op.b.env": "Entorno", "op.readonly": "Solo lectura",
      "op.edit": "Modificar", "op.save": "Guardar", "op.delete": "Eliminar", "op.close": "Cerrar", "op.f.category": "Oficio", "op.f.name": "Nombre", "op.f.desc": "Descripción",
      "op.new.title": "Nueva operación de fabricación", "op.create": "Crear", "op.copy": "Crear una operación a partir de esta",
      "op.env.hint": "Las operaciones de un entorno cliente se eligen en", "op.env.link": "EtapX Admin › Reglas › Fabricación › Operaciones" },
    it: { "cat.tab.ops": "Operazioni", "cat.new.op": "Nuova operazione", "op.title": "Operazioni di produzione",
      "op.sub": "Ciò che fa l'officina per costruire un quadro, per mestiere. Le operazioni predefinite evitano di partire da zero; ogni ambiente cliente sceglie le proprie in EtapX Admin.",
      "op.cat.all": "Tutte le operazioni", "op.cat.mechanical": "Meccanica", "op.cat.electrical": "Elettrica", "op.cat.assembly": "Assemblaggio",
      "op.b.default": "Predefinita", "op.b.org": "Organizzazione", "op.b.env": "Ambiente", "op.readonly": "Sola lettura",
      "op.edit": "Modifica", "op.save": "Salva", "op.delete": "Elimina", "op.close": "Chiudi", "op.f.category": "Mestiere", "op.f.name": "Nome", "op.f.desc": "Descrizione",
      "op.new.title": "Nuova operazione di produzione", "op.create": "Crea", "op.copy": "Crea un'operazione da questa",
      "op.env.hint": "Le operazioni di un ambiente cliente si scelgono in", "op.env.link": "EtapX Admin › Regole › Produzione › Operazioni" },
    ja: { "cat.tab.ops": "作業", "cat.new.op": "新しい作業", "op.title": "製造作業",
      "op.sub": "盤を製作するために工場が行う作業（職種別）。既定の作業でゼロから始める必要はありません。各顧客環境は EtapX Admin で独自の作業を選びます。",
      "op.cat.all": "すべての作業", "op.cat.mechanical": "機械", "op.cat.electrical": "電気", "op.cat.assembly": "組立",
      "op.b.default": "既定", "op.b.org": "組織", "op.b.env": "環境", "op.readonly": "読み取り専用",
      "op.edit": "編集", "op.save": "保存", "op.delete": "削除", "op.close": "閉じる", "op.f.category": "職種", "op.f.name": "名前", "op.f.desc": "説明",
      "op.new.title": "新しい製造作業", "op.create": "作成", "op.copy": "この作業から作成",
      "op.env.hint": "顧客環境の作業は次で選択します:", "op.env.link": "EtapX Admin › ルール › 製造 › 作業" },
    zh: { "cat.tab.ops": "工序", "cat.new.op": "新建工序", "op.title": "制造工序",
      "op.sub": "车间制造电柜所做的工作，按工种分类。默认工序让您无需从零开始；每个客户环境在 EtapX Admin 中选择自己的工序。",
      "op.cat.all": "全部工序", "op.cat.mechanical": "机械", "op.cat.electrical": "电气", "op.cat.assembly": "装配",
      "op.b.default": "默认", "op.b.org": "组织", "op.b.env": "环境", "op.readonly": "只读",
      "op.edit": "编辑", "op.save": "保存", "op.delete": "删除", "op.close": "关闭", "op.f.category": "工种", "op.f.name": "名称", "op.f.desc": "描述",
      "op.new.title": "新建制造工序", "op.create": "创建", "op.copy": "以此创建工序",
      "op.env.hint": "客户环境使用的工序在此选择：", "op.env.link": "EtapX Admin › 规则 › 制造 › 工序" },
  };
  if (typeof I18N !== "undefined") {
    for (const [l, keys] of Object.entries(TXT)) if (I18N[l]) Object.assign(I18N[l], l === "fr" || l === "en" ? keys : Object.assign({}, TXT.en, keys));
  }

  const CATS = ["mechanical", "electrical", "assembly"];
  const CAT_ICONS = {
    all: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    mechanical: '<path d="M14.5 4.5a4 4 0 0 0-5 5L4 15l2 2 1.5 1.5L13 13a4 4 0 0 0 5-5l-2.5 2.5-2-.5-.5-2z"/>',
    electrical: '<path d="M13 3L5 13.5h6L10 21l8-10.5h-6z"/>',
    assembly: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
  };
  const icon = (k, cls) => `<svg class="${cls || "cat-ico"}" viewBox="0 0 24 24" aria-hidden="true">${CAT_ICONS[k] || CAT_ICONS.all}</svg>`;
  const OP = { data: null, cat: "", q: "", selected: null, loading: false, editOpen: null };
  const name = (o) => (lang() !== "fr" && o.name_en ? o.name_en : o.name);
  const desc = (o) => (lang() !== "fr" && o.description_en ? o.description_en : o.description) || "";
  const byId = (id) => ((OP.data && OP.data.operations) || []).find((o) => o.id === id) || null;
  const say = (msg, kind) => { if (typeof setStatus === "function") setStatus(msg, kind || "ok"); };
  const when = (ts) => { try { return ts ? new Date(ts * 1000).toLocaleString(typeof currentLocale === "function" ? currentLocale() : undefined, { dateStyle: "short", timeStyle: "short" }) : ""; } catch (e) { return ""; } };

  async function api(method, url, body) {
    const res = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    let r = {};
    try { r = await res.json(); } catch (e) { r = { ok: false }; }
    if (!r.ok) throw new Error((r.errors && r.errors[0] && r.errors[0].message) || `HTTP ${res.status}`);
    return r;
  }
  const me = () => (window.electraIdentity ? window.electraIdentity() : { name: "", email: "" });

  async function load() {
    OP.data = await api("GET", "/library/operations");
  }
  async function enter() {
    OP.q = ($("cat-search").value || "").trim().toLowerCase();
    if (!OP.data) {
      OP.loading = true;
      UI.renderGrid();
      try { await load(); } catch (e) { OP.data = { categories: [], operations: [] }; }
      OP.loading = false;
    }
    rerender();
  }
  function rerender() { if (UI.tab() === "ops") { UI.renderSide(); UI.renderGrid(); UI.renderDetail(); } }
  function search(q) { OP.q = (q || "").trim().toLowerCase(); UI.renderSide(); UI.renderGrid(); }
  function matching() {
    return ((OP.data && OP.data.operations) || []).filter((o) => !OP.q
      || `${o.name} ${o.name_en || ""} ${o.description} ${o.description_en || ""}`.toLowerCase().includes(OP.q));
  }
  // the tab's count: every operation of the catalog (loaded at the first visit; the defaults before that)
  function count() { return OP.data ? OP.data.operations.length : 0; }

  // ---- side panel: the three trades --------------------------------------------------------------
  function renderSide(ul) {
    const list = matching();
    const n = (c) => (c ? list.filter((o) => o.category === c).length : list.length);
    const rows = [["", tr("op.cat.all"), "all"]].concat(CATS.map((c) => [c, tr("op.cat." + c), c]));
    ul.innerHTML = rows.map(([id, label, ic], i) => `${i === 1 ? '<li class="cat-sep" aria-hidden="true"></li>' : ""}
      <li><button type="button" class="cat-cat${id === OP.cat ? " on" : ""}${id ? " fam" : ""}${n(id) ? "" : " zero"}" data-opcat="${h(id)}"${id ? ` title="${h(tr("op.cat." + id + ".tip"))}"` : ""}>
        ${icon(ic)}<span>${h(label)}</span><em>${n(id)}</em></button></li>`).join("");
    ul.querySelectorAll("[data-opcat]").forEach((b) => {
      b.onclick = () => { const id = b.dataset.opcat; OP.cat = id && OP.cat !== id ? id : ""; UI.renderSide(); UI.renderGrid(); };
    });
  }

  // ---- middle: cards grouped by trade ---------------------------------------------------------------
  const originBadge = (o) => (o.editable ? `<span class="cat-badge mine">${h(tr(o.origin === "environment" ? "op.b.env" : "op.b.org"))}</span>`
    : `<span class="cat-badge ok">${h(tr("op.b.default"))}</span>`);
  function renderGrid() {
    const grid = $("cat-grid");
    $("cat-title").textContent = OP.cat ? `${tr("op.title")} · ${tr("op.cat." + OP.cat)}` : tr("op.title");
    const sub = document.querySelector("#cat-functions .cat-sub");
    if (sub) sub.textContent = tr("op.sub");
    if (OP.loading || !OP.data) { grid.innerHTML = `<p class="hint">${h(tr("op.loading"))}</p>`; return; }
    const list = matching();
    const cats = OP.cat ? [OP.cat] : CATS;
    let html = cats.map((c) => {
      const ops = list.filter((o) => o.category === c);
      if (!ops.length) return "";
      return `<h3 class="op-group">${icon(c, "op-group-ico")}<span>${h(tr("op.cat." + c))}</span><em>${ops.length}</em></h3>` + ops.map((o) =>
        `<button type="button" class="cat-card op-card${o.id === OP.selected ? " on" : ""}" data-op="${h(o.id)}">
          <span class="cat-card-top"><span class="cat-card-ico op-ico-${h(c)}">${icon(c, "cat-card-svg")}</span></span>
          <span class="cat-card-body"><strong>${h(name(o))}</strong><small>${h(desc(o))}</small></span>
          <span class="cat-card-meta">${originBadge(o)}<span class="cat-chip">${h(tr("op.cat." + c))}</span></span></button>`).join("");
    }).join("");
    if (!html) html = `<p class="hint">${h(tr("op.nomatch"))}</p>`;
    grid.innerHTML = html;
    grid.querySelectorAll("[data-op]").forEach((b) => { b.onclick = () => select(b.dataset.op); });
  }
  function select(id) {
    const changed = OP.selected !== id;
    OP.selected = id;
    UI.renderGrid();
    UI.renderDetail();
    if (changed) $("cat-detail").scrollTop = 0;
  }

  // ---- right: the sheet, edited in place like the functions --------------------------------------------
  const catOptions = (cur) => CATS.map((c) => `<option value="${c}"${c === cur ? " selected" : ""}>${h(tr("op.cat." + c))}</option>`).join("");
  function renderDetail() {
    const box = $("cat-detail");
    const o = byId(OP.selected);
    UI.view.classList.toggle("has-detail", !!o);
    if (!o) { box.innerHTML = ""; return; }
    const other = lang() === "fr" ? (o.name_en ? [o.name_en, o.description_en] : null) : (o.name_en ? [o.name, o.description] : null);
    const facts = [
      [tr("op.f.category"), h(tr("op.cat." + o.category))],
      [tr("op.f.origin"), h(tr("op.origin." + (o.editable ? "catalog" : "reference")))],
      o.author ? [tr("op.f.author"), h(o.author)] : null,
      o.editable && o.updated_at ? [tr("op.f.updated"), h(when(o.updated_at))] : null,
      other ? [tr("op.f.en"), `<b>${h(other[0])}</b>${other[1] ? `<br><small>${h(other[1])}</small>` : ""}`] : null,
    ].filter(Boolean);
    box.innerHTML = `<header class="cat-detail-head">
        <span class="cat-card-ico op-ico-${h(o.category)}">${icon(o.category, "cat-card-svg")}</span>
        <div><h3>${h(name(o))}</h3><span class="cat-detail-badges">${originBadge(o)}${o.editable ? "" : `<span class="cat-badge ro">${h(tr("op.readonly"))}</span>`}<span class="cat-chip">${h(tr("op.cat." + o.category))}</span></span></div>
        <button type="button" class="cat-close" id="op-close" title="${h(tr("op.close"))}" aria-label="${h(tr("op.close"))}">×</button></header>
      ${desc(o) ? `<p class="cat-desc">${h(desc(o))}</p>` : ""}
      <dl class="cat-facts">${facts.map(([k, v]) => `<dt>${h(k)}</dt><dd>${v}</dd>`).join("")}</dl>
      ${o.editable ? `<details class="cat-edit" id="op-edit"${OP.editOpen === o.id ? " open" : ""}><summary>${h(tr("op.edit"))}</summary>
          <div class="cat-form">
            <label class="cat-field"><span>${h(tr("op.f.name"))}</span><input type="text" id="op-e-name" value="${h(o.name)}" maxlength="160"></label>
            <label class="cat-field"><span>${h(tr("op.f.category"))}</span><select id="op-e-cat">${catOptions(o.category)}</select></label>
            <label class="cat-field"><span>${h(tr("op.f.desc"))}</span><textarea id="op-e-desc" rows="3" maxlength="2000">${h(o.description)}</textarea></label>
          </div>
          <div class="cat-actions"><button type="button" class="primary" id="op-e-save">${h(tr("op.save"))}</button>
            <button type="button" class="cat-danger" id="op-e-del">${h(tr("op.delete"))}</button></div></details>`
        : `<div class="cat-actions"><button type="button" id="op-copy">${h(tr("op.copy"))}</button></div>`}
      <p class="hint op-env-hint">${h(tr("op.env.hint"))} <a href="#" id="op-env-link">${h(tr("op.env.link"))}</a>.</p>
      <div class="cat-msg err" id="op-err" hidden></div>`;
    $("op-close").onclick = () => { OP.selected = null; UI.renderGrid(); renderDetail(); };
    $("op-env-link").onclick = (e) => {
      e.preventDefault();
      if (typeof window.electraSetModule !== "function") return;
      window.electraSetModule("admin");
      setTimeout(() => { if (window.electraAdmin && window.electraAdmin.setSection) window.electraAdmin.setSection("rules_ops"); }, 200);
    };
    const err = (m) => { const el = $("op-err"); el.hidden = !m; el.textContent = m || ""; };
    if (o.editable) {
      $("op-edit").addEventListener("toggle", (e) => { OP.editOpen = e.target.open ? o.id : null; });
      $("op-e-save").onclick = async () => {
        const nm = $("op-e-name").value.trim();
        if (!nm) { err(tr("op.err.name")); return; }
        try {
          await api("POST", `/library/operations/${o.id}`, { name: nm, category: $("op-e-cat").value, description: $("op-e-desc").value });
          await load(); OP.editOpen = null; rerender(); say(tr("op.saved"));
        } catch (e) { err(String(e.message || e)); }
      };
      $("op-e-del").onclick = async () => {
        if (!window.confirm(tr("op.delete.ask", { n: o.name }))) return;
        try {
          const r = await api("DELETE", `/library/operations/${o.id}`);
          OP.selected = null; await load(); rerender();
          const envs = r.environments || [];
          say(envs.length ? tr("op.deleted.envs", { n: envs.length, codes: envs.map((x) => x.code).join(", ") }) : tr("op.deleted"));
        } catch (e) { err(String(e.message || e)); }
      };
    } else {
      $("op-copy").onclick = () => editModal({ category: o.category, name: tr("op.copy.name", { n: name(o) }), description: desc(o) });
    }
  }

  // ---- creation ---------------------------------------------------------------------------------------
  function editModal(seed) {
    const s = seed || { category: OP.cat || "mechanical", name: "", description: "" };
    UI.modal(tr("op.new.title"), `<div class="cat-form">
        <label class="cat-field"><span>${h(tr("op.f.name"))}</span><input type="text" id="op-n-name" value="${h(s.name)}" maxlength="160"></label>
        <label class="cat-field"><span>${h(tr("op.f.category"))}</span><select id="op-n-cat">${catOptions(s.category)}</select></label>
        <label class="cat-field"><span>${h(tr("op.f.desc"))}</span><textarea id="op-n-desc" rows="3" maxlength="2000">${h(s.description)}</textarea></label></div>`,
    async (bd) => {
      const nm = bd.querySelector("#op-n-name").value.trim();
      if (!nm) return tr("op.err.name");
      try {
        const r = await api("POST", "/library/operations", { name: nm, category: bd.querySelector("#op-n-cat").value,
          description: bd.querySelector("#op-n-desc").value, author: me() });
        await load();
        OP.selected = r.operation.id;
        if (OP.cat && OP.cat !== r.operation.category) OP.cat = "";
        rerender(); say(tr("op.created"));
        return null;
      } catch (e) { return String(e.message || e); }
    }, tr("op.create"));
  }
  function newOp() { editModal(null); }

  window.electraOperations = { count, enter, renderSide, renderGrid, renderDetail, search, newOp, select,
    state: () => ({ cat: OP.cat, selected: OP.selected, n: count() }) };
  // the tab shows its count before its first visit
  load().then(() => { if (UI.active && UI.active()) UI.renderSide(); }).catch(() => { /* shown at the first visit */ });

  const st = document.createElement("style");
  st.textContent = `
#catalog-view .op-group { grid-column: 1 / -1; display: flex; align-items: center; gap: 8px; margin: 6px 0 -2px; font-size: 13px; font-weight: 600; color: var(--ink); }
#catalog-view .op-group:first-child { margin-top: 0; }
#catalog-view .op-group em { font-style: normal; font-weight: 500; font-size: 11.5px; color: var(--ink-soft); }
#catalog-view .op-group-ico { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; color: var(--accent); }
#catalog-view .op-card { min-height: 128px; }
#catalog-view .op-env-hint { margin-top: 14px; }
`;
  document.head.appendChild(st);
})();
