"""demo35 world: kantor -> jalan kejar-kejaran -> ujung jalan -> kantor. Semua gerak lewat pose_kit (aman untuk Rocketbox)."""
from pathlib import Path
import bpy
from engine_bpy.lighting_volumetric import apply_psx_mood
from engine_bpy.psx_library import load_dna, build_room_shell
from engine_bpy.onetake_cam import (create_narrative_camera, keyframe_leg_beat, add_zoom_through_link,
                                    add_whip_pan_link, add_impact_glitch_link)
from engine_bpy.psx_props import spawn_led_billboard, spawn_pixel_sign, spawn_phone_screen
from engine_bpy.psx_overlays import spawn_thermal_viewfinder, spawn_target_lock_bracket
from engine_bpy.visual_modes import apply_mode_highlight
from engine_bpy.complex_props import spawn_police_car, spawn_money_mound, spawn_helicopter
from engine_bpy.pose_kit import animate_sequence, prop_bounds, chair_seat_z, _ease_profile
from engine_bpy.world_realism import build_street_ground
from engine_bpy.materials_hybrid import hybridize_hf_prop
from src.cast import build_cast

# --- peta frame (lihat src/story.py)
Z_A, Z_B = 262, 304          # zoom_through layar HP: kantor -> jalan   (tengah 283)
W_A, W_B = 470, 510          # whip pan: jalan -> ujung jalan           (tengah 490)
I_A, I_B = 800, 840          # impact_glitch (rewind): ujung jalan -> kantor (tengah 820)
SWAP_ZOOM, SWAP_WHIP, SWAP_GLITCH = 283, 490, 820
TOTAL_F = 1050

# --- jalan: x 15..125 (jauh dari kantor di x -3.5..3.5)
HERO_X0, HERO_X1 = 21.0, 50.0           # lari hero di jalan pertama
HERO_RUN = (SWAP_ZOOM + 1, W_A)         # 284..470


def _hero_x(f: int) -> float:
    u = (f - HERO_RUN[0]) / float(HERO_RUN[1] - HERO_RUN[0])
    return HERO_X0 + (HERO_X1 - HERO_X0) * _ease_profile(u, 0.08, 0.08)


def _prop(project_dir, name, **kw):
    try:
        return hybridize_hf_prop(project_dir, name, **kw)
    except FileNotFoundError as exc:
        print("[WARN] prop missing:", exc)
        return None


