"""Pose-to-pose clip authoring shared by creature rigs (see animate_moka.py for the conventions)."""
import math
from blender_env import *  # noqa
from mathutils import Vector, Euler

class Rig:
    def __init__(self, ob, late):
        self.ob = ob; self.late = late; self.rest = {b.name: b.matrix_local.to_3x3() for b in ob.data.bones}
        ob.animation_data_create()
        for pb in ob.pose.bones: pb.rotation_mode = 'QUATERNION'
    def quat(self, b, r):
        R = self.rest[b]; return (R.inverted() @ Euler([math.radians(a) for a in r], 'XYZ').to_matrix() @ R).to_quaternion()
    def clip(self, name, length, keys, loop=False, overlap=1.0):
        act = bpy.data.actions.new(name); act.use_fake_user = True; self.ob.animation_data.action = act; ch = {}
        for f, pose in keys:
            for k, v in pose.items():
                b, kind = k.split(":") if ":" in k else (k, "r"); ch.setdefault((b, kind), {})[f] = v
        for (b, kind), ks in ch.items():
            pb = self.ob.pose.bones[b]; late = next((v for k, v in self.late.items() if b.startswith(k)), 0) * overlap; prev = None
            items = sorted(ks.items())
            if loop: items.append((items[0][0] + length, items[0][1]))
            for f, v in items:
                t = f + late if loop or 0 < f < length else f
                if not loop: t = min(t, length)
                if kind == "r":
                    q = self.quat(b, v)
                    if prev and prev.dot(q) < 0: q.negate()
                    prev = q.copy(); pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=t, group=b)
                elif kind == "l": pb.location = self.rest[b].inverted() @ Vector(v); pb.keyframe_insert("location", frame=t, group=b)
                else: pb.scale = v; pb.keyframe_insert("scale", frame=t, group=b)
        fcs = [fc for l in act.layers for st in l.strips for bag in st.channelbags for fc in bag.fcurves] if hasattr(act, "layers") and act.layers else act.fcurves
        for fc in fcs:
            for k in fc.keyframe_points: k.interpolation = 'BEZIER'; k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
            if loop: fc.modifiers.new('CYCLES')
            fc.update()
        act.use_frame_range = True; act.frame_start = 0; act.frame_end = length; act.use_cyclic = loop; act["loop"] = loop
        for pb in self.ob.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
        print("clip", name, length)
