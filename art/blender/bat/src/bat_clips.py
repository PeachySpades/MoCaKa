# Moka's clip library. Each clip is a function of the frame that returns motion channels; compose() turns
# channels into a pose, adding overlap (ears 3 frames late, crest and ruff 2) and follow-through (overshoot
# from the lagged velocity). Wings use the beat engine in bat_anim plus per-side offsets.
import math
from mathutils import Vector
import bat_anim as A
from bat_anim import ss, ease, ease_out, ease_in, back_out, lerp, wave, SIDES

X, Y, Z = A.X, A.Y, A.Z
HANG_LIFT = 0.106                     # root offset so the soles sit 0.37 above the origin when inverted
WKEYS = ("raise_", "sweep", "twist", "elbow", "wrist", "spread", "droop", "cup", "fold", "thumb")

def env(f, keys):
    """piecewise smooth envelope: keys = [(frame, value), ...] eased between keys"""
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys[:-1], keys[1:]):
        if f <= f1: return lerp(v0, v1, ease((f - f0) / max(1e-6, f1 - f0)))
    return keys[-1][1]

def envo(f, keys, k=1.4):
    """like env but overshoots into each key (snappier poses)"""
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys[:-1], keys[1:]):
        if f <= f1: return lerp(v0, v1, back_out((f - f0) / max(1e-6, f1 - f0), k))
    return keys[-1][1]

# ---------------------------------------------------------------- compose channels into a pose
def compose(R, fn, f, frames, loop):
    def at(ff):
        if loop: ff = ff % frames
        else: ff = max(0, ff)
        return fn(ff)
    c = at(f); c3 = at(f - 3); c6 = at(f - 6); c2 = at(f - 2)
    g = lambda d, k, dv=0.0: d.get(k, dv)
    P = A.Pose()
    # root: inversion for hang/perch, then position and attitude
    inv = g(c, "inv")
    if inv: P.rot(R, "root", Y, 180 * inv); P.move(R, "root", (0, 0, HANG_LIFT * inv))
    P.move(R, "root", (g(c, "side"), -g(c, "fwd"), g(c, "lift")))
    if g(c, "flipx"): P.rot(R, "root", X, g(c, "flipx"))
    P.rot(R, "root", Z, g(c, "yaw")); P.rot(R, "root", X, g(c, "pitch")); P.rot(R, "root", Y, g(c, "roll"))
    if g(c, "spin"): P.rot(R, "root", Vector((0, -1, 0)), g(c, "spin"))
    # spine
    P.rot(R, "body", X, g(c, "curl") * .5); P.rot(R, "chest", X, g(c, "curl") * .5 + g(c, "chest"))
    P.rot(R, "chest", Z, g(c, "twist") * .5); P.rot(R, "body", Z, g(c, "twist") * .5)
    P.rot(R, "head", X, g(c, "head_p")); P.rot(R, "head", Z, g(c, "head_y")); P.rot(R, "head", Vector((0, -1, 0)), g(c, "head_r"))
    # overlap: ruff 2 frames late, crest 3
    P.rot(R, "ruff", X, (g(c2, "curl") + g(c2, "chest")) * .35 + (g(c2, "pitch") - g(c, "pitch")) * .6 + g(c, "ruff"))
    P.rot(R, "tuft", X, (g(c3, "head_p") - g(c, "head_p")) * .8 + (g(c3, "pitch") - g(c, "pitch")) * .5 - g(c, "lift_v") * 0)
    # legs and feet
    for S, s in SIDES:
        P.rot(R, "leg." + S, X, g(c, "legs") + g(c, "leg_" + S)); P.rot(R, "leg." + S, Vector((0, -1, 0)), g(c, "leg_out") * s)
        P.rot(R, "foot." + S, X, g(c, "toes") + g(c, "toe_" + S))
    # face
    A.face(P, R, lidU=g(c, "lidU"), lidD=g(c, "lidD"), blink=g(c, "blink"), brow=g(c, "brow"), jaw=g(c, "jaw"),
           cheek=g(c, "cheek"), look=(g(c, "look_y"), g(c, "look_p")), squint=g(c, "squint"), asym=g(c, "face_asym", .12))
    # ears: trail the head and body by 3 frames, overshoot with the lagged velocity
    dp = (g(c3, "head_p") + g(c3, "pitch")) - (g(c, "head_p") + g(c, "pitch"))
    vp = (g(c3, "head_p") + g(c3, "pitch")) - (g(c6, "head_p") + g(c6, "pitch"))
    dy = (g(c3, "head_y") + g(c3, "yaw") + g(c3, "roll") * .5) - (g(c, "head_y") + g(c, "yaw") + g(c, "roll") * .5)
    dl = (g(c3, "lift") - g(c, "lift")) * 260 + (g(c3, "fwd") - g(c, "fwd")) * 160
    A.ears(P, R, look_pitch=-(dp * .9 + vp * .5) + dl, look_yaw=dy * .8, flat=g(c, "ear_flat"), perk=g(c, "ear_perk"),
           droop=g(c, "ear_droop"), spread=g(c, "ear_spread"), asym=g(c, "ear_asym", .08),
           flick=(lambda S: g(c, "flick_" + S)))
    # wings: beat engine first (if any), then explicit per-side offsets
    fl = c.get("flap")
    bob = 0.0
    if fl:
        bob = A.flap(P, R, fl.get("t", f), fl["period"], **{k: v for k, v in fl.items() if k not in ("period", "t", "bob")})
        P.move(R, "root", (0, 0, bob * fl.get("bob", .012)))
    for S, s in SIDES:
        w = {k: g(c, k) + g(c, k + "_" + S) for k in WKEYS}
        if any(abs(v) > 1e-6 for v in w.values()):
            A.wing_pose(P, R, S, s, sym=g(c, "fold_sym"), **w)
    return P

def make(R, fn, frames, loop):
    return lambda f: compose(R, fn, f, frames, loop)

# ---------------------------------------------------------------- shared bits
def breathe(f, period=45, a=1.0): return {"chest": 1.8 * a * wave(f, period), "lift": .002 * a * wave(f, period)}
def blink_at(f, frames_list, dur=5):
    b = 0.0
    for b0 in frames_list:
        x = (f - b0) / dur
        if 0 <= x <= 1: b = max(b, math.sin(math.pi * x) ** .7)
    return b

def flight(speed=0.5):
    """attitude of normal flight: nose a little down, legs trailing, ears swept with speed"""
    return {"pitch": 6 + 16 * speed, "head_p": -(4 + 12 * speed), "legs": 35 + 35 * speed, "toes": 25, "ear_flat": .1 + .45 * speed}

