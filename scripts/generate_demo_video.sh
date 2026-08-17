#!/usr/bin/env bash
# Generate docs/evidence/demo.mp4 from a real offline CLI walkthrough.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT_DIR="$ROOT/docs/evidence"
TMP_DIR="$(mktemp -d)"
TRANSCRIPT="$OUT_DIR/demo_transcript.txt"
FRAMES="$TMP_DIR/frames"

mkdir -p "$OUT_DIR" "$FRAMES"
cd "$ROOT"
pip install -e ".[dev]" >/dev/null

{
  echo "=== Model Lineage Guard (~90s demo) ==="
  echo
  echo "$ mlguard demo-report --out $TMP_DIR/demo --write-back dry-run"
  mlguard demo-report --out "$TMP_DIR/demo" --write-back dry-run
  echo
  echo "$ mlguard demo-report --out $TMP_DIR/gate --write-back dry-run --fail-on high"
  set +e
  mlguard demo-report --out "$TMP_DIR/gate" --write-back dry-run --fail-on high
  gate_code=$?
  set -e
  echo "Exit code: $gate_code (expected 3 for CI gate)"
} | tee "$TRANSCRIPT"

python3 - <<'PY' "$TRANSCRIPT" "$FRAMES"
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

transcript = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
frames_dir = Path(sys.argv[2])
chunks: list[list[str]] = []
current: list[str] = []
for line in transcript:
    current.append(line)
    if len(current) >= 16:
        chunks.append(current)
        current = []
if current:
    chunks.append(current)

font = ImageFont.load_default()
width, height = 1280, 720
seconds_per_chunk = 90 / max(len(chunks), 1)
fps = 2
frames_per_chunk = max(int(seconds_per_chunk * fps), 1)

frame_index = 0
for chunk in chunks:
    image = Image.new("RGB", (width, height), color=(17, 17, 17))
    draw = ImageDraw.Draw(image)
    y = 40
    for line in chunk:
        draw.text((40, y), line[:110], fill=(230, 230, 230), font=font)
        y += 22
    for _ in range(frames_per_chunk):
        image.save(frames_dir / f"frame_{frame_index:04d}.png")
        frame_index += 1

print(frame_index)
PY

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg not found; transcript saved to $TRANSCRIPT"
  exit 0
fi

ffmpeg -y -framerate 2 -i "$FRAMES/frame_%04d.png" \
  -c:v libx264 -pix_fmt yuv420p "$OUT_DIR/demo.mp4"

echo "Wrote $OUT_DIR/demo.mp4"
