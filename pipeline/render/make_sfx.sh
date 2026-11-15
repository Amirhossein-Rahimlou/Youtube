#!/usr/bin/env bash
# Generate the channel's sound effects with ffmpeg only (no licensing questions).
set -euo pipefail
out="${1:-public/sfx}"
mkdir -p "$out"
# Soft whoosh: pink noise, band-pass sweep, fade in and out, 0.6 s.
ffmpeg -loglevel error -y -f lavfi -i "anoisesrc=color=pink:duration=0.6:amplitude=0.6" \
  -af "highpass=f=300,lowpass=f=3500,afade=t=in:d=0.25,afade=t=out:st=0.3:d=0.3,volume=0.8" "$out/whoosh.wav"
# Tick for counters and reveals: short 1.2 kHz blip.
ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=1200:duration=0.08" \
  -af "afade=t=out:st=0.02:d=0.06,volume=0.5" "$out/tick.wav"
# Low hit for big negative numbers.
ffmpeg -loglevel error -y -f lavfi -i "sine=frequency=70:duration=0.7" \
  -af "afade=t=out:st=0.05:d=0.65,volume=1.2" "$out/hit.wav"
echo "sfx ready in $out"
