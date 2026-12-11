"use strict";
/* Electra — title bar: brand ("etap" | "EtapX Schematic"), tagline, and three
 * actions: notifications, settings, identity.
 *
 * - Notifications: every status message the app shows (setStatus in app.js)
 *   is also recorded here; warnings and errors raise the unread badge.
 *   Session only (not persisted).
 * - Settings: opens the existing display-preferences menu (#btn-prefs).
 * - Identity: signed in (organisations, auth.js: window.ELECTRA_SESSION), the
 *   account's name and e-mail, its organisation (switch, when it has several),
 *   change of password, platform administration, sign-out. Without a session
 *   (server started with --no-auth): name + e-mail kept in this browser only
 *   (localStorage "electra.identity"). The avatar shows the initials;
 *   window.electraIdentity exposes the identity to other scripts.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const bar = document.getElementById("titlebar");
  if (!bar) return;
  const esc = (v) => String(v == null ? "" : v).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function popover(anchor, cls) {
    const p = document.createElement("div");
    p.className = "tbar-pop " + cls;
    p.hidden = true;
    anchor.after(p);
    p.addEventListener("click", (e) => e.stopPropagation());
    return p;
  }
  const pops = [];
  function toggle(p, show) {
    const open = show === undefined ? p.hidden : show;
    pops.forEach((x) => { if (x !== p) x.hidden = true; });
    p.hidden = !open;
    return open;
  }
  // a floating popover (notifications) stays open while one works elsewhere: × / Esc / its button
  document.addEventListener("click", () => pops.forEach((p) => { if (!p.classList.contains("tbar-float")) p.hidden = true; }));

  // Make a popover a window moved by its header and resized by its corner (like the
  // Annotations panel). Position and size: this browser's preference; double-click the header
  // to put it back under its button.
  function floating(p, anchor, key, size) {
    p.classList.add("tbar-float");
    let geo = null;
    try { geo = JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { geo = null; }
    const save = () => { try { localStorage.setItem(key, JSON.stringify(geo)); } catch (e) { /* session */ } };
    const home = () => {
      const r = anchor.getBoundingClientRect(), tb = bar.getBoundingClientRect();
      const w = Math.min(size.w, window.innerWidth - 16), h = Math.min(size.h, window.innerHeight - tb.bottom - 16);
      return { x: Math.min(window.innerWidth - w - 8, r.right + 8 - w), y: tb.bottom + 8, w, h };
    };
    function place() {
      const g = Object.assign(home(), geo || {});
      const W = window.innerWidth, H = window.innerHeight;
      g.w = Math.max(260, Math.min(g.w, W - 16));
      g.h = Math.max(160, Math.min(g.h, H - 16));
      g.x = Math.max(8, Math.min(g.x, W - g.w - 8));
      g.y = Math.max(8, Math.min(g.y, H - g.h - 8));
      Object.assign(p.style, { left: `${g.x}px`, top: `${g.y}px`, width: `${g.w}px`, height: `${g.h}px` });
    }
    let drag = null;
    p.addEventListener("pointerdown", (e) => {
      const head = e.target.closest(".tbar-pop-head");
      if (!head || e.button !== 0 || e.target.closest("button, input, a, label")) return;
      const r = p.getBoundingClientRect();
      drag = { dx: e.clientX - r.left, dy: e.clientY - r.top, id: e.pointerId };
      head.setPointerCapture(e.pointerId);
      p.classList.add("dragging");
      e.preventDefault();
    });
    p.addEventListener("pointermove", (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const r = p.getBoundingClientRect();
      p.style.left = `${Math.max(88 - r.width, Math.min(e.clientX - drag.dx, window.innerWidth - 80))}px`;
      p.style.top = `${Math.max(0, Math.min(e.clientY - drag.dy, window.innerHeight - 40))}px`;
    });
    const end = (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      drag = null;
      p.classList.remove("dragging");
      const r = p.getBoundingClientRect();
      geo = Object.assign({}, geo, { x: r.left, y: r.top });
      save();
      place();
    };
    p.addEventListener("pointerup", end);
    p.addEventListener("pointercancel", end);
    p.addEventListener("dblclick", (e) => {
      if (!e.target.closest(".tbar-pop-head") || e.target.closest("button, input, a, label")) return;
      geo = null;
      save();
      place();
    });
    if (typeof ResizeObserver === "function") {  // the corner grip (CSS resize)
      let tm;
      new ResizeObserver(() => {
        if (p.hidden || drag) return;
        clearTimeout(tm);
        tm = setTimeout(() => {
          const r = p.getBoundingClientRect();
          if (!r.width || !r.height) return;
          const cur = Object.assign(home(), geo || {});
          if (Math.abs(r.width - cur.w) < 2 && Math.abs(r.height - cur.h) < 2) return;
          geo = Object.assign({}, geo, { x: r.left, y: r.top, w: Math.round(r.width), h: Math.round(r.height) });
          save();
        }, 200);
      }).observe(p);
    }
    window.addEventListener("resize", () => { if (!p.hidden) place(); });
    return place;
  }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") pops.forEach((p) => { p.hidden = true; }); });

  // ---- notifications ------------------------------------------------------------
  const notifBtn = document.getElementById("tbar-notif");
  const badge = notifBtn && notifBtn.querySelector(".tbar-badge");
  const notifs = [];
  let unread = 0;
  const notifPop = notifBtn ? popover(notifBtn, "tbar-notif-pop") : null;
  if (notifPop) pops.push(notifPop);
  const placeNotif = notifPop ? floating(notifPop, notifBtn, "electra.notif.pop", { w: 340, h: 420 }) : null;

  function paintBadge() {
    if (!badge) return;
    badge.hidden = unread === 0;
    badge.textContent = unread > 9 ? "9+" : String(unread);
  }
  function renderNotifs() {
    if (!notifPop) return;
    const locale = typeof currentLocale === "function" ? currentLocale() : undefined;
    notifPop.innerHTML = `<div class="tbar-pop-head"><strong>${esc(tr("tbar.notif.title"))}</strong>
        <span class="tbar-pop-actions">
          <button type="button" data-act="read">${esc(tr("tbar.notif.readall"))}</button>
          <button type="button" data-act="clear">${esc(tr("tbar.notif.clear"))}</button>
          <button type="button" class="tbar-pop-x" data-act="close" title="${esc(tr("tbar.notif.close"))}">×</button>
        </span></div>` +
      (notifs.length
        ? `<ul class="tbar-notif-list">${notifs.map((n, i) => `<li class="k-${esc(n.kind || "info")}${n.read ? "" : " unread"}${n.action ? " act" : ""}"${n.action ? ` data-ni="${i}" tabindex="0"` : ""}>
            <span class="tbar-dot"></span><span class="tbar-msg">${esc(n.message)}</span>
            <time>${esc(n.at.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" }))}</time></li>`).join("")}</ul>`
        : `<p class="tbar-empty">${esc(tr("tbar.notif.empty"))}</p>`);
    notifPop.querySelector('[data-act="read"]').onclick = () => { notifs.forEach((n) => { n.read = true; }); unread = 0; paintBadge(); renderNotifs(); };
    notifPop.querySelector('[data-act="clear"]').onclick = () => { notifs.length = 0; unread = 0; paintBadge(); renderNotifs(); };
    notifPop.querySelector('[data-act="close"]').onclick = () => { notifPop.hidden = true; };
    notifPop.querySelectorAll("[data-ni]").forEach((li) => {  // a notification that opens something (a shared project)
      const go = () => { const n = notifs[+li.dataset.ni]; if (n && n.action) { notifPop.hidden = true; n.action(); } };
      li.onclick = go;
      li.onkeydown = (e) => { if (e.key === "Enter") go(); };
    });
    notifPop.querySelector(".tbar-pop-head").title = tr("tbar.notif.move");
  }
  function addNotif(message, kind, action) {
    if (!message) return;
    const last = notifs[0];
    if (last && last.message === message && Date.now() - last.at < 2000) return;  // same message repeated
    const important = kind === "error" || kind === "warn" || !!action;
    notifs.unshift({ message: String(message), kind: kind || "info", at: new Date(), read: !important, action: typeof action === "function" ? action : null });
    if (notifs.length > 50) notifs.pop();
    if (important) unread++;
    paintBadge();
    if (notifPop && !notifPop.hidden) renderNotifs();
  }
  if (typeof window.setStatus === "function") {
    const original = window.setStatus;
    window.setStatus = function (message, kind) {
      original(message, kind);
      // skip transient drag/zoom feedback (no kind) unless it is an error/warning
      if (kind) addNotif(message, kind);
    };
  }
  if (notifBtn) {
    notifBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (toggle(notifPop)) {
        placeNotif();
        renderNotifs();
        notifs.forEach((n) => { n.read = true; });
        unread = 0;
        paintBadge();
      }
    });
  }
  window.electraNotify = addNotif;

  // ---- settings: the display-preferences menu -----------------------------------
  const setBtn = document.getElementById("tbar-settings");
  const prefsBtn = document.getElementById("btn-prefs");
  const prefsMenu = document.getElementById("prefs-menu");
  if (setBtn && prefsBtn) {
    // the menu lives in the title bar (always visible), not in the toolbar,
    // which other modules (EtapX Catalog) hide; i18n.js still opens/closes it
    // through #btn-prefs
    if (prefsMenu) {
      setBtn.after(prefsMenu);
      prefsMenu.classList.add("tbar-prefs");
      setBtn.setAttribute("aria-haspopup", "true");
      new MutationObserver(() => {
        setBtn.setAttribute("aria-expanded", String(!prefsMenu.hidden));
        setBtn.classList.toggle("open", !prefsMenu.hidden);
      }).observe(prefsMenu, { attributes: true, attributeFilter: ["hidden"] });
    }
    setBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      pops.forEach((p) => { p.hidden = true; });
      document.querySelectorAll(".tbar-pop").forEach((p) => { p.hidden = true; });
      prefsBtn.click();
    });
  }

  // ---- identity -------------------------------------------------------------------
  const KEY = "electra.identity";
  let identity = { name: "", email: "" };
  try { identity = Object.assign(identity, JSON.parse(localStorage.getItem(KEY) || "{}")); } catch (e) { /* default */ }
  // stored by hand or by an older version: keep two plain strings
  identity = { name: typeof identity.name === "string" ? identity.name : "", email: typeof identity.email === "string" ? identity.email : "" };
  // signed in (organisations): the account is the identity, not what this browser remembers
  const SESSION = window.ELECTRA_SESSION || null;
  if (SESSION) identity = { name: SESSION.user.name || SESSION.user.email, email: SESSION.user.email };
  const ACC = {
    fr: { shared: "Partagés avec moi", guest: "Invité", sharedBy: "partagé par {org}", leave: "Revenir à mon organisation", r_viewer: "lecteur", r_commenter: "commentateur", r_contributor: "contributeur", r_editor: "éditeur",
      org: "Organisation", role_admin: "administrateur", role_member: "membre", switchTo: "Changer d'organisation", platform: "Administration de la plateforme",
      pwd: "Changer le mot de passe", pwdOld: "Mot de passe actuel", pwdNew: "Nouveau mot de passe (8 caractères au moins)", pwdOk: "Mot de passe changé.", logout: "Se déconnecter", ok: "Valider" },
    en: { shared: "Shared with me", guest: "Guest", sharedBy: "shared by {org}", leave: "Back to my organisation", r_viewer: "viewer", r_commenter: "commenter", r_contributor: "contributor", r_editor: "editor",
      org: "Organisation", role_admin: "administrator", role_member: "member", switchTo: "Switch organisation", platform: "Platform administration",
      pwd: "Change password", pwdOld: "Current password", pwdNew: "New password (8 characters at least)", pwdOk: "Password changed.", logout: "Sign out", ok: "OK" },
    de: { shared: "Mit mir geteilt", guest: "Gast", sharedBy: "geteilt von {org}", leave: "Zurück zu meiner Organisation", r_viewer: "Leser", r_commenter: "Kommentator", r_contributor: "Mitwirkender", r_editor: "Bearbeiter",
      org: "Organisation", role_admin: "Administrator", role_member: "Mitglied", switchTo: "Organisation wechseln", platform: "Plattform-Verwaltung",
      pwd: "Passwort ändern", pwdOld: "Aktuelles Passwort", pwdNew: "Neues Passwort (mindestens 8 Zeichen)", pwdOk: "Passwort geändert.", logout: "Abmelden", ok: "OK" },
    es: { shared: "Compartidos conmigo", guest: "Invitado", sharedBy: "compartido por {org}", leave: "Volver a mi organización", r_viewer: "lector", r_commenter: "comentarista", r_contributor: "colaborador", r_editor: "editor",
      org: "Organización", role_admin: "administrador", role_member: "miembro", switchTo: "Cambiar de organización", platform: "Administración de la plataforma",
      pwd: "Cambiar la contraseña", pwdOld: "Contraseña actual", pwdNew: "Nueva contraseña (8 caracteres como mínimo)", pwdOk: "Contraseña cambiada.", logout: "Cerrar sesión", ok: "Aceptar" },
    it: { shared: "Condivisi con me", guest: "Ospite", sharedBy: "condiviso da {org}", leave: "Torna alla mia organizzazione", r_viewer: "lettore", r_commenter: "commentatore", r_contributor: "collaboratore", r_editor: "editor",
      org: "Organizzazione", role_admin: "amministratore", role_member: "membro", switchTo: "Cambia organizzazione", platform: "Amministrazione della piattaforma",
      pwd: "Cambia password", pwdOld: "Password attuale", pwdNew: "Nuova password (almeno 8 caratteri)", pwdOk: "Password cambiata.", logout: "Esci", ok: "OK" },
    ja: { shared: "共有されたプロジェクト", guest: "ゲスト", sharedBy: "{org} が共有", leave: "自分の組織に戻る", r_viewer: "閲覧者", r_commenter: "コメント者", r_contributor: "貢献者", r_editor: "編集者",
      org: "組織", role_admin: "管理者", role_member: "メンバー", switchTo: "組織を切り替え", platform: "プラットフォーム管理",
      pwd: "パスワードを変更", pwdOld: "現在のパスワード", pwdNew: "新しいパスワード（8 文字以上）", pwdOk: "パスワードを変更しました。", logout: "サインアウト", ok: "OK" },
    zh: { shared: "与我共享", guest: "访客", sharedBy: "由 {org} 共享", leave: "返回我的组织", r_viewer: "查看者", r_commenter: "评论者", r_contributor: "贡献者", r_editor: "编辑者",
      org: "组织", role_admin: "管理员", role_member: "成员", switchTo: "切换组织", platform: "平台管理",
      pwd: "修改密码", pwdOld: "当前密码", pwdNew: "新密码（至少 8 个字符）", pwdOk: "密码已修改。", logout: "退出登录", ok: "确定" },
  };
  for (const [l, txt] of Object.entries({"fr": "{org} a partagé avec vous le projet « {p} » ({r}). Cliquez pour l'ouvrir.", "en": "{org} shared the project “{p}” with you ({r}). Click to open it.", "de": "{org} hat das Projekt „{p}“ mit Ihnen geteilt ({r}). Klicken zum Öffnen.", "es": "{org} ha compartido con usted el proyecto «{p}» ({r}). Haga clic para abrirlo.", "it": "{org} ha condiviso con te il progetto «{p}» ({r}). Fai clic per aprirlo.", "ja": "{org} がプロジェクト「{p}」を共有しました（{r}）。クリックして開きます。", "zh": "{org} 与您共享了项目“{p}”（{r}）。点击打开。"})) if (ACC[l]) ACC[l].newShare = txt;
  // collaborative space (feedback.html): link of the account menu, notifications of my requests
  for (const [l, txt] of Object.entries({"fr": {"fb": "Demander une évolution, signaler un problème, partager votre vision", "fbTip": "Espace collaboratif : vos demandes, les demandes publiques des autres utilisateurs, les votes", "fbState": "Votre demande #{n} « {t} » est passée à l'état : {s}. Cliquez pour l'ouvrir.", "fbComment": "Nouveau commentaire sur votre demande #{n} « {t} ». Cliquez pour l'ouvrir.", "st_submitted": "Soumise", "st_under_review": "En analyse", "st_accepted": "Acceptée", "st_in_progress": "En cours", "st_done": "Livrée", "st_rejected": "Refusée", "st_duplicate": "Doublon", "st_withdrawn": "Retirée"}, "en": {"fb": "Request an improvement, report an issue, share your vision", "fbTip": "Collaborative space: your requests, the public requests of other users, votes", "fbState": "Your request #{n} “{t}” moved to: {s}. Click to open it.", "fbComment": "New comment on your request #{n} “{t}”. Click to open it.", "st_submitted": "Submitted", "st_under_review": "Under review", "st_accepted": "Accepted", "st_in_progress": "In progress", "st_done": "Delivered", "st_rejected": "Rejected", "st_duplicate": "Duplicate", "st_withdrawn": "Withdrawn"}, "de": {"fb": "Verbesserung anfragen, Problem melden, Ihre Vision teilen", "fbTip": "Gemeinsamer Bereich: Ihre Anfragen, öffentliche Anfragen anderer Benutzer, Abstimmungen", "fbState": "Ihre Anfrage #{n} „{t}“ hat den Status: {s}. Klicken zum Öffnen.", "fbComment": "Neuer Kommentar zu Ihrer Anfrage #{n} „{t}“. Klicken zum Öffnen.", "st_submitted": "Eingereicht", "st_under_review": "In Prüfung", "st_accepted": "Angenommen", "st_in_progress": "In Arbeit", "st_done": "Geliefert", "st_rejected": "Abgelehnt", "st_duplicate": "Duplikat", "st_withdrawn": "Zurückgezogen"}, "es": {"fb": "Solicitar una mejora, informar de un problema, compartir su visión", "fbTip": "Espacio colaborativo: sus solicitudes, las solicitudes públicas de otros usuarios, los votos", "fbState": "Su solicitud #{n} «{t}» ha pasado a: {s}. Haga clic para abrirla.", "fbComment": "Nuevo comentario en su solicitud #{n} «{t}». Haga clic para abrirla.", "st_submitted": "Enviada", "st_under_review": "En análisis", "st_accepted": "Aceptada", "st_in_progress": "En curso", "st_done": "Entregada", "st_rejected": "Rechazada", "st_duplicate": "Duplicada", "st_withdrawn": "Retirada"}, "it": {"fb": "Richiedere un miglioramento, segnalare un problema, condividere la tua visione", "fbTip": "Spazio collaborativo: le tue richieste, quelle pubbliche degli altri utenti, i voti", "fbState": "La tua richiesta #{n} «{t}» è passata a: {s}. Fai clic per aprirla.", "fbComment": "Nuovo commento sulla tua richiesta #{n} «{t}». Fai clic per aprirla.", "st_submitted": "Inviata", "st_under_review": "In analisi", "st_accepted": "Accettata", "st_in_progress": "In corso", "st_done": "Consegnata", "st_rejected": "Rifiutata", "st_duplicate": "Duplicato", "st_withdrawn": "Ritirata"}, "ja": {"fb": "改善を要望・問題を報告・ビジョンを共有", "fbTip": "共同スペース：自分の要望、他のユーザーの公開要望、投票", "fbState": "要望 #{n}「{t}」の状態が変わりました：{s}。クリックして開きます。", "fbComment": "要望 #{n}「{t}」に新しいコメントがあります。クリックして開きます。", "st_submitted": "提出済み", "st_under_review": "検討中", "st_accepted": "承認済み", "st_in_progress": "対応中", "st_done": "提供済み", "st_rejected": "却下", "st_duplicate": "重複", "st_withdrawn": "取り下げ"}, "zh": {"fb": "提出改进需求、报告问题、分享您的愿景", "fbTip": "协作空间：您的需求、其他用户的公开需求、投票", "fbState": "您的需求 #{n}“{t}”已变为：{s}。点击打开。", "fbComment": "您的需求 #{n}“{t}”有新评论。点击打开。", "st_submitted": "已提交", "st_under_review": "分析中", "st_accepted": "已接受", "st_in_progress": "进行中", "st_done": "已交付", "st_rejected": "已拒绝", "st_duplicate": "重复", "st_withdrawn": "已撤回"}})) if (ACC[l]) Object.assign(ACC[l], txt);
  // self-service (tenancy.py): the members of my organisation, the trial
  for (const [l, txt] of Object.entries({"fr": {"orgMembers": "Membres de l'organisation", "trialLeft": "Essai · {n} j", "trialEnded": "Essai terminé", "trialTip": "Période d'essai : {n} jour(s) restant(s). Cliquez pour voir la formule et inviter vos collègues.", "trialEndedTip": "Période d'essai terminée : vos données restent consultables mais ne peuvent plus être modifiées. Contactez ETAP pour vous abonner."}, "en": {"orgMembers": "Organisation members", "trialLeft": "Trial · {n} d", "trialEnded": "Trial ended", "trialTip": "Trial: {n} day(s) left. Click to see the plan and invite your colleagues.", "trialEndedTip": "Trial ended: your data stays readable but can no longer be changed. Contact ETAP to subscribe."}, "de": {"orgMembers": "Mitglieder der Organisation", "trialLeft": "Test · {n} T", "trialEnded": "Test beendet", "trialTip": "Testphase: noch {n} Tag(e). Klicken, um den Tarif zu sehen und Kollegen einzuladen.", "trialEndedTip": "Testphase beendet: Ihre Daten bleiben lesbar, können aber nicht mehr geändert werden. Wenden Sie sich für ein Abonnement an ETAP."}, "es": {"orgMembers": "Miembros de la organización", "trialLeft": "Prueba · {n} d", "trialEnded": "Prueba terminada", "trialTip": "Prueba: quedan {n} día(s). Haga clic para ver el plan e invitar a sus colegas.", "trialEndedTip": "Prueba terminada: sus datos siguen consultables pero ya no se pueden modificar. Contacte con ETAP para suscribirse."}, "it": {"orgMembers": "Membri dell'organizzazione", "trialLeft": "Prova · {n} g", "trialEnded": "Prova terminata", "trialTip": "Prova: {n} giorno/i rimanenti. Fai clic per vedere il piano e invitare i colleghi.", "trialEndedTip": "Prova terminata: i dati restano consultabili ma non più modificabili. Contatta ETAP per abbonarti."}, "ja": {"orgMembers": "組織のメンバー", "trialLeft": "トライアル · 残り {n} 日", "trialEnded": "トライアル終了", "trialTip": "トライアル：残り {n} 日。クリックしてプランを確認し、同僚を招待できます。", "trialEndedTip": "トライアル終了：データは閲覧できますが変更できません。契約は ETAP にお問い合わせください。"}, "zh": {"orgMembers": "组织成员", "trialLeft": "试用 · 剩 {n} 天", "trialEnded": "试用已结束", "trialTip": "试用：剩余 {n} 天。点击查看方案并邀请同事。", "trialEndedTip": "试用已结束：数据仍可查看但不能再修改。请联系 ETAP 订阅。"}})) if (ACC[l]) Object.assign(ACC[l], txt);
  const acc = (k, p) => { const l = (typeof PREFS !== "undefined" && PREFS.lang) || "fr"; let s = (ACC[l] || ACC.en)[k] || ACC.en[k] || k;
    if (p) s = s.replace(/\{(\w+)\}/g, (m, n) => (p[n] == null ? m : p[n])); return s; };
  // projects newly shared with me (by another organisation): one notification each — a click opens it in
  // EtapX Manage — then marked as seen on the server (every 2 minutes while the page is visible)
  if (SESSION && !SESSION.guest) {
    const openShared = (pid) => async () => {
      try { if (window.electraSetModule) await window.electraSetModule("manage"); if (window.electraManage) await window.electraManage.openSheet(pid); } catch (e) { /* revoked meanwhile */ }
    };
    const checkShares = async () => {
      if (document.hidden) return;
      try {
        const r = await fetch("/auth/shares");
        if (!r.ok) return;
        const fresh = ((await r.json()).shared || []).filter((x) => x.new);
        if (!fresh.length) return;
        fresh.forEach((x) => addNotif(acc("newShare", { org: x.org.name, p: x.project_title || x.project_id, r: acc("r_" + x.role) }), "info", openShared(x.project_id)));
        await fetch("/auth/shares/seen", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ ids: fresh.map((x) => x.id) }) });
        if (window.electraManage && window.electraManage.reload) window.electraManage.reload();  // the list shows them now
      } catch (e) { /* next time */ }
    };
    const css = document.createElement("style");
    css.textContent = ".tbar-notif-list li.act { cursor: pointer; } .tbar-notif-list li.act:hover .tbar-msg, .tbar-notif-list li.act:focus .tbar-msg { text-decoration: underline; }";
    document.head.appendChild(css);
    setTimeout(checkShares, 1500);
    setInterval(checkShares, 120000);
  }
  // my requests of the collaborative space moved (state, comment) by someone else: one notification each
  if (SESSION) {
    const FKEY = "electra.feedback.seen." + SESSION.user.id;
    let since = 0;
    try { since = +localStorage.getItem(FKEY) || 0; } catch (e) { since = 0; }
    if (!since) { since = Date.now() / 1000; try { localStorage.setItem(FKEY, String(since)); } catch (e) { /* session */ } }
    const checkRequests = async () => {
      if (document.hidden) return;
      try {
        const r = await fetch("/feedback/updates?since=" + encodeURIComponent(since));
        if (!r.ok) return;
        const ups = (await r.json()).updates || [];
        ups.forEach((u) => {
          const open = () => location.assign("/feedback.html#req=" + u.id);  // same tab (« ← Back to EtapX » returns)
          addNotif(u.action === "transition" ? acc("fbState", { n: u.number, t: u.title, s: acc("st_" + u.to) }) : acc("fbComment", { n: u.number, t: u.title }), "info", open);
          since = Math.max(since, u.at);
        });
        if (ups.length) try { localStorage.setItem(FKEY, String(since)); } catch (e) { /* session */ }
      } catch (e) { /* next time */ }
    };
    setTimeout(checkRequests, 2500);
    setInterval(checkRequests, 120000);
  }
  const idBtn = document.getElementById("tbar-identity");
  const idPop = idBtn ? popover(idBtn, "tbar-id-pop") : null;
  if (idPop) pops.push(idPop);
  const initials = (name) => name.trim().split(/[\s.\-_]+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

  function paintAvatar() {
    if (!idBtn) return;
    const ini = initials(identity.name || "");
    idBtn.innerHTML = ini ? esc(ini)
      : '<svg viewBox="0 0 24 24"><circle cx="12" cy="9" r="4"/><path d="M4.5 20c1.2-3.6 4.2-5.5 7.5-5.5s6.3 1.9 7.5 5.5"/></svg>';
    idBtn.classList.toggle("has-initials", !!ini);
    idBtn.title = identity.name ? `${identity.name}${identity.email ? " · " + identity.email : ""}${SESSION ? " — " + SESSION.org.name : ""}` : tr("tbar.identity.tip");
  }
  // the organisation of the session, next to the avatar
  let orgChip = null;
  if (SESSION && idBtn) {
    orgChip = document.createElement("button");
    orgChip.type = "button";
    orgChip.className = "tbar-org";
    orgChip.textContent = SESSION.guest ? `${acc("guest")} · ${SESSION.org.name}` : SESSION.org.name;
    if (SESSION.guest) orgChip.classList.add("guest");
    idBtn.before(orgChip);
    orgChip.addEventListener("click", (e) => { e.stopPropagation(); idBtn.click(); });
    // a trial organisation: the days left (or « ended »: read-only), next to its name; a click opens its page
    const pl = SESSION.guest ? null : SESSION.org;
    if (pl && pl.plan === "trial") {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "tbar-trial" + (pl.read_only ? " ended" : "");
      chip.textContent = pl.read_only ? acc("trialEnded") : acc("trialLeft", { n: pl.trial_days_left });
      chip.title = pl.read_only ? acc("trialEndedTip") : acc("trialTip", { n: pl.trial_days_left });
      chip.addEventListener("click", (e) => { e.stopPropagation(); location.assign("/org.html"); });
      orgChip.before(chip);
    }
    const st = document.createElement("style");
    st.textContent = `.tbar-org { max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; margin-right: 8px; padding: 3px 10px;
        border-radius: 999px; border: 1px solid var(--line, #d9e0e8); background: transparent; color: inherit; font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; }
      .tbar-org:hover { border-color: var(--accent, #1a56db); }
      .tbar-trial { margin-right: 6px; padding: 3px 9px; border-radius: 999px; border: 1px solid #d97706; background: color-mix(in srgb, #d97706 10%, transparent);
        color: #b45309; font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; white-space: nowrap; }
      .tbar-trial.ended { border-color: #c0392b; color: #c0392b; background: color-mix(in srgb, #c0392b 10%, transparent); }
      .tbar-org.guest { border-color: #d97706; color: #b45309; background: color-mix(in srgb, #d97706 10%, transparent); }
      .tbar-acc .shr { display: flex; flex-direction: column; gap: 2px; max-height: 200px; overflow: auto; }
      .tbar-acc .shr button { text-align: left; border: 1px solid var(--line, #d9e0e8); border-radius: 6px; background: none; padding: 5px 8px; cursor: pointer; color: inherit; font: inherit; }
      .tbar-acc .shr button:hover, .tbar-acc .shr button.on { border-color: var(--accent, #1a56db); }
      .tbar-acc .shr small { display: block; color: var(--ink-soft, #5f6b78); font-size: 11.5px; }
      .tbar-acc { display: flex; flex-direction: column; gap: 8px; min-width: 260px; }
      .tbar-acc .who b { display: block; } .tbar-acc .who small, .tbar-acc .lbl { color: var(--ink-soft, #5f6b78); font-size: 12px; }
      .tbar-acc select, .tbar-acc input { width: 100%; }
      .tbar-acc .lnk { text-align: left; border: 0; background: none; padding: 4px 0; color: var(--accent, #1a56db); cursor: pointer; font: inherit; }
      .tbar-acc .msg { font-size: 12px; margin: 0; } .tbar-acc .msg.err { color: var(--error, #c0392b); }
      .tbar-acc hr { border: 0; border-top: 1px solid var(--line, #d9e0e8); margin: 2px 0; width: 100%; }`;
    document.head.appendChild(st);
  }
  function renderAccount() {
    const S = SESSION, orgs = S.orgs || [];
    idPop.innerHTML = `<div class="tbar-acc">
      <div class="who"><b>${esc(S.user.name || S.user.email)}</b><small>${esc(S.user.email)}</small></div>
      ${S.guest ? `<div><span class="lbl">${esc(acc("guest"))} · ${esc(acc("r_" + S.guest.role))}</span><div><b>${esc(S.guest.project_title || S.guest.project_id)}</b>
          <small class="lbl">${esc(acc("sharedBy", { org: S.org.name }))}</small></div></div>
        ${orgs.length ? `<button type="button" class="lnk" id="tbar-acc-leave">${esc(acc("leave"))}</button>` : ""}`
      : `<div><span class="lbl">${esc(acc("org"))}</span>${orgs.length > 1
        ? `<select id="tbar-acc-org" title="${esc(acc("switchTo"))}">${orgs.map((o) => `<option value="${esc(o.id)}"${o.id === S.org.id ? " selected" : ""}>${esc(o.name)} (${esc(acc("role_" + o.role))})</option>`).join("")}</select>`
        : `<div><b>${esc(S.org.name)}</b> <small class="lbl">${esc(acc("role_" + S.role))}</small></div>`}</div>`}
      ${S.guest && !orgs.length && (S.shared || []).length > 1 ? `<div><span class="lbl">${esc(acc("shared"))}</span><div class="shr">${S.shared.map((x) => `<button type="button" data-share="${esc(x.id)}" data-pid="${esc(x.project_id)}"
        class="${S.guest.share_id === x.id ? "on" : ""}">${esc(x.project_title || x.project_id)}<small>${esc(x.org.name)} · ${esc(acc("r_" + x.role))}</small></button>`).join("")}</div></div>` : ""}
      <hr>
      <button type="button" class="lnk" id="tbar-acc-fb" title="${esc(acc("fbTip"))}">${esc(acc("fb"))}</button>
      ${S.guest ? "" : `<button type="button" class="lnk" id="tbar-acc-members">${esc(acc("orgMembers"))}</button>`}
      ${S.user.platform_admin ? `<button type="button" class="lnk" id="tbar-acc-plat">${esc(acc("platform"))}</button>` : ""}
      <button type="button" class="lnk" id="tbar-acc-pwd">${esc(acc("pwd"))}</button>
      <div id="tbar-acc-pwdf" hidden><input type="password" id="tbar-acc-old" placeholder="${esc(acc("pwdOld"))}" autocomplete="current-password">
        <input type="password" id="tbar-acc-new" placeholder="${esc(acc("pwdNew"))}" autocomplete="new-password" style="margin-top:6px">
        <div class="tbar-pop-foot"><button type="button" class="primary" id="tbar-acc-pwdok">${esc(acc("ok"))}</button></div></div>
      <p class="msg" id="tbar-acc-msg"></p>
      <button type="button" class="lnk" id="tbar-acc-out">${esc(acc("logout"))}</button></div>`;
    const q = (s) => idPop.querySelector(s), say = (m, bad) => { q("#tbar-acc-msg").textContent = m; q("#tbar-acc-msg").className = "msg" + (bad ? " err" : ""); };
    if (q("#tbar-acc-leave")) q("#tbar-acc-leave").onclick = () => window.electraSession.leaveShare().catch((x) => say(x.message, true));
    // a shared project opens in EtapX Manage from my own session (listed there with my projects); a guest
    // session (an older way in) moves to that share instead
    idPop.querySelectorAll("[data-share]").forEach((b) => {
      b.onclick = async () => {
        if (S.guest || !window.electraSetModule || !window.electraManage) return window.electraSession.enterShare(b.dataset.share).catch((x) => say(x.message, true));
        idPop.hidden = true;
        try { await window.electraSetModule("manage"); await window.electraManage.openSheet(b.dataset.pid); } catch (x) { say(x.message, true); }
      };
    });
    if (q("#tbar-acc-org")) q("#tbar-acc-org").onchange = (e) => window.electraSession.switchOrg(e.target.value).catch((x) => say(x.message, true));
    q("#tbar-acc-fb").onclick = () => { idPop.hidden = true; location.assign("/feedback.html"); };  // same tab: no pile of EtapX tabs
    if (q("#tbar-acc-members")) q("#tbar-acc-members").onclick = () => location.assign("/org.html");  // same tab, « ← Back to EtapX » returns
    if (q("#tbar-acc-plat")) q("#tbar-acc-plat").onclick = () => location.assign("/platform.html");  // same tab, « ← Back to EtapX » returns
    q("#tbar-acc-pwd").onclick = () => { q("#tbar-acc-pwdf").hidden = !q("#tbar-acc-pwdf").hidden; if (!q("#tbar-acc-pwdf").hidden) q("#tbar-acc-old").focus(); };
    q("#tbar-acc-pwdok").onclick = async () => {
      try { await window.electraSession.changePassword(q("#tbar-acc-old").value, q("#tbar-acc-new").value); q("#tbar-acc-pwdf").hidden = true; say(acc("pwdOk")); }
      catch (x) { say(x.message, true); }
    };
    q("#tbar-acc-out").onclick = () => window.electraSession.logout();
  }
  function renderIdentity() {
    if (SESSION) return renderAccount();
    idPop.innerHTML = `<div class="tbar-pop-head"><strong>${esc(tr("tbar.identity.title"))}</strong></div>
      <label>${esc(tr("tbar.identity.name"))}<input type="text" id="tbar-id-name" value="${esc(identity.name)}" autocomplete="name"></label>
      <label>${esc(tr("tbar.identity.email"))}<input type="email" id="tbar-id-email" value="${esc(identity.email)}" autocomplete="email"></label>
      <p class="tbar-hint">${esc(tr("tbar.identity.hint"))}</p>
      <div class="tbar-pop-foot"><button type="button" class="primary" id="tbar-id-save">${esc(tr("tbar.identity.save"))}</button></div>`;
    const save = () => {
      identity = { name: idPop.querySelector("#tbar-id-name").value.trim(), email: idPop.querySelector("#tbar-id-email").value.trim() };
      try { localStorage.setItem(KEY, JSON.stringify(identity)); } catch (e) { /* this session only */ }
      paintAvatar();
      idPop.hidden = true;
    };
    idPop.querySelector("#tbar-id-save").onclick = save;
    idPop.querySelectorAll("input").forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") save(); }));
  }
  if (idBtn) {
    idBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (toggle(idPop)) { renderIdentity(); const f = idPop.querySelector("input, select, button"); if (f) f.focus(); }
    });
  }
  paintAvatar();
  window.electraIdentity = () => Object.assign({}, identity);

  if (typeof onLanguageChange === "function") {
    onLanguageChange(() => {
      paintAvatar();
      if (notifPop && !notifPop.hidden) renderNotifs();
      if (idPop && !idPop.hidden) renderIdentity();
    });
  }
})();

