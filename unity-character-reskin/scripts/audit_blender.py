"""Blender background inspection, prints one RESKIN_AUDIT record. Never saves the .blend."""
import argparse
from collections import Counter
import json
import math
import sys
import bpy


def weights(obj, armatures):
    deform = {bone.name for arm in armatures for bone in arm.data.bones if bone.use_deform}
    ids = {group.index for group in obj.vertex_groups if group.name in deform}
    issues = Counter()
    most = 0
    for v in obj.data.vertices:
        w = [a.weight for a in v.groups if a.group in ids and a.weight > 1e-6]
        most = max(most, len(w))
        if not w:
            issues["no_deform_weights"] += 1
        elif not math.isclose(sum(w), 1.0, abs_tol=1e-3):
            issues["sum_not_one"] += 1
        if len(w) > 4:
            issues["over_four"] += 1
    return {"max_influences": most, "flagged_vertices": dict(issues)}


def inspect():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--collection", help="Collection in active scene, including its children")
    scope.add_argument("--object", dest="objects", action="append", help="Exact mesh name, repeatable")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    scene = bpy.context.scene
    meshes = {o.name: o for o in scene.objects if o.type == "MESH"}
    if args.collection:
        options = [scene.collection] + list(scene.collection.children_recursive)
        col = next((c for c in options if c.name == args.collection), None)
        if not col:
            raise ValueError("No such collection in active scene: " + args.collection)
        meshes = {o.name: o for o in col.all_objects if o.type == "MESH"}
    if args.objects:
        missing = set(args.objects) - meshes.keys()
        if missing:
            raise ValueError("Mesh names missing in scene: " + repr(sorted(missing)))
        meshes = {name: meshes[name] for name in args.objects}
    if not meshes:
        raise ValueError("No mesh objects in this scope")
    deps = bpy.context.evaluated_depsgraph_get()
    totals = Counter()
    records = []
    rigs = {}
    for name, obj in sorted(meshes.items()):
        data = obj.data
        quads = sum(len(face.vertices) == 4 for face in data.polygons)
        base = {"vertices": len(data.vertices), "faces": len(data.polygons), "quads": quads,
                "non_quads": len(data.polygons) - quads,
                "base_triangles": sum(len(face.vertices) - 2 for face in data.polygons)}
        totals.update(base)
        mods = [m for m in obj.modifiers if m.type == "ARMATURE"]
        arms = [m.object for m in mods if m.object and m.show_viewport]
        rigid = obj.parent if obj.parent_type == "BONE" and obj.parent and obj.parent.type == "ARMATURE" else None
        item = dict(name=name, **base, uv_layers=len(data.uv_layers),
                    material_slots=len(obj.material_slots), hidden_from_render=bool(obj.hide_render),
                    armatures=[arm.name for arm in arms], broken_armatures=sum(not m.object for m in mods),
                    rigid_bone=obj.parent_bone if rigid else None,
                    nonfinite_vertices=sum(not all(map(math.isfinite, v.co)) for v in data.vertices))
        for arm in arms + ([rigid] if rigid else []):
            if arm.name not in rigs:
                bones = arm.data.bones
                rigs[arm.name] = {"bones": len(bones), "deforming": sum(b.use_deform for b in bones)}
        if arms:
            item["weights"] = weights(obj, arms)
        if rigid and obj.parent_bone not in rigid.data.bones:
            item["broken_rigid_parent"] = True
        if obj.name in bpy.context.view_layer.objects:
            evaluated = obj.evaluated_get(deps)
            mesh = evaluated.to_mesh()
            try:
                if mesh is not None:
                    mesh.calc_loop_triangles()
                    item["evaluated_triangles"] = len(mesh.loop_triangles)
                    totals["evaluated_triangles"] += len(mesh.loop_triangles)
            finally:
                evaluated.to_mesh_clear()
        if "evaluated_triangles" not in item:
            item["evaluated_triangles"] = None
            totals["not_evaluated"] += 1
        records.append(item)
    return {"blend": bpy.data.filepath, "scene": scene.name, "mesh_count": len(meshes),
            "scope": args.collection or args.objects or "every scene mesh, including hidden",
            "totals": dict(totals), "armatures": rigs, "meshes": records}


if __name__ == "__main__":
    print("RESKIN_AUDIT " + json.dumps(inspect(), ensure_ascii=True, separators=(",", ":")))
