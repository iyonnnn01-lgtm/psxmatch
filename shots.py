#!/usr/bin/env python3
"""Framings from the narration: MOVE, LAND, HOLD (docs/camera.md).

  python3 shots.py [--work work] [--min 1.4] [--max 4.0] [--target 2.1] [--tail 0.7] [--fps 30]

Reads work/words.json + work/phrases.json (timing.py); writes work/shots.md and work/shots.json.
A framing lasts about 2.1 s; the lens lands 10 frames before its first word. The transition INTO a framing is a
suggestion: move (stay in the place) / cut on action / push-through; when the PLACE changes, use a 6-8 frame dissolve
or a wipe instead (v24.2: or a MATCH CUT, a PUSH-THROUGH or a FOLLOW: `ShotDef.via`, docs/camera.md; mix them). The planner cannot know where the places change: you decide that in work/PLAN.md.
"""
import argparse, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing  # picture_hints

PIVOT = {
    "en": r"^(you see|here'?s the thing|here'?s why|the truth|but|so what|what really|turns out|it turns out)\b",
    "id": r"^(ternyata|begini|nah|sebenarnya|jadi begini|yang terjadi|faktanya|rahasianya|kenyataannya|tapi)\b",
}


END_S = re.compile(r"[.!?][\"”']?$")


END_C = re.compile(r"[,;:][\"”']?$")


def build_candidates(words, phrases, lang, fps, lead, mn, mx):
    """cuts = [(time_s, strength, kind)] sorted; the first is the start (0 s) and the last is added by the caller"""
    cands = []
    for i, p in enumerate(phrases):
        ws = [w for w in words if p["s"] - 1e-3 <= w["s"] <= p["e"] + 1e-3]
        if i > 0:
            prev = phrases[i - 1]["text"].strip()
            strength = 1.0 if END_S.search(prev) else 0.5 if END_C.search(prev) else 0.3
            kind = "sentence" if strength == 1.0 else "comma" if strength == 0.5 else "phrase"
            if re.match(PIVOT.get(lang, PIVOT["en"]), p["text"].strip().lower()):
                strength += 1.2; kind = "pivot"
            cands.append((p["s"], strength, kind))
        # inner cuts of a long phrase: picture words, pauses; plus a forced middle cut when it is longer than max
        if p["e"] - p["s"] >= 2 * mn and len(ws) >= 4:
            hints = {h[1] for h in timing.picture_hints(ws, lang)}
            inner = []
            for k in range(1, len(ws)):
                t, gap = ws[k]["s"], ws[k]["s"] - ws[k - 1]["e"]
                if t - p["s"] < mn or p["e"] - t < mn: continue
                before = ws[k - 1]["w"]
                if END_S.search(before): inner.append((t, 1.0, "sentence"))            # a merged phrase holds a sentence end
                elif END_C.search(before): inner.append((t, 0.5, "comma"))
                elif ws[k]["w"] in hints: inner.append((t, 0.35, "picture word"))
                elif gap > 0.12: inner.append((t, 0.25, "pause"))
            if not inner and p["e"] - p["s"] > mx:
                mid = (p["s"] + p["e"]) / 2
                k = min(range(1, len(ws)), key=lambda k: abs(ws[k]["s"] - mid))
                inner.append((ws[k]["s"], 0.0, "split"))
            cands += inner
    cands.sort()
    return cands


def solve(cuts, mn, mx, target, fps, cut_cost=0.0, pivot_ext=1.35, first_max=None):
    """second-order DP over the cut list: cuts[0] = start, cuts[-1] = end; returns the chosen indices"""
    n = len(cuts)
    T = [c[0] for c in cuts]
    hard = mx * 1.8
    def cost(i, j, k, last):
        d = T[k] - T[j]
        if d <= 0.2: return None
        mxe = mx * pivot_ext if cuts[j][2] == "pivot" else mx
        c = ((d - target) / target) ** 2
        if d < mn: c += 8 * (mn - d) ** 2
        if d > mxe: c += 6 * (d - mxe) ** 2
        if j == 0 and d > target: c += 1.5 * (d - target)          # the hook aims short
        if j == 0 and first_max and d > first_max: c += 6 * (d - first_max) ** 2   # multi: the hook is over by 2 s
        if not last: c += cut_cost - cuts[k][1]                      # every cut costs; a strong place (sentence end, pivot) pays most of it back
        if i is not None and abs((T[j] - T[i]) - d) < 0.3: c += 0.4   # neighbours of equal length: no rhythm
        return c
    INF = float("inf")
    best = {}
    for j in range(1, n):                                           # first shot: start -> j
        if T[j] - T[0] > hard: break
        c = cost(None, 0, j, j == n - 1)
        if c is not None: best[(0, j)] = (c, None)
    for j in range(1, n - 1):
        for i in range(0, j):
            if (i, j) not in best: continue
            base = best[(i, j)][0]
            for k in range(j + 1, n):
                if T[k] - T[j] > hard: break
                c = cost(i, j, k, k == n - 1)
                if c is None: continue
                v = base + c
                if v < best.get((j, k), (INF,))[0]: best[(j, k)] = (v, (i, j))
    ends = [(v[0], key) for key, v in best.items() if key[1] == n - 1]
    if not ends: return [0, n - 1]
    _, key = min(ends)
    path = [key[1], key[0]]
    while best[key][1] is not None:
        key = best[key][1]; path.append(key[0])
    return path[::-1]


