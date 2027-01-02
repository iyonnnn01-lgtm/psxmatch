"""cerah_anim.py — kamera satu take yang terus bergerak, gerak benda "seru", transisi awan, dan jangkar HUD.

    cam = anim.CameraPath([(0, pos, look, lens), ...], jumps=[390])   # jump = frame pindah tempat (di balik awan)
    cam.bake(camera, target, total)
    anim.drop(obj, f_land=40)          # jatuh, memantul, gepeng sesaat
    anim.assemble(objs, f0=10)         # potongan terbang lalu menyusun diri
    anim.cloud_wipe(camera, 390)       # layar tertutup awan di frame 390
    hud = anim.Hud(cam, total); hud.label(...); hud.save(project_dir / "work/hud.json")
"""

import json
import math
import random
from pathlib import Path

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:  # pragma: no cover
    bpy = None
    Vector = None

from . import cerah_look as look
from . import cerah_world as world
from .compat import ensure_material_nodes

FPS = 30


def _smooth(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


def ease_out_back(u: float, s: float = 1.6) -> float:
    u = min(1.0, max(0.0, u)) - 1.0
    return 1.0 + u * u * ((s + 1.0) * u + s)


# ------------------------------------------------------------------------------------------------ kamera
class CameraPath:
    """Kurva Hermite lewat semua kunci (tanpa berhenti di tiap kunci) + ayunan halus yang tak pernah diam.

    `keys`: [(frame, (x,y,z), (lihat_x,y,z), lensa)]. Kunci yang sama dua kali berurutan = tahan pelan.
    `jumps`: frame tempat kamera boleh berpindah seketika (HARUS tertutup `cloud_wipe`)."""

    def __init__(self, keys, *, jumps=(), drift=0.018, tension=0.85):
        self.keys = sorted(keys, key=lambda k: k[0])
        self.jumps = sorted(jumps)
        self.drift = drift
        self.tension = tension
        self.pos, self.look, self.lens = [], [], []

    def _segments(self):
        seg, out, j = [], [], list(self.jumps)
        for k in self.keys:
            while j and k[0] >= j[0]:
                if seg:
                    out.append(seg)
                seg = []
                j.pop(0)
            seg.append(k)
        out.append(seg)
        return [s for s in out if s]

    def _value(self, keys, f, idx):
        """Hermite non-seragam dengan tangen Catmull-Rom; tanpa lompatan lewat batas kunci."""
        ts = [k[0] for k in keys]
        vs = [list(k[idx]) if idx < 3 else [k[idx]] for k in keys]
        if f <= ts[0]:
            return vs[0]
        if f >= ts[-1]:
            return vs[-1]
        i = max(n for n in range(len(ts) - 1) if ts[n] <= f)
        h = ts[i + 1] - ts[i]
        u = (f - ts[i]) / h

        def tangent(n):
            if n == 0 or n == len(ts) - 1:
                a, b = (0, 1) if n == 0 else (n - 1, n)
                return [(q - p) / (ts[b] - ts[a]) * 0.5 for p, q in zip(vs[a], vs[b])]
            out = []
            for c in range(len(vs[n])):
                d0 = (vs[n][c] - vs[n - 1][c]) / (ts[n] - ts[n - 1])
                d1 = (vs[n + 1][c] - vs[n][c]) / (ts[n + 1] - ts[n])
                if d0 * d1 <= 0:
                    out.append(0.0)
                else:
                    m = (vs[n + 1][c] - vs[n - 1][c]) / (ts[n + 1] - ts[n - 1])
                    lim = 3.0 * min(abs(d0), abs(d1))
                    out.append(max(-lim, min(lim, m * self.tension)))
            return out

        m0, m1 = tangent(i), tangent(i + 1)
        u2, u3 = u * u, u * u * u
        return [(2 * u3 - 3 * u2 + 1) * p0 + (u3 - 2 * u2 + u) * h * t0 + (-2 * u3 + 3 * u2) * p1 + (u3 - u2) * h * t1
                for p0, p1, t0, t1 in zip(vs[i], vs[i + 1], m0, m1)]

    def compute(self, total: int):
        segs = self._segments()
        self.pos, self.look, self.lens = [], [], []
        for f in range(total):
            seg = [s for s in segs if s[0][0] <= f]
            seg = seg[-1] if seg else segs[0]
            p = Vector(self._value(seg, f, 1))
            t = Vector(self._value(seg, f, 2))
            lens = self._value(seg, f, 3)[0]
            # ayunan orbit + napas maju-mundur: kamera selalu hidup
            a = self.drift * (math.sin(f / FPS * 0.9) + 0.4 * math.sin(f / FPS * 2.1 + 1.0))
            rel = Matrix.Rotation(a, 3, "Z") @ (p - t)
            rel *= 1.0 + 0.012 * math.sin(f / FPS * 1.3)
            self.pos.append(t + rel)
            self.look.append(t)
            self.lens.append(lens)
        return self

    def bake(self, cam, tgt, total: int):
        if len(self.pos) != total:
            self.compute(total)
        cam.data.sensor_fit = "VERTICAL"
        cam.data.sensor_height = 36.0
        cam.data.clip_end = 600.0
        for f in range(total):
            cam.location = self.pos[f]
            cam.keyframe_insert("location", frame=f)
            cam.rotation_euler = (self.look[f] - self.pos[f]).to_track_quat("-Z", "Y").to_euler()
            cam.keyframe_insert("rotation_euler", frame=f)
            cam.data.lens = self.lens[f]
            cam.data.keyframe_insert("lens", frame=f)
            tgt.location = self.look[f]
            tgt.keyframe_insert("location", frame=f)
        for c in list(cam.constraints):
            cam.constraints.remove(c)
        return self

    def project(self, f: int, point, width: int = 1080, height: int = 1920):
        """Titik dunia -> piksel (x, y dari atas) dan jarak. None bila di belakang kamera."""
        f = min(max(0, f), len(self.pos) - 1)
        rot = (self.look[f] - self.pos[f]).to_track_quat("-Z", "Y").to_matrix()
        p = rot.inverted() @ (Vector(point) - self.pos[f])
        if p.z > -0.05:
            return None
        k = self.lens[f] / 36.0 * height
        return width / 2 + p.x / -p.z * k, height / 2 - p.y / -p.z * k, -p.z

    def max_still(self, thr=0.002):
        """Jumlah frame berurutan terpanjang saat kamera praktis diam (untuk QA)."""
        best = run = 0
        for f in range(1, len(self.pos)):
            moved = (self.pos[f] - self.pos[f - 1]).length / max(1e-3, (self.pos[f] - self.look[f]).length)
            run = run + 1 if moved < thr else 0
            best = max(best, run)
        return best


# ------------------------------------------------------------------------------------------------ gerak benda
def show(o, f0: int, f1=None, children=True):
    """Tampilkan objek (dan anak-anaknya) hanya pada [f0, f1)."""
    objs = [o] + (list(o.children_recursive) if children else [])
    for x in objs:
        if f0 > 0:
            x.hide_render = x.hide_viewport = True
            x.keyframe_insert("hide_render", frame=f0 - 1)
            x.keyframe_insert("hide_viewport", frame=f0 - 1)
        x.hide_render = x.hide_viewport = False
        x.keyframe_insert("hide_render", frame=max(0, f0))
        x.keyframe_insert("hide_viewport", frame=max(0, f0))
        if f1 is not None:
            x.hide_render = x.hide_viewport = True
            x.keyframe_insert("hide_render", frame=f1)
            x.keyframe_insert("hide_viewport", frame=f1)


def _key(o, f, loc=None, scale=None, rot=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=f)
    if scale is not None:
        o.scale = scale
        o.keyframe_insert("scale", frame=f)
    if rot is not None:
        o.rotation_euler = rot
        o.keyframe_insert("rotation_euler", frame=f)


def drop(o, f_land: int, *, height=4.0, fall=12, squash=0.22, hide=True, spin=0.0):
    """Jatuh dipercepat, mendarat gepeng, memantul sekali, diam. Origin objek harus di alasnya."""
    base, s0, r0 = o.location.copy(), o.scale.copy(), o.rotation_euler.copy()
    f0 = f_land - fall
    for i in range(fall + 1):
        u = i / fall
        stretch = 1.0 + squash * 0.6 * u
        _key(o, f0 + i, loc=base + Vector((0, 0, height * (1 - u * u))),
             scale=(s0.x / math.sqrt(stretch), s0.y / math.sqrt(stretch), s0.z * stretch),
             rot=(r0.x, r0.y, r0.z + spin * (1 - u)))
    for df, z, sz in ((2, 0.0, 1 - squash), (6, height * 0.06, 1 + squash * 0.35), (10, 0.0, 1 - squash * 0.35),
                      (14, 0.0, 1.0)):
        _key(o, f_land + df, loc=base + Vector((0, 0, z)),
             scale=(s0.x / math.sqrt(sz), s0.y / math.sqrt(sz), s0.z * sz), rot=r0)
    if hide and f0 > 0:
        show(o, f0)


def pop(o, f0: int, *, dur=10, overshoot=1.7, hide=True):
    """Muncul membesar dengan sedikit lewat batas."""
    s0 = o.scale.copy()
    for i in range(dur + 1):
        k = max(0.001, ease_out_back(i / dur, overshoot))
        _key(o, f0 + i, scale=s0 * k)
    if hide and f0 > 0:
        show(o, f0)


def assemble(objs, f0: int, *, stagger=2.0, dur=14, offset=(0.0, 0.0, 2.6), jitter=1.0, seed=0):
    """Potongan terbang masuk satu per satu lalu mengunci di tempatnya. Mengembalikan frame selesai."""
    rnd = random.Random(seed)
    last = f0
    for n, o in enumerate(objs):
        a = int(round(f0 + n * stagger))
        home, r0, s0 = o.location.copy(), o.rotation_euler.copy(), o.scale.copy()
        start = home + Vector(offset) + Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0, 1))) * jitter
        spin = Vector((rnd.uniform(-1.4, 1.4), rnd.uniform(-1.4, 1.4), rnd.uniform(-1.4, 1.4)))
        for i in range(dur + 1):
            u = i / dur
            k = ease_out_back(u, 1.2)
            _key(o, a + i, loc=start.lerp(home, k), rot=tuple(Vector(r0) + spin * (1 - _smooth(u))),
                 scale=s0 * (0.4 + 0.6 * _smooth(u * 2.0)))
        show(o, a)
        last = a + dur
    return last


