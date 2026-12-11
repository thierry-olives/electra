"use strict";
/* Electra — dockable / floating panels (Explorer, Symbol palette, Folio
 * components), in the spirit of QElectroTech's Qt dock widgets.
 *
 *  - a panel is either DOCKED in a dock area (left sidebar, or top of the
 *    right sidebar) or FLOATING (fixed-position window, movable, resizable);
 *  - drag the header: a docked panel detaches once the pointer leaves its
 *    area; a floating panel dropped on a dock area docks there, at the
 *    position under the pointer;
 *  - double-click the header (or the ⧉ button) toggles float / dock;
 *  - ▾ collapses the panel to its header;
 *  - two dock columns on the left (drop a panel on the thin strip that shows
 *    next to the first column while dragging to open the second one);
 *  - column splitters: drag the border between a column and the schematic
 *    to resize it, double-click it to restore the default width;
 *  - the layout is saved per browser (localStorage, guarded).
 * Pure UI: panels keep their inner ids, so app.js is unaware of all this.
 */
(function () {
  const KEY = "electra.dock";
  const panels = [...document.querySelectorAll(".dock-panel[data-dock]")];
  const areas = {
    left: document.getElementById("sidebar-left"),
    left2: document.getElementById("sidebar-left2"),
    right: document.getElementById("dock-right"),
  };
  if (!panels.length || !areas.left || !areas.right) return;
  const SIDES = ["left", "left2", "right"].filter((s) => areas[s]);

  const byId = (id) => panels.find((p) => p.dataset.dock === id);
  const DEFAULT = () => ({
    explorer: { mode: "docked", side: "left", order: 0 },
    palette: { mode: "docked", side: "left", order: 1 },
    devices: { mode: "docked", side: "left", order: 2 },
  });

  let layout = DEFAULT();
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || "null");
    if (saved && typeof saved === "object") for (const id in layout) if (saved[id]) layout[id] = Object.assign(layout[id], saved[id]);
  } catch (e) { /* storage unavailable: default layout */ }

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(layout)); } catch (e) { /* ignore */ }
  }

  let zTop = 30;

  // ---- apply the layout to the DOM ------------------------------------------
  function clampGeometry(g) {
    const vw = window.innerWidth, vh = window.innerHeight;
    g.w = Math.min(Math.max(g.w || 280, 200), vw - 20);
    g.h = Math.min(Math.max(g.h || 420, 80), vh - 20);
    g.x = Math.min(Math.max(g.x == null ? 260 : g.x, 0), vw - 80);
    g.y = Math.min(Math.max(g.y == null ? 90 : g.y, 0), vh - 40);
  }

  function applyPanel(p) {
    const st = layout[p.dataset.dock];
    p.classList.toggle("collapsed", !!st.collapsed);
    if (st.mode === "floating") {
      clampGeometry(st);
      if (p.parentElement !== document.body) document.body.appendChild(p);
      p.classList.add("floating");
      Object.assign(p.style, { left: st.x + "px", top: st.y + "px", width: st.w + "px", height: st.collapsed ? "" : st.h + "px" });
      if (!p.style.zIndex) p.style.zIndex = ++zTop;
    } else {
      p.classList.remove("floating");
      p.style.left = p.style.top = p.style.width = p.style.height = p.style.zIndex = "";
    }
  }

  function applyAll() {
    // docked panels, in order, per side
    for (const side of SIDES) {
      panels
        .filter((p) => layout[p.dataset.dock].mode === "docked" && (areas[layout[p.dataset.dock].side] ? layout[p.dataset.dock].side : "left") === side)
        .sort((a, b) => layout[a.dataset.dock].order - layout[b.dataset.dock].order)
        .forEach((p) => areas[side].appendChild(p));
    }
    panels.forEach(applyPanel);
    refreshAreas();
  }

  // an empty left area disappears (the canvas gets the room)
  function refreshAreas() {
    for (const side of SIDES) areas[side].classList.toggle("empty", !areas[side].querySelector(".dock-panel"));
    if (window.dispatchEvent) window.dispatchEvent(new Event("electra:layout"));
  }

  function renumber(side) {
    [...areas[side].querySelectorAll(".dock-panel")].forEach((p, i) => {
      layout[p.dataset.dock].order = i;
    });
  }

  // ---- float / dock --------------------------------------------------------
  function floatPanel(p, x, y) {
    const st = layout[p.dataset.dock];
    const r = p.getBoundingClientRect();
    const side = st.side;
    st.mode = "floating";
    if (x != null) { st.x = x; st.y = y; }
    else if (st.x == null) { st.x = r.left + 30; st.y = r.top + 10; }
    if (!st.w) st.w = Math.max(r.width, 260);
    if (!st.h) st.h = Math.max(Math.min(r.height, 480), 240);
    p.style.zIndex = ++zTop;
    applyPanel(p);
    renumber(side);
    refreshAreas();
    save();
  }

  function dockPanel(p, side, beforeEl) {
    const st = layout[p.dataset.dock];
    st.mode = "docked";
    st.side = side;
    if (beforeEl && beforeEl !== p) areas[side].insertBefore(p, beforeEl);
    else areas[side].appendChild(p);
    applyPanel(p);
    SIDES.forEach(renumber);
    refreshAreas();
    save();
  }

  function toggle(p) {
    const st = layout[p.dataset.dock];
    if (st.mode === "floating") dockPanel(p, areas[st.side] ? st.side : "left");
    else floatPanel(p);
  }

  // ---- drop target under the pointer ---------------------------------------
  // left: the left sidebar (or, when it is hidden because empty, a strip of
  // the same width along the window edge); right: the whole right sidebar
  const rightSidebar = document.getElementById("sidebar-right");
  const LEFT_W = 220, STRIP_W = 48;
  function sideRect(side) {
    if (side === "right") return rightSidebar.getBoundingClientRect();
    const top = document.querySelector("main").getBoundingClientRect().top;
    const l1 = areas.left.getBoundingClientRect();
    if (side === "left") return l1.width > 0 ? l1 : { left: 0, right: LEFT_W, top, bottom: window.innerHeight };
    // second left column: itself when shown, else a strip right after column 1
    const l2 = areas.left2.getBoundingClientRect();
    if (l2.width > 0) return l2;
    const x0 = l1.width > 0 ? l1.right : LEFT_W;
    return { left: x0, right: x0 + STRIP_W, top, bottom: window.innerHeight };
  }
  function dropTarget(x, y) {
    for (const side of ["left2", "left", "right"]) {
      if (!areas[side]) continue;
      const r = sideRect(side);
      if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return side;
    }
    return null;
  }

  function insertionPoint(side, y, dragged) {
    const others = [...areas[side].querySelectorAll(".dock-panel")].filter((p) => p !== dragged);
    return others.find((p) => {
      const r = p.getBoundingClientRect();
      return y < r.top + r.height / 2;
    }) || null;
  }

  // drop feedback: outline a visible column, or draw a ghost zone where a
  // hidden (empty) column would open
  const ghost = document.createElement("div");
  ghost.className = "dock-ghost";
  ghost.hidden = true;
  document.body.appendChild(ghost);
  function showDropHint(side) {
    for (const s of SIDES) (s === "right" ? rightSidebar : areas[s]).classList.toggle("drop-hint", s === side && !areas[s].classList.contains("empty"));
    if (s0(side) && areas[side].classList.contains("empty") && side !== "right") {
      const r = sideRect(side);
      Object.assign(ghost.style, { left: r.left + "px", top: r.top + "px", width: (side === "left2" ? LEFT_W : r.right - r.left) + "px", height: (r.bottom - r.top) + "px" });
      ghost.hidden = false;
    } else ghost.hidden = true;
    document.body.classList.toggle("dock-show-strip", !!side || document.body.classList.contains("dock-dragging"));
  }
  const s0 = (side) => !!side && !!areas[side];

  // line showing where the panel will be inserted in the target column
  const mark = document.createElement("div");
  mark.className = "dock-insert-mark";
  mark.hidden = true;
  document.body.appendChild(mark);
  function showInsertMark(side, y, dragged) {
    if (!side || !areas[side] || areas[side].classList.contains("empty")) { mark.hidden = true; return; }
    const before = insertionPoint(side, y, dragged);
    const col = areas[side].getBoundingClientRect();
    let top;
    if (before) top = before.getBoundingClientRect().top;
    else {
      const items = [...areas[side].querySelectorAll(".dock-panel")].filter((x) => x !== dragged);
      top = items.length ? items[items.length - 1].getBoundingClientRect().bottom : col.top;
    }
    Object.assign(mark.style, { left: col.left + 4 + "px", width: col.width - 8 + "px", top: top - 2 + "px" });
    mark.hidden = false;
  }

  // ---- header drag --------------------------------------------------------
  function startDrag(evt, p) {
    if (evt.button !== 0 || evt.target.closest(".dock-btn")) return;
    evt.preventDefault();
    const st = layout[p.dataset.dock];
    // listen on window, not with pointer capture: tearing a panel off moves
    // it to <body>, and re-parenting an element drops its pointer capture
    const r0 = p.getBoundingClientRect();
    const start = { x: evt.clientX, y: evt.clientY };
    let offX = evt.clientX - r0.left, offY = evt.clientY - r0.top;
    let floatingNow = st.mode === "floating";
    let moved = false;
    if (floatingNow) p.style.zIndex = ++zTop;

    const move = (e) => {
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (!moved && Math.hypot(dx, dy) < 6) return;
      moved = true;
      if (!floatingNow) {
        // tear the docked panel off as soon as the drag starts, so it follows
        // the pointer at once (it can be dropped back in the same column,
        // at another position, to reorder)
        offX = Math.min(offX, 120); offY = 14;
        floatPanel(p, e.clientX - offX, e.clientY - offY);
        floatingNow = true;
        document.body.classList.add("dock-dragging");
        document.body.classList.add("dock-show-strip");
      }
      st.x = e.clientX - offX;
      st.y = e.clientY - offY;
      p.style.left = st.x + "px";
      p.style.top = st.y + "px";
      const target = dropTarget(e.clientX, e.clientY);
      showDropHint(target);
      showInsertMark(target, e.clientY, p);
    };
    const up = (e) => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      document.body.classList.remove("dock-dragging");
      document.body.classList.remove("dock-show-strip");
      showDropHint(null);
      showInsertMark(null);
      if (!moved) return;
      const side = floatingNow ? dropTarget(e.clientX, e.clientY) : null;
      if (side) dockPanel(p, side, insertionPoint(side, e.clientY, p));
      else { clampGeometry(st); applyPanel(p); save(); }
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
  }

  // ---- wiring ----------------------------------------------------------------
  for (const p of panels) {
    const head = p.querySelector(".dock-head");
    head.addEventListener("pointerdown", (e) => startDrag(e, p));
    head.addEventListener("dblclick", (e) => { if (!e.target.closest(".dock-btn")) toggle(p); });
    p.querySelector('[data-act="float"]').addEventListener("click", () => toggle(p));
    p.querySelector('[data-act="collapse"]').addEventListener("click", () => {
      const st = layout[p.dataset.dock];
      st.collapsed = !st.collapsed;
      applyPanel(p);
      save();
    });
    // bring a floating window to the front on any click inside it
    p.addEventListener("pointerdown", () => { if (p.classList.contains("floating")) p.style.zIndex = ++zTop; }, true);
    // remember the size after a CSS resize of a floating window
    if (window.ResizeObserver) {
      new ResizeObserver(() => {
        const st = layout[p.dataset.dock];
        if (st.mode !== "floating" || st.collapsed) return;
        const r = p.getBoundingClientRect();
        if (r.width && r.height && (Math.abs(r.width - st.w) > 1 || Math.abs(r.height - st.h) > 1)) {
          st.w = Math.round(r.width); st.h = Math.round(r.height);
          save();
        }
      }).observe(p);
    }
  }

  const reset = document.getElementById("dock-reset");
  if (reset) reset.addEventListener("click", () => { layout = DEFAULT(); applyAll(); save(); });

  window.addEventListener("resize", () => panels.forEach((p) => { if (layout[p.dataset.dock].mode === "floating") applyPanel(p); }));

  // ---- column splitters -------------------------------------------------------
  // one splitter on the canvas side of each column; widths are saved, and the
  // right column keeps its own width for the AI assistant tab (body.ai-open)
  const COLS_KEY = "electra.cols";
  let widths = {};
  try { widths = JSON.parse(localStorage.getItem(COLS_KEY) || "{}") || {}; } catch (e) { widths = {}; }
  const saveWidths = () => { try { localStorage.setItem(COLS_KEY, JSON.stringify(widths)); } catch (e) { /* ignore */ } };
  const colKey = (col) => (col === rightSidebar && document.body.classList.contains("ai-open") ? "rightAi" : col.id);

  // the canvas always keeps MIN_CANVAS px: saved widths (maybe from a larger
  // window) are scaled down together when the columns would not fit
  const MIN_CANVAS = 360, MIN_COL = 160;
  const shownCols = () => [areas.left, areas.left2, rightSidebar].filter((c) => c && !c.classList.contains("empty") && getComputedStyle(c).display !== "none");
  function fittedWidths() {
    const fit = new Map(), sized = [];
    let free = 0;
    for (const c of shownCols()) {
      const w = widths[colKey(c)];
      if (typeof w === "number" && w > 0) sized.push([c, w]); else free += c.getBoundingClientRect().width;
    }
    const room = Math.max(0, window.innerWidth - MIN_CANVAS - free);
    const total = sized.reduce((a, [, w]) => a + w, 0);
    const k = total > room ? room / total : 1;
    for (const [c, w] of sized) fit.set(c, Math.max(MIN_COL, Math.round(w * k)));
    return fit;
  }
  function maxWidthFor(col) {
    const others = shownCols().filter((c) => c !== col).reduce((a, c) => a + c.getBoundingClientRect().width, 0);
    return Math.max(MIN_COL, Math.min(window.innerWidth * 0.6, window.innerWidth - MIN_CANVAS - others));
  }

  function applyWidths() {
    const fit = fittedWidths();
    for (const col of [areas.left, areas.left2, rightSidebar]) {
      if (!col) continue;
      const w = fit.has(col) ? fit.get(col) : widths[colKey(col)];
      col.style.width = w ? w + "px" : "";
      col.style.flex = w ? "none" : "";
    }
  }

  function addSplitter(col, side) {
    if (!col) return;
    const sp = document.createElement("div");
    sp.className = "col-splitter";
    sp.setAttribute("role", "separator");
    sp.setAttribute("aria-orientation", "vertical");
    sp.dataset.i18nTitle = "cols.tip";
    sp.title = typeof t === "function" ? t("cols.tip") : "";
    if (side === "right") col.before(sp); else col.after(sp);
    sp.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      const x0 = e.clientX, w0 = col.getBoundingClientRect().width, maxW = maxWidthFor(col);
      document.body.classList.add("col-resizing");
      sp.classList.add("active");
      const move = (ev) => {
        const dx = ev.clientX - x0;
        const w = Math.round(Math.min(Math.max(w0 + (side === "right" ? -dx : dx), MIN_COL), maxW));
        widths[colKey(col)] = w;
        col.style.width = w + "px";
        col.style.flex = "none";
      };
      const up = () => {
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        document.body.classList.remove("col-resizing");
        sp.classList.remove("active");
        saveWidths();
        window.dispatchEvent(new Event("resize"));  // let the canvas re-fit
      };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    });
    sp.addEventListener("dblclick", () => {
      delete widths[colKey(col)];
      saveWidths();
      applyWidths();
      window.dispatchEvent(new Event("resize"));
    });
  }
  addSplitter(areas.left, "left");
  addSplitter(areas.left2, "left");
  addSplitter(rightSidebar, "right");
  // AI tab opens/closes -> switch between the two saved right widths
  new MutationObserver(applyWidths).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  applyWidths();
  window.addEventListener("resize", applyWidths);
  window.addEventListener("electra:layout", applyWidths);  // a column appeared / emptied

  if (reset) reset.addEventListener("click", () => { widths = {}; saveWidths(); applyWidths(); window.dispatchEvent(new Event("resize")); });

  applyAll();
})();