def merge(*ds):
    out = {}
    for d in ds:
        for k, v in d.items():
            if isinstance(v, dict): out[k] = v
            else: out[k] = out.get(k, 0) + v
    return out

# ---------------------------------------------------------------- the clips
def clips():
    C = {}
    # ---- flight loops -----------------------------------------------------
    def hover(f):
        return merge({"pitch": -14, "head_p": 12, "legs": 6, "toes": 18, "ear_perk": .25, "lidU": 0,
                      "head_y": 6 * wave(f, 27, .1), "head_r": 3 * wave(f, 27, .35), "blink": blink_at(f, [16]),
                      "flap": dict(period=9, amp_up=56, amp_down=44, sweep_amp=24, fold_amp=1.0, twist_amp=16, base_raise=10, asym=(1.0, 1.07, .94), bob=.016, droop=6, cup=12)})
    C["hover"] = (27, True, hover)

    def fly_slow(f):
        return merge(flight(.45), {"head_y": 4 * wave(f, 30, .2), "blink": blink_at(f, [22]),
                                   "flap": dict(period=10, amp_up=50, amp_down=40, sweep_amp=12, base_raise=8, asym=(1.0, 1.05, .95), bob=.013)})
    C["fly_slow"] = (30, True, fly_slow)

    def fly_fast(f):
        return merge(flight(1.0), {"curl": -4, "squint": .3,
                                   "flap": dict(period=7, amp_up=42, amp_down=36, sweep_amp=8, fold_amp=1.25, twist_amp=12, base_raise=4, asym=(1.0, 1.06, .96, 1.03), bob=.009, droop=4)})
    C["fly_fast"] = (28, True, fly_fast)

    def glide(f):
        sway = wave(f, 60)
        d = merge(flight(.6), {"roll": 3 * sway, "head_r": -2 * sway, "head_y": 3 * wave(f, 60, .3), "blink": blink_at(f, [40]),
                               "raise_": 7, "droop": 10, "cup": 10, "spread": 2, "sweep": -4, "elbow": 4, "wrist": 6})
        for S, s in SIDES:   # small asymmetric trim corrections at the wingtips, the membrane catching air
            d["droop_" + S] = 3 * wave(f, 30, .0 if s > 0 else .37) + 1.5 * wave(f, 20, .2 * s)
            d["raise__" + S] = 1.5 * wave(f, 60, .25 if s > 0 else .6)
        return d
    C["glide"] = (60, True, glide)

    def dive(f):
        d = merge(flight(1.0), {"pitch": 52, "head_p": -30, "curl": -6, "ear_flat": 1.0, "legs": 75, "squint": .45,
                                "raise_": 22, "sweep": -26, "elbow": 42, "wrist": 66, "droop": 8, "twist": 8})
        for S, s in SIDES:
            d["droop_" + S] = 4 * wave(f, 10, 0 if s > 0 else .3); d["raise__" + S] = 2 * wave(f, 15, .1 * s)
        return d
    C["dive"] = (30, True, dive)

    def brake(f):
        return {"pitch": -42, "head_p": 30, "legs": -40, "toes": 30, "ear_perk": .5, "ear_spread": .3, "brow": .4,
                "sweep": 22, "raise_": 14, "cup": 14, "spread": 6,
                "flap": dict(period=6, amp_up=26, amp_down=24, sweep_amp=10, fold_amp=.4, twist_amp=22, base_raise=0, asym=(1.0, 1.08, .95, 1.03), bob=.006)}
    C["brake"] = (24, True, brake)

    def bank(side):
        sg = 1 if side == "L" else -1      # left bank: left wing down
        inner, outer = ("L", "R") if side == "L" else ("R", "L")
        def fn(f):
            d = merge(flight(.55), {"roll": 34 * sg, "yaw": 6 * sg, "head_y": 14 * sg, "head_r": -18 * sg, "look_y": 8 * sg,
                                    "flap": dict(period=10, amp_up=46, amp_down=36, sweep_amp=12, base_raise=6, asym=(1.0, 1.05, .95), bob=.01)})
            d["elbow_" + inner] = 18; d["wrist_" + inner] = 24; d["raise__" + inner] = -6     # inner wing tucks
            d["raise__" + outer] = 6; d["spread_" + outer] = 4; d["droop_" + outer] = -4
            d["ear_spread"] = .2; d["leg_" + inner] = -10
            return d
        return fn
    C["bank_L"] = (30, True, bank("L")); C["bank_R"] = (30, True, bank("R"))

    # ---- on surfaces (inverted: soles 0.37 above the origin) ---------------
    def hang(f):
        return merge(breathe(f, 45), {"inv": 1, "fold": 1, "fold_sym": -1, "legs": 0, "toes": 30, "head_y": 22 * math.sin(2 * math.pi * f / 90) * ss(10, 30, f % 90) * ss(88, 70, f % 90) if False else 18 * wave(f, 90, .05),
                                      "head_p": -6, "ear_droop": .2, "blink": blink_at(f, [38, 76]),
                                      "flick_L": 18 * blink_at(f, [20], 6), "flick_R": 14 * blink_at(f, [58], 6), "look_y": 6 * wave(f, 90, .05)})
    C["hang"] = (90, True, hang)

    def perch(f):
        return merge(breathe(f, 40), {"inv": 1, "lift": -.03, "fold": 1, "curl": 12, "head_p": -12, "legs": -38, "toes": 35,
                                      "head_y": 14 * wave(f, 90, .2), "head_r": 6 * wave(f, 45, .1), "ear_perk": .3, "blink": blink_at(f, [30, 72]),
                                      "flick_L": 16 * blink_at(f, [52], 6), "look_y": 8 * wave(f, 90, .2)})
    C["perch"] = (90, True, perch)

    def sleep(f):
        b = wave(f, 60)
        return {"inv": 1, "fold": 1, "fold_sym": -1, "twist_L": 38, "twist_R": 38, "raise_": -8, "sweep": 14, "twist": -18, "elbow": -10, "curl": 18 + 2 * b, "chest": 2.2 * b, "lift": .003 * b,
                "head_p": 26, "blink": 1, "ear_droop": .9 + .05 * b, "toes": 30, "flick_R": 10 * blink_at(f, [84], 8), "face_asym": 0}
    C["sleep"] = (120, True, sleep)

    # ---- celebration and defeat loops ---------------------------------------
    def victory_loop(f):
        return {"pitch": -12, "head_p": -6 + 6 * wave(f, 20), "head_r": 12 * wave(f, 40), "lift": .03 * wave(f, 20), "legs": 10, "toes": 10,
                "ear_perk": .7, "ear_spread": .3 + .2 * wave(f, 20, .3), "squint": .55, "brow": .6, "cheek": 1, "jaw": 6 + 4 * wave(f, 20),
                "flap": dict(period=10, amp_up=60, amp_down=46, sweep_amp=20, base_raise=14, asym=(1.0, 1.06, .95, 1.02), bob=.014)}
    C["victory_loop"] = (40, True, victory_loop)

    def defeat_loop(f):
        return {"pitch": 8, "head_p": 24 + 3 * wave(f, 60), "head_r": -8, "curl": 12, "legs": 20, "toes": 5,
                "ear_droop": 1.0, "lidU": 26, "brow": -.7, "face_asym": .3,
                "flap": dict(period=15, amp_up=34, amp_down=30, sweep_amp=8, fold_amp=.7, base_raise=-6, asym=(1.0, .9, 1.04, .94), bob=.02, droop=16, side_lag=2)}
    C["defeat_loop"] = (60, True, defeat_loop)

    # ---- one-shots ---------------------------------------------------------
    def takeoff(f):
        crouch = env(f, [(0, 0), (5, 1), (8, 0)]); push = env(f, [(4, 0), (7, 1), (12, 0)])
        d = {"pitch": env(f, [(0, -20), (6, -30), (12, 10), (23, 12)]), "lift": -.04 * crouch + .06 * push + .02 * ss(8, 23, f),
             "curl": 18 * crouch - 6 * push, "head_p": env(f, [(0, 0), (5, 10), (9, -12), (23, -10)]), "legs": env(f, [(0, -20), (6, -30), (9, 40), (23, 55)]),
             "toes": 30, "ear_flat": .5 * push, "ear_perk": .4 * crouch, "squint": .3 * crouch,
             "raise_": env(f, [(0, -10), (5, 40), (8, -50), (12, 0)]) * (1 - ss(12, 14, f)), "sweep": 12 * crouch, "elbow": 30 * crouch * (1 - push), "wrist": 40 * crouch * (1 - push)}
        if f >= 11: d["flap"] = dict(period=10, t=f - 11 + 5, amp_up=52, amp_down=42, sweep_amp=12, base_raise=8, bob=.013)
        return d
    C["takeoff"] = (24, False, takeoff)

    def land(f):
        # world-upright flare onto a floor: in model space the body is inverted (see the contract)
        flare = env(f, [(0, .4), (5, 1), (10, .3), (16, 0)]); contact = ss(8, 10, f)
        return {"inv": 1, "lift": env(f, [(0, -.12), (8, 0), (11, -.035), (16, -.022), (23, -.03)]),
                "pitch": env(f, [(0, -30), (6, -45), (10, -8), (16, 4), (23, 0)]), "curl": env(f, [(0, -4), (10, 18), (16, 10), (23, 12)]),
                "head_p": env(f, [(0, 18), (8, 12), (11, -14), (17, -10), (23, -12)]), "legs": env(f, [(0, -55), (8, -60), (11, -30), (23, -38)]), "toes": 35,
                "raise_": 30 * flare, "sweep": 26 * flare, "cup": 16 * flare, "fold": ss(9, 20, f), "ear_perk": .4 * flare,
                "ear_flat": .3 * contact * (1 - ss(14, 20, f)), "squint": .3 * contact * (1 - ss(14, 22, f)), "brow": .3 * flare}
    C["land"] = (24, False, land)

    def hang_grab(f):
        # arrives upright under a ceiling, flips feet-first and ends in the hang pose (root 180 about Y)
        t = f / 19.0; flip = ss(.15, .75, t)
        return {"flipx": 180 * flip, "spin": 0, "yaw": 180 * ss(.45, 1.0, t), "inv": 0, "fold_sym": -1,
                "lift": HANG_LIFT * ss(.4, 1, t), "legs": env(f, [(0, -20), (6, -60), (12, -10), (19, 0)]), "toes": 30,
                "raise_": env(f, [(0, 20), (5, 45), (10, 10), (16, 0)]) * (1 - ss(11, 18, f)), "sweep": 20 * (1 - flip),
                "fold": ss(11, 19, f), "head_p": env(f, [(0, 0), (6, -20), (12, 8), (19, -6)]), "ear_flat": .5 * math.sin(math.pi * t),
                "squint": .4 * math.sin(math.pi * t)}
    C["hang_grab"] = (20, False, hang_grab)

    def grab(f):   # overlay: feet reach forward and clutch
        r = env(f, [(0, 0), (5, 1), (11, 1), (17, 0)]); clutch = env(f, [(4, 0), (7, 1), (12, 1), (17, 0)])
        return {"legs": -70 * r, "toes": 45 * clutch - 15 * r, "curl": 10 * r, "head_p": 14 * r, "look_p": -10 * r, "ear_perk": .4 * r,
                "raise_": -12 * r, "sweep": 10 * r}
    C["grab"] = (18, False, grab)

    def squeak(f):  # overlay
        o = env(f, [(0, 0), (3, 1), (7, .8), (13, 0)])
        return {"jaw": 20 * o, "head_p": -8 * o, "chest": -4 * o, "ear_perk": .6 * o, "ear_spread": .2 * o, "brow": .5 * o, "lidU": -6 * o}
    C["squeak"] = (14, False, squeak)

    def call(f):    # overlay: echolocation
        breath = env(f, [(0, 0), (6, 1), (9, .2), (24, 0)]); shout = env(f, [(6, 0), (9, 1), (20, 1), (29, 0)])
        pulse = shout * (.5 + .5 * math.sin(f * 2.4))
        return {"chest": -8 * breath + 4 * shout, "head_p": 10 * breath - 14 * shout, "jaw": 28 * shout + 3 * pulse, "ear_flat": .35 * breath,
                "ear_perk": .9 * shout, "ear_spread": .6 * shout, "brow": .8 * shout, "lidU": -8 * shout, "squint": .2 * breath,
                "raise_": 10 * breath - 6 * shout, "sweep": -8 * breath + 6 * shout}
    C["call"] = (30, False, call)

    def bite(f):    # overlay: contact (jaw shut) at frame 6
        back = env(f, [(0, 0), (3, 1), (5, -.6), (8, -.4), (15, 0)]); jaw = env(f, [(0, 0), (3, 22), (5, 30), (6, 0), (15, 0)])
        return {"head_p": -14 * back, "chest": -6 * back, "jaw": jaw, "ear_flat": .7 * ss(0, 3, f) * (1 - ss(9, 15, f)), "squint": .5 * ss(2, 5, f) * (1 - ss(10, 15, f)),
                "brow": -.5 * ss(1, 4, f) * (1 - ss(10, 15, f))}
    C["bite"] = (16, False, bite)

    def hit(f):
        k = envo(f, [(0, 0), (2, 1), (8, .4), (17, 0)])
        return {"fwd": -.06 * k, "pitch": -24 * k, "roll": 10 * k, "head_p": -16 * envo(f, [(0, 0), (4, 1), (10, .3), (17, 0)]),
                "head_r": 10 * k, "curl": -10 * k, "squint": .9 * k, "brow": -.6 * k, "jaw": 10 * k, "ear_flat": .4 * k,
                "raise_": 40 * k, "raise__L": 10 * k, "sweep": -20 * k, "elbow": 14 * k, "legs": -30 * k}
    C["hit"] = (18, False, hit)

    def surprise(f):  # overlay
        k = envo(f, [(0, 0), (3, 1), (12, .8), (19, 0)])
        return {"lift": .03 * k, "pitch": -8 * k, "head_p": -10 * k, "ear_perk": 1.0 * k, "ear_spread": .6 * k, "lidU": -14 * k, "lidD": -6 * k,
                "brow": 1.0 * k, "jaw": 8 * k, "raise_": 20 * k, "spread": 6 * k}
    C["surprise"] = (20, False, surprise)

    def boost(f):
        comp = env(f, [(0, 0), (5, 1), (7, 0)]); burst = env(f, [(5, 0), (8, 1), (11, .6), (21, .2)])
        return {"pitch": env(f, [(0, 0), (5, -18), (8, 24), (21, 18)]), "fwd": .05 * burst - .02 * comp, "curl": 16 * comp - 8 * burst,
                "head_p": env(f, [(0, 0), (5, 10), (8, -20), (21, -14)]), "legs": env(f, [(0, 30), (5, 0), (9, 80), (21, 70)]), "toes": 20,
                "ear_flat": env(f, [(0, .2), (5, .1), (8, 1), (21, .8)]), "squint": .5 * burst, "brow": -.4 * burst,
                "raise_": env(f, [(0, 0), (5, 55), (8, -48), (11, -10), (21, 4)]), "sweep": env(f, [(0, 0), (5, 18), (8, 0), (12, -30), (21, -24)]),
                "elbow": env(f, [(0, 0), (5, 20), (8, 0), (13, 30), (21, 26)]), "wrist": env(f, [(0, 0), (5, 30), (8, 0), (13, 44), (21, 40)])}
    C["boost"] = (22, False, boost)

    def victory(f):
        spin = 360 * ease(ss(4, 26, f)); up = env(f, [(0, 0), (4, -.02), (14, .1), (30, .06), (44, 0)])
        return {"yaw": spin, "lift": up, "pitch": env(f, [(0, 0), (4, 10), (14, -20), (44, -12)]), "curl": env(f, [(0, 0), (4, 14), (12, -10), (44, 0)]),
                "head_p": env(f, [(0, 0), (30, -14), (44, -6)]), "head_r": 14 * math.sin(f / 44 * 4 * math.pi) * ss(26, 32, f),
                "ear_perk": .9, "ear_spread": .5, "squint": .6, "brow": .7, "cheek": 1, "jaw": env(f, [(0, 0), (28, 12), (44, 6)]),
                "raise_": env(f, [(0, 0), (4, -20), (12, 70), (26, 66), (34, 30), (44, 20)]), "sweep": 10, "spread": 8, "legs": 10}
    C["victory"] = (45, False, victory)

    def defeat(f):
        k = envo(f, [(0, 0), (3, 1), (10, .5)]); sag = ss(8, 40, f)
        return {"fwd": -.05 * k, "pitch": -20 * k + 14 * sag, "lift": -.08 * sag, "head_p": -14 * k + 30 * sag, "head_r": -10 * sag, "curl": 14 * sag,
                "squint": .8 * k * (1 - sag), "lidU": 28 * sag, "brow": -.8 * sag, "ear_flat": .4 * k * (1 - sag), "ear_droop": sag,
                "raise_": 30 * k - 30 * sag, "droop": 18 * sag, "elbow": 20 * sag, "wrist": 30 * sag, "legs": 20 * sag}
    C["defeat"] = (50, False, defeat)

    # ---- combat ----------------------------------------------------------
    def bite_lunge(f):   # contact frame 5
        wind = env(f, [(0, 0), (3, 1), (4, .4), (5, 0)]); lunge = env(f, [(3, 0), (5, 1), (7, 1), (12, .3), (17, 0)])
        jaw = env(f, [(0, 0), (3, 10), (4, 34), (5, 0), (17, 0)])
        return merge(flight(.4), {"fwd": .14 * lunge - .03 * wind, "pitch": 18 * lunge - 14 * wind, "curl": 14 * wind - 8 * lunge,
                "head_p": -18 * wind + 14 * lunge, "jaw": jaw, "ear_flat": 1.0 * ss(0, 3, f) * (1 - ss(9, 16, f)), "squint": .7 * ss(1, 4, f) * (1 - ss(10, 17, f)),
                "brow": -.8 * ss(1, 4, f) * (1 - ss(10, 17, f)), "raise_": 34 * wind - 20 * lunge, "sweep": -34 * wind + 24 * lunge,
                "elbow": 24 * wind, "wrist": 30 * wind, "legs": -30 * lunge})
    C["bite_lunge"] = (18, False, bite_lunge)

    def dash(f):         # launch at frame 5
        comp = env(f, [(0, 0), (4, 1), (5, 0)]); arrow = env(f, [(4, 0), (6, 1), (12, 1), (15, 0)])
        return merge(flight(.6), {"fwd": .2 * ss(4, 9, f) - .2 * ss(11, 15, f) - .02 * comp, "pitch": 26 * arrow - 12 * comp, "curl": 20 * comp - 12 * arrow,
                "head_p": -22 * arrow + 10 * comp, "legs": 50 * arrow, "toes": 10, "ear_flat": 1.0 * arrow + .2 * comp, "squint": .6 * arrow,
                "raise_": 36 * comp - 4 * arrow, "sweep": 22 * comp - 58 * arrow, "elbow": 28 * arrow, "wrist": 46 * arrow, "twist": 10 * arrow})
    C["dash"] = (15, False, dash)

    def echo_attack(f):  # shout (contact) at frame 7
        breath = env(f, [(0, 0), (6, 1), (7, 0)]); shout = envo(f, [(6, 0), (7, 1), (12, .9), (16, .3), (20, 0)])
        jit = shout * math.sin(f * 3.1) * ss(7, 8, f) * (1 - ss(12, 14, f))
        return merge(flight(.3), {"chest": -12 * breath + 8 * shout, "pitch": -12 * breath + 10 * shout, "fwd": .06 * shout - .03 * breath + .015 * jit,
                "head_p": 16 * breath - 20 * shout, "jaw": 34 * shout, "ear_flat": .8 * breath, "ear_perk": 1.0 * shout, "ear_spread": .9 * shout,
                "brow": .9 * shout - .3 * breath, "lidU": -12 * shout, "squint": .4 * breath,
                "raise_": 26 * breath - 10 * shout, "sweep": -12 * breath + 28 * shout, "spread": 8 * shout, "cup": 10 * shout,
                "curl": 8 * breath - 10 * shout})
    C["echo_attack"] = (21, False, echo_attack)

    def grab_hold(f):
        return merge(flight(.3), {"pitch": -6, "legs": -62, "toes": 48, "curl": 10, "head_p": 20, "look_p": -12, "ear_perk": .4, "squint": .2,
                "flap": dict(period=8, amp_up=44, amp_down=40, sweep_amp=14, fold_amp=.9, base_raise=6, asym=(1.0, 1.07, .94), bob=.018)})
    C["grab_hold"] = (24, True, grab_hold)

    def grabbed(f):
        return {"pitch": 10 + 8 * wave(f, 12), "roll": 14 * wave(f, 24), "yaw": 10 * wave(f, 12, .3), "twist": 14 * wave(f, 8),
                "head_p": -10 + 12 * wave(f, 8, .2), "head_y": 18 * wave(f, 12, .1), "legs": 30 * wave(f, 6), "leg_L": 20 * wave(f, 6, .5),
                "squint": .9, "brow": -.8, "jaw": 12 + 8 * wave(f, 6), "ear_flat": .6 + .2 * wave(f, 8),
                "flap": dict(period=6, amp_up=50, amp_down=46, sweep_amp=20, fold_amp=1.1, base_raise=0, asym=(1.0, 1.15, .86, 1.1), bob=.01, side_lag=2)}
    C["grabbed"] = (24, True, grabbed)

    def escape(f):       # kick-off at frame 3
        spin = 360 * ease(ss(3, 14, f)); kick = env(f, [(0, 0), (2, -1), (4, 1), (8, 0)]); tuck = ss(3, 5, f) * (1 - ss(11, 14, f))
        return merge(flight(.6), {"spin": spin, "fwd": .16 * ss(2, 12, f), "pitch": 20 * tuck, "legs": 60 * kick, "toes": -20 * kick,
                "ear_flat": 1.0 * tuck, "squint": .6 * tuck, "jaw": 10 * tuck,
                "raise_": 30 * (1 - tuck) * ss(12, 15, f) + 10 * (1 - tuck), "fold": .7 * tuck, "sweep": -20 * tuck})
    C["escape"] = (18, False, escape)

    def dodge(dirn):
        sg = {"L": 1, "R": -1}[dirn]
        def fn(f):
            roll = 360 * ease(ss(1, 11, f)); tuck = ss(1, 3, f) * (1 - ss(9, 12, f))
            inner = "L" if sg > 0 else "R"; outer = "R" if sg > 0 else "L"
            d = merge(flight(.5), {"roll": roll * sg, "side": .26 * sg * ease(ss(0, 10, f)) - .1 * sg * ss(10, 13, f), "ear_flat": .9 * tuck, "squint": .5 * tuck,
                                   "head_y": 12 * sg * tuck, "legs": 30 * tuck})
            d["fold_" + inner] = .85 * tuck; d["raise__" + outer] = 20 * tuck; d["sweep_" + outer] = -10 * tuck
            return d
        return fn
    C["dodge_L"] = (14, False, dodge("L")); C["dodge_R"] = (14, False, dodge("R"))

    def dodge_back(f):
        k = envo(f, [(0, 0), (4, 1), (9, .6), (13, 0)])
        return {"fwd": -.24 * ease(ss(0, 7, f)) + .08 * ss(9, 13, f), "pitch": -42 * k, "head_p": 24 * k, "legs": -50 * k, "toes": 30,
                "ear_flat": .8 * k, "squint": .3 * k, "sweep": 34 * k, "raise_": 26 * k, "cup": 16 * k, "spread": 6 * k}
    C["dodge_back"] = (14, False, dodge_back)

    def hit_dir(dirn, st=1.0):
        # body leaves first, head and ears whip after (head keys trail the body by 2 frames); st scales the blow
        vec = {"front": (0, -1), "back": (0, 1), "L": (1, 0), "R": (-1, 0)}[dirn]
        n = int(round(14 * (.75 + .25 * st)))
        def fn(f):
            k = st * envo(f, [(0, 0), (2, 1), (n * .5, .35), (n, 0)]); kh = st * envo(f, [(0, 0), (4, 1), (n * .65, .2), (n, 0)])
            hx, hy = vec   # direction the blow came from (model space): we fly away from it
            return {"side": -.07 * hx * k, "fwd": .07 * hy * k, "pitch": 26 * hy * k, "roll": -22 * hx * k, "yaw": 10 * hx * k,
                    "head_p": 24 * hy * kh, "head_r": 18 * hx * kh, "head_y": -10 * hx * kh, "curl": 14 * hy * k,
                    "squint": .9 * k, "brow": -.6 * k, "jaw": 10 * k, "ear_flat": .3 * k,
                    "raise_": 30 * k, "raise__L": 14 * k * (1 if hx >= 0 else -.4), "raise__R": 14 * k * (1 if hx <= 0 else -.4), "sweep": 18 * hy * k, "elbow": 12 * k,
                    "legs": -24 * hy * k}
        return fn
    for d in ("front", "back", "L", "R"):
        C["hit_" + d] = (15, False, hit_dir(d))

    def hit_heavy(f):
        k = envo(f, [(0, 0), (2, 1), (10, .7), (23, 0)]); kh = envo(f, [(0, 0), (5, 1), (13, .4), (23, 0)])
        return {"fwd": -.16 * k, "pitch": -50 * k, "roll": 30 * kh, "yaw": 20 * k, "lift": .04 * k, "head_p": -30 * kh, "head_r": 24 * kh,
                "curl": -16 * k, "squint": 1.0 * k, "brow": -1 * k, "jaw": 16 * k, "ear_flat": .5 * k,
                "raise_": 56 * k, "raise__R": -30 * kh, "sweep": -26 * k, "elbow": 30 * kh, "wrist": 40 * kh, "legs": -50 * k, "toes": -20 * k}
    C["hit_heavy"] = (24, False, hit_heavy)

    def bump(f):         # contact frame 1
        k = envo(f, [(0, 0), (1, 1), (5, .3), (10, 0)])
        return {"fwd": -.04 * k, "pitch": -12 * k, "curl": -8 * k, "head_p": -10 * envo(f, [(0, 0), (3, 1), (7, .2), (10, 0)]), "squint": .7 * k,
                "jaw": 6 * k, "raise_": 14 * k, "sweep": -10 * k, "legs": -12 * k}
    C["bump"] = (11, False, bump)

    def stunned(f):
        a = 2 * math.pi * f / 60
        d = {"pitch": 6 + 4 * math.sin(a * 2), "roll": 6 * math.sin(a), "head_p": 10 + 9 * math.sin(a * 2), "head_r": 16 * math.cos(a * 2), "head_y": 14 * math.sin(a * 2),
             "curl": 8, "legs": 30, "toes": 0, "lidU": 26, "lidU_dummy": 0, "squint": 0, "ear_droop": .7, "jaw": 8 + 4 * math.sin(a * 3), "face_asym": .55,
             "look_y": 14 * math.cos(a * 4), "flap": dict(period=20, amp_up=28, amp_down=26, sweep_amp=6, fold_amp=.6, base_raise=-10, asym=(1.0, .82, 1.12), bob=.02, droop=22, side_lag=4)}
        return d
    C["stunned"] = (60, True, stunned)

    def tumble(f):
        return {"flipx": -360 * f / 18, "curl": 10, "head_p": 14, "legs": 40 + 20 * wave(f, 9), "squint": .8, "jaw": 12, "ear_flat": .7, "ear_droop": .4,
                "raise_": 20 + 26 * wave(f, 9), "raise__L": 14 * wave(f, 6, .3), "droop": 22, "elbow": 26 + 12 * wave(f, 9, .4), "wrist": 30}
    C["tumble"] = (18, True, tumble)

    def recover(f):      # wings catch the air at frame 6
        snap = envo(f, [(0, 0), (4, .2), (7, 1), (12, .6), (20, .2)]); shake = math.sin(f * 2.2) * ss(10, 12, f) * (1 - ss(16, 19, f))
        return {"pitch": env(f, [(0, 30), (7, -20), (14, -10), (20, -12)]), "flipx": -40 * (1 - ss(0, 8, f)), "lift": .05 * snap,
                "head_p": env(f, [(0, 20), (8, -10), (20, 10)]), "head_y": 18 * shake, "head_r": 10 * shake, "curl": 10 * (1 - snap),
                "squint": .6 * (1 - ss(6, 14, f)), "ear_flat": .4 * (1 - snap), "ear_perk": .6 * snap, "brow": .3 * snap,
                "raise_": env(f, [(0, -40), (4, -30), (7, 30), (12, 12), (20, 10)]), "spread": 10 * snap, "cup": 18 * snap,
                "droop": 20 * (1 - ss(4, 8, f)), "elbow": 30 * (1 - ss(4, 8, f)), "wrist": 40 * (1 - ss(4, 8, f)), "legs": 10}
    C["recover"] = (21, False, recover)

    def ko(f):           # hit at frame 1, limp from frame 12
        k = envo(f, [(0, 0), (1, 1), (8, .6)]); limp = ss(6, 18, f)
        return {"fwd": -.08 * k, "pitch": -30 * k + 40 * limp, "roll": 25 * limp, "lift": -.1 * ss(8, 29, f), "head_p": -20 * k + 40 * limp, "head_r": 28 * limp,
                "curl": 16 * limp, "squint": 1.0 * k * (1 - limp), "blink": limp, "jaw": 14 * k + 10 * limp, "ear_flat": .6 * k * (1 - limp), "ear_droop": limp,
                "raise_": 40 * k - 70 * limp, "droop": 30 * limp, "elbow": 26 * limp, "wrist": 40 * limp, "legs": 40 * limp, "toes": -10 * limp, "face_asym": 0}
    C["ko"] = (30, False, ko)

    def clash(f):        # contact frame 3
        k = envo(f, [(0, 0), (3, 1), (6, .6), (11, 0)]); rec = env(f, [(3, 0), (5, 1), (11, 0)])
        return merge(flight(.3), {"fwd": .05 * k - .06 * rec, "pitch": 10 * k - 20 * rec, "curl": 12 * k, "head_p": 10 * k - 10 * rec, "ear_flat": .9 * k,
                "squint": .8 * k, "brow": -.7 * k, "jaw": 8 * k, "sweep": 38 * k, "raise_": 16 * k, "cup": 20 * k, "spread": 6 * k, "elbow": -10 * k})
    C["clash"] = (12, False, clash)
    exaggerated(C)
    return C

