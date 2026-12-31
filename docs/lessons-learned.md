# Aturan Pra-Render & Pelajaran dari Kesalahan Nyata (v35)

Setiap aturan di sini berasal dari kesalahan yang benar-benar terjadi saat menguji skill ini. Tujuannya: bug ketahuan **sebelum** memakai satu putaran CI (±15 menit), bukan sesudahnya.

## 0. Urutan kerja wajib
1. **Cek lokal dulu** (`bpy` lokal, 1 frame per lokasi, ≤ 24 sampel, resolusi kecil). Aset Rocketbox/MPFB hanya ada di CI, tetapi koordinat, tata letak, material, pencahayaan, dan framing bisa diperiksa lokal.
2. **CI untuk sampel rendah** (`samples=24`) bila ingin memeriksa karakter. Gunakan 64 sampel hanya untuk hasil akhir.
3. **Lihat gambarnya.** Status CI `success` bukan bukti gambar benar. Periksa checklist di bagian 9.

## 1. Diagnosa sebelum mengubah
- Warna aneh = tanda masalah data, bukan masalah shader. **Putih polos** = Base Color terputus dari texture. **Magenta/ungu pekat** = texture hilang (file tidak ada).
- Sebelum menyentuh material, cetak dulu: `image.filepath`, `image.has_data`, `packed_file`, dan isi `images[].uri` di JSON GLB.
- Jangan pernah "memperbaiki" texture hilang dengan memutus link Base Color. Putusan itu membuat model putih. Gunakan texture yang benar, atau fallback eksplisit (`missing_tex_colors`).
- Setiap GLB dengan texture eksternal (`Textures/colormap.png`) harus ikut mengunduh texture-nya. `fetch_cc0_library.py` sekarang melakukannya otomatis; jangan menghapus langkah itu.

## 2. Pemisahan lokasi (jangan saling menimpa)
- Dunia luar (jalan, rumput, garis marka) **tidak boleh** berada di footprint ruangan. Beri jarak minimal 15 m di sumbu X antara tepi ruangan dan tepi jalan.
- Tanah/ground ditaruh di `z = -0.03` supaya tidak z-fighting dengan lantai interior di `z = 0`.
- Sebelum render, hitung tumpang tindih bounding box antar-lokasi. Jika ada, geser lokasinya.

## 3. Geometri dunia
- Permukaan yang ditinggikan (trotoar, panggung, kerb) harus **balok bertebal**, bukan plane. Plane yang melayang meninggalkan celah hitam di bawahnya.
- Jangan menaruh objek dengan `location z = 0` di atas permukaan yang lebih tinggi (uang di trotoar `z = 0.14`, mobil di aspal `z = 0.012`).
- Karakter harus menapak: ukur z-minimum mesh, bukan mengandalkan origin armature.

## 4. Gaya satu dunia (realistis)
- Semua prop utama di dekat karakter Rocketbox/MPFB harus selaras gayanya. Jangan memakai GLB low-poly (Kenney) untuk mobil atau prop pahlawan; gunakan `world_realism.py` (`build_realistic_sedan`, `build_street_ground`, `spawn_grass_tufts`).
- Tidak ada rumput kartu-pixel, latar LED kotak-kotak, atau tekstur `Closest` pada prop yang dilihat dekat. `Closest` hanya untuk elemen layar/LED yang memang berpiksel.
- Material world-space (`Geometry.Position`) untuk plane besar yang diskalakan non-uniform, supaya texture tidak melar.

## 5. Framing kamera 9:16
- Blender memakai `sensor_fit = AUTO`; pada potret, sensor 36 mm dipasang ke sisi **vertikal**. Dengan lensa 26 mm: FOV vertikal ≈ 69,5° dan **FOV horizontal ≈ 42,7°**.
- Lebar yang terlihat = `2 · jarak · tan(21,35°)` ≈ `0,78 · jarak`. Jarak minimal tanpa margin = `lebar subjek × 1,28`; tambahkan margin 20%.
- Contoh: mobil 4,9 m → jarak ≥ 7,5 m. Jangan coba-coba di CI; hitung, lalu cek satu still lokal.
- Castsheet: bingkai dari bounds mesh karakter (tengah tinggi, jarak `max(3,2; tinggi × 1,9)`), jangan memindah armature.

## 6. Pencahayaan
- Interior **wajib** punya lampu ruangan (plafon + jendela). Tanpa itu, GI di ruang tertutup gelap total.
- Ubah energi lampu bertahap (kali 1,5–2), lalu ukur kecerahan frame lokal. Mengubah 3× sekaligus membuat overexposed.
- Tone mapping default `AgX`, bukan `Standard`.

