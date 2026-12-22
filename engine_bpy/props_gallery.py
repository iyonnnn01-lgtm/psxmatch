"""props_gallery.py — render kontak-sheet tiap .glb di sebuah folder dengan look engine (AgX, GI, hybrid tier).

  blender --background --python engine_bpy/props_gallery.py -- --dir props/gallery --out gallery --samples 24 --size 512

Setiap <nama>.glb dirender satu gambar 3/4-view <nama>.jpg (+ <nama>.txt berisi laporan: jumlah mesh/tri, ukuran,
status tekstur). Gaya dibaca dari ATTRIBUTION.json di folder yang sama (style: skill=bentuk saja + material skill [default],
photo=Linear/Cubic, pixel=Closest) — sama dengan komentar three.js: LinearFilter untuk objek utama, NearestFilter untuk prop piksel PSX.
"""

import argparse
import dataclasses
import json
import math
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Vector
except ImportError:  # dipakai hanya di dalam Blender
    bpy = None

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))


def _reset_scene() -> None:
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.actions,
                 bpy.data.cameras, bpy.data.lights):
        for b in list(coll):
            if b.users == 0:
                coll.remove(b)


def _bounds(root, evaluated: bool = False):
    pts = []
    dg = bpy.context.evaluated_depsgraph_get() if evaluated else None
    for o in [root, *root.children_recursive]:
        if o.type == "MESH":
            eo = o.evaluated_get(dg) if evaluated else o  # hasil deformasi armature hanya ada pada objek evaluasi
            pts += [o.matrix_world @ Vector(c) for c in eo.bound_box]
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _stats(root) -> dict:
    meshes = [o for o in root.children_recursive if o.type == "MESH"]
    tris = 0
    for o in meshes:
        try:
            tris += sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        except Exception:
            pass
    imgs, bad = 0, 0
    for o in meshes:
        for s in o.material_slots:
            if s.material and s.material.node_tree:
                for n in s.material.node_tree.nodes:
                    if n.type == "TEX_IMAGE":
                        imgs += 1
                        if n.image is None or not (n.image.packed_file or n.image.has_data or n.image.size[0] > 0):
                            bad += 1
    out = {"meshes": len(meshes), "tris": tris, "tex_nodes": imgs, "tex_missing": bad}
    out.update(_anim_info(root, meshes))
    return out


def _anim_info(root, meshes) -> dict:
    """Aset beranimasi (unit/fauna 0 A.D.): jumlah armature, action, rentang frame, mesh berkulit (modifier Armature)."""
    arms = [o for o in root.children_recursive if o.type == "ARMATURE"]
    acts = [a for a in bpy.data.actions if a.users > 0]
    skinned = sum(1 for o in meshes if any(m.type == "ARMATURE" for m in o.modifiers))
    from engine_bpy.asset_restyle import list_prop_actions

    info = {"armatures": len(arms), "actions": len(acts), "skinned_meshes": skinned, "action_names": list_prop_actions(root)}
    if acts:
        lo = min(a.frame_range[0] for a in acts)
        hi = max(a.frame_range[1] for a in acts)
        info["anim_range"] = [round(lo, 1), round(hi, 1)]
    return info


