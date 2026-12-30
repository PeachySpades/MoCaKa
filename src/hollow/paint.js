// The painted look: the 3D frame goes through a small set of screen passes that
// turn it into brushwork (a direction-following Kuwahara filter), with soft bloom,
// a colour grade and a canvas tooth.  Moka is masked so the face stays crisp.
//
// Also here: the painted cross-section that side view cuts through solid rock.
import * as THREE from 'three';
import { echoUniforms, ECHO_GLSL } from './echo.js';

const VS = 'varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';

export class Painter {
  constructor(renderer) {
    this.r = renderer;
    this.scene = new THREE.Scene();
    this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)); this.quad.frustumCulled = false;
    this.scene.add(this.quad);
    const half = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter };
    this.main = new THREE.WebGLRenderTarget(4, 4, { ...half, samples: 4 });
    this.b1 = new THREE.WebGLRenderTarget(4, 4, { ...half, depthBuffer: false });
    this.b2 = new THREE.WebGLRenderTarget(4, 4, { ...half, depthBuffer: false });
    this.ldr = new THREE.WebGLRenderTarget(4, 4, { minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false });
    const mat = (u, fs, defines = {}) => new THREE.ShaderMaterial({ uniforms: u, defines, vertexShader: VS, fragmentShader: fs, depthTest: false, depthWrite: false, toneMapped: false });
    this.mBright = mat({ t: { value: null }, px: { value: new THREE.Vector2() } }, /* glsl */`
      varying vec2 vUv; uniform sampler2D t; uniform vec2 px;
      void main(){
        vec3 c = vec3(0.0);
        for (int y = 0; y < 2; y++) for (int x = 0; x < 2; x++) c += min(texture2D(t, vUv + (vec2(x, y) * 2.0 - 1.0) * px).rgb, vec3(6.0));
        c *= 0.25; float l = max(c.r, max(c.g, c.b));
        gl_FragColor = vec4(c * smoothstep(0.35, 1.3, l), 1.0);
      }`);
    this.mBlur = mat({ t: { value: null }, d: { value: new THREE.Vector2() } }, /* glsl */`
      varying vec2 vUv; uniform sampler2D t; uniform vec2 d;
      void main(){
        vec3 c = texture2D(t, vUv).rgb * 0.19;
        c += (texture2D(t, vUv + d * 1.4).rgb + texture2D(t, vUv - d * 1.4).rgb) * 0.17;
        c += (texture2D(t, vUv + d * 3.4).rgb + texture2D(t, vUv - d * 3.4).rgb) * 0.125;
        c += (texture2D(t, vUv + d * 5.6).rgb + texture2D(t, vUv - d * 5.6).rgb) * 0.075;
        c += (texture2D(t, vUv + d * 8.6).rgb + texture2D(t, vUv - d * 8.6).rgb) * 0.035;
        gl_FragColor = vec4(c, 1.0);
      }`);
    this.mTone = mat({ t: { value: null }, b: { value: null } }, /* glsl */`
      varying vec2 vUv; uniform sampler2D t, b;
      vec3 aces(vec3 x){ return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
      void main(){
        vec4 s = texture2D(t, vUv);
        vec3 c = max(s.rgb, 0.0) + texture2D(b, vUv).rgb * 0.75;
        c = aces(c * 1.05);
        c = pow(c, vec3(1.0 / 2.2));
        gl_FragColor = vec4(c, clamp(s.a, 0.0, 1.0));      // alpha 0 = Moka
      }`);
    const kuwa = (R) => mat({ t: { value: null }, px: { value: new THREE.Vector2() }, uTime: echoUniforms.uTime, uK: { value: 1 } }, /* glsl */`
      varying vec2 vUv; uniform sampler2D t; uniform vec2 px; uniform float uTime, uK;
      float lum(vec3 c){ return dot(c, vec3(0.299, 0.587, 0.114)); }
      float h(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
      float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
      void main(){
        vec4 c0 = texture2D(t, vUv);
        // strokes follow the form: rotate the brush along the local edge
        vec2 e = px * 1.8;
        float l = lum(texture2D(t, vUv - vec2(e.x, 0)).rgb), r = lum(texture2D(t, vUv + vec2(e.x, 0)).rgb);
        float d = lum(texture2D(t, vUv - vec2(0, e.y)).rgb), u = lum(texture2D(t, vUv + vec2(0, e.y)).rgb);
        vec2 g = vec2(r - l, u - d);
        vec2 pix = vUv / px;
        float wander = (n(pix * 0.012) - 0.5) * 3.0;
        vec2 dir = length(g) > 0.012 ? normalize(vec2(-g.y, g.x)) : vec2(cos(wander), sin(wander));
        vec2 A = dir * px * 1.55 * uK, B = vec2(-dir.y, dir.x) * px * 0.95 * uK;
        vec3 best = vec3(0.0); float wsum = 0.0;
        for (int q = 0; q < 4; q++) {
          vec2 sg = vec2(q == 0 || q == 3 ? -1.0 : 1.0, q < 2 ? -1.0 : 1.0);
          vec3 m = vec3(0.0), s = vec3(0.0);
          for (int j = 0; j <= ${R}; j++) for (int i = 0; i <= ${R}; i++) {
            vec3 c = texture2D(t, vUv + A * float(i) * sg.x + B * float(j) * sg.y).rgb; m += c; s += c * c;
          }
          m /= float(${(R + 1) * (R + 1)}); s = abs(s / float(${(R + 1) * (R + 1)}) - m * m);
          float w = 1.0 / (1.0 + pow((s.r + s.g + s.b) * 900.0, 2.4));
          best += m * w; wsum += w;
        }
        vec3 c = best / max(wsum, 1e-5);
        c = mix(c0.rgb, c, mix(0.22, 1.0, smoothstep(0.15, 0.85, c0.a)));
        // grade: cool ink shadows, warm lights, a little more colour in the mid tones
        float L = lum(c);
        c = mix(c, c * c * (3.0 - 2.0 * c), 0.55); L = lum(c);
        c = mix(vec3(L), c, 1.22);
        c = mix(c, c * vec3(0.86, 0.97, 1.16) + vec3(0.004, 0.010, 0.024), 1.0 - smoothstep(0.0, 0.45, L));
        c = mix(c, c * vec3(1.05, 1.01, 0.93), smoothstep(0.5, 1.0, L));
        // bristle and canvas
        float br = n(vec2(dot(pix, dir) * 0.05, dot(pix, vec2(-dir.y, dir.x)) * 0.55)) - 0.5;
        float cv = (n(pix * 0.9) - 0.5) * 0.5 + (h(floor(pix)) - 0.5) * 0.25;
        c *= 1.0 + br * (0.03 + 0.07 * smoothstep(0.01, 0.05, length(g))) * c0.a + cv * 0.045;
        vec2 v = vUv - 0.5; c *= 1.0 - dot(v, v) * 0.75;
        gl_FragColor = vec4(c, 1.0);
      }`);
    this.mPaint = { high: kuwa(3), low: kuwa(2) };
    this.level = 'high';
  }
  // w, h: the size of the painted frame (the canvas is stretched to the window by CSS)
  setSize(w, h, level) {
    this.level = level; this.w = w; this.h = h;
    this.main.samples = level === 'high' ? 4 : 0; this.main.dispose();
    this.main.setSize(w, h); this.ldr.setSize(w, h);
    const bw = Math.max(2, w >> 2), bh = Math.max(2, h >> 2);
    this.b1.setSize(bw, bh); this.b2.setSize(bw, bh);
    for (const m of Object.values(this.mPaint)) { m.uniforms.px.value.set(1 / w, 1 / h); m.uniforms.uK.value = Math.max(0.7, h / 900); }
  }
  pass(mat, target) { this.quad.material = mat; this.r.setRenderTarget(target); this.r.render(this.scene, this.cam); }
  render(scene, camera) {
    const r = this.r;
    r.setRenderTarget(this.main); r.render(scene, camera);
    this.mBright.uniforms.t.value = this.main.texture; this.mBright.uniforms.px.value.set(1 / this.w, 1 / this.h); this.pass(this.mBright, this.b1);
    for (const k of [1, 2.2]) {
      this.mBlur.uniforms.t.value = this.b1.texture; this.mBlur.uniforms.d.value.set(k / this.b1.width, 0); this.pass(this.mBlur, this.b2);
      this.mBlur.uniforms.t.value = this.b2.texture; this.mBlur.uniforms.d.value.set(0, k / this.b1.height); this.pass(this.mBlur, this.b1);
    }
    this.mTone.uniforms.t.value = this.main.texture; this.mTone.uniforms.b.value = this.b1.texture; this.pass(this.mTone, this.ldr);
    const m = this.mPaint[this.level]; m.uniforms.t.value = this.ldr.texture; this.pass(m, null);
  }
}

