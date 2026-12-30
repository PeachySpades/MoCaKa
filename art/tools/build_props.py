"""The modular prop library of The Hollow and its placement in the cave.

Outputs: art/blender/hollow_props.blend, assets/hollow/props.glb, assets/hollow/scatter.json
"""
import os, sys, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sculpt import *  # noqa
from mathutils.bvhtree import BVHTree
import hollow_layout as L
import painted_props

sc = reset_scene(); lib = bpy.data.collections.new("Props"); sc.collection.children.link(lib)
STONE = vc_material("stone", .9); LIVING = vc_material("living", .6); CRYSTAL = vc_material("crystal", .12)
R0, R1, R2 = (.075, .085, .115), (.17, .18, .20), (.30, .27, .23)          # slate, dry slate, sediment
S0, S1 = (.17, .145, .115), (.36, .31, .24)                                # ruin sandstone
TEAL, AQUA, VIOLET, AMBER = (.12, .34, .30), (.52, .74, .60), (.34, .24, .62), (1.0, .52, .16)     # muted: light comes from the baked lamps, not from paint
rnd = random.Random(3)

# ---- rock -------------------------------------------------------------------
def drip(name, H, r, seed, up=False, twins=0):
    P = Part(name); rr = random.Random(seed)
    def one(x, y, H, r, sd):
        N = 15; prof = []
        for i in range(N + 1):
            t = i / N; ring = .07 * math.sin(t * 34 + sd) * (1 - t)
            prof.append((max(.012, r * ((1 - t) ** (1.25 if not up else .85) * (1 + ring) + .22 * math.exp(-t * 9))), t * H))
        if not up: prof = [(a, -b) for a, b in prof]
        P.lathe(prof, lambda t, q: (mix(mix(R0, R1, .5 + .5 * math.sin(t * 34 + sd)), R2, (.55 if up else .30) * t), 0), 11, (x, y, 0), .20, sd, flip=not up)
    one(0, 0, H, r, seed)
    for k in range(twins):
        a = rr.uniform(0, TAU); one(math.cos(a) * r * 1.1, math.sin(a) * r * 1.1, H * rr.uniform(.28, .6), r * rr.uniform(.35, .6), seed + k + 1)
    P.build(lib, STONE)
drip("stalactite_a", 2.4, .34, 1, twins=2); drip("stalactite_b", 1.5, .22, 5, twins=3); drip("stalactite_c", 3.6, .42, 9, twins=1)
drip("stalagmite_a", 1.5, .42, 12, True, 2); drip("stalagmite_b", .8, .34, 15, True, 3)
for nm, sd, sh in (("boulder_a", 2, (1, .8, .62)), ("boulder_b", 8, (.75, 1, .5))):
    P = Part(nm); P.blob((0, 0, .15), sh, lambda d: mix(R0, R2, .25 + .6 * max(0, d.z)), nu=16, nv=11, rough=.55, seed=sd); P.build(lib, STONE)

# ---- living things ----------------------------------------------------------
def shroom(P, base, H, cap, bend, sd, stem=.09, flat=.42, hue=0.0, n=22):
    rr = random.Random(sd); b = Vector(base); glowc = mix(AQUA, (.55, .75, 1), hue); capc = mix((.030, .13, .15), (.09, .06, .20), hue)
    path = [b + Vector((bend[0] * t * t, bend[1] * t * t, H * t)) for t in [i / 7 for i in range(8)]]
    P.tube(path, [stem * H * (1.35 - .75 * t + .5 * math.exp(-t * 7)) for t in [i / 7 for i in range(8)]], lambda t: mix((.20, .24, .22), (.34, .50, .47), t), lambda t: .05 + .30 * t ** 3, ring=8, rough=.25, seed=sd)
    top = path[-1]; tilt = Matrix.Rotation(.28 * bend[0] / max(H, .1), 3, 'Y') @ Matrix.Rotation(-.28 * bend[1] / max(H, .1), 3, 'X')
    sq = lambda p: tilt @ p; spots = [(rr.uniform(.2, .85), rr.uniform(0, TAU), rr.uniform(.10, .22)) for _ in range(9)]
    def cc(t, q):
        g = 0; r = math.sin(min(1, t) * math.pi / 2)
        for sr, sa, sz in spots:
            d = math.hypot(math.cos(q) * (1 - t) - math.cos(sa) * sr, math.sin(q) * (1 - t) - math.sin(sa) * sr); g = max(g, smoothstep(sz, sz * .4, d))
        rim = smoothstep(.16, 0, t); return mix(mix(capc, (.10, .34, .34), rim * .8), glowc, g * .8), .55 * g + .35 * rim
    prof = [(cap * math.cos(a) ** .8 * (1 + .04 * math.sin(a * 9)), cap * flat * math.sin(a) - cap * .10 * math.exp(-a * 7)) for a in [math.pi / 2 * i / 9 for i in range(9)]] + [(.01, cap * flat)]
    P.lathe(prof, cc, n, top, .12, sd, sq)
    # gills: radial pleats that hold the light
    prof2 = [(cap * .99, -cap * .10), (cap * .86, -cap * .02), (cap * .60, cap * .06), (cap * .30, cap * .07), (stem * H * .5, -cap * .04)]
    rows = []
    for i, (r, zz) in enumerate(prof2):
        row = []
        for k in range(n * 2):
            q = TAU * k / (n * 2); pl = (k % 2) * cap * .055 * (1 if 0 < i < 4 else 0)
            p = tilt @ Vector((math.cos(q) * r, math.sin(q) * r, zz - pl)); g = (.75 if k % 2 else .28) * (1 - .35 * i / 4)
            row.append(P.add(top + p, mix(TEAL, glowc, .7 if k % 2 else .2), g))
        rows.append(row)
    P.grid(rows, close=True, flip=True)
