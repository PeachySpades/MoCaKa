"""The arena kit: sculpted blocks and scenery for Battle, Explore, Cave Run and Co-op Run.

These modes draw with the plain (non-module) three.js build and thousands of instances, so
the kit is small and exported as one compact file instead of a glb.

Outputs: art/blender/arena_kit.blend, assets/arena/kit.json (index) + kit.bin
         (per vertex: 3 x int16 position / 8192 * 4, 4 x int8 normal, 4 x uint8 colour, sRGB-ish)
Run after build_props.py (it borrows trees, toadstools, pillars and ivy from the prop library):
    python art/tools/build_arena.py
"""
import os, sys, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from sculpt import *  # noqa  (bpy first, then bmesh)
import bmesh
from mathutils import noise

OUT = os.path.join(os.path.dirname(ASSET_DIR), "arena"); os.makedirs(OUT, exist_ok=True)
sc = reset_scene(); lib = bpy.data.collections.new("ArenaKit"); sc.collection.children.link(lib)
STONE = vc_material("arena_stone", .9)

def cells(p, period, seed):
    """offset and tilt of the loose block a point belongs to: big planes instead of noise"""
    q = Vector((p.x / period + seed * 7.3, p.y / period + seed * 3.1, p.z / (period * .62) + seed))
    d, pts = noise.voronoi(q, distance_metric='DISTANCE', exponent=2.5)
    c = pts[0]; h = noise.cell_vector(c * 9.7)
    tilt = (q - c).dot(h * 2 - Vector((1, 1, 1)))
    return tilt, h.x, d[1] - d[0]

def finish(ob, paint, target):
    me = ob.data
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("d", 'DECIMATE'); m.ratio = min(1, target / max(1, sum(len(p.vertices) - 2 for p in me.polygons))); m.use_collapse_triangulate = True
    ob.select_set(True); bpy.ops.object.modifier_apply(modifier="d"); ob.select_set(False)
    me = ob.data
    for p in me.polygons: p.use_smooth = True
    try: me.set_sharp_from_angle(angle=math.radians(38))
    except Exception: pass
    col = me.color_attributes.new("Col", 'FLOAT_COLOR', 'CORNER')
    for p in me.polygons:
        for li in p.loop_indices:
            v = me.vertices[me.loops[li].vertex_index]; col.data[li].color = (*paint(v.co, p.normal), 0)
    me.materials.append(STONE)

OCHRE, UMBER, ROSE, BLUE, INK = (.88, .80, .66), (.52, .43, .38), (.62, .46, .40), (.36, .36, .48), (.13, .12, .17)
def rock_paint(seed, top=1.0):
    def f(co, n):
        t, h, e = cells(co, .55, seed); strata = noise.noise(Vector((co.x * 1.3, co.y * 1.3, co.z * 7 + seed)))
        side = mix(UMBER, ROSE, clamp(.5 + 1.2 * (h - .4))); side = mix(side, BLUE, clamp(.55 - 1.6 * co.z / top) + clamp(-n.z))
        c = mix(side, OCHRE, smoothstep(.45, .75, n.z + .12 * strata))
        k = (.80 + .38 * h + .12 * strata) * (.50 + .50 * smoothstep(0, .55, co.z / top)) * (.55 + .45 * smoothstep(.02, .10, e))
        return tuple(clamp(x * k) for x in c)
    return f

