# Echo Caves creatures, sculpt pass. Each creature's main forms are built as one metaball field (so body, neck,
# head and tail flow into a single surface, with negative balls carving dishes such as the owl's face disc), given
# sculpted surface detail by noise displacement, relaxed and decimated to budget; then feathers, ruffs, plates, moss,
# mushrooms, wings and legs are placed on that surface by BVH lookups. Colours are painted procedurally per vertex
# (pattern, warm tops, cool dark undersides, cavity darkening, brush noise) in the moka2 manner.
# Bones, bone names, sizes, facing (-Y in Blender = +Z glTF) and origins match bat_foes v1, so every clip still applies.
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion, noise
from mathutils.bvhtree import BVHTree
import bat_foes as F
from bat_foes import blade, materials
from bat_extras import ellipsoid, tube, revolve, curve, srgb

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
K = .573                                   # metaball surface radius / element radius (stiffness 2, threshold .6)

def sm(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def mix(c0, c1, t):
    c0 = srgb(c0) if isinstance(c0, str) else c0; c1 = srgb(c1) if isinstance(c1, str) else c1
    return tuple(c0[i] + (c1[i] - c0[i]) * t for i in range(3)) + (1.0,)
def C(h): return srgb(h)
def nz(p, s, o=0.0): return noise.noise(Vector(p) * s + Vector((o, o * .7, o * 1.3)))

class SM:
    """mesh under construction: verts, faces, colour per vertex, bone (str) or weights (dict) per vertex, material per face/vertex"""
    def __init__(s): s.v = []; s.f = []; s.c = []; s.m = []; s.b = []; s.vm = []; s.core = []
    def add(s, verts, faces, col, bone, mat=0, core=False):
        s.core += [core] * len(verts)
        o = len(s.v); verts = [Vector(v) for v in verts]; s.v += verts
        cols = col if isinstance(col, list) else [col] * len(verts)
        s.c += [srgb(x) if isinstance(x, str) else x for x in cols]
        s.f += [tuple(i + o for i in f) for f in faces]; s.m += [mat] * len(faces); s.vm += [mat] * len(verts)
        s.b += bone if isinstance(bone, list) else [bone] * len(verts)
        return s

class Meta:
    def __init__(s): s.e = []
    def ball(s, c, rad, stiff=2.0, neg=False):
        s.e.append(("BALL", Vector(c), rad / K, (1, 1, 1), Quaternion(), stiff, neg)); return s
    def ell(s, c, semi, rot=None, stiff=2.0, neg=False):
        mx = max(semi); s.e.append(("ELLIPSOID", Vector(c), mx / K, tuple(x / mx for x in semi), rot or Quaternion(), stiff, neg)); return s
    def chain(s, pts, radii, step=.45, stiff=2.0):
        pts = [Vector(p) for p in pts]
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]; ra, rb = radii[i], radii[i + 1]; L = (b - a).length
            n = max(1, int(L / (step * min(ra, rb))))
            for k in range(n + (1 if i == len(pts) - 2 else 0)):
                t = k / n; s.ball(a.lerp(b, t), ra + (rb - ra) * t, stiff)
        return s
    def mesh(s, sc, name, res):
        mb = bpy.data.metaballs.new("mb" + name); mb.resolution = res; mb.render_resolution = res; mb.threshold = .6
        for typ, c, r, sz, q, st, neg in s.e:
            el = mb.elements.new(type=typ); el.co = c; el.radius = r; el.stiffness = st; el.use_negative = neg
            if typ != "BALL": el.size_x, el.size_y, el.size_z = sz; el.rotation = q
        ob = bpy.data.objects.new("mb" + name, mb); sc.collection.objects.link(ob)
        dg = sc.view_layers[0].depsgraph; dg.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob); bpy.data.metaballs.remove(mb)
        return me

def ntris(me): return sum(len(p.vertices) - 2 for p in me.polygons)

def make_core(sc, name, meta, res, disp=None, target=2000, smooth=2):
    """metaball field -> sculpt displacement -> relax -> decimate; returns verts, faces, normals, bvh"""
    me = meta.mesh(sc, name, res)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.normal_update()
    if disp:
        moves = [v.normal * disp(v.co.copy(), v.normal.copy()) for v in bm.verts]
        for v, d in zip(bm.verts, moves): v.co += d
    me2 = bpy.data.meshes.new("tmpcore"); bm.to_mesh(me2); bm.free()
    ob = bpy.data.objects.new("tmpcore", me2); sc.collection.objects.link(ob)
    if smooth: md = ob.modifiers.new("s", "SMOOTH"); md.factor = .5; md.iterations = smooth
    t0 = ntris(me2)
    if target and t0 > target: md = ob.modifiers.new("d", "DECIMATE"); md.ratio = target / t0; md.use_collapse_triangulate = True
    dg = sc.view_layers[0].depsgraph; dg.update()
    me3 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me2)
    bm = bmesh.new(); bm.from_mesh(me3); bpy.data.meshes.remove(me3)
    bmesh.ops.triangulate(bm, faces=bm.faces); bm.verts.index_update(); bm.normal_update()
    verts = [v.co.copy() for v in bm.verts]; norms = [v.normal.copy() for v in bm.verts]
    faces = [tuple(v.index for v in f.verts) for f in bm.faces]
    bvh = BVHTree.FromBMesh(bm); bm.free()
    return verts, faces, norms, bvh

def on(bvh, p):
    loc, n, i, d = bvh.find_nearest(Vector(p)); return loc, n

def tangent_dir(n, want):
    want = Vector(want); t = want - n * want.dot(n)
    return t.normalized() if t.length > 1e-6 else n.orthogonal().normalized()

def feather(m, p0, p1, w, bone, cfun, up, bend=-.04, n=3, cols=2, thick=.014, cup=0.0, mat=0):
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; L = d.length; dn = d.normalized()
    v, f = blade(p0, p1, w, bend, n, Vector(up), thick, cols, cup)
    m.add(v, f, [cfun(max(0, min(1, (p - p0).dot(dn) / L)), p) for p in v], bone, mat)

