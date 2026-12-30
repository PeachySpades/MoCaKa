// Spatial sound for The Hollow, all synthesized with Web Audio.
// The big idea: your squeak really comes back.  Rays through the baked distance
// field find the walls around Moka, and each one returns a quieter, duller copy
// of the squeak from its true direction, arriving exactly when the visible wave
// has had time to get there and back.  You can hear where the cave opens up.
import * as THREE from 'three';
import { KINDS } from './echo.js';

const PENTA = [0, 3, 5, 7, 10, 12, 15, 17, 19, 22, 24, 27];
const hz = (semi, base = 220) => base * Math.pow(2, semi / 12);

export class SoundScape {
  constructor(field, store) {
    this.field = field; this.store = store; this.ctx = null;
    this.vol = store.get('vol', 0.8);
    this.dirs = [];
    const n = 16;  // Fibonacci sphere of echo rays
    for (let i = 0; i < n; i++) {
      const y = 1 - (i + 0.5) * 2 / n, r = Math.sqrt(1 - y * y), a = i * 2.39996;
      this.dirs.push(new THREE.Vector3(Math.cos(a) * r, y, Math.sin(a) * r));
    }
    this.flapT = 0; this.dripT = 2;
  }
  start() {
    if (this.ctx) { this.ctx.resume(); return; }
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    const ctx = this.ctx = new C();
    this.hrtf = !matchMedia('(pointer: coarse)').matches;
    this.master = ctx.createGain(); this.master.gain.value = this.vol;
    const comp = ctx.createDynamicsCompressor(); comp.threshold.value = -16; comp.ratio.value = 4;
    this.master.connect(comp); comp.connect(ctx.destination);
    // shared cave reverb: a generated impulse, long and dark
    this.verb = ctx.createConvolver(); this.verb.buffer = this.impulse(3.4, 2.6);
    this.verbIn = ctx.createGain(); this.verbIn.gain.value = 0.5;
    this.verbIn.connect(this.verb); this.verb.connect(this.master);
    this.noiseBuf = this.makeNoise(2.5);
    // wind / wing rush, tied to speed
    this.wind = this.loop(this.noiseBuf, 0, { type: 'bandpass', f: 600, q: 0.6 });
    // cave air: a low drone that breathes
    const dr = ctx.createGain(); dr.gain.value = 0.035; dr.connect(this.master);
    for (const [f, d] of [[55, 0], [82.6, 3], [110.4, -4]]) { const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = f; o.detune.value = d; const g = ctx.createGain(); g.gain.value = 0.5; const l = ctx.createOscillator(); l.frequency.value = 0.05 + Math.random() * 0.06; const lg = ctx.createGain(); lg.gain.value = 0.35; l.connect(lg); lg.connect(g.gain); o.connect(g); g.connect(dr); o.start(); l.start(); }
    this.waterfallLoop();
    if (ctx.state === 'suspended') ctx.resume();
  }
  setVolume(v) { this.vol = v; if (this.master) this.master.gain.setTargetAtTime(v, this.ctx.currentTime, 0.05); }

