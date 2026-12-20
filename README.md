# psxmatch v35 — Clean Indie-Hybrid PSX + ZERO-HARDCUT SEMI ONE TAKE + Rocketbox 1:7,8 (Blender CPU)

Mesin produksi animasi 3D vertikal **9:16 (`1080×1920`, `30 fps`, `-14 LUFS`)** di **Blender 5.2 LTS Cycles CPU** dengan **GitHub Actions (20-chunk paralel)** dan **5-Gate Visual/Motion QA oleh Claude AI** — **tanpa template**, **nol hard cut**, dan berkarakter manusia realistis 1:7,8.

## Pembaruan Utama v35
1. **Strict ZERO-HARDCUT SEMI ONE TAKE (`engine_bpy/onetake_cam.py` + `tools/audit_episode.py`):**
   - Hard cut polos dihapus & diblokir otomatis oleh `audit_episode.py`.
   - Setiap perpindahan lokasi/sudut wajib memakai pemicu nyata: `add_trigger_wipe_link()` (objek melintas depan lensa), `add_whip_pan_link()` (whip pan + motion blur), `add_sky_morph_link()` (tilt langit), `add_zoom_through_link()` (tembus layar/pintu/amplop), atau `add_impact_glitch_link()` (hentakan fisik/VHS rewind `<<`).
2. **Clean Indie-Hybrid Lighting (`engine_bpy/config.py`):**
   - Memakai `AgX` view transform + GI multi-bounce + DOF (realistis, selaras dengan karakter Rocketbox/MPFB; `Standard` hanya fallback), 24 samples Cycles CPU + OIDN `ACCURATE` + Selective `FOG_GLOW` (**Freestyle OFF**), ~30% lebih cepat di 20 CPU runner.
3. **Rocketbox Hybrid Material Split (`engine_bpy/human_mpfb.py`):**
   - `solid_clothes=True`: mempertahankan wajah, kulit, & rambut foto low-res asli Microsoft Rocketbox (`Linear`), sambil otomatis mengubah pakaian menjadi warna solid matte cerah sesuai `work/DNA.json`.
4. **Diegetic Viewfinders & Pixel Props (`engine_bpy/psx_overlays.py` + `psx_props.py`):**
   - `spawn_thermal_viewfinder()`, `spawn_thermal_handprint()`, `spawn_target_lock_bracket()`, `spawn_rewind_glitch_overlay()`, `spawn_grass_patch()`, `spawn_pixel_sign()`, dan `spawn_phone_screen()`.
5. **Zero Templates + Pustaka PSX + 115 Manusia Realistis Rocketbox MIT + 13 Modul Audio Sintetis.**
