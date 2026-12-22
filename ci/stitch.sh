#!/usr/bin/env bash
# Join chunks/chunk_*.mp4 (no re-encode) + mix_final.wav -> out/<short-title>.mp4 (lowercase, letters, digits and hyphens), then the same QA as tools/finish.sh.
#   bash ci/stitch.sh "Title Of Short" [expected_total_frames]
set -e; T="${1:-short}"; EXP="${2:-}"; mkdir -p out
SLUG=$(python3 -c 'import re,sys,unicodedata; s=unicodedata.normalize("NFKD",sys.argv[1]).encode("ascii","ignore").decode().lower(); print(re.sub(r"[^a-z0-9]+","-",s).strip("-")[:60] or "video")' "$T")
F="out/${SLUG}.mp4"
[ -f mix_final.wav ] || { echo "mix_final.wav missing: run python3 audio/mix.py in the project and commit mix_final.wav (it is built from code, no downloads: docs/audio.md)"; exit 1; }
ls chunks/chunk_*.mp4 >/dev/null 2>&1 || { echo "no chunks found"; exit 1; }
for f in $(ls chunks/chunk_*.mp4 | sort); do echo "file '$PWD/$f'"; done > chunks/list.txt
ffmpeg -v error -y -i mix_final.wav -ar 48000 -ac 2 mix.wav
ffmpeg -v error -y -f concat -safe 0 -i chunks/list.txt -i mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart "$F"
N=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of default=noprint_wrappers=1:nokey=1 "$F" | tr -dc 0-9)
echo "frames in output: $N"
if [ -n "$EXP" ] && [ "$N" != "$EXP" ]; then echo "FRAME COUNT MISMATCH: expected $EXP"; exit 1; fi
ffprobe -v error -show_entries format=duration -show_entries stream=width,height,r_frame_rate -of compact "$F"
{ echo "--- QA (empty = no black/frozen spans)"; ffmpeg -i "$F" -vf "freezedetect=n=0.0005:d=0.4,blackdetect=d=0.05" -an -f null - 2>&1 | grep -E "freeze_start|black_start" || true
  ffmpeg -i "$F" -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1; echo "frames: $N"; ls -l "$F" | awk '{print "size bytes: " $5}'; } 2>&1 | tee out/qa_report.txt
{ echo "--- CREDITS (CC BY visual assets: put these lines in the video description)"; cat credits.txt 2>/dev/null || echo "credits.txt missing: run python3 tools/fetch_hf_assets.py credits --props props --out credits.txt"; } | tee -a out/qa_report.txt
ffmpeg -v error -y -i "$F" -vf "fps=2,scale=180:-1,tile=10x4" -frames:v 1 out/qa_sheet.jpg; echo "$F"
