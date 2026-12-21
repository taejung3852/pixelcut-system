#!/usr/bin/env bash
set -euo pipefail

# Fast HUD-only re-composite (~18s/ep) when Blender Cycles frames & audio_master.wav already exist.
# Usage: ./scripts/recomp_hud.sh episodes/01-example

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EP_ARG="${1:?Usage: $0 episodes/NN-slug}"
EP_DIR="$ROOT/$EP_ARG"
SLUG="$(basename "$EP_DIR")"
OUT_MP4="$ROOT/exports/${SLUG}-short.mp4"
OUT_THUMB="$ROOT/exports/${SLUG}-thumb.jpg"

cd "$ROOT"
mkdir -p "$ROOT/exports"

if [ ! -f "$EP_DIR/build/blender_frames/frame_0001.png" ]; then
  echo "ERROR: Missing blender_frames in $EP_DIR/build/blender_frames" >&2
  exit 1
fi

echo "[recomp_hud] 1/3 Rendering upgraded HUD overlay -> $EP_ARG"
node scripts/render_hud.mjs --episode "$EP_ARG"

echo "[recomp_hud] 2/3 Compositing final MP4 (Grade C Vivid Punch) -> exports/${SLUG}-short.mp4"
ffmpeg -y -v error \
  -framerate 30 -i "$EP_DIR/build/blender_frames/frame_%04d.png" \
  -i "$EP_DIR/build/hud_overlay.mov" \
  -i "$EP_DIR/build/audio_master.wav" \
  -filter_complex "[0:v]eq=contrast=1.17:saturation=1.32:gamma=0.93:brightness=-0.024,unsharp=5:5:0.75:5:5:0.0[bg];[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[v]" \
  -map "[v]" -map 2:a \
  -c:v libx264 -preset slow -crf 14 -profile:v high -level 4.2 \
  -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -movflags +faststart -shortest \
  "$OUT_MP4"

echo "[recomp_hud] 3/3 Re-capturing 6~8s spoiler-free thumbnail -> exports/${SLUG}-thumb.jpg"
node scripts/extract_thumb.mjs --episode "$EP_ARG"

echo "[recomp_hud] DONE -> $OUT_MP4 + $OUT_THUMB"
