# LOD1 build and glTF export of the Moka game rig. Works only inside the Moka_Build scene.
import bpy, os

LOD1_RATIO = {"Moka_Fur": .205, "Moka_Wings": .34, "Moka_Eyes": .30, "Moka_Nose": .45, "Moka_Teeth": .6}

def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)

def build_lod1(sc):
    src = bpy.data.collections["Moka_Game"]; rig = bpy.data.objects["Moka_Rig"]
    col = bpy.data.collections.get("Moka_LOD1")
    if col:
        for o in list(col.objects): bpy.data.objects.remove(o, do_unlink=True)
    else:
        col = bpy.data.collections.new("Moka_LOD1"); sc.collection.children.link(col)
    dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in [o for o in src.objects if o.type == "MESH"]:
        me = o.data.copy(); me.name = o.data.name + "_lod1"
        c = bpy.data.objects.new(o.name + "_LOD1", me); col.objects.link(c)
        c.parent = rig; c.matrix_parent_inverse = o.matrix_parent_inverse.copy(); c.matrix_basis = o.matrix_basis.copy()
        for vg in o.vertex_groups: pass  # vertex groups come with the object, copy them
        for vg in o.vertex_groups: c.vertex_groups.new(name=vg.name)
        # copy weights
        idx = {vg.index: c.vertex_groups[vg.name] for vg in o.vertex_groups}
        for v in o.data.vertices:
            for g in v.groups:
                idx[g.group].add([v.index], g.weight, "REPLACE")
        r = LOD1_RATIO.get(o.name)
        if r:
            bpy.context.view_layer.update()
            m = c.modifiers.new("dec", "DECIMATE"); m.ratio = r; m.use_collapse_triangulate = True
            dg = bpy.context.evaluated_depsgraph_get(); ev = c.evaluated_get(dg)
            nm = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
            c.modifiers.remove(m); old = c.data; c.data = nm; nm.name = old.name; bpy.data.meshes.remove(old)
        am = c.modifiers.new("Armature", "ARMATURE"); am.object = rig
        out[c.name] = tris(c)
    return col, out

def export(sc, objs, path):
    for o in sc.objects: o.select_set(False)
    for o in objs: o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = bpy.data.objects["Moka_Rig"]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False,
                              export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
                              export_def_bones=True, export_skins=True, export_influence_nb=4, export_morph=True,
                              export_vertex_color="ACTIVE", export_image_format="AUTO", export_yup=True,
                              export_optimize_animation_size=True, export_anim_slide_to_zero=True, use_active_scene=True)
    return os.path.getsize(path)
