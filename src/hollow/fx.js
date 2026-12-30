// Marks that sound and blows leave in The Hollow: torn wedges at a hit, jaws of light at a
// bite, air off the wings, rings on the water, grit shaken from the ceiling by a call.
// The shapes are modelled in Blender (assets/fx/fx.glb).
import * as THREE from 'three';
import { echoUniforms } from './echo.js';

const _x = new THREE.Vector3(), _y = new THREE.Vector3(), _z = new THREE.Vector3(), _m = new THREE.Matrix4(), _p = new THREE.Vector3(), _d = new THREE.Vector3();
const out = (k) => 1 - (1 - k) ** 3;
const PALE = 0xf4eee2, TEAL = 0x8fe3d2, ROSE = 0xe27d6e;

export class Fx {
  constructor(scene, gltf, field, camera) {
    this.scene = scene; this.field = field; this.camera = camera; this.geo = {}; this.live = []; this.falls = [];
    gltf?.scene.traverse((o) => { if (o.isMesh) this.geo[o.name] = o.geometry; });
    // grit: one pool of soft points
    const n = this.n = 260, g = new THREE.BufferGeometry(); this.pp = new Float32Array(n * 3).fill(-999); this.pa = new Float32Array(n); this.ps = new Float32Array(n); this.grit = Array.from({ length: n }, () => ({ v: new THREE.Vector3(), t: 0, life: 0 })); this.gi = 0;
    g.setAttribute('position', new THREE.BufferAttribute(this.pp, 3)); g.setAttribute('aA', new THREE.BufferAttribute(this.pa, 1)); g.setAttribute('aS', new THREE.BufferAttribute(this.ps, 1));
    this.points = new THREE.Points(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uH: { value: 800 } },
      vertexShader: 'attribute float aA, aS; varying float vA; uniform float uH; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); vA = aA * smoothstep(0.5, 1.6, -mv.z); gl_Position = projectionMatrix * mv; gl_PointSize = clamp(aS * uH / max(0.6, -mv.z), 1.5, 26.0); }',
      fragmentShader: 'varying float vA; void main(){ float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(vec3(0.62, 0.52, 0.42), vA * smoothstep(0.5, 0.15, d)); }' }));
    this.points.frustumCulled = false; scene.add(this.points);
    // two ribbons of air behind the wingtips
    this.rib = [0, 1].map(() => {
      const N = 18, geo = new THREE.BufferGeometry(), pos = new Float32Array(N * 6), al = new Float32Array(N * 2), ix = []; for (let i = 0; i < N - 1; i++) { const a = i * 2; ix.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('aA', new THREE.BufferAttribute(al, 1)); geo.setIndex(ix);
      const mesh = new THREE.Mesh(geo, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, vertexShader: 'attribute float aA; varying float vA; void main(){ vA = aA; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }', fragmentShader: 'varying float vA; void main(){ gl_FragColor = vec4(0.78, 0.90, 0.95, vA); }' }));
      mesh.frustumCulled = false; scene.add(mesh); return { N, pos, al, mesh, pts: [] };
    });
  }
  mat(color, o = {}) {
    return new THREE.ShaderMaterial({ transparent: true, depthWrite: false, depthTest: o.depth !== false, side: THREE.DoubleSide, vertexColors: false, uniforms: { uC: { value: new THREE.Color(color) }, uA: { value: 1 }, uK: { value: 0 }, uTime: echoUniforms.uTime },
      vertexShader: 'attribute vec4 color; varying float vA; varying vec2 vU; void main(){ vA = color.a; vU = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform vec3 uC; uniform float uA, uK; varying float vA; varying vec2 vU; void main(){ float torn = sin(vU.x * 41.0) * 0.5 + sin(vU.x * 97.0 + vU.y * 7.0) * 0.5; float a = vA * uA * smoothstep(uK * 1.3 - 0.35, uK * 1.3, 0.5 + 0.5 * torn + vU.y * 0.2); gl_FragColor = vec4(uC, a); }' });
  }
  add(name, pos, basis, color, life, step, o) {
    const g = this.geo[name]; if (!g) return null; const m = new THREE.Mesh(g, this.mat(color, o)); m.position.copy(pos); if (basis) m.quaternion.setFromRotationMatrix(basis); m.frustumCulled = false; m.renderOrder = 5; this.scene.add(m);
    const e = { m, t: 0, life, step }; this.live.push(e); step(m, 0); return e;
  }
  // x along dir, y toward the lens: a flat shape turned to be read from the camera
  facing(pos, dir) { _x.copy(dir).normalize(); _y.subVectors(this.camera.position, pos); _y.addScaledVector(_x, -_y.dot(_x)); if (_y.lengthSq() < 1e-4) _y.set(0, 1, 0); _y.normalize(); _z.crossVectors(_x, _y); return _m.makeBasis(_x, _y, _z).clone(); }

  hit(pos, dir, color = ROSE, s = 1) {
    const B = this.facing(pos, dir), fade = (m, k) => { m.material.uniforms.uA.value = 0.8 * (1 - k * k); m.material.uniforms.uK.value = k; };
    this.add('fx_impact_burst', pos, B, color, 0.5, (m, k) => { m.scale.setScalar(s * (0.5 + 1.1 * out(k))); fade(m, k); });
    this.add('fx_impact_burst', pos, B, PALE, 0.32, (m, k) => { m.scale.setScalar(s * (0.35 + 0.7 * out(k))); fade(m, k); });
    this.add('fx_echo_ring', pos, B, PALE, 0.45, (m, k) => { m.scale.setScalar(s * (0.25 + 1.3 * out(k))); m.material.uniforms.uA.value = 0.30 * (1 - k); m.material.uniforms.uK.value = k * 0.8; });
    this.puff(pos, dir, 14, 3.5);
  }
  bite(pos, dir) {   // two jaws close along dir
    const B = this.facing(pos, dir);
    for (const sd of [1, -1]) this.add('fx_bite_arc', pos, B, PALE, 0.30, (m, k) => { const c = Math.min(1, k / 0.55); m.quaternion.setFromRotationMatrix(B); m.rotateY(sd * (1.25 - 1.05 * c * c * c) - Math.PI / 2); m.scale.setScalar(0.55); m.material.uniforms.uA.value = k < 0.6 ? 0.95 : 0.95 * (1 - (k - 0.6) / 0.4); });
  }
  gust(pos, dir) { const B = this.facing(pos, dir); _x.set(1, 0, 0).applyMatrix4(B); _y.set(0, 1, 0).applyMatrix4(B); const b = _m.makeBasis(_y.clone(), _x.clone(), _z.crossVectors(_y, _x)).clone(); this.add('fx_echo_ring', pos, b, PALE, 0.42, (m, k) => { m.scale.setScalar(0.25 + 0.8 * out(k)); m.material.uniforms.uA.value = 0.28 * (1 - k); m.material.uniforms.uK.value = k; }); }
  ripple(p, s = 1) { this.add('fx_echo_ring', p, null, 0xbfe6e2, 1.3, (m, k) => { m.scale.setScalar(s * (0.2 + 1.5 * out(k))); m.material.uniforms.uA.value = 0.42 * (1 - k); m.material.uniforms.uK.value = k * 0.5; }); }
  puff(p, dir, n, v) { for (let i = 0; i < n; i++) this.speck(p, _d.copy(dir).multiplyScalar(v * (0.3 + Math.random())).add(_p.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).multiplyScalar(v * 0.8)), 0.03 + Math.random() * 0.03, 0.4 + Math.random() * 0.6, 3); }
  speck(p, v, s, life, drag = 0.6) { const i = this.gi++ % this.n, q = this.grit[i]; q.v.copy(v); q.t = 0; q.life = life; q.drag = drag; this.pp[i * 3] = p.x; this.pp[i * 3 + 1] = p.y; this.pp[i * 3 + 2] = p.z; this.ps[i] = s; }
  // a call shakes grit loose where its front reaches the ceiling
  call(origin, kind, speed) {
    const n = kind === 'call' ? 16 : 7, far = kind === 'call' ? 20 : 11;
    for (let i = 0; i < n; i++) { const a = i / n * 6.283 + Math.random(), s = 0.25 + Math.random() * 0.9; _d.set(Math.cos(a) * s, 1, Math.sin(a) * s).normalize(); const t = this.field.raycast(origin, _d, far); if (t < far - 0.1) this.falls.push({ p: origin.clone().addScaledVector(_d, t - 0.15), t: t / speed, k: kind === 'call' ? 7 : 4 }); }
  }
  air(hands, k) {
    this.rib.forEach((r, j) => {
      const h = hands[j]; if (h && k > 0.03) r.pts.unshift({ p: h.clone(), k }); else if (r.pts.length) r.pts.pop(); if (r.pts.length > r.N) r.pts.length = r.N; r.mesh.visible = r.pts.length > 2; if (!r.mesh.visible) return;
      for (let i = 0; i < r.N; i++) { const q = r.pts[Math.min(i, r.pts.length - 1)], nx = r.pts[Math.min(i + 1, r.pts.length - 1)], f = i < r.pts.length ? 1 - i / r.pts.length : 0; _x.subVectors(q.p, nx.p); _y.subVectors(this.camera.position, q.p); _z.crossVectors(_x, _y); if (_z.lengthSq() < 1e-8) _z.set(0, 1, 0); _z.normalize().multiplyScalar(0.011 * f + 0.002);
        for (const sd of [0, 1]) { const o = (i * 2 + sd) * 3, g = sd ? 1 : -1; r.pos[o] = q.p.x + _z.x * g; r.pos[o + 1] = q.p.y + _z.y * g; r.pos[o + 2] = q.p.z + _z.z * g; r.al[i * 2 + sd] = 0.26 * f * f * q.k; } }
      r.mesh.geometry.attributes.position.needsUpdate = r.mesh.geometry.attributes.aA.needsUpdate = true;
    });
  }
  update(dt, H) {
    this.points.material.uniforms.uH.value = H || 800;
    for (const e of this.live) { e.t += dt; const k = Math.min(1, e.t / e.life); e.step(e.m, k); if (k >= 1) { this.scene.remove(e.m); e.m.material.dispose(); } } this.live = this.live.filter((e) => e.t < e.life);
    for (const f of this.falls) { f.t -= dt; if (f.t <= 0) for (let i = 0; i < f.k; i++) this.speck(_p.copy(f.p).add(_d.set((Math.random() - 0.5) * 0.7, 0, (Math.random() - 0.5) * 0.7)), _x.set((Math.random() - 0.5) * 0.3, -Math.random() * 0.8, (Math.random() - 0.5) * 0.3), 0.025 + Math.random() * 0.045, 1.6 + Math.random() * 1.2); } this.falls = this.falls.filter((f) => f.t > 0);
    if (dt > 0) for (let i = 0; i < this.n; i++) { const q = this.grit[i]; if (q.t >= q.life) { this.pa[i] = 0; continue; } q.t += dt; q.v.y -= 3.4 * dt; q.v.multiplyScalar(Math.exp(-q.drag * dt)); this.pp[i * 3] += q.v.x * dt; this.pp[i * 3 + 1] += q.v.y * dt; this.pp[i * 3 + 2] += q.v.z * dt; this.pa[i] = 0.75 * Math.min(1, q.t * 8) * (1 - q.t / q.life); }
    for (const a of ['position', 'aA', 'aS']) this.points.geometry.attributes[a].needsUpdate = true;
  }
}
export { PALE, TEAL, ROSE };
