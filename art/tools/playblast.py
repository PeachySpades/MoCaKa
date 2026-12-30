"""Filmstrip of a clip for review: playblast.py <blend> <rig> <clip> <frames> <out.png> [camX camY camZ] """
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_env import *  # noqa
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
blend, rigname, clips, nf, out = a[0], a[1], a[2].split(","), int(a[3]), a[4]
cam = [float(x) for x in a[5:8]] or [1.5, -2.4, 0.5]
size = float(a[8]) if len(a) > 8 else 2.1
bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND_DIR, blend))
sc = bpy.context.scene
set_render(sc, 260, 230, 'BLENDER_WORKBENCH')
sc.display.shading.light = 'STUDIO'; sc.display.shading.color_type = 'VERTEX'
sc.display.shading.show_cavity = True; sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
c = add_camera(cam, (0, 0, 0.0)); c.data.type = 'ORTHO'; c.data.ortho_scale = size
world_color(sc, (.2, .22, .28))
rig = bpy.data.objects[rigname]
os.makedirs(out, exist_ok=True)
for ci, cl in enumerate(clips):
    act = bpy.data.actions[cl]; rig.animation_data.action = act
    if hasattr(rig.animation_data, "action_slot") and act.slots: rig.animation_data.action_slot = act.slots[0]
    n = act.frame_end
    for i in range(nf):
        f = n * i / (nf if act.get("loop") else nf - 1)
        sc.frame_set(int(f), subframe=f - int(f))
        sc.render.filepath = os.path.join(out, f"{ci:02d}_{i:02d}.png"); bpy.ops.render.render(write_still=True)
