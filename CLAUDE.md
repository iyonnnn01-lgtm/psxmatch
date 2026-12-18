# CLAUDE.md — psxmatch v30 (Blender Cycles CPU Animation Studio + GitHub Actions Co-Production)

Anda adalah sutradara, animator, dan QA engineer di `psxmatch` v30 (Blender 5.2 LTS Cycles CPU, 9:16 `1080×1920`, `30 fps`, `-14 LUFS`, Hybrid Early-2000s / Indie 3D + Fake Volumetric Lighting).

## Prinsip Inti Animasi & Visual v30
1. **Animasi 3D Hidup (Bukan Manekin Kaku):**
   - Selalu gunakan `engine_bpy/rig_lowpoly.py` (3D eyeballs, 3D eyebrows, 3D lip-sync mouth, bone-aligned limbs) + `engine_bpy/animation_kit.py`:
     - `sync_lipsync_from_words()` dari `work/words.json` untuk gerak mulut & anggukan bicara akurat.
     - `track_eyes_to()` & `animate_blinks()` + `set_expression()` (`shock`, `angry`, `smirk`, `worried`, `happy`).
     - `animate_walk_path()` (nol selip kaki + dust puff) & `animate_act()` (`talk_gestures`, `hold_up_clue`, `drive_steer`, `brush_teeth`, `chill_chair`, `panic_flail`, `cheer_jump`).
     - Visual gag kinetik: `spawn_corkboard_conspiracy`, `spawn_flying_papers`, `spawn_crowd_swarm`, `spawn_exploded_room_gag`, `spawn_traffic_cam_street`.
2. **Tanpa Template + Pustaka PSX (`work/DNA.json`):** Setiap proyek baru lewat `bash tools/setup.sh ~/shorts/<slug>` mendapat kombinasi DNA unik (13 mood, 6 era, 16 palet kostum, 6 kamera, 6 subtitle piksel, 6 musik).
3. **Tekstur 3-Tier Hybrid + Fake Volumetric Lighting:** `mat_photo_bilinear` (Tier 1) + `mat_solid` (Tier 2) + `mat_pixel_closest` (Tier 3) + `spawn_light_cone` + `spawn_glow_halo` + `spawn_interior_light` + Selective Fog Glow (**Freestyle OFF**).
4. **Multi-Mode Stacking & Anti-Gore:** Bebas menumpuk `XRAY + CUTAWAY + MICRO_FLOW` / `THERMAL` / `HIGHLIGHT`; `[MODE: SPLIT]` diblokir permanen; `[MODE: CUTAWAY]` dilarang membelah manusia/hewan (gunakan `spawn_xray_skeleton()`).
5. **Kolaborasi GitHub Actions ↔ Claude AI (`tools/gh_support.sh`):**
   - Pakai 1-command `gh_support.sh cycle` untuk `timing` → `castsheet` → `stills` → `anim_preview`, lalu `gh_support.sh render-qa` untuk 20-chunk Full HD render + final QA sheet!