def weights_list(ws): return [dict(w) for w in ws]

# =========================================================================================== OWL
def owl(sc):
    P = dict(umber="#6a4630", umber_d="#47301f", buff="#b08e66", cream="#dccbaa", disc="#d3c2a2", disc_d="#9c7f5c", rim="#3b281a",
             eye="#e3a23a", pupil="#1b1510", beak="#4a3c30", tip="#2e2117", talon="#2a231e", bar="#4a3020")
    B = [("root", (0, 0, 0), (0, 0, .15), None), ("body", (0, 0, -.2), (0, 0, .25), "root"), ("head", (0, 0, .25), (0, 0, .62), "body"),
         ("lid.L", (.13, -.31, .54), (.13, -.4, .54), "head"), ("lid.R", (-.13, -.31, .54), (-.13, -.4, .54), "head"),
         ("tail", (0, .2, -.35), (0, .45, -.55), "body"), ("leg.L", (.11, -.05, -.45), (.12, -.12, -.62), "body"), ("leg.R", (-.11, -.05, -.45), (-.12, -.12, -.62), "body")]
    DC = {1: Vector((.125, -.25, .44)), -1: Vector((-.125, -.25, .44))}     # face-disc dish centres
    mt = Meta()
    mt.ell((0, .04, -.15), (.31, .28, .35)).ell((0, .01, .1), (.29, .265, .27)).ell((0, -.005, .41), (.31, .27, .235))
    mt.ell((0, .05, -.42), (.2, .18, .12))                      # soft belly bottom (teardrop)
    for s in (1, -1):
        mt.ball((s * .2, -.02, .6), .07)                        # brow-corner masses under the tufts
        mt.ball(DC[s] + Vector((0, -.115, 0)), .125, neg=True)  # carve the dish
    def shingle(p):
        """overlapping feather rows: 0 just under a feather tip, rising to 1 at the next tip"""
        h, w = (.085, .1) if p.y < 0 else (.11, .14)
        u = math.atan2(p.x, -p.y) * .32
        return ((-p.z + .45 * h * math.cos(2 * math.pi * u / w + math.floor(-p.z / h) * math.pi) + .3 * h * nz(p, 9)) / h) % 1.0
    def disp(p, n):
        d = .004 * nz(p, 22) + .003 * nz(p, 47, 3)
        if p.z < .5: d += (.011 + .022 * sm(.2, .3, abs(p.x)) * sm(-.05, .1, p.y + .1)) * shingle(p) ** 1.5 * (1 - sm(.3, .5, p.z))   # ragged flanks
        return d
    v, f, nrm, bvh = make_core(sc, "owl", mt, .014, disp, target=1700)
    def disc_t(p):
        best = 9
        for s in (1, -1):
            q = p - DC[s]; best = min(best, math.hypot(q.x / .16, (q.z + .01) / .17))
        return best
    def ccore(p, n):
        dt = disc_t(p)
        if p.y < -.12 and dt < 1.0:                              # face disc: pale, radial streaks, darker rim
            ang = math.atan2(p.z - .44, abs(p.x) - .125)
            c = mix(P["disc"], P["disc_d"], sm(.45, 1.0, dt) * (.7 + .3 * math.sin(ang * 14)))
            return mix(c, P["rim"], sm(.88, 1.0, dt))
        front = sm(-.05, -.2, p.y) * (1 - sm(.18, .3, p.z))
        bars = sm(.35, .8, math.sin(p.z * 44 + 1.2 * nz(p, 9) - abs(p.x) * 7))
        breast = mix(mix(P["cream"], P["buff"], .5 + .5 * nz(p, 7)), P["bar"], .8 * bars)
        g = shingle(p) if p.z < .3 else .5
        back = mix(P["umber"], P["umber_d"], .5 + .5 * nz(p, 11, 2))
        back = mix(back, P["buff"], .55 * max(0, nz(p, 26, 5)) ** 2 * 3)       # pale speckles
        c = mix(back, breast, front)
        c = mix(c, P["umber_d"] if front < .5 else P["rim"], .55 * sm(.2, .0, g))           # shadow under each feather tip
        return mix(c, P["cream"], .25 * sm(.8, 1, g) * front)
    def wcore(p):
        h = sm(.2, .34, p.z); return {"head": h, "body": 1 - h}
    m = SM(); m.add(v, f, [ccore(p, n) for p, n in zip(v, nrm)], [wcore(p) for p in v], core=True)

    def barred(base, dark, tipc=None, k=32):
        def fn(t, p):
            c = mix(base, dark, max(0, math.sin(t * k + nz(p, 9))) ** 2 * .8)
            return mix(c, tipc, sm(.75, 1, t)) if tipc else c
        return fn
    for s, S in ((1, "L"), (-1, "R")):
        # eyes set into the dishes, lids, heavy stern brow
        ec = DC[s] + Vector((0, -.005, .01))
        vv, ff = ellipsoid(ec, (.072, .045, .072), 10, 7); m.add(vv, ff, P["eye"], "head", 1)
        vv, ff = ellipsoid(ec + Vector((0, -.037, 0)), (.034, .015, .038), 8, 5); m.add(vv, ff, P["pupil"], "head", 1)
        vv, ff = ellipsoid(ec + Vector((0, -.012, 0)), (.08, .045, .08), 10, 6); m.add(vv, ff, P["umber_d"], "lid." + S)
        rot = Matrix.Rotation(math.radians(-24 * s), 4, "Y")
        vv, ff = ellipsoid(Vector((s * .12, -.27, .53)), (.115, .05, .032), 10, 5, rot)
        m.add(vv, ff, [mix(P["umber_d"], P["buff"], sm(.0, .03, p.z - .53)) for p in vv], "head")
        for k in range(4):                                       # brow feathers sweeping up and out into the tufts
            b0 = Vector((s * (.05 + .045 * k), -.29 + .01 * k, .5 + .012 * k)); b1 = b0 + Vector((s * .07, .03, .06 + .01 * k))
            feather(m, b0, b1, .05, "head", barred(P["umber_d"], P["rim"]), (0, -1, .3), n=2, thick=.012)
        # ear tufts: three ragged layered feathers
        for k, (x, z, ln, ang) in enumerate(((.2, .6, .2, 22), (.15, .63, .15, 8), (.25, .55, .14, 42))):
            b0, _ = on(bvh, (s * x, -.02, z)); b1 = b0 + Vector((s * math.sin(math.radians(ang)), .05, math.cos(math.radians(ang)))) * ln
            feather(m, b0, b1, .075, "head", barred(P["umber"], P["umber_d"], P["tip"], 20), (0, 1, 0), bend=.08, n=3, thick=.018)
        # ruff: ragged rim of feathers round the heart-shaped disc
        for k in range(11):
            th = math.radians(-105 + k * 19)
            q = DC[s] + Vector((s * math.cos(th) * .165, .03, math.sin(th) * .175))
            b0, nn = on(bvh, q); out = (Vector((s * math.cos(th), 0, math.sin(th))) * .9 + nn * .25 + Y * .2).normalized()
            feather(m, b0 - nn * .015, b0 + out * (.075 + .015 * (k % 2)), .09, "head", lambda t, p: mix(P["disc_d"], P["rim"], .4 + .6 * t), nn, n=2, thick=.012)
        # breast and flank tufts lying down the body; the outer ones lift to break the silhouette
        for r, zr in enumerate(()):
            for j in (3, 4):
                a = math.radians(14 + j * 22 + (8 if r % 2 else 0)) * s
                q = Vector((math.sin(a) * .4, -math.cos(a) * .4 + .03, zr))
                b0, nn = on(bvh, q); down = tangent_dir(nn, (0, 0, -1))
                lift = sm(55, 95, abs(math.degrees(a))) * .45
                b1 = b0 + (down + nn * (.05 + lift)).normalized() * (.13 + .03 * lift)
                base = ccore(b0, nn); feather(m, b0 - nn * .012, b1, .13, "body", (lambda bc: lambda t, p: mix(bc, P["bar"], .45 * sm(.55, 1, t)))(base), nn, bend=.015, n=2, thick=.006, cols=3, cup=-.04)
        # wing: full arm (shoulder + thick leading edge), coverts, secondaries, fanned primaries; modelled spread
        W = "wing." + S; B.append((W + ".1", (s * .28, .03, .12), (s * .62, .06, .16), "body")); B.append((W + ".2", (s * .62, .06, .16), (s * 1.02, .1, .14), W + ".1"))
        vv, ff = ellipsoid(Vector((s * .32, .05, .14)), (.1, .09, .075), 10, 7); m.add(vv, ff, P["umber_d"], W + ".1")
        vv, ff = ellipsoid(Vector((s * .48, .07, .155)), (.17, .075, .042), 12, 7); m.add(vv, ff, [mix(P["umber"], P["buff"], .3 * max(0, nz(p, 30))) for p in vv], W + ".1")
        vv, ff = ellipsoid(Vector((s * .75, .1, .148)), (.15, .045, .03), 10, 6); m.add(vv, ff, P["umber_d"], W + ".2")
        for k in range(7):                                       # secondaries (trail back from the arm)
            x = .32 + .05 * k; b0 = Vector((s * x, .08, .135 - .003 * k)); b1 = Vector((s * (x + .04 + .012 * k), .52 + .012 * k, .1))
            feather(m, b0, b1, .13, W + ".1", barred(P["umber"], P["umber_d"], P["tip"], 26), (0, 0, 1), bend=-.05, n=3, thick=.014)
        for k in range(5):                                       # arm coverts on top
            x = .33 + .065 * k; b0 = Vector((s * x, .07, .17)); b1 = Vector((s * (x + .02), .23, .15))
            feather(m, b0, b1, .085, W + ".1", barred(P["buff"], P["umber"], None, 30), (0, 0, 1), bend=-.03, n=2, thick=.012)
        for k in range(8):                                       # primaries fan from the hand to the wingtip
            ang = math.radians(78 - k * 9.5); b0 = Vector((s * (.63 + .046 * k), .1 + .004 * k, .142 - .002 * k))
            L = .42 + .02 * k; b1 = b0 + Vector((s * math.cos(ang) * L, math.sin(ang) * L, -.03))
            feather(m, b0, b1, .12, W + ".2", barred(P["umber"], P["umber_d"], P["tip"], 30), (0, 0, 1), bend=-.06, n=3, cols=2, thick=.012)
        for k in range(3):                                       # hand coverts
            x = .64 + .09 * k; b0 = Vector((s * x, .1, .165)); b1 = Vector((s * (x + .05), .25, .15))
            feather(m, b0, b1, .08, W + ".2", barred(P["buff"], P["umber"], None, 30), (0, 0, 1), bend=-.03, n=2, thick=.012)
        # feathered legs and talons
        Lb = "leg." + S
        vv, ff = ellipsoid(Vector((s * .11, -.07, -.5)), (.085, .085, .09), 10, 7); m.add(vv, ff, [mix(P["cream"], P["buff"], .5 + .5 * nz(p, 30)) for p in vv], Lb)
        for k in (-1, 0, 1):
            a = Vector((s * .11 + k * .036, -.12, -.58))
            vv, ff = tube(curve(a, a + Vector((k * .012, -.055, -.02)), a + Vector((k * .016, -.075, -.075)), 4), [.016, .012, .008, .002], 5)
            m.add(vv, ff, P["talon"], Lb)
    vv, ff, _ = revolve([(.0005, 0), (.034, .0), (.026, .035), (.0005, .075)], 8, frame=Matrix.Translation((0, -.3, .39)) @ Matrix.Rotation(math.radians(115), 4, "X"))
    m.add(vv, ff, P["beak"], "head")
    for k in range(7):                                           # short fanned tail
        a = math.radians(-36 + k * 12); b0 = Vector((math.sin(a) * .05, .24, -.36)); b1 = b0 + Vector((math.sin(a) * .2, .2, -.15))
        feather(m, b0, b1, .1, "tail", barred(P["umber"], P["umber_d"], P["tip"], 28), (0, .6, .8), bend=.04, n=3, thick=.014)
    return B, m, dict(top=.72, bottom=-.66)