  // ---- building blocks ---------------------------------------------------
  makeNoise(s) { const b = this.ctx.createBuffer(1, this.ctx.sampleRate * s, this.ctx.sampleRate), d = b.getChannelData(0); let p = 0; for (let i = 0; i < d.length; i++) { const w = Math.random() * 2 - 1; p = p * 0.6 + w * 0.4; d[i] = p * 1.6; } return b; }
  impulse(s, decay) { const r = this.ctx.sampleRate, b = this.ctx.createBuffer(2, r * s, r); for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let lp = 0; for (let i = 0; i < d.length; i++) { const t = i / d.length; const a = Math.pow(1 - t, decay * 2); lp += ((Math.random() * 2 - 1) - lp) * (0.55 - t * 0.45); d[i] = lp * a * 1.6; } } return b; }
  pan(pos, ref = 4, roll = 1.1) {
    const p = this.ctx.createPanner(); p.panningModel = this.hrtf ? 'HRTF' : 'equalpower'; p.distanceModel = 'inverse'; p.refDistance = ref; p.rolloffFactor = roll; p.maxDistance = 200;
    if (p.positionX) { p.positionX.value = pos.x; p.positionY.value = pos.y; p.positionZ.value = pos.z; } else p.setPosition(pos.x, pos.y, pos.z);
    return p;
  }
  out(node, pos, wet = 0.4, ref = 4) {
    let last = node;
    if (pos) { const p = this.pan(pos, ref); node.connect(p); last = p; }
    last.connect(this.master);
    const w = this.ctx.createGain(); w.gain.value = wet; last.connect(w); w.connect(this.verbIn);
  }
  loop(buf, vol, filt) { const c = this.ctx, s = c.createBufferSource(); s.buffer = buf; s.loop = true; const f = c.createBiquadFilter(); f.type = filt.type; f.frequency.value = filt.f; f.Q.value = filt.q ?? 0.7; const g = c.createGain(); g.gain.value = vol; s.connect(f); f.connect(g); g.connect(this.master); s.start(); return { src: s, filter: f, gain: g }; }
  tone(freq, t0, dur, vol, type = 'sine', freq2 = null, attack = 0.005) {
    const c = this.ctx, o = c.createOscillator(), g = c.createGain();
    o.type = type; o.frequency.setValueAtTime(freq, t0);
    if (freq2) o.frequency.exponentialRampToValueAtTime(Math.max(20, freq2), t0 + dur);
    g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(vol, t0 + attack); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g); o.start(t0); o.stop(t0 + dur + 0.05);
    return g;
  }
  noise(t0, dur, vol, type, f1, f2, q = 1) {
    const c = this.ctx, s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain();
    s.buffer = this.noiseBuf; s.loop = true; f.type = type; f.Q.value = q; f.frequency.setValueAtTime(f1, t0); if (f2) f.frequency.exponentialRampToValueAtTime(f2, t0 + dur);
    g.gain.setValueAtTime(vol, t0); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    s.connect(f); f.connect(g); s.start(t0, Math.random() * 1.5); s.stop(t0 + dur + 0.05);
    return g;
  }

  // ---- Moka ----------------------------------------------------------------
  voice(kind, t0, vol) {   // the squeak itself, reused for its echoes
    const c = this.ctx, g = c.createGain(); g.gain.value = 1;
    if (kind === 'chirp') {
      this.tone(5200, t0, 0.1, vol * 0.32, 'triangle', 2300).connect(g);
      this.tone(7900, t0, 0.06, vol * 0.12, 'sine', 3600).connect(g);
      this.tone(2600, t0 + 0.012, 0.09, vol * 0.18, 'sine', 1500).connect(g);
    } else {
      this.tone(2900, t0, 0.55, vol * 0.3, 'triangle', 1100, 0.03).connect(g);
      this.tone(1450, t0, 0.6, vol * 0.24, 'sine', 640, 0.04).connect(g);
      this.tone(4350, t0 + 0.02, 0.35, vol * 0.08, 'sine', 1700, 0.02).connect(g);
    }
    return g;
  }
  squeak(kind, pos) { if (!this.ctx) return; this.out(this.voice(kind, this.ctx.currentTime, 1), pos, 0.35, 3); }
  echoReturns(origin, kind) {
    if (!this.ctx) return;
    const cfg = KINDS[kind], now = this.ctx.currentTime, hits = [];
    for (const d of this.dirs) {
      const t = this.field.raycast(origin, d, cfg.range);
      if (t > 1.2) hits.push({ t, p: origin.clone().addScaledVector(d, t) });
    }
    hits.sort((a, b) => a.t - b.t);
    for (const h of hits.slice(0, kind === 'call' ? 11 : 8)) {
      const at = now + (2 * h.t) / cfg.speed;
      const v = this.voice(kind, at, 0.34 / (1 + h.t * 0.09));
      const lp = this.ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = Math.max(700, 6000 - h.t * 150);
      v.connect(lp); this.out(lp, h.p, 0.6, 7);
    }
  }
  flapBurst(pos) { if (this.ctx) this.out(this.noise(this.ctx.currentTime, 0.22, 0.25, 'bandpass', 700, 260), pos, 0.15); }
  bite(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; this.out(this.noise(t, 0.05, 0.5, 'highpass', 2500), pos, 0.2); this.out(this.tone(320, t + 0.03, 0.07, 0.25, 'square', 140), pos, 0.2); }
  bonk(pos, p) { if (!this.ctx) return; const t = this.ctx.currentTime; this.out(this.tone(160, t, 0.22, Math.min(0.6, p / 18), 'sine', 60), pos, 0.5); this.out(this.noise(t, 0.1, 0.25, 'lowpass', 1200, 300), pos, 0.5); }
  land(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; this.out(this.noise(t, 0.09, 0.18, 'lowpass', 900), pos, 0.3); this.out(this.noise(t + 0.06, 0.07, 0.1, 'highpass', 3000), pos, 0.3); }
  splash(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; this.out(this.noise(t, 0.6, 0.4, 'bandpass', 900, 2600, 0.5), pos, 0.5); }
  hurt() { if (!this.ctx) return; const t = this.ctx.currentTime; this.out(this.tone(1900, t, 0.25, 0.3, 'sawtooth', 700), null, 0.5); }

  // ---- the cave answers ------------------------------------------------------
  ring(pos, note, vol = 0.3) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime, f = hz(PENTA[note % PENTA.length], 440);
    const g = this.ctx.createGain(); g.gain.value = 1;
    this.tone(f, t, 2.2, vol * 0.3, 'sine').connect(g); this.tone(f * 2.76, t, 1.2, vol * 0.12, 'sine').connect(g); this.tone(f * 5.4, t, 0.5, vol * 0.05, 'sine').connect(g);
    this.out(g, pos, 0.8, 5);
  }
  chime(n) { if (!this.ctx) return; const t = this.ctx.currentTime; for (let i = 0; i < 4; i++) { const g = this.tone(hz(PENTA[(n + i) % PENTA.length], 392), t + i * 0.11, 1.6, 0.14, 'sine'); this.out(g, null, 0.7); } }
  discovery() { if (!this.ctx) return; const t = this.ctx.currentTime; [0, 7, 12, 19].forEach((s, i) => this.out(this.tone(hz(s, 196), t + i * 0.16, 2.6, 0.09, 'triangle', null, 0.08), null, 0.9)); }
  finale() { if (!this.ctx) return; const t = this.ctx.currentTime; [0, 7, 12, 15, 19, 24].forEach((s, i) => { this.out(this.tone(hz(s, 196), t + i * 0.22, 4, 0.1, 'triangle', null, 0.2), null, 1); this.out(this.tone(hz(s + 12, 196), t + i * 0.22 + 0.1, 3, 0.05, 'sine', null, 0.1), null, 1); }); }
  shatter(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; for (let i = 0; i < 22; i++) { const a = t + Math.random() * 0.9; this.out(this.tone(1500 + Math.random() * 5000, a, 0.15 + Math.random() * 0.5, 0.08, 'sine'), pos, 0.8, 8); } this.out(this.noise(t, 0.8, 0.35, 'highpass', 3000, 7000), pos, 0.8, 8); }
  gate(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; for (let i = 0; i < 16; i++) this.out(this.noise(t + i * 0.24, 0.4, 0.4, 'lowpass', 180 + Math.random() * 120, 80), pos, 0.6, 12); this.out(this.tone(65, t, 4, 0.35, 'sawtooth', 48, 0.3), pos, 0.4, 12); }

  // ---- the Hush --------------------------------------------------------------
  hushWake(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; for (let i = 0; i < 7; i++) this.out(this.noise(t + i * 0.13 * (1 - i * 0.05), 0.04, 0.3, 'bandpass', 1400 - i * 90, 700, 3), pos, 0.6, 6); this.out(this.tone(90, t + 0.3, 1.2, 0.3, 'sawtooth', 58, 0.2), pos, 0.6, 6); }
  hushClick(pos, hunting) { if (!this.ctx) return; const t = this.ctx.currentTime; const n = hunting ? 3 : 2; for (let i = 0; i < n; i++) this.out(this.noise(t + i * 0.055, 0.025, 0.28, 'bandpass', 2100 + Math.random() * 500, null, 6), pos, 0.5, 5); }
  hushLunge(pos) { if (!this.ctx) return; const t = this.ctx.currentTime; this.out(this.noise(t, 0.5, 0.6, 'bandpass', 900, 3800, 2), pos, 0.4, 5); this.out(this.tone(240, t, 0.45, 0.35, 'sawtooth', 700), pos, 0.4, 5); }

  // ---- places ------------------------------------------------------------------
  waterfallLoop() {
    const c = this.ctx; const L = window.__hollow?.()?.A.layout.markers; if (!L) return;
    for (const [m, f, v] of [['waterfall_bottom', 900, 0.5], ['waterfall_top', 2400, 0.18]]) {
      const p = this.pan(new THREE.Vector3(...L[m]), 5, 1.25);
      const s = c.createBufferSource(); s.buffer = this.noiseBuf; s.loop = true; s.playbackRate.value = 0.8 + Math.random() * 0.2;
      const lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = f;
      const g = c.createGain(); g.gain.value = v;
      s.connect(lp); lp.connect(g); g.connect(p); p.connect(this.master);
      const w = c.createGain(); w.gain.value = 0.25; p.connect(w); w.connect(this.verbIn);
      s.start();
    }
  }
  drip(cam) {
    const p = new THREE.Vector3(cam.x + (Math.random() - 0.5) * 24, cam.y - 2, cam.z + (Math.random() - 0.5) * 24);
    const t = this.ctx.currentTime, f = 900 + Math.random() * 900;
    this.out(this.tone(f, t, 0.12, 0.12, 'sine', f * 1.6), p, 1.2, 4);
  }

  update(dt, cam, bat) {
    if (!this.ctx || dt <= 0) return;
    const c = this.ctx, L = c.listener, t = c.currentTime;
    const p = cam.position, f = _f.set(0, 0, -1).applyQuaternion(cam.quaternion), u = _u.set(0, 1, 0).applyQuaternion(cam.quaternion);
    if (L.positionX) {
      L.positionX.setTargetAtTime(p.x, t, 0.02); L.positionY.setTargetAtTime(p.y, t, 0.02); L.positionZ.setTargetAtTime(p.z, t, 0.02);
      L.forwardX.setTargetAtTime(f.x, t, 0.02); L.forwardY.setTargetAtTime(f.y, t, 0.02); L.forwardZ.setTargetAtTime(f.z, t, 0.02);
      L.upX.setTargetAtTime(u.x, t, 0.02); L.upY.setTargetAtTime(u.y, t, 0.02); L.upZ.setTargetAtTime(u.z, t, 0.02);
    } else { L.setPosition(p.x, p.y, p.z); L.setOrientation(f.x, f.y, f.z, u.x, u.y, u.z); }
    // air rushing past
    const sp = bat.state === 'fly' ? bat.speed : 0;
    this.wind.gain.gain.setTargetAtTime(Math.min(0.32, Math.pow(sp / 17, 2) * 0.34), t, 0.12);
    this.wind.filter.frequency.setTargetAtTime(300 + sp * 95, t, 0.12);
    // wingbeats
    if (bat.state === 'fly' && bat.flap > 0.25) {
      this.flapT -= dt * (0.75 + bat.flap * 0.7);
      if (this.flapT <= 0) { this.flapT = 0.36; this.out(this.noise(t, 0.16, 0.05 + bat.flap * 0.09, 'bandpass', 420, 190, 0.8), bat.pos, 0.2, 3); }
    }
    this.dripT -= dt;
    if (this.dripT <= 0) { this.dripT = 1.5 + Math.random() * 5; this.drip(p); }
  }
}
const _f = new THREE.Vector3(), _u = new THREE.Vector3();
