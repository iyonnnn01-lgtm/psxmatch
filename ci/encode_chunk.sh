#!/usr/bin/env bash
# Encode frames a..b (already in frames/) to chunks/chunk_NNN.mp4 with exactly the video settings of tools/finish.sh,
# so the stitched file needs no second encode. Burns the captions first (frames_cap/) when work/words.json exists.   bash ci/encode_chunk.sh <a> <b> <index>
set -e; A="$1"; B="$2"; I=$(printf %03d "$3"); mkdir -p chunks
# Captions are burned in per chunk (SKILL.md: captions are mandatory). Needs work/words.json (commit it) + captions.py + fonts/.
SRC=frames
if [ -f work/words.json ] && [ -f captions.py ]; then
  python3 captions.py work/words.json frames --out frames_cap --frames "$A-$B"
  SRC=frames_cap
else
  echo "WARNING: work/words.json or captions.py missing -> chunk $I has NO captions" >&2
fi
ffmpeg -v error -y -framerate 30 -start_number "$A" -i "$SRC"/f%04d.jpg -frames:v $((B - A + 1)) \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slow -crf 17 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -an "chunks/chunk_$I.mp4"
echo "chunks/chunk_$I.mp4: $(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of default=noprint_wrappers=1:nokey=1 "chunks/chunk_$I.mp4" | tr -dc 0-9) frames"
