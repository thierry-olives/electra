"use strict";
/* Electra — Agent 6: AI assistant panel.
 *
 * A thin client of /assistant/* (electra_backend/assistant/agent.py).
 * The assistant never changes the project by itself for anything major:
 * generate_circuit, deletions and bulk edits come back as *proposals*
 * (pending revisions) with an SVG preview of the proposed folios, and
 * only the Apply button here commits them -- the same pipeline gate as
 * every other edit in this UI. Uses app.js globals: state, openProject,
 * refreshProjectList, switchPanel, setStatus.
 */

const ai = { session: null, busy: false };
// Another module can host this panel (EtapX Manage moves it into its project sheet):
// window.aiHost = { module, projectId(), suggestions() -> [text], afterTurn(turn), afterDecide(proposal, approved) }
const aiHost = () => window.aiHost || null;
const aiProjectId = () => (aiHost() ? aiHost().projectId() : state.projectId) || null;

// UI strings (the assistant's own replies come from the backend, in French)
if (typeof I18N !== "undefined") {
  Object.assign(I18N.fr, {
    "tab.assistant": "etap AI assistant", "tab.assistant.tip": "etap AI assistant : créer un projet, des folios, un schéma",
    "tb.newproject": "Nouveau projet", "tb.newproject.tip": "Créer un projet EtapX Schematic vide",
    "ai.new": "Nouvelle conversation", "ai.send": "Envoyer",
    "ai.input.ph": "Ex. : Crée un projet « Station de pompage » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC",
    "ai.welcome": "Bonjour ! Décrivez le projet ou le circuit à réaliser. Je propose le schéma (vrais symboles de la bibliothèque EtapX Schematic, câblage, renvois), vous l'examinez puis l'appliquez. Les valeurs de dimensionnement sont indicatives.",
    "ai.working": "L'assistant travaille…", "ai.proposal": "Proposition à valider", "ai.apply": "Appliquer", "ai.reject": "Rejeter",
    "ai.applied": "✔ Appliquée", "ai.rejected": "✖ Rejetée", "ai.rejectedOrNot": "✖ Rejetée / non appliquée",
    "ai.stale": "Obsolète : le projet a changé depuis la proposition.", "ai.notApplied": "Non appliquée : {msg}",
    "ai.steps": "{n} appel(s) d'outils", "ai.preview": "Aperçu {title}", "ai.drcWarn": "{n} avertissement(s) DRC",
    "ai.newForProject": "Nouvelle conversation pour le projet ouvert.", "ai.error": "Erreur : {msg}", "ai.netError": "Erreur réseau : {msg}",
    "ai.appliedStatus": "Proposition de l'assistant appliquée — annulable depuis l'Historique.",
    "ai.badge.claude": "Claude · {model}", "ai.badge.offline": "Hors-ligne (règles)",
    "ai.badge.litellm": "LiteLLM · {model}", "ai.badge.litellm.tip": "Assistant LLM via la passerelle LiteLLM",
    "ai.badge.claude.tip": "Assistant LLM via l'API Anthropic",
    "ai.badge.offline.tip": "Planificateur déterministe sans LLM : configurez LiteLLM ou Claude dans ⚙ Réglages",
    "ai.newproject.prompt": "Titre du nouveau projet :", "ai.newproject.default": "Nouveau projet",
    "ai.newproject.ok": "Projet « {title} » créé. Ajoutez un folio ou demandez un schéma à l'assistant.",
    "ai.newproject.err": "Création impossible : {msg}",
    "ai.sug.dol": "Ajoute un départ moteur direct 4 kW", "ai.sug.rev": "Ajoute un inverseur de sens de marche 2,2 kW",
    "ai.sug.psu": "Ajoute une alimentation 24 VDC 5 A", "ai.sug.count": "Combien de contacteurs ?", "ai.sug.drc": "Lance la DRC",
    "ai.sug.new1": "Crée un projet « Démo » avec un départ moteur direct 5,5 kW",
    "ai.sug.new2": "Crée un projet « Station de pompage » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC",
  });
  Object.assign(I18N.en, {
    "tab.assistant": "etap AI assistant", "tab.assistant.tip": "etap AI assistant: create a project, folios, a schematic",
    "tb.newproject": "New project", "tb.newproject.tip": "Create an empty EtapX Schematic project",
    "ai.new": "New conversation", "ai.send": "Send",
    "ai.input.ph": "E.g.: Crée un projet « Pump station » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC",
    "ai.welcome": "Hello! Describe the project or circuit you need. I propose the schematic (real symbols from the EtapX Schematic library, wiring, cross-references); you review it, then apply it. Sizing values are indicative. I answer in the language you write or speak in. (The offline planner understands French and English; Claude or LiteLLM understand any language.)",
    "ai.working": "The assistant is working…", "ai.proposal": "Proposal to review", "ai.apply": "Apply", "ai.reject": "Reject",
    "ai.applied": "✔ Applied", "ai.rejected": "✖ Rejected", "ai.rejectedOrNot": "✖ Rejected / not applied",
    "ai.stale": "Outdated: the project changed since this proposal.", "ai.notApplied": "Not applied: {msg}",
    "ai.steps": "{n} tool call(s)", "ai.preview": "Preview {title}", "ai.drcWarn": "{n} DRC warning(s)",
    "ai.newForProject": "New conversation for the open project.", "ai.error": "Error: {msg}", "ai.netError": "Network error: {msg}",
    "ai.appliedStatus": "Assistant proposal applied — undo it from the History.",
    "ai.badge.claude": "Claude · {model}", "ai.badge.offline": "Offline (rules)",
    "ai.badge.litellm": "LiteLLM · {model}", "ai.badge.litellm.tip": "LLM assistant through the LiteLLM gateway",
    "ai.badge.claude.tip": "LLM assistant through the Anthropic API",
    "ai.badge.offline.tip": "Deterministic planner, no LLM: set up LiteLLM or Claude in ⚙ Settings",
    "ai.newproject.prompt": "New project title:", "ai.newproject.default": "New project",
    "ai.newproject.ok": "Project “{title}” created. Add a folio or ask the assistant for a schematic.",
    "ai.newproject.err": "Could not create the project: {msg}",
  });
  // DE / ES / IT: the example and the suggestion chips stay in French on
  // purpose -- they are sent as typed, and the offline planner parses French
  if (I18N.de) Object.assign(I18N.de, {
    "tab.assistant": "etap AI assistant", "tab.assistant.tip": "etap AI assistant: Projekt, Blätter, Schaltplan erstellen",
    "tb.newproject": "Neues Projekt", "tb.newproject.tip": "Leeres EtapX Schematic-Projekt erstellen",
    "ai.new": "Neue Unterhaltung", "ai.send": "Senden",
    "ai.input.ph": "Z. B.: Crée un projet « Pumpstation » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC",
    "ai.welcome": "Hallo! Beschreiben Sie das Projekt oder den Stromkreis. Ich schlage den Schaltplan vor (echte Symbole der EtapX Schematic-Bibliothek, Verdrahtung, Querverweise); Sie prüfen ihn und übernehmen ihn dann. Dimensionierungswerte sind Richtwerte. Ich antworte in der Sprache, in der Sie schreiben oder sprechen. (Der Offline-Planer versteht Französisch und Englisch; Claude oder LiteLLM verstehen jede Sprache.)",
    "ai.working": "Der Assistent arbeitet…", "ai.proposal": "Zu prüfender Vorschlag", "ai.apply": "Übernehmen", "ai.reject": "Ablehnen",
    "ai.applied": "✔ Übernommen", "ai.rejected": "✖ Abgelehnt", "ai.rejectedOrNot": "✖ Abgelehnt / nicht übernommen",
    "ai.stale": "Veraltet: Das Projekt wurde seit diesem Vorschlag geändert.", "ai.notApplied": "Nicht übernommen: {msg}",
    "ai.steps": "{n} Werkzeugaufruf(e)", "ai.preview": "Vorschau {title}", "ai.drcWarn": "{n} DRC-Warnung(en)",
    "ai.newForProject": "Neue Unterhaltung für das geöffnete Projekt.", "ai.error": "Fehler: {msg}", "ai.netError": "Netzwerkfehler: {msg}",
    "ai.appliedStatus": "Vorschlag des Assistenten übernommen — im Verlauf rückgängig zu machen.",
    "ai.badge.claude": "Claude · {model}", "ai.badge.offline": "Offline (Regeln)",
    "ai.badge.litellm": "LiteLLM · {model}", "ai.badge.litellm.tip": "LLM-Assistent über das LiteLLM-Gateway",
    "ai.badge.claude.tip": "LLM-Assistent über die Anthropic-API",
    "ai.badge.offline.tip": "Deterministischer Planer ohne LLM: LiteLLM oder Claude unter ⚙ Einstellungen einrichten",
    "ai.newproject.prompt": "Titel des neuen Projekts:", "ai.newproject.default": "Neues Projekt",
    "ai.newproject.ok": "Projekt „{title}“ erstellt. Fügen Sie ein Blatt hinzu oder bitten Sie den Assistenten um einen Schaltplan.",
    "ai.newproject.err": "Projekt konnte nicht erstellt werden: {msg}",
  });
  if (I18N.es) Object.assign(I18N.es, {
    "tab.assistant": "etap AI assistant", "tab.assistant.tip": "etap AI assistant: crear un proyecto, folios, un esquema",
    "tb.newproject": "Nuevo proyecto", "tb.newproject.tip": "Crear un proyecto EtapX Schematic vacío",
    "ai.new": "Nueva conversación", "ai.send": "Enviar",
    "ai.input.ph": "P. ej.: Crée un projet « Estación de bombeo » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC",
    "ai.welcome": "¡Hola! Describa el proyecto o el circuito que necesita. Propongo el esquema (símbolos reales de la biblioteca EtapX Schematic, cableado, referencias cruzadas); usted lo revisa y luego lo aplica. Los valores de dimensionamiento son orientativos. Respondo en el idioma en que escribe o habla. (El planificador sin conexión entiende francés e inglés; Claude o LiteLLM entienden cualquier idioma.)",
    "ai.working": "El asistente está trabajando…", "ai.proposal": "Propuesta por validar", "ai.apply": "Aplicar", "ai.reject": "Rechazar",
    "ai.applied": "✔ Aplicada", "ai.rejected": "✖ Rechazada", "ai.rejectedOrNot": "✖ Rechazada / no aplicada",
    "ai.stale": "Obsoleta: el proyecto ha cambiado desde la propuesta.", "ai.notApplied": "No aplicada: {msg}",
    "ai.steps": "{n} llamada(s) a herramientas", "ai.preview": "Vista previa {title}", "ai.drcWarn": "{n} advertencia(s) DRC",
    "ai.newForProject": "Nueva conversación para el proyecto abierto.", "ai.error": "Error: {msg}", "ai.netError": "Error de red: {msg}",
    "ai.appliedStatus": "Propuesta del asistente aplicada — se puede deshacer desde el Historial.",
    "ai.badge.claude": "Claude · {model}", "ai.badge.offline": "Sin conexión (reglas)",
    "ai.badge.litellm": "LiteLLM · {model}", "ai.badge.litellm.tip": "Asistente LLM a través de la pasarela LiteLLM",
    "ai.badge.claude.tip": "Asistente LLM a través de la API de Anthropic",
    "ai.badge.offline.tip": "Planificador determinista sin LLM: configure LiteLLM o Claude en ⚙ Ajustes",
    "ai.newproject.prompt": "Título del nuevo proyecto:", "ai.newproject.default": "Nuevo proyecto",
    "ai.newproject.ok": "Proyecto «{title}» creado. Añada un folio o pida un esquema al asistente.",
    "ai.newproject.err": "No se pudo crear el proyecto: {msg}",
  });
  if (I18N.it) Object.assign(I18N.it, {
    "tab.assistant": "etap AI assistant", "tab.assistant.tip": "etap AI assistant: crea un progetto, dei fogli, uno schema",
    "tb.newproject": "Nuovo progetto", "tb.newproject.tip": "Crea un progetto EtapX Schematic vuoto",
    "ai.new": "Nuova conversazione", "ai.send": "Invia",
    "ai.input.ph": "Es.: Crée un projet « Stazione di pompaggio » avec deux départs moteurs directs 7,5 kW et une alimentation 24 VDC",
    "ai.welcome": "Ciao! Descrivi il progetto o il circuito da realizzare. Propongo lo schema (simboli reali della libreria EtapX Schematic, cablaggio, riferimenti incrociati); lo esamini e poi lo applichi. I valori di dimensionamento sono indicativi. Rispondo nella lingua in cui scrivi o parli. (Il pianificatore offline comprende francese e inglese; Claude o LiteLLM comprendono qualsiasi lingua.)",
    "ai.working": "L'assistente sta lavorando…", "ai.proposal": "Proposta da convalidare", "ai.apply": "Applica", "ai.reject": "Rifiuta",
    "ai.applied": "✔ Applicata", "ai.rejected": "✖ Rifiutata", "ai.rejectedOrNot": "✖ Rifiutata / non applicata",
    "ai.stale": "Obsoleta: il progetto è cambiato dopo la proposta.", "ai.notApplied": "Non applicata: {msg}",
    "ai.steps": "{n} chiamata/e a strumenti", "ai.preview": "Anteprima {title}", "ai.drcWarn": "{n} avviso/i DRC",
    "ai.newForProject": "Nuova conversazione per il progetto aperto.", "ai.error": "Errore: {msg}", "ai.netError": "Errore di rete: {msg}",
    "ai.appliedStatus": "Proposta dell'assistente applicata — annullabile dalla Cronologia.",
    "ai.badge.claude": "Claude · {model}", "ai.badge.offline": "Offline (regole)",
    "ai.badge.litellm": "LiteLLM · {model}", "ai.badge.litellm.tip": "Assistente LLM tramite il gateway LiteLLM",
    "ai.badge.claude.tip": "Assistente LLM tramite l'API Anthropic",
    "ai.badge.offline.tip": "Pianificatore deterministico senza LLM: configurare LiteLLM o Claude in ⚙ Impostazioni",
    "ai.newproject.prompt": "Titolo del nuovo progetto:", "ai.newproject.default": "Nuovo progetto",
    "ai.newproject.ok": "Progetto «{title}» creato. Aggiungi un foglio o chiedi uno schema all'assistente.",
    "ai.newproject.err": "Impossibile creare il progetto: {msg}",
  });
}
const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
const AI_KEY = "electra.ai.session";

