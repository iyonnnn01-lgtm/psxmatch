#!/usr/bin/env python3
"""Burn word captions into rendered frames (run AFTER render.mjs, BEFORE finish.sh).

Usage:
  python3 captions.py work/words.json frames --out frames_cap [--style psx|classic] [--scale 1.0] [--frames 0-99]
  mv frames frames_clean && mv frames_cap frames      # finish.sh reads frames/ (never edited)

Styles:
  psx (DEFAULT): Uppercase crisp retro pixel font (5x7 arcade grid scaled NEAREST), warm orange-peach fill (#ff9e54),
                 thick hard black pixel outline, positioned at y = 1345 px (~70% of 1920 height) — matching the
                 "HIDE ONE PAPERCLIP" / "A ONE-HOUR HEAD START" retro PS1 video aesthetic.
  classic:       Original Archivo Black white fill + black outline + soft drop shadow.
  toon:          Video penjelasan gaya kartun: Poppins Bold putih bergaris tipis, SATU baris, maks. 3 kata.
                 words.json berbentuk {"style": "toon", "phrases": [{"s": detik, "e": detik, "t": "teks"}]}.
  cerah:         Video penjelasan gaya "3D cerah": Poppins Bold putih bergaris gelap tebal, SATU baris, maks. 3 kata,
                 ganti seketika. Kata kunci berwarna: *kuning* = kunci, ~biru~ = air/udara, !merah! = bahaya.
                 words.json {"style": "cerah", "y": 0.724, "phrases": [{"s":, "e":, "t":, "y": opsional}]}.
                 Bila ada work/hud.json (engine_bpy.cerah_anim.Hud), label bergaris penunjuk ikut digambar.
"""
import json, os, re, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = next((p for p in (os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf"),) if os.path.exists(p)), None)
REF_FONT_PX = 72
BASELINE_Y = 1350
SCALE = 0.92
OUTLINE_REF = 6
SHADOW_REF = (3, 4)
MAX_W = 0.88
LEAD = 0

GLYPHS = {
    "0": ["01110","10001","10011","10101","11001","10001","01110"],
    "1": ["00100","01100","00100","00100","00100","00100","01110"],
    "2": ["01110","10001","00001","00110","01000","10000","11111"],
    "3": ["11110","00001","00001","01110","00001","00001","11110"],
    "4": ["00010","00110","01010","10010","11111","00010","00010"],
    "5": ["11111","10000","11110","00001","00001","10001","01110"],
    "6": ["01110","10000","11110","10001","10001","10001","01110"],
    "7": ["11111","00001","00010","00100","01000","01000","01000"],
    "8": ["01110","10001","10001","01110","10001","10001","01110"],
    "9": ["01110","10001","10001","01111","00001","00010","01100"],
    "A": ["01110","10001","10001","11111","10001","10001","10001"],
    "B": ["11110","10001","10001","11110","10001","10001","11110"],
    "C": ["01110","10001","10000","10000","10000","10001","01110"],
    "D": ["11110","10001","10001","10001","10001","10001","11110"],
    "E": ["11111","10000","10000","11110","10000","10000","11111"],
    "F": ["11111","10000","10000","11110","10000","10000","10000"],
    "G": ["01110","10001","10000","10111","10001","10001","01110"],
    "H": ["10001","10001","10001","11111","10001","10001","10001"],
    "I": ["01110","00100","00100","00100","00100","00100","01110"],
    "J": ["00111","00010","00010","00010","10010","10010","01100"],
    "K": ["10001","10010","10100","11000","10100","10010","10001"],
    "L": ["10000","10000","10000","10000","10000","10000","11111"],
    "M": ["10001","11011","10101","10001","10001","10001","10001"],
    "N": ["10001","11001","10101","10011","10001","10001","10001"],
    "O": ["01110","10001","10001","10001","10001","10001","01110"],
    "P": ["11110","10001","10001","11110","10000","10000","10000"],
    "Q": ["01110","10001","10001","10001","10101","10010","01101"],
    "R": ["11110","10001","10001","11110","10100","10010","10001"],
    "S": ["01111","10000","10000","01110","00001","00001","11110"],
    "T": ["11111","00100","00100","00100","00100","00100","00100"],
    "U": ["10001","10001","10001","10001","10001","10001","01110"],
    "V": ["10001","10001","10001","10001","10001","01010","00100"],
    "W": ["10001","10001","10001","10101","10101","11011","10001"],
    "X": ["10001","10001","01010","00100","01010","10001","10001"],
    "Y": ["10001","10001","01010","00100","00100","00100","00100"],
    "Z": ["11111","00001","00010","00100","01000","10000","11111"],
    "-": ["00000","00000","00000","11111","00000","00000","00000"],
    "?": ["01110","10001","00001","00110","00100","00000","00100"],
    "!": ["00100","00100","00100","00100","00100","00000","00100"],
    ".": ["00000","00000","00000","00000","00000","01100","01100"],
    ",": ["00000","00000","00000","00000","00100","00100","01000"],
    ":": ["00000","00100","00100","00000","00100","00100","00000"],
    "'": ["00100","00100","01000","00000","00000","00000","00000"],
    '"': ["01010","01010","00000","00000","00000","00000","00000"],
    "$": ["00100","01111","10100","01110","00101","11110","00100"],
    "%": ["11001","11010","00100","01000","10110","00110","00000"],
    " ": ["00000","00000","00000","00000","00000","00000","00000"],
}


def groups(words):
    """Group words: a short word (<= 3 letters) waits for the next word; max 3 words; punctuation ends a group."""
    out, cur = [], []
    for w in words:
        cur.append(w); t = w["w"]
        letters = re.sub(r"[^A-Za-z0-9]", "", t)
        ends = bool(re.search(r"[,.;:!?\"”]$", t))
        if ends or len(cur) >= 3 or (len(letters) > 3 and len(cur) >= 1):
            out.append(cur); cur = []
    if cur: out.append(cur)
    return [{"text": " ".join(x["w"] for x in g), "s": g[0]["s"], "e": g[-1]["e"]} for g in out]


def timeline(groups_, fps=30, hold=0.25):
    tl = []
    for i, g in enumerate(groups_):
        a = int(round(g["s"] * fps)) - LEAD
        nxt = groups_[i + 1]["s"] if i + 1 < len(groups_) else g["e"] + hold
        b_t = nxt if (nxt - g["e"]) <= hold else g["e"] + hold
        tl.append((a, int(round(b_t * fps)), g["text"]))
    return tl


PSX_CAPTION_PALETTES = {
    "psx":           [(255,178,102),(255,166,88),(255,152,74),(250,138,62),(242,124,52),(232,112,44),(220,100,38)],
    "psx-amber":     [(255,178,102),(255,166,88),(255,152,74),(250,138,62),(242,124,52),(232,112,44),(220,100,38)],
    "psx-cyan":      [(168,252,255),(132,245,255),(94,235,255),(64,220,250),(46,200,242),(36,182,232),(28,162,218)],
    "psx-yellow":    [(255,248,148),(255,238,112),(255,224,78),(250,210,54),(242,194,38),(230,176,28),(216,158,20)],
    "psx-white-crt": [(255,255,255),(248,250,255),(240,244,250),(232,238,246),(224,230,240),(214,222,234),(204,212,226)],
    "psx-lime-hud":  [(186,255,148),(156,252,116),(122,245,88),(92,235,68),(72,218,54),(56,198,44),(44,178,36)],
    "psx-red-alert": [(255,220,118),(255,180,82),(255,134,64),(252,96,54),(242,68,46),(226,48,38),(204,36,32)],
}


def resolve_caption_style(style_arg):
    if style_arg and style_arg != "auto":
        return style_arg
    for cand in ("work/DNA.json", os.path.join(HERE, "work", "DNA.json")):
        if os.path.exists(cand):
            try:
                dna = json.load(open(cand, encoding="utf-8"))
                st = dna.get("captionStyle")
                if st in PSX_CAPTION_PALETTES:
                    return st
            except Exception:
                pass
    return "psx-amber"


def draw_caption_psx(im, text, scale=SCALE, style="psx-amber"):
    H, W = im.height, im.width
    k = H / 1920.0
    up = re.sub(r"[“”]", '"', re.sub(r"[‘’]", "'", text.upper())).strip()
    if not up:
        return im
    max_cols = max(1, len(up) * 6 - 1)
    px = max(3, int(round(8.5 * scale * k)))
    while (max_cols + 4) * px > W * MAX_W and px > 3:
        px -= 1
    gw = max_cols + 4
    gh = 11
    grid = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)]:
        for idx, ch in enumerate(up):
            pat = GLYPHS.get(ch, GLYPHS[" "])
            for r, row in enumerate(pat):
                for c, bit in enumerate(row):
                    if bit == "1":
                        d.point((2 + idx * 6 + c + ox, 2 + r + oy), fill=(0, 0, 0, 255))
    palette = PSX_CAPTION_PALETTES.get(style, PSX_CAPTION_PALETTES["psx-amber"])
    for idx, ch in enumerate(up):
        pat = GLYPHS.get(ch, GLYPHS[" "])
        for r, row in enumerate(pat):
            for c, bit in enumerate(row):
                if bit == "1":
                    col = palette[r]
                    d.point((2 + idx * 6 + c, 2 + r), fill=(col[0], col[1], col[2], 255))

    scaled = grid.resize((gw * px, gh * px), Image.NEAREST)
    out = im.convert("RGBA")
    x = (W - scaled.width) // 2
    y = int(round(BASELINE_Y * k)) - scaled.height // 2
    out.alpha_composite(scaled, (x, y))
    return out.convert("RGB")


def draw_caption_classic(im, text, scale=SCALE):
    H = im.height; k = H / 1920
    size = max(8, int(round(REF_FONT_PX * scale * k)))
    font = ImageFont.truetype(FONT, size)
    ow = max(1, int(round(OUTLINE_REF * scale * k))); sx, sy = (int(round(v * scale * k)) for v in SHADOW_REF)
    while font.getlength(text) > im.width * MAX_W and size > 8:
        size -= 2; font = ImageFont.truetype(FONT, size)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    x = im.width / 2; y = BASELINE_Y * k
    d.text((x + sx, y + sy), text, font=font, anchor="ms", fill=(0, 0, 0, 150), stroke_width=ow, stroke_fill=(0, 0, 0, 150))
    d.text((x, y), text, font=font, anchor="ms", fill=(255, 255, 255, 255), stroke_width=ow, stroke_fill=(0, 0, 0, 255))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


TOON_FONT = os.path.join(HERE, "fonts", "Poppins-Bold.ttf")
TOON_MAX_WORDS = 3
TOON_FONT_PX = 80
TOON_CENTER_Y = 1450


def toon_timeline(phrases, fps=30):
    """[(frame_awal, frame_akhir, teks)] dari frasa; menolak > 3 kata, baris ganda, atau waktu bertumpuk."""
    tl, last = [], 0
    for i, p in enumerate(phrases):
        t = str(p["t"]).strip()
        a, b = int(round(float(p["s"]) * fps)), int(round(float(p["e"]) * fps))
        if not t or "\n" in t or len(t.split()) > TOON_MAX_WORDS:
            raise ValueError(f"phrases[{i}] harus 1 baris, 1-{TOON_MAX_WORDS} kata: {t!r}")
        if b <= a or a < last:
            raise ValueError(f"phrases[{i}] waktunya terbalik atau menimpa frasa sebelumnya: {t!r}")
        tl.append((a, b, t)); last = b
    return tl


def draw_caption_toon(im, text, age=99):
    """`age` = frame sejak frasa muncul, untuk pantulan kecil."""
    k = im.height / 1920.0
    pop = {0: 0.86, 1: 1.06, 2: 1.03}.get(age, 1.0)
    size = max(8, int(round(TOON_FONT_PX * k * pop)))
    font = ImageFont.truetype(TOON_FONT, size)
    while font.getlength(text) > im.width * MAX_W and size > 8:
        size -= 2; font = ImageFont.truetype(TOON_FONT, size)
    ow = max(1, int(round(6 * k)))
    x, y = im.width / 2.0, TOON_CENTER_Y * k
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    ink = (20, 20, 26, 255)
    d.text((x, y + ow), text, font=font, anchor="mm", fill=(20, 20, 26, 130), stroke_width=ow, stroke_fill=(20, 20, 26, 130))
    d.text((x, y), text, font=font, anchor="mm", fill=(255, 255, 255, 255), stroke_width=ow, stroke_fill=ink)
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


CERAH_FONT_PX = 80
CERAH_Y = 0.724
CERAH_COLORS = {"*": (255, 214, 51), "~": (74, 222, 255), "!": (255, 91, 91)}
CERAH_INK = (16, 20, 32, 255)
CERAH_MARKUP = re.compile(r"(\*[^*\s][^*]*\*|~[^~\s][^~]*~|![^!\s][^!]*!)")


def cerah_segments(text):
    """"Dari *hujan*!" -> [("Dari ", putih), ("hujan", kuning), ("!", putih)]."""
    out = []
    for part in CERAH_MARKUP.split(text):
        if not part:
            continue
        if CERAH_MARKUP.fullmatch(part):
            out.append((part[1:-1], CERAH_COLORS[part[0]]))
        else:
            out.append((part, (255, 255, 255)))
    return out


def cerah_timeline(phrases, fps=30):
    plain = [dict(p, t="".join(t for t, _ in cerah_segments(str(p["t"]).strip()))) for p in phrases]
    toon_timeline(plain, fps)  # aturan yang sama: 1 baris, maks. 3 kata, tidak bertumpuk
    return [(int(round(float(p["s"]) * fps)), int(round(float(p["e"]) * fps)), (str(p["t"]).strip(), p.get("y")))
            for p in phrases]


def draw_caption_cerah(im, text, y_frac=CERAH_Y):
    k = im.height / 1920.0
    segs = cerah_segments(text)
    plain = "".join(t for t, _ in segs)
    size = max(8, int(round(CERAH_FONT_PX * k)))
    font = ImageFont.truetype(TOON_FONT, size)
    while font.getlength(plain) > im.width * MAX_W and size > 8:
        size -= 2; font = ImageFont.truetype(TOON_FONT, size)
    ow = max(1, int(round(8 * k)))
    y = y_frac * im.height
    places, x = [], (im.width - font.getlength(plain)) / 2.0
    for t, col in segs:
        places.append((x, t, col)); x += font.getlength(t)
    shadow = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(shadow)
    for x, t, _ in places:
        d.text((x, y + ow), t, font=font, anchor="lm", fill=(0, 0, 0, 150), stroke_width=ow, stroke_fill=(0, 0, 0, 150))
    layer = shadow.filter(ImageFilter.GaussianBlur(max(1.0, 5 * k)))
    d = ImageDraw.Draw(layer)
    for x, t, _ in places:
        d.text((x, y), t, font=font, anchor="lm", fill=CERAH_INK, stroke_width=ow, stroke_fill=CERAH_INK)
    for x, t, col in places:
        d.text((x, y), t, font=font, anchor="lm", fill=col + (255,))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def draw_hud(im, items):
    """Label penunjuk dari work/hud.json: titik di benda, garis tumbuh, kotak muncul sedikit membesar."""
    k = im.height / 1920.0
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    for it in items:
        if it.get("k") != "label":
            continue
        age, col = int(it.get("age", 99)), _hex_rgb(it.get("color", "#ffd21f"))
        ax, ay = it["a"][0] * k, it["a"][1] * k
        pop = {4: 0.72, 5: 0.90, 6: 1.08, 7: 1.04}.get(age, 1.0)
        f_title = ImageFont.truetype(TOON_FONT, max(6, int(round(30 * k * pop))))
        f_value = ImageFont.truetype(TOON_FONT, max(8, int(round(54 * k * pop))))
        title, value = str(it.get("title", "")), str(it.get("value", ""))
        w = max(f_title.getlength(title), f_value.getlength(value)) + 44 * k * pop
        h = (112 if value else 62) * k * pop
        m = 28 * k
        cx = min(max(ax + it["d"][0] * k, m + w / 2), im.width - m - w / 2)
        cy = min(max(ay + it["d"][1] * k, m + h / 2), im.height - m - h / 2)
        grow = min(1.0, (age + 1) / 6.0)
        ex, ey = ax + (cx - ax) * grow, ay + (cy - ay) * grow
        d.line((ax, ay, ex, ey), fill=CERAH_INK, width=max(2, int(round(10 * k))))
        d.line((ax, ay, ex, ey), fill=(255, 255, 255, 255), width=max(1, int(round(4 * k))))
        r = 13 * k * min(1.0, (age + 2) / 5.0)
        d.ellipse((ax - r, ay - r, ax + r, ay + r), fill=col + (255,), outline=(255, 255, 255, 255),
                  width=max(1, int(round(4 * k))))
        if age < 4:
            continue
        d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=18 * k, fill=(18, 24, 40, 232),
                            outline=col + (255,), width=max(1, int(round(4 * k))))
        if value:
            d.text((cx, cy - h / 2 + 30 * k * pop), title, font=f_title, anchor="mm", fill=(225, 233, 245, 255))
            d.text((cx, cy + 17 * k * pop), value, font=f_value, anchor="mm", fill=col + (255,))
        else:
            d.text((cx, cy), title, font=f_title, anchor="mm", fill=col + (255,))
    return Image.alpha_composite(im.convert("RGBA"), layer).convert("RGB")


