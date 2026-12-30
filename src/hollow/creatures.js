// Life in The Hollow.
//
//  The Hush     a blind, pale climber that hunts by sound.  It sleeps until a
//               squeak (or a hard bump) is loud enough to reach it, crawls over
//               walls and ceilings to where the sound came from, listens, and
//               lunges at anything it hears close by.  Silence loses it.
//  Glowmoths    peaceful swarms around the light.  They burst away from squeaks
//               and drift back.  Moka can snap one up for a heart.
//
// When a wavefront passes the Hush, it leaves an "echo ghost": a silhouette of
// where it was at that instant, which fades while the real one keeps moving.
import * as THREE from 'three';
import { echoify } from './echo.js';

const _v = new THREE.Vector3(), _n = new THREE.Vector3(), _w = new THREE.Vector3(), _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _s = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);

export class Creatures {
  constructor(scene, A, field, echo, sound, world) {
    this.scene = scene; this.field = field; this.echo = echo; this.sound = sound; this.world = world;
    this.ghosts = [];
    this.nav = new SurfaceNav(field);
    const L = A.layout.markers;
    this.hush = new Hush(this, A.creatures, new THREE.Vector3(...L.lurker_den));
    this.moths = new Moths(this, A, world);
  }
  noise(pos, loud) { this.hush.hear(pos, loud); }
  calm() { this.hush.calm(); }
  // is there anything within reach of a bite?
  near(p, r) { return this.hush.reach(p, r) || this.moths.list.some((m) => !(m.dead > 0) && m.p.distanceTo(p) < r); }
  // the Hush can be driven off: a bite on it while it hunts or lunges. -> 'hush' | 'moth' | null
  bite(pos, dir, onEat) {
    const h = this.hush; if (h.reach(pos, 2.7) && _v.subVectors(h.position, pos).normalize().dot(dir) > -0.2) { h.bitten(dir); return 'hush'; }
    if (this.moths.eat(pos, dir)) { onEat(); return 'moth'; } return null;
  }

  update(dt, time, bat, hurt, active) {
    if (dt > 0 && active) {
      const loud = bat.noise * 20;
      if (loud > 2.5) this.hush.hear(bat.pos, loud, true);
    }
    this.hush.update(dt, time, bat, active ? hurt : null);
    this.echo.sweep(time, [this.hush], (h, ping) => { if (ping.kind !== 'pulse') this.ghost(h); });
    this.moths.update(dt, time, bat);
    for (const g of this.ghosts) {
      g.t += dt; g.mat.uniforms.uFade.value = Math.max(0, 1 - g.t / 2.8);
      if (g.t > 2.8) { this.scene.remove(g.mesh); g.mesh.geometry.dispose(); g.mat.dispose(); }
    }
    this.ghosts = this.ghosts.filter((g) => g.t <= 2.8);
  }

  // freeze the creature's current pose into a fading silhouette
  ghost(h) {
    const group = new THREE.Group();
    const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { uFade: { value: 1 } },
      vertexShader: 'varying vec3 vN; varying vec3 vV; void main(){ vec4 mv=modelViewMatrix*vec4(position,1.0); vN=normalize(normalMatrix*normal); vV=normalize(-mv.xyz); gl_Position=projectionMatrix*mv; }',
      fragmentShader: 'varying vec3 vN; varying vec3 vV; uniform float uFade; void main(){ float f=pow(1.0-abs(dot(normalize(vN),vV)),1.6); gl_FragColor=vec4(vec3(1.0,0.45,0.5)*(f*1.2+0.06)*uFade,1.0); }' });
    h.model.updateWorldMatrix(true, true);
    h.model.traverse((o) => {
      if (!o.isMesh && !o.isSkinnedMesh) return;
      const src = o.geometry, n = src.attributes.position.count;
      const pos = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) {
        if (o.isSkinnedMesh) o.getVertexPosition(i, _v); else _v.fromBufferAttribute(src.attributes.position, i);
        _v.applyMatrix4(o.matrixWorld);
        pos[i * 3] = _v.x; pos[i * 3 + 1] = _v.y; pos[i * 3 + 2] = _v.z;
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      if (src.index) g.setIndex(src.index);
      g.computeVertexNormals();
      group.add(new THREE.Mesh(g, mat));
    });
    group.children.forEach((c) => { c.frustumCulled = false; });
    const holder = { mesh: group, mat, t: 0 };
    group.geometry = { dispose() { group.children.forEach((c) => c.geometry.dispose()); } };
    this.scene.add(group);
    this.ghosts.push(holder);
  }
}

