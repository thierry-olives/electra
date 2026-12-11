"use strict";
/* EtapX collaborative space (feedback.py, /feedback/*): feature requests and bug reports.
 *
 * window.EtapXFeedback.mount(listEl, sheetEl, {admin}) draws the list (filters, sort, votes) in listEl and
 * the selected request (or the new-request form) in sheetEl. Used by:
 *  - /feedback.html — every signed-in account (opened from the account menu of the title bar): its own
 *    requests (public or private) and the public ones of every organisation, one vote each, taken back;
 *  - /platform.html → « Demandes » — the platform administrators: every request, private ones too, the
 *    author's e-mail, filters by organisation / visibility, the lifecycle transitions with a comment.
 * The server decides everything (who sees, who votes, who moves a request): the page shows what it says.
 */
(function () {
  const TXT = {
    fr: {
      space: "Espace collaboratif", intro: "Proposez une évolution, déclarez un bug ou partagez votre vision du produit. Les demandes publiques sont visibles par tous les utilisateurs d'EtapX, qui peuvent voter pour elles ; les demandes privées ne sont vues que par vous et les administrateurs de la plateforme.",
      adminIntro: "Toutes les demandes de toutes les organisations, privées comprises. Triez par votes pour voir les plus attendues.",
      new: "+ Nouvelle demande", all: "Toutes", mine: "Mes demandes", voted: "Mes votes", publicOnly: "Publiques",
      kind: "Type", feature: "Évolution", bug: "Bug", vision: "Vision", product: "Produit concerné", anyProduct: "Tous les produits", anyKind: "Tous les types",
      state: "État", anyState: "Tous les états", open: "Ouvertes", closed: "Closes", visibility: "Visibilité", anyVis: "Publiques et privées",
      public: "Publique", private: "Privée", publicHint: "visible par tous les utilisateurs, qui peuvent voter", privateHint: "visible par vous et les administrateurs de la plateforme seulement",
      org: "Organisation", anyOrg: "Toutes les organisations", search: "Rechercher (texte ou #numéro)", sort: "Tri", s_votes: "Plus votées", s_recent: "Plus récentes", s_updated: "Mises à jour", s_number: "Numéro",
      title: "Titre", description: "Description", descHint: "Pour un bug : ce que vous faisiez, ce qui s'est passé, ce que vous attendiez.", hint_feature: "Ce que vous voulez faire, pourquoi, et ce que cela vous apporterait.", hint_bug: "Ce que vous faisiez, ce qui s'est passé, ce que vous attendiez.", hint_vision: "Partagez votre vision du produit : où EtapX devrait aller, les usages et les besoins de demain, ce qui ferait la différence pour vous.", p_global: "EtapX (le produit dans son ensemble)", severity: "Gravité", sev_: "—", sev_minor: "Mineure", sev_major: "Majeure", sev_critical: "Critique", sev_blocking: "Bloquante",
      from: "Émise par", fromYou: "Émise par vous", noOrg: "sans organisation", submit: "Envoyer la demande", save: "Enregistrer", cancel: "Annuler", edit: "Modifier",
      vote: "Voter", unvote: "Retirer mon vote", votes: "{n} vote(s)", noVote: "Pas de vote pour une demande privée.", closedVote: "Demande close : plus de vote.",
      history: "Historique", comment: "Commentaire", addComment: "Ajouter un commentaire", commentReq: "Commentaire (obligatoire)", commentOpt: "Commentaire (facultatif, visible par ceux qui voient la demande)",
      created: "créée", edited: "modifiée", visibilityCh: "visibilité : {v}", commented: "commentaire", lifecycle: "Cycle de vie", move: "Faire passer à",
      empty: "Aucune demande.", pick: "Sélectionnez une demande, ou créez-en une.", sent: "Demande envoyée.", saved: "Enregistré.", withdraw: "Retirer ma demande",
      makePublic: "Rendre publique", makePrivate: "Rendre privée", total: "{n} demande(s)", by: "par {who}", admin: "administrateur",
      st_submitted: "Soumise", st_under_review: "En analyse", st_accepted: "Acceptée", st_in_progress: "En cours", st_done: "Livrée", st_rejected: "Refusée", st_duplicate: "Doublon", st_withdrawn: "Retirée",
      p_design: "EtapX Schematic", p_catalog: "EtapX Catalog", p_warehouse: "EtapX Warehouse", p_insight: "EtapX Model (3DInsight)", p_manage: "EtapX Manage", p_manufacturing: "EtapX Manufacturing",
      p_trace: "EtapX Trace", p_admin: "EtapX Admin", p_platform: "Plateforme (compte, organisations, partage)", p_assistant: "Assistant IA", p_other: "Autre",
    },
    en: {
      space: "Collaborative space", intro: "Suggest an improvement, report a bug or share your vision of the product. Public requests are visible to every EtapX user, who can vote for them; private requests are seen by you and the platform administrators only.",
      adminIntro: "Every request of every organisation, private ones included. Sort by votes to see the most wanted.",
      new: "+ New request", all: "All", mine: "My requests", voted: "My votes", publicOnly: "Public",
      kind: "Type", feature: "Improvement", bug: "Bug", vision: "Vision", product: "Product concerned", anyProduct: "All products", anyKind: "All types",
      state: "State", anyState: "All states", open: "Open", closed: "Closed", visibility: "Visibility", anyVis: "Public and private",
      public: "Public", private: "Private", publicHint: "visible to every user, who can vote", privateHint: "visible to you and the platform administrators only",
      org: "Organisation", anyOrg: "All organisations", search: "Search (text or #number)", sort: "Sort", s_votes: "Most voted", s_recent: "Newest", s_updated: "Recently updated", s_number: "Number",
      title: "Title", description: "Description", descHint: "For a bug: what you were doing, what happened, what you expected.", hint_feature: "What you want to do, why, and what it would bring you.", hint_bug: "What you were doing, what happened, what you expected.", hint_vision: "Share your vision of the product: where EtapX should go, tomorrow's uses and needs, what would make the difference for you.", p_global: "EtapX (the product as a whole)", severity: "Severity", sev_: "—", sev_minor: "Minor", sev_major: "Major", sev_critical: "Critical", sev_blocking: "Blocking",
      from: "Submitted by", fromYou: "Submitted by you", noOrg: "no organisation", submit: "Send the request", save: "Save", cancel: "Cancel", edit: "Edit",
      vote: "Vote", unvote: "Take my vote back", votes: "{n} vote(s)", noVote: "A private request takes no vote.", closedVote: "Closed request: no more votes.",
      history: "History", comment: "Comment", addComment: "Add a comment", commentReq: "Comment (required)", commentOpt: "Comment (optional, visible to those who see the request)",
      created: "created", edited: "edited", visibilityCh: "visibility: {v}", commented: "comment", lifecycle: "Lifecycle", move: "Move to",
      empty: "No request.", pick: "Select a request, or create one.", sent: "Request sent.", saved: "Saved.", withdraw: "Withdraw my request",
      makePublic: "Make public", makePrivate: "Make private", total: "{n} request(s)", by: "by {who}", admin: "administrator",
      st_submitted: "Submitted", st_under_review: "Under review", st_accepted: "Accepted", st_in_progress: "In progress", st_done: "Delivered", st_rejected: "Rejected", st_duplicate: "Duplicate", st_withdrawn: "Withdrawn",
      p_design: "EtapX Schematic", p_catalog: "EtapX Catalog", p_warehouse: "EtapX Warehouse", p_insight: "EtapX Model (3DInsight)", p_manage: "EtapX Manage", p_manufacturing: "EtapX Manufacturing",
      p_trace: "EtapX Trace", p_admin: "EtapX Admin", p_platform: "Platform (account, organisations, sharing)", p_assistant: "AI assistant", p_other: "Other",
    },
  };
  const lang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  const T = (k, p) => { let s = (TXT[lang()] || TXT.en)[k] || TXT.en[k] || k; if (p) s = s.replace(/\{(\w+)\}/g, (m, n) => (p[n] == null ? m : p[n])); return s; };
  const h = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const when = (ts) => (ts ? new Date(ts * 1000).toLocaleString(typeof currentLocale === "function" ? currentLocale() : undefined, { dateStyle: "short", timeStyle: "short" }) : "—");
  const CAT_COLOR = { new: "#64748b", review: "#b45309", in_progress: "#1a56db", done: "#1d7a45", cancelled: "#9ca3af" };

  const CSS = `
  .fb-filters { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0 10px; }
  .fb-filters select, .fb-filters input { width: auto; flex: 1 1 140px; padding: 5px 8px; font-size: 12.5px; }
  .fb-scope { display: flex; gap: 4px; margin: 6px 0; flex-wrap: wrap; }
  .fb-scope button { border: 1px solid var(--line); background: none; color: var(--soft); border-radius: 999px; padding: 3px 11px; cursor: pointer; font: inherit; font-size: 12.5px; }
  .fb-scope button.on { color: var(--accent); border-color: var(--accent); font-weight: 600; }
  .fb-stats { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; }
  .fb-stats button { border: 1px solid var(--line); background: var(--panel); color: var(--ink); border-radius: 7px; padding: 3px 8px; cursor: pointer; font: inherit; font-size: 12px; }
  .fb-stats button.on { border-color: var(--accent); }
  .fb-stats b { margin-left: 4px; }
  .fb-list { list-style: none; margin: 0; padding: 0; }
  .fb-list li { display: grid; grid-template-columns: 52px minmax(0, 1fr); gap: 10px; padding: 9px 6px; border-bottom: 1px solid var(--line); cursor: pointer; }
  .fb-list li:hover, .fb-list li.on { background: var(--hover); }
  .fb-vote { display: flex; flex-direction: column; align-items: center; justify-content: center; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); color: var(--soft); cursor: pointer; font: inherit; padding: 4px 0; min-height: 46px; }
  .fb-vote .n { font-weight: 700; font-size: 15px; color: var(--ink); }
  .fb-vote.on { border-color: var(--accent); color: var(--accent); background: color-mix(in srgb, var(--accent) 8%, transparent); }
  .fb-vote.on .n { color: var(--accent); }
  .fb-vote[disabled] { cursor: default; opacity: .55; }
  .fb-t { font-weight: 600; } .fb-num { color: var(--soft); font-weight: 500; margin-right: 4px; }
  .fb-meta { color: var(--soft); font-size: 12px; margin-top: 3px; display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; }
  .fb-st { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 600; }
  .fb-st i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .fb-k { font-size: 11px; padding: 0 6px; border-radius: 4px; border: 1px solid currentColor; }
  .fb-k.bug { color: #c0392b; } .fb-k.feature { color: #1a56db; } .fb-k.vision { color: #7c3aed; }
  .fb-lock { font-size: 11px; color: #b45309; }
  .fb-desc { white-space: pre-wrap; background: var(--bg); border: 1px solid var(--line); border-radius: 8px; padding: 9px 11px; margin: 8px 0; max-height: 320px; overflow: auto; }
  .fb-hist { list-style: none; padding: 0; margin: 6px 0; font-size: 12.5px; }
  .fb-hist li { padding: 5px 0; border-top: 1px dashed var(--line); }
  .fb-hist .c { white-space: pre-wrap; margin-top: 2px; padding-left: 8px; border-left: 2px solid var(--accent); }
  .fb-vis { display: flex; flex-direction: column; gap: 4px; }
  .fb-vis label { display: flex; gap: 7px; align-items: flex-start; font-weight: 500; color: var(--ink); margin: 0; }
  .fb-vis input { width: auto; margin-top: 3px; }
  .fb-vis small { color: var(--soft); display: block; }
  .fb-sheet textarea { width: 100%; min-height: 120px; padding: 7px 9px; border: 1px solid var(--line); border-radius: 7px; background: var(--panel); color: var(--ink); font: inherit; resize: vertical; }
  .fb-sheet textarea.small { min-height: 60px; }
  .fb-trans { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
  .fb-trans button.demote { opacity: .85; }
  .fb-origin { font-size: 12.5px; background: var(--hover); border-radius: 7px; padding: 6px 9px; margin-top: 8px; }
  .fb-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  `;

  function mount(listEl, sheetEl, opts) {
    opts = opts || {};
    if (!document.getElementById("fb-css")) {
      const st = document.createElement("style");
      st.id = "fb-css";
      st.textContent = CSS;
      document.head.appendChild(st);
    }
    sheetEl.classList.add("fb-sheet");
    const S = { meta: null, items: [], counts: {}, sel: null, cur: null, editing: false, draft: null,  // draft: the form being typed
      q: { scope: "all", kind: "", product: "", state: opts.admin ? "open" : "", visibility: "", org: "", text: "", sort: "votes" } };
    const stOf = (k) => (S.meta.lifecycle.states.find((s) => s.key === k) || {});
    async function api(method, url, body) {
      const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
      const j = await r.json().catch(() => ({}));
      if (!j.ok) { const e = new Error((j.errors && j.errors[0] && j.errors[0].message) || `HTTP ${r.status}`); e.status = r.status; throw e; }
      return j;
    }
    const state = (k) => { const c = CAT_COLOR[stOf(k).category] || "#64748b"; return `<span class="fb-st" style="color:${c}"><i style="background:${c}"></i>${h(T("st_" + k))}</span>`; };
    const orgName = (a) => (a.org && (a.org.name || a.org.code)) || T("noOrg");
    async function load() {
      if (!S.meta) S.meta = await api("GET", "/feedback/meta");
      const qs = new URLSearchParams(Object.entries(S.q).filter(([, v]) => v)).toString();
      const j = await api("GET", "/feedback" + (qs ? "?" + qs : ""));
      S.items = j.requests; S.counts = j.counts || {};
    }
    async function select(id) {
      S.sel = id; S.editing = false;
      S.cur = id && id !== "new" ? (await api("GET", `/feedback/${id}`)).request : null;
      render();
    }
    function voteBtn(r) {
      const dis = !r.can_vote && !r.voted;
      return `<button type="button" class="fb-vote${r.voted ? " on" : ""}" data-vote="${h(r.id)}"${dis ? " disabled" : ""}
        title="${h(r.visibility === "private" ? T("noVote") : r.final && !r.voted ? T("closedVote") : r.voted ? T("unvote") : T("vote"))}">
        <span>▲</span><span class="n">${r.votes}</span></button>`;
    }
    async function doVote(id) {
      const r = S.items.find((x) => x.id === id) || S.cur;
      if (!r) return;
      const out = (await api("POST", `/feedback/${id}/vote`, { vote: !r.voted })).request;
      const i = S.items.findIndex((x) => x.id === id);
      if (i >= 0) S.items[i] = Object.assign(S.items[i], out);
      if (S.cur && S.cur.id === id) S.cur = out;
      render();
    }
    function renderList() {
      const M = S.meta, q = S.q, c = S.counts;
      const opt = (v, label, cur) => `<option value="${h(v)}"${cur === v ? " selected" : ""}>${h(label)}</option>`;
      const scopes = opts.admin ? [] : ["all", "mine", "voted"];
      listEl.innerHTML = `<h2>${h(opts.admin ? T("space") : T("space"))}<button type="button" class="primary" id="fb-new">${h(T("new"))}</button></h2>
        <p class="hint">${h(opts.admin ? T("adminIntro") : T("intro"))}</p>
        ${scopes.length ? `<div class="fb-scope">${scopes.map((s) => `<button type="button" data-scope="${s}" class="${q.scope === s ? "on" : ""}">${h(T(s))}</button>`).join("")}</div>` : ""}
        ${opts.admin ? `<div class="fb-stats">${M.lifecycle.states.map((s) => `<button type="button" data-st="${s.key}" class="${q.state === s.key ? "on" : ""}">${state(s.key)}<b>${(c.state || {})[s.key] || 0}</b></button>`).join("")}</div>` : ""}
        <div class="fb-filters">
          <input id="fb-text" type="search" placeholder="${h(T("search"))}" value="${h(q.text)}">
          <select id="fb-kind">${opt("", T("anyKind"), q.kind)}${M.kinds.map((k) => opt(k, T(k), q.kind)).join("")}</select>
          <select id="fb-product">${opt("", T("anyProduct"), q.product)}${M.products.map((p) => opt(p, T("p_" + p), q.product)).join("")}</select>
          <select id="fb-state">${opt("", T("anyState"), q.state)}${opt("open", T("open"), q.state)}${opt("closed", T("closed"), q.state)}${M.lifecycle.states.map((s) => opt(s.key, T("st_" + s.key), q.state)).join("")}</select>
          ${opts.admin ? `<select id="fb-vis">${opt("", T("anyVis"), q.visibility)}${M.visibilities.map((v) => opt(v, T(v), q.visibility)).join("")}</select>
            <select id="fb-org">${opt("", T("anyOrg"), q.org)}${Object.keys(c.org || {}).sort().map((o) => opt(o === "—" ? "" : o, `${o} (${c.org[o]})`, q.org)).join("")}</select>` : ""}
          <select id="fb-sort" title="${h(T("sort"))}">${["votes", "recent", "updated", "number"].map((s) => opt(s, T("s_" + s), q.sort)).join("")}</select>
        </div>
        <p class="hint">${h(T("total", { n: S.items.length }))}</p>
        ${S.items.length ? `<ul class="fb-list">${S.items.map((r) => `<li data-id="${h(r.id)}" class="${S.sel === r.id ? "on" : ""}">${voteBtn(r)}
          <div><div class="fb-t"><span class="fb-num">#${r.number}</span>${h(r.title)}</div>
            <div class="fb-meta"><span class="fb-k ${h(r.kind)}">${h(T(r.kind))}</span>${state(r.state)}<span>${h(T("p_" + r.product))}</span>
              ${r.visibility === "private" ? `<span class="fb-lock">🔒 ${h(T("private"))}</span>` : ""}
              <span>${h(r.mine ? T("fromYou") : `${r.author.name} · ${orgName(r.author)}`)}${opts.admin && r.author.email && !r.mine ? ` &lt;${h(r.author.email)}&gt;` : ""}</span><span>${h(when(r.created_at))}</span></div></div></li>`).join("")}</ul>`
        : `<p class="hint">${h(T("empty"))}</p>`}`;
      const $ = (s) => listEl.querySelector(s);
      $("#fb-new").onclick = () => { S.sel = "new"; S.cur = null; S.editing = false; render(); };
      listEl.querySelectorAll("[data-scope]").forEach((b) => { b.onclick = () => refresh({ scope: b.dataset.scope }); });
      listEl.querySelectorAll("[data-st]").forEach((b) => { b.onclick = () => refresh({ state: S.q.state === b.dataset.st ? "" : b.dataset.st }); });
      const bind = (id, key) => { const el = $(id); if (el) el.onchange = () => refresh({ [key]: el.value }); };
      bind("#fb-kind", "kind"); bind("#fb-product", "product"); bind("#fb-state", "state"); bind("#fb-vis", "visibility"); bind("#fb-org", "org"); bind("#fb-sort", "sort");
      let tm = null;
      $("#fb-text").oninput = (e) => { clearTimeout(tm); tm = setTimeout(() => refresh({ text: e.target.value }, true), 300); };
      listEl.querySelectorAll("li[data-id]").forEach((li) => { li.onclick = () => select(li.dataset.id).catch(fail); });
      listEl.querySelectorAll("[data-vote]").forEach((b) => { b.onclick = (e) => { e.stopPropagation(); doVote(b.dataset.vote).catch(fail); }; });
    }
    function form(r) {
      const M = S.meta, cur = r || { kind: "feature", product: "", severity: "", visibility: "public", title: "", description: "" };
      const opt = (v, label) => `<option value="${h(v)}"${cur.product === v ? " selected" : ""}>${h(label)}</option>`;
      const o = M.origin;
      return `<label>${h(T("kind"))}</label><select id="f-kind">${M.kinds.map((k) => `<option value="${k}"${cur.kind === k ? " selected" : ""}>${h(T(k))}</option>`).join("")}</select>
        <label>${h(T("product"))}</label><select id="f-product"><option value="" disabled${cur.product ? "" : " selected"}>—</option>${M.products.map((p) => opt(p, T("p_" + p))).join("")}</select>
        <div id="f-sev-w"${cur.kind === "bug" ? "" : " hidden"}><label>${h(T("severity"))}</label><select id="f-sev">${["", ...M.severities].map((s) => `<option value="${s}"${cur.severity === s ? " selected" : ""}>${h(T("sev_" + s))}</option>`).join("")}</select></div>
        <label>${h(T("title"))}</label><input id="f-title" maxlength="160" value="${h(cur.title)}">
        <label>${h(T("description"))}</label><textarea id="f-desc" maxlength="8000">${h(cur.description)}</textarea><p class="hint" id="f-hint">${h(T("hint_" + cur.kind))}</p>
        <label>${h(T("visibility"))}</label><div class="fb-vis">${M.visibilities.map((v) => `<label><input type="radio" name="f-vis" value="${v}"${cur.visibility === v ? " checked" : ""}>
          <span>${v === "private" ? "🔒 " : ""}${h(T(v))}<small>${h(T(v + "Hint"))}</small></span></label>`).join("")}</div>
        ${S.sel !== "new" ? "" : `<div class="fb-origin">${h(T("from"))} <b>${h(o.name || o.email)}</b> · ${h(o.org_name || T("noOrg"))}</div>`}`;
    }
    const readForm = () => ({ kind: sheetEl.querySelector("#f-kind").value, product: sheetEl.querySelector("#f-product").value, severity: sheetEl.querySelector("#f-sev").value,
      title: sheetEl.querySelector("#f-title").value, description: sheetEl.querySelector("#f-desc").value,
      visibility: (sheetEl.querySelector('input[name="f-vis"]:checked') || {}).value || "public" });
    function bindForm() {
      const k = sheetEl.querySelector("#f-kind");
      k.onchange = () => {
        sheetEl.querySelector("#f-sev-w").hidden = k.value !== "bug";
        sheetEl.querySelector("#f-hint").textContent = T("hint_" + k.value);
        const p = sheetEl.querySelector("#f-product");
        if (k.value === "vision" && !p.value) p.value = "global";  // a vision is mostly about EtapX as a whole
      };
      const keep = () => { S.draft = { key: S.sel, ...readForm() }; };
      sheetEl.querySelectorAll("#f-kind, #f-product, #f-sev, #f-title, #f-desc, input[name=f-vis]").forEach((el) => { el.addEventListener("input", keep); el.addEventListener("change", keep); });
    }
    const draftFor = (key, base) => (S.draft && S.draft.key === key ? Object.assign({}, base || {}, S.draft) : base);
    function msg(text, ok) { const m = sheetEl.querySelector("#fb-msg"); if (m) { m.className = "msg " + (ok ? "ok" : "err"); m.textContent = text; } }
    function fail(x) { if (sheetEl.querySelector("#fb-msg")) msg(x.message); else listEl.insertAdjacentHTML("beforeend", `<p class="msg err">${h(x.message)}</p>`); if (x.status === 409) select(S.sel).catch(() => {}); }
    function histLine(e) {
      const what = e.action === "created" ? T("created") : e.action === "edited" ? T("edited") : e.action === "visibility" ? T("visibilityCh", { v: T(e.data.to) })
        : e.action === "comment" ? T("commented") : `${T("st_" + e.from)} → ${T("st_" + e.to)}`;
      return `<li><span class="hint">${h(when(e.at))}</span> · <b>${h(what)}</b> · ${h(T("by", { who: e.by.name }))}${e.by.admin ? ` <span class="badge adm">${h(T("admin"))}</span>` : ""}
        ${e.comment ? `<div class="c">${h(e.comment)}</div>` : ""}</li>`;
    }
    function renderSheet() {
      if (!S.sel) { sheetEl.innerHTML = `<p class="hint">${h(T("pick"))}</p>`; return; }
      if (S.sel === "new") {
        sheetEl.innerHTML = `<h2>${h(T("new").replace(/^\+\s*/, ""))}</h2>${form(draftFor("new", null))}
          <div class="fb-actions"><button type="button" class="primary" id="f-go">${h(T("submit"))}</button></div><p class="msg" id="fb-msg"></p>`;
        bindForm();
        sheetEl.querySelector("#f-go").onclick = async () => {
          try { const r = (await api("POST", "/feedback", readForm())).request; S.draft = null; await load(); await select(r.id); msg(T("sent"), true); } catch (x) { msg(x.message); }
        };
        return;
      }
      const r = S.cur;
      if (!r) { sheetEl.innerHTML = ""; return; }
      if (S.editing) {
        sheetEl.innerHTML = `<h2>#${r.number}</h2>${form(draftFor(r.id, r))}<div class="fb-actions"><button type="button" class="primary" id="f-save">${h(T("save"))}</button>
          <button type="button" class="btn" id="f-cancel">${h(T("cancel"))}</button></div><p class="msg" id="fb-msg"></p>`;
        bindForm();
        sheetEl.querySelector("#f-cancel").onclick = () => { S.editing = false; S.draft = null; render(); };
        sheetEl.querySelector("#f-save").onclick = async () => {
          try { S.cur = (await api("POST", `/feedback/${r.id}`, Object.assign(readForm(), { version: r.version }))).request; S.editing = false; S.draft = null; await load(); render(); msg(T("saved"), true); }
          catch (x) { msg(x.message); if (x.status === 409) select(r.id).catch(() => {}); }
        };
        return;
      }
      const trs = r.transitions || [];
      const needC = trs.some((t) => t.comment_required);
      sheetEl.innerHTML = `<div style="display:grid;grid-template-columns:52px minmax(0,1fr);gap:10px;align-items:start">${voteBtn(r)}
          <div><h2 style="margin:0"><span><span class="fb-num">#${r.number}</span>${h(r.title)}</span></h2>
          <div class="fb-meta"><span class="fb-k ${h(r.kind)}">${h(T(r.kind))}</span>${state(r.state)}<span>${h(T("p_" + r.product))}</span>
            ${r.kind === "bug" && r.severity ? `<span>${h(T("severity"))} : ${h(T("sev_" + r.severity))}</span>` : ""}
            <span class="${r.visibility === "private" ? "fb-lock" : ""}">${r.visibility === "private" ? "🔒 " : ""}${h(T(r.visibility))}</span></div></div></div>
        <div class="fb-origin">${h(T("from"))} <b>${h(r.author.name)}</b>${r.author.email ? ` &lt;${h(r.author.email)}&gt;` : ""} · ${h(T("org"))} <b>${h(orgName(r.author))}</b>${r.author.org && r.author.org.code ? ` <span class="code">${h(r.author.org.code)}</span>` : ""} · ${h(when(r.created_at))}</div>
        ${r.description ? `<div class="fb-desc">${h(r.description)}</div>` : ""}
        <p class="hint">${h(T("votes", { n: r.votes }))}${r.visibility === "private" ? " · " + h(T("noVote")) : r.final ? " · " + h(T("closedVote")) : ""}</p>
        <div class="fb-actions">
          ${r.can_edit ? `<button type="button" class="btn" id="f-edit">${h(T("edit"))}</button>` : ""}
          ${r.can_change_visibility ? `<button type="button" class="btn" id="f-vis">${h(T(r.visibility === "public" ? "makePrivate" : "makePublic"))}</button>` : ""}
        </div>
        ${trs.length ? `<label>${h(T("lifecycle"))} — ${h(T("move"))}</label>
          <textarea class="small" id="f-tc" placeholder="${h(needC ? T("commentOpt") : T("commentOpt"))}"></textarea>
          <div class="fb-trans">${trs.map((t) => `<button type="button" class="${t.kind === "demote" ? "btn demote" : "primary"}" data-to="${h(t.to)}" data-req="${t.comment_required ? 1 : ""}"
            title="${h(t.comment_required ? T("commentReq") : "")}">${t.to === "withdrawn" && r.mine && !S.meta.admin ? h(T("withdraw")) : (t.kind === "demote" ? "↩ " : "→ ") + h(T("st_" + t.to))}${t.comment_required ? " *" : ""}</button>`).join("")}</div>` : ""}
        ${(r.mine || S.meta.admin) ? `<label>${h(T("addComment"))}</label><textarea class="small" id="f-com"></textarea>
          <div class="fb-actions" style="margin-top:6px"><button type="button" class="btn" id="f-com-go">${h(T("comment"))}</button></div>` : ""}
        <p class="msg" id="fb-msg"></p>
        <label>${h(T("history"))}</label><ul class="fb-hist">${(r.history || []).slice().reverse().map(histLine).join("")}</ul>`;
      const $ = (s) => sheetEl.querySelector(s);
      const vb = sheetEl.querySelector("[data-vote]");
      if (vb) vb.onclick = () => doVote(r.id).catch((x) => msg(x.message));
      const after = async (out) => { S.cur = out; await load(); render(); msg(T("saved"), true); };
      if ($("#f-edit")) $("#f-edit").onclick = () => { S.editing = true; render(); };
      if ($("#f-vis")) $("#f-vis").onclick = async () => {
        try { await after((await api("POST", `/feedback/${r.id}`, { visibility: r.visibility === "public" ? "private" : "public", version: r.version })).request); } catch (x) { msg(x.message); }
      };
      sheetEl.querySelectorAll("[data-to]").forEach((b) => {
        b.onclick = async () => {
          const comment = $("#f-tc").value.trim();
          if (b.dataset.req && !comment) { msg(T("commentReq")); $("#f-tc").focus(); return; }
          try { await after((await api("POST", `/feedback/${r.id}/transition`, { to: b.dataset.to, comment, version: r.version })).request); } catch (x) { msg(x.message); }
        };
      });
      if ($("#f-com-go")) $("#f-com-go").onclick = async () => {
        try { await after((await api("POST", `/feedback/${r.id}/comment`, { comment: $("#f-com").value })).request); } catch (x) { msg(x.message); }
      };
    }
    function render() { renderList(); renderSheet(); }
    async function refresh(change, keepFocus) {
      Object.assign(S.q, change || {});
      try {
        await load();
        render();
        if (keepFocus) { const i = listEl.querySelector("#fb-text"); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
      } catch (x) { fail(x); }
    }
    const start = async () => {
      await load();
      const m = /[#&]req=(req_[0-9a-f]{12})/.exec(location.hash || "");
      if (m) await select(m[1]); else render();
    };
    start().catch((x) => { listEl.textContent = x.message; });
    return { refresh, select, render };
  }
  window.EtapXFeedback = { mount, T };
})();
