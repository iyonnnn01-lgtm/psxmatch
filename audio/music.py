# Mood-driven original score. Two players for the same score: "soundfont" (sfont.py: FluidSynth + FluidR3 GM, MIT; recorded instruments,
# used when installed) and "synth" (instruments.py + voices.py: pure maths). score.json "engine": "auto" (default) | "soundfont" | "synth".
# The score follows the STORY: audio/score.json lists sections (time range + mood); each mood is a recipe for harmony, tempo, instruments and rhythm,
# and every key of it can be overridden per section. No score.json: sections are derived from the shots' light (day / golden / night).
#
#   {"sections": [
#       {"t0": 0.0,  "t1": 14.15, "mood": "heroic",  "key": "A", "mode": "minor", "bpm": 104, "intensity": 0.8, "end": "cut", "name": "march"},
#       {"t0": 14.15, "t1": 19.7, "mood": "dread",   "key": "A", "intensity": 0.6, "arc": "build"} ],
#    "ending": "hang", "ending_t": 19.0, "dips": [{"t0": 8.0, "t1": 8.6, "db": -4}]}
#
# Section keys: mood, t0, t1, name, key (C..B, #/b), mode (major minor dorian phrygian lydian mixolydian harmonic_minor), bpm, prog (roman numerals "i","VI","V7" or
# chord names "Am","F","E7"), bars_per_chord, beats (3 or 4 per bar), intensity 0..1, arc flat|build|fade, level (LU under the voice), end ring|cut,
# layers_off [..], layers {layer: {overrides}}, seed, theme (same number = same hook).   Moods: python3 audio/music.py --moods
# Public contract used by mix.py: SECTIONS, LEVELS, DIPS, ENDING, render_all(), describe().
import json
import os
import re
import sys
import numpy as np
from dsp import ns, rng, pan, place, fades, dbg, make_ir, convolve_st, integrated, hp
import instruments as I
import voices as V
import sfxlib
import timeline as T
import parallel as P
import sfont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
N = ns(T.DUR)
TAIL = 1.6          # seconds a section may ring past its end

# ------------------------------------------------------------------ theory
MODES = {"major": [0, 2, 4, 5, 7, 9, 11], "minor": [0, 2, 3, 5, 7, 8, 10], "dorian": [0, 2, 3, 5, 7, 9, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10],
         "lydian": [0, 2, 4, 6, 7, 9, 11], "mixolydian": [0, 2, 4, 5, 7, 9, 10], "harmonic_minor": [0, 2, 3, 5, 7, 8, 11]}
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ROMAN = {"I": 0, "II": 2, "III": 4, "IV": 5, "V": 7, "VI": 9, "VII": 11}
QUAL = {"": [0, 4, 7], "m": [0, 3, 7], "dim": [0, 3, 6], "aug": [0, 4, 8], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11],
        "sus2": [0, 2, 7], "sus4": [0, 5, 7], "5": [0, 7], "add9": [0, 4, 7, 14]}


def pc_of(name):
    m = re.fullmatch(r"([A-G])([#b]?)", name.strip())
    if not m:
        raise SystemExit(f"score: bad key '{name}' (use C, F#, Bb ...)")
    return (PC[m.group(1)] + {"#": 1, "b": -1, "": 0}[m.group(2)]) % 12


def parse_chord(tok, key_pc):
    """roman numeral ('i', 'VI', 'V7', 'bVII', 'iv', 'IIIdim') relative to the key, or a chord name ('Am', 'F', 'E7', 'Bbmaj7')"""
    s = str(tok).strip()
    m = re.fullmatch(r"([b#]?)(VII|VI|IV|V|III|II|I|vii|vi|iv|v|iii|ii|i)(dim|aug|sus4|sus2|maj7|m7|7)?", s)
    if m:
        acc, num, ext = m.groups()
        root = (key_pc + ROMAN[num.upper()] + {"b": -1, "#": 1, "": 0}[acc]) % 12
        minor = num.islower()
        q = {None: "m" if minor else "", "dim": "dim", "aug": "aug", "sus4": "sus4", "sus2": "sus2", "maj7": "maj7", "m7": "m7", "7": "m7" if minor else "7"}[ext]
        return dict(name=s, root=root, tones=QUAL[q])
    m = re.fullmatch(r"([A-G][#b]?)(m7|maj7|m|dim|aug|sus2|sus4|add9|7|5)?", s)
    if m:
        return dict(name=s, root=pc_of(m.group(1)), tones=QUAL[m.group(2) or ""])
    raise SystemExit(f"score: cannot read chord '{tok}' (roman 'i VI V7' or name 'Am F E7')")


def voicing(ch, prev=None, lo_range=(52, 62)):
    """closed voicing of the chord near the middle register, with smooth voice leading from `prev`"""
    best, bs = None, 1e9
    for lo in range(lo_range[0], lo_range[1] + 1):
        notes = []
        for iv in ch["tones"]:
            pc = (ch["root"] + iv) % 12
            m = lo + ((pc - lo) % 12)
            notes.append(m)
        notes = sorted(notes)
        cost = 0 if prev is None else sum(abs(a - b) for a, b in zip(notes, prev)) + abs(len(notes) - len(prev)) * 3
        cost += abs(np.mean(notes) - 62) * 0.3
        if cost < bs:
            best, bs = notes, cost
    return best


def bass_root(ch, drop=0):
    return 36 + ch["root"] - 12 * drop