# =========================================================================================== CRAWLER
def crawler(sc):
    P = dict(body="#57623f", body_d="#3b452c", belly="#93896a", shell="#424b33", shell_d="#2f3624", moss="#6c7b42", moss_l="#8d9a57",
             lichen="#b8b48a", eye="#e2a64a", claw="#2a2720", mouth="#2a1f1c", cap="#a8865c", cap_d="#6e5640", gill="#5e4c3b")
    B = [("root", (0, 0, 0), (0, 0, .1), None), ("body", (0, .2, 0), (0, -.2, 0), "root"), ("head", (0, -.22, .02), (0, -.42, .02), "body"),
         ("jaw", (0, -.32, -.03), (0, -.46, -.05), "head"), ("tail.1", (0, .25, 0), (0, .5, -.02), "body"), ("tail.2", (0, .5, -.02), (0, .78, -.04), "tail.1")]
    TP = [Vector(p) for p in ((0, .2, 0), (0, .36, -.01), (.01, .5, -.02), (.05, .62, -.02), (.11, .7, 0), (.18, .72, .04), (.21, .67, .09), (.18, .62, .12))]
    TR = [.11, .085, .066, .05, .037, .027, .019, .013]
    mt = Meta()
    mt.ell((0, .02, 0), (.18, .27, .1)).ell((0, -.17, .0), (.145, .12, .085)).ball((0, -.25, .012), .075)
    mt.ell((0, -.33, .02), (.115, .11, .062)).ell((0, -.41, .012), (.082, .06, .045))
    for s in (1, -1):
        mt.ell((s * .1, .13, -.01), (.08, .085, .07)).ell((s * .1, -.13, -.01), (.075, .08, .065))   # hip and shoulder masses
        mt.ball((s * .07, -.37, .065), .03)                     # brow ridges over the eyes
    mt.chain(TP, TR, step=.4)
    def disp(p, n):
        return .004 * nz(p, 38) + .003 * abs(nz(p, 70, 4)) + (.005 * max(0, nz(p, 12, 2)) if n.z > .3 else 0)
    v, f, nrm, bvh = make_core(sc, "crawler", mt, .014, disp, target=950)
    def ccore(p, n):
        c = mix(P["body"], P["body_d"], sm(.2, .8, n.z) * .6 + .25 * nz(p, 14))
        c = mix(c, P["belly"], sm(-.2, -.6, n.z))
        if p.y > .24: c = mix(c, P["body_d"], .55 * sm(.55, .95, math.sin((p - TP[0]).length * 52)) * (1 - sm(-.3, -.6, n.z)))   # tail rings
        if p.y < -.3 and abs(p.z + .005) < .009 and n.y < -.1: c = mix(c, P["mouth"], .9)        # jaw line
        if n.z > .4: c = mix(c, P["moss"], .5 * max(0, nz(p, 16, 7)) ** .7)                      # moss creeping over the top
        return c
    def wcore(p):
        h = sm(-.2, -.28, p.y); t2 = sm(.5, .6, p.y) if p.y > .4 else 0.0; t1 = sm(.2, .32, p.y) * (1 - t2)
        b = max(0.0, 1 - h - t1 - t2); return {"head": h, "tail.1": t1, "tail.2": t2, "body": b}
    m = SM(); m.add(v, f, [ccore(p, n) for p, n in zip(v, nrm)], [wcore(p) for p in v], core=True); rnd = random.Random(7)
    # lower jaw (separate so it can open), eyes with heavy lids
    vv, ff = ellipsoid(Vector((0, -.375, -.03)), (.088, .092, .026), 10, 6); m.add(vv, ff, [P["mouth"] if p.z > -.02 else P["belly"] for p in vv], "jaw")
    for s in (1, -1):
        vv, ff = ellipsoid(Vector((s * .072, -.39, .055)), (.024, .024, .022), 7, 5); m.add(vv, ff, P["eye"], "head", 1)
        vv, ff = ellipsoid(Vector((s * .072, -.38, .072)), (.033, .032, .013), 7, 4, Matrix.Rotation(math.radians(14 * s), 4, "Y")); m.add(vv, ff, P["body_d"], "head")
    # back shell plates, overlapping, with moss grown into them
    for k, (y, r) in enumerate(((-.15, .15), (-.02, .175), (.11, .16), (.21, .12))):
        b0, nn = on(bvh, (0, y, .3)); c0 = b0 + nn * .005
        vv, ff = ellipsoid(c0, (r, .085, .03), 14, 7)
        cols = [mix(mix(P["shell"], P["shell_d"], sm(.0, .02, c0.z - p.z)), P["moss"], max(0, nz(p, 18, k)) * 1.4) for p in vv]
        m.add(vv, ff, cols, "body")
    for k in range(7):                                           # moss clumps
        x = rnd.uniform(-.13, .13); y = rnd.uniform(-.2, .24); b0, nn = on(bvh, (x, y, .3))
        vv, ff = ellipsoid(b0 + nn * .025, (.03 + .015 * rnd.random(), .03 + .015 * rnd.random(), .018), 7, 5)
        vv = [p + (p - b0).normalized() * .006 * nz(p, 90, k) for p in vv]
        m.add(vv, ff, [mix(P["moss_l"] if k % 4 else P["lichen"], P["moss"], .5 + .5 * nz(p, 60)) for p in vv], "body")
    for k, (x, y, z) in enumerate(((.17, -.03, .05), (-.16, .1, .05), (.06, .3, .06))):
        b0, nn = on(bvh, (x * 1.6, y, z)); out = Vector((nn.x, nn.y, 0)).normalized()
        rot = out.to_track_quat("Y", "Z").to_matrix().to_4x4()   # shelf mushroom: flat bracket jutting out
        for j, sc_ in enumerate((1.0, .65)):
            cc = b0 + out * .03 * sc_ + Vector((0, 0, .028 * j))
            vv, ff = ellipsoid(cc, (.065 * sc_, .05 * sc_, .015), 7, 4, rot)
            m.add(vv, ff, [mix(P["cap"], P["cap_d"], sm(.5, 1.0, (p - cc).length / (.06 * sc_))) if p.z >= cc.z - .002 else C(P["gill"]) for p in vv], "tail.1" if y > .25 else "body")
    # tail plates: overlapping armour plates following the curl, shrinking to the tip
    for k in range(9):
        t = (k + .3) / 9; i = min(len(TP) - 2, int(t * (len(TP) - 1))); u = t * (len(TP) - 1) - i
        c = TP[i].lerp(TP[i + 1], u); r = TR[i] + (TR[i + 1] - TR[i]) * u; d = (TP[i + 1] - TP[i]).normalized()
        up_ = (Z - d * Z.dot(d)).normalized() if k < 6 else (Z - d * Z.dot(d) + d.cross(Z) * -.6).normalized()
        b0, nn = on(bvh, c + up_ * (r + .05))
        rot = Matrix((d.cross(nn).normalized(), d, nn)).transposed().to_4x4()
        sz = 1.25 - .8 * t
        vv, ff = ellipsoid(b0 + nn * .004 + d * .015 * sz, (.055 * sz, .05 * sz, .016 * sz), 6, 3, rot)
        bn = "tail.1" if c.y < .5 else "tail.2"
        m.add(vv, ff, [mix(P["shell"], P["shell_d"], sm(.3, 1, ((p - b0).dot(d)) / (.05 * sz) + .5)) for p in vv], bn)
    # thick legs with knuckled feet
    for s, S in ((1, "L"), (-1, "R")):
        for fb, y0, ang in (("f", -.14, -30), ("b", .14, 35)):
            hip = Vector((s * .16, y0, -.02)); d = Vector((s * math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))
            knee = hip + d * .17 + Vector((0, 0, .06)); foot = knee + d * .07 + Vector((0, 0, -.15))
            n1, n2 = f"leg.{fb}.{S}.1", f"leg.{fb}.{S}.2"
            B += [(n1, tuple(hip), tuple(knee), "body"), (n2, tuple(knee), tuple(foot), n1)]
            vv, ff = tube([hip - d * .03, hip.lerp(knee, .5) + Vector((0, 0, .015)), knee], [.062, .056, .045], 7)
            m.add(vv, ff, [mix(P["body"], P["body_d"], sm(-.02, .04, p.z - hip.z)) for p in vv], n1)
            vv, ff = ellipsoid(knee, (.045, .045, .045), 6, 4); m.add(vv, ff, P["body_d"], n1)
            vv, ff = tube([knee, knee.lerp(foot, .5), foot + Vector((0, 0, .02))], [.042, .036, .034], 7); m.add(vv, ff, P["body"], n2)
            vv, ff = ellipsoid(foot + Vector((0, -.015, .005)), (.045, .05, .022), 6, 4); m.add(vv, ff, P["body_d"], n2)
            for k in (-1, 0, 1):
                c0 = foot + Vector((k * .022, -.035, -.005)); c1 = c0 + Vector((k * .02, -.04 + .012 * abs(k), -.012))
                vv, ff = tube([c0, c1], [.014, .004], 4); m.add(vv, ff, P["claw"], n2)
    return B, m, dict(top=.17, bottom=-.17)

