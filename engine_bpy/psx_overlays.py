"""Camera-Parented Diegetic Overlays & Triggered Glitch Effects (psxmatch v35).

Rendered directly inside Blender Cycles as unlit camera-parented alpha-masked planes so they
automatically appear identically across QA stills, anim_preview, and 20-chunk Full HD renders:
- `spawn_thermal_viewfinder()`   : `[ ]` white corners, `+` crosshair, right-side 6-step thermal color bar
- `spawn_thermal_handprint()`    : glowing heat handprint decal on surfaces
- `spawn_target_lock_bracket()`  : red/yellow `[ ]` target lock box around clues/license plates (`NOT ME`)
- `spawn_rewind_glitch_overlay()`: retro VHS `<<` rewind icon + white horizontal static bars / impact flash
"""

import math
from typing import Tuple

try:
    import bpy
except ImportError:
    bpy = None

from .compat import ensure_material_nodes
from .materials_hybrid import mat_pixel_closest


def _make_camera_hud_plane(name: str, cam_obj, img, frame_start: int, frame_end: int, dist: float = 0.60, strength: float = 1.6):
    """Mount an unlit transparent alpha plane perfectly filling the 9:16 camera frustum."""
    # Compute exact frustum size at `dist` for 9:16 portrait sensor (sensor_width=36mm vertical auto-fit)
    lens = cam_obj.data.lens if cam_obj and cam_obj.data else 38.0
    sw = cam_obj.data.sensor_width if cam_obj and cam_obj.data else 36.0
    # In Blender AUTO sensor fit on portrait 1080x1920, sensor_width maps to the LARGER dimension (height=1920)!
    h_world = dist * (sw / max(1.0, lens))
    w_world = h_world * (1080.0 / 1920.0)

    bpy.ops.mesh.primitive_plane_add(size=1.0)
    plane = bpy.context.active_object
    plane.name = name
    plane.scale = (w_world, h_world, 1.0)
    if hasattr(plane, "visible_shadow"):
        plane.visible_shadow = False

    mat = bpy.data.materials.new(name=f"MAT_HUD_{name}")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Closest"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    plane.data.materials.append(mat)
    plane.parent = cam_obj
    plane.location = (0.0, 0.0, -dist)
    plane.rotation_euler = (0.0, 0.0, 0.0)

    plane.hide_render = True
    plane.keyframe_insert(data_path="hide_render", frame=max(0, frame_start - 1))
    plane.hide_render = False
    plane.keyframe_insert(data_path="hide_render", frame=frame_start)
    plane.hide_render = True
    plane.keyframe_insert(data_path="hide_render", frame=frame_end)
    return plane