# ------------------------------------------------------------------ moods
# layer keys: inst, vel, min (lowest intensity at which the layer plays), trim (dB), plus the layer's own parameters (see gen_* below)
MOODS = {
    "cheerful": dict(mode="major", bpm=108, prog=["I", "V", "vi", "IV"], level=-10.0, help="bright, light, bouncy: plucked bass, brush shuffle, glockenspiel hook",
                     layers=dict(pad=dict(inst="warm", vel=.34, min=.3), bass=dict(inst="pluck", pattern="root5", vel=.7), perc=dict(pattern="shuffle", vel=.55),
                                 melody=dict(inst="glock", style="hook", oct=1, vel=.6, start_bar=1), arp=dict(inst="marimba", rate=2, shape="updown", vel=.3, min=.65))),
    "warm": dict(mode="major", bpm=84, prog=["I", "vi", "IV", "V"], sevenths=True, level=-11.0, ending="resolve", help="golden hour, nostalgic, kind: music box, soft strings, gentle pulse",
                 layers=dict(pad=dict(inst="strings", vel=.4, att=.7), bass=dict(inst="pluck", pattern="root5", vel=.55),
                             perc=dict(pattern="brush_slow", vel=.4, min=.5), melody=dict(inst="musicbox", style="lullaby", oct=1, vel=.55, start_bar=1),
                             arp=dict(inst="harp", rate=2, shape="up", vel=.3, min=.3))),
    "calm": dict(mode="lydian", bpm=68, prog=["I", "II", "I", "V"], level=-13.0, help="peaceful, open, slow: harp arpeggios, long pads, sparse bells",
                 layers=dict(pad=dict(inst="choir", vel=.4, att=1.0, rel=1.2), bass=dict(inst="sub", pattern="whole", vel=.5),
                             arp=dict(inst="harp", rate=1, shape="updown", vel=.38), melody=dict(inst="vibes", style="sparse", oct=1, vel=.45, start_bar=2))),
    "wonder": dict(mode="lydian", bpm=84, prog=["I", "II", "vi", "IV"], level=-11.0, help="curiosity and discovery: glittering mallets, rising strings, soft pulse",
                   layers=dict(pad=dict(inst="strings", vel=.4, att=.8), bass=dict(inst="sub", pattern="root5", vel=.5), perc=dict(pattern="soft8", vel=.35, min=.5),
                               melody=dict(inst="glock", style="arch", oct=1, vel=.55, start_bar=1), arp=dict(inst="harp", rate=2, shape="up", vel=.35))),
    "explainer": dict(mode="major", bpm=104, prog=["I", "V", "vi", "IV"], level=-12.0, help="neutral, modern, unobtrusive: marimba pulse, soft pad, light beat",
                      layers=dict(pad=dict(inst="warm", vel=.3), bass=dict(inst="pluck", pattern="syncop", vel=.55), perc=dict(pattern="soft8", vel=.4),
                                  arp=dict(inst="marimba", rate=2, shape="alberti", vel=.38), melody=dict(inst="keys", style="sparse", oct=1, vel=.4, start_bar=2, min=.4))),
    "comedy": dict(mode="major", bpm=120, prog=["I", "vi", "ii", "V7"], level=-10.0, help="silly, light-footed: pizzicato oom-pah bass, woodblock, quirky staccato tune",
                   layers=dict(bass=dict(inst="pluck", pattern="oompah", vel=.7), perc=dict(pattern="comedy", vel=.5),
                               melody=dict(inst="marimba", style="quirky", oct=1, vel=.65, start_bar=0), pulse=dict(inst="stac", rate=1, vel=.35, min=.5))),
    "heroic": dict(mode="minor", bpm=104, prog=["i", "VI", "VII", "V"], level=-9.0, help="brave march: horns, snare and kick march, tuba bass, strings",
                   layers=dict(pad=dict(inst="strings", vel=.35), bass=dict(inst="tuba", pattern="root5", vel=.8), perc=dict(pattern="march", vel=.7, cym=4),
                               brass=dict(pattern="hits", vel=.55), melody=dict(inst="horn", style="fanfare", oct=0, vel=.7, start_bar=1))),
    "epic": dict(mode="minor", bpm=92, prog=["i", "VI", "III", "VII"], level=-9.5, help="large and cinematic: low strings, taiko, brass swells, rising choir",
                 layers=dict(pad=dict(inst="choir", vel=.45, att=.9), bass=dict(inst="sub", pattern="whole", vel=.7), perc=dict(pattern="taiko", vel=.8, cym=4),
                             brass=dict(pattern="long", vel=.5, min=.5), pulse=dict(inst="stac", rate=2, vel=.35, min=.6), melody=dict(inst="horn", style="fanfare", oct=0, vel=.6, start_bar=2))),
    "triumph": dict(mode="major", bpm=116, prog=["I", "IV", "V", "I"], level=-9.0, help="victory and celebration: fanfare brass, driving beat, bright mallets",
                    layers=dict(pad=dict(inst="strings", vel=.35), bass=dict(inst="tuba", pattern="oompah", vel=.75), perc=dict(pattern="triumph", vel=.7, cym=2),
                                brass=dict(pattern="hits", vel=.6), melody=dict(inst="horn", style="fanfare", oct=0, vel=.7, start_bar=0))),
    "tense": dict(mode="minor", bpm=92, prog=["i", "i", "bVI", "V"], level=-12.5, ending="hang", help="suspense: low pulse, tremolo strings, clock ticks, sparse hits",
                  layers=dict(pad=dict(inst="tremolo", vel=.35, att=.8), bass=dict(inst="sub", pattern="pulse8", vel=.55), perc=dict(pattern="tick", vel=.5),
                              pulse=dict(inst="stac", rate=2, vel=.3, min=.5), drone=dict(vel=.45, dis=.15))),
    "dread": dict(mode="phrygian", bpm=60, prog=["i", "i", "bII", "i"], level=-13.5, ending="hang", help="danger, horror, something is wrong: low drone, dissonant strings, heartbeat",
                  layers=dict(drone=dict(vel=.6, dis=.6), pad=dict(inst="tremolo", vel=.3, att=1.2, rate=9.0), perc=dict(pattern="heartbeat", vel=.55))),
    "mystery": dict(mode="dorian", bpm=76, prog=["i", "IV", "i", "bVII"], level=-12.0, ending="hang", help="curious and unknown: vibraphone, soft pad, pizzicato, wide gaps",
                    layers=dict(pad=dict(inst="choir", vel=.3, att=1.0), bass=dict(inst="pluck", pattern="whole", vel=.5), arp=dict(inst="vibes", rate=1, shape="updown", vel=.4),
                                melody=dict(inst="musicbox", style="sparse", oct=1, vel=.5, start_bar=1), perc=dict(pattern="tick", vel=.25, min=.7))),
    "sad": dict(mode="minor", bpm=64, prog=["i", "VI", "III", "VII"], level=-12.0, ending="resolve", help="loss and regret: slow piano-like keys, long strings, a lonely tune",
                layers=dict(pad=dict(inst="strings", vel=.42, att=1.0, rel=1.2), bass=dict(inst="sub", pattern="whole", vel=.5),
                            arp=dict(inst="keys", rate=1, shape="up", vel=.38), melody=dict(inst="flute", style="mournful", oct=1, vel=.55, start_bar=1))),
    "chase": dict(mode="minor", bpm=148, prog=["i", "VI", "VII", "i"], level=-9.5, help="urgent action: driving eighths, staccato strings, hard beat",
                  layers=dict(bass=dict(inst="pluck", pattern="pulse8", vel=.8), perc=dict(pattern="driving", vel=.75, cym=4), pulse=dict(inst="stac", rate=2, vel=.45),
                              pad=dict(inst="tremolo", vel=.3), brass=dict(pattern="hits", vel=.5, min=.7))),
    "waltz": dict(mode="major", bpm=96, beats=3, prog=["I", "V", "vi", "IV"], level=-11.0, help="old-world, charming (3/4): oom-pah-pah bass, strings, music box",
                  layers=dict(bass=dict(inst="pluck", pattern="waltz", vel=.65), pad=dict(inst="strings", vel=.32), perc=dict(pattern="waltz", vel=.4),
                              melody=dict(inst="musicbox", style="lullaby", oct=1, vel=.55, start_bar=1))),
    # child-friendly explainer set: one shared hook (style "theme"), so give every section the same key and bpm
    "curious": dict(mode="major", bpm=112, prog=["I", "IV", "I", "V"], level=-11.0, help="kids explainer, the question: pizzicato, clarinet hook, woodblock",
                    layers=dict(bass=dict(inst="upright", trim=-4.0, pattern="root5", vel=.6), pulse=dict(inst="pizz", rate=2, vel=.34),
                                perc=dict(pattern="curious", vel=.55), melody=dict(inst="clarinet", trim=2.5, style="theme", oct=1, vel=.62, start_bar=0),
                                fill=dict(inst="xylophone"))),
    "playful": dict(mode="major", bpm=112, prog=["I", "IV", "V", "I"], level=-10.0, help="kids explainer, work and play: ukulele, xylophone hook, hand claps",
                    layers=dict(bass=dict(inst="upright", trim=-4.0, pattern="root5", vel=.7), strum=dict(inst="ukulele", pattern="island", vel=.5),
                                perc=dict(pattern="kids", vel=.6), melody=dict(inst="xylophone", trim=2.5, style="theme", oct=1, vel=.6, start_bar=0),
                                fill=dict(inst="glock"))),
    "puzzle": dict(mode="minor", bpm=112, prog=["i", "iv", "i", "V"], level=-11.5, help="kids explainer, the problem: low bassoon, pizzicato, ticking",
                   layers=dict(bass=dict(inst="tuba", trim=-4.0, pattern="oompah", vel=.6), pulse=dict(inst="pizz", rate=1, vel=.3),
                               perc=dict(pattern="tick", vel=.55), melody=dict(inst="bassoon", trim=2.5, style="theme", oct=0, vel=.62, start_bar=0),
                               fill=dict(inst="marimba"))),
    "discover": dict(mode="major", bpm=112, prog=["I", "V", "IV", "V"], level=-10.5, help="kids explainer, the clever idea: glockenspiel hook, harp, ukulele",
                     layers=dict(bass=dict(inst="upright", trim=-4.0, pattern="syncop", vel=.6), strum=dict(inst="ukulele", pattern="light", vel=.42),
                                 arp=dict(inst="harp", rate=2, shape="up", vel=.34), perc=dict(pattern="soft8", vel=.45),
                                 melody=dict(inst="glock", trim=2.5, style="theme", oct=1, vel=.6, start_bar=0), fill=dict(inst="xylophone"))),
    "celebrate": dict(mode="major", bpm=112, prog=["I", "IV", "V", "I"], level=-9.0, help="kids explainer, done!: trumpet hook, ukulele, claps, brass hits",
                      layers=dict(bass=dict(inst="upright", trim=-4.0, pattern="oompah", vel=.75), strum=dict(inst="ukulele", pattern="island", vel=.55),
                                  perc=dict(pattern="kids_full", vel=.65, cym=2), melody=dict(inst="trumpet", trim=2.5, style="theme", oct=0, vel=.62, start_bar=0),
                                  arp=dict(inst="glock", rate=2, shape="updown", vel=.25), brass=dict(pattern="hits", vel=.4), pad=dict(inst="strings", vel=.3))),
    "silence": dict(mode="minor", bpm=60, prog=["i"], level=-30.0, ending="none", help="no music", layers={}),
}
DEFAULT_LAYER_MIN = 0.0
TARGET = {"pad": -4.0, "bass": -2.5, "perc": -9.0, "melody": -5.0, "arp": -7.0, "drone": -4.0, "pulse": -6.0, "brass": -4.5, "strum": -6.5, "fill": -7.5, "ending": -3.0}
SEND = {"pad": .28, "bass": .08, "perc": .10, "melody": .24, "arp": .22, "drone": .30, "pulse": .12, "brass": .20, "strum": .14, "fill": .22, "ending": .25}
STRUMS = {  # (beat, D down / U up, velocity)
    "island": [(0, "D", 1.0), (1, "D", .8), (1.5, "U", .6), (2.5, "U", .65), (3, "D", .85), (3.5, "U", .6)],
    "light": [(0, "D", .9), (2, "D", .7), (3.5, "U", .5)],
}
STYLES = {  # melody motifs: (beat, length in beats, kind c = chord tone index 0 root 1 third 2 fifth 3 octave | s = scale steps from the previous note, value)
    "theme": [  # a fixed 4-bar hook (call, answer, call, landing), played in order and without rest bars
        [(0, .5, "c", 0), (.5, .5, "c", 1), (1, 1, "c", 2), (2, .5, "c", 2), (2.5, .5, "s", 1), (3, 1, "s", -1)],
        [(0, .5, "c", 1), (.5, .5, "c", 1), (1, 1, "c", 2), (2, 1.5, "c", 1)],
        [(0, .5, "c", 0), (.5, .5, "c", 1), (1, 1, "c", 2), (2, .5, "c", 2), (2.5, .5, "s", 1), (3, 1, "s", 1)],
        [(0, 1, "c", 2), (1, .5, "s", -1), (1.5, .5, "s", -1), (2, 2, "c", 0)]],
    "hook": [[(0, 1.5, "c", 0), (1.5, .5, "s", 1), (2, 1, "c", 2), (3, 1, "s", -1)], [(0, .5, "c", 1), (.5, .5, "s", 1), (1, 1, "c", 2), (2, 2, "c", 3)],
             [(.5, .5, "c", 0), (1, .5, "c", 1), (1.5, .5, "c", 2), (2, 1.5, "s", 1), (3.5, .5, "s", -1)]],
    "lullaby": [[(0, 1, "c", 2), (1, 1, "s", -1), (2, 2, "c", 1)], [(0, 2, "c", 1), (2, 1, "s", 1), (3, 1, "s", -1)], [(0, 1, "c", 0), (1, 1, "c", 1), (2, 2, "c", 2)]],
    "sparse": [[(0, 2, "c", 1), (2.5, 1.5, "s", -1)], [(1, 1, "c", 2), (3, 1, "s", 1)], [(0, 1.5, "c", 0), (2, 2, "c", 2)]],
    "arch": [[(0, 1, "c", 0), (1, 1, "s", 1), (2, 1, "s", 1), (3, 1, "s", -2)], [(0, 1, "c", 2), (1, 1, "s", 1), (2, 2, "s", 1)], [(0, 2, "c", 1), (2, 1, "s", 1), (3, 1, "s", 1)]],
    "fanfare": [[(0, .5, "c", 0), (.5, .5, "c", 0), (1, 1, "c", 2), (2, 2, "c", 3)], [(0, 1, "c", 0), (1, .5, "c", 2), (1.5, .5, "c", 3), (2, 2, "c", 2)],
                [(0, .5, "c", 2), (.5, .5, "c", 2), (1, 1, "c", 3), (2, 1, "s", -1), (3, 1, "c", 2)]],
    "mournful": [[(0, 3, "c", 1), (3, 1, "s", -1)], [(0, 2, "c", 2), (2, 2, "s", -2)], [(0, 1, "c", 2), (1, 3, "s", -1)]],
    "quirky": [[(0, .5, "c", 0), (1, .5, "s", 2), (1.5, .5, "s", -1), (2, .5, "c", 2), (3, .5, "s", 1)], [(0, .5, "c", 2), (.5, .5, "s", -1), (1, .5, "s", -1), (2.5, .5, "c", 0), (3, 1, "c", 1)]],
}
PATTERNS = {  # 16th-note steps of a 4/4 bar (12 for 3/4): instrument -> [(step, velocity)]
    "march": {"kick": [(0, 1), (8, .9)], "snare": [(4, 1), (12, 1), (14, .45)], "hat": [(2, .3), (6, .3), (10, .3), (14, .3)]},
    "shuffle": {"brush": [(0, .55), (4, .55), (8, .55), (12, .55)], "swish": [(2, .3), (6, .3), (10, .3), (14, .3)], "kick": [(0, .5), (8, .4)]},
    "brush_slow": {"brush": [(0, .4), (8, .3)], "swish": [(4, .3), (12, .3)]},
    "soft8": {"kick": [(0, .6), (8, .5)], "hat": [(i, .3 if i % 4 else .45) for i in range(0, 16, 2)], "clap": [(12, .3)]},
    "driving": {"kick": [(0, 1), (3, .6), (8, .9), (10, .7)], "snare": [(4, 1), (12, 1)], "hat": [(i, .3) for i in range(0, 16, 2)], "tom": [(14, .5), (15, .5)]},
    "taiko": {"taiko": [(0, 1), (8, .8), (11, .5)]},
    "triumph": {"kick": [(0, 1), (8, .9)], "snare": [(4, 1), (12, 1), (13, .6), (14, .7), (15, .8)], "hat": [(2, .4), (6, .4), (10, .4), (14, .4)]},
    "heartbeat": {"heart": [(0, 1)]},
    "tick": {"tick": [(0, .6), (4, .4), (8, .6), (12, .4)]},
    "comedy": {"wood": [(0, .8), (6, .5), (8, .8), (12, .6)], "shaker": [(2, .3), (10, .3)]},
    "waltz": {"kick": [(0, .8)], "hat": [(4, .45), (8, .45)]},
    "curious": {"wood": [(0, .6), (6, .4), (8, .6)], "shaker": [(4, .25), (12, .25)]},
    "kids": {"kick": [(0, .8), (8, .7)], "clap": [(4, .6), (12, .6)], "shaker": [(i, .22 if i % 4 else .34) for i in range(0, 16, 2)]},
    "kids_full": {"kick": [(0, .9), (6, .5), (8, .85)], "clap": [(4, .75), (12, .75)], "tamb": [(i, .3 if i % 4 else .45) for i in range(0, 16, 2)]},
}
BASS_PATTERNS = {  # (beat, length, which, vel); which: r root, 5 fifth, 3 third, o octave, a chromatic approach to the next root
    "root5": [(0, 1.8, "r", 1), (2, 1.8, "5", .8)],
    "walk": [(0, 1, "r", 1), (1, 1, "3", .7), (2, 1, "5", .8), (3, 1, "a", .7)],
    "pulse8": [(i * .5, .45, "r" if i % 4 else "r", 1 if i % 4 == 0 else .65) for i in range(8)],
    "whole": [(0, 3.9, "r", 1)],
    "oompah": [(0, .9, "r", 1), (1, .4, "5", .6), (2, .9, "5", .9), (3, .4, "5", .6)],
    "syncop": [(0, .75, "r", 1), (1.5, .5, "r", .7), (2.5, .5, "5", .8), (3.5, .5, "r", .6)],
    "waltz": [(0, .9, "r", 1), (1, .4, "5", .55), (2, .4, "5", .55)],
}


