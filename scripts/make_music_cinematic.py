"""Cinematic piano + strings score for the 30 s film-theme cut (CUT=30c).

usage: CUT=30c python3 make_music_cinematic.py OUT.wav
Bars are 2 s long and start at t = 1, 3, 5, ... so every cut in the edit lands on a downbeat.
  0-1   string swell
  1-9   solo piano, quarter-note arpeggios
  9-17  + strings and cello
  17-25 + moving eighths, melody, low hits
  25-29 peak
  29-   resolve on C major and ring out
"""
import os
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.dirname(__file__))
from edl import TOTAL  # noqa: E402

SR = 48000
BAR, BEAT = 2.0, 0.5
N = int((TOTAL + 2.0) * SR)
rng = np.random.default_rng(11)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def lp(x, fc, order=2):
    return sosfilt(butter(order, fc, "low", fs=SR, output="sos"), x)


def hp(x, fc, order=2):
    return sosfilt(butter(order, fc, "high", fs=SR, output="sos"), x)


def place(buf, sig, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf) or i < 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def saw(f, n, phase=0.0, vib=None):
    t = np.arange(n) / SR
    if vib is None:
        return 2 * ((f * t + phase) % 1.0) - 1
    ph = np.cumsum(f * vib) / SR + phase
    return 2 * (ph % 1.0) - 1


def piano(m, vel=0.6, dur=3.5):
    n = int(dur * SR); t = np.arange(n) / SR
    f0 = mtof(m)
    B = 0.0004
    s = np.zeros(n)
    for k in range(1, 9):
        fk = k * f0 * np.sqrt(1 + B * k * k)
        if fk > 12000:
            break
        decay = 0.9 + 0.55 * k + f0 / 400
        s += np.sin(2 * np.pi * fk * t + rng.random()) * (1 / k ** 1.25) * np.exp(-t * decay)
    s += 0.3 * np.sin(2 * np.pi * f0 * t) * np.exp(-t * 0.6)  # long body
    env = np.minimum(1, t / 0.003)
    bright = 1200 + 4000 * vel
    return lp(s * env, bright) * vel


def strings(notes, dur, att=0.8, rel=0.9, cutoff=2200):
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.0035 * np.sin(2 * np.pi * 5.2 * t + rng.random() * 6)
    s = np.zeros(n)
    for m in notes:
        for det in (-0.12, -0.05, 0.0, 0.05, 0.12):
            s += saw(mtof(m + det), n, rng.random(), vib)
    s = lp(s / (5 * len(notes)), cutoff, 2)
    s = hp(s, 120)
    env = np.minimum(1, t / att) * np.clip((dur - t) / rel, 0, 1)
    return s * env


def cello(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.003 * np.sin(2 * np.pi * 4.8 * t)
    s = lp(saw(mtof(m), n, 0, vib) + 0.5 * saw(mtof(m) * 1.003, n, 0.3, vib), 700, 2)
    env = np.minimum(1, t / 0.4) * np.clip((dur - t) / 0.6, 0, 1)
    return s * env


def boom(g=1.0):
    n = int(2.5 * SR); t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(42 + 40 * np.exp(-t / 0.06)) / SR) * np.exp(-t / 0.9)
    skin = lp(rng.uniform(-1, 1, n), 400) * np.exp(-t / 0.15) * 0.6
    return np.tanh(1.4 * (body + skin)) * g


def swell(dur):
    """Reverse-cymbal style rise into a downbeat."""
    n = int(dur * SR); t = np.arange(n) / SR
    x = hp(rng.uniform(-1, 1, n), 3000)
    return x * (t / dur) ** 3 * 0.5


def reverb(x, secs=3.2, mix=0.4):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = lp(rng.uniform(-1, 1, n) * np.exp(-t / (secs / 5.5)), 5000)
    ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
    return x * (1 - mix) + wet * mix * 2.2


