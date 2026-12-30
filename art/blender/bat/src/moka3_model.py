"""Moka, second design (see art/CHARACTER.md): the sculpt.

The body, head, shoulders and all the fur are one sculpted volume: soft forms plus about two hundred
overlapping fur clumps laid along the direction the coat grows.  Ears, wings and feet are
surfaces with real thickness.  Everything exists twice, as a dense sculpt and as a game mesh; the
dense one is baked down to a colour, mask and normal texture by moka2_build.py.

Model space: metres, Z up, facing -Y, feet at z = 0.  +X is Moka's left.
"""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from blender_env import *  # noqa  (bpy first)
import bmesh
from mathutils import Vector, Matrix
from shim import gaussian_filter

srgb = lambda h: tuple(((int(h[i:i + 2], 16) / 255) / 12.92 if int(h[i:i + 2], 16) / 255 <= .04045 else ((int(h[i:i + 2], 16) / 255 + .055) / 1.055) ** 2.4) for i in (1, 3, 5))
PAL = dict(body=srgb("#6A4F78"), dark=srgb("#2F2A38"), light=srgb("#B79CA8"), skin=srgb("#A8656F"), wing=srgb("#5F3B5B"))
WARM = srgb("#A07088")          # where light catches the ends of the coat
OZ = 0.33                       # height of the game origin in model space
V = lambda *a: Vector(a)
def mix(a, b, t): t = clamp(t); return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))

# ---------------------------------------------------------------- the volume
class Clay:
    def __init__(s, lo, hi, st):
        s.lo, s.st = np.array(lo, np.float32), st; s.n = np.ceil((np.array(hi) - lo) / st).astype(int) + 1
        s.ax = [np.float32(lo[i] + np.arange(s.n[i]) * st) for i in range(3)]
        s.d = np.full(s.n, 1.0, np.float32); s.t = np.zeros(s.n, np.float32); s.m = np.zeros(s.n, np.int8); s.h = np.zeros(s.n, np.float32)
    def box(s, lo, hi):
        a = np.clip(np.floor((np.array(lo) - s.lo) / s.st).astype(int), 0, s.n); b = np.clip(np.ceil((np.array(hi) - s.lo) / s.st).astype(int) + 1, 0, s.n)
        sl = tuple(slice(a[i], b[i]) for i in range(3)); return sl, np.meshgrid(*[s.ax[i][sl[i]] for i in range(3)], indexing='ij', sparse=True)
    def join(s, sl, e, k, t=None, m=None, h=0.0):
        d = s.d[sl]; q = np.clip(k - np.abs(d - e), 0, None) / k; near = e < d
        if t is not None: s.t[sl] = np.where(near, t, s.t[sl]); s.h[sl] = np.where(near, h, s.h[sl])
        if m is not None: s.m[sl] = np.where(near, m, s.m[sl])
        s.d[sl] = np.minimum(d, e) - q * q * k * .25
    def ball(s, c, r, k, rot=None, mirror=True, m=None):
        for sx in ((1, -1) if mirror and abs(c[0]) > 1e-6 else (1,)):
            cc = np.array((c[0] * sx, c[1], c[2])); R = max(r) + k + .01; sl, (X, Y, Z) = s.box(cc - R, cc + R)
            x, y, z = X - cc[0], Y - cc[1], Z - cc[2]
            if rot is not None:
                M = Matrix.Rotation(rot[1] * (sx if rot[0] != 'X' else 1), 3, rot[0]).transposed(); x, y, z = [M[i][0] * x + M[i][1] * y + M[i][2] * z for i in range(3)]
            q = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2); g = np.sqrt((x / r[0] ** 2) ** 2 + (y / r[1] ** 2) ** 2 + (z / r[2] ** 2) ** 2) + 1e-6
            s.join(sl, (q * (q - 1) / g).astype(np.float32), k, m=m)
    def rod(s, a, b, ra, rb, k, m=None):
        a, b = np.array(a), np.array(b); R = max(ra, rb) + k + .01; sl, (X, Y, Z) = s.box(np.minimum(a, b) - R, np.maximum(a, b) + R)
        ab = b - a; t = np.clip(((X - a[0]) * ab[0] + (Y - a[1]) * ab[1] + (Z - a[2]) * ab[2]) / (ab @ ab), 0, 1)
        s.join(sl, (np.sqrt((X - a[0] - ab[0] * t) ** 2 + (Y - a[1] - ab[1] * t) ** 2 + (Z - a[2] - ab[2] * t) ** 2) - (ra + (rb - ra) * t)).astype(np.float32), k, m=m)
    def lock(s, base, d, n, L, W, curl=(0, 0, 0), flat=.55, m=0, k=.011, sink=.5, lift=1.0):
        """one clump of fur: grows from the skin, swells, sweeps and tapers to a soft point"""
        d, n, curl, base = Vector(d).normalized(), Vector(n).normalized(), Vector(curl), Vector(base) - Vector(n).normalized() * W * sink * flat
        N = 10; P = [base + d * L * t + curl * L * (t * t - 1.7 * max(0, t - .6) ** 2) + n * L * lift * (.075 * math.sin(math.pi * t ** .85) + .07 * smoothstep(.72, 1, t)) for t in [i / N for i in range(N + 1)]]
        rad = lambda t: W * (1 - t) ** 1.15 * (.85 + 1.6 * t) + .0008
        lo = [min(p[i] for p in P) - W * 1.6 for i in range(3)]; hi = [max(p[i] for p in P) + W * 1.6 for i in range(3)]
        sl, (X, Y, Z) = s.box(lo, hi); best = None
        for i in range(N):
            a, b = P[i], P[i + 1]; ab = b - a; ll = ab.length_squared + 1e-12
            t = np.clip(((X - a.x) * ab.x + (Y - a.y) * ab.y + (Z - a.z) * ab.z) / ll, 0, 1); ax = ab.normalized(); nn = (n - ax * n.dot(ax)); nn = nn.normalized() if nn.length > .05 else ax.orthogonal()
            x, y, z = X - a.x - ab.x * t, Y - a.y - ab.y * t, Z - a.z - ab.z * t; o = x * nn.x + y * nn.y + z * nn.z
            tt = (i + t) / N; r = W * (1 - tt) ** 1.15 * (.85 + 1.6 * tt) + .0008
            e = (np.sqrt(x * x + y * y + z * z + o * o * (1 / flat ** 2 - 1)) - r).astype(np.float32)
            if best is None: best, bt = e.copy(), np.broadcast_to(tt, e.shape).astype(np.float32).copy()
            else: w = e < best; best = np.where(w, e, best); bt = np.where(w, tt, bt)
        s.join(sl, best * .8, k, t=bt, m=m, h=random.random())