def hk(f, a, b, c, d, over=.14, k=1.3):
    """hold envelope: snaps up a->b (slight overshoot), holds b..c (with a faint tremor), settles c->d with an undershoot"""
    if f <= a: return 0.0
    if f < b: return back_out((f - a) / (b - a), k)
    if f <= c: return 1.0 + .03 * math.sin((f - b) * 1.9)
    if f < d:
        x = (f - c) / (d - c); return (1 - ease(x)) - over * math.sin(math.pi * x) * (1 - x)
    return 0.0

def exaggerated(C):
    """v2 action clips: extremes held 3-6 frames, bigger body angles and wing shape changes, longer settles,
       so each one reads on its own at gameplay size."""
    def squeak(f):     # overlay
        h = hk(f, 0, 3, 9, 19)
        return {"jaw": 26 * h, "head_p": -16 * h, "head_r": 10 * h, "chest": -8 * h, "pitch": -10 * h, "ear_perk": 1.0 * h, "ear_spread": .4 * h,
                "brow": .8 * h, "lidU": -10 * h, "raise_": 24 * h, "spread": 10 * h, "cup": 10 * h, "legs": -20 * h, "toes": 30 * h}
    C["squeak"] = (20, False, squeak)

    def call(f):       # overlay: echolocation, shout from frame 9
        br = hk(f, 0, 6, 8, 10); sh = hk(f, 8, 10, 20, 34); p = sh * math.sin(f * 2.4)
        return {"chest": -12 * br + 8 * sh, "head_p": 16 * br - 22 * sh, "jaw": 34 * sh + 3 * p, "ear_flat": .6 * br, "ear_perk": 1.0 * sh, "ear_spread": .9 * sh,
                "brow": .9 * sh, "lidU": -12 * sh, "squint": .3 * br, "raise_": 30 * br - 14 * sh, "sweep": -14 * br + 30 * sh, "spread": 10 * sh, "cup": 14 * sh,
                "pitch": -10 * br + 8 * sh, "curl": 10 * br - 10 * sh}
    C["call"] = (36, False, call)

    def bite(f):       # overlay: jaw shuts at frame 6, held chomp with a little shake
        w = hk(f, 0, 3, 4, 6); ch = hk(f, 5, 6, 11, 21); m = max(w, ch)
        jaw = env(f, [(0, 0), (3, 26), (5, 34), (6, 0), (21, 0)])
        return {"jaw": jaw, "head_p": -16 * w + 18 * ch, "chest": -6 * w + 6 * ch, "pitch": -10 * w + 12 * ch, "curl": 10 * w - 8 * ch, "fwd": -.03 * w + .05 * ch,
                "head_r": 8 * ch + 6 * math.sin(f * 1.8) * ch, "ear_flat": 1.0 * m, "squint": .7 * m, "brow": -.8 * m,
                "raise_": 28 * w - 18 * ch, "sweep": -24 * w + 16 * ch, "elbow": 20 * w, "wrist": 26 * w}
    C["bite"] = (22, False, bite)

    def surprise(f):   # overlay: squash, then a big startled hold
        cr = hk(f, 0, 2, 2, 4); k = hk(f, 2, 4, 12, 25)
        return {"lift": .05 * k - .02 * cr, "pitch": -14 * k, "head_p": -14 * k + 6 * cr, "chest": -6 * k, "curl": -10 * k + 10 * cr,
                "ear_perk": 1.0 * k, "ear_spread": .8 * k, "lidU": -18 * k, "lidD": -8 * k, "brow": 1.0 * k, "jaw": 12 * k,
                "raise_": 40 * k - 10 * cr, "spread": 12 * k, "cup": -8 * k, "legs": -30 * k, "toes": -20 * k}
    C["surprise"] = (26, False, surprise)

    def bite_lunge(f):  # contact frame 5, jaws held shut through frame 9
        w = hk(f, 0, 3, 3, 5); lu = hk(f, 4, 5, 9, 21); m = max(w, lu)
        jaw = env(f, [(0, 0), (3, 14), (4, 36), (5, 0), (21, 0)])
        return merge(flight(.4), {"fwd": .18 * lu - .04 * w, "pitch": 26 * lu - 20 * w, "curl": 18 * w - 12 * lu, "head_p": -22 * w + 18 * lu, "jaw": jaw,
                "head_r": 6 * lu * math.sin(f * 1.7), "ear_flat": 1.0 * m, "squint": .8 * m, "brow": -.9 * m,
                "raise_": 44 * w - 26 * lu, "sweep": -40 * w + 30 * lu, "elbow": 30 * w + 8 * lu, "wrist": 36 * w, "legs": -40 * lu + 20 * w, "toes": 30 * lu})
    C["bite_lunge"] = (22, False, bite_lunge)

    def echo_attack(f):  # deep breath, shout from frame 8 held to 16, recoil
        br = hk(f, 0, 6, 7, 9); sh = hk(f, 8, 9, 16, 26)
        jit = sh * math.sin(f * 3.1) * (1 if 8 <= f <= 16 else 0)
        return merge(flight(.3), {"chest": -14 * br + 10 * sh, "pitch": -16 * br + 14 * sh, "fwd": .08 * sh - .04 * br + .015 * jit,
                "head_p": 20 * br - 26 * sh, "jaw": 38 * sh, "ear_flat": .9 * br, "ear_perk": 1.0 * sh, "ear_spread": 1.0 * sh,
                "brow": 1.0 * sh - .4 * br, "lidU": -14 * sh, "squint": .5 * br, "curl": 12 * br - 14 * sh, "legs": 30 * sh - 20 * br,
                "raise_": 40 * br - 16 * sh, "sweep": -18 * br + 36 * sh, "spread": 12 * sh, "cup": 16 * sh})
    C["echo_attack"] = (27, False, echo_attack)

    def dodge(dirn):
        sg = {"L": 1, "R": -1}[dirn]; inner, outer = ("L", "R") if sg > 0 else ("R", "L")
        def fn(f):
            roll = 360 * ease(ss(1, 11, f)); tk = hk(f, 0, 2, 10, 13); fl = hk(f, 10, 12, 14, 17)
            d = merge(flight(.5), {"roll": roll * sg, "side": .34 * sg * ease(ss(0, 11, f)) - .12 * sg * ss(12, 17, f), "curl": 16 * tk,
                                   "ear_flat": 1.0 * tk, "squint": .6 * tk, "head_y": 14 * sg * tk, "legs": 40 * tk,
                                   "raise_": 30 * fl, "spread": 10 * fl, "cup": 16 * fl, "pitch": -14 * fl, "ear_perk": .6 * fl, "brow": .5 * fl})
            d["fold_" + inner] = .95 * tk; d["raise__" + outer] = 30 * tk; d["sweep_" + outer] = -20 * tk; d["elbow_" + outer] = 20 * tk
            return d
        return fn
    C["dodge_L"] = (18, False, dodge("L")); C["dodge_R"] = (18, False, dodge("R"))

    def dodge_back(f):
        k = hk(f, 0, 3, 9, 17)
        return {"fwd": -.3 * ease(ss(0, 8, f)) + .1 * ss(10, 17, f), "pitch": -56 * k, "head_p": 30 * k, "curl": 14 * k, "legs": -60 * k, "toes": 40 * k,
                "ear_flat": .9 * k, "squint": .4 * k, "sweep": 44 * k, "raise_": 34 * k, "cup": 22 * k, "spread": 10 * k}
    C["dodge_back"] = (18, False, dodge_back)

    def hit_dir(dirn):   # body leaves first, head and ears whip after
        hx, hy = {"front": (0, -1), "back": (0, 1), "L": (1, 0), "R": (-1, 0)}[dirn]
        def fn(f):
            k = hk(f, 0, 2, 7, 21, .2); kh = hk(f, 1, 4, 9, 21, .2)
            return {"side": -.12 * hx * k, "fwd": .12 * hy * k, "pitch": (40 * hy - 10) * k, "roll": -36 * hx * k, "yaw": 16 * hx * k,
                    "head_p": 34 * hy * kh, "head_r": 26 * hx * kh, "head_y": -16 * hx * kh, "curl": 20 * hy * k,
                    "squint": 1.0 * k, "brow": -.8 * k, "jaw": 14 * k, "ear_flat": .5 * k, "droop": 12 * k,
                    "raise_": 44 * k, "raise__L": 20 * k * (1 if hx >= 0 else -.4), "raise__R": 20 * k * (1 if hx <= 0 else -.4),
                    "sweep": 26 * hy * k, "elbow": 20 * k, "wrist": 28 * k, "legs": -36 * hy * k, "toes": -20 * k}
        return fn
    for d in ("front", "back", "L", "R"): C["hit_" + d] = (22, False, hit_dir(d))

    def hit_heavy(f):
        k = hk(f, 0, 2, 10, 29, .2); kh = hk(f, 1, 5, 13, 29, .2)
        return {"fwd": -.22 * k, "pitch": -62 * k, "roll": 40 * kh, "yaw": 26 * k, "lift": .05 * k, "head_p": -40 * kh, "head_r": 30 * kh,
                "curl": -20 * k, "squint": 1.0 * k, "brow": -1.0 * k, "jaw": 20 * k, "ear_flat": .6 * k, "droop": 16 * kh,
                "raise_": 64 * k, "raise__R": -36 * kh, "sweep": -30 * k, "elbow": 36 * kh, "wrist": 46 * kh, "legs": -60 * k, "toes": -24 * k}
    C["hit_heavy"] = (30, False, hit_heavy)

    def clash(f):      # contact frame 3, braced block held to 8, rattled recoil
        k = hk(f, 0, 3, 8, 17); rec = hk(f, 3, 5, 8, 14)
        return merge(flight(.3), {"fwd": .07 * k - .08 * rec, "pitch": 16 * k - 26 * rec, "roll": 6 * math.sin(f * 2.5) * rec, "curl": 18 * k,
                "head_p": 14 * k - 12 * rec, "ear_flat": 1.0 * k, "squint": .9 * k, "brow": -.9 * k, "jaw": 10 * k,
                "sweep": 50 * k, "raise_": 22 * k, "cup": 28 * k, "spread": 10 * k, "elbow": -14 * k, "wrist": -10 * k, "legs": -30 * k, "toes": 30 * k})
    C["clash"] = (18, False, clash)
    surfaces(C)

