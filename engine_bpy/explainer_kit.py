"""Explainer / reconstruction kit (psxmatch v35): overlays & helpers for "video penjelasan" (docs/explainer.md).

Semua elemen dirender langsung di Cycles (tanpa compositor), jadi tampil identik di still QA, anim_preview dan
render 20 chunk:
- `spawn_step_title()`      : judul langkah bernomor di bagian atas layar (menempel di kamera, teks pixel 5x7)
- `spawn_timestamp_hud()`   : cap waktu berjalan `REC 02:15:07` (satu plane kecil per detik simulasi)
- `spawn_path_trail()`      : garis lintasan putus-putus di tanah yang tergambar bertahap + kepala panah
- `spawn_marker()`          : penanda bernomor melayang (billboard) dengan batang ke tanah
- `spawn_label()`           : plat label teks melayang di atas benda
- `spawn_highlight_ring()`  : cincin sorot di tanah (berdenyut)
- `recon_mannequin()`       : ubah karakter jadi manekin satu warna per peran
- `high_angle()` / `explain_leg()` : pose kamera peta/isometrik -> detail, lewat `keyframe_leg_beat` (zero hard cut)

Overlay layar memakai driver lensa, sehingga ukurannya tetap (tidak membesar saat `zoom_through`).
"""

import math
from typing import Dict, List, Optional, Sequence, Tuple

try:
    import bpy
except ImportError:  # pragma: no cover - dijalankan di luar Blender (py_compile/audit)
    bpy = None

from .compat import ensure_material_nodes
from .psx_props import GLYPH_5X7

