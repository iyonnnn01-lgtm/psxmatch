"""explainer-piramida v3: gaya kartun (dataran + UFO, tambang + timbangan, jalur pasir, tanjakan + susunan lapis)."""
import math
from pathlib import Path
import bpy
from mathutils import Vector
from engine_bpy.onetake_cam import (create_narrative_camera, keyframe_leg_beat, add_zoom_through_link,
                                    add_whip_pan_link, add_sky_morph_link)
from engine_bpy.pose_kit import animate_sequence, _ease_profile
from engine_bpy import explainer_kit as ek
from engine_bpy import explainer_props as ep
from engine_bpy import fx_kit as fx
from engine_bpy import toon_kit as toon
from engine_bpy import toon_char as tc
from src.cast import build_cast
from src.decor import build_decor

L1, L2, L3 = (130, 170), (406, 434), (706, 734)     # link: (a, b); tukar lokasi di tengah
M1, M2, M3 = 150, 420, 720
END = 1199

QX, TX, RX = -70.0, -63.8, 70.0                     # tambang, timbangan, jalur
RAMP_X0, RAMP_X1, RAMP_H = 130.0, 139.0, 2.4
PYR = (143.0, 8.0)
STRIKES = (200, 232, 264)
FACES = {   # (frame, raut)
    "guide": [(0, "smile"), (30, "wow"), (62, "smile"), (96, "happy"), (150, "smile"), (641, "happy"), (950, "smile"),
              (1041, "happy")],
    "boss": [(0, "smile"), (30, "wow"), (95, "smile"), (128, "happy"), (150, "smile"), (1046, "happy")],
    "w1": [(0, "smile"), (30, "wow"), (95, "smile"), (128, "happy"), (150, "effort"), (291, "happy"), (420, "effort"),
           (541, "sad"), (610, "effort"), (700, "happy"), (728, "effort"), (851, "happy")],
    "w2": [(0, "smile"), (30, "wow"), (95, "smile"), (128, "happy"), (150, "smile"), (270, "wow"), (300, "happy"),
           (420, "effort"), (541, "sad"), (610, "smile"), (700, "happy"), (728, "effort"), (851, "happy")],
    "w3": [(0, "smile"), (30, "wow"), (95, "smile"), (128, "happy"), (150, "smile"), (420, "effort"), (541, "sad"),
           (610, "effort"), (700, "happy"), (728, "effort"), (851, "happy")],
    "x1": [(0, "smile"), (1043, "happy")],
    "x2": [(0, "smile"), (1043, "happy")],
    "x3": [(0, "smile"), (1043, "happy")],
}


def _key(obj, frame, **vals):
    for k, v in vals.items():
        setattr(obj, k, v)
        obj.keyframe_insert(data_path=k, frame=frame)


def _ramp_z(x, y=0.0):
    return max(0.0, min(RAMP_H, RAMP_H * (x - RAMP_X0) / (RAMP_X1 - RAMP_X0)))


def _road_x(f):
    """Kereta: macet di pasir kering (420-540), diam saat disiram, meluncur (610-699)."""
    if f < 610:
        return 66.0 + 0.10 * _ease_profile((f - 430) / 100.0, 0.3, 0.3)
    if f < 700:
        return 66.1 + 5.4 * _ease_profile((f - 610) / 89.0, 0.1, 0.2)
    return 71.5 + (f - 699) * 0.012


def _ramp_sled_x(f):
    return 131.2 + 5.2 * _ease_profile((f - 728) / 122.0, 0.08, 0.08)


PULLERS = ((2.05, -0.42), (2.85, 0.42))   # (jarak di depan kereta, sisi) untuk w1 dan w2
PUSHER_DX = -1.62


def _ropes(prefix, root, slope=0.0):
    """Tali dari muka balok ke genggaman penarik (pose `haul`), dalam koordinat kereta yang miring `slope`."""
    for i, (dx, y) in enumerate(PULLERS):
        x, h = dx - 0.20, 0.87
        end = (x / math.cos(slope) + h * math.sin(slope), y - 0.14, h * math.cos(slope) - 0.02)
        r = ep.spawn_rope(f"{prefix}_{i}", (0.76, y - 0.14, 0.50), end, radius=0.030)
        r.parent = root


