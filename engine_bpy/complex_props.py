"""High-Craft Multi-Part Complex Low-Poly Props (GLB-First + Native Blender Multi-Part Builders).

Solves the "boxy placeholder" problem:
1. If a downloaded CC0 .glb exists in `props/<name>.glb`, loads & styles it via `hybridize_imported_glb()`.
2. Otherwise (or when `cutaway_ready=True` is needed for interactive XRAY + CUTAWAY animation), builds
   a detailed multi-part low-poly Blender assembly matching the Smooth Hybrid PSX concept art!
"""

import math
from pathlib import Path
from typing import Tuple, Optional, List

try:
    import bpy
except ImportError:
    bpy = None

from .compat import set_shade_smooth
from .materials_hybrid import mat_solid, mat_photo_bilinear, mat_pixel_closest, hybridize_imported_glb
from .lighting_volumetric import spawn_light_cone, spawn_glow_halo


def _find_glb(project_dir: Optional[Path], *candidates: str) -> Optional[Path]:
    bases = [Path(project_dir) / "props"] if project_dir else [Path("props")]
    bases.append(Path("props"))
    for base in bases:
        for c in candidates:
            p = base / (c if c.endswith(".glb") else f"{c}.glb")
            if p.exists() and p.stat().st_size > 256:
                return p
    return None


