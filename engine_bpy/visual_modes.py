"""Multi-Mode Visual Stacking System for Blender CPU (8 Modes + MOTION_BLUR).

Strict Rules:
- MULTI-MODE STACKING ENABLED: Combine 2-3 modes freely on the same shot or object
  (e.g. XRAY + CUTAWAY + MICRO_FLOW on a car engine, or CUTAWAY + THERMAL + HIGHLIGHT).
- [MODE: SPLIT] IS PERMANENTLY BANNED: Raises ValueError if requested.
- ANTI-GORE GUARD: [MODE: CUTAWAY] strictly refuses objects tagged `obj.get("psx_char") == True`
  (human/animal bodies are NEVER sliced). For human X-Ray, use `spawn_xray_skeleton()`.
"""

import math
from typing import List, Tuple, Optional

try:
    import bpy
except ImportError:
    bpy = None

from .compat import ensure_material_nodes
from .materials_hybrid import mat_solid, hex_to_rgb

VALID_VISUAL_MODES = (
    "STANDARD_SCENE",
    "XRAY",
    "CUTAWAY",
    "THERMAL",
    "MICRO_FLOW",
    "HIGHLIGHT",
    "PERCEPTION_FX",
    "SCALE",
    "TIMELAPSE",
    "MOTION_BLUR",
)


def validate_modes_list(modes: List[str]) -> None:
    for m in modes:
        if m == "SPLIT":
            raise ValueError("Policy Violation: [MODE: SPLIT] is permanently banned in psxmatch. Use hard cuts or SEMI ONE TAKE transitions.")
        if m not in VALID_VISUAL_MODES:
            raise ValueError(f"Unknown visual mode '{m}'. Valid: {VALID_VISUAL_MODES}")


def _is_character(obj) -> bool:
    cur = obj
    while cur is not None:
        if cur.get("psx_char"):
            return True
        cur = cur.parent
    return False


