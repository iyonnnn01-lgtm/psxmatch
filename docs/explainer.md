# Video penjelasan (explainer / rekonstruksi)

Untuk permintaan seperti "bagaimana piramida dibangun", "rekonstruksi kejadian", atau "simulasi ...": satu hal
dijelaskan berurutan, dengan figur manekin, label, lintasan, dan angka di layar. Semua aturan v35 tetap berlaku
(zero hard cut, zero template, anti-gore, -14 LUFS).

## Struktur cerita (35 detik)
1. **Hook (0–5 dtk):** pertanyaan atau klaim sebagai judul besar, objek yang dijelaskan langsung terlihat.
2. **3–4 langkah:** tiap langkah = satu lokasi/sudut, satu judul bernomor (1–5 kata), satu visual utama, satu angka
   atau label. 6–8 detik per langkah.
3. **Penutup:** angka total atau fakta mengejutkan, lalu kamera kembali ke framing awal (mudah di-loop).

Tiap perpindahan memakai link sah (`zoom_through`, `whip`, `sky`, `trigger`, `impact_glitch`).

## Fakta
- Cari dan cocokkan angka sebelum ditampilkan. Tulis `±` untuk perkiraan.
- Yang masih diperdebatkan diberi label ("teori", "diduga"), jangan ditampilkan sebagai kepastian.
- Simulasi/rekonstruksi adalah ilustrasi; untuk kejadian nyata sebut demikian dan jangan menuduh orang yang bisa
  dikenali. Korban dan kekerasan tidak ditampilkan.

## Kit (`engine_bpy/explainer_kit.py`)
| Fungsi | Guna |
|---|---|
| `spawn_step_title(cam, teks, f0, f1, index=)` | judul langkah di atas layar (16 huruf/baris, 14 bila bernomor) |
| `spawn_counter_hud(cam, [teks...], f0, f1, ny=)` | angka besar yang berganti (mis. TARIKAN 100% → 50%) |
| `spawn_timestamp_hud(cam, f0, f1, start_hms=)` | cap waktu `REC 02:15:07` untuk rekonstruksi kejadian |
| `spawn_label(nama, teks, pos, cam, f0, f1, px_m=)` | plat teks melayang; `px_m ≈ 0,0026 × jarak kamera` |
| `spawn_marker(nama, pos, nomor, cam, f0, f1)` | penanda bernomor (bisa jadi portal `zoom_through`) |
| `spawn_path_trail(titik, f0, f1)` | garis lintasan yang tergambar bertahap |
| `spawn_highlight_ring(nama, pusat, radius, f0, f1)` | cincin sorot |
| `recon_mannequin(rig, peran)` | figur satu warna: `guide`, `worker`, `overseer`, `neutral` |
| `high_angle(...)`, `explain_leg(...)` | pose kamera peta → detail |
| `crisp_camera(cam)` | **wajib**: matikan DOF agar overlay dan label tajam |

Prop sejarah/teknik ada di `engine_bpy/explainer_props.py` (pasir, balok, piramida bertingkat, tanjakan, kereta
luncur, tali, jalur basah). Tema lain: tulis prop prosedural baru dengan gaya yang sama atau ambil bentuknya saja
(aturan aset luar). Preset gerak tambahan di `pose_kit`: `present`, `hit`, `pull`, `push` (dan `walk`; pakai hanya bila aksinya
memang butuh tangan, lihat "Gerak karakter");
`z_of_xy=fungsi` membuat karakter naik tanjakan (fungsi mengembalikan tinggi **lantai**; offset kaki rig ditangani pose_kit).
Label otomatis digeser agar tidak terpotong tepi layar: buat label **setelah** kamera dianimasikan.
Periksa frame tengah tiap transisi; bila karakter menutupi layar setelah `zoom_through`, naikkan `emerge_ratio` (mis. 0.75).

Glyph pixel: huruf A–Z, 0–9, `: ? ! $ - . , / % + ± = > ( ) ' *`. Karakter lain tampil kosong.

