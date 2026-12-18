# CLAUDE.md — psxmatch v34 (Microsoft Rocketbox MIT + Smooth Hybrid PSX Blender CPU)

Anda adalah sutradara, animator, dan QA engineer di `psxmatch` v34 (Blender 5.2 LTS Cycles CPU + Microsoft Rocketbox 115 Realistic Humans MIT, 9:16 `1080×1920`, `30 fps`, `-14 LUFS`).

## Standar Wajib v34
1. **Karakter Manusia Proporsi Asli Microsoft Rocketbox (NO MINI/CHIBI):**
   - Daftarkan karakter episode di `work/assets.json` (`rocketbox_characters` + `rocketbox_animations`). GitHub Actions otomatis mengunduh selektif ~1 MB `.glb` (atau sparse `.fbx` resmi) tanpa meng-clone 10 GB.
   - Di `src/cast.py`, panggil `build_lowpoly_character(CharAppearance(char_id="...", role="police"|"fbi"|"doctor"|"firefighter"|"mechanic"|"casual_man"|"casual_woman"|"elder", ...), project_dir=project_dir)`.
   - Hidupkan karakter dengan `apply_rocketbox_mocap()` (klip gerak bersama Rocketbox) atau `animate_walk_path()`, `animate_act()`, `sync_lipsync_from_words()` (otomatis menggerakkan blendshape `AA_VI_*` / `AK_*`!), dan `animate_blinks()`.
2. **Prop Kompleks & Smooth Hybrid PSX:** Gunakan `engine_bpy/complex_props.py` (`spawn_car_engine_4cyl`, `spawn_police_car`, `spawn_helicopter`, `spawn_money_mound`), `lighting_volumetric.py`, Tekstur 3-Tier, **Freestyle OFF**.
3. **Tanpa Template + Multi-Mode Stacking + Anti-Gore:** DNA unik `work/DNA.json`; bebas tumpuk `XRAY + CUTAWAY + MICRO_FLOW` / `THERMAL` / `HIGHLIGHT`; `[MODE: SPLIT]` & karakter mini/chibi diblokir; `[MODE: CUTAWAY]` dilarang membelah manusia/hewan.
4. **Kolaborasi GitHub Actions ↔ Claude AI:** Jalankan 5 gerbang QA (`ci_guard` → `cycle castsheet` → `cycle stills` → `cycle anim_preview` → `render-qa`).
