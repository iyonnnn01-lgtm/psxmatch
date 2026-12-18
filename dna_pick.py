#!/usr/bin/env python3
"""Pick a fresh, non-repeating PSX Video DNA for each new video slug (Pustaka PSX)."""
import argparse, hashlib, json
from pathlib import Path

MOODS = [
    "suburb_noon", "stormy_dusk", "neon_alley", "desert_heat",
    "foggy_harbor", "fluorescent_lab", "misty_jungle", "industrial_amber",
    "snowy_pine", "golden_arcade", "concrete_subway", "midnight_highway", "underwater_teal",
]
ERAS = [
    "ps1_1998_crisp", "ps1_fog_mystery", "psx_arcade_2000",
    "early_indie_day", "vhs_docu_retro", "noir_stark_psx",
]
CAM_GRAMMARS = [
    "handheld_detective", "snappy_comedy", "cinematic_creep",
    "docu_steady", "high_stakes_push", "retro_cutscene",
]
CAPTION_STYLES = [
    "psx-amber", "psx-cyan", "psx-yellow",
    "psx-white-crt", "psx-lime-hud", "psx-red-alert",
]
AUDIO_PACKS = [
    "quirky_heist", "tense_mystery", "upbeat_explainer",
    "dark_industrial", "retro_adventure", "deadpan_comedy",
]
OUTFIT_PALETTES = [
    "cobalt_ochre", "crimson_slate", "teal_khaki", "forest_denim",
    "plum_charcoal", "mustard_olive", "coral_navy", "sky_brown",
    "cream_burgundy", "rust_denim", "mint_graphite", "indigo_sand",
    "amber_black", "sage_espresso", "magenta_navy", "steel_orange",
]

HISTORY_FILE = Path.home() / ".psxmatch_history.json"


def load_history():
    try:
        if HISTORY_FILE.exists():
            return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return []


def pick_non_repeating(options, seed_int, recent_values):
    start = seed_int % len(options)
    for offset in range(len(options)):
        cand = options[(start + offset) % len(options)]
        if cand not in recent_values:
            return cand
    return options[start]


def build_dna(slug: str, overrides: dict):
    h = int(hashlib.sha256(slug.encode("utf-8")).hexdigest()[:12], 16)
    hist = load_history()[-3:]

    dna = {
        "slug": slug,
        "seed": h & 0xFFFFFFFF,
        "mood": overrides.get("mood") or pick_non_repeating(MOODS, h, {x.get("mood") for x in hist}),
        "era": overrides.get("era") or pick_non_repeating(ERAS, h >> 4, {x.get("era") for x in hist}),
        "camGrammar": overrides.get("cam") or pick_non_repeating(CAM_GRAMMARS, h >> 8, {x.get("camGrammar") for x in hist}),
        "captionStyle": overrides.get("caption") or pick_non_repeating(CAPTION_STYLES, h >> 12, {x.get("captionStyle") for x in hist}),
        "audioPack": overrides.get("audio") or pick_non_repeating(AUDIO_PACKS, h >> 16, {x.get("audioPack") for x in hist}),
        "leadPalette": overrides.get("palette") or pick_non_repeating(OUTFIT_PALETTES, h >> 20, {x.get("leadPalette") for x in hist}),
    }

    try:
        full_hist = load_history()
        full_hist = [x for x in full_hist if x.get("slug") != slug]
        full_hist.append(dna)
        HISTORY_FILE.write_text(json.dumps(full_hist[-12:], indent=2), encoding="utf-8")
    except Exception:
        pass

    return dna


def main():
    p = argparse.ArgumentParser(description="Pick a non-repeating PSX Video DNA from Pustaka PSX.")
    p.add_argument("slug", help="Unique video slug (folder name)")
    p.add_argument("--out", default="work/DNA.json")
    p.add_argument("--mood")
    p.add_argument("--era")
    p.add_argument("--cam")
    p.add_argument("--caption")
    p.add_argument("--audio")
    p.add_argument("--palette")
    args = p.parse_args()

    dna = build_dna(args.slug, vars(args))
    out_p = Path(args.out)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(dna, indent=2) + "\n", encoding="utf-8")
    print(f"Video DNA -> {out_p}: mood={dna['mood']} era={dna['era']} cam={dna['camGrammar']} caption={dna['captionStyle']} audio={dna['audioPack']} palette={dna['leadPalette']}")


if __name__ == "__main__":
    main()
