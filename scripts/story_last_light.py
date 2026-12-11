"""'The Last Light': an original animated short story, drawn entirely in code.

usage: python3 story_last_light.py MUSIC.wav OUT.mp4 [--preview T0 T1] [--still T PNG]
Vertical 1080x1920, 30 fps. Every scene is procedural (sky, sea, lighthouse, storm, lanterns).
"""
import math
import os
import subprocess
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
TOTAL = 66.0
HORIZON = 1150.0
LAMP = (700.0, 785.0)

# ------------------------------------------------------------------ story
# (start, end, text, style)
SUBS = [
    (5.2, 11.0, "On an island no map remembers,\nan old keeper lit the lamp\nevery single night.", "sub"),
    (11.4, 16.8, "No ship had passed\nin forty years.", "sub"),
    (17.2, 22.8, "“Who are you even\nlighting it for?”\nthe mainland asked.", "sub"),
    (23.2, 28.8, "“For whoever is\nstill out there,”\nhe said.", "sub"),
    (29.4, 34.8, "Then one winter night,\na storm broke the lamp.", "sub"),
    (35.4, 40.8, "For the first time in forty years,\nthe island went dark.", "sub"),
    (41.4, 46.8, "Then, one by one,\nlights appeared on the sea.", "sub"),
    (47.2, 52.2, "Sailors he had never met.\nFor years they had steered home\nby his beam.", "sub"),
    (52.5, 57.4, "Tonight, they came\nto light the way for him.", "sub"),
    (58.0, 63.0, "Keep your light on.\nSomeone is finding\ntheir way by it.", "big"),
]
TITLE = (0.6, 5.0)
END = (63.2, 66.0)

# palettes: (sky top, sky horizon, sea top, sea bottom)
PAL = {
    "night": ((6, 10, 28), (30, 48, 92), (14, 24, 52), (3, 6, 16)),
    "storm": ((8, 9, 14), (34, 38, 50), (16, 20, 28), (3, 4, 7)),
    "lantern": ((8, 8, 26), (46, 36, 74), (20, 18, 44), (4, 4, 14)),
    "dawn": ((22, 34, 82), (250, 160, 96), (120, 86, 98), (18, 20, 44)),
}
KEYS = [(0, "night"), (28.5, "night"), (30.5, "storm"), (39.5, "storm"), (42.5, "lantern"),
        (55.5, "lantern"), (60.5, "dawn"), (66, "dawn")]


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(len(a)))


def palette(t):
    for (t0, k0), (t1, k1) in zip(KEYS, KEYS[1:]):
        if t0 <= t <= t1:
            k = smooth((t - t0) / max(t1 - t0, 1e-6))
            return [lerp(a, b, k) for a, b in zip(PAL[k0], PAL[k1])]
    return list(PAL["dawn"])


def ramp(t, a, b):
    return smooth((t - a) / (b - a))


def camera(t):
    """zoom and world-space centre."""
    keys = [  # t, zoom, cx, cy
        (0, 1.0, 540, 960), (5, 1.0, 540, 960), (11, 0.86, 560, 1000), (17, 1.0, 600, 960),
        (23, 1.0, 640, 900), (29, 1.9, 690, 860), (31, 1.25, 640, 940), (35, 1.1, 600, 960),
        (41, 1.0, 560, 980), (48, 0.92, 580, 1020), (56, 1.0, 560, 980), (66, 1.08, 600, 940)]
    for (t0, *a), (t1, *b) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            return lerp(a, b, smooth((t - t0) / (t1 - t0)))
    return keys[-1][1:]


# --------------------------------------------------------------- statics
RNG = np.random.default_rng(11)
NSTAR = 700
SX = RNG.uniform(0, W, NSTAR)
SY = RNG.uniform(0, HORIZON - 20, NSTAR) ** 1.0
SY = (RNG.uniform(0, 1, NSTAR) ** 1.4) * (HORIZON - 30)
SB = RNG.uniform(0.2, 1.0, NSTAR) ** 2
SP = RNG.uniform(0, 6.28, NSTAR)
SF = RNG.uniform(1, 4, NSTAR)

YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.55 * (((XX - W / 2) / (W * 0.75)) ** 2 + ((YY - H / 2) / (H * 0.7)) ** 2)).clip(0.25, 1)[..., None]
GRAIN = [RNG.normal(0, 5.0, (H, W, 1)).astype(np.float32) for _ in range(6)]


def make_clouds():
    small = RNG.uniform(0, 1, (40, 80)).astype(np.float32)
    img = Image.fromarray((small * 255).astype(np.uint8)).resize((W * 2, 1300), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(30))
    a = np.asarray(img, np.float32) / 255
    a = (a - a.min()) / (a.max() - a.min())
    fine = Image.fromarray((RNG.uniform(0, 1, (160, 320)) * 255).astype(np.uint8)).resize((W * 2, 1300), Image.BICUBIC)
    a = 0.75 * a + 0.25 * np.asarray(fine.filter(ImageFilter.GaussianBlur(6)), np.float32) / 255
    return a


CLOUDS = make_clouds()

# lantern boats: final ring positions and start positions
NB = 26
BANG = np.sort(RNG.uniform(0, 2 * math.pi, NB))
BT0 = 41.6 + np.sort(RNG.uniform(0, 6.5, NB))
BPH = RNG.uniform(0, 6.28, NB)
B_END = []
B_START = []
for i in range(NB):
    a = BANG[i]
    rx, ry = RNG.uniform(260, 520), RNG.uniform(70, 330)
    ex = 700 + math.cos(a) * rx
    ey = HORIZON + 40 + abs(math.sin(a)) * ry + RNG.uniform(0, 60)
    B_END.append((ex, ey))
    B_START.append((ex + RNG.uniform(-500, 500), HORIZON + 8 + RNG.uniform(0, 30)))
# sort far to near for painter's order
ORDER = sorted(range(NB), key=lambda i: B_END[i][1])

FI = "/usr/share/fonts/opentype/inter/"
FL = "/usr/share/fonts/truetype/liberation/"


def font(path, size):
    return ImageFont.truetype(path, size)


def text_layer(text, path, size, track=0, spacing=1.35, color=(255, 246, 228)):
    f = font(path, size)
    lines = text.split("\n")
    lh = int(size * spacing)
    widths = [f.getlength(l) + track * len(l) for l in lines]
    tw, th = int(max(widths)) + 120, lh * len(lines) + 120
    img = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        x = (tw - widths[i]) / 2
        y = 60 + i * lh
        if track:
            for c in l:
                d.text((x, y), c, font=f, fill=color + (255,))
                x += f.getlength(c) + track
        else:
            d.text((x, y), l, font=f, fill=color + (255,))
    a = img.split()[3]
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.85)))
    out = Image.alpha_composite(sh, img)
    return out


LAYERS = {}


def get_layers():
    if LAYERS:
        return LAYERS
    for i, (a, b, txt, st) in enumerate(SUBS):
        if st == "big":
            LAYERS[i] = text_layer(txt, FL + "LiberationSerif-Italic.ttf", 76)
        else:
            LAYERS[i] = text_layer(txt, FL + "LiberationSerif-Italic.ttf", 62)
    LAYERS["t1"] = text_layer("THE LAST", FI + "Inter-SemiBold.otf", 64, track=22)
    LAYERS["t2"] = text_layer("Light", FL + "LiberationSerif-Italic.ttf", 210, color=(255, 214, 140))
    LAYERS["t3"] = text_layer("a short story", FI + "Inter-Medium.otf", 34, track=8, color=(220, 220, 230))
    LAYERS["e1"] = text_layer("THE END", FI + "Inter-SemiBold.otf", 48, track=20)
    return LAYERS


