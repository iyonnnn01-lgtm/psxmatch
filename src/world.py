"""Claude selftest world: office + street, one trigger-wipe link, overlays and pixel props."""
from pathlib import Path
import bpy
from engine_bpy.lighting_volumetric import apply_psx_mood
from engine_bpy.psx_library import load_dna, build_room_shell
from engine_bpy.onetake_cam import create_narrative_camera, keyframe_leg_beat, add_trigger_wipe_link
from engine_bpy.psx_props import spawn_led_billboard, spawn_pixel_sign, spawn_phone_screen
from engine_bpy.psx_overlays import spawn_thermal_viewfinder, spawn_target_lock_bracket
from engine_bpy.complex_props import spawn_police_car, spawn_money_mound
from src.cast import build_cast


def build_world(project_dir: Path, story) -> dict:
    dna = load_dna(project_dir)
    apply_psx_mood("suburb_noon", enable_world_haze=False)
    cast = build_cast(project_dir)

    office = build_room_shell("Office", size_xyz=(7.0, 6.0, 3.2), location=(0, 0, 0))
    led = spawn_led_billboard(text="7 DAYS", location=(0.0, 2.8, 2.2), size_wh=(2.6, 0.9))
    sign = spawn_pixel_sign("Sign", "EXIT", "lantai 2", location=(-2.9, 2.7, 1.8))
    phone = spawn_phone_screen(label="DAY FIVE", location=(0.0, -0.3, 1.2))

    from engine_bpy.world_realism import build_street_ground
    street = build_street_ground("STREET", center=(70.0, 0.0), length=110.0, road_width=6.6)  # x 15..125, clear of the office
    street_objs = [street["root"]]
    street_objs.append(spawn_police_car(location=(30.0, 1.5, 0.012), rotation_z_deg=30, frame_end=story.TOTAL))
    street_objs.append(spawn_money_mound(location=(33.0, 4.4, 0.14), radius=1.2, height=1.2))

    # --- aset luar (HuggingFace) gaya skill: bentuk saja + material skill
    from engine_bpy.materials_hybrid import hybridize_hf_prop
    def _prop(name, **kw):
        try:
            return hybridize_hf_prop(project_dir, name, **kw)
        except FileNotFoundError as exc:
            print("[WARN] prop missing:", exc)
    chair = _prop("kursi_kantor", location=(-0.5, 0.25, 0.0), rotation_z_deg=0)
    _prop("peti_putih", location=(0.05, -0.9, 0.0), rotation_z_deg=15)
    for i, x in enumerate((26.6, 28.5, 30.4, 32.3, 34.2)):
        _prop("pagar", target_height=1.0, location=(x, 7.2, 0.0), rotation_z_deg=0)
    _prop("van_putih", target_height=2.2, location=(26.5, 9.5, 0.012), rotation_z_deg=25)

    # --- gerak karakter (pose_kit: arah-dunia, bebas sumbu tulang): hero jalan -> duduk di kursi -> bicara; polisi idle -> bicara
    from engine_bpy.pose_kit import animate_sequence, plan_sit_on_chair
    from engine_bpy.animation_kit import animate_act
    if chair is not None:
        animate_sequence(cast["hero"], plan_sit_on_chair(chair, (-0.5, 1.4), (-0.5, -10.0), 6, 24, 38, 119))
    from engine_bpy.pose_kit import animate_sequence as _seq
    _kinds = ["hold_up", "panic", "cheer", "sprint", "drive", "brush"]
    _seq(cast["cop"], [dict(kind=k, f0=i * 8, f1=i * 8 + 7, face_xy=(0.0, -10.0)) for i, k in enumerate(_kinds)]
         + [dict(kind="talk", f0=48, f1=119, face_xy=(0.0, -10.0))], blend=3)

    cam, tgt = create_narrative_camera(location=(0.0, -3.4, 1.5), target=(0.0, 0.0, 1.2), lens_mm=26)
    keyframe_leg_beat(cam, tgt, 0, 25, 59, (0.0, -3.4, 1.5), (0.4, -2.8, 1.5), (0.6, -2.5, 1.5),
                      (0.0, 0.0, 1.2), (0.2, 0.0, 1.3), None)
    add_trigger_wipe_link(cam, tgt, 52, 68, (0.6, -2.5, 1.5), (0.0, 0.0, 1.2),
                          (30.0, -7.4, 1.25), (30.0, 1.5, 0.95))
    spawn_thermal_viewfinder(cam, 0, 40)
    spawn_target_lock_bracket(cast["cop"]["armature"], 20, 55, camera_obj=cam)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, story.TOTAL - 1
    return {"dna": dna, "cast": cast}


def on_frame(frame: int, scene) -> None:
    pass
