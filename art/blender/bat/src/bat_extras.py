# Moka v2 accessories: one mesh per hat/face option id from src/looks.js, modelled around the v2 head in rest-pose model
# space (Blender: Z up, facing -Y; same space as moka2.glb). Muted, hand-made look: soft bevels, slight asymmetry, felt,
# brass and leather instead of neon. In the game: add each mesh to the head joint with Object3D.attach() while the
# skeleton is in its bind pose, so it keeps this placement.
import bpy, math, bmesh
from mathutils import Vector, Matrix

# ---- head landmarks (measured from the v2 game mesh, rest pose)
CROWN = Vector((0, 0.018, 0.248))          # top of the skull between the ear roots (under the crest locks)
HAT_SCALE = 1.15
EYE = {1: Vector((0.067, -0.16, 0.124)), -1: Vector((-0.067, -0.16, 0.124))}
EYE_R = 0.052
NOSE = Vector((0, -0.171, 0.098))
NECK_Z = 0.058

def srgb(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c) + (1.0,)

# muted palette
P = dict(gold="#b8964e", gold_d="#8a6d36", felt_red="#9c4b55", felt_red_d="#743842", indigo="#3b3866", indigo_d="#2b2950",
         char="#2c2830", char_l="#433d48", plum="#6e4a6a", teal="#4f8f86", teal_d="#3a6d66", rose="#c58c9c", rose_d="#9e6878",
         cream="#e6dcc6", cream_d="#c7bba2", amber="#c99a52", bone="#ddd0b4", bone_d="#b3a487", steel="#8d929c", steel_d="#646872",
         leather="#6b4a36", leather_d="#4f3627", orange="#c07a4a", orange_d="#9a5d36", brown="#4a3528", glass="#20262e", blush="#d98a96",
         lilac="#8f86b8", sky="#6f93b4", pink="#c97f9d", glow="#ffd9a0")

class Mesh:
    def __init__(s): s.v = []; s.f = []; s.c = []; s.m = []
    def add(s, verts, faces, col, mat=0):
        o = len(s.v); s.v += [Vector(v) for v in verts]
        cols = col if isinstance(col, list) else [col] * len(verts)
        s.c += [srgb(x) if isinstance(x, str) else x for x in cols]
        s.f += [tuple(i + o for i in f) for f in faces]; s.m += [mat] * len(faces)
        return s

def revolve(prof, seg=20, cols=None, frame=None):
    """profile [(r, z)] around local Z; frame = Matrix placing it"""
    M = frame or Matrix(); v = []; f = []; n = len(prof)
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for r, z in prof: v.append(M @ Vector((r * math.cos(a), r * math.sin(a), z)))
    for i in range(seg):
        j = (i + 1) % seg
        for k in range(n - 1): f.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    col = [cols[k] for i in range(seg) for k in range(n)] if isinstance(cols, list) else cols
    return v, f, col

def ellipsoid(c, r, seg=14, ring=9, M=None):
    prof = [(math.sin(math.pi * k / (ring - 1)) * 1.0, -math.cos(math.pi * k / (ring - 1))) for k in range(ring)]
    prof[0] = (0.0005, prof[0][1]); prof[-1] = (0.0005, prof[-1][1])
    S = Matrix.Translation(c) @ (M or Matrix()) @ Matrix.Diagonal((r[0], r[1], r[2], 1))
    v, f, _ = revolve(prof, seg, frame=S); return v, f

def torus(c, R, r, seg=24, ring=8, M=None, arc=1.0, squash=(1, 1)):
    v = []; f = []; closed = arc >= 1.0; n_s = seg if closed else seg + 1
    T = Matrix.Translation(c) @ (M or Matrix())
    for i in range(n_s):
        a = 2 * math.pi * arc * i / seg
        for k in range(ring):
            b = 2 * math.pi * k / ring
            p = Vector(((R + r * math.cos(b)) * math.cos(a) * squash[0], (R + r * math.cos(b)) * math.sin(a) * squash[1], r * math.sin(b)))
            v.append(T @ p)
    for i in range(seg if closed else seg):
        j = (i + 1) % n_s
        for k in range(ring):
            l = (k + 1) % ring; f.append((i * ring + k, j * ring + k, j * ring + l, i * ring + l))
    return v, f

