"""Real-Proportion 1:7.8 Humanoid Blender Character Engine (v33 — STRICTLY NO MINI/CHIBI CHARACTERS).

Builds realistic adult-proportion (7.5–8 heads tall) low-poly PSX/PS2 human characters matching
classic GTA III / Silent Hill 2 / PSX Realistic Human Packs:

  Priority 1 — User/Project Realistic Human `.glb`/`.fbx` in `props/characters/<role>.glb`:
               Automatically validated for true adult human proportions (rejects chibi/mini meshes!).
               Drop any realistic PSX/Mixamo/MakeHuman character pack right into `props/characters/`.
  Priority 2 — Official CC0 MPFB2 (MakeHuman for Blender) + Full CC0 Wardrobe Packs (`ci/install_mpfb.sh`):
               Generates true 1:7.8 human anatomy (`gender`, `age`, `muscle`, `weight`, `height`),
               dresses with REAL 3D `.mhclo` clothing (`suits01`/`suits03`, `shirts01`/`02`, `pants01`,
               `shoes01`, `hair01` low-poly hair, `hats01`/`02`, `glasses01`), attaches `game_engine` rig,
               and safely decimates to clean PSX/PS2 low-poly (~2,000–3,500 tris)!
  Priority 3 — True 1:7.8 Anatomical Sculpted Continuous-Skin Human (Zero-Crash Offline Fallback):
               Exact 7.8-heads-tall adult silhouette (legs = 50% height, realistic head size = 12.8% height,
               realistic shoulder/waist/hip taper, 3D jacket/collar/belt/tie, sculpted hair, 5-finger hands).
"""

import importlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, Dict, List

try:
    import bpy
    import bmesh
    from mathutils import Vector
except ImportError:
    bpy = None
    bmesh = None
    Vector = None

from .compat import ensure_material_nodes, set_shade_smooth
from .materials_hybrid import mat_solid, decimate_character_safe


# Full realistic role roster matching classic PSX Realistic Human Packs (police, firefighter, doctor, hazmat, FBI, casual, elder)
REAL_HUMAN_ROLES: Dict[str, Dict] = {
    "police":      {"body_color": "#1e2a44", "legs_color": "#172033", "shoes_color": "#121216", "hat": "police", "hat_color": "#1a253d", "tie_color": "#111318", "belt_color": "#151518", "badge_color": "#e8c030", "mhclo_top": ["police", "suit", "shirt"], "mhclo_bot": ["trouser", "pant"], "jacket_collar": True},
    "ranger":      {"body_color": "#8c7a5c", "legs_color": "#4f4634", "shoes_color": "#2b2016", "hat": "cap", "hat_color": "#594c38", "belt_color": "#261c14", "mhclo_top": ["shirt", "jacket"], "mhclo_bot": ["pant", "trouser"], "jacket_collar": True},
    "firefighter": {"body_color": "#8c7648", "legs_color": "#7a663e", "shoes_color": "#1a1816", "hat": "hardhat", "hat_color": "#c9a832", "belt_color": "#d9d04c", "mhclo_top": ["jacket", "suit"], "mhclo_bot": ["pant", "trouser"], "jacket_collar": True},
    "doctor":      {"body_color": "#edf0f5", "legs_color": "#2d4c73", "shoes_color": "#d8dce3", "tie_color": "#3264a8", "mhclo_top": ["coat", "jacket", "shirt"], "mhclo_bot": ["jean", "pant"], "jacket_collar": True},
    "fbi":         {"body_color": "#1b2230", "legs_color": "#151a24", "shoes_color": "#101114", "hat": "fbi", "hat_color": "#171e2b", "shades": True, "tie_color": "#111216", "badge_color": "#e8c030", "mhclo_top": ["suit", "jacket"], "mhclo_bot": ["trouser", "pant"], "jacket_collar": True},
    "swat":        {"body_color": "#191c22", "legs_color": "#14171c", "shoes_color": "#0e1014", "hat": "hardhat", "hat_color": "#171a20", "shades": True, "belt_color": "#101216", "mhclo_top": ["suit", "jacket"], "mhclo_bot": ["pant", "trouser"], "jacket_collar": True},
    "hazmat":      {"body_color": "#d6b828", "legs_color": "#c9ac24", "shoes_color": "#26282e", "hat": "hood", "hat_color": "#d6b828", "shades": True, "mhclo_top": ["suit", "hood", "jacket"], "mhclo_bot": ["pant"], "jacket_collar": False},
    "mechanic":    {"body_color": "#556847", "legs_color": "#262a33", "shoes_color": "#221c18", "belt_color": "#2e241c", "mhclo_top": ["jacket", "shirt"], "mhclo_bot": ["jean", "pant"], "jacket_collar": True},
    "casual_man":  {"body_color": "#d9a422", "legs_color": "#254a82", "shoes_color": "#e8ebf0", "mhclo_top": ["tshirt", "sweater", "shirt"], "mhclo_bot": ["jean", "pant"], "jacket_collar": False},
    "casual_woman":{"gender": 0.12, "height": 1.66, "hair_style": "bob", "body_color": "#2f858c", "legs_color": "#2a446e", "shoes_color": "#e8e4dc", "mhclo_top": ["shirt", "sweater", "tshirt"], "mhclo_bot": ["jean", "pant"], "jacket_collar": False},
    "elder":       {"age": 0.78, "hair_color": "#cfd2d9", "body_color": "#456873", "legs_color": "#383c45", "shoes_color": "#24201c", "mhclo_top": ["cardigan", "jacket", "sweater"], "mhclo_bot": ["trouser", "pant"], "jacket_collar": True},
}


@dataclass
class HumanSpec:
    char_id: str
    role: Optional[str] = None      # Optional preset from REAL_HUMAN_ROLES ("police", "firefighter", "doctor", "fbi", "hazmat", "mechanic", "casual_man", "casual_woman", "elder")
    tier: str = "hero"              # "hero" (smooth ~3.2k tris) or "npc" (crisp ~1.8k tris)
    role_glb: Optional[str] = None  # Explicit realistic human .glb/.fbx filename in props/characters/
    gender: float = 0.85            # 0.0 = female, 0.5 = neutral, 1.0 = male
    age: float = 0.45               # 0.25 = teen, 0.45 = young adult, 0.78 = elder
    muscle: float = 0.52
    weight: float = 0.48
    height: float = 1.76            # Real adult height in meters (1.64–1.84m)
    body_color: str = "#d9a422"
    legs_color: str = "#254a82"
    shoes_color: str = "#eceef2"
    skin_color: str = "#e4ae8e"
    eye_color: str = "#2e6fb8"
    hair_color: str = "#2e1c12"
    hair_style: str = "short"       # "short" | "bob" | "long" | "none"
    hat: Optional[str] = None       # None | "fbi" | "police" | "cap" | "hardhat" | "hood"
    hat_color: str = "#1a284d"
    shades: bool = False
    tie_color: Optional[str] = None
    belt_color: Optional[str] = None
    badge_color: Optional[str] = None
    jacket_collar: bool = True
    solid_clothes: bool = False     # False = keep authentic photo-textured Rocketbox clothes (realistic). True = flat solid-colour clothes
    prefer_custom_glb: bool = True
    prefer_mpfb: bool = True
    decimate_ratio: Optional[float] = None