## Bisa dipahami tanpa suara (anak kecil pun paham)
Pakai bila penonton harus mengerti dari gambarnya saja.
- **Satu shot = satu ide**, diperagakan dengan aksi besar: sebab lalu akibat (dipukul → retak → lepas).
- **Bandingkan dengan benda yang dikenal** (balok vs 2 mobil), dan **salah vs benar** (pasir kering ✗, pasir basah ✓).
- Teks cukup 1–2 kata besar (`SIRAM!`, `BERAT!`); jangan kalimat.
- Kemajuan cerita terlihat lewat `progress_bar` (ikon langkah: sekarang oranye, selesai ✓).
- Sesuatu harus bergerak atau membentur setiap 1–3 detik; tiap benturan diberi debu/percikan, guncangan kecil, dan SFX pada frame yang sama.
- Perpindahan tidak boleh berhenti di layar kosong lebih dari ±0,5 detik.

### Kit gerak (`engine_bpy/fx_kit.py`)
| Fungsi | Guna |
|---|---|
| `icon_hud` / `icon_world` | ikon `check`, `cross`, `question`, `exclaim`, `drop`, `hammer`, `ramp`, `pyramid`, `star` |
| `big_word(cam, kata, f0, f1, sub=)` | kata besar berkontur yang muncul membal; `sub=` untuk "(DIDUGA)" |
| `progress_bar(cam, ikon, states=)` | baris ikon langkah di atas layar |
| `gauge(cam, label, nilai, warna, f0, f1)` | meteran (mis. tenaga besar vs kecil) |
| `burst` / `stream` | debu, percikan, konfeti, air, serpihan / curahan air |
| `drop_bounce` / `arc_move` | jatuh membal (squash) / lompatan melengkung |
| `shake(cam, frame)` | guncangan saat benturan |
| `follow_hand(obj, rig, ...)` | alat mengikuti tangan (palu, kendi) |

Pose tambahan: `smash` (ancang-ancang lalu pukul di `beats`), `strain`, `pour`.
Menarik dan mendorong beban (terbaca jelas dari samping): `haul` / `shove` (bergerak `start_xy`→`end_xy`) dan
`tug` / `brace` (di tempat, bebannya macet). Untuk `haul`/`tug`, ujung tali dipasang di genggaman: ±0,20 m di
belakang posisi kaki, tinggi 0,87 m, sisi dekat kamera. Pendorong berdiri ±0,9 m dari muka balok. Hindari
`pull`/`strain` bila dilihat dari samping: tangannya di depan wajah, terlihat seperti bertepuk tangan.
Prop tambahan di `explainer_props`: UFO, mobil mainan, timbangan (`BalanceScale`), palu, pahat, kendi, batu puncak,
gundukan pasir, retakan, panah chevron.

## Gaya kartun (opsional, video penjelasan saja)
Untuk penonton anak-anak atau bila pengguna memberi contoh kartun bergaris hitam. Karakter dibuat prosedural (tanpa
Rocketbox), dunia memakai warna datar dua tingkat + garis Freestyle, render bebas noise dan cepat (≤8 sampel).

| Langkah | Panggilan |
|---|---|
| Di awal `build_world` | `toon_kit.setup(scene)` (menggantikan `apply_psx_mood`) |
| Pemeran di `src/cast.py` | `toon_char.build_toon_character(cid, outfit="worker"\|"guide"\|"boss", head="short"\|"band"\|"cap"\|"nemes", ...)` |
| Hiasan latar | `toon_kit.add_palm` / `add_rock` / `add_jar` / `add_basket` / `add_tuft` / `add_dune` / `add_cloud` / `scatter_pebbles` |
| Bayangan | `toon_kit.blob_shadows({cid: armature}, warna, f0, f1)` |
| Paling akhir | `toon_kit.finish(scene, cam)` |

- Nama tulang sama dengan `pose_kit`, jadi preset gerak langsung jalan. Kosongkan `rocketbox_characters` dan
  `rocketbox_animations` di `work/assets.json`.