function aiStore(get, value) {
  try {
    if (get) return sessionStorage.getItem(AI_KEY);
    if (value) sessionStorage.setItem(AI_KEY, value); else sessionStorage.removeItem(AI_KEY);
  } catch (e) { /* storage unavailable: session lives in memory only */ }
  return null;
}

function aiEl(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined && text !== null) el.textContent = text;
  return el;
}

function aiLog() { return document.getElementById("ai-log"); }

function aiScroll() { const log = aiLog(); log.scrollTop = log.scrollHeight; }

function aiAddUser(text, attachments) {
  const box = aiEl("div", "ai-msg user", text);
  // files joined to the message (assistant_files.js draws them)
  if (attachments && attachments.length && typeof window.aiAttachmentChips === "function") box.appendChild(window.aiAttachmentChips(attachments));
  aiLog().appendChild(box);
  aiScroll();
}

function aiAddEvent(text) { aiLog().appendChild(aiEl("div", "ai-msg event", text)); aiScroll(); }

function aiRenderTurn(turn) {
  const box = aiEl("div", "ai-msg bot", turn.reply || "");
  const steps = turn.steps || [];
  if (steps.length) {
    const det = aiEl("details", "ai-steps");
    det.appendChild(aiEl("summary", null, tr("ai.steps", { n: steps.length })));
    const ul = aiEl("ul");
    for (const s of steps) {
      const li = aiEl("li", s.ok ? "" : "bad",
        `${s.tool}${s.status ? " → " + s.status : ""}${s.summary ? " · " + s.summary : ""}`);
      li.title = JSON.stringify(s.input);
      ul.appendChild(li);
    }
    det.appendChild(ul);
    box.appendChild(det);
  }
  aiLog().appendChild(box);
  for (const p of turn.proposals || []) aiLog().appendChild(aiProposalCard(p));
  aiScroll();
}

