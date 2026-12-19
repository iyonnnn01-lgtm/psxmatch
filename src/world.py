"""Claude selftest world: office + street, one trigger-wipe link, overlays and pixel props."""
from pathlib import Path
import bpy
from engine_bpy.lighting_volumetric import apply_psx_mood
from engine_bpy.psx_library import load_dna, build_room_shell
from engine_bpy.onetake_cam import create_narrative_camera, keyframe_leg_beat, add_trigger_wipe_link
from engine_bpy.psx_props import spawn_led_billboard, spawn_pixel_sign, spawn_grass_patch, spawn_phone_screen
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

    street_objs = []
    from engine_bpy.materials_hybrid import mat_photo_bilinear
    bpy.ops.mesh.primitive_plane_add(size=80.0, location=(30.0, 0.0, 0.0))
    ground = bpy.context.active_object; ground.name = "STREET_Ground"
    ground.data.materials.append(mat_photo_bilinear("MAT_Street_Ground", style="dirt", base_hex="#5d7a3f", tile=(40.0, 40.0), roughness=0.9))
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(30.0, 0.0, 0.004))
    road = bpy.context.active_object; road.name = "STREET_Road"; road.scale = (80.0, 6.0, 1.0)
    road.data.materials.append(mat_photo_bilinear("MAT_Street_Road", style="tile", base_hex="#3b3d42", tile=(60.0, 3.0), roughness=0.85))
    street_objs.append(spawn_grass_patch(center=(30.0, 0.0, 0.0), count=40, radius=5.0))
    street_objs.append(spawn_police_car(location=(30.0, 1.5, 0.0), rotation_z_deg=30))
    street_objs.append(spawn_money_mound(location=(33.0, 4.0, 0.0), radius=1.2, height=1.2))

    cam, tgt = create_narrative_camera(location=(0.0, -3.4, 1.5), target=(0.0, 0.0, 1.2), lens_mm=26)
    keyframe_leg_beat(cam, tgt, 0, 25, 59, (0.0, -3.4, 1.5), (0.4, -2.8, 1.5), (0.6, -2.5, 1.5),
                      (0.0, 0.0, 1.2), (0.2, 0.0, 1.3), None)
    add_trigger_wipe_link(cam, tgt, 52, 68, (0.6, -2.5, 1.5), (0.0, 0.0, 1.2),
                          (30.0, -4.0, 1.6), (30.0, 1.0, 1.0))
    spawn_thermal_viewfinder(cam, 0, 40)
    spawn_target_lock_bracket(cast["cop"]["armature"], 20, 55, camera_obj=cam)
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 0, story.TOTAL - 1
    return {"dna": dna, "cast": cast}


def on_frame(frame: int, scene) -> None:
    pass
