"""PUSTAKA PSX (v29 Blender CPU) — Zero-Template Modular World Blocks & Anti-Clone Cast Outfits."""

import hashlib
import json
import math
from pathlib import Path
from typing import Tuple, Dict, Any

try:
    import bpy
except ImportError:
    bpy = None

from .materials_hybrid import mat_photo_bilinear, mat_solid
from .rig_lowpoly import CharAppearance

OUTFIT_PALETTES = [
    ("cobalt_ochre",    "#d9821e", "#263b5e", "#eceef2"),
    ("crimson_slate",   "#c4333b", "#2c313d", "#f0ece4"),
    ("teal_khaki",      "#1e8a82", "#8a7554", "#2b241d"),
    ("forest_denim",    "#2d6e46", "#2b4d7d", "#d9d2c5"),
    ("plum_charcoal",   "#6e3b7d", "#252630", "#e8e8ee"),
    ("mustard_olive",   "#d4a62a", "#3e4a32", "#241e1a"),
    ("coral_navy",      "#e05a47", "#1d2a47", "#f2f2f2"),
    ("sky_brown",       "#3d85c6", "#4f3928", "#ded9cf"),
    ("cream_burgundy",  "#e6dcc8", "#6b2334", "#1f1c1c"),
    ("rust_denim",      "#a84423", "#324c6e", "#242220"),
    ("mint_graphite",   "#4db896", "#2f333a", "#f5f5f5"),
    ("indigo_sand",     "#32438f", "#a89372", "#2b211a"),
    ("amber_black",     "#eb9423", "#1c1e24", "#d6d9e0"),
    ("sage_espresso",   "#6d8c68", "#382820", "#e0d8cc"),
    ("magenta_navy",    "#b83b6e", "#1d2742", "#eceef2"),
    ("steel_orange",    "#546578", "#242a33", "#e06d2b"),
]
HAIR_COLORS = ["#241812", "#4a2e1d", "#18181f", "#73482b", "#a6793c", "#593028", "#b8b4bd"]
SKIN_TONES = ["#e8b394", "#d99e77", "#c2845b", "#f0c6ab", "#9e6643", "#e0a984"]


def load_dna(project_dir: Path) -> Dict[str, Any]:
    p = Path(project_dir) / "work" / "DNA.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {
        "slug": project_dir.name,
        "mood": "stormy_dusk",
        "era": "early_indie_day",
        "camGrammar": "docu_steady",
        "captionStyle": "psx-amber",
        "audioPack": "quirky_heist",
        "leadPalette": "cobalt_ochre",
    }


def pick_cast_outfit(slug: str, index: int, char_id: str, tier: str = "hero", **overrides) -> CharAppearance:
    h = int(hashlib.sha256(f"{slug}|cast|{index}".encode("utf-8")).hexdigest()[:12], 16)
    _, body, legs, shoes = OUTFIT_PALETTES[h % len(OUTFIT_PALETTES)]
    hair = HAIR_COLORS[(h >> 4) % len(HAIR_COLORS)]
    skin = SKIN_TONES[(h >> 8) % len(SKIN_TONES)]
    kw = dict(char_id=char_id, tier=tier, body_color=body, legs_color=legs, shoes_color=shoes, hair_color=hair, skin_color=skin)
    kw.update(overrides)
    return CharAppearance(**kw)


