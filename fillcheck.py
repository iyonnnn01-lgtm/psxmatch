#!/usr/bin/env python3
"""Background fullness check: flags stills whose background looks empty.

Usage:  python3 fillcheck.py stills [--out stills_fill] [--sky 0.25]
        (stills = folder of f####.jpg from render.mjs; any *.jpg works)

Each still is scaled to 540x960 and cut into 30 px cells. A cell is "flat" when it has almost no edges and almost no
luminance variation (nothing drawn there). The top --sky share of the frame is ignored (a smooth sky is fine; clouds,
sun and haze are covered by the world rules, not by this check). Flat cells that touch form blobs; the biggest blob is
what the eye reads as "empty".

Calibration (calibrated once on 38 reference frames, 540x960, not shipped): biggest blob p50 9 %, p90 27 %, max 36 % of the frame (limit set at 37).
  <= 27 %   ok      (as full as 90 % of the reference frames)
  27-37 %   check   (fuller than the emptiest reference frames: look at the overlay, add props where it is bare)
  >  37 %   EMPTY   (emptier than every reference frame: fix before the full render)
Cartoon flat fills (a plain wall, a calm sky-blue sea) are normal, so this is a sanity check, not a verdict: open the red
overlay in --out and judge the flagged area. Writes <out>/f####.jpg (flat cells tinted red) and <out>/fill_report.txt.
Needs numpy and Pillow.
"""
import glob, os, sys
import numpy as np
from PIL import Image, ImageFilter

CELL, OK_MAX, CHECK_MAX = 30, 0.27, 0.37
GRAD_T, STD_T = 3.2, 9.0   # a cell is flat below both (gradient mean, luminance std)

def flat_cells(path, sky):
    im = Image.open(path).convert("RGB").resize((540, 960), Image.LANCZOS)
    lum = np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32)
    gy, gx = np.gradient(lum); g = np.hypot(gx, gy)
    ch, cw = lum.shape[0] // CELL, lum.shape[1] // CELL
    flat = np.zeros((ch, cw), bool)
    for i in range(ch):
        for j in range(cw):
            b = (slice(i * CELL, (i + 1) * CELL), slice(j * CELL, (j + 1) * CELL))
            flat[i, j] = g[b].mean() < GRAD_T and lum[b].std() < STD_T
    flat[: int(ch * sky)] = False
    return im, flat

def biggest_blob(flat):
    seen = np.zeros_like(flat); best = 0
    for i in range(flat.shape[0]):
        for j in range(flat.shape[1]):
            if flat[i, j] and not seen[i, j]:
                stack, n = [(i, j)], 0; seen[i, j] = True
                while stack:
                    y, x = stack.pop(); n += 1
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        yy, xx = y + dy, x + dx
                        if 0 <= yy < flat.shape[0] and 0 <= xx < flat.shape[1] and flat[yy, xx] and not seen[yy, xx]:
                            seen[yy, xx] = True; stack.append((yy, xx))
                best = max(best, n)
    return best / flat.size

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
    src = a[0]; out = opt("--out", src.rstrip("/") + "_fill"); sky = float(opt("--sky", 0.25))
    os.makedirs(out, exist_ok=True)
    lines, worst = [], 0
    for f in sorted(glob.glob(os.path.join(src, "*.jpg"))):
        im, flat = flat_cells(f, sky); blob = biggest_blob(flat)
        verdict = "ok" if blob <= OK_MAX else "check" if blob <= CHECK_MAX else "EMPTY"
        lines.append(f"{os.path.basename(f):22s} flat {flat.mean() * 100:4.0f} %   biggest blob {blob * 100:4.0f} %   {verdict}")
        worst = max(worst, blob)
        tint = Image.new("RGB", im.size, (255, 0, 0)); mask = Image.new("L", im.size, 0)
        m = np.kron(flat, np.ones((CELL, CELL), np.uint8)) * 90
        mask.paste(Image.fromarray(m.astype(np.uint8)), (0, 0))
        Image.composite(tint, im, mask).save(os.path.join(out, os.path.basename(f)), quality=90)
    txt = "\n".join(lines) + f"\nworst blob {worst * 100:.0f} %  (ok <= {OK_MAX * 100:.0f}, check <= {CHECK_MAX * 100:.0f}, else EMPTY)\n"
    open(os.path.join(out, "fill_report.txt"), "w").write(txt); print(txt)

if __name__ == "__main__":
    main()
