# quick 3-view renders of chosen creatures (rest pose or a clip frame)
import bpy, os
import bat_look as L, foe_strip as FS

OUT = r"C:\Users\User\Indie game Blender\echo-caves-hollow\art\renders\creatures"

def views(names, tag, pose=None, cell=(340, 300), dirs=(("front", (0, -1, .12)), ("side", (-1, 0, .1)), ("tq", (-.7, -.7, .45))), zoom=2.4):
    sc = bpy.data.scenes["Foes_Build"]; win = bpy.context.window; prev = win.scene; files = []
    col = bpy.data.collections["Foes"]; tmp = os.path.join(L.HERE, "tmp")
    try:
        win.scene = sc; cam, lights, bg = L.rig_stage(sc)
        for n in names:
            rig = bpy.data.objects[n + "_rig"]
            for o in col.objects: o.hide_render = not (o.name == n)
            if rig.animation_data:
                for t in rig.animation_data.nla_tracks: t.mute = True
                rig.animation_data.action = None
            for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
            if pose and n in pose and pose[n][0] in bpy.data.actions:
                if rig.animation_data is None: rig.animation_data_create()
                a = bpy.data.actions[pose[n][0]]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]; sc.frame_set(pose[n][1])
            else: sc.frame_set(0)
            k = FS.SIZE[n] * zoom
            for vn, d in dirs:
                L.VIEWS["fv"] = ((d[0] * k, d[1] * k, d[2] * k), (0, 0, 0), 50)
                files.append(L.render_one(sc, cam, "fv", os.path.join(tmp, f"fv_{n}_{vn}.png"), cell[0], cell[1], samples=12))
            if rig.animation_data:
                rig.animation_data.action = None
                for t in rig.animation_data.nla_tracks: t.mute = False
    finally:
        win.scene = prev
    return L.sheet(files, len(dirs), os.path.join(OUT, f"{tag}.png"), cell)
