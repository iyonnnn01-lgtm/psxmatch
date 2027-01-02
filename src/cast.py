"""Pemeran: satu petani (Quaternius, CC0) dengan caping."""
from pathlib import Path

from engine_bpy.cerah_char import build_character

CHARACTER = "animatedmen__Smooth_Male_Casual"


def build_cast(project_dir: Path) -> dict:
    return {"petani": build_character(Path(project_dir) / "props" / f"{CHARACTER}.glb", "petani",
                                      height=1.72, hat="caping", hat_color="#d9ad55", skin="#c98a58",
                                      hair="#241710", shirt="#e4742c", pants="#31527e", shoes="#6b4428",
                                      socks="#31527e")}
