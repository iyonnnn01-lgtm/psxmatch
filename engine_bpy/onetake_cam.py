"""SEMI ONE TAKE 9:16 Narrative Camera Rig for Blender CPU (Move-Land-Hold + Hidden Links)."""

import math
from typing import Tuple, Optional

try:
    import bpy
except ImportError:
    bpy = None


def create_narrative_camera(
    name: str = "MainCamera",
    location: Tuple[float, float, float] = (0.0, -6.5, 2.2),
    target: Tuple[float, float, float] = (0.0, 0.0, 1.3),
    lens_mm: float = 38.0,
):
    """Create a 9:16 vertical narrative camera tracked to an empty LookAt target."""
    if bpy is None:
        raise RuntimeError("create_narrative_camera must run inside Blender.")

    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.empty_display_type = "PLAIN_AXES"
    tgt.location = target
    bpy.context.scene.collection.objects.link(tgt)

    cdata = bpy.data.cameras.new(f"{name}_Data")
    cdata.lens = lens_mm
    cdata.sensor_width = 36.0
    cdata.clip_start = 0.08
    cdata.clip_end = 400.0

    cam = bpy.data.objects.new(name, cdata)
    cam.location = location
    bpy.context.scene.collection.objects.link(cam)

    trk = cam.constraints.new(type="TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    bpy.context.scene.camera = cam
    return cam, tgt


def keyframe_beat(
    cam,
    tgt,
    frame_start: int,
    frame_end: int,
    pos_start: Tuple[float, float, float],
    pos_end: Tuple[float, float, float],
    look_start: Tuple[float, float, float],
    look_end: Tuple[float, float, float],
    lens_start: float = 38.0,
    lens_end: Optional[float] = None,
    hard_cut_after: bool = False,
) -> None:
    """Keyframe one beat (move -> land -> subtle creep hold). Set hard_cut_after=True only on action cuts."""
    if bpy is None:
        return

    cam.location = pos_start
    cam.keyframe_insert(data_path="location", frame=frame_start)
    tgt.location = look_start
    tgt.keyframe_insert(data_path="location", frame=frame_start)
    cam.data.lens = lens_start
    cam.data.keyframe_insert(data_path="lens", frame=frame_start)

    end_f = max(frame_start + 1, frame_end - 1) if hard_cut_after else frame_end
    cam.location = pos_end
    cam.keyframe_insert(data_path="location", frame=end_f)
    tgt.location = look_end
    tgt.keyframe_insert(data_path="location", frame=end_f)
    cam.data.lens = lens_end if lens_end is not None else lens_start
    cam.data.keyframe_insert(data_path="lens", frame=end_f)

    if hard_cut_after:
        for db in (cam, tgt, cam.data):
            if db.animation_data and db.animation_data.action:
                for fcu in db.animation_data.action.fcurves:
                    for kp in fcu.keyframe_points:
                        if int(round(kp.co.x)) == end_f:
                            kp.interpolation = "CONSTANT"
