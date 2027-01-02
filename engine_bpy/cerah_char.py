"""cerah_char.py — karakter Quaternius "Smooth" (HuggingFace, CC0) untuk gaya 3D cerah.

Unduh di CI:  python3 tools/fetch_hf_assets.py get quaternius animatedmen__Smooth_Male_Casual --style photo --out props/chars
Pakai:        rig = build_character(props / "animatedmen__Smooth_Male_Casual.glb", "petani", shirt="#e8772e", hat="helm")
              animate_sequence(rig, [...])      # pose_kit / choreo, sama seperti toon_char

Rig aslinya memasang tulang kaki di akar (untuk IK). Di sini kaki disambungkan ke betis, tulang diberi nama
yang dikenal pose_kit, tinggi diatur dalam meter, warna diganti, titik mesh disatukan, dan bayangan dihaluskan.
Subdivisi (smooth_levels) dimatikan: lengan dan kaki model ini sudah ramping dan akan mengerut.
"""

import math
from pathlib import Path

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
except ImportError:  # pragma: no cover
    bpy = None

from . import cerah_look as look
from . import cerah_world as world

BONES = {"Body": "pelvis", "Abdomen": "spine", "Neck": "neck", "Head": "head",
         "UpperArm.L": "upper_arm_L", "LowerArm.L": "forearm_L", "Palm.L": "hand_L", "Fingers.L": "fingers_L",
         "UpperArm.R": "upper_arm_R", "LowerArm.R": "forearm_R", "Palm.R": "hand_R", "Fingers.R": "fingers_R",
         "UpperLeg.L": "thigh_L", "LowerLeg.L": "shin_L", "Foot.L": "foot_L",
         "UpperLeg.R": "thigh_R", "LowerLeg.R": "shin_R", "Foot.R": "foot_R"}
_DROP = ("PoleTarget.L", "PoleTarget.R")
ANKLE = 0.060          # tinggi pergelangan kaki sebagai bagian tinggi badan

PALETTE = {"Skin": "#d99a6c", "Eyes": "#1d1a1a", "Hair": "#3a2418", "Hair2": "#5a3a22", "HairBase": "#33201a",
           "Shirt": "#2f8fd6", "Shirt2": "#f2f2f2", "Pants": "#31445f", "Socks": "#e9e6df", "Shoes": "#5a3a26"}


def weld(mesh, dist: float = 0.0004):
    """GLB berbidang datar menyimpan tiap sisi dengan titiknya sendiri. Satukan dulu, kalau tidak, bayangan halus
    atau subdivisi membuat badan tampak berlubang seperti jaring."""
    attr = mesh.attributes.get("custom_normal")
    if attr is not None:
        mesh.attributes.remove(attr)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


GIRTH = {"thigh": 1.22, "shin": 1.20, "upper_arm": 1.12, "forearm": 1.10}


def thicken(arm, meshes, girth: dict = GIRTH):
    """Lengan dan kaki asli model ini ramping sekali: jauhkan titik dari sumbu tulangnya sesuai bobot."""
    axis = {}
    for name, k in girth.items():
        for side in ("L", "R"):
            b = arm.data.bones.get(f"{name}_{side}")
            if b is not None:
                axis[b.name] = (b.head_local.copy(), b.tail_local - b.head_local, k)
    for o in meshes:
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            total = sum(g.weight for g in v.groups) or 1.0
            move = Vector((0.0, 0.0, 0.0))
            for g in v.groups:
                seg = axis.get(names.get(g.group))
                if seg is None:
                    continue
                head, d, k = seg
                u = max(0.0, min(1.0, (v.co - head).dot(d) / max(1e-9, d.length_squared)))
                move += (v.co - (head + d * u)) * ((k - 1.0) * g.weight / total)
            v.co += move
        o.data.update()


def adapt(arm, meshes, height: float = 1.72, ankle: float = ANKLE):
    """Skala ke meter, sambungkan kaki ke betis, ganti nama tulang & grup bobot. Armature berdiri di z=0."""
    scene = bpy.context.scene
    for o in [arm] + meshes:
        if o.animation_data:
            o.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()
        for c in list(pb.constraints):
            pb.constraints.remove(c)
    bpy.context.view_layer.update()
    # tanam semua transform objek ke datanya
    world_m = {o: o.matrix_world.copy() for o in [arm] + meshes}
    zs = [(world_m[o] @ v.co).z for o in meshes for v in o.data.vertices]
    k = height / max(1e-6, max(zs) - min(zs))
    base = Matrix.Scale(k, 4) @ Matrix.Translation((0, 0, -min(zs)))
    for o in [arm] + meshes:
        o.data.transform(base @ world_m[o])
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
    for o in meshes:
        o.parent = arm
        o.matrix_parent_inverse = Matrix.Identity(4)
        weld(o.data)

    for o in scene.collection.all_objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for e in eb:
        e.use_connect = False
    for name in _DROP:
        if name in eb:
            eb.remove(eb[name])
    for s in ("L", "R"):
        foot, shin = eb.get(f"Foot.{s}"), eb.get(f"LowerLeg.{s}")
        if foot is None or shin is None:
            raise ValueError("rig bukan Quaternius 'Smooth' (Foot/LowerLeg tidak ada)")
        joint = Vector((shin.tail.x, shin.tail.y, ankle * height))
        shin.tail = joint
        toe = foot.tail.copy()
        foot.head = joint
        foot.tail = toe
        foot.parent = shin
    bpy.ops.object.mode_set(mode="OBJECT")
    for old, new in BONES.items():
        bone = arm.data.bones.get(old)
        if bone is not None:
            bone.name = new
        for o in meshes:
            vg = o.vertex_groups.get(old)
            if vg is not None:
                vg.name = new
    arm.data.pose_position = "POSE"
    arm.rotation_mode = "XYZ"
    arm["psx_feet_offset"] = 0.0
    arm["psx_home_z"] = 0.0
    thicken(arm, meshes)
    return arm


