"""The main menu's cave: a small stage composed for one camera.

A still lake under a skylight.  Quiet dark water and rock on the left for the menu, Moka's
perch in the right foreground, an arch in the middle distance and a pale way out far behind.
The rock is a carved distance field, dressed with the hero rocks and plants from the prop
library, and lit with real lamps whose light is baked per vertex with Cycles.

Outputs: art/blender/menu_cave.blend, assets/menu/cave.json + cave.bin
Run:     python art/tools/build_menu.py          (SAMPLES=64 for the final light)
"""
import os, sys, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
from skimage import measure
from sculpt import *  # noqa
from mathutils import Euler

OUT = os.path.join(REPO, "assets", "menu"); os.makedirs(OUT, exist_ok=True)
S = float(os.environ.get("STEP", .17)); LO = np.array([-15., -11.5, -2.2]); HI = np.array([15., 33., 13.])
N = tuple(int(v) for v in np.ceil((HI - LO) / S) + 1)
X, Y, Z = np.meshgrid(*[LO[a] + np.arange(N[a]) * S for a in range(3)], indexing="ij", sparse=True)
rng = np.random.default_rng(11)

def fbm(period, amp, zs=1.0):
    n = [max(4, int(N[i] * S / (period * (zs if i == 2 else 1))) + 5) for i in range(3)]
    up = ndimage.zoom(rng.standard_normal(n).astype(np.float32), [N[i] / (n[i] - 3) for i in range(3)], order=3, mode='wrap', prefilter=False)
    return amp * up[:N[0], :N[1], :N[2]]
big, mid, fine, drape = fbm(7, 1), fbm(2.6, 1), fbm(.9, 1), fbm(1.3, 1, 6)
ridge = .45 - np.abs(fbm(2.2, 1))

def smin(a, b, k): h = np.clip(k - np.abs(a - b), 0, None) / k; return np.minimum(a, b) - h * h * k * .25
def smax(a, b, k): return -smin(-a, -b, k)
def ell(c, r): return (np.sqrt(((X - c[0]) / r[0]) ** 2 + ((Y - c[1]) / r[1]) ** 2 + ((Z - c[2]) / r[2]) ** 2) - 1) * min(r)
def rod(a, b, ra, rb):
    a, b = np.array(a, float), np.array(b, float); d = b - a
    t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1] + (Z - a[2]) * d[2]) / d.dot(d), 0, 1)
    return np.sqrt((X - a[0] - t * d[0]) ** 2 + (Y - a[1] - t * d[1]) ** 2 + (Z - a[2] - t * d[2]) ** 2) - (ra + (rb - ra) * t)

# air < 0
air = ell((0.5, 6, 2.6), (10.5, 19, 6.8)) + big * .75 + ridge * .7 + drape * .30 * np.clip((Z - 3) / 3, 0, 1)
air = smin(air, ell((-3.5, 24, 2.6), (5.0, 8, 4.2)) + big * .5 + ridge * .4, 1.5)          # the way out, far left of centre
air = smin(air, rod((-4.2, 27, 2.5), (-6, 36, 4.0), 2.4, 3.4) + mid * .3, 1.0)
air = smin(air, rod((2.6, 11.5, 6), (5.2, 13.5, 16), 2.0, 3.0) + mid * .35, 1.4)             # skylight
# lake bed and shores
bed = Z - (-1.1 + .22 * mid + 2.2 * np.clip((np.abs(X + .5) - 6.3) / 3.5, 0, 1.3) + .8 * np.clip((Y - 18) / 7, 0, 1.4))
air = smax(air, -bed, .8)
def solid(d, k=.6):
    global air
    air = smax(air, -(d + .16 * mid + .10 * ridge + .05 * fine), k)
