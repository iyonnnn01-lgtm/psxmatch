#!/usr/bin/env python3
"""psx_assets.py: Automatic Retro PS1 / PSX GLB Asset Searcher, Fetcher, Converter & Procedural GLB Generator.

Commands:
  search   python3 psx_assets.py search "<query>" [--source all|polypizza|sketchfab|curated] [--limit 10]
           Search free low-poly GLB assets across Poly Pizza, Sketchfab (downloadable PS1/PSX), and curated CC0/free PSX packs.
  fetch    python3 psx_assets.py fetch "<query>" [--out web/props] [--name slug] [--tex-res 64] [--colors 24] [--offline]
           Downloads the best matching GLB (Poly Pizza CC0 / Sketchfab if SKETCHFAB_TOKEN set), runs psxify,
           updates <out>/manifest.json (for credits.mjs), and automatically falls back to procedural generation if offline/unfound.
  psxify   python3 psx_assets.py psxify <in.glb> <out.glb> [--max 64] [--colors 24] [--unlit]
           Converts ANY .glb (itch.io, Sketchfab, Poly Pizza, Mixamo, Forma) into authentic PS1 style:
           downscales embedded textures to <=64px NEAREST + optional color quantization, forces all glTF samplers to NEAREST (9728),
           strips heavy PBR maps (normal, metallicRoughness, occlusion), sets roughness=1 / metalness=0.
  generate python3 psx_assets.py generate <archetype> <out.glb> [--color #hex] [--label "TEXT"] [--scale 1.0]
           Generates a valid binary glTF 2.0 (.glb) faceted low-poly PS1 prop with embedded 64x64 pixel PNG texture offline.
           Archetypes: money_pile, table, chair, police_car, fbi_van, car, paperclip, billboard, crate, building,
                       house, tree, safe, briefcase, helicopter, magnet, envelope, barrel, lamppost, fence, rock, generic.
  ensure   python3 psx_assets.py ensure <name1> <name2> ... [--out web/props] [--offline] [--tex-res 64]
           Ensures every named prop exists in <out>/<name>.glb (reuses existing, fetches online if allowed, else generates procedurally).

Needs: Python 3 + Pillow + numpy (already installed in ricksmatch). Zero extra packages required.
"""
import io
import json
import math
import os
import re
import struct
import sys
import urllib.parse
import urllib.request
import numpy as np
from PIL import Image, ImageDraw

_OPENER = urllib.request.build_opener()
_OPENER.addheaders = [("User-Agent", "ricksmatch-psx-assets/1.0 (Retro PS1 GLB Loader)")]
urllib.request.install_opener(_OPENER)

# Curated catalog of free PS1 / PSX / low-poly GLB packs (for discovery & reference)
CURATED_PACKS = [
    {"id": "psx_mega_pack", "title": "PSX Mega Pack (595 GLB props: office, hospital, metro, apartments)", "source": "itch.io/hopefulsham", "url": "https://itch.io/game-assets/free/tag-glb/tag-psx", "license": "CC0 / Free Commercial", "tags": ["office", "room", "furniture", "table", "chair", "hospital", "city", "props", "interior"]},
    {"id": "psx_cars_ggbot", "title": "PSX Style Cars (sedan, police, taxi, van)", "source": "itch.io/GGBotNet", "url": "https://ggbot.itch.io/", "license": "CC0", "tags": ["car", "police", "fbi", "van", "vehicle", "taxi", "ambulance", "road"]},
    {"id": "psx_urban_stacked", "title": "PSX Style Urban Stacked Pack (200+ modular city assets)", "source": "itch.io/valsekamerplant", "url": "https://itch.io/game-assets/free/tag-glb/tag-psx", "license": "Free Commercial", "tags": ["city", "building", "street", "lamp", "fence", "sign", "billboard"]},
    {"id": "psx_nature_crow", "title": "Retro PSX Tree & Nature Pack", "source": "itch.io/ElegantCrow", "url": "https://itch.io/game-assets/free/tag-glb/tag-psx", "license": "Free Commercial", "tags": ["tree", "grass", "rock", "nature", "forest", "field"]},
    {"id": "quaternius_cc0", "title": "Quaternius Low-Poly CC0 GLB Packs (Characters, Vehicles, City, Props)", "source": "quaternius.com", "url": "https://quaternius.com/", "license": "CC0", "tags": ["character", "npc", "car", "building", "tree", "furniture", "props", "animal"]},
    {"id": "poly_pizza_cc0", "title": "Poly Pizza 10,000+ Low-Poly GLB Library", "source": "poly.pizza", "url": "https://poly.pizza/", "license": "CC0 / CC-BY", "tags": ["all", "props", "money", "table", "car", "police", "house", "building", "office", "item"]},
    {"id": "sketchfab_ps1", "title": "Sketchfab Downloadable PS1 / PSX Tag", "source": "sketchfab.com", "url": "https://sketchfab.com/tags/psx", "license": "CC0 / CC-BY (check per model)", "tags": ["ps1", "psx", "npc", "fbi", "police", "retro", "character", "room"]},
]

