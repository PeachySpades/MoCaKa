# Moka_Rig: deform skeleton (contract names), body weights, and an additive control layer.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import bat_look as L
import bat_game as GM

K, OZ = GM.K, GM.OZ
def G(p): p = np.asarray(p, float); return Vector(((p[0]) * K, p[1] * K, (p[2] - OZ) * K))
def study(v): return v / K + np.array([0, 0, OZ])

def landmarks():
    M = L.load_model()
    P = M.Part("tmp")
    for s in (1, -1): M.ear(P, s, 6, 6)
    E = {S: [np.array(p) for p in M.EARS[S]] for S in ("L", "R")}
    W = {}
    for s in (1, -1):
        Pw, S, n, f2, f3, f4, f5 = M.wing_curves(s)
        W[S] = dict(S=np.array(Pw["S"]), E=np.array(Pw["E"]), W=np.array(Pw["W"]), T=np.array(Pw["T"]),
                    f2=[np.array(f2[0](t)) for t in (0, 1)],
                    f3=[np.array(f3[0](t)) for t in (0, .48, 1)], f4=[np.array(f4[0](t)) for t in (0, .48, 1)],
                    f5=[np.array(f5[0](t)) for t in (0, .48, 1)])
    return M, E, W

# (name, head, tail, parent, roll_up_vector)
def bone_table():
    M, E, W = landmarks()
    eye = M.EYE; B = []
    add = lambda n, h, t, p, up=(0, 0, 1), deform=True: B.append((n, G(h), G(t), p, Vector(up), deform))
    add("root", (0, 0, OZ), (0, .10, OZ), None, (0, 0, 1))
    add("body", (0, .02, .16), (0, .012, .30), "root", (0, -1, 0))
    add("chest", (0, .012, .30), (0, .004, .38), "body", (0, -1, 0))
    add("ruff", (0, .0, .35), (0, -.07, .29), "chest", (0, 0, 1))
    add("head", (0, .0, .38), (0, .0, .60), "chest", (0, -1, 0))
    add("tuft", (0, -.02, .54), (0, -.07, .63), "head", (0, -1, 0))
    add("mouth", (0, -.06, .44), (0, -.17, .39), "head", (0, 0, 1))
    for s, S in ((1, "L"), (-1, "R")):
        c = np.array((eye['c'][0] * s, eye['c'][1], eye['c'][2])); d = np.array((eye['d'][0] * s, eye['d'][1], eye['d'][2])); d = d / np.linalg.norm(d)
        add("eye." + S, c, c + d * .06, "head")
        add("lidU." + S, c, c + d * .06, "head"); add("lidD." + S, c, c + d * .06, "head")
        add("brow." + S, (.08 * s, -.13, .535), (.08 * s, -.18, .54), "head")
        add("cheek." + S, (.10 * s, -.05, .43), (.15 * s, -.02, .41), "head")
        e = E[S]; add("ear1." + S, e[0], e[1], "head", (0, -1, 0)); add("ear2." + S, e[1], e[2], "ear1." + S, (0, -1, 0)); add("ear3." + S, e[2], e[3], "ear2." + S, (0, -1, 0))
        w = W[S]
        add("upper." + S, w["S"], w["E"], "chest"); add("fore." + S, w["E"], w["W"], "upper." + S)
        add("thumb." + S, w["W"], w["T"], "fore." + S)
        add("f2." + S, w["f2"][0], w["f2"][1], "fore." + S)
        for f in ("f3", "f4", "f5"):
            add(f + "a." + S, w[f][0], w[f][1], "fore." + S); add(f + "b." + S, w[f][1], w[f][2], f + "a." + S)
        add("leg." + S, (.062 * s, .004, .105), (.064 * s, -.008, .036), "body", (0, -1, 0))
        add("foot." + S, (.064 * s, -.008, .036), (.064 * s, -.06, .022), "leg." + S)
    return B

