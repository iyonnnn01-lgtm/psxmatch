"""drum-pemanggang: video penjelasan kartun, mengikuti narasi kalimat demi kalimat (105 dtk).

Satu drum yang berubah langkah demi langkah di halaman belakang; kamera tidak pernah potong kasar.
Angka frame mengikuti waktu kata pada narasi (30 fps).
"""
import math
import random
from pathlib import Path

import bpy
from mathutils import Vector, Euler

from engine_bpy.onetake_cam import (create_narrative_camera, add_zoom_through_link, add_whip_pan_link,
                                    add_sky_morph_link, add_trigger_wipe_link, add_impact_glitch_link)
from engine_bpy.pose_kit import animate_sequence, _ease_profile
from engine_bpy import explainer_kit as ek
from engine_bpy import explainer_props as ep
from engine_bpy import fx_kit as fx
from engine_bpy import toon_kit as toon
from engine_bpy import toon_char as tc
from src.cast import build_cast
from src import grill as G
from src import yard
from src.grill import R, L, H, mat, empty, box, cyl, ball, rock, mesh, key, key_vis

END = 3149
XS = 6.2                      # posisi akhir pemanggang (di bawah pohon)
DX = 40.0                     # panggung termometer besar
WX = -30.0                    # panggung peringatan
DRILL_S = 1.4


def lerp_keys(keys, f):
    if f <= keys[0][0]:
        return keys[0][1]
    for (a, va), (b, vb) in zip(keys[:-1], keys[1:]):
        if f <= b:
            u = (f - a) / float(max(1, b - a))
            return va + (vb - va) * u * u * (3 - 2 * u)
    return keys[-1][1]


def grill_x(f):
    if f <= 1925:
        return 0.0
    if f <= 2055:
        return 5.6 * _ease_profile((f - 1925) / 130.0, 0.1, 0.1)
    if f < 2188:
        return 5.6
    return 5.6 + 0.6 * _ease_profile(min(1.0, (f - 2188) / 24.0), 0.2, 0.2)


def axis_z(f):
    """Tinggi sumbu drum: berdiri -> rebah di rumput -> naik di atas kaki."""
    return lerp_keys([(78, L / 2), (90, R + 0.09), (96, R), (694, R), (728, H)], f)


def show(objs, f0, f1=None):
    keys = [(0, False), (f0, True)] if f0 > 0 else [(0, True)]
    if f1 is not None:
        keys.append((f1, False))
    G.key_vis(objs, keys)


def pop(obj, f0, frames=8, base=None):
    """Muncul membesar lalu sedikit memantul."""
    bx, by, bz = base or obj.scale
    for f, k in ((f0, 0.05), (f0 + frames - 3, 1.22), (f0 + frames, 0.94), (f0 + frames + 3, 1.0)):
        key(obj, f, scale=(bx * k, by * k, bz * k))
    show([obj], f0)


def fly_in(obj, f0, f1, offset, lift=0.5):
    """Benda datang dari `offset` (relatif posisi akhirnya) dengan lengkungan."""
    bx, by, bz = obj.location
    for f in list(range(f0, f1, 2)) + [f1]:
        u = (f - f0) / float(f1 - f0)
        e = u * u * (3 - 2 * u)
        key(obj, f, location=(bx + offset[0] * (1 - e), by + offset[1] * (1 - e),
                              bz + offset[2] * (1 - e) + lift * 4 * u * (1 - u)))
    key(obj, f1 + 3, location=(bx, by, bz + 0.02))
    key(obj, f1 + 6, location=(bx, by, bz))


# ====================================================================== pemanggang: semua perubahan keadaan
LID_YAW = {404: 0.2, 419: 0.45, 424: 0.45, 429: 0.45, 439: 0.45}     # tutup jatuh miring: terbaca sebagai benda lain
LID = [(0, 0, R, 0), (262, 0, R, 0), (280, -34, R, 0.02), (296, -22, R, 0.0), (305, 0, R, 0), (310, 0, R, 0),
       (332, -100, R, 0.0), (346, -96, R, 0.0), (356, -104, R, 0.0), (366, -97, R, 0.0), (376, -103, R, 0.0),
       (388, -100, R, 0.0), (404, -150, -0.3, 0.5), (419, -180, -1.28, 0.0), (424, -170, -1.28, 0.03),
       (429, -180, -1.28, 0.0), (439, -180, -1.28, 0.0), (440, 0, R, 0),
       (500, 0, R, 0), (518, -102, R, 0), (532, 0, R, 0), (546, -102, R, 0), (556, -104, R, 0),
       (652, -105, R, 0), (653, 0, R, 0),
       (952, 0, R, 0), (984, -105, R, 0), (1009, -105, R, 0),
       (1318, -105, R, 0), (1334, -100, R, 0), (1358, 0, R, 0), (1362, -5, R, 0), (1366, 0, R, 0),
       (1627, 0, R, 0), (1630, -105, R, 0), (1906, -105, R, 0), (1913, 0, R, 0), (END, 0, R, 0)]


def animate_grill(g):
    root, drum, pivot = g["root"], g["drum"], g["pivot"]
    for f in [0, 1900, 1925] + list(range(1929, 2056, 4)) + [2188, 2192, 2196, 2200, 2204, 2208, 2212, END]:
        key(root, f, location=(grill_x(f), 0.0, 0.0))
    for f in [0, 78, 84, 90, 96, 694, 700, 706, 712, 718, 724, 728]:
        ry = lerp_keys([(78, math.pi / 2), (96, 0.0)], f)
        key(drum, f, location=(0.0, 0.0, axis_z(f)), rotation_euler=(0.0, ry, 0.0))

    # cat hitam turun dari atas, pita demi pita
    for i, mul in enumerate(g["paint_muls"]):
        G.paint_key(mul, 36 + i * 6, G.RAW)
        G.paint_key(mul, 40 + i * 6, G.PAINT)
    # logam membara (dan dingin lagi)
    for f, c in ((0, G.PAINT), (808, G.PAINT), (826, "#a0432f"), (840, "#e8592c"), (900, "#e8592c"), (965, G.PAINT)):
        G.paint_key(g["shell_mul"], f, c)

    # utuh -> terbelah
    split = g["low_front"] + g["low_back"] + g["lid"]
    show(g["whole"], 0, 250)
    show(g["low_back"], 250)
    show(g["lid"], 250)                       # bukan pivot: pegangan/termometer/ventilasi punya jadwal sendiri
    G.key_vis(g["low_front"], [(0, False), (250, True), (1017, False), (1311, True)])

    # ------------- tutup: (frame, sudut buka derajat, y pivot, z pivot)
    yaw, lid = LID_YAW, LID
    for f, a, y, z in lid:
        key(pivot, f, location=(-0.3 if f in (419, 424, 429, 439) else (-0.15 if f == 404 else 0.0), y, z),
            rotation_euler=(math.radians(a), 0.0, yaw.get(f, 0.0)))

    # engsel dipasang
    for h, f in zip(g["hinges"], (466, 486)):
        show([h], f - 12)
        fly_in(h, f - 12, f, (0.0, 0.75, 0.35), lift=0.15)

    # kaki tumbuh mengangkat drum
    for i, leg in enumerate(g["legs"]):
        show([leg], 660 + i * 8)
        x, y = leg.location.x, leg.location.y
        fly_in(leg, 660 + i * 8, 674 + i * 8, ((-0.9 if x < 0 else 0.9), y * 1.2, 0.5), lift=0.3)
        for f in (660 + i * 8, 694, 700, 706, 712, 718, 724, 728):
            key(leg, f, scale=(1.0, 1.0, max(0.12, min(1.0, (axis_z(f) - 0.27) / 0.645))))

    # pegangan kayu
    show([g["handle"]], 906)
    base = tuple(g["handle"].location)
    for f, d in ((906, (0.9, -0.5, 0.55)), (918, (0.35, -0.35, 0.45)), (930, (0.0, -0.06, 0.02)), (934, (0.0, 0.0, 0.0))):
        key(g["handle"], f, location=(base[0] + d[0], base[1] + d[1], base[2] + d[2]))

    # termometer
    therm = g["therm"]
    show([therm], 2692)
    for f, k in ((2692, 0.1), (2698, 1.35), (2703, 0.92), (2708, 1.0)):
        key(therm, f, scale=(k, k, k))
    hot, ideal, cold = -62.0, 8.0, 80.0
    for f, a in ((0, cold), (2692, cold), (2710, ideal), (2826, ideal), (2842, hot), (2860, hot), (2890, ideal),
                 (2898, ideal), (2910, cold), (2928, cold), (2950, ideal), (END, ideal)):
        key(g["needle"], f, rotation_euler=(0.0, 0.0, math.radians(a)))

    # ventilasi
    for tag, f in (("bot", 1508), ("top", 1530)):
        base_e, disc = g["vents"][tag]
        show([base_e], f)
        for ff, k in ((f, 0.1), (f + 6, 1.35), (f + 10, 0.92), (f + 14, 1.0)):
            key(base_e, ff, scale=(k, k, k))
    d_bot, d_top = g["vents"]["bot"][1], g["vents"]["top"][1]
    for d in (d_bot, d_top):
        for f, a in ((1540, 0.0), (1556, 1.9), (1574, -0.6), (1590, 1.4)):
            key(d, f, rotation_euler=(0, 0, a))
    for f, a in ((2846, 1.4), (2866, -0.2), (2921, -0.2), (2938, 1.4)):
        key(d_bot, f, rotation_euler=(0, 0, a))

    # roda + poros
    show([g["axlebar"]], 2072)
    fly_in(g["axle"], 2072, 2096, (-0.2, -1.5, 0.3), lift=0.4)
    for w, f in zip(g["wheels"], (2134, 2150)):
        show([w], f)
        y = w.location.y
        fly_in(w, f, f + 14, (0.55, y * 3.2, 0.25), lift=0.25)
    for w in g["wheels"]:
        for f in (2188, 2192, 2196, 2200, 2204, 2208, 2212):
            key(w, f, rotation_euler=(0.0, (grill_x(f) - 5.6) / 0.135, 0.0))

    # arang
    coals, dark, lit = g["coals"], g["coals_dark"], g["coals_lit"]
    zb, zg = -R + 0.075, -R + 0.19
    for f, z in ((0, zb), (1112, zb), (1150, zg), (1909, zg)):
        key(coals, f, location=(0.0, 0.0, z))
    for i, (d, e) in enumerate(zip(dark, lit)):
        fd = 566 + (i * 37) % 30                     # dituang satu-satu
        keys_d = [(0, False), (fd, True), (600 + i % 9, False), (1066 + i % 20, True), (1311, False), (1364 + i % 8, True),
                  (1575 + i % 9, False)]
        keys_e = [(0, False), (600 + i % 9, True), (1066 + i % 20, False), (1311, True), (1364 + i % 8, False),
                  (1575 + i % 9, True)]
        G.key_vis([d], keys_d)
        G.key_vis([e], keys_e)
        x, y, z = d.location
        for f, dz, dy, dx in ((fd, 0.75, -0.1, -0.45), (fd + 6, 0.33, -0.05, -0.2), (fd + 11, 0.0, 0.0, 0.0),
                              (fd + 14, 0.05, 0.0, 0.0), (fd + 17, 0.0, 0.0, 0.0)):
            for o in (d, e):
                key(o, f, location=(x + dx, y + dy, z + dz))

    # abu menumpuk lalu jatuh ke kaleng
    ash = g["ash"]
    show([ash], 1022)
    for f, s, z in ((1022, 0.2, -R + 0.03), (1060, 0.8, -R + 0.03), (1095, 1.25, -R + 0.035), (1236, 1.25, -R + 0.035),
                    (1268, 0.12, -R - 0.06), (1269, 0.12, -R - 0.06)):
        key(ash, f, scale=(min(1.0, s), min(1.0, s), s), location=(0.0, 0.0, z))
    G.key_vis([ash], [(0, False), (1022, True), (1270, False), (1700, True), (1728, False)])
    for f, z in ((1700, -R + 0.03), (1726, -R + 0.04)):
        key(ash, f, scale=(0.9, 0.9, 0.5), location=(0.0, 0.0, z))

    # jeruji arang, lubang, kaleng
    low = g["grate_low"]
    show([low], 1108)
    for f, p in ((1108, (0.0, -0.9, 0.45)), (1120, (0.0, -0.3, 0.1)), (1128, (0.0, 0.0, -R + 0.06)),
                 (1150, (0.0, 0.0, -R + 0.175))):
        key(low, f, location=p)
    for i, h in enumerate(g["holes"]):
        show([h], 1168 + i * 4)
    can = g["can"]
    show([can], 1206)
    fly_in(can, 1206, 1234, (0.0, -0.75, -0.25), lift=0.1)

    # jeruji pemanggang
    for s, f in zip(g["supports"], (1738, 1752)):
        show([s], f - 14)
        fly_in(s, f - 14, f, (0.0, -0.3, 0.55), lift=0.1)
    for i, b in enumerate(g["bars"]):
        fx.drop_bounce(b, 1772 + i * 7, height=0.6, fall=10, squash=0.05)

    # rak
    for i, p in enumerate(g["planks"]):
        f = 2316 + i * 17
        show([p], f)
        fly_in(p, f, f + 14, (0.0, -0.5, -0.65), lift=0.25)
    show([g["brackets"]], 2310)


