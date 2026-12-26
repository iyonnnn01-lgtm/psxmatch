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
        # baris bata mendatar pada sisi tegak: (x + y, z) alih-alih (x, y) yang membuat garis tegak
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        add = nt.nodes.new("ShaderNodeMath")
        add.operation = "ADD"
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["X"], add.inputs[0])
        nt.links.new(sep.outputs["Y"], add.inputs[1])
        nt.links.new(add.outputs["Value"], comb.inputs["X"])
        nt.links.new(sep.outputs["Z"], comb.inputs["Y"])
        nt.links.new(comb.outputs["Vector"], br.inputs["Vector"])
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
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # origin tetap di tengah balok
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
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # origin di tengah lapis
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


# ----------------------------------------------------------------------------------------------
# Properti "cerita bergambar": UFO, mobil, timbangan, palu, pahat, kendi, puncak emas, gundukan, retakan, panah
# ----------------------------------------------------------------------------------------------
def _solid(name: str, color_hex: str, rough: float = 0.6, metal: float = 0.0, emit: float = 0.0, alpha: float = 1.0):
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    col = (*hex_rgb(color_hex), 1.0)
    bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Alpha"].default_value = alpha
    if emit:
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = emit
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _empty(name: str, location=(0.0, 0.0, 0.0)):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = location
    return e


def _part(name: str, kind: str, loc, scale, mat, parent=None, rot=(0.0, 0.0, 0.0), bevel: float = 0.0):
    if kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=1.0)
    elif kind == "ball":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.5)
    else:  # silinder
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.5, depth=1.0)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.location = loc
    o.rotation_euler = rot
    if bevel:
        mod = o.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def spawn_ufo(name: str, location=(0.0, 0.0, 5.0), radius: float = 1.2):
    """Piring terbang kartun. Mengembalikan (akar, sorot). Sorot adalah anak akar (atur hide_render sendiri)."""
    root = _empty(name, location)
    hull = _solid("MAT_UFO_hull", "#9aa7b8", rough=0.28, metal=0.9)
    _part(f"{name}_disc", "ball", (0, 0, 0), (radius * 2, radius * 2, radius * 0.55), hull, root)
    _part(f"{name}_dome", "ball", (0, 0, radius * 0.22), (radius * 0.95, radius * 0.95, radius * 0.8),
          _solid("MAT_UFO_dome", "#5fe3ff", rough=0.1, emit=0.8), root)
    lamp = _solid("MAT_UFO_lamp", "#ffe34a", emit=4.0)
    for i in range(8):
        a = 2 * math.pi * i / 8
        _part(f"{name}_lamp{i}", "ball", (math.cos(a) * radius * 0.82, math.sin(a) * radius * 0.82, -radius * 0.08),
              (radius * 0.16,) * 3, lamp, root)
    bpy.ops.mesh.primitive_cone_add(vertices=28, radius1=radius * 1.1, radius2=radius * 0.25, depth=1.0)
    beam = bpy.context.active_object
    beam.name = f"{name}_beam"
    beam.parent = root
    beam.location = (0.0, 0.0, -2.2)
    beam.scale = (1.0, 1.0, 4.0)
    beam.data.materials.append(_solid("MAT_UFO_beam", "#9dffb0", emit=1.6, alpha=0.24))
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy"):
        setattr(beam, attr, False)
    return root, beam


