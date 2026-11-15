#!/usr/bin/env bash
# Final audio mix: duck the music under the voice, then normalize to YouTube loudness.
# Usage: mix.sh <rendered.mp4> <music.mp3|-> <final.mp4>
set -euo pipefail
in="$1"; music="$2"; out="$3"
if [ "$music" = "-" ] || [ ! -s "$music" ]; then
  ffmpeg -loglevel error -y -i "$in" -c:v copy -af "loudnorm=I=-14:TP=-1:LRA=11" -c:a aac -b:a 192k "$out"
  exit 0
fi
ffmpeg -loglevel error -y -i "$in" -stream_loop -1 -i "$music" -filter_complex "
[0:a]asplit=2[voice][key];
[1:a]volume=0.22,afade=t=in:d=2[bed];
[bed][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[ducked];
[voice][ducked]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1:LRA=11[a]" \
  -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest "$out"
