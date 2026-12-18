"""Smooth Hybrid PSX Cycles CPU Render Configuration (v31).

Polishes visual smoothness & anti-aliasing while preserving the iconic PSX / Early-2000s Hybrid style:
- Cycles CPU + OpenImageDenoise (PREFILTER='ACCURATE', RGB_ALBEDO_NORMAL)
- Blackman-Harris pixel filter (width 1.4) for velvety crisp edges without blur or flicker
- 32 samples (final) / 20 (QA stills) / 12 (anim_preview), adaptive threshold 0.02, 6 light bounces
- Freestyle Ink Outlines OFF
- Compositor: High-quality Selective Fog Glow + subtle cinematic Color Balance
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
    samples: int = 32            # Smooth, clean OIDN result on real human skin & soft shadows
    adaptive_threshold: float = 0.02
    use_denoising: bool = True
    seed: int = 202631
    view_transform: str = "AgX"
    look: str = "AgX - Medium High Contrast"
    exposure: float = 0.08
    enable_bloom_glow: bool = True
    bloom_threshold: float = 1.08
    bloom_mix: float = -0.62     # Clean subtle volumetric aura without washing out PSX colors
    jpeg_quality: int = 98


DEFAULT_PROFILE = RenderProfile()


def setup_smooth_hybrid_compositor(scene, threshold: float = 1.08, mix: float = -0.62) -> None:
    """Attach smooth Selective Fog Glow + gentle warm-highlight / cool-shadow Color Balance."""
    nt = ensure_compositor_nodes(scene)
    if nt is None:
        return
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = threshold
    if hasattr(glare, "mix"):
        glare.mix = mix
    if hasattr(glare, "size"):
        glare.size = 7

    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    # Subtle cinematic polish: slightly cool clean shadows, neutral mids, crisp warm highlights
    cb.lift = (0.985, 0.992, 1.012)
    cb.gamma = (1.00, 1.00, 1.00)
    cb.gain = (1.02, 1.008, 0.988)

    try:
        comp = nt.nodes.new("CompositorNodeComposite")
    except RuntimeError:
        comp = nt.nodes.new("NodeGroupOutput")

    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], comp.inputs[0])


def configure_hybrid_scene(
    profile: RenderProfile = DEFAULT_PROFILE,
    samples_override: Optional[int] = None,
    exposure_override: Optional[float] = None,
) -> dict:
    """Configure Blender Cycles CPU for silky-smooth 1080x1920 Hybrid PSX rendering."""
    if bpy is None:
        raise RuntimeError("configure_hybrid_scene must run inside Blender.")

    scene = bpy.context.scene
    render = scene.render

    # 1. Sharp 9:16 output (high-quality JPEG for zero banding on smooth sky/skin gradients)
    render.resolution_x = profile.width
    render.resolution_y = profile.height
    render.resolution_percentage = 100
    render.fps = profile.fps
    render.fps_base = 1.0
    render.image_settings.file_format = "JPEG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.quality = profile.jpeg_quality
    render.film_transparent = False
    render.use_freestyle = False

    # 2. Smooth Cycles CPU settings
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
    if hasattr(scene.cycles, "denoising_prefilter"):
        try:
            scene.cycles.denoising_prefilter = "ACCURATE"
        except Exception:
            pass
    if hasattr(scene.cycles, "pixel_filter_type"):
        scene.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
    if hasattr(scene.cycles, "filter_width"):
        scene.cycles.filter_width = 1.4

    scene.cycles.seed = profile.seed
    scene.cycles.use_animated_seed = False

    # Balanced bounce budget for smooth human skin & clean light wrap while staying fast on 20 CPU runners
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 10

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

    # 4. Compositor Selective Fog Glow + subtle polish
    if profile.enable_bloom_glow:
        setup_smooth_hybrid_compositor(scene, threshold=profile.bloom_threshold, mix=profile.bloom_mix)

    return {
        "engine": "CYCLES_CPU_SMOOTH_HYBRID",
        "resolution": f"{profile.width}x{profile.height}",
        "fps": profile.fps,
        "samples": scene.cycles.samples,
        "freestyle": False,
        "bloom": profile.enable_bloom_glow,
    }
