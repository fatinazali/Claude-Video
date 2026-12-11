"""Original upbeat 'viral reel' style track: vocal-chop hook (formant synth), snaps, claps,
bouncy bass, sidechained chords and a big drop. 120 BPM, F-G-Em-Am (IV-V-iii-vi in C).

usage: CUT=30c python3 make_music_viral.py OUT.wav
Bars are 2 s and start at t = 1, 3, 5, ... so every cut lands on a downbeat.
  0-1 pickup | 1-9 verse | 9-17 build (snare roll + riser) | 17-29 drop | 29- end hit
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
N = int((TOTAL + 1.5) * SR)
rng = np.random.default_rng(42)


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
    if i >= len(buf) or i < 0:
        return
    j = min(len(buf), i + len(sig))
    buf[i:j] += sig[: j - i] * gain


def saw_ph(freq_arr):
    ph = np.cumsum(freq_arr) / SR
    return 2 * (ph % 1.0) - 1


# ---------------------------------------------------------------- instruments
def kick():
    n = int(0.4 * SR); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * np.cumsum(48 + 130 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.2)
    return np.tanh(2.0 * s)


def clap():
    n = int(0.3 * SR); t = np.arange(n) / SR
    env = np.zeros(n)
    for k, d in enumerate([0, 0.01, 0.02]):
        m = t >= d
        env[m] += np.exp(-(t[m] - d) / (0.007 if k < 2 else 0.1))
    return bp(rng.uniform(-1, 1, n), 1000, 3000) * env * 1.7


def snap():
    n = int(0.12 * SR); t = np.arange(n) / SR
    return bp(rng.uniform(-1, 1, n), 2000, 6000) * np.exp(-t / 0.012) * 1.6


def snare():
    n = int(0.2 * SR); t = np.arange(n) / SR
    return (bp(rng.uniform(-1, 1, n), 1500, 7000) * np.exp(-t / 0.05)
            + 0.5 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04))


def hat():
    n = int(0.05 * SR); t = np.arange(n) / SR
    return hp(rng.uniform(-1, 1, n), 8000, 4) * np.exp(-t / 0.015)


VOWELS = {  # formant centre frequencies and gains
    "oh": [(450, 1.0), (800, 0.6), (2830, 0.15)],
    "ah": [(800, 1.0), (1150, 0.7), (2900, 0.2)],
    "ee": [(300, 1.0), (2300, 0.5), (3000, 0.3)],
}


def chop(m, vowel="oh", dur=0.22):
    """Pitched vocal-chop: glottal-ish saw through vowel formant filters, tiny scoop up."""
    n = int(dur * SR); t = np.arange(n) / SR
    f = mtof(m) * (1 - 0.04 * np.exp(-t / 0.025)) * (1 + 0.006 * np.sin(2 * np.pi * 6 * t))
    src = saw_ph(f) + 0.3 * saw_ph(f * 2.001)
    out = np.zeros(n)
    for fc, g in VOWELS[vowel]:
        out += bp(src, fc * 0.85, fc * 1.15) * g
    env = np.minimum(1, t / 0.008) * np.clip((dur - t) / 0.06, 0, 1)
    return out * env * 2.2


def bass(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    s = lp(saw_ph(np.full(n, mtof(m))), 500, 3) + 0.7 * np.sin(2 * np.pi * mtof(m) * t)
    return np.tanh(1.8 * s * np.minimum(1, t / 0.004) * np.exp(-t / (dur * 0.8)))


def stab(notes, dur=0.22, cutoff=3000):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for m in notes:
        for det in (-0.12, 0.0, 0.12):
            s += saw_ph(np.full(n, mtof(m + det)))
    s = lp(s / (3 * len(notes)), cutoff, 2)
    return s * np.minimum(1, t / 0.003) * np.exp(-t / 0.09)


def supersaw(notes, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    s = np.zeros(n)
    for m in notes:
        for det in (-0.2, -0.1, 0.0, 0.1, 0.2):
            s += saw_ph(np.full(n, mtof(m + det))) * (0.7 + 0.3 * rng.random())
    s = lp(s / (5 * len(notes)), 4500, 2)
    return s * np.minimum(1, t / 0.01) * np.clip((dur - t) / 0.05, 0, 1)


def riser(dur):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.uniform(-1, 1, n); out = np.zeros(n); blocks = 30
    for b in range(blocks):
        a, z = b * n // blocks, (b + 1) * n // blocks
        fc = 500 * (16 ** (b / blocks))
        out[a:z] = bp(x[max(0, a - 2000):z], fc * 0.7, min(fc * 1.6, 20000))[-(z - a):]
    return out * (t / dur) ** 2


def impact():
    n = int(1.5 * SR); t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(40 + 70 * np.exp(-t / 0.07)) / SR) * np.exp(-t / 0.6)
    return np.tanh(1.4 * boom) + hp(rng.uniform(-1, 1, n), 4000) * np.exp(-t / 0.4) * 0.3


def reverb(x, secs=1.6, mix=0.25):
    n = int(secs * SR); t = np.arange(n) / SR
    ir = lp(rng.uniform(-1, 1, n) * np.exp(-t / (secs / 5)), 7000)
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
CH = {
    "F": dict(root=41, notes=[57, 60, 65]),
    "G": dict(root=43, notes=[59, 62, 67]),
    "Em": dict(root=40, notes=[59, 64, 67]),
    "Am": dict(root=45, notes=[57, 60, 64]),
}
PROG = ["F", "G", "Em", "Am"] * 3 + ["F", "G", "Am"]
# the hook: (eighth index, midi, vowel) - same rhythm every bar, melody follows the chords
HOOK = {
    "F": [(0, 72, "oh"), (1, 72, "oh"), (3, 69, "ah"), (4, 72, "oh"), (6, 74, "ee"), (7, 72, "oh")],
    "G": [(0, 74, "oh"), (1, 74, "oh"), (3, 71, "ah"), (4, 74, "oh"), (6, 76, "ee"), (7, 74, "oh")],
    "Em": [(0, 76, "oh"), (1, 76, "oh"), (3, 74, "ah"), (4, 71, "oh"), (6, 74, "ee"), (7, 71, "oh")],
    "Am": [(0, 72, "ah"), (1, 71, "oh"), (3, 69, "oh"), (4, 69, "ah"), (6, 67, "ee"), (7, 69, "oh")],
}

drums = np.zeros(N); bs = np.zeros(N); chords = np.zeros(N); vox = np.zeros(N); lead = np.zeros(N)
fx = np.zeros(N); side = np.ones(N)


def duck(t, depth=0.7):
    i = int(t * SR); m = min(N - i, int(0.28 * SR))
    if m > 0:
        side[i:i + m] = np.minimum(side[i:i + m], 1 - depth * np.exp(-np.arange(m) / SR / 0.08))


# pickup 0-1: two chops + riser
place(vox, chop(76, "oh"), 0.25, 0.7); place(vox, chop(79, "ee", 0.4), 0.5, 0.7)
place(fx, riser(1.0), 0.0, 0.25)

for b, name in enumerate(PROG):
    t0 = 1.0 + b * BAR
    ch = CH[name]
    last = b == len(PROG) - 1
    verse, build, drop = b < 4, 4 <= b < 8, b >= 8 and not last
    if last:
        place(fx, impact(), t0, 0.6)
        place(chords, supersaw(ch["notes"] + [ch["notes"][0] + 12], 1.4), t0, 0.5)
        place(vox, chop(69, "oh", 0.8), t0, 0.8)
        place(bs, bass(ch["root"], 1.2), t0, 0.7)
        break
    for k in range(4):  # beats
        tb = t0 + k * BEAT
        if drop or (k in (0, 2)):
            place(drums, kick(), tb, 0.85); duck(tb, 0.75 if drop else 0.5)
        if k in (1, 3):
            place(drums, clap() if not verse else snap(), tb, 0.55 if not verse else 0.5)
        if not verse:
            place(drums, hat(), tb + BEAT / 2, 0.25)
            if drop:
                place(drums, hat(), tb + BEAT / 4, 0.1); place(drums, hat(), tb + 3 * BEAT / 4, 0.1)
        # bass: root on the beat + octave bounce
        place(bs, bass(ch["root"], 0.22), tb, 0.6)
        if not verse:
            place(bs, bass(ch["root"] + 12, 0.18), tb + BEAT / 2, 0.45)
        # off-beat chord stabs
        place(chords, stab(ch["notes"], 0.2, 2500 if verse else 4000), tb + BEAT / 2, 0.35 if verse else 0.45)
    # vocal-chop hook
    for idx, m, v in HOOK[name]:
        place(vox, chop(m, v), t0 + idx * BEAT / 2, 0.55 if verse else 0.7)
        if drop:  # octave double + supersaw lead on the hook in the drop
            place(vox, chop(m + 12, v, 0.18), t0 + idx * BEAT / 2, 0.25)
            place(lead, supersaw([m], 0.2), t0 + idx * BEAT / 2, 0.3)
    if drop:
        place(chords, supersaw(ch["notes"], BAR), t0, 0.22)
    # build: snare roll + riser into the drop at 17 s
    if b == 7:
        for k in range(16):
            place(drums, snare(), t0 + k * BEAT / 4, 0.12 + 0.03 * k)
        place(fx, riser(2.0), t0, 0.5)
place(fx, impact(), 17.0, 0.7)
place(fx, riser(1.0), 9.0 - 1.0, 0.25)

vox = reverb(delay(vox, 0.375, 0.3, 0.2), 1.4, 0.25)
lead = reverb(lead, 1.4, 0.3) * side
chords = reverb(chords, 1.2, 0.2) * side
bs = bs * side
mix = drums * 0.85 + bs * 0.75 + chords * 0.6 + vox * 0.8 + lead * 0.55 + reverb(fx, 2.0, 0.3) * 0.7
mix = hp(mix, 28)
t = np.arange(N) / SR
mix *= np.clip((TOTAL + 0.5 - t) / 1.5, 0, 1)
mix = np.tanh(mix * 1.0) / np.tanh(1.0)
mix /= np.max(np.abs(mix)) / 0.89
stereo = np.stack([mix, np.roll(mix, 200)], 1)
with wave.open(sys.argv[1], "wb") as wf:
    wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
    wf.writeframes((stereo * 32767).astype(np.int16).tobytes())
print("track written", sys.argv[1], f"{N / SR:.1f}s")