# ====================================================================== pemeran
def still(kind, f0, f1, at, face, **kw):
    return dict(kind=kind, f0=f0, f1=f1, at_xy=at, face_xy=face, **kw)


def move(kind, f0, f1, a, b, **kw):
    kw.setdefault("ease", (0.1, 0.1))
    return dict(kind=kind, f0=f0, f1=f1, start_xy=a, end_xy=b, **kw)


# ====================================================================== koreografi: tangan hanya naik bila memegang sesuatu
def smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def track(keys):
    """[(frame, angka | tuple)] -> fungsi(frame) yang mulus di antara kunci."""
    def fn(f):
        if f <= keys[0][0]:
            v = keys[0][1]
        elif f >= keys[-1][0]:
            v = keys[-1][1]
        else:
            for (fa, va), (fb, vb) in zip(keys, keys[1:]):
                if fa <= f <= fb:
                    u = smooth((f - fa) / float(fb - fa))
                    v = (va + (vb - va) * u) if not isinstance(va, tuple) else tuple(x + (y - x) * u for x, y in zip(va, vb))
                    break
        return Vector(v) if isinstance(v, tuple) else v
    return fn


def lid_angle(f):
    return track([(k[0], float(k[1])) for k in LID])(f)


def lid_point(f, local):
    """Titik pada tutup (ruang engsel) -> dunia."""
    a = math.radians(lid_angle(f))
    x, y, z = local
    return Vector((grill_x(f) + x, R + y * math.cos(a) - z * math.sin(a), axis_z(f) + y * math.sin(a) + z * math.cos(a)))


GRIP_HANDLE = (0.0, -0.745, 0.197)                       # pegangan kayu di ruang engsel
ROLL_Q = Euler((0.0, 0.0, 0.96)).to_quaternion()
ROLL_GRIP = Vector((0.0, -0.20, -0.14))
DRILL_GRIP = Vector((0.0, -0.07, -0.154)) * DRILL_S
DRILL_TIP = Vector((0.0, 0.24, 0.0)) * DRILL_S


def roll_center(f):
    f = max(30, min(80, f))
    return Vector((0.34, -0.237, 1.10 - (f - 30) * 0.010 + 0.085 * math.sin((f - 30) * 0.55)))


def steak_hold(f):
    return track([(100, (-0.80, -0.48, 1.10)), (116, (-0.79, -0.48, 1.13)), (124, (-0.93, -0.53, 0.98)),
                  (130, (-0.74, -0.46, 1.20)), (138, (-0.62, -0.45, 1.24))])(f)


def cut_x(f):
    return -L / 2 + max(0.0, min(1.0, (f - 208) / 40.0)) * L


def grinder_at(f):
    return Vector((cut_x(f), -R - 0.06, R + 0.05 + (0.008 if int(f) % 2 else 0.0)))


def sack_at(f):
    return track([(560, (-0.72, -0.05, 1.05)), (568, (-0.57, -0.05, 1.17)), (598, (-0.54, -0.05, 1.19)),
                  (606, (-0.70, -0.05, 1.05))])(f)


def _drill_keys(keys, f):
    """[(frame, ujung mata bor, quaternion)] -> (posisi badan, quaternion)."""
    if f <= keys[0][0]:
        a = b = keys[0]
        u = 0.0
    elif f >= keys[-1][0]:
        a = b = keys[-1]
        u = 0.0
    else:
        for a, b in zip(keys, keys[1:]):
            if a[0] <= f <= b[0]:
                break
        u = smooth((f - a[0]) / float(b[0] - a[0]))
    q = a[2].slerp(b[2], u)
    tip = a[1].lerp(b[1], u)
    return tip - q @ DRILL_TIP, q


def drill1_state(f):
    side = Euler((0.0, 0.0, -1.0)).to_quaternion()
    top = Vector((0.75, 0.30, -0.59)).normalized().to_track_quat("Y", "Z")
    bot_p, top_p = Vector((-0.33, -0.33, H - 0.21)), Vector((-0.30, -0.08, H + R + 0.02))
    return _drill_keys([(1440, bot_p + Vector((-0.12, -0.08, 0.0)), side), (1448, bot_p, side), (1468, bot_p, side),
                        (1482, top_p, top), (1503, top_p, top)], f)


def therm_point():
    a = math.radians(137)
    return Vector((XS + 0.33, R * math.cos(a), H + R * math.sin(a)))


def drill2_state(f):
    q = Euler((0.0, 0.0, 0.95)).to_quaternion()
    th = therm_point()
    off = Vector((0.20, -0.14, 0.04))
    return _drill_keys([(2640, th + off, q), (2648, th, q), (2676, th, q), (2686, th + off, q)], f)


def plate_at(f):
    shelf = Vector((XS - 0.24, -R - 0.17, H - 0.035 + 0.031 + 0.004))
    if f >= 2394:
        return shelf
    wob = track([(2216, 0.25), (2246, 0.25), (2256, 1.0), (2304, 1.0), (2320, 0.2), (2370, 0.0)])(f)
    i = (f - 2216) / 5.0
    held = Vector((5.45 + 0.04 * wob * math.sin(i * 1.9), -0.74, 1.14 + 0.04 * wob * math.cos(i * 2.3)))
    return held.lerp(shelf, smooth((f - 2378) / 16.0))


TORCH_LEG = (Vector((0.68, -0.32, 0.38)), Vector((0.455, -0.29, 0.30)))     # (genggaman, ujung)
TORCH_SUP = (Vector((-0.62, -0.34, 0.99)), Vector((-0.45, -0.29, 0.88)))

HERO_XY = [   # (f0, f1, posisi | fungsi): di antara dua baris pemeran BERJALAN; jeda 1 frame = pindah di balik transisi
    (0, 92, (0.79, -0.55)), (93, 201, (-1.05, -0.45)), (202, 250, lambda f: (cut_x(f) + 0.55, -0.62)),
    (262, 300, (0.95, -0.22)), (316, 392, (0.92, 0.30)), (408, 439, (0.98, -0.22)), (440, 488, (-0.75, 0.65)),
    (502, 546, (-0.90, 0.36)), (559, 611, (-0.95, 0.05)), (624, 655, (-1.15, -0.30)), (656, 752, (1.05, -0.42)),
    (766, 816, (0.95, -0.32)), (830, 848, (0.72, -0.55)), (860, 894, (0.95, -0.55)), (906, 940, (0.76, -0.52)),
    (952, 1007, (0.52, -0.62)), (1008, 1310, (1.65, 0.8)), (1311, 1366, (-0.55, -0.62)), (1384, 1422, (-0.95, -0.55)),
    (1434, 1503, (-1.0, -0.62)), (1515, 1620, (-1.0, -0.55)), (1638, 1722, (-0.92, -0.40)), (1734, 1768, (-0.95, -0.45)),
    (1780, 1912, (-0.98, -0.45)), (2056, 2185, (4.62, -0.15)), (2216, 2374, (5.12, -0.55)), (2388, 2400, (5.55, -0.66)),
    (2404, 2429, (5.45, -0.64)), (2430, 2828, (7.0, -0.55)), (2829, 2980, (5.45, -0.66)), (2981, END, (WX + 1.30, -0.12)),
]


def hero_xy(f):
    prev = None
    for f0, f1, at in HERO_XY:
        if f < f0 and prev is None:
            return at(f0) if callable(at) else at
        if f < f0:
            a = prev[2](prev[1]) if callable(prev[2]) else prev[2]
            b = at(f0) if callable(at) else at
            u = (f - prev[1]) / float(f0 - prev[1])
            u = u * u * (3 - 2 * u) * 0.5 + u * 0.5
            return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
        if f <= f1:
            return at(f) if callable(at) else at
        prev = (f0, f1, at)
    at = prev[2]
    return at(prev[1]) if callable(at) else at