PERCH_LIFT = -0.100      # upright on a rock: soles 0.37 BELOW the origin (rest soles sit at -0.27)

def perch_base(f):
    """upright perch idle, 90-frame loop: weight shifts, looks around, ear flicks, a wing re-tuck"""
    hy = env(f, [(0, 0), (12, 0), (20, 28), (38, 28), (46, -22), (62, -22), (70, 0), (90, 0)])
    hr = env(f, [(0, 0), (14, 0), (22, 12), (36, 12), (44, -6), (60, -6), (68, 0), (90, 0)])
    rt = hk(f, 72, 76, 78, 88, .1)
    return merge(breathe(f, 45), {
        "lift": PERCH_LIFT, "fold": 1 - .35 * rt, "raise_": 30 * rt, "sweep": 10 * rt, "chest": 3 * rt, "curl": 6 - 4 * rt,
        "legs": 0, "toes": 25, "roll": 3 * wave(f, 90), "side": .008 * wave(f, 90), "leg_L": 4 * wave(f, 90), "leg_R": -4 * wave(f, 90),
        "head_y": hy, "look_y": .4 * hy, "head_r": hr, "head_p": -4 + 6 * hk(f, 40, 46, 56, 62, 0), "ear_perk": .3,
        "flick_L": 18 * blink_at(f, [26], 6), "flick_R": 16 * blink_at(f, [52], 5) + 12 * blink_at(f, [57], 5),
        "blink": blink_at(f, [10, 48])})