def apply_role_defaults(spec: HumanSpec) -> HumanSpec:
    """Fill defaults from REAL_HUMAN_ROLES when spec.role is set, preserving explicit overrides."""
    if not spec.role or spec.role not in REAL_HUMAN_ROLES:
        return spec
    preset = REAL_HUMAN_ROLES[spec.role]
    data = spec.__dict__.copy()
    for k, v in preset.items():
        if k in data and k not in ("mhclo_top", "mhclo_bot"):
            # Apply preset when spec still holds generic default
            default_spec = HumanSpec(char_id=spec.char_id)
            if data[k] == getattr(default_spec, k):
                data[k] = v
    return HumanSpec(**data)


def _tag_char(obj):
    obj["psx_char"] = True
    return obj


def _resolve_realistic_char_glb(spec: HumanSpec, project_dir: Optional[Path] = None) -> Optional[Path]:
    """Find a Microsoft Rocketbox (.glb / .fbx) or custom realistic-proportion human under props/characters/."""
    if not spec.prefer_custom_glb:
        return None
    cands = []
    if spec.role_glb:
        p = Path(spec.role_glb)
        if p.exists():
            return p
        cands.append(spec.role_glb)
    cands.append(spec.char_id.lower())
    if spec.role:
        cands.append(spec.role.lower())

    roots = ([Path(project_dir) / "props" / "characters"] if project_dir else []) + [Path("props/characters")]
    for r in roots:
        if not r.exists():
            continue
        for c in cands:
            low = str(c).lower()
            if any(bad in low for bad in ("mini", "chibi", "blocky")):
                continue
            for ext in ("", ".glb", ".fbx"):
                fp = r / f"{c}{ext}"
                if fp.exists() and fp.is_file() and fp.stat().st_size > 1024:
                    return fp
            # Also check official Microsoft-Rocketbox sparse folder: `<c>_rocketbox/Export/*.fbx`
            rb_dir = r / f"{c}_rocketbox"
            if rb_dir.is_dir():
                found_fbx = next(rb_dir.rglob("*.fbx"), None)
                if found_fbx is not None:
                    return found_fbx
    return None


def _is_realistic_human_proportion(meshes: List) -> bool:
    """Reject stubby chibi/mini characters automatically by checking adult height-to-depth aspect ratio."""
    if not meshes or Vector is None:
        return True
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    if not pts:
        return True
    dx = max(p.x for p in pts) - min(p.x for p in pts)
    dy = max(p.y for p in pts) - min(p.y for p in pts)
    dz = max(p.z for p in pts) - min(p.z for p in pts)
    # In Blender Z-up, adult human in T-pose has height(Z) >= 3.2 * front-to-back depth(Y)
    # Chibi/mini characters are thick/stubby (height / depth < 2.6)
    depth = min(dx, dy)
    if depth <= 1e-4:
        return True
    ratio = dz / depth
    if ratio < 2.7:
        print(f"[psxmatch] Rejected chibi/mini character proportions (H/D ratio={ratio:.2f} < 2.7); switching to realistic 1:7.8 human.")
        return False
    return True


def _try_import_mpfb():
    if bpy is None:
        return None
    addon_key = None
    try:
        for k in bpy.context.preferences.addons.keys():
            if k.split(".")[-1] == "mpfb":
                addon_key = k
                break
    except Exception:
        pass
    candidates = ([addon_key] if addon_key else []) + ["bl_ext.user_default.mpfb", "bl_ext.blender_org.mpfb", "mpfb"]
    for base in candidates:
        if not base:
            continue
        try:
            hs = importlib.import_module(f"{base}.services.humanservice").HumanService
            ts = importlib.import_module(f"{base}.services.targetservice").TargetService
            asv = importlib.import_module(f"{base}.services.assetservice").AssetService
            props = importlib.import_module(f"{base}.entities.objectproperties").HumanObjectProperties
            return {"HumanService": hs, "TargetService": ts, "AssetService": asv, "HumanObjectProperties": props}
        except Exception:
            continue
    return None


