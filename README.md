# Solo in Yunnan: travel reels

- `output/solo-in-yunnan-30s-cinematic.mp4`: 30 s, cinematic film theme (teal & gold grade, letterbox, all text as subtitles, upbeat vocal-chop track from `scripts/make_music_viral.py`; `CUT=30c`)
- `output/solo-in-yunnan-30s-cinematic-no-music.mp4`: same video with natural sound only, to add a trending sound in TikTok/Instagram
- `output/solo-in-yunnan-30s.mp4`: a 30 s highlight reel: cold-open hook, very fast cuts on the drop, whip pans, polaroid freeze-frames, speed ramps, a selfie collage
- `output/solo-in-yunnan-20s.mp4`: a 20 s cut, Dali → Lijiang → Shangri-La (Tiger Leaping Gorge)
- `output/solo-in-yunnan.mp4`: the 62 s cut, Lijiang → Tiger Leaping Gorge → Kunming

Build the shorter cuts by setting `CUT=30s` or `CUT=20s` before running the three scripts below.

`output/solo-in-yunnan.mp4`: a 62 s vertical (1080×1920, 30 fps) reel built from 14 iPhone clips (Nov 4–6, 2026).

**Structure (120 BPM, every cut on the beat)**
| Time | Section | Footage |
|---|---|---|
| 0–4 s | Hook: "what happens when you travel to Yunnan alone?" | cable-car window shot |
| 4–8 s | Drop: 8-cut teaser montage with punch-ins and flashes | best moments from all 3 days |
| 8–10 s | Title: SOLO *in Yunnan* | Jade Dragon Snow Mountain |
| 10–26 s | Day 1: Jade Dragon Snow Mountain, with an altitude counter (3,356 → 4,506 m) | cable car, summit, descent |
| 26–46 s | Day 2: Tiger Leaping Gorge | trail, cliffs, waterfall (60 fps slow-mo), viewpoint |
| 46–56 s | Day 3: Kunming | streets, Shuncheng Mosque |
| 56–62 s | Outro: "solo, not lonely." | mountain wide |

The music is an original track synthesized in code (`scripts/make_music.py`), so there are no copyright claims when you post it. Natural sound (waterfall, wind, streets) is mixed underneath. Loudness is normalized to −14 LUFS for social platforms.

## Rebuild
```
python3 scripts/render_segments.py "<folder of .MOV clips>" work/
python3 scripts/make_music.py work/music.wav
python3 scripts/composite.py work/ work/music.wav output/solo-in-yunnan.mp4
```
Edit `scripts/edl.py` to change clips and timing, and `scripts/composite.py` to change text.

# The Last Light: an animated short story

`output/the-last-light.mp4`: a 66 s vertical (1080×1920, 30 fps) animated story, drawn entirely in code (no footage). An old lighthouse keeper lights his lamp every night for forty years though no ship passes. A storm breaks the lamp, and that night the sea fills with lanterns: sailors who had steered home by his beam come to light the way for him.

The score (piano, pads, ocean, rain, thunder synced to the lightning) is synthesized in `scripts/story_music.py`, so it is free of copyright claims.

```
python3 scripts/story_music.py work/story_music.wav
ffmpeg -i work/story_music.wav -af loudnorm=I=-14:TP=-1.5 work/story_music_norm.wav
python3 scripts/story_last_light.py work/story_music_norm.wav output/the-last-light.mp4
```
Edit `SUBS` in `scripts/story_last_light.py` to change the text; `--still T out.png` renders a single frame.
