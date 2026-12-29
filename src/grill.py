"""grill.py — pemanggang dari drum baja: satu model yang berubah langkah demi langkah.

Sumbu drum = X lokal DRUM, depan = -Y, atas = +Z. Sudut phi: y = r*cos(phi), z = r*sin(phi)
(0 = belakang, 90 = atas, 180 = depan, 270 = bawah). Tutup = phi 0..180, badan = 180..360.
"""
import math
import random

import bpy
from mathutils import Vector

from engine_bpy.toon_kit import toon_material, noline, _mesh_obj

R = 0.36          # jari-jari drum
L = 1.15          # panjang drum
H = 0.92          # tinggi sumbu setelah berkaki
RAW, PAINT, INNER, RIM = "#aab8c6", "#434b59", "#7a5a48", "#c3ccd6"


def mat(hexa, flat=False):
    return toon_material(f"G_{hexa.lstrip('#')}{'_f' if flat else ''}", hexa, flat=flat)


def empty(name, loc=(0, 0, 0), parent=None, rot=None):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.parent = parent
    e.location = loc
    if rot is not None:
        e.rotation_euler = rot
    return e


def child(obj, parent, loc=None, rot=None):
    obj.parent = parent
    if loc is not None:
        obj.location = loc
    if rot is not None:
        obj.rotation_euler = rot
    return obj


def mesh(name, verts, faces, m, parent=None, smooth=True, line=True):
    o = _mesh_obj(name, verts, faces, m, line=line, smooth=smooth)
    o.parent = parent
    return o


