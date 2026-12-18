# Sound-effect recipes, all synthesized from maths in this folder (numpy + scipy): NO recordings, NO samples, NO third-party audio.
# Every sound is original output of this code, so it carries no CC0 / CC BY / attribution duty and can be used commercially.
#
#   @sfx("name", d=default_seconds, tags="words for search", help="one line")
#   def name(r, d=0.6, **params): ...        # r = numpy Generator (seeded per cue), returns mono (n,) or stereo (2, n)
#
# Story-specific sounds do NOT go here: write them in audio/story_sfx.py with the same decorator (docs/audio.md).
# `python3 audio/sfx.py --list` prints every recipe with its parameters.
import numpy as np
from scipy import signal
from dsp import (SR, TAU, ns, tt, rng, lp, hp, bp, reson, peq, colored, smooth_noise, ramp, fades, shape, phase, modal, widen)
import instruments as I

REG = {}


def sfx(name, d=None, tags="", help=""):
    def deco(fn):
        REG[name] = dict(fn=fn, d=d, tags=tags, help=help or (fn.__doc__ or "").strip().split("\n")[0])
        return fn
    return deco


# ------------------------------------------------------------------ primitives
def _t(n):
    return np.arange(n) / SR


def _w(n, r):
    return r.standard_normal(n)


def _decay(n, tau, att=0.0008):
    t = _t(n)
    return np.exp(-t / tau) * (1 - np.exp(-t / max(att, 1e-5)))


def _swell(n, peak=0.5, p=2.0):
    """0 -> 1 -> 0 hump whose maximum sits at `peak` (0..1 of the length)"""
    u = np.linspace(0, 1, max(n, 2))
    peak = float(np.clip(peak, 0.05, 0.95))
    return np.sin(np.pi * u ** (np.log(0.5) / np.log(peak))) ** p


def _at(buf, x, t, g=1.0):
    """add mono x into mono buf at time t (s); clipped to the buffer"""
    i = ns(t)
    a, b = max(0, i), min(len(buf), i + len(x))
    if b > a:
        buf[a:b] += g * x[a - i: b - i]


def _norm(x):
    return x / (np.max(np.abs(x)) + 1e-12)


def _band_sweep(nz, f0, f1, width=1.0, curve=None):
    """noise through a moving band-pass (centre glides f0 -> f1, or follows `curve(t)`), width in octaves"""
    n = len(nz)
    T = n / SR

    def g(Tm, F):
        fc = curve(Tm) if curve is not None else f0 * (f1 / f0) ** np.clip(Tm / T, 0, 1)
        return np.exp(-0.5 * (np.log2(np.maximum(F[:, None], 20.0) / fc[None, :]) / width) ** 2)
    return shape(nz, g, 1024, 256)


def _stereo(fn, r, *a, **k):
    """two decorrelated takes of a mono generator -> stereo"""
    return np.stack([fn(rng(int(r.integers(1 << 30))), *a, **k), fn(rng(int(r.integers(1 << 30))), *a, **k)])


# ------------------------------------------------------------------ transitions and tension
@sfx("whoosh", 0.6, "transition swoosh air pass camera move", "air sweep: dir up | down | none")
def whoosh(r, d=0.6, dir="up", bright=1.0):
    n = ns(d)
    nz = _w(n, r)
    f0, f1 = {"up": (300, 3500), "down": (3500, 300), "none": (1500, 1500)}[dir]
    band = _norm(_band_sweep(nz, f0 * bright, f1 * bright, 1.1))
    low = lp(nz, 380) * 0.25
    return (band + low) * _swell(n, 0.6 if dir == "up" else 0.4, 2.0)


@sfx("swish", 0.25, "arrow sword swing fast whoosh", "short high swing (sword, arrow, tail)")
def swish(r, d=0.25, bright=1.0):
    n = ns(d)
    return _norm(_band_sweep(_w(n, r), 1800 * bright, 6500 * bright, 0.8)) * _swell(n, 0.45, 2.0)


@sfx("zip", 0.35, "cartoon fast zoom", "cartoon zip: fast rising whoosh with a tone")
def zip_(r, d=0.35):
    n = ns(d)
    t = _t(n)
    f = 400 * (6000 / 400) ** (t / d)
    tone = np.sin(phase(f)) * 0.25
    return (_norm(_band_sweep(_w(n, r), 500, 7000, 0.9)) + tone) * _swell(n, 0.7, 1.5)


@sfx("riser", 3.0, "build tension rise", "tension build, pitch and noise rise to the end")
def riser(r, d=3.0, f0=180.0, f1=2600.0, tonal=0.35):
    n = ns(d)
    t = _t(n)
    nz = _norm(_band_sweep(_w(n, r), f0, f1, 1.2))
    f = f0 * 0.5 * (f1 / f0) ** (t / d)
    tone = (np.sin(phase(f)) + 0.5 * np.sin(phase(f * 1.5)) + 0.3 * np.sin(phase(f * 2.01))) * tonal
    env = (t / d) ** 2.2
    return (nz + tone) * env


@sfx("downer", 2.5, "fall drop decay", "falling pitch and noise (collapse, loss)")
def downer(r, d=2.5, f0=900.0, f1=60.0):
    n = ns(d)
    t = _t(n)
    f = f0 * (f1 / f0) ** (t / d)
    x = np.sin(phase(f)) + 0.4 * np.sin(phase(f * 2.003))
    nz = _norm(_band_sweep(_w(n, r), f0, f1 * 2, 1.2)) * 0.6
    return (x * 0.6 + nz) * np.exp(-t / (d * 0.55)) * (1 - np.exp(-t / 0.01))


@sfx("impact", 1.8, "boom hit cinematic drop thud big", "cinematic boom: sub drop + body + tail")
def impact(r, d=1.8, size=1.0):
    n = ns(d)
    t = _t(n)
    f = (38 + 75 * np.exp(-t / 0.12)) * size ** -0.2
    sub = np.sin(phase(f)) * np.exp(-t / (0.55 * size))
    nz = _w(n, r)
    body = lp(nz, 1800) * np.exp(-t / 0.11) * 0.8
    click = hp(nz, 2500) * np.exp(-t / 0.004) * 0.4
    tail = lp(colored(n, r, 1.0), 500) * np.exp(-t / (0.9 * size)) * 0.28 * (1 - np.exp(-t / 0.05))
    return sub * 1.2 + body + click + tail