def move(o, f0: int, f1: int, p0, p1, *, arc=0.0, ease=True):
    for f in range(f0, f1 + 1):
        u = (f - f0) / max(1, f1 - f0)
        k = _smooth(u) if ease else u
        _key(o, f, loc=Vector(p0).lerp(Vector(p1), k) + Vector((0, 0, arc * math.sin(math.pi * k))))


def particles(name, center, f0: int, *, n=18, color="#ffffff", speed=(0.8, 2.0), up=(1.2, 3.0), size=0.05, life=18,
              gravity=7.0, seed=0, emit=0.15):
    """Percikan/debu: butiran memencar lalu jatuh."""
    rnd = random.Random(seed)
    m = look.mat(f"butir_{color}", color, rough=0.5, vary=0.0, emit=emit)
    verts, faces = world._ico(1)
    out = []
    for i in range(n):
        a = rnd.uniform(0, math.tau)
        v = Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(*speed)
        vz = rnd.uniform(*up)
        o = world.obj(f"{name}{i}", [p * size * rnd.uniform(0.6, 1.4) for p in verts], faces, m)
        for k in range(life + 1):
            t = k / FPS
            z = vz * t - 0.5 * gravity * t * t
            _key(o, f0 + k, loc=Vector(center) + v * t + Vector((0, 0, z)),
                 scale=(1.0 - (k / life) ** 2,) * 3)
        show(o, f0, f0 + life)
        out.append(o)
    return out


