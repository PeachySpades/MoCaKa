"""Moka: model, rig and materials.  Faces -Y, Z up (glTF: faces +Z, Y up).

Model origin sits at the base of the neck so the game can place Moka by the
centre of the flight sphere.  Run animate_moka.py afterwards for the clips.

Outputs: art/blender/moka.blend (and, after animate_moka.py, assets/hollow/moka.glb)
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from blender_env import *  # noqa  (imports bpy first)
import bmesh
from mathutils import Vector, Matrix

OZ = 0.34            # height of the origin in modelling space
FUR_DARK = (0.075, 0.038, 0.075)
FUR = (0.17, 0.085, 0.135)
FUR_LIGHT = (0.33, 0.18, 0.21)
CREAM = (0.78, 0.60, 0.50)
EAR_IN = (0.62, 0.22, 0.26)
MEMB_IN = (0.10, 0.035, 0.085)
MEMB_OUT = (0.36, 0.10, 0.20)
BONE_C = (0.15, 0.07, 0.11)
CLAW = (0.62, 0.52, 0.45)

sc = reset_scene()


class Part:
    """vertices + faces + per-vertex colour and bone weights, all authored together"""
    def __init__(self, name, mat):
        self.name, self.mat = name, mat
        self.v, self.f, self.c, self.w = [], [], [], []

    def add(self, co, col, w):
        self.v.append(tuple(co)); self.c.append(tuple(col)); self.w.append(dict(w))
        return len(self.v) - 1

    def grid(self, idx, close=False, flip=False):
        for i in range(len(idx) - 1):
            row, nxt = idx[i], idx[i + 1]
            n = len(row)
            for j in range(n if close else n - 1):
                q = [row[j], row[(j + 1) % n], nxt[(j + 1) % n], nxt[j]]
                q = [x for k, x in enumerate(q) if x not in q[:k]]
                if len(q) >= 3:
                    self.f.append(q[::-1] if flip else q)


def mix(a, b, t):
    t = clamp(t)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# ---------------------------------------------------------------------------
# 1. Body and head: one sculpted, blended volume -> even quads
def smin(a, b, k):
    h = np.clip(k - np.abs(a - b), 0, None) / k
    return np.minimum(a, b) - h * h * k * 0.25


def body_mesh():
    from skimage import measure
    st = 0.0085
    lo = np.array([-0.27, -0.27, 0.0]); hi = np.array([0.27, 0.24, 0.72])
    n = np.ceil((hi - lo) / st).astype(int)
    X, Y, Z = np.meshgrid(*[lo[i] + np.arange(n[i]) * st for i in range(3)], indexing='ij')
    X = np.abs(X)
    ell = lambda c, r: (np.sqrt(((X - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2) - 1) * min(r)
    d = ell((0, 0.0, 0.505), (0.178, 0.158, 0.148))                       # skull, wide and round
    d = smin(d, ell((0.092, -0.075, 0.452), (0.082, 0.078, 0.066)), 0.05)  # cheeks
    d = smin(d, ell((0, -0.150, 0.447), (0.060, 0.056, 0.040)), 0.035)     # muzzle
    d = smin(d, ell((0, -0.02, 0.60), (0.10, 0.10, 0.06)), 0.06)           # crown
    b = ell((0, 0.020, 0.245), (0.118, 0.105, 0.165))                      # pear-shaped body
    b = smin(b, ell((0, -0.012, 0.185), (0.112, 0.105, 0.105)), 0.06)      # belly
    b = smin(b, ell((0, 0.02, 0.335), (0.115, 0.095, 0.075)), 0.05)        # shoulders
    b = smin(b, ell((0.060, 0.005, 0.105), (0.046, 0.050, 0.058)), 0.03)   # thighs
    d = smin(d, b, 0.045)
    # soft eye sockets
    s = np.sqrt((X - 0.077) ** 2 + (Y + 0.152) ** 2 + (Z - 0.517) ** 2) - 0.056
    h = np.clip(0.02 - np.abs(d + s), 0, None) / 0.02
    d = np.maximum(d, -s) + h * h * 0.02 * 0.25
    v, f, _, _ = measure.marching_cubes(d, 0.0, spacing=(st,) * 3)
    v += lo
    me = bpy.data.meshes.new("tmp"); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    ob = bpy.data.objects.new("tmp", me); sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    ob.data.remesh_voxel_size = 0.0085; ob.data.remesh_voxel_adaptivity = 0
    bpy.ops.object.voxel_remesh()
    try:
        r = bpy.ops.object.quadriflow_remesh(target_faces=3000, use_mesh_symmetry=False, seed=1)
        print("quadriflow", r, len(ob.data.polygons))
    except Exception as e:
        print("quadriflow unavailable:", e)
    if len(ob.data.polygons) > 6000:
        m = ob.modifiers.new("d", 'DECIMATE'); m.ratio = 5200 / len(ob.data.polygons)
        bpy.ops.object.modifier_apply(modifier="d")
    m = ob.modifiers.new("s", 'SMOOTH'); m.factor = 0.5; m.iterations = 4
    bpy.ops.object.modifier_apply(modifier="s")
    return ob


tmp = body_mesh()
fur = Part("Moka_Fur", "fur")
nrm = [v.normal.copy() for v in tmp.data.vertices]


def body_weight(x, y, z):
    head = smoothstep(0.355, 0.415, z)
    w = {}
    if head > 0:
        w["head"] = head
    b = 1 - head
    if b > 0:
        ch = smoothstep(0.20, 0.33, z)
        leg = smoothstep(0.135, 0.075, z) * smoothstep(0.02, 0.05, abs(x))
        s = "L" if x > 0 else "R"
        w["chest"] = b * ch
        w["leg." + s] = b * (1 - ch) * leg
        w["body"] = b * (1 - ch) * (1 - leg)
    return {k: v for k, v in w.items() if v > 0.001}


def fur_color(x, y, z, n):
    t = 0.5 + 0.5 * n.z
    c = mix(FUR_DARK, FUR, 0.35 + 0.5 * t)
    c = mix(c, FUR_LIGHT, smoothstep(0.42, 0.64, z) * 0.35 * (0.5 - 0.5 * n.y))
    ax = abs(x)
    # heart-shaped pale face: two lobes round the eyes, tapering to the chin
    lobe = math.hypot((ax - 0.072) / 0.088, (z - 0.507) / 0.080)
    chin = math.hypot(ax / 0.092, (z - 0.437) / 0.062)
    m = smoothstep(1.12, 0.86, min(lobe, chin)) * smoothstep(-0.045, -0.095, y)
    c = mix(c, CREAM, m)
    # blush under the eyes
    bl = smoothstep(0.042, 0.012, math.hypot(ax - 0.122, z - 0.452)) * smoothstep(-0.06, -0.10, y)
    c = mix(c, (0.80, 0.33, 0.30), bl * 0.55)
    # belly
    be = smoothstep(1.05, 0.65, math.hypot(ax / 0.090, (z - 0.205) / 0.125)) * smoothstep(-0.02, -0.075, y)
    return mix(c, CREAM, be * 0.85)


for v, n in zip(tmp.data.vertices, nrm):
    x, y, z = v.co
    fur.add((x, y, z), fur_color(x, y, z, n), body_weight(x, y, z))
for p in tmp.data.polygons:
    fur.f.append(list(p.vertices))
from mathutils.bvhtree import BVHTree
BODY_BVH = BVHTree.FromPolygons([v.co[:] for v in tmp.data.vertices], [list(p.vertices) for p in tmp.data.polygons])
bpy.data.objects.remove(tmp)


# 2. Sculpted fur clumps: neck ruff, cheek tufts, crown tuft
def clump(part, base, direction, length, width, bend, w, c0, c1, seg=5, ring=6):
    d = Vector(direction).normalized(); bend = Vector(bend)
    side = d.cross(Vector((0, 0, 1)));  side = side.normalized() if side.length > 0.01 else Vector((1, 0, 0))
    up = side.cross(d).normalized()
    rows = []
    for i in range(seg):
        t = i / seg
        c = Vector(base) + d * length * t + bend * length * t * t
        prof = width * (0.80 + 0.9 * t) * (1 - t) ** 0.62 if t > 0 else width * 0.8
        col = mix(c0, c1, t * 1.15)
        rows.append([part.add(c + side * math.cos(a) * prof + up * math.sin(a) * prof * 0.55, col, w)
                     for a in [2 * math.pi * k / ring for k in range(ring)]])
    tip = part.add(Vector(base) + d * length + bend * length, c1, w)
    part.grid(rows, close=True, flip=True)
    for k in range(ring):
        part.f.append([rows[-1][(k + 1) % ring], rows[-1][k], tip])


import random
random.seed(4)
RUFF0, RUFF1 = (0.50, 0.33, 0.34), (0.92, 0.80, 0.72)
for layer, (n, z, r, L, wd, drop) in enumerate([(13, 0.366, 0.084, 0.100, 0.036, -1.15), (14, 0.384, 0.084, 0.084, 0.034, -0.80), (12, 0.398, 0.078, 0.062, 0.031, -0.40)]):
    for i in range(n):
        a = 2 * math.pi * (i + 0.5 * layer) / n + random.uniform(-.08, .08)
        front = 0.5 - 0.5 * math.sin(a)         # 1 at the chest (-Y)
        rx, ry = r * 1.12, r * 0.98
        base = (math.cos(a) * rx, 0.005 + math.sin(a) * ry, z - 0.012 * front)
        out = (math.cos(a), math.sin(a), drop - 0.25 * front)
        ln = L * (0.8 + 0.45 * front) * random.uniform(0.88, 1.12)
        clump(fur, base, out, ln, wd * random.uniform(.9, 1.15), (0, 0, -0.35), {"chest": 0.65, "head": 0.35},
              mix(FUR, RUFF0, front), mix(FUR_LIGHT, RUFF1, 0.25 + 0.75 * front))
for s in (1, -1):
    for i, (dx, dz, L) in enumerate([(1, -0.15, 0.070), (0.95, -0.6, 0.060), (0.9, 0.3, 0.052)]):
        clump(fur, (s * 0.150, -0.035 + i * 0.012, 0.452 + dz * 0.028), (s * dx, 0.25, dz), L, 0.024, (0, 0.1, -0.15),
              {"head": 1}, FUR, FUR_LIGHT)
for i, (x, L, bx) in enumerate([(0.0, 0.115, 0.30), (0.026, 0.085, 0.55), (-0.028, 0.080, -0.35), (0.008, 0.07, -0.1)]):
    clump(fur, (x, -0.045 + 0.018 * i, 0.640), (bx * 0.4, -0.45 + 0.25 * i, 1), L, 0.021, (bx * 0.6, -0.45, -0.1),
          {"tuft": 1}, FUR, mix(FUR_LIGHT, CREAM, 0.35))


# 3. Ears: big cupped leaves.  The left one has Moka's notch.
def ear(s):
    S = "L" if s > 0 else "R"
    H = 0.335
    base = Vector((s * 0.098, 0.012, 0.595)); lean = Vector((s * 0.36, 0.10, 1)).normalized()
    right = Vector((1, 0, 0)) - lean * lean.x; right.normalize()
    fwd = lean.cross(right) * 1.0                    # points to the front (-Y)
    if fwd.y > 0:
        fwd = -fwd
    rot = Matrix.Rotation(-s * 0.32, 3, lean)        # turn the cups outward a little
    right, fwd = rot @ right, rot @ fwd
    U, V = 15, 11
    for side in (0, 1):      # 0 = inner face, 1 = outer (furry) face
        rows = []
        for i in range(U + 1):
            u = i / U
            wd = 0.094 * (math.sin(math.pi * min(1, u * 0.80 + 0.20)) ** 0.75) * (1 - 0.25 * u) + 0.004
            row = []
            for j in range(V + 1):
                v = -1 + 2 * j / V
                wv = wd
                if s > 0 and v * s > 0.3:            # the notch
                    wv *= 1 - 0.42 * math.exp(-((u - 0.62) / 0.05) ** 2) * smoothstep(0.3, 1, v * s)
                cup = 0.050 * (1 - v * v) * math.sin(math.pi * clamp(u * 0.9 + 0.1)) ** 0.7
                ridge = 0.0035 * math.sin(u * 34) * (1 - abs(v)) * (1 if side == 0 else 0)
                thick = (0.0 if side == 0 else 0.011 * (1 - abs(v) ** 3) * (1 - 0.6 * u))
                p = base + lean * (H * u) + right * (v * wv) - fwd * (cup + thick) + fwd * ridge
                p += Vector((s * 0.035 * u * u, 0.045 * u * u, 0))      # soft curve at the tip
                if side == 0:
                    col = mix(mix(EAR_IN, (0.36, 0.10, 0.17), u), FUR, smoothstep(0.72, 1.0, abs(v)))
                    col = mix(col, (0.80, 0.40, 0.36), 0.35 * (0.5 + 0.5 * math.sin(u * 34)) * (1 - abs(v)))
                else:
                    col = mix(FUR, FUR_DARK, u)
                w2 = smoothstep(0.30, 0.75, u); root = smoothstep(0.10, 0.0, u) * 0.6
                row.append(fur.add(p, col, {"ear1." + S: (1 - w2) * (1 - root), "ear2." + S: w2 * (1 - root), "head": root}))
            rows.append(row)
        fur.grid(rows, flip=(side == 1))


ear(1); ear(-1)


# 4. Tubes for limbs and fingers
def tube(part, pts, radii, wfun, colfun, ring=6):
    rows = []
    for i, p in enumerate(pts):
        p = Vector(p)
        d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        a = d.cross(Vector((0, 0, 1))); a = a.normalized() if a.length > 0.05 else Vector((1, 0, 0))
        b = a.cross(d).normalized()
        t = i / (len(pts) - 1)
        rows.append([part.add(p + (a * math.cos(q) + b * math.sin(q)) * radii[i], colfun(t), wfun(t))
                     for q in [2 * math.pi * k / ring for k in range(ring)]])
    part.grid(rows, close=True, flip=True)
    for r, last in ((rows[0], False), (rows[-1], True)):
        part.f.append(r[::-1] if last else r)


def polyline(pts, n):
    pts = [Vector(p) for p in pts]
    L = [0]
    for a, b in zip(pts[:-1], pts[1:]):
        L.append(L[-1] + (b - a).length)
    out = []
    for i in range(n):
        s = L[-1] * i / (n - 1)
        k = max(j for j in range(len(L) - 1) if L[j] <= s + 1e-9)
        out.append(pts[k].lerp(pts[k + 1], (s - L[k]) / (L[k + 1] - L[k])))
    return out


# Wing landmarks (left side, modelling space)
WZ = 0.335
W = {
    "S": (0.095, 0.015, WZ), "E": (0.285, 0.085, WZ + 0.022), "W": (0.470, -0.085, WZ + 0.030),
    "F2": (0.640, -0.150, WZ + 0.020),
    "F3m": (0.740, -0.110, WZ + 0.030), "F3": (1.030, 0.050, WZ + 0.002),
    "F4m": (0.690, 0.080, WZ + 0.034), "F4": (0.850, 0.330, WZ - 0.006),
    "F5m": (0.540, 0.140, WZ + 0.030), "F5": (0.585, 0.405, WZ - 0.010),
    "B": (0.075, 0.105, 0.150), "T": (0.505, -0.150, WZ + 0.050),
}


def wing(s):
    S = "L" if s > 0 else "R"
    P = {k: Vector((s * v[0], v[1], v[2])) for k, v in W.items()}
    n = lambda b: b + "." + S
    part = memb

    def finger(name, m, tip):          # position and weights along a finger, 0 wrist .. 1 tip
        def pos(t):
            # a gentle quadratic through the knuckle keeps the finger from kinking
            a, b, c = P["W"], P[m], P[tip]
            k = (b - a).length / ((b - a).length + (c - b).length)
            ctrl = (b - a * (1 - k) ** 2 - c * k ** 2) / (2 * k * (1 - k))
            return a * (1 - t) ** 2 + ctrl * 2 * t * (1 - t) + c * t * t
        def w(t):
            h = smoothstep(0.0, 0.10, t); k = smoothstep(0.38, 0.56, t)
            return {n("fore"): 1 - h, n(name + "a"): h * (1 - k), n(name + "b"): h * k}
        return pos, w

    f3, f4, f5 = finger("f3", "F3m", "F3"), finger("f4", "F4m", "F4"), finger("f5", "F5m", "F5")
    f2 = (lambda t: P["W"].lerp(P["F2"], t), lambda t: {n("fore"): 1 - smoothstep(0, .15, t), n("f2"): smoothstep(0, .15, t)})

    def blend(a, b, t):
        out = {}
        for k, v in a.items(): out[k] = out.get(k, 0) + v * (1 - t)
        for k, v in b.items(): out[k] = out.get(k, 0) + v * t
        return out

    def mcol(chord, across):
        c = mix(MEMB_IN, MEMB_OUT, chord ** 1.4 * 0.95)
        vein = max(0, math.sin(chord * 9 + across * 5) ** 8) * 0.18
        return mix(c, (0.55, 0.20, 0.28), vein + 0.12 * math.sin(math.pi * across))

    # finger panels, scalloped at the trailing edge and slightly billowed
    def panel(A, B, scallop, nt=7, ns=11):
        rows = []
        for i in range(ns + 1):
            row = []
            for j in range(nt + 1):
                t = j / nt
                u = (i / ns) * (1 - scallop * math.sin(math.pi * t) ** 0.9)
                p = A[0](u).lerp(B[0](u), t)
                p.z += 0.020 * math.sin(math.pi * t) * math.sin(math.pi * min(1, u * 0.9 + 0.05))
                row.append(part.add(p, mcol(u, t), blend(A[1](u), B[1](u), t)))
            rows.append(row)
        part.grid(rows, flip=(s < 0))

    panel(f2, f3, 0.10, 4)
    panel(f3, f4, 0.17)
    panel(f4, f5, 0.17)

    # arm panel: body side .. finger 5, leading arm .. scalloped trailing edge
    NA, NB = 14, 9
    lead = polyline([P["S"], P["E"], P["W"]], NA + 1)
    la, lb = (P["E"] - P["S"]).length, (P["W"] - P["E"]).length
    ke = la / (la + lb)
    def arm_w(a):
        e = smoothstep(ke - 0.12, ke + 0.12, a); r = smoothstep(0.10, 0.0, a)
        return {"chest": r, n("upper"): (1 - r) * (1 - e), n("fore"): (1 - r) * e}
    rows = []
    for i in range(NA + 1):
        a = i / NA; row = []
        root = P["S"].lerp(P["B"], 1); tr = root.lerp(P["F5"], a)
        tr += (P["W"].lerp(P["S"], .5) - tr) * 0.30 * math.sin(math.pi * a) ** 0.9     # scallop
        for j in range(NB + 1):
            b = j / NB
            p = lead[i].lerp(tr, b) if a < 1 else f5[0](b)
            p = Vector(p)
            if a < 1:
                k = smoothstep(0.75, 1.0, a)
                p = p.lerp(f5[0](b) + (lead[i] - P["W"]) * (1 - b) + (tr - P["F5"]) * b, k)
            p.z += 0.025 * math.sin(math.pi * a) * math.sin(math.pi * b)
            low = smoothstep(0.15, 0.95, b)
            wb = blend({"body": low, "chest": 1 - low}, blend(arm_w(a), f5[1](b), smoothstep(0.45, 1.0, a) * smoothstep(0.0, 0.25, b)), smoothstep(0.0, 0.30, a))
            row.append(part.add(p, mcol(b * 0.9, a), wb))
        rows.append(row)
    part.grid(rows, flip=(s > 0))
    # propatagium: the small sail in front of the elbow
    rows = []
    for i in range(9):
        a = i / 8
        l = polyline([P["S"], P["E"], P["W"]], 9)[i]
        q = P["S"].lerp(P["W"], a); q = l.lerp(q, 0.72)
        rows.append([part.add(l, MEMB_IN, arm_w(a)), part.add(l.lerp(q, .5), MEMB_IN, arm_w(a)), part.add(q, mix(MEMB_IN, FUR, .5), arm_w(a))])
    part.grid(rows, flip=(s < 0))

    # arm and finger bones on top of the membrane
    al = polyline([P["S"], P["E"], P["W"]], 13)
    rad = [0.040, .035, .030, .027, .025, .024, .026, .023, .020, .018, .017, .018, .020]
    tube(fur, al, rad, arm_w, lambda t: mix(FUR, BONE_C, t), 8)
    for f, r0, N in ((f3, .0115, 11), (f4, .0105, 10), (f5, .0105, 10), (f2, .009, 5)):
        pts = [f[0](k / (N - 1)) + Vector((0, 0, 0.003)) for k in range(N)]
        rr = [r0 * (1.0 - 0.72 * k / (N - 1)) * (1.28 if abs(k / (N - 1) - 0.47) < 0.06 else 1) for k in range(N)]
        tube(fur, pts, rr, f[1], lambda t: mix(BONE_C, FUR_LIGHT, t * 0.6), 5)
    # thumb claw
    tube(fur, [P["W"], P["W"].lerp(P["T"], .5) + Vector((0, 0, .012)), P["T"]], [.014, .011, .002], lambda t: {n("fore"): 1}, lambda t: mix(BONE_C, CLAW, t), 6)


memb = Part("Moka_Wings", "membrane")
wing(1); wing(-1)

# 5. Legs, feet, toes
for s in (1, -1):
    S = "L" if s > 0 else "R"
    hip, ank = Vector((s * 0.060, 0.004, 0.090)), Vector((s * 0.062, -0.012, 0.030))
    tube(fur, [hip, hip.lerp(ank, .5), ank], [.024, .017, .014], lambda t: {"leg." + S: 1 - smoothstep(.6, 1, t), "foot." + S: smoothstep(.6, 1, t)}, lambda t: mix(FUR, BONE_C, t), 7)
    for k, a in enumerate((-0.55, 0.0, 0.55, 3.14)):
        d = Vector((math.sin(a) * 0.8, -math.cos(a), 0)); L = 0.044 if k < 3 else 0.026
        tube(fur, [ank + d * .004, ank + d * L * .55 + Vector((0, 0, -.004)), ank + d * L + Vector((0, 0, -.016))], [.0095, .0085, .006],
             lambda t: {"foot." + S: 1}, lambda t: mix(BONE_C, FUR_LIGHT, .3), 5)
        tube(fur, [ank + d * L * .95 + Vector((0, 0, -.014)), ank + d * L * 1.32 + Vector((0, 0, -.022)), ank + d * L * 1.45 + Vector((0, 0, -.034))], [.0055, .004, .0008],
             lambda t: {"foot." + S: 1}, lambda t: CLAW, 5)


# 6. Face: eyes, lids, nose, mouth, fangs, echo mark
eyes = Part("Moka_Eyes", "eye"); gloss = Part("Moka_Gloss", "gloss")
EYE_R = 0.0625
def eye_center(s): return Vector((s * 0.0775, -0.112, 0.512))
def eye_dir(s): return Vector((s * 0.09, -1, 0.02)).normalized()
def sphere_dir(f, u, v, th, ph): return f * math.cos(th) + (u * math.cos(ph) + v * math.sin(ph)) * math.sin(th)

for s in (1, -1):
    S = "L" if s > 0 else "R"
    c, f = eye_center(s), eye_dir(s)
    u = f.cross(Vector((0, 0, 1))).normalized(); v = u.cross(f).normalized()
    ths = [0, .20, .40, .56, .60, .70, .82, .92, .97, 1.02, 1.12, 1.35, 1.7, 2.2]
    NP = 28; rows = []
    for th in ths:
        row = []
        for k in range(NP):
            ph = 2 * math.pi * k / NP
            p = c + sphere_dir(f, u, v, th, ph) * EYE_R
            vert = math.sin(ph)
            if th < .58: col = (0.004, 0.006, 0.012)
            elif th < .95:       # iris: deep teal above to luminous mint-gold below
                k2 = clamp(0.5 - 0.5 * vert)
                col = mix((0.010, 0.10, 0.15), (0.20, 0.72, 0.52), k2 ** 1.3 * 0.9 + 0.1 * (th - .58))
                col = mix(col, (0.95, 0.72, 0.28), smoothstep(.72, .58, th) * 0.55)
            elif th < 1.0: col = (0.006, 0.02, 0.035)
            else: col = mix((0.80, 0.78, 0.80), (0.42, 0.34, 0.40), clamp(0.5 + 0.5 * vert) * 0.6)
            row.append(eyes.add(p, col, {"eye." + S: 1}))
            if th == 0: row = [row[0]] * NP; break
        rows.append(row)
    eyes.grid(rows, close=True)
    # catch lights: one big, one small, fixed to the head so they stay lively
    for (ox, oy, r) in ((-0.40, 0.42, 0.0150), (0.34, -0.36, 0.0068)):
        d = (f + u * ox * 0.9 + v * oy * 0.9).normalized()
        a = d.cross(Vector((0, 0, 1))).normalized(); b = a.cross(d)
        cc = c + d * (EYE_R + 0.0012)
        m = gloss.add(cc + d * .0012, (1, 1, 1), {"head": 1})
        ring = [gloss.add(cc + (a * math.cos(q) + b * math.sin(q) * 1.15) * r, (1, 1, 1), {"head": 1}) for q in [2 * math.pi * k / 14 for k in range(14)]]
        for k in range(14): gloss.f.append([m, ring[k], ring[(k + 1) % 14]])
    # eyelids: shells that rotate about the eye's side axis (bones lidU / lidD)
    for up in (1, -1):
        bone = ("lidU." if up > 0 else "lidD.") + S
        rows = []
        for i in range(8):
            el = ((0.50 if up > 0 else 0.70) + 1.05 * i / 7) * up          # elevation above the gaze line, open pose
            row = []
            for k in range(15):
                az = -1.45 + 2.9 * k / 14
                d = (f * math.cos(az) + u * math.sin(az)) * math.cos(el) + v * math.sin(el)
                rr = EYE_R * (1.050 + (0.03 if i == 0 else 0))
                edge = i == 0
                col = mix(CREAM, FUR, 0.35 + 0.65 * i / 7) if not edge else ((0.05, 0.02, 0.04) if up > 0 else mix(CREAM, FUR, .5))
                row.append(fur.add(c + d * rr, col, {bone: 1}))
            rows.append(row)
        fur.grid(rows, flip=(up > 0))

# nose: soft heart
def blob(part, c, r, col, w, nu=12, nv=8, shape=None):
    rows = []
    for i in range(nv + 1):
        th = math.pi * i / nv; row = []
        for k in range(nu):
            ph = 2 * math.pi * k / nu
            d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
            p = Vector((d.x * r[0], d.y * r[1], d.z * r[2]))
            if shape: p = shape(p, d)
            row.append(part.add(Vector(c) + p, col(d) if callable(col) else col, w))
            if i in (0, nv): row = [row[0]] * nu; break
        rows.append(row)
    part.grid(rows, close=True, flip=True)

blob(gloss_nose := Part("Moka_Nose", "nose"), (0, -0.2055, 0.4655), (0.0215, 0.013, 0.0145), lambda d: mix((0.20, 0.045, 0.075), (0.42, 0.12, 0.15), 0.5 + 0.5 * d.z), {"head": 1},
     shape=lambda p, d: Vector((p.x * (1.0 + 0.35 * d.z), p.y, p.z - 0.004 * (1 - abs(d.x)) * (1 if d.z > 0 else -1))))
# mouth: a dark pocket with a tongue, flattened when closed (bone 'mouth' scales it open)
mouth = Part("Moka_Mouth", "mouth")
MC = (0, -0.1935, 0.4310)
blob(mouth, MC, (0.030, 0.016, 0.028), lambda d: mix((0.05, 0.008, 0.018), (0.20, 0.03, 0.06), 0.5 - 0.5 * d.z), {"mouth": 1}, 14, 8,
     shape=lambda p, d: Vector((p.x * (1 - 0.25 * max(0, -d.z)), p.y, p.z)))
blob(mouth, (0, -0.2025, 0.4160), (0.017, 0.010, 0.010), (0.72, 0.20, 0.24), {"mouth": 1}, 10, 6)
teeth = Part("Moka_Teeth", "teeth")
for s in (1, -1):
    tube(teeth, [(s * 0.0165, -0.2045, 0.4440), (s * 0.0165, -0.2085, 0.4340), (s * 0.0160, -0.2080, 0.4225)], [.0058, .0045, .0006], lambda t: {"head": 1}, lambda t: (0.92, 0.88, 0.80), 6)

# echo mark: three nested sound arcs on the brow.  It lights when Moka calls.
mark = Part("Moka_Mark", "mark")
def brow_point(x, z):       # project onto the sculpted brow
    hit, nr, _, _ = BODY_BVH.ray_cast(Vector((x, -0.5, z)), Vector((0, 1, 0)))
    return hit - Vector((0, 0.0035, 0))
for r, wd, sp in ((0.012, 0.0045, 1.2), (0.026, 0.0042, 0.95), (0.040, 0.0038, 0.75)):
    rows = []
    for k in range(13):
        a = math.pi / 2 - sp + 2 * sp * k / 12
        wv = wd * math.sin(math.pi * (0.08 + 0.84 * k / 12))
        rows.append([mark.add(brow_point(math.cos(a) * (r + e * wv), 0.566 + math.sin(a) * (r + e * wv)) + Vector((0, -0.002 if e == 0 else 0, 0)), (0.35, 0.9, 1.0), {"head": 1}) for e in (-1, 0, 1)])
    mark.grid(rows, flip=False)


# ---------------------------------------------------------------------------
# Rig
arm = bpy.data.armatures.new("MokaRig"); rig = bpy.data.objects.new("MokaRig", arm)
sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig
bpy.ops.object.select_all(action='DESELECT'); rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
O = Vector((0, 0, OZ))
def bone(name, h, t, parent=None, deform=True):
    b = arm.edit_bones.new(name); b.head = Vector(h) - O; b.tail = Vector(t) - O; b.use_deform = deform
    if parent: b.parent = arm.edit_bones[parent]
    return b
bone("root", (0, 0, OZ), (0, 0.12, OZ), None, False)
bone("chest", (0, 0.02, 0.27), (0, 0.02, 0.40), "root")
bone("body", (0, 0.02, 0.27), (0, 0.02, 0.08), "chest")
bone("head", (0, 0.0, 0.395), (0, 0.0, 0.62), "chest")
bone("tuft", (0, -0.03, 0.635), (0, -0.07, 0.74), "head")
bone("mouth", (0, -0.19, 0.4455), (0, -0.19, 0.405), "head")
for s, S in ((1, "L"), (-1, "R")):
    m = lambda p: (s * p[0], p[1], p[2])
    n = lambda b: b + "." + S
    bone(n("ear1"), m((0.098, 0.012, 0.600)), m((0.140, 0.040, 0.755)), "head")
    bone(n("ear2"), m((0.140, 0.040, 0.755)), m((0.225, 0.090, 0.915)), n("ear1"))
    c = eye_center(s)
    bone(n("eye"), c, c + eye_dir(s) * 0.08, "head")
    bone(n("lidU"), c, c + eye_dir(s) * 0.07 + Vector((0, 0, .03)), "head")
    bone(n("lidD"), c, c + eye_dir(s) * 0.07 - Vector((0, 0, .03)), "head")
    bone(n("upper"), m(W["S"]), m(W["E"]), "chest")
    bone(n("fore"), m(W["E"]), m(W["W"]), n("upper"))
    bone(n("f2"), m(W["W"]), m(W["F2"]), n("fore"))
    for f in ("f3", "f4", "f5"):
        F = f.upper()
        bone(n(f + "a"), m(W["W"]), m(W[F + "m"]), n("fore"))
        bone(n(f + "b"), m(W[F + "m"]), m(W[F]), n(f + "a"))
    bone(n("leg"), m((0.060, 0.004, 0.105)), m((0.062, -0.012, 0.034)), "body")
    bone(n("foot"), m((0.062, -0.012, 0.034)), m((0.062, -0.060, 0.022)), n("leg"))
bpy.ops.object.mode_set(mode='OBJECT')
for col_name, names in {"Body": ["root", "chest", "body", "head", "tuft"], "Face": ["mouth", "eye", "lidU", "lidD"], "Ears": ["ear"],
                        "Wings": ["upper", "fore", "f2", "f3", "f4", "f5"], "Legs": ["leg", "foot"]}.items():
    bc = arm.collections.new(col_name)
    for b in arm.bones:
        if any(b.name.startswith(k) for k in names): bc.assign(b)
arm.display_type = 'OCTAHEDRAL'; rig.show_in_front = True


# Materials (vertex colour driven, no textures to stream)
def vc_mat(name, rough, emit=0.0, sheen=0.0, double=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_backface_culling = not double
    nt = m.node_tree; p = nt.nodes.get("Principled BSDF")
    a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"
    nt.links.new(a.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (0.35, 0.9, 1.0, 1) if name == "mark" else (1, 1, 1, 1)
        p.inputs["Emission Strength"].default_value = emit
    return m
MATS = {"fur": vc_mat("fur", 0.82), "membrane": vc_mat("membrane", 0.55, double=True), "eye": vc_mat("eye", 0.08),
        "gloss": vc_mat("gloss", 0.2, 1.0), "nose": vc_mat("nose", 0.25), "mouth": vc_mat("mouth", 0.5),
        "teeth": vc_mat("teeth", 0.3), "mark": vc_mat("mark", 0.4, 0.8)}

total = 0
for part in (fur, memb, eyes, gloss, gloss_nose, mouth, teeth, mark):
    me = bpy.data.meshes.new(part.name)
    me.from_pydata([tuple(Vector(v) - O) for v in part.v], [], part.f)
    ob = bpy.data.objects.new(part.name, me); sc.collection.objects.link(ob)
    a = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set("color", np.array([(*c, 1) for c in part.c], np.float32).ravel())
    me.color_attributes.active_color = a
    me.materials.append(MATS[part.mat])
    groups = {}
    for i, w in enumerate(part.w):
        items = sorted(((k, x) for k, x in w.items() if x > 0.004), key=lambda t: -t[1])[:4]
        tot = sum(x for _, x in items)
        for k, x in items:
            if k not in groups: groups[k] = ob.vertex_groups.new(name=k)
            groups[k].add([i], x / tot, 'REPLACE')
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    ob.parent = rig
    md = ob.modifiers.new("Armature", 'ARMATURE'); md.object = rig
    me.validate(); me.update()
    tris = sum(len(p.vertices) - 2 for p in me.polygons); total += tris
    print(part.name, len(me.vertices), "verts", tris, "tris")
print("Moka total", total, "tris", len(arm.bones), "bones")
save_blend("moka.blend")
