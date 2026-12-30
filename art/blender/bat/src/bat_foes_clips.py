# Clips for the Echo Caves creatures. fn(P, f): P is a bat_foes.FPose (bone names without the creature prefix).
# Rest-space axes: X right, Y back, Z up; creatures face -Y. +X rot = nose down, +Y rot = right side down, +Z rot = yaw right.
import math
from mathutils import Vector
from bat_anim import ss, ease, back_out, lerp, wave

def env(f, keys):
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys[:-1], keys[1:]):
        if f <= f1: return lerp(v0, v1, ease((f - f0) / max(1e-6, f1 - f0)))
    return keys[-1][1]

def envo(f, keys, k=1.5):
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys[:-1], keys[1:]):
        if f <= f1: return lerp(v0, v1, back_out((f - f0) / max(1e-6, f1 - f0), k))
    return keys[-1][1]

SIDES = (("L", 1), ("R", -1))
LEGAX = {}   # (creature, leg) -> fold axis (horizontal, perpendicular to the leg), filled by setup()

def setup(rigs):
    for cname, rig in rigs.items():
        for b in rig.data.bones:
            if ".1" in b.name and "leg" in b.name:
                key = b.name[len(cname) + 1:-2]
                tip = b
                while tip.children: tip = tip.children[0]
                d = (tip.tail_local - b.head_local); d.z = 0; d.normalize()
                LEGAX[(cname, key)] = d.cross(Vector((0, 0, 1))).normalized()

# ------------------------------------------------------------------ spider
def sp_legs(P, curl=0.0, spread=0.0, wig=None, gather=0.0):
    for S, s in SIDES:
        for i in range(4):
            k = f"leg{i}.{S}"; a = LEGAX[("spider", k)]; w = wig(i, s) if wig else 0.0
            P.rot(k + ".1", a, 38 * curl - 12 * spread + 10 * gather + w)
            P.rot(k + ".2", a, -72 * curl + 26 * spread - 16 * gather - w * .6)
            P.rot(k + ".3", a, -64 * curl + 14 * spread - 10 * gather)

def spider_sleep(P, f):
    b = wave(f, 60); sp_legs(P, curl=1.0 + .03 * b); P.move("root", (0, 0, -.03)); P.scale("abdomen", 1 + .025 * b)
def spider_wake(P, f):
    c = 1 - ease(ss(3, 15, f)); st = envo(f, [(10, 0), (15, 1), (23, 0)])
    sp_legs(P, curl=c, spread=.8 * st, wig=lambda i, s: 8 * st * math.sin(f * 1.3 + i * 1.7 + s))
    P.move("root", (0, 0, -.03 * c)); P.rot("body", Vector((1, 0, 0)), -10 * st); P.scale("abdomen", 1 + .06 * st)
def spider_hang(P, f):
    sw = wave(f, 60); P.rot("root", Vector((1, 0, 0)), 6 * sw); P.rot("root", Vector((0, 1, 0)), 4 * wave(f, 60, .25))
    sp_legs(P, gather=1.0, wig=lambda i, s: 6 * max(0, math.sin(2 * math.pi * f / 60 * 2 + i * 1.3 + (s > 0) * 2.1)) ** 3)
    P.scale("abdomen", 1 + .015 * wave(f, 30))
def spider_drop(P, f):
    sp_legs(P, spread=1.0, wig=lambda i, s: 7 * math.sin(2 * math.pi * f / 15 + i * 1.6 + (s > 0) * 1.1))
    P.rot("root", Vector((1, 0, 0)), -8 + 3 * wave(f, 30))
def spider_snap(P, f):          # contact 8
    wind = env(f, [(0, 0), (5, 1), (7, .2), (8, 0)]); hit = envo(f, [(6, 0), (8, 1), (11, 1), (19, 0)])
    P.rot("root", Vector((1, 0, 0)), -26 * wind + 22 * hit); P.move("root", (0, -.13 * hit + .03 * wind, .05 * wind))
    for S, s in SIDES:
        for i in (0, 1):
            a = LEGAX[("spider", f"leg{i}.{S}")]; P.rot(f"leg{i}.{S}.1", a, 45 * wind - 10 * hit); P.rot(f"leg{i}.{S}.2", a, -30 * wind + 20 * hit)
        P.rot("fang." + S, Vector((0, 1, 0)), -s * (30 * wind - 10 * hit)); P.rot("fang." + S, Vector((1, 0, 0)), -25 * wind + 15 * hit)
    sp_legs(P, spread=.4 * hit)
    P.scale("abdomen", 1 - .05 * wind + .08 * hit)
