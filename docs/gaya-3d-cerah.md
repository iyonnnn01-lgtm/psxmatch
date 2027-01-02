# Gaya "3D cerah" (video penjelasan yang ramah anak)

Dipakai bila pengguna meminta video penjelasan bergaya referensi "Easy Explainer": dunia 3D terang, karakter halus
berproporsi wajar, satu take, penampang dan diagram, caption pendek berwarna. Gaya ini adalah **pengecualian gaya**
dari aturan PSX/Rocketbox, hanya untuk video penjelasan. Aturan lain tetap berlaku (zero hard cut, zero template,
anti-gore, gerak karakter wajar, verifikasi gambar).

Yang ditiru hanya **teknik penyuntingan**. Jangan menyalin gambar, karakter, logo, atau teks milik video referensi.

## 1. Hasil bedah 10 video referensi

Semuanya 1080×1920, 47–76 detik (angka di bawah adalah perkiraan dari pengamatan 10 video, bukan standar baku).

| Aspek | Temuan |
|---|---|
| Latar | langit gradasi biru dengan awan, kabut jarak, gunung/bukit berlapis, rumput dan pohon lebat; tempat lain = penampang bawah tanah atau studio gelap berpetak |
| Pencahayaan | matahari hangat terang, bayangan lembut, warna jenuh, tidak ada sudut yang gelap pekat |
| Karakter | manusia halus bergaya avatar game, wajah sederhana, proporsi orang sungguhan, pakaian sesuai pekerjaan/latar |
| Sudut kamera | 3/4 dari atas (±25–45°), sudut rendah untuk benda besar, makro, tegak lurus dari atas, tampak samping datar untuk penampang |
| Gerak kamera | hampir tidak pernah diam: orbit pelan, dorong, tarik, naik-turun |
| Pergerakan objek | benda jatuh lalu menyusun diri, memantul dan gepeng, muncul "pop", debu, cipratan, runtuh, cincin riak/sonar |
| Transisi | 9 dari 10 video satu take; pindah tempat dengan terbang ke bawah tanah, tertutup awan, morph, atau masuk ke diagram |
| Efek visual | panah berjalan di pipa/aliran, panah berdenyut, lintasan putus-putus, angka dan meter bergerak, label bergaris penunjuk |
| Detail animasi | selalu ada yang bergerak di latar (air, awan, daun, partikel) selain aksi utama |
| Kehalusan | tanpa potongan kasar; setiap gerak diberi percepatan dan perlambatan |
| Mode | dunia normal, penampang, studio diagram, sisipan lingkaran (belum dibuat di engine) |
| Caption | 2–3 kata, ganti seketika, putih tebal bergaris gelap, satu kata kunci berwarna, di ±72% tinggi |
| Suara | narasi padat (±3,7 kata/detik), musik latar, efek suara pada hampir tiap aksi |

## 2. Membuatnya dengan engine

| Kebutuhan | Modul |
|---|---|
| langit, awan, matahari, kabut, material | `engine_bpy/cerah_look.py` (`setup(scene, "siang")`; juga sore, mendung, malam) |
| tanah, rumput instancing, pohon, batu, air bergerak, rumah, pagar, sumur, gunung, penampang tanah | `engine_bpy/cerah_world.py` |
| kamera satu take, jatuh/pop/menyusun diri, partikel, cincin, hujan, panah alir, transisi awan, label | `engine_bpy/cerah_anim.py` |
| karakter halus ber-rig yang bisa memakai `choreo` | `engine_bpy/cerah_char.py` (`build_character`) |
| caption berwarna dan label penunjuk | `tools/captions.py` gaya `cerah` |

Semua prosedural kecuali model karakter.

### Karakter

Sumber: **Quaternius "Smooth"** dari HuggingFace `codepawl/quaternius-glb` (CC0, ber-rig, ringan). Contoh id:
`animatedmen__Smooth_Male_Casual`, `animatedmen__Smooth_Male_Shirt`, `animatedwomen__Smooth_Female_Casual`.
HuggingFace diunduh di CI lewat `work/assets.json`:

```json
{"rocketbox_characters": [], "rocketbox_animations": [], "characters": [],
 "props": [{"source": "quaternius", "id": "animatedmen__Smooth_Male_Casual",
            "as": "animatedmen__Smooth_Male_Casual", "style": "photo"}]}
```

Lalu `build_character(project_dir / "props" / f"{id}.glb", "petani", hat="caping", shirt="#e4742c", ...)`.
Warna kulit, rambut, baju, celana, sepatu, dan topi (`caping`, `helm`, `topi`) diatur per latar. Model lain dari sumber
yang sama perlu diperiksa dulu dengan tugas `char_probe` (workflow `support`), karena nama tulang bisa berbeda.
Bila butuh wajah foto, pakai Rocketbox seperti gaya biasa.

### Urutan membangun adegan

1. `look.setup` → dunia (`cerah_world`) → benda yang bergerak (`cerah_anim`) → pemeran (`build_character` + `choreo`).
2. `CameraPath(CUT, jumps=[...]).compute(total).bake(cam, tgt, total)`; setiap `jump` WAJIB diberi `cloud_wipe`.
3. `Hud(route, total).label(f0, f1, titik, "JUDUL", "ISI", dx=..., dy=...)` lalu `hud.save(project_dir / "work/hud.json")`.
4. `work/words.json`: `{"style": "cerah", "y": 0.724, "phrases": [{"s": 0.1, "e": 1.4, "t": "Dari *hujan*!"}]}`.
   `*kuning*` = kata kunci, `~biru~` = air/udara, `!merah!` = bahaya.

## 3. Aturan isi (supaya anak kecil paham)

- Setiap kalimat narasi punya **satu aksi yang terlihat** pada saat kalimat itu diucapkan. "Digali" berarti terlihat
  menggali; "direbus" berarti terlihat panci mendidih.
- Sebab lalu akibat, urut: jangan tampilkan hasil sebelum prosesnya (sumur belum berisi air sebelum digali).
- Satu label per benda, paling banyak dua-tiga label bersamaan, tidak menutupi benda maupun caption.
- Benda penting tidak berada di belakang caption (sekitar 68–78% tinggi layar).
- Angka diverifikasi dan diberi `±`; yang diperdebatkan ditulis "diduga"; tanpa adegan kekerasan.

## Menambal sebagian video

Kalau hanya beberapa detik yang salah, isi input `total` workflow `render` dengan rentang frame
(`527-553,647-673`). Hasilnya video berisi rentang itu saja; sambungkan ke video penuh dengan ffmpeg:

```bash
python3 tools/patch_video.py penuh.mp4 tambalan.mp4 527-553,647-673 hasil.mp4
```

## 4. Periksa sebelum render penuh

- `python pose_check.py --project .` bersih (CUT, HIGH, JERK, SLIDE, FREEZE).
- `route.max_still()` kecil (kamera tidak diam lebih dari ±1 detik).
- Render 1 frame per adegan di resolusi kecil, **lihat** gambarnya, baru render penuh di CI.
- Benda yang dibicarakan ada di layar (hitung dengan `route.project(frame, titik)` bila ragu).