function aiProposalCard(p) {
  const card = aiEl("div", "ai-proposal");
  card.dataset.command = p.command_id;
  card.appendChild(aiEl("h4", null, tr("ai.proposal")));
  // summary and sizing notes in the UI language (French, or English for the other UIs)
  const fr = (typeof PREFS === "undefined" || PREFS.lang === "fr");
  const summary = fr ? p.summary : (p.summary_en || p.summary);
  const notes = fr ? p.notes : ((p.notes_en && p.notes_en.length) ? p.notes_en : p.notes);
  card.appendChild(aiEl("div", null, summary || p.tool));
  if (notes && notes.length) {
    const ul = aiEl("ul", "notes");
    for (const n of notes) ul.appendChild(aiEl("li", null, n));
    card.appendChild(ul);
  }
  for (const e of p.errors || []) card.appendChild(aiEl("div", "drc-err", `DRC ${e.rule_id || e.code}: ${e.message}`));
  if ((p.warnings || []).length) card.appendChild(aiEl("div", null, tr("ai.drcWarn", { n: p.warnings.length })));
  if (p.previews && p.previews.length) {
    const strip = aiEl("div", "ai-previews");
    for (const pv of p.previews) {
      const fig = aiEl("figure");
      const img = aiEl("img");
      img.src = pv.url;
      img.alt = tr("ai.preview", { title: pv.title });
      img.addEventListener("load", aiScroll, { once: true });
      img.addEventListener("click", () => aiZoom(pv.url));
      fig.appendChild(img);
      fig.appendChild(aiEl("figcaption", null, pv.title));
      strip.appendChild(fig);
    }
    card.appendChild(strip);
  }
  const actions = aiEl("div", "ai-actions");
  const apply = aiEl("button", "primary", tr("ai.apply"));
  const reject = aiEl("button", null, tr("ai.reject"));
  apply.addEventListener("click", () => aiDecide(p, true, card));
  reject.addEventListener("click", () => aiDecide(p, false, card));
  actions.appendChild(apply);
  actions.appendChild(reject);
  card.appendChild(actions);
  return card;
}