def spider_hit(P, f):
    k = envo(f, [(0, 0), (2, 1), (7, .3), (14, 0)])
    P.move("root", (0, .07 * k, .02 * k)); P.rot("root", Vector((1, 0, 0)), -20 * k); P.rot("root", Vector((0, 1, 0)), 10 * k)
    sp_legs(P, curl=.35 * k, wig=lambda i, s: 10 * k * math.sin(f * 2 + i)); P.scale("abdomen", 1 + .1 * k)
def spider_ko(P, f):
    flip = ease(ss(0, 12, f)); c = ss(6, 20, f); tw = (1 - ss(20, 29, f)) * ss(18, 20, f)
    P.rot("root", Vector((0, 1, 0)), 180 * flip); P.move("root", (0, 0, .08 * math.sin(math.pi * flip) - .04 * c))
    sp_legs(P, curl=c, wig=lambda i, s: 12 * tw * math.sin(f * 3 + i * 2))

# ------------------------------------------------------------------ owl
def owl_wings(P, raise_=0.0, fold=0.0, back=0.0, hand=0.0, flutter=0.0):
    for S, s in SIDES:
        P.rot(f"wing.{S}.1", Vector((0, 0, 1)), s * (80 * fold + back))
        P.rot(f"wing.{S}.1", Vector((0, 1, 0)), s * (60 * fold) - s * raise_)
        P.rot(f"wing.{S}.2", Vector((0, 0, 1)), s * (140 * fold + hand))
        P.rot(f"wing.{S}.2", Vector((0, 1, 0)), -s * flutter)
def owl_lids(P, l, r=None):
    P.scale("lid.L", max(.02, l)); P.scale("lid.R", max(.02, l if r is None else r))

def owl_perch(P, f):            # asleep on a branch
    b = wave(f, 60); owl_wings(P, fold=1.0); owl_lids(P, 1.0)
    P.scale("body", (1.04 + .02 * b, 1.04 + .02 * b, 1.0 + .015 * b)); P.move("head", (0, 0, -.035 + .006 * b)); P.rot("head", Vector((1, 0, 0)), 8 + 2 * b)
    P.rot("head", Vector((0, 0, 1)), 4 * wave(f, 60, .2))
def owl_wake(P, f):
    puff = envo(f, [(8, 0), (13, 1), (22, .15), (29, 0)]); lo = 1 - ease(ss(5, 10, f)); ro = 1 - ease(ss(8, 13, f))
    owl_wings(P, fold=1.0 - .15 * puff, raise_=10 * puff); owl_lids(P, lo, ro)
    P.scale("body", 1.04 + .12 * puff); P.scale("head", 1 + .06 * puff)
    P.move("head", (0, 0, -.035 * (1 - ss(6, 14, f)) + .02 * puff)); P.rot("head", Vector((1, 0, 0)), 8 * (1 - ss(6, 14, f)))
    P.rot("head", Vector((0, 0, 1)), env(f, [(0, 0), (14, 0), (19, 24), (25, -10), (29, 0)]))
def owl_fly(P, f):
    T = 24; ph = 2 * math.pi * f / T; ph2 = 2 * math.pi * (f - 2) / T
    owl_wings(P, raise_=38 * math.cos(ph), hand=-22 * max(0, math.sin(ph2)), flutter=14 * math.cos(ph2))
    P.move("root", (0, 0, -.04 * math.cos(ph))); P.rot("body", Vector((1, 0, 0)), 14); P.rot("head", Vector((1, 0, 0)), -12)
    for S, s in SIDES: P.rot("leg." + S, Vector((1, 0, 0)), -45)
    P.rot("tail", Vector((1, 0, 0)), 6 * math.sin(ph2)); owl_lids(P, 0)
