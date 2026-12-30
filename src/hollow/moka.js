// Moka in the game: loads the Blender rig and drives its animation library.
//
// Layers (all from Blender NLA clips):
//   base      hover / fly_slow / fly_fast / glide / dive / brake / hang / perch, crossfaded
//   bank      bank_L / bank_R, weighted by how hard Moka is turning
//   one-shots takeoff, land, hang_grab, squeak, call, bite, hit, surprise, celebrate
import * as THREE from 'three';
import { echoify } from './echo.js';

const BASE = ['hover', 'fly_slow', 'fly_fast', 'glide', 'dive', 'brake', 'hang', 'perch', 'stunned'];
const BANK = ['bank_L', 'bank_R'];
const OVERLAY = ['squeak', 'call', 'bite', 'surprise'];   // authored from neutral, added on top of the flight
const ONESHOT = { takeoff: 0.08, land: 0.08, hang_grab: 0.08, squeak: 0.04, call: 0.06, bite: 0.04, hit: 0.03, surprise: 0.06, celebrate: 0.1, boost: 0.06, bite_lunge: 0.04, hit_front: 0.02, hit_back: 0.02, hit_L: 0.02, hit_R: 0.02, hit_heavy: 0.02, bump: 0.02, recover: 0.08, dodge_L: 0.03, dodge_R: 0.03, escape: 0.03 };
const WHOLE = ['takeoff', 'land', 'hang_grab', 'hit', 'celebrate', 'boost', 'bite_lunge', 'hit_front', 'hit_back', 'hit_L', 'hit_R', 'hit_heavy', 'bump', 'recover', 'dodge_L', 'dodge_R', 'escape'];
const SIZE = 1.24;

const _x = new THREE.Vector3(), _y = new THREE.Vector3(), _z = new THREE.Vector3(), _m = new THREE.Matrix4(), _q = new THREE.Quaternion();
const UP = new THREE.Vector3(0, 1, 0);
const _ray = new THREE.Raycaster();
const FOOT = { hang: 0.46, perch: 0.46, cling: 0.46 };   // root to soles in each pose

export class Moka {
  constructor(scene, gltf, extras) {
    this.rock = [];
    this.footGap = 0.19;
    this.root = new THREE.Group();
    scene.add(this.root);
    this.actions = {};
    this.w = {};
    if (gltf) {
      this.model = gltf.scene; this.model.scale.setScalar(SIZE);
      dress(this.model, extras);
      this.hands = ['f3aL', 'f3aR'].map((n) => { let b = null; this.model.traverse((o) => { if (o.isBone && o.name.replace('.', '') === n) b = o; }); return b; });
      this.model.traverse((o) => {
        if (o.isMesh || o.isSkinnedMesh) {
          o.frustumCulled = false;
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          for (const m of mats) { if (!m.userData.echo) { m.userData.echo = true; echoify(m, { rim: 0.55, reveal: 0.8, hero: true }); if (m.name === 'mark') this.mark = m; if (m.name === 'gloss') m.emissiveIntensity = 0.5; } }
        }
      });
      this.root.add(this.model);
      this.mixer = new THREE.AnimationMixer(this.model);
      for (const src of gltf.animations) {
        // glTF clips can share the same key arrays, and makeClipAdditive edits them in place: work on a copy
        const c = OVERLAY.includes(src.name) ? THREE.AnimationUtils.makeClipAdditive(src.clone()) : src;
        const a = this.mixer.clipAction(c);
        this.actions[c.name] = a;
        if (ONESHOT[c.name] != null) { a.setLoop(THREE.LoopOnce, 1); a.clampWhenFinished = false; }
      }
      for (const n of [...BASE, ...BANK]) {
        const a = this.actions[n]; if (!a) continue;
        a.play(); a.setEffectiveWeight(n === 'hang' ? 1 : 0); this.w[n] = n === 'hang' ? 1 : 0;
      }
      this.mixer.addEventListener('finished', (e) => { if (this.shot === e.action) this.shot = null; });
    } else {
      this.model = placeholderBat();
      this.root.add(this.model);
    }
    this.shot = null; this.shotW = 0;
    this.quat = new THREE.Quaternion();
  }

  play(name, scale = 1) {
    const a = this.actions[name];
    if (!a) return;
    if (name === 'squeak' || name === 'call') this.markT = name === 'call' ? 1.4 : 0.8;
    if (OVERLAY.includes(name)) { a.reset().setEffectiveWeight(1).play(); return; }
    if (this.shot && this.shot !== a) this.shot.fadeOut(0.08);
    a.reset(); a.timeScale = scale; a.setEffectiveWeight(1); a.fadeIn(ONESHOT[name] ?? 0.05); a.play();
    this.shot = a; this.shotName = name;
  }

