"""demo35 — contoh 35 detik (1050 frame, 30 fps, 9:16).

Alur: kantor (tenggat 7 hari, polisi muncul) -> [zoom_through layar HP] -> jalan (kejar-kejaran, helikopter) ->
[whip pan] -> ujung jalan (van, tumpukan uang, polisi ketemu) -> [impact_glitch rewind] -> kantor ("DONE").
Tidak ada hard cut: setiap pindah lokasi punya pemicu fisik/visual.
"""
FPS = 30
TOTAL = 1050
SHOTS = [
    {"id": 1, "a": 0,   "b": 262,  "light": "day", "place": "office",       "start": 0,   "end": 262,  "modes": ["HIGHLIGHT"]},
    {"id": 2, "a": 262, "b": 470,  "light": "day", "place": "street_chase", "start": 262, "end": 470,  "link": "zoom_through", "modes": []},
    {"id": 3, "a": 470, "b": 800,  "light": "day", "place": "street_van",   "start": 470, "end": 800,  "link": "whip", "modes": []},
    {"id": 4, "a": 800, "b": 1050, "light": "day", "place": "office_end",   "start": 800, "end": 1049, "link": "impact_glitch", "modes": []},
]
# gag yang dibuat lewat loop / fungsi bantu dideklarasikan eksplisit (dipakai tools/gag_density.py)
GAGS = [
    {"frame": 0,   "kind": "thermal_viewfinder"},
    {"frame": 60,  "kind": "highlight_phone"},
    {"frame": 60,  "kind": "hold_up"},
    {"frame": 110, "kind": "panic"},
    {"frame": 174, "kind": "surprise"},
    {"frame": 200, "kind": "target_lock"},
    {"frame": 262, "kind": "zoom_through"},
    {"frame": 304, "kind": "helicopter"},
    {"frame": 284, "kind": "sprint_chase"},
    {"frame": 470, "kind": "whip"},
    {"frame": 561, "kind": "cheer"},
    {"frame": 586, "kind": "surprise"},
    {"frame": 700, "kind": "money_mound_reveal"},
    {"frame": 701, "kind": "shrug"},
    {"frame": 800, "kind": "rewind_glitch"},
    {"frame": 820, "kind": "led_swap"},
    {"frame": 961, "kind": "cheer"},
]
