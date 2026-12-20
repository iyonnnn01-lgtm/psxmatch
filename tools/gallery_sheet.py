#!/usr/bin/env python3
"""Contact sheet galeri aset:  python3 gallery_sheet.py <gallery_out> <props_dir> sheet.jpg [cols]
Tiap tile = render + caption (id, lisensi, tris, status tekstur). Ringkasan teks -> <sheet>.txt."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw

out_dir, props, sheet = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 4
attr = {}
if (props / "ATTRIBUTION.json").exists():
    attr = json.loads((props / "ATTRIBUTION.json").read_text(encoding="utf-8"))
reports = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out_dir.glob("*.txt"))]
T, CAP = 384, 54
rows = (len(reports) + cols - 1) // cols
sh = Image.new("RGB", (T * cols, (T + CAP) * max(1, rows)), (20, 20, 24))
d = ImageDraw.Draw(sh)
lines = []
for i, r in enumerate(reports):
    x, y = (i % cols) * T, (i // cols) * (T + CAP)
    jp = out_dir / f"{r['name']}.jpg"
    if jp.exists():
        sh.paste(Image.open(jp).convert("RGB").resize((T, T)), (x, y))
    else:
        d.rectangle([x, y, x + T, y + T], fill=(90, 0, 90))
        d.text((x + 8, y + 8), "RENDER GAGAL\n" + str(r.get("error", ""))[:200], fill=(255, 255, 255))
    a = attr.get(r["name"], {})
    flag = "OK" if r.get("ok") and not r.get("tex_missing") else ("TEX HILANG" if r.get("ok") else "ERROR")
    d.text((x + 6, y + T + 4), r["name"][:58], fill=(235, 235, 235))
    d.text((x + 6, y + T + 20), f"{a.get('license_name', '?')} | {r.get('tris', '?')} -> {r.get('tris_render', '?')} tri | {r.get('style')} | {flag}", fill=(150, 200, 255) if flag == "OK" else (255, 120, 120))
    d.text((x + 6, y + T + 36), f"by {str(a.get('author', '?')).split(', CC BY')[0][:50]}", fill=(160, 160, 160))
    lines.append(f"{r['name']}: {flag} tris={r.get('tris')} tris_render={r.get('tris_render')} tex_missing={r.get('tex_missing')} size={r.get('size_xyz')} {r.get('error', '')}")
sh.save(sheet, quality=88)
Path(sheet).with_suffix(".txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(sheet, len(reports))