def owl_tell(P, f):             # rears back, wings high, talons forward; ready to swoop at 23
    k = envo(f, [(0, 0), (8, 1), (18, 1), (23, .55)]); lean = ss(18, 23, f)
    P.rot("body", Vector((1, 0, 0)), -32 * k + 30 * lean); P.rot("head", Vector((1, 0, 0)), 26 * k - 10 * lean); P.move("root", (0, .06 * k - .08 * lean, .04 * k))
    owl_wings(P, raise_=62 * k - 40 * lean, back=-10 * k, hand=-10 * k, flutter=6 * math.sin(f * 1.4) * k)
    for S, s in SIDES: P.rot("leg." + S, Vector((1, 0, 0)), -60 * k)
    P.scale("body", 1 + .08 * k); owl_lids(P, .45 * k)       # narrowed glare
    P.rot("tail", Vector((1, 0, 0)), -18 * k)
def owl_swoop(P, f):
    T = 24; ph = 2 * math.pi * f / T
    owl_wings(P, raise_=-6 + 6 * math.sin(ph), back=38, hand=40, flutter=8 * math.sin(ph * 2))
    P.rot("body", Vector((1, 0, 0)), 34); P.rot("head", Vector((1, 0, 0)), -26)
    for S, s in SIDES: P.rot("leg." + S, Vector((1, 0, 0)), -70 + 8 * math.sin(ph))
    P.rot("tail", Vector((1, 0, 0)), -10); owl_lids(P, .3)
def owl_hit(P, f):
    k = envo(f, [(0, 0), (2, 1), (8, .3), (14, 0)]); kh = envo(f, [(0, 0), (4, 1), (10, .2), (14, 0)])
    P.rot("body", Vector((1, 0, 0)), -24 * k); P.move("root", (0, .08 * k, .03 * k)); P.scale("body", 1 + .14 * k)
    P.rot("head", Vector((0, 1, 0)), 22 * kh); P.rot("head", Vector((1, 0, 0)), -16 * kh)
    owl_wings(P, raise_=50 * k, hand=-30 * kh, flutter=20 * kh); owl_lids(P, .6 * k)
def owl_ko(P, f):
    k = envo(f, [(0, 0), (2, 1), (8, .6)]); fall = ss(6, 30, f)
    P.rot("root", Vector((0, 1, 0)), 100 * ease(fall)); P.move("root", (0, 0, -.35 * fall ** 1.6))
    P.rot("head", Vector((1, 0, 0)), 30 * fall); P.rot("head", Vector((0, 1, 0)), 20 * fall)
    owl_wings(P, raise_=40 * k - 60 * fall, fold=.3 * fall, hand=20 * fall); owl_lids(P, ss(4, 12, f))
    P.scale("body", 1 + .1 * k * (1 - fall))

# ------------------------------------------------------------------ crawler
def cr_leg(P, fb, S, s, swing=0.0, lift=0.0, bend=0.0):
    a = LEGAX[("crawler", f"leg.{fb}.{S}")]
    P.rot(f"leg.{fb}.{S}.1", Vector((0, 0, 1)), -s * swing); P.rot(f"leg.{fb}.{S}.1", a, lift + bend); P.rot(f"leg.{fb}.{S}.2", a, -bend * 1.3 - lift * .5)

def crawler_walk(P, f):
    T = 24; ph = 2 * math.pi * f / T
    for fb, S, s, off in (("f", "L", 1, 0), ("b", "R", -1, 0), ("f", "R", -1, math.pi), ("b", "L", 1, math.pi)):
        p = ph + off; cr_leg(P, fb, S, s, swing=26 * math.sin(p), lift=22 * max(0, math.cos(p)) ** 1.5)
    P.rot("body", Vector((0, 0, 1)), 7 * math.sin(ph)); P.rot("body", Vector((0, 1, 0)), 3 * math.sin(ph))
    P.move("root", (0, 0, .01 * abs(math.sin(ph))))
    P.rot("head", Vector((0, 0, 1)), -6 * math.sin(ph - .6)); P.rot("tail.1", Vector((0, 0, 1)), -14 * math.sin(ph - .8)); P.rot("tail.2", Vector((0, 0, 1)), -18 * math.sin(ph - 1.6))
