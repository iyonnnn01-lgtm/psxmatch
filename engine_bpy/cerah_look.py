"""cerah_look.py — tampilan "3D cerah" untuk video penjelasan (docs/gaya-3d-cerah.md).

Matahari hangat + bayangan jelas, langit gradasi berawan, kabut jarak, warna jenuh (view Standard).
Semua langsung di Cycles (tanpa compositor), jadi still QA dan render 20 chunk sama persis.

    look.setup(scene, "siang")                    # panggil di awal build_world
    m = look.mat("daun", "#4f9d2f", vary=0.25)    # material dengan variasi warna + kabut jarak
"""

import math

try:
    import bpy
    from mathutils import Vector
except ImportError:  # pragma: no cover
    bpy = None

from .compat import ensure_material_nodes, ensure_world_nodes

SKIES = {
    #            langit atas, cakrawala, warna matahari, kuat, warna bayangan, kuat, kabut, tinggi°, arah°, awan 0..1
    "siang":   ("#2b78d4", "#bfe2f8", "#fff0d2", 3.4, "#b9d4f5", 0.80, "#c3e0f4", 46.0, -38.0, 0.55),
    "sore":    ("#4a6fc0", "#f6c79a", "#ffd09a", 3.0, "#b7b3e0", 0.70, "#e9c3a6", 20.0, -55.0, 0.40),
    "mendung": ("#6f8299", "#b9c4cf", "#dfe6ee", 1.3, "#b8c4d4", 1.05, "#b4c0cb", 55.0, -30.0, 0.95),
    "malam":   ("#070d28", "#1b2a55", "#9db6ff", 0.6, "#3a4c86", 0.55, "#1a2850", 40.0, -35.0, 0.10),
}
_HAZE = {"color": (0.55, 0.74, 0.90), "near": 22.0, "far": 90.0, "amount": 0.75}


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def _node(nt, kind, **values):
    n = nt.nodes.new(kind)
    for k, v in values.items():
        setattr(n, k, v)
    return n


