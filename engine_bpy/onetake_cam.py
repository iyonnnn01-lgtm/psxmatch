"""Strict ZERO-HARDCUT SEMI ONE TAKE 9:16 Camera Engine for Blender CPU (v35).

HARD RULE:
- Bare / unmotivated HARD CUTS are STRICTLY FORBIDDEN!
- Inside a location (LEG): the camera glides continuously with **Move -> Land -> Hold (Creep)**,
  landing 8-15 frames before the key word, easing out smoothly, then creeping subtly.
- Whenever the camera MUST change location, time, or framing angle, it MUST use a motivated trigger:
    1. `trigger`       -> `add_trigger_wipe_link()`  (foreground pillar, wall, door, car, or hand wipes across lens)
    2. `whip`          -> `add_whip_pan_link()`      (fast directional whip pan + Cycles motion blur swap)
    3. `sky`           -> `add_sky_morph_link()`     (tilt up to sky -> morph sky/sun -> swap place -> tilt down)
    4. `zoom_through`  -> `add_zoom_through_link()`  (push straight into a screen, doorway, window, or envelope gap)
    5. `impact_glitch` -> `add_impact_glitch_link()` (physical slam/hit, flash, or retro VHS rewind `<<` glitch trigger)
"""

from typing import Tuple, Optional, List

try:
    import bpy
except ImportError:
    bpy = None

from .compat import iter_fcurves
from .materials_hybrid import mat_solid

VALID_LINKS = frozenset({"continuous", "trigger", "whip", "sky", "zoom_through", "impact_glitch"})


def create_narrative_camera(
    name: str = "MainCamera",
    location: Tuple[float, float, float] = (0.0, -6.5, 2.2),
    target: Tuple[float, float, float] = (0.0, 0.0, 1.3),
    lens_mm: float = 38.0,
):
    """Create a 9:16 vertical SEMI ONE TAKE camera tracked to an empty LookAt target."""
    if bpy is None:
        raise RuntimeError("create_narrative_camera must run inside Blender.")

    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.empty_display_type = "PLAIN_AXES"
    tgt.location = target
    bpy.context.scene.collection.objects.link(tgt)

    cdata = bpy.data.cameras.new(f"{name}_Data")
    cdata.lens = lens_mm
    cdata.sensor_width = 36.0
    cdata.clip_start = 0.05
    cdata.clip_end = 450.0
    # Real-lens depth of field: subject (look-at target) sharp, background softly defocused
    cdata.dof.use_dof = True
    cdata.dof.focus_object = tgt
    cdata.dof.aperture_fstop = 4.0

    cam = bpy.data.objects.new(name, cdata)
    cam.location = location
    bpy.context.scene.collection.objects.link(cam)

    trk = cam.constraints.new(type="TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    bpy.context.scene.camera = cam
    return cam, tgt


def _set_interp(datablocks: List, frame: int, interp: str) -> None:
    for db in datablocks:
        if db and db.animation_data and db.animation_data.action:
            for fcu in iter_fcurves(db):
                for kp in fcu.keyframe_points:
                    if int(round(kp.co.x)) == frame:
                        kp.interpolation = interp


def _set_ease(datablocks: List, frame: int, interp: str, easing: str) -> None:
    """Atur interpolasi + easing untuk segmen yang dimulai di `frame`."""
    for db in datablocks:
        if db and db.animation_data and db.animation_data.action:
            for fcu in iter_fcurves(db):
                for kp in fcu.keyframe_points:
                    if int(round(kp.co.x)) == frame:
                        kp.interpolation = interp
                        kp.easing = easing


def _set_visibility_window(objs: List, show_from: int, hide_at: Optional[int] = None) -> None:
    """Toggle a set/location collection's objects cleanly on the exact hidden swap frame."""
    for o in objs or []:
        if show_from > 0:
            o.hide_render = True
            o.keyframe_insert(data_path="hide_render", frame=max(0, show_from - 1))
        o.hide_render = False
        o.keyframe_insert(data_path="hide_render", frame=show_from)
        if hide_at is not None:
            o.hide_render = True
            o.keyframe_insert(data_path="hide_render", frame=hide_at)


def keyframe_leg_beat(
    cam,
    tgt,
    frame_start: int,
    frame_land: int,
    frame_end: int,
    pos_start: Tuple[float, float, float],
    pos_land: Tuple[float, float, float],
    pos_creep: Tuple[float, float, float],
    look_start: Tuple[float, float, float],
    look_land: Tuple[float, float, float],
    look_creep: Optional[Tuple[float, float, float]] = None,
    lens_start: float = 38.0,
    lens_end: Optional[float] = None,
) -> None:
    """Continuous SEMI ONE TAKE beat: smooth Move (start->land) -> gentle Hold/Creep (land->end). ZERO hard cuts!"""
    if bpy is None:
        return
    lk_creep = look_creep if look_creep is not None else look_land
    ln_end = lens_end if lens_end is not None else lens_start

    for fr, p, l, ln in (
        (frame_start, pos_start, look_start, lens_start),
        (frame_land, pos_land, look_land, ln_end),
        (frame_end, pos_creep, lk_creep, ln_end),
    ):
        cam.location = p
        cam.keyframe_insert(data_path="location", frame=fr)
        tgt.location = l
        tgt.keyframe_insert(data_path="location", frame=fr)
        cam.data.lens = ln
        cam.data.keyframe_insert(data_path="lens", frame=fr)
        _set_interp([cam, tgt, cam.data], fr, "BEZIER")


# Backwards-compatible alias that REFUSES unmotivated hard cuts!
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
) -> None:
    """Smooth continuous beat inside a LEG (zero hard cuts; for place/angle swaps use a motivated *_link() helper!)."""
    mid_land = frame_start + max(12, int((frame_end - frame_start) * 0.42))
    mid_land = min(frame_end - 1, mid_land)
    p_land = tuple(pos_start[i] + (pos_end[i] - pos_start[i]) * 0.78 for i in range(3))
    l_land = tuple(look_start[i] + (look_end[i] - look_start[i]) * 0.78 for i in range(3))
    keyframe_leg_beat(
        cam, tgt,
        frame_start=frame_start, frame_land=mid_land, frame_end=frame_end,
        pos_start=pos_start, pos_land=p_land, pos_creep=pos_end,
        look_start=look_start, look_land=l_land, look_creep=look_end,
        lens_start=lens_start, lens_end=lens_end,
    )


