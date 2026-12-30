"""Shared helpers for the Echo Caves Blender tools.

Every tool in art/tools runs inside Blender, either from the Blender app
(`blender -b -P art/tools/<tool>.py`, or pasted in the Scripting tab, or
sent through a Blender MCP), or with the `bpy` Python module
(`python art/tools/<tool>.py`).  Paths are resolved from the repo root.
"""
import os
import sys
import math

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BLEND_DIR = os.path.join(REPO, "art", "blender")
RENDER_DIR = os.path.join(REPO, "art", "renders")
ASSET_DIR = os.path.join(REPO, "assets", "hollow")
for d in (BLEND_DIR, RENDER_DIR, ASSET_DIR):
    os.makedirs(d, exist_ok=True)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bpy  # noqa: E402


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    return sc


def to_game(v):
    """Blender (x, y, z) Z-up -> game (x, y, z) Y-up, as the glTF exporter does."""
    return (v[0], v[2], -v[1])


def set_render(sc, w=1280, h=720, engine='BLENDER_EEVEE', samples=32):
    sc.render.engine = engine
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    if engine == 'CYCLES':
        sc.cycles.samples = samples
        sc.cycles.device = 'CPU'
        sc.cycles.use_denoising = True
    else:
        try:
            sc.eevee.taa_render_samples = samples
        except Exception:
            pass
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'


def look_at(obj, target):
    from mathutils import Vector
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def add_camera(loc, target, lens=35, name="Cam"):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = 600
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    look_at(cam, target)
    bpy.context.scene.camera = cam
    return cam


def add_light(kind, loc, energy, color=(1, 1, 1), size=1.0, name=None, target=None):
    ld = bpy.data.lights.new(name or kind, kind)
    ld.energy = energy
    ld.color = color
    if kind == 'AREA':
        ld.size = size
    elif kind in ('POINT', 'SPOT'):
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name or kind, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    if target is not None:
        look_at(ob, target)
    return ob


def world_color(sc, color, strength=1.0):
    w = bpy.data.worlds.new("World")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = strength
    sc.world = w


def render(path, sc=None):
    sc = sc or bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


def save_blend(name):
    path = os.path.join(BLEND_DIR, name)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("saved", path)
    return path


def export_glb(path, selected=False, animations=True, extra=None):
    kw = dict(filepath=path, export_format='GLB', use_selection=selected,
              export_apply=True, export_yup=True, export_animations=animations,
              export_texcoords=True, export_normals=True)
    if extra:
        kw.update(extra)
    bpy.ops.export_scene.gltf(**kw)
    print("exported", path, os.path.getsize(path), "bytes")


def mat_principled(name, base, rough=0.6, metal=0.0, emit=None, emit_strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*base, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit is not None:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
    return m


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def deg(x):
    return math.radians(x)
