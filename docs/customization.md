# Kustomisasi (satu tempat untuk semua pengaturan)

Semua yang boleh diubah per video ada di lima tempat. Jangan mengubah kode engine untuk hal yang bisa diatur di sini.

## 1. `work/assets.json` — aset video

```json
{
  "slug": "judul-video",
  "rocketbox_characters": [{"id": "hero", "role": "casual_man"}, {"id": "cop", "role": "police"}],
  "rocketbox_animations": ["idle", "walk", "talk", "sit"],
  "characters": [],
  "props": [
    {"id": "sedan", "query": "sedan"},
    {"id": "mobil_polisi", "source": "poly", "id": "<slug-poly>"},
    {"id": "kursi", "source": "simready", "id": "<id-simready>", "style": "skill"},
    {"id": "tembok", "source": "0ad", "id": "<id-0ad>"},
    {"id": "logo", "url": "https://.../logo.glb"}
  ]
}
```

| Kunci prop | Arti |
|---|---|
| `query` | cari prop CC0 starter (Kenney/Quaternius) |
| `source` + `id` | aset HuggingFace: `simready`, `poly`, `0ad` (wajib kredit); `as` = nama berkas di `props/` |
| `url` | `.glb` langsung dari URL |
| `style` | `skill` (default, bentuk saja) · `photo` (tekstur asli Linear/Cubic) · `pixel` (tekstur kecil, Closest) |

Pack lokal (itch.io/Retro3D): `python3 tools/fetch_hf_assets.py import-pack <zip> --prefix retro_ --license <lisensi> --author "..." --url <halaman pack>`.
Cari aset: `python3 tools/fetch_hf_assets.py search "mobil polisi"` (di CI: task `props_gallery`, `assets=search:mobil polisi:simready,poly,0ad:6`).

## 2. `work/DNA.json` — susunan video
Pustaka PSX per video (struktur, set, kostum, gag). Dibuat segar tiap video oleh `setup.sh`/`dna_pick.py`; jangan disalin dari video lama.

## 3. Mood & render (`engine_bpy`)
- Mood langit/cahaya: `apply_psx_mood("<mood>")` — `suburb_noon`, `stormy_dusk`, `neon_alley`, `desert_heat`, `foggy_harbor`, `fluorescent_lab`, `misty_jungle`, `industrial_amber`, `snowy_pine`, `golden_arcade`, `concrete_subway`, `midnight_highway`, `underwater_teal`.
- Kualitas: `--samples` (24 cek cepat · 64 final). Tampilan: `RenderProfile` di `config.py` (AgX, eksposur, bloom).
- Aset luar di Blender: `hybridize_hf_prop(project, nama, target_height, location, rotation_z_deg, style, max_tris)` (default `skill`, anggaran 15.000 tri).
- Aset luar beranimasi (unit/fauna 0 A.D.): tambahkan `animation="walk"` (atau `idle`/`run`); lihat `docs/asset-sources.md`.

### Pose & interaksi (`engine_bpy/pose_kit.py`)
- `animate_act(rig, "idle"|"talk_gestures"|"point_reveal"|"chill_chair", f0, f1)` memakai pose_kit (aman untuk Rocketbox, tidak A-pose). Preset `hold_up_clue`, `panic_flail`, `cheer_jump`, `sprint_in_place`, `drive_steer` (duduk, tanpa mobil/setir ia hanya melayang; tempatkan di mobil), `brush_teeth` juga lewat pose_kit. Preset lama selain itu (rotasi Euler) bergantung pada sumbu rig; periksa di `stills`.
- `animate_walk_path(...)` otomatis memakai preset `walk` pose_kit.
- Duduk di kursi: `animate_sequence(rig, plan_sit_on_chair(kursi, (x0, y0), (hadap_x, hadap_y), f_jalan0, f_jalan1, f_duduk1, f_akhir))` — idle, jalan ke kursi, duduk, lalu `sit_talk` (tinggi dudukan otomatis dari tinggi kursi).
- Segmen sendiri: `animate_sequence(rig, [{"preset": "idle", "f0": 0, "f1": 20}, ...])`.

### Kepadatan gag (`tools/gag_density.py`)
`python3 tools/gag_density.py <project> [--min 8] [--strict]` menghitung spawn gag, link berpemicu, aksi komedi, dan mode visual per 60 detik (target 8-10). `audit_episode.py` memberi peringatan bila < 8 (klip ≥ 20 s). Gag yang dibuat dalam loop: deklarasikan `GAGS = [{"frame": 12, "kind": "..."}]` di `src/story.py`.

## 4. Variabel lingkungan
| Variabel | Fungsi |
|---|---|
| `HF_TOKEN` | token HuggingFace (opsional, bila dataset perlu login) |
| `PSX_DENY_SA=1` | blokir aset CC BY-SA (0 A.D.) |
| `PSX_HF_CACHE`, `PSX_CC0_CACHE`, `PSX_ROCKETBOX_CACHE` | lokasi cache unduhan |
| `POLY_PIZZA_API_KEY` | sumber CC0 tambahan Poly Pizza |

## 5. CI (`support.yml` inputs)
`task` (stills · castsheet · anim_preview · timing · props_gallery), `frames`, `samples`, `assets` (props_gallery), `voice`/`script`/`lang`/`model` (timing).

## Kredit
`python3 tools/fetch_hf_assets.py credits --props props --out credits.txt` → tempel di deskripsi video. Aset CC BY-SA 3.0 (0 A.D.) bersifat share-alike.
