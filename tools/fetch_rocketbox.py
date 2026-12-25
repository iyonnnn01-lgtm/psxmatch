#!/usr/bin/env python3
"""fetch_rocketbox.py — Selective MIT Microsoft Rocketbox Avatar & Mocap Fetcher (psxmatch v34).

Never clones the 10 GB Microsoft-Rocketbox archive! Downloads ONLY the exact avatars and animations
your episode needs, cached under ~/.cache/psxmatch-rocketbox for instant GitHub Actions reruns:

  Source 1 (Fast ~1.1 MB .glb, MIT): github.com/ch-bas/rocketbox-threejs (115 avatars + 25 shared clips)
  Source 2 (Fast ~1.0 MB .glb, MIT): huggingface.co/datasets/codepawl/rocketbox-avatars-glb (115 avatars)
  Source 3 (Official .fbx + Textures, MIT): github.com/microsoft/Microsoft-Rocketbox (selective sparse/raw)

Commands:
  python3 tools/fetch_rocketbox.py list
  python3 tools/fetch_rocketbox.py fetch police fbi doctor casual_man --slug my-video --out props/characters
  python3 tools/fetch_rocketbox.py fetch-anim walk idle talk sit --out props/animations
  python3 tools/fetch_rocketbox.py sync-manifest work/assets.json --out props
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CACHE_DIR = Path(os.environ.get("PSX_ROCKETBOX_CACHE", str(Path.home() / ".cache" / "psxmatch-rocketbox")))

# Role -> Official Microsoft Rocketbox Avatar IDs (Category, AvatarName)
ROCKETBOX_ROLE_CATALOG: Dict[str, List[Tuple[str, str]]] = {
    "police":       [("Professions", "Police_Male_01"), ("Professions", "Police_Female_01"), ("Professions", "Police_Male_02")],
    "fbi":          [("Professions", "Business_Male_01"), ("Professions", "Business_Male_02"), ("Professions", "Security_Male_01")],
    "agent":        [("Professions", "Business_Male_02"), ("Professions", "Business_Male_03"), ("Professions", "Business_Female_01")],
    "business":     [("Professions", "Business_Male_01"), ("Professions", "Business_Female_01"), ("Professions", "Business_Male_04")],
    "firefighter":  [("Professions", "Fire_Male_01"), ("Professions", "Fire_Male_02")],
    "doctor":       [("Professions", "Medical_Male_04"), ("Professions", "Medical_Female_01"), ("Professions", "Medical_Male_01")],
    "medical":      [("Professions", "Medical_Male_01"), ("Professions", "Medical_Female_02")],
    "mechanic":     [("Professions", "Construction_Male_02"), ("Professions", "Construction_Male_01"), ("Professions", "Delivery_Male_01")],
    "construction": [("Professions", "Construction_Male_01"), ("Professions", "Construction_Male_02")],
    "delivery":     [("Professions", "Delivery_Male_01"), ("Professions", "Delivery_Male_02")],
    "postman":      [("Professions", "Delivery_Male_01")],
    "military":     [("Professions", "Military_Male_06"), ("Professions", "Military_Male_01"), ("Professions", "Military_Female_01")],
    "swat":         [("Professions", "Military_Male_01"), ("Professions", "Security_Male_01")],
    "security":     [("Professions", "Security_Male_01"), ("Professions", "Security_Male_02")],
    "pilot":        [("Professions", "Pilot_Male_01")],
    "sports":       [("Professions", "Sports_Male_02"), ("Professions", "Sports_Female_01")],
    "casual_man":   [("Adults", f"Male_Adult_{i:02d}") for i in range(1, 13)],
    "hero":         [("Adults", f"Male_Adult_{i:02d}") for i in range(1, 13)],
    "casual_woman": [("Adults", f"Female_Adult_{i:02d}") for i in range(1, 13)],
    "elder":        [("Adults", "Male_Adult_16"), ("Adults", "Female_Adult_14"), ("Adults", "Male_Adult_15")],
    "child":        [("Children", "Male_Child_01"), ("Children", "Female_Child_01")],
    "kid":          [("Children", "Male_Child_01"), ("Children", "Female_Child_01")],
}


def _http_get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 45) -> bytes:
    hdrs = {"User-Agent": "psxmatch-v34-rocketbox/1.0"}
    if headers:
        hdrs.update(headers)
    gh_tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if gh_tok and "api.github.com" in url and "Authorization" not in hdrs:
        hdrs["Authorization"] = f"Bearer {gh_tok}"
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _slug_hyphen(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _slug_under(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def resolve_role_to_avatar(role_or_name: str, slug_seed: str = "default", variant_index: int = 0) -> Tuple[str, str]:
    """Resolve either an explicit Rocketbox name ('Female_Adult_05') or role ('police','hero') deterministically."""
    clean = role_or_name.strip()
    low = _slug_under(clean)
    if low in ROCKETBOX_ROLE_CATALOG:
        opts = ROCKETBOX_ROLE_CATALOG[low]
        h = int(hashlib.sha256(f"{slug_seed}|{low}|{variant_index}".encode("utf-8")).hexdigest()[:8], 16)
        return opts[h % len(opts)]

    # Direct Microsoft Rocketbox avatar name (e.g. Police_Male_01, Male_Adult_04, Female_Child_01)
    if "child" in low:
        return ("Children", clean)
    if "adult" in low:
        return ("Adults", clean)
    return ("Professions", clean)


def _get_chbas_index() -> List[str]:
    """Cache file tree of ch-bas/rocketbox-threejs (MIT optimized GLB conversion of all 115 Rocketbox avatars)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    idx_file = CACHE_DIR / "index_chbas_rocketbox.json"
    if idx_file.exists():
        try:
            d = json.loads(idx_file.read_text(encoding="utf-8"))
            if isinstance(d, list) and d:
                return d
        except Exception:
            pass
    for branch in ("main", "master"):
        try:
            url = f"https://api.github.com/repos/ch-bas/rocketbox-threejs/git/trees/{branch}?recursive=1"
            raw = json.loads(_http_get(url, headers={"Accept": "application/vnd.github+json"}).decode("utf-8"))
            paths = [
                f"{branch}|{item['path']}"
                for item in raw.get("tree", [])
                if item.get("type") == "blob" and item.get("path", "").lower().endswith(".glb")
            ]
            if paths:
                idx_file.write_text(json.dumps(paths), encoding="utf-8")
                return paths
        except Exception:
            continue
    return []


