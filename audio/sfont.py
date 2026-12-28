# SoundFont backend for music.py: the same score (moods, chords, motifs) played by recorded instruments.
# Engine: FluidSynth (github.com/FluidSynth/fluidsynth, LGPL-2.1, called as a program). Sounds: FluidR3 GM by Frank Wen (MIT licence).
# Install: apt-get install -y fluidsynth fluid-soundfont-gm     Another bank: SOUNDFONT=/path/to/bank.sf2 (check its licence first).
# music.py stays the composer; this file only turns each (section, layer) into MIDI notes and renders them.
import os
import shutil
import struct
import subprocess
import tempfile
import numpy as np
from dsp import SR, ns, rng, read_wav

BANKS = ["/usr/share/sounds/sf2/FluidR3_GM.sf2", "/usr/share/sounds/sf3/MuseScore_General.sf3", "/usr/share/sounds/sf2/MuseScore_General.sf2"]
TPS = 960                                   # MIDI ticks per second (480 per quarter at 120 bpm)
GM = {  # instrument name used in music.py -> General MIDI program (0-based)
    "celesta": 8, "glock": 9, "musicbox": 10, "vibes": 11, "marimba": 12, "xylophone": 13, "keys": 4, "piano": 0, "harp": 46,
    "ukulele": 24, "guitar": 25, "pluck": 45, "pizz": 45, "stac": 45, "upright": 32, "bass": 33, "sub": 39, "tuba": 58, "cello": 42,
    "flute": 73, "piccolo": 72, "recorder": 74, "whistle": 78, "ocarina": 79, "clarinet": 71, "oboe": 68, "bassoon": 70,
    "horn": 60, "brass_soft": 61, "brass": 61, "trumpet": 56, "trombone": 57, "accordion": 21,
    "strings": 48, "tremolo": 44, "choir": 52, "warm": 89, "organ": 19,
}
DRUM = {"kick": 36, "snare": 38, "clap": 39, "hat": 42, "ohat": 46, "shaker": 70, "brush": 37, "swish": 69, "tom": 45, "taiko": 41,
        "wood": 76, "tick": 77, "heart": 35, "crash": 49, "ride": 51, "tamb": 54, "triangle": 81, "roll": 38}
PAN = {"melody": 74, "arp": 50, "strum": 46, "pad": 64, "bass": 64, "brass": 80, "pulse": 54, "perc": 64, "fill": 70, "drone": 64, "ending": 64}


def bank():
    p = os.environ.get("SOUNDFONT")
    if p:
        if not os.path.exists(p):
            raise SystemExit(f"SOUNDFONT={p} does not exist")
        return p
    return next((b for b in BANKS if os.path.exists(b)), None)


def available():
    return bool(shutil.which("fluidsynth") and bank())


def program(name):
    if name not in GM:
        raise SystemExit(f"score: unknown instrument '{name}'. Soundfont instruments: {', '.join(sorted(GM))}")
    return GM[name]


def _vel(v):
    return int(np.clip(36 + 84 * v, 1, 127))


