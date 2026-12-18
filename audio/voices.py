# More synthesized instruments for the mood-driven score (music.py), on top of instruments.py. All own additive / FM / modal synthesis.
# Every function returns mono (n,) or stereo (2, n) at SR; midi -> Hz with instruments.m2f.
import numpy as np
from dsp import SR, TAU, ns, tt, rng, lp, hp, bp, reson, fades, ramp, phase, modal, smooth_noise, pan, colored
import instruments as I


def _t(n):
    return np.arange(n) / SR


# ---------------------------------------------------------------- sustained
def strings(freqs, dur, vel=0.5, r=None, att=0.35, rel=0.7, vib=0.0):
    """string section: detuned saw voices, bright but rounded, bow noise on the attack, optional vibrato (cents depth `vib`)"""
    r = r or rng(0)
    trem = None
    y = I.pad(freqs, dur, vel, r, att=att, rel=rel, warm=2600.0, detune=9.0)
    n = y.shape[1]
    t = _t(n)
    bow = hp(r.standard_normal(n), 2500) * np.exp(-t / 0.08) * 0.02 * vel
    y = y + bow[None, :]
    if vib:
        y = y * (1 + 0.04 * vib / 10 * np.sin(TAU * 5.4 * t))[None, :]
    return y


def choir(freqs, dur, vel=0.5, r=None, att=0.6, rel=0.9):
    """'aah' pad: pad through two vowel formants"""
    r = r or rng(0)
    y = I.pad(freqs, dur, vel, r, att=att, rel=rel, warm=1800.0, detune=6.0)
    return y + 0.9 * reson(y, 700, 5) + 0.6 * reson(y, 1150, 6)


def tremolo_strings(freqs, dur, vel=0.5, r=None, rate=11.0, att=0.5, rel=0.8):
    """high strings with fast bow tremolo (suspense)"""
    r = r or rng(0)
    return I.pad(freqs, dur, vel, r, att=att, rel=rel, warm=3200.0, detune=8.0,
                 trem=lambda t: 0.55 + 0.45 * np.clip(np.sin(TAU * rate * t), -1, 1) ** 2)


def drone(freqs, dur, vel=0.6, r=None, dis=0.0, att=1.2, rel=1.5):
    """low sustained drone: sines + a soft saw, slow swell; dis > 0 adds a semitone-above partial for unease"""
    r = r or rng(0)
    n = ns(dur + rel)
    t = _t(n)
    y = np.zeros(n)
    for f in freqs:
        y += np.sin(TAU * f * t + r.uniform(0, TAU)) + 0.5 * np.sin(TAU * f * 1.4983 * t) + 0.3 * np.sin(TAU * f * 2.0 * 1.002 * t)
        if dis:
            y += dis * 0.5 * np.sin(TAU * f * 1.0595 * t)
    y = lp(y, 700)
    env = np.minimum(1, t / att) * np.where(t > dur, np.clip(1 - (t - dur) / rel, 0, 1), 1)
    swell = 0.8 + 0.2 * np.sin(TAU * 0.09 * t + r.uniform(0, TAU))
    return y * env * swell * vel / max(1, len(freqs)) ** 0.5


def organ(freqs, dur, vel=0.4, r=None, att=0.05, rel=0.3):
    r = r or rng(0)
    n = ns(dur + rel)
    t = _t(n)
    y = np.zeros(n)
    for f in freqs:
        for k, a in ((1, 1.0), (2, 0.6), (3, 0.35), (4, 0.25), (6, 0.12)):
            y += a * np.sin(TAU * f * k * t + r.uniform(0, TAU))
    env = np.minimum(1, t / att) * np.where(t > dur, np.clip(1 - (t - dur) / rel, 0, 1), 1)
    return y * env * vel / len(freqs) ** 0.5 * (1 + 0.04 * np.sin(TAU * 5.5 * t))


# ---------------------------------------------------------------- plucked / struck
def sub(f, dur=0.8, vel=0.8, r=None):
    """round sub bass: sine + a touch of 2nd harmonic"""
    n = ns(dur + 0.1)
    t = _t(n)
    env = np.minimum(1, t / 0.012) * np.exp(-t / (dur * 0.6))
    return (np.sin(TAU * f * t) + 0.25 * np.sin(TAU * 2 * f * t)) * env * vel