def hero_speed(f):
    a, b = hero_xy(f - 2), hero_xy(f + 2)
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    return d / 4.0 if d < 0.40 else 0.0


HERO_FACE = [(0, (0.0, 0.0)), (81, (0.6, -6.0)), (93, (0.0, 0.0)), (141, (1.0, -0.8)), (172, (-0.6, -6.0)),
             (202, (-3.0, -0.6)), (251, (-0.3, -3.0)), (316, (-1.0, 0.3)), (394, (-0.3, -3.0)), (440, (1.0, 0.62)),
             (504, (1.0, 0.36)), (559, (0.0, 0.0)), (612, (0.0, -0.4)), (656, (-2.0, -0.42)), (700, (0.3, -6.0)),
             (828, (0.1, -0.2)), (850, (0.4, -6.0)), (904, (0.0, -3.0)), (936, (0.2, 0.2)), (978, (0.2, -6.0)),
             (1008, (0.0, 0.0)), (1311, (-0.3, 0.2)), (1366, (0.0, -3.0)), (1434, (0.0, -0.5)), (1506, (0.0, -3.0)),
             (1638, (0.0, -0.5)), (1692, (0.0, -6.0)), (1730, (0.0, -0.45)), (1780, (0.0, -2.5)), (2056, (5.6, -3.0)),
             (2216, (6.2, -0.9)), (2388, (6.3, -0.55)), (2402, (5.6, -4.0)), (2430, (6.3, -2.5)), (2634, (6.3, -0.45)),
             (2698, (6.3, -3.0)), (2829, (6.2, -0.2)), (2946, (5.8, -4.0)), (2981, (WX, -6.0))]


def hero_face(f):
    stationary_task = any(callable(at) and f0 <= f <= f1 for f0, f1, at in HERO_XY)   # memotong: geser menyamping
    if hero_speed(f) > 0.022 and not stationary_task:                     # saat melangkah, badan menghadap arah jalan
        a, b = hero_xy(f - 2), hero_xy(f + 2)
        x, y = hero_xy(f)
        return (x + (b[0] - a[0]) * 20, y + (b[1] - a[1]) * 20)
    return [t for f0, t in HERO_FACE if f0 <= f][-1]


def _camera_side(f):
    x, y = hero_xy(f)
    return Vector((x, y - 6.0, 1.55))


HERO_LOOK = [   # (frame, titik | fungsi | None = ke kamera)
    (0, None), (30, roll_center), (81, None), (94, steak_hold), (112, (0.0, -0.05, 0.9)), (132, (0.0, -0.08, 0.75)),
    (166, (0.78, -0.62, 0.05)), (186, None), (202, grinder_at), (253, (-0.45, -0.55, 1.36)), (296, (0.0, -0.36, 0.7)),
    (318, lambda f: lid_point(f, (0.3, -0.70, 0.0))), (398, (-0.3, -1.2, 0.1)), (428, None), (440, (-0.34, 0.45, 0.36)),
    (484, (0.34, 0.45, 0.36)), (504, lambda f: lid_point(f, (-0.3, -0.70, 0.0))), (556, sack_at), (600, (-0.2, -0.3, 0.3)),
    (614, (0.0, -0.5, 0.2)), (658, TORCH_LEG[1]), (700, (0.0, -0.3, 0.9)), (730, None), (786, (0.0, -0.1, 1.95)),
    (808, (0.2, -0.3, 1.1)), (830, (0.42, -0.27, 1.18)), (850, (0.68, -0.74, 1.0)), (880, (0.3, -0.3, 1.1)),
    (906, (0.1, -0.4, 1.15)), (952, lambda f: lid_point(f, GRIP_HANDLE)), (978, None), (1311, (0.0, 0.0, 1.35)),
    (1368, (0.0, -0.4, 1.15)), (1388, None), (1436, lambda f: drill1_state(f)[0]), (1506, (-0.45, -0.52, 0.66)),
    (1564, (-0.3, -0.2, 1.8)), (1604, None), (1640, (0.0, 0.0, 1.15)), (1694, None), (1732, TORCH_SUP[1]),
    (1772, (0.0, 0.0, 1.1)), (1880, (0.0, 0.0, 1.15)), (1900, None), (2056, (5.4, -0.6, 0.15)), (2134, (6.0, -0.45, 0.13)),
    (2170, None), (2216, plate_at), (2396, (6.1, -0.4, 0.9)), (2402, None), (2432, (6.25, -0.2, 1.25)), (2506, None),
    (2560, (XS - 0.37, -0.75, 1.68)), (2598, (XS + 0.37, -0.75, 1.68)), (2626, None), (2638, therm_point()),
    (2696, therm_point()), (2706, None), (2829, (XS - 0.33, -0.34, 0.71)), (2874, (XS + 0.33, -0.3, 1.19)),
    (2912, (XS - 0.33, -0.34, 0.71)), (2946, None), (2983, (WX, 0.0, 0.7)), (3012, None),
]


def hero_look(f):
    def at(v):
        if v is None:
            return _camera_side(f)
        return Vector(v(f)) if callable(v) else Vector(v)
    i = max(k for k, (f0, _) in enumerate(HERO_LOOK) if f0 <= f)
    cur = at(HERO_LOOK[i][1])
    if i and f - HERO_LOOK[i][0] < 12:           # tatapan pindah pelan, tidak patah
        cur = at(HERO_LOOK[i - 1][1]).lerp(cur, smooth((f - HERO_LOOK[i][0]) / 12.0))
    return cur


HERO_CROUCH = [(0, 0.02), (34, 0.05), (78, 0.40), (92, 0.0), (201, 0.0), (202, 0.48), (249, 0.48), (262, 0.0),
               (446, 0.0), (453, 0.50), (482, 0.50), (498, 0.0), (558, 0.0), (568, 0.04), (606, 0.04), (614, 0.0),
               (655, 0.0), (656, 0.55), (696, 0.55), (714, 0.0), (1433, 0.0), (1442, 0.46), (1468, 0.46), (1482, 0.0),
               (1732, 0.0), (1740, 0.12), (1764, 0.12), (1774, 0.0), (2380, 0.0), (2390, 0.16), (2402, 0.0),
               (2828, 0.0), (2829, 0.36), (2942, 0.36), (2960, 0.0)]
HERO_LEAN = [(0, 0.04), (80, 0.14), (94, 0.0), (201, 0.0), (202, 0.26), (249, 0.26), (262, 0.0), (446, 0.0),
             (454, 0.26), (482, 0.26), (498, 0.0), (560, 0.0), (570, 0.10), (600, 0.10), (612, -0.09), (640, -0.09),
             (655, 0.0), (656, 0.30), (696, 0.30), (712, 0.0), (828, 0.0), (838, 0.10), (850, -0.08), (868, -0.08),
             (882, 0.0), (1442, 0.0), (1450, 0.18), (1470, 0.14), (1486, 0.04), (1504, 0.0), (1736, 0.0),
             (1746, 0.16), (1764, 0.16), (1776, 0.0), (2828, 0.0), (2838, 0.20), (2942, 0.20), (2958, 0.0)]

# (f0, f1, tangan, fungsi titik genggam, ramp)
HERO_HANDS = [
    (26, 84, "R", lambda f: roll_center(f) + ROLL_Q @ ROLL_GRIP, 8),
    (94, 143, "R", lambda f: steak_hold(f) + Vector((-0.03, 0.0, -0.05)), 7, "under"),
    (202, 251, "L", lambda f: grinder_at(f) + Vector((0.22, -0.05, 0.01)), 9),
    (202, 251, "R", lambda f: grinder_at(f) + Vector((0.11, -0.04, 0.09)), 9, "top"),
    (320, 392, "R", lambda f: lid_point(f, (0.60, -0.69, 0.0)), 10, "top"),
    (452, 482, "R", lambda f: Vector((-0.34, R + 0.11, R + 0.02)), 8),
    (506, 530, "L", lambda f: lid_point(f, (-0.60, -0.69, 0.0)), 9, "top"),
    (556, 611, "L", lambda f: sack_at(f) + Vector((-0.03, 0.17, -0.05)), 10, "side"),
    (556, 611, "R", lambda f: sack_at(f) + Vector((-0.03, -0.17, -0.05)), 10),
    (660, 698, "R", lambda f: TORCH_LEG[0] + Vector((0.0, 0.0, 0.008 * math.sin(f * 1.7))), 7),
    (828, 850, "R", lambda f: Vector((0.43, -0.29, 1.18)), 8),
    (851, 876, "R", lambda f: Vector((0.68 + 0.02 * math.sin(f * 0.85), -0.76, 1.02 + 0.07 * math.sin(f * 0.75))), 9),
    (942, 972, "L", lambda f: lid_point(f, GRIP_HANDLE) + Vector((0.15, 0.0, 0.0)), 12, "top"),
    (1340, 1374, "R", lambda f: lid_point(f, GRIP_HANDLE) + Vector((-0.15, 0.0, 0.0)), 12, "top"),
    (1434, 1508, "R", lambda f: drill1_state(f)[0] + drill1_state(f)[1] @ DRILL_GRIP, 12),
    (1736, 1768, "L", lambda f: TORCH_SUP[0] + Vector((0.0, 0.0, 0.008 * math.sin(f * 1.7))), 7),
    (2216, 2399, "R", lambda f: plate_at(min(f, 2394)) + Vector((-0.19, 0.0, -0.035)), 6, "under"),
    (2636, 2690, "L", lambda f: drill2_state(f)[0] + drill2_state(f)[1] @ DRILL_GRIP, 8),
    (2838, 2872, "R", lambda f: Vector((XS - 0.33, -0.36, 0.71 + 0.035 * math.sin(f * 0.5))), 8),
    (2912, 2944, "R", lambda f: Vector((XS - 0.33, -0.36, 0.71 - 0.035 * math.sin(f * 0.5))), 8),
]


def hero_hands(f):
    out = {}
    for f0, f1, side, fn, ramp, *grip in HERO_HANDS:
        if f0 < f < f1:
            w = smooth((f - f0) / float(ramp)) * smooth((f1 - f) / float(ramp))
            if w > out.get(side, (None, 0.0))[1]:
                out[side] = (fn(f), w, grip[0] if grip else "side")
    return out


HERO_NODS = (86, 736, 752, 1612, 1894, 2072, 2704, 2956, 3108, 3128)
HERO_SHAKES = ((174, 199), (1390, 1424), (1694, 1724), (2508, 2546), (3014, 3062))


