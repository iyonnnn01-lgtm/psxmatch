"""Version compatibility helpers across Blender 4.2 LTS, 4.5 LTS, and 5.x LTS."""

try:
    import bpy
except ImportError:
    bpy = None


def blender_version_tuple():
    if bpy is None:
        return (0, 0, 0)
    return tuple(bpy.app.version)


def ensure_material_nodes(mat):
    """Return editable node_tree safely on both Blender 4.x and Blender 5.x."""
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        try:
            mat.use_nodes = True
        except Exception:
            pass
    if mat.node_tree is None:
        raise RuntimeError(f"Material {mat.name} has no node_tree.")
    return mat.node_tree


def ensure_world_nodes(world):
    if hasattr(world, "use_nodes") and not world.use_nodes:
        try:
            world.use_nodes = True
        except Exception:
            pass
    return world.node_tree


def ensure_compositor_nodes(scene):
    """Enable compositor and return its node tree safely across Blender 4.x and 5.x.

    Blender 5.x: the compositor is a node group (scene.compositing_node_group); Scene.use_nodes is deprecated.
    Blender 4.x: scene.use_nodes + scene.node_tree.
    """
    if bpy is not None and hasattr(scene, "compositing_node_group"):
        if scene.compositing_node_group is None:
            try:
                scene.compositing_node_group = bpy.data.node_groups.new("PSXMatchCompositor", "CompositorNodeTree")
            except Exception:
                pass
        if scene.compositing_node_group is not None:
            return scene.compositing_node_group
    if hasattr(scene, "use_nodes"):
        try:
            scene.use_nodes = True
        except Exception:
            pass
    return getattr(scene, "node_tree", None)


def set_shade_smooth(obj, smooth: bool = True) -> None:
    """Apply smooth or flat polygon shading safely in headless Blender without requiring viewport context."""
    if obj is None or obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    vals = [bool(smooth)] * len(mesh.polygons)
    if vals:
        mesh.polygons.foreach_set("use_smooth", vals)
    mesh.update()
