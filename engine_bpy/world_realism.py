"""Realistic world kit: props and ground that match the photo-faced Rocketbox / MPFB characters.

Everything here is procedural (no downloads), smooth-shaded and physically shaded, so a street scene no
longer mixes realistic humans with flat low-poly props:

* `build_realistic_sedan()`  - lofted + subdivided sedan, clear-coat two-tone paint, tinted glass, wheels, lights
* `spawn_grass_tufts()`      - soft tapered grass blades (shared mesh instances, per-tuft colour variation)
* `mat_asphalt()`, `mat_grass_ground()`, `mat_pavement()` - world-space procedural ground materials
* `build_street_ground()`    - grass field + asphalt road + curbs + pavement + lane markings + verge grass
"""

import math
import random
from typing import Tuple, List, Optional

try:
    import bpy
    import bmesh
    from mathutils import Vector
except ImportError:  # pragma: no cover
    bpy = None
    bmesh = None
    Vector = None

from .compat import ensure_material_nodes, set_shade_smooth
from .materials_hybrid import hex_to_rgb


# ----------------------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------------------
def _new_mat(name: str):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _set(bsdf, key: str, value) -> None:
    if key in bsdf.inputs:
        bsdf.inputs[key].default_value = value


def _math(nt, op: str, a=None, b=None, clamp: bool = False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    if a is not None and not isinstance(a, (int, float)):
        nt.links.new(a, n.inputs[0])
    elif a is not None:
        n.inputs[0].default_value = a
    if b is not None and not isinstance(b, (int, float)):
        nt.links.new(b, n.inputs[1])
    elif b is not None:
        n.inputs[1].default_value = b
    return n.outputs["Value"]


def _ramp(nt, fac_socket, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, col) in zip(els, stops):
        el.position = pos
        el.color = (*col, 1.0)
    nt.links.new(fac_socket, r.inputs["Fac"])
    return r.outputs["Color"]


def _noise(nt, vec_socket, scale: float, detail: float = 6.0, roughness: float = 0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = roughness
    nt.links.new(vec_socket, n.inputs["Vector"])
    return n.outputs["Fac"]


def _bump(nt, bsdf, height_socket, strength: float, distance: float = 0.01) -> None:
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    nt.links.new(height_socket, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])


def _bevel_smooth(obj, width: float = 0.012, segments: int = 2) -> None:
    """Soft bevelled edges + smooth shading: removes the 'cardboard box' look of primitives."""
    set_shade_smooth(obj, True)
    try:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = width
        mod.segments = segments
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(35.0)
    except Exception:
        pass


def polish_object(obj, width: float = 0.012, segments: int = 2) -> None:
    """Public helper for builders: smooth shading + small edge bevel."""
    if obj is not None and obj.type == "MESH":
        _bevel_smooth(obj, width, segments)


# ----------------------------------------------------------------------------------------------------------
# ground materials (world-space coordinates so non-uniform plane scaling never stretches the texture)
# ----------------------------------------------------------------------------------------------------------
def mat_asphalt(name: str = "MAT_Asphalt"):
    mat, nt, bsdf = _new_mat(name)
    pos = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    big = _noise(nt, pos, 0.35, 4.0)
    mid = _noise(nt, pos, 9.0, 8.0, 0.6)
    fine = _noise(nt, pos, 450.0, 3.0, 0.7)
    col = _ramp(nt, mid, [(0.30, (0.030, 0.031, 0.034)), (0.75, (0.075, 0.075, 0.078))])
    patch = _ramp(nt, big, [(0.38, (0.85, 0.85, 0.85)), (0.68, (1.15, 1.15, 1.15))])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(col, mix.inputs["A"])
    nt.links.new(patch, mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    rough = _ramp(nt, big, [(0.3, (0.74, 0.74, 0.74)), (0.7, (0.93, 0.93, 0.93))])
    nt.links.new(rough, bsdf.inputs["Roughness"])
    _set(bsdf, "Specular IOR Level", 0.35)
    _bump(nt, bsdf, fine, 0.55, 0.006)
    return mat


def mat_grass_ground(name: str = "MAT_GrassGround", dry: float = 0.35):
    mat, nt, bsdf = _new_mat(name)
    pos = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    big = _noise(nt, pos, 0.5, 5.0)
    mid = _noise(nt, pos, 14.0, 8.0, 0.62)
    fine = _noise(nt, pos, 260.0, 4.0, 0.7)
    base = _ramp(nt, mid, [(0.30, (0.035, 0.085, 0.016)), (0.62, (0.085, 0.160, 0.032)), (0.85, (0.140, 0.220, 0.060))])
    dry_col = _ramp(nt, big, [(0.40, (1.0, 1.0, 1.0)), (0.72, (1.0 + dry, 1.0 + dry * 0.55, 0.7))])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(base, mix.inputs["A"])
    nt.links.new(dry_col, mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    _set(bsdf, "Roughness", 0.92)
    _set(bsdf, "Specular IOR Level", 0.2)
    if "Sheen Weight" in bsdf.inputs:
        _set(bsdf, "Sheen Weight", 0.25)
    _bump(nt, bsdf, fine, 0.9, 0.03)
    return mat


def mat_pavement(name: str = "MAT_Pavement", slab: float = 1.0):
    mat, nt, bsdf = _new_mat(name)
    pos = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.012
    brick.inputs["Mortar Smooth"].default_value = 0.1
    brick.inputs["Bias"].default_value = 0.0
    brick.inputs["Brick Width"].default_value = slab
    brick.inputs["Row Height"].default_value = slab
    brick.inputs["Color1"].default_value = (0.36, 0.355, 0.34, 1.0)
    brick.inputs["Color2"].default_value = (0.30, 0.295, 0.285, 1.0)
    brick.inputs["Mortar"].default_value = (0.08, 0.08, 0.08, 1.0)
    nt.links.new(pos, brick.inputs["Vector"])
    grain = _noise(nt, pos, 60.0, 6.0, 0.65)
    shade = _ramp(nt, grain, [(0.35, (0.82, 0.82, 0.82)), (0.65, (1.12, 1.12, 1.12))])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(brick.outputs["Color"], mix.inputs["A"])
    nt.links.new(shade, mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    _set(bsdf, "Roughness", 0.82)
    _bump(nt, bsdf, grain, 0.5, 0.01)
    return mat


def mat_image_soft(name: str, image, roughness: float = 0.7):
    """Smoothly filtered image material (paper, posters, signage) with a little paper-fibre bump."""
    mat, nt, bsdf = _new_mat(name)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.interpolation = "Cubic"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    _set(bsdf, "Roughness", roughness)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    fib = _noise(nt, tc.outputs["Object"], 300.0, 3.0, 0.6)
    _bump(nt, bsdf, fib, 0.15, 0.003)
    return mat


def mat_road_paint(name: str = "MAT_RoadPaint", color_hex: str = "#d9d7cf"):
    mat, nt, bsdf = _new_mat(name)
    _set(bsdf, "Base Color", (*hex_to_rgb(color_hex), 1.0))
    _set(bsdf, "Roughness", 0.6)
    return mat


# ----------------------------------------------------------------------------------------------------------
# grass
# ----------------------------------------------------------------------------------------------------------
def _build_tuft_mesh(name: str, seed: int, blades: int = 16, height: float = 0.34):
    rnd = random.Random(seed)
    bm = bmesh.new()
    segs = 5
    for _ in range(blades):
        ang = rnd.uniform(0.0, math.tau)
        r0 = rnd.uniform(0.0, 0.07)
        bx, by = math.cos(ang) * r0, math.sin(ang) * r0
        h = height * rnd.uniform(0.55, 1.15)
        lean_ang = ang + rnd.uniform(-0.6, 0.6)
        lean = rnd.uniform(0.25, 0.9) * h
        w0 = rnd.uniform(0.007, 0.013)
        dx, dy = math.cos(lean_ang), math.sin(lean_ang)
        px, py = -dy, dx
        rows = []
        for s in range(segs + 1):
            t = s / segs
            cx = bx + dx * lean * t * t
            cy = by + dy * lean * t * t
            cz = h * (t - 0.25 * t * t * lean / h)
            if s == segs:
                rows.append([bm.verts.new((cx, cy, cz))])
            else:
                w = w0 * (1.0 - t) ** 0.75
                rows.append([bm.verts.new((cx - px * w, cy - py * w, cz)), bm.verts.new((cx + px * w, cy + py * w, cz))])
        for s in range(segs):
            a, b = rows[s], rows[s + 1]
            if len(b) == 1:
                bm.faces.new((a[0], a[1], b[0]))
            else:
                bm.faces.new((a[0], a[1], b[1], b[0]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    return mesh


def mat_grass_blade(name: str = "MAT_GrassBlade", blade_hex: str = "#5e7a34"):
    mat, nt, bsdf = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    grad = _ramp(nt, _math(nt, "DIVIDE", sep.outputs["Z"], 0.38, clamp=True), [
        (0.0, tuple(c * 0.28 for c in hex_to_rgb(blade_hex))),
        (0.55, hex_to_rgb(blade_hex)),
        (1.0, tuple(min(1.0, c * 1.55 + 0.02) for c in hex_to_rgb(blade_hex))),
    ])
    info = nt.nodes.new("ShaderNodeObjectInfo")
    var = _ramp(nt, info.outputs["Random"], [(0.0, (0.78, 0.82, 0.7)), (1.0, (1.25, 1.18, 0.9))])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(grad, mix.inputs["A"])
    nt.links.new(var, mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    _set(bsdf, "Roughness", 0.55)
    _set(bsdf, "Specular IOR Level", 0.3)
    if "Subsurface Weight" in bsdf.inputs:
        _set(bsdf, "Subsurface Weight", 0.25)
        _set(bsdf, "Subsurface Radius", (0.3, 0.5, 0.1))
    return mat


def spawn_grass_tufts(
    name: str = "PSX_Grass",
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    count: int = 24,
    radius: float = 4.5,
    blade_hex: str = "#5e7a34",
    seed: int = 11,
    scale_range: Tuple[float, float] = (0.8, 1.5),
    region: Optional[Tuple[float, float, float, float]] = None,
) -> List:
    """Scatter soft 3D grass tufts (linked mesh instances). `region=(x0,x1,y0,y1)` overrides the radial layout."""
    if bpy is None:
        return []
    rnd = random.Random(seed)
    meshes = [_build_tuft_mesh(f"{name}_Mesh{i}", seed + i * 17) for i in range(3)]
    mat = mat_grass_blade(f"MAT_{name}", blade_hex)
    for m in meshes:
        m.materials.append(mat)
    tufts = []
    for i in range(count):
        if region is not None:
            x = rnd.uniform(region[0], region[1])
            y = rnd.uniform(region[2], region[3])
        else:
            ang = i * 2.39996
            r = radius * math.sqrt((i + 0.5) / float(count))
            x, y = center[0] + math.cos(ang) * r, center[1] + math.sin(ang) * r
        o = bpy.data.objects.new(f"{name}_{i:03d}", meshes[i % len(meshes)])
        o.location = (x, y, center[2])
        s = rnd.uniform(*scale_range)
        o.scale = (s * rnd.uniform(0.9, 1.3), s * rnd.uniform(0.9, 1.3), s)
        o.rotation_euler = (0.0, 0.0, rnd.uniform(0.0, math.tau))
        bpy.context.scene.collection.objects.link(o)
        tufts.append(o)
    return tufts


# ----------------------------------------------------------------------------------------------------------
# street
# ----------------------------------------------------------------------------------------------------------
def _plane(name: str, loc, scale_xy, mat, parent=None):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (scale_xy[0], scale_xy[1], 1.0)
    o.data.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return o


def _box(name: str, loc, scl, mat, parent=None, bevel: float = 0.01):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scl
    o.data.materials.append(mat)
    if bevel:
        _bevel_smooth(o, bevel, 2)
    if parent is not None:
        o.parent = parent
    return o


def build_street_ground(
    name: str = "STREET",
    center: Tuple[float, float] = (30.0, 0.0),
    length: float = 120.0,
    road_width: float = 6.6,
    verge_tufts: int = 220,
    seed: int = 7,
) -> dict:
    """Photoreal-ish street strip running along +X: grass field, asphalt, curbs, pavement, lane paint, verge grass."""
    if bpy is None:
        raise RuntimeError("build_street_ground must run inside Blender.")
    cx, cy = center
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)

    m_grass = mat_grass_ground(f"MAT_{name}_Grass")
    m_asph = mat_asphalt(f"MAT_{name}_Asphalt")
    m_pave = mat_pavement(f"MAT_{name}_Pavement")
    m_paint = mat_road_paint(f"MAT_{name}_Paint")
    m_curb = mat_pavement(f"MAT_{name}_Curb", slab=2.0)

    # slightly below z=0 so it never z-fights with interior floors that sit at z=0
    _plane(f"{name}_Ground", (cx, cy, -0.03), (900.0, 900.0), m_grass, root)
    _plane(f"{name}_Road", (cx, cy, 0.012), (length, road_width), m_asph, root)

    hw = road_width / 2.0
    for side in (-1, 1):
        _box(f"{name}_Curb_{side}", (cx, cy + side * (hw + 0.09), 0.07), (length, 0.18, 0.14), m_curb, root, 0.012)
        _box(f"{name}_Pavement_{side}", (cx, cy + side * (hw + 0.18 + 1.1), 0.065), (length, 2.2, 0.15), m_pave, root, 0.0)
        _plane(f"{name}_EdgeLine_{side}", (cx, cy + side * (hw - 0.3), 0.016), (length, 0.12), m_paint, root)
    # centre dashes
    n = int(length // 7.0)
    for i in range(n):
        x = cx - length / 2.0 + 3.5 + i * 7.0
        _plane(f"{name}_Dash_{i:02d}", (x, cy, 0.016), (3.0, 0.14), m_paint, root)

    tufts = []
    rnd = random.Random(seed)
    for side in (-1, 1):
        y0 = cy + side * (hw + 2.6)
        y1 = cy + side * (hw + 14.0)
        tufts += spawn_grass_tufts(
            f"{name}_Verge{'N' if side > 0 else 'S'}", center=(cx, cy, 0.0), count=verge_tufts // 2,
            region=(cx - length / 2.0, cx + length / 2.0, min(y0, y1), max(y0, y1)), seed=seed + side * 31,
            scale_range=(0.9, 1.8),
        )
    return {"root": root, "tufts": tufts}


# ----------------------------------------------------------------------------------------------------------
# sedan
# ----------------------------------------------------------------------------------------------------------
def _ring_body(w, z0, z1):
    h = z1 - z0
    return [(-0.86 * w, z0), (-w, z0 + 0.20 * h), (-w, z0 + 0.74 * h), (-0.90 * w, z1),
            (0.90 * w, z1), (w, z0 + 0.74 * h), (w, z0 + 0.20 * h), (0.86 * w, z0)]


def _ring_cabin(bw, tw, zb, zt):
    h = zt - zb
    mw = (bw + tw) / 2.0
    return [(-bw, zb), (-mw, zb + 0.50 * h), (-tw, zt - 0.06 * h), (-tw * 0.80, zt),
            (tw * 0.80, zt), (tw, zt - 0.06 * h), (mw, zb + 0.50 * h), (bw, zb)]


def _loft(name: str, stations, face_material=None):
    """stations: [(y, [(x,z)...])]. Optional face_material(seg_index, k, last_seg) -> material slot index."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, y, z)) for x, z in pts] for y, pts in stations]
    n = len(stations[0][1])
    last = len(rings) - 2
    for i in range(len(rings) - 1):
        for k in range(n):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k]))
            f.material_index = face_material(i, k, last) if face_material else 0
    c0 = bm.faces.new(rings[0])
    c1 = bm.faces.new(list(reversed(rings[-1])))
    for c in (c0, c1):
        c.material_index = face_material(-1, -1, last) if face_material else 0
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _apply_modifiers(obj) -> None:
    """Bake all modifiers of `obj` into its mesh (headless-safe)."""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    new_mesh = bpy.data.meshes.new_from_object(ev)
    old = obj.data
    obj.modifiers.clear()
    obj.data = new_mesh
    new_mesh.materials.clear()
    for m in old.materials:
        new_mesh.materials.append(m)
    if old.users == 0:
        bpy.data.meshes.remove(old)


def _mat_paint(name: str, livery: bool = True):
    mat, nt, bsdf = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
    x, y, z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]
    ax = _math(nt, "ABSOLUTE", x)
    side = _math(nt, "GREATER_THAN", ax, 0.70)
    door = _math(nt, "MULTIPLY", side, _math(nt, "GREATER_THAN", y, -1.05 if livery else 99.0))
    door = _math(nt, "MULTIPLY", door, _math(nt, "LESS_THAN", y, 1.40))
    door = _math(nt, "MULTIPLY", door, _math(nt, "GREATER_THAN", z, 0.47))
    door = _math(nt, "MULTIPLY", door, _math(nt, "LESS_THAN", z, 1.10))
    # keep wheel arches dark
    for yw in (-1.42, 1.42):
        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        comb.inputs["X"].default_value = 0.0
        nt.links.new(y, comb.inputs["Y"])
        nt.links.new(z, comb.inputs["Z"])
        dist = nt.nodes.new("ShaderNodeVectorMath")
        dist.operation = "DISTANCE"
        nt.links.new(comb.outputs["Vector"], dist.inputs[0])
        dist.inputs[1].default_value = (0.0, yw, 0.34)
        far = _math(nt, "GREATER_THAN", dist.outputs["Value"], 0.50)
        door = _math(nt, "MULTIPLY", door, far)
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.010, 0.012, 0.018, 1.0)
    mix.inputs["B"].default_value = (0.78, 0.80, 0.83, 1.0)
    nt.links.new(door, mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    _set(bsdf, "Metallic", 0.35)
    _set(bsdf, "Roughness", 0.34)
    _set(bsdf, "Coat Weight", 1.0)
    _set(bsdf, "Coat Roughness", 0.03)
    # door/trim contrast in roughness is unnecessary; fine orange-peel bump keeps highlights alive
    fine = _noise(nt, tc.outputs["Object"], 900.0, 2.0)
    _bump(nt, bsdf, fine, 0.04, 0.001)
    return mat


def _mat_simple(name, hex_color, roughness=0.5, metallic=0.0, emission=None, strength=0.0, clearcoat=0.0):
    mat, nt, bsdf = _new_mat(name)
    _set(bsdf, "Base Color", (*hex_to_rgb(hex_color), 1.0))
    _set(bsdf, "Roughness", roughness)
    _set(bsdf, "Metallic", metallic)
    if clearcoat:
        _set(bsdf, "Coat Weight", clearcoat)
    if emission:
        _set(bsdf, "Emission Color", (*hex_to_rgb(emission), 1.0))
        _set(bsdf, "Emission Strength", strength)
    return mat


def build_realistic_sedan(root, name: str = "PoliceCar", livery_text: str = "POLICE") -> List:
    """Build a smooth police sedan (front = -Y, ~4.9 m long, ~1.9 m wide) parented to `root`."""
    m_paint = _mat_paint(f"MAT_{name}_Paint")
    m_glass = _mat_simple(f"MAT_{name}_Glass", "#0a1016", roughness=0.04, metallic=0.0, clearcoat=0.0)
    _set_glass = m_glass.node_tree.nodes.get("Principled BSDF")
    if _set_glass is not None:
        _set(_set_glass, "Specular IOR Level", 1.0)
        _set(_set_glass, "IOR", 1.52)
    m_plastic = _mat_simple(f"MAT_{name}_Plastic", "#0c0d0f", roughness=0.55)
    m_tire = _mat_simple(f"MAT_{name}_Tire", "#0b0b0c", roughness=0.88)
    m_rim = _mat_simple(f"MAT_{name}_Rim", "#aab2bd", roughness=0.28, metallic=1.0)
    m_dark = _mat_simple(f"MAT_{name}_Dark", "#020202", roughness=0.7)
    m_head = _mat_simple(f"MAT_{name}_Head", "#fff4dd", roughness=0.1, emission="#fff4dd", strength=6.0)
    m_tail = _mat_simple(f"MAT_{name}_Tail", "#c8100a", roughness=0.15, emission="#ff1a0a", strength=1.8)
    m_red = _mat_simple(f"MAT_{name}_LensRed", "#ff1f1f", roughness=0.1, emission="#ff1f1f", strength=9.0)
    m_blue = _mat_simple(f"MAT_{name}_LensBlue", "#1f66ff", roughness=0.1, emission="#1f66ff", strength=9.0)
    m_letter = _mat_simple(f"MAT_{name}_Letter", "#06080c", roughness=0.4)

    objs = []

    # ---- lower body -------------------------------------------------------------------------------
    S = [
        (-2.46, 0.40, 0.80, 0.70), (-2.40, 0.34, 0.84, 0.86), (-2.20, 0.28, 0.90, 0.94),
        (-1.60, 0.27, 0.96, 0.96), (-0.90, 0.27, 1.00, 0.96), (0.40, 0.27, 1.02, 0.96),
        (1.40, 0.27, 1.02, 0.95), (2.10, 0.29, 1.00, 0.93), (2.40, 0.36, 0.95, 0.84), (2.46, 0.42, 0.88, 0.68),
    ]
    body = _loft(f"{name}_Body", [(y, _ring_body(w, z0, z1)) for (y, z0, z1, w) in S])
    body.data.materials.append(m_paint)
    sub = body.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    # wheel arch cutters
    cutters = []
    for sx in (-1, 1):
        for yw in (-1.42, 1.42):
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.47, depth=0.62, location=(sx * 0.86, yw, 0.34), rotation=(0, math.radians(90), 0))
            c = bpy.context.active_object
            c.name = f"{name}_Cut"
            cutters.append(c)
    _apply_modifiers(body)
    for c in cutters:
        bm_mod = body.modifiers.new("ArchCut", "BOOLEAN")
        bm_mod.operation = "DIFFERENCE"
        bm_mod.object = c
        try:
            bm_mod.solver = "EXACT"
        except Exception:
            pass
    _apply_modifiers(body)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)
    set_shade_smooth(body, True)
    body.parent = root
    objs.append(body)

    # ---- cabin (greenhouse) -----------------------------------------------------------------------
    CS = [
        (-0.95, 0.91, 0.97, 0.80, 0.77), (-0.80, 0.91, 1.12, 0.80, 0.74), (-0.10, 0.91, 1.50, 0.79, 0.62),
        (0.95, 0.91, 1.51, 0.79, 0.62), (1.45, 0.91, 1.14, 0.80, 0.72), (1.62, 0.91, 0.99, 0.80, 0.77),
    ]

    def cab_mat(seg, k, last):
        if seg < 0:
            return 1
        if k in (0, 7):
            return 0
        if k == 3 or k == 4:  # roof strip: glass on the raked ends, paint on the middle
            return 1 if seg in (0, last) else 0
        return 1

    cabin = _loft(f"{name}_Cabin", [(y, _ring_cabin(bw, tw, zb, zt)) for (y, zb, zt, bw, tw) in CS], cab_mat)
    cabin.data.materials.append(_mat_paint(f"MAT_{name}_CabinPaint", livery=False))
    cabin.data.materials.append(m_glass)
    cs = cabin.modifiers.new("Subsurf", "SUBSURF")
    cs.levels = 2
    cs.render_levels = 2
    _apply_modifiers(cabin)
    set_shade_smooth(cabin, True)
    cabin.parent = root
    objs.append(cabin)

    # ray helper on baked meshes
    dg = bpy.context.evaluated_depsgraph_get()

    def hit(obj, origin, direction):
        ok, loc, nrm, idx = obj.ray_cast(Vector(origin), Vector(direction))
        return loc if ok else None

    def surf_side_x(y, z, sign):
        loc = hit(body, (sign * 3.0, y, z), (-sign, 0, 0))
        return loc.x if loc else sign * 0.95

    def roof_z(y):
        loc = hit(cabin, (0.0, y, 3.0), (0, 0, -1))
        return loc.z if loc else 1.45

    def front_y(x, z):
        loc = hit(body, (x, -4.0, z), (0, 1, 0))
        return loc.y if loc else -2.42

    def rear_y(x, z):
        loc = hit(body, (x, 4.0, z), (0, -1, 0))
        return loc.y if loc else 2.42

    def add_box(nm, loc, scl, mat, rot=(0, 0, 0), bevel=0.01):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = f"{name}_{nm}"
        o.scale = scl
        o.data.materials.append(mat)
        if bevel:
            _bevel_smooth(o, bevel, 2)
        o.parent = root
        objs.append(o)
        return o

    # door seams + handles (thin dark grooves on the real panel surface)
    for sx in (-1, 1):
        for y in (-1.02, 0.14, 1.36):
            x = surf_side_x(y, 0.78, sx)
            add_box(f"Seam_{sx}_{y}", (x, y, 0.76), (0.016, 0.006, 0.52), m_dark, bevel=0)
        for y in (-0.28, 0.80):
            x = surf_side_x(y, 0.90, sx)
            add_box(f"Handle_{sx}_{y}", (x + sx * 0.008, y, 0.90), (0.03, 0.16, 0.025), m_plastic, bevel=0.006)
        # mirrors
        add_box(f"Mirror_{sx}", (sx * 1.03, -0.80, 1.05), (0.13, 0.09, 0.09), m_paint, bevel=0.03)

    # front: grille + head lamps + bumper trim
    fy = front_y(0.0, 0.55)
    add_box("Grille", (0.0, fy - 0.004, 0.55), (0.78, 0.03, 0.15), m_dark, bevel=0.01)
    add_box("BumperTrim", (0.0, front_y(0.0, 0.43) - 0.004, 0.43), (1.55, 0.03, 0.06), m_plastic, bevel=0.008)
    for sx in (-1, 1):
        yy = front_y(sx * 0.66, 0.72)
        add_box(f"Head_{sx}", (sx * 0.66, yy - 0.003, 0.72), (0.34, 0.04, 0.10), m_head, bevel=0.02)
        yb = rear_y(sx * 0.66, 0.80)
        add_box(f"Tail_{sx}", (sx * 0.66, yb + 0.003, 0.80), (0.36, 0.04, 0.09), m_tail, bevel=0.02)
    add_box("Plate", (0.0, rear_y(0.0, 0.62) + 0.004, 0.62), (0.40, 0.012, 0.20), _mat_simple(f"MAT_{name}_Plate", "#d9dccf", roughness=0.4), bevel=0.004)

    # roof light bar
    rz = roof_z(0.35)
    add_box("BarBase", (0.0, 0.35, rz + 0.035), (1.18, 0.26, 0.07), m_plastic, bevel=0.015)
    add_box("BarRed", (-0.30, 0.35, rz + 0.105), (0.54, 0.22, 0.075), m_red, bevel=0.03)
    add_box("BarBlue", (0.30, 0.35, rz + 0.105), (0.54, 0.22, 0.075), m_blue, bevel=0.03)
    objs_bar_z = rz + 0.12

    # wheels
    for sx in (-1, 1):
        for yw in (-1.42, 1.42):
            bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=0.34, depth=0.25, location=(sx * 0.84, yw, 0.34), rotation=(0, math.radians(90), 0))
            tire = bpy.context.active_object
            tire.name = f"{name}_Tire"
            tire.data.materials.append(m_tire)
            _bevel_smooth(tire, 0.05, 4)
            tire.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.215, depth=0.262, location=(sx * 0.84, yw, 0.34), rotation=(0, math.radians(90), 0))
            rim = bpy.context.active_object
            rim.name = f"{name}_Rim"
            rim.data.materials.append(m_rim)
            _bevel_smooth(rim, 0.012, 2)
            rim.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.075, depth=0.275, location=(sx * 0.84, yw, 0.34), rotation=(0, math.radians(90), 0))
            cap = bpy.context.active_object
            cap.name = f"{name}_Cap"
            cap.data.materials.append(m_dark)
            cap.parent = root
            for k in range(5):
                a = k * math.tau / 5.0
                bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.017, location=(sx * (0.84 + 0.136), yw + math.cos(a) * 0.11, 0.34 + math.sin(a) * 0.11))
                lug = bpy.context.active_object
                lug.name = f"{name}_Lug"
                lug.data.materials.append(m_rim)
                set_shade_smooth(lug, True)
                lug.parent = root
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.20, depth=0.18, location=(sx * 0.72, yw, 0.34), rotation=(0, math.radians(90), 0))
            brake = bpy.context.active_object
            brake.name = f"{name}_Brake"
            brake.data.materials.append(m_dark)
            brake.parent = root
            objs += [tire, rim, cap, brake]

    # POLICE lettering on both doors (reads front-to-back on each side)
    if livery_text:
        for sx, rz_deg in ((1, 90.0), (-1, -90.0)):
            bpy.ops.object.text_add(location=(0, 0, 0))
            t = bpy.context.active_object
            t.name = f"{name}_Text"
            t.data.body = livery_text
            t.data.size = 0.20
            t.data.extrude = 0.004
            t.data.align_x = "CENTER"
            t.data.align_y = "CENTER"
            t.rotation_euler = (math.radians(90.0), 0.0, math.radians(rz_deg))
            t.location = (surf_side_x(0.16, 0.76, sx) + sx * 0.004, 0.16, 0.76)
            t.data.materials.append(m_letter)
            bpy.context.view_layer.update()
            bpy.ops.object.select_all(action="DESELECT")
            t.select_set(True)
            bpy.context.view_layer.objects.active = t
            bpy.ops.object.convert(target="MESH")
            t.parent = root
            objs.append(t)
    return objs, objs_bar_z