P = Part("shroom_tall"); shroom(P, (0, 0, -.15), 4.2, 1.75, (.55, .25), 1, .062); shroom(P, (.55, -.35, -.1), 2.1, .85, (.5, -.45), 2, .075); P.build(lib, LIVING)
P = Part("shroom_wide"); shroom(P, (0, 0, -.15), 2.2, 1.95, (-.25, .2), 4, .10, .30, .35); shroom(P, (-.6, .4, -.1), 1.1, .62, (-.35, .3), 5, .1, .5, .35); P.build(lib, LIVING)
P = Part("shroom_small")
for i in range(5):
    a = rnd.uniform(0, TAU); d = rnd.uniform(.05, .5); h = rnd.uniform(.16, .52); shroom(P, (math.cos(a) * d, math.sin(a) * d, -.04), h, h * rnd.uniform(.35, .55), (math.cos(a) * h * .3, math.sin(a) * h * .3), 20 + i, .09, .7, rnd.random() * .6, 9)
P.build(lib, LIVING)
P = Part("shelf_fungus")                      # grows out of walls, along +Z of the prop
for i in range(6):
    z = i * .34 - .8; r = rnd.uniform(.28, .62); x = rnd.uniform(-.25, .25); rows = []
    for e, (k, dz, g) in enumerate([(.15, .05, 0), (.8, .05, .1), (1, 0, .7), (.8, -.05, .55), (.15, -.09, .3)]):
        rows.append([P.add((x + math.cos(q) * r * k, z, math.sin(q) * r * k * 1.1) if False else (x + math.cos(q) * r * k, z + dz * 1.4, math.sin(q) * r * k * 1.1 - .05), mix((.10, .15, .16), AQUA, g), g * .7) for q in [math.pi * j / 9 for j in range(10)]])
    P.grid(rows)
P.build(lib, LIVING)
P = Part("fern")
for i in range(9):
    a = TAU * i / 9 + rnd.uniform(-.2, .2); H = rnd.uniform(.7, 1.15); o = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-o.y, o.x, 0)); N = 11; rows = []
    for k in range(N + 1):
        t = k / N; c = o * H * (.10 + .75 * t) + Vector((0, 0, H * (1.25 * t - .95 * t * t))); wd = .115 * H * math.sin(math.pi * min(1, .12 + t * .9)) * (1 if k % 2 else .42)
        rows.append([P.add(c + s * wd * e - Vector((0, 0, abs(e) * wd * .4)), mix((.02, .11, .10), AQUA, t ** 3 * .8 + .1 * (e == 0)), .55 * t ** 3 + (.10 if e == 0 else 0)) for e in (-1, 0, 1)])
    P.grid(rows)
P.build(lib, LIVING)
P = Part("glowvine")                          # hangs from ceilings (-Z), beads of light
for i in range(7):
    x, y = rnd.uniform(-.7, .7), rnd.uniform(-.7, .7); H = rnd.uniform(1.4, 4.2); N = 8
    pts = [Vector((x + .10 * math.sin(t * 5 + i), y + .10 * math.cos(t * 4 + i * 2), .1 - H * t)) for t in [k / N for k in range(N + 1)]]
    P.tube(pts, [.020 * (1 - .6 * k / N) for k in range(N + 1)], (.05, .16, .15), lambda t: .05 + .1 * t, ring=4)
    for k in range(3, N + 1): P.blob(pts[k], .030 + .030 * (k / N) ** 2, AQUA, .45 + .5 * (k / N), nu=6, nv=4)
P.build(lib, LIVING)
def roots(name, sd, n, H, r0):
    P = Part(name); rr = random.Random(sd)
    def grow(p, d, L, r, depth):
        N = 9; pts = [Vector(p)]; d = Vector(d)
        for k in range(N):
            d = (d + Vector((wob(pts[-1], .7, sd), wob(pts[-1], .7, sd + 5), wob(pts[-1], .5, sd + 9) * .5)) * .55 + Vector((0, 0, -.10))).normalized(); pts.append(pts[-1] + d * L / N)
        P.tube(pts, [r * (1 - .86 * (k / N) ** 1.2) for k in range(N + 1)], lambda t: mix((.13, .085, .060), (.26, .19, .14), t), ring=7 if depth == 0 else 5, rough=.5, seed=sd)
        if depth < 2:
            for _ in range(2 if depth else 3): k = rr.randint(2, N - 2); a = rr.uniform(0, TAU); grow(pts[k], d * .5 + Vector((math.cos(a), math.sin(a), -.35)), L * .5, r * (1 - .8 * k / N) * .62, depth + 1)
    for i in range(n): a = TAU * i / n + rr.uniform(-.4, .4); grow((math.cos(a) * r0 * 1.6, math.sin(a) * r0 * 1.6, .35), (math.cos(a) * .5, math.sin(a) * .5, -1), H * rr.uniform(.7, 1.1), r0, 0)
    P.build(lib, STONE)