def add_trigger_wipe_link(
    cam,
    tgt,
    frame_a: int,
    frame_b: int,
    pos_from: Tuple[float, float, float],
    look_from: Tuple[float, float, float],
    pos_to: Tuple[float, float, float],
    look_to: Tuple[float, float, float],
    lens_from: float = 38.0,
    lens_to: float = 38.0,
    direction: str = "left_to_right",
    wiper_color: str = "#1a1e26",
    hide_place_a: Optional[List] = None,
    show_place_b: Optional[List] = None,
):
    """[LINK: trigger] Foreground pillar/wall/door sweeps physically across the camera lens to hide the swap!"""
    if bpy is None:
        return None
    mid = (frame_a + frame_b) // 2

    # Camera-parented 3D foreground occluder slab (simulates passing behind a pillar/wall/door)
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    wiper = bpy.context.active_object
    wiper.name = f"TRIGGER_WIPE_{frame_a}"
    wiper.scale = (1.6, 2.8, 0.08)
    wiper.data.materials.append(mat_solid(f"MAT_Wipe_{frame_a}", wiper_color, roughness=0.95, rim_sheen=0.0))
    if hasattr(wiper, "visible_shadow"):
        wiper.visible_shadow = False
    wiper.parent = cam

    x_start = -1.75 if direction == "left_to_right" else 1.75
    x_end = 1.75 if direction == "left_to_right" else -1.75

    wiper.hide_render = True
    wiper.keyframe_insert(data_path="hide_render", frame=max(0, frame_a - 1))
    wiper.hide_render = False
    wiper.keyframe_insert(data_path="hide_render", frame=frame_a)
    wiper.hide_render = True
    wiper.keyframe_insert(data_path="hide_render", frame=frame_b + 1)

    for fr, wx in ((frame_a, x_start), (mid, 0.0), (frame_b, x_end)):
        wiper.location = (wx, 0.0, -0.55)
        wiper.keyframe_insert(data_path="location", frame=fr)

    # Swap camera & world invisibly behind the occluder at exact frame `mid`!
    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=mid - 1)
    tgt.location = look_from; tgt.keyframe_insert(data_path="location", frame=mid - 1)
    cam.data.lens = lens_from; cam.data.keyframe_insert(data_path="lens", frame=mid - 1)
    _set_interp([cam, tgt, cam.data], mid - 1, "CONSTANT")

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=mid)
    tgt.location = look_to; tgt.keyframe_insert(data_path="location", frame=mid)
    cam.data.lens = lens_to; cam.data.keyframe_insert(data_path="lens", frame=mid)

    if hide_place_a:
        for o in hide_place_a:
            o.hide_render = False; o.keyframe_insert(data_path="hide_render", frame=mid - 1)
            o.hide_render = True; o.keyframe_insert(data_path="hide_render", frame=mid)
    if show_place_b:
        _set_visibility_window(show_place_b, show_from=mid)

    return wiper


