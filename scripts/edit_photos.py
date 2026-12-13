"""Soft, warm 'clean girl' edit for the facial-day photos.

Usage: python3 scripts/edit_photos.py <selfie.jpg> <room.jpg> <bed.jpg> <out_dir>

Each photo is cropped to 4:5 or 3:4, then gets the same grade: warm cream tones,
lifted shadows, soft highlight glow and fine grain. The selfie also gets light
skin smoothing and brightening on the face only, kept subtle so it still looks
like you.
"""
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageOps


def load(path):
    return np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB")).astype(np.float32) / 255


def curve(x, pts):
    xs, ys = zip(*pts)
    return np.interp(x, xs, ys)


def grade(img, warmth=1.0, glow=0.18, sat=0.88):
    # Tone: lift blacks, soften highlights, gentle S in the mids.
    img = curve(img, [(0, 0.06), (0.25, 0.25), (0.5, 0.53), (0.75, 0.80), (1, 0.97)])
    # Warm cream white balance.
    img = img * np.array([1 + 0.035 * warmth, 1 + 0.01 * warmth, 1 - 0.04 * warmth])
    # Slight desaturation for a soft, editorial look.
    lum = img @ np.array([0.299, 0.587, 0.114])
    img = lum[..., None] + (img - lum[..., None]) * sat
    # Highlight glow (bloom): blurred highlights screened on top.
    hi = np.clip((img - 0.6) / 0.4, 0, 1)
    k = int(max(img.shape[:2]) * 0.02) | 1
    bloom = cv2.GaussianBlur(hi * img, (0, 0), k)
    img = 1 - (1 - img) * (1 - bloom * glow * 2)
    # Fine grain.
    rng = np.random.default_rng(7)
    img = img + rng.normal(0, 0.012, img.shape[:2])[..., None]
    return np.clip(img, 0, 1)


def soft_skin(img, cx, cy, rx, ry, strength=0.65, brighten=0.04):
    h, w = img.shape[:2]
    u8 = (img * 255).astype(np.uint8)
    smooth = cv2.bilateralFilter(u8, 0, 22, 9).astype(np.float32) / 255
    smooth = cv2.bilateralFilter((smooth * 255).astype(np.uint8), 0, 18, 6).astype(np.float32) / 255
    # Keep fine texture so skin doesn't look plastic.
    detail = img - cv2.GaussianBlur(img, (0, 0), 1.2)
    smooth = smooth + detail * 0.35
    yy, xx = np.mgrid[0:h, 0:w]
    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    mask = np.clip(1.4 - d, 0, 1)
    mask = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), rx * 0.25)[..., None]
    out = img * (1 - mask * strength) + smooth * mask * strength
    # A little brightness and warmth on the face ("glow").
    out = out + mask * np.array([brighten, brighten * 0.8, brighten * 0.6])
    return np.clip(out, 0, 1)


def vignette(img, amount=0.12):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    return img * (1 - amount * np.clip(d - 0.5, 0, 1)[..., None])


def save(img, path):
    Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=95, subsampling=0)


def main(selfie, room, bed, out):
    os.makedirs(out, exist_ok=True)

    # 1. Mirror selfie: face smoothing first (coords in the upright 1932x2576 frame), then 4:5 crop.
    img = load(selfie)
    img = soft_skin(img, cx=910, cy=1190, rx=62, ry=82)
    img = img[800:2576, 290:1711]
    save(vignette(grade(img, warmth=1.1, glow=0.2)), f"{out}/1-mirror-selfie.jpg")

    # 2. Treatment room: 3:4 crop that leaves out the before/after posters.
    img = load(room)[560:2133, 380:1560]
    save(vignette(grade(img, warmth=0.8, glow=0.22, sat=0.85)), f"{out}/2-treatment-room.jpg")

    # 3. Facial bed: 4:5 crop.
    img = load(bed)[80:2495, :]
    save(vignette(grade(img, warmth=1.0, glow=0.15)), f"{out}/3-facial-bed.jpg")


if __name__ == "__main__":
    main(*sys.argv[1:5])