# --------------------------------------------------------------- helpers
def add_glow(img, x, y, r, color, k, sy=None):
    sy = sy or r
    if k <= 0.003:
        return
    x0, x1 = int(max(x - 3 * r, 0)), int(min(x + 3 * r, W))
    y0, y1 = int(max(y - 3 * sy, 0)), int(min(y + 3 * sy, H))
    if x0 >= x1 or y0 >= y1:
        return
    gx = ((np.arange(x0, x1, dtype=np.float32) - x) / r) ** 2
    gy = ((np.arange(y0, y1, dtype=np.float32) - y) / sy) ** 2
    g = np.exp(-(gy[:, None] + gx[None, :]))[..., None]
    img[y0:y1, x0:x1] += g * (np.array(color, np.float32) * k)


def overlay_layer(frame, layer, cx, cy, alpha, scale=1.0):
    if alpha <= 0.004:
        return
    if scale != 1.0:
        layer = layer.resize((int(layer.width * scale), int(layer.height * scale)), Image.LANCZOS)
    a = np.asarray(layer, np.float32) / 255
    x0, y0 = int(cx - layer.width / 2), int(cy - layer.height / 2)
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + layer.width, W), min(y0 + layer.height, H)
    sub = a[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    al = sub[..., 3:4] * alpha
    frame[fy0:fy1, fx0:fx1] = frame[fy0:fy1, fx0:fx1] * (1 - al) + sub[..., :3] * 255 * al


def beam_state(t):
    """lamp brightness 0..1."""
    if t < 31.6:
        return 1.0
    if t < 33.2:  # flicker and die
        f = 0.5 + 0.5 * math.sin(t * 57) * math.sin(t * 23)
        return max(0.0, (33.2 - t) / 1.6) * (0.3 + 0.7 * (f > 0.35))
    if t < 57.2:
        return 0.0
    return ramp(t, 57.2, 59.5)  # relit at dawn


# --------------------------------------------------------------- frame
def render(fi):
    t = fi / FPS
    L = get_layers()
    z, cx, cy = camera(t)
    # small handheld drift
    cx += 4 * math.sin(t * 0.7)
    cy += 3 * math.sin(t * 0.53 + 1)

    def P(x, y):
        return ((x - cx) * z + W / 2, (y - cy) * z + H / 2)

    hz = P(0, HORIZON)[1]
    skyT, skyH, seaT, seaB = [np.array(c, np.float32) for c in palette(t)]
    storm = ramp(t, 29, 31) * (1 - ramp(t, 39, 42))
    dawn = ramp(t, 55.5, 60.5)

    img = np.empty((H, W, 3), np.float32)
    hzi = int(min(max(hz, 0), H))
    ys = np.arange(H, dtype=np.float32)
    ks = np.clip(ys[:hzi] / max(hz, 1), 0, 1) ** 1.6
    img[:hzi] = (skyT[None, :] * (1 - ks[:, None]) + skyH[None, :] * ks[:, None])[:, None, :]
    ke = np.clip((ys[hzi:] - hz) / max(H - hz, 1), 0, 1) ** 0.7
    img[hzi:] = (seaT[None, :] * (1 - ke[:, None]) + seaB[None, :] * ke[:, None])[:, None, :]

    # stars
    sv = (1 - storm) * (1 - dawn)
    if sv > 0.01:
        tw = 0.6 + 0.4 * np.sin(t * SF + SP)
        b = SB * tw * sv * 255
        sxs, sys_ = SX.astype(int), (SY * (hz / HORIZON)).astype(int)
        ok = (sys_ >= 0) & (sys_ < hzi - 4)
        np.add.at(img, (sys_[ok], sxs[ok]), (b[ok, None] * np.array([0.9, 0.95, 1.0], np.float32)))
        big = ok & (SB > 0.55)
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            yy, xx = np.clip(sys_[big] + dy, 0, H - 1), np.clip(sxs[big] + dx, 0, W - 1)
            np.add.at(img, (yy, xx), b[big, None] * 0.35)

    # moon (night) / sun (dawn)
    mx, my = 300, hz - 640
    mv = (1 - storm) * (1 - dawn)
    add_glow(img, mx, my, 34, (255, 250, 230), 1.6 * mv)
    add_glow(img, mx, my, 160, (120, 140, 200), 0.35 * mv)
    sunx, suny = 330, hz + 10
    add_glow(img, sunx, suny, 70, (255, 220, 160), 1.4 * dawn)
    add_glow(img, sunx, suny, 420, (255, 150, 90), 0.45 * dawn, sy=200)

    # clouds
    cv = 0.25 + 0.75 * storm - 0.15 * dawn
    off = int(t * (14 + 60 * storm)) % W
    cl = np.roll(CLOUDS, -off, axis=1)[:, :W]
    ch = min(hzi, cl.shape[0])
    if ch > 0:
        c = cl[cl.shape[0] - ch:]
        dens = np.clip((c - 0.45 + 0.35 * storm) * 2.2, 0, 1)[..., None] * cv
        ccol = np.array([18, 20, 30], np.float32) * (1 - dawn) + np.array([200, 110, 120], np.float32) * dawn
        img[hzi - ch:hzi] = img[hzi - ch:hzi] * (1 - dens * 0.85) + ccol * dens * 0.85

    # sea shimmer
    if hzi < H:
        sea = img[hzi:]
        yy = ys[hzi:][:, None] - hz
        xx = np.arange(W, dtype=np.float32)[None, :]
        rough = 1 + 2.5 * storm
        wave = np.sin(xx * 0.022 / (1 + yy * 0.004) + np.sin(yy * 0.09 + t * 1.3) * 2.2 + t * 1.6 * rough) \
            * np.sin(yy * (0.55 / (1 + yy * 0.006)) - t * 2.4 * rough)
        crest = np.clip(wave - 0.35, 0, 1)
        col_m = np.exp(-((xx - mx) / (60 + yy * 0.35)) ** 2) * mv
        col_s = np.exp(-((xx - sunx) / (90 + yy * 0.5)) ** 2) * dawn
        refl = (crest * (0.25 + 2.2 * col_m))[..., None] * np.array([150, 165, 210], np.float32) \
            + (crest * (0.2 + 2.6 * col_s))[..., None] * np.array([255, 170, 110], np.float32)
        sea += refl * np.exp(-yy / 900)[..., None] * 0.9

    lamp_k = beam_state(t)
    lx, ly = P(*LAMP)

    # lantern boats (glows + reflections), before silhouettes so hulls overlap correctly
    boats = []
    for i in ORDER:
        if t < BT0[i]:
            continue
        k = smooth((t - BT0[i]) / 6.0)
        sx0, sy0 = B_START[i]
        ex, ey = B_END[i]
        bx = sx0 + (ex - sx0) * k + 6 * math.sin(t * 0.6 + BPH[i])
        by = sy0 + (ey - sy0) * k + 3 * math.sin(t * 1.3 + BPH[i])
        X, Y = P(bx, by)
        s = z * (0.25 + 0.95 * (by - HORIZON) / 500)
        app = ramp(t, BT0[i], BT0[i] + 1.2) * (1 - 0.6 * dawn)
        flick = 0.85 + 0.15 * math.sin(t * 9 + BPH[i] * 3)
        boats.append((X, Y, s))
        add_glow(img, X, Y - 26 * s, 7 * s + 1.5, (255, 220, 150), 2.2 * app * flick)
        add_glow(img, X, Y - 26 * s, 40 * s + 4, (255, 150, 60), 0.55 * app * flick)
        add_glow(img, X, Y + 50 * s, 8 * s + 2, (255, 170, 80), 0.6 * app, sy=60 * s + 6)

    # lamp glow
    add_glow(img, lx, ly, 22 * z, (255, 240, 200), 2.5 * lamp_k)
    add_glow(img, lx, ly, 120 * z, (255, 200, 120), 0.55 * lamp_k)

    # beam (rotating)
    if lamp_k > 0.01:
        th = t * 1.25
        face = max(0.0, math.sin(th)) ** 10
        side = math.cos(th)
        half = Image.new("L", (W // 2, H // 2), 0)
        d = ImageDraw.Draw(half)
        Lb = 1400 * abs(side) + 60
        ex = lx + math.copysign(Lb, side)
        ey = ly + 40 * z
        wnear, wfar = 10 * z, (70 + 160 * (1 - abs(side))) * z
        poly = [(lx, ly - wnear), (ex, ey - wfar), (ex, ey + wfar * 0.6), (lx, ly + wnear)]
        d.polygon([(p[0] / 2, p[1] / 2) for p in poly], fill=255)
        half = half.filter(ImageFilter.GaussianBlur(9))
        bm = np.asarray(half.resize((W, H), Image.BILINEAR), np.float32)[..., None] / 255
        dist = np.sqrt((XX - lx) ** 2 + (YY - ly) ** 2)[..., None]
        fall = np.exp(-dist / (900 * z)) * (0.35 + 0.65 * (1 - face))
        img += bm * fall * np.array([255, 225, 170], np.float32) * 0.75 * lamp_k
        add_glow(img, lx, ly, 260 * z, (255, 230, 180), 1.3 * face * lamp_k)

    # ---- silhouettes with PIL
    frame = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(frame)
    dark = tuple(int(v) for v in lerp((6, 7, 14), (30, 22, 40), dawn))
    rock = [(470, 1190), (520, 1150), (585, 1128), (640, 1118), (700, 1112), (790, 1118), (870, 1132),
            (930, 1150), (990, 1196), (470, 1196)]
    d.polygon([P(*p) for p in rock], fill=dark)
    # tower (tapered)
    d.polygon([P(652, 1120), P(668, 822), P(732, 822), P(748, 1120)], fill=dark)
    # gallery, lantern room, roof
    d.rectangle([P(646, 812), P(754, 824)], fill=dark)
    d.rectangle([P(668, 804), P(732, 812)], fill=dark)
    win = tuple(int(v) for v in (np.array([255, 236, 190]) * lamp_k + np.array(dark) * (1 - lamp_k)))
    d.rectangle([P(674, 760), P(726, 804)], fill=win)
    for xm in (686, 700, 714):
        d.line([P(xm, 760), P(xm, 804)], fill=dark, width=max(1, int(3 * z)))
    d.polygon([P(664, 762), P(700, 722), P(736, 762)], fill=dark)
    d.line([P(700, 722), P(700, 704)], fill=dark, width=max(1, int(3 * z)))
    # stripes hint
    for yb in (900, 980, 1060):
        d.line([P(662 - (yb - 822) * 0.055, yb), P(738 + (yb - 822) * 0.055, yb)],
               fill=tuple(min(255, v + 10) for v in dark), width=max(1, int(6 * z)))
    # cottage with warm window
    d.rectangle([P(780, 1070), P(870, 1122)], fill=dark)
    d.polygon([P(772, 1072), P(825, 1036), P(878, 1072)], fill=dark)
    d.rectangle([P(800, 1086), P(818, 1102)], fill=(255, 190, 110) if not (31 < t < 41) else (120, 80, 50))

    # boat hulls
    for X, Y, s in boats:
        d.polygon([(X - 34 * s, Y - 6 * s), (X + 34 * s, Y - 6 * s), (X + 22 * s, Y + 6 * s), (X - 22 * s, Y + 6 * s)], fill=(5, 5, 10))
        d.line([(X, Y - 6 * s), (X, Y - 40 * s)], fill=(5, 5, 10), width=max(1, int(2 * s)))

    img = np.asarray(frame, np.float32).copy()

    # storm: rain + lightning
    if storm > 0.02:
        rng = np.random.default_rng(fi)
        rain = Image.new("L", (W, H), 0)
        rd = ImageDraw.Draw(rain)
        n = int(420 * storm)
        x0 = rng.uniform(-200, W, n)
        y0 = rng.uniform(-100, H, n)
        ln = rng.uniform(40, 110, n)
        for a, b, l in zip(x0, y0, ln):
            rd.line([(a, b), (a + l * 0.28, b + l)], fill=int(rng.uniform(60, 140)), width=2)
        img += np.asarray(rain, np.float32)[..., None] / 255 * np.array([170, 180, 200], np.float32) * 0.5
        for tl in (30.4, 31.9, 33.0, 36.3, 38.6):
            dt = t - tl
            if 0 <= dt < 0.45:
                fl = math.exp(-dt * 9) * (1 if dt < 0.08 or 0.14 < dt < 0.2 else 0.4)
                img = img * (1 + 1.6 * fl) + 40 * fl
                if dt < 0.25:
                    br = Image.new("L", (W, H), 0)
                    bd = ImageDraw.Draw(br)
                    r2 = np.random.default_rng(int(tl * 10))
                    x, y = r2.uniform(150, 950), 0
                    pts = [(x, y)]
                    while y < hz - 30:
                        x += r2.uniform(-50, 50)
                        y += r2.uniform(30, 80)
                        pts.append((x, y))
                    bd.line(pts, fill=255, width=4)
                    br = br.filter(ImageFilter.GaussianBlur(2))
                    img += np.asarray(br, np.float32)[..., None] / 255 * 255 * (1 - dt * 4)

    # ---- grade, vignette, grain
    img = img * VIG + GRAIN[fi % len(GRAIN)]
    img = np.clip(img, 0, 255)

    # ---- text
    if TITLE[0] <= t <= TITLE[1] + 0.6:
        a = ramp(t, TITLE[0], TITLE[0] + 1.2) * (1 - ramp(t, TITLE[1] - 0.4, TITLE[1] + 0.6))
        overlay_layer(img, L["t1"], W / 2, 1420, a)
        overlay_layer(img, L["t2"], W / 2, 1580, ramp(t, TITLE[0] + 0.5, TITLE[0] + 2.0) * (1 - ramp(t, TITLE[1] - 0.4, TITLE[1] + 0.6)),
                      scale=1.0 + 0.03 * (t - TITLE[0]) / 5)
        overlay_layer(img, L["t3"], W / 2, 1740, ramp(t, TITLE[0] + 1.2, TITLE[0] + 2.4) * (1 - ramp(t, TITLE[1] - 0.4, TITLE[1] + 0.6)))
    for i, (a0, a1, _, st) in enumerate(SUBS):
        if a0 - 0.1 <= t <= a1 + 0.1:
            a = ramp(t, a0, a0 + 0.6) * (1 - ramp(t, a1 - 0.6, a1))
            yoff = 14 * (1 - ramp(t, a0, a0 + 0.8))
            y = 1520 if st == "sub" else 420
            overlay_layer(img, L[i], W / 2, y + yoff, a)
    if t >= END[0]:
        a = ramp(t, END[0], END[0] + 1.0)
        img *= 1 - 0.55 * a
        overlay_layer(img, L["e1"], W / 2, 1520, a)
    # fade in / out
    img *= ramp(t, 0, 0.8) * (1 - ramp(t, TOTAL - 0.8, TOTAL))
    return np.clip(img, 0, 255).astype(np.uint8).tobytes()


def main():
    music, out = sys.argv[1], sys.argv[2]
    if "--still" in sys.argv:
        k = sys.argv.index("--still")
        t, png = float(sys.argv[k + 1]), sys.argv[k + 2]
        Image.frombytes("RGB", (W, H), render(int(t * FPS))).save(png)
        return
    f0, f1 = 0, int(TOTAL * FPS)
    if "--preview" in sys.argv:
        k = sys.argv.index("--preview")
        f0, f1 = int(float(sys.argv[k + 1]) * FPS), int(float(sys.argv[k + 2]) * FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-ss", str(f0 / FPS), "-i", music, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow",
           "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for n, buf in enumerate(pool.imap(render, range(f0, f1), chunksize=4)):
            p.stdin.write(buf)
            if n % 150 == 0:
                print(f"frame {f0 + n}/{f1}", flush=True)
    p.stdin.close()
    p.wait()


if __name__ == "__main__":
    main()