def spawn_car(name: str, location=(0.0, 0.0, 0.0), color_hex: str = "#e8453c", length: float = 1.4):
    """Mobil kecil sederhana (untuk pembanding berat). `location` = titik tengah di permukaan."""
    root = _empty(name, location)
    paint = _solid(f"MAT_Car_{color_hex.lstrip('#')}", color_hex, rough=0.3, metal=0.2)
    glass = _solid("MAT_Car_glass", "#22344a", rough=0.08)
    tyre = _solid("MAT_Car_tyre", "#17171a", rough=0.8)
    hub = _solid("MAT_Car_hub", "#d5d9df", rough=0.3, metal=0.9)
    k = length / 1.4
    _part(f"{name}_body", "box", (0, 0, 0.30 * k), (1.4 * k, 0.72 * k, 0.28 * k), paint, root, bevel=0.09 * k)
    _part(f"{name}_cabin", "box", (-0.10 * k, 0, 0.56 * k), (0.74 * k, 0.66 * k, 0.30 * k), paint, root, bevel=0.12 * k)
    _part(f"{name}_win", "box", (-0.10 * k, 0, 0.57 * k), (0.62 * k, 0.68 * k, 0.19 * k), glass, root, bevel=0.05 * k)
    for i, (x, y) in enumerate(((-0.45, -0.37), (0.45, -0.37), (-0.45, 0.37), (0.45, 0.37))):
        _part(f"{name}_wheel{i}", "cyl", (x * k, y * k, 0.18 * k), (0.36 * k, 0.36 * k, 0.14 * k), tyre, root,
              rot=(math.radians(90), 0, 0))
        _part(f"{name}_hub{i}", "cyl", (x * k, y * k * 1.2, 0.18 * k), (0.15 * k, 0.15 * k, 0.05 * k), hub, root,
              rot=(math.radians(90), 0, 0))
    _part(f"{name}_light", "box", (0.70 * k, 0, 0.33 * k), (0.04 * k, 0.5 * k, 0.08 * k),
          _solid("MAT_Car_light", "#fff3b0", emit=2.0), root)
    return root


class BalanceScale:
    """Timbangan dua lengan. `set_tilt(rad, frame)`: positif = sisi kiri turun."""

    def __init__(self, name: str, center=(0.0, 0.0, 0.0), arm: float = 2.2, height: float = 3.3, drop: float = 2.3,
                 pan: float = 1.9):
        cx, cy, cz = center
        self.center, self.arm, self.height, self.drop = center, arm, height, drop
        wood = _solid("MAT_Scale_wood", "#7a5232", rough=0.6)
        iron = _solid("MAT_Scale_iron", "#3b3f46", rough=0.4, metal=0.9)
        brass = _solid("MAT_Scale_brass", "#d8a23a", rough=0.3, metal=1.0)
        _part(f"{name}_foot", "box", (cx, cy + 0.9, cz + 0.12), (1.3, 0.8, 0.24), wood, bevel=0.04)
        _part(f"{name}_post", "box", (cx, cy + 0.9, cz + height / 2), (0.24, 0.24, height), wood, bevel=0.03)
        _part(f"{name}_axle", "cyl", (cx, cy + 0.45, cz + height), (0.2, 0.2, 1.1), iron, rot=(math.radians(90), 0, 0))
        self.beam = _part(f"{name}_beam", "box", (cx, cy, cz + height), (arm * 2 + 0.2, 0.16, 0.16), brass, bevel=0.03)
        self.pans, self.chains = [], []
        for i in range(2):
            root = _empty(f"{name}_pan{i}")
            _part(f"{name}_dish{i}", "cyl", (0, 0, -0.06), (pan, pan * 0.8, 0.12), brass, root)
            for j, x in enumerate((-pan * 0.47, pan * 0.47)):
                L = math.hypot(x, drop)
                _part(f"{name}_chain{i}_{j}", "cyl", (x / 2, 0.0, drop / 2), (0.05, 0.05, L), iron, root,
                      rot=(0.0, math.atan2(-x, drop), 0.0))
            self.pans.append(root)

    def pan_top(self, theta: float, side: int):
        """Titik tengah permukaan piring (side 0 = kiri, 1 = kanan) pada kemiringan theta."""
        cx, cy, cz = self.center
        sg = -1.0 if side == 0 else 1.0
        return (cx + sg * self.arm * math.cos(theta), cy, cz + self.height + sg * self.arm * math.sin(theta) - self.drop)

    def set_tilt(self, theta: float, frame: int):
        self.beam.rotation_euler = (0.0, -theta, 0.0)
        self.beam.keyframe_insert(data_path="rotation_euler", frame=frame)
        for i, root in enumerate(self.pans):
            root.location = self.pan_top(theta, i)
            root.keyframe_insert(data_path="location", frame=frame)


def spawn_hammer(name: str, length: float = 0.42):
    """Palu besar; origin di genggaman, gagang searah +Z lokal."""
    root = _empty(name)
    _part(f"{name}_grip", "cyl", (0, 0, length / 2 - 0.06), (0.055, 0.055, length + 0.06),
          _solid("MAT_Hammer_wood", "#8a5a34"), root)
    _part(f"{name}_head", "box", (0, 0, length), (0.30, 0.17, 0.17),
          _solid("MAT_Hammer_iron", "#3a3d44", rough=0.35, metal=0.9), root, bevel=0.02)
    return root