## 7. Disiplin kode saat menyunting engine
- Jangan memakai `str.replace` global pada kode. Satu penggantian bisa mengenai beberapa tempat (kasus `NameError: roughness`). Pakai edit yang unik, atau periksa jumlah kemunculan sebelum menulis (`assert s.count(old) == 1`).
- Setelah setiap edit: `python -m py_compile`/AST pada semua `engine_bpy/*.py`, lalu **import test lokal** di `bpy`. Tangkap nama tak terdefinisi dengan `pyflakes` bila tersedia.
- Jangan mengakses objek `bpy` sesudah `bpy.data.objects.remove(...)` (`StructRNA ... has been removed`). Bangun daftar baru yang tersisa dulu, baru hapus.
- Saat menambah node di dalam loop atas `nt.nodes`, iterasi pada `list(nt.nodes)`.
- Salinan file ke proyek: pakai path absolut, lalu `diff -rq <skill>/engine_bpy <proyek>/engine_bpy` harus kosong **sebelum** `git push`. Satu push pernah naik tanpa perbaikan karena `cd` relatif salah.

## 8. Blender 5.x
- Glare: opsi menjadi input socket. Komposit: `CompositorNodeComposite` hilang (pakai Group Output + socket Image). Action: `action.fcurves` hilang (pakai `compat.iter_fcurves`).
- Paksa `render.compositor_device = "CPU"` dan pasang `libegl1` di runner; tanpa itu proses abort (exit 134).
- Impor Rocketbox menyertakan mesh bantu `Icosphere`; buang sebelum mengukur proporsi, atau karakter ditolak sebagai "chibi".
- Aset MPFB menempel di **tail** tulang kepala (ujung tengkorak); pasang mata/topi/kacamata dari geometri mesh, bukan dari bone.

## 9. Checklist verifikasi gambar (wajib sebelum menyatakan selesai)
- [ ] Lantai/tanah terlihat benar (bukan aspal di dalam ruangan, tidak ada garis asing).
- [ ] Tidak ada warna putih polos atau magenta pada model.
- [ ] Tidak ada objek melayang, tenggelam, atau celah hitam di bawah permukaan.
- [ ] Subjek utama utuh di dalam frame 9:16 (tidak terpotong).
- [ ] Gaya konsisten: karakter dan prop sama-sama realistis.
- [ ] Eksposur wajar: tidak gelap total, tidak terbakar.
- [ ] Castsheet menampilkan seluruh badan dan kaki menapak.

## 10. Alur CI yang efisien
- `stills` dan `castsheet` boleh didispatch bersamaan (job terpisah).
- `stills` di `support.yml` sudah dipecah **satu runner per frame** (maks. 20 sekaligus, 4 vCPU per runner) lalu digabung; `local_check.sh` menjalankan cek lokal (Gate 0).
- Workflow baru di branch non-default tidak bisa di-dispatch (404). Tambahkan task ke workflow yang sudah ada.
- Di sandbox, unduh artefak lewat REST (`gh api -H "Accept: application/octet-stream" .../releases/assets/<id>`), bukan `gh release download` (GraphQL diblokir proxy).
- Skrip polling ditulis sebagai file `.py`, bukan one-liner dengan kutip bersarang.
- Token akses (PAT) ditempel di chat harus dicabut setelah selesai, dan hanya dipakai lewat variabel lingkungan per perintah, tidak pernah ditulis ke file.

## 11. Aset luar (HuggingFace / pack lokal)
- Sumbernya **bukan CC0**: SimReady CC BY 4.0, Poly CC BY 3.0 (penulis per model), 0 A.D. CC BY-SA 3.0 (share-alike; diizinkan, `PSX_DENY_SA=1` memblokir). `fetch_hf_assets.py credits` menghasilkan teks kredit; pemilik video menempelnya sendiri di deskripsi.
- Untuk Blender pakai tier `engine/<id>/<id>.glb`. Tier `glb/`, `objects/`, `mobile/`, `lods/`, `*_ktx2` memakai meshopt/KTX2/WebP dan tidak terbaca importer bawaan.
- HuggingFace tidak terjangkau dari sandbox; cari, unduh, dan uji lewat CI (`support.yml` task `props_gallery`, spec `search:<kata>:<sumber>:<n>`), lihat sheet-nya sebelum memakai aset.
- Default gaya `skill`: ambil BENTUK saja, material diganti ke gaya skill (`engine_bpy/asset_restyle.py`). `photo`/`pixel` hanya bila tekstur aslinya perlu; `pixel` hanya untuk tekstur kecil.
- Anggaran 15.000 tri per prop otomatis (`max_tris`). Decimate pada GLB hasil impor **wajib didahului weld vertex** (glTF memecah vertex di jahitan UV); tanpa itu mesh robek jadi bercak/lubang — ditemukan lewat uji ico-sphere 82 rb tri.
- Prop luar di adegan: periksa dulu apakah berada di bidang kamera (uji pertama: kursi, peti, dan van tidak terlihat sama sekali; pagar setinggi 1 m di 2,5 m dari kamera menutup separuh frame). Letakkan latar jauh di belakang subjek.
- Pack lokal (Retro3D/itch.io): `import-pack` dengan lisensi dari halaman pack; `.fbx/.obj` dikonversi ke `.glb` dulu.