def box(name, loc, size, m, parent=None, rot=(0, 0, 0), line=True):
    sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
    v = [(x, y, z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh(name, v, f, m, parent, smooth=False, line=line)
    o.location = loc
    o.rotation_euler = rot
    return o


def cyl(name, loc, r, depth, m, parent=None, axis="Z", seg=20, r2=None, line=True, rot=None):
    r2 = r if r2 is None else r2
    v = []
    for zz, rr in ((-depth / 2, r), (depth / 2, r2)):
        for k in range(seg):
            a = 2 * math.pi * k / seg
            c, s = rr * math.cos(a), rr * math.sin(a)
            v.append({"Z": (c, s, zz), "X": (zz, c, s), "Y": (c, zz, s)}[axis])
    f = [(k, (k + 1) % seg, seg + (k + 1) % seg, seg + k) for k in range(seg)]
    f += [tuple(reversed(range(seg))), tuple(range(seg, 2 * seg))]
    o = mesh(name, v, f, m, parent, smooth=False, line=line)
    o.location = loc
    if rot is not None:
        o.rotation_euler = rot
    return o


def ball(name, loc, scale, m, parent=None, seg=16, rows=10, line=True, smooth=True):
    v, f = [], []
    for j in range(rows + 1):
        th = math.pi * j / rows
        for k in range(seg):
            ph = 2 * math.pi * k / seg
            v.append((scale[0] * math.sin(th) * math.cos(ph), scale[1] * math.sin(th) * math.sin(ph), -scale[2] * math.cos(th)))
    for j in range(rows):
        for k in range(seg):
            a, b = j * seg + k, j * seg + (k + 1) % seg
            f.append((a, b, b + seg, a + seg))
    o = mesh(name, v, f, m, parent, smooth=smooth, line=line)
    o.location = loc
    return o


def rock(name, loc, r, m, parent=None, seed=0, line=True):
    rnd = random.Random(seed)
    o = ball(name, loc, (r, r, r * 0.75), m, parent, seg=7, rows=5, smooth=False, line=line)
    for vert in o.data.vertices:
        vert.co *= rnd.uniform(0.72, 1.22)
    return o


def shell(name, x0, x1, phi0, phi1, r, m, parent=None, off=(0, 0, 0), step=7.5):
    """Selimut silinder sebagian (satu lapis)."""
    n = max(2, int(round((phi1 - phi0) / step)))
    v, f = [], []
    for i in range(n + 1):
        a = math.radians(phi0 + (phi1 - phi0) * i / n)
        for x in (x0, x1):
            v.append((x + off[0], r * math.cos(a) + off[1], r * math.sin(a) + off[2]))
    for i in range(n):
        f.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    return mesh(name, v, f, m, parent)


def cap(name, x, phi0, phi1, r, m, parent=None, off=(0, 0, 0), step=7.5):
    """Tutup ujung drum (sektor lingkaran)."""
    n = max(3, int(round((phi1 - phi0) / step)))
    v = [(x + off[0], off[1], off[2])]
    for i in range(n + 1):
        a = math.radians(phi0 + (phi1 - phi0) * i / n)
        v.append((x + off[0], r * math.cos(a) + off[1], r * math.sin(a) + off[2]))
    full = (phi1 - phi0) >= 359.9
    f = [(0, i + 1, i + 2) for i in range(n)]
    o = mesh(name, v, f, m, parent, smooth=False, line=not full)
    if full:        # garis tepi saja (tanpa garis jari-jari dari tiap segitiga)
        o.data.clear_geometry()
        o.data.from_pydata(v[1:-1], [], [tuple(range(n))])
        noline_off(o)
    return o


def noline_off(o):
    col = bpy.data.collections.get("NOLINE")
    if col and o.name in col.objects:
        col.objects.unlink(o)


def arc_band(name, x, phi0, phi1, r, width, thick, m, parent=None, off=(0, 0, 0)):
    """Rusuk drum: pita timbul."""
    a = shell(name, x - width / 2, x + width / 2, phi0, phi1, r + thick, m, parent, off)
    return a


def key_vis(objs, keys):
    """keys: [(frame, tampak)] — berlaku juga untuk semua anak."""
    for o in objs:
        for t in [o, *o.children_recursive]:
            for f, on in keys:
                t.hide_render = not on
                t.hide_viewport = not on
                t.keyframe_insert(data_path="hide_render", frame=f)
                t.keyframe_insert(data_path="hide_viewport", frame=f)


def key(o, f, **vals):
    for k, v in vals.items():
        setattr(o, k, v)
        o.keyframe_insert(data_path=k, frame=f)


def paint_material(name):
    """Material cat yang warnanya bisa dianimasikan (baja mentah -> hitam)."""
    m = toon_material(name, RAW)
    mul = next(n for n in m.node_tree.nodes if n.type == "VECT_MATH" and n.operation == "SCALE")
    return m, mul


def paint_key(mul, f, hexa):
    from engine_bpy.toon_kit import lin_hex
    mul.inputs[0].default_value = lin_hex(hexa)
    mul.inputs[0].keyframe_insert("default_value", frame=f)


def oriented(name, parent, x, phi_deg, r):
    """Empty di permukaan drum dengan Z lokal = keluar."""
    a = math.radians(phi_deg)
    n = Vector((0.0, math.cos(a), math.sin(a)))
    e = empty(name, (x, n.y * r, n.z * r), parent)
    xl = Vector((1.0, 0.0, 0.0))
    yl = n.cross(xl).normalized()
    if yl.z < 0 or (abs(yl.z) < 1e-6 and yl.y < 0):
        yl, xl = -yl, -xl
    from mathutils import Matrix
    e.rotation_euler = Matrix(((xl.x, yl.x, n.x), (xl.y, yl.y, n.y), (xl.z, yl.z, n.z))).to_euler()
    return e


# ------------------------------------------------------------------ drum
def build_drum(prefix, parent, paint_mats=None):
    """Drum utuh (6 pita cat). Mengembalikan daftar objek."""
    out = []
    edges = [-L / 2 + L * i / 6 for i in range(7)]
    for i in range(6):
        pm = paint_mats[i] if paint_mats else mat(RAW)
        out.append(shell(f"{prefix}_band{i}", edges[i], edges[i + 1], 0, 360, R, pm, parent, step=9))
    for x, pm in ((-L / 2, paint_mats[0] if paint_mats else mat(RAW)), (L / 2, paint_mats[5] if paint_mats else mat(RAW))):
        out.append(cap(f"{prefix}_cap{x:+.0f}", x, 0, 360, R, pm, parent, step=9))
        out.append(shell(f"{prefix}_lip{x:+.0f}", x - 0.022, x + 0.022, 0, 360, R + 0.016, mat(RIM), parent, step=9))
        out.append(cap(f"{prefix}_bung{x:+.0f}", x * 1.006, 0, 360, 0.05, mat(RIM), parent, off=(0, 0, 0.19), step=30))
    for x in (-0.19, 0.19):
        out.append(shell(f"{prefix}_rib{x:+.2f}", x - 0.018, x + 0.018, 0, 360, R + 0.012, mat(RIM), parent, step=9))
    return out


def build_grill(name, at=(0.0, 0.0)):
    g = {}
    root = empty(name, (at[0], at[1], 0.0))
    drum = empty(f"{name}_DRUM", (0, 0, H), root)
    g.update(root=root, drum=drum)

    paints, muls = zip(*(paint_material(f"G_paint{i}") for i in range(6)))
    g["paint_muls"] = muls
    g["whole"] = build_drum(f"{name}_whole", drum, paints)

    # ---------- badan bawah: seperempat depan (bisa disembunyikan = potongan) dan seperempat belakang
    black, g["shell_mul"] = paint_material("G_shellpaint")       # bisa membara (dianimasikan)
    g["shell_mul"].inputs[0].default_value = __import__("engine_bpy.toon_kit", fromlist=["x"]).lin_hex(PAINT)
    inner, rim = mat(INNER), mat(RIM)
    low_front, low_back, lid = [], [], []
    ri = R - 0.018
    for tag, p0, p1, dst in (("lf", 180, 270, low_front), ("lb", 270, 360, low_back)):
        dst.append(shell(f"{name}_{tag}_out", -L / 2, L / 2, p0, p1, R, black, drum))
        dst.append(shell(f"{name}_{tag}_in", -L / 2 + 0.02, L / 2 - 0.02, p0, p1, ri, inner, drum))
        for x in (-L / 2, L / 2):
            dst.append(cap(f"{name}_{tag}_cap{x:+.0f}", x, p0, p1, R, black, drum))
            dst.append(shell(f"{name}_{tag}_lip{x:+.0f}", x - 0.022, x + 0.022, p0, p1, R + 0.016, rim, drum))
        for x in (-0.19, 0.19):
            dst.append(arc_band(f"{name}_{tag}_rib{x:+.2f}", x, p0, p1, R, 0.036, 0.012, rim, drum))
    for x in (-L / 2 + 0.02, L / 2 - 0.02):       # dinding dalam ujung
        low_back.append(cap(f"{name}_incap{x:+.2f}", x, 180, 360, ri, inner, drum))
    # bibir potongan (tepi atas badan) supaya garis belahan jelas
    low_front.append(box(f"{name}_rimF", (0, -R + 0.009, 0.0), (L, 0.02, 0.022), rim, drum))
    low_back.append(box(f"{name}_rimB", (0, R - 0.009, 0.0), (L, 0.02, 0.022), rim, drum))

    # ---------- tutup (pivot di tepi belakang)
    pivot = empty(f"{name}_LID", (0, R, 0.0), drum)
    off = (0, -R, 0)
    lid.append(shell(f"{name}_lid_out", -L / 2, L / 2, 0, 180, R, black, pivot, off))
    lid.append(shell(f"{name}_lid_in", -L / 2 + 0.02, L / 2 - 0.02, 0, 180, ri, inner, pivot, off))
    for x in (-L / 2, L / 2):
        lid.append(cap(f"{name}_lid_cap{x:+.0f}", x, 0, 180, R, black, pivot, off))
        lid.append(cap(f"{name}_lid_incap{x:+.0f}", x * 0.96, 0, 180, ri, inner, pivot, off))
        lid.append(shell(f"{name}_lid_lip{x:+.0f}", x - 0.022, x + 0.022, 0, 180, R + 0.016, rim, pivot, off))
    for x in (-0.19, 0.19):
        lid.append(arc_band(f"{name}_lid_rib{x:+.2f}", x, 0, 180, R, 0.036, 0.012, rim, pivot, off))
    lid.append(box(f"{name}_lid_rimF", (0, -2 * R + 0.009, 0.0), (L, 0.02, 0.022), rim, pivot))
    lid.append(box(f"{name}_lid_rimB", (0, -0.009, 0.0), (L, 0.02, 0.022), rim, pivot))
    g.update(low_front=low_front, low_back=low_back, lid=lid, pivot=pivot)

    # ---------- engsel
    hinge = mat("#f0b73a")
    hinges = []
    for i, x in enumerate((-0.34, 0.34)):
        h = empty(f"{name}_hinge{i}", (x, R + 0.02, 0.0), drum)
        box(f"{name}_hplate{i}a", (0, 0.004, 0.052), (0.15, 0.028, 0.085), hinge, h)
        box(f"{name}_hplate{i}b", (0, 0.004, -0.052), (0.15, 0.028, 0.085), hinge, h)
        cyl(f"{name}_hpin{i}", (0, 0.02, 0.0), 0.022, 0.19, mat("#d8dee6"), h, axis="X")
        for dz in (0.066, -0.066):
            ball(f"{name}_hbolt{i}{dz:+.2f}", (0.04, 0.022, dz), (0.014, 0.012, 0.014), mat("#59606c"), h, seg=8, rows=6)
        hinges.append(h)
    g["hinges"] = hinges

    # ---------- pegangan kayu (anak tutup)
    a = math.radians(152)
    hy, hz = R * math.cos(a), R * math.sin(a)
    handle = empty(f"{name}_HANDLE", (0, hy - R - 0.055, hz + 0.028), pivot)
    wood = mat("#d79a54")
    cyl(f"{name}_grip", (0, -0.012, 0.0), 0.036, 0.40, wood, handle, axis="X")
    for x in (-0.205, 0.205):
        cyl(f"{name}_gripend{x:+.0f}", (x, -0.012, 0.0), 0.042, 0.02, mat("#a86c31"), handle, axis="X")
    for x in (-0.16, 0.16):
        box(f"{name}_stub{x:+.0f}", (x, 0.032, -0.012), (0.035, 0.085, 0.035), mat("#8d96a3"), handle)
    g["handle"] = handle

    # ---------- termometer (anak tutup)
    a = math.radians(137)
    therm = oriented(f"{name}_THERM", pivot, 0.33, 137, R + 0.03)
    therm.location.y -= R
    cyl(f"{name}_tbody", (0, 0, 0), 0.098, 0.045, mat("#d8dee6"), therm)
    cyl(f"{name}_tface", (0, 0, 0.026), 0.082, 0.006, mat("#fffaf0", True), therm)
    for ang0, col in ((52, "#3d8bea"), (-22, "#45b95a"), (-96, "#e8483c")):
        v = []
        for i in range(7):
            t = math.radians(90 + ang0 + 68 * i / 6)
            v += [(0.074 * math.cos(t), 0.074 * math.sin(t), 0.031), (0.054 * math.cos(t), 0.054 * math.sin(t), 0.031)]
        mesh(f"{name}_tzone{ang0}", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(6)], mat(col, True),
             therm, smooth=False, line=False)
    needle = empty(f"{name}_needle", (0, 0, 0.038), therm)
    box(f"{name}_needlebar", (0, 0.030, 0), (0.012, 0.068, 0.006), mat("#1f1a18", True), needle, line=False)
    cyl(f"{name}_needlehub", (0, 0, 0.002), 0.014, 0.008, mat("#1f1a18", True), needle, line=False)
    g.update(therm=therm, needle=needle)

    # ---------- ventilasi: cakram berlubang yang bisa diputar
    vents = {}
    for tag, x, phi, pv in (("top", -0.30, 101, pivot), ("bot", -0.33, 214, drum)):
        base = oriented(f"{name}_vent_{tag}", pv, x, phi, R + 0.012)
        if pv is pivot:
            base.location.y -= R
        cyl(f"{name}_vhole_{tag}", (0, 0, 0.0), 0.104, 0.012, mat("#8f99a8"), base)
        disc = empty(f"{name}_vdisc_{tag}", (0, 0, 0.022), base)
        cyl(f"{name}_vplate_{tag}", (0, 0, 0), 0.098, 0.018, mat("#e3e8ee"), disc)
        for k in range(3):
            t = 2 * math.pi * k / 3 + 0.5
            cyl(f"{name}_vh_{tag}{k}", (0.052 * math.cos(t), 0.052 * math.sin(t), 0.012), 0.027, 0.006,
                mat("#2a2320", True), disc, line=False)
        box(f"{name}_vknob_{tag}", (0, 0, 0.022), (0.075, 0.022, 0.024), mat("#e8483c"), disc)
        vents[tag] = (base, disc)
    g["vents"] = vents

    # ---------- kaki (anak root; skala Z mengikuti tinggi sumbu)
    pipe = mat("#8d96a3")
    legs = []
    for i, (x, y) in enumerate(((-0.45, -0.23), (-0.45, 0.23), (0.45, -0.23), (0.45, 0.23))):
        leg = empty(f"{name}_leg{i}", (x, y, 0.0), root)
        cyl(f"{name}_legpipe{i}", (0, 0, 0.3225), 0.034, 0.645, pipe, leg)
        cyl(f"{name}_legfoot{i}", (0, 0, 0.014), 0.05, 0.028, mat("#59606c"), leg)
        legs.append(leg)
    g["legs"] = legs

    # ---------- roda + poros
    axle = empty(f"{name}_AXLE", (0.45, 0.0, 0.13), root)
    g["axlebar"] = cyl(f"{name}_axlebar", (0, 0, 0), 0.022, 0.66, mat("#d8dee6"), axle, axis="Y")
    wheels = []
    for i, y in enumerate((-0.32, 0.32)):
        w = empty(f"{name}_wheel{i}", (0, y, 0), axle)
        cyl(f"{name}_tire{i}", (0, 0, 0), 0.135, 0.075, mat("#2f2c33"), w, axis="Y")
        cyl(f"{name}_hub{i}", (0, 0, 0), 0.062, 0.09, mat("#e8483c"), w, axis="Y")
        for k in range(3):
            box(f"{name}_spoke{i}{k}", (0, 0, 0), (0.19, 0.082, 0.018), mat("#d8dee6"), w, rot=(0, k * math.pi / 3, 0))
        cyl(f"{name}_cap{i}", (0, 0, 0), 0.028, 0.105, mat("#f0b73a"), w, axis="Y")
        wheels.append(w)
    g.update(axle=axle, wheels=wheels)

    # ---------- arang (dua keadaan), abu, jeruji arang, lubang, kaleng abu
    coals = empty(f"{name}_COALS", (0, 0, -R + 0.075), drum)
    dark, lit = [], []
    rnd = random.Random(7)
    for i in range(46):
        x = -0.47 + 0.94 * ((i * 0.618) % 1.0)
        y = rnd.uniform(-0.19, 0.19)
        r = rnd.uniform(0.042, 0.062)
        z = 0.012 + 0.95 * max(0.0, abs(y) - 0.11) + (0.035 if i % 3 == 0 else 0.0)
        dark.append(rock(f"{name}_coal{i}", (x, y, z), r, mat("#2b2624" if i % 4 else "#453c38"), coals, seed=i))
        col = ("#ff5a1f", "#ff8f1f", "#e8361c", "#ffc12e")[i % 4]
        lit.append(rock(f"{name}_ember{i}", (x, y, z), r, mat(col, True), coals, seed=i))
    g.update(coals=coals, coals_dark=dark, coals_lit=lit)

    ash = empty(f"{name}_ASH", (0, 0, -R + 0.03), drum)
    for i in range(70):
        x = -0.50 + 1.0 * ((i * 0.618) % 1.0)
        y = rnd.uniform(-0.21, 0.21)
        z = 1.0 * max(0.0, abs(y) - 0.12) + rnd.uniform(0.0, 0.035) + (i % 5) * 0.012
        rock(f"{name}_ash{i}", (x, y, z), rnd.uniform(0.038, 0.062), mat("#cdc9c0" if i % 3 else "#aaa59c"), ash, seed=100 + i)
    g["ash"] = ash

    grate_low = empty(f"{name}_GRATELOW", (0, 0, -R + 0.075), drum)
    for i in range(11):
        cyl(f"{name}_lbar{i}", (-0.50 + 0.10 * i, 0, 0.0), 0.011, 0.46, mat("#f0b73a"), grate_low, axis="Y")
    for y in (-0.23, 0.23):
        cyl(f"{name}_lrail{y:+.0f}", (0, y, 0.0), 0.014, 1.04, mat("#f0b73a"), grate_low, axis="X")
    g["grate_low"] = grate_low

    holes = []
    for i, (x, y) in enumerate(((-0.33, -0.08), (-0.11, 0.07), (0.11, -0.08), (0.33, 0.07), (0.0, 0.0), (-0.22, 0.02),
                                (0.22, 0.02))):
        holes.append(cyl(f"{name}_hole{i}", (x, y, -ri + 0.012 + abs(y) * 0.10), 0.038, 0.012, mat("#14100e", True), drum))
    g["holes"] = holes

    can = empty(f"{name}_CAN", (0, 0, -R - 0.14), drum)
    cyl(f"{name}_canbody", (0, 0, 0), 0.15, 0.19, mat("#c9d3dd"), can)
    cyl(f"{name}_canlip", (0, 0, 0.098), 0.162, 0.022, mat("#9aa5b2"), can)
    cyl(f"{name}_canlabel", (0, 0, -0.005), 0.153, 0.085, mat("#e8483c"), can)
    for x in (-0.12, 0.12):
        box(f"{name}_canstrap{x:+.0f}", (x * 1.22, 0, 0.14), (0.02, 0.03, 0.15), mat("#59606c"), can)
    g["can"] = can

    # ---------- jeruji pemanggang: dua penyangga + batang
    steel = mat("#e3e8ee")
    supports = []
    for y in (-ri + 0.035, ri - 0.035):
        s = empty(f"{name}_support{y:+.2f}", (0, y, -0.062), drum)
        box(f"{name}_sup{y:+.2f}", (0, 0, 0), (L - 0.07, 0.05, 0.03), mat("#f0b73a"), s)
        supports.append(s)
    bars = []
    for i in range(10):
        x = -0.50 + i * (1.0 / 9)
        bars.append(cyl(f"{name}_bar{i}", (x, 0, -0.034), 0.014, 2 * ri - 0.035, steel, drum, axis="Y"))
    g.update(supports=supports, bars=bars)

    # ---------- rak papan di depan
    planks = []
    for i in range(3):
        p = empty(f"{name}_plank{i}", (0, -R - 0.075 - i * 0.083, -0.035), drum)
        box(f"{name}_plankb{i}", (0, 0, 0), (L - 0.02, 0.076, 0.032), mat(("#e0a862", "#cf9150", "#e0a862")[i]), p)
        planks.append(p)
    brackets = empty(f"{name}_brackets", (0, -R - 0.14, -0.10), drum)
    for x in (-0.44, 0.44):
        box(f"{name}_brk{x:+.0f}", (x, 0.04, -0.025), (0.035, 0.30, 0.025), mat("#59606c"), brackets, rot=(math.radians(22), 0, 0))
    g.update(planks=planks, brackets=brackets)
    return g


# ------------------------------------------------------------------ makanan & benda lepas
def steak(name, loc, burnt=False, parent=None, s=1.0):
    root = empty(name, loc, parent)
    meat = "#342824" if burnt else "#d24b41"
    fat = "#8d857f" if burnt else "#ffe2cf"
    ball(f"{name}_fat", (0, 0.012, -0.004), (0.155 * s, 0.112 * s, 0.030 * s), mat(fat), root)
    ball(f"{name}_meat", (-0.006, -0.008, 0.006), (0.138 * s, 0.096 * s, 0.033 * s), mat(meat), root)
    if burnt:
        rnd = random.Random(len(name))
        for i in range(7):
            ball(f"{name}_ash{i}", (rnd.uniform(-0.08, 0.08) * s, rnd.uniform(-0.055, 0.055) * s, 0.037 * s),
                 (0.015 * s, 0.012 * s, 0.006 * s), mat("#bdb8b0", True), root, seg=8, rows=5, line=False)
    else:
        for i, x in enumerate((-0.05, 0.0, 0.05)):
            box(f"{name}_mark{i}", (x * s, -0.008, 0.040 * s), (0.012 * s, 0.12 * s, 0.004), mat("#8c2f27", True), root,
                rot=(0, 0, 0.6), line=False)
    return root


def cone(name, loc, r, h, m, parent=None, line=False):
    seg = 9
    v = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), 0.0) for k in range(seg)]
    v += [(r * 0.15, 0, h * 0.62), (-r * 0.05, 0, h)]
    f = [(k, (k + 1) % seg, seg) for k in range(seg)]
    f += [(seg, seg + 1, 0), (seg, seg // 2, seg + 1)]
    o = mesh(name, v, f, m, parent, smooth=False, line=line)
    o.location = loc
    return o


def flames(name, points, f0, f1, size=0.2, parent=None, seed=1):
    """Lidah api berkedip di titik-titik `points` selama [f0, f1]."""
    rnd = random.Random(seed)
    out = []
    for i, p in enumerate(points):
        root = empty(f"{name}_{i}", p, parent)
        s = size * rnd.uniform(0.75, 1.25)
        cone(f"{name}_o{i}", (0, 0, 0), s * 0.36, s, mat("#ff7a1f", True), root, line=True)
        cone(f"{name}_i{i}", (0, -s * 0.12, 0), s * 0.20, s * 0.62, mat("#ffd23f", True), root)
        for f in list(range(f0, f1, 4)) + [f1]:
            k = rnd.uniform(0.7, 1.3)
            key(root, f, scale=(2.0 - k, 2.0 - k, k), rotation_euler=(0, rnd.uniform(-0.22, 0.22), 0))
        key_vis([root], [(0, False), (f0, True), (f1, False)])
        out.append(root)
    return out


def puffs(name, origin, f0, f1, every=7, rise=0.7, color="#f2f2f2", size=0.07, seed=4, parent=None, spread=0.25):
    """Gumpalan asap kartun naik berulang."""
    rnd = random.Random(seed)
    life = 24
    n = 0
    for f in range(f0, f1, every):
        o = empty(f"{name}_{n}", origin, parent)
        m = mat(color, True)
        for i, (dx, dz, k) in enumerate(((0.0, 0.0, 1.0), (-0.9, -0.3, 0.72), (0.85, -0.15, 0.66))):
            ball(f"{name}_{n}_{i}", (dx * size, 0.01 * i, dz * size), (size * k, size * 0.8 * k, size * k), m, o,
                 seg=12, rows=8)
        x = origin[0] + rnd.uniform(-spread, spread)
        key(o, f, location=(x, origin[1], origin[2]), scale=(0.35, 0.35, 0.35))
        key(o, f + life // 2, location=(x + 0.07, origin[1], origin[2] + rise * 0.6), scale=(1.15, 1.15, 1.15))
        key(o, f + life, location=(x - 0.04, origin[1], origin[2] + rise), scale=(0.1, 0.1, 0.1))
        key_vis([o], [(0, False), (f, True), (f + life, False)])
        n += 1
