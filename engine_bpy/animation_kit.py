"""Expressive 3D Animation, Word-Synced Lip-Sync & Comedic Visual Gag Kit (psxmatch v30).

Bridges the gap from "static low-poly figures" to lively animated storytelling:
- `sync_lipsync_from_words()`: Drives 3D mouth open/wide + head speech bob + automatic eye blinks from work/words.json!
- `set_expression()`: Instant facial acting (`neutral`, `shock`, `angry`, `smirk`, `worried`, `happy`).
- `track_eyes_to()`: Makes 3D eyeballs track camera or any 3D clue prop.
- `animate_walk_path()`: Zero-foot-sliding walk/sprint cycle matched to real travelled distance + comic dust puffs.
- `animate_act()`: Rich acting presets (`idle`, `talk_gestures`, `sprint_in_place`, `drive_steer`, `brush_teeth`,
  `chill_chair`, `point_reveal`, `hold_up_clue`, `panic_flail`, `cheer_jump`).
- Visual Gag Builders: `spawn_corkboard_conspiracy()`, `spawn_flying_papers()`, `spawn_exploded_room_gag()`,
  `spawn_crowd_swarm()`, `spawn_conveyor_belt()`, `spawn_traffic_cam_street()`.
"""

import json
import math
from pathlib import Path
from typing import Tuple, Optional, List, Dict

try:
    import bpy
except ImportError:
    bpy = None

from .materials_hybrid import mat_solid, mat_photo_bilinear
from .lighting_volumetric import spawn_light_cone, spawn_glow_halo
from .rig_lowpoly import CharAppearance, build_lowpoly_character


# Universal bone alias map so animations work identically on MPFB2 (game_engine / default_no_toes) & Sculpted Human rigs!
_BONE_ALIASES = {
    "pelvis":      ("Bip01 Pelvis", "Bip01_Pelvis", "pelvis", "root", "Hips", "hips", "mixamorig:Hips"),
    "spine":       ("Bip01 Spine1", "Bip01_Spine1", "Bip01 Spine", "Bip01_Spine", "spine", "spine_02", "spine_01", "Spine", "mixamorig:Spine"),
    "head":        ("Bip01 Head", "Bip01_Head", "head", "Head", "head.x", "mixamorig:Head"),
    "upper_arm_L": ("Bip01 L UpperArm", "Bip01_L_UpperArm", "upper_arm_L", "upperarm_l", "UpperArm.L", "LeftArm", "mixamorig:LeftArm"),
    "forearm_L":   ("Bip01 L Forearm", "Bip01_L_Forearm", "forearm_L", "lowerarm_l", "LowerArm.L", "LeftForeArm", "mixamorig:LeftForeArm"),
    "upper_arm_R": ("Bip01 R UpperArm", "Bip01_R_UpperArm", "upper_arm_R", "upperarm_r", "UpperArm.R", "RightArm", "mixamorig:RightArm"),
    "forearm_R":   ("Bip01 R Forearm", "Bip01_R_Forearm", "forearm_R", "lowerarm_r", "LowerArm.R", "RightForeArm", "mixamorig:RightForeArm"),
    "thigh_L":     ("Bip01 L Thigh", "Bip01_L_Thigh", "thigh_L", "thigh_l", "UpperLeg.L", "LeftUpLeg", "mixamorig:LeftUpLeg"),
    "shin_L":      ("Bip01 L Calf", "Bip01_L_Calf", "shin_L", "calf_l", "LowerLeg.L", "LeftLeg", "mixamorig:LeftLeg"),
    "thigh_R":     ("Bip01 R Thigh", "Bip01_R_Thigh", "thigh_R", "thigh_r", "UpperLeg.R", "RightUpLeg", "mixamorig:RightUpLeg"),
    "shin_R":      ("Bip01 R Calf", "Bip01_R_Calf", "shin_R", "calf_r", "LowerLeg.R", "RightLeg", "mixamorig:RightLeg"),
}


