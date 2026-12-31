"""toon_char.py — karakter kartun prosedural (proporsi dewasa ±1:7,5, kulit mulus tanpa sambungan, pakaian sesuai latar).

Rig memakai nama tulang yang dikenali pose_kit (pelvis, spine, upper_arm_L, ... hand_R, toe_R), jadi semua preset
gerak berlaku. Karakter dibangun di origin menghadap -Y dengan telapak di z=0.

    rig = build_toon_character("w1", outfit="worker", skin="#c98a5e", accent="#2f7fd1", head="cap")
    set_face(rig, [(0, "smile"), (420, "effort")])     # hanya berpengaruh bila face="expressive"

Wajah bawaan "plain" (polos: hidung dan telinga saja) seperti contoh gaya pengguna.
"""
import math

try:
    import bpy
    import bmesh
    from mathutils import Vector
    from mathutils.kdtree import KDTree
except ImportError:  # hanya di dalam Blender
    bpy = None

from .toon_kit import toon_material, noline

HEIGHT = 1.77
HEAD_C = (0.0, 0.0, 1.645)
HEAD_R = (0.097, 0.108, 0.124)

_BONES = [  # nama, kepala, ekor, induk
    ("pelvis", (0, 0, 0.95), (0, 0, 1.05), None),
    ("spine", (0, 0, 1.05), (0, 0, 1.46), "pelvis"),
    ("neck", (0, 0, 1.46), (0, 0, 1.53), "spine"),
    ("head", (0, 0, 1.53), (0, 0, 1.74), "neck"),
    ("head_top", (0, 0, 1.77), (0, 0, 1.82), "head"),
]
for _s, _k in (("L", 1.0), ("R", -1.0)):
    _BONES += [
        (f"upper_arm_{_s}", (0.175 * _k, 0, 1.40), (0.237 * _k, 0, 1.14), "spine"),
        (f"forearm_{_s}", (0.237 * _k, 0, 1.14), (0.270 * _k, -0.01, 0.89), f"upper_arm_{_s}"),
        (f"hand_{_s}", (0.270 * _k, -0.01, 0.89), (0.278 * _k, -0.015, 0.795), f"forearm_{_s}"),
        (f"fingers_{_s}", (0.278 * _k, -0.015, 0.795), (0.276 * _k, -0.012, 0.73), f"hand_{_s}"),
        (f"thigh_{_s}", (0.087 * _k, 0, 0.93), (0.090 * _k, -0.006, 0.50), "pelvis"),
        (f"shin_{_s}", (0.090 * _k, -0.006, 0.50), (0.090 * _k, 0.01, 0.085), f"thigh_{_s}"),
        (f"foot_{_s}", (0.090 * _k, 0.01, 0.085), (0.090 * _k, -0.11, 0.025), f"shin_{_s}"),
        (f"toe_{_s}", (0.090 * _k, -0.11, 0.025), (0.090 * _k, -0.17, 0.02), f"foot_{_s}"),
    ]


class _Mesh:
    """Kumpulan vertex/face + bobot tulang + material per face."""

    def __init__(self):
        self.v, self.f, self.fm, self.w, self.mats = [], [], [], [], []

    def mat(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def vert(self, p, w):
        self.v.append(tuple(p))
        self.w.append(w(Vector(p)) if callable(w) else dict(w))
        return len(self.v) - 1

    def face(self, idx, m):
        self.f.append(tuple(idx))
        self.fm.append(self.mat(m))

    def loft(self, rings, mat, seg=16, caps=(True, True), mats=None):
        """rings: [(pusat, r1, r2, bobot)]. mats: material per ruas (opsional)."""
        if mats is None and not any(callable(r[3]) for r in rings):
            rings = _dense(rings)
        cs = [Vector(r[0]) for r in rings]
        ids = []
        for i, (c, r1, r2, w) in enumerate(rings):
            t = (cs[min(i + 1, len(cs) - 1)] - cs[max(i - 1, 0)]).normalized()
            ref = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 0, 1))
            u = (ref - t * ref.dot(t)).normalized()
            vv = t.cross(u).normalized()
            ids.append([self.vert(Vector(c) + u * math.cos(2 * math.pi * k / seg) * r1
                                  + vv * math.sin(2 * math.pi * k / seg) * r2, w) for k in range(seg)])
        for i in range(len(rings) - 1):
            m = mats[i] if mats else mat
            for k in range(seg):
                self.face((ids[i][k], ids[i][(k + 1) % seg], ids[i + 1][(k + 1) % seg], ids[i + 1][k]), m)
        if caps[0]:
            self.face(list(reversed(ids[0])), mats[0] if mats else mat)
        if caps[1]:
            self.face(ids[-1], mats[-1] if mats else mat)

    def ellipsoid(self, c, r, mat, w, seg=20, rows=14, keep=None, shape=None):
        """keep(rel) menyaring face (untuk rambut/kain kepala); shape(rel) mengubah bentuk."""
        rel = []
        for j in range(rows + 1):
            th = math.pi * j / rows
            for k in range(seg):
                ph = 2 * math.pi * k / seg
                p = Vector((r[0] * math.sin(th) * math.cos(ph), r[1] * math.sin(th) * math.sin(ph),
                            -r[2] * math.cos(th)))
                rel.append(shape(p) if shape else p)
        used = {}

        def vid(i):
            if i not in used:
                used[i] = self.vert(Vector(c) + rel[i], w)
            return used[i]

        for j in range(rows):
            for k in range(seg):
                q = [j * seg + k, j * seg + (k + 1) % seg, (j + 1) * seg + (k + 1) % seg, (j + 1) * seg + k]
                mid = sum((rel[i] for i in q), Vector()) / 4.0
                if keep and not keep(mid):
                    continue
                pts = []
                for i in q:                                # buang titik kembar di kutub
                    if not pts or (rel[i] - rel[pts[-1]]).length > 1e-5:
                        pts.append(i)
                if len(pts) > 2 and (rel[pts[0]] - rel[pts[-1]]).length < 1e-5:
                    pts.pop()
                if len(pts) > 2:
                    self.face([vid(i) for i in pts], mat(mid) if callable(mat) else mat)

    def build(self, name, arm, smooth=True, voxel=0.0, ratio=0.3):
        """voxel > 0: lebur semua bagian menjadi satu kulit mulus (voxel remesh), bobot dipindah dari titik asal."""
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        for poly, mi in zip(me.polygons, self.fm):
            poly.material_index = mi
            poly.use_smooth = smooth
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        weights = self.w
        if voxel > 0.0:
            weights = _remesh(ob, self.v, self.w, voxel, ratio, smooth)
        groups = {}
        for i, w in enumerate(weights):
            for bone, val in w.items():
                if val <= 0.001:
                    continue
                if bone not in groups:
                    groups[bone] = ob.vertex_groups.new(name=bone)
                groups[bone].add([i], val, "REPLACE")
        ob.parent = arm
        mod = ob.modifiers.new("rig", "ARMATURE")
        mod.object = arm
        return ob


