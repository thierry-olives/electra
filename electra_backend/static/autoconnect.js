"use strict";
/* Electra — auto-connection, a parameter of the Connect mode (in the spirit
 * of QElectroTech's element auto-connection).
 *
 * With the toolbar toggle ON:
 *   - Connect mode: ONE click on a free terminal links it straight away to
 *     the nearest free terminal that FACES it (same vertical / horizontal
 *     line, pointing back at it). With no such terminal, the usual
 *     two-click connection starts instead.
 *   - moving or adding a symbol links each of its free terminals to a
 *     facing free terminal within AUTO_RANGE (any mode).
 * Every link is one `connect` tool call through the pipeline, exactly as a
 * manual connection: DRC, history and undo apply unchanged.
 * Loaded after app.js; wraps its global handleTerminalPick / moveDevice /
 * confirmAddDevice without modifying app.js.
 */
(function () {
  const KEY = "electra.autoconnect";
  const ALIGN_TOL = 1.5;     // scene units: terminals on the "same" line
  const AUTO_RANGE = 300;    // max distance for links made on move / add
  if (typeof state === "undefined" || typeof callTool !== "function") return;

  let enabled = false;
  try { enabled = localStorage.getItem(KEY) === "1"; } catch (e) { /* default off */ }

  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);

  // ---- geometry --------------------------------------------------------------
  function deviceCenter(dev) {
    const sym = typeof symbolFor === "function" ? symbolFor(dev) : null;
    const bb = sym && sym.bbox;
    if (bb) {
      const [cx, cy] = rotatePt((bb.x0 + bb.x1) / 2, (bb.y0 + bb.y1) / 2, dev.orientation || 0);
      return { x: dev.x + cx, y: dev.y + cy };
    }
    // no drawing known: centroid of its terminals
    const pts = dev.terminals.map((tid) => state.terminalPos[`${dev.id}:${tid}`]).filter(Boolean);
    if (pts.length > 1) return { x: pts.reduce((s, p) => s + p.x, 0) / pts.length, y: pts.reduce((s, p) => s + p.y, 0) / pts.length };
    return { x: dev.x, y: dev.y };
  }

  // direction a terminal points to: away from its device's centre
  function termDir(dev, p) {
    const c = deviceCenter(dev);
    const dx = p.x - c.x, dy = p.y - c.y;
    if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return null;
    return Math.abs(dx) > Math.abs(dy) ? { axis: "x", sign: Math.sign(dx) } : { axis: "y", sign: Math.sign(dy) };
  }

  const isFree = (devId, tid) => state.unconnected.has(`${devId}:${tid}`);

  // best facing free terminal for (dev, tid), or null
  function findPartner(dev, tid, maxDist, exclude) {
    const pA = state.terminalPos[`${dev.id}:${tid}`];
    if (!pA) return null;
    const dA = termDir(dev, pA);
    if (!dA) return null;
    let best = null;
    for (const other of state.devices) {
      if (other.id === dev.id) continue;
      for (const otid of other.terminals) {
        const key = `${other.id}:${otid}`;
        if (!isFree(other.id, otid) || (exclude && exclude.has(key))) continue;
        const pB = state.terminalPos[key];
        if (!pB) continue;
        const along = dA.axis === "y" ? pB.y - pA.y : pB.x - pA.x;
        const across = dA.axis === "y" ? pB.x - pA.x : pB.y - pA.y;
        if (Math.abs(across) > ALIGN_TOL || along * dA.sign <= 0) continue;   // aligned, in front
        const dist = Math.abs(along);
        if (maxDist && dist > maxDist) continue;
        const dB = termDir(other, pB);
        if (!dB || dB.axis !== dA.axis || dB.sign !== -dA.sign) continue;     // pointing back
        if (!best || dist < best.dist) best = { deviceId: other.id, terminalId: otid, dist };
      }
    }
    return best;
  }

  async function connectPair(a, b) {
    return callTool("connect", {
      terminal_a: { device_id: a.deviceId, terminal_id: a.terminalId },
      terminal_b: { device_id: b.deviceId, terminal_id: b.terminalId },
    });
  }

  // link every free terminal of the given devices to a facing partner
  async function autoConnectDevices(deviceIds) {
    const used = new Set();
    let made = 0, pending = null, error = null;
    for (const id of deviceIds) {
      const dev = state.devices.find((d) => d.id === id);
      if (!dev) continue;
      for (const tid of dev.terminals) {
        const mine = `${dev.id}:${tid}`;
        if (!isFree(dev.id, tid) || used.has(mine)) continue;
        const partner = findPartner(dev, tid, AUTO_RANGE, used);
        if (!partner) continue;
        const r = await connectPair({ deviceId: dev.id, terminalId: tid }, partner);
        if (r.ok && r.status === "pending_approval") { pending = r; break; }
        if (!r.ok) { error = r; continue; }
        made++;
        used.add(mine);
        used.add(`${partner.deviceId}:${partner.terminalId}`);
      }
      if (pending) break;
    }
    if (pending) { await handleToolResult(pending); return; }
    if (made || error) {
      await refreshDiagram();
      if (made) setStatus(tr("ac.done", { n: made }), "ok");
      else setStatus(errorText(error), "error");
    }
  }

  // ---- wrap app.js behaviour ---------------------------------------------------
  const originalPick = window.handleTerminalPick;
  window.handleTerminalPick = async function (deviceId, terminalId) {
    if (!enabled || state.connectPick || !isFree(deviceId, terminalId)) return originalPick(deviceId, terminalId);
    const dev = state.devices.find((d) => d.id === deviceId);
    const partner = dev && findPartner(dev, terminalId, 0, null);
    if (!partner) {
      await originalPick(deviceId, terminalId);   // normal two-click connection
      setStatus(tr("ac.none"), "");
      return;
    }
    const r = await connectPair({ deviceId, terminalId }, partner);
    if (await handleToolResult(r, tr("ac.one"))) await refreshDiagram();
    else renderCanvas();
  };

  const originalMove = window.moveDevice;
  window.moveDevice = async function (deviceId, params, message) {
    await originalMove(deviceId, params, message);
    if (enabled && params && ("x" in params || "y" in params || "orientation" in params)) await autoConnectDevices([deviceId]);
  };

  const originalAdd = window.confirmAddDevice;
  if (originalAdd) {
    window.confirmAddDevice = async function () {
      const before = new Set(state.devices.map((d) => d.id));
      await originalAdd();
      if (!enabled) return;
      const added = state.devices.filter((d) => !before.has(d.id)).map((d) => d.id);
      if (added.length) await autoConnectDevices(added);
    };
    // the modal's button was bound to the original function: rebind it
    const btn = document.getElementById("add-confirm");
    if (btn) {
      btn.removeEventListener("click", originalAdd);
      btn.addEventListener("click", window.confirmAddDevice);
    }
  }

  // ---- toolbar toggle ------------------------------------------------------------
  const toggle = document.getElementById("autoconnect-toggle");
  function paint() {
    if (!toggle) return;
    toggle.classList.toggle("on", enabled);
    toggle.setAttribute("aria-pressed", String(enabled));
  }
  if (toggle) {
    toggle.addEventListener("click", () => {
      enabled = !enabled;
      try { localStorage.setItem(KEY, enabled ? "1" : "0"); } catch (e) { /* ignore */ }
      paint();
      setStatus(tr(enabled ? "ac.enabled" : "ac.disabled"), "");
    });
  }
  paint();

  window.electraAutoConnect = { isEnabled: () => enabled, findPartner, autoConnectDevices };
})();
