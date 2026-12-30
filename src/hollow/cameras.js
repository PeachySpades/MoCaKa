// Three perspectives on one bat: side-scrolling, third-person and first-person.
// Switching blends the camera; the bat's position, velocity and heading are untouched.
import * as THREE from 'three';
import { echoUniforms } from './echo.js';

const UP = new THREE.Vector3(0, 1, 0);
const _v = new THREE.Vector3(), _w = new THREE.Vector3(), _q = new THREE.Quaternion(), _m = new THREE.Matrix4();

const SKIN = 0.55;   // the drawn rock bulges up to a hand's width past the collision grid

export const MODES = ['side', 'third', 'first'];

export class CameraRig {
  constructor(camera, field, guide) {
    this.cam = camera;
    this.field = field;
    this.guide = guide.map((p) => new THREE.Vector3(...p));
    this.mode = 'third';
    this.settings = { sens: 1, fov: 78, motion: 1, invertY: false };
    this.blend = 1; this.fromPos = new THREE.Vector3(); this.fromQuat = new THREE.Quaternion(); this.fromFov = 70;
    this.pos = new THREE.Vector3(); this.quat = new THREE.Quaternion(); this.fov = 70;
    this.arm = 4.2;           // third-person boom length (shortened by walls)
    this.shake = 0;
    this.sideDepth = 0;
  }

  setMode(m) {
    if (m === this.mode) return;
    this.fromPos.copy(this.cam.position); this.fromQuat.copy(this.cam.quaternion); this.fromFov = this.cam.fov;
    this.blend = 0; this.mode = m; this.free = null;
  }

  // nearest point and tangent on the guide polyline (horizontal tangent)
  guideAt(p) {
    let best = 1e9, bp = new THREE.Vector3(), bt = new THREE.Vector3(1, 0, 0);
    const g = this.guide;
    for (let i = 0; i < g.length - 1; i++) {
      const a = g[i], b = g[i + 1];
      _v.subVectors(b, a); const L2 = _v.lengthSq();
      const t = THREE.MathUtils.clamp(_w.subVectors(p, a).dot(_v) / L2, 0, 1);
      const q = _w.copy(a).addScaledVector(_v, t);
      const d = q.distanceToSquared(p);
      if (d < best) { best = d; bp.copy(q); bt.copy(_v).setY(0); if (bt.lengthSq() < 1e-4) bt.set(1, 0, 0); bt.normalize(); }
    }
    const dist = Math.sqrt(best);
    // away from the main route (the garden, the shaft, secret rooms) side view keeps its own
    // plane: it starts along Moka's heading and turns when you look left or right
    if (this.mode === 'side' && dist > (this.free ? 7 : 10)) {
      if (!this.free) { const h = this.facing || bt; this.free = new THREE.Vector3(h.x, 0, h.z); if (this.free.lengthSq() < 0.01) this.free.copy(bt); this.free.normalize(); }
      return { point: p.clone(), tangent: this.free.clone(), dist, free: true };
    }
    this.free = null;
    return { point: bp, tangent: bt, dist };
  }

  // the frame the controls act in this mode
  controlFrame(bat) {
    if (this.mode === 'side') {
      const g = this.guideAt(bat.pos);
      return { steer: g.tangent.clone(), right: new THREE.Vector3(0, 0, 0), side: true, guide: g };
    }
    const steer = bat.lookDir(new THREE.Vector3());
    const right = new THREE.Vector3().crossVectors(steer, UP).normalize();
    return { steer, right, side: false };
  }

  applyLook(bat, look, freeLook) {
    const s = 0.0024 * this.settings.sens;
    if (this.mode === 'side') { if (this.free && look.dx) this.free.applyAxisAngle(UP, -look.dx * s).normalize(); return; }
    bat.lookYaw += look.dx * s;
    bat.lookPitch -= look.dy * s * (this.settings.invertY ? -1 : 1);
    bat.lookPitch = THREE.MathUtils.clamp(bat.lookPitch, -1.45, 1.45);
  }

