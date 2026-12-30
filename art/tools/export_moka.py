"""Export the open (or saved) moka.blend, every Action as a clip, to assets/hollow/moka.glb."""
import os, sys
try: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
except NameError: pass
from blender_env import *  # noqa
if "MokaRig" not in bpy.data.objects:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BLEND_DIR, "moka.blend"))
bpy.ops.object.select_all(action='DESELECT')
for ob in bpy.data.objects:
    if ob.name.startswith("Moka"): ob.select_set(True)
export_glb(os.path.join(ASSET_DIR, "moka.glb"), selected=True, animations=True, extra=dict(
    export_apply=False, export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_range=False,
    export_vertex_color='ACTIVE', export_optimize_animation_size=True, export_skins=True, export_def_bones=False))
