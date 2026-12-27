"""toon_kit.py — gaya kartun 2D (warna rata + bayangan dua tingkat + garis hitam) untuk video penjelasan.

Semua material memakai emission dengan cel shading dari arah cahaya tetap: tanpa noise, cukup 4-8 sampel.
Garis luar memakai Freestyle; HUD, partikel, dan bagian wajah dimasukkan ke koleksi NOLINE.

    toon.setup(scene)          # panggil di awal build_world
    ...bangun dunia...
    toon.finish(scene, cam)    # ubah material, kecualikan HUD dari garis
"""
import math
import random

try:
    import bpy
    from mathutils import Vector
except ImportError:  # hanya di dalam Blender
    bpy = None

from .compat import ensure_material_nodes, ensure_world_nodes

LIGHT_DIR = (-0.45, -0.55, 0.70)
SHADE = 0.72                      # kecerahan sisi yang membelakangi cahaya
NOLINE = "NOLINE"


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin_hex(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def _cel_output(nt, color_value=None, color_socket=None):
    """Sambungkan warna -> cel shading -> emission -> output."""
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = Vector(LIGHT_DIR).normalized()
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    lit = nt.nodes.new("ShaderNodeMath")
    lit.operation = "GREATER_THAN"
    lit.inputs[1].default_value = 0.12
    nt.links.new(dot.outputs["Value"], lit.inputs[0])
    fac = nt.nodes.new("ShaderNodeMapRange")
    fac.inputs["From Min"].default_value = 0.0
    fac.inputs["From Max"].default_value = 1.0
    fac.inputs["To Min"].default_value = SHADE
    fac.inputs["To Max"].default_value = 1.0
    nt.links.new(lit.outputs[0], fac.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    if color_socket is not None:
        nt.links.new(color_socket, mul.inputs[0])
    else:
        mul.inputs[0].default_value = color_value
    nt.links.new(fac.outputs["Result"], mul.inputs["Scale"])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(mul.outputs["Vector"], em.inputs["Color"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


def toon_material(name: str, hex_color: str, flat: bool = False):
    """Material kartun jadi dari warna hex (persis seperti warnanya di layar)."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    col = lin_hex(hex_color)
    if flat:
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*col, 1.0)
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    else:
        _cel_output(nt, color_value=col)
    mat["psx_toon"] = True
    return mat


def _convert(mat) -> bool:
    """Ubah material Principled (warna polos atau tekstur prosedural) menjadi cel. Yang lain dibiarkan."""
    if mat is None or mat.get("psx_toon") or mat.node_tree is None:
        return False
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return False
    alpha = bsdf.inputs.get("Alpha")
    if alpha is not None and not alpha.is_linked and alpha.default_value < 0.99:
        return False                                      # sinar/kaca: biarkan
    base = bsdf.inputs["Base Color"]
    socket = None
    value = None
    if base.is_linked:
        gam = nt.nodes.new("ShaderNodeGamma")             # warna sRGB (dari hex) -> linear
        gam.inputs["Gamma"].default_value = 2.2
        nt.links.new(base.links[0].from_socket, gam.inputs["Color"])
        socket = gam.outputs["Color"]
    else:
        value = tuple(srgb_to_linear(min(1.0, c)) for c in base.default_value[:3])
    for n in [n for n in nt.nodes if n.type in ("OUTPUT_MATERIAL", "BSDF_PRINCIPLED", "BUMP")]:
        nt.nodes.remove(n)
    _cel_output(nt, color_value=value, color_socket=socket)
    mat["psx_toon"] = True
    return True


def setup(scene, sky_hex: str = "#9fd4ee") -> None:
    """Warna apa adanya (Standard), langit polos, tanpa lampu/denoise/compositor."""
    scene["psx_toon"] = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 0
    scene.cycles.glossy_bounces = 0
    scene.cycles.samples = min(int(scene.cycles.samples), 8)
    scene.cycles.filter_width = 1.2
    scene.render.use_compositing = False
    world = scene.world or bpy.data.worlds.new("TOON_SKY")
    scene.world = world
    nt = ensure_world_nodes(world)
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*lin_hex(sky_hex), 1.0)
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def noline_collection():
    col = bpy.data.collections.get(NOLINE)
    if col is None:
        col = bpy.data.collections.new(NOLINE)
        bpy.context.scene.collection.children.link(col)
    return col


def noline(obj) -> None:
    """Keluarkan objek dari garis Freestyle."""
    col = noline_collection()
    if obj.name not in col.objects:
        col.objects.link(obj)


def add_cloud(name: str, location, scale: float = 1.0, overhead: bool = False):
    """Awan datar: beberapa bola pipih putih. `overhead` = direbahkan, untuk dilihat dari bawah (transisi langit)."""
    mat = toon_material("TOON_cloud", "#ffffff", flat=True)
    parts = ((0.0, 0.0, 1.0), (1.15, -0.12, 0.74), (-1.15, -0.15, 0.66), (0.45, 0.42, 0.7), (-0.5, 0.3, 0.62))
    out = []
    for i, (dx, dz, r) in enumerate(parts):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=r * scale,
                                             location=(location[0] + dx * scale,
                                                       location[1] + (dz * scale if overhead else 0.0),
                                                       location[2] + (0.0 if overhead else dz * scale)))
        o = bpy.context.active_object
        o.name = f"{name}_{i}"
        o.scale = (1.0, 0.62, 0.25) if overhead else (1.0, 0.25, 0.62)
        o.data.materials.append(mat)
        noline(o)
        out.append(o)
    return out


def blob_shadows(arms: dict, hex_color: str, f0: int, f1: int, radius: float = 0.34, step: int = 2):
    """Bayangan elips datar di bawah tiap karakter, mengikuti posisi armature (termasuk naik tanjakan)."""
    mat = toon_material(f"TOON_shadow_{hex_color.lstrip('#')}", hex_color, flat=True)
    discs = {}
    for name, arm in arms.items():
        bpy.ops.mesh.primitive_circle_add(vertices=24, radius=radius, fill_type="NGON", location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = f"SHADOW_{name}"
        o.data.materials.append(mat)
        o.scale = (1.15, 0.62, 1.0)
        noline(o)
        discs[name] = o
    scene = bpy.context.scene
    for f in list(range(f0, f1 + 1, step)) + [f1]:
        scene.frame_set(f)
        for name, arm in arms.items():
            p = arm.matrix_world.translation
            discs[name].location = (p.x + 0.12, p.y + 0.02, p.z + 0.006)
            discs[name].keyframe_insert(data_path="location", frame=f)
    scene.frame_set(f0)
    return discs


def _is_overlay(o, cam) -> bool:
    p = o
    while p is not None:
        if p == cam:
            return True
        p = p.parent
    return False


def _flatten_overlay(mat) -> None:
    """Overlay/emisi: warna persis seperti hex-nya di layar (kekuatan 1, sRGB -> linear)."""
    if mat is None or mat.node_tree is None or mat.get("psx_toon") or mat.get("psx_flat"):
        return
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE":
            n.interpolation = "Linear"
            n.extension = "CLIP"
        if n.type != "EMISSION":
            continue
        n.inputs["Strength"].default_value = 1.0
        col = n.inputs["Color"]
        if not col.is_linked:
            c = col.default_value
            col.default_value = (*(srgb_to_linear(min(1.0, v)) for v in c[:3]), c[3])
    mat["psx_flat"] = True


def finish(scene, cam, line_px: float = 2.6) -> None:
    """Konversi material, lalu garis hitam Freestyle untuk semua kecuali NOLINE dan overlay kamera."""
    col = noline_collection()
    for o in list(scene.collection.all_objects):
        if o.type not in ("MESH", "FONT", "CURVE"):
            continue
        overlay = _is_overlay(o, cam)
        emissive = False
        for slot in getattr(o, "material_slots", []):
            m = slot.material
            if m is None:
                continue
            if m.node_tree is not None and any(n.type == "EMISSION" for n in m.node_tree.nodes) and not m.get("psx_toon"):
                emissive = True
            if overlay or emissive:
                _flatten_overlay(m)
            if not overlay:
                _convert(m)
        tiny = o.type == "MESH" and max(o.dimensions) < 0.09          # partikel: tanpa garis
        if (overlay or emissive or tiny) and o.name not in col.objects:
            col.objects.link(o)

    r = scene.render
    r.use_freestyle = True
    r.line_thickness_mode = "ABSOLUTE"
    r.line_thickness = 1.0
    vl = scene.view_layers[0]
    vl.use_freestyle = True
    fs = vl.freestyle_settings
    fs.crease_angle = math.radians(110)
    while fs.linesets:
        fs.linesets.remove(fs.linesets[0])
    ls = fs.linesets.new("toon")
    ls.select_silhouette = True
    ls.select_border = True
    ls.select_crease = True
    ls.select_by_collection = True
    ls.collection = col
    ls.collection_negation = "EXCLUSIVE"
    ls.linestyle.color = lin_hex("#1b1b22")
    # tebal garis mengikuti tinggi gambar (dirancang untuk 1920 px)
    px = line_px * (r.resolution_y * r.resolution_percentage / 100.0) / 1920.0
    ls.linestyle.thickness = max(0.6, px)


# ----------------------------------------------------------------------------------------------
# Hiasan gurun (palem, batu, kerikil, rumput kering, kendi, keranjang, bukit pasir)
# ----------------------------------------------------------------------------------------------
def _mesh_obj(name: str, verts, faces, mat, line: bool = True, smooth: bool = True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = smooth
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    if not line:
        noline(obj)
    return obj


def _lathe(name: str, profile, mat, at, seg: int = 16, bend=(0.0, 0.0)):
    """Benda putar dari daftar (radius, z). `bend` = geser puncak (x, y), melengkung kuadratik."""
    top = max(z for _, z in profile) or 1.0
    verts = []
    for r, z in profile:
        u = (z / top) ** 2
        for k in range(seg):
            a = 2.0 * math.pi * k / seg
            verts.append((at[0] + bend[0] * u + r * math.cos(a), at[1] + bend[1] * u + r * math.sin(a), at[2] + z))
    faces = []
    for i in range(len(profile) - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    faces.append(tuple(range(seg - 1, -1, -1)))
    faces.append(tuple(range((len(profile) - 1) * seg, len(profile) * seg)))
    return _mesh_obj(name, verts, faces, mat)


def add_palm(name: str, at, height: float = 3.6, lean: float = 0.5, seed: int = 0):
    rnd = random.Random(seed)
    trunk = toon_material("TOON_trunk", "#a9744a")
    leaf = toon_material("TOON_leaf", "#4fa552")
    nut = toon_material("TOON_nut", "#7a4a26")
    prof = []
    for i in range(9):                                   # ruas batang: melebar di atas tiap ruas
        z0, r = height * i / 9.0, 0.17 - 0.07 * i / 9.0
        prof += [(r * 0.86, z0 + 0.01), (r * 1.08, z0 + height / 9.0)]
    _lathe(f"{name}_trunk", prof, trunk, at, seg=10, bend=(lean, 0.0))
    top = (at[0] + lean, at[1], at[2] + height)
    n = 8
    for j in range(n):
        a = 2.0 * math.pi * j / n + rnd.uniform(-0.2, 0.2)
        length = height * rnd.uniform(0.40, 0.50)
        dx, dy = math.cos(a), math.sin(a)
        verts = []
        for i in range(8):
            u = i / 7.0
            d = length * u
            z = top[2] + length * (0.55 * u - 0.85 * u * u)
            w = 0.17 * height / 3.6 * math.sin(math.pi * min(0.96, u * 0.9 + 0.06)) * (1.0 if i % 2 == 0 else 0.78)
            cx, cy = top[0] + dx * d, top[1] + dy * d
            verts += [(cx - dy * w, cy + dx * w, z - w * 0.35), (cx, cy, z + 0.03), (cx + dy * w, cy - dx * w, z - w * 0.35)]
        faces = []
        for i in range(7):
            b = i * 3
            faces += [(b, b + 3, b + 4, b + 1), (b + 1, b + 4, b + 5, b + 2)]
        _mesh_obj(f"{name}_leaf{j}", verts, faces, leaf, smooth=False)
    for j, (ox, oy) in enumerate(((-0.14, -0.10), (0.13, -0.12), (0.0, -0.18))):
        _lathe(f"{name}_nut{j}", [(0.05, 0.0), (0.11, 0.07), (0.05, 0.16)], nut, (top[0] + ox, top[1] + oy, top[2] - 0.2), seg=10)


def add_rock(name: str, at, size: float = 0.4, seed: int = 0, hex_color: str = "#c2a577", line: bool = True):
    rnd = random.Random(seed)
    t = (1.0 + 5 ** 0.5) / 2.0
    base = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
            (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
             (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
             (8, 6, 7), (9, 8, 1)]
    verts = []
    for v in base:
        k = size / 1.9 * rnd.uniform(0.75, 1.25)
        verts.append((at[0] + v[0] * k * 1.25, at[1] + v[1] * k, at[2] + max(-0.02, v[2] * k * 0.75 + size * 0.28)))
    return _mesh_obj(name, verts, faces, toon_material(f"TOON_rock_{hex_color[1:]}", hex_color), line=line, smooth=False)


def scatter_pebbles(name: str, x0: float, x1: float, y0: float, y1: float, count: int, seed: int = 0):
    rnd = random.Random(seed)
    for i in range(count):
        add_rock(f"{name}_{i}", (rnd.uniform(x0, x1), rnd.uniform(y0, y1), 0.0), rnd.uniform(0.05, 0.11),
                 seed=seed * 101 + i, hex_color=rnd.choice(("#c2a577", "#b79a6c", "#e9d3a3")), line=i % 3 == 0)


def add_tuft(name: str, at, height: float = 0.32, seed: int = 0):
    rnd = random.Random(seed)
    mat = toon_material("TOON_tuft", "#8c9446")
    for i in range(7):
        a = -0.9 + 0.3 * i + rnd.uniform(-0.1, 0.1)
        h = height * rnd.uniform(0.65, 1.15) * (1.0 - abs(a) * 0.3)
        x = at[0] + 0.035 * (i - 3)
        verts = [(x - 0.022, at[1], at[2]), (x + 0.022, at[1], at[2]), (x + math.sin(a) * h, at[1], at[2] + math.cos(a) * h)]
        _mesh_obj(f"{name}_{i}", verts, [(0, 1, 2)], mat, line=False, smooth=False)


def add_jar(name: str, at, scale: float = 1.0, hex_color: str = "#c0713f"):
    k = scale
    prof = [(0.10, 0.0), (0.21, 0.10), (0.24, 0.24), (0.19, 0.40), (0.09, 0.48), (0.09, 0.56), (0.13, 0.60)]
    _lathe(name, [(r * k, z * k) for r, z in prof], toon_material(f"TOON_jar_{hex_color[1:]}", hex_color), at)
    band = [(0.243, 0.215), (0.243, 0.28)]
    _lathe(f"{name}_band", [(r * k * 1.01, z * k) for r, z in band], toon_material("TOON_jarband", "#f0e2c0"), at)


def add_basket(name: str, at, scale: float = 1.0):
    k = scale
    weave = (toon_material("TOON_weave", "#c08a46"), toon_material("TOON_weave2", "#9c6a33"))
    z, r = 0.0, 0.22
    for i in range(5):
        _lathe(f"{name}_{i}", [(r * k, 0.0), ((r + 0.012) * k, 0.035 * k), ((r + 0.015) * k, 0.07 * k)], weave[i % 2],
               (at[0], at[1], at[2] + z * k))
        z, r = z + 0.07, r + 0.015
    for i in range(4):
        add_rock(f"{name}_load{i}", (at[0] + (i % 2 - 0.5) * 0.2 * k, at[1] + (i // 2 - 0.5) * 0.16 * k, at[2] + 0.30 * k),
                 0.17 * k, seed=i + 5, hex_color="#e3cc9c")


def add_dune(name: str, at, width: float = 20.0, height: float = 3.0, hex_color: str = "#d3ab6b",
             depth: float = None):
    """Kubah pasir (tanpa bagian bawah tanah, supaya Freestyle tidak menggaris bagian tersembunyi)."""
    seg, rings = 40, 8
    depth = width * 0.4 if depth is None else depth
    verts, faces = [], []
    for i in range(rings + 1):
        u = i / rings
        r, z = math.cos(u * math.pi / 2.0), math.sin(u * math.pi / 2.0) ** 1.4
        for k in range(seg):
            a = 2.0 * math.pi * k / seg
            verts.append((width / 2.0 * r * math.cos(a), depth / 2.0 * r * math.sin(a), height * z))
    for i in range(rings):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    obj = _mesh_obj(name, verts, faces, toon_material(f"TOON_dune_{hex_color[1:]}", hex_color))
    obj.location = tuple(at)
    return obj