roots("root_a", 2, 3, 5.0, .22); roots("root_b", 6, 2, 3.0, .13)

# ---- crystals ---------------------------------------------------------------
def cluster(name, sd, n, H, w, c0, c1, g):
    P = Part(name); rr = random.Random(sd)
    for i in range(n):
        a = rr.uniform(0, TAU); t = (i / n) ** .8; ln = H * (1 - .72 * t) * rr.uniform(.85, 1.1); d = Vector((math.cos(a) * t * 1.05, math.sin(a) * t * 1.05, 1))
        P.crystal((math.cos(a) * t * w * 2.6, math.sin(a) * t * w * 2.6, -.2), d, ln, w * (1 - .5 * t) * rr.uniform(.8, 1.15), c0, c1, .02, g, seed=sd * 50 + i)
    P.build(lib, CRYSTAL, flat=True)
cluster("crystal_a", 1, 11, 2.6, .30, (.10, .08, .19), (.44, .36, .66), .10)
cluster("crystal_b", 2, 7, 4.6, .50, (.08, .10, .20), (.40, .48, .74), .08)
cluster("crystal_c", 3, 13, 1.1, .13, (.09, .16, .19), (.46, .70, .72), .12)
P = Part("crystal_shard"); P.crystal((0, 0, -.2), (0, 0, 1), .5, .09, (.2, .1, .4), (.6, .4, 1), .2, .6, 5, 4); P.build(lib, CRYSTAL, flat=True)
P = Part("crystal_veil")                      # fills the Chimney: interlocking blades around a ring
for i in range(46):
    a = i * 2.39996; r = 4.0 * math.sqrt((i + .5) / 46); c = Vector((math.cos(a) * r, math.sin(a) * r, 0)); d = Vector((-math.cos(a) * .55 + rnd.uniform(-.5, .5), -math.sin(a) * .55 + rnd.uniform(-.5, .5), rnd.choice((-1, 1)) * .75))
    P.crystal(c - d.normalized() * .9, d, rnd.uniform(1.7, 2.7), rnd.uniform(.26, .46), (.16, .07, .36), (.62, .40, 1.0), .10, .38, seed=300 + i)
P.build(lib, CRYSTAL, flat=True)
P = Part("starseed")
for i in range(14):
    y = 1 - (i + .5) * 2 / 14; r = math.sqrt(1 - y * y); a = i * 2.39996; P.crystal((0, 0, 0), (math.cos(a) * r, math.sin(a) * r, y), .30 if i % 2 else .42, .052, (.55, .35, 1), (.95, .88, 1), .8, 1.0, 5, i)
P.build(lib, CRYSTAL, flat=True)

# ---- ruins: the singers carved sound itself, rings within rings ----------------
sand = lambda p: mix(S0, S1, .5 + .55 * wob(p, 1.4, 2) + .2 * wob(p, 5, 3))
def rings(P, c, nrm, up, radii, w=.05, glow=.75, span=TAU, start=0, col=AMBER, depth=.02):
    nrm = Vector(nrm).normalized(); up = Vector(up).normalized(); s = up.cross(nrm); c = Vector(c) + nrm * depth
    for r in radii:
        N = max(16, int(26 * span / TAU)); rows = [[P.add(c + (s * math.cos(q) + up * math.sin(q)) * rr, col, glow) for rr in (r - w / 2, r + w / 2)] for q in [start + span * k / N for k in range(N + 1)]]; P.grid(rows, flip=True)
def column(P, H, r, sd, broken=False, base=Vector((0, 0, 0))):
    P.box(base + Vector((0, 0, .14)), (r * 1.55, r * 1.55, .2), sand, rough=.10, seed=sd); N = 15; prof = []
    for i in range(N + 1): t = i / N; prof.append((r * (1.05 - .16 * t + .05 * (math.sin(t * 21) > .93)), .3 + t * (H - .3)))
    rows = P.lathe(prof, lambda t, q: (mix(sand(Vector((math.cos(q), math.sin(q), t * 6 + sd))), S0, .5 * (math.cos(q * 9) > .55)), 0), 18, base, .05, sd)
    if broken:
        for k, i in enumerate(rows[-1]): P.v[i].z += .55 * wob((math.cos(k), math.sin(k * .7), sd), 2, sd) + .3 * math.cos(TAU * k / 18)
        cc = P.add(sum((P.v[i] for i in rows[-1]), Vector()) / 18 - Vector((0, 0, .15)), S1); P.f += [[rows[-1][k], rows[-1][(k + 1) % 18], cc] for k in range(18)]
    else: P.box(base + Vector((0, 0, H + .12)), (r * 1.5, r * 1.5, .22), sand, rough=.10, seed=sd + 1)
