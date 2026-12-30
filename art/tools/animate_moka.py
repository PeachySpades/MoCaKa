"""Moka's animation library: hand-posed keys on the rig, 30 fps, one Action per clip.

How it is built (and how to change it in Blender)
  * Poses are written in character space: rx = pitch (+ nose down), ry = roll,
    rz = yaw, in degrees, for the LEFT side; the right side is mirrored.
  * Clips hold only key poses and breakdowns.  Overlap comes from shifting whole
    channels in time (ears, wing tips and the tuft arrive late), not from extra keys.
  * Loops carry a Cycles modifier, so you can slide or edit keys and stay cyclic.
  * Open art/blender/moka.blend, pick a clip in the Action Editor, refine it, and
    run export_moka.py to send it to the game.  Re-running this file rebuilds the
    clips from scratch, so do not run it after editing by hand.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_env import *  # noqa
from mathutils import Vector, Matrix, Quaternion, Euler

bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND_DIR, "moka.blend"))
sc = bpy.context.scene; sc.render.fps = 30
rig = bpy.data.objects["MokaRig"]
for a in list(bpy.data.actions): bpy.data.actions.remove(a)
rig.animation_data_clear(); rig.animation_data_create()
REST = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'

LATE = {"ear1": 2, "ear2": 4, "tuft": 3, "f2": 1, "f3a": 1, "f4a": 1, "f5a": 1, "f3b": 2, "f4b": 2, "f5b": 2, "fore": 1, "leg": 2, "foot": 3}


def local_quat(bone, r):
    """character-space rotation -> this bone's local rotation"""
    R = REST[bone]
    q = Euler([math.radians(a) for a in r], 'XYZ').to_matrix()
    return (R.inverted() @ q @ R).to_quaternion()


def local_loc(bone, v):
    return REST[bone].inverted() @ Vector(v)


def expand(pose):
    """'upper': (..) -> upper.L + mirrored upper.R ; 'upper.L' stays one-sided"""
    out = {}
    for k, v in pose.items():
        kind = "r"
        name = k
        if ":" in k: name, kind = k.split(":")
        if name in REST: out[(name, kind)] = v
        else:
            out[(name + ".L", kind)] = v
            out[(name + ".R", kind)] = v if kind == "s" else ((v[0], -v[1], -v[2]) if kind == "r" else (-v[0], v[1], v[2]))
    # one-sided keys win over mirrored ones
    for k, v in pose.items():
        name, kind = (k.split(":") + ["r"])[:2] if ":" in k else (k, "r")
        if name in REST: out[(name, kind)] = v
    return out


def clip(name, length, keys, loop=False, overlap=1.0, base=None):
    act = bpy.data.actions.new(name); act.use_fake_user = True
    rig.animation_data.action = act
    channels = {}
    for frame, pose in keys:
        full = dict(base or {}); full.update(pose)
        for ch, v in expand(full).items(): channels.setdefault(ch, {})[frame] = v
    for (bone, kind), ks in channels.items():
        pb = rig.pose.bones[bone]
        late = LATE.get(bone.split(".")[0], 0) * overlap
        prev = None
        items = sorted(ks.items())
        if loop: items = [(f, v) for f, v in items if f < length]; items.append((items[0][0] + length, items[0][1]))
        for f, v in items:
            t = f + late if (loop or 0 < f < length) else f
            if not loop: t = min(t, length)
            if kind == "r":
                q = local_quat(bone, v)
                if prev and prev.dot(q) < 0: q.negate()
                prev = q.copy(); pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=t, group=bone)
            elif kind == "l":
                pb.location = local_loc(bone, v); pb.keyframe_insert("location", frame=t, group=bone)
            else:
                pb.scale = v; pb.keyframe_insert("scale", frame=t, group=bone)
    for fc in fcurves(act):
        for k in fc.keyframe_points:
            k.interpolation = 'BEZIER'; k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        if loop: fc.modifiers.new('CYCLES')
        fc.update()
    act.use_frame_range = True; act.frame_start = 0; act.frame_end = length; act.use_cyclic = loop
    act["loop"] = loop
    for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    print("clip", name, length, "frames", len(channels), "channels")


def fcurves(act):
    if hasattr(act, "fcurves"):
        try: return list(act.fcurves)
        except Exception: pass
    return [fc for l in act.layers for st in l.strips for bag in st.channelbags for fc in bag.fcurves]