def spawn_car_engine_4cyl(
    name: str = "CarEngine",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.92),
    scale: float = 1.0,
    frame_start: int = 0,
    frame_end: int = 180,
    project_dir: Optional[Path] = None,
    prefer_glb: bool = False,
) -> dict:
    """Multi-part low-poly 4-cylinder car engine specifically engineered for XRAY + CUTAWAY + MICRO_FLOW!

    Returns:
      `{"root", "shell_objs", "internal_objs", "spark_points"}`
      - Pass `shell_objs` to `apply_mode_xray()` AND `apply_mode_cutaway()` simultaneously!
      - Inside: 4 animated pistons (1-3-4-2 firing order), connecting rods, rotating crankshaft,
        overhead camshaft, dual timing pulleys, timing belt, exhaust pipes, and glowing cylinder fire!
    """
    if bpy is None:
        raise RuntimeError("spawn_car_engine_4cyl must run inside Blender.")

    if prefer_glb:
        glb = _find_glb(project_dir, "car_engine", "engine")
        if glb:
            root = hybridize_imported_glb(str(glb), name_prefix=name, tier="photo", target_height=0.72 * scale, location=location)
            meshes = [o for o in root.children_recursive if o.type == "MESH"]
            return {"root": root, "shell_objs": meshes[:1], "internal_objs": meshes[1:], "spark_points": [location]}

    root = bpy.data.objects.new(name, None)
    root.location = location
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)

    m_block = mat_photo_bilinear(f"MAT_{name}_Block", style="metal", base_hex="#737d8a", tile=(2.0, 2.0), roughness=0.58)
    m_piston = mat_solid(f"MAT_{name}_Piston", "#cfd6de", roughness=0.38, rim_sheen=0.22)
    m_dark_steel = mat_solid(f"MAT_{name}_Steel", "#3e454f", roughness=0.48, rim_sheen=0.16)
    m_belt = mat_solid(f"MAT_{name}_Belt", "#1c1f24", roughness=0.88, rim_sheen=0.08)
    m_exhaust = mat_solid(f"MAT_{name}_Exhaust", "#8c7a6b", roughness=0.52, rim_sheen=0.18)
    m_spark = mat_solid(f"MAT_{name}_Spark", "#ff9d2e", unlit=True, emissive_hex="#ff9d2e", emissive_strength=3.6)

    shell_objs: List = []
    internal_objs: List = []

    def mk_mesh(fn, mname, loc, scl, mat, rot=(0, 0, 0), smooth=False, is_shell=False):
        fn(location=loc, rotation=rot)
        o = bpy.context.active_object
        o.name = f"{name}_{mname}"
        o.scale = scl
        o.data.materials.append(mat)
        set_shade_smooth(o, smooth)
        o.parent = root
        (shell_objs if is_shell else internal_objs).append(o)
        return o

    # 1. Outer Engine Block Shell & Valve Cover (targets for XRAY + CUTAWAY!)
    mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "BlockShell", (0.0, 0.0, 0.28), (0.88, 0.44, 0.42), m_block, is_shell=True)
    mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "HeadShell", (0.0, 0.0, 0.56), (0.86, 0.40, 0.16), m_block, is_shell=True)
    mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "OilPanShell", (0.0, 0.0, 0.05), (0.82, 0.38, 0.10), m_dark_steel, is_shell=True)

    # 2. Rotating Crankshaft + Flywheel + Overhead Camshaft
    crank = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.042, depth=0.92, **k), "Crankshaft", (0.0, 0.0, 0.14), (1, 1, 1), m_dark_steel, rot=(0, math.radians(90), 0), smooth=True)
    flywheel = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.18, depth=0.05, **k), "Flywheel", (0.48, 0.0, 0.14), (1, 1, 1), m_dark_steel, rot=(0, math.radians(90), 0))
    cam = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.030, depth=0.86, **k), "Camshaft", (0.0, 0.0, 0.54), (1, 1, 1), m_piston, rot=(0, math.radians(90), 0), smooth=True)

    # 3. Front Timing Pulleys & Belt (iconic silhouette from the workshop concept render!)
    pulley_lo = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.11, depth=0.055, **k), "PulleyCrank", (-0.47, 0.0, 0.14), (1, 1, 1), m_dark_steel, rot=(0, math.radians(90), 0))
    pulley_hi_a = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.095, depth=0.055, **k), "PulleyCamA", (-0.47, -0.09, 0.54), (1, 1, 1), m_piston, rot=(0, math.radians(90), 0))
    pulley_hi_b = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.095, depth=0.055, **k), "PulleyCamB", (-0.47, 0.09, 0.54), (1, 1, 1), m_piston, rot=(0, math.radians(90), 0))
    # Timing belt straps
    mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "BeltL", (-0.47, -0.10, 0.34), (0.045, 0.02, 0.42), m_belt, rot=(math.radians(8), 0, 0))
    mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "BeltR", (-0.47, 0.10, 0.34), (0.045, 0.02, 0.42), m_belt, rot=(math.radians(-8), 0, 0))

    # 4. 4 Pistons + Conrods + Exhaust Pipes + Combustion Glow Cubes (firing order 1-3-4-2)
    phases = [0.0, math.pi, math.pi, 0.0]
    pistons, rods, sparks = [], [], []
    spark_points = []
    for i, ph in enumerate(phases):
        px = -0.28 + i * 0.185
        p_obj = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.068, depth=0.10, **k), f"Piston{i+1}", (px, 0.0, 0.32), (1, 1, 1), m_piston, smooth=True)
        r_obj = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), f"Conrod{i+1}", (px, 0.0, 0.22), (0.024, 0.024, 0.18), m_dark_steel)
        s_obj = mk_mesh(lambda **k: bpy.ops.mesh.primitive_cube_add(size=0.085, **k), f"Combust{i+1}", (px, 0.0, 0.44), (1, 1, 1), m_spark)
        # Side exhaust runner pipe
        mk_mesh(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.028, depth=0.22, **k), f"Exhaust{i+1}", (px, 0.24, 0.48), (1, 1, 1), m_exhaust, rot=(math.radians(72), 0, 0), smooth=True)
        pistons.append((p_obj, ph, px))
        rods.append((r_obj, ph, px))
        sparks.append((s_obj, ph))
        spark_points.append((location[0] + px * scale, location[1], location[2] + 0.44 * scale))

    # Animate engine deterministically!
    for f in range(frame_start, frame_end + 1, 3):
        ang = (f - frame_start) * 0.42
        for rot_obj, mult in ((crank, 1.0), (flywheel, 1.0), (pulley_lo, 1.0), (cam, 0.5), (pulley_hi_a, 0.5), (pulley_hi_b, 0.5)):
            rot_obj.rotation_euler.x = ang * mult
            rot_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        for p_obj, ph, px in pistons:
            pz = 0.31 + math.sin(ang + ph) * 0.068
            p_obj.location.z = pz
            p_obj.keyframe_insert(data_path="location", frame=f)
        for r_obj, ph, px in rods:
            r_obj.location.z = 0.21 + math.sin(ang + ph) * 0.036
            r_obj.rotation_euler.x = math.cos(ang + ph) * 0.22
            r_obj.keyframe_insert(data_path="location", frame=f)
            r_obj.keyframe_insert(data_path="rotation_euler", frame=f)
        for s_obj, ph in sparks:
            fire = max(0.01, (math.sin(ang + ph) - 0.55) * 2.4)
            s_obj.scale = (fire, fire, fire)
            s_obj.keyframe_insert(data_path="scale", frame=f)

    return {"root": root, "shell_objs": shell_objs, "internal_objs": internal_objs, "spark_points": spark_points}