def crawler_tell(P, f):         # crouch and wiggle, ready to leap
    k = envo(f, [(0, 0), (6, 1), (20, 1)]); wig = math.sin(f * 1.6) * ss(6, 9, f)
    P.move("root", (0, .03 * k, -.045 * k)); P.rot("body", Vector((1, 0, 0)), 6 * k)
    for fb, S, s in (("f", "L", 1), ("f", "R", -1), ("b", "L", 1), ("b", "R", -1)): cr_leg(P, fb, S, s, bend=26 * k, swing=(8 if fb == "b" else -4) * k)
    P.rot("body", Vector((0, 0, 1)), 5 * wig); P.rot("tail.1", Vector((1, 0, 0)), -16 * k); P.rot("tail.2", Vector((0, 0, 1)), 22 * wig)
    P.rot("head", Vector((1, 0, 0)), 10 * k); P.rot("jaw", Vector((1, 0, 0)), -10 * k)
def crawler_leap(P, f):         # lift only (the game moves it forward); jaws snap at 12, lands 15
    comp = env(f, [(0, 0), (3, 1), (5, 0)]); air = ss(4, 6, f) * (1 - ss(14, 15, f)); land = envo(f, [(14, 0), (15, 1), (19, .2), (23, 0)])
    z = .26 * math.sin(math.pi * min(1, max(0, (f - 5) / 10))) if 5 <= f <= 15 else 0
    P.move("root", (0, 0, z - .04 * comp - .05 * land)); P.rot("body", Vector((1, 0, 0)), -14 * air * (1 - ss(9, 14, f)) + 12 * air * ss(9, 14, f) + 6 * comp)
    for fb, S, s in (("f", "L", 1), ("f", "R", -1), ("b", "L", 1), ("b", "R", -1)):
        if fb == "f": cr_leg(P, fb, S, s, swing=40 * air, lift=10 * air, bend=24 * comp + 20 * land)
        else: cr_leg(P, fb, S, s, swing=-45 * air, lift=-10 * air, bend=24 * comp + 20 * land)
    P.rot("jaw", Vector((1, 0, 0)), -env(f, [(0, 0), (6, 26), (11, 32), (12, 0), (23, 0)]))
    P.rot("tail.1", Vector((1, 0, 0)), 14 * air - 10 * land); P.rot("tail.2", Vector((1, 0, 0)), 18 * air)
def crawler_hit(P, f):
    k = envo(f, [(0, 0), (2, 1), (7, .3), (14, 0)])
    P.move("root", (0, .06 * k, .02 * k)); P.rot("body", Vector((1, 0, 0)), -12 * k); P.rot("body", Vector((0, 1, 0)), 10 * k)
    P.rot("head", Vector((1, 0, 0)), -20 * envo(f, [(0, 0), (4, 1), (10, .2), (14, 0)])); P.rot("jaw", Vector((1, 0, 0)), -18 * k)
    for fb, S, s in (("f", "L", 1), ("f", "R", -1), ("b", "L", 1), ("b", "R", -1)): cr_leg(P, fb, S, s, lift=18 * k)
    P.rot("tail.1", Vector((0, 0, 1)), 20 * k); P.rot("tail.2", Vector((0, 0, 1)), 25 * k)
def crawler_ko(P, f):
    flip = ease(ss(0, 13, f)); c = ss(8, 20, f); tw = ss(18, 20, f) * (1 - ss(24, 29, f))
    P.rot("root", Vector((0, 1, 0)), -180 * flip); P.move("root", (0, 0, .12 * math.sin(math.pi * flip) + .1 * flip))
    for fb, S, s in (("f", "L", 1), ("f", "R", -1), ("b", "L", 1), ("b", "R", -1)): cr_leg(P, fb, S, s, bend=40 * c + 10 * tw * math.sin(f * 3 + s))
    P.rot("jaw", Vector((1, 0, 0)), -20 * c); P.rot("tail.1", Vector((1, 0, 0)), 15 * c)

