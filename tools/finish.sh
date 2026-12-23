#!/usr/bin/env bash
# Encode frames + mix -> out/<short-title>.mp4 (lowercase, letters, digits and hyphens), then QA.   bash finish.sh "Title Of Short"
set -e; T="${1:-short}"; mkdir -p out
SLUG=$(python3 -c 'import re,sys,unicodedata; s=unicodedata.normalize("NFKD",sys.argv[1]).encode("ascii","ignore").decode().lower(); print(re.sub(r"[^a-z0-9]+","-",s).strip("-")[:60] or "video")' "$T")
F="out/${SLUG}.mp4"
# mix_final.wav comes from audio/mix.py: already -14 LUFS / about -2 dBTP, used as-is (no second loudness change)
[ -f mix_final.wav ] || { echo "mix_final.wav missing: run python3 audio/mix.py (it needs audio/cues.json and audio/score.json for this story and builds every sound from code: docs/audio.md)"; exit 1; }
ffmpeg -v error -y -i mix_final.wav -ar 48000 -ac 2 mix.wav
NF=$(ls frames/f*.jpg | wc -l); AD=$(ffprobe -v error -show_entries format=duration -of csv=p=0 mix.wav)
python3 -c "import sys; sys.exit(0 if abs(float('$AD')-$NF/30)<=1.0 else 1)" || { echo "mix_final.wav is ${AD}s but the picture is $NF frames ($(python3 -c "print(round($NF/30,1))")s): audio/mix.py was run for another story: run it again for this one (docs/audio.md). Stopping."; exit 1; }
ffmpeg -v error -y -framerate 30 -i frames/f%04d.jpg -i mix.wav -map 0:v:0 -map 1:a:0 -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 17 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -b:a 192k -shortest -movflags +faststart "$F"
ffprobe -v error -show_entries format=duration -show_entries stream=width,height,r_frame_rate -of compact "$F"
echo "--- QA (empty = no black/frozen spans)"; ffmpeg -i "$F" -vf "freezedetect=n=0.0005:d=0.4,blackdetect=d=0.05" -an -f null - 2>&1 | grep -E "freeze_start|black_start" || true
ffmpeg -i "$F" -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1
[ -f credits.mjs ] && node credits.mjs . >/dev/null 2>&1 || true
{ echo "--- CREDITS (CC BY visual assets: put these lines in the video description)"; cat credits.txt 2>/dev/null || echo "credits.txt missing: run node credits.mjs ."; } | tee -a out/qa_report.txt
ffmpeg -v error -y -i "$F" -vf "fps=2,scale=180:-1,tile=10x4" -frames:v 1 out/qa_sheet.jpg; echo "$F"
