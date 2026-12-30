"""Build "The Hollow" cave: SDF -> sculpted mesh -> baked vertex AO -> chunks.

Outputs
  art/blender/hollow_cave.blend     editable source (mesh chunks, markers, guide)
  assets/hollow/cave.glb             game mesh (chunked, COLOR_0 = AO, sediment, wet, region)
  assets/hollow/cave_sdf.bin         Int8 collision distance field (game axes), 1 m cells
  assets/hollow/layout.json          markers, starseeds, discoveries, guide, sdf header

Run:  blender -b -P art/tools/build_cave.py   (or python with the bpy module)
Needs numpy, scipy and scikit-image in Blender's Python.
"""
import os, sys, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage
from blender_env import *  # noqa
import hollow_layout as L

T0 = time.time()
def log(*a):
    print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)

STEP = 0.5
bmin = np.array(L.BOUNDS_MIN); bmax = np.array(L.BOUNDS_MAX)
shape = tuple(int(math.ceil((bmax[i] - bmin[i]) / STEP)) + 1 for i in range(3))
log("grid", shape, np.prod(shape) / 1e6, "M cells")
xs = bmin[0] + np.arange(shape[0]) * STEP
ys = bmin[1] + np.arange(shape[1]) * STEP
zs = bmin[2] + np.arange(shape[2]) * STEP

rng = np.random.default_rng(7)

def fbm(periods_amps):
    out = np.zeros(shape, np.float32)
    for period, amp in periods_amps:
        n = [max(4, int(shape[i] * STEP / period) + 4) for i in range(3)]
        lat = rng.standard_normal(n).astype(np.float32)
        zf = [shape[i] / (n[i] - 3) for i in range(3)]
        up = ndimage.zoom(lat, zf, order=3, mode='wrap', prefilter=False)
        out += amp * up[:shape[0], :shape[1], :shape[2]]
    return out

log("noise")
CACHE = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"hollow_noise_{shape[0]}_{shape[1]}_{shape[2]}.npz")
if os.path.exists(CACHE):
    _c = np.load(CACHE)
    N_LARGE, N_RIDGE, N_FINE, N_DRAPE, STRATA = (_c[k] for k in ("a", "b", "c", "d", "e"))
    log("noise from cache")
else:
  N_LARGE = fbm([(18, 0.6), (8, 0.45)])
  # ridged mid-frequency noise: craggy ledges and sharp creases instead of blobs
  _r = fbm([(4.5, 1.0)])
  N_RIDGE = (np.abs(_r) * -1.0 + 0.45).astype(np.float32)
  del _r
  N_FINE = fbm([(2.2, 0.2), (1.1, 0.09)])
  # vertical drapery: noise stretched along Z (flowstone curtains on ceilings and walls)
  def drapery():
      n = [max(4, int(shape[0] * STEP / 2.2) + 4), max(4, int(shape[1] * STEP / 2.2) + 4), max(4, int(shape[2] * STEP / 9) + 4)]
      lat = rng.standard_normal(n).astype(np.float32)
      zf = [shape[i] / (n[i] - 3) for i in range(3)]
      return ndimage.zoom(lat, zf, order=3, mode='wrap', prefilter=False)[:shape[0], :shape[1], :shape[2]]
  N_DRAPE = drapery()
  # warped strata, faint
  _w = fbm([(30, 6.0)])
  STRATA = (np.sin((zs[None, None, :] + _w) * 1.7) * 0.1).astype(np.float32)
  del _w
  np.savez(CACHE, a=N_LARGE, b=N_RIDGE, c=N_FINE, d=N_DRAPE, e=STRATA)

air = np.full(shape, 50.0, np.float32)

def smin_into(sl, d, k):
    a = air[sl]
    h = np.clip(k - np.abs(a - d), 0, None) / k
    air[sl] = np.minimum(a, d) - h * h * k * 0.25