# =========================================================================================== MOTH
def moth(sc):
    P = dict(body="#d4cbbb", fuzz="#ebe4d6", collar="#f2ecdf", wing="#e2d9c6", wing_d="#b5ab9b", cool="#9c9aa8", line="#8f8576",
             spot="#5d5566", spot_r="#3f3a46", iris="#c4a46a", ant="#a69a86", eye="#2f2a36", leg="#b9ae9c")
    B = [("root", (0, 0, 0), (0, 0, .1), None), ("body", (0, .05, 0), (0, -.1, 0), "root"), ("abdomen", (0, .05, 0), (0, .3, -.03), "body"),
         ("head", (0, -.1, .01), (0, -.18, .02), "body"), ("ant.L", (.02, -.16, .04), (.12, -.3, .14), "head"), ("ant.R", (-.02, -.16, .04), (-.12, -.3, .14), "head")]
    mt = Meta()
    mt.ell((0, -.02, .0), (.075, .095, .075)).ball((0, -.13, .012), .048)
    mt.chain([(0, .05, -.005), (0, .14, -.015), (0, .24, -.025), (0, .32, -.03)], [.062, .058, .04, .016], step=.35)
    for k in range(10):                                          # fur collar
        a = 2 * math.pi * k / 10; mt.ball((math.cos(a) * .062, -.085, .01 + math.sin(a) * .055), .034)
    def disp(p, n):
        fur = .011 * abs(nz(p, 34)) + .004 * nz(p, 70, 2)
        return fur * (1.0 if p.y < .06 else .35)
    v, f, nrm, bvh = make_core(sc, "moth", mt, .009, disp, target=900)
    def ccore(p, n):
        if abs(p.y + .085) < .03: return mix(P["collar"], P["fuzz"], .5 + .5 * nz(p, 40))
        if p.y > .05: return mix(P["body"], P["line"], .6 * max(0, math.sin(p.y * 75)) ** 4)
        return mix(P["fuzz"], P["body"], .5 + .5 * nz(p, 30))
    def wcore(p):
        h = sm(-.09, -.12, p.y); a = sm(.03, .08, p.y); return {"head": h, "abdomen": a, "body": max(0.0, 1 - h - a)}
    m = SM(); m.add(v, f, [ccore(p, n) for p, n in zip(v, nrm)], [wcore(p) for p in v], core=True)
    for s, S in ((1, "L"), (-1, "R")):
        vv, ff = ellipsoid(Vector((s * .036, -.158, .02)), (.022, .02, .022), 8, 6); m.add(vv, ff, P["eye"], "head", 1)
        # feathered (bipectinate) antenna: shaft plus combs of short barbs
        a0, a1 = Vector((s * .02, -.16, .04)), Vector((s * .13, -.31, .15)); sh = curve(a0, a0.lerp(a1, .5) + Vector((0, -.01, .03)), a1, 6)
        vv, ff = tube(sh, [.006 - .005 * i / (len(sh) - 1) for i in range(len(sh))], 4); m.add(vv, ff, P["ant"], "ant." + S)
        for k in range(1, len(sh) - 1):
            p0 = sh[k]; d = (sh[k + 1] - sh[k - 1]).normalized(); side = d.cross(Z).normalized()
            for sg in (1, -1):
                ln = .035 * (1 - k / 7)
                feather(m, p0, p0 + (side * sg * .9 + d * .4).normalized() * ln, .016, "ant." + S, lambda t, p: C(P["ant"]), Z, bend=0, n=1, thick=.003)
        # broad ragged wings: grid sheets with torn edges and eye-spots
        for nm, root, tipd, chord, spot_u in (("fw", Vector((s * .05, -.04, .02)), Vector((s * .46, -.12, .03)), .25, .62),
                                             ("hw", Vector((s * .05, .05, .0)), Vector((s * .34, .24, -.01)), .27, .55)):
            bn = f"{nm}.{S}"; B.append((bn, tuple(root), tuple(tipd), "body"))
            d = (tipd - root); span = d.length; dn = d.normalized()
            cd = Vector((-dn.y, dn.x, 0)) * s                      # chord direction (towards the back / outward edge)
            if cd.y < 0: cd = -cd
            if nm == "hw": cd = (cd + dn * .2).normalized()
            NU, NV = 14, 8; vv = []; uv = []
            for i in range(NU + 1):
                u = i / NU
                if nm == "fw": ch = chord * ((.35 + .9 * u) if u < .72 else 1.0 * math.sqrt(max(0.0, 1 - ((u - .72) / .28) ** 2))) + .008
                else: ch = chord * math.sin(math.pi * min(1, u * .92 + .06)) ** .7
                lead = -.025 * math.sin(math.pi * u) + (.05 * sm(.75, 1, u) if nm == "fw" else 0)
                for j in range(NV + 1):
                    w = j / NV; tear = 0.0
                    if j == NV:                                  # ragged trailing edge, two torn notches
                        tear = .018 * nz((u * 9, s, 1 if nm == "fw" else 2), 1.0) - .05 * math.exp(-((u - (.58 if nm == "fw" else .7)) / .045) ** 2) - .03 * math.exp(-((u - .3) / .03) ** 2)
                    q = root + dn * span * u + cd * (lead + (ch + tear) * w) + Z * (.02 * math.sin(math.pi * w) * (1 - u) - .015 * u * u)
                    vv.append(q); uv.append((u, w))
            ff = [(i * (NV + 1) + j, (i + 1) * (NV + 1) + j, (i + 1) * (NV + 1) + j + 1, i * (NV + 1) + j + 1) for i in range(NU) for j in range(NV)]
            if s < 0: ff = [tuple(reversed(x)) for x in ff]
            cols = []
            for (u, w), q in zip(uv, vv):
                du = (u - spot_u) * span; dw = (w - .5) * chord * (1.0 if nm == "fw" else 1.1)
                r = math.hypot(du, dw) / (.07 if nm == "fw" else .075)
                c = mix(P["wing"], P["wing_d"], .35 * (1 - w) * (1 - u) + .25 * sm(.8, 1, w) + .2 * nz(q, 25, 3))
                c = mix(c, P["cool"], .55 * sm(.25, 0, u))           # cool shadow at the root
                c = mix(c, P["wing_d"], .7 * sm(.82, .95, w if nm == "hw" else max(w, u)))   # darker margin band
                c = mix(c, P["line"], .8 * sm(.03, 0, abs(w - .86 + .05 * math.sin(u * 14))))   # submarginal wavy line
                du0 = (u - spot_u) * span; dw0 = (w - .5) * chord; r0 = math.hypot(du0, dw0) / .07
                if r0 > 1.4: c = mix(c, P["line"], .45 * max(0, math.sin(u * 22 + w * 6 + 2 * nz(q, 12))) ** 8)   # wavy cross lines
                if r < 1.6: c = mix(c, P["wing_d"], .35 * sm(1.6, 1.1, r))      # soft halo round the eye-spot decal
                cols.append(c)
            m.add(vv, ff, cols, bn, 2)
            # eye-spot decal on both faces: dark ring, golden iris, dark pupil, small pale glint
            u0 = spot_u; ch0 = (chord * ((.35 + .9 * u0) if u0 < .72 else math.sqrt(max(0.0, 1 - ((u0 - .72) / .28) ** 2))) + .008) if nm == "fw" else chord * math.sin(math.pi * min(1, u0 * .92 + .06)) ** .7
            lead0 = -.025 * math.sin(math.pi * u0) + (.05 * sm(.75, 1, u0) if nm == "fw" else 0)
            sc0 = root + dn * span * u0 + cd * (lead0 + ch0 * .5) + Z * (.02 * (1 - u0) - .015 * u0 * u0)
            nrm_ = dn.cross(cd).normalized()
            if nrm_.z < 0: nrm_ = -nrm_
            R0 = .07 if nm == "fw" else .075; NT = 16; RR = (0.0, .24, .58, .82, 1.0)
            for side in (1, -1):
                dv, df, dc = [], [], []
                for j, fr in enumerate(RR):
                    for i in range(NT if j else 1):
                        th = 2 * math.pi * i / NT; e = 1 + .06 * math.sin(3 * th + s)
                        dv.append(sc0 + (dn * math.cos(th) + cd * math.sin(th) * .85) * R0 * fr * e + nrm_ * .004 * side)
                        g = math.hypot(math.cos(th) * fr + .35, math.sin(th) * fr * .85 - .3)
                        c = C(P["spot_r"]) if fr <= .2 else (mix(P["spot_r"], P["iris"], sm(.2, .32, fr)) if fr <= .55 else mix(P["iris"], P["spot_r"], sm(.6, .9, fr)))
                        if fr <= .32 and g < .25: c = mix(c, P["collar"], .8)
                        dc.append(c)
                for i in range(NT): df.append((0, 1 + i, 1 + (i + 1) % NT) if side > 0 else (0, 1 + (i + 1) % NT, 1 + i))
                for j in range(1, len(RR) - 1):
                    a0 = 1 + (j - 1) * NT; a1 = a0 + NT
                    for i in range(NT):
                        qd = (a0 + i, a1 + i, a1 + (i + 1) % NT, a0 + (i + 1) % NT); df.append(qd if side > 0 else tuple(reversed(qd)))
                dc[-NT:] = [mix(cc, P["wing_d"], .5) for cc in dc[-NT:]]
                m.add(dv, df, dc, bn, 2)
        for k, (y, ang) in enumerate(((-.05, -40), (.0, 0), (.05, 35))):    # small folded legs underneath
            a = Vector((s * .03, y, -.05)); dd = Vector((s * math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))
            vv, ff = tube([a, a + dd * .06 + Vector((0, 0, -.02)), a + dd * .09 + Vector((0, 0, -.06))], [.008, .006, .003], 4); m.add(vv, ff, P["leg"], "body")
    return B, m, dict(top=.15, bottom=-.08)

