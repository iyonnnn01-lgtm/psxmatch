"""footplan.py — rencana jejak kaki: telapak MENAPAK di satu titik lantai sampai tiba gilirannya melangkah.

Masukan: lintasan badan per frame (posisi + arah hadap). Keluaran: posisi dunia tiap telapak per frame.
Satu kaki melangkah pada satu waktu; titik mendarat dihitung dari posisi badan di masa depan, jadi kaki tumpu
tidak meluncur. Berbalik di tempat juga memicu langkah kecil (badan tidak berputar seperti di piringan).
Murni matematika (tanpa bpy) supaya bisa diuji sendiri.
"""
import math

TELEPORT = 0.15     # m per frame: lompatan sebesar ini = pindah adegan di balik transisi, bukan langkah
MOVING_V = 0.004    # m per frame: di atas ini dianggap berjalan


def _smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _angdiff(a, b):
    return (a - b + math.pi) % (2.0 * math.pi) - math.pi


def plan(xy, yaw, rest, extra=None):
    """xy: [(x, y)] per frame; yaw: [arah hadap dunia, rad] per frame; rest: {"L": (maju, samping), "R": ...} posisi
    telapak pada pose diam relatif badan (samping + = kiri arah hadap); extra(i) -> {"L": (maju, samping), ...}
    geseran kuda-kuda tambahan. Kembali: [{"L": (x, y, angkat, yaw, u_ayun), "R": ...}] per frame."""
    n = len(xy)
    cut = [False] * n
    for i in range(1, n):
        cut[i] = math.hypot(xy[i][0] - xy[i - 1][0], xy[i][1] - xy[i - 1][1]) > TELEPORT

    def clamp_to_scene(i, j):
        """indeks j, dipotong tepat sebelum pindah adegan pertama setelah i."""
        j = min(n - 1, j)
        for k in range(i + 1, j + 1):
            if cut[k]:
                return k - 1
        return j

    def ideal(i, s):
        x, y = xy[i]
        a, b = rest[s]
        if extra is not None:
            ea, eb = extra(i)[s]
            a, b = a + ea, b + eb
        c, sn = math.cos(yaw[i]), math.sin(yaw[i])
        return (x + c * a - sn * b, y + sn * a + c * b)

    def speed(i):
        a, b = max(0, i - 2), clamp_to_scene(i, i + 4)
        while a < i and cut[a + 1]:
            a += 1
        return math.hypot(xy[b][0] - xy[a][0], xy[b][1] - xy[a][1]) / max(1, b - a)

    pos, ang = {}, {}
    swing, last = None, "R"

    def reset(i):
        for s in ("L", "R"):
            pos[s], ang[s] = ideal(i, s), yaw[i]

    reset(0)
    out = []
    for i in range(n):
        if cut[i]:
            reset(i)
            swing = None
        lift, u_now = {"L": 0.0, "R": 0.0}, {"L": None, "R": None}
        v = speed(i)
        if swing is None:
            need = {}
            a, b = max(0, i - 2), clamp_to_scene(i, i + 4)
            mx, my = xy[b][0] - xy[a][0], xy[b][1] - xy[a][1]
            ml = math.hypot(mx, my)
            for s in ("L", "R"):
                q = ideal(i, s)
                ex, ey = q[0] - pos[s][0], q[1] - pos[s][1]
                if v > MOVING_V and ml > 1e-6:      # berjalan: kaki yang sudah di DEPAN tidak perlu melangkah
                    along, side = (ex * mx + ey * my) / ml, abs(ex * my - ey * mx) / ml
                    far_ = math.hypot(max(0.0, along), side)
                else:
                    far_ = math.hypot(ex, ey)
                need[s] = far_ + 0.22 * abs(_angdiff(yaw[i], ang[s]))
            other = "L" if last == "R" else "R"
            thr_now = 0.045 if v > MOVING_V else 0.085
            s = other if need[other] > thr_now and need[last] < need[other] + 0.25 else max(need, key=need.get)
            if need[s] > thr_now:
                ahead = clamp_to_scene(i, i + 14)             # badan baru mulai bergerak: pakai kecepatan sesudahnya
                vf = max(v, math.hypot(xy[ahead][0] - xy[i][0], xy[ahead][1] - xy[i][1]) / 14.0)
                dur = int(round(max(8.0, min(14.0, 13.0 - (vf - 0.025) * 160.0)))) if vf > MOVING_V else 10
                if need["L" if s == "R" else "R"] > 0.12:          # kaki satunya sudah tertinggal: percepat
                    dur = min(dur, 7)
                land = clamp_to_scene(i, i + dur)
                dur = max(2, land - i)
                aim = clamp_to_scene(i, land + (dur // 2 if vf > MOVING_V else 0))
                swing = dict(s=s, t0=i, d=dur, p0=pos[s], a0=ang[s], p1=ideal(aim, s), a1=yaw[aim])
        if swing is not None:
            s = swing["s"]
            u = min(1.0, (i - swing["t0"] + 1) / float(swing["d"]))
            e = _smooth(u)
            (x0, y0), (x1, y1) = swing["p0"], swing["p1"]
            pos[s] = (x0 + (x1 - x0) * e, y0 + (y1 - y0) * e)
            ang[s] = swing["a0"] + _angdiff(swing["a1"], swing["a0"]) * e
            dist = math.hypot(x1 - x0, y1 - y0)
            lift[s] = (0.030 + min(0.055, dist * 0.14)) * math.sin(math.pi * u) ** 2
            u_now[s] = u if u < 1.0 else None
            if u >= 1.0:
                swing, last = None, s
        out.append({s: (pos[s][0], pos[s][1], lift[s], ang[s], u_now[s]) for s in ("L", "R")})
    return out


def stats(xy, yaw, rest, feet):
    """(jarak terjauh telapak dari posisi idealnya, jumlah langkah, indeks frame terjauh) untuk pemeriksaan cepat."""
    far, steps, air, where = 0.0, 0, {"L": False, "R": False}, 0
    for i, fr in enumerate(feet):
        for s in ("L", "R"):
            x, y, lift = fr[s][:3]
            a, b = rest[s]
            c, sn = math.cos(yaw[i]), math.sin(yaw[i])
            d = math.hypot(x - (xy[i][0] + c * a - sn * b), y - (xy[i][1] + sn * a + c * b))
            if d > far:
                far, where = d, i
            up = lift > 0.001
            steps += up and not air[s]
            air[s] = up
    return far, steps, where