def _lerp_keys(keys, f):
    if f <= keys[0][0]:
        return keys[0][1]
    for (a, va), (b, vb) in zip(keys[:-1], keys[1:]):
        if f <= b:
            u = (f - a) / float(b - a)
            return va + (vb - va) * u * u * (3 - 2 * u)
    return keys[-1][1]


def _still(kind, f0, f1, at, face, **kw):
    return dict(kind=kind, f0=f0, f1=f1, at_xy=at, face_xy=face, **kw)


def _move(kind, f0, f1, a, b, **kw):
    kw.setdefault("ease", (0.1, 0.1))
    return dict(kind=kind, f0=f0, f1=f1, start_xy=a, end_xy=b, **kw)


def _animate_cast(cast):
    g, boss, w1, w2, w3 = (cast[k] for k in ("guide", "boss", "w1", "w2", "w3"))
    front = (0.0, -15.0)
    beats = [(f - M1) / 30.0 for f in STRIKES]

    animate_sequence(g, [
        _still("point", 0, 61, (0.3, -3.9), (-3.0, -4.6)),
        _still("shrug", 62, 94, (0.3, -3.9), front),
        _still("talk", 95, 127, (0.3, -3.9), front),
        _still("cheer", 128, M1 - 1, (0.3, -3.9), front),
        _still("idle", M1, M2 - 1, (-76.0, 2.0), (-70.0, -5.0)),
        _still("idle", M2, 519, (62.0, -2.5), (70.0, -2.5)),
        _move("walk", 520, 547, (64.4, -2.4), (67.15, -1.25)),
        _still("pour", 548, 604, (67.15, -1.25), (80.0, -1.25)),
        _move("walk", 605, 640, (67.15, -1.25), (64.8, -2.8)),
        _still("cheer", 641, M3 - 1, (64.8, -2.8), (66.0, -9.0)),
        _still("idle", M3, 1027, (149.2, -4.0), (143.0, -4.3)),
        _move("walk", 1028, 1068, (149.2, -4.0), (143.1, -4.3)),
        _still("cheer", 1069, END, (143.1, -4.3), (143.0, -12.0)),
    ])
    animate_sequence(boss, [
        _still("idle", 0, 85, (-8.0, -2.0), front),
        _move("walk", 86, 112, (-5.4, -2.0), (-1.95, -2.3)),
        _still("cheer", 113, M1 - 1, (-1.95, -2.3), front),
        _still("idle", M1, M2 - 1, (-77.0, 0.0), (-70.0, -5.0)),
        _still("point", M2, M3 - 1, (68.8, 2.6), (90.0, 2.6)),
        _still("idle", M3, 1029, (150.4, -3.6), (145.4, -4.0)),
        _move("walk", 1030, 1066, (150.4, -3.6), (145.4, -4.0)),
        _still("cheer", 1067, END, (145.4, -4.0), (143.0, -12.0)),
    ])

    def road(dx, dy):
        return [_still("tug", M2, 540, (_road_x(M2) + dx + 0.05, dy), (100.0, dy)),
                _still("idle", 541, 609, (_road_x(M2) + dx + 0.05, dy), (100.0, dy)),
                _move("haul", 610, 699, (66.1 + dx, dy), (71.5 + dx, dy), ease=(0.1, 0.2)),
                _still("cheer", 700, M3 - 1, (71.5 + dx, dy), (71.5 + dx, -9.0))]

    def ramp(kind, dx, dy):
        x0, x1 = _ramp_sled_x(728) + dx, _ramp_sled_x(850) + dx
        return [_still("idle", M3, 727, (x0, 5.0 + dy), (x0 + 9, 5.0 + dy), z_of_xy=_ramp_z),
                _move(kind, 728, 850, (x0, 5.0 + dy), (x1, 5.0 + dy), z_of_xy=_ramp_z, ease=(0.08, 0.08)),
                _still("cheer", 851, END, (x1, 5.0 + dy), (x1, -5.0), z_of_xy=_ramp_z)]

    w1_x = -68.45
    animate_sequence(w1, [
        _still("idle", 0, 85, (-7.0, -3.5), front),
        _move("walk", 86, 112, (-4.4, -3.4), (-1.05, -3.5)),
        _still("cheer", 113, M1 - 1, (-1.05, -3.5), front),
        _still("smash", M1, 290, (w1_x, 0.45), (-80.0, 0.45), beats=beats),
        _still("cheer", 291, M2 - 1, (w1_x, 0.45), (w1_x, -9.0)),
        *road(2.05, -0.42),
        *ramp("haul", 2.05, -0.42),
    ])
    animate_sequence(w2, [
        _still("idle", 0, 85, (7.0, -3.5), front),
        _move("walk", 86, 112, (4.4, -3.4), (1.3, -3.5)),
        _still("cheer", 113, M1 - 1, (1.3, -3.5), front),
        _still("present", M1, 269, (-70.9, 0.2), (-69.0, -3.0), hand="L"),
        _still("surprise", 270, 299, (-70.9, 0.2), (-69.0, -3.0)),
        _still("cheer", 300, M2 - 1, (-70.9, 0.2), (-70.0, -9.0)),
        *road(2.85, 0.42),
        *ramp("haul", 2.85, 0.42),
    ])
    animate_sequence(w3, [
        _still("idle", 0, 85, (8.0, -2.6), front),
        _move("walk", 86, 112, (5.4, -2.3), (2.0, -2.2)),
        _still("cheer", 113, M1 - 1, (2.0, -2.2), front),
        _still("idle", M1, M2 - 1, (-77.5, 2.5), (-70.0, -5.0)),
        _still("brace", M2, 540, (_road_x(M2) + PUSHER_DX, 0.0), (100.0, 0.0)),
        _still("idle", 541, 609, (_road_x(M2) + PUSHER_DX, 0.0), (100.0, 0.0)),
        _move("shove", 610, 699, (66.1 + PUSHER_DX, 0.0), (71.5 + PUSHER_DX, 0.0), ease=(0.1, 0.2)),
        _still("cheer", 700, M3 - 1, (71.5 + PUSHER_DX, 0.0), (70.2, -9.0)),
        *ramp("shove", PUSHER_DX, 0.0),
    ])
    for cid, start, stop, f0 in (("x1", (136.6, -3.7), (141.0, -3.7), 1030), ("x2", (137.4, -4.9), (142.05, -4.9), 1026),
                                 ("x3", (149.6, -3.3), (144.3, -3.8), 1026)):
        animate_sequence(cast[cid], [
            _still("idle", 0, f0 - 1, start, (stop[0], start[1])),
            _move("walk", f0, 1064, start, stop),
            _still("cheer", 1065, END, stop, (143.0, -12.0)),
        ])