# Glyph tambahan (psx_props hanya punya 0-9 A-Z : ? ! $ - spasi). Penjelasan butuh tanda baca.
_EXTRA = {
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ",": ["00000", "00000", "00000", "00000", "01100", "00100", "01000"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "%": ["11001", "11010", "00010", "00100", "01000", "01011", "10011"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "±": ["00100", "00100", "11111", "00100", "00100", "00000", "11111"],
    "=": ["00000", "00000", "11111", "00000", "11111", "00000", "00000"],
    ">": ["10000", "01000", "00100", "00010", "00100", "01000", "10000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    "'": ["00100", "00100", "01000", "00000", "00000", "00000", "00000"],
    "*": ["00000", "10101", "01110", "11111", "01110", "10101", "00000"],
}
GLYPHS: Dict[str, List[str]] = dict(GLYPH_5X7)
GLYPHS.update(_EXTRA)

ROLE_COLORS = {
    "guide": "#ffd23f",     # pemandu/narator
    "worker": "#4aa3ff",    # pelaku utama
    "overseer": "#ff5a4f",  # pengawas/lawan
    "neutral": "#d9dde2",   # figuran
}

REF_LENS = 26.0  # semua ukuran overlay layar didefinisikan pada lensa 26 mm


def hex_rgb(h: str) -> Tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


# ----------------------------------------------------------------------------------------------
# Teks pixel -> gambar
# ----------------------------------------------------------------------------------------------
def wrap_text(text: str, max_chars: int) -> List[str]:
    """Bungkus kata ke baris <= max_chars (kata tunggal yang lebih panjang dibiarkan)."""
    lines: List[str] = []
    cur = ""
    for word in text.upper().split():
        if cur and len(cur) + 1 + len(word) > max_chars:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word) if cur else word
    if cur:
        lines.append(cur)
    return lines or [""]


def text_width_px(text: str, scale: int = 1) -> int:
    return max(1, len(text) * 6 - 1) * scale


def _blank(w: int, h: int):
    return [0.0] * (w * h * 4)


def _put(buf, w: int, h: int, x: int, y_top: int, rgba) -> None:
    """Tulis piksel (y dari atas)."""
    if 0 <= x < w and 0 <= y_top < h:
        i = ((h - 1 - y_top) * w + x) * 4
        buf[i], buf[i + 1], buf[i + 2], buf[i + 3] = rgba


def _fill(buf, w: int, h: int, x0: int, y0: int, rw: int, rh: int, rgba) -> None:
    for yy in range(max(0, y0), min(h, y0 + rh)):
        for xx in range(max(0, x0), min(w, x0 + rw)):
            _put(buf, w, h, xx, yy, rgba)


def draw_text(buf, w: int, h: int, text: str, x: int, y_top: int, scale: int, rgba) -> int:
    """Gambar teks 5x7 pada (x, y_top). Mengembalikan lebar piksel."""
    for idx, ch in enumerate(text.upper()):
        pat = GLYPHS.get(ch, GLYPHS[" "])
        for r, row in enumerate(pat):
            for ci, bit in enumerate(row):
                if bit != "1":
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        _put(buf, w, h, x + (idx * 6 + ci) * scale + dx, y_top + r * scale + dy, rgba)
    return text_width_px(text, scale)


def _image(name: str, w: int, h: int, buf):
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    img.pixels.foreach_set(buf)
    img.pack()
    return img


def _emission_alpha_material(name: str, img, strength: float = 1.8, interp: str = "Closest"):
    """Material unlit: warna gambar diemisi, alpha gambar = mask transparansi."""
    mat = bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = interp
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
    nt.links.new(em.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def _emission_material(name: str, color_hex: str, strength: float = 3.0):
    mat = bpy.data.materials.new(name=name)
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*hex_rgb(color_hex), 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def _no_shadow(obj) -> None:
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy"):
        if hasattr(obj, attr):
            try:
                setattr(obj, attr, False)
            except Exception:
                pass


def _show_window(obj, f0: int, f1: Optional[int]) -> None:
    """Objek terlihat pada [f0, f1). f1=None -> tetap terlihat."""
    obj.hide_render = True
    obj.keyframe_insert(data_path="hide_render", frame=max(0, f0 - 1))
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_render", frame=f0)
    if f1 is not None:
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=f1)


def _pop_in(obj, f0: int, base_scale: Tuple[float, float, float], frames: int = 8) -> None:
    """Muncul dengan overshoot kecil (0 -> 1.18 -> 1.0)."""
    for fr, k in ((f0, 0.01), (f0 + max(2, frames // 2), 1.18), (f0 + frames, 1.0)):
        obj.scale = tuple(b * k for b in base_scale)
        obj.keyframe_insert(data_path="scale", frame=fr)


def _frustum(cam_obj, dist: float) -> Tuple[float, float]:
    """(lebar, tinggi) dunia dari bidang pada jarak `dist` pada lensa REF_LENS."""
    sw = cam_obj.data.sensor_width if cam_obj and cam_obj.data else 36.0
    rx = bpy.context.scene.render.resolution_x
    ry = bpy.context.scene.render.resolution_y
    big = dist * (sw / REF_LENS)
    if ry >= rx:
        return big * rx / float(ry), big
    return big, big * ry / float(rx)


def _lens_lock(plane, cam_obj, x0: float, y0: float, sx: float, sy: float) -> None:
    """Driver: skala & posisi plane ∝ REF_LENS/lensa, sehingga ukuran layar tetap saat zoom."""
    try:
        for axis, base, path in ((0, x0, "location"), (1, y0, "location"), (0, sx, "scale"), (1, sy, "scale")):
            fc = plane.driver_add(path, axis)
            drv = fc.driver
            drv.type = "SCRIPTED"
            var = drv.variables.new()
            var.name = "lens"
            var.type = "SINGLE_PROP"
            var.targets[0].id_type = "CAMERA"
            var.targets[0].id = cam_obj.data
            var.targets[0].data_path = "lens"
            drv.expression = f"{base!r}*{REF_LENS!r}/max(lens,1.0)"
    except Exception as exc:  # pragma: no cover
        print("[explainer] lens-lock driver dilewati:", exc)


def _hud_strip(cam_obj, name: str, img, nx: float, ny: float, wfrac: float, f0: int, f1: Optional[int],
               dist: float = 0.6, strength: float = 1.8, lens_lock: bool = True):
    """Plane menempel di kamera. nx, ny = pusat plane (0..1, 0,0 = kiri-bawah). wfrac = lebar relatif lebar layar."""
    fw, fh = _frustum(cam_obj, dist)
    w_world = fw * wfrac
    h_world = w_world * img.size[1] / float(img.size[0])
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    plane = bpy.context.active_object
    plane.name = name
    _no_shadow(plane)
    plane.data.materials.append(_emission_alpha_material(f"MAT_{name}", img, strength))
    plane.parent = cam_obj
    x0, y0 = (nx - 0.5) * fw, (ny - 0.5) * fh
    plane.location = (x0, y0, -dist)
    plane.rotation_euler = (0.0, 0.0, 0.0)
    plane.scale = (w_world, h_world, 1.0)
    if lens_lock:
        _lens_lock(plane, cam_obj, x0, y0, w_world, h_world)
    _show_window(plane, f0, f1)
    return plane


# ----------------------------------------------------------------------------------------------
# Overlay layar
# ----------------------------------------------------------------------------------------------
def spawn_step_title(cam_obj, text: str, f0: int, f1: int, index: Optional[int] = None,
                     ny: float = 0.855, accent_hex: str = "#ffd23f", name: Optional[str] = None):
    """Judul langkah di atas layar: `1  PILIH BATU` dengan batang aksen. Teks dibungkus otomatis (16 karakter/baris, 14 bila bernomor)."""
    if bpy is None:
        return None
    sc = 2
    max_chars = 16 if index is None else 14   # lencana nomor memakan 2 karakter
    lines = wrap_text(text, max_chars)
    pad, lh = 6, 7 * sc + 4
    badge_w = 24 if index is not None else 0
    w = 216
    h = pad * 2 + len(lines) * lh - 4
    buf = _blank(w, h)
    _fill(buf, w, h, 0, 0, w, h, (0.03, 0.04, 0.07, 0.72))
    acc = (*hex_rgb(accent_hex), 1.0)
    _fill(buf, w, h, 0, 0, 4, h, acc)
    if index is not None:
        _fill(buf, w, h, 10, pad - 2, 16, 7 * sc + 4, acc)
        draw_text(buf, w, h, str(index), 10 + (16 - text_width_px(str(index), sc)) // 2, pad, sc, (0.05, 0.05, 0.08, 1.0))
    for i, ln in enumerate(lines):
        draw_text(buf, w, h, ln, 14 + badge_w + 4, pad + i * lh, sc, (1.0, 1.0, 1.0, 1.0))
    nm = name or f"HUD_Step_{f0}"
    img = _image(f"IMG_{nm}", w, h, buf)
    return _hud_strip(cam_obj, nm, img, 0.5, ny, 0.88, f0, f1)


def spawn_timestamp_hud(cam_obj, f0: int, f1: int, start_hms: Tuple[int, int, int] = (2, 15, 0), fps: int = 30,
                        rate: float = 1.0, label: str = "REC", nx: float = 0.25, ny: float = 0.972,
                        wfrac: float = 0.38, name: str = "HUD_Time", fmt: str = "hms"):
    """Cap waktu berjalan ala CCTV. `rate` = detik simulasi per detik nyata. Titik REC berkedip tiap tampilan.
    fmt="hm" menampilkan jam:menit saja (satu plane per menit simulasi; cocok untuk rate besar)."""
    if bpy is None:
        return []
    step_sec = 1 if fmt == "hms" else 60
    tick = max(2, int(round(fps * step_sec / max(0.01, rate))))
    planes = []
    t0 = start_hms[0] * 3600 + start_hms[1] * 60 + start_hms[2]
    n = 0
    fr = f0
    while fr < f1 and n < 240:
        sec = t0 + n * step_sec
        hh, mm, ss = (sec // 3600) % 24, (sec // 60) % 60, sec % 60
        s = f"{hh:02d}:{mm:02d}:{ss:02d}" if fmt == "hms" else f"{hh:02d}:{mm:02d}"
        txt = f"{label} {s}" if label else s
        w, h = 6 * (len(txt) + 3) + 8, 15
        buf = _blank(w, h)
        _fill(buf, w, h, 0, 0, w, h, (0.02, 0.02, 0.04, 0.55))
        if label and n % 2 == 0:
            _fill(buf, w, h, 4, 4, 7, 7, (1.0, 0.12, 0.1, 1.0))
        draw_text(buf, w, h, txt, 15, 4, 1, (1.0, 1.0, 1.0, 1.0))
        img = _image(f"IMG_{name}_{n}", w, h, buf)
        planes.append(_hud_strip(cam_obj, f"{name}_{n}", img, nx, ny, wfrac, fr, min(f1, fr + tick)))
        fr += tick
        n += 1
    return planes


def spawn_counter_hud(cam_obj, texts: Sequence[str], f0: int, f1: int, ny: float = 0.20, wfrac: float = 0.62,
                      accent_hex: str = "#ffd23f", name: str = "HUD_Count", hold_last: bool = True):
    """Angka/teks besar yang berganti bertahap antara f0..f1 (mis. LAPIS 1..6 atau 0 -> 2,3 JUTA).
    Tiap nilai satu plane; nilai terakhir ditahan sampai f1 (hold_last) sehingga sempat dibaca."""
    if bpy is None or not texts:
        return []
    n = len(texts)
    slot = max(1, (f1 - f0) // (n + (2 if hold_last else 0)))
    sc = 3
    w = max(text_width_px(t, sc) for t in texts) + 20
    h = 7 * sc + 14
    planes = []
    smooth = None
    if bpy.context.scene.get("psx_toon"):
        from . import toon_hud
        smooth = toon_hud.pill_images(name, texts, accent_hex)
    for i, txt in enumerate(texts):
        if smooth:
            a = f0 + i * slot
            b = f1 if i == n - 1 else a + slot
            planes.append(_hud_strip(cam_obj, f"{name}_{i}", smooth[i], 0.5, ny, wfrac * 0.8, a, b, strength=1.0))
            continue
        buf = _blank(w, h)
        _fill(buf, w, h, 0, 0, w, h, (0.02, 0.03, 0.05, 0.78))
        _fill(buf, w, h, 0, h - 3, w, 3, (*hex_rgb(accent_hex), 1.0))
        draw_text(buf, w, h, txt, (w - text_width_px(txt, sc)) // 2, 7, sc, (1.0, 1.0, 1.0, 1.0))
        img = _image(f"IMG_{name}_{i}", w, h, buf)
        a = f0 + i * slot
        b = f1 if i == n - 1 else a + slot
        planes.append(_hud_strip(cam_obj, f"{name}_{i}", img, 0.5, ny, wfrac, a, b, strength=1.3))
    return planes


def crisp_camera(cam_obj) -> None:
    """Matikan DOF: overlay layar (0,6 m dari kamera) dan label harus tajam. Pengecualian khusus explainer."""
    if cam_obj is not None and cam_obj.data is not None:
        cam_obj.data.dof.use_dof = False


# ----------------------------------------------------------------------------------------------
# Elemen dunia (3D)
# ----------------------------------------------------------------------------------------------
def spawn_path_trail(points: Sequence[Sequence[float]], f0: int, f1: int, color_hex: str = "#ff3b30",
                     width: float = 0.22, dash: float = 0.55, gap: float = 0.32, z: float = 0.045,
                     head: bool = True, f_hide: Optional[int] = None, name: str = "Trail"):
    """Garis lintasan putus-putus di tanah yang tergambar bertahap (modifier Build) + kepala panah di ujung."""
    if bpy is None:
        return None
    pts = [(float(p[0]), float(p[1])) for p in points]
    seg = []
    total = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        seg.append((a, b, d, total))
        total += d
    if total < 1e-3:
        return None

    def at(s):
        s = max(0.0, min(total, s))
        for a, b, d, base in seg:
            if s <= base + d or (a, b, d, base) == seg[-1]:
                u = 0.0 if d < 1e-9 else (s - base) / d
                return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u), ((b[0] - a[0]) / max(d, 1e-9), (b[1] - a[1]) / max(d, 1e-9))
        return pts[-1], (1.0, 0.0)

    verts, faces = [], []
    hw = width / 2.0
    s = 0.0
    end_s = total - (width * 3.2 if head else 0.0)
    while s < end_s:
        e = min(end_s, s + dash)
        (p0, d0), (p1, d1) = at(s), at(e)
        nx0, ny0 = -d0[1] * hw, d0[0] * hw
        nx1, ny1 = -d1[1] * hw, d1[0] * hw
        i = len(verts)
        verts += [(p0[0] - nx0, p0[1] - ny0, z), (p0[0] + nx0, p0[1] + ny0, z),
                  (p1[0] + nx1, p1[1] + ny1, z), (p1[0] - nx1, p1[1] - ny1, z)]
        faces.append((i, i + 1, i + 2, i + 3))
        s += dash + gap
    if head:
        (pe, de) = at(total)
        pb, _ = at(total - width * 3.2)
        nx, ny = -de[1] * width * 1.4, de[0] * width * 1.4
        i = len(verts)
        verts += [(pb[0] - nx, pb[1] - ny, z), (pb[0] + nx, pb[1] + ny, z), (pe[0], pe[1], z)]
        faces.append((i, i + 1, i + 2))

    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    _no_shadow(obj)
    obj.data.materials.append(_emission_material(f"MAT_{name}", color_hex, 1.5))
    mod = obj.modifiers.new("Build", "BUILD")
    mod.frame_start = f0
    mod.frame_duration = max(1, f1 - f0)
    mod.use_random_order = False
    obj.hide_render = True
    obj.keyframe_insert(data_path="hide_render", frame=max(0, f0 - 1))
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_render", frame=f0)
    if f_hide is not None:
        obj.hide_render = True
        obj.keyframe_insert(data_path="hide_render", frame=f_hide)
    return obj


def _billboard(name: str, img, size_wh: Tuple[float, float], location, cam_obj, strength: float = 1.8):
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=location)
    plane = bpy.context.active_object
    plane.name = name
    plane.scale = (size_wh[0], size_wh[1], 1.0)
    _no_shadow(plane)
    plane.data.materials.append(_emission_alpha_material(f"MAT_{name}", img, strength))
    trk = plane.constraints.new(type="TRACK_TO")
    trk.target = cam_obj
    trk.track_axis = "TRACK_Z"
    trk.up_axis = "UP_Y"
    return plane


def spawn_marker(name: str, location: Sequence[float], number: int, cam_obj, f0: int, f1: Optional[int] = None,
                 color_hex: str = "#ffd23f", height: float = 1.6, size: float = 0.62):
    """Penanda bernomor melayang di atas `location` (titik tanah) dengan batang tipis ke tanah."""
    if bpy is None:
        return None
    s = 32
    buf = _blank(s, s)
    c = (*hex_rgb(color_hex), 1.0)
    r = s / 2.0 - 1.5
    for yy in range(s):
        for xx in range(s):
            d = math.hypot(xx - (s - 1) / 2.0, yy - (s - 1) / 2.0)
            if d <= r:
                _put(buf, s, s, xx, yy, (0.04, 0.04, 0.06, 1.0) if d > r - 2.2 else c)
    txt = str(number)
    sc = 2
    draw_text(buf, s, s, txt, (s - text_width_px(txt, sc)) // 2, (s - 7 * sc) // 2, sc, (0.05, 0.05, 0.08, 1.0))
    img = _image(f"IMG_{name}", s, s, buf)
    x, y, z = (float(location[0]), float(location[1]), float(location[2]) if len(location) > 2 else 0.0)
    badge = _billboard(name, img, (size, size), (x, y, z + height), cam_obj, strength=1.3)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=height - size / 2.0, location=(x, y, z + (height - size / 2.0) / 2.0))
    stem = bpy.context.active_object
    stem.name = f"{name}_stem"
    _no_shadow(stem)
    stem.data.materials.append(_emission_material(f"MAT_{name}_stem", color_hex, 1.4))
    for o in (badge, stem):
        _show_window(o, f0, f1)
    _pop_in(badge, f0, (size, size, 1.0))
    return badge


def spawn_label(name: str, text: str, location: Sequence[float], cam_obj, f0: int, f1: Optional[int] = None,
                bg_hex: str = "#0d1420", fg_hex: str = "#ffffff", accent_hex: str = "#ffd23f",
                px_m: float = 0.028, scale: int = 1, keep_in_frame: bool = True):
    """Plat label teks melayang (menghadap kamera). Lebar dunia = lebar piksel * px_m.
    keep_in_frame: geser label agar tidak terpotong tepi layar (buat label SETELAH kamera dianimasikan)."""
    if bpy is None:
        return None
    lines = wrap_text(text, 14)
    tw = max(text_width_px(ln, scale) for ln in lines)
    pad = 4
    w = tw + pad * 2 + 3
    lh = 7 * scale + 3
    h = pad * 2 + len(lines) * lh - 3 + 5   # +5 ekor panah
    buf = _blank(w, h)
    body_h = h - 5
    _fill(buf, w, h, 0, 0, w, body_h, (*hex_rgb(bg_hex), 0.92))
    _fill(buf, w, h, 0, 0, 3, body_h, (*hex_rgb(accent_hex), 1.0))
    for i, ln in enumerate(lines):
        draw_text(buf, w, h, ln, 3 + pad, pad + i * lh, scale, (*hex_rgb(fg_hex), 1.0))
    mid = w // 2
    for k in range(4):   # ekor segitiga
        _fill(buf, w, h, mid - (3 - k), body_h + k, (3 - k) * 2 + 1, 1, (*hex_rgb(bg_hex), 0.92))
    img = _image(f"IMG_{name}", w, h, buf)
    size = (w * px_m, h * px_m)
    # bagian bawah plane (ekor) tepat di `location`
    loc = (float(location[0]), float(location[1]), float(location[2]) + size[1] / 2.0)
    plane = _billboard(name, img, size, loc, cam_obj, strength=1.5)
    _show_window(plane, f0, f1)
    _pop_in(plane, f0, (size[0], size[1], 1.0))
    if keep_in_frame:
        _keep_in_frame(plane, cam_obj, size[0] / 2.0, f0, f1)
    return plane


def _keep_in_frame(obj, cam_obj, half_w: float, f0: int, f1: Optional[int], margin: float = 0.04,
                   step: int = 2) -> None:
    """Keyframe posisi `obj` supaya sisi kiri/kanannya tetap di dalam layar selama [f0, f1]."""
    from mathutils import Vector
    scene = bpy.context.scene
    if f1 is None:
        ad = cam_obj.animation_data
        f1 = int(ad.action.frame_range[1]) if ad and ad.action else f0 + 150
    base = Vector(obj.location)
    before = scene.frame_current
    frames = list(range(int(f0), int(f1), max(1, step))) + [int(f1)]
    for f in frames:
        scene.frame_set(f)
        mw = cam_obj.matrix_world
        local = mw.inverted() @ base
        depth = -local.z
        if depth <= 0.1:
            continue
        corners = cam_obj.data.view_frame(scene=scene)
        half_view = max(abs(c.x / c.z) for c in corners) * depth   # setengah lebar layar di kedalaman label
        limit = max(0.0, half_view * (1.0 - 2.0 * margin) - half_w)
        shift = max(-limit, min(limit, local.x)) - local.x
        obj.location = base + mw.to_quaternion() @ Vector((shift, 0.0, 0.0))
        obj.keyframe_insert(data_path="location", frame=f)
    scene.frame_set(before)


def spawn_highlight_ring(name: str, center: Sequence[float], radius: float, f0: int, f1: Optional[int] = None,
                         color_hex: str = "#ffd23f", thickness: float = 0.12, z: float = 0.05, pulse: bool = True):
    """Cincin sorot di tanah (berdenyut)."""
    if bpy is None:
        return None
    n = 56
    verts, faces = [], []
    r0, r1 = radius - thickness, radius
    for i in range(n):
        a = 2 * math.pi * i / n
        verts += [(r0 * math.cos(a), r0 * math.sin(a), 0.0), (r1 * math.cos(a), r1 * math.sin(a), 0.0)]
    for i in range(n):
        j = (i + 1) % n
        faces.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (float(center[0]), float(center[1]), z)
    _no_shadow(obj)
    obj.data.materials.append(_emission_material(f"MAT_{name}", color_hex, 1.5))
    _show_window(obj, f0, f1)
    if pulse:
        end = f1 if f1 is not None else f0 + 240
        fr = f0
        up = False
        while fr <= end:
            k = 1.10 if up else 1.0
            obj.scale = (k, k, 1.0)
            obj.keyframe_insert(data_path="scale", frame=fr)
            fr += 12
            up = not up
    return obj


# ----------------------------------------------------------------------------------------------
# Karakter: manekin satu warna per peran
# ----------------------------------------------------------------------------------------------
def recon_mannequin(rig: dict, role_or_hex: str = "neutral", hide_face: bool = True) -> None:
    """Ganti semua material karakter dengan satu cat matte (gaya rekonstruksi). Wajah/mata disembunyikan."""
    if bpy is None or not rig:
        return
    hexc = ROLE_COLORS.get(role_or_hex, role_or_hex)
    name = f"MAT_MANNEQUIN_{hexc.lstrip('#')}"
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
        nt = ensure_material_nodes(mat)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (*hex_rgb(hexc), 1.0)
        bsdf.inputs["Roughness"].default_value = 0.62
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    parts = list(rig.get("parts", []))
    for key in ("body_mesh", "face_mesh", "head"):
        if rig.get(key) is not None and rig[key] not in parts:
            parts.append(rig[key])
    face_like = [rig.get("eyes"), rig.get("brows"), rig.get("mouth")]
    for o in parts:
        if o is None or getattr(o, "type", "") != "MESH":
            continue
        o.data.materials.clear()
        o.data.materials.append(mat)
    if hide_face:
        for grp in face_like:
            seq = grp if isinstance(grp, (list, tuple)) else [grp]
            for o in seq:
                if o is not None and hasattr(o, "hide_render"):
                    o.hide_render = True


# ----------------------------------------------------------------------------------------------
# Kamera penjelasan
# ----------------------------------------------------------------------------------------------
def high_angle(center: Sequence[float], dist: float, pitch_deg: float = 62.0, yaw_deg: float = 0.0):
    """Pose kamera tinggi (peta/isometrik). Mengembalikan (pos, look). pitch 90 = tegak lurus dari atas."""
    p = math.radians(min(pitch_deg, 88.0))
    y = math.radians(yaw_deg)
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2]) if len(center) > 2 else 0.0
    pos = (cx + dist * math.sin(y) * math.cos(p), cy - dist * math.cos(y) * math.cos(p), cz + dist * math.sin(p))
    return pos, (cx, cy, cz)


def explain_leg(cam, tgt, f0: int, f_land: int, f_end: int, overview: Tuple, detail: Tuple,
                lens_start: float = 26.0, lens_end: Optional[float] = None) -> None:
    """Satu leg penjelasan: peta (overview) -> detail yang dijelaskan. overview/detail = (pos, look).
    Dibangun di atas keyframe_leg_beat (gerak mulus, tanpa hard cut)."""
    from .onetake_cam import keyframe_leg_beat
    (po, lo), (pd, ld) = overview, detail
    creep = (pd[0] + (pd[0] - po[0]) * 0.02, pd[1] + (pd[1] - po[1]) * 0.02, pd[2] + (pd[2] - po[2]) * 0.02)
    keyframe_leg_beat(cam, tgt, f0, f_land, f_end, po, pd, creep, lo, ld, ld,
                      lens_start=lens_start, lens_end=lens_end if lens_end is not None else lens_start)
