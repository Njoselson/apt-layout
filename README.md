# apt-layout

Floor plans and area estimates from apartment walkthrough videos. Built for a
2026 Brooklyn apartment hunt: one phone video per apartment in, one PNG floor
plan plus usable and total m² out.

![305 Ocean Ave](apartments/305-ocean-ave/305-ocean-ave.png)

## How it works

1. **Extract** frames and a transcript from the video
   (`scripts/extract.sh`).
2. **Trace** the walkthrough: a model reads the contact sheets following
   [`docs/trace-brief.md`](docs/trace-brief.md) and writes a text log of rooms,
   doorways, turns, windows and size references.
3. **Ask** the person who visited the layout questions the video can't answer:
   what you face when you walk in, which wall each room's windows are on, and
   the order of the rooms.
4. **Describe** the rooms in `apartments/<slug>/rooms.json`.
5. **Render** the plan and the areas (`scripts/plan.py`), then correct and
   re-render until it matches.

Scale comes from standard objects (interior door 0.8 m, base cabinets 0.6 m
deep, stove 0.76 m, tub 1.5 m, beds). Expect ±15–20% on the totals; sizes from
video frames tend to run small.

## Requirements

- `ffmpeg`, `librsvg` (`rsvg-convert`): `brew install ffmpeg librsvg`
- `mlx_whisper` for transcripts (Apple Silicon): `uv tool install mlx-whisper`
- Python 3 (standard library only)

## Usage

```bash
# Frames, transcript and contact sheets into work/<slug>/ (git-ignored)
scripts/extract.sh 305-ocean-ave ~/Downloads/apt\ vids/IMG_2880.MOV
SHEET_FPS=2 scripts/extract.sh <slug> <video>   # half-second detail

# Render the plan, print the area table, write metrics
python3 scripts/plan.py apartments/305-ocean-ave/rooms.json
```

`plan.py` writes `apartments/<slug>/<slug>.png`, adds per-room and total areas
to `rooms.json`, writes `metrics.json`, and rebuilds the comparison table
`apartments/metrics.csv`.

## rooms.json

Coordinates are metres, x to the right and y downward. Each room is either a
rectangle or a polygon:

```json
{
 "name": "305 Ocean Ave",
 "entrance": {"room": "hall", "side": "bottom", "at": 0.15},
 "rooms": [
  {"id": "living", "name": "Living", "x": 3.5, "y": 9.0, "w": 5.5, "h": 4.0,
   "range": [0.9, 1.1], "windows": [["right", 0.6, 0.9]], "doors": [["top", 0.1, 1.2]]},
  {"id": "br_b", "name": "Bedroom B", "poly": [[1.2, 0], [4.2, 0.9], [4.2, 5.1], [1.2, 5.1]],
   "range": [0.9, 1.1], "windows": [[0, 1.0, 1.0]]},
  {"id": "hall", "name": "Hall", "x": 3.5, "y": 13.0, "w": 1.2, "h": 2.0,
   "usable": false, "open": ["top"]}
 ]
}
```

- `windows` and `doors` are `[side, offset, width]`. Rectangles use `top`,
  `bottom`, `left` and `right`; polygons use an edge index (edge *i* runs from
  point *i* to point *i+1*).
- `open` lists sides drawn as an open wall (dashed).
- `range` is the low/high multiplier on side lengths, used for the area range.
- `usable: false` marks halls, baths, closets and laundry. These count toward
  the total but not the usable area.
- Bedrooms are rooms whose id starts with `br` or is `master`. Baths are ids
  starting with `bath` or `ensuite` (1) and `halfbath` (0.5).
- Gross area is the net total plus 8% for walls.

## Layout

```text
apartments/<slug>/   rooms.json, metrics.json, <slug>.png
apartments/index.tsv source video per apartment
apartments/metrics.csv comparison across apartments
docs/trace-brief.md  brief for the frame-reading model
scripts/             extract.sh, plan.py
work/                frames, sheets, transcripts (not committed)
```