def lipz(x):                    # the mouth line: a smile that climbs higher on Moka's left
    return .4035 + 1.9 * abs(x) ** 1.75 + (.10 * x if x > 0 else .02 * x)
EYE = dict(c=(.0835, -.1105, .4850), r=.0660, d=(.20, -1, .03))

def sculpt(st=.0036, seed=7, fur=True):
    random.seed(seed); u = random.uniform; C = Clay((-.40, -.29, -.01), (.40, .27, .80), st)
    # --- big forms ---
    C.ball((0, .004, .478), (.176, .150, .134), .02)                                # skull, wider than tall
    C.ball((.070, .000, .545), (.095, .105, .070), .05, ('Y', .35))                    # brow mass rises to each ear
    C.ball((.112, -.052, .424), (.094, .092, .074), .07, ("Y", .25))                   # full cheeks
    C.ball((0, -.110, .398), (.066, .062, .040), .045)                                 # small chin
    C.ball((0, -.150, .432), (.058, .058, .034), .035)                                 # short muzzle
    C.ball((.024, -.187, .421), (.030, .026, .021), .016)                              # lip pads
    C.ball((0, -.128, .512), (.024, .050, .060), .03)                                  # bridge
    C.ball((0, .030, .232), (.103, .093, .140), .03)                                   # body, a leaning pear
    C.ball((0, -.005, .186), (.097, .091, .086), .05)                                  # belly
    C.ball((0, .012, .335), (.128, .108, .062), .05)                                   # shoulders under the ruff
    C.ball((.062, .004, .098), (.050, .056, .058), .03)                                # thighs
    C.rod((.10, .020, .335), (.285, .078, .357), .044, .021, .03, m=1); C.rod((-.10, .020, .335), (-.285, .078, .357), .044, .021, .03, m=1)
    # --- eye sockets, soft lower rim, heavier brow ---
    for s in (1, -1):
        c = np.array((EYE['c'][0] * s, EYE['c'][1], EYE['c'][2])); R = .095; sl, (X, Y, Z) = C.box(c - R, c + R)
        e = -(np.sqrt((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) - EYE['r'] * .985); d = C.d[sl]; k = .012; q = np.clip(k - np.abs(d - e), 0, None) / k; C.d[sl] = np.maximum(d, e) + q * q * k * .25
    # --- mouth: a real opening with a pocket behind it, closed to a thin line ---
    sl, (X, Y, Z) = C.box((-.08, -.23, .36), (.08, -.085, .46)); lx = .4035 + 1.9 * np.abs(X) ** 1.75 + np.where(X > 0, .10, .02) * X
    w = np.clip(1 - (np.abs(X - .004) / .062) ** 2.4, 0, 1); e = np.abs(Z - lx) - (.0030 * w ** .5 + .010 * np.clip((Y + .180) / .06, 0, 1) * w) ; e = np.maximum(e, np.abs(X - .004) - .062); e = np.maximum(e, Y + .098)
    C.d[sl] = np.maximum(C.d[sl], -np.broadcast_to(e, C.d[sl].shape))
    if not fur: return C
    # --- the coat -------------------------------------------------------------
    def skin(o, d):              # walk a ray outward until it leaves the clay
        o, d = Vector(o), Vector(d).normalized(); t = 0
        while t < .4:
            p = o + d * t; i = tuple(int(round((p[a] - C.lo[a]) / C.st)) for a in range(3))
            if D0[i] > 0: return p
            t += C.st * .7
        return o + d * t
    D0 = C.d.copy(); G = np.gradient(gaussian_filter(D0, 2.0))
    def nrm(p): i = tuple(int(np.clip(round((p[a] - C.lo[a]) / C.st), 0, C.n[a] - 1)) for a in range(3)); return Vector([float(g[i]) for g in G]).normalized()
    # ruff: one soft collar in three tiers, big-medium-small rhythm, a broken lower edge, parted off centre
    RH = (1.30, .78, 1.05, .62, 1.18, .88, .70, 1.22, .95, .66, 1.10, .82)
    for tier, (z, L, W, n, drop) in enumerate([(.302, .128, .042, 11, -1.45), (.336, .112, .041, 12, -.95), (.366, .086, .034, 12, -.42)]):
        for i in range(n):
            a = TAU * (i + .5 * (tier % 2)) / n + u(-.12, .12); o = V(math.cos(a), math.sin(a), 0); front = .5 - .5 * math.sin(a); p = skin((0, .012, z + .008 * math.sin(a)), o)
            if tier == 2 and front > .82: continue                                      # keep the chin clear
            side = abs(math.cos(a)); part = math.copysign(1, math.cos(a) + .12) * front; rh = RH[(i + 5 * tier) % len(RH)]
            d = o * (.75 + .25 * side) + V(.30 * part, 0, drop - .45 * front); L2 = L * (.80 + .45 * front ** 2 + .14 * side) * (.78 + .28 * rh) * u(.92, 1.08)
            C.lock(p, d, nrm(p), L2, W * rh, (o.x * .26 + u(-.14, .14), o.y * .22, -.14 + .34 * side + u(-.1, .1)), m=1, k=.016, sink=.62, lift=.8)
    # cheeks: four big locks that sweep back and down into the ruff, breaking the head's outline
    for s in (1, -1):
        for j, (z, y, L, dz, W) in enumerate([(.458, .018, .070, .06, .026), (.432, .000, .100, -.22, .032), (.404, -.012, .094, -.52, .030), (.428, .042, .082, -.30, .027)]):
            p = skin((0, y, z), (s, .10, 0)); C.lock(p, (s * .85, .55, dz), nrm(p), L * u(.94, 1.08), W, (s * .05, .30, .20), m=0, k=.014, sink=.6, lift=.7)
    # crest: sweeps to one side, one clump falls forward over the brow
    for x, y, L, W, d, c in [(.012, -.050, .102, .026, (.35, -.35, 1), (.35, -.85, -.30)), (-.018, -.040, .080, .021, (-.35, -.25, 1), (-.45, -.40, -.25)), (.018, -.010, .122, .028, (.30, .20, 1), (.40, .10, -.22)), (-.012, .014, .098, .024, (-.25, .35, 1), (-.35, .25, -.15)), (.044, -.008, .074, .019, (.85, .05, 1), (.35, 0, -.40))]:
        p = skin((x, y, .53), (0, 0, 1)); C.lock(p, d, (0, -.4, 1), L, W, c, flat=.62, m=0, k=.009, sink=.4)
    # back of the head and nape: three loose rows that settle into the ruff
    for r, (z, n, L) in enumerate([(.566, 4, .086), (.522, 5, .092), (.474, 6, .088)]):
        for i in range(n):
            a = math.radians(14 + 152 * (i + .5 * (r % 2)) / (n - .5)) + u(-.07, .07); o = V(math.cos(a), math.sin(a), 0); p = skin((0, .01, z), o); rh = RH[(i * 3 + r) % len(RH)]
            C.lock(p, o * .30 + V(u(-.12, .12), 0, -1), nrm(p), L * (.8 + .25 * rh), .034 * rh, o * .22, flat=.42, m=0, k=.014, sink=.6, lift=.6)
    # back and flanks: few, broad locks with quiet skin between them; a stub of tail
    for r, (z, n, L) in enumerate([(.268, 6, .098), (.200, 7, .090), (.136, 6, .074)]):
        for i in range(n):
            if random.random() < .22: continue
            a = math.radians(-24 + 228 * (i + .5 * (r % 2)) / (n - .5)) + u(-.07, .07); o = V(math.cos(a), math.sin(a), 0); p = skin((0, .02, z), o); rh = RH[(i * 5 + r * 2) % len(RH)]
            C.lock(p, o * .34 + V(u(-.14, .14), 0, -1), nrm(p), L * (.8 + .25 * rh), .036 * rh, o * .20, flat=.38, m=0, k=.016, sink=.65, lift=.5)
    for x, L in ((0, .074), (.022, .052), (-.020, .056)): C.lock((x, .088, .118), (x * 10, 1, -.55), (0, .3, 1), L, .024, (0, .1, .35), m=1)
    # belly: two rows of broad, flat, quiet clumps
    for r, (z, n, L) in enumerate([(.238, 3, .070), (.170, 3, .062)]):
        for i in range(n):
            a = math.radians(-90 + 30 * (i - (n - 1) / 2) + u(-4, 4)); o = V(math.cos(a), math.sin(a), 0); p = skin((0, .02, z), o); C.lock(p, o * .24 + V(u(-.15, .15), 0, -1), nrm(p), L * u(.9, 1.1), .031, o * .08, flat=.30, m=2, k=.018, sink=.7, lift=.35)
    # shoulders into the arm, and shaggy thighs
    for s in (1, -1):
        for t, dz, dy, L in ((.10, .8, -.2, .070), (.10, .3, .9, .068), (.34, .9, .1, .064), (.30, -.3, -.9, .058), (.62, .8, .2, .050)):
            b = V(s * (.10 + .185 * t), .020 + .058 * t, .335 + .022 * t); o = V(0, dy, dz).normalized(); p = b + o * (.044 - .023 * t); C.lock(p, V(s, .25, -.10) + o * .30, o, L, .022, (0, .12, -.12), flat=.5, m=1, k=.012)
        for a, z, L in ((-60, .105, .054), (-15, .108, .058), (35, .105, .056), (-100, .098, .046)):
            o = V(math.cos(math.radians(a)) * s, math.sin(math.radians(a)), 0); p = V(s * .062, .004, z) + o * .050; C.lock(p, o * .35 + V(0, 0, -1), o, L, .023, (0, 0, 0), flat=.45, m=0, k=.012)
    # brows: two small tufts that carry the expression
    return C

def clay_mesh(C, name="sculpt"):
    import shim as measure
    d = gaussian_filter(C.d, .55); v, f, n, _ = measure.marching_cubes(d, 0.0, spacing=(C.st,) * 3); i = np.clip(np.round(v / C.st).astype(int), 0, C.n - 1); v = v + C.lo
    blur = gaussian_filter(np.clip(C.d, -.03, .03), 2.4); fine = gaussian_filter(np.clip(C.d, -.02, .02), 1.0)
    cav = blur[tuple(i.T)]; cf = fine[tuple(i.T)]
    # vertices of the largest shell only
    return dict(v=v, f=f, t=C.t[tuple(i.T)], m=C.m[tuple(i.T)], h=C.h[tuple(i.T)], cav=cav, fine=cf)

def coat(S, n):
    """colour and masks for the sculpt: numpy arrays (rgb linear, mask body/dark/light/skin)"""
    v, t, m, h = S['v'], S['t'], S['m'], S['h']; x, y, z = v.T; ax = np.abs(x); ss = lambda a, b, q: (lambda w: w * w * (3 - 2 * w))(np.clip((q - a) / (b - a), 0, 1))
    dark = (m == 1).astype(float); light = (m == 2).astype(float) * .95
    # heart-shaped mask: two lobes round the eyes, down over the cheeks to the chin; edges broken by the coat
    lobe = np.hypot((ax - .080) / .098, (z - .478) / .090); low = np.hypot(ax / .118, (z - .405) / .062); mk = ss(1.12, .84, np.minimum(lobe, low) + .10 * (h - .5)) * ss(-.030, -.085, y) * (m == 0)
    light = np.maximum(light, mk); dip = ss(.034, .006, ax) * ss(.505, .55, z); light = light * (1 - dip * mk)
    dark = np.maximum(dark, ss(.060, .035, z) * .9)
    skin = np.zeros_like(x)
    body = np.clip(1 - dark - light - skin, 0, 1); M = np.stack([body, dark, light, skin], 1); M /= M.sum(1, keepdims=True)
    P = np.array([PAL['body'], PAL['dark'], PAL['light'], PAL['skin']]); c = M @ P
    # depth of the coat: dark in the partings, warm at the ends, cooler and deeper underneath
    cv = np.clip(S['cav'] * 90, -1, 1); fv = np.clip(S['fine'] * 260, -1, 1); shade = .92 + .34 * cv + .16 * fv + .10 * (h - .5) + .10 * ss(.45, 1, t) * (dark < .5) + .28 * ss(.35, 1, t) * dark
    c = c * np.clip(shade, .22, 1.7)[:, None]; tip = (ss(.55, 1, t) * .17 * (1 - light))[:, None]; c = c * (1 - tip) + np.array(WARM) * tip * np.where(dark > .5, .55, 1.0)[:, None]
    c *= (.80 + .20 * ss(.05, .40, z))[:, None] * (.90 + .14 * n[:, 2])[:, None]
    bl = ss(.045, .010, np.hypot(ax - .135, z - .428)) * ss(-.03, -.08, y) * .38; c = c * (1 - bl[:, None]) + np.array(PAL['skin']) * bl[:, None]
    mouth = (np.abs(z - (.4035 + 1.9 * ax ** 1.75 + np.where(x > 0, .10, .02) * x)) < .013) & (ax < .066) & (y > -.176) & (y < -.09) & (n[:, 1] > -.55); c[mouth] = (.045, .010, .018); M[mouth] = (0, 1, 0, 0)
    return np.clip(c, 0, 1), M

# ---------------------------------------------------------------- surfaces
class Part:
    def __init__(s, name): s.name = name; s.v, s.f, s.c, s.w, s.m = [], [], [], [], []
    def add(s, co, col, w, mask=(0, 1, 0, 0)): s.v.append(tuple(co)); s.c.append(tuple(col)); s.w.append(dict(w)); s.m.append(mask); return len(s.v) - 1
    def grid(s, rows, close=False, flip=False):
        for a, b in zip(rows[:-1], rows[1:]):
            n = len(a)
            for j in range(n if close else n - 1):
                q = [a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]]; q = [x for k, x in enumerate(q) if x not in q[:k]]
                if len(q) > 2: s.f.append(q[::-1] if flip else q)
