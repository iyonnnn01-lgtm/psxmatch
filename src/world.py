"""Dunia "air hujan sampai ke sumur": halaman, penampang tanah, sumur, studio saringan."""
import math
import random
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

from engine_bpy import cerah_anim as anim
from engine_bpy import cerah_look as look
from engine_bpy import cerah_world as world
from engine_bpy.choreo import facing, hands, looks, path, reach_report, work
from engine_bpy.pose_kit import animate_sequence
from src.cast import build_cast

WELL = (1.6, 0.52)
PANCI = (-0.08, -0.05)
GELAS = (0.38, -0.40)
STUDIO = Vector((60.0, 0.0, 0.0))
CUT = [(0, (4.6, -7.6, 5.4), (0.6, 1.0, 0.8), 30),
       (42, (2.4, -5.3, 2.5), (0.9, 0.5, 0.8), 34),
       (89, (-0.5, -5.6, 2.1), (0.4, 0.7, 1.15), 33),
       (135, (0.2, -7.8, 3.0), (0.3, 1.4, 1.9), 28),
       (170, (0.9, -9.4, 3.5), (0.2, 1.3, 1.9), 27),
       (205, (-0.6, -8.4, 2.8), (0.0, 0.8, 1.0), 30),
       (258, (-0.4, -12.6, -1.5), (-0.1, 0.0, -2.2), 35),
       (335, (-1.7, -12.0, -2.8), (-0.6, 0.0, -2.9), 36),
       (378, (-0.2, -10.6, -3.6), (-0.1, 0.0, -3.5), 37),
       (415, (0.5, -11.0, -3.3), (0.5, 0.0, -3.1), 38),
       (452, (2.4, -8.6, -1.6), (1.3, 0.0, -2.0), 38),
       (488, (2.3, -8.8, -2.6), (1.35, 0.0, -2.9), 36),
       (520, (2.6, -7.0, 0.3), (1.25, 0.1, -0.6), 35),
       (539, (0.6, -5.0, 1.8), (1.15, 0.5, 0.95), 36),
       (540, tuple(STUDIO + Vector((2.4, -6.4, 2.8))), tuple(STUDIO + Vector((0, 0, 1.3))), 40),
       (600, tuple(STUDIO + Vector((-0.6, -5.8, 2.1))), tuple(STUDIO + Vector((0, 0, 1.2))), 42),
       (659, tuple(STUDIO + Vector((-1.8, -5.3, 1.7))), tuple(STUDIO + Vector((0, 0, 1.05))), 44),
       (660, (-1.3, -4.1, 1.8), (0.35, 0.2, 0.62), 34),
       (708, (0.8, -4.3, 2.0), (0.30, 0.1, 0.62), 34),
       (749, (2.8, -7.6, 4.4), (0.40, 0.7, 0.70), 30)]


def _parent(objs, root):
    bpy.context.view_layer.update()
    for o in objs:
        if o is None:
            continue
        mw = o.matrix_world.copy()
        o.parent = root
        o.matrix_parent_inverse = root.matrix_world.inverted()
        o.matrix_basis = mw


def _empty(name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    bpy.context.scene.collection.objects.link(e)
    return e


def _rope(name, p0, p1, f0, f1, mat, r=0.018):
    """Tali dari p0(f) ke p1(f)."""
    o = world.box(name, (0, 0, 0), (r, r, 1.0), mat, loc=(0, 0, 0))
    for f in range(f0, f1):
        a, b = Vector(p0(f)), Vector(p1(f))
        o.location = (a + b) / 2
        o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
        o.scale = (1.0, 1.0, max(0.01, (b - a).length))
        for d in ("location", "rotation_euler", "scale"):
            o.keyframe_insert(d, frame=f)
    anim.show(o, f0, f1)
    return o


def _bucket(name, loc):
    wood = look.mat("ember", "#8f5c33", rough=0.6, vary=0.25, vary_scale=12)
    seg = 18
    prof = [(0.115, -0.13), (0.145, 0.13)]
    v = [(math.cos(i / seg * math.tau) * r, math.sin(i / seg * math.tau) * r, z) for r, z in prof for i in range(seg)]
    f = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)] + [tuple(range(seg))[::-1]]
    o = world.obj(name, v, f, wood, loc=loc)
    water = world.disc(f"{name}_air", 0, 0, 0.09, 0.13, 0.13, world.water_mat("air_ember", "#1b7fb0", "#55c8e8"),
                       seg=18, parent=o)
    iron = look.mat("besi", "#4a4f57", rough=0.4, metal=0.7, vary=0.1)
    for z in (-0.07, 0.07):
        band = [(math.cos(i / seg * math.tau) * r, math.sin(i / seg * math.tau) * r, zz)
                for r, zz in ((0.132 + z * 0.115, z - 0.014), (0.136 + z * 0.115, z + 0.014)) for i in range(seg)]
        world.obj(f"{name}_ring{z}", band, f[:seg], iron, parent=o)
    return o, water


