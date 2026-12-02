#!/usr/bin/env bash
# Extract frames + transcript for one apartment.
# Usage: scripts/extract.sh <label> <video> [<video> ...]
# Output: work/<label>/{frames/<video>_<sec>.jpg, <video>.json, <video>.txt}
set -euo pipefail
label=$1; shift
out="$(cd "$(dirname "$0")/.." && pwd)/work/$label"
mkdir -p "$out/frames"
interval=${INTERVAL:-2}
sheet_fps=${SHEET_FPS:-1}  # 2 = half-second detail

for v in "$@"; do
  name=$(basename "${v%.*}")
  # One frame every $interval seconds, 960px wide, filename = seconds into video
  ffmpeg -v error -y -i "$v" -vf "fps=1/$interval,scale=960:-2" -q:v 4 "$out/frames/${name}_%04d.jpg"
  for f in "$out/frames/${name}"_[0-9]*.jpg; do
    n=$(basename "$f" .jpg); n=${n##*_}
    mv "$f" "$out/frames/${name}_t$(printf '%04d' $(( (10#$n - 1) * interval ))).jpg"
  done
  ffmpeg -v error -y -i "$v" -vn -ac 1 -ar 16000 "$out/$name.wav"
  mlx_whisper "$out/$name.wav" --model mlx-community/whisper-large-v3-turbo \
    --language en --output-dir "$out" --output-format all >/dev/null
  rm "$out/$name.wav"
  # $sheet_fps fps contact sheets, 5x4 tiles = 20 frames per sheet, row-major; tile n = frame n-1 (seconds = (n-1)/sheet_fps)
  mkdir -p "$out/f1/$name" "$out/sheets"
  ffmpeg -v error -y -i "$v" -vf "fps=$sheet_fps,scale=300:-2" -q:v 4 "$out/f1/$name/%04d.jpg"
  ffmpeg -v error -y -pattern_type glob -i "$out/f1/$name/*.jpg" \
    -vf "tile=5x4:padding=4:color=red" -q:v 3 "$out/sheets/${name}_%02d.jpg"
done
ls "$out/frames" | wc -l