def make_smooth_human_skin_mat(name: str, skin_hex: str, is_hero: bool = True):
    """Smooth Hybrid PSX human skin: 256px bilinear warmth + subtle subsurface scattering."""
    size = 512 if is_hero else 256
    key = f"HUM_SKIN_{name}_{size}"
    img = bpy.data.images.get(key)
    if img is None:
        sr, sg, sb = [int(skin_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
        img = bpy.data.images.new(key, width=size, height=size, alpha=True)
        buf = [0.0] * (size * size * 4)
        for y in range(size):
            v = y / float(size)
            for x in range(size):
                u = x / float(size)
                warmth = 0.025 * math.sin(u * math.pi * 4.0) * math.cos(v * math.pi * 4.0)
                i = (y * size + x) * 4
                buf[i + 0] = min(1.0, max(0.0, sr + warmth))
                buf[i + 1] = min(1.0, max(0.0, sg + warmth * 0.6))
                buf[i + 2] = min(1.0, max(0.0, sb + warmth * 0.4))
                buf[i + 3] = 1.0
        img.pixels.foreach_set(buf)
        img.pack()

    mat = bpy.data.materials.new(name=f"MAT_HUM_SKIN_{name}")
    nt = ensure_material_nodes(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.52
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.4
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.28 if is_hero else 0.2
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.02
    if "Subsurface Radius" in bsdf.inputs:
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.34, 0.18)  # red-shifted skin scattering
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.15  # peach-fuzz rim

    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.interpolation = "Cubic"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    pores = nt.nodes.new("ShaderNodeTexNoise")
    pores.inputs["Scale"].default_value = 900.0
    pores.inputs["Detail"].default_value = 4.0
    pcoord = nt.nodes.new("ShaderNodeTexCoord")
    pbump = nt.nodes.new("ShaderNodeBump")
    pbump.inputs["Strength"].default_value = 0.08
    pbump.inputs["Distance"].default_value = 0.0008
    nt.links.new(pcoord.outputs["Object"], pores.inputs["Vector"])
    nt.links.new(pores.outputs["Fac"], pbump.inputs["Height"])
    nt.links.new(pbump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _find_head_bone(arm_obj) -> str:
    bnames = list(arm_obj.data.bones.keys())
    for cand in ("Bip01 Head", "Bip01_Head", "head", "Head", "head.x", "mixamorig:Head", "neck"):
        if cand in bnames:
            return cand
    return bnames[-1]


def _place_head_pivot_geometric(head_pivot, meshes: List, spec: HumanSpec, yaw_deg: float) -> bool:
    """Place the face/accessory pivot from the real head geometry (rig-agnostic).

    Bone-parented children sit at the bone TAIL (= top of the skull on MPFB/Rocketbox rigs), which made eyes,
    shades and hats float above the head. Here the pivot is set from the mesh itself: head centre below the
    crown, face plane taken from the actual skin surface at eye height. Character forward = world -Y rotated by yaw.
    """
    from mathutils import Matrix
    bpy.context.view_layer.update()
    verts = []
    for o in meshes:
        if o is None or o.type != "MESH":
            continue
        mw = o.matrix_world
        verts.extend(mw @ v.co for v in o.data.vertices)
    if not verts:
        return False
    yaw = math.radians(yaw_deg)
    cx = sum(v.x for v in verts) / len(verts)
    cy = sum(v.y for v in verts) / len(verts)
    rot_inv = Matrix.Rotation(-yaw, 3, "Z")
    local = [rot_inv @ Vector((v.x - cx, v.y - cy, v.z)) for v in verts]
    z_top = max(p.z for p in local)
    z_bot = min(p.z for p in local)
    s = max(0.2, (z_top - z_bot) / 1.76)
    zc = z_top - 0.123 * s
    z_eye = zc + 0.014 * s
    head = [p for p in local if p.z > z_top - 0.22 * s]
    face = [p for p in head if abs(p.x) < 0.05 * s and abs(p.z - z_eye) < 0.022 * s]
    front_y = min((p.y for p in face), default=min(p.y for p in head))
    px = 0.0
    py = front_y - 0.003 * s + 0.1055 * s  # eye front protrudes ~3 mm from the skin surface
    pivot_local = Vector((px, py, zc))
    world = Matrix.Rotation(yaw, 3, "Z") @ pivot_local + Vector((cx, cy, 0.0))
    head_pivot.matrix_world = Matrix.Translation(world) @ Matrix.Rotation(yaw, 4, "Z")
    return True


def _attach_human_face_and_accessories(
    arm_obj,
    head_bone_name: str,
    spec: HumanSpec,
    head_center_local: Tuple[float, float, float],
    sc: float,
    add_face_rig: bool = True,
    add_hair: bool = True,
    skip_hat: bool = False,
) -> dict:
    """Attach realistically scaled 1:7.8 adult 3D eyes/brows/mouth, faceted hair, cap/helmet, shades & hand sockets."""
    is_hero = spec.tier == "hero"

    def parent_bone(child, bname):
        child.parent = arm_obj
        child.parent_type = "BONE"
        child.parent_bone = bname

    head_pivot = bpy.data.objects.new(f"{spec.char_id}_HeadPivot", None)
    bpy.context.scene.collection.objects.link(head_pivot)
    _tag_char(head_pivot)
    parent_bone(head_pivot, head_bone_name)
    head_pivot.location = head_center_local
    head_pivot.rotation_euler = (math.radians(-90), 0.0, 0.0)

    parts = []
    eyes: Dict[str, object] = {}
    brows: Dict[str, object] = {}
    mouth_pivot = bpy.data.objects.new(f"{spec.char_id}_MouthPivot", None)
    bpy.context.scene.collection.objects.link(mouth_pivot)
    _tag_char(mouth_pivot)
    mouth_pivot.parent = head_pivot
    mouth_pivot.location = (0.0, -0.094 * sc, -0.044 * sc)

    m_hair = mat_solid(f"MAT_{spec.char_id}_Hair", spec.hair_color, roughness=0.78, rim_sheen=0.16)

    if add_face_rig:
        m_white = mat_solid(f"MAT_{spec.char_id}_EyeW", "#f9fbff", roughness=0.25, rim_sheen=0.04)
        m_iris = mat_solid(f"MAT_{spec.char_id}_Iris", spec.eye_color, roughness=0.22, rim_sheen=0.04)
        m_pupil = mat_solid(f"MAT_{spec.char_id}_Pupil", "#0a0c12", roughness=0.15, rim_sheen=0.0)
        m_mouth = mat_solid(f"MAT_{spec.char_id}_Mouth", "#3a1014", roughness=0.75, rim_sheen=0.0)
        m_teeth = mat_solid(f"MAT_{spec.char_id}_Teeth", "#f6f3ec", roughness=0.45, rim_sheen=0.0)

        # Realistic human eye proportion (NOT oversized chibi eyes!)
        eye_r = (0.0155 if is_hero else 0.014) * sc
        for side, sx in (("L", -0.031 * sc), ("R", 0.031 * sc)):
            ep = bpy.data.objects.new(f"{spec.char_id}_Eye_{side}", None)
            bpy.context.scene.collection.objects.link(ep); _tag_char(ep)
            ep.parent = head_pivot; ep.location = (sx, -0.090 * sc, 0.014 * sc)

            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=eye_r)
            scl = bpy.context.active_object; scl.data.materials.append(m_white); set_shade_smooth(scl, True); _tag_char(scl); scl.parent = ep

            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=eye_r * 0.56)
            ir = bpy.context.active_object; ir.data.materials.append(m_iris); set_shade_smooth(ir, True); _tag_char(ir); ir.parent = ep
            ir.location = (0.0, -eye_r * 0.65, 0.0); ir.scale = (1.0, 0.42, 1.0)

            bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=eye_r * 0.30)
            pu = bpy.context.active_object; pu.data.materials.append(m_pupil); _tag_char(pu); pu.parent = ep
            pu.location = (0.0, -eye_r * 0.88, 0.0); pu.scale = (1.0, 0.32, 1.0)

            parts.extend([scl, ir, pu]); eyes[side] = ep

        for side, sx in (("L", -0.032 * sc), ("R", 0.032 * sc)):
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            br = bpy.context.active_object; br.name = f"{spec.char_id}_Brow_{side}"
            br.scale = (0.036 * sc, 0.006 * sc, 0.0055 * sc); br.data.materials.append(m_hair); set_shade_smooth(br, True); _tag_char(br)
            br.parent = head_pivot; br.location = (sx, -0.098 * sc, 0.036 * sc)
            parts.append(br); brows[side] = br

        bpy.ops.mesh.primitive_cube_add(size=1.0)
        mc = bpy.context.active_object; mc.scale = (0.042 * sc, 0.014 * sc, 0.014 * sc); mc.data.materials.append(m_mouth); _tag_char(mc); mc.parent = mouth_pivot
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        mt = bpy.context.active_object; mt.scale = (0.035 * sc, 0.008 * sc, 0.006 * sc); mt.data.materials.append(m_teeth); _tag_char(mt); mt.parent = mouth_pivot
        mt.location = (0.0, -0.003 * sc, 0.003 * sc)
        parts.extend([mc, mt])
    else:
        for side in ("L", "R"):
            ep = bpy.data.objects.new(f"{spec.char_id}_Eye_{side}", None)
            bpy.context.scene.collection.objects.link(ep); _tag_char(ep); ep.parent = head_pivot
            br = bpy.data.objects.new(f"{spec.char_id}_Brow_{side}", None)
            bpy.context.scene.collection.objects.link(br); _tag_char(br); br.parent = head_pivot
            eyes[side] = ep; brows[side] = br

    if add_hair and spec.hair_style != "none" and not spec.hat:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.098 * sc)
        hc = bpy.context.active_object; hc.name = f"{spec.char_id}_HairCap"
        hc.scale = (0.94, 1.06, 0.90 if spec.hair_style == "short" else 1.32)
        hc.data.materials.append(m_hair); set_shade_smooth(hc, False); _tag_char(hc)
        hc.parent = head_pivot; hc.location = (0.0, 0.016 * sc, 0.036 * sc)
        parts.append(hc)
        for idx, (tx, ty, tz, rot_z) in enumerate([(-0.044, -0.078, 0.072, 18), (0.0, -0.086, 0.076, -8), (0.044, -0.076, 0.072, -22)]):
            bpy.ops.mesh.primitive_cone_add(vertices=5, radius1=0.028 * sc, radius2=0.005 * sc, depth=0.068 * sc)
            tuft = bpy.context.active_object; tuft.name = f"{spec.char_id}_HairTuft{idx}"
            tuft.data.materials.append(m_hair); set_shade_smooth(tuft, False); _tag_char(tuft)
            tuft.parent = head_pivot; tuft.location = (tx * sc, ty * sc, tz * sc)
            tuft.rotation_euler = (math.radians(118), 0.0, math.radians(rot_z))
            parts.append(tuft)

    if spec.hat and not skip_hat:
        m_hat = mat_solid(f"MAT_{spec.char_id}_Hat", spec.hat_color, roughness=0.78)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.104 * sc)
        hat_o = bpy.context.active_object; hat_o.name = f"{spec.char_id}_Hat"
        hat_o.scale = (0.96, 1.04, 0.95 if spec.hat == "hood" else 0.65)
        hat_o.data.materials.append(m_hat); set_shade_smooth(hat_o, False); _tag_char(hat_o)
        hat_o.parent = head_pivot; hat_o.location = (0.0, 0.01 * sc, 0.018 * sc if spec.hat == "hood" else 0.074 * sc)
        parts.append(hat_o)
        if spec.hat in ("fbi", "police", "cap"):
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            vs = bpy.context.active_object; vs.scale = (0.165 * sc, 0.12 * sc, 0.015 * sc)
            vs.data.materials.append(mat_solid(f"MAT_{spec.char_id}_Visor", "#111520"))
            _tag_char(vs); vs.parent = head_pivot; vs.location = (0.0, -0.082 * sc, 0.056 * sc)
            parts.append(vs)

    if spec.shades:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        sh = bpy.context.active_object; sh.scale = (0.16 * sc, 0.030 * sc, 0.034 * sc)
        sh.data.materials.append(mat_solid(f"MAT_{spec.char_id}_Shades", "#090b10", roughness=0.22))
        _tag_char(sh); sh.parent = head_pivot; sh.location = (0.0, -0.102 * sc, 0.014 * sc)
        parts.append(sh)

    pb_names = set(arm_obj.data.bones.keys())
    r_bone = next((b for b in ("hand_r", "lowerarm_r", "forearm_R", "LowerArm.R", "mixamorig:RightHand", "wrist.R") if b in pb_names), head_bone_name)
    l_bone = next((b for b in ("hand_l", "lowerarm_l", "forearm_L", "LowerArm.L", "mixamorig:LeftHand", "wrist.L") if b in pb_names), head_bone_name)
    sockets = {}
    for side, bn in (("R", r_bone), ("L", l_bone)):
        sock = bpy.data.objects.new(f"PROP_SOCKET_{spec.char_id}_{side}", None)
        sock.empty_display_type = "SPHERE"; sock.empty_display_size = 0.055
        bpy.context.scene.collection.objects.link(sock)
        parent_bone(sock, bn); sock.location = (0.0, 0.02 * sc, 0.0)
        sockets[side] = sock

    return {"head_pivot": head_pivot, "eyes": eyes, "brows": brows, "mouth": mouth_pivot, "parts": parts, "sockets": sockets}