@sfx("time_warp", 0.9, "flash time jump transition reverse", "time jump: reverse swell + chime + low thud")
def time_warp(r, d=0.9):
    n = ns(d)
    t = _t(n)
    rev = _norm(_band_sweep(_w(n, r), 300, 5000, 1.0)) * (t / d) ** 2
    f = 220 * (4 ** (t / d))
    tone = np.sin(phase(f)) * 0.3 * (t / d) ** 2
    out = rev + tone
    k = int(n * 0.88)
    thud = np.sin(TAU * 62 * t[: n - k]) * np.exp(-t[: n - k] / 0.15)
    out[k:] += thud * 1.2
    ping = sum(np.sin(TAU * f_ * t[: n - k]) * np.exp(-t[: n - k] / 0.3) for f_ in (1568, 2093)) * 0.25
    out[k:] += ping
    return out


@sfx("powerup", 1.0, "magic level up reward", "rising arpeggio sparkle")
def powerup(r, d=1.0):
    n = ns(d)
    out = np.zeros(n)
    notes = [60, 64, 67, 72, 76, 79]
    for i, m in enumerate(notes):
        f = I.m2f(m + 12)
        x = (np.sin(TAU * f * _t(ns(0.35))) + 0.3 * np.sin(TAU * 2 * f * _t(ns(0.35)))) * _decay(ns(0.35), 0.12, 0.002)
        _at(out, x, i * d * 0.11)
    return out


# ------------------------------------------------------------------ hits, wood, stone, metal
_MATS = {  # modes (freq, amp, tau), noise lowpass, noise tau, noise gain
    "wood": ([(110, 1, .07), (205, .6, .05), (340, .35, .04)], 2500, .012, .5),
    "stone": ([(180, .6, .04), (520, .4, .03), (1300, .3, .02)], 5500, .010, .7),
    "earth": ([(70, 1, .09), (130, .3, .05)], 500, .030, .6),
    "flesh": ([(90, 1, .06)], 800, .020, .4),
    "hollow": ([(240, 1, .10), (480, .3, .07)], 3000, .010, .4),
    "metal": ([(300, .8, .25), (760, .5, .2), (1900, .3, .12)], 6000, .006, .5),
}


@sfx("thunk", 0.35, "thud stamp knock wood stone earth hit", "dull hit; mat = wood | stone | earth | flesh | hollow | metal")
def thunk(r, d=0.35, mat="wood", size=1.0, pitch=1.0):
    modes, lpf, tau, ng = _MATS[mat]
    n = ns(d)
    t = _t(n)
    y = modal(d, [(f * pitch / size ** 0.3, a, tt_ * size ** 0.4) for f, a, tt_ in modes], r, glide=0.12, glide_tau=0.03)
    y += lp(_w(n, r), lpf) * np.exp(-t / tau) * ng
    return y * (1 - np.exp(-t / 0.0006))


@sfx("stomp", 0.6, "stamp foot spear butt heavy step", "heavy stamp on the ground (spear butt, boot)")
def stomp(r, d=0.6, size=1.4):
    n = ns(d)
    out = thunk(r, d, "earth", size)
    out += 0.7 * thunk(r, d, "wood", size * 0.9)
    out += lp(colored(n, r, 2.0), 140) * np.exp(-_t(n) / 0.25) * 2.0
    return out


@sfx("slam", 1.2, "door slam shut bang", "wooden door slam with rattle and room tail")
def slam(r, d=1.2, size=1.4):
    n = ns(d)
    t = _t(n)
    out = thunk(r, d, "wood", size)
    out += lp(colored(n, r, 1.0), 900) * np.exp(-t / 0.35) * 0.25 * (1 - np.exp(-t / 0.01))
    for k in range(3):
        _at(out, reson(_w(ns(0.18), r), r.uniform(700, 1400), 8) * _decay(ns(0.18), 0.05) * 0.5, 0.03 + 0.045 * k)
    return out


@sfx("knock", None, "door knock tap", "n knocks on wood, gap seconds apart")
def knock(r, n=3, gap=0.22, hollow=1.0):
    out = np.zeros(ns(gap * n + 0.4))
    for i in range(n):
        m = ns(0.25)
        x = modal(0.25, [(520 * hollow, 1, .03), (880 * hollow, .5, .02), (1500 * hollow, .2, .012)], r)
        x += hp(_w(m, r), 2000) * _decay(m, 0.003) * 0.4
        _at(out, x, i * gap + r.normal(0, 0.008), r.uniform(0.8, 1.0))
    return out


@sfx("creak", 0.8, "wood rope bridge door hinge strain", "stick-slip creak: f0 pitch, rough")
def creak(r, d=0.8, f0=120.0, rough=0.5, res=700.0):
    n = ns(d)
    t = _t(n)
    rate = f0 * (1 + 0.35 * np.sin(TAU * 1.3 * t / d) + 0.15 * smooth_noise(n, r, 6.0))
    ph = np.cumsum(rate) / SR
    pulses = (np.mod(ph, 1) < 0.08).astype(float)
    pulses *= 0.6 + 0.4 * rough * r.random(n)
    s = lp(pulses, 2400)
    s = hp(s, 180) + 1.2 * reson(s, res * (1 + 0.3 * smooth_noise(n, r, 3.0).mean()), 6)
    return s * np.sin(np.pi * t / d) ** 1.2 * 2.5


@sfx("door_creak", 1.3, "door hinge old", "slow door hinge creak (rising then falling)")
def door_creak(r, d=1.3):
    a = creak(r, d, 95.0, 0.7, 520.0)
    _at(a, creak(r, d * 0.9, 150.0, 0.4, 900.0), 0.0, 0.6)
    return a


@sfx("snap", 0.6, "break branch beam crack splinter", "wood snap / beam breaking, with splinter ticks")
def snap(r, d=0.6, size=1.0):
    n = ns(d)
    t = _t(n)
    x = hp(_w(n, r), 800) * np.exp(-t / 0.03) * 1.4
    x += thunk(r, d, "wood", 1.2 * size)[:n] * 0.6
    for _ in range(r.integers(3, 6)):
        k = r.uniform(0.03, 0.2)
        _at(x, hp(_w(ns(0.04), r), 1500) * _decay(ns(0.04), 0.008, 0.0004), k, r.uniform(0.3, 0.7))
    return x