def block(name, seed, H=1.0, half=.5, puff=.05, rough=1.0, target=230, flat=True):
    """one tile of rock: fills the tile, leans over its edges so neighbours read as one wall"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=13, use_grid_fill=True)
    for v in bm.verts:
        p = v.co.copy(); z = p.z + .5
        r = Vector((p.x, p.y, 0)); m = max(abs(p.x), abs(p.y)); L = r.length
        w = Vector((r.x * half * 2, r.y * half * 2, z * H))
        tilt, h, e = cells(w, .55, seed); layer = (z * H + .10 * noise.noise(w * 1.7 + Vector((seed, 0, 0)))) / .27; fr = layer - math.floor(layer)
        shelf = smoothstep(.05, .5, fr) * (.6 + .4 * math.sin(math.floor(layer) * 12.9 + seed))
        edge = smoothstep(.36, .5, m)
        out = edge * (puff + rough * (.055 * shelf + .10 * tilt + .06 * (h - .5)) - .06 * smoothstep(.86, 1, z))
        round_ = 1 - .10 * smoothstep(.55, .71, L)                                   # soften the box corners
        q = r.normalized() * (out if L > 1e-5 else 0)
        zt = z * H
        if z > .92: zt = H * (1 - .05 * smoothstep(.40, .5, m)) + (.035 if flat else .16) * (h - .5) * rough + (.03 if flat else .12) * tilt
        v.co = Vector((w.x * round_ + q.x, w.y * round_ + q.y, zt))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < .02 * H and f.normal.z < -.5], context='FACES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); lib.objects.link(ob)
    finish(ob, rock_paint(seed, H), target); return ob

block("block_a", 3); block("block_b", 8); block("block_c", 15)
block("cliff_a", 21, H=1.45, puff=.10, rough=1.5, target=300, flat=False); block("cliff_b", 27, H=1.75, puff=.12, rough=1.7, target=300, flat=False)
block("boulder", 33, H=.75, half=.46, puff=.0, rough=1.9, target=160, flat=False)

def spire(name, seed, H, r, target=170):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=20, radius1=r, radius2=r * .06, depth=H, cap_ends=True); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > .1], cuts=14)
    for v in bm.verts:
        z = (v.co.z + H / 2) / H; p = Vector((v.co.x, v.co.y, z * H)); t, h, e = cells(p * 1.3, .5, seed); rr = Vector((p.x, p.y, 0))
        k = 1 + .55 * t + .35 * (h - .5) + .5 * math.exp(-z * 6); v.co = Vector((rr.x * k + .16 * z * z * H * math.sin(seed), rr.y * k + .10 * z * z * H * math.cos(seed), z * H))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); lib.objects.link(ob); finish(ob, rock_paint(seed, H), target)
spire("spire_a", 5, 1.9, .42); spire("spire_b", 11, 1.2, .34); spire("icicle", 19, 1.0, .16, 90)

# ice: a heap of clear blades with a level top you can stand on
def ice_paint(co, n):
    k = .55 + .45 * smoothstep(0, .9, co.z); f = .5 + .5 * n.dot(Vector((-.45, -.35, .82))); c = mix((.20, .33, .48), (.86, .95, .98), clamp(f * f * 1.1)); return tuple(clamp(x * k) for x in c)
def ice(name, seed):
    rr = random.Random(seed); bm = bmesh.new()
    for i in range(9):
        a = i * 2.39996; d = .0 if i == 0 else rr.uniform(.22, .36); H = 1.0 if i == 0 else rr.uniform(.72, .98); w = .34 if i == 0 else rr.uniform(.15, .24); g = bmesh.ops.create_cone(bm, segments=6, radius1=w, radius2=w * .86, depth=H, cap_ends=True)['verts']
        lean = Matrix.Rotation(rr.uniform(-.13, .13), 3, 'X') @ Matrix.Rotation(rr.uniform(-.13, .13), 3, 'Y') @ Matrix.Rotation(rr.uniform(0, 6), 3, 'Z')
        chip = Vector((rr.uniform(-.5, .5), rr.uniform(-.5, .5), 0))
        for v in g:
            q = v.co.copy(); q.z += H / 2
            if q.z > H * .9: q.z += -abs(chip.dot(q.normalized())) * .28 if i else -.05 * abs(chip.dot(q))
            q = lean @ q; v.co = q + Vector((math.cos(a) * d, math.sin(a) * d, 0))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); lib.objects.link(ob); finish(ob, ice_paint, 9999)
ice("ice_a", 4); ice("ice_b", 9)

# plants and ruins: lighter copies of The Hollow's own props, so every mode shares one world
PROPS = os.path.join(BLEND_DIR, "hollow_props.blend")
WANT = {"bush_green": ("bush", 1.0, 150), "bush_gold": ("bush_gold", 1.0, 150), "tree_green": ("tree", 1.0, 1500), "toadstool_red": ("toadstool", .55, 420), "toadstool_small": ("toadstools", 1.0, 420),
        "fern": ("fern", 1.0, 260), "grass": ("grass", 1.0, 160), "carved_pillar": ("pillar", .5, 420), "pillar_broken": ("pillar_broken", .6, 320), "crystal_a": ("crystals", .5, 200), "leaf_curtain": ("vines", .5, 420), "lantern": ("lantern", .8, 420)}
with bpy.data.libraries.load(PROPS, link=False) as (src, dst): dst.objects = [n for n in src.objects if n in WANT]
for o in dst.objects:
    nm, s, target = WANT[o.name.split('.')[0]]
    ob = bpy.data.objects.new(nm, o.data.copy()); lib.objects.link(ob); me = ob.data
    for v in me.vertices: v.co *= s
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    if n > target:
        bpy.context.view_layer.objects.active = ob; ob.select_set(True)
        if nm in ("bush", "bush_gold", "tree", "vines", "grass", "fern"):         # leaves: drop whole leaves and enlarge the rest, never melt them
            bm = bmesh.new(); bm.from_mesh(me); seen, isl = set(), []
            for f in bm.faces:
                if f in seen: continue
                st, g = [f], []; seen.add(f)
                while st:
                    c = st.pop(); g.append(c)
                    for e in c.edges:
                        for x in e.link_faces:
                            if x not in seen: seen.add(x); st.append(x)
                isl.append(g)
            small = [g for g in isl if len(g) <= 6]; keep = target / n; r = random.Random(2); r.shuffle(small); cut = small[int(len(small) * keep):]
            for g in small[:int(len(small) * keep)]:
                vs = {v for f in g for v in f.verts}; c = sum((v.co for v in vs), Vector()) / len(vs)
                for v in vs: v.co = c + (v.co - c) * min(1.9, keep ** -.45)
            bmesh.ops.delete(bm, geom=[f for g in cut for f in g], context='FACES'); bm.to_mesh(me); bm.free()
        else:
            m = ob.modifiers.new("d", 'DECIMATE'); m.ratio = target / n; bpy.ops.object.modifier_apply(modifier="d")
        ob.select_set(False)

# ---- export -----------------------------------------------------------------
index, blob, tot = {}, bytearray(), 0
enc = lambda c: round(255 * clamp(c) ** (1 / 2.2))                     # the flat modes light in display space
# pieces sculpted by hand in Blender replace the stand-ins above
HAND = os.path.join(OUT, "arena_rocks.glb")
if os.path.exists(HAND):
    had = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=HAND); bpy.ops.object.select_all(action='SELECT')
    for ob in [o for o in bpy.data.objects if o not in had and o.type == 'MESH']:
        nm = ob.name.split(".")[0]; old = next((o for o in lib.objects if o.name.split(".")[0] == nm), None)
        ob.data.transform(ob.matrix_world); ob.matrix_world = Matrix(); ob["hand"] = 1
        if old: bpy.data.objects.remove(old)
        lib.objects.link(ob); ob.name = nm; print("hand made", nm)
for ob in sorted(lib.objects, key=lambda o: o.name):
    me = ob.data; me.calc_loop_triangles(); ca = me.color_attributes.get("Col") or me.color_attributes[0]; corner = ca.domain == 'CORNER'
    own = not ob.get('hand') and ob.name.startswith(("block", "cliff", "boulder", "spire", "icicle", "ice"))
    nrm = me.corner_normals; start = len(blob); n = 0
    for t in me.loop_triangles:
        for li, vi in zip(t.loops, t.vertices):
            p, q = me.vertices[vi].co, nrm[li].vector; c = ca.data[li if corner else vi].color
            blob += np.array([round(x * 8192 / 4) for x in (p.x, p.z, -p.y)], '<i2').tobytes() + bytes(2)
            blob += np.array([round(x * 127) for x in (q.x, q.z, -q.y)] + [0], 'i1').tobytes()
            blob += bytes([round(255 * clamp(x)) if own else enc(x) for x in c[:3]] + [255]); n += 1
    nm = ob.name.split(".")[0]; index[nm] = [start, n]; tot += n // 3; print("kit", nm, n // 3)
open(os.path.join(OUT, "kit.bin"), "wb").write(blob); json.dump({"stride": 16, "scale": 4 / 8192, "meshes": index}, open(os.path.join(OUT, "kit.json"), "w"))
print("arena kit", len(index), "meshes", tot, "tris", len(blob), "bytes")
for i, ob in enumerate(sorted(lib.objects, key=lambda o: o.name)): ob.location = ((i % 6) * 3.2, -(i // 6) * 3.4, 0)
save_blend("arena_kit.blend")