def _fix_rocketbox_materials(meshes: List, spec: HumanSpec) -> None:
    """Fix Microsoft Rocketbox Blender quirks + optional Hybrid Material Split (photo face/hair + bright solid clothes)."""
    is_hero = spec.tier == "hero"
    from .materials_hybrid import hex_to_rgb
    body_rgb = (*hex_to_rgb(spec.body_color), 1.0)
    legs_rgb = (*hex_to_rgb(spec.legs_color), 1.0)

    for m_obj in meshes:
        set_shade_smooth(m_obj, is_hero)
        for slot in m_obj.material_slots:
            mat = slot.material
            if mat is None:
                continue
            mname = mat.name.lower()
            nt = ensure_material_nodes(mat)
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)

            # Fix Rocketbox `*_opacity` eyelash/shadow overlay materials that render as dark blocks in Cycles
            if mname.endswith("opacity") or "_opacity" in mname:
                nt.nodes.clear()
                out_n = nt.nodes.new("ShaderNodeOutputMaterial")
                tr_n = nt.nodes.new("ShaderNodeBsdfTransparent")
                nt.links.new(tr_n.outputs["BSDF"], out_n.inputs["Surface"])
                continue

            if bsdf is None:
                continue

            is_hair = "hair" in mname
            is_face_or_skin = any(k in mname for k in ("head", "face", "skin", "eye", "teeth", "mouth", "tongue", "hand"))
            is_bottom = any(k in mname for k in ("pant", "jean", "trouser", "leg", "skirt", "short"))
            is_top = any(k in mname for k in ("body", "shirt", "jacket", "suit", "coat", "top", "sweater", "cloth", "uniform", "vest"))

            bsdf.inputs["Roughness"].default_value = 0.88 if is_hair else 0.82
            bsdf.inputs["Metallic"].default_value = 0.0
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.10 if is_hair else 0.18
            if "Alpha" in bsdf.inputs and not is_hair and not bsdf.inputs["Alpha"].is_linked:
                bsdf.inputs["Alpha"].default_value = 1.0

            # Realistic skin: softer roughness + subsurface; keep authored normal maps for fabric/skin detail
            if is_face_or_skin and not is_hair:
                bsdf.inputs["Roughness"].default_value = 0.52
                if "Subsurface Weight" in bsdf.inputs:
                    bsdf.inputs["Subsurface Weight"].default_value = 0.25
                    bsdf.inputs["Subsurface Scale"].default_value = 0.02
                    if "Subsurface Radius" in bsdf.inputs:
                        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.34, 0.18)
                if "Specular IOR Level" in bsdf.inputs:
                    bsdf.inputs["Specular IOR Level"].default_value = 0.4
            for sock_n in ("Metallic",):
                if sock_n in bsdf.inputs:
                    for lk in list(bsdf.inputs[sock_n].links):
                        nt.links.remove(lk)

            # Hybrid Material Split: keep authentic low-res photo face/skin/hair, convert clothes to crisp solid matte!
            if spec.solid_clothes and not is_face_or_skin and not is_hair and (is_top or is_bottom):
                for lk in list(bsdf.inputs["Base Color"].links):
                    nt.links.remove(lk)
                bsdf.inputs["Base Color"].default_value = legs_rgb if is_bottom else body_rgb
            else:
                for node in nt.nodes:
                    if node.type == "TEX_IMAGE":
                        node.interpolation = "Cubic"