def build_rig(sc, col):
    old = bpy.data.objects.get("Moka_Rig")
    if old: bpy.data.objects.remove(old)
    arm = bpy.data.armatures.new("Moka_Rig"); ob = bpy.data.objects.new("Moka_Rig", arm); col.objects.link(ob)
    arm.display_type = 'OCTAHEDRAL'; ob.show_in_front = True
    vl = bpy.context.view_layer
    for o in sc.objects: o.select_set(False)
    ob.select_set(True); vl.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.edit_bones; table = bone_table()
    for n, h, t, p, up, deform in table:
        b = eb.new(n); b.head = h; b.tail = t; b.align_roll(up); b.use_deform = deform
        if p: b.parent = eb[p]; b.use_connect = False
    # control layer (non-deforming)
    ctrl = [("CTRL_root", (0, 0, -.30), (0, .25, -.30), None), ("CTRL_body", (0, .14, -.02), (0, .26, -.02), "CTRL_root"),
            ("CTRL_head", (0, -.02, .30), (0, -.02, .40), "CTRL_body"), ("CTRL_jaw", (0, -.20, .05), (0, -.26, .05), "CTRL_head"),
            ("CTRL_eyes", (0, -.45, .12), (0, -.50, .12), "CTRL_head")]
    for s, S in ((1, "L"), (-1, "R")):
        ctrl += [("CTRL_ear." + S, (.17 * s, .02, .55), (.17 * s, .02, .62), "CTRL_head"), ("CTRL_lid." + S, (.07 * s, -.16, .17), (.07 * s, -.20, .17), "CTRL_head"),
                 ("CTRL_brow." + S, (.07 * s, -.17, .22), (.07 * s, -.21, .22), "CTRL_head"),
                 ("CTRL_wing." + S, (.24 * s, .05, .05), (.24 * s, .05, .13), "CTRL_body"), ("CTRL_hand." + S, (.38 * s, -.04, .10), (.38 * s, -.04, .18), "CTRL_wing." + S),
                 ("CTRL_foot." + S, (.05 * s, -.06, -.27), (.05 * s, -.12, -.27), "CTRL_root")]
    for n, h, t, p in ctrl:
        b = eb.new(n); b.head = h; b.tail = t; b.use_deform = False; b.align_roll(Vector((0, 0, 1)))
        if p: b.parent = eb[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    # collections
    dc = arm.collections.new("Deform"); cc = arm.collections.new("Controls")
    for b in arm.bones: (dc if b.use_deform else cc).assign(b)
    # constraints: controls add on top of the animation (zero at rest, so exported clips are unchanged)
    pb = ob.pose.bones
    def add_rot(target, ctl, infl=1.0):
        c = pb[target].constraints.new('COPY_ROTATION'); c.target = ob; c.subtarget = ctl; c.mix_mode = 'ADD'
        c.target_space = 'LOCAL'; c.owner_space = 'LOCAL'; c.influence = infl; c.name = "ctl_" + ctl
    add_rot("head", "CTRL_head"); add_rot("mouth", "CTRL_jaw")
    for S in ("L", "R"):
        for k, w in (("ear1.", .5), ("ear2.", .3), ("ear3.", .2)): add_rot(k + S, "CTRL_ear." + S, w)
        add_rot("lidU." + S, "CTRL_lid." + S); add_rot("brow." + S, "CTRL_brow." + S)
        add_rot("upper." + S, "CTRL_wing." + S)
        for k, w in (("fore.", 1), ("f3a.", .5), ("f4a.", .5), ("f5a.", .5)): add_rot(k + S, "CTRL_hand." + S, w)
        for e in ("eye.",):
            c = pb[e + S].constraints.new('DAMPED_TRACK'); c.target = ob; c.subtarget = "CTRL_eyes"; c.track_axis = 'TRACK_Y'; c.influence = 0.0; c.name = "look_at"
        c = pb["foot." + S].constraints.new('IK'); c.target = ob; c.subtarget = "CTRL_foot." + S; c.chain_count = 2; c.influence = 0.0; c.name = "foot_ik"
    for b in pb:
        b.rotation_mode = 'QUATERNION'
    custom_shapes(sc, ob)
    return ob

def custom_shapes(sc, ob):
    hid = bpy.data.collections.get("Moka_WGT")
    if hid is None:
        hid = bpy.data.collections.new("Moka_WGT"); sc.collection.children.link(hid)
    hid.hide_render = True; hid.hide_viewport = True
    def circle(name, r=1.0, n=24):
        o = bpy.data.objects.get(name)
        if o: return o
        me = bpy.data.meshes.new(name); v = [(math.cos(2 * math.pi * i / n) * r, 0, math.sin(2 * math.pi * i / n) * r) for i in range(n)]
        me.from_pydata(v, [(i, (i + 1) % n) for i in range(n)], []); o = bpy.data.objects.new(name, me); hid.objects.link(o); return o
    ring = circle("WGT_ring")
    for b in ob.pose.bones:
        if b.name.startswith("CTRL_"):
            b.custom_shape = ring; b.custom_shape_scale_xyz = (1.6, 1.6, 1.6) if b.name in ("CTRL_root",) else (0.7, 0.7, 0.7)

# ---------------------------------------------------------------- body weights
def seg_dist(P, a, b):
    a = np.array(a); b = np.array(b); ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1), t

def smooth(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)

