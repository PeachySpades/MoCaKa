// The painted look for the tile modes (Battle; Explore, Cave Run and Co-op use parts of it).
//   kit       sculpted rock, ice, bushes and scenery made in Blender (assets/arena, see
//             art/tools/build_arena.py), drawn as instances
//   light     one small texture with a texel per tile holds the light of echoes and senses,
//             so light falls across floor and rock as soft pools, never as lit squares
//   materials rock and floor painted from three-tone palettes with brush texture
//   frame     a screen pass that turns the picture into brushwork, keeping the bats crisp
// Colours here are display values, like the rest of view3d.js. No gameplay lives in this file.
(() => {
  'use strict';
  const T = window.THREE;
  if (!T) return;

  // ---- Palettes: floor in shadow, middle and light tone, a patch colour, then light and air ----
  // key: the warm light from above; shade: the cool side; fog: far air; under: glow from the ground
  const PAL = {
    grotto: { lo: [0.13, 0.20, 0.31], mid: [0.29, 0.43, 0.54], hi: [0.60, 0.73, 0.77], acc: [0.80, 0.83, 0.82], rock: [0.86, 0.92, 1.06], key: [1.16, 1.0, 0.84], shade: [0.42, 0.52, 0.80], fog: [0.15, 0.22, 0.33], glow: [1.0, 0.76, 0.52], amb: 0.62 },
    lava: { lo: [0.12, 0.08, 0.09], mid: [0.27, 0.17, 0.15], hi: [0.47, 0.31, 0.23], acc: [0.40, 0.17, 0.11], rock: [0.86, 0.70, 0.66], key: [1.20, 0.90, 0.66], shade: [0.42, 0.34, 0.46], fog: [0.17, 0.10, 0.11], glow: [1.0, 0.50, 0.22], amb: 0.62 },
    moss: { lo: [0.09, 0.16, 0.13], mid: [0.26, 0.34, 0.20], hi: [0.55, 0.55, 0.30], acc: [0.58, 0.50, 0.27], rock: [0.88, 0.98, 0.84], key: [1.18, 1.06, 0.74], shade: [0.32, 0.50, 0.52], fog: [0.11, 0.19, 0.18], glow: [1.0, 0.80, 0.45], amb: 0.62 },
    stone: { lo: [0.15, 0.14, 0.20], mid: [0.34, 0.28, 0.29], hi: [0.60, 0.49, 0.38], acc: [0.28, 0.36, 0.28], rock: [1.0, 1.0, 1.0], key: [1.20, 1.0, 0.76], shade: [0.44, 0.46, 0.68], fog: [0.13, 0.14, 0.23], glow: [1.0, 0.72, 0.42], amb: 0.62 },
    sky: { lo: [0.12, 0.15, 0.27], mid: [0.25, 0.29, 0.44], hi: [0.52, 0.50, 0.58], acc: [0.50, 0.42, 0.48], rock: [0.92, 0.90, 1.0], key: [1.20, 1.02, 0.86], shade: [0.42, 0.48, 0.78], fog: [0.13, 0.17, 0.30], glow: [1.0, 0.74, 0.55], amb: 0.62 },
  };
  PAL.crystal = PAL.ice = PAL.grotto;
  const mixPal = (a, b, k) => {
    const A = PAL[a] || PAL.stone, B = PAL[b] || PAL.stone, o = {};
    for (const n in A) o[n] = Array.isArray(A[n]) ? A[n].map((v, j) => v + (B[n][j] - v) * k) : A[n] + (B[n] - A[n]) * k;
    return o;
  };

  // ---- The kit ---------------------------------------------------------------
  let geos = null, loading = null, onKit = [];
  function loadKit() {
    if (loading) return loading;
    const get = (f, how) => fetch('assets/arena/' + f).then((r) => { if (!r.ok) throw new Error(f + ' ' + r.status); return r[how](); });
    loading = Promise.all([get('kit.json', 'json'), get('kit.bin', 'arrayBuffer')]).then(([ix, bin]) => {
      const out = {};
      for (const [name, [start, n]] of Object.entries(ix.meshes)) {
        const p16 = new Int16Array(bin, start, n * 8), i8 = new Int8Array(bin, start, n * 16), u8 = new Uint8Array(bin, start, n * 16);
        const pos = new Float32Array(n * 3), nor = new Int8Array(n * 4), col = new Uint8Array(n * 4);
        for (let i = 0; i < n; i++) {
          for (let a = 0; a < 3; a++) { pos[i * 3 + a] = p16[i * 8 + a] * ix.scale; nor[i * 4 + a] = i8[i * 16 + 8 + a]; col[i * 4 + a] = u8[i * 16 + 12 + a]; }
        }
        const g = new T.BufferGeometry();
        g.setAttribute('position', new T.BufferAttribute(pos, 3));
        g.setAttribute('normal', new T.BufferAttribute(nor, 4, true));
        g.setAttribute('tone', new T.BufferAttribute(col, 4, true));
        out[name] = g;
      }
      geos = out; onKit.forEach((f) => f()); onKit = [];
    }).catch((e) => console.warn('arena kit', e));      // (without it the plain blocks are drawn)
    return loading;
  }

  // ---- Brush texture: R broad dabs, G soft patches, B cracks between slabs ----
  let brushTex = null;
  function brush() {
    if (brushTex) return brushTex;
    const S = 512; let seed = 91;
    const R = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const layer = (fn) => { const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d', { willReadFrequently: true }); g.fillStyle = '#808080'; g.fillRect(0, 0, S, S); fn(g); return g.getImageData(0, 0, S, S).data; };
    const wrap = (g, x, y, r, f) => { for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) if (x + dx > -r && x + dx < S + r && y + dy > -r && y + dy < S + r) { g.save(); g.translate(x + dx, y + dy); f(); g.restore(); } };
    const dabs = layer((g) => {
      for (let k = 0; k < 1500; k++) {
        const big = 1 - k / 1500, w = 10 + 50 * big * R() + 8, h = w * (0.22 + 0.2 * R()), x = R() * S, y = R() * S, v = Math.round(255 * (0.18 + 0.68 * R()));
        const a = 0.9 * Math.sin(x * 2 * Math.PI / S) + 0.7 * Math.cos(y * 2 * Math.PI / S) + (R() - 0.5) * 0.7, al = 0.35 + 0.4 * R();
        wrap(g, x, y, w * 1.4, () => {
          g.rotate(a); g.fillStyle = `rgba(${v},${v},${v},${al})`; g.beginPath(); g.ellipse(0, 0, w, h, 0, 0, 7); g.fill();
          g.strokeStyle = `rgba(${v > 128 ? 255 : 0},${v > 128 ? 255 : 0},${v > 128 ? 255 : 0},0.10)`; g.lineWidth = 1.2;
          for (let j = -2; j <= 2; j++) { g.beginPath(); g.moveTo(-w * 0.8, j * h * 0.3); g.lineTo(w * 0.8, j * h * 0.32); g.stroke(); }
        });
      }
    });
    const patches = layer((g) => {
      for (let k = 0; k < 90; k++) {
        const r = 40 + 95 * R(), x = R() * S, y = R() * S, v = R() < 0.5 ? 0 : 255;
        wrap(g, x, y, r, () => { const q = g.createRadialGradient(0, 0, 0, 0, 0, r); q.addColorStop(0, `rgba(${v},${v},${v},0.34)`); q.addColorStop(1, `rgba(${v},${v},${v},0)`); g.fillStyle = q; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); });
      }
    });
    // cracks: where the nearest two of a scatter of points are equally far (big flagstones)
    const pts = Array.from({ length: 26 }, () => [R() * S, R() * S]), crack = new Uint8Array(S * S);
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      let a = 1e9, b = 1e9; const n = (patches[(y * S + x) * 4] - 128) * 0.10 + (dabs[(y * S + x) * 4] - 128) * 0.05;
      for (const p of pts) {
        let dx = Math.abs(x + n - p[0]), dy = Math.abs(y - n - p[1]); if (dx > S / 2) dx = S - dx; if (dy > S / 2) dy = S - dy;
        const d = Math.sqrt(dx * dx + dy * dy); if (d < a) { b = a; a = d; } else if (d < b) b = d;
      }
      crack[y * S + x] = Math.min(255, (b - a) * 9);
    }
    const out = new Uint8Array(S * S * 4);
    for (let i = 0; i < S * S; i++) { out[i * 4] = dabs[i * 4]; out[i * 4 + 1] = patches[i * 4]; out[i * 4 + 2] = crack[i]; out[i * 4 + 3] = 255; }
    brushTex = new T.DataTexture(out, S, S, T.RGBAFormat);
    brushTex.wrapS = brushTex.wrapT = T.RepeatWrapping; brushTex.magFilter = T.LinearFilter; brushTex.minFilter = T.LinearMipmapLinearFilter;
    brushTex.generateMipmaps = true; brushTex.anisotropy = 4; brushTex.needsUpdate = true;
    return brushTex;
  }

  // ---- Shared light and air ----------------------------------------------------
  const v3 = (x = 1, y = 1, z = 1) => ({ value: new T.Vector3(x, y, z) });
  const U = {
    tLight: { value: null }, tBrush: { value: null }, uSize: { value: new T.Vector2(1, 1) }, uOrg: { value: new T.Vector2(0, 0) }, uTime: { value: 0 }, uLava: { value: 0 }, uIce: { value: 0 },
    uLo: v3(), uMid: v3(), uHi: v3(), uAcc: v3(), uRock: v3(), uKey: v3(), uShade: v3(), uFog: v3(), uGlow: v3(), uAmb: { value: 0.5 },
    uFar: { value: new T.Vector2(15, 36) },
  };
  let palKey = '';
  function setPalette(a, b, k) {
    const key = a + b + k.toFixed(3); if (key === palKey) return; palKey = key;
    const p = mixPal(a, b, k), s = (u, c) => u.value.set(c[0], c[1], c[2]);
    s(U.uLo, p.lo); s(U.uMid, p.mid); s(U.uHi, p.hi); s(U.uAcc, p.acc); s(U.uRock, p.rock); s(U.uKey, p.key); s(U.uShade, p.shade); s(U.uFog, p.fog); s(U.uGlow, p.glow); U.uAmb.value = p.amb;
  }

  const LIGHT = /* glsl */`
    #ifdef SIDE
    #define SIDE_ 1.0
    #else
    #define SIDE_ 0.0
    #endif
    uniform sampler2D tLight, tBrush; uniform vec2 uSize, uOrg, uFar; uniform float uTime, uAmb, uLava, uIce;
    uniform vec3 uLo, uMid, uHi, uAcc, uRock, uKey, uShade, uFog, uGlow;
    // echo light at a floor point, its edge broken up like a dry brush. a: rock already heard here
    vec4 echoAt(vec2 p, float ragged){ return texture2D(tLight, (p - uOrg + (ragged - 0.5) * vec2(0.9, 0.7)) / uSize); }
    // where the light from above falls: a warm pool in the middle of the cave, deep cool corners
    float poolAt(vec2 p, float ragged){
      vec2 q = (p / uSize - vec2(0.5, 0.46)) * vec2(1.0, uSize.y / uSize.x * 1.55);
      float d = length(q) + (ragged - 0.5) * 0.07;
      float side = exp(-pow(length((p / uSize - vec2(0.10, 0.16)) * vec2(1.0, 0.6)) * 5.5, 2.0)) + exp(-pow(length((p / uSize - vec2(0.90, 0.16)) * vec2(1.0, 0.6)) * 5.5, 2.0));
      return smoothstep(0.50, 0.08, d) + 0.75 * side;
    }
    vec3 air(vec3 c, float depth, float h){ float f = smoothstep(uFar.x, uFar.y, depth) * 0.85; return mix(c, uFog * (1.0 + 0.25 * h), f); }
  `;

  // Rock, ice, leaves: instance colour carries (how much of it has been heard, a tint 0..1, 1 = scenery outside the arena)
  // (side: the side-on caves of Explore, Cave Run and Co-op, where light lies in the x, -y plane)
  function kitMaterial(kind, side = false) {
    return new T.ShaderMaterial({
      uniforms: U,
      defines: { ...(kind === 'rock' ? {} : { [{ leaf: 'LEAF', ice: 'ICE', prop: 'PROP', dark: 'DARK' }[kind]]: 1 }), ...(side ? { SIDE: 1 } : {}) },
      side: kind === 'leaf' ? T.DoubleSide : T.FrontSide,
      vertexShader: /* glsl */`
        attribute vec4 tone;
        varying vec3 vW, vN, vC; varying vec3 vI; varying float vD, vY;
        void main(){
          vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0);
          mat3 m = mat3(instanceMatrix); vN = normalize(m * (normal / vec3(dot(m[0], m[0]), dot(m[1], m[1]), dot(m[2], m[2]))));
          vW = w.xyz; vC = tone.rgb; vI = instanceColor; vY = position.y;
          vec4 mv = viewMatrix * w; vD = -mv.z; gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: LIGHT + /* glsl */`
        varying vec3 vW, vN, vC; varying vec3 vI; varying float vD, vY;
        void main(){
          vec3 N = normalize(vN); if (!gl_FrontFacing) N = -N;
          vec2 uvT = abs(N.y) > 0.6 ? vW.xz : abs(N.x) > abs(N.z) ? vW.zy : vW.xy;
          vec3 b = texture2D(tBrush, uvT * 0.31).rgb; float big = texture2D(tBrush, vW.xz * 0.043).g;
          vec3 c = vC;
          #if !defined(LEAF) && !defined(PROP)
            c *= uRock;
            #ifdef ICE
              c *= 0.93 + 0.14 * b.r;
            #else
              c *= 0.80 + 0.42 * b.r;
            #endif
                                                              // brush dabs in the pigment
            c = mix(c, c * (uMid * 1.9 + 0.12), 0.38 * smoothstep(0.40, 0.70, big));     // whole stretches of wall lean to the cave's colour
            float top = smoothstep(0.55, 0.85, N.y);
            // level tops take one continuous painting, so a row of blocks reads as a single slab
            float slab = texture2D(tBrush, vW.xz * 0.074 + (b.r - 0.5) * 0.02).b, tone_ = texture2D(tBrush, vW.zx * 0.083 + 0.4).g;
            vec3 face = mix(vec3(0.44, 0.37, 0.34), vec3(0.80, 0.69, 0.54), smoothstep(0.34, 0.66, tone_ * 0.65 + b.r * 0.35));
            #ifdef ICE
              face = mix(vec3(0.30, 0.43, 0.56), vec3(0.66, 0.76, 0.80), smoothstep(0.30, 0.66, tone_ * 0.75 + b.r * 0.15 + 0.10 * N.x + 0.05));
            #endif
            #ifdef DARK
              face *= vec3(0.50, 0.44, 0.46);
            #endif
            face *= uRock * 0.86 * (0.62 + 0.38 * smoothstep(0.03, 0.4, slab));
            c = mix(c, face, top * smoothstep(0.80, 0.95, vY) * 0.80);
            c = mix(c, uAcc * (0.75 + 0.5 * b.r), top * smoothstep(0.52, 0.62, big + 0.22 * (b.r - 0.5)) * 0.62);   // snow, moss, ash lie on the tops
          #else
            c *= 0.86 + 0.28 * b.r;
          #endif
          c *= 0.94 + 0.12 * vI.g;
          float sun = dot(N, normalize(vec3(-0.45, 0.80, 0.42)));
          float lit = smoothstep(-0.10, 0.62, sun + (b.r - 0.5) * 0.18);
          #ifdef SIDE
            vec2 at = vec2(vW.x, -vW.y); vec4 e = echoAt(at + vec2(N.x, -N.y) * 0.35, b.r);
            float pool = 0.0, out_ = 0.0, open_ = texture2D(tLight, (at - uOrg) / uSize).a;
          #else
          vec4 e = echoAt(vW.xz + N.xz * 0.45, b.r);
          float pool = poolAt(vW.xz, b.r), out_ = vI.b;
          #endif
          vec3 L = mix(uShade * 0.62, uKey, lit) * (max(uAmb, 0.17 * (1.0 - SIDE_)) + 0.62 * pool * (1.0 - out_) + 0.10 * out_);
          L += e.rgb * (0.35 + 0.95 * lit) * (1.0 - out_);
          #ifdef SIDE
            #if !defined(LEAF) && !defined(PROP)
              // the slice through solid rock: painted at its lip, sinking into ink further in
              L *= mix(0.16, 1.0, smoothstep(0.04, 0.42, open_ + 0.16 * (b.r - 0.5) + 0.10 * (big - 0.5))) * (0.80 + 0.45 * smoothstep(0.3, 0.9, N.y)) * smoothstep(-2.6, -0.4, vW.z + 0.5 * N.y);
            #endif
                      #else
          L *= 0.46 + 0.54 * smoothstep(-0.05, 0.75, vY);
          #endif
                                     // the foot of the rock sits in shadow
          #ifdef ICE
            c = c * vec3(0.80, 0.88, 0.95);
            L += uShade * 0.26 * (1.0 - lit);                                          // light passes through ice
          #endif
          #ifdef LEAF
            float g_ = clamp(0.62 * smoothstep(0.15, 1.05, vY) + 0.55 * (b.r - 0.42) + 0.30 * (vI.g - 0.5) + 0.25 * N.y, 0.0, 1.0);
            c = mix(c, mix(uLo * 0.9, mix(uMid * vec3(0.72, 1.0, 0.95), uHi * vec3(0.78, 0.98, 0.9), smoothstep(0.55, 1.15, g_)), smoothstep(0.05, 0.6, g_)), 0.72);
            L = mix(L, L * uKey, 0.25) * (0.75 + 0.5 * smoothstep(0.2, 1.1, vY));
          #endif
          { float m_ = dot(L, vec3(0.3333)); L *= m_ < 0.55 ? 1.0 : (0.55 + 0.62 * (1.0 - exp(-(m_ - 0.55) / 0.62))) / m_; }                                // bright light rolls off like paint, never to white
          c *= L * 1.12;
          c += uGlow * vC * uLava * (1.0 - smoothstep(0.0, 0.62, vY)) * (1.0 - lit * 0.5) * 0.95;    // lit from below by lava
          float seen = vI.r;
          #ifdef SIDE
            c = mix(uLo * 0.30, c, smoothstep(0.02, 0.42, max(e.r, max(e.g, e.b)) + (b.r - 0.5) * 0.10));
          #else
            c = mix(uLo * 0.5, c, smoothstep(0.0, 0.55, seen));
            c = mix(c, uFog * 1.25, 0.72 * smoothstep(-2.0, -15.0, vW.y));             // Open Sky's islands sink into blue air
          #endif
          gl_FragColor = vec4(air(c, vD, vW.y), 1.0);
        }`,
    });
  }

  // The floor: one painted sheet across the whole cave.  wide: the ground around the arena.
  function floorMaterial(wide) {
    return new T.ShaderMaterial({
      uniforms: U, defines: wide ? { WIDE: 1 } : {},
      vertexShader: 'varying vec3 vW; varying float vD; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vec4 mv = viewMatrix * w; vD = -mv.z; gl_Position = projectionMatrix * mv; }',
      fragmentShader: LIGHT + /* glsl */`
        varying vec3 vW; varying float vD;
        void main(){
          vec2 p = vW.xz;
          vec3 a = texture2D(tBrush, p * 0.115).rgb, b = texture2D(tBrush, p.yx * 0.27 + 0.31).rgb; float big = texture2D(tBrush, p * 0.031 + 0.17).g;
          float crack = texture2D(tBrush, p * 0.074 + (a.r - 0.5) * 0.012).b;
          float t = 0.50 * a.r + 0.22 * b.r + 0.55 * (big - 0.5) + 0.10;
          vec3 c = mix(uLo, uMid, smoothstep(0.22, 0.44, t)); c = mix(c, uHi, smoothstep(0.50, 0.74, t) * 0.75);
          c = mix(c, uAcc * (0.7 + 0.5 * b.r), smoothstep(0.55, 0.64, big + 0.20 * (a.r - 0.5)) * 0.62);
          c *= mix(1.0, 0.58 + 0.42 * smoothstep(0.05, 0.55, crack), 0.85);
          c *= 1.0 + 0.10 * smoothstep(0.5, 1.0, crack) * (b.r - 0.4);
          #ifdef WIDE
            vec3 L = uShade * uAmb * 0.95;
          #else
            vec4 e = echoAt(p, b.r); float pool = poolAt(p, b.r);
            vec3 L = mix(uShade * 1.15, uKey, 0.12 + 0.70 * pool) * (uAmb * 0.98 + 0.62 * pool) + e.rgb * 0.85;
            // rock that has been heard sits on the floor: a soft shadow at its foot
            float s = texture2D(tLight, (p + vec2(-0.32, 0.25)) / uSize).a; L *= 1.0 - 0.52 * smoothstep(0.05, 0.85, max(e.a, s));
            vec2 q = min(p, uSize - p); L *= 0.55 + 0.45 * smoothstep(0.8, 2.6, min(q.x, q.y));
            // ice holds a dim, stretched reflection of the light above
            c += uIce * uKey * 0.10 * smoothstep(0.55, 0.8, a.r) * (0.4 + pool);
          #endif
          c *= L;
          gl_FragColor = vec4(air(c, vD, 0.0), 1.0);
        }`,
    });
  }

  // the far wall of the side-on caves: paler, cooler and softer than the rock in front
  function backMaterial() {
    return new T.ShaderMaterial({ uniforms: U,
      vertexShader: 'varying vec3 vW, vI; void main(){ vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vI = instanceColor; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: LIGHT + /* glsl */`
        varying vec3 vW, vI;
        void main(){
          vec2 p = vW.xy; vec3 a = texture2D(tBrush, p * vec2(0.075, 0.12)).rgb, b = texture2D(tBrush, p * 0.21 + 0.3).rgb; float big = texture2D(tBrush, p * 0.024 + 0.4).g;
          float strata = texture2D(tBrush, vec2(p.x * 0.012, p.y * 0.075)).g, t = 0.42 * a.r + 0.16 * b.r + 0.35 * big + 0.30 * (strata - 0.5);
          vec3 c = mix(uLo * 0.95, uMid, smoothstep(0.34, 0.54, t)); c = mix(c, uHi * 0.85, smoothstep(0.56, 0.74, t) * 0.55);
          c = mix(c, uAcc * 0.85, smoothstep(0.56, 0.66, big + 0.2 * (a.r - 0.5)) * 0.4);
          c = mix(c, uFog * 1.5, 0.42);                                       // air between here and there
          vec2 at = vec2(vW.x, -vW.y); vec4 e = echoAt(at, b.r);
          vec3 L = uShade * uAmb * 1.05 + e.rgb * 0.95; L *= 0.42 + 0.58 * smoothstep(0.35, 1.0, e.a);
          c *= L * 1.12;
          gl_FragColor = vec4(mix(uLo * 0.30, c, smoothstep(0.03, 0.60, max(e.r, max(e.g, e.b)) + (b.r - 0.5) * 0.16)), 1.0);
        }` });
  }

  // Open Sky: banks of painted cloud far below
  function cloudMaterial() {
    return new T.ShaderMaterial({ uniforms: U,
      vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
      fragmentShader: LIGHT + /* glsl */`
        varying vec3 vW;
        void main(){
          vec2 p = vW.xz; float t = uTime * 0.004;
          float a = texture2D(tBrush, p * 0.011 + vec2(t, 0.0)).g, b = texture2D(tBrush, p * 0.027 + vec2(-t, t) + a * 0.15).g, d = texture2D(tBrush, p * 0.045 + a * 0.2).r;
          float f = 0.55 * a + 0.35 * b + 0.16 * d, f2 = 0.55 * texture2D(tBrush, (p + vec2(3.0, -4.0)) * 0.011 + vec2(t, 0.0)).g + 0.35 * b + 0.16 * d;
          vec3 c = mix(uLo * 0.55, uLo * 1.25, smoothstep(0.34, 0.50, f));
          c = mix(c, uMid * 1.05, smoothstep(0.48, 0.60, f)); c = mix(c, vec3(0.80, 0.58, 0.52), smoothstep(0.56, 0.70, f) * smoothstep(-0.01, 0.05, f - f2) * 0.75);
          gl_FragColor = vec4(c, 1.0);
        }` });
  }

  // ---- The painted frame ---------------------------------------------------------
  // main picture, a soft quarter-size bloom, then one brush pass.  Bats (circles in
  // pixels, only the ones you can see) keep fine detail.
  const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
  const MAXB = 8;
  class Frame {
    constructor(renderer) {
      this.r = renderer; this.scene = new T.Scene(); this.cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
      this.quad = new T.Mesh(new T.PlaneGeometry(2, 2)); this.quad.frustumCulled = false; this.scene.add(this.quad);
      const o = { minFilter: T.LinearFilter, magFilter: T.LinearFilter };
      this.main = new T.WebGLRenderTarget(4, 4, { ...o, samples: 4 });
      this.b1 = new T.WebGLRenderTarget(4, 4, { ...o, depthBuffer: false }); this.b2 = new T.WebGLRenderTarget(4, 4, { ...o, depthBuffer: false });
      const mat = (u, fs, defines = {}) => new T.ShaderMaterial({ uniforms: u, defines, vertexShader: VS, fragmentShader: fs, depthTest: false, depthWrite: false, toneMapped: false });
      this.mBright = mat({ t: { value: null }, px: { value: new T.Vector2() } }, 'varying vec2 vUv; uniform sampler2D t; uniform vec2 px; void main(){ vec3 c = vec3(0.0); for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++) c += texture2D(t, vUv + (vec2(x, y) * 2.0 - 1.0) * px).rgb; c *= 0.25; gl_FragColor = vec4(c * smoothstep(0.62, 1.0, max(c.r, max(c.g, c.b))), 1.0); }');
      this.mBlur = mat({ t: { value: null }, d: { value: new T.Vector2() } }, 'varying vec2 vUv; uniform sampler2D t; uniform vec2 d; void main(){ vec3 c = texture2D(t, vUv).rgb * 0.2; c += (texture2D(t, vUv + d * 1.4).rgb + texture2D(t, vUv - d * 1.4).rgb) * 0.18; c += (texture2D(t, vUv + d * 3.5).rgb + texture2D(t, vUv - d * 3.5).rgb) * 0.14; c += (texture2D(t, vUv + d * 6.5).rgb + texture2D(t, vUv - d * 6.5).rgb) * 0.08; gl_FragColor = vec4(c, 1.0); }');
      const paint = (R) => mat({ t: { value: null }, b: { value: null }, px: { value: new T.Vector2() }, uK: { value: 1 }, uB: { value: Array.from({ length: MAXB }, () => new T.Vector3(0, 0, -1)) } }, /* glsl */`
        varying vec2 vUv; uniform sampler2D t, b; uniform vec2 px; uniform float uK; uniform vec3 uB[${MAXB}];
        float lum(vec3 c){ return dot(c, vec3(0.299, 0.587, 0.114)); }
        float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
        float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
        void main(){
          vec2 pix = vUv / px; vec3 c0 = texture2D(t, vUv).rgb, c = c0;
          float keep = 0.0; for (int i = 0; i < ${MAXB}; i++) if (uB[i].z > 0.0) keep = max(keep, 1.0 - smoothstep(0.75, 1.15, distance(pix, uB[i].xy) / uB[i].z));
          #if BR > 0
            vec2 e = px * 1.6;
            float l = lum(texture2D(t, vUv - vec2(e.x, 0)).rgb), r = lum(texture2D(t, vUv + vec2(e.x, 0)).rgb), d = lum(texture2D(t, vUv - vec2(0, e.y)).rgb), u = lum(texture2D(t, vUv + vec2(0, e.y)).rgb);
            vec2 g = vec2(r - l, u - d); float wander = (n(pix * 0.012) - 0.5) * 3.0;
            vec2 dir = length(g) > 0.014 ? normalize(vec2(-g.y, g.x)) : vec2(cos(wander), sin(wander));
            vec2 A = dir * px * 1.5 * uK, B = vec2(-dir.y, dir.x) * px * 0.95 * uK; vec3 best = vec3(0.0); float ws = 0.0;
            for (int q = 0; q < 4; q++) {
              vec2 sg = vec2(q == 0 || q == 3 ? -1.0 : 1.0, q < 2 ? -1.0 : 1.0); vec3 m = vec3(0.0), s = vec3(0.0);
              for (int j = 0; j <= BR; j++) for (int i = 0; i <= BR; i++) { vec3 x = texture2D(t, vUv + A * float(i) * sg.x + B * float(j) * sg.y).rgb; m += x; s += x * x; }
              float N = float((BR + 1) * (BR + 1)); m /= N; s = abs(s / N - m * m); float w = 1.0 / (1.0 + pow((s.r + s.g + s.b) * 900.0, 2.4)); best += m * w; ws += w;
            }
            c = mix(best / max(ws, 1e-5), c0, keep * 0.88);
          #endif
          c += texture2D(b, vUv).rgb * 0.34;
          float L = lum(c); c = mix(c, c * c * (3.0 - 2.0 * min(c, 1.0)), 0.30); L = lum(c);
          c = mix(vec3(L), c, 1.10);
          c = mix(c, c * vec3(0.88, 0.97, 1.14) + vec3(0.004, 0.008, 0.02), 1.0 - smoothstep(0.0, 0.42, L));
          c = mix(c, c * vec3(1.05, 1.01, 0.94), smoothstep(0.5, 1.0, L));
          c *= 1.0 + ((n(pix * 0.9) - 0.5) * 0.5 + (h(floor(pix)) - 0.5) * 0.2) * 0.05 * (1.0 - keep);
          vec2 v = vUv - 0.5; c *= 1.0 - dot(v, v) * 0.62;
          gl_FragColor = vec4(c, 1.0);
        }`, { BR: R });
      this.mPaint = [paint(0), paint(2), paint(3)];
      const want = /[?&]paint=([0-2])/.exec(location.search);
      const q = window.EchoPrefs?.get('quality');
      this.fixed = !!want || q === 'high' || q === 'low'; this.level = want ? +want[1] : q === 'low' ? 0 : 2;
      if (!want) window.EchoPrefs?.on((k, v) => { if (k === 'quality') { this.fixed = v !== 'auto'; this.level = v === 'low' ? 0 : 2; } });
      this.slow = 0; this.fast = 0; this.last = 0; this.cap = [620, 760, 1000];
    }
    // how many canvas pixels per CSS pixel: the painted frame never needs a phone's full 3x
    ratio(H) { return Math.min(window.devicePixelRatio || 1, 2, this.cap[this.level] / Math.max(1, H)); }
    // steps the brush down when the device can't keep up (about two seconds of slow frames)
    watch(H) {
      const now = performance.now(), dt = now - this.last; this.last = now;
      if (this.fixed || dt > 400 || dt <= 0) return false;
      this.slow = dt > 24 ? this.slow + dt : Math.max(0, this.slow - dt * 1.5);
      if (this.slow > 2200 && this.level > 0) { this.level--; this.slow = 0; return true; }
      return false;
    }
    pass(m, target) { this.quad.material = m; this.r.setRenderTarget(target); this.r.render(this.scene, this.cam); }
    render(scene, camera, bats = []) {
      const r = this.r, s = r.getDrawingBufferSize(this.sz = this.sz || new T.Vector2()), w = s.x, h = s.y;
      if (this.w !== w || this.h !== h || this.at !== this.level) {
        this.w = w; this.h = h; this.at = this.level; this.main.samples = this.level ? 4 : 0; this.main.dispose(); this.main.setSize(w, h);
        this.b1.setSize(Math.max(2, w >> 2), Math.max(2, h >> 2)); this.b2.setSize(Math.max(2, w >> 2), Math.max(2, h >> 2));
        for (const m of this.mPaint) { m.uniforms.px.value.set(1 / w, 1 / h); m.uniforms.uK.value = Math.max(0.7, h / 900); }
      }
      r.setRenderTarget(this.main); r.render(scene, camera);
      this.mBright.uniforms.t.value = this.main.texture; this.mBright.uniforms.px.value.set(1 / w, 1 / h); this.pass(this.mBright, this.b1);
      for (const k of [1, 2.2]) {
        this.mBlur.uniforms.t.value = this.b1.texture; this.mBlur.uniforms.d.value.set(k / this.b1.width, 0); this.pass(this.mBlur, this.b2);
        this.mBlur.uniforms.t.value = this.b2.texture; this.mBlur.uniforms.d.value.set(0, k / this.b1.height); this.pass(this.mBlur, this.b1);
      }
      const m = this.mPaint[this.level]; m.uniforms.t.value = this.main.texture; m.uniforms.b.value = this.b1.texture;
      for (let i = 0; i < MAXB; i++) { const q = bats[i]; m.uniforms.uB.value[i].set(q ? q.x * w : 0, q ? q.y * h : 0, q ? q.r * h : -1); }
      this.pass(m, null);
    }
  }

  window.EchoPaint = {
    PAL, U, loadKit, brush, setPalette, kitMaterial, floorMaterial, backMaterial, cloudMaterial, Frame,
    get kit() { return geos; },
    whenKit(f) { if (geos) f(); else onKit.push(f); },
  };
})();
