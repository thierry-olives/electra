"use strict";
/* EtapX Catalog — the function library module, next to the schematic editor
 * (EtapX Schematic).
 *
 * The product name in the title bar is a module switcher: "EtapX Schematic"
 * (toolbar + editor) or "EtapX Catalog" (this view). The catalog is
 * independent of the open project (GET /library):
 *   - reference functions: the standard functions of an IEC installation
 *     (electra_backend/function_catalog.py), by family, with their IEC 81346-2
 *     class, components and standards; those with a generator recipe carry a
 *     parameter form and can be inserted ("Schéma disponible"), the others are
 *     "Sans schéma";
 *   - the user's functions (shared by every project of the database): variants
 *     of a standard function (own name / defaults), schematics saved from a
 *     selection in the editor ("Enregistrer comme fonction"), and the
 *     examples pack ("Exemple EtapX Catalog", folios of the QElectroTech example
 *     projects, imported once). They can be edited and deleted.
 * Inserting into the target project is a pipeline proposal: "Prévisualiser"
 * runs generate_circuit / insert_fragment as a dry run (SVG previews of the held
 * revision), "Insérer" commits that exact proposal, "Abandonner" declines it.
 * The functional tree (IEC 81346) moved to EtapX Model (warehouse_module.js).
 *
 * Uses app.js globals: state, getJSON, postJSON, callTool, openProject,
 * goToEntity, afterFolioChange, setStatus, esc. The module is remembered per
 * browser (best effort).
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  // "deducible from the digital twin" attribute of the reference functions (function_catalog.TWIN)
  const TWIN_TXT = {
    fr: { "cat.twin": "Déductible du jumeau", "cat.twin.yes": "Oui", "cat.twin.partial": "Partiel", "cat.twin.no": "Non",
      "cat.twin.all": "Jumeau : toutes", "cat.twin.f.yes": "Jumeau : déductibles", "cat.twin.f.partial": "Jumeau : partielles",
      "cat.twin.f.no": "Jumeau : non déductibles", "cat.twin.tip": "Peut-on savoir que cette fonction existe à partir du jumeau numérique (maquette 3D) ?" },
    en: { "cat.twin": "Deducible from the twin", "cat.twin.yes": "Yes", "cat.twin.partial": "Partial", "cat.twin.no": "No",
      "cat.twin.all": "Twin: all", "cat.twin.f.yes": "Twin: deducible", "cat.twin.f.partial": "Twin: partial",
      "cat.twin.f.no": "Twin: not deducible", "cat.twin.tip": "Can the digital twin (3D model) tell that this function exists?" },
    de: { "cat.twin": "Aus dem Zwilling ableitbar", "cat.twin.yes": "Ja", "cat.twin.partial": "Teilweise", "cat.twin.no": "Nein",
      "cat.twin.all": "Zwilling: alle", "cat.twin.f.yes": "Zwilling: ableitbar", "cat.twin.f.partial": "Zwilling: teilweise",
      "cat.twin.f.no": "Zwilling: nicht ableitbar", "cat.twin.tip": "Lässt sich aus dem digitalen Zwilling (3D-Modell) ableiten, dass diese Funktion existiert?" },
    es: { "cat.twin": "Deducible del gemelo", "cat.twin.yes": "Sí", "cat.twin.partial": "Parcial", "cat.twin.no": "No",
      "cat.twin.all": "Gemelo: todas", "cat.twin.f.yes": "Gemelo: deducibles", "cat.twin.f.partial": "Gemelo: parciales",
      "cat.twin.f.no": "Gemelo: no deducibles", "cat.twin.tip": "¿Permite el gemelo digital (modelo 3D) saber que esta función existe?" },
    it: { "cat.twin": "Deducibile dal gemello", "cat.twin.yes": "Sì", "cat.twin.partial": "Parziale", "cat.twin.no": "No",
      "cat.twin.all": "Gemello: tutte", "cat.twin.f.yes": "Gemello: deducibili", "cat.twin.f.partial": "Gemello: parziali",
      "cat.twin.f.no": "Gemello: non deducibili", "cat.twin.tip": "Il gemello digitale (modello 3D) permette di sapere che questa funzione esiste?" },
    ja: { "cat.twin": "デジタルツインから推定", "cat.twin.yes": "可", "cat.twin.partial": "一部", "cat.twin.no": "不可",
      "cat.twin.all": "ツイン：すべて", "cat.twin.f.yes": "ツイン：推定可", "cat.twin.f.partial": "ツイン：一部",
      "cat.twin.f.no": "ツイン：推定不可", "cat.twin.tip": "デジタルツイン（3Dモデル）からこの機能の存在が分かりますか？" },
    zh: { "cat.twin": "可从数字孪生推断", "cat.twin.yes": "是", "cat.twin.partial": "部分", "cat.twin.no": "否",
      "cat.twin.all": "孪生：全部", "cat.twin.f.yes": "孪生：可推断", "cat.twin.f.partial": "孪生：部分",
      "cat.twin.f.no": "孪生：不可推断", "cat.twin.tip": "能否从数字孪生（3D 模型）得知该功能存在？" },
  };
  if (typeof I18N !== "undefined") {
    for (const [lang, d] of Object.entries(TWIN_TXT)) if (I18N[lang]) Object.assign(I18N[lang], d);
  }
  const $ = (id) => document.getElementById(id);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));
  const MOD_KEY = "electra.module";
  const view = $("catalog-view");
  const modBtn = $("tbar-module");
  if (!view || !modBtn) return;
  const fr = () => typeof PREFS === "undefined" || PREFS.lang === "fr";

  // ---- resizable columns: drag the splitters, double-click to restore -------------
  const SPLIT_KEY = "electra.catalog.cols";
  const SPLITS = {
    // the functions panel can be docked on the right: its splitter then grows it to the left
    side: { prop: "--cat-side-w", def: 240, min: 180, max: 520, col: () => view.querySelector(".cat-side"), dir: () => (view.classList.contains("dock-right") ? -1 : 1) },
    detail: { prop: "--cat-detail-w", def: 360, min: 280, max: 760, col: () => $("cat-detail"), dir: -1 },
  };
  const MAIN_MIN = 320;
  let colWidths = {};
  try { colWidths = JSON.parse(localStorage.getItem(SPLIT_KEY) || "{}") || {}; } catch (e) { colWidths = {}; }
  function clampCol(id, w) {
    const s = SPLITS[id];
    const other = id === "side" ? "detail" : "side";
    const otherCol = SPLITS[other].col();
    const otherW = otherCol && otherCol.offsetParent ? otherCol.getBoundingClientRect().width : 0;
    const room = view.clientWidth - otherW - MAIN_MIN;
    return Math.round(Math.max(s.min, Math.min(s.max, room, w)));
  }
  function applyCol(id, w) {
    if (w == null) view.style.removeProperty(SPLITS[id].prop);
    else view.style.setProperty(SPLITS[id].prop, w + "px");
  }
  function saveCols() { try { localStorage.setItem(SPLIT_KEY, JSON.stringify(colWidths)); } catch (e) { /* this session only */ } }
  Object.keys(SPLITS).forEach((id) => { if (typeof colWidths[id] === "number") applyCol(id, colWidths[id]); });
  view.querySelectorAll(".cat-split").forEach((sp) => {
    const id = sp.dataset.split;
    const s = SPLITS[id];
    if (!s) return;
    sp.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      const col = s.col();
      const startX = e.clientX;
      const startW = col.getBoundingClientRect().width;
      sp.setPointerCapture(e.pointerId);
      sp.classList.add("active");
      document.body.classList.add("col-resizing");
      const move = (ev) => {
        const dir = typeof s.dir === "function" ? s.dir() : s.dir;
        colWidths[id] = clampCol(id, startW + dir * (ev.clientX - startX));
        applyCol(id, colWidths[id]);
      };
      const up = () => {
        sp.removeEventListener("pointermove", move);
        sp.removeEventListener("pointerup", up);
        sp.removeEventListener("pointercancel", up);
        sp.classList.remove("active");
        document.body.classList.remove("col-resizing");
        saveCols();
      };
      sp.addEventListener("pointermove", move);
      sp.addEventListener("pointerup", up);
      sp.addEventListener("pointercancel", up);
    });
    sp.addEventListener("dblclick", () => { delete colWidths[id]; applyCol(id, null); saveCols(); });
  });

  // ---- the functions panel: a dockable panel, like the symbol palette of EtapX Schematic ------------
  // docked on the left (default) or on the right of the catalog, or floating (moved, resized);
  // drag the header to move it, drop it near an edge of the catalog to dock it there;
  // double-click the header or ⧉: float / dock; ▾: collapse. Saved per browser.
  const DOCK_KEY = "electra.catalog.dock";
  const panel = view.querySelector(".cat-dock");
  const DOCK_DEF = () => ({ mode: "left", collapsed: false, side: "left", x: null, y: null, w: 280, h: 480 });
  let dock = DOCK_DEF();
  try {
    const sv = JSON.parse(localStorage.getItem(DOCK_KEY) || "null");
    if (sv && typeof sv === "object") dock = Object.assign(dock, sv);
  } catch (e) { /* default layout */ }
  if (!["left", "right", "float"].includes(dock.mode)) dock.mode = "left";
  if (!["left", "right"].includes(dock.side)) dock.side = "left";
  const saveDock = () => { try { localStorage.setItem(DOCK_KEY, JSON.stringify(dock)); } catch (e) { /* this session only */ } };
  function clampFloat() {
    const vw = window.innerWidth, vh = window.innerHeight;
    dock.w = Math.min(Math.max(dock.w || 280, 200), Math.max(200, vw - 20));
    dock.h = Math.min(Math.max(dock.h || 480, 120), Math.max(120, vh - 20));
    const r = view.getBoundingClientRect();
    if (dock.x == null) dock.x = Math.round(r.left + 24);
    if (dock.y == null) dock.y = Math.round(r.top + 24);
    dock.x = Math.min(Math.max(dock.x, 0), vw - 80);
    dock.y = Math.min(Math.max(dock.y, 0), vh - 40);
  }
  function applyDock() {
    if (!panel) return;
    view.classList.toggle("dock-right", dock.mode === "right");
    view.classList.toggle("dock-float", dock.mode === "float");
    panel.classList.toggle("floating", dock.mode === "float");
    panel.classList.toggle("collapsed", !!dock.collapsed);
    panel.dataset.mode = dock.mode;
    if (dock.mode === "float") {
      clampFloat();
      Object.assign(panel.style, { left: dock.x + "px", top: dock.y + "px", width: dock.w + "px", height: dock.collapsed ? "" : dock.h + "px" });
    } else {
      ["left", "top", "width", "height"].forEach((k) => panel.style.removeProperty(k));
    }
  }
  function toggleFloat() {
    if (dock.mode === "float") dock.mode = dock.side;
    else { dock.side = dock.mode; dock.mode = "float"; }
    applyDock(); saveDock();
  }
  if (panel) {
    const head = panel.querySelector(".dock-head");
    panel.querySelector('[data-act="collapse"]').addEventListener("click", () => { dock.collapsed = !dock.collapsed; applyDock(); saveDock(); });
    panel.querySelector('[data-act="float"]').addEventListener("click", toggleFloat);
    head.addEventListener("dblclick", (e) => { if (!e.target.closest(".dock-btn")) toggleFloat(); });
    const EDGE = 48;
    const dropSide = (x) => {
      const r = view.getBoundingClientRect();
      return x < r.left + EDGE ? "left" : x > r.right - EDGE ? "right" : null;
    };
    head.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest(".dock-btn")) return;
      const start = { x: e.clientX, y: e.clientY };
      const r0 = panel.getBoundingClientRect();
      let moving = false;
      head.setPointerCapture(e.pointerId);
      const move = (ev) => {
        if (!moving) {
          if (Math.abs(ev.clientX - start.x) + Math.abs(ev.clientY - start.y) < 5) return;
          moving = true;
          if (dock.mode !== "float") {  // undock where it is
            dock.side = dock.mode; dock.mode = "float";
            dock.x = r0.left; dock.y = r0.top; dock.w = Math.max(220, r0.width); dock.h = Math.min(r0.height, 560);
          }
          applyDock();
          panel.classList.add("dragging");
        }
        dock.x = Math.round(r0.left + ev.clientX - start.x);
        dock.y = Math.round(r0.top + ev.clientY - start.y);
        clampFloat();
        panel.style.left = dock.x + "px"; panel.style.top = dock.y + "px";
        const ds = dropSide(ev.clientX);
        view.classList.toggle("drop-left", ds === "left");
        view.classList.toggle("drop-right", ds === "right");
      };
      const up = (ev) => {
        head.removeEventListener("pointermove", move);
        head.removeEventListener("pointerup", up);
        head.removeEventListener("pointercancel", up);
        view.classList.remove("drop-left", "drop-right");
        panel.classList.remove("dragging");
        if (!moving) return;
        const ds = ev.type === "pointerup" ? dropSide(ev.clientX) : null;
        if (ds) { dock.mode = ds; dock.side = ds; }
        applyDock(); saveDock();
      };
      head.addEventListener("pointermove", move);
      head.addEventListener("pointerup", up);
      head.addEventListener("pointercancel", up);
    });
    // the floating panel is resized by its corner (CSS resize): remember its size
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
  }
  window.electraCatalogDock = {
    state: () => Object.assign({}, dock),
    set: (mode) => { if (["left", "right", "float"].includes(mode)) { if (mode !== "float") dock.side = mode; dock.mode = mode; applyDock(); saveDock(); } },
    reset: () => { dock = DOCK_DEF(); applyDock(); saveDock(); },
  };

  // ---- icons (simple line drawings, stroke = currentColor) ------------------------
  const ICONS = {
    design: '<path d="M4 20h16"/><rect x="4" y="4" width="16" height="12" rx="1.5"/><path d="M8 12h3l1.5-3 1.5 3h2"/>',
    catalog: '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/><path d="M17 13v8M13 17h8"/>',
    all: '<rect x="4" y="4" width="6" height="6" rx="1"/><rect x="14" y="4" width="6" height="6" rx="1"/><rect x="4" y="14" width="6" height="6" rx="1"/><rect x="14" y="14" width="6" height="6" rx="1"/>',
    lock: '<rect x="5" y="11" width="14" height="9" rx="1.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    ref: '<path d="M5 4.5A1.5 1.5 0 0 1 6.5 3H19v15H6.5A1.5 1.5 0 0 0 5 19.5z"/><path d="M5 19.5A1.5 1.5 0 0 0 6.5 21H19v-3"/><path d="M9 7h6M9 10.5h6"/>',
    mine: '<path d="M12 3.5l2.5 5.2 5.7.7-4.2 3.9 1.1 5.6L12 16.1l-5.1 2.8 1.1-5.6-4.2-3.9 5.7-.7z"/>',
    incoming: '<path d="M12 2.5v6"/><rect x="5.5" y="8.5" width="13" height="7" rx="1"/><path d="M8.5 15.5v6M12 15.5v6M15.5 15.5v6"/>',
    protection: '<path d="M12 3l7 3v5c0 4.6-3 8-7 10-4-2-7-5.4-7-10V6z"/><path d="M12 8v5M12 16v.5"/>',
    earthing: '<path d="M12 3v9M5 12h14M7.5 15.5h9M10 19h4"/>',
    motors: '<circle cx="12" cy="14" r="6"/><path d="M9.5 16.5v-5l2.5 3 2.5-3v5"/><path d="M8 2.5v5M12 2.5v5M16 2.5v5"/>',
    lighting: '<circle cx="12" cy="12" r="6"/><path d="M7.8 7.8l8.4 8.4M16.2 7.8l-8.4 8.4"/><path d="M12 1.5V6M12 18v4.5"/>',
    sockets: '<circle cx="12" cy="12" r="8.5"/><path d="M9 9.5v3.5M15 9.5v3.5M12 16.5v.5"/>',
    hvac: '<path d="M10 14V5a2 2 0 0 1 4 0v9a4 4 0 1 1-4 0z"/><path d="M12 9v7"/><path d="M18 5h3M18 9h2"/>',
    safety: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><path d="M12 3.5v4"/>',
    twin: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
    control: '<rect x="3.5" y="5" width="17" height="14" rx="2"/><circle cx="9" cy="12" r="2.2"/><circle cx="15" cy="12" r="2.2"/>',
    automation: '<rect x="6.5" y="6.5" width="11" height="11" rx="1"/><path d="M9.5 3v3.5M14.5 3v3.5M9.5 17.5V21M14.5 17.5V21M3 9.5h3.5M3 14.5h3.5M17.5 9.5H21M17.5 14.5H21"/>',
    backup: '<rect x="3" y="7" width="16" height="10" rx="2"/><path d="M21 10.5v3"/><path d="M11.5 9l-2.5 3.5h4l-2.5 3.5"/>',
    energy: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
    fragment: '<rect x="3.5" y="4" width="17" height="16" rx="1.5"/><path d="M7 9h4v6H7zM14 8v8M11 12h3"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    star_delta_starter: '<circle cx="12" cy="14" r="6"/><path d="M9 16l3-4 3 4zM12 2.5v4"/>',
    two_speed_dahlander: '<circle cx="12" cy="14" r="6"/><path d="M9.5 16.5v-5l2.5 3 2.5-3v5"/><path d="M6 3l3 3M18 3l-3 3M12 2.5v4"/>',
    vfd_drive: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M4 20 20 4"/><path d="M6.5 9.5c1-1.4 2-1.4 3 0s2 1.4 3 0M12.5 15.5c1-1.4 2-1.4 3 0s2 1.4 3 0"/>',
    psu_24vdc: '<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M3.5 19 20.5 5"/><path d="M6 10c1-1.4 2-1.4 3 0s2 1.4 3 0"/><path d="M13 14.5h5M13 16.8h5"/>',
    control_transformer: '<circle cx="9" cy="12" r="5"/><circle cx="15" cy="12" r="5"/>',
    emergency_stop: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><path d="M12 3.5v4"/>',
    fault_alarm: '<path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    solenoid_valve: '<path d="M4 15l6-4v8zM20 15l-6-4v8zM12 15V6M8 4h8v2H8z"/>',
  };
  const icon = (k, cls) => `<svg class="${cls || "cat-ico"}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k] || ICONS.control}</svg>`;

  const cat = {
    module: "design",
    lib: null,             // GET /library: {families, functions, packs}
    group: "ref",          // explorer tab: "ref" (reference functions) | "mine" (typical schematics)
    family: null,          // optional family inside that scope
    onlySchema: false,
    twin: "",              // "" | "yes" | "partial" | "no": filter on "deducible from the digital twin"
    selected: null,        // function id
    values: {},            // function id -> {param: value} (form state)
    preview: null,         // {fnId, projectId, result, stale, done, folios, error}
    busy: false,
    changed: false,        // the catalog committed something: the editor must reload
    projectId: null,       // target project (insert)
    projects: [],
    view: "functions",     // the catalog has one view (the tree moved to EtapX Model)
    justCreated: null,
    editOpen: null,        // function id whose "Modifier" section is open (kept across re-renders)
  };

  // ---- module switcher (title bar) --------------------------------------------------
  const MODULES = [
    { id: "design", name: "EtapX Schematic", desc: "mod.design.desc" },
    { id: "catalog", name: "EtapX Catalog", desc: "mod.catalog.desc" },
  ];
  // other modules (warehouse_module.js, insight_module.js...) register themselves:
  // {id, name, desc (i18n key), tagline (i18n key), icon (svg paths), viewId,
  //  enter(projectId), projectId()} -- they replace the toolbar + editor like the catalog
  const EXTRA = {};
  // order of the module switcher: Admin, Manage, Catalog, 3DInsight, Design, EtapX Model, Manufacturing, Trace
  const MODULE_ORDER = ["admin", "manage", "catalog", "insight", "design", "warehouse", "manufacturing", "trace"];
  window.electraRegisterModule = (m) => {
    if (EXTRA[m.id]) return;
    EXTRA[m.id] = m;
    // first: listed at the top of the switcher (EtapX Manage)
    MODULES[m.first ? "unshift" : "push"]({ id: m.id, name: m.name, desc: m.desc });
    // fixed order in the switcher (user request); modules not listed go at the end
    const rank = (id) => { const i = MODULE_ORDER.indexOf(id); return i < 0 ? MODULE_ORDER.length : i; };
    MODULES.sort((a, b) => rank(a.id) - rank(b.id));
    if (m.icon) ICONS[m.id] = m.icon;
  };
  const pop = document.createElement("div");
  pop.className = "tbar-pop tbar-mod-pop";
  pop.setAttribute("role", "menu");
  pop.hidden = true;
  modBtn.after(pop);
  pop.addEventListener("click", (e) => e.stopPropagation());

  // ---- how the modules are shown: a list (under the product name) or a popup of tiles; a
  // preference of this browser (settings menu, or the two buttons of the popup header). The
  // launcher button of the title bar (between the settings and the avatar) opens the same choice.
  const LAUNCH_KEY = "electra.modules.view";
  const LAUNCH_TXT = {
    fr: { "mod.move.tip": "Glisser pour déplacer · double-clic : remettre à sa place", "mod.view": "Affichage des modules", "mod.view.list": "Liste", "mod.view.tiles": "Tuiles", "mod.apps.tip": "Modules EtapX" },
    en: { "mod.move.tip": "Drag to move · double-click: back to its place", "mod.view": "Modules display", "mod.view.list": "List", "mod.view.tiles": "Tiles", "mod.apps.tip": "EtapX modules" },
    de: { "mod.move.tip": "Ziehen zum Verschieben · Doppelklick: zurück an seinen Platz", "mod.view": "Anzeige der Module", "mod.view.list": "Liste", "mod.view.tiles": "Kacheln", "mod.apps.tip": "EtapX-Module" },
    es: { "mod.move.tip": "Arrastrar para mover · doble clic: volver a su sitio", "mod.view": "Visualización de los módulos", "mod.view.list": "Lista", "mod.view.tiles": "Mosaicos", "mod.apps.tip": "Módulos EtapX" },
    it: { "mod.move.tip": "Trascina per spostare · doppio clic: torna al suo posto", "mod.view": "Visualizzazione dei moduli", "mod.view.list": "Elenco", "mod.view.tiles": "Riquadri", "mod.apps.tip": "Moduli EtapX" },
    ja: { "mod.move.tip": "ドラッグで移動 · ダブルクリックで元の位置へ", "mod.view": "モジュールの表示", "mod.view.list": "リスト", "mod.view.tiles": "タイル", "mod.apps.tip": "EtapX モジュール" },
    zh: { "mod.move.tip": "拖动以移动 · 双击：回到原位", "mod.view": "模块显示方式", "mod.view.list": "列表", "mod.view.tiles": "磁贴", "mod.apps.tip": "EtapX 模块" },
  };
  if (typeof I18N !== "undefined") for (const [lang, d] of Object.entries(LAUNCH_TXT)) if (I18N[lang]) Object.assign(I18N[lang], d);
  let launchView = "list";
  try { if (localStorage.getItem(LAUNCH_KEY) === "tiles") launchView = "tiles"; } catch (e) { /* default */ }
  const VIEW_ICO = {
    list: '<path d="M8 6h12M8 12h12M8 18h12"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/><circle cx="4" cy="18" r="1"/>',
    tiles: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
  };
  function setLaunchView(v) {
    launchView = v === "tiles" ? "tiles" : "list";
    try { localStorage.setItem(LAUNCH_KEY, launchView); } catch (e) { /* this session only */ }
    const sel = $("pref-modules");
    if (sel) sel.value = launchView;
    if (!pop.hidden) { renderSwitcher(); placePop(); }
  }
  // the launcher button, between the settings gear and the avatar
  const appsSlot = document.createElement("div");
  appsSlot.className = "tbar-slot tbar-apps-slot";
  appsSlot.innerHTML = `<button type="button" class="tbar-icon" id="tbar-apps" aria-haspopup="menu" aria-expanded="false">
    <svg viewBox="0 0 24 24" aria-hidden="true">${[5, 12, 19].map((y) => [5, 12, 19].map((x) => `<circle cx="${x}" cy="${y}" r="1.6"/>`).join("")).join("")}</svg></button>`;
  const idSlot = document.getElementById("tbar-identity") && document.getElementById("tbar-identity").closest(".tbar-slot");
  if (idSlot) idSlot.before(appsSlot); else { const acts = document.querySelector(".tbar-actions"); if (acts) acts.appendChild(appsSlot); }
  const appsBtn = $("tbar-apps");
  const paintAppsTip = () => { appsBtn.title = tr("mod.apps.tip"); appsBtn.setAttribute("aria-label", appsBtn.title); };
  paintAppsTip();
  // the choice in the settings menu too (every module shows it)
  (function prefRow() {
    const menu = $("prefs-menu"), anchorRow = menu && menu.querySelector("#pref-lang") && menu.querySelector("#pref-lang").closest(".pref-row");
    if (!menu || !anchorRow) return;
    const row = document.createElement("label");
    row.className = "pref-row pref-row-modules";
    row.innerHTML = `<span data-i18n="mod.view">${h(tr("mod.view"))}</span><select id="pref-modules">
      <option value="list" data-i18n="mod.view.list">${h(tr("mod.view.list"))}</option><option value="tiles" data-i18n="mod.view.tiles">${h(tr("mod.view.tiles"))}</option></select>`;
    anchorRow.after(row);
    $("pref-modules").value = launchView;
    $("pref-modules").addEventListener("change", (e) => setLaunchView(e.target.value));
  })();

  function renderSwitcher() {
    const tiles = launchView === "tiles";
    pop.classList.toggle("tiles", tiles);
    const toggle = `<span class="tbar-mod-views" role="group" aria-label="${h(tr("mod.view"))}">${["list", "tiles"].map((v) =>
      `<button type="button" class="tbar-mod-view${launchView === v ? " on" : ""}" data-view="${v}" aria-pressed="${launchView === v}" title="${h(tr("mod.view." + v))}">
        <svg viewBox="0 0 24 24" aria-hidden="true">${VIEW_ICO[v]}</svg></button>`).join("")}</span>`;
    pop.innerHTML = `<div class="tbar-pop-head" title="${h(tr("mod.move.tip"))}"><strong>${h(tr("mod.title"))}</strong>${toggle}</div>` +
      (tiles
        ? `<div class="tbar-mod-tiles">${MODULES.map((m) => `<button type="button" role="menuitemradio" aria-checked="${m.id === cat.module}" class="tbar-mod-tile${m.id === cat.module ? " on" : ""}" data-module="${m.id}" title="${h(tr(m.desc))}">
            ${icon(m.id, "tbar-mod-ico")}<strong>${h(m.name.replace(/^EtapX\s+/, ""))}</strong><small>${h(tr(m.desc))}</small></button>`).join("")}</div>`
        : MODULES.map((m) => `<button type="button" role="menuitemradio" aria-checked="${m.id === cat.module}" class="tbar-mod-item${m.id === cat.module ? " on" : ""}" data-module="${m.id}">
          ${icon(m.id, "tbar-mod-ico")}<span class="tbar-mod-text"><strong>${h(m.name)}</strong><small>${h(tr(m.desc))}</small></span>
          <span class="tbar-mod-check">${m.id === cat.module ? icon("check", "tbar-mod-ok") : ""}</span></button>`).join(""));
    pop.querySelectorAll("[data-module]").forEach((b) => {
      // picked in the switcher: a deliberate change of module, not a jump from one -> no "back"
      b.onclick = () => { closeSwitcher(); setModule(b.dataset.module, { noReturn: true }); };
    });
    pop.querySelectorAll("[data-view]").forEach((b) => { b.onclick = () => setLaunchView(b.dataset.view); });
  }
  function closeSwitcher() {
    pop.hidden = true;
    modBtn.setAttribute("aria-expanded", "false");
    appsBtn.setAttribute("aria-expanded", "false");
    appsBtn.classList.remove("open");
  }
  // the palette can be moved by its header (like the notifications and the Annotations panel):
  // moved once, it opens there from both buttons; double-click on its header -> back under its button.
  // Position: this browser's preference.
  const POP_KEY = "electra.modules.pop";
  let popPos = null;
  try { popPos = JSON.parse(localStorage.getItem(POP_KEY) || "null"); } catch (e) { popPos = null; }
  function placePop() {
    if (!popPos) {
      pop.classList.remove("moved");
      Object.assign(pop.style, { position: "", left: "", top: "", right: "" });
      return;
    }
    pop.classList.add("moved");
    const r = pop.getBoundingClientRect();
    const w = r.width || 320, hh = r.height || 200;
    const x = Math.max(8, Math.min(popPos.x, window.innerWidth - w - 8));
    const y = Math.max(8, Math.min(popPos.y, window.innerHeight - Math.min(hh, window.innerHeight - 16) - 8));
    Object.assign(pop.style, { position: "fixed", left: `${x}px`, top: `${y}px`, right: "auto" });
  }
  let popDrag = null;
  pop.addEventListener("pointerdown", (e) => {
    const head = e.target.closest(".tbar-pop-head");
    if (!head || e.button !== 0 || e.target.closest("button")) return;
    const r = pop.getBoundingClientRect();
    popDrag = { dx: e.clientX - r.left, dy: e.clientY - r.top, id: e.pointerId };
    Object.assign(pop.style, { position: "fixed", left: `${r.left}px`, top: `${r.top}px`, right: "auto" });
    pop.classList.add("moved", "dragging");
    head.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  pop.addEventListener("pointermove", (e) => {
    if (!popDrag || e.pointerId !== popDrag.id) return;
    const r = pop.getBoundingClientRect();
    pop.style.left = `${Math.max(88 - r.width, Math.min(e.clientX - popDrag.dx, window.innerWidth - 80))}px`;
    pop.style.top = `${Math.max(0, Math.min(e.clientY - popDrag.dy, window.innerHeight - 40))}px`;
  });
  const endPopDrag = (e) => {
    if (!popDrag || e.pointerId !== popDrag.id) return;
    popDrag = null;
    pop.classList.remove("dragging");
    const r = pop.getBoundingClientRect();
    popPos = { x: Math.round(r.left), y: Math.round(r.top) };
    try { localStorage.setItem(POP_KEY, JSON.stringify(popPos)); } catch (x) { /* this session only */ }
    placePop();
  };
  pop.addEventListener("pointerup", endPopDrag);
  pop.addEventListener("pointercancel", endPopDrag);
  pop.addEventListener("dblclick", (e) => {
    if (!e.target.closest(".tbar-pop-head") || e.target.closest("button")) return;
    popPos = null;
    try { localStorage.removeItem(POP_KEY); } catch (x) { /* this session only */ }
    placePop();
  });
  window.addEventListener("resize", () => { if (!pop.hidden) placePop(); });

  // open under the button that asked: the product name (left) or the launcher (right)
  function openSwitcher(from) {
    document.querySelectorAll(".tbar-pop").forEach((p) => { if (p !== pop) p.hidden = true; });
    const fromApps = from === appsBtn;
    (fromApps ? appsBtn : modBtn).after(pop);
    pop.classList.toggle("from-apps", fromApps);
    renderSwitcher();
    pop.hidden = false;
    placePop();
    (fromApps ? appsBtn : modBtn).setAttribute("aria-expanded", "true");
    if (fromApps) appsBtn.classList.add("open");
  }
  appsBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (!pop.hidden && pop.classList.contains("from-apps")) closeSwitcher(); else openSwitcher(appsBtn);
  });
  if (typeof onLanguageChange === "function") onLanguageChange(() => { paintAppsTip(); if (!pop.hidden) renderSwitcher(); });

  // ---- "back": return to the module that led here (EtapX Model -> 3DInsight, a Manage sheet ->
  // Design, the catalog...), where that module left off. A small history: going back pops it, and
  // reaching a module already in it cuts it there (no A -> B -> A -> B loops) ------------------------
  const backStack = [];
  const BACK_TXT = {
    fr: ["Revenir à {name}", "Retour"], en: ["Back to {name}", "Back"], de: ["Zurück zu {name}", "Zurück"],
    es: ["Volver a {name}", "Volver"], it: ["Torna a {name}", "Indietro"], ja: ["{name} に戻る", "戻る"], zh: ["返回 {name}", "返回"],
  };
  if (typeof I18N !== "undefined") {
    for (const [lang, [tip, short]] of Object.entries(BACK_TXT)) if (I18N[lang]) Object.assign(I18N[lang], { "mod.back.tip": tip, "mod.back": short });
  }
  const backBtn = document.createElement("button");
  backBtn.type = "button";
  backBtn.id = "tbar-back";
  backBtn.className = "tbar-back";
  backBtn.hidden = true;
  pop.after(backBtn);
  function renderBack() {
    const from = cat.returnTo && MODULES.find((m) => m.id === cat.returnTo);
    backBtn.hidden = !from;
    if (backBtn.hidden) return;
    backBtn.title = tr("mod.back.tip", { name: from.name });
    backBtn.setAttribute("aria-label", backBtn.title);
    backBtn.innerHTML = `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3L5 8l5 5"/></svg><span>${h(from.name)}</span>`;
  }
  backBtn.addEventListener("click", () => { if (cat.returnTo) setModule(cat.returnTo, { back: true }); });
  if (typeof onLanguageChange === "function") onLanguageChange(renderBack);
  modBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (pop.hidden || pop.classList.contains("from-apps")) openSwitcher(modBtn);
    else closeSwitcher();
  });
  document.addEventListener("click", closeSwitcher);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeSwitcher(); closeModal(); } });

  // the last active project, shared by every module: the project picked in a module's project picker
  // (xselect.js) or open in EtapX Schematic when leaving it; a module opens on it by default
  const ACTIVE_KEY = "electra.project.active";
  const realPid = (v) => (v && v !== "all" && v !== "none" ? String(v) : null);
  function setActiveProject(v) { const id = realPid(v); if (id) { try { localStorage.setItem(ACTIVE_KEY, id); } catch (e) { /* this session only */ } } }
  function activeProject() { try { return localStorage.getItem(ACTIVE_KEY) || null; } catch (e) { return null; } }
  window.electraSetActiveProject = setActiveProject;
  window.electraActiveProject = activeProject;
  async function setModule(id, opts) {
    opts = opts || {};
    // (not at start-up: the project app.js opens by itself is not one the person chose)
    if (!opts.startup && cat.module === "design" && typeof state !== "undefined" && state.projectId) setActiveProject(state.projectId);
    if (!MODULES.some((m) => m.id === id)) id = "design";  // (a module registered after this call is known by then)
    const was = cat.module;
    // a module that borrowed shared UI (EtapX Manage docks the assistant panel) gives it back
    if (was !== id && EXTRA[was] && EXTRA[was].leave) { try { EXTRA[was].leave(); } catch (e) { /* keep switching */ } }
    cat.module = id;
    // remember where to go back to: only when a module opened this one (a link or button inside it,
    // e.g. EtapX Model -> 3DInsight); the module switcher and the start-up restore clear it
    if (opts.noReturn) backStack.length = 0;
    else if (was && was !== id) {
      const k = backStack.lastIndexOf(id);
      if (k >= 0) backStack.length = k;  // going back (button or not): drop what came after
      else { backStack.push(was); if (backStack.length > 10) backStack.shift(); }
    }
    cat.returnTo = backStack.length ? backStack[backStack.length - 1] : null;
    renderBack();
    document.body.dataset.module = id;
    $("tbar-module-name").textContent = MODULES.find((m) => m.id === id).name;
    view.hidden = id !== "catalog";
    for (const m of Object.values(EXTRA)) { const v = $(m.viewId); if (v) v.hidden = id !== m.id; }
    document.documentElement.removeAttribute("data-booting");  // start-up: the right module is shown now (index.html)
    const tag = document.querySelector(".tbar-tagline");
    if (tag) {
      tag.dataset.i18n = id === "catalog" ? "tbar.tagline.catalog" : EXTRA[id] ? EXTRA[id].tagline : "tbar.tagline";
      tag.textContent = tr(tag.dataset.i18n);
    }
    try { localStorage.setItem(MOD_KEY, id); } catch (e) { /* this session only */ }
    if (id === "catalog") {
      const act = activeProject() || (typeof state !== "undefined" ? state.projectId : null);
      if (act) cat.projectId = act;
      if (opts.select) { cat.selected = opts.select; cat.view = "functions"; }
      await enterCatalog();
    } else if (EXTRA[id]) {
      if (EXTRA[id].enter) await EXTRA[id].enter(activeProject() || (typeof state !== "undefined" ? state.projectId : null));
    } else if (was === "catalog") {
      await syncEditor(opts.noSync ? null : cat.projectId);
    } else if (EXTRA[was]) {
      await syncEditor(opts.noSync || !EXTRA[was].projectId ? null : EXTRA[was].projectId());
    }
  }
  window.electraSetModule = setModule;
  window.electraReturnTo = () => cat.returnTo || null;

  // back to the editor: open the catalog's project, or reload the open one (the
  // catalog may have added folios to it), then let the hidden canvas re-measure
  async function syncEditor(projectId) {
    if (typeof state === "undefined") return;
    if (projectId && projectId !== state.projectId && typeof openProject === "function") {
      await openProject(projectId);
      const sel = $("project-select");
      if (sel) sel.value = projectId;
    } else if (state.projectId && cat.changed && typeof afterFolioChange === "function") {
      await afterFolioChange();
    }
    cat.changed = false;
    window.dispatchEvent(new Event("resize"));
  }

  // ---- data ------------------------------------------------------------------------------
  async function loadProjects() {
    const r = await getJSON("/projects");
    cat.projects = r.projects || [];
    if (!cat.projectId || !cat.projects.some((p) => p.id === cat.projectId)) cat.projectId = cat.projects.length ? cat.projects[0].id : null;
  }
  // the target project, chosen in the function sheet next to "Insert into the project"
  function projectSelectHtml() {
    const opts = cat.projects.length
      ? cat.projects.map((p) => `<option value="${h(p.id)}"${p.id === cat.projectId ? " selected" : ""}>${h(p.title || p.id)}</option>`).join("")
      : `<option value="">${h(tr("cat.noproject"))}</option>`;
    return `<label class="cat-insert-proj"><span>${h(tr("cat.project"))}</span><select id="cat-project"${cat.projects.length ? "" : " disabled"}>${opts}</select></label>`;
  }

  async function loadLibrary() {
    const r = await getJSON("/library");
    if (r.ok) cat.lib = { families: r.families, functions: r.functions, packs: r.packs || [] };
  }

  async function enterCatalog() {
    await Promise.all([loadProjects(), loadLibrary()]);
    switchView("functions", true);
    renderAll();
  }

  const fnById = (id) => ((cat.lib && cat.lib.functions) || []).find((f) => f.id === id);
  const famById = (id) => ((cat.lib && cat.lib.families) || []).find((f) => f.id === id);
  const fName = (f) => (!fr() && f.name_en ? f.name_en : f.name);
  const fDesc = (f) => (!fr() && f.description_en ? f.description_en : f.description);
  const famName = (id) => { const f = famById(id); return f ? (!fr() && f.name_en ? f.name_en : f.name) : id; };
  const hasForm = (f) => f && Object.keys(f.params || {}).length > 0;
  const isExample = (f) => f.editable && /^Exemple (EtapX Catalog|QElectroTech)/.test(f.source || "");
  const iconFor = (f) => (f.kind === "fragment" ? "fragment" : (ICONS[f.recipe] ? f.recipe : f.family));

  function defaultsOf(f) {
    const v = {};
    for (const [k, spec] of Object.entries(f.params || {})) v[k] = spec.default;
    return Object.assign(v, f.defaults || {});
  }
  function valuesOf(f) {
    if (!cat.values[f.id]) cat.values[f.id] = defaultsOf(f);
    return cat.values[f.id];
  }

  // the two tabs of the explorer: the read-only reference functions, the user's typical schematics
  // third tab: the equipment catalog (equipment_module.js, window.electraEquipment)
  // fourth tab: the manufacturing operations (operations_module.js, window.electraOperations)
  const GROUPS = ["ref", "mine", "parts", "ops"];
  const EQ = () => window.electraEquipment;
  const OP = () => window.electraOperations;
  const TAB_KEY = { ref: "cat.tab.ref", mine: "cat.tab.mine", parts: "cat.tab.parts", ops: "cat.tab.ops" };
  const groupOf = (f) => (f.editable ? "mine" : "ref");
  function inGroup(f, id) {
    if (id === "all") return true;
    if (id === "ref") return !f.editable;
    if (id === "mine") return !!f.editable;
    return f.family === id;
  }

  function visible() {
    return filtered().filter((f) => inGroup(f, cat.group) && (!cat.family || f.family === cat.family));
  }

  // functions passing the explorer's filters (schema only, search) -- the base of every count
  function filtered() {
    const q = ($("cat-search").value || "").trim().toLowerCase();
    return ((cat.lib && cat.lib.functions) || []).filter((f) => {
      if (cat.onlySchema && !f.has_schema && !f.editable) return false;  // the filter is for the reference functions only
      if (cat.twin && f.twin !== cat.twin) return false;
      if (!q) return true;
      return `${f.name} ${f.name_en} ${f.description} ${f.components} ${f.standards} ${f.iec_class} ${f.source || ""}`.toLowerCase().includes(q);
    });
  }

  // ---- rendering: side bar --------------------------------------------------------------
  function renderSide() {
    if (!GROUPS.includes(cat.group)) cat.group = "ref";
    view.querySelectorAll("[data-cat-tab]").forEach((b) => {
      const on = b.dataset.catTab === cat.group;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
      const g = b.dataset.catTab;
      const n = g === "parts" ? (EQ() ? EQ().count() : 0) : g === "ops" ? (OP() ? OP().count() : 0) : filtered().filter((f) => inGroup(f, g)).length;
      b.innerHTML = `${h(tr(TAB_KEY[g]))}<em>${n}</em>`;
    });
    renderTwinFilter();
    if (cat.group === "ops") {
      view.querySelector(".cat-toggle").hidden = true;
      const nb1 = $("cat-new").querySelector("[data-i18n]");
      if (nb1) { nb1.dataset.i18n = "cat.new.op"; nb1.textContent = tr("cat.new.op"); }
      if (OP()) OP().renderSide($("cat-categories"));
      return;
    }
    if (cat.group === "parts") {
      view.querySelector(".cat-toggle").hidden = true;
      const nb0 = $("cat-new").querySelector("[data-i18n]");
      if (nb0) { nb0.dataset.i18n = "cat.new.part"; nb0.textContent = tr("cat.new.part"); }
      if (EQ()) EQ().renderSide($("cat-categories"));
      return;
    }
    const ul = $("cat-categories");
    // the families of the active tab; "all families" first
    const inScope = filtered().filter((f) => inGroup(f, cat.group));
    const count = (id) => (id == null ? inScope.length : inScope.filter((f) => f.family === id).length);
    const rows = [[null, tr("cat.fam.all"), "all"]]
      .concat(((cat.lib && cat.lib.families) || []).map((f) => [f.id, famName(f.id), f.id]));
    ul.innerHTML = rows.map(([id, label, ic], i) => `${i === 1 ? '<li class="cat-sep" aria-hidden="true"></li>' : ""}
      <li><button type="button" class="cat-cat${(id || null) === (cat.family || null) ? " on" : ""}${id ? " fam" : ""}${count(id) ? "" : " zero"}" data-cat="${h(id || "")}">${icon(ic)}<span>${h(label)}</span><em>${count(id)}</em></button></li>`).join("");
    ul.querySelectorAll("[data-cat]").forEach((b) => {
      b.onclick = () => {
        const id = b.dataset.cat || null;
        cat.family = id && cat.family !== id ? id : null;  // a second click shows the whole tab again
        if (cat.view !== "functions") switchView("functions");
        renderSide(); renderGrid();
      };
    });
    $("cat-only-schema").checked = cat.onlySchema;
    // "with a schematic only" concerns the functions tab; the typical schematics all have one
    view.querySelector(".cat-toggle").hidden = cat.group === "mine";
    // the creation button follows the tab
    const nb = $("cat-new").querySelector("[data-i18n]");
    if (nb) { nb.dataset.i18n = cat.group === "mine" ? "cat.new.mine" : "cat.new"; nb.textContent = tr(nb.dataset.i18n); }
  }
  function setTab(g) {
    if (!GROUPS.includes(g)) return;
    if (cat.group !== g) { cat.group = g; cat.family = null; }
    renderSide(); renderGrid(); renderDetail();
    if (g === "parts" && EQ()) EQ().enter();
    if (g === "ops" && OP()) OP().enter();
  }

  // ---- rendering: grid ---------------------------------------------------------------------
  function badge(f) {
    if (f.kind === "variant") return `<span class="cat-badge mine">${h(tr("cat.b.variant"))}</span>`;
    if (f.kind === "fragment") return `<span class="cat-badge mine">${h(tr(isExample(f) ? "cat.b.example" : "cat.b.fragment"))}</span>`;
    return f.has_schema ? `<span class="cat-badge ok">${h(tr("cat.b.schema"))}</span>`
      : `<span class="cat-badge none">${h(tr("cat.b.noschema"))}</span>`;
  }

  const twinNote = (f) => (!fr() && f.twin_note_en ? f.twin_note_en : f.twin_note) || "";
  function twinChip(f) {
    if (!f.twin) return "";
    return `<span class="cat-twin t-${h(f.twin)}" title="${h(tr("cat.twin") + " : " + tr("cat.twin." + f.twin) + (twinNote(f) ? " — " + twinNote(f) : ""))}">`
      + `${icon("twin", "cat-twin-ico")}${h(tr("cat.twin." + f.twin))}</span>`;
  }
  function renderTwinFilter() {
    let sel = $("cat-twin-filter");
    const tg = view.querySelector(".cat-toggle");
    if (!sel && tg) {
      sel = document.createElement("select");
      sel.id = "cat-twin-filter";
      sel.className = "cat-twin-filter cat-fn-only";
      tg.insertAdjacentElement("afterend", sel);
      sel.addEventListener("change", () => { cat.twin = sel.value; renderSide(); renderGrid(); });
    }
    if (!sel) return;
    sel.title = tr("cat.twin.tip");
    sel.innerHTML = [["", "cat.twin.all"], ["yes", "cat.twin.f.yes"], ["partial", "cat.twin.f.partial"], ["no", "cat.twin.f.no"]]
      .map(([v, k]) => `<option value="${v}"${v === cat.twin ? " selected" : ""}>${h(tr(k))}</option>`).join("");
    sel.hidden = cat.group === "parts" || cat.group === "ops";
  }

  function renderGrid() {
    if (cat.group === "parts") { if (EQ()) EQ().renderGrid(); return; }
    if (cat.group === "ops") { if (OP()) OP().renderGrid(); return; }
    const grid = $("cat-grid");
    const sub0 = document.querySelector("#cat-functions .cat-sub");  // the equipment / operations tabs change it
    if (sub0) sub0.textContent = tr("cat.sub");
    if (!cat.lib) { grid.innerHTML = `<p class="hint">${h(tr("cat.loading"))}</p>`; return; }
    const scope = tr(cat.group === "mine" ? "cat.tab.mine" : "cat.tab.ref");
    $("cat-title").textContent = cat.family ? `${scope} · ${famName(cat.family)}` : scope;
    const list = visible();
    let html = list.map((f) => `<button type="button" class="cat-card${f.id === cat.selected ? " on" : ""}${f.has_schema ? "" : " no-schema"}" data-fn="${h(f.id)}">
        <span class="cat-card-top"><span class="cat-card-ico">${icon(iconFor(f), "cat-card-svg")}</span>
          ${f.iec_class ? `<span class="cat-iec-tag" title="${h(tr("cat.iec.tip"))}"><span class="cat-iec-lbl">${h(tr("cat.iec"))}</span><span class="cat-iec">${h(f.iec_class)}</span></span>` : ""}</span>
        <span class="cat-card-body"><strong>${h(fName(f))}</strong><small>${h(fDesc(f))}</small></span>
        <span class="cat-card-meta">${badge(f)}${twinChip(f)}<span class="cat-chip">${h(famName(f.family))}</span></span>
      </button>`).join("");
    if (!list.length) html = `<p class="hint">${h(tr(cat.group === "mine" && !cat.family && !filtered().some((f) => f.editable) ? "cat.mine.empty" : "cat.nomatch"))}</p>`;
    grid.innerHTML = html;
    grid.querySelectorAll("[data-fn]").forEach((b) => { b.onclick = () => selectFunction(b.dataset.fn); });
  }

  function selectFunction(id) {
    const changed = cat.selected !== id;
    if (changed) discardPreview();
    cat.selected = id;
    const f = fnById(id);
    if (f && groupOf(f) !== cat.group) { cat.group = groupOf(f); cat.family = null; renderSide(); }
    renderGrid();
    renderDetail();
    if (changed) $("cat-detail").scrollTop = 0;
  }

  // ---- rendering: detail panel ------------------------------------------------------------
  function fieldHtml(key, spec, value) {
    const id = `cat-f-${key}`;
    const lk = `cat.p.${key}`;
    const lab = tr(lk) === lk ? (spec.description || key) : tr(lk);
    const label = `<span>${h(lab)}</span>`;
    if (spec.enum) {
      return `<label class="cat-field">${label}<select id="${id}" data-param="${h(key)}" data-type="enum">` +
        spec.enum.map((v) => { const ek = `cat.e.${key}.${v}`; const el = tr(ek) === ek ? String(v) : tr(ek);
          return `<option value="${h(v)}"${String(v) === String(value) ? " selected" : ""}>${h(el)}</option>`; }).join("") + "</select></label>";
    }
    if (spec.type === "boolean") {
      return `<label class="cat-field cat-check"><input type="checkbox" id="${id}" data-param="${h(key)}" data-type="boolean"${value ? " checked" : ""}>${label}</label>`;
    }
    if (spec.type === "number" || spec.type === "integer") {
      return `<label class="cat-field">${label}<input type="number" id="${id}" data-param="${h(key)}" data-type="${spec.type}" value="${h(value)}" step="${spec.type === "integer" ? 1 : "any"}"></label>`;
    }
    return `<label class="cat-field">${label}<input type="text" id="${id}" data-param="${h(key)}" data-type="string" value="${h(value == null ? "" : value)}"></label>`;
  }

  function readForm() {
    const vals = {};
    const form = $("cat-form");
    if (!form) return vals;
    form.querySelectorAll("[data-param]").forEach((el) => {
      const k = el.dataset.param, ty = el.dataset.type;
      if (ty === "boolean") vals[k] = el.checked;
      else if (ty === "number") { const n = parseFloat(String(el.value).replace(",", ".")); if (!Number.isNaN(n)) vals[k] = n; }
      else if (ty === "integer") { const n = parseInt(el.value, 10); if (!Number.isNaN(n)) vals[k] = n; }
      else vals[k] = el.value;
    });
    return vals;
  }

  function familyOptions(sel) {
    return ((cat.lib && cat.lib.families) || []).map((f) => `<option value="${h(f.id)}"${f.id === sel ? " selected" : ""}>${h(famName(f.id))}</option>`).join("");
  }
  function referenceOptions(sel, family) {
    const refs = ((cat.lib && cat.lib.functions) || []).filter((f) => f.kind === "reference" && (!family || f.family === family));
    return `<option value="">${h(tr("cat.ref.none"))}</option>` +
      refs.map((f) => `<option value="${h(f.id)}"${f.id === sel ? " selected" : ""}>${h(fName(f))}</option>`).join("");
  }

  function renderDetail() {
    if (cat.group === "parts") { if (EQ()) EQ().renderDetail(); return; }
    if (cat.group === "ops") { if (OP()) OP().renderDetail(); return; }
    const box = $("cat-detail");
    const f = fnById(cat.selected);
    view.classList.toggle("has-detail", !!f);
    if (!f) { box.innerHTML = ""; return; }
    const ref = f.reference_id ? fnById(f.reference_id) : null;
    const iecKey = "cat.iec.c." + f.iec_class;
    const facts = [
      f.iec_class ? [tr("cat.iec"), `<span class="cat-iec">${h(f.iec_class)}</span> ${tr(iecKey) === iecKey ? "" : h(tr(iecKey))}`] : null,
      f.components ? [tr("cat.components"), h(f.components)] : null,
      f.standards ? [tr("cat.standards"), h(f.standards)] : null,
      f.twin ? [tr("cat.twin"), `${twinChip(f)}${twinNote(f) ? ` <small class="cat-twin-why">${h(twinNote(f))}</small>` : ""}`] : null,
      ref && f.editable ? [tr("cat.ref"), `<button type="button" class="cat-link" data-goto="${h(ref.id)}">${h(fName(ref))}</button>`] : null,
      f.source ? [tr("cat.source"), h(f.source)] : null,
    ].filter(Boolean);
    const variants = (f.user_variants || []).map(fnById).filter(Boolean);
    let html = `<header class="cat-detail-head">
        <span class="cat-card-ico">${icon(iconFor(f), "cat-card-svg")}</span>
        <div><h3>${h(fName(f))}</h3><span class="cat-detail-badges">${badge(f)}${f.editable ? "" : `<span class="cat-badge ro" title="${h(tr("cat.readonly.tip"))}">${icon("lock", "cat-ro-ico")}${h(tr("cat.readonly"))}</span>`}<span class="cat-chip">${h(famName(f.family))}</span></span></div>
        <button type="button" class="cat-close" id="cat-close" title="${h(tr("cat.close"))}" aria-label="${h(tr("cat.close"))}">×</button>
      </header>
      ${fDesc(f) ? `<p class="cat-desc">${h(fDesc(f))}</p>` : ""}
`;
    const factsHtml = facts.length ? `<dl class="cat-facts">${facts.map(([k, v]) => `<dt>${h(k)}</dt><dd>${v}</dd>`).join("")}</dl>` : "";
    if (f.has_schema) {
      // the function itself, drawn on a scratch project: shown by default, no project touched
      html += `<section class="cat-look"><h4>${h(tr("cat.look"))}</h4>
          <div class="cat-previews" id="cat-thumbs"><p class="hint">${h(tr("cat.look.loading"))}</p></div>
          <p class="cat-look-sum" id="cat-look-sum"></p><ul class="cat-notes" id="cat-look-notes"></ul></section>
        <div class="cat-actions cat-insert-row">
          <button type="button" class="primary" id="cat-insert"${cat.projectId ? "" : " disabled"}>${h(tr("cat.insert"))}</button>
          ${projectSelectHtml()}
        </div>
        ${cat.projectId ? "" : `<p class="hint">${h(tr("cat.needproject"))}</p>`}
        <div id="cat-result"></div>`;
    } else {
      html += `<div class="cat-msg info">${h(tr("cat.noschema.hint"))}</div>
        <div class="cat-actions"><button type="button" id="cat-go-select">${h(tr("cat.goSelect"))}</button></div>
        <div id="cat-result"></div>`;
    }
    if (hasForm(f)) {
      const vals = valuesOf(f);
      html += `<h4>${h(tr(f.kind === "variant" ? "cat.params.variant" : f.editable ? "cat.params" : "cat.params.insert"))}</h4>
        ${f.editable ? "" : `<p class="cat-ro-note">${h(tr("cat.params.ro"))}</p>`}
        <form id="cat-form" class="cat-form">${Object.entries(f.params).map(([k, spec]) => fieldHtml(k, spec, vals[k])).join("")}</form>
        <div class="cat-actions">
          ${f.kind === "variant" ? `<button type="button" id="cat-save-defaults">${h(tr("cat.saveDefaults"))}</button>`
            : `<button type="button" id="cat-save-variant">${h(tr("cat.saveVariant"))}</button>`}
          <button type="button" id="cat-reset">${h(tr("cat.reset"))}</button>
        </div>`;
    }
    html += factsHtml;
    if (variants.length) {
      html += `<h4>${h(tr("cat.myvariants"))}</h4><ul class="cat-variants">${variants.map((v) =>
        `<li><button type="button" class="cat-link" data-goto="${h(v.id)}">${icon(iconFor(v), "cat-ico")}<span>${h(v.name)}</span></button></li>`).join("")}</ul>`;
    }
    if (f.editable) {
      html += `<details class="cat-edit" id="cat-edit"${f.id === cat.justCreated || f.id === cat.editOpen ? " open" : ""}><summary>${h(tr("cat.edit"))}</summary>
        <div class="cat-form">
          <label class="cat-field"><span>${h(tr("cat.f.name"))}</span><input type="text" id="cat-e-name" value="${h(f.name)}" maxlength="120"></label>
          <label class="cat-field"><span>${h(tr("cat.f.family"))}</span><select id="cat-e-family">${familyOptions(f.family)}</select></label>
          <label class="cat-field"><span>${h(tr("cat.f.ref"))}</span><select id="cat-e-ref">${referenceOptions(f.reference_id, null)}</select></label>
          <label class="cat-field"><span>${h(tr("cat.f.iec"))}</span><input type="text" id="cat-e-iec" value="${h(f.iec_class)}" maxlength="4"></label>
          <label class="cat-field"><span>${h(tr("cat.f.desc"))}</span><textarea id="cat-e-desc" rows="3">${h(f.description)}</textarea></label>
        </div>
        <div class="cat-actions">
          <button type="button" class="primary" id="cat-e-save">${h(tr("cat.save"))}</button>
          <button type="button" class="cat-danger" id="cat-e-del">${h(tr("cat.delete"))}</button>
        </div></details>`;
    }
    box.innerHTML = html;

    $("cat-close").onclick = () => { discardPreview(); cat.selected = null; renderGrid(); renderDetail(); };
    box.querySelectorAll("[data-goto]").forEach((b) => { b.onclick = () => selectFunction(b.dataset.goto); });
    if (f.editable) {
      $("cat-edit").addEventListener("toggle", (e) => { cat.editOpen = e.target.open ? f.id : null; });
      $("cat-e-save").onclick = () => saveEdits(f);
      $("cat-e-del").onclick = () => removeFunction(f);
    }
    if (hasForm(f)) {
      $("cat-reset").onclick = () => { cat.values[f.id] = defaultsOf(f); discardPreview(); renderDetail(); };
      $("cat-form").addEventListener("input", () => {
        cat.values[f.id] = Object.assign(valuesOf(f), readForm());
        if (cat.preview && !cat.preview.done) { discardPreview(); renderResult(); }
        scheduleLook(f);
      });
      $("cat-form").addEventListener("submit", (e) => { e.preventDefault(); loadLook(f); });
      if ($("cat-save-defaults")) $("cat-save-defaults").onclick = () => saveDefaults(f);
      if ($("cat-save-variant")) $("cat-save-variant").onclick = () => openVariantModal(f);
    }
    if ($("cat-insert")) $("cat-insert").onclick = runInsert;
    if ($("cat-project")) {
      $("cat-project").onchange = (e) => {
        discardPreview();
        cat.projectId = e.target.value || null;
        renderResult();
        const ins = $("cat-insert");
        if (ins) ins.disabled = !cat.projectId;
      };
    }
    if ($("cat-go-select")) $("cat-go-select").onclick = () => setModule("design");
    cat.justCreated = null;
    renderResult();
    if (f.has_schema) loadLook(f);
  }

  // ---- default preview: the function drawn on a scratch project (POST /library/functions/{id}/preview)
  let lookTimer = null, lookToken = 0, lookUrls = [];
  function scheduleLook(f) {
    clearTimeout(lookTimer);
    lookTimer = setTimeout(() => loadLook(f), 450);
  }

  async function loadLook(f) {
    const token = ++lookToken;
    const box = $("cat-thumbs");
    if (!box) return;
    box.classList.add("loading");
    let r;
    try {
      r = await postJSON(`/library/functions/${encodeURIComponent(f.id)}/preview`, hasForm(f) ? { params: Object.assign({}, valuesOf(f)) } : {});
    } catch (e) {
      r = { ok: false, errors: [{ message: String(e.message || e) }] };
    }
    if (token !== lookToken || cat.selected !== f.id || !$("cat-thumbs")) return;
    const thumbs = $("cat-thumbs");
    thumbs.classList.remove("loading");
    lookUrls.forEach((u) => URL.revokeObjectURL(u));
    lookUrls = [];
    if (!r.ok) {
      thumbs.innerHTML = `<div class="cat-msg err">${h(errText(r))}</div>`;
      $("cat-look-sum").textContent = "";
      $("cat-look-notes").innerHTML = "";
      return;
    }
    thumbs.innerHTML = "";
    for (const fo of r.folios || []) {
      const url = URL.createObjectURL(new Blob([fo.svg], { type: "image/svg+xml" }));
      lookUrls.push(url);
      const fig = document.createElement("figure");
      fig.innerHTML = `<img src="${url}" alt="${h(tr("cat.previewOf", { title: fo.title }))}"><figcaption>${h(fo.title)}</figcaption>`;
      fig.querySelector("img").onclick = () => (typeof aiZoom === "function" ? aiZoom(url) : window.open(url, "_blank"));
      thumbs.appendChild(fig);
    }
    thumbs.classList.toggle("single", (r.folios || []).length === 1);
    $("cat-look-sum").textContent = (fr() ? r.summary : (r.summary_en || r.summary)) || "";
    const notes = fr() ? r.notes : ((r.notes_en && r.notes_en.length) ? r.notes_en : r.notes);
    $("cat-look-notes").innerHTML = (notes || []).map((n) => `<li>${h(n)}</li>`).join("");
  }

  function renderResult() {
    const box = $("cat-result");
    if (!box) return;
    const p = cat.preview;
    if (!p || p.fnId !== cat.selected) { box.innerHTML = ""; return; }
    if (p.error) { box.innerHTML = `<div class="cat-msg err">${h(p.error)}</div>`; return; }
    if (p.blocked) {
      box.innerHTML = `<div class="cat-msg err">${h(tr("cat.insert.blocked"))}</div>` +
        p.blocked.map((e) => `<div class="cat-msg err">DRC ${h(e.rule_id || e.code || "")}: ${h(e.message)}</div>`).join("");
      return;
    }
    if (p.done) {
      box.innerHTML = `<div class="cat-msg ok">${h(tr("cat.inserted", { n: p.folios.length }))}</div>
        ${p.warnings ? `<div class="cat-msg warn">${h(tr("cat.drcwarn", { n: p.warnings }))}</div>` : ""}
        <div class="cat-actions"><button type="button" class="primary" id="cat-open">${h(tr("cat.open"))}</button></div>`;
      $("cat-open").onclick = openInDesign;
    }
  }

  // ---- insert into the target project: one pipeline command (DRC-checked, one revision) ----------
  async function runInsert() {
    const f = fnById(cat.selected);
    if (!f || !cat.projectId || cat.busy) return;
    discardPreview();
    cat.busy = true;
    const btn = $("cat-insert");
    if (btn) { btn.disabled = true; btn.textContent = tr("cat.inserting"); }
    const pid = cat.projectId;
    try {
      let body;
      if (f.kind === "fragment") {
        const full = await getJSON(`/library/functions/${encodeURIComponent(f.id)}?fragment=1`);
        if (!full.ok) throw new Error(errText(full));
        body = { params: { fragment: full.function.fragment, function_id: f.id, function_name: f.name, title: f.name } };
      } else {
        cat.values[f.id] = Object.assign(valuesOf(f), readForm());
        body = { params: { recipe: f.recipe, params: Object.assign({}, cat.values[f.id]) } };
      }
      // dry run first: the generated change is checked (DRC) before it is committed
      const res = await postJSON(`/projects/${pid}/tools/${f.kind === "fragment" ? "insert_fragment" : "generate_circuit"}`,
        Object.assign(body, { dry_run: true, intent_text: `EtapX Catalog: ${f.name}` }));
      if (!res.ok) {
        cat.preview = { fnId: f.id, projectId: pid, error: errText(res) };
      } else if ((res.errors || []).length) {
        postJSON(`/projects/${pid}/tools/reject_change`, { params: { command_id: res.command_id } }).catch(() => {});
        cat.preview = { fnId: f.id, projectId: pid, blocked: res.errors };
      } else {
        const c = await postJSON(`/projects/${pid}/tools/commit_change`, { params: { command_id: res.command_id } });
        if (c.ok) {
          cat.preview = { fnId: f.id, projectId: pid, done: true, folios: ((res.data || {}).folios || []), warnings: (res.warnings || []).length };
          cat.changed = true;
          if (typeof setStatus === "function") setStatus(tr("cat.inserted", { n: cat.preview.folios.length }), "ok");
        } else {
          cat.preview = { fnId: f.id, projectId: pid, error: errText(c) };
        }
      }
    } catch (e) {
      cat.preview = { fnId: f.id, projectId: pid, error: String(e.message || e) };
    } finally {
      cat.busy = false;
      if (btn) { btn.disabled = !cat.projectId; btn.textContent = tr("cat.insert"); }
    }
    renderResult();
    const r = $("cat-result");
    if (r && r.firstElementChild) r.firstElementChild.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  function discardPreview() {
    cat.preview = null;  // nothing is left pending: an insertion is committed or rejected at once
  }

  async function openInDesign() {
    const p = cat.preview;
    const folio = p && p.folios && p.folios.length ? p.folios[0].id : undefined;
    const pid = p ? p.projectId : cat.projectId;
    cat.preview = null;
    cat.changed = false;
    await setModule("design", { noSync: true });
    if (typeof openProject === "function") await openProject(pid, folio);  // reloads folios too
    const sel = $("project-select");
    if (sel) sel.value = pid;
    window.dispatchEvent(new Event("resize"));
  }

  function errText(res) {
    if (typeof errorText === "function") return errorText(res);
    return ((res && res.errors) || []).map((e) => e.message || e.code).join(" · ") || tr("cat.failed");
  }

  // ---- the user's library: create / edit / delete ---------------------------------------------
  async function libWrite(method, path, body) {
    const res = await fetch(path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
    return res.json();
  }

  async function afterLibChange(selectId, message) {
    await loadLibrary();
    if (selectId !== undefined) cat.selected = selectId;
    renderAll();
    if (message && typeof setStatus === "function") setStatus(message, "ok");
  }

  async function saveEdits(f) {
    const body = {
      name: $("cat-e-name").value, family: $("cat-e-family").value, reference_id: $("cat-e-ref").value || null,
      iec_class: $("cat-e-iec").value, description: $("cat-e-desc").value,
    };
    const r = await libWrite("POST", `/library/functions/${encodeURIComponent(f.id)}`, body);
    if (!r.ok) { showDetailError(errText(r)); return; }
    await afterLibChange(f.id, tr("cat.saved"));
  }

  async function saveDefaults(f) {
    const vals = Object.assign(valuesOf(f), readForm());
    const r = await libWrite("POST", `/library/functions/${encodeURIComponent(f.id)}`, { params: vals });
    if (!r.ok) { showDetailError(errText(r)); return; }
    delete cat.values[f.id];
    await afterLibChange(f.id, tr("cat.saved"));
  }

  async function removeFunction(f) {
    if (!confirm(tr("cat.confirmDelete", { name: f.name }))) return;
    const r = await libWrite("DELETE", `/library/functions/${encodeURIComponent(f.id)}`);
    if (!r.ok) { showDetailError(errText(r)); return; }
    discardPreview();
    await afterLibChange(null, tr("cat.deleted", { name: f.name }));
  }

  function showDetailError(msg) {
    const box = $("cat-result");
    if (box) box.innerHTML = `<div class="cat-msg err">${h(msg)}</div>`;
  }

  // ---- modals (variant, new function, save a selection) -----------------------------------------
  function closeModal() { const m = $("fn-backdrop"); if (m) m.remove(); }
  function modal(title, bodyHtml, onOk, okLabel) {
    closeModal();
    const bd = document.createElement("div");
    bd.id = "fn-backdrop";
    bd.innerHTML = `<div class="modal fn-modal" role="dialog" aria-modal="true" aria-labelledby="fn-title">
        <h3 id="fn-title">${h(title)}</h3>${bodyHtml}
        <div class="cat-msg err" id="fn-error" hidden></div>
        <div class="modal-actions"><button type="button" id="fn-cancel">${h(tr("modal.cancel"))}</button>
          ${onOk ? `<button type="button" class="primary" id="fn-ok">${h(okLabel || tr("cat.create"))}</button>` : ""}</div></div>`;
    document.body.appendChild(bd);
    bd.addEventListener("click", (e) => { if (e.target === bd) closeModal(); });
    bd.querySelector("#fn-cancel").onclick = closeModal;
    if (onOk) {
      bd.querySelector("#fn-ok").onclick = async () => {
        const err = await onOk(bd);
        if (err) { const el = bd.querySelector("#fn-error"); el.hidden = false; el.textContent = err; } else closeModal();
      };
    }
    const first = bd.querySelector("input[type=text], select, textarea");
    if (first) first.focus();
    return bd;
  }

  function openVariantModal(base) {
    const vals = Object.assign(valuesOf(base), readForm());
    modal(tr("cat.variant.title"), `
      <p class="cat-sub">${h(tr("cat.variant.hint", { name: fName(base) }))}</p>
      <label>${h(tr("cat.f.name"))}<input type="text" id="fn-name" maxlength="120" value="${h(fName(base))} — ${h(tr("cat.variant.suffix"))}"></label>
      <label>${h(tr("cat.f.family"))}<select id="fn-family">${familyOptions(base.family)}</select></label>
      <label>${h(tr("cat.f.desc"))}<textarea id="fn-desc" rows="3"></textarea></label>`,
    async (bd) => {
      const r = await libWrite("POST", "/library/functions", {
        kind: "variant", recipe: base.recipe, params: vals, reference_id: base.kind === "reference" ? base.id : base.reference_id,
        name: bd.querySelector("#fn-name").value, family: bd.querySelector("#fn-family").value,
        description: bd.querySelector("#fn-desc").value, author: authorName(),
      });
      if (!r.ok) return errText(r);
      cat.justCreated = r.function.id;
      await afterLibChange(r.function.id, tr("cat.created", { name: r.function.name }));
      return null;
    });
  }

  function openNewModal() {
    const generated = ((cat.lib && cat.lib.functions) || []).filter((f) => f.kind === "reference" && f.has_schema);
    const packs = (cat.lib && cat.lib.packs) || [];
    const bd = modal(tr(cat.group === "mine" ? "cat.new.mine" : "cat.new.title"), `
      <div class="fn-choice">
        <label class="fn-opt"><input type="radio" name="fn-kind" value="variant" checked>
          <span><strong>${h(tr("cat.new.variant"))}</strong><small>${h(tr("cat.new.variant.hint"))}</small></span></label>
        <label class="fn-opt"><input type="radio" name="fn-kind" value="fragment">
          <span><strong>${h(tr("cat.new.fragment"))}</strong><small>${h(tr("cat.new.fragment.hint"))}</small></span></label>
        ${packs.map((p) => `<label class="fn-opt"><input type="radio" name="fn-kind" value="pack:${h(p.id)}">
          <span><strong>${h(tr("cat.new.pack", { title: p.title }))}</strong><small>${h(tr("cat.new.pack.hint", { n: p.count }))}</small></span></label>`).join("")}
      </div>
      <div id="fn-variant-fields">
        <label>${h(tr("cat.new.base"))}<select id="fn-base">${generated.map((f) => `<option value="${h(f.id)}">${h(famName(f.family))} — ${h(fName(f))}</option>`).join("")}</select></label>
        <label>${h(tr("cat.f.name"))}<input type="text" id="fn-name" maxlength="120" placeholder="${h(tr("cat.new.name.ph"))}"></label>
      </div>`,
    async (b) => {
      const kind = b.querySelector('input[name="fn-kind"]:checked').value;
      if (kind === "fragment") { closeModal(); await setModule("design"); setStatus(tr("cat.new.fragment.status"), "ok"); return null; }
      if (kind.startsWith("pack:")) {
        const r = await postJSON(`/library/packs/${encodeURIComponent(kind.slice(5))}/import`, {});
        if (!r.ok) return errText(r);
        cat.group = "mine"; cat.family = null;
        await afterLibChange(null, tr("cat.pack.done", { n: r.added, title: r.title }));
        return null;
      }
      const base = fnById(b.querySelector("#fn-base").value);
      const name = b.querySelector("#fn-name").value.trim() || `${fName(base)} — ${tr("cat.variant.suffix")}`;
      const r = await libWrite("POST", "/library/functions", {
        kind: "variant", recipe: base.recipe, params: defaultsOf(base), reference_id: base.id, name, family: base.family,
        author: authorName(),
      });
      if (!r.ok) return errText(r);
      cat.group = "mine"; cat.family = null;
      cat.justCreated = r.function.id;
      await afterLibChange(r.function.id, tr("cat.created", { name: r.function.name }));
      return null;
    }, tr("cat.create"));
    const sync = () => {
      const kind = bd.querySelector('input[name="fn-kind"]:checked').value;
      bd.querySelector("#fn-variant-fields").hidden = kind !== "variant";
      bd.querySelector("#fn-ok").textContent = tr(kind === "variant" ? "cat.create" : kind === "fragment" ? "cat.new.goDesign" : "cat.new.import");
    };
    bd.querySelectorAll('input[name="fn-kind"]').forEach((r) => { r.onchange = sync; });
  }

  function authorName() {
    try { return (window.electraIdentity && window.electraIdentity().name) || ""; } catch (e) { return ""; }
  }

  // From the editor: save the selected elements (and the wires between them) as a library function.
  // With a function active in EtapX Catalog (the one open there, cat.selected), the schematic is saved
  // under that function: attached to it (standard function or variant), or replacing its schematic
  // (one of "Mes fonctions" saved from a selection). "Nouvelle fonction" keeps the free form.
  const SAVE_TXT = {
    fr: { under: "Enregistrer sous « {name} » (fonction active)", replace: "Remplacer le schéma de « {name} » (fonction active)",
      fresh: "Nouvelle fonction", replaced: "Schéma de « {name} » mis à jour dans EtapX Catalog.",
      replaceHint: "Le schéma actuel de cette fonction est remplacé par la sélection ; son nom, sa famille et sa description ne changent pas.",
      active: "Fonction active : {name}" },
    en: { under: "Save under '{name}' (active function)", replace: "Replace the schematic of '{name}' (active function)",
      fresh: "New function", replaced: "Schematic of '{name}' updated in EtapX Catalog.",
      replaceHint: "This function's schematic is replaced by the selection; its name, family and description stay.",
      active: "Active function: {name}" },
    de: { under: "Unter „{name}“ speichern (aktive Funktion)", replace: "Schaltplan von „{name}“ ersetzen (aktive Funktion)",
      fresh: "Neue Funktion", replaced: "Schaltplan von „{name}“ in EtapX Catalog aktualisiert.",
      replaceHint: "Der Schaltplan dieser Funktion wird durch die Auswahl ersetzt; Name, Familie und Beschreibung bleiben.",
      active: "Aktive Funktion: {name}" },
    es: { under: "Guardar en «{name}» (función activa)", replace: "Sustituir el esquema de «{name}» (función activa)",
      fresh: "Nueva función", replaced: "Esquema de «{name}» actualizado en EtapX Catalog.",
      replaceHint: "El esquema de esta función se sustituye por la selección; su nombre, familia y descripción no cambian.",
      active: "Función activa: {name}" },
    it: { under: "Salva sotto «{name}» (funzione attiva)", replace: "Sostituisci lo schema di «{name}» (funzione attiva)",
      fresh: "Nuova funzione", replaced: "Schema di «{name}» aggiornato in EtapX Catalog.",
      replaceHint: "Lo schema di questa funzione viene sostituito dalla selezione; nome, famiglia e descrizione restano.",
      active: "Funzione attiva: {name}" },
  };
  const st2 = (k, p) => {
    const lang = (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
    let s = (SAVE_TXT[lang] || SAVE_TXT.en)[k] || SAVE_TXT.fr[k];
    if (p) s = s.replace(/\{(\w+)\}/g, (m, x) => (p[x] == null ? m : String(p[x])));
    return s;
  };
  const activeFunction = () => (cat.selected && fnById(cat.selected)) || null;
  // for the editor (selection panel): the function the selection would be saved under
  window.electraActiveFunction = () => { const f = activeFunction(); return f ? { id: f.id, name: fName(f), kind: f.kind } : null; };

  async function saveSelectionAsFunction() {
    if (typeof state === "undefined" || !state.projectId) return;
    const ids = [...state.selection];
    if (!ids.length) { setStatus(tr("cat.sel.empty"), "warn"); return; }
    if (!cat.lib) await loadLibrary();
    const proj = (document.getElementById("project-select") || {}).selectedOptions;
    const source = proj && proj[0] ? proj[0].textContent : "";
    const act = activeFunction();
    const replaces = !!(act && act.kind === "fragment" && act.editable);
    const actRef = act ? (act.kind === "reference" ? act.id : act.reference_id || null) : null;
    const fam0 = act ? act.family : "control";
    const target = act ? `<div class="fn-target">
        <label class="fn-radio"><input type="radio" name="fn-target" value="active" checked><span>${h(st2(replaces ? "replace" : "under", { name: fName(act) }))}</span></label>
        <label class="fn-radio"><input type="radio" name="fn-target" value="new"><span>${h(st2("fresh"))}</span></label></div>
        <p class="cat-sub fn-replace-hint"${replaces ? "" : " hidden"}>${h(st2("replaceHint"))}</p>` : "";
    const bd = modal(tr("cat.sel.title"), `
      <p class="cat-sub">${h(tr("cat.sel.hint", { n: ids.length }))}</p>${target}
      <div class="fn-fields">
      <label>${h(tr("cat.f.name"))}<input type="text" id="fn-name" maxlength="120" placeholder="${h(tr("cat.new.name.ph"))}" value="${act && !replaces ? h(fName(act)) : ""}"></label>
      <label>${h(tr("cat.f.family"))}<select id="fn-family">${familyOptions(fam0)}</select></label>
      <label>${h(tr("cat.f.ref"))}<select id="fn-ref">${referenceOptions(actRef, fam0)}</select></label>
      <label>${h(tr("cat.f.desc"))}<textarea id="fn-desc" rows="3"></textarea></label></div>`,
    async (b) => {
      const mode = act ? b.querySelector('input[name="fn-target"]:checked').value : "new";
      const frag = await callTool("copy_devices", { device_ids: ids });
      if (!frag.ok) return errText(frag);
      if (mode === "active" && replaces) {
        const r = await libWrite("POST", `/library/functions/${encodeURIComponent(act.id)}`, { fragment: frag.data });
        if (!r.ok) return errText(r);
        cat.lib = null;
        setStatus(st2("replaced", { name: r.function.name }), "ok");
        showSavedLink(r.function);
        return null;
      }
      const name = b.querySelector("#fn-name").value.trim();
      if (!name) return tr("cat.err.name");
      const r = await libWrite("POST", "/library/functions", {
        kind: "fragment", fragment: frag.data, name, family: b.querySelector("#fn-family").value,
        reference_id: b.querySelector("#fn-ref").value || null, description: b.querySelector("#fn-desc").value,
        source: tr("cat.sel.source", { project: source }), author: authorName(),
      });
      if (!r.ok) return errText(r);
      cat.lib = null;
      setStatus(tr("cat.sel.saved", { name: r.function.name }), "ok");
      showSavedLink(r.function);
      return null;
    }, tr("cat.save"));
    const fam = bd.querySelector("#fn-family");
    fam.onchange = () => { bd.querySelector("#fn-ref").innerHTML = referenceOptions(null, fam.value); };
    // "active" vs "new": prefilled for the active function, empty for a new one
    const fields = bd.querySelector(".fn-fields"), hint = bd.querySelector(".fn-replace-hint");
    bd.querySelectorAll('input[name="fn-target"]').forEach((rb) => {
      rb.onchange = () => {
        const isActive = rb.value === "active" && rb.checked;
        if (!rb.checked) return;
        if (fields) fields.hidden = isActive && replaces;
        if (hint) hint.hidden = !(isActive && replaces);
        const nm = bd.querySelector("#fn-name");
        if (isActive) {
          nm.value = replaces ? "" : fName(act);
          fam.value = act.family;
          bd.querySelector("#fn-ref").innerHTML = referenceOptions(actRef, act.family);
        } else {
          nm.value = "";
          bd.querySelector("#fn-ref").innerHTML = referenceOptions(null, fam.value);
        }
      };
    });
    if (replaces && fields) fields.hidden = true;
  }
  window.electraSaveAsFunction = saveSelectionAsFunction;

  function showSavedLink(fn) {
    const bar = document.getElementById("status-bar");
    if (!bar) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "cat-status-link";
    b.textContent = tr("cat.sel.open");
    b.onclick = () => { cat.group = "mine"; cat.family = null; setModule("catalog", { select: fn.id }); };
    bar.appendChild(document.createTextNode(" "));
    bar.appendChild(b);
  }

  function switchView() {  // one view since the tree moved to EtapX Model
    cat.view = "functions";
    $("cat-functions").classList.add("active");
    view.classList.remove("tree-view");
    view.querySelectorAll(".cat-fn-only").forEach((el) => { el.hidden = false; });
    $("cat-search").placeholder = tr("cat.search.ph");
  }

  function renderAll() {
    const sf = fnById(cat.selected);
    if (sf && cat.group !== "parts" && cat.group !== "ops" && groupOf(sf) !== cat.group) { cat.group = groupOf(sf); cat.family = null; }
    renderSide();
    renderGrid();
    renderDetail();
  }

  // ---- wiring ------------------------------------------------------------------------------------
  $("cat-search").addEventListener("input", () => {
    if (cat.group === "parts") { if (EQ()) EQ().search($("cat-search").value); return; }
    if (cat.group === "ops") { if (OP()) OP().search($("cat-search").value); return; }
    renderSide(); renderGrid();
  });
  $("cat-only-schema").addEventListener("change", (e) => { cat.onlySchema = e.target.checked; renderSide(); renderGrid(); });
  $("cat-new").addEventListener("click", () => (cat.group === "parts" && EQ() ? EQ().newPart() : cat.group === "ops" && OP() ? OP().newOp() : openNewModal()));
  // shared with equipment_module.js (the equipment tab of the catalog)
  window.electraCatalogUI = { modal, closeModal, view, cat, tab: () => cat.group, renderSide, renderGrid, renderDetail,
    setTab, active: () => cat.module === "catalog" };
  view.querySelectorAll("[data-cat-tab]").forEach((b) => { b.addEventListener("click", () => setTab(b.dataset.catTab)); });

  if (typeof onLanguageChange === "function") {
    onLanguageChange(() => {
      if (!pop.hidden) renderSwitcher();
      if (cat.module === "catalog") { renderAll(); $("cat-search").placeholder = tr("cat.search.ph"); }
    });
  }

  // start in the module used last time (per browser)
  let saved = "design";
  try { saved = localStorage.getItem(MOD_KEY) || "design"; } catch (e) { /* default */ }
  document.body.dataset.module = "design";
  if (saved && saved !== "design") {
    // wait for app.js to open the first project, then switch
    window.addEventListener("load", () => setTimeout(() => setModule(saved, { noReturn: true, startup: true }), 300));
  }
})();

(function injectSaveTargetStyles() {
  const st = document.createElement("style");
  st.textContent = `
/* functions panel of EtapX Catalog: dockable (left / right / floating), two tabs */
#catalog-view { position: relative; }
#catalog-view .cat-dock { padding: 0; gap: 0; overflow: hidden; }
#catalog-view .cat-dock .cat-dock-body { flex: 1; display: flex; flex-direction: column; gap: 10px; padding: 12px; overflow-y: auto; }
#catalog-view .cat-dock.collapsed .cat-dock-body { display: none; }
#catalog-view.dock-right .cat-dock { grid-column: 5; grid-row: 1; border-right: none; border-left: 1px solid var(--line); }
#catalog-view.dock-right .cat-split[data-split="side"] { grid-column: 4; grid-row: 1; }
#catalog-view.dock-right .cat-main, #catalog-view.dock-float .cat-main { grid-column: 1; grid-row: 1; }
#catalog-view.dock-right .cat-split[data-split="detail"], #catalog-view.dock-float .cat-split[data-split="detail"] { grid-column: 2; grid-row: 1; }
#catalog-view.dock-right .cat-detail, #catalog-view.dock-float .cat-detail { grid-column: 3; grid-row: 1; }
#catalog-view.dock-right { grid-template-columns: minmax(0, 1fr) 0 0 0 var(--cat-side-w, 240px); }
#catalog-view.dock-right.has-detail:not(.tree-view) { grid-template-columns: minmax(0, 1fr) 0 var(--cat-detail-w, 360px) 0 var(--cat-side-w, 240px); }
#catalog-view.dock-float { grid-template-columns: minmax(0, 1fr) 0 0; }
#catalog-view.dock-float.has-detail:not(.tree-view) { grid-template-columns: minmax(0, 1fr) 0 var(--cat-detail-w, 360px); }
#catalog-view.dock-float .cat-split[data-split="side"] { display: none; }
#catalog-view .cat-dock.floating { z-index: 40; border: 1px solid var(--line); }
#catalog-view .cat-dock.dragging { opacity: .85; user-select: none; }
#catalog-view.drop-left::after, #catalog-view.drop-right::after { content: ""; position: absolute; top: 0; bottom: 0; width: 6px; z-index: 39;
  background: var(--accent, #2563eb); opacity: .7; pointer-events: none; }
#catalog-view.drop-left::after { left: 0; }
#catalog-view.drop-right::after { right: 0; }
#catalog-view .cat-toggle[hidden] { display: none; }
#catalog-view .cat-twin-filter[hidden] { display: none; }
.cat-twin-filter { width: 100%; padding: 5px 6px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12px; }
.cat-twin { display: inline-flex; align-items: center; gap: 3px; padding: 1px 6px; border: 1px solid var(--line); border-radius: 999px;
  font-size: 10.5px; font-weight: 600; line-height: 1.5; white-space: nowrap; }
.cat-twin-ico { width: 11px; height: 11px; fill: none; stroke: currentColor; stroke-width: 2; }
.cat-twin.t-yes { color: var(--ok); background: var(--ok-bg); border-color: transparent; }
.cat-twin.t-partial { color: #b45309; background: rgba(245, 158, 11, .14); border-color: transparent; }
.cat-twin.t-no { color: var(--ink-soft); background: var(--hover); }
.cat-twin-why { display: block; margin-top: 3px; color: var(--ink-soft); }
.cat-tabs { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 2px; padding: 2px; border: 1px solid var(--line); border-radius: 8px; background: var(--field); }
.cat-tab { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-width: 0; padding: 6px 4px; border: none; border-radius: 6px;
  background: transparent; color: var(--ink-soft); cursor: pointer; font: inherit; font-size: 12px; font-weight: 600; line-height: 1.2; text-align: center; }
.cat-tab:hover { color: var(--ink); }
.cat-tab.on { background: var(--accent); color: #fff; }
.cat-tab em { font-style: normal; font-weight: 500; font-size: 11px; opacity: .75; }
/* four tabs, two by two: label beside its count */
.cat-tabs { grid-template-columns: 1fr 1fr; }
.cat-tabs .cat-tab { flex-direction: row; gap: 6px; padding: 5px 6px; font-size: 11.5px; line-height: 1.15; }
.cat-tabs .cat-tab em { font-size: 10.5px; }
.cat-insert-row { flex-wrap: wrap; align-items: flex-end; }
.cat-insert-proj { display: flex; flex-direction: column; gap: 3px; flex: 1 1 160px; min-width: 0; font-size: 11px; color: var(--ink-soft); }
.cat-insert-proj select { width: 100%; min-width: 0; }
@media (max-width: 900px) {
  #catalog-view.dock-right, #catalog-view.dock-right.has-detail:not(.tree-view), #catalog-view.dock-float, #catalog-view.dock-float.has-detail:not(.tree-view) { grid-template-columns: 1fr; }
  #catalog-view.dock-right .cat-dock, #catalog-view.dock-right .cat-main, #catalog-view.dock-right .cat-detail,
  #catalog-view.dock-float .cat-main, #catalog-view.dock-float .cat-detail { grid-column: auto; grid-row: auto; }
}
.fn-target { display: flex; flex-direction: column; gap: 6px; margin: 4px 0 10px; padding: 8px 10px; border: 1px solid var(--line, #d8dee6);
  border-radius: 8px; background: var(--panel-2, #fbfcfd); }
.fn-modal .fn-radio { display: flex; align-items: flex-start; gap: 8px; margin: 0; font-weight: 500; cursor: pointer; }
.fn-modal .fn-radio input { margin-top: 2px; }
.fn-fields[hidden] { display: none; }
`;
  document.head.appendChild(st);
})();
