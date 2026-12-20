#!/usr/bin/env python3
"""fetch_cc0_library.py — Automatic CC0 Complex Low-Poly Prop & Vehicle Downloader (v33).

STRICT POLICY (v33):
- NEVER downloads chibi / mini / toy characters (Kenney Mini Characters are strictly EXCLUDED).
- Real-proportion 1:7.8 humanoid characters are built by:
    1. User/project realistic PSX human .glb/.fbx files in `props/characters/` (auto-detected & rigged/stylized)
    2. Official CC0 MPFB2 + MakeHuman CC0 Asset Packs (`ci/install_mpfb.sh`: suits01, shirts01/02, pants01,
       shoes01, hair01, hats01/02, glasses01, skins01/02, makehuman_system_assets)
    3. Realistic 1:7.8 Sculpted Continuous-Skin Anatomical Blender Human fallback
- This tool fetches real-scale CC0 vehicles, furniture, city buildings, and complex props from GitHub CC0
  repositories (no Cloudflare blocks) + optional Poly Pizza CC0 (`POLY_PIZZA_API_KEY`).
"""

import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CACHE_DIR = Path(os.environ.get("PSX_CC0_CACHE", str(Path.home() / ".cache" / "psxmatch-cc0")))

# GitHub CC0 repositories strictly for VEHICLES, BUILDINGS, FURNITURE, & PROPS (never mini characters!)
GITHUB_CC0_PROP_REPOS = [
    {
        "id": "quaternius_vehicles_cc0",
        "repo": "little-zack-wong/vehicle-museum",
        "branch": "main",
        "license": "CC0 1.0 (Quaternius Vehicles)",
        "prefix": "",
    },
    {
        "id": "kenney_props_cc0",
        "repo": "shorepine/kenney",
        "branch": "main",
        "license": "CC0 1.0 (Kenney Props/Vehicles)",
        "prefix": "3d/",
        "exclude_substrings": ["mini-characters", "blocky-characters", "character-"],
    },
    {
        "id": "city_lowpoly_cc0",
        "repo": "kayquer/kit-cidade-lowpoly",
        "branch": "main",
        "license": "CC0 1.0 (Low Poly City Kit)",
        "prefix": "",
    },
]

PROP_ALIASES = {
    "police_car": ["police", "car-police", "police-car", "sedan-sports"],
    "mobil_polisi": ["police", "car-police", "police-car"],
    "car": ["sedan", "hatchback", "suv", "car-kit"],
    "mobil": ["sedan", "hatchback", "suv", "car-kit"],
    "van": ["van", "delivery", "truck", "car-kit"],
    "ambulance": ["ambulance", "van"],
    "firetruck": ["firetruck", "fire-truck", "truck"],
    "helicopter": ["helicopter", "chopper", "rotor"],
    "helikopter": ["helicopter", "chopper", "rotor"],
    "car_engine": ["engine", "motor", "gear"],
    "mesin_mobil": ["engine", "motor", "gear"],
    "workbench": ["workbench", "table", "desk", "survival-kit"],
    "table": ["table", "desk", "workbench", "furniture"],
    "meja": ["table", "desk", "workbench", "furniture"],
    "chair": ["chair", "seat", "stool", "furniture"],
    "kursi": ["chair", "seat", "stool", "furniture"],
    "building": ["building", "skyscraper", "house", "city-kit"],
    "house": ["house", "home", "building-type", "suburban"],
    "tree": ["tree", "pine", "oak", "nature-kit"],
}


def _http_get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 35) -> bytes:
    hdrs = {"User-Agent": "psxmatch-v33-cc0-props/1.0"}
    if headers:
        hdrs.update(headers)
    gh_tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if gh_tok and "api.github.com" in url and "Authorization" not in hdrs:
        hdrs["Authorization"] = f"Bearer {gh_tok}"
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def get_github_glb_index(repo_cfg: dict) -> List[str]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"index_{repo_cfg['id']}.json"
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass

    repo = repo_cfg["repo"]
    branch = repo_cfg["branch"]
    prefix = repo_cfg.get("prefix", "")
    excludes = repo_cfg.get("exclude_substrings", [])
    url = f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1"
    try:
        raw = json.loads(_http_get(url, headers={"Accept": "application/vnd.github+json"}).decode("utf-8"))
        paths = []
        for item in raw.get("tree", []):
            if item.get("type") != "blob":
                continue
            p = item.get("path", "")
            low = p.lower()
            if not low.endswith(".glb") or not p.startswith(prefix):
                continue
            if any(ex in low for ex in excludes):
                continue
            paths.append(p)
        if paths:
            cache_file.write_text(json.dumps(paths), encoding="utf-8")
        return paths
    except Exception as exc:
        print(f"[cc0] Index fetch skipped for {repo}: {exc}", file=sys.stderr)
        return []