## 12. Pose & animasi karakter Rocketbox
- Sumbu lokal bone Rocketbox berbeda dari rig lain: rotasi Euler di sumbu lokal membuat karakter terbalik atau tangan terentang. Arahkan bone ke **vektor arah dunia** (kepala bone -> kepala anak bone), bukan memutar sumbu.
- Panjang tungkai/lengan diukur dari posisi dunia kepala bone ke kepala anak bone, bukan dari `bone.length` (salah 38 m pada uji pertama).
- Leher/kepala diarahkan relatif terhadap arah REST, bukan ke "atas" dunia; kalau tidak kepala menengadah.
- Hapus `animation_data` rig sebelum keyframe, atau aksi bawaan (A-pose) menimpa pose.
- Setelah duduk, jangan pakai preset `talk` berdiri (karakter berdiri di atas kursi); pakai `sit_talk`.
- `motion_check` pada `anim_preview` bisa menandai lonjakan di frame terakhir klip (zoom/kecepatan kamera berubah di akhir); cek dulu apakah frame itu bagian dari link kamera atau ujung klip sebelum mengubah animasi karakter.

## 13. Render penuh end-to-end (uji 120 frame, 1080×1920)
- Pipeline `render.yml` (plan → 4 chunk paralel → stitch → publish) berjalan benar: 120 frame, 30 fps, H.264 + AAC, dua lokasi terender, QA sheet dan laporan terbit. Waktu nyata per chunk 30 frame (runner 4 vCPU, 24 sampel): jalan raya ±25 menit, kantor ±40–60 menit, kantor + wipe ±90 menit; total 4 detik 1080p ≈ 1,5 jam. Rencanakan dalam jam, bukan menit; cek lokal 1 frame dan `stills` dulu, render penuh hanya sekali.
- `freezedetect` menandai bagian jalan raya (kamera dan mobil diam). Adegan uji memang tak bergerak; di video nyata setiap shot butuh gerak (kamera, karakter, atau gag) agar tidak dianggap beku.
- `blackdetect` menandai ±0,1 s hitam pada transisi wipe (disengaja); selebihnya tidak ada frame hitam.
- Loudness mengikuti `mix_final.wav`; `stitch.sh` tidak menormalkan. Normalisasi -14 LUFS dilakukan saat membuat mix (docs/audio.md); nada uji pelan menghasilkan -42 LUFS.
- Kredit aset HuggingFace sekarang dibuat otomatis (`credits.txt` dari `props/ATTRIBUTION.json`) dan ikut di laporan QA; `credits.txt` yang di-commit tetap diutamakan.

## 14. Karakter berjalan, belok, dan kamera pengikut (video contoh 35 detik)
- Armature Rocketbox bisa ber-`rotation_mode` QUATERNION, sehingga `rotation_euler.z` tidak berpengaruh: karakter berlari menyamping menghadap kamera. `animate_sequence` sekarang memaksa `XYZ` dan mencetak `[POSE] ... rotation_mode=`; rig cadangan lokal tidak memperlihatkan bug ini, jadi **cek arah hadap di still CI**, bukan di lokal.
- Gerak jalan memakai profil kecepatan trapesium (`_ease_profile`) dan fase langkah dari jarak tempuh, sehingga kaki tidak meluncur. Belokan dihaluskan (maks 0,30 rad per key).
- Kamera pengikut: 3 keyframe Bezier tertinggal dari subjek yang kecepatannya di-ease. Key kamera setiap ±8 frame dari fungsi posisi subjek yang sama, dan taruh titik bidik di tengah antara dua karakter.
- Dua papan LED harus memakai `name=` berbeda; kalau tidak keduanya berbagi material/tekstur dan menampilkan teks yang sama. Sembunyikan papan lewat key `hide_render` di root **dan** anak-anaknya.
- Video tanpa suara: `audio/mix.py` memakai noise merah muda stasioner sebagai acuan level (tidak ikut di mix) agar target -14 LUFS tetap tercapai.

## 15. Video penjelasan (explainer)
- Rig cadangan yang dibangun jauh dari origin lalu diputar menghasilkan mesh rebah/melayang walau tulangnya benar.
  **Bangun karakter di `(0,0,0)`** dan biarkan `animate_sequence` memindahkan. Diagnosa: cetak bbox mesh evaluasi
  (`z` minimum jauh di atas 0 = skin rusak).
