"""cerah_world.py — dunia prosedural gaya "3D cerah": tanah, rumput instancing, pohon berdaun, batu, air bergerak,
rumah, pagar, sumur, gunung jauh, dan PENAMPANG TANAH berlapis untuk mode potongan.

Semua benda dibuat dari kode (tanpa aset luar). Benda yang akan dianimasikan punya origin di ALAS-nya.
"""

import math
import random

try:
    import bpy
    from mathutils import Matrix, Vector, noise
except ImportError:  # pragma: no cover
    bpy = None

from . import cerah_look as look
from .compat import ensure_material_nodes
from .toon_world import scatter

TAU = math.tau


def obj(name, verts, faces, mats, *, loc=(0, 0, 0), mat_index=None, smooth=False, parent=None, link=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
        me.materials.append(m)
    if mat_index:
        me.polygons.foreach_set("material_index", mat_index)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    if parent is not None:
        o.parent = parent
    if link:
        bpy.context.scene.collection.objects.link(o)
    return o


def box(name, center, size, m, *, bevel=0.0, loc=None, parent=None):
    """Balok. `center` relatif terhadap `loc` (origin objek; default = tengah alas balok)."""
    sx, sy, sz = (s / 2.0 for s in size)
    if loc is None:
        loc = (center[0], center[1], center[2] - sz)
    cx, cy, cz = (c - o for c, o in zip(center, loc))
    v = [(cx + x * sx, cy + y * sy, cz + z * sz) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)]
    o = obj(name, v, f, m, loc=loc, parent=parent)
    if bevel > 0:
        mod = o.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 2, "ANGLE"
    return o


def _ico(subdiv):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    bm.verts.ensure_lookup_table()
    verts = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return verts, faces


def lumpy(name, center, radii, m, *, rough=0.25, freq=1.6, subdiv=3, seed=0, smooth=False, loc=None, parent=None,
          flat_bottom=None):
    """Bola bergelombang (batu, tajuk, semak, awan). `center` dunia; origin = `loc` (default alas bola)."""
    verts, faces = _ico(subdiv)
    off = Vector((seed * 1.37, seed * 2.11, seed * 0.73))
    if loc is None:
        loc = (center[0], center[1], center[2] - radii[2])
    out = []
    for v in verts:
        k = 1.0 + rough * noise.noise(v * freq + off) * 2.0
        p = Vector((v.x * radii[0] * k, v.y * radii[1] * k, v.z * radii[2] * k)) + Vector(center) - Vector(loc)
        if flat_bottom is not None:
            p.z = max(p.z, flat_bottom)
        out.append(p)
    return obj(name, out, faces, m, loc=loc, smooth=smooth, parent=parent)


# ------------------------------------------------------------------------------------------------ tanah & rumput
def ground(name, x0, x1, y0, y1, *, z=0.0, color="#69b53a", cell=0.7, parent=None):
    """Bidang rumput rata (rata supaya kaki menapak), warna berbercak."""
    nx, ny = max(1, int((x1 - x0) / cell)), max(1, int((y1 - y0) / cell))
    verts = [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, 0.0) for j in range(ny + 1) for i in range(nx + 1)]
    faces = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i)
             for j in range(ny) for i in range(nx)]
    m = look.mat(name, color, rough=0.9, vary=0.30, vary_scale=0.9, bump=0.5, bump_scale=30.0, spec=0.1)
    return obj(name, verts, faces, m, loc=(0, 0, z), parent=parent)


def _blades(name, colors, height, n=7, spread=0.07, seed=0):
    rnd = random.Random(seed)
    verts, faces, idx = [], [], []
    for b in range(n):
        a = rnd.uniform(0, TAU)
        r = rnd.uniform(0, spread)
        bx, by = math.cos(a) * r, math.sin(a) * r
        h = height * rnd.uniform(0.6, 1.25)
        lean = Vector((math.cos(a), math.sin(a), 0)) * h * rnd.uniform(0.15, 0.55)
        side = Vector((-math.sin(a), math.cos(a), 0)) * 0.012
        p0 = Vector((bx, by, 0))
        p1 = p0 + lean * 0.4 + Vector((0, 0, h * 0.65))
        p2 = p0 + lean + Vector((0, 0, h))
        k = len(verts)
        verts += [p0 - side, p0 + side, p1 + side * 0.7, p1 - side * 0.7, p2]
        faces += [(k, k + 1, k + 2, k + 3), (k + 3, k + 2, k + 4)]
        idx += [b % len(colors)] * 2
    mats = [look.mat(f"{name}{i}", c, rough=0.8, vary=0.15, spec=0.15) for i, c in enumerate(colors)]
    o = obj(name, verts, faces, mats, mat_index=idx, link=False)
    return o


