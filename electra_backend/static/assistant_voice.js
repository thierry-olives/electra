"use strict";
/* Electra — Agent 6: voice dictation for the assistant (Whisper).
 *
 * A 🎤 button next to "Envoyer", shown only when a Whisper server is
 * configured (Assistant IA ▸ ⚙ Réglages). Click to record, click again to
 * stop. The audio is converted in the page to 16 kHz mono WAV (accepted by
 * every Whisper server, including whisper.cpp without ffmpeg), sent to
 * POST /assistant/transcribe on THIS server, which forwards it to the
 * Whisper server with its token -- the token never reaches the browser.
 * The transcript is inserted in the message box, NOT sent: the person
 * reads and corrects it, then sends it (a mis-heard "KM1" must not become
 * a command on its own).
 */

(function assistantVoice() {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  if (typeof I18N !== "undefined") {
    Object.assign(I18N.fr, {
      "aiv.start": "Dicter", "aiv.stop": "Arrêter", "aiv.tip": "Dictée vocale (serveur Whisper) : cliquez, parlez, recliquez",
      "aiv.recording": "Enregistrement… {s} s — recliquez pour arrêter", "aiv.working": "Transcription en cours…",
      "aiv.denied": "Micro refusé ou indisponible : autorisez le micro pour cette page.",
      "aiv.unsupported": "Ce navigateur ne permet pas l'enregistrement audio.",
      "aiv.error": "Dictée impossible : {msg}", "aiv.empty": "Rien n'a été compris.",
      "aiv.done": "Texte dicté ajouté : relisez-le puis envoyez.",
    });
    Object.assign(I18N.en, {
      "aiv.start": "Dictate", "aiv.stop": "Stop", "aiv.tip": "Voice dictation (Whisper server): click, speak, click again",
      "aiv.recording": "Recording… {s} s — click again to stop", "aiv.working": "Transcribing…",
      "aiv.denied": "Microphone refused or unavailable: allow the microphone for this page.",
      "aiv.unsupported": "This browser cannot record audio.",
      "aiv.error": "Dictation failed: {msg}", "aiv.empty": "Nothing was understood.",
      "aiv.done": "Dictated text added: read it, then send.",
    });
  }

  const MAX_SECONDS = 120;
  const css = document.createElement("style");
  css.textContent = `
    #panel-assistant #ai-mic { border: 1px solid var(--line); background: var(--panel); color: var(--ink); border-radius: 6px; padding: 0 10px; cursor: pointer; font-size: 15px; }
    #panel-assistant #ai-mic.rec { background: var(--error); color: #fff; border-color: var(--error); animation: aivPulse 1s infinite; }
    #panel-assistant #ai-mic:disabled { opacity: .5; cursor: wait; }
    @keyframes aivPulse { 50% { opacity: .65; } }
    .aiv-status { font-size: 11px; color: var(--ink-soft); padding: 0 10px 4px; min-height: 0; }
    .aiv-status.ko { color: var(--error); }
  `;
  document.head.appendChild(css);

  const form = document.getElementById("ai-form");
  const send = document.getElementById("ai-send");
  if (!form || !send) return;
  const mic = document.createElement("button");
  mic.type = "button";
  mic.id = "ai-mic";
  mic.hidden = true;
  form.insertBefore(mic, send);
  const status = document.createElement("div");
  status.className = "aiv-status";
  form.after(status);

  const st = { recorder: null, chunks: [], stream: null, timer: null, started: 0 };

  function label() {
    const rec = !!st.recorder;
    mic.textContent = rec ? "■" : "🎤";
    mic.title = tr("aiv.tip");
    mic.setAttribute("aria-label", rec ? tr("aiv.stop") : tr("aiv.start"));
    mic.classList.toggle("rec", rec);
  }

  function say(text, ko) {
    status.textContent = text || "";
    status.classList.toggle("ko", !!ko);
  }

  async function refresh() {
    const r = await getJSON("/assistant/status").catch(() => null);
    mic.hidden = !(r && r.ok && r.whisper_configured);
  }
  window.aiVoiceRefresh = refresh;

  async function start() {
    if (!navigator.mediaDevices || !window.MediaRecorder) { say(tr("aiv.unsupported"), true); return; }
    try {
      st.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      say(tr("aiv.denied"), true);
      return;
    }
    st.chunks = [];
    st.recorder = new MediaRecorder(st.stream);
    st.recorder.ondataavailable = (e) => { if (e.data && e.data.size) st.chunks.push(e.data); };
    st.recorder.onstop = finish;
    st.recorder.start();
    st.started = Date.now();
    st.timer = setInterval(() => {
      const s = Math.round((Date.now() - st.started) / 1000);
      say(tr("aiv.recording", { s }));
      if (s >= MAX_SECONDS) stop();
    }, 250);
    label();
    say(tr("aiv.recording", { s: 0 }));
  }

  function stop() {
    if (st.recorder && st.recorder.state !== "inactive") st.recorder.stop();
    clearInterval(st.timer);
  }

  async function finish() {
    const blob = new Blob(st.chunks, { type: st.recorder ? st.recorder.mimeType : "audio/webm" });
    if (st.stream) st.stream.getTracks().forEach((tk) => tk.stop());
    st.recorder = null;
    st.stream = null;
    label();
    mic.disabled = true;
    say(tr("aiv.working"));
    try {
      const wav = await toWav16k(blob);
      const res = await fetch("/assistant/transcribe", { method: "POST", headers: { "Content-Type": "audio/wav" }, body: wav });
      const r = await res.json();
      if (!r.ok) { say(tr("aiv.error", { msg: ((r.errors || [{}])[0]).message || res.status }), true); return; }
      if (!r.text) { say(tr("aiv.empty"), true); return; }
      const input = document.getElementById("ai-input");
      input.value = (input.value.trim() ? input.value.trimEnd() + " " : "") + r.text;
      input.focus();
      say(tr("aiv.done"));
    } catch (e) {
      say(tr("aiv.error", { msg: e.message }), true);
    } finally {
      mic.disabled = false;
    }
  }

  // decode whatever the browser recorded (webm/opus, ogg, mp4) -> 16 kHz mono PCM16 WAV
  async function toWav16k(blob) {
    const buf = await blob.arrayBuffer();
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    const decoded = await ctx.decodeAudioData(buf);
    ctx.close();
    const rate = 16000;
    const off = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * rate)), rate);
    const src = off.createBufferSource();
    src.buffer = decoded;
    src.connect(off.destination);
    src.start();
    const pcm = (await off.startRendering()).getChannelData(0);
    const out = new DataView(new ArrayBuffer(44 + pcm.length * 2));
    const w = (o, str) => { for (let i = 0; i < str.length; i++) out.setUint8(o + i, str.charCodeAt(i)); };
    w(0, "RIFF"); out.setUint32(4, 36 + pcm.length * 2, true); w(8, "WAVE"); w(12, "fmt ");
    out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 1, true);
    out.setUint32(24, rate, true); out.setUint32(28, rate * 2, true); out.setUint16(32, 2, true); out.setUint16(34, 16, true);
    w(36, "data"); out.setUint32(40, pcm.length * 2, true);
    for (let i = 0; i < pcm.length; i++) {
      const v = Math.max(-1, Math.min(1, pcm[i]));
      out.setInt16(44 + i * 2, v < 0 ? v * 0x8000 : v * 0x7fff, true);
    }
    return new Blob([out.buffer], { type: "audio/wav" });
  }

  mic.addEventListener("click", () => (st.recorder ? stop() : start()));
  if (typeof onLanguageChange === "function") onLanguageChange(label);
  label();
  refresh();
})();
