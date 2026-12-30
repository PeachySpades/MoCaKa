// Moka's flight: one physical state shared by every camera perspective.
import * as THREE from 'three';

const UP = new THREE.Vector3(0, 1, 0);
const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _n = new THREE.Vector3(), _f = new THREE.Vector3();

export const TUNE = {
  radius: 0.32,
  cruise: 9.5, boost: 17, thrust: 16, boostThrust: 30,
  climb: 9, gravity: 6.5, glideLift: 0.82,
  dragFly: 1.25, dragHover: 3.2, dragGlide: 0.16,
  bounce: 0.18, bonkSpeed: 7.5,
};

export class Bat {
  constructor(field) {
    this.field = field;
    this.pos = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.heading = new THREE.Vector3(1, 0, 0);   // body forward (smoothed)
    this.lookYaw = 0; this.lookPitch = 0;         // camera aim
    this.roll = 0; this.pitchVis = 0;             // visual banking
    this.state = 'hang';                          // fly | hang | perch | cling
    this.stateT = 0;
    this.surfaceN = new THREE.Vector3(0, 1, 0);   // into-rock normal of the surface we hold
    this.flap = 0;                                // 0..1 how hard the wings work
    this.speed = 0;
    this.bonk = 0;                                // >0 while reeling from a hit
    this.events = [];                             // 'bonk', 'land', 'hang', 'takeoff', 'splash'
    this.waterY = -Infinity;
    this.waterBox = null;
    this.noise = 0;                               // how loud Moka is right now (wingbeats, hits)
  }

  lookDir(out = new THREE.Vector3()) {
    const cp = Math.cos(this.lookPitch);
    return out.set(Math.cos(this.lookYaw) * cp, Math.sin(this.lookPitch), Math.sin(this.lookYaw) * cp);
  }

  // try to hold on to a nearby surface: ceiling -> hang, floor -> perch, wall -> cling
  grab(auto = false) {
    const f = this.field, p = this.pos;
    const d = f.dist(p.x, p.y, p.z);
    if (d < -(auto ? 0.9 : 2.2)) return false;
    f.grad(p.x, p.y, p.z, _n);
    // walk to the surface
    const toSurf = -d - TUNE.radius * 0.6;
    const target = _a.copy(p).addScaledVector(_n, toSurf);
    if (_n.y > 0.55) this.setState('hang');
    else if (_n.y < -0.55) this.setState('perch');
    else this.setState('cling');
    this.surfaceN.copy(_n);
    this.grabFrom = p.clone(); this.grabTo = target.clone(); this.grabT = 0;
    this.vel.set(0, 0, 0);
    return true;
  }

  setState(s) {
    if (s === this.state) return;
    const prev = this.state;
    this.state = s; this.stateT = 0;
    if (s === 'fly' && prev !== 'fly') this.events.push('takeoff');
    if (s === 'hang') this.events.push('hang');
    if (s === 'perch' || s === 'cling') this.events.push('land');
  }

  takeoff(dir) {
    if (this.state === 'fly') return;
    const n = this.surfaceN;
    this.setState('fly');
    this.vel.copy(n).multiplyScalar(-3.2);      // push away from the surface
    if (n.y > 0.55) this.vel.y -= 1.0;          // drop from the ceiling
    if (dir) this.vel.addScaledVector(dir, 2.5);
  }

