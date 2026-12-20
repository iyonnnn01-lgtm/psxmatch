"""13 Pustaka PSX Moods + Fake Volumetric Lighting (Zero Raymarch Overhead!).

Recreates the Hybrid Early-2000s / Indie 3D volumetric atmosphere fast on Cycles CPU:
- Stretched bilinear stormy/sunset cloud World skybox + horizon glow
- `spawn_light_cone()`: Additive Fresnel-edge gradient light shaft (helicopters, cameras, windows)
- `spawn_glow_halo()`: Radial additive aura sprite (candles, glowing paperclips, sirens, envelope cracks)
- `spawn_interior_light()`: Local PointLight falloff + bulb halo + optional cone for dark interiors
"""

import math
from typing import Dict, Any, Tuple

try:
    import bpy
except ImportError:
    bpy = None

from .compat import ensure_material_nodes, ensure_world_nodes
from .materials_hybrid import hex_to_rgb


PSX_MOODS: Dict[str, Dict[str, Any]] = {
    "suburb_noon":      {"sky_top": "#4f88d6", "sky_horizon": "#b9d7f5", "cloud": "#eef4fc", "sun_col": "#fff4d2", "sun_e": 3.4, "sun_deg": (38, 12, 35),  "world_e": 0.92, "vol_density": 0.0},
    "stormy_dusk":      {"sky_top": "#162038", "sky_horizon": "#455372", "cloud": "#667494", "sun_col": "#b8d0f2", "sun_e": 2.2, "sun_deg": (62, 10, -50), "world_e": 0.62, "vol_density": 0.004},
    "neon_alley":       {"sky_top": "#090c1c", "sky_horizon": "#1f183d", "cloud": "#342460", "sun_col": "#66e8ff", "sun_e": 2.6, "sun_deg": (54, -12, 120),"world_e": 0.42, "vol_density": 0.006},
    "desert_heat":      {"sky_top": "#3d78b8", "sky_horizon": "#ebd09c", "cloud": "#f7ebd2", "sun_col": "#ffd88a", "sun_e": 4.2, "sun_deg": (32, 14, 60),  "world_e": 0.90, "vol_density": 0.002},
    "foggy_harbor":     {"sky_top": "#4e6775", "sky_horizon": "#9eb3bd", "cloud": "#c2d0d8", "sun_col": "#ffe3c2", "sun_e": 2.3, "sun_deg": (70, 8, -72),  "world_e": 0.78, "vol_density": 0.008},
    "fluorescent_lab":  {"sky_top": "#c8d6dc", "sky_horizon": "#e4edf0", "cloud": "#f2f7f8", "sun_col": "#f2fffd", "sun_e": 2.4, "sun_deg": (20, 8, 15),   "world_e": 0.85, "vol_density": 0.0},
    "misty_jungle":     {"sky_top": "#2b6350", "sky_horizon": "#8ab396", "cloud": "#bad4be", "sun_col": "#fff0b8", "sun_e": 3.1, "sun_deg": (42, 10, 45),  "world_e": 0.80, "vol_density": 0.006},
    "industrial_amber": {"sky_top": "#2a201e", "sky_horizon": "#9e5a2b", "cloud": "#c98142", "sun_col": "#ff9d47", "sun_e": 3.6, "sun_deg": (66, 12, -40), "world_e": 0.58, "vol_density": 0.005},
    "snowy_pine":       {"sky_top": "#708da9", "sky_horizon": "#d6e2ed", "cloud": "#eef4fa", "sun_col": "#eef6ff", "sun_e": 2.6, "sun_deg": (54, 10, 28),  "world_e": 0.90, "vol_density": 0.004},
    "golden_arcade":    {"sky_top": "#4c3163", "sky_horizon": "#eb8046", "cloud": "#ffb874", "sun_col": "#ffb85c", "sun_e": 4.0, "sun_deg": (74, 8, -68),  "world_e": 0.76, "vol_density": 0.004},
    "concrete_subway":  {"sky_top": "#161c20", "sky_horizon": "#303a40", "cloud": "#404b50", "sun_col": "#d4f0cf", "sun_e": 1.8, "sun_deg": (18, 5, 10),   "world_e": 0.38, "vol_density": 0.005},
    "midnight_highway": {"sky_top": "#070b17", "sky_horizon": "#1b2b48", "cloud": "#293c5e", "sun_col": "#ffe09e", "sun_e": 2.4, "sun_deg": (66, -10, 145),"world_e": 0.36, "vol_density": 0.006},
    "underwater_teal":  {"sky_top": "#083645", "sky_horizon": "#186f82", "cloud": "#2695a8", "sun_col": "#8ef2ff", "sun_e": 3.0, "sun_deg": (16, 8, 20),   "world_e": 0.56, "vol_density": 0.016},
}


def _clear_lights(prefix: str = "PSX_LIGHT_") -> None:
    for obj in list(bpy.data.objects):
        if obj.name.startswith(prefix):
            bpy.data.objects.remove(obj, do_unlink=True)


