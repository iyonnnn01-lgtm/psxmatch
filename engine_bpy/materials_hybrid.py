"""3-Tier Hybrid Texture & Material System (Early-2000s / Indie 3D) + Safe MPFB2/GLB Converter.

Tier 1 (`mat_photo_bilinear`): LinearFilter 128-256px soft low-res photo textures
  -> dirt, wood planks, brick, soil strata, carpet, conveyor metal, skybox clouds, Hero skin.
Tier 2 (`mat_solid`): Clean untextured matte solid colors
  -> Hero/NPC clothes, vehicles, buildings, comedic props, glowing windows.
Tier 3 (`mat_pixel_closest`): Closest (NearestFilter) 16-64px sharp pixel art
  -> LED signs, dollar bills, WANTED posters, envelopes/stamps, alpha-card grass.
"""

import math
from pathlib import Path
from typing import Tuple, Optional

try:
    import bpy
except ImportError:
    bpy = None

from .compat import ensure_material_nodes, set_shade_smooth


def hex_to_rgb(hex_str: str) -> Tuple[float, float, float]:
    h = hex_str.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    # sRGB to linear approximation for Blender shader inputs
    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (to_lin(r), to_lin(g), to_lin(b))


def _seeded_rand(seed: int):
    s = (seed & 0x7FFFFFFF) or 1999
    def nxt() -> float:
        nonlocal s
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        return s / 0x7FFFFFFF
    return nxt


