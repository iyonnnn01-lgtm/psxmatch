"""Koreografi pemeran (pasangan preset `work` di pose_kit).

Aturan dasarnya: lengan TURUN santai. Tangan hanya naik bila ada benda yang benar-benar dipegang atau dikerjakan;
reaksi diperagakan dengan menoleh, mengangguk, menggeleng, jongkok, dan berjalan.

Contoh (rol cat yang benar-benar dipegang):

    grip = lambda f: roll_at(f) + ROLL_Q @ ROLL_GRIP              # titik genggam di dunia
    TASKS = [(26, 84, "R", grip, 8)]                              # (f0, f1, tangan, titik, ramp)
    xy, speed = path([(0, 92, (0.8, -0.55)), (93, 201, (-1.0, -0.45))])
    face = facing([(0, (0.0, 0.0))], xy, speed)
    look = looks([(0, None), (30, roll_at)], default=lambda f: (xy(f)[0], xy(f)[1] - 6.0, 1.55))
    errors = []
    animate_sequence(rig, [work(0, 201, xy=xy, face=face, speed=speed, look=look,
                                hands=hands(TASKS), errors=errors)])
    print(reach_report(errors, TASKS))                            # harus < 0.03 m
    for f in range(30, 81, 2):
        roll.location = roll_at(f); roll.keyframe_insert("location", frame=f)

Alat dan tangan memakai FUNGSI POSISI YANG SAMA, jadi alat selalu berada di genggaman.
"""
import math

from mathutils import Vector


def smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def track(keys):
    """[(frame, angka | tuple)] -> fungsi(frame), mulus di antara kunci (tuple menjadi Vector)."""
    def fn(f):
        if f <= keys[0][0]:
            v = keys[0][1]
        elif f >= keys[-1][0]:
            v = keys[-1][1]
        else:
            for (fa, va), (fb, vb) in zip(keys, keys[1:]):
                if fa <= f <= fb:
                    u = smooth((f - fa) / float(fb - fa))
                    v = (va + (vb - va) * u) if not isinstance(va, (tuple, Vector)) else tuple(
                        x + (y - x) * u for x, y in zip(va, vb))
                    break
        return Vector(v) if isinstance(v, (tuple, Vector)) else v
    return fn


def hands(tasks):
    """tasks: (f0, f1, "R"|"L", titik | fungsi(frame), ramp[, genggaman]) -> fungsi `hands` untuk preset `work`.
    genggaman: "side" (bawaan: gagang, bor), "top" (telapak ke bawah: tutup, lutut), "under" (menadah: piring)."""
    def fn(f):
        out = {}
        for f0, f1, side, target, ramp, *grip in tasks:
            if f0 < f < f1:
                w = smooth((f - f0) / float(ramp)) * smooth((f1 - f) / float(ramp))
                if w > out.get(side, (None, 0.0))[1]:
                    out[side] = (Vector(target(f) if callable(target) else target), w, grip[0] if grip else "side")
        return out
    return fn


def path(holds):
    """holds: (f0, f1, (x, y) | fungsi(frame)). Di antara dua baris pemeran BERJALAN; jeda 1 frame = pindah
    langsung (hanya boleh di balik transisi kamera). Kembali: (xy(f), speed(f))."""
    def xy(f):
        prev = None
        for f0, f1, at in holds:
            if f < f0 and prev is not None:
                a = prev[2](prev[1]) if callable(prev[2]) else prev[2]
                b = at(f0) if callable(at) else at
                u = (f - prev[1]) / float(f0 - prev[1])
                u = u * u * (3 - 2 * u) * 0.5 + u * 0.5
                return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            if f <= f1:
                return at(f) if callable(at) else at
            prev = (f0, f1, at)
        return prev[2](prev[1]) if callable(prev[2]) else prev[2]

    def speed(f):
        a, b = xy(f - 2), xy(f + 2)
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        return d / 4.0 if d < 0.40 else 0.0       # lompatan besar = pindah adegan, bukan langkah

    def working_move(f):                          # baris berupa fungsi: bergeser sambil bekerja
        return any(callable(at) and f0 <= f <= f1 for f0, f1, at in holds)

    speed.working_move = working_move
    return xy, speed


def facing(keys, xy, speed, min_speed: float = 0.022):
    """keys: (frame, titik (x, y)) yang dihadapi. Saat benar-benar berjalan, badan menghadap arah jalan."""
    def fn(f):
        if speed(f) > min_speed and not speed.working_move(f):
            a, b, (x, y) = xy(f - 2), xy(f + 2), xy(f)
            return (x + (b[0] - a[0]) * 20, y + (b[1] - a[1]) * 20)
        return ([t for f0, t in keys if f0 <= f] or [keys[0][1]])[-1]
    return fn


def looks(keys, default, blend: int = 12):
    """keys: (frame, titik | fungsi(frame) | None = `default`) yang ditatap; pindah tatapan selama `blend` frame."""
    def at(v, f):
        v = default if v is None else v
        return Vector(v(f) if callable(v) else v)

    def fn(f):
        i = max([k for k, (f0, _) in enumerate(keys) if f0 <= f] or [0])
        cur = at(keys[i][1], f)
        if i and f - keys[i][0] < blend:
            cur = at(keys[i - 1][1], f).lerp(cur, smooth((f - keys[i][0]) / float(blend)))
        return cur
    return fn


def work(f0: int, f1: int, *, xy, face, speed=None, look=None, hands=None, crouch=0.0, lean=0.0,
         nods=(), shakes=(), errors=None, pant=0.0) -> dict:
    """Segmen `animate_sequence` untuk preset `work`. `xy`/`face` boleh titik tetap atau fungsi(frame)."""
    return dict(kind="work", f0=f0, f1=f1, at_xy=xy, face_xy=face, speed=speed, look=look, hands=hands,
                crouch=crouch, lean=lean, nods=nods, shakes=shakes, errors=errors, pant=pant)


def reach_report(errors, tasks) -> dict:
    """Jarak terburuk (m) antara genggaman dan bendanya, per tugas tangan. Di atas ±0.03 m terlihat melayang:
    dekatkan posisi berdiri, tambah `crouch`, atau persempit rentang frame."""
    worst = {}
    for f, side, err in errors:
        for f0, f1, sd, *_ in tasks:
            if sd == side and f0 < f < f1:
                worst[f"{f0}{sd}"] = max(worst.get(f"{f0}{sd}", 0.0), round(err, 3))
    return worst
