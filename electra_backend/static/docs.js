"use strict";
/* Electra — documentation viewer.
 *
 * - toolbar button #btn-docs opens a floating, movable, resizable window:
 *   table of contents (user guide + technical reference), full-text search
 *   (GET /docs/search, the same engine the AI assistant uses), page view;
 * - pages are Markdown served by GET /docs/page/<id>?lang= and rendered by a
 *   small built-in renderer (headings, lists, tables, code, links) -- no
 *   external library;
 * - AI assistant: replies built from the documentation carry `doc_refs`;
 *   they are shown as clickable "Sources" under the reply.
 * The guide exists in French and English; other UI languages use English.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const docLang = () => ((typeof PREFS !== "undefined" && PREFS.lang === "fr") ? "fr" : "en");
  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // same algorithm as electra_backend/docs.py slug()
  function slug(s) {
    return String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  }

  // ---- tiny Markdown renderer ------------------------------------------------
  function inline(s) {
    s = esc(s);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
    s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, txt, href) => {
      if (/^https?:/i.test(href)) return `<a href="${href}" target="_blank" rel="noopener">${txt}</a>`;
      const [page, anchor] = href.replace(/\.md/, "").split("#");
      return `<a href="#" data-doc="${esc(page || "")}" data-anchor="${esc(anchor || "")}">${txt}</a>`;
    });
    return s;
  }

  function renderMarkdown(md) {
    const lines = md.replace(/\r/g, "").split("\n");
    const out = [];
    let i = 0;
    const isTableSep = (l) => /^\s*\|?\s*:?-{3,}/.test(l);
    while (i < lines.length) {
      const l = lines[i];
      if (/^```/.test(l)) {
        const buf = [];
        i++;
        while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]);
        i++;
        out.push(`<pre><code>${esc(buf.join("\n"))}</code></pre>`);
        continue;
      }
      const h = l.match(/^(#{1,4})\s+(.+)$/);
      if (h) {
        const n = h[1].length;
        out.push(`<h${n} id="doc-${slug(h[2])}">${inline(h[2])}</h${n}>`);
        i++;
        continue;
      }
      if (/^\s*\|/.test(l) && i + 1 < lines.length && isTableSep(lines[i + 1])) {
        const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const head = cells(l);
        i += 2;
        const rows = [];
        while (i < lines.length && /^\s*\|/.test(lines[i])) rows.push(cells(lines[i++]));
        out.push(`<table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead><tbody>` +
          rows.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("") + "</tbody></table>");
        continue;
      }
      if (/^\s*([-*]|\d+\.)\s+/.test(l)) {
        const ordered = /^\s*\d+\./.test(l);
        const items = [];
        while (i < lines.length && (/^\s*([-*]|\d+\.)\s+/.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && items.length))) {
          const m = lines[i].match(/^(\s*)([-*]|\d+\.)\s+(.*)$/);
          if (m) items.push({ depth: m[1].length >= 2 ? 1 : 0, text: m[3] });
          else items[items.length - 1].text += " " + lines[i].trim();
          i++;
        }
        const tag = ordered ? "ol" : "ul";
        let html = `<${tag}>`, open = false;
        items.forEach((it, k) => {
          if (it.depth && !open) { html = html.replace(/<\/li>$/, "") + "<ul>"; open = true; }
          if (!it.depth && open) { html += "</ul></li>"; open = false; }
          html += `<li>${inline(it.text)}</li>`;
          if (k === items.length - 1 && open) html += "</ul></li>";
        });
        out.push(html + `</${tag}>`);
        continue;
      }
      if (/^>\s?/.test(l)) {
        const buf = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, ""));
        out.push(`<blockquote>${inline(buf.join(" "))}</blockquote>`);
        continue;
      }
      if (/^\s*(-{3,}|\*{3,})\s*$/.test(l)) { out.push("<hr>"); i++; continue; }
      if (!l.trim()) { i++; continue; }
      const buf = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|\s*[-*]\s|\s*\d+\.\s|\s*\||>)/.test(lines[i])) buf.push(lines[i++]);
      if (!buf.length) buf.push(lines[i++]);
      out.push(`<p>${inline(buf.join(" "))}</p>`);
    }
    return out.join("\n");
  }

  // ---- viewer window ---------------------------------------------------------
  let win = null, current = { id: null, anchor: null }, docsList = [];

  function build() {
    win = document.createElement("section");
    win.className = "docs-win";
    win.hidden = true;
    win.setAttribute("role", "dialog");
    win.innerHTML = `
      <header class="docs-head">
        <svg class="docs-icon" viewBox="0 0 24 24"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5M8 7h7M8 11h7"/></svg>
        <span class="docs-title"></span>
        <input type="search" class="docs-search" autocomplete="off">
        <button type="button" class="docs-close" aria-label="×">✕</button>
      </header>
      <div class="docs-main">
        <nav class="docs-toc"></nav>
        <article class="docs-page"></article>
      </div>`;
    document.body.appendChild(win);
    win.querySelector(".docs-close").addEventListener("click", close);
    const input = win.querySelector(".docs-search");
    let timer = null;
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => doSearch(input.value), 200); });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { clearTimeout(timer); doSearch(input.value); } });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && win && !win.hidden) close(); });
    win.addEventListener("click", (e) => {
      const a = e.target.closest("[data-doc]");
      if (!a) return;
      e.preventDefault();
      open(a.dataset.doc || current.id, a.dataset.anchor || "");
    });
    // move by the header (not from the search box / close button)
    const head = win.querySelector(".docs-head");
    head.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest("input, button")) return;
      e.preventDefault();
      const r = win.getBoundingClientRect(), x0 = e.clientX - r.left, y0 = e.clientY - r.top;
      const mv = (ev) => {
        win.style.left = Math.min(Math.max(ev.clientX - x0, 0), window.innerWidth - 120) + "px";
        win.style.top = Math.min(Math.max(ev.clientY - y0, 0), window.innerHeight - 40) + "px";
      };
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", mv);
      window.addEventListener("pointerup", up);
    });
    labels();
  }

  function labels() {
    if (!win) return;
    win.querySelector(".docs-title").textContent = tr("doc.title");
    win.querySelector(".docs-search").placeholder = tr("doc.search.ph");
    win.querySelector(".docs-close").title = tr("doc.close");
    win.setAttribute("aria-label", tr("doc.title"));
  }

  async function loadToc() {
    const r = await fetch(`/docs?lang=${docLang()}`).then((x) => x.json()).catch(() => null);
    docsList = (r && r.docs) || [];
    const nav = win.querySelector(".docs-toc");
    const group = (sec, label) => {
      const items = docsList.filter((d) => d.section === sec);
      if (!items.length) return "";
      return `<div class="docs-toc-group">${esc(label)}</div>` +
        items.map((d) => `<a href="#" class="docs-toc-item" data-doc="${esc(d.id)}">${esc(d.title)}</a>`).join("");
    };
    nav.innerHTML = group("guide", tr("doc.guide")) + group("reference", tr("doc.reference"));
  }

  function markToc() {
    win.querySelectorAll(".docs-toc-item").forEach((a) => {
      const same = a.dataset.doc === current.id || a.dataset.doc.split("-")[0] === String(current.id || "").split("-")[0] && !/^ref-/.test(a.dataset.doc);
      a.classList.toggle("active", !!same);
    });
  }

  async function showPage(id, anchor) {
    const page = win.querySelector(".docs-page");
    const r = await fetch(`/docs/page/${encodeURIComponent(id)}?lang=${docLang()}`).then((x) => x.json()).catch(() => null);
    if (!r || !r.ok) { page.innerHTML = `<p class="docs-empty">${esc(tr("doc.notfound"))}</p>`; return; }
    current = { id: r.doc.id, anchor: anchor || "" };
    page.innerHTML = renderMarkdown(r.doc.markdown);
    markToc();
    const target = anchor && page.querySelector(`#doc-${CSS.escape(anchor)}`);
    if (target) {
      target.scrollIntoView({ block: "start" });
      target.classList.add("docs-flash");
      setTimeout(() => target.classList.remove("docs-flash"), 1600);
    } else page.scrollTop = 0;
  }

  async function doSearch(q) {
    q = (q || "").trim();
    if (!q) { if (current.id) showPage(current.id, current.anchor); return; }
    const page = win.querySelector(".docs-page");
    const r = await fetch(`/docs/search?lang=${docLang()}&q=${encodeURIComponent(q)}`).then((x) => x.json()).catch(() => null);
    const res = (r && r.results) || [];
    page.innerHTML = `<h2>${esc(tr("doc.results", { n: res.length }))}</h2>` + (res.length
      ? res.map((h) => `<a href="#" class="docs-hit" data-doc="${esc(h.doc_id)}" data-anchor="${esc(h.anchor)}">
          <strong>${esc(h.heading)}</strong><span class="docs-hit-page">${esc(h.doc_title)}</span>
          <span class="docs-hit-snip">${esc(h.snippet)}</span></a>`).join("")
      : `<p class="docs-empty">${esc(tr("doc.noresult"))}</p>`);
  }

  async function open(id, anchor) {
    if (!win) build();
    const first = win.hidden;
    win.hidden = false;
    if (first && !win.style.left) {
      const w = Math.min(980, window.innerWidth - 40), h = Math.min(720, window.innerHeight - 80);
      Object.assign(win.style, { width: w + "px", height: h + "px", left: (window.innerWidth - w) / 2 + "px", top: "60px" });
    }
    await loadToc();
    await showPage(id || current.id || (docsList[0] && docsList[0].id), anchor);
  }

  function close() { if (win) win.hidden = true; }

  window.electraDocs = { open, close, search: doSearch, render: renderMarkdown };

  // ---- toolbar button --------------------------------------------------------
  const btn = document.getElementById("btn-docs");
  if (btn) btn.addEventListener("click", () => (win && !win.hidden ? close() : open()));

  if (typeof onLanguageChange === "function") {
    onLanguageChange(() => {
      labels();
      if (win && !win.hidden) open(current.id, current.anchor);
      document.querySelectorAll(".ai-doc-sources-label").forEach((el) => { el.textContent = tr("doc.sources"); });
    });
  }

  // ---- AI assistant: clickable sources under replies built from the docs -------
  if (typeof window.aiRenderTurn === "function") {
    const original = window.aiRenderTurn;
    window.aiRenderTurn = function (turn) {
      original(turn);
      const refs = (turn && turn.doc_refs) || [];
      if (!refs.length) return;
      const bots = document.querySelectorAll("#ai-log .ai-msg.bot");
      const box = bots[bots.length - 1];
      if (!box) return;
      const div = document.createElement("div");
      div.className = "ai-doc-sources";
      const lab = document.createElement("span");
      lab.className = "ai-doc-sources-label";
      lab.textContent = tr("doc.sources");
      div.appendChild(lab);
      for (const r of refs) {
        const a = document.createElement("a");
        a.href = "#";
        a.className = "ai-doc-link";
        a.textContent = `📖 ${r.doc_title} › ${r.heading}`;
        a.addEventListener("click", (e) => { e.preventDefault(); open(r.doc_id, r.anchor); });
        div.appendChild(a);
      }
      box.appendChild(div);
    };
  }
})();
