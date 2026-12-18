# SFX stem, SYNTHESIZED (sfxlib.py recipes + the story's own audio/story_sfx.py). No recordings, no downloads, no licence strings attached.
# Per story you write audio/cues.json only, a list of:
#   {"t": 2.40, "sfx": "slam", "level": -8, "pan": 0.0}
#   {"t": 0.00, "sfx": "wind", "params": {"gust": 0.8}, "kind": "bed", "level": -29, "dur": 12.0}
# Cue keys: t (s) | sfx (recipe name) | params {recipe arguments} | dur | seed | level (LU vs the voice, max momentary for events, integrated for beds)
#           pan, pan_to (moving sound) | kind event|bed | anchor start|peak|end (which point of the sound sits on t)
#           dist 0..1 (far = darker + roomier) | reverb 0..1 | lp, hp (Hz) | pitch (semitones) | reverse | fade_in, fade_out | note (free text)
# Every distinct sound renders ONCE, in parallel on all CPU cores, and is cached in _cache/ (a rerun with the same cues takes about a second).
#   python3 audio/sfx.py --list                       every recipe with its tags
#   python3 audio/sfx.py --render creak f0=90 d=1.2   writes creak.wav so you can listen to one recipe
import difflib
import functools
import inspect
import json
import os
import re
import sys
import zlib
import numpy as np
from dsp import SR, ns, dbg, hp, lp, fades, pan, st, place, momentary_max, integrated, make_ir, convolve_st, write_wav
import parallel as P
import timeline as T
import sfxlib
try:
    import story_sfx          # noqa: F401  (registers the story's own recipes in sfxlib.REG)
except ImportError as _e:
    if "story_sfx" not in str(_e):
        raise
REG = sfxlib.REG

HERE = os.path.dirname(os.path.abspath(__file__))
N = ns(T.DUR)
SFX_DB = -6.0            # events sit 6 dB under their naive level (standard mix rule)
PEAK_UNDER_VOICE_DB = 1.5  # an event's sample peak never exceeds the voice's sample peak minus this (short clicks would otherwise need huge gain)
CODE = lambda: P.source_hash("sfxlib.py", "sfx.py", "dsp.py", "instruments.py", "story_sfx.py")


class Cue:
    def __init__(self, d, i):
        self.i = i
        self.t = float(d["t"])
        self.kind = d.get("kind", "event")
        self.name = d["sfx"]
        self.params = d.get("params", {})
        self.dur = d.get("dur")
        self.seed = int(d["seed"]) if "seed" in d else zlib.crc32(f"{self.name}|{json.dumps(self.params, sort_keys=True)}|{self.t}".encode()) & 0x7FFFFFFF
        self.p = float(d.get("pan", 0.0))
        self.p_to = d.get("pan_to")
        self.anchor = d.get("anchor", "start")
        self.naive = float(d.get("level", -28 if self.kind == "bed" else -10))
        self.applied = self.naive + (SFX_DB if self.kind == "event" else 0.0)
        self.fx = {k: d[k] for k in ("dist", "reverb", "lp", "hp", "pitch", "reverse", "fade_in", "fade_out") if k in d}
        self.note = d.get("note", "")
        if self.name not in REG:
            close = difflib.get_close_matches(self.name, list(REG), 3)
            raise SystemExit(f"cue {i} (t={self.t}): no SFX recipe '{self.name}'." + (f" Did you mean: {', '.join(close)}?" if close else "") +
                             " List: python3 audio/sfx.py --list. A sound that is specific to this story is written in audio/story_sfx.py (docs/audio.md).")
        self.desc = REG[self.name]["help"] + (f" {json.dumps(self.params)}" if self.params else "")
        self.measured = None
        self.key = P.key_of("sfx", CODE(), self.name, self.params, self.dur, self.seed, self.kind, self.p, self.p_to, self.fx)


@functools.lru_cache(maxsize=4)
def _ir(rt):
    return make_ir(rt, 11, pre=0.01, hf=1.6)


