"""explainer-piramida world: dataran Giza, tambang, jalur pasir, tanjakan (semua prop prosedural, figur manekin)."""
import math
from pathlib import Path
import bpy
from engine_bpy.lighting_volumetric import apply_psx_mood
from engine_bpy.onetake_cam import (create_narrative_camera, keyframe_leg_beat, add_zoom_through_link,
                                    add_whip_pan_link, add_sky_morph_link, add_impact_glitch_link)
from engine_bpy.pose_kit import animate_sequence, _ease_profile
from engine_bpy import explainer_kit as ek
from engine_bpy import explainer_props as ep
from src.cast import build_cast

L1, L2, L3, L4 = (150, 190), (380, 420), (660, 700), (885, 925)   # link: (a, b); tukar lokasi di tengah
M1, M2, M3, M4 = 170, 400, 680, 905
END = 1049

QX, RX, SX = -70.0, 70.0, 140.0     # pusat tambang, jalur, tanjakan
RAMP_X0, RAMP_X1, RAMP_H = 130.0, 139.0, 2.4
COLORS = {"guide": "guide", "w1": "worker", "w2": "worker", "w3": "worker", "boss": "overseer"}


def _key(obj, frame, **vals):
    for k, v in vals.items():
        setattr(obj, k, v)
        obj.keyframe_insert(data_path=k, frame=frame)


def _drop_in(obj, frame, rise=1.6, dur=10):
    """Lapis/balok jatuh ke tempatnya pada `frame`."""
    z = obj.location.z
    obj.hide_render = True; obj.keyframe_insert(data_path="hide_render", frame=frame - dur - 1)
    obj.hide_render = False; obj.keyframe_insert(data_path="hide_render", frame=frame - dur)
    for fr, dz in ((frame - dur, rise), (frame, 0.0)):
        obj.location.z = z + dz
        obj.keyframe_insert(data_path="location", frame=fr)


def _ramp_z(x, y=0.0):
    return max(0.0, min(RAMP_H, RAMP_H * (x - RAMP_X0) / (RAMP_X1 - RAMP_X0)))


def _road_x(f):
    return 65.0 + 5.4 * _ease_profile((f - M2) / float(M3 - M2), 0.08, 0.08)


def _ramp_sled_x(f):
    return 130.9 + 5.4 * _ease_profile((f - M3) / float(860 - M3), 0.08, 0.08)


def _ropes(prefix, root, dx_end, z_end):
    for i, y in enumerate((-0.32, 0.32)):
        r = ep.spawn_rope(f"{prefix}_{i}", (0.85, y, 0.3), (dx_end, y, z_end))
        r.parent = root


