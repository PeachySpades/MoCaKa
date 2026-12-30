// The creatures of the older caves (spider, owl, crawler, ghost moth): modelled, rigged and
// animated in Blender (assets/creatures/foes.glb) and lit with the same painted shader as Moka.
//   EchoFoes.draw(scene, list, dt)   list: { key, kind, x, y, face, clip, a (how lit, 0..1), awake, ko, fade, tilt }
(() => {
  'use strict';
  const T = window.THREE; if (!T || !window.THREE_GLTFLoader) return;
  const FILE = 'assets/creatures/foes.glb', SIZE = { spider: 1.2, owl: 0.95, crawler: 0.98, moth: 0.95 };
  let src = null, loading = null; const pool = new Map();
  const load = () => (loading ||= new Promise((ok, no) => new window.THREE_GLTFLoader().load(FILE, ok, undefined, no)).then((g) => { src = { g, clips: Object.fromEntries(g.animations.map((c) => [c.name, c])) }; }).catch((e) => console.warn('foes', e)));
  const ONCE = { wake: 1, snap: 1, hit: 1, ko: 1, tell: 1, leap: 1, pop: 1 };
  function make(kind) {
    const root = src.g.scene.getObjectByName(kind + '_rig') || src.g.scene.getObjectByName(kind); if (!root) return null;
    const model = window.THREE_cloneSkinned(root), g = new T.Group(); model.position.set(0, 0, 0); model.scale.multiplyScalar(SIZE[kind]); g.add(model);
    const v = (x, y, z) => ({ value: new T.Vector3(x, y, z) }), U = { uKey: v(1, 1, 1), uShade: v(0, 0, 0), uRim: v(0, 0, 0), uEnv: v(0, 0, 0), uBody: v(1, 1, 1), uWing: v(1, 1, 1), uBelly: v(1, 1, 1), uTint: { value: 0 }, uAlpha: { value: 1 }, uFlash: { value: 0 }, uFlashC: v(1, 0.95, 0.86), uMark: { value: 0 }, uTime: { value: 0 }, uSheen: { value: 0.08 } }, mats = [];
    model.traverse((q) => { if (!q.isMesh) return; q.frustumCulled = false; const one = (m) => { const n = window.EchoMoka.material(/eye/.test(m.name) ? 'eye' : /wing/.test(m.name) ? 'mouth' : 'acc', U, m.normalMap); if (/wing/.test(m.name)) n.side = T.DoubleSide; mats.push(n); return n; }; q.material = Array.isArray(q.material) ? q.material.map(one) : one(q.material); });
    const mixer = new T.AnimationMixer(model), acts = {}; const act = (n) => acts[n] ||= src.clips[kind + '_' + n] ? mixer.clipAction(src.clips[kind + '_' + n]) : null;
    let cur = null, name = ''; const f = { g, U, mats, kind, yaw: 0, flash: 0 };
    f.set = (n) => { if (n === name) return; const a = act(n); if (!a) return; name = n; a.reset(); a.setLoop(ONCE[n] ? T.LoopOnce : T.LoopRepeat, Infinity); a.clampWhenFinished = true; a.setEffectiveWeight(1); a.fadeIn(cur ? 0.12 : 0); a.play(); cur?.fadeOut(0.12); if (cur == null) a.time = ONCE[n] ? 0 : Math.random(); cur = a; if (n === 'hit' || n === 'ko') f.flash = 0.6; };
    f.tick = (dt) => { mixer.update(dt); f.flash = Math.max(0, f.flash - dt * 6); U.uFlash.value = f.flash; }; f.off = () => { mixer.stopAllAction(); mats.forEach((m) => m.dispose()); };
    return f;
  }
  function draw(scene, list, dt) {
    if (!window.EchoMoka?.material) return; if (!src) { load(); return; }
    const seen = new Set();
    for (const e of list || []) {
      let f = pool.get(e.key); if (f && f.kind !== e.kind) { scene.remove(f.g); f.off(); f = null; }
      if (!f) { f = make(e.kind); if (!f) continue; pool.set(e.key, f); f.yaw = (e.face || 1) * 0.6; }
      if (f.g.parent !== scene) scene.add(f.g); seen.add(e.key);
      const a = Math.min(1, e.a), al = (e.awake || e.ko ? 1 : Math.min(1, a * 3)) * (e.fade ?? 1); f.g.visible = al > 0.02; if (!f.g.visible) continue;
      f.set(e.clip); f.tick(dt); f.g.position.set(e.x, -e.y + (e.lift || 0), 0.1); const want = e.front ? (e.face || 1) * 0.35 : (e.face || 1) * 0.95; f.yaw += (want - f.yaw) * Math.min(1, dt * 8); f.g.rotation.order = 'YXZ'; f.g.rotation.set(e.tilt || 0, f.yaw, 0);
      f.g.scale.setScalar(e.scale || 1);
      const k = Math.max(e.awake ? 0.45 : 0, a) * (e.kind === 'spider' ? 2.1 : 1), U = f.U; U.uAlpha.value = al; U.uKey.value.set(1.35, 1.12, 0.92).multiplyScalar(k); U.uShade.value.set(0.42, 0.44, 0.66).multiplyScalar(k); U.uRim.value.set(0.50, 0.62, 0.80).multiplyScalar(0.25 + 0.75 * k); U.uEnv.value.setScalar(0.03 + 0.08 * k); for (const m of f.mats) m.depthWrite = al > 0.6;
    }
    for (const [k, f] of pool) if (!seen.has(k)) { f.g.visible = false; if (pool.size > 24) { scene.remove(f.g); f.off(); pool.delete(k); } }
  }
  function reset() { for (const f of pool.values()) { f.g.parent?.remove(f.g); f.off(); } pool.clear(); }
  setTimeout(load, 5000);   // ready before the first cave opens
  window.EchoFoes = { load, draw, reset, get ready() { return !!src; } };
})();