@sfx("debris", 1.2, "rocks stones falling gravel", "small stones tumbling")
def debris(r, d=1.2, amount=1.0):
    out = np.zeros(ns(d))
    for _ in range(int(30 * amount * d)):
        tk = r.uniform(0, d * 0.9) ** 1.3 * d ** -0.3
        m = r.choice(["stone", "stone", "earth", "wood"])
        _at(out, thunk(r, 0.15, m, r.uniform(0.15, 0.6), pitch=r.uniform(1.0, 2.5)), tk, r.uniform(0.1, 0.6))
    return out


@sfx("crash", 1.4, "collapse smash destroy structure falling", "collapsing structure: many thunks + debris + dust")
def crash(r, d=1.4, size=1.0):
    n = ns(d)
    t = _t(n)
    out = np.zeros(n)
    for _ in range(14):
        _at(out, thunk(r, 0.35, r.choice(["wood", "stone", "earth"]), r.uniform(0.8, 1.6) * size, pitch=r.uniform(0.6, 1.8)), r.uniform(0, d * 0.6), r.uniform(0.3, 0.9))
    out += lp(_w(n, r), 2500) * np.exp(-t * 3) * 0.25
    out += debris(r, d, 0.8)[:n] * 0.5
    out += lp(colored(n, r, 2.0), 150) * np.exp(-t / 0.5) * 1.6
    return out


@sfx("rumble", 2.5, "earthquake collapse low empire distant", "low rumble swell (collapse, earthquake, distant thunder)")
def rumble(r, d=2.5, power=1.0):
    n = ns(d)
    t = _t(n)
    env = np.minimum(1, t / (0.15 * d + 0.05)) * np.exp(-t / (d * 0.5))
    x = lp(colored(n, r, 2.0), 160) * 3 * env
    x += np.sin(TAU * 38 * t * (1 + 0.04 * smooth_noise(n, r, 2.0))) * 0.5 * env
    for _ in range(int(3 * d)):
        _at(x, thunk(r, 0.3, "earth", r.uniform(1, 2)), r.uniform(0, d * 0.7), r.uniform(0.1, 0.4))
    return x * power


@sfx("explosion", 3.0, "blast bomb cannon bang", "blast: bright burst falling to sub, crackle and rumble tail")
def explosion(r, d=3.0, size=1.0):
    n = ns(d)
    t = _t(n)
    burst = _band_sweep(_w(n, r), 9000, 200, 1.6) * np.exp(-t / 0.35)
    sub = np.sin(phase(30 + 80 * np.exp(-t / 0.2))) * np.exp(-t / (0.8 * size)) * 1.5
    crack = np.zeros(n)
    for _ in range(int(25 * d)):
        _at(crack, hp(_w(ns(0.02), r), 1200) * _decay(ns(0.02), 0.004), r.uniform(0.1, d * 0.8) ** 1.1, r.uniform(0.05, 0.3))
    tail = lp(colored(n, r, 2.0), 250) * np.exp(-t / (d * 0.4)) * 2.0
    return _norm(burst) * 1.2 + sub + crack * np.exp(-t / 1.0) + tail


@sfx("thunder", 4.5, "storm lightning", "crack then rolling thunder")
def thunder(r, d=4.5):
    n = ns(d)
    t = _t(n)
    crack = hp(_w(n, r), 900) * np.exp(-t / 0.08) * 1.2
    roll = lp(colored(n, r, 2.0), 280) * 3
    surges = np.ones(n) * 0.2
    for _ in range(r.integers(3, 6)):
        c = r.uniform(0.2, d * 0.7)
        surges += np.exp(-0.5 * ((t - c) / r.uniform(0.2, 0.5)) ** 2) * r.uniform(0.4, 1.0)
    return crack + roll * surges * np.exp(-t / (d * 0.5)) * (1 - np.exp(-t / 0.1))


@sfx("clang", 1.6, "metal hit anvil pot sword bar", "struck metal plate: f = pitch, size")
def clang(r, d=1.6, f=420.0, size=1.0):
    n = ns(d)
    t = _t(n)
    ratios = [1, 2.32, 4.25, 6.63, 9.38, 12.5]
    taus = [0.9, 0.6, 0.35, 0.25, 0.15, 0.1]
    amps = [1, 0.8, 0.55, 0.4, 0.3, 0.2]
    y = modal(d, [(f * k, a, tau * d / 1.6 * size ** 0.3) for k, a, tau in zip(ratios, amps, taus)], r)
    y += hp(_w(n, r), 3000) * np.exp(-t / 0.003) * 0.6
    return y


@sfx("sword_clash", 1.4, "swords fight metal ring", "two blades meeting: clang, ring and a scrape")
def sword_clash(r, d=1.4):
    n = ns(d)
    out = clang(r, d, 880.0, 0.7)
    _at(out, clang(r, d * 0.7, 1230.0, 0.5), 0.11, 0.5)
    t = _t(n)
    out += hp(_w(n, r), 3500) * np.exp(-t / 0.25) * 0.15
    return out


@sfx("clink", 0.5, "coin glass cup tink small metal", "small bright metal/glass tap")
def clink(r, d=0.5, f=3200.0):
    n = ns(d)
    y = modal(d, [(f, 1, .12), (f * 2.76, .5, .07), (f * 5.4, .3, .04)], r)
    return y + hp(_w(n, r), 5000) * _decay(n, 0.002, 0.0003) * 0.4


@sfx("coin", 0.9, "money gold drop ring", "coin ring")
def coin(r, d=0.9):
    return clink(r, d, 5200.0) + 0.6 * clink(r, d, 6800.0)


@sfx("jingle", 0.7, "armor keys chain mail small metal", "many tiny metal clinks (armor, keys, chain)")
def jingle(r, d=0.7, amount=1.0):
    out = np.zeros(ns(d + 0.3))
    for _ in range(int(r.integers(8, 14) * amount)):
        _at(out, clink(r, 0.25, r.uniform(2500, 6500)) * 0.6, r.uniform(0, d) ** 1.2 * d ** -0.2, r.uniform(0.2, 0.7))
    return out


@sfx("chain", 1.0, "drag rattle", "chain rattle")
def chain(r, d=1.0):
    return jingle(r, d, 2.0) * 0.7 + lp(_w(ns(d + 0.3), r), 900) * 0.04