def ring(name, center, f0: int, *, r0=0.1, r1=1.4, life=24, thick=0.035, color="#eafcff", flat=True, emit=0.9):
    """Satu cincin melebar (riak air, gelombang suara, hentakan)."""
    seg = 48
    verts = [(math.cos(i / seg * math.tau) * r, math.sin(i / seg * math.tau) * r, 0) for r in (1.0, 1.0 - thick * 2)
             for i in range(seg)]
    faces = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    o = world.obj(name, verts, faces, look.glow(f"cincin_{color}", color, emit), loc=center)
    if not flat:
        o.rotation_euler.x = math.pi / 2
    for k in range(life + 1):
        u = k / life
        s = r0 + (r1 - r0) * (1 - (1 - u) ** 2)
        _key(o, f0 + k, scale=(s, s, 1.0))
    show(o, f0, f0 + life)
    return o


def falling(name, area, z_top: float, z_bot: float, f0: int, f1: int, *, count=160, speed=7.0, length=0.35,
            width=0.012, color="#cfeaff", seed=0, slant=0.06):
    """Hujan: garis-garis jatuh berulang (satu aksi berulang per tetes)."""
    rnd = random.Random(seed)
    x0, x1, y0, y1 = area
    m = look.glow(f"hujan_{color}", color, 0.85)
    me = bpy.data.meshes.new(name)
    w, ln = width / 2, length / 2
    me.from_pydata([(-w, 0, -ln), (w, 0, -ln), (w + slant * length, 0, ln), (-w + slant * length, 0, ln)], [],
                   [(0, 1, 2, 3)])
    me.materials.append(m)
    span = z_top - z_bot
    out = []
    for i in range(count):
        o = bpy.data.objects.new(f"{name}{i}", me)
        bpy.context.scene.collection.objects.link(o)
        x, y, ph = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.random()
        v = speed * rnd.uniform(0.85, 1.15)
        for f in range(f0, f1):
            u = (ph + (f - f0) / FPS * v / span) % 1.0
            o.location = (x - slant * span * u, y, z_top - span * u)
            o.keyframe_insert("location", frame=f)
        show(o, f0, f1)
        out.append(o)
    return out


