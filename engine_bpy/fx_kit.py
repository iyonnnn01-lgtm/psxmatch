"""FX kit (psxmatch v35): gerak "seru" dan bahasa gambar untuk video yang harus dipahami TANPA suara (docs/explainer.md).

- Ikon besar (cek, silang, tanya, seru, tetes, palu, tanjakan, piramida, bintang) di layar atau melayang di dunia
- Kata komik besar (TOK! DUK! LICIN!), bilah langkah bergambar, meteran tenaga
- Partikel deterministik tanpa simulasi: debu, percikan, konfeti, air
- Jatuh-memantul (squash & stretch), lemparan melengkung, guncangan kamera, benda menempel di tangan

Semua berupa objek + keyframe biasa, jadi hasil still QA, anim_preview, dan render chunk identik.
"""

import math
import random
from typing import Callable, Optional, Sequence, Tuple

try:
    import bpy
    from mathutils import Vector
except ImportError:  # pragma: no cover
    bpy = None

from . import explainer_kit as ek
from . import toon_hud

# ----------------------------------------------------------------------------------------------
# Ikon pixel 11x11
# ----------------------------------------------------------------------------------------------
ICONS = {
    "check":    ["...........", ".........##", "........###", ".......###.", "......###..", "##...###...",
                 "###.###....", ".#####.....", "..###......", "...#.......", "..........."],
    "cross":    ["##.......##", "###.....###", ".###...###.", "..###.###..", "...#####...", "....###....",
                 "...#####...", "..###.###..", ".###...###.", "###.....###", "##.......##"],
    "question": ["...#####...", "..##...##..", "..##...##..", ".......##..", "......##...", ".....##....",
                 "....##.....", "....##.....", "...........", "....##.....", "....##....."],
    "exclaim":  ["....###....", "....###....", "....###....", "....###....", "....###....", "....###....",
                 ".....#.....", "...........", "....###....", "....###....", "....###...."],
    "drop":     [".....#.....", ".....#.....", "....###....", "....###....", "...#####...", "..#######..",
                 ".#########.", ".##.######.", ".##.######.", "..##.####..", "...#####..."],
    "hammer":   [".....###...", "....#####..", "...######..", "..####.###.", ".####...###", "..##.##..##",
                 ".....###...", "....###....", "...###.....", "..###......", ".###......."],
    "ramp":     ["...........", "......#####", ".......####", "......#.###", ".....#...##", "....#.....#",
                 "...#.....##", "..#....####", ".#...######", "#..########", "##########."],
    "pyramid":  ["...........", ".....#.....", "....###....", "....###....", "...#####...", "..#######..",
                 "..#######..", ".#########.", ".#########.", "###########", "..........."],
    "star":     [".....#.....", "....###....", "....###....", "###########", ".#########.", "..#######..",
                 "..#######..", ".####.####.", ".##.....##.", "##.......##", "..........."],
}
ICON_COLORS = {"check": "#22b455", "cross": "#e8392f", "question": "#f0a500", "exclaim": "#f0a500",
               "drop": "#2f8fe8", "hammer": "#8a5a34", "ramp": "#7b5bd6", "pyramid": "#c98a1b", "star": "#f0a500"}


def _rgba(hex_color: str, a: float = 1.0):
    return (*ek.hex_rgb(hex_color), a)


def _disc(buf, w, h, cx, cy, r, rgba):
    for yy in range(int(cy - r) - 1, int(cy + r) + 2):
        for xx in range(int(cx - r) - 1, int(cx + r) + 2):
            if math.hypot(xx - cx, yy - cy) <= r:
                ek._put(buf, w, h, xx, yy, rgba)


def _draw_icon(buf, w, h, icon: str, x0: int, y0: int, scale: int, rgba):
    for r, row in enumerate(ICONS[icon]):
        for c, ch in enumerate(row):
            if ch == "#":
                ek._fill(buf, w, h, x0 + c * scale, y0 + r * scale, scale, scale, rgba)