def _find_shape_key(rig: dict, *patterns: str):
    """Find a Rocketbox Oculus (`AA_VI_*`) or ARKit (`AK_*` / `jawOpen` / `eyeBlink*`) shape key on the character."""
    candidates = []
    if rig.get("face_mesh") is not None:
        candidates.append(rig["face_mesh"])
    for p in rig.get("parts", []):
        if p not in candidates:
            candidates.append(p)
    for obj in candidates:
        if getattr(obj, "type", None) != "MESH" or not obj.data or not obj.data.shape_keys:
            continue
        kbs = obj.data.shape_keys.key_blocks
        for pat in patterns:
            low = pat.lower()
            for kb in kbs:
                if low in kb.name.lower():
                    return kb
    return None


def apply_rocketbox_mocap(rig: dict, anim_path: str, frame_start: int = 0, repeat: float = 3.0) -> bool:
    """Import a shared Microsoft Rocketbox .glb or .fbx mocap clip and apply its Action onto the character's Bip01 rig."""
    if bpy is None:
        return False
    p = Path(anim_path)
    if not p.exists():
        return False
    arm = rig["armature"]
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)

    if p.suffix.lower() == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(p), automatic_bone_orientation=True)
    else:
        bpy.ops.import_scene.gltf(filepath=str(p))

    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    new_acts = [a for a in bpy.data.actions if a not in before_acts]

    # Remove temporary imported skeleton/meshes; keep only the imported Action!
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)

    if not new_acts:
        return False
    act = new_acts[0]
    if arm.animation_data is None:
        arm.animation_data_create()
    track = arm.animation_data.nla_tracks.new()
    track.name = f"RB_Mocap_{p.stem}_{frame_start}"
    strip = track.strips.new(act.name, int(frame_start), act)
    strip.repeat = repeat
    return True


def play_glb_action(rig: dict, clip_substring: str, frame_start: int = 0, repeat: float = 4.0) -> bool:
    """Play a built-in animation clip shipped inside a CC0 rigged .glb (e.g. 'walk', 'sprint', 'idle', 'sit')."""
    if bpy is None:
        return False
    arm = rig["armature"]
    low = clip_substring.lower()
    chosen = next((a for a in bpy.data.actions if low in a.name.lower()), None)
    if chosen is None:
        return False
    if arm.animation_data is None:
        arm.animation_data_create()
    track = arm.animation_data.nla_tracks.new()
    track.name = f"GLB_{chosen.name}_{frame_start}"
    strip = track.strips.new(chosen.name, int(frame_start), chosen)
    strip.repeat = repeat
    return True


def _pb(arm, canonical: str):
    pb = arm.pose.bones
    for cand in _BONE_ALIASES.get(canonical, (canonical,)):
        if cand in pb:
            return pb[cand]
    return None


def _set_rot(arm, canonical: str, x=None, y=None, z=None):
    b = _pb(arm, canonical)
    if b is None:
        return
    b.rotation_mode = "XYZ"
    if x is not None: b.rotation_euler.x = x
    if y is not None: b.rotation_euler.y = y
    if z is not None: b.rotation_euler.z = z


def _set_loc_z(arm, canonical: str, z: float):
    b = _pb(arm, canonical)
    if b is not None:
        b.location.z = z

# ---------------------------------------------------------------- 1. FACIAL ACTING & WORD-SYNCED LIP-SYNC
def track_eyes_to(rig: dict, target_obj) -> None:
    """Aim the character's 3D eyeballs cleanly toward a camera or 3D prop target."""
    if bpy is None or target_obj is None:
        return
    for side in ("L", "R"):
        ep = rig["eyes"][side]
        c = ep.constraints.new(type="TRACK_TO")
        c.name = f"EyeTrack_{target_obj.name}"
        c.target = target_obj
        c.track_axis = "TRACK_NEGATIVE_Y"
        c.up_axis = "UP_Z"


