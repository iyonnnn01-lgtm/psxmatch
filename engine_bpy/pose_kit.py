"""pose_kit.py — pose & gerak karakter yang TIDAK bergantung pada sumbu lokal tulang (Rocketbox Bip01, MPFB2, rig fallback).

Masalah lama: preset di `animation_kit.animate_act` memutar tulang dengan sudut Euler lokal (mis. `upper_arm x=-0.75`).
Sumbu lokal tiap rig berbeda, jadi pada Rocketbox karakter tetap A-pose / lengan terentang. Di sini setiap tulang
DIARAHKAN ke vektor arah di ruang dunia (`aim`), sehingga sumbu lokal tidak penting:

    sk = Skeleton(rig["armature"])
    animate_sequence(rig, [
        dict(kind="idle",  f0=0,  f1=40),
        dict(kind="walk",  f0=41, f1=100, start_xy=(0, 3), end_xy=(0, 0.6)),
        dict(kind="sit",   f0=101, f1=160, seat_z=0.46),
        dict(kind="talk",  f0=161, f1=260),
    ])

Preset: idle, talk, walk, sit, sit_talk (duduk + bicara), point.  Perpindahan antar preset di-blend (smoothstep, `blend` frame).
Arah depan karakter dideteksi dari ujung kaki (fallback: tegak lurus garis bahu), jadi tidak ada asumsi "menghadap -Y".
"""

import math
from typing import Dict, List, Optional, Sequence, Tuple

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:  # hanya di dalam Blender
    bpy = None

from .animation_kit import _BONE_ALIASES

_EXTRA_ALIASES = {
    "neck": ("Bip01 Neck", "Bip01_Neck", "neck", "Neck", "mixamorig:Neck"),
    "foot_L": ("Bip01 L Foot", "Bip01_L_Foot", "foot_L", "foot_l", "LeftFoot", "mixamorig:LeftFoot"),
    "foot_R": ("Bip01 R Foot", "Bip01_R_Foot", "foot_R", "foot_r", "RightFoot", "mixamorig:RightFoot"),
    "hand_L": ("Bip01 L Hand", "Bip01_L_Hand", "hand_L", "hand_l", "LeftHand", "mixamorig:LeftHand"),
    "hand_R": ("Bip01 R Hand", "Bip01_R_Hand", "hand_R", "hand_r", "RightHand", "mixamorig:RightHand"),
    "toe_L": ("Bip01 L Toe0", "Bip01_L_Toe0", "toe_L", "toe_l", "LeftToeBase", "mixamorig:LeftToeBase"),
    "toe_R": ("Bip01 R Toe0", "Bip01_R_Toe0", "toe_R", "toe_r", "RightToeBase", "mixamorig:RightToeBase"),
    "head_top": ("Bip01 HeadNub", "Bip01_HeadNub", "HeadTop_End", "mixamorig:HeadTop_End"),
}
# arah sebuah tulang = dari kepala tulang itu ke kepala tulang anaknya (bukan sumbu Y tulang, yang berbeda tiap rig)
_CHILD = {"spine": "neck", "neck": "head", "head": "head_top",
          "upper_arm_L": "forearm_L", "forearm_L": "hand_L", "upper_arm_R": "forearm_R", "forearm_R": "hand_R",
          "thigh_L": "shin_L", "shin_L": "foot_L", "foot_L": "toe_L",
          "thigh_R": "shin_R", "shin_R": "foot_R", "foot_R": "toe_R"}
_ALIASES = {**_BONE_ALIASES, **_EXTRA_ALIASES}
_ORDER = ["pelvis", "spine", "neck", "head", "upper_arm_L", "forearm_L", "upper_arm_R", "forearm_R",
          "thigh_L", "shin_L", "foot_L", "thigh_R", "shin_R", "foot_R"]
_ALL = _ORDER + ["hand_L", "hand_R", "toe_L", "toe_R", "head_top"]


def _unit(v):
    v = Vector(v)
    return v.normalized() if v.length > 1e-9 else Vector((0.0, 0.0, 1.0))


def _mix(*pairs):
    s = Vector((0.0, 0.0, 0.0))
    for w, v in pairs:
        s += Vector(v) * w
    return _unit(s)


def _smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


