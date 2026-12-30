"""Turnaround of Moka for design review: art/renders/moka_*.png
usage: render_moka.py [out_dir] [W H]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_env import *  # noqa
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
out = args[0] if args else RENDER_DIR
os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND_DIR, "moka.blend"))
sc = bpy.context.scene
set_render(sc, 560, 480, 'BLENDER_EEVEE', 16)
world_color(sc, (0.030, 0.045, 0.075), 1.0)
add_light('AREA', (1.6, -2.4, 1.8), 75, (1.0, 0.90, 0.80), 1.4, target=(0, 0, 0.1))
add_light('AREA', (-2.4, -0.8, 0.6), 32, (0.45, 0.75, 1.0), 1.6, target=(0, 0, 0.1))
add_light('AREA', (0.4, 2.4, 1.6), 95, (0.45, 0.85, 1.0), 1.0, target=(0, 0, 0.1))
views = {"front": ((0, -3.2, 0.25), (0, 0, 0.05), 48), "three_q": ((1.9, -2.5, 0.75), (0, 0, 0.08), 55),
         "back": ((-1.3, 2.9, 1.0), (0, 0, 0.05), 50), "face": ((0.38, -1.35, 0.26), (0, 0, 0.20), 62)}
for name, (loc, tgt, lens) in views.items():
    add_camera(loc, tgt, lens)
    render(os.path.join(out, f"moka_{name}.png"))