def _dense(rings, step=0.018):
    out = [rings[0]]
    for (c0, a0, b0, w0), (c1, a1, b1, w1) in zip(rings[:-1], rings[1:]):
        n = max(1, int((Vector(c1) - Vector(c0)).length / step))
        for i in range(1, n + 1):
            u = i / n
            w = {k: w0.get(k, 0.0) * (1 - u) + w1.get(k, 0.0) * u for k in set(w0) | set(w1)}
            out.append((Vector(c0).lerp(Vector(c1), u), a0 + (a1 - a0) * u, b0 + (b1 - b0) * u, w))
    return out


def _remesh(ob, src_v, src_w, voxel, ratio, smooth):
    mats = list(ob.data.materials)
    mod = ob.modifiers.new("remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = voxel
    sm = ob.modifiers.new("smooth", "SMOOTH")
    sm.factor, sm.iterations = 0.6, 6
    dec = ob.modifiers.new("decimate", "DECIMATE")
    dec.ratio = ratio
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    me.materials.clear()
    me.materials.append(mats[0])
    for poly in me.polygons:
        poly.material_index = 0
        poly.use_smooth = smooth
    tree = KDTree(len(src_v))
    for i, co in enumerate(src_v):
        tree.insert(co, i)
    tree.balance()
    out = []
    for v in me.vertices:
        acc, total = {}, 0.0
        for _, i, d in tree.find_n(v.co, 6):
            k = 1.0 / (d * d + 1e-5)
            total += k
            for bone, val in src_w[i].items():
                acc[bone] = acc.get(bone, 0.0) + val * k
        out.append({b: x / total for b, x in acc.items()})
    return out


def _armature(name):
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bname, h, t, parent in _BONES:
        b = data.edit_bones.new(bname)
        b.head, b.tail = h, t
        if parent:
            b.parent = data.edit_bones[parent]
            b.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.select_set(False)
    return arm


def _w(*pairs):
    return {pairs[i]: pairs[i + 1] for i in range(0, len(pairs), 2)}


# ------------------------------------------------------------------ badan
def _torso(skin):
    mesh = _Mesh()
    mesh.loft([((0, 0, 0.90), 0.118, 0.086, _w("pelvis", 1)), ((0, 0, 0.97), 0.126, 0.090, _w("pelvis", 1)),
               ((0, 0, 1.06), 0.108, 0.076, _w("pelvis", .5, "spine", .5)), ((0, 0, 1.18), 0.122, 0.084, _w("spine", 1)),
               ((0, 0, 1.30), 0.154, 0.100, _w("spine", 1)), ((0, 0, 1.385), 0.166, 0.090, _w("spine", 1)),
               ((0, 0, 1.435), 0.140, 0.074, _w("spine", 1)), ((0, 0.002, 1.475), 0.062, 0.052, _w("spine", .6, "neck", .4))],
              skin, seg=24)
    mesh.loft([((0, 0.006, 1.45), 0.050, 0.048, _w("spine", .5, "neck", .5)), ((0, 0.006, 1.505), 0.042, 0.043, _w("neck", 1)),
               ((0, 0.004, 1.575), 0.042, 0.043, _w("head", 1))], skin, seg=18)
    return mesh


def _arm_skin(skin, s, k):
    ua, fa, ha, fi = f"upper_arm_{s}", f"forearm_{s}", f"hand_{s}", f"fingers_{s}"
    mesh = _Mesh()
    mesh.ellipsoid((0.163 * k, 0, 1.388), (0.049, 0.049, 0.051), skin, _w("spine", .4, ua, .6), seg=18, rows=14)
    mesh.loft([((0.170 * k, 0, 1.395), 0.045, 0.045, _w(ua, 1)), ((0.195 * k, 0, 1.335), 0.045, 0.045, _w(ua, 1)),
               ((0.213 * k, 0, 1.27), 0.040, 0.040, _w(ua, 1)), ((0.232 * k, 0, 1.165), 0.033, 0.033, _w(ua, .85, fa, .15)),
               ((0.237 * k, 0, 1.14), 0.032, 0.032, _w(ua, .5, fa, .5)), ((0.242 * k, 0, 1.11), 0.034, 0.034, _w(fa, .85, ua, .15)),
               ((0.252 * k, -0.003, 1.035), 0.033, 0.033, _w(fa, 1)), ((0.270 * k, -0.01, 0.89), 0.022, 0.022, _w(fa, .6, ha, .4)),
               ((0.273 * k, -0.012, 0.86), 0.020, 0.028, _w(ha, 1)), ((0.276 * k, -0.014, 0.825), 0.018, 0.036, _w(ha, 1)),
               ((0.278 * k, -0.015, 0.785), 0.014, 0.034, _w(ha, .4, fi, .6)), ((0.278 * k, -0.014, 0.748), 0.010, 0.027, _w(fi, 1)),
               ((0.276 * k, -0.012, 0.726), 0.007, 0.014, _w(fi, 1))], skin, seg=16)
    mesh.loft([((0.270 * k, -0.026, 0.862), 0.016, 0.018, _w(ha, 1)), ((0.265 * k, -0.052, 0.828), 0.012, 0.012, _w(ha, 1)),
               ((0.264 * k, -0.060, 0.795), 0.009, 0.009, _w(ha, 1))], skin, seg=12)
    return mesh


def _leg_skin(skin, s, k):
    th, sh, ft, toe = f"thigh_{s}", f"shin_{s}", f"foot_{s}", f"toe_{s}"
    x = 0.090 * k
    mesh = _Mesh()
    mesh.loft([((0.074 * k, 0, 0.955), 0.060, 0.060, _w("pelvis", .7, th, .3)),
               ((0.086 * k, 0, 0.87), 0.066, 0.066, _w(th, .85, "pelvis", .15)), ((x, -0.003, 0.70), 0.056, 0.056, _w(th, 1)),
               ((x, -0.005, 0.535), 0.043, 0.043, _w(th, .85, sh, .15)), ((x, -0.006, 0.50), 0.042, 0.043, _w(th, .5, sh, .5)),
               ((x, -0.004, 0.46), 0.043, 0.043, _w(sh, .85, th, .15)), ((x, 0.006, 0.36), 0.047, 0.048, _w(sh, 1)),
               ((x, 0.01, 0.13), 0.028, 0.029, _w(sh, 1)), ((x, 0.01, 0.07), 0.031, 0.032, _w(sh, .4, ft, .6))], skin, seg=16)
    mesh.loft([((x, 0.045, 0.050), 0.033, 0.032, _w(ft, 1)), ((x, 0.005, 0.054), 0.040, 0.038, _w(ft, 1)),
               ((x, -0.070, 0.042), 0.042, 0.026, _w(ft, 1)), ((x, -0.125, 0.034), 0.041, 0.019, _w(toe, .7, ft, .3)),
               ((x, -0.166, 0.029), 0.027, 0.012, _w(toe, 1))], skin, seg=16)
    return mesh


def _sandals(mesh, sole, strap):
    for s, k in (("L", 1.0), ("R", -1.0)):
        ft, toe = f"foot_{s}", f"toe_{s}"
        x = 0.090 * k
        mesh.loft([((x, 0.058, 0.012), 0.042, 0.012, _w(ft, 1)), ((x, -0.050, 0.012), 0.052, 0.012, _w(ft, 1)),
                   ((x, -0.125, 0.012), 0.050, 0.012, _w(toe, .7, ft, .3)), ((x, -0.180, 0.012), 0.032, 0.012, _w(toe, 1))],
                  sole, seg=14)
        mesh.loft([((x, -0.052, 0.046), 0.047, 0.033, _w(ft, 1)), ((x, -0.072, 0.043), 0.048, 0.031, _w(ft, 1))],
                  strap, seg=14, caps=(False, False))
        mesh.loft([((x, 0.01, 0.090), 0.034, 0.035, _w(ft, .6, f"shin_{s}", .4)),
                   ((x, 0.01, 0.112), 0.032, 0.033, _w(f"shin_{s}", 1))], strap, seg=14, caps=(False, False))


def _skirt_weights(rx, top=0.95):
    def fn(p):
        t = max(0.0, min(1.0, (top - p.z) / 0.26))
        side = max(-1.0, min(1.0, p.x / max(rx, 1e-3) * 2.4))
        l = t * (0.08 + 0.90 * max(0.0, side))
        r = t * (0.08 + 0.90 * max(0.0, -side))
        return {"thigh_L": l, "thigh_R": r, "pelvis": max(0.0, 1.0 - l - r)}
    return fn


def _skirt(mesh, cloth, hem=0.60, flare=1.0):
    n = 6
    rings = []
    for i in range(n + 1):
        u = i / n
        z = 1.02 + (hem - 1.02) * u
        rx = 0.146 + (0.052 * min(1.0, u * 1.4)) * flare
        ry = 0.104 + (0.036 * min(1.0, u * 1.4)) * flare
        rings.append(((0, 0, z), rx, ry, _skirt_weights(rx)))
    mesh.loft(rings, cloth, seg=28, caps=(False, False))


def _pleats(mesh, mat, hem, top=0.975, flare=1.0, xs=(-0.125, -0.092, 0.092, 0.125)):
    """Garis lipit linen di bagian depan kain."""
    for x0 in xs:
        ids = []
        for i in range(7):
            u0 = i / 6.0
            z = top + (hem + 0.012 - top) * u0
            u = max(0.0, min(1.0, (1.02 - z) / (1.02 - hem)))
            rx = 0.146 + 0.052 * min(1.0, u * 1.4) * flare
            ry = 0.104 + 0.036 * min(1.0, u * 1.4) * flare
            x = x0 * rx / 0.160
            y = -ry * math.sqrt(max(0.05, 1.0 - (x / rx) ** 2)) - 0.003
            ids.append([mesh.vert((x + dx, y, z), _skirt_weights(rx)) for dx in (-0.0022 - 0.002 * u, 0.0022 + 0.002 * u)])
        for i in range(6):
            mesh.face((ids[i][0], ids[i][1], ids[i + 1][1], ids[i + 1][0]), mat)


def _kilt(mesh, linen, fold, belt, hem=0.62):
    _skirt(mesh, linen, hem=hem)
    mesh.loft([((0, 0, 1.045), 0.130, 0.097, _w("pelvis", .6, "spine", .4)), ((0, 0, 0.985), 0.143, 0.108, _w("pelvis", 1))],
              belt, seg=28, caps=(False, False))
    ids = []                                               # lipatan depan
    for i in range(6):
        u = i / 5.0
        z = 0.99 + (hem + 0.03 - 0.99) * u
        hw = 0.030 + 0.045 * u
        y = -(0.108 + 0.040 * min(1.0, u * 1.4))
        ids.append([mesh.vert((x, y, z), _skirt_weights(0.30)) for x in (-hw, hw)])
    for i in range(5):
        mesh.face((ids[i][0], ids[i][1], ids[i + 1][1], ids[i + 1][0]), fold)


def _tunic(mesh, cloth, sash, trim):
    mesh.loft([((0, 0, 0.99), 0.142, 0.107, _w("pelvis", 1)), ((0, 0, 1.06), 0.122, 0.090, _w("pelvis", .5, "spine", .5)),
               ((0, 0, 1.18), 0.137, 0.099, _w("spine", 1)), ((0, 0, 1.30), 0.170, 0.114, _w("spine", 1)),
               ((0, 0, 1.39), 0.182, 0.105, _w("spine", 1)), ((0, 0, 1.45), 0.156, 0.087, _w("spine", 1)),
               ((0, 0, 1.478), 0.070, 0.060, _w("spine", .5, "neck", .5))], cloth, seg=28, caps=(False, False))
    _skirt(mesh, cloth, hem=0.50, flare=1.05)
    for s, k in (("L", 1.0), ("R", -1.0)):
        ua = f"upper_arm_{s}"
        mesh.ellipsoid((0.158 * k, 0, 1.388), (0.062, 0.064, 0.064), cloth, _w("spine", .55, ua, .45), seg=16, rows=12)
        mesh.loft([((0.172 * k, 0, 1.405), 0.058, 0.058, _w(ua, 1)),
                   ((0.200 * k, 0, 1.340), 0.059, 0.059, _w(ua, 1)), ((0.218 * k, 0, 1.25), 0.055, 0.055, _w(ua, 1))],
                  cloth, seg=14, caps=(True, False))
        mesh.loft([((0.217 * k, 0, 1.258), 0.058, 0.058, _w(ua, 1)), ((0.219 * k, 0, 1.232), 0.058, 0.058, _w(ua, 1))],
                  trim, seg=14, caps=(False, False))
    mesh.loft([((0, 0, 1.075), 0.130, 0.098, _w("pelvis", .4, "spine", .6)), ((0, 0, 1.005), 0.148, 0.113, _w("pelvis", 1))],
              sash, seg=28, caps=(False, False))
    for i, (z0, z1) in enumerate(((1.01, 0.72),)):         # ujung selendang menjuntai
        ids = [[mesh.vert((x, -0.150 if j else -0.118, z), _skirt_weights(0.30)) for x in (-0.02, 0.055)]
               for j, z in enumerate((z0, z1))]
        mesh.face((ids[0][0], ids[0][1], ids[1][1], ids[1][0]), sash)


def _collar(mesh, gold, blue):
    rings = [((0, 0.002, 1.492), 0.052, 0.052, _w("neck", .5, "spine", .5)), ((0, 0, 1.475), 0.092, 0.078, _w("spine", 1)),
             ((0, -0.002, 1.450), 0.163, 0.098, _w("spine", 1)), ((0, -0.004, 1.405), 0.183, 0.114, _w("spine", 1))]
    mesh.loft(rings, gold, seg=28, caps=(False, False), mats=[gold, blue, gold])


# ------------------------------------------------------------------ pakaian masa kini (outfit="casual")
def _shirt(mesh, cloth, trim):
    mesh.loft([((0, 0, 1.00), 0.139, 0.104, _w("pelvis", 1)), ((0, 0, 1.06), 0.126, 0.094, _w("pelvis", .5, "spine", .5)),
               ((0, 0, 1.18), 0.139, 0.101, _w("spine", 1)), ((0, 0, 1.30), 0.171, 0.116, _w("spine", 1)),
               ((0, 0, 1.39), 0.183, 0.107, _w("spine", 1)), ((0, 0, 1.45), 0.157, 0.089, _w("spine", 1)),
               ((0, 0, 1.480), 0.072, 0.062, _w("spine", .5, "neck", .5))], cloth, seg=28, caps=(False, False))
    mesh.loft([((0, 0.004, 1.478), 0.073, 0.063, _w("spine", .5, "neck", .5)),
               ((0, 0.004, 1.497), 0.056, 0.053, _w("neck", .6, "spine", .4))], trim, seg=24, caps=(False, False))
    for s, k in (("L", 1.0), ("R", -1.0)):
        ua = f"upper_arm_{s}"
        mesh.ellipsoid((0.158 * k, 0, 1.388), (0.062, 0.064, 0.064), cloth, _w("spine", .55, ua, .45), seg=16, rows=12)
        mesh.loft([((0.172 * k, 0, 1.405), 0.058, 0.058, _w(ua, 1)), ((0.200 * k, 0, 1.340), 0.058, 0.058, _w(ua, 1)),
                   ((0.218 * k, 0, 1.25), 0.052, 0.052, _w(ua, 1))], cloth, seg=14, caps=(True, False))
        mesh.loft([((0.217 * k, 0, 1.258), 0.055, 0.055, _w(ua, 1)), ((0.220 * k, 0, 1.232), 0.055, 0.055, _w(ua, 1))],
                  trim, seg=14, caps=(False, False))


def _pants(mesh, cloth, belt):
    mesh.loft([((0, 0, 0.885), 0.120, 0.100, _w("pelvis", 1)), ((0, 0, 0.95), 0.142, 0.108, _w("pelvis", 1)),
               ((0, 0, 1.01), 0.141, 0.106, _w("pelvis", 1))], cloth, seg=28, caps=(True, False))
    mesh.loft([((0, 0, 1.000), 0.146, 0.111, _w("pelvis", 1)), ((0, 0, 1.042), 0.140, 0.105, _w("pelvis", .7, "spine", .3))],
              belt, seg=28, caps=(False, False))
    for s, k in (("L", 1.0), ("R", -1.0)):
        th, sh = f"thigh_{s}", f"shin_{s}"
        x = 0.090 * k
        mesh.loft([((0.076 * k, 0, 0.975), 0.074, 0.084, _w("pelvis", .7, th, .3)),
                   ((0.087 * k, 0, 0.87), 0.083, 0.083, _w(th, .85, "pelvis", .15)), ((x, -0.003, 0.70), 0.072, 0.072, _w(th, 1)),
                   ((x, -0.005, 0.535), 0.060, 0.060, _w(th, .85, sh, .15)), ((x, -0.006, 0.50), 0.059, 0.061, _w(th, .5, sh, .5)),
                   ((x, -0.004, 0.46), 0.059, 0.060, _w(sh, .85, th, .15)), ((x, 0.006, 0.36), 0.061, 0.062, _w(sh, 1)),
                   ((x, 0.01, 0.105), 0.050, 0.052, _w(sh, 1))], cloth, seg=18, caps=(False, False))


def _shoes(mesh, upper, sole):
    for s, k in (("L", 1.0), ("R", -1.0)):
        ft, toe = f"foot_{s}", f"toe_{s}"
        x = 0.090 * k
        mesh.loft([((x, 0.060, 0.058), 0.044, 0.044, _w(ft, 1)), ((x, 0.010, 0.066), 0.052, 0.054, _w(ft, 1)),
                   ((x, -0.070, 0.050), 0.055, 0.038, _w(ft, 1)), ((x, -0.135, 0.040), 0.052, 0.030, _w(toe, .7, ft, .3)),
                   ((x, -0.188, 0.032), 0.030, 0.018, _w(toe, 1))], upper, seg=16)
        mesh.loft([((x, 0.064, 0.012), 0.048, 0.014, _w(ft, 1)), ((x, -0.050, 0.012), 0.060, 0.014, _w(ft, 1)),
                   ((x, -0.135, 0.012), 0.056, 0.014, _w(toe, .7, ft, .3)), ((x, -0.196, 0.014), 0.028, 0.012, _w(toe, 1))],
                  sole, seg=14)
        mesh.loft([((x, 0.01, 0.075), 0.047, 0.049, _w(ft, .6, f"shin_{s}", .4)),
                   ((x, 0.01, 0.128), 0.052, 0.054, _w(f"shin_{s}", 1))], upper, seg=14, caps=(False, False))


def _apron(mesh, cloth, strap):
    """Celemek: bidang depan yang mengikuti lengkung badan, plus tali leher dan tali pinggang."""
    rows = [(1.37, 0.078, 0.176, 0.111), (1.30, 0.092, 0.172, 0.119), (1.18, 0.100, 0.141, 0.104),
            (1.07, 0.112, 0.130, 0.099), (0.98, 0.135, 0.150, 0.116), (0.86, 0.150, 0.180, 0.132),
            (0.74, 0.158, 0.185, 0.135), (0.64, 0.160, 0.188, 0.136)]
    cols = 9
    ids = []
    for z, hw, rx, ry in rows:
        row = []
        for i in range(cols):
            x = -hw + 2 * hw * i / (cols - 1)
            y = -ry * math.sqrt(max(0.15, 1.0 - (x / rx) ** 2)) - 0.014
            if z >= 1.18:
                wt = _w("spine", 1)
            elif z >= 1.02:
                wt = _w("pelvis", .5, "spine", .5)
            else:
                wt = _skirt_weights(rx, top=0.98)
            row.append(mesh.vert((x, y, z), wt))
        ids.append(row)
    for r in range(len(rows) - 1):
        for i in range(cols - 1):
            mesh.face((ids[r][i], ids[r][i + 1], ids[r + 1][i + 1], ids[r + 1][i]), cloth)
    for k in (1.0, -1.0):
        a = [mesh.vert((k * x, y, z), _w("spine", 1)) for x, y, z in ((0.078, -0.121, 1.37), (0.052, -0.118, 1.37),
                                                                       (0.030, -0.070, 1.475), (0.052, -0.070, 1.475))]
        mesh.face(a, strap)
    mesh.loft([((0, 0, 1.050), 0.146, 0.112, _w("pelvis", .6, "spine", .4)), ((0, 0, 1.080), 0.141, 0.108, _w("pelvis", .4, "spine", .6))],
              strap, seg=28, caps=(False, False))


def _ballcap(mesh, mat, trim):
    z = HEAD_C[2]
    mesh.ellipsoid((0, 0.006, z + 0.008), tuple(r * 1.15 for r in HEAD_R), mat, _w("head", 1), seg=36, rows=26,
                   keep=lambda p: p.z > (0.052 if p.y < -0.05 else 0.028 if p.y < 0.04 else 0.0))
    mesh.loft([((0, -0.098, z + 0.063), 0.080, 0.009, _w("head", 1)), ((0, -0.150, z + 0.056), 0.076, 0.008, _w("head", 1)),
               ((0, -0.192, z + 0.047), 0.046, 0.006, _w("head", 1))], trim, seg=18)
    mesh.ellipsoid((0, 0.006, z + 0.152), (0.014, 0.014, 0.008), trim, _w("head", 1), seg=10, rows=8)


def welding_mask(rig: dict, cid: str, f_on: int, f_off: int) -> None:
    """Topeng las di depan wajah; hanya tampak pada [f_on, f_off]."""
    arm = rig["armature"]
    shell = toon_material("TOON_mask", "#34383f")
    glass = toon_material("TOON_maskglass", "#1d7f8c", flat=True)
    mesh = _Mesh()
    mesh.ellipsoid((0, -0.004, HEAD_C[2] - 0.012), tuple(r * 1.36 for r in HEAD_R), shell, _w("head", 1), seg=36, rows=26,
                   keep=lambda p: p.y < -0.055 and -0.13 < p.z < 0.10)
    ob = mesh.build(f"MASK_{cid}", arm)
    win = _Mesh()
    ids = [win.vert((x, -0.156, HEAD_C[2] + dz), _w("head", 1)) for x, dz in ((-0.055, 0.022), (0.055, 0.022),
                                                                           (0.055, -0.022), (-0.055, -0.022))]
    win.face(ids, glass)
    ob2 = win.build(f"MASKWIN_{cid}", arm, smooth=False)
    for o in (ob, ob2):
        for f, hidden in ((0, True), (f_on, False), (f_off, True)):
            o.hide_render = o.hide_viewport = hidden
            o.keyframe_insert(data_path="hide_render", frame=f)
            o.keyframe_insert(data_path="hide_viewport", frame=f)
    rig["parts"] += [ob, ob2]


# ------------------------------------------------------------------ kepala
def _chin(p):
    if p.z < 0:
        t = -p.z / HEAD_R[2]
        p = Vector((p.x * (1.0 - 0.10 * t - 0.24 * t * t), p.y * (1.0 - 0.05 * t * t) if p.y > 0 else p.y * (1.0 - 0.02 * t),
                    p.z * (0.97 if t > 0.85 else 1.0)))
    return p


def _front_y(x, zr, off):
    """y permukaan depan kepala pada (x, zr) relatif pusat kepala."""
    rx, ry, rz = HEAD_R
    t = -zr / rz
    k = 1.0 - 0.10 * t - 0.24 * t * t if zr < 0 else 1.0
    q = 1.0 - (x / (rx * k)) ** 2 - (zr / rz) ** 2
    return -ry * math.sqrt(max(0.02, q)) - off


def _patch(mesh, pts, mat, off):
    """Poligon datar yang menempel di wajah; pts = [(x, zr)]."""
    ids = [mesh.vert((x, _front_y(x, zr, off), HEAD_C[2] + zr), _w("head", 1)) for x, zr in pts]
    mesh.face(ids, mat)


def _disc(mesh, cx, czr, rx, rz, mat, off, n=14):
    _patch(mesh, [(cx + rx * math.cos(2 * math.pi * i / n), czr + rz * math.sin(2 * math.pi * i / n)) for i in range(n)],
           mat, off)


def _stroke(mesh, pts, width, mat, off=0.004):
    for (ax, az), (bx, bz) in zip(pts[:-1], pts[1:]):
        d = Vector((bx - ax, bz - az))
        n = Vector((-d.y, d.x)).normalized() * width / 2.0
        _patch(mesh, [(ax + n.x, az + n.y), (bx + n.x, bz + n.y), (bx - n.x, bz - n.y), (ax - n.x, az - n.y)], mat, off)


def _face(arm, cid):
    ink = toon_material("TOON_ink", "#2a1a16", flat=True)
    white = toon_material("TOON_eyewhite", "#ffffff", flat=True)
    red = toon_material("TOON_mouth", "#7d2b27", flat=True)
    out = {}
    eyes = _Mesh()
    for k in (1.0, -1.0):
        _disc(eyes, 0.038 * k, 0.006, 0.020, 0.018, white, 0.004)
        _disc(eyes, 0.036 * k, 0.005, 0.0105, 0.0125, ink, 0.0065)
        _disc(eyes, 0.033 * k, 0.010, 0.0032, 0.0032, white, 0.0085, n=8)
    out["eyes"] = eyes.build(f"EYES_{cid}", arm, smooth=False)
    for name, pts in (("brow_normal", ((0.018, 0.036), (0.040, 0.043), (0.060, 0.038))),
                      ("brow_effort", ((0.016, 0.028), (0.040, 0.040), (0.060, 0.043))),
                      ("brow_up", ((0.018, 0.046), (0.040, 0.057), (0.060, 0.049)))):
        m = _Mesh()
        for k in (1.0, -1.0):
            _stroke(m, [(x * k, z) for x, z in pts], 0.009, ink, 0.006)
        out[name] = m.build(f"{name.upper()}_{cid}", arm, smooth=False)
    mouths = {}
    m = _Mesh()
    _stroke(m, [(-0.030, -0.052), (-0.016, -0.063), (0.0, -0.067), (0.016, -0.063), (0.030, -0.052)], 0.008, ink)
    mouths["mouth_smile"] = m
    m = _Mesh()
    pts = [(-0.033, -0.050), (0.033, -0.050), (0.026, -0.070), (0.012, -0.082), (-0.012, -0.082), (-0.026, -0.070)]
    _patch(m, pts, red, 0.004)
    _stroke(m, pts + pts[:1], 0.0055, ink, 0.0055)
    _patch(m, [(-0.027, -0.0525), (0.027, -0.0525), (0.023, -0.060), (-0.023, -0.060)], white, 0.0065)
    mouths["mouth_open"] = m
    m = _Mesh()
    pts = [(-0.028, -0.055), (0.028, -0.055), (0.024, -0.071), (-0.024, -0.071)]
    _patch(m, pts, white, 0.004)
    _stroke(m, pts + pts[:1], 0.0055, ink, 0.0055)
    _stroke(m, [(-0.026, -0.063), (0.026, -0.063)], 0.004, ink, 0.006)
    mouths["mouth_grit"] = m
    m = _Mesh()
    _stroke(m, [(-0.024, -0.070), (-0.010, -0.061), (0.010, -0.061), (0.024, -0.070)], 0.008, ink)
    mouths["mouth_sad"] = m
    for name, mm in mouths.items():
        out[name] = mm.build(f"{name.upper()}_{cid}", arm, smooth=False)
    for o in out.values():
        noline(o)
    return out


MOODS = {"smile": ("mouth_smile", "brow_normal"), "wow": ("mouth_open", "brow_up"), "happy": ("mouth_open", "brow_normal"),
         "effort": ("mouth_grit", "brow_effort"), "sad": ("mouth_sad", "brow_up")}


def set_face(rig: dict, keys) -> None:
    """keys: [(frame, mood)] berurutan. Mood: smile, happy, wow, effort, sad."""
    face = rig["face"]
    for frame, mood in keys:
        mouth, brow = MOODS[mood]
        for name, ob in face.items():
            if name == "eyes":
                continue
            ob.hide_render = name not in (mouth, brow)
            ob.hide_viewport = ob.hide_render
            ob.keyframe_insert(data_path="hide_render", frame=frame)
            ob.keyframe_insert(data_path="hide_viewport", frame=frame)


def _head_skin(skin):
    mesh = _Mesh()
    mesh.ellipsoid(HEAD_C, HEAD_R, skin, _w("head", 1), seg=36, rows=26, shape=_chin)
    mesh.loft([((0, -0.099, HEAD_C[2] + 0.006), 0.005, 0.008, _w("head", 1)),
               ((0, -0.107, HEAD_C[2] - 0.022), 0.0075, 0.008, _w("head", 1)),
               ((0, -0.100, HEAD_C[2] - 0.032), 0.006, 0.005, _w("head", 1))], skin, seg=12)
    return mesh


def _ears(mesh, skin):
    for k in (1.0, -1.0):
        mesh.ellipsoid((0.096 * k, 0.010, HEAD_C[2] - 0.008), (0.013, 0.022, 0.030), skin, _w("head", 1), seg=12, rows=10)


def _hair(mat, style):
    """Gumpalan rambut: beberapa elips yang dilebur; garis rambut muncul dari perpotongan dengan kepala."""
    mesh = _Mesh()
    z = HEAD_C[2]

    def blob(c, r):
        mesh.ellipsoid((c[0], c[1], z + c[2]), r, mat, _w("head", 1), seg=28, rows=20)

    blob((0.0, 0.016, 0.040), (0.108, 0.114, 0.106))              # tempurung
    blob((0.0, 0.050, -0.012), (0.096, 0.076, 0.088))             # tengkuk
    for k in (1.0, -1.0):
        blob((0.084 * k, 0.004, 0.028), (0.022, 0.050, 0.060))     # cambang
    if style == "swoop":                                           # jambul menyamping
        blob((0.020, -0.052, 0.106), (0.084, 0.060, 0.038))
        blob((0.050, -0.070, 0.092), (0.046, 0.040, 0.026))
        blob((-0.040, -0.030, 0.108), (0.060, 0.070, 0.034))
    elif style == "puff":                                          # keriting tebal
        for c in ((0.0, -0.055, 0.098), (0.055, -0.030, 0.094), (-0.055, -0.030, 0.094), (0.0, 0.020, 0.122),
                  (0.062, 0.030, 0.075), (-0.062, 0.030, 0.075), (0.0, 0.085, 0.050)):
            blob(c, (0.044, 0.044, 0.040))
    else:                                                           # pendek rapi
        blob((0.0, -0.040, 0.096), (0.082, 0.064, 0.038))
    return mesh


def _headwear(mesh, kind, cloth, accent, gold):
    def shell(scale, keep, mat):
        mesh.ellipsoid((0, 0.004, HEAD_C[2] + 0.004), tuple(r * scale for r in HEAD_R), mat, _w("head", 1),
                       seg=36, rows=26, keep=keep)

    def cap_keep(front, side, back):
        def fn(p):
            if p.y < -0.055:
                return p.z > front
            if p.y < 0.035:
                return p.z > side
            return p.z > back
        return fn

    if kind == "band":
        shell(1.16, lambda p: 0.050 < p.z < 0.078, accent)
    if kind in ("cap", "nemes"):
        stripe = (lambda p: accent if int((p.z + 0.2) / 0.026) % 2 else gold) if kind == "nemes" else cloth
        shell(1.12, cap_keep(0.060, 0.034 if kind == "nemes" else 0.012, -0.070), stripe)
        rows = [(1.672, 0.106, 0.068, 0.040), (1.61, 0.128, 0.044, 0.064), (1.54, 0.133, 0.034, 0.068),
                (1.47, 0.112, 0.027, 0.078)]
        mats = [gold, accent, gold] if kind == "nemes" else None
        mesh.loft([((0, y, z), rx, ry, _w("head", .75 if z > 1.55 else .25, "spine", .25 if z > 1.55 else .75))
                   for z, rx, ry, y in rows], cloth, seg=24, caps=(False, True), mats=mats)
        shell(1.145, lambda p: 0.054 < p.z < 0.078 and p.y < 0.05, accent if kind == "cap" else gold)
    if kind == "nemes":
        for k in (1.0, -1.0):
            z_rows = [(1.64, -0.052, 0.029), (1.56, -0.074, 0.031), (1.48, -0.100, 0.034), (1.41, -0.124, 0.036),
                      (1.36, -0.124, 0.029)]
            ids = [[mesh.vert((k * (0.093 + dx), y, z), _w("head", 1) if z > 1.57 else _w("spine", 1))
                    for dx in (-hw, hw)] for z, y, hw in z_rows]
            for i in range(len(z_rows) - 1):
                mesh.face((ids[i][0], ids[i][1], ids[i + 1][1], ids[i + 1][0]), gold if i % 2 else accent)
        mesh.ellipsoid((0, -0.122, HEAD_C[2] + 0.084), (0.015, 0.012, 0.027), gold, _w("head", 1), seg=10, rows=8)


# ------------------------------------------------------------------ perakitan
def build_toon_character(cid: str, outfit: str = "worker", skin: str = "#c98a5e", accent: str = "#2f7fd1",
                         head: str = "short", hair: str = "#3a2416", cloth: str = "#f4ead2",
                         scale: float = 1.0, style: str = "crop", face: str = "plain", pants: str = "#3f5f8f",
                         shoes: str = "#7a4a26", apron: str = "") -> dict:
    """outfit: worker | guide | boss | casual. head: short | band | cap | nemes | ballcap. style: crop | swoop | puff.
    outfit casual memakai `cloth` untuk kemeja, `pants` untuk celana, `shoes`, dan `apron` (opsional)."""
    arm = _armature(f"ARM_{cid}")
    skin_m = toon_material(f"TOON_skin_{skin.lstrip('#')}", skin)
    hair_m = toon_material(f"TOON_hair_{hair.lstrip('#')}", hair)
    linen = toon_material(f"TOON_linen_{cloth.lstrip('#')}", cloth)
    fold = toon_material("TOON_fold", "#d8c596")
    acc = toon_material(f"TOON_acc_{accent.lstrip('#')}", accent)
    gold = toon_material("TOON_gold", "#f2b92c")
    sole = toon_material("TOON_sole", "#7a4a26")

    parts = [_torso(skin_m).build(f"BODY_{cid}", arm, voxel=0.008, ratio=0.22)]
    for s, k in (("L", 1.0), ("R", -1.0)):
        parts.append(_arm_skin(skin_m, s, k).build(f"ARMSKIN_{s}_{cid}", arm, voxel=0.0055, ratio=0.22))
        parts.append(_leg_skin(skin_m, s, k).build(f"LEGSKIN_{s}_{cid}", arm, voxel=0.007, ratio=0.22))
    def tm(kind, hexa):
        return toon_material(f"TOON_{kind}_{hexa.lstrip('#')}", hexa)

    if outfit == "casual":
        sh = _Mesh()
        _shoes(sh, tm("shoe", shoes), toon_material("TOON_shoesole", "#f1ece0"))
        parts.append(sh.build(f"SHOES_{cid}", arm))
    else:
        sandals = _Mesh()
        _sandals(sandals, sole, sole)
        parts.append(sandals.build(f"SANDAL_{cid}", arm))

    clothes = _Mesh()
    if outfit == "casual":
        _pants(clothes, tm("pants", pants), toon_material("TOON_belt", "#3b2a1c"))
        _shirt(clothes, tm("shirt", cloth), acc)
        if apron:
            ap = _Mesh()
            _apron(ap, tm("apron", apron), tm("apron", apron))
            parts.append(ap.build(f"APRON_{cid}", arm))
    elif outfit == "guide":
        _tunic(clothes, toon_material(f"TOON_tunic_{cloth.lstrip('#')}", cloth), acc, gold)
    elif outfit == "boss":
        _kilt(clothes, linen, fold, gold, hem=0.46)
        _collar(clothes, gold, acc)
    else:
        _kilt(clothes, linen, fold, acc)
    parts.append(clothes.build(f"CLOTH_{cid}", arm))
    if outfit != "casual":
        pleats = _Mesh()
        if outfit == "guide":
            _pleats(pleats, toon_material("TOON_tunic_fold", "#23857d"), 0.50, flare=1.05)
        else:
            _pleats(pleats, fold, 0.46 if outfit == "boss" else 0.62)
        parts.append(pleats.build(f"PLEATS_{cid}", arm))
        noline(parts[-1])

    parts.append(_head_skin(skin_m).build(f"HEAD_{cid}", arm, voxel=0.005, ratio=0.20))
    ears = _Mesh()
    _ears(ears, skin_m)
    parts.append(ears.build(f"EARS_{cid}", arm))
    if head in ("short", "band"):
        parts.append(_hair(hair_m, style).build(f"HAIR_{cid}", arm, voxel=0.006, ratio=0.18))
    wear = _Mesh()
    if head == "ballcap":
        nape = _Mesh()
        nape.ellipsoid((0.0, 0.040, HEAD_C[2] - 0.006), (0.100, 0.082, 0.082), hair_m, _w("head", 1), seg=28, rows=20)
        parts.append(nape.build(f"HAIR_{cid}", arm))
        _ballcap(wear, acc, acc)
    _headwear(wear, head, linen, acc, gold)
    if wear.v:
        parts.append(wear.build(f"HEADWEAR_{cid}", arm))

    face = _face(arm, cid) if face == "expressive" else {}
    arm["psx_feet_offset"] = 0.0
    arm["psx_home_z"] = 0.0
    arm.scale = (scale, scale, scale)
    rig = {"armature": arm, "body_mesh": parts[0], "parts": parts + list(face.values()), "face": face,
           "height": HEIGHT * scale}
    if face:
        set_face(rig, [(0, "smile")])
    return rig