# --- shared shapes -----------------------------------------------------------
CLOSED = (1, 1, 0.10); SMILE = (1.25, 1, 0.16)
FACE = {"mouth:s": CLOSED, "lidU": (-5, 0, 0), "lidD": (0, 0, 0), "eye": (0, 0, 0)}
def face(**k): d = dict(FACE); d.update({a.replace("_s", ":s"): v for a, v in k.items()}); return d

# Wing shapes.  upper ry<0 raises the left arm; rz>0 sweeps the wing back.
def W(up, fore=0, sweep=0, fold=0, cup=0, twist=0):
    """up: arm raise deg; fore: elbow-to-wrist raise relative to arm; fold 0..1; cup: fingertips droop"""
    return {"upper": (twist, -up, sweep + fold * 34), "fore": (0, -fore, -fold * 78),
            "f2": (0, -fore * .3 + cup * .5, fold * 40), "f3a": (0, -fore * .4 + cup, fold * 92), "f3b": (0, cup * 1.2, fold * 14),
            "f4a": (0, -fore * .4 + cup, fold * 58), "f4b": (0, cup * 1.2, fold * 10),
            "f5a": (0, -fore * .4 + cup, fold * 22), "f5b": (0, cup, fold * 6)}
def P(*ds, **k):
    out = {}
    for d in ds: out.update(d)
    out.update(k); return out

def pitch(body, chest=0, head=None, y=0, z=0, roll=0):
    """body pitched forward (belly down), head counter-rotated so the gaze stays level"""
    return {"root:l": (0, y, z), "root": (0, roll, 0), "chest": (chest, 0, 0), "body": (body - chest, 0, 0),
            "head": (-chest * 0.9 if head is None else head, 0, 0)}
LEGS = {"leg": (-52, 0, 0), "foot": (-40, 0, 0)}         # trailing back in flight
EARS = lambda back, out=0: {"ear1": (back, out, 0), "ear2": (back * .7, out * .5, 0)}


# === FLIGHT LOOPS =============================================================
def flap(name, n, amp, body, sweep, squash, ear, down=0.42, foldup=0.5, rise=0.03, cup=9):
    """top -> downstroke -> bottom -> folded upstroke. The body rises on the downstroke."""
    b = lambda dz, dp: pitch(body + dp, body * .35, z=dz)
    clip(name, n, [
        (0,               P(b(-rise * .2, 2),  W(amp, 10, sweep - 6, 0, -cup * .3), LEGS, EARS(ear + 4), FACE)),
        (n * down * .5,   P(b(rise * .7, -3),  W(amp * .08, -8, sweep - 14, 0, -cup), LEGS, EARS(ear + 9), FACE)),
        (n * down,        P(b(rise, -4),       W(-amp * .78, -14, sweep - 10, .06, cup * .2), LEGS, EARS(ear), FACE)),
        (n * (down + (1 - down) * .42), P(b(-rise * .5, 3), W(-amp * .02, -30, sweep + 6, foldup, cup * 1.6), LEGS, EARS(ear - 7), FACE)),
        (n * (down + (1 - down) * .80), P(b(-rise, 4), W(amp * .82, -6, sweep + 2, foldup * .45, cup), LEGS, EARS(ear - 4), FACE)),
    ], loop=True, overlap=n / 16)

flap("hover", 16, 46, 16, 2, 0, 0, down=.45, foldup=.42, rise=.045)
flap("fly_slow", 14, 50, 44, 4, 0, 14, down=.42, foldup=.50, rise=.034)
flap("fly_fast", 9, 58, 66, 12, 0, 30, down=.45, foldup=.58, rise=.024, cup=12)

g = lambda **k: P(pitch(62, 20, z=0), LEGS, EARS(22), FACE, **k)
clip("glide", 60, [
    (0,  P(g(), W(9, 5, 4, .03, -5))),
    (14, P(g(), W(11, 3, 5, .04, -8), {"root": (0, 2.5, 0), "upper.L": (1, -13, 5), "upper.R": (1, 8, -5)})),
    (26, P(g(), W(7, 7, 3, .02, -3), {"root:l": (0, 0, .012)})),
    (43, P(g(), W(10, 4, 5, .05, -7), {"root": (0, -3, 0), "upper.L": (0, -7, 4), "upper.R": (0, 12, -4)})),
], loop=True)