def _stage(lo, hi, size: int):
    center = (lo + hi) * 0.5
    ext = hi - lo
    r = max(0.05, ext.length * 0.5)

    bpy.ops.mesh.primitive_plane_add(size=1, location=(center.x, center.y, lo.z - 0.002))
    floor = bpy.context.object
    floor.name = "GAL_FLOOR"
    floor.scale = (r * 60, r * 60, 1)
    m = bpy.data.materials.new("GAL_FLOOR_MAT")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.42, 0.43, 0.45, 1)
    b.inputs["Roughness"].default_value = 0.9
    floor.data.materials.append(m)

    w = bpy.data.worlds.get("GAL_WORLD") or bpy.data.worlds.new("GAL_WORLD")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.62, 0.70, 0.82, 1)
    bg.inputs["Strength"].default_value = 0.9
    bpy.context.scene.world = w

    sun = bpy.data.lights.new("GAL_SUN", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(6)
    so = bpy.data.objects.new("GAL_SUN", sun)
    so.rotation_euler = (math.radians(52), math.radians(8), math.radians(-35))
    bpy.context.scene.collection.objects.link(so)

    cam = bpy.data.cameras.new("GAL_CAM")
    cam.lens = 50
    co = bpy.data.objects.new("GAL_CAM", cam)
    bpy.context.scene.collection.objects.link(co)
    fov = 2 * math.atan(18.0 / cam.lens)
    dist = r / math.sin(fov / 2) * 1.12
    d = Vector((0.75, -1.0, 0.55)).normalized()
    co.location = center + d * dist
    co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
    cam.clip_start, cam.clip_end = max(0.01, r * 0.02), dist * 6 + r * 20
    bpy.context.scene.camera = co


def main(argv=None) -> int:
    if bpy is None:
        print("props_gallery.py harus dijalankan di dalam Blender", file=sys.stderr)
        return 2
    argv = sys.argv[sys.argv.index("--") + 1:] if argv is None and "--" in sys.argv else (argv or [])
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)

    from engine_bpy import config as cfg
    from engine_bpy.asset_restyle import load_prop_skill, count_tris

    src, out = Path(a.dir), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    attr = {}
    if (src / "ATTRIBUTION.json").exists():
        attr = json.loads((src / "ATTRIBUTION.json").read_text(encoding="utf-8"))
    files = sorted(src.glob("*.glb"))
    if a.limit:
        files = files[:a.limit]
    if not files:
        print(f"[ERR] tidak ada .glb di {src}", file=sys.stderr)
        return 3

    failed = 0
    for f in files:
        name = f.stem
        style = (attr.get(name) or {}).get("style", "skill")
        report = {"name": name, "style": style}
        try:
            _reset_scene()
            profile = dataclasses.replace(cfg.DEFAULT_PROFILE, width=a.size, height=a.size, enable_bloom_glow=False)
            cfg.configure_hybrid_scene(profile, samples_override=a.samples)
            root = load_prop_skill(str(f), name_prefix="G", style=style)
            bpy.context.view_layer.update()
            lo, hi = _bounds(root)
            report.update(_stats(root))
            report["tris_render"] = count_tris(root, evaluated=True)
            report["size_xyz"] = [round(v, 3) for v in (hi - lo)]
            if report.get("actions"):
                # beranimasi: tampilkan di tengah rentang aksi, bukan pose diam, dan pastikan deformasi tidak meledak
                from engine_bpy.asset_restyle import play_prop_animation

                played = None
                for hint in ("walk", "run", "gallop", "idle"):  # contoh pemakaian play_prop_animation; hasilnya terlihat di sheet
                    if any(hint in n.lower() for n in bpy.data.actions.keys()):
                        played = play_prop_animation(root, hint, frame_start=1)
                        break
                report["played"] = played
                mid = int((report["anim_range"][0] + report["anim_range"][1]) // 2) + 1
                bpy.context.scene.frame_set(mid)
                bpy.context.view_layer.update()
                lo2, hi2 = _bounds(root, evaluated=True)
                report["anim_frame"] = mid
                report["rest_size"] = [round(v, 3) for v in (hi - lo)]
                report["anim_size"] = [round(v, 3) for v in (hi2 - lo2)]
                report["tris_render"] = count_tris(root, evaluated=True)
                lo, hi = lo2, hi2
            _stage(lo, hi, a.size)
            sc = bpy.context.scene
            sc.render.filepath = str(out / f"{name}.jpg")
            bpy.ops.render.render(write_still=True)
            report["ok"] = True
        except Exception as exc:  # satu aset rusak tidak boleh menggagalkan semuanya
            failed += 1
            report.update({"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            print(f"[ERR] {name}: {exc}", file=sys.stderr)
        (out / f"{name}.txt").write_text(json.dumps(report, ensure_ascii=False) + "\n", encoding="utf-8")
        print("[GALLERY]", json.dumps(report, ensure_ascii=False))
    print(f"gallery: {len(files) - failed}/{len(files)} ok")
    return 0 if failed < len(files) else 1


if __name__ == "__main__":
    sys.exit(main())