@sfx("scrape", 0.8, "helmet metal drag stone rub slide", "rough scrape (helmet lifted, metal on stone)")
def scrape(r, d=0.8, rough=13.0):
    n = ns(d)
    t = _t(n)
    s = _w(n, r) * (0.5 + 0.5 * np.sin(TAU * rough * t)) * np.sin(np.pi * t / d)
    s = hp(lp(s, 5000), 1500)
    return s * 0.6 + np.sin(TAU * 1870 * t) * np.exp(-t * 3) * 0.2


@sfx("ting", 1.2, "glint shine sparkle reveal carving", "bright glint / ting for a detail catching the light")
def ting(r, d=1.2, f=2093.0):
    t = _t(ns(d))
    return sum(np.sin(TAU * f * m * t) * np.exp(-t * k) for m, k in [(1, 4), (1.5, 6), (2, 8)]) * 0.3


@sfx("glass_break", 1.5, "shatter window bottle", "glass shatter")
def glass_break(r, d=1.5):
    n = ns(d)
    t = _t(n)
    out = hp(_w(n, r), 2500) * np.exp(-t / 0.06) * 1.0
    for _ in range(40):
        _at(out, clink(r, 0.3, r.uniform(2800, 9000)), r.uniform(0.0, 0.6) ** 1.2, r.uniform(0.1, 0.5))
    return out


@sfx("bell", 4.5, "church temple tower ring", "church / temple bell: f = pitch")
def bell(r, d=4.5, f=330.0):
    n = ns(d)
    t = _t(n)
    ratios = [0.5, 1.0, 1.19, 1.5, 2.0, 2.5, 2.67, 3.0, 4.0]
    amps = [.6, 1, .7, .5, .6, .25, .2, .15, .1]
    taus = [1, .8, .6, .5, .35, .25, .2, .15, .1]
    y = modal(d, [(f * k, a, tau * d * 0.45) for k, a, tau in zip(ratios, amps, taus)], r)
    y += modal(d, [(f * 1.004, 0.5, d * 0.4)], r)          # beating hum
    return y + hp(_w(n, r), 2500) * _decay(n, 0.01) * 0.3


@sfx("gong", 7.0, "temple deep large", "large gong with slow swell")
def gong(r, d=7.0, f=90.0):
    n = ns(d)
    t = _t(n)
    y = modal(d, [(f * k, a, d * tau) for k, a, tau in [(1, 1, .5), (1.47, .8, .4), (2.09, .6, .35), (2.56, .5, .3), (3.5, .4, .2), (4.2, .3, .15), (5.4, .2, .1)]], r)
    y *= 1 - np.exp(-t / 0.12)
    return y + lp(_w(n, r), 1500) * np.exp(-t / 1.5) * (1 - np.exp(-t / 0.4)) * 0.15


@sfx("chime", 1.8, "magic sparkle notes bell ascending", "soft ascending chime (glockenspiel)")
def chime(r, d=1.8, notes=(79, 83, 86, 91)):
    out = np.zeros(ns(d + 0.6))
    for i, m in enumerate(notes):
        _at(out, I.glock(I.m2f(m), 0.7, r, 1.2), i * 0.11)
    return out


@sfx("sparkle", 1.2, "twinkle magic dust shimmer", "random high twinkles")
def sparkle(r, d=1.2):
    out = np.zeros(ns(d + 0.3))
    for _ in range(18):
        f = r.uniform(3000, 9000)
        x = np.sin(TAU * f * _t(ns(0.2))) * _decay(ns(0.2), r.uniform(0.04, 0.12), 0.001)
        _at(out, x, r.uniform(0, d) ** 1.4 * d ** -0.4, r.uniform(0.15, 0.6))
    return out


# ------------------------------------------------------------------ water, air, nature
def _bubble(r, f, d=0.09):
    n = ns(d)
    t = _t(n)
    return np.sin(phase(f * (1 + 0.6 * t / d))) * np.exp(-t / (d * 0.4)) * (1 - np.exp(-t / 0.002))


@sfx("splash", 1.0, "water fall in jump plunge", "water splash (size)")
def splash(r, d=1.0, size=1.0):
    n = ns(d)
    t = _t(n)
    x = lp(_w(n, r), 4000) * np.exp(-t * 4 / size) * (1 - np.exp(-t / 0.01))
    x += lp(_w(n, r), 400) * np.exp(-t * 7 / size) * 1.5
    for _ in range(10):
        _at(x, _bubble(r, r.uniform(500, 1800)), r.uniform(0.02, 0.5 * d), r.uniform(0.1, 0.35))
    return x


@sfx("drip", 0.6, "water drop", "single water drip")
def drip(r, d=0.6, f=1100.0):
    out = np.zeros(ns(d))
    _at(out, _bubble(r, f * r.uniform(0.9, 1.2), 0.07), 0.0, 1.0)
    _at(out, modal(0.3, [(2400, 0.2, 0.15)], r), 0.01)
    return out


@sfx("bubbles", 1.5, "underwater gurgle", "stream of bubbles")
def bubbles(r, d=1.5, n=10):
    out = np.zeros(ns(d + 0.2))
    for _ in range(n):
        _at(out, _bubble(r, r.uniform(300, 1500), r.uniform(0.05, 0.14)), r.uniform(0, d), r.uniform(0.3, 1.0))
    return out


@sfx("water_pour", 2.0, "liquid fill pour", "water poured")
def water_pour(r, d=2.0):
    n = ns(d)
    x = _band_sweep(_w(n, r), 2500, 2500, 1.4) * (0.6 + 0.4 * smooth_noise(n, r, 10.0))
    for _ in range(int(25 * d)):
        _at(x, _bubble(r, r.uniform(500, 2000), 0.05) * 0.2, r.uniform(0, d))
    return fades(_norm(x), 0.05, 0.15)


@sfx("stream", 8.0, "river brook flowing water bed", "BED: running water (stereo)")
def stream(r, d=8.0, rush=1.0):
    n = ns(d)

    def one(rr):
        x = lp(_w(n, rr), 450) * 0.6
        for fc, g in ((1500, 0.5), (3500, 0.35), (6500, 0.15)):
            x += bp(_w(n, rr), fc * 0.7, fc * 1.4, 1) * g * (0.55 + 0.45 * np.clip(smooth_noise(n, rr, 9.0), -1, 1)) * rush
        return x
    return _stereo(one, r)


