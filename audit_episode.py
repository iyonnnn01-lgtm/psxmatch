#!/usr/bin/env python3
"""Pre-render Quality, Style, Anti-Gore & Strict ZERO-HARDCUT SEMI ONE TAKE Audit Gate (psxmatch v35)."""

import argparse
import importlib.util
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
VALID_LINKS = {"continuous", "trigger", "whip", "sky", "zoom_through", "impact_glitch"}

BANNED_PATTERNS = [
    (r'mode\s*["\']?\s*[:=]\s*["\']SPLIT["\']|["\']SPLIT["\']', "Banned [MODE: SPLIT] detected. Removed permanently — use motivated SEMI ONE TAKE transitions."),
    (r"hard_cut_after\s*=\s*True", "Camera Policy Violation: Bare hard cuts (`hard_cut_after=True`) are BANNED in v35! Use a motivated SEMI ONE TAKE trigger (`add_trigger_wipe_link`, `add_whip_pan_link`, `add_sky_morph_link`, `add_zoom_through_link`, or `add_impact_glitch_link`)."),
    (r'["\']link["\']\s*:\s*["\'](hard_?cut|cut|jump_?cut)["\']', "Camera Policy Violation: Unmotivated hard cut link detected! Every transition MUST use a trigger: continuous | trigger | whip | sky | zoom_through | impact_glitch."),
    (r"is_organic_body\s*=\s*True", "Anti-Gore Violation: [MODE: CUTAWAY] must NEVER slice human or animal bodies."),
    (r"use_freestyle\s*=\s*True", "Style Violation: Freestyle ink outlines must stay OFF for Clean Indie-Hybrid PSX."),
    (r"STORY_UNWRITTEN\s*=\s*True", "Project is still an unwritten stub (STORY_UNWRITTEN = True). Author unique story & cast from Pustaka PSX (ZERO templates)."),
    (r"\bTHREE\.WebGLRenderer\b|\bplaywright\b", "Legacy Three.js/Playwright code detected inside Blender CPU project."),
    (r"mini-characters|character-male-|character-female-|chibi", "Style Violation: Mini/chibi characters are banned. Use Microsoft Rocketbox / MPFB2 realistic 1:7.8 humans."),
]


def _load_story_module(story_p: Path):
    """Import src/story.py the way the render worker does: project root on sys.path,
    so `from src.slug import ...` and sibling imports (`import world`) both resolve."""
    project_root = str(story_p.parent.parent.resolve())
    src_dir = str(story_p.parent.resolve())
    added = [d for d in (project_root, src_dir) if d not in sys.path]
    sys.path[:0] = added
    try:
        spec = importlib.util.spec_from_file_location("_audit_story", str(story_p))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for d in added:
            if d in sys.path:
                sys.path.remove(d)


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

    # 2. Validate TOTAL, >=6 places per 60s, visual modes, AND strict zero-hardcut SEMI ONE TAKE links!
    story_p = src / "story.py"
    if story_p.exists():
        try:
            mod = _load_story_module(story_p)
            total = int(getattr(mod, "TOTAL", 0) or 0)
            shots = getattr(mod, "SHOTS", []) or []
        except Exception as exc:
            errors.append(f"Failed importing src/story.py: {exc}")
            total, shots = 0, []
            story_import_failed = True
        else:
            story_import_failed = False

        if story_import_failed:
            pass  # already reported; a second "TOTAL must be > 0" would only be noise
        elif total <= 0 and not allow_unwritten:
            errors.append("src/story.py: TOTAL must be > 0 frames.")
        elif total > 0:
            places = {str(s.get("place", "")).strip() for s in shots if isinstance(s, dict) and s.get("place")}
            need = max(1, math.ceil((total / 30.0) / 10.0 - 1e-9))
            if len(places) < need:
                errors.append(f"src/story.py: only {len(places)} named place(s) found, need >= {need} (1 per 10 s: 60 s = 6).")

            prev_place = None
            for idx, s in enumerate(shots, 1):
                if not isinstance(s, dict):
                    continue
                place = str(s.get("place", "")).strip()
                link = s.get("link")
                modes = s.get("modes") or ([s["mode"]] if "mode" in s else [])
                for m in modes:
                    if m not in VALID_MODES:
                        errors.append(f"src/story.py shot {idx}: invalid mode '{m}'.")

                if idx > 1:
                    if not link:
                        errors.append(
                            f"src/story.py shot {idx} ({place}): missing motivated SEMI ONE TAKE 'link'! "
                            f"Bare hard cuts are banned — set link to one of: {sorted(VALID_LINKS)}."
                        )
                    elif link not in VALID_LINKS:
                        errors.append(
                            f"src/story.py shot {idx} ({place}): invalid link '{link}'. "
                            f"Allowed motivated links: {sorted(VALID_LINKS)}."
                        )
                    elif place and prev_place and place != prev_place and link == "continuous":
                        errors.append(
                            f"src/story.py shot {idx} ({prev_place} -> {place}): changing location requires a motivated "
                            f"transition trigger ('trigger', 'whip', 'sky', 'zoom_through', or 'impact_glitch'), not 'continuous'."
                        )
                prev_place = place

    # 2b. Gag density (warning only): target 8-10 visual gags per 60 s (tools/gag_density.py)
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import gag_density
        gd = gag_density.measure(project_dir)
        if gd["seconds"] >= 20 and gd["per60"] < 8:
            warnings.append(f"Gag density {gd['per60']}/60 s (< 8): add visual gags / comedic acts / trigger links (python3 tools/gag_density.py {project_dir}).")
    except Exception as exc:  # never block the audit because of the counter
        warnings.append(f"gag_density could not run: {exc}")

    # 2c. Video penjelasan (docs/explainer.md): overlay harus tajam dan tiap langkah berjudul
    world_p = src / "world.py"
    if world_p.exists():
        wtxt = world_p.read_text(encoding="utf-8")
        if "explainer_kit" in wtxt:
            if "crisp_camera" not in wtxt:
                warnings.append("src/world.py uses explainer_kit but never calls crisp_camera(cam): overlays will be blurred by DOF.")
            if "spawn_step_title" not in wtxt:
                warnings.append("src/world.py uses explainer_kit without spawn_step_title: explainer videos need a title per step.")

    # 3. Check work/DNA.json & work/assets.json
    dna_p = project_dir / "work/DNA.json"
    if not dna_p.exists():
        warnings.append("work/DNA.json missing — run `python3 tools/dna_pick.py <slug> --out work/DNA.json`.")
    else:
        try:
            dna = json.loads(dna_p.read_text(encoding="utf-8"))
            for k in ("mood", "era", "captionStyle", "camGrammar", "audioPack"):
                if k not in dna:
                    warnings.append(f"work/DNA.json missing key '{k}'.")
        except Exception as exc:
            errors.append(f"Invalid work/DNA.json: {exc}")

    assets_p = project_dir / "work/assets.json"
    if assets_p.exists():
        atxt = assets_p.read_text(encoding="utf-8")
        if re.search(r"mini-characters|character-male-|character-female-|chibi", atxt, re.I):
            errors.append("work/assets.json: Mini/chibi characters are banned. Use Microsoft Rocketbox / MPFB2 realistic 1:7.8 humans.")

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
    p = argparse.ArgumentParser(description="psxmatch v35 pre-render quality, style & ZERO-HARDCUT audit")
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
    print(f"[AUDIT PASSED] {args.project} complies with psxmatch v35 Clean Indie-Hybrid + ZERO-HARDCUT SEMI ONE TAKE standards.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
