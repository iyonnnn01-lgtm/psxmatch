import sys, os
sys.path.insert(0, os.getcwd())
import bpy
from engine_bpy.compat import ensure_compositor_nodes
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
nt = ensure_compositor_nodes(sc)
print("PROBE nt", type(nt).__name__, getattr(nt, "bl_idname", None), "has use_nodes:", hasattr(sc, "use_nodes"), "has cng:", hasattr(sc, "compositing_node_group"))
g = nt.nodes.new("CompositorNodeGlare")
base = set(dir(bpy.types.Node))
print("PROBE glare_attrs", [a for a in dir(g) if not a.startswith("_") and a not in base])
def dv(i):
    v = getattr(i, "default_value", None)
    try: return tuple(v)
    except Exception: return v
print("PROBE glare_inputs", [(i.name, i.bl_idname, dv(i)) for i in g.inputs])
print("PROBE glare_outputs", [o.name for o in g.outputs])
for s in g.inputs:
    if s.name in ("Type", "Quality"):
        try: print("PROBE enum", s.name, [e.name for e in s.enum_items])
        except Exception as e: print("PROBE enum err", s.name, e)
for t in ("CompositorNodeComposite", "NodeGroupOutput", "CompositorNodeRLayers"):
    try:
        n = nt.nodes.new(t); print("PROBE new_ok", t, [i.name for i in n.inputs], [o.name for o in n.outputs])
    except Exception as e: print("PROBE new_fail", t, repr(e))
try: print("PROBE interface", [(i.name, i.in_out, i.socket_type) for i in nt.interface.items_tree])
except Exception as e: print("PROBE interface err", repr(e))