P = Part("pillar"); column(P, 5.6, .55, 1); P.build(lib, STONE)
P = Part("pillar_broken"); column(P, 2.7, .58, 4, True); P.box((1.25, .35, .28), (.42, .36, .3), sand, rough=.2, seed=9, rot=Matrix.Rotation(.5, 3, 'X') @ Matrix.Rotation(.4, 3, 'Z')); P.build(lib, STONE)
P = Part("arch"); n = 15; R = 2.7            # voussoirs, one missing
for s in (1, -1):
    for k in range(4): P.box((s * R, 0, .42 + k * .84), (.52, .58, .42), sand, rough=.12, seed=k + 10 * s)
for k in range(n):
    if k == 10: continue
    a = math.pi * (k + .5) / n; P.box((math.cos(a) * R, 0, 3.35 + math.sin(a) * R), (.50 + .06 * (k % 2), .58, .285), sand, rough=.10, seed=k + 40, rot=Matrix.Rotation(-(a), 3, 'Y'))
P.build(lib, STONE)
P = Part("slab"); P.box((0, 0, 0), (1.5, 1.05, .20), sand, rough=.14, seed=3, n=5); P.build(lib, STONE)
P = Part("rubble")
for i in range(8): P.box((rnd.uniform(-1.1, 1.1), rnd.uniform(-1.1, 1.1), .12), (rnd.uniform(.12, .38), rnd.uniform(.12, .34), rnd.uniform(.1, .24)), sand, rough=.14, seed=i, rot=Matrix.Rotation(rnd.uniform(0, 3), 3, 'Z') @ Matrix.Rotation(rnd.uniform(-.5, .5), 3, 'X'))
P.build(lib, STONE)
P = Part("glyph_stone")                       # a leaning ear-shaped stone, ringed like an echo
def ear_prof(u): return .95 * math.sin(math.pi * min(1, .22 + .78 * u)) ** .62 * (1 - .22 * u) + .03
rows = []
for i in range(15):
    u = i / 14; row = []
    for k in range(16):
        q = TAU * k / 16; w = ear_prof(u); p = Vector((math.cos(q) * w * .82, math.sin(q) * .27 * (1 - .4 * u), -.2 + 2.5 * u)); p += p.normalized() * .05 * wob(p, 2.2, 4); row.append(P.add(p, sand(p), 0))
    rows.append(row)
P.grid(rows, close=True); P.f.append(rows[-1][:])
for s in (1, -1): rings(P, (0, 0, 1.15), (0, s, 0), (0, 0, 1), (.13, .27, .41, .55), .042, 1.0, depth=.275); rings(P, (0, 0, .32), (0, s, 0), (0, 0, 1), (.16,), .035, .8, math.pi, 0, depth=.30)
P.build(lib, STONE)
P = Part("monument")                          # The Old Song: a great stone bat, wings raised around a hollow ring
P.box((0, 0, .18), (3.1, 1.7, .32), sand, rough=.12, seed=1, n=6); P.box((0, 0, .72), (2.3, 1.2, .28), sand, rough=.10, seed=2, n=6)
P.blob((0, 0, 2.15), (.78, .55, 1.3), sand, rough=.10, seed=2, nu=18, nv=14); P.blob((0, -.12, 3.75), (.62, .52, .56), sand, rough=.08, seed=4, nu=18, nv=12)
for s in (1, -1):
    P.crystal((s * .32, 0, 4.0), (s * .36, .05, 1), 1.35, .27, S0, S1, 0, 0, 7, 3 + s); P.blob((s * .22, -.58, 3.82), (.13, .07, .16), AMBER, .7, nu=10, nv=6)
    for k, (tx, tz) in enumerate(((3.05, 6.1), (3.55, 4.5), (3.15, 2.9), (2.2, 1.6))):
        P.tube([(s * .5, .05, 2.9), (s * (1.5 + .1 * k), .12, 4.6 - .55 * k), (s * tx, 0, tz)], [.24, .17, .06], S1, ring=7, rough=.3, seed=k)
    arm = [Vector((s * .5, .1, 2.9)), Vector((s * 1.55, .16, 4.55)), Vector((s * 3.05, .04, 6.1))]; tips = [Vector((s * x, .04, z)) for x, z in ((3.05, 6.1), (3.55, 4.5), (3.15, 2.9), (2.2, 1.6), (.62, 1.3))]
    for k in range(4):
        a0 = arm[1] if k < 3 else arm[1]; rows = []
        for i in range(6):
            u = i / 5; rows.append([P.add(a0.lerp(tips[k], u).lerp(a0.lerp(tips[k + 1], u), j / 5) * 1.0 + (a0 - tips[k]) * .16 * u * math.sin(math.pi * j / 5) + Vector((0, .05, 0)), sand((k, i * .4, j * .3)), 0) for j in range(6)])
        P.grid(rows)
