import bpy, os, importlib
from mathutils import Vector
import bat_look as L, bat_anim as A
importlib.reload(A)

def poses(R):
    out = {}
    P = A.Pose(); [A.wing_pose(P, R, S, s, raise_=62, sweep=-6, twist=-8, elbow=8, wrist=10) for S, s in A.SIDES]; out["wings_up"] = P
    P = A.Pose(); [A.wing_pose(P, R, S, s, raise_=-48, sweep=12, twist=16, droop=14, cup=14) for S, s in A.SIDES]; out["wings_down"] = P
    P = A.Pose(); [A.wing_pose(P, R, S, s, fold=1.0) for S, s in A.SIDES]; out["folded"] = P
    P = A.Pose(); P.rot(R, "head", A.Z, 28); P.rot(R, "head", A.X, -10); A.face(P, R, jaw=24, brow=1); A.ears(P, R, 0, 0, flat=1.0)
    [A.wing_pose(P, R, S, s, raise_=10, elbow=20, wrist=30) for S, s in A.SIDES]; out["jaw_ears"] = P
    P = A.Pose(); A.face(P, R, blink=1.0, brow=-1); A.ears(P, R, 0, 0, perk=1, spread=1); out["blink"] = P
    P = A.Pose(); P.rot(R, "root", A.Y, 180); P.move(R, "root", (0, 0, .106)); [A.wing_pose(P, R, S, s, fold=1.0) for S, s in A.SIDES]
    P.rot(R, "head", A.X, 25); A.ears(P, R, 0, 0, droop=.6); out["hang"] = P
    return out

def run(tag, which=None, view="gtq"):
    sc, col = L.scene(); win = bpy.context.window; prev = win.scene
    rig = bpy.data.objects["Moka_Rig"]; R = A.Rig(rig); files = []
    tmp = os.path.join(L.HERE, "tmp")
    try:
        win.scene = sc; cam, lights, bg = L.rig_stage(sc); rig.hide_render = True
        for name, P in poses(R).items():
            if which and name not in which: continue
            A.apply_pose(rig, P); bpy.context.view_layer.update()
            files.append(L.render_one(sc, cam, view, os.path.join(tmp, f"pose_{name}.png")))
        A.apply_pose(rig, A.Pose())
    finally:
        win.scene = prev
    return L.sheet(files, 3, os.path.join(L.OUTDIR, f"poses_{tag}.png"))