def _build_custom_realistic_glb(spec: HumanSpec, glb_path: Path, location: Tuple[float, float, float], rotation_z_deg: float) -> dict:
    """Priority 1: Import Microsoft Rocketbox (.glb/.fbx) or custom realistic-proportion human & stylize to Hybrid PSX."""
    before = set(bpy.data.objects)
    is_fbx = glb_path.suffix.lower() == ".fbx"
    if is_fbx:
        bpy.ops.import_scene.fbx(filepath=str(glb_path), automatic_bone_orientation=True)
        # Relink Rocketbox ../Textures/*.tga files automatically (Microsoft-Rocketbox Issue #2 fix!)
        try:
            search_dir = glb_path.parent.parent if glb_path.parent.name.lower() == "export" else glb_path.parent
            bpy.ops.file.find_missing_files(directory=str(search_dir))
        except Exception:
            pass
    else:
        bpy.ops.import_scene.gltf(filepath=str(glb_path))

    imported = [o for o in bpy.data.objects if o not in before]
    arm_obj = next((o for o in imported if o.type == "ARMATURE"), None)
    all_meshes = [o for o in imported if o.type == "MESH"]
    # Importers add custom bone-shape helpers (e.g. "Icosphere") that are not part of the character: drop them,
    # otherwise they inflate the bounding box (and falsely trip the chibi check / height normalisation).
    meshes = [o for o in all_meshes if o.vertex_groups or any(m.type == "ARMATURE" for m in o.modifiers)] or all_meshes
    removed = [o for o in all_meshes if o not in meshes]
    imported = [o for o in imported if o not in removed]
    for o in removed:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()

    trusted_rig = arm_obj is not None and any(b.startswith("Bip01") for b in arm_obj.data.bones.keys())
    # Enforce strict adult human proportion check — reject stubby mini/chibi assets (Rocketbox rigs are trusted)!
    if arm_obj is None or not meshes or (not trusted_rig and not _is_realistic_human_proportion(meshes)):
        for o in imported:
            bpy.data.objects.remove(o, do_unlink=True)
        raise RuntimeError(f"Asset {glb_path.name} failed realistic human armature/proportion check.")

    is_rocketbox = any(b.startswith("Bip01") for b in arm_obj.data.bones.keys())
    arm_obj.name = f"CHAR_{spec.char_id}"
    for o in imported:
        _tag_char(o)

    # Normalize real height to spec.height & place feet cleanly on ground (measure, scale, re-measure, shift)
    def _z_extent():
        bpy.context.view_layer.update()
        zs = [(o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box]
        return (min(zs), max(zs)) if zs else (0.0, 1.0)

    z_lo, z_hi = _z_extent()
    sc = spec.height / max(0.01, z_hi - z_lo)
    arm_obj.scale = (arm_obj.scale.x * sc, arm_obj.scale.y * sc, arm_obj.scale.z * sc)
    arm_obj.location = (location[0], location[1], arm_obj.location.z)
    z_lo, z_hi = _z_extent()
    arm_obj.location = (location[0], location[1], arm_obj.location.z + (location[2] - z_lo))
    arm_obj["psx_feet_offset"] = float(arm_obj.location.z - location[2])   # dipakai pose_kit (z_of_xy/z_floor)
    print(f"[psxmatch] glb '{spec.char_id}': height {z_hi - z_lo:.2f} m, feet placed at z={location[2]:.2f}")

    # Rocketbox FBX faces -Y natively after import; glTF exports often face +Y -> orient cleanly toward -Y camera
    yaw_offset = 0.0 if (is_fbx and is_rocketbox) else 180.0
    arm_obj.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg + yaw_offset))

    is_hero = spec.tier == "hero"
    _fix_rocketbox_materials(meshes, spec=spec)

    # Find mesh carrying Rocketbox facial blendshapes (AA_VI_* / AK_01..AK_52) for real lip-sync & blinks!
    face_mesh = next((m for m in meshes if m.data and m.data.shape_keys and len(m.data.shape_keys.key_blocks) > 3), meshes[0] if meshes else arm_obj)

    head_bone = _find_head_bone(arm_obj)
    acc = _attach_human_face_and_accessories(
        arm_obj, head_bone, spec, head_center_local=(0.0, 0.0, 0.0), sc=spec.height / 1.76,
        add_face_rig=False, add_hair=False,
    )
    _place_head_pivot_geometric(acc["head_pivot"], meshes, spec, rotation_z_deg)

    # Also update hand sockets to prefer Bip01 L/R Hand when Rocketbox skeleton is present
    bnames = set(arm_obj.data.bones.keys())
    for side, cand_list in (("R", ("Bip01 R Hand", "Bip01_R_Hand")), ("L", ("Bip01 L Hand", "Bip01_L_Hand"))):
        for bn in cand_list:
            if bn in bnames and side in acc["sockets"]:
                acc["sockets"][side].parent_bone = bn
                break

    backend_tag = f"ROCKETBOX_MIT:{glb_path.name}" if is_rocketbox else f"REAL_HUMAN_GLB:{glb_path.name}"
    return {
        "backend": backend_tag,
        "is_rocketbox": is_rocketbox,
        "armature": arm_obj,
        "body_mesh": meshes[0] if meshes else arm_obj,
        "face_mesh": face_mesh,
        "head_pivot": acc["head_pivot"],
        "head": face_mesh,
        "eyes": acc["eyes"],
        "brows": acc["brows"],
        "mouth": acc["mouth"],
        "parts": [*meshes, *acc["parts"]],
        "sockets": acc["sockets"],
        "spec": spec,
    }


def _apply_clothing_zones_to_human(mesh_obj, spec: HumanSpec) -> None:
    """Clothing zones for the sculpted/bare body, painted in the SHADER (object-space masks).

    Per-polygon material zones produced a zig-zag hem/neckline on the skinned mesh. Shader masks give clean
    straight hems, a curved neckline and sleeves ending at the wrists, on a single realistic skin+fabric material.
    """
    from .materials_hybrid import hex_to_rgb
    mat = make_smooth_human_skin_mat(spec.char_id, spec.skin_color, is_hero=(spec.tier == "hero"))
    mat.name = f"MAT_{spec.char_id}_BodyZones"
    mesh = mesh_obj.data
    mesh.materials.clear()
    mesh.materials.append(mat)
    zs = [v.co.z for v in mesh.vertices]
    if not zs:
        return
    z_min, z_max = min(zs), max(zs)
    h = max(0.001, z_max - z_min)

    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base_sock = bsdf.inputs["Base Color"]
    skin_src = base_sock.links[0].from_socket if base_sock.is_linked else None

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    def math_node(op, a=None, b=None):
        n = nt.nodes.new("ShaderNodeMath"); n.operation = op
        if a is not None:
            if hasattr(a, "node"): nt.links.new(a, n.inputs[0])
            else: n.inputs[0].default_value = a
        if b is not None:
            if hasattr(b, "node"): nt.links.new(b, n.inputs[1])
            else: n.inputs[1].default_value = b
        return n.outputs[0]

    zf = math_node("DIVIDE", math_node("SUBTRACT", sep.outputs["Z"], z_min), h)          # 0..1 height fraction
    ax = math_node("ABSOLUTE", sep.outputs["X"])                                         # |x| in metres
    sleeve = h * (0.36 if (spec.shades or spec.tie_color or spec.hat or spec.jacket_collar) else 0.24)
    neck = math_node("ADD", 0.80, math_node("MULTIPLY", math_node("MINIMUM", math_node("DIVIDE", ax, h), 0.07), 0.9))  # curved neckline

    shoe_m = math_node("LESS_THAN", zf, 0.068)
    pants_m = math_node("MULTIPLY", math_node("LESS_THAN", zf, 0.53), math_node("LESS_THAN", ax, h * 0.16))
    shirt_m = math_node("MULTIPLY",
                        math_node("MULTIPLY", math_node("GREATER_THAN", zf, 0.50), math_node("LESS_THAN", zf, neck)),
                        math_node("LESS_THAN", ax, sleeve))
    pants_m = math_node("MULTIPLY", pants_m, math_node("SUBTRACT", 1.0, shirt_m))
    shoe_m = math_node("MULTIPLY", shoe_m, math_node("LESS_THAN", ax, h * 0.16))

    def mix_in(prev, color_hex, mask):
        m = nt.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"
        nt.links.new(mask, m.inputs["Factor"])
        if hasattr(prev, "node"): nt.links.new(prev, m.inputs["A"])
        else: m.inputs["A"].default_value = prev
        m.inputs["B"].default_value = (*hex_to_rgb(color_hex), 1.0)
        return m.outputs["Result"]

    col = skin_src if skin_src is not None else base_sock.default_value
    col = mix_in(col, spec.body_color, shirt_m)
    col = mix_in(col, spec.legs_color, pants_m)
    col = mix_in(col, spec.shoes_color, shoe_m)
    nt.links.new(col, base_sock)

    cloth = math_node("MINIMUM", math_node("ADD", math_node("ADD", shirt_m, pants_m), shoe_m), 1.0)
    rough = math_node("ADD", 0.52, math_node("MULTIPLY", cloth, 0.30))
    nt.links.new(rough, bsdf.inputs["Roughness"])
    if "Subsurface Weight" in bsdf.inputs:
        nt.links.new(math_node("MULTIPLY", math_node("SUBTRACT", 1.0, cloth), 0.2), bsdf.inputs["Subsurface Weight"])
    if "Sheen Weight" in bsdf.inputs:
        nt.links.new(math_node("MULTIPLY", cloth, 0.35), bsdf.inputs["Sheen Weight"])