  // hurt or bumped from somewhere: react from that side. push = the way the body is thrown
  react(push, bat, heavy) {
    const f = bat.heading, d = push.dot(f), side = _x.crossVectors(f, UP).dot(push);
    this.play(heavy ? 'hit_heavy' : d > 0.5 ? 'hit_back' : d < -0.5 ? 'hit_front' : side > 0 ? 'hit_L' : 'hit_R'); this.wasHit = true;
  }

  // which base clip fits the flight right now
  choose(bat) {
    if (bat.state === 'hang') return 'hang';
    if (bat.state === 'perch' || bat.state === 'cling') return 'perch';
    const s = bat.speed;
    if (bat.bonk > 0.12) return 'stunned';
    if (bat.vel.y < -6.5 && s > 8) return 'dive';
    if (bat.braking) return 'brake';
    if (bat.flap < 0.2 && s > 5) return 'glide';
    if (s < 2.2) return 'hover';
    if (s > 10.5 && bat.flap > 0.6) return 'fly_fast';
    return 'fly_slow';
  }

  update(dt, bat, camMode, time, near = 9) {
    this.markT = Math.max(0, (this.markT || 0) - dt);
    if (this.mark) this.mark.emissiveIntensity = 0.25 + 5 * this.markT * this.markT;
    // body orientation
    if (bat.state === 'fly') {
      _z.copy(bat.heading).normalize();
      _x.crossVectors(UP, _z).normalize();
      if (_x.lengthSq() < 0.01) _x.set(1, 0, 0);
      _y.crossVectors(_z, _x);
      _m.makeBasis(_x, _y, _z);
      _q.setFromRotationMatrix(_m);
      _q.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), -bat.roll));
      this.root.position.copy(bat.pos);
    } else {
      // stand/hang on the surface: up axis is away from the rock
      const n = bat.surfaceN;
      const up = _y.copy(n).negate();
      const f = _z.copy(bat.heading).addScaledVector(up, -bat.heading.dot(up));
      if (f.lengthSq() < 0.01) f.set(up.y, up.z, up.x).addScaledVector(up, -f.dot(up));
      f.normalize();
      _x.crossVectors(up, f).normalize();
      _m.makeBasis(_x, up, f);
      _q.setFromRotationMatrix(_m);
      // feet on the drawn rock, not the coarser collision grid
      if (bat.grabTo && this.footKey !== bat.grabTo) { this.footKey = bat.grabTo; this.footGap = this.surfaceGap(bat.grabTo, n); }
      this.root.position.copy(bat.pos).addScaledVector(up, FOOT[bat.state] - this.footGap);
    }
    const k = bat.stateT < 0.4 && bat.state !== 'fly' ? 12 : 14;
    this.quat.slerp(_q, 1 - Math.exp(-k * dt));
    this.root.quaternion.copy(this.quat);

    // back in control after a knock; a wing-beat of effort at the start of a boost
    if (this.wasHit && bat.bonk <= 0.05 && bat.state === 'fly') { this.wasHit = false; this.play('recover', 1.25); }
    // animation layers
    if (this.mixer) {
      const want = this.choose(bat);
      const shot = this.shot && this.shot.isRunning();
      const shotFull = shot && WHOLE.includes(this.shotName) && this.shot.time < this.shot.getClip().duration - 0.1;
      this.shotW += ((shotFull ? 1 : 0) - this.shotW) * Math.min(1, dt * (shotFull ? 26 : 12));
      const bank = bat.state === 'fly' ? THREE.MathUtils.clamp(Math.abs(bat.roll) / 0.8, 0, 1) * 0.75 : 0;
      const side = bat.roll < 0 ? 'bank_R' : 'bank_L';
      const speedRate = bat.state === 'fly' ? 0.75 + bat.flap * 0.7 + Math.min(0.4, bat.speed / 40) : 1;
      for (const n of BASE) {
        const a = this.actions[n]; if (!a) continue;
        const target = n === want ? 1 : 0;
        this.w[n] += (target - this.w[n]) * Math.min(1, dt * (n === 'hang' || n === 'perch' ? 9 : 6));
        a.setEffectiveWeight(this.w[n] * (1 - bank) * (1 - this.shotW));
        a.timeScale = n === 'hover' || n === 'fly_slow' || n === 'fly_fast' ? speedRate : 1;
      }
      for (const n of BANK) {
        const a = this.actions[n]; if (!a) continue;
        const target = n === side ? 1 : 0;
        this.w[n] = (this.w[n] || 0) + (target - (this.w[n] || 0)) * Math.min(1, dt * 6);
        a.setEffectiveWeight(this.w[n] * bank * (1 - this.shotW));
      }
      // partial one-shots (squeak/bite) play over the flight at reduced base weight
      this.mixer.update(dt);
    } else if (this.model.userData.wings) {
      const fl = bat.state === 'fly' ? Math.sin(time * (6 + bat.flap * 12)) * (0.2 + bat.flap * 0.8) : -1.1;
      this.model.userData.wings[0].rotation.z = fl; this.model.userData.wings[1].rotation.z = -fl;
    }
    // in first person we are inside Moka's head: hide the body
    this.root.visible = camMode !== 'first' && !(near < 0.95);   // too close to see past Moka: step aside
  }

  // distance from a point to the visible rock along the surface normal
  surfaceGap(p, n) {
    _ray.set(_x.copy(p).addScaledVector(n, -0.5), n); _ray.near = 0; _ray.far = 1.8;
    let best = 0.19 + 0.5;
    const hits = _ray.intersectObjects(this.rock.filter((c) => c.geometry.boundingSphere.center.distanceTo(p) < c.geometry.boundingSphere.radius + 2), false);
    if (hits.length) best = hits[0].distance;
    return best - 0.5;
  }

  headPos(out) { return out.copy(this.root.position).addScaledVector(_y.set(0, 1, 0).applyQuaternion(this.root.quaternion), 0.15); }
}

