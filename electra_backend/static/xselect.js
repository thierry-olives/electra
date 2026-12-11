"use strict";
/* EtapX x-select — a themed list for the project pickers (DESIGN.md, component "Select").
 *
 * The open list of a native <select> is drawn by the operating system (Windows: blue
 * highlight, its own font) and ignores the theme. Here the native <select> stays in the
 * page — the modules keep reading .value, filling .innerHTML and listening to "change" —
 * but it is visually replaced by a button and a list drawn with the theme's tokens:
 * - the list keeps the option groups (headers) and the tree of projects;
 * - non-schematic projects (○) are shown as groups, schematic ones (▣) as items;
 * - a filter field when the list is long; keyboard: ↑ ↓ Home End Enter Esc, typing filters;
 * - the tree folds: a project with sub-projects has a twisty (click, or → / ← on the keyboard),
 *   "fold all / unfold all" buttons; the list always opens with the children folded: only the
 *   ancestors of the current project open (so that it shows), and a filter shows every match;
 * - a pick is the last active project of every module (electraSetActiveProject, catalog_module.js);
 * - choosing sets the <select> value and fires "change" (bubbling) as a native pick would.
 * Enhanced: the project pickers of the modules (select[id$="-project"], .cat-project select)
 * and any <select data-x-select>.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const TXT = {
    fr: { "xs.filter": "Filtrer…", "xs.none": "Aucun résultat", "xs.fold": "Plier", "xs.unfold": "Déplier", "xs.foldAll": "Tout plier", "xs.unfoldAll": "Tout déplier", "xs.hidden": "{n} masqué(s)" },
    en: { "xs.filter": "Filter…", "xs.none": "No result", "xs.fold": "Fold", "xs.unfold": "Unfold", "xs.foldAll": "Fold all", "xs.unfoldAll": "Unfold all", "xs.hidden": "{n} hidden" },
    de: { "xs.filter": "Filtern…", "xs.none": "Kein Ergebnis", "xs.fold": "Einklappen", "xs.unfold": "Ausklappen", "xs.foldAll": "Alle einklappen", "xs.unfoldAll": "Alle ausklappen", "xs.hidden": "{n} ausgeblendet" },
    es: { "xs.filter": "Filtrar…", "xs.none": "Sin resultados", "xs.fold": "Contraer", "xs.unfold": "Expandir", "xs.foldAll": "Contraer todo", "xs.unfoldAll": "Expandir todo", "xs.hidden": "{n} ocultos" },
    it: { "xs.filter": "Filtra…", "xs.none": "Nessun risultato", "xs.fold": "Comprimi", "xs.unfold": "Espandi", "xs.foldAll": "Comprimi tutto", "xs.unfoldAll": "Espandi tutto", "xs.hidden": "{n} nascosti" },
    ja: { "xs.filter": "絞り込み…", "xs.none": "結果なし", "xs.fold": "折りたたむ", "xs.unfold": "展開", "xs.foldAll": "すべて折りたたむ", "xs.unfoldAll": "すべて展開", "xs.hidden": "{n} 件非表示" },
    zh: { "xs.filter": "筛选…", "xs.none": "无结果", "xs.fold": "折叠", "xs.unfold": "展开", "xs.foldAll": "全部折叠", "xs.unfoldAll": "全部展开", "xs.hidden": "已隐藏 {n} 个" },
  };
  if (typeof I18N !== "undefined") for (const [l, d] of Object.entries(TXT)) if (I18N[l]) Object.assign(I18N[l], d);
  const SELECTOR = 'select[id$="-project"], .cat-project select, select[data-x-select]';
  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const proto = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
  const protoIdx = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "selectedIndex");
  let open = null;  // {sel, pop, items, active}
  // the nodes unfolded while the list is open (option values = project ids): the list opens with the
  // children folded each time (the old remembered unfolds, electra.xselect.unfolded, are dropped)
  const OPEN = new Set();
  try { localStorage.removeItem("electra.xselect.unfolded"); } catch (e) { /* nothing kept */ }
  const saveFold = () => {};

  // an option's text "    └ ○ Title — non-schematic" -> {depth, kind, label, tail}
  function parse(o) {
    const raw = o.textContent || "";
    const lead = raw.match(/^[\s └├│─]*/)[0];
    const depth = Math.round(lead.replace(/[└├│─]/g, "").length / 2) + (/[└├]/.test(lead) ? 1 : 0);
    let rest = raw.slice(lead.length);
    let kind = "";
    if (/^[○◯]/.test(rest)) { kind = "group"; rest = rest.slice(1).trim(); }
    else if (/^[▣■□]/.test(rest)) { kind = "item"; rest = rest.slice(1).trim(); }
    if (/manage/.test(o.className)) kind = "group";
    const m = rest.match(/^(.*?)\s+—\s+(.+)$/);
    return { depth, kind, label: m ? m[1] : rest, tail: m ? m[2] : "" };
  }
  const ICO = {
    group: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="5"/></svg>',
    item: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="3" width="10" height="10" rx="1.5"/><path d="M6 8h4M8 6v4"/></svg>',
  };

  function label(sel) {
    const o = sel.options[sel.selectedIndex];
    if (!o) return `<span class="x-select-ph">—</span>`;
    const p = parse(o);
    return `${p.kind ? `<span class="x-select-ico ${p.kind}">${ICO[p.kind]}</span>` : ""}<span class="x-select-text">${esc(p.label)}</span>${p.tail ? `<span class="x-select-tail">${esc(p.tail)}</span>` : ""}`;
  }
  function paint(sel) {
    const b = sel._xBtn;
    if (!b) return;
    b.innerHTML = `${label(sel)}<svg class="x-select-chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg>`;
    b.disabled = sel.disabled;
    b.hidden = sel.hidden || sel.style.display === "none";  // a module hiding its picker hides this one
    b.title = sel.title || (sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].textContent.trim() : "");
  }

  function enhance(sel) {
    if (sel._xBtn || sel.multiple || sel.size > 1) return;
    const b = document.createElement("button");
    b.type = "button";
    b.className = "x-select";
    b.setAttribute("aria-haspopup", "listbox");
    b.setAttribute("aria-expanded", "false");
    const lab = sel.closest("label");
    if (sel.getAttribute("aria-label")) b.setAttribute("aria-label", sel.getAttribute("aria-label"));
    else if (lab && lab.textContent.trim()) b.setAttribute("aria-label", lab.firstElementChild ? lab.firstElementChild.textContent.trim() : lab.textContent.trim());
    sel.after(b);
    sel.classList.add("x-select-native");
    sel.tabIndex = -1;
    sel.setAttribute("aria-hidden", "true");
    sel._xBtn = b;
    // programmatic changes (sel.value = …, innerHTML) repaint the button
    Object.defineProperty(sel, "value", { configurable: true, get() { return proto.get.call(this); }, set(v) { proto.set.call(this, v); paint(this); } });
    Object.defineProperty(sel, "selectedIndex", { configurable: true, get() { return protoIdx.get.call(this); }, set(v) { protoIdx.set.call(this, v); paint(this); } });
    new MutationObserver(() => paint(sel)).observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled", "selected", "hidden", "style"] });
    sel.addEventListener("change", () => paint(sel));
    b.addEventListener("click", (e) => { e.stopPropagation(); if (open && open.sel === sel) close(); else show(sel); });
    b.addEventListener("keydown", (e) => {
      if (["ArrowDown", "ArrowUp", "Enter", " "].includes(e.key)) { e.preventDefault(); show(sel); }
    });
    paint(sel);
  }

  // every row of the list, with its place in the tree: level, parent, children (the option texts
  // carry the depth as an indent — the levels are rebuilt from it with a stack, per option group)
  function rows(sel) {
    const out = [];
    const walk = (nodes) => {
      for (const n of nodes) {
        if (n.tagName === "OPTGROUP") { out.push({ head: n.label }); walk([...n.children]); }
        else if (n.tagName === "OPTION") out.push({ opt: n, p: parse(n), kids: 0 });
      }
    };
    walk([...sel.children]);
    let stack = [];
    for (const r of out) {
      if (r.head) { stack = []; continue; }
      while (stack.length && stack[stack.length - 1].p.depth >= r.p.depth) stack.pop();
      r.parent = stack[stack.length - 1] || null;
      r.level = stack.length;
      if (r.parent) r.parent.kids++;
      stack.push(r);
    }
    for (const r of out) if (r.opt) r.desc = 0;
    for (let i = out.length - 1; i >= 0; i--) if (out[i].opt && out[i].parent) out[i].parent.desc += 1 + out[i].desc;
    return out;
  }
  const folded = (st, r) => r.kids > 0 && !OPEN.has(r.opt.value) && !st.reveal.has(r.opt.value);
  function build(st) {
    const all = rows(st.sel);
    st.tree = all.some((r) => r.kids);
    const ql = (st.q || "").trim().toLowerCase();
    if (ql) {  // a filter shows every match, flat, under its group header
      const out = [];
      let head = null;
      for (const r of all) {
        if (r.head) { head = r; continue; }
        if (!r.opt.textContent.toLowerCase().includes(ql)) continue;
        if (head) { out.push(head); head = null; }
        out.push(r);
      }
      return out;
    }
    const hidden = (r) => { for (let x = r.parent; x; x = x.parent) if (folded(st, x)) return true; return false; };
    return all.filter((r) => r.head || !hidden(r));
  }
  const TW = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M6 4l4 4-4 4"/></svg>';
  function renderList(st) {
    const rs = build(st);
    st.items = rs.filter((r) => r.opt && !r.opt.disabled);
    const cur = st.sel.value, flat = !!st.q, top = st.list.scrollTop;
    st.list.innerHTML = rs.length ? rs.map((r) => {
      if (r.head) return `<li class="x-select-head" role="presentation">${esc(r.head)}</li>`;
      const f = folded(st, r);
      const tw = flat || !st.tree ? ""
        : r.kids ? `<span class="x-select-tw${f ? "" : " open"}" data-tw="${esc(r.opt.value)}" title="${esc(tr(f ? "xs.unfold" : "xs.fold"))}">${TW}</span>`
        : `<span class="x-select-tw none" aria-hidden="true"></span>`;
      return `<li role="option" class="x-select-opt${r.p.kind ? " " + r.p.kind : ""}${r.opt.value === cur ? " on" : ""}${r.opt.disabled ? " off" : ""}" aria-selected="${r.opt.value === cur}"${
        r.kids && !flat ? ` aria-expanded="${!f}"` : ""} aria-level="${(r.level || 0) + 1}"
          data-v="${esc(r.opt.value)}" style="--d:${flat ? 0 : r.level || 0}">${tw}${r.p.kind ? `<span class="x-select-ico ${r.p.kind}">${ICO[r.p.kind]}</span>` : ""}<span class="x-select-text">${esc(r.p.label)}</span>${
        f ? `<span class="x-select-n" title="${esc(tr("xs.hidden", { n: r.desc }))}">+${r.desc}</span>` : ""}${r.p.tail ? `<span class="x-select-tail">${esc(r.p.tail)}</span>` : ""}</li>`;
    }).join("")
      : `<li class="x-select-empty" role="presentation">${esc(tr("xs.none"))}</li>`;
    st.list.scrollTop = top;
    const bar = st.pop.querySelector(".x-select-folds");
    if (bar) bar.hidden = !st.tree || flat;
    let i = st.activeV != null ? st.items.findIndex((r) => r.opt.value === st.activeV) : -1;
    if (i < 0 && st.active != null && st.items[st.active] && st.activeV == null) i = st.active;
    if (i < 0) i = Math.max(0, st.items.findIndex((r) => r.opt.value === cur));
    st.active = i;
    mark(st);
  }
  // fold / unfold one node (value), or every node (value = true: fold all, false: unfold all)
  function toggle(st, value, fold) {
    if (typeof value === "boolean") {
      for (const r of rows(st.sel)) if (r.kids) { if (value) OPEN.delete(r.opt.value); else OPEN.add(r.opt.value); }
      st.reveal.clear();
    } else {
      const r = rows(st.sel).find((x) => x.opt && x.opt.value === value);
      if (!r || !r.kids) return;
      const now = folded(st, r);
      if (fold === undefined) fold = !now;
      if (fold === now) return;
      st.reveal.delete(value);
      if (fold) OPEN.delete(value); else OPEN.add(value);
      // the active row folded away: the node itself becomes active
      const act = st.items[st.active];
      if (fold && act) for (let x = act.parent; x; x = x.parent) if (x.opt.value === value) { st.activeV = value; break; }
    }
    saveFold();
    renderList(st);
    mark(st, true);
  }
  function mark(st, scroll) {
    st.list.querySelectorAll(".x-select-opt").forEach((el) => el.classList.remove("act"));
    const r = st.items[st.active];
    if (!r) return;
    st.activeV = r.opt.value;
    const el = st.list.querySelector(`.x-select-opt[data-v="${CSS.escape(r.opt.value)}"]`);
    if (el) { el.classList.add("act"); if (scroll) el.scrollIntoView({ block: scroll === "center" ? "center" : "nearest" }); st.list.setAttribute("aria-activedescendant", el.id = el.id || "xso-" + Math.random().toString(36).slice(2, 8)); }
  }
  function pick(st, value) {
    const sel = st.sel;
    close();
    if (sel.value === value) return;
    proto.set.call(sel, value);
    paint(sel);
    if (typeof window.electraSetActiveProject === "function" && sel.matches('select[id$="-project"], .cat-project select')) window.electraSetActiveProject(value);
    sel.dispatchEvent(new Event("input", { bubbles: true }));
    sel.dispatchEvent(new Event("change", { bubbles: true }));
    sel._xBtn.focus();
  }

  function show(sel) {
    close();
    const b = sel._xBtn;
    const pop = document.createElement("div");
    pop.className = "x-select-pop";
    const many = sel.options.length > 8;
    const folds = `<span class="x-select-folds" hidden>${[["xs.unfoldAll", "0", '<path d="M5 6l3-3 3 3M5 10l3 3 3-3"/>'], ["xs.foldAll", "1", '<path d="M5 3l3 3 3-3M5 13l3-3 3 3"/>']].map(([k, v, d]) =>
      `<button type="button" class="x-select-fa" data-all="${v}" title="${esc(tr(k))}" aria-label="${esc(tr(k))}" tabindex="-1"><svg viewBox="0 0 16 16" aria-hidden="true">${d}</svg></button>`).join("")}</span>`;
    pop.innerHTML = `<div class="x-select-bar">${many ? `<input type="search" class="x-select-filter" placeholder="${esc(tr("xs.filter"))}" aria-label="${esc(tr("xs.filter"))}" autocomplete="off" spellcheck="false">` : ""}${folds}</div><ul class="x-select-list" role="listbox" tabindex="-1"></ul>`;
    document.body.appendChild(pop);
    OPEN.clear();  // children folded: only the current project's ancestors open (below)
    const st = { sel, pop, list: pop.querySelector("ul"), q: "", items: [], active: null, activeV: null, reveal: new Set() };
    // the ancestors of the current project open, so that it is always visible when the list opens
    { const all = rows(sel), cur = all.find((r) => r.opt && r.opt.value === sel.value); for (let x = cur && cur.parent; x; x = x.parent) st.reveal.add(x.opt.value); }
    open = st;
    renderList(st);
    // under the button, kept on screen (above it when there is no room below)
    const r = b.getBoundingClientRect();
    const w = Math.max(r.width, Math.min(420, window.innerWidth - 16));
    pop.style.minWidth = `${Math.min(w, window.innerWidth - 16)}px`;
    const left = Math.max(8, Math.min(r.left, window.innerWidth - pop.offsetWidth - 8));
    const below = window.innerHeight - r.bottom - 12, above = r.top - 12;
    const maxH = Math.max(160, Math.min(480, below >= 240 || below >= above ? below : above));
    pop.style.maxHeight = `${maxH}px`;
    pop.style.left = `${left}px`;
    pop.style.width = `${pop.offsetWidth}px`;  // folding / unfolding does not resize the list
    pop.style.top = below >= 240 || below >= above ? `${r.bottom + 4}px` : `${Math.max(8, r.top - 4 - Math.min(maxH, pop.offsetHeight))}px`;
    b.setAttribute("aria-expanded", "true");
    b.classList.add("open");
    mark(st, "center");  // the current project in the middle of the list (its children folded)
    const f = pop.querySelector(".x-select-filter");
    (f || st.list).focus();
    if (f) f.addEventListener("input", () => { st.q = f.value; st.active = 0; st.activeV = null; renderList(st); });
    pop.addEventListener("mousedown", (e) => { if (e.target.closest(".x-select-tw, .x-select-fa")) e.preventDefault(); });  // keeps the focus
    pop.addEventListener("click", (e) => {
      e.stopPropagation();
      const tw = e.target.closest(".x-select-tw[data-tw]");
      if (tw) { toggle(st, tw.dataset.tw); return; }
      const fa = e.target.closest(".x-select-fa");
      if (fa) { toggle(st, fa.dataset.all === "1"); return; }
      const li = e.target.closest(".x-select-opt");
      if (li && !li.classList.contains("off")) pick(st, li.dataset.v);
    });
    pop.addEventListener("mousemove", (e) => {
      const li = e.target.closest(".x-select-opt");
      if (!li) return;
      const i = st.items.findIndex((x) => x.opt.value === li.dataset.v);
      if (i >= 0 && i !== st.active) { st.active = i; mark(st); }
    });
    pop.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); st.active = Math.min(st.items.length - 1, st.active + 1); mark(st, true); }
      else if (e.key === "ArrowUp") { e.preventDefault(); st.active = Math.max(0, st.active - 1); mark(st, true); }
      else if (e.key === "Home" && e.target === st.list) { e.preventDefault(); st.active = 0; mark(st, true); }
      else if (e.key === "End" && e.target === st.list) { e.preventDefault(); st.active = st.items.length - 1; mark(st, true); }
      else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && !st.q && (e.target === st.list || !e.target.value) && st.tree) {
        e.preventDefault();
        const it = st.items[st.active];
        if (!it) return;
        const r = rows(sel).find((x) => x.opt && x.opt.value === it.opt.value);
        if (e.key === "ArrowRight") {
          if (r.kids && folded(st, r)) toggle(st, r.opt.value, false);
          else if (r.kids) { const i = st.items.findIndex((x) => x.opt.value === r.opt.value); if (st.items[i + 1]) { st.active = i + 1; mark(st, true); } }
        } else if (r.kids && !folded(st, r)) toggle(st, r.opt.value, true);
        else if (r.parent) { const i = st.items.findIndex((x) => x.opt.value === r.parent.opt.value); if (i >= 0) { st.active = i; mark(st, true); } }
      }
      else if (e.key === "Enter") { e.preventDefault(); const it = st.items[st.active]; if (it) pick(st, it.opt.value); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); b.focus(); }
      else if (e.key === "Tab") close();
    });
  }
  function close() {
    if (!open) return;
    const b = open.sel._xBtn;
    open.pop.remove();
    if (b) { b.setAttribute("aria-expanded", "false"); b.classList.remove("open"); }
    open = null;
  }
  document.addEventListener("click", (e) => { if (open && !open.pop.contains(e.target)) close(); });
  window.addEventListener("resize", close);
  document.addEventListener("scroll", (e) => { if (open && !open.pop.contains(e.target)) close(); }, true);

  // enhance the pickers now and those the modules render later
  const scan = () => document.querySelectorAll(SELECTOR).forEach(enhance);
  let pending = false;
  new MutationObserver(() => {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => { pending = false; scan(); });
  }).observe(document.body, { childList: true, subtree: true });
  scan();
  if (typeof onLanguageChange === "function") onLanguageChange(() => document.querySelectorAll(SELECTOR).forEach(paint));
  window.electraXSelect = { enhance, close, refresh: (sel) => paint(sel), unfolded: () => [...OPEN] };
})();