function aiMarkDecided(card, text) {
  card.classList.add("decided");
  const actions = card.querySelector(".ai-actions");
  if (actions) actions.replaceWith(aiEl("div", null, text));
}

function aiZoom(url) {
  const back = aiEl("div");
  back.id = "ai-zoom";
  const img = aiEl("img");
  img.src = url;
  back.appendChild(img);
  back.addEventListener("click", () => back.remove());
  document.body.appendChild(back);
}

async function aiDecide(p, approve, card) {
  if (ai.busy) return;
  ai.busy = true;
  try {
    const r = await postJSON(`/assistant/sessions/${ai.session.id}/proposals/${p.command_id}/${approve ? "apply" : "reject"}`, {});
    if (r.ok) {
      aiMarkDecided(card, approve ? `${tr("ai.applied")} (${r.result.revision_id || ""})` : tr("ai.rejected"));
      if (aiHost()) {
        if (aiHost().afterDecide) await aiHost().afterDecide(p, approve);
      } else if (approve && p.kind !== "manage") {
        const first = p.previews && p.previews[0] ? p.previews[0].diagram_id : null;
        if (state.projectId !== p.project_id) await refreshProjectList(p.project_id);
        await openProject(p.project_id, first);
        setStatus(tr("ai.appliedStatus"), "ok");
      }
    } else {
      const e = (r.errors || (r.result && r.result.errors) || [{}])[0];
      aiAddEvent(tr("ai.notApplied", { msg: `${e.code || ""} ${e.message || ""}` }));
      if (e.code === "CONCURRENT_MODIFICATION") aiMarkDecided(card, tr("ai.stale"));
    }
  } finally {
    ai.busy = false;
  }
}

