// The in-game interface, drawn the same way in every canvas mode: thin ink lines, small
// icons, no boxes. Anything not needed right now fades back into the cave.
//   EchoHud.fade(id, value)   1 just after value changes, easing down to a resting level
//   EchoHud.buttons(W, H)     where the touch buttons go (safe areas included)
(() => {
  'use strict';
  const P = window.EchoPrefs, I = window.EchoIcon, TAU = Math.PI * 2;
  const C = { ink: '240, 234, 224', teal: '143, 227, 210', amber: '237, 177, 88', rose: '226, 125, 110', dark: '6, 10, 16' };
  const HEAD = '"Marcellus", "Palatino Linotype", Georgia, serif', TEXT = '"Echo Numerals", "Alegreya Sans", "Segoe UI", system-ui, sans-serif';
  const probe = document.createElement('div');
  probe.style.cssText = 'position:fixed;visibility:hidden;pointer-events:none;left:0;top:0;padding:max(12px,env(safe-area-inset-top,0px)) max(16px,env(safe-area-inset-right,0px)) max(12px,env(safe-area-inset-bottom,0px)) max(16px,env(safe-area-inset-left,0px))';
  document.documentElement.append(probe);
  let safe = null; addEventListener('resize', () => { safe = null; });
  const edges = () => { if (!safe) { const c = getComputedStyle(probe); safe = { t: parseFloat(c.paddingTop) || 12, r: parseFloat(c.paddingRight) || 16, b: parseFloat(c.paddingBottom) || 12, l: parseFloat(c.paddingLeft) || 16 }; } return safe; };
  // one size for every device: phones 1, tablets and desktops a little more
  const unit = (H) => Math.max(0.92, Math.min(1.5, H / 390));

  const marks = new Map(), pulses = new Map();
  function fade(id, value, { hold = 3.5, rest = 0.62, keep = false } = {}) {
    const now = performance.now() / 1000; let m = marks.get(id);
    if (!m || m.v !== value) { m = { v: value, t: now, a: m ? m.a : 0, n: now }; marks.set(id, m); }
    const low = P.quiet ? 0 : rest, to = keep || now - m.t < hold ? 1 : low, dt = Math.min(0.1, now - m.n); m.n = now;
    m.a += (to - m.a) * Math.min(1, dt * (to > m.a ? 12 : 2.2)); return m.a < 0.01 ? 0 : m.a;
  }
  // seconds since value last went down (for the beat of a lost heart), 9 when it hasn't
  function since(id, value) { const now = performance.now() / 1000; let p = pulses.get(id); if (!p) pulses.set(id, p = { v: value, t: -9 }); if (value < p.v) p.t = now; p.v = value; return Math.min(9, now - p.t); }

  // a player's colour, brought into the cave: less saturated, never neon
  const cache = new Map();
  function parse(c) { c = String(c).trim(); if (c[0] === '#') return [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16)); return (c.match(/[\d.]+/g) || [200, 200, 200]).slice(0, 3).map(Number); }
  function mute(c, k = 0.62) {
    const id = c + k; let v = cache.get(id); if (v) return v; const [r, g, b] = parse(c), l = r * 0.3 + g * 0.55 + b * 0.15, lift = Math.max(0, 128 - l) * 0.55;
    v = [r, g, b].map((q, i) => Math.round(Math.max(0, Math.min(244, l + (q - l) * k + lift + [6, 1, -4][i])))).join(', '); cache.set(id, v); return v;
  }

  // soft dark behind text: a stroke of the same letters, so there is no box
  function text(g, s, x, y, size, { font = TEXT, weight = 500, align = 'left', color = C.ink, a = 1, base = 'middle', edge = 0.62 } = {}) {
    g.font = `${weight} ${size}px ${font}`; g.textAlign = align; g.textBaseline = base; g.lineJoin = 'round';
    if (edge) { g.strokeStyle = `rgba(${C.dark}, ${edge * a})`; g.lineWidth = Math.max(2.4, size * 0.17); g.strokeText(s, x, y); }
    g.fillStyle = `rgba(${color}, ${a})`; g.fillText(s, x, y); return g.measureText(s).width;
  }
  const title = (g, s, x, y, size, o = {}) => text(g, s, x, y, size, { font: HEAD, weight: 400, ...o });
  // a pool of shade that lifts the HUD off bright rock
  function shade(g, x, y, rx, ry, a = 0.5) { g.save(); g.translate(x, y); g.scale(rx, ry); const q = g.createRadialGradient(0, 0, 0, 0, 0, 1); q.addColorStop(0, `rgba(${C.dark}, ${a})`); q.addColorStop(0.55, `rgba(${C.dark}, ${a * 0.45})`); q.addColorStop(1, `rgba(${C.dark}, 0)`); g.fillStyle = q; g.fillRect(-1, -1, 2, 2); g.restore(); }

  function heartPath(g, x, y, s) { g.beginPath(); g.moveTo(x, y + s * 0.92); g.bezierCurveTo(x - s * 1.35, y + s * 0.02, x - s * 0.92, y - s * 1.05, x, y - s * 0.36); g.bezierCurveTo(x + s * 0.92, y - s * 1.05, x + s * 1.35, y + s * 0.02, x, y + s * 0.92); g.closePath(); }
  function hearts(g, x, y, s, n, max, { a = 1, lost = 9, step = 2.7 } = {}) {
    const low = n <= 1, beat = low ? 1 + 0.10 * Math.max(0, Math.sin(performance.now() / 210)) : 1, slots = Math.max(n, max);
    for (let i = 0; i < slots; i++) {
      const hx = x + s + i * s * step, full = i < n, k = lost < 0.5 && i === n ? 1 + (0.5 - lost) * 1.1 : full && low ? beat : 1; heartPath(g, hx, y, s * k);
      g.fillStyle = `rgba(${C.dark}, ${0.42 * a})`; g.fill();
      if (full) { g.fillStyle = `rgba(${i >= max ? C.amber : C.rose}, ${a})`; g.fill(); g.strokeStyle = `rgba(255, 226, 210, ${0.55 * a})`; g.lineWidth = s * 0.14; g.beginPath(); g.arc(hx - s * 0.38, y - s * 0.2, s * 0.3, Math.PI * 1.02, Math.PI * 1.55); g.stroke(); }
      else { g.strokeStyle = `rgba(${lost < 0.5 && i === n ? C.rose : C.ink}, ${(lost < 0.5 && i === n ? 0.95 : 0.38) * a})`; g.lineWidth = 1.3; g.stroke(); }
    }
    return slots * s * step;
  }
  // echo energy: a held sound wave. Spent echoes flatten to a line, from the right
  function wave(g, x, y, w, h, n, max, { a = 1, color = C.teal, low = false, endless = false } = {}) {
    const gap = w / max, t = performance.now() / 1000, bw = Math.max(1.6, Math.min(3, gap * 0.42)); if (low) color = C.rose;
    g.lineCap = 'round';
    for (let pass = 0; pass < 2; pass++) for (let i = 0; i < max; i++) {
      const on = endless || i < n, env = Math.sin(Math.PI * (i + 0.7) / (max + 0.4)), k = on ? 0.34 + 0.66 * env * (0.62 + 0.38 * Math.abs(Math.sin(i * 1.9 + 0.4))) * (1 + 0.10 * Math.sin(t * 2.4 + i * 0.7)) : 0.02, bx = x + gap * (i + 0.5);
      g.strokeStyle = pass ? `rgba(${on ? color : C.ink}, ${(on ? 0.96 : 0.36) * a})` : `rgba(${C.dark}, ${0.5 * a})`; g.lineWidth = pass ? bw : bw + 2.4; g.beginPath(); g.moveTo(bx, y - h * k / 2); g.lineTo(bx, y + h * k / 2 + 0.01); g.stroke();
    }
    g.lineCap = 'butt';
  }
  function count(g, icon, s, x, y, size, { a = 1, color = C.amber } = {}) { I?.draw(g, icon, x + size * 0.62, y, size * 1.24, `rgba(${C.dark}, ${0.6 * a})`, 4.4); I?.draw(g, icon, x + size * 0.62, y, size * 1.24, `rgba(${color}, ${a})`, 1.7); return size * 1.6 + text(g, s, x + size * 1.55, y + size * 0.04, size, { a, weight: 500 }); }

  // where the thumb buttons sit: one main button and small ones on an arc around it
  function buttons(W, H) {
    const e = edges(), u = Math.min(1.18, unit(H)), R = 33 * u, r = 25 * u, x = W - e.r - R - 6, y = H - e.b - R - Math.max(4, H * 0.045), D = R + r + 13 * u, at = (deg, d = D) => ({ x: x + Math.cos(deg * Math.PI / 180) * d, y: y + Math.sin(deg * Math.PI / 180) * d, r });
    return { main: { x, y, r: R }, left: at(186), up: at(262), mid: at(224, D + 4) };
  }
  // with keys or a controller nothing needs pressing on screen: a small row of what is ready
  function small(W, H, n) { const e = edges(), u = Math.min(1.25, unit(H)), r = 15 * u; return Array.from({ length: n }, (_, i) => ({ x: W - e.r - r - 2 - i * r * 2.75, y: H - e.b - r * 1.9, r })); }
  const hit = (b, x, y, more = 9) => Math.hypot(x - b.x, y - b.y) < b.r + more;
  // a touch button: an icon in a thin ring that refills. lit: worth pressing now
  const press = new Map();
  function button(g, b, icon, { ready = 1, color = C.ink, lit = false, id = icon, down = false, a = 1, n = '', segs = 0, key = '' } = {}) {
    const now = performance.now() / 1000, full = ready >= 1; let p = press.get(id); if (!p) press.set(id, p = { full, t: -9 }); if (full && !p.full) p.t = now; p.full = full;
    const pop = Math.max(0, 1 - (now - p.t) / 0.35), r = b.r * (down ? 0.93 : 1), al = a * (full ? (lit ? 1 : 0.8) : 0.5);
    g.beginPath(); g.arc(b.x, b.y, r, 0, TAU); g.fillStyle = `rgba(${C.dark}, ${(down ? 0.62 : 0.40) * a})`; g.fill();
    if (lit && full) { g.fillStyle = `rgba(${color}, 0.15)`; g.fill(); }
    g.strokeStyle = `rgba(${C.ink}, ${0.24 * a})`; g.lineWidth = 1.2; g.stroke();
    g.lineWidth = lit ? 2.2 : 1.6;
    if (segs) for (let j = 0; j < segs; j++) { const f = Math.max(0, Math.min(1, ready * segs - j)), s0 = -Math.PI / 2 + (j + 0.09) * TAU / segs; if (f <= 0) continue; g.strokeStyle = `rgba(${color}, ${(f >= 1 ? 1 : 0.5) * a})`; g.beginPath(); g.arc(b.x, b.y, r, s0, s0 + (0.82 * TAU / segs) * f); g.stroke(); }
    else { g.strokeStyle = `rgba(${color}, ${al})`; g.beginPath(); g.arc(b.x, b.y, r, -Math.PI / 2, -Math.PI / 2 + TAU * Math.max(0.001, Math.min(1, ready))); g.stroke(); }
    if (pop) { g.strokeStyle = `rgba(${color}, ${pop * 0.6})`; g.lineWidth = 1.2; g.beginPath(); g.arc(b.x, b.y, r + (1 - pop) * 9, 0, TAU); g.stroke(); }
    const ink = `rgba(${lit ? color : C.ink}, ${segs && ready * segs >= 1 ? a : al})`; if (typeof icon === 'function') icon(b.x, b.y, r * 0.46, ink); else I?.draw(g, icon, b.x, b.y, r * 1.12, ink, 1.7);
    if (key) { const ks = Math.max(10, r * 0.5); g.beginPath(); g.roundRect(b.x - ks * 0.75, b.y + r - ks * 0.1, ks * 1.5, ks * 1.24, 3); g.fillStyle = `rgba(${C.dark}, ${0.85 * a})`; g.fill(); g.strokeStyle = `rgba(${C.ink}, ${0.35 * a})`; g.lineWidth = 1; g.stroke(); text(g, key, b.x, b.y + r + ks * 0.56, ks, { align: 'center', weight: 700, a, edge: 0 }); }
    if (n !== '') text(g, String(n), b.x + r * 0.72, b.y - r * 0.72, r * 0.52, { align: 'center', color, a });
  }
  function stick(g, bx, by, dx, dy, R, color = C.ink) {
    const l = Math.hypot(dx, dy) / R, an = Math.atan2(dy, dx); g.strokeStyle = `rgba(${color}, 0.16)`; g.lineWidth = 1.2; g.beginPath(); g.arc(bx, by, R, 0, TAU); g.stroke();
    g.strokeStyle = `rgba(${color}, ${0.25 + 0.45 * l})`; g.lineWidth = 2; g.lineCap = 'round'; g.beginPath(); g.arc(bx, by, R, an - 0.42, an + 0.42); g.stroke(); g.lineCap = 'butt';
    g.fillStyle = `rgba(${color}, 0.24)`; g.beginPath(); g.arc(bx + dx, by + dy, 15, 0, TAU); g.fill(); g.strokeStyle = `rgba(${color}, 0.4)`; g.lineWidth = 1; g.stroke();
  }
  // one bat on the scoreboard: a ring with a notch per point, its number, its echoes
  function score(g, x, y, s, { score = 0, win = 3, rgb = C.ink, name = '', out = false, me = false, a = 1, wave: wv = null, badge = null, right = false } = {}) {
    const al = a * (out ? 0.34 : 1), cx = x + s, seg = TAU / win; g.beginPath(); g.arc(cx, y, s * 0.92, 0, TAU); g.fillStyle = `rgba(${C.dark}, ${0.5 * al})`; g.fill();
    for (let k = 0; k < win; k++) { g.beginPath(); g.arc(cx, y, s, -Math.PI / 2 + (k + 0.07) * seg, -Math.PI / 2 + (k + 0.93) * seg); g.strokeStyle = k < score ? `rgba(${rgb}, ${al})` : `rgba(${C.ink}, ${0.25 * al})`; g.lineWidth = k < score ? s * 0.2 : s * 0.1; g.stroke(); }
    I?.draw(g, 'bat', cx, y, s * 1.32, `rgba(${rgb}, ${al})`, 2);
    const tx = x + s * 2.45; let w = text(g, String(score), tx, y - (name || wv ? s * 0.34 : -1), s * 1.3, { a: al });
    if (badge) badge(tx + w + s * 0.75, y - s * 0.4, s * 0.42);
    if (wv) { wave(g, tx, y + s * 0.62, wv.w, s * 0.72, wv.n, wv.max, { a: al, color: rgb, endless: wv.endless, low: me && wv.n < 1 }); w = Math.max(w, wv.w); }
    if (name) w = Math.max(w, text(g, name, tx + (wv ? wv.w + s * 0.4 : 0), y + s * 0.62, s * 0.86, { a: 0.8 * al }) + (wv ? wv.w + s * 0.4 : 0));
    if (out) { g.strokeStyle = `rgba(${C.ink}, ${0.6 * a})`; g.lineWidth = 1.4; g.beginPath(); g.moveTo(cx - s * 0.75, y + s * 0.75); g.lineTo(cx + s * 0.75, y - s * 0.75); g.stroke(); }
    return s * 2.45 + w;
  }
  // a row of controls: [{ key, icon, text }]. Keys are drawn as small caps
  function controls(g, list, x, y, size, a = 1) {
    const pad = size * 0.42, gap = size * 1.35, W = []; g.font = `500 ${size}px ${TEXT}`;
    for (const c of list) { const tw = g.measureText(c.text).width; g.font = `700 ${size * 0.8}px ${TEXT}`; const kw = c.key ? Math.max(size * 1.35, g.measureText(c.key).width + pad * 2) : c.icon ? size * 1.35 : 0; g.font = `500 ${size}px ${TEXT}`; W.push([kw, tw]); }
    let cx = x - (W.reduce((s, q) => s + q[0] + q[1] + size * 0.45, 0) + gap * (list.length - 1)) / 2;
    list.forEach((c, i) => {
      const [kw, tw] = W[i];
      if (c.key) { g.beginPath(); g.roundRect(cx, y - size * 0.68, kw, size * 1.36, size * 0.24); g.fillStyle = `rgba(${C.dark}, ${0.55 * a})`; g.fill(); g.strokeStyle = `rgba(${C.ink}, ${0.42 * a})`; g.lineWidth = 1; g.stroke(); text(g, c.key, cx + kw / 2, y + size * 0.04, size * 0.8, { align: 'center', weight: 700, a, edge: 0 }); }
      else if (c.icon) { I?.draw(g, c.icon, cx + kw / 2, y, kw, `rgba(${C.dark}, ${0.6 * a})`, 4.4); I?.draw(g, c.icon, cx + kw / 2, y, kw, `rgba(${C.ink}, ${a})`, 1.7); }
      text(g, c.text, cx + kw + size * 0.45, y, size, { a: 0.9 * a }); cx += kw + tw + size * 0.45 + gap;
    });
  }
  // the names of the keys for whatever is in the player's hands
  const pads = { fly: 'Stick', squeak: 'A', bite: 'X', dash: 'Y', jump: 'B', power: 'RB', map: 'View' };
  const keyFor = (what, key) => (P.device === 'pad' ? pads[what] || key : key);
  // chapter title in the middle: a name, and a quieter line under it
  function chapter(g, W, H, name, sub, a) { const u = unit(H), y = H * 0.25; shade(g, W / 2, y + 6 * u, 230 * u, 62 * u, 0.42 * a); title(g, name, W / 2, y, 31 * u, { align: 'center', a }); if (sub) text(g, sub, W / 2, y + 29 * u, 15.5 * u, { align: 'center', a: 0.85 * a }); }

  window.EchoHud = { C, HEAD, TEXT, edges, unit, fade, since, mute, text, title, shade, heartPath, hearts, wave, count, buttons, small, hit, button, stick, controls, score, keyFor, chapter };
})();