rings(P, (0, -.55, 2.2), (0, -1, 0), (0, 0, 1), (.16, .32, .48), .05, .9, depth=.05)
P.build(lib, STONE)
P = Part("moon_gate"); R = 3.9                 # a round stone door carved with phases of the moon
prof = [(R, -.32), (R, .32)]; rows = P.lathe([(.01, -.36), (R * .5, -.36), (R * .92, -.34), (R, -.2), (R, .2), (R * .92, .34), (R * .5, .36), (.01, .36)], lambda t, q: (sand((math.cos(q) * 3, math.sin(q) * 3, t)), 0), 40, rough=.015, seed=2)
for sgn in (1, -1):
    rings(P, (0, 0, 0), (0, 0, sgn), (0, 1, 0), (1.05, 1.32, 2.5, 3.35), .08, .55, depth=.37)
    for k in range(8): a = TAU * k / 8; rings(P, (math.cos(a) * 1.92, math.sin(a) * 1.92, 0), (0, 0, sgn), (0, 1, 0), (.24,), .16 if k % 4 else .4, .8, math.pi * (.35 + .235 * min(k, 8 - k)), a, depth=.38)
for i in range(len(P.v)): v = P.v[i]; P.v[i] = Vector((v.x, -v.z, v.y))      # stand it up, facing -Y
P.build(lib, STONE)
P = Part("mural")                             # pale clay bats in flight, on walls (+Z out of the wall)
def painted(cx, cy, s, a, g):
    pts = [(0, .30), (.10, .20), (.22, .24), (.55, .42), (1.0, .30), (.80, .12), (.70, -.06), (.52, .02), (.38, -.12), (.22, -.04), (.10, -.26), (0, -.34)]; pts += [(-x, y) for x, y in pts[-2:0:-1]]
    M = Matrix.Rotation(a, 3, 'Z'); ids = [P.add(Vector((cx, cy, 0)) + M @ Vector((x * s, y * s, 0)), (.80, .72, .60), g) for x, y in pts]; c = P.add((cx, cy, 0), (.80, .72, .60), g); P.f += [[ids[(k + 1) % len(ids)], ids[k], c] for k in range(len(ids))]
for i in range(34): a = i * 2.39996; r = .28 * math.sqrt(i) + .25; painted(math.cos(a) * r, math.sin(a) * r * .8, .13 + .24 * rnd.random(), a + math.pi / 2 + rnd.uniform(-.4, .4), .10)
P.f = [f[::-1] for f in P.f]; P.build(lib, STONE)
P = Part("glowmoth")                          # tiny lantern moth, wings along X so the game can beat them
P.blob((0, .0, 0), (.022, .058, .022), (.9, .95, .8), .9, nu=8, nv=6)
for s in (1, -1):
    for (x, y, ry) in ((.15, -.055, .075), (.115, .065, .055)):
        c = P.add((s * .015, y * .3, .008), (.5, .95, .9), .7); ring = [P.add((s * (x * .55 + math.cos(q) * x * .5), y + math.sin(q) * ry, .012), mix(AQUA, (.9, 1, .85), .5 + .5 * math.cos(q)), .55) for q in [TAU * k / 10 for k in range(10)]]
        P.f += [[c, ring[k], ring[(k + 1) % 10]] for k in range(10)]
P.build(lib, LIVING)

painted_props.build(lib, STONE, LIVING, sand)

tot = 0
for o in lib.objects: n = sum(len(p.vertices) - 2 for p in o.data.polygons); tot += n; print("prop", o.name, n, "tris")
print("props total", len(lib.objects), tot)
bpy.ops.object.select_all(action='DESELECT')
for o in lib.objects: o.select_set(True)
export_glb(os.path.join(ASSET_DIR, "props.glb"), selected=True, animations=False, extra=dict(export_vertex_color='ACTIVE'))

# =============================================================================
# Placement: rays from inside each space land on the real cave mesh
cave = os.path.join(BLEND_DIR, "hollow_cave.blend")
with bpy.data.libraries.load(cave, link=True) as (src, dst): dst.objects = [o for o in src.objects if o.startswith("cave_")]
vs, fs, lum = [], [], []
for o in dst.objects:
    k = len(vs); vs += [v.co.copy() for v in o.data.vertices]; lum += [max(d.vector) for d in o.data.attributes['_LIGHT'].data]; fs += [[i + k for i in p.vertices] for p in o.data.polygons]
from mathutils.kdtree import KDTree
kd = KDTree(len(vs)); [kd.insert(v, i) for i, v in enumerate(vs)]; kd.balance()
def lit(p): q = kd.find_n(p, 4); return sum(lum[i] for _, i, _ in q) / 4       # how much of the painted light lands here
SHADE_OK = ("stalactite", "stalagmite", "boulder", "root", "crystal", "rubble", "slab", "hero")
bvh = BVHTree.FromPolygons(vs, fs); print("cave bvh", len(fs))
C = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1))); Ci = C.inverted()
inst, glows, solids, placed = {}, [], [], []
def put(name, p, z=(0, 0, 1), scale=1.0, spin=0.0, sxyz=None):
    M = Matrix.Translation(Vector(p)) @ Vector((0, 0, 1)).rotation_difference(Vector(z).normalized()).to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, 'Z') @ Matrix.Diagonal((*(sxyz or (scale,) * 3), 1))
    G = C @ M @ Ci; inst.setdefault(name, []).extend(round(G[r][c], 4) for c in range(4) for r in range(4))
    o = bpy.data.objects.new("i_" + name, bpy.data.objects[name].data); o.matrix_world = M; dress.objects.link(o)
def glow(p, radius, color, base, react=1, note=None, amp=.15):
    g = {"pos": to_game(p), "radius": radius, "color": color, "base": base, "amp": amp, "react": react}
    if note is not None: g["note"] = note
    glows.append(g)
