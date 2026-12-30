# Echo Caves creatures for the older modes: spider, owl, crawler, moth. Built in Blender from sculpted primitives
# (ellipsoids, tapered tubes, feather blades), rigidly skinned to small armatures, vertex-coloured in the moka2
# hand-painted style (muted, shaded top-light, mottled), with clips baked per creature.
# Blender space: Z up, facing -Y (glTF +Z), origin at the body centre.
import bpy, math, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from bpy_extras import anim_utils
import bat_extras as BX
from bat_extras import ellipsoid, tube, revolve, torus, curve, srgb
from bat_anim import ss, ease, back_out, lerp, wave, Rig

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

class SMesh:
    def __init__(s): s.v = []; s.f = []; s.c = []; s.m = []; s.b = []
    def add(s, verts, faces, col, bone, mat=0):
        o = len(s.v); s.v += [Vector(v) for v in verts]
        cols = col if isinstance(col, list) else [col] * len(verts)
        s.c += [srgb(x) if isinstance(x, str) else x for x in cols]
        s.f += [tuple(i + o for i in f) for f in faces]; s.m += [mat] * len(faces)
        bl = bone if isinstance(bone, list) else [bone] * len(verts); s.b += bl
        return s

def blade(p0, p1, w, bend=0.0, n=5, up=Vector((0, 0, 1)), thick=.012, cols=2, cup=0.0):
    """a flat feather/leaf blade from p0 to p1, width w (max at 40%), bend along its normal, `cols` vertices across,
       optional cup across the width; closed thin solid (top sheet, bottom sheet, rim)"""
    p0, p1 = Vector(p0), Vector(p1); d = (p1 - p0); L = d.length; d.normalize()
    side = d.cross(up).normalized(); nrm = side.cross(d).normalized()
    v = []; f = []; C = cols
    for i in range(n + 1):
        t = i / n; ww = w * math.sin(math.pi * min(1, t * .9 + .05)) ** .8 * (1 - .35 * t)
        c = p0 + d * L * t + nrm * bend * L * t * t
        for k in range(C):
            u = -1 + 2 * k / (C - 1); q = c + side * ww * .5 * u + nrm * cup * ww * (1 - u * u)
            v.append(q + nrm * thick * .5); v.append(q - nrm * thick * .5)
    R = 2 * C
    for i in range(n):
        a = i * R; b = a + R
        for k in range(C - 1):
            t0, t1 = a + 2 * k, a + 2 * k + 2
            f += [(t0, b + 2 * k, b + 2 * k + 2, t1), (t1 + 1, b + 2 * k + 3, b + 2 * k + 1, t0 + 1)]
        f += [(a + 1, b + 1, b, a), (a + R - 2, b + R - 2, b + R - 1, a + R - 1)]
    for k in range(C - 1):
        f += [(2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1), (n * R + 2 * k + 1, n * R + 2 * k + 3, n * R + 2 * k + 2, n * R + 2 * k)]
    return v, f

