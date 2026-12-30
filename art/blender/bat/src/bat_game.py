# Moka game mesh: contract scale and origin, budget, normal bake, contract materials and object names.
# Works only in the scene "Moka_Build" (collections Moka_Game, Moka_High).
import bpy, bmesh, os, sys, math, time
import numpy as np
from mathutils import Vector
import bat_look as L

K = 0.80                    # study units -> metres (ear tip to toe 0.85, wingspan ~1.6)
OZ = 0.33                   # study height of the game origin (body centre in flight)
REPO = r"C:\Users\User\Indie game Blender\echo-caves-hollow"

def T(v): v = np.asarray(v, float); return (v - np.array([0, 0, OZ])) * K

def coll(sc, name, hide=False):
    c = bpy.data.collections.get(name)
    if c is None: c = bpy.data.collections.new(name); sc.collection.children.link(c)
    c.hide_render = hide
    return c

def wipe(c):
    for o in list(c.objects):
        me = o.data; bpy.data.objects.remove(o)
        if me is not None and getattr(me, "users", 1) == 0: bpy.data.meshes.remove(me)

def mesh_obj(c, name, v, f, col, weights=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], [list(map(int, q)) for q in f]); me.validate(clean_customdata=False)
    a = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    cc = np.zeros((len(v), 4), np.float32); cc[:, :3] = np.asarray(col)[:, :3]; a.data.foreach_set("color", cc.ravel())
    me.color_attributes.active_color = a
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth))
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    if weights:
        groups = {}
        for i, w in enumerate(weights):
            for b, x in w.items():
                if x > 1e-4: groups.setdefault(b, []).append((i, x))
        for b, lst in groups.items():
            vg = ob.vertex_groups.new(name=b)
            for i, x in lst: vg.add([i], float(x), 'REPLACE')
    return ob

# ---------------------------------------------------------------- materials (contract names)
def material(name, rough=.8, emit=None, emit_strength=0.0, double=False, spec=.5, normal_img=None):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    nt.links.new(vc.outputs[0], p.inputs["Base Color"]); nt.links.new(p.outputs[0], out.inputs[0])
    p.inputs["Roughness"].default_value = rough; p.inputs["Specular IOR Level"].default_value = spec
    if emit is not None:
        p.inputs["Emission Color"].default_value = (*emit, 1); p.inputs["Emission Strength"].default_value = emit_strength
    if normal_img is not None:
        tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = normal_img; tx.image.colorspace_settings.name = 'Non-Color'
        nm = nt.nodes.new("ShaderNodeNormalMap"); nm.uv_map = "UVMap"
        nt.links.new(tx.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], p.inputs["Normal"])
        nt.nodes.active = tx
    m.use_backface_culling = not double
    return m

# ---------------------------------------------------------------- build
def parts(M, hi=1, ear_res=(18, 18)):
    P = {k: M.Part(k) for k in ("ears", "memb", "bones", "feet", "eyes", "gloss", "lids", "nose", "teeth", "mouth", "marks")}
    for s in (1, -1):
        M.ear(P['ears'], s, ear_res[0], ear_res[1], P['marks']); M.wing(P['memb'], P['bones'], s, hi, marks=P['marks'])
    M.feet(P['feet'], hi); M.face(P['eyes'], P['gloss'], P['lids'], P['nose'], P['teeth'], P['mouth'], hi)
    return P

def body_mesh(M, st):
    C = M.sculpt(st); S = M.clay_mesh(C)
    me = bpy.data.meshes.new("tmpn"); me.from_pydata(S['v'].tolist(), [], S['f'].tolist())
    n = np.zeros(len(S['v']) * 3); me.vertices.foreach_get("normal", n); n = n.reshape(-1, 3); bpy.data.meshes.remove(me)
    if (n * (S['v'] - np.array([0, 0, .35]))).sum(1).mean() < 0: S['f'] = S['f'][:, ::-1]; n = -n
    c, Mk = M.coat(S, n)
    return S, c

