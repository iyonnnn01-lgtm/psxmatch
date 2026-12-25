"""Prop prosedural untuk video penjelasan sejarah/teknik (psxmatch v35): pasir, batu kapur, piramida bertingkat,
tanjakan, kereta luncur + tali + penggulung kayu. Semua material prosedural (tanpa GLB low-poly), satu gaya dengan
`world_realism.py`. Lihat docs/explainer.md."""

import math
from typing import Optional, Sequence, Tuple

try:
    import bpy
except ImportError:  # pragma: no cover
    bpy = None

from .compat import ensure_material_nodes
from .explainer_kit import hex_rgb


def _proc_material(name: str, c_a: str, c_b: str, scale: float = 6.0, rough: float = 0.92, bump: float = 0.35,
                   brick: bool = False, mortar_hex: str = "#6e6250"):
    mat = bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*hex_rgb(c_a), 1.0)
    ramp.color_ramp.elements[1].color = (*hex_rgb(c_b), 1.0)
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    color_out = ramp.outputs["Color"]
    height_out = noise.outputs["Fac"]
    if brick:
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Mortar Size"].default_value = 0.02
        br.inputs["Brick Width"].default_value = 1.0
        br.inputs["Row Height"].default_value = 0.5
        br.inputs["Color1"].default_value = (1, 1, 1, 1)
        br.inputs["Color2"].default_value = (0.92, 0.92, 0.92, 1)
        br.inputs["Mortar"].default_value = (*hex_rgb(mortar_hex), 1.0)
        nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        nt.links.new(ramp.outputs["Color"], mx.inputs["A"])
        nt.links.new(br.outputs["Color"], mx.inputs["B"])
        color_out = mx.outputs["Result"]
        height_out = br.outputs["Fac"]
    nt.links.new(color_out, bsdf.inputs["Base Color"])
    bump_n = nt.nodes.new("ShaderNodeBump")
    bump_n.inputs["Strength"].default_value = bump
    bump_n.inputs["Distance"].default_value = 0.05
    nt.links.new(height_out, bump_n.inputs["Height"])
    nt.links.new(bump_n.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = rough
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def limestone_material(brick: bool = True):
    nm = "MAT_Limestone_brick" if brick else "MAT_Limestone"
    return bpy.data.materials.get(nm) or _proc_material(nm, "#cdb98f", "#e6d7ae", scale=5.0, brick=brick)


def build_sand_ground(name: str = "SAND", center: Tuple[float, float] = (0.0, 0.0), size: Tuple[float, float] = (80.0, 60.0),
                      z: float = -0.03):
    """Tanah pasir datar (z=-0.03, lihat aturan ground di lessons-learned) dengan butiran noise."""
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(center[0], center[1], z))
    g = bpy.context.active_object
    g.name = name
    g.scale = (size[0], size[1], 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # koordinat tekstur dalam meter
    g.data.materials.append(_proc_material(f"MAT_{name}", "#c9a96b", "#e2c78a", scale=2.2, rough=1.0, bump=0.25))
    return g


def spawn_stone_block(name: str, size_xyz: Tuple[float, float, float], location: Sequence[float], rot_z_deg: float = 0.0,
                      bevel: float = 0.025):
    """Balok batu kapur. `location` = titik tengah alas (z = permukaan di bawahnya)."""
    x, y, z = float(location[0]), float(location[1]), float(location[2])
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z + size_xyz[2] / 2.0))
    o = bpy.context.active_object
    o.name = name
    o.scale = size_xyz
    o.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    bpy.ops.object.transform_apply(scale=True)
    mod = o.modifiers.new("Bevel", "BEVEL")
    mod.width = bevel
    mod.segments = 2
    o.data.materials.append(limestone_material(brick=False))
    return o


def build_stepped_pyramid(name: str, center: Tuple[float, float], base: float = 12.0, layers: int = 6,
                          layer_h: float = 0.9, built_layers: Optional[int] = None):
    """Piramida bertingkat: tiap lapis kotak dengan jahitan balok (Brick). Mengembalikan daftar objek lapis."""
    built = layers if built_layers is None else built_layers
    out = []
    step = base / (2.0 * layers)
    for i in range(built):
        s = base - 2.0 * step * i
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center[0], center[1], layer_h * i + layer_h / 2.0))
        o = bpy.context.active_object
        o.name = f"{name}_L{i}"
        o.scale = (s, s, layer_h)
        bpy.ops.object.transform_apply(scale=True)
        o.data.materials.append(limestone_material(brick=True))
        out.append(o)
    return out


