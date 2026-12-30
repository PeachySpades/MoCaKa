# Build Moka's sculpt study parts into the scene "Moka_Build" and render look sheets.
# Never touches any other scene; never resets the session.
import bpy, os, sys, math, time
import numpy as np
from mathutils import Vector

HERE = r"C:\Users\User\AppData\Local\Temp\claude\s\406623591754\scratchpad\bat"
TOOLS = r"C:\Users\User\Indie game Blender\echo-caves-hollow\art\tools"
OUTDIR = r"C:\Users\User\Indie game Blender\echo-caves-hollow\art\renders\bat"
for p in (HERE, TOOLS):
    if p not in sys.path: sys.path.insert(0, p)
SCN = "Moka_Build"

def load_model():
    import importlib
    for m in ("shim", "moka3_model"):
        if m in sys.modules: importlib.reload(sys.modules[m])
    import moka3_model
    return moka3_model

def scene():
    sc = bpy.data.scenes.get(SCN) or bpy.data.scenes.new(SCN)
    col = bpy.data.collections.get("Moka_Parts")
    if col is None:
        col = bpy.data.collections.new("Moka_Parts"); sc.collection.children.link(col)
    return sc, col

def clear_parts(col):
    for o in list(col.objects):
        me = o.data; bpy.data.objects.remove(o)
        if me and me.users == 0: bpy.data.meshes.remove(me)

def vmat(name, rough=.75, emit=0.0, emit_col=(.27, .77, .64), double=False):
    m = bpy.data.materials.get("mk_" + name) or bpy.data.materials.new("mk_" + name)
    m.use_nodes = True; nt = m.node_tree; p = nt.nodes.get("Principled BSDF")
    a = next((n for n in nt.nodes if n.type == 'VERTEX_COLOR'), None) or nt.nodes.new("ShaderNodeVertexColor")
    a.layer_name = "Col"; nt.links.new(a.outputs[0], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = rough
    p.inputs["Emission Strength"].default_value = emit
    if emit: p.inputs["Emission Color"].default_value = (*emit_col, 1)
    m.use_backface_culling = False
    return m

def obj(col, name, v, f, c, mat, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], [list(map(int, q)) for q in f])
    a = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT')
    cc = np.zeros((len(v), 4), np.float32); cc[:, :3] = np.asarray(c)[:, :3]
    a.data.foreach_set("color", cc.ravel())
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); col.objects.link(ob); return ob

def build(st=.0045, hi=2, log=None):
    M = load_model(); sc, col = scene(); clear_parts(col); t0 = time.time(); info = {}
    C = M.sculpt(st); info["sculpt_s"] = round(time.time() - t0, 1)
    S = M.clay_mesh(C); info["mesh_s"] = round(time.time() - t0, 1)
    me = bpy.data.meshes.new("tmpn"); me.from_pydata(S['v'].tolist(), [], S['f'].tolist())
    n = np.zeros(len(S['v']) * 3); me.vertices.foreach_get("normal", n); n = n.reshape(-1, 3); bpy.data.meshes.remove(me)
    if (n * (S['v'] - np.array([0, 0, .35]))).sum(1).mean() < 0: S['f'] = S['f'][:, ::-1]; n = -n
    c, Mk = M.coat(S, n)
    obj(col, "body", S['v'], S['f'], c, vmat("fur", .85)); info["body_tris"] = len(S['f'])
    P = {k: M.Part(k) for k in ("ears", "memb", "bones", "feet", "eyes", "gloss", "lids", "nose", "teeth", "mouth", "marks")}
    for s in (1, -1):
        M.ear(P['ears'], s, 30, 32, P['marks']); M.wing(P['memb'], P['bones'], s, hi, marks=P['marks'])
    M.feet(P['feet'], hi); M.face(P['eyes'], P['gloss'], P['lids'], P['nose'], P['teeth'], P['mouth'], hi)
    rough = dict(eyes=.12, nose=.35, teeth=.3, gloss=.1, memb=.6)
    for k, p in P.items():
        if not p.f: continue
        obj(col, k, p.v, p.f, p.c, vmat(k, rough.get(k, .8), 2.0 if k == "marks" else 6.0 if k == "gloss" else 0.0))
        info[k] = len(p.f)
    info["total_s"] = round(time.time() - t0, 1)
    return info

# ---------------------------------------------------------------- look
VIEWS = dict(front=((0, -4.2, .62), (0, 0, .50), 70), tq=((-2.4, -3.3, .95), (0, 0, .50), 78), side=((-4.2, 0, .60), (0, 0, .50), 110),
             rear=((1.2, 4.0, .95), (0, 0, .50), 74), face=((-.62, -2.2, .62), (0, -.05, .55), 125), low=((1.0, -2.2, .45), (0, 0, .52), 90),
             top=((0, -1.6, 4.0), (0, 0, .45), 70))

def look_at(o, t):
    d = Vector(t) - o.location; o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

