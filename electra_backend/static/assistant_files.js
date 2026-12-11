"use strict";
/* Electra — Agent 6: files joined to an assistant message (📎).
 *
 * 📎 button, drag & drop onto the assistant panel, or paste an image
 * (screenshot) in the message box. Files wait as chips above the box and
 * are uploaded when the message is sent (POST /assistant/sessions/{sid}/
 * attachments), then referenced by id in the message. Accepted: images,
 * PDF, text/CSV, Excel .xlsx, Word .docx, Electra .qet project (the
 * assistant can open it as a new project). Hooks used by assistant.js:
 * aiHasPendingFiles(), aiUploadPendingFiles(sid), aiAttachmentChips(list).
 */

(function assistantFiles() {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  if (typeof I18N !== "undefined") {
    Object.assign(I18N.fr, {
      "aif.tip": "Joindre des fichiers : image, PDF, CSV, Excel, Word, projet .qet, export SEE Electrical .s2z / 3D Panel .s3z (ou glisser-déposer, ou coller une capture)",
      "aif.remove": "Retirer", "aif.drop": "Déposez les fichiers ici",
      "aif.tooBig": "« {name} » dépasse {max} Mo", "aif.tooMany": "{max} fichiers au maximum par message",
      "aif.badType": "« {name} » : type non pris en charge", "aif.upload": "Envoi de « {name} » impossible : {msg}",
    });
    Object.assign(I18N.en, {
      "aif.tip": "Attach files: image, PDF, CSV, Excel, Word, .qet project, SEE Electrical .s2z / 3D Panel .s3z export (or drag & drop, or paste a screenshot)",
      "aif.remove": "Remove", "aif.drop": "Drop the files here",
      "aif.tooBig": "“{name}” is larger than {max} MB", "aif.tooMany": "{max} files at most per message",
      "aif.badType": "“{name}”: unsupported type", "aif.upload": "Could not send “{name}”: {msg}",
    });
  }

  const MAX_MB = 10, MAX_S2Z_MB = 100, MAX_FILES = 5;  // attachments.MAX_FILE_BYTES / MAX_S2Z_BYTES
  const ACCEPT = ".png,.jpg,.jpeg,.gif,.webp,.pdf,.txt,.csv,.tsv,.md,.json,.xml,.log,.xlsx,.docx,.qet,.elmt,.s2z,.s3z";
  const OK_EXT = new Set(ACCEPT.split(",").map((e) => e.slice(1)));
  const ICON = { image: "🖼", pdf: "📄", text: "📝", xlsx: "📊", docx: "📃", qet: "⚡", s2z: "⚡", s3z: "🧊" };
  const pending = [];

  const css = document.createElement("style");
  css.textContent = `
    #panel-assistant #ai-attach { border: 1px solid var(--line); background: var(--panel); color: var(--ink); border-radius: 6px; padding: 0 10px; cursor: pointer; font-size: 15px; }
    .aif-pending { display: flex; flex-wrap: wrap; gap: 4px; padding: 0 10px 4px; }
    .aif-chip { display: inline-flex; align-items: center; gap: 4px; max-width: 100%; font-size: 11px; padding: 2px 6px; border-radius: 10px;
                border: 1px solid var(--line); background: var(--chip-bg, var(--bg)); color: var(--ink); }
    .aif-chip span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 220px; }
    #panel-assistant .aif-chip button { border: none; background: none; color: var(--ink-soft); cursor: pointer; padding: 0 2px; font-size: 12px; }
    .ai-msg.user .aif-list { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px; }
    .ai-msg.user .aif-chip { background: rgba(255,255,255,.18); border-color: rgba(255,255,255,.45); color: #fff; text-decoration: none; }
    .ai-msg.user img.aif-thumb { display: block; max-width: 180px; max-height: 120px; margin-top: 6px; border-radius: 4px; background: #fff; }
    #panel-assistant.aif-over { outline: 2px dashed var(--accent); outline-offset: -6px; }
    .aif-err { font-size: 11px; color: var(--error); padding: 0 10px 4px; }
  `;
  document.head.appendChild(css);

  const form = document.getElementById("ai-form");
  const input = document.getElementById("ai-input");
  const panel = document.getElementById("panel-assistant");
  if (!form || !input || !panel) return;

  const btn = document.createElement("button");
  btn.type = "button";
  btn.id = "ai-attach";
  btn.textContent = "📎";
  const picker = document.createElement("input");
  picker.type = "file";
  picker.multiple = true;
  picker.accept = ACCEPT;
  picker.hidden = true;
  const mic = document.getElementById("ai-mic");
  form.insertBefore(btn, mic || document.getElementById("ai-send"));
  form.appendChild(picker);
  const list = document.createElement("div");
  list.className = "aif-pending";
  const err = document.createElement("div");
  err.className = "aif-err";
  form.before(list);
  form.before(err);

  function label() { btn.title = tr("aif.tip"); btn.setAttribute("aria-label", tr("aif.tip")); render(); }

  function kindOf(name, type) {
    const ext = (name.split(".").pop() || "").toLowerCase();
    if ((type || "").startsWith("image/") || ["png", "jpg", "jpeg", "gif", "webp"].includes(ext)) return "image";
    if (ext === "pdf") return "pdf";
    if (ext === "xlsx") return "xlsx";
    if (ext === "docx") return "docx";
    if (ext === "qet") return "qet";
    if (ext === "s2z" || ext === "s3z") return ext;
    return "text";
  }

  function add(files) {
    err.textContent = "";
    for (const f of files) {
      const ext = (f.name.split(".").pop() || "").toLowerCase();
      if (pending.length >= MAX_FILES) { err.textContent = tr("aif.tooMany", { max: MAX_FILES }); break; }
      if (!OK_EXT.has(ext) && !(f.type || "").startsWith("image/")) { err.textContent = tr("aif.badType", { name: f.name }); continue; }
      const max = ext === "s2z" || ext === "s3z" ? MAX_S2Z_MB : MAX_MB;
      if (f.size > max * 1024 * 1024) { err.textContent = tr("aif.tooBig", { name: f.name, max }); continue; }
      pending.push(f);
    }
    render();
    input.focus();
  }

  function render() {
    list.innerHTML = "";
    pending.forEach((f, i) => {
      const chip = document.createElement("span");
      chip.className = "aif-chip";
      const name = document.createElement("span");
      name.textContent = `${ICON[kindOf(f.name, f.type)] || "📎"} ${f.name}`;
      name.title = `${f.name} — ${Math.max(1, Math.round(f.size / 1024))} Ko`;
      const x = document.createElement("button");
      x.type = "button";
      x.textContent = "✕";
      x.title = tr("aif.remove");
      x.addEventListener("click", () => { pending.splice(i, 1); render(); });
      chip.append(name, x);
      list.appendChild(chip);
    });
  }

  // ---- hooks for assistant.js
  window.aiHasPendingFiles = () => pending.length > 0;
  window.aiUploadPendingFiles = async (sid) => {
    const out = [];
    while (pending.length) {
      const f = pending[0];
      const res = await fetch(`/assistant/sessions/${sid}/attachments`, {
        method: "POST",
        headers: { "Content-Type": f.type || "application/octet-stream", "X-File-Name": encodeURIComponent(f.name) },
        body: f,
      });
      const r = await res.json().catch(() => ({ ok: false, errors: [{ message: String(res.status) }] }));
      if (!r.ok) {
        render();
        throw new Error(tr("aif.upload", { name: f.name, msg: ((r.errors || [{}])[0]).message || res.status }));
      }
      out.push(r.attachment);
      pending.shift();
    }
    render();
    return out;
  };
  window.aiAttachmentChips = (atts) => {
    const wrap = document.createElement("div");
    wrap.className = "aif-list";
    for (const a of atts) {
      const link = document.createElement("a");
      link.className = "aif-chip";
      link.href = `/assistant/attachments/${a.id}`;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = `${ICON[a.kind] || "📎"} ${a.name}`;
      wrap.appendChild(link);
    }
    const img = atts.find((a) => a.kind === "image");
    if (img) {
      const th = document.createElement("img");
      th.className = "aif-thumb";
      th.src = `/assistant/attachments/${img.id}`;
      th.alt = img.name;
      const box = document.createElement("div");
      box.append(wrap, th);
      return box;
    }
    return wrap;
  };

  // ---- inputs: button, drag & drop, paste
  btn.addEventListener("click", () => picker.click());
  picker.addEventListener("change", () => { add(Array.from(picker.files || [])); picker.value = ""; });
  panel.addEventListener("dragover", (e) => { if (e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files")) { e.preventDefault(); panel.classList.add("aif-over"); } });
  panel.addEventListener("dragleave", (e) => { if (e.target === panel) panel.classList.remove("aif-over"); });
  panel.addEventListener("drop", (e) => {
    if (!e.dataTransfer || !e.dataTransfer.files || !e.dataTransfer.files.length) return;
    e.preventDefault();
    panel.classList.remove("aif-over");
    add(Array.from(e.dataTransfer.files));
  });
  input.addEventListener("paste", (e) => {
    const files = Array.from((e.clipboardData && e.clipboardData.files) || []);
    if (files.length) {
      e.preventDefault();
      add(files.map((f, i) => (f.name && f.name !== "image.png" ? f
        : new File([f], `capture-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}${i ? "-" + i : ""}.png`, { type: f.type }))));
    }
  });

  if (typeof onLanguageChange === "function") onLanguageChange(label);
  label();
})();