- **Pakaian mengikuti latar.** Mesir kuno: `outfit="worker"|"guide"|"boss"`, `head="nemes"|"band"`. Masa kini:
  `outfit="casual"` + `head="ballcap"`, warna lewat `cloth`, `pants`, `shoes`, `apron=` (celemek); las:
  `welding_mask(rig, cid, f_on, f_off)`. Latar lain perlu fungsi pakaian baru di `toon_char.py`.
- Wajah polos (hidung + telinga) secara default; `face="expressive"` + `set_face(rig, [(frame, mood)])` bila perlu mata
  dan mulut.
- Ikon, bilah langkah, meteran, dan angka otomatis versi halus (`toon_hud`) setelah `setup`. Jangan pakai `big_word`
  (huruf pixel); teks cukup lewat caption.
- **Caption satu baris, maksimal 3 kata.** `work/words.json`:
  `{"style": "toon", "phrases": [{"s": 0.07, "e": 1.13, "t": "Siapa yang buat?"}]}`.
  `captions.py` menolak frasa > 3 kata atau waktu yang bertumpuk. Letaknya y≈1450, jadi HUD bawah taruh di `ny` ≤ 0,11.
- Objek yang sebagian tertanam di tanah bisa tergaris di bagian tersembunyinya: buat kubah (`add_dune`), bukan bola.
- Hiasan jangan berada di antara kamera dan aksi (termasuk selama gerak transisi); periksa still tiap lokasi.
- Sebelum menyatakan selesai, buat lembar kontak tiap 10 frame dari video jadi dan periksa semuanya.
- `add_zoom_through_link` mengarahkan kamera ke `portal_point` mulai dari frame tombol terakhir: tahan posisi
  dengan tombol tambahan beberapa frame sebelum link bila adegan terakhir perlu terlihat utuh.

## Gerak karakter (wajib)
Gerak yang terus-menerus mengangkat tangan terlihat tidak wajar dan mengganggu penjelasan.

- **Lengan turun santai sebagai bawaan.** Tangan hanya naik bila ada benda yang sedang dipegang atau dikerjakan.
- Jangan pakai `point`, `cheer`, `present`, `shrug`, `wave`, `panic`, atau `hold_up` sebagai pengisi waktu diam.
  Reaksi diperagakan dengan **menoleh, mengangguk, menggeleng, jongkok, mundur, dan berjalan**.
- Pakai preset `work` lewat `engine_bpy/choreo.py` (contoh di docstring modul):

| Fungsi | Guna |
|---|---|
| `path(holds)` | posisi berdiri per rentang frame; di antaranya karakter berjalan |
| `facing(keys, xy, speed)` | arah badan; saat berjalan menghadap arah jalan |
| `looks(keys, default)` | titik yang ditatap (kepala menoleh mulus) |
| `hands(tasks)` | tangan memegang titik dunia (IK), naik dan turun halus |
| `work(f0, f1, ...)` | segmen `animate_sequence`, plus `crouch`, `lean`, `nods`, `shakes` |
| `reach_report(errors, tasks)` | jarak genggaman ke benda; harus < 0,03 m |

- **Alat tidak boleh melayang sendiri** (rol cat, bor, stang las, piring): posisi alat dan genggaman memakai
  fungsi yang sama.
- Kaki dikunci otomatis (`engine_bpy/footplan.py`): telapak menapak sampai gilirannya melangkah, berbalik pun
  dengan langkah kecil. Berlaku untuk `work`, `walk`, `push`, `pull`, `shove`, `haul`, `brace`, `tug`, `strain`.
  Segmen di tangga/tanjakan (`z_of_xy`) tidak dikunci; matikan per segmen dengan `plant=False`.
- Genggaman diberi arah: `(f0, f1, "R", titik, ramp, "side"|"top"|"under")`.
- `work` sendiri menambahkan ancang-ancang, ayunan lanjutan, badan yang ikut condong/memutar saat bekerja, serta
  gerak hidup saat diam (pindah tumpuan, melirik, bernapas). `pant` (0..1) = ngos-ngosan.
