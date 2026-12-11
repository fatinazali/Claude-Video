"""Synthesize an original 120 BPM tropical-house style track that follows the edit.

usage: python3 make_music.py OUT.wav
Sections (seconds): 0-4 intro+riser | 4 DROP | 8 title hit | 10-26 day 1 |
26-46 day 2 (+lead) | 46-56 day 3 (lighter) | 56-62 outro.
"""
import os
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.dirname(__file__))
from edl import BPM, DROP, FREEZE, IMPACTS, RISERS, SECTIONS, TOTAL, WHIPS, timeline  # noqa: E402

SR = 48000
BEAT = 60 / BPM
BAR = BEAT * 4
N = int((TOTAL + 1.5) * SR)
rng = np.random.default_rng(7)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lp(x, fc, order=2):
    return sosfilt(butter(order, fc, "low", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return sosfilt(butter(order, fc, "high", fs=SR, output="sos"), x)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], "band", fs=SR, output="sos"), x)


def place(buf, sig, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def saw(f, n, phase=0.0):
    t = np.arange(n) / SR
    return 2 * ((f * t + phase) % 1.0) - 1


# ---------------------------------------------------------------- instruments
def kick():
    n = int(0.45 * SR); t = np.arange(n) / SR
    f = 44 + 120 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t / 0.22)
    s[: int(0.004 * SR)] += rng.uniform(-0.5, 0.5, int(0.004 * SR))
    return np.tanh(1.6 * s)


def clap():
    n = int(0.35 * SR); t = np.arange(n) / SR
    env = np.zeros(n)
    for k, d in enumerate([0, 0.011, 0.022]):
        m = t >= d
        env[m] += np.exp(-(t[m] - d) / (0.008 if k < 2 else 0.12))
    return bp(rng.uniform(-1, 1, n), 900, 2600) * env * 1.6


def hat(open_=False):
    n = int((0.25 if open_ else 0.06) * SR); t = np.arange(n) / SR
    return hp(rng.uniform(-1, 1, n), 7000, 4) * np.exp(-t / (0.09 if open_ else 0.018))


def rim():
    n = int(0.08 * SR); t = np.arange(n) / SR
    return (bp(rng.uniform(-1, 1, n), 1800, 4000) * 0.6 + np.sin(2 * np.pi * 820 * t)) * np.exp(-t / 0.015)