class Skeleton:
    """Pembungkus armature: reset, sumbu karakter (depan/samping/atas), aim per tulang."""

    def __init__(self, arm):
        self.arm = arm
        self.pb: Dict[str, object] = {}
        for canon in _ALL:
            for cand in _ALIASES.get(canon, (canon,)):
                if cand in arm.pose.bones:
                    self.pb[canon] = arm.pose.bones[cand]
                    break
        self.up = Vector((0.0, 0.0, 1.0))
        self.fwd = Vector((0.0, -1.0, 0.0))
        self.lat = Vector((1.0, 0.0, 0.0))
        self.out: Dict[str, Vector] = {"L": Vector((-1, 0, 0)), "R": Vector((1, 0, 0))}
        self.rest_dir: Dict[str, Vector] = {}
        self.len: Dict[str, float] = {}
        self.pelvis_z = 0.9
        self.ankle_z = 0.08
        self.head_yaw = 0.0
        self.refresh()
        missing = [c for c in _ORDER if c not in self.pb]
        print(f"[POSE] {arm.name}: fwd={tuple(round(v, 2) for v in self.fwd)} lat={tuple(round(v, 2) for v in self.lat)} "
              f"pelvis_z={self.pelvis_z:.2f} ankle_z={self.ankle_z:.2f} thigh={self.len.get('thigh_L', 0):.2f} "
              f"shin={self.len.get('shin_L', 0):.2f} missing={missing} "
              f"rest(spine={tuple(round(v, 2) for v in self.rest_dir.get('spine', (0, 0, 0)))}, "
              f"arm_L={tuple(round(v, 2) for v in self.rest_dir.get('upper_arm_L', (0, 0, 0)))}, "
              f"thigh_L={tuple(round(v, 2) for v in self.rest_dir.get('thigh_L', (0, 0, 0)))})")

    # ----------------------------------------------------------------- dasar
    def _world(self, v):
        return self.arm.matrix_world @ Vector(v)

    def _ends(self, canon: str):
        """(awal, akhir) dunia untuk arah tulang: kepala tulang -> kepala tulang anak (atau ekor tulang bila tak ada anak)."""
        pb = self.pb[canon]
        a = self._world(pb.head)
        ch = self.pb.get(_CHILD.get(canon, ""))
        b = self._world(ch.head) if ch is not None else self._world(pb.tail)
        return a, b

    def _dir_world(self, canon: str) -> Vector:
        a, b = self._ends(canon)
        return _unit(b - a)

    def reset(self) -> None:
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()

    def refresh(self) -> None:
        """Hitung ulang sumbu & panjang tulang pada pose diam (dipanggil tiap frame karena yaw armature berubah)."""
        self.reset()
        pb = self.pb
        horiz = lambda v: _unit(Vector((v.x, v.y, 0.0)))
        if "upper_arm_L" in pb and "upper_arm_R" in pb:
            self.lat = horiz(self._world(pb["upper_arm_L"].head) - self._world(pb["upper_arm_R"].head))
        self.out = {"L": self.lat.copy(), "R": -self.lat}
        fwd = None
        for k in ("foot_L", "foot_R"):
            if k in pb:
                a, b = self._ends(k)
                v = b - a
                if Vector((v.x, v.y, 0.0)).length > 0.03:
                    fwd = horiz(v)
                    break
        self.fwd = fwd if fwd is not None else horiz(self.lat.cross(self.up))
        for k in pb:
            if k in _ORDER:
                self.rest_dir[k] = self._dir_world(k)
                a, b = self._ends(k)
                self.len[k] = (b - a).length
        if "pelvis" in pb:
            self.pelvis_z = self._world(pb["pelvis"].head).z
        if "foot_L" in pb:
            self.ankle_z = self._world(pb["foot_L"].head).z

    def side_out(self, canon: str) -> Vector:
        return self.out["L" if canon.endswith("_L") else "R"]

    # ----------------------------------------------------------------- aim
    def aim(self, canon: str, direction) -> None:
        pb = self.pb.get(canon)
        if pb is None:
            return
        d = _unit(direction)
        cur = self._dir_world(canon)
        q = cur.rotation_difference(d)
        M = self.arm.matrix_world.to_3x3().normalized()
        R = M.inverted() @ q.to_matrix() @ M
        m = pb.matrix.copy()
        new3 = R @ m.to_3x3()
        newm = new3.to_4x4()
        newm.translation = m.translation
        pb.matrix = newm
        bpy.context.view_layer.update()

    def shift_pelvis(self, delta_world) -> None:
        pb = self.pb.get("pelvis")
        if pb is None:
            return
        M = self.arm.matrix_world.to_3x3()
        d = M.inverted() @ Vector(delta_world)
        m = pb.matrix.copy()
        m.translation = m.translation + d
        pb.matrix = m
        bpy.context.view_layer.update()

    def apply(self, dirs: Dict[str, Vector], pelvis_delta=(0.0, 0.0, 0.0)) -> None:
        self.reset()
        if Vector(pelvis_delta).length > 1e-6:
            self.shift_pelvis(pelvis_delta)
        for canon in _ORDER:
            if canon in dirs:
                self.aim(canon, dirs[canon])
        if abs(self.head_yaw) > 1e-4:
            self.twist("head", self.head_yaw)

    def twist(self, canon: str, angle: float) -> None:
        """Putar tulang pada sumbu tegak dunia (menoleh); `aim` tidak bisa menyatakan putaran pada sumbu tulang."""
        pb = self.pb.get(canon)
        if pb is None:
            return
        M = self.arm.matrix_world.to_3x3().normalized()
        R = M.inverted() @ Matrix.Rotation(angle, 3, "Z") @ M
        m = pb.matrix.copy()
        newm = (R @ m.to_3x3()).to_4x4()
        newm.translation = m.translation
        pb.matrix = newm
        bpy.context.view_layer.update()

    def head_pos(self, canon: str) -> Vector:
        return self._world(self.pb[canon].head)

    def key(self, frame: int) -> None:
        for pb in self.arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_euler", frame=frame)
            pb.keyframe_insert(data_path="location", frame=frame)


# ============================================================================ preset
def _head_dirs(sk: Skeleton, nod: float = 0.0, turn: float = 0.0) -> Dict[str, Vector]:
    """Leher & kepala diarahkan relatif terhadap arah DIAM-nya (bukan 'tegak lurus ke atas'): sumbu kepala Rocketbox
    miring ke depan pada pose diam, memaksanya vertikal membuat kepala menengadah."""
    n = sk.rest_dir.get("neck", sk.up)
    h = sk.rest_dir.get("head", sk.up)
    return {"neck": _mix((1.0, n), (nod * 0.5, sk.fwd)),
            "head": _mix((1.0, h), (nod, sk.fwd), (turn, sk.lat))}


def _relaxed_arms(sk: Skeleton, bend: float = 0.15, swing=(0.0, 0.0), spread: float = 0.2) -> Dict[str, Vector]:
    U, F = sk.up, sk.fwd
    d = {}
    for i, s in enumerate(("L", "R")):
        o = sk.out[s]
        a = swing[i]
        d[f"upper_arm_{s}"] = _mix((-1.0, U), (spread, o), (a, F))
        d[f"forearm_{s}"] = _mix((-1.0, U), (-0.06, o), (bend + max(0.0, a) * 0.4, F))
    return d


def _stand_legs(sk: Skeleton) -> Dict[str, Vector]:
    U = sk.up
    d = {}
    for s in ("L", "R"):
        d[f"thigh_{s}"] = _mix((-1.0, U), (0.03, sk.out[s]))
        d[f"shin_{s}"] = _mix((-1.0, U), (0.0, sk.out[s]))
        d[f"foot_{s}"] = sk.rest_dir.get(f"foot_{s}", sk.fwd)
    return d


def pose_idle(sk: Skeleton, t: float, **kw):
    U, F, lat = sk.up, sk.fwd, sk.lat
    breathe = math.sin(t * 2.0) * 0.012
    sway = math.sin(t * 0.9)
    d = {}
    d["spine"] = _mix((1.0, U), (0.03 + breathe, F), (0.02 * sway, lat))
    d.update(_head_dirs(sk, 0.02 + 0.015 * math.sin(t * 1.1), 0.07 * math.sin(t * 0.7)))
    d.update(_relaxed_arms(sk, bend=0.22 + 0.04 * math.sin(t * 1.3), swing=(0.03 * math.sin(t * 1.1), 0.03 * math.sin(t * 1.1 + 1.0))))
    d.update(_stand_legs(sk))
    return d, lat * (0.010 * sway)