def smax_neg_into(sl, d, k):
    """air = smooth max(air, -d): carve solid d into the air."""
    a = air[sl]
    h = np.clip(k - np.abs(a + d), 0, None) / k
    air[sl] = np.maximum(a, -d) + h * h * k * 0.25

def idx_range(lo, hi, axis):
    i0 = max(0, int((lo - bmin[axis]) / STEP))
    i1 = min(shape[axis], int(math.ceil((hi - bmin[axis]) / STEP)) + 1)
    return slice(i0, i1)

def region(lo, hi):
    return (idx_range(lo[0], hi[0], 0), idx_range(lo[1], hi[1], 1), idx_range(lo[2], hi[2], 2))

def coords(sl):
    return (xs[sl[0]][:, None, None], ys[sl[1]][None, :, None], zs[sl[2]][None, None, :])

log("caverns")
for name, (c, r, floor, amp) in L.CAVERNS.items():
    c = np.array(c, float); r = np.array(r, float)
    sl = region(c - r - 6, c + r + 6)
    X, Y, Z = coords(sl)
    qx, qy, qz = (X - c[0]) / r[0], (Y - c[1]) / r[1], (Z - c[2]) / r[2]
    d = (np.sqrt(qx * qx + qy * qy + qz * qz) - 1.0) * r.min()
    if floor is not None:
        d = np.maximum(d, floor + N_LARGE[sl] * amp * 0.5 - Z)
    ceil = np.clip((Z - c[2]) / r[2], 0, 1)          # 0 at mid height, 1 at the ceiling
    d = (d + N_LARGE[sl] * amp + N_RIDGE[sl] * min(1.4, amp * 0.8) + N_FINE[sl] * min(1.0, amp)
         + STRATA[sl] * min(1.0, amp) + N_DRAPE[sl] * (0.25 + 0.9 * ceil) * min(1.2, amp * 0.6))
    smin_into(sl, d.astype(np.float32), 3.0)

log("tunnels")
for name, pts in L.TUNNELS.items():
    for a, b in zip(pts[:-1], pts[1:]):
        pa = np.array(a[:3], float); pb = np.array(b[:3], float)
        ra, rb = a[3], b[3]
        m = max(ra, rb) + 3
        sl = region(np.minimum(pa, pb) - m, np.maximum(pa, pb) + m)
        X, Y, Z = coords(sl)
        ba = pb - pa
        t = np.clip(((X - pa[0]) * ba[0] + (Y - pa[1]) * ba[1] + (Z - pa[2]) * ba[2]) / ba.dot(ba), 0, 1)
        dx = X - (pa[0] + t * ba[0]); dy = Y - (pa[1] + t * ba[1]); dz = Z - (pa[2] + t * ba[2])
        rr = ra + (rb - ra) * t
        d = np.sqrt(dx * dx + dy * dy + dz * dz) - rr
        d = (d + N_LARGE[sl] * np.minimum(0.7, rr * 0.22) + N_RIDGE[sl] * np.minimum(0.5, rr * 0.15)
             + N_DRAPE[sl] * np.minimum(0.4, rr * 0.12) + N_FINE[sl] * 0.6)
        smin_into(sl, d.astype(np.float32), 1.6)

log("skylight and arches")
def sweep(pts, solid, k):
    for a, b in zip(pts[:-1], pts[1:]):
        pa = np.array(a[:3], float); pb = np.array(b[:3], float); ra, rb = a[3], b[3]
        m = max(ra, rb) + 4
        sl = region(np.minimum(pa, pb) - m, np.maximum(pa, pb) + m)
        X, Y, Z = coords(sl); ba = pb - pa
        t = np.clip(((X - pa[0]) * ba[0] + (Y - pa[1]) * ba[1] + (Z - pa[2]) * ba[2]) / ba.dot(ba), 0, 1)
        d = np.sqrt((X - pa[0] - t * ba[0]) ** 2 + (Y - pa[1] - t * ba[1]) ** 2 + (Z - pa[2] - t * ba[2]) ** 2) - (ra + (rb - ra) * t)
        d = (d + N_LARGE[sl] * 0.8 + N_FINE[sl] * 0.4).astype(np.float32)
        (smax_neg_into if solid else smin_into)(sl, d, k)
