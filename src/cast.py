"""Pemeran video penjelasan bergaya kartun: pemandu, 3 pekerja, mandor, dan 3 pekerja tambahan."""
from pathlib import Path
from engine_bpy.toon_char import build_toon_character

CAST = {
    "guide": dict(outfit="guide", head="band", style="swoop", hair="#4a2c18", accent="#e0453a", cloth="#2fa39a", skin="#c98a5e"),
    "w1": dict(outfit="worker", head="cap", accent="#2f7fd1", skin="#a86b43"),
    "w2": dict(outfit="worker", head="short", style="swoop", hair="#5a3a22", accent="#e8803a", skin="#d99a6c"),
    "w3": dict(outfit="worker", head="band", style="puff", hair="#241712", accent="#4f9e4a", skin="#b87a50"),
    "boss": dict(outfit="boss", head="nemes", accent="#1f5fbf", skin="#c98a5e"),
    "x1": dict(outfit="worker", head="short", style="puff", hair="#2c1b10", accent="#c0473b", skin="#b87a50"),
    "x2": dict(outfit="worker", head="cap", accent="#8a5cc2", skin="#d99a6c"),
    "x3": dict(outfit="worker", head="band", style="crop", hair="#4a2c18", accent="#2f7fd1", skin="#a86b43"),
}


def build_cast(project_dir: Path) -> dict:
    # semua dibangun di origin; pose_kit yang menaruh di posisinya
    return {cid: build_toon_character(cid, **spec) for cid, spec in CAST.items()}
