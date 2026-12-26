"""Pemeran video penjelasan: 1 pemandu, 3 pekerja, 1 mandor (dijadikan manekin warna di world.py)."""
from pathlib import Path
from engine_bpy.rig_lowpoly import build_lowpoly_character
from engine_bpy.psx_library import pick_cast_outfit
from src.slug import STORY_SLUG

CAST = [("guide", "hero", "casual_man"), ("w1", "npc", "casual_man"), ("w2", "npc", "casual_man"),
        ("w3", "npc", "casual_man"), ("boss", "npc", "business"),
        ("x1", "npc", "casual_man"), ("x2", "npc", "casual_man"), ("x3", "npc", "casual_man")]


def build_cast(project_dir: Path) -> dict:
    # selalu bangun di origin: memindahkan rig yang dibangun jauh dari nol mendistorsi skin saat diputar; pose_kit yang menaruh.
    out = {}
    for i, (cid, tier, role) in enumerate(CAST):
        spec = pick_cast_outfit(STORY_SLUG, i, char_id=cid, tier=tier, role=role)
        out[cid] = build_lowpoly_character(spec, location=(0.0, 0.0, 0.0), rotation_z_deg=0, project_dir=project_dir)
    return out
