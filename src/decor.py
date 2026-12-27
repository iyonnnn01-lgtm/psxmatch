"""Hiasan gurun per lokasi (statis). Diletakkan di luar jalur gerak pemeran, properti, dan kamera."""
from engine_bpy import toon_kit as toon


def build_decor() -> None:
    # dataran awal (kamera dari y=-12 ke +y)
    for i, (x, y, h, lean) in enumerate(((-4.9, 2.2, 3.9, 0.6), (5.0, 1.6, 3.4, -0.5), (-7.4, 6.0, 4.3, 0.4),
                                         (7.6, 7.0, 4.0, -0.4))):
        toon.add_palm(f"D0_PALM{i}", (x, y, 0.0), height=h, lean=lean, seed=i)
    toon.add_jar("D0_JAR0", (-2.75, -2.0, 0.0), 1.15)
    toon.add_jar("D0_JAR1", (-3.2, -2.25, 0.0), 0.85, "#a85a34")
    toon.add_basket("D0_BASKET", (2.7, -1.6, 0.0), 1.2)
    for i, (x, y) in enumerate(((-2.0, -5.4), (2.4, -5.0), (3.3, -2.6), (-3.4, -0.4), (1.9, 0.9), (-4.0, -3.6))):
        toon.add_tuft(f"D0_TUFT{i}", (x, y, 0.0), seed=i)
    toon.scatter_pebbles("D0_PEB", -5.0, 5.0, -7.0, 1.5, 46, seed=1)

    # tambang
    toon.add_jar("D1_JAR", (-70.95, -0.75, 0.0), 0.95)
    toon.add_basket("D1_BASKET", (-67.55, -0.55, 0.0), 1.0)
    for i, (x, y, s) in enumerate(((-71.6, -0.1, 0.55), (-67.0, 0.4, 0.5), (-70.4, -1.7, 0.2), (-67.7, -1.9, 0.26))):
        toon.add_rock(f"D1_ROCK{i}", (x, y, 0.0), s, seed=20 + i)
    toon.scatter_pebbles("D1_PEB", -71.5, -66.5, -3.6, 0.0, 40, seed=2)

    # timbangan
    for i, (x, y, h, lean) in enumerate(((-67.2, 5.0, 3.6, 0.5), (-60.6, 6.0, 3.9, -0.6))):
        toon.add_palm(f"D2_PALM{i}", (x, y, 0.0), height=h, lean=lean, seed=10 + i)
    toon.add_jar("D2_JAR", (-61.6, -0.6, 0.0), 1.1)
    for i, (x, y) in enumerate(((-66.3, -1.6), (-61.4, -2.2), (-65.2, 1.6), (-62.4, 1.9))):
        toon.add_tuft(f"D2_TUFT{i}", (x, y, 0.0), seed=30 + i)
    toon.scatter_pebbles("D2_PEB", -67.0, -60.5, -5.0, 1.5, 40, seed=3)

    # jalur pasir
    for i, (x, y, h, lean) in enumerate(((62.0, 8.5, 3.8, 0.5), (66.8, 11.0, 4.3, -0.4), (73.4, 9.0, 3.7, 0.6),
                                         (77.8, 12.0, 4.1, -0.5))):
        toon.add_palm(f"D3_PALM{i}", (x, y, 0.0), height=h, lean=lean, seed=40 + i)
    for i, x in enumerate((63.6, 68.6, 73.0, 76.2)):
        toon.add_tuft(f"D3_TUFT{i}", (x, 2.3 + (i % 2) * 0.7, 0.0), 0.42, seed=50 + i)
        toon.add_rock(f"D3_ROCK{i}", (x + 1.6, 2.8 + (i % 2), 0.0), 0.42, seed=55 + i)
    toon.add_jar("D3_JAR0", (63.2, 1.6, 0.0), 1.0)
    toon.add_basket("D3_BASKET", (74.4, 1.8, 0.0), 1.1)
    toon.scatter_pebbles("D3_PEB", 62.0, 78.0, -3.4, 3.0, 80, seed=4)

    # tanjakan
    for i, (x, y, h, lean) in enumerate(((128.0, 13.0, 4.2, 0.5), (134.0, 16.0, 4.6, -0.5))):
        toon.add_palm(f"D4_PALM{i}", (x, y, 0.0), height=h, lean=lean, seed=60 + i)
    toon.scatter_pebbles("D4_PEB", 128.0, 139.0, -1.5, 3.4, 60, seed=5)

    # susunan akhir
    for i, (x, y, h, lean) in enumerate(((139.0, 0.9, 3.3, -0.2), (147.0, 0.7, 3.8, 0.3), (134.0, 13.0, 4.2, 0.5),
                                         (151.6, 3.6, 4.0, -0.5))):
        toon.add_palm(f"D5_PALM{i}", (x, y, 0.0), height=h, lean=lean, seed=70 + i)
    toon.add_jar("D5_JAR", (140.7, -2.6, 0.0), 1.1)
    toon.add_basket("D5_BASKET", (146.8, -2.4, 0.0), 1.1)
    for i, (x, y) in enumerate(((141.0, -5.0), (145.6, -5.6), (139.8, -1.8), (148.0, -1.4))):
        toon.add_tuft(f"D5_TUFT{i}", (x, y, 0.0), seed=80 + i)
    toon.scatter_pebbles("D5_PEB", 138.0, 148.5, -7.0, 0.5, 50, seed=6)

    # bukit pasir jauh
    for i, (x, y, w, h) in enumerate(((-16.0, 46.0, 26.0, 3.2), (15.0, 52.0, 30.0, 4.2), (-86.0, 40.0, 26.0, 3.4),
                                      (-54.0, 46.0, 28.0, 4.0), (52.0, 46.0, 30.0, 4.0), (96.0, 50.0, 32.0, 4.4),
                                      (118.0, 46.0, 28.0, 3.6), (164.0, 46.0, 30.0, 4.2))):
        toon.add_dune(f"DUNE{i}", (x, y, 0.0), w, h)
