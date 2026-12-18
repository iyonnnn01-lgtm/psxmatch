"""Expressive 3D Low-Poly Rigged Characters with Blender Armature (v30 Hybrid Animation Rig).

Designed to match real animated storytelling (Hero smooth vs NPC faceted):
- Exact Blender bone-axis alignment (+Y along bone, origin at tail -> midpoint at local (0, -L/2, 0)).
- Character faces -Y by default so a camera at (0, -6, 1.5) sees the front face directly.
- Real 3D expressive eyeballs (`Eye_L`, `Eye_R` with white sclera, colored iris, black pupil, specular glint)
  that track any 3D target / camera + automatic eye blinks.
- Articulated 3D eyebrows (`Brow_L`, `Brow_R`) for shock, anger, worry, smirk.
- Animated 3D mouth cavity + teeth (`Mouth_Mesh`) driven by `animation_kit.sync_lipsync_from_words()`.
- Every character root & mesh is tagged `obj["psx_char"] = True` for anti-gore CUTAWAY protection.
- Hand prop sockets (`PROP_SOCKET_L`, `PROP_SOCKET_R`) parented cleanly to forearm tips.
"""

import math
from dataclasses import dataclass
from typing import Tuple, Optional, Dict

try:
    import bpy
except ImportError:
    bpy = None

from .compat import ensure_material_nodes, set_shade_smooth
from .materials_hybrid import mat_solid, mat_pixel_closest


@dataclass
class CharAppearance:
    char_id: str
    tier: str = "hero"          # "hero" (smooth + 128px bilinear skin + big 3D eyes) or "npc" (faceted + blocky shades)
    body_color: str = "#f2c616"
    legs_color: str = "#1d4ed8"
    shoes_color: str = "#f2f2f6"
    skin_color: str = "#e8b394"
    eye_color: str = "#2e7dd1"
    hair_color: str = "#3b2214"
    hair_style: str = "short"   # "short" | "bob" | "long" | "none"
    hat: Optional[str] = None   # None | "fbi" | "police" | "cap" | "hardhat" | "beanie"
    hat_color: str = "#1a284d"
    hat_label: Optional[str] = None  # e.g. "FBI" or "POLICE"
    shades: bool = False
    tie_color: Optional[str] = None
    badge_color: Optional[str] = None
    height: float = 1.72