for side, s in (("L", 1), ("R", -1)):        # L = left wing down
    inn, out = ("L", "R") if s > 0 else ("R", "L")
    m = lambda ry, rz, S: (0, -ry if S == "L" else ry, rz if S == "L" else -rz)
    def bk(i_up, o_up, z, lean):
        return P(pitch(56, 18, z=z), LEGS, W(8, 4, 4, .05, -5), EARS(20), FACE,
                 {"upper." + inn: m(i_up, 14, inn), "fore." + inn: m(-6, -20, inn), "f3a." + inn: m(4, 22, inn), "f4a." + inn: m(4, 14, inn),
                  "upper." + out: m(o_up, -6, out), "fore." + out: m(10, 2, out),
                  "head": (-16, -s * 12 * lean, s * 20), "ear1." + out: (26, 0, 0), "chest": (18, 0, s * 7), "body": (38, 0, s * 9)})
    clip("bank_" + side, 28, [(0, bk(-10, 26, 0, 1)), (9, bk(-16, 12, .02, 1.1)), (17, bk(-4, 34, -.012, .9))], loop=True)

d = lambda j, e: P(pitch(84, 30, head=-24, z=j), W(4, -10, 26, .66 + e, 6), {"leg": (-64, 0, 0), "foot": (-52, 0, 0)}, EARS(48 + j * 200), face(lidU=(13, 0, 0), lidD=(-9, 0, 0)))
clip("dive", 10, [(0, d(0, 0)), (3, d(.006, .025)), (5, d(-.004, -.01)), (8, d(.004, .015))], loop=True)

clip("brake", 12, [
    (0, P(pitch(-20, -14, head=16, z=0), W(34, 12, -26, 0, -16, 26), {"leg": (34, 0, 0), "foot": (18, 0, 0)}, EARS(-26), face(lidU=(-9, 0, 0)))),
    (5, P(pitch(-26, -18, head=20, z=.03), W(-8, -8, -40, .04, -22, 30), {"leg": (42, 0, 0), "foot": (26, 0, 0)}, EARS(-14), face(lidU=(-9, 0, 0)))),
    (9, P(pitch(-18, -12, head=14, z=-.01), W(22, -14, -14, .32, 8, 14), {"leg": (30, 0, 0), "foot": (14, 0, 0)}, EARS(-30), face(lidU=(-9, 0, 0)))),
], loop=True)

# === AT REST ==================================================================
# Wrapped like a cloak. Shared by hang (the game turns Moka upside down) and perch.
WRAP = {"upper": (0, 62, 24), "fore": (0, 14, -128), "f2": (0, 0, 40), "f3a": (0, 6, 128), "f3b": (0, 0, 22), "f4a": (0, 6, 108), "f4b": (0, 0, 14), "f5a": (0, 6, 84), "f5b": (0, 0, 8)}
FOLD = {"upper": (0, 58, 40), "fore": (0, 12, -136), "f2": (0, 0, 40), "f3a": (0, 0, 140), "f3b": (0, 0, 22), "f4a": (0, 0, 122), "f4b": (0, 0, 14), "f5a": (0, 0, 100), "f5b": (0, 0, 8)}
hg = lambda br, sw, lid, hd, **k: P({"root:l": (0, 0, .004 * br), "root": (1.2 * sw, sw, 0), "chest": (-2 * br, 0, 0), "chest:s": (1 + .025 * br, 1 + .03 * br, 1), "body": (2 * br, 0, 0), "head": hd},
                                    WRAP, {"leg": (0, 0, 0), "foot": (0, 0, 0)}, EARS(6), face(lidU=(lid - 14 if lid < 40 else lid, 0, 0), lidD=(-lid * .22, 0, 0)), **k)
clip("hang", 120, [
    (0,  hg(0, -1.6, 26, (10, 0, 0))), (22, hg(1, .4, 24, (8, 0, 0))), (46, hg(0, 1.7, 30, (12, 0, 4))),
    (52, hg(.3, 1.6, 8, (4, -8, 16), **{"ear1.L": (-16, 0, 0), "ear2.L": (-14, 0, 0)})), (74, hg(1, .2, 10, (4, -7, 17))),
    (80, hg(.6, -.3, 56, (6, -3, 8))), (84, hg(.4, -.6, 14, (8, 0, 1))), (100, hg(0, -1.5, 24, (10, 0, 0))),
], loop=True)

