# Sumber Aset Dunia & Prop (v35)

Skill ini sekarang punya **empat** sumber aset tambahan selain CC0 starter (Kenney/Quaternius). **Tiga dataset HuggingFace bukan CC0** — wajib kredit (dan 0 A.D. wajib share-alike). Satu lagi (Retro3D) hanya daftar link.

## Ringkas

| Kunci | Dataset | Isi | Lisensi | Kewajiban |
|---|---|---|---|---|
| `simready` | `codepawl/simready-glb` (NVIDIA SimReady) | 2.595 aset, 63 kategori (furnitur, makanan, alat, kendaraan) | **CC BY 4.0** | Kredit NVIDIA + link + sebut ada perubahan |
| `poly` | `codepawl/google-poly-glb` (Google Poly) | 9.971 model (objek, hewan, alam, arsitektur, transport, tech, orang, makanan, scene) | **CC BY 3.0** per penulis | Nama penulis (ada di `asset.copyright` tiap GLB), link model + lisensi, sebut diubah |
| `0ad` | `codepawl/0ad-art-glb` (0 A.D.) | 1.670 GLB (struktur, fauna, flora, unit) | **CC BY-SA 3.0** | Kredit Wildfire Games **dan share-alike** — hanya dengan `--allow-sa` |
| — | `Miziziziz/Retro3DGraphicsCollection` | 74 link pack PSX di itch.io / OpenGameArt / kenney.nl | **per halaman pack** (belum diverifikasi) | Baca lisensi tiap pack; repo ini tidak menyimpan aset |

## Tier file — pakai `engine/` untuk Blender

Tiap dataset punya beberapa tier. Importer glTF Blender bawaan **tidak** membaca meshopt/KTX2, jadi:

| Tier | Isi | Blender |
|---|---|---|
| `engine/<id>/<id>.glb` | tanpa meshopt, tekstur JPEG/PNG | **dipakai** |
| `glb/`, `objects/`, `mobile/`, `lods/` | meshopt + WebP (untuk web/three.js) | tidak terbaca |
| `*_ktx2/` | tekstur KTX2 | tidak terbaca |
| `thumbs/`, `metadata.jsonl` | pratinjau / metadata | untuk pilih aset |

URL: `https://huggingface.co/datasets/<repo>/resolve/main/engine/<id>/<id>.glb`.
`fetch_hf_assets.py` menolak GLB yang mewajibkan `EXT_meshopt_compression`/`KHR_texture_basisu`/draco, dan menanam `.bin`/gambar eksternal ke dalam satu `.glb` mandiri.

## Pakai

```bash
python3 tools/fetch_hf_assets.py list poly --query car --limit 20
python3 tools/fetch_hf_assets.py get poly <slug> --as mobil_polisi --out props          # photo (Linear/Cubic)
python3 tools/fetch_hf_assets.py get simready <id> --as meja --style pixel --out props  # pixel (Closest)
python3 tools/fetch_hf_assets.py get 0ad <id> --as tembok --allow-sa --out props        # CC BY-SA, sadar share-alike
python3 tools/fetch_hf_assets.py credits --props props --out credits.txt                # teks kredit siap tempel
```

Lewat `work/assets.json` (dibaca `fetch_cc0_library.py sync-manifest`, `--allow-sa` untuk 0 A.D.):

```json
{"props": [
  {"source": "poly", "id": "<slug>", "as": "mobil_polisi", "style": "photo"},
  {"source": "simready", "id": "<id>", "as": "kursi"}
]}
```

Setiap unduhan menulis `props/ATTRIBUTION.json` (penulis, lisensi, link model, `changed: true`). **Tempel `credits.txt` di deskripsi video.**

Di Blender:

```python
from engine_bpy.materials_hybrid import hybridize_hf_prop
car = hybridize_hf_prop(project_dir, "mobil_polisi", target_height=1.5, location=(30, 1.5, 0.012))
```

## Gaya tekstur: Linear vs Nearest (padanan snippet three.js)

Komentar "Gaya Hybrid" di snippet three.js (`LinearFilter` untuk objek utama, `NearestFilter` untuk prop piksel PSX) dipetakan ke tier engine:

| three.js | Blender (`hybridize_imported_glb`) | Kapan |
|---|---|---|
| `magFilter = LinearFilter`, `minFilter = LinearMipmapLinearFilter` | tier `photo` → `Cubic` (+ shading halus) | objek utama dekat kamera / dekat karakter Rocketbox |
| `NearestFilter` | tier `pixel` → `Closest` | prop piksel PSX bertekstur kecil (≤128 px): rambu, kardus, layar |

Jangan pakai `pixel` untuk tekstur besar (SimReady 1–2K): hasilnya noise/aliasing, bukan gaya PSX. Aturan dunia realistis tetap berlaku (`docs/lessons-learned.md`): prop dekat karakter = `photo`.

`MeshoptDecoder` + `GLTFLoader` hanya perlu di three.js untuk tier `glb/`/`objects/`; di Blender tidak dipakai karena tier `engine/` sudah tanpa meshopt.

## Uji visual di CI (HuggingFace hanya terjangkau dari CI)

```bash
bash tools/gh_support.sh cycle <proj> <branch> props_gallery '{"assets":"auto:simready,poly:4"}'
# atau langsung:
gh workflow run support.yml -f task=props_gallery -f samples=24 -f 'assets=auto:simready,poly:4'
gh workflow run support.yml -f task=props_gallery -f 'assets=poly:<slug>,simready:<id>:pixel'
```

Hasil di release `support-out`: `props_gallery_<run>_sheet.jpg` (render + lisensi + tri + status tekstur), `_fill.txt` (laporan per aset), `_audit.txt` (= `credits.txt`), `.zip`. Lihat gambarnya: **TEX HILANG** = tekstur tidak terbaca (jangan putus Base Color; periksa `image.packed_file`/`filepath`).

## Retro3DGraphicsCollection — katalog link (74 pack)

Repo ini **hanya README berisi link**; tidak ada file aset, dan repo tidak punya LICENSE. Pembukanya mengklaim semua pack boleh komersial tanpa atribusi/share-alike, tetapi itu klaim kurator — **lisensi sebenarnya ada di halaman tiap pack**. Unduhan itch.io butuh klik manual (tidak ada API terbuka), jadi: unduh pack → taruh `.glb`/`.fbx` di `props/` → cek lisensi halaman pack → masukkan ke `work/assets.json` sebagai `{"id": "...", "url": "..."}` hanya bila ada URL langsung.

Catatan gaya: pack ini asli PSX (poligon rendah, tekstur kecil) → cocok untuk tier `pixel`, tapi **jangan campur** dengan karakter Rocketbox foto-realistis tanpa menimbang aturan satu-gaya (`CLAUDE.md` aturan 3). Pakai sebagai latar jauh/prop piksel (rambu, layar, kardus), bukan kendaraan dekat karakter.


### Other Collections (1)