def _halaman(total):
    back = [world.ground("rumput_belakang", -34, 34, 0.0, 42, color="#62ac34")]
    front = _empty("depan")
    fg = world.ground("rumput_depan", -18, 18, -16, 0.0, color="#62ac34")
    well_zone = (WELL[0], WELL[1], 0.9, 0.8)
    clear = [well_zone, (-0.55, 0.9, 0.55, 0.45), (0.72, 0.55, 0.45, 0.4), (-3.4, 6.6, 2.7, 2.2),
             (PANCI[0] + 0.1, PANCI[1] - 0.1, 0.75, 0.62)]
    g_back = world.grass("belakang", (-7, 7, 0.15, 9), count=2300, height=0.13, keep_clear=clear, seed=2, flowers=150)
    g_front = world.grass("depan", (-6, 6, -6.5, -0.15), count=1700, height=0.13, keep_clear=clear, seed=5, flowers=120)
    steps = world.path("pijakan", [(-2.9, 5.0), (-1.5, 2.6), (0.4, 1.4), (1.2, 1.2)], seed=3)
    steps_f = world.path("pijakan_depan", [(-0.9, -5.6), (-0.2, -3.0), (0.2, -0.7)], seed=9)
    _parent([fg] + g_front + steps_f, front)
    world.house("rumah", -3.4, 6.8, w=4.4, d=2.8, h=2.5)
    world.fence("pagar", [(-12, 10.5), (-6, 10.0), (0, 10.6), (7, 10.0), (12, 10.6)])
    for i, (x, y, h, r, s) in enumerate(((3.9, 5.6, 3.3, 1.35, 1), (-6.6, 4.2, 3.0, 1.2, 2), (6.4, 9.0, 3.6, 1.5, 3),
                                          (1.3, 12.5, 3.8, 1.6, 4), (-9.5, 11.5, 3.6, 1.5, 5))):
        world.tree(f"pohon{i}", x, y, h=h, r=r, seed=s, leaves=1000)
    rnd = random.Random(8)
    for i in range(26):
        x = -22 + i * 1.7 + rnd.uniform(-0.5, 0.5)
        world.pine(f"cemara{i}", x, rnd.uniform(15, 20), h=rnd.uniform(2.6, 4.6), r=rnd.uniform(0.7, 1.1), seed=i)
    for i, (x, y, r) in enumerate(((2.9, 1.7, 0.34), (3.4, 2.3, 0.22), (-2.7, 1.6, 0.26), (3.1, -2.4, 0.3),
                                    (-3.2, -1.9, 0.24))):
        o = world.rock(f"batu{i}", x, y, r=r, seed=i)
        if y < 0:
            _parent([o], front)
    for i, (x, y, r) in enumerate(((2.8, 3.2, 0.5), (3.6, 3.6, 0.38), (-1.2, 7.4, 0.5), (-5.6, 7.4, 0.55),
                                    (4.9, 1.2, 0.42), (-4.4, 1.4, 0.5))):
        world.bush(f"semak{i}", x, y, r=r, seed=i)
    world.hills("bukit", 27, x0=-36, x1=36, count=11, seed=3)
    world.mountains("gunung", 52, count=9, seed=7)
    # penampang turun: tanah depan "dibuka"
    for f in range(208, 240):
        u = anim._smooth((f - 208) / 30.0)
        front.location = (0, -2.5 * u, -16.0 * u)
        front.keyframe_insert("location", frame=f)
    for o in [fg] + g_front + steps_f:
        anim.show(o, 0, 240, children=False)
        anim.show(o, 660, None, children=False)
    front.location = (0, 0, 0)
    front.keyframe_insert("location", frame=660)
    for fc in world.fcurves(front):
        for kp in fc.keyframe_points:
            if kp.co.x >= 238:
                kp.interpolation = "CONSTANT"