B_, D_, L_, S_, W_ = (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1), (0, 0, 0, 0)     # all zero = wing membrane
def mm(a, b, t): return tuple(a[i] + (b[i] - a[i]) * clamp(t) for i in range(4))

EARS = {}
def ear(part, s, NU=18, NV=22, marks=None):
    """a leaf with thickness: the section is a closed loop (inner face, rolled rim, furry back)"""
    S = "L" if s > 0 else "R"; H = .405 if s > 0 else .420; base = V(s * .096, .010, .555)
    def spine(q):                 # broad S-curve; the left tip folds outward
        p = base + V(s * (.150 * q + .035 * math.sin(math.pi * q)), .055 * q - .030 * math.sin(math.pi * q) + .050 * q ** 3, H * (q - .10 * q ** 3))
        if s > 0: k = smoothstep(.66, 1, q); p += V(.075 * k, -.020 * k, -.080 * k * k)
        else: p += V(-.012 * q ** 3, .015 * q ** 3, 0)
        return p
    rows = []; EARS[S] = [spine(q) for q in (0, .36, .68, 1)]
    for i in range(NU + 1):
        q = i / NU; p = spine(q); tan = (spine(min(1, q + .02)) - spine(max(0, q - .02))).normalized()
        right = V(1, .10 * s + .30 * s, 0); right = (right - tan * right.dot(tan)).normalized(); fwd = right.cross(tan); fwd = fwd if fwd.y < 0 else -fwd
        w = .108 * (math.sin(math.pi * min(1, .20 + .80 * q ** .92)) ** .70) * (1 - .16 * q) + .003; w = max(w, .006) if q < 1 else .003
        cup = .058 * math.sin(math.pi * clamp(.16 + .84 * q)) ** .8 * (1 - .35 * q); th = .0135 * (1 - .55 * q); row = []
        for j in range(NV):
            a = TAU * j / NV; c, sn = math.cos(a), math.sin(a); v = math.copysign(abs(c) ** .82, c); front = sn > 0
            wv = w * (1 - .34 * math.exp(-((q - .60) / .045) ** 2) * smoothstep(.35, 1, -v)) if s < 0 else w     # the nick, on the right ear
            depth = cup * (1 - v * v); roll = .010 * smoothstep(.70, 1, abs(v)) * (1 - q)                        # rim curls forward
            fold = .034 * math.exp(-((v - s * .40) / .13) ** 2) * smoothstep(.80, .06, q) if front else 0            # inner fold near the base
            o = p + right * (v * wv) - fwd * depth + fwd * (th * sn * (1 if front else 1.35) + roll + fold)
            rib = .5 + .5 * math.cos(q * 46 + 2.4 * v * v)
            if front:
                col = mix(PAL['skin'], srgb("#5A3F63"), smoothstep(.25, 1, q) * .9); col = mix(col, srgb("#C98A86"), .0 * rib * (1 - abs(v)) * smoothstep(.95, .4, q)); col = tuple(x * (.55 + .55 * smoothstep(-.05, .30, q)) * (1 - .30 * (1 - v * v) * smoothstep(.5, .1, q)) for x in col)
                e = smoothstep(.72, .96, abs(v)); col = mix(col, PAL['body'], e); mask = mm(S_, B_, e)
            else:
                hair = .5 + .5 * math.sin(v * 21 + 3 * math.sin(q * 9)); k = smoothstep(.15, .85, q); col = mix(PAL['body'], PAL['dark'], .35 + .6 * k); col = tuple(x * (.95 + .07 * hair) for x in col); mask = mm(B_, D_, .35 + .6 * k)
            e2 = smoothstep(.62, .82, q); e1 = smoothstep(.26, .46, q); root = smoothstep(.10, 0, q) * .75
            row.append(part.add(o, col, {"head": root, "ear1." + S: (1 - root) * (1 - e1), "ear2." + S: (1 - root) * (e1 - e2), "ear3." + S: (1 - root) * e2}, mask))
        rows.append(row)
        if marks is not None and i in MARK_ROWS(NU): pass
    part.grid(rows, close=True, flip=False); part.f.append(rows[-1][::-1])
    if marks is not None:         # soft freckles of light just inside the rim
        for k, (q, v, r) in enumerate([(.30, .82, .0030), (.45, .84, .0035), (.60, .80, .0031), (.74, .70, .0026), (.50, -.85, .0024)]):
            v *= s; p = spine(q); tan = (spine(q + .02) - spine(q - .02)).normalized(); right = V(1, .40 * s, 0); right = (right - tan * right.dot(tan)).normalized(); fwd = right.cross(tan); fwd = fwd if fwd.y < 0 else -fwd
            w = .108 * (math.sin(math.pi * min(1, .20 + .80 * q ** .92)) ** .70) * (1 - .16 * q) + .003; cup = .058 * math.sin(math.pi * clamp(.16 + .84 * q)) ** .8 * (1 - .35 * q); th = .0135 * (1 - .55 * q)
            o = p + right * (v * w) - fwd * (cup * (1 - v * v)) + fwd * (th * .62 + .010 * smoothstep(.70, 1, abs(v)) * (1 - q) + .0022)
            e2 = smoothstep(.62, .82, q); e1 = smoothstep(.26, .46, q); wt = {"ear1." + S: 1 - e1, "ear2." + S: e1 - e2, "ear3." + S: e2}
            c0 = marks.add(o + fwd * r * .45, (.27, .77, .64), wt); ring = [marks.add(o + (right * math.cos(a) + tan * math.sin(a) * 1.25) * r, (.27, .77, .64), wt) for a in [TAU * h / 8 for h in range(8)]]
            for h in range(8): marks.f.append([c0, ring[h], ring[(h + 1) % 8]] if s > 0 else [c0, ring[h], ring[(h + 1) % 8]])
