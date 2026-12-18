---
name: psxmatch
description: Make a vertical (1080x1920, 30 fps) animated story short in Smooth Hybrid PSX / Early-2000s Indie 3D + Fake Volumetric Lighting powered by the 115 realistic-proportion Microsoft Rocketbox human avatars (MIT License, selective ~1 MB GLB / sparse FBX loader, Bip01 rig, Oculus AA_VI & ARKit facial blendshape lip-sync, shared mocap clips; strictly NO mini/chibi characters; MPFB2 CC0 + 1:7.8 sculpted human fallbacks), automatic CC0 vehicles & complex props (4-cylinder cutaway engine, police car, helicopter, money mound), Blender 5.2 LTS Cycles CPU on GitHub Actions (20-chunk parallel), and 5-Gate Visual & Motion QA by Claude AI. Zero templates, Pustaka PSX anti-repetition DNA, 3-Tier Hybrid textures, stackable Multi-Mode visual effects (XRAY + CUTAWAY + THERMAL + MICRO_FLOW + HIGHLIGHT + PERCEPTION_FX + SCALE + TIMELAPSE + MOTION_BLUR; no SPLIT; anti-gore CUTAWAY), SEMI ONE TAKE camera, and synthesized Python audio (-14 LUFS). Use whenever the user asks for a retro 3D / PSX / smooth hybrid animated short, YouTube Shorts / TikTok / Reels story, ide cerita, naskah video, video animasi, or attaches a voiceover to be turned into a video.
---

# psxmatch (v34 — Microsoft Rocketbox 115 MIT Humans + Smooth Hybrid PSX + GitHub ↔ Claude QA)

Output: 1080x1920, 30 fps, 55-75 s, retro pixel captions (`captions.py --style auto`), -14 LUFS. Reply and write in the user's language (default Indonesian).

## DNA Karakter & Visual v34
Baca `docs/hybrid-blender-style.md` dan `docs/claude-qa-workflow.md` terlebih dahulu.
- **115 Karakter Manusia Realistis Microsoft Rocketbox (MIT License, Selektif):**
  - `tools/fetch_rocketbox.py` otomatis mengunduh hanya karakter & klip gerak yang tercantum di `work/assets.json` (~1 MB `.glb` via `ch-bas/rocketbox-threejs` / `codepawl/rocketbox-avatars-glb`, fallback sparse-checkout `.fbx` dari `microsoft/Microsoft-Rocketbox`), ter-cache di `~/.cache/psxmatch-rocketbox`.
  - Peran siap pakai: `hero`/`casual_man`, `casual_woman`, `police`, `fbi`/`agent`/`business`, `firefighter`, `doctor`/`medical`, `mechanic`/`construction`, `delivery`/`postman`, `military`/`swat`, `security`, `pilot`, `sports`, `elder`, `child` (atau nama eksak seperti `Female_Adult_05`).
  - `engine_bpy/human_mpfb.py` otomatis memperbaiki transparansi `*_opacity` Rocketbox, menormalisasi skala meter, melestarikan blendshape `AA_VI_*` & `AK_01`–`AK_52`, dan tetap menolak karakter chibi/mini (`audit_episode.py` + `_is_realistic_human_proportion()`).
  - `engine_bpy/animation_kit.py` mendukung tulang **`Bip01`**, klip gerak bersama **`apply_rocketbox_mocap()`**, serta **lip-sync & kedipan mata nyata berbasis blendshape** dari `work/words.json`!
- **Prop Kompleks CC0 & Smooth Hybrid PSX:** `tools/fetch_cc0_library.py` (kendaraan & prop CC0), `engine_bpy/complex_props.py` (`spawn_car_engine_4cyl`, `spawn_police_car`, `spawn_helicopter`, `spawn_money_mound`), 3-Point + Fake Volumetric Lighting, Tekstur 3-Tier, **Freestyle OFF**, Zero Template (`work/DNA.json`), Multi-Mode Stacking (`XRAY + CUTAWAY + MICRO_FLOW`, no `SPLIT`, anti-gore `CUTAWAY`).

## Alur Produksi 8 Tahap (GitHub Actions ↔ Claude AI)
1. **Intake:** Tanyakan titik mulai (ide, naskah, voiceover). Susun narasi ~2,8 kata/detik (55–75 detik).
2. **Setup (Zero Template):** `bash <skill>/tools/setup.sh ~/shorts/<slug>` -> `work/DNA.json`, `work/assets.json` (siap dengan `rocketbox_characters` + `rocketbox_animations` + CC0 `props`), stub bersih `src/*.py`, dan `.claude/settings.json`.
3. **Timing & Manifest Aset:**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> timing '{"voice":"voice.mp3","script":"work/script.txt","lang":"id"}'`
   - Sesuaikan daftar karakter Rocketbox (`rocketbox_characters`), klip mocap (`rocketbox_animations`), dan prop (`props`) di `work/assets.json`. GitHub Actions otomatis mengunduh & men-cache seluruhnya!
4. **Author Cast, World & Animation (`src/cast.py`, `src/world.py`, `src/story.py`):**
   - Panggil `build_lowpoly_character(..., project_dir=project_dir)` (otomatis memuat Rocketbox MIT → MPFB2 → 1:7,8 Sculpted Human), `apply_rocketbox_mocap()` / `animate_walk_path()` / `animate_act()`, `sync_lipsync_from_words()`, `animate_blinks()`, serta `complex_props.py`. Hapus `STORY_UNWRITTEN = True`.
5. **Claude QA Gates 2 & 3 (`castsheet` → `stills`):**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> castsheet '{"samples":"20"}'`
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> stills '{"frames":"30,220,480,820,1200,1550","samples":"20"}'`
6. **Claude QA Gate 4 (`anim_preview`):**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> anim_preview '{"frames":"0-240","samples":"12"}'`
7. **Audio Sintetis (`audio/` tersinkron ke `src/story.py`):** `python3 audio/cuegen.py` → `audio/score.json` & `audio/cues.json` → `python3 audio/mix.py` -> `mix_final.wav` (-14 LUFS).
8. **20-Chunk Full HD Render & Claude QA Gate 5 (`render-qa`):**
   - `gh_support.sh render-qa ~/shorts/<slug> proj-<slug> "<Judul>" 32 90` -> cek `qa_<run>_sheet.jpg` & `qa_<run>_report.txt` lalu serahkan link `videos/<judul>.mp4`.