def build_room_shell(
    name: str,
    size_xyz: Tuple[float, float, float] = (8.0, 8.0, 3.6),
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    wall_hex: str = "#c2bcae",
    floor_hex: str = "#5b5248",
    wall_style: str = "brick",
    floor_style: str = "wood",
) -> dict:
    """Modular indoor room (office, garage, lab, interrogation room) with named walls for CUTAWAY hide_objs."""
    if bpy is None:
        raise RuntimeError("build_room_shell must run inside Blender.")

    w, d, h = size_xyz
    root = bpy.data.objects.new(name, None)
    root.location = location
    bpy.context.scene.collection.objects.link(root)

    m_wall = mat_photo_bilinear(f"MAT_{name}_Wall", style=wall_style, base_hex=wall_hex, tile=(w / 2.0, h / 2.0))
    m_floor = mat_photo_bilinear(f"MAT_{name}_Floor", style=floor_style, base_hex=floor_hex, tile=(w / 2.0, d / 2.0))

    parts = {}
    def mk_box(part_name, loc, scl, mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
        o = bpy.context.active_object
        o.name = f"{name}_{part_name}"
        o.scale = scl
        o.data.materials.append(mat)
        o.parent = root
        parts[part_name] = o

    mk_box("floor", (0, 0, -0.05), (w, d, 0.1), m_floor)
    mk_box("back",  (0, d / 2.0, h / 2.0), (w, 0.2, h), m_wall)
    mk_box("left",  (-w / 2.0, 0, h / 2.0), (0.2, d, h), m_wall)
    mk_box("right", (w / 2.0, 0, h / 2.0), (0.2, d, h), m_wall)
    mk_box("roof",  (0, 0, h), (w, d, 0.2), m_wall)

    # Physically motivated interior lighting: a warm ceiling panel + a soft cool window-side fill through the
    # open camera wall. Without them the closed box is lit only by bounced sky light and renders pitch dark.
    ceil = bpy.data.lights.new(f"{name}_CeilingPanel_Data", type="AREA")
    ceil.shape = "RECTANGLE"; ceil.size = w * 0.55; ceil.size_y = d * 0.45
    ceil.color = (1.0, 0.93, 0.82); ceil.energy = 28.0 * w * d
    ceil_o = bpy.data.objects.new(f"PSX_ROOMLIGHT_{name}_Ceiling", ceil)
    ceil_o.location = (0, 0, h - 0.12); ceil_o.parent = root
    bpy.context.scene.collection.objects.link(ceil_o)
    fill = bpy.data.lights.new(f"{name}_WindowFill_Data", type="AREA")
    fill.shape = "RECTANGLE"; fill.size = w * 0.8; fill.size_y = h * 0.7
    fill.color = (0.82, 0.9, 1.0); fill.energy = 9.0 * w * h
    fill_o = bpy.data.objects.new(f"PSX_ROOMLIGHT_{name}_Fill", fill)
    fill_o.location = (0, -d / 2.0 - 1.2, h * 0.55); fill_o.rotation_euler = (math.radians(90), 0, 0); fill_o.parent = root
    bpy.context.scene.collection.objects.link(fill_o)
    return {"root": root, **parts}


def build_cutaway_mechanism(
    name: str = "EngineUnit",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    size_xyz: Tuple[float, float, float] = (1.8, 1.2, 1.2),
    shell_hex: str = "#6d7b8c",
    core_hex: str = "#f2b229",
    accent_hex: str = "#d94130",
    frame_end: int = 180,
) -> dict:
    """Ready-to-stack XRAY + CUTAWAY mechanical assembly (outer shell + animated spinning gears & piston inside)."""
    if bpy is None:
        raise RuntimeError("build_cutaway_mechanism must run inside Blender.")

    w, d, h = size_xyz
    root = bpy.data.objects.new(name, None)
    root.location = location
    bpy.context.scene.collection.objects.link(root)

    m_shell = mat_photo_bilinear(f"MAT_{name}_Shell", style="metal", base_hex=shell_hex, tile=(2.0, 2.0))
    m_gear = mat_solid(f"MAT_{name}_Gear", core_hex)
    m_piston = mat_solid(f"MAT_{name}_Piston", accent_hex)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, h / 2.0))
    shell = bpy.context.active_object
    shell.name = f"{name}_shell"
    shell.scale = (w, d, h)
    shell.data.materials.append(m_shell)
    shell.parent = root

    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=h * 0.26, depth=d * 0.22, location=(-w * 0.2, 0, h * 0.5), rotation=(math.radians(90), 0, 0))
    gear = bpy.context.active_object
    gear.name = f"{name}_gear"
    gear.data.materials.append(m_gear)
    gear.parent = root

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(w * 0.22, 0, h * 0.5))
    piston = bpy.context.active_object
    piston.name = f"{name}_piston"
    piston.scale = (w * 0.16, d * 0.24, h * 0.42)
    piston.data.materials.append(m_piston)
    piston.parent = root

    for f in range(0, frame_end + 1, 6):
        gear.rotation_euler.y = f * 0.14
        gear.keyframe_insert(data_path="rotation_euler", frame=f)
        piston.location.z = h * 0.5 + math.sin(f * 0.35) * (h * 0.18)
        piston.keyframe_insert(data_path="location", frame=f)

    return {"root": root, "shell": shell, "gear": gear, "piston": piston}