def _try_download_chbas_glb(target_name: str, dest: Path, is_anim: bool = False) -> Optional[dict]:
    """Source 1: Download pre-cleaned ~1.1 MB MIT .glb from ch-bas/rocketbox-threejs."""
    paths = _get_chbas_index()
    if not paths:
        return None
    want_a = target_name.lower()
    want_h = _slug_hyphen(target_name)
    want_u = _slug_under(target_name)

    best = None
    best_score = 0
    for entry in paths:
        branch, p = entry.split("|", 1)
        low = p.lower()
        if is_anim and "anim" not in low:
            continue
        if not is_anim and "anim" in low:
            continue
        stem = Path(low).stem
        sc = 0
        if stem in (want_a, want_h, want_u):
            sc = 100
        elif want_h in stem or want_u in stem:
            sc = 60
        if sc > best_score:
            best_score = sc
            best = (branch, p)

    if not best:
        return None
    branch, p = best
    raw_url = f"https://raw.githubusercontent.com/ch-bas/rocketbox-threejs/{branch}/{urllib.parse.quote(p)}"
    try:
        blob = _http_get(raw_url, timeout=60)
        if len(blob) > 256 and blob[:4] == b"glTF":
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
            print(f"[OK]   Rocketbox GLB ({len(blob):,} bytes) -> {dest} (ch-bas/rocketbox-threejs, MIT)")
            return {"source": "ch-bas/rocketbox-threejs", "path": p, "format": "glb", "license": "MIT (Microsoft Rocketbox)"}
    except Exception as exc:
        print(f"[WARN] ch-bas download failed ({raw_url}): {exc}", file=sys.stderr)
    return None


def _try_download_hf_rocketbox_glb(avatar_name: str, dest: Path) -> Optional[dict]:
    """Source 2: Download pre-converted MIT .glb from huggingface.co/datasets/codepawl/rocketbox-avatars-glb."""
    slug = _slug_hyphen(avatar_name)
    url = f"https://huggingface.co/datasets/codepawl/rocketbox-avatars-glb/resolve/main/objects/{slug}/{slug}.glb"
    try:
        blob = _http_get(url, timeout=60)
        if len(blob) > 256 and blob[:4] == b"glTF":
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
            print(f"[OK]   Rocketbox GLB ({len(blob):,} bytes) -> {dest} (Hugging Face codepawl/rocketbox-avatars-glb, MIT)")
            return {"source": "codepawl/rocketbox-avatars-glb", "url": url, "format": "glb", "license": "MIT (Microsoft Rocketbox)"}
    except Exception as exc:
        print(f"[WARN] HF Rocketbox GLB skipped for {avatar_name}: {exc}", file=sys.stderr)
    return None


