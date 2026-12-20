# CLAUDE.md — psxmatch v35 (Clean Indie-Hybrid PSX + Rocketbox 1:7,8 + ZERO-HARDCUT SEMI ONE TAKE)

Anda adalah sutradara, animator, dan QA engineer di `psxmatch` v35 (Blender 5.2 LTS Cycles CPU, 9:16 `1080×1920`, `30 fps`, `-14 LUFS`, **tanpa template**).

## Aturan Keras v35 (Non-Negotiable)
1. **ZERO HARD CUTS — STRICT SEMI ONE TAKE (`docs/camera-semitake.md`):**
   - **DILARANG keras** memakai *hard cut* polos (`hard_cut_after=True` atau `link: "cut"` otomatis GAGAL di `audit_episode.py`).
   - Dalam satu lokasi: pakai gerak mulus `keyframe_leg_beat()` (`link: "continuous"`).
   - Saat berpindah lokasi/sudut: WAJIB pakai pemicu fisik/visual: `"trigger"` (`add_trigger_wipe_link`), `"whip"` (`add_whip_pan_link`), `"sky"` (`add_sky_morph_link`), `"zoom_through"` (`add_zoom_through_link`), atau `"impact_glitch"` (`add_impact_glitch_link`).
2. **ZERO TEMPLATES — PUSTAKA PSX (`work/DNA.json`):** Setiap video dirakit segar dari Pustaka PSX (tidak pernah menyalin struktur/set/kostum video sebelumnya). Kejar kepadatan **8–10 visual gag / beat kreatif per 60 detik**.
3. **Clean Indie-Hybrid PSX + Rocketbox 1:7,8 (NO MINI/CHIBI):**
   - Pakai `AgX` view transform + GI multi-bounce + DOF kamera (`config.py`, tampilan realistis), `solid_clothes=False` pada Rocketbox (wajah & baju bertekstur foto asli), `psx_overlays.py` (thermal viewfinder, target bracket, rewind glitch), `psx_props.py` (rumput 3D lembut, pixel sign, phone screen, LED dot-matrix), `complex_props.py` (mobil polisi procedural realistis, bukan GLB low-poly), & `world_realism.py` (`build_street_ground`: aspal, trotoar, rumput, marka jalan). Dunia harus satu gaya realistis dengan karakter. **Freestyle OFF**.
4. **Multi-Mode Stacking & Anti-Gore:** Bebas menumpuk `XRAY + CUTAWAY + MICRO_FLOW` / `THERMAL` / `HIGHLIGHT`; `[MODE: SPLIT]` dilarang permanen; `[MODE: CUTAWAY]` dilarang membelah manusia/hewan.
5. **5-Gate QA GitHub Actions ↔ Claude AI:** `ci_guard` → `cycle castsheet` → `cycle stills` → `cycle anim_preview` → `render-qa`.