pc = lambda br, lid, hd, ex=0, **k: P({"root:l": (0, 0, -.012 + .004 * br), "root": (0, 0, 0), "chest": (6 - 2 * br, 0, 0), "chest:s": (1 + .02 * br, 1 + .03 * br, 1 + .012 * br), "body": (2 - br, 0, 0), "head": hd},
                                     FOLD, {"leg": (-4, 0, 0), "foot": (0, 0, 0)}, EARS(-2 + ex), face(lidU=(lid - 10 if lid < 40 else lid, 0, 0)), **k)
clip("perch", 120, [
    (0,  pc(0, 5, (-4, 0, 0))), (18, pc(1, 4, (-5, 0, 0))), (38, pc(0, 6, (-3, 0, 0))),
    (43, pc(.2, 60, (1, 3, -8))), (47, pc(.4, -4, (-7, 9, -24), -8, **{"ear1.R": (-14, 0, 0)})), (70, pc(1, 0, (-7, 10, -26), -8)),
    (76, pc(.6, 60, (0, 0, 2))), (80, pc(.4, -4, (-8, -8, 24), -8, **{"ear1.L": (-16, 0, 0)})), (98, pc(0, 2, (-7, -8, 22), -6)), (109, pc(.3, 14, (-2, -2, 4))),
], loop=True)

# === ACTIONS (full body) =====================================================
clip("takeoff", 17, [
    (0,  P(pitch(6, 4), FOLD, {"leg": (-4, 0, 0), "foot": (0, 0, 0)}, EARS(0), FACE)),
    (4,  P(pitch(24, 16, head=-20, z=-.085), W(-6, -12, 26, .80, 0), {"leg": (30, 0, 0), "foot": (-26, 0, 0), "chest:s": (1.07, 1.06, .90)}, EARS(20), face(lidU=(16, 0, 0)))),   # anticipation: crouch
    (7,  P(pitch(-4, -6, head=4, z=.05), W(74, 14, -6, .10, -6), {"leg": (-16, 0, 0), "foot": (-58, 0, 0), "chest:s": (.94, .95, 1.08)}, EARS(34), face(lidU=(-9, 0, 0)))),      # stretch
    (11, P(pitch(26, 8, z=.09), W(-52, -20, -12, .04, -12), LEGS, {"chest:s": (1, 1, 1)}, EARS(6), FACE)),
    (17, P(pitch(38, 13, z=0), W(46, 4, 4, .14, 4), LEGS, EARS(10), FACE)),
], overlap=.6)

clip("land", 22, [
    (0,  P(pitch(30, 10), W(24, 6, 0, .05, -6), LEGS, EARS(10), FACE)),
    (4,  P(pitch(-22, -14, head=16, z=.03), W(48, 14, -26, 0, -18, 24), {"leg": (36, 0, 0), "foot": (20, 0, 0)}, EARS(-24), face(lidU=(-9, 0, 0)))),   # reach with the feet
    (8,  P(pitch(18, 14, head=-8, z=-.095), W(6, -12, 8, .36, 10), {"leg": (22, 0, 0), "foot": (-20, 0, 0), "chest:s": (1.09, 1.07, .87)}, EARS(28), face(lidU=(38, 0, 0)))),    # squash
    (13, P(pitch(0, -3, head=-3, z=.012), W(-14, 4, 26, .74, 0), {"leg": (-6, 0, 0), "foot": (4, 0, 0), "chest:s": (.97, .97, 1.04)}, EARS(-14), face(lidU=(0, 0, 0)))),
    (22, P(pitch(8, 6, head=-4, z=-.012), FOLD, {"leg": (-4, 0, 0), "foot": (0, 0, 0), "chest:s": (1, 1, 1)}, EARS(-2), face(lidU=(5, 0, 0)))),
], overlap=.7)