def decimate(ob, target_tris):
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    md = ob.modifiers.new("dec", 'DECIMATE'); md.decimate_type = 'COLLAPSE'; md.ratio = min(1.0, target_tris / max(1, tris))
    md.use_collapse_triangulate = True
    if ob.vertex_groups.get("keep"): md.vertex_group = "keep"; md.invert_vertex_group = True; md.vertex_group_factor = 0.85
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev); ob.modifiers.remove(md)
    old = ob.data; ob.data = me; bpy.data.meshes.remove(old)
    return sum(len(p.vertices) - 2 for p in me.polygons)

def tri_count(ob): return sum(len(p.vertices) - 2 for p in ob.data.polygons)

def build(body_tris=6000, st_hi=.0036, bake=True, log=print):
    sc, _ = L.scene(); win = bpy.context.window; prev = win.scene
    try:
        win.scene = sc
        return _build(body_tris, st_hi, bake)
    finally:
        win.scene = prev

def _build(body_tris, st_hi, bake):
    M = L.load_model(); sc, _ = L.scene(); t0 = time.time(); info = {}
    G = coll(sc, "Moka_Game"); H = coll(sc, "Moka_High", hide=True); wipe(G); wipe(H)
    for c in (bpy.data.collections.get("Moka_Parts"),):
        if c: c.hide_render = True; c.hide_viewport = True
    # body: high sculpt for the bake, decimated copy for the game
    S, col = body_mesh(M, st_hi)
    hi = mesh_obj(H, "Moka_FurHigh", T(S['v']), S['f'], col); info["hi_tris"] = len(S['f'])
    lo = mesh_obj(G, "Moka_BodyLow", T(S['v']), S['f'], col)
    face_guard(lo)
    info["body_tris"] = decimate(lo, body_tris); info["t_dec"] = round(time.time() - t0, 1)
    # parts at game resolution
    P = parts(M, 1)
    objs = {}
    for k, p in P.items():
        if not p.f: continue
        objs[k] = mesh_obj(G, "part_" + k, T(p.v), p.f, p.c, p.w)
        if k != "memb": outward(objs[k])
    info["parts"] = {k: tri_count(o) for k, o in objs.items()}
    # normal bake: high body -> low body
    img = None
    if bake:
        img = bake_normal(sc, hi, lo); info["t_bake"] = round(time.time() - t0, 1)
    # materials
    mats = dict(
        fur=material("fur", .82, normal_img=img, spec=.35),
        membrane=material("membrane", .62, double=True, spec=.4),
        eye=material("eye", .12, spec=.7), gloss=material("gloss", .1, emit=(1, 1, 1), emit_strength=1.0),
        mark=material("mark", .5, emit=(.27, .77, .64), emit_strength=1.2), mouth=material("mouth", .5),
        teeth=material("teeth", .3, spec=.6), nose=material("nose", .35, spec=.6))
    # group into the game objects
    groups = dict(Moka_Fur=(["Moka_BodyLow", "part_ears", "part_bones", "part_feet", "part_lids"], "fur"),
                  Moka_Wings=(["part_memb"], "membrane"), Moka_Eyes=(["part_eyes"], "eye"), Moka_Gloss=(["part_gloss"], "gloss"),
                  Moka_Mark=(["part_marks"], "mark"), Moka_Mouth=(["part_mouth"], "mouth"), Moka_Teeth=(["part_teeth"], "teeth"),
                  Moka_Nose=(["part_nose"], "nose"))
    final = {}
    for name, (members, mat) in groups.items():
        obs = [bpy.data.objects[m] for m in members if m in bpy.data.objects]
        if not obs: continue
        for o in obs:
            if mat == "fur" and o.name != "Moka_BodyLow": unwrap_corner(o, bpy.context.scene)
            if o.data.uv_layers.get("UVMap") is None:
                uv = o.data.uv_layers.new(name="UVMap")
                uv.data.foreach_set("uv", np.full(len(o.data.loops) * 2, 0.999, np.float32))
            o.data.materials.clear(); o.data.materials.append(mats[mat])
        nb = len(obs[0].data.vertices) if obs[0].name == "Moka_BodyLow" else 0
        ob = join(obs, name); final[name] = tri_count(ob)
        if nb: ob["body_verts"] = nb
    info["objects"] = final; info["total_tris"] = sum(final.values()); info["t_total"] = round(time.time() - t0, 1)
    return info

