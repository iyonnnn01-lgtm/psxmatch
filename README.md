# psxmatch v34 — Microsoft Rocketbox 115 MIT Humans + Smooth Hybrid PSX (Blender CPU)

Mesin produksi animasi 3D vertikal **9:16 (`1080×1920`, `30 fps`, `-14 LUFS`)** di **Blender 5.2 LTS Cycles CPU** dengan **GitHub Actions (20-chunk paralel)** dan **5-Gate Visual/Motion QA oleh Claude AI**.

## Pembaruan Utama v34 (Integrasi Penuh Microsoft Rocketbox MIT)
1. **Selective Microsoft Rocketbox Downloader (`tools/fetch_rocketbox.py`):**
   - Mengunduh hanya karakter & klip *mocap* yang dipakai episode (~1 MB `.glb` dari `ch-bas/rocketbox-threejs` atau `codepawl/rocketbox-avatars-glb` di Hugging Face, fallback sparse-checkout `.fbx` resmi dari `microsoft/Microsoft-Rocketbox` — **tidak pernah clone 10 GB**), ter-cache otomatis di `~/.cache/psxmatch-rocketbox`.
   - 22 pemetaan peran (polisi, FBI/agen, dokter, pemadam kebakaran, mekanik, kurir, militer, sekuriti, pilot, dewasa pria/wanita, lansia, anak) dengan rotasi anti-duplikat berbasis `STORY_SLUG`.
2. **Loader Blender Khusus Rocketbox (`engine_bpy/human_mpfb.py`):**
   - Otomatis memperbaiki kendala impor Blender (relink `../Textures/*.tga`, menonaktifkan poligon blok `*_opacity`, menghilangkan kilap kaca kartu rambut, menormalisasi skala 0,01 cm → meter, dan menjaga penuh *shape keys* wajah).
   - Fallback berlapis tetap tersedia: MPFB2 + 13 paket CC0 → Sculpted Continuous-Skin Human 1:7,8 (nol mini/chibi).
3. **Animasi `Bip01` + Lip-Sync Blendshape Nyata (`engine_bpy/animation_kit.py`):**
   - Mendukung penuh rig `Bip01` Rocketbox, pemutar klip *mocap* bersama `apply_rocketbox_mocap()`, serta `sync_lipsync_from_words()` & `animate_blinks()` yang langsung menggerakkan *shape keys* Oculus LipSync (`AA_VI_*`) dan ARKit (`AK_01`–`AK_52`)!
4. **Prop Kompleks, Smooth Hybrid PSX & 5-Gate Claude QA:** `complex_props.py` (mesin mobil 4-silinder `XRAY + CUTAWAY`, mobil polisi, helikopter, gunungan uang), 3-Point + Fake Volumetric Lighting, 32 samples Cycles CPU + OIDN `ACCURATE`, 13 modul audio sintetis `-14 LUFS`, dan 1-command `gh_support.sh cycle` / `render-qa`.