def set_expression(rig: dict, expr: str, frame: int) -> None:
    """Keyframe 3D eyebrow angle/height & eye/mouth posture (`neutral`, `shock`, `angry`, `smirk`, `worried`, `happy`)."""
    if bpy is None:
        return
    sc = rig["spec"].height / 1.72
    bl, br = rig["brows"]["L"], rig["brows"]["R"]
    mouth = rig["mouth"]
    el, er = rig["eyes"]["L"], rig["eyes"]["R"]

    cfg = {
        "neutral": (0.068, 0.0,   0.0,   1.0, (1.0, 1.0, 0.65)),
        "shock":   (0.082, 0.12, -0.12,  1.25,(0.85, 1.0, 2.2)),
        "angry":   (0.060, -0.28, 0.28,  0.92,(1.15, 1.0, 0.55)),
        "worried": (0.075, 0.26, -0.26,  1.08,(0.90, 1.0, 0.70)),
        "smirk":   (0.071, 0.14, -0.05,  1.0, (1.28, 1.0, 0.75)),
        "happy":   (0.076, 0.08, -0.08,  1.05,(1.35, 1.0, 1.25)),
    }.get(expr, (0.068, 0.0, 0.0, 1.0, (1.0, 1.0, 0.65)))

    bz, rot_l, rot_r, eye_s, m_scale = cfg
    bl.location.z = bz * sc; br.location.z = bz * sc
    bl.rotation_euler.y = rot_l; br.rotation_euler.y = rot_r
    el.scale = (eye_s, eye_s, eye_s); er.scale = (eye_s, eye_s, eye_s)
    mouth.scale = m_scale

    for o in (bl, br):
        o.keyframe_insert(data_path="location", frame=frame)
        o.keyframe_insert(data_path="rotation_euler", frame=frame)
    for o in (el, er, mouth):
        o.keyframe_insert(data_path="scale", frame=frame)


def animate_blinks(rig: dict, frame_start: int, frame_end: int, period: int = 84, offset: int = 12) -> None:
    """Insert crisp natural 4-frame eye blinks using Rocketbox ARKit blendshapes when present, or 3D eye scales."""
    if bpy is None:
        return
    sk_l = _find_shape_key(rig, "eyeBlinkLeft", "AK_01", "blink_l", "eyes_closed")
    sk_r = _find_shape_key(rig, "eyeBlinkRight", "AK_02", "blink_r", "eyes_closed")
    f = frame_start + offset
    if sk_l is not None:
        while f < frame_end - 4:
            for fr_i, val in ((f, 0.0), (f + 2, 0.95), (f + 4, 0.0)):
                sk_l.value = val; sk_l.keyframe_insert(data_path="value", frame=fr_i)
                if sk_r is not None and sk_r != sk_l:
                    sk_r.value = val; sk_r.keyframe_insert(data_path="value", frame=fr_i)
            f += period
        return

    el, er = rig["eyes"]["L"], rig["eyes"]["R"]
    while f < frame_end - 4:
        for fr_i, zs in ((f, 1.0), (f + 2, 0.08), (f + 4, 1.0)):
            el.scale.z = zs; er.scale.z = zs
            el.keyframe_insert(data_path="scale", frame=fr_i)
            er.keyframe_insert(data_path="scale", frame=fr_i)
        f += period