# =========================================================================================== SPIDER
def spider(sc):
    P = dict(body="#53425a", body_d="#3a2e40", under="#a8707e", leg="#433645", leg_l="#615063", eye="#e6a24e", fang="#241c22",
             fang_b="#6d4a58", band="#7b5f73", rose="#b77886", rose_d="#7d4a5a", tuft="#8a7486")
    B = [("root", (0, 0, 0), (0, 0, .1), None), ("body", (0, -.02, 0), (0, -.16, 0), "root"), ("abdomen", (0, .02, .01), (0, .3, .05), "root"),
         ("fang.L", (.03, -.18, -.02), (.035, -.24, -.07), "body"), ("fang.R", (-.03, -.18, -.02), (-.035, -.24, -.07), "body")]
    mt = Meta()
    mt.ell((0, .155, .04), (.15, .19, .14)).ell((0, .3, .05), (.08, .06, .07))
    mt.ell((0, -.085, .005), (.1, .11, .07)).ell((0, -.16, .02), (.07, .05, .05)).ball((0, .0, .01), .035)
    def disp(p, n): return .003 * nz(p, 50) + .0025 * abs(nz(p, 110, 2))
    v, f, nrm, bvh = make_core(sc, "spider", mt, .009, disp, target=1000)
    def ccore(p, n):
        c = mix(P["body"], P["body_d"], .35 + .3 * nz(p, 18))
        c = mix(c, P["under"], sm(-.1, -.55, n.z))
        if p.y > .0 and n.z > .3:                                 # chevrons behind the rose decal
            if p.y > .22 and abs(abs(p.x) * 1.4 - (p.y - .22)) < .012: c = mix(c, P["band"], .9)
        return c
    def wcore(p): a = sm(-.01, .04, p.y); return {"abdomen": a, "body": 1 - a}
    m = SM(); m.add(v, f, [ccore(p, n) for p, n in zip(v, nrm)], [wcore(p) for p in v], core=True)
    # rose marking: a thin decal conforming to the abdomen (crisp petals that vertex paint on the core can't hold)
    RC = Vector((0, .135, 0)); NT, RINGS = 40, (0.0, .22, .45, .7, .88, 1.0, 1.16)
    def petal(th): return .066 * (1 + .26 * math.cos(5 * th + .5 * math.sin(3 * th)))
    rv, rf, rc = [], [], []
    for j, fr in enumerate(RINGS):
        for i in range(NT if j else 1):
            th = 2 * math.pi * i / NT; q = RC + Vector((math.cos(th), math.sin(th), 0)) * petal(th) * fr
            hit = bvh.ray_cast(q + Z * .5, -Z)
            loc, nn = (hit[0], hit[1]) if hit[0] is not None else on(bvh, q)
            rv.append(loc + nn * .0035)
            vein = sm(.18, .0, (math.cos(5 * th + .5 * math.sin(3 * th)) + 1) / 2) * (1 - sm(.9, 1.0, fr))
            col = mix(P["rose_d"], P["rose"], sm(.0, .3, fr))
            col = mix(col, P["rose_d"], .7 * vein + .5 * sm(.55, .7, fr) * sm(.88, .75, fr))
            if fr > 1.0: col = C(P["body_d"])
            rc.append(col)
    for i in range(NT): rf.append((0, 1 + i, 1 + (i + 1) % NT))
    for j in range(1, len(RINGS) - 1):
        a0 = 1 + (j - 1) * NT; a1 = a0 + NT
        for i in range(NT): rf.append((a0 + i, a1 + i, a1 + (i + 1) % NT, a0 + (i + 1) % NT))
    m.add(rv, rf, rc, "abdomen", 2)          # double-sided material so the open patch never culls
    for s, S in ((1, "L"), (-1, "R")):
        for (x, y, z, r) in ((.03, -.19, .035, .017), (.056, -.175, .05, .012), (.012, -.198, .05, .01)):
            vv, ff = ellipsoid(Vector((s * x, y, z)), (r, r, r), 7, 5); m.add(vv, ff, P["eye"], "body", 1)
        # chelicera + curved fang
        vv, ff = ellipsoid(Vector((s * .03, -.19, -.015)), (.026, .03, .035), 9, 6); m.add(vv, ff, P["body_d"], "fang." + S)
        vv, ff = tube(curve((s * .032, -.205, -.035), (s * .05, -.24, -.05), (s * .03, -.255, -.09), 6), [.017, .015, .012, .009, .006, .003, .001], 6)
        m.add(vv, ff, [mix(P["fang_b"], P["fang"], sm(-.04, -.07, p.z)) for p in vv], "fang." + S)
    LEG = [(-50, .43), (-15, .45), (20, .42), (55, .44)]; TH = [1.4, 1.15, 1.0, 1.05]
    for s, S in ((1, "L"), (-1, "R")):
        for i, (ang, reach) in enumerate(LEG):
            a = math.radians(ang); d = Vector((s * math.cos(a), math.sin(a), 0)); o = Vector((0, -.08, 0)); th = TH[i]
            hip = o + d * .07 + Vector((0, 0, .01)); knee = o + d * (reach * .45) + Vector((0, 0, .17))
            ank = o + d * (reach * .82) + Vector((0, 0, .05)); toe = o + d * reach + Vector((0, 0, -.11))
            n1, n2, n3 = f"leg{i}.{S}.1", f"leg{i}.{S}.2", f"leg{i}.{S}.3"
            B += [(n1, tuple(hip), tuple(knee), "body"), (n2, tuple(knee), tuple(ank), n1), (n3, tuple(ank), tuple(toe), n2)]
            for (p0, p1, r0, r1, bn, c) in ((hip, knee, .02, .015, n1, P["leg"]), (knee, ank, .015, .011, n2, P["leg_l"]), (ank, toe, .011, .003, n3, P["leg"])):
                mid = p0.lerp(p1, .5) + Vector((0, 0, .015))
                vv, ff = tube([p0, mid, p1], [r0 * th, (r0 + r1) / 2 * 1.1 * th, r1 * th], 6)
                m.add(vv, ff, [mix(c, P["body_d"], .3 * max(0, math.sin((p - p0).length * 90))) for p in vv], bn)
            vv, ff = ellipsoid(knee, (.017 * th, .017 * th, .017 * th), 6, 4); m.add(vv, ff, P["band"], n1)   # knee knuckle
            for (jp, bn, nxt) in ((knee, n1, ank), (ank, n2, toe)):   # soft fur tufts just below each joint, swept along the leg
                along = (nxt - jp).normalized()
                for k in range(3):
                    sd = along.cross(Z).normalized() * (k - 1) * .8 + Z * .5
                    b0 = jp + along * .012
                    vv, ff = tube([b0, b0 + (along * .8 + sd * .5).normalized() * .026 * th], [.005 * th, .0005], 3); m.add(vv, ff, P["tuft"], bn)
    return B, m, dict(top=.2, bottom=-.12)

