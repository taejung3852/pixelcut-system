#!/usr/bin/env bash
set -euo pipefail

# PixelCut 1-Command Episode Production CLI (Video + 6~8s Spoiler-Free Thumbnail Set)
# Usage: ./scripts/make_short.sh episodes/NN-slug [samples=12]
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$WORKSPACE"

EP_DIR="${1:-episodes/01-example}"
SAMPLES="${2:-12}"
RESUME_ARG="${3:-}"
SLUG="$(node -e "console.log(JSON.parse(require('fs').readFileSync(process.argv[1],'utf8')).slug)" "$EP_DIR/config.json")"

mkdir -p "$EP_DIR/build/blender_frames" exports
if [ "$RESUME_ARG" = "--resume" ]; then
  # Drop newest frame in case previous run was interrupted mid-write
  LAST_F="$(ls -t "$EP_DIR/build/blender_frames/frame_"*.png 2>/dev/null | head -n 1 || true)"
  if [ -n "$LAST_F" ]; then rm -f "$LAST_F"; fi
  EXISTING="$(ls "$EP_DIR/build/blender_frames/frame_"*.png 2>/dev/null | wc -l | tr -d ' ')"
  echo "[RESUME] Preserving $EXISTING completed frames in $EP_DIR/build/blender_frames"
else
  rm -f "$EP_DIR/build/blender_frames/frame_"*.png
fi

echo "[1/5] Generating strict 14-pass H<->V 222-cut plan ($EP_DIR)..."
node scripts/plan_cuts.mjs --episode "$EP_DIR"

echo "[2/5] Building silky-warm wood-tapping ASMR audio & mastering (-14~-16 LUFS / TP <= -1.3 dBFS)..."
node scripts/generate_audio.mjs --episode "$EP_DIR"
ffmpeg -y -i "$EP_DIR/build/audio_raw.wav" -af "volume=13.3dB,alimiter=limit=0.78:attack=1.5:release=35:level=disabled" -ar 48000 -ac 2 "$EP_DIR/build/audio_master.wav"

echo "[3/5] Rendering transparent bilingual SVG HUD & Blender Cycles Metal GPU frames (samples=$SAMPLES)..."
node scripts/render_hud.mjs --episode "$EP_DIR"
if [ "$RESUME_ARG" = "--resume" ]; then
  blender -b --python scripts/blender_render.py -- --episode "$EP_DIR" --samples "$SAMPLES" --resume
else
  blender -b --python scripts/blender_render.py -- --episode "$EP_DIR" --samples "$SAMPLES"
fi

echo "[4/5] Compositing HUD + Cycles frames (Grade C Vivid Punch) + mastered ASMR audio -> exports/${SLUG}-short.mp4"
OUT="exports/${SLUG}-short.mp4"
ffmpeg -y \
  -framerate 30 -i "$EP_DIR/build/blender_frames/frame_%04d.png" \
  -i "$EP_DIR/build/hud_overlay.mov" \
  -i "$EP_DIR/build/audio_master.wav" \
  -filter_complex "[0:v]eq=contrast=1.17:saturation=1.32:gamma=0.93:brightness=-0.024,unsharp=5:5:0.75:5:5:0.0[bg];[bg][1:v]overlay=0:0:shortest=1,format=yuv420p[vout]" \
  -map "[vout]" -map 2:a:0 \
  -c:v libx264 -preset slow -crf 14 -profile:v high -level 4.2 \
  -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -shortest -movflags +faststart \
  "$OUT"

echo "[5/5] Capturing 6~8s spoiler-free Shorts thumbnail -> exports/${SLUG}-thumb.jpg"
node scripts/extract_thumb.mjs --episode "$EP_DIR"

echo "Done -> $WORKSPACE/$OUT + $WORKSPACE/exports/${SLUG}-thumb.jpg"
