#!/usr/bin/env python3
"""Pre-render Quality, Style & Anti-Gore Audit Gate for psxmatch Blender CPU (v29).

Run locally OR automatically inside GitHub Actions (support.yml / render.yml) before spending render minutes.
"""

import argparse
import json
import math
import py_compile
import re
import sys
from pathlib import Path
from typing import List, Tuple

VALID_MODES = {
    "STANDARD_SCENE", "XRAY", "CUTAWAY", "THERMAL",
    "MICRO_FLOW", "HIGHLIGHT", "PERCEPTION_FX", "SCALE", "TIMELAPSE", "MOTION_BLUR",
}

BANNED_PATTERNS = [
    (r'mode\s*["\']?\s*[:=]\s*["\']SPLIT["\']|["\']SPLIT["\']', "Banned [MODE: SPLIT] detected. Removed permanently — use SEMI ONE TAKE / hard cuts."),
    (r"is_organic_body\s*=\s*True", "Anti-Gore Violation: [MODE: CUTAWAY] must NEVER slice human or animal bodies."),
    (r"use_freestyle\s*=\s*True", "Style Violation: Freestyle ink outlines must stay OFF for Hybrid Early-2000s / Indie 3D."),
    (r"STORY_UNWRITTEN\s*=\s*True", "Project is still an unwritten stub (STORY_UNWRITTEN = True). Author unique story & cast from Pustaka PSX."),
    (r"\bTHREE\.WebGLRenderer\b|\bplaywright\b", "Legacy Three.js/Playwright code detected inside Blender CPU project."),
    (r"mini-characters|character-male-|character-female-|chibi", "Style Violation: Mini/chibi characters are banned in v33. Use realistic 1:7.8 MPFB2 humans or realistic PSX human GLBs."),
]


def audit_project(project_dir: Path, allow_unwritten: bool = False) -> Tuple[List[str], List[str]]:
    errors: List[str] = []
    warnings: List[str] = []

    if not project_dir.exists():
        return [f"Project directory not found: {project_dir}"], warnings

    src = project_dir / "src"
    for req in ("story.py", "world.py", "cast.py", "slug.py"):
        if not (src / req).exists():
            errors.append(f"Missing required file: src/{req}")

    # 1. Syntax & policy check on all src/*.py
    for pf in sorted(src.glob("*.py")) if src.exists() else []:
        try:
            py_compile.compile(str(pf), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"Syntax error in src/{pf.name}: {exc}")
        code = pf.read_text(encoding="utf-8")
        for pat, msg in BANNED_PATTERNS:
            if allow_unwritten and "STORY_UNWRITTEN" in pat:
                continue
            if re.search(pat, code):
                errors.append(f"src/{pf.name}: {msg}")

    # 2. Check TOTAL frames & >=6 locations per 60s rule in src/story.py
    story_p = src / "story.py"
    if story_p.exists():
        st = story_p.read_text(encoding="utf-8")
        m_tot = re.search(r"TOTAL\s*=\s*(\d+)", st)
        total = int(m_tot.group(1)) if m_tot else 0
        if total <= 0 and not allow_unwritten:
            errors.append("src/story.py: TOTAL must be > 0 frames.")
        elif total > 0:
            places = set(re.findall(r'["\']place["\']\s*:\s*["\']([^"\']+)["\']', st))
            need = max(1, math.ceil((total / 30.0) / 10.0 - 1e-9))
            if len(places) < need:
                errors.append(f"src/story.py: only {len(places)} named place(s) found, need >= {need} (1 per 10 s: 60 s = 6).")

    # 3. Check work/DNA.json
    dna_p = project_dir / "work/DNA.json"
    if not dna_p.exists():
        warnings.append("work/DNA.json missing — run `python3 tools/dna_pick.py <slug> --out work/DNA.json` for anti-repetition variety.")
    else:
        try:
            dna = json.loads(dna_p.read_text(encoding="utf-8"))
            for k in ("mood", "era", "captionStyle", "camGrammar", "audioPack"):
                if k not in dna:
                    warnings.append(f"work/DNA.json missing key '{k}'.")
        except Exception as exc:
            errors.append(f"Invalid work/DNA.json: {exc}")

    # 3b. Block mini/chibi character references in work/assets.json
    assets_p = project_dir / "work/assets.json"
    if assets_p.exists():
        atxt = assets_p.read_text(encoding="utf-8")
        if re.search(r"mini-characters|character-male-|character-female-|chibi", atxt, re.I):
            errors.append("work/assets.json: Mini/chibi characters are banned in v33. Use MPFB2 realistic 1:7.8 humans or realistic PSX human GLBs.")

    # 4. Check work/words.json if present
    words_p = project_dir / "work/words.json"
    if words_p.exists():
        try:
            wd = json.loads(words_p.read_text(encoding="utf-8"))
            if isinstance(wd, list) and wd:
                for i, w in enumerate(wd):
                    if float(w.get("e", 0)) < float(w.get("s", 0)):
                        errors.append(f"work/words.json[{i}]: end < start for '{w.get('w')}'.")
        except Exception as exc:
            errors.append(f"Invalid work/words.json: {exc}")

    return errors, warnings


def main() -> int:
    p = argparse.ArgumentParser(description="psxmatch Blender CPU pre-render quality & style audit")
    p.add_argument("project", nargs="?", default=".", help="Project folder")
    p.add_argument("--allow-unwritten", action="store_true")
    args = p.parse_args()

    errs, warns = audit_project(Path(args.project), allow_unwritten=args.allow_unwritten)
    for w in warns:
        print(f"[AUDIT WARN] {w}")
    if errs:
        print(f"[AUDIT FAILED] {args.project} has {len(errs)} issue(s):")
        for e in errs:
            print(f"  - {e}")
        return 1
    print(f"[AUDIT PASSED] {args.project} complies with psxmatch v33 Blender CPU Hybrid standards.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
