# psxmatch v30 — Blender CPU Animation Studio + GitHub Actions ↔ Claude AI

Mesin produksi animasi 3D vertikal **9:16 (`1080×1920`, `30 fps`, `-14 LUFS`)** bergaya **Hybrid Early-2000s / Indie 3D + Fake Volumetric Lighting** yang menggabungkan **Blender 5.2 LTS Cycles CPU** di **GitHub Actions (20-chunk paralel)** dengan **Claude AI sebagai sutradara & 5-Gate Visual/Motion QA Auditor** — **tanpa template** dan ditenagai **Pustaka PSX anti-duplikat**.

## Yang Baru di v30
1. **Animasi 3D Ekspresif (`engine_bpy/rig_lowpoly.py` + `engine_bpy/animation_kit.py`):**
   - Perbaikan penuh sumbu tulang Blender (`+Y`), **mata 3D melirik target**, **kedipan alami**, **alis 3D ekspresif**, dan **lip-sync mulut otomatis tersinkron ke `work/words.json`**.
   - Siklus jalan/lari tanpa selip kaki (`animate_walk_path` + *dust puffs*), 10+ preset acting (`talk_gestures`, `hold_up_clue`, `drive_steer`, `brush_teeth`, `chill_chair`, `panic_flail`, `cheer_jump`), plus pembangun *visual gag* (`spawn_corkboard_conspiracy`, `spawn_flying_papers`, `spawn_crowd_swarm`, `spawn_exploded_room_gag`, `spawn_traffic_cam_street`).
2. **Kombinasi Penuh GitHub Actions ↔ Claude AI:**
   - **Auto-Hook Claude (`.claude/settings.json`)** + **Auto-Audit GitHub (`ci_guard.yml`)** pada setiap push `proj-*`.
   - **Task Baru `anim_preview` di `support.yml`:** Preview animasi cepat `480×854` 15 fps + 24-tile motion sheet + laporan `motion_check.py` agar Claude bisa mengaudit animasi & lip-sync sebelum render 20-chunk Full HD.
   - **1-Command Loop (`gh_support.sh cycle` & `gh_support.sh render-qa`):** Audit → push → dispatch → wait → unduh QA pack dalam satu perintah.
3. **Sinkronisasi Audio Penuh (`audio/timeline.py`):** Seluruh 13 modul sintesis `audio/` kini membaca `TOTAL` dan `SHOTS` langsung dari `src/story.py`.
4. **Tekstur 3-Tier Hybrid + Fake Volumetric + Multi-Mode Stacking + Zero Template:** `mat_photo_bilinear`, `mat_solid`, `mat_pixel_closest`, `spawn_light_cone`, `spawn_glow_halo`, `spawn_interior_light`, `XRAY + CUTAWAY + THERMAL + MICRO_FLOW`, anti-`SPLIT`, anti-gore `CUTAWAY`, dan 13 mood Pustaka PSX.