CH = {
    "Am": dict(root=45, pad=[57, 60, 64], arp=[57, 64, 69, 72]),
    "F": dict(root=41, pad=[57, 60, 65], arp=[53, 60, 65, 69]),
    "C": dict(root=48, pad=[55, 60, 64], arp=[55, 64, 67, 72]),
    "G": dict(root=43, pad=[55, 59, 62], arp=[55, 62, 67, 71]),
}
PROG = ["Am", "F", "C", "G"] * 3 + ["F", "G", "C"]
MELODY = {  # bar index -> [(beat, midi, beats)]
    8: [(0, 76, 2), (2, 72, 2)], 9: [(0, 72, 1), (1, 77, 3)],
    10: [(0, 79, 2), (2, 76, 2)], 11: [(0, 74, 2), (2, 71, 2)],
    12: [(0, 77, 2), (2, 81, 2)], 13: [(0, 79, 3), (3, 74, 1)], 14: [(0, 76, 4)],
}

pno = np.zeros(N); strg = np.zeros(N); low = np.zeros(N); fx = np.zeros(N)

place(strg, strings([45, 57, 64], 1.6, att=1.2, rel=0.4), 0.0, 0.35)  # 0-1 swell

for b, name in enumerate(PROG):
    t0 = 1.0 + b * BAR
    ch = CH[name]
    last = b == len(PROG) - 1
    # piano
    if b < 8:
        for k in range(4):
            place(pno, piano(ch["arp"][k], 0.42 + 0.05 * (k == 0)), t0 + k * BEAT)
        place(pno, piano(ch["root"], 0.4, 4.0), t0)
    elif not last:
        for k in range(8):
            m = ch["arp"][k % 4] + (12 if k >= 4 and b >= 12 else 0)
            place(pno, piano(m, 0.36 + 0.08 * (k % 4 == 0)), t0 + k * BEAT / 2)
        place(pno, piano(ch["root"], 0.5, 4.0), t0)
    else:
        for m, d in zip([36, 48, 55, 60, 64, 67, 72], range(7)):
            place(pno, piano(m, 0.55, 6.0), t0 + d * 0.06)
    for beat, m, ln in MELODY.get(b, []):
        place(pno, piano(m, 0.62, ln * BEAT + 2.5), t0 + beat * BEAT)
    # strings / cello
    if b >= 4:
        g = 0.32 if b < 8 else 0.45 if b < 12 else 0.6
        notes = ch["pad"] + ([ch["pad"][-1] + 12] if b >= 12 else [])
        dur = BAR + (3.0 if last else 0.5)
        place(strg, strings(notes, dur, att=0.5 if b > 4 else 1.2, cutoff=2600 if b >= 12 else 2000), t0, g)
        place(low, cello(ch["root"], dur), t0, 0.35 if b < 12 else 0.5)
    # hits
    if b >= 8 and not last:
        place(fx, boom(), t0, 0.35 if b < 12 else 0.6)
place(fx, swell(2.0), 25.0 - 2.0, 0.5)
place(fx, swell(1.5), 29.0 - 1.5, 0.35)
place(fx, boom(), 29.0, 0.5)

mix = reverb(pno, 2.8, 0.35) * 0.9 + reverb(strg, 3.5, 0.45) * 0.8 + reverb(low, 2.5, 0.3) * 0.7 \
    + reverb(fx, 3.0, 0.3) * 0.8
mix = hp(mix, 30)
t = np.arange(N) / SR
mix *= np.clip((TOTAL + 0.8 - t) / 2.5, 0, 1)
mix = np.tanh(mix * 0.9) / np.tanh(0.9)
mix /= np.max(np.abs(mix)) / 0.89
stereo = np.stack([mix, np.roll(mix, 300)], 1)
with wave.open(sys.argv[1], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes((stereo * 32767).astype(np.int16).tobytes())
print("score written", sys.argv[1], f"{N / SR:.1f}s")
