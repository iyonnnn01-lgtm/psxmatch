"""Claude test cast (selftest) — 2 humans via engine_bpy.psx_library.pick_cast_outfit."""
from pathlib import Path
from engine_bpy.rig_lowpoly import build_lowpoly_character
from engine_bpy.psx_library import pick_cast_outfit
from src.slug import STORY_SLUG


def build_cast(project_dir: Path) -> dict:
    hero = pick_cast_outfit(STORY_SLUG, 0, char_id="hero", tier="hero", role="casual_man")
    cop = pick_cast_outfit(STORY_SLUG, 1, char_id="cop", tier="npc", role="police")
    return {
        "hero": build_lowpoly_character(hero, location=(-0.45, 0.0, 0.0), rotation_z_deg=18, project_dir=project_dir),
        "cop": build_lowpoly_character(cop, location=(0.5, 0.15, 0.0), rotation_z_deg=-20, project_dir=project_dir),
    }