def pose_talk(sk: Skeleton, t: float, hand: str = "R", **kw):
    U, F, lat = sk.up, sk.fwd, sk.lat
    g = 0.5 + 0.5 * math.sin(t * 4.6)
    g2 = 0.5 + 0.5 * math.sin(t * 3.1 + 1.2)
    d = {}
    d["spine"] = _mix((1.0, U), (0.05 + 0.02 * g2, F))
    d.update(_head_dirs(sk, 0.03 + 0.04 * math.sin(t * 3.4), 0.06 * math.sin(t * 1.3)))
    d.update(_relaxed_arms(sk, bend=0.25, swing=(0.02, 0.02)))
    s, other = hand, ("L" if hand == "R" else "R")
    o = sk.out[s]
    d[f"upper_arm_{s}"] = _mix((-0.55, U), (0.50 + 0.1 * g, F), (0.28, o))
    d[f"forearm_{s}"] = _mix((0.78, F), (0.30 + 0.45 * g, U), (-0.18, o))
    d[f"forearm_{other}"] = _mix((-0.75, U), (0.65, F), (-0.1, sk.out[other]))
    d.update(_stand_legs(sk))
    return d, lat * (0.006 * math.sin(t * 0.8))


def pose_point(sk: Skeleton, t: float, hand: str = "R", **kw):
    d, delta = pose_idle(sk, t)
    s = hand
    o = sk.out[s]
    d[f"upper_arm_{s}"] = _mix((0.97, sk.fwd), (0.18, sk.up), (0.12, o))
    d[f"forearm_{s}"] = _mix((0.97, sk.fwd), (0.15, sk.up))
    d["spine"] = _mix((1.0, sk.up), (0.07, sk.fwd))
    return d, delta


def pose_walk(sk: Skeleton, t: float, phase: float = 0.0, amp: float = 0.48, lean: float = 0.07, bob: float = 0.03,
              elbow: float = 0.55, **kw):
    U, F, lat = sk.up, sk.fwd, sk.lat
    d = {}
    for i, s in enumerate(("L", "R")):
        p = phase + (math.pi if s == "R" else 0.0)
        th = math.sin(p) * amp
        knee = max(0.0, -math.cos(p)) * 0.95
        d[f"thigh_{s}"] = _mix((-math.cos(th), U), (math.sin(th), F), (0.03, sk.out[s]))
        a2 = th - knee
        d[f"shin_{s}"] = _mix((-math.cos(a2), U), (math.sin(a2), F))
        d[f"foot_{s}"] = sk.rest_dir.get(f"foot_{s}", F)
        arm_a = -math.sin(p) * amp * 0.85
        d[f"upper_arm_{s}"] = _mix((-math.cos(arm_a), U), (math.sin(arm_a), F), (0.14, sk.out[s]))
        fa = arm_a + elbow + max(0.0, arm_a) * 0.5
        d[f"forearm_{s}"] = _mix((-math.cos(fa), U), (math.sin(fa), F))
    d["spine"] = _mix((1.0, U), (lean, F), (0.03 * math.sin(phase), lat))
    d.update(_head_dirs(sk, -lean * 0.8, 0.0))  # kepala tetap menatap ke depan walau badan condong
    return d, U * (abs(math.sin(phase)) * bob)


def pose_sit(sk: Skeleton, t: float, seat_z: float = 0.46, lean: float = 0.05, hands_on_lap: bool = True, **kw):
    U, F, lat = sk.up, sk.fwd, sk.lat
    pelvis_target = seat_z + 0.10
    drop = sk.pelvis_z - pelvis_target
    th_len = max(0.2, sk.len.get("thigh_L", 0.45))
    sh_len = max(0.2, sk.len.get("shin_L", 0.42))
    s_alpha = (pelvis_target - sh_len - sk.ankle_z) / th_len   # sin(sudut paha ke bawah) agar kaki menapak lantai
    alpha = math.asin(max(-0.35, min(0.55, s_alpha)))
    breathe = math.sin(t * 2.0) * 0.01
    d = {}
    for s in ("L", "R"):
        o = sk.out[s]
        d[f"thigh_{s}"] = _mix((math.cos(alpha), F), (-math.sin(alpha), U), (0.07, o))
        d[f"shin_{s}"] = _mix((-1.0, U), (0.10, F))
        d[f"foot_{s}"] = sk.rest_dir.get(f"foot_{s}", F)
    d["spine"] = _mix((1.0, U), (lean + breathe, F))
    d.update(_head_dirs(sk, 0.03 + 0.015 * math.sin(t * 1.0), 0.05 * math.sin(t * 0.6)))
    for s in ("L", "R"):
        o = sk.out[s]
        d[f"upper_arm_{s}"] = _mix((-1.0, U), (0.12, o), (0.12, F))
        if hands_on_lap:
            d[f"forearm_{s}"] = _mix((0.8, F), (-0.45, U), (-0.18, o))
        else:
            d[f"forearm_{s}"] = _mix((-1.0, U), (0.3, F))
    return d, -U * drop


def pose_sit_talk(sk: Skeleton, t: float, hand: str = "R", seat_z: float = 0.46, **kw):
    """Duduk sambil bicara: kaki/pinggul dari pose_sit, lengan dan kepala dari pose_talk."""
    d, delta = pose_sit(sk, t, seat_z=seat_z, hands_on_lap=False)
    talk, _ = pose_talk(sk, t, hand=hand)
    for k in ("upper_arm_L", "forearm_L", "upper_arm_R", "forearm_R", "head", "neck"):
        d[k] = talk[k]
    return d, delta


def pose_hold_up(sk: Skeleton, t: float, hand: str = "R", **kw):
    """Mengangkat barang (petunjuk) setinggi dada-bahu, kepala menunduk melihatnya."""
    d, delta = pose_idle(sk, t)
    s = hand
    o = sk.out[s]
    d[f"upper_arm_{s}"] = _mix((0.70, sk.fwd), (-0.30, sk.up), (0.25, o))
    d[f"forearm_{s}"] = _mix((0.50, sk.fwd), (0.85 + 0.05 * math.sin(t * 2.8), sk.up))
    d["spine"] = _mix((1.0, sk.up), (0.05, sk.fwd))
    d.update(_head_dirs(sk, 0.10, 0.0))
    return d, delta


