"""Second cinematic score: guzheng-style plucked melody (Karplus-Strong) over warm pads,
a heartbeat pulse and taiko swells. D major pentatonic, I-V-vi-IV.

usage: CUT=30c python3 make_music_zither.py OUT.wav
Bars are 2 s and start at t = 1, 3, 5, ... so every cut lands on a downbeat.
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
rng = np.random.default_rng(23)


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


def zither(m, vel=0.6, dur=2.5):
    """Karplus-Strong plucked string, computed one period at a time (vectorised)."""
    f = mtof(m)
    L = max(2, int(round(SR / f)))
    n = int(dur * SR)
    y = np.zeros(n + L + 1)
    y[:L] = rng.uniform(-1, 1, L) * vel
    y[:L] = lp(y[:L], 2500 + 5000 * vel, 1)
    decay = 0.996 if m < 70 else 0.993
    for a in range(L, n + L, L):
        z = min(a + L, n + L + 1)
        prev = y[a - L:z - L]
        prev2 = y[a - L - 1:z - L - 1] if a - L - 1 >= 0 else np.concatenate([[0], y[a - L:z - L - 1]])
        y[a:z] = 0.5 * (prev + prev2[:len(prev)]) * decay
    out = y[:n]
    t = np.arange(n) / SR
    # gentle vibrato-like shimmer typical of a pressed guzheng string
    out = out * (1 + 0.08 * np.sin(2 * np.pi * 5.5 * t) * np.clip((t - 0.25) / 0.3, 0, 1))
    return hp(out, 90)


def felt_piano(m, vel=0.4, dur=3.5):
    n = int(dur * SR); t = np.arange(n) / SR
    f0 = mtof(m)
    s = np.zeros(n)
    for k in range(1, 6):
        s += np.sin(2 * np.pi * k * f0 * t + rng.random()) / k ** 1.6 * np.exp(-t * (1.0 + 0.7 * k))
    return lp(s * np.minimum(1, t / 0.006), 1400) * vel


def pad(notes, dur, att=1.0, rel=1.0, cutoff=1500):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for m in notes:
        for det in (-0.1, 0.0, 0.1):
            ph = mtof(m + det) * t + rng.random()
            s += 2 * (ph % 1.0) - 1
    s = lp(s / (3 * len(notes)), cutoff, 2)
    env = np.minimum(1, t / att) * np.clip((dur - t) / rel, 0, 1)
    return s * env


def sub(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * mtof(m) * t) * np.minimum(1, t / 0.05) * np.clip((dur - t) / 0.3, 0, 1)


def heartbeat():
    n = int(0.35 * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(48 + 50 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.12)


def taiko(g=1.0):
    n = int(1.8 * SR); t = np.arange(n) / SR
    body = np.sin(2 * np.pi * np.cumsum(70 + 60 * np.exp(-t / 0.04)) / SR) * np.exp(-t / 0.45)
    skin = lp(rng.uniform(-1, 1, n), 900) * np.exp(-t / 0.05) * 0.8
    return np.tanh(1.5 * (body + skin)) * g


def chime_rise(dur):
    n = int(dur * SR); t = np.arange(n) / SR
    return hp(rng.uniform(-1, 1, n), 5000) * (t / dur) ** 3 * 0.4


def reverb(x, secs=3.0, mix=0.4):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = lp(rng.uniform(-1, 1, n) * np.exp(-t / (secs / 5.5)), 6000)
    ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n
    nfft = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
    return x * (1 - mix) + wet * mix * 2.2


def delay(x, secs, fb=0.35, mix=0.3):
    d = int(secs * SR); y = x.copy()
    for k in range(1, 5):
        y[d * k:] += x[: len(x) - d * k] * (fb ** k) * (mix / fb)
    return y


CH = {
    "D": dict(root=38, pad=[62, 66, 69], motif=[74, 78, 81, 78], hold=86),
    "A": dict(root=45, pad=[61, 64, 69], motif=[76, 81, 83, 81], hold=76),
    "Bm": dict(root=47, pad=[62, 66, 71], motif=[78, 83, 86, 83], hold=78),
    "G": dict(root=43, pad=[62, 67, 71], motif=[71, 74, 78, 74], hold=74),
}
PROG = ["D", "A", "Bm", "G"] * 3 + ["G", "A", "D"]
PENTA = [62, 64, 66, 69, 71, 74, 76, 78, 81, 83, 86, 88, 90]

zi = np.zeros(N); pn = np.zeros(N); pd = np.zeros(N); lo = np.zeros(N); dr = np.zeros(N); fx = np.zeros(N)

place(pd, pad([50, 62, 69], 1.8, att=1.3, rel=0.5), 0.0, 0.4)
place(zi, zither(86, 0.35, 3.0), 0.55, 0.5)  # first shimmer before the downbeat

for b, name in enumerate(PROG):
    t0 = 1.0 + b * BAR
    ch = CH[name]
    last = b == len(PROG) - 1
    peak = b >= 12
    # zither motif: four eighths then a held note
    if not last:
        for k, m in enumerate(ch["motif"]):
            place(zi, zither(m + (12 if peak and k % 2 else 0), 0.55 + 0.1 * (k == 0)), t0 + k * BEAT / 2)
        place(zi, zither(ch["hold"], 0.6, 3.0), t0 + 2 * BEAT)
        if b >= 8:  # ascending 16th run into the next bar
            run = [p for p in PENTA if p >= ch["hold"]][:4]
            for k, m in enumerate(run):
                place(zi, zither(m, 0.4 + 0.05 * k, 1.2), t0 + 3 * BEAT + k * BEAT / 4)
    else:
        for k, m in enumerate(PENTA[3:]):  # final glissando up the scale
            place(zi, zither(m, 0.45, 3.5), t0 + k * 0.045)
    # felt piano chords
    for k, m in enumerate(ch["pad"]):
        place(pn, felt_piano(m - 12, 0.35, 3.5), t0 + k * 0.02)
    # pads, sub, pulse
    if b >= 4:
        dur = BAR + (3.0 if last else 0.6)
        place(pd, pad(ch["pad"] + ([ch["pad"][0] + 12] if peak else []), dur, att=0.6,
                      cutoff=2200 if peak else 1500), t0, 0.35 if b < 8 else 0.5)
        place(lo, sub(ch["root"], dur), t0, 0.45)
        if not last:
            for beat in (0, 0.75, 2, 2.75):
                place(dr, heartbeat(), t0 + beat * BEAT, 0.55 if b >= 8 else 0.4)
    if b >= 8 and not last:
        place(dr, taiko(), t0, 0.45 if not peak else 0.65)
        if peak:
            place(dr, taiko(0.6), t0 + 3 * BEAT, 0.5)
place(fx, lp(chime_rise(2.0), 9000), 25.0 - 2.0, 0.25)
place(dr, taiko(), 29.0, 0.6)

mix = reverb(delay(zi, 0.375, 0.3, 0.25), 3.0, 0.38) * 0.75 + reverb(pn, 2.5, 0.35) * 0.6 \
    + reverb(pd, 3.5, 0.45) * 0.7 + lo * 0.6 + reverb(dr, 1.8, 0.2) * 0.85 + reverb(fx, 2.5, 0.4) * 0.6
mix = hp(mix, 30)
t = np.arange(N) / SR
mix *= np.clip((TOTAL + 0.8 - t) / 2.5, 0, 1)
mix = np.tanh(mix * 0.9) / np.tanh(0.9)
mix /= np.max(np.abs(mix)) / 0.89
stereo = np.stack([mix, np.roll(mix, 280)], 1)
with wave.open(sys.argv[1], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes((stereo * 32767).astype(np.int16).tobytes())
print("score written", sys.argv[1], f"{N / SR:.1f}s")