def build_world(project_dir: Path, story) -> dict:
    apply_psx_mood("desert_heat", enable_world_haze=False)
    ep.build_sand_ground("SAND", center=(35.0, 20.0), size=(330.0, 170.0))

    # ---------- dataran: piramida jadi + dua piramida latar
    ep.build_stepped_pyramid("PYR_GIZA", (0.0, 14.0), base=16.0, layers=9, layer_h=0.98)
    ep.build_stepped_pyramid("PYR_BG1", (-21.0, 36.0), base=12.0, layers=7, layer_h=0.9)
    ep.build_stepped_pyramid("PYR_BG2", (22.0, 46.0), base=10.0, layers=6, layer_h=0.9)
    for i, (x, y, r) in enumerate(((-4.6, 1.6, 12), (-5.8, 3.2, -20), (4.2, 1.9, 31), (5.0, 0.6, -8))):
        ep.spawn_stone_block(f"HOOK_BLK{i}", (1.1, 0.8, 0.65), (x, y, 0.0), rot_z_deg=r)

    # ---------- tambang: dinding batu berlapis + satu balok yang sedang dipahat
    for row in range(4):
        for col in range(9):
            if row == 3 and col in (2, 3, 6):
                continue
            x = QX - 6.0 + col * 1.5 + (0.45 if row % 2 else 0.0)
            ep.spawn_stone_block(f"WALL_{row}_{col}", (1.46, 1.2, 0.76), (x, 3.2 + (row * 0.12), row * 0.77))
    ep.spawn_stone_block("CUT_BLOCK", (1.45, 1.0, 0.82), (QX, 0.35, 0.0), rot_z_deg=4)
    for i, (dx, y, r) in enumerate(((-3.6, 1.4, 18), (3.3, 1.6, -26), (3.9, 0.2, 10))):
        ep.spawn_stone_block(f"Q_LOOSE{i}", (1.1, 0.8, 0.6), (QX + dx, y, 0.0), rot_z_deg=r)

    # ---------- jalur: kereta luncur di pasir basah
    ep.build_wet_strip("WET", 63.0, 77.0, 0.0, 1.5, M2, M2 + 210)
    road_root, _ = ep.spawn_sled_with_block("SLED_A", (_road_x(M2), 0.0, 0.0))
    _ropes("ROPE_A", road_root, 1.95, 1.28)
    for f in list(range(M2, M3, 6)) + [M3]:
        _key(road_root, f, location=(_road_x(f), 0.0, 0.0))
    for i, x in enumerate((64.0, 67.5, 71.0, 74.5, 77.5)):
        ep.spawn_stone_block(f"ROAD_BLK{i}", (1.0, 0.8, 0.6), (x, 4.0 + (i % 2) * 0.8, 0.0), rot_z_deg=17 * i)
    ep.build_stepped_pyramid("PYR_ROAD", (80.0, 22.0), base=12.0, layers=6, layer_h=0.9)

    # ---------- tanjakan + piramida setengah jadi
    layers = ep.build_stepped_pyramid("PYR_BUILD", (143.0, 8.0), base=12.0, layers=6, layer_h=0.8)
    for obj, fr in zip(layers[3:], (805, 835, 865)):
        _drop_in(obj, fr)
    ep.build_ramp("RAMP", (RAMP_X0, 5.0), (RAMP_X1, 5.0), 2.6, RAMP_H)
    ramp_root, _ = ep.spawn_sled_with_block("SLED_B", (_ramp_sled_x(M3), 5.0, _ramp_z(_ramp_sled_x(M3))))
    _ropes("ROPE_B", ramp_root, 1.95, 1.55)
    slope = math.atan(RAMP_H / (RAMP_X1 - RAMP_X0))
    for f in list(range(M3, 860, 6)) + [860, M4]:
        x = _ramp_sled_x(f)
        _key(ramp_root, f, location=(x, 5.0, _ramp_z(x) + 0.02), rotation_euler=(0.0, -slope, 0.0))
    for i, (x, y, r) in enumerate(((127.5, 3.0, 25), (128.4, 6.8, -15), (133.0, 2.2, 40), (137.5, 1.4, -30))):
        ep.spawn_stone_block(f"RAMP_BLK{i}", (1.1, 0.8, 0.65), (x, y, 0.0), rot_z_deg=r)

    # ---------- pemeran: manekin satu warna per peran
    cast = build_cast(project_dir)
    for cid, rig in cast.items():
        ek.recon_mannequin(rig, COLORS[cid])
    ease = (0.08, 0.08)

    def still(kind, f0, f1, at, face, **kw):
        return dict(kind=kind, f0=f0, f1=f1, at_xy=at, face_xy=face, **kw)

    def move(kind, f0, f1, a, b, **kw):
        kw.setdefault("ease", ease)
        return dict(kind=kind, f0=f0, f1=f1, start_xy=a, end_xy=b, **kw)

    cam_s1 = (0.0, -12.0)
    animate_sequence(cast["guide"], [
        still("wave",    0,  59,  (0.0, -1.3), cam_s1),
        still("present", 60, M1 - 1, (0.0, -1.3), cam_s1),
        still("present", M1, M2 - 1, (QX + 1.55, -1.0), (QX, -9.0), hand="R"),
        still("present", M2, M3 - 1, (73.4, 1.5), (70.0, -9.0), hand="L"),
        still("present", M3, M4 - 1, (135.6, 0.4), (134.0, -12.0), hand="L"),
        still("point",   M4, 974,  (0.0, -1.3), (1.0, 14.0)),
        still("shrug",   975, END, (0.0, -1.3), cam_s1),
    ])

    def road_team(dx, dy):
        return move("pull", M2, M3 - 1, (_road_x(M2) + dx, dy), (_road_x(M3) + dx, dy))

    def ramp_team(kind, dx, dy, z_fn=_ramp_z):
        x0, x1 = _ramp_sled_x(M3) + dx, _ramp_sled_x(860) + dx
        return [move(kind, M3, 860, (x0, 5.0 + dy), (x1, 5.0 + dy), z_of_xy=z_fn),
                still("idle" if kind == "push" else "cheer", 861, M4 - 1, (x1, 5.0 + dy), (x1, -5.0), z_of_xy=z_fn)]

    animate_sequence(cast["w1"], [
        move("walk", 0, M1 - 1, (-5.2, 2.6), (-1.9, 1.2)),
        still("hit", M1, M2 - 1, (QX - 1.15, 0.2), (QX, 0.35)),
        road_team(2.05, -0.42),
        *ramp_team("pull", 2.05, -0.42),
        still("cheer", M4, END, (-2.1, -0.2), cam_s1),
    ])
    animate_sequence(cast["w2"], [
        move("walk", 0, M1 - 1, (5.4, 3.0), (2.4, 1.6)),
        still("hit", M1, M2 - 1, (QX + 0.15, -0.62), (QX, 0.35)),
        road_team(2.85, 0.42),
        *ramp_team("pull", 2.85, 0.42),
        still("cheer", M4, END, (2.0, 0.1), cam_s1),
    ])
    animate_sequence(cast["w3"], [
        move("walk", 0, M1 - 1, (-7.0, 4.5), (-2.8, 3.6)),
        move("walk", M1, M2 - 1, (QX - 3.4, 2.0), (QX + 2.8, 2.0)),
        move("push", M2, M3 - 1, (_road_x(M2) - 1.3, 0.0), (_road_x(M3) - 1.3, 0.0)),
        *ramp_team("push", -1.3, 0.0),
        still("cheer", M4, END, (-3.4, 1.6), cam_s1),
    ])
    animate_sequence(cast["boss"], [
        still("point", 0, M1 - 1, (3.0, 0.4), (0.0, 14.0)),
        still("talk",  M1, M2 - 1, (QX - 1.9, -0.75), (QX, 0.35)),
        still("point", M2, M3 - 1, (66.0, 2.3), (75.0, 0.0)),
        still("point", M3, M4 - 1, (138.2, 0.6), (143.0, 8.0)),
        still("cheer", M4, END, (3.4, 1.4), cam_s1),
    ])

    # ---------- kamera: peta -> detail, pindah lokasi lewat link sah
    cam, tgt = create_narrative_camera(location=(0.0, -19.0, 14.0), target=(0.0, 6.0, 2.6), lens_mm=26.0)
    ek.crisp_camera(cam)
    hook_start = ((0.0, -19.0, 14.0), (0.0, 6.0, 2.6))
    marker_pos = (1.35, -1.0, 1.75)
    pre_zoom = ((0.7, -10.0, 4.0), (0.3, 1.0, 1.9))
    keyframe_leg_beat(cam, tgt, 0, 90, L1[0], hook_start[0], pre_zoom[0], (0.75, -9.6, 3.85),
                      hook_start[1], pre_zoom[1], lens_start=26, lens_end=26)

    quarry = ((QX - 0.2, -7.2, 3.3), (QX, 0.3, 0.85))
    add_zoom_through_link(cam, tgt, L1[0], L1[1], (0.75, -9.6, 3.85), marker_pos, quarry[0], quarry[1],
                          lens_start=26, lens_peak=70, lens_end=26, emerge_ratio=0.8)
    keyframe_leg_beat(cam, tgt, L1[1], 290, L2[0], quarry[0], (QX + 0.9, -6.2, 2.4), (QX + 1.0, -6.0, 2.35),
                      quarry[1], (QX, 0.3, 0.9), lens_start=26, lens_end=26)

    def road_cam(f):
        x = _road_x(f)
        return (x + 0.4, -9.2, 3.6), (x + 1.0, 0.0, 0.85)

    p_road, l_road = road_cam(L2[1])
    add_whip_pan_link(cam, tgt, L2[0], L2[1], (QX + 1.0, -6.0, 2.35), (QX, 0.3, 0.9), p_road, l_road,
                      swing_direction=1, lens_from=26, lens_to=26)
    for f in list(range(L2[1] + 10, L3[0], 10)) + [L3[0]]:
        p, l = road_cam(f)
        _key(cam, f, location=p)
        _key(tgt, f, location=l)

    ramp_a = ((133.4, -8.6, 5.4), (135.4, 4.6, 1.7))
    p_end, l_end = road_cam(L3[0])
    add_sky_morph_link(cam, tgt, L3[0], L3[1], p_end, l_end, ramp_a[0], ramp_a[1])
    keyframe_leg_beat(cam, tgt, L3[1], 750, 782, ramp_a[0], (134.4, -8.4, 5.2), (134.6, -8.4, 5.2),
                      ramp_a[1], (136.2, 4.8, 1.9), lens_start=26, lens_end=26)
    keyframe_leg_beat(cam, tgt, 782, 850, L4[0], (134.6, -8.4, 5.2), (137.0, -13.0, 8.4), (137.4, -13.2, 8.5),
                      (136.2, 4.8, 1.9), (141.2, 6.0, 2.4), lens_start=26, lens_end=26)

    final = ((-1.2, -11.5, 5.2), (0.0, 4.0, 2.4))
    add_impact_glitch_link(cam, tgt, L4[0], L4[1], (137.4, -13.2, 8.5), (141.2, 6.0, 2.4), final[0], final[1],
                           trigger_style="impact_flash")
    keyframe_leg_beat(cam, tgt, L4[1], 975, END, final[0], (-0.4, -13.5, 7.4), hook_start[0],
                      final[1], (0.0, 4.6, 2.6), hook_start[1], lens_start=26, lens_end=26)

    # ---------- overlay penjelasan
    ek.spawn_step_title(cam, "Piramida dibuat tanpa mesin?", 0, 94, name="T_hook")
    ek.spawn_label("LB_giza", "Piramida Agung ±2560 SM", (0.0, 14.0, 9.4), cam, 96, M1, px_m=0.075)
    ek.spawn_marker("MK1", (marker_pos[0], marker_pos[1], 0.0), 1, cam, 105, M1, height=marker_pos[2], size=0.7)
    ek.spawn_highlight_ring("RING_guide", (0.0, -1.3, 0.0), 0.75, 0, M1)

    ek.spawn_step_title(cam, "Potong batu di tambang", M1 + 12, L2[0] + 8, index=1, name="T1")
    ek.spawn_highlight_ring("RING_cut", (QX, 0.35, 0.0), 1.25, 215, M2)
    ek.spawn_label("LB_blk", "Rata-rata ±2,5 ton", (QX, 0.35, 1.75), cam, 265, M2, px_m=0.021)
    ek.spawn_marker("MK2", (QX - 3.6, 1.4, 0.0), 1, cam, 225, M2, height=1.7, size=0.55)

    ek.spawn_step_title(cam, "Tarik di pasir basah", M2 + 12, L3[0] + 8, index=2, name="T2")
    ek.spawn_path_trail([(63.0, -1.25), (77.0, -1.25)], M2 + 20, M2 + 150, width=0.2, f_hide=M3, name="TRAIL_road")
    ek.spawn_label("LB_wet", "Pasir basah (diduga)", (73.4, -0.6, 0.35), cam, 470, M3, px_m=0.022)
    ek.spawn_counter_hud(cam, ["TARIKAN 100%", "TARIKAN 80%", "TARIKAN 65%", "TARIKAN 50%"], 500, L3[0],
                         ny=0.17, name="HUD_pull")

    ek.spawn_step_title(cam, "Naik lewat tanjakan", M3 + 12, 790, index=3, name="T3")
    ek.spawn_label("LB_ramp", "Bentuk tanjakan masih teori", (133.0, 3.7, 3.4), cam, 715, 800, px_m=0.032)
    ek.spawn_step_title(cam, "Susun lapis demi lapis", 790, L4[0] + 8, index=4, name="T4")
    ek.spawn_counter_hud(cam, ["LAPIS 3", "LAPIS 4", "LAPIS 5", "LAPIS 6"], 776, L4[0], ny=0.17, wfrac=0.46,
                         name="HUD_layer")

    ek.spawn_counter_hud(cam, ["0 BALOK", "600 RIBU", "1,4 JUTA", "±2,3 JUTA BALOK"], M4 + 8, END + 1,
                         ny=0.17, name="HUD_blocks")
    ek.spawn_label("LB_years", "±20 tahun", (0.0, 14.0, 9.4), cam, 945, None, px_m=0.075)
    ek.spawn_step_title(cam, "Dibangun manusia, bukan alien", 972, END + 1, name="T_end")
    return {"cast": cast, "camera": cam}