def pose_panic(sk: Skeleton, t: float, **kw):
    """Panik: kedua lengan terangkat dan mengibas, badan melompat kecil, kepala menoleh cepat."""
    U, F, lat = sk.up, sk.fwd, sk.lat
    w = math.sin(t * 14.0)
    d = {}
    for i, s in enumerate(("L", "R")):
        o = sk.out[s]
        sg = w if s == "L" else -w
        d[f"upper_arm_{s}"] = _mix((0.55, U), (0.75, o), (0.25 * sg, F))
        d[f"forearm_{s}"] = _mix((0.8, U), (0.45 * sg, o), (0.35 + 0.2 * sg, F))
    d["spine"] = _mix((1.0, U), (-0.03, F))
    d.update(_head_dirs(sk, 0.0, 0.35 * math.sin(t * 10.0)))
    d.update(_stand_legs(sk))
    return d, U * (abs(math.sin(t * 11.0)) * 0.06)


def pose_cheer(sk: Skeleton, t: float, **kw):
    """Bersorak sambil melompat: lengan membentuk V ke atas, lutut menekuk saat mendarat."""
    U, F, lat = sk.up, sk.fwd, sk.lat
    ph = t * 7.5
    hop = abs(math.sin(ph))
    d = {}
    for s in ("L", "R"):
        o = sk.out[s]
        d[f"upper_arm_{s}"] = _mix((0.80, U), (0.55, o), (0.10 * math.sin(ph * 1.2), F))
        d[f"forearm_{s}"] = _mix((0.9, U), (0.35, o))
        d[f"thigh_{s}"] = _mix((-1.0, U), (0.03, o), (0.25 * (1.0 - hop), F))
        d[f"shin_{s}"] = _mix((-1.0, U), (-0.35 * (1.0 - hop), F))
        d[f"foot_{s}"] = sk.rest_dir.get(f"foot_{s}", F)
    d["spine"] = _mix((1.0, U), (-0.05, F))
    d.update(_head_dirs(sk, -0.05, 0.0))
    return d, U * (hop * 0.20)


def pose_sprint(sk: Skeleton, t: float, **kw):
    """Lari di tempat: walk dipercepat dengan ayunan besar, badan condong ke depan."""
    d, delta = pose_walk(sk, t, phase=t * 10.5, amp=0.80)
    d["spine"] = _mix((1.0, sk.up), (0.22, sk.fwd))
    d.update(_head_dirs(sk, -0.12, 0.0))
    return d, sk.up * (abs(math.sin(t * 10.5)) * 0.08)


def pose_drive(sk: Skeleton, t: float, seat_z: float = 0.46, **kw):
    """Menyetir: duduk, kedua tangan memegang setir di depan dada dan bergoyang kecil."""
    d, delta = pose_sit(sk, t, seat_z=seat_z, hands_on_lap=False, lean=0.0)
    steer = math.sin(t * 4.2) * 0.22
    for s in ("L", "R"):
        o = sk.out[s]
        sg = steer if s == "L" else -steer
        d[f"upper_arm_{s}"] = _mix((-0.30, sk.up), (0.85, sk.fwd), (0.15 + sg * 0.3, o))
        d[f"forearm_{s}"] = _mix((0.95, sk.fwd), (0.15, sk.up), (-0.10 + sg * 0.2, o))
    return d, delta


def pose_brush(sk: Skeleton, t: float, hand: str = "R", **kw):
    """Menyikat gigi: tangan di depan mulut dengan gerak bolak-balik cepat."""
    d, delta = pose_idle(sk, t)
    s = hand
    o = sk.out[s]
    d[f"upper_arm_{s}"] = _mix((0.35, sk.fwd), (-0.60, sk.up), (0.30, o))
    d[f"forearm_{s}"] = _mix((0.40, sk.fwd), (0.95, sk.up), (-0.30 + 0.22 * math.sin(t * 16.0), o))
    d.update(_head_dirs(sk, 0.06, 0.0))
    return d, delta


def pose_surprise(sk: Skeleton, t: float, lt: float = 9.0, **kw):
    """Kaget: badan terlempar ke belakang sebentar (0,2 s), lengan terangkat menekuk, lalu menegang dan bernapas cepat."""
    U, F = sk.up, sk.fwd
    k = math.exp(-max(0.0, lt) * 5.0)          # 1 saat kaget, meluruh
    hold = 1.0 - 0.45 * k
    d = {}
    for s in ("L", "R"):
        o = sk.out[s]
        d[f"upper_arm_{s}"] = _mix((-0.35 * hold, U), (0.25 + 0.2 * k, F), (0.85, o))
        d[f"forearm_{s}"] = _mix((0.75, U), (0.45 * (1.0 - k), F), (0.35 * hold, o))
    d["spine"] = _mix((1.0, U), (-0.12 * k + 0.02, F))
    d.update(_head_dirs(sk, -0.18 * k + 0.03, 0.0))
    d.update(_stand_legs(sk))
    return d, U * (0.07 * k * (1.0 - min(1.0, lt * 4.0)) + 0.004 * math.sin(t * 22.0))


def pose_shrug(sk: Skeleton, t: float, lt: float = 9.0, **kw):
    """Angkat bahu: dua lengan menekuk dengan telapak terbuka, kepala miring sedikit."""
    U, F = sk.up, sk.fwd
    k = min(1.0, lt * 3.0)
    d = {}
    for s in ("L", "R"):
        o = sk.out[s]
        d[f"upper_arm_{s}"] = _mix((-0.75, U), (0.20, F), (0.55 * k + 0.25, o))
        d[f"forearm_{s}"] = _mix((0.40 * k, U), (0.85, F), (0.50 * k, o))
    d["spine"] = _mix((1.0, U), (0.0, F))
    d.update(_head_dirs(sk, 0.0, 0.10 * k * math.sin(lt * 2.0 + 1.0)))
    d.update(_stand_legs(sk))
    return d, U * (0.012 * k)