def _try_sparse_official_fbx(category: str, avatar_name: str, out_dir: Path, slot_slug: str) -> Optional[dict]:
    """Source 3: Official microsoft/Microsoft-Rocketbox selective sparse checkout (ONLY 1 avatar folder, never 10 GB!)."""
    avatar_subpath = f"Assets/Avatars/{category}/{avatar_name}"
    dest_dir = out_dir / f"{slot_slug}_rocketbox"
    fbx_dest = dest_dir / "Export" / f"{avatar_name}.fbx"
    if fbx_dest.exists() and fbx_dest.stat().st_size > 4096:
        print(f"[SKIP] Cached official Rocketbox FBX: {fbx_dest}")
        return {"source": "microsoft/Microsoft-Rocketbox", "path": avatar_subpath, "format": "fbx", "file": str(fbx_dest.relative_to(out_dir)), "license": "MIT (Microsoft Rocketbox)"}

    if not shutil.which("git"):
        return None
    tmp = Path(tempfile.mkdtemp(prefix="rb_sparse_"))
    try:
        repo_dir = tmp / "rb"
        subprocess.run(
            ["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse",
             "https://github.com/microsoft/Microsoft-Rocketbox.git", str(repo_dir)],
            check=True, timeout=90,
        )
        subprocess.run(["git", "-C", str(repo_dir), "sparse-checkout", "set", avatar_subpath], check=True, timeout=60)
        src_folder = repo_dir / avatar_subpath
        if src_folder.exists():
            if dest_dir.exists():
                shutil.rmtree(dest_dir)
            shutil.copytree(src_folder, dest_dir)
            found_fbx = next(dest_dir.rglob("*.fbx"), None)
            if found_fbx:
                print(f"[OK]   Official Rocketbox FBX -> {found_fbx} (microsoft/Microsoft-Rocketbox, MIT)")
                return {"source": "microsoft/Microsoft-Rocketbox", "path": avatar_subpath, "format": "fbx", "file": str(found_fbx.relative_to(out_dir)), "license": "MIT (Microsoft Rocketbox)"}
    except Exception as exc:
        print(f"[WARN] Official Rocketbox sparse fetch failed for {avatar_subpath}: {exc}", file=sys.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return None


def _update_manifest(out_dir: Path, slot_slug: str, info: dict) -> None:
    mf = out_dir / "rocketbox_manifest.json"
    data = {}
    if mf.exists():
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
        except Exception:
            pass
    data[slot_slug] = info
    mf.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# Avatar utuh berukuran 1–3 MB. File jauh lebih kecil (mis. 73 KB) ternyata skinning-nya rusak: kaki menyatu, lengan
# seperti kawat (docs/lessons-learned.md §15). Tolak supaya sumber berikutnya dipakai, termasuk untuk cache lama.
MIN_AVATAR_GLB = 500_000


def _usable_avatar_glb(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < MIN_AVATAR_GLB:
        return False
    with path.open("rb") as fh:
        return fh.read(4) == b"glTF"


def fetch_avatar(role_or_name: str, out_dir: Path, slot_slug: Optional[str] = None, slug_seed: str = "default", variant_index: int = 0) -> bool:
    category, avatar_name = resolve_role_to_avatar(role_or_name, slug_seed=slug_seed, variant_index=variant_index)
    slot = _slug_under(slot_slug or role_or_name)
    out_dir.mkdir(parents=True, exist_ok=True)
    glb_dest = out_dir / f"{slot}.glb"

    # Reuse cached GLB in project or global cache
    cache_glb = CACHE_DIR / "avatars" / f"{_slug_hyphen(avatar_name)}.glb"
    if _usable_avatar_glb(glb_dest):
        print(f"[SKIP] Ready: {glb_dest}")
        return True
    if _usable_avatar_glb(cache_glb):
        shutil.copy2(cache_glb, glb_dest)
        print(f"[CACHE] Copied {avatar_name} -> {glb_dest}")
        return True

    # Try Source 1 (ch-bas GLB) -> Source 2 (Hugging Face GLB) -> Source 3 (Official FBX sparse)
    meta = _try_download_chbas_glb(avatar_name, glb_dest, is_anim=False)
    if meta is not None and not _usable_avatar_glb(glb_dest):
        print(f"[WARN] {avatar_name}: GLB ch-bas terlalu kecil ({glb_dest.stat().st_size:,} B), pakai sumber lain.", file=sys.stderr)
        glb_dest.unlink()
        meta = None
    if meta is None:
        meta = _try_download_hf_rocketbox_glb(avatar_name, glb_dest)
        if meta is not None and not _usable_avatar_glb(glb_dest):
            glb_dest.unlink()
            meta = None
    if meta is not None and glb_dest.exists():
        cache_glb.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(glb_dest, cache_glb)
        meta["avatar"] = avatar_name
        meta["file"] = glb_dest.name
        _update_manifest(out_dir, slot, meta)
        return True

    meta_fbx = _try_sparse_official_fbx(category, avatar_name, out_dir, slot)
    if meta_fbx is not None:
        meta_fbx["avatar"] = avatar_name
        _update_manifest(out_dir, slot, meta_fbx)
        return True

    print(f"[FALLBACK] Rocketbox '{avatar_name}' unreachable -> MPFB2 / 1:7.8 Sculpted Human will handle '{slot}'.")
    return False


def fetch_animation(anim_query: str, out_dir: Path) -> bool:
    """Download a shared Rocketbox animation clip (.glb from ch-bas/rocketbox-threejs)."""
    slug = _slug_under(anim_query)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{slug}.glb"
    cache_anim = CACHE_DIR / "animations" / f"{slug}.glb"

    if dest.exists() and dest.stat().st_size > 256:
        print(f"[SKIP] Animation ready: {dest}")
        return True
    if cache_anim.exists() and cache_anim.stat().st_size > 256:
        shutil.copy2(cache_anim, dest)
        print(f"[CACHE] Copied animation -> {dest}")
        return True

    meta = _try_download_chbas_glb(anim_query, dest, is_anim=True)
    if meta is not None and dest.exists():
        cache_anim.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dest, cache_anim)
        _update_manifest(out_dir, slug, meta)
        return True
    print(f"[FALLBACK] Shared Rocketbox anim '{anim_query}' not downloaded -> procedural Bip01 animation_kit will animate it.")
    return False


def main() -> int:
    p = argparse.ArgumentParser(description="Selective MIT Microsoft Rocketbox avatar & mocap fetcher")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List built-in role -> Microsoft Rocketbox avatar mappings")

    pf = sub.add_parser("fetch", help="Fetch one or more Rocketbox avatars by role or exact name")
    pf.add_argument("roles", nargs="+")
    pf.add_argument("--slug", default="default", help="Project slug for deterministic anti-clone hero rotation")
    pf.add_argument("--out", default="props/characters")

    pa = sub.add_parser("fetch-anim", help="Fetch shared Rocketbox animation clips (.glb)")
    pa.add_argument("anims", nargs="+")
    pa.add_argument("--out", default="props/animations")

    pm = sub.add_parser("sync-manifest", help="Sync rocketbox_characters & rocketbox_animations from work/assets.json")
    pm.add_argument("manifest")
    pm.add_argument("--slug", default="default")
    pm.add_argument("--out", default="props")

    args = p.parse_args()

    if args.cmd == "list":
        for role, items in sorted(ROCKETBOX_ROLE_CATALOG.items()):
            sample = ", ".join(name for _, name in items[:4])
            print(f"  {role:14s} -> {sample}{' ...' if len(items) > 4 else ''}")
        return 0

    if args.cmd == "fetch":
        out = Path(args.out)
        for idx, r in enumerate(args.roles):
            fetch_avatar(r, out, slot_slug=r, slug_seed=args.slug, variant_index=idx)
        return 0

    if args.cmd == "fetch-anim":
        out = Path(args.out)
        for a in args.anims:
            fetch_animation(a, out)
        return 0

    if args.cmd == "sync-manifest":
        mf = Path(args.manifest)
        if not mf.exists():
            return 0
        data = json.loads(mf.read_text(encoding="utf-8"))
        slug = data.get("slug") or args.slug
        out_root = Path(args.out)
        for idx, item in enumerate(data.get("rocketbox_characters", [])):
            if isinstance(item, str):
                fetch_avatar(item, out_root / "characters", slot_slug=item, slug_seed=slug, variant_index=idx)
            elif isinstance(item, dict):
                role_or_av = item.get("avatar") or item.get("role") or item["id"]
                fetch_avatar(role_or_av, out_root / "characters", slot_slug=item.get("id", role_or_av), slug_seed=slug, variant_index=idx)
        for anim in data.get("rocketbox_animations", []):
            fetch_animation(str(anim), out_root / "animations")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())
