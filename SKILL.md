---
name: psxmatch
description: Make a vertical (1080x1920, 30 fps) animated story short in Hybrid Early-2000s / Indie 3D + Fake Volumetric Lighting using Blender 5.2 LTS Cycles CPU on GitHub Actions (20-chunk parallel) with automated 5-Gate Visual & Motion QA by Claude AI. Zero templates: unique Video DNA from Pustaka PSX (13 atmospheres, 6 eras, 16 anti-clone outfit palettes, 6 camera grammars, 6 retro pixel caption styles, 6 audio packs), 3-Tier Hybrid textures, expressive 3D Armature characters (real 3D tracking eyeballs, articulated eyebrows, word-synced lip-sync from work/words.json, zero-slide walk/sprint cycles, comedic visual gag builders + MPFB2 safe decimator), fake volumetric light cones & localized glow halos + selective Fog Glow, stackable Multi-Mode effects (XRAY + CUTAWAY + THERMAL + MICRO_FLOW + HIGHLIGHT + PERCEPTION_FX + SCALE + TIMELAPSE + MOTION_BLUR; no SPLIT; anti-gore CUTAWAY), SEMI ONE TAKE camera, synthesized Python audio (-14 LUFS) natively synced to src/story.py, and 1-command GitHub <-> Claude QA loops. Use whenever the user asks for a retro 3D / PSX / hybrid low-poly animated short, YouTube Shorts / TikTok / Reels story, ide cerita, naskah video, video animasi, or attaches a voiceover to be turned into a video.
---

# psxmatch (v30 — Blender CPU Animation Studio + GitHub Actions ↔ Claude AI Co-Production): idea -> script -> voiceover -> MP4

Output: 1080x1920, 30 fps, 55-75 s, retro pixel captions (`captions.py --style auto`), -14 LUFS. Reply and write in the user's language (default Indonesian).

## DNA Visual & Animasi v30 (Seperti Animasi Hybrid Indie 3D Profesional)
Baca `docs/hybrid-blender-style.md` dan `docs/claude-qa-workflow.md` terlebih dahulu.
- **Animasi 3D Hidup (`engine_bpy/rig_lowpoly.py` + `engine_bpy/animation_kit.py`):**
  - Karakter 3D ber-Armature sejati dengan **mata 3D melirik target (`track_eyes_to`)**, **kedipan alami (`animate_blinks`)**, **alis 3D ekspresif (`set_expression`)**, dan **lip-sync mulut otomatis dari `work/words.json` (`sync_lipsync_from_words`)**.
  - Gerakan tubuh dinamis tanpa selip kaki (`animate_walk_path` + *dust puffs*) dan 10+ preset acting (`talk_gestures`, `hold_up_clue`, `drive_steer`, `brush_teeth`, `chill_chair`, `panic_flail`, `cheer_jump`).
  - Visual gag orisinal & sinematik: `spawn_corkboard_conspiracy`, `spawn_flying_papers`, `spawn_crowd_swarm`, `spawn_exploded_room_gag`, `spawn_traffic_cam_street`, `spawn_xray_skeleton`, `spawn_subsurface_strata`, `spawn_led_billboard`.
  - Mendukung impor `.glb` MPFB2/Mixamo lewat `hybridize_imported_glb(..., decimate_ratio=0.25)`.
- **Tekstur 3-Tier Hybrid + Fake Volumetric Lighting:** `mat_photo_bilinear` (Tier 1) + `mat_solid` (Tier 2) + `mat_pixel_closest` (Tier 3) + `spawn_light_cone()` + `spawn_glow_halo()` + `spawn_interior_light()` + Compositor Selective Fog Glow (**Freestyle OFF**).
- **Zero Templates + Pustaka PSX (`work/DNA.json`):** `tools/setup.sh` menciptakan proyek segar dengan DNA unik (13 mood, 6 era, 16 palet kostum, 6 kamera, 6 subtitle, 6 musik) tanpa mengulang 3 video terakhir.
- **Multi-Mode Stacking & Anti-Gore:** Bebas menggabungkan `XRAY + CUTAWAY + MICRO_FLOW` / `THERMAL` / `HIGHLIGHT` / `PERCEPTION_FX` / `SCALE` / `TIMELAPSE` / `MOTION_BLUR`. `[MODE: SPLIT]` dilarang permanen; `[MODE: CUTAWAY]` dilarang membelah manusia/hewan.