// ---------------------------------------------------------------------------
// A* over the cells that hug the rock surface: how a climbing creature gets around
class SurfaceNav {
  constructor(field, step = 2) {
    this.f = field; this.step = step;
    const n = field.n, c = field.cell;
    this.nx = Math.floor((n[0] - 1) * c / step); this.ny = Math.floor((n[1] - 1) * c / step); this.nz = Math.floor((n[2] - 1) * c / step);
    this.o = field.o;
    this.ok = new Uint8Array(this.nx * this.ny * this.nz);
    for (let z = 0; z < this.nz; z++) for (let y = 0; y < this.ny; y++) for (let x = 0; x < this.nx; x++) {
      const p = this.center(x, y, z);
      if (p.x < 46) continue;                 // the Roost and the passage are safe
      const d = -field.dist(p.x, p.y, p.z);
      if (d > 0.25 && d < 2.6) this.ok[x + this.nx * (y + this.ny * z)] = 1;
    }
  }
  center(x, y, z) { return new THREE.Vector3(this.o[0] + (x + 0.5) * this.step, this.o[1] + (y + 0.5) * this.step, this.o[2] + (z + 0.5) * this.step); }
  nearest(p, R = 5) {
    const cx = Math.floor((p.x - this.o[0]) / this.step), cy = Math.floor((p.y - this.o[1]) / this.step), cz = Math.floor((p.z - this.o[2]) / this.step);
    let best = -1, bd = 1e9;
    for (let z = Math.max(0, cz - R); z <= Math.min(this.nz - 1, cz + R); z++) for (let y = Math.max(0, cy - R); y <= Math.min(this.ny - 1, cy + R); y++) for (let x = Math.max(0, cx - R); x <= Math.min(this.nx - 1, cx + R); x++) {
      const i = x + this.nx * (y + this.ny * z);
      if (!this.ok[i]) continue;
      const d = (x - cx) ** 2 + (y - cy) ** 2 + (z - cz) ** 2;
      if (d < bd) { bd = d; best = i; }
    }
    return best;
  }
  path(a, b, maxNodes = 24000) {
    const s = this.nearest(a), g = this.nearest(b, 8);
    if (s < 0 || g < 0) return null;
    const nx = this.nx, nxy = nx * this.ny;
    const gx = g % nx, gy = Math.floor(g / nx) % this.ny, gz = Math.floor(g / nxy);
    const h = (i) => { const x = i % nx, y = Math.floor(i / nx) % this.ny, z = Math.floor(i / nxy); return Math.hypot(x - gx, y - gy, z - gz); };
    const open = new Heap(), came = new Map(), cost = new Map([[s, 0]]);
    open.push(s, h(s));
    let n = 0, bestI = s, bestH = h(s);
    while (open.size && n++ < maxNodes) {
      const i = open.pop();
      if (i === g) { bestI = i; break; }
      const hi = h(i); if (hi < bestH) { bestH = hi; bestI = i; }
      const x = i % nx, y = Math.floor(i / nx) % this.ny, z = Math.floor(i / nxy), ci = cost.get(i);
      for (let dz = -1; dz <= 1; dz++) for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dy && !dz) continue;
        const X = x + dx, Y = y + dy, Z = z + dz;
        if (X < 0 || Y < 0 || Z < 0 || X >= nx || Y >= this.ny || Z >= this.nz) continue;
        const j = X + nx * (Y + this.ny * Z);
        if (!this.ok[j]) continue;
        const c = ci + Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (c < (cost.get(j) ?? 1e9)) { cost.set(j, c); came.set(j, i); open.push(j, c + h(j)); }
      }
    }
    const out = []; let i = bestI;
    while (i !== undefined && i !== s) { out.push(this.center(i % nx, Math.floor(i / nx) % this.ny, Math.floor(i / nxy))); i = came.get(i); }
    return out.reverse();
  }
}
class Heap {
  constructor() { this.a = []; this.p = []; }
  get size() { return this.a.length; }
  push(v, p) { const a = this.a, q = this.p; a.push(v); q.push(p); let i = a.length - 1; while (i > 0) { const j = (i - 1) >> 1; if (q[j] <= q[i]) break; [a[i], a[j]] = [a[j], a[i]]; [q[i], q[j]] = [q[j], q[i]]; i = j; } }
  pop() { const a = this.a, q = this.p, r = a[0], v = a.pop(), w = q.pop(); if (a.length) { a[0] = v; q[0] = w; let i = 0; for (;;) { const l = 2 * i + 1, m = l + 1; let k = i; if (l < a.length && q[l] < q[k]) k = l; if (m < a.length && q[m] < q[k]) k = m; if (k === i) break; [a[i], a[k]] = [a[k], a[i]]; [q[i], q[k]] = [q[k], q[i]]; i = k; } } return r; }
}