# Curated MPFB2 CC0 wardrobe (verified in the CI wardrobe gallery). Suits are full outfits (top + trousers).
UNIFORM_ROLES = {"police", "fbi", "swat", "firefighter", "hazmat", "mechanic", "ranger"}
ROLE_WARDROBE: Dict[str, Dict] = {
    "police":       {"suit": "male_elegantsuit01", "shoes": "shoes03"},
    "fbi":          {"suit": "toigo_male_suit_3", "shoes": "shoes03", "hat_asset": "fedora_cocked"},
    "swat":         {"suit": "male_worksuit01", "shoes": "culturalibre_male_boots"},
    "firefighter":  {"suit": "male_worksuit01", "shoes": "culturalibre_male_boots"},
    "hazmat":       {"suit": "male_worksuit01", "shoes": "culturalibre_male_boots"},
    "mechanic":     {"suit": "male_worksuit01", "shoes": "shoes03"},
    "ranger":       {"suit": "male_casualsuit05", "shoes": "culturalibre_male_boots"},
    "doctor":       {"suit": "male_casualsuit06", "shoes": "shoes02"},
    "elder":        {"suit": "male_casualsuit03", "shoes": "shoes02"},
    "casual_man":   {"suit": "male_casualsuit01", "shoes": "shoes03"},
    "casual_woman": {"suit": "female_casualsuit01", "shoes": "shoes06"},
}


def _tint_asset_materials(obj, color_hex: str, strength: float) -> None:
    """Multiply-tint an asset's own textured materials (keeps fabric detail, recolours uniforms)."""
    if strength <= 0.0:
        return
    from .materials_hybrid import hex_to_rgb
    tint = (*hex_to_rgb(color_hex), 1.0)
    for mat in obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        sock = bsdf.inputs["Base Color"]
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = strength
        mix.inputs["B"].default_value = tint
        if sock.is_linked:
            src = sock.links[0].from_socket
            nt.links.new(src, mix.inputs["A"])
        else:
            mix.inputs["A"].default_value = sock.default_value
        nt.links.new(mix.outputs["Result"], sock)


def _try_dress_mpfb_mhclo(basemesh, spec: HumanSpec, mpfb_api: dict) -> List:
    """Dress the MPFB2 human with a CURATED real 3D .mhclo wardrobe (own fabric textures) BEFORE rigging."""
    HS = mpfb_api["HumanService"]
    AS = mpfb_api["AssetService"]
    dressed: List = []
    is_female = spec.gender < 0.45

    def find_asset(section: str, stem: str) -> Optional[str]:
        try:
            assets = AS.list_mhclo_assets(section)
        except Exception:
            return None
        paths = [str(k) for k in (assets.keys() if isinstance(assets, dict) else assets)]
        hits = [pth for pth in paths if Path(pth).stem == stem]
        hits.sort(key=lambda q: (".user" in q, q))  # prefer the primary data dir, accept the .user mirror
        return hits[0] if hits else None

    def add(section: str, stem: str, kind: str, tint: Optional[str] = None, strength: float = 0.0):
        pth = find_asset(section, stem)
        if pth is None:
            print(f"[psxmatch] MPFB asset '{stem}' not found in '{section}' - skipped")
            return None
        try:
            obj = HS.add_mhclo_asset(pth, basemesh, asset_type=section, set_up_rigging=False, interpolate_weights=False)
        except Exception as exc:
            print(f"[psxmatch] MPFB asset '{stem}' failed: {exc}")
            return None
        if obj is None:
            return None
        _tag_char(obj)
        obj["psx_kind"] = kind
        if tint:
            _tint_asset_materials(obj, tint, strength)
        dressed.append(obj)
        return obj

    wr = dict(ROLE_WARDROBE.get(spec.role or "", {}))
    if not wr.get("suit"):
        wr["suit"] = "female_casualsuit01" if is_female else "male_casualsuit02"
    if is_female and wr["suit"].startswith("male_"):
        wr["suit"] = "female_elegantsuit01"
    if not wr.get("shoes"):
        wr["shoes"] = "shoes06" if is_female else "shoes03"

    uniform = (spec.role or "") in UNIFORM_ROLES
    add("clothes", wr["suit"], "suit", spec.body_color, 0.85 if uniform else 0.0)
    add("clothes", wr["shoes"], "shoes", spec.shoes_color, 0.55 if uniform else 0.0)
    if spec.hair_style != "none" and not spec.hat:
        hair = {"bob": "bob01", "long": "long01"}.get(spec.hair_style, "short04" if not is_female else "bob01")
        if spec.age >= 0.7:
            hair = "short04"
        add("hair", hair, "hair")
    if wr.get("hat_asset") and spec.hat:
        add("clothes", wr["hat_asset"], "hat", spec.hat_color, 0.35)
    return dressed


