---
name: psxmatch
description: Make a vertical (1080x1920, 30 fps) animated short in Clean Indie-Hybrid PSX / early-2000s 3D style with Blender Cycles CPU on GitHub Actions - story skits, and explainer / 3D reconstruction / simulation videos ("bagaimana X dibangun", rekonstruksi kejadian, video penjelasan) with step titles, labels, path trails and counters, including a bright kid-friendly 3D look (cutaway soil layers, diagram studio, cloud transitions, smooth low-poly humans). Strict ZERO-HARDCUT semi one-take camera (every location change needs a trigger - wipe, whip pan, sky tilt, zoom-through, impact/rewind glitch), zero templates, realistic 1:7.8 Microsoft Rocketbox humans (no mini/chibi), original code-written score and SFX at -14 LUFS, and visual QA gates. Use whenever the user asks for a retro 3D / PSX / hybrid animated short, explainer video, YouTube Shorts / TikTok / Reels story, ide cerita, naskah video, video animasi, or attaches a voiceover to be turned into a video.
---

# psxmatch (v35 — Clean Indie-Hybrid PSX + ZERO-HARDCUT SEMI ONE TAKE + Rocketbox 1:7,8 + GitHub ↔ Claude QA)

Output: 1080x1920, 30 fps, 55-75 s, retro pixel captions (`captions.py --style auto`), -14 LUFS. Reply and write in the user's language (default Indonesian).

## Prinsip Inti v35 (Mendekati Kualitas Video Referensi Tanpa Template)
Baca `docs/camera-semitake.md`, `docs/hybrid-blender-style.md`, `docs/claude-qa-workflow.md`, dan **`docs/lessons-learned.md` (aturan pra-render dari kesalahan nyata)** terlebih dahulu.
- **ZERO HARD CUTS (`engine_bpy/onetake_cam.py`):** Tidak boleh ada cut kering tanpa pemicu! Di dalam lokasi gunakan `keyframe_leg_beat()` (*Move → Land → Creep*, `"link": "continuous"`). Setiap pindah lokasi/sudut WAJIB memakai salah satu dari 5 pemicu:
  - `"trigger"` (`add_trigger_wipe_link` — tiang/dinding/pintu/objek melintas depan lensa),
  - `"whip"` (`add_whip_pan_link` — banting kamera + motion blur),
  - `"sky"` (`add_sky_morph_link` — dongak ke langit → morph → tunduk ke lokasi baru),
  - `"zoom_through"` (`add_zoom_through_link` — tembus layar HP/amplop/jendela/pintu),
  - `"impact_glitch"` (`add_impact_glitch_link` — hentakan fisik/kilat/VHS rewind `<<`).
- **ZERO TEMPLATES (`work/DNA.json`):** Tidak ada folder `example/`. Setiap video merakit DNA segar dari Pustaka PSX (13 mood, 6 era, 16 palet kostum, 6 kamera, 6 subtitle piksel, 6 musik) dan mengejar ritme cepat **8–10 visual gag per 60 detik**. Ukur dengan `python3 tools/gag_density.py <project>`.
- **Clean Indie-Hybrid Look (`config.py` + `psx_overlays.py` + `psx_props.py`):** `AgX` view transform + GI multi-bounce + DOF (tampilan realistis; `Standard` hanya fallback), samples Cycles CPU 24 (debug) / 64 (final) + OIDN `ACCURATE` + Selective `FOG_GLOW` (**Freestyle OFF**), overlay viewfinder thermal (`spawn_thermal_viewfinder`), kotak target merah (`spawn_target_lock_bracket`), rumput *alpha-card* (`spawn_grass_patch`), papan/amplop/plat piksel (`spawn_pixel_sign`), dan layar HP hujan (`spawn_phone_screen`).
- **Microsoft Rocketbox 1:7,8 Realistic Humans (`fetch_rocketbox.py` + `human_mpfb.py`):** Unduh selektif (~1 MB `.glb` / sparse `.fbx`, MIT), Hybrid Material Split (`solid_clothes=True`: wajah foto low-res + baju solid cerah), lip-sync blendshape `AA_VI_*`/`AK_*` dari `work/words.json`, dan klip mocap `apply_rocketbox_mocap()`. Karakter mini/chibi diblokir keras.
- **Multi-Mode Stacking & Anti-Gore:** Bebas menumpuk `XRAY + CUTAWAY + MICRO_FLOW` / `THERMAL` / `HIGHLIGHT`; `[MODE: SPLIT]` dilarang; `[MODE: CUTAWAY]` dilarang membelah manusia/hewan.