  /**
   * intent: { move:{x,y}, vert, boost, steer: Vector3 forward, right: Vector3, side: bool }
   */
  update(dt, intent) {
    this.stateT += dt;
    this.bonk = Math.max(0, this.bonk - dt);
    const wantsMove = Math.abs(intent.move.x) + Math.abs(intent.move.y) + Math.abs(intent.vert) > 0.05;

    if (this.state !== 'fly') {
      // ease onto the surface after a grab
      if (this.grabTo && this.grabT < 1) {
        this.grabT = Math.min(1, this.grabT + dt / 0.28);
        const t = this.grabT, e = t * t * (3 - 2 * t);
        this.pos.lerpVectors(this.grabFrom, this.grabTo, e);
      }
      this.flap = Math.max(0, this.flap - dt * 3);
      this.speed = 0;
      this.noise = Math.max(0, this.noise - dt * 2);
      if (wantsMove && this.stateT > 0.25) {
        _f.copy(intent.steer).multiplyScalar(intent.move.y).addScaledVector(intent.right, intent.move.x).addScaledVector(UP, intent.vert);
        this.takeoff(_f.lengthSq() > 0 ? _f.normalize() : null);
      }
      return;
    }

    const stunned = this.bonk > 0.25;
    const boost = intent.boost && !stunned;
    const maxS = boost ? TUNE.boost : TUNE.cruise;
    const acc = boost ? TUNE.boostThrust : TUNE.thrust;

    // desired acceleration in the frame given by the camera
    const wish = _a.set(0, 0, 0);
    if (!stunned) {
      wish.addScaledVector(intent.steer, intent.move.y).addScaledVector(intent.right, intent.move.x);
      if (wish.lengthSq() > 1) wish.normalize();
      wish.multiplyScalar(acc);
      wish.y += intent.vert * TUNE.climb;
    }
    this.vel.addScaledVector(wish, dt);

    const speed = this.vel.length();
    const thrusting = wish.lengthSq() > 0.5;
    // gliding: fast and not flapping -> lift holds most of the weight, little drag
    const gliding = !thrusting && speed > 5.5;
    if (gliding) {
      const lift = TUNE.glideLift * Math.min(1, speed / 9);
      this.vel.y -= TUNE.gravity * (1 - lift) * dt;
      this.vel.multiplyScalar(Math.exp(-TUNE.dragGlide * dt));
      // a glide slowly turns towards where it is heading
    } else if (!thrusting) {
      // hover: wings hold altitude, strong damping
      this.vel.multiplyScalar(Math.exp(-TUNE.dragHover * dt));
    } else {
      this.vel.multiplyScalar(Math.exp(-TUNE.dragFly * dt));
    }
    // speed cap (soft)
    const s2 = this.vel.length();
    if (s2 > maxS) this.vel.multiplyScalar(Math.exp(-(s2 - maxS) * 2.5 * dt / s2 * maxS / 4));

    // integrate with substeps and collide with the distance field
    const steps = Math.max(1, Math.ceil(this.vel.length() * dt / 0.25));
    const h = dt / steps;
    for (let i = 0; i < steps; i++) {
      this.pos.addScaledVector(this.vel, h);
      this.collide();
    }
    this.water();

    this.speed = this.vel.length();
    // wing effort: thrust, climbing and hovering all work the wings; gliding rests them
    const target = gliding ? 0.05 : thrusting ? (boost ? 1 : 0.7) : 0.45 + Math.max(0, intent.vert) * 0.5;
    this.flap += (target - this.flap) * Math.min(1, dt * 4);
    this.noise = Math.max(this.noise * Math.exp(-dt * 3), boost ? 0.35 : thrusting ? 0.12 : 0.05);

    // body heading follows velocity when moving, else the camera
    if (this.speed > 1.2) _b.copy(this.vel).normalize();
    else _b.copy(intent.steer).setY(0).normalize();
    // side view: always profile, left or right, tipping with the climb
    if (intent.side) _b.set(Math.cos(this.lookYaw), THREE.MathUtils.clamp(this.vel.y / 14, -0.6, 0.6), Math.sin(this.lookYaw)).normalize();
    this.heading.lerp(_b, Math.min(1, dt * 6)).normalize();

    // banking: from the turn rate (lateral acceleration)
    const lat = _f.crossVectors(this.heading, UP).dot(wish) / (acc || 1);
    const rollT = THREE.MathUtils.clamp(-lat * 0.9 - intent.move.x * 0.25, -1.1, 1.1);
    this.roll += (rollT - this.roll) * Math.min(1, dt * 5);
    this.pitchVis += (THREE.MathUtils.clamp(this.vel.y / 12, -1, 1) - this.pitchVis) * Math.min(1, dt * 4);

    // slow upward drift into a ceiling, no input: grab it (bats love a ceiling)
    if (!thrusting && intent.vert >= 0 && this.speed < 2.5 && this.stateT > 0.6) {
      const d = this.field.dist(this.pos.x, this.pos.y + 0.6, this.pos.z);
      if (d > -0.2) this.grab(true);
    }
  }

  collide() {
    const f = this.field, p = this.pos, r = TUNE.radius;
    for (let k = 0; k < 3; k++) {
      const d = f.dist(p.x, p.y, p.z) + r;   // > 0 means the sphere is in rock
      if (d <= 0) return;
      f.grad(p.x, p.y, p.z, _n);
      p.addScaledVector(_n, -d);
      const vn = this.vel.dot(_n);
      if (vn > 0) {
        if (vn > TUNE.bonkSpeed && this.bonk <= 0) {
          this.bonk = 0.7; this.events.push('bonk'); this.noise = 1;
          this.bonkN = _n.clone(); this.bonkPower = vn;
        }
        this.vel.addScaledVector(_n, -vn * (1 + TUNE.bounce));
        // friction along the wall
        this.vel.multiplyScalar(vn > 3 ? 0.8 : 0.96);
      }
    }
  }

  water() {
    const w = this.waterBox;
    if (!w) return;
    const p = this.pos;
    if (p.x > w.min.x && p.x < w.max.x && p.z > w.min.z && p.z < w.max.z && p.y < w.y + TUNE.radius) {
      if (this.vel.y < -2) { this.events.push('splash'); this.noise = Math.max(this.noise, 0.5); }
      p.y = w.y + TUNE.radius;
      if (this.vel.y < 0) this.vel.y = Math.abs(this.vel.y) * 0.25;
      this.vel.x *= 0.9; this.vel.z *= 0.9;
    }
  }
}