# ---------------------------------------------------------------------------------------------- creatures
def spider():
    P = dict(body="#4e3f55", body_d="#3a2e40", under="#a8707e", leg="#40343f", leg_l="#5e4c5c", eye="#e6a24e", fang="#2a2128", band="#7b5f73")
    B = [("root", (0, 0, 0), (0, 0, .1), None), ("body", (0, -.02, 0), (0, -.16, 0), "root"), ("abdomen", (0, .02, .01), (0, .3, .05), "root"),
         ("fang.L", (.03, -.18, -.02), (.035, -.24, -.07), "body"), ("fang.R", (-.03, -.18, -.02), (-.035, -.24, -.07), "body")]
    m = SMesh()
    v, f = ellipsoid(Vector((0, .15, .035)), (.15, .19, .14), 16, 11)
    m.add(v, f, [P["under"] if p.z < -.01 else (P["band"] if abs(p.y - .2) < .025 and p.z > .08 else P["body"]) for p in v], "abdomen")
    v, f = ellipsoid(Vector((0, -.08, 0)), (.1, .11, .075), 14, 9); m.add(v, f, [P["under"] if p.z < -.03 else P["body_d"] for p in v], "body")
    for s in (1, -1):
        for (x, y, z, r) in ((.03, -.185, .03, .016), (.055, -.17, .045, .011), (.012, -.19, .045, .009)):
            v, f = ellipsoid(Vector((s * x, y, z)), (r, r, r), 8, 6); m.add(v, f, P["eye"], "body", 1)
        v, f = tube(curve((s * .03, -.18, -.02), (s * .045, -.22, -.04), (s * .035, -.24, -.075), 5), [.016, .014, .011, .007, .002], 6)
        m.add(v, f, P["fang"], "fang." + ("L" if s > 0 else "R"))
    # eight legs: hip on the cephalothorax rim, knee high, foot down on a wide ellipse (span ~0.9 m)
    LEG = [(-50, .43), (-15, .45), (20, .42), (55, .44)]
    for s, S in ((1, "L"), (-1, "R")):
        for i, (ang, reach) in enumerate(LEG):
            a = math.radians(ang); d = Vector((s * math.cos(a), math.sin(a) * 1.0, 0))
            hip = Vector((0, -.08, .0)) + d * .07 + Vector((0, 0, .01))
            knee = Vector((0, -.08, 0)) + d * (reach * .45) + Vector((0, 0, .17))
            ank = Vector((0, -.08, 0)) + d * (reach * .82) + Vector((0, 0, .05))
            toe = Vector((0, -.08, 0)) + d * reach + Vector((0, 0, -.11))
            n1, n2, n3 = f"leg{i}.{S}.1", f"leg{i}.{S}.2", f"leg{i}.{S}.3"
            B += [(n1, tuple(hip), tuple(knee), "body"), (n2, tuple(knee), tuple(ank), n1), (n3, tuple(ank), tuple(toe), n2)]
            for (p0, p1, r0, r1, bn, c) in ((hip, knee, .018, .014, n1, P["leg"]), (knee, ank, .014, .01, n2, P["leg_l"]), (ank, toe, .01, .003, n3, P["leg"])):
                mid = p0.lerp(p1, .5) + Vector((0, 0, .015))
                v, f = tube([p0, mid, p1], [r0, (r0 + r1) / 2 * 1.08, r1], 6); m.add(v, f, c, bn)
            v, f = ellipsoid(knee, (.019, .019, .019), 8, 6); m.add(v, f, P["band"], n1)
    return B, m, dict(top=.18, bottom=-.12)

