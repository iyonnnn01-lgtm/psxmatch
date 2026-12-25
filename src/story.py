"""explainer-piramida — "Bagaimana piramida dibangun" (35 dtk, 1050 frame, 30 fps, 9:16).

Dataran Giza -> [zoom_through penanda 1] tambang -> [whip] jalur pasir basah -> [sky] tanjakan & susunan lapis
-> [impact_flash] piramida jadi. Zero hard cut; angka yang tampil adalah perkiraan umum (lihat docs/explainer.md).
"""
FPS = 30
TOTAL = 1050
SHOTS = [
    {"id": 1, "a": 0,   "b": 170,  "light": "day", "place": "dataran",  "start": 0,   "end": 170,  "modes": []},
    {"id": 2, "a": 170, "b": 400,  "light": "day", "place": "tambang",  "start": 170, "end": 400,  "link": "zoom_through", "modes": []},
    {"id": 3, "a": 400, "b": 680,  "light": "day", "place": "jalur",    "start": 400, "end": 680,  "link": "whip", "modes": []},
    {"id": 4, "a": 680, "b": 905,  "light": "day", "place": "tanjakan", "start": 680, "end": 905,  "link": "sky", "modes": []},
    {"id": 5, "a": 905, "b": 1050, "light": "day", "place": "piramida_jadi", "start": 905, "end": 1049, "link": "impact_glitch", "modes": []},
]
GAGS = [
    {"frame": 0,   "kind": "hook_title"},
    {"frame": 110, "kind": "marker_portal"},
    {"frame": 170, "kind": "zoom_through"},
    {"frame": 210, "kind": "chisel"},
    {"frame": 270, "kind": "block_weight_label"},
    {"frame": 400, "kind": "whip"},
    {"frame": 430, "kind": "sled_haul"},
    {"frame": 500, "kind": "wet_sand_counter"},
    {"frame": 680, "kind": "sky_link"},
    {"frame": 700, "kind": "ramp_haul"},
    {"frame": 800, "kind": "layers_drop"},
    {"frame": 905, "kind": "impact_flash"},
    {"frame": 925, "kind": "block_counter"},
    {"frame": 940, "kind": "cheer"},
    {"frame": 975, "kind": "punchline"},
]