MARK_ROWS = lambda n: ()
TAU = 2 * math.pi

WZ = .357
WL = {"S": (.100, .020, .335), "E": (.290, .085, WZ + .012), "W": (.445, -.070, WZ + .075), "T": (.470, -.146, WZ + .108),
      "F2m": (.560, -.128, WZ + .060), "F2": (.665, -.150, WZ + .010),
      "F3m": (.735, -.100, WZ + .040), "F3": (1.010, .085, WZ - .125), "F4m": (.680, .085, WZ + .040), "F4": (.820, .365, WZ - .130),
      "F5m": (.530, .150, WZ + .036), "F5": (.555, .420, WZ - .115), "B": (.068, .030, .055)}
def wing_curves(s):
    P = {k: V(s * a, b, c) for k, (a, b, c) in WL.items()}; S = "L" if s > 0 else "R"; n = lambda b: b + "." + S
    def finger(name, m, tip):
        a, b, c = P["W"], P[m], P[tip]; k = (b - a).length / ((b - a).length + (c - b).length); ctrl = (b - a * (1 - k) ** 2 - c * k ** 2) / (2 * k * (1 - k))
        def pos(t): q = a * (1 - t) ** 2 + ctrl * 2 * t * (1 - t) + c * t * t; q.z += .010 * math.sin(TAU * t); return q     # the finger bows, then droops
        def w(t): h = smoothstep(0, .10, t); j = smoothstep(.40, .56, t); return {n("fore"): 1 - h, n(name + "a"): h * (1 - j), n(name + "b"): h * j}
        return pos, w
    f2 = finger("f2", "F2m", "F2")[0], lambda t: {n("fore"): 1 - smoothstep(0, .15, t), n("f2"): smoothstep(0, .15, t)}
    return P, S, n, f2, finger("f3", "F3m", "F3"), finger("f4", "F4m", "F4"), finger("f5", "F5m", "F5")