def owl():
    P = dict(body="#6b4a33", body_d="#4f3524", belly="#8c6a4c", disc="#d8c6a8", disc_d="#b9a382", eye="#e0a03c", pupil="#1d1712",
             beak="#3d3229", wing="#5e412c", wing_d="#45301f", tip="#2f2219", talon="#2b241f", tuft="#7a573c")
    B = [("root", (0, 0, 0), (0, 0, .15), None), ("body", (0, 0, -.2), (0, 0, .25), "root"), ("head", (0, 0, .25), (0, 0, .62), "body"),
         ("lid.L", (.13, -.31, .54), (.13, -.4, .54), "head"), ("lid.R", (-.13, -.31, .54), (-.13, -.4, .54), "head"),
         ("tail", (0, .2, -.35), (0, .45, -.55), "body"), ("leg.L", (.11, -.05, -.45), (.12, -.12, -.62), "body"), ("leg.R", (-.11, -.05, -.45), (-.12, -.12, -.62), "body")]
    m = SMesh()
    v, f = ellipsoid(Vector((0, .02, -.1)), (.34, .3, .42), 14, 10)
    m.add(v, f, [(P["body_d"] if (math.sin(p.x * 60) * math.sin(p.z * 48) > .55 and p.y < -.05) else P["belly"]) if p.y < -.12 and p.z < .1 else P["body"] for p in v], "body")
    v, f = ellipsoid(Vector((0, -.02, .43)), (.33, .29, .26), 14, 9); m.add(v, f, P["body"], "head")
    # heart-shaped pale face disc, two shallow dishes
    for s in (1, -1):
        v, f = ellipsoid(Vector((s * .12, -.22, .44)), (.15, .07, .16), 14, 9, Matrix.Rotation(math.radians(-12 * s), 4, "Y"))
        m.add(v, f, [P["disc"] if p.y < -.25 else P["disc_d"] for p in v], "head")
        v, f = ellipsoid(Vector((s * .13, -.28, .45)), (.085, .05, .085), 12, 8); m.add(v, f, P["eye"], "head", 1)
        v, f = ellipsoid(Vector((s * .13, -.318, .45)), (.04, .02, .045), 10, 6); m.add(v, f, P["pupil"], "head", 1)
        # eyelid: a feathered cap over the eye, scaled up from the brow to blink or sleep (clips keep it ~0 when open)
        v, f = ellipsoid(Vector((s * .13, -.305, .455)), (.092, .045, .092), 12, 8)
        m.add(v, f, P["body_d"], "lid." + ("L" if s > 0 else "R"))
        # ragged ear tufts and cheek feathers
        for k, (x, z, ln, ang) in enumerate(((.22, .62, .16, 28), (.16, .66, .12, 14), (.3, .5, .11, 60))):
            base = Vector((s * x, -.02, z)); tip = base + Vector((s * math.sin(math.radians(ang)), .04, math.cos(math.radians(ang)))) * ln
            v, f = blade(base, tip, .07, .1, 3, up=Vector((0, 1, 0)), thick=.02); m.add(v, f, P["tuft"], "head")
        # ragged feather tips along the lower flanks, lying on the body
        for k in range(3):
            a = math.radians(30 + 28 * k); base = Vector((s * .3 * math.cos(a), -.27 * math.sin(a) + .05, -.18 - .05 * k))
            v, f = blade(base, base + Vector((s * .02, -.02, -.13)), .08, -.04, 2, up=Vector((s * math.cos(a), -math.sin(a), 0)), thick=.02); m.add(v, f, P["body_d"], "body")
        # wing: arm coverts + 6 primaries, modelled spread (rest) so flight poses only rotate
        W = "wing." + ("L" if s > 0 else "R")
        B.append((W + ".1", (s * .28, .03, .12), (s * .62, .06, .16), "body")); B.append((W + ".2", (s * .62, .06, .16), (s * 1.02, .1, .14), W + ".1"))
        for k in range(4):
            x0 = .3 + k * .08; v, f = blade(Vector((s * x0, .0, .14)), Vector((s * (x0 + .02), .3 + .02 * k, .1)), .11, -.05, 3, up=Vector((0, 0, 1)), thick=.03)
            m.add(v, f, P["wing"], W + ".1")
        v, f = ellipsoid(Vector((s * .45, .05, .15)), (.2, .09, .04), 12, 7); m.add(v, f, P["wing_d"], W + ".1")
        for k in range(6):
            ang = math.radians(-10 + k * 15); root = Vector((s * (.6 + .04 * k), .06 + .01 * k, .15))
            tipv = root + Vector((s * math.cos(ang) * .42, math.sin(ang) * .45 + .05, -.02))
            v, f = blade(root, tipv, .1, -.06, 3, up=Vector((0, 0, 1)), thick=.02, cols=2)
            m.add(v, f, [P["tip"] if (p - root).length > .3 else P["wing_d"] for p in v], W + ".2")
        # legs and talons
        L = "leg." + ("L" if s > 0 else "R")
        v, f = ellipsoid(Vector((s * .11, -.06, -.5)), (.07, .07, .08), 10, 7); m.add(v, f, P["belly"], L)
        for k in (-1, 0, 1):
            a = Vector((s * .11 + k * .035, -.1, -.58)); v, f = tube(curve(a, a + Vector((k * .01, -.05, -.02)), a + Vector((k * .015, -.07, -.07)), 4), [.014, .011, .007, .002], 5)
            m.add(v, f, P["talon"], L)
    v, f, _ = revolve([(.0005, 0), (.035, .0), (.028, .03), (.0005, .07)], 8, frame=Matrix.Translation((0, -.3, .39)) @ Matrix.Rotation(math.radians(110), 4, "X"))
    m.add(v, f, P["beak"], "head")
    for k in range(4):
        x = (k - 1.5) * .07; v, f = blade(Vector((x, .25, -.38)), Vector((x * 1.4, .52, -.58)), .1, .05, 3, up=Vector((0, 1, 0)), thick=.025)
        m.add(v, f, P["wing_d"], "tail")
    return B, m, dict(top=.7, bottom=-.66)