## Video penjelasan / rekonstruksi / simulasi
Baca **`docs/explainer.md`** lebih dulu. Susun: hook (pertanyaan) → 3–4 langkah bernomor → angka penutup yang menyambung ke awal. Verifikasi fakta sebelum menulis angka. Pakai `explainer_kit.py` + `explainer_props.py`, preset `present`/`hit`/`pull`/`push`, dan `crisp_camera(cam)`. Bila harus dipahami tanpa suara (untuk anak-anak), pakai `fx_kit.py` (ikon ✓/✗, kata besar, progress bar, debu/guncangan; preset `smash`/`strain`/`pour`) sesuai bagian "Bisa dipahami tanpa suara" di `docs/explainer.md`. Untuk tampilan kartun bergaris hitam (karakter prosedural, outfit sesuai latar, caption 1 baris maks. 3 kata) ikuti bagian "Gaya kartun" (`toon_kit.py` + `toon_char.py`).

**Gerak karakter:** lengan turun santai, tangan hanya naik saat memegang/mengerjakan benda (`engine_bpy/choreo.py`, preset `work`); jalankan `pose_check.py` sebelum render (bagian "Gerak karakter" di `docs/explainer.md`). Kaki otomatis menapak (`footplan.py`).

**Dunia kartun:** `engine_bpy/toon_world.py` (tema halaman/taman/desa/pantai, rumput dan daun ber-instancing tertiup angin, kolam dan laut bergerak); bagian "Dunia kartun prosedural" di `docs/explainer.md`.

**Gaya "3D cerah"** (video penjelasan halus dan ramah anak: penampang tanah, studio diagram, transisi awan, label penunjuk, karakter Quaternius CC0): baca **`docs/gaya-3d-cerah.md`**; modul `cerah_look`, `cerah_world`, `cerah_anim`, `cerah_char`, caption gaya `cerah`.

## Alur Produksi 8 Tahap (GitHub Actions ↔ Claude AI)
1. **Intake:** Tanyakan titik mulai (ide, naskah, voiceover). Susun cerita ~2,8 kata/detik (55–75 detik) dengan **8–10 visual gag** & transisi berpemicu.
2. **Setup (Zero Template):** `bash <skill>/tools/setup.sh ~/shorts/<slug>` -> `work/DNA.json`, `work/assets.json`, stub bersih `src/*.py`, dan `.claude/settings.json`.
3. **Timing & Manifest Aset:** `gh_support.sh cycle ~/shorts/<slug> proj-<slug> timing '{"voice":"voice.mp3","script":"work/script.txt","lang":"id"}'`. Isi `rocketbox_characters`, `rocketbox_animations`, & `props` di `work/assets.json` (CC0 starter; atau GLB HuggingFace `{"source":"poly|simready|0ad","id":...}` — **CC BY/BY-SA, wajib kredit**, lihat `docs/asset-sources.md`; semua pengaturan: `docs/customization.md`).
4. **Author Cast, World & Zero-Hardcut SEMI ONE TAKE (`src/cast.py`, `src/world.py`, `src/story.py`):**
   - Setiap shot setelah #1 di `SHOTS` wajib mencantumkan `"link"` valid (`continuous` | `trigger` | `whip` | `sky` | `zoom_through` | `impact_glitch`) yang terpasang dengan helper `onetake_cam.py`. Hapus `STORY_UNWRITTEN = True`.
5. **Claude QA Gates 2 & 3 (`castsheet` → `stills`):**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> castsheet '{"samples":"16"}'`
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> stills '{"frames":"30,220,480,820,1200,1550","samples":"24"}'`
6. **Claude QA Gate 4 (`anim_preview`):**
   - `gh_support.sh cycle ~/shorts/<slug> proj-<slug> anim_preview '{"frames":"0-240","samples":"10"}'` -> verifikasi kelancaran transisi SEMI ONE TAKE & lip-sync sebelum Full HD!
7. **Audio (`audio/` tersinkron ke `src/story.py`):** pasang pemain musik sekali: `apt-get install -y fluidsynth fluid-soundfont-gm` (tanpa itu musik jatuh ke synth polos); untuk video penjelasan anak pakai mood `curious/playful/puzzle/discover/celebrate` dengan `key`, `bpm`, `theme` sama (`docs/audio.md`). Lalu `python3 audio/cuegen.py` → `audio/score.json` & `audio/cues.json` → `python3 audio/mix.py` -> `mix_final.wav` (-14 LUFS).
8. **20-Chunk Full HD Render & Claude QA Gate 5 (`render-qa`):**
   - `gh_support.sh render-qa ~/shorts/<slug> proj-<slug> "<Judul>" 24 90` -> cek `qa_<run>_sheet.jpg` & `qa_<run>_report.txt` lalu serahkan link `videos/<judul>.mp4`.