def blend(a, b, t):
    o = {}
    for k, v in a.items(): o[k] = o.get(k, 0) + v * (1 - t)
    for k, v in b.items(): o[k] = o.get(k, 0) + v * t
    return o
def poly(pts, t):
    pts = [Vector(p) for p in pts]; L = [0]
    for a, b in zip(pts[:-1], pts[1:]): L.append(L[-1] + (b - a).length)
    q = L[-1] * clamp(t); k = max(j for j in range(len(L) - 1) if L[j] <= q + 1e-9); return pts[k].lerp(pts[k + 1], (q - L[k]) / (L[k + 1] - L[k]))
WING_STYLE = {'classic': 0, 'scalloped': 1, 'tattered': 2, 'dragon': 3}
def tube(part, pts, rad, wf, cf, mf, ring=7, knuckle=()):
    rows = []; pts = [Vector(p) for p in pts]; prev = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); a = prev - d * prev.dot(d) if prev else d.cross(V(.1, .2, 1)); a.normalize(); prev = a; b = d.cross(a); t = i / (len(pts) - 1)
        r = rad(t) * (1 + sum(k * math.exp(-((t - q) / .055) ** 2) for q, k in knuckle)); rows.append([part.add(p + (a * math.cos(q) + b * math.sin(q)) * r, cf(t, q), wf(t), mf(t)) for q in [TAU * k / ring for k in range(ring)]])
    part.grid(rows, close=True, flip=True); part.f += [rows[0][:], rows[-1][::-1]]

