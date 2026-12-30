// The menu's stage: a real-time 3D cave (assets/menu, made by art/tools/build_menu.py) with
// Moka on a rock in a moonlit lake.  One scene for every menu; each screen has its own camera.
//
//   EchoMenu.shot('title' | 'lobby' | 'creator' | 'sheet')   glide to a camera
//   EchoMenu.look(look)      the bat on the rock wears this look
//   EchoMenu.leave(cb)       Moka takes off towards the lens, the picture dips to dark, then cb
//   EchoMenu.moka            the rig (see moka3d.js)
//
// It pauses itself when no menu is open.  Without WebGL the painted 2D backdrop stays.
(() => {
  'use strict';
  const T = window.THREE, P = window.EchoPaint, canvas = document.getElementById('menu3d');
  if (!T || !P || !canvas) return;
  let r = null, scene, cam, frame = null, U, ready = false, on = false, failed = false, last = 0, time = 0, W = 0, H = 0, look = null, moka = null, perch = null, mirror, mcam, motes, drips = [], beam;
  const $ = (id) => document.getElementById(id), v3 = (...a) => new T.Vector3(...a), still = matchMedia('(prefers-reduced-motion: reduce)');
  // where each screen looks from: position, target, field of view, how dark the picture sits behind the words
  const SHOTS = {
    title: { p: [0.15, 2.05, 8.6], t: [0.35, 2.05, -3], f: 40, dim: 0 },
    lobby: { p: [-1.6, 2.7, 7.2], t: [-0.8, 2.3, -8], f: 46, dim: 0.42 },
    creator: { p: [1.05, 2.45, 7.7], t: [1.95, 2.02, 3.4], f: 34, dim: 0 },
    sheet: { p: [-0.6, 2.3, 7.9], t: [-0.2, 2.2, -4], f: 42, dim: 0.35 },
  };
  let shot = SHOTS.title, eye = v3(0, 0, 0), aim = v3(0, 0, 0), fov = 40, dim = 0.6, first = true, leaving = null, mouse = { x: 0, y: 0, tx: 0, ty: 0 };
  const rings = [0, 1, 2, 3].map(() => new T.Vector4(0, 0, 0, -99)); let ringAt = 0;   // sound rings: origin, start time
  const drops = Array.from({ length: 6 }, () => new T.Vector3(0, 0, -99)); let dropAt = 0, dropIn = 1;

  const AIR = `
    uniform float uTime, uDim; uniform vec4 uRing[4]; uniform sampler2D tBrush;
    vec3 haze(vec3 c, vec3 p, float d){ float f = 1.0 - exp(-pow(max(d - 5.0, 0.0) * 0.050, 1.25)); vec3 a = mix(vec3(0.085, 0.155, 0.235), vec3(0.62, 0.62, 0.62), smoothstep(16.0, 34.0, d) * smoothstep(9.0, -9.0, p.x) * smoothstep(-2.0, 3.0, p.y)); return mix(c, a, f * 0.82); }
    // a squeak washes over the rock: a soft front with ragged edges, light left behind it
    float sound(vec3 p, float rag){ float s = 0.0; for (int i = 0; i < 4; i++) { float t = uTime - uRing[i].w; if (t < 0.0 || t > 5.0) continue; float q = distance(p, uRing[i].xyz) - t * 7.5 + (rag - 0.5) * 1.1; s += (q > 0.0 ? exp(-q * q * 9.0) : 0.55 * exp(q * 0.55) + 0.45 * exp(q * 3.2)) * exp(-t * 0.75); } return s; }`;

  async function build() {
    const get = (f, how) => fetch('assets/menu/' + f).then((q) => { if (!q.ok) throw new Error(f); return q[how](); });
    const [ix, bin] = await Promise.all([get('cave.json', 'json'), get('cave.bin', 'arrayBuffer')]);
    const n = ix.verts, g = new T.BufferGeometry(), buf = new T.InterleavedBuffer(new Int8Array(bin, 0, n * 20), 20);
    const i16 = new Int16Array(bin, 0, n * 10), pos = new Float32Array(n * 3); for (let i = 0; i < n; i++) for (let a = 0; a < 3; a++) pos[i * 3 + a] = i16[i * 10 + a] * ix.scale;
    const u8 = new T.InterleavedBuffer(new Uint8Array(bin, 0, n * 20), 20);
    g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setAttribute('normal', new T.InterleavedBufferAttribute(buf, 3, 8, true));
    g.setAttribute('pig', new T.InterleavedBufferAttribute(u8, 4, 12, true)); g.setAttribute('lit', new T.InterleavedBufferAttribute(u8, 4, 16, true));
    g.setIndex(new T.BufferAttribute(new Uint32Array(bin, n * 20, ix.tris * 3), 1));
    perch = v3(...ix.perch);
    U = { uTime: { value: 0 }, uDim: { value: 0 }, uRing: { value: rings }, uDrop: { value: drops }, tBrush: { value: P.brush() }, tMirror: { value: null }, uMirror: { value: new T.Matrix4() }, uL: { value: ix.light }, uClip: { value: 0 } };
    const rock = new T.ShaderMaterial({ uniforms: U, side: T.DoubleSide,
      vertexShader: 'attribute vec4 pig, lit; varying vec4 vC, vL; varying vec3 vW, vN; void main(){ vC = pig; vL = lit; vW = position; vN = normal; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }',
      fragmentShader: AIR + `varying vec4 vC, vL; varying vec3 vW, vN; uniform float uL, uClip;
        void main(){
          if (vW.y < uClip) discard;
          vec3 N = normalize(vN), a = abs(N); vec2 q = a.y > 0.6 ? vW.xz : a.x > a.z ? vW.zy : vW.xy;
          vec3 b = texture2D(tBrush, q * 0.23).rgb, s = texture2D(tBrush, q * 0.071 + 0.3).rgb;
          float strata = texture2D(tBrush, vec2(dot(vW.xz, vec2(0.7)) * 0.03, vW.y * 0.24)).g;
          float leaf = smoothstep(0.04, 0.12, max(vC.g - vC.r, 0.0));
          vec3 c = pow(vC.rgb, vec3(0.80)) * (0.66 + 0.55 * b.r + 0.28 * (strata - 0.5) + 0.30 * (s.r - 0.5));
          c *= mix(0.62 + 0.38 * smoothstep(0.03, 0.42, s.b), 1.0, leaf);
          vec3 L = vL.rgb * vL.rgb * uL; float m = max(L.r, max(L.g, L.b)); L *= pow(max(m, 0.004), -0.50) * 0.92;
          float turn = 0.80 + 0.34 * smoothstep(-0.2, 0.7, N.y + (b.r - 0.5) * 0.5);
          c *= (L * 1.30 + vec3(0.075, 0.105, 0.160)) * turn * (0.45 + 0.55 * vL.a);
          float e = sound(vW, b.r); c += (vC.rgb * 0.75 + 0.05) * vec3(0.50, 0.86, 0.92) * e * (0.35 + 0.65 * vL.a);
          c += vC.rgb * vC.a * (0.85 + 0.25 * sin(uTime * 1.3 + vW.x * 2.0) + 1.4 * e);
          c = haze(c, vW, distance(cameraPosition, vW));
          gl_FragColor = vec4(c, 1.0);
        }` });
    const mesh = new T.Mesh(g, rock); mesh.frustumCulled = false; scene.add(mesh);

    const out = new T.Mesh(new T.PlaneGeometry(26, 14), new T.ShaderMaterial({ uniforms: U, side: T.DoubleSide, vertexShader: 'varying vec2 vU; void main(){ vU = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform float uTime; uniform sampler2D tBrush; varying vec2 vU; void main(){ float a = texture2D(tBrush, vU * vec2(0.5, 0.34) + vec2(uTime * 0.003, 0.0)).g, b = texture2D(tBrush, vU * vec2(1.1, 0.7) - vec2(uTime * 0.005, 0.0)).r; vec3 c = mix(vec3(0.46, 0.60, 0.70), vec3(0.98, 0.90, 0.76), smoothstep(0.62, 0.30, vU.y + (a - 0.5) * 0.35)); gl_FragColor = vec4(c * (0.80 + 0.22 * a + 0.10 * b), 1.0); }' })); out.position.set(-5, 5, -31.5); scene.add(out);
    // the lake: a real mirror at half size, broken by slow ripples, drips and sound
    mirror = new T.WebGLRenderTarget(4, 4, { minFilter: T.LinearFilter, magFilter: T.LinearFilter }); U.tMirror.value = mirror.texture; mcam = new T.PerspectiveCamera();
    const lake = new T.Mesh(new T.PlaneGeometry(44, 60).rotateX(-Math.PI / 2), new T.ShaderMaterial({ uniforms: U,
      vertexShader: 'uniform mat4 uMirror; varying vec4 vM; varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vM = uMirror * w; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: AIR + `varying vec4 vM; varying vec3 vW; uniform sampler2D tMirror; uniform vec3 uDrop[6];
        void main(){
          vec2 p = vW.xz; vec3 V = cameraPosition - vW; float D = length(V); V /= D;
          float a = texture2D(tBrush, p * vec2(0.05, 0.11) + vec2(uTime * 0.006, uTime * 0.004)).g, b = texture2D(tBrush, p * vec2(0.13, 0.31) - vec2(uTime * 0.010, uTime * 0.007)).r;
          vec2 n = vec2(a - 0.5, b - 0.5) * vec2(0.05, 0.085) + vec2(sin(p.y * 2.6 + uTime * 0.9 + a * 5.0), cos(p.x * 2.1 - uTime * 0.7 + b * 4.0)) * 0.0035;
          float ring = 0.0;
          for (int i = 0; i < 6; i++) { float t = uTime - uDrop[i].z; if (t < 0.0 || t > 4.5) continue; vec2 q = p - uDrop[i].xy; float d = length(q), w = d - t * 0.95; float k = sin(w * 13.0) * exp(-w * w * 5.0) * exp(-t * 0.95); n += q / max(d, 0.05) * k * 0.05; ring += k; }
          float e = sound(vW, b); vec2 uv = vM.xy / vM.w * 0.5 + 0.5; uv += n * (0.35 + 0.9 / (1.0 + D * 0.12)) + e * 0.006 * sin(p * 9.0);
          vec3 m = texture2D(tMirror, clamp(uv, 0.002, 0.998)).rgb;
          float f = pow(1.0 - clamp(V.y, 0.0, 1.0), 2.4);
          vec3 deep = mix(vec3(0.018, 0.050, 0.075), vec3(0.030, 0.105, 0.125), a);
          vec3 c = mix(deep, m * vec3(0.80, 0.93, 0.98), 0.30 + 0.62 * f);
          c += vec3(0.55, 0.75, 0.82) * max(ring, 0.0) * 0.10 + vec3(0.40, 0.78, 0.82) * e * 0.16;
          c += vec3(0.60, 0.80, 0.92) * smoothstep(0.71, 0.80, b + 0.18 * a) * 0.05 * f;
          gl_FragColor = vec4(haze(c, vW, D), 1.0);
        }` })); lake.position.set(0, 0, -11); lake.renderOrder = 1; scene.add(lake); mesh.userData.lake = lake; scene.userData.lake = lake;

    // moonlight you can see in the air: a few soft sheets inside the shaft
    beam = new T.Group(); const bm = new T.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide,
      vertexShader: 'varying vec2 vU; varying vec3 vW; void main(){ vU = uv; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: AIR + `varying vec2 vU; varying vec3 vW; void main(){ float x = vU.x * 2.0 - 1.0, q = vU.x * 9.0 + vW.z * 0.7;
        float n = 0.5 + 0.22 * sin(q + uTime * 0.11) + 0.17 * sin(q * 2.3 - uTime * 0.07 + 1.3) + 0.11 * sin(q * 5.1 + uTime * 0.05), m = texture2D(tBrush, vW.xy * 0.05 + vec2(uTime * 0.008, -uTime * 0.012)).g;
        float a = pow(max(1.0 - x * x, 0.0), 1.4) * smoothstep(0.15, 0.95, n) * (0.35 + 1.1 * m) * smoothstep(0.0, 0.30, vU.y) * (0.35 + 0.65 * vU.y); gl_FragColor = vec4(vec3(0.52, 0.70, 0.82) * a * 0.20, 1.0); }` });
    for (let k = 0; k < 5; k++) { const q = new T.Mesh(new T.PlaneGeometry(5.4 - k * 0.3, 15), bm); q.position.set(3.9 + (k - 2) * 0.24, 6.6, -12.2 + (k - 2) * 0.5); q.rotation.set(0.0, (k - 2) * 0.16, -0.20); q.renderOrder = 3; beam.add(q); } scene.add(beam);

    // motes: dust in the light, spores and a few fireflies near the banks
    const N = 260, mp = new Float32Array(N * 3), md = new Float32Array(N * 4); const R = (a, b) => a + Math.random() * (b - a);
    for (let i = 0; i < N; i++) { const fly = i < 22, inBeam = i % 2 && !fly; mp.set(fly ? [Math.random() < 0.5 ? R(-7, -3) : R(3.4, 7), R(0.3, 2.4), R(-6, 5)] : inBeam ? [R(1.6, 5.8), R(0.2, 9), R(-14, -9.6)] : [R(-7, 7), R(0.2, 6), R(-12, 7)], i * 3); md.set([Math.random() * 6.28, R(0.4, 1.4), fly ? 1 : 0, inBeam ? 1 : 0], i * 4); }
    const mg = new T.BufferGeometry(); mg.setAttribute('position', new T.BufferAttribute(mp, 3)); mg.setAttribute('d', new T.BufferAttribute(md, 4));
    U.uPx = { value: 600 };
    motes = new T.Points(mg, new T.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false, blending: T.AdditiveBlending,
      vertexShader: 'attribute vec4 d; uniform float uTime, uPx; varying vec4 vC; void main(){ vec3 p = position; float t = uTime * (0.10 + 0.08 * d.y); p += vec3(sin(t * 1.7 + d.x), sin(t * 1.1 + d.x * 2.0), cos(t * 1.3 + d.x)) * (0.35 + 0.8 * d.z); vec4 mv = viewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv; float tw = 0.5 + 0.5 * sin(uTime * (0.7 + d.y) + d.x * 5.0); gl_PointSize = uPx * (d.z > 0.5 ? 0.055 : 0.016 + 0.012 * d.y) / -mv.z; vC = d.z > 0.5 ? vec4(1.0, 0.72, 0.38, 0.75 * tw * tw) : vec4(0.62, 0.80, 0.92, (0.10 + 0.28 * d.w) * (0.4 + 0.6 * tw)); }',
      fragmentShader: 'varying vec4 vC; void main(){ float d = length(gl_PointCoord - 0.5) * 2.0; gl_FragColor = vec4(vC.rgb * vC.a * (exp(-d * d * 5.0) - 0.0067), 1.0); }' })); motes.frustumCulled = false; motes.renderOrder = 4; scene.add(motes);
    window.EchoMoka?.when(() => { dress(); ready = true; });
    if (!window.EchoMoka) ready = true;
  }
  let key = '';
  function dress() {
    const L = window.EchoLooks, want = L?.clean?.(look || L.mine()) || null, k = L?.key?.(want) || 'x';
    if (moka && k === key) return; const pop = !!moka; if (moka) { scene.remove(moka.group); moka.dispose(); }
    key = k; moka = window.EchoLooks?.rig3D ? window.EchoLooks.rig3D(T, want) : window.EchoMoka.rig(want); if (!moka?.drive) moka = window.EchoMoka.rig(want);
    moka.group.scale.setScalar(1.95); moka.group.position.copy(perch); moka.group.position.y += 0.37 * 1.95 - 0.03; moka.group.rotation.y = -0.30;
    moka.drive({ pose: 'perch' }, 0.5); scene.add(moka.group); moka.U.uKey.value.set(0.86, 0.80, 0.78); moka.U.uShade.value.set(0.27, 0.33, 0.52); moka.U.uEnv.value.set(0.02, 0.05, 0.07); moka.U.uRim.value.set(0.42, 0.66, 0.84);
    if (pop) { popT = 1; ping(); }
  }
  let popT = 0, idleIn = 4, spin = 0;
  function ping(p) { rings[ringAt].set(p ? p.x : perch.x, p ? p.y : perch.y + 1.0, p ? p.z : perch.z + 0.2, time); ringAt = (ringAt + 1) % 4; }

  function init() {
    if (r || failed) return !failed;
    try {
      T.ColorManagement.enabled = false; r = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' }); r.outputColorSpace = T.LinearSRGBColorSpace; r.setClearColor(0x05080f, 1);
      scene = new T.Scene(); cam = new T.PerspectiveCamera(40, 2, 0.1, 80); frame = new P.Frame(r); build().catch((e) => { console.warn('menu cave', e); failed = true; document.body.classList.remove('stage'); });
    } catch (e) { failed = true; }
    return !failed;
  }
  function size() { W = innerWidth; H = innerHeight; r.setPixelRatio(frame.ratio(H)); r.setSize(W, H, false); const s = r.getDrawingBufferSize(new T.Vector2()); mirror.setSize(Math.max(2, s.x >> 1), Math.max(2, s.y >> 1)); U.uPx.value = s.y; at = frame.level; }
  let at = -1;

  const open = () => (document.querySelector('.overlay.menu:not([hidden])') || document.querySelector('.lk-overlay')) && !document.body.classList.contains('in-hollow');
  function step(dt) {
    time += dt; U.uTime.value = time; const k = first ? 1 : 1 - Math.exp(-dt * 2.6), wide = cam.aspect; first = false;
    // hold the framing on narrow screens by stepping back
    const s = leaving ? { ...shot, p: [perch.x - 0.7, perch.y + 1.1, 8.0], f: shot.f + 14 * leaving.t } : shot, back = Math.max(0, 1.85 - wide) * 2.2;
    mouse.x += (mouse.tx - mouse.x) * Math.min(1, dt * 2); mouse.y += (mouse.ty - mouse.y) * Math.min(1, dt * 2); const sway = still.matches ? 0 : 1;
    eye.lerp(v3(s.p[0], s.p[1], s.p[2] + back), k); aim.lerp(v3(...s.t), k); fov += (s.f - fov) * k; dim += (s.dim - dim) * k;
    cam.position.copy(eye).add(v3(Math.sin(time * 0.13) * 0.16 * sway + mouse.x * 0.30, Math.sin(time * 0.19) * 0.06 * sway - mouse.y * 0.12, 0)); cam.lookAt(aim.x + mouse.x * 0.1, aim.y, aim.z);
    cam.fov = fov; cam.aspect = W / H; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    if ((dropIn -= dt) < 0) { dropIn = 0.8 + Math.random() * 2.2; drops[dropAt].set(-4.5 + Math.random() * 8, -7 + Math.random() * 10, time); dropAt = (dropAt + 1) % 6; }
    if (moka) {
      popT = Math.max(0, popT - dt * 2.4); const idle = !leaving && shot !== SHOTS.lobby;
      if (idle && (idleIn -= dt) < 0) { idleIn = 6 + Math.random() * 5; const c = Math.random(); if (c < 0.55) { moka.play(c < 0.2 ? 'call' : 'squeak'); ping(); } else moka.play(shot === SHOTS.creator ? 'celebrate' : 'surprise'); }
      moka.drive({ pose: leaving ? null : 'perch', speed: leaving ? 0.8 : 0, rate: 1 }, dt);
      const g = moka.group, sc = 1.95 * (1 + 0.06 * Math.sin(popT * Math.PI)); g.scale.setScalar(sc);
      g.position.set(perch.x, perch.y + 0.37 * sc - 0.03, perch.z);
      g.rotation.set(0, -0.30 + mouse.x * 0.10 + (shot === SHOTS.creator ? spin : 0), 0);
      if (leaving) { const q = Math.min(1, leaving.t), e = q * q * (3 - 2 * q); g.position.add(v3(-0.9 * e, 1.5 * Math.sin(q * 1.9), 5.6 * e * e)); g.rotation.set(-0.35 * Math.sin(q * 3), -0.2 * (1 - e), 0.35 * Math.sin(q * 3.1)); }
    }
    if (leaving) { leaving.t += dt / 0.85; if (leaving.t >= 1 && leaving.cb) { const c = leaving.cb; leaving.cb = null; c(); } if (leaving.t > 1.4) leaving = null; }
  }
  function draw() {
    const lake = scene.userData.lake; lake.visible = beam.visible = false;
    // reflect the camera in y = 0
    mcam.copy(cam, false); mcam.matrixAutoUpdate = false; const M = new T.Matrix4().makeScale(1, -1, 1); mcam.matrixWorld.multiplyMatrices(M, cam.matrixWorld); mcam.matrixWorldInverse.copy(mcam.matrixWorld).invert(); mcam.matrixWorldAutoUpdate = false;
    U.uMirror.value.multiplyMatrices(mcam.projectionMatrix, mcam.matrixWorldInverse);
    if (moka) for (const m of moka.mats) { m.userData.s = m.side; m.side = T.DoubleSide; }
    U.uClip.value = -0.02; r.setRenderTarget(mirror); r.render(scene, mcam); r.setRenderTarget(null); U.uClip.value = -9;
    if (moka) for (const m of moka.mats) m.side = m.userData.s;
    lake.visible = beam.visible = true;
    const see = []; if (moka?.group.visible) { const p = moka.group.position.clone(); p.y += 0.15; const d = p.distanceTo(cam.position); p.project(cam); see.push({ x: (p.x + 1) / 2, y: (p.y + 1) / 2, r: 1.05 / (2 * Math.tan(cam.fov * Math.PI / 360) * d) }); }
    frame.render(scene, cam, see);
  }
  function loop(now) {
    requestAnimationFrame(loop);
    const want = !!open(); if (want !== on) { on = want; if (on) { init(); last = now; } if (!on) { leaving = null; first = true; } }
    const show = on && ready && !failed; if (canvas.hidden === show) { canvas.hidden = !show; document.body.classList.toggle('stage', show); if (show) dress(); }
    if (!show || document.hidden) return;
    if (W !== innerWidth || H !== innerHeight || at !== frame.level) size(); frame.watch(H);
    const dt = Math.min(0.05, (now - last) / 1000); last = now; step(dt); draw();
    canvas.style.filter = dim > 0.02 ? `brightness(${(1 - dim).toFixed(3)}) saturate(${(1 - dim * 0.4).toFixed(3)})` : '';
  }
  addEventListener('pointermove', (e) => { if (e.pointerType !== 'touch') { mouse.tx = e.clientX / innerWidth * 2 - 1; mouse.ty = e.clientY / innerHeight * 2 - 1; } });
  window.EchoMenu = {
    shot(n) { shot = SHOTS[n] || SHOTS.title; spin = 0; }, look(l) { look = l; if (ready && window.EchoMoka?.ready) dress(); }, ping,
    leave(cb) { if (!on || !ready || !moka || still.matches) { cb(); return; } if (leaving) return; moka.play('takeoff', 1.2); ping(); leaving = { t: 0, cb }; document.body.classList.add('leaving'); setTimeout(() => document.body.classList.remove('leaving'), 1500); },
    spin(d) { spin += d; }, get moka() { return moka; }, get _() { return { U, scene, cam, mirror, r, mcam, beam }; }, get ready() { return ready; }, SHOTS, step: (dt) => { step(dt); draw(); },
  };
  requestAnimationFrame(loop);
})();
