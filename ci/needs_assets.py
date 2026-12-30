#!/usr/bin/env python3
"""Exit 0 bila proyek memerlukan MPFB/CC0/Rocketbox, 1 bila tidak (gaya kartun tanpa aset luar)."""
import json
import pathlib
import re
import sys

src = "\n".join(p.read_text(encoding="utf-8") for p in pathlib.Path("src").glob("*.py"))
toon = "toon_kit" in src and not re.search(r"human_mpfb|rocketbox|psx_library|hybridize_hf", src)
try:
    assets = json.loads(pathlib.Path("work/assets.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    assets = {}
empty = not any(v for k, v in assets.items() if isinstance(v, (list, dict)) and not k.startswith("_"))
sys.exit(1 if toon and empty else 0)
