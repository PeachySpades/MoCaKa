"""Second prop set for The Hollow: the storybook layer.  Toadstools, layered trees,
leaf curtains, meadow flowers, carved ruins, steps and lanterns.

build(lib, STONE, LIVING, sand)   models the props into the library collection
dress(api)                        places them; api carries build_props' placement helpers
"""
import random
from sculpt import *  # noqa

RED, REDD, CREAM, SPOT = (.44, .095, .060), (.20, .030, .045), (.78, .60, .40), (.98, .86, .66)
GOLD, GOLDD = (.86, .42, .10), (.46, .15, .06)
LEAF = [((.018, .060, .050), (.055, .165, .085), (.26, .36, .11)), ((.014, .050, .062), (.040, .135, .130), (.17, .32, .24)), ((.055, .060, .025), (.21, .20, .055), (.56, .42, .13))]
AMBER = (1.0, .56, .20)

def leaf(P, p, d, up, L, W, c0, c1, glow=0.0, curl=.25):
    """one folded leaf: 4 triangles, tip lighter than the stem"""
    d = d.normalized(); s = d.cross(up)
    if s.length < 1e-3: s = d.orthogonal()
    s.normalize(); n = s.cross(d)
    a = P.add(p, c0, 0); m = p + d * L * .45
    l = P.add(m + s * W + n * W * .35, mix(c0, c1, .55), glow * .5); r = P.add(m - s * W + n * W * .35, mix(c0, c1, .55), glow * .5)
    c = P.add(m, mix(c0, c1, .35), glow * .3); t = P.add(p + d * L - n * L * curl, c1, glow)
    P.f += [[a, c, l], [a, r, c], [l, c, t], [c, r, t]]

def toadstool(P, base, H, R, bend, sd, reds=(RED, REDD), n=26):
    """fluted trunk, a broad cap with raised warts, deep gills that glow like paper"""
    rr = random.Random(sd); b = Vector(base); K = 8
    path = [b + Vector((bend[0] * (i / K) ** 2, bend[1] * (i / K) ** 2, H * i / K)) for i in range(K + 1)]
    rows = []
    for i, p in enumerate(path):
        t = i / K; r = R * (.20 + .17 * math.exp(-t * 5) + .06 * t ** 3); row = []
        for k in range(20):
            q = TAU * k / 20; fl = 1 + .13 * math.cos(q * 7 + t * 2.4) * (1 - .4 * t)
            row.append(P.add(p + Vector((math.cos(q), math.sin(q), 0)) * r * fl, mix(mix((.24, .13, .09), CREAM, .25 + .6 * t), (.95, .74, .46), .35 * (math.cos(q * 7 + t * 2.4) > .3)), .05 + .14 * t ** 2))
        rows.append(row)
    P.grid(rows, close=True)
    top = path[-1]
    P.lathe([(R * .24, -.02 * R), (R * .40, -.10 * R), (R * .37, .02 * R), (R * .22, .05 * R)], lambda t, q: (mix(CREAM, (1, .82, .55), .5 + .5 * math.cos(q * 12)), .12), 20, top - Vector((0, 0, R * .16)), .10, sd)   # skirt
    tilt = Matrix.Rotation(.22 * bend[0] / max(H, .1), 3, 'Y') @ Matrix.Rotation(-.22 * bend[1] / max(H, .1), 3, 'X'); sq = lambda p: tilt @ p
    dome = lambda a: (R * math.cos(a) ** .72, R * .50 * math.sin(a) ** 1.05 - R * .13 * math.exp(-a * 6))
    A = [math.pi / 2 * i / 10 for i in range(10)]
    P.lathe([dome(a) for a in A] + [(.01, R * .50)], lambda t, q: (mix(mix(reds[1], reds[0], smoothstep(0, .35, t)), mix(reds[0], (1, .45, .16), .55), smoothstep(.45, 1, t) * (.6 + .4 * math.sin(q * 2 + sd))), .03 + .12 * smoothstep(.12, 0, t)), n, top, .10, sd, sq)
    for i in range(17):                                              # warts sit on the skin, bigger near the crown
        a = math.asin(min(1, rr.uniform(.18, .97))); q = i * 2.39996 + rr.uniform(-.2, .2); r, z = dome(a); c = top + sq(Vector((math.cos(q) * r, math.sin(q) * r, z))); s = R * rr.uniform(.045, .105) * (.7 + .5 * math.sin(a))
        nn = sq(Vector((math.cos(q) * math.cos(a) * .6, math.sin(q) * math.cos(a) * .6, .35 + math.sin(a)))).normalized(); M = Vector((0, 0, 1)).rotation_difference(nn).to_matrix()
        ring = [P.add(c + M @ Vector((math.cos(w) * s, math.sin(w) * s * .85, 0)), mix(reds[0], SPOT, .75), .10) for w in [TAU * k / 7 for k in range(7)]]; mid = [P.add(c + M @ Vector((math.cos(w) * s * .62, math.sin(w) * s * .55, s * .38)), SPOT, .22) for w in [TAU * k / 7 for k in range(7)]]
        P.grid([ring, mid], close=True); P.f.append(mid)
    rows = []                                                        # gills
    for i, (r, z) in enumerate(((.985, -.13), (.84, -.05), (.58, .02), (.26, .0))):
        rows.append([P.add(top + sq(Vector((math.cos(TAU * k / (n * 2)) * r * R, math.sin(TAU * k / (n * 2)) * r * R, z * R - (k % 2) * R * .075 * (i in (1, 2))))), mix((.42, .15, .08), (1, .72, .40), .85 if k % 2 else .15), (.50 if k % 2 else .16) * (1 - .25 * i)) for k in range(n * 2)])
    P.grid(rows, close=True, flip=True)

