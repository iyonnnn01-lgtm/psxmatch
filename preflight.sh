#!/usr/bin/env bash
# Run in project folder BEFORE pushing to GitHub Actions. Fails on anything that would ruin the render.
set -uo pipefail
bad=0; no() { echo "FAIL: $*"; bad=1; }; ok() { echo "ok:   $*"; }

python3 audit_episode.py . && ok "audit_episode.py passed" || no "audit_episode.py failed"

for f in src/story.py src/world.py src/cast.py engine_bpy/render_worker.py ci/plan.py ci/install_blender.sh ci/install_mpfb.sh ci/encode_chunk.sh ci/stitch.sh; do
  [ -f "$f" ] && ok "$f" || no "missing $f"
done

[ -f captions.py ] && [ -s work/words.json ] && ok "captions: captions.py + work/words.json" || no "captions missing (captions.py or work/words.json)"

TOTAL=$(python3 -c 'import re,pathlib; m=re.search(r"TOTAL\s*=\s*(\d+)", pathlib.Path("src/story.py").read_text()); print(m.group(1) if m else 0)')
if [ -f mix_final.wav ]; then
  D=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 mix_final.wav)
  python3 -c "import sys; sys.exit(0 if abs(float('$D') - float('$TOTAL')/30.0) <= 1.0 else 1)" \
    && ok "mix_final.wav (${D}s) matches TOTAL=$TOTAL frames" \
    || no "mix_final.wav (${D}s) does NOT match TOTAL=$TOTAL frames"
else
  no "mix_final.wav missing (run python3 audio/mix.py)"
fi

[ -s audio/cues.json ] && ok "audio/cues.json" || no "audio/cues.json missing"
[ -s audio/score.json ] && ok "audio/score.json" || no "audio/score.json missing"

exit "$bad"
