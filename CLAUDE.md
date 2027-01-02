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
6. **PRA-RENDER & VERIFIKASI (`docs/lessons-learned.md`, wajib):**
   - **Cek lokal dulu** (1 frame per lokasi, ≤24 sampel) sebelum dispatch CI; CI sukses ≠ gambar benar, lihat gambarnya.
   - **Diagnosa sebelum mengubah:** putih polos = link texture terputus, magenta = texture hilang. Jangan memutus Base Color; periksa `image.filepath/has_data`.
   - **Lokasi tidak boleh saling menimpa:** jalan/rumput ≥15 m dari ruangan, ground di `z=-0.03`; permukaan tinggi (trotoar/panggung) = balok bertebal, bukan plane.
   - **Satu gaya dunia realistis:** jangan pakai GLB low-poly untuk prop dekat karakter Rocketbox; pakai `world_realism.py`.
   - **Framing 9:16:** lensa 26 mm → lebar terlihat ≈ 0,78 × jarak; jarak minimal = lebar subjek × 1,28 + margin 20%.
   - **Edit kode aman:** jangan `str.replace` global (assert `count==1`), AST + import test lokal, `diff -rq` salinan sebelum push, jangan akses objek `bpy` setelah dihapus.
   - **Checklist gambar** (bagian 9 di docs) harus lolos sebelum menyatakan selesai.
7. **ASET LUAR (`docs/asset-sources.md`):** Props/dunia dari HuggingFace (`tools/fetch_hf_assets.py`: simready CC BY 4.0, poly CC BY 3.0, 0ad CC BY-SA 3.0) atau pack lokal (`import-pack`) hanya diambil **bentuknya**: default style `skill` (`engine_bpy/asset_restyle.py`, material satin skill, anggaran 15 rb tri) lewat `hybridize_hf_prop`; hanya tier `engine/` (tanpa meshopt). Cari dengan `search` lalu **lihat galeri `props_gallery` di CI** sebelum memakai aset. Kredit dicatat di `props/ATTRIBUTION.json` (`credits`).
8. **VIDEO PENJELASAN / REKONSTRUKSI / SIMULASI (`docs/explainer.md`):** pakai `engine_bpy/explainer_kit.py` (judul langkah, label, lintasan, angka) — pengecualian gaya yang diizinkan **hanya untuk jenis ini**: figur manekin satu warna (`recon_mannequin`) dan DOF mati (`crisp_camera`), atau **gaya kartun** (`toon_kit`/`toon_char`: view Standard, Freestyle ON, tanpa Rocketbox, outfit sesuai latar, caption satu baris maks. 3 kata). Angka diverifikasi dan diberi `±`; yang masih diperdebatkan ditulis "teori/diduga"; tanpa adegan kekerasan.
9. **GERAK KARAKTER WAJAR (`docs/explainer.md`, "Gerak karakter"):** lengan turun santai; tangan hanya naik bila memegang atau mengerjakan benda, dan alat harus berada di genggaman (tidak melayang). Reaksi lewat menoleh, angguk, geleng, jongkok, berjalan (`engine_bpy/choreo.py`, preset `work`), bukan menunjuk/bersorak/angkat bahu berulang. Sebelum render: `pose_check.py` (karakter terpotong, tangan tinggi, sentakan) dan caption penyebut benda tidak tampil saat kamera sudah meninggalkan bendanya. Kaki wajib menapak (`footplan.py`, otomatis): `pose_check.py` harus bersih dari `SLIDE` dan `FREEZE`.
10. **DUNIA KARTUN (`docs/explainer.md`, "Dunia kartun prosedural"):** latar kartun dibangun dengan `engine_bpy/toon_world.py` (tema, foliage instancing + angin, air bergerak); gaya tetap warna rata + garis hitam; area aksi masuk `keep_clear`; dibangun setelah pemeran dianimasikan.
11. **GAYA 3D CERAH (`docs/gaya-3d-cerah.md`):** pengecualian gaya **hanya untuk video penjelasan**: dunia terang prosedural (`cerah_look`/`cerah_world`), karakter halus Quaternius CC0 (`cerah_char`), view Standard, caption `cerah` (1 baris, maks. 3 kata, kata kunci berwarna) dan label penunjuk. Tiap kalimat narasi harus punya aksi yang terlihat saat diucapkan; benda penting tidak tertutup caption.