def tube(pts, rad, ring=8, cap=True):
    pts = [Vector(p) for p in pts]; v = []; f = []; n = len(pts)
    rad = rad if isinstance(rad, (list, tuple)) else [rad] * n
    up = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        a = t.cross(up if abs(t.dot(up)) < .9 else Vector((1, 0, 0))).normalized(); b = t.cross(a)
        for k in range(ring):
            ang = 2 * math.pi * k / ring; v.append(p + rad[i] * (a * math.cos(ang) + b * math.sin(ang)))
    for i in range(n - 1):
        for k in range(ring):
            l = (k + 1) % ring; f.append((i * ring + k, (i + 1) * ring + k, (i + 1) * ring + l, i * ring + l))
    if cap:
        v.append(pts[0]); v.append(pts[-1]); c0, c1 = len(v) - 2, len(v) - 1
        for k in range(ring):
            l = (k + 1) % ring; f.append((c0, l, k)); f.append((c1, (n - 1) * ring + k, (n - 1) * ring + l))
    return v, f

def curve(p0, p1, p2, n=10):
    p0, p1, p2 = Vector(p0), Vector(p1), Vector(p2)
    return [(1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t * t * p2 for t in [i / (n - 1) for i in range(n)]]

def on_crown(tilt=-8, roll=0, lift=0.0, fwd=0.0):
    return Matrix.Translation(CROWN + Vector((0, fwd, lift))) @ Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Rotation(math.radians(roll), 4, "Y") @ Matrix.Scale(HAT_SCALE, 4)

def disc(r, z, seg, M, rim=None):
    prof = [(0.0005, z), (r * .5, z), (r, z)]
    return revolve(prof, seg, frame=M)

# ------------------------------------------------------------------ hats
def hat_crown(m):
    M = on_crown(-6, 4, -.004)
    v, f, _ = revolve([(.052, -.004), (.058, 0), (.06, .02), (.057, .03), (.052, .031), (.05, .008)], 20, frame=M); m.add(v, f, P["gold"], 1)
    for i in range(5):
        a = 2 * math.pi * i / 5 + .3; d = Vector((math.cos(a), math.sin(a), 0))
        base = M @ (d * .056 + Vector((0, 0, .028))); tip = M @ (d * .062 + Vector((0, 0, .066 + .006 * (i % 2))))
        v, f = tube([base, base.lerp(tip, .55), tip], [.012, .008, .0015], 6); m.add(v, f, P["gold"], 1)
        v, f = ellipsoid(tip + (tip - base).normalized() * .004, (.0065, .0065, .0065), 8, 6); m.add(v, f, P["teal"] if i % 2 else P["rose"], 0)

def hat_cap(m):
    M = on_crown(-4, 0, -.012)
    v, f, _ = revolve([(.0005, .052), (.03, .05), (.055, .036), (.068, .016), (.071, 0), (.066, -.002)], 18,
                      cols=[P["felt_red"]] * 6, frame=M); m.add(v, f, P["felt_red"])
    v, f = ellipsoid(M @ Vector((0, 0, .052)), (.009, .009, .006), 8, 5); m.add(v, f, P["felt_red_d"])
    # brim reaching forward over the brow (-Y), curved down at the edge
    vv = []; ff = []; N = 9; K = 4
    for i in range(N):
        a = math.radians(-150 + 120 * i / (N - 1))
        for k in range(K):
            r = .066 + .062 * k / (K - 1)
            vv.append(M @ Vector((r * math.cos(a) * .9, r * math.sin(a), -.002 - .016 * (k / (K - 1)) ** 2)))
    for i in range(N - 1):
        for k in range(K - 1): ff.append((i * K + k, (i + 1) * K + k, (i + 1) * K + k + 1, i * K + k + 1))
    # thickness
    o = len(vv); vv += [p - Vector((0, 0, .006)) for p in vv[:o]]; ff += [tuple(x + o for x in reversed(q)) for q in ff]
    for i in range(N - 1): ff.append((i * K + K - 1, (i + 1) * K + K - 1, o + (i + 1) * K + K - 1, o + i * K + K - 1))
    m.add(vv, ff, P["felt_red_d"])

def hat_wizard(m):
    M = on_crown(-10, 6, -.006)
    v, f, _ = revolve([(.0005, -.004), (.1, -.004), (.104, .002), (.095, .006), (.06, .008), (.0005, .009)], 24, frame=M); m.add(v, f, P["indigo_d"])
    pts = [M @ Vector((0, .04 * t * t, .006 + .21 * t)) for t in [i / 9 for i in range(10)]]
    rr = [.058 * (1 - t) ** .9 + .003 for t in [i / 9 for i in range(10)]]
    v, f = tube(pts, rr, 14); m.add(v, f, P["indigo"])
    v, f = tube(pts[:2], [.0605, .057], 14, cap=False); m.add(v, f, P["amber"])
    for i, t in enumerate((.35, .55, .72)):
        p = M @ Vector((.03 * math.cos(i * 2.2), .04 * t * t - .03 * math.sin(i * 2.2) - .015, .006 + .21 * t))
        v, f = ellipsoid(p, (.006, .006, .006), 6, 5); m.add(v, f, P["amber"], 2)

def hat_tophat(m):
    M = on_crown(-6, -5, -.004)
    v, f, _ = revolve([(.0005, -.002), (.086, -.002), (.09, .004), (.084, .008), (.05, .006), (.049, .03), (.05, .1), (.053, .108), (.0005, .108)], 22,
                      cols=[P["char"]] * 9, frame=M); m.add(v, f, P["char"])
    v, f, _ = revolve([(.0505, .012), (.0515, .014), (.0515, .03), (.0505, .032)], 22, frame=M); m.add(v, f, P["plum"])

def hat_party(m):
    M = on_crown(-6, 14, -.004)
    n = 9; pts = [M @ Vector((0, 0, .13 * i / (n - 1))) for i in range(n)]; rr = [.045 * (1 - i / (n - 1)) + .002 for i in range(n)]
    v, f = tube(pts, rr, 14)
    cols = [P["teal"] if (i // 1) % 2 == 0 else P["pink"] for i in range(n) for k in range(14)] + [P["teal"], P["pink"]]
    m.add(v, f, cols)
    v, f = ellipsoid(pts[-1] + M.to_3x3() @ Vector((0, 0, .01)), (.014, .014, .014), 10, 7); m.add(v, f, P["cream"])

def hat_pirate(m):
    M = on_crown(-6, 0, -.008)
    v, f, _ = revolve([(.0005, .05), (.035, .048), (.058, .03), (.066, .004)], 20, frame=M); m.add(v, f, P["char"])
    # tricorn brim: a ring whose rim rises at three points
    vv = []; ff = []; N = 36; K = 3
    for i in range(N):
        a = 2 * math.pi * i / N; up = .5 + .5 * math.cos(3 * (a + math.pi / 2))
        for k in range(K):
            r = .064 + .05 * k / (K - 1); vv.append(M @ Vector((r * math.cos(a), r * math.sin(a), .004 + .045 * up * (k / (K - 1)) ** 1.3)))
    for i in range(N):
        j = (i + 1) % N
        for k in range(K - 1): ff.append((i * K + k, j * K + k, j * K + k + 1, i * K + k + 1))
    o = len(vv); vv += [p + Vector((0, 0, -.005)) for p in vv[:o]]; ff += [tuple(x + o for x in reversed(q)) for q in ff]
    for i in range(N):
        j = (i + 1) % N; ff.append((i * K + K - 1, j * K + K - 1, o + j * K + K - 1, o + i * K + K - 1))
    cols = [P["char"] if k < K - 1 else P["gold_d"] for i in range(N) for k in range(K)] * 2
    m.add(vv, ff, cols)
    v, f = ellipsoid(M @ Vector((0, -.07, .03)), (.012, .004, .012), 8, 6); m.add(v, f, P["bone"])

def hat_beanie(m):
    M = on_crown(-8, 3, -.02)
    prof = [(.0005, .075), (.03, .072), (.055, .058), (.07, .035), (.075, .012), (.076, 0)]
    v, f, _ = revolve(prof, 20, frame=M)
    cols = [P["orange"] if (i // 2) % 2 else P["orange_d"] for i in range(20) for k in range(len(prof))]
    m.add(v, f, cols)
    v, f = torus(M @ Vector((0, 0, .004)), .077, .011, 22, 8); m.add(v, f, P["orange_d"])
    v, f = ellipsoid(M @ Vector((0, 0, .088)), (.02, .02, .018), 10, 7); m.add(v, f, P["cream"])

def hat_bow(m):
    c = Vector((.088, -.02, .292)); R = Matrix.Rotation(math.radians(-20), 4, "Y") @ Matrix.Rotation(math.radians(-12), 4, "X")
    for s in (1, -1):
        v, f = ellipsoid(c + R.to_3x3() @ Vector((s * .03, 0, 0)), (.03, .012, .022), 12, 7, R @ Matrix.Rotation(math.radians(18 * s), 4, "Y"))
        m.add(v, f, P["rose"])
        v, f = tube([c + R.to_3x3() @ Vector((s * .006, 0, -.004)), c + R.to_3x3() @ Vector((s * .02, -.004, -.034))], [.008, .005], 6); m.add(v, f, P["rose_d"])
    v, f = ellipsoid(c, (.011, .012, .012), 10, 7); m.add(v, f, P["rose_d"])

def hat_headphones(m):
    v, f = torus(Vector((0, .0, .125)), .172, .01, 24, 8, Matrix.Rotation(math.radians(90), 4, "X"), arc=.5, squash=(1.0, 1.0))
    # the half torus spans +Z side: rotate so it arcs over the head
    m.add(v, f, P["char_l"])
    for s in (1, -1):
        c = Vector((s * .17, .0, .125)); Rm = Matrix.Rotation(math.radians(90 * s), 4, "Y")
        v, f, _ = revolve([(.0005, -.018), (.04, -.018), (.046, -.01), (.046, .012), (.04, .018), (.0005, .018)], 16, frame=Matrix.Translation(c) @ Rm); m.add(v, f, P["char"])
        v, f, _ = revolve([(.0005, 0), (.034, 0), (.038, .008), (.03, .012), (.0005, .012)], 16, frame=Matrix.Translation(c) @ Rm @ Matrix.Translation((0, 0, -.03))); m.add(v, f, P["teal_d"])

def hat_flower(m):
    c = Vector((.092, -.035, .282)); R = Matrix.Rotation(math.radians(-35), 4, "X") @ Matrix.Rotation(math.radians(-25), 4, "Y")
    for i in range(5):
        a = 2 * math.pi * i / 5
        d = R.to_3x3() @ Vector((math.cos(a), math.sin(a), 0))
        v, f = ellipsoid(c + d * .029, (.026, .017, .006), 10, 6, R @ Matrix.Rotation(a, 4, "Z")); m.add(v, f, P["cream"])
    v, f = ellipsoid(c + R.to_3x3() @ Vector((0, 0, .006)), (.014, .014, .009), 10, 6); m.add(v, f, P["amber"])

def hat_horns(m):
    for s in (1, -1):
        pts = curve((s * .055, -.01, .262), (s * .1, .0, .34), (s * .085, .06, .385), 9)
        v, f = tube(pts, [.021 * (1 - i / 8) ** .8 + .0015 for i in range(9)], 10)
        m.add(v, f, [P["bone_d"] if i < 2 else P["bone"] for i in range(9) for k in range(10)] + [P["bone_d"], P["bone"]])

def hat_halo(m):
    v, f = torus(CROWN + Vector((0, .02, .085)), .072, .0075, 28, 8, Matrix.Rotation(math.radians(-12), 4, "X")); m.add(v, f, P["glow"], 2)

def hat_viking(m):
    M = on_crown(-6, 0, -.03)
    v, f, _ = revolve([(.0005, .085), (.04, .08), (.068, .058), (.082, .03), (.085, .008)], 20, frame=M); m.add(v, f, P["steel"], 1)
    v, f = torus(M @ Vector((0, 0, .008)), .085, .008, 22, 8); m.add(v, f, P["leather"])
    v, f = tube([M @ Vector((0, -.07, .06)), M @ Vector((0, -.084, .03)), M @ Vector((0, -.088, .0))], .006, 6); m.add(v, f, P["steel_d"], 1)
    for s in (1, -1):
        pts = curve(M @ Vector((s * .07, 0, .04)), M @ Vector((s * .13, 0, .06)), M @ Vector((s * .135, -.01, .13)), 9)
        v, f = tube(pts, [.018 * (1 - i / 8) ** .8 + .0015 for i in range(9)], 10); m.add(v, f, P["bone"])

def hat_chef(m):
    M = on_crown(-8, 4, -.012)
    v, f, _ = revolve([(.0005, 0), (.058, 0), (.06, .03), (.058, .034)], 20, frame=M); m.add(v, f, P["cream_d"])
    for i in range(6):
        a = 2 * math.pi * i / 6; p = M @ Vector((.036 * math.cos(a), .036 * math.sin(a), .066))
        v, f = ellipsoid(p, (.034, .034, .03), 10, 7); m.add(v, f, P["cream"])
    v, f = ellipsoid(M @ Vector((0, 0, .08)), (.04, .04, .034), 10, 7); m.add(v, f, P["cream"])

def hat_propeller(m):
    M = on_crown(-6, 0, -.014)
    prof = [(.0005, .056), (.03, .053), (.055, .038), (.068, .016), (.07, 0)]
    v, f, _ = revolve(prof, 20, frame=M)
    segc = [P["felt_red"], P["sky"], P["amber"], P["teal"]]
    m.add(v, f, [segc[(i * 4) // 20] for i in range(20) for k in range(len(prof))])
    v, f = tube([M @ Vector((0, 0, .05)), M @ Vector((0, 0, .072))], .004, 6); m.add(v, f, P["gold_d"], 1)
    for s in (1, -1):
        v, f = ellipsoid(M @ Vector((s * .035, 0, .074)), (.034, .009, .0025), 10, 5, Matrix.Rotation(math.radians(12 * s), 4, "X")); m.add(v, f, P["sky"])

# ------------------------------------------------------------------ face extras
def _frames(m, r, minor, col, mat=1, lens=None, bridge=True, arms=True):
    for s in (1, -1):
        c = EYE[s]; Rm = Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Rotation(math.radians(-14 * s), 4, "Y")
        v, f = torus(c, r, minor, 24, 6, Matrix.Rotation(math.radians(-14 * s), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")); m.add(v, f, col, mat)
        if lens:
            v, f, _ = revolve([(.0005, 0), (r * .6, 0), (r, 0)], 20, frame=Matrix.Translation(c + Vector((0, .002, 0))) @ Matrix.Rotation(math.radians(-14 * s), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X"))
            m.add(v, f, lens, 3)
        if arms:
            v, f = tube(curve(c + Vector((s * r, .004, 0)), Vector((s * .16, -.07, .13)), Vector((s * .175, .02, .125)), 6), minor * .8, 5); m.add(v, f, col, mat)
    if bridge:
        v, f = tube(curve(EYE[1] - Vector((r, 0, 0)), Vector((0, -.172, .135)), EYE[-1] + Vector((r, 0, 0)), 6), minor * .8, 5); m.add(v, f, col, mat)

def face_glasses(m): _frames(m, .056, .0045, P["gold_d"])
def face_shades(m): _frames(m, .054, .006, P["char"], 0, lens=P["glass"])
def face_goggles(m):
    _frames(m, .055, .011, P["steel_d"], 1, lens=P["teal_d"], arms=False)
    v, f = torus(Vector((0, -.01, .13)), .2, .009, 30, 6, squash=(.98, .78)); m.add(v, f, P["leather"])
def face_monocle(m):
    c = EYE[-1]; Rm = Matrix.Rotation(math.radians(14), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
    v, f = torus(c, .056, .005, 24, 6, Rm); m.add(v, f, P["gold"], 1)
    v, f, _ = revolve([(.0005, 0), (.056, 0)], 20, frame=Matrix.Translation(c + Vector((0, .002, 0))) @ Rm); m.add(v, f, P["glass"], 3)
    v, f = tube(curve(c + Vector((-.04, 0, -.04)), Vector((-.08, -.11, -.04)), Vector((-.1, -.06, .0)), 10), .0018, 4); m.add(v, f, P["gold_d"], 1)
def face_mask(m):
    vv = []; ff = []; NX, NZ = 26, 7; keep = {}
    for i in range(NX):
        x = -.15 + .30 * i / (NX - 1)
        for k in range(NZ):
            z = .092 + .066 * k / (NZ - 1) + .012 * (abs(x) / .165) ** 2
            y = -.156 + 2.3 * x * x + .012 * ((z - .125) / .033) ** 2
            keep[(i, k)] = len(vv); vv.append(Vector((x, y, z)))
    for i in range(NX - 1):
        for k in range(NZ - 1):
            cx = -.15 + .30 * (i + .5) / (NX - 1); cz = .092 + .066 * (k + .5) / (NZ - 1)
            if any(((cx - e.x) / .044) ** 2 + ((cz - e.z) / .036) ** 2 < 1 for e in EYE.values()): continue
            ff.append((keep[(i, k)], keep[(i + 1, k)], keep[(i + 1, k + 1)], keep[(i, k + 1)]))
    o = len(vv); vv += [p + Vector((0, .004, 0)) for p in vv[:o]]; ff += [tuple(x + o for x in reversed(q)) for q in ff]
    m.add(vv, ff, P["felt_red"])
    for s in (1, -1):
        v, f = tube(curve((s * .15, -.104, .13), (s * .2, -.02, .13), (s * .19, .06, .13), 6), .006, 5); m.add(v, f, P["felt_red_d"])
def face_bandana(m):
    v, f = torus(Vector((0, .005, NECK_Z)), .158, .02, 30, 8, squash=(1.0, .92)); m.add(v, f, P["felt_red"])
    v = [Vector((-.07, -.152, NECK_Z + .01)), Vector((.07, -.152, NECK_Z + .01)), Vector((0, -.178, NECK_Z - .08)),
         Vector((-.07, -.144, NECK_Z + .01)), Vector((.07, -.144, NECK_Z + .01)), Vector((0, -.17, NECK_Z - .08))]
    m.add(v, [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)], P["felt_red_d"])
    for s in (1, -1):
        v, f = ellipsoid(Vector((s * .012, .13, NECK_Z + .005)), (.016, .01, .012), 8, 6); m.add(v, f, P["felt_red_d"])
def face_mustache(m):
    for s in (1, -1):
        pts = curve((s * .004, -.184, .078), (s * .052, -.197, .064), (s * .068, -.17, .09), 9)
        rr = [.014 * math.sin(math.pi * (.15 + .85 * i / 8)) + .002 for i in range(9)]
        v, f = tube(pts, rr, 8); m.add(v, f, P["brown"])
def face_blush(m):
    for s in (1, -1):
        c = Vector((s * .118, -.118, .078))
        v, f = ellipsoid(c, (.026, .006, .016), 12, 6, Matrix.Rotation(math.radians(38 * s), 4, "Z")); m.add(v, f, P["blush"], 4)
def face_eyepatch(m):
    c = EYE[1] + Vector((0, -.004, 0)); Rm = Matrix.Rotation(math.radians(-14), 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
    v, f, _ = revolve([(.0005, -.004), (.05, -.003), (.056, 0), (.05, .004), (.0005, .006)], 18, frame=Matrix.Translation(c) @ Rm); m.add(v, f, P["char"])
    v, f = torus(Vector((0, -.01, .15)), .195, .0045, 30, 5, Matrix.Rotation(math.radians(-14), 4, "Y"), squash=(1.0, .8)); m.add(v, f, P["char_l"])

HATS = ["crown", "cap", "wizard", "tophat", "party", "pirate", "beanie", "bow", "headphones", "flower", "horns", "halo", "viking", "chef", "propeller"]
FACES = ["glasses", "shades", "goggles", "monocle", "mask", "bandana", "mustache", "blush", "eyepatch"]

def materials():
    def mk(name, rough, metal=0.0, emit=0.0, alpha=1.0):
        mt = bpy.data.materials.get(name) or bpy.data.materials.new(name); mt.use_nodes = True
        nt = mt.node_tree; b = nt.nodes.get("Principled BSDF")
        vc = nt.nodes.get("Col") or nt.nodes.new("ShaderNodeVertexColor"); vc.name = "Col"; vc.layer_name = "Col"
        nt.links.new(vc.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
        if emit:
            nt.links.new(vc.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit
        if alpha < 1:
            b.inputs["Alpha"].default_value = alpha; mt.surface_render_method = "BLENDED"
        return mt
    return [mk("acc", .75), mk("acc_metal", .38, .85), mk("acc_glow", .5, 0, 1.6), mk("acc_glass", .12, 0, 0, .8), mk("acc_blush", .9, 0, 0, .55)]

def build(sc):
    col = bpy.data.collections.get("Moka_Extras")
    if col:
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new("Moka_Extras"); sc.collection.children.link(col)
    mats = materials(); out = {}
    for name in HATS + FACES:
        m = Mesh(); (globals()["hat_" + name] if name in HATS else globals()["face_" + name])(m)
        me = bpy.data.meshes.get(name)
        if me: bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in m.v], [], m.f); me.validate()
        used = sorted(set(m.m)); remap = {u: i for i, u in enumerate(used)}
        for u in used: me.materials.append(mats[u])
        for p, mi in zip(me.polygons, m.m): p.material_index = remap[mi]
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i, c in enumerate(m.c): ca.data[i].color = c
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        for p in me.polygons: p.use_smooth = True
        ob = bpy.data.objects.new(name, me); col.objects.link(ob)
        ob["slot"] = "hat" if name in HATS else "face"
        ob.modifiers.new("ws", "WEIGHTED_NORMAL") if False else None
        out[name] = sum(len(p.vertices) - 2 for p in me.polygons)
    return col, out