// ---------------------------------------------------------------------------
class Hush {
  constructor(owner, gltf, den) {
    this.o = owner; this.den = den.clone();
    this.position = den.clone(); this.normal = new THREE.Vector3(0, -1, 0); this.fwd = new THREE.Vector3(1, 0, 0);
    this.state = 'sleep'; this.t = 0; this.target = den.clone(); this.pathPts = []; this.repath = 0;
    this.root = new THREE.Group(); owner.scene.add(this.root);
    this.actions = {}; this.w = {};
    const src = gltf?.scene;
    if (src) {
      this.model = src;
      src.traverse((o) => { if (o.isMesh || o.isSkinnedMesh) { o.frustumCulled = false; echoify(o.material, { rim: 1.0, reveal: 1.1, glow: true }); } });
      this.mixer = new THREE.AnimationMixer(src);
      for (const c of gltf.animations) this.actions[c.name] = this.mixer.clipAction(c);
      for (const [n, a] of Object.entries(this.actions)) { a.play(); a.setEffectiveWeight(n === 'sleep' ? 1 : 0); this.w[n] = n === 'sleep' ? 1 : 0; }
    } else {
      const m = echoify(new THREE.MeshStandardMaterial({ color: 0xc8b8b0, roughness: 0.6 }), { rim: 1.2 });
      this.model = new THREE.Group();
      const b = new THREE.Mesh(new THREE.SphereGeometry(0.6, 20, 14), m); b.scale.set(0.8, 0.45, 1.6); this.model.add(b);
      const hd = new THREE.Mesh(new THREE.SphereGeometry(0.4, 16, 12), m); hd.position.set(0, 0.1, 1.1); this.model.add(hd);
    }
    this.root.add(this.model);
    this.snap();
  }
  hear(pos, loud, quiet = false) {
    if (this.wary > 0 || this.state === 'recoil') return;
    const d = this.position.distanceTo(pos);
    const reach = loud * (this.state === 'sleep' ? 0.75 : 1.15);
    if (d > reach) return;
    if (pos.x < 46) return;
    this.target.copy(pos); this.heard = 0; this.lost = 0;
    if (this.state === 'sleep') { this.set('wake'); this.o.sound?.hushWake(this.position); }
    else if (['search', 'return', 'listen'].includes(this.state)) { this.set('hunt'); }
    if (!quiet) this.repath = 0;
  }
  calm() { this.set('return'); this.target.copy(this.den); this.repath = 0; }
  reach(p, r) { return ['hunt', 'tell', 'lunge', 'listen', 'search'].includes(this.state) && this.position.distanceTo(p) < r; }
  // bitten: thrown back along the bite, then it slinks home and stays wary for a while
  bitten(dir) { this.set('recoil'); this.push = dir.clone(); this.wary = 12; this.hit = true; }
  set(s) {
    if (this.state === s) return;
    this.state = s; this.t = 0;
    const one = this.actions[s];
    if (one && (s === 'wake' || s === 'lunge')) { one.setLoop(THREE.LoopOnce, 1); one.clampWhenFinished = true; one.reset().play(); }
  }

  snap(k = 1) {
    const f = this.o.field, p = this.position;
    for (let i = 0; i < 4; i++) {
      const d = f.dist(p.x, p.y, p.z);
      f.grad(p.x, p.y, p.z, _n);
      p.addScaledVector(_n, (-d - 0.35) * k);
    }
    this.normal.lerp(_v.copy(_n).negate(), 0.35).normalize();
  }