  // title screen: drift slowly in front of Moka's face
  showcase(bat, time, aspect) {
    const a = Math.sin(time * 0.35) * 0.35 + 0.25, wide = aspect > 1.2;
    const h = _v.copy(bat.heading).setY(0).normalize();
    const head = bat.pos.clone(); head.y -= 0.42;
    const dir = h.clone().applyAxisAngle(UP, a);
    const right = new THREE.Vector3().crossVectors(dir, UP).normalize();
    const d = 1.75;
    this.cam.position.copy(head).addScaledVector(dir, d); this.cam.position.y -= 0.12 + Math.sin(time * 0.27) * 0.05;
    const t = head.clone(); if (wide) t.addScaledVector(right, 0.62); else t.y -= 0.5;
    _m.lookAt(this.cam.position, t, UP); this.cam.quaternion.setFromRotationMatrix(_m);
    this.cam.fov = 48; this.cam.updateProjectionMatrix();
    echoUniforms.uCutOn.value = 0;
  }
  // glide from wherever the camera is now into the current mode
  ease() { this.fromPos.copy(this.cam.position); this.fromQuat.copy(this.cam.quaternion); this.fromFov = this.cam.fov; this.blend = 0; }

  update(dt, bat, time) {
    if (this.mode !== 'side') this.facing = bat.heading.clone();
    const cam = this.cam;
    const head = _v.copy(bat.pos);
    let pos = new THREE.Vector3(), target = new THREE.Vector3(), fov = this.settings.fov, roll = 0;
    echoUniforms.uCutOn.value = 0;
    if (this.mode === 'third') {
      const look = bat.lookDir(new THREE.Vector3());
      const pivot = head.clone();
      if (bat.state === 'fly') pivot.y += 0.55; else pivot.addScaledVector(bat.surfaceN, -0.62);   // stay clear of the rock Moka holds
      // boom that slides in when a wall is behind Moka
      const back = look.clone().multiplyScalar(-1).add(new THREE.Vector3(0, bat.state === 'hang' ? -0.12 : 0.28, 0)).normalize();
      this.keepClear(pivot, 0.5);
      const room = Math.min(SKIN, -this.field.dist(pivot.x, pivot.y, pivot.z) - 0.06);
      // something close behind? swing the boom round it to the side with the most room, rather than
      // closing up on Moka's back
      const right_ = new THREE.Vector3().crossVectors(look, UP).normalize(), up_ = new THREE.Vector3().crossVectors(right_, look).normalize();
      const reach = (yaw, tilt) => { const d = back.clone().applyAxisAngle(up_, yaw).applyAxisAngle(right_, tilt), h = this.field.raycast(pivot, d, 4.6, Math.max(0, room)); return h < 0 ? 4.6 : h; };
      const sw = this.swing ||= { y: 0, t: 0, wy: 0, wt: 0, n: 0 };
      if (--sw.n <= 0) {
        sw.n = 4; let best = reach(0, 0) + 0.5, wy = 0, wt = 0;
        if (best < 3.4) for (const [y, t] of [[0.35, 0], [-0.35, 0], [0, 0.35], [0, -0.35], [0.7, 0], [-0.7, 0], [0.5, -0.4], [-0.5, -0.4], [0.5, 0.4], [-0.5, 0.4], [0, 0.75], [0, -0.75], [1.05, 0], [-1.05, 0]]) {
          const v = Math.min(3.6, reach(y, t)) - 0.9 * Math.hypot(y, t) - 0.35 * Math.hypot(y - sw.wy, t - sw.wt); if (v > best) { best = v; wy = y; wt = t; }
        }
        sw.wy = wy; sw.wt = wt;
      }
      sw.y += (sw.wy - sw.y) * Math.min(1, dt * 5); sw.t += (sw.wt - sw.t) * Math.min(1, dt * 5);
      back.applyAxisAngle(up_, sw.y).applyAxisAngle(right_, sw.t);
      const hit = this.field.raycast(pivot, back, 4.6, Math.max(0, room));
      const want = hit < 0 ? 4.6 : Math.max(0.35, hit);
      // pull in at once (never lag into the rock), ease back out
      this.arm = want < this.arm ? want : this.arm + (want - this.arm) * Math.min(1, dt * 2.5);
      pos.copy(pivot).addScaledVector(back, this.arm);
      this.keepClear(pos, SKIN);
      target.copy(pivot).addScaledVector(look, 6 - 3.5 * Math.min(1, Math.hypot(sw.y, sw.t)));
      fov = this.settings.fov * 0.92 + Math.min(10, bat.speed * 0.6) * this.settings.motion;
      roll = bat.roll * 0.18 * this.settings.motion;
    } else if (this.mode === 'first') {
      const look = bat.lookDir(new THREE.Vector3());
      pos.copy(head).add(new THREE.Vector3(0, 0.12, 0)).addScaledVector(bat.heading, 0.18);
      if (bat.state === 'hang') pos.y -= 0.35;   // hanging: eyes below the feet
      this.keepClear(pos, 0.34);
      target.copy(pos).add(look);
      fov = this.settings.fov + Math.min(14, Math.max(0, bat.speed - 6) * 1.3) * this.settings.motion;
      roll = bat.roll * 0.32 * this.settings.motion;
      if (bat.state === 'hang') roll += Math.PI * 0; // keep the world upright while hanging (comfort)
    } else {
      // side: camera off to the side of the main route, looking across it
      const g = this.guideAt(bat.pos);
      this.tan = (this.tan && this.blend >= 1 ? this.tan : g.tangent.clone()).lerp(g.tangent, Math.min(1, dt * 2.5)).normalize();   // turn corners gently
      g.tangent = this.tan;
      const side = new THREE.Vector3().crossVectors(g.tangent, UP).normalize(); // towards the camera: the route runs left to right
      const dist = 9.5;
      pos.copy(bat.pos).addScaledVector(side, dist).add(new THREE.Vector3(0, 1.2, 0)).addScaledVector(g.tangent, bat.vel.dot(g.tangent) * 0.25);
      target.copy(bat.pos).addScaledVector(g.tangent, bat.vel.dot(g.tangent) * 0.25).add(new THREE.Vector3(0, 0.5, 0));
      fov = 50;
      // cut away the rock between the camera and Moka
      echoUniforms.uCutOn.value = 1;
      const fwd = side.clone().negate();
      const wall = this.field.raycast(bat.pos, side, 4, 0.05);          // in tight tunnels slice closer to Moka
      const cut = wall < 0 ? 3.2 : THREE.MathUtils.clamp(wall - 0.35, 0.55, 3.2);
      this.cut = (this.cut ?? cut) + (cut - (this.cut ?? cut)) * Math.min(1, dt * 6);
      echoUniforms.uCut.value.set(fwd.x, fwd.y, fwd.z, fwd.dot(bat.pos) - this.cut);
    }
    // shake on hits
    if (this.shake > 0) {
      this.shake = Math.max(0, this.shake - dt * 2.5);
      const a = this.shake * this.shake * 0.25 * this.settings.motion;
      pos.x += (Math.random() - 0.5) * a; pos.y += (Math.random() - 0.5) * a; pos.z += (Math.random() - 0.5) * a;
    }
    _m.lookAt(pos, target, UP);
    const q = new THREE.Quaternion().setFromRotationMatrix(_m);
    if (roll) q.multiply(_q.setFromAxisAngle(new THREE.Vector3(0, 0, 1), roll));

    // smooth blend between perspectives
    if (this.blend < 1) {
      this.blend = Math.min(1, this.blend + dt / 0.75);
      const t = this.blend, e = t * t * t * (t * (t * 6 - 15) + 10);
      cam.position.lerpVectors(this.fromPos, pos, e);
      if (this.mode !== 'first') {       // swing around Moka instead of flying through them
        _w.subVectors(cam.position, bat.pos).setY(0);
        const d = _w.length();
        if (d < 2.2) { if (d < 0.2) _w.set(-bat.heading.z, 0, bat.heading.x); _w.normalize(); cam.position.addScaledVector(_w, 2.2 - d); }
      }
      cam.quaternion.slerpQuaternions(this.fromQuat, q, e);
      cam.fov = this.fromFov + (fov - this.fromFov) * e;
    } else {
      cam.position.copy(pos);
      cam.quaternion.copy(q);
      cam.fov += (fov - cam.fov) * Math.min(1, dt * 4);
    }
    // whatever the blend or the shake did, the lens stays in open air (side view looks in from outside)
    if (this.mode !== 'side' && this.blend >= 1) this.keepClear(cam.position, 0.3);
    this.near = this.mode === 'third' ? cam.position.distanceTo(bat.pos) : 9;
    cam.updateProjectionMatrix();
  }

  // push a point out of the rock until it has `room` metres of air around it
  keepClear(p, room) {
    for (let i = 0; i < 6; i++) {
      const d = this.field.dist(p.x, p.y, p.z) + room;
      if (d <= 0.01) return;
      p.addScaledVector(this.field.grad(p.x, p.y, p.z, _w), -d);
    }
  }
}
