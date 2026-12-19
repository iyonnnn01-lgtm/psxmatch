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
    """Enable compositor and return node_tree safely across Blender 4.x and 5.x."""
    if hasattr(scene, "use_nodes"):
        try:
            scene.use_nodes = True
        except Exception:
            pass
    if hasattr(scene, "compositing_node_group") and scene.compositing_node_group is not None:
        return scene.compositing_node_group
    if getattr(scene, "node_tree", None) is not None:
        return scene.node_tree
    # Blender 5.x fallback: create compositing node tree if missing
    if bpy is not None and hasattr(scene, "compositing_node_group"):
        ng = bpy.data.node_groups.new("PSXMatchCompositor", "CompositorNodeTree")
        scene.compositing_node_group = ng
        return ng
    return None


def set_shade_smooth(obj, smooth: bool = True) -> None:
    """Apply smooth or flat polygon shading safely in headless Blender without requiring viewport context."""
    if obj is None or obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    vals = [bool(smooth)] * len(mesh.polygons)
    if vals:
        mesh.polygons.foreach_set("use_smooth", vals)
    mesh.update()


def iter_fcurves(datablock):
    """Yield every F-Curve of a datablock's action on Blender 4.x (action.fcurves) and 5.x (layered actions)."""
    ad = getattr(datablock, "animation_data", None)
    act = getattr(ad, "action", None) if ad else None
    if act is None:
        return
    if hasattr(act, "fcurves"):  # Blender <= 4.5
        yield from act.fcurves
        return
    slot = getattr(ad, "action_slot", None)  # Blender >= 4.4 / 5.x layered actions
    for layer in getattr(act, "layers", []):
        for strip in getattr(layer, "strips", []):
            for cb in getattr(strip, "channelbags", []):
                if slot is None or getattr(cb, "slot", None) == slot or getattr(cb, "slot_handle", None) == getattr(slot, "handle", None):
                    yield from cb.fcurves
