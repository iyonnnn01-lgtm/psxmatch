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
   bash <skill>/tools/gh_support.sh cycle ~/shorts/<slug> proj-<slug> stills '{"frames":"30,220,480,820,1200,1550","samples":"14"}'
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