# Moka's perch: a broken pillar standing in the lake
solid(rod((2.9, -3.0, -1.6), (2.45, -3.35, .05), 1.0, .55), .3); solid(rod((2.5, -3.35, .0), (2.12, -3.5, .72), .46, .27), .15)
solid(ell((2.05, -3.52, .86), (.74, .52, .20)), .12); solid(ell((2.75, -3.15, .22), (.85, .55, .22)), .15)      # a flat cap to stand on, a lower step
solid(rod((3.7, -2.4, -1.4), (3.55, -2.6, .25), .75, .30), .3); solid(rod((1.1, -2.6, -1.6), (1.25, -2.7, -.2), .60, .28), .3)
# framing: dark rock close to the lens on the left and overhead right
solid(rod((-6.8, -6.0, -2), (-6.2, -5.6, 1.0), 1.7, .5), .4); solid(rod((6.9, -4.6, -2), (6.1, -4.2, 5.4), 1.5, 1.1), .6)
for x, y, z0, L_, r in [(4.6, -3.2, 6.2, 2.4, .50), (5.4, -1.6, 7.2, 2.8, .65), (3.4, -1.0, 7.4, 2.0, .42), (-5.6, -2.4, 6.6, 2.1, .50), (-4.1, 1.6, 7.6, 2.6, .55), (-6.4, 4.8, 7.8, 3.6, .8),
                       (-1.4, 7.4, 8.8, 2.2, .5), (.6, 8.6, 8.8, 1.4, .35), (7.6, 5.4, 8.2, 3.6, .8), (-8.0, 10.5, 8.2, 4.4, 1.0), (8.2, 13, 8, 4, .9), (-3.0, 15, 8.4, 2.4, .6), (-5.6, 18, 8, 3.0, .7)]:
    solid(rod((x, y, z0), (x + .15, y, z0 - L_), r, .04), .7)
# columns and the arch that frames the light
for x, y, r in [(-7.6, 13.5, .8), (7.4, 17.5, .9), (-8.6, 6.6, .9)]:
    solid(rod((x, y, -2), (x, y, 3), r * 1.5, r * .6), .8); solid(rod((x, y, 3), (x + .3, y, 9), r * .6, r * 1.7), .8)
P = [(-7.0, 19, -2), (-6.2, 19, 2.2), (-3.6, 19.2, 4.6), (0.2, 19.6, 5.2), (3.0, 20, 3.4), (4.0, 20, -2)]
for a, b in zip(P[:-1], P[1:]): solid(rod(a, b, .95, .95), .5)
# the island where the light lands, with steps leading up
solid(ell((3.4, 11.6, -.9), (3.0, 2.3, 1.35)), .4); solid(rod((3.2, 11.8, -1), (3.0, 11.9, .85), 1.0, .45), .4)
for x, y, r in [(-3.4, 5.2, .7), (-2.0, 7.4, .5), (-4.6, 9.6, .9), (6.0, 7.2, .9), (.4, 14.6, .7), (-1.0, 11.5, .4), (4.9, 3.8, .55), (-5.4, 1.2, .8)]:
    solid(ell((x, y, -.55), (r * 1.5, r, .62)), .3)

# chisel: every loose block leans its own way, strata step in and out
near = np.nonzero(np.abs(air) < 1.6); Q = np.stack([LO[a] + near[a] * S for a in range(3)], 1)
c = rng.uniform(LO, HI, (int(np.prod(HI - LO) / 2.4), 3)); sq = np.array([1, 1, 1.6]); dd, ii = cKDTree(c * sq).query(Q * sq, k=2, workers=-1)
tilt = rng.normal(0, 1, (len(c), 3)); tilt /= np.linalg.norm(tilt, axis=1)[:, None]; off = rng.uniform(-.18, .18, len(c))
air[near] += .24 * ((Q - c[ii[:, 0]]) * tilt[ii[:, 0]]).sum(1) + off[ii[:, 0]] + .10 * np.exp(-((dd[:, 1] - dd[:, 0]) * 7) ** 2)
lay = (Q[:, 2] + .35 * big[near]) / .62; fr = lay - np.floor(lay); air[near] += .13 * (np.clip(fr / .7, 0, 1) - np.clip((fr - .8) / .2, 0, 1)) - .05

v, f, _, _ = measure.marching_cubes(np.pad(air, 1, mode='edge'), 0, spacing=(S,) * 3, allow_degenerate=False); v = v - S + LO
keep = (v[f].mean(1)[:, 1] > -10.6); f = f[keep]

