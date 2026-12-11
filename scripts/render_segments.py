"""Cut, retime, grade and scale every EDL segment; then concat into one oversize plate.

usage: python3 render_segments.py SRC_DIR WORK_DIR
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
from edl import FPS, H, OVER, W, timeline  # noqa: E402

SRC, WORK = sys.argv[1], sys.argv[2]
os.makedirs(WORK, exist_ok=True)
OW, OH = int(W * OVER) // 2 * 2, int(H * OVER) // 2 * 2

# warm highlights / teal shadows, a touch more punch, soft vignette
GRADE = (
    "eq=contrast=1.07:saturation=1.18:gamma=0.98,"
    "colorbalance=rs=-0.04:gs=0.0:bs=0.05:rh=0.05:gh=0.01:bh=-0.04,"
    "vignette=angle=0.45"
)


def atempo_chain(speed):
    parts, s = [], speed
    while s > 2.0:
        parts.append("atempo=2.0"); s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5"); s /= 0.5
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def render(seg):
    src = os.path.join(SRC, seg["clip"] + ".MOV")
    span = seg["dur"] * seg["speed"]
    v = os.path.join(WORK, f"seg{seg['i']:02d}.mp4")
    a = os.path.join(WORK, f"seg{seg['i']:02d}.wav")
    vf = (
        f"setpts=(PTS-STARTPTS)/{seg['speed']},fps={FPS},"
        f"scale={OW}:{OH}:force_original_aspect_ratio=increase:flags=lanczos,crop={OW}:{OH},"
        f"{GRADE},format=yuv420p"
    )
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-ss", f"{seg['sin']}", "-t", f"{span}", "-i", src,
        "-map", "0:v:0", "-vf", vf, "-frames:v", str(round(seg["dur"] * FPS)),
        "-c:v", "libx264", "-preset", "fast", "-crf", "14", v,
    ], check=True)
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-ss", f"{seg['sin']}", "-t", f"{span}", "-i", src,
        "-map", "0:a:0", "-af",
        f"{atempo_chain(seg['speed'])},aresample=48000,apad,atrim=0:{seg['dur']},"
        "afade=t=in:d=0.03,afade=t=out:st=" + f"{seg['dur'] - 0.04}:d=0.04",
        "-ac", "2", a,
    ], check=True)
    return seg["i"]


segs = timeline()
with ThreadPoolExecutor(2) as ex:
    for i in ex.map(render, segs):
        print("done seg", i, flush=True)

with open(os.path.join(WORK, "list.txt"), "w") as f:
    for s in segs:
        f.write(f"file 'seg{s['i']:02d}.mp4'\n")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i",
                os.path.join(WORK, "list.txt"), "-c", "copy", os.path.join(WORK, "plate.mp4")], check=True)
print("plate done")