def pose_wave(sk: Skeleton, t: float, hand: str = "R", **kw):
    """Melambai: lengan atas terangkat ke samping-atas, lengan bawah mengayun."""
    d, delta = pose_idle(sk, t)
    s = hand
    o = sk.out[s]
    sw = math.sin(t * 9.0)
    d[f"upper_arm_{s}"] = _mix((0.35, sk.up), (0.85, o), (0.15, sk.fwd))
    d[f"forearm_{s}"] = _mix((0.95, sk.up), (0.35 * sw, o), (0.15, sk.fwd))
    d.update(_head_dirs(sk, 0.02, 0.0))
    return d, delta


def pose_pull(sk: Skeleton, t: float, phase: float = 0.0, amp: float = 0.34, lean: float = 0.26, **kw):
    """Menghela kereta: berjalan condong ke depan, dua tangan di bahu memegang tali yang membentang ke belakang."""
    d, delta = pose_walk(sk, t, phase=phase, amp=amp, lean=lean, bob=0.02, elbow=0.4)
    U, F = sk.up, sk.fwd
    for s in ("L", "R"):
        d[f"upper_arm_{s}"] = _mix((-0.75, U), (0.35, F), (0.18, sk.out[s]))
        d[f"forearm_{s}"] = _mix((0.85, U), (0.30, F), (-0.25, sk.out[s]))
    d.update(_head_dirs(sk, 0.06, 0.0))
    return d, delta


def pose_push(sk: Skeleton, t: float, phase: float = 0.0, amp: float = 0.30, lean: float = 0.24, **kw):
    """Mendorong beban: berjalan condong ke depan, dua tangan lurus ke depan setinggi dada."""
    d, delta = pose_walk(sk, t, phase=phase, amp=amp, lean=lean, bob=0.02, elbow=0.3)
    U, F = sk.up, sk.fwd
    for s in ("L", "R"):
        d[f"upper_arm_{s}"] = _mix((0.7, F), (-0.45, U), (0.05, sk.out[s]))
        d[f"forearm_{s}"] = _mix((0.97, F), (0.08, U))
    d.update(_head_dirs(sk, 0.03, 0.0))
    return d, delta


def pose_present(sk: Skeleton, t: float, hand: str = "R", **kw):
    """Pemandu mempersilakan/menunjukkan: satu lengan menyapu ke samping dengan telapak terbuka, tangan lain di pinggang."""
    d, delta = pose_idle(sk, t)
    s = hand
    other = "L" if s == "R" else "R"
    sw = 0.5 + 0.5 * math.sin(t * 1.6)
    d[f"upper_arm_{s}"] = _mix((0.15, sk.up), (0.92, sk.out[s]), (0.30 + 0.12 * sw, sk.fwd))
    d[f"forearm_{s}"] = _mix((0.55, sk.fwd), (0.35, sk.out[s]), (0.22 + 0.15 * sw, sk.up))
    d[f"upper_arm_{other}"] = _mix((-0.8, sk.up), (0.45, sk.out[other]))
    d[f"forearm_{other}"] = _mix((-0.25, sk.up), (0.75, sk.fwd), (-0.30, sk.out[other]))
    d["spine"] = _mix((1.0, sk.up), (0.04, sk.fwd))
    d.update(_head_dirs(sk, 0.03, 0.05 * math.sin(t * 0.9)))
    return d, delta


def pose_hit(sk: Skeleton, t: float, **kw):
    """Memahat/memukul: badan membungkuk, satu tangan memegang pahat, tangan lain mengayun palu naik-turun."""
    d, delta = pose_idle(sk, t)
    U, F = sk.up, sk.fwd
    g = math.sin(t * 7.0)
    d["spine"] = _mix((1.0, U), (0.30, F))
    for s in ("L", "R"):
        d[f"upper_arm_{s}"] = _mix((-0.25, U), (0.80, F), (0.05, sk.out[s]))
    d["forearm_R"] = _mix((0.55, F), (0.75 * g, U))
    d["forearm_L"] = _mix((0.92, F), (-0.30, U))
    d.update(_head_dirs(sk, 0.10, 0.0))
    return d, delta


def pose_haul(sk: Skeleton, t: float, phase: float = 0.0, amp: float = 0.36, lean: float = 0.45, **kw):
    """Menarik tali: badan condong ke depan, dua tangan di BELAKANG pinggul menggenggam tali yang menuju beban.
    Tangan berada kira-kira 0,14 m di belakang posisi kaki, setinggi 0,86 m (pasang ujung tali di sana)."""
    d, delta = pose_walk(sk, t, phase=phase, amp=amp, lean=lean, bob=0.02, elbow=0.2)
    U, F = sk.up, sk.fwd
    for s in ("L", "R"):
        d[f"upper_arm_{s}"] = _mix((-0.80, U), (-0.50, F), (0.10, sk.out[s]))
        d[f"forearm_{s}"] = _mix((-0.75, U), (-0.45, F), (-0.12, sk.out[s]))
    d.update(_head_dirs(sk, 0.04, 0.0))
    return d, delta


def pose_tug(sk: Skeleton, t: float, **kw):
    """`haul` di tempat: kaki berdesak, badan makin condong dan gemetar (bebannya nyaris tidak bergerak)."""
    return pose_haul(sk, t, phase=t * 4.0, amp=0.20, lean=0.60 + 0.04 * math.sin(t * 24.0))


def pose_shove(sk: Skeleton, t: float, phase: float = 0.0, amp: float = 0.34, lean: float = 0.45, **kw):
    """Mendorong beban setinggi pinggang-dada: badan condong, dua tangan menempel di depan."""
    d, delta = pose_walk(sk, t, phase=phase, amp=amp, lean=lean, bob=0.02, elbow=0.2)
    U, F = sk.up, sk.fwd
    for s in ("L", "R"):
        d[f"upper_arm_{s}"] = _mix((0.62, F), (-0.75, U), (0.08, sk.out[s]))
        d[f"forearm_{s}"] = _mix((0.97, F), (-0.08, U))
    d.update(_head_dirs(sk, 0.02, 0.0))
    return d, delta


def pose_brace(sk: Skeleton, t: float, **kw):
    """`shove` di tempat: mendorong sekuat tenaga tanpa maju."""
    return pose_shove(sk, t, phase=t * 4.0, amp=0.20, lean=0.55 + 0.04 * math.sin(t * 24.0))


