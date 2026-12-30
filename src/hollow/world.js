// Everything in The Hollow besides rock: props, water, glyph stones, the crystal
// veil, the Moon Gate, starseeds, glow sources and things that react to sound.
import * as THREE from 'three';
import { echoUniforms, ECHO_GLSL, MAX_GLOWS, echoify } from './echo.js';

const _v = new THREE.Vector3(), _w = new THREE.Vector3(), _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _s = new THREE.Vector3();

export class World {
  constructor(scene, A, field, echo, sound) {
    this.scene = scene; this.field = field; this.echo = echo; this.sound = sound;
    this.L = A.layout; this.time = 0;
    const mk = (n) => new THREE.Vector3(...this.L.markers[n]);
    this.props = {};
    if (A.props) A.props.scene.traverse((o) => { if (o.isMesh) this.props[o.name] = o; });
    if (A.hero) A.hero.scene.traverse((o) => { if (o.isMesh) this.props[o.name] = o; });          // the hero rocks
    this.glows = [];           // {pos, radius, color, base, amp, phase, react}
    this.reactors = [];        // things that answer a passing wavefront
    this.instanced = [];

    this.pool(mk('pool'));
    this.waterfall(mk('waterfall_top'), mk('waterfall_bottom'));
    this.moreFalls(mk('pool'));
    this.shafts();
    this.scatter(A.scatter);
    this.glyphStones(mk);
    this.seeds();
    this.veil(mk('veil'));
    this.gate(mk('moon_gate'));
    this.monument(mk('monument'));
    this.moonlight();
    this.skylight();
    this.dust();
    this.halos();
    echo.listeners.push((ping) => { ping.time = ping.t0; });
  }

  // ---- props -----------------------------------------------------------
  propMat(o, rim = 0.6) {
    const m = o.material.clone();
    m.userData.echo = true;
    return echoify(m, { rim, glow: true, grain: o.material.name !== 'living' });
  }
  scatter(sc) {
    if (!sc) return;
    for (const [name, mats] of Object.entries(sc.instances)) {
      const src = this.props[name];
      if (!src) { console.warn('no prop', name); continue; }
      const mat = this.propMat(src, sc.rim?.[name] ?? 0.5);
      // one instanced batch per 32 m cell, so whole batches can be culled
      const cells = new Map();
      const roost = this.L.markers.spawn;
      for (let i = 0; i < mats.length; i += 16) {
        // keep the ceiling clear around the spot where Moka first hangs
        if (Math.hypot(mats[i + 12] - roost[0], mats[i + 13] - roost[1], mats[i + 14] - roost[2]) < 4.6) continue;
        const key = [12, 13, 14].map((k) => Math.floor(mats[i + k] / 32)).join();
        if (!cells.has(key)) cells.set(key, []);
        cells.get(key).push(mats.slice(i, i + 16));
      }
      for (const list of cells.values()) {
        const im = new THREE.InstancedMesh(src.geometry, mat, list.length);
        list.forEach((a, i) => im.setMatrixAt(i, _m.fromArray(a)));
        im.computeBoundingSphere(); im.name = name;
        this.scene.add(im); this.instanced.push(im);
      }
    }
    for (const g of sc.glows || []) {
      this.glows.push({ pos: new THREE.Vector3(...g.pos), radius: g.radius, color: new THREE.Color(...g.color), base: g.base, amp: g.amp ?? 0.15, phase: Math.random() * 6.28, pulse: 0, react: g.react ?? 0, note: g.note });
    }
    for (const g of this.glows) if (g.react) this.reactors.push(g);
  }
  addMesh(name, pos, scale = 1, rotY = 0) {
    const src = this.props[name];
    const mesh = src ? new THREE.Mesh(src.geometry, this.propMat(src)) :
      new THREE.Mesh(new THREE.DodecahedronGeometry(0.6), echoify(new THREE.MeshStandardMaterial({ color: 0x8a7a66 })));
    mesh.position.copy(pos); mesh.scale.setScalar(scale); mesh.rotation.y = rotY;
    this.scene.add(mesh);
    return mesh;
  }