# ---------------------------------------------------------------------------
# Online Search Helpers (Poly Pizza + Sketchfab API v3 + Curated)
# ---------------------------------------------------------------------------
def search_polypizza(query: str, limit: int = 8):
    results = []
    q = urllib.parse.quote(query)
    key = os.environ.get("POLYPIZZA_API_KEY", "")
    urls = []
    if key:
        urls.append((f"https://api.poly.pizza/v1.1/search/{q}", {"x-auth-token": key}))
    urls.append((f"https://api.poly.pizza/v1/search/{q}", {}))
    for url, hdrs in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ricksmatch-psx-assets/1.0", **hdrs})
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            items = data.get("results") if isinstance(data, dict) else (data if isinstance(data, list) else [])
            for it in items[:limit]:
                dl = it.get("Download") or it.get("download") or it.get("glb") or ""
                lic = it.get("Licence") or it.get("license") or "CC-BY 3.0"
                results.append({
                    "source": "polypizza",
                    "id": str(it.get("ID") or it.get("id") or ""),
                    "title": it.get("Title") or it.get("title") or query,
                    "author": it.get("Creator", {}).get("Username") if isinstance(it.get("Creator"), dict) else str(it.get("Creator") or "Poly Pizza"),
                    "license": lic,
                    "tris": it.get("Tri Count") or it.get("triCount") or 0,
                    "download_url": dl,
                    "page_url": f"https://poly.pizza/m/{it.get('ID') or it.get('id') or ''}",
                })
            if results:
                return results
        except Exception:
            continue
    return results


def search_sketchfab(query: str, limit: int = 8):
    results = []
    params = urllib.parse.urlencode({
        "type": "models",
        "q": f"{query} lowpoly",
        "downloadable": "true",
        "sort_by": "-likeCount",
        "count": str(limit),
    })
    url = f"https://api.sketchfab.com/v3/search?{params}"
    headers = {"User-Agent": "ricksmatch-psx-assets/1.0"}
    tok = os.environ.get("SKETCHFAB_TOKEN", "")
    if tok:
        headers["Authorization"] = f"Token {tok}"
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        for it in data.get("results", [])[:limit]:
            lic = (it.get("license") or {}).get("slug", "cc-by")
            results.append({
                "source": "sketchfab",
                "id": it.get("uid", ""),
                "title": it.get("name", query),
                "author": (it.get("user") or {}).get("displayName", "Sketchfab"),
                "license": lic.upper(),
                "tris": it.get("faceCount", 0),
                "download_url": f"https://api.sketchfab.com/v3/models/{it.get('uid', '')}/download",
                "page_url": it.get("viewerUrl", ""),
            })
    except Exception:
        pass
    return results


def search_curated(query: str, limit: int = 8):
    toks = set(re.findall(r"[a-z0-9]+", query.lower()))
    scored = []
    for p in CURATED_PACKS:
        hay = set(p["tags"]) | set(re.findall(r"[a-z0-9]+", p["title"].lower()))
        score = len(toks & hay) + (1 if "all" in p["tags"] else 0)
        scored.append((score, p))
    scored.sort(key=lambda x: -x[0])
    return [
        {
            "source": p["source"],
            "id": p["id"],
            "title": p["title"],
            "author": p["source"],
            "license": p["license"],
            "tris": 0,
            "download_url": "",
            "page_url": p["url"],
        }
        for s, p in scored[:limit]
        if s > 0 or not toks
    ]


# ---------------------------------------------------------------------------
# Binary glTF 2.0 (.glb) PSXifier (Resize NEAREST, Quantize, Sampler=9728, Strip PBR)
# ---------------------------------------------------------------------------
def _pad4(b: bytes, fill: bytes = b"\x00") -> bytes:
    rem = (-len(b)) % 4
    return b + fill * rem if rem else b


