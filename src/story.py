"""explainer-piramida v2 — "Bagaimana piramida dibangun", bisa dipahami TANPA suara (40 dtk, 1200 frame, 30 fps, 9:16).

UFO dicoret -> [zoom_through] pahat batu & timbang lawan 2 mobil -> [whip] pasir kering macet / disiram meluncur
-> [sky] tanjakan, lapis demi lapis, puncak emas. Zero hard cut. Angka perkiraan (±); yang belum pasti ditulis
"diduga"/"teori" (lihat docs/explainer.md).
"""
FPS = 30
TOTAL = 1200
SHOTS = [
    {"id": 1, "a": 0,   "b": 150,  "light": "day", "place": "dataran",  "start": 0,   "end": 150,  "modes": []},
    {"id": 2, "a": 150, "b": 420,  "light": "day", "place": "tambang",  "start": 150, "end": 420,  "link": "zoom_through", "modes": []},
    {"id": 3, "a": 420, "b": 720,  "light": "day", "place": "jalur",    "start": 420, "end": 720,  "link": "whip", "modes": []},
    {"id": 4, "a": 720, "b": 1200, "light": "day", "place": "tanjakan", "start": 720, "end": 1199, "link": "sky", "modes": []},
]
GAGS = [
    {"frame": 0,    "kind": "ufo_datang"},
    {"frame": 62,   "kind": "ufo_dicoret"},
    {"frame": 128,  "kind": "pekerja_bersorak"},
    {"frame": 200,  "kind": "pukulan_palu"},
    {"frame": 270,  "kind": "batu_copot"},
    {"frame": 356,  "kind": "timbang_dua_mobil"},
    {"frame": 470,  "kind": "kereta_macet"},
    {"frame": 560,  "kind": "siram_air"},
    {"frame": 640,  "kind": "meluncur"},
    {"frame": 740,  "kind": "naik_tanjakan"},
    {"frame": 905,  "kind": "lapis_berjatuhan"},
    {"frame": 1040, "kind": "puncak_emas"},
    {"frame": 1045, "kind": "konfeti"},
    {"frame": 1130, "kind": "ufo_kagum"},
]