def _build_mpfb_human(spec: HumanSpec, mpfb_api: dict, location: Tuple[float, float, float], rotation_z_deg: float) -> dict:
    """Priority 2: Official CC0 MPFB2 realistic 1:7.8 human + real 3D .mhclo wardrobe + game_engine rig + PSX decimate."""
    HS = mpfb_api["HumanService"]
    TS = mpfb_api["TargetService"]
    HP = mpfb_api["HumanObjectProperties"]

    basemesh = HS.create_human()
    basemesh.name = f"HUMAN_{spec.char_id}"
    _tag_char(basemesh)

    for k, val in (("gender", spec.gender), ("age", spec.age), ("muscle", spec.muscle), ("weight", spec.weight)):
        try:
            HP.set_value(k, float(val), entity_reference=basemesh)
        except Exception:
            pass
    try:
        TS.reapply_macro_details(basemesh)
    except Exception:
        pass

    mhclo_parts = _try_dress_mpfb_mhclo(basemesh, spec, mpfb_api)

    rig_obj = None
    for rig_name in ("game_engine", "default_no_toes", "default"):
        try:
            rig_obj = HS.add_builtin_rig(basemesh, rig_name, import_weights=True)
            if rig_obj is not None:
                break
        except Exception:
            continue
    if rig_obj is None:
        raise RuntimeError("MPFB2 failed to attach built-in rig")

    rig_obj.name = f"CHAR_{spec.char_id}"
    _tag_char(rig_obj)

    for cl in mhclo_parts:
        cl.parent = rig_obj
        mod = cl.modifiers.new("Armature", "ARMATURE")
        mod.object = rig_obj
        try:
            bpy.ops.object.select_all(action="DESELECT")
            cl.select_set(True); rig_obj.select_set(True)
            bpy.context.view_layer.objects.active = rig_obj
            bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        except Exception:
            pass

    bpy.context.view_layer.update()
    pts = [basemesh.matrix_world @ Vector(c) for c in basemesh.bound_box]
    cur_h = max(0.01, max(p.z for p in pts) - min(p.z for p in pts))
    scale_k = spec.height / cur_h
    rig_obj.scale = (scale_k, scale_k, scale_k)
    rig_obj.location = location
    rig_obj["psx_feet_offset"] = 0.0
    rig_obj.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg))

    # Controlled decimate -> ~2.0k-3.4k tris clean PSX/PS2 low-poly realistic human (matches user's T-pose reference!)
    # Realistic detail: keep full MPFB topology for heroes, only a light cut for background NPCs.
    # (Independent heavy decimation of body vs clothes made skin poke through the garments.)
    ratio = spec.decimate_ratio if spec.decimate_ratio is not None else (1.0 if spec.tier == "hero" else 0.7)
    if ratio < 0.999:
        decimate_character_safe(basemesh, ratio=ratio)
        for cl in mhclo_parts:
            decimate_character_safe(cl, ratio=min(1.0, ratio + 0.1))
    set_shade_smooth(basemesh, True)
    for cl in mhclo_parts:
        set_shade_smooth(cl, True)

    if mhclo_parts:
        basemesh.data.materials.clear()
        basemesh.data.materials.append(make_smooth_human_skin_mat(spec.char_id, spec.skin_color, is_hero=(spec.tier == "hero")))
    else:
        _apply_clothing_zones_to_human(basemesh, spec)

    head_bone = _find_head_bone(rig_obj)
    has_hair = any(o.get("psx_kind") == "hair" for o in mhclo_parts)
    has_hat = any(o.get("psx_kind") == "hat" for o in mhclo_parts)
    acc = _attach_human_face_and_accessories(
        rig_obj, head_bone, spec, head_center_local=(0.0, -0.055, 0.0), sc=spec.height / 1.76,
        add_face_rig=True, add_hair=not has_hair, skip_hat=has_hat,
    )
    _place_head_pivot_geometric(acc["head_pivot"], [basemesh], spec, rotation_z_deg)
    return {
        "backend": "MPFB2_REAL_CLOTHED" if mhclo_parts else "MPFB2_REAL",
        "armature": rig_obj,
        "body_mesh": basemesh,
        "head_pivot": acc["head_pivot"],
        "head": basemesh,
        "eyes": acc["eyes"],
        "brows": acc["brows"],
        "mouth": acc["mouth"],
        "parts": [basemesh, *mhclo_parts, *acc["parts"]],
        "sockets": acc["sockets"],
        "spec": spec,
    }


