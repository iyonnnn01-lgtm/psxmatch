# psxmatch v35 — Clean Indie-Hybrid PSX + ZERO-HARDCUT SEMI ONE TAKE + Rocketbox 1:7,8 (Blender CPU)

Mesin produksi animasi 3D vertikal **9:16 (`1080×1920`, `30 fps`, `-14 LUFS`)** di **Blender 5.2 LTS Cycles CPU**, dengan **GitHub Actions** (render paralel) dan **QA visual/gerak oleh Claude AI** — **tanpa template**, **nol hard cut**, karakter manusia realistis **1:7,8** (tanpa mini/chibi).

## Mulai cepat

```bash
bash tools/setup.sh ~/shorts/<slug>          # proyek baru: src/, work/DNA.json, work/assets.json, workflow CI
bash tools/local_check.sh ~/shorts/<slug>    # Gate 0 lokal: py_compile -> audit -> 1 frame uji -> sheet
bash tools/gh_support.sh cycle ~/shorts/<slug> <branch> stills     # uji di CI (stills | castsheet | anim_preview | timing | props_gallery)
```

Panduan kerja lengkap untuk Claude ada di `SKILL.md` dan aturan keras di `CLAUDE.md`.

## Pembaruan utama v35

1. **Strict ZERO-HARDCUT SEMI ONE TAKE** (`engine_bpy/onetake_cam.py`, `tools/audit_episode.py`): hard cut polos diblokir otomatis. Perpindahan lokasi/sudut wajib memakai pemicu nyata: `add_trigger_wipe_link()`, `add_whip_pan_link()`, `add_sky_morph_link()`, `add_zoom_through_link()`, atau `add_impact_glitch_link()`.
2. **Tampilan realistis satu gaya** (`engine_bpy/config.py`, `world_realism.py`): `AgX` + GI multi-bounce + DOF, 24 sampel (cek cepat) atau 64 (final) dengan OIDN, **Freestyle OFF**. Dunia memakai `build_street_ground` (aspal, trotoar balok bertebal, rumput, marka jalan) dan `build_realistic_sedan` (mobil polisi prosedural), bukan GLB low-poly.
3. **Karakter Rocketbox** (`engine_bpy/human_mpfb.py`): `solid_clothes=False` — wajah dan pakaian bertekstur foto asli Microsoft Rocketbox (MIT), plus garderobe MPFB2/MakeHuman CC0. Proporsi 1:7,8.
4. **Aset luar, hanya bentuknya** (`tools/fetch_hf_assets.py`, `engine_bpy/asset_restyle.py`): props/dunia dari SimReady, Google Poly, 0 A.D., atau pack lokal diambil bentuknya lalu diganti ke material satin gaya skill, dengan anggaran 15.000 segitiga otomatis. Detail di `docs/asset-sources.md`.
5. **Diegetic viewfinder & prop piksel** (`psx_overlays.py`, `psx_props.py`): thermal viewfinder, target bracket, rewind glitch, rumput 3D lembut, rambu piksel, layar ponsel, LED dot-matrix.
6. **QA lebih cepat**: `stills` dirender paralel (satu runner per frame, maks. 20) lalu digabung jadi satu sheet; Gate 0 lokal sebelum CI.
7. **Video penjelasan** (`engine_bpy/explainer_kit.py`, `explainer_props.py`): judul langkah, label, lintasan, angka bergerak, figur manekin; lihat `docs/explainer.md`.
8. **Gerak karakter wajar** (`engine_bpy/choreo.py`, `tools/pose_check.py`): tangan turun santai dan hanya naik saat memegang benda (IK); karakter berjalan, menoleh, dan mengangguk; kaki menapak (tidak meluncur); cek otomatis untuk karakter terpotong, sentakan, kaki meluncur, dan diam membeku.
9. **Dunia kartun prosedural** (`engine_bpy/toon_world.py`): empat tema, rumput/daun ber-instancing tertiup angin, air bergerak, pohon/rumah/bukit dari parameter.
10. **Zero templates**: tiap video dirakit segar dari Pustaka PSX (`work/DNA.json`), 115 manusia Rocketbox, skor dan efek suara buatan kode (musik dimainkan FluidSynth + FluidR3 GM, lisensi MIT).

## Aset luar (SimReady · Google Poly · 0 A.D. · pack lokal)