def psxify_glb(inp: str, out: str, max_px: int = 64, colors: int = 24, unlit: bool = False):
    raw = open(inp, "rb").read()
    if len(raw) < 20 or struct.unpack_from("<I", raw, 0)[0] != 0x46546C67:
        raise ValueError(f"Not a valid GLB file: {inp}")
    jlen = struct.unpack_from("<I", raw, 12)[0]
    jtype = struct.unpack_from("<I", raw, 16)[0]
    if jtype != 0x4E4F534A:
        raise ValueError("Missing JSON chunk in GLB")
    gltf = json.loads(raw[20:20 + jlen].decode("utf-8"))
    b_off = 20 + jlen
    if b_off + 8 <= len(raw):
        blen = struct.unpack_from("<I", raw, b_off)[0]
        bin_data = raw[b_off + 8:b_off + 8 + blen]
    else:
        bin_data = b""

    # 1. Force all glTF texture samplers to NEAREST (9728)
    samplers = gltf.get("samplers") or []
    if not samplers and gltf.get("textures"):
        samplers = [{"magFilter": 9728, "minFilter": 9728, "wrapS": 10497, "wrapT": 10497}]
        gltf["samplers"] = samplers
        for t in gltf["textures"]:
            t["sampler"] = 0
    else:
        for s in samplers:
            s["magFilter"] = 9728
            s["minFilter"] = 9728

    # 2. Strip heavy PBR maps (normal, occlusion, metallicRoughness) and flatten material reflectance
    if unlit:
        exts = set(gltf.get("extensionsUsed") or [])
        exts.add("KHR_materials_unlit")
        gltf["extensionsUsed"] = sorted(exts)

    for mat in gltf.get("materials") or []:
        mat.pop("normalTexture", None)
        mat.pop("occlusionTexture", None)
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        pbr.pop("metallicRoughnessTexture", None)
        pbr["roughnessFactor"] = 1.0
        pbr["metallicFactor"] = 0.0
        if unlit:
            mat.setdefault("extensions", {})["KHR_materials_unlit"] = {}

    # 3. Downscale & pixel-quantize embedded images
    new_images = {}
    bvs = gltf.get("bufferViews") or []
    for idx, im_def in enumerate(gltf.get("images") or []):
        bv_idx = im_def.get("bufferView")
        if bv_idx is None:
            continue
        bv = bvs[bv_idx]
        off = bv.get("byteOffset", 0)
        ln = bv["byteLength"]
        img_bytes = bin_data[off:off + ln]
        try:
            im = Image.open(io.BytesIO(img_bytes))
            has_alpha = im.mode in ("RGBA", "LA") or ("transparency" in im.info)
            im = im.convert("RGBA" if has_alpha else "RGB")
            w, h = im.size
            if max(w, h) > max_px:
                sc = max_px / max(w, h)
                im = im.resize((max(8, round(w * sc)), max(8, round(h * sc))), Image.NEAREST)
            if colors > 0:
                if has_alpha:
                    alpha = im.split()[3]
                    q = im.convert("RGB").quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).convert("RGB")
                    im = Image.merge("RGBA", (*q.split(), alpha))
                else:
                    im = im.quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).convert("RGB")
            buf = io.BytesIO()
            im.save(buf, format="PNG", optimize=True)
            new_images[bv_idx] = (buf.getvalue(), "image/png")
            im_def["mimeType"] = "image/png"
        except Exception:
            pass

    # Rebuild BIN buffer cleanly with 4-byte alignment
    chunks = []
    cur = 0
    for k, bv in enumerate(bvs):
        if k in new_images:
            payload = new_images[k][0]
        else:
            off = bv.get("byteOffset", 0)
            payload = bin_data[off:off + bv["byteLength"]]
        pad = (-cur) % 4
        if pad:
            chunks.append(b"\x00" * pad)
            cur += pad
        bv["byteOffset"] = cur
        bv["byteLength"] = len(payload)
        chunks.append(payload)
        cur += len(payload)

    new_bin = _pad4(b"".join(chunks), b"\x00")
    if gltf.get("buffers"):
        gltf["buffers"][0]["byteLength"] = len(new_bin)

    json_bytes = _pad4(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), b" ")
    total_len = 12 + 8 + len(json_bytes) + 8 + len(new_bin)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(new_bin), 0x004E4942))
        f.write(new_bin)
    print(f"psxify: {inp} ({len(raw)//1024} KB) -> {out} ({total_len//1024} KB, max {max_px}px NEAREST, {len(new_images)} textures)")


# ---------------------------------------------------------------------------
# Pure-Python Procedural Binary GLB Generator (Faceted PS1 Geometry + 64x64 Pixel PNG)
# ---------------------------------------------------------------------------
def _hex_rgba(h: str):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return [int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, 1.0]


