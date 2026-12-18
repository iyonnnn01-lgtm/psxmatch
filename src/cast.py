"""Self-test cast: one hero from Pustaka PSX."""
from pathlib import Path
from engine_bpy.rig_lowpoly import build_lowpoly_character
from engine_bpy.psx_library import pick_cast_outfit
from src.slug import STORY_SLUG


def build_cast(project_dir: Path) -> dict:
    spec = pick_cast_outfit(STORY_SLUG, 0, char_id="hero", tier="hero")
    return {"hero": build_lowpoly_character(spec, location=(0.0, 0.0, 0.0))}
