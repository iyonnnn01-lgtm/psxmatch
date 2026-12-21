# Tata Bahasa Kamera SEMI ONE TAKE — ZERO HARD CUTS (v35)

**Aturan Keras v35:** **DILARANG keras melakukan *hard cut* polos tanpa pemicu** (`hard_cut_after=True`, `link: "cut"`, atau lompat lokasi tiba-tiba otomatis **GAGAL** di `audit_episode.py`!).

## 1. Di Dalam Satu Lokasi (LEG): Move → Land → Hold (Creep)
Gunakan `keyframe_leg_beat()` di `engine_bpy/onetake_cam.py`:
- Kamera bergerak mulus (`frame_start` → `frame_land`), mendarat **8–15 frame sebelum kata kunci diucapkan**, lalu melambat menjadi *creep* halus (`frame_land` → `frame_end`).
- Setiap beat dalam lokasi yang sama diberi `"link": "continuous"` pada `src/story.py`.

## 2. Saat Harus Berpindah Lokasi / Sudut: WAJIB Ada Pemicu (5 Jenis Link Resmi)
Setiap perpindahan lokasi di `src/story.py` wajib memilih salah satu pemicu nyata di `engine_bpy/onetake_cam.py`:

| Nilai `"link"` | Fungsi Engine (`onetake_cam.py`) | Kapan Dipakai |
| :--- | :--- | :--- |
| **`"trigger"`** | `add_trigger_wipe_link()` | Sebuah objek latar depan (tiang, ujung dinding, pintu, mobil melintas, tangan/amplop) menyapu penuh lensa kamera — lokasi diganti secara tersembunyi di belakang objek pada frame tengah! |
| **`"whip"`** | `add_whip_pan_link()` | Kamera membanting pan cepat ke kiri/kanan dengan Cycles *Motion Blur* (`shutter=0.65`), menukar lokasi di tengah kabur gerak lalu mendarat mulus di aksi berikutnya! |
| **`"sky"`** | `add_sky_morph_link()` | Kamera mendongak ke langit awan bilinear; saat hanya langit terlihat, pencahayaan/waktu & lokasi berganti halus, lalu kamera menunduk masuk ke lokasi baru! |
| **`"zoom_through"`** | `add_zoom_through_link()` | Kamera melesat masuk menembus layar HP (`spawn_phone_screen`), celah amplop, jendela, lubang kunci, atau portal X-Ray dan keluar di dunia/ruangan berikutnya! |
| **`"impact_glitch"`** | `add_impact_glitch_link()` | Perpindahan dipicu oleh hentakan fisik (pintu dibanting, palu hakim, kilat) atau efek **VHS Rewind Glitch (`<<` + garis statis putih)** dari `psx_overlays.py` — bukan cut kering! |
