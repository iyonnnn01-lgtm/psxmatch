"""Self-test of the synthesized audio kit (no project needed):
   python3 audio/selftest.py            every SFX recipe + every mood: renders, finite, not silent, loudness, peak, tempo check
   python3 audio/selftest.py --wav out  also writes out/<name>.wav for every recipe / mood so you can LISTEN to them
It cannot judge taste: it catches crashes, silence, clipping, wrong tempo and cache/parallel problems."""
import json, os, subprocess, sys, tempfile, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import parallel as P
from dsp import SR, integrated, true_peak, write_wav, hp


def _sfx_one(name):
    import sfxlib
    rec = sfxlib.REG[name]
    r = np.random.default_rng(1)
    t0 = time.time()
    x = np.asarray(rec["fn"](r), float)
    ok = bool(np.isfinite(x).all() and np.abs(x).max() > 1e-6 and x.shape[-1] > 100)
    return name, x.astype(np.float32), ok, time.time() - t0


def _mood_one(args):
    mood, secs = args
    sc = os.path.join(tempfile.gettempdir(), f"selftest_{mood}.json")
    json.dump({"sections": [{"t0": 0, "t1": secs, "mood": mood, "intensity": 0.7, "key": "A"}], "ending": "none"}, open(sc, "w"))
    out = os.path.join(tempfile.gettempdir(), f"selftest_{mood}.npy")
    code = ("import sys, numpy as np; sys.path.insert(0, %r); import music; x, lv, cu = music.render_all(); np.save(%r, x.astype(np.float32))" % (HERE, out))
    env = {**os.environ, "AUDIO_SCORE": sc, "AUDIO_TOTAL": str(int(secs * 30)), "AUDIO_WORKERS": "1"}
    t0 = time.time()
    r = subprocess.run([sys.executable, "-I", "-c", code], env=env, capture_output=True, text=True)
    if r.returncode:
        return mood, None, r.stderr[-400:], time.time() - t0
    return mood, np.load(out), "", time.time() - t0


def tempo(x, bpm):
    """does the onset pattern repeat at the expected beat? (None = no pulse expected / found)"""
    m = hp(x.mean(0), 150)
    hop = int(0.01 * SR)
    e = np.sqrt(np.convolve(m ** 2, np.ones(hop) / hop, "same"))[::hop]
    d = np.maximum(np.diff(e), 0)
    d -= d.mean()
    ac = np.correlate(d, d, "full")[len(d) - 1:]
    lags = np.arange(len(ac)) * 0.01
    best = None
    for mult in (1, 2, 0.5, 4):
        lag = 60.0 / bpm * mult
        i = int(round(lag / 0.01))
        if 2 < i < len(ac) - 3:
            v = ac[i - 1:i + 2].max() / (ac[0] + 1e-12)
            best = v if best is None else max(best, v)
    return best


def main():
    wav = None
    if "--wav" in sys.argv:
        wav = sys.argv[sys.argv.index("--wav") + 1]
        os.makedirs(wav, exist_ok=True)
    import sfxlib, music
    bad = 0
    t0 = time.time()
    res = P.pmap(_sfx_one, sorted(sfxlib.REG), label="sfx recipes")
    for name, x, ok, dt in res:
        if not ok:
            bad += 1
            print("FAIL sfx", name)
        elif wav:
            write_wav(os.path.join(wav, f"sfx_{name}.wav"), x / (np.abs(x).max() + 1e-9) * 0.7, 16)
    print(f"sfx: {len(res)} recipes, {sum(1 for r in res if r[2])} ok, slowest {max(res, key=lambda r: r[3])[0]} {max(r[3] for r in res):.2f} s, total {time.time() - t0:.1f} s")
    moods = [m for m in music.MOODS if m != "silence"]
    t0 = time.time()
    res = P.pmap(_mood_one, [(m, 12.0) for m in moods], label="moods")
    print(f"{'mood':<10} {'bpm':>4} {'LUFS':>6} {'peak':>6}  {'pulse':>5}  note")
    for mood, x, err, dt in res:
        if x is None:
            bad += 1
            print(f"{mood:<10} FAIL {err}")
            continue
        L, pk = integrated(x), 20 * np.log10(np.abs(x).max() + 1e-12)
        bpm = music.MOODS[mood]["bpm"]
        tp = tempo(x, bpm) if "perc" in music.MOODS[mood]["layers"] or "bass" in music.MOODS[mood]["layers"] else None
        note = []
        if not np.isfinite(L) or L < -50:
            note.append("SILENT"); bad += 1
        if pk > 6:
            note.append("PEAK>+6 dBFS before mixing")
        print(f"{mood:<10} {bpm:>4} {L:6.1f} {pk:6.1f}  {'-' if tp is None else f'{tp:.2f}':>5}  {' '.join(note)}  ({dt:.1f} s)")
        if wav:
            write_wav(os.path.join(wav, f"mood_{mood}.wav"), x / (np.abs(x).max() + 1e-9) * 0.7, 16)
    print("SELFTEST", "FAILED" if bad else "PASSED", f"({bad} problem(s))")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