def wing(memb, bones, s, hi=1, style='classic', marks=None):
    P, S, n, f2, f3, f4, f5 = wing_curves(s)
    veins = lambda u, t, k: max(0, 1 - abs(((t * 2.0 + .35 * math.sin(u * 5 + k)) % 1) - .5) * (9 + 9 * u)) * smoothstep(.08, .3, u) * smoothstep(1.0, .75, u)
    def mcol(u, t, k):            # wine membrane, thin and lit toward the trailing edge, darker by the bones
        c = mix(PAL['wing'], srgb("#8E5A6E"), smoothstep(.25, 1, u) * .75 * math.sin(math.pi * t) ** .6); c = mix(c, srgb("#A8707A"), .30 * smoothstep(.70, 1, u)); c = mix(c, PAL['dark'], .45 * (1 - math.sin(math.pi * clamp(t))) ** 3)
        c = mix(c, srgb("#40263F"), .50 * veins(u, t, k)); rip = .5 + .5 * math.sin(u * 30 + 5 * math.sin(t * 7 + k)); return tuple(x * (.88 + .16 * rip) for x in c)
    def edge(t, amt):             # trailing edge between two fingers: one deep scallop and small slack ones
        base = amt * math.sin(math.pi * t) ** .85
        if style == 'scalloped': base = amt * .7 * math.sin(math.pi * t) ** .8 + .035 * abs(math.sin(math.pi * 3 * t))
        elif style == 'tattered': base += .09 * max(0, math.sin(math.pi * 5 * t + 1)) ** 3 * math.sin(math.pi * t) + .03 * math.sin(17 * t) * math.sin(math.pi * t)
        elif style == 'dragon': base = amt * 1.55 * math.sin(math.pi * t) ** .55
        else: base += .012 * math.sin(math.pi * 3 * t) * math.sin(math.pi * t)
        return base
    def panel(A, B, amt, nt, ns, k, billow=.062):
        rows = []
        for i in range(ns * hi + 1):
            row = []
            for j in range(nt * hi + 1):
                t = j / (nt * hi); u = (i / (ns * hi)) * (1 - edge(t, amt)); p = A[0](u).lerp(B[0](u), t); bell = math.sin(math.pi * t) ** .8
                p.z += billow * bell * math.sin(math.pi * min(1, u * .82 + .06)) ** .8 + .0045 * math.sin(u * 30 + 5 * math.sin(t * 7 + k)) * bell * u
                row.append(memb.add(p, mcol(u, t, k), blend(A[1](u), B[1](u), t), W_))
            rows.append(row)
        memb.grid(rows, flip=(s < 0))
    panel(f2, f3, .10, 4, 9, 0, .012); panel(f3, f4, .19, 8, 11, 1); panel(f4, f5, .18, 8, 11, 2)
    # arm wing: body to little finger, hung from the arm, reaching the ankle
    NA, NB = 15 * hi, 10 * hi; la, lb = (P["E"] - P["S"]).length, (P["W"] - P["E"]).length; ke = la / (la + lb)
    def aw(a): e = smoothstep(ke - .12, ke + .12, a); r = smoothstep(.10, 0, a); return {"chest": r, n("upper"): (1 - r) * (1 - e), n("fore"): (1 - r) * e}
    rows = []
    for i in range(NA + 1):
        a = i / NA; lead = poly([P["S"], P["E"], P["W"]], a); tr = P["B"].lerp(P["F5"], a); tr += (P["W"].lerp(P["S"], .5) - tr) * (edge(a, .30) * .95); row = []
        for j in range(NB + 1):
            b = j / NB; p = lead.lerp(tr, b)
            if a > .7: p = p.lerp(f5[0](b) + (lead - P["W"]) * (1 - b) + (tr - P["F5"]) * b, smoothstep(.7, 1, a)) if a < 1 else f5[0](b)
            p.z += .072 * math.sin(math.pi * a) ** .8 * math.sin(math.pi * b) ** .8 * (1 if a < 1 else 0) + .004 * math.sin(b * 22 + 3 * a) * math.sin(math.pi * a)
            low = smoothstep(.15, .95, b); wb = blend({"body": low, "chest": 1 - low}, blend(aw(a), f5[1](b), smoothstep(.45, 1, a) * smoothstep(0, .25, b)), smoothstep(0, .30, a)); row.append(memb.add(p, mcol(b * .95, a, 3), wb, W_))
        rows.append(row)
    memb.grid(rows, flip=(s > 0))
    rows = []                     # the small sail in front of the elbow
    for i in range(8 * hi + 1):
        a = i / (8 * hi); l = poly([P["S"], P["E"], P["W"]], a); q = l.lerp(P["S"].lerp(P["W"], a), .80); rows.append([memb.add(l.lerp(q, k / 2) + V(0, 0, .010 * math.sin(math.pi * k / 2) * math.sin(math.pi * a)), mix(PAL['wing'], PAL['dark'], .5), aw(a), W_) for k in range(3)])
    memb.grid(rows, flip=(s < 0))
    # bones: forearm with muscle, long fingers with knuckles, hooked thumb
    dk = lambda t, q: tuple(x * (1.05 + .35 * math.sin(q)) for x in mix(PAL['dark'], srgb("#4A3A4E"), .35 + .3 * t)); DM = lambda t: D_
    tube(bones, [poly([P["S"], P["E"], P["W"]], k / (14 * hi)) for k in range(14 * hi + 1)], lambda t: .031 * (1 - .52 * smoothstep(.1, .9, t)) + .004 * math.exp(-((t - .72) / .14) ** 2), aw, dk, DM, 8 * hi, ((ke, .62), (1, .66)))
    for f, r0, N in ((f3, .0118, 12), (f4, .0108, 11), (f5, .0108, 11), (f2, .0088, 6)):
        tube(bones, [f[0](k / (N * hi)) + V(0, 0, .002) for k in range(N * hi + 1)], lambda t: r0 * (1 - .78 * t) + .0008, f[1], dk, DM, 6 * hi, ((.48, .62), (.03, .40)))
    a, b, c = P["W"], P["W"].lerp(P["T"], .55) + V(s * .006, 0, .016), P["T"]; tube(bones, [a.lerp(b, t).lerp(b.lerp(c, t), t) for t in [k / (6 * hi) for k in range(6 * hi + 1)]], lambda t: .0165 * (1 - .85 * t ** 1.4) + .0008, lambda t: {n("fore"): 1 - smoothstep(0, .3, t), n("thumb"): smoothstep(0, .3, t)}, lambda t, q: mix(PAL['dark'], srgb("#B9A9A0"), smoothstep(.55, .75, t)), DM, 6 * hi)
    if marks is not None:         # one freckle on each knuckle, top side
        for f, r in ((f3, .0030), (f4, .0028), (f5, .0026)):
            for t, m in ((.47, 1.0),):
                p = f[0](t) + V(0, 0, .0135 if t > .1 else .017); wt = f[1](t); c0 = marks.add(p + V(0, 0, r * .4), (.27, .77, .64), wt); ring = [marks.add(p + V(math.cos(q) * r * m, math.sin(q) * r * m, 0), (.27, .77, .64), wt) for q in [TAU * h / 8 for h in range(8)]]
                for h in range(8): marks.f.append([c0, ring[h], ring[(h + 1) % 8]])