sweep(L.SKYLIGHT, False, 2.0)
for pts in L.ARCHES.values():
    sweep(pts, True, 3.0)

log("solids")
for name, (c, h, rnd) in L.SOLID_BOXES.items():
    c = np.array(c); h = np.array(h)
    sl = region(c - h - 4, c + h + 4)
    X, Y, Z = coords(sl)
    qx = np.abs(X - c[0]) - h[0] + rnd; qy = np.abs(Y - c[1]) - h[1] + rnd; qz = np.abs(Z - c[2]) - h[2] + rnd
    outside = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    inside = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0)
    d = outside + inside - rnd + N_LARGE[sl] * 0.6 + N_FINE[sl] * 0.5
    smax_neg_into(sl, d.astype(np.float32), 2.0)

# Natural columns: hourglass pillars where stalactite met stalagmite
COLUMNS = [((84, -14), -16, 21, 2.2), ((106, 12), -16, 19, 1.6), ((70, 10), -16, 18, 1.3),
           ((55, -66), -32, -12, 1.8), ((118, 20), -16, 13, 1.2)]
for (cx, cy), z0, z1, rr in COLUMNS:
    sl = region((cx - rr - 4, cy - rr - 4, z0 - 2), (cx + rr + 4, cy + rr + 4, z1 + 2))
    X, Y, Z = coords(sl)
    zt = np.clip((Z - z0) / (z1 - z0), 0, 1)
    waist = rr * (0.55 + 0.9 * (2 * zt - 1) ** 2)
    d = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) - waist + N_LARGE[sl] * 0.5 + N_FINE[sl] * 0.4
    smax_neg_into(sl, d.astype(np.float32), 2.5)

# ---- chisel: turn noise into designed planes -------------------------------
# 1. strata: the rock steps in and out in slabs, flat on top and undercut below
# 2. facets: every block of a loose cell pattern tilts its own way
log("chisel")
near_i = np.nonzero(np.abs(air) < 5.0)
P = np.stack([bmin[a] + near_i[a] * STEP for a in range(3)], 1).astype(np.float32)
strength = np.full(len(P), 0.24, np.float32)
for c, r, s_ in L.CHISEL:
    q = np.sqrt((((P - np.array(c, np.float32)) / np.array(r, np.float32)) ** 2).sum(1))
    strength = np.maximum(strength, s_ * np.clip((1.12 - q) / 0.25, 0, 1))
