import sys, glob
sys.path.insert(0, ".")
import bpy
for f in sorted(glob.glob("props/police*.glb")+glob.glob("props/*car*.glb")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=f)
    print("GALLERY GLB", f)
    for im in bpy.data.images:
        print("GALLERY  image", im.name, tuple(im.size), "has_data", im.has_data, "packed", bool(im.packed_file), "src", im.source, "fp", im.filepath)
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        print("GALLERY  mesh", o.name, "verts", len(o.data.vertices), "uv", [u.name for u in o.data.uv_layers], "colattr", [a.name for a in o.data.color_attributes])
        for s in o.material_slots:
            m = s.material
            if not m: continue
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            links = [(l.from_node.type, l.from_node.name, l.to_socket.name) for l in m.node_tree.links]
            print("GALLERY   mat", m.name, "base", tuple(round(x,2) for x in b.inputs["Base Color"].default_value) if b else None, links)
