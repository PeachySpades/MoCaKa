# Moka's animation library: pose helpers, a wing-beat engine, secondary motion, and fast baking to actions.
# Every clip is a function frame -> pose; poses are built from rotations about readable rest-space axes.
import bpy, math
import numpy as np
from mathutils import Quaternion, Vector, Matrix
from bpy_extras import anim_utils

FPS = 30
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
FWD, BACK, UP, DOWN = Vector((0, -1, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((0, 0, -1))

def ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))) if b != a else float(x >= a); return t * t * (3 - 2 * t)
def ease(t): t = min(1, max(0, t)); return t * t * (3 - 2 * t)
def ease_out(t): t = min(1, max(0, t)); return 1 - (1 - t) ** 3
def ease_in(t): t = min(1, max(0, t)); return t ** 3
def back_out(t, k=1.7): t = min(1, max(0, t)) - 1; return 1 + (k + 1) * t ** 3 + k * t ** 2
def lerp(a, b, t): return a + (b - a) * t
def wave(t, period, phase=0.0): return math.sin(2 * math.pi * (t / period + phase))

class Rig:
    def __init__(self, ob):
        self.ob = ob; self.rest = {}; self.restinv = {}
        for b in ob.data.bones:
            m = b.matrix_local.to_3x3(); self.rest[b.name] = m.to_quaternion(); self.restinv[b.name] = m.to_quaternion().inverted()
        self.deform = [b.name for b in ob.data.bones if b.use_deform]

    def q(self, bone, axis, deg):
        """rotation about an axis given in rest (armature) space, as the bone's local rotation"""
        qa = Quaternion(Vector(axis).normalized(), math.radians(deg))
        return self.restinv[bone] @ qa @ self.rest[bone]

    def loc(self, bone, v):
        return self.restinv[bone] @ Vector(v)

class Pose(dict):
    """bone -> [quaternion, location]; rotations compose in the order they are added"""
    def rot(self, rig, bone, axis, deg):
        if abs(deg) < 1e-6 or bone not in rig.rest: return self
        e = self.setdefault(bone, [Quaternion(), Vector()])
        e[0] = e[0] @ rig.q(bone, axis, deg); return self
    def move(self, rig, bone, v):
        e = self.setdefault(bone, [Quaternion(), Vector()]); e[1] = e[1] + rig.loc(bone, v); return self
    def mix(self, other, w):
        """add another pose's rotations, weighted (slerp from identity)"""
        if w <= 0: return self
        for b, (q, l) in other.items():
            e = self.setdefault(b, [Quaternion(), Vector()])
            e[0] = e[0] @ Quaternion().slerp(q, w); e[1] = e[1] + l * w
        return self

def blend_poses(a, b, t):
    out = Pose()
    for k in set(a) | set(b):
        qa, la = a.get(k, [Quaternion(), Vector()]); qb, lb = b.get(k, [Quaternion(), Vector()])
        out[k] = [qa.slerp(qb, t), la.lerp(lb, t)]
    return out

# ---------------------------------------------------------------- wings
SIDES = (("L", 1), ("R", -1))
JAW_MAX = 22.0
FOLD = dict(down=86, back=4, roll=10, elbow=130, fore_up=30, f4=125, f5=108, fdroop=-40)   # tight roost fold (fold_t3 variant 5)

def wing_pose(P, R, S, s, raise_=0.0, sweep=0.0, twist=0.0, elbow=0.0, wrist=0.0, spread=0.0, droop=0.0, thumb=0.0, fold=0.0, cup=0.0, sym=0.0):
    """raise_: shoulder elevation (deg, + up). sweep: + forward. twist: + leading edge down.
    elbow/wrist: + fold back. spread: + fingers fan apart. droop: fingertips down. fold: 0..1 full roost fold. cup: fingers curl down."""
    up_axis = Vector((0, -s, 0)); fwd_axis = Vector((0, 0, -s))
    P.rot(R, "upper." + S, up_axis, raise_ * (1 - fold) - FOLD["down"] * fold)
    P.rot(R, "upper." + S, fwd_axis, sweep * (1 - fold) - FOLD["back"] * fold)
    # pitch roll: a mirrored rotation about X is the same rotation, so a symmetric pose uses +X on both sides.
    # sym=1 (inverted roost clips) does that; sym=0 keeps the original per-side axis the shipped clips were tuned on.
    rx = Vector((math.copysign(1.0, sym), 0, 0)) if sym else Vector((s, 0, 0))
    P.rot(R, "upper." + S, rx, FOLD["roll"] * fold)
    P.rot(R, "upper." + S, rx, twist)
    # elbow: forearm folds back towards the body (around the vertical)
    P.rot(R, "fore." + S, fwd_axis, -elbow * (1 - fold) + FOLD["elbow"] * fold)
    P.rot(R, "fore." + S, up_axis, FOLD["fore_up"] * fold)
    # fingers: wrist fold folds all fingers back along the forearm
    for f, fan, fz in (("f2", -1.0, FOLD.get("f2", 150)), ("f3a", -.4, FOLD.get("f3", 137)), ("f4a", .3, FOLD.get("f4", 101)), ("f5a", 1.0, FOLD.get("f5", 66))):
        P.rot(R, f + "." + S, fwd_axis, -wrist * (1 - fold) - fz * fold + fan * spread)
        P.rot(R, f + "." + S, up_axis, -droop * (1 - fold) * (.6 if f == "f2" else 1) - FOLD.get("fdroop", 10) * fold - cup * .4)
    for f in ("f3b", "f4b", "f5b"):
        P.rot(R, f + "." + S, up_axis, -droop * .9 * (1 - fold) - cup)
        P.rot(R, f + "." + S, fwd_axis, -12 * fold)
    P.rot(R, "thumb." + S, up_axis, thumb + 20 * fold)
    return P

