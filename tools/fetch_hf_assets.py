#!/usr/bin/env python3
"""fetch_hf_assets.py — props & dunia dari dataset GLB HuggingFace (codepawl) + atribusi otomatis.

Sumber (semua GLB siap-game, BUKAN CC0 — wajib kredit):
  simready  codepawl/simready-glb     NVIDIA SimReady        CC BY 4.0     2.595 aset, 63 kategori
  poly      codepawl/google-poly-glb  Google Poly (per-penulis) CC BY 3.0  9.971 model
  0ad       codepawl/0ad-art-glb      0 A.D. (Wildfire Games) CC BY-SA 3.0 1.670 GLB  (SHARE-ALIKE!)
  quaternius codepawl/quaternius-glb  Quaternius             CC0           797 GLB (termasuk karakter ber-rig)

Untuk Blender SELALU dipakai tier `engine/<id>/<id>.glb` (tanpa meshopt, tekstur JPEG/PNG).
Tier `glb/`, `objects/`, `mobile/`, `lods/`, `*_ktx2` memakai meshopt / KTX2 / WebP dan TIDAK
terbaca importer glTF Blender bawaan.

Perintah:
  list    <source> [--query q] [--limit 30]
  search  "<kata kunci, boleh bahasa Indonesia>" [--sources simready,poly,0ad] [--per-source 6] [--download --out props/gallery]
  get     <source> <id> [--as nama] [--style skill|photo|pixel] [--out props]
  sample  [--sources simready,poly,0ad] [--per-source 4] [--query q] [--seed 1] [--out props/gallery]
  import-pack <zip|folder> [--out props] [--prefix retro_] --license CC0-1.0 --author "..." --url "..."   (pack lokal, mis. itch.io)
  credits [--props props] [--out credits.txt]

Gaya (--style): skill (default) = ambil BENTUK saja, material diganti ke gaya skill (engine_bpy/asset_restyle.py);
photo = tekstur asli Linear/Cubic; pixel = tekstur asli Closest (hanya tekstur kecil).
CC BY-SA (0 A.D.) diizinkan; set PSX_DENY_SA=1 untuk memblokirnya. Kredit selalu dicatat.

`work/assets.json` (dipakai `fetch_cc0_library.py sync-manifest`):
  {"props": [{"source": "poly", "id": "<slug>", "as": "police_car", "style": "skill"}]}

Hanya stdlib. HuggingFace tidak selalu bisa dijangkau dari sandbox; jalankan di GitHub Actions.
Token opsional: env HF_TOKEN.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import random
import re
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

HF = "https://huggingface.co"
ATTR_FILE = "ATTRIBUTION.json"
SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")

# Lisensi default yang boleh dipakai tanpa flag. CC BY-SA mewajibkan hasil turunan ikut CC BY-SA.
ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-SA-3.0"}
STYLES = ("skill", "photo", "pixel")

SOURCES: Dict[str, dict] = {
    "simready": {
        "repo": "codepawl/simready-glb",
        "license": "CC-BY-4.0",
        "license_name": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "author": "NVIDIA (SimReady Assets)",
        "origin_url": "https://huggingface.co/datasets/nvidia/simready-assets",
        "share_alike": False,
        "sample_queries": ["chair", "table", "crate", "lamp", "sofa", "barrel", "box", "shelf"],
    },
    "poly": {
        "repo": "codepawl/google-poly-glb",
        "license": "CC-BY-3.0",
        "license_name": "CC BY 3.0",
        "license_url": "https://creativecommons.org/licenses/by/3.0/",
        "author": "(penulis Poly — dibaca dari GLB asset.copyright)",
        "origin_url": "https://huggingface.co/datasets/codepawl/google-poly-glb",
        "share_alike": False,
        "sample_queries": ["car", "tree", "house", "truck", "bench", "lamp", "fence", "barrel"],
    },
    "0ad": {
        "repo": "codepawl/0ad-art-glb",
        "license": "CC-BY-SA-3.0",
        "license_name": "CC BY-SA 3.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/3.0/",
        "author": "Wildfire Games (0 A.D.)",
        "origin_url": "https://huggingface.co/datasets/codepawl/0ad-art-glb",
        "share_alike": True,
        "sample_queries": ["house", "tree", "tower", "wall", "barracks", "market", "bush", "rock"],
    },
    "quaternius": {  # karakter ber-rig + hewan; CC0 (kredit tidak wajib, tetap dicatat)
        "repo": "codepawl/quaternius-glb",
        "license": "CC0-1.0",
        "license_name": "CC0 1.0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "author": "Quaternius",
        "origin_url": "https://quaternius.com",
        "share_alike": False,
        "sample_queries": ["Smooth_Male", "Smooth_Female", "animal", "tree", "car", "house"],
    },
}


# ----------------------------------------------------------------------------- http
def _http(url: str, timeout: int = 90, tries: int = 3) -> Tuple[bytes, dict]:
    headers = {"User-Agent": "psxmatch-fetch-hf/1.0"}
    tok = os.environ.get("HF_TOKEN")
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    last: Optional[Exception] = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), dict(r.headers)
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (400, 401, 403, 404):
                break
        except Exception as exc:  # network flake
            last = exc
        time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"GET {url} gagal: {last}")


def _get(url: str, timeout: int = 90) -> bytes:
    return _http(url, timeout)[0]


# ----------------------------------------------------------------------------- GLB utils
def parse_glb(blob: bytes) -> Tuple[dict, Optional[bytes]]:
    if len(blob) < 20 or blob[:4] != b"glTF":
        raise ValueError("bukan file .glb")
    pos, js, binb = 12, None, None
    while pos + 8 <= len(blob):
        ln, typ = struct.unpack("<II", blob[pos:pos + 8])
        chunk = blob[pos + 8:pos + 8 + ln]
        if typ == 0x4E4F534A:
            js = json.loads(chunk.decode("utf-8"))
        elif typ == 0x004E4942 and binb is None:
            binb = bytes(chunk)
        pos += 8 + ln
    if js is None:
        raise ValueError("GLB tanpa chunk JSON")
    return js, binb


def build_glb(js: dict, binb: bytes) -> bytes:
    jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
    jb += b" " * (-len(jb) % 4)
    binb = binb + b"\0" * (-len(binb) % 4)
    total = 12 + 8 + len(jb) + 8 + len(binb)
    return (b"glTF" + struct.pack("<II", 2, total)
            + struct.pack("<II", len(jb), 0x4E4F534A) + jb
            + struct.pack("<II", len(binb), 0x004E4942) + binb)


def _is_ext(uri: Optional[str]) -> bool:
    return bool(uri) and not uri.startswith("data:")


def _read_uri(uri: str, base_url: str, getter: Callable[[str], bytes]) -> bytes:
    if uri.startswith("data:"):
        return base64.b64decode(uri.split(",", 1)[1])
    if ".." in uri or uri.startswith("/") or "://" in uri:
        raise ValueError(f"URI eksternal tidak aman: {uri}")
    return getter(base_url + "/" + urllib.parse.quote(uri))


def embed_external(blob: bytes, base_url: str, getter: Callable[[str], bytes] = _get) -> Tuple[bytes, int]:
    """Jadikan GLB satu-file mandiri: unduh .bin / gambar eksternal lalu tanam ke chunk BIN.
    Mengembalikan (glb_baru, jumlah_file_yang_ditanam). Gambar `data:` dibiarkan."""
    js, binb = parse_glb(blob)
    ext_buf = any(_is_ext(b.get("uri")) for b in js.get("buffers", []))
    ext_img = [im for im in js.get("images", []) if _is_ext(im.get("uri"))]
    if not ext_buf and not ext_img:
        return blob, 0
    out = bytearray()
    offs: List[int] = []
    for b in js.get("buffers", []):
        data = _read_uri(b["uri"], base_url, getter) if "uri" in b else (binb or b"")
        out += b"\0" * (-len(out) % 4)
        offs.append(len(out))
        out += data
    for bv in js.get("bufferViews", []):
        bv["byteOffset"] = bv.get("byteOffset", 0) + offs[bv["buffer"]]
        bv["buffer"] = 0
    n = len([b for b in js.get("buffers", []) if "uri" in b])
    for im in ext_img:
        data = _read_uri(im["uri"], base_url, getter)
        out += b"\0" * (-len(out) % 4)
        js.setdefault("bufferViews", []).append({"buffer": 0, "byteOffset": len(out), "byteLength": len(data)})
        im["bufferView"] = len(js["bufferViews"]) - 1
        im["mimeType"] = im.get("mimeType") or mimetypes.guess_type(im["uri"])[0] or "image/png"
        del im["uri"]
        out += data
        n += 1
    js["buffers"] = [{"byteLength": len(out)}]
    return build_glb(js, bytes(out)), n


def glb_author(js: dict, default: str) -> str:
    a = js.get("asset", {})
    cp = a.get("copyright") or (a.get("extras") or {}).get("author") or (a.get("extras") or {}).get("copyright")
    return str(cp).strip() if cp else default


def requires_meshopt(js: dict) -> bool:
    req = set(js.get("extensionsRequired", []))
    return bool(req & {"EXT_meshopt_compression", "KHR_texture_basisu", "KHR_draco_mesh_compression"})


# ----------------------------------------------------------------------------- listing
def _tree_ids(repo: str, max_pages: int = 12) -> List[str]:
    """Daftar id folder di engine/ lewat HF tree API (paginasi lewat header Link)."""
    url: Optional[str] = f"{HF}/api/datasets/{repo}/tree/main/engine?limit=1000"
    ids: List[str] = []
    pages = 0
    while url and pages < max_pages:
        body, hdr = _http(url)
        for e in json.loads(body.decode("utf-8")):
            if e.get("type") == "directory":
                ids.append(e["path"].split("/", 1)[1])
        link = next((v for k, v in hdr.items() if k.lower() == "link"), "")
        m = re.search(r'<([^>]+)>\s*;\s*rel="next"', link)
        url = m.group(1) if m else None
        pages += 1
    return ids


def list_ids(source: str, query: str = "", limit: int = 30, max_pages: int = 12) -> List[str]:
    ids = cached_ids(source, max_pages)
    q = query.lower().strip()
    if q:
        ids = [i for i in ids if q in i.lower()]
    return ids[:limit] if limit else ids


# ----------------------------------------------------------------------------- download
def _license_gate(source: str, allow_sa: bool = True) -> None:
    s = SOURCES[source]
    if s["license"] not in ALLOWED_LICENSES:
        raise PermissionError(f"{source}: lisensi {s['license']} tidak diizinkan")
    if s["share_alike"] and (os.environ.get("PSX_DENY_SA") == "1" or not allow_sa):
        raise PermissionError(f"{source}: CC BY-SA diblokir (PSX_DENY_SA=1). Aset CC BY-SA wajib share-alike.")


def _record(out_dir: Path, name: str, rec: dict) -> None:
    p = out_dir / ATTR_FILE
    data: dict = {}
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    data[name] = rec
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def get_asset(source: str, asset_id: str, out_dir: Path, name: Optional[str] = None,
              style: str = "skill", allow_sa: bool = True) -> Optional[Path]:
    if source not in SOURCES:
        raise KeyError(f"sumber tidak dikenal: {source} (pilih: {', '.join(SOURCES)})")
    if not SAFE.match(asset_id):
        raise ValueError(f"id tidak valid: {asset_id!r}")
    name = name or asset_id
    if not SAFE.match(name):
        raise ValueError(f"nama output tidak valid: {name!r}")
    if style not in STYLES:
        raise ValueError("style harus 'skill' (default), 'photo' (Linear/Cubic) atau 'pixel' (Closest)")
    _license_gate(source, allow_sa)
    s = SOURCES[source]
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{name}.glb"
    if dest.exists() and dest.stat().st_size > 256 and dest.read_bytes()[:4] == b"glTF":
        print(f"[SKIP] sudah ada: {dest}")
        return dest
    url = f"{HF}/datasets/{s['repo']}/resolve/main/engine/{asset_id}/{asset_id}.glb"
    try:
        blob = _get(url, timeout=180)
        js, _ = parse_glb(blob)
        if requires_meshopt(js):
            raise ValueError("GLB memakai meshopt/KTX2/draco — bukan tier engine/")
        blob, embedded = embed_external(blob, url.rsplit("/", 1)[0])
        js, _ = parse_glb(blob)
    except Exception as exc:
        print(f"[WARN] {source}:{asset_id} gagal: {exc}", file=sys.stderr)
        return None
    dest.write_bytes(blob)
    _record(out_dir, name, {
        "file": dest.name, "source": source, "id": asset_id, "style": style,
        "license": s["license"], "license_name": s["license_name"], "license_url": s["license_url"], "share_alike": s["share_alike"],
        "author": glb_author(js, s["author"]),
        "origin_url": s["origin_url"],
        "model_url": f"{HF}/datasets/{s['repo']}/tree/main/engine/{asset_id}",
        "changed": True,
    })
    extra = f", {embedded} file eksternal ditanam" if embedded else ""
    print(f"[OK]   {source}:{asset_id} -> {dest} ({len(blob):,} bytes{extra})")
    return dest


def sync_items(items: List[dict], out_dir: Path, allow_sa: bool = True) -> int:
    """Dipanggil dari `fetch_cc0_library.py sync-manifest` untuk item {"source": ..., "id": ...}."""
    ok = 0
    for it in items:
        try:
            if get_asset(it["source"], it["id"], out_dir, it.get("as"), it.get("style", "skill"), allow_sa):
                ok += 1
        except (PermissionError, KeyError, ValueError) as exc:
            print(f"[SKIP] {it}: {exc}", file=sys.stderr)
    return ok


def sample(sources: List[str], per_source: int, query: str, seed: int, out_dir: Path, allow_sa: bool = True) -> int:
    rng = random.Random(seed)
    ok = 0
    for src in sources:
        try:
            _license_gate(src, allow_sa)
        except PermissionError as exc:
            print(f"[SKIP] {exc}", file=sys.stderr)
            continue
        queries = [query] if query else SOURCES[src]["sample_queries"]
        picked: List[str] = []
        try:
            full = cached_ids(src)
        except Exception as exc:
            print(f"[WARN] listing {src} gagal: {exc}", file=sys.stderr)
            continue
        qs = queries[:]
        rng.shuffle(qs)
        for q in qs * 3:
            if len(picked) >= per_source:
                break
            pool = [i for i in full if q.lower() in i.lower() and i not in picked]
            if pool:
                picked.append(rng.choice(pool))
        while len(picked) < per_source and len(picked) < len(full):
            c = rng.choice(full)
            if c not in picked:
                picked.append(c)
        for pid in picked:
            if get_asset(src, pid, out_dir, f"{src}__{pid}"[:120], "skill", allow_sa):
                ok += 1
    print(f"sample selesai: {ok} aset -> {out_dir}")
    return ok


# ----------------------------------------------------------------------------- cache + pencarian
def cached_ids(source: str, max_pages: int = 12, max_age_h: float = 24.0) -> List[str]:
    cdir = Path(os.environ.get("PSX_HF_CACHE", str(Path.home() / ".cache" / "psxmatch-hf")))
    f = cdir / f"{source}.json"
    try:
        if f.exists() and (time.time() - f.stat().st_mtime) < max_age_h * 3600:
            return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        pass
    ids = _tree_ids(SOURCES[source]["repo"], max_pages)
    try:
        cdir.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(ids), encoding="utf-8")
    except Exception:
        pass
    return ids


# kata Indonesia -> padanan Inggris (id aset memakai bahasa Inggris)
ALIASES: Dict[str, List[str]] = {
    "mobil": ["car", "sedan", "automobile"], "polisi": ["police", "cop"], "truk": ["truck", "lorry"],
    "motor": ["motorcycle", "motorbike", "scooter"], "sepeda": ["bicycle", "bike"], "bus": ["bus"],
    "kursi": ["chair", "seat", "stool"], "bangku": ["bench", "stool"], "meja": ["table", "desk"],
    "sofa": ["sofa", "couch"], "lemari": ["cabinet", "wardrobe", "closet"], "rak": ["shelf", "rack", "shelving"],
    "tempat tidur": ["bed"], "kasur": ["bed", "mattress"], "lampu": ["lamp", "light"], "pintu": ["door"],
    "jendela": ["window"], "tangga": ["ladder", "stairs"], "pagar": ["fence", "gate"], "tembok": ["wall"],
    "dinding": ["wall"], "atap": ["roof"], "rumah": ["house", "home", "cottage"], "gedung": ["building", "tower"],
    "toko": ["shop", "store", "market"], "pasar": ["market"], "menara": ["tower"], "jembatan": ["bridge"],
    "pohon": ["tree", "oak", "pine"], "semak": ["bush", "shrub"], "bunga": ["flower"], "rumput": ["grass"],
    "batu": ["rock", "stone", "boulder"], "kayu": ["wood", "log", "plank"], "api": ["fire", "flame"],
    "kotak": ["box", "crate"], "kardus": ["box", "cardboard", "carton"], "peti": ["crate", "chest"],
    "tong": ["barrel", "drum"], "drum": ["barrel", "drum"], "ember": ["bucket"], "botol": ["bottle"],
    "gelas": ["glass", "cup"], "piring": ["plate", "dish"], "makanan": ["food"], "roti": ["bread"],
    "kulkas": ["fridge", "refrigerator"], "komputer": ["computer", "pc"], "laptop": ["laptop"],
    "layar": ["monitor", "screen", "display"], "televisi": ["tv", "television"], "kamera": ["camera"],
    "telepon": ["phone", "telephone"], "printer": ["printer"], "tiang": ["pole", "post"], "rambu": ["sign"],
    "jalan": ["road", "street"], "lampu jalan": ["streetlight", "lamp"], "tempat sampah": ["trash", "bin", "dumpster"],
    "sampah": ["trash", "garbage"], "perahu": ["boat", "ship"], "kapal": ["ship", "boat"],
    "pesawat": ["airplane", "plane", "aircraft"], "helikopter": ["helicopter"], "kereta": ["train"],
    "ayam": ["chicken"], "kucing": ["cat"], "anjing": ["dog"], "kuda": ["horse"], "sapi": ["cow"],
    "ikan": ["fish"], "burung": ["bird"], "orang": ["person", "human", "man"], "senjata": ["weapon"],
    "pedang": ["sword"], "perisai": ["shield"], "tenda": ["tent"], "kandang": ["barn", "stable"],
    "gudang": ["storehouse", "warehouse"], "benteng": ["fortress", "castle"], "kuil": ["temple"],
}


def expand_terms(query: str) -> List[List[str]]:
    """'mobil polisi' -> [['mobil','car','sedan',...], ['polisi','police','cop']] (tiap kelompok = salah satu cocok)."""
    q = " " + re.sub(r"[^a-z0-9 ]+", " ", query.lower()).strip() + " "
    groups: List[List[str]] = []
    for phrase in sorted((k for k in ALIASES if " " in k), key=len, reverse=True):
        if f" {phrase} " in q:
            groups.append([phrase] + ALIASES[phrase])
            q = q.replace(f" {phrase} ", " ")
    for w in q.split():
        groups.append([w] + ALIASES.get(w, []))
    return groups


def rank_ids(ids: List[str], query: str, limit: int = 10) -> List[str]:
    """Skor: tiap kelompok kata yang cocok = 100 (kata asli +20); wajib semua kelompok untuk peringkat teratas;
    id lebih pendek lebih diutamakan (biasanya objek tunggal, bukan scene)."""
    groups = expand_terms(query)
    if not groups:
        return ids[:limit]
    scored = []
    for i in ids:
        low = i.lower()
        toks = set(re.split(r"[^a-z0-9]+", low))
        sc = 0
        hit = 0
        for g in groups:
            best = 0
            for k, term in enumerate(g):
                if term in toks or term + "s" in toks:
                    best = max(best, 120 if k == 0 else 100)
                elif k == 0 and len(term) >= 5 and term in low:  # substring hanya kata asli panjang ("car" tidak boleh cocok "carob")
                    best = max(best, 40)
            if best:
                hit += 1
                sc += best
        if hit:
            sc += 1000 if hit == len(groups) else 0
            scored.append((-(sc - len(i) * 0.5), i))
    scored.sort()
    return [i for _, i in scored[:limit]]


def search(query: str, sources: List[str], per_source: int = 6, out_dir: Optional[Path] = None) -> Dict[str, List[str]]:
    res: Dict[str, List[str]] = {}
    for src in sources:
        try:
            _license_gate(src)
            res[src] = rank_ids(cached_ids(src), query, per_source)
        except Exception as exc:
            print(f"[WARN] {src}: {exc}", file=sys.stderr)
            continue
        print(f"[{src}] {len(res[src])} kandidat untuk '{query}':")
        for i in res[src]:
            print(f"   {i}")
        if out_dir is not None:
            for i in res[src]:
                get_asset(src, i, out_dir, f"{src}__{i}"[:120], "skill")
    return res


# ----------------------------------------------------------------------------- pack lokal (Retro3D / itch.io / dll.)
def import_pack(src: Path, out_dir: Path, prefix: str, license_name: str, author: str, url: str, style: str = "skill") -> int:
    """Impor .glb / .gltf dari zip atau folder hasil unduhan manual (mis. pack dari itch.io).
    Lisensi/penulis/URL diisi oleh pengguna dari halaman pack; dicatat ke ATTRIBUTION.json."""
    import tempfile
    import zipfile

    if style not in STYLES:
        raise ValueError("style tidak valid")
    tmp = None
    root = src
    if src.is_file() and src.suffix.lower() == ".zip":
        tmp = tempfile.mkdtemp(prefix="psxpack_")
        root = Path(tmp)
        with zipfile.ZipFile(src) as z:
            for m in z.infolist():
                target = (root / m.filename).resolve()
                if not str(target).startswith(str(root.resolve())):
                    raise ValueError(f"zip tidak aman: {m.filename}")
            z.extractall(root)
    files = sorted(list(root.rglob("*.glb")) + list(root.rglob("*.gltf")))
    skipped = [p.name for p in list(root.rglob("*.fbx")) + list(root.rglob("*.obj"))]
    if skipped:
        print(f"[INFO] {len(skipped)} file .fbx/.obj dilewati (konversi ke .glb dulu di Blender): {', '.join(skipped[:5])}")
    out_dir.mkdir(parents=True, exist_ok=True)
    ok = 0
    for f in files:
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{prefix}{f.stem}").strip("_")[:120]
        if not SAFE.match(name):
            continue
        try:
            blob = f.read_bytes()
            if f.suffix.lower() == ".gltf":
                blob = build_glb(json.loads(blob.decode("utf-8")), b"")
            base = "local://pack"
            blob, _ = embed_external(blob, base, lambda u, d=f.parent: (d / urllib.parse.unquote(u[len(base) + 1:])).read_bytes())
            js, _ = parse_glb(blob)
            if requires_meshopt(js):
                print(f"[SKIP] {f.name}: butuh meshopt/KTX2/draco", file=sys.stderr)
                continue
        except Exception as exc:
            print(f"[WARN] {f.name}: {exc}", file=sys.stderr)
            continue
        (out_dir / f"{name}.glb").write_bytes(blob)
        _record(out_dir, name, {
            "file": f"{name}.glb", "source": "pack", "id": f.stem, "style": style,
            "license": license_name, "license_name": license_name, "license_url": url,
            "share_alike": "SA" in license_name.upper(), "author": author or glb_author(js, "unknown"),
            "origin_url": url, "model_url": url, "changed": True,
        })
        ok += 1
        print(f"[OK]   pack {f.name} -> {out_dir / (name + '.glb')}")
    print(f"import-pack: {ok}/{len(files)} file")
    return ok


# ----------------------------------------------------------------------------- credits
def build_credits(props_dirs: List[Path]) -> str:
    recs: List[dict] = []
    for d in props_dirs:
        for p in sorted(Path(d).rglob(ATTR_FILE)):
            try:
                recs += list(json.loads(p.read_text(encoding="utf-8")).values())
            except Exception:
                pass
    if not recs:
        return "Tidak ada aset HuggingFace yang perlu dikredit.\n"
    lines = ["Credits — 3D models (changed: converted to Blender, rescaled, re-materialed):", ""]
    seen = set()
    for r in sorted(recs, key=lambda x: (x["source"], x["id"])):
        key = (r["source"], r["id"])
        if key in seen:
            continue
        seen.add(key)
        au = str(r["author"])
        if "CC BY" in au:  # Poly: asset.copyright sudah berisi judul, penulis, lisensi, link
            lines.append(f"- {au} — {r['model_url']} — {r['license_url']}. Changes were made.")
        else:
            lines.append(f"- \"{r['id']}\" by {au} — {r['model_url']} — licensed under "
                         f"{r.get('license_name', r['license'])} ({r['license_url']}). Changes were made.")
    if any(r.get("share_alike") for r in recs):
        lines += ["", "PERHATIAN: ada aset CC BY-SA 3.0 (0 A.D.). Adaptasi aset tersebut harus dirilis "
                  "dengan lisensi CC BY-SA yang sama (share-alike)."]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- cli
def main() -> int:
    ap = argparse.ArgumentParser(description="Aset GLB HuggingFace (SimReady, Google Poly, 0 A.D.) + atribusi")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    p.add_argument("source", choices=list(SOURCES))
    p.add_argument("--query", default="")
    p.add_argument("--limit", type=int, default=30)

    p = sub.add_parser("search")
    p.add_argument("query")
    p.add_argument("--sources", default="simready,poly,0ad")
    p.add_argument("--per-source", type=int, default=6)
    p.add_argument("--download", action="store_true")
    p.add_argument("--out", default="props/gallery")

    p = sub.add_parser("get")
    p.add_argument("source", choices=list(SOURCES))
    p.add_argument("id")
    p.add_argument("--as", dest="name")
    p.add_argument("--style", choices=list(STYLES), default="skill")
    p.add_argument("--out", default="props")
    p.add_argument("--allow-sa", action="store_true", help="(tidak diperlukan lagi; CC BY-SA diizinkan secara default)")

    p = sub.add_parser("sample")
    p.add_argument("--sources", default="simready,poly")
    p.add_argument("--per-source", type=int, default=4)
    p.add_argument("--query", default="")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--out", default="props/gallery")
    p.add_argument("--allow-sa", action="store_true", help="(tidak diperlukan lagi)")

    p = sub.add_parser("import-pack")
    p.add_argument("path")
    p.add_argument("--out", default="props")
    p.add_argument("--prefix", default="")
    p.add_argument("--license", required=True, help="mis. CC0-1.0, CC-BY-4.0 (dari halaman pack)")
    p.add_argument("--author", default="")
    p.add_argument("--url", required=True, help="URL halaman pack (untuk kredit)")
    p.add_argument("--style", choices=list(STYLES), default="skill")

    p = sub.add_parser("credits")
    p.add_argument("--props", default="props")
    p.add_argument("--out", default="")

    a = ap.parse_args()
    if a.cmd == "list":
        for i in list_ids(a.source, a.query, a.limit):
            print(i)
        return 0
    if a.cmd == "search":
        srcs = [s.strip() for s in a.sources.split(",") if s.strip() in SOURCES]
        res = search(a.query, srcs, a.per_source, Path(a.out) if a.download else None)
        return 0 if any(res.values()) else 1
    if a.cmd == "get":
        return 0 if get_asset(a.source, a.id, Path(a.out), a.name, a.style) else 1
    if a.cmd == "sample":
        srcs = [s.strip() for s in a.sources.split(",") if s.strip() in SOURCES]
        return 0 if sample(srcs, a.per_source, a.query, a.seed, Path(a.out)) else 1
    if a.cmd == "import-pack":
        return 0 if import_pack(Path(a.path), Path(a.out), a.prefix, a.license, a.author, a.url, a.style) else 1
    if a.cmd == "credits":
        txt = build_credits([Path(a.props)])
        if a.out:
            Path(a.out).write_text(txt, encoding="utf-8")
        print(txt, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