// the bat's saved colours, hat and face from the bat creator, laid over the painting
function dress(model, extras) {
  const E = window.EchoLooks; let look = null;
  // the cave's blue light is strong: hold the painting back so it stays muted plum, not violet
  model.traverse((o) => { const C = o.isMesh && !Array.isArray(o.material) && /^(fur|membrane)/.test(o.material.name) && o.geometry.attributes.color; if (!C) return; for (let i = 0; i < C.count; i++) { const r = C.getX(i), g = C.getY(i), b = C.getZ(i), l = r * 0.35 + g * 0.5 + b * 0.15; C.setXYZ(i, (r * 0.62 + l * 0.38) * 0.78, (g * 0.62 + l * 0.38) * 0.74, (b * 0.55 + l * 0.45) * 0.62); } });
  try { look = E?.mine ? E.clean(E.mine()) : null; } catch { /* the plain one, then */ }
  if (!look) return;
  const hex = (h) => { const n = parseInt((h || '#5b4668').slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; };
  const body = hex(look.body), wing = hex(look.wing), belly = hex(look.belly), st = (a, b, v) => { const t = Math.max(0, Math.min(1, (v - a) / (b - a))); return t * t * (3 - 2 * t); };
  if (look.scheme !== 'dusk') model.traverse((o) => {
    if (!o.isMesh || Array.isArray(o.material) || !/^(fur|membrane)/.test(o.material.name)) return; const w = o.material.name[0] === 'm', C = o.geometry.attributes.color; if (!C) return;
    for (let i = 0; i < C.count; i++) {
      const c = [C.getX(i), C.getY(i), C.getZ(i)].map((v) => Math.pow(Math.max(v, 0), 0.4545)), l = c[0] * 0.3 + c[1] * 0.55 + c[2] * 0.15, a = st(0.10, 0.40, l), b = st(0.42, 0.66, l);
      const t = c.map((v, k) => { const q = w ? wing[k] * (0.45 + 0.6 * st(0.12, 0.5, l)) : (body[k] * (0.34 + 0.58 * a)) * (1 - b) + belly[k] * b; return Math.pow(v * 0.14 + q * 0.86, 2.2); }); C.setXYZ(i, ...t);
    }
  });
  let head = null; model.traverse((o) => { if (o.isBone && o.name === 'head') head = o; }); if (!extras || !head) return; model.updateMatrixWorld(true);
  for (const id of [look.hat, look.face]) { const m = id && id !== 'none' && extras.scene.getObjectByName(id); if (!m) continue; model.add(m); m.updateMatrixWorld(true); head.attach(m); }
}

function placeholderBat() {
  const g = new THREE.Group();
  const mat = echoify(new THREE.MeshStandardMaterial({ color: 0x6a4a66, roughness: 0.8 }), { rim: 0.8 });
  const body = new THREE.Mesh(new THREE.SphereGeometry(0.22, 16, 12), mat);
  g.add(body);
  const wm = echoify(new THREE.MeshStandardMaterial({ color: 0x3c2440, roughness: 0.7, side: THREE.DoubleSide }), { rim: 0.8 });
  const shape = new THREE.Shape();
  shape.moveTo(0, 0); shape.lineTo(0.7, 0.15); shape.lineTo(0.8, -0.05); shape.lineTo(0.5, -0.25); shape.lineTo(0.2, -0.2);
  const wg = new THREE.ShapeGeometry(shape);
  wg.rotateX(-Math.PI / 2);
  const wings = [1, -1].map((s) => { const p = new THREE.Group(); const w = new THREE.Mesh(wg, wm); w.scale.x = s; p.add(w); p.position.set(s * 0.12, 0.05, 0); g.add(p); return p; });
  g.userData.wings = wings;
  return g;
}
