"""Cut, retime, grade and scale every EDL segment; then concat into one oversize plate.

usage: python3 render_segments.py SRC_DIR WORK_DIR
"""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(__file__))
from edl import COLLAGE, FPS, H, OVER, THEME, W, timeline  # noqa: E402

SRC, WORK = sys.argv[1], sys.argv[2]
os.makedirs(WORK, exist_ok=True)
OW, OH = int(W * OVER) // 2 * 2, int(H * OVER) // 2 * 2

# warm highlights / teal shadows, a touch more punch, soft vignette
GRADE = (
    "eq=contrast=1.07:saturation=1.18:gamma=0.98,"
    "colorbalance=rs=-0.04:gs=0.0:bs=0.05:rh=0.05:gh=0.01:bh=-0.04,"
    "vignette=angle=0.45"
)
if THEME == "cinematic":
    # teal shadows, gold highlights, gently faded blacks (film print), heavier vignette
    GRADE = (
        "eq=contrast=1.12:saturation=0.9:gamma=0.96,"
        "colorbalance=rs=-0.10:gs=-0.02:bs=0.10:rm=-0.02:bm=0.02:rh=0.09:gh=0.03:bh=-0.08,"
        "curves=all='0/0.045 0.25/0.21 0.75/0.79 1/0.95',"
        "vignette=angle=0.6"
    )


def atempo_chain(speed):
    parts, s = [], speed
    while s > 2.0:
        parts.append("atempo=2.0"); s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5"); s /= 0.5
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def render_collage(seg, v, a):
    """Three selfie strips sliding in (left, right, left) with thin white separators."""
    sh = OH // 3 // 2 * 2
    args = ["ffmpeg", "-v", "error", "-y"]
    for clip, sin in COLLAGE:
        args += ["-ss", f"{sin}", "-t", f"{seg['dur'] + 0.2}", "-i", os.path.join(SRC, clip + ".MOV")]
    fc = []
    for k in range(3):
        fc.append(f"[{k}:v]setpts=PTS-STARTPTS,fps={FPS},scale={OW}:-2:flags=lanczos,crop={OW}:{sh}[s{k}]")
    fc.append(f"color=black:s={OW}x{OH}:r={FPS}:d={seg['dur']}[bg]")
    xs = [
        "if(lt(t,0.18),-w+w*t/0.18,0)",
        "if(lt(t,0.06),W,if(lt(t,0.24),w*(1-(t-0.06)/0.18),0))",
        "if(lt(t,0.12),-w,if(lt(t,0.30),-w+w*(t-0.12)/0.18,0))",
    ]
    prev = "bg"
    for k in range(3):
        fc.append(f"[{prev}][s{k}]overlay=x='{xs[k]}':y={k * sh}:eval=frame[o{k}]")
        prev = f"o{k}"
    fc.append(f"[{prev}]drawbox=x=0:y={sh - 3}:w=iw:h=6:color=white@0.9:t=fill,"
              f"drawbox=x=0:y={2 * sh - 3}:w=iw:h=6:color=white@0.9:t=fill,{GRADE},format=yuv420p[out]")
    subprocess.run(args + ["-filter_complex", ";".join(fc), "-map", "[out]",
                           "-frames:v", str(round(seg["end"] * FPS) - round(seg["start"] * FPS)),
                           "-c:v", "libx264", "-preset", "fast", "-crf", "14", v], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", f"{seg['dur']}", a], check=True)
    return seg["i"]


def render(seg):
    if seg["clip"] == "COLLAGE":
        return render_collage(seg, os.path.join(WORK, f"seg{seg['i']:02d}.mp4"),
                              os.path.join(WORK, f"seg{seg['i']:02d}.wav"))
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
        "-map", "0:v:0", "-vf", vf, "-frames:v", str(round(seg["end"] * FPS) - round(seg["start"] * FPS)),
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
