"""Edit decision list for the Yunnan solo-travel reel.

120 BPM -> 1 beat = 0.5 s, 1 bar = 2 s. Every cut lands on a beat.
Each entry: (clip, source_in_seconds, output_duration, speed, tag)
speed > 1 = sped up, < 1 = slow motion (sources are 60 fps).
"""

import os

CUT = os.environ.get("CUT", "62s")  # "62s" (Lijiang/Gorge/Kunming) or "20s" (Dali/Lijiang/Shangri-La)
BPM = 120
FPS = 30
W, H = 1080, 1920
OVER = 1.1  # segments rendered 10% oversize for zoom / punch moves

SEGMENTS_62 = [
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

# music / effects map for the 62 s cut: (start, end, style)
SECTIONS_62 = [(0, 4, "intro"), (4, 8, "drop"), (8, 10, "title"), (10, 26, "main"),
               (26, 46, "main2"), (46, 56, "light"), (56, 62, "outro")]
RISERS_62 = [(4, 2.0), (10, 1.0), (26, 2.0), (46, 2.0)]
IMPACTS_62 = [(4, 0.6), (8, 0.6), (26, 0.6), (46, 0.6), (56, 0.35)]
HITS_62 = [4.0, 8.0, 10.0, 26.0, 46.0]
BIG_HITS_62 = [4.0, 8.0, 26.0, 46.0]

# ---------------------------------------------------------------- 20 s cut
# Dali -> Lijiang -> Shangri-La (Tiger Leaping Gorge sits in Shangri-La county)
SEGMENTS_20 = [
    ("IMG_9052", 12.5, 2.0, 1.0, "title"),    # Blue Moon Valley boardwalk + snow peak
    # DALI 2-5
    ("IMG_8875", 4.0, 1.0, 2.0, "dali"),
    ("IMG_8881", 0.5, 1.0, 2.0, "dali"),
    ("IMG_8881", 10.5, 1.0, 1.0, "dali"),
    # LIJIANG 5-13
    ("IMG_8926", 9.0, 1.0, 1.5, "lijiang"),   # old town at night
    ("IMG_9045", 6.8, 1.0, 1.5, "lijiang"),   # Blue Moon Valley
    ("IMG_9052", 19.0, 1.0, 1.0, "lijiang"),
    ("IMG_9147", 3.0, 1.0, 1.0, "lijiang"),   # Impression Lijiang show
    ("IMG_9175", 4.5, 1.0, 1.0, "lijiang"),   # cable car
    ("IMG_9203", 2.0, 1.0, 2.0, "lijiang"),
    ("IMG_9203", 18.7, 1.0, 1.0, "lijiang"),
    ("IMG_9220", 6.0, 1.0, 1.0, "lijiang"),
    # SHANGRI-LA 13-18
    ("IMG_9338", 2.5, 1.0, 1.5, "shangrila"),  # gorge trail
    ("IMG_9350", 18.5, 1.0, 2.0, "shangrila"),
    ("IMG_9290", 11.0, 1.0, 1.0, "shangrila"),
    ("IMG_9344", 5.2, 1.0, 0.5, "shangrila"),  # waterfall slow-mo
    ("IMG_9376", 2.0, 1.0, 1.0, "shangrila"),  # Shangri-La town
    # OUTRO 18-20
    ("IMG_9371", 3.0, 2.0, 2.0, "outro"),
]
SECTIONS_20 = [(0, 2, "intro"), (2, 13, "main"), (13, 18, "main2"), (18, 20.5, "outro")]
RISERS_20 = [(2, 2.0), (5, 0.5), (13, 1.0)]
IMPACTS_20 = [(2, 0.6), (13, 0.45), (18, 0.3)]
HITS_20 = [2.0, 5.0, 13.0]
BIG_HITS_20 = [2.0, 13.0]

# ---------------------------------------------------------------- 30 s highlight reel
# no stop cards, just the best moments in order; drop at 2 s, second lift at 18 s
SEGMENTS_30 = [
    ("IMG_9052", 12.5, 2.0, 1.0, "title"),
    ("IMG_8875", 4.0, 1.0, 2.0, "hl"),
    ("IMG_8881", 0.5, 1.0, 2.0, "hl"),
    ("IMG_8881", 10.5, 1.5, 1.0, "hl"),
    ("IMG_8926", 9.0, 1.5, 1.5, "hl"),
    ("IMG_9045", 0.5, 1.0, 1.5, "hl"),
    ("IMG_9045", 6.8, 1.0, 1.5, "hl"),
    ("IMG_9052", 19.0, 1.5, 1.0, "hl"),
    ("IMG_9147", 3.0, 1.5, 1.0, "hl"),
    ("IMG_9154", 2.2, 1.0, 1.5, "hl"),
    ("IMG_9175", 4.5, 1.0, 1.0, "hl"),
    ("IMG_9203", 2.0, 1.0, 2.0, "hl"),
    ("IMG_9203", 18.7, 1.0, 1.0, "hl"),
    ("IMG_9220", 5.0, 2.0, 1.0, "hl"),
    ("IMG_9338", 2.5, 1.0, 1.5, "hl"),
    ("IMG_9350", 18.5, 1.0, 2.0, "hl"),
    ("IMG_9306", 4.5, 1.0, 2.0, "hl"),
    ("IMG_9290", 11.0, 1.0, 1.0, "hl"),
    ("IMG_9334", 2.5, 1.0, 2.0, "hl"),
    ("IMG_9344", 5.2, 1.5, 0.5, "hl"),
    ("IMG_9376", 2.0, 1.5, 1.0, "hl"),
    ("IMG_9371", 2.0, 4.0, 2.0, "outro"),
]
SECTIONS_30 = [(0, 2, "intro"), (2, 18, "main"), (18, 26, "main2"), (26, 30.5, "outro")]
RISERS_30 = [(2, 2.0), (18, 1.5)]
IMPACTS_30 = [(2, 0.6), (18, 0.5), (26, 0.3)]
HITS_30 = [2.0, 18.0]
BIG_HITS_30 = [2.0, 18.0]

if CUT == "30s":
    SEGMENTS, SECTIONS, RISERS, IMPACTS, HITS, BIG_HITS = (
        SEGMENTS_30, SECTIONS_30, RISERS_30, IMPACTS_30, HITS_30, BIG_HITS_30)
elif CUT == "20s":
    SEGMENTS, SECTIONS, RISERS, IMPACTS, HITS, BIG_HITS = (
        SEGMENTS_20, SECTIONS_20, RISERS_20, IMPACTS_20, HITS_20, BIG_HITS_20)
else:
    SEGMENTS, SECTIONS, RISERS, IMPACTS, HITS, BIG_HITS = (
        SEGMENTS_62, SECTIONS_62, RISERS_62, IMPACTS_62, HITS_62, BIG_HITS_62)
DROP = SECTIONS[1][0]


def timeline():
    t = 0.0
    out = []
    for i, (clip, sin, dur, spd, tag) in enumerate(SEGMENTS):
        out.append(dict(i=i, clip=clip, sin=sin, dur=dur, speed=spd, tag=tag, start=t, end=t + dur))
        t += dur
    return out


TOTAL = sum(s[2] for s in SEGMENTS)
