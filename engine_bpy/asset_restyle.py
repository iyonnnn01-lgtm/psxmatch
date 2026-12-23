"""asset_restyle.py — ambil BENTUK aset luar (HuggingFace / Poly / SimReady / 0 A.D.), ganti gayanya ke gaya skill.

Gaya skill = satin realistis (AgX, GI) yang sama dengan Rocketbox + world_realism:
  - tekstur asli dibuang detailnya: gambar diperkecil ke `tint_px` (default 24 px, interpolasi halus) sehingga
    hanya WARNA dasar yang tersisa (logo/kotoran/noise foto hilang);
  - material diganti ke Principled satin: roughness 0.62, metallic 0, specular 0.4, variasi warna halus;
  - bentuk dirapikan: smooth shading + bevel tipis, dan anggaran segitiga otomatis (decimate) supaya
    aset 200 rb tri tidak memperlambat render.

Pemakaian:
    from engine_bpy.asset_restyle import load_prop_skill
    root = load_prop_skill("props/kursi.glb", "kursi", style="skill", target_height=0.9, max_tris=15000)

style: "skill" (default) | "photo" (tekstur asli, Linear/Cubic) | "pixel" (tekstur asli, Closest)
tint_px: ketajaman warna gaya skill. Logo/label jadi noda kabur; turunkan (4–8) agar noda memudar jadi warna rata,
         naikkan (48–128) untuk atlas warna (colormap) yang blok-blok warnanya harus tetap terpisah.
"""

import math
from pathlib import Path
from typing import Optional, Tuple

try:
    import bpy
    from mathutils import Vector
except ImportError:  # modul ini hanya berjalan di dalam Blender
    bpy = None

DEFAULT_MAX_TRIS = 15000
TINT_PX = 24


def _meshes(root):
    return [o for o in [root, *root.children_recursive] if o.type == "MESH"]


def count_tris(root, evaluated: bool = False) -> int:
    total = 0
    if evaluated:
        dg = bpy.context.evaluated_depsgraph_get()
    for o in _meshes(root):
        if evaluated:
            eo = o.evaluated_get(dg)
            me = eo.to_mesh()
            total += sum(max(1, len(p.vertices) - 2) for p in me.polygons)
            eo.to_mesh_clear()
        else:
            total += sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
    return total


def _weld(obj, dist: float = 1e-5) -> None:
    """Hasil impor glTF memecah vertex di tiap jahitan UV/normal; tanpa menyatukannya Decimate merobek mesh
    (lubang). UV tetap aman karena disimpan per-loop."""
    import bmesh

    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
        bm.to_mesh(obj.data)
    finally:
        bm.free()
    obj.data.update()


def limit_triangles(root, max_tris: int = DEFAULT_MAX_TRIS) -> Tuple[int, int]:
    """Decimate (COLLAPSE) semua mesh secara proporsional bila total tri > max_tris.
    Modifier dibiarkan aktif (dievaluasi saat render). Mengembalikan (tri_awal, tri_target)."""
    before = count_tris(root)
    if not max_tris or before <= max_tris:
        return before, before
    ratio = max(0.01, min(1.0, max_tris / before))
    for o in _meshes(root):
        n = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        if n < 400:
            continue
        if o.data.shape_keys is not None:
            o.shape_key_clear()
        _weld(o)
        mod = o.modifiers.new("PSX_AssetBudget", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        mod.use_collapse_triangulate = True
    return before, int(before * ratio)


def _tint_image(img, px: int):
    """Salinan gambar diperkecil ke px×px (halus) -> hanya warna dasar."""
    try:
        small = img.copy()
        small.name = f"{img.name}_tint"
        small.scale(px, px)
        return small
    except Exception:
        return img


def _skill_material(mat, tint_px: int, size_hint: float) -> None:
    from .compat import ensure_material_nodes

    nt = ensure_material_nodes(mat)
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return
    # buang peta PBR (normal/roughness/metallic/emission) — gaya skill hanya butuh warna dasar
    for sock in ("Normal", "Roughness", "Metallic", "Emission Color", "Coat Weight"):
        if sock in bsdf.inputs:
            for lk in list(bsdf.inputs[sock].links):
                nt.links.remove(lk)
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.4
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 0.0

    base = bsdf.inputs["Base Color"]
    tex_nodes = [n for n in nt.nodes if n.type == "TEX_IMAGE"]
    for n in tex_nodes:
        img = n.image
        ok = img is not None and (img.packed_file or img.has_data or img.size[0] > 0)
        if ok:
            n.image = _tint_image(img, tint_px)
            n.interpolation = "Cubic"
            n.extension = "EXTEND"
        else:  # tekstur hilang -> abu netral, bukan magenta
            for lk in list(base.links):
                nt.links.remove(lk)
            base.default_value = (0.42, 0.44, 0.47, 1.0)

    # variasi warna sangat halus (anti "plastik rata") — koordinat Object supaya ikut skala aset
    if base.links:
        src = base.links[0].from_socket
        coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 6.0 / max(0.05, size_hint)
        noise.inputs["Detail"].default_value = 3.0
        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["To Min"].default_value = 0.93
        ramp.inputs["To Max"].default_value = 1.06
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Value"])
        nt.links.new(src, mix.inputs["A"])
        nt.links.new(ramp.outputs["Result"], mix.inputs["B"])
        nt.links.new(mix.outputs["Result"], base)


def restyle_to_skill_look(root, tint_px: int = TINT_PX, max_tris: Optional[int] = DEFAULT_MAX_TRIS, bevel: bool = True):
    """Terapkan gaya skill ke hasil import. Mengembalikan dict laporan."""
    from .compat import set_shade_smooth

    meshes = _meshes(root)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    dim = max(0.05, (Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
                     - Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))).length) if pts else 1.0
    sc = abs(root.scale.x) or 1.0
    dim = dim / sc  # ukuran dalam satuan lokal mesh (modifier & koordinat Object bekerja di sini)
    done = set()
    for o in meshes:
        set_shade_smooth(o, True)
        for s in o.material_slots:
            if s.material is not None and s.material.name not in done:
                done.add(s.material.name)
                _skill_material(s.material, tint_px, dim)
    before, target = limit_triangles(root, max_tris or 0)
    if bevel and before <= 8000:  # bevel melipatgandakan tri; hanya untuk prop kecil
        for o in meshes:
            try:
                m = o.modifiers.new("PSX_Bevel", "BEVEL")
                m.width = max(0.002, dim * 0.003)
                m.segments = 2
                m.limit_method = "ANGLE"
                m.angle_limit = math.radians(35.0)
            except Exception:
                pass
    return {"tris_src": before, "tris_budget": target, "materials": len(done)}


