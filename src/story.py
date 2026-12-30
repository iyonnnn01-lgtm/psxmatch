"""drum-pemanggang — "Drum baja jadi pemanggang", video penjelasan kartun mengikuti narasi (105 dtk, 30 fps, 9:16).

Sepuluh bagian dipasang satu per satu, lalu peringatan drum galvanis/bekas bahan kimia. Zero hard cut.
"""
FPS = 30
TOTAL = 3150
_PLAN = [  # (awal, tempat, sambungan)
    (0, "halaman", None), (93, "lempar", "whip"), (204, "bengkel_belah", "impact_glitch"), (440, "belakang", "whip"),
    (560, "rumput", "whip"), (656, "kaki", "whip"), (777, "panas", "sky"), (1018, "dalam_abu", "zoom_through"),
    (1311, "ventilasi", "whip"), (1628, "jeruji", "trigger"), (1913, "teduh", "whip"), (2218, "rak", "impact_glitch"),
    (2430, "termometer", "sky"), (2722, "dalam_dial", "zoom_through"), (2829, "atur_suhu", "whip"),
    (2981, "peringatan", "whip"),
]
SHOTS = []
for _i, (_a, _place, _link) in enumerate(_PLAN):
    _b = _PLAN[_i + 1][0] if _i + 1 < len(_PLAN) else TOTAL
    _s = {"id": _i + 1, "a": _a, "b": _b, "light": "day", "place": _place, "start": _a, "end": min(_b, TOTAL - 1),
          "modes": ["CUTAWAY"] if _place == "dalam_abu" else []}
    if _link:
        _s["link"] = _link
    SHOTS.append(_s)

GAGS = [{"frame": f, "kind": k} for f, k in (
    (40, "drum_dicat_berlapis"), (96, "drum_rebah"), (152, "steik_memantul"), (208, "gerinda_percik"),
    (262, "kaleng_sarden"), (342, "pegang_tutup_keringatan"), (419, "tutup_jatuh"), (466, "engsel_terbang"),
    (580, "arang_dituang"), (614, "rumput_terbakar"), (675, "topeng_las"), (700, "drum_naik"), (770, "jam_ngebut"),
    (848, "jari_melepuh"), (940, "salju_adem"), (1068, "udara_tercekik"), (1206, "kaleng_abu"),
    (1364, "api_mati"), (1550, "panah_udara"), (1682, "steik_gosong"), (1772, "jeruji_berjatuhan"),
    (1940, "geser_bertiga"), (2188, "meluncur_beroda"), (2250, "piring_goyang"), (2506, "tanda_tanya"),
    (2566, "iga_kering_mentah"), (2648, "bor_tutup"), (2750, "kumparan_berputar"), (2832, "jarum_merah"),
    (2985, "segitiga_peringatan"), (3042, "silang_galvanis"), (3106, "konfeti"))]