def add_whip_pan_link(
    cam,
    tgt,
    frame_a: int,
    frame_b: int,
    pos_from: Tuple[float, float, float],
    look_from: Tuple[float, float, float],
    pos_to: Tuple[float, float, float],
    look_to: Tuple[float, float, float],
    swing_direction: int = 1,
    lens_from: float = 38.0,
    lens_to: float = 38.0,
    hide_place_a: Optional[List] = None,
    show_place_b: Optional[List] = None,
) -> None:
    """[LINK: whip] Energetic directional whip pan with Cycles Motion Blur hiding the location/angle swap mid-blur!"""
    if bpy is None:
        return
    mid = (frame_a + frame_b) // 2
    scene = bpy.context.scene
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.65

    # Whip out violently from look_from -> far side
    whip_out_look = (look_from[0] + swing_direction * 16.0, look_from[1], look_from[2])
    whip_in_look = (look_to[0] - swing_direction * 16.0, look_to[1], look_to[2])

    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=frame_a)
    tgt.location = look_from; tgt.keyframe_insert(data_path="location", frame=frame_a)
    cam.data.lens = lens_from; cam.data.keyframe_insert(data_path="lens", frame=frame_a)

    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=mid - 1)
    tgt.location = whip_out_look; tgt.keyframe_insert(data_path="location", frame=mid - 1)
    _set_interp([cam, tgt, cam.data], mid - 1, "CONSTANT")

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=mid)
    tgt.location = whip_in_look; tgt.keyframe_insert(data_path="location", frame=mid)
    cam.data.lens = lens_to; cam.data.keyframe_insert(data_path="lens", frame=mid)

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=frame_b)
    tgt.location = look_to; tgt.keyframe_insert(data_path="location", frame=frame_b)
    _set_interp([cam, tgt], frame_b, "BEZIER")
    _set_ease([tgt], frame_a, "CUBIC", "EASE_IN")
    _set_ease([tgt], mid, "CUBIC", "EASE_OUT")

    if hide_place_a:
        for o in hide_place_a:
            o.hide_render = False; o.keyframe_insert(data_path="hide_render", frame=mid - 1)
            o.hide_render = True; o.keyframe_insert(data_path="hide_render", frame=mid)
    if show_place_b:
        _set_visibility_window(show_place_b, show_from=mid)


def add_sky_morph_link(
    cam,
    tgt,
    frame_a: int,
    frame_b: int,
    pos_from: Tuple[float, float, float],
    look_from: Tuple[float, float, float],
    pos_to: Tuple[float, float, float],
    look_to: Tuple[float, float, float],
    sky_height: float = 22.0,
    hide_place_a: Optional[List] = None,
    show_place_b: Optional[List] = None,
) -> None:
    """[LINK: sky] Tilt smoothly up into skybox -> swap places while only sky is framed -> tilt smoothly down!"""
    if bpy is None:
        return
    mid = (frame_a + frame_b) // 2
    sky_a = (pos_from[0], pos_from[1] + 2.0, pos_from[2] + sky_height)
    sky_b = (pos_to[0], pos_to[1] + 2.0, pos_to[2] + sky_height)

    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=frame_a)
    tgt.location = look_from; tgt.keyframe_insert(data_path="location", frame=frame_a)

    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=mid - 1)
    tgt.location = sky_a; tgt.keyframe_insert(data_path="location", frame=mid - 1)
    _set_interp([cam, tgt], mid - 1, "CONSTANT")

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=mid)
    tgt.location = sky_b; tgt.keyframe_insert(data_path="location", frame=mid)

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=frame_b)
    tgt.location = look_to; tgt.keyframe_insert(data_path="location", frame=frame_b)
    _set_interp([cam, tgt], frame_b, "BEZIER")
    _set_ease([tgt], frame_a, "QUAD", "EASE_IN")
    _set_ease([tgt], mid, "QUAD", "EASE_OUT")

    if hide_place_a:
        for o in hide_place_a:
            o.hide_render = False; o.keyframe_insert(data_path="hide_render", frame=mid - 1)
            o.hide_render = True; o.keyframe_insert(data_path="hide_render", frame=mid)
    if show_place_b:
        _set_visibility_window(show_place_b, show_from=mid)