def rig_stage(sc):
    w = bpy.data.worlds.get("mk_world") or bpy.data.worlds.new("mk_world"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.045, .07, .11, 1); bg.inputs[1].default_value = 1.0
    lights = []
    for name, loc, e, c, size in (("mk_key", (-1.4, -2.0, 2.0), 75, (1, .86, .68), 1.2), ("mk_fill", (2.0, -.8, .9), 26, (.55, .72, 1), 1.5),
                                   ("mk_rim", (.6, 2.0, 1.6), 95, (.55, .75, 1), 1.0)):
        o = bpy.data.objects.get(name)
        if o is None:
            l = bpy.data.lights.new(name, 'AREA'); o = bpy.data.objects.new(name, l); sc.collection.objects.link(o)
        o.data.energy = e; o.data.color = c; o.data.size = size; o.location = loc; look_at(o, (0, 0, .45)); lights.append(o)
    cam = bpy.data.objects.get("mk_cam")
    if cam is None:
        cam = bpy.data.objects.new("mk_cam", bpy.data.cameras.new("mk_cam")); sc.collection.objects.link(cam)
    sc.camera = cam
    return cam, lights, bg

def render_one(sc, cam, view, path, w=640, h=560, engine='BLENDER_EEVEE', samples=24):
    p, t, lens = VIEWS[view]; cam.location = p; cam.data.lens = lens; look_at(cam, t)
    r = sc.render; r.engine = engine; r.resolution_x = w; r.resolution_y = h; r.resolution_percentage = 100; r.film_transparent = False
    if engine == 'CYCLES': sc.cycles.samples = samples; sc.cycles.use_denoising = True
    else:
        try: sc.eevee.taa_render_samples = samples
        except Exception: pass
    r.image_settings.file_format = 'PNG'; r.filepath = path
    bpy.ops.render.render(write_still=True)
    return path

def sheet(files, cols, path, cell=(640, 560)):
    W, H = cell; rows = (len(files) + cols - 1) // cols
    out = np.zeros((rows * H, cols * W, 4), np.float32); out[..., 3] = 1
    for i, f in enumerate(files):
        im = bpy.data.images.load(f, check_existing=False); w, h = im.size
        px = np.array(im.pixels[:], np.float32).reshape(h, w, 4); bpy.data.images.remove(im)
        r, c = i // cols, i % cols
        y0 = (rows - 1 - r) * H; x0 = c * W
        hh, ww = min(h, H), min(w, W)
        out[y0 + (H - hh): y0 + H, x0: x0 + ww] = px[h - hh:, :ww]
    img = bpy.data.images.new("mk_sheet", cols * W, rows * H, alpha=True)
    img.pixels.foreach_set(out.ravel()); img.filepath_raw = path; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return path

def look(tag, views=("front", "tq", "side", "rear", "face", "sil"), engine='BLENDER_EEVEE'):
    sc, col = scene(); win = bpy.context.window; prev = win.scene
    os.makedirs(OUTDIR, exist_ok=True); tmp = os.path.join(HERE, "tmp"); os.makedirs(tmp, exist_ok=True)
    files = []
    try:
        win.scene = sc
        cam, lights, bg = rig_stage(sc)
        sc.view_settings.view_transform = 'AgX'
        for v in views:
            if v == "sil": continue
            files.append(render_one(sc, cam, v, os.path.join(tmp, f"{tag}_{v}.png"), engine=engine))
        if "sil" in views:
            files.append(silhouette(sc, cam, lights, bg, os.path.join(tmp, f"{tag}_sil.png")))
    finally:
        win.scene = prev
    return sheet(files, 3, os.path.join(OUTDIR, f"look_{tag}.png"))

def silhouette(sc, cam, lights, bg, path):
    """black on white: one large front view, then gameplay sizes 96 px and 48 px (front, three-quarter, side)."""
    blk = bpy.data.materials.get("mk_black") or bpy.data.materials.new("mk_black"); blk.use_nodes = True
    b = blk.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Roughness"].default_value = 1
    b.inputs["Specular IOR Level"].default_value = 0
    old = bg.inputs[0].default_value[:]; bg.inputs[0].default_value = (1, 1, 1, 1)
    for o in lights: o.hide_render = True
    vl = sc.view_layers[0]; vl.material_override = blk; vt = sc.view_settings.view_transform; sc.view_settings.view_transform = 'Standard'
    tmp = os.path.dirname(path); parts = []
    try:
        for h, v in ((300, "front"), (96, "front"), (96, "tq"), (48, "front"), (48, "tq"), (48, "side")):
            f = os.path.join(tmp, f"_sil_{h}_{v}.png"); render_one(sc, cam, v, f, int(h * 640 / 560), h, samples=8); parts.append((h, f))
    finally:
        bg.inputs[0].default_value = old
        for o in lights: o.hide_render = False
        vl.material_override = None; sc.view_settings.view_transform = vt
    # compose onto one 640x560 white cell
    out = np.ones((560, 640, 4), np.float32); x = 10
    for i, (h, f) in enumerate(parts):
        im = bpy.data.images.load(f, check_existing=False); w, hh = im.size; px = np.array(im.pixels[:], np.float32).reshape(hh, w, 4); bpy.data.images.remove(im)
        if i == 0: out[560 - hh:560, 140:140 + w] = px
        else:
            y = 140 if h == 96 else 30
            out[y:y + hh, x:x + w] = px; x += w + 14
            if i == 2: x = 10
    img = bpy.data.images.new("mk_sil", 640, 560, alpha=True); img.pixels.foreach_set(out.ravel()); img.filepath_raw = path; img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
    return path