```bash
python3 tools/fetch_hf_assets.py search "mobil polisi" --sources simready,poly,0ad   # kata kunci Indonesia/Inggris
python3 tools/fetch_hf_assets.py get poly <slug> --as mobil_polisi --out props
python3 tools/fetch_hf_assets.py import-pack pack.zip --prefix retro_ --license CC0-1.0 --url <halaman pack>
python3 tools/fetch_hf_assets.py credits --props props --out credits.txt              # kredit untuk deskripsi video
```

| Sumber | Lisensi | Catatan |
|---|---|---|
| `simready` (NVIDIA) | CC BY 4.0 | kredit wajib |
| `poly` (Google Poly) | CC BY 3.0 | penulis per model, tercatat otomatis |
| `0ad` (Wildfire Games) | CC BY-SA 3.0 | kredit wajib, share-alike |
| pack lokal (itch.io, Retro3D) | sesuai halaman pack | unduh manual, lisensi dicek per pack |

Hanya tier `engine/` (tanpa meshopt) yang terbaca Blender. HuggingFace hanya terjangkau dari CI; cari dan uji lewat task `props_gallery` lalu **lihat gambarnya** sebelum dipakai:

```bash
gh workflow run support.yml -f task=props_gallery -f 'assets=search:mobil polisi:simready,poly,0ad:6'
```

Gaya: `skill` (default, bentuk saja) · `photo` (tekstur asli, Linear/Cubic) · `pixel` (tekstur kecil, Closest). Di Blender: `hybridize_hf_prop(project_dir, nama, target_height=..., location=...)`.

## 5-Gate QA (GitHub Actions ↔ Claude AI)

`ci_guard` → `cycle castsheet` → `cycle stills` → `cycle anim_preview` → `render-qa`.
Task `support.yml`: `stills`, `castsheet`, `anim_preview`, `timing`, `props_gallery`. Hasil kecil dipublikasikan ke release `support-out`. **CI sukses ≠ gambar benar**: selalu lihat sheet-nya.

## Struktur repo

| Folder | Isi |
|---|---|
| `engine_bpy/` | mesin Blender: `config`, `lighting_volumetric`, `onetake_cam`, `materials_hybrid`, `asset_restyle`, `world_realism`, `complex_props`, `psx_props`, `psx_overlays`, `human_mpfb`, `rig_lowpoly`, `animation_kit`, `visual_modes`, `render_worker`, `props_gallery`, `compat`, `pose_kit`, `footplan`, `choreo`, `toon_kit`, `toon_world`, `toon_char`, `cerah_look`, `cerah_world`, `cerah_anim`, `cerah_char` |
| `tools/` | `setup.sh`, `local_check.sh`, `gh_support.sh`, `audit_episode.py`, `fetch_hf_assets.py`, `fetch_cc0_library.py`, `fetch_rocketbox.py`, `sheet.py`, `fillcheck.py`, `gallery_sheet.py`, dll. |
| `ci/` + `.github/workflows/` | template workflow dan salinannya (`ci_guard`, `engine`, `psx_assets`, `render`, `publish`, `support`) |
| `docs/` | panduan (di bawah) |
| `audio/`, `props/` | modul audio (skor, efek suara, mixer) dan prop proyek |

## Dokumentasi

- `CLAUDE.md` — aturan keras v35 (wajib dibaca)
- `SKILL.md` — alur kerja skill
- `docs/gaya-3d-cerah.md` — gaya "3D cerah": bedah video referensi, karakter Quaternius, penampang, transisi awan, caption berwarna
- `docs/explainer.md` — video penjelasan / rekonstruksi (judul langkah, label, lintasan, angka), termasuk gaya "paham tanpa suara" (`engine_bpy/fx_kit.py`) dan gaya kartun bergaris hitam (`engine_bpy/toon_kit.py`, `toon_char.py`; caption 1 baris maks. 3 kata)
- `docs/customization.md` — semua pengaturan di satu tempat (assets.json, mood, sampel, variabel lingkungan, CI)
- `docs/asset-sources.md` — sumber aset luar, lisensi, tier file, katalog 74 link Retro3D
- `docs/lessons-learned.md` — aturan pra-render dari kesalahan nyata (wajib sebelum render)
- `docs/camera-semitake.md`, `docs/claude-qa-workflow.md`, `docs/hybrid-blender-style.md`, `docs/locations.md`, `docs/story.md`, `docs/outline.md`, `docs/audio.md`, `docs/audio-narration.md`

## Kredit & lisensi aset

Rocketbox: Microsoft, MIT. MPFB2/MakeHuman: CC0. SimReady, Google Poly, dan 0 A.D. **bukan CC0** — wajib kredit (0 A.D. juga share-alike). Gunakan `fetch_hf_assets.py credits` untuk teks kredit siap tempel.