def keys(f, dur=1.2, vel=0.6, r=None):
    """soft electric-piano (2-operator FM): warm tine with a mellow decay"""
    r = r or rng(0)
    n = ns(dur)
    t = _t(n)
    idx = (1.6 * vel + 0.4) * np.exp(-t / 0.35)
    y = np.sin(TAU * f * t + idx * np.sin(TAU * f * t)) * np.exp(-t / 0.9)
    y += 0.25 * np.sin(TAU * f * 14 * t) * np.exp(-t / 0.02) * vel
    return fades(y * vel * 0.8 * (1 - np.exp(-t / 0.002)), 0.0005, 0.08)


def harp(f, vel=0.6, r=None, dur=1.8):
    """harp / nylon pluck: long decay, mellow"""
    r = r or rng(0)
    return I.pluck(f, vel, r, dur, bright=0.25, pos=0.2)


def marimba(f, vel=0.6, r=None, dur=0.9):
    r = r or rng(0)
    t = tt(dur)
    y = modal(dur, [(f, 1.0, 0.30), (f * 3.99, 0.28, 0.06), (f * 9.9, 0.06, 0.02)], r)
    y += lp(r.standard_normal(len(t)), 1500) * np.exp(-t / 0.004) * 0.15 * vel
    return fades(y * vel, 0.0005, 0.05)


def stac(f, dur=0.14, vel=0.6, r=None):
    """short bowed string (staccato / spiccato) for ostinatos"""
    r = r or rng(0)
    n = ns(dur + 0.08)
    t = _t(n)
    K = max(1, int(min(24, 5000 / f)))
    y = sum(np.sin(TAU * f * k * t + r.uniform(0, TAU)) / k ** 1.1 for k in range(1, K + 1))
    env = np.minimum(1, t / 0.012) * np.exp(-t / (dur * 0.7))
    return y * env * vel * 0.5 + hp(r.standard_normal(n), 3000) * np.exp(-t / 0.01) * 0.04 * vel


def flute(f, dur=0.6, vel=0.6, r=None):
    return I.fife(f, dur, vel * 0.8, r)


# ---------------------------------------------------------------- drums
def kick(vel=0.9, r=None, dur=0.35):
    r = r or rng(0)
    n = ns(dur)
    t = _t(n)
    f = 48 + 100 * np.exp(-t / 0.025)
    return (np.sin(phase(f)) * np.exp(-t / 0.13) + 0.2 * lp(r.standard_normal(n), 2500) * np.exp(-t / 0.004)) * vel


def tom(f=110.0, vel=0.8, r=None, dur=0.6):
    r = r or rng(0)
    n = ns(dur)
    t = _t(n)
    fr = f * (1 + 0.6 * np.exp(-t / 0.04))
    return (np.sin(phase(fr)) * np.exp(-t / 0.2) + lp(r.standard_normal(n), 1500) * np.exp(-t / 0.01) * 0.3) * vel


def hat(vel=0.5, r=None, open_=False):
    r = r or rng(0)
    d = 0.3 if open_ else 0.06
    n = ns(d)
    t = _t(n)
    return hp(r.standard_normal(n), 7000, 2) * np.exp(-t / (0.12 if open_ else 0.018)) * vel * 0.5


def shaker(vel=0.5, r=None):
    r = r or rng(0)
    n = ns(0.12)
    t = _t(n)
    return bp(r.standard_normal(n), 4500, 12000, 1) * np.sin(np.pi * np.clip(t / 0.1, 0, 1)) ** 1.5 * vel * 0.5


def woodblock(vel=0.6, r=None, f=900.0):
    r = r or rng(0)
    return fades(modal(0.12, [(f, 1, .025), (f * 1.9, .4, .012)], r) * vel, 0.0003, 0.02)


def clap(vel=0.7, r=None):
    r = r or rng(0)
    n = ns(0.25)
    t = _t(n)
    burst = sum(np.exp(-np.clip(t - k * 0.011, 0, None) / 0.004) * (t >= k * 0.011) for k in range(3))
    return bp(r.standard_normal(n), 900, 3500, 1) * (burst * 0.6 + np.exp(-t / 0.08) * 0.5) * vel * 0.6


def taiko_hit(f=60.0, vel=0.9, r=None):
    return I.timpani(f, vel, r or rng(0), 1.8)
