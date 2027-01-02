#!/usr/bin/env python3
"""Ganti rentang frame di video penuh dengan frame dari video tambalan (render `total=a-b,c-d`).

    python3 tools/patch_video.py penuh.mp4 tambalan.mp4 527-553,647-673 hasil.mp4

Video tambalan berisi rentang-rentang itu berurutan tanpa jeda. Audio diambil dari video penuh.
"""
import subprocess
import sys


def count(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                                   "-show_entries", "stream=nb_read_frames", "-of", "default=nw=1:nk=1", path])
    return int("".join(c for c in out.decode() if c.isdigit()))


def main():
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    full, patch, spec, dest = sys.argv[1:]
    ranges = [tuple(int(x) for x in part.split("-")) for part in spec.split(",")]
    total, need = count(full), sum(b - a + 1 for a, b in ranges)
    if count(patch) != need:
        raise SystemExit(f"video tambalan {count(patch)} frame, rentang meminta {need}")
    pieces, pos, used = [], 0, 0
    for a, b in ranges:
        if a < pos or b >= total:
            raise SystemExit("rentang harus berurutan, tidak bertumpuk, dan di dalam video")
        if a > pos:
            pieces.append((0, pos, a))
        pieces.append((1, used, used + b - a + 1))
        pos, used = b + 1, used + b - a + 1
    if pos < total:
        pieces.append((0, pos, total))
    graph = "".join(f"[{s}:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[p{i}];"
                    for i, (s, a, b) in enumerate(pieces))
    graph += "".join(f"[p{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=1:a=0[v]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", full, "-i", patch, "-filter_complex", graph,
                    "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                    "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-color_range", "tv", "-r", "30", "-c:a", "copy", "-movflags", "+faststart", dest], check=True)
    if count(dest) != total:
        raise SystemExit(f"hasil {count(dest)} frame, seharusnya {total}")
    print(f"OK {dest}: {total} frame, ditambal {need} frame")


if __name__ == "__main__":
    main()