@sfx("waves", 10.0, "sea shore beach ocean bed", "BED: sea waves breaking and receding (stereo)")
def waves(r, d=10.0, period=7.0):
    n = ns(d)
    t = _t(n)

    def one(rr):
        ph = (t / period + rr.uniform(0, 1)) % 1.0
        swell = np.sin(np.pi * ph ** 0.8) ** 2
        return lp(_w(n, rr), 1100) * (0.2 + swell) + hp(lp(_w(n, rr), 8000), 2500) * swell ** 3 * 0.35
    return _stereo(one, r)


@sfx("wind", 5.0, "air breeze gust storm bed", "BED: wind with gusts (stereo); whistle 0..1")
def wind(r, d=5.0, gust=0.5, whistle=0.0, pitch=1.0):
    n = ns(d)
    t = _t(n)

    def one(rr):
        nz = colored(n, rr, 1.0)
        fcs = 380 * pitch * (1 + 0.8 * smooth_noise(n, rr, 0.5))
        x = _band_sweep(nz, 0, 0, 1.3, curve=lambda Tm: np.interp(Tm, t, fcs))
        amp = 0.45 + 0.55 * np.clip(smooth_noise(n, rr, 0.35), -1, 1) ** 2 * gust * 2
        x = x * amp
        if whistle:
            fw = 640 * pitch * (1 + 0.25 * smooth_noise(n, rr, 0.7))
            x += np.sin(phase(fw)) * 0.1 * whistle * amp
        return x / (np.std(x) + 1e-9)
    return _stereo(one, r)


@sfx("leaves", 3.0, "rustle foliage trees years blow", "BED: leaves and rustle")
def leaves(r, d=3.0):
    n = ns(d)
    t = _t(n)
    x = hp(lp(_w(n, r), 6000), 2500) * (0.3 + 0.3 * np.sin(TAU * 0.7 * t) ** 2) * (0.5 + 0.5 * np.clip(smooth_noise(n, r, 12.0), -1, 1))
    return fades(x, 0.4, 0.4)


@sfx("rain", 8.0, "storm drops shower bed", "BED: rain on ground (stereo); heavy 0..1")
def rain(r, d=8.0, heavy=0.5):
    n = ns(d)

    def one(rr):
        x = hp(lp(colored(n, rr, 0.5), 9000), 1500) * 0.5
        drops = (rr.random(n) < (200 + 900 * heavy) / SR).astype(float) * rr.exponential(1.0, n)
        x += lp(hp(drops, 600), 5000) * 6
        return x
    return _stereo(one, r)


@sfx("fire", 6.0, "flame campfire torch crackle bed", "BED: fire roar and crackles")
def fire(r, d=6.0, roar=0.5):
    n = ns(d)
    t = _t(n)
    x = lp(colored(n, r, 2.0), 500) * (0.8 + 0.4 * smooth_noise(n, r, 3.0)) * roar * 2
    clicks = (r.random(n) < 28 / SR).astype(float) * r.exponential(1.0, n) ** 2
    x += bp(clicks, 900, 5000, 1) * 4
    pops = (r.random(n) < 4 / SR).astype(float) * r.uniform(0.5, 1.5, n)
    x += lp(hp(pops, 200), 1500) * 6
    return x


@sfx("birds", 6.0, "morning forest chirp bed", "BED: bird chirps (stereo); density 0..1")
def birds(r, d=6.0, density=0.5):
    n = ns(d + 0.5)
    out = np.zeros((2, n))
    for _ in range(int(d * 2.5 * density) + 1):
        t0 = r.uniform(0, d)
        base = r.uniform(2400, 5600)
        p = r.uniform(-0.8, 0.8)
        for k in range(r.integers(2, 7)):
            m = ns(r.uniform(0.05, 0.13))
            u = np.linspace(0, 1, m)
            f = base * (1 + r.uniform(-0.25, 0.4) * u + 0.06 * np.sin(TAU * r.uniform(15, 40) * u))
            x = np.sin(phase(f)) * np.sin(np.pi * u) ** 1.5 * r.uniform(0.3, 0.8)
            th = (p + 1) * np.pi / 4
            i = ns(t0 + k * r.uniform(0.09, 0.17))
            if i + m < n:
                out[0, i:i + m] += x * np.cos(th)
                out[1, i:i + m] += x * np.sin(th)
    return out


@sfx("crickets", 8.0, "night insects bed", "BED: crickets (stereo)")
def crickets(r, d=8.0, f=4400.0):
    n = ns(d)
    t = _t(n)

    def one(rr):
        ff = f * rr.uniform(0.95, 1.05)
        group = (np.mod(t * rr.uniform(1.8, 2.6), 1) < 0.4).astype(float)
        pulse = np.clip(np.sin(TAU * rr.uniform(24, 30) * t), 0, 1) ** 0.5
        return np.sin(TAU * ff * t) * lp(group * pulse, 200) * 0.5
    return _stereo(one, r)


@sfx("crowd", 8.0, "people murmur chatter market bed babble", "BED: crowd murmur, no words (stereo); size = number of people / 8")
def crowd(r, d=8.0, size=1.0):
    n = ns(d)
    t = _t(n)
    out = np.zeros((2, n))
    for _ in range(max(2, int(8 * size))):
        nz = colored(n, r, 1.0)
        f1 = 500 + 350 * smooth_noise(n, r, 2.5)
        f2 = 1500 + 700 * smooth_noise(n, r, 2.5)

        def g(Tm, F, f1=f1, f2=f2):
            a, b = np.interp(Tm, t, f1), np.interp(Tm, t, f2)
            L = np.log2(np.maximum(F[:, None], 20.0))
            return np.exp(-0.5 * ((L - np.log2(a)[None, :]) / 0.22) ** 2) + 0.6 * np.exp(-0.5 * ((L - np.log2(b)[None, :]) / 0.22) ** 2)
        x = shape(nz, g, 1024, 256) * np.clip(0.5 + smooth_noise(n, r, 3.5), 0, 1) ** 1.5
        th = (r.uniform(-1, 1) + 1) * np.pi / 4
        out[0] += x * np.cos(th)
        out[1] += x * np.sin(th)
    return out / (np.std(out) + 1e-9)


@sfx("room", 6.0, "room tone silence interior bed", "BED: quiet room tone")
def room(r, d=6.0):
    n = ns(d)
    t = _t(n)
    return lp(colored(n, r, 1.5), 300) * 0.1 + (np.sin(TAU * 50 * t) + 0.4 * np.sin(TAU * 100 * t)) * 0.01


