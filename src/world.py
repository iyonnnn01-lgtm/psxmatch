"""Self-test world."""
from pathlib import Path
from engine_bpy.lighting_volumetric import apply_psx_mood
from engine_bpy.psx_library import load_dna
from engine_bpy.onetake_cam import create_narrative_camera
from src.cast import build_cast


def build_world(project_dir: Path, story) -> dict:
    dna = load_dna(project_dir)
    apply_psx_mood(dna.get("mood", "stormy_dusk"), enable_world_haze=False)
    cast = build_cast(project_dir)
    create_narrative_camera(location=(0.0, -3.2, 1.15), target=(0.0, 0.0, 1.05), lens_mm=50.0)
    return {"dna": dna, "cast": cast}


def on_frame(frame: int, scene) -> None:
    pass