def feet(part, hi=1):
    dk = lambda t, q=0: tuple(x * 1.2 for x in PAL['dark']); D = lambda t: D_
    for s in (1, -1):
        S = "L" if s > 0 else "R"; ank = V(s * .064, -.008, .036)
        tube(part, [V(s * .062, .004, .085), V(s * .064, .004, .058), ank], lambda t: .021 - .008 * t, lambda t: {"leg." + S: 1 - smoothstep(.5, 1, t), "foot." + S: smoothstep(.5, 1, t)}, dk, D, 7 * hi)
        for k, ang in enumerate((-.52, -.02, .46, math.pi)):
            d = V(math.sin(ang) * .85, -math.cos(ang), 0).normalized(); L = (.050, .056, .048, .030)[k]
            pts = [ank + d * (L * t) + V(0, 0, .012 * math.sin(math.pi * min(1, t * .9)) - .026 * t * t) for t in [j / (5 * hi) for j in range(5 * hi + 1)]]
            tube(part, pts, lambda t: .0105 - .0035 * t + .0022 * math.exp(-((t - .85) / .16) ** 2), lambda t: {"foot." + S: 1}, dk, D, 6 * hi)
            e = pts[-1]; tube(part, [e + d * (.020 * t) + V(0, 0, -.004 * t - .016 * t * t) for t in [j / (3 * hi) for j in range(3 * hi + 1)]], lambda t: .0058 * (1 - t) ** .8 + .0004, lambda t: {"foot." + S: 1}, lambda t, q: srgb("#CDBFB2"), lambda t: D_, 5 * hi)