def _chevron(name, m, size):
    v = [(-size, 0, size * 0.55), (0, 0, -size * 0.35), (size, 0, size * 0.55), (size, 0, size * 0.05),
         (0, 0, -size * 0.85), (-size, 0, size * 0.05)]
    return world.obj(name, v, [(0, 1, 4, 5), (1, 2, 3, 4)], m)


def flow(name, points, f0: int, f1: int, *, color="#eafcff", size=0.11, spacing=0.55, speed=0.9, emit=1.0):
    """Tanda panah berjalan menyusuri jalur (arah aliran). `points` di bidang X-Z menghadap kamera."""
    pts = [Vector(p) for p in points]
    seg = [(b - a).length for a, b in zip(pts, pts[1:])]
    total = sum(seg)

    def at(s):
        for (a, b), ln in zip(zip(pts, pts[1:]), seg):
            if s <= ln:
                d = (b - a).normalized()
                return a + d * s, d
            s -= ln
        return pts[-1], (pts[-1] - pts[-2]).normalized()

    n = max(1, int(total / spacing))
    m = look.glow(f"alir_{color}", color, emit)
    for i in range(n):
        o = _chevron(f"{name}{i}", m, size)
        for f in range(f0, f1):
            s = (i / n * total + (f - f0) / FPS * speed) % total
            p, d = at(s)
            o.location = p
            o.rotation_euler = (0.0, math.atan2(-d.x, -d.z), 0.0)
            grow = min(1.0, s / 0.3, (total - s) / 0.3) * min(1.0, (f - f0) / 8.0)
            o.scale = (max(0.001, grow),) * 3
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
            o.keyframe_insert("scale", frame=f)
        show(o, f0, f1)


def arrow(name, tip, f0: int, f1: int, *, length=0.7, color="#ffd21f", bob=0.09):
    """Panah kuning gemuk menunjuk ke bawah, naik-turun."""
    s = length
    v = [(-0.09 * s, 0, s), (0.09 * s, 0, s), (0.09 * s, 0, 0.42 * s), (0.26 * s, 0, 0.42 * s), (0, 0, 0),
         (-0.26 * s, 0, 0.42 * s), (-0.09 * s, 0, 0.42 * s)]
    o = world.obj(name, v, [(0, 6, 2, 1), (5, 4, 3, 2, 6)], look.glow(f"panah_{color}", color, 1.0), loc=tip)
    for f in range(f0, f1):
        k = max(0.001, ease_out_back((f - f0) / 9.0))
        _key(o, f, loc=Vector(tip) + Vector((0, 0, bob * math.sin((f - f0) / FPS * 7.0))), scale=(k, k, k))
    show(o, f0, f1)
    return o