def surfaces(C):
    C["perch"] = (90, True, perch_base)

    def takeoff(f):          # starts from the upright perch
        cr = env(f, [(0, 0), (5, 1), (8, 0)]); pu = env(f, [(4, 0), (7, 1), (12, 0)]); op = ss(3, 8, f)
        d = {"lift": PERCH_LIFT * (1 - ss(5, 10, f)) - .04 * cr + .06 * pu + .02 * ss(8, 23, f), "fold": 1 - op,
             "pitch": env(f, [(0, 0), (5, -12), (9, 14), (23, 12)]), "curl": 6 + 14 * cr - 8 * pu,
             "head_p": env(f, [(0, -4), (5, 10), (9, -12), (23, -10)]), "legs": env(f, [(0, 0), (5, -10), (9, 40), (23, 55)]), "toes": 25 * (1 - pu),
             "ear_perk": .3 + .4 * cr, "ear_flat": .5 * pu, "squint": .3 * cr,
             "raise_": env(f, [(0, 0), (5, 44), (8, -50), (12, 0)]) * (1 - ss(12, 14, f)), "sweep": 14 * cr,
             "elbow": 30 * cr * (1 - pu), "wrist": 40 * cr * (1 - pu)}
        if f >= 11: d["flap"] = dict(period=10, t=f - 11 + 5, amp_up=52, amp_down=42, sweep_amp=12, base_raise=8, bob=.013)
        return d
    C["takeoff"] = (24, False, takeoff)

    def land(f):             # flare onto a rock, contact at frame 9, settles into perch frame 0
        fl = env(f, [(0, .4), (5, 1), (10, .3), (16, 0)]); ct = ss(8, 10, f); PL = PERCH_LIFT
        return {"lift": env(f, [(0, .10), (9, PL), (11, PL - .03), (16, PL + .008), (23, PL)]),
                "pitch": env(f, [(0, -30), (6, -45), (10, -6), (16, 3), (23, 0)]), "curl": env(f, [(0, -4), (10, 16), (16, 4), (23, 6)]),
                "head_p": env(f, [(0, 18), (8, 12), (11, -10), (17, -2), (23, -4)]), "legs": env(f, [(0, -55), (8, -30), (10, 0), (23, 0)]), "toes": 25 * ct,
                "raise_": 30 * fl, "sweep": 26 * fl, "cup": 16 * fl, "fold": ss(9, 20, f), "ear_perk": .3 + .3 * fl,
                "ear_flat": .3 * ct * (1 - ss(14, 20, f)), "squint": .3 * ct * (1 - ss(14, 22, f)), "brow": .3 * fl}
    C["land"] = (24, False, land)

CONTACT = {"bite": 6, "bite_lunge": 5, "dash": 5, "echo_attack": 8, "call": 9, "squeak": 3, "escape": 3, "clash": 3, "bump": 1,
           "hit_front": 1, "hit_back": 1, "hit_L": 1, "hit_R": 1, "hit_heavy": 1, "ko": 1, "recover": 6, "land": 9, "takeoff": 7, "grab": 7}

def bake_all(rig, only=None):
    R = A.Rig(rig); out = {}
    for name, (frames, loop, fn) in clips().items():
        if only and name not in only: continue
        A.bake(rig, name, frames, make(R, fn, frames, loop), loop)
        out[name] = frames
    # the current game still asks for "celebrate": same motion as victory
    if not only or "victory" in only:
        A.bake(rig, "celebrate", 45, make(R, clips()["victory"][2], 45, False), False); out["celebrate"] = 45
    return out
