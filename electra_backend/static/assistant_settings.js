"use strict";
/* Electra — Agent 6: assistant settings (engine, model, Anthropic API key).
 *
 * Adds a "Réglages" button to the Assistant IA panel header and an inline
 * form. The key goes one way only: browser -> POST /assistant/settings ->
 * stored on this computer by the backend (Windows DPAPI). The API never
 * sends it back -- the form only shows whether a key is configured and
 * where it comes from. The password field is cleared after every save.
 * Uses globals from app.js / assistant.js: getJSON, ai, aiRestoreBadge, t.
 */

(function assistantSettings() {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);

  if (typeof I18N !== "undefined") {
    Object.assign(I18N.fr, {
      "ais.button": "Réglages", "ais.button.tip": "Moteur de l'assistant : Claude, LiteLLM, Whisper",
      "ais.title": "Réglages de l'assistant",
      "ais.engine": "Moteur", "ais.engine.auto": "Automatique (Claude si une clé est configurée)",
      "ais.engine.claude": "Claude (API Anthropic)", "ais.engine.offline": "Hors-ligne (règles, sans LLM)",
      "ais.key": "Clé API Anthropic", "ais.key.ph.set": "•••••••• configurée — saisir pour remplacer",
      "ais.key.ph.none": "sk-ant-…", "ais.key.get": "Obtenir une clé (Claude Console)",
      "ais.model": "Modèle", "ais.save": "Enregistrer", "ais.test": "Tester la clé", "ais.clear": "Supprimer la clé",
      "ais.close": "Fermer",
      "ais.src.settings": "Clé configurée ici", "ais.src.env": "Clé lue dans la variable ANTHROPIC_API_KEY",
      "ais.src.none": "Aucune clé Anthropic configurée",
      "ais.unreadable": "Une clé enregistrée ne peut pas être déchiffrée sur cette session Windows : saisissez-la à nouveau.",
      "ais.prot.dpapi": "La clé est chiffrée pour votre compte Windows (DPAPI) dans {file}. Elle n'est jamais renvoyée au navigateur ni écrite dans les projets.",
      "ais.prot.file": "La clé est enregistrée dans {file}, lisible par votre seul compte. Elle n'est jamais renvoyée au navigateur ni écrite dans les projets.",
      "ais.saved": "Réglages enregistrés.", "ais.testing": "Test en cours…",
      "ais.test.ok": "✔ {msg}", "ais.test.ko": "✖ {msg}", "ais.error": "Erreur : {msg}",
      "ais.confirmClear": "Supprimer la clé API enregistrée sur ce poste ?",
      "ais.show": "Afficher", "ais.hide": "Masquer", "ais.show.tip": "Afficher / masquer la clé saisie (reste sur cet écran)",
      "ais.chk.len": "{n} caractères", "ais.chk.prefix.ok": "commence par sk-ant- ✔",
      "ais.chk.prefix.ko": "ne commence pas par « sk-ant- » : ce n'est pas une clé API Anthropic",
      "ais.chk.admin": "clé d'administration (sk-ant-admin…) : elle ne permet pas d'appeler l'API Messages",
      "ais.chk.space": "contient des espaces ou retours à la ligne au milieu",
      "ais.chk.nonascii": "contient des caractères non standard (tiret long, espace insécable, guillemet typographique…) : recopiez-la depuis la Console, pas depuis un e-mail ou un document Word",
      "ais.chk.short": "semble tronquée (une clé fait habituellement environ 100 caractères)",
      "ais.engine.litellm": "LiteLLM (passerelle, jeton sk-…)",
      "ais.sec.claude": "Claude — API Anthropic directe",
      "ais.sec.litellm": "LiteLLM — passerelle compatible OpenAI",
      "ais.sec.whisper": "Whisper — dictée vocale",
      "ais.lt.url": "URL du proxy LiteLLM", "ais.lt.url.ph": "https://litellm.mon-entreprise.com",
      "ais.lt.token": "Jeton LiteLLM (clé virtuelle)", "ais.lt.model": "Modèle (nom déclaré dans LiteLLM)",
      "ais.lt.model.ph": "ex. claude-sonnet, gpt-4o…",
      "ais.wh.url": "URL du serveur Whisper", "ais.wh.url.ph": "http://serveur:8000",
      "ais.wh.api": "Type d'API", "ais.wh.api.openai": "Compatible OpenAI (/v1/audio/transcriptions)",
      "ais.wh.api.whispercpp": "whisper.cpp (/inference)",
      "ais.wh.token": "Jeton Whisper (optionnel)", "ais.wh.model": "Modèle", "ais.wh.lang": "Langue", "ais.wh.lang.auto": "Auto (détection)",
      "ais.test.lt": "Tester LiteLLM", "ais.test.wh": "Tester Whisper", "ais.clear.token": "Supprimer le jeton",
      "ais.tok.ph.set": "•••••••• configuré — saisir pour remplacer", "ais.tok.ph.none": "sk-…",
      "ais.tok.src.settings": "✔ Jeton enregistré sur cet ordinateur (chiffré) — inutile de le ressaisir",
      "ais.tok.unreadable": "Un jeton enregistré ne peut pas être déchiffré sur cette session Windows : saisissez-le à nouveau.",
      "ais.refused.api_key": "Clé Anthropic non enregistrée ({msg})", "ais.refused.litellm_token": "Jeton LiteLLM non enregistré ({msg})",
      "ais.refused.rest": "Les autres réglages ont été enregistrés.", "ais.tok.src.env": "Jeton lu dans ELECTRA_LITELLM_TOKEN",
      "ais.tok.src.none": "Aucun jeton", "ais.confirmClearTok": "Supprimer ce jeton enregistré sur ce poste ?",
      "ais.chk.litellm": "une clé « sk-… » sans « ant- » est typiquement un jeton LiteLLM (ou d'un autre fournisseur) : saisissez-la dans la section LiteLLM",
      "ais.models": "Modèles disponibles : {list}",
      "ais.badge.litellm": "LiteLLM · {model}", "ais.badge.litellm.tip": "Assistant LLM via la passerelle LiteLLM",
      "ais.stored.hidden": "La clé déjà enregistrée n'est jamais réaffichée (sécurité). Pour vérifier, collez-la à nouveau ici puis cliquez « Afficher » ou « Tester la clé ».",
    });
    Object.assign(I18N.en, {
      "ais.button": "Settings", "ais.button.tip": "Assistant engine and Anthropic API key",
      "ais.title": "Assistant settings",
      "ais.engine": "Engine", "ais.engine.auto": "Automatic (Claude when a key is configured)",
      "ais.engine.claude": "Claude (Anthropic API)", "ais.engine.offline": "Offline (rules, no LLM)",
      "ais.key": "Anthropic API key", "ais.key.ph.set": "•••••••• configured — type to replace",
      "ais.key.ph.none": "sk-ant-…", "ais.key.get": "Get a key (Claude Console)",
      "ais.model": "Model", "ais.save": "Save", "ais.test": "Test key", "ais.clear": "Remove key", "ais.close": "Close",
      "ais.src.settings": "Key configured here", "ais.src.env": "Key read from the ANTHROPIC_API_KEY variable",
      "ais.src.none": "No Anthropic key configured",
      "ais.unreadable": "A saved key cannot be decrypted in this Windows session: please enter it again.",
      "ais.prot.dpapi": "The key is encrypted for your Windows account (DPAPI) in {file}. It is never sent back to the browser nor written into projects.",
      "ais.prot.file": "The key is stored in {file}, readable by your account only. It is never sent back to the browser nor written into projects.",
      "ais.saved": "Settings saved.", "ais.testing": "Testing…",
      "ais.test.ok": "✔ {msg}", "ais.test.ko": "✖ {msg}", "ais.error": "Error: {msg}",
      "ais.confirmClear": "Remove the API key saved on this computer?",
      "ais.show": "Show", "ais.hide": "Hide", "ais.show.tip": "Show / hide the key you typed (stays on this screen)",
      "ais.chk.len": "{n} characters", "ais.chk.prefix.ok": "starts with sk-ant- ✔",
      "ais.chk.prefix.ko": "does not start with “sk-ant-”: this is not an Anthropic API key",
      "ais.chk.admin": "admin key (sk-ant-admin…): it cannot call the Messages API",
      "ais.chk.space": "contains spaces or line breaks in the middle",
      "ais.chk.nonascii": "contains non-standard characters (long dash, non-breaking space, curly quote…): copy it from the Console, not from an e-mail or a Word document",
      "ais.chk.short": "looks truncated (a key is usually about 100 characters)",
      "ais.engine.litellm": "LiteLLM (gateway, sk-… token)",
      "ais.sec.claude": "Claude — direct Anthropic API",
      "ais.sec.litellm": "LiteLLM — OpenAI-compatible gateway",
      "ais.sec.whisper": "Whisper — voice dictation",
      "ais.lt.url": "LiteLLM proxy URL", "ais.lt.url.ph": "https://litellm.my-company.com",
      "ais.lt.token": "LiteLLM token (virtual key)", "ais.lt.model": "Model (name declared in LiteLLM)",
      "ais.lt.model.ph": "e.g. claude-sonnet, gpt-4o…",
      "ais.wh.url": "Whisper server URL", "ais.wh.url.ph": "http://server:8000",
      "ais.wh.api": "API type", "ais.wh.api.openai": "OpenAI-compatible (/v1/audio/transcriptions)",
      "ais.wh.api.whispercpp": "whisper.cpp (/inference)",
      "ais.wh.token": "Whisper token (optional)", "ais.wh.model": "Model", "ais.wh.lang": "Language", "ais.wh.lang.auto": "Auto (detect)",
      "ais.test.lt": "Test LiteLLM", "ais.test.wh": "Test Whisper", "ais.clear.token": "Remove token",
      "ais.tok.ph.set": "•••••••• configured — type to replace", "ais.tok.ph.none": "sk-…",
      "ais.tok.src.settings": "✔ Token saved on this computer (encrypted) — no need to type it again",
      "ais.tok.unreadable": "A saved token cannot be decrypted in this Windows session: please enter it again.",
      "ais.refused.api_key": "Anthropic key not saved ({msg})", "ais.refused.litellm_token": "LiteLLM token not saved ({msg})",
      "ais.refused.rest": "The other settings were saved.", "ais.tok.src.env": "Token read from ELECTRA_LITELLM_TOKEN",
      "ais.tok.src.none": "No token", "ais.confirmClearTok": "Remove this token saved on this computer?",
      "ais.chk.litellm": "an “sk-…” key without “ant-” is typically a LiteLLM token (or another provider's): enter it in the LiteLLM section",
      "ais.models": "Available models: {list}",
      "ais.badge.litellm": "LiteLLM · {model}", "ais.badge.litellm.tip": "LLM assistant through the LiteLLM gateway",
      "ais.stored.hidden": "A saved key is never displayed again (security). To check it, paste it here again, then click “Show” or “Test key”.",
    });
  }

  // theme-aware styles, kept here so this feature stays self-contained
  const css = document.createElement("style");
  css.textContent = `
    .ais-form { border-bottom: 1px solid var(--line); padding: 10px; font-size: 12px; display: flex; flex-direction: column; gap: 8px; background: var(--panel); color: var(--ink); }
    .ais-form h4 { margin: 0; font-size: 13px; display: flex; justify-content: space-between; align-items: center; }
    .ais-form label { display: flex; flex-direction: column; gap: 3px; }
    .ais-form input, .ais-form select { font: inherit; padding: 5px 6px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); }
    .ais-row { display: flex; gap: 6px; flex-wrap: wrap; }
    #panel-assistant .ais-row button { padding: 5px 10px; border-radius: 6px; border: 1px solid var(--line); background: var(--panel); color: var(--ink); cursor: pointer; }
    #panel-assistant .ais-row button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
    #panel-assistant .ais-row button.danger { color: var(--error); }
    .ais-note { color: var(--ink-soft); font-size: 11px; line-height: 1.35; }
    .ais-src { font-weight: 600; }
    .ais-src.ok { color: var(--ok); } .ais-src.ko { color: var(--error); }
    .ais-msg.ok { color: var(--ok); } .ais-msg.ko { color: var(--error); }
    .ais-link { color: var(--accent); font-size: 11px; }
    .ais-keyrow { display: flex; gap: 6px; }
    .ais-keyrow input { flex: 1; min-width: 0; font-family: ui-monospace, Consolas, monospace; }
    #panel-assistant .ais-keyrow button { padding: 4px 8px; border-radius: 6px; border: 1px solid var(--line); background: var(--panel); color: var(--ink); cursor: pointer; white-space: nowrap; }
    .ais-check { font-size: 11px; color: var(--ink-soft); }
    .ais-check .ko { color: var(--error); display: block; }
    .ais-check .ok { color: var(--ok); }
    .ais-form fieldset { border: 1px solid var(--line); border-radius: 8px; padding: 6px 8px 8px; margin: 0; display: flex; flex-direction: column; gap: 6px; }
    .ais-form legend { font-weight: 600; padding: 0 4px; }
    #panel-assistant .ais-x { background: none; border: none; color: var(--ink-soft); cursor: pointer; font-size: 14px; }
  `;
  document.head.appendChild(css);

  const head = document.querySelector("#panel-assistant .ai-head");
  if (!head) return;
  const btn = document.createElement("button");
  btn.id = "ai-settings-btn";
  btn.className = "ai-link";
  btn.type = "button";
  head.insertBefore(btn, document.getElementById("ai-new-session"));

  const form = document.createElement("form");
  form.className = "ais-form";
  form.hidden = true;
  form.autocomplete = "off";
  form.innerHTML = `
    <h4><span data-k="ais.title"></span><button type="button" class="ais-x" data-act="close">✕</button></h4>
    <label><span data-k="ais.engine"></span>
      <select id="ais-backend">
        <option value="auto" data-k="ais.engine.auto"></option>
        <option value="claude" data-k="ais.engine.claude"></option>
        <option value="litellm" data-k="ais.engine.litellm"></option>
        <option value="offline" data-k="ais.engine.offline"></option>
      </select>
    </label>
    <fieldset><legend data-k="ais.sec.claude"></legend>
    <label><span data-k="ais.key"></span>
      <span class="ais-keyrow">
        <input type="password" id="ais-key" autocomplete="new-password" spellcheck="false" autocapitalize="off" autocorrect="off">
        <button type="button" id="ais-show" class="ais-showbtn" data-act="show" data-for="ais-key" aria-pressed="false"></button>
      </span>
      <span class="ais-check" id="ais-check" aria-live="polite"></span>
      <a class="ais-link" href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener noreferrer" data-k="ais.key.get"></a>
    </label>
    <div class="ais-src" id="ais-src"></div>
    <label><span data-k="ais.model"></span><input type="text" id="ais-model" spellcheck="false"></label>
    <div class="ais-row">
      <button type="button" data-act="test" data-k="ais.test"></button>
      <button type="button" class="danger" data-act="clear" data-k="ais.clear"></button>
    </div>
    </fieldset>
    <fieldset><legend data-k="ais.sec.litellm"></legend>
      <label><span data-k="ais.lt.url"></span><input type="url" id="ais-lt-url" spellcheck="false" data-ph="ais.lt.url.ph"></label>
      <label><span data-k="ais.lt.token"></span>
        <span class="ais-keyrow">
          <input type="password" id="ais-lt-token" autocomplete="new-password" spellcheck="false" autocapitalize="off">
          <button type="button" class="ais-showbtn" data-act="show" data-for="ais-lt-token" aria-pressed="false"></button>
        </span>
      </label>
      <div class="ais-src" id="ais-lt-src"></div>
      <label><span data-k="ais.lt.model"></span><input type="text" id="ais-lt-model" list="ais-lt-models" spellcheck="false" data-ph="ais.lt.model.ph"></label>
      <datalist id="ais-lt-models"></datalist>
      <div class="ais-row">
        <button type="button" data-act="test-lt" data-k="ais.test.lt"></button>
        <button type="button" class="danger" data-act="clear-lt" data-k="ais.clear.token"></button>
      </div>
    </fieldset>
    <fieldset><legend data-k="ais.sec.whisper"></legend>
      <label><span data-k="ais.wh.url"></span><input type="url" id="ais-wh-url" spellcheck="false" data-ph="ais.wh.url.ph"></label>
      <label><span data-k="ais.wh.api"></span>
        <select id="ais-wh-api">
          <option value="openai" data-k="ais.wh.api.openai"></option>
          <option value="whispercpp" data-k="ais.wh.api.whispercpp"></option>
        </select>
      </label>
      <label><span data-k="ais.wh.token"></span>
        <span class="ais-keyrow">
          <input type="password" id="ais-wh-token" autocomplete="new-password" spellcheck="false" autocapitalize="off">
          <button type="button" class="ais-showbtn" data-act="show" data-for="ais-wh-token" aria-pressed="false"></button>
        </span>
      </label>
      <span class="ais-row">
        <label style="flex:1"><span data-k="ais.wh.model"></span><input type="text" id="ais-wh-model" spellcheck="false"></label>
        <label style="width:120px"><span data-k="ais.wh.lang"></span><select id="ais-wh-lang">
          <option value="auto" data-k="ais.wh.lang.auto"></option><option value="fr">fr</option><option value="en">en</option>
          <option value="de">de</option><option value="es">es</option><option value="it">it</option></select></label>
      </span>
      <div class="ais-row">
        <button type="button" data-act="test-wh" data-k="ais.test.wh"></button>
        <button type="button" class="danger" data-act="clear-wh" data-k="ais.clear.token"></button>
      </div>
    </fieldset>
    <div class="ais-row">
      <button type="submit" class="primary" data-k="ais.save"></button>
    </div>
    <div class="ais-msg" id="ais-msg" aria-live="polite"></div>
    <div class="ais-note" id="ais-note"></div>`;
  head.after(form);

  let view = null;
  const $ = (id) => document.getElementById(id);

  function label() {
    btn.textContent = "⚙ " + tr("ais.button");
    btn.title = tr("ais.button.tip");
    form.querySelectorAll("[data-k]").forEach((el) => { el.textContent = tr(el.dataset.k); });
    showLabel();
    render();
  }

  const SECRETS = ["ais-key", "ais-lt-token", "ais-wh-token"];
  // Browsers (Edge / Chrome password managers) may autofill these password fields
  // with an old value, which then silently overwrote -- or blocked -- the saved
  // secrets. A field is only sent if the person really typed / pasted into it,
  // and the fields stay read-only until focused so autofill has nothing to fill.
  SECRETS.forEach((id) => {
    const el = $(id);
    el.name = "electra-" + id + "-" + Math.random().toString(36).slice(2);
    el.setAttribute("data-lpignore", "true");
    el.setAttribute("data-1p-ignore", "true");
    el.setAttribute("data-bwignore", "true");
    el.readOnly = true;
    el.addEventListener("focus", () => { el.readOnly = false; });
    el.addEventListener("blur", () => { if (!el.value) el.readOnly = true; });
    const mark = () => { el.dataset.typed = "1"; };
    el.addEventListener("keydown", mark);
    el.addEventListener("paste", mark);
    el.addEventListener("drop", mark);
  });
  const typed = (id) => $(id).dataset.typed === "1" && $(id).value.trim() ? $(id).value : "";
  const forget = (id) => { $(id).value = ""; delete $(id).dataset.typed; $(id).readOnly = true; };

  function showLabel() {
    form.querySelectorAll(".ais-showbtn").forEach((b) => {
      const shown = $(b.dataset.for).type === "text";
      b.textContent = (shown ? "🙈 " : "👁 ") + tr(shown ? "ais.hide" : "ais.show");
      b.title = tr("ais.show.tip");
      b.setAttribute("aria-pressed", String(shown));
    });
    form.querySelectorAll("[data-ph]").forEach((el) => { el.placeholder = tr(el.dataset.ph); });
  }

  function setShown(shown, id) {
    (id ? [id] : SECRETS).forEach((x) => { $(x).type = shown ? "text" : "password"; });
    showLabel();
  }

  // local checks on what was typed -- nothing leaves the page here
  function checkKey() {
    const el = $("ais-check");
    const raw = $("ais-key").value;
    el.innerHTML = "";
    if (!raw) {
      if (view && view.key_configured) el.textContent = tr("ais.stored.hidden");
      return;
    }
    const key = raw.trim().replace(/^["']+|["']+$/g, "").trim();
    const add = (text, cls) => { const s = document.createElement("span"); s.className = cls || ""; s.textContent = text; el.appendChild(s); };
    const ok = key.startsWith("sk-ant-");
    add(tr("ais.chk.len", { n: key.length }) + " · ");
    add(ok ? tr("ais.chk.prefix.ok") : tr("ais.chk.prefix.ko"), ok ? "ok" : "ko");
    if (key.startsWith("sk-ant-admin")) add(tr("ais.chk.admin"), "ko");
    if (/\s/.test(key)) add(tr("ais.chk.space"), "ko");
    if (/[^\x21-\x7e]/.test(key.replace(/\s/g, ""))) add(tr("ais.chk.nonascii"), "ko");
    if (ok && key.length < 90) add(tr("ais.chk.short"), "ko");
    if (!ok && key.startsWith("sk-")) add(tr("ais.chk.litellm"), "ko");
  }

  function render() {
    if (!view) return;
    $("ais-backend").value = view.backend || "auto";
    $("ais-model").value = view.model || "";
    $("ais-key").placeholder = view.key_configured ? tr("ais.key.ph.set") : tr("ais.key.ph.none");
    $("ais-src").textContent = view.stored_key_unreadable ? tr("ais.unreadable")
      : tr(view.key_source === "settings" ? "ais.src.settings" : view.key_source === "env" ? "ais.src.env" : "ais.src.none");
    const lt = view.litellm || {}, wh = view.whisper || {};
    $("ais-lt-url").value = lt.url || "";
    $("ais-lt-model").value = lt.model || "";
    $("ais-lt-token").placeholder = lt.token_configured ? tr("ais.tok.ph.set") : tr("ais.tok.ph.none");
    $("ais-lt-src").textContent = lt.token_unreadable ? tr("ais.tok.unreadable")
      : tr(lt.token_source === "settings" ? "ais.tok.src.settings" : lt.token_source === "env" ? "ais.tok.src.env" : "ais.tok.src.none");
    $("ais-lt-src").classList.toggle("ok", !lt.token_unreadable && lt.token_source === "settings");
    $("ais-lt-src").classList.toggle("ko", !!lt.token_unreadable);
    $("ais-wh-url").value = wh.url || "";
    $("ais-wh-api").value = wh.api || "openai";
    $("ais-wh-model").value = wh.model || "";
    $("ais-wh-lang").value = ["auto", "fr", "en", "de", "es", "it"].includes(wh.language) ? wh.language : "auto";
    $("ais-wh-token").placeholder = wh.token_configured ? tr("ais.tok.ph.set") : "";
    checkKey();
    $("ais-note").textContent = tr(view.platform_protection === "dpapi" ? "ais.prot.dpapi" : "ais.prot.file", { file: view.config_file });
  }

  function msg(text, ok) {
    const el = $("ais-msg");
    el.textContent = text || "";
    el.className = "ais-msg" + (ok === true ? " ok" : ok === false ? " ko" : "");
  }

  async function post(path, body) {
    const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return res.json();
  }

  async function refreshBadge() {
    if (typeof ai !== "undefined") ai.status = null;
    if (typeof aiRestoreBadge === "function") await aiRestoreBadge();
  }

  async function load() {
    const r = await getJSON("/assistant/settings").catch(() => null);
    if (r && r.ok) { view = r.settings; render(); }
  }

  function showTest(test) {
    if (!test) return;
    let text = tr(test.ok ? "ais.test.ok" : "ais.test.ko", { msg: test.message });
    if (test.models && test.models.length) {
      text += " — " + tr("ais.models", { list: test.models.slice(0, 12).join(", ") });
      const dl = $("ais-lt-models");
      dl.innerHTML = "";
      test.models.forEach((m) => { const o = document.createElement("option"); o.value = m; dl.appendChild(o); });
    }
    msg(text, test.ok);
  }

  async function save(extra) {
    const key = typed("ais-key");
    SECRETS.forEach((id) => { if (!typed(id)) $(id).value = ""; });  // drop anything the browser filled in
    const body = {
      backend: $("ais-backend").value, model: $("ais-model").value,
      litellm: { url: $("ais-lt-url").value.trim(), model: $("ais-lt-model").value.trim() },
      whisper: { url: $("ais-wh-url").value.trim(), api: $("ais-wh-api").value,
                 model: $("ais-wh-model").value.trim(), language: $("ais-wh-lang").value.trim() },
    };
    if (extra && extra.litellm) Object.assign(body.litellm, extra.litellm);
    if (extra && extra.whisper) Object.assign(body.whisper, extra.whisper);
    if (extra && extra.clear_key) body.clear_key = true;
    if (key.trim()) { body.api_key = key; body.test = true; }
    if (typed("ais-lt-token")) { body.litellm.token = typed("ais-lt-token"); body.test = true; }
    if (typed("ais-wh-token")) body.whisper.token = typed("ais-wh-token");
    msg(body.test ? tr("ais.testing") : "");
    const r = await post("/assistant/settings", body).catch((e) => ({ ok: false, errors: [{ message: e.message }] }));
    setShown(false);
    const refused = (r.refused || []).map((x) => x.field);
    const fieldOf = { api_key: "ais-key", litellm_token: "ais-lt-token" };
    if (r.ok) SECRETS.forEach((x) => { if (!refused.some((f) => fieldOf[f] === x)) forget(x); });  // saved: do not keep secrets in the page
    // refused: the typed value stays (masked) so it can be shown and corrected
    checkKey();
    if (!r.ok) {
      if (r.settings) { view = r.settings; render(); }
      if (r.test) showTest(r.test); else msg(tr("ais.error", { msg: ((r.errors || [{}])[0]).message || "?" }), false);
      return;
    }
    view = r.settings;
    render();
    await refreshBadge();
    if (refused.length) {
      msg(r.refused.map((x) => tr("ais.refused." + x.field, { msg: x.test.message })).join(" · ") + " — " + tr("ais.refused.rest"), false);
      if (typeof window.aiVoiceRefresh === "function") window.aiVoiceRefresh();
      return;
    }
    if (typeof window.aiVoiceRefresh === "function") window.aiVoiceRefresh();
    if (r.test) showTest(r.test);
    else if (r.status && r.status.warning) msg(tr("ais.test.ko", { msg: r.status.warning }), false);
    else msg(tr("ais.saved"), true);
  }

  form.addEventListener("submit", (e) => { e.preventDefault(); save(); });
  form.addEventListener("input", (e) => { if (e.target.id === "ais-key") checkKey(); });
  form.addEventListener("click", async (e) => {
    const act = e.target.dataset && e.target.dataset.act;
    if (act === "close") { form.hidden = true; setShown(false); SECRETS.forEach(forget); checkKey(); }
    if (act === "show") { const id = e.target.dataset.for; setShown($(id).type === "password", id); }
    if (act === "clear-lt" || act === "clear-wh") {
      if (!window.confirm(tr("ais.confirmClearTok"))) return;
      await save(act === "clear-lt" ? { litellm: { clear_token: true } } : { whisper: { clear_token: true } });
    }
    if (act === "test-lt" || act === "test-wh") {
      msg(tr("ais.testing"));
      const body = act === "test-lt"
        ? { target: "litellm", url: $("ais-lt-url").value.trim(), token: typed("ais-lt-token"), model: $("ais-lt-model").value.trim() }
        : { target: "whisper", url: $("ais-wh-url").value.trim(), api: $("ais-wh-api").value, token: typed("ais-wh-token"),
            model: $("ais-wh-model").value.trim(), language: $("ais-wh-lang").value.trim() };
      const r = await post("/assistant/settings/test", body).catch(() => null);
      showTest(r && r.test ? r.test : { ok: false, message: "?" });
    }
    if (act === "clear") {
      if (!window.confirm(tr("ais.confirmClear"))) return;
      $("ais-key").value = "";
      await save({ clear_key: true });
    }
    if (act === "test") {
      msg(tr("ais.testing"));
      const key = typed("ais-key");
      const r = await post("/assistant/settings/test", key.trim() ? { api_key: key } : {}).catch(() => null);
      showTest(r && r.test ? r.test : { ok: false, message: "?" });
    }
  });
  btn.addEventListener("click", () => {
    form.hidden = !form.hidden;
    if (!form.hidden) { msg(""); SECRETS.forEach(forget); load(); }
  });

  // assistant.js only knows "claude" / "offline" badges: add the LiteLLM one
  if (typeof window.aiRestoreBadge === "function") {
    const base = window.aiRestoreBadge;
    window.aiRestoreBadge = async function () {
      await base();
      const st = typeof ai !== "undefined" ? ai.status : null;
      const badge = document.getElementById("ai-backend");
      if (st && badge && st.backend === "litellm") {
        badge.textContent = tr("ais.badge.litellm", { model: st.model || "?" });
        badge.title = tr("ais.badge.litellm.tip");
        badge.classList.remove("offline");
      }
    };
  }

  if (typeof onLanguageChange === "function") onLanguageChange(label);
  label();
  load();

  // voice dictation (Whisper) lives in its own file, loaded after this one
  const voice = document.createElement("script");
  voice.src = "/assistant_voice.js";
  document.body.appendChild(voice);
  const files = document.createElement("script");  // file attachments (📎)
  files.src = "/assistant_files.js";
  document.body.appendChild(files);
  const dash = document.createElement("script");  // dashboard: queries, insights, actions, quick prompts
  dash.src = "/assistant_dashboard.js";
  document.body.appendChild(dash);
})();