def tired_friend(n, path, face, t0, t1):
    """Setelah mendorong: membungkuk bertumpu pada lutut sambil ngos-ngosan, lalu bangun, menoleh ke Budi,
    mengangguk, dan bergeser dari titik berhenti (path[0]) ke tempat istirahat (path[-1]) pada frame t0..t1."""
    start = path[0]
    dx, dy = face[0] - start[0], face[1] - start[1]
    fx_, fy_ = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy)
    up = 2096 + n * 8
    knee = {s: Vector((start[0] + fx_ * 0.20 - fy_ * k * 0.13, start[1] + fy_ * 0.20 + fx_ * k * 0.13, 0.56))
            for s, k in (("L", 1.0), ("R", -1.0))}
    lens = [math.dist(a, b) for a, b in zip(path, path[1:])]

    def xy(f):
        u = max(0.0, min(1.0, (f - t0) / float(t1 - t0)))
        u = (u * u * (3 - 2 * u) * 0.4 + u * 0.6) * sum(lens)
        for (a, b), ln in zip(zip(path, path[1:]), lens):
            if u <= ln or (a, b) == (path[-2], path[-1]):
                w = min(1.0, u / ln)
                return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w)
            u -= ln

    def speed(f):
        return math.dist(xy(f - 2), xy(f + 2)) / 4.0

    def facing(f):
        x, y = xy(f)
        if speed(f) > 0.012 and sum(lens) > 0.6:                      # jalan jauh: badan menghadap arah jalan
            a, b = xy(f - 2), xy(f + 2)
            return (x + (b[0] - a[0]) * 20, y + (b[1] - a[1]) * 20)
        return face if f < t1 else (x + (5.5 - x) * 0.4, -6.0)

    def hands(f):
        w = smooth((f - 2056) / 12.0) * smooth((up - f) / 16.0)
        return {s: (p, w, "top") for s, p in knee.items()} if w > 0.001 else {}

    def look(f):
        x, y = xy(f)
        if f < up:
            return Vector((x + fx_, y + fy_, 0.3))
        if f < up + 50:
            hx, hy = hero_xy(f)
            return Vector((hx, hy, 1.45))
        if speed(f) > 0.012:
            return Vector((5.6, 0.0, 0.8))
        return Vector((x + (5.5 - x) * 0.3, -6.0, 1.55))

    return dict(kind="work", f0=2056, f1=2225, at_xy=xy, face_xy=facing, speed=speed, look=look, hands=hands,
                crouch=track([(2056, 0.17), (up - 14, 0.17), (up + 4, 0.0)]),
                lean=track([(2056, 0.40), (up - 14, 0.40), (up + 6, 0.0)]),
                pant=track([(2056, 1.0), (up, 0.8), (up + 45, 0.0)]),
                nods=(up + 26, t1 + 12 + n * 7))


def animate_cast(cast):
    hero, a, b, c = cast["budi"], cast["f1"], cast["f2"], cast["f3"]
    errors = []

    def work(f0, f1):
        return dict(kind="work", f0=f0, f1=f1, at_xy=hero_xy, face_xy=hero_face, speed=hero_speed, look=hero_look,
                    crouch=track(HERO_CROUCH), lean=track(HERO_LEAN), hands=hero_hands, nods=HERO_NODS,
                    shakes=HERO_SHAKES, errors=errors)

    animate_sequence(hero, [
        work(0, 1912),
        still("brace", 1913, 1924, (-1.0, -0.22), (6.0, -0.22)),
        move("shove", 1925, 2055, (-1.0, -0.22), (4.6, -0.22)),
        work(2056, 2185),
        move("push", 2186, 2215, (4.65, -0.12), (5.25, -0.12)),
        work(2216, END),
    ])
    worst = {}
    for f, side, err in errors:
        for f0, f1, sd, *_ in HERO_HANDS:
            if sd == side and f0 < f < f1:
                worst[(f0, sd)] = max(worst.get((f0, sd), 0.0), err)
    print("[REACH] jarak tangan ke benda (m):", {f"{k[0]}{k[1]}": round(v, 3) for k, v in sorted(worst.items())}, flush=True)
    # tiga teman: menggeser pemanggang berat, capek, lalu menepi
    for n, (rig, kind, start, stop, via, face, t0, t1) in enumerate((
            (a, "shove", (-1.0, 0.27), (4.6, 0.27), ((5.5, 0.85), (6.25, 0.92)), (6.6, -2.5), 2112, 2176),
            (b, "shove", (-1.55, 0.03), (4.05, 0.03), ((4.12, -0.30),), (5.4, -1.3), 2122, 2150),
            (c, "haul", (0.98, -0.02), (6.58, -0.02), ((7.08, 0.42),), (5.7, -1.4), 2128, 2162))):
        animate_sequence(rig, [
            still("brace" if kind == "shove" else "tug", 1900, 1924, start, (start[0] + 6.0, start[1])),
            move(kind, 1925, 2055, start, stop),
            tired_friend(n, (stop, *via), face, t0, t1),
        ])
        G.key_vis(rig["parts"], [(0, False), (1913, True), (2218, False)])