# the roost keeps a smooth ceiling: Moka hangs there when the game opens
strength *= np.clip((np.linalg.norm(P - np.array(L.MARKERS['spawn'], np.float32), axis=1) - 2.5) / 3.0, 0, 1)
from scipy.spatial import cKDTree
def cells(period, squash, seed):
    r3 = np.random.default_rng(seed)
    ax = [np.arange(bmin[a] - period, bmax[a] + period, period * (squash if a == 2 else 1)) for a in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    G = G + r3.uniform(-.48, .48, G.shape) * np.array([period, period, period * squash])
    D = r3.standard_normal(G.shape); D[:, 2] *= 0.45; D /= np.linalg.norm(D, axis=1, keepdims=True)
    scale = np.array([1, 1, 1 / squash])
    _, i = cKDTree(G * scale).query(P * scale, workers=-1)
    tilt = ((P - G[i]) * D[i]).sum(1) / period
    return (np.clip(tilt, -.6, .6) * 1.0 + r3.uniform(-.5, .5, len(G))[i]).astype(np.float32)
wz = P[:, 2] + N_LARGE[near_i] * 1.6 + 0.05 * P[:, 0]
H = 3.4
u = wz / H; lay = np.floor(u); fr = u - lay
bold = 0.45 + 0.55 * np.abs(np.sin(lay * 12.9898 + 1.3) * 1.0)           # no two slabs alike
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
slab = (sstep(0.10, 0.62, fr) - 0.55) * bold
patch = sstep(-0.35, 0.45, N_LARGE[near_i])                               # calm stretches between the ledges
BOLD = np.zeros(shape, np.float32); BOLD[near_i] = np.clip(strength * 1.4 - 0.34, 0, 1)      # tight tunnels keep their full width
disp = strength * (2.1 * slab * (0.35 + 0.65 * patch) + 1.7 * cells(6.5, 0.8, 41) + 0.6 * cells(2.8, 0.7, 42))
air[near_i] += disp.astype(np.float32)
del P, near_i, wz, u, lay, fr, slab, patch, disp, strength
# whatever the chisel did, the ways through stay open
for name, pts in L.TUNNELS.items():
    if True:
        for a, b in zip(pts[:-1], pts[1:]):
            pa = np.array(a[:3], float); pb = np.array(b[:3], float); k = 0.72
            m = max(a[3], b[3]) + 2
            sl = region(np.minimum(pa, pb) - m, np.maximum(pa, pb) + m)
            X, Y, Z = coords(sl); ba = pb - pa
            t = np.clip(((X - pa[0]) * ba[0] + (Y - pa[1]) * ba[1] + (Z - pa[2]) * ba[2]) / ba.dot(ba), 0, 1)
            d = np.sqrt((X - pa[0] - t * ba[0]) ** 2 + (Y - pa[1] - t * ba[1]) ** 2 + (Z - pa[2] - t * ba[2]) ** 2) - np.maximum(k * (a[3] + (b[3] - a[3]) * t), np.minimum(a[3] + (b[3] - a[3]) * t, 1.7))
            smin_into(sl, d.astype(np.float32), 0.8)

# Stalactites and stalagmites big enough to matter for flight, grown from the
# real ceiling/floor of each cavern (found by marching the field vertically).
def grow_spikes(cname, count, down, len_rng, rad_rng, seed):
    r2 = np.random.default_rng(seed)
    c, rr_, floor, amp = L.CAVERNS[cname]
    placed = 0
    for _ in range(count * 6):
        if placed >= count:
            break
        ang = r2.uniform(0, 2 * math.pi); rad = math.sqrt(r2.uniform(0, 1)) * 0.85
        x = c[0] + math.cos(ang) * rad * rr_[0]; y = c[1] + math.sin(ang) * rad * rr_[1]
        ix = int((x - bmin[0]) / STEP); iy = int((y - bmin[1]) / STEP)
        if not (0 <= ix < shape[0] and 0 <= iy < shape[1]):
            continue
        col = air[ix, iy, :]
        iz0 = int((c[2] - bmin[2]) / STEP)
        if col[iz0] > -1.0:
            continue
        rng_z = range(iz0, shape[2]) if down else range(iz0, -1, -1)
        hit = None
        for iz in rng_z:
            if col[iz] > 0:
                hit = iz; break
        if hit is None:
            continue
        zs0 = zs[hit] + (0.4 if down else -0.4)
        length = r2.uniform(*len_rng); base = r2.uniform(*rad_rng)
        z1 = zs0 - length if down else zs0 + length
        lo = (x - base - 2, y - base - 2, min(zs0, z1) - 2); hi = (x + base + 2, y + base + 2, max(zs0, z1) + 2)
        sl = region(lo, hi)
        X, Y, Z = coords(sl)
        t = np.clip((zs0 - Z) / length if down else (Z - zs0) / length, 0, 1.2)
        prof = base * np.clip(1 - t, 0, 1) ** 1.6 + 0.05        # tapering cone with a soft belly
        d = np.sqrt((X - x) ** 2 + (Y - y) ** 2) - prof
        d = np.where(t >= 1.0, np.maximum(d, (t - 1.0) * length), d)
        d = d + N_FINE[sl] * 0.25
        smax_neg_into(sl, d.astype(np.float32), 0.8)
        placed += 1
    log(cname, "spikes", placed)

grow_spikes("great_hollow", 46, True, (3, 9), (0.7, 1.9), 11)
grow_spikes("great_hollow", 26, False, (2, 6), (0.9, 2.2), 12)
grow_spikes("fungal_garden", 14, True, (2, 6), (0.5, 1.3), 13)
grow_spikes("roost", 5, True, (0.8, 1.8), (0.3, 0.6), 14)
grow_spikes("crystal_crown", 6, True, (1.5, 3), (0.4, 0.9), 15)

rock = air   # the field is negative in open air, positive inside rock

log("sdf done")

# ----------------------------------------------------------------------------
# Collision grid: 1 m cells, game axes (x, y = z_blender, z = -y_blender), Int8 * 16
CELL = 1.0
gmin = np.array([bmin[0], bmin[2], -bmax[1]])
gmax = np.array([bmax[0], bmax[2], -bmin[1]])
gshape = tuple(int(math.floor((gmax[i] - gmin[i]) / CELL)) + 1 for i in range(3))
gx = gmin[0] + np.arange(gshape[0]) * CELL
gy = gmin[1] + np.arange(gshape[1]) * CELL
gz = gmin[2] + np.arange(gshape[2]) * CELL
BX = (gx - bmin[0]) / STEP
BY = (-gz - bmin[1]) / STEP
BZ = (gy - bmin[2]) / STEP
IZ, IY, IX = np.meshgrid(np.arange(gshape[2]), np.arange(gshape[1]), np.arange(gshape[0]), indexing='ij')
# the 1 m grid can't hold every sharp ledge, so it leans towards solid: better to stop a
# hand's width early than to let a camera into the rock
safe = rock + 0.65 * BOLD * (ndimage.maximum_filter(rock, size=3) - rock)
vals = ndimage.map_coordinates(safe, np.stack([BX[IX].ravel(), BY[IZ].ravel(), BZ[IY].ravel()]), order=1, mode='nearest')
del IZ, IY, IX
q = np.clip(np.round(vals * 16), -127, 127).astype(np.int8)
q.tofile(os.path.join(ASSET_DIR, "cave_sdf.bin"))
log("collision grid", gshape, q.nbytes, "bytes")
sdf_header = {"origin": gmin.tolist(), "cell": CELL, "size": list(gshape), "scale": 1 / 16,
              "order": "x fastest, then y, then z (game axes, Y up)"}

if os.environ.get("SDF_ONLY"):
    log("collision grid only"); sys.exit(0)

# ----------------------------------------------------------------------------
from skimage import measure
log("marching cubes")
pad = np.pad(rock, 1, mode='edge')
verts, faces, _, _ = measure.marching_cubes(pad, level=0.0, spacing=(STEP, STEP, STEP), allow_degenerate=False)
del pad
verts = verts - STEP + bmin
log("mc", len(verts), "verts", len(faces), "faces")
faces = faces[:, ::-1].copy()

import bmesh
sc = reset_scene()
me = bpy.data.meshes.new("HollowCave")
me.vertices.add(len(verts))
me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
me.loops.add(len(faces) * 3)
me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
me.polygons.add(len(faces))
me.polygons.foreach_set("loop_start", np.arange(0, len(faces) * 3, 3, dtype=np.int32))
me.update(); me.validate()
cave = bpy.data.objects.new("HollowCave", me)
sc.collection.objects.link(cave)
bpy.context.view_layer.objects.active = cave
cave.select_set(True)
log("mesh built")

# Check orientation: normals must point into the air (inside of the cave)
from mathutils import Vector
votes = 0
for si in range(0, len(me.polygons), max(1, len(me.polygons) // 400)):
    pl = me.polygons[si]
    probe = np.array(pl.center[:]) + np.array(pl.normal[:]) * 0.8
    pi = np.clip(np.round((probe - bmin) / STEP).astype(int), 0, np.array(shape) - 1)
    votes += 1 if rock[tuple(pi)] > 0 else -1
log("orientation votes (positive = pointing into rock):", votes)
if votes > 0:
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.flip_normals(); bpy.ops.object.mode_set(mode='OBJECT')
    log("flipped normals")

mod = cave.modifiers.new("Decimate", 'DECIMATE')
mod.ratio = min(1.0, 330000 / len(me.polygons))
mod.use_collapse_triangulate = True
bpy.ops.object.modifier_apply(modifier="Decimate")
mod = cave.modifiers.new("Smooth", 'SMOOTH')
mod.factor = 0.2; mod.iterations = 1
bpy.ops.object.modifier_apply(modifier="Smooth")
me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
me.update()
log("decimated to", len(me.polygons), "faces")

# ----------------------------------------------------------------------------
# Vertex masks
nv = len(me.vertices)
V = np.zeros(nv * 3, np.float32); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
Nrm = np.zeros(nv * 3, np.float32); me.vertices.foreach_get("normal", Nrm); Nrm = Nrm.reshape(-1, 3)
gi = ((V - bmin) / STEP).T
sed_noise = ndimage.map_coordinates(N_LARGE, gi, order=1, mode='nearest')
fine = ndimage.map_coordinates(N_FINE, gi, order=1, mode='nearest')
sediment = np.clip((Nrm[:, 2] - 0.45) * 2.4 + sed_noise * 0.6 + fine, 0, 1)

def near(pt, radius, falloff):
    d = np.linalg.norm(V - np.array(pt, float), axis=1)
    return np.clip(1 - (d - radius) / falloff, 0, 1)

wet = np.maximum.reduce([
    near(L.MARKERS["pool"], 12, 6) * np.clip(1 - (V[:, 2] + 13) / 4, 0, 1),
    near((92, 32, 0), 2, 5) * (np.abs(V[:, 0] - 92) < 7) * (V[:, 1] > 26),
    near(L.CAVERNS["falls_alcove"][0], 3, 3),
])
region_id = np.zeros(nv)
region_id = np.maximum(region_id, near(L.CAVERNS["fungal_garden"][0], 18, 10) * 0.34)
region_id = np.maximum(region_id, near(L.TUNNELS["root_crawl"][2][:3], 14, 8) * 0.34)
crys = np.maximum.reduce([near(L.CAVERNS["crystal_crown"][0], 9, 8), near(L.CAVERNS["geode"][0], 3.5, 3),
                          near((129, 16, 50), 4, 14)])
region_id = np.where(crys > 0.01, 0.34 + 0.33 * crys, region_id)
ruin = near(L.MARKERS["monument"], 14, 8) * (V[:, 2] < -2)
region_id = np.maximum(region_id, ruin)

# ----------------------------------------------------------------------------
# Bake ambient occlusion into vertex colours with Cycles
col = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
me.color_attributes.active_color = col
me.color_attributes.render_color_index = 0
mat = bpy.data.materials.new("CaveRock")
mat.use_nodes = True
me.materials.append(mat)

sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = 16
sc.world = bpy.data.worlds.new("W"); sc.world.use_nodes = True
sc.world.light_settings.distance = 9.0
log("baking AO on", nv, "verts ...")
ao = np.ones(nv)
try:
    sc.render.bake.target = 'VERTEX_COLORS'
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    buf = np.zeros(nv * 4, np.float32)
    col.data.foreach_get("color", buf)
    ao = buf.reshape(-1, 4)[:, 0]
    log("AO range", float(ao.min()), float(ao.mean()), float(ao.max()))
except Exception as e:
    log("AO bake failed:", e)
ao = np.clip(ao, 0, 1) ** 0.8
rgba = np.stack([ao, sediment, wet, region_id], 1).astype(np.float32)
col.data.foreach_set("color", rgba.ravel())

# ---- the painting's light: real lamps and bounce light, baked with Cycles ----
log("light bake")
pr0 = mat.node_tree.nodes.get("Principled BSDF")
pr0.inputs["Base Color"].default_value = (0.42, 0.33, 0.27, 1); pr0.inputs["Roughness"].default_value = 1.0
lcol = bpy.data.collections.new("PaintersLights"); sc.collection.children.link(lcol)
for i, (kind, pos, aim, rgb, watts, size) in enumerate(L.LIGHTS):
    ld = bpy.data.lights.new(f"light_{i:02d}", kind); ld.color = rgb; ld.energy = watts
    if kind == 'SPOT':
        ld.spot_size = size; ld.spot_blend = 0.35; ld.shadow_soft_size = 0.7
    elif kind == 'AREA':
        ld.shape = 'DISK'; ld.size = size
    else:
        ld.shadow_soft_size = size
    lo = bpy.data.objects.new(ld.name, ld); lo.location = pos
    if aim:
        lo.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    lcol.objects.link(lo)
lit = me.color_attributes.new("Lit", 'FLOAT_COLOR', 'POINT')
me.color_attributes.active_color = lit
sc.cycles.samples = int(os.environ.get('LIGHT_SAMPLES', 14)); sc.cycles.max_bounces = 2; sc.cycles.diffuse_bounces = 2
sc.render.bake.use_pass_direct = True; sc.render.bake.use_pass_indirect = True; sc.render.bake.use_pass_color = False
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, target='VERTEX_COLORS')
buf = np.zeros(nv * 4, np.float32); lit.data.foreach_get("color", buf)
LIGHT = np.clip(np.nan_to_num(buf.reshape(-1, 4)[:, :3]), 0, 8)
# one gentle blur over the mesh takes out sampling speckle but keeps the shapes
ed = np.zeros(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
for _ in range(3):
    acc = LIGHT.copy(); cnt = np.ones(nv)
    for a_, b_ in ((0, 1), (1, 0)):
        for k_ in range(3):
            acc[:, k_] += np.bincount(ed[:, a_], LIGHT[ed[:, b_], k_], nv)
        cnt += np.bincount(ed[:, a_], minlength=nv)
    LIGHT = 0.5 * LIGHT + 0.5 * acc / cnt[:, None]
log("light percentiles", np.percentile(LIGHT.max(1), [5, 25, 50, 75, 95, 99.5]).round(3))
lit.data.foreach_set("color", np.concatenate([LIGHT, np.ones((nv, 1))], 1).astype(np.float32).ravel())
at = me.attributes.new("_LIGHT", 'FLOAT_VECTOR', 'POINT')
at.data.foreach_set("vector", LIGHT.astype(np.float32).ravel())
me.color_attributes.active_color = me.color_attributes["Col"]; col = me.color_attributes["Col"]
# the same light as a 2 m volume (game axes) for props, Moka, water and haze
VC = 2.0
vs = tuple(int(math.ceil((gmax[i] - gmin[i]) / VC)) + 1 for i in range(3))
gzv, gyv, gxv = np.meshgrid(*[gmin[a] + np.arange(vs[a]) * VC for a in (2, 1, 0)], indexing='ij')
Q = np.stack([gxv.ravel(), -gzv.ravel(), gyv.ravel()], 1)
dd, ii = cKDTree(V).query(Q, k=12, workers=-1)
wgt = 1 / (dd + 0.8) ** 2; wgt /= wgt.sum(1, keepdims=True)
vol = (LIGHT[ii] * wgt[..., None]).sum(1)
vol = np.stack([ndimage.gaussian_filter(vol[:, k_].reshape(vs[2], vs[1], vs[0]), 0.7) for k_ in range(3)], -1)
enc = np.clip(np.sqrt(vol / 4.0) * 255, 0, 255).astype(np.uint8)
np.concatenate([enc, np.full(enc.shape[:3] + (1,), 255, np.uint8)], -1).tofile(os.path.join(ASSET_DIR, "cave_light.bin"))
log("light volume", vs)

# Preview material for Blender (the game replaces it with the echo shader)
nt = mat.node_tree
pr = nt.nodes.get("Principled BSDF")
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
sep = nt.nodes.new("ShaderNodeSeparateColor")
nt.links.new(vc.outputs[0], sep.inputs[0])
mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = 'RGBA'
mix.inputs[6].default_value = (0.08, 0.1, 0.14, 1)
mix.inputs[7].default_value = (0.13, 0.15, 0.13, 1)
nt.links.new(sep.outputs[1], mix.inputs[0])
mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
mul.inputs[0].default_value = 1.0
nt.links.new(mix.outputs[2], mul.inputs[6])
nt.links.new(sep.outputs[0], mul.inputs[7])
nt.links.new(mul.outputs[2], pr.inputs["Base Color"])
pr.inputs["Roughness"].default_value = 0.85
log("vertex colours written")

# ----------------------------------------------------------------------------
# Split into chunks for frustum culling (by face centre, 36 m columns)
CH = 36.0
fc = np.zeros(len(me.polygons) * 3, np.float32); me.polygons.foreach_get("center", fc); fc = fc.reshape(-1, 3)
key = ((fc[:, 0] - bmin[0]) // CH).astype(int) * 100 + ((fc[:, 1] - bmin[1]) // CH).astype(int) * 10 + ((fc[:, 2] - bmin[2]) // 48).astype(int)
ukeys = np.unique(key)
cave_col = bpy.data.collections.new("CaveChunks")
sc.collection.children.link(cave_col)
for i, k in enumerate(ukeys):
    ob = cave.copy(); ob.data = me.copy(); ob.name = ob.data.name = f"cave_{i:02d}"
    cave_col.objects.link(ob)
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table()
    kill = [bm.faces[j] for j in np.nonzero(key != k)[0]]
    bmesh.ops.delete(bm, geom=kill, context='FACES')
    bm.to_mesh(ob.data); bm.free()
bpy.data.objects.remove(cave)
log("chunks", len(ukeys))

# ----------------------------------------------------------------------------
mk = bpy.data.collections.new("Markers")
sc.collection.children.link(mk)
def empty(name, loc, kind='PLAIN_AXES', size=1.0):
    e = bpy.data.objects.new(name, None)
    e.empty_display_type = kind; e.empty_display_size = size
    e.location = loc
    mk.objects.link(e)
    return e
for k, v in L.MARKERS.items():
    empty("m_" + k, v, 'SPHERE', 0.8)
for i, v in enumerate(L.STARSEEDS):
    empty(f"seed_{i}", v, 'SPHERE', 0.4)
cu = bpy.data.curves.new("Guide", 'CURVE'); cu.dimensions = '3D'
sp = cu.splines.new('POLY'); sp.points.add(len(L.GUIDE) - 1)
for p, v in zip(sp.points, L.GUIDE):
    p.co = (*v, 1)
mk.objects.link(bpy.data.objects.new("Guide", cu))

save_blend("hollow_cave.blend")

bpy.ops.object.select_all(action='DESELECT')
for ob in cave_col.objects:
    ob.select_set(True)
export_glb(os.path.join(ASSET_DIR, "cave.glb"), selected=True, animations=False,
           extra=dict(export_materials='NONE', export_vertex_color='ACTIVE', export_attributes=True))

layout = {
    "sdf": sdf_header,
    "light": {"origin": gmin.tolist(), "cell": VC, "size": list(vs)},
    "markers": {k: to_game(v) for k, v in L.MARKERS.items()},
    "starseeds": [to_game(v) for v in L.STARSEEDS],
    "discoveries": [{"name": n_, "pos": to_game(p), "radius": r, "text": t} for n_, p, r, t in L.DISCOVERIES],
    "guide": [to_game(v) for v in L.GUIDE],
}
with open(os.path.join(ASSET_DIR, "layout.json"), "w") as f:
    json.dump(layout, f, indent=1)
log("layout written; done")