@sfx("engine_hum", 6.0, "motor machine boat car bed", "BED: engine hum; rpm = speed")
def engine_hum(r, d=6.0, rpm=1.0):
    n = ns(d)
    t = _t(n)
    f = 45 * rpm * (1 + 0.03 * smooth_noise(n, r, 1.5))
    ph = phase(f)
    x = sum(np.sin(k * ph) / k ** 0.8 for k in range(1, 9)) * (0.8 + 0.2 * np.sin(TAU * 7 * rpm * t))
    return lp(x + lp(_w(n, r), 500) * 0.3, 900)


# ------------------------------------------------------------------ steps, cloth, animals
@sfx("step", None, "footstep walk run feet", "n footsteps; mat = stone wood gravel grass sand snow mud metal carpet; gap seconds, weight")
def step(r, n=4, gap=0.5, mat="stone", weight=1.0, jitter=0.05):
    out = np.zeros(ns(gap * n + 0.6))
    for i in range(n):
        w = r.uniform(0.8, 1.1)
        m = ns(0.35)
        t = _t(m)
        nz = _w(m, r)
        if mat == "stone":
            x = hp(nz, 1500) * np.exp(-t / 0.012) * 0.8 + modal(0.35, [(220 / weight, 1, .03)], r) * 0.5
        elif mat == "wood":
            x = modal(0.35, [(180 / weight, 1, .05), (320 / weight, .5, .04)], r) + lp(nz, 2500) * np.exp(-t / 0.015) * 0.5
        elif mat == "gravel":
            x = np.zeros(m)
            for _ in range(18):
                _at(x, bp(_w(ns(0.012), r), 1500, 6000, 1) * 1.0, r.uniform(0, 0.12) ** 1.2 * 3, r.uniform(0.2, 1))
            x += lp(nz, 300) * np.exp(-t / 0.03) * 0.5
        elif mat == "grass":
            x = bp(nz, 2000, 7000, 1) * _decay(m, 0.05, 0.01) * 0.35 + lp(nz, 200) * np.exp(-t / 0.04) * 0.8
        elif mat == "sand":
            x = lp(bp(nz, 800, 4500, 1) * _decay(m, 0.08, 0.01), 4000) * 0.7 + lp(nz, 180) * np.exp(-t / 0.04) * 0.5
        elif mat == "snow":
            x = lp(nz, 3000) * _decay(m, 0.14, 0.01) * (0.6 + 0.4 * np.sin(TAU * 80 * t)) * 0.7
        elif mat == "mud":
            x = lp(nz, 600) * _decay(m, 0.1, 0.01) * 0.9
            x[: ns(0.09)] += _bubble(r, 240, 0.09) * 0.5
        elif mat == "metal":
            x = modal(0.35, [(420, 1, .1), (1100, .6, .07), (2300, .4, .05)], r) + hp(nz, 3000) * np.exp(-t / 0.004) * 0.4
        elif mat == "carpet":
            x = lp(nz, 250) * np.exp(-t / 0.04)
        else:
            raise ValueError(f"unknown step material {mat!r}")
        heel = x * w
        toe = np.roll(x, ns(0.075)) * 0.45
        toe[: ns(0.075)] = 0
        _at(out, heel + toe, i * gap + r.normal(0, jitter * gap), 1.0)
    return out


@sfx("hooves", None, "horse clip clop gallop trot walk", "horse hooves; gait = walk | trot | gallop; surface = road | dirt")
def hooves(r, n=8, gap=0.25, gait="trot", surface="road"):
    offs = {"walk": [0], "trot": [0, 0.07], "gallop": [0, 0.09, 0.19]}[gait]
    out = np.zeros(ns(gap * n + 0.6))
    for i in range(n):
        for j, o in enumerate(offs):
            m = ns(0.2)
            t = _t(m)
            if surface == "road":
                x = modal(0.2, [(900, 1, .012), (1700, .6, .008), (420, .5, .03)], r) + lp(_w(m, r), 300) * np.exp(-t / 0.03)
            else:
                x = lp(_w(m, r), 500) * np.exp(-t / 0.04) * 1.2 + modal(0.2, [(160, 1, .04)], r)
            _at(out, x, i * gap + o + r.normal(0, 0.006), r.uniform(0.6, 1.0) * (1 if j == 0 else 0.7))
    return out


@sfx("cloth", 0.5, "fabric rustle cape clothes move", "cloth rustle")
def cloth(r, d=0.5, rough=1.0):
    n = ns(d)
    return bp(_w(n, r), 1500, 7000, 1) * np.clip(0.4 + smooth_noise(n, r, 14.0), 0, 1) ** 1.2 * _swell(n, 0.4, 1.5)


@sfx("crumple", 0.8, "paper foil", "paper crumple")
def crumple(r, d=0.8):
    n = ns(d)
    out = np.zeros(n)
    for _ in range(int(60 * d)):
        _at(out, lp(hp(_w(ns(0.008), r), 1500), 7000) * _decay(ns(0.008), 0.003, 0.0003), r.uniform(0, d * 0.95), r.uniform(0.2, 1.0))
    return out


@sfx("page_turn", 0.5, "book paper flip", "page turn")
def page_turn(r, d=0.5):
    n = ns(d)
    return _norm(_band_sweep(_w(n, r), 2000, 7000, 0.9)) * _swell(n, 0.4, 2) * 0.7 + crumple(r, d)[:n] * 0.3


@sfx("cuckoo", None, "clock bird crazy", "cuckoo call (n times)")
def cuckoo(r, n=1, f1=740.0, f2=587.0):
    out = []
    for _ in range(n):
        for f, d in [(f1, 0.16), (f2, 0.24)]:
            m = ns(d)
            t = _t(m)
            out.append((np.sin(TAU * f * t) + 0.18 * np.sin(TAU * 2 * f * t)) * np.minimum(1, t / 0.01) * np.exp(-t * 6))
            out.append(np.zeros(ns(0.06)))
        out.append(np.zeros(ns(0.25)))
    return np.concatenate(out)


