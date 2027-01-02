#!/usr/bin/env python3
"""char_probe.py — periksa karakter ber-rig (GLB) sebelum dipakai: tulang, material, klip, dan gambar.

    blender --background --python tools/char_probe.py -- --dir props/chars --out probe

Keluaran: <out>/report.json (hierarki tulang, grup bobot, warna material, nama klip, tinggi) dan
<out>/<id>_{depan,serong,<klip>}.png. Dipakai job `char_probe` di GitHub Actions.
"""
import argparse
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Vector


def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=12)
    return ap.parse_args(argv)


def _bbox(meshes):
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        for v in me.vertices:
            p = ev.matrix_world @ v.co
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
        ev.to_mesh_clear()
    return lo, hi


def _base_color(mat):
    if not mat or not mat.use_nodes:
        return None, False
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            s = n.inputs["Base Color"]
            return [round(c, 3) for c in s.default_value[:3]], s.is_linked
    return None, False


def _render(path, lo, hi, yaw_deg):
    sc = bpy.context.scene
    cam = sc.camera
    mid = (lo + hi) / 2
    h = max(hi.z - lo.z, 1e-3)
    d = h * 2.6
    a = math.radians(yaw_deg)
    cam.location = mid + Vector((math.sin(a) * d, -math.cos(a) * d, h * 0.12))
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start, cam.data.clip_end = d * 0.01, d * 10
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def _scene(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 360, 640
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
    bg.inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(48), 0, math.radians(35))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 70
    sc.collection.objects.link(cam)
    sc.camera = cam
    return sc


def main():
    a = _args()
    os.makedirs(a.out, exist_ok=True)
    report = {}
    for path in sorted(glob.glob(os.path.join(a.dir, "*.glb"))):
        cid = os.path.splitext(os.path.basename(path))[0]
        sc = _scene(a.samples)
        bpy.ops.import_scene.gltf(filepath=path)
        arms = [o for o in sc.objects if o.type == "ARMATURE"]
        meshes = [o for o in sc.objects if o.type == "MESH" and (o.parent or o.find_armature())]
        rec = {"actions": sorted(x.name for x in bpy.data.actions), "armatures": [], "meshes": [], "materials": {}}
        for arm in arms:
            ad = arm.animation_data
            if ad:
                ad.action = None
                for t in ad.nla_tracks:
                    t.mute = True
            for pb in arm.pose.bones:
                pb.matrix_basis.identity()
            bpy.context.view_layer.update()
            m = arm.matrix_world
            rec["armatures"].append({
                "name": arm.name, "scale": [round(v, 4) for v in arm.scale],
                "rot": [round(math.degrees(v), 1) for v in arm.matrix_world.to_euler()],
                "bones": [{"n": b.name, "p": b.parent.name if b.parent else None, "def": b.use_deform,
                           "h": [round(v, 3) for v in m @ b.head_local], "t": [round(v, 3) for v in m @ b.tail_local]}
                          for b in arm.data.bones]})
        for o in meshes:
            rec["meshes"].append({"name": o.name, "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
                                  "groups": [g.name for g in o.vertex_groups],
                                  "mats": [s.material.name if s.material else None for s in o.material_slots]})
            for s in o.material_slots:
                if s.material:
                    col, tex = _base_color(s.material)
                    rec["materials"][s.material.name] = {"rgb_linear": col, "textured": tex}
        bpy.context.view_layer.update()
        lo, hi = _bbox(meshes)
        rec["bbox"] = [[round(v, 3) for v in lo], [round(v, 3) for v in hi]]
        _render(os.path.join(a.out, f"{cid}_depan.png"), lo, hi, 0)
        _render(os.path.join(a.out, f"{cid}_serong.png"), lo, hi, 40)
        for key in ("walk", "idle", "sit"):
            act = next((x for x in bpy.data.actions if key in x.name.lower()), None)
            if not act or not arms:
                continue
            arm = arms[0]
            ad = arm.animation_data or arm.animation_data_create()
            ad.action = act
            if hasattr(ad, "action_slot") and ad.action_slot is None and len(act.slots):
                ad.action_slot = act.slots[0]
            f0, f1 = act.frame_range
            sc.frame_set(int(f0 + (f1 - f0) * 0.3))
            lo2, hi2 = _bbox(meshes)
            _render(os.path.join(a.out, f"{cid}_{key}.png"), lo2, hi2, 35)
        report[cid] = rec
        print(f"[PROBE] {cid}: bones={len(rec['armatures'][0]['bones']) if rec['armatures'] else 0} "
              f"height={hi.z - lo.z:.3f} actions={len(rec['actions'])}")
    if not report:
        sys.exit("tidak ada GLB di " + a.dir)
    with open(os.path.join(a.out, "report.json"), "w") as fh:
        json.dump(report, fh, indent=1)


main()