def body_weights(Vg, edges, rig):
    """weights for the sculpted coat (the vertices that came from the low body)"""
    V = study(Vg)
    x, y, z = V.T; ax = np.abs(x); s = np.sign(x); s[s == 0] = 1
    bones = {b.name: (study(np.array(b.head_local)), study(np.array(b.tail_local))) for b in rig.data.bones if b.use_deform}
    W = {}
    hz = smooth((z - .355) / .06)                       # head / chest split under the ruff
    W["head"] = hz
    W["chest"] = (1 - hz) * smooth((z - .24) / .08)
    W["body"] = (1 - hz) * (1 - smooth((z - .24) / .08))
    # ruff locks: the coat that stands out from the neck
    rad = np.hypot(x, y * 1.1)
    ruff = smooth((rad - .118) / .05) * smooth((z - .25) / .04) * smooth((.40 - z) / .04)
    W["ruff"] = ruff * .65
    # jaw: below the mouth line, in front
    lip = .4035 + 1.9 * ax ** 1.75 + np.where(x > 0, .10, .02) * x
    jaw = smooth((lip - z) / .012) * smooth((-.085 - y) / .03) * smooth((.075 - ax) / .03) * smooth((z - .355) / .03)
    W["mouth"] = jaw
    # crest
    W["tuft"] = smooth((z - .545) / .03) * smooth((.07 - ax) / .03) * smooth((.06 - y) / .04) * .9
    for S, sg in (("L", 1), ("R", -1)):
        side = smooth((x * sg) / .02)
        bh, bt = bones["brow." + S]; d, _ = seg_dist(V, bh, bt); W["brow." + S] = np.exp(-(d / .03) ** 2) * side * .8
        bh, bt = bones["cheek." + S]; d, _ = seg_dist(V, bh, bt); W["cheek." + S] = np.exp(-(d / .045) ** 2) * side * .7 * (1 - jaw)
        bh, bt = bones["upper." + S]; d, t = seg_dist(V, bh, bt); W["upper." + S] = np.exp(-(d / .05) ** 2) * side * smooth((x * sg - .085) / .04)
        bh, bt = bones["leg." + S]; d, t = seg_dist(V, bh, bt); W["leg." + S] = np.exp(-(d / .045) ** 2) * side * smooth((.14 - z) / .04)
        bh, bt = bones["foot." + S]; d, t = seg_dist(V, bh, bt); W["foot." + S] = np.exp(-(d / .03) ** 2) * side
    # subtract the specific regions from the big three, normalise, keep 4, smooth over the mesh
    names = list(W.keys()); A = np.stack([W[n] for n in names], 1)
    specific = [i for i, n in enumerate(names) if n not in ("head", "chest", "body")]
    spec = A[:, specific].sum(1)
    for n in ("head", "chest", "body"):
        A[:, names.index(n)] *= np.clip(1 - spec, 0.02, 1)
    adj = adjacency(edges, len(V))
    for _ in range(3):
        A = 0.5 * A + 0.5 * (adj @ A)
    A = top4(A)
    return names, A

def adjacency(e, n):
    deg = np.bincount(e.ravel(), minlength=n).astype(float); deg[deg == 0] = 1
    class Adj:
        def __matmul__(self, A):
            out = np.zeros_like(A); np.add.at(out, e[:, 0], A[e[:, 1]]); np.add.at(out, e[:, 1], A[e[:, 0]]); return out / deg[:, None]
    return Adj()

def top4(A):
    idx = np.argsort(-A, axis=1)[:, 4:]
    np.put_along_axis(A, idx, 0, axis=1)
    A = A / np.maximum(A.sum(1, keepdims=True), 1e-6)
    return A

def apply_body_weights(fur, rig, nb):
    """the first nb vertices of Moka_Fur came from the low body (it was joined first)"""
    me = fur.data
    V = np.zeros(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)[:nb]
    e = np.zeros(len(me.edges) * 2, int); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2); e = e[(e < nb).all(1)]
    names, A = body_weights(V, e, rig)
    for j, n in enumerate(names):
        vg = fur.vertex_groups.get(n) or fur.vertex_groups.new(name=n)
        for i in np.nonzero(A[:, j] > 1e-3)[0]: vg.add([int(i)], float(A[i, j]), "REPLACE")
    return names

def limit_and_normalize(ob, maxw=4):
    """Blender-side clean-up: at most 4 weights per vertex, normalised"""
    me = ob.data; vgs = ob.vertex_groups
    for v in me.vertices:
        gs = sorted([(g.weight, g.group) for g in v.groups], reverse=True)
        keep = gs[:maxw]; tot = sum(w for w, _ in keep) or 1.0
        for w, gi in gs[maxw:]: vgs[gi].remove([v.index])
        for w, gi in keep: vgs[gi].add([v.index], w / tot, 'REPLACE')

def bind(sc):
    """build the rig and skin every game object"""
    G = bpy.data.collections["Moka_Game"]
    rig = build_rig(sc, G)
    fur = bpy.data.objects["Moka_Fur"]
    nb = fur.get("body_verts", 0)
    names = apply_body_weights(fur, rig, nb) if nb else []
    for o in G.objects:
        if o.type != 'MESH': continue
        for m in [m for m in o.modifiers if m.type == 'ARMATURE']: o.modifiers.remove(m)
        md = o.modifiers.new("Armature", 'ARMATURE'); md.object = rig
        o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted()
        unknown = [g.name for g in o.vertex_groups if g.name not in rig.data.bones]
        for n in unknown: o.vertex_groups.remove(o.vertex_groups[n])
        limit_and_normalize(o)
    return rig, names