def spawn_police_car(
    name: str = "PoliceCar",
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    scale: float = 1.0,
    frame_start: int = 0,
    frame_end: int = 180,
    project_dir: Optional[Path] = None,
    camera_obj=None,
) -> dict:
    """Load CC0 police_car.glb if downloaded, else build a multi-part low-poly police cruiser with flashing sirens."""
    if bpy is None:
        raise RuntimeError("spawn_police_car must run inside Blender.")

    glb = _find_glb(project_dir, "police_car", "police")
    if glb:
        root = hybridize_imported_glb(str(glb), name_prefix=name, tier="solid", target_height=1.55 * scale, location=location, rotation_z_deg=rotation_z_deg, smooth_shading=False, missing_tex_colors=("#eef1f6", "#1b1f29"))
        halo_r = spawn_glow_halo(f"{name}_SirenR", location=(location[0] - 0.35, location[1], location[2] + 1.62 * scale), color_hex="#ff2a2a", size=0.85, strength=3.0, camera_obj=camera_obj)
        halo_b = spawn_glow_halo(f"{name}_SirenB", location=(location[0] + 0.35, location[1], location[2] + 1.62 * scale), color_hex="#2a8cff", size=0.85, strength=3.0, camera_obj=camera_obj)
    else:
        root = bpy.data.objects.new(name, None)
        root.location = location
        root.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg))
        root.scale = (scale, scale, scale)
        bpy.context.scene.collection.objects.link(root)

        m_body = mat_solid(f"MAT_{name}_Body", "#1d222e", roughness=0.55)
        m_doors = mat_solid(f"MAT_{name}_Doors", "#eef1f6", roughness=0.60)
        m_glass = mat_solid(f"MAT_{name}_Glass", "#3b526b", roughness=0.22)
        m_tire = mat_solid(f"MAT_{name}_Tire", "#14161a", roughness=0.90)
        m_rim = mat_solid(f"MAT_{name}_Rim", "#b8c0cc", roughness=0.40)
        m_head = mat_solid(f"MAT_{name}_Head", "#fff2cc", unlit=True, emissive_hex="#fff2cc", emissive_strength=2.8)
        m_red = mat_solid(f"MAT_{name}_Red", "#ff2a2a", unlit=True, emissive_hex="#ff2a2a", emissive_strength=3.5)
        m_blue = mat_solid(f"MAT_{name}_Blue", "#2a8cff", unlit=True, emissive_hex="#2a8cff", emissive_strength=3.5)

        def part(fn, pname, loc, scl, mat, rot=(0, 0, 0)):
            fn(location=loc, rotation=rot)
            o = bpy.context.active_object; o.name = f"{name}_{pname}"; o.scale = scl; o.data.materials.append(mat); o.parent = root
            return o

        # Multi-part sedan chassis (hood, white mid-body, trunk, tapered cabin, bumpers)
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "LowerBody", (0, 0, 0.52), (1.82, 4.35, 0.56), m_body)
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "DoorBand", (0, 0.05, 0.54), (1.85, 1.85, 0.52), m_doors)
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "Cabin", (0, 0.15, 1.04), (1.58, 2.05, 0.54), m_doors)
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "Windshield", (0, -0.82, 1.02), (1.52, 0.12, 0.48), m_glass, rot=(math.radians(-26), 0, 0))
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "SideGlass", (0, 0.15, 1.04), (1.60, 1.72, 0.36), m_glass)
        # Headlights
        for sx in (-0.64, 0.64):
            part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), f"HeadL_{sx}", (sx, -2.18, 0.58), (0.34, 0.06, 0.16), m_head)
        # 4 wheels
        for sx in (-0.90, 0.90):
            for sy in (-1.32, 1.32):
                part(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.34, depth=0.22, **k), f"Tire_{sx}_{sy}", (sx, sy, 0.34), (1, 1, 1), m_tire, rot=(0, math.radians(90), 0))
                part(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.18, depth=0.24, **k), f"Rim_{sx}_{sy}", (sx, sy, 0.34), (1, 1, 1), m_rim, rot=(0, math.radians(90), 0))
        # Roof lightbar
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "BarR", (-0.32, 0.05, 1.38), (0.48, 0.22, 0.14), m_red)
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "BarB", (0.32, 0.05, 1.38), (0.48, 0.22, 0.14), m_blue)
        halo_r = spawn_glow_halo(f"{name}_SirenR", location=(-0.32, 0.05, 1.44), color_hex="#ff2a2a", size=0.9, strength=3.0, camera_obj=camera_obj)
        halo_b = spawn_glow_halo(f"{name}_SirenB", location=(0.32, 0.05, 1.44), color_hex="#2a8cff", size=0.9, strength=3.0, camera_obj=camera_obj)
        halo_r.parent = root; halo_b.parent = root

    # Alternate red/blue siren flash every 6 frames!
    for f in range(frame_start, frame_end + 1, 6):
        red_on = ((f - frame_start) // 6) % 2 == 0
        halo_r.hide_render = not red_on
        halo_b.hide_render = red_on
        halo_r.keyframe_insert(data_path="hide_render", frame=f)
        halo_b.keyframe_insert(data_path="hide_render", frame=f)

    return {"root": root, "siren_red": halo_r, "siren_blue": halo_b}


def spawn_helicopter(
    name: str = "FBI_Helicopter",
    location: Tuple[float, float, float] = (1.5, 4.0, 7.5),
    rotation_deg: Tuple[float, float, float] = (12.0, -8.0, -25.0),
    scale: float = 1.0,
    with_spotlight: bool = True,
    frame_start: int = 0,
    frame_end: int = 180,
    project_dir: Optional[Path] = None,
) -> dict:
    """Multi-part low-poly helicopter with spinning rotors + mounted fake volumetric spotlight cone."""
    if bpy is None:
        raise RuntimeError("spawn_helicopter must run inside Blender.")

    root = bpy.data.objects.new(name, None)
    root.location = location
    root.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    root.scale = (scale, scale, scale)
    bpy.context.scene.collection.objects.link(root)

    glb = _find_glb(project_dir, "helicopter")
    rotor_main = None
    if glb:
        body = hybridize_imported_glb(str(glb), name_prefix=f"{name}_GLB", tier="solid", target_height=2.2, location=(0, 0, 0), smooth_shading=False)
        body.parent = root
    else:
        m_hull = mat_solid(f"MAT_{name}_Hull", "#252c38", roughness=0.55)
        m_glass = mat_solid(f"MAT_{name}_Glass", "#557a99", roughness=0.20)
        m_metal = mat_solid(f"MAT_{name}_Metal", "#181c22", roughness=0.65)
        m_lamp = mat_solid(f"MAT_{name}_Lamp", "#fff5cc", unlit=True, emissive_hex="#fff5cc", emissive_strength=3.6)

        def part(fn, pname, loc, scl, mat, rot=(0, 0, 0)):
            fn(location=loc, rotation=rot)
            o = bpy.context.active_object; o.name = f"{name}_{pname}"; o.scale = scl; o.data.materials.append(mat); o.parent = root
            return o

        # Fuselage + cockpit + tail boom + fin + skids
        part(lambda **k: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, **k), "Fuselage", (0, 0, 0), (0.85, 1.65, 0.78), m_hull)
        part(lambda **k: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.95, **k), "Canopy", (0, -0.58, 0.08), (0.76, 0.92, 0.62), m_glass)
        part(lambda **k: bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.35, radius2=0.12, depth=3.2, **k), "TailBoom", (0, 2.4, 0.12), (1, 1, 1), m_hull, rot=(math.radians(-90), 0, 0))
        part(lambda **k: bpy.ops.mesh.primitive_cube_add(size=1.0, **k), "TailFin", (0, 3.85, 0.45), (0.08, 0.55, 0.95), m_hull)
        part(lambda **k: bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=6, radius=0.16, **k), "SearchLamp", (0, -1.25, -0.45), (1, 1, 1), m_lamp)
        for sx in (-0.68, 0.68):
            part(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.045, depth=2.6, **k), f"Skid_{sx}", (sx, -0.1, -0.95), (1, 1, 1), m_metal, rot=(math.radians(90), 0, 0))
            for sy in (-0.55, 0.45):
                part(lambda **k: bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.035, depth=0.55, **k), f"Strut_{sx}_{sy}", (sx * 0.85, sy, -0.70), (1, 1, 1), m_metal)

        # Spinning main rotor hub + 4 blades
        rotor_main = bpy.data.objects.new(f"{name}_MainRotor", None)
        rotor_main.location = (0, 0, 0.98); rotor_main.parent = root
        bpy.context.scene.collection.objects.link(rotor_main)
        for ang_deg in (0, 90):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0), rotation=(0, 0, math.radians(ang_deg)))
            bl = bpy.context.active_object; bl.scale = (5.4, 0.16, 0.03); bl.data.materials.append(m_metal); bl.parent = rotor_main

        for f in range(frame_start, frame_end + 1, 2):
            rotor_main.rotation_euler.z = (f - frame_start) * 1.15
            rotor_main.keyframe_insert(data_path="rotation_euler", frame=f)

    # Gentle hover bob + mounted fake volumetric spotlight cone!
    for f in range(frame_start, frame_end + 1, 8):
        t = (f - frame_start) / 30.0
        root.location.z = location[2] + math.sin(t * 2.2) * 0.18
        root.keyframe_insert(data_path="location", frame=f)

    cone = None
    if with_spotlight:
        cone = spawn_light_cone(f"{name}_Beam", location=(0, -1.25, -0.45), rotation_deg=(-22.0, 0.0, 0.0), color_hex="#fff0c8", radius_top=0.16, radius_bottom=2.9, length=10.5, strength=1.55)
        cone.parent = root

    return {"root": root, "rotor": rotor_main, "spotlight": cone}