def sync_lipsync_from_words(
    rig: dict,
    words_json_path: str,
    frame_start: int,
    frame_end: int,
    fps: int = 30,
    head_bob: bool = True,
) -> int:
    """Read work/words.json and drive 3D mouth shapes + subtle head emphasis nods in exact sync with speech."""
    if bpy is None:
        return 0
    p = Path(words_json_path)
    if not p.exists():
        return 0

    raw = json.loads(p.read_text(encoding="utf-8"))
    words = raw if isinstance(raw, list) else raw.get("words", [])
    mouth = rig["mouth"]
    pb_head = _pb(rig["armature"], "head")

    count = 0
    for idx, item in enumerate(words):
        w = str(item.get("w") or item.get("word") or "").lower()
        s_t = float(item.get("s") if "s" in item else item.get("start", 0.0))
        e_t = float(item.get("e") if "e" in item else item.get("end", s_t + 0.15))
        fa = int(round(s_t * fps))
        fb = max(fa + 2, int(round(e_t * fps)))
        if fb < frame_start or fa > frame_end:
            continue

        mid = (fa + fb) // 2
        # Priority 1: Drive real Microsoft Rocketbox Oculus LipSync / ARKit facial shape keys!
        sk_aa = _find_shape_key(rig, "AA_VI_aa", "viseme_aa", "jawOpen", "AK_17")
        sk_oh = _find_shape_key(rig, "AA_VI_oh", "AA_VI_ou", "viseme_O", "mouthFunnel", "AK_22")
        sk_ee = _find_shape_key(rig, "AA_VI_ee", "viseme_E", "mouthSmile", "AK_38")
        if sk_aa is not None or sk_oh is not None:
            target_sk = sk_oh if (any(v in w for v in ("o", "u")) and sk_oh is not None) else (sk_ee if (any(v in w for v in ("i", "e")) and sk_ee is not None) else (sk_aa or sk_oh))
            for fr_i, val in ((max(frame_start, fa), 0.0), (mid, 0.78), (min(frame_end, fb), 0.0)):
                target_sk.value = val
                target_sk.keyframe_insert(data_path="value", frame=fr_i)
        else:
            # Fallback: 3D sculpted mouth pivot scale
            if any(v in w for v in ("o", "u")):
                open_sc = (0.78, 1.0, 1.85)
            elif any(v in w for v in ("a", "e")):
                open_sc = (1.18, 1.0, 1.75)
            else:
                open_sc = (1.10, 1.0, 1.20)
            mouth.scale = (1.0, 1.0, 0.45); mouth.keyframe_insert(data_path="scale", frame=max(frame_start, fa))
            mouth.scale = open_sc; mouth.keyframe_insert(data_path="scale", frame=mid)
            mouth.scale = (1.0, 1.0, 0.45); mouth.keyframe_insert(data_path="scale", frame=min(frame_end, fb))

        if head_bob and pb_head is not None and idx % 3 == 0:
            pb_head.rotation_mode = "XYZ"
            pb_head.rotation_euler.x = 0.08
            pb_head.keyframe_insert(data_path="rotation_euler", frame=mid)
            pb_head.rotation_euler.x = 0.0
            pb_head.keyframe_insert(data_path="rotation_euler", frame=min(frame_end, fb + 3))
        count += 1
    return count


# ---------------------------------------------------------------- 2. STRIDE-MATCHED WALK / SPRINT & ACTING
def spawn_dust_puff(location: Tuple[float, float, float], frame_pop: int, color_hex: str = "#d6c8ad"):
    """Quick 10-frame comedic dust puff at sprinting feet (matches 00:04 sprint beat)."""
    if bpy is None:
        return None
    m = mat_solid("MAT_ComicDust", color_hex)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.16, location=location)
    p = bpy.context.active_object
    p.data.materials.append(m)
    if hasattr(p, "visible_shadow"):
        p.visible_shadow = False

    for fr_i, sc, dz in ((max(0, frame_pop - 1), 0.001, 0.0), (frame_pop + 2, 1.1, 0.12), (frame_pop + 9, 0.001, 0.28)):
        p.scale = (sc, sc, sc)
        p.location = (location[0], location[1], location[2] + dz)
        p.keyframe_insert(data_path="scale", frame=fr_i)
        p.keyframe_insert(data_path="location", frame=fr_i)
    return p