def face(eyes, gloss, lids, nose, teeth, mouth, hi=1):
    R = EYE['r']
    for s in (1, -1):
        S = "L" if s > 0 else "R"; c = V(EYE['c'][0] * s, *EYE['c'][1:]); f = V(EYE['d'][0] * s, *EYE['d'][1:]).normalized(); u = f.cross(V(0, 0, 1)).normalized(); v = u.cross(f)
        dirn = lambda th, ph: f * math.cos(th) + (u * math.cos(ph) + v * math.sin(ph)) * math.sin(th); NP = 28; rows = []
        for th in (0, .16, .30, .40, .44, .54, .66, .78, .86, .90, .96, 1.10, 1.35, 1.7, 2.2):
            row = []
            for k in range(NP):
                ph = TAU * k / NP; vert = math.sin(ph); ray = .5 + .5 * math.sin(ph * 13 + 2 * math.sin(ph * 5))
                if th < .42: col = (.010, .005, .012)
                elif th < .88:                                     # amber: honey at the bottom, deep copper above
                    q = clamp(.55 - .55 * vert); col = mix(srgb("#8A3E14"), srgb("#F6B94C"), q ** 1.15); col = mix(col, srgb("#FFE09A"), .22 * ray * q * smoothstep(.84, .55, th)); col = mix(col, srgb("#5A2418"), smoothstep(.70, .88, th) * .75)
                elif th < .93: col = (.022, .008, .018)
                else: col = mix((.80, .74, .74), (.36, .27, .34), clamp(.45 + .55 * vert) * .8)
                p = c + dirn(th, ph) * R * (1 + .045 * smoothstep(.95, .2, th)); row.append(eyes.add(p, col, {"eye." + S: 1}))
                if th == 0: row = [row[0]] * NP; break
            rows.append(row)
        eyes.grid(rows, close=True)
        for ox, oy, r in ((-.36, .40, .0148), (.30, -.36, .0062)):
            d = (f + u * ox * .8 + v * oy * .8).normalized(); a = d.cross(V(0, 0, 1)).normalized(); b = a.cross(d); cc = c + d * (R * 1.040 + .0016); m = gloss.add(cc + d * .001, (1, 1, 1), {"head": 1}); ring = [gloss.add(cc + (a * math.cos(q) * .9 + b * math.sin(q) * 1.12) * r, (1, 1, 1), {"head": 1}) for q in [TAU * k / 14 for k in range(14)]]
            for k in range(14): gloss.f.append([m, ring[k], ring[(k + 1) % 14]])
        # lids: thick shells that hinge on the eye; the upper one rests low and tilts for attitude
        for up in (1, -1):
            bone = ("lidU." if up > 0 else "lidD.") + S; rows = []; NK = 18 * hi
            prof = [(0, 1.052), (0, 1.115), (.10, 1.135), (.30, 1.140), (.55, 1.125), (.85, 1.085), (1.15, 1.03)]
            for i, (de, rr) in enumerate(prof):
                row = []
                for k in range(NK + 1):
                    az = -1.50 + 3.0 * k / NK; out = s * az / 1.5                              # +1 at the outer corner
                    el = ((.76 - .16 * out - .06 * math.cos(az) - (.06 if s > 0 else 0)) if up > 0 else (.66 - .05 * out - .02 * math.cos(az))) * math.cos(az * .72) ** .5 + de; el *= up
                    d = (f * math.cos(az) + u * math.sin(az)) * math.cos(el) + v * math.sin(el); col = PAL['light'] if up < 0 else mix(PAL['light'], PAL['body'], .30 + .6 * min(1, de))
                    if i <= 1: col = (.030, .014, .030) if up > 0 else tuple(x * .55 for x in PAL['light'])
                    row.append(lids.add(c + d * R * rr, col, {bone: 1}, D_ if i <= 1 and up > 0 else mm(L_, B_, .3 + .6 * min(1, de)) if up > 0 else L_))
                rows.append(row)
            lids.grid(rows, flip=(up > 0))
    # nose: a small soft leaf, wider than tall, with a fold above it
    rows = []; NU, NV = 14 * hi, 9 * hi; c = V(0, -.214, .452)
    for i in range(NV + 1):
        th = math.pi * i / NV; row = []
        for k in range(NU):
            ph = TAU * k / NU; d = V(math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)); top = smoothstep(-.4, .8, d.z)
            p = V(d.x * .0235 * (.70 + .42 * top) , d.y * .0135, d.z * .0150 - .0055 * abs(d.x) ** 1.6 * (1 - top) + .0035 * abs(d.x)); nost = math.exp(-((abs(d.x) - .52) / .20) ** 2 - ((d.z + .12) / .28) ** 2) * (d.y < 0); p.y += .0055 * nost
            row.append(nose.add(c + p, mix(srgb("#7A3F4E"), srgb("#2A1420"), nost * .9 + .25 * (1 - top)), {"head": 1}, S_))
            if i in (0, NV): row = [row[0]] * NU; break
        rows.append(row)
    nose.grid(rows, close=True, flip=True)
    # fangs: short, curved, only the tips show; tongue in the pocket
    for x, L in ((.027, .0175), (-.0245, .0160)):
        top = V(x, -.2005 + 1.6 * abs(x) ** 1.5, lipz(x) + .006); tube(teeth, [top + V(-x * .06 * t, .003 * t * t, -L * t) for t in [j / (4 * hi) for j in range(4 * hi + 1)]], lambda t: .0056 * (1 - t) ** .75 + .0003, lambda t: {"head": 1}, lambda t, q: srgb("#F2E8DA"), lambda t: L_, 7 * hi)
    rows = []
    for i in range(8):
        t = i / 7; w = .030 * math.sin(math.pi * (.25 + .72 * t)) ** .6; rows.append([mouth.add(V(w * x, -.112 - .062 * t, .392 + .003 * math.sin(math.pi * t) - .003 * x * x), mix(srgb("#7A2F40"), srgb("#B45563"), t), {"mouth": 1}, S_) for x in (-1, -.6, 0, .6, 1)])
    mouth.grid(rows, flip=False)
