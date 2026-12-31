"""yard.py — halaman belakang rumah: rumput, pagar, rumah, pohon teduh, awan."""
import math
import random

from engine_bpy import toon_kit as toon
from engine_bpy import toon_world as world
from src.grill import mat, empty, box, cyl, ball, mesh, noline


def fence(name, x0, x1, y, step=0.46, h=0.9):
    n = int((x1 - x0) / step)
    for i in range(n + 1):
        x = x0 + i * step
        box(f"{name}_p{i}", (x, y, h / 2), (0.16, 0.07, h), mat("#f3ead8"))
        mesh(f"{name}_t{i}", [(x - 0.08, y - 0.035, h), (x + 0.08, y - 0.035, h), (x, y - 0.035, h + 0.11)],
             [(0, 1, 2)], mat("#f3ead8"), smooth=False)
    for z in (h * 0.3, h * 0.75):
        box(f"{name}_r{z:.2f}", ((x0 + x1) / 2, y + 0.05, z), (x1 - x0, 0.05, 0.09), mat("#d9cbb0"))


def fence_side(name, x, y0, y1, step=0.46, h=0.9):
    for i in range(int((y1 - y0) / step) + 1):
        box(f"{name}_p{i}", (x, y0 + i * step, h / 2), (0.07, 0.16, h), mat("#f3ead8"))
    for z in (h * 0.3, h * 0.75):
        box(f"{name}_r{z:.2f}", (x + 0.05, (y0 + y1) / 2, z), (0.05, y1 - y0, 0.09), mat("#d9cbb0"))


def tree(name, x, y, h=2.6, r=1.15, seed=0):
    rnd = random.Random(seed)
    cyl(f"{name}_trunk", (x, y, h / 2), 0.16, h, mat("#8a5a34"), r2=0.11)
    greens = ("#4fa443", "#5cb54c", "#469539")
    blobs = [(0, 0, h + r * 0.45, r), (-r * 0.75, -0.1, h + r * 0.05, r * 0.7), (r * 0.75, -0.05, h + r * 0.1, r * 0.72),
             (0.1, -0.25, h + r * 1.05, r * 0.66)]
    for i, (dx, dy, z, rr) in enumerate(blobs):
        ball(f"{name}_leaf{i}", (x + dx, y + dy, z), (rr, rr * 0.8, rr * 0.78), mat(greens[i % 3]), seg=18, rows=12)
    pts = []                                                  # daun lepas yang bergoyang di sisi depan tajuk
    for dx, dy, z, rr in blobs:
        for _ in range(55):
            a, b = rnd.uniform(-0.35, 1.15), rnd.uniform(math.pi * 1.05, math.pi * 1.95)
            pts.append((x + dx + rr * math.cos(a) * math.cos(b), y + dy + rr * 0.8 * math.cos(a) * math.sin(b) - 0.02,
                        z + rr * 0.78 * math.sin(a)))
    world.scatter(f"{name}_sway", world.leaf_proto(greens[(seed + 1) % 3]), pts, wind=0.5, turn=0.9, seed=seed)


def bush(name, x, y, r, seed=0):
    for i, (dx, rr) in enumerate(((0.0, r), (-r * 0.8, r * 0.7), (r * 0.8, r * 0.72))):
        ball(f"{name}_{i}", (x + dx, y, rr * 0.55), (rr, rr * 0.8, rr * 0.8), mat("#55a847" if i else "#62b852"),
             seg=14, rows=9)


def house(x, y):
    box("H_wall", (x, y, 1.3), (5.4, 2.2, 2.6), mat("#f6d9a8"))
    v = [(x - 3.0, y - 1.35, 2.6), (x + 3.0, y - 1.35, 2.6), (x + 3.0, y + 1.35, 2.6), (x - 3.0, y + 1.35, 2.6),
         (x - 2.0, y, 4.1), (x + 2.0, y, 4.1)]
    mesh("H_roof", v, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], mat("#d45a43"), smooth=False)
    box("H_door", (x - 1.4, y - 1.12, 0.85), (0.9, 0.06, 1.7), mat("#8a5a34"))
    ball("H_knob", (x - 1.1, y - 1.17, 0.85), (0.05, 0.04, 0.05), mat("#f0b73a"), seg=10, rows=7)
    for i, dx in enumerate((0.5, 1.9)):
        box(f"H_win{i}", (x + dx, y - 1.12, 1.45), (0.95, 0.06, 0.9), mat("#ffffff"))
        box(f"H_glass{i}", (x + dx, y - 1.16, 1.45), (0.78, 0.02, 0.74), mat("#8fd0f0"))
        box(f"H_cross{i}", (x + dx, y - 1.18, 1.45), (0.05, 0.02, 0.74), mat("#ffffff"), line=False)
        box(f"H_crossb{i}", (x + dx, y - 1.18, 1.45), (0.78, 0.02, 0.05), mat("#ffffff"), line=False)


POND = (2.35, 3.75, 1.15, 0.7)     # x, y, jari_x, jari_y: sudut belakang, di luar jalur kerja