CREATURES = {"spider": spider, "owl": owl, "crawler": crawler, "moth": moth}

# =========================================================================================== build + paint
def paint(me, m, info):
    """moka2-style paint pass on the final mesh: warm light from above, cool dark undersides, cavity, brush noise"""
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); bm.normal_update()
    top, bot = info["top"], info["bottom"]; out = []
    warm, cool = (1.07, 1.0, .9), (.86, .9, 1.1)
    for v in bm.verts:
        c = m.c[v.index]; n = v.normal; p = v.co
        conv = 0.0
        if v.link_edges and m.core[v.index]:
            conv = sum(n.dot((p - e.other_vert(v).co).normalized()) for e in v.link_edges) / len(v.link_edges)
        lam = .5 + .5 * (abs(n.z) * .8 + .2 if m.vm[v.index] == 2 else n.z); h = min(1, max(0, (p.z - bot) / (top - bot)))
        if m.vm[v.index] == 1:                                    # eyes keep their glow
            k = 1.55 + .25 * lam; out.append((c[0] * k, c[1] * k, c[2] * k, 1)); continue
        k = 1.75 * (.6 + .22 * lam + .22 * h) + .6 * max(-.25, min(.25, conv)) + .1 * noise.noise(p * 31)
        t = sm(.2, .9, lam); tint = [cool[i] + (warm[i] - cool[i]) * t for i in range(3)]
        out.append((c[0] * k * tint[0], c[1] * k * tint[1], c[2] * k * tint[2], 1))
    bm.free()
    ca = me.color_attributes.get("Col") or me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(out): ca.data[i].color = c