def _proto_holder(o):
    """Taruh prototipe di koleksi tersembunyi (tetap bisa di-instance)."""
    col = bpy.data.collections.get("PROTO")
    if col is None:
        col = bpy.data.collections.new("PROTO")
        bpy.context.scene.collection.children.link(col)
    col.objects.link(o)
    o.hide_render = True
    o.hide_viewport = False
    return o


def _area_points(area, count, keep_clear, seed, clump=0.0):
    x0, x1, y0, y1 = area
    rnd = random.Random(seed)
    pts, tries = [], 0
    while len(pts) < count and tries < count * 20:
        tries += 1
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        if clump and noise.noise(Vector((x * 0.6, y * 0.6, seed))) < clump - 0.5:
            continue
        if any((x - cx) ** 2 / (rx * rx) + (y - cy) ** 2 / (ry * ry) < 1.0 for cx, cy, rx, ry in keep_clear):
            continue
        pts.append((x, y))
    return pts


def grass(name, area, *, count=2600, height=0.14, keep_clear=(), seed=0, z=0.0, flowers=90):
    """Rumpun rumput + bunga kecil sebagai instance, bergoyang pelan."""
    proto = _proto_holder(_blades(f"{name}_blade", ("#5fae2c", "#79c93c", "#4c9426"), height, seed=seed))
    out = [scatter(f"{name}_rumput", proto, _area_points(area, count, keep_clear, seed, 0.25), z=z, wind=0.14, seed=seed)]
    for k, col in enumerate(("#ffffff", "#ffd83a", "#ff7aa2")):
        if flowers <= 0:
            break
        v, f = _ico(1)
        head = [(p.x * 0.03, p.y * 0.03, p.z * 0.018 + height * 0.9) for p in v]
        stem = [(-0.006, 0, 0), (0.006, 0, 0), (0, 0, height * 0.9)]
        fl = obj(f"{name}_bunga{k}", head + stem, f + [(len(head), len(head) + 1, len(head) + 2)],
                 look.mat(f"bunga{k}", col, rough=0.6, vary=0.05), link=False)
        out.append(scatter(f"{name}_bunga{k}_s", _proto_holder(fl),
                           _area_points(area, flowers // 3, keep_clear, seed + 11 + k, 0.45), z=z, wind=0.2, seed=seed + k))
    return out


# ------------------------------------------------------------------------------------------------ tumbuhan
def _leaf_proto(name, hexa, size):
    v = [(0, -size, 0), (size * 0.55, -size * 0.2, size * 0.12), (0, size, 0), (-size * 0.55, -size * 0.2, size * 0.12),
         (0, 0, size * 0.04)]
    f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return _proto_holder(obj(name, v, f, look.mat(name, hexa, rough=0.6, vary=0.2, spec=0.25), link=False))


def _limb(name, p0, p1, r0, r1, m, seg=9, parent=None, loc=None):
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a)
    loc = Vector(loc) if loc is not None else p0
    verts = [c + (a * math.cos(i / seg * TAU) + b * math.sin(i / seg * TAU)) * r - loc
             for c, r in ((p0, r0), (p1, r1)) for i in range(seg)]
    faces = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    return obj(name, verts, faces, m, loc=tuple(loc), smooth=True, parent=parent)


def tree(name, x, y, *, h=2.6, r=1.0, z=0.0, seed=0, leaves=900, tones=("#3f8f28", "#58a82f", "#77bf3a")):
    """Pohon rindang: batang bercabang, gumpalan tajuk, dan ratusan daun instance di permukaannya."""
    rnd = random.Random(seed)
    bark = look.mat("kulit_kayu", "#7a5133", rough=0.9, vary=0.3, vary_scale=5, bump=0.8, bump_scale=30)
    root = _limb(f"{name}_batang", (x, y, z), (x + rnd.uniform(-.12, .12), y, z + h * 0.62), r * 0.17, r * 0.10, bark)
    top = Vector((x, y, z + h * 0.62))
    centers = [(Vector((x, y, z + h * 0.98)), r * 0.78)]
    for i in range(4):
        a = i / 4 * TAU + rnd.uniform(-0.4, 0.4)
        c = Vector((x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.62, z + h * rnd.uniform(0.74, 0.92)))
        _limb(f"{name}_dahan{i}", top - Vector((0, 0, h * 0.12)), c, r * 0.07, r * 0.04, bark, parent=root,
              loc=(x, y, z)).matrix_parent_inverse = Matrix.Translation((-x, -y, -z))
        centers.append((c, r * rnd.uniform(0.48, 0.62)))
    core = look.mat(f"tajuk_{tones[0]}", tones[0], rough=0.85, vary=0.35, vary_scale=5, bump=0.9, bump_scale=11, spec=0.1)
    for i, (c, cr) in enumerate(centers):
        o = lumpy(f"{name}_tajuk{i}", c, (cr * 0.86, cr * 0.86, cr * 0.72), core, rough=0.22, freq=2.4, seed=seed + i,
                  smooth=True, parent=root, loc=(x, y, z))
        o.matrix_parent_inverse = Matrix.Translation((-x, -y, -z))
    for t, col in enumerate(tones):
        pts = []
        per = leaves // len(tones)
        for _ in range(per):
            c, cr = centers[rnd.randrange(len(centers))]
            d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0.15 * t, 1))).normalized()
            p = c + Vector((d.x * cr, d.y * cr, d.z * cr * 0.82)) * rnd.uniform(0.92, 1.12)
            pts.append((p.x, p.y, p.z))
        leaf = bpy.data.objects.get(f"daun_{col}") or _leaf_proto(f"daun_{col}", col, 0.085)
        inst = scatter(f"{name}_daun{t}", leaf, pts, scale=(0.75, 1.35), wind=0.10, turn=3.14, seed=seed * 7 + t)
        inst.parent = root
        inst.matrix_parent_inverse = Matrix.Translation((-x, -y, -z))
    return root