sc = reset_scene(); col = bpy.data.collections.new("MenuCave"); sc.collection.children.link(col)
me = bpy.data.meshes.new("rock"); me.from_pydata(v, [], f.tolist()); me.update(); me.validate(); rock = bpy.data.objects.new("rock", me); col.objects.link(rock)
bpy.context.view_layer.objects.active = rock; rock.select_set(True)
pl = me.polygons[len(me.polygons) // 2]
votes = 0
for k in range(0, len(me.polygons), 997):
    p = np.array(me.polygons[k].center) + np.array(me.polygons[k].normal) * .3; i = tuple(np.clip(np.round((p - LO) / S).astype(int), 0, np.array(N) - 1)); votes += 1 if air[i] < 0 else -1
if votes < 0: me.flip_normals()
m = rock.modifiers.new("d", 'DECIMATE'); m.ratio = min(1, 62000 / len(me.polygons)); bpy.ops.object.modifier_apply(modifier="d"); me = rock.data
def attr(o, name, ch): a = np.zeros(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get(ch, a); return a.reshape(-1, 3)
V, Nn = attr(rock, 0, "co"), attr(rock, 0, "normal")
samp = lambda A: ndimage.map_coordinates(A, ((V - LO) / S).T, order=1, mode='nearest')
dd, ii = cKDTree(c * sq).query(V * sq); r3 = np.random.default_rng(4); h = r3.uniform(0, 1, len(c))[ii][:, None]
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
B, M = samp(big)[:, None], samp(mid)[:, None]; nz = Nn[:, 2:3]
under, umber, slate, sand = np.array([.17, .18, .29]), np.array([.36, .28, .27]), np.array([.31, .34, .42]), np.array([.56, .50, .42])
C = umber + (slate - umber) * ss(-.3, .5, B); C = C + (under - C) * ss(.1, -.5, nz); C = C + (sand - C) * ss(.45, .8, nz + .15 * M)
C *= .72 + .5 * h; moss = np.array([.20, .30, .20]); C += (moss - C) * ss(.55, .85, nz + .3 * M) * ss(.0, .6, B + .3) * .75
C *= 1 - .45 * ss(.35, .02, V[:, 2:3])                                          # wet foot
ca = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT'); ca.data.foreach_set("color", np.concatenate([np.clip(C, 0, 1), np.zeros((len(V), 1))], 1).astype(np.float32).ravel())

# ---- dressing from the prop library ----
LIB = os.path.join(BLEND_DIR, "hollow_props.blend")
names = ["glowcap_a", "toadstool", "fern", "grass", "crystal_a", "crystal_c", "glowvine", "ivy", "reeds", "bush_blue", "hero_shore", "hero_ledges", "bush_green", "toadstool_a", "glowcap", "glowcap_b", "lily", "roots", "root_a"]
with bpy.data.libraries.load(LIB, link=False) as (src, dst):
    dst.meshes = [n for n in src.meshes if n in names or n.startswith(("glowcap", "toad", "root", "lily", "ivy", "mush")) and "." not in n and not n.startswith("i_")]
lib = {o.name: o for o in dst.meshes if o}; print("LIB", sorted(lib))
def ground(x, y, top=9.0):
    best = None; deps = bpy.context.evaluated_depsgraph_get()
    ok, p, n, *_ = sc.ray_cast(deps, Vector((x, y, top)), Vector((0, 0, -1))); return (p, n) if ok else (Vector((x, y, 0)), Vector((0, 0, 1)))
objs = []
def put(kind, x, y, s=1.0, rz=None, top=2.4, z=None, sink=.04):
    ks = [k for k in lib if k.startswith(kind)]
    if not ks: print("no", kind); return
    p = Vector((x, y, z)) if z is not None else ground(x, y, top)[0]
    if z is None and p.z < .02: return
    o = bpy.data.objects.new("d_" + kind, lib[ks[int(rng.integers(len(ks)))]].copy()); col.objects.link(o); o.location = p - Vector((0, 0, sink)); o.scale = (s,) * 3; o.rotation_euler = (0, 0, rng.uniform(0, 6.28) if rz is None else rz); objs.append(o)
bpy.context.view_layer.update()
for x, y, s in [(3.62, -2.62, .34), (3.35, -2.35, .22), (3.0, -2.85, .16)]: put("toadstool", x, y, s * 1.5, top=1.6)
for x, y, s in [(-5.9, -4.8, .5), (-6.3, -4.2, .7), (6.4, -1.6, .7), (6.9, 1.0, .9), (4.9, 3.8, .5), (-5.6, 1.2, .6), (-7.0, 2.6, .8), (6.1, 7.2, .7)]: put("toadstool", x, y, s, top=3)
for x, y, s in [(2.9, -3.0, .42), (3.4, -2.2, .5), (1.3, -2.7, .4), (-6.5, -4.4, .9), (-6.0, -5.2, .7), (5.0, 3.6, .7), (-5.3, 1.4, .8), (2.6, 11.4, .9), (4.2, 11.0, 1.1), (3.6, 12.6, 1.0), (6.6, .2, 1.0), (-4.6, 9.6, .9), (-3.4, 5.2, .7)]: put("fern", x, y, s, top=3)
for x, y, s in [(3.0, 11.7, 1.0), (4.4, 12.0, 1.1), (2.2, 11.0, .8), (-6.6, 3.6, .9), (7.0, 5.0, 1.0), (-7.2, 8.6, 1.0), (6.7, 9.8, 1.0)]: put("bush_g" if rng.random() < .5 else "bush_b", x, y, s * .8, top=3)
for x, y, s in [(-7.1, 5.4, .7), (6.9, 3.2, .7), (6.6, 12.4, .8), (-3.8, 4.9, .35), (-6.8, 11.4, .9)]: put("crystal_a", x, y, s * .8, top=3, sink=.2)
for x, y, z, s in [(-4.4, .6, 6.2, .9), (4.4, -1.8, 5.6, .8), (6.0, 3.4, 6.6, 1.1), (-6.8, 7.4, 6.6, 1.2), (1.6, 9.6, 7.4, 1.0), (-2.4, 15.0, 7.0, 1.2)]:
    ok, p, *_ = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector((x, y, 3.5)), Vector((0, 0, 1)))
    if ok: put("glowvine", x, y, s * .7, z=p.z + .1, sink=0)
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
rock.select_set(True); bpy.context.view_layer.objects.active = rock; bpy.ops.object.join(); me = rock.data
while len(me.materials) > 1: me.materials.pop()
if not me.materials: me.materials.append(None)
MAT = vc_material("menu_rock", 1.0, 3.0); me.materials[0] = MAT; me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool)); me.update()
bpy.context.view_layer.objects.active = rock; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.quads_convert_to_tris(); bpy.ops.object.mode_set(mode='OBJECT'); me = rock.data