def pose_smash(sk: Skeleton, t: float, lt: float = 0.0, beats=(), **kw):
    """Pukulan palu bertenaga: ancang-ancang tinggi, hantam cepat pada tiap `beats` (detik sejak awal segmen)."""
    d, delta = pose_idle(sk, t)
    U, F = sk.up, sk.fwd
    up = 0.30                                   # 0 = menghantam, 1 = terangkat tinggi
    for b in beats:
        dt = b - lt
        if 0.0 < dt <= 0.14:
            up = dt / 0.14                      # ayunan turun cepat
            break
        if 0.14 < dt <= 0.60:
            up = 0.30 + 0.70 * _smooth((0.60 - dt) / 0.34)
            break
        if -0.22 <= dt <= 0.0:
            up = 0.0                            # tahan sesaat setelah kena
            break
    o = sk.out["R"]
    d["upper_arm_R"] = _mix((1.0 - up, _mix((-0.45, U), (0.85, F), (0.06, o))), (up, _mix((0.75, U), (0.35, F), (0.30, o))))
    d["forearm_R"] = _mix((1.0 - up, _mix((0.95, F), (-0.30, U))), (up, _mix((0.95, U), (-0.15, F))))
    d["upper_arm_L"] = _mix((-0.40, U), (0.80, F), (0.05, sk.out["L"]))
    d["forearm_L"] = _mix((0.90, F), (-0.28, U))
    d["spine"] = _mix((1.0, U), (0.40 - 0.42 * up, F))
    d.update(_head_dirs(sk, 0.12 - 0.10 * up, 0.0))
    return d, delta


def pose_strain(sk: Skeleton, t: float, **kw):
    """Menghela sekuat tenaga tetapi nyaris tidak maju: badan sangat condong, kaki berdesak, tubuh gemetar."""
    d, delta = pose_pull(sk, t, phase=t * 5.0, amp=0.24, lean=0.50 + 0.03 * math.sin(t * 27.0))
    d.update(_head_dirs(sk, 0.18, 0.06 * math.sin(t * 9.0)))
    return d, delta


def pose_pour(sk: Skeleton, t: float, **kw):
    """Menuang air dari kendi: dua tangan memegang di depan, badan membungkuk, kendi dimiringkan."""
    d, delta = pose_idle(sk, t)
    U, F = sk.up, sk.fwd
    for s in ("L", "R"):
        o = sk.out[s]
        d[f"upper_arm_{s}"] = _mix((-0.55, U), (0.75, F), (0.02, o))
        d[f"forearm_{s}"] = _mix((0.95, F), (0.05 + 0.05 * math.sin(t * 6.0), U), (-0.22, o))
    d["spine"] = _mix((1.0, U), (0.24, F))
    d.update(_head_dirs(sk, 0.16, 0.0))
    return d, delta


GRIP = 0.065  # jarak pergelangan ke tengah genggaman


def _ik2(root: Vector, target: Vector, l1: float, l2: float, pole: Vector):
    """IK dua tulang: arah tulang atas & bawah supaya ujungnya sampai (atau sedekat mungkin) ke `target`."""
    v = target - root
    d = max(abs(l1 - l2) + 1e-3, min(l1 + l2 - 1e-3, v.length))
    u = v.normalized()
    ca = max(-1.0, min(1.0, (l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d)))
    p = pole - u * pole.dot(u)
    p = p.normalized() if p.length > 1e-6 else u.orthogonal().normalized()
    mid = root + (u * ca + p * math.sqrt(max(0.0, 1.0 - ca * ca))) * l1
    end = root + u * d
    return (mid - root).normalized(), (end - mid).normalized(), end


def _val(v, frame):
    return v(frame) if callable(v) else v


def pose_work(sk: Skeleton, t: float, frame: int = 0, hands=None, crouch=0.0, lean=0.0, look=None, nods=(), shakes=(),
              speed=None, errors=None, **kw):
    """Gerak sehari-hari: lengan SELALU turun santai, kecuali `hands(frame)` -> {"R"/"L": (titik_dunia, bobot 0..1)}
    meminta tangan memegang sesuatu (IK). `look` titik yang ditatap; `nods`/`shakes` angguk & geleng; `speed` > 0
    membuat kaki melangkah."""
    U, F, lat = sk.up, sk.fwd, sk.lat
    c = max(0.0, _val(crouch, frame))
    ln = _val(lean, frame)
    mv = _val(speed, frame) if speed is not None else 0.0
    breathe = math.sin(t * 2.0) * 0.010
    sway = math.sin(t * 0.9) * (1.0 - min(1.0, c * 4.0))
    step = min(1.0, mv / 0.012)
    phase = frame * 0.42
    d = {}
    d["spine"] = _mix((1.0, U), (0.025 + breathe + ln + 0.35 * c, F), (0.012 * sway, lat))
    swing = 0.22 * step * math.sin(phase)
    d.update(_relaxed_arms(sk, bend=0.20 + 0.02 * math.sin(t * 1.3), swing=(swing, -swing), spread=0.17))
    d.update(_stand_legs(sk))
    delta = -U * (c - abs(math.sin(phase)) * 0.018 * step) - F * (0.22 * c) + lat * (0.006 * sway)

    sk.reset()
    ankle = {s: sk.head_pos(f"foot_{s}") for s in ("L", "R")}
    sk.shift_pelvis(delta)
    if c > 0.015 or step > 0.05:
        for i, s in enumerate(("L", "R")):
            lift = max(0.0, math.sin(phase + i * math.pi))
            tgt = ankle[s] + U * (0.075 * step * lift) + F * (0.09 * step * math.cos(phase + i * math.pi))
            tgt += F * ((0.07 if s == "L" else -0.09) * min(1.0, c * 3.0))  # jongkok: satu kaki di depan
            up_d, lo_d, _ = _ik2(sk.head_pos(f"thigh_{s}"), tgt, sk.len[f"thigh_{s}"], sk.len[f"shin_{s}"],
                                 F + sk.out[s] * 0.12)
            d[f"thigh_{s}"], d[f"shin_{s}"] = up_d, lo_d
    sk.aim("spine", d["spine"])

    want = hands(frame) if hands else {}
    for s, (tgt, w) in want.items():
        if w <= 0.001:
            continue
        tgt = Vector(tgt)
        shoulder = sk.head_pos(f"upper_arm_{s}")
        l1, l2 = sk.len[f"upper_arm_{s}"], sk.len[f"forearm_{s}"]
        pole = -U * 0.75 + sk.out[s] * 0.55 - F * 0.35
        fore = (tgt - shoulder).normalized()
        for _ in range(3):
            up_d, fore, end = _ik2(shoulder, tgt - fore * GRIP, l1, l2, pole)
        if errors is not None and w > 0.96:
            errors.append((frame, s, (end + fore * GRIP - tgt).length))
        d[f"upper_arm_{s}"] = _mix((1.0 - w, d[f"upper_arm_{s}"]), (w, up_d))
        d[f"forearm_{s}"] = _mix((1.0 - w, d[f"forearm_{s}"]), (w, fore))

    yaw, pitch = 0.05 * math.sin(t * 0.7), 0.02 + 0.015 * math.sin(t * 1.1)
    if look is not None:
        p = _val(look, frame)
        if p is not None:
            v = Vector(p) - (sk.head_pos("head") + U * 0.12)
            yaw = max(-1.0, min(1.0, math.atan2(v.dot(lat), v.dot(F))))
            pitch = max(-0.42, min(0.55, math.atan2(-v.z, math.hypot(v.x, v.y))))
    for n in nods:
        if 0 <= frame - n < 14:
            pitch += 0.30 * math.sin(math.pi * (frame - n) / 14.0)
    for a, b in shakes:
        if a <= frame <= b:
            env = _smooth((frame - a) / 8.0) * _smooth((b - frame) / 8.0)
            yaw += 0.42 * math.sin((frame - a) * 0.42) * env
    d.update(_head_dirs(sk, math.tan(pitch) * 0.85, 0.0))
    sk.head_yaw = yaw
    return d, delta