# ------------------------------------------------------------------ plan
def _load_score():
    p = os.environ.get("AUDIO_SCORE") or os.path.join(HERE, "score.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return None


def default_plan():
    """no score.json: one section per run of shots with the same light"""
    look = {"day": "cheerful", "golden": "warm", "night": "mystery"}
    secs = []
    for i in sorted(T.SHOTS):
        a, b = T.shot_t(i)
        mood = look.get(T.SHOTS[i][2], "explainer")
        if secs and secs[-1]["mood"] == mood:
            secs[-1]["t1"] = b
        else:
            secs.append(dict(t0=a, t1=b, mood=mood))
    return dict(sections=secs, default=True)


def resolve(plan):
    secs = []
    seen = {}
    for idx, s in enumerate(plan["sections"]):
        mood = s.get("mood", "explainer")
        if mood not in MOODS:
            raise SystemExit(f"score: unknown mood '{mood}'. Moods: {', '.join(MOODS)}")
        base = MOODS[mood]
        sec = {k: v for k, v in base.items() if k != "layers"}
        layers = {k: dict(v) for k, v in base["layers"].items()}
        for k, v in s.get("layers", {}).items():
            layers.setdefault(k, {}).update(v)
        for k in s.get("layers_off", []):
            layers.pop(k, None)
        sec.update({k: v for k, v in s.items() if k not in ("layers", "layers_off")})
        t0, t1 = float(sec["t0"]), min(float(sec["t1"]), T.DUR)
        if t1 <= t0:
            raise SystemExit(f"score: section {idx} has t1 <= t0")
        name = sec.get("name") or mood
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name = f"{name} ({seen[name]})"
        bpb = int(sec.get("beats", 4))
        key_pc = pc_of(sec.get("key", "C"))
        q = 60.0 / float(sec["bpm"])
        bar = bpb * q
        bpc = int(sec.get("bars_per_chord", 1))
        chords = [parse_chord(c, key_pc) for c in sec["prog"]]
        if sec.get("sevenths"):
            for c in chords:
                if len(c["tones"]) == 3 and c["tones"][1:] in ([4, 7], [3, 7]):
                    c["tones"] = c["tones"] + [10 if c["tones"][1] == 3 else 11]
        sec.update(idx=idx, name=name, t0=t0, t1=t1, bpb=bpb, key_pc=key_pc, q=q, bar=bar, bpc=bpc, chords=chords, layers=layers,
                   scale=MODES[sec.get("mode", "major")], nbars=max(1, int(np.ceil((t1 - t0 - 0.05) / bar))),
                   intensity=float(sec.get("intensity", 0.6)), arc=sec.get("arc", "flat"), end=sec.get("end", "ring"), seed=int(sec.get("seed", 1000 + idx)),
                   level=float(sec.get("level", base["level"])))
        secs.append(sec)
    return secs


_plan = _load_score() or default_plan()
SECS = resolve(_plan)
SECTIONS = [(s["name"], s["t0"], s["t1"]) for s in SECS]
LEVELS = {s["name"]: s["level"] for s in SECS}
DIPS = [(d["t0"], d["t1"], d["db"]) for d in _plan.get("dips", [])]
ENDING = _plan.get("ending")
ENDING_T = float(_plan.get("ending_t", T.DUR - 0.9))
if SECS and SECS[-1]["t1"] < T.DUR - 0.5 and not _plan.get("default"):
    P.log(f"score: the last section ends at {SECS[-1]['t1']:.2f} s but the picture runs to {T.DUR:.2f} s (silence after it; add a section to cover it)")


# ------------------------------------------------------------------ note helpers
def bar_vel(sec, k):
    u = k / max(1, sec["nbars"] - 1)
    a = {"flat": 1.0, "build": 0.6 + 0.4 * u, "fade": 1.0 - 0.5 * u}[sec["arc"]]
    return a * (0.6 + 0.4 * sec["intensity"])


def chord_at(sec, k):
    return sec["chords"][(k // sec["bpc"]) % len(sec["chords"])]


def chord_voicings(sec):
    out, prev = [], None
    for c in sec["chords"]:
        v = voicing(c, prev)
        out.append(v)
        prev = v
    return out


def scale_notes(sec, lo, hi):
    return [m for m in range(lo, hi + 1) if (m - sec["key_pc"]) % 12 in sec["scale"]]


def nearest(pool, x):
    return min(pool, key=lambda m: abs(m - x))


def melody_plan(sec, spec):
    """deterministic note list [(bar, beat, len_beats, midi, vel)] for the whole section"""
    r = rng(int(sec.get("theme", sec["seed"])) * 7 + 3)
    style = STYLES[spec.get("style", "hook")]
    center = 72 + 12 * (spec.get("oct", 1) - 1) + 0
    pool = scale_notes(sec, center - 10, center + 14)
    m1, m2 = style[int(r.integers(len(style)))], style[int(r.integers(len(style)))]
    every = int(spec.get("every", 1))
    start = int(spec.get("start_bar", 1))
    notes = []
    for k in range(start, sec["nbars"]):
        if (k - start) % every:
            continue
        phrase = (k - start) // every % 4
        if spec.get("style") == "theme":
            motif = style[phrase]
        elif phrase == 3:
            continue                        # rest bar: phrases breathe (A A B _)
        else:
            motif = m1 if phrase != 2 else m2
        ch = chord_at(sec, k)
        prev = center
        for j, (beat, ln, kind, val) in enumerate(motif):
            if kind == "c":
                tn = ch["tones"]
                pcs = (ch["root"] + (tn[min(val, len(tn) - 1)] if val < 3 else 0)) % 12
                cand = [m for m in range(center - 10, center + 15) if m % 12 == pcs] or pool
                if val == 3:
                    cand = [m for m in cand if m > prev] or cand
                base = nearest(cand, (prev + 5) if val == 3 else (prev if j else center))
            else:
                i = pool.index(nearest(pool, prev))
                if phrase == 1 and j == len(motif) - 1 and spec.get("style") != "theme":
                    val = -val                 # the answering bar turns the last step the other way
                base = pool[int(np.clip(i + val, 0, len(pool) - 1))]
            prev = base
            if beat < sec["bpb"]:
                notes.append((k, beat, min(ln, sec["bpb"] - beat), base, 1.0 if beat in (0, 2) else 0.82))
    return notes


SYNTH_ALIAS = {"xylophone": "marimba", "celesta": "glock", "ukulele": "pluck", "guitar": "pluck", "pizz": "pluck", "upright": "pluck", "bass": "pluck",
               "clarinet": "flute", "bassoon": "flute", "oboe": "flute", "recorder": "flute", "whistle": "flute", "ocarina": "flute", "piccolo": "flute",
               "trumpet": "horn", "brass": "horn", "trombone": "horn", "piano": "keys", "accordion": "keys"}


def note(inst, f_midi, dur_s, vel, r):
    f = I.m2f(f_midi)
    inst = SYNTH_ALIAS.get(inst, inst)
    if inst == "glock":
        return I.glock(f, vel, r, 1.2)
    if inst == "vibes":
        return I.vibes(f, vel, r, 1.4)
    if inst == "musicbox":
        return I.musicbox(f, vel, r, 1.4)
    if inst == "flute":
        return V.flute(f, dur_s, vel, r)
    if inst == "horn":
        return I.brass(f, dur_s, vel, r, "horn")
    if inst == "brass_soft":
        return I.brass(f, dur_s, vel, r, "soft")
    if inst == "keys":
        return V.keys(f, max(dur_s, 0.6) + 0.4, vel, r)
    if inst == "harp":
        return V.harp(f, vel, r)
    if inst == "marimba":
        return V.marimba(f, vel, r)
    if inst == "pluck":
        return I.pluck(f, vel, r, 0.9)
    if inst == "strings":
        return V.strings([f], dur_s, vel, r, att=0.12, rel=0.3, vib=1.0)
    raise SystemExit(f"score: unknown instrument '{inst}'")


# ------------------------------------------------------------------ layer generators: write into buf (2, n) whose t=0 is the section start
def gen_pad(sec, spec, bars, buf, r):
    inst = spec.get("inst", "warm")
    vo = chord_voicings(sec)
    for k in bars:
        if k % sec["bpc"]:
            continue
        ci = (k // sec["bpc"]) % len(sec["chords"])
        notes = vo[ci]
        dur = sec["bar"] * sec["bpc"] * 1.04
        f = [I.m2f(m + 12 * spec.get("oct", 0)) for m in notes]
        v = spec.get("vel", .35) * bar_vel(sec, k)
        att, rel = spec.get("att", .5), spec.get("rel", .8)
        if inst == "warm":
            y = I.pad(f, dur, v, r, att=att, rel=rel)
        elif inst == "strings":
            y = V.strings(f, dur, v, r, att=att, rel=rel, vib=1.0)
        elif inst == "choir":
            y = V.choir(f, dur, v, r, att=att, rel=rel)
        elif inst == "organ":
            y = V.organ(f, dur, v, r)
        elif inst == "tremolo":
            y = V.tremolo_strings([x * 2 for x in f[1:]] if len(f) > 1 else f, dur, v, r, rate=spec.get("rate", 11.0), att=att, rel=rel)
        else:
            raise SystemExit(f"score: pad inst '{inst}' unknown (warm strings choir organ tremolo)")
        place(buf, y, k * sec["bar"])
        if spec.get("double_root") and inst != "tremolo":
            place(buf, I.pad([I.m2f(notes[0] - 12)], dur, v * .8, r, att=att, rel=rel), k * sec["bar"])


def gen_bass(sec, spec, bars, buf, r):
    pat = BASS_PATTERNS[spec.get("pattern", "root5")]
    inst = SYNTH_ALIAS.get(spec.get("inst", "pluck"), spec.get("inst", "pluck"))
    q = sec["q"]
    for k in bars:
        ch = chord_at(sec, k)
        nxt = chord_at(sec, k + sec["bpc"] if (k + 1) % sec["bpc"] == 0 else k)
        root = bass_root(ch)
        third = root + ch["tones"][1]
        fifth = root + 7
        for beat, ln, which, vel in pat:
            if beat >= sec["bpb"]:
                continue
            m = {"r": root, "3": third, "5": fifth, "o": root + 12, "a": bass_root(nxt) - 1}[which]
            if spec.get("pattern") == "pulse8" and int(beat * 2) % 4 == 2:
                m = root + 12 if spec.get("octaves", True) else root
            v = vel * spec.get("vel", .7) * bar_vel(sec, k)
            dur = ln * q
            t = k * sec["bar"] + beat * q
            f = I.m2f(m)
            if inst == "pluck":
                y = I.pluck(f, v, r, min(1.0, dur + .25), 0.4)
            elif inst == "sub":
                y = V.sub(f, dur + .1, v, r)
            elif inst == "tuba":
                y = I.brass(f, min(dur, 0.9), v, r, "tuba")
            elif inst == "cello":
                y = V.strings([f], dur, v * .8, r, att=.08, rel=.2)
            else:
                raise SystemExit(f"score: bass inst '{inst}' unknown (pluck sub tuba cello)")
            place(buf, y, t, 1.0)


def _hit(inst, vel, r, sec):
    if inst == "kick":
        return V.kick(vel, r)
    if inst == "snare":
        return I.snare(vel, r, 0.22)
    if inst == "clap":
        return V.clap(vel, r)
    if inst == "hat":
        return V.hat(vel, r)
    if inst == "ohat":
        return V.hat(vel, r, True)
    if inst == "shaker":
        return V.shaker(vel, r)
    if inst == "brush":
        return I.brush(vel, r, 0.2)
    if inst == "swish":
        return I.brush(vel, r, 0.2, swish=True)
    if inst == "tom":
        return V.tom(95.0, vel, r)
    if inst == "taiko":
        return V.taiko_hit(62.0, vel, r)
    if inst == "wood":
        return V.woodblock(vel, r)
    if inst == "tick":
        return V.woodblock(vel * .8, r, 2400.0)
    if inst == "heart":
        return sfxlib.heartbeat(r, 1, 60.0, vel)
    if inst == "tamb":
        return V.shaker(vel, r)
    raise SystemExit(f"score: percussion '{inst}' unknown")


def gen_perc(sec, spec, bars, buf, r):
    pat = PATTERNS[spec.get("pattern", "soft8")]
    steps = 4 * sec["bpb"]
    sq = sec["q"] / 4
    for k in bars:
        v0 = spec.get("vel", .6) * bar_vel(sec, k)
        for inst, lst in pat.items():
            for step, vel in lst:
                if step >= steps:
                    continue
                t = k * sec["bar"] + step * sq + (0.012 if inst in ("swish",) else 0.0)
                x = _hit(inst, vel * v0, r, sec)
                place(buf, pan(x, {"hat": .3, "shaker": -.3, "brush": -.1, "swish": .1, "tom": .2}.get(inst, 0.0)) if np.ndim(x) == 1 else x, t)
        cym = int(spec.get("cym", 0))
        if cym and k % cym == 0 and k > 0:
            place(buf, I.cymbal(0.5 * v0, r, 2.0), k * sec["bar"], 0.6)


def gen_melody(sec, spec, bars, buf, r, plan_notes):
    inst = spec.get("inst", "glock")
    q = sec["q"]
    for k, beat, ln, m, vel in plan_notes:
        if k not in bars:
            continue
        v = vel * spec.get("vel", .6) * bar_vel(sec, k)
        place(buf, pan(note(inst, m, ln * q, v, r), 0.2 if inst in ("glock", "musicbox", "vibes") else 0.0), k * sec["bar"] + beat * q)


def gen_arp(sec, spec, bars, buf, r):
    inst = spec.get("inst", "harp")
    rate = int(spec.get("rate", 2))
    shape = spec.get("shape", "up")
    vo = chord_voicings(sec)
    q = sec["q"]
    for k in bars:
        notes = [m + 12 * spec.get("oct", 1) for m in vo[(k // sec["bpc"]) % len(vo)]]
        up = notes + [notes[0] + 12]
        seq = {"up": up, "down": up[::-1], "updown": up + up[-2:0:-1], "alberti": [notes[0], notes[-1], notes[1], notes[-1]]}[shape]
        for j in range(sec["bpb"] * rate):
            m = seq[j % len(seq)]
            v = spec.get("vel", .35) * bar_vel(sec, k) * (1.0 if j % rate == 0 else .75)
            place(buf, pan(note(inst, m, q / rate, v, r), 0.3 * np.sin(j * 1.3)), k * sec["bar"] + j * q / rate)


def gen_pulse(sec, spec, bars, buf, r):
    rate = int(spec.get("rate", 2))
    q = sec["q"]
    for k in bars:
        ch = chord_at(sec, k)
        for j in range(sec["bpb"] * rate):
            m = 48 + ch["root"] + (7 if j % 4 == 3 else 0)
            v = spec.get("vel", .35) * bar_vel(sec, k) * (1.0 if j % 2 == 0 else .7)
            place(buf, pan(V.stac(I.m2f(m), 0.11, v, r), 0.0), k * sec["bar"] + j * q / rate)


def gen_brass(sec, spec, bars, buf, r):
    vo = chord_voicings(sec)
    q = sec["q"]
    long_ = spec.get("pattern", "hits") == "long"
    for k in bars:
        notes = vo[(k // sec["bpc"]) % len(vo)]
        v = spec.get("vel", .55) * bar_vel(sec, k)
        if long_:
            if k % 2 == 0:
                for m in notes:
                    place(buf, I.brass(I.m2f(m), sec["bar"] * 1.9, v, r, "soft"), k * sec["bar"], 0.5)
        else:
            for beat, ln in ((1.5, .4), (3.5, .4)) if sec["bpb"] == 4 else ((1.5, .4),):
                for m in notes:
                    place(buf, I.brass(I.m2f(m), ln * q, v, r, "horn"), k * sec["bar"] + beat * q, 0.35)


def gen_drone(sec, spec, bars, buf, r):
    root = 24 + sec["key_pc"]
    freqs = [I.m2f(root), I.m2f(root + 7)] if spec.get("fifth", True) else [I.m2f(root)]
    dur = (sec["t1"] - sec["t0"])
    y = V.drone(freqs, dur, spec.get("vel", .6) * (0.6 + 0.4 * sec["intensity"]), r, spec.get("dis", 0.0))
    place(buf, y, 0.0)


def gen_strum(sec, spec, bars, buf, r):
    q = sec["q"]
    vo = chord_voicings(sec)
    for k in bars:
        notes = vo[(k // sec["bpc"]) % len(vo)]
        for beat, way, vel in STRUMS[spec.get("pattern", "island")]:
            if beat >= sec["bpb"]:
                continue
            for j, m in enumerate(notes if way == "D" else notes[::-1]):
                v = vel * spec.get("vel", .5) * bar_vel(sec, k)
                place(buf, I.pluck(I.m2f(m), v, r, 0.5), k * sec["bar"] + beat * q + j * 0.012)


GEN = {"strum": gen_strum, "pad": gen_pad, "bass": gen_bass, "perc": gen_perc, "arp": gen_arp, "pulse": gen_pulse, "brass": gen_brass}
CHUNK_BARS = 4


# ------------------------------------------------------------------ tasks
def pick_engine():
    want = os.environ.get("AUDIO_ENGINE") or _plan.get("engine", "auto")
    if want not in ("auto", "soundfont", "synth"):
        raise SystemExit(f"score: engine '{want}' unknown (auto soundfont synth)")
    if want != "synth" and sfont.available():
        return "soundfont"
    if want == "soundfont":
        raise SystemExit("score: engine soundfont needs: apt-get install -y fluidsynth fluid-soundfont-gm")
    if want == "auto":
        P.log("music: no FluidSynth / soundfont found, using the plain synth (apt-get install -y fluidsynth fluid-soundfont-gm)")
    return "synth"


ENGINE = pick_engine()


def engine_note():
    if ENGINE == "soundfont":
        return f"FluidSynth + {os.path.basename(sfont.bank())} (recorded instruments; FluidR3 GM is MIT licensed)"
    return "synthesized from code (instruments.py + voices.py)"


def tasks():
    out = []
    for sec in SECS:
        if sec["mood"] == "silence":
            continue
        for lname, spec in sec["layers"].items():
            if sec["intensity"] < float(spec.get("min", DEFAULT_LAYER_MIN)):
                continue
            if ENGINE == "synth" and lname == "fill":
                continue
            if lname == "fill" and sec["idx"] == SECS[-1]["idx"]:
                continue
            if lname == "drone" or ENGINE == "soundfont":
                chunks = [(0, sec["nbars"])]
            else:
                step = CHUNK_BARS * (sec["bpc"] if lname == "pad" else 1)
                chunks = [(a, min(sec["nbars"], a + step)) for a in range(0, sec["nbars"], step)]
            for a, b in chunks:
                out.append(dict(sec=sec["idx"], layer=lname, a=a, b=b))
    return out


def _bars_in_time(sec, a, b):
    return [k for k in range(a, b) if sec["t0"] + k * sec["bar"] < sec["t1"] - 0.04]


def run_task(tk):
    sec = SECS[tk["sec"]]
    spec = sec["layers"][tk["layer"]]
    bank = sfont.bank() if ENGINE == "soundfont" else None
    key = P.key_of("music", P.source_hash("music.py", "sfont.py", "instruments.py", "voices.py", "dsp.py", "sfxlib.py"), {k: v for k, v in sec.items()}, tk,
                   [ENGINE, bank, os.path.getsize(bank) if bank else 0, T.DUR, ENDING, ENDING_T])
    hit = P.cache_get(key)
    if hit is not None:
        return tk, hit
    r = rng(sec["seed"] * 100003 + sum(map(ord, tk["layer"])) * 131 + tk["a"])
    length = ns(sec["t1"] - sec["t0"] + TAIL)
    buf = np.zeros((2, length))
    bars = _bars_in_time(sec, tk["a"], tk["b"])
    if ENGINE == "soundfont":
        stop = sec["t1"] - sec["t0"]
        if tk["sec"] == SECS[-1]["idx"] and (ENDING or sec.get("ending", "resolve")) in ("resolve", "hang"):
            stop = min(stop, ENDING_T - sec["t0"])          # the band stops on the beat of the final chord
        buf = sfont.render_layer(sys.modules[__name__], sec, tk["layer"], spec, bars, length, stop)
    elif tk["layer"] == "melody":
        pn = melody_plan(sec, spec)
        gen_melody(sec, spec, set(bars), buf, r, pn)
    elif tk["layer"] == "drone":
        gen_drone(sec, spec, bars, buf, r)
    else:
        GEN[tk["layer"]](sec, spec, bars, buf, r)
    P.cache_put(key, buf)
    return tk, buf.astype(np.float32)


def _ending_buf(sec_last, r):
    """final chord: tonic (resolve) or an open sus chord (hang), ringing out"""
    kind = ENDING or sec_last.get("ending", "resolve")
    if kind in ("none", "fade", "cut"):
        return None
    ch = parse_chord("I" if sec_last.get("mode", "major") in ("major", "lydian", "mixolydian") else "i", sec_last["key_pc"])
    if kind == "hang":
        ch = dict(name="sus", root=ch["root"], tones=[0, 5, 7])
    notes = voicing(ch, None)
    if ENGINE == "soundfont":
        return sfont.ending(notes, bass_root(ch), kind == "resolve", ns(4.0))
    buf = np.zeros((2, ns(4.0)))
    place(buf, V.strings([I.m2f(m) for m in notes + [notes[0] + 12]], 2.2, 0.5, r, att=0.12, rel=1.2), 0.0)
    place(buf, I.pluck(I.m2f(bass_root(ch)), 1.2, r, 0.9), 0.0)
    place(buf, V.sub(I.m2f(bass_root(ch)), 1.6, 0.7, r), 0.0)
    if kind == "resolve":
        place(buf, pan(I.glock(I.m2f(notes[-1] + 12), 0.6, r), 0.2), 0.02)
    return buf


def render_all(ref=-20.0):
    """-> (music stereo (2, N), levels per layer, cues) with every layer chunk rendered in parallel"""
    tk = tasks()
    res = P.pmap(run_task, tk, label="music")
    layers = {}
    for t_, buf in res:
        key = (t_["sec"], t_["layer"])
        if key not in layers:
            layers[key] = np.zeros((2, buf.shape[1]))
        layers[key] += buf
    dry = np.zeros((2, N))
    wet = np.zeros((2, N))
    levels = {}
    for (si, lname), buf in sorted(layers.items()):
        sec = SECS[si]
        L = integrated(buf)
        if not np.isfinite(L):
            continue
        g = dbg(ref + TARGET.get(lname, -6.0) + float(sec["layers"][lname].get("trim", 0.0)) - L)
        x = buf * g
        n_end = ns(sec["t1"] - sec["t0"])
        if sec["end"] == "cut":
            x[:, n_end:] = 0
            f = min(ns(0.05), n_end)
            x[:, n_end - f:n_end] *= np.linspace(1, 0, f)[None, :]
        else:
            tl = x.shape[1] - n_end
            x[:, n_end:] *= np.linspace(1, 0, tl)[None, :] ** 2
        x = fades(x, float(sec.get("fade_in", 0.03 if sec["t0"] < 0.01 else 0.15)), 0.0)
        levels[f"{sec['name']}/{lname}"] = (round(L, 1), round(ref + TARGET.get(lname, -6.0), 1))
        place(dry, x, sec["t0"])
        place(wet, x * SEND.get(lname, 0.15) * float(sec.get("wet", 1.0)), sec["t0"])
    cues = []
    ek = ENDING or (SECS[-1].get("ending", "resolve") if SECS else "none")
    if SECS and SECS[-1]["mood"] != "silence" and ek not in ("none", "fade", "cut"):
        eb = _ending_buf(SECS[-1], rng(4242))
        if eb is not None:
            L = integrated(eb)
            x = eb * dbg(ref + TARGET["ending"] - L)
            place(dry, x, ENDING_T)
            place(wet, x * SEND["ending"], ENDING_T)
            cues.append((ENDING_T, f"final chord ({ek}) rings out"))
    out = dry + 0.7 * convolve_st(wet, make_ir(1.4, 7, pre=0.018, hf=1.4))
    out = hp(out, 30, 2)
    z0 = ns(T.DUR - 0.5)
    out[:, z0:] *= np.linspace(1, 0, out.shape[1] - z0)[None, :]
    return out, levels, cues


def describe():
    rows = [(-1.0, f"player: {engine_note()}")]
    for s in SECS:
        lay = ", ".join(f"{k}:{v.get('inst', v.get('pattern', ''))}" for k, v in s["layers"].items() if s["intensity"] >= float(v.get("min", 0)))
        prog = " ".join(c["name"] for c in s["chords"])
        rows.append((s["t0"], f"**{s['name']}** ({s['mood']}) {s['t0']:.2f}-{s['t1']:.2f} s, key {_pcname(s['key_pc'])} {s.get('mode', 'major')}, {s['bpm']} bpm, "
                              f"{s['bpb']}/4, chords {prog}, intensity {s['intensity']:.2f}, level {s['level']:+.1f} LU; layers: {lay}"))
    return rows


def _pcname(pc):
    return "C C# D Eb E F F# G Ab A Bb B".split()[pc % 12]


def _cli():
    a = sys.argv[1:]
    if a[:1] == ["--moods"]:
        for k, v in MOODS.items():
            print(f"{k:<10} {v['mode']:<8} {v['bpm']:>3} bpm  level {v['level']:+.1f}  {v['help']}")
    elif a[:1] == ["--plan"]:
        for _, t in describe():
            print(t)
    elif a[:2] == ["--demo", a[1] if len(a) > 1 else ""] and len(a) > 1:
        raise SystemExit("use audio/selftest.py --mood <name> to render a mood")
    else:
        print(__doc__)


if __name__ == "__main__":
    _cli()
