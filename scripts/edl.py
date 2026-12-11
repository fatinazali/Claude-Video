"""Edit decision list for the Yunnan solo-travel reel.

120 BPM -> 1 beat = 0.5 s, 1 bar = 2 s. Every cut lands on a beat.
Each entry: (clip, source_in_seconds, output_duration, speed, tag)
speed > 1 = sped up, < 1 = slow motion (sources are 60 fps).
"""

BPM = 120
FPS = 30
W, H = 1080, 1920
OVER = 1.1  # segments rendered 10% oversize for zoom / punch moves

SEGMENTS = [
    # --- HOOK (0-4s): quiet, pensive shot + question text
    ("IMG_9220", 6.0, 4.0, 1.0, "hook"),
    # --- DROP teaser montage (4-8s): 8 quick cuts on every beat
    ("IMG_9344", 6.0, 0.5, 1.0, "teaser"),
    ("IMG_9175", 5.0, 0.5, 1.0, "teaser"),
    ("IMG_9306", 0.5, 0.5, 1.0, "teaser"),
    ("IMG_9290", 9.5, 0.5, 1.0, "teaser"),
    ("IMG_9434", 2.0, 0.5, 1.0, "teaser"),
    ("IMG_9203", 3.0, 0.5, 1.0, "teaser"),
    ("IMG_9334", 4.0, 0.5, 1.0, "teaser"),
    ("IMG_9371", 6.5, 0.5, 1.0, "teaser"),
    # --- TITLE (8-10s)
    ("IMG_9154", 0.2, 2.0, 1.0, "title"),
    # --- DAY 1: Jade Dragon Snow Mountain (10-26s)
    ("IMG_9154", 2.2, 2.0, 1.5, "d1"),
    ("IMG_9154", 9.0, 2.0, 1.0, "d1"),
    ("IMG_9175", 4.3, 2.0, 1.0, "d1"),
    ("IMG_9172", 8.5, 2.0, 2.0, "d1"),
    ("IMG_9203", 1.0, 2.0, 2.0, "d1"),
    ("IMG_9203", 18.5, 2.0, 1.0, "d1"),
    ("IMG_9175", 0.2, 2.0, 1.5, "d1"),
    ("IMG_9220", 2.5, 2.0, 1.0, "d1"),
    # --- DAY 2: Tiger Leaping Gorge (26-46s)
    ("IMG_9290", 0.0, 2.0, 1.5, "d2"),
    ("IMG_9290", 3.2, 2.0, 1.0, "d2"),
    ("IMG_9306", 0.0, 2.0, 1.5, "d2"),
    ("IMG_9306", 4.5, 2.0, 2.0, "d2"),
    ("IMG_9290", 11.0, 2.0, 1.0, "d2"),
    ("IMG_9306", 16.0, 2.0, 1.0, "d2"),
    ("IMG_9334", 2.5, 2.0, 2.0, "d2"),
    ("IMG_9344", 5.0, 2.0, 0.5, "d2"),   # real 60fps slow-mo
    ("IMG_9371", 2.0, 4.0, 2.0, "d2"),
    # --- DAY 3: Kunming (46-56s)
    ("IMG_9424", 0.2, 2.0, 1.0, "d3"),
    ("IMG_9428", 2.8, 2.0, 1.0, "d3"),
    ("IMG_9434", 0.5, 2.0, 1.0, "d3"),
    ("IMG_9432", 0.0, 2.0, 1.0, "d3"),
    ("IMG_9434", 4.5, 2.0, 1.0, "d3"),
    # --- OUTRO (56-62s)
    ("IMG_9154", 0.0, 6.0, 0.9, "outro"),
]


def timeline():
    t = 0.0
    out = []
    for i, (clip, sin, dur, spd, tag) in enumerate(SEGMENTS):
        out.append(dict(i=i, clip=clip, sin=sin, dur=dur, speed=spd, tag=tag, start=t, end=t + dur))
        t += dur
    return out


TOTAL = sum(s[2] for s in SEGMENTS)