# ------------------------------------------------------------------ MIDI + render
def _varlen(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def midi_bytes(notes, prog, length_s, drums=False, pan=64):
    """notes = [(t, dur, midi, vel 1..127)] in seconds -> a format-0 MIDI file that lasts exactly length_s"""
    ch = 9 if drums else 0
    by_pitch = {}
    for t, d, m, v in sorted(notes):
        lst = by_pitch.setdefault(int(m), [])
        if lst and lst[-1][0] + lst[-1][1] > t - 0.002:         # same pitch still sounding: end it first
            lst[-1][1] = max(0.01, t - 0.002 - lst[-1][0])
        lst.append([max(0.0, t), max(0.01, d), v])
    ev = [(0, 0, bytes([0xC0 | ch, prog])), (0, 0, bytes([0xB0 | ch, 10, pan])), (0, 0, bytes([0xB0 | ch, 7, 100]))]
    for m, lst in by_pitch.items():
        for t, d, v in lst:
            ev.append((int(round(t * TPS)), 2, bytes([0x90 | ch, m, v])))
            ev.append((max(int(round(t * TPS)) + 1, int(round((t + d) * TPS))), 1, bytes([0x80 | ch, m, 0])))
    end = max(int(round(length_s * TPS)), max((e[0] for e in ev), default=0) + 1)
    ev.append((end, 3, bytes([0xB0 | ch, 11, 127])))            # holds the file open for the ring-out
    body = bytearray(_varlen(0) + b"\xff\x51\x03" + (500000).to_bytes(3, "big"))
    last = 0
    for tick, _, msg in sorted(ev, key=lambda e: (e[0], e[1])):
        body += _varlen(tick - last) + msg
        last = tick
    body += _varlen(0) + b"\xff\x2f\x00"
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def play(notes, prog, n, drums=False, pan=64):
    """render notes to stereo (2, n) samples"""
    out = np.zeros((2, n))
    if not notes:
        return out
    with tempfile.TemporaryDirectory() as tmp:
        mid, wav = os.path.join(tmp, "a.mid"), os.path.join(tmp, "a.wav")
        with open(mid, "wb") as f:
            f.write(midi_bytes(notes, prog, n / SR, drums, pan))
        r = subprocess.run(["fluidsynth", "-ni", "-q", "-R", "0", "-C", "0", "-g", "0.5", "-r", str(SR), "-O", "s24", "-T", "wav",
                            "-F", wav, bank(), mid], capture_output=True, text=True, timeout=600)
        if r.returncode or not os.path.exists(wav):
            raise SystemExit(f"fluidsynth failed: {r.stderr[-400:]}")
        x, sr = read_wav(wav)
    assert sr == SR, sr
    m = min(n, x.shape[1])
    out[:, :m] = x[:2, :m]
    return out


# ------------------------------------------------------------------ score -> notes, one function per layer type of music.py
def _pad(M, sec, spec, bars):
    out = []
    vo = M.chord_voicings(sec)
    for k in bars:
        if k % sec["bpc"]:
            continue
        v = _vel(spec.get("vel", .35) * M.bar_vel(sec, k))
        for m in vo[(k // sec["bpc"]) % len(vo)]:
            out.append((k * sec["bar"], sec["bar"] * sec["bpc"] * 0.98, m + 12 * spec.get("oct", 0), v))
    return out, program(spec.get("inst", "warm"))


def _bass(M, sec, spec, bars):
    out, q = [], sec["q"]
    for k in bars:
        ch = M.chord_at(sec, k)
        nxt = M.chord_at(sec, k + sec["bpc"] if (k + 1) % sec["bpc"] == 0 else k)
        root = M.bass_root(ch)
        for beat, ln, which, vel in M.BASS_PATTERNS[spec.get("pattern", "root5")]:
            if beat >= sec["bpb"]:
                continue
            m = {"r": root, "3": root + ch["tones"][1], "5": root + 7, "o": root + 12, "a": M.bass_root(nxt) - 1}[which]
            out.append((k * sec["bar"] + beat * q, ln * q * 0.92, m, _vel(vel * spec.get("vel", .7) * M.bar_vel(sec, k))))
    return out, program(spec.get("inst", "upright") if spec.get("inst") != "pluck" else "upright")


def _perc(M, sec, spec, bars, r):
    out = []
    steps, sq = 4 * sec["bpb"], sec["q"] / 4
    for k in bars:
        v0 = spec.get("vel", .6) * M.bar_vel(sec, k)
        for inst, lst in M.PATTERNS[spec.get("pattern", "soft8")].items():
            for step, vel in lst:
                if step < steps:
                    out.append((k * sec["bar"] + step * sq + float(r.uniform(0, .006)), 0.2, DRUM[inst], _vel(vel * v0 * float(r.uniform(.92, 1.06)))))
        cym = int(spec.get("cym", 0))
        if cym and k % cym == 0 and k > 0:
            out.append((k * sec["bar"], 1.5, DRUM["crash"], _vel(0.45 * v0)))
    return out, 0


def _melody(M, sec, spec, bars):
    out, q = [], sec["q"]
    inst = spec.get("inst", "glock")
    for k, beat, ln, m, vel in M.melody_plan(sec, spec):
        if k in bars:
            out.append((k * sec["bar"] + beat * q, ln * q * 0.95, m, _vel(vel * spec.get("vel", .6) * M.bar_vel(sec, k))))
    return out, program(inst)


def _arp(M, sec, spec, bars):
    out, q = [], sec["q"]
    rate, shape = int(spec.get("rate", 2)), spec.get("shape", "up")
    vo = M.chord_voicings(sec)
    for k in bars:
        notes = [m + 12 * spec.get("oct", 1) for m in vo[(k // sec["bpc"]) % len(vo)]]
        up = notes + [notes[0] + 12]
        seq = {"up": up, "down": up[::-1], "updown": up + up[-2:0:-1], "alberti": [notes[0], notes[-1], notes[1], notes[-1]]}[shape]
        for j in range(sec["bpb"] * rate):
            v = spec.get("vel", .35) * M.bar_vel(sec, k) * (1.0 if j % rate == 0 else .75)
            out.append((k * sec["bar"] + j * q / rate, q / rate * 0.9, seq[j % len(seq)], _vel(v)))
    return out, program(spec.get("inst", "harp"))


def _strum(M, sec, spec, bars, r):
    """ukulele / guitar strumming: down strokes low -> high, up strokes high -> low and softer"""
    out, q = [], sec["q"]
    pat = M.STRUMS[spec.get("pattern", "island")]
    vo = M.chord_voicings(sec)
    for k in bars:
        notes = vo[(k // sec["bpc"]) % len(vo)]
        notes = notes + [notes[0] + 12]
        for i, (beat, way, vel) in enumerate(pat):
            if beat >= sec["bpb"]:
                continue
            nxt = pat[i + 1][0] if i + 1 < len(pat) else sec["bpb"]
            t = k * sec["bar"] + beat * q
            for j, m in enumerate(notes if way == "D" else notes[::-1][:3]):
                v = vel * spec.get("vel", .5) * M.bar_vel(sec, k) * float(r.uniform(.9, 1.05))
                out.append((t + j * 0.012, max(0.08, (min(nxt, sec["bpb"]) - beat) * q * 0.9 - j * 0.012), m + 12 * spec.get("oct", 0), _vel(v)))
    return out, program(spec.get("inst", "ukulele"))


def _pulse(M, sec, spec, bars):
    out, q, rate = [], sec["q"], int(spec.get("rate", 2))
    for k in bars:
        ch = M.chord_at(sec, k)
        for j in range(sec["bpb"] * rate):
            v = spec.get("vel", .35) * M.bar_vel(sec, k) * (1.0 if j % 2 == 0 else .7)
            out.append((k * sec["bar"] + j * q / rate, q / rate * 0.5, 48 + ch["root"] + (7 if j % 4 == 3 else 0), _vel(v)))
    return out, program(spec.get("inst", "pizz"))


def _brass(M, sec, spec, bars):
    out, q = [], sec["q"]
    vo = M.chord_voicings(sec)
    long_ = spec.get("pattern", "hits") == "long"
    for k in bars:
        notes = vo[(k // sec["bpc"]) % len(vo)]
        v = _vel(spec.get("vel", .55) * M.bar_vel(sec, k))
        if long_:
            if k % 2 == 0:
                out += [(k * sec["bar"], sec["bar"] * 1.9, m, v) for m in notes]
        else:
            for beat in (1.5, 3.5) if sec["bpb"] == 4 else (1.5,):
                out += [(k * sec["bar"] + beat * q, 0.4 * q, m, v) for m in notes]
    return out, program(spec.get("inst", "brass"))


def _fill(M, sec, spec, bars):
    """lead-in to the next section: a quick run up the scale that lands on its first downbeat"""
    dur, q = sec["t1"] - sec["t0"], sec["q"]
    run = M.scale_notes(sec, 72, 96)
    steps = int(spec.get("steps", 6))
    start = run.index(M.nearest(run, 74))
    out = []
    for j in range(steps):
        t = dur - (steps - j) * q / 4
        v = spec.get("vel", .55) * (0.6 + 0.4 * j / max(1, steps - 1))
        out.append((t, q / 4, run[start + j], _vel(v)))
    return out, program(spec.get("inst", "xylophone"))


def _drone(M, sec, spec, bars):
    root = 36 + sec["key_pc"]
    v = _vel(spec.get("vel", .5) * (0.6 + 0.4 * sec["intensity"]))
    dur = sec["t1"] - sec["t0"]
    return [(0.0, dur, root, v), (0.0, dur, root + 7, v)], program(spec.get("inst", "warm"))


def render_layer(M, sec, lname, spec, bars, n, stop):
    """one layer of one section -> (2, n); notes at or after `stop` seconds (section time) are left out"""
    r = rng(sec["seed"] * 100003 + sum(map(ord, lname)) * 131)
    if lname == "perc":
        notes, prog = _perc(M, sec, spec, bars, r)
    elif lname == "strum":
        notes, prog = _strum(M, sec, spec, bars, r)
    else:
        fn = {"pad": _pad, "bass": _bass, "melody": _melody, "arp": _arp, "pulse": _pulse, "brass": _brass, "fill": _fill, "drone": _drone}[lname]
        notes, prog = fn(M, sec, spec, set(bars) if lname == "melody" else bars)
    notes = [(t, min(d, max(0.05, stop - t + 0.08)), m, v) for t, d, m, v in notes if t < stop - 0.04]
    return play(notes, prog, n, drums=(lname == "perc"), pan=PAN.get(lname, 64))


def ending(ch_notes, root_low, resolve, n):
    """final 'ta-da': strings + upright bass + glockenspiel (+ a soft crash when resolving)"""
    buf = play([(0.0, 2.2, m, 88) for m in ch_notes + [ch_notes[0] + 12]], GM["strings"], n)
    buf += play([(0.0, 1.6, root_low, 104), (0.0, 1.6, root_low + 12, 90)], GM["upright"], n)
    if resolve:
        buf += play([(0.0, 1.4, ch_notes[0] + 24, 92), (0.09, 1.4, ch_notes[-1] + 12, 84), (0.18, 1.4, ch_notes[0] + 36, 96)], GM["glock"], n, pan=78)
        buf += play([(0.0, 2.0, DRUM["crash"], 62), (0.0, 0.3, DRUM["kick"], 100)], 0, n, drums=True)
    return buf
