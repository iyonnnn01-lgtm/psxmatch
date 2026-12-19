import sys, os, math
sys.path.insert(0, ".")
import bpy
from mathutils import Vector
from engine_bpy.human_mpfb import _try_import_mpfb
bpy.ops.wm.read_factory_settings(use_empty=True)
api = _try_import_mpfb(); HS = api["HumanService"]; AS = api["AssetService"]; HP = api["HumanObjectProperties"]
OUT = "gallery"; os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 10; sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 300, 533
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.68, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.2
sun = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN")); sun.data.energy = 3; sun.rotation_euler = (math.radians(50), 0, math.radians(-30)); sc.collection.objects.link(sun)
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 40
base = HS.create_human()
try: HP.set_value("gender", 0.9, entity_reference=base)
except Exception: pass
try: api["TargetService"].reapply_macro_details(base)
except Exception: pass
items = {}
for sec in ("clothes", "hair"):
    a = AS.list_mhclo_assets(sec)
    for k in (a if isinstance(a, dict) else a):
        p = str(k); n = os.path.basename(p).replace(".mhclo", "")
        if ".user" in p: continue
        items[(sec, n)] = p
WANT = {
 "body": ["male_casualsuit01","male_casualsuit02","male_casualsuit03","male_casualsuit04","male_casualsuit05","male_casualsuit06","male_worksuit01","male_elegantsuit01","toigo_male_suit_3","toigo_male_double-breasted_suit","toigo_male_suit_tie_and_jacket","toigo_fisherman_sweater","cortu_cargo_pants","female_casualsuit01","female_casualsuit02","female_elegantsuit01","toigo_female_suit_2","joepal_crude_t-shirt_female","toigo_keyhole_tank_top","shoes01","shoes02","shoes03","shoes04","shoes05","shoes06","culturalibre_male_boots"],
 "head": ["fedora_cocked","joepal_xmas_cap","mrgreaterthan_m1_helmet","grinsegold_uncle_joshis_hat","frankyaye_glasses_library_male","kwnet_at_optical_glasses","spamrakuen_tbm_glasses_frames_01","spamrakuen_sagerfrogs_glasses_03","spamrakuen_sagerfrogs_glasses_04","ews_3d_glasses","hair:short01","hair:short02","hair:short03","hair:short04","hair:cortu_short_messy_hair","hair:bob01","hair:bob02","hair:long01","hair:afro01","hair:braid01"],
}
def view(kind):
    bpy.context.view_layer.update()
    pts = [base.matrix_world @ Vector(c) for c in base.bound_box]; top = max(p.z for p in pts)
    if kind == "body": cam.location = (0, -4.6, top * 0.5); tgt = Vector((0, 0, top * 0.5)); cam.data.lens = 38
    else: cam.location = (0, -1.3, top - 0.1); tgt = Vector((0, 0, top - 0.1)); cam.data.lens = 50
    d = tgt - cam.location; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
for kind, names in WANT.items():
    view(kind)
    for nm in names:
        sec = "hair" if nm.startswith("hair:") else "clothes"; n = nm.replace("hair:", "")
        p = items.get((sec, n))
        if not p: print("GALLERY missing", nm); continue
        try:
            obj = HS.add_mhclo_asset(p, base, asset_type=sec, set_up_rigging=False, interpolate_weights=False)
        except Exception as e:
            print("GALLERY fail", nm, e); continue
        sc.render.filepath = f"{OUT}/{kind}__{n}.png"
        bpy.ops.render.render(write_still=True)
        print("GALLERY ok", kind, n, "verts", len(obj.data.vertices))
        bpy.data.objects.remove(obj, do_unlink=True)