def build_world(project_dir: Path, story) -> dict:
    dna = load_dna(project_dir)
    apply_psx_mood("suburb_noon", enable_world_haze=False)
    cast = build_cast(project_dir)
    hero, cop = cast["hero"], cast["cop"]

    # ================= KANTOR (x -3.5..3.5)
    build_room_shell("Office", size_xyz=(7.0, 6.0, 3.2), location=(0, 0, 0))
    led_a = spawn_led_billboard(name="LED_Days", text="7 DAYS", location=(0.0, 2.8, 2.2), size_wh=(2.6, 0.9))
    led_b = spawn_led_billboard(name="LED_Done", text="DONE", location=(0.0, 2.8, 2.2), size_wh=(2.6, 0.9))
    spawn_pixel_sign("Sign", "EXIT", "lantai 2", location=(-2.9, 2.7, 1.8))
    chair = _prop(project_dir, "kursi_kantor", location=(-0.5, 0.25, 0.0), rotation_z_deg=0)
    crate = _prop(project_dir, "peti_putih", location=(0.55, -0.15, 0.0), rotation_z_deg=0)
    crate_top = prop_bounds(crate)[1].z if crate is not None else 0.8
    phone = spawn_phone_screen(label="DAY FIVE", location=(0.55, -0.15, crate_top + 0.16), rotation_deg=(80.0, 0.0, 0.0), scale=1.0)
    # LED kedua (DONE) hanya muncul di kantor akhir; LED pertama hilang pada saat yang sama (tersembunyi oleh glitch).
    # hide_render pada empty induk tidak menyembunyikan anak, jadi semua anak ikut di-keyframe.
    for led, show_a in ((led_a, True), (led_b, False)):
        for o in [led, *led.children_recursive]:
            for fr, hide in ((0, not show_a), (SWAP_GLITCH - 1, not show_a), (SWAP_GLITCH, show_a)):
                o.hide_render = hide
                o.keyframe_insert(data_path="hide_render", frame=fr)

    # ================= JALAN (x 15..125)
    build_street_ground("STREET", center=(70.0, 0.0), length=110.0, road_width=6.6)
    spawn_police_car(location=(30.0, 2.0, 0.012), rotation_z_deg=20, frame_end=TOTAL_F)
    spawn_money_mound(location=(99.0, 4.7, 0.14), radius=1.1, height=1.1)
    for x in (96.4, 97.5, 99.4, 101.3, 103.2):
        _prop(project_dir, "pagar", target_height=1.0, location=(x, 7.2, 0.0), rotation_z_deg=0)
    _prop(project_dir, "van_putih", target_height=2.2, location=(104.5, 9.6, 0.012), rotation_z_deg=25)

    # helikopter lewat di atas jalan pertama (induk = empty yang dianimasikan; rotor/bobbing helikopter dikunci sendiri)
    heli = spawn_helicopter(location=(0.0, 0.0, 0.0), rotation_deg=(8.0, 0.0, -90.0), scale=0.55,
                            frame_start=SWAP_ZOOM, frame_end=W_B)
    path = bpy.data.objects.new("HeliPath", None)
    bpy.context.scene.collection.objects.link(path)
    heli["root"].parent = path
    for fr, x in ((SWAP_ZOOM, 8.0), (400, 38.0), (W_A + 20, 72.0)):
        path.location = (x, -2.0, 6.2)
        path.keyframe_insert(data_path="location", frame=fr)

    # ================= GERAK KARAKTER (pose_kit)
    HX, HY = 0.55, 0.55                      # hero di kantor (di belakang peti)
    CX, CY = 1.75, 0.45                      # polisi berhenti di sini
    face_cam_h = (HX, -10.0)
    seat_z = chair_seat_z(chair) if chair is not None else 0.46
    animate_sequence(hero, [
        dict(kind="idle",     f0=0,   f1=59,  at_xy=(HX, HY), face_xy=face_cam_h),
        dict(kind="hold_up",  f0=60,  f1=109, at_xy=(HX, HY), face_xy=face_cam_h),
        dict(kind="panic",    f0=110, f1=173, at_xy=(HX, HY), face_xy=face_cam_h),
        dict(kind="surprise", f0=174, f1=205, at_xy=(HX, HY), face_xy=(CX, CY)),
        dict(kind="shrug",    f0=206, f1=245, at_xy=(HX, HY), face_xy=face_cam_h),
        dict(kind="panic",    f0=246, f1=283, at_xy=(HX, HY), face_xy=face_cam_h),
        # --- jalan pertama: lari
        dict(kind="walk",     f0=HERO_RUN[0], f1=HERO_RUN[1], start_xy=(HERO_X0, -1.0), end_xy=(HERO_X1, -1.0),
             amp=0.78, lean=0.22, bob=0.07, elbow=1.15, ease=(0.08, 0.08)),
        # --- ujung jalan: sampai, sorak, bicara, angkat bahu
        dict(kind="walk",     f0=490, f1=560, start_xy=(88.5, -1.0), end_xy=(99.0, -0.2),
             amp=0.78, lean=0.2, bob=0.06, elbow=1.1, ease=(0.08, 0.3)),
        dict(kind="cheer",    f0=561, f1=620, at_xy=(99.0, -0.2), face_xy=(99.0, -10.0)),
        dict(kind="talk",     f0=621, f1=700, at_xy=(99.0, -0.2), face_xy=(96.0, -0.6)),
        dict(kind="shrug",    f0=701, f1=SWAP_GLITCH - 1, at_xy=(99.0, -0.2), face_xy=(99.0, -10.0)),
        # --- kantor akhir: duduk di kursi lalu bicara
        dict(kind="sit",      f0=SWAP_GLITCH, f1=870, seat_z=seat_z, at_xy=(-0.5, 0.25), face_xy=(-0.5, -10.0)),
        dict(kind="sit_talk", f0=871, f1=1049, seat_z=seat_z, at_xy=(-0.5, 0.25), face_xy=(-0.5, -10.0)),
    ])
    animate_sequence(cop, [
        dict(kind="idle",     f0=0,   f1=117, at_xy=(3.0, 1.6), face_xy=(HX, HY)),
        dict(kind="walk",     f0=118, f1=180, start_xy=(3.0, 1.6), end_xy=(CX, CY), ease=(0.2, 0.3)),
        dict(kind="point",    f0=181, f1=283, at_xy=(CX, CY), face_xy=(HX, HY)),
        dict(kind="walk",     f0=HERO_RUN[0], f1=HERO_RUN[1], start_xy=(HERO_X0 - 3.0, -1.2), end_xy=(HERO_X1 - 3.0, -1.2),
             amp=0.78, lean=0.22, bob=0.07, elbow=1.15, ease=(0.08, 0.08)),
        dict(kind="walk",     f0=490, f1=585, start_xy=(84.0, -1.2), end_xy=(96.4, -0.6),
             amp=0.7, lean=0.18, bob=0.06, elbow=1.0, ease=(0.08, 0.3)),
        dict(kind="surprise", f0=586, f1=640, at_xy=(96.4, -0.6), face_xy=(99.0, -0.2)),
        dict(kind="point",    f0=641, f1=700, at_xy=(96.4, -0.6), face_xy=(99.0, 4.7)),   # menunjuk tumpukan uang
        dict(kind="hold_up",  f0=701, f1=SWAP_GLITCH - 1, at_xy=(96.4, -0.6), face_xy=(99.0, -0.2)),
        dict(kind="talk",     f0=SWAP_GLITCH, f1=960, at_xy=(0.95, 0.55), face_xy=(-0.5, 0.25)),
        dict(kind="cheer",    f0=961, f1=1049, at_xy=(0.95, 0.55), face_xy=(0.95, -10.0)),
    ])

    # ================= KAMERA
    cam, tgt = create_narrative_camera(location=(0.6, -4.7, 1.55), target=(0.6, 0.4, 1.3), lens_mm=26)
    # kantor: dorong masuk ke hero+HP, lalu melebar ke dua-shot saat polisi datang
    keyframe_leg_beat(cam, tgt, 0, 60, 150, (0.6, -4.7, 1.55), (0.6, -3.9, 1.5), (0.6, -3.7, 1.45),
                      (0.6, 0.4, 1.3), (0.55, 0.4, 1.35), (0.55, 0.4, 1.32), lens_start=26, lens_end=26)
    keyframe_leg_beat(cam, tgt, 150, 200, Z_A, (0.6, -3.7, 1.45), (0.95, -4.1, 1.5), (0.95, -4.0, 1.5),
                      (0.55, 0.4, 1.32), (0.9, 0.4, 1.3), (0.9, 0.4, 1.3), lens_start=26, lens_end=26)
    add_zoom_through_link(cam, tgt, Z_A, Z_B, (0.95, -4.0, 1.5), (0.55, -0.15, crate_top + 0.16),
                          (19.0, -7.6, 1.3), (21.7, -1.0, 1.1), lens_start=26, lens_peak=95.0, lens_end=26)
    # jalan: kamera mengikuti dari samping (hero + polisi di belakangnya selalu di frame)
    def ct(f, back=1.5):
        return (_hero_x(f) - back, -9.0, 1.3), (_hero_x(f) - back, -1.0, 0.55)
    p304, l304 = (19.0, -7.6, 1.3), (21.7, -1.0, 1.1)
    p387, l387 = ct(387)
    p470, l470 = ct(W_A)
    keyframe_leg_beat(cam, tgt, Z_B, 387, W_A, p304, p387, p470, l304, l387, l470, lens_start=26, lens_end=26)
    # keyframe rapat: kamera mengikuti hero yang kecepatannya di-ease (3 key saja membuat kamera tertinggal)
    for _f in range(314, W_A, 8):
        _p, _l = ct(_f)
        cam.location = _p; cam.keyframe_insert(data_path="location", frame=_f)
        tgt.location = _l; tgt.keyframe_insert(data_path="location", frame=_f)
    add_whip_pan_link(cam, tgt, W_A, W_B, p470, l470, (97.0, -7.0, 1.3), (97.3, -0.2, 0.7), swing_direction=1,
                      lens_from=26, lens_to=26)
    keyframe_leg_beat(cam, tgt, W_B, 560, I_A, (97.0, -7.0, 1.3), (97.2, -6.8, 1.3), (97.8, -6.6, 1.35),
                      (97.3, -0.2, 0.7), (97.4, 0.2, 0.75), (98.0, 0.3, 0.8), lens_start=26, lens_end=26)
    add_impact_glitch_link(cam, tgt, I_A, I_B, (97.8, -6.6, 1.35), (98.0, 0.3, 1.2),
                           (2.2, -4.0, 1.45), (-0.1, 0.4, 1.2), trigger_style="rewind_glitch")
    keyframe_leg_beat(cam, tgt, I_B, 900, 1049, (2.2, -4.0, 1.45), (1.7, -4.1, 1.45), (0.7, -4.3, 1.5),
                      (-0.1, 0.4, 1.2), (0.0, 0.4, 1.25), (0.1, 0.4, 1.3), lens_start=26, lens_end=26)

    # ================= OVERLAY / GAG KAMERA
    spawn_thermal_viewfinder(cam, 0, 150)
    apply_mode_highlight(phone, 60, 140)
    spawn_target_lock_bracket(hero["armature"], 200, 283, camera_obj=cam)

    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, story.TOTAL - 1
    return {"dna": dna, "cast": cast}


def on_frame(frame: int, scene) -> None:
    pass