@sfx("snore", None, "sleep asleep", "n snores")
def snore(r, n=2, d=1.3):
    out = []
    for _ in range(n):
        m = ns(d)
        t = _t(m)
        f = 60 + 25 * np.sin(np.pi * t / d)
        buzz = (np.mod(np.cumsum(f) / SR, 1) < 0.3).astype(float)
        x = reson(buzz, 190, 3) * 0.6 + reson(buzz, 620, 4) * 0.3 + lp(_w(m, r), 700) * 0.25
        out.append(lp(x, 900) * np.sin(np.pi * t / d) ** 2)
        out.append(np.zeros(ns(0.35)))
    return np.concatenate(out)


@sfx("heartbeat", None, "pulse tension scared", "n heartbeats (lub-dub)")
def heartbeat(r, n=4, bpm=62.0, strength=1.0):
    gap = 60 / bpm
    out = np.zeros(ns(gap * n + 0.5))
    for i in range(n):
        for off, f, g in ((0.0, 58, 1.0), (0.28, 66, 0.65)):
            m = ns(0.3)
            t = _t(m)
            x = np.sin(phase(f * (1 + 0.5 * np.exp(-t / 0.05)))) * np.exp(-t / 0.09) + lp(_w(m, r), 150) * np.exp(-t / 0.03) * 0.4
            _at(out, x, i * gap + off, g * strength)
    return out


@sfx("clock_tick", None, "tock watch time", "n clock ticks alternating tick / tock")
def clock_tick(r, n=6, gap=1.0):
    out = np.zeros(ns(gap * n + 0.3))
    for i in range(n):
        f = 2800 if i % 2 == 0 else 2200
        m = ns(0.12)
        x = modal(0.12, [(f, 1, .012), (f * 1.9, .4, .007)], r) + hp(_w(m, r), 3000) * _decay(m, 0.002, 0.0003) * 0.4
        _at(out, x, i * gap)
    return out


# ------------------------------------------------------------------ trains, horns, drums
@sfx("steam_hiss", 1.6, "train steam release air", "steam release")
def steam_hiss(r, d=1.6, power=1.0):
    n = ns(d)
    t = _t(n)
    return _norm(hp(_w(n, r), 2500)) * (1 - np.exp(-t / 0.04)) * np.exp(-t / (d * 0.45)) * power


@sfx("chuff", None, "train steam locomotive puff", "n steam-train chuffs; accel < 1 speeds them up")
def chuff(r, n=6, gap=0.35, accel=1.0):
    times, t_ = [], 0.0
    for _ in range(n):
        times.append(t_)
        t_ += gap
        gap *= accel
    out = np.zeros(ns(t_ + 0.5))
    for tm in times:
        m = ns(0.3)
        t = _t(m)
        x = bp(_w(m, r), 300, 1800, 1) * _decay(m, 0.1, 0.012) + np.sin(TAU * 80 * t) * np.exp(-t / 0.05) * 0.6
        _at(out, x, tm, r.uniform(0.8, 1.0))
    return out


@sfx("train_whistle", 1.6, "locomotive horn steam", "steam whistle (two tones)")
def train_whistle(r, d=1.6, f=620.0):
    n = ns(d)
    t = _t(n)
    env = np.minimum(1, t / 0.08) * np.minimum(1, (d - t) / 0.25).clip(0)
    fv = f * (1 + 0.006 * np.sin(TAU * 5.5 * t)) * (1 - 0.04 * np.clip((t - d * 0.7) / (d * 0.3), 0, 1))
    x = np.sin(phase(fv)) + 0.7 * np.sin(phase(fv * 1.26)) + 0.15 * np.sin(phase(fv * 2))
    x += hp(_w(n, r), 3000) * 0.08
    return x * env


@sfx("clatter", 3.0, "train rails wheels track bed joints", "BED: wheels over rail joints; rate = joints per second")
def clatter(r, d=3.0, rate=7.0):
    n = ns(d)
    out = lp(colored(n, r, 2.0), 220) * 0.8
    k = 0.0
    while k < d:
        for o in (0.0, 0.085):
            _at(out, modal(0.15, [(180, 1, .04), (900, .4, .015)], r) + hp(_w(ns(0.15), r), 2000) * _decay(ns(0.15), 0.006) * 0.4, k + o, r.uniform(0.6, 1.0))
        k += 1.0 / rate * r.uniform(0.97, 1.03)
    return out


@sfx("brake_squeal", 1.8, "train metal screech stop", "high metal squeal gliding down")
def brake_squeal(r, d=1.8, f=2600.0):
    n = ns(d)
    t = _t(n)
    nz = _w(n, r)
    x = _band_sweep(nz, f, f * 0.5, 0.06) + 0.5 * _band_sweep(nz, f * 1.5, f * 0.75, 0.06)
    return _norm(x) * _swell(n, 0.35, 1.0) + lp(_w(n, r), 200) * 0.15


@sfx("horn", 1.4, "trumpet brass call", "brass note: f Hz, kind horn | tuba | stab | soft")
def horn(r, d=1.4, f=392.0, kind="horn", vel=0.8):
    return I.brass(f, d, vel, r, kind=kind)


@sfx("fanfare", None, "trumpet heroic announce", "short brass fanfare (midi notes, beats)")
def fanfare(r, notes=(67, 67, 67, 72), beats=(0.5, 0.5, 0.5, 2.0), bpm=110.0):
    q = 60 / bpm
    total = sum(beats) * q + 0.5
    out = np.zeros(ns(total))
    t = 0.0
    for m, b in zip(notes, beats):
        _at(out, I.brass(I.m2f(m), b * q * 0.95, 0.85, r, kind="horn") + 0.5 * I.brass(I.m2f(m - 12), b * q * 0.95, 0.7, r, kind="tuba"), t)
        t += b * q
    return out


@sfx("taiko", 2.2, "war drum timpani low", "deep drum hit: f = pitch")
def taiko(r, d=2.2, f=62.0, vel=0.9):
    return I.timpani(f, vel, r, d) + hp(_w(ns(d), r), 1200) * _decay(ns(d), 0.01) * 0.2


@sfx("war_drums", None, "march drum rhythm", "n drum hits gap seconds apart (alternating pitch)")
def war_drums(r, n=4, gap=0.55, f=62.0):
    out = np.zeros(ns(gap * n + 2.2))
    for i in range(n):
        _at(out, taiko(r, 2.0, f * (1.0 if i % 2 == 0 else 1.12), 0.9 if i % 2 == 0 else 0.7), i * gap)
    return out