def beat(p, down=0.55):
    """beat shape for phase p in [0,1): returns (elev -1..1 [1 = top], fold 0..1 [upstroke], speed sign)"""
    p = p % 1.0
    if p < down:   # downstroke: slow start, fast through the middle
        t = p / down; e = math.cos(math.pi * ease(t ** 1.15)); f = 0.0
    else:
        t = (p - down) / (1 - down); e = -math.cos(math.pi * ease(t)); f = math.sin(math.pi * t) ** 1.2
    return e, f

def flap(P, R, frame, period, amp_up=48, amp_down=38, sweep_amp=14, fold_amp=1.0, twist_amp=14, base_raise=8,
         asym=(1.0, 1.06, .95), side_lag=1.0, droop=6, spread=4, cup=10):
    """Bat wing beat, shoulder leading, elbow/wrist/fingertips trailing; left and right never exact mirrors."""
    for S, s in SIDES:
        lag0 = 0.0 if s > 0 else side_lag
        nbeat = int(math.floor((frame - lag0) / period))
        a = asym[nbeat % len(asym)] * (1.0 if s > 0 else asym[(nbeat + 1) % len(asym)] / asym[nbeat % len(asym)] * .98)
        def ph(delay): return ((frame - lag0 - delay) / period)
        e0, f0 = beat(ph(0)); e1, f1 = beat(ph(1)); e2, f2 = beat(ph(2)); e3, f3 = beat(ph(3))
        raise_ = base_raise + (amp_up if e0 > 0 else amp_down) * e0 * a
        sweep = sweep_amp * math.sin(2 * math.pi * ph(0) + .5) * a
        twist = twist_amp * (-e0 * .3 + (1 if ph(0) % 1 < .55 else -1) * .7) * a
        elbow = 34 * f1 * fold_amp * a
        wrist = 58 * f2 * fold_amp * a
        tipdroop = droop + 16 * f3 * fold_amp - 10 * max(0, -e3) + 8 * max(0, e3)
        wing_pose(P, R, S, s, raise_=raise_, sweep=sweep, twist=twist, elbow=elbow, wrist=wrist,
                  spread=spread * (1 - f2), droop=tipdroop, cup=cup * (1 - f3) * (.5 + .5 * max(0, -e3)), thumb=-6 * f2)
    # body rises on the downstroke and sinks on the upstroke (half a beat later than the shoulders)
    e, _ = beat((frame - 2) / period)
    return -e

# ---------------------------------------------------------------- secondary motion (springs)
class Spring:
    def __init__(self, k=0.30, d=0.55): self.k, self.d, self.x, self.v = k, d, 0.0, 0.0
    def step(self, target):
        self.v = self.v * (1 - self.d) + (target - self.x) * self.k; self.x += self.v; return self.x

def ears(P, R, look_pitch, look_yaw, flat=0.0, perk=0.0, droop=0.0, spread=0.0, t=0.0, flick=None, asym=0.0):
    """look_pitch/yaw: lagged head motion in degrees (ears trail it). flat: ears laid back (0..1). perk: forward."""
    for S, s in SIDES:
        k = 1.0 + (asym if s > 0 else -asym)
        back = (-look_pitch * .9 + 55 * flat - 18 * perk + 30 * droop) * k
        side = (look_yaw * .6 * s + 22 * spread + 14 * flat + 10 * droop) * k
        for j, (b, w) in enumerate((("ear1.", .45), ("ear2.", .35), ("ear3.", .30))):
            P.rot(R, b + S, Vector((-1, 0, 0)), back * w)                # + tip falls back
            P.rot(R, b + S, Vector((0, -1, 0)), -side * w * s)           # tip swings out
            if flick and j == 2: P.rot(R, b + S, Vector((-1, 0, 0)), flick(S))
    return P