def load_prop_skill(
    filepath: str,
    name_prefix: str = "Prop",
    style: str = "skill",
    target_height: Optional[float] = None,
    location: Tuple[float, float, float] = (0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    max_tris: Optional[int] = DEFAULT_MAX_TRIS,
    tint_px: int = TINT_PX,
):
    """Impor .glb lalu terapkan style. style="skill" = bentuk saja + material skill."""
    from .materials_hybrid import hybridize_imported_glb

    tier = "pixel" if style == "pixel" else "photo"
    root = hybridize_imported_glb(filepath, name_prefix=name_prefix, tier=tier, target_height=target_height,
                                  location=location, rotation_z_deg=rotation_z_deg)
    report = {"style": style}
    if style == "skill":
        report.update(restyle_to_skill_look(root, tint_px=tint_px, max_tris=max_tris))
    elif max_tris:
        report["tris_src"], report["tris_budget"] = limit_triangles(root, max_tris)
    root["psx_restyle"] = report["style"]
    return root


def list_prop_actions(root) -> list:
    """Nama action pada aset beranimasi (mis. unit/fauna 0 A.D.) yang diimpor di bawah `root`."""
    if bpy is None:
        return []
    names = set()
    for arm in (o for o in root.children_recursive if o.type == "ARMATURE"):
        ad = arm.animation_data
        if ad is None:
            continue
        if ad.action is not None:
            names.add(ad.action.name)
        for tr in ad.nla_tracks:
            names.update(st.action.name for st in tr.strips if st.action is not None)
    return sorted(names)


def play_prop_animation(root, hint: str = "walk", frame_start: int = 1, loop: bool = True) -> dict:
    """Pilih & putar action pada prop beranimasi (NLA strip: aman di Blender 4.x/5.x, tanpa menyentuh fcurve).

    hint: potongan nama action (tidak peka huruf besar/kecil), mis. "walk", "gallop", "idle"; bila tak ada yang cocok,
    action yang sudah aktif pada armature dipakai. frame_start: frame adegan tempat action mulai. loop: ulangi action
    sampai akhir adegan. Mengembalikan {"armatures": n, "action": nama atau None}.
    """
    if bpy is None:
        raise RuntimeError("play_prop_animation must run inside Blender.")
    hint = (hint or "").lower()
    arms = [o for o in root.children_recursive if o.type == "ARMATURE"]
    own = set()  # hanya action milik prop ini (bpy.data.actions bersama semua prop di adegan)
    for arm in arms:
        ad = arm.animation_data
        if ad is None:
            continue
        if ad.action is not None:
            own.add(ad.action)
        for tr in ad.nla_tracks:
            own.update(st.action for st in tr.strips if st.action is not None)
    cands = [a for a in own if hint and hint in a.name.lower()]
    if not cands and arms:  # importer tidak selalu menautkan semua action ke armature: cari di seluruh data
        cands = [a for a in bpy.data.actions if hint and hint in a.name.lower()]
    forced = sorted(cands, key=lambda a: a.name)[0] if cands else None
    used = None
    end = max(bpy.context.scene.frame_end, int(frame_start) + 1)
    for arm in arms:
        ad = arm.animation_data or arm.animation_data_create()
        act = forced or ad.action
        if act is None:
            continue
        for tr in list(ad.nla_tracks):  # track NLA bawaan importer memutar semua action sekaligus
            ad.nla_tracks.remove(tr)
        ad.action = None
        dur = max(1.0, act.frame_range[1] - act.frame_range[0])
        track = ad.nla_tracks.new()
        track.name = "psx_prop_anim"
        strip = track.strips.new(act.name, int(frame_start), act)
        if loop:
            strip.repeat = max(1.0, (end - frame_start) / dur + 1.0)
        used = act.name
    return {"armatures": len(arms), "action": used}