def crawler():
    P = dict(body="#4f5a3c", body_d="#394229", belly="#8c8463", shell="#3f4a31", moss="#6f7d46", moss_l="#8e9a5a", eye="#e2a64a", leg="#3a3a2c", claw="#2a2720", lichen="#b7b48a")
    B = [("root", (0, 0, 0), (0, 0, .1), None), ("body", (0, .2, 0), (0, -.2, 0), "root"), ("head", (0, -.22, .02), (0, -.42, .02), "body"),
         ("jaw", (0, -.32, -.03), (0, -.46, -.05), "head"), ("tail.1", (0, .25, 0), (0, .5, -.02), "body"), ("tail.2", (0, .5, -.02), (0, .78, -.04), "tail.1")]
    m = SMesh(); rnd = random.Random(5)
    v, f = ellipsoid(Vector((0, 0, 0)), (.2, .3, .11), 16, 10); m.add(v, f, [P["belly"] if p.z < -.04 else P["body"] for p in v], "body")
    for k, (y, r) in enumerate(((-.12, .19), (.04, .21), (.18, .18))):
        v, f = ellipsoid(Vector((0, y, .06)), (r, .13, .07), 14, 8); m.add(v, f, [P["shell"] if p.z < .1 else P["body_d"] for p in v], "body")
    for k in range(9):
        x = rnd.uniform(-.13, .13); y = rnd.uniform(-.18, .22)
        v, f = ellipsoid(Vector((x, y, .12 + .02 * rnd.random())), (.04, .04, .025), 8, 5); m.add(v, f, P["moss_l"] if k % 3 else P["lichen"], "body")
    v, f = ellipsoid(Vector((0, -.32, .02)), (.12, .13, .075), 14, 9); m.add(v, f, [P["belly"] if p.z < -.02 else P["body"] for p in v], "head")
    v, f = ellipsoid(Vector((0, -.38, -.035)), (.09, .09, .03), 12, 7); m.add(v, f, P["belly"], "jaw")
    for s in (1, -1):
        v, f = ellipsoid(Vector((s * .07, -.39, .06)), (.024, .024, .022), 8, 6); m.add(v, f, P["eye"], "head", 1)
        v, f = ellipsoid(Vector((s * .07, -.37, .085)), (.03, .03, .014), 8, 5); m.add(v, f, P["body_d"], "head")
    pts = [Vector((0, .25 + .55 * t, -.01 - .03 * t)) for t in [i / 7 for i in range(8)]]
    rr = [.1 * (1 - t) ** .9 + .01 for t in [i / 7 for i in range(8)]]
    v, f = tube(pts, rr, 8); bones = ["tail.1" if p.y < .5 else "tail.2" for p in v]; m.add(v, f, [P["body_d"] if p.z > 0 else P["body"] for p in v], bones)
    for s, S in ((1, "L"), (-1, "R")):
        for fb, y0, ang in (("f", -.14, -30), ("b", .14, 35)):
            hip = Vector((s * .16, y0, -.02)); d = Vector((s * math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0))
            knee = hip + d * .17 + Vector((0, 0, .06)); foot = knee + d * .07 + Vector((0, 0, -.15))
            n1, n2 = f"leg.{fb}.{S}.1", f"leg.{fb}.{S}.2"
            B += [(n1, tuple(hip), tuple(knee), "body"), (n2, tuple(knee), tuple(foot), n1)]
            v, f = tube([hip, hip.lerp(knee, .5) + Vector((0, 0, .01)), knee], [.045, .04, .032], 7); m.add(v, f, P["body"], n1)
            v, f = tube([knee, foot], [.03, .02], 6); m.add(v, f, P["leg"], n2)
            for k in (-1, 0, 1):
                c0 = foot + Vector((0, 0, -.005)); c1 = c0 + Vector((s * .03 * (1 - abs(k)) + k * .02 * s, -.045 + .03 * abs(k), -.01))
                v, f = tube([c0, c1], [.011, .003], 5); m.add(v, f, P["claw"], n2)
    return B, m, dict(top=.15, bottom=-.17)