- Perpindahan posisi mendadak (lompatan > 0,15 m dalam 1 frame) hanya boleh di balik transisi kamera.
- Jarak dua baris posisi harus masuk akal: kecepatan jalan wajar 0,02–0,045 m/frame.
- Posisikan karakter di dekat bendanya; bila `reach_report` besar, pindahkan posisi berdiri atau tambah `crouch`.
- Buat karakter (dan animasikan) **sebelum** membangun dunia: posing di adegan berisi ribuan objek bisa > 10 menit.

### Cek otomatis sebelum render
```bash
blender --background --python pose_check.py -- --project .
```
`CUT` karakter di tepi layar, `HIGH` tangan setinggi bahu (tiap rentang harus ada alasannya), `JERK` sentakan
tangan, `SLIDE` kaki meluncur, `FREEZE` diam membeku > 1,5 dtk. Rentang di tengah transisi kamera boleh diabaikan;
selain itu perbaiki.

### Caption dan transisi
Caption yang menyebut benda ("Itulah raknya.") harus selesai **sebelum** kamera `sky`/`whip` meninggalkan benda
itu; kalau tidak, tulisannya tampil di atas langit kosong. Geser awal link ke setelah akhir frasa, lalu geser
juga perpindahan posisi karakter, `SHOTS`, dan SFX yang menempel di transisi itu.

## Dunia kartun prosedural (`engine_bpy/toon_world.py`)
Gaya sama dengan `toon_kit` (warna rata, garis hitam), semuanya dibentuk dari kode dan `seed`.

```python
from engine_bpy import toon_kit as toon, toon_world as world
toon.setup(scene, sky_hex=world.SKIES["pagi"])        # pagi | siang | sore
...                                                    # pemeran + animate_sequence DULU
world.build_theme("taman", seed=3, keep_clear=[(0, 0, 2.0, 1.5)])   # halaman | taman | desa | pantai
toon.finish(scene, cam)
```

| Fungsi | Isi |
|---|---|
| `build_theme` | dunia lengkap: tanah, bukit/laut, awan, pohon, rumah, rumput, bunga, kolam, kupu-kupu |
| `foliage`, `scatter` | rumput/bunga/daun ber-instancing (Geometry Nodes) yang bergoyang tertiup angin |
| `water_material`, `pond`, `sea` | air kartun bergerak; kolam dengan batu, teratai, alang-alang, bebek |
| `tree` | "round", "fruit", "pine", "palm", dengan daun yang bergoyang |
| `house`, `hills`, `path_stones`, `butterflies` | rumah berparameter, bukit latar, batu pijakan, kupu-kupu |

Aturan pakai:
- Isi `keep_clear` dengan elips `(x, y, jari_x, jari_y)` untuk semua area aksi, termasuk jalur jalan pemeran.
- Instance **tidak diberi garis** (ribuan garis membuat gambar hitam); benda besar tetap bergaris.
- Jangan memberi garis Freestyle pada bidang raksasa (bukit, tanah): garisnya bisa menembus permukaan lain.
- Susun untuk bingkai tegak: benda penting dalam ±3,5 m dari tengah. Selalu render 1 frame per lokasi dan lihat.
- Tema baru: tambah entri di `THEMES` dan cabang di `build_theme`, gunakan fungsi yang sudah ada.

## Pengecualian dari gaya v35 (hanya untuk video penjelasan)
- Figur manekin satu warna (`recon_mannequin`) menggantikan baju foto Rocketbox.
- DOF dimatikan.
- Gaya kartun di atas: view `Standard`, Freestyle ON, tanpa Rocketbox.

Bila pengguna minta video cerita biasa, aturan gaya v35 yang berlaku.

## Jebakan yang sudah ketemu
- Bangun semua karakter di origin `(0,0,0)`; `animate_sequence` yang menaruhnya (lessons-learned §15).
- Judul dan label tinggi bisa bertabrakan: jangan tampilkan label puncak objek bersamaan dengan judul 2 baris.
- Sim fisika (cairan, asap, rigid body) belum didukung render 20 chunk: perlu langkah bake dulu. Untuk sekarang
  animasikan dengan keyframe.