@sfx("snare_roll", None, "drum tension", "snare roll of `d` seconds crescendo")
def snare_roll(r, d=1.5, v0=0.3, v1=1.0):
    out = np.zeros(ns(d + 0.5))
    for tm, v in I.snare_roll(0, d, v0, v1, r):
        _at(out, I.snare(v, r, 0.2, buzz=True), tm)
    return out


@sfx("cymbal", 2.4, "crash accent", "cymbal crash")
def cymbal(r, d=2.4, vel=0.8):
    return I.cymbal(vel, r, d)


@sfx("sting_dread", 2.5, "horror dark reveal danger warning", "dark orchestral sting: sub hit + brass cluster")
def sting_dread(r, d=2.5, root=45):
    n = ns(d)
    t = _t(n)
    low = np.sin(TAU * 41 * t) * np.exp(-t * 1.5) * 1.2
    hit = lp(_w(n, r), 900) * np.exp(-t * 6) * 0.8
    stab = I.brass(I.m2f(root), 1.4, 0.9, r, "soft") + I.brass(I.m2f(root + 3), 1.4, 0.9, r, "soft") + I.brass(I.m2f(root + 6), 1.4, 0.8, r, "soft")
    s = low + hit
    s[: len(stab)] += stab * 1.4 * np.exp(-np.arange(len(stab)) / SR * 2)
    return s


@sfx("sting_hit", 1.2, "stab orchestral surprise", "bright orchestral stab (surprise)")
def sting_hit(r, d=1.2, root=60):
    n = ns(d)
    s = sum(I.brass(I.m2f(root + k), 0.7, 0.95, r, "stab") for k in (0, 4, 7, 12))[:n]
    out = np.zeros(n)
    out[: len(s)] = s
    return out + impact(r, d, 0.6)[:n] * 0.5


@sfx("sad_trombone", 3.0, "fail comedy lose wah", "comedic failure: four falling wah notes")
def sad_trombone(r, d=3.0):
    out = np.zeros(ns(d + 0.5))
    t = 0.0
    for m, dur in ((58, 0.55), (57, 0.55), (56, 0.55), (55, 1.2)):
        x = I.brass(I.m2f(m), dur, 0.7, r, "soft", fall=0.5 if m == 55 else 0.0)
        wah = 0.75 + 0.25 * np.sin(TAU * 5 * _t(len(x)))
        _at(out, x * wah, t)
        t += dur
    return out


# ------------------------------------------------------------------ cartoon
@sfx("boing", 0.8, "spring bounce cartoon jump", "cartoon spring")
def boing(r, d=0.8, f0=240.0):
    n = ns(d)
    t = _t(n)
    f = f0 * (1 + 1.1 * np.exp(-t / 0.18) * np.cos(TAU * 9 * t))
    return (np.sin(phase(f)) + 0.35 * np.sin(phase(2 * f))) * np.exp(-t / 0.35) * (1 - np.exp(-t / 0.004))


@sfx("slide_whistle", 0.7, "cartoon up down", "slide whistle f0 -> f1")
def slide_whistle(r, d=0.7, f0=500.0, f1=2000.0):
    n = ns(d)
    t = _t(n)
    f = f0 * (f1 / f0) ** (t / d) * (1 + 0.01 * np.sin(TAU * 6 * t))
    return (np.sin(phase(f)) + hp(_w(n, r), 3000) * 0.04) * np.minimum(1, t / 0.03) * np.minimum(1, (d - t) / 0.06).clip(0)


@sfx("bonk", 0.4, "cartoon head hit wood", "cartoon bonk")
def bonk(r, d=0.4):
    n = ns(d)
    return modal(d, [(330, 1, .08), (540, .4, .05)], r, glide=-0.12, glide_tau=0.05) + hp(_w(n, r), 2000) * _decay(n, 0.004) * 0.3


@sfx("pop", 0.2, "bubble cork", "pop")
def pop(r, d=0.2):
    n = ns(d)
    t = _t(n)
    return np.sin(phase(700 * np.exp(-t / 0.03) + 150)) * np.exp(-t / 0.03) + lp(_w(n, r), 3000) * np.exp(-t / 0.006) * 0.4


@sfx("squeak", 0.25, "cartoon mouse toy", "squeak")
def squeak(r, d=0.25, f=2200.0):
    n = ns(d)
    t = _t(n)
    ff = f * (1 + 0.25 * np.sin(np.pi * t / d))
    return (np.sin(phase(ff)) + 0.3 * np.sin(phase(2 * ff))) * np.sin(np.pi * t / d) ** 0.5


@sfx("splat", 0.5, "wet cartoon slap mud", "wet splat")
def splat(r, d=0.5):
    n = ns(d)
    t = _t(n)
    return lp(_w(n, r), 1500) * np.exp(-t / 0.08) + bp(_w(n, r), 400, 1500, 1) * np.exp(-t / 0.15) * 0.6


@sfx("camera_click", 0.3, "photo shutter", "camera shutter")
def camera_click(r, d=0.3):
    out = np.zeros(ns(d))
    for o, g in ((0.0, 1.0), (0.07, 0.7)):
        m = ns(0.05)
        _at(out, bp(_w(m, r), 1000, 6000, 1) * _decay(m, 0.01, 0.0005) + modal(0.05, [(1800, 0.4, 0.01)], r), o, g)
    return out


@sfx("applause", 3.0, "clap cheer audience", "BED: applause (stereo)")
def applause(r, d=3.0, size=1.0):
    n = ns(d + 0.3)
    out = np.zeros((2, n))
    for _ in range(int(d * 90 * size)):
        m = ns(0.04)
        x = bp(_w(m, r), 900, 4500, 1) * _decay(m, r.uniform(0.008, 0.02), 0.0005)
        th = (r.uniform(-1, 1) + 1) * np.pi / 4
        tm = r.uniform(0, d) ** 0.8 * d ** 0.2
        i = ns(tm)
        a = r.uniform(0.2, 1.0) * min(1.0, tm / 0.5 + 0.3)
        if i + m < n:
            out[0, i:i + m] += x * np.cos(th) * a
            out[1, i:i + m] += x * np.sin(th) * a
    return out


@sfx("alarm", 2.0, "bell siren warning ring", "alarm bell: rapid ringing")
def alarm(r, d=2.0, rate=12.0):
    out = np.zeros(ns(d + 0.3))
    k = 0.0
    while k < d:
        _at(out, clink(r, 0.3, 2000.0) * 1.2 + clink(r, 0.3, 2650.0), k)
        k += 1.0 / rate
    return out