def _hat(arm, meshes, kind: str, color: str, height: float):
    """Topi dipasang di tulang kepala: "helm" (proyek), "caping", "topi"."""
    # pusat topi = tengah puncak kepala (bukan pangkal tulang kepala, yang ada di leher)
    puncak = [v.co for o in meshes for v in o.data.vertices if v.co.z > height * 0.95]
    c = Vector(((min(v.x for v in puncak) + max(v.x for v in puncak)) / 2,
                (min(v.y for v in puncak) + max(v.y for v in puncak)) / 2, height * 0.958))
    m = look.mat(f"topi_{color}", color, rough=0.45, vary=0.05)
    seg = 24
    if kind == "caping":
        profile = [(0.170, -0.020), (0.122, 0.030), (0.070, 0.074), (0.004, 0.104)]
    elif kind == "helm":
        profile = [(0.093, -0.012), (0.094, 0.0), (0.074, 0.005), (0.068, 0.045), (0.042, 0.070), (0.002, 0.078)]
    else:
        profile = [(0.072, -0.004), (0.068, 0.034), (0.040, 0.058), (0.002, 0.064)]
    sc = height / 1.72
    verts = [(c.x + math.cos(i / seg * math.tau) * r * sc, c.y + math.sin(i / seg * math.tau) * r * sc, c.z + z * sc)
             for r, z in profile for i in range(seg)]
    faces = [(j * seg + i, j * seg + (i + 1) % seg, (j + 1) * seg + (i + 1) % seg, (j + 1) * seg + i)
             for j in range(len(profile) - 1) for i in range(seg)]
    o = world.obj(f"{arm.name}_topi", verts, faces, m, smooth=True)
    if kind == "topi":
        brim = world.box(f"{arm.name}_lidah", (c.x, c.y - 0.085 * sc, c.z), (0.11 * sc, 0.09 * sc, 0.012 * sc), m,
                         bevel=0.004)
        _to_bone(brim, arm, "head")
    _to_bone(o, arm, "head")
    return o


def _to_bone(o, arm, bone: str):
    """Tempel objek (posisi dunia pada pose diam) ke tulang."""
    bpy.context.view_layer.update()
    mw = o.matrix_world.copy()
    o.parent = arm
    o.parent_type = "BONE"
    o.parent_bone = bone
    b = arm.data.bones[bone]
    tail = arm.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))
    o.matrix_parent_inverse = tail.inverted()
    o.matrix_basis = mw


def style(meshes, colors: dict, tag: str, smooth_levels: int = 0):
    pal = {**PALETTE, **colors}
    for o in meshes:
        for slot in o.material_slots:
            if not slot.material:
                continue
            part = slot.material.name.split(".")[0]
            if part in pal:
                rough = {"Skin": 0.55, "Eyes": 0.15, "Hair": 0.5, "Shoes": 0.45}.get(part, 0.8)
                slot.material = look.mat(f"{tag}_{part}", pal[part], rough=rough,
                                         vary=0.04 if part in ("Skin", "Eyes") else 0.10, vary_scale=11.0,
                                         bump=0.25 if part in ("Shirt", "Shirt2", "Pants") else 0.0, bump_scale=140.0)
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        o.data.set_sharp_from_angle(angle=math.radians(62))
        if smooth_levels:
            sub = o.modifiers.new("halus", "SUBSURF")
            sub.levels = sub.render_levels = smooth_levels


def build_character(glb, cid: str, *, height: float = 1.72, hat: str = "", hat_color: str = "#ffc31f",
                    smooth_levels: int = 0, **colors):
    """Impor GLB Quaternius dan kembalikan rig {"armature", "parts", "id"} siap untuk pose_kit.
    Warna: skin=, hair=, shirt=, pants=, shoes=, socks= (hex)."""
    glb = Path(glb)
    if not glb.is_file():
        raise FileNotFoundError(f"{glb} belum diunduh (jalankan fetch_hf_assets.py get quaternius ... di CI)")
    before = set(bpy.context.scene.collection.all_objects)
    acts = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    new = [o for o in bpy.context.scene.collection.all_objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    meshes = [o for o in new if o.type == "MESH" and (o.parent == arm or o.find_armature() == arm)]
    for o in new:
        if o is not arm and o not in meshes:
            bpy.data.objects.remove(o)
    for a in set(bpy.data.actions) - acts:
        bpy.data.actions.remove(a)
    arm.name = cid
    adapt(arm, meshes, height)
    part = {"skin": "Skin", "hair": "Hair", "shirt": "Shirt", "shirt2": "Shirt2", "pants": "Pants", "shoes": "Shoes",
            "socks": "Socks"}
    cols = {part[k]: v for k, v in colors.items()}
    if "Hair" in cols:
        cols.setdefault("Hair2", cols["Hair"])
        cols.setdefault("HairBase", cols["Hair"])
    style(meshes, cols, cid, smooth_levels)
    parts = list(meshes)
    if hat:
        parts.append(_hat(arm, meshes, hat, hat_color, height))
    return {"armature": arm, "parts": parts, "id": cid}
