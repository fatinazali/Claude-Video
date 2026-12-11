"""Original score for 'The Last Light' (66 s), synthesized in code: no copyright claims.

usage: python3 story_music.py OUT.wav
0-29 quiet piano + pad over the sea | 29-41 storm: thunder, rain, music fades to nothing |
41-56 lanterns: music returns and swells | 56-66 dawn: resolves to the major chord.
"""
import sys
import wave

import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
TOTAL = 66.0
N = int(TOTAL * SR)
rng = np.random.default_rng(3)
t_all = np.arange(N) / SR


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env_curve(points):
    xs, ys = zip(*points)
    return np.interp(t_all, xs, ys)


def piano(f, dur, vel):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for h, a in enumerate([1, 0.45, 0.25, 0.12, 0.08, 0.04], 1):
        s += a * np.sin(2 * np.pi * f * h * (1 + 0.0004 * h * h) * t) * np.exp(-t * (1.1 + 0.9 * h))
    att = np.minimum(t / 0.004, 1)
    return s * att * vel * 0.35


def pad(freqs, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0, 0.12):
            ff = f * 2 ** (det / 12)
            s += np.sin(2 * np.pi * ff * t + rng.uniform(0, 6)) + 0.3 * np.sin(4 * np.pi * ff * t)
    e = np.minimum(t / 1.6, 1) * np.minimum((dur - t) / 1.6, 1).clip(0, 1)
    return s * e / (len(freqs) * 3)


def place(buf, x, t0):
    i = int(t0 * SR)
    if i >= len(buf):
        return
    x = x[:len(buf) - i]
    buf[i:i + len(x)] += x


L = np.zeros(N)
R = np.zeros(N)

BEAT = 60 / 72
# chord roots (midi) per bar of 4 beats
PROG_A = [(57, "m"), (53, "M"), (48, "M"), (55, "M")]          # Am F C G
PROG_B = [(53, "M"), (48, "M"), (55, "M"), (57, "m")]          # F C G Am
TRI = {"m": [0, 3, 7], "M": [0, 4, 7]}
BAR = BEAT * 4

pad_buf = np.zeros(N)
pno = np.zeros(N)


def bar_chords(t0, t1, prog):
    out = []
    t = t0
    i = 0
    while t < t1 - 0.1:
        out.append((t, prog[i % len(prog)]))
        t += BAR
        i += 1
    return out


sections = [(0.0, 31.0, PROG_A, 0.6), (41.0, 56.0, PROG_B, 1.0), (56.0, 66.0, [(48, "M"), (53, "M"), (48, "M")], 0.9)]
arp_pat = [0, 2, 1, 2, 3, 2, 1, 2]
for s0, s1, prog, vel in sections:
    for t0, (root, q) in bar_chords(s0, s1, prog):
        notes = [root + i for i in TRI[q]]
        place(pad_buf, pad([mtof(n - 12) for n in notes] + [mtof(notes[0] + 12)], BAR + 1.6), t0)
        place(pno, piano(mtof(root - 12), 3.5, 0.8 * vel), t0)
        arp = [notes[0] + 12, notes[1] + 12, notes[2] + 12, notes[0] + 24]
        for k in range(8):
            tt = t0 + k * BEAT / 2
            if tt >= s1:
                break
            # sparse at the start, fuller later
            dens = 0.45 if s0 == 0 and t0 < 10 else 1.0
            if rng.uniform() < dens:
                place(pno, piano(mtof(arp[arp_pat[k]]), 2.0, vel * rng.uniform(0.35, 0.6)), tt + rng.uniform(0, 0.012))

# melody over lanterns + dawn
mel = [(41.0, 76, 2), (42.66, 74, 1), (43.5, 72, 3), (46.0, 72, 1), (46.83, 74, 1), (47.66, 76, 2), (49.33, 79, 3),
       (53.3, 81, 2), (55.0, 79, 1), (55.8, 76, 3), (60.0, 79, 1.5), (61.2, 76, 1.5), (62.4, 72, 4)]
