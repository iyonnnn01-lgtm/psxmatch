"""Unified Realistic-Proportion 1:7.8 Blender Human Entrypoint (v33 — Zero Mini/Chibi Characters)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Tuple, Optional

try:
    import bpy
except ImportError:
    bpy = None

from .human_mpfb import HumanSpec, build_real_human


@dataclass
class CharAppearance:
    char_id: str
    role: Optional[str] = None      # "police"|"ranger"|"firefighter"|"doctor"|"fbi"|"swat"|"hazmat"|"mechanic"|"casual_man"|"casual_woman"|"elder"
    tier: str = "hero"
    role_glb: Optional[str] = None
    gender: float = 0.85
    age: float = 0.45
    muscle: float = 0.52
    weight: float = 0.48
    body_color: str = "#d9a422"
    legs_color: str = "#254a82"
    shoes_color: str = "#eceef2"
    skin_color: str = "#e4ae8e"
    eye_color: str = "#2e6fb8"
    hair_color: str = "#2e1c12"
    hair_style: str = "short"
    hat: Optional[str] = None
    hat_color: str = "#1a284d"
    hat_label: Optional[str] = None
    shades: bool = False
    tie_color: Optional[str] = None
    belt_color: Optional[str] = None
    badge_color: Optional[str] = None
    height: float = 1.76
    jacket_collar: bool = True
    solid_clothes: bool = False
    prefer_custom_glb: bool = True
    prefer_mpfb: bool = True
    decimate_ratio: Optional[float] = None


def build_lowpoly_character(
    spec: CharAppearance,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    project_dir: Optional[Path] = None,
) -> dict:
    """Create a realistic 1:7.8 adult-proportion Blender human (Custom Realistic GLB -> MPFB2 Clothed -> 1:7.8 Sculpted Human)."""
    hspec = HumanSpec(
        char_id=spec.char_id,
        role=spec.role,
        tier=spec.tier,
        role_glb=spec.role_glb,
        gender=spec.gender,
        age=spec.age,
        muscle=spec.muscle,
        weight=spec.weight,
        height=spec.height,
        body_color=spec.body_color,
        legs_color=spec.legs_color,
        shoes_color=spec.shoes_color,
        skin_color=spec.skin_color,
        eye_color=spec.eye_color,
        hair_color=spec.hair_color,
        hair_style=spec.hair_style,
        hat=spec.hat,
        hat_color=spec.hat_color,
        shades=spec.shades,
        tie_color=spec.tie_color,
        belt_color=spec.belt_color,
        badge_color=spec.badge_color,
        jacket_collar=spec.jacket_collar,
        solid_clothes=spec.solid_clothes,
        prefer_custom_glb=spec.prefer_custom_glb,
        prefer_mpfb=spec.prefer_mpfb,
        decimate_ratio=spec.decimate_ratio,
    )
    return build_real_human(hspec, location=location, rotation_z_deg=rotation_z_deg, project_dir=project_dir)


def bind_prop_to_hand(prop_obj, rig: dict, hand: str = "R", frame_grab: int = 0, frame_release: Optional[int] = None) -> None:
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