def _build_sculpted_realistic_human(spec: HumanSpec, location: Tuple[float, float, float], rotation_z_deg: float) -> dict:
    """Priority 3 (Offline Guarantee): True 1:7.8 adult anatomical sculpted human (legs = 50% height, head = 12.8% height)."""
    sc = spec.height / 1.76
    is_hero = spec.tier == "hero"
    is_fem = spec.gender < 0.45

    arm_data = bpy.data.armatures.new(f"ARM_{spec.char_id}_Data")
    arm_obj = bpy.data.objects.new(f"CHAR_{spec.char_id}", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    arm_obj.location = location
    arm_obj["psx_feet_offset"] = 0.0
    arm_obj.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg))
    _tag_char(arm_obj)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # True 1:7.8 realistic adult proportions (1.76m tall: pelvis=0.92m, neck=1.47m, head=1.54..1.76m)
    sh_w = (0.172 if is_fem else 0.208)
    hip_w = (0.104 if is_fem else 0.095)

    def add_b(bn, h, t, parent=None):
        b = eb.new(bn)
        b.head = tuple(v * sc for v in h)
        b.tail = tuple(v * sc for v in t)
        if parent is not None:
            b.parent = parent
        return b

    pelvis = add_b("pelvis", (0, 0, 0.92), (0, 0, 1.06))
    spine = add_b("spine", (0, 0, 1.06), (0, 0, 1.44), pelvis)
    neck = add_b("neck", (0, 0, 1.44), (0, 0, 1.54), spine)
    add_b("head", (0, 0, 1.54), (0, 0, 1.76), neck)

    # Natural T/A-pose arms reaching realistic mid-thigh length
    u_arm_L = add_b("upper_arm_L", (-sh_w, 0, 1.42), (-0.31, 0, 1.15), spine)
    add_b("forearm_L", (-0.31, 0, 1.15), (-0.36, -0.02, 0.87), u_arm_L)
    u_arm_R = add_b("upper_arm_R", (sh_w, 0, 1.42), (0.31, 0, 1.15), spine)
    add_b("forearm_R", (0.31, 0, 1.15), (0.36, -0.02, 0.87), u_arm_R)

    # Long realistic adult legs (50% of total body height!)
    thigh_L = add_b("thigh_L", (-hip_w, 0, 0.92), (-0.105, 0, 0.49), pelvis)
    shin_L = add_b("shin_L", (-0.105, 0, 0.49), (-0.105, 0.01, 0.08), thigh_L)
    add_b("foot_L", (-0.105, 0.01, 0.08), (-0.105, -0.15, 0.03), shin_L)

    thigh_R = add_b("thigh_R", (hip_w, 0, 0.92), (0.105, 0, 0.49), pelvis)
    shin_R = add_b("shin_R", (0.105, 0, 0.49), (0.105, 0.01, 0.08), thigh_R)
    add_b("foot_R", (0.105, 0.01, 0.08), (0.105, -0.15, 0.03), shin_R)
    bpy.ops.object.mode_set(mode="OBJECT")

    mesh_data = bpy.data.meshes.new(f"HUMAN_{spec.char_id}_Mesh")
    body_obj = bpy.data.objects.new(f"HUMAN_{spec.char_id}", mesh_data)
    bpy.context.scene.collection.objects.link(body_obj)
    _tag_char(body_obj)

    bm = bmesh.new()
    # Slimmer, taller, realistic 1:7.8 adult anatomical radii
    nodes = [
        (0.0, 0.0, 0.92, 0.140 if is_fem else 0.130, 0.095),  # pelvis
        (0.0, 0.0, 1.09, 0.108 if is_fem else 0.122, 0.086),  # waist
        (0.0, 0.0, 1.31, 0.142 if is_fem else 0.165, 0.105),  # chest
        (0.0, 0.0, 1.44, 0.112, 0.078),                        # collar
        (0.0, 0.0, 1.54, 0.048, 0.048),                        # slender neck
        (0.0, -0.01, 1.65, 0.084, 0.094),                      # realistic adult head (~22cm tall)
        (0.0, 0.0, 1.75, 0.072, 0.078),                        # crown
        (-sh_w, 0.0, 1.42, 0.058, 0.058),
        (-0.31, 0.0, 1.15, 0.042, 0.042),
        (-0.36, -0.02, 0.89, 0.032, 0.030),
        (-0.37, -0.03, 0.80, 0.036, 0.022),
        ( sh_w, 0.0, 1.42, 0.058, 0.058),
        ( 0.31, 0.0, 1.15, 0.042, 0.042),
        ( 0.36, -0.02, 0.89, 0.032, 0.030),
        ( 0.37, -0.03, 0.80, 0.036, 0.022),
        (-hip_w, 0.0, 0.90, 0.076, 0.076),
        (-0.105, 0.0, 0.49, 0.052, 0.052),
        (-0.105, 0.01, 0.09, 0.038, 0.038),
        (-0.105, -0.14, 0.035, 0.046, 0.032),
        ( hip_w, 0.0, 0.90, 0.076, 0.076),
        ( 0.105, 0.0, 0.49, 0.052, 0.052),
        ( 0.105, 0.01, 0.09, 0.038, 0.038),
        ( 0.105, -0.14, 0.035, 0.046, 0.032),
    ]
    verts = [bm.verts.new((x * sc, y * sc, z * sc)) for (x, y, z, _, _) in nodes]
    for a, b in [(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(3,7),(7,8),(8,9),(9,10),(3,11),(11,12),(12,13),(13,14),(0,15),(15,16),(16,17),(17,18),(0,19),(19,20),(20,21),(21,22)]:
        bm.edges.new((verts[a], verts[b]))
    bm.to_mesh(mesh_data); bm.free()

    skin_mod = body_obj.modifiers.new("HumanSkin", "SKIN")
    skin_mod.use_smooth_shade = True; skin_mod.branch_smoothing = 0.32
    for i, (_, _, _, rx, ry) in enumerate(nodes):
        body_obj.data.skin_vertices[0].data[i].radius = (rx * sc, ry * sc)
        if i == 0:
            body_obj.data.skin_vertices[0].data[i].use_root = True

    sub_mod = body_obj.modifiers.new("HumanSmooth", "SUBSURF")
    sub_mod.levels = 2 if is_hero else 1; sub_mod.render_levels = 2 if is_hero else 1
    bpy.context.view_layer.objects.active = body_obj; body_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier="HumanSkin")
    bpy.ops.object.modifier_apply(modifier="HumanSmooth")
    set_shade_smooth(body_obj, is_hero)

    # Body verts are modelled in armature-local space: give the mesh the SAME world transform as the armature
    # before parenting, otherwise it stays at the world origin while bones/head/clothes move to `location`.
    body_obj.location = arm_obj.location
    body_obj.rotation_euler = arm_obj.rotation_euler
    body_obj.parent = arm_obj
    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True); arm_obj.select_set(True); bpy.context.view_layer.objects.active = arm_obj
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    except Exception:
        bpy.ops.object.parent_set(type="ARMATURE_ENVELOPE")

    if not is_hero:
        decimate_character_safe(body_obj, ratio=0.45)

    _apply_clothing_zones_to_human(body_obj, spec)
    extra_clothes = []

    if spec.jacket_collar or spec.tie_color:
        m_jkt = mat_solid(f"MAT_{spec.char_id}_Collar", spec.body_color, roughness=0.80, rim_sheen=0.16)
        for sx in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            lap = bpy.context.active_object; lap.name = f"{spec.char_id}_Lapel_{sx}"
            lap.scale = (0.058 * sc, 0.15 * sc, 0.022 * sc); lap.data.materials.append(m_jkt); _tag_char(lap)
            lap.parent = arm_obj; lap.parent_type = "BONE"; lap.parent_bone = "spine"
            lap.location = (sx * 0.052 * sc, -0.04 * sc, -0.105 * sc)
            lap.rotation_euler = (0.0, 0.0, math.radians(sx * 16))
            extra_clothes.append(lap)
        if spec.tie_color:
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            tie = bpy.context.active_object; tie.name = f"{spec.char_id}_Tie"
            tie.scale = (0.042 * sc, 0.27 * sc, 0.018 * sc); tie.data.materials.append(mat_solid(f"MAT_{spec.char_id}_Tie", spec.tie_color))
            _tag_char(tie); tie.parent = arm_obj; tie.parent_type = "BONE"; tie.parent_bone = "spine"
            tie.location = (0.0, -0.13 * sc, -0.108 * sc)
            extra_clothes.append(tie)

    if spec.belt_color:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        belt = bpy.context.active_object; belt.name = f"{spec.char_id}_Belt"
        belt.scale = (0.28 * sc, 0.045 * sc, 0.20 * sc); belt.data.materials.append(mat_solid(f"MAT_{spec.char_id}_Belt", spec.belt_color))
        _tag_char(belt); belt.parent = arm_obj; belt.parent_type = "BONE"; belt.parent_bone = "pelvis"
        belt.location = (0.0, 0.01 * sc, 0.0)
        extra_clothes.append(belt)

    m_skin = make_smooth_human_skin_mat(f"{spec.char_id}_hands", spec.skin_color, is_hero=is_hero)
    for side in ("L", "R"):
        for fi in range(4):
            bpy.ops.mesh.primitive_cube_add(size=1.0)
            fg = bpy.context.active_object; fg.name = f"{spec.char_id}_Finger_{side}_{fi}"
            fg.scale = (0.012 * sc, 0.052 * sc, 0.012 * sc); fg.data.materials.append(m_skin); _tag_char(fg)
            fg.parent = arm_obj; fg.parent_type = "BONE"; fg.parent_bone = f"forearm_{side}"
            fg.location = (((fi - 1.5) * 0.015) * sc, 0.050 * sc, -0.008 * sc)
            extra_clothes.append(fg)

    acc = _attach_human_face_and_accessories(arm_obj, "head", spec, head_center_local=(0.0, -0.11 * sc, 0.0), sc=sc)
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.017 * sc, radius2=0.006 * sc, depth=0.032 * sc)
    nose = bpy.context.active_object; nose.name = f"{spec.char_id}_Nose"
    nose.data.materials.append(m_skin); set_shade_smooth(nose, is_hero); _tag_char(nose)
    nose.parent = acc["head_pivot"]; nose.location = (0.0, -0.095 * sc, -0.006 * sc); nose.rotation_euler = (math.radians(94), 0.0, 0.0)

    return {
        "backend": "SCULPTED_REAL_HUMAN_1_78",
        "armature": arm_obj,
        "body_mesh": body_obj,
        "head_pivot": acc["head_pivot"],
        "head": body_obj,
        "eyes": acc["eyes"],
        "brows": acc["brows"],
        "mouth": acc["mouth"],
        "parts": [body_obj, nose, *extra_clothes, *acc["parts"]],
        "sockets": acc["sockets"],
        "spec": spec,
    }


def build_real_human(
    spec: HumanSpec,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    project_dir: Optional[Path] = None,
) -> dict:
    """Build a TRUE 1:7.8 adult-proportion human (Custom Realistic GLB -> MPFB2 Clothed -> 1:7.8 Sculpted Human)."""
    if bpy is None:
        raise RuntimeError("build_real_human must run inside Blender.")

    spec = apply_role_defaults(spec)

    # Priority 1: User/Project realistic-proportion human .glb/.fbx (auto-rejects mini/chibi!)
    glb_path = _resolve_realistic_char_glb(spec, project_dir=project_dir)
    if glb_path is not None:
        try:
            rig = _build_custom_realistic_glb(spec, glb_path, location, rotation_z_deg)
            print(f"[psxmatch] Loaded realistic human '{spec.char_id}' <- {glb_path.name}")
            return rig
        except Exception as exc:
            print(f"[psxmatch] Custom GLB human skipped for '{spec.char_id}': {exc}")

    # Priority 2: Official CC0 MPFB2 realistic human + real 3D .mhclo wardrobe (suits, shirts, pants, hair01, hats, glasses)
    if spec.prefer_mpfb:
        mpfb_api = _try_import_mpfb()
        if mpfb_api is not None:
            try:
                rig = _build_mpfb_human(spec, mpfb_api, location, rotation_z_deg)
                print(f"[psxmatch] Built MPFB2 realistic 1:7.8 human '{spec.char_id}' ({rig['backend']})")
                return rig
            except Exception as exc:
                print(f"[psxmatch] MPFB2 fallback for '{spec.char_id}': {exc}")

    # Priority 3: True 1:7.8 adult anatomical sculpted human
    return _build_sculpted_realistic_human(spec, location, rotation_z_deg)
