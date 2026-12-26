#!/usr/bin/env python3
"""Hitung kepadatan visual gag / beat kreatif per 60 detik (target v35: 8-10).

Pemakaian:  python3 tools/gag_density.py <project> [--min 8] [--strict]

Yang dihitung (analisis statis src/*.py, tanpa menjalankan Blender):
  - spawn gag visual (corkboard, kertas terbang, kerumunan, ruang meledak, thermal/xray/micro-flow, bracket, helikopter, ...)
  - link kamera berpemicu (trigger / whip / sky / zoom_through / impact_glitch)
  - aksi komedi: animate_act(..., "panic_flail" dst.) atau segmen animate_sequence kind panic/cheer/sprint/hold_up/brush/drive/point
  - mode visual selain STANDARD_SCENE di src/story.py SHOTS
  - gag yang dideklarasikan eksplisit: `GAGS = [{"frame": 12, "kind": "..."}]` di src/story.py (menggantikan hitungan statis;
    pakai ini bila gag dibuat dalam loop, karena analisis statis hanya melihat satu panggilan per baris kode)
Set dekorasi (rumput, papan, lampu, mesin mobil, layar HP) bukan gag dan tidak dihitung.
"""
import argparse
import ast
import importlib.util
import json
import sys
from pathlib import Path

GAG_SPAWNS = {
    "spawn_corkboard_conspiracy", "spawn_flying_papers", "spawn_crowd_swarm", "spawn_exploded_room_gag",
    "spawn_traffic_cam_street", "spawn_thermal_viewfinder", "spawn_rewind_glitch_overlay", "spawn_target_lock_bracket",
    "spawn_thermal_handprint", "spawn_xray_skeleton", "spawn_subsurface_strata", "spawn_mode_micro_flow",
    "spawn_helicopter", "spawn_money_mound", "spawn_led_billboard", "spawn_dust_puff",
    # video penjelasan (engine_bpy/explainer_kit.py)
    "spawn_step_title", "spawn_path_trail", "spawn_marker", "spawn_label", "spawn_highlight_ring",
    # gerak seru (engine_bpy/fx_kit.py)
    "icon_hud", "icon_world", "big_word", "burst", "stream", "drop_bounce", "arc_move", "spawn_ufo",
}
LINKS = {"add_trigger_wipe_link", "add_whip_pan_link", "add_sky_morph_link", "add_zoom_through_link", "add_impact_glitch_link"}
GAG_ACTS = {"panic_flail", "cheer_jump", "sprint_in_place", "hold_up_clue", "brush_teeth", "drive_steer", "point_reveal"}
GAG_KINDS = {"panic", "cheer", "sprint", "hold_up", "brush", "drive", "point", "pull", "push", "present", "hit", "smash", "strain", "pour"}


def _call_name(node):
    f = node.func
    return f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")


def scan_source(code: str):
    """-> dict kategori -> jumlah (satu per panggilan/dict di kode)."""
    out = {"spawn": 0, "link": 0, "act": 0}
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return out
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            name = _call_name(n)
            if name in GAG_SPAWNS:
                out["spawn"] += 1
            elif name in LINKS:
                out["link"] += 1
            elif name == "animate_act" and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant) and n.args[1].value in GAG_ACTS:
                out["act"] += 1
            elif name == "dict":
                for kw in n.keywords:
                    if kw.arg == "kind" and isinstance(kw.value, ast.Constant) and kw.value.value in GAG_KINDS:
                        out["act"] += 1
        elif isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and k.value == "kind" and isinstance(v, ast.Constant) and v.value in GAG_KINDS:
                    out["act"] += 1
    return out


def _load_story(story_p: Path):
    root, src = str(story_p.parent.parent.resolve()), str(story_p.parent.resolve())
    sys.path[:0] = [root, src]
    try:
        spec = importlib.util.spec_from_file_location("_gag_story", str(story_p))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for d in (root, src):
            if d in sys.path:
                sys.path.remove(d)


def measure(project: Path):
    """-> dict(total_frames, seconds, counts, gags, per60, declared)."""
    src = project / "src"
    counts = {"spawn": 0, "link": 0, "act": 0, "mode": 0}
    total, declared = 0, None
    fps = 30
    story_p = src / "story.py"
    if story_p.exists():
        try:
            mod = _load_story(story_p)
            total = int(getattr(mod, "TOTAL", 0) or 0)
            fps = int(getattr(mod, "FPS", 30) or 30)
            for s in getattr(mod, "SHOTS", []) or []:
                if isinstance(s, dict):
                    modes = s.get("modes") or ([s["mode"]] if "mode" in s else [])
                    counts["mode"] += sum(1 for m in modes if m != "STANDARD_SCENE")
            g = getattr(mod, "GAGS", None)
            if isinstance(g, (list, tuple)):
                declared = len(g)
        except Exception as exc:  # story rusak dilaporkan oleh audit_episode
            print(f"[GAG WARN] src/story.py tidak bisa diimpor: {exc}", file=sys.stderr)
    for pf in sorted(src.glob("*.py")) if src.exists() else []:
        c = scan_source(pf.read_text(encoding="utf-8"))
        for k, v in c.items():
            counts[k] += v
    gags = declared if declared is not None else sum(counts.values())
    secs = total / float(fps) if total else 0.0
    return {"total_frames": total, "seconds": round(secs, 2), "counts": counts, "gags": gags,
            "declared": declared is not None, "per60": round(gags / secs * 60.0, 1) if secs else 0.0}


def main() -> int:
    ap = argparse.ArgumentParser(description="Kepadatan gag per 60 detik")
    ap.add_argument("project", nargs="?", default=".")
    ap.add_argument("--min", type=float, default=8.0, help="batas bawah gag per 60 detik (default 8)")
    ap.add_argument("--strict", action="store_true", help="gagal (exit 1) bila di bawah batas")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = measure(Path(a.project))
    if a.json:
        print(json.dumps(r))
    else:
        c = r["counts"]
        src = "GAGS dideklarasikan" if r["declared"] else "hitungan statis"
        print(f"[GAG] {r['gags']} gag dalam {r['seconds']} s = {r['per60']} per 60 s ({src}; spawn {c['spawn']}, "
              f"link {c['link']}, aksi {c['act']}, mode {c['mode']}). Target 8-10 per 60 s.")
    if 0 < r["seconds"] < 20:
        print("[GAG NOTE] klip < 20 s: angka per 60 s hanya perkiraan kasar; nilai sebenarnya baru bermakna pada video penuh (55-75 s).")
        return 0
    low = r["seconds"] > 0 and r["per60"] < a.min
    if low:
        print(f"[GAG {'FAIL' if a.strict else 'WARN'}] di bawah {a.min:g} per 60 s: tambah gag visual / aksi komedi / link berpemicu.")
    return 1 if (low and a.strict) else 0


if __name__ == "__main__":
    sys.exit(main())