PRESETS = {"work": pose_work, "idle": pose_idle, "talk": pose_talk, "walk": pose_walk, "sit": pose_sit, "sit_talk": pose_sit_talk,
           "point": pose_point, "hold_up": pose_hold_up, "panic": pose_panic, "cheer": pose_cheer,
           "sprint": pose_sprint, "drive": pose_drive, "brush": pose_brush,
           "surprise": pose_surprise, "shrug": pose_shrug, "wave": pose_wave,
           "pull": pose_pull, "push": pose_push, "present": pose_present, "hit": pose_hit,
           "smash": pose_smash, "strain": pose_strain, "pour": pose_pour,
           "haul": pose_haul, "tug": pose_tug, "shove": pose_shove, "brace": pose_brace}
MOVING = ("walk", "pull", "push", "haul", "shove")  # preset yang bergerak dari start_xy ke end_xy dan mengikuti jarak tempuh (fase langkah)


# ============================================================================ animasi
def _yaw_to_face(sk: Skeleton, target_dir) -> float:
    """Putaran Z (rad) yang perlu DITAMBAHKAN pada armature agar sk.fwd menghadap target_dir."""
    a0 = math.atan2(sk.fwd.y, sk.fwd.x)
    t = Vector(target_dir)
    a1 = math.atan2(t.y, t.x)
    d = a1 - a0
    return (d + math.pi) % (2 * math.pi) - math.pi


def _ease_profile(u: float, a_in: float = 0.15, a_out: float = 0.15) -> float:
    """Posisi 0..1 untuk kecepatan trapesium: percepatan konstan di a_in awal, kecepatan tetap, perlambatan di a_out akhir.
    (a_in = a_out = 0 -> linear.) Phase langkah mengikuti jarak tempuh, jadi tidak ada kaki meluncur."""
    u = max(0.0, min(1.0, u))
    a_in, a_out = max(0.0, min(0.45, a_in)), max(0.0, min(0.45, a_out))
    v = 1.0 / (1.0 - 0.5 * (a_in + a_out))
    if a_in > 0 and u < a_in:
        return v * u * u / (2.0 * a_in)
    if a_out > 0 and u > 1.0 - a_out:
        return 1.0 - v * (1.0 - u) ** 2 / (2.0 * a_out)
    return v * (u - 0.5 * a_in)


def _blend(a: Tuple[Dict[str, Vector], Vector], b: Tuple[Dict[str, Vector], Vector], w: float):
    da, pa = a
    db, pb_ = b
    out = {}
    for k in set(da) | set(db):
        if k in da and k in db:
            out[k] = _mix((1.0 - w, da[k]), (w, db[k]))
        else:
            out[k] = da.get(k, db.get(k))
    return out, pa * (1.0 - w) + pb_ * w