def spawn_money_mound(
    name: str = "MoneyMound",
    location: Tuple[float, float, float] = (0.0, 3.0, 0.0),
    radius: float = 2.6,
    height: float = 3.0,
) -> object:
    """Iconic mound covered in crisp Tier-3 Closest pixel-art dollar bills + stacked bill bundles."""
    if bpy is None:
        raise RuntimeError("spawn_money_mound must run inside Blender.")

    root = bpy.data.objects.new(name, None)
    root.location = location
    bpy.context.scene.collection.objects.link(root)

    # Build crisp 64x32 Closest dollar-bill pixel texture
    w, h = 64, 32
    img = bpy.data.images.new(f"TEX_DOLLAR_{name}", width=w, height=h, alpha=True)
    buf = [0.0] * (w * h * 4)
    for y in range(h):
        for x in range(w):
            border = (x < 3 or x >= w - 3 or y < 3 or y >= h - 3)
            band = (w // 2 - 4 <= x <= w // 2 + 4)
            oval = ((x - w / 2) ** 2 / 75.0 + (y - h / 2) ** 2 / 42.0) < 1.0
            if band:
                c = (0.86, 0.78, 0.52)  # paper cash strap
            elif border:
                c = (0.28, 0.45, 0.26)
            elif oval:
                c = (0.48, 0.64, 0.42)
            else:
                c = (0.64, 0.78, 0.56)
            i = (y * w + x) * 4
            buf[i], buf[i+1], buf[i+2], buf[i+3] = c[0], c[1], c[2], 1.0
    img.pixels.foreach_set(buf)
    img.pack()

    m_bill = mat_pixel_closest(f"MAT_{name}_Bill", img, unlit=False)

    # Core dome + concentric stacked brick bundles so silhouette has real 3D blocky dollar stacks!
    bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=radius, radius2=radius * 0.25, depth=height, location=(0, 0, height / 2.0))
    core = bpy.context.active_object; core.name = f"{name}_Core"; core.data.materials.append(m_bill); core.parent = root

    for ring_i in range(4):
        rz = 0.25 + ring_i * (height * 0.21)
        rr = radius * (0.92 - ring_i * 0.19)
        cnt = max(6, 14 - ring_i * 2)
        for j in range(cnt):
            ang = (j / float(cnt)) * math.pi * 2.0 + ring_i * 0.4
            bpy.ops.mesh.primitive_cube_add(
                size=1.0,
                location=(math.cos(ang) * rr, math.sin(ang) * rr, rz),
                rotation=(0.12 * ((j % 3) - 1), 0.15, ang),
            )
            b = bpy.context.active_object
            b.name = f"{name}_Stack_{ring_i}_{j}"
            b.scale = (0.58, 0.28, 0.22)
            b.data.materials.append(m_bill)
            b.parent = root

    return root