def _score_prop_path(path_str: str, tokens: List[str]) -> int:
    low = path_str.lower()
    if any(bad in low for bad in ("mini-characters", "blocky-characters", "chibi", "character-")):
        return -100
    fname = os.path.basename(low)
    score = 0
    for tok in tokens:
        if tok == fname.replace(".glb", ""):
            score += 50
        elif tok in fname:
            score += 22
        elif tok in low:
            score += 9
    if "shadow" in fname or "outline" in fname:
        score -= 20
    return score


def search_github_cc0_prop(query: str) -> Optional[Tuple[str, dict]]:
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower()).strip("_")
    expanded = list(PROP_ALIASES.get(slug, []))
    raw_tokens = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 2]
    tokens = list(dict.fromkeys(expanded + raw_tokens))

    best_score = 15
    best_match = None
    for cfg in GITHUB_CC0_PROP_REPOS:
        for p in get_github_glb_index(cfg):
            sc = _score_prop_path(p, tokens)
            if sc > best_score:
                best_score = sc
                raw_url = f"https://raw.githubusercontent.com/{cfg['repo']}/{cfg['branch']}/{urllib.parse.quote(p)}"
                best_match = (raw_url, {"source": cfg["id"], "repo": cfg["repo"], "path": p, "license": cfg["license"], "score": sc})
    return best_match


def search_polypizza_cc0(query: str) -> Optional[Tuple[str, dict]]:
    key = os.environ.get("POLY_PIZZA_API_KEY", "").strip()
    if not key:
        return None
    q = urllib.parse.quote(query)
    for site_param in ("&site=psx", ""):
        url = f"https://api.poly.pizza/v1.1/search/{q}?License=1&Limit=6{site_param}"
        try:
            data = json.loads(_http_get(url, headers={"x-auth-token": key}).decode("utf-8"))
            for item in data.get("results", []):
                title = str(item.get("Title", "")).lower()
                if any(bad in title for bad in ("chibi", "mini character", "cartoon blob")):
                    continue
                dl = item.get("Download") or item.get("download")
                if dl and str(dl).lower().endswith(".glb"):
                    return (dl, {"source": "polypizza_cc0", "title": item.get("Title", query), "license": item.get("Licence", "CC0 1.0"), "auth_header": {"x-auth-token": key}})
        except Exception:
            continue
    return None


def _fetch_external_textures(blob: bytes, url: str, out_dir: Path, extra_headers: Optional[dict] = None) -> None:
    """Some CC0 .glb files (e.g. Kenney car kit) reference an external image such as Textures/colormap.png.
    Without it the model renders magenta/white, so download every external image next to the .glb."""
    try:
        import struct
        n = struct.unpack("<I", blob[12:16])[0]
        meta = json.loads(blob[20:20 + n].decode("utf-8"))
        base = url.rsplit("/", 1)[0]
        for img in meta.get("images", []):
            uri = img.get("uri")
            if not uri or uri.startswith("data:") or ".." in uri or uri.startswith("/"):
                continue
            target = out_dir / uri
            if target.exists() and target.stat().st_size > 64:
                continue
            try:
                data = _http_get(base + "/" + urllib.parse.quote(uri), headers=extra_headers, timeout=60)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                print(f"[OK]   Texture {uri} ({len(data):,} bytes)")
            except Exception as exc:
                print(f"[WARN] External texture {uri} not fetched: {exc}", file=sys.stderr)
    except Exception as exc:
        print(f"[WARN] glb texture scan failed: {exc}", file=sys.stderr)


def download_glb_cached(url: str, dest: Path, extra_headers: Optional[dict] = None) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 256 and dest.read_bytes()[:4] == b"glTF":
        print(f"[SKIP] Valid GLB cached: {dest}")
        return True
    try:
        blob = _http_get(url, headers=extra_headers, timeout=60)
        if len(blob) < 64 or blob[:4] != b"glTF":
            return False
        dest.write_bytes(blob)
        print(f"[OK]   Downloaded {dest.name} ({len(blob):,} bytes) <- {url}")
        _fetch_external_textures(blob, url, dest.parent, extra_headers)
        return True
    except Exception as exc:
        print(f"[WARN] Download failed ({url}): {exc}", file=sys.stderr)
        return False