def _bawah_tanah():
    soil = world.strata_mat
    layers = [(0.0, -0.28, soil("humus", "#4a2f1c", grain="#1d1209"), 1),
              (-0.28, -1.45, soil("tanah", "#93592f", grain="#5a3317"), 2),
              (-1.45, -2.80, soil("pasir", "#dcae5f", grain="#8a6428", grain_scale=34.0), 3),
              (-2.80, -4.25, soil("kerikil", "#8f8274", grain="#d9d2c4", grain_amount=0.9, grain_scale=9.0), 4),
              (-4.25, -5.90, soil("akuifer", "#6d6258", grain="#b9b0a2", grain_amount=0.8, grain_scale=11.0), 5),
              (-5.90, -7.10, soil("lempung", "#8b3f30", grain="#5b241b"), 6),
              (-7.10, -13.0, soil("batuan", "#4d3b3a", grain="#2a1f20", grain_scale=7.0), 7)]
    world.strata("lapis", -14, 16, 0.002, layers)
    # air tanah: naik mengisi lapisan di atas lempung
    water = world.obj("air_tanah", [(-14, 0, 0), (16, 0, 0), (16, 0, 1.5), (-14, 0, 1.5)], [(0, 1, 2, 3)],
                      _air_datar("akuifer", "#1e86c8", "#67d3ef", 0.74), loc=(0, -0.012, -5.88))
    for f in range(300, 392):
        water.scale = (1, 1, max(0.02, anim._smooth((f - 300) / 90.0)))
        water.keyframe_insert("scale", frame=f)
    anim.show(water, 300)
    _gali()
    for i, px in enumerate((-2.9, -1.3, 0.2)):
        pts = [(px, -0.08, -0.2), (px + 0.22, -0.08, -1.4), (px - 0.12, -0.08, -2.7), (px + 0.18, -0.08, -3.9),
               (px + 0.05, -0.08, -4.75)]
        anim.flow(f"resap{i}_", pts, 238 + i * 8, 428, size=0.13, spacing=0.62, speed=1.15, color="#bfefff")


def _gali():
    """"Digali jadi sumur": bor berputar turun, dinding batu menyusul, lalu air tanah masuk."""
    x = WELL[0]
    f0, f1, dalam = 428, 458, 5.0
    z_bor = {f: -dalam * anim._smooth((f - f0) / float(f1 - f0)) for f in range(f0, f1 + 1)}
    lubang = world.box("lubang", (x, -0.02, -dalam / 2), (0.72, 0.004, dalam), look.glow("lubang", "#23170f", 1.0),
                       loc=(x, -0.02, 0.0))
    for f, z in z_bor.items():
        lubang.scale = (1, 1, max(0.004, -z / dalam))
        lubang.keyframe_insert("scale", frame=f)
    anim.show(lubang, f0)
    tones = ("#a8a094", "#8f887d", "#bdb5a8")
    for i in range(25):
        z = -0.1 - i * 0.2
        muncul = next(f for f, zz in z_bor.items() if zz <= z + 0.02 or f == f1) + 2
        for sisi in (-1, 1):
            o = world.box(f"dinding_sumur{sisi}{i}", (x + sisi * 0.43, -0.03, z), (0.14, 0.03, 0.185),
                          look.glow(f"batu_p{i % 3}", tones[(i * 2 + sisi) % 3], 0.85), bevel=0.01)
            anim.pop(o, muncul, dur=6)
    # mata bor kuning
    seg = 12
    v = [(math.cos(i / seg * math.tau) * 0.30, math.sin(i / seg * math.tau) * 0.12, 0.34) for i in range(seg)]
    v += [(0.0, 0.0, -0.10)]
    sisi = [(i, seg, (i + 1) % seg) for i in range(seg)]
    bor = world.obj("bor", v, sisi + [tuple(range(seg))], [look.glow("bor_a", "#ffd21f", 1.0),
                    look.glow("bor_b", "#e0a800", 1.0)], mat_index=[i % 2 for i in range(seg)] + [0])
    batang = world.box("bor_batang", (x, -0.09, 0.8), (0.07, 0.03, 1.0), look.glow("bor_b", "#e0a800", 1.0),
                       loc=(x, -0.09, 0.3), parent=None)
    for f, z in z_bor.items():
        bor.location = (x, -0.10, z + 0.06)
        bor.rotation_euler = (0, 0, f * 0.9)
        bor.keyframe_insert("location", frame=f)
        bor.keyframe_insert("rotation_euler", frame=f)
        batang.location = (x, -0.09, z + 0.36)
        batang.scale = (1, 1, max(0.05, -z + 0.2))
        batang.keyframe_insert("location", frame=f)
        batang.keyframe_insert("scale", frame=f)
    anim.show(bor, f0, f1 + 4)
    anim.show(batang, f0, f1 + 4)
    for n, f in enumerate(range(f0 + 2, f1, 4)):
        anim.particles(f"galian{n}_", (x, -0.16, z_bor[f]), f, n=9, color="#b07a46", speed=(0.4, 1.0),
                       up=(1.0, 2.2), size=0.055, life=13, seed=40 + n, emit=0.35)
    air = world.obj("air_lubang", [(-0.36, 0, 0), (0.36, 0, 0), (0.36, 0, 0.7), (-0.36, 0, 0.7)], [(0, 1, 2, 3)],
                    _air_datar("lubang", "#1e86c8", "#7be0f5", 1.0), loc=(x, -0.045, -5.0))
    for f in range(456, 474):
        air.scale = (1, 1, max(0.02, anim.ease_out_back((f - 456) / 17.0, 1.4)))
        air.keyframe_insert("scale", frame=f)
    anim.show(air, 456)


