"""Deterministic Blender Cycles CPU Configuration (9:16 1080x1920, 30 fps, Selective Fog Glow).

Designed for fast, deterministic, crash-free headless CPU rendering on GitHub Actions ubuntu-24.04:
- Cycles CPU + OpenImageDenoise (16-24 samples, adaptive threshold 0.04, max_bounces 4)
- Freestyle Ink Outlines OFF (Hybrid Early-2000s / Indie 3D aesthetic)
- Compositor Selective Fog Glow (subtle volumetric aura on emissives > 1.05)
"""

from dataclasses import dataclass
from typing import Optional

try:
    import bpy
except ImportError:
    bpy = None

from .compat import ensure_compositor_nodes


@dataclass(frozen=True)
class RenderProfile:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    samples: int = 20          # 12-16 = QA stills, 20-24 = standard final, 32 = hero close-up
    adaptive_threshold: float = 0.04
    use_denoising: bool = True
    seed: int = 202629
    view_transform: str = "AgX"
    look: str = "AgX - Medium High Contrast"
    exposure: float = 0.05
    enable_bloom_glow: bool = True
    bloom_threshold: float = 1.05
    bloom_mix: float = -0.58   # subtle selective glow (-1 = none, 0 = 50/50)
    jpeg_quality: int = 95


DEFAULT_PROFILE = RenderProfile()


def _set_socket(node, names, value) -> bool:
    """Set the first existing input socket of `node` named in `names` (Blender 5.x moved node settings to sockets)."""
    for n in names:
        sock = node.inputs.get(n)
        if sock is None:
            continue
        try:
            sock.default_value = value
            return True
        except Exception:
            continue
    return False


def _composite_output(nt):
    """Return the node that feeds the render result: Composite (4.x) or Group Output with an Image socket (5.x)."""
    try:
        return nt.nodes.new("CompositorNodeComposite")
    except RuntimeError:
        pass
    out = nt.nodes.new("NodeGroupOutput")
    iface = getattr(nt, "interface", None)
    if iface is not None and not any(getattr(i, "in_out", "") == "OUTPUT" for i in iface.items_tree):
        iface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    return out


def setup_selective_bloom(scene, threshold: float = 1.05, mix: float = -0.58) -> None:
    """Attach lightweight Compositor Fog Glow so only emissive lights/cones/props bloom gently.

    Works on Blender 4.x (node properties) and 5.x (node sockets: Type / Quality / Threshold / Strength / Size).
    """
    nt = ensure_compositor_nodes(scene)
    if nt is None:
        return
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    if hasattr(glare, "glare_type"):          # Blender 4.x
        glare.glare_type = "FOG_GLOW"
        glare.quality = "MEDIUM"
        glare.threshold = threshold
        if hasattr(glare, "mix"):
            glare.mix = mix
        if hasattr(glare, "size"):
            glare.size = 7
    else:                                      # Blender 5.x
        _set_socket(glare, ("Type",), "Fog Glow")
        _set_socket(glare, ("Quality",), "Medium")
        _set_socket(glare, ("Threshold",), float(threshold))
        _set_socket(glare, ("Strength",), max(0.0, min(1.0, (float(mix) + 1.0) / 2.0)))   # mix -0.58 -> ~0.21 (subtle)
        _set_socket(glare, ("Size",), 7.0 / 16.0)

    comp = _composite_output(nt)
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs[0])


def configure_hybrid_scene(
    profile: RenderProfile = DEFAULT_PROFILE,
    samples_override: Optional[int] = None,
    exposure_override: Optional[float] = None,
) -> dict:
    """Configure Blender Cycles CPU for crisp 1080x1920 Hybrid Early-2000s / Indie 3D rendering."""
    if bpy is None:
        raise RuntimeError("configure_hybrid_scene must run inside Blender.")

    scene = bpy.context.scene
    render = scene.render

    # 1. Resolution & 30fps JPEG output (compatible with captions.py, sheet.py, fillcheck.py, encode_chunk.sh)
    render.resolution_x = profile.width
    render.resolution_y = profile.height
    render.resolution_percentage = 100
    render.fps = profile.fps
    render.fps_base = 1.0
    render.image_settings.file_format = "JPEG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.quality = profile.jpeg_quality
    render.film_transparent = False
    render.use_freestyle = False  # Strictly OFF for Hybrid Early-2000s / Indie 3D style

    # 2. Cycles CPU fast low-poly configuration
    render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(samples_override if samples_override is not None else profile.samples)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = profile.adaptive_threshold
    scene.cycles.use_denoising = profile.use_denoising
    if hasattr(scene.cycles, "denoiser"):
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    if hasattr(scene.cycles, "denoising_input_passes"):
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.seed = profile.seed
    scene.cycles.use_animated_seed = False

    # Fast bounce budget ideal for low-poly + fake volumetric cones/halos
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 2
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 8

    # 3. Color management (AgX / Standard fallback)
    cm = scene.view_settings
    try:
        cm.view_transform = profile.view_transform
    except TypeError:
        cm.view_transform = "Standard"
    try:
        cm.look = profile.look
    except TypeError:
        try:
            cm.look = "None"
        except Exception:
            pass
    cm.exposure = exposure_override if exposure_override is not None else profile.exposure
    cm.gamma = 1.0

    # 3b. Blender 5.x: run the compositor on the CPU (no GPU/EGL context needed on GitHub Actions runners)
    if hasattr(render, "compositor_device"):
        try:
            render.compositor_device = "CPU"
        except Exception:
            pass

    # 4. Selective Fog Glow for fake volumetric aura
    if profile.enable_bloom_glow:
        setup_selective_bloom(scene, threshold=profile.bloom_threshold, mix=profile.bloom_mix)

    return {
        "engine": "CYCLES_CPU",
        "resolution": f"{profile.width}x{profile.height}",
        "fps": profile.fps,
        "samples": scene.cycles.samples,
        "freestyle": False,
        "bloom": profile.enable_bloom_glow,
    }