// ---- "Affichage du bandeau" in every module -----------------------------------------
// The toolbar display mode (text / icons + text / icons) is offered in the settings menu
// of every module, and applies to the action buttons of the other modules too (EtapX
// Manage "Nouveau projet" / "Importer" / "Colonnes", catalog "new function", insight
// "import"…): a button or label with an icon (direct <svg>) and a text element.
(function () {
  const row = document.getElementById("pref-toolbar") && document.getElementById("pref-toolbar").closest(".pref-row");
  if (row) row.classList.add("pref-row-toolbar");
  const css = document.createElement("style");
  css.textContent = `
body[data-module] .prefs-menu .pref-row.pref-row-toolbar { display: flex !important; }
html[data-toolbar="text"] .tbm-btn > svg { display: none !important; }
html[data-toolbar="icons"] .tbm-btn > .tbm-txt { display: none !important; }
html[data-toolbar="icons"] .tbm-btn { gap: 0; }`;
  document.head.appendChild(css);
  const SKIP = "#titlebar, #toolbar, body > main, .prefs-menu, .tbar-pop, li, [role=menu], table";
  function mark(root) {
    (root.querySelectorAll ? root : document).querySelectorAll("button, label").forEach((b) => {
      if (b.classList.contains("tbm-btn") || b.closest(SKIP)) return;
      const svg = [...b.children].some((c) => c.tagName.toLowerCase() === "svg");
      const txt = [...b.children].find((c) => !/^(svg|input|select|textarea)$/i.test(c.tagName) && c.textContent.trim());
      if (!svg || !txt) return;
      b.classList.add("tbm-btn");
      txt.classList.add("tbm-txt");
      if (!b.title) b.dataset.tbmTitle = "1";
    });
    // icons only: keep the label as tooltip (refreshed: the text follows the language)
    document.querySelectorAll(".tbm-btn[data-tbm-title]").forEach((b) => {
      const t = b.querySelector(".tbm-txt");
      const label = t ? t.textContent.trim() : "";
      if (label && b.title !== label) b.title = label;
    });
  }
  // modules re-render often (the 3D view updates its labels every frame): scan at most
  // every 250 ms
  let timer = null;
  new MutationObserver(() => {
    if (!timer) timer = setTimeout(() => { timer = null; mark(document); }, 250);
  }).observe(document.body, { childList: true, subtree: true });
  if (typeof onLanguageChange === "function") onLanguageChange(() => setTimeout(() => mark(document), 0));
  mark(document);
})();