def animate_sequence(rig: dict, segments: Sequence[dict], fps: int = 30, step: int = 2, blend: int = 10,
                     stride_m: float = 0.74) -> None:
    """segments: dict(kind, f0, f1, **param). walk: start_xy,end_xy,z_floor | sit: seat_z, at_xy, face_xy |
    talk/point/sit_talk: hand | semua: face_xy (menghadap titik), at_xy (posisi diam)."""
    if bpy is None or not segments:
        return
    arm = rig["armature"]
    if arm.animation_data is not None:  # buang action bawaan (mis. T-pose/idle impor) supaya tidak menimpa keyframe pose
        arm.animation_data_clear()
    if arm.rotation_mode != "XYZ":  # yaw lewat rotation_euler: abaikan bila mode quaternion/axis-angle (impor GLB/FBX)
        arm.rotation_euler = arm.matrix_basis.to_euler("XYZ")
        arm.rotation_mode = "XYZ"
    print(f"[POSE] {arm.name}: rotation_mode={arm.rotation_mode} parent={arm.parent.name if arm.parent else None} "
          f"delta_rot={tuple(round(v, 3) for v in arm.delta_rotation_euler)}")
    sk = Skeleton(arm)
    segs = sorted(segments, key=lambda s: s["f0"])
    f_start, f_end = segs[0]["f0"], max(s["f1"] for s in segs)
    walked = 0.0

    def seg_at(f):
        cur = None
        for i, s in enumerate(segs):
            if s["f0"] <= f <= s["f1"]:
                cur = i
        return cur if cur is not None else (0 if f < segs[0]["f0"] else len(segs) - 1)

    # tinggi armature: `home_z` = saat dibangun; `feet` = jarak origin armature ke telapak (Rocketbox != 0)
    if arm.get("psx_home_z") is None:
        arm["psx_home_z"] = float(arm.location.z)
    home_z = float(arm["psx_home_z"])
    feet = float(arm.get("psx_feet_offset", home_z))

    def place(s, f):
        """posisi/yaw armature untuk segmen s pada frame f; mengembalikan (phase, travelled)."""
        z = feet + s["z_floor"] if "z_floor" in s else home_z
        zfn = s.get("z_of_xy")  # callable (x, y) -> tinggi LANTAI untuk tanjakan/tangga
        if s["kind"] in MOVING:
            (x0, y0), (x1, y1) = s["start_xy"], s["end_xy"]
            u = _ease_profile((f - s["f0"]) / float(max(1, s["f1"] - s["f0"])), *s.get("ease", (0.15, 0.15)))
            px, py = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            arm.location = (px, py, feet + zfn(px, py) if zfn else z)
            return math.hypot(x1 - x0, y1 - y0) * u
        if "at_xy" in s:
            ax, ay = _val(s["at_xy"], f)
            arm.location = (ax, ay, feet + zfn(ax, ay) if zfn else z)
        return 0.0

    max_turn = 0.30 * max(1, step) / 2.0  # rad per key (~17 derajat per 2 frame = 260 derajat/detik)

    def face(s, f, jumped=False):
        if s["kind"] in MOVING:
            dx, dy = s["end_xy"][0] - s["start_xy"][0], s["end_xy"][1] - s["start_xy"][1]
            if math.hypot(dx, dy) > 1e-4:
                tgt = Vector((dx, dy, 0))
            else:
                return
        elif "face_xy" in s:
            fx_, fy_ = _val(s["face_xy"], f)
            tgt = Vector((fx_ - arm.location.x, fy_ - arm.location.y, 0))
        else:
            return
        sk.refresh()
        dz = _yaw_to_face(sk, tgt)
        if f != f_start and not jumped:  # belok halus, bukan patah; frame pertama boleh langsung menghadap
            dz = max(-max_turn, min(max_turn, dz))
        arm.rotation_euler.z += dz

    frames = list(range(f_start, f_end + 1, max(1, step)))
    if frames[-1] != f_end:
        frames.append(f_end)
    prev_pose_fn = None
    for f in frames:
        i = seg_at(f)
        s = segs[i]
        before = arm.location.copy()
        trav = place(s, f)
        face(s, f, (arm.location - before).length > 0.45)
        sk.head_yaw = 0.0
        sk.refresh()
        t = (f - f_start) / float(fps)
        kw = {k: v for k, v in s.items() if k not in ("kind", "f0", "f1", "ease")}
        phase = (trav / stride_m) * math.pi * 2.0 / 2.0 if s["kind"] in MOVING else 0.0
        cur = PRESETS[s["kind"]](sk, t, phase=phase, lt=(f - s["f0"]) / float(fps), frame=f, **kw)
        yaw_cur = sk.head_yaw
        if i > 0 and f - s["f0"] < blend:
            ps = segs[i - 1]
            pk = {k: v for k, v in ps.items() if k not in ("kind", "f0", "f1", "ease")}
            pphase = 0.0
            if ps["kind"] in MOVING:
                (x0, y0), (x1, y1) = ps["start_xy"], ps["end_xy"]
                pphase = (math.hypot(x1 - x0, y1 - y0) / stride_m) * math.pi
            sk.head_yaw = 0.0
            prev = PRESETS[ps["kind"]](sk, t, phase=pphase, lt=(ps["f1"] - ps["f0"]) / float(fps), frame=ps["f1"], **pk)
            w = _smooth((f - s["f0"]) / float(blend))
            yaw_cur = sk.head_yaw * (1.0 - w) + yaw_cur * w
            cur = _blend(prev, cur, w)
        sk.head_yaw = yaw_cur
        dirs, delta = cur
        sk.apply(dirs, delta)
        arm.keyframe_insert(data_path="location", frame=f)
        arm.keyframe_insert(data_path="rotation_euler", frame=f)
        sk.key(f)


# ============================================================================ interaksi dengan prop
def prop_bounds(root):
    """(min, max) dunia dari semua mesh di bawah `root` (hasil hybridize_hf_prop / load_prop_skill)."""
    pts = []
    for o in [root, *root.children_recursive]:
        if o.type == "MESH":
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts:
        c = root.matrix_world.translation
        return c.copy(), c.copy()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def chair_seat_z(chair_root, seat_ratio: float = 0.43) -> float:
    """Perkiraan tinggi dudukan = 43 % tinggi kursi (kursi kantor 1,06 m -> 0,46 m); override dengan seat_z= bila tahu."""
    lo, hi = prop_bounds(chair_root)
    return max(0.35, min(0.55, (hi.z - lo.z) * seat_ratio))


def plan_sit_on_chair(chair_root, start_xy, face_xy, f_walk0: int, f_walk1: int, f_sit1: int, f_end: int,
                      then: str = "talk", hand: str = "R", seat_z: Optional[float] = None, f_idle0: int = 0) -> List[dict]:
    """Rangkaian segmen: diam -> jalan ke kursi -> duduk (menghadap face_xy) -> `then` (talk/idle) sampai f_end.
    Pakai: animate_sequence(rig, plan_sit_on_chair(chair, (x, y), (cx, cy), 6, 24, 38, 119))"""
    lo, hi = prop_bounds(chair_root)
    c = (lo + hi) * 0.5
    d = Vector((face_xy[0] - c.x, face_xy[1] - c.y, 0.0))
    d = d.normalized() if d.length > 1e-6 else Vector((0.0, -1.0, 0.0))
    seat_xy = (c.x - d.x * 0.06, c.y - d.y * 0.06)
    sz = seat_z if seat_z is not None else chair_seat_z(chair_root)
    segs = []
    if f_walk0 > f_idle0:
        segs.append(dict(kind="idle", f0=f_idle0, f1=f_walk0 - 1, at_xy=tuple(start_xy), face_xy=seat_xy))
    segs.append(dict(kind="walk", f0=f_walk0, f1=f_walk1, start_xy=tuple(start_xy), end_xy=seat_xy))
    segs.append(dict(kind="sit", f0=f_walk1 + 1, f1=f_sit1, at_xy=seat_xy, face_xy=tuple(face_xy), seat_z=sz))
    if f_end > f_sit1:
        kind = {"talk": "sit_talk", "idle": "sit"}.get(then, then if then in PRESETS else "sit_talk")
        segs.append(dict(kind=kind, f0=f_sit1 + 1, f1=f_end, at_xy=seat_xy, face_xy=tuple(face_xy), hand=hand,
                         seat_z=sz))
    return segs