def pine(name, x, y, *, h=3.0, r=0.8, z=0.0, seed=0, color="#2f7a33"):
    rnd = random.Random(seed)
    verts, faces = [], []
    tiers, seg = 5, 14
    for t in range(tiers):
        base = h * (0.16 + 0.15 * t)
        rad = r * (1.0 - 0.16 * t)
        k = len(verts)
        for i in range(seg):
            a = i / seg * TAU + t * 0.4
            rr = rad * (1.0 if i % 2 else 0.72) * rnd.uniform(0.9, 1.08)
            verts.append((math.cos(a) * rr, math.sin(a) * rr, base + (0.0 if i % 2 else h * 0.05)))
        verts.append((0, 0, base + h * 0.30))
        faces += [(k + i, k + (i + 1) % seg, k + seg) for i in range(seg)]
    m = look.mat(f"cemara_{color}", color, rough=0.85, vary=0.3, vary_scale=6, bump=0.6, spec=0.1)
    o = obj(name, verts, faces, m, loc=(x, y, z))
    trunk = _limb(f"{name}_batang", (x, y, z), (x, y, z + h * 0.2), r * 0.12, r * 0.10,
                  look.mat("kulit_kayu", "#7a5133", rough=0.9, vary=0.3), parent=o, loc=(x, y, z))
    trunk.matrix_parent_inverse = Matrix.Translation((-x, -y, -z))
    return o


def bush(name, x, y, *, r=0.35, z=0.0, seed=0, color="#4c9a2c"):
    return lumpy(name, (x, y, z + r * 0.55), (r, r, r * 0.75),
                 look.mat(f"semak_{color}", color, rough=0.85, vary=0.35, vary_scale=9, bump=0.9, bump_scale=22),
                 rough=0.28, freq=2.6, seed=seed, smooth=True, loc=(x, y, z), flat_bottom=0.0)


def rock(name, x, y, *, r=0.3, z=0.0, seed=0, color="#8d8a85", squash=0.7):
    return lumpy(name, (x, y, z + r * squash * 0.8), (r, r * 0.9, r * squash),
                 look.mat(f"batu_{color}", color, rough=0.9, vary=0.22, vary_scale=5, bump=0.7, bump_scale=14),
                 rough=0.22, freq=1.3, subdiv=2, seed=seed, loc=(x, y, z))


