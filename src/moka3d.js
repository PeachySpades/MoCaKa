// Moka for every mode that draws with the plain three.js build: Battle, Explore, Cave Run,
// Co-op, the menus and the bat creator.  One Blender model, rig and clip library
// (assets/moka/moka2.glb, see art/CHARACTER.md), lit by a small painted shader.
//
//   EchoMoka.load()             loads the model once
//   EchoMoka.rig(look)          one bat: { group, mats, tick, drive, play, dispose }
//   EchoMoka.sprite(look, ...)  the same bat as a flat picture, for the 2D view and the cards
//
// drive() takes what the mode knows about a bat (speed, stunned, dashing...) and picks and
// blends the clips; the modes never name a clip that has to exist (see PICK for fallbacks).
(() => {
  'use strict';
  const T = window.THREE;
  if (!T || !window.THREE_GLTFLoader) return;
  let src = null, loading = null; const waiting = [];
  const FILE = 'assets/moka/moka2.glb', LITE = 'assets/moka/moka2_lod1.glb', EXTRAS = 'assets/moka/moka2_extras.glb', SIZE = 1.24; let extras = null;

  function load() {
    if (loading) return loading;
    T.ColorManagement.enabled = false;
    const get = (f) => new Promise((ok, no) => new window.THREE_GLTFLoader().load(f, ok, undefined, no));
    loading = Promise.all([get(FILE), get(EXTRAS).catch(() => null)]).then(([g, x]) => { extras = x && x.scene; src = { full: g, lite: g, clips: Object.fromEntries(g.animations.map((c) => [c.name, c])) }; prepare(g);
      waiting.splice(0).forEach((f) => f());
    }).catch((e) => console.warn('moka', e));
    return loading;
  }
  // the light version, for a cave full of bats: asked for when a big battle is chosen
  let lite = null;
  const loadLite = () => (lite ||= load().then(() => new Promise((ok, no) => new window.THREE_GLTFLoader().load(LITE, ok, undefined, no))).then((g) => { src.lite = g; }).catch((e) => console.warn('moka lod', e)));
  // clips that lie on top of the flight are stored as differences from the neutral pose
  const LAYER = ['squeak', 'call', 'bite', 'surprise', 'grab'], add = {};
  function prepare(g) { for (const c of g.animations) if (LAYER.includes(c.name)) add[c.name] = T.AnimationUtils.makeClipAdditive(c.clone()); }

  // what each situation would like to play, best first
  const PICK = {
    hover: ['hover'], slow: ['fly_slow', 'hover'], fast: ['fly_fast', 'fly_slow'], glide: ['glide'], dive: ['dive', 'glide'], perch: ['perch'], hang: ['hang'], sleep: ['sleep', 'hang'],
    dash: ['dash', 'boost', 'fly_fast'], lunge: ['bite_lunge', 'dash', 'dive'], stunned: ['stunned', 'brake', 'hover'], held: ['grabbed', 'brake'], tumble: ['tumble', 'brake'],
    victory: ['victory_loop', 'hover'], defeat: ['defeat_loop', 'hang'],
    hit: ['hit'], hit_front: ['hit_front', 'hit'], hit_back: ['hit_back', 'hit'], hit_L: ['hit_L', 'hit'], hit_R: ['hit_R', 'hit'], hit_heavy: ['hit_heavy', 'hit'], ko: ['ko', 'hit'],
    bump: ['bump', 'hit'], clash: ['clash', 'hit'], recover: ['recover', 'takeoff'], dodge: ['dodge_back', 'takeoff'], dodge_L: ['dodge_L', 'bank_L'], dodge_R: ['dodge_R', 'bank_R'],
    echo: ['echo_attack', 'call', 'squeak'], squeak: ['squeak'], call: ['call', 'squeak'], bite: ['bite'], win: ['victory', 'celebrate'], lose: ['defeat', 'hit'], celebrate: ['celebrate'], takeoff: ['takeoff'], land: ['land'], surprise: ['surprise'],
  };
  const pick = (n) => (PICK[n] || [n]).find((c) => src.clips[c]);

  // ---- The painted shader: a warm key from above, cool shade, one rim of light ----
  const COMMON = `
    uniform vec3 uKey, uShade, uRim, uBody, uWing, uBelly, uFlashC, uEnv; uniform float uTint, uAlpha, uFlash, uMark, uTime, uSheen;
    varying vec3 vN, vP, vC; varying vec2 vUv2;
    #ifdef NRM
    uniform sampler2D uNrm;
    #endif
    vec3 disp(vec3 c){ return pow(max(c, 0.0), vec3(0.4545)); }`;
  const KIND = { fur: 0, membrane: 1, eye: 2, gloss: 3, mark: 4, mouth: 5, teeth: 6, nose: 7, acc: 8, acc_metal: 9, acc_glow: 2, acc_glass: 10, acc_blush: 11 };
  function material(name, U, nrm) {
    const k = KIND[name] ?? 0; if (nrm) { U = { ...U, uNrm: { value: nrm } }; }
    const m = new T.ShaderMaterial({
      uniforms: U, defines: nrm ? { KIND: k, NRM: 1 } : { KIND: k }, transparent: true, side: k === 1 ? T.DoubleSide : T.FrontSide, vertexColors: true,
      vertexShader: `varying vec3 vN, vP, vC; varying vec2 vUv2;
        #include <common>
        #include <morphtarget_pars_vertex>
        #include <skinning_pars_vertex>
        void main(){
          #ifdef NRM
            vUv2 = uv;
          #endif
          #include <beginnormal_vertex>
          #include <morphnormal_vertex>
          #include <skinbase_vertex>
          #include <skinnormal_vertex>
          #include <begin_vertex>
          #include <morphtarget_vertex>
          #include <skinning_vertex>
          vec4 w = modelMatrix * vec4(transformed, 1.0); vP = w.xyz; vN = normalize(mat3(modelMatrix) * objectNormal);
          #if defined(USE_COLOR_ALPHA) || defined(USE_COLOR)
            vC = color.rgb;
          #else
            vC = vec3(0.3);
          #endif
          gl_Position = projectionMatrix * viewMatrix * w;
        }`,
      fragmentShader: COMMON + `
        void main(){
          vec3 N = normalize(vN);
          #ifdef NRM
            // fur and folds sculpted in Blender, without stored tangents
            vec3 q0 = dFdx(vP), q1 = dFdy(vP); vec2 s0 = dFdx(vUv2), s1 = dFdy(vUv2); vec3 q1p = cross(q1, N), q0p = cross(N, q0);
            vec3 Tn = q1p * s0.x + q0p * s1.x, Bn = q1p * s0.y + q0p * s1.y; float dt_ = max(dot(Tn, Tn), dot(Bn, Bn));
            if (dt_ > 0.0) { vec3 nm = texture2D(uNrm, vUv2).xyz * 2.0 - 1.0; nm.xy *= 1.15; N = normalize((Tn * nm.x + Bn * nm.y) * inversesqrt(dt_) + N * nm.z); }
          #endif
          if (!gl_FrontFacing) N = -N;
          vec3 V = normalize(cameraPosition - vP), c = disp(vC);
          #if KIND <= 1
            // a chosen colour scheme is laid over the painting: darks, mids and lights keep their places
            float l = dot(c, vec3(0.3, 0.55, 0.15));
            #if KIND == 1
              vec3 t = mix(uWing * 0.45, uWing * 1.05, smoothstep(0.12, 0.50, l));
            #else
              vec3 t = mix(uBody * 0.34, uBody * 0.92, smoothstep(0.10, 0.40, l)); t = mix(t, uBelly, smoothstep(0.42, 0.66, l));
            #endif
            c = mix(c, t, uTint);
          #endif
          float d = dot(N, normalize(vec3(-0.40, 0.80, 0.55))), wrap = smoothstep(-0.45, 0.75, d);
          float plane = 0.55 * wrap + 0.45 * smoothstep(0.02, 0.30, d);
          vec3 L = mix(uShade, uKey, plane) + uEnv;
          float f = 1.0 - clamp(dot(N, V), 0.0, 1.0);
          #if KIND == 1
            // light comes through the skin of the wing
            float thru = clamp(-dot(N, normalize(vec3(-0.40, 0.80, 0.55))) * 0.6 + 0.35, 0.0, 1.0);
            c *= L; c += c * vec3(1.25, 0.72, 0.62) * thru * 0.55;
          #elif KIND == 2
            c = c * 1.25 + c * 0.35 * smoothstep(0.3, 0.9, d);
          #elif KIND == 3
            c = vec3(1.0);
          #elif KIND == 4
            c = mix(c * L, vec3(0.56, 0.92, 0.85), 0.25 + 0.75 * uMark) * (0.75 + 0.55 * uMark);
          #else
            c *= L;
          #endif
          #if KIND != 3 && KIND != 2
            c += uRim * pow(f, 2.6) * (0.30 + 0.70 * smoothstep(-0.3, 0.6, N.y)) * 0.85;
            c += uSheen * vec3(0.55, 0.85, 1.0) * pow(max(dot(reflect(-V, N), normalize(vec3(-0.4, 0.8, 0.55))), 0.0), 8.0);
          #endif
          #if KIND == 9
            c += c * 1.6 * pow(max(dot(reflect(-V, N), normalize(vec3(-0.4, 0.8, 0.55))), 0.0), 6.0);
          #endif
          c = mix(c, uFlashC, uFlash); float al = uAlpha;
          #if KIND == 10
            al *= 0.62 + 0.38 * pow(f, 2.0); c += vec3(0.5, 0.6, 0.65) * pow(max(dot(reflect(-V, N), normalize(vec3(-0.4, 0.8, 0.55))), 0.0), 10.0);
          #elif KIND == 11
            al *= 0.45;
          #endif
          gl_FragColor = vec4(c, al);
        }`,
    });
    m.name = name; return m;
  }

  // chosen colours are taken as pigment, not light: a quarter of the way to grey, so any bat sits in the caves
  const col = (h) => { const n = parseInt((h || '#5b4668').slice(1), 16), c = [n >> 16 & 255, n >> 8 & 255, n & 255].map((v) => v / 255), l = c[0] * 0.3 + c[1] * 0.55 + c[2] * 0.15; return new T.Vector3(...c.map((v) => (v * 0.72 + l * 0.28) * 0.94)); };
  // face sets of the creator, as lid and mouth poses added to every clip
  const EYES = { round: [0, 0], sleepy: [0.55, 0.1], fierce: [0.35, 0.15], sparkly: [-0.12, 0], happy: [0.9, 0.5], starry: [-0.1, 0], hearts: [-0.1, 0], wink: [0, 0], googly: [-0.2, -0.1] };

  function rig(look, o = {}) {
    if (!src) return null;
    const g = new T.Group(), model = window.THREE_cloneSkinned((o.lite ? src.lite : src.full).scene); model.scale.setScalar(SIZE); g.add(model);
    const plain = !look || look.scheme === 'dusk', kind = look?.kind || 'classic';
    const U = {
      uKey: { value: new T.Vector3(1.22, 1.06, 0.92) }, uShade: { value: new T.Vector3(0.44, 0.47, 0.74) }, uRim: { value: new T.Vector3(0.36, 0.52, 0.78) }, uEnv: { value: new T.Vector3() },
      uBody: { value: col(look?.body) }, uWing: { value: col(look?.wing) }, uBelly: { value: col(look?.belly) }, uTint: { value: plain ? 0 : 0.86 }, uAlpha: { value: 1 },
      uFlash: { value: 0 }, uFlashC: { value: new T.Vector3(1, 0.95, 0.86) }, uMark: { value: 0.15 }, uTime: { value: 0 }, uSheen: { value: kind === 'crystal' ? 0.8 : 0.10 },
    };
    const mats = [], bones = {};
    model.traverse((q) => {
      if (q.isBone) bones[q.name.replace('.', '')] = q;
      if (!q.isMesh) return;
      q.frustumCulled = false; q.castShadow = false;
      const one = (m) => { const n = material(m.name.replace(/\..*$/, ''), U, m.normalMap); mats.push(n); return n; };
      q.material = Array.isArray(q.material) ? q.material.map(one) : one(q.material);
      const D = q.morphTargetDictionary; if (D) shape(q, D, look);
    });
    // a hat or something for the face, made in Blender round this head and carried by its joint
    if (extras && bones.head) { g.updateMatrixWorld(true); for (const id of [look?.hat, look?.face]) { const m = id && id !== 'none' && extras.getObjectByName(id); if (!m) continue;
      const c = m.clone(); model.add(c); c.updateMatrixWorld(true); c.traverse((q) => { if (!q.isMesh) return; q.frustumCulled = false; const one = (o_) => { const n = material(o_.name.replace(/\..*$/, ''), U); mats.push(n); return n; }; q.material = Array.isArray(q.material) ? q.material.map(one) : one(q.material); });
      bones.head.attach(c); } }
    // proportions that the shape keys don't cover
    const B = (n) => bones[n] || bones[n.replace(/([LR])$/, '_$1')];
    const ear = { pointy: 1, round: 0.86, long: 1.30, tufted: 1.06, floppy: 1.05, tiny: 0.52, wide: 1.12 }[look?.ears] ?? 1, wing = { stubby: 0.72, dragon: 1.06 }[look?.wings] ?? 1;
    const scales = [['ear1L', ear], ['ear1R', ear], ['upperL', wing], ['upperR', wing]];
    const base = kind === 'ghost' ? 0.72 : 1;
    const mixer = new T.AnimationMixer(model), act = {}, w = {};
    const action = (name, layer) => {
      const id = (layer ? '+' : '') + name; if (act[id]) return act[id];
      const c = layer ? add[name] : src.clips[name]; if (!c) return null;
      return (act[id] = mixer.clipAction(c));
    };
    let shot = null, shotW = 0, shotName = '', cur = '', markT = 0, seed = Math.random() * 10, blink = 2 + Math.random() * 3, flash = 0, lid = 0;
    const lids = EYES[look?.eyes] || EYES.round;

    const R = {
      group: g, model, bones, mats, U, base, look,
      // the older modes swing these; the new wings are animated, so they are only stand-ins
      wings: [new T.Object3D(), new T.Object3D()], eyes: new T.Object3D(),
      tick(t, a = 1) { U.uAlpha.value = a * base; const o_ = a * base > 0.97; for (const m of mats) m.depthWrite = o_ || a * base > 0.4; },
      flash(v = 1, c) { flash = v; if (c) U.uFlashC.value.set(...c); },
      // one-shot or layered clip by situation name
      play(name, rate = 1) {
        const c = pick(name); if (!c) return 0;
        if (name === 'squeak' || name === 'call' || name === 'echo') markT = name === 'squeak' ? 0.8 : 1.4;
        if (LAYER.includes(c)) { const a = action(c, true); a.reset(); a.setLoop(T.LoopOnce, 1); a.timeScale = rate; a.setEffectiveWeight(1).play(); return a.getClip().duration / rate; }
        const a = action(c); if (shot && shot !== a) shot.fadeOut(0.07);
        a.reset(); a.setLoop(T.LoopOnce, 1); a.clampWhenFinished = true; a.timeScale = rate; a.setEffectiveWeight(1).play(); shot = a; shotName = name; return a.getClip().duration / rate;
      },
      get shot() { return shot ? shotName : ''; },
      // s: { pose, speed 0..1, vy, turn -1..1, stunned, dash, lunge, held }
      drive(s, dt) {
        const want = s.pose || (s.held ? 'held' : s.stunned ? 'stunned' : s.lunge ? 'lunge' : s.dash ? 'dash' : s.vy < -0.7 ? 'dive' : s.speed > 0.72 ? 'fast' : s.speed > 0.16 ? 'slow' : 'hover');
        cur = pick(want) || 'hover'; if (!action(cur)) cur = 'hover';
        const bank = !s.stunned && !s.pose ? Math.min(1, Math.abs(s.turn || 0)) * 0.7 : 0, side = (s.turn || 0) < 0 ? 'bank_L' : 'bank_R';
        if (shot && shot.time >= shot.getClip().duration - 0.09) { shot.fadeOut(0.10); shot = null; }
        shotW += ((shot ? 1 : 0) - shotW) * Math.min(1, dt * 20);
        for (const n of new Set([...Object.keys(w), cur, ...(bank > 0.02 ? [side] : [])])) {
          const a = action(n); if (!a) continue;
          if (w[n] == null) { w[n] = Object.keys(w).length ? 0 : 1; }
          const to = n === cur ? 1 - bank : n === side ? bank : 0;
          w[n] += (to - w[n]) * Math.min(1, dt * (s.dash || s.lunge || s.stunned ? 18 : 9));
          if (w[n] > 0.004) { if (!a.isRunning()) { a.reset(); a.setLoop(T.LoopRepeat, Infinity); a.time = seed % a.getClip().duration; a.play(); } a.setEffectiveWeight(w[n] * (1 - shotW)); a.timeScale = s.rate ?? (0.9 + 0.5 * (s.speed || 0)); }
          else if (a !== shot && a.isRunning()) { a.stop(); w[n] = 0; }
        }
        mixer.update(dt);
        for (const [n, k] of scales) if (k !== 1) B(n)?.scale.setScalar(k);
        // blinks, and the lids of the chosen eyes
        blink -= dt; if (blink < 0) blink = 2.2 + Math.random() * 3.6;
        lid = s.eyesClosed || blink < 0.13 ? 1 : 0;
        for (const z of ['L', 'R']) {
          const up = B('lidU' + z), dn = B('lidD' + z), k = look?.eyes === 'wink' && z === 'L' ? 0.95 : lids[0];
          if (up) up.rotation.x += lid ? 0.75 : k * 0.75; if (dn) dn.rotation.x -= lid ? 0.35 : lids[1] * 0.35;
        }
        markT = Math.max(0, markT - dt); U.uMark.value = 0.12 + Math.min(0.88, markT * 1.3); flash = Math.max(0, flash - dt * 7); U.uFlash.value = Math.min(0.8, flash); U.uTime.value += dt;
      },
      dispose() { mixer.stopAllAction(); mats.forEach((m) => m.dispose()); },
    };
    R.drive({ pose: o.pose, speed: 0 }, 0.001); R.drive({ pose: o.pose, speed: 0 }, 0.4);
    return R;
  }
  function shape(q, D, look) {
    const set = (n, v) => { if (D[n] != null) q.morphTargetInfluences[D[n]] = v; };
    set('ears_round', look?.ears === 'round' ? 1 : 0); set('ears_long', look?.ears === 'long' ? 1 : 0); set('ears_tufted', look?.ears === 'tufted' ? 1 : 0); set('ears_wide', look?.ears === 'wide' ? 1 : 0);
    const wg = { scalloped: 'wing_scalloped', feathery: 'wing_scalloped', butterfly: 'wing_scalloped', tattered: 'wing_tattered', dragon: 'wing_dragon' }[look?.wings]; if (wg) set(wg, 1);
    set('cheeks', look?.kind === 'fruit' ? 1 : 0); set('frown', look?.eyes === 'fierce' ? 0.7 : 0); set('smile', look?.eyes === 'happy' ? 0.8 : 0);
  }

  // ---- The same bat as flat pictures ------------------------------------------------
  // A tiny private renderer draws 8 wing phases of a look into one strip, once.
  let R2 = null; const strips = new Map(), queue = [];
  const PH = 8, CELL = 176;
  function studio() {
    if (R2) return R2;
    const c = document.createElement('canvas'); c.width = c.height = CELL;
    const r = new T.WebGLRenderer({ canvas: c, alpha: true, antialias: true, preserveDrawingBuffer: true }); r.outputColorSpace = T.LinearSRGBColorSpace; r.setClearColor(0, 0); r.setSize(CELL, CELL, false);
    const s = new T.Scene(), cam = new T.OrthographicCamera(-0.92, 0.92, 0.92, -0.92, 0.1, 10); cam.position.set(0.0, 0.18, 4); cam.lookAt(0, 0.02, 0);
    return (R2 = { c, r, s, cam });
  }
  function bake(job) {
    const S = studio(), k = rig(job.look), out = document.createElement('canvas'); out.width = CELL * PH; out.height = CELL; const g = out.getContext('2d');
    k.group.rotation.set(0.12, job.side ? 1.0 : 0.42, 0); S.s.add(k.group);
    const clip = src.clips.hover.duration, beats = 3;
    k.drive({ speed: 0, stunned: job.eyes === 2, eyesClosed: job.eyes > 0, rate: 1 }, 0.5);
    for (let i = 0; i < PH; i++) {
      k.drive({ speed: 0, stunned: job.eyes === 2, eyesClosed: job.eyes > 0, rate: 1 }, clip / beats / PH); S.r.clear(); S.r.render(S.s, S.cam); g.drawImage(S.c, CELL * i, 0);
    }
    S.s.remove(k.group); k.dispose(); job.strip.c = out;
  }
  // a seat card's portrait: Moka sitting, three-quarter view, larger than the flight frames
  const PC = 420;
  function bakePortrait(job) {
    const S = studio(), k = rig(job.look), out = document.createElement('canvas'); out.width = out.height = PC;
    S.r.setSize(PC, PC, false); const v = job.pose ? 1.62 : 1, cam = new T.OrthographicCamera(-0.62 * v, 0.62 * v, 0.78 * v - (v - 1) * 0.16, -0.46 * v - (v - 1) * 0.16, 0.1, 10); cam.position.set(0, 0.25, 4); cam.lookAt(0, 0.14, 0);
    k.group.rotation.y = 0.34; k.U.uRim.value.set(0.55, 0.72, 0.90); S.s.add(k.group); if (job.pose) { k.play(job.pose); for (let i = 0; i < 9; i++) k.drive({ pose: 'hover' }, job.pose === 'defeat' ? 0.09 : 0.06); } else k.drive({ pose: 'perch' }, 0.6); S.r.clear(); S.r.render(S.s, cam); out.getContext('2d').drawImage(S.c, 0, 0);
    S.s.remove(k.group); k.dispose(); S.r.setSize(CELL, CELL, false); job.strip.c = out;
  }
  function portrait(ctx, look, key, x, y, size, pose = '') {
    if (!src) { load(); return false; } const id = key + '/p' + pose; let s = strips.get(id);
    if (!s) { s = { c: null }; strips.set(id, s); queue.push({ look, strip: s, portrait: 1, pose }); if (!pumping) { pumping = true; setTimeout(pump, 0); } }
    if (!s.c) return false; ctx.drawImage(s.c, x - size / 2, y - size / 2, size, size); return true;
  }
  let pumping = false;
  function pump() { if (!queue.length) { pumping = false; return; } const j = queue.shift(); j.portrait ? bakePortrait(j) : bake(j); dispatchEvent(new Event('echo-sprite')); setTimeout(pump, 0); }
  // draws at (x, y) with body radius r; false while the picture is not ready yet
  function sprite(ctx, look, key, x, y, r, o = {}) {
    if (!src) { load(); return false; }
    const eyes = o.stunned ? 2 : o.eyesClosed ? 1 : 0, id = key + '/' + eyes; let s = strips.get(id);
    if (!s) { if (strips.size > 60) strips.clear(); s = { c: null }; strips.set(id, s); queue.push({ look, eyes, strip: s, side: o.side }); if (!pumping) { pumping = true; setTimeout(pump, 0); } }
    if (!s.c && eyes) s = strips.get(key + '/0') || s;
    if (!s.c) return false;
    let p = (o.flap ?? 0) % 1; if (p < 0) p += 1; const i = Math.floor(p * PH) % PH, d = r * 5.2;
    ctx.save(); ctx.translate(x, y); if (o.angle) ctx.rotate(o.angle); if (o.face < 0) ctx.scale(-1, 1); if (o.alpha != null) ctx.globalAlpha *= Math.max(0, Math.min(1, o.alpha));
    if (look.kind === 'ghost') ctx.globalAlpha *= 0.78;
    ctx.drawImage(s.c, i * CELL, 0, CELL, CELL, -d / 2, -d / 2, d, d); ctx.restore(); return true;
  }

  window.EchoMoka = { material, load, loadLite, rig, sprite, portrait, pick: (n) => (src ? pick(n) : null), get ready() { return !!src; }, when(f) { if (src) f(); else { waiting.push(f); load(); } }, clip: (n) => src?.clips[n] };
})();