- Teks overlay yang menempel 0,6 m dari kamera buram karena DOF: panggil `crisp_camera(cam)`.
- Tekstur prosedural berkoordinat Object perlu `transform_apply(location=False, rotation=False, scale=True)`, kalau tidak butirannya melar (lihat §17).
- `add_whip_pan_link`/`add_zoom_through_link` default lensa 38 mm: berikan lensa yang dipakai adegan (26).
- `impact_flash` hanya kilatan 7 frame; dulu layar putih sepanjang link. Cek satu frame di tengah dan 10 frame setelahnya.
- Avatar GLB yang jauh lebih kecil dari biasanya (73 KB vs 1–3 MB) tampil terlipat/rusak. `fetch_rocketbox.py` menolak GLB
  < 500 KB; cek ukuran di log `sync-manifest` kalau satu karakter terlihat aneh sendirian.

## 16. Karakter di tanjakan & label
- Origin armature Rocketbox TIDAK di telapak kaki: jangan set `arm.location.z = tinggi_lantai`; tambahkan `psx_feet_offset`. Rig cadangan lokal (offset 0) tidak memperlihatkan bug ini, jadi adegan naik/turun WAJIB dicek lewat still CI.
- Sesudah karakter naik tanjakan, cek juga shot berikutnya (bisa melayang).
- Label 3D bisa terpotong tepi layar saat kamera pan; `spawn_label` kini menjaganya di dalam layar.

## 17. Animasi bercerita tanpa suara
- `bpy.ops.object.transform_apply(scale=True)` juga memakai `location=True, rotation=True` secara bawaan: origin pindah ke (0,0,0) sehingga animasi skala/putar membuat objek lenyap atau dobel. Selalu tulis `location=False, rotation=False`.
- Whip/sky dengan easing Bezier biasa berhenti di tengah (pemandangan kosong ±1 detik). Link sekarang memakai ease-in lalu ease-out.
- `zoom_through` yang membidik karakter membuat wajah manekin memenuhi layar: bidik dinding/benda bertekstur.
- Overlay kamera ikut membesar saat lensa berubah: akhiri teks/ikon sebelum pertengahan `zoom_through`.
- Motion blur dari whip link berlaku sepanjang video sehingga teks buram saat `shake`: keyframe `motion_blur_shutter` 0 di luar jendela whip.
- Rig cadangan lokal tidak punya tulang tangan (`hand_R`): `fx_kit.hand_points` memakai ujung lengan bawah.
- Uji gerak murah: render 1 frame tiap 10 frame (20%, 4 sampel), susun jadi lembar kontak, lalu rapatkan di sekitar transisi.

## 18. Gerak, pegangan, dan render kartun (video drum → pemanggang, 105 dtk)
- Pengguna: tangan karakter terlalu sering terangkat. Penyebabnya preset bergestur dipakai sebagai pengisi diam
  (± 64 dari 105 dtk tangan setinggi bahu). Dengan preset `work` + IK ke benda: 0,6 dtk.
- Karakter terpotong di tepi layar lolos dari lembar kontak kecil; `pose_check.py` menemukannya dengan proyeksi
  tulang ke kamera.
- `key_vis` bersifat rekursif: menyembunyikan induk ikut menyembunyikan anaknya (gagang, roda muncul/hilang salah).
- Job CI bisa macet di langkah pemasangan (satu chunk dari 20). Batalkan run sendiri lalu "rerun failed jobs";
  chunk yang sudah jadi tidak diulang.
- Proyek kartun tidak memerlukan MPFB/CC0/Rocketbox; `ci/needs_assets.py` melewati unduhannya.
- Repo publik: jangan commit rekaman suara pengguna tanpa permintaan eksplisit. Commit `mix_final.wav` senyap
  untuk CI, lalu gabungkan narasi asli secara lokal.

## 19. Kaki menapak dan dunia prosedural
- Ayunan kaki berdasarkan nomor frame membuat karakter meluncur. Jejak kaki direncanakan dari lintasan badan
  (`footplan.py`) dan lutut diselesaikan dengan IK; segmen berkaki terkunci dikey tiap frame (bukan tiap 2 frame).
- Ukur, jangan menebak: `pose_check.py` (`SLIDE`, `FREEZE`, `JERK`). Angka bersih belum berarti bagus; lihat frame.
- Ancang-ancang/ayunan lanjutan jangan dihitung melewati lompatan adegan (nilai `crouch` meloncat = sentakan).
- Reaksi karakter latar harus terlihat: periksa apakah mereka tertutup benda besar di depan kamera.
- Ribuan daun/rumput: pakai instancing (satu mesh), taruh di koleksi NOLINE, angin dari `Scene Time`
  (tanpa keyframe). Bangun dunia setelah pemeran dianimasikan.
- Air kartun: warna bertingkat + garis Voronoi, digerakkan driver `frame` sederhana (jalan tanpa auto-run skrip).