def spawn_thermal_viewfinder(cam_obj, frame_start: int, frame_end: int, name: str = "HUD_ThermalCam"):
    """[MODE: THERMAL] Camera viewfinder overlay: white `[ ]` corners, center `+` crosshair, right 6-step heat scale."""
    if bpy is None:
        return None
    w, h = 108, 192
    img = bpy.data.images.new(f"IMG_{name}_{frame_start}", width=w, height=h, alpha=True)
    buf = [0.0] * (w * h * 4)

    def rect(x0, y0, rw, rh, rgba):
        for yy in range(max(0, y0), min(h, y0 + rh)):
            by = h - 1 - yy
            for xx in range(max(0, x0), min(w, x0 + rw)):
                i = (by * w + xx) * 4
                buf[i], buf[i+1], buf[i+2], buf[i+3] = rgba

    white = (0.95, 0.98, 1.0, 0.92)
    # 4 corner brackets `[ ]`
    for cx, dx in ((8, 1), (w - 9, -1)):
        for cy, dy in ((18, 1), (h - 19, -1)):
            rect(cx if dx > 0 else cx - 12, cy, 13, 2, white)
            rect(cx, cy if dy > 0 else cy - 12, 2, 13, white)

    # Center `+` reticle
    rect(w // 2 - 6, h // 2 - 1, 13, 2, white)
    rect(w // 2 - 1, h // 2 - 6, 2, 13, white)

    # Right-side 6-step thermal temperature color scale bar
    bands = [
        (1.00, 0.96, 0.78, 0.95),
        (1.00, 0.62, 0.12, 0.95),
        (0.95, 0.22, 0.08, 0.95),
        (0.62, 0.12, 0.58, 0.95),
        (0.14, 0.34, 0.85, 0.95),
        (0.05, 0.08, 0.34, 0.95),
    ]
    bar_x = w - 12
    rect(bar_x - 1, 50, 7, 92, (0.04, 0.05, 0.08, 0.85))
    for bi, col in enumerate(bands):
        rect(bar_x, 52 + bi * 15, 5, 14, col)

    img.pixels.foreach_set(buf)
    img.pack()
    return _make_camera_hud_plane(name, cam_obj, img, frame_start, frame_end, dist=0.58, strength=1.5)


def spawn_rewind_glitch_overlay(
    cam_obj,
    frame_start: int,
    frame_end: int,
    style: str = "rewind_glitch",
    name: str = "HUD_TriggerGlitch",
):
    """[LINK: impact_glitch] Retro VHS rewind `<<` icon + white horizontal scan bars OR brief impact flash."""
    if bpy is None:
        return None
    w, h = 108, 192
    img = bpy.data.images.new(f"IMG_{name}_{frame_start}", width=w, height=h, alpha=True)
    buf = [0.0] * (w * h * 4)

    def rect(x0, y0, rw, rh, rgba):
        for yy in range(max(0, y0), min(h, y0 + rh)):
            by = h - 1 - yy
            for xx in range(max(0, x0), min(w, x0 + rw)):
                i = (by * w + xx) * 4
                buf[i], buf[i+1], buf[i+2], buf[i+3] = rgba

    if style == "impact_flash":
        rect(0, 0, w, h, (1.0, 0.98, 0.94, 0.88))
    else:
        # Horizontal white VHS tracking static bars + crisp `<<` rewind triangles in top-left
        for y_bar, bh, a in ((28, 4, 0.85), (62, 7, 0.90), (118, 5, 0.82), (148, 8, 0.88), (170, 3, 0.78)):
            rect(0, y_bar, w, bh, (0.96, 0.98, 1.0, a))
        # Subtle dark scan tint
        for y in range(0, h, 4):
            rect(0, y, w, 1, (0.15, 0.22, 0.32, 0.35))
        # Pixelated `<<` rewind icon (two left-pointing arrows)
        for ax in (14, 28):
            for step in range(9):
                rect(ax + step, 22 - step, 2, step * 2 + 1, (1.0, 1.0, 1.0, 0.98))

    img.pixels.foreach_set(buf)
    img.pack()
    return _make_camera_hud_plane(name, cam_obj, img, frame_start, frame_end, dist=0.52, strength=2.2)


def spawn_target_lock_bracket(
    target_obj,
    frame_start: int,
    frame_end: int,
    color_hex: str = "#ff2b2b",
    size: float = 0.75,
    camera_obj=None,
):
    """Crisp red/yellow `[ ]` 2D-style target lock bracket tracking an object or license plate (e.g. `NOT ME`)."""
    if bpy is None:
        return None
    s = 64
    img = bpy.data.images.new(f"IMG_LOCK_{target_obj.name}_{frame_start}", width=s, height=s, alpha=True)
    buf = [0.0] * (s * s * 4)
    cr, cg, cb = [int(color_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]

    def rect(x0, y0, rw, rh):
        for yy in range(max(0, y0), min(s, y0 + rh)):
            by = s - 1 - yy
            for xx in range(max(0, x0), min(s, x0 + rw)):
                i = (by * s + xx) * 4
                buf[i], buf[i+1], buf[i+2], buf[i+3] = cr, cg, cb, 1.0

    # 4 thick corner brackets `[ ]`
    for cx, dx in ((4, 1), (s - 5, -1)):
        for cy, dy in ((4, 1), (s - 5, -1)):
            rect(cx if dx > 0 else cx - 14, cy, 15, 4)
            rect(cx, cy if dy > 0 else cy - 14, 4, 15)

    img.pixels.foreach_set(buf)
    img.pack()

    bpy.ops.mesh.primitive_plane_add(size=size, location=target_obj.location)
    plane = bpy.context.active_object
    plane.name = f"LOCK_BRACKET_{target_obj.name}"
    if hasattr(plane, "visible_shadow"):
        plane.visible_shadow = False

    mat = mat_pixel_closest(f"MAT_LOCK_{target_obj.name}", img, unlit=True, emissive_strength=2.4, alpha_clip=True)
    plane.data.materials.append(mat)
    if camera_obj is not None:
        trk = plane.constraints.new(type="TRACK_TO")
        trk.target = camera_obj; trk.track_axis = "TRACK_Z"; trk.up_axis = "UP_Y"

    plane.hide_render = True; plane.keyframe_insert(data_path="hide_render", frame=max(0, frame_start - 1))
    plane.hide_render = False; plane.keyframe_insert(data_path="hide_render", frame=frame_start)
    plane.hide_render = True; plane.keyframe_insert(data_path="hide_render", frame=frame_end)
    return plane


def spawn_thermal_handprint(
    location: Tuple[float, float, float],
    rotation_deg: Tuple[float, float, float] = (90.0, 0.0, 0.0),
    size: float = 0.28,
    name: str = "ThermalHandprint",
):
    """Glowing yellow-orange thermal handprint decal for walls/outlets/doors (`[MODE: THERMAL]`)."""
    if bpy is None:
        return None
    s = 48
    img = bpy.data.images.new(f"IMG_{name}", width=s, height=s, alpha=True)
    buf = [0.0] * (s * s * 4)

    def blob(cx, cy, rx, ry, col):
        for y in range(s):
            for x in range(s):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d <= 1.0:
                    fall = max(0.0, 1.0 - d)
                    i = ((s - 1 - y) * s + x) * 4
                    buf[i] = max(buf[i], col[0])
                    buf[i+1] = max(buf[i+1], col[1] * (0.4 + 0.6 * fall))
                    buf[i+2] = max(buf[i+2], col[2] * fall)
                    buf[i+3] = max(buf[i+3], min(1.0, fall * 1.6))

    hot = (1.0, 0.88, 0.25)
    blob(24, 30, 9, 9, hot)   # palm
    for fx, fy, ry in ((14, 15, 7), (20, 11, 8), (26, 10, 9), (32, 13, 8), (36, 25, 5)):
        blob(fx, fy, 2.5, ry, hot)

    img.pixels.foreach_set(buf)
    img.pack()
    bpy.ops.mesh.primitive_plane_add(size=size, location=location, rotation=tuple(math.radians(a) for a in rotation_deg))
    o = bpy.context.active_object; o.name = name
    o.data.materials.append(mat_pixel_closest(f"MAT_{name}", img, unlit=True, emissive_strength=2.6, alpha_clip=True))
    return o