def animate_walk_path(
    rig: dict,
    start_xy: Tuple[float, float],
    end_xy: Tuple[float, float],
    frame_a: int,
    frame_b: int,
    z_floor: float = 0.0,
    sprint: bool = False,
    dust_puffs: bool = True,
) -> None:
    """Zero-slide walk/sprint cycle compatible with both MPFB2 & Sculpted Human rigs."""
    if bpy is None or frame_b <= frame_a:
        return
    arm = rig["armature"]
    pb = arm.pose.bones
    dx, dy = end_xy[0] - start_xy[0], end_xy[1] - start_xy[1]
    dist = math.hypot(dx, dy)
    yaw = math.atan2(dx, -dy) if dist > 1e-4 else arm.rotation_euler.z
    arm.rotation_euler = (0.0, 0.0, yaw)
    arm.keyframe_insert(data_path="rotation_euler", frame=frame_a)

    stride_m = 0.95 if sprint else 0.72
    amp = 0.78 if sprint else 0.44
    step = 3 if sprint else 4
    last_puff = -99

    for f in range(frame_a, frame_b + 1, step):
        u = (f - frame_a) / float(max(1, frame_b - frame_a))
        x = start_xy[0] + dx * u
        y = start_xy[1] + dy * u
        arm.location = (x, y, z_floor)
        arm.keyframe_insert(data_path="location", frame=f)

        phase = (dist * u / stride_m) * math.pi
        for b in pb:
            b.rotation_mode = "XYZ"
            b.rotation_euler = (0.0, 0.0, 0.0)
            b.location = (0.0, 0.0, 0.0)

        _set_loc_z(arm, "pelvis", abs(math.sin(phase)) * (0.08 if sprint else 0.028))
        _set_rot(arm, "spine", x=0.22 if sprint else 0.05)
        _set_rot(arm, "thigh_L", x=math.sin(phase) * amp)
        _set_rot(arm, "thigh_R", x=-math.sin(phase) * amp)
        _set_rot(arm, "shin_L", x=max(0.0, -math.cos(phase)) * amp * 0.85)
        _set_rot(arm, "shin_R", x=max(0.0, math.cos(phase)) * amp * 0.85)
        _set_rot(arm, "upper_arm_L", x=-math.sin(phase) * amp * 0.80)
        _set_rot(arm, "upper_arm_R", x=math.sin(phase) * amp * 0.80)
        _set_rot(arm, "forearm_L", x=-0.62 if sprint else -0.26)
        _set_rot(arm, "forearm_R", x=-0.62 if sprint else -0.26)

        for b in pb:
            b.keyframe_insert(data_path="rotation_euler", frame=f)
            b.keyframe_insert(data_path="location", frame=f)

        if sprint and dust_puffs and (f - last_puff >= 9):
            spawn_dust_puff((x, y, z_floor + 0.08), frame_pop=f)
            last_puff = f


