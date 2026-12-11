"use strict";
/* EtapX organisations: the session in the application (tenancy.py, /auth/*).
 *
 * Loaded in <head> right after i18n.js, before every other script:
 *  - reads the session (GET /auth/me, synchronous so that the title bar and the modules start with it);
 *    no session -> the sign-in page (/login.html?next=...); a server started with --no-auth has no
 *    /auth routes -> window.ELECTRA_SESSION = null and the application works as before;
 *  - window.ELECTRA_SESSION = {user: {id, email, name, platform_admin}, org: {id, code, name}, role, orgs,
 *    rights: {module: level}, shared: [projects shared with me], guest: null | {share_id, project_id, role}};
 *  - window.electraSession: {me(), switchOrg(id), logout(), changePassword(old, new), enterShare(id),
 *    leaveShare(), right(key)};
 *  - a request answered 401 (session expired, signed out elsewhere) -> back to the sign-in page.
 */
(function () {
  window.ELECTRA_SESSION = null;
  const toLogin = () => {
    const next = location.pathname + location.search + location.hash;
    location.replace("/login.html" + (next && next !== "/" ? "?next=" + encodeURIComponent(next) : ""));
  };
  try {
    const x = new XMLHttpRequest();
    x.open("GET", "/auth/me", false);
    x.send(null);
    if (x.status === 200) window.ELECTRA_SESSION = JSON.parse(x.responseText).me || null;
    else if (x.status === 401) { toLogin(); return; }
  } catch (e) { /* no server answer: the page shows its own errors */ }
  const me = window.ELECTRA_SESSION;
  if (!me) return;  // single-database mode (--no-auth)

  async function post(url, body) {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    let j = {};
    try { j = await r.json(); } catch (e) { j = {}; }
    if (!r.ok || !j.ok) throw new Error((j.errors && j.errors[0] && j.errors[0].message) || `HTTP ${r.status}`);
    return j;
  }
  window.electraSession = {
    me: () => window.ELECTRA_SESSION,
    async switchOrg(orgId) {
      await post("/auth/switch", { org_id: orgId });
      location.assign("/");  // every module reloads with the other organisation's data
    },
    async logout() {
      try { await post("/auth/logout", {}); } catch (e) { /* signed out anyway */ }
      location.assign("/login.html");
    },
    changePassword: (oldPwd, newPwd) => post("/auth/password", { old: oldPwd, new: newPwd }),
    // a project shared with me by another organisation: the session becomes its guest (that project only)
    async enterShare(shareId) {
      await post("/auth/guest", { share_id: shareId });
      location.assign("/");
    },
    async leaveShare() {
      await post("/auth/leave", {});
      location.assign("/");
    },
    // the level of a right of the session ("none" | "read" | "write" | "admin"): the server checks it anyway
    right: (key) => ((window.ELECTRA_SESSION && window.ELECTRA_SESSION.rights) || {})[key] || "none",
  };
  // the interface follows the rights (the server checks them anyway): modules without access are not
  // listed in the module switcher; without the right to write in Manage (or as a guest), its create /
  // import / delete buttons are hidden
  const lv = { none: 0, read: 1, write: 2, admin: 3 };
  const right = (k) => lv[(me.rights || {})[k] || "none"] || 0;
  let realRegister = null;
  Object.defineProperty(window, "electraRegisterModule", {
    configurable: true,
    get: () => realRegister,
    set: (fn) => {
      realRegister = typeof fn !== "function" ? fn : (m) => {
        if (m && m.id && m.id in (me.rights || {}) && right(m.id) < 1) return;  // no access: not offered
        if (m && m.id && me.guest && !["manage"].includes(m.id)) return;     // a guest: its shared project in Manage
        return fn(m);
      };
    },
  });
  const ro = [];
  if (me.guest || right("manage") < 2) ro.push("#mg-new", "#mg-tpl", ".mg-delp", "#mg-save-tpl");
  if (me.guest) ro.push("#mg-share");
  if (ro.length) {
    const st = document.createElement("style");
    st.textContent = `${ro.join(", ")} { display: none !important; }`;
    document.head.appendChild(st);
  }
  // the session ended while the page was open: sign in again (then back here)
  const origFetch = window.fetch.bind(window);
  let leaving = false;
  window.fetch = async function (input, init) {
    const res = await origFetch(input, init);
    if (res.status === 401 && !leaving) {
      const url = typeof input === "string" ? input : (input && input.url) || "";
      if (!/\/auth\//.test(url)) { leaving = true; toLogin(); }
    }
    return res;
  };
})();
