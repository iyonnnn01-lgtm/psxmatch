# Gaya Visual Smooth Hybrid PSX + Microsoft Rocketbox 115 Realistic Humans (v34)

**Proporsi Manusia Dewasa Asli 1:7,8 — Nol Mini/Chibi Characters:** `psxmatch` v34 mengintegrasikan pustaka **Microsoft Rocketbox Avatar Library (115 karakter manusia realistis, MIT License, ~7k–9k tris, rig `Bip01`, 15 viseme Oculus LipSync `AA_VI_*` + 52 ARKit blendshape `AK_01`–`AK_52`)** secara selektif per karakter (tidak pernah meng-clone 10 GB!) langsung di GitHub Actions.

## 1. Pipeline Karakter Manusia 3-Lapis (`tools/fetch_rocketbox.py` + `engine_bpy/human_mpfb.py`)
1. **Prioritas 1 — Microsoft Rocketbox MIT (Otomatis & Selektif):**
   - Cantumkan daftar peran di `work/assets.json` (`rocketbox_characters`: `hero`, `casual_man`, `casual_woman`, `police`, `fbi`, `agent`, `business`, `firefighter`, `doctor`, `mechanic`, `delivery`, `military`, `security`, `pilot`, `sports`, `elder`, `child` — atau nama eksak seperti `Female_Adult_05`, `Fire_Male_02`).
   - `tools/fetch_rocketbox.py` mengunduh hanya karakter yang dibutuhkan (~1 MB `.glb` dari `ch-bas/rocketbox-threejs` atau `codepawl/rocketbox-avatars-glb` di Hugging Face, dengan fallback sparse-checkout `.fbx`+`Textures/` dari `microsoft/Microsoft-Rocketbox`), lalu men-cache di `~/.cache/psxmatch-rocketbox`.
   - `human_mpfb.py` otomatis memperbaiki bug impor Blender Issue #2 (relink `../Textures/*.tga`, membuat material `*_opacity` transparan bersih, menonaktifkan kilap plastik rambut, menormalisasi skala 0,01 cm ke meter, dan melestarikan seluruh *shape keys* wajah).
   - `animation_kit.py` langsung menggerakkan tulang **`Bip01`** + **lip-sync blendshape asli (`AA_VI_*` / `AK_*`)** dari `work/words.json` + **klip *mocap* Rocketbox (`apply_rocketbox_mocap`)**!
2. **Prioritas 2 — Official CC0 MPFB2 + 13 Paket Pakaian MakeHuman CC0 (`ci/install_mpfb.sh`).**
3. **Prioritas 3 — 1:7,8 Sculpted Continuous-Skin Blender Human (fallback offline anti-gagal).**

## 2. Smooth Hybrid PSX & Fake Volumetric Lighting
- Cycles CPU **32 samples** + `OpenImageDenoise` (`ACCURATE`) + `BLACKMAN_HARRIS` `1.4` + 3-Point Light + `spawn_light_cone()` + `spawn_glow_halo()` + `spawn_interior_light()` + Selective `FOG_GLOW` (**Freestyle OFF**).
- Tekstur 3-Tier: Tier 1 (`256px Linear`), Tier 2 (solid matte + Fresnel rim), Tier 3 (`Closest` piksel tajam untuk LED, uang, poster, subtitle).
- Prop Kompleks: `tools/fetch_cc0_library.py` (kendaraan & prop CC0) + `engine_bpy/complex_props.py` (`spawn_car_engine_4cyl`, `spawn_police_car`, `spawn_helicopter`, `spawn_money_mound`).