def join(obs, name):
    base = obs[0]
    if len(obs) > 1:
        with bpy.context.temp_override(active_object=base, selected_editable_objects=obs, selected_objects=obs, object=base):
            bpy.ops.object.join()
    base.name = name; base.data.name = name
    return base

def bake_normal(sc, hi, lo, size=1024):
    win = bpy.context.window; prev = win.scene
    img = bpy.data.images.get("moka_fur_normal")
    if img: bpy.data.images.remove(img)
    img = bpy.data.images.new("moka_fur_normal", size, size, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    px = np.empty((size, size, 4), np.float32); px[:] = (0.5, 0.5, 1.0, 1.0); img.pixels.foreach_set(px.ravel())
    # UVs for the low body
    try:
        win.scene = sc
        vl = bpy.context.view_layer
        for o in sc.objects: o.select_set(False)
        lo.select_set(True); vl.objects.active = lo
        bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.006, area_weight=0.0, scale_to_bounds=True)
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = lo.data.uv_layers.active.data; a = np.zeros(len(uv) * 2, np.float32); uv.foreach_get("uv", a); uv.foreach_set("uv", a * 0.88)
        # bake material on the low body
        m = material("bake_tmp", .8); tx = m.node_tree.nodes.new("ShaderNodeTexImage"); tx.image = img; m.node_tree.nodes.active = tx
        lo.data.materials.clear(); lo.data.materials.append(m)
        H = bpy.data.collections["Moka_High"]; H.hide_render = False; H.hide_viewport = False; hi.hide_set(False); hi.hide_render = False
        sc.render.engine = 'CYCLES'; sc.cycles.samples = 1; sc.cycles.device = 'CPU'
        sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = 0.012; sc.render.bake.max_ray_distance = 0.03
        sc.render.bake.margin = 6; sc.render.bake.normal_space = 'TANGENT'
        hi.select_set(True); lo.select_set(True); vl.objects.active = lo
        bpy.ops.object.bake(type='NORMAL', use_selected_to_active=True, cage_extrusion=0.012, max_ray_distance=0.03, margin=6)
        H.hide_render = True; H.hide_viewport = True
        lo.data.materials.clear()
    finally:
        win.scene = prev
    img.filepath_raw = os.path.join(L.HERE, "moka_fur_normal.png"); img.file_format = 'PNG'; img.save()
    return img

def face_guard(ob):
    """vertex group 'keep' over the face (eyes, muzzle, mouth line): decimation spares it"""
    v = np.zeros(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    # study face centre (0,-.15,.44) -> game space
    c = T([[0, -.15, .44]])[0]; d = np.linalg.norm((v - c) / np.array([.13, .09, .09]) / K, axis=1)
    w = np.clip(1.2 - d, 0, 1) ** .7 * (v[:, 1] < c[1] + .06 * K)
    vg = ob.vertex_groups.new(name="keep")
    for i in np.nonzero(w > 0.01)[0]: vg.add([int(i)], float(w[i]), 'REPLACE')

def unwrap_corner(ob, sc):
    """real UVs for fur parts, packed into the flat (unbaked) corner of the normal map"""
    vl = bpy.context.view_layer
    for o in sc.objects: o.select_set(False)
    ob.select_set(True); vl.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01, area_weight=0.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = ob.data.uv_layers.active.data; a = np.zeros(len(uv) * 2, np.float32); uv.foreach_get("uv", a)
    uv.foreach_set("uv", 0.905 + a * 0.085)

def outward(ob):
    """consistent outward winding (the game draws front faces only)"""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # then check each loose piece: faces must point away from its own centre
    bm.faces.ensure_lookup_table(); seen = set()
    for f0 in bm.faces:
        if f0.index in seen: continue
        isl = []; stack = [f0]; seen.add(f0.index)
        while stack:
            f = stack.pop(); isl.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); stack.append(g)
        cen = sum((f.calc_center_median() for f in isl), Vector()) / len(isl)
        score = sum(f.normal.dot(f.calc_center_median() - cen) * f.calc_area() for f in isl)
        if score < 0:
            for f in isl: f.normal_flip()
    bm.to_mesh(ob.data); bm.free(); ob.data.update()