def apply_mode_xray(
    target_objs: List,
    frame_start: int,
    frame_end: int,
    color_hex: str = "#37e8ff",
    opacity: float = 0.24,
):
    """[MODE: XRAY] Translucent cyan Fresnel hologram shell (stackable with CUTAWAY & MICRO_FLOW)."""
    if bpy is None:
        raise RuntimeError("apply_mode_xray must run inside Blender.")

    mat = bpy.data.materials.new(name=f"MAT_XRAY_{frame_start}")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*hex_to_rgb(color_hex), 1.0)
    em.inputs["Strength"].default_value = 2.4

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    add_op = nt.nodes.new("ShaderNodeMath")
    add_op.operation = "ADD"
    add_op.use_clamp = True
    add_op.inputs[1].default_value = opacity

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Fresnel"], add_op.inputs[0])
    nt.links.new(add_op.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(em.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    for obj in target_objs:
        if obj.type != "MESH" or _is_character(obj):
            continue
        if len(obj.data.materials) == 0:
            obj.data.materials.append(mat)
        else:
            obj.data.materials[0] = mat
        if hasattr(obj, "visible_shadow"):
            obj.visible_shadow = False
    return mat


def apply_mode_cutaway(
    target_objs: List,
    axis: str = "x",
    sweep_from: float = 1.2,
    sweep_to: float = -0.2,
    frame_start: int = 1,
    frame_end: int = 90,
    hide_objs: Optional[List] = None,
    is_organic_body: bool = False,
):
    """[MODE: CUTAWAY] Animated Boolean mechanical/structural cross-section (stackable with XRAY/THERMAL)."""
    if is_organic_body:
        raise ValueError("Anti-Gore Policy Violation: [MODE: CUTAWAY] must NEVER slice human or animal bodies.")
    if bpy is None:
        raise RuntimeError("apply_mode_cutaway must run inside Blender.")

    for obj in target_objs:
        if _is_character(obj):
            raise ValueError(f"Anti-Gore Policy Violation: '{obj.name}' is a character rig; CUTAWAY refused.")

    bpy.ops.mesh.primitive_cube_add(size=10.0)
    cutter = bpy.context.active_object
    cutter.name = f"CUTTER_{frame_start}"
    cutter.display_type = "WIRE"
    cutter.hide_render = True
    cutter.hide_viewport = True

    idx = {"x": 0, "y": 1, "z": 2}.get(axis.lower(), 0)
    loc0 = [0.0, 0.0, 0.0]; loc0[idx] = sweep_from + 5.0
    loc1 = [0.0, 0.0, 0.0]; loc1[idx] = sweep_to + 5.0
    cutter.location = tuple(loc0)
    cutter.keyframe_insert(data_path="location", frame=frame_start)
    cutter.location = tuple(loc1)
    cutter.keyframe_insert(data_path="location", frame=frame_end)

    for obj in target_objs:
        if obj.type != "MESH":
            continue
        mod = obj.modifiers.new(name=f"PSX_Cutaway_{frame_start}", type="BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter
        mod.show_render = False
        mod.keyframe_insert(data_path="show_render", frame=max(0, frame_start - 1))
        mod.show_render = True
        mod.keyframe_insert(data_path="show_render", frame=frame_start)
        mod.show_render = False
        mod.keyframe_insert(data_path="show_render", frame=frame_end)

    for h_obj in hide_objs or []:
        h_obj.hide_render = False
        h_obj.keyframe_insert(data_path="hide_render", frame=max(0, frame_start - 1))
        h_obj.hide_render = True
        h_obj.keyframe_insert(data_path="hide_render", frame=frame_start)
        h_obj.hide_render = False
        h_obj.keyframe_insert(data_path="hide_render", frame=frame_end)

    return cutter


def apply_mode_thermal(target_objs: List, heat: float = 0.78):
    """[MODE: THERMAL] Stepped retro 5-bit PS1 infrared thermal shader (stackable with CUTAWAY)."""
    if bpy is None:
        raise RuntimeError("apply_mode_thermal must run inside Blender.")

    mat = bpy.data.materials.new(name="MAT_THERMAL_PSX")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.9

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"  # Stepped retro PS1 thermal bands
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.04, 0.05, 0.34, 1.0)
    cr.elements[1].position = 0.82
    cr.elements[1].color = (1.0, 0.96, 0.78, 1.0)
    e1 = cr.elements.new(0.25); e1.color = (0.06, 0.54, 0.85, 1.0)
    e2 = cr.elements.new(0.50); e2.color = (0.98, 0.82, 0.14, 1.0)
    e3 = cr.elements.new(0.68); e3.color = (0.98, 0.24, 0.06, 1.0)

    add_h = nt.nodes.new("ShaderNodeMath")
    add_h.operation = "ADD"; add_h.use_clamp = True
    add_h.inputs[1].default_value = heat - 0.45

    nt.links.new(lw.outputs["Facing"], add_h.inputs[0])
    nt.links.new(add_h.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    for obj in target_objs:
        if obj.type == "MESH":
            if len(obj.data.materials) == 0:
                obj.data.materials.append(mat)
            else:
                obj.data.materials[0] = mat
    return mat


def spawn_mode_micro_flow(
    name: str,
    start_pos: Tuple[float, float, float],
    end_pos: Tuple[float, float, float],
    frame_start: int,
    frame_end: int,
    color_hex: str = "#38ffd6",
    count: int = 18,
) -> List:
    """[MODE: MICRO_FLOW] Glowing low-poly cubes visualizing fuel, gas, airflow, or electric current."""
    if bpy is None:
        raise RuntimeError("spawn_mode_micro_flow must run inside Blender.")

    m = mat_solid(f"MAT_FLOW_{name}", color_hex, unlit=True, emissive_hex=color_hex, emissive_strength=2.8)
    objs = []
    dur = max(12, frame_end - frame_start)
    for i in range(count):
        bpy.ops.mesh.primitive_cube_add(size=0.075, location=start_pos)
        p = bpy.context.active_object
        p.name = f"FLOW_{name}_{i:02d}"
        p.data.materials.append(m)
        if hasattr(p, "visible_shadow"):
            p.visible_shadow = False

        f0 = frame_start + int((i / float(count)) * dur * 0.55)
        f1 = min(frame_end, f0 + max(15, dur // 2))
        jx = ((i % 5) - 2) * 0.08
        jy = (((i * 3) % 5) - 2) * 0.08

        p.location = (start_pos[0] + jx, start_pos[1] + jy, start_pos[2])
        p.scale = (0.001, 0.001, 0.001)
        p.keyframe_insert(data_path="location", frame=max(0, f0 - 1))
        p.keyframe_insert(data_path="scale", frame=max(0, f0 - 1))

        p.scale = (1.0, 1.0, 1.0)
        p.keyframe_insert(data_path="scale", frame=f0 + 3)

        p.location = (end_pos[0] + jx * 1.3, end_pos[1] + jy * 1.3, end_pos[2])
        p.keyframe_insert(data_path="location", frame=f1)
        p.scale = (0.001, 0.001, 0.001)
        p.keyframe_insert(data_path="scale", frame=f1)
        objs.append(p)
    return objs


def apply_mode_highlight(focus_obj, frame_start: int, frame_end: int, color_hex: str = "#ffe033"):
    """[MODE: HIGHLIGHT] Glowing blinking yellow target ring around the key clue object."""
    if bpy is None:
        raise RuntimeError("apply_mode_highlight must run inside Blender.")

    m = mat_solid(f"MAT_HL_{focus_obj.name}", color_hex, unlit=True, emissive_hex=color_hex, emissive_strength=3.5)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=16, minor_segments=6,
        major_radius=0.58, minor_radius=0.032,
        location=(focus_obj.location.x, focus_obj.location.y, focus_obj.location.z + 0.06),
    )
    ring = bpy.context.active_object
    ring.name = f"HL_{focus_obj.name}"
    ring.data.materials.append(m)
    if hasattr(ring, "visible_shadow"):
        ring.visible_shadow = False

    ring.hide_render = True
    ring.keyframe_insert(data_path="hide_render", frame=max(0, frame_start - 1))
    for f in range(frame_start, frame_end, 4):
        ring.hide_render = ((f - frame_start) // 4) % 2 == 1
        ring.keyframe_insert(data_path="hide_render", frame=f)
    ring.hide_render = True
    ring.keyframe_insert(data_path="hide_render", frame=frame_end)
    return ring


def apply_mode_perception_fx(cam_obj, frame_start: int, frame_end: int, fov_punch_mm: float = 26.0, shake: float = 0.06) -> None:
    """[MODE: PERCEPTION_FX] Tension FOV punch + subtle deterministic camera shake."""
    if bpy is None:
        return
    base_lens = cam_obj.data.lens
    cam_obj.data.lens = base_lens
    cam_obj.data.keyframe_insert(data_path="lens", frame=max(0, frame_start - 1))
    cam_obj.data.lens = fov_punch_mm
    cam_obj.data.keyframe_insert(data_path="lens", frame=frame_start + 5)
    cam_obj.data.lens = base_lens
    cam_obj.data.keyframe_insert(data_path="lens", frame=frame_end)
    if shake > 0:
        bx, by, bz = tuple(cam_obj.location)
        for f in range(frame_start, frame_end, 2):
            cam_obj.location = (bx + math.sin(f * 1.9) * shake, by, bz + math.cos(f * 2.3) * shake * 0.6)
            cam_obj.keyframe_insert(data_path="location", frame=f)


def apply_mode_timelapse(sun_obj, frame_start: int, frame_end: int, start_deg: float = 78.0, end_deg: float = -65.0) -> None:
    """[MODE: TIMELAPSE] Animate sun elevation arc across world (no HUD clocks drawn on screen)."""
    if bpy is None or sun_obj is None:
        return
    rot = list(sun_obj.rotation_euler)
    sun_obj.rotation_euler = (math.radians(start_deg), rot[1], rot[2])
    sun_obj.keyframe_insert(data_path="rotation_euler", frame=frame_start)
    sun_obj.rotation_euler = (math.radians(end_deg), rot[1], rot[2])
    sun_obj.keyframe_insert(data_path="rotation_euler", frame=frame_end)


def apply_mode_motion_blur(enable: bool = True, shutter: float = 0.45) -> None:
    """[MODE: MOTION_BLUR] Enable Cycles real camera motion blur for whip pans / impacts."""
    if bpy is None:
        return
    bpy.context.scene.render.use_motion_blur = enable
    bpy.context.scene.render.motion_blur_shutter = shutter
