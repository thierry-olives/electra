"use strict";
/* Electra — visual frontend over electra_backend's own JSON API.
 * Same origin as the API (served by api.py), so plain fetch() with no
 * CORS setup. Every action here is exactly one call to a tool from
 * electra_backend/catalog.py -- this page has no logic of its own for
 * "what is a valid change"; qet_parser + the DRC engine decide that,
 * this is just a client of the real pipeline (the same one an eventual
 * LLM tool-calling agent will call).
 */

const state = {
  projectId: null,
  diagramId: null,
  devices: [],          // last loaded find_device() result for the current diagram
  unconnected: new Set(),   // "deviceId:terminalId" strings, project-wide
  conductors: [],        // conductors touching the current diagram
  selectedDeviceId: null,  // primary (last clicked) device
  selection: new Set(),    // every selected device id (multi-selection)
  mode: "select",        // "select" | "connect"
  connectPick: null,     // {deviceId, terminalId} | null
  lastAction: null,      // {toolName, params} for the override-and-resubmit path
  terminalPos: {},       // "deviceId:terminalId" -> {x, y} in folio (scene) coords
  layout: null,          // get_folio_layout() for the current diagram
  layoutById: {},        // device id -> layout device
  layoutConductors: {},  // conductor id -> layout conductor
  drag: null,            // active drag {deviceId, dx, dy, x0, y0, moved}
  selectedConductorId: null, // conductor selected on the canvas (for deletion)
};

// ---- tiny fetch helpers ---------------------------------------------------

async function getJSON(path) {
  const res = await fetch(path);
  return res.json();
}

async function postJSON(path, body) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  return res.json();
}

async function callTool(toolName, params, opts) {
  opts = opts || {};
  const result = await postJSON(`/projects/${state.projectId}/tools/${toolName}`, {
    params: params || {},
    override_justification: opts.override_justification,
  });
  state.lastAction = { toolName, params: params || {} };
  return result;
}

// ---- status bar / pending-approval banner ---------------------------------

function setStatus(message, kind) {
  const bar = document.getElementById("status-bar");
  bar.textContent = message;
  bar.className = kind || "";
  delete bar.dataset.i18n;  // a real message now: don't reset it on language change
}

function clearPendingBanner() {
  const el = document.getElementById("pending-area");
  if (el) el.remove();
}

function showPendingBanner(result) {
  clearPendingBanner();
  // the action that produced THIS banner: later read calls overwrite state.lastAction
  const heldAction = result.command_id && state.lastAction ? state.lastAction : null;
  const wrap = document.createElement("div");
  wrap.id = "pending-area";
  wrap.className = "pending-banner";

  const title = document.createElement("div");
  title.innerHTML = `<strong>${esc(t("pending.title"))}</strong>`;
  wrap.appendChild(title);

  for (const f of result.errors || []) wrap.appendChild(findingEl(f, "error"));
  for (const f of result.warnings || []) wrap.appendChild(findingEl(f, "warning"));

  const confirmBtn = document.createElement("button");
  confirmBtn.className = "primary";
  confirmBtn.textContent = t("pending.confirm");
  confirmBtn.style.marginTop = "8px";
  confirmBtn.onclick = async () => {
    const commitResult = await postJSON(`/projects/${state.projectId}/tools/commit_change`, {
      params: { command_id: result.command_id },
    });
    if (commitResult.ok) {
      setStatus(t("pending.confirmed"), "ok");
      clearPendingBanner();
      await afterFolioChange();  // folio list may have changed (delete/clear)
    } else {
      setStatus(errorText(commitResult), "error");
    }
  };
  wrap.appendChild(confirmBtn);

  if ((result.errors || []).length > 0 && heldAction) {
    const textarea = document.createElement("textarea");
    textarea.placeholder = t("pending.just.ph");
    textarea.rows = 2;
    wrap.appendChild(textarea);

    const overrideBtn = document.createElement("button");
    overrideBtn.className = "danger";
    overrideBtn.textContent = t("pending.override");
    overrideBtn.onclick = async () => {
      const { toolName, params } = heldAction;
      const overrideResult = await callTool(toolName, params, {
        override_justification: textarea.value || t("pending.nojust"),
      });
      if (overrideResult.ok && overrideResult.status === "committed") {
        setStatus(t("pending.overridden"), "warn");
        clearPendingBanner();
        await refreshDiagram();
      } else if (overrideResult.ok) {
        showPendingBanner(overrideResult);
      } else {
        setStatus(errorText(overrideResult), "error");
      }
    };
    wrap.appendChild(overrideBtn);
  }

  document.getElementById("canvas-wrap").insertBefore(
    wrap,
    document.getElementById("canvas")
  );
}

function findingEl(f, severity) {
  const div = document.createElement("div");
  div.className = `finding ${severity}`;
  div.innerHTML = `<span class="rule">${esc(f.rule_id || f.code)}</span>${esc(f.message)}`;
  return div;
}

function errorText(result) {
  const e = (result.errors && result.errors[0]) || {};
  return `${e.code || t("err.generic")}: ${e.message || t("err.refused")}`;
}

async function handleToolResult(result, successMessage) {
  if (!result.ok) {
    setStatus(errorText(result), "error");
    return false;
  }
  if (result.status === "pending_approval") {
    showPendingBanner(result);
    setStatus(t("status.waiting"), "warn");
    return false;
  }
  clearPendingBanner();
  setStatus(successMessage || t("status.done"), "ok");
  return true;
}

// ---- projects: list / import / switch --------------------------------------

async function refreshProjectList(selectId) {
  const { projects } = await getJSON("/projects");
  const select = document.getElementById("project-select");
  select.innerHTML = "";
  for (const p of projects) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.title || p.id;
    select.appendChild(opt);
  }
  if (projects.length === 0) {
    await loadExplorer();
    return;
  }
  const target = selectId && projects.some((p) => p.id === selectId) ? selectId : projects[0].id;
  select.value = target;
  await openProject(target);
}

async function importFile(file) {
  const text = await file.text();
  const result = await postJSON("/projects", { qet_xml: text, title: file.name.replace(/\.qet$/i, "") });
  if (!result.project_id) {
    setStatus(t("import.fail"), "error");
    return;
  }
  setStatus(t("import.ok", { name: file.name }), "ok");
  await refreshProjectList(result.project_id);
  // EtapX Manage (and any other module) follows the new project
  document.dispatchEvent(new CustomEvent("electra:project-created", { detail: { id: result.project_id, how: "import" } }));
  return result.project_id;
}

async function openProject(projectId, diagramId) {
  state.projectId = projectId;
  state.selectedDeviceId = null; state.selection.clear();
  state.connectPick = null;
  resetCanvasPicks();
  clearPendingBanner();

  document.getElementById("btn-export").href = `/projects/${projectId}/export`;

  const result = await getJSON(`/projects/${projectId}`);
  // organisations: read only (rights of the account, or a project shared with a role below « editor »):
  // the editing tools are hidden (the server refuses the changes anyway)
  document.documentElement.classList.toggle("etapx-ro-design", result.access === "read");
  const diagrams = (result.data && result.data.diagrams) || [];
  explorer.folios[projectId] = diagrams;
  explorer.expanded.add(projectId);
  state.diagramId = diagramId && diagrams.some((d) => d.id === diagramId) ? diagramId : diagrams.length ? diagrams[0].id : null;
  await loadExplorer();
  await refreshDiagram();
}

// wire / annotation / wire-branch picks belong to one folio of one project
// (wire ids such as "1-2" repeat across projects): drop them on any switch
function resetCanvasPicks() {
  state.selectedConductorId = null;
  state.selectedAnnotation = null;
  state.wirePick = null;
  state.nudge = null;  // a pending arrow move still fires, for its own project
}

// ---- project & folio explorer -----------------------------------------------
// Tree: projects -> folios, plus a recycle bin. Every folio action is ONE
// pipeline tool call (create/duplicate/move/clear/delete_diagram,
// update_folio): major ones (clear, delete) come back pending_approval and
// show the usual confirmation banner; all are undoable from the History.
// Deleting a project moves it to the recycle bin (restorable); only an
// explicit "delete permanently" from the bin purges it.

const explorer = { projects: [], archived: [], groups: [], expanded: new Set(), folios: {}, binOpen: false, folded: new Set() };
try { (JSON.parse(localStorage.getItem("electra.explorer.folded") || "[]") || []).forEach((id) => typeof id === "string" && explorer.folded.add(id)); } catch (e) { /* default: unfolded */ }

function renderFolioTabs() { renderExplorer(); }  // legacy name, kept for callers

function actionBtn(label, title, fn, cls) {
  const b = document.createElement("button");
  b.className = "ex-btn" + (cls ? " " + cls : "");
  b.textContent = label;
  b.title = title;
  b.onclick = (e) => { e.stopPropagation(); fn(); };
  return b;
}

async function loadExplorer() {
  // include_manage: the non-schematic projects too, shown only as groups of the tree (no folio)
  let all = (await getJSON("/projects?include_archived=1&include_manage=1")).projects || [];
  const groups = all.filter((p) => p.type === "manage" && !p.archived_at);
  all = all.filter((p) => p.type !== "manage");
  explorer.projects = all.filter((p) => !p.archived_at);
  explorer.archived = all.filter((p) => p.archived_at);
  explorer.groups = groups;
  if (state.projectId) explorer.expanded.add(state.projectId);
  await Promise.all([...explorer.expanded].map(loadFolios));
  renderExplorer();
}

async function loadFolios(projectId) {
  const r = await getJSON(`/projects/${projectId}`);
  explorer.folios[projectId] = (r.data && r.data.diagrams) || [];
}

function renderExplorer() {
  const wrap = document.getElementById("folio-tabs");
  if (!wrap) return;
  wrap.innerHTML = "";
  wrap.className = "explorer";
  if (!explorer.projects.length) {
    wrap.innerHTML = `<p class="hint">${esc(t("ex.noproject"))}</p>`;
  }
  const tree = explorerTree(explorer.projects, explorer.groups);
  revealCurrentInTree(tree);
  let hideBelow = Infinity;  // depth under which the rows belong to a folded node
  for (const { p, depth, group, hasKids } of tree) {
    if (depth > hideBelow) continue;
    hideBelow = Infinity;
    const kidsShown = hasKids && !explorer.folded.has(p.id);
    if (hasKids && !kidsShown) hideBelow = depth;
    if (group) {  // a non-schematic project holding schematic sub-projects: shown, no folio, not opened here
      const gr = document.createElement("div");
      gr.className = "ex-row ex-project ex-group" + (depth ? " ex-sub" : "");
      gr.style.setProperty("--ex-depth", depth);
      gr.title = t("ex.groupTip");
      const tw = document.createElement("span");
      tw.className = "ex-twisty";
      tw.textContent = kidsShown ? "▾" : "▸";
      tw.title = t(kidsShown ? "ex.fold" : "ex.unfold");
      tw.onclick = (e) => { e.stopPropagation(); setFolded(p.id, kidsShown); renderExplorer(); };
      const ic = document.createElement("span");
      ic.className = "ex-group-ico";
      ic.textContent = "▣";
      const gn = document.createElement("span");
      gn.className = "ex-name";
      gn.textContent = p.title || p.id;
      gr.append(tw, ic, gn);
      gr.onclick = () => { setFolded(p.id, kidsShown); renderExplorer(); };
      gr.appendChild(rowMenu([
        ["＋", t("ex.newSubProject"), () => createSubProject(p)],
        ["🗑", t("ex.archiveProject"), () => archiveProject(p), "danger"],
      ]));
      wrap.appendChild(gr);
      continue;
    }
    const open = explorer.expanded.has(p.id);
    const shown = open || kidsShown;  // a schematic project folds its folios and its sub-projects together
    const row = document.createElement("div");
    row.className = "ex-row ex-project" + (p.id === state.projectId ? " current" : "") + (depth ? " ex-sub" : "");
    row.style.setProperty("--ex-depth", depth);
    const tw = document.createElement("span");
    tw.className = "ex-twisty";
    tw.textContent = shown ? "▾" : "▸";
    tw.title = t(shown ? "ex.fold" : "ex.unfold");
    tw.onclick = async (e) => {
      e.stopPropagation();
      if (shown) { explorer.expanded.delete(p.id); if (hasKids) setFolded(p.id, true); }
      else { explorer.expanded.add(p.id); setFolded(p.id, false); await loadFolios(p.id); }
      renderExplorer();
    };
    const name = document.createElement("span");
    name.className = "ex-name";
    name.textContent = p.title || p.id;
    row.append(tw, name);
    if (p.shared) {  // a project of another organisation, shared with me: its organisation, no project menu
      const chip = document.createElement("span");
      chip.className = "ex-shchip";
      chip.textContent = p.shared.org.code;
      chip.title = t("mg.sh.tip", { org: `${p.shared.org.name} (${p.shared.org.code})`, role: t("mg.sh.r." + p.shared.role), by: "" });
      row.classList.add("ex-shared");
      row.appendChild(chip);
    } else row.appendChild(rowMenu([
      ["⚙", "Propriétés du projet (variables, nettoyage)", () => openProjectProperties(p)],
      ["✎", t("ex.renameProject"), () => renameProject(p)],
      ["＋", t("ex.newSubProject"), () => createSubProject(p)],
      ["🗑", t("ex.archiveProject"), () => archiveProject(p), "danger"],
    ]));
    row.onclick = () => openProjectFromExplorer(p.id);
    wrap.appendChild(row);

    if (!open) continue;
    const folios = explorer.folios[p.id] || [];
    const isCurrent = p.id === state.projectId;
    folios.forEach((d, i) => {
      const fr = document.createElement("div");
      fr.className = "ex-row ex-folio" + (isCurrent && d.id === state.diagramId ? " current" : "");
      fr.style.setProperty("--ex-depth", depth);
      const fname = document.createElement("span");
      fname.className = "ex-name";
      fname.textContent = `${i + 1}. ${d.title || t("ex.untitled")}`;
      fr.appendChild(fname);
      const cnt = isCurrent && state.drcProject === p.id && state.drcCounts && state.drcCounts[d.id];
      if (cnt && (cnt.error || cnt.warning || cnt.info)) {
        const n = cnt.error + cnt.warning + cnt.info;
        const bd = document.createElement("span");
        bd.className = "ex-badge " + (cnt.error ? "sev-error" : cnt.warning ? "sev-warning" : "sev-info");
        bd.textContent = n;
        bd.title = `${cnt.error} erreur(s), ${cnt.warning} avertissement(s), ${cnt.info} info(s) — cliquer pour localiser`;
        bd.onclick = (e) => {
          e.stopPropagation();
          const i = state.drcTargets.findIndex((x) => x.diagram_id === d.id);
          if (i >= 0) locateTarget(i);
        };
        fr.appendChild(bd);
      }
      if (isCurrent) {
        fr.appendChild(rowMenu([
          ["✎", frText("menu"), () => startFolioRename(fname, d)],
          ["▦", t("ex.titleblock"), () => openTitleblockEditor(d.id)],
          ["↑", t("ex.up"), () => folioTool("move_diagram", { diagram_id: d.id, position: Math.max(0, i - 1) }, t("ex.moved")), i === 0 ? "disabled" : ""],
          ["↓", t("ex.down"), () => folioTool("move_diagram", { diagram_id: d.id, position: i + 1 }, t("ex.moved")), i === folios.length - 1 ? "disabled" : ""],
          ["⧉", t("ex.dup"), () => folioTool("duplicate_diagram", { diagram_id: d.id }, t("ex.duplicated"))],
          ["⌫", t("ex.clear"), () => clearFolio(d), "danger"],
          ["🗑", t("ex.delete"), () => deleteFolio(d), "danger"],
        ]));
      }
      fname.dataset.folioId = d.id;
      fname.title = isCurrent ? frText("hint") : "";
      fr.onclick = async (e) => {
        if (fr.classList.contains("renaming")) return;
        // double-click on a folio of the open project = rename in place (the
        // first click re-renders the tree, so the pair is detected by hand)
        const now = Date.now(), last = explorer.lastFolioClick;
        explorer.lastFolioClick = { id: d.id, t: now };
        if (isCurrent && last && last.id === d.id && now - last.t < 450) {
          const cur = document.querySelector(`.ex-folio .ex-name[data-folio-id="${CSS.escape(d.id)}"]`);
          if (cur) { explorer.lastFolioClick = null; startFolioRename(cur, d); return; }
        }
        if (isCurrent && d.id === state.diagramId) return;  // already open: keep the zoom
        if (!isCurrent) await openProjectFromExplorer(p.id, d.id);
        else { state.diagramId = d.id; state.view = null; resetCanvasPicks(); renderExplorer(); await refreshDiagram(); }
      };
      wrap.appendChild(fr);
    });
    if (isCurrent) {
      const add = document.createElement("div");
      add.className = "ex-row ex-folio ex-add";
      add.style.setProperty("--ex-depth", depth);
      add.textContent = t("ex.newFolio");
      add.onclick = () => {
        const title = prompt(t("ex.newFolio.prompt"), t("ex.newFolio.default", { n: folios.length + 1 }));
        if (title !== null) folioTool("create_diagram", { title }, t("ex.added"), true);
      };
      wrap.appendChild(add);
    }
  }

  const addProj = document.createElement("div");
  addProj.className = "ex-row ex-add ex-add-project";
  addProj.textContent = "+ " + t("tb.newproject");
  addProj.title = t("tb.newproject.tip");
  addProj.onclick = () => openNewProjectWizard();
  wrap.appendChild(addProj);

  // recycle bin
  const bin = document.createElement("div");
  bin.className = "ex-row ex-bin";
  const binName = document.createElement("span");
  binName.className = "ex-name";
  binName.textContent = `${explorer.binOpen ? "▾" : "▸"} ${t("ex.bin", { n: explorer.archived.length })}`;
  bin.appendChild(binName);
  if (explorer.archived.length) {
    const ba = document.createElement("span");
    ba.className = "ex-actions always";
    ba.append(actionBtn("🗑", t("ex.emptyBin"), emptyRecycleBin, "danger"));
    bin.appendChild(ba);
  }
  bin.onclick = () => { explorer.binOpen = !explorer.binOpen; renderExplorer(); };
  wrap.appendChild(bin);
  if (explorer.binOpen) {
    for (const p of explorer.archived) {
      const r = document.createElement("div");
      r.className = "ex-row ex-folio ex-archived";
      const n = document.createElement("span");
      n.className = "ex-name";
      n.textContent = p.title || p.id;
      const a = document.createElement("span");
      a.className = "ex-actions always";
      a.append(
        actionBtn("↺", t("ex.restore"), () => restoreProject(p)),
        actionBtn("✕", t("ex.purge"), () => purgeProject(p), "danger")
      );
      r.append(n, a);
      wrap.appendChild(r);
    }
  }
}

// one "⋯" button per row opening a small menu: the rest of the row stays
// a plain "open" target, whatever the sidebar width
function rowMenu(items) {
  const wrapEl = document.createElement("span");
  wrapEl.className = "ex-menu-wrap";
  const more = document.createElement("button");
  more.className = "ex-btn ex-more";
  more.textContent = "⋯";
  more.title = "Actions";
  const menu = document.createElement("div");
  menu.className = "ex-menu";
  menu.hidden = true;
  for (const [icon, label, fn, cls] of items) {
    const b = document.createElement("button");
    b.className = "ex-menu-item" + (cls ? " " + cls : "");
    b.title = label;
    b.innerHTML = `<span class="ex-menu-icon">${icon}</span>${esc(label.replace(/ \(.*\)$/, ""))}`;
    b.disabled = cls === "disabled";
    b.onclick = (e) => { e.stopPropagation(); menu.hidden = true; fn(); };
    menu.appendChild(b);
  }
  more.onclick = (e) => {
    e.stopPropagation();
    const wasHidden = menu.hidden;
    document.querySelectorAll(".ex-menu").forEach((m) => { m.hidden = true; });
    menu.hidden = !wasHidden;
  };
  wrapEl.append(more, menu);
  return wrapEl;
}
document.addEventListener("click", () => document.querySelectorAll(".ex-menu").forEach((m) => { m.hidden = true; }));

async function openProjectFromExplorer(projectId, diagramId) {
  explorer.expanded.add(projectId);
  const select = document.getElementById("project-select");
  if (select) select.value = projectId;
  await openProject(projectId, diagramId);
}

// one folio tool call, then refresh the tree (+ follow the renumbered ids)
async function folioTool(tool, params, message, selectNew) {
  const r = await callTool(tool, params);
  const ok = await handleToolResult(r, message);
  if (ok) {
    if (selectNew && r.data && r.data.id) state.diagramId = r.data.id;
    const ren = r.data && r.data.renumbered;
    if (ren && ren[state.diagramId]) state.diagramId = ren[state.diagramId];
  }
  await afterFolioChange();
  return ok;
}

async function afterFolioChange() {
  await loadFolios(state.projectId);
  const folios = explorer.folios[state.projectId] || [];
  if (!folios.some((d) => d.id === state.diagramId)) state.diagramId = folios.length ? folios[0].id : null;
  renderExplorer();
  await refreshDiagram();
}

async function clearFolio(d) {
  if (!confirm(t("ex.confirmClear", { title: d.title }))) return;
  await folioTool("clear_diagram", { diagram_id: d.id }, t("ex.cleared"));
}

async function deleteFolio(d) {
  if (!confirm(t("ex.confirmDelete", { title: d.title }))) return;
  await folioTool("delete_diagram", { diagram_id: d.id }, t("ex.deleted"));
}

// Projects and sub-projects (the tree is set in EtapX Manage: meta.parent_id / meta.order). Only the
// EtapX Schematic projects are listed; one whose parent is not listed (a management project, archived...)
// stays at the top level. Siblings: manual order first, then the server order (newest first).
function explorerTree(projects, groups) {
  // non-schematic projects (groups) are kept only when a schematic project lies somewhere below them
  const byId = new Map([...(groups || []), ...projects].map((p) => [p.id, p]));
  const keep = new Set(projects.map((p) => p.id));
  const isGroup = new Set((groups || []).map((g) => g.id));
  for (const p of projects) {
    let cur = p, guard = 0;
    while (cur.parent_id && cur.parent_id !== cur.id && byId.has(cur.parent_id) && guard++ < 50) {
      cur = byId.get(cur.parent_id);
      if (isGroup.has(cur.id)) keep.add(cur.id);
    }
  }
  const nodes = [...(groups || []).filter((g) => keep.has(g.id)), ...projects];
  const ids = new Set(nodes.map((p) => p.id));
  const kids = new Map();
  nodes.forEach((p, i) => {
    const parent = p.parent_id && p.parent_id !== p.id && ids.has(p.parent_id) ? p.parent_id : "";
    if (!kids.has(parent)) kids.set(parent, []);
    kids.get(parent).push({ p, i });
  });
  const rank = (x) => (typeof x.p.order === "number" ? x.p.order : Infinity);
  for (const list of kids.values()) list.sort((a, b) => rank(a) - rank(b) || a.i - b.i);
  const out = [], seen = new Set();
  const walk = (parent, depth) => {
    for (const { p } of kids.get(parent) || []) {
      if (seen.has(p.id)) continue;  // defensive: no loop even with inconsistent data
      seen.add(p.id);
      out.push({ p, depth: Math.min(depth, 8), group: isGroup.has(p.id), hasKids: (kids.get(p.id) || []).length > 0 });
      walk(p.id, depth + 1);
    }
  };
  walk("", 0);
  nodes.forEach((p) => { if (!seen.has(p.id)) out.push({ p, depth: 0, group: isGroup.has(p.id), hasKids: false }); });
  return out;
}

// folded nodes of the tree (any project type), remembered in this browser; everything is unfolded by default
function setFolded(id, folded) {
  if (folded) explorer.folded.add(id); else explorer.folded.delete(id);
  try { localStorage.setItem("electra.explorer.folded", JSON.stringify([...explorer.folded])); } catch (e) { /* session only */ }
}
// the open project stays visible: unfold its ancestors
function revealCurrentInTree(tree) {
  // once per opened project (the user may then fold its parents again)
  if (!state.projectId || explorer.revealedFor === state.projectId) return;
  explorer.revealedFor = state.projectId;
  const parentOf = new Map(tree.map((n) => [n.p.id, n.p.parent_id]));
  let cur = parentOf.get(state.projectId), guard = 0;
  while (cur && parentOf.has(cur) && guard++ < 50) {
    if (explorer.folded.has(cur)) setFolded(cur, false);
    cur = parentOf.get(cur);
  }
}

async function createSubProject(parent) {
  const title = prompt(t("ex.newSubPrompt", { title: parent.title || parent.id }), "");
  if (!title || !title.trim()) return;
  const r = await postJSON("/manage/projects", { title: title.trim(), type: "design", parent_id: parent.id });
  if (!r.ok) { setStatus(errorText(r), "error"); return; }
  setStatus(t("ex.subCreated", { title: title.trim() }), "ok");
  setFolded(parent.id, false);
  const pid = r.project && (r.project.id || r.project.project_id);
  await refreshProjectList(pid || state.projectId);
  if (pid && typeof openProjectFromExplorer === "function") await openProjectFromExplorer(pid);
  else await loadExplorer();
}

async function renameProject(p) {
  const title = prompt(t("project.renamePrompt"), p.title || "");
  if (!title) return;
  const r = await postJSON(`/projects/${p.id}/rename`, { title });
  setStatus(r.ok ? t("project.renamed") : errorText(r), r.ok ? "ok" : "error");
  await loadExplorer();
  await refreshProjectSelect();
}

// the sub-projects of a project at every level, any type (same rule as EtapX Manage)
async function subProjectsOf(pid) {
  const all = (await getJSON("/projects?include_archived=1&include_manage=1")).projects || [];
  const kids = new Map();
  for (const x of all) if (x.parent_id && x.parent_id !== x.id) { if (!kids.has(x.parent_id)) kids.set(x.parent_id, []); kids.get(x.parent_id).push(x); }
  const out = [], seen = new Set([pid]), stack = [pid];
  while (stack.length) for (const c of kids.get(stack.pop()) || []) if (!seen.has(c.id)) { seen.add(c.id); out.push(c); stack.push(c.id); }
  return out;
}

// delete a project and its sub-projects after ONE confirmation that gives their number:
// to the recycle bin (restorable) or, from the bin, for good. Deepest first, the project last.
async function deleteProjectTree(p, purge) {
  const subs = (await subProjectsOf(p.id)).filter((x) => purge || !x.archived_at);
  const ask = subs.length
    ? t(purge ? "ex.purge.subs.ask" : "ex.del.subs.ask", { title: p.title, n: subs.length })
    : t(purge ? "project.confirmPurge" : "project.confirmArchive", { title: p.title });
  if (!confirm(ask)) return null;
  const ids = subs.reverse().map((x) => x.id).concat([p.id]);
  for (const id of ids) {
    const r = await (await fetch(`/projects/${encodeURIComponent(id)}${purge ? "?permanent=1" : ""}`, { method: "DELETE" })).json();
    if (!r.ok) return { error: r, ids };
    explorer.expanded.delete(id);
  }
  return { ids };
}

async function archiveProject(p) {
  const res = await deleteProjectTree(p, false);
  if (!res) return;
  if (res.error) { setStatus(errorText(res.error), "error"); await loadExplorer(); await refreshProjectSelect(); return; }
  setStatus(res.ids.length > 1 ? t("ex.del.subs.done", { title: p.title, n: res.ids.length - 1 }) : t("project.archived", { title: p.title }), "ok");
  if (res.ids.includes(state.projectId)) {
    state.projectId = null;
    state.diagramId = null;
    await refreshProjectList();
    if (!state.projectId) await refreshDiagram();
  }
  await loadExplorer();
  await refreshProjectSelect();
}

async function restoreProject(p) {
  // the sub-projects in the bin come back with it (same rule as EtapX Manage)
  const subs = (await subProjectsOf(p.id)).filter((x) => x.archived_at);
  const r = await postJSON(`/projects/${p.id}/restore`, {});
  if (r.ok) for (const x of subs) await postJSON(`/projects/${encodeURIComponent(x.id)}/restore`, {});
  setStatus(r.ok ? t("project.restored", { title: p.title }) : errorText(r), r.ok ? "ok" : "error");
  await loadExplorer();
  await refreshProjectSelect();
}

async function purgeProject(p) {
  const res = await deleteProjectTree(p, true);
  if (!res) return;
  setStatus(res.error ? errorText(res.error) : t("project.purged"), res.error ? "error" : "ok");
  await loadExplorer();
}

// "Empty the recycle bin": one permanent delete per archived project (each
// is the same explicit purge as the per-project ✕), after ONE confirmation
async function emptyRecycleBin() {
  const items = explorer.archived.slice();
  if (!items.length) return;
  if (!confirm(t("ex.emptyBin.confirm", { n: items.length }))) return;
  let done = 0, failed = null;
  for (const p of items) {
    const r = await (await fetch(`/projects/${p.id}?permanent=1`, { method: "DELETE" })).json();
    if (r.ok) done++; else failed = r;
  }
  setStatus(failed ? errorText(failed) : t("ex.emptyBin.done", { n: done }), failed ? "error" : "ok");
  await loadExplorer();
}

async function refreshProjectSelect() {
  const { projects } = await getJSON("/projects");
  const select = document.getElementById("project-select");
  if (!select) return;
  select.innerHTML = "";
  for (const p of projects) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = p.title || p.id;
    select.appendChild(opt);
  }
  if (state.projectId) select.value = state.projectId;
}

// ---- title block (cartouche) editor ----------------------------------------
// QET gives every folio a title block; there is nothing to "place". Its
// fields are the folio's title block fields (update_folio), plus custom
// fields. Opened from the explorer (▦) or by double-clicking the title block.
// field keys; labels come from i18n.js ("tbf.<key>")
const TB_FIELDS = ["title", "author", "date", "indexrev", "plant", "locmach", "folio", "filename", "version"];

async function openTitleblockEditor(diagramId) {
  if (!state.projectId || !diagramId) return;
  const r = await callTool("get_folio", { diagram_id: diagramId });
  if (!r.ok) { setStatus(errorText(r), "error"); return; }
  const f = r.data;
  state.selectedDeviceId = null; state.selection.clear();
  state.selectedConductorId = null;
  const panel = document.getElementById("panel-inspector");
  const val = (k) => (k === "title" ? f.title : (f.fields || {})[k]) || "";
  panel.innerHTML = `<div class="inspector-field"><label>${esc(t("tbe.label", { label: f.folio_label }))}</label>
    <div class="hint" style="padding:0">${esc(t("tbe.hint"))}</div></div>` +
    TB_FIELDS.map((k) => `<div class="inspector-field"><label>${esc(t("tbf." + k))}</label><input type="text" data-tb="${k}" value="${esc(val(k))}"></div>`).join("") +
    `<div class="inspector-field"><label>${esc(t("tbe.custom"))}</label>
      <textarea id="tb-custom" rows="3">${esc(Object.entries(f.custom_fields || {}).map(([k, v]) => `${k}=${v}`).join("\n"))}</textarea></div>` +
    `<div class="inspector-field"><label>Bordure (lignes et colonnes)</label><div class="pos-grid">
      <span>Colonnes</span><input type="number" min="1" data-bd="cols" value="${f.border.cols}">
      <span>Largeur col.</span><input type="number" min="10" step="10" data-bd="colsize" value="${f.border.colsize}">
      <span>Lignes</span><input type="number" min="1" data-bd="rows" value="${f.border.rows}">
      <span>Hauteur ligne</span><input type="number" min="10" step="10" data-bd="rowsize" value="${f.border.rowsize}">
    </div></div>`;
  const btn = document.createElement("button");
  btn.className = "primary";
  btn.textContent = t("tbe.save");
  btn.onclick = async () => {
    const fields = {};
    panel.querySelectorAll("[data-tb]").forEach((i) => { if (i.value !== val(i.dataset.tb)) fields[i.dataset.tb] = i.value; });
    panel.querySelectorAll("[data-bd]").forEach((i) => { if (Number(i.value) !== Number(f.border[i.dataset.bd])) fields[i.dataset.bd] = i.value; });
    const custom = {};
    const before = f.custom_fields || {};
    const lines = document.getElementById("tb-custom").value.split("\n").map((l) => l.trim()).filter(Boolean);
    for (const l of lines) {
      const at = l.indexOf("=");
      if (at > 0) custom[l.slice(0, at).trim()] = l.slice(at + 1).trim();
    }
    for (const k of Object.keys(before)) if (!(k in custom)) custom[k] = null;
    for (const k of Object.keys(custom)) if (before[k] === custom[k]) delete custom[k];
    const params = { diagram_id: diagramId };
    if (Object.keys(fields).length) params.fields = fields;
    if (Object.keys(custom).length) params.custom_fields = custom;
    if (!params.fields && !params.custom_fields) { setStatus(t("tbe.nochange"), ""); return; }
    const res = await callTool("update_folio", params);
    if (await handleToolResult(res, t("tbe.saved"))) await afterFolioChange();
  };
  panel.appendChild(btn);
  switchPanel("inspector");
}

// ---- loading + rendering the current diagram -------------------------------

async function refreshDiagram() {
  updateSvgLink();
  updateNavButtons();
  if (!state.projectId || !state.diagramId) {
    document.getElementById("canvas").innerHTML = "";
    document.getElementById("device-list").innerHTML = "";
    return;
  }

  const [devicesResult, unconnectedResult, conductorsResult, layoutResult] = await Promise.all([
    callTool("find_device", { diagram_id: state.diagramId }),
    callTool("find_unconnected_terminals", {}),
    callTool("find_connections", {}),
    postJSON(`/projects/${state.projectId}/tools/get_folio_layout`, { params: { diagram_id: state.diagramId } }),
  ]);

  state.layout = layoutResult.ok ? layoutResult.data : null;
  state.layoutById = {};
  state.layoutConductors = {};
  if (state.layout) {
    for (const d of state.layout.devices) state.layoutById[d.id] = d;
    for (const c of state.layout.conductors) state.layoutConductors[c.id] = c;
  }

  state.devices = devicesResult.data || [];
  const deviceIds = new Set(state.devices.map((d) => d.id));

  state.unconnected = new Set(
    (unconnectedResult.data || []).map((t) => `${t.device_id}:${t.id}`)
  );

  state.conductors = (conductorsResult.data || []).filter(
    (c) => deviceIds.has(c.device1_id) && deviceIds.has(c.device2_id)
  );
  if (state.selectedConductorId && !state.conductors.some((c) => c.id === state.selectedConductorId)) state.selectedConductorId = null;

  renderDeviceList();
  renderCanvas();
  if (state.selectedAnnotation) {
    renderAnnotationInspector(state.selectedAnnotation);
    return;
  }
  if (state.selectedConductorId && state.conductors.some((c) => c.id === state.selectedConductorId)) {
    renderConductorInspector(state.selectedConductorId);
    return;
  }
  state.selection = new Set([...state.selection].filter((id) => deviceIds.has(id)));
  if (state.selectedDeviceId && deviceIds.has(state.selectedDeviceId)) state.selection.add(state.selectedDeviceId);
  if (state.selection.size > 1) {
    renderSelectionPanel();
  } else if (state.selectedDeviceId && deviceIds.has(state.selectedDeviceId)) {
    renderInspector(state.selectedDeviceId);
  } else {
    state.selectedDeviceId = null; state.selection.clear();
    document.getElementById("panel-inspector").innerHTML =
      `<p class="hint">${esc(t("hint.select"))}</p>`;
  }
}

function renderDeviceList() {
  const wrap = document.getElementById("device-list");
  wrap.innerHTML = "";
  for (const dev of state.devices) {
    const row = document.createElement("div");
    row.className = "device-row" + (state.selection.has(dev.id) ? " selected" : "");
    row.innerHTML = `<span class="ref">${esc(dev.reference || t("noname"))}</span><span class="type">${esc(dev.type_guess)}</span>`;
    row.onclick = (e) => selectDevice(dev.id, e.shiftKey || e.ctrlKey || e.metaKey);
    wrap.appendChild(row);
  }
}

// ---- real QElectroTech symbol catalog ---------------------------------
// Loaded once from /symbols_catalog.json: a curated but REAL subset of the
// QElectroTech element library (github.com/qelectrotech/qelectrotech-elements,
// GPL-2.0-or-later code / see that repo's own ELEMENTS.LICENSE for the
// symbols) -- not hand-drawn approximations. See
// claude/agent5-frontend-design.md and symbols_catalog.json's build script
// (electra_backend side) for exactly which folders were included/excluded
// and why.
let SYMBOL_CATALOG = [];
const CATALOG_BY_ID = new Map();

async function loadSymbolCatalog() {
  try {
    const res = await fetch("/symbols_catalog.json");
    SYMBOL_CATALOG = await res.json();
  } catch (e) {
    SYMBOL_CATALOG = [];
  }
  CATALOG_BY_ID.clear();
  for (const e of SYMBOL_CATALOG) CATALOG_BY_ID.set(e.id, e);
}

// A device's qet_type is "embed://import/<catalog id>" when it was added
// from the real palette (see confirmAddDevice). Imported/legacy .qet files
// may carry other URIs entirely -- those simply won't match, and the
// device falls back to a plain labeled placeholder box rather than a
// fabricated pictogram.
function catalogEntryForDevice(dev) {
  const uri = dev.qet_type || "";
  const id = uri.startsWith("embed://import/") ? uri.slice("embed://import/".length) : uri;
  return CATALOG_BY_ID.get(id) || null;
}

// symbol display name in the UI language, taken from the QElectroTech
// element's own <names> (entry.names: fr/en/de/es/it); a symbol the library
// never translated into that language falls back to English, then French
function symbolName(entry) {
  if (!entry) return "";
  const n = entry.names || {};
  return n[PREFS.lang] || n.en || entry.name_en || n.fr || entry.name_fr || "";
}

// every name of the entry, lower-cased: search works whatever the UI language
function entryNamesLower(entry) {
  if (!entry._search) {
    entry._search = [entry.name_fr, entry.name_en, ...Object.values(entry.names || {})]
      .filter(Boolean).map((x) => x.toLowerCase());
  }
  return entry._search;
}

// A handful of default search terms used only to populate the palette's
// empty-query "starter" view -- not hardcoded symbol paths (the fragile
// mistake this replaces): each is resolved against the real, currently
// loaded catalog at render time, so it can never point at a symbol that
// doesn't actually exist.
const FAVORITE_QUERIES = [
  "disjoncteur", "contacteur", "relais thermique", "moteur triphasé",
  "lampe", "bouton poussoir", "contact simple", "contact simple (nf)",
];

function searchCatalog(query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) {
    const picked = [];
    const used = new Set();
    for (const fq of FAVORITE_QUERIES) {
      const hit = SYMBOL_CATALOG.find(
        (e) =>
          !used.has(e.id) &&
          ((e.name_fr && e.name_fr.toLowerCase().includes(fq)) || (e.name_en && e.name_en.toLowerCase().includes(fq)))
      );
      if (hit) {
        picked.push(hit);
        used.add(hit.id);
      }
    }
    return picked;
  }
  return SYMBOL_CATALOG.filter(
    (e) =>
      entryNamesLower(e).some((n) => n.includes(q)) ||
      (e.kind && e.kind.state && e.kind.state.toLowerCase().includes(q)) ||
      (e.kind && e.kind.type && e.kind.type.toLowerCase().includes(q))
  );
}

// ---- shared real-geometry renderer (canvas devices + palette icons) -------

function svgEl(ns, tag, attrs) {
  const el = document.createElementNS(ns, tag);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  return el;
}

// QET's <arc> is a Qt-style bounding-box arc (x,y,width,height,start,angle
// in degrees, 0deg at 3 o'clock, positive = counter-clockwise). Converted
// to an SVG elliptical-arc path. This is the one primitive kept as a
// best-effort approximation rather than an exact reproduction (Qt's own
// sweep-direction handling isn't fully documented); every other primitive
// (line/rect/ellipse/polygon/terminal -- the large majority of any given
// symbol) is drawn from the file's exact coordinates.
function arcPathD(p) {
  const cx = p.x + p.w / 2, cy = p.y + p.h / 2;
  const rx = p.w / 2 || 0.01, ry = p.h / 2 || 0.01;
  const toXY = (deg) => {
    const rad = (deg * Math.PI) / 180;
    return [cx + rx * Math.cos(rad), cy - ry * Math.sin(rad)];
  };
  const [sx, sy] = toXY(p.start);
  const [ex, ey] = toXY(p.start + p.angle);
  const large = Math.abs(p.angle) > 180 ? 1 : 0;
  const sweep = p.angle > 0 ? 0 : 1;
  return `M ${sx} ${sy} A ${rx} ${ry} 0 ${large} ${sweep} ${ex} ${ey}`;
}

// Fits entry's real local geometry into the pixel box (x0,y0,w,h), one
// uniform scale, centered -- no separate per-point transform needed for
// drawing (the <g> carries the transform, primitives keep their original
// authored coordinates). Returns mapLocal() so callers can place terminal
// dots (drawn separately, at a constant screen radius) at the exact same
// real coordinates the transform uses.
function buildSymbolGroup(ns, entry, x0, y0, w, h, padPx) {
  padPx = padPx == null ? 6 : padPx;
  const bbox = entry.bbox;
  const bw = Math.max(1e-6, bbox.x1 - bbox.x0);
  const bh = Math.max(1e-6, bbox.y1 - bbox.y0);
  const scale = Math.min((w - 2 * padPx) / bw, (h - 2 * padPx) / bh);
  const cx = (bbox.x0 + bbox.x1) / 2, cy = (bbox.y0 + bbox.y1) / 2;
  const ox = x0 + w / 2, oy = y0 + h / 2;

  const g = svgEl(ns, "g", {
    class: "device-symbol",
    transform: `translate(${ox},${oy}) scale(${scale}) translate(${-cx},${-cy})`,
  });
  for (const p of entry.primitives) {
    let el = null;
    if (p.t === "line") el = svgEl(ns, "line", { x1: p.x1, y1: p.y1, x2: p.x2, y2: p.y2 });
    else if (p.t === "rect") el = svgEl(ns, "rect", { x: p.x, y: p.y, width: p.w, height: p.h });
    else if (p.t === "ellipse") el = svgEl(ns, "ellipse", { cx: p.x + p.w / 2, cy: p.y + p.h / 2, rx: p.w / 2, ry: p.h / 2 });
    else if (p.t === "arc") el = svgEl(ns, "path", { d: arcPathD(p) });
    else if (p.t === "polygon") {
      const pts = p.pts.map((pt) => pt.join(",")).join(" ");
      el = svgEl(ns, p.closed ? "polygon" : "polyline", { points: pts });
    }
    if (el) {
      el.setAttribute("vector-effect", "non-scaling-stroke");
      g.appendChild(el);
    }
  }
  return { g, mapLocal: (px, py) => [ox + (px - cx) * scale, oy + (py - cy) * scale] };
}

// ---- symbol palette: live search over the real catalog ---------------------

function buildCatalogIconSvg(ns, entry) {
  const W = 64, H = 48;
  const svg = svgEl(ns, "svg", { viewBox: `0 0 ${W} ${H}`, class: "palette-icon-svg" });
  const { g, mapLocal } = buildSymbolGroup(ns, entry, 0, 0, W, H, 5);
  svg.appendChild(g);
  for (const t of entry.terminals) {
    const [tx, ty] = mapLocal(t.x, t.y);
    svg.appendChild(svgEl(ns, "circle", { cx: tx, cy: ty, r: 2.4, class: "palette-icon-dot" }));
  }
  return svg;
}

function renderSymbolPalette(query) {
  const wrap = document.getElementById("symbol-palette");
  const meta = document.getElementById("palette-meta");
  if (!wrap) return;
  wrap.innerHTML = "";
  const ns = "http://www.w3.org/2000/svg";
  const q = query || "";
  const results = searchCatalog(q);
  const shown = results.slice(0, 150);

  if (meta) {
    meta.textContent = q
      ? t("palette.results", { n: results.length }) +
        (results.length > shown.length ? t("palette.more", { n: shown.length }) : "")
      : t("palette.starter", { n: SYMBOL_CATALOG.length });
  }

  for (const entry of shown) {
    const tile = document.createElement("div");
    tile.className = "palette-tile";
    const label = symbolName(entry) || entry.id;
    tile.title = label;
    tile.appendChild(buildCatalogIconSvg(ns, entry));
    const caption = document.createElement("div");
    caption.className = "palette-caption";
    caption.textContent = label;
    tile.appendChild(caption);
    tile.onclick = () => openAddModal(entry);
    wrap.appendChild(tile);
  }
}

// ---- canvas: the real folio, at QET scene coordinates ------------------------
// The canvas draws the folio exactly where QElectroTech places things:
// border + grid from get_folio_layout, each device at its stored x/y and
// orientation, conductors along their real path. Symbol drawing comes from
// the project's own embedded definitions (imported .qet files) or, for
// devices created from the palette, from the real QET catalog. Moving a
// device (drag, Inspector fields, Space to rotate) is ONE update_device
// call through the pipeline -- the canvas never changes the model itself.
const GRID_STEP = 10;          // QET snaps elements to a 10 px grid
const FALLBACK_BOX = 20;        // half-size of the placeholder box
const NS = "http://www.w3.org/2000/svg";

function rotatePt(x, y, orientation) {
  for (let i = 0; i < ((orientation % 4) + 4) % 4; i++) [x, y] = [-y, x];
  return [x, y];
}

function snap(v) {
  return Math.round(v / GRID_STEP) * GRID_STEP;
}

// symbol source for one device: embedded definition > palette catalog > none
function symbolFor(dev) {
  const lay = state.layoutById[dev.id];
  if (lay && lay.primitives) return { primitives: lay.primitives, terminals: null, bbox: lay.bbox, source: "project" };
  const entry = catalogEntryForDevice(dev);
  if (entry) return { primitives: entry.primitives, terminals: entry.terminals, bbox: entry.bbox, source: "catalog", entry };
  return null;
}

function computeTerminalPositions() {
  state.terminalPos = {};
  for (const dev of state.devices) {
    const lay = state.layoutById[dev.id];
    const sym = symbolFor(dev);
    dev.terminals.forEach((tid, ti) => {
      let p = null;
      const lt = lay && lay.terminals.find((t) => t.id === tid);
      if (lt && lt.point) p = { x: lt.point[0], y: lt.point[1] };
      else if (sym && sym.terminals && sym.terminals.length) {
        const t = sym.terminals[ti] || sym.terminals[sym.terminals.length - 1];
        const [rx, ry] = rotatePt(t.x, t.y, dev.orientation || 0);
        p = { x: dev.x + rx, y: dev.y + ry };
      } else {
        // no drawing known: even terminals on top, odd ones at the bottom
        const pairs = Math.ceil((dev.terminals.length || 1) / 2);
        const col = Math.floor(ti / 2);
        const lx = -FALLBACK_BOX + ((col + 1) * 2 * FALLBACK_BOX) / (pairs + 1);
        const ly = ti % 2 === 0 ? -FALLBACK_BOX : FALLBACK_BOX;
        const [rx, ry] = rotatePt(lx, ly, dev.orientation || 0);
        p = { x: dev.x + rx, y: dev.y + ry };
      }
      state.terminalPos[`${dev.id}:${tid}`] = p;
    });
  }
}

function drawPrimitives(g, primitives) {
  for (const p of primitives) {
    let el = null;
    if (p.t === "line") el = svgEl(NS, "line", { x1: p.x1, y1: p.y1, x2: p.x2, y2: p.y2 });
    else if (p.t === "rect") el = svgEl(NS, "rect", { x: p.x, y: p.y, width: p.w, height: p.h });
    else if (p.t === "ellipse") el = svgEl(NS, "ellipse", { cx: p.x + p.w / 2, cy: p.y + p.h / 2, rx: p.w / 2, ry: p.h / 2 });
    else if (p.t === "arc") el = svgEl(NS, "path", { d: arcPathD(p) });
    else if (p.t === "polygon") {
      el = svgEl(NS, p.closed ? "polygon" : "polyline", { points: p.pts.map((pt) => pt.join(",")).join(" ") });
    } else if (p.t === "text") {
      el = svgEl(NS, "text", { x: p.x, y: p.y, class: "symbol-text", "font-size": p.size || 9 });
      if (p.rotation) el.setAttribute("transform", `rotate(${p.rotation} ${p.x} ${p.y})`);
      el.textContent = p.text;
    }
    if (el) g.appendChild(el);
  }
}

function drawBorder(svg, L) {
  const b = L.border, ins = b.inside;
  const frame = svgEl(NS, "g", { class: "folio-border" });
  frame.appendChild(svgEl(NS, "rect", { x: b.margin, y: b.margin, width: L.width - 2 * b.margin, height: L.titleblock.y + L.titleblock.h - b.margin, class: "folio-paper" }));
  frame.appendChild(svgEl(NS, "rect", { x: b.margin, y: b.margin, width: L.width - 2 * b.margin, height: L.titleblock.y - b.margin, class: "folio-frame" }));
  for (let i = 0; i < b.cols; i++) {
    const x = ins.x + i * b.colsize;
    if (i > 0) frame.appendChild(svgEl(NS, "line", { x1: x, y1: ins.y, x2: x, y2: ins.y + ins.h, class: "folio-grid" }));
    if (b.displaycols) {
      frame.appendChild(svgEl(NS, "rect", { x, y: b.margin, width: b.colsize, height: b.columns_header_height, class: "folio-header" }));
      const t = svgEl(NS, "text", { x: x + b.colsize / 2, y: b.margin + 14, "text-anchor": "middle", class: "folio-header-text" });
      t.textContent = String(i + 1);
      frame.appendChild(t);
    }
  }
  let letter = "A";
  for (let j = 0; j < b.rows; j++) {
    const y = ins.y + j * b.rowsize;
    if (j > 0) frame.appendChild(svgEl(NS, "line", { x1: ins.x, y1: y, x2: ins.x + ins.w, y2: y, class: "folio-grid" }));
    if (b.displayrows) {
      frame.appendChild(svgEl(NS, "rect", { x: b.margin, y, width: b.rows_header_width, height: b.rowsize, class: "folio-header" }));
      const t = svgEl(NS, "text", { x: b.margin + 10, y: y + b.rowsize / 2 + 3, "text-anchor": "middle", class: "folio-header-text" });
      t.textContent = letter;
      frame.appendChild(t);
    }
    letter = letter.endsWith("Z") ? letter.slice(0, -1) + "AA" : letter.slice(0, -1) + String.fromCharCode(letter.charCodeAt(letter.length - 1) + 1);
  }
  // title block (cartouche): one strip under the frame, like render_svg.py
  const f = L.titleblock.fields || {};
  const cells = [[t("tbc.title"), L.title, 0.34], [t("tbc.author"), f.author, 0.14], [t("tbc.date"), f.date, 0.12],
    [t("tbc.plant"), f.plant, 0.12], [t("tbc.locmach"), f.locmach, 0.1], [t("tbc.indexrev"), f.indexrev, 0.06], [t("tbc.folio"), L.folio_label, 0.12]];
  const tbW = L.width - 2 * b.margin;
  let cx = b.margin;
  const tbGroup = svgEl(NS, "g", { class: "titleblock" });
  const tbTitle = document.createElementNS(NS, "title");
  tbTitle.textContent = t("tbc.tip");
  tbGroup.appendChild(tbTitle);
  for (const [name, val, frac] of cells) {
    const w = tbW * frac;
    tbGroup.appendChild(svgEl(NS, "rect", { x: cx, y: L.titleblock.y, width: w, height: L.titleblock.h, class: "folio-frame tb-cell" }));
    const lab = svgEl(NS, "text", { x: cx + 4, y: L.titleblock.y + 12, class: "tb-label" });
    lab.textContent = name;
    const v = svgEl(NS, "text", { x: cx + 4, y: L.titleblock.y + 33, class: "folio-title" });
    v.textContent = val || "";
    tbGroup.appendChild(lab);
    tbGroup.appendChild(v);
    cx += w;
  }
  tbGroup.addEventListener("dblclick", () => openTitleblockEditor(state.diagramId));
  frame.appendChild(tbGroup);
  svg.appendChild(frame);
}

function conductorPoints(c) {
  const lay = state.layoutConductors[c.id];
  const d = state.drag && state.drag.moved ? state.drag : null;
  const inGroup = (id) => d && (id === d.deviceId || (d.group || []).some((m) => m.id === id));
  const end1 = inGroup(c.device1_id), end2 = inGroup(c.device2_id);
  if (lay && lay.points && end1 && end2) {
    // both ends dragged together: the wire is translated as drawn
    const dev = state.devices.find((x) => x.id === d.deviceId);
    const ddx = dev ? dev.x - d.x0 : 0, ddy = dev ? dev.y - d.y0 : 0;
    return lay.points.map(([x, y]) => [x + ddx, y + ddy]);
  }
  const dragging = end1 || end2;
  if (lay && lay.points && !dragging) return lay.points;
  const a = state.terminalPos[`${c.device1_id}:${c.terminal1_id}`];
  const b = state.terminalPos[`${c.device2_id}:${c.terminal2_id}`];
  if (!a || !b) return null;
  if (Math.abs(a.x - b.x) < 0.01 || Math.abs(a.y - b.y) < 0.01) return [[a.x, a.y], [b.x, b.y]];
  const mid = (a.y + b.y) / 2;
  return [[a.x, a.y], [a.x, mid], [b.x, mid], [b.x, b.y]];
}

// the device whose symbol outline contains point p (folio coordinates)
function deviceAt(p) {
  for (let i = state.devices.length - 1; i >= 0; i--) {
    const d = state.devices[i];
    const sym = symbolFor(d);
    const bb = sym && sym.bbox ? sym.bbox : { x0: -FALLBACK_BOX, y0: -FALLBACK_BOX, x1: FALLBACK_BOX, y1: FALLBACK_BOX };
    const c = [[bb.x0, bb.y0], [bb.x1, bb.y1]].map(([x, y]) => rotatePt(x, y, d.orientation || 0));
    const x0 = d.x + Math.min(c[0][0], c[1][0]), x1 = d.x + Math.max(c[0][0], c[1][0]);
    const y0 = d.y + Math.min(c[0][1], c[1][1]), y1 = d.y + Math.max(c[0][1], c[1][1]);
    if (p.x >= x0 && p.x <= x1 && p.y >= y0 && p.y <= y1) return d;
  }
  return null;
}

function renderCanvas() {
  const svg = document.getElementById("canvas");
  svg.innerHTML = "";
  const L = state.layout;
  const width = L ? L.width : 1050, height = L ? L.height : 720;
  computeTerminalPositions();
  let x0 = 0, y0 = 0, x1 = width, y1 = height;
  const grow = (x, y) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); };
  for (const d of state.devices) { grow(d.x - 40, d.y - 40); grow(d.x + 60, d.y + 40); }
  for (const p of Object.values(state.terminalPos)) grow(p.x - 10, p.y - 10);
  state.fitBox = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
  const vb = state.view || state.fitBox;
  svg.setAttribute("viewBox", `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
  svg.classList.toggle("no-grid", !state.showGrid);
  if (L) drawBorder(svg, L);
  if (L) drawAnnotations(svg, L);
  updateZoomLabel();

  const hitLayer = [];
  const textLayer = [];
  for (const c of state.conductors) {
    const pts = conductorPoints(c);
    if (!pts) continue;
    const ptsAttr = pts.map((p) => p.join(",")).join(" ");
    const sel = c.id === state.selectedConductorId;
    const pl = svgEl(NS, "polyline", { class: "conductor-line" + (sel ? " selected" : ""), points: ptsAttr, "data-cid": c.id });
    // QET conductor look: colour, thickness, dashed / dash-dotted, bicolour
    const look = (state.layoutConductors[c.id] || {}).look;
    if (look) {
      if (look.color && look.color.toLowerCase() !== "#000000") pl.style.stroke = look.color;
      if (look.width && look.width !== 1) pl.style.strokeWidth = String(look.width);
      if (look.line === "dashed") pl.style.strokeDasharray = "6 3";
      else if (look.line === "dashdotted") pl.style.strokeDasharray = "6 2 1 2";
    }
    svg.appendChild(pl);
    if (look && look.bicolor) {
      const pl2 = svgEl(NS, "polyline", { class: "conductor-line2", points: ptsAttr });
      pl2.style.stroke = look.color2 || "#000000";
      pl2.style.strokeWidth = String(look.width || 1);
      pl2.style.strokeDasharray = `${look.dash} ${look.dash * 2}`;
      svg.appendChild(pl2);
    }
    // wide invisible stroke, added to a layer ABOVE the devices (see
    // below): a short wire running over a symbol stays clickable
    const hit = svgEl(NS, "polyline", { class: "conductor-hit", points: ptsAttr, "data-cid": c.id });
    const title = document.createElementNS(NS, "title");
    title.textContent = t("wire.tip", { num: c.num || t("wire.nonum") });
    hit.appendChild(title);
    // a symbol drawn over the wire wins (QET: elements sit above conductors)
    hit.addEventListener("pointerdown", (evt) => {
      const dev = state.mode === "select" ? deviceAt(svgPoint(evt)) : null;
      hit._toDevice = !!dev;
      if (dev) startDrag(evt, dev);
    });
    hit.onclick = (evt) => {
      if (state.mode === "connect") { evt.stopPropagation(); onWirePickForBranch(c, svgPoint(evt)); return; }
      if (state.mode !== "select") return;
      evt.stopPropagation();
      if (hit._toDevice) return;
      selectConductor(c.id);
    };
    hitLayer.push(hit);
    const ct = (state.layoutConductors[c.id] || {}).text;
    const dragged = state.drag && state.drag.moved;
    if (ct && !dragged) {
      // QET conductor text: shown or not, size, colour, rotation, position
      if (ct.show && ct.x != null) {
        const t = svgEl(NS, "text", { x: ct.x, y: ct.y, class: "conductor-num" + (sel ? " editable" : ""),
          "font-size": ct.size || 7, "text-anchor": "middle", "dominant-baseline": ct.horizontal ? "auto" : "middle", "data-cid": c.id });
        if (ct.rotation) t.setAttribute("transform", `rotate(${ct.rotation} ${ct.x} ${ct.y})`);
        if (ct.color && ct.color.toLowerCase() !== "#000000") t.style.fill = ct.color;
        t.textContent = ct.value;
        if (sel) t.addEventListener("pointerdown", (evt) => onConductorTextDown(evt, c, ct, t));
        textLayer.push({ conductorText: t });
      }
    } else if (c.num) {
      const mid = pts[Math.floor(pts.length / 2)];
      const t = svgEl(NS, "text", { x: mid[0] + 3, y: mid[1] - 3, class: "conductor-num" });
      t.textContent = c.num;
      svg.appendChild(t);
    }
  }

  for (const dev of state.devices) {
    const sym = symbolFor(dev);
    const selected = state.selection.has(dev.id) || dev.id === state.selectedDeviceId;
    const g = svgEl(NS, "g", {
      class: "device-box" + (selected ? " selected" : "") + (state.mode === "select" ? " movable" : ""),
      transform: `translate(${dev.x},${dev.y})`,
      "data-id": dev.id,
    });
    const body = svgEl(NS, "g", { transform: `rotate(${90 * (dev.orientation || 0)})` });
    const bb = sym && sym.bbox ? sym.bbox : { x0: -FALLBACK_BOX, y0: -FALLBACK_BOX, x1: FALLBACK_BOX, y1: FALLBACK_BOX };
    body.appendChild(svgEl(NS, "rect", {
      class: "hitbox" + (sym ? "" : " placeholder"),
      x: bb.x0 - 3, y: bb.y0 - 3, width: bb.x1 - bb.x0 + 6, height: bb.y1 - bb.y0 + 6, rx: 3,
    }));
    if (sym) {
      const sg = svgEl(NS, "g", { class: "device-symbol" });
      const title = document.createElementNS(NS, "title");
      title.textContent = (sym.entry && symbolName(sym.entry)) || (state.layoutById[dev.id] || {}).symbol_name || dev.qet_type;
      sg.appendChild(title);
      drawPrimitives(sg, sym.primitives);
      body.appendChild(sg);
    } else {
      const t = svgEl(NS, "text", { class: "type", x: 0, y: 4, "text-anchor": "middle" });
      t.textContent = dev.type_guess;
      body.appendChild(t);
    }
    g.appendChild(body);
    // label stays upright, next to the symbol's right edge (rotated bbox)
    const corners = [[bb.x0, bb.y0], [bb.x1, bb.y1]].map(([x, y]) => rotatePt(x, y, dev.orientation || 0));
    const rightX = Math.max(corners[0][0], corners[1][0]);
    const topY = Math.min(corners[0][1], corners[1][1]);
    const layTexts = (state.layoutById[dev.id] || {}).texts;
    if (layTexts && layTexts.length) {
      textLayer.push({ dev, texts: layTexts });  // drawn above the wires, see below
    } else {
      const ref = svgEl(NS, "text", { class: "ref", x: rightX + 4, y: topY + 10 });
      ref.textContent = (state.layoutById[dev.id] || {}).label || dev.reference || "";
      g.appendChild(ref);
    }

    g.addEventListener("pointerdown", (evt) => startDrag(evt, dev));
    svg.appendChild(g);
  }

  for (const hit of hitLayer) svg.appendChild(hit);
  drawDeviceTexts(svg, textLayer);

  for (const dev of state.devices) {
    for (const tid of dev.terminals) {
      const tp = state.terminalPos[`${dev.id}:${tid}`];
      if (!tp) continue;
      const isConnected = !state.unconnected.has(`${dev.id}:${tid}`);
      const isPicked = state.connectPick && state.connectPick.deviceId === dev.id && state.connectPick.terminalId === tid;
      // a junction dot shows no terminal markers (its free sides only in connect mode)
      if (/114_connections\/bod\.elmt$/.test(dev.qet_type || "") && (isConnected || state.mode !== "connect") && !isPicked) continue;
      const circle = svgEl(NS, "circle", {
        class: `terminal-dot ${isPicked ? "picked" : isConnected ? "connected" : "unconnected"}`,
        cx: tp.x, cy: tp.y, r: isPicked ? 4 : 2.8,
      });
      circle.onclick = (evt) => {
        evt.stopPropagation();
        if (state.mode === "connect") handleTerminalPick(dev.id, tid);
      };
      svg.appendChild(circle);
    }
  }
}

// ---- moving devices: drag & drop, Space to rotate ---------------------------

function svgPoint(evt) {
  const svg = document.getElementById("canvas");
  const pt = svg.createSVGPoint();
  pt.x = evt.clientX;
  pt.y = evt.clientY;
  return pt.matrixTransform(svg.getScreenCTM().inverse());
}

function startDrag(evt, dev) {
  if (state.mode !== "select" || evt.button !== 0) return;
  evt.preventDefault();
  evt.stopPropagation();
  // double-click detected here: the first click re-renders the canvas, so
  // the browser's own dblclick event would not reach the new element
  const now = Date.now();
  if (state.lastDown && state.lastDown.id === dev.id && now - state.lastDown.t < 400) {
    state.lastDown = null;
    onDeviceDoubleClick(dev);
    return;
  }
  state.lastDown = { id: dev.id, t: now };
  if (evt.shiftKey || evt.ctrlKey || evt.metaKey) {  // add / remove from the selection
    selectDevice(dev.id, true);
    return;
  }
  const p = svgPoint(evt);
  if (!state.selection.has(dev.id)) selectDevice(dev.id);
  // dragging one member of a multi-selection moves the whole group
  const group = [...state.selection].map((id) => state.devices.find((d) => d.id === id)).filter(Boolean)
    .map((d) => ({ id: d.id, x0: d.x, y0: d.y }));
  state.drag = { deviceId: dev.id, dx: p.x - dev.x, dy: p.y - dev.y, x0: dev.x, y0: dev.y, moved: false, group };
  window.addEventListener("pointermove", onDragMove);
  window.addEventListener("pointerup", endDrag, { once: true });
}

function onDragMove(evt) {
  const d = state.drag;
  if (!d) return;
  const dev = state.devices.find((x) => x.id === d.deviceId);
  if (!dev) return;
  const p = svgPoint(evt);
  const nx = snap(p.x - d.dx), ny = snap(p.y - d.dy);
  if (nx === dev.x && ny === dev.y) return;
  d.moved = true;
  const ddx = nx - d.x0, ddy = ny - d.y0;
  for (const m of d.group) {
    const g = state.devices.find((x) => x.id === m.id);
    if (g) { g.x = m.x0 + ddx; g.y = m.y0 + ddy; }
  }
  setStatus(d.group.length > 1
    ? t("drag.many", { n: d.group.length, dx: (ddx >= 0 ? "+" : "") + ddx, dy: (ddy >= 0 ? "+" : "") + ddy })
    : t("drag.one", { ref: dev.reference || t("component"), x: nx, y: ny }), "");
  renderCanvas();
}

async function endDrag() {
  window.removeEventListener("pointermove", onDragMove);
  const d = state.drag;
  state.drag = null;
  if (!d || !d.moved) return;
  const dev = state.devices.find((x) => x.id === d.deviceId);
  if (!dev || (dev.x === d.x0 && dev.y === d.y0)) return;
  if (d.group.length > 1) {
    const moves = d.group.map((m) => {
      const g = state.devices.find((x) => x.id === m.id);
      return { device_id: m.id, x: g.x, y: g.y };
    });
    const r = await callTool("move_devices", { moves });
    await handleToolResult(r, t("moved.many", { n: moves.length }));
    await refreshDiagram();
    return;
  }
  await moveDevice(dev.id, { x: dev.x, y: dev.y }, t("moved.one", { ref: dev.reference || t("Component") }));
}

// QET's Ctrl+D: one duplicate_device call; the copy is then selected so it
// can be dragged straight away
async function duplicateDevice(deviceId) {
  const src = state.devices.find((d) => d.id === deviceId);
  // first free spot to the right (then below) so the copy never sits on a neighbour
  let dx = 40, dy = 0;
  if (src) {
    const busy = (x, y) => state.devices.some((d) => Math.abs(d.x - x) < 30 && Math.abs(d.y - y) < 30);
    for (let i = 0; i < 40 && busy(src.x + dx, src.y + dy); i++) {
      if (dx < 400) dx += 40; else { dx = 0; dy += 80; }
    }
  }
  const r = await callTool("duplicate_device", { device_id: deviceId, dx, dy });
  const srcRef = src && src.reference ? src.reference : t("Component");
  const ok = await handleToolResult(r, r.data && r.data.reference
    ? t("dup.oneTo", { ref: srcRef, to: r.data.reference }) : t("dup.one", { ref: srcRef }));
  if (ok && r.data) { state.selectedDeviceId = r.data.id; state.selection = new Set([r.data.id]); }
  await refreshDiagram();
}

// ---- multi-selection: rubber band, Ctrl+A, Échap, Suppr, Ctrl+D -------------

function selectedDevices() {
  return state.devices.filter((d) => state.selection.has(d.id));
}

function setSelection(ids) {
  state.selectedAnnotation = null;
  state.selection = new Set(ids);
  state.selectedDeviceId = ids.length ? ids[ids.length - 1] : null;
  state.selectedConductorId = null;
  renderDeviceList();
  renderCanvas();
  renderSelectionPanel();
}

function renderSelectionPanel() {
  const n = state.selection.size;
  if (n === 1) { renderInspector([...state.selection][0]); return; }
  const panel = document.getElementById("panel-inspector");
  if (n === 0) {
    panel.innerHTML = `<p class="hint">${esc(t("hint.selectOrWire"))}</p>`;
    return;
  }
  // same visual language as the element Inspector / "EtapX Schematic" tab
  const devs = selectedDevices();
  const mk = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const root = mk("div", "ix ix-sel");
  panel.innerHTML = "";
  panel.appendChild(root);
  // 1. identity card: count + the selected designations
  const shown = devs.slice(0, 24);
  root.appendChild(mk("div", "ix-head ix-sel-head",
    `<div class="ix-thumb ix-sel-count"><strong>${n}</strong></div><div class="ix-id"><div class="ix-sel-title">${esc(t("sel.count", { n }))}</div>` +
    `<div class="ix-chips">${shown.map((d) => `<span class="ix-chip sel-chip">${esc(d.reference || t("noname"))}</span>`).join("")}` +
    `${devs.length > shown.length ? `<span class="ix-chip">+${devs.length - shown.length}</span>` : ""}</div></div>`));
  // 2. actions as tiles
  root.appendChild(mk("div", "qp-sec", esc(ixText("actions"))));
  const tiles = mk("div", "qp-tiles ix-tiles");
  const tile = (icon, label, tip, fn, cls) => {
    const b = mk("button", "qp-tile" + (cls ? " " + cls : ""), `${qpIcon(icon)}<span>${esc(label)}</span>`);
    b.type = "button";
    if (tip) b.title = tip;
    b.onclick = fn;
    return b;
  };
  tiles.append(
    tile("dup", ixText("dup"), t("sel.dup"), duplicateSelection),
    tile("copy", ixText("copy"), "Ctrl+C", () => copySelection(false)),
    tile("cut", ixText("cut"), "Ctrl+X", () => copySelection(true)),
    tile("paste", ixText("paste"), "Ctrl+V", () => pasteClipboard()),
  );
  if (window.electraSaveAsFunction) {  // EtapX Catalog: save the selection as a library function
    const act = window.electraActiveFunction && window.electraActiveFunction();
    const ft = tile("fn", t("cat.saveSel"), act ? `${t("cat.saveSel.tip")} — ${act.name}` : t("cat.saveSel.tip"),
      () => window.electraSaveAsFunction(), "sel-save-fn ix-tile-accent");
    if (act) ft.insertAdjacentHTML("beforeend", `<small class="ix-tile-sub">→ ${esc(act.name)}</small>`);
    tiles.append(ft);
  }
  root.appendChild(tiles);
  // 3. align / rotate
  appendSelectionTools(root);
  root.appendChild(mk("p", "ix-hint", t("sel.hint")));
  // 4. delete
  root.appendChild(mk("div", "qp-sec", esc(ixText("danger"))));
  const del = mk("button", "qp-btn danger ix-sel-del", `${qpIcon("trash")}<span>${esc(t("sel.del"))}</span>`);
  del.type = "button";
  del.onclick = deleteSelection;
  const dz = mk("div", "ix-danger");
  dz.appendChild(del);
  root.appendChild(dz);
}

async function deleteSelection() {
  const devs = selectedDevices();
  if (!devs.length) return;
  const names = devs.map((d) => d.reference || t("noname")).join(", ");
  if (!confirm(t("sel.confirmDelete", { n: devs.length, names }))) return;
  const r = await callTool("delete_devices", { device_ids: devs.map((d) => d.id), cascade: true });
  const ok = await handleToolResult(r, t("sel.deleted", { n: devs.length }));
  if (ok) { state.selection.clear(); state.selectedDeviceId = null; }
  await refreshDiagram();
}

async function duplicateSelection() {
  const devs = selectedDevices();
  if (devs.length === 1) return duplicateDevice(devs[0].id);
  if (!devs.length) return;
  // put the copy right of the group, clear of it
  const xs = devs.map((d) => d.x);
  const dx = snap(Math.max(...xs) - Math.min(...xs) + 80);
  const r = await callTool("duplicate_devices", { device_ids: devs.map((d) => d.id), dx, dy: 0 });
  const ok = await handleToolResult(r, t("dup.many", { n: devs.length }));
  if (ok && r.data) state.selection = new Set(r.data.created.map((d) => d.id));
  state.selectedDeviceId = [...state.selection].pop() || null;
  await refreshDiagram();
}

// editor shortcuts act on the hidden schematic otherwise: none while another
// module (EtapX Catalog) is shown or a dialog / the docs window is open
function editorShortcutsBlocked() {
  const mod = document.body && document.body.dataset.module;
  if (mod && mod !== "design") return true;
  if (document.querySelector("#np-backdrop, #se-backdrop, #fn-backdrop, #ai-zoom, #modal-backdrop:not([hidden]), .docs-win:not([hidden])")) return true;
  return false;
}

function typingInField(evt) {
  const tag = (evt.target && evt.target.tagName) || "";
  return ["INPUT", "TEXTAREA", "SELECT"].includes(tag);
}

document.addEventListener("keydown", (evt) => {
  if (typingInField(evt) || state.mode !== "select" || !state.projectId || editorShortcutsBlocked()) return;
  const k = evt.key.toLowerCase();
  if ((evt.ctrlKey || evt.metaKey) && k === "d" && state.selection.size) {
    evt.preventDefault();  // browser's Ctrl+D = bookmark
    duplicateSelection();
  } else if ((evt.ctrlKey || evt.metaKey) && k === "a") {
    evt.preventDefault();
    setSelection(state.devices.map((d) => d.id));
  } else if (evt.key === "Escape") {
    setSelection([]);
  } else if ((evt.key === "Delete" || evt.key === "Backspace") && state.selection.size && !state.selectedConductorId) {
    evt.preventDefault();
    deleteSelection();
  }
});

// rubber band: drag on an empty spot of the folio to select everything inside
(function installRubberBand() {
  const svg = document.getElementById("canvas");
  if (!svg) return;
  svg.addEventListener("pointerdown", (evt) => {
    if (state.mode !== "select" || evt.button !== 0 || !state.projectId) return;
    if (evt.target.closest && (evt.target.closest(".device-box") || evt.target.classList.contains("conductor-hit")
        || evt.target.classList.contains("terminal-dot"))) return;
    const additive = evt.shiftKey || evt.ctrlKey || evt.metaKey;
    const start = svgPoint(evt);
    const band = svgEl(NS, "rect", { class: "rubber-band", x: start.x, y: start.y, width: 0, height: 0 });
    svg.appendChild(band);
    let last = start;
    const move = (e) => {
      last = svgPoint(e);
      band.setAttribute("x", Math.min(start.x, last.x));
      band.setAttribute("y", Math.min(start.y, last.y));
      band.setAttribute("width", Math.abs(last.x - start.x));
      band.setAttribute("height", Math.abs(last.y - start.y));
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      band.remove();
      const x0 = Math.min(start.x, last.x), x1 = Math.max(start.x, last.x);
      const y0 = Math.min(start.y, last.y), y1 = Math.max(start.y, last.y);
      if (x1 - x0 < 3 && y1 - y0 < 3) {  // simple click in the void
        if (!additive && state.selection.size) setSelection([]);
        return;
      }
      const inside = state.devices.filter((d) => d.x >= x0 && d.x <= x1 && d.y >= y0 && d.y <= y1).map((d) => d.id);
      setSelection(additive ? [...new Set([...state.selection, ...inside])] : inside);
      if (inside.length) setStatus(t("sel.selected", { n: state.selection.size }), "");
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
  });
})();

async function moveDevice(deviceId, params, message) {
  const result = await callTool("update_device", { device_id: deviceId, ...params });
  await handleToolResult(result, message);
  await refreshDiagram();  // on refusal, this also puts the device back
}

document.addEventListener("keydown", (evt) => {
  // QET's shortcut: Space rotates the selected element by 90 degrees
  if (evt.code !== "Space" || !state.selectedDeviceId || state.mode !== "select" || state.selection.size > 1 || editorShortcutsBlocked()) return;
  const tag = (evt.target && evt.target.tagName) || "";
  if (["INPUT", "TEXTAREA", "SELECT", "BUTTON"].includes(tag)) return;
  evt.preventDefault();
  const dev = state.devices.find((x) => x.id === state.selectedDeviceId);
  if (dev) moveDevice(dev.id, { orientation: ((dev.orientation || 0) + 1) % 4 }, t("rotated", { ref: dev.reference || t("Component") }));
});

function selectDevice(deviceId, additive) {
  state.selectedConductorId = null;
  state.selectedAnnotation = null;
  if (additive) {
    if (state.selection.has(deviceId)) state.selection.delete(deviceId);
    else state.selection.add(deviceId);
    state.selectedDeviceId = state.selection.has(deviceId) ? deviceId : [...state.selection].pop() || null;
  } else {
    state.selection = new Set([deviceId]);
    state.selectedDeviceId = deviceId;
  }
  renderDeviceList();
  renderCanvas();
  renderSelectionPanel();
  document.querySelectorAll(".panel-tab").forEach((b) => b.classList.toggle("active", b.dataset.panel === "inspector"));
  document.querySelectorAll(".panel-content").forEach((p) => p.classList.toggle("active", p.id === "panel-inspector"));
}

// ---- conductor selection + deletion (disconnect) --------------------------

function endLabel(deviceId, terminalId) {
  const dev = state.devices.find((d) => d.id === deviceId);
  const lay = state.layoutById[deviceId];
  const term = lay && lay.terminals.find((x) => x.id === terminalId);
  const tname = term && term.name && term.name !== "_" ? term.name : t("terminal.n", { id: terminalId });
  return `${(lay && lay.label) || (dev && dev.reference) || t("noname")} : ${tname}`;
}

function selectConductor(conductorId) {
  state.selectedAnnotation = null;
  state.selectedConductorId = conductorId;
  state.selectedDeviceId = null; state.selection.clear();
  renderDeviceList();
  renderCanvas();
  renderConductorInspector(conductorId);
  switchPanel("inspector");
}

async function deleteConductor(conductorId) {
  const result = await callTool("disconnect", { conductor_id: conductorId });
  const ok = await handleToolResult(result, t("conn.deleted"));
  if (ok) {
    if (state.selectedConductorId === conductorId) state.selectedConductorId = null;
    await refreshDiagram();
  }
}

function renderConductorInspector(conductorId) {
  const c = state.conductors.find((x) => x.id === conductorId);
  const panel = document.getElementById("panel-inspector");
  if (!c) {
    panel.innerHTML = `<p class="hint">${esc(t("hint.selectOrWire"))}</p>`;
    return;
  }
  renderConductorEditor(panel, c);
}

document.addEventListener("keydown", (evt) => {
  if ((evt.key !== "Delete" && evt.key !== "Backspace") || !state.selectedConductorId || editorShortcutsBlocked()) return;
  const tag = (evt.target && evt.target.tagName) || "";
  if (["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
  evt.preventDefault();
  deleteConductor(state.selectedConductorId);
});

// ---- inspector panel: rename / delete / terminal status --------------------

function renderInspector(deviceId) {
  const dev = state.devices.find((d) => d.id === deviceId);
  const panel = document.getElementById("panel-inspector");
  if (!dev) {
    panel.innerHTML = `<p class="hint">${esc(t("hint.select"))}</p>`;
    return;
  }
  panel.innerHTML = "";
  // same visual language as the "EtapX Schematic" tab: titled sections, icon
  // tiles, fields with their icon inside (styles: injectInspectorStyles)
  const root = document.createElement("div");
  root.className = "ix";
  panel.appendChild(root);
  const mk = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
  const sec = (text) => mk("div", "qp-sec", esc(text));

  // 1. identity card: symbol thumbnail, reference (rename in place), chips
  const lay = state.layoutById[dev.id] || {};
  const entry = lay.primitives ? null : catalogEntryForDevice(dev);
  const symName = lay.primitives ? lay.symbol_name : (entry ? symbolName(entry) : "");
  const head = mk("div", "ix-head");
  const thumb = mk("div", "ix-thumb");
  thumb.appendChild(inspectorThumb(lay.primitives ? { primitives: lay.primitives, bbox: lay.bbox } : entry, dev.orientation || 0));
  const id = mk("div", "ix-id");
  const refField = mk("label", "qp-field ix-ref", qpIcon("tag"));
  const refInput = mk("input");
  refInput.type = "text";
  refInput.id = "ix-ref";
  refInput.value = dev.reference || "";
  refInput.placeholder = t("insp.ref");
  refInput.title = t("insp.ref");
  const renameBtn = mk("button", "qp-go", qpIcon("enter"));
  renameBtn.type = "button";
  renameBtn.title = t("insp.rename");
  const rename = async () => {
    if (refInput.value === (dev.reference || "")) return;
    const result = await callTool("rename_reference", { device_id: dev.id, new_designation: refInput.value });
    const ok = await handleToolResult(result, t("insp.renamed", { name: refInput.value }));
    if (ok) await refreshDiagram();
  };
  renameBtn.onclick = rename;
  refInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); rename(); }
    if (e.key === "Escape") refInput.value = dev.reference || "";
  });
  refField.append(refInput, renameBtn);
  const symLine = mk("div", "ix-sym", esc(symName || t("insp.noSym")));
  symLine.title = dev.qet_type || "";
  const chips = mk("div", "ix-chips");
  const st = dev.status || "draft";
  chips.innerHTML = `<span class="ix-chip st-${esc(st)}">${esc(ixText("st_" + st) || st)}</span>` +
    `<span class="ix-chip" title="${esc(t("insp.pos"))}">${qpIcon("pin")}${esc(dev.position || t("insp.offGrid"))}</span>` +
    (["master", "slave", "next_report", "previous_report"].includes(dev.link_type)
      ? `<span class="ix-chip ix-chip-link">${esc(ixText("lt_" + dev.link_type))}</span>` : "");
  id.append(refField, symLine, chips);
  head.append(thumb, id);
  root.appendChild(head);

  // 2. actions: icon tiles
  root.appendChild(sec(ixText("actions")));
  const tiles = mk("div", "qp-tiles ix-tiles");
  const tile = (icon, key, tip, fn) => {
    const b = mk("button", "qp-tile", `${qpIcon(icon)}<span>${esc(ixText(key))}</span>`);
    b.type = "button";
    if (tip) b.title = tip;
    b.onclick = fn;
    return b;
  };
  const fromCatalog = !lay.primitives;
  const canEdit = !fromCatalog || String(dev.qet_type || "").startsWith("embed://import/");
  const seWrap = mk("div", "se-entry");
  const editTile = tile("edit", "edit", ixText("editTip"), async () => {
    if (fromCatalog) {  // placed from the web catalog: embed it first
      const r = await callTool("embed_catalog_symbol", { uri: dev.qet_type });
      if (!(await handleToolResult(r, ixText("embedded")))) return;
      await refreshDiagram();
    }
    openSymbolEditor(dev.qet_type, { deviceId: dev.id });
  });
  editTile.disabled = !canEdit;
  seWrap.appendChild(editTile);
  tiles.append(
    seWrap,
    tile("dup", "dup", t("insp.dupTip"), () => duplicateDevice(dev.id)),
    tile("locate", "locate", ixText("locateTip"), () => centerOn(dev.x, dev.y)),
    tile("copy", "copy", "Ctrl+C", () => copySelection(false)),
    tile("cut", "cut", "Ctrl+X", () => copySelection(true)),
    tile("paste", "paste", "Ctrl+V", () => pasteClipboard()),
  );
  root.appendChild(tiles);

  // 3. position: X, Y, rotation in one row (Enter or a new rotation applies)
  root.appendChild(sec(t("insp.pos")));
  const pos = mk("div", "ix-pos");
  pos.innerHTML = `<label class="qp-field"><span class="ix-k">X</span><input type="number" id="pos-x" step="10" value="${dev.x}"></label>
    <label class="qp-field"><span class="ix-k">Y</span><input type="number" id="pos-y" step="10" value="${dev.y}"></label>
    <label class="qp-field" title="${esc(t("insp.rot"))}">${qpIcon("rotate")}<select id="pos-rot">${[0, 1, 2, 3].map((o) => `<option value="${o}"${o === (dev.orientation || 0) ? " selected" : ""}>${o * 90}°</option>`).join("")}</select></label>`;
  const applyPos = () => {
    const x = parseFloat(document.getElementById("pos-x").value);
    const y = parseFloat(document.getElementById("pos-y").value);
    const orientation = parseInt(document.getElementById("pos-rot").value, 10);
    if (Number.isNaN(x) || Number.isNaN(y)) { setStatus(t("insp.badCoords"), "error"); return; }
    moveDevice(dev.id, { x, y, orientation }, t("insp.repositioned", { ref: dev.reference || t("Component") }));
  };
  pos.querySelectorAll("input").forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); applyPos(); } }));
  pos.querySelector("#pos-rot").addEventListener("change", applyPos);
  const moveBtn = mk("button", "qp-btn ix-apply", qpIcon("check"));
  moveBtn.type = "button";
  moveBtn.title = t("insp.apply");
  moveBtn.onclick = applyPos;
  pos.appendChild(moveBtn);
  root.appendChild(pos);
  root.appendChild(mk("p", "ix-hint", esc(t("insp.posHint", { cell: dev.position || t("insp.offGrid") }))));

  // 4. texts, informations, cross-references, counterparts (filled async)
  const extras = mk("div", "ix-extras");
  root.appendChild(extras);
  fillDeviceExtras(extras, dev);

  // 5. terminals and their wires
  const conns = state.conductors.filter((c) => c.device1_id === dev.id || c.device2_id === dev.id);
  root.appendChild(sec(t("insp.terminals", { n: dev.terminals.length })));
  const tl = mk("div", "ix-list");
  for (const tid of dev.terminals) {
    const connected = !state.unconnected.has(`${dev.id}:${tid}`);
    tl.appendChild(mk("div", "ix-row terminal-row",
      `<span class="dot ${connected ? "connected" : "unconnected"}"></span><span class="ix-grow">${esc(t("insp.terminal", { id: tid }))}</span>` +
      `<span class="ix-chip ${connected ? "ok" : ""}">${esc(t(connected ? "insp.connected" : "insp.free"))}</span>`));
  }
  if (!dev.terminals.length) tl.appendChild(mk("div", "ix-row ix-empty", "—"));
  root.appendChild(tl);
  if (conns.length) {
    root.appendChild(sec(t("insp.conns", { n: conns.length })));
    const cl = mk("div", "ix-list");
    for (const c of conns) {
      const mineIs1 = c.device1_id === dev.id;
      const other = mineIs1 ? endLabel(c.device2_id, c.terminal2_id) : endLabel(c.device1_id, c.terminal1_id);
      const r = mk("div", "ix-row terminal-row conn-row",
        `<span class="ix-num">${esc(c.num || "—")}</span>${qpIcon("arrow")}<span class="ix-grow" title="${esc(other)}">${esc(other)}</span>`);
      const x = mk("button", "ix-x", qpIcon("x"));
      x.type = "button";
      x.title = t("ci.delete");
      x.onclick = () => deleteConductor(c.id);
      r.appendChild(x);
      r.onmouseenter = () => { state.selectedConductorId = c.id; renderCanvas(); };
      r.onmouseleave = () => { state.selectedConductorId = null; renderCanvas(); };
      cl.appendChild(r);
    }
    root.appendChild(cl);
  }

  // 6. delete
  root.appendChild(sec(ixText("danger")));
  const del = mk("div", "ix-danger");
  const cascadeLabel = mk("label", "ix-check");
  const cascadeCheckbox = mk("input");
  cascadeCheckbox.type = "checkbox";
  cascadeCheckbox.id = "cascade-checkbox";
  cascadeLabel.append(cascadeCheckbox, t("insp.cascade").trim());
  const deleteBtn = mk("button", "qp-btn danger", `${qpIcon("trash")}<span>${esc(t("insp.delete"))}</span>`);
  deleteBtn.type = "button";
  deleteBtn.onclick = async () => {
    if (!confirm(t("insp.confirmDelete", { ref: dev.reference || dev.id }))) return;
    const result = await callTool("delete_device", { device_id: dev.id, cascade: cascadeCheckbox.checked });
    const ok = await handleToolResult(result, t("insp.deleted"));
    if (ok) {
      state.selectedDeviceId = null; state.selection.clear();
      await refreshDiagram();
    }
  };
  del.append(cascadeLabel, deleteBtn);
  root.appendChild(del);
}

// small drawing of the element's symbol, oriented as on the folio
function inspectorThumb(sym, orientation) {
  const svg = svgEl(NS, "svg", { class: "ix-thumb-svg", "aria-hidden": "true" });
  if (!sym || !sym.primitives || !sym.primitives.length) {
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.innerHTML = '<rect x="5" y="5" width="14" height="14" rx="2" class="ix-thumb-none"/>';
    return svg;
  }
  let b = sym.bbox;
  if (!b) {
    const xs = [], ys = [];
    for (const p of sym.primitives) {
      if (p.pts) p.pts.forEach(([x, y]) => { xs.push(x); ys.push(y); });
      if (p.x1 != null) { xs.push(p.x1, p.x2); ys.push(p.y1, p.y2); }
      if (p.w != null) { xs.push(p.x, p.x + p.w); ys.push(p.y, p.y + p.h); }
    }
    b = xs.length ? { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) } : { x0: -10, y0: -10, x1: 10, y1: 10 };
  }
  const o = orientation % 4;
  const rot = (x, y) => { for (let i = 0; i < o; i++) [x, y] = [-y, x]; return [x, y]; };
  const pts = [[b.x0, b.y0], [b.x1, b.y0], [b.x0, b.y1], [b.x1, b.y1]].map(([x, y]) => rot(x, y));
  const x0 = Math.min(...pts.map((p) => p[0])), y0 = Math.min(...pts.map((p) => p[1]));
  const w = Math.max(...pts.map((p) => p[0])) - x0, h = Math.max(...pts.map((p) => p[1])) - y0;
  const m = Math.max(w, h) * 0.08 + 1;
  svg.setAttribute("viewBox", `${x0 - m} ${y0 - m} ${w + 2 * m} ${h + 2 * m}`);
  const g = svgEl(NS, "g", { class: "ix-thumb-g", transform: `rotate(${o * 90})` });
  drawPrimitives(g, sym.primitives);
  svg.appendChild(g);
  return svg;
}

// ---- connect mode -----------------------------------------------------------

async function handleTerminalPick(deviceId, terminalId) {
  if (state.wirePick) {  // a wire was clicked first: branch this terminal onto it
    const w = state.wirePick;
    state.wirePick = null;
    return branchOntoWire({ deviceId, terminalId }, w.conductorId, w.x, w.y);
  }
  if (!state.connectPick) {
    state.connectPick = { deviceId, terminalId };
    setStatus(t("connect.first"), "");
    renderCanvas();
    return;
  }
  if (state.connectPick.deviceId === deviceId && state.connectPick.terminalId === terminalId) {
    state.connectPick = null;
    setStatus(t("connect.cancel"), "");
    renderCanvas();
    return;
  }
  const a = state.connectPick;
  state.connectPick = null;
  const result = await callTool("connect", {
    terminal_a: { device_id: a.deviceId, terminal_id: a.terminalId },
    terminal_b: { device_id: deviceId, terminal_id: terminalId },
  });
  const ok = await handleToolResult(result, t("connect.created"));
  if (ok) await refreshDiagram();
  else renderCanvas();
}

// ---- add-symbol modal --------------------------------------------------------
// Opened either from a palette tile (entry = a real catalog match: type and
// terminal count are then locked to that symbol's real geometry) or from the
// toolbar's "+ Symbole" button with no argument (manual/advanced path: a
// free-form QET type URI and a manual terminal count, for devices with no
// real-catalog match yet or imported/legacy types).
let pendingCatalogEntry = null;

function openAddModal(entry) {
  pendingCatalogEntry = entry || null;
  document.getElementById("modal-backdrop").hidden = false;
  document.getElementById("modal-add-device").hidden = false;

  const preview = document.getElementById("add-preview");
  const customWrap = document.getElementById("add-type-custom-wrap");
  const termWrap = document.getElementById("add-terminals-wrap");
  if (entry) {
    preview.hidden = false;
    preview.innerHTML = "";
    preview.appendChild(buildCatalogIconSvg("http://www.w3.org/2000/svg", entry));
    const txt = document.createElement("div");
    const label = symbolName(entry);
    txt.innerHTML = `<strong>${esc(label)}</strong><br><span class="hint" style="padding:0">${esc(t("add.nterms", { n: entry.terminals.length }))}</span>`;
    preview.appendChild(txt);
    customWrap.hidden = true;
    termWrap.hidden = true;
  } else {
    preview.hidden = true;
    customWrap.hidden = false;
    termWrap.hidden = false;
  }

  const labelInput = document.getElementById("add-label");
  labelInput.value = "";
  labelInput.focus();
}
function closeAddModal() {
  document.getElementById("modal-backdrop").hidden = true;
  document.getElementById("modal-add-device").hidden = true;
  pendingCatalogEntry = null;
}

// new symbols land inside the grid (not at 0,0 in the margin), in the
// first free cell scanning columns left to right; the user drags them after
function freeSpotForNewDevice() {
  const L = state.layout;
  if (!L) return { x: 100, y: 100 };
  const b = L.border, ins = b.inside;
  const taken = new Set(state.devices.map((d) => `${Math.floor((d.x - ins.x) / b.colsize)}:${Math.floor((d.y - ins.y) / b.rowsize)}`));
  for (let c = 0; c < b.cols; c++) {
    for (let r = 0; r < b.rows; r++) {
      if (!taken.has(`${c}:${r}`)) return { x: snap(ins.x + (c + 0.5) * b.colsize), y: snap(ins.y + (r + 0.5) * b.rowsize) };
    }
  }
  return { x: snap(ins.x + ins.w / 2), y: snap(ins.y + ins.h / 2) };
}

async function confirmAddDevice() {
  const label = document.getElementById("add-label").value.trim();
  let qetType, nTerminals;
  if (pendingCatalogEntry) {
    qetType = "embed://import/" + pendingCatalogEntry.id;
    nTerminals = pendingCatalogEntry.terminals.length;
  } else {
    qetType = document.getElementById("add-type-custom").value.trim();
    nTerminals = parseInt(document.getElementById("add-terminals").value, 10) || 2;
  }
  if (!qetType) { setStatus(t("add.needType"), "error"); return; }
  const entry = pendingCatalogEntry;
  closeAddModal();
  // the symbol is now attached to the mouse: a click on the folio places it
  startPlacement({
    qetType, nTerminals, label,
    name: entry ? symbolName(entry) : qetType.split("/").pop(),
    prims: entry ? entry.primitives : null,
    terminals: entry ? entry.terminals : [],
  });
}

// ---- DRC / BOM / History side panels -----------------------------------------

function switchPanel(name) {
  document.querySelectorAll(".panel-tab").forEach((b) => b.classList.toggle("active", b.dataset.panel === name));
  document.querySelectorAll(".panel-content").forEach((p) => p.classList.toggle("active", p.id === `panel-${name}`));
}

async function runDrc() {
  const panel = document.getElementById("panel-drc");
  const { findings } = await collectDrc();
  panel.innerHTML = "";
  if (findings.length === 0) {
    panel.innerHTML = `<p class="hint">${esc(t("drc.none"))}</p>`;
  } else {
    for (const f of findings) {
      const sev = f.severity === "error" ? "error" : (f.severity === "info" ? "info" : "warning");
      const el = findingEl(f, sev === "info" ? "warning" : sev);
      el.classList.add("clickable");
      el.title = "Cliquer pour aller à l'élément concerné";
      // targets are rebuilt after every change: resolve the index when clicked,
      // and never act on a finding of a project that is no longer open
      const pid = state.projectId;
      const targetIndex = (id) => state.drcTargets.findIndex((x) => (x.finding === f || x.finding.rule_id === f.rule_id) &&
        (id ? x.id === id : x.finding === f || (f.entities || []).includes(x.id)));
      el.onclick = () => {
        if (state.projectId !== pid) return;
        const first = targetIndex(null);
        return first >= 0 ? locateTarget(first) : goToEntity(f.entities && f.entities[0]);
      };
      const pills = document.createElement("div");
      pills.className = "locate-pills";
      state.drcTargets.forEach((tg, i) => {
        if (tg.finding !== f) return;
        const b = document.createElement("button");
        b.className = `locate-pill sev-${sev}`;
        b.innerHTML = `${LOCATE_ICON}<span>${esc(tg.pill)}</span>`;
        b.title = `Aller à ${tg.ref} (${tg.pill.replace(" · ", ", ")})`;
        b.onclick = (e) => { e.stopPropagation(); if (state.projectId !== pid) return; const j = targetIndex(tg.id); if (j >= 0) locateTarget(j); };
        pills.appendChild(b);
      });
      if (pills.childNodes.length) el.appendChild(pills);
      if (f.suggested_fix) {
        const fix = document.createElement("button");
        fix.className = "fix-btn";
        fix.textContent = "Corriger";
        fix.title = `${f.suggested_fix.tool} ${JSON.stringify(f.suggested_fix.params)}`;
        fix.onclick = async (e) => { e.stopPropagation(); if (state.projectId !== pid) return; await applyDrcFix(f); };
        el.appendChild(fix);
      }
      panel.appendChild(el);
    }
  }
  switchPanel("drc");
}

async function showBom() {
  // QET "format as bill of materials": grouped by manufacturer + reference
  const result = await callTool("get_bom", { group_by: "part" });
  const panel = document.getElementById("panel-bom");
  const rows = result.data || [];
  panel.innerHTML = table(
    [t("bom.manufacturer"), t("bom.ref"), t("bom.designation"), t("bom.qty"), t("bom.labels")],
    rows.map((r) => [r.manufacturer, r.manufacturer_reference || t("bom.noref"), r.designation || r.symbol, r.quantity, (r.labels || []).join(", ")])
  );
  switchPanel("bom");
}

// ---- QElectroTech feature panel --------------------------------------------

function esc(v) {
  return String(v == null ? "" : v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

function table(headers, rows) {
  if (!rows.length) return `<p class="hint">${esc(t("table.empty"))}</p>`;
  return `<table class="bom-table"><thead><tr>${headers.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows
    .map((r) => `<tr>${r.map((c) => `<td>${esc(c)}</td>`).join("")}</tr>`)
    .join("")}</tbody></table>`;
}

function updateSvgLink() {
  const a = document.getElementById("btn-svg");
  if (state.projectId && state.diagramId) {
    a.href = `/projects/${state.projectId}/export?format=svg&diagram_id=${encodeURIComponent(state.diagramId)}`;
  }
}

async function showQet(what) {
  const out = document.getElementById("qet-output");
  if (!state.projectId) return;
  let r;
  if (what === "xrefs") {
    r = await callTool("get_xrefs", {});
    out.innerHTML = table(
      [t("qx.master"), t("qx.type"), t("qx.position"), t("qx.contacts")],
      (r.data || []).map((m) => [m.label, m.master_type, m.position,
        m.slaves.map((s) => `${s.position} ${s.state}`).join(" · ") || "—"])
    );
  } else if (what === "reports") {
    r = await callTool("get_folio_reports", {});
    out.innerHTML = table([t("qr.report"), t("qx.position"), t("qr.to"), t("qr.function")],
      (r.data || []).map((x) => [x.kind === "next_report" ? t("qr.next") : t("qr.prev"), x.position, x.report_text || t("qr.unlinked"), x.function]));
  } else if (what === "wiring") {
    r = await callTool("get_wiring_list", { diagram_id: state.diagramId });
    out.innerHTML = table([t("qw.wire"), t("qw.from"), t("qw.to"), t("qw.section"), t("qw.cable")],
      (r.data || []).map((w) => [w.wire_number, `${w.from_label}:${w.from_terminal}`, `${w.to_label}:${w.to_terminal}`, w.conductor_section, w.cable]));
  } else if (what === "strips") {
    r = await callTool("get_terminal_strips", {});
    out.innerHTML = (r.data || []).map((s) => `<h4>${esc(t("qs.header", { strip: s.strip, n: s.terminal_count, free: s.unconnected_count }))} <button class="ex-btn" data-renum="${esc(s.strip)}" title="Renuméroter ${esc(s.strip)}:1, :2… dans l'ordre du schéma">Renuméroter</button></h4>` +
      table([t("qs.terminal"), t("qs.type"), t("qs.sideA"), t("qs.sideB")], s.terminals.map((t) => [t.number || t.label, t.type,
        ...[0, 1].map((i) => (t.sides[i] ? t.sides[i].connections.map((c) => `${c.wire_number || "?"} → ${c.to_label}:${c.to_terminal}`).join(", ") : ""))]))
    ).join("") || `<p class="hint">${esc(t("qs.none"))}</p>`;
    out.querySelectorAll("[data-renum]").forEach((b) => b.onclick = async () => {
      const rr = await callTool("renumber_terminal_strip", { strip: b.dataset.renum });
      if (await handleToolResult(rr, `Bornier ${b.dataset.renum} renuméroté (${(rr.data && rr.data.renamed.length) || 0}).`)) { await refreshDiagram(); showQet("strips"); }
    });
  } else if (what === "potentials") {
    r = await callTool("list_potentials", { diagram_id: state.diagramId });
    out.innerHTML = table([t("qp.potential"), t("qp.num"), t("qp.wires"), t("qp.folios"), t("qp.consistent")],
      (r.data || []).map((p) => [p.id, [].concat(p.properties.num).join(" / "), p.conductor_count, p.diagram_ids.join(", "), p.consistent ? t("yes") : t("no")]));
  } else if (what === "folio") {
    r = await callTool("get_folio", { diagram_id: state.diagramId });
    const f = r.data || { fields: {} };
    out.innerHTML = table([t("qf.field"), t("qf.value")], [[t("qf.title"), f.title], [t("qf.folio"), f.folio_label],
      ...Object.entries(f.fields || {}), ...Object.entries(f.custom_fields || {})]);
  } else if (what === "tree") {
    // IEC 81346 tree: "=" plant -> "+" location -> devices; a click opens the device
    r = await callTool("get_function_location_tree", {});
    const plants = (r.data && r.data.plants) || [];
    const fl = (v) => (v === "(sans installation)" ? t("qt.noplant") : v === "(sans localisation)" ? t("qt.noloc") : v);
    out.innerHTML = plants.length ? plants.map((p) => `<details class="fl-node" open><summary><span class="fl-code fl-plant">${esc(fl(p.plant))}</span></summary>` +
      p.locations.map((l) => `<details class="fl-node" open><summary><span class="fl-code fl-loc">${esc(fl(l.location))}</span><span class="fl-count">${l.devices.length}</span></summary><ul class="fl-devs">` +
        l.devices.map((d) => `<li><button type="button" class="fl-dev" data-dev="${esc(d.device_id)}" title="${esc(t("qt.goto"))}"><strong>${esc(d.reference || "?")}</strong>` +
          `<span>${esc(d.function || "")}</span><em>${esc(t("qt.folio", { f: d.folio }))}</em></button></li>`).join("") + "</ul></details>").join("") + "</details>").join("")
      : `<p class="hint">${esc(t("qt.none"))}</p>`;
    out.querySelectorAll("[data-dev]").forEach((b) => { b.onclick = () => goToEntity(b.dataset.dev); });
  }
  if (r && !r.ok) setStatus(errorText(r), "error");
}

async function qetSearch(replace) {
  const q = document.getElementById("qet-search-q").value;
  const rep = document.getElementById("qet-search-r").value;
  const out = document.getElementById("qet-output");
  if (!q) return;
  if (replace) {
    const r = await callTool("search_replace", { query: q, replacement: rep });
    if (await handleToolResult(r, t("replaced", { n: (r.data && r.data.replaced) || 0 }))) await refreshDiagram();
    return;
  }
  const r = await callTool("search", { query: q });
  const hits = r.data || [];
  out.innerHTML = table([t("qsr.object"), t("qsr.field"), t("qsr.value"), t("qsr.folio")], hits.map((h) => [h.reference || h.entity, h.field, h.value, h.diagram_id]));
  // "Atteindre un élément": each result row jumps to what it found
  out.querySelectorAll("tbody tr").forEach((tr, i) => {
    tr.classList.add("clickable");
    tr.title = "Aller à cet élément";
    tr.onclick = () => goToHit(hits[i]);
  });
}

async function qetAutonum(kind) {
  const r = kind === "element"
    ? await callTool("autonumber_devices", { formula: "%prefix%sequ_1", only_unlabeled: true })
    : await callTool("autonumber_conductors", { formula: "%f%seqt_1" });
  const n = r.data ? (r.data.renamed || r.data.numbered || []).length : 0;
  if (await handleToolResult(r, t("autonum.done", { n }))) await refreshDiagram();
}

async function showHistory() {
  const result = await getJSON(`/projects/${state.projectId}/history`);
  const panel = document.getElementById("panel-history");
  panel.innerHTML = "";
  const history = (result.data && result.data.history) || [];
  for (const h of history) {
    const row = document.createElement("div");
    row.className = "history-row";
    const when = new Date(h.created_at * 1000).toLocaleString(currentLocale());
    const tool = h.command ? h.command.tool_name : t("hist.import");
    const st = t("hist.st." + h.status);
    row.innerHTML = `<div><strong>${esc(tool)}</strong> — <span class="status-${esc(h.status)}">${esc(st.startsWith("hist.st.") ? h.status : st)}</span></div><div>${esc(when)}</div>`;
    if (h.status === "committed") {
      const btn = document.createElement("button");
      btn.textContent = t("hist.rollback");
      btn.style.marginTop = "4px";
      btn.onclick = async () => {
        const rbResult = await postJSON(`/projects/${state.projectId}/tools/rollback_change`, {
          params: { revision_id: h.revision_id },
        });
        if (rbResult.ok) {
          setStatus(t("hist.rolledBack"), "ok");
          await afterFolioChange();
          await showHistory();
        } else {
          setStatus(errorText(rbResult), "error");
        }
      };
      row.appendChild(btn);
    }
    panel.appendChild(row);
  }
  switchPanel("history");
}

// ---- wiring up the static UI ------------------------------------------------

document.getElementById("file-input").addEventListener("change", (e) => {
  if (e.target.files[0]) importFile(e.target.files[0]);
});

document.getElementById("project-select").addEventListener("change", (e) => openProject(e.target.value));

document.querySelectorAll(".mode-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.mode === "add") {
      openAddModal();
      return;
    }
    setMode(btn.dataset.mode);
  });
});

document.getElementById("palette-search").addEventListener("input", (e) => renderSymbolPalette(e.target.value));
document.getElementById("add-cancel").addEventListener("click", closeAddModal);
document.getElementById("add-confirm").addEventListener("click", confirmAddDevice);

document.getElementById("btn-drc").addEventListener("click", runDrc);
document.getElementById("btn-bom").addEventListener("click", showBom);
document.getElementById("btn-history").addEventListener("click", showHistory);

document.querySelectorAll("[data-qet]").forEach((btn) => btn.addEventListener("click", () => showQet(btn.dataset.qet)));
document.getElementById("qet-search-go").addEventListener("click", () => qetSearch(false));
document.getElementById("qet-replace-go").addEventListener("click", () => qetSearch(true));
document.getElementById("qet-autonum-el").addEventListener("click", () => openNumberingPanel("element"));
document.getElementById("qet-autonum-cond").addEventListener("click", () => openNumberingPanel("conductor"));
document.getElementById("csv-export").addEventListener("change", (e) => {
  if (e.target.value && state.projectId) window.open(`/projects/${state.projectId}/export?format=${e.target.value}`, "_blank");
  e.target.value = "";
});

document.querySelectorAll(".panel-tab").forEach((btn) => {
  btn.addEventListener("click", () => switchPanel(btn.dataset.panel));
});

// =====================================================================
// QElectroTech editor feature batch (see FEATURES_QET.md, "Interface")
// Every action below is ONE call to a pipeline tool -- the page never
// changes the model itself; major actions come back pending_approval.
// =====================================================================

state.view = null;            // zoom/pan viewBox {x,y,w,h}; null = fit the folio
state.fitBox = null;
state.showGrid = true;
state.clipboard = null;       // fragment from copy_devices
state.selectedAnnotation = null; // {kind: "text"|"shape", id}
state.lastMouse = null;       // last cursor position in folio coordinates
state.nudge = null;           // pending arrow-key move

const INFO_FIELDS = [
  ["function", "Fonction"], ["location", "Localisation (+)"], ["plant", "Installation (=)"], ["comment", "Commentaire"],
  ["designation", "Désignation"], ["description", "Description"], ["manufacturer", "Fabricant"],
  ["manufacturer_reference", "Référence fabricant"], ["supplier", "Fournisseur"], ["quantity", "Quantité"], ["unity", "Unité"],
];

function typing(evt) {
  const tag = (evt.target && evt.target.tagName) || "";
  return ["INPUT", "TEXTAREA", "SELECT"].includes(tag) || (evt.target && evt.target.isContentEditable);
}

// ---- modes: selection / connect / text / shapes ------------------------------

function setMode(mode) {
  state.mode = mode;
  state.connectPick = null;
  document.querySelectorAll(".mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
  const shapeSel = document.getElementById("shape-mode");
  if (shapeSel) {
    shapeSel.classList.toggle("active", mode.startsWith("shape:"));
    if (!mode.startsWith("shape:")) shapeSel.value = "";
  }
  const msg = {
    select: t("mode.select"),
    connect: t("mode.connect"),
    text: "Mode texte : cliquez sur le folio à l'endroit du texte.",
  }[mode] || "Mode forme : cliquez-glissez sur le folio pour tracer la forme.";
  setStatus(msg, "");
  renderCanvas();
}

// ---- texts & shapes on the canvas ---------------------------------------------

function drawAnnotations(svg, L) {
  const g = svgEl(NS, "g", { class: "annotations" });
  for (const sh of L.shapes || []) {
    const sel = state.selectedAnnotation && state.selectedAnnotation.id === sh.id;
    const attrs = { class: "shape" + (sel ? " selected" : ""), stroke: sh.color || "#000", "stroke-width": sh.width || 1, fill: "none", "data-id": sh.id };
    let el, hit;
    const x = Math.min(sh.x1, sh.x2), y = Math.min(sh.y1, sh.y2), w = Math.abs(sh.x2 - sh.x1), h = Math.abs(sh.y2 - sh.y1);
    if (sh.type === "Line") {
      el = svgEl(NS, "line", { ...attrs, x1: sh.x1, y1: sh.y1, x2: sh.x2, y2: sh.y2 });
      hit = svgEl(NS, "line", { class: "shape-hit", x1: sh.x1, y1: sh.y1, x2: sh.x2, y2: sh.y2 });
    } else if (sh.type === "Ellipse") {
      el = svgEl(NS, "ellipse", { ...attrs, cx: x + w / 2, cy: y + h / 2, rx: w / 2, ry: h / 2 });
      hit = svgEl(NS, "ellipse", { class: "shape-hit", cx: x + w / 2, cy: y + h / 2, rx: w / 2, ry: h / 2 });
    } else {
      el = svgEl(NS, "rect", { ...attrs, x, y, width: w, height: h });
      hit = svgEl(NS, "rect", { class: "shape-hit", x, y, width: w, height: h });
    }
    const grp = svgEl(NS, "g", { class: "annotation-item" });
    grp.append(el, hit);
    grp.addEventListener("pointerdown", (e) => startAnnotationDrag(e, { kind: "shape", id: sh.id, data: sh }, grp));
    g.appendChild(grp);
  }
  for (const t of L.texts || []) {
    const sel = state.selectedAnnotation && state.selectedAnnotation.id === t.id;
    const grp = svgEl(NS, "g", { class: "annotation-item" });
    const lines = String(t.text || "").split("\n");
    lines.forEach((line, i) => {
      const el = svgEl(NS, "text", { class: "free-text" + (sel ? " selected" : ""), x: t.x, y: t.y + t.size * (i + 1), "font-size": t.size });
      el.textContent = line;
      grp.appendChild(el);
    });
    grp.addEventListener("pointerdown", (e) => startAnnotationDrag(e, { kind: "text", id: t.id, data: t }, grp));
    grp.addEventListener("dblclick", (e) => { e.stopPropagation(); selectAnnotation({ kind: "text", id: t.id, data: t }); });
    g.appendChild(grp);
  }
  svg.appendChild(g);
}

function selectAnnotation(ann) {
  state.selectedAnnotation = ann;
  state.selection = new Set();
  state.selectedDeviceId = null;
  state.selectedConductorId = null;
  renderDeviceList();
  renderCanvas();
  renderAnnotationInspector(ann);
  switchPanel("inspector");
}

function startAnnotationDrag(evt, ann, grp) {
  if (state.mode !== "select" || evt.button !== 0) return;
  evt.preventDefault();
  evt.stopPropagation();
  const p0 = svgPoint(evt);
  let dx = 0, dy = 0, moved = false;
  const move = (e) => {
    const p = svgPoint(e);
    dx = snap(p.x - p0.x);
    dy = snap(p.y - p0.y);
    moved = moved || dx !== 0 || dy !== 0;
    grp.setAttribute("transform", `translate(${dx},${dy})`);
  };
  const up = async () => {
    window.removeEventListener("pointermove", move);
    if (!moved) { selectAnnotation(ann); return; }
    const d = ann.data;
    const r = ann.kind === "text"
      ? await callTool("update_text", { text_id: ann.id, x: d.x + dx, y: d.y + dy })
      : await callTool("update_shape", { shape_id: ann.id, x1: d.x1 + dx, y1: d.y1 + dy, x2: d.x2 + dx, y2: d.y2 + dy });
    await handleToolResult(r, ann.kind === "text" ? "Texte déplacé." : "Forme déplacée.");
    state.selectedAnnotation = { kind: ann.kind, id: ann.id };
    await refreshDiagram();
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up, { once: true });
}

function renderAnnotationInspector(ann) {
  const panel = document.getElementById("panel-inspector");
  const L = state.layout || {};
  const data = ann.kind === "text" ? (L.texts || []).find((t) => t.id === ann.id) : (L.shapes || []).find((s) => s.id === ann.id);
  if (!data) { panel.innerHTML = '<p class="hint">Élément introuvable.</p>'; return; }
  if (ann.kind === "text") {
    panel.innerHTML = `<div class="inspector-field"><label>Texte libre</label><textarea id="ann-text" rows="3">${esc(data.text)}</textarea></div>
      <div class="inspector-field"><div class="pos-grid"><span>Taille</span><input type="number" id="ann-size" min="4" max="72" value="${data.size}">
      <span>X</span><input type="number" id="ann-x" step="10" value="${data.x}"><span>Y</span><input type="number" id="ann-y" step="10" value="${data.y}"></div></div>`;
  } else {
    panel.innerHTML = `<div class="inspector-field"><label>Forme : ${esc(data.type)}</label><div class="pos-grid">
      <span>X1</span><input type="number" id="ann-x1" step="10" value="${data.x1}"><span>Y1</span><input type="number" id="ann-y1" step="10" value="${data.y1}">
      <span>X2</span><input type="number" id="ann-x2" step="10" value="${data.x2}"><span>Y2</span><input type="number" id="ann-y2" step="10" value="${data.y2}">
      <span>Couleur</span><input type="color" id="ann-color" value="${esc(data.color || "#000000")}">
      <span>Épaisseur</span><input type="number" id="ann-width" min="0.2" max="20" step="0.2" value="${data.width}"></div></div>`;
  }
  const save = document.createElement("button");
  save.className = "primary";
  save.textContent = "Enregistrer";
  save.onclick = async () => {
    const num = (id) => parseFloat(document.getElementById(id).value);
    const r = ann.kind === "text"
      ? await callTool("update_text", { text_id: ann.id, text: document.getElementById("ann-text").value, size: num("ann-size"), x: num("ann-x"), y: num("ann-y") })
      : await callTool("update_shape", { shape_id: ann.id, x1: num("ann-x1"), y1: num("ann-y1"), x2: num("ann-x2"), y2: num("ann-y2"),
          color: document.getElementById("ann-color").value, width: num("ann-width") });
    if (await handleToolResult(r, "Enregistré.")) await refreshDiagram();
  };
  const del = document.createElement("button");
  del.className = "danger";
  del.style.marginLeft = "6px";
  del.textContent = "Supprimer (Suppr)";
  del.onclick = () => deleteAnnotation(ann);
  panel.append(save, del);
}

async function deleteAnnotation(ann) {
  const r = ann.kind === "text" ? await callTool("delete_text", { text_id: ann.id }) : await callTool("delete_shape", { shape_id: ann.id });
  if (await handleToolResult(r, ann.kind === "text" ? "Texte supprimé." : "Forme supprimée.")) {
    state.selectedAnnotation = null;
    document.getElementById("panel-inspector").innerHTML = '<p class="hint">Sélectionnez un composant ou un fil sur le schéma.</p>';
    await refreshDiagram();
  }
}

// insertion modes (text / shapes) on the canvas
(function installInsertion() {
  const svg = document.getElementById("canvas");
  svg.addEventListener("pointerdown", (evt) => {
    if (evt.button !== 0 || !state.projectId || !(state.mode === "text" || state.mode.startsWith("shape:"))) return;
    evt.preventDefault();
    const p = svgPoint(evt);
    const x0 = snap(p.x), y0 = snap(p.y);
    if (state.mode === "text") {
      const text = prompt("Texte à placer :", "");
      setMode("select");
      if (!text) return;
      callTool("add_text", { diagram_id: state.diagramId, x: x0, y: y0, text, size: 9 })
        .then((r) => handleToolResult(r, "Texte ajouté.")).then(refreshDiagram);
      return;
    }
    const type = state.mode.split(":")[1];
    const ghost = svgEl(NS, type === "Line" ? "line" : type === "Ellipse" ? "ellipse" : "rect", { class: "shape-ghost" });
    svg.appendChild(ghost);
    let x1 = x0, y1 = y0;
    const draw = () => {
      const x = Math.min(x0, x1), y = Math.min(y0, y1), w = Math.abs(x1 - x0), h = Math.abs(y1 - y0);
      if (type === "Line") { ghost.setAttribute("x1", x0); ghost.setAttribute("y1", y0); ghost.setAttribute("x2", x1); ghost.setAttribute("y2", y1); }
      else if (type === "Ellipse") { ghost.setAttribute("cx", x + w / 2); ghost.setAttribute("cy", y + h / 2); ghost.setAttribute("rx", w / 2); ghost.setAttribute("ry", h / 2); }
      else { ghost.setAttribute("x", x); ghost.setAttribute("y", y); ghost.setAttribute("width", w); ghost.setAttribute("height", h); }
    };
    const move = (e) => { const q = svgPoint(e); x1 = snap(q.x); y1 = snap(q.y); draw(); };
    const up = async () => {
      window.removeEventListener("pointermove", move);
      ghost.remove();
      setMode("select");
      if (Math.abs(x1 - x0) < 5 && Math.abs(y1 - y0) < 5) { setStatus("Forme trop petite : cliquez-glissez pour la tracer.", "warn"); return; }
      const r = await callTool("add_shape", { diagram_id: state.diagramId, type, x1: x0, y1: y0, x2: x1, y2: y1 });
      if (await handleToolResult(r, "Forme ajoutée.")) await refreshDiagram();
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
  });
})();

// ---- zoom & pan ------------------------------------------------------------------

function currentBox() {
  return state.view || state.fitBox || { x: 0, y: 0, w: 1050, h: 720 };
}

function zoomAt(factor, cx, cy) {
  const b = currentBox();
  const w = Math.min(20000, Math.max(60, b.w / factor)), h = b.h * (w / b.w);
  if (cx == null) { cx = b.x + b.w / 2; cy = b.y + b.h / 2; }
  state.view = { x: cx - (cx - b.x) * (w / b.w), y: cy - (cy - b.y) * (h / b.h), w, h };
  renderCanvas();
  updateZoomLabel();
}

function zoomFit() { state.view = null; renderCanvas(); updateZoomLabel(); }

function zoomContent() {
  const pts = state.devices.map((d) => [d.x, d.y]);
  for (const t of (state.layout && state.layout.texts) || []) pts.push([t.x, t.y]);
  for (const s of (state.layout && state.layout.shapes) || []) pts.push([s.x1, s.y1], [s.x2, s.y2]);
  if (!pts.length) return zoomFit();
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const x0 = Math.min(...xs) - 60, y0 = Math.min(...ys) - 60, x1 = Math.max(...xs) + 80, y1 = Math.max(...ys) + 60;
  state.view = { x: x0, y: y0, w: Math.max(120, x1 - x0), h: Math.max(90, y1 - y0) };
  renderCanvas();
  updateZoomLabel();
}

function zoomReal() {
  const svg = document.getElementById("canvas");
  const b = currentBox();
  const w = svg.clientWidth || 1000, h = svg.clientHeight || 700;
  state.view = { x: b.x + b.w / 2 - w / 2, y: b.y + b.h / 2 - h / 2, w, h };
  renderCanvas();
  updateZoomLabel();
}

function updateZoomLabel() {
  const el = document.getElementById("zoom-label");
  const svg = document.getElementById("canvas");
  if (!el || !svg) return;
  const b = currentBox();
  const scale = Math.min((svg.clientWidth || 1) / b.w, (svg.clientHeight || 1) / b.h);
  el.textContent = `${Math.round(scale * 100)} %`;
}

function centerOn(x, y) {
  if (!state.view) return;  // fit mode shows the whole folio already
  state.view = { ...state.view, x: x - state.view.w / 2, y: y - state.view.h / 2 };
  renderCanvas();
}

(function installZoomPan() {
  const svg = document.getElementById("canvas");
  svg.addEventListener("wheel", (evt) => {
    if (!state.projectId) return;
    evt.preventDefault();
    if (evt.ctrlKey || evt.metaKey) {
      const p = svgPoint(evt);
      zoomAt(evt.deltaY < 0 ? 1.2 : 1 / 1.2, p.x, p.y);
      return;
    }
    const b = { ...currentBox() };
    const k = b.w / (svg.clientWidth || 1000);
    if (evt.shiftKey) b.x += evt.deltaY * k; else { b.x += evt.deltaX * k; b.y += evt.deltaY * k; }
    state.view = b;
    renderCanvas();
  }, { passive: false });
  // middle button (or Alt + left button) drags the view
  svg.addEventListener("pointerdown", (evt) => {
    if (!(evt.button === 1 || (evt.button === 0 && evt.altKey))) return;
    evt.preventDefault();
    evt.stopPropagation();
    const start = { cx: evt.clientX, cy: evt.clientY, b: { ...currentBox() } };
    const k = start.b.w / (svg.clientWidth || 1000);
    svg.classList.add("panning");
    const move = (e) => {
      state.view = { ...start.b, x: start.b.x - (e.clientX - start.cx) * k, y: start.b.y - (e.clientY - start.cy) * k };
      renderCanvas();
    };
    const up = () => { window.removeEventListener("pointermove", move); svg.classList.remove("panning"); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up, { once: true });
  }, true);
  // cursor position: grid cell + coordinates (QET status bar)
  svg.addEventListener("mousemove", (evt) => {
    const p = svgPoint(evt);
    state.lastMouse = { x: snap(p.x), y: snap(p.y), at: Date.now() };
    const el = document.getElementById("coords");
    if (!el) return;
    el.textContent = `${cellAt(p.x, p.y) || "hors grille"} · x=${Math.round(p.x)} y=${Math.round(p.y)}`;
  });
  svg.addEventListener("mouseleave", () => { state.lastMouse = null; });
  window.addEventListener("resize", updateZoomLabel);
})();

function cellAt(x, y) {
  const L = state.layout;
  if (!L) return null;
  const b = L.border, ins = b.inside;
  if (x < ins.x || y < ins.y || x >= ins.x + ins.w || y >= ins.y + ins.h) return null;
  const col = Math.max(1, Math.ceil((x - ins.x) / b.colsize));
  let row = Math.max(1, Math.ceil((y - ins.y) / b.rowsize));
  let letters = "";
  while (row > 0) { const r = (row - 1) % 26; letters = String.fromCharCode(65 + r) + letters; row = Math.floor((row - 1) / 26); }
  return `${letters}${col}`;
}

// ---- undo / redo -----------------------------------------------------------------

async function undoRedo(dir) {
  if (!state.projectId) return;
  const r = await postJSON(`/projects/${state.projectId}/tools/${dir}`, { params: {} });
  if (!r.ok) { setStatus(errorText(r), "warn"); updateNavButtons(); return; }
  setStatus(dir === "undo" ? "Modification annulée." : "Modification rétablie.", "ok");
  clearPendingBanner();
  await afterFolioChange();
}

async function updateNavButtons() {
  if (!state.projectId) return;
  const r = await postJSON(`/projects/${state.projectId}/tools/get_nav_state`, { params: {} });
  const d = (r && r.data) || {};
  const u = document.getElementById("btn-undo"), rd = document.getElementById("btn-redo");
  if (u) { u.disabled = !d.can_undo; u.title = `Annuler (Ctrl+Z) — ${d.can_undo || 0} étape(s)`; }
  if (rd) { rd.disabled = !d.can_redo; rd.title = `Rétablir (Ctrl+Y) — ${d.can_redo || 0} étape(s)`; }
}

// ---- clipboard: copy / cut / paste (also across folios and projects) ------------------

async function copySelection(cut) {
  const ids = [...state.selection];
  if (!ids.length) { setStatus("Rien de sélectionné à copier.", "warn"); return; }
  const r = await callTool("copy_devices", { device_ids: ids });
  if (!r.ok) { setStatus(errorText(r), "error"); return; }
  state.clipboard = r.data;
  try { localStorage.setItem("electra.clipboard", JSON.stringify(r.data)); } catch (e) { /* private mode */ }
  if (!cut) { setStatus(`${ids.length} composant(s) copié(s) — Ctrl+V pour coller (autre folio ou autre projet possible).`, "ok"); return; }
  const d = await callTool("delete_devices", { device_ids: ids, cascade: true });
  const ok = await handleToolResult(d, `${ids.length} composant(s) coupé(s) — Ctrl+V pour coller.`);
  if (ok) { state.selection.clear(); state.selectedDeviceId = null; }
  if (d.status === "pending_approval") setStatus("Couper : confirmez la suppression dans le bandeau, puis Ctrl+V pour coller.", "warn");
  await refreshDiagram();
}

async function pasteClipboard() {
  let frag = state.clipboard;
  if (!frag) { try { frag = JSON.parse(localStorage.getItem("electra.clipboard") || "null"); } catch (e) { frag = null; } }
  if (!frag || !state.diagramId) { setStatus("Presse-papiers vide (Ctrl+C sur une sélection d'abord).", "warn"); return; }
  const recent = state.lastMouse && Date.now() - state.lastMouse.at < 60000;
  const params = recent ? { diagram_id: state.diagramId, fragment: frag, x: state.lastMouse.x, y: state.lastMouse.y }
                        : { diagram_id: state.diagramId, fragment: frag, dx: 40, dy: 40 };
  const r = await callTool("paste_devices", params);
  const ok = await handleToolResult(r, `${(r.data && r.data.created.length) || 0} composant(s) collé(s)` +
    (r.data && r.data.imported_types && r.data.imported_types.length ? ` (${r.data.imported_types.length} symbole(s) importé(s))` : "") + ".");
  if (ok && r.data) {
    state.selection = new Set(r.data.created.map((d) => d.id));
    state.selectedDeviceId = [...state.selection].pop() || null;
  }
  await refreshDiagram();
}

// ---- arrows, alignment, group rotation ---------------------------------------------

function nudgeSelection(dx, dy) {
  const devs = state.devices.filter((d) => state.selection.has(d.id));
  if (!devs.length) return;
  if (!state.nudge) state.nudge = { start: new Map(devs.map((d) => [d.id, { x: d.x, y: d.y }])), timer: null };
  for (const d of devs) { d.x += dx; d.y += dy; }
  renderCanvas();
  clearTimeout(state.nudge.timer);
  const pid = state.projectId;  // the move belongs to this project, even if another one is opened meanwhile
  state.nudge.timer = setTimeout(async () => {
    const moves = devs.map((d) => ({ device_id: d.id, x: d.x, y: d.y }));
    state.nudge = null;
    if (state.projectId !== pid) { await postJSON(`/projects/${pid}/tools/move_devices`, { params: { moves } }); return; }
    const r = await callTool("move_devices", { moves });
    await handleToolResult(r, `${moves.length} composant(s) déplacé(s).`);
    await refreshDiagram();
  }, 450);
}

async function applyMoves(moves, message) {
  if (!moves.length) return;
  const r = await callTool("move_devices", { moves });
  await handleToolResult(r, message);
  await refreshDiagram();
}

function alignSelection(how) {
  const devs = state.devices.filter((d) => state.selection.has(d.id));
  if (devs.length < (how === "grid" ? 1 : 2)) { setStatus("Sélectionnez au moins deux composants.", "warn"); return; }
  const xs = devs.map((d) => d.x), ys = devs.map((d) => d.y);
  const avg = (a) => snap(a.reduce((s, v) => s + v, 0) / a.length);
  const target = { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys), vcenter: avg(xs), hcenter: avg(ys) };
  const moves = devs.map((d) => {
    const m = { device_id: d.id, x: d.x, y: d.y };
    if (how === "left" || how === "right" || how === "vcenter") m.x = target[how];
    if (how === "top" || how === "bottom" || how === "hcenter") m.y = target[how];
    if (how === "grid") { m.x = snap(d.x); m.y = snap(d.y); }
    return m;
  }).filter((m) => { const d = devs.find((x) => x.id === m.device_id); return m.x !== d.x || m.y !== d.y; });
  if (!moves.length) { setStatus("La sélection est déjà alignée.", ""); return; }
  applyMoves(moves, "Sélection alignée.");
}

function rotateSelection() {
  const devs = state.devices.filter((d) => state.selection.has(d.id));
  if (!devs.length) return;
  const cx = snap(devs.reduce((s, d) => s + d.x, 0) / devs.length), cy = snap(devs.reduce((s, d) => s + d.y, 0) / devs.length);
  applyMoves(devs.map((d) => ({ device_id: d.id, x: snap(cx - (d.y - cy)), y: snap(cy + (d.x - cx)), orientation: ((d.orientation || 0) + 1) % 4 })),
    devs.length > 1 ? "Groupe pivoté." : "Composant pivoté.");
}

function invertSelection() {
  setSelection(state.devices.filter((d) => !state.selection.has(d.id)).map((d) => d.id));
}

function appendSelectionTools(panel) {
  const AL = [["left", "alL", "Aligner à gauche", "Gauche"], ["right", "alR", "Aligner à droite", "Droite"],
    ["top", "alT", "Aligner en haut", "Haut"], ["bottom", "alB", "Aligner en bas", "Bas"],
    ["vcenter", "alV", "Même colonne (centrer verticalement)", "Centrer V"], ["hcenter", "alH", "Même ligne (centrer horizontalement)", "Centrer H"],
    ["grid", "alG", "Aligner sur la grille", "Grille"], ["rotate", "rotate", "Pivoter le groupe de 90°", "Pivoter"]];
  const sec = document.createElement("div");
  sec.className = "qp-sec";
  sec.textContent = (typeof ixText === "function" && ixText("align")) || "Aligner / pivoter";
  const grid = document.createElement("div");
  grid.className = "ix-align";
  grid.innerHTML = AL.map(([k, ic, tip, lab]) =>
    `<button type="button" class="qp-btn ix-al" data-al="${k}" title="${esc((typeof ixText === "function" && ixText("al_" + k + "_tip")) || tip)}">` +
    `${qpIcon(ic)}<span>${esc((typeof ixText === "function" && ixText("al_" + k)) || lab)}</span></button>`).join("");
  grid.querySelectorAll("[data-al]").forEach((b) => b.onclick = () => (b.dataset.al === "rotate" ? rotateSelection() : alignSelection(b.dataset.al)));
  panel.append(sec, grid);
}

// ---- keyboard (QET shortcuts) --------------------------------------------------------

document.addEventListener("keydown", (evt) => {
  if (typing(evt) || !state.projectId || editorShortcutsBlocked()) return;
  const k = evt.key.toLowerCase();
  const mod = evt.ctrlKey || evt.metaKey;
  if (mod && (k === "z" && !evt.shiftKey)) { evt.preventDefault(); undoRedo("undo"); return; }
  if (mod && (k === "y" || (k === "z" && evt.shiftKey))) { evt.preventDefault(); undoRedo("redo"); return; }
  if (mod && k === "c" && state.selection.size) { evt.preventDefault(); copySelection(false); return; }
  if (mod && k === "x" && state.selection.size) { evt.preventDefault(); copySelection(true); return; }
  if (mod && k === "v") { evt.preventDefault(); pasteClipboard(); return; }
  if (mod && k === "i") { evt.preventDefault(); invertSelection(); return; }
  if (mod && (k === "+" || k === "=")) { evt.preventDefault(); zoomAt(1.25); return; }
  if (mod && k === "-") { evt.preventDefault(); zoomAt(1 / 1.25); return; }
  if (mod && k === "0") { evt.preventDefault(); zoomFit(); return; }
  if (evt.key === "Escape" && state.mode !== "select") { setMode("select"); return; }
  if ((evt.key === "Delete" || evt.key === "Backspace") && state.selectedAnnotation) { evt.preventDefault(); deleteAnnotation(state.selectedAnnotation); return; }
  if (state.mode === "select" && state.selection.size && evt.key.startsWith("Arrow") && !mod) {
    evt.preventDefault();
    const step = evt.shiftKey ? 50 : GRID_STEP;
    const d = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[evt.key];
    if (d) nudgeSelection(d[0], d[1]);
  }
});

// double-click: properties, or jump to the linked folio report (QET behaviour)
async function onDeviceDoubleClick(dev) {
  if ((dev.link_type === "next_report" || dev.link_type === "previous_report") && dev.linked_device_uuids.length) {
    await goToEntity(dev.linked_device_uuids[0]);
    setStatus("Renvoi de folio lié.", "ok");
    return;
  }
  selectDevice(dev.id);
  setTimeout(() => { const el = document.getElementById("dev-infos"); if (el) el.scrollIntoView({ block: "start" }); }, 300);
}

// ---- navigation: "Atteindre un élément", DRC / search results, linked items ------------------

async function openFolio(diagramId) {
  if (diagramId && diagramId !== state.diagramId) {
    state.diagramId = diagramId;
    state.view = null;
    resetCanvasPicks();
    renderExplorer();
    await refreshDiagram();
  }
}

async function goToEntity(id) {
  if (!id || !state.projectId) return;
  const dev = await callTool("get_device", { device_id: id });
  if (dev.ok) {
    await openFolio(dev.data.diagram_id);
    selectDevice(id);
    centerOn(dev.data.x, dev.data.y);
    return;
  }
  const conns = await callTool("find_connections", {});
  const c = (conns.data || []).find((x) => x.id === id);
  if (c) {
    await openFolio(c.diagram_id);
    selectConductor(c.id);
    return;
  }
  setStatus(`Élément ${id} introuvable (peut-être sur un autre folio supprimé).`, "warn");
}

async function goToHit(h) {
  if (!h) return;
  if (h.entity === "Device") return goToEntity(h.id);
  await openFolio(h.diagram_id);
  if (h.entity === "Conductor") selectConductor(h.id);
  else if (h.entity === "Folio") openTitleblockEditor(h.diagram_id);
  else if (h.entity === "Text") selectAnnotation({ kind: "text", id: h.id });
}

// ---- device properties: informations, status, cross-references, reports ----------------

async function fillDeviceExtras(container, dev) {
  const r = await callTool("get_device", { device_id: dev.id });
  if (!r.ok || state.selectedDeviceId !== dev.id) return;
  const d = r.data;
  const info = d.informations || {};
  container.innerHTML = `<div class="inspector-field" id="dev-infos"><label>Informations de l'élément</label>
    <div class="info-grid">${INFO_FIELDS.map(([k, lab]) => `<span>${esc(lab)}</span><input type="text" data-info="${k}" value="${esc(info[k] || "")}">`).join("")}
    <span>Statut</span><select data-status><option value="draft">brouillon</option><option value="validated">validé</option><option value="obsolete">obsolète</option></select></div></div>`;
  container.querySelector("[data-status]").value = d.status || "draft";
  const save = document.createElement("button");
  save.className = "primary";
  save.textContent = "Enregistrer les informations";
  save.onclick = async () => {
    const changed = {};
    container.querySelectorAll("[data-info]").forEach((i) => { if ((info[i.dataset.info] || "") !== i.value) changed[i.dataset.info] = i.value; });
    const status = container.querySelector("[data-status]").value;
    let ok = true;
    if (Object.keys(changed).length) ok = await handleToolResult(await callTool("set_element_info", { device_id: dev.id, informations: changed }), "Informations enregistrées.");
    if (ok && status !== (d.status || "draft")) ok = await handleToolResult(await callTool("update_device", { device_id: dev.id, status }), "Statut enregistré.");
    if (!Object.keys(changed).length && status === (d.status || "draft")) setStatus("Aucune modification.", "");
    await refreshDiagram();
  };
  container.appendChild(save);

  // cross-references (master <-> slaves) and folio reports
  const lt = d.link_type;
  if (!["master", "slave", "next_report", "previous_report"].includes(lt)) return;
  const box = document.createElement("div");
  box.className = "inspector-field";
  const isReport = lt === "next_report" || lt === "previous_report";
  box.innerHTML = `<label>${isReport ? "Renvoi de folio" : "Référence croisée"}</label><div class="link-list"></div>`;
  const list = box.querySelector(".link-list");
  const wantType = lt === "master" ? "slave" : lt === "slave" ? "master" : lt === "next_report" ? "previous_report" : "next_report";
  const cands = ((await callTool("find_device", { link_type: wantType })).data || []).filter((c) => !isReport || c.diagram_id !== d.diagram_id);
  const byId = new Map(cands.map((c) => [c.id, c]));
  for (const u of d.linked_device_uuids || []) {
    const o = byId.get(u);
    const row = document.createElement("div");
    row.className = "terminal-row conn-row";
    row.innerHTML = `<span>${esc((o && (o.reference || o.type_guess)) || u)} · ${esc((o && o.position) || "")}</span>`;
    const go = document.createElement("button");
    go.className = "ex-btn";
    go.textContent = "Aller";
    go.onclick = () => goToEntity(u);
    const x = document.createElement("button");
    x.className = "icon-danger";
    x.textContent = "✕";
    x.title = "Délier";
    x.onclick = async () => { if (await handleToolResult(await callTool("unlink_devices", { device_id: dev.id, other_id: u }), "Lien supprimé.")) refreshDiagram(); };
    row.append(go, x);
    list.appendChild(row);
  }
  if (!(d.linked_device_uuids || []).length) list.innerHTML = '<div class="hint" style="padding:0">Aucun lien.</div>';
  const free = cands.filter((c) => !(d.linked_device_uuids || []).includes(c.id) && (lt !== "master" || !(c.linked_device_uuids || []).length));
  if (free.length) {
    const sel = document.createElement("select");
    sel.innerHTML = `<option value="">${lt === "master" ? "Lier un contact…" : lt === "slave" ? "Choisir le maître…" : "Lier au renvoi…"}</option>` +
      free.map((c) => `<option value="${esc(c.id)}">${esc(c.reference || c.type_guess)} — ${esc(c.position || c.diagram_id)}</option>`).join("");
    sel.onchange = async () => {
      if (!sel.value) return;
      const call = lt === "master" ? ["link_master_slave", { master_id: dev.id, slave_ids: [sel.value] }]
        : lt === "slave" ? ["link_master_slave", { master_id: sel.value, slave_ids: [dev.id], replace: true }]
        : ["link_folio_reports", { report_a: dev.id, report_b: sel.value }];
      if (await handleToolResult(await callTool(call[0], call[1]), "Lien créé.")) refreshDiagram();
    };
    box.appendChild(sel);
  }
  container.appendChild(box);
}

function appendClipboardButtons(container) {
  const row = document.createElement("div");
  row.className = "btn-row";
  row.style.margin = "10px 0";
  row.innerHTML = '<button data-cb="copy">Copier (Ctrl+C)</button><button data-cb="cut">Couper (Ctrl+X)</button><button data-cb="paste">Coller (Ctrl+V)</button>';
  row.querySelectorAll("[data-cb]").forEach((b) => b.onclick = () => (b.dataset.cb === "paste" ? pasteClipboard() : copySelection(b.dataset.cb === "cut")));
  container.appendChild(row);
}

// ---- conductor properties ------------------------------------------------------------------

const COND_FIELDS = [["num", "Numéro"], ["function", "Fonction"], ["tension_protocol", "Tension / protocole"],
  ["conductor_color", "Couleur (repère, ex. BU)"], ["conductor_section", "Section (mm²)"], ["cable", "Câble"], ["bus", "Bus"],
  ["formula", "Formule"]];

// QET's conductor properties dialog: data, text, appearance; "apply to the
// whole potential" for the data (QET default) and optionally for the rest
function renderConductorEditor(panel, c) {
  const lay = state.layoutConductors[c.id] || {};
  const look = lay.look || {};
  const tx = lay.text || {};
  const a = (k, d) => (c.attrs && c.attrs[k] != null ? c.attrs[k] : d);
  const hex = (v) => (/^#[0-9a-f]{6}$/i.test(v || "") ? v : "#000000");
  panel.innerHTML = `<div class="inspector-field"><label>Connexion (fil)</label>
      <div>De <strong>${esc(endLabel(c.device1_id, c.terminal1_id))}</strong><br>vers <strong>${esc(endLabel(c.device2_id, c.terminal2_id))}</strong></div></div>
    <div class="inspector-field"><label>Propriétés du conducteur</label><div class="info-grid">
      ${COND_FIELDS.map(([k, lab]) => `<span>${esc(lab)}</span><input type="text" data-cond="${k}" value="${esc(c[k] != null ? c[k] : a(k, ""))}">`).join("")}
      <span>Figer le numéro</span><input type="checkbox" data-condb="freezeLabel" ${a("freezeLabel", "false") === "true" ? "checked" : ""}>
    </div></div>
    <div class="inspector-field"><label>Texte</label><div class="info-grid">
      <span>Afficher le texte</span><input type="checkbox" data-condb="displaytext" data-on="1" data-off="0" ${tx.show !== false && a("displaytext", "1") !== "0" ? "checked" : ""}>
      <span>Un texte par potentiel (folio)</span><input type="checkbox" data-condb="onetextperfolio" data-on="1" data-off="0" ${a("onetextperfolio", "0") === "1" ? "checked" : ""}>
      <span>Taille</span><input type="number" min="4" max="40" step="1" data-cond="numsize" value="${esc(a("numsize", tx.size || 7))}">
      <span>Couleur du texte</span><input type="color" data-cond="text_color" value="${hex(a("text_color", tx.color))}">
      <span>Rotation (horizontal)</span><select data-cond="horizrotatetext">${[0, 90, 180, 270].map((v) => `<option>${v}</option>`).join("")}</select>
      <span>Rotation (vertical)</span><select data-cond="vertirotatetext">${[0, 90, 180, 270].map((v) => `<option>${v}</option>`).join("")}</select>
    </div>${tx.moved ? '<button type="button" id="cond-text-reset" class="link-btn">Replacer le texte automatiquement</button>' : '<p class="hint" style="padding:2px 0">Glissez le numéro sur le schéma pour le déplacer.</p>'}</div>
    <div class="inspector-field"><label>Apparence</label><div class="info-grid">
      <span>Type</span><select data-cond="type"><option value="multi">multifilaire</option><option value="single">unifilaire</option></select>
      <span>Couleur du trait</span><input type="color" data-cond="color" value="${hex(look.color)}">
      <span>Épaisseur</span><input type="number" min="1" max="10" step="1" data-cond="condsize" value="${esc(look.width || 1)}">
      <span>Style</span><select data-cond="style"><option value="">continu</option><option value="line-style: dashed;">tirets</option><option value="line-style: dashdotted">tiret-point</option></select>
      <span>Bicolore</span><input type="checkbox" data-condb="bicolor" ${look.bicolor ? "checked" : ""}>
      <span>Couleur 2</span><input type="color" data-cond="color2" value="${hex(look.color2)}">
      <span>Taille des tirets</span><input type="number" min="1" max="20" step="1" data-cond="dash-size" value="${esc(look.dash || 1)}">
    </div></div>
    <label class="check"><input type="checkbox" id="cond-propagate" checked> appliquer les informations à tout le potentiel</label>
    <label class="check"><input type="checkbox" id="cond-apply-all"> appliquer aussi le texte et l'apparence à tout le potentiel</label>`;
  panel.querySelector('[data-cond="type"]').value = c.type || "multi";
  panel.querySelector('[data-cond="horizrotatetext"]').value = String(Math.round(+a("horizrotatetext", 0)) || 0);
  panel.querySelector('[data-cond="vertirotatetext"]').value = String(Math.round(+a("vertirotatetext", 270)));
  panel.querySelector('[data-cond="style"]').value = look.line === "dashed" ? "line-style: dashed;" : look.line === "dashdotted" ? "line-style: dashdotted" : "";
  const initial = {};
  panel.querySelectorAll("[data-cond]").forEach((i) => { initial[i.dataset.cond] = i.value; });
  panel.querySelectorAll("[data-condb]").forEach((i) => { initial["b:" + i.dataset.condb] = i.checked; });
  const tr = panel.querySelector("#cond-text-reset");
  if (tr) tr.onclick = async () => {
    const r = await callTool("set_conductor_properties", { conductor_id: c.id, properties: { userx: "", usery: "" }, propagate: false });
    if (await handleToolResult(r, "Texte replacé.")) { await refreshDiagram(); selectConductor(c.id); }
  };
  const save = document.createElement("button");
  save.className = "primary";
  save.textContent = "Enregistrer";
  save.onclick = async () => {
    const props = {};
    panel.querySelectorAll("[data-cond]").forEach((i) => { if (i.value !== initial[i.dataset.cond]) props[i.dataset.cond] = i.value; });
    panel.querySelectorAll("[data-condb]").forEach((i) => {
      if (i.checked !== initial["b:" + i.dataset.condb]) props[i.dataset.condb] = i.checked ? (i.dataset.on || "true") : (i.dataset.off || "false");
    });
    if (!Object.keys(props).length) { setStatus("Aucune modification.", ""); return; }
    const r = await callTool("set_conductor_properties", { conductor_id: c.id, properties: props,
      propagate: document.getElementById("cond-propagate").checked, apply_all: document.getElementById("cond-apply-all").checked });
    if (await handleToolResult(r, `Conducteur mis à jour (${(r.data && r.data.updated_conductors.length) || 0} fil(s)).`)) { await refreshDiagram(); selectConductor(c.id); }
  };
  const reset = document.createElement("button");
  reset.textContent = "Réinitialiser le tracé";
  reset.style.marginLeft = "6px";
  reset.onclick = async () => { if (await handleToolResult(await callTool("reset_conductors", { conductor_ids: [c.id] }), "Tracé réinitialisé.")) refreshDiagram(); };
  const del = document.createElement("button");
  del.className = "danger";
  del.style.marginLeft = "6px";
  del.textContent = "Supprimer (Suppr)";
  del.onclick = () => deleteConductor(c.id);
  panel.append(save, reset, del);
}

// drag the wire number of the selected wire (QET: the text keeps the place
// the user gives it: userx / usery)
function onConductorTextDown(evt, c, ct, el) {
  if (state.mode !== "select" || evt.button !== 0) return;
  evt.preventDefault();
  evt.stopPropagation();
  const start = svgPoint(evt);
  const base = el.getAttribute("transform") || "";
  let dx = 0, dy = 0;
  const move = (e) => {
    const p = svgPoint(e);
    dx = Math.round(p.x - start.x); dy = Math.round(p.y - start.y);
    el.setAttribute("transform", `translate(${dx} ${dy}) ${base}`);
  };
  const up = async () => {
    window.removeEventListener("pointermove", move);
    if (!dx && !dy) return;
    const r = await callTool("set_conductor_properties", { conductor_id: c.id, propagate: false,
      properties: { userx: String(ct.x + dx), usery: String(ct.y + dy) } });
    if (await handleToolResult(r, "Texte du fil déplacé.")) { await refreshDiagram(); selectConductor(c.id); }
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up, { once: true });
}

// ---- project properties ------------------------------------------------------------------------

async function openProjectProperties(p) {
  if (p.id !== state.projectId) await openProjectFromExplorer(p.id);
  const r = await callTool("get_project_properties", {});
  if (!r.ok) { setStatus(errorText(r), "error"); return; }
  const props = r.data.properties || {};
  const panel = document.getElementById("panel-inspector");
  state.selection.clear(); state.selectedDeviceId = null; state.selectedConductorId = null;
  panel.innerHTML = `<div class="inspector-field"><label>Propriétés du projet</label></div>
    <div class="inspector-field"><label>Titre</label><input type="text" id="pp-title" value="${esc(r.data.title || p.title || "")}"></div>
    <div class="inspector-field"><label>Variables du projet (nom=valeur, une par ligne) — utilisables en %{nom}</label>
      <textarea id="pp-vars" rows="6">${esc(Object.entries(props).map(([k, v]) => `${k}=${v}`).join("\n"))}</textarea></div>`;
  const save = document.createElement("button");
  save.className = "primary";
  save.textContent = "Enregistrer";
  save.onclick = async () => {
    const title = document.getElementById("pp-title").value.trim();
    const vars = {};
    for (const line of document.getElementById("pp-vars").value.split("\n")) {
      const at = line.indexOf("=");
      if (at > 0) vars[line.slice(0, at).trim()] = line.slice(at + 1).trim();
    }
    for (const k of Object.keys(props)) if (!(k in vars)) vars[k] = null;
    for (const k of Object.keys(vars)) if (props[k] === vars[k]) delete vars[k];
    const params = {};
    if (title && title !== r.data.title) params.title = title;
    if (Object.keys(vars).length) params.properties = vars;
    if (!Object.keys(params).length) { setStatus("Aucune modification.", ""); return; }
    const res = await callTool("set_project_properties", params);
    if (await handleToolResult(res, "Propriétés du projet enregistrées.") && params.title) {
      await postJSON(`/projects/${state.projectId}/rename`, { title: params.title });
      await loadExplorer();
    }
  };
  const clean = document.createElement("button");
  clean.style.marginLeft = "6px";
  clean.textContent = "Nettoyer le projet";
  clean.title = "Retirer de la collection du projet les symboles qui ne sont plus utilisés";
  clean.onclick = async () => { await handleToolResult(await callTool("clean_project", {}), "Projet nettoyé."); };
  panel.append(save, clean);
  switchPanel("inspector");
}

// ---- numbering (auto-numérotation) ----------------------------------------------------------

const NUM_PRESETS = {
  element: ["%prefix%sequ_1", "%f%prefix%sequ_1", "%prefix%f%l%c", "%M%LM-%prefix%sequ_1"],
  conductor: ["%f%seqt_1", "%sequ_1", "%f-%sequ_1", "%wf%sequ_1"],
  folio: ["%sequ_1", "F%seqt_1"],
};
const SEQ_PART = { u: "unit", t: "ten", h: "hundred", uf: "unitfolio", tf: "tenfolio", hf: "hundredfolio" };

async function openNumberingPanel(context) {
  switchPanel("qet");
  const out = document.getElementById("qet-output");
  const rules = ((await callTool("list_autonum_rules", {})).data || {});
  out.innerHTML = `<h4>Numérotation automatique</h4>
    <div class="info-grid">
      <span>Objet</span><select id="num-ctx"><option value="element">Éléments</option><option value="conductor">Conducteurs (1 n° par potentiel)</option><option value="folio">Folios</option></select>
      <span>Règle</span><select id="num-rule"></select>
      <span>Formule</span><input type="text" id="num-formula" list="num-presets">
      <span>Départ</span><input type="number" id="num-start" value="1" min="0">
    </div><datalist id="num-presets"></datalist>
    <label class="check"><input type="checkbox" id="num-only"> seulement ceux sans numéro</label>
    <label class="check"><input type="checkbox" id="num-folio"> folio courant seulement</label>
    <div class="hint" style="padding:4px 0">Variables : %f n° folio, %l ligne, %c colonne, %M installation, %LM localisation, %prefix, %{fonction…}, %sequ_1 (1,2,3), %seqt_1 (01,02), %sequf_1 (repart à chaque folio).</div>
    <div class="btn-row"><button id="num-preview">Aperçu</button><button id="num-apply" class="primary">Appliquer</button><button id="num-save">Enregistrer comme règle</button></div>
    <div id="num-result"></div>`;
  const ctxSel = document.getElementById("num-ctx");
  ctxSel.value = context;
  const fill = () => {
    const c = ctxSel.value;
    const rs = rules[c] || [];
    document.getElementById("num-rule").innerHTML = '<option value="">(formule libre)</option>' + rs.map((r) => `<option value="${esc(r.title)}"${r.current ? " selected" : ""}>${esc(r.title)} — ${esc(r.formula)}</option>`).join("");
    document.getElementById("num-presets").innerHTML = NUM_PRESETS[c].map((f) => `<option value="${esc(f)}">`).join("");
    const cur = rs.find((r) => r.current);
    document.getElementById("num-formula").value = cur ? cur.formula : NUM_PRESETS[c][0];
  };
  fill();
  ctxSel.onchange = fill;
  document.getElementById("num-rule").onchange = (e) => {
    const r = (rules[ctxSel.value] || []).find((x) => x.title === e.target.value);
    if (r) document.getElementById("num-formula").value = r.formula;
  };
  const params = () => {
    const c = ctxSel.value;
    const p = {};
    const rule = document.getElementById("num-rule").value;
    const formula = document.getElementById("num-formula").value.trim();
    if (rule) p.rule = rule;
    if (formula) p.formula = formula;
    const start = parseInt(document.getElementById("num-start").value, 10);
    if (!Number.isNaN(start) && (!rule || start !== 1)) p.start = start;
    if (document.getElementById("num-folio").checked) p.diagram_ids = [state.diagramId];
    if (document.getElementById("num-only").checked && c !== "folio") p[c === "element" ? "only_unlabeled" : "only_unnumbered"] = true;
    return [c === "element" ? "autonumber_devices" : c === "conductor" ? "autonumber_conductors" : "autonumber_folios", p];
  };
  const showChanges = (data) => {
    const rows = (data.renamed || []).map((x) => [x.old || "(vide)", "→", x.new])
      .concat((data.numbered || []).map((x) => [[].concat(x.old).join(" / ") || "(vide)", "→", x.new]))
      .concat((data.folios || []).map((x) => [x.old, "→", x.new]));
    document.getElementById("num-result").innerHTML = rows.length ? table(["Avant", "", "Après"], rows.slice(0, 200)) : '<p class="hint">Aucun changement.</p>';
  };
  document.getElementById("num-preview").onclick = async () => {
    const [tool, p] = params();
    const r = await postJSON(`/projects/${state.projectId}/tools/${tool}`, { params: p, dry_run: true });
    if (!r.ok) { setStatus(errorText(r), "error"); return; }
    showChanges(r.data || {});
    setStatus("Aperçu : rien n'est encore modifié.", "");
  };
  document.getElementById("num-apply").onclick = async () => {
    const [tool, p] = params();
    const r = await callTool(tool, p);
    if (r.ok) showChanges(r.data || {});
    if (await handleToolResult(r, "Numérotation appliquée.")) await afterFolioChange();
  };
  document.getElementById("num-save").onclick = async () => {
    const title = prompt("Nom de la règle :", "");
    if (!title) return;
    const formula = document.getElementById("num-formula").value.trim();
    const start = parseInt(document.getElementById("num-start").value, 10) || 1;
    const parts = [];
    const seen = new Set();
    for (const m of formula.matchAll(/%seq(uf|tf|hf|u|t|h)_(\d+)/g)) {
      const key = m[1] + m[2];
      if (seen.has(key)) continue;
      seen.add(key);
      parts.push({ type: SEQ_PART[m[1]], value: start, increase: 1 });
    }
    const r = await callTool("save_autonum_rule", { context: ctxSel.value, title, formula, parts, make_current: true });
    if (await handleToolResult(r, `Règle « ${title} » enregistrée.`)) openNumberingPanel(ctxSel.value);
  };
}

// ---- toolbar wiring -----------------------------------------------------------------------------

(function wireToolbar() {
  const on = (id, fn) => { const el = document.getElementById(id); if (el) el.addEventListener("click", fn); };
  on("btn-undo", () => undoRedo("undo"));
  on("btn-redo", () => undoRedo("redo"));
  on("zoom-in", () => zoomAt(1.25));
  on("zoom-out", () => zoomAt(1 / 1.25));
  on("zoom-fit", zoomFit);
  on("zoom-content", zoomContent);
  on("zoom-real", zoomReal);
  on("btn-grid", () => { state.showGrid = !state.showGrid; document.getElementById("btn-grid").classList.toggle("active", state.showGrid); renderCanvas(); });
  on("btn-print", () => { if (state.projectId) window.open(`/projects/${state.projectId}/print`, "etapx-print"); });  // one print tab, reused
  on("qet-reset-cond", async () => {
    if (await handleToolResult(await callTool("reset_conductors", { diagram_id: state.diagramId }), "Conducteurs du folio réinitialisés.")) refreshDiagram();
  });
  const shapeSel = document.getElementById("shape-mode");
  if (shapeSel) shapeSel.addEventListener("change", () => { if (shapeSel.value) setMode("shape:" + shapeSel.value); });
})();


// ---- language change: re-render everything that app.js generated -------------
// (static markup is re-translated by i18n.js itself)
let paletteQuery = "";
document.getElementById("palette-search").addEventListener("input", (e) => { paletteQuery = e.target.value; });
onLanguageChange(() => {
  const activeTab = document.querySelector(".panel-tab.active");
  const name = activeTab ? activeTab.dataset.panel : "inspector";
  renderExplorer();
  renderSymbolPalette(paletteQuery);
  renderDeviceList();
  renderCanvas();  // title block labels + tooltips
  if (state.selectedConductorId) renderConductorInspector(state.selectedConductorId);
  else if (state.selection.size) renderSelectionPanel();
  else document.getElementById("panel-inspector").innerHTML = `<p class="hint">${esc(t("hint.select"))}</p>`;
  // the inspector re-render may have switched tabs: go back to the one in view
  if (state.projectId && name === "drc") runDrc();
  else if (state.projectId && name === "bom") showBom();
  else if (state.projectId && name === "history") showHistory();
  else switchPanel(name);
});

// initial load
loadSymbolCatalog().then(() => renderSymbolPalette(""));
refreshProjectList();


// ---- DRC: locate a defect on its folio (pills, marker, next/previous) -------------------
// Each finding lists one "F2 · B3" pill per element concerned. A click opens
// the folio, zooms on the element, selects it and draws a marker coloured by
// severity (pulses 3 times, then stays) with the defect name; a wire gets
// its path highlighted. Tab / Shift+Tab (or ‹ ›) walk through every target
// across folios; Échap or a click elsewhere on the schematic closes it.

const LOCATE_ICON = '<svg class="locate-ico" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true">' +
  '<circle cx="8" cy="8" r="4.5" fill="none" stroke="currentColor" stroke-width="1.6"/>' +
  '<path d="M8 0.5v3.5M8 12v3.5M0.5 8h3.5M12 8h3.5" stroke="currentColor" stroke-width="1.6"/></svg>';
const SEV_COLORS = { error: "#E24B4A", warning: "#EF9F27", info: "#378ADD" };
const RULE_LABELS = {
  "connectivity.internal_short": "Fil interne à l'élément",
  "distribution.missing_in_schematic": "Absent du multifilaire",
  "distribution.missing_in_distribution": "Absent du schéma de distribution",
  "distribution.mismatch": "Caractéristique différente",
  "connectivity.unconnected_terminal_validated": "Borne non connectée",
  "naming.duplicate_designation": "Repère en double",
  "documentation.validated_without_part": "Article manquant",
  "connectivity.unresolved_conductor": "Conducteur non résolu",
  "links.dangling_link": "Lien orphelin",
  "xref.slave_without_master": "Esclave sans maître",
  "xref.slave_multiple_masters": "Plusieurs maîtres",
  "report.unlinked": "Renvoi non lié",
  "numbering.inconsistent_potential": "Numéros incohérents sur le potentiel",
  "numbering.duplicate_wire_number": "Numéro de fil en double",
  "layout.outside_border": "Hors cadre",
};
state.drcTargets = [];
state.drcCounts = {};
state.marker = null;

function sevOf(f) { return f.severity === "error" ? "error" : (f.severity === "info" ? "info" : "warning"); }
function fLabel(l) { l = l == null ? "?" : String(l); return /^\d+$/.test(l) ? "F" + l : l; }
function ruleLabel(f) { return RULE_LABELS[f.rule_id] || f.message || f.rule_id || f.code; }

async function collectDrc() {
  if (!state.projectId) { state.drcTargets = []; state.drcCounts = {}; return { findings: [] }; }
  const pid = state.projectId;
  const [drc, devs, conns, folios] = await Promise.all([
    postJSON(`/projects/${state.projectId}/tools/run_drc`, { params: {} }),
    callTool("find_device", {}),
    callTool("find_connections", {}),
    callTool("list_folios", {}),
  ]);
  const findings = (drc.data && drc.data.findings) || [];
  if (state.projectId !== pid) return { findings: [] };  // another project was opened meanwhile
  const devById = {}, condById = {}, label = {};
  for (const d of devs.data || []) devById[d.id] = d;
  for (const c of conns.data || []) condById[c.id] = c;
  (folios.data || []).forEach((f, i) => { label[f.id || f.diagram_id] = f.folio_label || f.label || `F${i + 1}`; });
  const targets = [], counts = {};
  for (const f of findings) {
    const sev = sevOf(f), seen = new Set();
    const mine = [];
    for (const id of f.entities || []) {
      const d = devById[id];
      if (d) {
        const pos = d.position || "";
        const cut = pos.lastIndexOf("-");
        const fl = fLabel(cut > 0 ? pos.slice(0, cut) : label[d.diagram_id]);
        const cell = cut > 0 ? pos.slice(cut + 1) : "hors grille";
        mine.push({ kind: "device", id, diagram_id: d.diagram_id, x: d.x, y: d.y, ref: d.reference || "élément sans repère",
                    pill: `${fl} · ${cell}`, severity: sev, finding: f });
      } else if (condById[id]) {
        const c = condById[id];
        const fl = fLabel(label[c.diagram_id]);
        mine.push({ kind: "conductor", id, diagram_id: c.diagram_id, ref: c.num ? `fil ${c.num}` : "fil sans numéro",
                    pill: `${fl} · ${c.num ? "fil " + c.num : "fil"}`, severity: sev, finding: f });
      } else continue;
      const dg = mine[mine.length - 1].diagram_id;
      if (!seen.has(dg)) {
        seen.add(dg);
        counts[dg] = counts[dg] || { error: 0, warning: 0, info: 0 };
        counts[dg][sev] += 1;
      }
    }
    mine.forEach((m, k) => { m.k = k + 1; m.n = mine.length; });
    targets.push(...mine);
  }
  state.drcTargets = targets;
  state.drcCounts = counts;
  state.drcProject = pid;
  if (state.marker) {  // keep the marker on the same element if it still has a defect
    const i = targets.findIndex((x) => x.id === state.marker.id && x.finding.rule_id === state.marker.finding.rule_id);
    if (i >= 0) state.marker = { ...targets[i], idx: i, t: state.marker.t };
    else clearMarker();
  }
  return { findings };
}

function viewAround(x0, y0, x1, y1) {
  const svg = document.getElementById("canvas");
  const b = state.layout && state.layout.border;
  const cw = svg.clientWidth || 1000, ch = svg.clientHeight || 700;
  let w = Math.max(((b && b.colsize) || 50) * 8, 420, (x1 - x0) * 1.6);
  let h = w * ch / cw;
  if (h < (y1 - y0) * 1.6) { h = (y1 - y0) * 1.6; w = h * cw / ch; }
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  state.view = { x: cx - w / 2, y: cy - h / 2, w, h };
}

function deviceExtent(tg) {
  const lay = state.layoutById[tg.id];
  const bb = lay && lay.bbox;
  if (!bb) return { x0: tg.x - 20, y0: tg.y - 20, x1: tg.x + 20, y1: tg.y + 20 };
  const r = Math.max(Math.abs(bb.x0), Math.abs(bb.x1), Math.abs(bb.y0), Math.abs(bb.y1));
  const ox = (bb.x0 + bb.x1) / 2, oy = (bb.y0 + bb.y1) / 2;
  const q = (lay.orientation || 0) % 4;
  const [rx, ry] = [[ox, oy], [-oy, ox], [-ox, -oy], [oy, -ox]][q];
  const hw = (q % 2 ? bb.y1 - bb.y0 : bb.x1 - bb.x0) / 2, hh = (q % 2 ? bb.x1 - bb.x0 : bb.y1 - bb.y0) / 2;
  void r;
  return { x0: tg.x + rx - hw, y0: tg.y + ry - hh, x1: tg.x + rx + hw, y1: tg.y + ry + hh };
}

async function locateTarget(i) {
  const n = state.drcTargets.length;
  if (!n) return;
  i = ((i % n) + n) % n;
  const tg = state.drcTargets[i];
  state.marker = { ...tg, idx: i, t: Date.now() };
  if (tg.diagram_id !== state.diagramId) await openFolio(tg.diagram_id);
  if (tg.kind === "device") {
    const e = deviceExtent(tg);
    viewAround(e.x0, e.y0, e.x1, e.y1);
    selectDevice(tg.id);          // re-renders the canvas (marker included) + Inspector
  } else {
    const c = state.conductors.find((x) => x.id === tg.id);
    const pts = (c && conductorPoints(c)) || [];
    if (pts.length) {
      const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
      viewAround(Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys));
    }
    selectConductor(tg.id);
  }
  updateZoomLabel();
  renderMarkerBar();
}

function clearMarker() {
  state.marker = null;
  document.querySelectorAll("#canvas .drc-marker").forEach((n) => n.remove());
  const bar = document.getElementById("marker-bar");
  if (bar) bar.remove();
}

function drawMarker(svg) {
  const m = state.marker;
  if (!m || m.diagram_id !== state.diagramId) return;
  const col = SEV_COLORS[m.severity] || SEV_COLORS.warning;
  const s = currentBox().w / (svg.clientWidth || 1000);
  const g = svgEl(NS, "g", { class: `drc-marker sev-${m.severity}`, "pointer-events": "none" });
  const pulsing = Date.now() - m.t < 4500;
  let lx, ly;
  if (m.kind === "device") {
    const e = deviceExtent(m);
    const cx = (e.x0 + e.x1) / 2, cy = (e.y0 + e.y1) / 2;
    const r = Math.max(18 * s, Math.hypot(e.x1 - e.x0, e.y1 - e.y0) / 2 + 10);
    g.appendChild(svgEl(NS, "circle", { cx, cy, r, fill: col, "fill-opacity": 0.08, stroke: col, "stroke-width": 2.5 * s }));
    const tick = 8 * s;
    for (const [dx, dy] of [[0, -1], [0, 1], [-1, 0], [1, 0]]) {
      g.appendChild(svgEl(NS, "line", { x1: cx + dx * (r - tick / 2), y1: cy + dy * (r - tick / 2), x2: cx + dx * (r + tick),
                                        y2: cy + dy * (r + tick), stroke: col, "stroke-width": 2.5 * s, "stroke-linecap": "round" }));
    }
    if (pulsing) {
      const p = svgEl(NS, "circle", { cx, cy, r, fill: "none", stroke: col, "stroke-width": 2 * s, class: "drc-pulse" });
      const a1 = svgEl(NS, "animate", { attributeName: "r", from: r, to: r * 1.9, dur: "1.2s", repeatCount: "3", fill: "freeze" });
      const a2 = svgEl(NS, "animate", { attributeName: "opacity", from: 0.9, to: 0, dur: "1.2s", repeatCount: "3", fill: "freeze" });
      p.append(a1, a2);
      g.appendChild(p);
    }
    lx = cx + r * 0.72 + 4 * s; ly = cy - r * 0.72 - 4 * s;
  } else {
    const c = state.conductors.find((x) => x.id === m.id);
    const pts = c && conductorPoints(c);
    if (!pts) return;
    const pa = pts.map((p) => p.join(",")).join(" ");
    g.appendChild(svgEl(NS, "polyline", { points: pa, fill: "none", stroke: col, "stroke-opacity": 0.35,
                                          "stroke-width": 9 * s, "stroke-linecap": "round", "stroke-linejoin": "round" }));
    const hl = svgEl(NS, "polyline", { points: pa, fill: "none", stroke: col, "stroke-width": 2.5 * s });
    if (pulsing) hl.appendChild(svgEl(NS, "animate", { attributeName: "stroke-opacity", values: "1;0.2;1", dur: "1.2s", repeatCount: "3" }));
    g.appendChild(hl);
    const mid = pts[Math.floor(pts.length / 2)];
    lx = mid[0] + 8 * s; ly = mid[1] - 8 * s;
  }
  const txt = `${ruleLabel(m.finding)}${m.n > 1 ? ` · ${m.k} sur ${m.n}` : ""}`;
  const fs = 12 * s, padX = 6 * s, w = txt.length * fs * 0.56 + 2 * padX, h = fs * 1.7;
  g.appendChild(svgEl(NS, "rect", { x: lx, y: ly - h, width: w, height: h, rx: 4 * s, fill: col }));
  const te = svgEl(NS, "text", { x: lx + padX, y: ly - h / 2 + fs * 0.36, fill: "#fff", "font-size": fs, "font-weight": 600,
                                 "font-family": "system-ui, sans-serif", class: "drc-marker-label" });
  te.textContent = txt;
  g.appendChild(te);
  svg.appendChild(g);
}

function renderMarkerBar() {
  let bar = document.getElementById("marker-bar");
  const m = state.marker;
  if (!m) { if (bar) bar.remove(); return; }
  if (!bar) {
    bar = document.createElement("div");
    bar.id = "marker-bar";
    document.getElementById("canvas-wrap").appendChild(bar);
  }
  const n = state.drcTargets.length;
  bar.className = `marker-bar sev-${m.severity}`;
  bar.innerHTML = `<span class="mb-dot"></span><span class="mb-text">Défaut <b>${m.idx + 1} / ${n}</b> — ${esc(ruleLabel(m.finding))} · ${esc(m.ref)} (${esc(m.pill)})</span>` +
    `<button class="mb-prev" title="Précédent (Maj+Tab)">‹</button><button class="mb-next" title="Suivant (Tab)">›</button>` +
    (m.finding.suggested_fix ? `<button class="mb-fix">Corriger</button>` : "") +
    `<button class="mb-close" title="Fermer (Échap)">×</button>`;
  bar.querySelector(".mb-prev").onclick = () => locateTarget(m.idx - 1);
  bar.querySelector(".mb-next").onclick = () => locateTarget(m.idx + 1);
  bar.querySelector(".mb-close").onclick = () => clearMarker();
  const fx = bar.querySelector(".mb-fix");
  if (fx) fx.onclick = () => applyDrcFix(m.finding);
}

async function applyDrcFix(f) {
  const r = await callTool(f.suggested_fix.tool, f.suggested_fix.params);
  if (!(await handleToolResult(r, "Correction appliquée."))) return;
  const wasIdx = state.marker ? state.marker.idx : null;
  await refreshDiagram();
  const drcOpen = document.querySelector('.panel-tab.active[data-panel="drc"]');
  await collectDrc();
  if (wasIdx != null && !state.marker && state.drcTargets.length) await locateTarget(Math.min(wasIdx, state.drcTargets.length - 1));
  else renderMarkerBar();
  renderExplorer();
  if (drcOpen || !state.marker) await runDrc();
}

// the marker is drawn on top of every canvas render
{
  const baseRender = renderCanvas;
  renderCanvas = function () {
    baseRender.apply(this, arguments);
    drawMarker(document.getElementById("canvas"));
  };
}

// explorer badges stay current: recount the defects after every change
{
  const baseRefresh = refreshDiagram;
  let timer = null, lastProject = null;
  refreshDiagram = async function () {
    const r = await baseRefresh.apply(this, arguments);
    if (state.projectId !== lastProject) {
      lastProject = state.projectId; state.drcCounts = {}; state.drcTargets = []; clearMarker();
      const drcPanel = document.getElementById("panel-drc");  // findings of the previous project
      if (drcPanel) drcPanel.innerHTML = "";
    }
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const before = JSON.stringify(state.drcCounts);
      await collectDrc();
      if (JSON.stringify(state.drcCounts) !== before) renderExplorer();
      renderMarkerBar();
    }, 300);
    return r;
  };
}

// Tab / Shift+Tab = next / previous defect; Échap closes (runs before the other handlers)
window.addEventListener("keydown", (evt) => {
  if (typingInField(evt) || editorShortcutsBlocked()) return;
  if (evt.key === "Tab" && state.projectId && state.drcTargets.length && (state.marker || document.querySelector('.panel-tab.active[data-panel="drc"]'))) {
    evt.preventDefault();
    const cur = state.marker ? state.marker.idx : -1;
    locateTarget(evt.shiftKey ? (cur < 0 ? -1 : cur - 1) : cur + 1);
  } else if (evt.key === "Escape" && state.marker) {
    clearMarker();
  }
}, true);

// a click elsewhere on the schematic closes the marker
document.getElementById("canvas").addEventListener("pointerdown", (evt) => {
  const m = state.marker;
  if (!m) return;
  const hit = evt.target.closest && evt.target.closest("[data-id]");
  if (hit && hit.getAttribute("data-id") === m.id) return;
  clearMarker();
}, true);

(function injectLocateStyles() {
  const st = document.createElement("style");
  st.textContent = `
.locate-pills { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 5px; }
.locate-pill { display: inline-flex; align-items: center; gap: 4px; font: 600 11px/1 system-ui, sans-serif; padding: 3px 7px;
  border-radius: 10px; border: 1px solid currentColor; background: var(--panel, #fff); cursor: pointer; }
.locate-pill:hover { background: var(--hover, #eef1f5); }
.locate-pill.sev-error { color: #E24B4A; } .locate-pill.sev-warning { color: #BA7517; } .locate-pill.sev-info { color: #378ADD; }
.marker-bar { position: absolute; left: 50%; top: 10px; transform: translateX(-50%); z-index: 20; display: flex; align-items: center;
  gap: 6px; padding: 5px 8px; background: var(--panel, #fff); color: var(--ink, #1c2530); border: 1px solid var(--line, #d8dee6);
  border-left: 4px solid var(--mb, #EF9F27); border-radius: 6px; box-shadow: 0 2px 10px rgba(0,0,0,.15); font-size: 12px; max-width: 90%; }
.marker-bar.sev-error { --mb: #E24B4A; } .marker-bar.sev-warning { --mb: #EF9F27; } .marker-bar.sev-info { --mb: #378ADD; }
.marker-bar .mb-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--mb); flex: none; }
.marker-bar .mb-text { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.marker-bar button { border: 1px solid var(--line, #d8dee6); background: var(--panel-2, #fbfcfd); color: inherit; border-radius: 4px;
  padding: 2px 7px; cursor: pointer; font-size: 12px; }
.marker-bar button:hover { background: var(--hover, #eef1f5); }
.marker-bar .mb-fix { border-color: var(--mb); color: var(--mb); font-weight: 600; }
.ex-badge { margin-left: auto; min-width: 16px; padding: 0 5px; border-radius: 8px; font: 700 10px/16px system-ui, sans-serif;
  text-align: center; color: #fff; cursor: pointer; flex: none; }
.ex-badge.sev-error { background: #E24B4A; } .ex-badge.sev-warning { background: #EF9F27; } .ex-badge.sev-info { background: #378ADD; }
`;
  document.head.appendChild(st);
})();


// ---- new project wizard (QET "Nouveau projet" + "Propriétés du projet") -----------------
// One dialog: project (title, author, client, variables), default title block
// (installation, location, revision, date, folio numbering), folio frame
// (columns x rows, cell size) and the first folios. On "Créer":
//   POST /projects {new}  ->  set_new_folio_defaults  ->  set_project_properties
//   ->  create_diagram (one per folio)  ->  the project opens on its first folio.
// Every step after the creation is an ordinary pipeline tool call (revision,
// history, undo). The frame / title block become the project's defaults, so
// folios added later get them too.

const FRAME_PRESETS = [
  { id: "qet", label: "Standard — 17 colonnes × 8 lignes (60 × 80)", cols: 17, rows: 8, colsize: 60, rowsize: 80 },
  { id: "compact", label: "Compact — 12 colonnes × 6 lignes (60 × 80)", cols: 12, rows: 6, colsize: 60, rowsize: 80 },
  { id: "wide", label: "Large — 24 colonnes × 10 lignes (60 × 80)", cols: 24, rows: 10, colsize: 60, rowsize: 80 },
  { id: "custom", label: "Personnalisé…" },
];

function npTodayIso() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function openNewProjectWizard() {
  closeNewProjectWizard();
  const bd = document.createElement("div");
  bd.id = "np-backdrop";
  bd.innerHTML = `
  <form class="modal np-modal" id="np-form" autocomplete="off" novalidate>
    <h3>Nouveau projet</h3>
    <div class="np-grid">
      <fieldset><legend>Projet</legend>
        <label>Titre du projet *<input type="text" id="np-title" maxlength="120" placeholder="ex : Armoire pompage station 3" required></label>
        <label>Auteur<input type="text" id="np-author" maxlength="80"></label>
        <label>Client<input type="text" id="np-client" maxlength="120"></label>
        <details><summary>Variables du projet</summary>
          <label>nom=valeur, une par ligne — utilisables dans le cartouche en %{nom}
            <textarea id="np-vars" rows="3" placeholder="affaire=2026-114&#10;tension=400 V"></textarea></label>
        </details>
      </fieldset>
      <fieldset><legend>Cartouche par défaut</legend>
        <div class="np-row">
          <label>Installation (=)<input type="text" id="np-plant" maxlength="40" placeholder="ex : A1"></label>
          <label>Localisation (+)<input type="text" id="np-locmach" maxlength="40" placeholder="ex : CAB1"></label>
        </div>
        <div class="np-row">
          <label>Indice de révision<input type="text" id="np-indexrev" maxlength="10" value="A"></label>
          <label>Date<input type="date" id="np-date" value="${npTodayIso()}"></label>
        </div>
        <label>Numéro de folio<select id="np-folio">
          <option value="%id">Numéro d'ordre (1, 2, 3…)</option>
          <option value="%id/%total">Numéro / total (1/3, 2/3…)</option>
          <option value="F%id">Préfixe F (F1, F2…)</option>
        </select></label>
      </fieldset>
      <fieldset><legend>Cadre des folios</legend>
        <label>Format<select id="np-preset">${FRAME_PRESETS.map((p) => `<option value="${p.id}">${esc(p.label)}</option>`).join("")}</select></label>
        <div class="np-row np-custom" hidden>
          <label>Colonnes<input type="number" id="np-cols" min="1" max="100" value="17"></label>
          <label>Largeur col.<input type="number" id="np-colsize" min="10" max="500" step="10" value="60"></label>
          <label>Lignes<input type="number" id="np-rows" min="1" max="52" value="8"></label>
          <label>Hauteur ligne<input type="number" id="np-rowsize" min="10" max="500" step="10" value="80"></label>
        </div>
        <p class="np-hint" id="np-frame-hint"></p>
      </fieldset>
      <fieldset><legend>Folios à créer</legend>
        <label>Un titre de folio par ligne (au moins un)
          <textarea id="np-folios" rows="4">Schéma</textarea></label>
        <p class="np-hint" id="np-folios-hint"></p>
      </fieldset>
    </div>
    <p class="np-error" id="np-error" hidden></p>
    <div class="modal-actions">
      <button type="button" id="np-cancel">Annuler</button>
      <button type="submit" class="primary" id="np-create">Créer le projet</button>
    </div>
  </form>`;
  document.body.appendChild(bd);
  const $ = (id) => document.getElementById(id);
  const preset = $("np-preset");
  const updateFrame = () => {
    const p = FRAME_PRESETS.find((x) => x.id === preset.value);
    const custom = p.id === "custom";
    bd.querySelector(".np-custom").hidden = !custom;
    if (!custom) { $("np-cols").value = p.cols; $("np-rows").value = p.rows; $("np-colsize").value = p.colsize; $("np-rowsize").value = p.rowsize; }
    const c = +$("np-cols").value, r = +$("np-rows").value;
    const last = r >= 1 && r <= 52 ? (r <= 26 ? String.fromCharCode(64 + r) : "A" + String.fromCharCode(64 + r - 26)) : "?";
    $("np-frame-hint").textContent = `Repérage des cases : colonnes 1 à ${c || "?"}, lignes A à ${last}. Surface utile ${(c * +$("np-colsize").value) || "?"} × ${(r * +$("np-rowsize").value) || "?"}.`;
  };
  const folioTitles = () => $("np-folios").value.split("\n").map((x) => x.trim()).filter(Boolean);
  const updateFolios = () => {
    const n = folioTitles().length;
    $("np-folios-hint").textContent = n ? `${n} folio${n > 1 ? "s" : ""} ${n > 1 ? "seront créés" : "sera créé"}.` : "Aucun folio : un folio « Schéma » sera créé.";
  };
  preset.onchange = updateFrame;
  for (const id of ["np-cols", "np-rows", "np-colsize", "np-rowsize"]) $(id).oninput = updateFrame;
  $("np-folios").oninput = updateFolios;
  $("np-cancel").onclick = closeNewProjectWizard;
  bd.addEventListener("pointerdown", (e) => { if (e.target === bd) closeNewProjectWizard(); });
  bd.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); closeNewProjectWizard(); } });
  $("np-form").onsubmit = (e) => { e.preventDefault(); submitNewProject(folioTitles()); };
  updateFrame(); updateFolios();
  $("np-title").focus();
}

function closeNewProjectWizard() {
  const bd = document.getElementById("np-backdrop");
  if (bd) bd.remove();
}

function npError(msg) {
  const el = document.getElementById("np-error");
  if (!el) { setStatus(msg, "error"); return; }
  el.textContent = msg;
  el.hidden = !msg;
}

async function submitNewProject(folioTitles) {
  const v = (id) => document.getElementById(id).value.trim();
  const title = v("np-title");
  if (!title) { npError("Le titre du projet est obligatoire."); document.getElementById("np-title").focus(); return; }
  const frame = { cols: +v("np-cols"), rows: +v("np-rows"), colsize: +v("np-colsize"), rowsize: +v("np-rowsize") };
  const bad = [["cols", 1, 100, "colonnes"], ["rows", 1, 52, "lignes"], ["colsize", 10, 500, "largeur de colonne"], ["rowsize", 10, 500, "hauteur de ligne"]]
    .find(([k, lo, hi]) => !Number.isFinite(frame[k]) || frame[k] < lo || frame[k] > hi || Math.round(frame[k]) !== frame[k]);
  if (bad) { npError(`Nombre de ${bad[3]} invalide : entier entre ${bad[1]} et ${bad[2]}.`); return; }
  const vars = {};
  for (const line of v("np-vars").split("\n")) {
    const at = line.indexOf("=");
    if (at > 0) vars[line.slice(0, at).trim()] = line.slice(at + 1).trim();
    else if (line.trim()) { npError(`Variable mal écrite : « ${line.trim()} » (attendu nom=valeur).`); return; }
  }
  const known = [...explorer.projects, ...explorer.archived].map((p) => (p.title || "").toLowerCase());
  if (known.includes(title.toLowerCase()) && !document.getElementById("np-form").dataset.dupOk) {
    document.getElementById("np-form").dataset.dupOk = "1";
    npError(`Un projet « ${title} » existe déjà. Cliquez de nouveau sur « Créer le projet » pour en créer un second.`);
    return;
  }
  npError("");
  const btn = document.getElementById("np-create");
  btn.disabled = true; btn.textContent = "Création…";

  const author = v("np-author"), client = v("np-client");
  const created = await postJSON("/projects", { new: { title, author, client: client || undefined } });
  if (!created.project_id) {
    btn.disabled = false; btn.textContent = "Créer le projet";
    npError(`Création refusée : ${((created.errors || [{}])[0]).message || "erreur inconnue"}`);
    return;
  }
  const pid = created.project_id;
  const tool = (name, params) => postJSON(`/projects/${pid}/tools/${name}`, { params });
  const problems = [];
  const date = v("np-date").replace(/-/g, "");
  const inset = { author, date, plant: v("np-plant"), locmach: v("np-locmach"), indexrev: v("np-indexrev") || "A", folio: v("np-folio") };
  const d = await tool("set_new_folio_defaults", { border: frame, inset });
  if (!d.ok) problems.push(`cadre/cartouche : ${errorText(d)}`);
  if (Object.keys(vars).length) {
    const r = await tool("set_project_properties", { properties: vars });
    if (!r.ok) problems.push(`variables : ${errorText(r)}`);
  }
  let first = null;
  for (const ft of folioTitles.length ? folioTitles : ["Schéma"]) {
    const r = await tool("create_diagram", { title: ft });
    if (!r.ok) { problems.push(`folio « ${ft} » : ${errorText(r)}`); continue; }
    if (!first) first = r.data.id;
  }
  closeNewProjectWizard();
  await refreshProjectList(pid);
  if (first && state.diagramId !== first) await openFolio(first);
  document.dispatchEvent(new CustomEvent("electra:project-created", { detail: { id: pid, how: "new" } }));
  if (problems.length) setStatus(`Projet « ${title} » créé, mais : ${problems.join(" ; ")}`, "warn");
  else setStatus(`Projet « ${title} » créé avec ${folioTitles.length || 1} folio${(folioTitles.length || 1) > 1 ? "s" : ""}.`, "ok");
}

// the toolbar "Nouveau projet" button opens the wizard (instead of the
// title-only prompt): caught at the document, before the button's own handler
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("#btn-new-project");
  if (!b) return;
  e.stopImmediatePropagation(); e.stopPropagation(); e.preventDefault();
  openNewProjectWizard();
}, true);

(function injectNewProjectStyles() {
  const st = document.createElement("style");
  st.textContent = `
#np-backdrop { position: fixed; inset: 0; background: var(--backdrop, rgba(20,26,33,.35)); display: flex; align-items: center;
  justify-content: center; z-index: 1000; padding: 16px; }
.np-modal { width: min(820px, 100%); max-height: calc(100vh - 32px); overflow: auto; margin: 0; }
.np-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 720px) { .np-grid { grid-template-columns: 1fr; } }
.np-modal fieldset { border: 1px solid var(--line, #d8dee6); border-radius: 8px; padding: 8px 12px 4px; margin: 0; min-width: 0; }
.np-modal legend { font-weight: 600; font-size: 12px; color: var(--ink, #1c2530); padding: 0 4px; }
.np-modal label > textarea { width: 100%; margin-top: 4px; box-sizing: border-box; font: inherit; padding: 6px 8px;
  border: 1px solid var(--line, #d8dee6); border-radius: 6px; background: var(--field, #fff); color: var(--ink, #1c2530); }
.np-modal input, .np-modal select, .np-modal textarea { box-sizing: border-box; }
.np-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(90px, 1fr)); gap: 8px; }
.np-row[hidden] { display: none; }
.np-hint { font-size: 11px; color: var(--ink-soft, #5b6675); margin: -4px 0 8px; }
.np-error { color: var(--danger-ink, #d1242f); background: var(--error-bg, #fbe4e2); border-radius: 6px; padding: 6px 10px; font-size: 12px; margin: 10px 0 0; }
.np-modal details summary { font-size: 12px; color: var(--ink-soft, #5b6675); cursor: pointer; margin-bottom: 6px; }
.ex-add-project { color: var(--accent, #2563eb); cursor: pointer; }
.ex-shchip { flex: none; margin-left: 6px; padding: 0 6px; border-radius: 999px; font-size: 10.5px; font-weight: 700; line-height: 16px;
  color: #7c3aed; background: color-mix(in srgb, #7c3aed 11%, transparent); border: 1px solid color-mix(in srgb, #7c3aed 35%, transparent); }
.ex-shchip::before { content: "⇄ "; font-weight: 400; }
html.etapx-ro-design #btn-undo, html.etapx-ro-design #btn-redo, html.etapx-ro-design #mode-group [data-mode="add"],
html.etapx-ro-design #mode-group [data-mode="connect"], html.etapx-ro-design #mode-group [data-mode="text"],
html.etapx-ro-design #autoconnect-toggle, html.etapx-ro-design #mode-group .tb-select, html.etapx-ro-design .dock-panel[data-dock="palette"],
html.etapx-ro-design .ex-folio.ex-add, html.etapx-ro-design .ex-add-syn, html.etapx-ro-design #qet-replace-go,
html.etapx-ro-design #qet-autonum-el, html.etapx-ro-design #qet-autonum-cond, html.etapx-ro-design #qet-reset-cond { display: none !important; }
`;
  document.head.appendChild(st);
})();


// ---- "Electra" functions panel: tiles by theme (layout A) --------------------------------
// Rebuilds #panel-qet from the existing controls (same elements, same ids,
// same listeners): 3 titled sections -- report tiles (icon + label, the
// open report highlighted), one search / replace block, numbering tools --
// above the result area. Built from JS so index.html keeps its markup.

const QP_ICONS = {
  xrefs: '<path d="M4 7h11M11 3l4 4-4 4M20 17H9M13 13l-4 4 4 4"/>',
  reports: '<rect x="3" y="4" width="8" height="16" rx="1"/><rect x="13" y="4" width="8" height="16" rx="1"/><path d="M8 12h8"/>',
  wiring: '<circle cx="5" cy="6" r="2"/><circle cx="19" cy="18" r="2"/><path d="M7 6h6v12h4"/>',
  strips: '<rect x="3" y="7" width="18" height="10" rx="1"/><path d="M8 7v10M13 7v10M18 7v10"/>',
  potentials: '<path d="M13 2 5 14h6l-1 8 8-12h-6z"/>',
  folio: '<rect x="3" y="4" width="18" height="16" rx="1"/><path d="M3 15h18M10 15v5M15 15v5"/>',
  tree: '<rect x="3" y="3" width="7" height="5" rx="1"/><rect x="14" y="10" width="7" height="5" rx="1"/><rect x="14" y="17" width="7" height="4" rx="1"/><path d="M6.5 8v11H14M6.5 12.5H14"/>',
  search: '<circle cx="11" cy="11" r="6"/><path d="m20 20-4.5-4.5"/>',
  swap: '<path d="M4 8h14l-3-3M20 16H6l3 3"/>',
  enter: '<path d="M19 5v7a3 3 0 0 1-3 3H6M10 11l-4 4 4 4"/>',
  num: '<path d="M9 4 7 20M17 4l-2 16M4 9h16M3 15h16"/>',
  numw: '<path d="M3 12h5M16 12h5"/><rect x="8" y="8" width="8" height="8" rx="2"/><path d="M11 10.5v3"/>',
  reset: '<path d="M4 12a8 8 0 1 0 2.5-5.8M4 4v4h4"/>',
};
const qpIcon = (k) => `<svg class="qp-ico" viewBox="0 0 24 24" aria-hidden="true">${QP_ICONS[k]}</svg>`;
const QP_TEXT = {
  fr: { reports: "Rapports", search: "Rechercher / remplacer", numbering: "Numérotation", el: "Éléments…", wires: "Fils…", reset: "Retracer", all: "Tout" },
  en: { reports: "Reports", search: "Find / replace", numbering: "Numbering", el: "Elements…", wires: "Wires…", reset: "Re-route", all: "All" },
  de: { reports: "Berichte", search: "Suchen / ersetzen", numbering: "Nummerierung", el: "Elemente…", wires: "Leiter…", reset: "Neu verlegen", all: "Alle" },
  es: { reports: "Informes", search: "Buscar / reemplazar", numbering: "Numeración", el: "Elementos…", wires: "Hilos…", reset: "Retrazar", all: "Todo" },
  it: { reports: "Report", search: "Cerca / sostituisci", numbering: "Numerazione", el: "Elementi…", wires: "Fili…", reset: "Ritraccia", all: "Tutto" },
};
function qpText(k) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  return (QP_TEXT[lang] || QP_TEXT.en)[k] || QP_TEXT.fr[k];
}

function buildQetPanel() {
  const panel = document.getElementById("panel-qet");
  const out = document.getElementById("qet-output");
  if (!panel || !out || panel.dataset.layout === "tiles") return;
  const $ = (id) => document.getElementById(id);
  const sec = (key) => { const h = document.createElement("div"); h.className = "qp-sec"; h.dataset.qp = key; return h; };

  // 1. report tiles (the data-qet buttons keep their click listener)
  const tiles = document.createElement("div");
  tiles.className = "qp-tiles";
  panel.querySelectorAll("[data-qet]").forEach((b) => {
    const key = b.dataset.i18n || "";
    b.removeAttribute("data-i18n");
    b.className = "qp-tile";
    b.innerHTML = `${qpIcon(b.dataset.qet) || ""}<span data-i18n="${key}">${esc(key ? t(key) : b.textContent)}</span>`;
    b.addEventListener("click", () => panel.querySelectorAll(".qp-tile").forEach((x) => x.classList.toggle("on", x === b)));
    tiles.appendChild(b);
  });

  // 2. search / replace: one field with the "go" button inside, then replace + "All"
  const q = $("qet-search-q"), r = $("qet-search-r"), go = $("qet-search-go"), rep = $("qet-replace-go");
  const field = (icon, input, extra) => {
    const f = document.createElement("label");
    f.className = "qp-field";
    f.innerHTML = qpIcon(icon);
    f.appendChild(input);
    if (extra) f.appendChild(extra);
    return f;
  };
  go.removeAttribute("data-i18n");
  go.setAttribute("data-i18n-title", "qet.search.go");
  go.className = "qp-go";
  go.title = t("qet.search.go");
  go.innerHTML = qpIcon("enter");
  rep.removeAttribute("data-i18n");
  rep.className = "qp-btn danger";
  rep.setAttribute("data-i18n-title", "qet.replace.go");
  rep.title = t("qet.replace.go");
  rep.innerHTML = `<span data-qp="all">${esc(qpText("all"))}</span>`;
  q.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go.click(); } });
  const repRow = document.createElement("div");
  repRow.className = "qp-rep";
  repRow.append(field("swap", r), rep);

  // 3. numbering tools
  const tools = document.createElement("div");
  tools.className = "qp-tools";
  for (const [id, icon, key] of [["qet-autonum-el", "num", "el"], ["qet-autonum-cond", "numw", "wires"], ["qet-reset-cond", "reset", "reset"]]) {
    const b = $(id);
    if (!b) continue;
    b.className = "qp-btn";
    b.innerHTML = `${qpIcon(icon)}<span data-qp="${key}">${esc(qpText(key))}</span>`;
    tools.appendChild(b);
  }

  panel.innerHTML = "";
  panel.append(sec("reports"), tiles, sec("search"), field("search", q, go), repRow, sec("numbering"), tools, out);
  panel.dataset.layout = "tiles";
  out.classList.add("qp-out");
  updateQetPanelTexts();
}

function updateQetPanelTexts() {
  document.querySelectorAll("#panel-qet [data-qp]").forEach((el) => { el.textContent = qpText(el.dataset.qp); });
}

buildQetPanel();
onLanguageChange(updateQetPanelTexts);

(function injectQetPanelStyles() {
  const st = document.createElement("style");
  st.textContent = `
#panel-qet .qp-sec { font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--ink-soft, #5b6675);
  margin: 16px 0 8px; }
#panel-qet .qp-sec:first-child { margin-top: 2px; }
.qp-ico { width: 18px; height: 18px; stroke: currentColor; fill: none; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; flex: none; }
.qp-tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.qp-tile { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; min-height: 68px; padding: 10px 4px 8px;
  border: 1px solid var(--line, #d8dee6); border-radius: 8px; background: var(--panel-2, #fbfcfd); color: var(--ink, #1c2530);
  font: 500 12px/1.2 inherit; font-family: inherit; text-align: center; cursor: pointer; transition: background .12s, border-color .12s; }
.qp-tile .qp-ico { width: 22px; height: 22px; color: var(--accent, #2563eb); }
.qp-tile:hover { background: var(--hover, #eef1f5); border-color: var(--btn-hover-line, #c9ced6); }
.qp-tile.on { background: var(--accent-soft, #dbe7fe); border-color: var(--accent, #2563eb); }
.qp-tile:focus-visible, .qp-btn:focus-visible, .qp-go:focus-visible { outline: 2px solid var(--accent, #2563eb); outline-offset: 1px; }
.qp-field { display: flex; align-items: center; gap: 8px; margin: 0; padding: 0 4px 0 10px; height: 36px; border: 1px solid var(--line, #d8dee6);
  border-radius: 8px; background: var(--field, #fff); color: var(--ink-soft, #5b6675); cursor: text; min-width: 0; }
.qp-field:focus-within { border-color: var(--accent, #2563eb); box-shadow: 0 0 0 3px var(--accent-soft, #dbe7fe); }
#panel-qet .qp-field input { flex: 1; min-width: 0; border: 0; outline: 0; background: none; padding: 0; margin: 0; font: inherit; color: var(--ink, #1c2530); box-shadow: none; }
.qp-go { display: flex; align-items: center; justify-content: center; width: 28px; height: 26px; flex: none; border: 1px solid var(--line, #d8dee6);
  border-radius: 6px; background: var(--panel-2, #fbfcfd); color: var(--ink-soft, #5b6675); cursor: pointer; padding: 0; }
.qp-go:hover { color: var(--accent, #2563eb); border-color: var(--accent, #2563eb); }
.qp-go .qp-ico { width: 15px; height: 15px; }
.qp-rep { display: flex; align-items: center; gap: 6px; margin-top: 6px; }
#panel-qet .qp-btn, #panel-qet .qp-tile { margin: 0; }
.qp-rep .qp-field { flex: 1; }
.qp-btn { display: inline-flex; align-items: center; gap: 6px; height: 36px; box-sizing: border-box; padding: 0 12px; border: 1px solid var(--line, #d8dee6); border-radius: 8px;
  background: var(--field, #fff); color: var(--ink, #1c2530); font: inherit; cursor: pointer; white-space: nowrap; }
.qp-btn:hover { background: var(--hover, #eef1f5); }
.qp-btn .qp-ico { color: var(--ink-soft, #5b6675); }
.qp-btn.danger { color: var(--danger-ink, #d1242f); border-color: color-mix(in srgb, var(--danger-ink, #d1242f) 35%, var(--line, #d8dee6)); background: var(--field, #fff); }
.qp-btn.danger:hover { background: var(--error-bg, #fbe4e2); }
.qp-tools { display: flex; flex-wrap: wrap; gap: 6px; }
#qet-output.qp-out { margin-top: 16px; }
#qet-output.qp-out > .hint:only-child { border: 1px dashed var(--line, #d8dee6); border-radius: 8px; padding: 10px 12px; margin: 0; }
`;
  document.head.appendChild(st);
})();


// ---- rename a folio (explorer: double-click, ⋯ > Renommer, or F2) -------------------------
// One update_folio {title} call: a revision in the History (undoable), the
// title block and the explorer follow.

const FR_TEXT = {
  fr: { menu: "Renommer le folio", hint: "Double-cliquer (ou F2) pour renommer", empty: "Le titre du folio ne peut pas être vide.", done: "Folio renommé : {title}" },
  en: { menu: "Rename folio", hint: "Double-click (or F2) to rename", empty: "The folio title cannot be empty.", done: "Folio renamed: {title}" },
  de: { menu: "Blatt umbenennen", hint: "Doppelklick (oder F2) zum Umbenennen", empty: "Der Blatttitel darf nicht leer sein.", done: "Blatt umbenannt: {title}" },
  es: { menu: "Renombrar el folio", hint: "Doble clic (o F2) para renombrar", empty: "El título del folio no puede estar vacío.", done: "Folio renombrado: {title}" },
  it: { menu: "Rinomina il foglio", hint: "Doppio clic (o F2) per rinominare", empty: "Il titolo del foglio non può essere vuoto.", done: "Foglio rinominato: {title}" },
};
function frText(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  let s = (FR_TEXT[lang] || FR_TEXT.en)[k] || FR_TEXT.fr[k];
  if (params) s = s.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return s;
}

function startFolioRename(nameEl, d) {
  const row = nameEl.closest(".ex-row");
  if (!row || row.classList.contains("renaming")) return;
  row.classList.add("renaming");
  const prefix = (nameEl.textContent.match(/^\d+\.\s*/) || [""])[0];
  const input = document.createElement("input");
  input.type = "text";
  input.className = "ex-rename";
  input.value = d.title || "";
  input.maxLength = 120;
  input.setAttribute("aria-label", frText("menu"));
  nameEl.textContent = prefix;
  nameEl.appendChild(input);
  input.focus();
  input.select();
  let done = false;
  const finish = async (save) => {
    if (done) return;
    done = true;
    const title = input.value.trim();
    if (save && !title) { setStatus(frText("empty"), "warn"); save = false; }
    if (!save || title === (d.title || "")) { row.classList.remove("renaming"); renderExplorer(); return; }
    await folioTool("update_folio", { diagram_id: d.id, fields: { title } }, frText("done", { title }));
  };
  input.addEventListener("keydown", (e) => {
    e.stopPropagation();  // no editor shortcut (Delete, Ctrl+A…) while typing
    if (e.key === "Enter") { e.preventDefault(); finish(true); }
    else if (e.key === "Escape") { e.preventDefault(); finish(false); }
  });
  input.addEventListener("blur", () => finish(true));
  input.addEventListener("click", (e) => e.stopPropagation());
  input.addEventListener("pointerdown", (e) => e.stopPropagation());
}

// F2 = rename the open folio
document.addEventListener("keydown", (e) => {
  if (e.key !== "F2" || typingInField(e) || !state.projectId || !state.diagramId || editorShortcutsBlocked()) return;
  const el = document.querySelector(`.ex-folio .ex-name[data-folio-id="${CSS.escape(state.diagramId)}"]`);
  const d = (explorer.folios[state.projectId] || []).find((x) => x.id === state.diagramId);
  if (el && d) { e.preventDefault(); startFolioRename(el, d); }
});

(function injectRenameStyles() {
  const st = document.createElement("style");
  st.textContent = `
.ex-rename { width: calc(100% - 22px); min-width: 60px; font: inherit; padding: 1px 5px; margin: -2px 0; border: 1px solid var(--accent, #2563eb);
  border-radius: 4px; background: var(--field, #fff); color: var(--ink, #1c2530); outline: none; box-shadow: 0 0 0 2px var(--accent-soft, #dbe7fe); }
.ex-row.renaming .ex-name { flex: 1; white-space: nowrap; overflow: visible; }
.ex-row.renaming .ex-menu-wrap, .ex-row.renaming .ex-badge { display: none; }
`;
  document.head.appendChild(st);
})();


// ---- element texts: reference / informations shown next to a symbol -------------------
// Every text comes from get_folio_layout (devices[].texts, QET dynamic
// element texts). Drawn above the wires; when ONE element is selected its
// texts get a dashed frame and can be dragged: one move_device_text call
// per drop (an undoable revision). The Inspector lists them (show another
// information, font size, hide, reset). The same tools are in the catalog,
// so the AI assistant can do all of it too.

const DT_TEXT = {
  fr: { title: "Textes affichés", tip: "Glisser pour déplacer ce texte", add: "Afficher une information…", free: "Texte libre…",
        freePrompt: "Texte à afficher (%{function}, %{location}… reprennent les informations de l'élément)", reset: "Réinitialiser",
        resetTip: "Revenir au repère seul, à sa place par défaut", hide: "Ne plus afficher", size: "Taille",
        moved: "Texte déplacé.", added: "Texte ajouté.", removed: "Texte masqué.", resetDone: "Textes réinitialisés.",
        hint: "Glissez un texte sur le schéma pour le déplacer.", def: "(position par défaut)" },
  en: { title: "Displayed texts", tip: "Drag to move this text", add: "Show an information…", free: "Free text…",
        freePrompt: "Text to display (%{function}, %{location}… follow the element's informations)", reset: "Reset",
        resetTip: "Back to the label only, at its default place", hide: "Hide", size: "Size",
        moved: "Text moved.", added: "Text added.", removed: "Text hidden.", resetDone: "Texts reset.",
        hint: "Drag a text on the schematic to move it.", def: "(default position)" },
};
function dtText(k) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  return (DT_TEXT[lang] || DT_TEXT.en)[k] || DT_TEXT.fr[k];
}
const DT_INFOS = [
  ["label", "Repère"], ["function", "Fonction"], ["location", "Localisation"], ["plant", "Installation"],
  ["comment", "Commentaire"], ["designation", "Désignation"], ["description", "Description"],
  ["manufacturer", "Fabricant"], ["manufacturer_reference", "Référence fabricant"], ["supplier", "Fournisseur"],
  ["quantity", "Quantité"],
];
const dtInfoLabel = (name) => (DT_INFOS.find(([k]) => k === name) || [name, name])[1];

function dtScenePos(dev, tx) {
  const [rx, ry] = rotatePt(tx.x, tx.y, dev.orientation || 0);
  return { x: dev.x + rx, y: dev.y + ry };
}

function drawDeviceTexts(svg, items) {
  const layer = svgEl(NS, "g", { class: "dev-texts" });
  svg.appendChild(layer);
  for (const it of items) if (it.conductorText) layer.appendChild(it.conductorText);
  items = items.filter((it) => !it.conductorText);
  const single = state.selection.size === 1 ? [...state.selection][0] : null;
  for (const { dev, texts } of items) {
    for (const tx of texts) {
      const editable = single === dev.id && state.mode === "select";
      // an empty information is invisible (as in QET), except on the
      // selected element, where a placeholder shows where it will appear
      if (!tx.value && !editable) continue;
      const p = dtScenePos(dev, tx);
      const el = svgEl(NS, "text", {
        class: "ref dev-text" + (editable ? " editable" : "") + (tx.value ? "" : " empty"), x: p.x + 3, y: p.y + 3,
        "font-size": tx.size || 9, "dominant-baseline": "hanging", "data-text-id": tx.id, "data-device-id": dev.id,
      });
      if (tx.rotation) el.setAttribute("transform", `rotate(${tx.rotation} ${p.x} ${p.y})`);
      String(tx.value || `‹${tx.source === "info" ? dtInfoLabel(tx.info_name) : "…"}›`).split("\n").forEach((line, i) => {
        const ts = svgEl(NS, "tspan", { x: p.x + 3, dy: i ? "1.15em" : 0 });
        ts.textContent = line;
        el.appendChild(ts);
      });
      if (editable) {
        const ti = document.createElementNS(NS, "title");
        ti.textContent = `${dtText("tip")} — ${tx.source === "info" ? dtInfoLabel(tx.info_name) : tx.text}`;
        el.appendChild(ti);
      }
      el.addEventListener("pointerdown", (evt) => onDeviceTextDown(evt, dev, tx, el));
      layer.appendChild(el);
      if (editable) {
        try {
          const b = el.getBBox();
          const fr = svgEl(NS, "rect", { class: "dev-text-frame", x: b.x - 2, y: b.y - 1, width: b.width + 4, height: b.height + 2, rx: 2 });
          if (tx.rotation) fr.setAttribute("transform", el.getAttribute("transform"));
          layer.insertBefore(fr, el);
        } catch (e) { /* not rendered yet */ }
      }
    }
  }
}

function onDeviceTextDown(evt, dev, tx, el) {
  if (state.mode !== "select" || evt.button !== 0) return;
  const single = state.selection.size === 1 && state.selection.has(dev.id);
  if (!single || evt.shiftKey || evt.ctrlKey || evt.metaKey) { startDrag(evt, dev); return; }  // select / move the element
  evt.preventDefault();
  evt.stopPropagation();
  const start = svgPoint(evt);
  const frame = el.previousSibling && el.previousSibling.classList && el.previousSibling.classList.contains("dev-text-frame") ? el.previousSibling : null;
  const base = el.getAttribute("transform") || "";
  let dx = 0, dy = 0;
  el.classList.add("dragging");
  const move = (e) => {
    const p = svgPoint(e);
    dx = Math.round((p.x - start.x) * 2) / 2;
    dy = Math.round((p.y - start.y) * 2) / 2;
    const tr = `translate(${dx} ${dy}) ${base}`;
    el.setAttribute("transform", tr);
    if (frame) frame.setAttribute("transform", tr);
    setStatus(`${tx.source === "info" ? dtInfoLabel(tx.info_name) : "Texte"} : Δx ${dx >= 0 ? "+" : ""}${dx}, Δy ${dy >= 0 ? "+" : ""}${dy}`, "");
  };
  const up = async () => {
    window.removeEventListener("pointermove", move);
    el.classList.remove("dragging");
    if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) { renderCanvas(); return; }
    const r = await callTool("move_device_text", { device_id: dev.id, text_id: tx.id, dx, dy });
    if (await handleToolResult(r, dtText("moved"))) await refreshDiagram();
    else renderCanvas();
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up, { once: true });
}

async function renderDeviceTextsSection(container, dev) {
  const r = await callTool("get_device_texts", { device_id: dev.id });
  if (!r.ok || state.selectedDeviceId !== dev.id || !container.isConnected) return;
  const texts = r.data || [];
  const box = document.createElement("div");
  box.className = "inspector-field dt-section";
  box.innerHTML = `<label>${esc(dtText("title"))}</label>`;
  const list = document.createElement("div");
  list.className = "dt-list";
  for (const tx of texts) {
    const row = document.createElement("div");
    row.className = "dt-row";
    const what = tx.source === "info" ? dtInfoLabel(tx.info_name) : (tx.source === "composite" ? "Texte composé" : "Texte libre");
    row.innerHTML = `<span class="dt-what">${esc(what)}</span><span class="dt-val" title="${esc(tx.value)}">${esc(tx.value || "—")}${tx.default ? ` <em>${esc(dtText("def"))}</em>` : ""}</span>`;
    const size = document.createElement("input");
    size.type = "number"; size.min = 4; size.max = 72; size.step = 1; size.value = tx.size || 9;
    size.title = dtText("size"); size.className = "dt-size";
    size.onchange = async () => {
      if (tx.default) {  // materialize the label first, where it is shown
        await callTool("move_device_text", { device_id: dev.id, text_id: tx.id, dx: 0, dy: 0 });
      }
      const res = await callTool("update_device_text", { device_id: dev.id, text_id: tx.default ? "label" : tx.id, size: +size.value });
      if (await handleToolResult(res, dtText("moved"))) await refreshDiagram();
    };
    const del = document.createElement("button");
    del.className = "dt-del"; del.textContent = "×"; del.title = dtText("hide");
    del.disabled = tx.default;
    del.onclick = async () => {
      const res = await callTool("delete_device_text", { device_id: dev.id, text_id: tx.id });
      if (await handleToolResult(res, dtText("removed"))) { await refreshDiagram(); }
    };
    row.append(size, del);
    list.appendChild(row);
  }
  box.appendChild(list);
  const actions = document.createElement("div");
  actions.className = "dt-actions";
  const sel = document.createElement("select");
  sel.innerHTML = `<option value="">${esc(dtText("add"))}</option>` +
    DT_INFOS.filter(([k]) => !texts.some((x) => x.source === "info" && x.info_name === k))
      .map(([k, lab]) => `<option value="${k}">${esc(lab)}</option>`).join("") +
    `<option value="__free">${esc(dtText("free"))}</option>`;
  sel.onchange = async () => {
    const v = sel.value;
    sel.value = "";
    let params = { device_id: dev.id };
    if (v === "__free") {
      const text = prompt(dtText("freePrompt"), "");
      if (!text) return;
      params.text = text;
    } else if (v) params.info_name = v;
    else return;
    const res = await callTool("add_device_text", params);
    if (await handleToolResult(res, dtText("added"))) await refreshDiagram();
  };
  const reset = document.createElement("button");
  reset.textContent = dtText("reset");
  reset.title = dtText("resetTip");
  reset.onclick = async () => {
    const res = await callTool("reset_device_texts", { device_id: dev.id });
    if (await handleToolResult(res, dtText("resetDone"))) await refreshDiagram();
  };
  actions.append(sel, reset);
  box.appendChild(actions);
  const hint = document.createElement("p");
  hint.className = "hint dt-hint";
  hint.textContent = dtText("hint");
  box.appendChild(hint);
  const old = container.querySelector(".dt-section");
  if (old) old.replaceWith(box); else container.prepend(box);
}

{
  const baseExtras = fillDeviceExtras;
  fillDeviceExtras = async function (container, dev) {
    await baseExtras.apply(this, arguments);
    if (state.selectedDeviceId === dev.id) await renderDeviceTextsSection(container, dev);
  };
}

(function injectDeviceTextStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas .dev-text { user-select: none; }
#canvas .dev-text.editable { cursor: move; }
#canvas .dev-text.dragging { opacity: .75; }
#canvas .dev-text.empty { fill: var(--ink-soft, #5b6675); font-style: italic; opacity: .8; }
#canvas .dev-text-frame { fill: var(--accent-soft, #dbe7fe); fill-opacity: .45; stroke: var(--sel, #1f6feb); stroke-width: .8;
  stroke-dasharray: 3 2; vector-effect: non-scaling-stroke; pointer-events: none; }
.dt-list { display: flex; flex-direction: column; gap: 4px; margin-top: 4px; }
.dt-row { display: grid; grid-template-columns: 92px 1fr 52px 26px; gap: 6px; align-items: center; font-size: 12px; }
.dt-what { color: var(--ink-soft, #5b6675); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dt-val { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dt-val em { font-weight: 400; color: var(--ink-soft, #5b6675); font-size: 11px; }
.dt-size { width: 52px; padding: 2px 4px; }
.dt-del { padding: 0; height: 24px; border: 1px solid var(--line, #d8dee6); border-radius: 5px; background: var(--field, #fff); color: var(--danger-ink, #d1242f); cursor: pointer; }
.dt-del:disabled { opacity: .35; cursor: default; }
.dt-actions { display: flex; gap: 6px; margin-top: 8px; }
.dt-actions select { flex: 1; min-width: 0; }
.dt-hint { padding: 4px 0 0 !important; margin: 0; }
`;
  document.head.appendChild(st);
})();


// ---- branch onto a wire (T-junction) ------------------------------------------------------
// Connect mode: terminal then wire (or wire then terminal) = one
// connect_to_conductor call: a junction dot on the wire, the wire split in
// two (number, properties and path kept), the terminal wired to the dot.
// Deleting a branch later tidies the junction (removed / wires merged back).

const BR_TEXT = {
  fr: { wireFirst: "Fil choisi : cliquez maintenant la borne à raccorder sur ce fil (Échap pour annuler).",
        done: "Dérivation créée sur le fil {num}.", target: "Cliquer pour raccorder la borne choisie sur ce fil (jonction)" },
  en: { wireFirst: "Wire picked: now click the terminal to branch onto it (Esc to cancel).",
        done: "Branch created on wire {num}.", target: "Click to branch the picked terminal onto this wire (junction)" },
};
function brText(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  let s = (BR_TEXT[lang] || BR_TEXT.en)[k] || BR_TEXT.fr[k];
  if (params) s = s.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return s;
}

function onWirePickForBranch(c, p) {
  if (state.connectPick) {
    const a = state.connectPick;
    state.connectPick = null;
    branchOntoWire(a, c.id, p.x, p.y);
    return;
  }
  state.wirePick = { conductorId: c.id, x: p.x, y: p.y };
  setStatus(brText("wireFirst"), "");
  renderCanvas();
}

async function branchOntoWire(term, conductorId, x, y) {
  const c = state.conductors.find((w) => w.id === conductorId);
  const r = await callTool("connect_to_conductor", {
    terminal: { device_id: term.deviceId, terminal_id: term.terminalId }, conductor_id: conductorId, x, y,
  });
  if (await handleToolResult(r, brText("done", { num: (c && c.num) || "—" }))) await refreshDiagram();
  else renderCanvas();
}

// visual cue: once a terminal (or a wire) is picked in connect mode, wires
// under the pointer light up as possible targets
{
  const baseRender2 = renderCanvas;
  renderCanvas = function () {
    baseRender2.apply(this, arguments);
    const svg = document.getElementById("canvas");
    if (!svg) return;
    if (state.mode !== "connect") state.wirePick = null;
    // junction = a filled dot (QET's "filling:black", not carried by the layout primitives)
    for (const d of state.devices) {
      if (!/114_connections\/bod\.elmt$/.test(d.qet_type || "")) continue;
      const g = svg.querySelector(`.device-box[data-id="${CSS.escape(d.id)}"]`);
      if (g) { g.classList.add("junction"); g.querySelectorAll(".device-symbol ellipse").forEach((e) => e.classList.add("junction-dot")); }
    }
    svg.classList.toggle("wire-target", state.mode === "connect" && !!state.connectPick);
    if (state.mode === "connect" && state.connectPick) {
      svg.querySelectorAll(".conductor-hit > title").forEach((tt) => { tt.textContent = brText("target"); });
    }
    if (state.wirePick) {
      const hp = svg.querySelector(`.conductor-hit[data-cid="${CSS.escape(state.wirePick.conductorId)}"]`);
      if (hp) hp.classList.add("picked");
    }
  };
}
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && state.wirePick) { state.wirePick = null; renderCanvas(); }
}, true);

(function injectBranchStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas.wire-target .conductor-hit { cursor: crosshair; }
#canvas .junction-dot { fill: var(--draw, #111) !important; }
#canvas.wire-target .conductor-hit:hover, #canvas .conductor-hit.picked { stroke: var(--sel, #1f6feb); stroke-opacity: .35; }
`;
  document.head.appendChild(st);
})();


// ---- junction appearance (Affichage > Jonctions) -----------------------------------------
// Screen display only: the junction element and the potential stay in the
// project (and in the .qet export). Remembered per browser.

const JS_TEXT = {
  fr: { label: "Jonctions", filled: "Point plein", small: "Petit point", hollow: "Cercle vide", hidden: "Masquées" },
  en: { label: "Junctions", filled: "Filled dot", small: "Small dot", hollow: "Hollow circle", hidden: "Hidden" },
  de: { label: "Verbindungspunkte", filled: "Gefüllter Punkt", small: "Kleiner Punkt", hollow: "Leerer Kreis", hidden: "Ausgeblendet" },
  es: { label: "Uniones", filled: "Punto relleno", small: "Punto pequeño", hollow: "Círculo vacío", hidden: "Ocultas" },
  it: { label: "Giunzioni", filled: "Punto pieno", small: "Punto piccolo", hollow: "Cerchio vuoto", hidden: "Nascoste" },
};
const JS_STYLES = ["filled", "small", "hollow", "hidden"];
function jsText(k) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  return (JS_TEXT[lang] || JS_TEXT.en)[k] || JS_TEXT.fr[k];
}
function junctionStyle() {
  try { const v = localStorage.getItem("etap.junctionStyle"); return JS_STYLES.includes(v) ? v : "filled"; } catch (e) { return "filled"; }
}
function applyJunctionStyle(v) {
  const svg = document.getElementById("canvas");
  if (!svg) return;
  for (const s of JS_STYLES) svg.classList.toggle("junction-" + s, s === v);
}
(function installJunctionPref() {
  const menu = document.getElementById("prefs-menu");
  if (!menu || document.getElementById("pref-junction")) return;
  const row = document.createElement("label");
  row.className = "pref-row";
  row.innerHTML = `<span data-js="label"></span><select id="pref-junction">${JS_STYLES.map((s) => `<option value="${s}" data-js="${s}"></option>`).join("")}</select>`;
  const reset = document.getElementById("dock-reset");
  menu.insertBefore(row, reset || null);
  const sel = row.querySelector("select");
  const texts = () => row.querySelectorAll("[data-js]").forEach((el) => { el.textContent = jsText(el.dataset.js); });
  texts();
  sel.value = junctionStyle();
  sel.addEventListener("change", () => {
    try { localStorage.setItem("etap.junctionStyle", sel.value); } catch (e) { /* private mode: this session only */ }
    applyJunctionStyle(sel.value);
  });
  applyJunctionStyle(sel.value);
  if (typeof onLanguageChange === "function") onLanguageChange(texts);
})();

(function injectJunctionStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas.junction-small .junction-dot { transform: scale(.55); transform-box: fill-box; transform-origin: center; }
#canvas.junction-hollow .junction-dot { fill: var(--canvas-bg, #fff) !important; stroke: var(--draw, #111); stroke-width: 1; }
#canvas.junction-hidden .junction .device-symbol { display: none; }
`;
  document.head.appendChild(st);
})();


// ---- distribution diagrams: single-line wires, folio type, distribution <-> schematic links ----
// * single-line wires (QET "unifilaire"): the marks (one stroke per
//   conductor, dot = N, bar = PE) come from get_folio_layout (conductors[].marks,
//   same drawing as QET); thick bus wires (condsize) drawn thicker.
// * a folio marked "schéma de distribution" (explorer ⋯ menu): its devices are
//   linked by designation to the schematic folios (Inspector: go to the
//   other representation; DRC: missing / differing items).

const SL_PRESETS = ["3P+N+PE", "3P+PE", "3P+N", "3P", "3P+PEN", "P+N+PE", "P+N", "P+PEN", "2P+PE", "2P"];

{
  const baseRender3 = renderCanvas;
  renderCanvas = function () {
    baseRender3.apply(this, arguments);
    const svg = document.getElementById("canvas");
    if (!svg || !state.layout) return;
    const drag = state.drag && state.drag.moved ? state.drag : null;
    const moving = drag ? new Set([drag.deviceId, ...(drag.group || []).map((m) => m.id)]) : new Set();
    const g = svgEl(NS, "g", { class: "singleline-marks", "pointer-events": "none" });
    for (const c of state.layout.conductors || []) {
      if (!c.marks || !c.marks.length || moving.has(c.device1_id) || moving.has(c.device2_id)) continue;
      for (const m of c.marks) {
        g.appendChild(m.t === "line"
          ? svgEl(NS, "line", { x1: m.x1, y1: m.y1, x2: m.x2, y2: m.y2, class: "sl-mark" })
          : svgEl(NS, "circle", { cx: m.cx, cy: m.cy, r: m.r, class: "sl-dot" }));
      }
    }
    const hits = svg.querySelector(".conductor-hit");
    if (hits) svg.insertBefore(g, hits); else svg.appendChild(g);
  };
}

// conductor Inspector: single-line representation
{
  const baseCondEditor = renderConductorEditor;
  renderConductorEditor = function (panel, c) {
    baseCondEditor.apply(this, arguments);
    const lay = state.layoutConductors[c.id] || {};
    const sl = lay.singleline;
    const box = document.createElement("div");
    box.className = "inspector-field sl-box";
    box.innerHTML = `<label>Représentation unifilaire</label>
      <div class="sl-row"><select id="sl-preset">
        <option value="">Multifilaire (un trait par conducteur)</option>
        ${SL_PRESETS.map((p) => `<option value="${p}">Unifilaire ${p}</option>`).join("")}
        ${sl && !sl.preset ? `<option value="__custom" selected>Unifilaire (${sl.phases} ph.${sl.neutral ? " + N" : ""}${sl.ground ? " + PE" : ""})</option>` : ""}
      </select><label class="check"><input type="checkbox" id="sl-all"> tous les fils du folio</label></div>`;
    const sel = box.querySelector("#sl-preset");
    sel.value = sl ? (sl.preset || "__custom") : "";
    sel.onchange = async () => {
      if (sel.value === "__custom") return;
      const all = box.querySelector("#sl-all").checked;
      const ids = all ? (state.layout.conductors || []).map((x) => x.id) : [c.id];
      const params = sel.value ? { conductor_ids: ids, conductors: sel.value } : { conductor_ids: ids, single: false };
      const r = await callTool("set_conductor_singleline", params);
      if (await handleToolResult(r, sel.value ? `Fil${ids.length > 1 ? "s" : ""} en unifilaire ${sel.value}.` : "Fil en multifilaire.")) await refreshDiagram();
    };
    const first = panel.querySelector(".inspector-field");
    if (first && first.nextSibling) panel.insertBefore(box, first.nextSibling); else panel.appendChild(box);
  };
}

// explorer: folio type (distribution / schematic) in the ⋯ menu, and a tag
function isDistributionFolio(d) { return d && d.kind === "distribution"; }
async function setFolioType(d, kind) {
  let conductors;
  if (kind === "distribution" && confirm("Passer aussi tous les fils de ce folio en unifilaire 3P+N+PE ?")) conductors = "3P+N+PE";
  await folioTool("set_folio_type", { diagram_id: d.id, type: kind, ...(conductors ? { conductors } : {}) },
    kind === "distribution" ? "Folio marqué comme schéma de distribution." : "Folio marqué comme schéma multifilaire.");
}
{
  const baseExplorer = renderExplorer;
  renderExplorer = function () {
    baseExplorer.apply(this, arguments);
    const wrap = document.getElementById("folio-tabs");
    if (!wrap || !state.projectId) return;
    const folios = explorer.folios[state.projectId] || [];
    // folio rows of the open project, in order (the current project's block)
    const rows = [];
    let inCurrent = false;
    for (const el of wrap.children) {  // only the open project's block (folio ids repeat across projects)
      if (el.classList.contains("ex-project")) inCurrent = el.classList.contains("current");
      else if (inCurrent && el.classList.contains("ex-folio") && el.querySelector(".ex-name[data-folio-id]")) rows.push(el);
    }
    for (const r of rows) {
      const id = r.querySelector(".ex-name").dataset.folioId;
      const d = folios.find((x) => x.id === id);
      if (!d) continue;
      if (isDistributionFolio(d) && !r.querySelector(".ex-kind")) {
        const tag = document.createElement("span");
        tag.className = "ex-kind";
        tag.textContent = "Distribution";
        tag.title = "Schéma de distribution (unifilaire), lié par repère aux folios multifilaires";
        r.querySelector(".ex-name").after(tag);
      }
      const menu = r.querySelector(".ex-menu");
      if (menu && !menu.querySelector(".ex-menu-item.ft")) {
        const b = document.createElement("button");
        b.className = "ex-menu-item ft";
        const toDist = !isDistributionFolio(d);
        b.innerHTML = `<span class="ex-menu-icon">⊤</span>${toDist ? "Marquer comme schéma de distribution" : "Marquer comme schéma multifilaire"}`;
        b.title = toDist ? "Folio unifilaire de distribution : ses éléments sont liés par repère aux folios multifilaires" : "Folio multifilaire ordinaire";
        b.onclick = (e) => { e.stopPropagation(); menu.hidden = true; setFolioType(d, toDist ? "distribution" : "schematic"); };
        menu.insertBefore(b, menu.children[1] || null);
      }
    }
  };
}

// device Inspector: the same item on the other kind of folio
async function renderCounterparts(container, dev) {
  const folios = explorer.folios[state.projectId] || [];
  if (!folios.some(isDistributionFolio)) return;
  const r = await callTool("get_counterparts", { device_id: dev.id });
  if (!r.ok || state.selectedDeviceId !== dev.id || !container.isConnected) return;
  const here = folios.find((f) => f.id === dev.diagram_id);
  const onDist = isDistributionFolio(here);
  const box = document.createElement("div");
  box.className = "inspector-field cp-section";
  box.innerHTML = `<label>${onDist ? "Sur le schéma multifilaire" : "Sur le schéma de distribution"}</label>`;
  const list = r.data || [];
  if (!list.length) {
    box.insertAdjacentHTML("beforeend", `<p class="hint" style="padding:2px 0">Aucun élément « ${esc(dev.reference || "")} » ${onDist ? "sur les folios multifilaires" : "sur le schéma de distribution"}.</p>`);
  }
  for (const o of list) {
    const f = folios.find((x) => x.id === o.diagram_id);
    const b = document.createElement("button");
    b.className = "cp-go";
    b.textContent = `→ ${o.reference} · ${(o.position || "").replace(/-/, " · ") || (f && f.title) || ""}`;
    b.title = `Aller à ${o.reference} sur le folio ${(f && f.title) || ""}`;
    b.onclick = () => goToEntity(o.id);
    box.appendChild(b);
  }
  const old = container.querySelector(".cp-section");
  if (old) old.replaceWith(box); else container.prepend(box);
}
{
  const baseExtras2 = fillDeviceExtras;
  fillDeviceExtras = async function (container, dev) {
    await baseExtras2.apply(this, arguments);
    if (state.selectedDeviceId === dev.id) await renderCounterparts(container, dev);
  };
}

(function injectDistributionStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas .sl-mark { stroke: var(--draw, #111); stroke-width: 1; }
#canvas .sl-dot { fill: var(--draw, #111); }
.sl-row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.sl-row select { flex: 1; min-width: 160px; }
.sl-row .check { font-size: 11px; color: var(--ink-soft, #5b6675); display: inline-flex; gap: 4px; align-items: center; margin: 0; }
.ex-kind { margin-left: 6px; padding: 0 6px; border-radius: 8px; font: 600 10px/16px system-ui, sans-serif; color: var(--accent, #2563eb);
  background: var(--accent-soft, #dbe7fe); flex: none; }
.cp-go { display: block; margin: 3px 0; padding: 4px 8px; border: 1px solid var(--line, #d8dee6); border-radius: 6px; background: var(--field, #fff);
  color: var(--accent, #2563eb); cursor: pointer; font: inherit; font-size: 12px; text-align: left; }
.cp-go:hover { background: var(--hover, #eef1f5); }
`;
  document.head.appendChild(st);
})();


// ---- cross-references (QET CrossRefItem) ------------------------------------------------
// get_folio_layout().xrefs: under each master with linked slaves, the cross
// (NO | NC columns) or the contact comb; under each slave, its master's
// position "(1-B2)". Click a position to jump to that contact / master.
// Display settings: project properties > "Références croisées".

function xrefArcPath(p) {
  const rx = p.w / 2, ry = p.h / 2, cx = p.x + rx, cy = p.y + ry;
  const a0 = (p.start * Math.PI) / 180, a1 = ((p.start + p.angle) * Math.PI) / 180;
  const x0 = cx + rx * Math.cos(a0), y0 = cy - ry * Math.sin(a0), x1 = cx + rx * Math.cos(a1), y1 = cy - ry * Math.sin(a1);
  return `M${x0},${y0} A${rx},${ry} 0 ${Math.abs(p.angle) > 180 ? 1 : 0} ${p.angle > 0 ? 0 : 1} ${x1},${y1}`;
}

{
  const baseRender4 = renderCanvas;
  renderCanvas = function () {
    baseRender4.apply(this, arguments);
    const svg = document.getElementById("canvas");
    if (!svg || !state.layout || !state.layout.xrefs) return;
    const moving = state.drag && state.drag.moved;
    const layer = svgEl(NS, "g", { class: "xrefs" });
    for (const item of state.layout.xrefs) {
      if (moving) continue;  // positions are recomputed once the move is saved
      const g = svgEl(NS, "g", { class: `xref xref-${item.role}`, "data-id": item.device_id });
      for (const p of item.prims) {
        if (p.t === "line") g.appendChild(svgEl(NS, "line", { x1: p.x1, y1: p.y1, x2: p.x2, y2: p.y2 }));
        else if (p.t === "polyline") g.appendChild(svgEl(NS, "polyline", { points: p.pts.map((q) => q.join(",")).join(" ") }));
        else if (p.t === "arc") g.appendChild(svgEl(NS, "path", { d: xrefArcPath(p) }));
        else if (p.t === "text") {
          const tx = svgEl(NS, "text", { x: p.x, y: p.y, "font-size": p.size || 5, "text-anchor": p.anchor || "start",
                                         class: p.target ? "xref-link" : "" });
          tx.textContent = p.text;
          if (p.target) {
            const ti = document.createElementNS(NS, "title");
            ti.textContent = "Aller à l'élément référencé";
            tx.appendChild(ti);
            tx.addEventListener("pointerdown", (e) => { e.stopPropagation(); });
            tx.addEventListener("click", (e) => { e.stopPropagation(); goToEntity(p.target); });
          }
          g.appendChild(tx);
        }
      }
      layer.appendChild(g);
    }
    svg.appendChild(layer);
  };
}

async function renderXrefSettings(panel) {
  const r = await callTool("get_xref_settings", {});
  if (!r.ok) return;
  const all = r.data || {};
  const box = document.createElement("div");
  box.className = "inspector-field xr-box";
  const TYPES = [["coil", "Bobines"], ["protection", "Protections"], ["commutator", "Commutateurs"]];
  box.innerHTML = `<label>Références croisées</label>
    <div class="xr-row"><span>Type de maître</span><select id="xr-type">${TYPES.map(([k, l]) => `<option value="${k}">${l}</option>`).join("")}</select></div>
    <div class="xr-row"><span>Représentation</span><select id="xr-display"><option value="cross">Croix</option><option value="contacts">Contacts</option></select></div>
    <div class="xr-row"><span>Position</span><select id="xr-snap"><option value="bottom">En bas du folio</option><option value="label">Sous l'élément</option></select></div>
    <div class="xr-row"><span>Décalage</span><input type="number" id="xr-offset" min="0" step="5"></div>
    <div class="xr-row"><span>Libellé maître</span><input type="text" id="xr-master" placeholder="%f-%l%c"></div>
    <div class="xr-row"><span>Libellé esclave</span><input type="text" id="xr-slave" placeholder="(%f-%l%c)"></div>
    <div class="xr-row"><span>Contacts de puissance</span><input type="checkbox" id="xr-power"></div>
    <div class="xr-row"><span>Noms des bornes</span><input type="checkbox" id="xr-tnames"></div>
    <div class="xr-row"><span>Préfixes</span><span class="xr-pref"><input type="text" id="xr-pp" placeholder="puiss."><input type="text" id="xr-dp" placeholder="tempo."><input type="text" id="xr-sp" placeholder="inv."></span></div>`;
  const $ = (id) => box.querySelector("#" + id);
  const fill = () => {
    const s = all[$("xr-type").value] || {};
    $("xr-display").value = s.displayhas || "cross";
    $("xr-snap").value = s.snapto || "bottom";
    $("xr-offset").value = s.offset || 0;
    $("xr-master").value = s.master_label || "%f-%l%c";
    $("xr-slave").value = s.slave_label || "(%f-%l%c)";
    $("xr-power").checked = (s.showpowerctc || "true") !== "false";
    $("xr-tnames").checked = s.showterminalname === "true";
    $("xr-pp").value = s.powerprefix || ""; $("xr-dp").value = s.delayprefix || ""; $("xr-sp").value = s.switchprefix || "";
  };
  $("xr-type").onchange = fill;
  fill();
  const save = document.createElement("button");
  save.textContent = "Appliquer aux références croisées";
  save.onclick = async () => {
    const settings = {
      displayhas: $("xr-display").value, snapto: $("xr-snap").value, offset: String(+$("xr-offset").value || 0),
      master_label: $("xr-master").value || "%f-%l%c", slave_label: $("xr-slave").value || "(%f-%l%c)",
      showpowerctc: $("xr-power").checked, showterminalname: $("xr-tnames").checked,
      powerprefix: $("xr-pp").value, delayprefix: $("xr-dp").value, switchprefix: $("xr-sp").value,
    };
    const res = await callTool("set_xref_settings", { type: $("xr-type").value, settings });
    if (await handleToolResult(res, "Références croisées mises à jour.")) { all[$("xr-type").value] = res.data[$("xr-type").value]; await refreshDiagram(); }
  };
  box.appendChild(save);
  panel.appendChild(box);
}
{
  const baseProps = openProjectProperties;
  openProjectProperties = async function () {
    await baseProps.apply(this, arguments);
    const panel = document.getElementById("panel-inspector");
    if (panel && !panel.querySelector(".xr-box")) await renderXrefSettings(panel);
  };
}

(function injectXrefStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas .xref line, #canvas .xref polyline, #canvas .xref path { stroke: var(--draw, #111); stroke-width: .5; fill: none; }
#canvas .xref text { fill: var(--draw, #111); font-family: sans-serif; }
#canvas .xref text.xref-link { cursor: pointer; }
#canvas .conductor-num:not(.editable) { pointer-events: none; }
#canvas .conductor-num.editable { cursor: move; text-decoration: underline dotted; }
#canvas .conductor-line2 { fill: none; pointer-events: none; }
#canvas .xref text.xref-link:hover { fill: var(--sel, #1f6feb); text-decoration: underline; }
.xr-row { display: grid; grid-template-columns: 130px 1fr; gap: 6px; align-items: center; margin: 4px 0; font-size: 12px; }
.xr-row > span:first-child { color: var(--ink-soft, #5b6675); }
.xr-row input[type=checkbox] { justify-self: start; }
.xr-pref { display: flex; gap: 4px; } .xr-pref input { width: 33%; min-width: 0; }
.xr-box button { margin-top: 6px; }
`;
  document.head.appendChild(st);
})();


// ---- symbol editor (QElectroTech's element editor, inside the app) ----------------------
// Opened from a selected element (Inspector: "Éditer le symbole"), from the
// palette ("Symboles du projet": + Nouveau symbole, ✎, 🗑) or by the AI
// assistant's tools (get_symbol / save_symbol / create_symbol...). Parts are
// QET's own XML primitives; saving updates every element using the symbol.

const SE_STYLES = {
  "line-style": ["normal", "dashed", "dotted", "dashdotted"],
  "line-weight": ["none", "thin", "normal", "hight", "eleve"],
  filling: ["none", "black", "white", "gray", "lightgray", "red", "green", "blue", "yellow", "orange", "brown", "cyan", "magenta", "purple"],
  color: ["black", "white", "gray", "lightgray", "red", "green", "blue", "yellow", "orange", "brown", "cyan", "magenta", "purple"],
};
const SE_WEIGHT = { none: 0, thin: 0.5, normal: 1, hight: 2, eleve: 5 };
const SE_TOOLS = [
  ["select", "↖", "Sélection (V)"], ["line", "╱", "Ligne (L)"], ["rect", "▭", "Rectangle (R)"], ["ellipse", "◯", "Ellipse (E)"],
  ["arc", "◜", "Arc (A)"], ["polygon", "⬠", "Polygone (P) — double-clic pour finir"], ["text", "T", "Texte (T)"],
  ["dynamic_text", "Aa", "Texte dynamique (repère, fonction…)"], ["terminal", "⊸", "Borne (B) — R pour la tourner"],
];
const SE_INFOS = ["label", "function", "location", "plant", "comment", "designation", "description", "manufacturer", "manufacturer_reference"];
const SE = { data: null, uri: null, sel: -1, tool: "select", snap: 5, undo: [], redo: [], view: null, poly: null,
             deviceId: null, termDir: "n", drag: null, dirty: false };

function seParseStyle(s) {
  const out = { "line-style": "normal", "line-weight": "normal", filling: "none", color: "black" };
  for (const kv of String(s || "").split(";")) { const [k, v] = kv.split(":").map((x) => (x || "").trim()); if (k && v) out[k] = v; }
  return out;
}
function seStyleStr(o) { return ["line-style", "line-weight", "filling", "color"].map((k) => `${k}:${o[k]}`).join(";"); }
const seN = (v, d = 0) => { const n = parseFloat(v); return Number.isFinite(n) ? n : d; };
// grid / snapping / window preferences, kept per browser (best effort)
const SE_PREFS_KEY = "etapx.symbolEditor";
const SE_PREFS = Object.assign({ show: true, style: "lines", grid: 5, major: 2, snapOn: true, snapStep: "grid", termGrid: true, win: null },
  (() => { try { return JSON.parse(localStorage.getItem(SE_PREFS_KEY) || "{}") || {}; } catch (e) { return {}; } })());
function seSavePrefs() { try { localStorage.setItem(SE_PREFS_KEY, JSON.stringify(SE_PREFS)); } catch (e) { /* storage unavailable */ } }
function seSnapStep() { return SE_PREFS.snapOn ? (SE_PREFS.snapStep === "grid" ? +SE_PREFS.grid : +SE_PREFS.snapStep) || 0 : 0; }
// terminals land on the folio grid (10) so the element connects on the schematic
const seTermStep = () => (SE_PREFS.termGrid ? 10 : undefined);
const seSnap = (v, step) => {
  const s = step === undefined ? seSnapStep() : step;
  return s ? +(Math.round(v / s) * s).toFixed(2) : Math.round(v * 10) / 10;
};

function sePush() { SE.undo.push(JSON.stringify(SE.data)); if (SE.undo.length > 100) SE.undo.shift(); SE.redo = []; SE.dirty = true; }
function seUndo(redo) {
  const from = redo ? SE.redo : SE.undo, to = redo ? SE.undo : SE.redo;
  if (!from.length) return;
  to.push(JSON.stringify(SE.data));
  SE.data = JSON.parse(from.pop());
  SE.sel = -1;
  seRender();
}

function seBBox() {
  const xs = [], ys = [];
  for (const p of SE.data.parts) {
    const a = p.attrs;
    if (p.tag === "line") { xs.push(seN(a.x1), seN(a.x2)); ys.push(seN(a.y1), seN(a.y2)); }
    else if (p.tag === "polygon") { for (let i = 1; a["x" + i] != null; i++) { xs.push(seN(a["x" + i])); ys.push(seN(a["y" + i])); } }
    else if (p.tag === "circle") { xs.push(seN(a.x), seN(a.x) + seN(a.diameter)); ys.push(seN(a.y), seN(a.y) + seN(a.diameter)); }
    else if (a.width != null) { xs.push(seN(a.x), seN(a.x) + seN(a.width)); ys.push(seN(a.y), seN(a.y) + seN(a.height)); }
    else { xs.push(seN(a.x)); ys.push(seN(a.y)); }
  }
  if (!xs.length) return { x0: -20, y0: -20, x1: 20, y1: 20 };
  return { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
}

function seFit() {
  const b = seBBox();
  const pad = 30;
  let w = Math.max(80, b.x1 - b.x0 + 2 * pad), h = Math.max(80, b.y1 - b.y0 + 2 * pad);
  const cv = document.getElementById("se-canvas");
  const cw = cv && cv.clientWidth, ch = cv && cv.clientHeight;
  if (cw && ch) {  // same units per pixel on both axes
    const k = Math.max(w / cw, h / ch);
    w = cw * k; h = ch * k;
    SE.cw = cw; SE.ch = ch;
  }
  SE.view = { x: (b.x0 + b.x1) / 2 - w / 2, y: (b.y0 + b.y1) / 2 - h / 2, w, h };
}

function seMove(p, dx, dy) {
  const a = p.attrs;
  const add = (k, d) => { if (a[k] != null) a[k] = String(+(seN(a[k]) + d).toFixed(2)); };
  if (p.tag === "line") { add("x1", dx); add("x2", dx); add("y1", dy); add("y2", dy); }
  else if (p.tag === "polygon") { for (let i = 1; a["x" + i] != null; i++) { add("x" + i, dx); add("y" + i, dy); } }
  else { add("x", dx); add("y", dy); }
}

function seArcPath(a) {
  const x = seN(a.x), y = seN(a.y), w = seN(a.width), h = seN(a.height), st = seN(a.start), an = seN(a.angle, 90);
  return xrefArcPath({ x, y, w, h, start: st, angle: an });
}

function seDrawPart(svg, p, i) {
  const a = p.attrs;
  const st = seParseStyle(a.style);
  // black follows the drawing ink of the theme (white on the dark canvas), as on the folio
  const ink = (c) => (c === "black" ? "currentColor" : c);
  const stroke = st["line-weight"] === "none" ? "none" : ink(st.color);
  const sw = SE_WEIGHT[st["line-weight"]] || 1;
  const fill = st.filling === "none" ? "none" : ink(st.filling);
  const common = { "data-idx": i, class: "se-part" + (i === SE.sel ? " sel" : "") };
  let el;
  if (p.tag === "line") el = svgEl(NS, "line", { ...common, x1: a.x1, y1: a.y1, x2: a.x2, y2: a.y2 });
  else if (p.tag === "rect") el = svgEl(NS, "rect", { ...common, x: a.x, y: a.y, width: Math.max(0, seN(a.width)), height: Math.max(0, seN(a.height)) });
  else if (p.tag === "ellipse") el = svgEl(NS, "ellipse", { ...common, cx: seN(a.x) + seN(a.width) / 2, cy: seN(a.y) + seN(a.height) / 2, rx: Math.abs(seN(a.width) / 2), ry: Math.abs(seN(a.height) / 2) });
  else if (p.tag === "circle") el = svgEl(NS, "circle", { ...common, cx: seN(a.x) + seN(a.diameter) / 2, cy: seN(a.y) + seN(a.diameter) / 2, r: Math.abs(seN(a.diameter) / 2) });
  else if (p.tag === "arc") el = svgEl(NS, "path", { ...common, d: seArcPath(a) });
  else if (p.tag === "polygon") {
    const pts = [];
    for (let k = 1; a["x" + k] != null; k++) pts.push(`${a["x" + k]},${a["y" + k]}`);
    el = svgEl(NS, a.closed === "false" ? "polyline" : "polygon", { ...common, points: pts.join(" ") });
  } else if (p.tag === "text" || p.tag === "input") {
    const m = /[^,]*,(\d+(?:\.\d+)?)/.exec(a.font || "");
    el = svgEl(NS, "text", { ...common, x: a.x, y: a.y, "font-size": m ? m[1] : (a.size || 9) });
    el.textContent = a.text || "texte";
    if (seN(a.rotation)) el.setAttribute("transform", `rotate(${seN(a.rotation)} ${a.x} ${a.y})`);
    el.style.fill = st.color === "black" ? "currentColor" : st.color;
    svg.appendChild(el);
    return;
  } else if (p.tag === "dynamic_text") {
    const info = /<info_name>([^<]*)<\/info_name>/.exec(p.inner || "");
    const m = /[^,]*,(\d+(?:\.\d+)?)/.exec(a.font || "");
    el = svgEl(NS, "text", { ...common, x: a.x, y: a.y, "font-size": m ? m[1] : 9, "dominant-baseline": "hanging", class: common.class + " se-dyn" });
    el.textContent = info ? `‹${info[1]}›` : (/<text>([^<]*)<\/text>/.exec(p.inner || "") || [0, "texte"])[1] || "texte";
    svg.appendChild(el);
    return;
  } else if (p.tag === "terminal") {
    const d = { n: [0, -1], s: [0, 1], e: [1, 0], w: [-1, 0] }[a.orientation || "n"] || [0, -1];
    const x = seN(a.x), y = seN(a.y);
    const g = svgEl(NS, "g", common);
    g.appendChild(svgEl(NS, "line", { x1: x, y1: y, x2: x + d[0] * 6, y2: y + d[1] * 6, class: "se-term-line" }));
    g.appendChild(svgEl(NS, "circle", { cx: x, cy: y, r: 1.6, class: "se-term-dot" }));  // where the wire attaches
    if (a.name) { const tt = svgEl(NS, "text", { x: x + 2, y: y - 2, class: "se-term-name" }); tt.textContent = a.name; g.appendChild(tt); }
    svg.appendChild(g);
    return;
  }
  if (!el) return;
  el.style.stroke = stroke; el.style.strokeWidth = String(sw); el.style.fill = fill;
  if (st["line-style"] === "dashed") el.style.strokeDasharray = "3 2";
  else if (st["line-style"] === "dotted") el.style.strokeDasharray = "0.6 1.6";
  else if (st["line-style"] === "dashdotted") el.style.strokeDasharray = "3 1.5 0.6 1.5";
  svg.appendChild(el);
}

function seRender() {
  const svg = document.getElementById("se-canvas");
  if (!svg || !SE.data) return;
  const v = SE.view;
  svg.setAttribute("viewBox", `${v.x} ${v.y} ${v.w} ${v.h}`);
  svg.innerHTML = "";
  seDrawGrid(svg, v);
  svg.appendChild(svgEl(NS, "path", { d: "M-4 0 H4 M0 -4 V4", class: "se-origin" }));
  SE.data.parts.forEach((p, i) => seDrawPart(svg, p, i));
  if (SE.poly) svg.appendChild(svgEl(NS, "polyline", { points: SE.poly.map((q) => q.join(",")).join(" "), class: "se-temp" }));
  if (SE.sel >= 0) {
    const el = svg.querySelector(`[data-idx="${SE.sel}"]`);
    if (el) { try { const b = el.getBBox(); svg.appendChild(svgEl(NS, "rect", { x: b.x - 1.5, y: b.y - 1.5, width: b.width + 3, height: b.height + 3, class: "se-selbox" })); } catch (e) { /* hidden */ } }
  }
  seRenderPanel();
}

// configurable grid (SE_PREFS): minor step, major lines every N steps,
// lines or dots; drawn with SVG patterns anchored on the hotspot (0, 0).
// A step too dense on screen (< 5 px) is doubled until readable.
function seDrawGrid(svg, v) {
  if (!SE_PREFS.show) return;
  const ppu = (svg.clientWidth || 800) / v.w;  // screen px per symbol unit
  const hair = 1 / ppu;
  let step = Math.max(0.5, +SE_PREFS.grid || 10);
  while (step * ppu < 5) step *= 2;
  const major = (+SE_PREFS.major || 0) > 1 ? (+SE_PREFS.grid || 10) * +SE_PREFS.major : 0;
  const defs = svgEl(NS, "defs", {});
  const pat = (id, size, cls) => {
    const pt = svgEl(NS, "pattern", { id, width: size, height: size, patternUnits: "userSpaceOnUse", x: 0, y: 0 });
    if (SE_PREFS.style === "dots") {
      const r = (cls === "maj" ? 1.6 : 1.1) * hair;
      for (const [cx, cy] of [[0, 0], [size, 0], [0, size], [size, size]]) pt.appendChild(svgEl(NS, "circle", { cx, cy, r, class: "se-gd-" + cls }));
    } else {
      pt.appendChild(svgEl(NS, "path", { d: `M ${size} 0 L 0 0 0 ${size}`, class: "se-gl-" + cls, "stroke-width": (cls === "maj" ? 1.2 : 0.7) * hair, fill: "none" }));
    }
    defs.appendChild(pt);
  };
  pat("se-pat-min", step, "min");
  const showMajor = major && major > step && major * ppu >= 12;
  if (showMajor) pat("se-pat-maj", major, "maj");
  svg.appendChild(defs);
  const g = svgEl(NS, "g", { class: "se-grid" });
  g.appendChild(svgEl(NS, "rect", { x: v.x, y: v.y, width: v.w, height: v.h, fill: "url(#se-pat-min)" }));
  if (showMajor) g.appendChild(svgEl(NS, "rect", { x: v.x, y: v.y, width: v.w, height: v.h, fill: "url(#se-pat-maj)" }));
  svg.appendChild(g);
}

function seSyncGridUi() {
  const $ = (id) => document.getElementById(id);
  if (!$("se-gridpop")) return;
  $("se-g-show").checked = !!SE_PREFS.show;
  $("se-g-style").value = SE_PREFS.style;
  $("se-g-step").value = SE_PREFS.grid;
  $("se-g-major").value = SE_PREFS.major;
  $("se-g-snap").checked = !!SE_PREFS.snapOn;
  $("se-g-snapstep").value = String(SE_PREFS.snapStep);
  $("se-g-snapstep").disabled = !SE_PREFS.snapOn;
  $("se-g-term").checked = !!SE_PREFS.termGrid;
  const b = $("se-grid-btn");
  if (b) b.querySelector(".se-grid-sum").textContent = `${SE_PREFS.show ? SE_PREFS.grid : "—"} · ${SE_PREFS.snapOn ? "aimant " + (seSnapStep()) : "libre"}`;
}

// ---- window: move (title bar), resize (edges / corners), maximize --------
function seApplyWin(win) {
  const el = document.querySelector("#se-backdrop .se-win");
  if (!el) return;
  const W = window.innerWidth, H = window.innerHeight;
  if (SE_PREFS.win && SE_PREFS.win.max) { Object.assign(el.style, { left: "0px", top: "0px", width: W + "px", height: H + "px" }); el.classList.add("max"); return; }
  el.classList.remove("max");
  const w0 = win || SE_PREFS.win || {};
  const w = Math.min(W, Math.max(SE_MIN_W, w0.w || Math.round(W * 0.9)));
  const h = Math.min(H, Math.max(SE_MIN_H, w0.h || Math.round(H * 0.88)));
  const x = Math.min(Math.max(0, w0.x == null ? (W - w) / 2 : w0.x), W - w);
  const y = Math.min(Math.max(0, w0.y == null ? (H - h) / 2 : w0.y), H - h);
  Object.assign(el.style, { left: x + "px", top: y + "px", width: w + "px", height: h + "px" });
}
const SE_MIN_W = 640, SE_MIN_H = 400;
function seCurrentWin() {
  const el = document.querySelector("#se-backdrop .se-win");
  const r = el.getBoundingClientRect();
  return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) };
}
function seToggleMax() {
  const max = !(SE_PREFS.win && SE_PREFS.win.max);
  SE_PREFS.win = max ? { ...(SE_PREFS.win || seCurrentWin()), max: true } : { ...(SE_PREFS.win || {}), max: false };
  seSavePrefs();
  seApplyWin();
}
function seWireWindow(bd) {
  const el = bd.querySelector(".se-win");
  for (const d of ["n", "s", "e", "w", "ne", "nw", "se", "sw"]) {
    const h = document.createElement("div");
    h.className = "se-rz se-rz-" + d;
    h.dataset.dir = d;
    el.appendChild(h);
  }
  const start = (evt, dir) => {
    if (SE_PREFS.win && SE_PREFS.win.max) return;
    evt.preventDefault();
    const s = { ...seCurrentWin(), cx: evt.clientX, cy: evt.clientY };
    el.classList.add("moving");
    const mv = (e) => {
      const dx = e.clientX - s.cx, dy = e.clientY - s.cy;
      let { x, y, w, h } = s;
      if (!dir) { x += dx; y += dy; }
      else {
        if (dir.includes("e")) w = Math.max(SE_MIN_W, s.w + dx);
        if (dir.includes("s")) h = Math.max(SE_MIN_H, s.h + dy);
        if (dir.includes("w")) { w = Math.max(SE_MIN_W, s.w - dx); x = s.x + s.w - w; }
        if (dir.includes("n")) { h = Math.max(SE_MIN_H, s.h - dy); y = s.y + s.h - h; }
      }
      seApplyWin({ x, y, w, h });
    };
    const up = () => {
      window.removeEventListener("pointermove", mv);
      el.classList.remove("moving");
      SE_PREFS.win = { ...seCurrentWin(), max: false };
      seSavePrefs();
    };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", up, { once: true });
  };
  el.querySelectorAll(".se-rz").forEach((h) => h.addEventListener("pointerdown", (e) => start(e, h.dataset.dir)));
  const head = el.querySelector(".se-head");
  head.addEventListener("pointerdown", (e) => { if (!e.target.closest("button, select, input, label, .se-gridpop")) start(e, null); });
  head.addEventListener("dblclick", (e) => { if (!e.target.closest("button, select, input, label, .se-gridpop")) seToggleMax(); });
  seApplyWin();
}
window.addEventListener("resize", () => { if (document.getElementById("se-backdrop")) seApplyWin(); });

function sePoint(evt) {
  const svg = document.getElementById("se-canvas");
  const p = svg.createSVGPoint(); p.x = evt.clientX; p.y = evt.clientY;
  const q = p.matrixTransform(svg.getScreenCTM().inverse());
  return { x: q.x, y: q.y };
}

function seNewPart(tool, x, y) {
  const style = "line-style:normal;line-weight:normal;filling:none;color:black";
  if (tool === "line") return { tag: "line", attrs: { x1: x, y1: y, x2: x, y2: y, style, end1: "none", end2: "none", length1: "1.5", length2: "1.5" } };
  if (tool === "rect") return { tag: "rect", attrs: { x, y, width: 0, height: 0, style } };
  if (tool === "ellipse") return { tag: "ellipse", attrs: { x, y, width: 0, height: 0, style } };
  if (tool === "arc") return { tag: "arc", attrs: { x, y, width: 0, height: 0, start: "0", angle: "90", style } };
  return null;
}

function seOnDown(evt) {
  if (evt.button === 1 || (evt.button === 0 && evt.altKey)) {  // pan
    const s = { cx: evt.clientX, cy: evt.clientY, v: { ...SE.view } };
    const svg = document.getElementById("se-canvas");
    const k = SE.view.w / svg.clientWidth;
    const mv = (e) => { SE.view = { ...s.v, x: s.v.x - (e.clientX - s.cx) * k, y: s.v.y - (e.clientY - s.cy) * k }; seRender(); };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", () => window.removeEventListener("pointermove", mv), { once: true });
    return;
  }
  if (evt.button !== 0) return;
  const t = SE.tool;
  const p = sePoint(evt);
  const st = t === "terminal" ? seTermStep() : undefined;
  const x = seSnap(p.x, st), y = seSnap(p.y, st);
  if (t === "select") {
    const hit = evt.target.closest && evt.target.closest("[data-idx]");
    SE.sel = hit ? +hit.getAttribute("data-idx") : -1;
    seRender();
    if (SE.sel < 0) return;
    const ms = SE.data.parts[SE.sel].tag === "terminal" ? seTermStep() : undefined;
    let last = { x: seSnap(p.x, ms), y: seSnap(p.y, ms) }, moved = false;
    const mv = (e) => {
      const q = sePoint(e), nx = seSnap(q.x, ms), ny = seSnap(q.y, ms);
      if (nx === last.x && ny === last.y) return;
      if (!moved) { sePush(); moved = true; }
      seMove(SE.data.parts[SE.sel], nx - last.x, ny - last.y);
      last = { x: nx, y: ny };
      seRender();
    };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", () => window.removeEventListener("pointermove", mv), { once: true });
    return;
  }
  if (t === "polygon") {
    if (!SE.poly) SE.poly = [[x, y]];
    SE.poly.push([x, y]);
    seRender();
    return;
  }
  if (t === "text" || t === "dynamic_text" || t === "terminal") {
    sePush();
    if (t === "text") {
      const txt = prompt("Texte :", "");
      if (!txt) { SE.undo.pop(); return; }
      SE.data.parts.push({ tag: "text", attrs: { x, y, text: txt, font: "Sans Serif,9,-1,5,0,0,0,0,0,0,normal", color: "#000000", rotation: "0" } });
    } else if (t === "dynamic_text") {
      SE.data.parts.push({ tag: "dynamic_text", attrs: { x, y, z: "2", text_from: "ElementInfo", Halignment: "AlignLeft", Valignment: "AlignTop",
        frame: "false", rotation: "0", keep_visual_rotation: "true", text_width: "-1", font: "Sans Serif,9,-1,5,0,0,0,0,0,0,normal" },
        inner: "<text></text><info_name>label</info_name>" });
    } else {
      const n = SE.data.parts.filter((q) => q.tag === "terminal").length + 1;
      SE.data.parts.push({ tag: "terminal", attrs: { x, y, orientation: SE.termDir, name: String(n), type: "Generic" } });
    }
    SE.sel = SE.data.parts.length - 1;
    seRender();
    return;
  }
  const part = seNewPart(t, x, y);
  if (!part) return;
  sePush();
  SE.data.parts.push(part);
  SE.sel = SE.data.parts.length - 1;
  const mv = (e) => {
    const q = sePoint(e), nx = seSnap(q.x), ny = seSnap(q.y), a = part.attrs;
    if (t === "line") { a.x2 = nx; a.y2 = ny; }
    else { a.x = Math.min(x, nx); a.y = Math.min(y, ny); a.width = Math.abs(nx - x); a.height = Math.abs(ny - y); }
    seRender();
  };
  const up = () => {
    window.removeEventListener("pointermove", mv);
    const a = part.attrs;
    const empty = t === "line" ? (a.x1 == a.x2 && a.y1 == a.y2) : (!seN(a.width) || !seN(a.height));
    if (empty) { SE.data.parts.pop(); SE.undo.pop(); SE.sel = -1; }
    for (const k of Object.keys(a)) if (typeof a[k] === "number") a[k] = String(a[k]);
    seRender();
  };
  window.addEventListener("pointermove", mv);
  window.addEventListener("pointerup", up, { once: true });
}

function seFinishPolygon() {
  if (!SE.poly) return;
  const pts = SE.poly.filter((q, i, arr) => i === 0 || q[0] !== arr[i - 1][0] || q[1] !== arr[i - 1][1]);
  SE.poly = null;
  if (pts.length >= 2) {
    sePush();
    const attrs = { closed: pts.length > 2 ? "true" : "false", style: "line-style:normal;line-weight:normal;filling:none;color:black", antialias: "false" };
    pts.forEach((q, i) => { attrs["x" + (i + 1)] = String(q[0]); attrs["y" + (i + 1)] = String(q[1]); });
    SE.data.parts.push({ tag: "polygon", attrs });
    SE.sel = SE.data.parts.length - 1;
  }
  seRender();
}

const SE_KIND_FIELDS = {
  master: [["type", ["coil", "protection", "commutator"]]],
  slave: [["state", ["NO", "NC", "SW", "Other"]], ["type", ["simple", "power", "delayOn", "delayOff", "delayOnOff"]], ["number", null]],
  terminal: [["type", ["generic", "fuse", "sectional", "diode", "ground"]], ["function", ["generic", "phase", "neutral", "pe"]]],
};
const SE_LINK_LABELS = { simple: "Simple", master: "Maître (bobine, protection…)", slave: "Esclave (contact)", terminal: "Borne",
  next_report: "Renvoi de folio (départ)", previous_report: "Renvoi de folio (arrivée)", thumbnail: "Vignette" };

// ---- symbol editor side panel, in the Inspector / "EtapX Schematic" style --------
// identity card (live thumbnail, names, chips), type of element, selected part
// (coordinates in compact rows, style), parts list. Same data-* hooks as before.
const SE_TXT = {
  fr: { element: "Élément", type: "Type d'élément", part: "Partie sélectionnée", parts: "Parties", none: "Aucune partie sélectionnée",
    help: "Choisissez un outil à gauche puis dessinez ; cliquez une partie pour la modifier. Alt+glisser : déplacer la vue, molette : zoom.",
    del: "Supprimer la partie", terminals: "bornes", used: "utilisé ×{n}", unused: "non utilisé",
    start: "Début", end: "Fin", pos: "Position", size: "Taille", arc: "Angles", name: "Nom", orient: "Orientation", ttype: "Type",
    text: "Texte", rot: "Rotation", font: "Taille du texte", info: "Information", closed: "Fermé", yes: "oui", no: "non", points: "Points",
    style: "Trait", weight: "Épaisseur", fill: "Remplissage", color: "Couleur",
    kind_state: "État", kind_type: "Nature", kind_number: "Nombre de pôles", kind_function: "Fonction",
    tag: { line: "Ligne", rect: "Rectangle", ellipse: "Ellipse", circle: "Cercle", arc: "Arc", polygon: "Polygone", text: "Texte",
      input: "Champ", dynamic_text: "Texte dynamique", terminal: "Borne" } },
  en: { element: "Element", type: "Element type", part: "Selected part", parts: "Parts", none: "No part selected",
    help: "Pick a tool on the left and draw; click a part to edit it. Alt+drag: pan, wheel: zoom.",
    del: "Delete the part", terminals: "terminals", used: "used ×{n}", unused: "unused",
    start: "Start", end: "End", pos: "Position", size: "Size", arc: "Angles", name: "Name", orient: "Orientation", ttype: "Type",
    text: "Text", rot: "Rotation", font: "Text size", info: "Information", closed: "Closed", yes: "yes", no: "no", points: "Points",
    style: "Line", weight: "Weight", fill: "Fill", color: "Color",
    kind_state: "State", kind_type: "Kind", kind_number: "Number of poles", kind_function: "Function",
    tag: { line: "Line", rect: "Rectangle", ellipse: "Ellipse", circle: "Circle", arc: "Arc", polygon: "Polygon", text: "Text",
      input: "Field", dynamic_text: "Dynamic text", terminal: "Terminal" } },
  de: { element: "Element", type: "Elementtyp", part: "Ausgewählter Teil", parts: "Teile", none: "Kein Teil ausgewählt",
    help: "Links ein Werkzeug wählen und zeichnen; einen Teil anklicken, um ihn zu bearbeiten. Alt+Ziehen: verschieben, Mausrad: Zoom.",
    del: "Teil löschen", terminals: "Anschlüsse", used: "verwendet ×{n}", unused: "nicht verwendet",
    start: "Anfang", end: "Ende", pos: "Position", size: "Größe", arc: "Winkel", name: "Name", orient: "Ausrichtung", ttype: "Typ",
    text: "Text", rot: "Drehung", font: "Textgröße", info: "Information", closed: "Geschlossen", yes: "ja", no: "nein", points: "Punkte",
    style: "Linie", weight: "Stärke", fill: "Füllung", color: "Farbe",
    kind_state: "Zustand", kind_type: "Art", kind_number: "Polzahl", kind_function: "Funktion",
    tag: { line: "Linie", rect: "Rechteck", ellipse: "Ellipse", circle: "Kreis", arc: "Bogen", polygon: "Polygon", text: "Text",
      input: "Feld", dynamic_text: "Dynamischer Text", terminal: "Anschluss" } },
  es: { element: "Elemento", type: "Tipo de elemento", part: "Parte seleccionada", parts: "Partes", none: "Ninguna parte seleccionada",
    help: "Elija una herramienta a la izquierda y dibuje; haga clic en una parte para editarla. Alt+arrastrar: desplazar, rueda: zoom.",
    del: "Eliminar la parte", terminals: "bornes", used: "usado ×{n}", unused: "no usado",
    start: "Inicio", end: "Fin", pos: "Posición", size: "Tamaño", arc: "Ángulos", name: "Nombre", orient: "Orientación", ttype: "Tipo",
    text: "Texto", rot: "Rotación", font: "Tamaño del texto", info: "Información", closed: "Cerrado", yes: "sí", no: "no", points: "Puntos",
    style: "Trazo", weight: "Grosor", fill: "Relleno", color: "Color",
    kind_state: "Estado", kind_type: "Naturaleza", kind_number: "Número de polos", kind_function: "Función",
    tag: { line: "Línea", rect: "Rectángulo", ellipse: "Elipse", circle: "Círculo", arc: "Arco", polygon: "Polígono", text: "Texto",
      input: "Campo", dynamic_text: "Texto dinámico", terminal: "Borne" } },
  it: { element: "Elemento", type: "Tipo di elemento", part: "Parte selezionata", parts: "Parti", none: "Nessuna parte selezionata",
    help: "Scegli uno strumento a sinistra e disegna; fai clic su una parte per modificarla. Alt+trascina: sposta, rotella: zoom.",
    del: "Elimina la parte", terminals: "morsetti", used: "usato ×{n}", unused: "non usato",
    start: "Inizio", end: "Fine", pos: "Posizione", size: "Dimensione", arc: "Angoli", name: "Nome", orient: "Orientamento", ttype: "Tipo",
    text: "Testo", rot: "Rotazione", font: "Dimensione testo", info: "Informazione", closed: "Chiuso", yes: "sì", no: "no", points: "Punti",
    style: "Tratto", weight: "Spessore", fill: "Riempimento", color: "Colore",
    kind_state: "Stato", kind_type: "Natura", kind_number: "Numero di poli", kind_function: "Funzione",
    tag: { line: "Linea", rect: "Rettangolo", ellipse: "Ellisse", circle: "Cerchio", arc: "Arco", polygon: "Poligono", text: "Testo",
      input: "Campo", dynamic_text: "Testo dinamico", terminal: "Morsetto" } },
};
function seTxt(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  let v = (SE_TXT[lang] || SE_TXT.en)[k];
  if (v == null) v = SE_TXT.fr[k];
  if (params && typeof v === "string") v = v.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return v;
}
const SE_KIND_OPT = {
  NO: "NO — normalement ouvert", NC: "NF — normalement fermé", SW: "Inverseur", Other: "Autre",
  simple: "Simple", power: "Puissance", delayOn: "Temporisé travail", delayOff: "Temporisé repos", delayOnOff: "Temporisé travail/repos",
  coil: "Bobine", protection: "Protection", commutator: "Commutateur",
};
const SE_PART_ICON = { line: "M4 20 20 4", rect: "M4 6h16v12H4z", ellipse: "M12 5a8 7 0 1 0 0.01 0z", circle: "M12 4a8 8 0 1 0 0.01 0z",
  arc: "M4 18a10 10 0 0 1 16-8", polygon: "M12 3l8 6-3 10H7L4 9z", text: "M5 6V4h14v2M12 4v16M9 20h6", input: "M4 8h16v8H4zM8 11v2",
  dynamic_text: "M4 6V4h9v2M8.5 4v14M14 12h6M17 12v8", terminal: "M12 3v10M12 17a2.5 2.5 0 1 0 0.01 0" };

function sePanelThumb() {
  const svg = svgEl(NS, "svg", { class: "ix-thumb-svg se-thumb", "aria-hidden": "true" });
  const b = seBBox(), m = Math.max(b.x1 - b.x0, b.y1 - b.y0) * 0.1 + 3;
  svg.setAttribute("viewBox", `${b.x0 - m} ${b.y0 - m} ${b.x1 - b.x0 + 2 * m} ${b.y1 - b.y0 + 2 * m}`);
  SE.data.parts.forEach((p, i) => seDrawPart(svg, p, i));
  svg.querySelectorAll("[data-idx]").forEach((e) => e.removeAttribute("data-idx"));
  return svg;
}

function seRenderPanel() {
  const box = document.getElementById("se-panel");
  if (!box) return;
  const d = SE.data;
  const kf = SE_KIND_FIELDS[d.link_type] || [];
  const fld = (k, input) => `<label class="qp-field"><span class="ix-k">${esc(k)}</span>${input}</label>`;
  const row = (label, control) => `<div class="se-row"><span>${esc(label)}</span>${control}</div>`;
  const sel = (attr, opts, cur, labels) => `<select ${attr}>${opts.map((o) => `<option value="${esc(o)}" ${String(cur) === String(o) ? "selected" : ""}>${esc((labels && labels[o]) || o)}</option>`).join("")}</select>`;
  const nTerm = d.parts.filter((q) => q.tag === "terminal").length;

  // 1. identity card
  let html = `<div class="ix-head se-idcard"><div class="ix-thumb se-thumbbox"></div><div class="ix-id">
      ${fld("FR", `<input type="text" data-el="name-fr" value="${esc(d.names.fr || "")}" title="Nom (fr)">`)}
      ${fld("EN", `<input type="text" data-el="name-en" value="${esc(d.names.en || "")}" title="Name (en)">`)}
      <div class="ix-chips"><span class="ix-chip ix-chip-link">${esc((SE_LINK_LABELS[d.link_type] || d.link_type).split(" (")[0])}</span>
        <span class="ix-chip">${nTerm} ${esc(seTxt("terminals"))}</span>
        <span class="ix-chip">${esc(d.uses ? seTxt("used", { n: d.uses }) : seTxt("unused"))}</span></div></div></div>`;

  // 2. element type (+ kind informations)
  html += `<div class="qp-sec">${esc(seTxt("type"))}</div><div class="se-rows">
    ${row(seTxt("ttype"), sel('data-el="link"', Object.keys(SE_LINK_LABELS), d.link_type, SE_LINK_LABELS))}
    ${kf.map(([k, opts]) => row(seTxt("kind_" + k) || k, opts
      ? sel(`data-kind="${k}"`, opts, d.kind_informations[k], SE_KIND_OPT)
      : `<input type="number" min="1" max="12" data-kind="${k}" value="${esc(d.kind_informations[k] || "1")}">`)).join("")}</div>`;

  // 3. selected part
  const p = SE.sel >= 0 ? d.parts[SE.sel] : null;
  if (p) {
    const a = p.attrs;
    const num = (k) => `<input type="number" step="any" data-attr="${esc(k)}" value="${esc(a[k] == null ? "" : a[k])}">`;
    const pair = (label, kx, ky, lx, ly) => `<div class="se-prow"><span class="se-plabel">${esc(label)}</span>${fld(lx || "X", num(kx))}${fld(ly || "Y", num(ky))}</div>`;
    html += `<div class="qp-sec se-partsec"><svg class="qp-ico" viewBox="0 0 24 24"><path d="${SE_PART_ICON[p.tag] || ""}"/></svg>${esc(seTxt("tag")[p.tag] || p.tag)}</div>`;
    const done = new Set(["style", "uuid", "antialias", "end1", "end2", "length1", "length2", "z", "Halignment", "Valignment", "frame",
      "keep_visual_rotation", "text_width", "text_from", "closed", "font"]);
    if (p.tag === "line") { html += pair(seTxt("start"), "x1", "y1") + pair(seTxt("end"), "x2", "y2"); ["x1", "y1", "x2", "y2"].forEach((k) => done.add(k)); }
    else if (p.tag === "polygon") {
      html += `<div class="se-sub">${esc(seTxt("points"))}</div>`;
      for (let i = 1; a["x" + i] != null; i++) { html += pair(String(i), "x" + i, "y" + i); done.add("x" + i); done.add("y" + i); }
    } else if (a.x != null) {
      html += pair(seTxt("pos"), "x", "y"); done.add("x"); done.add("y");
      if (a.width != null) { html += pair(seTxt("size"), "width", "height", "L", "H"); done.add("width"); done.add("height"); }
      if (a.diameter != null) { html += `<div class="se-prow"><span class="se-plabel">${esc(seTxt("size"))}</span>${fld("Ø", num("diameter"))}</div>`; done.add("diameter"); }
    }
    if (p.tag === "arc") { html += pair(seTxt("arc"), "start", "angle", "∠0", "∠"); done.add("start"); done.add("angle"); }
    let rows = "";
    if (p.tag === "terminal") {
      rows += row(seTxt("name"), `<input type="text" data-attr="name" value="${esc(a.name || "")}">`);
      rows += `<div class="se-row"><span>${esc(seTxt("orient"))}</span><div class="se-seg">${[["n", "↑"], ["e", "→"], ["s", "↓"], ["w", "←"]].map(([o, ic]) =>
        `<button type="button" data-orient="${o}" class="${(a.orientation || "n") === o ? "on" : ""}" title="${o}">${ic}</button>`).join("")}</div></div>`;
      rows += row(seTxt("ttype"), sel('data-attr="type"', ["Generic", "Inner", "Outer"], a.type || "Generic"));
      ["name", "orientation", "type"].forEach((k) => done.add(k));
    }
    if (p.tag === "text") { rows += row(seTxt("text"), `<input type="text" data-attr="text" value="${esc(a.text || "")}">`); done.add("text"); }
    if (a.rotation != null) { rows += row(seTxt("rot"), sel('data-attr="rotation"', ["0", "90", "180", "270"], String(Math.round(seN(a.rotation)) % 360))); done.add("rotation"); }
    if (p.tag === "text" || p.tag === "dynamic_text") {
      const m = /[^,]*,(\d+(?:\.\d+)?)/.exec(a.font || "");
      rows += row(seTxt("font"), `<input type="number" min="2" max="72" data-font value="${m ? m[1] : 9}">`);
    }
    if (p.tag === "dynamic_text") {
      const info = (/<info_name>([^<]*)<\/info_name>/.exec(p.inner || "") || [0, "label"])[1];
      const labels = typeof DT_INFOS !== "undefined" ? Object.fromEntries(DT_INFOS) : {};
      rows += row(seTxt("info"), sel("data-info", SE_INFOS, info, { label: "Repère", ...labels }));
    }
    if (p.tag === "polygon") rows += row(seTxt("closed"), sel('data-attr="closed"', ["true", "false"], a.closed === "false" ? "false" : "true", { true: seTxt("yes"), false: seTxt("no") }));
    for (const [k, v] of Object.entries(a)) if (!done.has(k)) rows += row(k, `<input type="text" data-attr="${esc(k)}" value="${esc(v)}">`);
    if (["line", "rect", "ellipse", "circle", "arc", "polygon"].includes(p.tag)) {
      const st = seParseStyle(a.style);
      const lab = { "line-style": seTxt("style"), "line-weight": seTxt("weight"), filling: seTxt("fill"), color: seTxt("color") };
      for (const [k, opts] of Object.entries(SE_STYLES)) {
        const swatch = k === "color" || k === "filling" ? `<span class="se-swatch" style="background:${st[k] === "none" ? "transparent" : esc(st[k])}"></span>` : "";
        rows += row(lab[k], `<span class="se-ctl">${swatch}${sel(`data-style="${k}"`, opts, st[k])}</span>`);
      }
    }
    html += `<div class="se-rows">${rows}</div>
      <button type="button" id="se-del" class="qp-btn danger se-delbtn">${qpIcon("trash")}<span>${esc(seTxt("del"))}</span><kbd>Suppr</kbd></button>`;
  } else {
    html += `<div class="qp-sec">${esc(seTxt("part"))}</div><p class="ix-hint se-help">${esc(seTxt("help"))}</p>`;
  }

  // 4. parts list
  html += `<div class="qp-sec">${esc(seTxt("parts"))} (${d.parts.length})</div><div class="ix-list se-list">${d.parts.map((q, i) =>
    `<div class="ix-row se-li ${i === SE.sel ? "on" : ""}" data-li="${i}"><svg class="qp-ico" viewBox="0 0 24 24"><path d="${SE_PART_ICON[q.tag] || ""}"/></svg>` +
    `<span class="ix-grow">${esc(seTxt("tag")[q.tag] || q.tag)}<span class="se-tagname">${esc(q.tag)}</span></span>` +
    (q.tag === "terminal" ? `<span class="ix-chip">${esc(q.attrs.name || "—")} · ${esc(q.attrs.orientation || "n")}</span>` : "") +
    `<button type="button" class="ix-x" data-lidel="${i}" title="${esc(seTxt("del"))}">${qpIcon("x")}</button></div>`).join("")}</div>`;
  box.innerHTML = `<div class="ix se-ix">${html}</div>`;
  box.querySelector(".se-thumbbox").appendChild(sePanelThumb());

  const commit = (fn) => { sePush(); fn(); seRender(); };
  box.querySelector('[data-el="name-fr"]').onchange = (e) => { commit(() => { d.names.fr = e.target.value; }); };
  box.querySelector('[data-el="name-en"]').onchange = (e) => { commit(() => { d.names.en = e.target.value; }); };
  box.querySelector('[data-el="link"]').onchange = (e) => { commit(() => {
    d.link_type = e.target.value;
    d.kind_informations = {};
    for (const [k, opts] of SE_KIND_FIELDS[d.link_type] || []) d.kind_informations[k] = opts ? opts[0] : "1";
  }); };
  box.querySelectorAll("[data-kind]").forEach((i) => { i.onchange = () => commit(() => { d.kind_informations[i.dataset.kind] = i.value; }); });
  box.querySelectorAll("[data-attr]").forEach((i) => { i.onchange = () => commit(() => { p.attrs[i.dataset.attr] = i.value; }); });
  box.querySelectorAll("[data-orient]").forEach((b) => { b.onclick = () => commit(() => { p.attrs.orientation = b.dataset.orient; }); });
  box.querySelectorAll("[data-style]").forEach((i) => { i.onchange = () => commit(() => { const st = seParseStyle(p.attrs.style); st[i.dataset.style] = i.value; p.attrs.style = seStyleStr(st); }); });
  const fz = box.querySelector("[data-font]");
  if (fz) fz.onchange = () => commit(() => { const parts = (p.attrs.font || "Sans Serif,9,-1,5,0,0,0,0,0,0,normal").split(","); parts[1] = fz.value; p.attrs.font = parts.join(","); });
  const inf = box.querySelector("[data-info]");
  if (inf) inf.onchange = () => commit(() => { p.inner = `<text></text><info_name>${inf.value}</info_name>`; });
  const del = box.querySelector("#se-del");
  if (del) del.onclick = () => seDeleteSel();
  box.querySelectorAll("[data-li]").forEach((li) => { li.onclick = (e) => { if (e.target.closest("[data-lidel]")) return; SE.sel = +li.dataset.li; seRender(); }; });
  box.querySelectorAll("[data-lidel]").forEach((b) => { b.onclick = () => { SE.sel = +b.dataset.lidel; seDeleteSel(); }; });
}

function seDeleteSel() {
  if (SE.sel < 0) return;
  sePush();
  SE.data.parts.splice(SE.sel, 1);
  SE.sel = -1;
  seRender();
}

function seKey(e) {
  if (!document.getElementById("se-backdrop")) return;
  const typing = /INPUT|SELECT|TEXTAREA/.test((e.target && e.target.tagName) || "");
  e.stopPropagation();
  if (typing) return;
  const k = e.key.toLowerCase(), mod = e.ctrlKey || e.metaKey;
  if (mod && k === "z") { e.preventDefault(); seUndo(false); return; }
  if (mod && k === "y") { e.preventDefault(); seUndo(true); return; }
  if (mod && k === "s") { e.preventDefault(); seSave(false); return; }
  if (e.key === "Escape") { if (SE.poly) { SE.poly = null; seRender(); } else seSetTool("select"); return; }
  if (e.key === "Enter" && SE.poly) { seFinishPolygon(); return; }
  if ((e.key === "Delete" || e.key === "Backspace") && SE.sel >= 0) { e.preventDefault(); seDeleteSel(); return; }
  if (e.key.startsWith("Arrow") && SE.sel >= 0) {
    e.preventDefault();
    const base = SE.data.parts[SE.sel].tag === "terminal" && SE_PREFS.termGrid ? 10 : (seSnapStep() || 1);
    const s = e.shiftKey ? base * 10 : base;
    const d = { ArrowLeft: [-s, 0], ArrowRight: [s, 0], ArrowUp: [0, -s], ArrowDown: [0, s] }[e.key];
    sePush(); seMove(SE.data.parts[SE.sel], d[0], d[1]); seRender(); return;
  }
  if (k === "r" && SE.sel >= 0 && SE.data.parts[SE.sel].tag === "terminal") {
    sePush(); const a = SE.data.parts[SE.sel].attrs; a.orientation = { n: "e", e: "s", s: "w", w: "n" }[a.orientation || "n"]; seRender(); return;
  }
  if (mod) return;
  if (k === "g") { SE_PREFS.show = !SE_PREFS.show; seSavePrefs(); seSyncGridUi(); seRender(); return; }
  if (k === "m") { SE_PREFS.snapOn = !SE_PREFS.snapOn; seSavePrefs(); seSyncGridUi(); return; }
  const map = { v: "select", l: "line", r: "rect", e: "ellipse", a: "arc", p: "polygon", t: "text", b: "terminal" };
  if (map[k]) seSetTool(map[k]);
}

function seSetTool(tool) {
  SE.tool = tool;
  if (tool !== "polygon") SE.poly = null;
  document.querySelectorAll(".se-tool").forEach((b) => b.classList.toggle("on", b.dataset.tool === tool));
  const cv = document.getElementById("se-canvas");
  if (cv) cv.style.cursor = tool === "select" ? "default" : "crosshair";
}

async function openSymbolEditor(uri, opts) {
  opts = opts || {};
  const r = await callTool("get_symbol", { uri });
  if (!r.ok) { setStatus(errorText(r), "error"); return; }
  SE.data = { ...r.data, names: { ...(r.data.names || {}) }, kind_informations: { ...(r.data.kind_informations || {}) } };
  SE.uri = uri; SE.sel = -1; SE.undo = []; SE.redo = []; SE.poly = null; SE.dirty = false; SE.deviceId = opts.deviceId || null;
  seFit();
  closeSymbolEditor();
  const bd = document.createElement("div");
  bd.id = "se-backdrop";
  bd.innerHTML = `<div class="se-win" role="dialog" aria-label="Éditeur de symbole">
    <div class="se-head"><strong>Éditeur de symbole</strong><span class="se-uri">${esc(uri.replace("embed://", ""))}</span>
      <span class="se-uses">${r.data.uses ? `utilisé par ${r.data.uses} élément${r.data.uses > 1 ? "s" : ""} — tous suivront` : "non utilisé"}</span>
      <span class="se-grow"></span>
      <span id="se-xy" class="se-xy" title="Position du curseur (unités du symbole, origine = point d'accroche)"></span>
      <span class="se-gridwrap"><button type="button" id="se-grid-btn" title="Grille et magnétisme (G : afficher, M : aimanter)">▦ Grille <span class="se-grid-sum"></span> ▾</button>
        <div id="se-gridpop" class="se-gridpop" hidden>
          <label class="se-gchk"><input type="checkbox" id="se-g-show"> Afficher la grille <kbd>G</kbd></label>
          <label>Style<select id="se-g-style"><option value="lines">Lignes</option><option value="dots">Points</option></select></label>
          <label>Pas de la grille<input type="number" id="se-g-step" min="1" max="100" step="1"></label>
          <label>Ligne principale tous les<span class="se-gunit"><input type="number" id="se-g-major" min="0" max="20" step="1"> pas</span></label>
          <div class="se-gpresets">${[1, 2, 5, 10, 20].map((v) => `<button type="button" data-gstep="${v}">${v}</button>`).join("")}</div>
          <hr>
          <label class="se-gchk"><input type="checkbox" id="se-g-snap"> Magnétisme <kbd>M</kbd></label>
          <label>Pas du magnétisme<select id="se-g-snapstep"><option value="grid">= grille</option><option value="0.5">0,5</option><option value="1">1</option><option value="2">2</option><option value="2.5">2,5</option><option value="5">5</option><option value="10">10</option></select></label>
          <label class="se-gchk"><input type="checkbox" id="se-g-term"> Bornes sur la grille du folio (10)</label>
          <p class="se-ghint">Les bornes doivent tomber sur la grille du folio (pas de 10) pour que les fils s'y raccordent sur le schéma. Flèches : déplacer d'un pas (Maj : ×10). Alt + glisser ou molette : naviguer.</p>
        </div></span>
      <button type="button" id="se-fit">Ajuster</button>
      <button type="button" id="se-max" title="Agrandir / restaurer (double-clic sur la barre de titre)">⤢</button>
      ${opts.placeAfter ? '<button type="button" id="se-place">Enregistrer et placer</button>' : ""}
      <button type="button" id="se-saveas">Enregistrer sous…</button>
      <button type="button" id="se-cancel">Fermer</button>
      <button type="button" id="se-save" class="primary">Enregistrer</button></div>
    <div class="se-body">
      <div class="se-tools">${SE_TOOLS.map(([k, ic, tip]) => `<button type="button" class="se-tool" data-tool="${k}" title="${esc(tip)}">${ic}</button>`).join("")}
        <select id="se-termdir" title="Orientation des nouvelles bornes"><option value="n">⊸ n</option><option value="e">⊸ e</option><option value="s">⊸ s</option><option value="w">⊸ w</option></select></div>
      <svg id="se-canvas" xmlns="http://www.w3.org/2000/svg"></svg>
      <div id="se-panel" class="se-panel"></div>
    </div></div>`;
  document.body.appendChild(bd);
  const cv = document.getElementById("se-canvas");
  cv.addEventListener("pointerdown", seOnDown);
  cv.addEventListener("dblclick", () => { if (SE.tool === "polygon") { if (SE.poly) SE.poly.pop(); seFinishPolygon(); } });
  cv.addEventListener("wheel", (e) => {
    e.preventDefault();
    const p = sePoint(e), f = e.deltaY < 0 ? 1 / 1.2 : 1.2, v = SE.view;
    SE.view = { x: p.x - (p.x - v.x) * f, y: p.y - (p.y - v.y) * f, w: v.w * f, h: v.h * f };
    seRender();
  }, { passive: false });
  bd.querySelectorAll(".se-tool").forEach((b) => { b.onclick = () => seSetTool(b.dataset.tool); });
  // grid popover
  const pop = bd.querySelector("#se-gridpop");
  bd.querySelector("#se-grid-btn").onclick = (e) => { e.stopPropagation(); pop.hidden = !pop.hidden; };
  pop.addEventListener("pointerdown", (e) => e.stopPropagation());
  bd.addEventListener("pointerdown", (e) => { if (!pop.hidden && !e.target.closest(".se-gridwrap")) pop.hidden = true; });
  const setPref = (k, v) => { SE_PREFS[k] = v; seSavePrefs(); seSyncGridUi(); seRender(); };
  bd.querySelector("#se-g-show").onchange = (e) => setPref("show", e.target.checked);
  bd.querySelector("#se-g-style").onchange = (e) => setPref("style", e.target.value);
  bd.querySelector("#se-g-step").onchange = (e) => { const v = +e.target.value; setPref("grid", v >= 1 && v <= 100 ? v : SE_PREFS.grid); };
  bd.querySelector("#se-g-major").onchange = (e) => { const v = Math.round(+e.target.value); setPref("major", v >= 0 && v <= 20 ? v : SE_PREFS.major); };
  bd.querySelectorAll("[data-gstep]").forEach((b) => { b.onclick = () => setPref("grid", +b.dataset.gstep); });
  bd.querySelector("#se-g-snap").onchange = (e) => setPref("snapOn", e.target.checked);
  bd.querySelector("#se-g-snapstep").onchange = (e) => setPref("snapStep", e.target.value === "grid" ? "grid" : +e.target.value);
  bd.querySelector("#se-g-term").onchange = (e) => setPref("termGrid", e.target.checked);
  bd.querySelector("#se-max").onclick = seToggleMax;
  seWireWindow(bd);
  seSyncGridUi();
  // coordinates under the cursor (snapped as a click would be)
  cv.addEventListener("pointermove", (e) => {
    const q = sePoint(e), st = SE.tool === "terminal" ? seTermStep() : undefined;
    const xy = document.getElementById("se-xy");
    if (xy) xy.textContent = `x ${seSnap(q.x, st)}  y ${seSnap(q.y, st)}`;
  });
  // the window is resized: same scale, same centre
  if (window.ResizeObserver) {
    SE.ro = new ResizeObserver(() => {
      const cw = cv.clientWidth, ch = cv.clientHeight, v = SE.view;
      if (!cw || !ch || !v) return;
      if (!SE.cw) { seFit(); seRender(); return; }
      const k = v.w / SE.cw;
      const cx = v.x + v.w / 2, cy = v.y + v.h / 2;
      SE.view = { x: cx - (cw * k) / 2, y: cy - (ch * k) / 2, w: cw * k, h: ch * k };
      SE.cw = cw; SE.ch = ch;
      seRender();
    });
    SE.ro.observe(cv);
  }
  bd.querySelector("#se-termdir").onchange = (e) => { SE.termDir = e.target.value; };
  bd.querySelector("#se-fit").onclick = () => { seFit(); seRender(); };
  bd.querySelector("#se-cancel").onclick = () => { if (!SE.dirty || confirm("Fermer sans enregistrer les modifications ?")) closeSymbolEditor(); };
  bd.querySelector("#se-save").onclick = () => seSave(false);
  bd.querySelector("#se-saveas").onclick = () => seSave(true);
  const pl = bd.querySelector("#se-place");
  if (pl) pl.onclick = async () => { if (await seSave(false, true)) await placeProjectSymbol(SE.uri); };
  document.addEventListener("keydown", seKey, true);
  seSetTool("select");
  seFit();
  seRender();
}

function closeSymbolEditor() {
  if (SE.ro) { SE.ro.disconnect(); SE.ro = null; }
  SE.cw = SE.ch = 0;
  const bd = document.getElementById("se-backdrop");
  if (bd) bd.remove();
  document.removeEventListener("keydown", seKey, true);
}

async function seSave(asNew, keepOpen) {
  const symbol = { names: SE.data.names, link_type: SE.data.link_type, kind_informations: SE.data.kind_informations,
                   default_informations: SE.data.default_informations || {}, informations: SE.data.informations || "", parts: SE.data.parts };
  if (asNew) {
    const name = prompt("Nom du nouveau symbole :", (SE.data.names.fr || "Symbole") + " (copie)");
    if (!name) return false;
    const r = await callTool("create_symbol", { name, symbol });
    if (!(await handleToolResult(r, `Symbole « ${name} » créé.`))) return false;
    const uri = r.data.uri;
    if (SE.deviceId && confirm("Utiliser ce nouveau symbole pour l'élément sélectionné ?")) {
      await handleToolResult(await callTool("change_device_symbol", { device_id: SE.deviceId, uri }), "Symbole de l'élément remplacé.");
    }
    closeSymbolEditor();
    await refreshDiagram();
    renderProjectSymbols();
    return true;
  }
  let r = await callTool("save_symbol", { uri: SE.uri, symbol });
  if (!r.ok && /drop_connections/.test(errorText(r))) {
    if (!confirm(errorText(r) + "\n\nSupprimer ces fils et enregistrer quand même ?")) return false;
    r = await callTool("save_symbol", { uri: SE.uri, symbol, drop_connections: true });
  }
  const n = (r.data && r.data.instances && r.data.instances.devices) || 0;
  if (!(await handleToolResult(r, `Symbole enregistré${n ? ` — ${n} élément${n > 1 ? "s" : ""} mis à jour` : ""}.`))) return false;
  SE.dirty = false;
  if (!keepOpen) closeSymbolEditor();
  await refreshDiagram();
  renderProjectSymbols();
  return true;
}

// ---- "Symboles du projet" (palette) + entry points --------------------------------------

async function placeProjectSymbol(uri) {
  const label = prompt("Désignation du nouvel élément (ex. B1) :", "");
  if (label === null) return;
  const sym = await callTool("get_symbol", { uri });
  const geo = partsToPrims(sym.ok && sym.data ? sym.data.parts : []);
  closeSymbolEditor();
  startPlacement({ qetType: uri, label, name: (sym.data && sym.data.names && (sym.data.names[PREFS.lang] || sym.data.names.fr)) || uri.split("/").pop(),
                   prims: geo.prims, terminals: geo.terminals });
}

async function newProjectSymbol() {
  if (!state.projectId) return;
  const name = prompt("Nom du nouveau symbole :", "Nouveau symbole");
  if (!name) return;
  const r = await callTool("create_symbol", { name });
  if (await handleToolResult(r, `Symbole « ${name} » créé.`)) { renderProjectSymbols(); openSymbolEditor(r.data.uri, { placeAfter: true }); }
}

async function renderProjectSymbols() {
  const pal = document.getElementById("symbol-palette");
  if (!pal || !state.projectId) return;
  let box = document.getElementById("project-symbols");
  if (!box) {
    box = document.createElement("div");
    box.id = "project-symbols";
    pal.parentNode.insertBefore(box, pal);
  }
  const r = await callTool("list_project_symbols", {});
  const list = (r.ok && r.data) || [];
  box.innerHTML = `<div class="ps-head"><span>Symboles du projet (${list.length})</span><button type="button" id="ps-new" title="Créer un symbole">+ Nouveau symbole</button></div>
    <div class="ps-list">${list.map((s, i) => `<div class="ps-row" data-i="${i}" title="${esc(s.uri)}">
      <span class="ps-name">${esc(s.name)}</span><span class="ps-uses">${s.uses ? "×" + s.uses : "—"}</span>
      <button type="button" data-act="place" title="Placer sur le folio">＋</button>
      <button type="button" data-act="edit" title="Éditer le symbole">✎</button>
      <button type="button" data-act="del" title="${s.uses ? "Utilisé : supprimez d'abord les éléments" : "Supprimer le symbole"}" ${s.uses ? "disabled" : ""}>🗑</button></div>`).join("")}</div>`;
  box.querySelector("#ps-new").onclick = newProjectSymbol;
  box.querySelectorAll(".ps-row").forEach((row) => {
    const s = list[+row.dataset.i];
    row.querySelector('[data-act="place"]').onclick = () => placeProjectSymbol(s.uri);
    row.querySelector('[data-act="edit"]').onclick = () => openSymbolEditor(s.uri);
    row.querySelector('[data-act="del"]').onclick = async () => {
      if (!confirm(`Supprimer le symbole « ${s.name} » du projet ?`)) return;
      if (await handleToolResult(await callTool("delete_symbol", { uri: s.uri }), "Symbole supprimé.")) renderProjectSymbols();
    };
  });
}
{
  const baseOpenProject = openProject;
  openProject = async function () {
    const r = await baseOpenProject.apply(this, arguments);
    renderProjectSymbols();
    return r;
  };
}


(function injectSymbolEditorStyles() {
  const st = document.createElement("style");
  st.textContent = `
#se-backdrop { position: fixed; inset: 0; z-index: 1100; background: var(--backdrop, rgba(20,26,33,.35)); }
.se-win { position: absolute; display: flex; flex-direction: column; background: var(--panel, #fff); color: var(--ink, #1c2530); border-radius: 10px;
  box-shadow: 0 10px 40px rgba(0,0,0,.25); min-width: 0; }
.se-win.max { border-radius: 0; }
.se-win.moving { user-select: none; }
.se-head { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-bottom: 1px solid var(--line, #d8dee6); flex-wrap: wrap;
  cursor: move; border-radius: 10px 10px 0 0; }
.se-win.max .se-head { cursor: default; border-radius: 0; }
.se-body { border-radius: 0 0 10px 10px; overflow: hidden; }
.se-rz { position: absolute; z-index: 3; }
.se-win.max .se-rz { display: none; }
.se-rz-n, .se-rz-s { left: 10px; right: 10px; height: 8px; cursor: ns-resize; }
.se-rz-n { top: -4px; } .se-rz-s { bottom: -4px; }
.se-rz-e, .se-rz-w { top: 10px; bottom: 10px; width: 8px; cursor: ew-resize; }
.se-rz-e { right: -4px; } .se-rz-w { left: -4px; }
.se-rz-ne, .se-rz-nw, .se-rz-se, .se-rz-sw { width: 14px; height: 14px; }
.se-rz-ne { top: -4px; right: -4px; cursor: nesw-resize; } .se-rz-sw { bottom: -4px; left: -4px; cursor: nesw-resize; }
.se-rz-nw { top: -4px; left: -4px; cursor: nwse-resize; } .se-rz-se { bottom: -4px; right: -4px; cursor: nwse-resize; }
.se-rz-se::after { content: ""; position: absolute; right: 6px; bottom: 6px; width: 8px; height: 8px; border-right: 2px solid var(--ink-soft, #5b6675);
  border-bottom: 2px solid var(--ink-soft, #5b6675); opacity: .5; }
.se-xy { font: 11px/1 ui-monospace, Consolas, monospace; color: var(--ink-soft, #5b6675); min-width: 92px; white-space: pre; }
.se-gridwrap { position: relative; }
.se-grid-sum { font-size: 11px; color: var(--ink-soft, #5b6675); }
.se-gridpop { position: absolute; top: calc(100% + 6px); right: 0; z-index: 5; width: 280px; padding: 10px 12px; cursor: default;
  background: var(--panel, #fff); border: 1px solid var(--line, #d8dee6); border-radius: 10px; box-shadow: 0 8px 28px rgba(0,0,0,.18); font-size: 12px; }
.se-gridpop label { display: grid; grid-template-columns: 1fr 110px; align-items: center; gap: 8px; margin: 6px 0; color: var(--ink-soft, #5b6675); }
.se-gridpop label.se-gchk { display: flex; color: var(--ink, #1c2530); }
.se-gridpop input[type=number], .se-gridpop select { width: 100%; box-sizing: border-box; height: 28px; }
.se-gunit { display: flex; align-items: center; gap: 4px; } .se-gunit input { flex: 1; }
.se-gridpop kbd { margin-left: auto; font: 10px ui-monospace, monospace; padding: 1px 5px; border: 1px solid var(--line, #d8dee6); border-radius: 4px; }
.se-gpresets { display: flex; gap: 4px; margin: 4px 0 2px; }
.se-head .se-gpresets button { flex: 1; padding: 3px 0; font-size: 11px; }
.se-gridpop hr { border: 0; border-top: 1px solid var(--line, #d8dee6); margin: 8px 0; }
.se-ghint { margin: 6px 0 0; font-size: 11px; line-height: 1.35; color: var(--ink-soft, #5b6675); }
#se-canvas .se-gl-min { stroke: var(--draw-grid, #e3e6eb); fill: none; }
#se-canvas .se-gl-maj { stroke: var(--btn-hover-line, #c4cad3); fill: none; }
#se-canvas .se-gd-min { fill: var(--btn-hover-line, #c4cad3); stroke: none; }
#se-canvas .se-gd-maj { fill: var(--ink-soft, #8a94a1); stroke: none; }
.se-uri, .se-uses { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 0 1 auto; }
.se-head button { padding: 5px 12px; border: 1px solid var(--line, #d8dee6); border-radius: 6px; background: var(--field, #fff); color: inherit; cursor: pointer; }
.se-head button.primary { background: var(--accent, #2563eb); border-color: var(--accent, #2563eb); color: #fff; }
.se-uri, .se-uses { font-size: 11px; color: var(--ink-soft, #5b6675); }
.se-grow { flex: 1; }
.se-snap { font-size: 12px; display: inline-flex; gap: 4px; align-items: center; }
.se-body { flex: 1; display: grid; grid-template-columns: 48px 1fr 280px; min-height: 0; }
.se-tools { display: flex; flex-direction: column; gap: 4px; padding: 8px 6px; border-right: 1px solid var(--line, #d8dee6); }
.se-tool { width: 36px; height: 34px; border: 1px solid var(--line, #d8dee6); border-radius: 7px; background: var(--field, #fff); color: inherit; cursor: pointer; font-size: 15px; }
.se-tool.on { background: var(--accent-soft, #dbe7fe); border-color: var(--accent, #2563eb); color: var(--accent, #2563eb); }
#se-termdir { width: 36px; font-size: 10px; padding: 2px; }
#se-canvas { width: 100%; height: 100%; background: var(--canvas-bg, #fff); color: var(--draw, #111); touch-action: none; }
#se-canvas .se-origin { stroke: var(--danger-ink, #d1242f); stroke-width: .6; }
#se-canvas .se-part { cursor: move; }
#se-canvas .se-term-line { stroke: var(--sel, #1f6feb); stroke-width: 1; }
#se-canvas .se-term-dot { fill: var(--danger-ink, #d1242f); }
#se-canvas .se-term-name { font-size: 4px; fill: var(--sel, #1f6feb); }
#se-canvas .se-dyn { fill: var(--sel, #1f6feb); }
#se-canvas .se-selbox { fill: none; stroke: var(--sel, #1f6feb); stroke-dasharray: 2 1.5; stroke-width: .5; vector-effect: non-scaling-stroke; pointer-events: none; }
#se-canvas .se-temp { fill: none; stroke: var(--sel, #1f6feb); stroke-width: .8; stroke-dasharray: 2 1; }
.se-panel { border-left: 1px solid var(--line, #d8dee6); padding: 10px 12px; overflow: auto; font-size: 12px; background: var(--panel, #fff); }
.se-ix .qp-sec:first-child { margin-top: 0; }
.se-ix .ix-head .qp-field { height: 30px; }
.se-ix .ix-head .qp-field input { font-weight: 600; font-size: 13px; }
.se-ix .se-thumb { pointer-events: none; }
.se-ix label.qp-field { display: flex; grid-template-columns: none; margin: 0; color: var(--ink-soft, #5b6675); }
.se-ix .se-thumbbox { background: var(--canvas-bg, #fff); color: var(--draw, #111); }
.se-ix .se-thumb * { vector-effect: non-scaling-stroke; }
.se-ix .se-thumb .se-term-name, .se-ix .se-thumb text { display: none; }
.se-rows { display: flex; flex-direction: column; gap: 6px; }
.se-row { display: grid; grid-template-columns: 100px 1fr; gap: 8px; align-items: center; color: var(--ink-soft, #5b6675); }
.se-row > input, .se-row > select, .se-row .se-ctl select { width: 100%; min-width: 0; height: 30px; }
.se-ctl { display: flex; align-items: center; gap: 6px; min-width: 0; }
.se-ctl select { flex: 1; }
.se-swatch { width: 16px; height: 16px; flex: none; border-radius: 4px; border: 1px solid var(--line, #d8dee6); }
.se-prow { display: grid; grid-template-columns: 52px 1fr 1fr; gap: 6px; align-items: center; margin-bottom: 6px; }
.se-plabel { font-size: 12px; color: var(--ink-soft, #5b6675); }
.se-prow .qp-field { height: 30px; padding: 0 6px 0 8px; gap: 6px; }
.se-sub { font-size: 11px; color: var(--ink-soft, #5b6675); margin: 2px 0 6px; }
.se-partsec { display: flex !important; align-items: center; gap: 6px; }
.se-partsec .qp-ico { width: 14px; height: 14px; }
.se-seg { display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px; }
.se-ix .se-seg button { height: 30px; padding: 0; border: 1px solid var(--line, #d8dee6); border-radius: 7px; background: var(--field, #fff);
  color: var(--ink, #1c2530); cursor: pointer; font-size: 14px; }
.se-ix .se-seg button.on { background: var(--accent-soft, #dbe7fe) !important; border-color: var(--accent, #2563eb) !important; color: var(--accent, #2563eb) !important; font-weight: 700; }
.se-delbtn { width: 100%; justify-content: center; margin-top: 12px !important; }
.se-delbtn .qp-ico { color: inherit !important; }
.se-delbtn kbd { font: 10px ui-monospace, monospace; padding: 1px 5px; border: 1px solid currentColor; border-radius: 4px; opacity: .6; }
.se-help { margin: 0; line-height: 1.4; }
.se-ix .se-list .se-li { cursor: pointer; padding-right: 4px; }
.se-ix .se-list .se-li.on { background: var(--accent-soft, #dbe7fe); }
.se-ix .se-list .se-li > .qp-ico { width: 15px; height: 15px; color: var(--accent, #2563eb); }
.se-tagname { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.se-ix .se-li .ix-x { opacity: 0; }
.se-ix .se-li:hover .ix-x, .se-ix .se-li.on .ix-x { opacity: 1; }
.se-panel label { display: grid; grid-template-columns: 96px 1fr; gap: 6px; align-items: center; margin: 4px 0; color: var(--ink-soft, #5b6675); }
.se-panel input, .se-panel select { min-width: 0; }
.se-sec { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--ink-soft, #5b6675); margin: 12px 0 6px; }
.se-sec:first-child { margin-top: 0; }
.se-list { display: flex; flex-direction: column; gap: 1px; }
.se-li { padding: 3px 6px; border-radius: 4px; cursor: pointer; }
.se-li:hover { background: var(--hover, #eef1f5); } .se-li.on { background: var(--accent-soft, #dbe7fe); }
#project-symbols { margin: 0 0 8px; border: 1px solid var(--line, #d8dee6); border-radius: 8px; padding: 6px; }
.ps-head { display: flex; justify-content: space-between; align-items: center; font-size: 11px; font-weight: 700; color: var(--ink-soft, #5b6675); }
.ps-head button { font-size: 11px; padding: 2px 8px; border: 1px solid var(--line, #d8dee6); border-radius: 5px; background: var(--field, #fff); color: var(--accent, #2563eb); cursor: pointer; }
.ps-list { max-height: 160px; overflow: auto; margin-top: 4px; }
.ps-row { display: grid; grid-template-columns: 1fr auto 22px 22px 22px; gap: 3px; align-items: center; font-size: 12px; padding: 1px 0; }
.ps-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ps-uses { color: var(--ink-soft, #5b6675); font-size: 11px; }
.ps-row button { padding: 0; height: 20px; border: 1px solid var(--line, #d8dee6); border-radius: 4px; background: var(--field, #fff); cursor: pointer; font-size: 11px; color: inherit; }
.ps-row button:disabled { opacity: .35; cursor: default; }
.se-entry-row { display: flex; gap: 8px; align-items: center; justify-content: space-between; }
`;
  document.head.appendChild(st);
})();


// ---- element Inspector in the "EtapX Schematic" tab's style --------------------------------
// renderInspector builds the layout (identity card, action tiles, sections);
// this adds its icons, texts and styles. The sections filled later by
// fillDeviceExtras (texts, informations, cross-references, counterparts)
// keep their markup and take the same look through the .ix scope.

Object.assign(QP_ICONS, {
  tag: '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.3"/>',
  pin: '<path d="M12 21s-6-5.6-6-11a6 6 0 0 1 12 0c0 5.4-6 11-6 11z"/><circle cx="12" cy="10" r="2"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
  dup: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  locate: '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M4 16V5a1 1 0 0 1 1-1h11"/>',
  cut: '<circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8 16.5 18 4M16 16.5 6 4"/>',
  paste: '<rect x="5" y="5" width="14" height="16" rx="2"/><path d="M9 5V3h6v2M9 11h6M9 15h4"/>',
  rotate: '<path d="M20 12a8 8 0 1 1-2.5-5.8M20 4v4h-4"/>',
  check: '<path d="m5 12 4.5 4.5L19 7"/>',
  arrow: '<path d="M5 12h14M14 7l5 5-5 5"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  fn: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h4M7 13h10M7 17h6"/><path d="M16 6.5l1 2 2 .3-1.5 1.4.4 2-1.9-1-1.9 1 .4-2L13 8.8l2-.3z"/>',
  alL: '<path d="M4 3v18M8 7h10v4H8zM8 14h6v4H8z"/>',
  alR: '<path d="M20 3v18M6 7h10v4H6zM10 14h6v4h-6z"/>',
  alT: '<path d="M3 4h18M7 8v10h4V8zM14 8v6h4V8z"/>',
  alB: '<path d="M3 20h18M7 6v10h4V6zM14 10v6h4v-6z"/>',
  alV: '<path d="M12 3v18M7 6h10v4H7zM9 14h6v4H9z"/>',
  alH: '<path d="M3 12h18M6 7v10h4V7zM14 9v6h4V9z"/>',
  alG: '<path d="M4 4h16v16H4zM4 10h16M4 15h16M10 4v16M15 4v16"/>',
});

const IX_TEXT = {
  fr: { align: "Aligner / pivoter", al_left: "Gauche", al_right: "Droite", al_top: "Haut", al_bottom: "Bas", al_vcenter: "Centrer V", al_hcenter: "Centrer H", al_grid: "Grille", al_rotate: "Pivoter", actions: "Actions", edit: "Symbole", editTip: "Éditer le symbole (tous les éléments qui l'utilisent suivent)", dup: "Dupliquer",
    locate: "Centrer", locateTip: "Centrer la vue sur l'élément", copy: "Copier", cut: "Couper", paste: "Coller", danger: "Suppression",
    embedded: "Symbole intégré au projet", st_draft: "Brouillon", st_validated: "Validé", st_obsolete: "Obsolète",
    lt_master: "Maître", lt_slave: "Esclave", lt_next_report: "Renvoi →", lt_previous_report: "← Renvoi" },
  en: { align: "Align / rotate", al_left: "Left", al_right: "Right", al_top: "Top", al_bottom: "Bottom", al_vcenter: "Centre V", al_hcenter: "Centre H", al_grid: "Grid", al_rotate: "Rotate", al_left_tip: "Align left", al_right_tip: "Align right", al_top_tip: "Align top", al_bottom_tip: "Align bottom", al_vcenter_tip: "Same column (centre vertically)", al_hcenter_tip: "Same row (centre horizontally)", al_grid_tip: "Snap to the grid", al_rotate_tip: "Rotate the group 90°", actions: "Actions", edit: "Symbol", editTip: "Edit the symbol (every element using it follows)", dup: "Duplicate",
    locate: "Center", locateTip: "Center the view on the element", copy: "Copy", cut: "Cut", paste: "Paste", danger: "Delete",
    embedded: "Symbol embedded in the project", st_draft: "Draft", st_validated: "Validated", st_obsolete: "Obsolete",
    lt_master: "Master", lt_slave: "Slave", lt_next_report: "Report →", lt_previous_report: "← Report" },
  de: { align: "Ausrichten / drehen", al_left: "Links", al_right: "Rechts", al_top: "Oben", al_bottom: "Unten", al_vcenter: "Zentr. V", al_hcenter: "Zentr. H", al_grid: "Raster", al_rotate: "Drehen", actions: "Aktionen", edit: "Symbol", editTip: "Symbol bearbeiten (alle Elemente, die es verwenden, folgen)", dup: "Duplizieren",
    locate: "Zentrieren", locateTip: "Ansicht auf das Element zentrieren", copy: "Kopieren", cut: "Ausschneiden", paste: "Einfügen", danger: "Löschen",
    embedded: "Symbol in das Projekt eingebettet", st_draft: "Entwurf", st_validated: "Freigegeben", st_obsolete: "Veraltet",
    lt_master: "Master", lt_slave: "Slave", lt_next_report: "Verweis →", lt_previous_report: "← Verweis" },
  es: { align: "Alinear / girar", al_left: "Izquierda", al_right: "Derecha", al_top: "Arriba", al_bottom: "Abajo", al_vcenter: "Centrar V", al_hcenter: "Centrar H", al_grid: "Rejilla", al_rotate: "Girar", actions: "Acciones", edit: "Símbolo", editTip: "Editar el símbolo (todos los elementos que lo usan lo siguen)", dup: "Duplicar",
    locate: "Centrar", locateTip: "Centrar la vista en el elemento", copy: "Copiar", cut: "Cortar", paste: "Pegar", danger: "Eliminar",
    embedded: "Símbolo integrado en el proyecto", st_draft: "Borrador", st_validated: "Validado", st_obsolete: "Obsoleto",
    lt_master: "Maestro", lt_slave: "Esclavo", lt_next_report: "Reenvío →", lt_previous_report: "← Reenvío" },
  it: { align: "Allinea / ruota", al_left: "Sinistra", al_right: "Destra", al_top: "Alto", al_bottom: "Basso", al_vcenter: "Centra V", al_hcenter: "Centra H", al_grid: "Griglia", al_rotate: "Ruota", actions: "Azioni", edit: "Simbolo", editTip: "Modifica il simbolo (tutti gli elementi che lo usano seguono)", dup: "Duplica",
    locate: "Centra", locateTip: "Centra la vista sull'elemento", copy: "Copia", cut: "Taglia", paste: "Incolla", danger: "Eliminazione",
    embedded: "Simbolo integrato nel progetto", st_draft: "Bozza", st_validated: "Validato", st_obsolete: "Obsoleto",
    lt_master: "Master", lt_slave: "Slave", lt_next_report: "Rinvio →", lt_previous_report: "← Rinvio" },
};
function ixText(k) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  return (IX_TEXT[lang] || IX_TEXT.en)[k] || IX_TEXT.fr[k] || "";
}

(function injectInspectorStyles() {
  const st = document.createElement("style");
  st.textContent = `
.ix { display: flex; flex-direction: column; }
.ix .qp-sec, .ix .inspector-field > label:first-child { display: block; font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
  color: var(--ink-soft, #5b6675); margin: 16px 0 8px; }
.ix .inspector-field { margin: 0; padding: 0; border: 0; }
.ix .hint { padding: 0; }
.ix .qp-btn, .ix .qp-tile { margin: 0; }
/* identity card */
.ix-head { display: flex; gap: 10px; align-items: flex-start; padding: 10px; border: 1px solid var(--line, #d8dee6); border-radius: 10px;
  background: var(--panel-2, #fbfcfd); }
.ix-thumb { width: 56px; height: 56px; flex: none; display: flex; align-items: center; justify-content: center; border: 1px solid var(--line, #d8dee6);
  border-radius: 8px; background: var(--field, #fff); }
.ix-thumb-svg { width: 46px; height: 46px; overflow: visible; }
.ix-thumb-g * { fill: none; stroke: var(--ink, #1c2530); stroke-width: 1.2; vector-effect: non-scaling-stroke; }
.ix-thumb-g text { fill: var(--ink, #1c2530); stroke: none; }
.ix-thumb-none { fill: none; stroke: var(--ink-soft, #5b6675); stroke-dasharray: 2 2; }
.ix-id { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
.ix .ix-ref { height: 34px; }
.ix .ix-ref input { font-weight: 700; font-size: 15px; }
.ix-sym { font-size: 12px; color: var(--ink-soft, #5b6675); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ix-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.ix-chip { display: inline-flex; align-items: center; gap: 3px; height: 20px; padding: 0 7px; border-radius: 10px; font-size: 11px; font-weight: 600;
  background: var(--hover, #eef1f5); color: var(--ink-soft, #5b6675); white-space: nowrap; }
.ix-chip .qp-ico { width: 12px; height: 12px; }
.ix-chip.st-validated, .ix-chip.ok { background: color-mix(in srgb, #1a7f37 15%, transparent); color: #1a7f37; }
.ix-chip.st-obsolete { background: var(--error-bg, #fbe4e2); color: var(--danger-ink, #d1242f); }
.ix-chip-link { background: var(--accent-soft, #dbe7fe); color: var(--accent, #2563eb); }
/* action tiles */
.ix-tiles .se-entry { display: contents; }
.ix .qp-tile { min-height: 58px; padding: 8px 4px 6px; }
.ix .qp-tile:disabled { opacity: .45; cursor: default; }
/* fields */
.ix .qp-field input, .ix .qp-field select { flex: 1; min-width: 0; border: 0; outline: 0; background: none; padding: 0; margin: 0; font: inherit;
  color: var(--ink, #1c2530); box-shadow: none; height: auto; }
.ix-pos { display: grid; grid-template-columns: 1fr 1fr 1.1fr 36px; gap: 6px; }
.ix-pos .qp-field { padding: 0 6px 0 8px; gap: 6px; }
.ix-k { font-weight: 700; font-size: 12px; color: var(--ink-soft, #5b6675); }
.ix .ix-apply { width: 36px; padding: 0; justify-content: center; }
.ix .ix-apply .qp-ico { color: var(--accent, #2563eb); }
.ix-hint { margin: 6px 0 0; font-size: 11px; color: var(--ink-soft, #5b6675); }
/* sections filled by fillDeviceExtras */
.ix input[type=text], .ix input[type=number], .ix select { box-sizing: border-box; height: 32px; padding: 0 8px; border: 1px solid var(--line, #d8dee6);
  border-radius: 8px; background: var(--field, #fff); color: var(--ink, #1c2530); font: inherit; }
.ix input[type=text]:focus, .ix input[type=number]:focus, .ix select:focus { outline: 0; border-color: var(--accent, #2563eb);
  box-shadow: 0 0 0 3px var(--accent-soft, #dbe7fe); }
.ix .qp-field input, .ix .qp-field select { height: auto; border: 0; padding: 0; box-shadow: none; border-radius: 0; }
.ix .info-grid { display: grid; grid-template-columns: 96px 1fr; gap: 4px 8px; align-items: center; font-size: 12px; color: var(--ink-soft, #5b6675); }
.ix .info-grid input, .ix .info-grid select { width: 100%; min-width: 0; height: 28px; }
.ix .info-grid > span { line-height: 1.15; }
.ix #dev-infos + button.primary { margin-top: 10px; width: 100%; height: 36px; border-radius: 8px; }
.ix button:not(.qp-tile):not(.qp-btn):not(.qp-go):not(.ix-x):not(.icon-danger):not(.dt-del):not(.cp-go):not(.ex-btn):not(.primary) { height: 32px; padding: 0 10px;
  border: 1px solid var(--line, #d8dee6); border-radius: 8px; background: var(--field, #fff); color: var(--ink, #1c2530); font: inherit; cursor: pointer; }
.ix .dt-actions { display: flex; gap: 6px; margin-top: 8px; }
.ix .dt-actions select { flex: 1; min-width: 0; }
.ix .dt-hint { font-size: 11px; margin-top: 6px; }
.ix .dt-row { grid-template-columns: 80px 1fr 52px 28px; }
.ix .dt-size { height: 28px; }
.ix .dt-del { height: 28px; border-radius: 6px; }
.ix .link-list { display: flex; flex-direction: column; gap: 4px; margin-bottom: 6px; }
.ix .link-list + select { width: 100%; }
.ix .link-list .ex-btn { height: 26px; padding: 0 8px; border-radius: 6px; font-size: 12px; }
.ix .cp-go { width: 100%; border-radius: 8px; padding: 6px 10px; }
/* lists: terminals, connections, links */
.ix-list { display: flex; flex-direction: column; border: 1px solid var(--line, #d8dee6); border-radius: 8px; overflow: hidden; }
.ix .ix-row, .ix .link-list .conn-row { display: flex; align-items: center; gap: 8px; min-height: 32px; padding: 0 8px 0 10px; margin: 0;
  border: 0; border-bottom: 1px solid var(--line, #d8dee6); font-size: 12px; background: var(--field, #fff); }
.ix .ix-list .ix-row:last-child { border-bottom: 0; }
.ix .link-list .conn-row { border: 1px solid var(--line, #d8dee6); border-radius: 8px; }
.ix .link-list .conn-row > span:first-child { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ix .conn-row:hover { background: var(--hover, #eef1f5); }
.ix-row .dot { margin: 0; }
.ix-grow { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ix-row > .qp-ico { width: 14px; height: 14px; color: var(--ink-soft, #5b6675); }
.ix-num { min-width: 26px; padding: 0 6px; height: 20px; line-height: 20px; border-radius: 5px; text-align: center; font-weight: 700; font-size: 11px;
  background: var(--accent-soft, #dbe7fe); color: var(--accent, #2563eb); }
.ix-empty { color: var(--ink-soft, #5b6675); }
.ix .ix-x, .ix .icon-danger { display: inline-flex; align-items: center; justify-content: center; width: 26px; height: 26px; padding: 0; flex: none;
  border: 1px solid transparent; border-radius: 6px; background: none; color: var(--ink-soft, #5b6675); cursor: pointer; }
.ix .ix-x:hover, .ix .icon-danger:hover { color: var(--danger-ink, #d1242f); border-color: var(--line, #d8dee6); background: var(--error-bg, #fbe4e2); }
.ix .ix-x .qp-ico { width: 14px; height: 14px; }
:root[data-theme="dark"] .ix .ix-x { border-color: transparent !important; background: none !important; }
:root[data-theme="dark"] .ix .ix-x:hover { border-color: var(--line) !important; background: var(--error-bg, #3a1512) !important; color: var(--danger-ink); }
:root[data-theme="dark"] .ix-chip.st-validated, :root[data-theme="dark"] .ix-chip.ok { color: #57c26f; background: rgba(87, 194, 111, .14); }
/* delete */
.ix-danger { display: flex; flex-direction: column; gap: 8px; margin-bottom: 12px; }
.ix-check { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-soft, #5b6675); }
.ix-danger .qp-btn { justify-content: center; }
.ix-danger .qp-btn .qp-ico { color: inherit; }
.ix-sel-count { font: 700 22px/1 system-ui, sans-serif; color: var(--accent, #2563eb); }
.ix-sel-title { font-weight: 700; font-size: 14px; color: var(--ink, #1c2530); }
.ix-sel .ix-chips { max-height: 92px; overflow: auto; }
.ix-align { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
.ix .ix-al { flex-direction: column; justify-content: center; gap: 3px; height: 54px; padding: 4px 2px; font-size: 11px; white-space: normal;
  text-align: center; line-height: 1.1; }
.ix .ix-al .qp-ico { width: 18px; height: 18px; color: var(--accent, #2563eb); }
.ix .qp-tile.ix-tile-accent { border-color: var(--accent, #2563eb); background: var(--accent-soft, #dbe7fe); }
.ix .qp-tile .ix-tile-sub { display: block; max-width: 100%; font-size: 10px; color: var(--ink-soft, #5b6675); overflow: hidden;
  text-overflow: ellipsis; white-space: nowrap; }
.ix .ix-sel-del { width: 100%; justify-content: center; }
.ix-sel .ix-hint { margin-top: 8px; line-height: 1.4; }
`;
  document.head.appendChild(st);
})();

// the symbol editor's panel follows a language change (the Inspector already does)
onLanguageChange(() => { if (document.getElementById("se-panel") && SE.data) seRenderPanel(); });


// ---- CAD export of the current folio: DWG (AutoCAD) and DXF --------------------------------
// GET /projects/{id}/export?format=dwg|dxf&diagram_id=. The DXF is written by
// the server itself; the DWG needs a DXF->DWG converter on the server (ODA File
// Converter or LibreDWG): without one the server answers CONVERTER_MISSING and
// the DXF is offered instead (AutoCAD opens it and saves it as DWG).
const CAD_TEXT = {
  fr: { ph: "Export CAO…", dwg: "Folio en DWG (AutoCAD)", dxf: "Folio en DXF", tip: "Exporter le folio affiché pour AutoCAD (DWG ou DXF)",
    missing: "Le DWG n'est pas disponible : aucun convertisseur DXF → DWG (ODA File Converter ou LibreDWG) n'est installé sur le serveur.\n\nTélécharger le folio en DXF à la place ? AutoCAD l'ouvre directement et peut l'enregistrer en DWG.",
    done: "Folio exporté : {name}", failed: "Export {fmt} impossible : {msg}", nofolio: "Ouvrez d'abord un folio." },
  en: { ph: "CAD export…", dwg: "Folio as DWG (AutoCAD)", dxf: "Folio as DXF", tip: "Export the displayed folio for AutoCAD (DWG or DXF)",
    missing: "DWG is not available: no DXF → DWG converter (ODA File Converter or LibreDWG) is installed on the server.\n\nDownload the folio as DXF instead? AutoCAD opens it directly and can save it as DWG.",
    done: "Folio exported: {name}", failed: "{fmt} export failed: {msg}", nofolio: "Open a folio first." },
  de: { ph: "CAD-Export…", dwg: "Blatt als DWG (AutoCAD)", dxf: "Blatt als DXF", tip: "Angezeigtes Blatt für AutoCAD exportieren (DWG oder DXF)",
    missing: "DWG ist nicht verfügbar: Auf dem Server ist kein DXF → DWG-Konverter (ODA File Converter oder LibreDWG) installiert.\n\nStattdessen das Blatt als DXF herunterladen? AutoCAD öffnet es direkt und kann es als DWG speichern.",
    done: "Blatt exportiert: {name}", failed: "{fmt}-Export fehlgeschlagen: {msg}", nofolio: "Öffnen Sie zuerst ein Blatt." },
  es: { ph: "Exportar CAD…", dwg: "Folio en DWG (AutoCAD)", dxf: "Folio en DXF", tip: "Exportar el folio mostrado para AutoCAD (DWG o DXF)",
    missing: "DWG no disponible: no hay ningún conversor DXF → DWG (ODA File Converter o LibreDWG) instalado en el servidor.\n\n¿Descargar el folio en DXF? AutoCAD lo abre directamente y puede guardarlo en DWG.",
    done: "Folio exportado: {name}", failed: "Exportación {fmt} imposible: {msg}", nofolio: "Abra primero un folio." },
  it: { ph: "Esporta CAD…", dwg: "Foglio in DWG (AutoCAD)", dxf: "Foglio in DXF", tip: "Esporta il foglio visualizzato per AutoCAD (DWG o DXF)",
    missing: "DWG non disponibile: sul server non è installato alcun convertitore DXF → DWG (ODA File Converter o LibreDWG).\n\nScaricare il foglio in DXF? AutoCAD lo apre direttamente e può salvarlo in DWG.",
    done: "Foglio esportato: {name}", failed: "Esportazione {fmt} non riuscita: {msg}", nofolio: "Apri prima un foglio." },
};
function cadText(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  let s = (CAD_TEXT[lang] || CAD_TEXT.en)[k] || CAD_TEXT.fr[k];
  if (params) s = s.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return s;
}

async function exportFolioCad(fmt) {
  if (!state.projectId || !state.diagramId) { setStatus(cadText("nofolio"), "error"); return; }
  const url = `/projects/${state.projectId}/export?format=${fmt}&diagram_id=${encodeURIComponent(state.diagramId)}`;
  setStatus("…", "");
  let res;
  try { res = await fetch(url); } catch (e) { setStatus(cadText("failed", { fmt: fmt.toUpperCase(), msg: e.message }), "error"); return; }
  if (!res.ok) {
    let err = {};
    try { err = ((await res.json()).errors || [])[0] || {}; } catch (e) { /* not JSON */ }
    if (fmt === "dwg" && err.code === "CONVERTER_MISSING") {
      setStatus(cadText("failed", { fmt: "DWG", msg: "CONVERTER_MISSING" }), "warn");
      if (confirm(cadText("missing"))) exportFolioCad("dxf");
      return;
    }
    setStatus(cadText("failed", { fmt: fmt.toUpperCase(), msg: err.message || res.status }), "error");
    return;
  }
  const cd = res.headers.get("Content-Disposition") || "";
  const m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="([^"]+)"/i.exec(cd);
  const name = m ? decodeURIComponent(m[1]) : `folio.${fmt}`;
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  setStatus(cadText("done", { name }), "ok");
}

(function addCadExportControl() {
  const svgBtn = document.getElementById("btn-svg");
  if (!svgBtn || document.getElementById("cad-export")) return;
  const wrap = document.createElement("label");
  wrap.className = "tb-button tb-select";
  wrap.innerHTML = `<svg class="tb-icon" viewBox="0 0 24 24"><path d="M4 20h16M6 16l4-10 4 10M7.5 12h5M16 6h4v4"/></svg>
    <select id="cad-export"><option value=""></option><option value="dwg"></option><option value="dxf"></option></select>`;
  svgBtn.after(wrap);
  const sel = wrap.querySelector("select");
  const texts = () => {
    wrap.title = cadText("tip");
    sel.options[0].textContent = cadText("ph");
    sel.options[1].textContent = cadText("dwg");
    sel.options[2].textContent = cadText("dxf");
  };
  texts();
  if (typeof onLanguageChange === "function") onLanguageChange(texts);
  sel.addEventListener("change", () => { const v = sel.value; sel.value = ""; if (v) exportFolioCad(v); });
})();


// ---- navigation between the single-line (distribution) and multi-line folios ------------
// The two representations are linked by designation (qet_parser.distribution).
// * a ⇄ badge on every linked element: click to jump to its counterpart(s);
// * key U: the selected element's counterpart, or, with nothing selected, the
//   folio of the other kind that shares the most designations with this one;
// * every jump can be undone: "← back" chip on the canvas, or Alt+←;
// * the "EtapX Schematic" tab lists all the links (tile "Unifilaire ↔ Multifilaire");
// * the element arrived at is flashed.
const DN_TEXT = {
  fr: { prefBadges: "Badges ⇄ unifilaire / multifilaire", prefOn: "Afficher", prefOff: "Masquer", badgesOn: "Badges ⇄ affichés (Maj+U pour masquer)", badgesOff: "Badges ⇄ masqués (Maj+U pour afficher)", shortS: "absent du multifilaire", shortD: "absent de l'unifilaire", tile: "Unifilaire ↔ Multifilaire", badge: "Voir sur le schéma {kind} (U)", multi: "multifilaire", single: "unifilaire",
    missingS: "{ref} n'est sur aucun folio multifilaire", missingD: "{ref} n'est pas sur le schéma de distribution",
    back: "Retour", backTip: "Revenir à {where} (Alt+←)", none: "Pas d'équivalent pour {ref} sur l'autre schéma.",
    nolinks: "Aucun schéma de distribution dans ce projet (⋯ d'un folio › Marquer comme schéma de distribution).",
    nofolio: "Aucun folio {kind} ne partage de repère avec ce folio.", opened: "Folio {kind} : {folio}",
    choose: "{ref} est sur plusieurs folios :", ref: "Repère", st: "État", linked: "lié", diff: "différences",
    hint: "Cliquez une position pour y aller. Raccourci U : basculer unifilaire ↔ multifilaire ; Alt+← : revenir." },
  en: { prefBadges: "⇄ single-line / multi-line badges", prefOn: "Show", prefOff: "Hide", badgesOn: "⇄ badges shown (Shift+U to hide)", badgesOff: "⇄ badges hidden (Shift+U to show)", shortS: "not on multi-line", shortD: "not on single-line", tile: "Single-line ↔ Multi-line", badge: "Show on the {kind} diagram (U)", multi: "multi-line", single: "single-line",
    missingS: "{ref} is on no multi-line folio", missingD: "{ref} is not on the distribution diagram",
    back: "Back", backTip: "Back to {where} (Alt+←)", none: "No counterpart for {ref} on the other diagram.",
    nolinks: "No distribution diagram in this project (folio ⋯ › Mark as distribution diagram).",
    nofolio: "No {kind} folio shares a designation with this folio.", opened: "{kind} folio: {folio}",
    choose: "{ref} is on several folios:", ref: "Designation", st: "Status", linked: "linked", diff: "differences",
    hint: "Click a position to go there. Shortcut U: switch single-line ↔ multi-line; Alt+←: go back." },
  de: { prefBadges: "⇄-Symbole einpolig / mehrpolig", prefOn: "Anzeigen", prefOff: "Ausblenden", badgesOn: "⇄-Symbole sichtbar (Umschalt+U zum Ausblenden)", badgesOff: "⇄-Symbole ausgeblendet (Umschalt+U zum Anzeigen)", shortS: "fehlt mehrpolig", shortD: "fehlt einpolig", tile: "Einpolig ↔ Mehrpolig", badge: "Im {kind} Plan anzeigen (U)", multi: "mehrpoligen", single: "einpoligen",
    missingS: "{ref} ist auf keinem mehrpoligen Blatt", missingD: "{ref} fehlt im Verteilungsplan",
    back: "Zurück", backTip: "Zurück zu {where} (Alt+←)", none: "Kein Gegenstück für {ref} im anderen Plan.",
    nolinks: "Kein Verteilungsplan in diesem Projekt (Blatt ⋯ › Als Verteilungsplan markieren).",
    nofolio: "Kein {kind} Blatt teilt ein Kennzeichen mit diesem Blatt.", opened: "{kind} Blatt: {folio}",
    choose: "{ref} ist auf mehreren Blättern:", ref: "Kennzeichen", st: "Status", linked: "verknüpft", diff: "Unterschiede",
    hint: "Position anklicken, um hinzuspringen. Taste U: einpolig ↔ mehrpolig; Alt+←: zurück." },
  es: { prefBadges: "Insignias ⇄ unifilar / multifilar", prefOn: "Mostrar", prefOff: "Ocultar", badgesOn: "Insignias ⇄ visibles (Mayús+U para ocultar)", badgesOff: "Insignias ⇄ ocultas (Mayús+U para mostrar)", shortS: "falta en multifilar", shortD: "falta en unifilar", tile: "Unifilar ↔ Multifilar", badge: "Ver en el esquema {kind} (U)", multi: "multifilar", single: "unifilar",
    missingS: "{ref} no está en ningún folio multifilar", missingD: "{ref} no está en el esquema de distribución",
    back: "Volver", backTip: "Volver a {where} (Alt+←)", none: "Sin equivalente para {ref} en el otro esquema.",
    nolinks: "No hay esquema de distribución en este proyecto (⋯ de un folio › Marcar como esquema de distribución).",
    nofolio: "Ningún folio {kind} comparte referencia con este folio.", opened: "Folio {kind}: {folio}",
    choose: "{ref} está en varios folios:", ref: "Referencia", st: "Estado", linked: "vinculado", diff: "diferencias",
    hint: "Haga clic en una posición para ir. Atajo U: unifilar ↔ multifilar; Alt+←: volver." },
  it: { prefBadges: "Badge ⇄ unifilare / multifilare", prefOn: "Mostra", prefOff: "Nascondi", badgesOn: "Badge ⇄ visibili (Maiusc+U per nascondere)", badgesOff: "Badge ⇄ nascosti (Maiusc+U per mostrare)", shortS: "assente nel multifilare", shortD: "assente nell'unifilare", tile: "Unifilare ↔ Multifilare", badge: "Mostra sullo schema {kind} (U)", multi: "multifilare", single: "unifilare",
    missingS: "{ref} non è su nessun foglio multifilare", missingD: "{ref} non è sullo schema di distribuzione",
    back: "Indietro", backTip: "Torna a {where} (Alt+←)", none: "Nessun corrispondente per {ref} sull'altro schema.",
    nolinks: "Nessuno schema di distribuzione in questo progetto (⋯ di un foglio › Segna come schema di distribuzione).",
    nofolio: "Nessun foglio {kind} condivide una sigla con questo foglio.", opened: "Foglio {kind}: {folio}",
    choose: "{ref} è su più fogli:", ref: "Sigla", st: "Stato", linked: "collegato", diff: "differenze",
    hint: "Fai clic su una posizione per andarci. Tasto U: unifilare ↔ multifilare; Alt+←: indietro." },
};
function dnText(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  let s = (DN_TEXT[lang] || DN_TEXT.en)[k] || DN_TEXT.fr[k];
  if (params) s = s.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return s;
}

const DN = { links: [], byDev: new Map(), places: {}, project: null, back: [], flash: null };

// display preference: the ⇄ badges can be hidden (Preferences menu, or Shift+U); kept per browser
function dnBadgesShown() {
  try { return localStorage.getItem("etap.dnBadges") !== "hidden"; } catch (e) { return DN.badgesMem !== false; }
}
function dnSetBadges(show) {
  try { localStorage.setItem("etap.dnBadges", show ? "shown" : "hidden"); } catch (e) { DN.badgesMem = show; }
  const sel = document.getElementById("pref-dn-badges");
  if (sel) sel.value = show ? "shown" : "hidden";
  renderCanvas();
  setStatus(dnText(show ? "badgesOn" : "badgesOff"), "ok");
}
(function installDnBadgesPref() {
  const menu = document.getElementById("prefs-menu");
  if (!menu || document.getElementById("pref-dn-badges")) return;
  const row = document.createElement("label");
  row.className = "pref-row";
  row.innerHTML = `<span></span><select id="pref-dn-badges"><option value="shown"></option><option value="hidden"></option></select>`;
  menu.insertBefore(row, document.getElementById("dock-reset") || null);
  const sel = row.querySelector("select");
  const texts = () => {
    row.querySelector("span").textContent = dnText("prefBadges");
    sel.options[0].textContent = dnText("prefOn");
    sel.options[1].textContent = dnText("prefOff");
  };
  texts();
  sel.value = dnBadgesShown() ? "shown" : "hidden";
  sel.addEventListener("change", () => dnSetBadges(sel.value === "shown"));
  if (typeof onLanguageChange === "function") onLanguageChange(texts);
})();

async function dnLoad() {
  const folios = explorer.folios[state.projectId] || [];
  if (!state.projectId || !folios.some(isDistributionFolio)) { DN.links = []; DN.byDev = new Map(); DN.places = {}; return; }
  const r = await callTool("get_distribution_links", {});
  DN.links = (r.ok && r.data) || [];
  DN.byDev = new Map();
  DN.places = {};
  for (const l of DN.links) {
    Object.assign(DN.places, l.places || {});
    for (const id of l.distribution) DN.byDev.set(id, { link: l, side: "distribution", others: l.schematic });
    for (const id of l.schematic) DN.byDev.set(id, { link: l, side: "schematic", others: l.distribution });
  }
}

function dnWhereNow() {
  const folios = explorer.folios[state.projectId] || [];
  const f = folios.find((x) => x.id === state.diagramId);
  const dev = state.selectedDeviceId && state.devices.find((d) => d.id === state.selectedDeviceId);
  return { diagramId: state.diagramId, view: state.view ? { ...state.view } : null, deviceId: dev ? dev.id : null,
    label: (dev && dev.reference ? dev.reference + " · " : "") + (f ? f.title || f.id : "") };
}

// jump to a device (with the way back recorded) and flash it
async function dnGo(deviceId) {
  if (!deviceId) return;
  DN.back.push(dnWhereNow());
  if (DN.back.length > 30) DN.back.shift();
  await goToEntity(deviceId);
  DN.flash = { id: deviceId, until: Date.now() + 1600 };
  renderCanvas();
  setTimeout(() => { DN.flash = null; renderCanvas(); }, 1650);
  dnRenderBack();
}

async function dnGoFolio(diagramId) {
  DN.back.push(dnWhereNow());
  await openFolio(diagramId);
  dnRenderBack();
}

async function dnBack() {
  const w = DN.back.pop();
  if (!w) return;
  await openFolio(w.diagramId);
  if (w.view) { state.view = w.view; }
  if (w.deviceId) selectDevice(w.deviceId);
  renderCanvas();
  dnRenderBack();
}

function dnRenderBack() {
  const wrap = document.getElementById("canvas-wrap");
  if (!wrap) return;
  let chip = document.getElementById("dn-back");
  const w = DN.back[DN.back.length - 1];
  if (!w) { if (chip) chip.remove(); return; }
  if (!chip) {
    chip = document.createElement("button");
    chip.id = "dn-back";
    chip.type = "button";
    chip.onclick = () => dnBack();
    wrap.appendChild(chip);
  }
  chip.innerHTML = `<span class="dn-back-arrow">←</span> ${esc(dnText("back"))} <span class="dn-back-where">${esc(w.label)}</span>`;
  chip.title = dnText("backTip", { where: w.label });
}

// the counterparts of a device: one -> go; several -> a small chooser
function dnJump(deviceId, anchorEvt) {
  const e = DN.byDev.get(deviceId);
  const dev = state.devices.find((d) => d.id === deviceId);
  const ref = (dev && dev.reference) || (e && e.link.designation) || "";
  if (!e || !e.others.length) {
    setStatus(e ? dnText(e.side === "distribution" ? "missingS" : "missingD", { ref }) : dnText("none", { ref }), "warn");
    return;
  }
  if (e.others.length === 1) { dnGo(e.others[0]); return; }
  dnCloseMenu();
  const m = document.createElement("div");
  m.id = "dn-menu";
  m.className = "dn-menu";
  m.innerHTML = `<div class="dn-menu-h">${esc(dnText("choose", { ref }))}</div>` + e.others.map((id) => {
    const pl = DN.places[id] || {};
    return `<button type="button" data-id="${esc(id)}">${qpIcon("arrow")}<span>${esc(pl.folio || "")}</span><span class="ix-chip">${esc(pl.position || "")}</span></button>`;
  }).join("");
  document.body.appendChild(m);
  const x = anchorEvt ? anchorEvt.clientX : window.innerWidth / 2, y = anchorEvt ? anchorEvt.clientY : window.innerHeight / 2;
  m.style.left = Math.min(x + 6, window.innerWidth - m.offsetWidth - 8) + "px";
  m.style.top = Math.min(y + 6, window.innerHeight - m.offsetHeight - 8) + "px";
  m.querySelectorAll("button").forEach((b) => { b.onclick = () => { dnCloseMenu(); dnGo(b.dataset.id); }; });
  setTimeout(() => document.addEventListener("pointerdown", dnMenuAway, true), 0);
}
function dnMenuAway(e) { if (!e.target.closest("#dn-menu")) dnCloseMenu(); }
function dnCloseMenu() { const m = document.getElementById("dn-menu"); if (m) m.remove(); document.removeEventListener("pointerdown", dnMenuAway, true); }

// U with nothing selected: the folio of the other kind sharing the most designations
function dnOtherFolio() {
  const folios = explorer.folios[state.projectId] || [];
  const here = folios.find((f) => f.id === state.diagramId);
  const onDist = isDistributionFolio(here);
  const count = new Map();
  for (const [id, e] of DN.byDev) {
    const pl = DN.places[id];
    if (!pl || pl.diagram_id !== state.diagramId) continue;
    for (const o of e.others) { const d = (DN.places[o] || {}).diagram_id; if (d) count.set(d, (count.get(d) || 0) + 1); }
  }
  let best = [...count.entries()].sort((a, b) => b[1] - a[1])[0];
  if (!best) {  // nothing shared: just the first folio of the other kind
    const f = folios.find((x) => isDistributionFolio(x) !== onDist && !isSynopticFolio(x));
    best = f ? [f.id, 0] : null;
  }
  return best ? { folio: folios.find((f) => f.id === best[0]), shared: best[1], onDist } : { onDist };
}

async function dnToggle() {
  if (!state.projectId) return;
  if (!DN.links.length && !(explorer.folios[state.projectId] || []).some(isDistributionFolio)) { setStatus(dnText("nolinks"), "warn"); return; }
  if (state.selectedDeviceId && state.selection.size <= 1) { dnJump(state.selectedDeviceId); return; }
  const o = dnOtherFolio();
  const kind = dnText(o.onDist ? "multi" : "single");
  if (!o.folio) { setStatus(dnText("nofolio", { kind }), "warn"); return; }
  await dnGoFolio(o.folio.id);
  setStatus(dnText("opened", { kind, folio: o.folio.title || o.folio.id }), "ok");
}

// canvas: ⇄ badge at the top-right corner of every element present in the other representation
function dnBadgePos(dev) {
  const lay = state.layoutById[dev.id] || {};
  const b = lay.bbox || { x0: -15, y0: -15, x1: 15, y1: 15 };
  const o = (dev.orientation || 0) % 4;
  const rot = (x, y) => { for (let i = 0; i < o; i++) [x, y] = [-y, x]; return [x, y]; };
  const pts = [[b.x0, b.y0], [b.x1, b.y0], [b.x0, b.y1], [b.x1, b.y1]].map(([x, y]) => rot(x, y));
  return { x: dev.x + Math.max(...pts.map((p) => p[0])) + 2, y: dev.y + Math.min(...pts.map((p) => p[1])) - 2 };
}
{
  const baseRenderDn = renderCanvas;
  renderCanvas = function () {
    baseRenderDn.apply(this, arguments);
    const svg = document.getElementById("canvas");
    if (!svg || (state.drag && state.drag.moved)) return;
    const showBadges = dnBadgesShown() && DN.byDev.size;
    if (!showBadges && !DN.flash) return;
    const folios = explorer.folios[state.projectId] || [];
    const onDist = isDistributionFolio(folios.find((f) => f.id === state.diagramId));
    const layer = svgEl(NS, "g", { class: "dn-badges" });
    for (const dev of showBadges ? state.devices : []) {
      const e = DN.byDev.get(dev.id);
      if (!e) continue;
      const { x, y } = dnBadgePos(dev);
      const ok = e.others.length > 0;
      const g = svgEl(NS, "g", { class: "dn-badge" + (ok ? "" : " missing") + (e.link.mismatches && e.link.mismatches.length ? " diff" : ""),
        transform: `translate(${x} ${y})`, "data-id": dev.id });
      g.appendChild(svgEl(NS, "rect", { x: -7, y: -5, width: 14, height: 10, rx: 3 }));
      const tx = svgEl(NS, "text", { x: 0, y: 0.4, "text-anchor": "middle", "dominant-baseline": "middle" });
      tx.textContent = ok ? "⇄" : "?";
      g.appendChild(tx);
      const ti = document.createElementNS(NS, "title");
      ti.textContent = ok ? dnText("badge", { kind: dnText(onDist ? "multi" : "single") })
        : dnText(e.side === "distribution" ? "missingS" : "missingD", { ref: dev.reference || "" });
      g.appendChild(ti);
      g.addEventListener("pointerdown", (ev) => ev.stopPropagation());
      g.addEventListener("click", (ev) => { ev.stopPropagation(); dnJump(dev.id, ev); });
      layer.appendChild(g);
    }
    if (DN.flash && DN.flash.until > Date.now()) {
      const dev = state.devices.find((d) => d.id === DN.flash.id);
      if (dev) {
        const lay = state.layoutById[dev.id] || {};
        const b = lay.bbox || { x0: -15, y0: -15, x1: 15, y1: 15 };
        const r = Math.max(b.x1 - b.x0, b.y1 - b.y0) / 2 + 10;
        layer.appendChild(svgEl(NS, "circle", { cx: dev.x, cy: dev.y, r, class: "dn-flash" }));
      }
    }
    svg.appendChild(layer);
  };
}
{
  const baseRefreshDn = refreshDiagram;
  refreshDiagram = async function () {
    const r = await baseRefreshDn.apply(this, arguments);
    if (DN.project !== state.projectId) { DN.project = state.projectId; DN.back = []; dnRenderBack(); }
    await dnLoad();
    renderCanvas();
    return r;
  };
}

// keyboard: U = switch, Alt+← = back
document.addEventListener("keydown", (evt) => {
  if (editorShortcutsBlocked()) return;
  const tag = (evt.target && evt.target.tagName) || "";
  if (/INPUT|SELECT|TEXTAREA/.test(tag) || (evt.target && evt.target.isContentEditable)) return;
  if (evt.altKey && evt.key === "ArrowLeft" && DN.back.length) { evt.preventDefault(); dnBack(); return; }
  if (!evt.ctrlKey && !evt.metaKey && !evt.altKey && evt.shiftKey && (evt.key === "u" || evt.key === "U")) {
    evt.preventDefault(); dnSetBadges(!dnBadgesShown()); return;
  }
  if (!evt.ctrlKey && !evt.metaKey && !evt.altKey && (evt.key === "u" || evt.key === "U")) { evt.preventDefault(); dnToggle(); }
});

// the Inspector's counterpart buttons go through dnGo (way back + flash)
document.addEventListener("click", (evt) => {
  const b = evt.target.closest && evt.target.closest(".cp-section .cp-go");
  if (!b || !b.dataset.dnId) return;
  evt.stopImmediatePropagation();
  dnGo(b.dataset.dnId);
}, true);
{
  const baseCp = renderCounterparts;
  renderCounterparts = async function (container, dev) {
    await baseCp.apply(this, arguments);
    const box = container.querySelector(".cp-section");
    if (!box) return;
    const e = DN.byDev.get(dev.id);
    const ids = e ? e.others : [];
    box.querySelectorAll(".cp-go").forEach((b, i) => { if (ids[i]) b.dataset.dnId = ids[i]; });
  };
}

// "EtapX Schematic" tab: the table of all the links
function dnRenderTable() {
  const cap = (x) => x.charAt(0).toUpperCase() + x.slice(1);
  const out = document.getElementById("qet-output");
  if (!out) return;
  if (!DN.links.length) { out.innerHTML = `<p class="hint">${esc(dnText("nolinks"))}</p>`; return; }
  const place = (id) => {
    const pl = DN.places[id] || {};
    return `<button type="button" class="dn-place" data-go="${esc(id)}" title="${esc(pl.folio || "")}">${esc(pl.position || pl.folio || "?")}</button>`;
  };
  const rows = DN.links.map((l) => {
    const st = l.status === "linked" ? (l.mismatches.length ? `<span class="ix-chip dn-st-diff" title="${esc(l.mismatches.map((m) => `${m.key}: ${m.distribution} ≠ ${m.schematic}`).join("\n"))}">${esc(dnText("diff"))}</span>`
      : `<span class="ix-chip ok">${esc(dnText("linked"))}</span>`)
      : `<span class="ix-chip dn-st-miss">${esc(dnText(l.status === "missing_in_schematic" ? "shortS" : "shortD"))}</span>`;
    return `<tr><td><strong>${esc(l.designation)}</strong></td><td>${l.distribution.map(place).join(" ") || "—"}</td>` +
      `<td>${l.schematic.map(place).join(" ") || "—"}</td><td>${st}</td></tr>`;
  }).join("");
  out.innerHTML = `<p class="hint dn-hint">${esc(dnText("hint"))}</p><table class="bom-table dn-table"><thead><tr><th>${esc(dnText("ref"))}</th>` +
    `<th>${esc(cap(dnText("single")))}</th><th>${esc(cap(dnText("multi")))}</th><th>${esc(dnText("st"))}</th></tr></thead><tbody>${rows}</tbody></table>`;
  out.querySelectorAll("[data-go]").forEach((b) => { b.onclick = () => dnGo(b.dataset.go); });
}
(function addDnTile() {
  const tiles = document.querySelector("#panel-qet .qp-tiles");
  if (!tiles || tiles.querySelector('[data-dn="1"]')) return;
  const b = document.createElement("button");
  b.type = "button";
  b.className = "qp-tile";
  b.dataset.dn = "1";
  b.innerHTML = `<svg class="qp-ico" viewBox="0 0 24 24"><path d="M4 7h11M11 3l4 4-4 4M20 17H9M13 13l-4 4 4 4"/><path d="M4 17h2M18 7h2"/></svg><span></span>`;
  const label = () => { b.querySelector("span").textContent = dnText("tile"); };
  label();
  if (typeof onLanguageChange === "function") onLanguageChange(label);
  b.onclick = async () => {
    tiles.querySelectorAll(".qp-tile").forEach((x) => x.classList.toggle("on", x === b));
    await dnLoad();
    dnRenderTable();
  };
  tiles.appendChild(b);
})();

(function injectDnStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas .dn-badge { cursor: pointer; }
#canvas .dn-badge rect { fill: var(--accent-soft, #dbe7fe); stroke: var(--accent, #2563eb); stroke-width: .8; vector-effect: non-scaling-stroke; }
#canvas .dn-badge text { font: 700 8px/1 system-ui, sans-serif; fill: var(--accent, #2563eb); pointer-events: none; }
#canvas .dn-badge.diff rect { fill: var(--warn-bg, #fff4d6); stroke: var(--warn, #b7791f); }
#canvas .dn-badge.diff text { fill: var(--warn, #b7791f); }
#canvas .dn-badge.missing rect { fill: var(--field, #fff); stroke: var(--warn, #b7791f); stroke-dasharray: 2 1.5; }
#canvas .dn-badge.missing text { fill: var(--warn, #b7791f); }
#canvas .dn-badge:hover rect { stroke-width: 1.6; }
#canvas .dn-flash { fill: none; stroke: var(--accent, #2563eb); stroke-width: 3; vector-effect: non-scaling-stroke; pointer-events: none;
  animation: dn-pulse .8s ease-out 2; }
@keyframes dn-pulse { from { stroke-opacity: 1; } to { stroke-opacity: 0; } }
#canvas-wrap { position: relative; }
#dn-back { position: absolute; left: 12px; bottom: 14px; z-index: 20; display: inline-flex; align-items: center; gap: 6px; height: 32px; padding: 0 12px;
  border: 1px solid var(--accent, #2563eb); border-radius: 16px; background: var(--panel, #fff); color: var(--accent, #2563eb);
  font: 600 12px/1 system-ui, sans-serif; cursor: pointer; box-shadow: 0 2px 10px rgba(0,0,0,.12); max-width: 60%; }
#dn-back:hover { background: var(--accent-soft, #dbe7fe); }
#dn-back .dn-back-where { font-weight: 500; color: var(--ink-soft, #5b6675); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dn-menu { position: fixed; z-index: 1200; min-width: 220px; padding: 6px; background: var(--panel, #fff); border: 1px solid var(--line, #d8dee6);
  border-radius: 10px; box-shadow: 0 8px 28px rgba(0,0,0,.18); font-size: 12px; }
.dn-menu-h { padding: 4px 6px 6px; color: var(--ink-soft, #5b6675); font-weight: 600; }
.dn-menu button { display: flex; align-items: center; gap: 8px; width: 100%; height: 32px; padding: 0 8px; border: 0; border-radius: 6px;
  background: none; color: var(--ink, #1c2530); font: inherit; cursor: pointer; text-align: left; }
.dn-menu button:hover { background: var(--hover, #eef1f5); }
.dn-menu button span:first-of-type { flex: 1; }
.dn-menu .qp-ico { width: 14px; height: 14px; color: var(--accent, #2563eb); }
.dn-table td { vertical-align: middle; }
.dn-place { margin: 1px 2px 1px 0; padding: 2px 8px; border: 1px solid var(--line, #d8dee6); border-radius: 10px; background: var(--field, #fff);
  color: var(--accent, #2563eb); font: 600 11px/1.4 inherit; font-family: inherit; cursor: pointer; }
.dn-place:hover { border-color: var(--accent, #2563eb); background: var(--accent-soft, #dbe7fe); }
.ix-chip.dn-st-diff, .dn-table .dn-st-diff { background: var(--warn-bg, #fff4d6); color: var(--warn, #b7791f); }
.ix-chip.dn-st-miss, .dn-table .dn-st-miss { background: var(--error-bg, #fbe4e2); color: var(--danger-ink, #d1242f); white-space: normal; height: auto; }
.dn-hint { margin: 0 0 8px; }
`;
  document.head.appendChild(st);
})();


// ---- synoptic folios: architecture (+), function (=), distribution (single-line cascade) ----
// generate_synoptic draws a block diagram derived from the schematic on its own folio
// (texts and shapes only). Here: explorer entries to create / redraw one, a
// "Synoptique" tag, and clickable blocks (-> the folios holding that block's elements).
const SYN_TEXT = {
  fr: { moved: "Bloc {key} déplacé.", reset: "Réorganiser les blocs", resetTip: "Remettre les blocs sur une rangée (positions par défaut)", add: "+ Synoptique…", tag: "Synoptique", arch: "Synoptique d'architecture (localisations +)", func: "Synoptique fonctionnel (fonctions =)",
    dist: "Synoptique de distribution (unifilaire, TGBT → TD)…", regen: "Régénérer le synoptique", regenTip: "Redessiner depuis le schéma actuel",
    done: "Synoptique généré : {blocks} bloc(s), {links} liaison(s).", redone: "Synoptique mis à jour : {blocks} bloc(s), {links} liaison(s).",
    blockTip: "{key} : glisser pour déplacer, cliquer pour voir ses folios", where: "{key} — folios :", count: "{n} élément(s)", none: "Plus aucun élément « {key} » sur le schéma.",
    prompt: "Génère le synoptique de distribution : TGBT alimenté par un transformateur 630 kVA 20 kV/400 V, disjoncteur général Q0 1000 A ; départs : Q1 250 A vers le tableau divisionnaire TD1 (éclairage 16 A, prises 20 A, moteur 7,5 kW) ; Q2 40 A moteur 15 kW ; Q3 63 A vers TD2 (chauffage 32 A, éclairage 10 A)." },
  en: { moved: "Block {key} moved.", reset: "Rearrange the blocks", resetTip: "Put the blocks back on one row (default positions)", add: "+ Synoptic…", tag: "Synoptic", arch: "Architecture synoptic (locations +)", func: "Functional synoptic (functions =)",
    dist: "Distribution synoptic (single-line, main board → sub-boards)…", regen: "Redraw the synoptic", regenTip: "Redraw from the current schematic",
    done: "Synoptic generated: {blocks} block(s), {links} link(s).", redone: "Synoptic updated: {blocks} block(s), {links} link(s).",
    blockTip: "{key}: drag to move, click to show its folios", where: "{key} — folios:", count: "{n} element(s)", none: "No \"{key}\" element left on the schematic.",
    prompt: "Generate the distribution synoptic: main board fed by a 630 kVA 20 kV/400 V transformer, main breaker Q0 1000 A; feeders: Q1 250 A to sub-board TD1 (lighting 16 A, sockets 20 A, 7.5 kW motor); Q2 40 A 15 kW motor; Q3 63 A to TD2 (heating 32 A, lighting 10 A)." },
  de: { moved: "Block {key} verschoben.", reset: "Blöcke neu anordnen", resetTip: "Blöcke wieder in eine Reihe setzen (Standardpositionen)", add: "+ Übersicht…", tag: "Übersicht", arch: "Architekturübersicht (Orte +)", func: "Funktionsübersicht (Funktionen =)",
    dist: "Verteilungsübersicht (einpolig, Hauptverteilung → Unterverteilungen)…", regen: "Übersicht neu zeichnen", regenTip: "Aus dem aktuellen Schaltplan neu zeichnen",
    done: "Übersicht erzeugt: {blocks} Block/Blöcke, {links} Verbindung(en).", redone: "Übersicht aktualisiert: {blocks} Block/Blöcke, {links} Verbindung(en).",
    blockTip: "{key}: ziehen zum Verschieben, klicken für die Blätter", where: "{key} — Blätter:", count: "{n} Element(e)", none: "Kein Element „{key}“ mehr im Schaltplan.",
    prompt: "Erzeuge die Verteilungsübersicht: Hauptverteilung über Transformator 630 kVA 20 kV/400 V, Hauptschalter Q0 1000 A; Abgänge: Q1 250 A zur Unterverteilung TD1 (Beleuchtung 16 A, Steckdosen 20 A, Motor 7,5 kW); Q2 40 A Motor 15 kW; Q3 63 A zu TD2 (Heizung 32 A, Beleuchtung 10 A)." },
  es: { moved: "Bloque {key} movido.", reset: "Reorganizar los bloques", resetTip: "Volver a poner los bloques en una fila (posiciones por defecto)", add: "+ Sinóptico…", tag: "Sinóptico", arch: "Sinóptico de arquitectura (ubicaciones +)", func: "Sinóptico funcional (funciones =)",
    dist: "Sinóptico de distribución (unifilar, cuadro general → subcuadros)…", regen: "Regenerar el sinóptico", regenTip: "Redibujar desde el esquema actual",
    done: "Sinóptico generado: {blocks} bloque(s), {links} enlace(s).", redone: "Sinóptico actualizado: {blocks} bloque(s), {links} enlace(s).",
    blockTip: "{key}: arrastrar para mover, clic para ver sus folios", where: "{key} — folios:", count: "{n} elemento(s)", none: "Ya no hay elementos «{key}» en el esquema.",
    prompt: "Genera el sinóptico de distribución: cuadro general alimentado por un transformador 630 kVA 20 kV/400 V, interruptor general Q0 1000 A; salidas: Q1 250 A al subcuadro TD1 (alumbrado 16 A, tomas 20 A, motor 7,5 kW); Q2 40 A motor 15 kW; Q3 63 A a TD2 (calefacción 32 A, alumbrado 10 A)." },
  it: { moved: "Blocco {key} spostato.", reset: "Riorganizza i blocchi", resetTip: "Rimetti i blocchi su una riga (posizioni predefinite)", add: "+ Sinottico…", tag: "Sinottico", arch: "Sinottico di architettura (ubicazioni +)", func: "Sinottico funzionale (funzioni =)",
    dist: "Sinottico di distribuzione (unifilare, quadro generale → sottoquadri)…", regen: "Rigenera il sinottico", regenTip: "Ridisegna dallo schema attuale",
    done: "Sinottico generato: {blocks} blocco/i, {links} collegamento/i.", redone: "Sinottico aggiornato: {blocks} blocco/i, {links} collegamento/i.",
    blockTip: "{key}: trascina per spostare, clic per vedere i fogli", where: "{key} — fogli:", count: "{n} elemento/i", none: "Nessun elemento «{key}» rimasto nello schema.",
    prompt: "Genera il sinottico di distribuzione: quadro generale alimentato da un trasformatore 630 kVA 20 kV/400 V, interruttore generale Q0 1000 A; partenze: Q1 250 A verso il sottoquadro TD1 (illuminazione 16 A, prese 20 A, motore 7,5 kW); Q2 40 A motore 15 kW; Q3 63 A verso TD2 (riscaldamento 32 A, illuminazione 10 A)." },
};
function synText(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  let s = (SYN_TEXT[lang] || SYN_TEXT.en)[k] || SYN_TEXT.fr[k];
  if (params) s = s.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return s;
}
function isSynopticFolio(d) { return d && d.kind === "synoptic"; }

async function generateSynoptic(kind, diagramId, resetLayout) {
  const r = await callTool("generate_synoptic", diagramId ? { diagram_id: diagramId, ...(resetLayout ? { reset_layout: true } : {}) } : { kind });
  const ok = await handleToolResult(r, r.ok && r.data
    ? synText(diagramId ? "redone" : "done", { blocks: r.data.blocks.length, links: r.data.links.length }) : "");
  if (ok && r.data) state.diagramId = r.data.diagram_id;
  await afterFolioChange();
}

function openDistributionSynopticPrompt() {
  switchPanel("assistant");
  const input = document.getElementById("ai-input");
  if (input) { input.value = synText("prompt"); input.focus(); input.select(); }
}

function synMenu(anchor, items) {
  dnCloseMenu();
  const m = document.createElement("div");
  m.id = "dn-menu";
  m.className = "dn-menu";
  m.innerHTML = (items.title ? `<div class="dn-menu-h">${esc(items.title)}</div>` : "") + items.rows.map((it, i) =>
    `<button type="button" data-i="${i}">${qpIcon(it.icon || "arrow")}<span>${esc(it.label)}</span>${it.chip ? `<span class="ix-chip">${esc(it.chip)}</span>` : ""}</button>`).join("");
  document.body.appendChild(m);
  const r = anchor.getBoundingClientRect ? anchor.getBoundingClientRect() : { left: anchor.clientX, bottom: anchor.clientY };
  m.style.left = Math.max(8, Math.min(r.left, window.innerWidth - m.offsetWidth - 8)) + "px";
  m.style.top = Math.min(r.bottom + 4, window.innerHeight - m.offsetHeight - 8) + "px";
  m.querySelectorAll("button").forEach((b) => { b.onclick = () => { dnCloseMenu(); items.rows[+b.dataset.i].run(); }; });
  setTimeout(() => document.addEventListener("pointerdown", dnMenuAway, true), 0);
}

// explorer: "+ Synoptique…" under the folios, a tag and "Régénérer" on synoptic folios
{
  const baseExplorerSyn = renderExplorer;
  renderExplorer = function () {
    baseExplorerSyn.apply(this, arguments);
    const wrap = document.getElementById("folio-tabs");
    if (!wrap || !state.projectId) return;
    const folios = explorer.folios[state.projectId] || [];
    let inCurrent = false, addRow = null;
    for (const el of [...wrap.children]) {
      if (el.classList.contains("ex-project")) { inCurrent = el.classList.contains("current"); continue; }
      if (!inCurrent) continue;
      if (el.classList.contains("ex-add") && el.classList.contains("ex-folio")) { addRow = el; continue; }
      const nm = el.querySelector && el.querySelector(".ex-name[data-folio-id]");
      if (!nm) continue;
      const d = folios.find((x) => x.id === nm.dataset.folioId);
      if (!isSynopticFolio(d)) continue;
      if (!el.querySelector(".ex-kind")) {
        const tag = document.createElement("span");
        tag.className = "ex-kind ex-kind-syn";
        tag.textContent = synText("tag");
        nm.after(tag);
      }
      const menu = el.querySelector(".ex-menu");
      if (menu && !menu.querySelector(".ex-menu-item.syn")) {
        menu.querySelectorAll(".ex-menu-item.ft").forEach((x) => x.remove());  // not a distribution / schematic folio
        const b = document.createElement("button");
        b.className = "ex-menu-item syn";
        b.title = synText("regenTip");
        b.innerHTML = `<span class="ex-menu-icon">↻</span>${esc(synText("regen"))}`;
        b.onclick = (e) => { e.stopPropagation(); menu.hidden = true; generateSynoptic(null, d.id); };
        menu.insertBefore(b, menu.children[1] || null);
        const rs = document.createElement("button");
        rs.className = "ex-menu-item syn-reset";
        rs.title = synText("resetTip");
        rs.innerHTML = `<span class="ex-menu-icon">⊞</span>${esc(synText("reset"))}`;
        rs.onclick = (e) => { e.stopPropagation(); menu.hidden = true; generateSynoptic(null, d.id, true); };
        b.after(rs);
      }
    }
    if (addRow && !wrap.querySelector(".ex-add-syn")) {
      const syn = document.createElement("div");
      syn.className = "ex-row ex-folio ex-add ex-add-syn";
      syn.style.setProperty("--ex-depth", addRow.style.getPropertyValue("--ex-depth") || 0);
      syn.textContent = synText("add");
      syn.onclick = () => synMenu(syn, { rows: [
        { icon: "folio", label: synText("arch"), run: () => generateSynoptic("architecture") },
        { icon: "folio", label: synText("func"), run: () => generateSynoptic("function") },
        { icon: "potentials", label: synText("dist"), run: openDistributionSynopticPrompt },
      ] });
      addRow.after(syn);
    }
  };
}

// canvas: clickable blocks on a synoptic folio
const SYN = { diagramId: null, blocks: [] };
{
  const baseRefreshSyn = refreshDiagram;
  refreshDiagram = async function () {
    const r = await baseRefreshSyn.apply(this, arguments);
    const d = (explorer.folios[state.projectId] || []).find((f) => f.id === state.diagramId);
    if (isSynopticFolio(d)) {
      const m = await callTool("get_synoptic", { diagram_id: d.id });
      SYN.diagramId = d.id;
      SYN.blocks = (m.ok && m.data && m.data.blocks) || [];
    } else { SYN.diagramId = null; SYN.blocks = []; }
    renderCanvas();
    return r;
  };
  const baseRenderSyn = renderCanvas;
  renderCanvas = function () {
    baseRenderSyn.apply(this, arguments);
    const svg = document.getElementById("canvas");
    if (!svg || SYN.diagramId !== state.diagramId || !SYN.blocks.length) return;
    const layer = svgEl(NS, "g", { class: "syn-hot" });
    for (const b of SYN.blocks) {
      const r = svgEl(NS, "rect", { x: b.x, y: b.y, width: b.w, height: b.h, rx: 2 });
      const ti = document.createElementNS(NS, "title");
      ti.textContent = synText("blockTip", { key: b.key || "—" });
      r.appendChild(ti);
      r.addEventListener("pointerdown", (e) => synBlockDown(b, r, e));
      r.addEventListener("click", (e) => e.stopPropagation());
      layer.appendChild(r);
    }
    svg.appendChild(layer);
  };
}

// a box: drag it to move it (snapped to 10, links re-routed), click to open its folios
function synBlockDown(b, rect, evt) {
  if (evt.button !== 0 || evt.altKey) return;  // middle button / Alt: the view pans
  evt.stopPropagation();
  evt.preventDefault();
  const p0 = svgPoint(evt);
  let moved = false, dx = 0, dy = 0;
  const svg = document.getElementById("canvas");
  const mv = (e) => {
    const p = svgPoint(e);
    dx = Math.round((p.x - p0.x) / 10) * 10;
    dy = Math.round((p.y - p0.y) / 10) * 10;
    if (!moved && Math.hypot(e.clientX - evt.clientX, e.clientY - evt.clientY) < 4) return;
    moved = true;
    rect.classList.add("dragging");
    rect.setAttribute("transform", `translate(${dx} ${dy})`);
    svg.style.cursor = "grabbing";
  };
  const up = async (e) => {
    window.removeEventListener("pointermove", mv);
    window.removeEventListener("pointerup", up);
    svg.style.cursor = "";
    if (!moved) { synOpenBlock(b, e); return; }
    if (!dx && !dy) { rect.removeAttribute("transform"); rect.classList.remove("dragging"); return; }
    const r = await callTool("move_synoptic_block", { diagram_id: SYN.diagramId, block: b.key, x: b.x + dx, y: b.y + dy });
    if (await handleToolResult(r, synText("moved", { key: b.key }))) await afterFolioChange();
    else renderCanvas();
  };
  window.addEventListener("pointermove", mv);
  window.addEventListener("pointerup", up);
}

async function synOpenBlock(b, evt) {
  const r = await callTool("get_synoptic", { diagram_id: SYN.diagramId, block: b.key });
  const t = (r.ok && r.data) || {};
  if (!t.folios || !t.folios.length) { setStatus(synText("none", { key: b.key }), "warn"); return; }
  const go = async (fid) => {
    DN.back.push(dnWhereNow());
    await openFolio(fid);
    // select that block's elements on the folio opened
    const ids = new Set(t.devices || []);
    state.selection = new Set(state.devices.filter((d) => ids.has(d.id)).map((d) => d.id));
    state.selectedDeviceId = state.selection.size === 1 ? [...state.selection][0] : null;
    renderCanvas();
    if (typeof renderDeviceList === "function") renderDeviceList();
    dnRenderBack();
  };
  if (t.folios.length === 1) { go(t.folios[0].id); return; }
  synMenu({ getBoundingClientRect: () => ({ left: evt.clientX, bottom: evt.clientY }) }, {
    title: synText("where", { key: t.label || b.key }),
    rows: t.folios.map((f) => ({ label: `${f.label}. ${f.title || ""}`, chip: synText("count", { n: f.count }), run: () => go(f.id) })),
  });
}

(function injectSynStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas .syn-hot rect { fill: transparent; stroke: transparent; cursor: grab; }
#canvas .syn-hot rect.dragging { fill: var(--accent-soft, #dbe7fe); fill-opacity: .5; stroke: var(--accent, #2563eb); stroke-width: 2;
  stroke-dasharray: 6 4; vector-effect: non-scaling-stroke; }
#canvas .syn-hot rect:hover { fill: var(--accent-soft, #dbe7fe); fill-opacity: .35; stroke: var(--accent, #2563eb); stroke-width: 2; vector-effect: non-scaling-stroke; }
.ex-kind.ex-kind-syn { color: var(--ok-ink, #1a7f37); background: color-mix(in srgb, #1a7f37 14%, transparent); }
.ex-add-syn { color: var(--accent, #2563eb); }
`;
  document.head.appendChild(st);
})();
if (typeof onLanguageChange === "function") onLanguageChange(() => renderExplorer());


// ---- placing a new symbol: it follows the mouse, a click places it --------------------
// Palette tile (or "+ Symbole") -> modal (designation) -> the symbol is attached to
// the cursor, drawn as a ghost on the grid; click = place it there; Space / R =
// rotate; Shift+click = place and keep placing (designation +1); Échap = cancel.
const PLACE_TEXT = {
  fr: { hint: "Cliquez sur le folio pour placer « {name} » · Espace : pivoter · Maj+clic : placer et continuer · Échap : annuler",
    done: "{name} placé en {cell}.", cancel: "Placement annulé.", nofolio: "Ouvrez d'abord un folio." },
  en: { hint: "Click on the folio to place '{name}' · Space: rotate · Shift+click: place and keep placing · Esc: cancel",
    done: "{name} placed at {cell}.", cancel: "Placement cancelled.", nofolio: "Open a folio first." },
  de: { hint: "Auf das Blatt klicken, um „{name}“ zu platzieren · Leertaste: drehen · Umschalt+Klick: platzieren und fortfahren · Esc: abbrechen",
    done: "{name} platziert in {cell}.", cancel: "Platzierung abgebrochen.", nofolio: "Öffnen Sie zuerst ein Blatt." },
  es: { hint: "Haga clic en el folio para colocar «{name}» · Espacio: girar · Mayús+clic: colocar y seguir · Esc: cancelar",
    done: "{name} colocado en {cell}.", cancel: "Colocación cancelada.", nofolio: "Abra primero un folio." },
  it: { hint: "Fai clic sul foglio per posizionare «{name}» · Spazio: ruota · Maiusc+clic: posiziona e continua · Esc: annulla",
    done: "{name} posizionato in {cell}.", cancel: "Posizionamento annullato.", nofolio: "Apri prima un foglio." },
};
function placeText(k, params) {
  const lang = (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr";
  let s = (PLACE_TEXT[lang] || PLACE_TEXT.en)[k] || PLACE_TEXT.fr[k];
  if (params) s = s.replace(/\{(\w+)\}/g, (m, x) => (params[x] == null ? m : String(params[x])));
  return s;
}

const PLACE = { active: null, x: null, y: null };

// spec: {qetType, nTerminals?, label, name, prims, terminals: [{x, y, orientation}], bbox?}
function startPlacement(spec) {
  if (!state.projectId || !state.diagramId) { setStatus(placeText("nofolio"), "warn"); return; }
  cancelPlacement(true);
  PLACE.active = { orientation: 0, ...spec };
  PLACE.x = PLACE.y = null;
  if (state.mode !== "select" && typeof setMode === "function") setMode("select");
  const svg = document.getElementById("canvas");
  svg.classList.add("placing");
  svg.addEventListener("pointermove", placeMove);
  svg.addEventListener("pointerdown", placeDown, true);   // before the selection / drag handlers
  svg.addEventListener("pointerleave", placeLeave);
  window.addEventListener("keydown", placeKey, true);
  setStatus(placeText("hint", { name: spec.label || spec.name || "" }), "");
}

function cancelPlacement(silent) {
  if (!PLACE.active) return;
  PLACE.active = null;
  const svg = document.getElementById("canvas");
  svg.classList.remove("placing");
  svg.removeEventListener("pointermove", placeMove);
  svg.removeEventListener("pointerdown", placeDown, true);
  svg.removeEventListener("pointerleave", placeLeave);
  window.removeEventListener("keydown", placeKey, true);
  const g = document.getElementById("place-ghost");
  if (g) g.remove();
  if (!silent) setStatus(placeText("cancel"), "");
}

function placePoint(evt) {
  const p = svgPoint(evt);
  return { x: snap(p.x), y: snap(p.y) };
}
function placeMove(evt) {
  const p = placePoint(evt);
  PLACE.x = p.x; PLACE.y = p.y;
  drawPlaceGhost();
}
function placeLeave() { PLACE.x = PLACE.y = null; drawPlaceGhost(); }

function drawPlaceGhost() {
  const svg = document.getElementById("canvas");
  let g = document.getElementById("place-ghost");
  if (!PLACE.active || PLACE.x == null) { if (g) g.remove(); return; }
  if (!g) {
    g = svgEl(NS, "g", { id: "place-ghost", class: "place-ghost" });
    const body = svgEl(NS, "g", { class: "place-ghost-body" });
    const a = PLACE.active;
    if (a.prims && a.prims.length) drawPrimitives(body, a.prims);
    else body.appendChild(svgEl(NS, "rect", { x: -15, y: -15, width: 30, height: 30, class: "place-ghost-box" }));
    for (const tm of a.terminals || []) body.appendChild(svgEl(NS, "circle", { cx: tm.x, cy: tm.y, r: 2.2, class: "place-ghost-term" }));
    g.appendChild(body);
    g.appendChild(svgEl(NS, "path", { d: "M-6 0H6M0 -6V6", class: "place-ghost-cross" }));
  }
  g.setAttribute("transform", `translate(${PLACE.x} ${PLACE.y})`);
  g.firstChild.setAttribute("transform", `rotate(${(PLACE.active.orientation % 4) * 90})`);
  svg.appendChild(g);  // always on top (after a canvas render too)
}
{
  const baseRenderPlace = renderCanvas;
  renderCanvas = function () {
    baseRenderPlace.apply(this, arguments);
    if (PLACE.active) { const g = document.getElementById("place-ghost"); if (g) g.remove(); drawPlaceGhost(); }
  };
}

function placeKey(evt) {
  if (!PLACE.active) return;
  if (evt.key === "Escape") { evt.preventDefault(); evt.stopPropagation(); cancelPlacement(); return; }
  if (evt.key === " " || evt.key === "r" || evt.key === "R") {
    evt.preventDefault(); evt.stopPropagation();
    PLACE.active.orientation = (PLACE.active.orientation + 1) % 4;
    const g = document.getElementById("place-ghost");
    if (g) g.remove();
    drawPlaceGhost();
  }
}

function nextLabel(label) {
  const m = /^(.*?)(\d+)(\D*)$/.exec(label || "");
  return m ? m[1] + String(+m[2] + 1).padStart(m[2].length, "0") + m[3] : "";
}

async function placeDown(evt) {
  if (!PLACE.active || evt.button !== 0 || evt.altKey) return;  // middle / Alt: the view still pans
  evt.preventDefault();
  evt.stopImmediatePropagation();
  const a = PLACE.active;
  const { x, y } = placePoint(evt);
  const keep = evt.shiftKey;
  const r = await callTool("create_device", {
    diagram_id: state.diagramId, qet_type: a.qetType, x, y, orientation: a.orientation,
    ...(a.nTerminals ? { n_terminals: a.nTerminals } : {}), ...(a.label ? { label: a.label } : {}),
  });
  const cell = typeof cellAt === "function" ? cellAt(x, y) : `${x}, ${y}`;
  const name = a.label || a.name || "";
  if (!keep) cancelPlacement(true);
  const ok = await handleToolResult(r, placeText("done", { name, cell }));
  if (ok) {
    await refreshDiagram();
    if (r.data && r.data.id && !keep) selectDevice(r.data.id);
  }
  if (keep && PLACE.active) {
    PLACE.active.label = nextLabel(PLACE.active.label);
    setStatus(placeText("hint", { name: PLACE.active.label || PLACE.active.name || "" }), "");
  }
}

// project symbols (palette "Symboles du projet" / symbol editor "Enregistrer et placer")
function partsToPrims(parts) {
  const n = (v) => parseFloat(v) || 0;
  const out = [], terms = [];
  for (const p of parts || []) {
    const a = p.attrs || {};
    if (p.tag === "line") out.push({ t: "line", x1: n(a.x1), y1: n(a.y1), x2: n(a.x2), y2: n(a.y2) });
    else if (p.tag === "rect") out.push({ t: "rect", x: n(a.x), y: n(a.y), w: n(a.width), h: n(a.height) });
    else if (p.tag === "ellipse") out.push({ t: "ellipse", x: n(a.x), y: n(a.y), w: n(a.width), h: n(a.height) });
    else if (p.tag === "circle") out.push({ t: "ellipse", x: n(a.x), y: n(a.y), w: n(a.diameter), h: n(a.diameter) });
    else if (p.tag === "arc") out.push({ t: "arc", x: n(a.x), y: n(a.y), w: n(a.width), h: n(a.height), start: n(a.start), angle: n(a.angle) });
    else if (p.tag === "polygon") {
      const pts = [];
      for (let i = 1; a["x" + i] != null; i++) pts.push([n(a["x" + i]), n(a["y" + i])]);
      out.push({ t: "polygon", pts, closed: a.closed !== "false" });
    } else if (p.tag === "terminal") terms.push({ x: n(a.x), y: n(a.y) });
  }
  return { prims: out, terminals: terms };
}
(function injectPlaceStyles() {
  const st = document.createElement("style");
  st.textContent = `
#canvas.placing, #canvas.placing * { cursor: crosshair !important; }
#canvas .place-ghost { pointer-events: none; }
#canvas .place-ghost-body * { fill: none; stroke: var(--accent, #2563eb); stroke-width: 1.2; vector-effect: non-scaling-stroke; opacity: .85; }
#canvas .place-ghost-body text { fill: var(--accent, #2563eb); stroke: none; }
#canvas .place-ghost-body .place-ghost-term { fill: var(--danger-ink, #d1242f); stroke: none; }
#canvas .place-ghost-box { stroke-dasharray: 3 2; }
#canvas .place-ghost-cross { stroke: var(--accent, #2563eb); stroke-width: .8; vector-effect: non-scaling-stroke; opacity: .6; }
`;
  document.head.appendChild(st);
})();
