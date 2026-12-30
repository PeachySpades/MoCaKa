"""Small authoring kit shared by the prop and creature tools: parts with colour,
glow (vertex alpha) and bone weights, plus tubes, blobs, lathes and crystals."""
import math, random
import numpy as np
from blender_env import *  # noqa
from mathutils import Vector, Matrix, noise

TAU = 2 * math.pi

def mix(a, b, t):
    t = clamp(t); return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

def wob(p, f=1.0, seed=0.0):
    return noise.noise(Vector(p) * f + Vector((seed * 17.1, seed * 5.3, seed * 9.7)))

class Part:
    def __init__(self, name): self.name = name; self.v, self.f, self.c, self.w = [], [], [], []
    def add(self, co, col, glow=0.0, w=None):
        self.v.append(Vector(co)); self.c.append((*col[:3], glow)); self.w.append(w or {}); return len(self.v) - 1
    def grid(self, rows, close=False, flip=False):
        for a, b in zip(rows[:-1], rows[1:]):
            n = len(a)
            for j in range(n if close else n - 1):
                q = [a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]]
                q = [x for k, x in enumerate(q) if x not in q[:k]]
                if len(q) > 2: self.f.append(q[::-1] if flip else q)
    def tube(self, pts, radii, col, glow=lambda t: 0.0, w=lambda t: None, ring=7, caps=True, rough=0.0, seed=0):
        rows = []; pts = [Vector(p) for p in pts]; prev = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = prev - d * prev.dot(d) if prev else d.cross(Vector((0.13, 0.2, 1)) if abs(d.z) < .95 else Vector((1, 0, 0)))
            a.normalize(); prev = a; b = d.cross(a); t = i / (len(pts) - 1); row = []
            for k in range(ring):
                q = TAU * k / ring; o = a * math.cos(q) + b * math.sin(q)
                r = radii[i] * (1 + rough * wob(p + o * radii[i], 1.6 / max(radii[0], .01), seed))
                row.append(self.add(p + o * r, col(t) if callable(col) else col, glow(t), w(t)))
            rows.append(row)
        self.grid(rows, close=True)
        if caps: self.f += [rows[0][::-1], rows[-1][:]]
        return rows
    def lathe(self, prof, col, ring=14, center=(0, 0, 0), rough=0.0, seed=0, squash=None, flip=False):
        """prof: [(radius, z)] bottom to top; col(t, angle) -> (rgb, glow)"""
        rows = []; c = Vector(center)
        for i, (r, z) in enumerate(prof):
            row = []
            for k in range(ring):
                q = TAU * k / ring; o = Vector((math.cos(q), math.sin(q), 0)); p = o * r + Vector((0, 0, z))
                p += o * r * rough * wob(p, 1.3, seed) * 1.6
                if squash: p = squash(p)
                cc, g = col(i / (len(prof) - 1), q); row.append(self.add(c + p, cc, g))
            rows.append(row)
        self.grid(rows, close=True, flip=flip); return rows
    def blob(self, c, r, col, glow=0.0, w=None, nu=12, nv=8, rough=0.0, seed=0, freq=1.0):
        rows = []; r = (r, r, r) if not hasattr(r, "__len__") else r
        for i in range(nv + 1):
            th = math.pi * i / nv; row = []
            for k in range(nu):
                ph = TAU * k / nu; d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
                m = 1 + rough * (wob(d, 1.4 * freq, seed) + .5 * wob(d, 3.1 * freq, seed + 3))
                p = Vector((d.x * r[0], d.y * r[1], d.z * r[2])) * m
                cc = col(d) if callable(col) else col
                row.append(self.add(Vector(c) + p, cc, glow(d) if callable(glow) else glow, w(d) if callable(w) else w))
                if i in (0, nv): row = [row[0]] * nu; break
            rows.append(row)
        self.grid(rows, close=True, flip=True)
    def crystal(self, base, direction, length, width, c0, c1, g0, g1, sides=6, seed=0, w=None):
        """faceted prism with a chisel tip; vertices are split so facets stay sharp"""
        rnd = random.Random(seed); d = Vector(direction).normalized()
        a = d.orthogonal().normalized(); a.rotate(Matrix.Rotation(rnd.uniform(0, TAU), 3, d)); b = d.cross(a); base = Vector(base)
        ang = [TAU * (k + rnd.uniform(-.16, .16)) / sides for k in range(sides)]; rr = [width * rnd.uniform(.82, 1.12) for _ in ang]
        lo = [base + (a * math.cos(q) + b * math.sin(q)) * r * .82 for q, r in zip(ang, rr)]
        hi = [base + d * length * (.70 + rnd.uniform(-.05, .06)) + (a * math.cos(q) + b * math.sin(q)) * r for q, r in zip(ang, rr)]
        tip = base + d * length + a * width * rnd.uniform(-.35, .35) + b * width * rnd.uniform(-.35, .35)
        for k in range(sides):
            n = (k + 1) % sides; sh = rnd.uniform(.72, 1.25)
            f = lambda c: tuple(min(1, x * sh) for x in c)
            q = [self.add(lo[k], f(c0), g0, w), self.add(lo[n], f(c0), g0, w), self.add(hi[n], f(c1), g1 * .7, w), self.add(hi[k], f(c1), g1 * .7, w)]; self.f.append(q)
            sh *= rnd.uniform(.9, 1.35); self.f.append([self.add(hi[k], f(c1), g1 * .7, w), self.add(hi[n], f(c1), g1 * .7, w), self.add(tip, f(c1), g1, w)])
    def box(self, c, h, col, glow=0.0, rough=0.0, seed=0, rot=None, bevel=0.12, n=3):
        """worn stone block: a subdivided, rounded cube with chipped edges"""
        c = Vector(c); h = Vector(h); bv = bevel * min(h)
        for ax in range(3):
            for s in (1, -1):
                u, v = (ax + 1) % 3, (ax + 2) % 3; rows = []
                for i in range(n + 1):
                    row = []
                    for j in range(n + 1):
                        p = Vector((0, 0, 0)); p[ax] = s * h[ax]; p[u] = h[u] * (2 * i / n - 1); p[v] = h[v] * (2 * j / n - 1)
                        q = Vector([max(-h[k] + bv, min(h[k] - bv, p[k])) for k in range(3)]); d = p - q
                        p = q + (d.normalized() * bv if d.length > 1e-6 else d)
                        p += p.normalized() * rough * wob(p + c, 1.1, seed)
                        if rot: p = rot @ p
                        cc = col(c + p) if callable(col) else col; row.append(self.add(c + p, cc, glow))
                    rows.append(row)
                self.grid(rows, flip=(s < 0))
    def merge(self, other, M=Matrix.Identity(4)):
        o = len(self.v); self.v += [M @ v for v in other.v]; self.c += other.c; self.w += other.w; self.f += [[i + o for i in f] for f in other.f]
    def build(self, col, mat, flat=False, merge=None):
        import bmesh
        me = bpy.data.meshes.new(self.name); me.from_pydata([v[:] for v in self.v], [], self.f)
        ob = bpy.data.objects.new(self.name, me); col.objects.link(ob)
        a = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT'); a.data.foreach_set("color", np.array(self.c, np.float32).ravel()); me.color_attributes.active_color = a
        me.materials.append(mat); me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), not flat)); me.validate(); me.update()
        if any(self.w):
            gs = {}
            for i, w in enumerate(self.w):
                it = sorted(((k, x) for k, x in w.items() if x > .004), key=lambda t: -t[1])[:4]; tot = sum(x for _, x in it) or 1
                for k, x in it: gs.setdefault(k, None) or gs.__setitem__(k, ob.vertex_groups.new(name=k) if k not in ob.vertex_groups else ob.vertex_groups[k]); gs[k].add([i], x / tot, 'REPLACE')
        return ob

def vc_material(name, rough=.8, glow=2.0):
    """vertex colour = albedo, vertex alpha = self glow (same convention as the game shader)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; p = nt.nodes.get("Principled BSDF")
    a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"; nt.links.new(a.outputs[0], p.inputs["Base Color"]); nt.links.new(a.outputs[0], p.inputs["Emission Color"])
    k = nt.nodes.new("ShaderNodeMath"); k.operation = 'MULTIPLY'; k.inputs[1].default_value = glow; nt.links.new(a.outputs[1], k.inputs[0]); nt.links.new(k.outputs[0], p.inputs["Emission Strength"])
    p.inputs["Roughness"].default_value = rough; m.use_backface_culling = False; return m