## Alur Produksi 8 Tahap (Kombinasi GitHub Actions ↔ Claude AI)
1. **Intake:** Tanyakan titik mulai (ide, naskah, atau voiceover). Susun cerita ~2,8 kata/detik untuk bahasa Indonesia (55–75 detik) dengan eskalasi & *visual gag* tiap 2–4 detik.
2. **Setup (Zero Template):** `bash <skill>/tools/setup.sh ~/shorts/<slug>` -> membuat `work/DNA.json` unik, stub Python bersih (`src/story.py`, `world.py`, `cast.py`, `slug.py`), dan Claude hook `.claude/settings.json`.
3. **Timing & Auto-Assets via GitHub Actions:**
   - `bash <skill>/tools/gh_support.sh cycle ~/shorts/<slug> proj-<slug> timing '{"voice":"voice.mp3","script":"work/script.txt","lang":"id"}'` -> mengunduh `work/words.json` akurat dari Whisper.
   - Ambil prop `.glb` via `python3 psx_assets.py ensure ... --out props` (atau workflow `psx_assets.yml`).
   - Tulis `work/PLAN.md` (DNA video, cast, >=6 lokasi/60s, SEMI ONE TAKE beats, Multi-Mode combos, titik cahaya volumetrik).
4. **Author Cast, World & Animation (`src/cast.py`, `src/world.py`, `src/story.py`):**
   - Rakit karakter Hero/NPC dengan `pick_cast_outfit()` + `build_lowpoly_character()`, hidupkan dengan `sync_lipsync_from_words()`, `track_eyes_to()`, `animate_blinks()`, `animate_walk_path()`, `animate_act()`, dan visual gag `animation_kit.py`. Hapus `STORY_UNWRITTEN = True`.
5. **Claude QA Gates 2 & 3 (`castsheet` → `stills`):**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> castsheet '{"samples":"12"}'` -> Claude periksa `castsheet_<run>_sheet.jpg`.
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> stills '{"frames":"30,220,480,820,1200,1550","samples":"14"}'` -> Claude periksa `stills_<run>_sheet.jpg` & `fillcheck`.
6. **Claude QA Gate 4 — Motion & Lip-Sync Preview (`anim_preview`):**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> anim_preview '{"frames":"0-240","samples":"8"}'` -> GitHub merender preview 480×854 15 fps cepat + 24-tile motion sheet + `motion_check.py`. Claude audit kelancaran animasi & lip-sync sebelum Full HD render!
7. **Audio Sintetis (`audio/` tersinkron otomatis ke `src/story.py`):**
   - `python3 audio/cuegen.py`, tulis `audio/score.json` (sesuai `audioPack` di `work/DNA.json`) & `audio/cues.json`, jalankan `python3 audio/mix.py` -> `mix_final.wav` (-14 LUFS, nol kredit).
8. **20-Chunk Full HD Render & Claude QA Gate 5 (`render-qa`):**
   - `bash <skill>/tools/gh_support.sh render-qa ~/shorts/<slug> proj-<slug> "<Judul>" 20 90`
   - Menjalankan `preflight.sh` → 20 runner paralel Cycles CPU → subtitle piksel (`--style auto`) → stitch lossless + `-14 LUFS` → rilis `videos/<judul>.mp4` → mengunduh `qa_<run>_sheet.jpg` & `qa_<run>_report.txt`. Claude memeriksa hasil QA dan menyerahkan link unduhan langsung ke pengguna.