def solid(a, b, r): solids.append({"a": to_game(a), "b": to_game(b), "r": r})
def ray(o, d, far=90):
    h = bvh.ray_cast(Vector(o), Vector(d).normalized(), far)
    if h[0] is None: return None
    n = h[1] if h[1].dot(Vector(d)) < 0 else -h[1]; return h[0], n
def down(x, y, z): return ray((x, y, z), (0, 0, -1))
dress = bpy.data.collections.new("Dressing"); sc.collection.children.link(dress)
rnd = random.Random(21)
def scatter(space, names, count, kind, scale, gap, align=.5, sink=.1, cb=None, keep=None, flat=0):
    """kind: floor / ceil / wall"""
    c, r = L.CAVERNS[space][0], L.CAVERNS[space][1]; ok = 0
    for _ in range(count * 30):
        if ok >= count: break
        o = Vector([c[i] + rnd.uniform(-.75, .75) * r[i] * (.8 if i < 2 else .25) for i in range(3)])
        d = Vector((rnd.gauss(0, .5), rnd.gauss(0, .5), {"floor": -1, "ceil": 1, "wall": 0}[kind])) if kind != "wall" else Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.uniform(-.3, .3)))
        h = ray(o, d)
        if not h: continue
        p, n = h; nz = n.z
        if (kind == "floor" and nz < .72) or (kind == "ceil" and nz > -.6) or (kind == "wall" and abs(nz) > .45): continue
        if space == "great_hollow" and kind == "floor" and p.z < -15.7: continue            # not under water
        if keep and not keep(p): continue
        # plants gather where light reaches, in drifts, and leave the dark rock bare
        if not names[0].startswith(SHADE_OK) and space in ('great_hollow', 'fungal_garden') and rnd.random() > min(1, .10 + 2.2 * lit(p)) * (1 if wob(p, .16, 5) > -.05 else .25): continue
        s = rnd.uniform(*scale)
        if flat:                                      # flat pieces only go where the rock really is flat
            u = n.orthogonal().normalized(); v = n.cross(u)
            if any(bvh.find_nearest(p + (u * a + v * b) * s * 1.1)[3] > flat for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))): continue
        if any((p - q).length < gap * (s + t) * .5 for q, t in placed): continue
        placed.append((p.copy(), s)); nm = rnd.choice(names)
        up = Vector((0, 0, 1 if kind == "floor" else -1)); z = n if kind == "wall" else up.lerp(n, align)
        if kind == "ceil": z = -z                     # hanging props are modelled pointing down
        put(nm, p - n * sink * s, z, s, rnd.uniform(0, TAU)); ok += 1
        if cb: cb(p, n, s, nm)
    print("scatter", space, names, ok)
off = lambda k: (lambda p, n, s, nm: k(p + n * .9 * s, s, nm))
# hero rocks, sculpted by hand in Blender (hero_rocks.blend): the few big shapes the eye rests on
hero_lib = bpy.data.collections.new("HeroRocks"); sc.collection.children.link(hero_lib)
with bpy.data.libraries.load(os.path.join(BLEND_DIR, "hero_rocks.blend"), link=False) as (src, dst): dst.objects = [n for n in src.objects if n.startswith("hero_")]
for o in dst.objects: hero_lib.objects.link(o)
def off_route(p, r=5.5):
    best = 1e9
    for a, b in zip(L.GUIDE[:-1], L.GUIDE[1:]):
        a, b = Vector(a), Vector(b); d = b - a; t = max(0, min(1, (p - a).dot(d) / d.length_squared)); best = min(best, (p - a - d * t).length)
    return best > r
up_ = lambda h, r: (lambda p, n, s, nm: solid(p + Vector((0, 0, r * s * .5)), p + Vector((0, 0, h * s)), r * s))
scatter("great_hollow", ["hero_ledges"], 6, "floor", (.8, 1.25), 9, 0, .12, up_(3.0, 2.1), keep=lambda p: off_route(p, 7) and abs(p.y) > 13)
scatter("great_hollow", ["hero_fin"], 5, "floor", (.8, 1.5), 9, .15, .12, up_(4.0, 1.0), keep=off_route)
scatter("great_hollow", ["hero_drip"], 7, "ceil", (.8, 1.5), 8, 0, .10, lambda p, n, s, nm: solid(p, p - Vector((0, 0, 4.6 * s)), 1.0 * s), keep=off_route)
scatter("great_hollow", ["hero_shore"], 7, "floor", (.8, 1.2), 6, .1, .05, keep=lambda p: p.z < -12.5)
scatter("great_hollow", ["hero_boulder"], 12, "floor", (.6, 1.5), 4, .3, .10, up_(.7, .9), keep=lambda p: off_route(p, 4))
scatter("fungal_garden", ["hero_ledges", "hero_fin"], 3, "floor", (.6, .85), 8, 0, .12, up_(2.6, 1.6), keep=lambda p: off_route(p, 4))
for x, y, s, a in ((81, 25.5, 1.0, .15), (103, 25.5, 1.15, -.2)):
    h = ray((x, y, 2), (0, 0, 1))
    if h: put("hero_curtain", h[0] + Vector((0, 0, .7 * s)), (0, 0, 1), s, a); [solid(h[0] + Vector((k * 2.2 * s, 0, 0)), h[0] + Vector((k * 1.8 * s, 0, -6.5 * s)), .8 * s) for k in (-1, 0, 1)]
