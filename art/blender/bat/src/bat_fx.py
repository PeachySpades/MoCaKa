# Combat effect meshes for assets/fx/fx.glb. Hand-shaped, uneven strips the game draws with its own additive or
# resonance shaders. All lie flat in the Blender XY plane (glTF XZ, i.e. horizontal) at unit size; UV u runs ALONG
# the strip, v ACROSS it (0 = inner/left edge, 1 = outer/right edge). Vertex colour alpha fades the strip ends.
import bpy, math, random
from mathutils import Vector

def strip(center_fn, half_fn, n, across=3, fade=(0.08, 0.12)):
    """center_fn(t)->(pos, side_vector); half_fn(t)->(inner, outer) half widths; returns verts, faces, uvs, cols"""
    v = []; uv = []; col = []; f = []
    for i in range(n + 1):
        t = i / n; p, side = center_fn(t); a, b = half_fn(t)
        al = min(1.0, t / fade[0] if fade[0] else 1.0, (1 - t) / fade[1] if fade[1] else 1.0)
        for k in range(across):
            s = k / (across - 1); w = -a + (a + b) * s
            v.append(p + side * w); uv.append((t, s)); col.append((1, 1, 1, max(0.0, al)))
    for i in range(n):
        for k in range(across - 1):
            o = i * across + k; f.append((o, o + across, o + across + 1, o + 1))
    return v, f, uv, col

def noise1(seed, octaves=3):
    rnd = random.Random(seed); ph = [rnd.random() * 6.283 for _ in range(octaves)]
    return lambda x: sum(math.sin(x * (2 ** o) * 6.283 + ph[o]) / (2 ** o) for o in range(octaves)) / 1.75

def echo_ring():
    n = noise1(7); m = noise1(19)
    def c(t):
        a = t * 2 * math.pi; r = 1.0 + .035 * n(t * 2.0)
        return Vector((r * math.cos(a), r * math.sin(a), .01 * m(t * 3))), Vector((math.cos(a), math.sin(a), 0))
    def h(t):
        w = .055 + .04 * (.5 + .5 * n(t * 3 + .3)) + .02 * max(0, m(t * 5))     # thick-thin like a brush stroke
        return w * .45, w * .55
    v, f, uv, col = strip(c, h, 56, 3, fade=(0, 0))
    # close the loop: weld last row onto the first
    A = 3; nrows = 57
    for k in range(A): v[(nrows - 1) * A + k] = v[k].copy()
    return v, f, uv, col

def impact_burst():
    V = []; F = []; UV = []; C = []; rnd = random.Random(3)
    angs = [-62, -38, -14, 9, 31, 55, 78][:7]
    for j, d in enumerate(angs):
        a = math.radians(d + rnd.uniform(-5, 5)); L = .7 + .35 * rnd.random() * (1 - abs(d) / 90) + .1
        r0 = .12 + .05 * rnd.random(); nz = noise1(40 + j, 2)
        dirv = Vector((math.cos(a), math.sin(a), 0)); side = Vector((-math.sin(a), math.cos(a), 0))
        def c(t, dirv=dirv, side=side, r0=r0, L=L, nz=nz):
            return dirv * (r0 + L * t) + side * (.03 * nz(t * 1.3) * t), side
        def h(t, j=j, nz=nz):
            base = (.085 + .02 * (j % 2)) * (1 - t) ** .8 + .004
            torn = 1 + .35 * nz(t * 4 + .7) * (t > .25)        # ragged edges past the root
            return base * torn, base * (2 - torn)
        v, f, uv, col = strip(c, h, 6, 3, fade=(.18, .25))
        o = len(V); V += v; UV += uv; C += col; F += [tuple(x + o for x in q) for q in f]
    return V, F, UV, C

def bite_arc():
    def c(t):
        a = math.radians(-75 + 150 * t); r = 1.0 + .06 * math.sin(t * math.pi)
        return Vector((r * math.sin(a), r * math.cos(a), 0)), Vector((math.sin(a), math.cos(a), 0))
    def h(t):
        w = .2 * math.sin(math.pi * t) ** .7 + .006
        notch = .045 * max(0.0, math.sin(t * math.pi * 9)) ** 6 * (0.15 < t < .85)     # fang notches on the inner edge
        return w * .55 - notch, w * .45
    return strip(c, h, 44, 3, fade=(.12, .12))

def air_ribbon():
    n = noise1(55)
    def c(t):
        p = Vector((.06 * n(t * 1.4) * t, t * 2.0, .05 * math.sin(t * math.pi * 1.3) * t))
        tw = math.radians(35 * t + 10 * n(t * 2 + .5))                           # gentle twist along the trail
        side = Vector((math.cos(tw), 0, math.sin(tw)))
        return p, side
    def h(t):
        w = .07 * (1 - t) ** .6 + .004
        return w, w
    return strip(c, h, 34, 3, fade=(.06, .3))

FX = {"fx_echo_ring": echo_ring, "fx_impact_burst": impact_burst, "fx_bite_arc": bite_arc, "fx_air_ribbon": air_ribbon}

def material():
    mt = bpy.data.materials.get("fx") or bpy.data.materials.new("fx"); mt.use_nodes = True; nt = mt.node_tree
    b = nt.nodes.get("Principled BSDF"); vc = nt.nodes.get("Col") or nt.nodes.new("ShaderNodeVertexColor"); vc.name = "Col"; vc.layer_name = "Col"
    b.inputs["Base Color"].default_value = (.55, .95, .9, 1); b.inputs["Emission Color"].default_value = (.55, .95, .9, 1)
    b.inputs["Emission Strength"].default_value = 2.0; nt.links.new(vc.outputs["Alpha"], b.inputs["Alpha"])
    mt.surface_render_method = "BLENDED"; mt.use_backface_culling = False
    return mt

def build(sc):
    col = bpy.data.collections.get("FX_Parts")
    if col:
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new("FX_Parts"); sc.collection.children.link(col)
    mt = material(); out = {}
    for name, fn in FX.items():
        v, f, uv, cl = fn()
        me = bpy.data.meshes.get(name)
        if me: bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in v], [], f); me.validate()
        lay = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices: lay.data[li].uv = uv[me.loops[li].vertex_index]
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i, c in enumerate(cl): ca.data[i].color = c
        me.materials.append(mt)
        ob = bpy.data.objects.new(name, me); col.objects.link(ob)
        out[name] = sum(len(p.vertices) - 2 for p in me.polygons)
    return col, out
