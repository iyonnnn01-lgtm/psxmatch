"""Headless Blender CPU Worker — renders exact stills, castsheet, fast anim_preview, or full HD chunks.

Modes:
  --mode story        : Full HD 1080x1920 JPEG frames (stills or 20-chunk final render)
  --mode castsheet    : Front + 3/4 turnaround stills of every 3D Hero & NPC for Claude QA
  --mode anim_preview : Fast 480x854 (15 fps, step=2, 8 samples) motion preview + contact strip for Claude QA
"""

import argparse
import importlib.util
import math
import sys
from pathlib import Path
from typing import List

try:
    import bpy
except ImportError:
    bpy = None


def parse_frame_spec(spec: str, total_frames: int, step: int = 1) -> List[int]:
    frames = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo, hi = part.split("-", 1)
            for f in range(int(lo), int(hi) + 1, max(1, step)):
                if 0 <= f < total_frames:
                    frames.append(f)
        else:
            f = int(part)
            if 0 <= f < total_frames:
                frames.append(f)
    return sorted(set(frames))


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    p = argparse.ArgumentParser(description="psxmatch v35 Blender CPU renderer")
    p.add_argument("--project", default=".", help="Project root containing src/story.py & src/world.py")
    p.add_argument("--out", default="frames", help="Output directory for f%04d.jpg")
    p.add_argument("--frames", default="", help="Comma-separated frames or a-b ranges")
    p.add_argument("--samples", type=int, default=24, help="Cycles CPU samples (Smooth Hybrid PSX)")
    p.add_argument("--step", type=int, default=1, help="Frame step (e.g. 2 for 15fps anim_preview)")
    p.add_argument("--mode", default="story", choices=["story", "castsheet", "anim_preview"])
    return p.parse_args(argv)


def _load_mod(mod_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    if bpy is None:
        raise RuntimeError("render_worker.py must be executed via `blender --background --python ...`")

    args = parse_args()
    proj = Path(args.project).resolve()
    if str(proj) not in sys.path:
        sys.path.insert(0, str(proj))

    from engine_bpy.config import configure_hybrid_scene, RenderProfile
    from engine_bpy.lighting_volumetric import apply_psx_mood
    from engine_bpy.onetake_cam import create_narrative_camera

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)

    if args.mode == "anim_preview":
        # Fast 480x854 Cycles CPU motion preview so Claude & user can verify animation feel in ~1-2 min!
        configure_hybrid_scene(RenderProfile(width=480, height=854, samples=min(10, args.samples)))
    else:
        configure_hybrid_scene(RenderProfile(samples=args.samples))

    if args.mode == "castsheet":
        cast_mod = _load_mod("proj_cast", proj / "src/cast.py")
        apply_psx_mood("fluorescent_lab", enable_world_haze=False)
        rigs = cast_mod.build_cast(proj)
        cam, tgt = create_narrative_camera(location=(0.0, -3.2, 1.15), target=(0.0, 0.0, 1.05), lens_mm=50.0)
        scene = bpy.context.scene
        idx = 0
        for cid, rig in rigs.items():
            arm = rig["armature"]
            for other_id, other_rig in rigs.items():
                vis = (other_id == cid)
                other_rig["armature"].hide_render = not vis
                for part in other_rig.get("parts", []):
                    part.hide_render = not vis
            # Do NOT move/rotate the armature: the body mesh is parented with a parent-inverse + Armature
            # modifier, so transforming the armature after build double-transforms the skin (torso/head detach).
            # Orbit the camera around the character's build location instead.
            # Frame from the real mesh bounds (the armature origin is not always at the feet).
            from mathutils import Vector
            bpy.context.view_layer.update()
            pts = [o.matrix_world @ Vector(c) for o in rig.get("parts", []) if o.type == "MESH" for c in o.bound_box]
            if pts:
                z_lo = min(p.z for p in pts); z_hi = max(p.z for p in pts)
                cx = (min(p.x for p in pts) + max(p.x for p in pts)) / 2.0
                cy = (min(p.y for p in pts) + max(p.y for p in pts)) / 2.0
                from mathutils import Vector as _V
                base = _V((cx, cy, z_lo))
                h_char = max(1.0, z_hi - z_lo)
            else:
                base = arm.matrix_world.translation.copy(); h_char = 1.76
            dist = max(3.2, h_char * 1.9)
            tgt.location = (base.x, base.y, base.z + h_char * 0.5)
            for yaw in (0.0, 38.0):
                a = yaw * 3.14159265 / 180.0
                cam.location = (base.x + dist * math.sin(a), base.y - dist * math.cos(a), base.z + h_char * 0.55)
                scene.frame_set(1)
                scene.render.filepath = str(out_dir / f"f{idx:04d}.jpg")
                bpy.ops.render.render(write_still=True)
                idx += 1
        print(f"castsheet rendered {idx} stills -> {out_dir}")
        return 0

    story_mod = _load_mod("proj_story", proj / "src/story.py")
    world_mod = _load_mod("proj_world", proj / "src/world.py")

    total = int(getattr(story_mod, "TOTAL", 0))
    if total <= 0:
        raise RuntimeError("src/story.py TOTAL must be > 0 before rendering.")

    world_mod.build_world(project_dir=proj, story=story_mod)

    step = max(1, args.step if args.mode != "anim_preview" else max(2, args.step))
    frame_list = parse_frame_spec(args.frames, total, step=step) if args.frames else list(range(0, total, step))
    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = max(0, total - 1)

    for seq_i, f in enumerate(frame_list):
        scene.frame_set(f)
        if hasattr(world_mod, "on_frame"):
            world_mod.on_frame(f, scene)
        fname = f"p{seq_i:04d}.jpg" if args.mode == "anim_preview" else f"f{f:04d}.jpg"
        scene.render.filepath = str(out_dir / fname)
        bpy.ops.render.render(write_still=True)

    print(f"rendered {len(frame_list)} frame(s) ({args.mode}) -> {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