for t0, m, d in mel:
    place(pno, piano(mtof(m), d * BEAT + 2.5, 0.9), t0)
    place(pno, piano(mtof(m - 12), d * BEAT + 2.5, 0.35), t0)

# music level automation: duck under storm, silence at the lamp's death, swell back
music_env = env_curve([(0, 0), (1.5, 0.8), (28, 0.85), (31.5, 0.5), (33.2, 0.0), (40.8, 0.0), (41.2, 0.7),
                       (48, 0.95), (55, 1.0), (57, 0.9), (63, 0.9), (66, 0)])
pad_env = env_curve([(0, 0), (3, 0.6), (28, 0.7), (33, 0.15), (38, 0.0), (41, 0.3), (50, 0.9), (56, 1.0),
                     (63, 0.8), (66, 0)])

# --- ocean: low-passed noise with slow swells
def filt(x, lo, hi):
    sos = butter(2, [lo, hi], btype="band", fs=SR, output="sos")
    return sosfilt(sos, x)


noise_l = rng.normal(0, 1, N)
noise_r = rng.normal(0, 1, N)
swell = 0.55 + 0.45 * np.sin(2 * np.pi * t_all / 7.0) ** 2
storm = env_curve([(0, 0), (29, 0), (30.5, 1), (39, 1), (42, 0.1), (66, 0)])
ocean_l = filt(noise_l, 80, 900) * swell * (0.10 + 0.22 * storm)
ocean_r = filt(noise_r, 80, 900) * np.roll(swell, SR) * (0.10 + 0.22 * storm)
rain_l = filt(rng.normal(0, 1, N), 2500, 9000) * storm * 0.10
rain_r = filt(rng.normal(0, 1, N), 2500, 9000) * storm * 0.10
ocean_env = env_curve([(0, 0), (1, 1), (63, 1), (66, 0)])

# --- thunder synced to lightning in the video
thunder = np.zeros(N)
for tl, delay, amp in [(30.4, 0.25, 1.0), (31.9, 0.15, 1.2), (33.0, 0.1, 1.4), (36.3, 0.4, 0.9), (38.6, 0.6, 0.7)]:
    n = int(4.5 * SR)
    tt = np.arange(n) / SR
    x = rng.normal(0, 1, n)
    x = sosfilt(butter(2, 160, btype="low", fs=SR, output="sos"), x) * 6
    crack = sosfilt(butter(2, [600, 5000], btype="band", fs=SR, output="sos"), rng.normal(0, 1, n)) * np.exp(-tt * 18) * 0.8
    rumble = np.exp(-tt * 0.9) * (0.6 + 0.4 * np.abs(np.sin(tt * 7 + rng.uniform(0, 5))))
    place(thunder, (x * rumble + crack) * amp * 0.3 * np.minimum(tt / 0.01, 1), tt[0] + tl + delay)

# --- lamp breaking: glass tinkle at 33.0
gl = np.zeros(int(1.5 * SR))
for _ in range(14):
    f = rng.uniform(2500, 6000)
    s = piano(f, 0.6, rng.uniform(0.1, 0.25))
    i = int(rng.uniform(0, 0.4) * SR)
    gl[i:i + len(s)] += s[:len(gl) - i]
place(thunder, gl, 32.95)

music = (pno * music_env + pad_buf * pad_env * 0.5)
# simple stereo widen + reverb-ish echo
echo_l = np.zeros(N)
echo_r = np.zeros(N)
for d, g in [(0.23, 0.35), (0.41, 0.25), (0.67, 0.18), (1.03, 0.12)]:
    k = int(d * SR)
    echo_l[k:] += music[:-k] * g
    k2 = int((d + 0.03) * SR)
    echo_r[k2:] += music[:-k2] * g
L = music + echo_l + (ocean_l + rain_l) * ocean_env + thunder
R = music + echo_r + (ocean_r + rain_r) * ocean_env + thunder

st = np.stack([L, R], 1)
st /= np.abs(st).max() / 0.89
fade = env_curve([(0, 0), (0.05, 1), (65, 1), (66, 0)])[:, None]
st *= fade
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
