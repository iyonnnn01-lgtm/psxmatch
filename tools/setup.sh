#!/usr/bin/env bash
# Create a new psxmatch Blender CPU project (ZERO templates — powered by Pustaka PSX):
#   bash tools/setup.sh ~/shorts/<slug>
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:?project dir}"
SLUG="$(basename "$P" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"

mkdir -p "$P/src" "$P/engine_bpy" "$P/props" "$P/work" "$P/stills" "$P/out" "$P/frames" "$P/music" "$P/fonts" "$P/audio" "$P/.github/workflows" "$P/ci"

# 1. Copy Blender CPU Hybrid 3D engine
cp "$KIT"/engine_bpy/*.py "$P/engine_bpy/"

# 2. Pick unique non-repeating Video DNA (work/DNA.json) from Pustaka PSX
python3 "$KIT/tools/dna_pick.py" "$SLUG" --out "$P/work/DNA.json"

# 3. Create minimal empty typed Python stubs (ZERO copied template story/sets!)
cat > "$P/src/slug.py" <<EOF
"""Video slug -> unique Pustaka PSX variety seed."""
STORY_SLUG = "$SLUG"
EOF

cat > "$P/src/cast.py" <<'EOF'
"""Story cast definitions — compose freshly for THIS video using engine_bpy.psx_library.pick_cast_outfit."""
from pathlib import Path
from engine_bpy.rig_lowpoly import build_lowpoly_character
from engine_bpy.psx_library import pick_cast_outfit
from src.slug import STORY_SLUG

STORY_UNWRITTEN = True


def build_cast(project_dir: Path) -> dict:
    # Example (replace for your story & remove STORY_UNWRITTEN = True):
    # hero_spec = pick_cast_outfit(STORY_SLUG, 0, char_id="hero", tier="hero")
    # return {"hero": build_lowpoly_character(hero_spec, location=(0, 0, 0))}
    return {}
EOF

cat > "$P/src/story.py" <<'EOF'
"""Story timeline, SEMI ONE TAKE legs/shots & Multi-Mode visual specs."""
STORY_UNWRITTEN = True
FPS = 30
TOTAL = 0
SHOTS = []   # ZERO HARD CUTS: Every shot after #1 MUST include "link": "continuous"|"trigger"|"whip"|"sky"|"zoom_through"|"impact_glitch"
EOF

cat > "$P/src/world.py" <<'EOF'
"""Story 3D world — build unique Hybrid 3-Tier locations + Fake Volumetric Lighting from Pustaka PSX."""
from pathlib import Path
from engine_bpy.lighting_volumetric import apply_psx_mood
from engine_bpy.psx_library import load_dna
from src.cast import build_cast


def build_world(project_dir: Path, story) -> dict:
    dna = load_dna(project_dir)
    apply_psx_mood(dna.get("mood", "stormy_dusk"), enable_world_haze=(dna.get("mood") == "underwater_teal"))
    cast = build_cast(project_dir)
    return {"dna": dna, "cast": cast}


def on_frame(frame: int, scene) -> None:
    pass
EOF

# 4. Copy props, tools, audio synthesizer, fonts, & GitHub Actions CI
cp "$KIT"/props/*.glb "$P/props/" 2>/dev/null || true
mkdir -p "$P/tools" "$P/props/characters"
cp "$KIT"/tools/audit_episode.py "$KIT"/tools/dna_pick.py "$KIT"/tools/psx_assets.py "$KIT"/tools/fetch_cc0_library.py "$KIT"/tools/captions.py "$P/"
cp "$KIT"/tools/fetch_cc0_library.py "$P/tools/fetch_cc0_library.py"
# sync-manifest memanggil fetch_hf_assets untuk item {"source": ...} (mis. karakter Quaternius)
cp "$KIT"/tools/fetch_hf_assets.py "$P/tools/fetch_hf_assets.py"
cp "$KIT"/tools/fetch_rocketbox.py "$P/tools/fetch_rocketbox.py"
cp "$KIT"/tools/fetch_rocketbox.py "$P/fetch_rocketbox.py"
mkdir -p "$P/props/animations"
cp "$KIT"/tools/timing.py "$KIT"/tools/acts.py "$KIT"/tools/shots.py "$KIT"/tools/sheet.py "$KIT"/tools/fillcheck.py "$P/"
cp "$KIT"/tools/motion_check.py "$KIT"/tools/shimmer.py "$KIT"/tools/gate.py "$KIT"/tools/camera_measure.py "$KIT"/tools/camera_compare.py "$KIT"/tools/cuts.py "$KIT"/tools/measure_shorts.py "$KIT"/tools/finish.sh "$KIT"/tools/preflight.sh "$KIT"/tools/local_check.sh "$KIT"/tools/pose_check.py "$P/"
cp "$KIT"/tools/fonts/* "$P/fonts/"
cp "$KIT"/audio/*.py "$P/audio/"
command -v fluidsynth >/dev/null && [ -f /usr/share/sounds/sf2/FluidR3_GM.sf2 ] || echo "NOTE: for good music run: apt-get install -y fluidsynth fluid-soundfont-gm  (otherwise audio/mix.py uses the plain synth)"
cp "$KIT"/ci/plan.py "$KIT"/ci/install_blender.sh "$KIT"/ci/install_mpfb.sh "$KIT"/ci/encode_chunk.sh "$KIT"/ci/stitch.sh "$KIT"/ci/needs_assets.py "$P/ci/"
cp "$KIT"/ci/render.yml "$KIT"/ci/support.yml "$KIT"/ci/publish.yml "$KIT"/ci/psx_assets.yml "$KIT"/ci/ci_guard.yml "$P/.github/workflows/"
mkdir -p "$P/.claude"; cp "$KIT"/.claude/settings.json "$P/.claude/settings.json"
cp "$KIT"/CLAUDE.md "$P/CLAUDE.md"
[ -f "$P/.gitignore" ] || cp "$KIT"/ci/gitignore.txt "$P/.gitignore"

echo "ready (psxmatch v35 Smooth Hybrid PSX + Real Humanoid Blender Engine, ZERO templates): $P"
cat > "$P/work/assets.json" <<EOF
{
  "slug": "$SLUG",
  "rocketbox_characters": [
    {"id": "hero", "role": "casual_man"},
    {"id": "agent", "role": "fbi"},
    {"id": "cop", "role": "police"}
  ],
  "rocketbox_animations": ["idle", "walk", "talk", "sit"],
  "characters": [],
  "props": [
    {"id": "police_car", "query": "police"},
    {"id": "sedan", "query": "sedan"},
    {"id": "workbench", "query": "workbench"}
  ]
}
EOF
echo "Video DNA -> $P/work/DNA.json | CC0 Manifest -> $P/work/assets.json"