SIZES = ["WS", "MS", "INSERT", "WS", "MS", "MCU", "WS", "INSERT", "MS", "EWS"]
TRANS = ["move", "cut on action", "move", "move", "cut on action"]
LAND = 10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    ap.add_argument("--min", type=float, default=1.4, dest="mn")
    ap.add_argument("--max", type=float, default=4.0, dest="mx")
    ap.add_argument("--target", type=float, default=2.1)
    ap.add_argument("--tail", type=float, default=0.7)
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    words = json.load(open(os.path.join(a.work, "words.json"), encoding="utf-8"))
    ph = json.load(open(os.path.join(a.work, "phrases.json"), encoding="utf-8"))
    if not words:
        sys.exit("ERROR: work/words.json is empty: fix the timing first.")
    lang, phrases, fps = ph.get("lang", "id"), ph["phrases"], a.fps
    end = max([w["e"] for w in words] + [phrases[-1]["e"], ph.get("duration", 0)])
    total_s, lead = end + a.tail, LAND / fps
    cand = build_candidates(words, phrases, lang, fps, lead, a.mn, a.mx)
    cuts = [(0.0, 0.0, "start")] + [(max(0.0, t - lead), st, k) for t, st, k in cand] + [(total_s, 0.0, "end")]
    cuts = [c for i, c in enumerate(cuts) if i in (0, len(cuts) - 1) or (c[0] >= a.mn * 0.8 and total_s - c[0] >= a.mn * 0.8)]
    pick = solve(cuts, a.mn, a.mx, a.target, fps, 0.2, 1.35, 3.0)
    frames = [int(round(cuts[i][0] * fps)) for i in pick]
    total = frames[-1]
    shots, trans = [], []
    for n in range(len(pick) - 1):
        f0, f1 = frames[n], frames[n + 1]
        text = " ".join(w["w"] for w in words if f0 / fps + lead - 0.02 <= w["s"] < f1 / fps + lead - 0.02 or (n == 0 and w["s"] < lead))
        size = "MS" if n == 0 else SIZES[n % len(SIZES)]
        shots.append({"id": n + 1, "a": f0, "b": f1, "seconds": round((f1 - f0) / fps, 2), "size": size, "text": text})
        if n:
            trans.append({"into": n + 1, "at": f0, "kind": TRANS[(n - 1) % len(TRANS)], "whoosh_at": f0 - 3, "whoosh_s": round((f0 - 3) / fps, 3)})
    json.dump({"fps": fps, "total": total, "style": "land", "shots": shots, "cuts": trans},
              open(os.path.join(a.work, "shots.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    L = [f"# Framings, move-land-hold ({lang}, {total / fps:.2f} s, {total} frames at {fps} fps)", "",
         "| # | frames | s | size | into it | words |", "|---|---|---|---|---|---|"]
    for i, s in enumerate(shots):
        how = "open mid-action" if i == 0 else trans[i - 1]["kind"]
        L.append(f"| {s['id']} | f{s['a']}-f{s['b']} | {s['seconds']:.1f} | {s['size']} | {how} | {s['text']} |")
    long = [str(s["id"]) for s in shots if s["seconds"] > 6]
    if long:
        L += ["", "CHECK: framings over 6 s (split them): " + ", ".join(long)]
    L += ["", f"LOCATIONS: this film needs at least {-(-int(round(total / fps * 1000)) // int(float(os.environ.get('PLACES_SECONDS') or 10) * 1000))} different places (1 per {float(os.environ.get('PLACES_SECONDS') or 10):g} s, 60 s = 6; each 3 s or more). Give every row of work/PLAN.md a place and write place: \"<name>\" in src/story.ts (docs/locations.md).", "", "Sizes and transitions are suggestions: show what the words name. Place change = dissolve 6-8 f or wipe.", "", f"TOTAL = {total}"]
    open(os.path.join(a.work, "shots.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
