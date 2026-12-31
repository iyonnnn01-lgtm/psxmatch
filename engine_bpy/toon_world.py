"""toon_world.py — dunia kartun prosedural (lanjutan toon_kit): foliage ber-instancing + angin, air bergerak,
bangunan/pohon/bukit/jalan setapak yang dibentuk dari parameter, dan tema siap pakai.

    toon.setup(scene)
    ...bangun adegan dan animasikan pemeran (animate_sequence)...
    world.build_theme("taman", seed=3, keep_clear=[(0, 0, 2.0, 1.5)])     # (x, y, jari_x, jari_y) area aksi
    toon.finish(scene, cam)

Panggil SESUDAH animasi pemeran: pose diperbarui ribuan kali, jadi makin sedikit isi scene saat itu makin cepat.
Rumput/bunga/daun = Geometry Nodes instancing (satu mesh dipakai ribuan kali), tanpa garis Freestyle.
Semua acak memakai `seed`, jadi hasilnya sama di setiap mesin render.
"""
import math
import random

try:
    import bpy
except ImportError:  # hanya di dalam Blender
    bpy = None

from . import toon_kit as toon
from .compat import ensure_material_nodes

SKIES = {"pagi": "#bfe3f2", "siang": "#9fd4ee", "sore": "#f7c59f"}
THEMES = {
    "halaman": dict(ground="#8ccb52", grass="#649f3a", leaf=("#4fa443", "#5cb54c", "#469539"), sky="siang"),
    "taman": dict(ground="#93d058", grass="#62a53c", leaf=("#56ad49", "#68bd55", "#4a9c3e"), sky="pagi"),
    "desa": dict(ground="#a3cc55", grass="#769d33", leaf=("#5a9e3c", "#6fb048", "#4c8a34"), sky="sore"),
    "pantai": dict(ground="#f0d9a0", grass="#a9a35a", leaf=("#3f9b4f", "#52ad5c", "#378845"), sky="siang"),
}
FLOWERS = ("#ff6f91", "#ffd23f", "#ffffff", "#8e7dff")


def _mat(hexa: str, flat: bool = False):
    return toon.toon_material(f"TW_{hexa.lstrip('#')}{'_f' if flat else ''}", hexa, flat=flat)


def _obj(name, verts, faces, m, line=True, smooth=False):
    return toon._mesh_obj(name, verts, faces, m, line=line, smooth=smooth)


def inside(x, y, zones) -> bool:
    """(x, y) berada di dalam salah satu elips (cx, cy, rx, ry)."""
    return any(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 < 1.0 for cx, cy, rx, ry in zones)


def sample(area, count: int, keep_clear=(), seed: int = 0, clump: float = 0.0):
    """Titik sebar di area (x0, x1, y0, y1) di luar zona bersih. `clump` > 0 = mengelompok (petak bunga)."""
    x0, x1, y0, y1 = area
    rnd = random.Random(seed)
    pts, centre = [], None
    for i in range(count * 6):
        if len(pts) >= count:
            break
        if clump > 0.0:
            if i % 14 == 0 or centre is None:
                centre = (rnd.uniform(x0, x1), rnd.uniform(y0, y1))
            x, y = centre[0] + rnd.gauss(0.0, clump), centre[1] + rnd.gauss(0.0, clump * 0.6)
        else:
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        if x0 <= x <= x1 and y0 <= y <= y1 and not inside(x, y, keep_clear):
            pts.append((x, y))
    return pts


