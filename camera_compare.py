"""Compare OUR camera with the reference shorts (v24.1).
python3 camera_compare.py <render.mp4 | measure.json> [--plan work/camera_plan.json] [--strict]

1. MOTION, measured on the rendered video: runs camera_measure.py (the tool that measured the 20 reference shorts) on our mp4, or reads its JSON, and prints our numbers
   next to the reference ranges (measured on the 20 reference shorts): share of frames holding / drifting / moving, median and p90 speed, moves per 10 s, peak of a move,
   share of push-ins, zoom in the quiet frames. Speeds are frame widths per second (1 px/f at 720 px wide = 1/24 fw/s).
2. SIZES, from the story's camera: work/camera_plan.json, written by `node motion.mjs .`: the share of the film in each shot size against the reference (WS 35, MS 30, INSERT 16, MCU 8, EWS 6, CU 3).
A row says `ok` inside the reference range, `high` / `low` outside it. Nothing here fails the render; --strict exits 1 when any motion row is outside (use it as a gate before the long render).
"""
import sys, os, json, subprocess, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# reference: median and range over the 20 reference shorts, px/f at 720 px wide -> frame widths/s = px/f / 24
PX = 1 / 24
REF = {
    "hold share (< 0.3 px/f)":   (10, 1, 27, "%"),
    "drift share (0.3-2 px/f)":  (24, 4, 38, "%"),
    "move share (>= 2 px/f)":    (65, 34, 94, "%"),
    "median speed":              (3.6 * PX, 1.3 * PX, 12.9 * PX, "fw/s"),
    "p90 speed":                 (16.9 * PX, 9.7 * PX, 29.4 * PX, "fw/s"),
    "moves per 10 s":            (6.0, 2.9, 8.0, ""),
    "move peak (median)":        (13.7 * PX, 5.9 * PX, 36 * PX, "fw/s"),
    "push-ins among zooms":      (65, 50, 85, "%"),
    "quiet-frame zoom (median)": (4.2, 1.0, 21.0, "%/s"),
}
REF_MIX = {"WS": 35, "MS": 30, "INSERT": 16, "MCU": 8, "EWS": 6, "CU": 3}

def load(arg):
    if arg.lower().endswith(".json"): return json.load(open(arg))
    out = os.path.join(tempfile.mkdtemp(), "cm.json")
    subprocess.run([sys.executable, "-I", os.path.join(HERE, "camera_measure.py"), arg, out, "--fps", "12"], check=True)
    return json.load(open(out))

def stats(d):
    rows = [r for r in d["rows"] if r.get("ok")]
    if not rows: sys.exit("camera_compare: no measurable frames (all within 2 frames of a cut?)")
    sp = np.array([r["speed"] for r in rows]); zm = np.array([r["zoom"] for r in rows]); t = np.array([r["t"] for r in rows])
    hold, drift = sp < 0.3 * PX * 1.0, (sp >= 0.3 * PX) & (sp < 2 * PX)
    # moves = runs of speed >= 2 px/f; the peak of each run; a move must reach 6 px/f (0.25 fw/s) to count
    mv = sp >= 2 * PX; peaks = []; i = 0
    while i < len(sp):
        if mv[i]:
            j = i
            while j < len(sp) and mv[j]: j += 1
            if sp[i:j].max() >= 6 * PX: peaks.append(sp[i:j].max())
            i = j
        else: i += 1
    zact = zm[np.abs(zm) > 1.0]; quiet = zm[(sp < 2 * PX)]
    return {
        "hold share (< 0.3 px/f)": 100 * hold.mean(), "drift share (0.3-2 px/f)": 100 * drift.mean(), "move share (>= 2 px/f)": 100 * mv.mean(),
        "median speed": float(np.median(sp)), "p90 speed": float(np.percentile(sp, 90)),
        "moves per 10 s": 10 * len(peaks) / max(d["dur"], 1e-6), "move peak (median)": float(np.median(peaks)) if peaks else 0.0,
        "push-ins among zooms": 100 * float((zact > 0).mean()) if len(zact) else 0.0, "quiet-frame zoom (median)": float(np.median(quiet)) if len(quiet) else 0.0,
    }, len(rows), d["dur"], len(d.get("cuts", []))

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if not a: sys.exit(__doc__)
    plan = sys.argv[sys.argv.index("--plan") + 1] if "--plan" in sys.argv else None
    if plan: a = [x for x in a if x != plan]
    d = load(a[0]); st, n, dur, cuts = stats(d); bad = 0
    print(f"\nMOTION  {os.path.basename(a[0])}: {dur:.1f} s, {cuts} cuts, {n} frame pairs measured at {d['fps']:g} fps (cuts masked)\n")
    print(f"{'measure':28s} {'ours':>9s}   {'reference (range)':26s} verdict")
    for k, (med, lo, hi, u) in REF.items():
        v = st[k]; verdict = "ok" if lo <= v <= hi else ("high" if v > hi else "low"); bad += verdict != "ok"
        f = (lambda x: f"{x:.2f}") if med < 30 else (lambda x: f"{x:.0f}")
        print(f"{k:28s} {f(v):>9s}   {f(med)} ({f(lo)}-{f(hi)}) {u:5s}   {verdict}")
    hints = []
    if st["move share (>= 2 px/f)"] < 34: hints.append("the camera is too still: add a landing move per beat and keep the 0.15 %/frame creep on every hold (docs/camera.md)")
    if st["p90 speed"] > 29.4 * PX or st["move peak (median)"] > 36 * PX: hints.append("moves are too fast: lengthen the glide (dur 30-45) or use MOTION_BLUR for a swoop; SPEED lines of node motion.mjs name the shots")
    if st["moves per 10 s"] < 2.9: hints.append("too few moves: one move per beat of the narration")
    if st["push-ins among zooms"] < 50: hints.append("too many pull-outs: the reference pushes in about two times out of three")
    for h in hints: print("  ->", h)
    p = plan or ("work/camera_plan.json" if os.path.exists("work/camera_plan.json") else None)
    if p and os.path.exists(p):
        pl = json.load(open(p)); print(f"\nSIZES   {p}: share of the film per shot size (from the story's camera)\n")
        print(f"{'size':8s} {'ours':>6s}   {'reference':9s} verdict")
        for k in ["EWS", "WS", "MS", "MCU", "CU", "INSERT"]:
            v = pl["mix"].get(k, 0); r = REF_MIX[k]; dv = v - r; print(f"{k:8s} {v:5.0f}%   {r:7d} %  {'ok' if abs(dv) <= 15 else ('high' if dv > 0 else 'low')}  ({dv:+.0f})")
    else: print("\nSIZES   no work/camera_plan.json: run `node motion.mjs .` first for the size mix")
    sys.exit(1 if bad and "--strict" in sys.argv else 0)

if __name__ == "__main__": main()