painted_props.dress_big(scatter, glow, solid, rnd)
# Glowcap Garden
def big(p, n, s, nm):
    H = (4.2 if nm == "shroom_tall" else 2.2) * s; glow(p + Vector((0, 0, H * .82)), 8.5 * s + 2, (.13, .62, .56), .85, note=rnd.randint(0, 6)); solid(p, p + Vector((0, 0, H)), .32 * s)
scatter("fungal_garden", ["shroom_tall", "shroom_tall", "shroom_wide"], 9, "floor", (.65, 1.75), 3.2, .15, .1, big)
scatter("fungal_garden", ["shroom_small", "fern", "fern"], 80, "floor", (.7, 1.6), .9, .6, .02)
scatter("fungal_garden", ["glowvine"], 10, "ceil", (.8, 1.7), 1.6, .1, 0)
scatter("fungal_garden", ["root_a", "root_b", "stalactite_a"], 16, "ceil", (.8, 1.5), 2.4, .3, .05)
scatter("fungal_garden", ["shelf_fungus"], 22, "wall", (.8, 1.8), 1.6, 1, .05)
# The Great Hollow: big, quiet, a few islands of light that pull the eye onward
lamp = lambda p, n, s, nm: glow(p + n * 1.3 * s, 6 * s + 2, (.12, .52, .50), .55, note=rnd.randint(0, 6))
scatter("great_hollow", ["shroom_wide", "shroom_tall"], 4, "floor", (.45, .95), 9, .2, .1, lambda p, n, s, nm: (lamp(p, n, s, nm), solid(p, p + Vector((0, 0, 2.4 * s)), .3 * s)))
scatter("great_hollow", ["stalagmite_a", "stalagmite_b", "boulder_a", "boulder_b"], 75, "floor", (.7, 2.0), 1.7, .4, .12)
scatter("great_hollow", ["shroom_small", "fern"], 70, "floor", (.6, 1.3), 1.0, .6, .02, keep=lambda p: wob(p, .12, 3) > .02)
scatter("great_hollow", ["stalactite_a", "stalactite_b", "stalactite_c"], 130, "ceil", (.8, 2.3), 1.5, .15, .1)
scatter("great_hollow", ["glowvine"], 7, "ceil", (.9, 2.0), 2, .1, 0, keep=lambda p: p.y > 8 or p.x < 70)
scatter("great_hollow", ["root_a"], 10, "ceil", (1.2, 2.2), 4, .2, .05)
scatter("great_hollow", ["crystal_a", "crystal_c"], 7, "wall", (.7, 1.5), 4, 1, .1, lambda p, n, s, nm: glow(p + n * s, 5 * s + 1.5, (.34, .22, .85), .5, note=rnd.randint(4, 11)), keep=lambda p: p.z < 4)
# Crystal Crown, geode, painted roost, roost
cry = lambda p, n, s, nm: glow(p + n * s * 1.4, 5 * s + 2.5, (.36, .26, .95), .55, note=rnd.randint(5, 11)) if s > .8 else None
scatter("crystal_crown", ["crystal_b", "crystal_a"], 16, "floor", (.6, 1.3), 1.9, .75, .1, cry); scatter("crystal_crown", ["crystal_a", "crystal_c"], 20, "wall", (.6, 1.4), 1.5, 1, .1, cry); scatter("crystal_crown", ["crystal_a", "crystal_c", "crystal_b"], 14, "ceil", (.4, .9), 1.6, 0, 0)
for k in ("floor", "wall", "ceil"): scatter("geode", ["crystal_c"], 12, k, (.5, 1.0), .7, 1 if k != "ceil" else 0, .1)
glow((29, -7.5, -14), 7, (.25, .60, .85), .8, note=7)
scatter("mural_room", ["shroom_small"], 5, "floor", (.6, 1), 1.4, .5, .02); glow((43, 0, 11), 8, (.75, .55, .34), .40)
for d in ((0, 1, .15), (0, -1, .15), (1, 0, .2), (-1, .3, .2)):
    h = ray((43, 0, 12.2), d)
    if h: put("mural", h[0] + h[1] * .16, h[1], 1.0, rnd.uniform(-.2, .2))
scatter("roost", ["stalactite_b"], 9, "ceil", (.4, .9), 1, .1, .1); scatter("roost", ["shroom_small", "fern"], 7, "floor", (.5, .9), 1, .5, .02)
h = down(2.4, 1.6, 2)
if h: put("shroom_small", h[0], (0, 0, 1), 1.2); glow(h[0] + Vector((0, 0, .7)), 6, (.12, .50, .48), .5, note=2)
# breadcrumbs of light and life along the passage, roots in the crawl
for x in (9, 16, 26, 33, 38, 45):
    g = min(L.TUNNELS["passage"], key=lambda q: abs(q[0] - x)); h = ray((g[0], g[1], g[2]), (0, rnd.choice((-.8, .8)), -1))
    if h: put("shroom_small", h[0], Vector((0, 0, 1)).lerp(h[1], .7), rnd.uniform(.7, 1.1), x); glow(h[0] + h[1] * .5, 4.2, (.11, .46, .44), .42, note=int(x) % 7)
    h = ray((g[0], g[1], g[2]), (0, rnd.uniform(-.4, .4), 1))
    if h and h[0].z - g[2] < 5: put("stalactite_b", h[0], (0, 0, 1), rnd.uniform(.3, .6))