def animate_act(rig: dict, act_name: str, frame_a: int, frame_b: int, fps: int = 30) -> None:
    """Rich comedic & dramatic acting presets compatible with MPFB2 & Sculpted Human rigs."""
    if bpy is None or frame_b <= frame_a:
        return
    arm = rig["armature"]
    pb = arm.pose.bones
    step = 4 if act_name in ("sprint_in_place", "panic_flail", "cheer_jump", "brush_teeth") else 6

    for f in range(frame_a, frame_b + 1, step):
        t = (f - frame_a) / float(fps)
        for b in pb:
            b.rotation_mode = "XYZ"
            b.rotation_euler = (0.0, 0.0, 0.0)
            b.location = (0.0, 0.0, 0.0)

        if act_name == "idle":
            _set_rot(arm, "spine", x=math.sin(t * 2.2) * 0.03)
            _set_rot(arm, "head", z=math.sin(t * 1.4) * 0.08)
        elif act_name == "talk_gestures":
            _set_rot(arm, "spine", x=math.sin(t * 3.0) * 0.04)
            _set_rot(arm, "upper_arm_R", x=-0.75 + math.sin(t * 5.2) * 0.24)
            _set_rot(arm, "forearm_R", x=-0.52 + math.cos(t * 5.2) * 0.20)
            _set_rot(arm, "upper_arm_L", x=-0.42 + math.cos(t * 3.8) * 0.16)
            _set_rot(arm, "forearm_L", x=-0.42)
        elif act_name == "hold_up_clue":
            _set_rot(arm, "upper_arm_R", x=-1.32 + math.sin(t * 2.8) * 0.05)
            _set_rot(arm, "forearm_R", x=-0.32)
            _set_rot(arm, "head", x=0.06)
        elif act_name == "point_reveal":
            _set_rot(arm, "spine", x=0.14)
            _set_rot(arm, "upper_arm_R", x=-1.45)
            _set_rot(arm, "forearm_R", x=-0.10)
        elif act_name == "drive_steer":
            _set_loc_z(arm, "pelvis", -0.35)
            _set_rot(arm, "thigh_L", x=-1.45); _set_rot(arm, "thigh_R", x=-1.45)
            _set_rot(arm, "shin_L", x=1.35); _set_rot(arm, "shin_R", x=1.35)
            steer = math.sin(t * 4.2) * 0.22
            _set_rot(arm, "upper_arm_L", x=-1.15 + steer)
            _set_rot(arm, "upper_arm_R", x=-1.15 - steer)
            _set_rot(arm, "forearm_L", x=-0.35); _set_rot(arm, "forearm_R", x=-0.35)
        elif act_name == "brush_teeth":
            _set_rot(arm, "upper_arm_R", x=-1.35)
            _set_rot(arm, "forearm_R", x=-0.95, z=math.sin(t * 16.0) * 0.22)
        elif act_name == "chill_chair":
            _set_loc_z(arm, "pelvis", -0.42)
            _set_rot(arm, "spine", x=-0.20)
            _set_rot(arm, "thigh_L", x=-1.30); _set_rot(arm, "thigh_R", x=-1.30)
            _set_rot(arm, "shin_L", x=1.15); _set_rot(arm, "shin_R", x=1.15)
            _set_rot(arm, "upper_arm_R", x=-0.85 + math.sin(t * 2.0) * 0.14)
            _set_rot(arm, "forearm_R", x=-0.62)
        elif act_name == "panic_flail":
            _set_loc_z(arm, "pelvis", abs(math.sin(t * 11.0)) * 0.08)
            _set_rot(arm, "upper_arm_L", z=1.9 + math.sin(t * 14.0) * 0.32)
            _set_rot(arm, "upper_arm_R", z=-1.9 - math.sin(t * 14.0) * 0.32)
            _set_rot(arm, "head", z=math.sin(t * 10.0) * 0.22)
        elif act_name == "cheer_jump":
            _set_loc_z(arm, "pelvis", abs(math.sin(t * 7.5)) * 0.22)
            _set_rot(arm, "upper_arm_L", z=2.5 + math.sin(t * 9.0) * 0.16)
            _set_rot(arm, "upper_arm_R", z=-2.5 - math.sin(t * 9.0) * 0.16)
        elif act_name == "sprint_in_place":
            ph = t * 10.5
            _set_loc_z(arm, "pelvis", abs(math.sin(ph)) * 0.08)
            _set_rot(arm, "spine", x=0.22)
            _set_rot(arm, "thigh_L", x=math.sin(ph) * 0.80)
            _set_rot(arm, "thigh_R", x=-math.sin(ph) * 0.80)
            _set_rot(arm, "shin_L", x=max(0.0, -math.cos(ph)) * 0.78)
            _set_rot(arm, "shin_R", x=max(0.0, math.cos(ph)) * 0.78)
            _set_rot(arm, "upper_arm_L", x=-math.sin(ph) * 0.72)
            _set_rot(arm, "upper_arm_R", x=math.sin(ph) * 0.72)

        for b in pb:
            b.keyframe_insert(data_path="rotation_euler", frame=f)
            b.keyframe_insert(data_path="location", frame=f)


