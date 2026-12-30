// Collision distance field for The Hollow, baked in Blender by art/tools/build_cave.py.
// Positive = inside rock, negative = open air (metres). Game axes, Y up.
import * as THREE from 'three';

export class CaveField {
  constructor(buffer, header) {
    this.data = new Int8Array(buffer);
    this.o = header.origin;
    this.cell = header.cell;
    this.n = header.size;
    this.scale = header.scale;
    this.nx = this.n[0]; this.nxy = this.n[0] * this.n[1];
  }

  // stamp solid props (capsules: pillars, stems, stones) into the field, so they
  // block both flight and sound
  stamp(solids) {
    const o = this.o, n = this.n;
    for (const { a, b, r } of solids) {
      const lo = [0, 1, 2].map((i) => Math.max(0, Math.floor(Math.min(a[i], b[i]) - r - 3 - o[i])));
      const hi = [0, 1, 2].map((i) => Math.min(n[i] - 1, Math.ceil(Math.max(a[i], b[i]) + r + 3 - o[i])));
      const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], L2 = d[0] ** 2 + d[1] ** 2 + d[2] ** 2 || 1;
      for (let z = lo[2]; z <= hi[2]; z++) for (let y = lo[1]; y <= hi[1]; y++) for (let x = lo[0]; x <= hi[0]; x++) {
        const p = [o[0] + x - a[0], o[1] + y - a[1], o[2] + z - a[2]];
        const t = Math.max(0, Math.min(1, (p[0] * d[0] + p[1] * d[1] + p[2] * d[2]) / L2));
        const v = r - Math.hypot(p[0] - d[0] * t, p[1] - d[1] * t, p[2] - d[2] * t);
        const i = x + y * this.nx + z * this.nxy, q = Math.round(v / this.scale);
        if (q > this.data[i]) this.data[i] = Math.min(127, q);
      }
    }
  }

  raw(ix, iy, iz) {
    if (ix < 0 || iy < 0 || iz < 0 || ix >= this.n[0] || iy >= this.n[1] || iz >= this.n[2]) {
      // outside the grid: rock, except above the top (the night sky over the exit)
      return iy >= this.n[1] ? -8 : 8;
    }
    return this.data[ix + iy * this.nx + iz * this.nxy] * this.scale;
  }

  // trilinear distance at a point
  dist(x, y, z) {
    const fx = (x - this.o[0]) / this.cell, fy = (y - this.o[1]) / this.cell, fz = (z - this.o[2]) / this.cell;
    const ix = Math.floor(fx), iy = Math.floor(fy), iz = Math.floor(fz);
    const tx = fx - ix, ty = fy - iy, tz = fz - iz;
    const c000 = this.raw(ix, iy, iz), c100 = this.raw(ix + 1, iy, iz);
    const c010 = this.raw(ix, iy + 1, iz), c110 = this.raw(ix + 1, iy + 1, iz);
    const c001 = this.raw(ix, iy, iz + 1), c101 = this.raw(ix + 1, iy, iz + 1);
    const c011 = this.raw(ix, iy + 1, iz + 1), c111 = this.raw(ix + 1, iy + 1, iz + 1);
    const a = c000 + (c100 - c000) * tx, b = c010 + (c110 - c010) * tx;
    const c = c001 + (c101 - c001) * tx, d = c011 + (c111 - c011) * tx;
    const e = a + (b - a) * ty, f = c + (d - c) * ty;
    return e + (f - e) * tz;
  }

  // gradient points from air into rock; returns normalized vector into `out`
  grad(x, y, z, out = new THREE.Vector3()) {
    const h = 0.35;
    out.set(
      this.dist(x + h, y, z) - this.dist(x - h, y, z),
      this.dist(x, y + h, z) - this.dist(x, y - h, z),
      this.dist(x, y, z + h) - this.dist(x, y, z - h));
    const l = out.length();
    return l > 1e-6 ? out.multiplyScalar(1 / l) : out.set(0, 1, 0);
  }

  // sphere-trace a ray through the air; returns hit distance or -1
  raycast(o, dir, maxDist, radius = 0) {
    let t = 0;
    for (let i = 0; i < 96 && t < maxDist; i++) {
      const d = -this.dist(o.x + dir.x * t, o.y + dir.y * t, o.z + dir.z * t) - radius;
      if (d < 0.05) return t;
      t += Math.max(d * 0.9, 0.12);
    }
    return -1;
  }

  // line of sight between two points, through the air only
  clear(a, b, radius = 0) {
    const dir = _v.subVectors(b, a); const L = dir.length();
    if (L < 1e-4) return true;
    dir.multiplyScalar(1 / L);
    return this.raycast(a, dir, L, radius) < 0;
  }

  // a 3D texture for shaders (sound occlusion): R8, 0..255 maps -8..8 m
  texture() {
    const n = this.n, src = this.data, out = new Uint8Array(src.length);
    for (let i = 0; i < src.length; i++) out[i] = Math.max(0, Math.min(255, src[i] + 128));
    const tex = new THREE.Data3DTexture(out, n[0], n[1], n[2]);
    tex.format = THREE.RedFormat; tex.type = THREE.UnsignedByteType;
    tex.minFilter = tex.magFilter = THREE.LinearFilter;
    tex.unpackAlignment = 1; tex.needsUpdate = true;
    return tex;
  }
}
const _v = new THREE.Vector3();