def _badge_image(name: str, icon: str, color_hex: Optional[str] = None):
    if toon_hud.active():
        return toon_hud.badge_image(name, icon, color_hex or ICON_COLORS.get(icon, "#333333"))
    s = 64
    buf = ek._blank(s, s)
    c = s / 2.0 - 0.5
    _disc(buf, s, s, c, c, 31.0, (0.05, 0.05, 0.07, 1.0))
    _disc(buf, s, s, c, c, 29.0, (1.0, 1.0, 1.0, 1.0))
    _disc(buf, s, s, c, c, 25.0, _rgba(color_hex or ICON_COLORS.get(icon, "#333333")))
    _draw_icon(buf, s, s, icon, (s - 33) // 2, (s - 33) // 2, 3, (1.0, 1.0, 1.0, 1.0))
    return ek._image(f"IMG_{name}", s, s, buf)


def icon_hud(cam, icon: str, f0: int, f1: int, nx: float = 0.5, ny: float = 0.70, size: float = 0.28,
             name: Optional[str] = None, color_hex: Optional[str] = None):
    """Ikon besar di layar yang muncul dengan pantulan."""
    nm = name or f"ICON_{icon}_{f0}"
    plane = ek._hud_strip(cam, nm, _badge_image(nm, icon, color_hex), nx, ny, size, f0, f1,
                          strength=1.1, lens_lock=False, dist=0.55)
    ek._pop_in(plane, f0, tuple(plane.scale), frames=10)
    return plane


def icon_world(cam, icon: str, location: Sequence[float], f0: int, f1: int, size: float = 0.8,
               name: Optional[str] = None, bob: float = 0.0, color_hex: Optional[str] = None):
    """Ikon melayang di dunia (menghadap kamera), mis. tetes keringat di atas pekerja."""
    nm = name or f"ICONW_{icon}_{f0}"
    plane = ek._billboard(nm, _badge_image(nm, icon, color_hex), (size, size), tuple(location), cam, strength=1.1)
    ek._show_window(plane, f0, f1)
    ek._pop_in(plane, f0, (size, size, 1.0), frames=8)
    if bob:
        for i, f in enumerate(range(f0, f1 + 1, 6)):
            plane.location = (location[0], location[1], location[2] + (bob if i % 2 else 0.0))
            plane.keyframe_insert(data_path="location", frame=f)
    return plane


def big_word(cam, text: str, f0: int, f1: int, ny: float = 0.20, color_hex: str = "#ffd23f",
             max_wfrac: float = 0.86, sub: Optional[str] = None, name: Optional[str] = None, nx: float = 0.5):
    """Kata komik besar bergaris tepi gelap (maks. 1-2 kata), dengan keterangan kecil opsional."""
    nm = name or f"WORD_{f0}"
    sc = 4
    tw = ek.text_width_px(text, sc)
    sw = ek.text_width_px(sub, 2) if sub else 0
    w = max(tw, sw) + 16
    h = 7 * sc + 12 + (20 if sub else 0)
    buf = ek._blank(w, h)
    dark = (0.06, 0.04, 0.03, 1.0)

    def outlined(txt, x, y, scale, col, o):
        for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (-o, -o), (o, o), (-o, o), (o, -o), (0, o + 2)):
            ek.draw_text(buf, w, h, txt, x + dx, y + dy, scale, dark)
        ek.draw_text(buf, w, h, txt, x, y, scale, col)

    outlined(text, (w - tw) // 2, 5, sc, _rgba(color_hex), 3)
    if sub:
        outlined(sub, (w - sw) // 2, 7 * sc + 14, 2, (1.0, 1.0, 1.0, 1.0), 2)
    wfrac = min(max_wfrac, w / 190.0)
    plane = ek._hud_strip(cam, nm, ek._image(f"IMG_{nm}", w, h, buf), nx, ny, wfrac, f0, f1,
                          strength=1.0, lens_lock=False, dist=0.56)
    ek._pop_in(plane, f0, tuple(plane.scale), frames=8)
    return plane


def progress_bar(cam, icons: Sequence[str], states: Sequence[Tuple[int, int, int]], ny: float = 0.925,
                 wfrac: float = 0.86, name: str = "PROG"):
    """Bilah langkah bergambar. states = [(f0, f1, aktif)]; langkah sebelum `aktif` diberi centang hijau,
    aktif=len(icons) berarti semua selesai, aktif=-1 belum mulai."""
    planes = []
    n = len(icons)
    cell, w, h = 52, 52 * n + 4, 56
    for si, (f0, f1, active) in enumerate(states):
        if toon_hud.active():
            nm = f"{name}_{si}"
            img = toon_hud.progress_image(nm, icons, active)
            planes.append(ek._hud_strip(cam, nm, img, 0.5, ny, wfrac, f0, f1, strength=1.0))
            continue
        buf = ek._blank(w, h)
        for i, icon in enumerate(icons):
            cx, cy = 2 + cell * i + cell / 2.0 - 0.5, h / 2.0 - 0.5
            if i:
                col = _rgba("#22b455") if i <= active else (1.0, 1.0, 1.0, 0.9)
                ek._fill(buf, w, h, int(cx - cell / 2.0 - 6), int(cy - 2), 12, 5, col)
            if i < active:
                bg, rad, glyph = "#1f9d4c", 21.0, "check"
            elif i == active:
                bg, rad, glyph = "#e0840b", 26.0, icon
            else:
                bg, rad, glyph = "#3c4250", 21.0, icon
            _disc(buf, w, h, cx, cy, rad, (0.05, 0.05, 0.07, 1.0))
            _disc(buf, w, h, cx, cy, rad - 1.5, (1.0, 1.0, 1.0, 1.0))
            _disc(buf, w, h, cx, cy, rad - 3.0, _rgba(bg))
            sc = 3 if i == active else 2
            _draw_icon(buf, w, h, glyph, int(cx - 5.5 * sc + 0.5), int(cy - 5.5 * sc + 0.5), sc, (1.0, 1.0, 1.0, 1.0))
        nm = f"{name}_{si}"
        planes.append(ek._hud_strip(cam, nm, ek._image(f"IMG_{nm}", w, h, buf), 0.5, ny, wfrac, f0, f1, strength=1.0))
    return planes


def gauge(cam, label: str, value: float, color_hex: str, f0: int, f1: int, ny: float = 0.115, name: str = "GAUGE"):
    """Meteran besar (mis. TENAGA): terisi `value` 0..1 dengan warna merah/hijau."""
    if toon_hud.active():
        nm = f"{name}_{f0}"
        return ek._hud_strip(cam, nm, toon_hud.gauge_image(nm, label, value, color_hex), 0.5, ny, 0.64, f0, f1,
                             strength=1.0, lens_lock=False, dist=0.57)
    w, h = 170, 40
    buf = ek._blank(w, h)
    ek._fill(buf, w, h, 0, 0, w, h, (0.03, 0.03, 0.05, 0.82))
    ek.draw_text(buf, w, h, label, (w - ek.text_width_px(label, 2)) // 2, 4, 2, (1.0, 1.0, 1.0, 1.0))
    ek._fill(buf, w, h, 8, 23, w - 16, 12, (0.25, 0.25, 0.28, 1.0))
    ek._fill(buf, w, h, 8, 23, int((w - 16) * max(0.0, min(1.0, value))), 12, _rgba(color_hex))
    nm = f"{name}_{f0}"
    return ek._hud_strip(cam, nm, ek._image(f"IMG_{nm}", w, h, buf), 0.5, ny, 0.72, f0, f1,
                         strength=1.0, lens_lock=False, dist=0.57)


# ----------------------------------------------------------------------------------------------
# Partikel
# ----------------------------------------------------------------------------------------------
def _mesh(kind: str):
    name = f"FXMESH_{kind}"
    me = bpy.data.meshes.get(name)
    if me is not None:
        return me
    import bmesh
    bm = bmesh.new()
    if kind == "ball":
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    elif kind == "cube":
        bmesh.ops.create_cube(bm, size=2.0)
    else:  # quad
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _fx_material(color_hex: str, strength: float):
    name = f"FXMAT_{color_hex.lstrip('#')}_{int(strength * 10)}"
    return bpy.data.materials.get(name) or ek._emission_material(name, color_hex, strength)


def _particle(name: str, mesh_kind: str, mat) -> "bpy.types.Object":
    me = _mesh(mesh_kind)
    o = bpy.data.objects.new(name, me.copy())   # salin mesh: material per partikel
    o.data.materials.clear()
    o.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(o)
    ek._no_shadow(o)
    return o


_PRESET = {
    #            mesh    colors                                       strength  g     drag size  speed     up
    "dust":     ("ball", ("#e9d3a4", "#d9bd88", "#f1e0b8"),           0.55,     0.8,  3.0,  0.13, (0.8, 2.2), (0.3, 1.2)),
    "spark":    ("cube", ("#fff2a0", "#ffc21f", "#ffffff"),           3.5,      7.0,  1.0,  0.045, (2.0, 4.0), (1.0, 3.2)),
    "confetti": ("quad", ("#ff4d4d", "#ffd23f", "#2fb4ff", "#3fd06a", "#c77dff"), 1.1, 3.2, 1.4, 0.075, (1.0, 3.6), (2.5, 6.0)),
    "water":    ("ball", ("#4fc3ff", "#8fdcff", "#2a9df4"),           1.3,      9.8,  0.3,  0.045, (0.2, 0.8), (0.2, 1.0)),
    "chips":    ("cube", ("#d8c493", "#bfa873"),                      0.7,      9.8,  0.5,  0.05, (1.0, 2.6), (1.5, 3.2)),
}


def burst(name: str, center: Sequence[float], f0: int, kind: str = "dust", count: int = 14, life: int = 20,
          scale: float = 1.0, seed: int = 1, floor: float = 0.02, fps: int = 30):
    """Ledakan partikel pada frame f0 (deterministik)."""
    mesh_kind, colors, strength, g, drag, size, speed, up = _PRESET[kind]
    rnd = random.Random(seed * 7919 + f0)
    out = []
    for i in range(count):
        o = _particle(f"{name}_{i}", mesh_kind, _fx_material(colors[i % len(colors)], strength))
        a = 2 * math.pi * (i + rnd.random() * 0.6) / count
        sp = rnd.uniform(*speed) * scale
        v = (math.cos(a) * sp, math.sin(a) * sp * 0.7, rnd.uniform(*up) * scale)
        sz = size * scale * rnd.uniform(0.7, 1.35)
        spin = (rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(-9, 9))
        ln = int(life * rnd.uniform(0.75, 1.15))
        ek._show_window(o, f0, f0 + ln)
        for k in list(range(0, ln, 2)) + [ln]:
            t = k / float(fps)
            d = (1.0 - math.exp(-drag * t)) / drag
            z = center[2] + v[2] * d - 0.5 * g * t * t
            o.location = (center[0] + v[0] * d, center[1] + v[1] * d, max(floor, z))
            u = k / float(max(1, ln))
            if kind == "dust":
                s = sz * (0.5 + 1.4 * u) * min(1.0, (1.0 - u) * 2.5)
                o.scale = (s, s, s * 0.8)
            else:
                s = sz * min(1.0, (1.0 - u) * 3.0)
                o.scale = (s, s * (0.55 if kind in ("spark", "confetti") else 1.0),
                           s * (0.35 if kind == "spark" else 1.0))
                o.rotation_euler = (spin[0] * t, spin[1] * t, spin[2] * t)
                o.keyframe_insert(data_path="rotation_euler", frame=f0 + k)
            o.keyframe_insert(data_path="location", frame=f0 + k)
            o.keyframe_insert(data_path="scale", frame=f0 + k)
        out.append(o)
    return out


def stream(name: str, source: Callable[[int], Sequence[float]], target: Sequence[float], f0: int, f1: int,
           per_frame: int = 2, flight: int = 9, size: float = 0.045, seed: int = 3):
    """Aliran air: tetes berurutan dari source(frame) menuju target (lintasan parabola pendek)."""
    rnd = random.Random(seed)
    mats = [_fx_material(c, 1.3) for c in _PRESET["water"][1]]
    out = []
    for f in range(f0, f1):
        p0 = source(f)
        for k in range(per_frame):
            o = _particle(f"{name}_{f}_{k}", "ball", mats[(f + k) % len(mats)])
            tx, ty = target[0] + rnd.uniform(-0.22, 0.22), target[1] + rnd.uniform(-0.18, 0.18)
            sz = size * rnd.uniform(0.7, 1.4)
            ek._show_window(o, f, f + flight + 1)
            for j in range(0, flight + 1, 3):
                u = j / float(flight)
                o.location = (p0[0] + (tx - p0[0]) * u, p0[1] + (ty - p0[1]) * u,
                              p0[2] + (target[2] - p0[2]) * u * u)
                o.scale = (sz, sz, sz * 1.5)
                o.keyframe_insert(data_path="location", frame=f + j)
                o.keyframe_insert(data_path="scale", frame=f + j)
            out.append(o)
    return out


# ----------------------------------------------------------------------------------------------
# Gerak benda
# ----------------------------------------------------------------------------------------------
def drop_bounce(obj, f_land: int, height: float = 3.0, fall: int = 12, hide_before: bool = True,
                squash: float = 0.22):
    """Jatuh dipercepat ke posisi sekarang pada f_land, gepeng sesaat, lalu memantul kecil."""
    bpy.context.view_layer.update()
    x, y, z = obj.location
    sx, sy, sz = obj.scale
    hz = obj.dimensions.z / 2.0 if obj.type == "MESH" else 0.0
    start = f_land - fall
    if hide_before:
        ek._show_window(obj, start, None)
    keys = [(start + k, height * (1.0 - (k / float(fall)) ** 2), 1.0) for k in range(0, fall, 2)]
    hop = min(0.35, height * 0.09)
    keys += [(f_land, 0.0, 1.0), (f_land + 2, -hz * squash, 1.0 - squash), (f_land + 5, hop, 1.0 + squash * 0.45),
             (f_land + 8, hop * 0.55, 1.0), (f_land + 11, -hz * squash * 0.35, 1.0 - squash * 0.35), (f_land + 14, 0.0, 1.0)]
    for f, dz, k in keys:
        obj.location = (x, y, z + dz)
        obj.keyframe_insert(data_path="location", frame=f)
        wide = 1.0 + (1.0 - k) * 0.55
        obj.scale = (sx * wide, sy * wide, sz * k)
        obj.keyframe_insert(data_path="scale", frame=f)


def arc_move(obj, p0: Sequence[float], p1: Sequence[float], f0: int, f1: int, lift: float = 2.0, spin: float = 0.0):
    """Lemparan melengkung dari p0 ke p1."""
    for f in list(range(f0, f1, 2)) + [f1]:
        u = (f - f0) / float(max(1, f1 - f0))
        obj.location = tuple(p0[i] + (p1[i] - p0[i]) * u + (lift * 4 * u * (1 - u) if i == 2 else 0.0) for i in range(3))
        obj.keyframe_insert(data_path="location", frame=f)
        if spin:
            obj.rotation_euler = (0.0, spin * math.sin(u * math.pi), 0.0)
            obj.keyframe_insert(data_path="rotation_euler", frame=f)


def shake(cam, frame: int, amp: float = 0.012, dur: int = 8):
    """Guncangan layar saat benturan (memakai shift lensa, tidak mengganggu keyframe posisi kamera)."""
    cd = cam.data
    seq = [(frame - 1, 0.0, 0.0)]
    for i, k in enumerate(range(0, dur, 2)):
        a = amp * (1.0 - k / float(dur))
        seq.append((frame + k, a * (-1) ** i * 0.6, a * (-1) ** (i + 1)))
    seq.append((frame + dur, 0.0, 0.0))
    for f, sx, sy in seq:
        cd.shift_x, cd.shift_y = sx, sy
        cd.keyframe_insert(data_path="shift_x", frame=f)
        cd.keyframe_insert(data_path="shift_y", frame=f)


def hand_points(rig: dict, frame: int, hand: str = "R"):
    """(posisi tangan, arah lengan bawah) di dunia pada `frame` (setelah animate_sequence)."""
    arm = rig["armature"]
    bpy.context.scene.frame_set(frame)
    bones = arm.pose.bones

    from .pose_kit import _ALIASES

    def find(canon):
        for c in _ALIASES.get(canon, (canon,)):
            if c in bones:
                return bones[c]
        raise KeyError(canon)

    fa = find(f"forearm_{hand}")
    pf = arm.matrix_world @ fa.head
    try:
        ph = arm.matrix_world @ find(f"hand_{hand}").head
    except KeyError:                       # rig tanpa tulang tangan: ujung lengan bawah
        ph = arm.matrix_world @ fa.tail
    return ph, (ph - pf).normalized()


def follow_hand(obj, rig: dict, f0: int, f1: int, hand: str = "R", lean_up: float = 0.35, offset=(0.0, 0.0, 0.0),
                upright: bool = False, window: bool = True):
    """Tempelkan benda ke tangan selama [f0, f1]. Sumbu Z lokal benda = arah gagang."""
    before = bpy.context.scene.frame_current
    for f in list(range(f0, f1, 2)) + [f1]:
        ph, d = hand_points(rig, f, hand)
        obj.location = ph + Vector(offset)
        obj.keyframe_insert(data_path="location", frame=f)
        if not upright:
            obj.rotation_euler = (d + Vector((0.0, 0.0, lean_up))).normalized().to_track_quat("Z", "Y").to_euler()
            obj.keyframe_insert(data_path="rotation_euler", frame=f)
    bpy.context.scene.frame_set(before)
    if window:
        for o in [obj, *obj.children_recursive]:
            ek._show_window(o, f0, f1 + 1)