def apply_psx_mood(mood_key: str = "stormy_dusk", enable_world_haze: bool = False) -> dict:
    """Build bilinear stretched cloudy skybox World + crisp directional sun for the chosen mood."""
    if bpy is None:
        raise RuntimeError("apply_psx_mood must run inside Blender.")

    m = PSX_MOODS.get(mood_key, PSX_MOODS["stormy_dusk"])
    scene = bpy.context.scene
    _clear_lights()

    world = scene.world or bpy.data.worlds.new("PSXHybridWorld")
    scene.world = world
    nt = ensure_world_nodes(world)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = m["world_e"]

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")

    # Sky horizon -> zenith gradient
    sky_ramp = nt.nodes.new("ShaderNodeValToRGB")
    sky_ramp.color_ramp.elements[0].position = 0.02
    sky_ramp.color_ramp.elements[0].color = (*hex_to_rgb(m["sky_horizon"]), 1.0)
    sky_ramp.color_ramp.elements[1].position = 0.55
    sky_ramp.color_ramp.elements[1].color = (*hex_to_rgb(m["sky_top"]), 1.0)

    # Stretched bilinear Early-2000s clouds
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.0, 3.0, 9.0)  # squash clouds into horizontal banks (no vertical streaks)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.2
    noise.inputs["Detail"].default_value = 5.0
    noise.inputs["Roughness"].default_value = 0.62

    cloud_ramp = nt.nodes.new("ShaderNodeValToRGB")
    cloud_ramp.color_ramp.elements[0].position = 0.46
    cloud_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    cloud_ramp.color_ramp.elements[1].position = 0.82
    cloud_ramp.color_ramp.elements[1].color = (0.75, 0.75, 0.75, 1.0)

    mix_sky = nt.nodes.new("ShaderNodeMix")
    mix_sky.data_type = "RGBA"
    mix_sky.inputs["B"].default_value = (*hex_to_rgb(m["cloud"]), 1.0)

    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], sky_ramp.inputs["Fac"])
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], cloud_ramp.inputs["Fac"])
    nt.links.new(cloud_ramp.outputs["Color"], mix_sky.inputs["Factor"])
    nt.links.new(sky_ramp.outputs["Color"], mix_sky.inputs["A"])
    nt.links.new(mix_sky.outputs["Result"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Optional lightweight world fog haze (e.g. underwater_teal or foggy_harbor)
    if enable_world_haze and m["vol_density"] > 0.0:
        vol = nt.nodes.new("ShaderNodeVolumeScatter")
        vol.inputs["Color"].default_value = (*hex_to_rgb(m["sky_horizon"]), 1.0)
        vol.inputs["Density"].default_value = m["vol_density"]
        vol.inputs["Anisotropy"].default_value = 0.55
        nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    # 1. Key Sun Light (smooth 8-deg penumbra so human faces & clothes get soft clean shading)
    sun_data = bpy.data.lights.new("PSX_LIGHT_SUN_Data", type="SUN")
    sun_data.color = hex_to_rgb(m["sun_col"])
    sun_data.energy = m["sun_e"]
    sun_data.angle = math.radians(2.5)
    sun_obj = bpy.data.objects.new("PSX_LIGHT_SUN", sun_data)
    sun_obj.rotation_euler = tuple(math.radians(a) for a in m["sun_deg"])
    scene.collection.objects.link(sun_obj)

    # 2. Soft Overhead Sky Fill Area Light (keeps human facial anatomy clean without muddy black shadows)
    fill_data = bpy.data.lights.new("PSX_LIGHT_FILL_Data", type="AREA")
    fill_data.shape = "DISK"
    fill_data.size = 12.0
    fill_data.color = hex_to_rgb(m["sky_horizon"])
    fill_data.energy = 180.0 * m["world_e"]
    fill_obj = bpy.data.objects.new("PSX_LIGHT_FILL", fill_data)
    fill_obj.location = (-3.5, -5.5, 6.0)
    fill_obj.rotation_euler = (math.radians(48), math.radians(-18), math.radians(-24))
    scene.collection.objects.link(fill_obj)

    # 3. Crisp Rim / Backlight (carves real human shoulders & hair cleanly from cloudy PSX sky!)
    rim_data = bpy.data.lights.new("PSX_LIGHT_RIM_Data", type="AREA")
    rim_data.shape = "RECTANGLE"
    rim_data.size = 5.5
    rim_data.size_y = 2.4
    rim_data.color = hex_to_rgb(m["sun_col"])
    rim_data.energy = 120.0
    rim_obj = bpy.data.objects.new("PSX_LIGHT_RIM", rim_data)
    rim_obj.location = (2.8, 5.2, 3.8)
    rim_obj.rotation_euler = (math.radians(-125), math.radians(15), math.radians(22))
    scene.collection.objects.link(rim_obj)

    return {"mood": mood_key, "sun": sun_obj.name, "fill": fill_obj.name, "rim": rim_obj.name, "haze": enable_world_haze}


def spawn_light_cone(
    name: str = "VolCone",
    location: Tuple[float, float, float] = (0.0, 0.0, 6.0),
    rotation_deg: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    color_hex: str = "#ffe7a8",
    radius_top: float = 0.15,
    radius_bottom: float = 2.4,
    length: float = 7.5,
    strength: float = 1.6,
):
    """Fake Volumetric Light Shaft Cone (Additive Fresnel + vertical gradient fade, zero raymarch cost)."""
    if bpy is None:
        raise RuntimeError("spawn_light_cone must run inside Blender.")

    bpy.ops.mesh.primitive_cone_add(
        vertices=24,
        radius1=radius_bottom,
        radius2=radius_top,
        depth=length,
        end_fill_type="NOTHING",
        location=(0, 0, -length / 2.0),
    )
    cone = bpy.context.active_object
    cone.name = name
    # Bake offset so object origin sits cleanly at the light source tip
    bpy.ops.object.transform_apply(location=True)
    cone.location = location
    cone.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    if hasattr(cone, "visible_shadow"):
        cone.visible_shadow = False

    mat = bpy.data.materials.new(name=f"MAT_CONE_{name}")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*hex_to_rgb(color_hex), 1.0)
    em.inputs["Strength"].default_value = strength

    add_sh = nt.nodes.new("ShaderNodeAddShader")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")

    # Edge Fresnel softness * vertical Z gradient
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.45
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    pow_e = nt.nodes.new("ShaderNodeMath")
    pow_e.operation = "POWER"
    pow_e.inputs[1].default_value = 2.2

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    grad_ramp = nt.nodes.new("ShaderNodeValToRGB")
    grad_ramp.color_ramp.elements[0].position = 0.0
    grad_ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    grad_ramp.color_ramp.elements[1].position = 0.92
    grad_ramp.color_ramp.elements[1].color = (0.38, 0.38, 0.38, 1.0)

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"

    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])
    nt.links.new(inv_f.outputs["Value"], pow_e.inputs[0])
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], grad_ramp.inputs["Fac"])
    nt.links.new(pow_e.outputs["Value"], mul.inputs[0])
    nt.links.new(grad_ramp.outputs["Color"], mul.inputs[1])

    nt.links.new(mul.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(em.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(trans.outputs["BSDF"], add_sh.inputs[0])
    nt.links.new(mix_sh.outputs["Shader"], add_sh.inputs[1])
    nt.links.new(add_sh.outputs["Shader"], out.inputs["Surface"])

    cone.data.materials.append(mat)
    return cone


def spawn_glow_halo(
    name: str = "GlowHalo",
    location: Tuple[float, float, float] = (0.0, 0.0, 1.0),
    color_hex: str = "#ff9d3b",
    size: float = 1.2,
    strength: float = 2.4,
    camera_obj=None,
):
    """Localized additive radial glow sprite (candles, paperclip X-Ray, sirens, glowing envelope cracks)."""
    if bpy is None:
        raise RuntimeError("spawn_glow_halo must run inside Blender.")

    bpy.ops.mesh.primitive_plane_add(size=size, location=location)
    plane = bpy.context.active_object
    plane.name = name
    if hasattr(plane, "visible_shadow"):
        plane.visible_shadow = False

    if camera_obj is not None:
        trk = plane.constraints.new(type="TRACK_TO")
        trk.target = camera_obj
        trk.track_axis = "TRACK_Z"
        trk.up_axis = "UP_Y"

    mat = bpy.data.materials.new(name=f"MAT_HALO_{name}")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*hex_to_rgb(color_hex), 1.0)
    em.inputs["Strength"].default_value = strength

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-1.0, -1.0, 0.0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 1.0)
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], mix_sh.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(em.outputs["Emission"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    plane.data.materials.append(mat)
    return plane


def spawn_interior_light(
    name: str = "InteriorPool",
    location: Tuple[float, float, float] = (0.0, 0.0, 3.0),
    color_hex: str = "#ffd494",
    energy: float = 160.0,
    radius: float = 0.4,
    with_cone: bool = False,
    cone_length: float = 4.2,
    camera_obj=None,
):
    """Dramatic dark-interior lighting pool (PointLight falloff + radial bulb halo + optional fake volumetric cone)."""
    if bpy is None:
        raise RuntimeError("spawn_interior_light must run inside Blender.")

    ldata = bpy.data.lights.new(f"PSX_LIGHT_{name}_Data", type="POINT")
    ldata.color = hex_to_rgb(color_hex)
    ldata.energy = energy
    ldata.shadow_soft_size = radius
    lobj = bpy.data.objects.new(f"PSX_LIGHT_{name}", ldata)
    lobj.location = location
    bpy.context.scene.collection.objects.link(lobj)

    halo = spawn_glow_halo(f"{name}_Halo", location=location, color_hex=color_hex, size=0.95, strength=2.2, camera_obj=camera_obj)
    cone = None
    if with_cone:
        cone = spawn_light_cone(f"{name}_Cone", location=location, color_hex=color_hex, length=cone_length, radius_bottom=1.8, strength=1.2)
    return {"light": lobj, "halo": halo, "cone": cone}
