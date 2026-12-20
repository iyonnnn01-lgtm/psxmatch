# Gaya Visual Clean Indie-Hybrid PSX + Rocketbox 1:7,8 + Zero-Hardcut SEMI ONE TAKE (v35)

## 1. Pencahayaan Clean Indie-Hybrid (Bukan CGI Gelap)
- `engine_bpy/config.py`: **`AgX` view transform** (+ GI multi-bounce, DOF, `max_bounces = 8`; `Standard` hanya fallback), Cycles CPU **24 samples (debug) / 64 (final)** + `OpenImageDenoise` (`ACCURATE`) + `BLACKMAN_HARRIS` `1.4` + `max_bounces = 4` + Selective `FOG_GLOW` (**Freestyle OFF**).
- Adegan siang/interior terang & bersih; adegan dramatis (malam/ruang interogasi/helikopter/bawah laut) memakai `spawn_light_cone()`, `spawn_glow_halo()`, dan `spawn_interior_light()`.

## 2. Microsoft Rocketbox 1:7,8 + Hybrid Material Split (`engine_bpy/human_mpfb.py`)
- `solid_clothes=True` (default): menjaga wajah, kulit, dan rambut asli Rocketbox (tekstur foto `Linear` lembut khas awal 2000-an), sambil mengubah material pakaian (`shirt`/`suit`/`pants`/`jacket`) menjadi **warna solid matte cerah** sesuai `work/DNA.json`!
- Lip-sync otomatis menggerakkan 15 viseme Oculus (`AA_VI_*`) & 52 ARKit blendshape (`AK_*`) dari `work/words.json`, plus `apply_rocketbox_mocap()`.
- Fallback: MPFB2 + 13 paket CC0 MakeHuman → Sculpted Continuous-Skin Human 1:7,8 (nol mini/chibi).

## 3. Overlay Viewfinder & Prop Piksel Khas (`psx_overlays.py` + `psx_props.py` + `complex_props.py`)
- **Viewfinder & HUD Kamera (`engine_bpy/psx_overlays.py`):** `spawn_thermal_viewfinder()` (sudut `[ ]` + crosshair `+` + skala thermal kanan), `spawn_thermal_handprint()`, `spawn_target_lock_bracket()` (kotak merah `[ ]` plat `NOT ME`), dan `spawn_rewind_glitch_overlay()` (VHS `<<` + garis statis untuk transisi `impact_glitch`).
- **Prop Piksel & Kompleks:** `spawn_grass_patch()` (*alpha-card* rumput menyilang), `spawn_pixel_sign()` (poster `WANTED`, plat `NOT ME`, amplop `JOHN SMITH`), `spawn_phone_screen()` (`DAY FIVE`), `spawn_led_billboard()`, `spawn_money_mound()`, `spawn_car_engine_4cyl()`, `spawn_police_car()`, `spawn_helicopter()`.
