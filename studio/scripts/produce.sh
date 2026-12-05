#!/usr/bin/env bash
# Render one video or Short on a studio worker: the same steps, gates and settings as the GitHub workflows
# produce-video.yml / produce-short.yml (docs/10, docs/22), without the GitHub-only parts (checkout, release).
# Usage: bash studio/scripts/produce.sh <videoDir> <long|short> [budget_3d_minutes]
# Env: PY (python to use, default python), STUDIO_OUT (where the final mp4 stays, default ~/yt-out),
#      PIXABAY_API_KEY / PEXELS_API_KEY / GEMINI_API_KEY as for the workflows.
# Exit code is non-zero when a blocking gate fails, so the studio task fails and QA routes the fix.
set -euo pipefail
V="$1"; FORMAT="${2:-long}"; BUDGET3D="${3:-180}"
PY="${PY:-python}"
OUT="${STUDIO_OUT:-$HOME/yt-out}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
[ -d "$V" ] || { echo "no video folder $V"; exit 2; }
if [ "$FORMAT" = short ]; then COMP=Short; GATES=pipeline/review/short_gates.py; LRA=9; CRF=17; else COMP=Film; GATES=pipeline/review/gates.py; LRA=11; CRF=18; fi

echo "== sounds, textures, assets"
"$PY" pipeline/audio/library.py analyze
"$PY" pipeline/audio/music.py pick "$V"
"$PY" pipeline/audio/library.py fetch pipeline/render/public "$V/music.json"
"$PY" pipeline/render/make_textures.py pipeline/render/public/tex
"$PY" pipeline/assets/fetch.py "$V" pipeline/render/public

cd pipeline/render
npm install --no-audit --no-fund --silent
if compgen -G "../../$V/sets/*.json" > /dev/null; then
  echo "== 3D shots"
  node prepare_film.mjs "../../$V" --allow-pending-3d
  bash ../render3d/runner.sh "../../$V" "$BUDGET3D"
fi

echo "== plan gates"
node prepare_film.mjs "../../$V"
"$PY" "../../$GATES" plan "../../$V" public

echo "== render"
mkdir -p "../../$V/build/review"
for n in 1 2 3; do
  npx remotion render src/index.ts "$COMP" out/raw.mp4 --props=public/props.json --codec=h264 --crf=$CRF --audio-bitrate=320k --concurrency=100% --log=warn && break
  [ $n = 3 ] && exit 1
  echo "render attempt $n failed; retrying"
done
meas() { ffmpeg -nostats -i out/video.mp4 -map 0:a -af ebur128=peak=true -f null - 2>&1 | awk '/Integrated loudness:/{g=1} g&&/ I:/{i=$2; g=0} /True peak:/{f=1} f&&/Peak:/{p=$2; f=0} END{print i, p}'; }
mix() { ffmpeg -loglevel error -y -i out/raw.mp4 -c:v copy -af "loudnorm=I=-14:TP=-2:LRA=$LRA,aresample=48000,alimiter=limit=$1:level=false,volume=${2}dB" -ar 48000 -c:a aac -b:a 256k -movflags +faststart out/video.mp4; }
for lim in 0.71 0.6 0.5 0.42; do
  mix $lim 0; read I TP <<< "$(meas)"; echo "limiter $lim: $I LUFS, true peak $TP dBTP"
  if awk -v p="$TP" 'BEGIN{exit !(p <= -1.2)}'; then
    g=$(awk -v i="$I" -v p="$TP" 'BEGIN{a=-14-i; b=-1.3-p; g=(a<b?a:b); printf "%.2f", (g>0.2?g:0)}')
    if [ "$g" != "0.00" ]; then mix $lim $g; fi
    break
  fi
done
npx remotion render src/index.ts "$COMP" out/music.wav --props=public/props-music.json --codec=wav --log=warn || echo "warning: music stem render failed; R8 will block"
npx remotion render src/index.ts "$COMP" out/sfx.wav --props=public/props-sfx.json --codec=wav --log=warn || echo "warning: effects stem render failed; R10 will block"
if [ "$FORMAT" = short ]; then
  "$PY" ../review/short_gates.py publish "../../$V" --srt "../../$V/build/captions.srt" || echo "warning: Short upload gates failed"
else
  bash thumbs.sh "$V"
  "$PY" ../publish/describe.py "../../$V" public/plan.json
  "$PY" ../publish/metadata.py "../../$V" --srt "../../$V/build/captions.srt" || echo "warning: upload gates failed"
fi
cd "$ROOT"

echo "== render gates"
"$PY" "$GATES" render "$V" pipeline/render/public pipeline/render/out/video.mp4

name=$(basename "$V")
mkdir -p "$OUT/$name"
cp pipeline/render/out/video.mp4 "$OUT/$name/$name.mp4"
[ -f pipeline/render/out/thumbnail.png ] && cp pipeline/render/out/thumbnail.png "$OUT/$name/" || true
[ -d pipeline/render/out/thumbs ] && cp pipeline/render/out/thumbs/*.png "$OUT/$name/" 2>/dev/null || true
echo "STUDIO_OUTPUT video=$OUT/$name/$name.mp4"
rm -f pipeline/render/out/*.mp4