# ------------------------------------------------------------------------------------------------ air
def water_mat(name="air", deep="#1383b8", light="#49c6dc", *, ripple=1.0, rough=0.07, emit=0.06, haze=1.0):
    """Air berkilau: warna bercampur + normal beriak yang bergerak mengikuti frame."""
    key = f"W_{name}"
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    m = bpy.data.materials.new(key)
    nt = ensure_material_nodes(m)
    nt.nodes.clear()
    out = look._node(nt, "ShaderNodeOutputMaterial")
    bsdf = look._node(nt, "ShaderNodeBsdfPrincipled")
    geo = look._node(nt, "ShaderNodeNewGeometry")
    sc = bpy.context.scene

    def moving(scale, speed):
        n = look._node(nt, "ShaderNodeTexNoise", noise_dimensions="4D")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = 2.0
        nt.links.new(geo.outputs["Position"], n.inputs["Vector"])
        w = n.inputs["W"]
        for f, val in ((sc.frame_start, 0.0), (3600, 3600 / 30.0 * speed)):
            w.default_value = val
            w.keyframe_insert("default_value", frame=f)
        _linear(nt)
        return n.outputs["Fac"]

    big, small = moving(1.1 * ripple, 0.35), moving(4.5 * ripple, 0.9)
    col = look._mix_rgb(nt, look._maprange(nt, big, 0.38, 0.64, 0.0, 1.0), look.lin(deep), look.lin(light))
    foam = look._maprange(nt, small, 0.62, 0.70, 0.0, 0.55)
    col = look._mix_rgb(nt, foam, col, (0.85, 0.95, 1.0))
    nt.links.new(col, bsdf.inputs["Base Color"])
    nt.links.new(col, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = emit
    bsdf.inputs["Roughness"].default_value = rough
    bump = look._node(nt, "ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.25
    nt.links.new(look._math(nt, "ADD", big, look._math(nt, "MULTIPLY", small, 0.35)), bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(look.hazed(nt, bsdf.outputs[0], haze), out.inputs["Surface"])
    return m


def fcurves(idblock):
    """Semua F-curve milik sebuah ID (Blender 4.4+ layered action maupun lama)."""
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, "layers") and len(act.layers):
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                bag = strip.channelbag(ad.action_slot) if ad.action_slot else None
                if bag:
                    out += list(bag.fcurves)
        return out
    return list(act.fcurves)


def _linear(idblock):
    for fc in fcurves(idblock):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def water(name, x0, x1, y0, y1, z, m=None, parent=None):
    return obj(name, [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [(0, 1, 2, 3)], m or water_mat(),
               loc=(0, 0, z), parent=parent)


def disc(name, x, y, z, rx, ry, m, *, seg=48, wobble=0.0, seed=0, parent=None):
    rnd = random.Random(seed)
    v = []
    for i in range(seg):
        a = i / seg * TAU
        k = 1.0 + wobble * (rnd.random() - 0.5)
        v.append((math.cos(a) * rx * k, math.sin(a) * ry * k, 0))
    return obj(name, v, [tuple(range(seg))], m, loc=(x, y, z), parent=parent)


# ------------------------------------------------------------------------------------------------ bangunan
def house(name, x, y, *, w=4.2, d=2.6, h=2.4, z=0.0, wall="#f3e3c3", roof="#c4513a", trim="#fffaf0",
          wood="#a46a3f"):
    """Rumah beratap pelana: papan dinding, lis, pintu, jendela berkaca, cerobong. Depan menghadap -Y."""
    wm = look.mat(f"dinding_{wall}", wall, rough=0.8, vary=0.08, vary_scale=2.5)
    tm = look.mat("lis", trim, rough=0.6, vary=0.0)
    rm = look.mat(f"atap_{roof}", roof, rough=0.55, vary=0.22, vary_scale=7)
    glass = look.mat("kaca", "#21425f", rough=0.05, vary=0.35, vary_scale=0.8, spec=0.9, emit=0.15)
    dm = look.mat(f"kayu_{wood}", wood, rough=0.7, vary=0.25, vary_scale=8)
    root = box(name, (x, y, z + h / 2), (w, d, h), wm, bevel=0.02)

    def child(o):
        o.parent = root
        o.matrix_parent_inverse = Matrix.Translation((-x, -y, -z))
        return o

    for k in range(1, int(h / 0.22)):
        child(box(f"{name}_papan{k}", (x, y - d / 2 - 0.006, z + k * 0.22), (w + 0.01, 0.012, 0.018),
                  look.mat("alur", "#d9c49c", rough=0.9, vary=0.0)))
    rise, over = d * 0.52, 0.28
    gable = [(-w / 2, -d / 2, h), (w / 2, -d / 2, h), (w / 2, 0, h + rise), (-w / 2, 0, h + rise),
             (-w / 2, d / 2, h), (w / 2, d / 2, h)]
    child(obj(f"{name}_pelana", gable, [(0, 3, 4), (1, 5, 2)], wm, loc=(x, y, z)))
    slope = math.atan2(rise, d / 2)
    length = math.hypot(d / 2, rise) + over
    for side in (-1, 1):
        for row in range(7):
            t = (row + 0.5) / 7
            c = Vector((x, y + side * (d / 2 + over * math.cos(slope)) * (1 - t), z + h - over * math.sin(slope)
                        + t * (rise + over * math.sin(slope)) + 0.03 + row * 0.002))
            tile = child(box(f"{name}_genteng{side}{row}", tuple(c), (w + over * 2, length / 7 * 1.12, 0.07), rm,
                             bevel=0.018, loc=tuple(c)))
            tile.rotation_euler = (-side * slope, 0, 0)
    child(box(f"{name}_bubung", (x, y, z + h + rise + 0.07), (w + over * 2 + 0.04, 0.16, 0.11), tm, bevel=0.03))
    child(box(f"{name}_cerobong", (x + w * 0.28, y + d * 0.12, z + h + rise * 0.85), (0.34, 0.34, 0.7),
              look.mat("bata", "#a9553c", rough=0.9, vary=0.3, vary_scale=12), bevel=0.02))
    fy = y - d / 2 - 0.03
    child(box(f"{name}_kusen_pintu", (x - w * 0.22, fy, z + 0.86), (0.92, 0.06, 1.72), tm, bevel=0.015))
    child(box(f"{name}_pintu", (x - w * 0.22, fy - 0.03, z + 0.82), (0.74, 0.05, 1.6), dm, bevel=0.02))
    child(lumpy(f"{name}_gagang", (x - w * 0.22 + 0.25, fy - 0.08, z + 0.8), (0.04, 0.04, 0.04),
                look.mat("kuningan", "#e8c25a", rough=0.3, metal=0.9, vary=0.0), rough=0.0, subdiv=2, smooth=True))
    for k, wx in enumerate((x + w * 0.12, x + w * 0.34)):
        child(box(f"{name}_kusen{k}", (wx, fy, z + 1.35), (0.78, 0.07, 0.94), tm, bevel=0.015))
        child(box(f"{name}_kaca{k}", (wx, fy - 0.03, z + 1.35), (0.62, 0.04, 0.78), glass))
        child(box(f"{name}_palang{k}", (wx, fy - 0.06, z + 1.35), (0.64, 0.02, 0.045), tm))
        child(box(f"{name}_tiang{k}", (wx, fy - 0.06, z + 1.35), (0.045, 0.02, 0.80), tm))
        child(box(f"{name}_pot{k}", (wx, fy - 0.09, z + 0.80), (0.80, 0.16, 0.14), dm, bevel=0.02))
        for j in range(5):
            child(lumpy(f"{name}_tanaman{k}{j}", (wx - 0.3 + j * 0.15, fy - 0.1, z + 0.94), (0.09, 0.08, 0.09),
                        look.mat("semak_pot", "#4c9a2c", rough=0.8, vary=0.3, vary_scale=20), seed=j, smooth=True))
    child(box(f"{name}_teras", (x - w * 0.22, fy - 0.35, z + 0.05), (1.3, 0.72, 0.10), dm, bevel=0.015))
    return root


def fence(name, points, *, h=0.75, step=0.34, z=0.0, color="#b9824f"):
    m = look.mat(f"pagar_{color}", color, rough=0.75, vary=0.25, vary_scale=7)
    out = []
    for s, ((ax, ay), (bx, by)) in enumerate(zip(points, points[1:])):
        d = math.hypot(bx - ax, by - ay)
        n = max(1, int(d / step))
        ang = math.atan2(by - ay, bx - ax)
        for i in range(n + 1):
            px, py = ax + (bx - ax) * i / n, ay + (by - ay) * i / n
            p = box(f"{name}_{s}_{i}", (px, py, z + h / 2), (0.09, 0.05, h), m, bevel=0.02)
            p.rotation_euler.z = ang
            out.append(p)
        for k, hz in enumerate((h * 0.35, h * 0.75)):
            r = box(f"{name}_{s}_palang{k}", ((ax + bx) / 2, (ay + by) / 2, z + hz), (d, 0.035, 0.07), m,
                    loc=((ax + bx) / 2, (ay + by) / 2, z + hz))
            r.rotation_euler.z = ang
            out.append(r)
    return out


def path(name, points, *, spacing=0.52, size=0.25, z=0.012, color="#d8cbb2", seed=0):
    rnd = random.Random(seed)
    m = look.mat(f"pijakan_{color}", color, rough=0.9, vary=0.18, vary_scale=4, bump=0.4)
    out, k = [], 0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        d = math.hypot(bx - ax, by - ay)
        for i in range(max(1, int(d / spacing))):
            t = (i + 0.5) / max(1, int(d / spacing))
            out.append(disc(f"{name}{k}", ax + (bx - ax) * t + rnd.uniform(-.05, .05), ay + (by - ay) * t, z,
                            size * rnd.uniform(0.85, 1.1), size * rnd.uniform(0.7, 0.95), m, seg=9, wobble=0.35, seed=k))
            k += 1
    return out


def well(name, x, y, *, r=0.55, z=0.0, courses=4, seed=0):
    """Sumur batu bundar dengan tiang, atap kecil, dan katrol. Mengembalikan (batu[], bagian_atap[], mulut_air)."""
    rnd = random.Random(seed)
    stones = []
    tones = ("#9b958c", "#88837c", "#aaa296")
    ch = 0.17
    for c in range(courses):
        n = 13
        for i in range(n):
            a = (i + 0.5 * (c % 2)) / n * TAU
            px, py = x + math.cos(a) * r, y + math.sin(a) * r
            s = box(f"{name}_batu{c}_{i}", (px, py, z + c * ch + ch / 2),
                    (0.15, TAU * r / n * 0.94, ch * 0.92 * rnd.uniform(0.9, 1.0)),
                    look.mat(f"sumur{i % 3}", tones[(i + c) % 3], rough=0.9, vary=0.25, vary_scale=8, bump=0.6),
                    bevel=0.03)
            s.rotation_euler.z = a
            stones.append(s)
    top = courses * ch
    wood = look.mat("kayu_sumur", "#8a5a34", rough=0.75, vary=0.3, vary_scale=9)
    roofm = look.mat("atap_sumur", "#c4513a", rough=0.6, vary=0.22, vary_scale=8)
    roof = [box(f"{name}_tiang{s}", (x + s * (r + 0.02), y, z + 0.80), (0.10, 0.10, 1.60), wood, bevel=0.015)
            for s in (-1, 1)]
    roof.append(box(f"{name}_palang", (x, y, z + 1.38), (r * 2 + 0.2, 0.08, 0.08), wood, bevel=0.012))
    for s in (-1, 1):
        t = box(f"{name}_atap{s}", (x, y + s * 0.24, z + 1.74), (r * 2 + 0.52, 0.62, 0.07), roofm, bevel=0.02,
                loc=(x, y + s * 0.24, z + 1.74))
        t.rotation_euler.x = -s * math.radians(34)
        roof.append(t)
    mouth = disc(f"{name}_air", x, y, z + top * 0.55, r - 0.07, r - 0.07, water_mat("air_sumur", "#0b4c78", "#1c7fae"))
    return stones, roof, mouth


def mountains(name, y, *, x0=-60, x1=60, count=11, z=-1.0, seed=0, color="#5d8f62", snow="#eef6ff"):
    rnd = random.Random(seed)
    out = []
    for i in range(count):
        cx = x0 + (x1 - x0) * (i + 0.5) / count + rnd.uniform(-2, 2)
        hh, rr = rnd.uniform(7, 14), rnd.uniform(6, 10)
        seg, rows = 22, 10
        verts, faces, idx = [], [], []
        for j in range(rows):
            t = j / rows
            for k in range(seg):
                a = k / seg * TAU
                nz = noise.noise(Vector((math.cos(a) * 1.7 + i, math.sin(a) * 1.7, t * 4 + seed)))
                rad = rr * (1 - t) ** 0.9 * (1 + 0.45 * nz)
                verts.append((math.cos(a) * rad, math.sin(a) * rad * 0.6, hh * t * (1 + 0.06 * nz)))
        verts.append((0, 0, hh))
        for j in range(rows - 1):
            for k in range(seg):
                a, b = j * seg + k, j * seg + (k + 1) % seg
                faces.append((a, b, b + seg, a + seg))
                idx.append(1 if j >= rows * 0.66 else 0)
        faces += [((rows - 1) * seg + k, (rows - 1) * seg + (k + 1) % seg, rows * seg) for k in range(seg)]
        idx += [1] * seg
        mats = [look.mat(f"gunung_{color}", color, rough=0.95, vary=0.3, vary_scale=0.35, bump=0.6, bump_scale=1.6),
                look.mat("salju", snow, rough=0.8, vary=0.08, vary_scale=1.0)]
        out.append(obj(f"{name}{i}", verts, faces, mats, mat_index=idx, loc=(cx, y + rnd.uniform(-3, 3), z)))
    return out


def hills(name, y, *, x0=-40, x1=40, count=10, z=-0.4, seed=0, color="#4f9a3a"):
    rnd = random.Random(seed)
    return [lumpy(f"{name}{i}", (x0 + (x1 - x0) * (i + 0.5) / count, y + rnd.uniform(-1.5, 1.5), z),
                  (rnd.uniform(3.5, 6), 3.0, rnd.uniform(1.2, 2.6)),
                  look.mat(f"bukit_{color}", color, rough=0.95, vary=0.3, vary_scale=1.2, bump=0.8, bump_scale=5),
                  rough=0.12, seed=seed + i, smooth=True, subdiv=4) for i in range(count)]


# ------------------------------------------------------------------------------------------------ penampang tanah
def strata_mat(name, hexa, *, grain="#000000", grain_amount=0.35, grain_scale=26.0, wave=0.16):
    """Warna lapisan tanah: garis-garis bergelombang halus + butiran."""
    key = f"S_{name}"
    m = bpy.data.materials.get(key)
    if m is not None:
        return m
    m = bpy.data.materials.new(key)
    nt = ensure_material_nodes(m)
    nt.nodes.clear()
    out = look._node(nt, "ShaderNodeOutputMaterial")
    geo = look._node(nt, "ShaderNodeNewGeometry")
    base = look.lin(hexa)
    mapping = look._node(nt, "ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.25, 0.25, 3.5)
    nt.links.new(geo.outputs["Position"], mapping.inputs["Vector"])
    bands = look._noise(nt, mapping.outputs["Vector"], 1.4, 3.0)
    col = look._mix_rgb(nt, look._maprange(nt, bands, 0.38, 0.62, 0.0, 1.0), tuple(c * (1 - wave * 2) for c in base),
                        tuple(min(1, c * (1 + wave * 2)) for c in base))
    vor = look._node(nt, "ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = grain_scale
    nt.links.new(geo.outputs["Position"], vor.inputs["Vector"])
    speck = look._maprange(nt, vor.outputs["Distance"], 0.18, 0.30, grain_amount, 0.0)
    col = look._mix_rgb(nt, speck, col, look.lin(grain))
    # warna rata (tanpa pencahayaan) supaya penampang terbaca seperti diagram
    em = look._node(nt, "ShaderNodeEmission")
    nt.links.new(col, em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def wave_line(x, z0, amp=0.18, freq=0.55, seed=0):
    return z0 + amp * noise.noise(Vector((x * freq, seed * 3.1, 0.37))) * 2.0


def strata(name, x0, x1, y, layers, *, step=0.35, depth=0.6, amp=0.16):
    """Penampang: `layers` = [(z_atas, z_bawah, material, seed)] digambar sebagai pita bergelombang menghadap -Y
    di bidang y. Lapisan berurutan memakai batas yang sama (seed batas = seed lapisan di bawahnya)."""
    out = []
    n = int((x1 - x0) / step) + 1
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    for k, (zt, zb, m, seed) in enumerate(layers):
        top = [wave_line(x, zt, amp if k else 0.0, seed=seed) for x in xs]
        nxt = layers[k + 1][3] if k + 1 < len(layers) else seed + 1
        bot = [wave_line(x, zb, amp, seed=nxt) for x in xs]
        verts = [(x, 0, t) for x, t in zip(xs, top)] + [(x, 0, b) for x, b in zip(xs, bot)]
        faces = [(i, i + n + 1, i + n + 2, i + 1) for i in range(n)]
        out.append(obj(f"{name}{k}", verts, faces, m, loc=(0, y, 0)))
    return out