def _math(nt, op, a=None, b=None, clamp=False):
    n = _node(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        elif v is not None:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _mix_rgb(nt, fac, a, b):
    n = _node(nt, "ShaderNodeMix", data_type="RGBA")
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = (*v[:3], 1.0)
        else:
            nt.links.new(v, sock)
    return n.outputs[2]


def _noise(nt, vector, scale, detail=3.0, rough=0.55):
    n = _node(nt, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    if vector is not None:
        nt.links.new(vector, n.inputs["Vector"])
    return n.outputs["Fac"]


def _ramp(nt, fac, stops, interp="LINEAR"):
    n = _node(nt, "ShaderNodeValToRGB")
    ramp = n.color_ramp
    ramp.interpolation = interp
    while len(ramp.elements) < len(stops):
        ramp.elements.new(0.5)
    for el, (pos, col) in zip(ramp.elements, stops):
        el.position = pos
        el.color = (*col[:3], 1.0)
    nt.links.new(fac, n.inputs["Fac"])
    return n.outputs["Color"]


def _maprange(nt, value, a, b, c, d, smooth=False):
    n = _node(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
    nt.links.new(value, n.inputs["Value"])
    for name, v in (("From Min", a), ("From Max", b), ("To Min", c), ("To Max", d)):
        n.inputs[name].default_value = v
    return n.outputs["Result"]


def hazed(nt, shader_socket, amount_scale: float = 1.0):
    """Campur shader dengan warna kabut menurut jarak dari kamera."""
    if _HAZE["amount"] <= 0 or amount_scale <= 0:
        return shader_socket
    cam = _node(nt, "ShaderNodeCameraData")
    path = _node(nt, "ShaderNodeLightPath")
    fac = _maprange(nt, cam.outputs["View Distance"], _HAZE["near"], _HAZE["far"], 0.0, _HAZE["amount"] * amount_scale)
    fac = _math(nt, "MULTIPLY", fac, path.outputs["Is Camera Ray"])
    em = _node(nt, "ShaderNodeEmission")
    em.inputs["Color"].default_value = (*_HAZE["color"], 1.0)
    mix = _node(nt, "ShaderNodeMixShader")
    nt.links.new(fac, mix.inputs[0])
    nt.links.new(shader_socket, mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    return mix.outputs[0]


def mat(name: str, hexa: str, *, rough: float = 0.65, vary: float = 0.10, vary_scale: float = 1.6, bump: float = 0.0,
        bump_scale: float = 18.0, metal: float = 0.0, spec: float = 0.3, emit: float = 0.0, haze: float = 1.0,
        backface: bool = False):
    """Material polos bertekstur halus. `vary` = bercak terang-gelap (posisi dunia), `bump` = kekasaran permukaan."""
    key = f"C_{name}_{hexa.lstrip('#')}"
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    m = bpy.data.materials.new(key)
    nt = ensure_material_nodes(m)
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputMaterial")
    bsdf = _node(nt, "ShaderNodeBsdfPrincipled")
    base = lin(hexa)
    geo = _node(nt, "ShaderNodeNewGeometry")
    color = None
    if vary > 0:
        n = _noise(nt, geo.outputs["Position"], vary_scale, 3.0)
        f = _maprange(nt, n, 0.32, 0.68, 0.0, 1.0)
        dark = tuple(c * (1.0 - vary) for c in base)
        light = tuple(min(1.0, c * (1.0 + vary * 1.2) + vary * 0.015) for c in base)
        color = _mix_rgb(nt, f, dark, light)
        nt.links.new(color, bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if emit > 0:
        if color is not None:
            nt.links.new(color, bsdf.inputs["Emission Color"])
        else:
            bsdf.inputs["Emission Color"].default_value = (*base, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    if bump > 0:
        h = _noise(nt, geo.outputs["Position"], bump_scale, 4.0)
        b = _node(nt, "ShaderNodeBump")
        b.inputs["Strength"].default_value = bump
        b.inputs["Distance"].default_value = 0.05
        nt.links.new(h, b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(hazed(nt, bsdf.outputs[0], haze), out.inputs["Surface"])
    m.use_backface_culling = backface
    return m


def glow(name: str, hexa: str, strength: float = 1.0):
    """Warna menyala (panah, garis sorot, tetes)."""
    key = f"G_{name}_{hexa.lstrip('#')}_{strength:g}"
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    m = bpy.data.materials.new(key)
    nt = ensure_material_nodes(m)
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputMaterial")
    em = _node(nt, "ShaderNodeEmission")
    em.inputs["Color"].default_value = (*lin(hexa), 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def _world(sky):
    top, hor, _, _, amb, amb_s, _, _, _, cover = sky
    w = bpy.data.worlds.new("cerah_sky")
    bpy.context.scene.world = w
    nt = ensure_world_nodes(w)
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputWorld")
    tc = _node(nt, "ShaderNodeTexCoord")
    sep = _node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    z = sep.outputs["Z"]
    grad = _mix_rgb(nt, _maprange(nt, z, 0.0, 0.42, 0.0, 1.0, smooth=True), lin(hor), lin(top))
    mapping = _node(nt, "ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 1.0, 3.2)
    nt.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
    puff = _noise(nt, mapping.outputs["Vector"], 2.6, 7.0, 0.62)
    lo = 0.70 - 0.24 * cover
    cloud = _maprange(nt, puff, lo, lo + 0.13, 0.0, 1.0, smooth=True)
    cloud = _math(nt, "MULTIPLY", cloud, _maprange(nt, z, 0.01, 0.10, 0.0, 1.0))
    white = tuple(min(1.0, a * 0.25 + 0.78) for a in lin(hor))
    seen = _mix_rgb(nt, cloud, grad, white)
    bg_cam = _node(nt, "ShaderNodeBackground")
    nt.links.new(seen, bg_cam.inputs["Color"])
    bg_amb = _node(nt, "ShaderNodeBackground")
    bg_amb.inputs["Color"].default_value = (*lin(amb), 1.0)
    bg_amb.inputs["Strength"].default_value = amb_s
    path = _node(nt, "ShaderNodeLightPath")
    mix = _node(nt, "ShaderNodeMixShader")
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(bg_amb.outputs[0], mix.inputs[1])
    nt.links.new(bg_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return w


def setup(scene, sky: str = "siang", *, haze_near: float = 22.0, haze_far: float = 90.0, haze_amount: float = 0.75):
    """Atur view, langit, matahari, dan kabut. Panggil SEBELUM membuat material."""
    spec = SKIES[sky]
    _, _, sun_hex, sun_s, _, _, haze_hex, elev, azim, _ = spec
    _HAZE.update(color=lin(haze_hex), near=haze_near, far=haze_far, amount=haze_amount)
    vs = scene.view_settings
    vs.view_transform = "Standard"
    vs.exposure = 0.0
    vs.gamma = 1.0
    scene.render.film_transparent = False
    cy = scene.cycles
    cy.max_bounces = 4
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 2
    cy.transmission_bounces = 4
    cy.transparent_max_bounces = 16
    scene.render.use_persistent_data = True      # animasi: BVH dipakai ulang antar frame
    cy.sample_clamp_indirect = 4.0
    _world(spec)
    light = bpy.data.lights.new("matahari", "SUN")
    light.energy = sun_s
    light.color = lin(sun_hex)
    light.angle = math.radians(1.2)
    sun = bpy.data.objects.new("matahari", light)
    # azim: 0 = dari arah kamera (-Y), negatif = dari kiri
    sun.rotation_euler = (math.radians(90.0 - elev), 0.0, math.radians(azim))
    scene.collection.objects.link(sun)
    scene["cerah"] = sky
    return sun