# ----------------------------------------------------------------------------------------------- instancing
def scatter(name: str, proto, points, *, z: float = 0.0, scale=(0.75, 1.25), wind: float = 0.16, turn: float = 0.5,
            seed: int = 0):
    """Sebar `proto` ke semua titik sebagai instance (Geometry Nodes), bergoyang tertiup angin (tanpa keyframe).
    `points`: (x, y) atau (x, y, z)."""
    if not points:
        return None
    me = bpy.data.meshes.new(name)
    me.from_pydata([(p[0], p[1], p[2] if len(p) > 2 else z) for p in points], [], [])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    toon.noline(ob)
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    node, link = g.nodes.new, g.links.new

    def math_(op, a=None, b=None, c=None):
        n = node("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            elif v is not None:
                link(v, n.inputs[i])
        return n.outputs[0]

    def random_(lo, hi, offset):
        n = node("FunctionNodeRandomValue")
        n.data_type = "FLOAT"
        sockets = {s.name: s for s in n.inputs if s.type in ("VALUE", "INT") and s.enabled}
        sockets["Min"].default_value, sockets["Max"].default_value = lo, hi
        sockets["Seed"].default_value = seed + offset
        return next(s for s in n.outputs if s.enabled)

    gin, gout = node("NodeGroupInput"), node("NodeGroupOutput")
    info = node("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = proto
    inst = node("GeometryNodeInstanceOnPoints")
    link(gin.outputs[0], inst.inputs["Points"])
    link(info.outputs["Geometry"], inst.inputs["Instance"])
    size = node("ShaderNodeCombineXYZ")
    s = random_(scale[0], scale[1], 1)
    for axis in "XYZ":
        link(s, size.inputs[axis])
    link(size.outputs[0], inst.inputs["Scale"])

    time = node("GeometryNodeInputSceneTime")
    pos = node("GeometryNodeInputPosition")
    xyz = node("ShaderNodeSeparateXYZ")
    link(pos.outputs[0], xyz.inputs[0])
    # hembusan: gelombang berjalan sepanjang X dengan kekuatan yang naik-turun
    phase = math_("MULTIPLY_ADD", time.outputs["Seconds"], 2.1, math_("MULTIPLY", xyz.outputs["X"], 0.9))
    gust = math_("MULTIPLY_ADD", math_("SINE", math_("MULTIPLY_ADD", time.outputs["Seconds"], 0.6,
                                                     math_("MULTIPLY", xyz.outputs["Y"], 0.4))), 0.45, 0.65)
    tilt = math_("MULTIPLY", math_("MULTIPLY", math_("SINE", phase), gust), wind)
    euler = node("ShaderNodeCombineXYZ")
    link(tilt, euler.inputs["Y"])
    link(random_(-turn, turn, 2), euler.inputs["Z"])
    to_rot = node("FunctionNodeEulerToRotation")
    link(euler.outputs[0], to_rot.inputs[0])
    rot = node("GeometryNodeRotateInstances")
    link(inst.outputs["Instances"], rot.inputs["Instances"])
    link(to_rot.outputs[0], rot.inputs["Rotation"])
    link(rot.outputs["Instances"], gout.inputs[0])
    ob.modifiers.new("scatter", "NODES").node_group = g
    return ob


def _proto(name, verts, faces, mats, mat_index=None):
    """Prototipe instance: tidak ikut dirender sendiri, tidak digaris."""
    old = bpy.data.objects.get(name)
    if old is not None:
        return old
    o = _obj(name, verts, faces, mats[0], line=False)
    for m in mats[1:]:
        o.data.materials.append(m)
    if mat_index:
        for p, i in zip(o.data.polygons, mat_index):
            p.material_index = i
    o.hide_render = True
    o.hide_viewport = False
    return o


def grass_proto(hexa: str, height: float = 0.17):
    verts, faces = [], []
    for i in range(7):
        a = -0.9 + 0.3 * i
        h = height * (1.0 - abs(a) * 0.3)
        x = 0.032 * (i - 3)
        n = len(verts)
        verts += [(x - 0.02, 0, 0), (x + 0.02, 0, 0), (x + math.sin(a) * h, 0, math.cos(a) * h)]
        faces.append((n, n + 1, n + 2))
    return _proto(f"TW_P_grass_{hexa[1:]}_{height:.2f}", verts, faces, [_mat(hexa)])


def flower_proto(petal: str, stem: str = "#4f8f2f", height: float = 0.2, r: float = 0.05):
    verts = [(-0.006, 0, 0), (0.006, 0, 0), (0.006, 0, height), (-0.006, 0, height)]
    faces, idx = [(0, 1, 2, 3)], [1]
    for k in range(5):
        a = 2 * math.pi * k / 5
        cx, cz = math.cos(a) * r * 0.72, height + math.sin(a) * r * 0.72
        n = len(verts)
        verts += [(cx + math.cos(t) * r * 0.55, -0.004, cz + math.sin(t) * r * 0.55)
                  for t in (2 * math.pi * j / 8 for j in range(8))]
        faces.append(tuple(range(n, n + 8)))
        idx.append(0)
    n = len(verts)
    verts += [(math.cos(2 * math.pi * j / 8) * r * 0.45, -0.009, height + math.sin(2 * math.pi * j / 8) * r * 0.45)
              for j in range(8)]
    faces.append(tuple(range(n, n + 8)))
    idx.append(2)
    core = "#f29a35" if petal != "#ffd23f" else "#8a5a34"
    return _proto(f"TW_P_flower_{petal[1:]}", verts, faces, [_mat(petal, True), _mat(stem), _mat(core, True)], idx)


def leaf_proto(hexa: str, size: float = 0.13):
    pts = [(0, -0.5), (0.34, -0.14), (0.26, 0.26), (0, 0.55), (-0.26, 0.26), (-0.34, -0.14)]
    return _proto(f"TW_P_leaf_{hexa[1:]}", [(x * size, 0, z * size) for x, z in pts], [tuple(range(6))], [_mat(hexa, True)])


def foliage(name, area, *, theme="halaman", grass=700, flowers=140, keep_clear=(), seed=0, z=0.0, wind=0.16):
    """Hamparan rumput + petak bunga di `area` (x0, x1, y0, y1)."""
    pal = THEMES[theme]
    scatter(f"{name}_grass", grass_proto(pal["grass"]), sample(area, grass, keep_clear, seed), z=z, wind=wind, seed=seed)
    for i, color in enumerate(FLOWERS):
        pts = sample(area, flowers // len(FLOWERS), keep_clear, seed + 31 * (i + 1), clump=0.35)
        scatter(f"{name}_fl{i}", flower_proto(color), pts, z=z, wind=wind * 0.8, seed=seed + i)


# ----------------------------------------------------------------------------------------------- bentuk dasar
def _blob(name, center, radii, m, line=True, seg=18, rows=12, noise=0.0, seed=0):
    rnd = random.Random(seed)
    cx, cy, cz = center
    verts = [(cx, cy, cz - radii[2])]
    for i in range(1, rows):
        a = math.pi * i / rows - math.pi / 2
        for k in range(seg):
            b = 2 * math.pi * k / seg
            j = 1.0 + rnd.uniform(-noise, noise)
            verts.append((cx + radii[0] * math.cos(a) * math.cos(b) * j, cy + radii[1] * math.cos(a) * math.sin(b) * j,
                          cz + radii[2] * math.sin(a) * j))
    verts.append((cx, cy, cz + radii[2]))
    top = len(verts) - 1
    ring = lambda i, k: 1 + (i - 1) * seg + k % seg
    faces = [(0, ring(1, k + 1), ring(1, k)) for k in range(seg)]
    faces += [(ring(i, k), ring(i, k + 1), ring(i + 1, k + 1), ring(i + 1, k)) for i in range(1, rows - 1) for k in range(seg)]
    faces += [(ring(rows - 1, k), ring(rows - 1, k + 1), top) for k in range(seg)]
    return _obj(name, verts, faces, m, line=line, smooth=noise == 0.0)


def _box(name, center, size, m, line=True):
    cx, cy, cz = center
    sx, sy, sz = (v / 2 for v in size)
    v = [(cx + x, cy + y, cz + z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return _obj(name, v, f, m, line=line)


def _disc(name, center, rx, ry, m, seg=44, wobble=0.0, seed=0, line=False):
    rnd = random.Random(seed)
    phase = [rnd.uniform(0, 6.3) for _ in range(2)]
    cx, cy, cz = center
    verts = []
    for k in range(seg):
        a = 2 * math.pi * k / seg
        j = 1.0 + wobble * (math.sin(3 * a + phase[0]) + 0.6 * math.sin(5 * a + phase[1]))
        verts.append((cx + rx * j * math.cos(a), cy + ry * j * math.sin(a), cz))
    return _obj(name, verts, [tuple(range(seg))], m, line=line), verts


def tree(name, x, y, *, kind="round", h=2.3, r=1.0, theme="halaman", seed=0, leaves=260):
    """Pohon prosedural: "round", "fruit", "pine", atau "palm"; daun-daun instance bergoyang di tajuk."""
    pal = THEMES[theme]
    rnd = random.Random(seed)
    if kind == "palm":
        toon.add_palm(name, (x, y, 0.0), height=h * 1.45, lean=rnd.uniform(-0.6, 0.6), seed=seed)
        return
    toon._lathe(f"{name}_trunk", [(r * 0.19, 0.0), (r * 0.13, h * 0.3), (r * 0.10, h)], _mat("#8a5a34"), (x, y, 0.0), seg=12)
    pts = []
    if kind == "pine":
        for i in range(3):
            base, rad, tall = h * 0.55 + i * r * 0.55, r * (1.05 - i * 0.25), r * 1.0
            toon._lathe(f"{name}_tier{i}", [(rad, 0.0), (rad * 0.45, tall * 0.55), (0.02, tall)],
                        _mat(pal["leaf"][i % 3]), (x, y, base), seg=14)
    else:
        blobs = [(0, 0, h + r * 0.45, r), (-r * 0.75, -0.1, h + r * 0.05, r * 0.68),
                 (r * 0.75, -0.05, h + r * 0.1, r * 0.72), (0.1, -0.2, h + r * 1.05, r * 0.64)]
        for i, (dx, dy, z, rr) in enumerate(blobs):
            _blob(f"{name}_crown{i}", (x + dx, y + dy, z), (rr, rr * 0.8, rr * 0.78), _mat(pal["leaf"][i % 3]),
                  noise=0.05, seed=seed + i)
            for _ in range(leaves // 4):
                a, b = rnd.uniform(-0.3, 1.2), rnd.uniform(math.pi * 1.05, math.pi * 1.95)   # sisi yang terlihat
                pts.append((x + dx + rr * math.cos(a) * math.cos(b), y + dy + rr * 0.8 * math.cos(a) * math.sin(b) - 0.02,
                            z + rr * 0.78 * math.sin(a)))
        scatter(f"{name}_leaves", leaf_proto(pal["leaf"][(seed + 1) % 3]), pts, wind=0.5, turn=0.9, seed=seed)
        if kind == "fruit":
            for i in range(14):
                p = pts[rnd.randrange(len(pts))]
                _blob(f"{name}_fruit{i}", (p[0], p[1] - 0.05, p[2]), (0.08, 0.08, 0.085), _mat("#e8483c"), seg=10, rows=7)


def house(name, x, y, *, w=4.6, d=2.2, h=2.3, wall="#f6d9a8", roof="#d45a43", roof_kind="gable", windows=2, seed=0):
    """Rumah dari parameter. Muka rumah menghadap -Y. `roof_kind`: "gable", "hip", atau "flat"."""
    _box(f"{name}_wall", (x, y, h / 2), (w, d, h), _mat(wall))
    ow, od = w / 2 + 0.3, d / 2 + 0.25
    if roof_kind == "flat":
        _box(f"{name}_roof", (x, y, h + 0.12), (w + 0.35, d + 0.35, 0.24), _mat(roof))
    else:
        ridge = ow * (0.66 if roof_kind == "hip" else 1.0)
        v = [(x - ow, y - od, h), (x + ow, y - od, h), (x + ow, y + od, h), (x - ow, y + od, h),
             (x - ridge, y, h + d * 0.62), (x + ridge, y, h + d * 0.62)]
        _obj(f"{name}_roof", v, [(0, 1, 5, 4), (2, 3, 4, 5), (1, 2, 5), (3, 0, 4)], _mat(roof))
    front = y - d / 2 - 0.03
    _box(f"{name}_door", (x - w * 0.28, front, h * 0.34), (0.75, 0.06, h * 0.68), _mat("#8a5a34"))
    for i in range(windows):
        wx = x - w * 0.02 + i * (w * 0.46 / max(1, windows - 1) if windows > 1 else 0.0)
        _box(f"{name}_frame{i}", (wx, front, h * 0.56), (0.78, 0.06, 0.74), _mat("#ffffff"))
        _box(f"{name}_glass{i}", (wx, front - 0.035, h * 0.56), (0.62, 0.02, 0.58), _mat("#8fd0f0"), line=False)
        _box(f"{name}_bar{i}", (wx, front - 0.05, h * 0.56), (0.045, 0.02, 0.58), _mat("#ffffff"), line=False)


def hills(name, y, *, x0=-40.0, x1=40.0, height=4.0, color="#7fbf5a", seed=0, z=-0.6):
    """Deretan bukit bergelombang (bidang tegak bersiluet acak halus) untuk latar jauh."""
    rnd = random.Random(seed)
    waves = [(rnd.uniform(0.08, 0.16), rnd.uniform(0, 6.3)), (rnd.uniform(0.22, 0.4), rnd.uniform(0, 6.3))]
    n = 90
    top = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        v = 0.62 + 0.28 * math.sin(waves[0][0] * x + waves[0][1]) + 0.10 * math.sin(waves[1][0] * x + waves[1][1])
        top.append((x, y, height * v))
    verts = top + [(p[0], y, z) for p in top]
    faces = [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)]
    # garis siluet digambar sebagai pita tipis: garis Freestyle pada bidang sebesar ini ikut menembus tanah
    w = 0.0016 * max(20.0, y)
    ink = [(p[0], p[1] - 0.02, p[2]) for p in top] + [(p[0], p[1] - 0.02, p[2] - w) for p in top]
    _obj(f"{name}_ink", ink, faces, _mat("#2f4a2a", True), line=False)
    return _obj(name, verts, faces, _mat(color, True), line=False)


def path_stones(name, points, *, spacing=0.55, size=0.24, color="#d9cbb0", seed=0, z=-0.01):
    """Batu pijakan mengikuti garis patah `points` [(x, y), ...]."""
    rnd = random.Random(seed)
    k = 0
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        for i in range(int(length / spacing)):
            u = (i + 0.5) * spacing / length
            x = a[0] + (b[0] - a[0]) * u + rnd.uniform(-0.05, 0.05)
            yy = a[1] + (b[1] - a[1]) * u + rnd.uniform(-0.05, 0.05)
            _disc(f"{name}_{k}", (x, yy, z + 0.001 * (k % 3)), size * rnd.uniform(0.85, 1.15), size * 0.66, _mat(color, True),
                  seg=14, wobble=0.05, seed=seed + k, line=True)
            k += 1


# ----------------------------------------------------------------------------------------------- air
def water_material(name: str, *, deep="#2f8fd0", light="#59b7e6", foam="#e8fbff", scale: float = 2.2,
                   speed: float = 0.35):
    """Air kartun: dua warna bergelombang + garis pantulan bergerak. Digerakkan driver `frame` (tanpa skrip)."""
    mat = bpy.data.materials.get(name)
    if mat is not None:
        return mat
    mat = bpy.data.materials.new(name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    node, link = nt.nodes.new, nt.links.new
    clock = node("ShaderNodeValue")
    drv = clock.outputs[0].driver_add("default_value").driver
    drv.expression = f"frame*{speed / 30.0:.6f}"
    geo = node("ShaderNodeNewGeometry")
    stretch = node("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (scale, scale * 1.7, scale)
    link(geo.outputs["Position"], stretch.inputs[0])

    def moved(dx, dy):
        shift = node("ShaderNodeCombineXYZ")
        for axis, k in (("X", dx), ("Y", dy)):
            mul = node("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            mul.inputs[1].default_value = k
            link(clock.outputs[0], mul.inputs[0])
            link(mul.outputs[0], shift.inputs[axis])
        add = node("ShaderNodeVectorMath")
        link(stretch.outputs[0], add.inputs[0])
        link(shift.outputs[0], add.inputs[1])
        return add.outputs[0]

    swell = node("ShaderNodeTexNoise")
    swell.inputs["Scale"].default_value = 0.55
    swell.inputs["Detail"].default_value = 1.0
    link(moved(0.9, 0.35), swell.inputs["Vector"])
    ripple = node("ShaderNodeTexVoronoi")
    ripple.feature = "DISTANCE_TO_EDGE"
    ripple.inputs["Scale"].default_value = 1.0
    warp = node("ShaderNodeVectorMath")
    warp.operation = "MULTIPLY_ADD"
    link(swell.outputs["Color"], warp.inputs[0])
    warp.inputs[1].default_value = (0.9, 0.9, 0.0)
    link(moved(-0.5, 0.6), warp.inputs[2])
    link(warp.outputs[0], ripple.inputs["Vector"])

    def step(socket, edge, op="GREATER_THAN"):
        n = node("ShaderNodeMath")
        n.operation = op
        n.inputs[1].default_value = edge
        link(socket, n.inputs[0])
        return n.outputs[0]

    def mix(fac, a, b):
        n = node("ShaderNodeMix")
        n.data_type = "RGBA"
        sockets = [s for s in n.inputs if s.enabled]
        link(fac, sockets[0])
        for sock, val in zip(sockets[1:3], (a, b)):
            if isinstance(val, str):
                sock.default_value = (*toon.lin_hex(val), 1.0)
            else:
                link(val, sock)
        return next(s for s in n.outputs if s.enabled)

    body = mix(step(swell.outputs["Fac"], 0.52), deep, light)
    shine = node("ShaderNodeMath")
    shine.operation = "MULTIPLY"
    link(step(ripple.outputs["Distance"], 0.045, "LESS_THAN"), shine.inputs[0])
    link(step(swell.outputs["Fac"], 0.46), shine.inputs[1])
    em = node("ShaderNodeEmission")
    link(mix(shine.outputs[0], body, foam), em.inputs["Color"])
    out = node("ShaderNodeOutputMaterial")
    link(em.outputs[0], out.inputs["Surface"])
    mat["psx_toon"] = True
    return mat


def duck(name, x, y, z, s=1.0, seed=0, frames=3200):
    """Bebek kecil yang mengapung naik-turun."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    parts = [_blob(f"{name}_body", (0, 0, 0.09 * s), (0.17 * s, 0.11 * s, 0.10 * s), _mat("#ffd23f"), seg=14, rows=9),
             _blob(f"{name}_head", (0.12 * s, 0, 0.23 * s), (0.08 * s, 0.075 * s, 0.078 * s), _mat("#ffd23f"), seg=12, rows=9),
             _blob(f"{name}_beak", (0.21 * s, 0, 0.215 * s), (0.05 * s, 0.035 * s, 0.022 * s), _mat("#f28c28"), seg=10, rows=7),
             _blob(f"{name}_eye", (0.165 * s, -0.062 * s, 0.25 * s), (0.014 * s,) * 3, _mat("#1b1b22", True), line=False, seg=8, rows=6)]
    for p in parts:
        p.parent = root
    for f in range(0, frames + 1, 6):
        u = f / 30.0 + seed
        root.location = (x + 0.12 * math.sin(u * 0.45), y + 0.05 * math.sin(u * 0.7), z + 0.012 * math.sin(u * 2.4))
        root.rotation_euler = (0.04 * math.sin(u * 2.4), 0.03 * math.sin(u * 1.7), 0.35 * math.sin(u * 0.3))
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
    return root


def pond(name, x, y, rx=1.5, ry=0.9, *, theme="halaman", seed=0, ducks=2, z=-0.012):
    """Kolam: air bergerak, tepi batu, teratai, alang-alang bergoyang, dan bebek."""
    rnd = random.Random(seed)
    _disc(f"{name}_water", (x, y, z), rx, ry, water_material("TW_water"), wobble=0.04, seed=seed)
    _, rim = _disc(f"{name}_bed", (x, y, z - 0.004), rx * 1.07, ry * 1.1, _mat("#2a6f9e", True), wobble=0.04, seed=seed)
    for i, (px, py, _) in enumerate(rim[::2]):
        s = rnd.uniform(0.07, 0.14)
        _blob(f"{name}_stone{i}", (px, py, z + s * 0.25), (s * 1.2, s, s * 0.6), _mat(rnd.choice(("#c9c2b4", "#b3ab9c", "#dad3c4"))),
              noise=0.16, seg=9, rows=6, seed=seed + i)
    for i in range(5):
        a, k = rnd.uniform(0, 6.3), rnd.uniform(0.25, 0.7)
        _disc(f"{name}_pad{i}", (x + rx * k * math.cos(a), y + ry * k * math.sin(a), z + 0.006), 0.13, 0.10, _mat("#4fa443", True),
              seg=12, wobble=0.07, seed=i, line=True)
    reeds = []
    for _ in range(46):
        a = rnd.uniform(0.15, math.pi - 0.15)                        # sisi belakang saja, tidak menutupi air
        k = rnd.uniform(1.08, 1.3)
        reeds.append((x + rx * k * math.cos(a), y + ry * k * math.sin(a)))
    scatter(f"{name}_reeds", grass_proto(THEMES[theme]["grass"], 0.42), reeds, wind=0.2, seed=seed)
    for i in range(ducks):
        duck(f"{name}_duck{i}", x + rnd.uniform(-rx, rx) * 0.45, y + rnd.uniform(-ry, ry) * 0.35, z, s=rnd.uniform(0.85, 1.1),
             seed=seed + i * 3)


def sea(name, y0, *, x0=-110.0, x1=110.0, y1=110.0, z=-0.015, foam=True, seed=0):
    """Laut dari garis pantai y0 sampai y1, dengan garis buih di tepi."""
    _obj(f"{name}_water", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)],
         water_material("TW_sea", deep="#1f7fbd", light="#3fa9d8", scale=0.9, speed=0.55), line=False)
    if foam:
        n = 140
        verts = []
        for i in range(n + 1):
            x = -30.0 + 60.0 * i / n
            w = 0.16 * math.sin(x * 1.3 + seed) + 0.07 * math.sin(x * 3.1)
            verts += [(x, y0 + w - 0.12, z + 0.004), (x, y0 + w + 0.12, z + 0.004)]
        _obj(f"{name}_foam", verts, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], _mat("#f4fdff", True), line=False)


# ----------------------------------------------------------------------------------------------- makhluk kecil & tema
def butterflies(name, area, count=4, seed=0, frames=3200):
    """Kupu-kupu yang terbang berkelok dan mengepak."""
    rnd = random.Random(seed)
    x0, x1, y0, y1 = area
    for i in range(count):
        col = _mat(FLOWERS[(i + seed) % len(FLOWERS)], True)
        root = bpy.data.objects.new(f"{name}{i}", None)
        bpy.context.scene.collection.objects.link(root)
        wings = []
        for side in (-1, 1):
            v = [(0, 0, 0), (side * 0.075, 0, 0.055), (side * 0.09, 0, 0.0), (side * 0.055, 0, -0.045)]
            w = _obj(f"{name}{i}_w{side}", v, [(0, 1, 2, 3)], col)
            w.parent = root
            wings.append((w, side))
        cx, cy, cz = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(0.5, 1.6)
        ph = rnd.uniform(0, 6.3)
        for f in range(0, frames + 1, 4):
            u = f / 30.0
            root.location = (cx + 0.9 * math.sin(u * 0.37 + ph), cy + 0.4 * math.sin(u * 0.61 + ph),
                             cz + 0.22 * math.sin(u * 1.7 + ph) + 0.07 * math.sin(u * 6.1))
            root.keyframe_insert("location", frame=f)
            for w, side in wings:
                w.rotation_euler.z = side * (0.15 + 1.0 * abs(math.sin(f * 0.9 + i)))
                w.keyframe_insert("rotation_euler", frame=f)


def build_theme(theme="halaman", *, area=(-6.5, 6.5, -5.0, 7.0), keep_clear=((0.0, 0.0, 2.0, 1.4),), seed=0,
                detail=1.0, ground=True, extras=True, frames=3200):
    """Dunia lengkap satu tema. `area` = daerah berumput, `keep_clear` = elips area aksi yang dibiarkan bersih,
    `detail` mengalikan kepadatan. Susunan latar dibuat untuk bingkai tegak 9:16 (isi penting dalam ±3,5 m dari
    tengah area). Kembali: warna langit tema (untuk `toon.setup(scene, sky_hex=...)`)."""
    pal = THEMES[theme]
    x0, x1, y0, y1 = area
    cx = (x0 + x1) / 2
    rnd = random.Random(seed)
    keep = list(keep_clear)
    if ground:
        _obj("TW_ground", [(-110, -60, -0.03), (110, -60, -0.03), (110, 110, -0.03), (-110, 110, -0.03)], [(0, 1, 2, 3)],
             _mat(pal["ground"], True), line=False)
    water = None
    if theme == "pantai":
        sea("TW_sea", y1 + 1.0, seed=seed)
        for i, (dx, dy) in enumerate(((-2.9, -0.6), (-4.6, 0.2), (2.6, 0.0), (5.0, -0.8))):
            tree(f"TW_palm{i}", cx + dx, y1 + dy, kind="palm", h=2.2, theme=theme, seed=seed + i)
        for i, (x, y) in enumerate(sample(area, 22, keep, seed + 5)):
            toon.add_rock(f"TW_rock{i}", (x, y, 0.0), rnd.uniform(0.08, 0.28), seed=seed + i, hex_color="#b7a98c")
    else:
        water = (cx + 1.7, y1 - 3.4, 1.35, 0.8)
        keep.append((water[0], water[1], water[2] * 1.35, water[3] * 1.5))
        hills("TW_hill_far", 34.0, height=6.5, color="#a9d38a", seed=seed + 1)
        hills("TW_hill_near", 26.0, height=3.6, color="#82bd5f", seed=seed + 2)
        kinds = {"halaman": ("round", "fruit"), "taman": ("round", "fruit", "pine"), "desa": ("round", "pine", "palm")}[theme]
        for i, dx in enumerate((-4.9, -2.7, 3.1, 5.2)):
            tree(f"TW_tree{i}", cx + dx, y1 - rnd.uniform(0.0, 1.0), kind=kinds[i % len(kinds)], h=rnd.uniform(1.9, 2.4),
                 r=rnd.uniform(0.85, 1.1), theme=theme, seed=seed + i)
        if theme == "desa":
            house("TW_rumah0", cx - 2.6, y1 + 3.6, w=3.6, h=2.0, wall="#e9c48d", roof="#a5533d", roof_kind="hip", seed=seed)
            house("TW_rumah1", cx + 3.6, y1 + 5.0, w=4.0, h=2.2, wall="#f3e2bb", roof="#8c4a3a", seed=seed + 1)
        if theme == "taman":
            path_stones("TW_path", [(cx - 3.0, y0 + 1.6), (cx - 2.0, 1.4), (cx - 0.6, y1 - 2.0), (cx + 0.4, y1)], seed=seed)
    for i, (dx, dz, k) in enumerate(((-9.0, 13.0, 1.7), (7.0, 17.0, 2.0), (1.0, 22.0, 1.4))):
        toon.add_cloud(f"TW_cloud{i}", (cx + dx, 40.0 + i * 3.0, dz), k)
    n_grass, n_flower = int(520 * detail), int((200 if theme == "taman" else 110) * detail)
    if theme == "pantai":
        scatter("TW_beachgrass", grass_proto(pal["grass"], 0.14), sample(area, int(90 * detail), keep, seed), seed=seed)
    else:
        foliage("TW_fol", area, theme=theme, grass=n_grass, flowers=n_flower, keep_clear=keep, seed=seed)
    if water:
        pond("TW_pond", water[0], water[1], water[2], water[3], theme=theme, seed=seed + 4)
    if extras and theme != "pantai":
        butterflies("TW_bfly", (x0 + 2, x1 - 2, -0.5, y1 - 1.5), count=4, seed=seed, frames=frames)
    return SKIES[pal["sky"]]