def build_world(project_dir: Path, story) -> dict:
    toon.setup(bpy.context.scene)
    ep.build_sand_ground("SAND", center=(40.0, 20.0), size=(340.0, 170.0))

    # ---------- dataran: piramida jadi
    ep.build_stepped_pyramid("PYR_GIZA", (0.0, 14.0), base=16.0, layers=9, layer_h=0.98)
    ep.build_stepped_pyramid("PYR_BG1", (-21.0, 36.0), base=12.0, layers=7, layer_h=0.9)
    ep.build_stepped_pyramid("PYR_BG2", (22.0, 46.0), base=10.0, layers=6, layer_h=0.9)
    hook_blk = ep.spawn_stone_block("HOOK_UFOBLK", (1.0, 0.8, 0.65), (-0.95, -3.0, 0.0), rot_z_deg=8)
    for i, (x, y, r) in enumerate(((-4.6, -0.4, 12), (4.2, -0.6, 31), (4.9, -2.2, -8))):
        ep.spawn_stone_block(f"HOOK_BLK{i}", (1.1, 0.8, 0.65), (x, y, 0.0), rot_z_deg=r)

    # ---------- tambang: dinding batu + rongga
    for row in range(4):
        for col in range(14):
            x = QX - 7.0 + col * 1.5 + (0.45 if row % 2 else 0.0)
            if x > TX - 3.4:
                continue
            ep.spawn_stone_block(f"WALL_{row}_{col}", (1.46, 1.2, 0.76), (x, 1.75 + row * 0.12, row * 0.77))

    # ---------- jalur
    ep.build_wet_strip("WET", 66.95, 74.5, 0.0, 1.7, 556, 602)
    road_root, _ = ep.spawn_sled_with_block("SLED_A", (_road_x(M2), 0.0, 0.0))
    _ropes("ROPE_A", road_root)
    for f in list(range(M2, M3, 3)) + [M3]:
        _key(road_root, f, location=(_road_x(f), 0.0, 0.0))
    for i, x in enumerate((63.0, 66.5, 71.0, 74.5, 77.5)):
        ep.spawn_stone_block(f"ROAD_BLK{i}", (1.0, 0.8, 0.6), (x, 4.2 + (i % 2) * 0.8, 0.0), rot_z_deg=17 * i)
    ep.build_stepped_pyramid("PYR_ROAD", (80.0, 24.0), base=12.0, layers=6, layer_h=0.9)

    # ---------- tanjakan + piramida yang disusun
    layers = ep.build_stepped_pyramid("PYR_BUILD", PYR, base=12.0, layers=8, layer_h=0.8)
    land = (905, 935, 962, 986, 1008)
    for obj, fr in zip(layers[3:], land):
        fx.drop_bounce(obj, fr, height=5.0, fall=14, squash=0.16)
    ep.build_ramp("RAMP", (RAMP_X0, 5.0), (RAMP_X1, 5.0), 2.6, RAMP_H)
    ramp_root, _ = ep.spawn_sled_with_block("SLED_B", (_ramp_sled_x(M3), 5.0, _ramp_z(_ramp_sled_x(M3))))
    slope = math.atan(RAMP_H / (RAMP_X1 - RAMP_X0))
    _ropes("ROPE_B", ramp_root, slope)
    for f in list(range(M3, 850, 4)) + [850, 880]:
        x = _ramp_sled_x(f)
        _key(ramp_root, f, location=(x, 5.0, _ramp_z(x) + 0.02), rotation_euler=(0.0, -slope, 0.0))
    for i, (x, y, r) in enumerate(((127.5, 3.0, 25), (128.4, 6.8, -15))):
        ep.spawn_stone_block(f"RAMP_BLK{i}", (1.1, 0.8, 0.65), (x, y, 0.0), rot_z_deg=r)
    cap = ep.spawn_capstone("CAPSTONE", (PYR[0], PYR[1], 6.4), size=1.7)

    # ---------- pemeran
    cast = build_cast(project_dir)
    _animate_cast(cast)
    for cid, rig in cast.items():
        tc.set_face(rig, FACES[cid])

    # ---------- palu, pahat, balok yang dipahat (posisi mengikuti tangan pekerja di saat pukulan)
    ph, d = fx.hand_points(cast["w1"], STRIKES[0], "R")
    n = (d + Vector((0.0, 0.0, 0.35))).normalized()
    head = ph + n * 0.42
    blk_h = max(0.45, min(0.95, head.z - 0.085 - 0.28))
    bx, by = head.x - 0.38, 0.42
    block = ep.spawn_stone_block("CUT_BLOCK", (1.3, 1.1, blk_h), (bx, by, 0.0))
    ep._part("CUT_SLOT", "box", (bx, 1.145, blk_h / 2), (1.34, 0.03, blk_h + 0.04), ep._solid("MAT_Slot", "#3a2c1c", rough=1.0))
    chisel = ep.spawn_chisel("CHISEL", (head.x, head.y, blk_h), length=max(0.14, head.z - 0.085 - blk_h))
    ek._show_window(chisel, 0, 266)
    hammer = ep.spawn_hammer("HAMMER")
    fx.follow_hand(hammer, cast["w1"], M1, 290, hand="R", lean_up=0.35)

    zt, yf = blk_h + 0.012, by - 0.565
    cracks = [ep.spawn_crack("CRACK_A", [(head.x, head.y, zt), (bx + 0.12, by - 0.2, zt), (bx + 0.2, yf, zt),
                                         (bx + 0.02, yf, blk_h * 0.62)], 0.05),
              ep.spawn_crack("CRACK_B", [(bx + 0.02, yf, blk_h * 0.62), (bx + 0.16, yf, blk_h * 0.3),
                                         (bx - 0.05, yf, 0.02)], 0.05),
              ep.spawn_crack("CRACK_C", [(head.x, head.y, zt), (bx - 0.05, by + 0.05, zt), (bx - 0.45, by - 0.1, zt),
                                         (bx - 0.63, yf, zt)], 0.05)]
    for segs, f_on in zip(cracks, (STRIKES[0], STRIKES[1], STRIKES[1])):
        for o in segs:
            toon.noline(o)
            ek._show_window(o, f_on, 267)
    # balok copot: meloncat maju lalu gepeng
    base_loc = block.location.copy()
    for f, dy, dz, sz in ((264, 0.0, 0.0, 1.0), (268, -0.18, 0.16, 1.04), (273, -0.55, 0.34, 1.02), (279, -0.95, 0.0, 1.0),
                          (282, -0.95, -blk_h * 0.11, 0.78), (286, -0.95, 0.1, 1.08), (291, -0.95, 0.0, 1.0)):
        block.location = (base_loc.x, base_loc.y + dy, base_loc.z + dz)
        block.keyframe_insert(data_path="location", frame=f)
        block.scale = (1.0 + (1.0 - sz) * 0.5, 1.0 + (1.0 - sz) * 0.5, sz)
        block.keyframe_insert(data_path="scale", frame=f)

    # ---------- timbangan: balok kiri, dua mobil kanan
    scale = ep.BalanceScale("SCALE", center=(TX, 0.3, 0.0))
    tilt = [(150, 0.0), (330, 0.0), (340, 0.24), (346, 0.19), (352, 0.22), (356, 0.22), (364, 0.08), (370, 0.11),
            (374, 0.11), (382, -0.05), (388, 0.025), (394, 0.0), (440, 0.0)]
    for f in list(range(150, 442, 2)):
        scale.set_tilt(_lerp_keys(tilt, f), f)
    pl0 = scale.pan_top(0.0, 0)
    fx.arc_move(block, (base_loc.x, base_loc.y - 0.95, base_loc.z), (pl0[0], pl0[1], pl0[2] + blk_h / 2), 304, 336, lift=2.4)
    for f in range(338, 442, 2):
        p = scale.pan_top(_lerp_keys(tilt, f), 0)
        _key(block, f, location=(p[0], p[1], p[2] + blk_h / 2))
    cars = [ep.spawn_car("CAR_A", color_hex="#e8453c", length=1.5), ep.spawn_car("CAR_B", color_hex="#2f8fe8", length=1.4)]
    for car, f_land, lift in zip(cars, (356, 374), (0.0, 0.74)):
        for o in car.children_recursive:
            ek._show_window(o, f_land - 12, None)
        for f in range(f_land - 12, 442, 2):
            p = scale.pan_top(_lerp_keys(tilt, f), 1)
            u = max(0.0, min(1.0, (f - (f_land - 12)) / 12.0))
            _key(car, f, location=(p[0], p[1], p[2] + lift + 3.2 * (1.0 - u * u)))

    # ---------- jalur: gundukan pasir kering, kendi air
    mound = toon.add_dune("MOUND", (_road_x(M2) + 1.15, 0.0, 0.0), 1.35, 0.34, "#c89a55", depth=1.5)
    for f, k in ((M2, 0.05), (440, 0.25), (475, 0.8), (510, 1.0), (545, 1.0), (568, 0.02)):
        _key(mound, f, location=(_road_x(f) + 1.15, 0.0, 0.0), scale=(k, max(0.3, k), k))
    ek._show_window(mound, M2, 570)
    jar = ep.spawn_jar("JAR")
    fx.follow_hand(jar, cast["guide"], 520, 606, hand="R", upright=True, offset=(0.02, 0.2, 0.02))
    for f, a in ((520, 0.0), (548, 0.0), (557, 1.95), (598, 1.95), (606, 0.3)):
        _key(jar, f, rotation_euler=(0.0, a, 0.0))

    def jar_mouth(f):
        bpy.context.scene.frame_set(f)
        return jar.location + Vector((0.40, 0.0, -0.10))

    fx.stream("WATER", jar_mouth, (68.0, -0.45, 0.05), 556, 598, per_frame=2)
    bpy.context.scene.frame_set(0)
    # garis kecepatan di belakang kereta yang meluncur
    white = ep._solid("MAT_Speed", "#ffffff", emit=2.4)
    for i, (dx, y, z, ln) in enumerate(((-2.35, -0.35, 1.25, 1.1), (-2.7, 0.2, 0.85, 1.5), (-2.3, -0.5, 0.45, 0.9),
                                         (-3.1, 0.4, 1.55, 0.8))):
        line = ep._part(f"SPEED_{i}", "box", (dx, y, z), (ln, 0.035, 0.035), white, parent=road_root)
        ek._show_window(line, 628 + i * 3, 686)
        for f in range(628 + i * 3, 686, 4):
            _key(line, f, scale=(1.0 if (f // 4 + i) % 2 else 0.45, 1.0, 1.0))

    # ---------- panah tanjakan
    chev = ep.spawn_chevrons("CHEV", (133.2, 3.62, _ramp_z(133.2) - 0.42), (137.8, 3.62, _ramp_z(137.8) - 0.42),
                             count=5, size=0.6)
    for i, o in enumerate(chev):
        ek._show_window(o, 736 + i * 7, 868)
        for j, f in enumerate(range(736 + i * 7, 868, 7)):
            _key(o, f, scale=(1.25, 1.0, 1.25) if j % 5 == 0 else (1.0, 1.0, 1.0))

    # ---------- puncak emas jatuh
    fx.drop_bounce(cap, 1042, height=6.0, fall=20, squash=0.2)

    # ---------- UFO
    ufo, beam = ep.spawn_ufo("UFO", (-3.4, -3.0, 6.9), radius=1.15)
    for f, p in ((0, (-3.3, -3.0, 6.9)), (26, (-0.6, -3.0, 4.9)), (34, (-0.95, -3.0, 4.6)), (62, (-0.95, -3.0, 4.6)),
                 (66, (-0.7, -3.0, 4.7)), (70, (-1.2, -3.0, 4.6)), (74, (-0.75, -3.0, 4.65)), (80, (-0.95, -3.0, 4.6)),
                 (92, (-1.4, -3.0, 4.4)), (108, (9.0, 2.0, 12.0)), (1095, (156.0, 4.0, 9.5)), (1120, (145.8, -0.5, 6.1)),
                 (1140, (145.6, -0.5, 6.35)), (1160, (145.8, -0.5, 6.15)), (1178, (145.6, -0.5, 6.3)), (1198, (158.0, 4.0, 10.0))):
        _key(ufo, f, location=p)
    for f, a in ((0, -0.35), (30, 0.0), (64, 0.25), (68, -0.25), (72, 0.18), (78, 0.0), (96, 0.4), (1120, 0.0),
                 (1140, 0.14), (1160, -0.14), (1178, 0.0)):
        _key(ufo, f, rotation_euler=(0.0, a, 0.0))
    ek._show_window(beam, 34, 66)
    for o in [*ufo.children_recursive]:
        if o is not beam:
            ek._show_window(o, 0, 112)
            o.hide_render = False; o.keyframe_insert(data_path="hide_render", frame=1096)
    # balok terangkat sinar lalu jatuh
    z0 = hook_blk.location.z
    for f, z, r in ((36, 0.0, 0.0), (58, 1.55, 0.5), (64, 1.6, 0.55), (74, 0.0, 0.0), (77, 0.14, 0.0), (80, 0.0, 0.0)):
        _key(hook_blk, f, location=(-0.95, -3.0, z0 + z), rotation_euler=(r * 0.5, r, math.radians(8)))

    # ---------- kamera
    cam, tgt = create_narrative_camera(location=(0.0, -15.5, 4.6), target=(0.0, 0.0, 4.0), lens_mm=26.0)
    ek.crisp_camera(cam)
    keyframe_leg_beat(cam, tgt, 0, 96, 115, (0.0, -10.4, 3.3), (0.0, -9.2, 2.85), (0.0, -11.3, 3.25),
                      (0.0, -2.0, 2.7), (0.0, -2.8, 1.7), (0.0, -2.8, 0.45), lens_start=26, lens_end=26)
    _key(cam, 123, location=(0.0, -11.3, 3.25))   # tahan agar rombongan terlihat, baru mendongak ke celah zoom
    _key(tgt, 123, location=(0.0, -2.8, 0.45))

    cx = bx + 0.62
    quarry = ((cx, -5.4, 2.15), (cx, 0.3, 1.15))
    add_zoom_through_link(cam, tgt, L1[0], L1[1], (0.0, -11.3, 3.25), (0.1, -1.0, 4.4), quarry[0], quarry[1],
                          lens_start=26, lens_peak=62, lens_end=26, emerge_ratio=0.85)
    weigh = ((TX, -9.5, 2.9), (TX, 0.3, 1.9))
    keyframe_leg_beat(cam, tgt, L1[1], 204, 292, quarry[0], (cx, -5.0, 2.0), (cx - 0.15, -5.0, 2.05),
                      quarry[1], (cx - 0.1, 0.3, 1.1), lens_start=26, lens_end=26)
    keyframe_leg_beat(cam, tgt, 292, 338, L2[0], (cx - 0.15, -5.0, 2.05), weigh[0], (TX, -9.2, 2.85),
                      (cx - 0.1, 0.3, 1.1), weigh[1], lens_start=26, lens_end=26)

    # motion blur hanya saat whip pan (teks tetap tajam saat layar berguncang)
    scene_r = bpy.context.scene.render
    for f, v in ((0, 0.0), (L2[0] - 1, 0.0), (L2[0], 0.5), (L2[1], 0.5), (L2[1] + 1, 0.0)):
        scene_r.motion_blur_shutter = v
        scene_r.keyframe_insert(data_path="motion_blur_shutter", frame=f)

    def road_cam(f):
        x = _road_x(f)
        return (x + 0.95, -7.4, 2.7), (x + 0.95, 0.0, 1.05)

    p_road, l_road = road_cam(L2[1])
    add_whip_pan_link(cam, tgt, L2[0], L2[1], (TX, -9.2, 2.85), weigh[1], p_road, l_road,
                      swing_direction=1, lens_from=26, lens_to=26)
    for f in list(range(L2[1] + 8, L3[0], 8)) + [L3[0]]:
        p, l = road_cam(f)
        _key(cam, f, location=p)
        _key(tgt, f, location=l)

    def ramp_cam(f):
        x = _ramp_sled_x(f)
        z = _ramp_z(x)
        return (x + 0.9, -2.9, z + 2.6), (x + 0.9, 5.0, z + 0.55)

    ra, rl = ramp_cam(L3[1])
    p_end, l_end = road_cam(L3[0])
    add_sky_morph_link(cam, tgt, L3[0], L3[1], p_end, l_end, ra, rl)
    for f in list(range(L3[1] + 8, 850, 8)) + [850]:
        p, l = ramp_cam(f)
        _key(cam, f, location=p)
        _key(tgt, f, location=l)
    pa, la = ramp_cam(850)
    build_a = ((141.2, -10.6, 6.2), (142.6, 6.0, 2.9))
    build_b = ((144.0, -11.2, 5.4), (143.0, 6.0, 3.9))
    keyframe_leg_beat(cam, tgt, 850, 900, 1030, pa, build_a[0], build_b[0], la, build_a[1], build_b[1],
                      lens_start=26, lens_end=26)
    final = ((143.1, -11.4, 2.7), (143.2, 3.0, 2.0))
    keyframe_leg_beat(cam, tgt, 1030, 1095, END, build_b[0], final[0], (143.1, -11.9, 2.75),
                      build_b[1], final[1], (143.2, 3.0, 2.0), lens_start=26, lens_end=26)

    # ---------- benturan: debu, percikan, guncangan
    for i, f in enumerate(STRIKES):
        tip = (head.x, head.y - 0.1, head.z - 0.04)
        fx.burst(f"SPARK{i}", tip, f, "spark", count=16, life=12, seed=i + 1)
        fx.burst(f"CHIP{i}", tip, f, "chips", count=9, life=18, seed=i + 11)
        fx.shake(cam, f, amp=0.012 + 0.004 * i)
    fx.burst("DUK_DUST", (bx, by - 0.95, 0.12), 280, "dust", count=26, life=24, scale=1.3, seed=21)
    fx.shake(cam, 280, amp=0.024, dur=10)
    for i, f in enumerate((356, 374)):
        p = scale.pan_top(0.15 - 0.1 * i, 1)
        fx.burst(f"CARDUST{i}", (p[0], p[1] - 0.4, p[2] + 0.1), f, "dust", count=14, life=18, seed=30 + i)
        fx.shake(cam, f, amp=0.016)
    fx.burst("UFODUST", (-0.95, -3.3, 0.1), 74, "dust", count=18, life=20, seed=5)
    fx.shake(cam, 62, amp=0.02, dur=10)
    for i, f in enumerate(land):
        s = 12.0 - 1.5 * (3 + i)
        for k, x in enumerate((PYR[0] - s / 2, PYR[0], PYR[0] + s / 2)):
            fx.burst(f"LAYER{i}_{k}", (x, PYR[1] - s / 2 - 0.1, 0.8 * (3 + i) + 0.1), f, "dust", count=9, life=20,
                     scale=1.9, seed=40 + i * 3 + k)
        fx.shake(cam, f, amp=0.015)
    top = (PYR[0], PYR[1] - 0.9, 6.9)
    fx.burst("CAP_SPARK", top, 1042, "spark", count=34, life=26, scale=2.6, seed=7)
    fx.shake(cam, 1042, amp=0.028, dur=12)
    for i, (x, f) in enumerate(((140.8, 1046), (145.6, 1050), (143.2, 1056), (141.8, 1092), (144.8, 1140))):
        fx.burst(f"CONF{i}", (x, -3.6, 2.2), f, "confetti", count=44, life=70, scale=1.1, seed=60 + i)

    # ---------- bahasa gambar di layar (tanpa suara pun terbaca)
    fx.icon_world(cam, "cross", (-0.95, -4.4, 3.95), 62, 93, size=0.9, name="X_ufo")
    fx.icon_hud(cam, "check", 110, L1[0] + 2, ny=0.76, size=0.24, name="OK_human")

    fx.progress_bar(cam, ["hammer", "drop", "ramp", "pyramid"],
                    [(168, M2, 0), (M2, M3, 1), (M3, 868, 2), (868, 1046, 3), (1046, END + 1, 4)])

    fx.icon_hud(cam, "cross", 468, 532, ny=0.70, size=0.27, name="X_dry")
    fx.gauge(cam, "TENAGA", 1.0, "#e8392f", 448, 540, ny=0.07)
    for i, (dx, y, z) in enumerate(((2.35, -0.42, 2.25), (3.15, 0.42, 2.3), (-1.15, -0.1, 2.3))):
        fx.icon_world(cam, "drop", (66.15 + dx, y - 0.1, z - 0.2), 452 + i * 9, 540, size=0.42, name=f"SWEAT{i}", bob=0.16)
    fx.icon_hud(cam, "drop", 546, 600, ny=0.70, size=0.25, name="I_water")
    fx.icon_hud(cam, "check", 640, 696, ny=0.70, size=0.27, name="OK_wet")
    fx.gauge(cam, "TENAGA", 0.45, "#22b455", 620, 700, ny=0.07)

    ek.spawn_counter_hud(cam, ["TAHUN 1", "TAHUN 5", "TAHUN 10", "TAHUN 15", "± 20 TAHUN"], 900, 1036, ny=0.105,
                         wfrac=0.56, name="HUD_year")
    fx.icon_hud(cam, "check", 1092, 1118, ny=0.73, size=0.26, name="OK_done")
    fx.icon_world(cam, "star", (143.9, -1.2, 6.5), 1124, 1178, size=1.3, name="UFO_wow", bob=0.18)

    # ---------- langit, hiasan, bayangan, gaya kartun
    build_decor()
    for i, (x, y, z, k) in enumerate(((-13.0, 70.0, 24.0, 2.6), (12.0, 80.0, 32.0, 3.0), (-84.0, 60.0, 19.0, 2.6),
                                      (-56.0, 70.0, 24.0, 2.8), (60.0, 70.0, 23.0, 2.8), (86.0, 75.0, 28.0, 3.0),
                                      (128.0, 75.0, 27.0, 3.0), (160.0, 70.0, 22.0, 2.6))):
        toon.add_cloud(f"CLOUD{i}", (x, y, z), k)
    for i, (x, y, z, k) in enumerate(((68.5, 11.0, 37.0, 2.4), (77.0, -3.0, 40.0, 1.9), (127.5, 7.0, 39.0, 2.3),
                                      (137.0, -4.0, 41.0, 2.0), (133.0, 15.0, 35.0, 1.7))):   # dilewati transisi langit
        toon.add_cloud(f"SKYCLOUD{i}", (x, y, z), k, overhead=True)
    toon.blob_shadows({cid: rig["armature"] for cid, rig in cast.items()}, "#c4a062", 0, END)
    toon.finish(bpy.context.scene, cam)
    return {"cast": cast, "camera": cam}