// Side view slices the cave open.  This sheet stands on the slice and paints
// every part of it that is rock, so the cut always looks solid.
export function makeSection() {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(130, 90), new THREE.ShaderMaterial({
    uniforms: echoUniforms, side: THREE.DoubleSide,
    vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }',
    fragmentShader: /* glsl */`
      precision highp sampler3D;
      varying vec3 vW; uniform sampler2D tGrain;
      ${ECHO_GLSL}
      void main(){
        float d = sdfAt(vW);
        if (any(lessThan(vW, uSdfOrigin)) || any(greaterThan(vW, uSdfOrigin + uSdfExtent))) d = vW.y > uSdfOrigin.y + uSdfExtent.y ? -8.0 : 8.0;
        if (d < 0.02) discard;
        gl_FragColor = vec4(sectionPaint(vW, d), 1.0);
      }`,
  }));
  m.visible = false; m.frustumCulled = false;
  m.place = (cam, on) => {
    m.visible = on; if (!on) return;
    const c = echoUniforms.uCut.value, k = c.w - (cam.position.x * c.x + cam.position.y * c.y + cam.position.z * c.z);
    m.position.copy(cam.position).addScaledVector(new THREE.Vector3(c.x, c.y, c.z), k);
    m.lookAt(m.position.x - c.x, m.position.y - c.y, m.position.z - c.z);
  };
  return m;
}
