"""Clean Indie-Hybrid PSX Cycles CPU Render Configuration (v35).

Tuned to match bright, punchy Early-2000s / Indie 3D explainer aesthetics (NOT dark muddy CGI):
- Color management: `Standard` view transform (vivid solid colors + clean shadows), optional `AgX` override
- Cycles CPU + OpenImageDenoise (`PREFILTER='ACCURATE'`, `RGB_ALBEDO_NORMAL`)
- Blackman-Harris pixel filter (width 1.4), 24 samples final / 16 stills / 10 anim_preview, 4 bounces (fast!)
- Freestyle Ink Outlines OFF
- Compositor: Lightweight Selective Fog Glow (threshold 1.08) for fake volumetric cones, halos & LED signs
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
    samples: int = 32            # Realistic GI quality on 20 CPU runners with OIDN ACCURATE
    adaptive_threshold: float = 0.025
    use_denoising: bool = True
    seed: int = 202635
    view_transform: str = "AgX"        # Filmic-style tone mapping: natural highlight roll-off, realistic skin & light falloff
    look: str = "None"
    exposure: float = 0.35
    enable_bloom_glow: bool = True
    bloom_threshold: float = 1.25
    bloom_mix: float = -0.72     # Subtle lens glow on emissives only
    jpeg_quality: int = 97


DEFAULT_PROFILE = RenderProfile()


def setup_smooth_hybrid_compositor(scene, threshold: float = 1.08, mix: float = -0.60) -> None:
    """Attach clean Selective Fog Glow so only emissive light cones, halos, LEDs, & X-Rays bloom softly."""
    nt = ensure_compositor_nodes(scene)
    if nt is None:
        return
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    if hasattr(glare, "glare_type"):
        # Blender 4.x: glare options are node properties
        glare.glare_type = "FOG_GLOW"
        glare.quality = "HIGH"
        glare.threshold = threshold
        if hasattr(glare, "mix"):
            glare.mix = mix
        if hasattr(glare, "size"):
            glare.size = 7
    else:
        # Blender 5.x: glare options became input sockets (Type/Quality/Threshold/Strength/Size)
        def _set(name, value):
            sock = glare.inputs.get(name)
            if sock is not None:
                try:
                    sock.default_value = value
                except (TypeError, ValueError):
                    pass
        _set("Type", "Fog Glow")
        _set("Quality", "High")
        _set("Threshold", threshold)
        _set("Strength", max(0.0, (mix + 1.0) / 2.0))  # old mix -1..1 -> glare weight 0..1
        _set("Size", 0.5)

    comp = None
    try:
        comp = nt.nodes.new("CompositorNodeComposite")
    except RuntimeError:
        # Blender 5.x removed the Composite node: output through a Group Output with an Image socket
        iface = getattr(nt, "interface", None)
        if iface is not None and not any(getattr(i, "name", "") == "Image" for i in iface.items_tree):
            iface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        comp = nt.nodes.new("NodeGroupOutput")

    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs[0])


def configure_hybrid_scene(
    profile: RenderProfile = DEFAULT_PROFILE,
    samples_override: Optional[int] = None,
    exposure_override: Optional[float] = None,
    view_transform_override: Optional[str] = None,
) -> dict:
    """Configure Blender Cycles CPU for crisp, bright 1080x1920 Clean Indie-Hybrid PSX rendering."""
    if bpy is None:
        raise RuntimeError("configure_hybrid_scene must run inside Blender.")

    scene = bpy.context.scene
    render = scene.render

    render.resolution_x = profile.width
    render.resolution_y = profile.height
    render.resolution_percentage = 100
    render.fps = profile.fps
    render.fps_base = 1.0
    render.image_settings.file_format = "JPEG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.quality = profile.jpeg_quality
    render.film_transparent = False
    render.use_freestyle = False  # Strictly OFF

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

    # Realistic light transport: proper multi-bounce GI, soft contact shadows, tamed fireflies
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.sample_clamp_indirect = 8.0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    if hasattr(scene.cycles, "use_light_tree"):
        scene.cycles.use_light_tree = True

    cm = scene.view_settings
    vt = view_transform_override or profile.view_transform
    try:
        cm.view_transform = vt
    except TypeError:
        for fallback in ("Filmic", "Standard"):
            try:
                cm.view_transform = fallback
                break
            except TypeError:
                continue
    try:
        cm.look = profile.look if vt == profile.view_transform else "None"
    except TypeError:
        pass
    if vt == "AgX" and cm.view_transform == "AgX":
        try:
            cm.look = "AgX - Medium High Contrast"
        except TypeError:
            pass
    cm.exposure = exposure_override if exposure_override is not None else profile.exposure
    cm.gamma = 1.0

    # Blender 5.x compositor may run on the GPU module (needs EGL/GL): force CPU for headless runners.
    if hasattr(render, "compositor_device"):
        try:
            render.compositor_device = "CPU"
        except (TypeError, ValueError):
            pass

    if profile.enable_bloom_glow:
        setup_smooth_hybrid_compositor(scene, threshold=profile.bloom_threshold, mix=profile.bloom_mix)

    return {
        "engine": "CYCLES_CPU_CLEAN_INDIE_HYBRID",
        "resolution": f"{profile.width}x{profile.height}",
        "fps": profile.fps,
        "samples": scene.cycles.samples,
        "view_transform": cm.view_transform,
        "freestyle": False,
        "bloom": profile.enable_bloom_glow,
    }