def build_ramp(name: str, start_xy: Tuple[float, float], end_xy: Tuple[float, float], width: float, height: float):
    """Tanjakan lurus dari tanah (start) sampai `height` di end, dengan dinding samping. Material bata lumpur."""
    dx, dy = end_xy[0] - start_xy[0], end_xy[1] - start_xy[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy * width / 2.0, ux * width / 2.0
    a0 = (start_xy[0] - nx, start_xy[1] - ny, 0.0)
    a1 = (start_xy[0] + nx, start_xy[1] + ny, 0.0)
    b0 = (end_xy[0] - nx, end_xy[1] - ny, 0.0)
    b1 = (end_xy[0] + nx, end_xy[1] + ny, 0.0)
    t0 = (b0[0], b0[1], height)
    t1 = (b1[0], b1[1], height)
    verts = [a0, a1, b1, b0, t0, t1]
    faces = [(0, 1, 2, 3), (0, 3, 4), (1, 5, 2), (3, 2, 5, 4), (0, 1, 5, 4)]
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(_proc_material(f"MAT_{name}", "#a98b5e", "#c4a676", scale=3.0, rough=0.95, bump=0.45))
    return o


def spawn_rope(name: str, p0: Sequence[float], p1: Sequence[float], radius: float = 0.022):
    """Tali lurus antara dua titik."""
    from mathutils import Vector
    a, b = Vector(p0), Vector(p1)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=d.length, location=(a + b) / 2.0)
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    mat = bpy.data.materials.get("MAT_Rope") or _proc_material("MAT_Rope", "#8a6f45", "#b49864", scale=40.0, bump=0.6)
    o.data.materials.append(mat)
    return o


def spawn_log_roller(name: str, location: Sequence[float], length: float = 1.5, radius: float = 0.11, yaw_deg: float = 0.0):
    x, y, z = float(location[0]), float(location[1]), float(location[2])
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=length, location=(x, y, z + radius))
    o = bpy.context.active_object
    o.name = name
    o.rotation_euler = (math.radians(90.0), 0.0, math.radians(yaw_deg))
    mat = bpy.data.materials.get("MAT_Wood") or _proc_material("MAT_Wood", "#6b4a2b", "#8e6a43", scale=14.0, bump=0.5)
    o.data.materials.append(mat)
    return o


def spawn_sled_with_block(name: str, location: Sequence[float], yaw_deg: float = 0.0,
                          block_size: Tuple[float, float, float] = (1.5, 1.0, 0.9)):
    """Kereta luncur kayu membawa satu balok. Mengembalikan empty akar (animasikan lokasinya) dan balok."""
    x, y, z = float(location[0]), float(location[1]), float(location[2])
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (x, y, z)
    root.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    wood = bpy.data.materials.get("MAT_Wood") or _proc_material("MAT_Wood", "#6b4a2b", "#8e6a43", scale=14.0, bump=0.5)
    parts = []
    for i, off in enumerate((-0.42, 0.42)):   # dua pelari melengkung (disederhanakan lurus)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, off, 0.07))
        r = bpy.context.active_object
        r.name = f"{name}_runner{i}"
        r.scale = (block_size[0] + 0.4, 0.10, 0.14)
        r.data.materials.append(wood)
        parts.append(r)
    for i, xo in enumerate((-0.55, 0.0, 0.55)):  # palang melintang
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(xo, 0.0, 0.17))
        c = bpy.context.active_object
        c.name = f"{name}_cross{i}"
        c.scale = (0.12, 1.05, 0.06)
        c.data.materials.append(wood)
        parts.append(c)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.2 + block_size[2] / 2.0))
    blk = bpy.context.active_object
    blk.name = f"{name}_block"
    blk.scale = block_size
    mod = blk.modifiers.new("Bevel", "BEVEL")
    mod.width = 0.025
    mod.segments = 2
    blk.data.materials.append(limestone_material(brick=False))
    parts.append(blk)
    for p in parts:
        p.parent = root
    return root, blk


def build_wet_strip(name: str, x0: float, x1: float, y: float, width: float, f0: int, f1: int, z: float = 0.02,
                    segments: int = 40):
    """Jalur pasir basah (lebih gelap) yang tergambar bertahap dari x0 ke x1 antara frame f0..f1 (modifier Build)."""
    verts, faces = [], []
    dx = (x1 - x0) / float(segments)
    for i in range(segments):
        xa, xb = x0 + dx * i, x0 + dx * (i + 1)
        j = len(verts)
        verts += [(xa, y - width / 2.0, z), (xb, y - width / 2.0, z), (xb, y + width / 2.0, z), (xa, y + width / 2.0, z)]
        faces.append((j, j + 1, j + 2, j + 3) if dx > 0 else (j + 3, j + 2, j + 1, j))
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(_proc_material(f"MAT_{name}", "#7d6238", "#957647", scale=3.0, rough=0.55, bump=0.2))
    mod = o.modifiers.new("Build", "BUILD")
    mod.frame_start = f0
    mod.frame_duration = max(1, f1 - f0)
    mod.use_random_order = False
    o.hide_render = True
    o.keyframe_insert(data_path="hide_render", frame=max(0, f0 - 1))
    o.hide_render = False
    o.keyframe_insert(data_path="hide_render", frame=f0)
    return o