def foliage(P, c, r, flat, n, pal, rr, L=.34):
    """a cloud of leaves, dark inside, light on the crown: reads as one brush dab"""
    P.blob(c, (r[0] * .50, r[1] * .50, r[2] * .14), pal[0], 0, nu=9, nv=6, rough=.3, seed=rr.random() * 9)
    for i in range(n):
        z = 1 - 2 * (i + .5) / n; a = i * 2.39996; q = math.sqrt(1 - z * z); o = Vector((math.cos(a) * q, math.sin(a) * q, z))
        p = Vector(c) + Vector((o.x * r[0], o.y * r[1], o.z * r[2])) * rr.uniform(.82, 1.06)
        lit = clamp(.5 + .5 * o.z + rr.uniform(-.22, .22)); k = mix(pal[0], pal[1], clamp(lit * 1.6)); k = mix(k, pal[2], clamp(lit * 2 - 1.05))
        leaf(P, p, o + Vector((rr.uniform(-.7, .7), rr.uniform(-.7, .7), rr.uniform(-.9, .1))), Vector((0, 0, 1)), L * rr.uniform(.7, 1.3), L * .30, mix(pal[0], k, .5), k, .05 * lit)

def tree(name, lib, mat, sd, pal, H=4.6):
    P = Part(name); rr = random.Random(sd); bark = lambda t: mix((.10, .055, .065), (.34, .20, .17), t)
    trunk = [Vector((.55 * math.sin(t * 3.4 + sd) * t, .45 * math.sin(t * 2.6 + sd * 2) * t, -.2 + H * .72 * t)) for t in [i / 9 for i in range(10)]]
    for k in range(3):                                               # three braided stems make the twist
        tw = [p + Vector((math.cos(TAU * k / 3 + i * .5), math.sin(TAU * k / 3 + i * .5), 0)) * (.26 - .018 * i) for i, p in enumerate(trunk)]
        P.tube(tw, [.27 * (1 - .07 * i) for i in range(10)], bark, ring=7, rough=.35, seed=sd + k)
    for k in range(6): a = TAU * k / 6 + rr.uniform(-.3, .3); o = Vector((math.cos(a), math.sin(a), 0)); P.tube([Vector((0, 0, .5)) + o * .2, o * .75 + Vector((0, 0, .12)), o * rr.uniform(1.2, 1.7) + Vector((0, 0, -.22))], [.22, .15, .05], bark, ring=6, rough=.4, seed=k)
    for k in range(7):
        a = k * 2.39996 + sd; s = trunk[5 + k % 5]; o = Vector((math.cos(a), math.sin(a), 0)); R = rr.uniform(1.0, 2.1) * (1 if k < 6 else .2); e = s + o * R + Vector((0, 0, rr.uniform(.3, 1.3)))
        P.tube([s, s.lerp(e, .5) + Vector((0, 0, -.15)), e], [.15, .10, .04], bark, ring=5, rough=.3, seed=k)
        w = rr.uniform(.85, 1.25); foliage(P, e + Vector((0, 0, .15)), (w * 1.25, w * 1.1, w * .50), 0, 250, pal, rr, .27)
    P.build(lib, mat)

