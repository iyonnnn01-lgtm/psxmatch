import glob, os
from PIL import Image, ImageDraw
fs = sorted(glob.glob("gallery/*.png"), key=lambda f: (0 if os.path.basename(f).startswith("body") else 1, f))
cols = 9; w, h = 300, 533
rows = (len(fs) + cols - 1) // cols
S = Image.new("RGB", (cols * w, rows * h), (30, 30, 30)); d = ImageDraw.Draw(S)
for i, f in enumerate(fs):
    im = Image.open(f).convert("RGB"); S.paste(im, ((i % cols) * w, (i // cols) * h))
    d.rectangle(((i % cols) * w, (i // cols) * h, (i % cols) * w + w, (i // cols) * h + 18), fill=(0, 0, 0))
    d.text(((i % cols) * w + 3, (i // cols) * h + 3), os.path.basename(f).replace(".png", "")[:46], fill=(255, 255, 0))
S.thumbnail((3000, 3000)); S.save("sheet.jpg", quality=88)