def pluck(m, dur=0.3):
    n = int(dur * SR); t = np.arange(n) / SR
    f = mtof(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
    return s * np.exp(-t / 0.11) * np.minimum(1, t / 0.002)


def bass_note(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    s = lp(saw(mtof(m), n) + 0.5 * saw(mtof(m) * 1.005, n), 380, 4)
    s += 0.6 * np.sin(2 * np.pi * mtof(m) * t)
    env = np.minimum(1, t / 0.005) * np.exp(-t / (dur * 0.7))
    return np.tanh(1.5 * s * env)


def pad_chord(notes, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for m in notes:
        for det in (-0.08, 0.0, 0.08):
            s += saw(mtof(m + det), n, rng.random())
    s = lp(s / (3 * len(notes)), 1600, 2)
    env = np.minimum(1, t / 0.35) * np.minimum(1, (dur - t) / 0.3).clip(0, 1)
    return s * env


def lead_note(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t / 0.2)
    ph = 2 * np.pi * np.cumsum(mtof(m) * vib) / SR
    s = np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.18 * np.sin(3 * ph)
    env = np.minimum(1, t / 0.01) * np.exp(-t / 0.5) * np.minimum(1, (dur - t) / 0.03).clip(0, 1)
    return s * env


def riser(dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.uniform(-1, 1, n)
    out = np.zeros(n)
    blocks = 40
    for b in range(blocks):
        a, z = b * n // blocks, (b + 1) * n // blocks
        fc = 400 * (18 ** (b / blocks))
        out[a:z] = bp(x[max(0, a - 2000):z], fc * 0.7, min(fc * 1.6, 20000))[-(z - a):]
    tone = np.sin(2 * np.pi * np.cumsum(200 * 4 ** (t / dur)) / SR) * 0.25
    return (out + tone) * (t / dur) ** 2


def impact():
    n = int(2.0 * SR); t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(38 + 60 * np.exp(-t / 0.08)) / SR) * np.exp(-t / 0.7)
    crash = hp(rng.uniform(-1, 1, n), 3000) * np.exp(-t / 0.6) * 0.35
    return np.tanh(1.3 * boom) + crash


def whoosh(dur=0.36):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.uniform(-1, 1, n)
    out = np.zeros(n)
    blocks = 24
    for b in range(blocks):
        a, z = b * n // blocks, (b + 1) * n // blocks
        ph = b / blocks
        fc = 500 + 5000 * np.sin(np.pi * ph)
        out[a:z] = bp(x[max(0, a - 1000):z], fc * 0.6, min(fc * 1.5, 20000))[-(z - a):]
    return out * np.sin(np.pi * t / dur) ** 2


def shutter():
    n = int(0.16 * SR); t = np.arange(n) / SR
    out = np.zeros(n)
    for d in (0.0, 0.07):
        m = t >= d
        out[m] += hp(rng.uniform(-1, 1, m.sum()), 2500) * np.exp(-(t[m] - d) / 0.008)
        out[m] += np.sin(2 * np.pi * 1800 * (t[m] - d)) * np.exp(-(t[m] - d) / 0.004) * 0.5
    return out


def downlifter(dur):
    return riser(dur)[::-1] * 0.7


def reverb(x, secs=1.8, mix=0.25):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = rng.uniform(-1, 1, n) * np.exp(-t / (secs / 5))
    ir = lp(ir, 6000)
    ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
    return x * (1 - mix) + wet * mix * 2.5


def delay(x, secs, fb=0.35, mix=0.3):
    d = int(secs * SR); y = x.copy()
    for k in range(1, 5):
        y[d * k:] += x[: len(x) - d * k] * (fb ** k) * (mix / fb)
    return y


# ---------------------------------------------------------------- arrangement
# Am  F  C  G  (vi IV I V)
CHORDS = [
    dict(root=45, pad=[57, 60, 64], arp=[69, 72, 76, 72]),
    dict(root=41, pad=[57, 60, 65], arp=[69, 72, 77, 72]),
    dict(root=48, pad=[55, 60, 64], arp=[67, 72, 76, 72]),
    dict(root=43, pad=[55, 59, 62], arp=[67, 71, 74, 71]),
]
LEAD = [  # (beat offset in a 4-bar phrase, midi, beats)
    (0, 76, 1.5), (1.5, 74, 0.5), (2, 72, 1), (3, 69, 1),
    (4, 72, 1.5), (5.5, 74, 0.5), (6, 76, 2),
    (8, 79, 1.5), (9.5, 76, 0.5), (10, 74, 1), (11, 72, 1),
    (12, 74, 1.5), (13.5, 72, 0.5), (14, 71, 2),
]


def section(t):
    for a, b, name in SECTIONS:
        if a <= t < b:
            return name
    return "outro"


def section_start(t):
    for a, b, name in SECTIONS:
        if a <= t < b:
            return a
    return 0.0


drums = np.zeros(N); bass = np.zeros(N); pads = np.zeros(N)
plucks = np.zeros(N); lead = np.zeros(N); fx = np.zeros(N)
side = np.ones(N)  # sidechain gain curve

K, C = kick(), clap()
n_beats = int(TOTAL / BEAT)
for b in range(n_beats):
    t = b * BEAT
    sec = section(t + 1e-6)
    bar = int(t // BAR); bib = b % 4
    ch = CHORDS[bar % 4]

    four = sec in ("drop", "main", "main2", "light")
    if four or (sec == "title" and bib == 0):
        place(drums, K, t, 0.75)
        i = int(t * SR); m = min(N - i, int(0.3 * SR))
        side[i:i + m] = np.minimum(side[i:i + m], 1 - 0.65 * np.exp(-np.arange(m) / SR / 0.09))
    if sec in ("drop", "main", "main2") and bib in (1, 3):
        place(drums, C, t, 0.55)
    if sec == "light" and bib in (1, 3):
        place(drums, rim(), t, 0.35)
    if sec in ("drop", "main", "main2", "light"):
        place(drums, hat(open_=(sec == "main2")), t + BEAT / 2, 0.22 if sec != "light" else 0.14)
        if sec == "main2":
            place(drums, hat(), t + BEAT / 4, 0.08); place(drums, hat(), t + 3 * BEAT / 4, 0.08)

    # bass: offbeat eighths (tropical bounce)
    if sec in ("drop", "main", "main2", "light"):
        place(bass, bass_note(ch["root"] - 12 + 12, BEAT * 0.45), t + BEAT / 2, 0.55)
        if bib == 0:
            place(bass, bass_note(ch["root"], BEAT * 0.4), t, 0.4)

    # plucky arp in 16ths
    if sec != "title":
        for k in range(4):
            g = {"intro": 0.10, "outro": 0.12, "light": 0.16}.get(sec, 0.15)
            place(plucks, pluck(ch["arp"][(bib * 4 + k) % 4] + (12 if (b % 8 == 7 and k == 3) else 0)), t + k * BEAT / 4, g)

for bar in range(int(TOTAL / BAR)):
    t = bar * BAR
    ch = CHORDS[bar % 4]
    sec = section(t + 1e-6)
    g = {"intro": 0.55, "title": 0.6, "outro": 0.6}.get(sec, 0.35)
    place(pads, pad_chord(ch["pad"], BAR + 0.3), t, g)
    if sec == "main2":
        s0 = section_start(t)
        phrase_t0 = s0 + ((t - s0) // (4 * BAR)) * 4 * BAR
        if abs(t - phrase_t0) < 1e-6:
            for off, m, ln in LEAD:
                if section(phrase_t0 + off * BEAT) == "main2":
                    place(lead, lead_note(m, ln * BEAT), phrase_t0 + off * BEAT, 0.16)

# FX: risers into each section hit, impacts on hits
for hit, rlen in RISERS:
    place(fx, riser(rlen), hit - rlen, 0.35)
for hit, g in IMPACTS:
    place(fx, impact(), hit, g)
for w in WHIPS:
    place(fx, whoosh(), w - 0.18, 0.5)
for seg in timeline():
    if seg["tag"].startswith("freeze:"):
        place(fx, shutter(), seg["end"] - FREEZE, 0.6)
if any(name == "title" for _, _, name in SECTIONS) and TOTAL > 40:
    place(fx, downlifter(1.6), [a for a, _, n in SECTIONS if n == "title"][0] + 0.05, 0.25)

# ---------------------------------------------------------------- mix
pads = reverb(pads, 2.5, 0.35) * side
plucks = reverb(delay(plucks, BEAT * 0.75, 0.4, 0.35), 1.6, 0.25) * (0.5 + 0.5 * side)
lead = reverb(delay(lead, BEAT * 0.75, 0.35, 0.3), 2.0, 0.3)
bass = bass * side
drums = drums + reverb(drums, 1.0, 0.08) * 0.1

mix = drums * 0.9 + bass * 0.8 + pads * 0.55 + plucks * 0.7 + lead * 0.6 + reverb(fx, 2.0, 0.3) * 0.8
mix = hp(mix, 28)

# intro: lowpass-filtered feel for the first 4s, outro fade
t = np.arange(N) / SR
intro_lp = lp(mix, 900)
w = np.clip((t - (DROP - 0.5)) / 0.5, 0, 1)
mix = intro_lp * (1 - w) + mix * w
mix *= np.clip((TOTAL + 0.5 - t) / (3.5 if TOTAL > 40 else 2.4 if TOTAL > 25 else 1.6), 0, 1)

mix = np.tanh(mix * 0.8) / np.tanh(0.8)
mix /= np.max(np.abs(mix)) / 0.89
stereo = np.stack([mix, np.roll(mix, 240)], 1)
pcm = (stereo * 32767).astype(np.int16)
with wave.open(sys.argv[1], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes(pcm.tobytes())
print("music written", sys.argv[1], f"{N / SR:.1f}s")