# ---- light ----
def lamp(kind, loc, aim, rgb, w, size, blend=.5):
    o = add_light(kind, loc, w, rgb, size if kind != 'SPOT' else .6, target=aim)
    if kind == 'SPOT': o.data.spot_size = size; o.data.spot_blend = blend
    return o
lamp('SPOT', (6.0, 14.2, 19), (3.0, 11.3, 0), (.72, .88, 1.0), 60000, .50)          # moon through the skylight
lamp('AREA', (4.6, 13.0, 11.5), (3, 11, 0), (.55, .75, 1.0), 2600, 3)
lamp('AREA', (-5.6, 33, 4.2), (-3, 20, 1), (1.0, .80, .62), 1500, 5)                 # first light at the way out
lamp('AREA', (2.0, 17, 7.5), (0, 19.5, 2), (.6, .8, 1.0), 900, 3)                     # catches the back of the arch
lamp('AREA', (0, 3, 6.6), (0, 3, 0), (.26, .40, .85), 900, 8)                        # blue air
lamp('SPOT', (-1.4, -9.6, 4.6), (2.4, -3.3, .6), (.62, .72, 1.0), 900, .5, 1)         # key on the perch
lamp('AREA', (4.8, -1.0, 3.6), (2.4, -3.3, .8), (.50, .85, 1.0), 160, 1.2)            # rim on the perch
for p in [(3.62, -2.75, .75)]: lamp('POINT', p, None, (1.0, .62, .30), 40, .15)     # glowcaps beside Moka
lamp('POINT', (-6.0, -4.4, 1.5), None, (.35, .9, .8), 26, .3); lamp('POINT', (6.4, .4, 1.8), None, (1.0, .6, .32), 160, .3); lamp('POINT', (-6.8, 5.2, 1.6), None, (.55, .4, 1.0), 70, .3)
world_color(sc, (.10, .16, .34), .8)
bm_water = bpy.data.meshes.new("lake"); bm_water.from_pydata([(-15, -11, 0), (15, -11, 0), (15, 33, 0), (-15, 33, 0)], [], [(0, 1, 2, 3)]); lake = bpy.data.objects.new("lake", bm_water); col.objects.link(lake)
lake.data.materials.append(mat_principled("lake", (.02, .05, .08), .08)); lake.hide_render = True
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(os.environ.get("SAMPLES", 24)); sc.cycles.max_bounces = 3; sc.cycles.diffuse_bounces = 3
nv = len(me.vertices)
bpy.ops.object.select_all(action='DESELECT'); rock.select_set(True); bpy.context.view_layer.objects.active = rock
def bake(name, **kw):
    a = me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = a; bpy.ops.object.bake(target='VERTEX_COLORS', **kw)
    b = np.zeros(nv * 4, np.float32); a = me.color_attributes[name]; a.data.foreach_get("color", b); return np.nan_to_num(b.reshape(-1, 4)[:, :3]), a