  // ---- water -----------------------------------------------------------
  pool(c) {
    this.waterBox = { min: { x: c.x - 19, z: c.z - 13 }, max: { x: c.x + 19, z: c.z + 14 }, y: c.y };
    this.waterMat = new THREE.ShaderMaterial({
      transparent: true,
      uniforms: Object.assign({ uC: { value: c } }, echoUniforms),
      vertexShader: 'varying vec3 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.0); vW=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }',
      fragmentShader: /* glsl */`
        precision highp sampler3D;
        varying vec3 vW; uniform vec3 uC;
        ${ECHO_GLSL}
        void main(){
          if (uCutOn > 0.5 && dot(vW, uCut.xyz) < uCut.w) discard;
          // ripples: slow waves plus rings from where sound touches the water
          float t = uTime;
          vec2 p = vW.xz;
          float h = sin(p.x*1.3+t*0.9)*0.3 + sin(p.y*1.7-t*0.7)*0.3 + sin((p.x+p.y)*2.3+t*1.3)*0.2;
          float hx = cos(p.x*1.3+t*0.9)*0.39 + cos((p.x+p.y)*2.3+t*1.3)*0.46;
          float hy = cos(p.y*1.7-t*0.7)*0.51 + cos((p.x+p.y)*2.3+t*1.3)*0.46;
          vec3 n = normalize(vec3(-hx*0.05, 1.0, -hy*0.05));
          vec3 V = normalize(cameraPosition - vW);
          float fres = 0.04 + 0.96*pow(1.0 - clamp(dot(n,V),0.0,1.0), 5.0);
          vec3 eCol; vec4 e = echoReveal(vW, n, eCol);
          vec3 gl = glowLight(vW + n*0.5, reflect(-V, n));
          vec3 z = zoneTint(vW);
          float depthW = smoothstep(0.0, 3.2, -sdfAt(vW - vec3(0.0, 0.6, 0.0)));
          vec3 deep = mix(z * vec3(0.30, 0.42, 0.36), z * vec3(0.05, 0.13, 0.17), depthW) * uDusk;      // jade shallows, ink depths
          // brushed reflections: broken vertical strokes of the light behind the water
          vec2 vd = normalize(vW.xz - cameraPosition.xz), sd = vec2(-vd.y, vd.x);
          float str = sin(dot(p, sd) * 1.9 + sin(dot(p, vd) * 2.6 + t * 0.9) * 0.9) * sin(dot(p, sd) * 0.73 + 1.3);
          deep += z * smoothstep(0.35, 0.8, str + h * 0.35) * (0.10 + 0.45 * fres) * uDusk;
          deep += vec3(0.75, 0.95, 1.0) * smoothstep(0.93, 1.0, str * 0.9 + h * 0.4) * 0.22;
          vec3 col = deep + gl * (0.1 + fres*0.9) + eCol*(e.x*0.35*fres + e.y*0.5 + e.z*0.25);
          float shore = smoothstep(0.0, 0.8, -sdfAt(vW));
          col += vec3(0.1,0.35,0.35)*(1.0-shore)*0.25*(0.5+0.5*sin(t*1.5+h*3.0));
          gHazeP = vW; col = echoFog(col, distance(cameraPosition, vW), e.w);
          gl_FragColor = vec4(col, 0.92);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const g = new THREE.CircleGeometry(1, 48); g.rotateX(-Math.PI / 2);
    const m = new THREE.Mesh(g, this.waterMat);
    m.scale.set(21, 1, 15); m.position.copy(c); m.renderOrder = 2;
    this.scene.add(m);
  }

  waterfall(top, bottom) {
    const h = top.y - bottom.y;
    const g = new THREE.PlaneGeometry(4.6, h, 12, 24);
    const pos = g.attributes.position;
    for (let i = 0; i < pos.count; i++) { // slight curve outwards as it falls
      const v = 0.5 - pos.getY(i) / h;    // 0 top .. 1 bottom
      pos.setZ(i, Math.pow(v, 0.6) * 2.2 + Math.sin(pos.getX(i) * 1.2) * 0.2);
    }
    g.computeVertexNormals();
    this.fallMat = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, side: THREE.DoubleSide,
      uniforms: Object.assign({}, echoUniforms),
      vertexShader: 'varying vec2 vUv; varying vec3 vW; void main(){ vUv=uv; vec4 w=modelMatrix*vec4(position,1.0); vW=w.xyz; gl_Position=projectionMatrix*viewMatrix*w; }',
      fragmentShader: /* glsl */`
        precision highp sampler3D;
        varying vec2 vUv; varying vec3 vW;
        ${ECHO_GLSL}
        float n2(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f);
          float a=echoHash(vec3(i,1.0)), b=echoHash(vec3(i+vec2(1,0),1.0)), c=echoHash(vec3(i+vec2(0,1),1.0)), d=echoHash(vec3(i+vec2(1,1),1.0));
          return mix(mix(a,b,f.x), mix(c,d,f.x), f.y); }
        void main(){
          if (uCutOn > 0.5 && dot(vW, uCut.xyz) < uCut.w) discard;
          float fall = 1.0 - vUv.y;
          float speed = uTime * (3.0 + fall*2.0);
          float across = (vW.x + vW.z) * 4.2, along = -vW.y * 0.28;
          float s = n2(vec2(across, speed * 0.9 - along)) * 0.6 + n2(vec2(across * 2.6, speed * 1.5 - along * 2.4)) * 0.4;
          float strands = smoothstep(0.42, 0.85, s);
          float edge = smoothstep(0.0, 0.32, vUv.x + s * 0.12) * smoothstep(1.0, 0.68, vUv.x - s * 0.12);
          float a = (0.10 + strands * 0.70) * edge * (0.75 + 0.25*fall);
          vec3 eCol; vec4 e = echoReveal(vW, vec3(0.0,0.0,1.0), eCol);
          vec3 z = zoneTint(vW);
          vec3 base = (z * 0.55 + vec3(0.02, 0.07, 0.09)) * (0.35 + strands * 1.5) * uDusk;     // painted ribbons of light
          base += vec3(0.55, 0.85, 0.95) * smoothstep(0.74, 0.86, s) * 0.35;
          vec3 col = base + glowLight(vW, vec3(0.0,0.2,1.0)) * 0.5 + eCol * (e.x*0.16 + e.y*0.4) * (0.3 + strands);
          gHazeP = vW; col = echoFog(col, distance(cameraPosition, vW), e.w);
          gl_FragColor = vec4(col, a);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    const mesh = new THREE.Mesh(g, this.fallMat);
    mesh.position.set((top.x + bottom.x) / 2, (top.y + bottom.y) / 2, top.z);
    mesh.rotation.y = Math.PI; // bulge toward the pool (-z is north in game axes)
    this.scene.add(mesh);
    this.fall = mesh;
    this.glows.push({ pos: bottom.clone().add(new THREE.Vector3(0, 1.5, 1)), radius: 16, color: new THREE.Color(0.16, 0.42, 0.46), base: 0.8, amp: 0.12, phase: 0, pulse: 0, react: 0 });
    this.mistAt(bottom, 6, 90);
  }
  mistAt(bottom, wide, n) {
    // mist sprites at the foot
    const mg = new THREE.BufferGeometry(); const p = new Float32Array(n * 3), r = new Float32Array(n);
    for (let i = 0; i < n; i++) { p[i * 3] = bottom.x + (Math.random() - 0.5) * wide; p[i * 3 + 1] = bottom.y + Math.random() * 2; p[i * 3 + 2] = bottom.z + (Math.random() - 0.5) * 3 + 1; r[i] = Math.random(); }
    mg.setAttribute('position', new THREE.BufferAttribute(p, 3)); mg.setAttribute('aR', new THREE.BufferAttribute(r, 1));
    const mist = new THREE.Points(mg, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: Object.assign({}, echoUniforms),
      vertexShader: 'attribute float aR; varying float vA; uniform float uTime; void main(){ float t=fract(uTime*0.18+aR); vec3 q=position+vec3(sin(aR*40.0+uTime)*0.6, t*3.5, cos(aR*30.0+uTime)*0.6); vA=(1.0-t)*t*4.0; vec4 mv=viewMatrix*vec4(q,1.0); gl_Position=projectionMatrix*mv; gl_PointSize=(60.0+80.0*aR)*2.0/max(1.0,-mv.z); }',
      fragmentShader: 'varying float vA; void main(){ float d=length(gl_PointCoord-0.5); gl_FragColor=vec4(0.25,0.5,0.55, smoothstep(0.5,0.0,d)*vA*0.09); }' }));
    mist.frustumCulled = false;
    this.scene.add(mist);
  }
  // thin ribbons of water that drop from the ceiling into the pool and off the ledges
  moreFalls(pool) {
    const up = new THREE.Vector3(0, 1, 0), dn = new THREE.Vector3(0, -1, 0);
    for (const [x, z, w] of [[80, -26, 1.5], [84.5, -31, 2.3], [100.5, -30.5, 2.6], [105, -24, 1.4], [97, -16.5, 0.9], [112, -12, 1.2], [72, -20, 1.1]]) {
      const o = new THREE.Vector3(x, -9, z);
      const h = this.field.raycast(o, up, 60, 0), g = this.field.raycast(o, dn, 40, 0);
      if (h < 3 || g < 0) continue;
      const top = o.y + h + 0.6, bot = Math.max(pool.y, o.y - g - 0.2), H = top - bot;
      const geo = new THREE.PlaneGeometry(w, H, 5, 14), P = geo.attributes.position;
      for (let i = 0; i < P.count; i++) { const f = 0.55 + 0.9 * (0.5 - P.getY(i) / H); P.setZ(i, Math.cos(P.getX(i) / w * 3.1) * w * 0.2); P.setX(i, P.getX(i) * f); }
      for (const turn of [0, Math.PI / 2]) { const m = new THREE.Mesh(geo, this.fallMat); m.position.set(x, (top + bot) / 2, z); m.rotation.y = turn + x; m.renderOrder = 3; this.scene.add(m); }
      this.mistAt(new THREE.Vector3(x, bot, z), w * 1.6, 26);
    }
  }
  // broad shafts of light with drifting edges, brushed in behind the haze
  shafts() {
    const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
      uniforms: Object.assign({ uC: { value: new THREE.Color(1, 1, 1) } }, echoUniforms),
      vertexShader: 'varying vec2 vUv; varying vec3 vW; varying vec3 vN; attribute vec3 color; varying vec3 vC; void main(){ vUv=uv; vC=color; vec4 w=modelMatrix*vec4(position,1.0); vW=w.xyz; vN=normalize(mat3(modelMatrix)*normal); gl_Position=projectionMatrix*viewMatrix*w; }',
      fragmentShader: `precision highp sampler3D; varying vec2 vUv; varying vec3 vW, vN, vC; ${ECHO_GLSL}
        void main(){
          if (uCutOn > 0.5 && dot(vW, uCut.xyz) < uCut.w) discard;
          vec3 V = normalize(cameraPosition - vW);
          float body = pow(abs(dot(normalize(vN), V)), 3.2) * 0.62;
          float rays = 0.45 + 0.55 * smoothstep(-0.2, 0.7, sin(vUv.x * 31.0 + sin(uTime * 0.11 + vUv.x * 9.0) * 1.5) * sin(vUv.x * 13.0 - uTime * 0.07));
          float len = smoothstep(0.0, 0.30, vUv.y) * (0.55 + 0.45 * vUv.y) * smoothstep(1.0, 0.72, vUv.y);
          float near = smoothstep(1.5, 7.0, distance(cameraPosition, vW));
          gl_FragColor = vec4(vC * body * rays * len * near * uDusk, 1.0);
        }` });
    const shaft = (top, bottom, r0, r1, c) => {
      const t = new THREE.Vector3(...top), b = new THREE.Vector3(...bottom), h = t.distanceTo(b);
      const g = new THREE.CylinderGeometry(r0, r1, h, 22, 1, true), n = g.attributes.position.count, col = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) col.set(c, i * 3);
      g.setAttribute('color', new THREE.BufferAttribute(col, 3));
      const m = new THREE.Mesh(g, mat); m.position.copy(t).add(b).multiplyScalar(0.5);
      m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), t.clone().sub(b).normalize()); m.renderOrder = 4; this.scene.add(m);
    };
    shaft([82, 40, -23], [100, -15, -5], 3.4, 11.0, [0.24, 0.20, 0.13]);      // the skylight: the hall's one big light
    shaft([86, 40, -21], [103, -14, -8], 1.2, 4.0, [0.26, 0.21, 0.13]);
    shaft([94, 38, -19], [90, -15, -24], 3.0, 8.0, [0.06, 0.12, 0.15]);
    shaft([78, 23, 10], [73, -15, 2], 1.6, 6.0, [0.13, 0.19, 0.31]);
    shaft([112, 20, 12], [122, -10, 12], 1.6, 6.5, [0.30, 0.18, 0.09]);
    shaft([64, -6, 58], [58, -31, 66], 1.4, 6.5, [0.15, 0.24, 0.12]);
    shaft([54, -8, 70], [50, -31, 73], 0.8, 3.4, [0.13, 0.22, 0.14]);
  }

  // ---- singing stones ----------------------------------------------------
  glyphStones(mk) {
    this.glyphs = ['falls', 'garden', 'crown'].map((id, i) => {
      const pos = mk('glyph_' + id);
      const mesh = this.addMesh('glyph_stone', pos, 1, i * 2.1);
      const g = { id, position: pos, mesh, on: false, t: 0 };
      const glow = { pos: pos.clone().add(new THREE.Vector3(0, 0.8, 0)), radius: 9, color: new THREE.Color(1.0, 0.62, 0.3), base: 0.25, amp: 0.25, phase: i, pulse: 0, react: 0 };
      g.glow = glow; this.glows.push(glow);
      return g;
    });
  }
  hitGlyph(g) {
    if (g.on) return;
    g.on = true; g.t = 0; g.glow.base = 1.6; g.glow.pulse = 2;
    this.echo.emit(g.position.clone().add(new THREE.Vector3(0, 0.8, 0)), 'pulse', this.time, new THREE.Color(1, 0.7, 0.4));
    this.onGlyph?.(g.id);
  }

  seeds() {
    this.seedList = this.L.starseeds.map((p, i) => {
      const pos = new THREE.Vector3(...p);
      const mesh = this.addMesh('starseed', pos, 1);
      const glow = { pos, radius: 5, color: new THREE.Color(0.65, 0.5, 1.0), base: 0.35, amp: 0.3, phase: i * 1.7, pulse: 0, react: 0 };
      this.glows.push(glow);
      return { i, pos, mesh, glow, got: false };
    });
  }

  // a wall of thin resonant crystal: only a CALL (the low, long squeak) shatters it
  veil(pos) {
    this.veilPos = pos; this.veilOn = true;
    this.veilMesh = this.addMesh('crystal_veil', pos, 1);
    const g = { pos: pos.clone(), radius: 8, color: new THREE.Color(0.55, 0.3, 1.0), base: 0.5, amp: 0.2, phase: 0, pulse: 0, react: 1, note: 5 };
    this.glows.push(g); this.reactors.push(g); this.veilGlow = g;
  }
  shatterVeil(origin) {
    this.veilOn = false; this.veilMesh.visible = false; this.veilGlow.base = 0; this.veilGlow.pulse = 3;
    this.sound?.shatter(this.veilPos);
    // shards
    const geo = this.props['crystal_shard']?.geometry || new THREE.TetrahedronGeometry(0.18);
    const src = this.props['crystal_shard'];
    const mat = src ? this.propMat(src, 1.2) : echoify(new THREE.MeshStandardMaterial({ color: 0x9a70ff, emissive: 0x5a30c0 }), { rim: 1.2 });
    const n = 60;
    this.shards = new THREE.InstancedMesh(geo, mat, n);
    this.shards.frustumCulled = false;
    this.shardData = Array.from({ length: n }, () => ({
      p: this.veilPos.clone().add(new THREE.Vector3((Math.random() - 0.5) * 5, (Math.random() - 0.5) * 1.2, (Math.random() - 0.5) * 5)),
      v: new THREE.Vector3((Math.random() - 0.5) * 6, -1 - Math.random() * 3, (Math.random() - 0.5) * 6),
      r: new THREE.Euler(Math.random() * 6, Math.random() * 6, 0), w: (Math.random() - 0.5) * 8, s: 0.5 + Math.random(), t: 0 }));
    this.scene.add(this.shards);
  }

  gate(pos) {
    this.gatePos = pos; this.gateOpen = false; this.gateT = 0;
    this.gateMesh = this.addMesh('moon_gate', pos, 1, Math.PI / 2);
    this.gateGlow = { pos: pos.clone().add(new THREE.Vector3(-1.5, 0, 0)), radius: 9, color: new THREE.Color(1.0, 0.65, 0.35), base: 0.15, amp: 0.1, phase: 2, pulse: 0, react: 0 };
    this.glows.push(this.gateGlow);
  }
  openGate() { this.gateOpen = true; this.gateGlow.base = 1.2; this.gateGlow.pulse = 3; this.sound?.gate(this.gatePos); }

  monument(pos) {
    this.monumentPos = pos;
    this.monumentGlow = { pos: pos.clone().add(new THREE.Vector3(0, 3.5, 0)), radius: 14, color: new THREE.Color(1.0, 0.6, 0.3), base: 0.35, amp: 0.15, phase: 1, pulse: 0, react: 1, note: 0 };
    this.glows.push(this.monumentGlow); this.reactors.push(this.monumentGlow);
  }

  // moonlight at the exit shaft and a thin beam through the ceiling crack
  moonlight() {
    const ex = new THREE.Vector3(...this.L.markers.exit);
    this.glows.push({ pos: ex.clone().add(new THREE.Vector3(0, -10, 0)), radius: 70, color: new THREE.Color(0.35, 0.45, 0.7), base: 1.4, amp: 0.0, phase: 0, pulse: 0, react: 0, far: true });
    const beam = (top, bottom, r, a) => {
      const h = top.y - bottom.y;
      const g = new THREE.CylinderGeometry(r * 0.7, r, h, 20, 1, true);
      const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
        uniforms: Object.assign({ uA: { value: a } }, echoUniforms),
        vertexShader: 'varying vec2 vUv; varying vec3 vN; varying vec3 vV; void main(){ vUv=uv; vec4 mv=modelViewMatrix*vec4(position,1.0); vN=normalize(normalMatrix*normal); vV=normalize(-mv.xyz); gl_Position=projectionMatrix*mv; }',
        fragmentShader: 'varying vec2 vUv; varying vec3 vN; varying vec3 vV; uniform float uA; uniform float uTime; void main(){ float f=pow(abs(dot(vN,vV)),1.8); float y=smoothstep(0.0,0.35,vUv.y); float n=0.85+0.15*sin(vUv.x*40.0+uTime*0.2); gl_FragColor=vec4(vec3(0.45,0.6,0.95)*f*y*n*uA,1.0); }' }));
      m.position.set((top.x + bottom.x) / 2, (top.y + bottom.y) / 2, (top.z + bottom.z) / 2);
      m.lookAt(top); m.rotateX(Math.PI / 2);
      this.scene.add(m);
    };
    const crack = this.L.starseeds[2];
    beam(new THREE.Vector3(crack[0] + 0.5, crack[1] + 2, crack[2]), new THREE.Vector3(79, -14, 8), 1.6, 0.18);
    beam(new THREE.Vector3(ex.x, ex.y + 10, ex.z), new THREE.Vector3(ex.x, ex.y - 30, ex.z), 3.2, 0.25);
    // the sky at the top of the exit
    const sky = new THREE.Mesh(new THREE.CircleGeometry(30, 48), new THREE.ShaderMaterial({
      uniforms: { uTime: echoUniforms.uTime },
      vertexShader: 'varying vec2 vP; void main(){ vP=position.xy; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
      fragmentShader: /* glsl */`
        varying vec2 vP; uniform float uTime;
        float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float n(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x), mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x), f.y); }
        void main(){
          vec3 c = mix(vec3(0.012,0.02,0.06), vec3(0.03,0.06,0.14), smoothstep(9.0, 0.0, length(vP - vec2(1.6, 1.2))));
          vec2 g = floor(vP * 5.0); vec2 q = fract(vP * 5.0) - 0.5; float r = h(g);
          c += step(0.86, r) * smoothstep(0.12, 0.0, length(q - (vec2(h(g+3.0), h(g+7.0)) - 0.5) * 0.7)) * (0.5 + 0.5 * sin(uTime * (1.0 + r * 2.0) + r * 60.0)) * vec3(0.8, 0.9, 1.0);
          vec2 m = vP - vec2(1.6, 1.2); float d = length(m);
          float disc = smoothstep(1.55, 1.5, d);
          float mare = n(m * 1.6 + 4.0) * 0.6 + n(m * 4.0) * 0.4;
          c = mix(c, vec3(0.95, 0.93, 0.84) * (0.75 + 0.5 * mare), disc);
          c += vec3(0.35, 0.42, 0.6) * exp(-max(0.0, d - 1.5) * 0.7) * (1.0 - disc) * 0.55;
          float cl = n(vP * 0.22 + vec2(uTime * 0.03, 0.0)) * 0.6 + n(vP * 0.6 - vec2(uTime * 0.02, 0.0)) * 0.4;
          c = mix(c, vec3(0.10, 0.13, 0.22), smoothstep(0.52, 0.85, cl) * 0.55);
          gl_FragColor = vec4(c, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }` }));
    sky.position.set(ex.x, ex.y + 14, ex.z); sky.rotation.x = Math.PI / 2;
    this.scene.add(sky);
    this.glows.push({ pos: new THREE.Vector3(79, -12, 8), radius: 9, color: new THREE.Color(0.4, 0.55, 0.85), base: 0.9, amp: 0.05, phase: 0, pulse: 0, react: 0 });
  }

  // the open well above the falls: a pale painted sky behind a rim of roots
  skylight() {
    const sky = new THREE.Mesh(new THREE.CircleGeometry(16, 48), new THREE.ShaderMaterial({ uniforms: { uTime: echoUniforms.uTime },
      vertexShader: 'varying vec2 vP; void main(){ vP=position.xy; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
      fragmentShader: /* glsl */`
        varying vec2 vP; uniform float uTime;
        float h(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
        float n(vec2 p){ vec2 i=floor(p), f=fract(p); f=f*f*(3.0-2.0*f); return mix(mix(h(i),h(i+vec2(1,0)),f.x), mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x), f.y); }
        void main(){
          float r = length(vP), a = atan(vP.y, vP.x);
          float cl = n(vP * 0.35 + uTime * 0.02) * 0.6 + n(vP * 0.9) * 0.4;
          vec3 c = mix(vec3(1.9, 1.55, 1.05), vec3(0.62, 0.86, 0.90), smoothstep(1.0, 11.0, r + (cl - 0.5) * 7.0));
          // leaves and boughs lean in from the edge, darker the nearer they are
          float b1 = 9.2 - n(vec2(a * 5.0, 1.0)) * 3.4 - n(vec2(a * 17.0, 4.0)) * 1.4 - n(vP * 1.8) * 1.6;
          float b2 = 11.0 - n(vec2(a * 4.0, 9.0)) * 3.0 - n(vec2(a * 21.0, 7.0)) * 1.2 - n(vP * 2.6 + 9.0) * 1.8;
          c = mix(c, vec3(0.20, 0.34, 0.22), smoothstep(b1, b1 + 0.25, r));
          c = mix(c, vec3(0.05, 0.10, 0.08), smoothstep(b2, b2 + 0.2, r));
          gl_FragColor = vec4(c, 1.0);
        }` }));
    sky.position.set(90, 43, -18); sky.rotation.x = Math.PI / 2; this.scene.add(sky);
  }

  // drifting motes that catch light
  dust() {
    const n = 700, p = new Float32Array(n * 3), r = new Float32Array(n);
    for (let i = 0; i < n; i++) { p[i * 3] = Math.random(); p[i * 3 + 1] = Math.random(); p[i * 3 + 2] = Math.random(); r[i] = Math.random(); }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('aR', new THREE.BufferAttribute(r, 1));
    this.dustM = new THREE.Points(g, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
      uniforms: Object.assign({ uCam: { value: new THREE.Vector3() } }, echoUniforms),
      vertexShader: /* glsl */`
        attribute float aR; varying float vL; uniform vec3 uCam;
        ${ECHO_GLSL}
        void main(){
          vec3 box = vec3(24.0, 14.0, 24.0);
          vec3 q = position * box + vec3(sin(uTime*0.1+aR*20.0), uTime*0.06*aR, cos(uTime*0.08+aR*30.0)) * 2.0;
          q = mod(q - uCam + box*0.5, box) - box*0.5 + uCam;
          vec3 c; vec4 e = echoReveal(q, vec3(0.0,1.0,0.0), c);
          vL = clamp(dot(glowLight(q, normalize(uCam - q)), vec3(0.4)) + e.x*0.5 + e.y, 0.0, 1.0);
          vec4 mv = viewMatrix * vec4(q,1.0);
          gl_Position = projectionMatrix * mv;
          gl_PointSize = min(7.0, (1.0 + 1.6*aR) * 14.0 / max(1.0, -mv.z)); vL *= smoothstep(1.2, 3.5, -mv.z) * 0.6;
        }`,
      fragmentShader: 'varying float vL; void main(){ float d=length(gl_PointCoord-0.5); gl_FragColor=vec4(vec3(0.6,0.85,0.95)*vL*smoothstep(0.5,0.1,d), 1.0); }' }));
    this.dustM.frustumCulled = false;
    this.scene.add(this.dustM);
  }

  // soft halos round every light source (one draw call instead of a bloom pass)
  halos() {
    const n = this.glows.length, p = new Float32Array(n * 3), c = new Float32Array(n * 3), s = new Float32Array(n);
    this.glows.forEach((g, i) => { p.set(g.pos.toArray(), i * 3); s[i] = g.far ? 0 : Math.min(5, g.radius * 0.36); });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(p, 3)); geo.setAttribute('aS', new THREE.BufferAttribute(s, 1));
    geo.setAttribute('aC', this.haloC = new THREE.BufferAttribute(c, 3)); this.haloC.setUsage(THREE.DynamicDrawUsage);
    this.halo = new THREE.Points(geo, new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uH: { value: 1 } },
      vertexShader: 'attribute float aS; attribute vec3 aC; varying vec3 vC; uniform float uH; void main(){ vec4 mv=modelViewMatrix*vec4(position,1.0); float d=max(0.5,-mv.z); vC=aC*exp(-0.02*d)*smoothstep(0.8,3.5,d); gl_Position=projectionMatrix*mv; gl_PointSize=min(uH*0.9, aS*uH*projectionMatrix[1][1]/d); }',
      fragmentShader: 'varying vec3 vC; void main(){ float d=length(gl_PointCoord-0.5)*2.0; float f=max(0.0,1.0-d); gl_FragColor=vec4(vC*f*f*f, 1.0); }' }));
    this.halo.frustumCulled = false; this.scene.add(this.halo);
  }

  // ---- runtime -----------------------------------------------------------
  onPing(origin, kind) { this.lastPing = { origin: origin.clone(), kind }; }

  update(dt, time, bat, camera) {
    this.time = time;
    for (const im of this.instanced) im.visible = im.boundingSphere.center.distanceTo(camera.position) - im.boundingSphere.radius < 72;
    this.dustM.material.uniforms.uCam.value.copy(camera.position);
    // sound-reactive things: the wavefront reaches them
    this.echo.sweep(time, this.reactors, (g, ping) => {
      if (ping.kind === 'pulse') return;
      g.pulse = Math.max(g.pulse, ping.kind === 'call' ? 1.6 : 0.8);
      if (g.note != null && Math.random() < 0.7) this.sound?.ring(g.pos, g.note, ping.kind === 'call' ? 0.5 : 0.25);
    });
    this.echo.sweep(time, this.glyphs, (g, ping, d) => {
      if (ping.kind === 'pulse' || g.on || (g.id === 'crown' && this.veilOn)) return;
      if (d < (ping.kind === 'call' ? 30 : 14) && this.field.clear(ping.origin, g.position.clone().add(new THREE.Vector3(0, 1.2, 0)), 0.05)) this.hitGlyph(g);
    });
    if (this.veilOn && this.lastPing && this.lastPing.kind === 'call') {
      const d = this.lastPing.origin.distanceTo(this.veilPos);
      if (d < 22) { this.lastPing.t = (this.lastPing.t ?? 0) + dt; if (this.lastPing.t > d / 22) { this.shatterVeil(this.lastPing.origin); this.lastPing = null; } }
      else this.lastPing = null;
    }
    // veil and gate block the way
    if (this.veilOn) this.block(bat, this.veilPos, 1.1, 4.2, 'y');
    if (!this.gateOpen || this.gateT < 0.6) this.block(bat, this.gatePos, 1.3, 4.5, 'x');
    if (bat.pos.y > 37 && Math.hypot(bat.pos.x - 90, bat.pos.z + 18) < 16) {
      bat.pos.y = 37; if (bat.vel.y > 0) bat.vel.y *= -0.2;
      if (!(this.skyT > time)) { this.skyT = time + 8; this.onSky?.(); }
    }
    // gate opening
    if (this.gateOpen && this.gateT < 1) {
      this.gateT = Math.min(1, this.gateT + dt / 4);
      this.gateMesh.position.y = this.gatePos.y - this.gateT * 6;
    }
    // shards
    if (this.shards) {
      let any = false;
      this.shardData.forEach((s, i) => {
        s.t += dt; if (s.t < 4) any = true;
        s.v.y -= 9 * dt; s.p.addScaledVector(s.v, dt); s.r.x += s.w * dt; s.r.y += s.w * 0.7 * dt;
        const fade = Math.max(0, 1 - s.t / 4);
        _m.compose(s.p, _q.setFromEuler(s.r), _s.setScalar(s.s * fade));
        this.shards.setMatrixAt(i, _m);
      });
      this.shards.instanceMatrix.needsUpdate = true;
      if (!any) { this.scene.remove(this.shards); this.shards = null; }
    }
    // seeds
    for (const s of this.seedList) {
      if (s.got) continue;
      s.mesh.rotation.y += dt * 1.2; s.mesh.position.y = s.pos.y + Math.sin(time * 1.5 + s.i) * 0.12;
      if (bat.pos.distanceTo(s.pos) < 1.4) {
        s.got = true; s.mesh.visible = false; s.glow.base = 0; s.glow.pulse = 2;
        this.onSeed?.(s.i);
      }
    }
    for (const g of this.glyphs) {
      g.t += dt;
      g.mesh.material.userData.glowGain.value = g.on ? 1.8 + Math.sin(time * 3) * 0.3 : 0.45 + Math.sin(time * 1.3) * 0.15;
    }
    this.glows.forEach((g, i) => {
      g.pulse = Math.max(0, g.pulse - dt * 0.9);
      const k = 0.085 * (g.base + g.pulse * 0.9);
      this.haloC.setXYZ(i, g.color.r * k, g.color.g * k, g.color.b * k);
    });
    this.haloC.needsUpdate = true; this.halo.material.uniforms.uH.value = this.viewH || 800;
  }

  block(bat, p, half, radius, axis) {
    const d = _v.subVectors(bat.pos, p);
    const along = d[axis];
    const across = Math.sqrt(d.lengthSq() - along * along);
    if (across > radius || Math.abs(along) > half) return;
    const s = along >= 0 ? 1 : -1;
    bat.pos[axis] = p[axis] + s * half;
    if (bat.vel[axis] * s < 0) bat.vel[axis] *= -0.3;
  }

  // the nearest glow sources light the cave this frame
  updateGlows(cam) {
    const scored = this.glows.map((g) => {
      const d = cam.distanceTo(g.pos) - g.radius * (g.far ? 1 : 0.6);
      return [d, g];
    }).sort((a, b) => a[0] - b[0]);
    const P = echoUniforms.uGlowP.value, C = echoUniforms.uGlowC.value;
    for (let i = 0; i < MAX_GLOWS; i++) {
      const g = scored[i]?.[1];
      if (!g) { C[i].w = 0; continue; }
      const k = g.base * (1 + Math.sin(this.time * 1.3 + g.phase) * g.amp) + g.pulse * 0.8;
      P[i].set(g.pos.x, g.pos.y, g.pos.z, g.radius * (1 + g.pulse * 0.15));
      C[i].set(g.color.r, g.color.g, g.color.b, k);
    }
  }
}