def build_creature(sc, col, name, mats):
    Bs, m, info = CREATURES[name](sc)
    for dn in (name, name + "_rig"):
        if bpy.data.meshes.get(dn): bpy.data.meshes.remove(bpy.data.meshes[dn])
        if bpy.data.armatures.get(dn): bpy.data.armatures.remove(bpy.data.armatures[dn])
    arm = bpy.data.armatures.new(name + "_rig"); rig = bpy.data.objects.new(name + "_rig", arm); col.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    for o in sc.objects: o.select_set(False)
    rig.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
    eb = {}
    for (bn, h, t, par) in Bs:
        b = arm.edit_bones.new(f"{name}_{bn}"); b.head = h; b.tail = t
        if (b.tail - b.head).length < 1e-4: b.tail = b.head + Vector((0, 0, .05))
        b.roll = 0; eb[bn] = b
        if par: b.parent = eb[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in m.v], [], m.f); me.validate()
    used = sorted(set(m.m)); remap = {u: i for i, u in enumerate(used)}
    for u in used: me.materials.append(mats[u])
    for p, mi in zip(me.polygons, m.m): p.material_index = remap[mi]
    bm = bmesh.new(); bm.from_mesh(me)
    wing_faces = [f for f, mi in zip(bm.faces, m.m) if mi != 2]
    bmesh.ops.recalc_face_normals(bm, faces=wing_faces); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    paint(me, m, info)
    ob = bpy.data.objects.new(name, me); col.objects.link(ob); ob.parent = rig
    groups = {}
    def grp(bn):
        g = groups.get(bn)
        if g is None: g = ob.vertex_groups.new(name=f"{name}_{bn}"); groups[bn] = g
        return g
    for i, bw in enumerate(m.b):
        if isinstance(bw, str): grp(bw).add([i], 1.0, "REPLACE")
        else:
            for bn, w in bw.items():
                if w > 1e-3: grp(bn).add([i], w, "REPLACE")
    md = ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
    return rig, ob, sum(len(p.vertices) - 2 for p in me.polygons)

def build(sc, only=None):
    col = bpy.data.collections.get("Foes")
    if col is None: col = bpy.data.collections.new("Foes"); sc.collection.children.link(col)
    mats = materials(); out = {}
    for n in CREATURES:
        if only and n not in only: continue
        for o in list(col.objects):
            if o.name in (n, n + "_rig"): bpy.data.objects.remove(o, do_unlink=True)
        rig, ob, tris = build_creature(sc, col, n, mats); out[n] = tris
    return col, out
