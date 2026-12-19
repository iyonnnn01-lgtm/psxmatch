"""Iconic Hybrid Early-2000s / Indie 3D Props (LED Billboard, Money Mound, X-Ray Skeleton, Subsurface Strata)."""

import math
from typing import Tuple, List

try:
    import bpy
except ImportError:
    bpy = None

from .materials_hybrid import mat_solid, mat_photo_bilinear, mat_pixel_closest
from .lighting_volumetric import spawn_glow_halo

GLYPH_5X7 = {
    "0": ["01110","10001","10011","10101","11001","10001","01110"],
    "1": ["00100","01100","00100","00100","00100","00100","01110"],
    "2": ["01110","10001","00001","00110","01000","10000","11111"],
    "3": ["11110","00001","00001","01110","00001","00001","11110"],
    "4": ["00010","00110","01010","10010","11111","00010","00010"],
    "5": ["11111","10000","11110","00001","00001","10001","01110"],
    "6": ["01110","10000","11110","10001","10001","10001","01110"],
    "7": ["11111","00001","00010","00100","01000","01000","01000"],
    "8": ["01110","10001","10001","01110","10001","10001","01110"],
    "9": ["01110","10001","10001","01111","00001","00010","01100"],
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
    "C": ["01110","10001","10000","10000","10000","10001","01110"],
    "D": ["11110","10001","10001","10001","10001","10001","11110"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "F": ["11111","10000","10000","11110","10000","10000","10000"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "H": ["10001","10001","10001","11111","10001","10001","10001"],
    "I": ["01110","00100","00100","00100","00100","00100","01110"],
    "J": ["00111","00010","00010","00010","10010","10010","01100"],
    "K": ["10001","10010","10100","11000","10100","10010","10001"],
    "L": ["10000","10000","10000","10000","10000","10000","11111"],
    "M": ["10001","11011","10101","10001","10001","10001","10001"],
    "N": ["10001","11001","10101","10011","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","10000"],
    "Q": ["01110","10001","10001","10001","10101","10010","01101"],
    "R": ["11110","10001","10001","11110","10100","10010","10001"],
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "U": ["10001","10001","10001","10001","10001","10001","01110"],
    "V": ["10001","10001","10001","10001","10001","01010","00100"],
    "W": ["10001","10001","10001","10101","10101","11011","10001"],
    "X": ["10001","10001","01010","00100","01010","10001","10001"],
    "Y": ["10001","10001","01010","00100","00100","00100","00100"],
    "Z": ["11111","00001","00010","00100","01000","10000","11111"],
    ":": ["00000","00100","00100","00000","00100","00100","00000"],
    "?": ["01110","10001","00001","00110","00100","00000","00100"],
    "!": ["00100","00100","00100","00100","00100","00000","00100"],
    "$": ["00100","01111","10100","01110","00101","11110","00100"],
    "-": ["00000","00000","00000","11111","00000","00000","00000"],
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def _make_led_image(name: str, text: str, fg_hex: str = "#ff9d3b", bg_a: str = "#0a1026", bg_b: str = "#121d40"):
    w, h = 96, 32
    img = bpy.data.images.new(f"LED_{name}_{text}", width=w, height=h, alpha=True)
    buf = [0.0] * (w * h * 4)
    ca = [int(bg_a.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    cb = [int(bg_b.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    cf = [int(fg_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]

    # Checkerboard navy LED matrix background
    for y in range(h):
        for x in range(w):
            c = ca if ((x // 2 + y // 2) % 2 == 0) else cb
            i = (y * w + x) * 4
            buf[i], buf[i+1], buf[i+2], buf[i+3] = c[0], c[1], c[2], 1.0

    up = text.upper()
    tw = max(1, len(up) * 6 - 1)
    sc = 2 if tw * 2 <= w - 8 else 1
    x0 = (w - tw * sc) // 2
    y0 = (h - 7 * sc) // 2

    for idx, ch in enumerate(up):
        pat = GLYPH_5X7.get(ch, GLYPH_5X7[" "])
        for r, row in enumerate(pat):
            for col_i, bit in enumerate(row):
                if bit != "1":
                    continue
                for dy in range(sc):
                    for dx in range(sc):
                        px = x0 + (idx * 6 + col_i) * sc + dx
                        py = h - 1 - (y0 + r * sc + dy)
                        if 0 <= px < w and 0 <= py < h:
                            i = (py * w + px) * 4
                            buf[i], buf[i+1], buf[i+2], buf[i+3] = cf[0], cf[1], cf[2], 1.0

    img.pixels.foreach_set(buf)
    img.pack()
    return img


def spawn_led_billboard(
    name: str = "LED_Sign",
    text: str = "7 DAYS",
    location: Tuple[float, float, float] = (0.0, 4.0, 3.2),
    size_wh: Tuple[float, float] = (4.2, 1.5),
    fg_hex: str = "#ff9d3b",
):
    """Tier 3 Pixel Art LED billboard with glowing orange pixel letters over navy checkerboard."""
    if bpy is None:
        raise RuntimeError("spawn_led_billboard must run inside Blender.")

    root = bpy.data.objects.new(name, None)
    root.location = location
    bpy.context.scene.collection.objects.link(root)

    m_frame = mat_solid(f"MAT_{name}_Frame", "#1f2430")
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    box = bpy.context.active_object
    box.name = f"{name}_Housing"
    box.scale = (size_wh[0] + 0.25, 0.3, size_wh[1] + 0.25)
    box.data.materials.append(m_frame)
    box.parent = root

    img = _make_led_image(name, text, fg_hex=fg_hex)
    m_screen = mat_pixel_closest(f"MAT_{name}_Screen", img, unlit=True, emissive_strength=1.7)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.17, 0))
    scr = bpy.context.active_object
    scr.name = f"{name}_Screen"
    scr.scale = (size_wh[0], size_wh[1], 1.0)
    scr.rotation_euler = (math.radians(90), 0, 0)
    scr.data.materials.append(m_screen)
    scr.parent = root
    return root


def spawn_xray_skeleton(
    name: str = "XRay_Skeleton",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    highlight_color: str = "#ff8822",
    camera_obj=None,
) -> dict:
    """Non-Gore Stylized Low-Poly X-Ray Skeleton + Simple Heart + Glowing Target Slot."""
    if bpy is None:
        raise RuntimeError("spawn_xray_skeleton must run inside Blender.")

    root = bpy.data.objects.new(name, None)
    root.location = location
    bpy.context.scene.collection.objects.link(root)

    m_bone = mat_solid(f"MAT_{name}_Bone", "#eef3fa", emissive_hex="#6ea8d6", emissive_strength=0.45)
    m_heart = mat_solid(f"MAT_{name}_Heart", "#e62e3d", emissive_hex="#d92638", emissive_strength=0.85)

    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.055, depth=0.78, location=(0, 0, 1.15))
    spine = bpy.context.active_object; spine.data.materials.append(m_bone); spine.parent = root

    for i in range(4):
        bpy.ops.mesh.primitive_torus_add(major_segments=10, minor_segments=5, major_radius=0.22 - i * 0.015, minor_radius=0.025, location=(0, 0, 1.42 - i * 0.11))
        rib = bpy.context.active_object; rib.data.materials.append(m_bone); rib.parent = root

    bpy.ops.mesh.primitive_uv_sphere_add(segments=9, ring_count=7, radius=0.17, location=(0, 0, 1.72))
    skull = bpy.context.active_object; skull.data.materials.append(m_bone); skull.parent = root

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.085, location=(0.07, -0.05, 1.30))
    heart = bpy.context.active_object; heart.data.materials.append(m_heart); heart.parent = root

    slot = bpy.data.objects.new(f"{name}_TargetSlot", None)
    slot.location = (-0.04, -0.06, 0.96)
    slot.parent = root
    bpy.context.scene.collection.objects.link(slot)

    glow = spawn_glow_halo(f"{name}_Glow", location=(location[0] - 0.04, location[1] - 0.08, location[2] + 0.96), color_hex=highlight_color, size=0.65, strength=2.8, camera_obj=camera_obj)
    return {"root": root, "target_slot": slot, "glow": glow}


def spawn_subsurface_strata(
    name: str = "Subsurface_Soil",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    size_xyz: Tuple[float, float, float] = (10.0, 6.0, 3.6),
    with_radar: bool = True,
    radar_color: str = "#38f2ff",
    frame_start: int = 1,
    frame_end: int = 120,
) -> dict:
    """Tier 1 Bilinear Earth Strata Cutaway Block + Optional Pulsing Cyan Radar Rings."""
    if bpy is None:
        raise RuntimeError("spawn_subsurface_strata must run inside Blender.")

    m_soil = mat_photo_bilinear(f"MAT_{name}_Soil", style="strata", base_hex="#5c422c", size=128, tile=(3.0, 1.0))
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(location[0], location[1], location[2] - size_xyz[2] / 2.0))
    block = bpy.context.active_object
    block.name = name
    block.scale = size_xyz
    block.data.materials.append(m_soil)

    rings = []
    if with_radar:
        m_rad = mat_solid(f"MAT_{name}_Radar", radar_color, unlit=True, emissive_hex=radar_color, emissive_strength=2.6)
        for i in range(3):
            bpy.ops.mesh.primitive_torus_add(
                major_segments=18, minor_segments=6,
                major_radius=0.6 + i * 0.65, minor_radius=0.035,
                location=(location[0], location[1] - size_xyz[1] * 0.52, location[2] - 0.65),
                rotation=(math.radians(90), 0, 0),
            )
            ring = bpy.context.active_object
            ring.name = f"{name}_Radar{i}"
            ring.data.materials.append(m_rad)
            for f in range(frame_start, frame_end + 1, 6):
                ph = ((f - frame_start) * 0.04 + i * 0.33) % 1.0
                s = 0.5 + ph * 1.4
                ring.scale = (s, s, s)
                ring.keyframe_insert(data_path="scale", frame=f)
            rings.append(ring)

    return {"block": block, "radar_rings": rings}


def spawn_retro_rain(
    name: str = "RetroRain",
    count: int = 120,
    area_xy: float = 14.0,
    height: float = 10.0,
    frame_start: int = 1,
    frame_end: int = 180,
) -> List:
    """Classic crisp white retro line rain streaks animated deterministically."""
    if bpy is None:
        raise RuntimeError("spawn_retro_rain must run inside Blender.")

    m_rain = mat_solid(f"MAT_{name}", "#dbeeff", unlit=True, emissive_hex="#dbeeff", emissive_strength=1.25)
    drops = []
    for i in range(count):
        sx = (math.sin(i * 12.9898) * 43758.5453) % 1.0 - 0.5
        sy = (math.sin(i * 78.233) * 43758.5453) % 1.0 - 0.5
        z0 = ((math.sin(i * 39.425) * 43758.5453) % 1.0) * height
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx * area_xy, sy * area_xy, z0))
        d = bpy.context.active_object
        d.name = f"{name}_{i:03d}"
        d.scale = (0.014, 0.014, 0.48)
        d.data.materials.append(m_rain)
        if hasattr(d, "visible_shadow"):
            d.visible_shadow = False
        speed = 0.35 + (i % 4) * 0.08
        for f in range(frame_start, frame_end + 1, 3):
            z = (z0 - (f - frame_start) * speed) % height
            d.location.z = z
            d.keyframe_insert(data_path="location", frame=f)
        drops.append(d)
    return drops


def spawn_grass_patch(
    name: str = "PSX_Grass",
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    count: int = 24,
    radius: float = 4.5,
    blade_hex: str = "#5e7a34",
) -> List:
    """Tier-3 crossed alpha-card pixel grass tufts scattered on Tier-1 dirt ground (matches 00:00 ground look)."""
    if bpy is None:
        return []
    s = 24
    img = bpy.data.images.get(f"TEX_GRASS_{blade_hex}")
    if img is None:
        img = bpy.data.images.new(f"TEX_GRASS_{blade_hex}", width=s, height=s, alpha=True)
        buf = [0.0] * (s * s * 4)
        cr, cg, cb = [int(blade_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
        blades = [(4, 12), (7, 17), (10, 20), (13, 18), (16, 15), (19, 11)]
        for bx, bh in blades:
            for y in range(bh):
                tip_shift = (y // 5) * (1 if bx > s // 2 else -1)
                for dx in (0, 1):
                    px = min(s - 1, max(0, bx + tip_shift + dx))
                    shade = 0.72 + 0.35 * (y / float(max(1, bh)))
                    i = (y * s + px) * 4
                    buf[i], buf[i+1], buf[i+2], buf[i+3] = min(1.0, cr * shade), min(1.0, cg * shade), min(1.0, cb * shade), 1.0
        img.pixels.foreach_set(buf)
        img.pack()

    mat = mat_pixel_closest(f"MAT_{name}", img, unlit=False, alpha_clip=True)
    tufts = []
    for i in range(count):
        ang = i * 2.39996
        r = radius * math.sqrt((i + 0.5) / float(count))
        x = center[0] + math.cos(ang) * r
        y = center[1] + math.sin(ang) * r
        for rot_z in (0.0, math.radians(90)):
            bpy.ops.mesh.primitive_plane_add(size=0.45, location=(x, y, center[2] + 0.21), rotation=(math.radians(90), 0.0, ang + rot_z))
            p = bpy.context.active_object
            p.name = f"{name}_{i:02d}_{int(rot_z)}"
            p.data.materials.append(mat)
            if hasattr(p, "visible_shadow"):
                p.visible_shadow = False
            tufts.append(p)
    return tufts


def spawn_pixel_sign(
    name: str,
    title: str,
    subtitle: str = "",
    location: Tuple[float, float, float] = (0.0, 0.0, 1.5),
    rotation_deg: Tuple[float, float, float] = (90.0, 0.0, 0.0),
    size_wh: Tuple[float, float] = (1.6, 0.8),
    bg_hex: str = "#f2ede2",
    fg_hex: str = "#161820",
    border_hex: str = "#222630",
    emissive_strength: float = 0.0,
):
    """Tier-3 crisp `Closest` pixel sign, license plate (`NOT ME`), WANTED poster, or envelope label (`JOHN SMITH`)."""
    if bpy is None:
        return None
    w, h = 96, max(32, int(96 * (size_wh[1] / max(0.1, size_wh[0]))))
    img = bpy.data.images.new(f"SIGN_{name}", width=w, height=h, alpha=True)
    buf = [0.0] * (w * h * 4)
    c_bg = [int(bg_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    c_fg = [int(fg_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]
    c_bd = [int(border_hex.lstrip("#")[i:i+2], 16) / 255.0 for i in (0, 2, 4)]

    for y in range(h):
        for x in range(w):
            is_bd = (x < 2 or x >= w - 2 or y < 2 or y >= h - 2)
            c = c_bd if is_bd else c_bg
            i = (y * w + x) * 4
            buf[i], buf[i+1], buf[i+2], buf[i+3] = c[0], c[1], c[2], 1.0

    def draw_text(txt: str, y_top: int, scale: int = 1):
        up = txt.upper()
        tw = max(1, len(up) * 6 - 1) * scale
        x0 = max(3, (w - tw) // 2)
        for idx, ch in enumerate(up):
            pat = GLYPH_5X7.get(ch, GLYPH_5X7[" "])
            for r, row in enumerate(pat):
                for ci, bit in enumerate(row):
                    if bit != "1":
                        continue
                    for dy in range(scale):
                        for dx in range(scale):
                            px = x0 + (idx * 6 + ci) * scale + dx
                            py = h - 1 - (y_top + r * scale + dy)
                            if 0 <= px < w and 0 <= py < h:
                                i = (py * w + px) * 4
                                buf[i], buf[i+1], buf[i+2], buf[i+3] = c_fg[0], c_fg[1], c_fg[2], 1.0

    sc_t = 2 if len(title) * 12 <= w - 8 and h >= 28 else 1
    draw_text(title, (h // 2 - 7) if not subtitle else max(5, h // 4 - 4), scale=sc_t)
    if subtitle:
        draw_text(subtitle, min(h - 10, (h * 2) // 3 - 3), scale=1)

    img.pixels.foreach_set(buf)
    img.pack()

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=location, rotation=tuple(math.radians(a) for a in rotation_deg))
    o = bpy.context.active_object
    o.name = name
    o.scale = (size_wh[0], size_wh[1], 1.0)
    o.data.materials.append(mat_pixel_closest(f"MAT_{name}", img, unlit=(emissive_strength > 0), emissive_strength=emissive_strength))
    return o


def spawn_phone_screen(
    name: str = "HeroPhone",
    label: str = "DAY FIVE",
    location: Tuple[float, float, float] = (0.0, 0.0, 1.2),
    rotation_deg: Tuple[float, float, float] = (80.0, 0.0, 0.0),
    scale: float = 1.0,
):
    """3D low-poly smartphone with glowing dark-blue pixel rain screen & pixel status text (matches 01:35 beat)."""
    if bpy is None:
        return None
    root = bpy.data.objects.new(name, None)
    root.location = location
    root.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    body = bpy.context.active_object; body.scale = (0.14, 0.28, 0.016)
    body.data.materials.append(mat_solid(f"MAT_{name}_Body", "#181b22", roughness=0.45))
    body.parent = root

    scr = spawn_pixel_sign(
        f"{name}_Screen", title=label, subtitle="LIVE FEED",
        location=(0.0, 0.0, 0.009), rotation_deg=(0.0, 0.0, 0.0),
        size_wh=(0.125, 0.25), bg_hex="#13294b", fg_hex="#ffdd55", border_hex="#2f70a8",
        emissive_strength=1.7,
    )
    scr.parent = root
    return root