# ====================================================================== benda pendukung per adegan
def props(cam, g, cast):
    drum, root = g["drum"], g["root"]
    hero = cast["budi"]
    rnd = random.Random(11)

    # ---- 0-92: rol cat, dipegang dan digosokkan naik-turun
    roller = empty("ROLLER", (0.34, -0.237, 1.1))
    roller.rotation_euler = ROLL_Q.to_euler()
    cyl("ROLL", (0, 0, 0), 0.062, 0.25, mat("#2b2b31"), roller, axis="X")
    for x in (-0.128, 0.128):
        cyl(f"ROLL_cap{x:+.0f}{'a' if x < 0 else 'b'}", (x, 0, 0), 0.045, 0.012, mat("#c9d3dd"), roller, axis="X")
    box("ROLL_arm", (0.145, 0.0, -0.035), (0.016, 0.016, 0.085), mat("#8d96a3"), roller)
    box("ROLL_cross", (0.072, -0.02, -0.075), (0.155, 0.016, 0.016), mat("#8d96a3"), roller)
    box("ROLL_shaft", (0.0, -0.09, -0.105), (0.018, 0.17, 0.018), mat("#8d96a3"), roller, rot=(0.42, 0, 0))
    cyl("ROLL_grip", (0.0, -0.20, -0.14), 0.032, 0.12, mat("#e8483c"), roller, axis="Y")
    show([roller], 31, 81)
    for f in range(30, 81, 2):
        key(roller, f, location=tuple(roll_center(f)))
    for i in range(6):
        fx.burst(f"PAINTDROP{i}", (0.0, -R - 0.05, 1.05 - i * 0.16), 40 + i * 6, "chips", count=5, life=12,
                 scale=0.5, seed=200 + i)

    # ---- 93-201: steik dilempar, memantul
    thrown = G.steak("THROWN", (-0.80, -0.48, 1.10), s=1.35)
    show([thrown], 101, 250)
    for f in range(100, 131, 2):
        key(thrown, f, location=tuple(steak_hold(f)), rotation_euler=(0, 0, 0))
    hit_top = (0.0, -0.08, 2 * R + 0.06)
    fx.arc_move(thrown, tuple(steak_hold(130)), hit_top, 130, 152, lift=0.55, spin=5.0)
    fx.arc_move(thrown, hit_top, (0.78, -0.62, 0.05), 154, 178, lift=0.75, spin=8.0)
    for f, z in ((180, 0.05), (184, 0.16), (188, 0.05), (192, 0.09), (196, 0.05)):
        key(thrown, f, location=(0.82, -0.63, z))
    fx.burst("BOING", hit_top, 152, "spark", count=14, life=12, scale=0.8, seed=5)
    fx.burst("THUD", (0.78, -0.62, 0.05), 178, "dust", count=10, life=16, scale=0.7, seed=6)
    fx.icon_world(cam, "cross", (0.02, -0.55, 1.42), 160, 199, size=0.55, name="X_bounce")

    # ---- 202-258: garis potong + gerinda
    line = box("CUTLINE", (0, -R - 0.02, R), (1.0, 0.02, 0.028), mat("#ffe34a", True), line=False)
    for f, u in ((206, 0.0), (214, 0.15), (224, 0.45), (236, 0.75), (248, 1.0)):
        key(line, f, scale=(max(0.02, u * L), 1.0, 1.0), location=(-L / 2 + u * L / 2, -R - 0.02, R))
    show([line], 206, 252)
    grinder = empty("GRINDER", (0, 0, 0))
    cyl("GR_disc", (0, 0, 0), 0.085, 0.018, mat("#c9d3dd"), grinder, axis="Y")
    cyl("GR_body", (0.13, -0.05, 0.05), 0.05, 0.2, mat("#f0b73a"), grinder, axis="X")
    cyl("GR_head", (0.02, -0.035, 0.035), 0.045, 0.07, mat("#59606c"), grinder, axis="X")
    cyl("GR_guard", (0.0, -0.014, 0.012), 0.072, 0.02, mat("#59606c"), grinder, axis="Y")
    cyl("GR_tail", (0.25, -0.05, 0.04), 0.038, 0.07, mat("#2f2c33"), grinder, axis="X")
    cyl("GR_knob", (0.11, -0.04, 0.11), 0.022, 0.09, mat("#2f2c33"), grinder)
    show([grinder], 202, 252)
    for f in range(202, 253):
        key(grinder, f, location=tuple(grinder_at(f)))
    for i, f in enumerate(range(208, 250, 6)):
        u = (f - 208) / 40.0
        fx.burst(f"CUT{i}", (-L / 2 + u * L, -R - 0.08, R), f, "spark", count=12, life=10, scale=0.9, seed=20 + i)
    fx.shake(cam, 250, amp=0.012)
    fx.burst("OPEN", (0.0, -R, R), 262, "spark", count=18, life=14, seed=29)

    # kaleng sarden: "membelah seperti kaleng sarden"
    can = empty("SARDINE", (-0.45, -0.55, 1.36))
    box("S_tin", (0, 0, 0), (0.42, 0.24, 0.08), mat("#c9d3dd"), can)
    box("S_in", (0, 0, 0.042), (0.37, 0.19, 0.006), mat("#e0a100"), can, line=False)
    for i, y in enumerate((-0.055, 0.0, 0.055)):
        ball(f"S_fish{i}", (-0.02, y, 0.055), (0.14, 0.024, 0.016), mat("#6f93b8"), can)
        ball(f"S_eye{i}", (0.085, y - 0.008, 0.070), (0.007, 0.007, 0.006), mat("#1f1a18", True), can, line=False)
        mesh(f"S_tail{i}", [(-0.15, y, 0.058), (-0.19, y - 0.028, 0.058), (-0.19, y + 0.028, 0.058)], [(0, 1, 2)],
             mat("#6f93b8"), can, smooth=False)
    cyl("S_curl", (0.0, 0.16, 0.07), 0.045, 0.40, mat("#e3e8ee"), can, axis="X")
    can.rotation_euler = (math.radians(58), 0.0, math.radians(8))
    pop(can, 258)
    show([can], 258, 303)

    # tetes keringat saat memegang tutup, dan debu saat jatuh
    for i, (x, z) in enumerate(((0.72, 2.05), (1.12, 1.90))):
        fx.icon_world(cam, "drop", (x, 0.1, z), 342 + i * 10, 388, size=0.22, name=f"SWEAT{i}", bob=0.07)
    fx.burst("LIDFALL", (0.0, -1.55, 0.06), 419, "dust", count=12, life=13, scale=0.55, seed=31)
    fx.shake(cam, 419, amp=0.022, dur=10)

    # engsel menempel
    for i, (x, f) in enumerate(((-0.34, 466), (0.34, 486))):
        fx.burst(f"HSPARK{i}", (x, R + 0.09, R), f, "spark", count=18, life=13, seed=40 + i)
    fx.icon_hud(cam, "check", 528, 552, nx=0.80, ny=0.74, size=0.20, name="OK_hinge")

    # ---- arang dituang: karung, rumput terbakar
    sack = empty("SACK", (-0.55, 0.0, 1.2))
    ball("SACK_body", (0, 0, 0), (0.17, 0.13, 0.23), mat("#b98a55"), sack)
    cyl("SACK_neck", (0, 0, 0.23), 0.085, 0.09, mat("#a87844"), sack)
    box("SACK_label", (0, -0.13, -0.01), (0.17, 0.012, 0.11), mat("#2b2624"), sack)
    show([sack], 560, 606)
    tilt = track([(560, 0.2), (568, 1.7), (598, 2.1), (606, 0.4)])
    for f in range(560, 607, 2):
        key(sack, f, location=tuple(sack_at(f)), rotation_euler=(0.0, tilt(f), 0.0))
    scorch = cyl("SCORCH", (0, -0.05, -0.022), 0.88, 0.008, mat("#6d5c2b"), seg=40)
    show([scorch], 612, 1900)
    for f, s in ((612, 0.1), (630, 0.7), (652, 0.95)):
        key(scorch, f, scale=(s * 1.0, s * 0.72, 1.0))
    ring = [(0.82 * math.cos(t), 0.55 * math.sin(t) - 0.08, 0.0) for t in [i * 2 * math.pi / 15 for i in range(15)]]
    G.flames("GRASSFIRE", ring, 614, 656, size=0.34, seed=9)
    G.puffs("GSMOKE", (0.3, -0.1, 0.75), 622, 656, every=5, rise=0.8, color="#8d8a86", size=0.09, seed=12, spread=0.5)
    fx.icon_hud(cam, "exclaim", 622, 652, nx=0.5, ny=0.76, size=0.24, name="WARN_grass")

    # ---- las kaki
    tc.welding_mask(hero, "budi", 660, 699)
    torch_prop("TORCH_LEG", *TORCH_LEG, 667, 692)
    for i in range(4):
        fx.burst(f"WELD{i}", tuple(TORCH_LEG[1]), 669 + i * 7, "spark", count=18, life=11, scale=0.85, seed=50 + i)
    fx.burst("RISE", (0.0, -0.2, 0.08), 700, "dust", count=18, life=20, seed=55)
    fx.icon_hud(cam, "check", 732, 760, nx=0.18, ny=0.74, size=0.20, name="OK_legs")

    # ---- lima menit kemudian: jam besar, hawa panas, jari melepuh
    clock = empty("CLOCK", (0.0, -0.1, 1.95))
    cyl("CK_rim", (0, 0.01, 0), 0.34, 0.05, mat("#e8483c"), clock, axis="Y", seg=36)
    cyl("CK_face", (0, -0.022, 0), 0.285, 0.012, mat("#fffaf0", True), clock, axis="Y", seg=36)
    for i in range(12):
        t = i * math.pi / 6
        box(f"CK_tick{i}", (0.245 * math.sin(t), -0.032, 0.245 * math.cos(t)), (0.022, 0.006, 0.042), mat("#1f1a18", True),
            clock, rot=(0, t, 0), line=False)
    hands = []
    for nm, ln, w, col in (("min", 0.21, 0.022, "#1f1a18"), ("hour", 0.14, 0.032, "#e8483c")):
        h = empty(f"CK_{nm}", (0, -0.042 if nm == "min" else -0.038, 0), clock)
        box(f"CK_{nm}b", (0, 0, ln / 2), (w, 0.006, ln), mat(col, True), h, line=False)
        hands.append(h)
    show([clock], 779, 808)
    pop(clock, 779, base=(1.0, 1.0, 1.0))
    show([clock], 779, 808)
    for f in range(779, 809, 2):
        key(hands[0], f, rotation_euler=(0.0, (f - 779) * 0.60, 0.0))
        key(hands[1], f, rotation_euler=(0.0, (f - 779) * 0.07, 0.0))
    for i, x in enumerate((-0.34, 0.0, 0.34)):
        v, faces = [], []
        for k in range(17):
            z = k * 0.026
            off = 0.05 * math.sin(k * 0.8 + i)
            v += [(off - 0.022, 0, z), (off + 0.022, 0, z)]
        faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(16)]
        w = mesh(f"HEAT{i}", v, faces, mat("#ff6a2c", True), smooth=False)
        w.location = (x, -0.1, 1.35)
        show([w], 826 + i * 3, 903)
        for f in range(826 + i * 3, 903, 4):
            u = ((f - 826) % 24) / 24.0
            key(w, f, location=(x, -0.1, 1.33 + 0.22 * u), scale=(1.0, 1.0, 0.7 + 0.5 * u))
    burn = ball("BURN", (0, 0, 0), (0.055, 0.055, 0.055), mat("#ff2d1f", True))
    show([burn], 846, 902)
    fx.follow_hand(burn, hero, 846, 901, hand="R", upright=True, window=False)
    fx.burst("OUCH", (0.45, -0.55, 1.15), 848, "spark", count=16, life=12, seed=61)
    fx.icon_hud(cam, "exclaim", 852, 896, nx=0.5, ny=0.77, size=0.22, name="WARN_hot")

    # kayu tetap adem: kepingan salju
    flake = empty("FLAKE", (-0.42, -0.62, 1.42))
    for i in range(3):
        t = i * math.pi / 3
        box(f"FL_bar{i}", (0, 0, 0), (0.036, 0.024, 0.44), mat("#59c7ff", True), flake, rot=(0, t, 0))
        for sgn in (1, -1):
            for side in (1, -1):
                tip = Vector((math.sin(t), 0, math.cos(t))) * (0.13 * sgn)
                d = t + side * 0.8 + (0 if sgn > 0 else math.pi)
                box(f"FL_tw{i}{sgn}{side}", (tip.x + 0.035 * math.sin(d), -0.002, tip.z + 0.035 * math.cos(d)),
                    (0.022, 0.018, 0.085), mat("#59c7ff", True), flake, rot=(0, d, 0))
    pop(flake, 940, base=(1.0, 1.0, 1.0))
    show([flake], 940, 983)
    for f in range(950, 983, 4):
        key(flake, f, rotation_euler=(0.0, (f - 950) * 0.03, 0.0))

    # ---- abu: udara tercekik, arang naik, lubang, kaleng
    for i, x in enumerate((-0.3, 0.05, 0.35)):
        fx.icon_world(cam, "cross", (x, -0.62, 1.28 - 0.03 * i), 1068 + i * 6, 1106, size=0.2, name=f"X_air{i}")
    for i in range(7):
        x = (-0.33, -0.11, 0.11, 0.33, 0.0, -0.22, 0.22)[i]
        fx.burst(f"DRILLA{i}", (x, -0.12, H - R + 0.04), 1168 + i * 4, "spark", count=9, life=10, scale=0.6, seed=70 + i)
    for i, f in enumerate(range(1192, 1268, 6)):
        fx.burst(f"ASHFALL{i}", (-0.1 + 0.05 * (i % 5), -0.1, H - R - 0.02), f, "chips", count=5, life=12, scale=0.45,
                 seed=80 + i, floor=0.45)

    # ---- tutup rapat: api mati
    pts = [(-0.34 + 0.17 * i, -0.06 + 0.08 * (i % 2), H - R + 0.22) for i in range(5)]
    G.flames("COALFIRE", pts, 1311, 1362, size=0.30, seed=13)
    G.puffs("CHOKE", (0.0, -R - 0.05, H), 1364, 1400, every=4, rise=0.55, color="#9a968f", size=0.08, seed=14, spread=0.5)
    fx.icon_hud(cam, "cross", 1378, 1424, nx=0.5, ny=0.76, size=0.22, name="X_fire")

    # ---- ventilasi: bor, lalu aliran udara
    drill = make_drill("DRILL")
    drill.rotation_mode = "QUATERNION"
    show([drill], 1445, 1498)
    for f in range(1440, 1504, 2):
        loc, q = drill1_state(f)
        drill.location, drill.rotation_quaternion = loc, q
        drill.keyframe_insert(data_path="location", frame=f)
        drill.keyframe_insert(data_path="rotation_quaternion", frame=f)
    spots = {"bot": (-0.33, -0.33, H - 0.21), "top": (-0.30, -0.08, H + R + 0.02)}
    for i, f in enumerate((1450, 1458, 1466)):
        fx.burst(f"DRB{i}", spots["bot"], f, "spark", count=10, life=10, scale=0.6, seed=90 + i)
    for i, f in enumerate((1483, 1491, 1499)):
        fx.burst(f"DRT{i}", spots["top"], f, "spark", count=10, life=10, scale=0.6, seed=94 + i)
    arrows_in = ep.spawn_chevrons("AIRIN", (-0.95, -0.52, 0.30), (-0.45, -0.52, 0.66), count=4, size=0.20,
                                  color_hex="#2f8fe8")
    arrows_out = ep.spawn_chevrons("AIROUT", (-0.30, -0.2, 1.42), (-0.30, -0.2, 1.90), count=4, size=0.20,
                                   color_hex="#ff6a2c")
    for group, f0 in ((arrows_in, 1550), (arrows_out, 1564)):
        for i, o in enumerate(group):
            show([o], f0 + i * 5, 1624)
            for j, f in enumerate(range(f0 + i * 5, 1624, 5)):
                key(o, f, scale=(1.35, 1.0, 1.35) if j % 4 == 0 else (1.0, 1.0, 1.0))
    G.flames("COALFIRE2", [(p[0], p[1], p[2]) for p in pts], 1578, 1600, size=0.18, seed=15)

    # ---- steik gosong lalu jeruji
    zc = H - R + 0.19 + 0.085
    for i, x in enumerate((-0.2, 0.24)):
        raw = G.steak(f"RAW{i}", (x, -0.06, zc), s=1.25)
        burnt = G.steak(f"BURNT{i}", (x, -0.06, zc), burnt=True, s=1.25)
        for f, dz in ((1634 + i * 5, 0.8), (1642 + i * 5, 0.0), (1646 + i * 5, 0.06), (1650 + i * 5, 0.0)):
            key(raw, f, location=(x, -0.06, zc + dz))
        show([raw], 1634 + i * 5, 1682)
        show([burnt], 1682, 1728)
    G.puffs("BURNSMOKE", (0.0, -0.05, H), 1660, 1724, every=5, rise=0.75, color="#77736d", size=0.085, seed=16,
            spread=0.4)
    fx.burst("ASHPUFF", (0.0, -0.1, zc), 1700, "dust", count=22, life=20, scale=0.8, seed=99)
    fx.icon_hud(cam, "cross", 1690, 1724, nx=0.5, ny=0.77, size=0.22, name="X_burnt")
    torch_prop("TORCH_SUP", *TORCH_SUP, 1743, 1761)
    for i, f in enumerate((1744, 1756)):
        fx.burst(f"SUPW{i}", tuple(TORCH_SUP[1]), f, "spark", count=18, life=12, seed=100 + i)
    zg = H + 0.015
    for i, x in enumerate((-0.24, 0.22)):
        st = G.steak(f"GOOD{i}", (x, -0.03, zg), s=1.3)
        for f, dz in ((1856 + i * 9, 0.75), (1866 + i * 9, 0.0), (1870 + i * 9, 0.08), (1874 + i * 9, 0.0)):
            key(st, f, location=(x, -0.03, zg + dz))
        show([st], 1856 + i * 9, 1909)
    G.puffs("SIZZLE", (0.0, -0.1, H + 0.08), 1870, 1906, every=4, rise=0.45, color="#ffffff", size=0.05, seed=17,
            spread=0.4)
    fx.icon_hud(cam, "check", 1884, 1906, nx=0.80, ny=0.74, size=0.20, name="OK_grate")

    # ---- berat: keringat, jejak seret, matahari
    for i in range(4):
        fx.icon_world(cam, "drop", ((-1.3, -0.95, -1.75, 1.0)[i] + 0.0, -0.35, 2.05), 1940 + i * 8, 1960 + i * 8,
                      size=0.2, name=f"SW_A{i}")
    for i, f in enumerate(range(1945, 2050, 14)):
        x = grill_x(f)
        for k, dx in enumerate((-1.0, 1.0)):
            fx.burst(f"DRAG{i}_{k}", (x + dx * 0.5, -0.25, 0.05), f, "dust", count=7, life=16, scale=0.6,
                     seed=110 + i * 2 + k)
    for i, (dx, z) in enumerate(((-1.0, 2.0), (0.9, 2.1))):
        for k, f in enumerate((1962, 2000, 2030)):
            x = grill_x(f)
            fx.icon_world(cam, "drop", (x + dx, -0.4, z), f + i * 6, f + 22 + i * 6, size=0.22,
                          name=f"SW_B{i}{k}", bob=0.06)
    for i, (x, y) in enumerate(((5.15, -0.23), (6.05, -0.23))):
        fx.burst(f"AXW{i}", (x, y - 0.05, 0.14), 2098 + i * 4, "spark", count=18, life=12, seed=120 + i)
    for i, y in enumerate((-0.4, 0.4)):
        fx.burst(f"WHEEL{i}", (6.05, y - 0.08, 0.13), 2150 + i * 14, "spark", count=12, life=11, seed=124 + i)
    fx.icon_hud(cam, "check", 2196, 2214, nx=0.80, ny=0.74, size=0.20, name="OK_wheel")

    # ---- repot memegang piring
    plate = empty("PLATE", (5.45, -0.75, 1.15))
    cyl("PL_dish", (0, 0, 0), 0.22, 0.026, mat("#ffffff"), plate, seg=30)
    cyl("PL_ring", (0, 0, 0.015), 0.16, 0.006, mat("#cfe3f7"), plate, seg=30, line=False)
    G.steak("PL_s1", (-0.07, 0.0, 0.055), parent=plate, s=0.85)
    G.steak("PL_s2", (0.09, -0.02, 0.085), parent=plate, s=0.8)
    show([plate], 2216)
    for f in range(2216, 2396, 2):
        wob = track([(2216, 0.25), (2250, 1.0), (2308, 1.0), (2322, 0.2), (2376, 0.0)])(f)
        key(plate, f, location=tuple(plate_at(f)),
            rotation_euler=(0.20 * wob * math.sin(f * 0.34), 0.22 * wob * math.cos(f * 0.42), 0.0))
    fx.icon_world(cam, "drop", (5.45, -0.6, 2.05), 2262, 2310, size=0.22, name="SW_plate", bob=0.07)
    tongs = empty("TONGS", (0, 0, 0))
    for dx in (-0.018, 0.018):
        box(f"TG{dx:+.0f}{'a' if dx < 0 else 'b'}", (dx, 0, 0.14), (0.012, 0.02, 0.3), mat("#c9d3dd"), tongs)
    fx.follow_hand(tongs, hero, 2216, 2392, hand="L", lean_up=0.2)
    for i in range(3):
        fx.burst(f"PLANK{i}", (XS, -R - 0.1 - i * 0.08, H), 2330 + i * 17, "spark", count=7, life=9, scale=0.45,
                 seed=130 + i)
    fx.icon_hud(cam, "check", 2384, 2408, nx=0.80, ny=0.74, size=0.20, name="OK_shelf")

    # ---- tutup rapat: tidak bisa melihat
    G.puffs("RIBSMOKE", (XS - 0.3, -0.12, H + R + 0.08), 2440, 2625, every=9, rise=0.6, color="#e8e6e2", size=0.065,
            seed=18, spread=0.05)
    for i, (x, z) in enumerate(((-0.45, 1.78), (0.0, 2.02), (0.45, 1.80))):
        fx.icon_world(cam, "question", (XS + x, -0.2, z), 2506 + i * 9, 2551, size=0.34, name=f"Q{i}", bob=0.08)
    dry = ribs("DRY", (XS - 0.37, -0.75, 1.68), "#5a3b26", 0.74)
    raw = ribs("RAWR", (XS + 0.37, -0.75, 1.68), "#f2939a", 1.02)
    for o, f, x in ((dry, 2566, -0.37), (raw, 2598, 0.37)):
        pop(o, f, base=(1.0, 1.0, 1.0))
        show([o], f, 2627)
        fx.icon_world(cam, "cross", (XS + x, -0.85, 1.40), f + 10, 2626, size=0.24, name=f"X_rib{f}")

    # ---- bor tutup, pasang termometer
    drill2 = make_drill("DRILL2")
    drill2.rotation_mode = "QUATERNION"
    show([drill2], 2642, 2684)
    for f in range(2640, 2687, 2):
        loc, q = drill2_state(f)
        drill2.location, drill2.rotation_quaternion = loc, q
        drill2.keyframe_insert(data_path="location", frame=f)
        drill2.keyframe_insert(data_path="rotation_quaternion", frame=f)
    th = therm_point()
    for i, f in enumerate((2648, 2656, 2664, 2672)):
        fx.burst(f"DRL{i}", (th.x, th.y - 0.05, th.z), f, "spark", count=12, life=11, scale=0.7, seed=140 + i)
    fx.burst("THERMPOP", (th.x, th.y - 0.08, th.z), 2694, "confetti", count=20, life=22, scale=0.6, seed=145)

    # ---- atur suhu
    fx.gauge(cam, "SUHU", 1.0, "#e8483c", 2830, 2866, ny=0.80, name="G_hot")
    fx.gauge(cam, "SUHU", 0.62, "#45b95a", 2866, 2895, ny=0.80, name="G_ok")
    fx.gauge(cam, "SUHU", 0.18, "#3d8bea", 2896, 2930, ny=0.80, name="G_cold")
    fx.gauge(cam, "SUHU", 0.62, "#45b95a", 2930, 2940, ny=0.80, name="G_ok2")
    fx.icon_world(cam, "exclaim", (XS + 0.33, -0.6, 1.62), 2832, 2862, size=0.26, name="E_hot")


