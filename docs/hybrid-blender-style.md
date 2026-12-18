# Gaya Visual Hybrid Early-2000s / Indie 3D + Fake Volumetric Lighting (Blender Cycles CPU v29)

## 1. Tekstur 3-Tier Hybrid (`engine_bpy/materials_hybrid.py`)
- **Tier 1 (`mat_photo_bilinear`, `Linear` 128–256 px):** Skybox awan badai/senja, tanah kotor, papan kayu, bata, strata tanah (*subsurface*), logam *conveyor*, karpet, dan kulit wajah Hero.
- **Tier 2 (`mat_solid`, untextured matte):** Warna solid polos cerah untuk baju/celana Hero, seragam FBI, mobil, truk, helikopter, gedung kota, dan prop komedi.
- **Tier 3 (`mat_pixel_closest`, `Closest` 16–64 px):** Papan LED (`spawn_led_billboard`), gunungan uang, poster `WANTED`, amplop/perangko, rumput *alpha-card*, dan subtitle piksel (`captions.py --style auto`).

## 2. Karakter 3D Low-Poly + Dukungan MPFB2 (`engine_bpy/rig_lowpoly.py`)
- **Hero (`tier="hero"`):** Armature penuh, *smooth shading*, wajah 128×128 bilinear lembut + mata kartun putih-biru besar, tangan & rambut tetap sedikit *faceted*.
- **NPC (`tier="npc"`):** Armature penuh, *flat shading*, wajah 64×64 piksel, topi FBI/polisi + kacamata hitam kotak.
- **Impor MPFB2 / Mixamo / Quaternius `.glb`:** Gunakan `hybridize_imported_glb(..., decimate_ratio=0.25, tier="photo"|"solid")` — `decimate_character_safe()` otomatis membersihkan *shape keys* yang memblokir decimate, melindungi *vertex group* wajah, dan menandai karakter dengan `obj["psx_char"] = True` (anti-gore guard).
- **Catatan Add-on Eksternal (Opsional):** Jika pengguna secara terpisah memasang *PSX Retro Tools* (lisensi komersial privat, tidak dibundel di repo) pada Blender 5.x lokal, kompatibilitas Blender 5.2 LTS tetap terjaga penuh.

## 3. Fake Volumetric Lighting (Ringan & Cepat di Cycles CPU)
- `spawn_light_cone()` — kerucut sinar aditif bergradien Fresnel (lampu helikopter, kamera lalu lintas, senter, sinar jendela).
- `spawn_glow_halo()` — halo cahaya aditif (lilin, klip kertas X-Ray, sirene, matahari, celah amplop).
- `spawn_interior_light()` — lampu titik `POINT` falloff hangat + halo + kerucut untuk ruangan gelap (kotak pos, ban berjalan, ruang interogasi).
- Compositor **Selective Fog Glow** (`threshold = 1.05`, `mix = -0.58`) + **Freestyle OFF**.

## 4. Multi-Mode Stacking (`engine_bpy/visual_modes.py`)
- **Bebas Kombinasi:** Tumpuk `XRAY` + `CUTAWAY` + `MICRO_FLOW` (misal memindai mesin mobil dengan cangkang cyan lalu menyapu iris terbuka agar roda gigi/piston bergerak terlihat), atau `CUTAWAY` + `THERMAL` + `HIGHLIGHT`.
- **Anti-Gore & Anti-SPLIT:** `[MODE: SPLIT]` diblokir keras; `[MODE: CUTAWAY]` dilarang membelah tubuh manusia/hewan (`psx_char=True` ditolak otomatis). Untuk X-Ray manusia non-gore, gunakan `spawn_xray_skeleton()`; untuk penampang tanah bawah rumah + radar, gunakan `spawn_subsurface_strata()`.