clip("hang_grab", 24, [
    (0,  P(pitch(10, 4), W(30, 8, 0, .1, 0), LEGS, EARS(8), FACE)),
    (4,  P(pitch(-14, -10, head=10, z=-.05), W(56, 10, -12, .08, -10), {"leg": (14, 0, 0), "foot": (30, 0, 0), "body:s": (1, 1, 1.10)}, EARS(-20), face(lidU=(-9, 0, 0)))),
    (9,  P({"root:l": (0, 0, .05), "root": (17, 0, 0), "chest": (6, 0, 0), "body": (4, 0, 0), "head": (14, 0, 0), "body:s": (1, 1, .95)}, W(10, -14, 20, .62, 8), {"leg": (0, 0, 0), "foot": (0, 0, 0)}, EARS(26), face(lidU=(20, 0, 0)))),
    (15, P({"root:l": (0, 0, -.012), "root": (-9, 0, 0), "chest": (0, 0, 0), "body": (0, 0, 0), "head": (4, 0, 0), "body:s": (1, 1, 1.02)}, WRAP, EARS(-6), face(lidU=(6, 0, 0)))),
    (24, P({"root:l": (0, 0, 0), "root": (-1.5, -1.6, 0), "chest": (0, 0, 0), "body": (0, 0, 0), "head": (10, 0, 0), "body:s": (1, 1, 1)}, WRAP, EARS(6), face(lidU=(26, 0, 0), lidD=(-6, 0, 0)))),
], overlap=.7)

clip("hit", 24, [
    (0,  P(pitch(40, 14), W(20, 0, 4, .1, 0), LEGS, EARS(10), FACE)),
    (2,  P(pitch(-38, -26, head=36, z=.02, y=.09), W(38, 24, -44, .22, -26), {"leg": (62, 0, 0), "foot": (30, 0, 0), "chest:s": (1.10, .86, 1.04)}, EARS(-50), face(lidU=(62, 0, 0), lidD=(-34, 0, 0), mouth_s=(1.1, 1, .85)))),
    (8,  P(pitch(-22, -12, head=-16, z=-.05, y=.05, roll=17), W(58, -16, -10, .42, 14), {"leg": (30, 0, 0), "foot": (0, 0, 0), "chest:s": (1, 1, 1)}, EARS(26), face(lidU=(48, 0, 0), lidD=(-22, 0, 0), mouth_s=(1.2, 1, .4)))),
    (14, P(pitch(20, 8, head=6, z=-.03, roll=-9), W(-34, -10, 0, .10, 0), LEGS, EARS(-12), face(lidU=(58, 0, 0)))),
    (24, P(pitch(40, 14), W(20, 0, 4, .1, 0), LEGS, EARS(10), FACE)),
], overlap=.6)

clip("celebrate", 40, [
    (0,  P(pitch(36, 12), W(20, 0, 4, .1, 0), LEGS, EARS(10), FACE)),
    (6,  P(pitch(34, 20, head=-8, z=-.08), W(-46, -14, 12, .42, 8), {"leg": (10, 0, 0), "foot": (0, 0, 0)}, EARS(24), face(lidU=(46, 0, 0), lidD=(-26, 0, 0), mouth_s=SMILE))),          # gather
    (12, P(pitch(-10, -12, head=-10, z=.10), W(70, 18, -12, 0, -12), {"leg": (-20, 0, 0), "foot": (-50, 0, 0)}, EARS(-22), face(lidU=(40, 0, 0), lidD=(-34, 0, 0), mouth_s=(1.35, 1, .95)))),
    (18, P(pitch(-6, -8, head=-6, z=.12), {"root": (0, 0, 170)}, W(24, -10, 24, .74, 6), LEGS, EARS(16), face(lidU=(40, 0, 0), lidD=(-34, 0, 0), mouth_s=(1.35, 1, .95)))),              # spin, wings in
    (24, P(pitch(-8, -10, head=-8, z=.09), {"root": (0, 0, 340)}, W(62, 16, -14, .05, -10), {"leg": (10, 0, 0), "foot": (0, 0, 0)}, EARS(-16), face(lidU=(40, 0, 0), lidD=(-34, 0, 0), mouth_s=(1.35, 1, .9)))),
    (30, P(pitch(20, 6, z=.03), {"root": (0, 0, 362)}, W(-30, -16, -8, .05, 0), LEGS, EARS(6), face(lidU=(24, 0, 0), lidD=(-18, 0, 0), mouth_s=SMILE))),
    (40, P(pitch(36, 12), {"root": (0, 0, 360)}, W(20, 0, 4, .1, 0), LEGS, EARS(10), FACE)),
], overlap=.7)