def spawn_chisel(name: str, tip_xyz, length: float = 0.4):
    """Pahat tegak; `tip_xyz` = ujung bawah."""
    x, y, z = tip_xyz
    return _part(name, "cyl", (x, y, z + length / 2), (0.075, 0.075, length),
                 _solid("MAT_Chisel", "#b9bec6", rough=0.25, metal=1.0))


def spawn_jar(name: str):
    """Kendi air tanah liat; origin di badan kendi, mulut searah +Z lokal."""
    root = _empty(name)
    clay = _solid("MAT_Clay", "#b9633a", rough=0.75)
    _part(f"{name}_body", "ball", (0, 0, 0), (0.46, 0.46, 0.50), clay, root)
    _part(f"{name}_neck", "cyl", (0, 0, 0.28), (0.18, 0.18, 0.16), clay, root)
    _part(f"{name}_lip", "cyl", (0, 0, 0.37), (0.25, 0.25, 0.05), clay, root)
    _part(f"{name}_water", "cyl", (0, 0, 0.392), (0.19, 0.19, 0.02), _solid("MAT_Jar_water", "#3fb4ff", emit=0.6), root)
    return root


def spawn_capstone(name: str, location, size: float = 1.5):
    """Batu puncak emas (piramida kecil). `location` = tengah alas."""
    x, y, z = location
    h = size * 0.75
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=size / math.sqrt(2), radius2=0.0, depth=h,
                                    location=(x, y, z + h / 2), rotation=(0, 0, math.radians(45)))
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(_solid("MAT_Gold", "#ffc53d", rough=0.22, metal=1.0, emit=0.25))
    return o


def spawn_sand_mound(name: str, location, size=(0.5, 1.3, 0.45)):
    x, y, z = location
    o = _part(name, "ball", (x, y, z), (size[0] * 2, size[1], size[2] * 2), _proc_material(
        "MAT_Mound", "#b8975c", "#d4b675", scale=9.0, rough=1.0, bump=0.7))
    return o


def spawn_crack(name: str, points, thickness: float = 0.035):
    """Retakan gelap zigzag: daftar titik 3D di permukaan benda. Mengembalikan daftar ruas."""
    from mathutils import Vector
    mat = _solid("MAT_Crack", "#2a2016", rough=1.0)
    out = []
    for i, (p0, p1) in enumerate(zip(points[:-1], points[1:])):
        a, b = Vector(p0), Vector(p1)
        d = b - a
        o = _part(f"{name}_{i}", "box", (a + b) / 2.0, (thickness, thickness, d.length + thickness * 0.5), mat)
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        out.append(o)
    return out


def spawn_chevrons(name: str, start, end, count: int = 4, size: float = 0.45, color_hex: str = "#22d46a"):
    """Panah '>' berurutan dari start ke end pada bidang XZ (menghadap kamera di -Y)."""
    mat = _solid(f"MAT_Chev_{color_hex.lstrip('#')}", color_hex, emit=2.2)
    sx, sy, sz = start
    ang = math.atan2(end[2] - sz, end[0] - sx)
    out = []
    for i in range(count):
        u = i / float(max(1, count - 1))
        s, w = size, size * 0.30
        pts = [(-s * 0.5, s * 0.6), (-s * 0.5 + w, s * 0.6), (s * 0.45, 0.0), (-s * 0.5 + w, -s * 0.6),
               (-s * 0.5, -s * 0.6), (s * 0.45 - w, 0.0)]
        ca, sa = math.cos(ang), math.sin(ang)
        verts = [(x * ca - z * sa, 0.0, x * sa + z * ca) for x, z in pts]
        mesh = bpy.data.meshes.new(f"{name}_{i}")
        mesh.from_pydata(verts, [], [(0, 1, 2, 5), (5, 2, 3, 4)])
        mesh.update()
        o = bpy.data.objects.new(f"{name}_{i}", mesh)
        bpy.context.scene.collection.objects.link(o)
        o.location = (sx + (end[0] - sx) * u, sy + (end[1] - sy) * u, sz + (end[2] - sz) * u)
        o.data.materials.append(mat)
        for attr in ("visible_shadow", "visible_diffuse"):
            setattr(o, attr, False)
        out.append(o)
    return out

