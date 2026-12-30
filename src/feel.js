// How a hit feels, in every mode: the bats' acting, the marks sound leaves in the air,
// and the small stop, push and buzz that go with a contact.
//
//   EchoFeel.act(rig, s, dt)            turns what a mode knows about a bat into clips (bat rigs, view3d.js)
//   EchoFeel.note(i, clip, rate)        asks bat i to act something at its next frame (a clash, a dodge)
//   EchoFeel.spawn(kind, x, y, {...})   hit | clash | parry | bite | miss | stun | dust | puff | shock
//   EchoFeel.draw(ctx, P)               draws them; P(x, y) gives { x, y, s, off } on screen
//   EchoFeel.wave(ctx, P, ring, solid)  one ring of sound, breaking where it meets rock
//   EchoFeel.trail(id, x, y, ...)       air pulled off the wingtips
//   EchoFeel.stop(sec), .kick(dx, dy, a), .punch(a), .camera()   hit-stop and camera
//   EchoFeel.word(ctx, text, x, y, size, rgb, k)                 a short word over the action
//
// Everything is drawn from what each player's screen already knows, so guests in an online
// room see the same acting and marks without anything new being sent.
(() => {
  'use strict';
  const TAU = Math.PI * 2, lerp = (a, b, k) => a + (b - a) * k, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), out = (k) => 1 - (1 - k) ** 3;
  const hash = (n) => { const v = Math.sin(n * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };
  const motion = () => window.EchoPrefs?.get('motion') ?? 1, buzz = (k) => window.EchoPrefs?.buzz(k);
  const PALE = '244, 238, 226', TEAL = '143, 227, 210';
  let list = [], notes = new Map(), trails = new Map(), id = 0, last = performance.now(), stopT = 0;
  let kx = 0, ky = 0, vx = 0, vy = 0, z = 0;

  // ---- time and camera ---------------------------------------------------------------
  function step() {
    const now = performance.now(), dt = Math.min(0.05, (now - last) / 1000); if (dt <= 0) return; last = now;
    stopT = Math.max(0, stopT - dt);
    // the camera is pushed along the blow and springs back, instead of rattling at random
    for (let k = 0; k < 2; k++) { const h = dt / 2; vx += (-260 * kx - 22 * vx) * h; vy += (-260 * ky - 22 * vy) * h; kx += vx * h; ky += vy * h; }
    z *= Math.exp(-7 * dt);
    const f = stopT > 0 ? 0.12 : 1; for (const e of list) e.t += dt * f; list = list.filter((e) => e.t < e.life);
    for (const [k, t] of trails) { for (const p of t.p) p.t += dt; while (t.p.length && t.p[0].t > 0.34) t.p.shift(); if (!t.p.length) trails.delete(k); }
  }
  const stop = (sec) => { stopT = Math.max(stopT, sec * (0.4 + 0.6 * motion())); };
  const kick = (dx, dy, a = 1) => { const l = Math.hypot(dx, dy) || 1, m = a * motion() * 4.2; vx += dx / l * m; vy += dy / l * m; };
  const punch = (a) => { z = Math.max(z, a * motion()); };

  // ---- the bats' acting ---------------------------------------------------------------
  const note = (i, clip, rate = 1, flash = 0) => { notes.set(i, { clip, rate, flash, at: performance.now() }); };
  // s: { i, vx, vy (along the ground, or across the screen), up, max, dash, stun, hurt, bite, jump, ring, held, dead, pose, down }
  function act(r, s, dt) {
    const k = r.body; if (!k || !k.drive) return false;
    if (stopT > 0) dt *= 0.05;
    const m = r.mem ||= { dash: s.dash || 0, stun: 0, hurt: s.hurt || 0, bite: s.bite || 0, jump: 0, ring: s.ring || 0, yaw: r.yaw, turn: 0, held: false, pose: '' };
    const sp = Math.hypot(s.vx || 0, s.vy || 0), n = notes.get(s.i);
    const from = () => {   // which side of the body the push came from
      if (sp < 0.4) return 'hit_front';
      const fx = Math.sin(r.yaw), fy = Math.cos(r.yaw), d = (fx * s.vx + fy * s.vy) / sp, c = (fx * s.vy - fy * s.vx) / sp;
      return d > 0.55 ? 'hit_back' : d < -0.55 ? 'hit_front' : c > 0 ? 'hit_R' : 'hit_L';
    };
    if ((s.dash || 0) > m.dash + 0.03 && !s.held) k.play(s.soft ? 'dash' : 'lunge', 1.05);
    if ((s.bite || 0) > m.bite + 0.03) k.play('bite', 1.25);
    if ((s.stun || 0) > m.stun + 0.12) { k.play(sp > 5.6 || s.stun > 2.2 ? 'hit_heavy' : from(), 1.1); k.flash(0.55); }
    else if ((s.hurt || 0) > m.hurt + 0.12) { k.play(sp > 5.6 ? 'hit_heavy' : from(), 1.15); k.flash(0.6); }
    if (m.stun > 0 && !(s.stun > 0) && !s.held) k.play('recover', 1.25);
    if ((s.jump || 0) > m.jump + 0.05 && !(s.dash > 0)) k.play('takeoff', 1.35);
    if ((s.ring || 0) > m.ring) k.play(sp > 3 ? 'squeak' : 'echo', 1.25);
    if (s.pose && s.pose !== m.pose && (s.pose === 'ko' || s.pose === 'victory' || s.pose === 'defeat')) k.play(s.pose === 'victory' ? 'win' : s.pose === 'defeat' ? 'lose' : 'ko', s.pose === 'ko' ? 1.15 : 1);
    if (n) { notes.delete(s.i); if (performance.now() - n.at < 400) { k.play(n.clip, n.rate); if (n.flash) k.flash(n.flash); } }
    let dy = r.yaw - (m.yaw ?? r.yaw); dy = Math.atan2(Math.sin(dy), Math.cos(dy)); m.yaw = r.yaw;
    m.turn = lerp(m.turn, clamp(dt > 0 ? dy / dt / 7 : 0, -1, 1), Math.min(1, dt * 9));
    k.drive({ speed: clamp(sp / (s.max || 6), 0, 1), vy: s.up || 0, turn: s.stun > 0 ? 0 : m.turn, stunned: s.stun > 0, held: s.held, pose: s.pose === 'ko' ? 'tumble' : s.pose, rate: s.rate }, dt);
    m.dash = s.dash || 0; m.stun = s.stun || 0; m.hurt = s.hurt || 0; m.bite = s.bite || 0; m.jump = s.jump || 0; m.ring = Math.max(m.ring, s.ring || 0); m.pose = s.pose || '';
    return true;
  }

  // ---- marks in the air ----------------------------------------------------------------
  // Each is built from the same three shapes: a crescent of pressed air, a torn wedge that
  // flies the way the blow went, and a wavering ring.
  const LIFE = { hit: 0.5, clash: 0.55, parry: 0.75, bite: 0.62, miss: 0.5, stun: 0.6, dust: 0.6, puff: 0.45, shock: 0.5 };
  function spawn(kind, x, y, o = {}) {
    if (list.length > 40) list.shift();
    list.push({ kind, x, y, t: 0, life: o.life || LIFE[kind] || 0.5, ang: o.ang ?? null, rgb: o.rgb || PALE, rgb2: o.rgb2 || PALE, s: o.s || 1, pull: o.pull || 0, seed: ++id * 7.3, h: o.h });
  }
  function crescent(g, x, y, r, a, w, thick, rgb, al) {   // an arc, thick in the middle, gone at the tips
    if (al <= 0.01 || r <= 0) return;
    g.fillStyle = `rgba(${rgb}, ${al})`; g.beginPath(); g.arc(x, y, r, a - w, a + w);
    const N = 10; for (let k = N; k >= 0; k--) { const t = k / N, b = a - w + 2 * w * t, rr = r - thick * Math.sin(Math.PI * t); g.lineTo(x + Math.cos(b) * rr, y + Math.sin(b) * rr); }
    g.closePath(); g.fill();
  }
  function shardShape(g, x, y, a, len, w, bend, rgb, al) {   // a torn wedge, sharp ahead and ragged behind
    if (al <= 0.01) return; const c = Math.cos(a), s = Math.sin(a), px = -s, py = c;
    g.fillStyle = `rgba(${rgb}, ${al})`; g.beginPath(); g.moveTo(x + c * len, y + s * len);
    g.quadraticCurveTo(x + c * len * 0.4 + px * (w + bend), y + s * len * 0.4 + py * (w + bend), x + px * w * 0.35, y + py * w * 0.35);
    g.lineTo(x + c * len * 0.16, y + s * len * 0.16); g.lineTo(x - px * w * 0.5, y - py * w * 0.5);
    g.quadraticCurveTo(x + c * len * 0.4 - px * (w - bend), y + s * len * 0.4 - py * (w - bend), x + c * len, y + s * len); g.fill();
  }
  function waver(g, x, y, r, amp, n, ph, rgb, al, lw, squash = 1) {
    if (al <= 0.01 || r <= 0) return; g.strokeStyle = `rgba(${rgb}, ${al})`; g.lineWidth = lw; g.beginPath();
    for (let k = 0; k <= 48; k++) { const a = k / 48 * TAU, rr = r + amp * (Math.sin(a * n + ph) + 0.5 * Math.sin(a * (n + 3) - ph * 1.7)); g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr * squash); } g.closePath(); g.stroke();
  }
  const soft = (g, x, y, r, rgb, al) => { if (al <= 0.01) return; const c = g.createRadialGradient(x, y, 0, x, y, r); c.addColorStop(0, `rgba(${rgb}, ${al})`); c.addColorStop(1, `rgba(${rgb}, 0)`); g.fillStyle = c; g.fillRect(x - r, y - r, r * 2, r * 2); };
  const DRAW = {
    // a blow: torn wedges fan out the way it pushed, pressed air rolls ahead of them
    hit(g, e, q, S) {
      const k = e.t / e.life, a = e.ang ?? 0, f = 1 - k, o = out(k);
      if (e.t < 0.07) { const c = 1 - e.t / 0.07; g.save(); g.translate(q.x, q.y); g.rotate(a); g.fillStyle = `rgba(${PALE}, ${0.95 * c})`; g.beginPath(); g.ellipse(0, 0, S * 0.16, S * 0.62 * (0.6 + 0.4 * c), 0, 0, TAU); g.fill(); g.restore(); }
      for (let j = 0; j < 7; j++) {
        const h = hash(e.seed + j), sp = (j - 3) * 0.23 + (h - 0.5) * 0.16, d = S * (0.22 + (0.75 + 0.55 * h) * o), L = S * (0.62 - Math.abs(j - 3) * 0.10) * (1 - k * 0.75);
        shardShape(g, q.x + Math.cos(a + sp) * d, q.y + Math.sin(a + sp) * d, a + sp, L, S * 0.075 * f, S * 0.05 * (h - 0.5), j % 2 ? e.rgb : PALE, 0.92 * f);
      }
      crescent(g, q.x, q.y, S * (0.5 + 1.15 * o), a, 0.75, S * 0.13 * f, e.rgb, 0.5 * f); crescent(g, q.x, q.y, S * (0.35 + 0.72 * o), a, 0.6, S * 0.08 * f, PALE, 0.4 * f);
    },
    // two bats meet head on: a flat split of light and pressed air to both sides
    clash(g, e, q, S) {
      const k = e.t / e.life, f = 1 - k, o = out(k), a = e.ang ?? 0;
      if (e.t < 0.09) soft(g, q.x, q.y, S * 0.8, PALE, 0.42 * (1 - e.t / 0.09));
      for (const d of [0, Math.PI]) { crescent(g, q.x, q.y, S * (0.3 + 1.2 * o), a + d, 0.85, S * 0.15 * f, d ? e.rgb2 : e.rgb, 0.75 * f); crescent(g, q.x, q.y, S * (0.2 + 0.75 * o), a + d, 0.65, S * 0.08 * f, PALE, 0.55 * f); }
      for (let j = 0; j < 10; j++) { const h = hash(e.seed + j), b = a + Math.PI / 2 + (j % 2 ? Math.PI : 0) + (h - 0.5) * 0.8, d = S * (0.15 + 0.9 * o * (0.6 + h)); shardShape(g, q.x + Math.cos(b) * d, q.y + Math.sin(b) * d, b, S * 0.42 * f, S * 0.05 * f, 0, PALE, 0.85 * f); }
    },
    // a parry catches the sound and sends it back: rings settle on the bat, a train of crescents returns
    parry(g, e, q, S) {
      const k = e.t / e.life, f = 1 - k, o = out(Math.min(1, k * 1.4));
      if (e.t < 0.1) soft(g, q.x, q.y, S * 1.3, '255, 238, 200', 0.6 * (1 - e.t / 0.1));
      for (let j = 0; j < 3; j++) { const kk = clamp(k * 1.5 - j * 0.14, 0, 1); waver(g, q.x, q.y, S * (0.45 + 0.75 * out(kk)), S * 0.03 * (1 - kk), 9, e.seed + k * 9, j ? '237, 177, 88' : PALE, 0.9 * (1 - kk) * (kk > 0 ? 1 : 0), Math.max(1.2, S * 0.05 * (1 - kk))); }
      if (e.ang != null) for (let j = 0; j < 4; j++) { const d = S * (0.5 + 2.4 * o) - j * S * 0.30; if (d > S * 0.4) crescent(g, q.x + Math.cos(e.ang) * (d - S * 0.5), q.y + Math.sin(e.ang) * (d - S * 0.5), S * 0.5, e.ang, 0.95, S * 0.10 * f, j ? e.rgb : PALE, (0.85 - j * 0.16) * f); }
    },
    // the bite: two arcs of teeth close on the spot, then the bite mark tears open along its path
    bite(g, e, q, S) {
      const p = e.pull, a = e.ang ?? 0;
      if (e.t < p + 0.16) {
        const c = clamp(e.t / Math.max(0.01, p), 0, 1), shut = c * c * c, al = clamp(e.t / 0.05, 0, 1) * (1 - clamp((e.t - p) / 0.16, 0, 1)), R = S * 0.66;
        for (const sd of [-1, 1]) {
          const op = sd * lerp(1.15, 0.05, shut), jx = q.x - Math.cos(a) * R * 0.35, jy = q.y - Math.sin(a) * R * 0.35, ja = a + op;
          g.save(); g.translate(jx, jy); g.rotate(ja); if (sd < 0) g.scale(1, -1);
          g.fillStyle = `rgba(${PALE}, ${0.94 * al})`; g.beginPath(); g.moveTo(-R * 0.12, R * 0.02); g.quadraticCurveTo(R * 0.55, R * 0.46, R * 1.22, R * 0.02);
          const T = [[1.10, 0.30], [0.92, 0.06], [0.74, 0.20], [0.56, 0.06], [0.38, 0.14], [0.16, 0.04]]; let x = 1.22;   // two fangs, then smaller teeth
          for (const [t, d] of T) { g.lineTo(R * (x + t) / 2 + R * 0.02, -R * d); g.lineTo(R * t, R * 0.09); x = t; } g.closePath(); g.fill(); g.restore();
        }
        soft(g, q.x, q.y, S * 0.9, e.rgb, 0.18 * al * c);
      }
      if (e.t > p) DRAW.hit(g, { ...e, t: e.t - p, life: e.life }, q, S * 1.12);
    },
    miss(g, e, q, S) {
      const p = e.pull; if (e.t < p + 0.16) DRAW.bite(g, { ...e, life: 9 }, q, S * 0.8); const t = e.t - p; if (t <= 0) return; const k = clamp(t / 0.35, 0, 1), f = 1 - k;
      for (const sd of [-1, 1]) crescent(g, q.x, q.y, S * (0.4 + 0.5 * out(k)), (e.ang ?? 0) + sd * (0.9 + k * 0.5), 0.5, S * 0.07 * f, PALE, 0.5 * f);
    },
    // sound lands on a bat: uneven rings fold in on the head
    stun(g, e, q, S) {
      const k = e.t / e.life, f = 1 - k;
      for (let j = 0; j < 3; j++) waver(g, q.x, q.y - S * 0.1, S * (0.95 - 0.55 * out(k) + j * 0.13), S * 0.06 * f, 5 + j, e.seed + e.t * 22 + j, j ? e.rgb : PALE, (0.8 - j * 0.2) * f, Math.max(1.2, S * 0.045 * f), 0.86);
    },
    dust(g, e, q, S) {
      const k = e.t / e.life, f = 1 - k, a = e.ang ?? -Math.PI / 2;
      for (let j = 0; j < 7; j++) { const h = hash(e.seed + j), b = a + (h - 0.5) * 2.4, d = S * (0.1 + (0.3 + 0.5 * h) * out(k)); soft(g, q.x + Math.cos(b) * d, q.y + Math.sin(b) * d - S * 0.12 * k, S * (0.10 + 0.20 * k) * (0.7 + h * 0.6), e.rgb, 0.34 * f); }
    },
    puff(g, e, q, S) { const k = e.t / e.life, f = 1 - k; crescent(g, q.x, q.y, S * (0.25 + 0.4 * out(k)), (e.ang ?? 0) + Math.PI, 0.9, S * 0.10 * f, PALE, 0.45 * f); crescent(g, q.x, q.y, S * (0.4 + 0.55 * out(k)), (e.ang ?? 0) + Math.PI, 0.7, S * 0.06 * f, e.rgb, 0.35 * f); },
    shock(g, e, q, S) { const k = e.t / e.life, f = 1 - k; for (let j = 0; j < 2; j++) waver(g, q.x, q.y, S * (0.3 + (1.5 - j * 0.45) * out(k)), S * 0.05 * f, 7, e.seed, j ? PALE : e.rgb, 0.65 * f, Math.max(1.2, S * 0.07 * f), 0.8); },
  };
  function draw(g, P) {
    step(); if (!list.length) return; g.save(); g.lineCap = 'round'; g.lineJoin = 'round';
    for (const e of list) { const q = P(e.x, e.y, e.h); if (q.off) continue; DRAW[e.kind]?.(g, e, q, q.s * e.s); } g.restore();
  }

  // ---- air off the wingtips --------------------------------------------------------------
  function trail(key, x, y, vx_, vy_, rgb, k, flap = 0) {
    if (k < 0.05) return; let t = trails.get(key); if (!t) trails.set(key, (t = { p: [], rgb })); t.rgb = rgb;
    const sp = Math.hypot(vx_, vy_) || 1, l = t.p[t.p.length - 1]; if (l && Math.hypot(l.x - x, l.y - y) < 0.09) return; if (l && Math.hypot(l.x - x, l.y - y) > 1.6) t.p.length = 0;
    t.p.push({ x, y, nx: -vy_ / sp, ny: vx_ / sp, k, w: 0.34 + 0.14 * Math.sin(flap), t: 0 });
  }
  function drawTrails(g, P) {
    if (!trails.size) return; g.save(); g.lineCap = 'round';
    for (const t of trails.values()) for (const sd of [-1, 1]) for (let i = 1; i < t.p.length; i++) {
      const a = t.p[i - 1], b = t.p[i], q = P(a.x + a.nx * a.w * sd, a.y + a.ny * a.w * sd), r = P(b.x + b.nx * b.w * sd, b.y + b.ny * b.w * sd); if (q.off || r.off) continue;
      const f = (1 - b.t / 0.34) * b.k; if (f <= 0) continue; g.strokeStyle = `rgba(${t.rgb}, ${0.55 * f})`; g.lineWidth = Math.max(0.8, r.s * 0.055 * f); g.beginPath(); g.moveTo(q.x, q.y); g.lineTo(r.x, r.y); g.stroke();
    }
    g.restore();
  }

  // ---- a ring of sound ---------------------------------------------------------------------
  // Bright where it still travels through air; where it has met rock it breaks into a glint
  // on the stone and only a faint murmur goes on (the rules let a call pass through walls).
  const RAYS = 72;
  function wave(g, P, ring, solid, o = {}) {
    const f = clamp(1 - ring.r / o.max, 0, 1), rgb = o.rgb || TEAL, R = ring.r; if (f <= 0 || R < 0.05) return;
    if (!ring.cast) { ring.cast = new Float32Array(RAYS + 1); for (let k = 0; k <= RAYS; k++) { const a = k % RAYS / RAYS * TAU, c = Math.cos(a), s = Math.sin(a); let d = 0.3; while (d < o.max + 0.4 && !solid(ring.x + c * d, ring.y + s * d)) d += 0.16; ring.cast[k] = d; } }
    const cast = ring.cast, q0 = P(ring.x, ring.y); if (q0.off && R < 2) return; g.save(); g.lineCap = 'round'; g.lineJoin = 'round';
    for (let j = -1; j < 3; j++) {   // (-1: a wide soft band of pressed air under the leading line)
      const r = R - Math.max(0, j) * (0.30 + 0.10 * j) - (j < 0 ? 0.10 : 0); if (r < 0.12) continue; const al = (j < 0 ? 0.20 : [0.85, 0.42, 0.2][j]) * f, amp = Math.min(0.07, r * 0.022) * (1 + 0.8 * (1 - f)); let pen = 0;
      for (let k = 0; k <= RAYS; k++) {
        const a = k / RAYS * TAU, open = r < cast[k] ? 1 : 2, rr = r + amp * (Math.sin(a * 7 + R * 3.1 + j) + 0.6 * Math.sin(a * 12 - R * 4.3)), p = P(ring.x + Math.cos(a) * rr, ring.y + Math.sin(a) * rr);
        if (p.off) { if (pen) g.stroke(); pen = 0; continue; }
        if (open !== pen) { if (pen) { g.lineTo(p.x, p.y); g.stroke(); } g.strokeStyle = `rgba(${j ? rgb : o.lead || rgb}, ${open === 1 ? al : al * (o.through ?? 0.16)})`; g.lineWidth = Math.max(1, q0.s * (o.big ? 0.12 : 0.06) * (j < 0 ? 5.5 : j ? 0.55 : 0.8) * (0.5 + 0.5 * f)); g.beginPath(); g.moveTo(p.x, p.y); pen = open; } else g.lineTo(p.x, p.y);
      }
      if (pen) g.stroke();
    }
    for (let k = 0; k < RAYS; k++) {   // the glint where it breaks on stone
      const d = cast[k], late = R - d;
      // and, now and then, what it shakes loose from a ceiling
      if (o.shake && late >= 0 && late < 0.8 && k > RAYS * 0.55 && k < RAYS * 0.95 && k % 5 === 0 && !(ring.shook ||= {})[k]) { ring.shook[k] = 1; const a = k / RAYS * TAU; o.shake(ring.x + Math.cos(a) * d, ring.y + Math.sin(a) * d + 0.12); } if (d >= o.max || late < 0 || late > 1.3) continue; const a = k / RAYS * TAU, w = TAU / RAYS * 0.7, p = P(ring.x + Math.cos(a - w) * d, ring.y + Math.sin(a - w) * d), q = P(ring.x + Math.cos(a + w) * d, ring.y + Math.sin(a + w) * d);
      if (p.off || q.off || Math.abs((cast[k + 1] ?? d) - d) > 0.9) continue; g.strokeStyle = `rgba(${PALE}, ${(1 - late / 1.3) * 0.75 * f})`; g.lineWidth = Math.max(1.2, p.s * 0.09 * (1 - late / 1.3)); g.beginPath(); g.moveTo(p.x, p.y); g.lineTo(q.x, q.y); g.stroke();
    }
    g.restore();
  }

  // a speck of light, drawn out along its flight
  function mote(g, x, y, size, rgb, a, vx_ = 0, vy_ = 0) {
    a = clamp(a, 0, 1); if (a <= 0.02) return; const l = Math.min(2.6, Math.hypot(vx_, vy_) * 0.34), n = Math.hypot(vx_, vy_) || 1, w = size * 0.55 * (0.5 + 0.5 * a);
    g.lineCap = 'round'; g.strokeStyle = `rgba(${rgb}, ${a * 0.85})`; g.lineWidth = Math.max(0.9, w); g.beginPath(); g.moveTo(x, y); g.lineTo(x - vx_ / n * size * l + 0.01, y - vy_ / n * size * l); g.stroke();
  }
  // a dazed head: two loose rings of sound still going round it
  function daze(g, x, y, s, t, a) {
    g.save(); g.lineCap = 'round'; for (let j = 0; j < 2; j++) { const w = t * (3.6 - j) + j * 2.4; g.strokeStyle = `rgba(${j ? '237, 177, 88' : PALE}, ${(0.85 - j * 0.25) * a})`; g.lineWidth = Math.max(1.2, s * 0.045); g.beginPath(); g.ellipse(x, y - j * s * 0.09, s * (0.36 - j * 0.08), s * (0.11 - j * 0.02), 0.12 * Math.sin(t * 2 + j), w, w + 3.9); g.stroke(); } g.restore();
  }

  // ---- words -------------------------------------------------------------------------------
  function word(g, text, x, y, size, rgb, k, big) {
    const t = String(text), low = t === t.toUpperCase() && /[A-Z]{2}/.test(t) ? t.replace(/[!]+$/, '').toLowerCase().replace(/[a-z]/, (c) => c.toUpperCase()) : t.replace(/!+$/, '');
    const a = clamp(k * 9, 0, 1) * (1 - clamp((k - 0.55) / 0.45, 0, 1)); if (a <= 0) return;
    g.save(); g.globalAlpha *= a; g.textAlign = 'center'; g.textBaseline = 'middle'; const H = window.EchoHud;
    g.font = big ? `400 ${size}px ${H?.HEAD || 'serif'}` : `500 ${size}px ${H?.TEXT || 'sans-serif'}`; g.shadowColor = 'rgba(4, 8, 14, 0.95)'; g.shadowBlur = size * 0.35;
    g.fillStyle = `rgb(${rgb || PALE})`; g.fillText(low, x, y); g.shadowBlur = size * 0.12; g.fillText(low, x, y); g.restore(); return low;
  }

  // ---- contacts, named: the stop, push, buzz and mark that belong together ------------------
  // w: { x, y, ang, rgb, rgb2, mine } mine = this device's player is in it
  const HITS = {
    bite: { stop: 0.09, kick: 1.0, zoom: 0.05, buzz: 'bite' }, ko: { stop: 0.10, kick: 1.1, zoom: 0.05, buzz: 'ko' }, parry: { stop: 0.08, kick: 0.6, zoom: 0.035, buzz: 'parry' },
    clash: { stop: 0.07, kick: 0.7, zoom: 0.03, buzz: 'hit' }, stun: { stop: 0.045, kick: 0.45, zoom: 0, buzz: 'hit' }, hurt: { stop: 0.07, kick: 0.9, zoom: 0.03, buzz: 'hit' }, block: { stop: 0.04, kick: 0.35, zoom: 0, buzz: 'tap' },
  };
  function contact(name, w) {
    const c = HITS[name]; if (!c) return; const near = w.mine ? 1 : 0.35; stop(c.stop * (w.mine ? 1 : 0.6)); if (w.ang != null) kick(Math.cos(w.ang), Math.sin(w.ang), c.kick * near); if (w.mine) { punch(c.zoom); buzz(c.buzz); }
  }

  window.EchoFeel = {
    mote, daze, act, note, spawn, draw, mark(g, kind, q, e) { if (q.off) return; g.save(); g.lineCap = 'round'; const L = (LIFE[kind] || 0.5); if (kind !== 'bite' || e.t < e.pull + L) DRAW[kind](g, { life: L, seed: 3.1 + (e.ang || 0), s: 1, rgb2: PALE, ...e }, q, q.s * (e.s || 1)); g.restore(); }, trail, drawTrails, wave, word, stop, kick, punch, contact, step,
    get slow() { return stopT > 0 ? 0.06 : 1; }, camera: () => ({ x: kx, y: ky, z }), clear() { list = []; trails.clear(); notes.clear(); kx = ky = vx = vy = z = stopT = 0; }, get marks() { return list.length; },
  };
})();