def update_manifest(out_dir: Path, slug: str, filename: str, meta: dict) -> None:
    mf_path = out_dir / "cc0_manifest.json"
    data = {}
    if mf_path.exists():
        try:
            data = json.loads(mf_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    data[slug] = {"file": filename, **{k: v for k, v in meta.items() if k != "auth_header"}}
    mf_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def fetch_prop(query: str, out_dir: Path, slug: Optional[str] = None) -> bool:
    name = slug or re.sub(r"[^a-z0-9]+", "_", query.lower()).strip("_") or "prop"
    dest = out_dir / f"{name}.glb"
    if dest.exists() and dest.stat().st_size > 256 and dest.read_bytes()[:4] == b"glTF":
        print(f"[OK]   Already exists: {dest}")
        return True
    hit = search_polypizza_cc0(query) or search_github_cc0_prop(query)
    if hit is None:
        print(f"[FALLBACK] No online CC0 prop matched '{query}' -> Blender complex_props will build it natively.")
        return False
    url, meta = hit
    if download_glb_cached(url, dest, extra_headers=meta.get("auth_header")):
        update_manifest(out_dir, name, dest.name, meta)
        return True
    return False


def sync_starter_props(out_root: Path) -> None:
    """Download core CC0 vehicles & environment props (NEVER mini characters!)."""
    starter_props = [
        ("police_car", "police"),
        ("sedan", "sedan"),
        ("van", "van"),
        ("workbench", "workbench"),
        ("table", "table"),
        ("chair", "chair"),
    ]
    ok_p = sum(1 for sl, q in starter_props if fetch_prop(q, out_root, slug=sl))
    print(f"CC0 prop sync complete: {ok_p}/{len(starter_props)} props downloaded (characters handled by realistic MPFB2 / custom realistic GLBs).")


def main() -> int:
    parser = argparse.ArgumentParser(description="CC0 low-poly prop & vehicle downloader (strictly NO chibi/mini characters)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("sync-starter", help="Download core CC0 vehicles & environment props")
    p_st.add_argument("--out", default="props")

    p_f = sub.add_parser("fetch", help="Fetch one or more CC0 low-poly props")
    p_f.add_argument("queries", nargs="+")
    p_f.add_argument("--out", default="props")

    p_m = sub.add_parser("sync-manifest", help="Fetch props & optional custom realistic character URLs from work/assets.json")
    p_m.add_argument("manifest")
    p_m.add_argument("--out", default="props")
    p_m.add_argument("--allow-sa", action="store_true", help="izinkan aset CC BY-SA (0 A.D.) dari manifest")

    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.cmd == "sync-starter":
        sync_starter_props(out_dir)
    elif args.cmd == "fetch":
        for q in args.queries:
            fetch_prop(q, out_dir)
    elif args.cmd == "sync-manifest":
        mf = Path(args.manifest)
        if mf.exists():
            data = json.loads(mf.read_text(encoding="utf-8"))
            # Support direct user-supplied realistic human .glb URLs (e.g. from user's private Release/pack)
            for item in data.get("characters", []):
                if isinstance(item, dict) and item.get("url"):
                    cid = re.sub(r"[^a-z0-9_-]+", "_", str(item.get("id", "human")).lower())
                    download_glb_cached(item["url"], out_dir / "characters" / f"{cid}.glb")
            for item in data.get("props", []):
                if isinstance(item, str):
                    fetch_prop(item, out_dir)
                elif isinstance(item, dict) and item.get("source"):
                    # HuggingFace GLB (simready / poly / 0ad) -> tools/fetch_hf_assets.py (+ ATTRIBUTION.json)
                    sys.path.insert(0, str(Path(__file__).resolve().parent))
                    import fetch_hf_assets
                    fetch_hf_assets.sync_items([item], out_dir, allow_sa=args.allow_sa)
                elif isinstance(item, dict):
                    if item.get("url"):
                        pid = re.sub(r"[^a-z0-9_-]+", "_", str(item.get("id", "prop")).lower())
                        download_glb_cached(item["url"], out_dir / f"{pid}.glb")
                    else:
                        fetch_prop(item.get("query", item["id"]), out_dir, slug=item.get("id"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