  update(dt, time, bat, hurt) {
    this.t += dt; this.repath -= dt; this.wary = Math.max(0, (this.wary || 0) - dt);
    let speed = 0, anim = 'sleep';
    const dBat = this.position.distanceTo(bat.pos);
    switch (this.state) {
      case 'sleep': anim = 'sleep'; break;
      case 'wake': anim = 'wake'; if (this.t > 1.3) this.set('hunt'); break;
      case 'hunt': {
        anim = 'crawl'; speed = 6.8;
        const dT = this.position.distanceTo(this.target);
        if (dT < 3.2) { this.set('listen'); }
        if (hurt && dBat < 4.6 && (bat.noise > 0.05 || bat.state === 'fly') && this.o.field.clear(this.position.clone().addScaledVector(this.normal, 0.6), bat.pos, 0.1)) {
          this.set('tell'); this.o.sound?.hushClick(this.position, true);
        }
        break;
      }
      // it gathers itself first: a third of a second to see it coming
      case 'tell': {
        anim = 'listen'; this.fwd.lerp(_v.subVectors(bat.pos, this.position).normalize(), Math.min(1, dt * 12)).normalize();
        if (this.t > 0.34) { this.set('lunge'); this.lungeFrom = this.position.clone(); this.lungeTo = bat.pos.clone().addScaledVector(bat.vel, 0.22); this.hit = false; this.o.sound?.hushLunge(this.position); }
        break;
      }
      case 'recoil': {
        anim = 'lunge'; const v = Math.max(0, 1 - this.t / 0.5); this.position.addScaledVector(this.push, 9 * v * dt); this.snap(Math.min(1, dt * 6)); if (this.t > 0.85) { this.calm(); } break;
      }
      case 'lunge': {
        anim = 'lunge';
        const k = Math.min(1, this.t / 0.42);
        this.position.lerpVectors(this.lungeFrom, this.lungeTo, k * k * (3 - 2 * k));
        this.position.y += Math.sin(k * Math.PI) * 0.5;
        if (!this.hit && hurt && this.position.distanceTo(bat.pos) < 1.25) { this.hit = true; hurt(this.position.clone(), 1); }
        if (this.t > 0.95) { this.snap(); this.set('listen'); }
        break;
      }
      case 'listen': anim = 'listen'; this.lost = (this.lost || 0) + dt; if (this.t > 3.5) this.set('search'); break;
      case 'search': {
        anim = 'crawl'; speed = 3.0;
        if (this.t > 9 || this.position.distanceTo(this.target) < 2) {
          if (this.lost > 9) { this.target.copy(this.den); this.set('return'); }
          else { this.target.copy(this.position).add(new THREE.Vector3((Math.random() - 0.5) * 16, (Math.random() - 0.5) * 8, (Math.random() - 0.5) * 16)); this.set('listen'); }
          this.repath = 0;
        }
        this.lost = (this.lost || 0) + dt;
        break;
      }
      case 'return': anim = 'crawl'; speed = this.wary > 6 ? 7.5 : 3.6; if (this.position.distanceTo(this.den) < 2) { this.set('sleep'); } break;
    }
    if (speed && dt) {
      if (this.repath <= 0) { this.repath = 1.1; this.pathPts = this.o.nav.path(this.position, this.target) || []; }
      while (this.pathPts.length && this.position.distanceTo(this.pathPts[0]) < 2.2) this.pathPts.shift();
      const goal = this.pathPts[0] || this.target;
      _v.subVectors(goal, this.position);
      // move along the surface tangent
      _v.addScaledVector(this.normal, -_v.dot(this.normal));
      if (_v.lengthSq() > 1e-3) {
        _v.normalize();
        this.position.addScaledVector(_v, speed * dt);
        this.fwd.lerp(_v, Math.min(1, dt * 6)).normalize();
      }
      this.snap(Math.min(1, dt * 14));
      if (Math.random() < dt * 2.2) this.o.sound?.hushClick(this.position, this.state === 'hunt');
    } else if (this.state === 'sleep') this.snap(1);
    this.speedNow = speed;

    // orient: up = away from rock, forward along crawl
    const up = this.normal;
    const f = _w.copy(this.state === 'lunge' ? _v.subVectors(this.lungeTo, this.lungeFrom).normalize() : this.fwd);
    f.addScaledVector(up, -f.dot(up));
    if (f.lengthSq() < 1e-3) f.set(up.y, up.z, up.x);
    f.normalize();
    _m.makeBasis(_v.crossVectors(up, f).normalize(), up, f);
    _q.setFromRotationMatrix(_m);
    this.root.quaternion.slerp(_q, 1 - Math.exp(-10 * dt));
    // (gathering for a lunge it sinks down and pulls back; bitten, it shudders)
    const sq = this.state === 'tell' ? Math.min(1, this.t / 0.26) : 0, sh = this.state === 'recoil' ? Math.sin(this.t * 60) * 0.07 * Math.max(0, 1 - this.t / 0.5) : 0;
    this.model.scale.set(1 + 0.10 * sq, 1 - 0.20 * sq, 1 - 0.10 * sq); this.root.position.copy(this.position).addScaledVector(up, -0.32 - 0.06 * sq).addScaledVector(f, -0.32 * sq + sh);
    if (this.mixer) {
      for (const [n, a] of Object.entries(this.actions)) {
        const want = n === anim ? 1 : 0;
        this.w[n] += (want - this.w[n]) * Math.min(1, dt * 8);
        a.setEffectiveWeight(this.w[n]);
        if (n === 'crawl') a.timeScale = Math.max(0.4, speed / 3.4);
      }
      this.mixer.update(dt);
    }
  }
}