# ---------------------------------------------------------------- 3. SIGNATURE HYBRID COMEDIC VISUAL GAGS
def spawn_corkboard_conspiracy(
    name: str = "Corkboard",
    location: Tuple[float, float, float] = (0.0, 4.0, 2.2),
    size_wh: Tuple[float, float] = (5.2, 3.0),
    camera_obj=None,
) -> dict:
    """Detective corkboard with pinned photo cards, central glowing clue, and red conspiracy yarn strings."""
    if bpy is None:
        raise RuntimeError("spawn_corkboard_conspiracy must run inside Blender.")

    root = bpy.data.objects.new(name, None)
    root.location = location
    bpy.context.scene.collection.objects.link(root)

    m_cork = mat_photo_bilinear(f"MAT_{name}_Cork", style="dirt", base_hex="#a67c52", tile=(3.0, 2.0))
    m_frame = mat_solid(f"MAT_{name}_Frame", "#4e3422")
    m_card = mat_solid(f"MAT_{name}_Card", "#f0ede4")
    m_yarn = mat_solid(f"MAT_{name}_Yarn", "#e62429", unlit=True, emissive_hex="#ff3036", emissive_strength=1.8)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    board = bpy.context.active_object
    board.scale = (size_wh[0], 0.14, size_wh[1]); board.data.materials.append(m_cork); board.parent = root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.04, 0))
    frame = bpy.context.active_object
    frame.scale = (size_wh[0] + 0.25, 0.10, size_wh[1] + 0.25); frame.data.materials.append(m_frame); frame.parent = root

    # Central glowing clue card
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, -0.09, 0))
    center_card = bpy.context.active_object
    center_card.scale = (0.85, 0.02, 1.05)
    center_card.data.materials.append(mat_solid(f"MAT_{name}_Center", "#ffffff", unlit=True, emissive_hex="#fff6d6", emissive_strength=1.6))
    center_card.parent = root

    # Pinned outer cards + connecting red yarn beams
    card_pts = [(-1.8, 0.8), (-1.9, -0.5), (-1.1, -0.9), (1.7, 0.85), (1.9, -0.35), (1.1, -0.85), (-0.9, 0.95), (0.95, 0.92)]
    for i, (cx, cz) in enumerate(card_pts):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, -0.09, cz), rotation=(0, (i % 3 - 1) * 0.12, 0))
        c = bpy.context.active_object; c.scale = (0.58, 0.02, 0.44); c.data.materials.append(m_card); c.parent = root

        # Red yarn string from center to card
        dist = math.hypot(cx, cz)
        ang = math.atan2(cz, cx)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx / 2.0, -0.11, cz / 2.0), rotation=(0, -ang, 0))
        yarn = bpy.context.active_object; yarn.scale = (dist, 0.015, 0.025); yarn.data.materials.append(m_yarn); yarn.parent = root

    glow = spawn_glow_halo(f"{name}_Glow", location=(location[0], location[1] - 0.25, location[2]), color_hex="#fff0c2", size=2.1, strength=1.8, camera_obj=camera_obj)
    return {"root": root, "glow": glow}


def spawn_flying_papers(
    name: str = "FlyingPapers",
    center: Tuple[float, float, float] = (0.0, 0.0, 2.0),
    count: int = 24,
    frame_start: int = 0,
    frame_end: int = 180,
    color_hex: str = "#f2eee6",
) -> List:
    """Animated tumbling envelopes / documents / bills filling air space dynamically."""
    if bpy is None:
        return []
    m = mat_solid(f"MAT_{name}", color_hex)
    papers = []
    for i in range(count):
        a0 = (i * 2.39996)
        r = 0.6 + (i % 6) * 0.48
        z0 = center[2] + ((i % 7) - 3) * 0.45
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center[0] + math.cos(a0) * r, center[1] + math.sin(a0) * r, z0))
        o = bpy.context.active_object
        o.name = f"{name}_{i:02d}"
        o.scale = (0.28, 0.18, 0.008)
        o.data.materials.append(m)
        for f in range(frame_start, frame_end + 1, 6):
            t = (f - frame_start) / 30.0
            o.location = (
                center[0] + math.cos(a0 + t * 0.9) * r,
                center[1] + math.sin(a0 + t * 0.9) * r,
                center[2] + ((z0 - center[2] - t * 0.75 + 2.5) % 5.0) - 2.0,
            )
            o.rotation_euler = (t * 2.1 + i, t * 1.6 - i, t * 1.1)
            o.keyframe_insert(data_path="location", frame=f)
            o.keyframe_insert(data_path="rotation_euler", frame=f)
        papers.append(o)
    return papers


def spawn_crowd_swarm(
    prefix: str = "FBI",
    count: int = 8,
    row_y: float = 2.5,
    span_x: float = 8.0,
    frame_start: int = 0,
    frame_end: int = 180,
    uniform_hex: str = "#1f325e",
    hat: str = "fbi",
) -> List[dict]:
    """Build a lively row/swarm of low-poly NPCs (FBI/police/citizens) with offset idle/sprint animations."""
    if bpy is None:
        return []
    rigs = []
    for i in range(count):
        x = -span_x / 2.0 + (span_x * i / max(1, count - 1))
        y = row_y + ((i % 3) - 1) * 0.55
        spec = CharAppearance(
            char_id=f"{prefix}_{i:02d}",
            tier="npc",
            body_color=uniform_hex,
            legs_color="#16213d",
            shoes_color="#121216",
            hat=hat,
            hat_color="#18264a",
            shades=True,
            tie_color="#141418",
        )
        rig = build_lowpoly_character(spec, location=(x, y, 0.0), rotation_z_deg=(i % 3 - 1) * 10.0)
        animate_act(rig, "sprint_in_place" if i % 2 == 0 else "panic_flail", frame_start + (i % 5), frame_end)
        rigs.append(rig)
    return rigs