def drill_at(tip, rot):
    """Posisi badan bor supaya ujung mata bor (0, 0.24, 0 lokal) tepat di `tip`."""
    return Vector(tip) - Euler(rot).to_matrix() @ Vector((0.0, 0.24 * DRILL_S, 0.0))


def make_drill(name):
    """Bor tangan: rumah motor, gigi, penjepit mata bor beralur, gagang pistol, pelatuk, dan baterai."""
    d = empty(name, (0, 0, 0))
    d.scale = (DRILL_S,) * 3
    yellow, dark, steel, red = mat("#f6b92f"), mat("#2f2c33"), mat("#c9d3dd"), mat("#e8483c")
    cyl(f"{name}_body", (0.0, -0.01, 0.0), 0.070, 0.17, yellow, d, axis="Y")
    ball(f"{name}_back", (0.0, -0.095, 0.0), (0.070, 0.045, 0.070), dark, d)
    cyl(f"{name}_band", (0.0, 0.045, 0.0), 0.073, 0.022, dark, d, axis="Y")
    for i in range(3):
        for sx in (-1, 1):
            box(f"{name}_vent{i}{'a' if sx < 0 else 'b'}", (sx * 0.069, -0.065 + i * 0.025, 0.005), (0.008, 0.010, 0.055),
                dark, d, line=False)
    cyl(f"{name}_gear", (0.0, 0.095, 0.0), 0.052, 0.042, steel, d, axis="Y")
    cyl(f"{name}_ring", (0.0, 0.124, 0.0), 0.040, 0.018, dark, d, axis="Y")
    cyl(f"{name}_chuck", (0.0, 0.148, 0.0), 0.031, 0.032, steel, d, axis="Y")
    cyl(f"{name}_jaw", (0.0, 0.170, 0.0), 0.018, 0.016, dark, d, axis="Y")
    cyl(f"{name}_bit", (0.0, 0.205, 0.0), 0.0095, 0.062, steel, d, axis="Y")
    for i in range(3):
        cyl(f"{name}_flute{i}", (0.0, 0.190 + i * 0.018, 0.0), 0.0150, 0.006, steel, d, axis="Y")
    box(f"{name}_grip", (0.0, -0.062, -0.130), (0.052, 0.068, 0.150), dark, d, rot=(-0.20, 0, 0))
    box(f"{name}_trigger", (0.0, -0.012, -0.090), (0.022, 0.030, 0.048), red, d)
    box(f"{name}_batt", (0.0, -0.075, -0.228), (0.090, 0.125, 0.060), dark, d)
    box(f"{name}_battline", (0.0, -0.075, -0.196), (0.094, 0.129, 0.012), yellow, d, line=False)
    return d