def _box_mesh(sx, sy, sz, cx=0.0, cy=0.0, cz=0.0):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = [
        ((0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        ((0, 0, -1), [(hx, -hy, -hz), (-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz)]),
        ((1, 0, 0), [(hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz)]),
        ((-1, 0, 0), [(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)]),
        ((0, 1, 0), [(-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz), (-hx, hy, -hz)]),
        ((0, -1, 0), [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)]),
    ]
    pos, nor, uv, idx = [], [], [], []
    uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
    for n, pts in faces:
        base = len(pos)
        for p, t in zip(pts, uvs):
            pos.append((p[0] + cx, p[1] + cy, p[2] + cz))
            nor.append(n)
            uv.append(t)
        idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return pos, nor, uv, idx


def _cyl_mesh(r_top, r_bot, h, segs=8, cx=0.0, cy=0.0, cz=0.0, axis="y"):
    pos, nor, uv, idx = [], [], [], []
    hy = h * 0.5

    def rot(x, y, z):
        if axis == "x":
            return (y + cx, x + cy, z + cz)
        if axis == "z":
            return (x + cx, z + cy, y + cz)
        return (x + cx, y + cy, z + cz)

    for i in range(segs):
        a0 = (i / segs) * math.tau
        a1 = ((i + 1) / segs) * math.tau
        am = (a0 + a1) * 0.5
        nx, nz = math.cos(am), math.sin(am)
        p0 = rot(math.cos(a0) * r_bot, -hy, math.sin(a0) * r_bot)
        p1 = rot(math.cos(a1) * r_bot, -hy, math.sin(a1) * r_bot)
        p2 = rot(math.cos(a1) * r_top, hy, math.sin(a1) * r_top)
        p3 = rot(math.cos(a0) * r_top, hy, math.sin(a0) * r_top)
        n = (0.0, nx, nz) if axis == "x" else ((nx, nz, 0.0) if axis == "z" else (nx, 0.0, nz))
        b = len(pos)
        for p, t in zip([p0, p1, p2, p3], [(i / segs, 1.0), ((i + 1) / segs, 1.0), ((i + 1) / segs, 0.0), (i / segs, 0.0)]):
            pos.append(p); nor.append(n); uv.append(t)
        idx.extend([b, b + 1, b + 2, b, b + 2, b + 3])
    # Top and bottom caps
    for cap_y, r, sign in [(hy, r_top, 1.0), (-hy, r_bot, -1.0)]:
        if r <= 1e-4:
            continue
        c_idx = len(pos)
        cn = (sign, 0.0, 0.0) if axis == "x" else ((0.0, 0.0, sign) if axis == "z" else (0.0, sign, 0.0))
        pos.append(rot(0.0, cap_y, 0.0)); nor.append(cn); uv.append((0.5, 0.5))
        for i in range(segs + 1):
            a = (i / segs) * math.tau
            pos.append(rot(math.cos(a) * r, cap_y, math.sin(a) * r)); nor.append(cn); uv.append((0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
        for i in range(segs):
            if sign > 0:
                idx.extend([c_idx, c_idx + 1 + i + 1, c_idx + 1 + i])
            else:
                idx.extend([c_idx, c_idx + 1 + i, c_idx + 1 + i + 1])
    return pos, nor, uv, idx


def _dome_mesh(radius, height, segs=12, rings=6):
    pos, nor, uv, idx = [], [], [], []
    for r in range(rings):
        t0 = (r / rings) * (math.pi * 0.5)
        t1 = ((r + 1) / rings) * (math.pi * 0.5)
        for s in range(segs):
            a0 = (s / segs) * math.tau
            a1 = ((s + 1) / segs) * math.tau
            pts = []
            uvs = []
            for th, u_v in [(t0, r / rings), (t1, (r + 1) / rings)]:
                rad_h = math.cos(th) * radius
                y = math.sin(th) * height
                for a, u_h in [(a0, s / segs), (a1, (s + 1) / segs)]:
                    pts.append((math.cos(a) * rad_h, y, math.sin(a) * rad_h))
                    uvs.append((u_h * 4.0, (1.0 - u_v) * 3.0))
            # pts: 0=(t0,a0), 1=(t0,a1), 2=(t1,a0), 3=(t1,a1)
            am = (a0 + a1) * 0.5
            tm = (t0 + t1) * 0.5
            n = (math.cos(tm) * math.cos(am), math.sin(tm), math.cos(tm) * math.sin(am))
            b = len(pos)
            for p, t in zip([pts[0], pts[1], pts[3], pts[2]], [uvs[0], uvs[1], uvs[3], uvs[2]]):
                pos.append(p); nor.append(n); uv.append(t)
            idx.extend([b, b + 2, b + 1, b, b + 3, b + 2])
    return pos, nor, uv, idx


def _make_png(w, h, fn) -> bytes:
    im = Image.new("RGB", (w, h))
    fn(ImageDraw.Draw(im), w, h)
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _money_png():
    def draw(d, w, h):
        d.rectangle([0, 0, w, h], fill=(79, 168, 86))
        for y in range(0, h, 16):
            for x in range(0, w, 32):
                d.rectangle([x + 1, y + 1, x + 30, y + 14], fill=(105, 199, 112))
                d.rectangle([x + 12, y + 1, x + 18, y + 14], fill=(239, 230, 170))
                d.rectangle([x + 4, y + 4, x + 9, y + 11], fill=(43, 110, 53))
                d.rectangle([x + 21, y + 4, x + 26, y + 11], fill=(43, 110, 53))
    return _make_png(64, 64, draw)


def _wood_png():
    def draw(d, w, h):
        d.rectangle([0, 0, w, h], fill=(138, 77, 31))
        for y in range(0, h, 4):
            col = (110, 58, 18) if (y // 4) % 2 == 0 else (157, 90, 38)
            d.rectangle([0, y, w, y + 2], fill=col)
        d.rectangle([30, 0, 33, h], fill=(82, 42, 12))
    return _make_png(64, 64, draw)


def _crate_png():
    def draw(d, w, h):
        d.rectangle([0, 0, w, h], fill=(160, 110, 62))
        d.rectangle([0, 0, w - 1, h - 1], outline=(88, 54, 24), width=5)
        d.line([(4, 4), (w - 5, h - 5)], fill=(88, 54, 24), width=4)
        d.line([(w - 5, 4), (4, h - 5)], fill=(88, 54, 24), width=4)
    return _make_png(64, 64, draw)


def _building_png(hex_col="#565d6e"):
    rgb = tuple(int(c * 255) for c in _hex_rgba(hex_col)[:3])
    def draw(d, w, h):
        d.rectangle([0, 0, w, h], fill=rgb)
        for y in range(4, h, 10):
            for x in range(4, w, 10):
                lit = ((x * 3 + y * 7) % 5 == 0)
                d.rectangle([x, y, x + 5, y + 6], fill=(255, 228, 138) if lit else (34, 46, 68))
    return _make_png(64, 64, draw)


def _export_glb(parts, out_path: str, scale: float = 1.0):
    """parts = list of (mesh_tuple, color_hex, png_bytes_or_None, unlit_bool)."""
    bin_chunks = []
    buffer_views = []
    accessors = []
    materials = []
    textures = []
    images = []
    primitives = []
    samplers = []
    used_unlit = False

    def append_bv(data: bytes, target=None):
        pad = (-sum(len(c) for c in bin_chunks)) % 4
        if pad:
            bin_chunks.append(b"\x00" * pad)
        off = sum(len(c) for c in bin_chunks)
        bin_chunks.append(data)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    for (pos, nor, uv, idx), col_hex, png_bytes, is_unlit in parts:
        p_arr = np.array(pos, dtype=np.float32) * float(scale)
        n_arr = np.array(nor, dtype=np.float32)
        u_arr = np.array(uv, dtype=np.float32)
        i_arr = np.array(idx, dtype=np.uint16)

        bv_p = append_bv(p_arr.tobytes(), 34962)
        bv_n = append_bv(n_arr.tobytes(), 34962)
        bv_u = append_bv(u_arr.tobytes(), 34962)
        bv_i = append_bv(i_arr.tobytes(), 34963)

        acc_p = len(accessors)
        accessors.append({"bufferView": bv_p, "componentType": 5126, "count": len(p_arr), "type": "VEC3",
                          "min": p_arr.min(axis=0).tolist(), "max": p_arr.max(axis=0).tolist()})
        acc_n = len(accessors)
        accessors.append({"bufferView": bv_n, "componentType": 5126, "count": len(n_arr), "type": "VEC3"})
        acc_u = len(accessors)
        accessors.append({"bufferView": bv_u, "componentType": 5126, "count": len(u_arr), "type": "VEC2"})
        acc_i = len(accessors)
        accessors.append({"bufferView": bv_i, "componentType": 5123, "count": len(i_arr), "type": "SCALAR",
                          "min": [int(i_arr.min())], "max": [int(i_arr.max())]})

        mat = {"pbrMetallicRoughness": {"baseColorFactor": _hex_rgba(col_hex), "roughnessFactor": 1.0, "metallicFactor": 0.0}}
        if png_bytes:
            if not samplers:
                samplers.append({"magFilter": 9728, "minFilter": 9728, "wrapS": 10497, "wrapT": 10497})
            bv_img = append_bv(png_bytes)
            img_idx = len(images)
            images.append({"bufferView": bv_img, "mimeType": "image/png"})
            tex_idx = len(textures)
            textures.append({"sampler": 0, "source": img_idx})
            mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": tex_idx}
        if is_unlit:
            used_unlit = True
            mat["extensions"] = {"KHR_materials_unlit": {}}

        mat_idx = len(materials)
        materials.append(mat)
        primitives.append({"attributes": {"POSITION": acc_p, "NORMAL": acc_n, "TEXCOORD_0": acc_u}, "indices": acc_i, "material": mat_idx})

    bin_blob = _pad4(b"".join(bin_chunks), b"\x00")
    gltf = {
        "asset": {"version": "2.0", "generator": "ricksmatch-psx-assets"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": primitives}],
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
        "materials": materials,
    }
    if samplers:
        gltf["samplers"] = samplers
    if textures:
        gltf["textures"] = textures
    if images:
        gltf["images"] = images
    if used_unlit:
        gltf["extensionsUsed"] = ["KHR_materials_unlit"]

    jbytes = _pad4(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), b" ")
    total = 12 + 8 + len(jbytes) + 8 + len(bin_blob)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
        f.write(jbytes)
        f.write(struct.pack("<II", len(bin_blob), 0x004E4942))
        f.write(bin_blob)
    print(f"generated PSX GLB: {out_path} ({total/1024:.1f} KB, {len(primitives)} sub-meshes)")


def generate_archetype(kind: str, out_path: str, color: str = None, scale: float = 1.0):
    k = kind.lower()
    parts = []
    if any(w in k for w in ("money", "uang", "cash", "dollar")):
        parts.append((_dome_mesh(2.4, 2.8, 12, 6), "#ffffff", _money_png(), False))
    elif any(w in k for w in ("table", "meja", "desk")):
        wp = _wood_png()
        parts.append((_box_mesh(2.0, 0.12, 0.95, 0, 0.82, 0), "#ffffff", wp, False))
        for lx in (-0.88, 0.88):
            for lz in (-0.38, 0.38):
                parts.append((_box_mesh(0.11, 0.82, 0.11, lx, 0.41, lz), "#ffffff", wp, False))
    elif any(w in k for w in ("chair", "kursi")):
        c = color or "#6b7380"
        parts.append((_box_mesh(0.52, 0.08, 0.52, 0, 0.46, 0), c, None, False))
        parts.append((_box_mesh(0.52, 0.52, 0.08, 0, 0.74, -0.22), c, None, False))
        for lx in (-0.22, 0.22):
            for lz in (-0.22, 0.22):
                parts.append((_box_mesh(0.06, 0.46, 0.06, lx, 0.23, lz), c, None, False))
    elif any(w in k for w in ("police", "fbi", "van", "car", "mobil")):
        is_law = ("police" in k) or ("fbi" in k)
        is_van = "van" in k
        c = color or ("#1d2638" if is_law else "#d98426")
        parts.append((_box_mesh(1.9, 1.2 if is_van else 0.65, 4.1, 0, 0.92 if is_van else 0.58, 0), c, None, False))
        if not is_van:
            parts.append((_box_mesh(1.65, 0.58, 2.0, 0, 1.15, -0.15), "#25314a" if is_law else c, None, False))
            parts.append((_box_mesh(1.70, 0.42, 1.85, 0, 1.14, -0.15), "#2d4766", None, True))
        else:
            parts.append((_box_mesh(1.78, 0.45, 0.14, 0, 1.18, 2.02), "#2d4766", None, True))
        for wx in (-0.95, 0.95):
            for wz in (-1.25, 1.25):
                parts.append((_cyl_mesh(0.36, 0.36, 0.24, 8, wx, 0.36, wz, axis="x"), "#16161b", None, False))
        if is_law:
            sy = 1.62 if is_van else 1.52
            parts.append((_box_mesh(0.46, 0.16, 0.22, -0.28, sy, -0.1), "#ff2424", None, True))
            parts.append((_box_mesh(0.46, 0.16, 0.22, 0.28, sy, -0.1), "#2468ff", None, True))
    elif any(w in k for w in ("paperclip", "klip")):
        c = color or "#cfd6e0"
        for w, h, x, y in [(0.018, 0.18, -0.04, 0.10), (0.018, 0.20, 0.04, 0.11), (0.018, 0.14, -0.015, 0.09), (0.018, 0.12, 0.015, 0.08), (0.098, 0.018, 0.0, 0.20), (0.068, 0.018, -0.005, 0.01)]:
            parts.append((_box_mesh(w, h, 0.016, x, y, 0), c, None, False))
    elif any(w in k for w in ("crate", "box", "peti")):
        parts.append((_box_mesh(1.0, 1.0, 1.0, 0, 0.5, 0), "#ffffff", _crate_png(), False))
    elif any(w in k for w in ("safe", "brankas")):
        parts.append((_box_mesh(1.1, 1.3, 1.0, 0, 0.65, 0), color or "#3a424d", None, False))
        parts.append((_cyl_mesh(0.16, 0.16, 0.08, 8, 0.15, 0.72, 0.52, axis="z"), "#cfd6e0", None, False))
    elif any(w in k for w in ("briefcase", "koper")):
        parts.append((_box_mesh(0.55, 0.38, 0.16, 0, 0.19, 0), color or "#2b2420", None, False))
        parts.append((_box_mesh(0.18, 0.08, 0.06, 0, 0.41, 0), "#c9a336", None, False))
    elif any(w in k for w in ("magnet",)):
        parts.append((_box_mesh(0.28, 0.9, 0.28, -0.36, 0.55, 0), "#d92929", None, False))
        parts.append((_box_mesh(0.28, 0.9, 0.28, 0.36, 0.55, 0), "#d92929", None, False))
        parts.append((_box_mesh(1.0, 0.28, 0.28, 0, 1.0, 0), "#d92929", None, False))
        parts.append((_box_mesh(0.29, 0.22, 0.29, -0.36, 0.11, 0), "#cfd6e0", None, False))
        parts.append((_box_mesh(0.29, 0.22, 0.29, 0.36, 0.11, 0), "#cfd6e0", None, False))
    elif any(w in k for w in ("helicopter", "heli")):
        parts.append((_box_mesh(1.8, 1.3, 3.2, 0, 1.2, 0), color or "#232a38", None, False))
        parts.append((_box_mesh(0.45, 0.45, 3.4, 0, 1.3, -3.1), "#1b212d", None, False))
        parts.append((_box_mesh(6.2, 0.08, 0.24, 0, 2.15, 0), "#141418", None, False))
        for sx in (-0.95, 0.95):
            parts.append((_box_mesh(0.14, 0.14, 3.0, sx, 0.07, 0), "#4e5664", None, False))
    elif any(w in k for w in ("building", "gedung", "house", "rumah")):
        h = 4.5 if ("house" in k or "rumah" in k) else 14.0
        parts.append((_box_mesh(5.0, h, 5.0, 0, h * 0.5, 0), "#ffffff", _building_png(color or "#565d6e"), False))
    elif any(w in k for w in ("tree", "pohon")):
        parts.append((_cyl_mesh(0.18, 0.26, 1.8, 6, 0, 0.9, 0), "#6b4226", None, False))
        parts.append((_dome_mesh(1.25, 1.65, 7, 3), color or "#398a38", None, False))
        # Shift dome up by rebuilding slightly higher
        p, n, u, ix = _dome_mesh(1.25, 1.5, 7, 3)
        parts[-1] = (([(x, y + 1.5, z) for x, y, z in p], n, u, ix), color or "#398a38", None, False)
    elif any(w in k for w in ("barrel", "tong")):
        parts.append((_cyl_mesh(0.42, 0.42, 0.95, 8, 0, 0.475, 0), color or "#8a5a34", None, False))
    elif any(w in k for w in ("lamp", "tiang")):
        parts.append((_cyl_mesh(0.08, 0.12, 4.2, 6, 0, 2.1, 0), "#383e47", None, False))
        parts.append((_box_mesh(0.35, 0.28, 0.35, 0, 4.3, 0), "#fff2a6", None, True))
    elif any(w in k for w in ("fence", "pagar")):
        for x in (-1.2, -0.4, 0.4, 1.2):
            parts.append((_box_mesh(0.12, 1.2, 0.12, x, 0.6, 0), color or "#7c522e", None, False))
        parts.append((_box_mesh(2.8, 0.12, 0.08, 0, 0.95, 0), color or "#7c522e", None, False))
        parts.append((_box_mesh(2.8, 0.12, 0.08, 0, 0.40, 0), color or "#7c522e", None, False))
    elif any(w in k for w in ("envelope", "amplop")):
        parts.append((_box_mesh(0.7, 0.04, 0.45, 0, 0.02, 0), color or "#f2ead8", None, False))
    else:
        parts.append((_box_mesh(0.9, 0.9, 0.9, 0, 0.45, 0), color or "#8a94a6", None, False))

    _export_glb(parts, out_path, scale=scale)


def _update_manifest(out_dir: str, slug: str, filename: str, info: dict):
    mp = os.path.join(out_dir, "manifest.json")
    have = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    lic = info.get("license", "CC0")
    need_credit = "BY" in lic.upper() and "CC0" not in lic.upper()
    have[slug] = {
        "file": filename,
        "license": lic,
        "credit_required": need_credit,
        "author": info.get("author", "procedural"),
        "title": info.get("title", slug),
        "source": info.get("source", "procedural"),
        "url": info.get("page_url", ""),
    }
    json.dump(have, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def fetch_or_generate(query: str, out_dir: str = "web/props", slug: str = None, tex_res: int = 64, colors: int = 24, offline: bool = False):
    os.makedirs(out_dir, exist_ok=True)
    slug = slug or re.sub(r"[^a-z0-9_]+", "_", query.lower()).strip("_") or "prop"
    out_glb = os.path.join(out_dir, f"{slug}.glb")
    if not offline:
        # Try Poly Pizza first (direct GLB download URLs, often CC0)
        hits = search_polypizza(query, limit=6)
        # Prefer CC0 hits with a direct download URL
        hits.sort(key=lambda h: (0 if "CC0" in str(h.get("license", "")).upper() else 1, h.get("tris") or 999999))
        for h in hits:
            dl = h.get("download_url")
            if dl and dl.startswith("http"):
                tmp = os.path.join(out_dir, f"_tmp_{slug}.glb")
                try:
                    urllib.request.urlretrieve(dl, tmp)
                    if os.path.getsize(tmp) > 64 and open(tmp, "rb").read(4) == b"glTF":
                        psxify_glb(tmp, out_glb, max_px=tex_res, colors=colors)
                        os.remove(tmp)
                        _update_manifest(out_dir, slug, f"{slug}.glb", h)
                        print(f"fetched & psxified: {slug} from {h['source']} ({h['license']})")
                        return out_glb
                except Exception:
                    pass
                finally:
                    if os.path.exists(tmp):
                        os.remove(tmp)
    # Automatic offline / fallback procedural PS1 GLB generation
    generate_archetype(slug, out_glb)
    _update_manifest(out_dir, slug, f"{slug}.glb", {"license": "CC0", "author": "ricksmatch-psx-procedural", "title": slug, "source": "procedural"})
    return out_glb


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    cmd = args[0]
    def opt(flag, default=None):
        return args[args.index(flag) + 1] if flag in args else default
    pos = []
    i = 1
    while i < len(args):
        if args[i].startswith("--"):
            i += 1 if args[i] in ("--offline", "--unlit") else 2
        else:
            pos.append(args[i]); i += 1

    if cmd == "search":
        q = " ".join(pos) if pos else "psx"
        src = opt("--source", "all")
        lim = int(opt("--limit", 8))
        out = []
        if src in ("all", "polypizza"):
            out.extend(search_polypizza(q, lim))
        if src in ("all", "sketchfab"):
            out.extend(search_sketchfab(q, lim))
        if src in ("all", "curated") or not out:
            out.extend(search_curated(q, lim))
        for r in out[:lim * 2]:
            print(f"[{r['source']:<18}] {r['title'][:52]:<52} | {str(r['license']):<14} | {r['page_url']}")
    elif cmd == "psxify":
        if len(pos) < 2:
            sys.exit("usage: psx_assets.py psxify <in.glb> <out.glb> [--max 64] [--colors 24] [--unlit]")
        psxify_glb(pos[0], pos[1], max_px=int(opt("--max", 64)), colors=int(opt("--colors", 24)), unlit="--unlit" in args)
    elif cmd == "generate":
        if len(pos) < 2:
            sys.exit("usage: psx_assets.py generate <archetype> <out.glb> [--color #hex] [--scale 1.0]")
        generate_archetype(pos[0], pos[1], color=opt("--color"), scale=float(opt("--scale", 1.0)))
    elif cmd == "fetch":
        if not pos:
            sys.exit("usage: psx_assets.py fetch <query> [--out web/props] [--name slug] [--offline]")
        fetch_or_generate(" ".join(pos), out_dir=opt("--out", "web/props"), slug=opt("--name"),
                          tex_res=int(opt("--tex-res", 64)), colors=int(opt("--colors", 24)), offline="--offline" in args)
    elif cmd == "ensure":
        out_dir = opt("--out", "web/props")
        os.makedirs(out_dir, exist_ok=True)
        for name in pos:
            slug = re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")
            target = os.path.join(out_dir, f"{slug}.glb")
            if os.path.exists(target) and os.path.getsize(target) > 64:
                print(f"exists: {target}")
            else:
                fetch_or_generate(name, out_dir=out_dir, slug=slug,
                                  tex_res=int(opt("--tex-res", 64)), colors=int(opt("--colors", 24)), offline="--offline" in args)
    else:
        sys.exit(f"Unknown command: {cmd}\n" + __doc__)


if __name__ == "__main__":
    main()