for q in L.TUNNELS["root_crawl"]:
    for k in range(3):
        h = ray(q[:3], (rnd.uniform(-.7, .7), rnd.uniform(-.7, .7), 1))
        if h: put("root_b", h[0], (0, 0, 1), rnd.uniform(.35, .6), rnd.uniform(0, 6))
    glow(q[:3], 5, (.10, .42, .34), .32)
for q in L.TUNNELS["chimney"][1:-1]:
    for k in range(5):
        h = ray(q[:3], (rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.uniform(-.3, .3)))
        if h: s = rnd.uniform(.5, 1.0); put(rnd.choice(("crystal_c", "crystal_a", "shelf_fungus")), h[0] - h[1] * .1, h[1], s, rnd.uniform(0, 6)); k < 2 and glow(h[0] + h[1] * .8, 6, (.30, .28, .85), .5, note=4 + k * 2)
# The Old Song: a processional way up to the monument
mx, my, mz = L.MARKERS["monument"]; ground = {}
def on(name, x, y, s=1, spin=0, tall=None, tilt=(0, 0, 1), r=.55):
    h = down(x, y, -4)
    if not h or h[0].z < -15.6: return
    p = h[0] - Vector((0, 0, .1)); put(name, p, tilt, s, spin)
    if tall: solid(p, p + Vector((0, 0, tall * s)), r * s)
    return p
mp = on("monument", mx, my, 1.15, -math.pi / 2, 4.4, r=1.0); print("monument", mp)
for i, dx in enumerate((-3.2, -7.4, -11.4)):
    for s in (1, -1): on(["pillar", "pillar_broken"][(i + (s > 0)) % 2], mx + dx, my + s * 4.6, 1, rnd.uniform(0, 6), 5.6 if (i + (s > 0)) % 2 == 0 else 2.6, (.03 * s, .02, 1))
for s in (1, -1): on("pillar_broken", mx + 3, my + s * 6.5, .9, s, 2.5)
ap = on("arch", mx - 9.6, my, 1.05, math.pi / 2)
if ap:
    for s in (1, -1): solid(ap + Vector((0, s * 2.8, 0)), ap + Vector((0, s * 2.8, 3.6)), .6)
for i in range(7): on("slab", mx - 2.8 - i * 1.9, my + rnd.uniform(-.5, .5), rnd.uniform(.8, 1), math.pi / 2 + rnd.uniform(-.2, .2), None, (rnd.uniform(-.06, .06), rnd.uniform(-.06, .06), 1))
for i in range(12): on(rnd.choice(("rubble", "slab")), mx + rnd.uniform(-13, 6), my + rnd.uniform(-10, 10), rnd.uniform(.5, 1), rnd.uniform(0, 6), None, (rnd.uniform(-.2, .2), rnd.uniform(-.2, .2), 1))
for i in range(16): on(rnd.choice(("fern", "shroom_small")), mx + rnd.uniform(-12, 6), my + rnd.uniform(-9, 9), rnd.uniform(.6, 1.1), rnd.uniform(0, 6))
painted_props.dress(put, ray, down, scatter, glow, solid, on, rnd, L.MARKERS)
# older stones sunk in the garden and the pool shore
on_g = down(56, -60, -24)
for (x, y, nm, t) in ((57, -70, "pillar_broken", .2), (66, -57, "arch", .12), (50, -62, "rubble", 0)):
    h = down(x, y, -23)
    if h: put(nm, h[0] - Vector((0, 0, .3)), (t, t * .5, 1), .9, x)
# markers dropped onto real ground
fixed = {}
for k in ("glyph_falls", "glyph_garden", "glyph_crown"):
    x, y, z = L.MARKERS[k]; h = down(x, y, z + 2.5); fixed[k] = to_game(h[0] if h else (x, y, z)); print(k, fixed[k])
fixed["monument"] = to_game(mp if mp else L.MARKERS["monument"])
seeds = []
for p in L.STARSEEDS:                         # keep every starseed clear of the rock
    v = Vector(p); near = bvh.find_nearest(v)
    if near[0] is not None:
        n = near[1]
        if (v - near[0]).dot(n) < .7: v = near[0] + n * .8
    seeds.append(to_game(v))
json.dump({"instances": inst, "glows": glows, "solids": solids, "markers": fixed, "starseeds": seeds}, open(os.path.join(ASSET_DIR, "scatter.json"), "w"), separators=(",", ":"), default=lambda o: list(o))
print("instances", sum(len(v) // 16 for v in inst.values()), "glows", len(glows), "solids", len(solids))
for i, o in enumerate(lib.objects): o.location = ((i % 7) * 9, -120 - (i // 7) * 9, 0)      # library shelf, away from the cave
save_blend("hollow_props.blend")