| Pack | Situs |
|---|---|
| [Classic64 Asset Library](https://craigsnedeker.itch.io/classic64-asset-library) | craigsnedeker.itch.io |

### Nature (12)

| Pack | Situs |
|---|---|
| [pine trees and rocks](https://nartier.itch.io/ps1-style-nature-assets) | nartier.itch.io |
| [fish and a raven](https://cokeenthusiast.itch.io/ps1-style-fish) | cokeenthusiast.itch.io |
| [PSX Tree Pack](https://elegantcrow.itch.io/psx-retro-style-tree-pack) | elegantcrow.itch.io |
| [wild bat models](https://obliviist.itch.io/ps1psx-style-wild-bats) | obliviist.itch.io |
| [alpaca & capybara models](https://obliviist.itch.io/ps1psx-style-alpaca-capybara-models) | obliviist.itch.io |
| [Retro Modular Hedge Maze](https://elegantcrow.itch.io/retro-modular-hedge-maze) | elegantcrow.itch.io |
| [Retro psx nature pack](https://elegantcrow.itch.io/retro-psx-nature-pack) | elegantcrow.itch.io |
| [modular hedges](https://valsekamerplant.itch.io/psx-style-hedges) | valsekamerplant.itch.io |
| [low poly PSX Tree](https://mextie.itch.io/low-poly-psx-tree) | mextie.itch.io |
| [PSX style house plants](https://valsekamerplant.itch.io/psx-style-house-plants-and-pots) | valsekamerplant.itch.io |
| [Retro Tree Pack](https://pizzadoggy.itch.io/retro-tree-pack) | pizzadoggy.itch.io |
| [Ultimate Retro Tree Pack](https://elegantcrow.itch.io/ultimate-retro-psx-tree-pack) | elegantcrow.itch.io |

### Contemporary (45)

| Pack | Situs |
|---|---|
| [urban kit(100 models)](https://kenney.nl/assets/retro-urban-kit) | kenney.nl |
| [mailbox](https://opengameart.org/content/low-poly-textured-mailbox) | opengameart.org |
| [brick building, concrete building, road, sidewalk](https://nartier.itch.io/ps1-style-industrial-buildings) | nartier.itch.io |
| [stiff chair](https://samybencherif.itch.io/uncomfortable-looking-yellow-chair) | samybencherif.itch.io |
| [cabinet](https://willffffffffff.itch.io/low-poly-cabinet) | willffffffffff.itch.io |
| [European small family car (1960s and 1970s)](https://ggbot.itch.io/psx-style-car) | ggbot.itch.io |
| [Train and Railway](https://ace-x6.itch.io/train-and-railway-ps1-style) | ace-x6.itch.io |
| [Modern Weapons](https://ace-x6.itch.io/modern-weapons-ps1-style) | ace-x6.itch.io |
| [Metal and Explosive Barrels](https://xiiixvv.itch.io/ps1-styled-barrels) | xiiixvv.itch.io |
| [Low-Poly M4A1](https://opengameart.org/content/low-poly-m4a1) | opengameart.org |
| [forklift, chain, hook, barreL](https://scoppio.itch.io/forklift-chain-hook-and-barrel) | scoppio.itch.io |
| [barrel](https://bvoigtlaender.itch.io/barrel) | bvoigtlaender.itch.io |
| [crate](https://retroarchy.itch.io/psx-style-crate) | retroarchy.itch.io |
| [Rural House Prefabs](https://ace-x6.itch.io/rural-house-prefabs-ps1-style) | ace-x6.itch.io |
| [German police officer, police car, and handgun](https://stephrobertgames.itch.io/german-police-officer-set) | stephrobertgames.itch.io |
| [German police officer alt](https://stephrobertgames.itch.io/german-police-officer) | stephrobertgames.itch.io |
| [Road barriers](https://retroarchy.itch.io/ps1-road-barriers) | retroarchy.itch.io |
| [Skyscrapers](https://elegantcrow.itch.io/retro-skyscraper-pack) | elegantcrow.itch.io |
| [Two dieselpunk tanks](https://chilly-durango.itch.io/2dieselpunktanks) | chilly-durango.itch.io |
| [Retro Modular House Pack](https://elegantcrow.itch.io/retro-modular-house-pack) | elegantcrow.itch.io |
| [3D Retro Shacks Shanties Sheds & Gantries](https://chilly-durango.itch.io/3dretroshacks) | chilly-durango.itch.io |
| [Low-Poly Glock Model](https://mextie.itch.io/low-poly-glock) | mextie.itch.io |
| [PS1 Heavy and Light Weapons Pack](https://ace-spectre.itch.io/ps1-heavy-and-light-weapons-pack) | ace-spectre.itch.io |
| [3D Retro Plumbing, Wiring & Machinery](https://chilly-durango.itch.io/3d-retro-plumbing-wiring) | chilly-durango.itch.io |
| [Double Barrel Shotgun Psx Style](https://cemckrc.itch.io/double-barrel-shotgun-psx-ps1-style) | cemckrc.itch.io |
| [Fps Arms Psx Style](https://cemckrc.itch.io/fps-arms-psx-style) | cemckrc.itch.io |
| [Pack of low poly psx style models](https://elbolilloduro.itch.io/paquete-de-modelos-low-poly-estilo-psx-2) | elbolilloduro.itch.io |
| [Retro house pack](https://elegantcrow.itch.io/retro-house-pack) | elegantcrow.itch.io |
| [Low poly asset pack](https://studionokoi.itch.io/low-poly-assets-1) | studionokoi.itch.io |
| [Retro Radio](https://aleksicluka.itch.io/low-poly-retro-radio) | aleksicluka.itch.io |
| [Old Wooden Stool](https://aleksicluka.itch.io/low-poly-old-wooden-stool) | aleksicluka.itch.io |
| [Unrigged cartoon woman](https://stephrobertgames.itch.io/cartoon-woman-retro-psx-low-poly) | stephrobertgames.itch.io |
| [Modular Vents](https://valsekamerplant.itch.io/psx-style-modular-vents) | valsekamerplant.itch.io |
| [80s style anime character](https://stephrobertgames.itch.io/anime-character-low-poly-psx) | stephrobertgames.itch.io |
| [PSX Paper Texures](https://opengameart.org/content/psx-paper-textures-32x32px) | opengameart.org |
| [lofi ordinary man](https://stephrobertgames.itch.io/lofi-ordinary-man) | stephrobertgames.itch.io |
| [modular fences](https://valsekamerplant.itch.io/psx-style-fences) | valsekamerplant.itch.io |
| [Sewers](https://elbolilloduro.itch.io/sewers) | elbolilloduro.itch.io |
| [Mine](https://elbolilloduro.itch.io/mine) | elbolilloduro.itch.io |
| [PSX style cones & barriers](https://valsekamerplant.itch.io/psx-style-barriers) | valsekamerplant.itch.io |
| [Modular Urban Pack](https://valsekamerplant.itch.io/psx-style-urban-stacked-pack) | valsekamerplant.itch.io |
| [Modular Retro FPS Kit](https://pizzadoggy.itch.io/modular-retro-fps-kit) | pizzadoggy.itch.io |
| [Retro Horror Item Kit](https://3dexter.itch.io/retrohorrorkit) | 3dexter.itch.io |
| [Psx style office items](https://valsekamerplant.itch.io/psx-style-opulent-office) | valsekamerplant.itch.io |
| [Ruined Campground asset pack](https://3dexter.itch.io/demolished-campground-environment) | 3dexter.itch.io |

### Fantasy (14)

| Pack | Situs |
|---|---|
| [medieval weapons](https://opengameart.org/content/ps1-medieval-weapons-sword-spear-shield-and-mace) | opengameart.org |
| [armored knight](https://scoppio.itch.io/fullplate-armor-knight) | scoppio.itch.io |
| [witch hat](https://opengameart.org/content/low-poly-witch-hat) | opengameart.org |
| [various retro textures](https://opengameart.org/content/various-retro-textures) | opengameart.org |
| [villager men](https://stephrobertgames.itch.io/villager-men-psxlowpoly-design) | stephrobertgames.itch.io |
| [modular castle kit](https://kenney.nl/assets/retro-medieval-kit) | kenney.nl |
| [Medieval/Fantasy Building Parts/Furnishings](https://chilly-durango.itch.io/medieval-building-parts) | chilly-durango.itch.io |
| [vase model](https://printer-not-found.itch.io/psx-pot) | printer-not-found.itch.io |
| [Bigfoot model](https://elegantcrow.itch.io/retro-rigged-bigfoot) | elegantcrow.itch.io |
| [retro modular dungeon tileset](https://valsekamerplant.itch.io/retro-modular-dungeon-tileset) | valsekamerplant.itch.io |
| [Funny Sorcerer Retro 3D Character](https://stephrobertgames.itch.io/funny-sorcerer-retro-3d-character-psx-n64) | stephrobertgames.itch.io |
| [PSX Style Biblically Accurate Angel (Throne)](https://taogyre.itch.io/ps1psx-style-biblically-accurate-angel) | taogyre.itch.io |
| [PSX/PS1 Biblically Accurate Angel (Seraphim)](https://taogyre.itch.io/psxps1-biblically-accurate-angel-seraphim) | taogyre.itch.io |
| [PSX style modular medieval buildings](https://valsekamerplant.itch.io/psx-style-going-medieval) | valsekamerplant.itch.io |

### Other (2)

| Pack | Situs |
|---|---|
| [32x32 prototype textures](https://opengameart.org/content/prototype-textures-32x32px) | opengameart.org |
| [Complete PSX UI](https://rohhsa.itch.io/free-psx-ui) | rohhsa.itch.io |

Shader & tutorial (bukan aset): `DaveFace/UnrealRetroShaders`, daftar shader per-engine di issue #43 repo Retro3D.