# ------------------------------------------------------------------------------------------------ transisi awan
def cloud_wipe(cam, f_mid: int, *, path=None, half=11, hold=2, color="#f4f9ff", name="awan_transisi"):
    """Layar tertutup awan (penuh pada f_mid-hold .. f_mid+hold) lalu terbuka lagi."""
    m = bpy.data.materials.new(f"{name}_{f_mid}")
    nt = ensure_material_nodes(m)
    nt.nodes.clear()
    out = look._node(nt, "ShaderNodeOutputMaterial")
    tc = look._node(nt, "ShaderNodeTexCoord")
    noise = look._noise(nt, tc.outputs["Object"], 2.6, 5.0, 0.6)
    amount = look._node(nt, "ShaderNodeValue")
    # alpha = clamp((noise - (1 - 1.6*jumlah)) * 4): jumlah 0 = bening, 1 = putih penuh
    thr = look._math(nt, "SUBTRACT", 1.0, look._math(nt, "MULTIPLY", amount.outputs[0], 1.6))
    alpha = look._math(nt, "MULTIPLY", look._math(nt, "SUBTRACT", noise, thr), 4.0, clamp=True)
    shade = look._mix_rgb(nt, look._maprange(nt, noise, 0.35, 0.65, 0.0, 1.0), look.lin("#d5e8f8"), look.lin(color))
    em = look._node(nt, "ShaderNodeEmission")
    nt.links.new(shade, em.inputs["Color"])
    tr = look._node(nt, "ShaderNodeBsdfTransparent")
    mix = look._node(nt, "ShaderNodeMixShader")
    nt.links.new(alpha, mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    plane = world.obj(f"{name}{f_mid}", [(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [(0, 1, 2, 3)], m)
    plane.parent = cam
    plane.visible_shadow = False
    dist = 0.35
    for f in range(f_mid - half - hold, f_mid + half + hold + 1):
        u = 1.0 - max(0.0, abs(f - f_mid) - hold) / half
        # awan hanya terlihat berubah pada jumlah 0,2..0,56: petakan lurus ke rentang itu supaya masuk bertahap
        amount.outputs[0].default_value = 0.0 if u <= 0.0 else 0.20 + 0.42 * min(1.0, u)
        amount.outputs[0].keyframe_insert("default_value", frame=f)
        lens = path.lens[min(f, len(path.lens) - 1)] if path is not None and path.lens else cam.data.lens
        h = dist * 36.0 / max(1.0, lens) * 0.8
        _key(plane, f, loc=(0.02 * math.sin(f * 0.11), 0.03 * (f - f_mid) / half, -dist), scale=(h, h, 1.0))
    show(plane, f_mid - half - hold, f_mid + half + hold + 1)
    return plane


# ------------------------------------------------------------------------------------------------ HUD (digambar captions.py)
class Hud:
    """Label bergaris penunjuk & angka yang dirender SETELAH frame jadi (tajam, font Poppins)."""

    def __init__(self, path: CameraPath, total: int):
        self.cam, self.total, self.frames = path, total, {}

    def _add(self, f, item):
        self.frames.setdefault(str(f), []).append(item)

    def label(self, f0, f1, anchor, title, value="", *, dx=0, dy=-220, color="#ffd21f"):
        """Kotak judul + nilai, garis ke titik dunia `anchor`. dx, dy = geser kotak dalam piksel 1080x1920.
        `value` boleh daftar [(frame, teks), ...] untuk angka yang berubah."""
        for f in range(f0, min(f1, self.total)):
            # saat awan transisi menutup layar (di sekitar lompatan kamera) label tidak digambar
            if any(abs(f - j) <= 11 for j in getattr(self.cam, "jumps", ())):
                continue
            p = self.cam.project(f, anchor)
            if p is None:
                continue
            text = value
            if isinstance(value, (list, tuple)):
                text = next((t for fr, t in reversed(value) if fr <= f), value[0][1])
            self._add(f, {"k": "label", "a": [round(p[0], 1), round(p[1], 1)], "d": [dx, dy], "title": title,
                          "value": text, "color": color, "age": f - f0})

    def save(self, file) -> None:
        file = Path(file)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"w": 1080, "h": 1920, "frames": self.frames}, ensure_ascii=False))
