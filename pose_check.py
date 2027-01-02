#!/usr/bin/env python3
"""Periksa gerak pemeran sebelum render penuh.

    blender --background --python pose_check.py -- --project .          (atau: python pose_check.py --project .)

Untuk tiap armature pemeran yang terlihat:
  CUT    frame saat kepala/pinggul berada di 10% tepi kiri/kanan atau di luar layar
  HIGH   frame saat tangan setinggi bahu atau lebih (harus sedikit dan selalu ada alasannya)
  JERK   frame saat tangan menyentak (> --jerk meter dalam satu langkah, relatif pinggul)
  SLIDE  frame saat badan berjalan tetapi TIDAK ADA telapak yang diam (kaki meluncur)
  FREEZE rentang > 1,5 dtk saat karakter terlihat tetapi tidak bergerak sama sekali
Frame di tengah transisi kamera (whip/sky) boleh diabaikan.
"""
import argparse
import importlib.util
import pathlib
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def runs(frames, step):
    out = []
    for f in frames:
        if out and f - out[-1][1] <= step:
            out[-1][1] = f
        else:
            out.append([f, f])
    return ", ".join(f"{a}-{b}" if a != b else str(a) for a, b in out) or "-"


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default=".")
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--jerk", type=float, default=0.2)
    a = ap.parse_args(argv)
    proj = pathlib.Path(a.project).resolve()
    sys.path.insert(0, str(proj))
    from engine_bpy.config import configure_hybrid_scene, RenderProfile

    bpy.ops.wm.read_factory_settings(use_empty=True)
    configure_hybrid_scene(RenderProfile())
    story = load("proj_story", proj / "src/story.py")
    load("proj_world", proj / "src/world.py").build_world(project_dir=proj, story=story)
    sc = bpy.context.scene
    need = ("head", "pelvis", "hand_L", "hand_R", "upper_arm_L", "upper_arm_R")
    rigs = [o for o in sc.objects if o.type == "ARMATURE" and all(b in o.pose.bones for b in need)]
    if not rigs:
        print("pose_check: tidak ada armature dengan nama tulang pose_kit/toon_char")
        return 0
    res = {o.name: {"CUT": [], "HIGH": [], "JERK": [], "SLIDE": [], "STILL": [], "prev": None, "last": None}
           for o in rigs}
    watch = [b for b in ("head", "pelvis", "hand_L", "hand_R", "foot_L", "foot_R")]
    for f in range(0, int(story.TOTAL), a.step):
        sc.frame_set(f)
        cam = sc.camera
        for arm in rigs:
            meshes = [c for c in arm.children if c.type == "MESH"]
            r = res[arm.name]
            if meshes and all(c.hide_render for c in meshes):
                r["prev"] = r["last"] = None
                continue
            mw = arm.matrix_world
            now = {b: mw @ arm.pose.bones[b].head for b in watch if b in arm.pose.bones}
            turn = (mw @ arm.pose.bones["head"].matrix).to_quaternion()
            root = arm.location.copy()
            if r["last"]:
                old, old_turn, old_root = r["last"]
                v = (root - old_root).length / a.step
                feet = [(now[b] - old[b]).xy.length / a.step for b in ("foot_L", "foot_R") if b in now]
                if feet and 0.006 < v < 0.12 and min(feet) > 0.35 * v:
                    r["SLIDE"].append(f)
                q = world_to_camera_view(sc, cam, now["pelvis"])
                if (q.z > 0 and 0 < q.x < 1 and max((now[b] - old[b]).length for b in now) / a.step < 0.0025
                        and old_turn.rotation_difference(turn).angle / a.step < 0.01):
                    r["STILL"].append(f)
            r["last"] = (now, turn, root)
            pt = {b: mw @ arm.pose.bones[b].head for b in need}
            scr = {b: world_to_camera_view(sc, cam, v) for b, v in pt.items()}
            if any(q.z > 0 and 0 < q.x < 1 and 0 < q.y < 1 for q in scr.values()):
                xs = (scr["head"].x, scr["pelvis"].x)
                if min(xs) < 0.10 or max(xs) > 0.90:
                    r["CUT"].append(f)
            if any(pt[f"hand_{s}"].z > pt[f"upper_arm_{s}"].z - 0.05 for s in "LR"):
                r["HIGH"].append(f)
            rel = {s: pt[f"hand_{s}"] - pt["pelvis"] for s in "LR"}
            prev = r["prev"]
            if prev and (pt["pelvis"] - prev[1]).length < 0.3 and max((rel[s] - prev[0][s]).length for s in "LR") > a.jerk:
                r["JERK"].append(f)
            r["prev"] = (rel, pt["pelvis"])
    for name, r in res.items():
        print(f"[{name}] tangan tinggi {len(r['HIGH']) * a.step / 30.0:.1f} dtk")
        for key in ("CUT", "HIGH", "JERK", "SLIDE"):
            print(f"  {key:6s} {runs(r[key], a.step)}")
        frozen = [x for x in runs(r["STILL"], a.step).split(", ")
                  if "-" in x[1:] and int(x.split("-")[1]) - int(x.split("-")[0]) >= 45]
        print(f"  FREEZE {', '.join(frozen) or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