def _process(c):
    """recipe -> processed stereo sound (unit level) and its measured loudness"""
    r = np.random.default_rng(c.seed)
    rec = REG[c.name]
    kw = dict(c.params)
    if c.dur is not None and "d" in inspect.signature(rec["fn"]).parameters:
        kw["d"] = float(c.dur)
    x = np.asarray(rec["fn"](r, **kw), float)
    x = np.nan_to_num(x)
    fx = c.fx
    if fx.get("pitch"):
        ratio = 2 ** (float(fx["pitch"]) / 12)
        m = x.shape[-1]
        idx = np.arange(0, m - 1, ratio)
        x = np.stack([np.interp(idx, np.arange(m), ch) for ch in np.atleast_2d(x)]) if x.ndim == 2 else np.interp(idx, np.arange(m), x)
    if fx.get("reverse"):
        x = x[..., ::-1]
    stereo = x.ndim == 2
    dist = float(fx.get("dist", 0.0))
    lpf = fx.get("lp") or (18000 * (1 - dist) ** 1.5 + 1500 if dist else None)
    if lpf:
        x = lp(x, float(lpf))
    if fx.get("hp"):
        x = hp(x, float(fx["hp"]))
    x = hp(x, 20, 2)
    rv = max(float(fx.get("reverb", 0.0)), dist * 0.5)
    if c.kind == "bed":
        n = ns(float(c.dur or T.DUR - c.t))
        reps = n // x.shape[-1] + 1
        x = np.tile(x, (1, reps)) if stereo else np.tile(x, reps)
        x = x[..., :n]
        x = fades(x, float(fx.get("fade_in", 0.4)), float(fx.get("fade_out", 0.5)))
        rms = np.sqrt(np.mean(x ** 2)) + 1e-12      # beds: no spike more than ~14 dB over the body (crackle, drops)
        x = np.tanh(x / (5 * rms)) * 5 * rms
    else:
        if c.dur is not None and x.shape[-1] > ns(float(c.dur)):
            x = x[..., : ns(float(c.dur))]
        x = fades(x, float(fx.get("fade_in", 0.0015)), float(fx.get("fade_out", 0.02 if c.dur is None else 0.15)))
    if rv > 0:
        mono = x.mean(0) if stereo else x
        tail = ns(1.0)
        mono = np.pad(mono, (0, tail))
        wet = convolve_st(mono, _ir(1.1))
        base = np.pad(st(x), ((0, 0), (0, tail)))
        x = base + wet * rv * 1.2 * (np.std(base) / (np.std(wet) + 1e-12))
    else:
        x = st(x)
    if c.p or c.p_to is not None:
        m = x.mean(0)
        a, b = c.p, (c.p if c.p_to is None else float(c.p_to))
        th = (np.clip(np.linspace(a, b, len(m)), -1, 1) + 1) * np.pi / 4
        x = np.stack([m * np.cos(th), m * np.sin(th)]) * np.sqrt(2)
    pad = np.pad(x, ((0, 0), (0, max(0, ns(0.4) - x.shape[1]))))
    cur = (momentary_max if c.kind == "event" else integrated)(pad)
    return x.astype(np.float32), float(cur)


def render_task(c):
    """one unique sound (worker process): from cache or synthesized, then cached"""
    a, cu = P.cache_get(c.key), P.cache_get(c.key + "_cur")
    if a is not None and cu is not None:
        return c.key, a, float(cu[0]), True
    x, cur = _process(c)
    P.cache_put(c.key, x)
    P.cache_put(c.key + "_cur", np.array([cur]))
    return c.key, x, cur, False


def cues(path=None):
    path = path or os.path.join(HERE, "cues.json")
    if not os.path.exists(path):
        raise SystemExit(f"{path} not found: write the story's sound cues (docs/audio.md, scaffold: python3 audio/cuegen.py)")
    with open(path, encoding="utf-8") as f:
        plan = json.load(f)
    return [Cue(d, i) for i, d in enumerate(plan) if "t" in d and "sfx" in d]


def render(v_ref, v_peak=None, on_event=None):
    """(stereo stem, cue list). Renders every distinct sound once, in parallel."""
    C = cues()
    uniq = {}
    for c in C:
        uniq.setdefault(c.key, c)
    res = P.pmap(_task, list(uniq.values()), label="sfx")
    done = {k: (a, cur) for k, a, cur, _hit in res}
    hits = sum(1 for r in res if r[3])
    P.log(f"sfx: {len(C)} cues, {len(uniq)} distinct sounds ({hits} from cache)")
    out = np.zeros((2, N))
    cap = dbg(v_peak - PEAK_UNDER_VOICE_DB) if v_peak is not None else None
    for c in C:
        x, cur = done[c.key]
        x = x.astype(float)
        g0 = g = dbg(v_ref + c.applied - cur) if np.isfinite(cur) else 1.0
        pk = np.abs(x).max() * g
        if cap is not None and c.kind == "event" and pk > cap:
            g *= cap / pk
        c.measured = c.applied + 20 * np.log10(g / g0)
        L = x.shape[1] / SR
        t0 = c.t - (L if c.anchor == "end" else (np.abs(x).max(0).argmax() / SR if c.anchor == "peak" else 0.0))
        place(out, x * g, t0)
        if on_event:
            on_event(c, x * g, t0)
    return hp(out, 25, 2), C


def _task(c):          # module-level so worker processes can import it
    return render_task(c)


def _list():
    for name in sorted(REG):
        r = REG[name]
        print(f"{name:<14} {'' if r['d'] is None else str(r['d']) + ' s':<8} {r['help']}   [{r['tags']}]")


def _cli():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
    elif a[0] == "--list":
        _list()
    elif a[0] == "--render":
        name, kv, out = a[1], {}, f"{a[1]}.wav"
        i = 2
        while i < len(a):
            if a[i] == "-o":
                out = a[i + 1]
                i += 2
                continue
            k, v = a[i].split("=", 1)
            try:
                kv[k] = json.loads(v)
            except ValueError:
                kv[k] = v
            i += 1
        d = kv.pop("d", None)
        seed = kv.pop("seed", 1)
        c = Cue({"t": 0, "sfx": name, "params": kv, **({"dur": d} if d else {}), "seed": seed}, 0)
        x, cur = _process(c)
        x = x / (np.abs(x).max() + 1e-9) * 0.7
        write_wav(out, x, 16)
        print(f"{out}: {x.shape[1] / SR:.2f} s")


if __name__ == "__main__":
    _cli()