# === OVERLAYS (added on top of whatever the body is doing; first key = neutral) =
Z = {"head": (0, 0, 0), "head:l": (0, 0, 0), "head:s": (1, 1, 1), "chest": (0, 0, 0), "chest:s": (1, 1, 1), "ear1": (0, 0, 0), "ear2": (0, 0, 0), "tuft": (0, 0, 0), "mouth:s": CLOSED, "lidU": (0, 0, 0), "lidD": (0, 0, 0)}
z = lambda **k: P(Z, {a.replace("_s", ":s").replace("_l", ":l"): v for a, v in k.items()})
clip("squeak", 12, [
    (0, z()), (2, z(head=(9, 0, 0), chest_s=(1.05, 1.05, .97), ear1=(16, 0, 0), ear2=(12, 0, 0), lidU=(18, 0, 0))),
    (4, z(head=(-13, 0, 0), head_l=(0, -.026, .006), chest_s=(.96, .96, 1.04), ear1=(-24, 8, 0), ear2=(-18, 4, 0), mouth_s=(1.05, 1, 1.05), lidU=(-7, 0, 0))),
    (7, z(head=(-9, 0, 0), head_l=(0, -.014, 0), ear1=(-18, 5, 0), ear2=(-10, 0, 0), mouth_s=(.9, 1, .6))), (12, z())], overlap=.4)
clip("call", 30, [
    (0, z()), (5, z(head=(15, 0, 0), head_l=(0, .018, -.01), chest=(-6, 0, 0), chest_s=(1.12, 1.13, .98), ear1=(24, 0, 0), ear2=(18, 0, 0), lidU=(46, 0, 0), lidD=(-16, 0, 0))),
    (9, z(head=(-24, 0, 0), head_l=(0, -.04, .012), head_s=(1.02, 1.05, 1.02), chest=(8, 0, 0), chest_s=(.93, .92, 1.06), ear1=(-32, 12, 0), ear2=(-26, 6, 0), mouth_s=(1.35, 1.1, 1.55), lidU=(34, 0, 0), lidD=(-26, 0, 0))),
    (19, z(head=(-20, 0, 0), head_l=(0, -.034, .008), chest=(5, 0, 0), chest_s=(.95, .95, 1.03), ear1=(-26, 10, 0), ear2=(-22, 5, 0), mouth_s=(1.25, 1.05, 1.3), lidU=(30, 0, 0), lidD=(-22, 0, 0))),
    (24, z(head=(4, 0, 0), ear1=(8, 0, 0), ear2=(8, 0, 0), mouth_s=(1, 1, .3), lidU=(52, 0, 0))), (30, z())], overlap=.5)
clip("bite", 14, [
    (0, z()), (3, z(head=(-22, 0, 0), head_l=(0, .035, .012), ear1=(20, 0, 0), ear2=(14, 0, 0), mouth_s=(1.6, 1.2, 1.9), lidU=(-8, 0, 0))),
    (5, z(head=(17, 0, 0), head_l=(0, -.085, -.01), head_s=(1.04, .95, 1.04), ear1=(38, 0, 0), ear2=(30, 0, 0), mouth_s=(1.2, 1.1, .12), lidU=(52, 0, 0), lidD=(-24, 0, 0))),
    (8, z(head=(6, 0, 0), head_l=(0, -.05, 0), mouth_s=(1.15, 1, .5), lidU=(42, 0, 0), lidD=(-18, 0, 0))), (10, z(head=(9, 0, 0), head_l=(0, -.02, 0), mouth_s=(1.2, 1, .10), lidU=(24, 0, 0))), (14, z())], overlap=.4)
clip("surprise", 26, [
    (0, z()), (3, z(head=(8, 0, 0), chest_s=(1.05, 1.05, .94), ear1=(26, 0, 0), ear2=(20, 0, 0), lidU=(56, 0, 0))),
    (6, z(head=(-10, 0, 0), head_l=(0, .03, .03), chest_s=(.95, .95, 1.06), ear1=(-34, 6, 0), ear2=(-26, 0, 0), tuft=(-30, 0, 0), mouth_s=(.75, 1, .75), lidU=(-14, 0, 0), lidD=(12, 0, 0))),
    (17, z(head=(-7, 0, 5), head_l=(0, .022, .018), ear1=(-28, 6, 0), ear2=(-20, 0, 0), tuft=(-18, 0, 0), mouth_s=(.7, 1, .5), lidU=(-12, 0, 0), lidD=(10, 0, 0))), (26, z())], overlap=.5)

rig.animation_data.action = bpy.data.actions["hover"]
sc.frame_start, sc.frame_end = 0, 16
save_blend("moka.blend")
exec(compile(open(os.path.join(HERE, "export_moka.py")).read(), "export_moka.py", "exec"))