def _build_procedural_image(name: str, style: str, base_hex: str, size: int = 128, seed: int = 1999):
    """Create a deterministic packed RGBA image inside Blender (no external files required)."""
    existing = bpy.data.images.get(name)
    if existing is not None:
        return existing

    h = base_hex.lstrip("#")
    br, bg, bb = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0
    rnd = _seeded_rand(seed)

    img = bpy.data.images.new(name, width=size, height=size, alpha=True)
    px = [0.0] * (size * size * 4)

    for y in range(size):
        for x in range(size):
            r, g, b, a = br, bg, bb, 1.0
            n = (rnd() - 0.5) * 0.14
            if style == "wood":
                plank_h = max(8, size // 8)
                row = y // plank_h
                joint = ((x + row * 97) % (size // 2)) < 2          # staggered end joints
                tone = ((row * 37) % 11) / 11.0 * 0.07 - 0.035      # per-plank colour variation
                grain = math.sin(y * 2.3 + math.sin(x * 0.035 + row) * 1.4) * 0.028 + n * 0.25
                seam = -0.20 if (y % plank_h in (0, 1)) or joint else 0.0
                r, g, b = br + tone + grain + seam, bg + tone * 0.9 + grain + seam, bb + tone * 0.7 + grain * 0.8 + seam
            elif style == "brick":
                row_h = max(8, size // 8)
                col_w = max(16, size // 4)
                row = y // row_h
                off = (col_w // 2) if (row % 2 == 1) else 0
                mortar = (y % row_h == 0) or (((x + off) % col_w) == 0)
                if mortar:
                    r, g, b = br * 0.45, bg * 0.45, bb * 0.45
                else:
                    r, g, b = br + n * 0.8, bg + n * 0.7, bb + n * 0.6
            elif style == "strata":
                band = math.sin(y * 0.18 + math.sin(x * 0.12) * 0.8) * 0.12
                depth_fade = 0.72 + 0.28 * (y / float(size))
                r, g, b = (br + band + n) * depth_fade, (bg + band + n) * depth_fade, (bb + band + n) * depth_fade
            elif style == "tile":
                step = max(8, size // 4)
                line = (x % step == 0) or (y % step == 0)
                k = 0.75 if line else 1.0
                r, g, b = (br + n * 0.4) * k, (bg + n * 0.4) * k, (bb + n * 0.4) * k
            elif style == "metal":
                streak = math.sin(x * 0.35) * 0.05 + n * 0.7
                rivet = -0.2 if (x % 32 in (2, 3) and y % 32 in (2, 3)) else 0.0
                r, g, b = br + streak + rivet, bg + streak + rivet, bb + streak + rivet
            else:
                # dirt / grass / concrete / carpet
                patch = math.sin(x * 0.14) * math.cos(y * 0.14) * 0.07
                r, g, b = br + patch + n, bg + patch + n, bb + patch + n

            idx = (y * size + x) * 4
            px[idx + 0] = min(1.0, max(0.0, r))
            px[idx + 1] = min(1.0, max(0.0, g))
            px[idx + 2] = min(1.0, max(0.0, b))
            px[idx + 3] = a

    img.pixels.foreach_set(px)
    img.pack()
    return img


def mat_solid(
    name: str,
    color_hex: str = "#e8c41c",
    roughness: float = 0.80,
    emissive_hex: Optional[str] = None,
    emissive_strength: float = 0.0,
    unlit: bool = False,
    rim_sheen: float = 0.08,
):
    """Tier 2: Clean untextured matte solid color (Hero/NPC clothes, vehicles, buildings, props)."""
    if bpy is None:
        raise RuntimeError("mat_solid must run inside Blender.")

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    if unlit:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*hex_to_rgb(emissive_hex or color_hex), 1.0)
        em.inputs["Strength"].default_value = emissive_strength if emissive_strength > 0 else 1.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return mat

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*hex_to_rgb(color_hex), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.22
    if roughness >= 0.6:
        # Fabric/matte realism: soft sheen + microscopic weave bump
        if "Sheen Weight" in bsdf.inputs:
            bsdf.inputs["Sheen Weight"].default_value = 0.35
            bsdf.inputs["Sheen Roughness"].default_value = 0.45
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 420.0
        noise.inputs["Detail"].default_value = 3.0
        tcw = nt.nodes.new("ShaderNodeTexCoord")
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = 0.12
        bmp.inputs["Distance"].default_value = 0.002
        nt.links.new(tcw.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    if emissive_hex and emissive_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*hex_to_rgb(emissive_hex), 1.0)
        bsdf.inputs["Emission Strength"].default_value = emissive_strength

    if rim_sheen > 0.0:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.28
        mix_col = nt.nodes.new("ShaderNodeMix")
        mix_col.data_type = "RGBA"
        base_lin = hex_to_rgb(color_hex)
        rim_lin = tuple(min(1.0, c * 1.28 + 0.04) for c in base_lin)
        mix_col.inputs["A"].default_value = (*base_lin, 1.0)
        mix_col.inputs["B"].default_value = (*rim_lin, 1.0)
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = rim_sheen
        nt.links.new(lw.outputs["Fresnel"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix_col.inputs["Factor"])
        nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def mat_photo_bilinear(
    name: str,
    style: str = "dirt",
    base_hex: str = "#6b5039",
    size: int = 512,
    tile: Tuple[float, float] = (2.0, 2.0),
    roughness: Optional[float] = None,
    subtle_bump: Optional[float] = None,
    seed: int = 1999,
    image_path: Optional[str] = None,
):
    """Tier 1: Soft low-res Linear-filtered photo texture (dirt, wood, brick, strata, conveyor, sky, skin)."""
    if bpy is None:
        raise RuntimeError("mat_photo_bilinear must run inside Blender.")

    if roughness is None:
        roughness = {"wood": 0.48, "tile": 0.34, "metal": 0.42, "brick": 0.86, "strata": 0.9}.get(style, 0.8)
    if subtle_bump is None:
        subtle_bump = {"wood": 0.30, "tile": 0.20, "metal": 0.25, "brick": 0.65, "strata": 0.5}.get(style, 0.35)
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.45 if roughness < 0.6 else 0.25

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (tile[0], tile[1], 1.0)

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.interpolation = "Cubic"  # smooth high-quality filtering (realistic surfaces)
    if image_path and Path(image_path).exists():
        tex.image = bpy.data.images.load(str(image_path), check_existing=True)
    else:
        tex.image = _build_procedural_image(f"TEX_T1_{name}", style, base_hex, size=size, seed=seed)

    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if subtle_bump > 0.0 and "Normal" in bsdf.inputs:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = subtle_bump
        bump.inputs["Distance"].default_value = 0.02
        nt.links.new(tex.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def mat_pixel_closest(
    name: str,
    image,
    unlit: bool = False,
    emissive_strength: float = 0.0,
    alpha_clip: bool = False,
):
    """Tier 3: Crisp Nearest-Neighbor (`Closest`) pixel-art material for LED signs, money, posters, grass cards."""
    if bpy is None:
        raise RuntimeError("mat_pixel_closest must run inside Blender.")

    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Closest"  # Tier 3 signature: crisp PS1 pixel art!

    if unlit and not alpha_clip:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Strength"].default_value = emissive_strength if emissive_strength > 0 else 1.15
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return mat

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.92
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.1
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emissive_strength > 0.0:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive_strength

    if alpha_clip:
        trans = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.5
        nt.links.new(tex.outputs["Alpha"], gt.inputs[0])
        nt.links.new(gt.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(trans.outputs["BSDF"], mix.inputs[1])
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def decimate_character_safe(mesh_obj, ratio: float = 0.25, protect_vertex_group: Optional[str] = None) -> None:
    """Safely decimate a high-poly MPFB2 / Mixamo mesh in Blender without crashing on Shape Keys.

    Removes blocking shape keys first (use jaw bone or texture mouth-swap for Hybrid facial animation),
    keeps Armature vertex weights intact, and optionally protects the face vertex group so Hero faces stay smooth.
    """
    if bpy is None or mesh_obj is None or mesh_obj.type != "MESH":
        return

    # 1. Remove shape keys cleanly so DECIMATE modifier_apply succeeds
    if mesh_obj.data.shape_keys is not None:
        mesh_obj.shape_key_clear()

    # 2. Add Decimate modifier ABOVE Armature so skinning weights remain valid
    mod = mesh_obj.modifiers.new(name="PSX_SafeDecimate", type="DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = max(0.05, min(1.0, ratio))
    mod.use_collapse_triangulate = True
    if protect_vertex_group and protect_vertex_group in mesh_obj.vertex_groups:
        mod.vertex_group = protect_vertex_group
        mod.invert_vertex_group = True

    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)
    # Move decimate to top of modifier stack before Armature
    try:
        bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
    except Exception:
        pass
    bpy.ops.object.modifier_apply(modifier=mod.name)


def _fallback_missing_texture(obj, nt, bsdf, colors: Optional[Tuple[str, str]]) -> None:
    """External texture file missing -> Cycles would paint the model magenta. Use a clean
    two-tone (body / trim by object height) or a neutral grey instead."""
    for lk in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(lk)
    if not colors:
        bsdf.inputs["Base Color"].default_value = (0.42, 0.44, 0.47, 1.0)
        return
    body, trim = colors
    zs = [c[2] for c in obj.bound_box]
    z0, h = min(zs), max(0.001, max(zs) - min(zs))
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = z0
    mr.inputs["From Max"].default_value = z0 + h
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*hex_to_rgb(trim), 1.0)
    ramp.color_ramp.elements[1].position = 0.30
    ramp.color_ramp.elements[1].color = (*hex_to_rgb(body), 1.0)
    e = ramp.color_ramp.elements.new(0.72)
    e.color = (*hex_to_rgb(trim), 1.0)
    nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])


def hybridize_imported_glb(
    filepath: str,
    name_prefix: str = "Prop",
    tier: str = "photo",
    target_height: Optional[float] = None,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    smooth_shading: Optional[bool] = None,
    decimate_ratio: Optional[float] = None,
    missing_tex_colors: Optional[Tuple[str, str]] = None,
) -> object:
    """Import any .glb (psx_assets.py, Poly Pizza, Quaternius, MPFB2, Mixamo) & unify into Hybrid 3-Tier style."""
    if bpy is None:
        raise RuntimeError("hybridize_imported_glb must run inside Blender.")

    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"GLB asset not found: {path}")

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    imported = [o for o in bpy.data.objects if o not in before]

    root = bpy.data.objects.new(f"{name_prefix}_Root", None)
    bpy.context.scene.collection.objects.link(root)

    meshes = []
    for obj in imported:
        if obj.parent is None:
            obj.parent = root
        if obj.type == "MESH":
            meshes.append(obj)
            if decimate_ratio is not None and 0.05 <= decimate_ratio < 0.99:
                decimate_character_safe(obj, ratio=decimate_ratio)
            if smooth_shading is not None:
                set_shade_smooth(obj, smooth_shading)
            else:
                set_shade_smooth(obj, tier == "photo")

            # Clean materials to Hybrid 3-Tier (strip heavy normal/roughness PBR maps)
            for slot in obj.material_slots:
                m = slot.material
                if m is None:
                    continue
                nt = ensure_material_nodes(m)
                bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                if bsdf is None:
                    continue
                # Satin paint-like finish instead of fully matte chalk
                bsdf.inputs["Roughness"].default_value = 0.55 if tier == "solid" else 0.80
                bsdf.inputs["Metallic"].default_value = 0.0
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.4
                # Unlink heavy PBR normal/roughness/metallic maps
                for sock_name in ("Normal", "Roughness", "Metallic"):
                    if sock_name in bsdf.inputs:
                        for lk in list(bsdf.inputs[sock_name].links):
                            nt.links.remove(lk)
                # Set image texture interpolation per tier
                for node in list(nt.nodes):
                    if node.type == "TEX_IMAGE":
                        # Keep the colour texture in every tier (unlinking it turned
                        # colormap-based CC0 models such as cars plain white).
                        node.interpolation = "Closest" if tier in ("pixel", "solid") else "Cubic"
                        img = node.image
                        missing = img is None or not (
                            img.packed_file or Path(bpy.path.abspath(img.filepath)).is_file()
                        )
                        if missing:
                            _fallback_missing_texture(obj, nt, bsdf, missing_tex_colors)

    bpy.context.view_layer.update()

    # Optional target_height normalization & ground pivot (z=0)
    if meshes:
        min_z = min((o.matrix_world @ bpy.mathutils.Vector(c)).z for o in meshes for c in o.bound_box) if hasattr(bpy, "mathutils") else None
        try:
            from mathutils import Vector
            pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
            z_lo = min(p.z for p in pts)
            z_hi = max(p.z for p in pts)
            h = max(0.001, z_hi - z_lo)
            sc = (target_height / h) if target_height else 1.0
            root.scale = (sc, sc, sc)
            root.location = (location[0], location[1], location[2] - z_lo * sc)
        except Exception:
            root.location = location
    else:
        root.location = location

    root.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg))
    return root


def hybridize_hf_prop(
    project_dir,
    name: str,
    target_height: Optional[float] = None,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    style: Optional[str] = None,
    max_tris: Optional[int] = 15000,
    tint_px: int = 24,
    animation: Optional[str] = None,
    anim_start: int = 1,
):
    """Muat prop luar (`tools/fetch_hf_assets.py` -> props/<name>.glb) ke gaya skill.

    style "skill" (default): ambil BENTUK saja, material diganti ke satin realistis skill, anggaran tri otomatis.
    style "photo": tekstur asli, Linear/Cubic. style "pixel": tekstur asli, Closest (hanya tekstur kecil).
    Gaya default dibaca dari props/ATTRIBUTION.json (`style`), bisa dioverride.
    animation: potongan nama action untuk aset beranimasi (mis. "walk"); None = biarkan seperti hasil impor.
    """
    import json

    from .asset_restyle import load_prop_skill

    props = Path(project_dir) / "props"
    glb = props / f"{name}.glb"
    if not glb.exists():
        raise FileNotFoundError(f"{glb} tidak ada — jalankan: python3 tools/fetch_hf_assets.py get <source> <id> --as {name}")
    if style is None:
        style = "skill"
        try:
            style = json.loads((props / "ATTRIBUTION.json").read_text(encoding="utf-8")).get(name, {}).get("style", "skill")
        except Exception:
            pass
    root = load_prop_skill(str(glb), name_prefix=name, style=style, target_height=target_height,
                           location=location, rotation_z_deg=rotation_z_deg, max_tris=max_tris, tint_px=tint_px)
    if animation:  # unit/fauna beranimasi: pilih action berdasarkan potongan nama ("walk", "gallop", ...) dan putar berulang
        from .asset_restyle import play_prop_animation

        play_prop_animation(root, animation, frame_start=anim_start)
    return root