def spawn_exploded_room_gag(
    name: str = "ExplodedHouse",
    center: Tuple[float, float, float] = (0.0, 2.0, 0.0),
    frame_start: int = 0,
    frame_end: int = 120,
) -> List:
    """Surreal comedy gag: walls, door, TV, furniture lift & float upward while Hero chills below (01:32 vibe)."""
    if bpy is None:
        return []
    items_cfg = [
        ("WallA", (-1.1, 0.0, 1.5), (2.2, 0.14, 1.6), "#e8dfb8"),
        ("WallB", (1.2, 0.4, 2.6),  (2.0, 0.14, 1.5), "#e8dfb8"),
        ("Door",  (-0.8, -0.3, 1.8),(0.95, 0.08, 1.9),"#9e2d24"),
        ("TV",    (0.7, -0.2, 2.1), (0.75, 0.45, 0.55),"#2e333d"),
        ("Crate", (1.4, -0.4, 1.4), (0.65, 0.65, 0.65),"#a87644"),
    ]
    objs = []
    for idx, (label, off, scl, col) in enumerate(items_cfg):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center[0] + off[0], center[1] + off[1], center[2] + off[2]))
        o = bpy.context.active_object
        o.name = f"{name}_{label}"
        o.scale = scl
        o.data.materials.append(mat_solid(f"MAT_{name}_{label}", col))
        for f in (frame_start, (frame_start + frame_end) // 2, frame_end):
            t = (f - frame_start) / float(max(1, frame_end - frame_start))
            o.location.z = center[2] + off[2] + t * (1.2 + idx * 0.25)
            o.rotation_euler = (t * 0.45 * (1 if idx % 2 else -1), t * 0.35, t * 0.5)
            o.keyframe_insert(data_path="location", frame=f)
            o.keyframe_insert(data_path="rotation_euler", frame=f)
        objs.append(o)
    return objs


def spawn_traffic_cam_street(
    name: str = "CityStreet",
    length: float = 26.0,
    width: float = 7.5,
    frame_start: int = 0,
    frame_end: int = 120,
) -> dict:
    """High-energy city avenue with moving low-poly cars + glowing fake-volumetric traffic camera beams (00:44 vibe)."""
    if bpy is None:
        return {}
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)

    m_road = mat_photo_bilinear(f"MAT_{name}_Road", style="concrete", base_hex="#2d313a", tile=(2.0, 8.0))
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, 0, 0))
    road = bpy.context.active_object; road.scale = (width, length, 1.0); road.data.materials.append(m_road); road.parent = root

    # Moving solid-color low-poly cars
    car_cols = ["#38a8e8", "#e8c426", "#d93b34", "#48b86a", "#e6e8f0"]
    cars = []
    for i, col in enumerate(car_cols):
        lane_x = -1.8 if i % 2 == 0 else 1.8
        y0 = -length * 0.4 + i * 3.5
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lane_x, y0, 0.55))
        c = bpy.context.active_object; c.name = f"{name}_Car{i}"; c.scale = (1.5, 3.0, 1.0)
        c.data.materials.append(mat_solid(f"MAT_{name}_Car{i}", col)); c.parent = root
        c.location.y = y0; c.keyframe_insert(data_path="location", frame=frame_start)
        c.location.y = y0 + (12.0 if i % 2 == 0 else -12.0); c.keyframe_insert(data_path="location", frame=frame_end)
        cars.append(c)

    # Fake volumetric traffic camera light cones along both sides
    cones = []
    for side in (-1, 1):
        for cy in (-5.0, 1.0, 7.0):
            cone = spawn_light_cone(
                f"{name}_CamBeam_{side}_{int(cy)}",
                location=(side * (width * 0.48), cy, 4.2),
                rotation_deg=(0.0, side * 38.0, 0.0),
                color_hex="#ffe299",
                radius_bottom=2.1,
                length=5.5,
                strength=1.5,
            )
            cone.parent = root
            cones.append(cone)
    return {"root": root, "cars": cars, "cones": cones}
