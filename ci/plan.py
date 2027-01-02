#!/usr/bin/env python3
"""Compute parallel GitHub Actions render matrix (up to 20 chunks) from src/story.py TOTAL."""

import json
import math
import os
import re
import sys
from pathlib import Path


def main():
    chunk = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else 90
    total_override = sys.argv[2] if len(sys.argv) > 2 else ""

    # "total" boleh berupa rentang untuk menambal sebagian video: "527-553,647-673"
    ranges = []
    if "-" in total_override:
        for part in total_override.split(","):
            m = re.fullmatch(r"\s*(\d+)\s*-\s*(\d+)\s*", part)
            if not m or int(m.group(2)) < int(m.group(1)):
                raise SystemExit(f"Rentang frame tidak valid: {part!r} (contoh: 527-553,647-673)")
            ranges.append((int(m.group(1)), int(m.group(2))))
        total = sum(b - a + 1 for a, b in ranges)
    else:
        if total_override.strip():
            total = int(total_override.strip())
        else:
            st = Path("src/story.py").read_text(encoding="utf-8")
            m = re.search(r"TOTAL\s*=\s*(\d+)", st)
            if not m:
                raise SystemExit("TOTAL not found in src/story.py")
            total = int(m.group(1))
        if total > 0:
            ranges = [(0, total - 1)]

    if total <= 0:
        raise SystemExit(f"Invalid TOTAL={total}")

    # Cap at 20 chunks so 1 parallel wave on GitHub Actions finishes cleanly
    chunk = max(chunk, math.ceil(total / 20.0))
    include = []
    idx = 0
    for first, last in ranges:
        for a in range(first, last + 1, chunk):
            include.append({"i": idx, "a": a, "b": min(last, a + chunk - 1)})
            idx += 1

    matrix_json = json.dumps({"include": include})
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as fh:
            fh.write(f"matrix={matrix_json}\n")
            fh.write(f"total={total}\n")
    print(f"Planned {len(include)} chunk(s) for TOTAL={total} frames (chunk={chunk}).")


if __name__ == "__main__":
    main()
