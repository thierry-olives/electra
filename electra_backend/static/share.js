"use strict";
/* EtapX organisations: share a project with accounts of OTHER organisations (tenancy.py, /shares).
 *
 * window.electraShare = {available(), open(projectId, title)}: the dialog of a project's shares —
 * who (an account of another organisation, by e-mail), role (viewer < commenter < contributor < editor),
 * with its sub-projects or not, until a date or not; change or revoke (the guest's session ends at once).
 * The project never leaves its organisation's database: the guest opens it from its account menu
 * (« Shared with me ») and reaches that project only. Opened from the EtapX Manage sheet (« Share »).
 */
(function () {
  const TXT = {
    fr: { btn: "Partager", tip: "Partager ce projet avec des utilisateurs d'autres organisations", title: "Partager « {p} »",
      help: "Le projet reste dans votre organisation. Les personnes invitées l'ouvrent avec leur propre compte, sans voir vos autres projets ni vos données. Révocable à tout moment.",
      email: "E-mail du compte invité", role: "Rôle", subs: "Avec les sous-projets", until: "Jusqu'au (facultatif)", add: "Partager", none: "Ce projet n'est partagé avec personne.",
      revoke: "Révoquer", revokeAsk: "Révoquer l'accès de {who} ? Sa session sur ce projet se termine immédiatement.", save: "Enregistrer", close: "Fermer",
      off: "Le partage avec d'autres organisations est désactivé pour votre organisation (Administration de la plateforme).", expired: "expiré", noLimit: "sans limite",
      r_viewer: "Lecteur — consulte", r_commenter: "Commentateur — + annotations", r_contributor: "Contributeur — + tâches, documents, états", r_editor: "Éditeur — + modifie le schéma",
      added: "Projet partagé avec {who}.", saved: "Partage modifié.", revoked: "Accès révoqué." },
    en: { btn: "Share", tip: "Share this project with users of other organisations", title: "Share “{p}”",
      help: "The project stays in your organisation. Invited people open it with their own account, without seeing your other projects or data. Revocable at any time.",
      email: "E-mail of the invited account", role: "Role", subs: "With its sub-projects", until: "Until (optional)", add: "Share", none: "This project is shared with nobody.",
      revoke: "Revoke", revokeAsk: "Revoke the access of {who}? Their session on this project ends at once.", save: "Save", close: "Close",
      off: "Sharing with other organisations is turned off for your organisation (Platform administration).", expired: "expired", noLimit: "no limit",
      r_viewer: "Viewer — reads", r_commenter: "Commenter — + annotations", r_contributor: "Contributor — + tasks, documents, states", r_editor: "Editor — + edits the schematic",
      added: "Project shared with {who}.", saved: "Share changed.", revoked: "Access revoked." },
    de: { btn: "Teilen", tip: "Dieses Projekt mit Benutzern anderer Organisationen teilen", title: "„{p}“ teilen",
      help: "Das Projekt bleibt in Ihrer Organisation. Eingeladene öffnen es mit ihrem eigenen Konto, ohne Ihre anderen Projekte oder Daten zu sehen. Jederzeit widerrufbar.",
      email: "E-Mail des eingeladenen Kontos", role: "Rolle", subs: "Mit Unterprojekten", until: "Bis (optional)", add: "Teilen", none: "Dieses Projekt ist mit niemandem geteilt.",
      revoke: "Widerrufen", revokeAsk: "Zugriff von {who} widerrufen? Die Sitzung auf diesem Projekt endet sofort.", save: "Speichern", close: "Schließen",
      off: "Das Teilen mit anderen Organisationen ist für Ihre Organisation deaktiviert (Plattform-Verwaltung).", expired: "abgelaufen", noLimit: "unbegrenzt",
      r_viewer: "Leser — liest", r_commenter: "Kommentator — + Anmerkungen", r_contributor: "Mitwirkender — + Aufgaben, Dokumente, Zustände", r_editor: "Bearbeiter — + ändert den Schaltplan",
      added: "Projekt mit {who} geteilt.", saved: "Freigabe geändert.", revoked: "Zugriff widerrufen." },
    es: { btn: "Compartir", tip: "Compartir este proyecto con usuarios de otras organizaciones", title: "Compartir «{p}»",
      help: "El proyecto permanece en su organización. Los invitados lo abren con su propia cuenta, sin ver sus otros proyectos ni datos. Revocable en cualquier momento.",
      email: "Correo de la cuenta invitada", role: "Rol", subs: "Con los subproyectos", until: "Hasta (opcional)", add: "Compartir", none: "Este proyecto no está compartido.",
      revoke: "Revocar", revokeAsk: "¿Revocar el acceso de {who}? Su sesión en este proyecto termina de inmediato.", save: "Guardar", close: "Cerrar",
      off: "Compartir con otras organizaciones está desactivado para su organización (Administración de la plataforma).", expired: "caducado", noLimit: "sin límite",
      r_viewer: "Lector — consulta", r_commenter: "Comentarista — + anotaciones", r_contributor: "Colaborador — + tareas, documentos, estados", r_editor: "Editor — + modifica el esquema",
      added: "Proyecto compartido con {who}.", saved: "Uso compartido modificado.", revoked: "Acceso revocado." },
    it: { btn: "Condividi", tip: "Condividi questo progetto con utenti di altre organizzazioni", title: "Condividi «{p}»",
      help: "Il progetto resta nella tua organizzazione. Gli invitati lo aprono con il proprio account, senza vedere gli altri progetti o dati. Revocabile in qualsiasi momento.",
      email: "E-mail dell'account invitato", role: "Ruolo", subs: "Con i sottoprogetti", until: "Fino al (facoltativo)", add: "Condividi", none: "Questo progetto non è condiviso.",
      revoke: "Revoca", revokeAsk: "Revocare l'accesso di {who}? La sua sessione su questo progetto termina subito.", save: "Salva", close: "Chiudi",
      off: "La condivisione con altre organizzazioni è disattivata per la tua organizzazione (Amministrazione della piattaforma).", expired: "scaduto", noLimit: "senza limite",
      r_viewer: "Lettore — consulta", r_commenter: "Commentatore — + annotazioni", r_contributor: "Collaboratore — + attività, documenti, stati", r_editor: "Editor — + modifica lo schema",
      added: "Progetto condiviso con {who}.", saved: "Condivisione modificata.", revoked: "Accesso revocato." },
    ja: { btn: "共有", tip: "このプロジェクトを他の組織のユーザーと共有", title: "「{p}」を共有",
      help: "プロジェクトはあなたの組織に残ります。招待された人は自分のアカウントで開き、他のプロジェクトやデータは見えません。いつでも取り消せます。",
      email: "招待するアカウントのメール", role: "役割", subs: "サブプロジェクトを含む", until: "期限（任意）", add: "共有", none: "このプロジェクトは誰とも共有されていません。",
      revoke: "取り消す", revokeAsk: "{who} のアクセスを取り消しますか？このプロジェクトのセッションは直ちに終了します。", save: "保存", close: "閉じる",
      off: "あなたの組織では他組織との共有が無効です（プラットフォーム管理）。", expired: "期限切れ", noLimit: "無期限",
      r_viewer: "閲覧者 — 閲覧", r_commenter: "コメント者 — + 注釈", r_contributor: "貢献者 — + タスク・文書・状態", r_editor: "編集者 — + 回路図を編集",
      added: "{who} と共有しました。", saved: "共有を変更しました。", revoked: "アクセスを取り消しました。" },
    zh: { btn: "共享", tip: "与其他组织的用户共享此项目", title: "共享“{p}”",
      help: "项目仍保留在您的组织中。受邀者使用自己的账户打开，看不到您的其他项目或数据。可随时撤销。",
      email: "受邀账户的电子邮件", role: "角色", subs: "包括子项目", until: "截止日期（可选）", add: "共享", none: "此项目未与任何人共享。",
      revoke: "撤销", revokeAsk: "撤销 {who} 的访问权限？其在此项目上的会话将立即结束。", save: "保存", close: "关闭",
      off: "您的组织已禁用与其他组织共享（平台管理）。", expired: "已过期", noLimit: "无期限",
      r_viewer: "查看者 — 浏览", r_commenter: "评论者 — + 批注", r_contributor: "贡献者 — + 任务、文档、状态", r_editor: "编辑者 — + 修改原理图",
      added: "已与 {who} 共享。", saved: "共享已修改。", revoked: "访问已撤销。" },
  };
  const TXT_INV = {"fr": {"pending": "invitation en attente", "invExpired": "invitation expirée", "resend": "Renvoyer l'invitation", "copy": "Copier le lien", "copied": "Lien copié.", "invMail": "Invitation envoyée par e-mail à {who}.", "invLink": "{who} n'a pas encore de compte : envoyez-lui ce lien d'invitation (valable 14 jours).", "invFail": "L'e-mail n'a pas pu être envoyé ({err}) : envoyez-lui ce lien (valable 14 jours).", "helpInv": "Une personne sans compte reçoit une invitation : elle crée son compte en ouvrant le lien."}, "en": {"pending": "invitation pending", "invExpired": "invitation expired", "resend": "Resend the invitation", "copy": "Copy the link", "copied": "Link copied.", "invMail": "Invitation e-mailed to {who}.", "invLink": "{who} has no account yet: send them this invitation link (valid 14 days).", "invFail": "The e-mail could not be sent ({err}): send them this link (valid 14 days).", "helpInv": "A person without an account gets an invitation: they create their account by opening the link."}, "de": {"pending": "Einladung ausstehend", "invExpired": "Einladung abgelaufen", "resend": "Einladung erneut senden", "copy": "Link kopieren", "copied": "Link kopiert.", "invMail": "Einladung per E-Mail an {who} gesendet.", "invLink": "{who} hat noch kein Konto: Senden Sie diesen Einladungslink (14 Tage gültig).", "invFail": "Die E-Mail konnte nicht gesendet werden ({err}): Senden Sie diesen Link (14 Tage gültig).", "helpInv": "Eine Person ohne Konto erhält eine Einladung: Sie legt ihr Konto über den Link an."}, "es": {"pending": "invitación pendiente", "invExpired": "invitación caducada", "resend": "Reenviar la invitación", "copy": "Copiar el enlace", "copied": "Enlace copiado.", "invMail": "Invitación enviada por correo a {who}.", "invLink": "{who} aún no tiene cuenta: envíele este enlace de invitación (válido 14 días).", "invFail": "No se pudo enviar el correo ({err}): envíele este enlace (válido 14 días).", "helpInv": "Una persona sin cuenta recibe una invitación: crea su cuenta abriendo el enlace."}, "it": {"pending": "invito in attesa", "invExpired": "invito scaduto", "resend": "Invia di nuovo l'invito", "copy": "Copia il link", "copied": "Link copiato.", "invMail": "Invito inviato per e-mail a {who}.", "invLink": "{who} non ha ancora un account: inviagli questo link di invito (valido 14 giorni).", "invFail": "Impossibile inviare l'e-mail ({err}): inviagli questo link (valido 14 giorni).", "helpInv": "Una persona senza account riceve un invito: crea il proprio account aprendo il link."}, "ja": {"pending": "招待保留中", "invExpired": "招待期限切れ", "resend": "招待を再送", "copy": "リンクをコピー", "copied": "リンクをコピーしました。", "invMail": "{who} に招待メールを送信しました。", "invLink": "{who} はまだアカウントがありません：この招待リンクを送ってください（14 日間有効）。", "invFail": "メールを送信できませんでした（{err}）：このリンクを送ってください（14 日間有効）。", "helpInv": "アカウントのない人には招待が届き、リンクを開いてアカウントを作成します。"}, "zh": {"pending": "邀请待接受", "invExpired": "邀请已过期", "resend": "重新发送邀请", "copy": "复制链接", "copied": "链接已复制。", "invMail": "已通过电子邮件向 {who} 发送邀请。", "invLink": "{who} 还没有账户：请将此邀请链接发给对方（14 天内有效）。", "invFail": "无法发送电子邮件（{err}）：请将此链接发给对方（14 天内有效）。", "helpInv": "没有账户的人会收到邀请：打开链接即可创建账户。"}};
  for (const [l, d] of Object.entries(TXT_INV)) Object.assign(TXT[l], d);
  const ROLES = ["viewer", "commenter", "contributor", "editor"];
  const lang = () => ((typeof PREFS !== "undefined" && TXT[PREFS.lang]) ? PREFS.lang : "fr");
  const T = (k, p) => { let s = (TXT[lang()] || TXT.en)[k] || TXT.en[k] || k; if (p) s = s.replace(/\{(\w+)\}/g, (m, n) => (p[n] == null ? m : p[n])); return s; };
  const h = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const day = (ts) => (ts ? new Date(ts * 1000).toISOString().slice(0, 10) : "");
  const toTs = (d) => (d ? Math.floor(new Date(d + "T23:59:59").getTime() / 1000) : null);
  async function api(method, url, body) {
    const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
    const j = await r.json().catch(() => ({}));
    if (!j.ok) throw new Error((j.errors && j.errors[0] && j.errors[0].message) || `HTTP ${r.status}`);
    return j;
  }
  const css = document.createElement("style");
  css.textContent = `
.shr-bd { position: fixed; inset: 0; z-index: 1300; display: flex; align-items: center; justify-content: center; padding: 16px; background: rgba(20,26,33,.38); }
.shr { width: min(800px, 100%); max-height: calc(100vh - 32px); overflow: auto; background: var(--panel, #fff); color: var(--ink, #1b2530); border: 1px solid var(--line, #dde3ea);
  border-radius: 12px; padding: 18px 20px; box-shadow: 0 18px 48px rgba(0,0,0,.25); font-size: 13px; }
.shr h3 { margin: 0 0 6px; font-size: 16px; } .shr .help { color: var(--ink-soft, #5f6b78); margin: 0 0 12px; }
.shr table { width: 100%; border-collapse: collapse; margin-bottom: 12px; }
.shr th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft, #5f6b78); padding: 5px 6px; border-bottom: 1px solid var(--line, #dde3ea); }
.shr td { padding: 5px 6px; border-bottom: 1px solid var(--line, #dde3ea); vertical-align: middle; }
.shr td small { display: block; color: var(--ink-soft, #5f6b78); }
.shr select, .shr input[type=email], .shr input[type=date] { padding: 5px 7px; border: 1px solid var(--line, #dde3ea); border-radius: 6px; background: var(--panel, #fff); color: inherit; font: inherit; }
.shr .add { display: grid; grid-template-columns: 1.4fr 1fr auto auto; gap: 8px; align-items: end; padding: 10px; border: 1px dashed var(--line, #dde3ea); border-radius: 8px; }
.shr .add label { display: flex; flex-direction: column; gap: 3px; font-size: 11.5px; color: var(--ink-soft, #5f6b78); }
.shr .add label.chk { flex-direction: row; align-items: center; gap: 5px; color: inherit; grid-column: 1 / -1; }
.shr .btn { padding: 6px 12px; border: 1px solid var(--line, #dde3ea); border-radius: 6px; background: var(--panel, #fff); color: inherit; cursor: pointer; font: inherit; }
.shr .btn.danger { color: var(--error, #c0392b); } .shr .primary { padding: 6px 14px; border: 0; border-radius: 6px; background: var(--accent, #1a56db); color: #fff; cursor: pointer; font: inherit; font-weight: 600; }
.shr .msg { margin: 10px 0 0; min-height: 1em; } .shr .msg.err { color: var(--error, #c0392b); } .shr .msg.ok { color: #1d7a45; }
.shr .foot { display: flex; justify-content: flex-end; margin-top: 12px; }
.shr .inv { margin: 10px 0 0; padding: 10px; border-radius: 8px; background: color-mix(in srgb, #7c3aed 8%, transparent); border: 1px solid color-mix(in srgb, #7c3aed 25%, transparent); }
.shr .inv p { margin: 0 0 6px; } .shr .inv .row { display: flex; gap: 6px; } .shr .inv input { flex: 1; min-width: 0; padding: 5px 7px; border: 1px solid var(--line, #dde3ea); border-radius: 6px; font: 12px ui-monospace, Consolas, monospace; background: var(--panel, #fff); color: inherit; }
.shr .tag { display: inline-block; margin-left: 4px; padding: 0 6px; border-radius: 999px; font-size: 11px; color: #7c3aed; background: color-mix(in srgb, #7c3aed 11%, transparent); }
.shr .warn { padding: 8px 10px; border-radius: 6px; background: color-mix(in srgb, #d97706 14%, transparent); color: #9a5b00; }
@media (max-width: 640px) { .shr .add { grid-template-columns: 1fr; } }`;
  document.head.appendChild(css);

  const available = () => !!(window.ELECTRA_SESSION && !window.ELECTRA_SESSION.guest && window.electraSession
    && ["write", "admin"].includes(window.electraSession.right("manage")));

  async function open(pid, title, opts) {
    const bd = document.createElement("div");
    bd.className = "shr-bd";
    bd.innerHTML = `<div class="shr" role="dialog" aria-modal="true"></div>`;
    document.body.appendChild(bd);
    const box = bd.firstElementChild;
    const close = () => { bd.remove(); if (opts && typeof opts.onClose === "function") opts.onClose(); };
    bd.addEventListener("pointerdown", (e) => { if (e.target === bd) close(); });
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
    let data = { shares: [], share_out: true }, note = null, invite = null;  // invite: {who, url, mailed, error}
    const roleOpts = (cur) => ROLES.map((r) => `<option value="${r}"${r === cur ? " selected" : ""}>${h(T("r_" + r))}</option>`).join("");
    async function load() { data = await api("GET", `/shares?project_id=${encodeURIComponent(pid)}`); draw(); }
    function draw() {
      box.innerHTML = `<h3>${h(T("title", { p: title || pid }))}</h3><p class="help">${h(T("help"))} ${h(T("helpInv"))}</p>
        ${data.share_out ? "" : `<p class="warn">${h(T("off"))}</p>`}
        ${data.shares.length ? `<table><thead><tr><th>${h(T("email"))}</th><th>${h(T("role"))}</th><th>${h(T("subs"))}</th><th>${h(T("until"))}</th><th></th></tr></thead><tbody>
          ${data.shares.map((s) => `<tr data-s="${h(s.id)}"><td>${h(s.grantee.name || s.grantee.email)}<small>${h(s.grantee.email)}${s.grantee.org ? " · " + h(s.grantee.org.name) : ""}${s.status === "expired" ? " · " + h(T("expired")) : ""}${s.status === "pending" || s.status === "invite_expired" ? ` <span class="tag">${h(T(s.status === "pending" ? "pending" : "invExpired"))}</span>` : ""}</small>${s.status === "pending" || s.status === "invite_expired" ? `<button type="button" class="btn" data-resend style="margin-top:4px;font-size:12px;padding:3px 8px">${h(T("resend"))}</button>` : ""}</td>
            <td><select data-f="role">${roleOpts(s.role)}</select></td><td><input type="checkbox" data-f="subs"${s.include_subprojects ? " checked" : ""}></td>
            <td><input type="date" data-f="until" value="${h(day(s.expires_at))}" title="${h(T("noLimit"))}"></td>
            <td><button type="button" class="btn danger" data-revoke>${h(T("revoke"))}</button></td></tr>`).join("")}</tbody></table>`
          : `<p class="help">${h(T("none"))}</p>`}
        ${data.share_out ? `<form class="add"><label>${h(T("email"))}<input type="email" id="shr-email" required autocomplete="off"></label>
          <label>${h(T("role"))}<select id="shr-role">${roleOpts("viewer")}</select></label>
          <label>${h(T("until"))}<input type="date" id="shr-until"></label>
          <button type="submit" class="primary">${h(T("add"))}</button>
          <label class="chk"><input type="checkbox" id="shr-subs" checked> ${h(T("subs"))}</label></form>` : ""}
        ${invite ? `<div class="inv"><p>${h(invite.mailed ? T("invMail", { who: invite.who }) : invite.error ? T("invFail", { err: invite.error }) : T("invLink", { who: invite.who }))}</p>
          <div class="row"><input type="text" readonly value="${h(invite.url)}" id="shr-inv-url"><button type="button" class="btn" data-copy>${h(T("copy"))}</button></div></div>` : ""}
        <p class="msg ${note && note.err ? "err" : "ok"}">${note ? h(note.text) : ""}</p>
        <div class="foot"><button type="button" class="btn" data-close>${h(T("close"))}</button></div>`;
      box.querySelector("[data-close]").onclick = close;
      const say = (text, err) => { note = { text, err }; const m = box.querySelector(".msg"); m.textContent = text; m.className = "msg " + (err ? "err" : "ok"); };
      const cp = box.querySelector("[data-copy]");
      if (cp) cp.onclick = async () => {
        const i = box.querySelector("#shr-inv-url");
        try { await navigator.clipboard.writeText(i.value); } catch (x) { i.select(); document.execCommand("copy"); }
        say(T("copied"));
      };
      const showInvite = (sh, who) => { invite = sh && sh.invite_url ? { who, url: sh.invite_url, mailed: sh.mailed, error: sh.mail_error } : null; };
      const form = box.querySelector("form.add");
      if (form) {
        form.onsubmit = async (e) => {
          e.preventDefault();
          const email = box.querySelector("#shr-email").value.trim();
          try {
            const r = await api("POST", "/shares", { project_id: pid, email, role: box.querySelector("#shr-role").value,
              include_subprojects: box.querySelector("#shr-subs").checked, expires_at: toTs(box.querySelector("#shr-until").value) });
            showInvite(r.share, email);
            note = { text: T("added", { who: email }) }; await load();
          } catch (x) { say(x.message, true); }
        };
        setTimeout(() => { const i = box.querySelector("#shr-email"); if (i) i.focus(); }, 0);
      }
      box.querySelectorAll("tr[data-s]").forEach((tr) => {
        const s = data.shares.find((x) => x.id === tr.dataset.s);
        const save = async () => {
          try {
            await api("POST", `/shares/${s.id}`, { role: tr.querySelector('[data-f="role"]').value, include_subprojects: tr.querySelector('[data-f="subs"]').checked,
              expires_at: toTs(tr.querySelector('[data-f="until"]').value) });
            note = { text: T("saved") }; await load();
          } catch (x) { say(x.message, true); }
        };
        tr.querySelectorAll("[data-f]").forEach((el) => { el.onchange = save; });
        const rs = tr.querySelector("[data-resend]");
        if (rs) rs.onclick = async () => {
          try { const r = await api("POST", `/shares/${s.id}/resend`); showInvite(r.share, s.grantee.email); note = null; await load(); } catch (x) { say(x.message, true); }
        };
        tr.querySelector("[data-revoke]").onclick = async () => {
          if (!window.confirm(T("revokeAsk", { who: s.grantee.email }))) return;
          try { await api("DELETE", `/shares/${s.id}`); note = { text: T("revoked") }; await load(); } catch (x) { say(x.message, true); }
        };
      });
    }
    try { await load(); } catch (x) { box.innerHTML = `<p class="msg err">${h(x.message)}</p><div class="foot"><button type="button" class="btn" data-close>${h(T("close"))}</button></div>`; box.querySelector("[data-close]").onclick = close; }
  }
  window.electraShare = { available, open, label: () => T("btn"), tip: () => T("tip") };
})();