def moth():
    P = dict(body="#cfc6b6", fuzz="#e7e0d2", wing="#e4dccb", wing_d="#b9b0a0", vein="#a39a8c", spot="#8d8494", spot_c="#d9c99a", ant="#a69c8a", eye="#3a3540")
    B = [("root", (0, 0, 0), (0, 0, .1), None), ("body", (0, .05, 0), (0, -.1, 0), "root"), ("abdomen", (0, .05, 0), (0, .3, -.03), "body"),
         ("head", (0, -.1, .01), (0, -.18, .02), "body"), ("ant.L", (.02, -.16, .04), (.12, -.3, .14), "head"), ("ant.R", (-.02, -.16, .04), (-.12, -.3, .14), "head")]
    m = SMesh()
    v, f = ellipsoid(Vector((0, -.02, 0)), (.08, .1, .08), 18, 12); m.add(v, f, P["fuzz"], "body")
    v, f = ellipsoid(Vector((0, .18, -.02)), (.06, .16, .055), 16, 12); m.add(v, f, [P["vein"] if int((p.y - .02) / .05) % 2 else P["body"] for p in v], "abdomen")
    v, f = ellipsoid(Vector((0, -.13, .01)), (.05, .045, .045), 10, 7); m.add(v, f, P["fuzz"], "head")
    for s, S in ((1, "L"), (-1, "R")):
        v, f = ellipsoid(Vector((s * .035, -.16, .02)), (.022, .02, .022), 8, 6); m.add(v, f, P["eye"], "head", 1)
        v, f = blade(Vector((s * .02, -.16, .04)), Vector((s * .13, -.31, .15)), .06, .15, 5, up=Vector((0, 0, 1)), thick=.006); m.add(v, f, P["ant"], "ant." + S)
        for nm, root, tipd, w, size in (("fw", Vector((s * .05, -.04, .02)), Vector((s * .46, -.12, .03)), .36, 1.1), ("hw", Vector((s * .05, .05, .0)), Vector((s * .34, .24, -.01)), .3, .9)):
            bn = f"{nm}.{S}"; B.append((bn, tuple(root), tuple(tipd), "body"))
            v, f = blade(root, tipd, w, .03, 9, up=Vector((0, 0, 1)), thick=.01, cols=7, cup=.06)
            spot_c = root.lerp(tipd, .62)
            cols = []
            for p in v:
                dd = (p - spot_c).length
                cols.append(P["spot"] if dd < .045 * size else P["spot_c"] if dd < .065 * size else (P["wing_d"] if (p - root).length > .3 * size or (p - root).length < .06 else P["wing"]))
            m.add(v, f, cols, bn, 2)
    return B, m, dict(top=.15, bottom=-.08)

CREATURES = {"spider": spider, "owl": owl, "crawler": crawler, "moth": moth}