sc.world.light_settings.distance = 2.5
ao, _ = bake("AO", type='AO'); lit, la = bake("Lit", type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'})
ed = np.zeros(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)
for A in (ao, lit):
    for _ in range(2):
        acc, cnt = A.copy(), np.ones(nv)
        for a_, b_ in ((0, 1), (1, 0)):
            for k in range(3): acc[:, k] += np.bincount(ed[:, a_], A[ed[:, b_], k], nv)
            cnt += np.bincount(ed[:, a_], minlength=nv)
        A[:] = .5 * A + .5 * acc / cnt[:, None]
print("light", np.percentile(lit.max(1), [5, 25, 50, 75, 95, 99]).round(3))

# ---- export: 24 bytes a vertex ----
V, Nn = attr(rock, 0, "co"), attr(rock, 0, "normal"); b = np.zeros(nv * 4, np.float32); me.color_attributes["Col"].data.foreach_get("color", b); C = b.reshape(-1, 4)
T = np.zeros(len(me.polygons) * 3, np.uint32); me.loops.foreach_get("vertex_index", T); T = T.reshape(-1, 3)
use, inv = np.unique(T, return_inverse=True); T = inv.reshape(-1, 3).astype(np.uint32); V, Nn, C, lit_, ao_ = V[use], Nn[use], C[use], lit[use], ao[use]
g = lambda A: np.stack([A[:, 0], A[:, 2], -A[:, 1]], 1); SC = 40 / 32767
rec = np.zeros(len(V), dtype=[('p', '<i2', 4), ('n', 'i1', 4), ('c', 'u1', 4), ('l', 'u1', 4)])
rec['p'][:, :3] = np.round(g(V) / SC); rec['n'][:, :3] = np.round(g(Nn) * 127); rec['c'] = np.clip(C * 255, 0, 255); rec['l'][:, :3] = np.clip(np.sqrt(lit_ / 6) * 255, 0, 255); rec['l'][:, 3] = np.clip(ao_[:, 0] * 255, 0, 255)
open(os.path.join(OUT, "cave.bin"), "wb").write(rec.tobytes() + T.tobytes())
pz = ground(2.1, -3.52, 3)[0]
json.dump({"verts": len(V), "tris": len(T), "scale": SC, "perch": [round(q, 3) for q in to_game(pz)], "light": 6}, open(os.path.join(OUT, "cave.json"), "w")); print("verts", len(V), "tris", len(T), "perch", pz)
cam = add_camera((0, -9.2, 1.75), (.35, 4, 2.15), 24); lake.hide_render = False; save_blend("menu_cave.blend")
set_render(sc, 1280, 592, 'CYCLES', 40); sc.cycles.max_bounces = 4; render(os.path.join(RENDER_DIR, "menu_cave.png"))