async function aiEnsureSession() {
  const pid = aiProjectId();
  if (ai.session && pid && ai.session.project_id && ai.session.project_id !== pid) {
    ai.session = null;  // the user switched project by hand: new conversation for that project
    aiAddEvent(tr("ai.newForProject"));
  }
  if (ai.session) return ai.session;
  const r = await postJSON("/assistant/sessions", { project_id: pid });
  if (!r.ok) throw new Error(((r.errors || [{}])[0]).message || "session");
  ai.session = r.session;
  aiStore(false, ai.session.id);
  return ai.session;
}

async function aiSend(text, origin, joined) {  // origin "ui": text from a button, not typed / dictated
  // joined: attachments already in the conversation (a project document handed over by EtapX Manage)
  text = (text || "").trim();
  const hasFiles = typeof window.aiHasPendingFiles === "function" && window.aiHasPendingFiles();
  if ((!text && !hasFiles && !(joined && joined.length)) || ai.busy) return;
  ai.busy = true;
  const btn = document.getElementById("ai-send");
  btn.disabled = true;
  const thinking = aiEl("div", "ai-msg bot thinking", tr("ai.working"));
  try {
    await aiEnsureSession();
    // upload the files joined to this message first (assistant_files.js)
    const atts = (hasFiles ? await window.aiUploadPendingFiles(ai.session.id) : []).concat(joined || []);
    aiAddUser(text, atts);
    aiLog().appendChild(thinking);
    aiScroll();
    const turn = await postJSON(`/assistant/sessions/${ai.session.id}/messages`, { text, attachments: atts.map((a) => a.id),
      lang: (typeof PREFS !== "undefined" && PREFS.lang) || document.documentElement.lang || "fr", origin: origin === "ui" ? "ui" : "user",
      module: aiHost() ? aiHost().module : "design" });
    thinking.remove();
    if (!turn.ok) {
      aiAddEvent(tr("ai.error", { msg: ((turn.errors || [{}])[0]).message || "?" }));
      return;
    }
    aiRenderTurn(turn);
    if (turn.project_id) ai.session.project_id = turn.project_id;
    if (aiHost()) {
      if (aiHost().afterTurn) await aiHost().afterTurn(turn);
    } else if (turn.project_id && turn.project_id !== state.projectId) {
      await refreshProjectList(turn.project_id);
    } else if ((turn.committed || []).length && state.projectId) {
      await openProject(state.projectId, state.diagramId);
    }
    aiSuggestions();
  } catch (e) {
    thinking.remove();
    aiAddEvent(tr("ai.netError", { msg: e.message }));
  } finally {
    ai.busy = false;
    btn.disabled = false;
  }
}