# ------------------------------------------------------------------ moth
def mo_wings(P, up, lag_up=None, sweep=0.0, s_scale=1.0):
    for S, s in SIDES:
        P.rot("fw." + S, Vector((0, 1, 0)), -s * up); P.rot("hw." + S, Vector((0, 1, 0)), -s * (lag_up if lag_up is not None else up))
        P.rot("fw." + S, Vector((0, 0, 1)), s * sweep); P.rot("hw." + S, Vector((0, 0, 1)), s * sweep * .6)
        if s_scale != 1.0: P.scale("fw." + S, s_scale); P.scale("hw." + S, s_scale)

def moth_drift(P, f):
    T = 20; ph = 2 * math.pi * f / T
    mo_wings(P, 34 * math.cos(ph) + 6, 30 * math.cos(ph - .5) + 4)
    P.move("root", (0, 0, -.035 * math.cos(ph) + .03 * wave(f, 40))); P.rot("root", Vector((0, 0, 1)), 8 * wave(f, 40, .2)); P.rot("root", Vector((0, 1, 0)), 5 * wave(f, 40))
    for S, s in SIDES: P.rot("ant." + S, Vector((1, 0, 0)), 8 * math.cos(ph - 1.2))
    P.rot("abdomen", Vector((1, 0, 0)), 4 * math.cos(ph - 1))
def moth_chase(P, f):
    T = 8; ph = 2 * math.pi * f / T
    mo_wings(P, 46 * math.cos(ph) + 4, 40 * math.cos(ph - .6), sweep=-10)
    P.rot("body", Vector((1, 0, 0)), 20); P.move("root", (0, 0, -.025 * math.cos(ph)))
    for S, s in SIDES: P.rot("ant." + S, Vector((1, 0, 0)), -24 + 5 * math.cos(ph))
    P.rot("abdomen", Vector((1, 0, 0)), -10)
def moth_hit(P, f):
    k = envo(f, [(0, 0), (2, 1), (8, .3), (14, 0)])
    mo_wings(P, 70 * k, 60 * k); P.rot("root", Vector((0, 1, 0)), 32 * k); P.rot("root", Vector((1, 0, 0)), -18 * k); P.move("root", (0, .06 * k, .03 * k))
    for S, s in SIDES: P.rot("ant." + S, Vector((1, 0, 0)), 20 * k)
def moth_pop(P, f):             # bursts into dust: wings fling up and vanish by frame 14
    burst = envo(f, [(0, 0), (3, 1), (14, 1.2)]); gone = ss(5, 14, f)
    mo_wings(P, 80 * burst, 70 * burst, sweep=-20 * burst, s_scale=max(.001, 1 - gone))
    P.scale("body", max(.001, (1 + .3 * ss(0, 4, f)) * (1 - gone))); P.rot("root", Vector((0, 0, 1)), 40 * burst)

CLIPS = {
    "spider": [("spider_sleep", 60, True, spider_sleep, None), ("spider_wake", 24, False, spider_wake, None), ("spider_hang", 60, True, spider_hang, None),
               ("spider_drop", 30, True, spider_drop, None), ("spider_snap", 20, False, spider_snap, 8), ("spider_hit", 15, False, spider_hit, 1), ("spider_ko", 30, False, spider_ko, 1)],
    "owl": [("owl_perch", 60, True, owl_perch, None), ("owl_wake", 30, False, owl_wake, None), ("owl_fly", 24, True, owl_fly, None), ("owl_tell", 24, False, owl_tell, 23),
            ("owl_swoop", 24, True, owl_swoop, None), ("owl_hit", 15, False, owl_hit, 1), ("owl_ko", 36, False, owl_ko, 1)],
    "crawler": [("crawler_walk", 24, True, crawler_walk, None), ("crawler_tell", 20, False, crawler_tell, None), ("crawler_leap", 24, False, crawler_leap, 12),
                ("crawler_hit", 15, False, crawler_hit, 1), ("crawler_ko", 30, False, crawler_ko, 1)],
    "moth": [("moth_drift", 40, True, moth_drift, None), ("moth_chase", 16, True, moth_chase, None), ("moth_hit", 15, False, moth_hit, 1), ("moth_pop", 15, False, moth_pop, None)],
}