def _make_skin_face_mat(name: str, skin_hex: str, is_hero: bool):
    """Tier 1 soft bilinear skin material with subtle Early-2000s cheek/nose shading (eyes & mouth are real 3D meshes)."""
    size = 128 if is_hero else 64
    key = f"SKIN_FACE_{name}_{size}"
    img = bpy.data.images.get(key)
    if img is None:
        sr, sg, sb = [int(skin_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
        img = bpy.data.images.new(key, width=size, height=size, alpha=True)
        buf = [0.0] * (size * size * 4)
        for y in range(size):
            v = y / float(size)
            for x in range(size):
                u = x / float(size)
                # Gentle warm cheek blush & brow/chin shade for semi-realistic Early-2000s head look
                shade = 1.0 - 0.14 * abs(u - 0.5) - 0.10 * max(0.0, 0.35 - v)
                blush = 0.08 * math.exp(-(((u - 0.35) ** 2 + (v - 0.45) ** 2) * 45.0))
                blush += 0.08 * math.exp(-(((u - 0.65) ** 2 + (v - 0.45) ** 2) * 45.0))
                i = (y * size + x) * 4
                buf[i + 0] = min(1.0, max(0.0, sr * shade + blush))
                buf[i + 1] = min(1.0, max(0.0, sg * shade))
                buf[i + 2] = min(1.0, max(0.0, sb * shade))
                buf[i + 3] = 1.0
        img.pixels.foreach_set(buf)
        img.pack()

    mat = bpy.data.materials.new(name=f"MAT_SKIN_{name}")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.85
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.15
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Linear" if is_hero else "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _tag_char(obj):
    obj["psx_char"] = True
    return obj


def _parent_to_bone(child_obj, arm_obj, bone_name: str):
    child_obj.parent = arm_obj
    child_obj.parent_type = "BONE"
    child_obj.parent_bone = bone_name


def build_lowpoly_character(
    spec: CharAppearance,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
) -> dict:
    """Create an expressive articulated 3D low-poly character with 3D eyes, eyebrows, mouth, and Armature."""
    if bpy is None:
        raise RuntimeError("build_lowpoly_character must run inside Blender.")

    is_hero = spec.tier == "hero"
    sc = spec.height / 1.72

    # 1. Create Armature (character faces -Y in local space)
    arm_data = bpy.data.armatures.new(f"ARM_{spec.char_id}_Data")
    arm_obj = bpy.data.objects.new(f"CHAR_{spec.char_id}", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    arm_obj.location = location
    arm_obj.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg))
    _tag_char(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(bname, head, tail, parent=None):
        b = eb.new(bname)
        b.head = tuple(v * sc for v in head)
        b.tail = tuple(v * sc for v in tail)
        if parent is not None:
            b.parent = parent
        return b

    pelvis = add_bone("pelvis", (0, 0, 0.86), (0, 0, 1.00))
    spine = add_bone("spine", (0, 0, 1.00), (0, 0, 1.44), pelvis)
    head_b = add_bone("head", (0, 0, 1.44), (0, 0, 1.74), spine)

    u_arm_L = add_bone("upper_arm_L", (-0.23, 0, 1.40), (-0.25, 0, 1.12), spine)
    f_arm_L = add_bone("forearm_L", (-0.25, 0, 1.12), (-0.26, 0, 0.85), u_arm_L)
    u_arm_R = add_bone("upper_arm_R", (0.23, 0, 1.40), (0.25, 0, 1.12), spine)
    f_arm_R = add_bone("forearm_R", (0.25, 0, 1.12), (0.26, 0, 0.85), u_arm_R)

    thigh_L = add_bone("thigh_L", (-0.11, 0, 0.86), (-0.11, 0, 0.45), pelvis)
    shin_L = add_bone("shin_L", (-0.11, 0, 0.45), (-0.11, 0, 0.06), thigh_L)
    thigh_R = add_bone("thigh_R", (0.11, 0, 0.86), (0.11, 0, 0.45), pelvis)
    shin_R = add_bone("shin_R", (0.11, 0, 0.45), (0.11, 0, 0.06), thigh_R)

    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Tier 2 solid matte materials + Tier 1 bilinear face skin
    m_body = mat_solid(f"MAT_{spec.char_id}_Body", spec.body_color)
    m_legs = mat_solid(f"MAT_{spec.char_id}_Legs", spec.legs_color)
    m_shoes = mat_solid(f"MAT_{spec.char_id}_Shoes", spec.shoes_color)
    m_skin = mat_solid(f"MAT_{spec.char_id}_Skin", spec.skin_color)
    m_face_skin = _make_skin_face_mat(spec.char_id, spec.skin_color, is_hero)
    m_hair = mat_solid(f"MAT_{spec.char_id}_Hair", spec.hair_color)
    m_white = mat_solid(f"MAT_{spec.char_id}_White", "#f7f9fc", roughness=0.45)
    m_iris = mat_solid(f"MAT_{spec.char_id}_Iris", spec.eye_color, roughness=0.35)
    m_pupil = mat_solid(f"MAT_{spec.char_id}_Pupil", "#0b0d14", roughness=0.25)
    m_mouth_dark = mat_solid(f"MAT_{spec.char_id}_MouthDark", "#3a1014")
    m_teeth = mat_solid(f"MAT_{spec.char_id}_Teeth", "#f5f2eb")

    parts = []

    def add_bone_limb(mname, bone_name, length, radius, mat, smooth=is_hero, shape="cyl", box_xyz=None):
        """Attach mesh cleanly aligned along Blender bone local +Y axis (midpoint at y = -length/2)."""
        if shape == "box":
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            o = bpy.context.active_object
            o.scale = box_xyz if box_xyz else (radius * 2.0, length, radius * 1.4)
        else:
            segs = 14 if smooth else 7
            bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=length)
            o = bpy.context.active_object
            # CRITICAL: Blender cylinders extend along Z; rotate 90 deg X so cylinder aligns with bone +Y!
            o.rotation_euler = (math.radians(90), 0.0, 0.0)
        o.name = f"{spec.char_id}_{mname}"
        o.data.materials.append(mat)
        set_shade_smooth(o, smooth)
        _tag_char(o)
        _parent_to_bone(o, arm_obj, bone_name)
        o.location = (0.0, -length * 0.5, 0.0)
        parts.append(o)
        return o

    # Torso & Pelvis (bone local: X = right/left, Y = up along bone, Z = front/back)
    add_bone_limb("Torso", "spine", 0.44 * sc, 0.19 * sc, m_body, smooth=is_hero, shape="box", box_xyz=(0.39 * sc, 0.45 * sc, 0.23 * sc))
    add_bone_limb("Pelvis", "pelvis", 0.16 * sc, 0.18 * sc, m_legs, smooth=False, shape="box", box_xyz=(0.37 * sc, 0.17 * sc, 0.22 * sc))

    # Head Pivot Empty (centered in head bone -> makes face assembly clean & intuitive!)
    # In head bone local coords: bone points +Z world => bone +Y = world +Z (up), bone +Z = world +Y (back), bone -Z = world -Y (front)!
    head_pivot = bpy.data.objects.new(f"{spec.char_id}_HeadPivot", None)
    bpy.context.scene.collection.objects.link(head_pivot)
    _tag_char(head_pivot)
    _parent_to_bone(head_pivot, arm_obj, "head")
    head_pivot.location = (0.0, -0.14 * sc, 0.0)
    # Orient HeadPivot so its local axes match world intuitive axes: +X right, -Y front, +Z up!
    head_pivot.rotation_euler = (math.radians(-90), 0.0, 0.0)

    # Head cranium sphere (Hero smooth 18x14, NPC faceted 10x8)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=18 if is_hero else 10, ring_count=14 if is_hero else 8, radius=0.145 * sc)
    head_mesh = bpy.context.active_object
    head_mesh.name = f"{spec.char_id}_Head"
    head_mesh.scale = (0.92, 0.96, 1.08)
    head_mesh.data.materials.append(m_face_skin)
    set_shade_smooth(head_mesh, is_hero)
    _tag_char(head_mesh)
    head_mesh.parent = head_pivot
    parts.append(head_mesh)

    # Subtle 3D low-poly nose (gives strong Early-2000s 3D silhouette on 3/4 angles!)
    bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.026 * sc, radius2=0.01 * sc, depth=0.045 * sc)
    nose = bpy.context.active_object
    nose.name = f"{spec.char_id}_Nose"
    nose.data.materials.append(m_skin)
    set_shade_smooth(nose, is_hero)
    _tag_char(nose)
    nose.parent = head_pivot
    nose.location = (0.0, -0.138 * sc, -0.005 * sc)
    nose.rotation_euler = (math.radians(95), 0.0, 0.0)
    parts.append(nose)

    # Real 3D Expressive Eyeballs (`Eye_L`, `Eye_R`) + Iris + Pupil + Glint!
    eyes: Dict[str, object] = {}
    eye_radius = (0.032 if is_hero else 0.024) * sc
    for side, sx in (("L", -0.048 * sc), ("R", 0.048 * sc)):
        ep = bpy.data.objects.new(f"{spec.char_id}_Eye_{side}", None)
        bpy.context.scene.collection.objects.link(ep)
        _tag_char(ep)
        ep.parent = head_pivot
        ep.location = (sx, -0.118 * sc, 0.025 * sc)

        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=eye_radius)
        sclera = bpy.context.active_object
        sclera.name = f"{spec.char_id}_Sclera_{side}"
        sclera.data.materials.append(m_white)
        set_shade_smooth(sclera, True)
        _tag_char(sclera)
        sclera.parent = ep

        bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=eye_radius * 0.56)
        iris = bpy.context.active_object
        iris.name = f"{spec.char_id}_Iris_{side}"
        iris.data.materials.append(m_iris)
        set_shade_smooth(iris, True)
        _tag_char(iris)
        iris.parent = ep
        iris.location = (0.0, -eye_radius * 0.62, 0.0)
        iris.scale = (1.0, 0.45, 1.0)

        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=eye_radius * 0.30)
        pupil = bpy.context.active_object
        pupil.name = f"{spec.char_id}_Pupil_{side}"
        pupil.data.materials.append(m_pupil)
        _tag_char(pupil)
        pupil.parent = ep
        pupil.location = (0.0, -eye_radius * 0.85, 0.0)
        pupil.scale = (1.0, 0.35, 1.0)

        parts.extend([sclera, iris, pupil])
        eyes[side] = ep

    # 3D Articulated Eyebrows (`Brow_L`, `Brow_R`)
    brows: Dict[str, object] = {}
    for side, sx in (("L", -0.050 * sc), ("R", 0.050 * sc)):
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        br = bpy.context.active_object
        br.name = f"{spec.char_id}_Brow_{side}"
        br.scale = (0.058 * sc, 0.016 * sc, 0.016 * sc)
        br.data.materials.append(m_hair)
        set_shade_smooth(br, False)
        _tag_char(br)
        br.parent = head_pivot
        br.location = (sx, -0.136 * sc, 0.068 * sc)
        parts.append(br)
        brows[side] = br

    # 3D Lip-Sync Mouth Rig (MouthPivot scales Z for jaw open, X for wide smile/grin!)
    mouth_pivot = bpy.data.objects.new(f"{spec.char_id}_MouthPivot", None)
    bpy.context.scene.collection.objects.link(mouth_pivot)
    _tag_char(mouth_pivot)
    mouth_pivot.parent = head_pivot
    mouth_pivot.location = (0.0, -0.132 * sc, -0.060 * sc)

    bpy.ops.mesh.primitive_cube_add(size=1.0)
    mouth_cav = bpy.context.active_object
    mouth_cav.name = f"{spec.char_id}_MouthCavity"
    mouth_cav.scale = (0.064 * sc, 0.018 * sc, 0.022 * sc)
    mouth_cav.data.materials.append(m_mouth_dark)
    _tag_char(mouth_cav)
    mouth_cav.parent = mouth_pivot

    bpy.ops.mesh.primitive_cube_add(size=1.0)
    teeth = bpy.context.active_object
    teeth.name = f"{spec.char_id}_Teeth"
    teeth.scale = (0.054 * sc, 0.012 * sc, 0.008 * sc)
    teeth.data.materials.append(m_teeth)
    _tag_char(teeth)
    teeth.parent = mouth_pivot
    teeth.location = (0.0, -0.004 * sc, 0.005 * sc)
    parts.extend([mouth_cav, teeth])

    # Hair cap (blocky slightly faceted for comedic Early-2000s contrast)
    if spec.hair_style != "none" and not spec.hat:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        hair = bpy.context.active_object
        hair.name = f"{spec.char_id}_Hair"
        hair.scale = (0.285 * sc, 0.295 * sc, 0.13 * sc)
        hair.data.materials.append(m_hair)
        set_shade_smooth(hair, False)
        _tag_char(hair)
        hair.parent = head_pivot
        hair.location = (0.0, 0.01 * sc, 0.105 * sc)
        parts.append(hair)

        back_h = (0.34 if spec.hair_style == "long" else 0.22 if spec.hair_style == "bob" else 0.16) * sc
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        hair_b = bpy.context.active_object
        hair_b.name = f"{spec.char_id}_HairBack"
        hair_b.scale = (0.275 * sc, 0.11 * sc, back_h)
        hair_b.data.materials.append(m_hair)
        set_shade_smooth(hair_b, False)
        _tag_char(hair_b)
        hair_b.parent = head_pivot
        hair_b.location = (0.0, 0.095 * sc, 0.02 * sc)
        parts.append(hair_b)

    # Hat (FBI / Police cap with visor, hardhat, beanie)
    if spec.hat:
        m_hat = mat_solid(f"MAT_{spec.char_id}_Hat", spec.hat_color)
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.155 * sc, depth=0.11 * sc)
        hat_o = bpy.context.active_object
        hat_o.name = f"{spec.char_id}_Hat"
        hat_o.data.materials.append(m_hat)
        set_shade_smooth(hat_o, False)
        _tag_char(hat_o)
        hat_o.parent = head_pivot
        hat_o.location = (0.0, 0.0, 0.13 * sc)
        parts.append(hat_o)

        if spec.hat in ("fbi", "police", "cap"):
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            visor = bpy.context.active_object
            visor.name = f"{spec.char_id}_Visor"
            visor.scale = (0.24 * sc, 0.16 * sc, 0.022 * sc)
            visor.data.materials.append(mat_solid(f"MAT_{spec.char_id}_Visor", "#111520"))
            _tag_char(visor)
            visor.parent = head_pivot
            visor.location = (0.0, -0.11 * sc, 0.088 * sc)
            parts.append(visor)

    # Blocky black sunglasses (FBI / agent look)
    if spec.shades:
        m_shades = mat_solid(f"MAT_{spec.char_id}_Shades", "#0b0c10", roughness=0.35)
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        sh = bpy.context.active_object
        sh.name = f"{spec.char_id}_Shades"
        sh.scale = (0.25 * sc, 0.045 * sc, 0.056 * sc)
        sh.data.materials.append(m_shades)
        set_shade_smooth(sh, False)
        _tag_char(sh)
        sh.parent = head_pivot
        sh.location = (0.0, -0.146 * sc, 0.025 * sc)
        parts.append(sh)

    # Tie accent
    if spec.tie_color:
        m_tie = mat_solid(f"MAT_{spec.char_id}_Tie", spec.tie_color)
        tie = add_bone_limb("Tie", "spine", 0.30 * sc, 0.03 * sc, m_tie, smooth=False, shape="box", box_xyz=(0.055 * sc, 0.30 * sc, 0.025 * sc))
        tie.location = (0.0, -0.20 * sc, -0.125 * sc)

    # Arms, Blocky Hands, Legs, Shoes (ALL properly aligned to bone +Y!)
    for side in ("L", "R"):
        add_bone_limb(f"UArm_{side}", f"upper_arm_{side}", 0.28 * sc, 0.062 * sc, m_body, smooth=is_hero)
        add_bone_limb(f"FArm_{side}", f"forearm_{side}", 0.27 * sc, 0.052 * sc, m_skin, smooth=is_hero)
        hand = add_bone_limb(f"Hand_{side}", f"forearm_{side}", 0.095 * sc, 0.05 * sc, m_skin, smooth=False, shape="box", box_xyz=(0.085 * sc, 0.095 * sc, 0.065 * sc))
        hand.location = (0.0, 0.02 * sc, 0.0)  # right at forearm tail

        add_bone_limb(f"Thigh_{side}", f"thigh_{side}", 0.41 * sc, 0.082 * sc, m_legs, smooth=is_hero)
        add_bone_limb(f"Shin_{side}", f"shin_{side}", 0.39 * sc, 0.068 * sc, m_legs, smooth=is_hero)
        shoe = add_bone_limb(f"Shoe_{side}", f"shin_{side}", 0.10 * sc, 0.08 * sc, m_shoes, smooth=False, shape="box", box_xyz=(0.12 * sc, 0.10 * sc, 0.24 * sc))
        shoe.location = (0.0, 0.02 * sc, -0.05 * sc)

    # Hand prop sockets
    sockets = {}
    for side in ("L", "R"):
        sock = bpy.data.objects.new(f"PROP_SOCKET_{spec.char_id}_{side}", None)
        sock.empty_display_type = "SPHERE"
        sock.empty_display_size = 0.07
        bpy.context.scene.collection.objects.link(sock)
        _parent_to_bone(sock, arm_obj, f"forearm_{side}")
        sock.location = (0.0, 0.03 * sc, 0.0)
        sockets[side] = sock

    return {
        "armature": arm_obj,
        "head_pivot": head_pivot,
        "head": head_mesh,
        "eyes": eyes,
        "brows": brows,
        "mouth": mouth_pivot,
        "parts": parts,
        "sockets": sockets,
        "spec": spec,
    }


def bind_prop_to_hand(prop_obj, rig: dict, hand: str = "R", frame_grab: int = 0, frame_release: Optional[int] = None) -> None:
    """Snap a 3D prop onto a character's hand socket cleanly between frame_grab and frame_release."""
    if bpy is None:
        return
    sock = rig["sockets"][hand]
    c = prop_obj.constraints.new(type="COPY_TRANSFORMS")
    c.name = f"Hold_{sock.name}"
    c.target = sock
    c.influence = 0.0
    c.keyframe_insert(data_path="influence", frame=max(0, frame_grab - 1))
    c.influence = 1.0
    c.keyframe_insert(data_path="influence", frame=frame_grab)
    if frame_release is not None:
        c.influence = 1.0
        c.keyframe_insert(data_path="influence", frame=max(frame_grab, frame_release - 1))
        c.influence = 0.0
        c.keyframe_insert(data_path="influence", frame=frame_release)
