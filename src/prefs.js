// Settings and input device, shared by every mode and by The Hollow (hollow.html).
//   EchoPrefs.get('hud')     saved settings, with defaults
//   EchoPrefs.touch          should on-screen controls show right now?
//   EchoPrefs.device         'touch' | 'keys' | 'pad' (whatever was used last)
//   EchoPrefs.buzz(kind)     a short vibration, when allowed
// A controller is turned into the same key presses the modes already understand.
(() => {
  'use strict';
  const DEF = { hud: 'full', touch: 'auto', haptics: true, motion: 1, quality: 'auto' }, KEY = 'echo-prefs';
  let S = {}; try { S = JSON.parse(localStorage.getItem(KEY)) || {}; } catch { /* private mode */ }
  const subs = new Set(), coarse = matchMedia('(pointer: coarse)').matches;
  let device = coarse ? 'touch' : 'keys';
  const paint = () => { const d = document.documentElement; d.dataset.input = device; d.dataset.hud = P.get('hud'); };
  const P = window.EchoPrefs = {
    get: (k) => S[k] ?? DEF[k],
    set(k, v) { S[k] = v; try { localStorage.setItem(KEY, JSON.stringify(S)); } catch { /* fine */ } paint(); subs.forEach((f) => f(k, v)); },
    on(f) { subs.add(f); return () => subs.delete(f); },
    get device() { return device; },
    get touch() { const t = P.get('touch'); return t === 'always' ? true : t === 'never' ? false : device === 'touch'; },
    get quiet() { return P.get('hud') === 'quiet'; },
    saw(d) { if (d === device) return; device = d; paint(); subs.forEach((f) => f('device', d)); },
    buzz(kind) {
      if (!P.get('haptics')) return; const B = { tap: 8, echo: 12, bite: [18, 24, 34], hit: [40, 30, 20], parry: [10, 20, 10], ko: [60, 40, 90], win: [20, 60, 20, 60, 50] }[kind]; if (!B) return;
      if (device === 'touch') { try { navigator.vibrate?.(B); } catch { /* not allowed */ } }
      if (device === 'pad') { const s = Array.isArray(B) ? Math.max(...B) : B; try { navigator.getGamepads?.()[pad]?.vibrationActuator?.playEffect?.('dual-rumble', { duration: s * 3, strongMagnitude: Math.min(1, s / 60), weakMagnitude: Math.min(1, s / 30) }); } catch { /* none */ } }
    },
  };
  addEventListener('pointerdown', (e) => P.saw(e.pointerType === 'touch' ? 'touch' : 'keys'), true);
  addEventListener('keydown', (e) => { if (e.isTrusted) P.saw('keys'); }, true);
  let moved = 0; addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' && ++moved > 3) P.saw('keys'); }, { passive: true });

  // ---- controller ------------------------------------------------------------------
  // A: squeak  X: bite / dash  B: jump  Y: power  RB: bite  Start: pause  Back: map
  const MAP = { 0: 'KeyF', 1: 'KeyR', 2: 'KeyG', 3: 'KeyE', 4: 'KeyX', 5: 'KeyX', 7: 'ShiftLeft', 8: 'Tab', 9: 'Escape', 12: 'KeyW', 13: 'KeyS', 14: 'KeyA', 15: 'KeyD' };
  P.pad = MAP;   // (The Hollow gives its own actions to the same buttons)
  const held = new Set(); let pad = 0, raf = 0;
  const send = (code, down) => { if (held.has(code) === down) return; down ? held.add(code) : held.delete(code); dispatchEvent(new KeyboardEvent(down ? 'keydown' : 'keyup', { code, key: { Escape: 'Escape', Tab: 'Tab' }[code] || code.slice(-1).toLowerCase(), bubbles: true, cancelable: true })); };
  function poll() {
    raf = requestAnimationFrame(poll); const g = [...(navigator.getGamepads?.() || [])].find((x) => x && x.connected); if (!g) return; pad = g.index;
    const now = new Set(); g.buttons.forEach((b, i) => { if (b.pressed && MAP[i]) now.add(MAP[i]); });
    const [x, y] = g.axes, D = 0.32; if (x > D) now.add('KeyD'); if (x < -D) now.add('KeyA'); if (y > D) now.add('KeyS'); if (y < -D) now.add('KeyW');
    if (now.size) P.saw('pad'); P.stick = { x: Math.abs(x) > 0.12 ? x : 0, y: Math.abs(y) > 0.12 ? y : 0, lx: Math.abs(g.axes[2] || 0) > 0.12 ? g.axes[2] : 0, ly: Math.abs(g.axes[3] || 0) > 0.12 ? g.axes[3] : 0 };
    if (P.menuNav?.(now, held)) { held.clear(); now.forEach((k) => held.add(k)); return; }
    for (const k of [...held]) if (!now.has(k)) send(k, false); for (const k of now) send(k, true);
  }
  addEventListener('gamepadconnected', () => { if (!raf) poll(); });
  paint();
})();
