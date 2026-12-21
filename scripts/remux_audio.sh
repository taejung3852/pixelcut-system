#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EP="${1:?Usage: remux_audio.sh episodes/NN-slug}"
SLUG="$(basename "$EP")"
EP_ABS="$ROOT/$EP"
BUILD="$EP_ABS/build"
MP4="$ROOT/exports/${SLUG}-short.mp4"

if [[ ! -f "$MP4" ]]; then
  echo "❌ Missing MP4: $MP4" >&2
  exit 1
fi
mkdir -p "$BUILD"
if [[ ! -f "$BUILD/plan.json" ]]; then
  node "$ROOT/scripts/plan_cuts.mjs" --episode "$EP"
fi

node "$ROOT/scripts/generate_audio.mjs" --episode "$EP"

# Measure raw integrated loudness and apply exact gain to target -14.0 LUFS with strict true-peak cap (<= -1.3 dBFS)
RAW_LUFS="$(ffmpeg -i "$BUILD/audio_raw.wav" -af ebur128=peak=true -f null - 2>&1 | awk '/^[[:space:]]*I:/ {v=$2} END {print v}')"
GAIN_DB="$(node -e "const r = parseFloat('${RAW_LUFS}'); const g = Math.max(0, Math.min(20, -8.8 - r)); console.log(g.toFixed(2));")"

ffmpeg -y -v error -i "$BUILD/audio_raw.wav" \
  -af "volume=${GAIN_DB}dB,alimiter=limit=0.78:attack=1.5:release=35:level=disabled" \
  -ar 48000 -ac 2 "$BUILD/audio_master.wav"

TMP_MP4="$ROOT/exports/.${SLUG}-short.tmp.mp4"
ffmpeg -y -v error -i "$MP4" -i "$BUILD/audio_master.wav" \
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -shortest \
  -movflags +faststart "$TMP_MP4"
mv "$TMP_MP4" "$MP4"

STATS="$(ffmpeg -i "$MP4" -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s*(I:|Peak:)" | tail -n 2 | tr '\n' ' ')"
echo "✅ Remuxed $SLUG (raw=${RAW_LUFS} LUFS, +${GAIN_DB}dB) -> $MP4 | $STATS"