def build(dial_x, warn_x, frames=3150):
    mesh("LAWN", [(-110, -60, -0.03), (110, -60, -0.03), (110, 110, -0.03), (-110, 110, -0.03)], [(0, 1, 2, 3)],
         mat("#8ccb52", True), smooth=False, line=False)
    # zona aksi dibiarkan bersih; sisanya rumput + petak bunga yang bergoyang (instancing)
    clear = [(0.0, -0.1, 2.0, 1.5), (2.6, 0.0, 4.6, 0.95), (5.9, -0.2, 2.2, 1.45), (warn_x, -0.1, 1.9, 1.4),
             (dial_x, -0.1, 1.9, 1.3), (POND[0], POND[1], 1.55, 1.15)]
    world.foliage("YARD", (-7.3, 12.3, -8.3, 5.4), theme="halaman", grass=950, flowers=220, keep_clear=clear, seed=3,
                  z=-0.025)
    world.foliage("WARN", (warn_x - 4.8, warn_x + 4.8, -5.0, 3.2), grass=260, flowers=60, keep_clear=clear, seed=11,
                  z=-0.025)
    world.foliage("DIAL", (dial_x - 3.8, dial_x + 3.8, -5.0, 3.0), grass=220, flowers=50, keep_clear=clear, seed=17,
                  z=-0.025)
    world.pond("POND", *POND, seed=5, z=-0.012)
    world.path_stones("PATH", [(-6.6, 4.9), (-4.2, 2.6), (-2.9, 0.4), (-3.3, -2.6), (-5.4, -4.4)], seed=2, z=-0.02)
    world.butterflies("BFLY", (-3.5, 4.5, 0.4, 3.6), count=5, seed=4, frames=frames)
    world.hills("HILL_far", 34.0, height=7.0, color="#a9d38a", seed=21, x0=-90.0, x1=100.0)
    world.hills("HILL_near", 26.0, height=4.0, color="#82bd5f", seed=22, x0=-90.0, x1=100.0)

    fence("FBACK", -7.5, 12.5, 5.6)
    fence("FFRONT", -7.5, 12.5, -8.6)
    fence("FWARN", warn_x - 5.0, warn_x + 5.0, 3.4)
    fence("FDIAL", dial_x - 4.0, dial_x + 4.0, 3.2)
    fence_side("FLEFT", -7.6, -8.6, 5.6)
    fence_side("FRIGHT", 12.6, -8.6, 5.6)
    tree("T_L1", -9.4, -1.0, h=2.3, r=1.1, seed=10)
    tree("T_R1", 14.6, -2.5, h=2.3, r=1.1, seed=11)
    house(-2.4, 9.2)
    house(12.5, -12.8)
    tree("T_SHADE", 7.85, 1.55, h=2.45, r=1.3, seed=1)
    tree("T_A", -5.6, 4.4, h=2.0, r=0.95, seed=2)
    tree("T_B", 3.6, 7.6, h=2.3, r=1.1, seed=3)
    tree("T_C", -3.5, -10.2, h=2.2, r=1.1, seed=4)
    tree("T_D", 3.0, -10.6, h=2.0, r=1.0, seed=5)
    tree("T_W1", warn_x - 3.2, 4.6, seed=6)
    tree("T_W2", warn_x + 3.0, 5.0, h=2.2, seed=7)
    tree("T_D1", dial_x - 3.0, 4.4, seed=8)
    tree("T_D2", dial_x + 3.0, 4.4, seed=9)
    for i, (x, y, r) in enumerate(((-3.4, 4.6, 0.45), (1.9, 4.9, 0.38), (4.9, 4.7, 0.5), (10.4, 3.9, 0.55),
                                   (-5.0, -7.6, 0.5), (1.2, -7.8, 0.42), (6.5, -7.6, 0.55), (warn_x - 1.9, 2.7, 0.42),
                                   (warn_x + 2.0, 2.6, 0.46), (dial_x - 1.7, 2.5, 0.45), (dial_x + 1.8, 2.5, 0.4))):
        bush(f"BUSH{i}", x, y, r, seed=i)
    # bayangan teduh di bawah pohon
    seg = 40
    v = [(6.6 + 1.9 * math.cos(2 * math.pi * k / seg), 0.25 + 1.25 * math.sin(2 * math.pi * k / seg), -0.024)
         for k in range(seg)]
    mesh("SHADE", v, [tuple(range(seg))], mat("#6fa83f", True), smooth=False, line=False)
    for i, (x, y, z, k) in enumerate(((-9.0, 40.0, 13.0, 1.7), (8.0, 46.0, 17.0, 2.0), (22.0, 40.0, 11.0, 1.6),
                                      (-24.0, 44.0, 15.0, 1.8), (dial_x + 8, 42.0, 14.0, 1.8), (warn_x - 6, 42.0, 13.0, 1.8))):
        toon.add_cloud(f"CLOUD{i}", (x, y, z), k)
    for i, (x, y) in enumerate(((0.0, -2.0), (5.9, -1.0), (7.0, -3.0))):   # dilewati transisi langit
        toon.add_cloud(f"SKYCLOUD{i}", (x, y, 21.0 + i), 1.6, overhead=True)
