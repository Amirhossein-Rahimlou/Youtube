#!/usr/bin/env bash
# Render every thumbnail variant in <videoDir>/publish.json, run the thumbnail gate (docs/13) and copy the
# picked variant to out/thumbnail.png. Run from pipeline/render after the assets are fetched.
# Usage: bash thumbs.sh <videoDir relative to the repo root>
set -euo pipefail
V="../../$1"
ids=$(node thumb_props.mjs "$V")
mkdir -p out/thumbs
for id in $ids; do
  npx remotion still src/index.ts Thumb "out/thumbs/thumb-$id.png" --props="public/thumb-$id.json" --log=error
done
python ../review/thumb_gate.py "$V" out/thumbs
pick=$(python -c "import json,sys; print(json.load(open(sys.argv[1]))['pick'])" "$V/build/review/thumbs.json")
cp "out/thumbs/thumb-$pick.png" out/thumbnail.png
