"""Pemeran: Budi (pembuat pemanggang) dan tiga teman, berpakaian santai masa kini."""
from pathlib import Path
from engine_bpy.toon_char import build_toon_character

CAST = {
    "budi": dict(outfit="casual", head="ballcap", skin="#c98a5e", accent="#e8483c", cloth="#20a296", pants="#3b5b8c",
                 apron="#f29a35"),
    "f1": dict(outfit="casual", head="short", style="swoop", hair="#2c1b10", skin="#a86b43", accent="#ffffff",
               cloth="#f0c23c", pants="#4a4a55", shoes="#2f2c33"),
    "f2": dict(outfit="casual", head="ballcap", hair="#241712", skin="#d99a6c", accent="#2f7fd1", cloth="#9b63c6",
               pants="#35503c"),
    "f3": dict(outfit="casual", head="short", style="puff", hair="#4a2c18", skin="#b87a50", accent="#ffe1a8",
               cloth="#e05a4a", pants="#45546b", shoes="#3b2a1c"),
}


def build_cast(project_dir: Path) -> dict:
    return {cid: build_toon_character(cid, **spec) for cid, spec in CAST.items()}
