"""HUD halus (anti-alias) untuk gaya kartun: ikon, bilah langkah, meteran, dan angka dengan font Poppins.

Aktif bila `scene["psx_toon"]` bernilai True (dipasang `toon_kit.setup`). Gambar dirakit dengan numpy
(tanpa PIL, supaya jalan di python bawaan Blender); teks dirasterkan dari mesh objek FONT Blender.
Semua gambar berupa array float32 (tinggi, lebar, 4), baris 0 = atas.
"""

import math
import os

import numpy as np

try:
    import bpy
except ImportError:  # pragma: no cover
    bpy = None

SS = 4  # supersampling
_KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
# proyek hasil setup.sh: fonts/ ; repo skill: tools/fonts/
FONT_FILE = next((p for p in (os.path.join(_KIT, d, "Poppins-Bold.ttf") for d in ("fonts", os.path.join("tools", "fonts")))
                  if os.path.exists(p)), "")
INK = "#14141a"
WHITE = "#ffffff"


def active() -> bool:
    return bpy is not None and bool(bpy.context.scene.get("psx_toon"))


def _rgb(h: str):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


class Canvas:
    def __init__(self, w: int, h: int):
        self.w, self.h = int(w), int(h)
        ys, xs = np.mgrid[0:self.h * SS, 0:self.w * SS]
        self.x = (xs + 0.5) / SS
        self.y = (ys + 0.5) / SS
        self.buf = np.zeros((self.h * SS, self.w * SS, 4), dtype=np.float32)

    def paint(self, mask, color: str, alpha: float = 1.0) -> None:
        src = _rgb(color)
        sel = self.buf[mask]
        a0 = sel[:, 3:4]
        a = alpha + a0 * (1.0 - alpha)
        sel[:, :3] = (src * alpha + sel[:, :3] * a0 * (1.0 - alpha)) / np.maximum(a, 1e-6)
        sel[:, 3:4] = a
        self.buf[mask] = sel

    # ---- bentuk (mask boolean)
    def circle(self, cx, cy, r):
        return (self.x - cx) ** 2 + (self.y - cy) ** 2 <= r * r

    def capsule(self, p0, p1, r):
        ax, ay = p0
        dx, dy = p1[0] - ax, p1[1] - ay
        t = np.clip(((self.x - ax) * dx + (self.y - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0.0, 1.0)
        return (self.x - ax - t * dx) ** 2 + (self.y - ay - t * dy) ** 2 <= r * r

    def polyline(self, pts, r):
        m = np.zeros(self.x.shape, dtype=bool)
        for a, b in zip(pts, pts[1:]):
            m |= self.capsule(a, b, r)
        return m

    def polygon(self, pts):
        inside = np.zeros(self.x.shape, dtype=bool)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            if y0 == y1:
                continue
            cross = (y0 > self.y) != (y1 > self.y)
            inside ^= cross & (self.x < (x1 - x0) * (self.y - y0) / (y1 - y0) + x0)
        return inside

    def round_rect(self, x0, y0, x1, y1, r):
        cx = np.clip(self.x, x0 + r, x1 - r)
        cy = np.clip(self.y, y0 + r, y1 - r)
        return (self.x - cx) ** 2 + (self.y - cy) ** 2 <= r * r

    def triangles(self, tris):
        """Isi segitiga (koordinat piksel) -> mask; dipakai untuk mesh teks."""
        m = np.zeros(self.x.shape, dtype=bool)
        for t in tris:
            x0 = max(0, int(t[:, 0].min() * SS) - 1)
            x1 = min(self.w * SS, int(t[:, 0].max() * SS) + 2)
            y0 = max(0, int(t[:, 1].min() * SS) - 1)
            y1 = min(self.h * SS, int(t[:, 1].max() * SS) + 2)
            if x1 <= x0 or y1 <= y0:
                continue
            px, py = self.x[y0:y1, x0:x1], self.y[y0:y1, x0:x1]
            d = [(t[(i + 1) % 3, 0] - t[i, 0]) * (py - t[i, 1]) - (t[(i + 1) % 3, 1] - t[i, 1]) * (px - t[i, 0])
                 for i in range(3)]
            m[y0:y1, x0:x1] |= ((d[0] >= 0) & (d[1] >= 0) & (d[2] >= 0)) | ((d[0] <= 0) & (d[1] <= 0) & (d[2] <= 0))
        return m

    def result(self):
        b = self.buf.copy()
        b[..., :3] *= b[..., 3:4]
        b = b.reshape(self.h, SS, self.w, SS, 4).mean(axis=(1, 3))
        b[..., :3] /= np.maximum(b[..., 3:4], 1e-6)
        return b.astype(np.float32)


def to_image(name: str, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).ravel())
    img.pack()
    return img


# ----------------------------------------------------------------------------------------------
# Teks
# ----------------------------------------------------------------------------------------------
def _text_triangles(text: str, size: float):
    """Segitiga teks (n,3,2), y ke bawah, dengan bbox dimulai di (0,0)."""
    curve = bpy.data.curves.new("HUDTXT", type="FONT")
    curve.body = text
    curve.size = size
    if os.path.exists(FONT_FILE):
        curve.font = bpy.data.fonts.load(os.path.abspath(FONT_FILE), check_existing=True)
    curve.resolution_u = 8
    obj = bpy.data.objects.new("HUDTXT", curve)
    bpy.context.scene.collection.objects.link(obj)
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    me.calc_loop_triangles()
    co = np.array([(v.co.x, -v.co.y) for v in me.vertices], dtype=np.float64)
    idx = np.array([t.vertices for t in me.loop_triangles], dtype=np.int64)
    ev.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.curves.remove(curve)
    tris = co[idx]
    return tris - tris.reshape(-1, 2).min(axis=0)


def _extent(tris):
    p = tris.reshape(-1, 2)
    return float(p[:, 0].max()), float(p[:, 1].max())


# ----------------------------------------------------------------------------------------------
# Ikon
# ----------------------------------------------------------------------------------------------
def draw_glyph(cv: Canvas, icon: str, cx: float, cy: float, r: float, bg: str) -> None:
    """Gambar simbol putih dalam kotak [-1,1] * r berpusat di (cx, cy)."""
    def p(x, y):
        return (cx + x * r, cy + y * r)

    def poly(pts):
        return cv.polygon([p(*q) for q in pts])

    if icon == "check":
        cv.paint(cv.polyline([p(-0.55, 0.02), p(-0.17, 0.40), p(0.56, -0.34)], 0.17 * r), WHITE)
    elif icon == "cross":
        for a, b in ((-1, -1), (-1, 1)):
            cv.paint(cv.capsule(p(0.44 * a, 0.44 * b), p(-0.44 * a, -0.44 * b), 0.17 * r), WHITE)
    elif icon == "question":
        arc = [p(0.32 * math.cos(t), -0.27 + 0.32 * math.sin(t)) for t in np.linspace(math.pi, 2.35 * math.pi, 24)]
        cv.paint(cv.polyline(arc + [p(0.02, 0.10), p(0.0, 0.26)], 0.13 * r), WHITE)
        cv.paint(cv.circle(*p(0.0, 0.62), 0.14 * r), WHITE)
    elif icon == "exclaim":
        cv.paint(cv.capsule(p(0.0, -0.52), p(0.0, 0.16), 0.17 * r), WHITE)
        cv.paint(cv.circle(*p(0.0, 0.56), 0.17 * r), WHITE)
    elif icon == "drop":
        cv.paint(cv.circle(*p(0.0, 0.18), 0.45 * r) | poly([(-0.40, -0.02), (0.0, -0.72), (0.40, -0.02)]), WHITE)
        cv.paint(cv.capsule(p(-0.22, 0.20), p(-0.10, 0.42), 0.08 * r), bg)
    elif icon == "hammer":
        cv.paint(cv.capsule(p(-0.45, 0.50), p(0.12, -0.08), 0.12 * r), WHITE)
        cv.paint(poly([(-0.12, -0.55), (0.14, -0.72), (0.70, -0.14), (0.45, 0.10)]), WHITE)
    elif icon == "ramp":
        cv.paint(poly([(-0.66, 0.46), (0.62, -0.40), (0.62, 0.46)]), WHITE)
        cv.paint(cv.round_rect(*p(-0.38, -0.32), *p(0.02, 0.04), 0.06 * r), WHITE)
    elif icon == "pyramid":
        cv.paint(poly([(0.0, -0.60), (0.20, 0.46), (-0.70, 0.46)]), WHITE)
        cv.paint(poly([(0.0, -0.60), (0.68, 0.30), (0.20, 0.46)]), WHITE, 0.6)
    elif icon == "star":
        pts = []
        for i in range(10):
            a, q = -math.pi / 2 + i * math.pi / 5, 0.72 if i % 2 == 0 else 0.32
            pts.append((q * math.cos(a), 0.04 + q * math.sin(a)))
        cv.paint(poly(pts), WHITE)


def _disc_badge(cv: Canvas, cx: float, cy: float, rad: float, bg: str, icon: str) -> None:
    cv.paint(cv.circle(cx, cy, rad), INK)
    cv.paint(cv.circle(cx, cy, rad * 0.935), WHITE)
    cv.paint(cv.circle(cx, cy, rad * 0.815), bg)
    draw_glyph(cv, icon, cx, cy, rad * 0.78, bg)


def badge_image(name: str, icon: str, color: str, size: int = 256):
    cv = Canvas(size, size)
    _disc_badge(cv, size / 2.0, size / 2.0, size * 0.485, color, icon)
    return to_image(f"IMG_{name}", cv.result())


def progress_image(name: str, icons, active_idx: int):
    cell, h = 156, 168
    cv = Canvas(cell * len(icons) + 12, h)
    cy = h / 2.0
    for i, icon in enumerate(icons):
        cx = 6 + cell * i + cell / 2.0
        if i:
            cv.paint(cv.capsule((cx - cell + 62, cy), (cx - 62, cy), 9), INK)
            cv.paint(cv.capsule((cx - cell + 62, cy), (cx - 62, cy), 5), "#22b455" if i <= active_idx else WHITE)
    for i, icon in enumerate(icons):
        cx = 6 + cell * i + cell / 2.0
        if i < active_idx:
            _disc_badge(cv, cx, cy, 63, "#1f9d4c", "check")
        elif i == active_idx:
            _disc_badge(cv, cx, cy, 79, "#f08c12", icon)
        else:
            _disc_badge(cv, cx, cy, 63, "#565d6e", icon)
    return to_image(f"IMG_{name}", cv.result())


def gauge_image(name: str, label: str, value: float, color: str):
    w, h = 660, 176
    cv = Canvas(w, h)
    cv.paint(cv.round_rect(0, 0, w, h, 44), INK)
    cv.paint(cv.round_rect(6, 6, w - 6, h - 6, 38), "#2b2f3a")
    tris = _text_triangles(label, 64)
    tw, th = _extent(tris)
    cv.paint(cv.triangles(tris + np.array([(w - tw) / 2.0, 26.0])), WHITE)
    cv.paint(cv.round_rect(34, 104, w - 34, 148, 22), "#5a6072")
    fill = 34 + (w - 68) * max(0.0, min(1.0, value))
    if fill > 78:
        cv.paint(cv.round_rect(34, 104, fill, 148, 22), color)
        cv.paint(cv.round_rect(48, 111, fill - 14, 121, 5), WHITE, 0.35)
    return to_image(f"IMG_{name}", cv.result())


def pill_images(prefix: str, texts, accent: str):
    """Satu gambar per teks, lebar sama (angka penghitung tidak bergoyang)."""
    all_tris = [_text_triangles(t, 92) for t in texts]
    w = int(max(_extent(t)[0] for t in all_tris)) + 120
    h = 164
    out = []
    for i, tris in enumerate(all_tris):
        cv = Canvas(w, h)
        cv.paint(cv.round_rect(0, 0, w, h, 52), INK)
        cv.paint(cv.round_rect(6, 6, w - 6, h - 6, 46), "#2b2f3a")
        cv.paint(cv.round_rect(w * 0.30, h - 22, w * 0.70, h - 13, 4.5), accent)
        tw, th = _extent(tris)
        cv.paint(cv.triangles(tris + np.array([(w - tw) / 2.0, (h - 14 - th) / 2.0])), WHITE)
        out.append(to_image(f"IMG_{prefix}_{i}", cv.result()))
    return out
