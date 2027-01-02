#!/usr/bin/env bash
# Gate 0 — cek lokal cepat SEBELUM memakai CI (docs/lessons-learned.md).
#   bash local_check.sh [frames=10,100] [samples=16]
# Jalankan dari root proyek. Langkah: py_compile engine -> audit -> render 1 frame per lokasi (bpy/blender lokal) -> sheet.
# Rocketbox/MPFB hanya ada di CI: lokal manusia memakai bentuk cadangan. Yang diperiksa di sini adalah tata letak,
# tumpang tindih lokasi, material (putih/magenta), pencahayaan, framing 9:16 dan objek melayang/tenggelam.
set -euo pipefail
FRAMES="${1:-10,100}"
SAMPLES="${2:-16}"
ROOT="$(pwd)"
OUT="$ROOT/local_check"

echo "[1/4] Sintaks engine (py_compile)"
python3 - <<'PYC'
import glob, py_compile, sys
bad = 0
for f in sorted(glob.glob("engine_bpy/*.py") + glob.glob("src/*.py")):
    try:
        py_compile.compile(f, doraise=True)
    except Exception as exc:
        print("  GAGAL", f, exc); bad = 1
sys.exit(bad)
PYC

echo "[2/4] Audit episode"
python3 audit_episode.py . || { echo "  audit gagal: perbaiki dulu, jangan buang waktu CI"; exit 1; }

echo "[3/4] Render lokal frame $FRAMES @ ${SAMPLES} sampel"
rm -rf "$OUT"; mkdir -p "$OUT"
if command -v blender >/dev/null 2>&1; then
  blender --background --python engine_bpy/render_worker.py -- --project . --mode story --out "$OUT" --frames "$FRAMES" --samples "$SAMPLES"
elif python3 -c "import bpy" >/dev/null 2>&1; then
  python3 - "$OUT" "$FRAMES" "$SAMPLES" <<'PYC'
import sys, runpy
out, frames, samples = sys.argv[1:4]
sys.argv = ["render_worker.py", "--", "--project", ".", "--mode", "story", "--out", out, "--frames", frames, "--samples", samples]
sys.path.insert(0, ".")
runpy.run_path("engine_bpy/render_worker.py", run_name="__main__")
PYC
else
  echo "  Blender/bpy tidak ada di mesin ini. Cek lokal dilewati."
  echo "  Alternatif: dispatch CI dengan samples=24 (stills sekarang paralel per frame, ~4 menit)."
  exit 2
fi

echo "[4/4] Contact sheet"
python3 sheet.py "$OUT" "$OUT/sheet.jpg" 4 || true
cat <<TXT

Selesai: $OUT  (buka sheet.jpg dan frame f*.jpg)
Checklist (docs/lessons-learned.md bagian 9):
  [ ] lantai/tanah benar, tidak ada aspal/garis di dalam ruangan
  [ ] tidak ada putih polos atau magenta pada model
  [ ] tidak ada objek melayang/tenggelam atau celah hitam
  [ ] subjek utama utuh di frame 9:16
  [ ] eksposur wajar, gaya dunia konsisten
Lolos semua -> dispatch CI (samples=24 untuk debug, 64 untuk hasil akhir).
TXT