# ---------------------------------------------------------------- face
def face(P, R, lidU=0.0, lidD=0.0, blink=0.0, brow=0.0, jaw=0.0, cheek=0.0, look=(0, 0), squint=0.0, asym=0.0):
    """lidU: + closes the upper lid (deg); blink 0..1 closes both; brow + raises; jaw + opens (deg); look (yaw, pitch) degrees."""
    for S, s in SIDES:
        k = 1.0 + (asym if s > 0 else -asym)
        P.rot(R, "lidU." + S, Vector((1, 0, 0)), (lidU * k + 58 * blink + 16 * squint))       # + rolls the upper lid down over the eye
        P.rot(R, "lidD." + S, Vector((1, 0, 0)), -(lidD + 20 * blink + 10 * squint))        # + raises the lower lid
        P.move(R, "brow." + S, (0, 0, .006 * brow * k))
        P.rot(R, "brow." + S, Vector((0, -1, 0)), -12 * brow * s * .5)
        P.move(R, "cheek." + S, (.003 * s * cheek, -.002 * cheek, .004 * cheek))
        P.rot(R, "eye." + S, Vector((0, 0, 1)), look[0]); P.rot(R, "eye." + S, Vector((1, 0, 0)), look[1])
    jaw = JAW_MAX * math.tanh(jaw / JAW_MAX) if jaw > 0 else jaw          # soft limit: wide gapes stretched the chin
    P.rot(R, "mouth", Vector((1, 0, 0)), jaw)
    P.rot(R, "head", Vector((1, 0, 0)), -.25 * jaw)                         # head tips back a little to share the gape
    return P

# ---------------------------------------------------------------- baking
def bake(rig_ob, name, frames, fn, loop=False):
    """fn(frame) -> Pose. Writes one key per frame per animated deform bone; loops repeat frame 0 at the end."""
    R = Rig(rig_ob)
    act = bpy.data.actions.get(name)
    if act: bpy.data.actions.remove(act)
    act = bpy.data.actions.new(name); act.use_fake_user = True
    slot = act.slots.new(id_type='OBJECT', name=rig_ob.name)
    if rig_ob.animation_data is None: rig_ob.animation_data_create()
    rig_ob.animation_data.action = act; rig_ob.animation_data.action_slot = slot
    cb = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    n = frames + (1 if loop else 0)
    data = {b: (np.zeros((n, 4)), np.zeros((n, 3))) for b in R.deform}
    for i in range(n):
        f = i if i < frames else 0
        P = fn(f)
        for b in R.deform:
            q, l = P.get(b, (Quaternion(), Vector()))
            data[b][0][i] = (q.w, q.x, q.y, q.z); data[b][1][i] = tuple(l)
    for b in R.deform:
        qs, ls = data[b]
        # keep quaternion signs continuous
        for i in range(1, n):
            if np.dot(qs[i], qs[i - 1]) < 0: qs[i] = -qs[i]
        anim_q = np.abs(qs - np.array([1, 0, 0, 0])).max() > 1e-5; anim_l = np.abs(ls).max() > 1e-6
        for path, arr, cnt, need in (('rotation_quaternion', qs, 4, True), ('location', ls, 3, anim_l)):
            if not need: continue
            for c in range(cnt):
                fc = cb.fcurves.new(f'pose.bones["{b}"].{path}', index=c, group_name=b)
                fc.keyframe_points.add(n)
                co = np.zeros(n * 2); co[0::2] = np.arange(n); co[1::2] = arr[:, c]
                fc.keyframe_points.foreach_set("co", co)
                fc.keyframe_points.foreach_set("interpolation", [2] * n)   # LINEAR
                fc.update()
    act.frame_range = (0, n - 1)
    act["loop"] = bool(loop)
    return act

def apply_pose(rig_ob, P):
    """set a pose directly (for previews)"""
    rig_ob.animation_data_clear() if rig_ob.animation_data else None
    for pb in rig_ob.pose.bones:
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Quaternion(); pb.location = Vector()
    for b, (q, l) in P.items():
        if b in rig_ob.pose.bones: rig_ob.pose.bones[b].rotation_quaternion = q; rig_ob.pose.bones[b].location = l
