"""The Hush: a blind six-limbed climber that hunts by sound.  Model, rig and clips.

Silhouette: low spine, no eyes at all, and two enormous ribbed fan-ears that lie
folded along the back in sleep and flare open when it listens.  Faces -Y, z=0 is the rock.
Outputs: art/blender/hush.blend, assets/hollow/creatures.glb
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sculpt import *  # noqa
from animkit import Rig

sc = reset_scene(); sc.render.fps = 30; COL = sc.collection
SKIN = vc_material("hush_skin", .42, 1.5); EAR = vc_material("hush_ear", .6, 1.5)
PALE, MAUVE, DUSK, CORAL = (.52, .47, .50), (.27, .19, .27), (.085, .055, .10), (1.0, .26, .20)
SP = [("tail2", 1.75, .20), ("tail1", 1.15, .34), ("hips", .55, .47), ("spine", 0, .54), ("neck", -.55, .55), ("head", -.95, .50)]   # name, y of the bone start, z

def spine_w(y):
    ks = [(-1.02, "head"), (-.72, "neck"), (-.22, "spine"), (.42, "hips"), (.98, "tail1"), (1.62, "tail2")]
    for (y0, a), (y1, b) in zip(ks[:-1], ks[1:]):
        if y <= y0: return {a: 1}
        if y < y1: t = smoothstep(0, 1, (y - y0) / (y1 - y0)); return {a: 1 - t, b: t}
    return {"tail2": 1}

P = Part("Hush_Body")
prof = [(-1.72, .40, .035, .03), (-1.66, .41, .10, .075), (-1.50, .44, .175, .125), (-1.28, .49, .235, .175), (-1.05, .53, .245, .205), (-.86, .55, .19, .175), (-.66, .56, .20, .19), (-.40, .57, .31, .27), (-.12, .56, .35, .29),
        (.18, .53, .29, .25), (.45, .50, .27, .235), (.70, .46, .265, .23), (.98, .39, .19, .165), (1.30, .31, .125, .11), (1.70, .22, .075, .065), (2.15, .15, .04, .035), (2.55, .12, .008, .008)]
rows = []; NR = 20
for y, zc, rx, rz in prof:
    row = []
    for k in range(NR):
        q = TAU * k / NR; s, c = math.sin(q), math.cos(q); rib = 1 + .06 * math.sin(y * 21) * max(0, abs(c)) * (-.5 < y < .5); keel = .16 * max(0, s) ** 8 * (-.7 < y < 1.4)
        p = Vector((c * rx * rib, y, zc + s * rz * (1 + keel))); p += Vector((c, 0, s)) * .018 * wob(p, 5, 2)
        belly = smoothstep(-.1, -.8, s); col = mix(mix(MAUVE, DUSK, smoothstep(.2, .95, s) * .85), PALE, max(belly * .8, smoothstep(-1.0, -1.45, y) * .9))
        g = .8 * smoothstep(.93, 1, s) * (math.sin(y * 13) > .45) * (-.8 < y < 1.9)       # coral lights along the spine
        row.append(P.add(p, mix(col, CORAL, g), g * .7, spine_w(y)))
    rows.append(row)
P.grid(rows, close=True, flip=True); P.f += [rows[0][:], rows[-1][::-1]]
# listening pits instead of eyes, and a lower jaw full of needles
for s in (1, -1):
    for k in range(4): P.blob((s * (.150 + .022 * k), -1.52 + .115 * k, .505 + .018 * k), (.020, .030, .020), (.03, .012, .03), 0, {"head": 1}, 8, 5)
jaw = [(-1.70, .355, .05, .022), (-1.52, .345, .13, .045), (-1.30, .36, .18, .06), (-1.05, .40, .17, .08)]; rows = []
for y, zc, rx, rz in jaw: rows.append([P.add((math.cos(TAU * k / 12) * rx, y, zc + math.sin(TAU * k / 12) * rz), mix(PALE, (.45, .10, .14), max(0, math.sin(TAU * k / 12))), 0, {"jaw": 1}) for k in range(12)])
P.grid(rows, close=True, flip=True); P.f += [rows[0][:], rows[-1][::-1]]
for s in (1, -1):
    for k in range(6):
        y = -1.68 + .065 * k; x = s * (.045 + .024 * k)
        P.tube([(x, y, .385), (x * 1.02, y - .01, .345), (x, y - .012, .30 + .008 * k)], [.012, .009, .001], (.82, .76, .66), w=lambda t: {"head": 1}, ring=5); P.tube([(x * .9, y + .03, .36), (x * .92, y + .02, .42)], [.010, .001], (.82, .76, .66), w=lambda t: {"jaw": 1}, ring=5)
# limbs: three pairs, long and jointed, spread fingers
LEG = {"a": (-.42, .34, -.95, 1.02), "b": (.02, .33, .05, 1.12), "c": (.52, .27, 1.02, 1.00)}   # hip y, hip x, foot y, reach x
JO = {}
for n, (hy, hx, fy, rx) in LEG.items():
    for s, S in ((1, "L"), (-1, "R")):
        h = Vector((s * hx * .75, hy, .56)); k = Vector((s * (hx + rx) * .52, hy + (fy - hy) * .35, .93)); a = Vector((s * rx, fy, .10)); JO[n + S] = (h, k, a)
        u, l, f = [f"{x}_{n}.{S}" for x in ("up", "lo", "ft")]; sb = list(spine_w(hy).items())[0][0]
        P.tube([h, h.lerp(k, .5) + Vector((0, 0, .05)), k], [.115, .070, .050], lambda t: mix(MAUVE, DUSK, t), w=lambda t: {sb: 1 - smoothstep(0, .3, t), u: smoothstep(0, .3, t) * (1 - .5 * smoothstep(.85, 1, t)), l: .5 * smoothstep(.85, 1, t)}, ring=8, rough=.2, seed=hy)
        P.tube([k, k.lerp(a, .45) + Vector((s * .05, 0, .04)), a], [.050, .036, .030], lambda t: mix(DUSK, PALE, t * .8), w=lambda t: {u: .5 * smoothstep(.15, 0, t), l: 1 - .5 * smoothstep(.15, 0, t) - .5 * smoothstep(.85, 1, t), f: .5 * smoothstep(.85, 1, t)}, ring=7, rough=.2, seed=fy)
        base = math.atan2(fy - hy, s * (rx - hx * .75))
        for e in (-.75, -.25, .25, .75):
            d = Vector((math.cos(base + e), math.sin(base + e), 0)); P.tube([a, a + d * .15 + Vector((0, 0, .015)), a + d * .27 + Vector((0, 0, -.075))], [.026, .019, .012], PALE, w=lambda t: {f: 1}, ring=5); P.blob(a + d * .27 + Vector((0, 0, -.08)), (.028, .028, .014), (.60, .36, .38), .05, {f: 1}, 7, 4)
body = P.build(COL, SKIN)
# fan ears: ribs with skin between, cupped
E = Part("Hush_Ears"); NRB = 9
for s, S in ((1, "L"), (-1, "R")):
    o = Vector((s * .15, -1.0, .66)); rows = []
    for i in range(NRB * 2 - 1):
        t = i / (NRB * 2 - 2); a = -.35 + 2.15 * t; rib = i % 2 == 0; LN = 1.02 * (.72 + .28 * math.sin(math.pi * (t * .8 + .15))) * (1 if rib else .86); row = []
        for j in range(9):
            u = j / 8; d = Vector((s * math.sin(a) * .92, .30 + .25 * u - .30 * math.cos(math.pi * t) * u, math.cos(a) * .95)); p = o + d * LN * u; p += Vector((0, -1, 0)) * (.16 * math.sin(math.pi * u) * math.sin(math.pi * t) + (.014 if rib else -.010))
            w = {f"ear.{S}": 1 - .5 * smoothstep(.0, .5, u), f"fan{min(2, int(t * 3))}.{S}": .5 * smoothstep(0, .5, u) + 1e-3}
            row.append(E.add(p, mix(mix((.34, .13, .17), (.62, .30, .30), u), DUSK, .55 if rib else 0), .10 * u * (not rib), w))
        rows.append(row)
    E.grid(rows, flip=(s < 0))
ears = E.build(COL, EAR)

arm = bpy.data.armatures.new("HushRig"); rig = bpy.data.objects.new("Hush", arm); COL.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.select_all(action='DESELECT'); rig.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
def bone(n, h, t, p=None): b = arm.edit_bones.new(n); b.head, b.tail = Vector(h), Vector(t); b.parent = arm.edit_bones[p] if p else None
bone("root", (0, 0, .5), (0, -.3, .5)); arm.edit_bones["root"].use_deform = False
bone("spine", (0, .10, .54), (0, -.50, .56), "root"); bone("neck", (0, -.50, .56), (0, -.88, .55), "spine"); bone("head", (0, -.88, .55), (0, -1.70, .42), "neck"); bone("jaw", (0, -1.02, .42), (0, -1.70, .36), "head")
bone("hips", (0, .10, .54), (0, .70, .47), "root"); bone("tail1", (0, .70, .47), (0, 1.35, .30), "hips"); bone("tail2", (0, 1.35, .30), (0, 2.55, .12), "tail1")
for s, S in ((1, "L"), (-1, "R")):
    bone(f"ear.{S}", (s * .15, -1.0, .66), (s * .45, -.85, 1.05), "head")
    for k, a in enumerate((.0, .75, 1.45)): bone(f"fan{k}.{S}", (s * .15 + s * math.sin(a) * .3, -.92, .66 + math.cos(a) * .3), (s * .15 + s * math.sin(a) * .9, -.75, .66 + math.cos(a) * .9), f"ear.{S}")
    for n in LEG: h, k, a = JO[n + S]; bone(f"up_{n}.{S}", h, k, "hips" if n == "c" else "spine"); bone(f"lo_{n}.{S}", k, a, f"up_{n}.{S}"); bone(f"ft_{n}.{S}", a, a + Vector((s * .15, 0, 0)), f"lo_{n}.{S}")
bpy.ops.object.mode_set(mode='OBJECT')
for o in (body, ears): o.parent = rig; m = o.modifiers.new("Armature", 'ARMATURE'); m.object = rig; print(o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), "tris")

K = Rig(rig, {"tail1": 2, "tail2": 5, "fan": 2, "jaw": 1, "ft": 1})
def ear(fold, turn=0, tl=None, tr=None):        # fold 1 = flat along the back, 0 = open, <0 flared to the front
    o = {}
    for s, S, tt in ((1, "L", tl), (-1, "R", tr)):
        tn = turn if tt is None else tt; o[f"ear.{S}"] = (-62 * fold, s * 26 * fold, tn)
        for k in range(3): o[f"fan{k}.{S}"] = (-8 * fold, s * -(18 + 24 * k) * fold, 0)
    return o
def legs(fn):
    o = {}
    for i, n in enumerate("abc"):
        for s, S in ((1, "L"), (-1, "R")):
            sw, li = fn(n, S, (i + (s < 0)) % 2); o[f"up_{n}.{S}"] = (0, -s * li, s * sw); o[f"lo_{n}.{S}"] = (0, s * li * .9, s * sw * .15); o[f"ft_{n}.{S}"] = (0, s * li * .1, -s * sw)
    return o
def J(*d, **k):
    o = {}
    for x in d: o.update(x)
    o.update({a.replace("_l", ":l"): v for a, v in k.items()}); return o
still = legs(lambda *_: (0, 0)); squat = lambda q: legs(lambda *_: (0, q))
K.clip("sleep", 100, [(0, J(ear(1), squat(13), root_l=(0, 0, -.27), head=(9, 0, 24), neck=(4, 0, 20), jaw=(0, 0, 0), tail1=(0, 0, 32), tail2=(0, 0, 46), spine=(0, 0, 6), hips=(0, 0, 0))),
                      (42, J(ear(.94), squat(11), root_l=(0, 0, -.235), head=(7, 0, 23), neck=(3, 0, 19), jaw=(2, 0, 0), tail1=(0, 0, 33), tail2=(0, 0, 48), spine=(-2, 0, 6), hips=(1, 0, 0)))], True)
K.clip("wake", 39, [(0, J(ear(1), squat(13), root_l=(0, 0, -.27), head=(9, 0, 24), neck=(4, 0, 20), jaw=(0, 0, 0), tail1=(0, 0, 32), tail2=(0, 0, 46), spine=(0, 0, 6))),
                    (4, J(ear(.72, tl=-14, tr=0), head=(4, 0, 24), neck=(2, 0, 20))),                                 # one ear snaps up first
                    (12, J(ear(.35, tl=-22, tr=4), squat(12), root_l=(0, 0, -.25), head=(-6, 0, 12), neck=(-8, 0, 10), jaw=(0, 0, 0))),
                    (20, J(ear(-.18), squat(-9), root_l=(0, 0, .15), head=(-22, 0, -8), neck=(-14, 0, -6), jaw=(22, 0, 0), tail1=(0, 0, -10), tail2=(0, 0, -12), spine=(-8, 0, -3))),
                    (39, J(ear(0), still, root_l=(0, 0, 0), head=(0, 0, 0), neck=(0, 0, 0), jaw=(5, 0, 0), tail1=(0, 0, 0), tail2=(0, 0, 0), spine=(0, 0, 0)))], overlap=.7)
A = 25                                                                                                               # alternating tripod: quick swing, long planted push
def gait(ph):
    def f(n, S, g):
        p = (ph + .5 * g + {"a": 0, "b": .04, "c": .08}[n]) % 1; sg = -1
        return (sg * A * (1 - 2 * smoothstep(0, 1, p / .36)) * -1, 34 * math.sin(math.pi * p / .36)) if p < .36 else (sg * A * (2 * (p - .36) / .64 - 1) * -1 * -1 * -1, 0)
    return legs(f)
K.clip("crawl", 20, [(20 * i / 10, J(gait(i / 10), ear(.38 + .06 * math.sin(TAU * i / 5)), root_l=(0, 0, .035 * math.cos(TAU * i / 5) - .03), spine=(0, 5 * math.sin(TAU * i / 10), 8 * math.sin(TAU * i / 10)), hips=(0, -5 * math.sin(TAU * i / 10), 8 * math.sin(TAU * i / 10)),
     neck=(0, 0, -6 * math.sin(TAU * i / 10)), head=(-3 + 2 * math.sin(TAU * i / 5), 0, -8 * math.sin(TAU * i / 10)), jaw=(6, 0, 0), tail1=(0, 0, -12 * math.sin(TAU * i / 10)), tail2=(0, 0, -20 * math.sin(TAU * i / 10)))) for i in range(10)], True, .6)
hd = lambda x, z, l, r, j=3, up=0, rl=0: J(ear(-.10, tl=l, tr=r), squat(-3), root_l=(0, 0, .06 + up), neck=(-10, 0, z * .5), head=(x, rl, z * .6), jaw=(j, 0, 0), spine=(-5, 0, z * .1), hips=(0, 0, 0), tail1=(0, 0, 4), tail2=(0, 0, 10))
K.clip("listen", 90, [(0, hd(-6, 0, 0, 0)), (6, hd(-9, 30, -16, 10, rl=9)), (28, hd(-10, 32, -20, 22, rl=10, up=.01)), (33, hd(-6, -28, 22, -8, rl=-9)), (58, hd(-8, -31, 8, -20, 2, .012, -10)), (63, hd(-16, 4, -6, -6, 12, .05)), (80, hd(-14, 2, -10, 8, 8, .04))], True)
K.clip("lunge", 28, [(0, J(ear(.2), still, root_l=(0, 0, 0), head=(0, 0, 0), neck=(0, 0, 0), jaw=(5, 0, 0), spine=(0, 0, 0), hips=(0, 0, 0), tail1=(0, 0, 0), tail2=(0, 0, 0))),
                     (3, J(ear(.8), squat(15), root_l=(0, .24, -.24), head=(12, 0, 0), neck=(14, 0, 0), jaw=(0, 0, 0), spine=(6, 0, 0), tail1=(-12, 0, 0), tail2=(-10, 0, 0))),
                     (8, J(ear(1.1), legs(lambda n, S, g: ({"a": -48, "b": -14, "c": 44}[n], 22)), root_l=(0, -.28, .10), head=(-24, 0, 0), neck=(-12, 0, 0), jaw=(52, 0, 0), spine=(-8, 0, 0), hips=(8, 0, 0), tail1=(10, 0, 0), tail2=(8, 0, 0))),
                     (12, J(ear(.9), legs(lambda n, S, g: ({"a": -30, "b": -10, "c": 38}[n], 10)), root_l=(0, -.30, .02), head=(14, 0, 0), jaw=(0, 0, 0), neck=(8, 0, 0))),
                     (28, J(ear(0), still, root_l=(0, 0, 0), head=(0, 0, 0), neck=(0, 0, 0), jaw=(5, 0, 0), spine=(0, 0, 0), hips=(0, 0, 0), tail1=(0, 0, 0), tail2=(0, 0, 0)))], overlap=.5)
rig.animation_data.action = bpy.data.actions["crawl"]; sc.frame_end = 20
save_blend("hush.blend")
bpy.ops.object.select_all(action='SELECT')
export_glb(os.path.join(ASSET_DIR, "creatures.glb"), selected=True, extra=dict(export_apply=False, export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_range=False, export_vertex_color='ACTIVE', export_optimize_animation_size=True))