# ---------------------------------------------------------------------------------------------- build
def materials():
    def mk(name, rough, emit=0.0, two=False):
        mt = bpy.data.materials.get(name) or bpy.data.materials.new(name); mt.use_nodes = True
        nt = mt.node_tree; b = nt.nodes.get("Principled BSDF")
        vc = nt.nodes.get("Col") or nt.nodes.new("ShaderNodeVertexColor"); vc.name = "Col"; vc.layer_name = "Col"
        nt.links.new(vc.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough
        if emit: nt.links.new(vc.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit
        mt.use_backface_culling = not two
        return mt
    return [mk("foe", .82), mk("foe_eye", .25, .6), mk("foe_wing", .7, 0, True)]

def shade(m, info, seed):
    """paint pass: top light, darker underside, soft mottling, cool rim at the bottom"""
    rnd = np.random.default_rng(seed); top, bot = info["top"], info["bottom"]
    out = []
    for p, c, mat in zip(m.v, m.c, [None] * len(m.v)):
        h = min(1, max(0, (p.z - bot) / (top - bot)))
        k = 1.75 * (.74 + .34 * h) + .08 * math.sin(p.x * 41 + p.y * 29) * math.sin(p.z * 37 - p.x * 13)
        out.append((c[0] * k, c[1] * k, c[2] * k * (1.03 - .05 * h), 1.0))
    m.c = out

def build_creature(sc, col, name, mats, offset):
    Bs, m, info = CREATURES[name]()
    shade(m, info, 1)
    for dn in (name, name + "_rig"):
        if bpy.data.meshes.get(dn): bpy.data.meshes.remove(bpy.data.meshes[dn])
        if bpy.data.armatures.get(dn): bpy.data.armatures.remove(bpy.data.armatures[dn])
    arm = bpy.data.armatures.new(name + "_rig"); rig = bpy.data.objects.new(name + "_rig", arm); col.objects.link(rig)
    rig.location = offset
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
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    for i, c in enumerate(m.c): ca.data[i].color = c
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); col.objects.link(ob); ob.parent = rig
    groups = {}
    for i, bn in enumerate(m.b):
        g = groups.get(bn) or ob.vertex_groups.new(name=f"{name}_{bn}"); groups[bn] = g; g.add([i], 1.0, "REPLACE")
    md = ob.modifiers.new("Armature", "ARMATURE"); md.object = rig
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    return rig, ob, sum(len(p.vertices) - 2 for p in me.polygons)

def build(sc):
    col = bpy.data.collections.get("Foes")
    if col:
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new("Foes"); sc.collection.children.link(col)
    mats = materials(); out = {}
    for i, n in enumerate(CREATURES):
        rig, ob, tris = build_creature(sc, col, n, mats, (0, 0, 0))
        out[n] = tris
    return col, out

# ---------------------------------------------------------------------------------------------- posing and baking
class FPose(dict):
    """bone -> [quat, loc, scale]; rotation axes are rest (armature) space; creature prefix added automatically"""
    def __init__(s, R, pre): super().__init__(); s.R = R; s.pre = pre
    def _e(s, b): return s.setdefault(s.pre + b, [Quaternion(), Vector(), Vector((1, 1, 1))])
    def rot(s, b, axis, deg):
        if abs(deg) > 1e-6 and s.pre + b in s.R.rest: e = s._e(b); e[0] = e[0] @ s.R.q(s.pre + b, axis, deg)
        return s
    def move(s, b, v):
        if s.pre + b in s.R.rest: e = s._e(b); e[1] = e[1] + s.R.loc(s.pre + b, v)
        return s
    def scale(s, b, k):
        if s.pre + b in s.R.rest: e = s._e(b); e[2] = Vector((k, k, k)) if not isinstance(k, (tuple, list, Vector)) else Vector(k)
        return s

SCALED = {"spider": ["abdomen"], "owl": ["body", "head", "lid.L", "lid.R"], "crawler": [], "moth": ["body", "fw.L", "fw.R", "hw.L", "hw.R"]}

def bake(rig, name, frames, fn, loop):
    R = Rig(rig); pre = rig.name.replace("_rig", "") + "_"
    act = bpy.data.actions.get(name)
    if act: bpy.data.actions.remove(act)
    act = bpy.data.actions.new(name); act.use_fake_user = True
    slot = act.slots.new(id_type="OBJECT", name=rig.name)
    if rig.animation_data is None: rig.animation_data_create()
    rig.animation_data.action = act; rig.animation_data.action_slot = slot
    cb = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    n = frames + (1 if loop else 0); bones = [b.name for b in rig.data.bones]
    D = {b: (np.zeros((n, 4)), np.zeros((n, 3)), np.ones((n, 3))) for b in bones}
    for i in range(n):
        P = FPose(R, pre); fn(P, i if i < frames else 0)
        for b in bones:
            q, l, s = P.get(b, (Quaternion(), Vector(), Vector((1, 1, 1))))
            D[b][0][i] = (q.w, q.x, q.y, q.z); D[b][1][i] = tuple(l); D[b][2][i] = tuple(s)
    for b in bones:
        qs, ls, scs = D[b]
        for i in range(1, n):
            if np.dot(qs[i], qs[i - 1]) < 0: qs[i] = -qs[i]
        always = b[len(pre):] in SCALED.get(pre[:-1], [])
        for path, arr, cnt, need in (("rotation_quaternion", qs, 4, True), ("location", ls, 3, np.abs(ls).max() > 1e-6), ("scale", scs, 3, always or np.abs(scs - 1).max() > 1e-6)):
            if not need: continue
            for c in range(cnt):
                fc = cb.fcurves.new(f'pose.bones["{b}"].{path}', index=c, group_name=b)
                fc.keyframe_points.add(n); co = np.zeros(n * 2); co[0::2] = np.arange(n); co[1::2] = arr[:, c]
                fc.keyframe_points.foreach_set("co", co); fc.keyframe_points.foreach_set("interpolation", [2] * n); fc.update()
    act.frame_range = (0, n - 1); act["loop"] = bool(loop)
    # park it on its own NLA track so the exporter writes one named animation per creature clip
    tr = rig.animation_data.nla_tracks.get(name) or rig.animation_data.nla_tracks.new(); tr.name = name
    for st in list(tr.strips): tr.strips.remove(st)
    st = tr.strips.new(name, 0, act); st.action_slot = slot; tr.mute = False
    rig.animation_data.action = None
    return act
