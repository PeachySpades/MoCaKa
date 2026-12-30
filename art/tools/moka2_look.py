"""Quick look at the sculpt: front, side, rear, three-quarter, face and gameplay-size silhouette.
    python art/tools/moka2_look.py <out.png> [step]"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
out = sys.argv[1]; st = float(sys.argv[2]) if len(sys.argv) > 2 else .0045; views = sys.argv[3].split(",") if len(sys.argv) > 3 else ["front", "tq", "side", "rear", "face", "sil"]
from moka2_model import *
sc = reset_scene()
def vmat(name, rough=.75, emit=0, sss=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]; a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"; nt.links.new(a.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = rough
    if emit: p.inputs["Emission Color"].default_value = (.27, .77, .64, 1); p.inputs["Emission Strength"].default_value = emit
    if sss: p.inputs["Transmission Weight"].default_value = 0
    return m
def obj(name, v, f, c, mat, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(v).tolist(), [], [list(q) for q in f]); a = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT'); cc = np.ones((len(v), 4), np.float32); cc[:, :3] = np.asarray(c); a.data.foreach_set("color", cc.ravel()); me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth)); me.materials.append(mat); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); return ob
import time; t0 = time.time(); C = sculpt(st); S = clay_mesh(C); me = bpy.data.meshes.new("n"); me.from_pydata(S['v'].tolist(), [], S['f'].tolist()); n = np.zeros(len(S['v']) * 3); me.vertices.foreach_get("normal", n); n = n.reshape(-1, 3)
if (n * (S['v'] - np.array([0, 0, .35]))).sum(1).mean() < 0: S['f'] = S['f'][:, ::-1]; n = -n
col, M = coat(S, n); obj("body", S['v'], S['f'], col, vmat("fur", .85)); print("sculpt", len(S['f']), round(time.time() - t0, 1))
P = {k: Part(k) for k in ("ears", "memb", "bones", "feet", "eyes", "gloss", "lids", "nose", "teeth", "mouth", "marks")}
for s in (1, -1): ear(P['ears'], s, 30, 32, P['marks']); wing(P['memb'], P['bones'], s, 2, marks=P['marks'])
feet(P['feet'], 2); face(P['eyes'], P['gloss'], P['lids'], P['nose'], P['teeth'], P['mouth'], 2)
rough = dict(eyes=.12, nose=.35, teeth=.3, gloss=.1, memb=.6)
for k, p in P.items(): obj(k, p.v, p.f, p.c, vmat(k, rough.get(k, .8), 2.0 if k == "marks" else 6 if k == "gloss" else 0))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.045, .07, .11, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
def light(loc, e, c, size): l = bpy.data.lights.new("l", 'AREA'); l.energy = e; l.color = c; l.size = size; o = bpy.data.objects.new("l", l); o.location = loc; sc.collection.objects.link(o); look_at(o, (0, 0, .45)); return o
L = [light((-1.4, -2.0, 2.0), 75, (1, .86, .68), 1.2), light((2.0, -.8, .9), 26, (.55, .72, 1), 1.5), light((.6, 2.0, 1.6), 95, (.55, .75, 1), 1.0)]
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'PERSP'; cam.data.lens = 70
V_ = dict(front=((0, -4.2, .62), (0, 0, .50), 70), tq=((-2.4, -3.3, .95), (0, 0, .50), 78), side=((-4.2, 0, .60), (0, 0, .50), 110), rear=((1.2, 4.0, .95), (0, 0, .50), 74), face=((-.62, -2.2, .62), (0, -.05, .55), 125), low=((1.0, -2.2, .45), (0, 0, .52), 90))
import tempfile; from PIL import Image; tmp = tempfile.mkdtemp(); ims = []
for vw in views:
    set_render(sc, 640, 560, 'CYCLES', 20); sc.render.threads_mode = 'AUTO'
    if vw == "sil": ims.append(None); continue
    p, t, lens = V_[vw]; cam.location = p; cam.data.lens = lens; look_at(cam, t); sc.render.filepath = os.path.join(tmp, vw + ".png"); bpy.ops.render.render(write_still=True); ims.append(Image.open(sc.render.filepath).convert("RGB"))
if None in ims:
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); blk = bpy.data.materials.new("k"); blk.use_nodes = True; b = blk.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Specular IOR Level"].default_value = 0
    for o in L: o.hide_render = True
    sc.view_layers[0].material_override = blk; sheet = Image.new("RGB", (640, 560), (255, 255, 255)); x = 10
    for h, vw in ((300, "front"), (96, "front"), (96, "tq"), (48, "tq")):
        set_render(sc, int(h * 640 / 560), h, 'CYCLES', 8); sc.view_settings.view_transform = 'Standard'; p, t, lens = V_[vw]; cam.location = p; cam.data.lens = lens; look_at(cam, t); sc.render.filepath = os.path.join(tmp, "s.png"); bpy.ops.render.render(write_still=True); im = Image.open(sc.render.filepath).convert("RGB")
        if h == 300: sheet.paste(im, (140, 0))
        else: sheet.paste(im, (x, 380)); x += im.width + 20
    ims[ims.index(None)] = sheet
cols = 3 if len(ims) > 2 else len(ims); W = Image.new("RGB", (640 * cols, 560 * ((len(ims) + cols - 1) // cols)))
for i, m in enumerate(ims): W.paste(m, ((i % cols) * 640, i // cols * 560))
W.save(out); print("done", round(time.time() - t0, 1))