function aiSuggestions() {
  const box = document.getElementById("ai-suggestions");
  box.innerHTML = "";
  if (aiHost() && aiHost().suggestions) {
    for (const s of aiHost().suggestions()) {
      const b = aiEl("button", null, s);
      b.type = "button";
      b.addEventListener("click", () => aiSend(s, "ui"));
      box.appendChild(b);
    }
    aiScroll();
    return;
  }
  const list = state.projectId
    ? ["ai.sug.dol", "ai.sug.rev", "ai.sug.psu", "ai.sug.count", "ai.sug.drc"]
    : ["ai.sug.new1", "ai.sug.new2"];
  // a chip sends its text in the UI language: French for a French UI, English otherwise
  // (the two languages the offline planner reads; Claude / LiteLLM then answer in the UI language)
  const EN = {
    "ai.sug.dol": "Add a direct-on-line motor starter 4 kW", "ai.sug.rev": "Add a reversing starter 2.2 kW",
    "ai.sug.psu": "Add a 24 VDC power supply 5 A", "ai.sug.count": "How many contactors?", "ai.sug.drc": "Run the DRC",
    "ai.sug.new1": "Create a project \"Demo\" with a direct-on-line motor starter 5.5 kW",
    "ai.sug.new2": "Create a project \"Pump station\" with two direct-on-line motor starters 7.5 kW and a 24 VDC power supply",
  };
  const OTHER = {
    de: { "ai.sug.dol": "Füge einen Direktanlauf-Motorabgang 4 kW hinzu", "ai.sug.rev": "Füge eine Wendeschaltung 2,2 kW hinzu",
          "ai.sug.psu": "Füge ein Netzteil 24 VDC 5 A hinzu", "ai.sug.count": "Wie viele Schütze gibt es?", "ai.sug.drc": "Führe die DRC aus",
          "ai.sug.new1": "Erstelle ein Projekt „Demo“ mit einem Direktanlauf-Motorabgang 5,5 kW",
          "ai.sug.new2": "Erstelle ein Projekt „Pumpstation“ mit zwei Direktanlauf-Motorabgängen 7,5 kW und einem Netzteil 24 VDC" },
    es: { "ai.sug.dol": "Añade un arranque directo de motor de 4 kW", "ai.sug.rev": "Añade un inversor de giro de 2,2 kW",
          "ai.sug.psu": "Añade una fuente de alimentación 24 VDC 5 A", "ai.sug.count": "¿Cuántos contactores hay?", "ai.sug.drc": "Ejecuta la DRC",
          "ai.sug.new1": "Crea un proyecto «Demo» con un arranque directo de motor de 5,5 kW",
          "ai.sug.new2": "Crea un proyecto «Estación de bombeo» con dos arranques directos de motor de 7,5 kW y una fuente de alimentación 24 VDC" },
    it: { "ai.sug.dol": "Aggiungi un avviamento diretto motore da 4 kW", "ai.sug.rev": "Aggiungi un invertitore di marcia da 2,2 kW",
          "ai.sug.psu": "Aggiungi un alimentatore 24 VDC 5 A", "ai.sug.count": "Quanti contattori ci sono?", "ai.sug.drc": "Esegui la DRC",
          "ai.sug.new1": "Crea un progetto «Demo» con un avviamento diretto motore da 5,5 kW",
          "ai.sug.new2": "Crea un progetto «Stazione di pompaggio» con due avviamenti diretti motore da 7,5 kW e un alimentatore 24 VDC" },
  };
  const ui = (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  const llm = !!(ai.status && ai.status.backend && ai.status.backend !== "offline");
  const fr = ui === "fr";
  const other = llm && OTHER[ui];  // German / Spanish / Italian text only when an LLM answers
  for (const key of list) {
    const s = fr ? ((typeof I18N !== "undefined" && I18N.fr[key]) || key) : ((other && other[key]) || EN[key] || key);
    const b = aiEl("button", null, s);
    b.type = "button";
    b.addEventListener("click", () => aiSend(s, "ui"));
    box.appendChild(b);
  }
  aiScroll();  // the chips change the log's height: keep the latest card (and its buttons) in view
}

async function aiRestoreBadge() {
  const status = ai.status || await getJSON("/assistant/status").catch(() => null);
  ai.status = status;
  const badge = document.getElementById("ai-backend");
  if (status && status.ok) {
    // every engine has its badge here (the LiteLLM one used to depend on assistant_settings.js
    // having loaded first, so the badge could wrongly read "offline" while LiteLLM was answering)
    const kind = ["claude", "litellm"].includes(status.backend) ? status.backend : "offline";
    badge.textContent = tr("ai.badge." + kind, { model: status.model || "?" });
    badge.classList.toggle("offline", kind === "offline");
    badge.title = tr("ai.badge." + kind + ".tip") + (status.warning ? " — " + status.warning : "");
  }
  if (document.getElementById("ai-suggestions")) aiSuggestions();  // chip language depends on the engine
}

async function aiRestore() {
  await aiRestoreBadge();
  const sid = aiStore(true);
  if (sid) {
    const r = await getJSON(`/assistant/sessions/${sid}`).catch(() => null);
    if (r && r.ok) {
      ai.session = r.session;
      const decided = {};
      for (const m of r.transcript) if (m.role === "event") decided[m.content.command_id] = m.content;
      for (const m of r.transcript) {
        if (m.role === "user_text") aiAddUser(m.content.text, m.content.attachments);
        else if (m.role === "turn") aiRenderTurn(m.content);
      }
      document.querySelectorAll(".ai-proposal").forEach((card) => {
        const d = decided[card.dataset.command];
        if (d) aiMarkDecided(card, d.approved && d.ok ? tr("ai.applied") : tr("ai.rejectedOrNot"));
      });
    } else {
      aiStore(false, null);
    }
  }
  if (!aiLog().children.length) {
    aiLog().appendChild(aiEl("div", "ai-msg bot ai-welcome", aiHost() && aiHost().welcome ? aiHost().welcome() : tr("ai.welcome")));
  }
  aiSuggestions();
}

// a host (EtapX Manage) shows the panel for one project: the conversation follows that project
async function aiUseProject(pid) {
  if (ai.session && pid && ai.session.project_id && ai.session.project_id !== pid) {
    ai.session = null;
    aiStore(false, null);
    aiLog().innerHTML = "";
    await aiRestore();
  } else {
    aiSuggestions();
  }
}
window.aiUseProject = aiUseProject;
window.aiEnsureSession = aiEnsureSession;
window.aiSend = aiSend;

// ---- wiring ----------------------------------------------------------------

(function installAssistant() {
  const originalSwitch = window.switchPanel;
  window.switchPanel = function (name) {
    originalSwitch(name);
    document.body.classList.toggle("ai-open", name === "assistant");
  };
  document.querySelectorAll(".panel-tab").forEach((btn) =>
    btn.addEventListener("click", () => document.body.classList.toggle("ai-open", btn.dataset.panel === "assistant")));

  document.getElementById("ai-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = document.getElementById("ai-input");
    const text = input.value;
    input.value = "";
    aiSend(text);
  });
  document.getElementById("ai-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      document.getElementById("ai-form").requestSubmit();
    }
  });
  document.getElementById("ai-new-session").addEventListener("click", () => {
    ai.session = null;
    aiStore(false, null);
    aiLog().innerHTML = "";
    aiRestore();
  });
  document.getElementById("btn-new-project").addEventListener("click", async () => {
    const title = window.prompt(tr("ai.newproject.prompt"), tr("ai.newproject.default"));
    if (!title || !title.trim()) return;
    const r = await postJSON("/projects", { new: { title: title.trim() } });
    if (r.project_id) {
      await refreshProjectList(r.project_id);
      setStatus(tr("ai.newproject.ok", { title: title.trim() }), "ok");
    } else {
      setStatus(tr("ai.newproject.err", { msg: ((r.errors || [{}])[0]).message || "" }), "error");
    }
  });
  if (typeof onLanguageChange === "function") {
    onLanguageChange(() => {
      aiSuggestions();
      const w = document.querySelector(".ai-welcome");
      if (w) w.textContent = aiHost() && aiHost().welcome ? aiHost().welcome() : tr("ai.welcome");
      aiRestoreBadge();
    });
  }
  aiRestore();
})();