def torch_prop(name, grip, tip, f0, f1):
    """Stang las: gagang, batang elektroda, dan ujung membara dari `grip` ke `tip`."""
    d = tip - grip
    t = empty(name, tuple(grip))
    t.rotation_euler = d.to_track_quat("Y", "Z").to_euler()
    cyl(f"{name}_handle", (0.0, 0.0, 0.0), 0.028, 0.13, mat("#2f2c33"), t, axis="Y")
    cyl(f"{name}_guard", (0.0, 0.07, 0.0), 0.045, 0.014, mat("#e8483c"), t, axis="Y")
    cyl(f"{name}_rod", (0.0, (0.07 + d.length) / 2, 0.0), 0.008, d.length - 0.07, mat("#c9d3dd"), t, axis="Y")
    ball(f"{name}_tip", (0.0, d.length, 0.0), (0.022,) * 3, mat("#ffb43a", True), t, line=False)
    show([t], f0, f1)
    return t


def ribs(name, loc, meat, s):
    """Iga kecil: daging dengan ruas tulang."""
    root = empty(name, loc)
    ball(f"{name}_slab", (0, 0, 0), (0.24 * s, 0.07 * s, 0.14 * s), mat(meat), root)
    for i, x in enumerate((-0.135, -0.045, 0.045, 0.135)):
        cyl(f"{name}_bone{i}", (x * s, -0.02 * s, 0.0), 0.020 * s, 0.36 * s, mat("#fff3df"), root)
        for z in (-0.18, 0.18):
            ball(f"{name}_knob{i}{z:+.0f}{'u' if z > 0 else 'd'}", (x * s, -0.02 * s, z * s), (0.028 * s,) * 3,
                 mat("#fff3df"), root, seg=10, rows=7)
    return root


# ====================================================================== termometer besar & peringatan
def dial_stage(cam):
    base = empty("BIGDIAL", (DX, 0.0, 1.25))
    cyl("BD_rim", (0, 0.06, 0), 0.82, 0.1, mat("#c9d3dd"), base, axis="Y", seg=48)
    cyl("BD_face", (0, 0.0, 0), 0.72, 0.02, mat("#fffaf0", True), base, axis="Y", seg=48)
    for a0, a1, col in ((142, 210, "#3d8bea"), (68, 138, "#45b95a"), (-30, 64, "#e8483c")):
        v = []
        for i in range(13):
            t = math.radians(a0 + (a1 - a0) * i / 12)
            v += [(0.66 * math.cos(t), -0.016, 0.66 * math.sin(t)), (0.50 * math.cos(t), -0.016, 0.50 * math.sin(t))]
        mesh(f"BD_zone{a0}", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(12)], mat(col, True), base,
             smooth=False)
    coil = empty("BD_coil", (0, -0.07, 0), base)
    n, turns = 150, 3.2
    v = []
    for i in range(n + 1):
        u = i / n
        t = u * turns * 2 * math.pi
        r = 0.07 + 0.30 * u
        for w in (-0.022, 0.022):
            v.append(((r + w) * math.cos(t), 0.0, (r + w) * math.sin(t)))
    mesh("BD_spiral", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], mat("#e08a2c", True), coil,
         smooth=False)
    needle = empty("BD_needle", (0, -0.11, 0), base)
    mesh("BD_nd", [(-0.028, 0, -0.05), (0.028, 0, -0.05), (0.008, 0, 0.62), (-0.008, 0, 0.62)], [(0, 1, 2, 3)],
         mat("#1f1a18", True), needle, smooth=False)
    cyl("BD_hub", (0, -0.015, 0), 0.075, 0.03, mat("#e8483c"), needle, axis="Y")
    # -70 derajat (kiri, dingin) -> +45 (kanan, panas)
    for f, a in ((2720, -1.2), (2750, -1.2), (2766, -0.45), (2772, -0.6), (2790, 0.1), (2796, -0.05), (2814, 0.75),
                 (2820, 0.65), (2835, 0.7)):
        key(needle, f, rotation_euler=(0.0, a, 0.0))
        key(coil, f, rotation_euler=(0.0, a * 2.2, 0.0), scale=(1.0 - a * 0.10, 1.0, 1.0 - a * 0.10))
    for i, x in enumerate((-0.46, 0.0, 0.46)):
        arrows = ep.spawn_chevrons(f"HEATUP{i}", (DX + x, -0.18, 0.08), (DX + x, -0.18, 0.46), count=3, size=0.17,
                                   color_hex="#ff6a2c")
        for j, o in enumerate(arrows):
            show([o], 2744 + j * 4 + i * 2, 2830)
            for k, f in enumerate(range(2744 + j * 4 + i * 2, 2830, 5)):
                key(o, f, scale=(1.35, 1.0, 1.35) if k % 3 == 0 else (1.0, 1.0, 1.0))


def barrel(name, x, body, band):
    root = empty(name, (x, 0.0, 0.0))
    cyl(f"{name}_b", (0, 0, 0.44), 0.29, 0.88, mat(body), root, seg=30)
    for z in (0.02, 0.29, 0.59, 0.87):
        cyl(f"{name}_r{z}", (0, 0, z), 0.305, 0.036, mat(band), root, seg=30)
    cyl(f"{name}_top", (0, 0, 0.895), 0.27, 0.012, mat(body), root, seg=30)
    cyl(f"{name}_bung", (0.1, -0.08, 0.91), 0.045, 0.03, mat(band), root)
    return root


def warning_stage(cam):
    gal = barrel("GALV", WX - 0.74, "#ccd6df", "#9aa7b4")
    rnd = random.Random(5)
    for i in range(26):                      # corak bunga seng
        t = rnd.uniform(-2.6, -0.55)
        z = rnd.uniform(0.08, 0.82)
        v = []
        for k in range(6):
            a = k * math.pi / 3 + rnd.uniform(-0.3, 0.3)
            rr = rnd.uniform(0.025, 0.06)
            tt = t + rr * math.cos(a) / 0.292
            v.append((0.296 * math.cos(tt), 0.296 * math.sin(tt), z + rr * math.sin(a)))
        mesh(f"SPANGLE{i}", v, [(0, 1, 2, 3, 4, 5)], mat("#eef4f9" if i % 2 else "#aebbc8", True), gal, smooth=False,
             line=False)
    chem = barrel("CHEM", WX - 0.02, "#2f6fd0", "#24518f")
    box("LBL", (0, -0.30, 0.44), (0.34, 0.012, 0.34), mat("#ffd23f", True), chem)
    ball("SKULL", (0, -0.312, 0.49), (0.092, 0.012, 0.085), mat("#1f1a18", True), chem, line=False)
    box("JAW", (0, -0.312, 0.405), (0.09, 0.012, 0.055), mat("#1f1a18", True), chem, line=False)
    for x in (-0.034, 0.034):
        ball(f"EYE{x:+.0f}{'l' if x < 0 else 'r'}", (x, -0.326, 0.49), (0.022, 0.006, 0.024), mat("#ffd23f", True), chem,
             line=False)
    good = barrel("GOOD", WX + 0.70, G.PAINT, G.RIM)
    ball("GOOD_flame", (0, -0.305, 0.46), (0.07, 0.014, 0.10), mat("#ff8f1f", True), good)
    tri = empty("TRI", (WX - 0.05, -0.1, 1.95))
    mesh("TRI_o", [(-0.36, 0, -0.27), (0.36, 0, -0.27), (0.0, 0, 0.36)], [(0, 1, 2)], mat("#1f1a18", True), tri,
         smooth=False)
    mesh("TRI_i", [(-0.28, -0.012, -0.22), (0.28, -0.012, -0.22), (0.0, -0.012, 0.27)], [(0, 1, 2)],
         mat("#ffd23f", True), tri, smooth=False)
    box("TRI_bar", (0, -0.03, -0.01), (0.06, 0.012, 0.22), mat("#1f1a18", True), tri, line=False)
    ball("TRI_dot", (0, -0.03, -0.17), (0.035, 0.01, 0.035), mat("#1f1a18", True), tri, line=False)
    pop(tri, 2985, base=(1.0, 1.0, 1.0))
    for f, k in ((3000, 1.0), (3006, 1.16), (3012, 1.0), (3018, 1.16), (3024, 1.0)):
        key(tri, f, scale=(k, k, k))
    show([tri], 2985)
    fx.icon_world(cam, "cross", (WX - 0.74, -0.55, 0.55), 3042, END, size=0.52, name="X_galv")
    fx.icon_world(cam, "cross", (WX - 0.02, -0.56, 0.55), 3076, END, size=0.52, name="X_chem")
    fx.icon_world(cam, "check", (WX + 0.70, -0.55, 1.18), 3104, END, size=0.40, name="OK_clean")
    for i, (x, f) in enumerate(((-0.74, 3042), (-0.02, 3076))):
        fx.shake(cam, f, amp=0.014)
    fx.burst("CONF_end", (WX + 0.4, -0.8, 1.9), 3106, "confetti", count=40, life=44, scale=0.9, seed=150)