def build(lib, STONE, LIVING, sand):
    P = Part("toadstool_red"); toadstool(P, (0, 0, -.2), 3.6, 1.9, (.5, .2), 1); toadstool(P, (1.0, -.7, -.15), 1.5, .80, (.4, -.3), 2, (GOLD, GOLDD), 18); P.build(lib, LIVING)
    P = Part("toadstool_gold"); toadstool(P, (0, 0, -.2), 2.3, 1.5, (-.35, .25), 5, (GOLD, GOLDD)); toadstool(P, (-.85, .55, -.1), 1.1, .62, (-.3, .3), 7, (RED, REDD), 16); P.build(lib, LIVING)
    P = Part("toadstool_small"); rr = random.Random(4)
    for i in range(5): a = i * 2.4; d = .12 + .13 * i; h = rr.uniform(.22, .62); toadstool(P, (math.cos(a) * d, math.sin(a) * d, -.04), h, h * .52, (math.cos(a) * .10, math.sin(a) * .10), 30 + i, (RED, REDD) if i % 2 else (GOLD, GOLDD), 10)
    P.build(lib, LIVING)
    tree("tree_blue", lib, LIVING, 3, LEAF[1]); tree("tree_green", lib, LIVING, 8, LEAF[0], 5.4)
    for nm, pal, sd in (("bush_green", LEAF[0], 2), ("bush_blue", LEAF[1], 5), ("bush_gold", LEAF[2], 9)):
        P = Part(nm); rr = random.Random(sd)
        for k in range(4): a = k * 2.4 + sd; d = 0 if k == 0 else rr.uniform(.45, .75); w = rr.uniform(.45, .7); foliage(P, (math.cos(a) * d, math.sin(a) * d, w * .55), (w, w, w * .75), 0, 150, pal, rr, .21)
        P.build(lib, LIVING)
    P = Part("leaf_curtain"); rr = random.Random(12)                 # hangs from arches, ledges and ceilings (-Z)
    for i in range(13):
        x = (i - 6) * .24 + rr.uniform(-.08, .08); y = rr.uniform(-.28, .28); H = rr.uniform(1.2, 4.6) * (1 - .05 * abs(i - 6)); N = 9; pal = LEAF[0] if i % 3 else LEAF[2]
        pts = [Vector((x + .13 * math.sin(t * 4 + i), y + .10 * math.cos(t * 3 + i * 2), .15 - H * t)) for t in [k / N for k in range(N + 1)]]
        P.tube(pts, [.022 * (1 - .6 * k / N) for k in range(N + 1)], (.06, .10, .05), ring=3)
        for k in range(int(H * 9)):
            t = (k + .5) / int(H * 9); p = pts[min(N - 1, int(t * N))].lerp(pts[min(N, int(t * N) + 1)], t * N % 1); a = k * 2.39996
            leaf(P, p, Vector((math.cos(a), math.sin(a), -1.1)), Vector((0, 0, 1)), rr.uniform(.13, .25) * (1.15 - .5 * t), .062, pal[0], mix(pal[1], pal[2], rr.random() * .8 * (1 - .4 * t)), .06)
    P.build(lib, LIVING)
    P = Part("ivy_mat"); rr = random.Random(17)                       # lies on walls and stone (+Z out)
    for i in range(210): a = i * 2.39996; r = .095 * math.sqrt(i) * rr.uniform(.8, 1.15); pal = LEAF[0] if rr.random() < .8 else LEAF[2]; leaf(P, Vector((math.cos(a) * r, math.sin(a) * r * 1.25, .02 + .14 * rr.random() * (1 - r / 1.6))), Vector((math.cos(a) * .5 + rr.uniform(-.5, .5), -1, rr.uniform(.1, .7))), Vector((0, 0, 1)), rr.uniform(.16, .30), .085, pal[0], mix(pal[1], pal[2], rr.random() * .7), .04)
    P.build(lib, LIVING)
    P = Part("ivy_column"); rr = random.Random(31)                    # climbs a pillar shaft of radius ~.6
    for i in range(330):
        z = 5.6 * rr.random() ** 1.5; a = z * 1.1 + rr.gauss(0, .55 + .5 * (z < 1.2)) + (math.pi if i % 3 == 0 else 0); o = Vector((math.cos(a), math.sin(a), 0)); pal = LEAF[0] if rr.random() < .8 else LEAF[2]
        leaf(P, o * rr.uniform(.60, .74) + Vector((0, 0, z + .2)), o * .5 + Vector((-o.y * rr.uniform(-.6, .6), o.x * rr.uniform(-.6, .6), -.9)), o, rr.uniform(.17, .30), .085, pal[0], mix(pal[1], pal[2], rr.random() * .7), .04)
    P.build(lib, LIVING)
    P = Part("grass"); rr = random.Random(21)
    for i in range(58):
        a = i * 2.39996; r = .10 * math.sqrt(i); p = Vector((math.cos(a) * r, math.sin(a) * r, -.05)); L = rr.uniform(.28, .72); d = Vector((rr.uniform(-.5, .5), rr.uniform(-.5, .5), 1.5)).normalized(); s = d.cross(Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), 0))).normalized() * .026
        b = [P.add(p - s, LEAF[1][0]), P.add(p + s, LEAF[1][0]), P.add(p + d * L * .55 + s * .7, mix(LEAF[0][1], LEAF[1][1], rr.random())), P.add(p + d * L * .55 - s * .7, LEAF[0][1]), P.add(p + d * L + Vector((d.x, d.y, -.2)) * L * .35, LEAF[2][2] if i % 4 == 0 else LEAF[1][2], .06)]
        P.f += [[b[0], b[1], b[2], b[3]], [b[3], b[2], b[4]]]
    P.build(lib, LIVING)
    P = Part("moonbells"); rr = random.Random(23)                     # white flower heads that hold light
    for i in range(24):
        a = i * 2.39996; r = .17 * math.sqrt(i); p = Vector((math.cos(a) * r, math.sin(a) * r, -.04)); H = rr.uniform(.24, .62); o = Vector((rr.uniform(-.12, .12), rr.uniform(-.12, .12), H))
        P.tube([p, p + o * .6, p + o], [.012, .010, .008], (.08, .22, .14), ring=3, caps=False)
        for k in range(rr.randint(2, 4)): q = Vector((rr.uniform(-.07, .07), rr.uniform(-.07, .07), rr.uniform(-.04, .06))); P.blob(p + o + q, rr.uniform(.030, .052), (.80, .95, 1.0), .85, nu=6, nv=4)
        if i % 2: leaf(P, p, Vector((math.cos(a), math.sin(a), .8)), Vector((0, 0, 1)), .30, .045, LEAF[1][0], LEAF[0][1])
    P.build(lib, LIVING)

    # ---- carved ruins --------------------------------------------------------
    gold = lambda p: mix(sand(p), (.52, .36, .22), .45)
    P = Part("carved_pillar"); H, r = 7.2, .62                        # fluted shaft, ringed base, leaf capital
    for k, (w, h, z) in enumerate(((1.75, .24, .24), (1.45, .16, .62))): P.box((0, 0, z), (r * w, r * w, h), gold, rough=.07, seed=k)
    P.lathe([(r * 1.35, .78), (r * 1.42, .90), (r * 1.15, 1.02), (r * 1.22, 1.12), (r * 1.0, 1.22)], lambda t, q: (gold(Vector((math.cos(q), math.sin(q), t))), 0), 28, rough=.03, seed=2)
    rows = []
    for i in range(15):
        t = i / 14; row = []
        for k in range(40): q = TAU * k / 40; fl = 1 - .085 * (k % 4 in (1, 2)) ; rr_ = r * (1 - .13 * t) * fl; p = Vector((math.cos(q) * rr_, math.sin(q) * rr_, 1.2 + t * (H - 2.6))); p += p.normalized() * .03 * wob(p, 1.7, 5); row.append(P.add(p, mix(gold(p), S(0), .55 * (k % 4 in (1, 2))), 0))
        rows.append(row)
    P.grid(rows, close=True)
    zc = H - 1.4
    P.lathe([(r * .92, zc), (r * 1.02, zc + .10), (r * .92, zc + .2), (r * 1.0, zc + .7), (r * 1.45, zc + 1.05)], lambda t, q: (gold(Vector((math.cos(q), math.sin(q), t))), 0), 28, rough=.03, seed=6)
    for tier, (n, z, l, out) in enumerate(((10, zc + .22, .55, .25), (10, zc + .55, .62, .45))):
        for k in range(n):
            q = TAU * (k + .5 * tier) / n; o = Vector((math.cos(q), math.sin(q), 0)); s = Vector((-o.y, o.x, 0)); rows = []
            for i in range(6): t = i / 5; c = o * (r * (1.0 + .28 * tier) + out * t ** 2.2) + Vector((0, 0, z + l * (t - .32 * t ** 4))); w = .17 * math.sin(math.pi * (.22 + .74 * t)); rows.append([P.add(c + s * w * e + o * .05 * (1 - abs(e)), mix(gold(c), (.72, .54, .34), .5 * t), 0) for e in (-1, 0, 1)])
            P.grid(rows)
    P.box((0, 0, H - .16), (r * 1.7, r * 1.7, .17), gold, rough=.06, seed=9); P.build(lib, STONE)
    P = Part("carved_arch"); R = 3.4                                  # two mouldings, a keystone and an echo wheel above
    for s in (1, -1):
        P.box((s * R, 0, .30), (.92, .92, .32), gold, rough=.07, seed=2 + s)
        for k in range(5): P.box((s * R, 0, 1.05 + k * .86), (.62 + .05 * (k % 2), .66, .44), gold, rough=.08, seed=k + 9 * s, n=4)
        P.box((s * R, 0, 5.32), (.90, .88, .20), gold, rough=.06, seed=5 + s)
    n = 17
    for k in range(n): a = math.pi * (k + .5) / n; c = Vector((math.cos(a) * R, 0, 5.4 + math.sin(a) * R)); P.box(c, (.60 + (.22 if k == n // 2 else .05 * (k % 2)), .66 + (.10 if k == n // 2 else 0), .315), gold, rough=.07, seed=k + 60, rot=Matrix.Rotation(-a, 3, 'Y'))
    for rad, w, y in ((R + .78, .10, .56), (R - .52, .07, .60)):
        for sy in (1, -1):
            P.tube([Vector((math.cos(math.pi * k / 26) * rad, sy * y, 5.4 + math.sin(math.pi * k / 26) * rad)) for k in range(27)], [w] * 27, (.58, .42, .27), ring=6)
    P.build(lib, STONE)
    P = Part("echo_wheel")                                            # a great carved disc, rings within rings (+Z out)
    P.lathe([(2.1, -.25), (2.1, .10), (1.95, .18), (1.80, .08), (1.35, .08), (1.28, .17), (1.12, .17), (1.05, .06), (.52, .06), (.45, .16), (.01, .20)], lambda t, q: (mix(gold(Vector((math.cos(q) * 2, math.sin(q) * 2, t))), S(0), .6 * (abs(t - .35) < .06 or abs(t - .75) < .06)), 0), 44, rough=.015, seed=3)
    for k in range(12): a = TAU * k / 12; o = Vector((math.cos(a), math.sin(a), 0)); P.box(o * 1.56 + Vector((0, 0, .11)), (.17, .055, .06), (.62, .45, .28), rough=.04, seed=k, rot=Matrix.Rotation(a, 3, 'Z'), n=2); P.blob(o * .80 + Vector((0, 0, .09)), (.10, .10, .06), AMBER, .35, nu=8, nv=5)
    P.build(lib, STONE)
    P = Part("steps")                                                 # broad worn stairs, climbing along +X
    for i in range(5): P.box((-1.6 + i * .8, .06 * math.sin(i * 2), .14 + i * .27), (.62 + .02 * i, 2.5 - .10 * i, .16 + .02 * i), gold, rough=.10, seed=i, n=6)
    P.build(lib, STONE)
    P = Part("lantern")                                               # a stone lamp still burning
    P.box((0, 0, .12), (.42, .42, .14), gold, rough=.08, seed=1); P.lathe([(.24, .2), (.15, .42), (.13, .95), (.20, 1.10), (.38, 1.20)], lambda t, q: (gold(Vector((q, t, 0))), 0), 12, rough=.05, seed=2); P.box((0, 0, 1.26), (.44, .44, .07), gold, rough=.05, seed=3)
    for a in range(4): q = TAU * (a + .5) / 4; P.box((math.cos(q) * .46, math.sin(q) * .46, 1.62), (.055, .055, .32), gold, rough=.03, seed=a, n=2)
    P.blob((0, 0, 1.58), (.20, .20, .27), (1.0, .62, .24), 1.0, nu=10, nv=8, rough=.10); rows = P.lathe([(.66, 1.92), (.58, 2.02), (.30, 2.26), (.10, 2.42), (.13, 2.52), (.02, 2.66)], lambda t, q: (gold(Vector((math.cos(q), math.sin(q), t))), 0), 4 * 3, rough=.03, seed=6); P.f.append(rows[0][::-1])
    P.build(lib, STONE)

def S(i): return ((.13, .10, .095), (.36, .31, .24))[i]

def dress_big(scatter, glow, solid, rnd):
    """trees and toadstools go in first, everything small grows around them"""
    def big(p, n, s, nm):
        H = {"toadstool_red": 3.7, "toadstool_gold": 2.3}[nm] * s; glow(p + Vector((0, 0, H * .72)), 6 * s + 2.5, (1.0, .44, .16), .50, note=rnd.randint(0, 6)); solid(p, p + Vector((0, 0, H)), .42 * s)
    trunk = lambda p, n, s, nm: solid(p, p + Vector((0, 0, 3.2 * s)), .45 * s)
    scatter("fungal_garden", ["toadstool_red", "toadstool_gold", "toadstool_red"], 13, "floor", (.75, 1.7), 3.0, .12, .06, big)
    scatter("fungal_garden", ["tree_blue", "tree_green", "tree_blue"], 8, "floor", (.8, 1.35), 4.2, .05, .05, trunk)
    scatter("great_hollow", ["tree_blue", "tree_green", "tree_green"], 8, "floor", (.8, 1.45), 6.0, .05, .05, trunk, keep=lambda p: abs(p.y + 2) > 7)
    scatter("great_hollow", ["toadstool_red", "toadstool_gold"], 6, "floor", (.6, 1.1), 5.0, .12, .06, big)

def dress(put, ray, down, scatter, glow, solid, on, rnd, markers):
    warm = (1.0, .52, .20)
    def lamp(x, y, s=1.0, z=-4):
        h = down(x, y, z)
        if h and h[0].z > -15.65: p = h[0] - Vector((0, 0, .05)); put("lantern", p, (0, 0, 1), s, rnd.uniform(0, 6)); glow(p + Vector((0, 0, 1.6 * s)), 9 * s, warm, .85, 0, amp=.10); solid(p, p + Vector((0, 0, 2 * s)), .35 * s)
    def drape(name, c, z, s=1.0, spin=0.0): put(name, c, z, s, spin)
    # --- The Old Song: a colonnade you fly through ---
    mx, my, mz = markers["monument"]
    for i, dx in enumerate((-15.5, -10.2, -4.8, 1.2)):
        for sy in (1, -1):
            x, y = mx + dx, my + sy * (8.6 - .5 * i); p = on("carved_pillar", x, y, 1.0 + .12 * ((i + (sy > 0)) % 2), rnd.uniform(0, 6), 6.8, (.02 * sy, .015, 1), .62)
            if p: put("ivy_column", p, (.02 * sy, .015, 1), 1.0, rnd.uniform(0, 6)); i % 2 == 0 and put("leaf_curtain", p + Vector((0, 0, 7.0)), (0, 0, 1), .75, rnd.uniform(0, 6))
    for dx, s in ((-15.6, 1.12), (-4.6, .92)):
        p = on("carved_arch", mx + dx, my, s, math.pi / 2)
        if p:
            for sy in (1, -1): solid(p + Vector((0, sy * 3.4 * s, 0)), p + Vector((0, sy * 3.4 * s, 5.2 * s)), .7); put("leaf_curtain", p + Vector((.1, sy * 1.9 * s, 8.35 * s)), (0, 0, 1), .8, math.pi / 2 + sy * .2)
    for dx, sy in ((-13, 1), (-13, -1), (-7.5, 1), (-7.5, -1), (-2, 1), (-2, -1)): lamp(mx + dx, my + sy * 3.3, 1.0)
    on("steps", mx - 17.8, my, 1.15, 0)
    h = ray((mx - 2, my, -4), (1, 0, .12))
    if h: put("echo_wheel", h[0] + h[1] * .25, h[1], 2.0, .2); glow(h[0] + h[1] * 2.5, 13, warm, .8, note=0)
    # --- Weeping Falls: a drowned temple round the pool ---
    px, py, pz = markers["pool"]
    for i, (a, r) in enumerate(((.15, 15.5), (.95, 15), (2.25, 15), (2.95, 16), (3.7, 15.5), (5.7, 15.5))):
        x, y = px + math.cos(a) * r * 1.12, py + math.sin(a) * r * .86; h = down(x, y, -6)
        if h: p = h[0] - Vector((0, 0, .5)); put("carved_pillar", p, (rnd.uniform(-.05, .05), rnd.uniform(-.05, .05), 1), 1.35, i); solid(p, p + Vector((0, 0, 9)), .85); put("leaf_curtain", p + Vector((0, 0, 9.5)), (0, 0, 1), 1.0, i); put("ivy_column", p, (0, 0, 1), 1.36, i)
    for a in (3.95, 4.5, 5.2):
        x, y = px + math.cos(a) * 16.5, py + math.sin(a) * 13.0; h = down(x, y, -8)
        if h: put("steps", h[0] - Vector((0, 0, .7)), (0, 0, 1), 1.25, a + rnd.uniform(-.1, .1)); a != 4.5 and lamp(x + 2.6, y - .8, 1.05)
    # --- storybook growth ---
    scatter("fungal_garden", ["bush_blue", "bush_green", "toadstool_small"], 42, "floor", (.7, 1.5), 1.2, .4, .05)
    scatter("fungal_garden", ["grass", "grass", "moonbells"], 190, "floor", (.8, 1.6), .62, .6, 0)
    scatter("fungal_garden", ["leaf_curtain"], 24, "ceil", (.9, 1.6), 1.7, .05, 0)
    scatter("fungal_garden", ["ivy_mat"], 26, "wall", (.8, 1.7), 1.5, 1, 0, flat=.4)
    scatter("great_hollow", ["bush_green", "bush_blue", "bush_gold", "toadstool_small"], 62, "floor", (.7, 1.5), 1.5, .4, .05)
    scatter("great_hollow", ["grass", "moonbells", "grass"], 210, "floor", (.8, 1.7), .62, .6, 0, keep=lambda p: wob(p, .10, 7) > -.10)
    scatter("great_hollow", ["leaf_curtain"], 44, "ceil", (1.1, 2.3), 2.0, .05, 0)
    scatter("great_hollow", ["ivy_mat"], 46, "wall", (1.0, 2.2), 2.0, 1, 0, flat=.45)
    scatter("mural_room", ["moonbells", "grass"], 8, "floor", (.6, 1.0), .8, .5, 0)
    scatter("roost", ["grass", "moonbells"], 9, "floor", (.6, 1.0), .8, .5, 0)
    # small life along the way in, so the first minutes already have colour
    for x in range(6, 52, 3):
        h = ray((x, 0 if x < 10 else 2.2 * math.sin((x - 8) * .28), -1.0), (rnd.uniform(-.3, .3), rnd.choice((-1, 1)) * rnd.uniform(.2, .9), -1))
        if h and h[1].z > .5: put(rnd.choice(("moonbells", "grass", "toadstool_small", "bush_blue")), h[0], Vector((0, 0, 1)).lerp(h[1], .6), rnd.uniform(.55, .9), x)
