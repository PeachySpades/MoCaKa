# Filmstrips: render a clip at several frames into one row, several clips per sheet.
import bpy, os
import numpy as np
import bat_look as L

def strip(names, tag, n=6, view="gtq", cell=(320, 280)):
    sc, _ = L.scene(); win = bpy.context.window; prev = win.scene
    rig = bpy.data.objects["Moka_Rig"]; tmp = os.path.join(L.HERE, "tmp"); rows = []
    try:
        win.scene = sc; cam, lights, bg = L.rig_stage(sc); rig.hide_render = True
        for name in names:
            act = bpy.data.actions[name]; slot = act.slots[0]
            rig.animation_data.action = act; rig.animation_data.action_slot = slot
            f0, f1 = act.frame_range; frames = [int(round(f0 + (f1 - f0) * i / (n - 1 if not act.get("loop") else n))) for i in range(n)]
            row = []
            for f in frames:
                sc.frame_set(f)
                row.append(L.render_one(sc, cam, view, os.path.join(tmp, f"st_{name}_{f}.png"), cell[0], cell[1], samples=12))
            rows.append((name, frames, row))
    finally:
        win.scene = prev
    files = [f for _, _, r in rows for f in r]
    path = L.sheet(files, n, os.path.join(L.OUTDIR, f"clips_{tag}.png"), cell)
    return path, {nm: fr for nm, fr, _ in rows}
