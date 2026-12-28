"""Picture timeline reader for psxmatch v30 audio synthesizer.

Reads TOTAL, SHOTS (id, a, b, light, place/scene), and FLASH_AT directly from src/story.py
(with backwards compatibility for src/story.ts if present), so music and SFX always match
the exact frame count of the Blender animation.
"""
import importlib.util
import json
import os
import re

FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(HERE)
_STORY_PY = os.path.join(_ROOT, "src", "story.py")
_STORY_TS = os.path.join(_ROOT, "src", "story.ts")

_FALLBACK = [(1, 0, 150, "day", "intro"), (2, 150, 300, "day", "main")]


def _read_py(path):
    try:
        spec = importlib.util.spec_from_file_location("_psx_story_timeline", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        total = int(getattr(mod, "TOTAL", 0) or 0)
        flash = getattr(mod, "FLASH_AT", None)
        raw_shots = getattr(mod, "SHOTS", []) or []
        shots = []
        for idx, s in enumerate(raw_shots, 1):
            if not isinstance(s, dict):
                continue
            sid = int(s.get("id", idx))
            a = int(s.get("a", 0))
            b = int(s.get("b", total))
            light = str(s.get("light", "day"))
            scene = str(s.get("scene") or s.get("place") or f"shot_{sid}")
            shots.append((sid, a, b, light, scene))
        if total <= 0 and shots:
            total = max(b for _, _, b, _, _ in shots)
        return (total or 300), (shots or _FALLBACK), (int(flash) if isinstance(flash, (int, float)) and flash >= 0 else None)
    except Exception:
        src = open(path, encoding="utf-8").read()
        m = re.search(r"TOTAL\s*=\s*(\d+)", src)
        total = int(m.group(1)) if m else 300
        return (total or 300), _FALLBACK, None


def _read_ts(path):
    src = open(path, encoding="utf-8").read()
    m = re.search(r"export\s+const\s+TOTAL\s*=\s*(\d+)", src)
    total = int(m.group(1)) if m else 300
    fl = re.search(r"export\s+const\s+FLASH_AT\s*=\s*(\d+)", src)
    shots = []
    for s in re.finditer(r"\{\s*id:\s*(\d+)\s*,\s*a:\s*(\d+)\s*,\s*b:\s*(\d+|TOTAL)\s*,\s*light:\s*\"(\w+)\"([^}]*)\}", src):
        sc = re.search(r"scene:\s*\"([\w-]+)\"", s.group(5))
        shots.append((int(s.group(1)), int(s.group(2)), total if s.group(3) == "TOTAL" else int(s.group(3)), s.group(4), sc.group(1) if sc else f"shot {s.group(1)}"))
    return total, shots or _FALLBACK, (int(fl.group(1)) if fl else None)


def _read():
    if os.path.exists(_STORY_PY):
        return _read_py(_STORY_PY)
    if os.path.exists(_STORY_TS):
        return _read_ts(_STORY_TS)
    return 300, _FALLBACK, None


TOTAL, _SH, _FLASH_AT = _read()
if os.environ.get("AUDIO_TOTAL"):
    TOTAL = int(os.environ["AUDIO_TOTAL"])
    _SH, _FLASH_AT = [(1, 0, TOTAL, "day", "test")], None
DUR = TOTAL / FPS
fr = lambda f: f / FPS
SHOTS = {i: (a, b, light, scene) for i, a, b, light, scene in _SH}
FLASH = fr(_FLASH_AT) if _FLASH_AT is not None and _FLASH_AT < TOTAL else None


def shot_t(i):
    a, b = SHOTS[i][:2]
    return fr(a), fr(b)


def shot_at(t):
    f = t * FPS
    for i, (a, b, *_r) in SHOTS.items():
        if a <= f < b:
            return i
    return max(SHOTS)


def words(path):
    """spoken words [{"s","e",...}] from work/words.json. The toon caption file ({"style": "toon", "phrases": [...]}) is
    on-screen text, not speech, so it gives no words (no music ducking). No file: no words."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d if isinstance(d, list) else d.get("words", [])