def draw_caption(im, text, scale=SCALE, style="psx"):
    resolved = resolve_caption_style(style)
    return draw_caption_classic(im, text, scale) if resolved == "classic" and FONT else draw_caption_psx(im, text, scale, resolved)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = lambda n, d=None: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
    words = json.load(open(a[0], encoding="utf-8")); src = a[1]; out = opt("--out", "frames_cap")
    kind = words.get("style") if isinstance(words, dict) else None
    toon, cerah = kind == "toon", kind == "cerah"
    scale = float(opt("--scale", SCALE))
    style = kind if (toon or cerah) else resolve_caption_style(opt("--style", "auto"))
    os.makedirs(out, exist_ok=True)
    files = sorted(f for f in os.listdir(src) if re.match(r"f\d{4}\.jpg$", f))
    rng = opt("--frames")
    if rng: lo, hi = map(int, rng.split("-")); files = [f for f in files if lo <= int(f[1:5]) <= hi]
    hud = {}
    hud_file = os.path.join(os.path.dirname(os.path.abspath(a[0])), "hud.json")
    if cerah and os.path.exists(hud_file):
        hud = json.load(open(hud_file, encoding="utf-8")).get("frames", {})
    if cerah:
        tl = cerah_timeline(words["phrases"])
    else:
        tl = toon_timeline(words["phrases"]) if toon else timeline(groups(words))
    for f in files:
        n = int(f[1:5]); im = Image.open(os.path.join(src, f)).convert("RGB")
        hit = next(((s, c) for s, e, c in tl if s <= n < e), None)
        if hud.get(str(n)): im = draw_hud(im, hud[str(n)])
        if hit and cerah:
            text, y = hit[1]
            im = draw_caption_cerah(im, text, float(y if y is not None else words.get("y", CERAH_Y)))
        elif hit:
            im = draw_caption_toon(im, hit[1], n - hit[0]) if toon else draw_caption(im, hit[1], scale, style)
        im.save(os.path.join(out, f), quality=95, subsampling=0)
    print(f"{len(files)} frames -> {out}  ({len(tl)} captions, style {style}, scale {scale})")


if __name__ == "__main__":
    main()