// ---------------------------------------------------------------------------
class Moths {
  constructor(owner, A, world) {
    this.o = owner;
    const src = world.props.glowmoth;
    const geo = src ? src.geometry : new THREE.PlaneGeometry(0.16, 0.1).rotateX(-Math.PI / 2);
    const mat = src ? src.material.clone() : new THREE.MeshStandardMaterial({ color: 0xbff6ff, emissive: 0x66e8ff, emissiveIntensity: 1.2, side: THREE.DoubleSide });
    mat.emissiveIntensity = Math.max(1.2, mat.emissiveIntensity || 0);
    echoify(mat, { rim: 0.2, glow: true, gain: 1.6 });
    const homes = [];
    const D = A.layout.discoveries;
    const add = (name, n, r) => { const d = D.find((x) => x.name === name); if (d) for (let i = 0; i < n; i++) homes.push({ c: new THREE.Vector3(...d.pos), r }); };
    add('Glowcap Garden', 22, 11); add('Weeping Falls', 10, 7); add('The Old Song', 8, 7); add('The Geode', 4, 2); add('Crystal Crown', 8, 5); add('Painted Roost', 4, 3);
    this.list = homes.map((h) => {
      const p = h.c.clone().add(new THREE.Vector3((Math.random() - 0.5) * h.r, (Math.random() - 0.3) * h.r * 0.6, (Math.random() - 0.5) * h.r));
      return { h, p, v: new THREE.Vector3(), f: Math.random() * 6, scare: 0, dead: 0, yaw: 0, s: 0.8 + Math.random() * 0.5 };
    });
    this.mesh = new THREE.InstancedMesh(geo, mat, this.list.length);
    this.mesh.frustumCulled = false; owner.scene.add(this.mesh);
    owner.echo.listeners.push((ping) => {
      if (ping.kind === 'pulse') return;
      for (const m of this.list) if (m.p.distanceTo(ping.origin) < (ping.kind === 'call' ? 20 : 11)) { m.scare = 1.6; m.v.add(_v.subVectors(m.p, ping.origin).normalize().multiplyScalar(6)); }
    });
  }
  eat(pos, dir) {
    let best = null, bd = 1.9;
    for (const m of this.list) {
      if (m.dead > 0) continue;
      const d = m.p.distanceTo(pos);
      if (d < bd && (_v.subVectors(m.p, pos).normalize().dot(dir) > 0.1 || d < 0.9)) { best = m; bd = d; }
    }
    if (!best) return false;
    best.dead = 45;
    return true;
  }
  update(dt, time, bat) {
    const f = this.o.field;
    this.list.forEach((m, i) => {
      if (m.dead > 0) { m.dead -= dt; if (m.dead <= 0) m.p.copy(m.h.c); }
      if (dt > 0) {
        m.scare = Math.max(0, m.scare - dt);
        const t = time * 0.6 + i * 3.7;
        _v.set(Math.cos(t * 0.9 + i), Math.sin(t * 1.3) * 0.6, Math.sin(t * 0.7 + i * 2)).multiplyScalar(1.6);
        _v.addScaledVector(_w.subVectors(m.h.c, m.p), 0.25);
        m.v.addScaledVector(_v, dt * 2);
        m.v.multiplyScalar(Math.exp(-dt * (m.scare > 0 ? 0.8 : 1.8)));
        m.p.addScaledVector(m.v, dt);
        const d = f.dist(m.p.x, m.p.y, m.p.z);
        if (d > -0.35) { f.grad(m.p.x, m.p.y, m.p.z, _n); m.p.addScaledVector(_n, -(d + 0.35)); m.v.addScaledVector(_n, -2); }
        if (m.v.lengthSq() > 0.05) m.yaw = Math.atan2(m.v.x, m.v.z);
      }
      // wingbeat: fold by squashing across the body
      const beat = 0.35 + 0.65 * Math.abs(Math.sin(time * (11 + (i % 5)) + m.f));
      _q.setFromAxisAngle(UP, m.yaw);
      const s = m.dead > 0 ? 0 : m.s;
      _m.compose(m.p, _q, _s.set(s * beat, s * (1.2 - beat * 0.4), s));
      this.mesh.setMatrixAt(i, _m);
    });
    this.mesh.instanceMatrix.needsUpdate = true;
  }
}
