# Filmstrips of the creature clips (one row per clip) and a gameplay-size silhouette strip.
import bpy, os
import bat_look as L
import bat_foes as F, bat_foes_clips as FC

OUT = r"C:\Users\User\Indie game Blender\echo-caves-hollow\art\renders\creatures"
SIZE = {"spider": .8, "owl": 1.7, "crawler": 1.1, "moth": .85}

def strip(tag, names=None, n=6, view=(-.7, -.7, .4), cell=(260, 220)):
    sc = bpy.data.scenes["Foes_Build"]; win = bpy.context.window; prev = win.scene; files = []
    col = bpy.data.collections["Foes"]; tmp = os.path.join(L.HERE, "tmp")
    try:
        win.scene = sc; cam, lights, bg = L.rig_stage(sc)
        for cn, clips in FC.CLIPS.items():
            rig = bpy.data.objects[cn + "_rig"]
            for o in col.objects: o.hide_render = not (o.name == cn)
            k = SIZE[cn] * 2.4; L.VIEWS["fs"] = ((view[0] * k, view[1] * k, view[2] * k), (0, 0, 0), 50)
            for t in rig.animation_data.nla_tracks: t.mute = True
            for (name, fr, loop, fn, ct) in clips:
                if names and name not in names: continue
                for pb in rig.pose.bones: pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
                act = bpy.data.actions[name]; rig.animation_data.action = act; rig.animation_data.action_slot = act.slots[0]
                frames = [int(round((fr - (0 if loop else 1)) * i / (n - (0 if loop else 1)))) for i in range(n)]
                for f in frames:
                    sc.frame_set(f); files.append(L.render_one(sc, cam, "fs", os.path.join(tmp, f"fs_{name}_{f}.png"), cell[0], cell[1], samples=8))
            rig.animation_data.action = None
            for t in rig.animation_data.nla_tracks: t.mute = False
    finally:
        win.scene = prev
    return L.sheet(files, n, os.path.join(OUT, f"clips_{tag}.png"), cell)