def add_zoom_through_link(
    cam,
    tgt,
    frame_a: int,
    frame_b: int,
    pos_from: Tuple[float, float, float],
    portal_point: Tuple[float, float, float],
    pos_to: Tuple[float, float, float],
    look_to: Tuple[float, float, float],
    lens_start: float = 38.0,
    lens_peak: float = 95.0,
    lens_end: float = 38.0,
    hide_place_a: Optional[List] = None,
    show_place_b: Optional[List] = None,
    emerge_ratio: float = 0.35,
) -> None:
    """[LINK: zoom_through] Push straight into a screen, doorway, window, or envelope gap and emerge in the new scene!
    emerge_ratio: posisi muncul antara look_to (0) dan pos_to (1); naikkan bila ada karakter di depan look_to."""
    if bpy is None:
        return
    mid = (frame_a + frame_b) // 2

    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=frame_a)
    tgt.location = portal_point; tgt.keyframe_insert(data_path="location", frame=frame_a)
    cam.data.lens = lens_start; cam.data.keyframe_insert(data_path="lens", frame=frame_a)

    # Rush right into the portal target
    rush_pos = tuple(pos_from[i] + (portal_point[i] - pos_from[i]) * 0.88 for i in range(3))
    cam.location = rush_pos; cam.keyframe_insert(data_path="location", frame=mid - 1)
    tgt.location = portal_point; tgt.keyframe_insert(data_path="location", frame=mid - 1)
    cam.data.lens = lens_peak; cam.data.keyframe_insert(data_path="lens", frame=mid - 1)
    _set_interp([cam, tgt, cam.data], mid - 1, "CONSTANT")

    # Emerge pulling smoothly back into the new location
    emerge_pos = tuple(look_to[i] + (pos_to[i] - look_to[i]) * emerge_ratio for i in range(3))
    cam.location = emerge_pos; cam.keyframe_insert(data_path="location", frame=mid)
    tgt.location = look_to; tgt.keyframe_insert(data_path="location", frame=mid)
    cam.data.lens = lens_peak * 0.8; cam.data.keyframe_insert(data_path="lens", frame=mid)

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=frame_b)
    tgt.location = look_to; tgt.keyframe_insert(data_path="location", frame=frame_b)
    cam.data.lens = lens_end; cam.data.keyframe_insert(data_path="lens", frame=frame_b)
    _set_interp([cam, tgt, cam.data], frame_b, "BEZIER")

    if hide_place_a:
        for o in hide_place_a:
            o.hide_render = False; o.keyframe_insert(data_path="hide_render", frame=mid - 1)
            o.hide_render = True; o.keyframe_insert(data_path="hide_render", frame=mid)
    if show_place_b:
        _set_visibility_window(show_place_b, show_from=mid)


def add_impact_glitch_link(
    cam,
    tgt,
    frame_a: int,
    frame_b: int,
    pos_from: Tuple[float, float, float],
    look_from: Tuple[float, float, float],
    pos_to: Tuple[float, float, float],
    look_to: Tuple[float, float, float],
    trigger_style: str = "rewind_glitch",   # "rewind_glitch" | "impact_flash"
    hide_place_a: Optional[List] = None,
    show_place_b: Optional[List] = None,
):
    """[LINK: impact_glitch] Motivated swap triggered by a physical impact flash OR retro VHS rewind `<<` glitch!"""
    if bpy is None:
        return None
    from .psx_overlays import spawn_rewind_glitch_overlay

    mid = (frame_a + frame_b) // 2
    # rewind: garis VHS selama seluruh link. impact_flash: kilatan SINGKAT (7 frame) di sekitar pertukaran,
    # kalau tidak layar putih penuh selama seluruh link (>1 detik).
    o_start, o_end = (mid - 3, mid + 4) if trigger_style == "impact_flash" else (frame_a, frame_b)
    overlay = spawn_rewind_glitch_overlay(
        cam_obj=cam,
        frame_start=o_start,
        frame_end=o_end,
        style=trigger_style,
    )

    cam.location = pos_from; cam.keyframe_insert(data_path="location", frame=mid - 1)
    tgt.location = look_from; tgt.keyframe_insert(data_path="location", frame=mid - 1)
    _set_interp([cam, tgt], mid - 1, "CONSTANT")

    cam.location = pos_to; cam.keyframe_insert(data_path="location", frame=mid)
    tgt.location = look_to; tgt.keyframe_insert(data_path="location", frame=mid)

    if hide_place_a:
        for o in hide_place_a:
            o.hide_render = False; o.keyframe_insert(data_path="hide_render", frame=mid - 1)
            o.hide_render = True; o.keyframe_insert(data_path="hide_render", frame=mid)
    if show_place_b:
        _set_visibility_window(show_place_b, show_from=mid)

    return overlay