# ====================================================================== kamera
def camera_path():
    cam, tgt = create_narrative_camera(location=(0.35, -4.5, 1.75), target=(0.0, 0.0, 0.85), lens_mm=26.0)
    ek.crisp_camera(cam)

    def at(f, p, l):
        key(cam, f, location=p)
        key(tgt, f, location=l)

    def whip(fa, fb, a, b, d=1):
        at(fa, *a)
        add_whip_pan_link(cam, tgt, fa, fb, a[0], a[1], b[0], b[1], swing_direction=d, lens_from=26, lens_to=26)

    # 1 halaman: drum dicat
    p1a, p1b = ((0.35, -4.5, 1.75), (0.0, 0.0, 0.85)), ((0.22, -3.25, 1.45), (0.12, 0.0, 0.75))
    at(0, *p1a)
    at(60, *p1b)
    # 2 steik memantul
    p2 = ((-0.05, -4.4, 1.55), (-0.14, 0.0, 0.72))
    whip(86, 100, p1b, p2)
    at(196, (-0.05, -4.2, 1.5), (-0.13, 0.0, 0.68))
    # 3 membelah
    p3 = ((0.22, -3.35, 1.6), (0.12, 0.0, 0.55))
    add_impact_glitch_link(cam, tgt, 196, 212, (-0.05, -4.2, 1.5), (-0.13, 0.0, 0.68), p3[0], p3[1],
                           trigger_style="impact_flash")
    at(212, *p3)
    at(244, (0.45, -3.4, 1.6), (0.36, 0.0, 0.55))
    at(268, (0.2, -3.45, 1.6), (0.12, 0.0, 0.66))
    at(304, (0.2, -3.55, 1.7), (0.1, 0.0, 0.78))
    at(388, (0.3, -3.5, 1.75), (0.14, 0.0, 0.8))
    at(424, (0.1, -3.6, 1.85), (0.0, -0.5, 0.45))
    # 4 engsel (dari belakang)
    p4 = ((0.15, 3.15, 1.65), (-0.30, 0.2, 0.6))
    whip(433, 447, ((0.1, -3.6, 1.85), (0.0, -0.5, 0.45)), p4)
    at(497, (-0.1, 2.95, 1.35), (-0.28, 0.36, 0.52))
    at(553, (0.2, 3.25, 1.8), (-0.32, 0.2, 0.65))
    # 5 arang & rumput terbakar
    p5 = ((0.2, -3.0, 1.75), (-0.12, 0.0, 0.62))
    whip(553, 567, ((0.2, 3.25, 1.8), (-0.32, 0.2, 0.65)), p5, d=-1)
    at(600, (0.0, -3.2, 1.8), (-0.24, 0.0, 0.58))
    at(649, (-0.05, -3.55, 1.55), (-0.22, 0.0, 0.5))
    # 6 kaki
    p6 = ((-0.2, -3.55, 1.4), (0.28, 0.0, 0.55))
    whip(649, 663, ((-0.05, -3.55, 1.55), (-0.22, 0.0, 0.5)), p6)
    at(694, (-0.1, -3.45, 1.35), (0.3, 0.0, 0.55))
    at(732, (0.15, -3.6, 1.5), (0.28, 0.0, 0.8))
    # 7 lima menit kemudian: panas
    p7a, p7b = ((0.15, -3.6, 1.5), (0.28, 0.0, 0.8)), ((0.15, -3.55, 1.7), (0.08, 0.0, 1.15))
    add_sky_morph_link(cam, tgt, 767, 787, p7a[0], p7a[1], p7b[0], p7b[1])
    at(802, *p7b)
    at(828, (0.35, -3.05, 1.55), (0.38, 0.0, 0.98))
    at(900, (0.38, -2.95, 1.55), (0.42, 0.0, 1.0))
    at(935, (0.18, -2.85, 1.5), (0.16, -0.2, 1.05))
    at(1006, (0.12, -3.0, 1.6), (0.12, 0.0, 1.0))
    # 8 di dalam drum: abu (potongan)
    p8 = ((0.02, -2.0, 1.55), (0.0, 0.0, 0.66))
    add_zoom_through_link(cam, tgt, 1008, 1028, (0.12, -3.0, 1.6), (0.0, -0.2, 0.95), p8[0], p8[1],
                          lens_start=26, lens_peak=48, lens_end=26, emerge_ratio=0.85)
    at(1100, (-0.05, -1.85, 1.45), (0.0, 0.0, 0.68))
    at(1165, (0.0, -1.95, 1.6), (0.0, 0.0, 0.68))
    at(1215, (0.05, -2.35, 1.2), (0.0, 0.0, 0.62))
    at(1304, (0.1, -2.5, 1.15), (0.0, 0.0, 0.62))
    # 9 tutup rapat & ventilasi
    p9 = ((-0.4, -3.45, 1.65), (-0.3, 0.0, 0.9))
    whip(1304, 1318, ((0.1, -2.5, 1.15), (0.0, 0.0, 0.62)), p9)
    at(1430, (-0.45, -3.35, 1.6), (-0.35, 0.0, 0.9))
    at(1500, (-0.75, -3.1, 1.5), (-0.45, 0.0, 0.9))
    at(1580, (-0.6, -3.35, 1.55), (-0.36, 0.0, 0.95))
    at(1620, (-0.55, -3.4, 1.55), (-0.35, 0.0, 0.95))
    # 10 jeruji pemanggang
    p10 = ((-0.15, -3.15, 2.5), (-0.3, 0.0, 0.78))
    add_trigger_wipe_link(cam, tgt, 1620, 1636, (-0.55, -3.4, 1.55), (-0.35, 0.0, 0.95), p10[0], p10[1],
                          lens_from=26, lens_to=26, wiper_color="#8a5a34")
    at(1720, (-0.17, -2.95, 2.4), (-0.3, 0.0, 0.78))
    at(1850, (-0.2, -3.1, 2.55), (-0.34, 0.0, 0.8))
    at(1906, (-0.15, -3.0, 2.15), (-0.3, 0.0, 0.8))
    # 11 berat: digeser bertiga lalu diberi roda
    p11 = ((0.1, -5.2, 1.95), (-0.15, 0.0, 0.85))
    whip(1906, 1920, ((-0.15, -3.0, 2.15), (-0.3, 0.0, 0.8)), p11)
    for f in range(1932, 2056, 12):
        x = grill_x(f)
        at(f, (x + 0.1, -5.1, 1.9), (x - 0.15, 0.0, 0.85))
    at(2066, (5.65, -4.8, 1.7), (5.42, 0.0, 0.74))
    at(2110, (5.55, -4.5, 1.35), (5.45, 0.0, 0.62))
    at(2180, (5.65, -4.3, 1.35), (5.52, 0.0, 0.62))
    at(2210, (6.0, -3.9, 1.5), (5.9, 0.0, 0.75))
    # 12 rak
    p12 = ((5.75, -3.45, 1.7), (5.82, 0.0, 0.95))
    add_impact_glitch_link(cam, tgt, 2210, 2226, (6.0, -3.9, 1.5), (5.9, 0.0, 0.75), p12[0], p12[1],
                           trigger_style="impact_flash")
    at(2226, *p12)
    at(2310, (5.75, -3.15, 1.65), (5.85, 0.0, 0.98))
    at(2380, (5.95, -3.05, 1.6), (5.95, 0.0, 0.95))
    at(2405, (5.95, -3.05, 1.6), (5.95, 0.0, 0.95))
    # 13 tutup rapat: termometer
    p13 = ((6.45, -3.6, 1.65), (6.35, 0.0, 1.12))
    add_sky_morph_link(cam, tgt, 2419, 2441, (5.95, -3.05, 1.6), (5.95, 0.0, 0.95), p13[0], p13[1])
    at(2500, (6.45, -3.5, 1.65), (6.36, 0.0, 1.14))
    at(2548, (6.45, -3.6, 1.7), (6.36, 0.0, 1.35))
    at(2625, (6.45, -3.5, 1.65), (6.38, 0.0, 1.35))
    at(2660, (6.72, -2.85, 1.55), (6.58, 0.0, 1.08))
    at(2712, (6.68, -2.55, 1.45), (6.6, 0.0, 1.1))
    # 14 di dalam termometer
    p14 = ((DX, -3.05, 1.35), (DX, 0.0, 1.05))
    add_zoom_through_link(cam, tgt, 2712, 2732, (6.68, -2.55, 1.45), (6.53, -0.3, 1.17), p14[0], p14[1],
                          lens_start=26, lens_peak=50, lens_end=26, emerge_ratio=0.85)
    at(2822, (DX, -2.75, 1.33), (DX, 0.0, 1.08))
    # 15 atur suhu
    p15 = ((5.9, -3.15, 1.3), (5.83, 0.0, 0.98))
    whip(2822, 2836, ((DX, -2.75, 1.33), (DX, 0.0, 1.08)), p15, d=-1)
    at(2895, (5.9, -3.05, 1.3), (5.83, 0.0, 0.96))
    at(2974, (5.9, -3.0, 1.35), (5.84, 0.0, 0.98))
    # 16 peringatan
    p16 = ((WX + 0.24, -4.05, 1.65), (WX + 0.23, 0.0, 0.93))
    whip(2974, 2988, ((5.9, -3.0, 1.35), (5.84, 0.0, 0.98)), p16)
    at(3098, (WX + 0.24, -3.9, 1.6), (WX + 0.23, 0.0, 0.93))
    at(END, (WX + 0.27, -3.8, 1.58), (WX + 0.25, 0.0, 0.93))

    scene = bpy.context.scene
    scene.render.use_motion_blur = True
    keys = [(0, 0.0)]
    for fa, fb in ((86, 100), (433, 447), (553, 567), (649, 663), (1304, 1318), (1906, 1920), (2822, 2836), (2974, 2988)):
        keys += [(fa - 1, 0.0), (fa, 0.5), (fb, 0.5), (fb + 1, 0.0)]
    for f, v in keys:
        scene.render.motion_blur_shutter = v
        scene.render.keyframe_insert(data_path="motion_blur_shutter", frame=f)
    return cam, tgt


LABELS = (("1 TUTUP", 290, 344), ("2 ENGSEL", 530, 556), ("3 KAKI", 736, 760), ("4 PEGANGAN", 986, 1008),
          ("5 PENAMPUNG ABU", 1274, 1303), ("6 VENTILASI", 1586, 1622), ("7 JERUJI", 1857, 1905),
          ("8 RODA", 2185, 2211), ("9 RAK", 2382, 2408), ("10 TERMOMETER", 2942, 2974))


def build_world(project_dir: Path, story) -> dict:
    toon.setup(bpy.context.scene)
    # pemeran dulu, selagi adegan masih kosong: keyframe pose jauh lebih cepat
    cast = build_cast(project_dir)
    animate_cast(cast)
    toon.blob_shadows({"budi": cast["budi"]["armature"]}, "#6fa83f", 0, END)
    yard.build(DX, WX)

    g = G.build_grill("GR", at=(0.0, 0.0))
    animate_grill(g)

    cam, _ = camera_path()
    props(cam, g, cast)
    dial_stage(cam)
    warning_stage(cam)
    for text, f0, f1 in LABELS:
        ek.spawn_counter_hud(cam, [text], f0, f1, ny=0.855, wfrac=0.56, name=f"L{f0}")
    bpy.context.scene.frame_set(0)
    toon.finish(bpy.context.scene, cam)
    return {"cast": cast, "camera": cam}
