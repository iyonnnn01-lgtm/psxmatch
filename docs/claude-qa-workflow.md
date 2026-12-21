# Alur Kombinasi GitHub Actions ↔ Claude AI (Co-Production & 5 Gerbang QA)

GitHub Actions menjalankan semua komputasi berat (Whisper, Blender 5.2 LTS Cycles CPU 20-chunk, FFmpeg stitch), sementara **Claude AI** bertindak sebagai sutradara, penulis skenario, animator, dan visual QA auditor melalui satu komando otomatis `tools/gh_support.sh`.

## 5 Gerbang QA Otomatis (GitHub ↔ Claude Loop)
1. **Gate 1 — Real-Time Audit Hook (`.claude/settings.json` + `ci_guard.yml`):**
   - Setiap kali Claude mengedit `src/*.py`, hook `PostToolUse` langsung menjalankan `audit_episode.py` secara lokal.
   - Setiap kali branch `proj-*` di-push ke GitHub, workflow `ci_guard.yml` memverifikasi sintaks, jumlah lokasi `>= 6`/60s, anti-`SPLIT`, dan anti-gore `CUTAWAY` dalam ~15 detik.
2. **Gate 2 — 3D Character Turnaround QA (`castsheet`):**
   ```bash
   bash <skill>/tools/gh_support.sh cycle ~/shorts/<slug> proj-<slug> castsheet '{"samples":"12"}'
   ```
   - Claude memeriksa `qa_out/castsheet_<run>/castsheet_<run>_sheet.jpg`: pastikan Hero *smooth-shaded* dengan mata 3D ekspresif + alis + mulut lip-sync rapi, NPC *faceted* kontras, dan nol *clipping*.
3. **Gate 3 — Lookdev & Framing Stills QA (`stills`):**
   ```bash
   bash <skill>/tools/gh_support.sh cycle ~/shorts/<slug> proj-<slug> stills '{"frames":"30,220,480,820,1200,1550","samples":"24"}'
   ```
   - Claude memeriksa `stills_<run>_sheet.jpg` & `fillcheck`: tekstur 3-Tier Hybrid, *fake volumetric light cones* & *glow halos*, kepadatan latar, dan kejernihan kombinasi `XRAY + CUTAWAY`.
4. **Gate 4 — Fast Motion & Lip-Sync Preview QA (`anim_preview`):**
   ```bash
   bash <skill>/tools/gh_support.sh cycle ~/shorts/<slug> proj-<slug> anim_preview '{"frames":"0-240","samples":"8"}'
   ```
   - GitHub merender preview cepat `480×854` 15 fps dalam ~1–2 menit lalu mengembalikan 24-tile motion sheet (`anim_preview_<run>_sheet.jpg`) + laporan `motion_check.py`. Claude memeriksa alur gerakan walk/sprint, lip-sync `work/words.json`, dan ritme kamera **sebelum** menyalakan render 20-chunk Full HD!
5. **Gate 5 — 20-Chunk Parallel Full HD Render & Delivery QA (`render-qa`):**
   ```bash
   bash <skill>/tools/gh_support.sh render-qa ~/shorts/<slug> proj-<slug> "<Judul>" 20 90
   ```
   - Menjalankan `preflight.sh` → push → 20 runner paralel Cycles CPU → subtitle piksel (`captions.py --style auto`) → stitch lossless + `-14 LUFS` audio → rilis `<judul>.mp4` ke Release **`videos`** → mengunduh `qa_<run>_sheet.jpg` (40 tile) & `qa_<run>_report.txt` untuk diperiksa Claude sebelum link unduhan diserahkan ke pengguna.

## Gate 0 — Pra-render lokal (sebelum Gate 1-5)
Aturan lengkap di `docs/lessons-learned.md`. Jalankan dari root proyek:
```bash
bash local_check.sh 10,100 16     # py_compile + audit + render lokal 1 frame/lokasi + sheet
```
Periksa lantai/tanah, warna putih/magenta, objek melayang/tenggelam, framing 9:16, dan eksposur. Baru setelah itu dispatch CI.

### Kecepatan CI
- **`stills` paralel:** audit dijalankan sekali, lalu **satu runner per frame** (maks. 20 sekaligus), lalu digabung jadi satu `stills_<run>_sheet.jpg`. Terukur (4 frame, interior + jalan): ≈ 7 menit @24 sampel dan ≈ 8,5 menit @64 sampel, dibanding ≈ 15 menit di satu runner. Frame yang paling berat (adegan dengan karakter Rocketbox/MPFB, ±4 menit hanya untuk membangun scene) menentukan total waktu. Nama aset rilis tidak berubah, jadi `gh_support.sh cycle` bekerja seperti biasa.
- **Sampel:** `24` = cek bug cepat (default), `64` = hasil akhir. Jangan merender 64 sampel untuk iterasi.
- **`castsheet` dan `stills` independen:** dispatch keduanya bersamaan, jangan berurutan.
- `anim_preview` tetap satu runner (±1-2 menit).
