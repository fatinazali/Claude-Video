"""Frame-by-frame compositor: camera moves, punch-ins, flashes, kinetic typography, grain.

usage: python3 composite.py WORK_DIR MUSIC.wav OUT.mp4 [--preview T0 T1]
"""
import os
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
from edl import ALTITUDE, BIG_HITS, CUT, DIPS, THEME, FPS, FREEZE, H, HITS, LEAKS, OVER, TOTAL, W, WHIPS, timeline  # noqa: E402

WORK, MUSIC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
PREVIEW = None
if "--preview" in sys.argv:
    k = sys.argv.index("--preview")
    PREVIEW = (float(sys.argv[k + 1]), float(sys.argv[k + 2]))

OW, OH = int(W * OVER) // 2 * 2, int(H * OVER) // 2 * 2
SEGS = timeline()

FI = "/usr/share/fonts/opentype/inter/"
FL = "/usr/share/fonts/truetype/liberation/"
F = {
    "black": FI + "Inter-Black.otf", "xb": FI + "Inter-ExtraBold.otf", "b": FI + "Inter-Bold.otf",
    "sb": FI + "Inter-SemiBold.otf", "m": FI + "Inter-Medium.otf", "disp": FI + "InterDisplay-Bold.otf",
    "serif": FL + "LiberationSerif-Italic.ttf", "serifr": FL + "LiberationSerif-Regular.ttf", "serifb": FL + "LiberationSerif-BoldItalic.ttf",
}
_fc = {}


def font(k, size):
    if (k, size) not in _fc:
        _fc[(k, size)] = ImageFont.truetype(F[k], size)
    return _fc[(k, size)]


WARM = (255, 210, 90)
WHITE = (255, 255, 255)


# ---------------------------------------------------------------- layers
class Layer:
    """Premultiplied float RGBA patch with a soft drop shadow baked in."""

    def __init__(self, img):
        a = np.asarray(img, dtype=np.float32) / 255.0
        self.alpha = a[..., 3:4]
        self.rgb = a[..., :3] * self.alpha
        self.h, self.w = a.shape[:2]


