import sys, math, glob, os
sys.path.insert(0, ".")
import bpy
from pathlib import Path
from mathutils import Vector
from engine_bpy.human_mpfb import _try_import_mpfb
bpy.ops.wm.read_factory_settings(use_empty=True)
api = _try_import_mpfb()
print("DIAG mpfb api:", None if api is None else sorted(api.keys()))
if api:
    AS = api["AssetService"]
    for sec in ("clothes", "hair", "hats", "eyebrows", "eyelashes", "eyes", "teeth", "tongue", "proxy", "skins", "rig"):
        try:
            a = AS.list_mhclo_assets(sec)
            items = list(a.items()) if isinstance(a, dict) else [(str(x), str(x)) for x in a]
            print(f"DIAG section {sec}: {len(items)}")
            for k, v in items[:60]:
                print("DIAG    ", sec, "|", k, "|", os.path.basename(str(v)))
        except Exception as e:
            print("DIAG section", sec, "ERR", e)
    HS = api["HumanService"]
    bm = HS.create_human(); bm.name = "T"
    for rn in ("game_engine", "default_no_toes", "default"):
        try:
            rig = HS.add_builtin_rig(bm, rn, import_weights=True)
            if rig: print("DIAG rig", rn, "bones", len(rig.data.bones)); break
        except Exception as e:
            print("DIAG rig err", rn, e)
    pts = [bm.matrix_world @ Vector(c) for c in bm.bound_box]
    print("DIAG basemesh z", min(p.z for p in pts), max(p.z for p in pts), "y", min(p.y for p in pts), max(p.y for p in pts), "x", min(p.x for p in pts), max(p.x for p in pts), "verts", len(bm.data.vertices))
    for b in rig.data.bones:
        if any(k in b.name.lower() for k in ("head", "neck", "eye", "jaw")):
            print("DIAG bone", b.name, tuple(round(x,3) for x in (rig.matrix_world @ b.head_local)), tuple(round(x,3) for x in (rig.matrix_world @ b.tail_local)))
    print("DIAG bones sample", list(rig.data.bones.keys())[:25])
for f in sorted(glob.glob("props/characters/*")):
    if not f.lower().endswith((".glb", ".fbx")): continue
    before = set(bpy.data.objects)
    try:
        bpy.ops.import_scene.gltf(filepath=f) if f.endswith(".glb") else bpy.ops.import_scene.fbx(filepath=f)
    except Exception as e:
        print("DIAG import err", f, e); continue
    new = [o for o in bpy.data.objects if o not in before]
    ms = [o for o in new if o.type == "MESH"]; arm = next((o for o in new if o.type == "ARMATURE"), None)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
    d = [max(getattr(p, a) for p in pts) - min(getattr(p, a) for p in pts) for a in "xyz"]
    print("DIAG glb", f, "meshes", len(ms), "dims", [round(x, 3) for x in d], "arm", arm.name if arm else None, "bones", (list(arm.data.bones.keys())[:6] if arm else None), "armscale", tuple(arm.scale) if arm else None)
    if arm:
        for b in arm.data.bones:
            if "head" in b.name.lower():
                print("DIAG   headbone", b.name, tuple(round(x,3) for x in (arm.matrix_world @ b.head_local)), tuple(round(x,3) for x in (arm.matrix_world @ b.tail_local)))
    print("DIAG   mesh names", [o.name for o in ms][:8], "shapekeys", [len(o.data.shape_keys.key_blocks) for o in ms if o.data.shape_keys][:4])