def _air_datar(name, deep, light, alpha):
    """Air untuk penampang: tanpa pencahayaan, sedikit tembus pandang, bergerak."""
    m = bpy.data.materials.new(f"AD_{name}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = look._node(nt, "ShaderNodeOutputMaterial")
    geo = look._node(nt, "ShaderNodeNewGeometry")
    tex = look._node(nt, "ShaderNodeTexNoise", noise_dimensions="4D")
    tex.inputs["Scale"].default_value = 1.7
    nt.links.new(geo.outputs["Position"], tex.inputs["Vector"])
    for f, v in ((0, 0.0), (750, 9.0)):
        tex.inputs["W"].default_value = v
        tex.inputs["W"].keyframe_insert("default_value", frame=f)
    col = look._mix_rgb(nt, look._maprange(nt, tex.outputs["Fac"], 0.42, 0.62, 0.0, 1.0), look.lin(deep), look.lin(light))
    em = look._node(nt, "ShaderNodeEmission")
    nt.links.new(col, em.inputs["Color"])
    tr = look._node(nt, "ShaderNodeBsdfTransparent")
    mix = look._node(nt, "ShaderNodeMixShader")
    mix.inputs[0].default_value = alpha
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _cuaca(sun):
    rnd = random.Random(4)
    grey = look.mat("awan_hujan", "#aab7c8", rough=1.0, vary=0.12, vary_scale=1.5, emit=0.18, haze=0.3)
    for i, (x, y, z, s) in enumerate(((-2.9, 2.6, 4.7, 1.0), (0.4, 3.4, 5.2, 1.25), (3.1, 2.4, 4.6, 0.95),
                                       (-1.2, 5.2, 5.6, 1.1), (2.0, 5.6, 5.4, 1.0))):
        root = _empty(f"awan{i}", (x, y, z))
        parts = [world.lumpy(f"awan{i}_{k}", (x + dx * s, y, z + dz * s), (r * s, r * s * 0.8, r * s * 0.75), grey,
                             rough=0.12, seed=i * 5 + k, smooth=True)
                 for k, (dx, dz, r) in enumerate(((-0.75, 0.0, 0.55), (0.0, 0.22, 0.75), (0.72, 0.02, 0.52),
                                                  (0.25, -0.12, 0.55), (-0.3, -0.12, 0.55)))]
        _parent(parts, root)
        start = 72 + i * 5
        for f in range(start, 340):
            u = anim.ease_out_back((f - start) / 26.0, 1.1)
            root.location = (x + (1 - u) * (7 if x > 0 else -7) + 0.12 * math.sin(f / 40 + i), y, z)
            root.keyframe_insert("location", frame=f)
        for p in parts:
            anim.show(p, start, 340, children=False)
    anim.falling("hujan", (-4.6, 4.8, 0.3, 5.0), 4.6, 0.05, 102, 336, count=170, speed=6.5, length=0.3,
                 width=0.014, color="#d7efff", seed=12)
    for i in range(34):
        f = 112 + i * 4 + rnd.randrange(3)
        p = (rnd.uniform(-2.8, 3.2), rnd.uniform(0.25, 3.0), 0.02)
        anim.ring(f"riak{i}", p, f, r0=0.02, r1=0.26, life=14, thick=0.07)
    for f, e in ((0, 3.4), (74, 3.4), (112, 1.9), (470, 1.9), (505, 3.4)):
        sun.data.energy = e
        sun.data.keyframe_insert("energy", frame=f)


def _sumur():
    stones, roof, mouth = world.well("sumur", *WELL, r=0.50, courses=4, seed=2)
    anim.assemble(stones, 3, stagger=0.8, dur=13, offset=(0.0, 0.0, 2.4), jitter=0.7, seed=5)
    anim.assemble(roof, 44, stagger=3.0, dur=14, offset=(0.0, -0.4, 2.2), jitter=0.4, seed=6)
    anim.pop(mouth, 62)
    for i, (dx, dy) in enumerate(((-0.45, -0.25), (0.5, -0.2), (0.1, -0.5))):
        anim.particles(f"debu{i}_", (WELL[0] + dx, WELL[1] + dy, 0.06), 30 + i * 12, n=10, color="#d9c9a0",
                       speed=(0.4, 1.1), up=(0.5, 1.5), size=0.045, life=15, seed=i, emit=0.0)


def _studio():
    o = STUDIO
    dark = look.glow("studio_dinding", "#15273f", 1.0)
    floor = look.glow("studio_lantai", "#24405f", 1.0)
    line = look.glow("studio_garis", "#5f86ad", 1.0)
    world.box("s_belakang", tuple(o + Vector((0, 9, 7))), (44, 0.1, 30), dark)
    world.box("s_lantai", tuple(o + Vector((0, 0, -0.06))), (44, 18, 0.1), floor)
    for i in range(-14, 15):
        world.box(f"s_gx{i}", tuple(o + Vector((i * 0.9, 0, -0.005))), (0.012, 18, 0.004), line)
    for j in range(-10, 10):
        world.box(f"s_gy{j}", tuple(o + Vector((0, j * 0.9, -0.005))), (44, 0.012, 0.004), line)
    rnd = random.Random(15)

    def half(name, z0, z1, r, mat, seg=28):
        """Setengah silinder (sisi depan terpotong rata) — terbaca sebagai potongan botol."""
        a = [math.pi * i / seg for i in range(seg + 1)]
        v = [(math.cos(t) * r, math.sin(t) * r, z) for z in (z0, z1) for t in a]
        n = seg + 1
        f = [(i, i + 1, n + i + 1, n + i) for i in range(seg)] + [(0, n, n + seg, seg), tuple(range(n, 2 * n))]
        return world.obj(name, v, f, mat, loc=tuple(o))

    glass_in = look.glow("botol_dalam", "#2c557a", 1.0)
    rim = look.glow("botol_tepi", "#6fe4ff", 1.1)
    half("botol_isi", 1.05, 2.75, 0.62, glass_in).location = tuple(o + Vector((0, 0.04, 0)))
    for k, (z0, z1, col, grain, gs) in enumerate(((1.10, 1.52, "#e3bd74", "#9a7a3c", 40.0),
                                                   (1.52, 1.95, "#c99548", "#7d5a23", 22.0),
                                                   (1.95, 2.30, "#9b9084", "#dcd5c8", 9.0))):
        m = world.strata_mat(f"saring{k}", col, grain=grain, grain_amount=0.8, grain_scale=gs)
        layer = half(f"saring{k}", z0, z1, 0.58, m)
        anim.pop(layer, 546 + k * 9, hide=True)
    for s in (-1, 1):
        world.box(f"tepi{s}", tuple(o + Vector((s * 0.635, -0.01, 1.9))), (0.035, 0.02, 1.72), rim)
    world.box("tepi_bawah_l", tuple(o + Vector((-0.40, -0.01, 1.04))), (0.47, 0.02, 0.035), rim)
    world.box("tepi_bawah_r", tuple(o + Vector((0.40, -0.01, 1.04))), (0.47, 0.02, 0.035), rim)
    world.box("leher", tuple(o + Vector((0, 0.02, 0.93))), (0.30, 0.04, 0.22), glass_in)
    for s in (-1, 1):
        world.box(f"leher_tepi{s}", tuple(o + Vector((s * 0.165, -0.01, 0.93))), (0.03, 0.02, 0.24), rim)
        world.box(f"gelas_tepi{s}", tuple(o + Vector((s * 0.42, -0.01, 0.34))), (0.03, 0.02, 0.68), rim)
    world.box("gelas_alas", tuple(o + Vector((0, -0.01, 0.02))), (0.87, 0.02, 0.035), rim)
    clean = world.obj("gelas_air", [(-0.40, 0, 0), (0.40, 0, 0), (0.40, 0, 0.52), (-0.40, 0, 0.52)], [(0, 1, 2, 3)],
                      _air_datar("gelas", "#2aa3dc", "#9beaff", 0.92), loc=tuple(o + Vector((0, -0.005, 0.04))))
    for f in range(560, 660):
        clean.scale = (1, 1, max(0.03, (f - 560) / 99.0))
        clean.keyframe_insert("scale", frame=f)
    # tetes kotor masuk, tetes bersih keluar, kuman ikut lolos
    dirty = [look.glow("kotor_a", "#8a5a2c", 0.9), look.glow("kotor_b", "#b98b4e", 0.9)]
    ico_v, ico_f = world._ico(2)

    def drops(name, mats, x, y0, z0, z1, f0, f1, n, size, dur=16, spread=0.3):
        for i in range(n):
            d = world.obj(f"{name}{i}", [Vector((p.x, p.y, p.z * 1.4)) * size * rnd.uniform(0.8, 1.2) for p in ico_v],
                          ico_f, mats[i % len(mats)])
            start = f0 + int(i * (f1 - f0 - dur) / max(1, n - 1))
            px = x + rnd.uniform(-spread, spread)
            for k in range(dur + 1):
                u = k / dur
                d.location = o + Vector((px * (1 - u * 0.4), y0, z0 + (z1 - z0) * u * u))
                d.keyframe_insert("location", frame=start + k)
            anim.show(d, start, start + dur)

    drops("kotor", dirty, 0.0, -0.08, 3.35, 2.34, 556, 659, 34, 0.05, dur=17)
    drops("bersih", [look.glow("bersih", "#aef0ff", 1.0)], 0.0, -0.08, 0.86, 0.10, 578, 659, 20, 0.035, dur=11,
          spread=0.03)
    germ_m = look.glow("kuman", "#ff4d5e", 1.0)
    germs = []
    for i in range(3):
        g = world.obj(f"kuman{i}", [p * (0.095 if k % 3 == 0 else 0.062) for k, p in enumerate(ico_v)], ico_f, germ_m)
        start = 604 + i * 12
        for f in range(start, 660):
            t = (f - start) / 36.0
            z = 2.55 - min(1.0, t) * 2.15
            g.location = o + Vector((-0.20 + 0.20 * i + 0.05 * math.sin(f * 0.35 + i), -0.12, z))
            g.rotation_euler = (f * 0.07, f * 0.11, 0)
            g.keyframe_insert("location", frame=f)
            g.keyframe_insert("rotation_euler", frame=f)
        anim.show(g, start, 660)
        germs.append(g)


def _uap(name):
    """Putih tembus pandang untuk uap."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = look._node(nt, "ShaderNodeOutputMaterial")
    em = look._node(nt, "ShaderNodeEmission")
    em.inputs["Color"].default_value = (*tuple(look.lin("#f4fbff"))[:3], 1.0)
    tr = look._node(nt, "ShaderNodeBsdfTransparent")
    mix = look._node(nt, "ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.55
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _silinder(name, r0, r1, z0, z1, mats, seg=24, loc=(0, 0, 0), alas=True):
    v = [(math.cos(i / seg * math.tau) * r, math.sin(i / seg * math.tau) * r, z)
         for r, z in ((r0, z0), (r1, z1)) for i in range(seg)]
    f = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    if alas:
        f.append(tuple(range(seg))[::-1])
    return world.obj(name, v, f, mats, loc=loc)


def _rebus():
    """"Rebus dulu sebelum diminum": panci jatuh ke tungku, api menyala, air mendidih, lalu segelas air."""
    px, py = PANCI
    rnd = random.Random(31)
    for i in range(3):
        a = math.tau * (i / 3.0) + 0.5
        o = world.rock(f"tungku{i}", px + 0.25 * math.cos(a), py + 0.25 * math.sin(a), r=0.11, seed=60 + i,
                       color="#6f6a66", squash=1.0)
        anim.show(o, 660)
    kayu = look.mat("kayu_bakar", "#6e4526", rough=0.8, vary=0.3, vary_scale=14)
    for i, a in enumerate((0.3, 1.9, 4.2)):
        o = world.box(f"kayu{i}", (px, py, 0.035), (0.46, 0.065, 0.065), kayu, bevel=0.02, loc=(px, py, 0.035))
        o.rotation_euler = (0, 0, a)
        anim.show(o, 660)
    api = [look.glow("api_luar", "#ff6a1a", 1.15), look.glow("api_dalam", "#ffd42a", 1.25)]
    for i in range(9):
        a = math.tau * i / 9.0
        inti = i % 3 == 0
        r = 0.05 if inti else 0.13
        o = _silinder(f"api{i}", 0.065 if not inti else 0.08, 0.001, 0.0, 0.22 if not inti else 0.17,
                      api[1 if inti else 0], seg=8, loc=(px + r * math.cos(a), py + r * math.sin(a), 0.05))
        start = 674 + i % 4
        for f in range(start, 750):
            k = anim.ease_out_back((f - start) / 9.0) * (1.0 + 0.28 * math.sin(f * 1.1 + i * 2.3))
            o.scale = (max(0.01, k),) * 3
            o.keyframe_insert("scale", frame=f)
        anim.show(o, start)
    logam = look.mat("panci", "#5b6472", rough=0.32, metal=0.75, vary=0.08)
    bibir = look.mat("panci_bibir", "#aab4c2", rough=0.25, metal=0.8, vary=0.05)
    panci = _silinder("panci", 0.21, 0.24, 0.0, 0.25, logam, loc=(px, py, 0.24))
    cincin = _silinder("panci_tepi", 0.245, 0.255, 0.235, 0.265, bibir, loc=(0, 0, 0), alas=False)
    gagang = [world.box(f"panci_gagang{s}", (s * 0.29, 0, 0.19), (0.10, 0.05, 0.035), bibir, loc=(0, 0, 0))
              for s in (-1, 1)]
    air = world.disc("panci_air", 0, 0, 0.225, 0.232, 0.232, world.water_mat("air_panci", "#1d7fb5", "#6fd2ee"),
                     seg=28, parent=panci)
    for o in [cincin] + gagang:
        o.parent = panci
    anim.drop(panci, 672, height=1.6, fall=9, squash=0.18, hide=False)
    for o in [panci, cincin, air] + gagang:
        anim.show(o, 662, children=False)
    ico_v, ico_f = world._ico(2)
    gelembung = look.glow("gelembung", "#eafdff", 1.0)
    for i in range(26):
        o = world.obj(f"didih{i}", [p * 0.032 for p in ico_v], ico_f, gelembung)
        start = 688 + i * 2 + rnd.randrange(3)
        bx, by = rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.10)
        for k in range(10):
            u = k / 9.0
            o.location = (px + bx, py + by, 0.465 + 0.07 * math.sin(math.pi * u))
            o.scale = (0.4 + 1.1 * u,) * 3
            o.keyframe_insert("location", frame=start + k)
            o.keyframe_insert("scale", frame=start + k)
        anim.show(o, start, start + 10)
    uap = _uap("uap")
    for i in range(16):
        o = world.obj(f"uap{i}", [p * 0.085 for p in ico_v], ico_f, uap, smooth=True)
        start = 692 + i * 4
        bx, by = rnd.uniform(-0.10, 0.10), rnd.uniform(-0.08, 0.08)
        life = 24
        for k in range(life + 1):
            u = k / life
            o.location = (px + bx + 0.10 * math.sin(k * 0.22 + i), py + by, 0.56 + 0.85 * u)
            o.scale = (max(0.01, (0.5 + 1.3 * u) * (1.0 - u ** 3)),) * 3
            o.keyframe_insert("location", frame=start + k)
            o.keyframe_insert("scale", frame=start + k)
        anim.show(o, start, start + life)
    # segelas air matang untuk "diminum"
    gx, gy = GELAS
    kaca = look.glow("gelas_tepi_k", "#e9fbff", 0.9)
    isi = _silinder("minum_air", 0.075, 0.088, 0.015, 0.19, _air_datar("minum", "#2aa3dc", "#9beaff", 0.9),
                    loc=(gx, gy, 0.0))
    mulut = _silinder("minum_bibir", 0.098, 0.102, 0.235, 0.255, kaca, loc=(gx, gy, 0.0), alas=False)
    dasar = _silinder("minum_dasar", 0.082, 0.086, 0.0, 0.018, kaca, loc=(gx, gy, 0.0))
    for o in (isi, mulut, dasar):
        anim.pop(o, 716, dur=10)
    anim.arrow("tunjuk_gelas", (gx, gy, 0.34), 718, 750, length=0.42)


def _petani(rig, errors):
    wx, wy = WELL
    stand = (0.72, 0.56)
    xy, speed = path([(0, 438, (-0.55, 0.9)), (478, 659, stand), (660, 749, stand)])
    face = facing([(0, (0.9, -3.0)), (100, (-0.3, -3.0)), (478, (wx, wy)), (660, (stand[0] - 0.4, -4.0))], xy, speed)
    look_at = looks([(0, (wx, wy, 0.5)), (92, (0.2, 1.5, 6.0)), (150, (0.6, -2.5, 0.2)), (212, (0.6, -0.8, -1.5)),
                     (478, (wx, wy, 0.9)), (662, (stand[0], -5.0, 1.5))], default=(0.0, -6.0, 1.5))

    def pull(phase):
        def point(f):
            k = (f - 482) / 18.0 + phase
            return Vector((1.08, wy - 0.10, 1.02 + 0.12 * math.sin(k * math.tau)))
        return point

    def held(f):
        return Vector((stand[0], stand[1] - 0.36, 0.92 + 0.012 * math.sin(f / 7.0)))

    tasks = [(478, 552, "R", pull(0.0), 16), (478, 552, "L", pull(0.5), 16),
             (652, 750, "R", lambda f: held(f) + Vector((-0.15, 0, 0.02)), 8),
             (652, 750, "L", lambda f: held(f) + Vector((0.15, 0, 0.02)), 8)]
    animate_sequence(rig, [work(0, 749, xy=xy, face=face, speed=speed, look=look_at, hands=hands(tasks),
                                nods=(70, 700), errors=errors)])
    return tasks, pull, held


def _tali_ember(pull, held):
    wx, wy = WELL
    rope_m = look.mat("tali", "#d9b878", rough=0.9, vary=0.2, vary_scale=30)
    pulley = (wx, wy - 0.02, 1.36)

    def bucket_at(f):
        """di penampang: turun ke air, terisi, ditarik sampai di atas bibir sumur."""
        if f < 462:
            return Vector((wx, -0.12, -0.35))
        if f < 486:
            return Vector((wx, -0.12, -0.35 - 4.15 * anim._smooth((f - 462) / 24.0)))
        if f < 494:
            return Vector((wx, -0.12, -4.5 - 0.10 * math.sin((f - 486) / 8.0 * math.pi)))
        u = anim._smooth((f - 494) / 42.0)
        return Vector((wx, -0.12 + 0.30 * anim._smooth((f - 522) / 16.0), -4.5 + 5.42 * u))

    bucket, water = _bucket("ember", tuple(bucket_at(460)))
    for f in range(460, 545):
        bucket.location = bucket_at(f)
        bucket.keyframe_insert("location", frame=f)
    anim.show(bucket, 460, 545)
    anim.show(water, 488, 545, children=False)
    _rope("tali_turun", lambda f: pulley, lambda f: bucket_at(f) + Vector((0, 0, 0.14)), 460, 545, rope_m)
    _rope("tali_tarik", lambda f: pulley, lambda f: pull(0.0)(f) if f > 486 else (1.12, wy - 0.1, 1.0), 478, 545,
          rope_m)
    held_b, _ = _bucket("ember_dipegang", tuple(held(660)))
    for f in range(660, 750):
        held_b.location = held(f) + Vector((0, 0, -0.06))
        held_b.keyframe_insert("location", frame=f)
    anim.show(held_b, 660)
    for i in range(5):
        anim.particles(f"cipratan{i}_", (wx, -0.14, -4.35), 486 + i * 2, n=7, color="#c9f2ff", speed=(0.2, 0.7),
                       up=(0.6, 1.6), size=0.04, life=12, seed=20 + i, emit=0.4)


def build_world(project_dir: Path, story) -> dict:
    project_dir = Path(project_dir)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, story.TOTAL - 1
    sun = look.setup(scene, "siang")
    _halaman(story.TOTAL)
    _bawah_tanah()
    _cuaca(sun)
    _sumur()
    _studio()
    _rebus()
    cast = build_cast(project_dir)
    errors = []
    tasks, pull, held = _petani(cast["petani"], errors)
    _tali_ember(pull, held)
    print("[REACH]", reach_report(errors, tasks))

    cam_data = bpy.data.cameras.new("kamera")
    cam = bpy.data.objects.new("kamera", cam_data)
    tgt = _empty("kamera_lihat")
    scene.collection.objects.link(cam)
    scene.camera = cam
    route = anim.CameraPath(CUT, jumps=[540, 660]).compute(story.TOTAL)
    route.bake(cam, tgt, story.TOTAL)
    anim.cloud_wipe(cam, 540, path=route)
    anim.cloud_wipe(cam, 660, path=route)

    hud = anim.Hud(route, story.TOTAL)
    hud.label(252, 345, (-2.3, 0, -0.85), "LAPISAN", "TANAH", dx=230, dy=-20)
    hud.label(274, 360, (-2.3, 0, -2.1), "LAPISAN", "PASIR", dx=240, dy=-20)
    hud.label(298, 420, (-2.3, 0, -3.5), "LAPISAN", "KERIKIL", dx=250, dy=-20)
    hud.label(352, 425, (-2.1, 0, -5.25), "BERKUMPUL", "AIR TANAH", dx=190, dy=-190, color="#5fe3ff")
    hud.label(366, 425, (-2.1, 0, -6.5), "TIDAK TEMBUS", "LEMPUNG", dx=230, dy=70, color="#ff8a72")
    hud.label(556, 604, tuple(STUDIO + Vector((0.42, -0.12, 2.14))), "LAPIS 1", "KERIKIL", dx=150, dy=-150)
    hud.label(566, 612, tuple(STUDIO + Vector((0.42, -0.12, 1.34))), "LAPIS 2", "PASIR", dx=170, dy=110)
    hud.label(700, 748, (PANCI[0] - 0.2, PANCI[1] - 0.1, 0.40), "REBUS DULU", "MENDIDIH", dx=-150, dy=-330,
              color="#ff8a3d")
    hud.label(616, 658, tuple(STUDIO + Vector((0.2, -0.12, 0.62))), "SANGAT KECIL", "KUMAN", dx=210, dy=-40,
              color="#ff6a77")
    hud.save(project_dir / "work" / "hud.json")
    return {"cast": cast, "route": route}


def on_frame(frame: int, scene) -> None:
    pass