def text_img(text, fk, size, fill=WHITE, track=0, shadow=0.55, box=None, pad=40):
    f = font(fk, size)
    # measure with tracking
    widths = [f.getlength(c) for c in text]
    tw = int(sum(widths) + track * max(0, len(text) - 1))
    asc, desc = f.getmetrics()
    th = asc + desc
    bx = 0
    if box:
        bx = int(size * 0.28)
    Wc, Hc = tw + 2 * pad + 2 * bx, th + 2 * pad + 2 * bx // 2
    txt = Image.new("L", (Wc, Hc), 0)
    d = ImageDraw.Draw(txt)
    x = pad + bx
    for c, w in zip(text, widths):
        d.text((x, pad + bx // 2), c, font=f, fill=255)
        x += w + track
    out = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
    if shadow:
        sh = txt.filter(ImageFilter.GaussianBlur(max(4, size // 14)))
        sh = sh.point(lambda v: int(v * shadow))
        out.paste(Image.new("RGBA", (Wc, Hc), (0, 0, 0, 255)), (0, 6), sh)
    if box:
        bimg = Image.new("L", (Wc, Hc), 0)
        ImageDraw.Draw(bimg).rounded_rectangle(
            (pad, pad + int(size * 0.12), Wc - pad, Hc - pad + int(size * 0.05)), radius=int(size * 0.18), fill=255)
        out.paste(Image.new("RGBA", (Wc, Hc), box + (255,)), (0, 0), bimg)
    out.paste(Image.new("RGBA", (Wc, Hc), fill + (255,)), (0, 0), txt)
    return out, pad


def pill_img(text, size=30):
    f = font("sb", size)
    tw = int(sum(f.getlength(c) for c in text) + 3 * (len(text) - 1))
    asc, desc = f.getmetrics()
    padx, pady = 26, 14
    Wc, Hc = tw + 2 * padx + 30, asc + desc + 2 * pady
    img = Image.new("RGBA", (Wc, Hc), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, Wc - 1, Hc - 1), radius=Hc // 2, fill=(15, 15, 15, 120), outline=(255, 255, 255, 90), width=2)
    d.ellipse((padx - 4, Hc // 2 - 6, padx + 8, Hc // 2 + 6), fill=WARM + (255,))
    x = padx + 24
    for c in text:
        d.text((x, pady - 2), c, font=f, fill=(255, 255, 255, 240))
        x += f.getlength(c) + 3
    return img


def pin_img(size=44):
    img = Image.new("RGBA", (size, int(size * 1.35)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, size - 1, size - 1), fill=WARM + (255,))
    d.polygon([(size * 0.12, size * 0.68), (size * 0.88, size * 0.68), (size * 0.5, size * 1.33)], fill=WARM + (255,))
    d.ellipse((size * 0.32, size * 0.3, size * 0.68, size * 0.66), fill=(30, 30, 30, 255))
    return img


def line_img(w, h=4, col=WHITE):
    return Image.new("RGBA", (w, h), col + (230,))


# ---------------------------------------------------------------- timeline of items
ITEMS = []  # dict(layer, x, y, t0, t1, fin, fout, anim, dist)


def add(img, x, y, t0, t1, anim="up", fin=0.28, fout=0.22, dist=40, anchor="lt", pad=0):
    L = Layer(img)
    if anchor == "c":
        x = x - L.w // 2
    elif anchor == "r":
        x = x - L.w
    ITEMS.append(dict(L=L, x=x - (pad if anchor == "lt" else 0), y=y - pad, t0=t0, t1=t1,
                      fin=fin, fout=fout, anim=anim, dist=dist))
    return L


def text(t, fk, size, x, y, t0, t1, anchor="c", **kw):
    anim = kw.pop("anim", "up"); dist = kw.pop("dist", 40)
    fin = kw.pop("fin", 0.28); fout = kw.pop("fout", 0.22)
    img, pad = text_img(t, fk, size, **kw)
    return add(img, x, y, t0, t1, anim=anim, fin=fin, fout=fout, dist=dist, anchor=anchor, pad=pad)


def words(sentence, fk, size, cx, y, t0, t1, stagger=0.07, **kw):
    """Word-by-word kinetic caption, centred on cx."""
    f = font(fk, size)
    parts = sentence.split(" ")
    space = f.getlength(" ")
    ws = [f.getlength(p) for p in parts]
    total = sum(ws) + space * (len(parts) - 1)
    x = cx - total / 2
    for i, (p, w) in enumerate(zip(parts, ws)):
        img, pad = text_img(p, fk, size, **kw)
        add(img, int(x), y, t0 + i * stagger, t1, anim="pop", fin=0.22, fout=0.2, dist=28, pad=pad)
        x += w + space


def caption(sentence, t0, t1, y=1480):
    words(sentence, "b", 60, W // 2, y, t0, t1)


# CHAPTER CARDS --------------------------------------------------
def chapter(n, name1, name2, info, t0, t1, pilltxt, day_end, label=None):
    x, y = 80, 1250
    label = label or f"DAY 0{n}"
    text(label, "xb", 36, x, y, t0, t1, anchor="lt", track=10, fill=WARM, anim="left")
    lw = int(sum(font("xb", 36).getlength(c) for c in label) + 10 * (len(label) - 1))
    add(line_img(120), x + lw + 30, y + 22, t0 + 0.1, t1, anim="left", dist=60)
    text(name1, "serif", 128, x - 6, y + 50, t0 + 0.12, t1, anchor="lt", anim="up")
    if name2:
        text(name2, "serif", 128, x - 6, y + 185, t0 + 0.22, t1, anchor="lt", anim="up")
    text(info, "m", 30, x, y + (330 if name2 else 195), t0 + 0.35, t1, anchor="lt", track=3, anim="up")
    add(pill_img(pilltxt), 60, 120, t1 - 0.1, day_end - 0.06, anim="fade", fin=0.3, fout=0.15)


def location_tag(label, sub, t0, t1, y=1430):
    p = pin_img(46)
    add(p, 80, y + 4, t0, t1, anim="pop", dist=20)
    text(label, "b", 54, 146, y - 6, t0 + 0.08, t1, anchor="lt", anim="left")
    text(sub, "m", 28, 148, y + 64, t0 + 0.18, t1, anchor="lt", track=3, anim="left")


def build_62():
    # HOOK 0-4 ------------------------------------------------------
    text("what happens when", "sb", 64, W // 2, 640, 0.30, 3.92)
    text("you travel to", "sb", 64, W // 2, 725, 0.90, 3.92)
    text("Yunnan", "serif", 190, W // 2, 800, 1.55, 3.92, dist=60)
    text("alone?", "black", 120, W // 2, 1040, 2.45, 3.92, fill=(20, 20, 20), box=WARM, anim="pop")

    # TITLE 8-10 -----------------------------------------------------
    text("NOV 2026  ·  A SOLO TRIP", "sb", 30, W // 2, 560, 8.05, 9.92, track=6)
    text("SOLO", "black", 300, W // 2, 610, 8.0, 9.92, track=18, anim="pop", dist=60)
    text("in Yunnan", "serif", 140, W // 2, 900, 8.25, 9.92)
    text("LIJIANG  ·  TIGER LEAPING GORGE  ·  KUNMING", "m", 28, W // 2, 1100, 8.45, 9.92, track=4)


    chapter(1, "Jade Dragon", "Snow Mountain", "LIJIANG  ·  YUNNAN PROVINCE",
            10.0, 12.9, "DAY 1  ·  LIJIANG", 26.0)
    chapter(2, "Tiger Leaping", "Gorge", "ONE OF THE DEEPEST GORGES ON EARTH", 26.0, 28.9, "DAY 2  ·  TIGER LEAPING GORGE", 46.0)
    chapter(3, "Kunming", None, "THE CITY OF ETERNAL SPRING", 46.0, 48.9, "DAY 3  ·  KUNMING", 56.0)

    # DAY 1 captions ---------------------------------------------------
    caption("taking the cable car up", 13.0, 14.0, y=1500)
    caption("into thin air", 20.05, 21.9)
    caption("the scale of this place", 22.05, 23.9)
    caption("and a quiet ride back down", 24.05, 25.9)
    # DAY 2
    caption("poles out. let's go.", 28.95, 29.9)
    caption("the trail hugs the cliff", 32.05, 33.9)
    caption("just me & the mountains", 34.05, 37.9)
    caption("then, out of nowhere —", 38.05, 39.9)
    text("a waterfall.", "serif", 120, W // 2, 1440, 40.05, 41.9)
    caption("worth every single step", 42.2, 45.9)
    # DAY 3
    caption("slowing down in the city", 48.95, 49.9)
    caption("peace in the middle of it all", 52.05, 53.9)
    caption("people-watching, mostly", 54.05, 55.9)




    location_tag("Shuncheng Mosque", "KUNMING  ·  YUNNAN", 50.05, 51.9)

    # OUTRO 56-62 --------------------------------------------------
    text("solo,", "serif", 170, W // 2, 700, 56.6, 61.2, dist=50)
    text("not lonely.", "serif", 170, W // 2, 880, 57.4, 61.2, dist=50)
    text("3 DAYS  ·  3 PLACES  ·  1 ME", "sb", 32, W // 2, 1120, 58.4, 61.2, track=8, fill=WARM)




def build_20():
    # TITLE 0-2
    text("NOV 2026  ·  A SOLO TRIP", "sb", 30, W // 2, 560, 0.25, 1.95, track=6)
    text("SOLO", "black", 300, W // 2, 610, 0.1, 1.95, track=18, anim="pop", dist=60)
    text("in Yunnan", "serif", 140, W // 2, 900, 0.45, 1.95)
    text("DALI  ·  LIJIANG  ·  SHANGRI-LA", "m", 30, W // 2, 1100, 0.7, 1.95, track=5)
    # STOPS
    chapter(1, "Dali", None, "OLD TOWN  ·  YUNNAN", 2.0, 3.95, "01  ·  DALI", 5.0, label="STOP 01")
    chapter(2, "Lijiang", None, "OLD TOWN  ·  JADE DRAGON SNOW MTN", 5.0, 6.95, "02  ·  LIJIANG", 13.0, label="STOP 02")
    chapter(3, "Shangri-La", None, "TIGER LEAPING GORGE", 13.0, 14.95, "03  ·  SHANGRI-LA", 18.0, label="STOP 03")
    caption("just me & the mountains", 15.02, 15.98)
    text("a waterfall.", "serif", 120, W // 2, 1440, 16.02, 16.98)
    # OUTRO 18-20
    text("solo,", "serif", 170, W // 2, 700, 18.05, 19.9, dist=50)
    text("not lonely.", "serif", 170, W // 2, 880, 18.4, 19.9, dist=50)
    text("3 STOPS  ·  1 ME", "sb", 32, W // 2, 1120, 18.8, 19.9, track=8, fill=WARM)


def build_30():
    # COLD OPEN 0-2
    text("I went to", "sb", 70, W // 2, 700, 0.12, 0.98, anim="pop")
    text("Yunnan", "serif", 200, W // 2, 770, 0.3, 0.98, dist=60)
    text("& it looked", "sb", 70, W // 2, 760, 1.05, 1.98, anim="pop")
    text("like this", "serif", 170, W // 2, 830, 1.2, 1.98, dist=60)
    # TITLE 4-6 (the one "solo" mention)
    text("SOLO", "black", 300, W // 2, 610, 4.0, 5.95, track=18, anim="pop", dist=60)
    text("in Yunnan", "serif", 140, W // 2, 900, 4.35, 5.95)
    # captions
    caption("into thin air", 16.02, 16.98)
    caption("just me & the mountains", 21.02, 21.98)
    text("a waterfall.", "serif", 120, W // 2, 1440, 23.05, 24.45)
    # OUTRO 26.5-30
    text("until next time,", "sb", 70, W // 2, 760, 26.7, 29.9, dist=50)
    text("Yunnan", "serif", 200, W // 2, 840, 27.2, 29.9, dist=50)


BAR_H = 210  # cinematic letterbox bar height (top and bottom)


def build_30c():
    soft = dict(anim="up", dist=14, fin=0.7, fout=0.6, shadow=0.45)
    # opening line
    text("I went to Yunnan,", "serif", 72, W // 2, 820, 0.5, 2.8, **soft)
    text("and it looked like this.", "serif", 72, W // 2, 910, 1.3, 2.8, **soft)
    # title card (the one "solo" mention)
    text("S O L O", "serifr", 150, W // 2, 760, 3.2, 4.85, track=10, **soft)
    text("in Yunnan", "serif", 80, W // 2, 940, 3.6, 4.85, **soft)
    # subtitle-style lines in the bottom bar
    sub = dict(anim="fade", fin=0.5, fout=0.4, shadow=0.0)
    y = H - BAR_H + 58
    text("Dali, in the afternoon light", "serif", 56, W // 2, y, 5.3, 6.85, fill=(235, 225, 205), **sub)
    text("the nights were golden", "serif", 56, W // 2, y, 9.3, 10.85, fill=(235, 225, 205), **sub)
    text("the water, impossibly clear", "serif", 56, W // 2, y, 11.3, 12.85, fill=(235, 225, 205), **sub)
    text("into thin air", "serif", 56, W // 2, y, 17.3, 18.85, fill=(235, 225, 205), **sub)
    text("just me & the mountains", "serif", 56, W // 2, y, 21.3, 22.85, fill=(235, 225, 205), **sub)
    text("and a waterfall, out of nowhere", "serif", 56, W // 2, y, 25.3, 26.85, fill=(235, 225, 205), **sub)
    # end card
    text("until next time,", "serif", 72, W // 2, 800, 27.4, 29.9, **soft)
    text("Y U N N A N", "serifr", 110, W // 2, 900, 27.9, 29.9, track=8, **soft)


{"20s": build_20, "30s": build_30, "30c": build_30c}.get(CUT, build_62)()


# ---------------------------------------------------------------- per-frame effects


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def draw_items(frame, t):
    for it in ITEMS:
        if not (it["t0"] <= t < it["t1"]):
            continue
        L = it["L"]
        a_in = ease_out((t - it["t0"]) / it["fin"])
        a_out = min(1.0, max(0.0, (it["t1"] - t) / it["fout"]))
        k = a_in * a_out
        if k <= 0.003:
            continue
        dx = dy = 0
        if it["anim"] in ("up", "pop"):
            dy = int((1 - a_in) * it["dist"])
        elif it["anim"] == "left":
            dx = int(-(1 - a_in) * it["dist"])
        x, y = it["x"] + dx, it["y"] + dy
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + L.w), min(H, y + L.h)
        if x1 <= x0 or y1 <= y0:
            continue
        sa = L.alpha[y0 - y:y1 - y, x0 - x:x1 - x] * k
        sr = L.rgb[y0 - y:y1 - y, x0 - x:x1 - x] * k
        reg = frame[y0:y1, x0:x1]
        frame[y0:y1, x0:x1] = reg * (1 - sa) + sr


def altitude_widget(frame, t):
    """Counter during the cable-car ride: lower station 3,356 m -> upper 4,506 m."""
    t0, t1 = ALTITUDE
    if CUT not in ("62s", "30s") or not (t0 <= t < t1):
        return
    p = ease_out((t - t0 - 0.15) / max(0.5, (t1 - t0) * 0.8))
    alt = int(3356 + (4506 - 3356) * p)
    k = min(1, (t - t0) / 0.3) * min(1, (t1 - t) / 0.25)
    img = Image.new("RGBA", (760, 250), (0, 0, 0, 0))
    lbl, _ = text_img("ALTITUDE", "sb", 30, fill=WARM, track=8, pad=0, shadow=0.6)
    num, _ = text_img(f"{alt:,}", "disp", 150, pad=0, shadow=0.6)
    unit, _ = text_img("m", "serif", 90, pad=0, shadow=0.6)
    img.alpha_composite(lbl, (8, 0))
    img.alpha_composite(num, (0, 34))
    img.alpha_composite(unit, (min(num.width + 14, 760 - unit.width), 84))
    L = Layer(img)
    y = 230 + int((1 - min(1, (t - t0) / 0.3)) * 30)
    x = 80
    frame[y:y + L.h, x:x + L.w] = frame[y:y + L.h, x:x + L.w] * (1 - L.alpha * k) + L.rgb * k


_y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
SHADE = 1 - 0.38 * np.clip((_y - 0.55) / 0.45, 0, 1) ** 1.4 - 0.22 * np.clip((0.12 - _y) / 0.12, 0, 1)

rng = np.random.default_rng(3)
GRAIN = [rng.normal(0, 0.016 if THEME == "cinematic" else 0.009, (H // 2, W // 2, 1)).astype(np.float32) for _ in range(6)]


def seg_at(t):
    for s in SEGS:
        if s["start"] <= t < s["end"]:
            return s
    return SEGS[-1]


def camera(t):
    s = seg_at(t)
    u = t - s["start"]
    p = u / s["dur"]
    # slow alternating push-in / pull-out
    z = 1.0 + (0.06 * p if s["i"] % 2 == 0 else 0.06 * (1 - p))
    # punch-in on every cut in the teaser + section hits
    if s["tag"] == "teaser" or any(abs(s["start"] - h) < 1e-6 for h in HITS):
        z += 0.10 * np.exp(-u / 0.14)
    if THEME == "cinematic":  # slow, steady push-in only
        z = 1.0 + 0.07 * p
    elif CUT in ("20s", "30s") and s["tag"] not in ("title", "outro"):
        z += 0.05 * np.exp(-u / 0.12)  # small punch on every beat cut
    dx = dy = 0.0
    for h in BIG_HITS:
        if 0 <= t - h < 0.35:
            amp = 14 * np.exp(-(t - h) / 0.1)
            dx += amp * np.sin(97 * t); dy += amp * np.cos(131 * t)
    return z, dx, dy


# ---------------------------------------------------------------- polaroid freeze / whip / leak
FROZEN = {}


def polaroid(cap, p, label, angle):
    """Freeze-frame shrinking into a tilted polaroid over a blurred copy of itself."""
    k = ease_out(p / 0.35)
    img = Image.fromarray((np.clip(cap, 0, 1) * 255).astype(np.uint8))
    bg = img.resize((W // 6, H // 6), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BILINEAR)
    bg = Image.fromarray((np.asarray(bg, dtype=np.float32) * 0.55).astype(np.uint8))
    sc = 1.0 - 0.27 * k
    iw, ih = int(W * sc), int(H * sc * 0.86)
    photo = img.crop((0, int(H * 0.07), W, int(H * 0.93))).resize((iw, ih), Image.BILINEAR)
    side, bottom = int(28 * k + 2), int(150 * k + 2)
    card = Image.new("RGBA", (iw + 2 * side, ih + side + bottom), (250, 248, 242, 255))
    card.paste(photo, (side, side))
    if k > 0.6 and label:
        f = font("serif", 70)
        d = ImageDraw.Draw(card)
        tw = f.getlength(label)
        d.text(((card.width - tw) / 2, ih + side + bottom * 0.18), label, font=f,
               fill=(60, 60, 60, int(255 * min(1, (k - 0.6) / 0.3))))
    rot = card.rotate(angle * k, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", rot.size, (0, 0, 0, 0))
    sh.putalpha(rot.getchannel("A").point(lambda v: int(v * 0.6)).filter(ImageFilter.GaussianBlur(18)))
    x, y = (W - rot.width) // 2, (H - rot.height) // 2 - int(30 * k)
    bg = bg.convert("RGBA")
    bg.alpha_composite(sh, (x + 10, y + 24))
    bg.alpha_composite(rot, (x, y))
    return np.asarray(bg.convert("RGB"), dtype=np.float32) / 255.0


def hblur(fr, r):
    if r < 2:
        return fr
    pad = np.pad(fr, ((0, 0), (r + 1, r), (0, 0)), mode="edge")
    c = np.cumsum(pad, axis=1, dtype=np.float32)
    return (c[:, 2 * r + 1:] - c[:, :-2 * r - 1]) / (2 * r + 1)


def hshift(fr, dx):
    dx = int(dx)
    if dx == 0:
        return fr
    if dx > 0:
        return np.concatenate([np.repeat(fr[:, :1], dx, 1), fr[:, :-dx]], 1)
    return np.concatenate([fr[:, -dx:], np.repeat(fr[:, -1:], -dx, 1)], 1)


def whip(fr, t, d=0.12):
    for c in WHIPS:
        if c - d <= t < c:
            p = (t - (c - d)) / d
            return hblur(hshift(fr, -W * 0.45 * p ** 2), int(90 * p))
        if c <= t < c + d:
            p = (t - c) / d
            q = 1 - ease_out(p)
            return hblur(hshift(fr, W * 0.45 * q), int(90 * q))
    return fr


_yy, _xx = np.mgrid[0:H:8, 0:W:8].astype(np.float32)


def leak(fr, t, dur=0.8):
    for c in LEAKS:
        u = t - c + 0.1
        if 0 <= u < dur:
            p = u / dur
            a = np.sin(np.pi * p) ** 1.5 * 0.55
            cx, cy = -200 + (W + 400) * p, H * 0.35
            g = np.exp(-(((_xx - cx) / 520) ** 2 + ((_yy - cy) / 900) ** 2))
            g = np.repeat(np.repeat(g, 8, 0), 8, 1)[:H, :W, None]
            col = np.array([1.0, 0.55, 0.22], np.float32)
            return 1 - (1 - fr) * (1 - g * a * col)  # screen blend
    return fr


def bloom(fr):
    """Soft warm halation around highlights."""
    small = fr[::6, ::6]
    lum = small.mean(axis=2, keepdims=True)
    hi = np.clip((lum - 0.62) / 0.38, 0, 1) * small
    im = Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BILINEAR)
    g = np.asarray(im, dtype=np.float32) / 255.0 * np.array([1.0, 0.85, 0.65], np.float32)
    return 1 - (1 - fr) * (1 - 0.45 * g)


def render_frame(raw, t, fi):
    z, dx, dy = camera(t)
    cw, ch = OW / z, OH / z
    cx, cy = OW / 2 + dx, OH / 2 + dy
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    img = Image.frombuffer("RGB", (OW, OH), raw, "raw", "RGB", 0, 1)
    img = img.resize((W, H), Image.BILINEAR, box=box)
    fr = np.asarray(img, dtype=np.float32) / 255.0

    shutter_fl = 0.0
    s_now = seg_at(t)
    if s_now["tag"].startswith("freeze:") and t >= s_now["end"] - FREEZE:
        if s_now["i"] not in FROZEN:
            FROZEN[s_now["i"]] = fr.copy()
        u = t - (s_now["end"] - FREEZE)
        ang = (-4, 3.5, -3)[sum(1 for x in SEGS[:s_now["i"]] if x["tag"].startswith("freeze:")) % 3]
        fr = polaroid(FROZEN[s_now["i"]], u / FREEZE, s_now["tag"][7:], ang)
        shutter_fl = 0.8 * np.exp(-u / 0.05)
    fr = whip(fr, t)

    if THEME == "cinematic":
        fr = bloom(fr)
        fr = leak(fr, t, 1.3)
        for c in DIPS:  # dip to black
            if abs(t - c) < 0.3:
                fr = fr * (abs(t - c) / 0.3) ** 1.5
        fr[:BAR_H] = 0
        fr[H - BAR_H:] = 0
    else:
        # readable text: soft dark gradient at the bottom and a hint at the top
        fr *= SHADE
    draw_items(fr, t)
    altitude_widget(fr, t)
    if THEME != "cinematic":
        fr = leak(fr, t)

    # white flash on hits
    fl = shutter_fl
    for h in BIG_HITS:
        if 0 <= t - h < 0.4:
            fl = max(fl, 0.85 * np.exp(-(t - h) / 0.07))
    for s in SEGS:
        if s["tag"] == "teaser" and 0 <= t - s["start"] < 0.1:
            fl = max(fl, 0.25 * np.exp(-(t - s["start"]) / 0.04))
    if fl > 0.01:
        fr = fr * (1 - fl) + fl

    g = GRAIN[fi % len(GRAIN)]
    fr = fr + np.repeat(np.repeat(g, 2, 0), 2, 1)

    # fade in from black / out to black
    fade = min(1.0, t / (1.0 if THEME == "cinematic" else 0.3), max(0.0, (TOTAL - t) / {"62s": 1.0, "30s": 0.8, "30c": 1.6}.get(CUT, 0.6)))
    fr = fr * fade
    return (np.clip(fr, 0, 1) * 255).astype(np.uint8).tobytes()


# ---------------------------------------------------------------- audio mix
def read_wav(p):
    with wave.open(p) as wf:
        a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
        return a.reshape(-1, wf.getnchannels()), wf.getframerate()


def build_audio(path_out):
    music, sr = read_wav(MUSIC)
    amb_parts = []
    for s in SEGS:
        a, _ = read_wav(os.path.join(WORK, f"seg{s['i']:02d}.wav"))
        n = int(round(s["dur"] * sr))
        a = np.pad(a, ((0, max(0, n - len(a))), (0, 0)))[:n]
        rms = np.sqrt(np.mean(a ** 2)) + 1e-6
        target = {"IMG_9334": 0.09, "IMG_9344": 0.12}.get(s["clip"], 0.035)
        if s["tag"] == "hook":
            target = 0.05
        if THEME == "cinematic":
            target *= 0.6  # let the score lead
        g = min(target / rms, 6.0)
        a = np.tanh(a * g * 2) / 2
        f = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.03 * sr))[:, None]
        amb_parts.append(a * f)
    amb = np.concatenate(amb_parts)
    n = int(TOTAL * sr)
    music = music[:n]
    amb = np.pad(amb, ((0, max(0, n - len(amb))), (0, 0)))[:n]
    t = np.arange(n) / sr
    duck = np.ones(n)
    for seg in SEGS:  # let the waterfall breathe
        if seg["clip"] in ("IMG_9334", "IMG_9344") and seg["tag"] != "teaser":
            duck[(t >= seg["start"]) & (t < seg["end"])] = 0.75
    mix = music * duck[:, None] * 0.9 + amb
    mix *= np.clip((TOTAL - t) / {"62s": 1.2, "30s": 1.0, "30c": 2.0}.get(CUT, 0.7), 0, 1)[:, None]
    mix = np.tanh(mix * 1.1)
    with wave.open(path_out, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- main
def main():
    t_start, t_end = PREVIEW if PREVIEW else (0.0, TOTAL)
    f0, f1 = int(round(t_start * FPS)), int(round(t_end * FPS))
    mixwav = os.path.join(WORK, "mix.wav")
    build_audio(mixwav)
    dec = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-ss", f"{f0 / FPS}", "-i", os.path.join(WORK, "plate.mp4"),
         "-frames:v", str(f1 - f0), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-ss", f"{t_start}", "-t", f"{t_end - t_start}", "-i", mixwav,
         "-map", "0:v", "-map", "1:a",
         "-af", "loudnorm=I=-14:TP=-1.0:LRA=9",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p",
         "-profile:v", "high", "-movflags", "+faststart",
         "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-shortest", OUT],
        stdin=subprocess.PIPE)
    fsz = OW * OH * 3
    for fi in range(f0, f1):
        raw = dec.stdout.read(fsz)
        if len(raw) < fsz:
            break
        enc.stdin.write(render_frame(raw, fi / FPS, fi))
        if fi % 150 == 0:
            print(f"frame {fi}/{f1}", flush=True)
    enc.stdin.close(); enc.wait(); dec.wait()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
