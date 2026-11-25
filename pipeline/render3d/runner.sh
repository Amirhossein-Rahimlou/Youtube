#!/usr/bin/env bash
# Render a video's 3D shots on the self-hosted Windows runner (docs/18).
# Usage: bash pipeline/render3d/runner.sh <video dir> [budget minutes] [render.py options: --still, --only IDS]
# Blender comes from the bpy wheel (Python 3.13) in its own virtualenv C:\yt-venv\bpy, made once with uv.
# Exit 3 = budget used before every shot finished: run again (frames resume from the cache in C:\yt-cache\3d).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
venv=/c/yt-venv/bpy
if [ ! -f "$venv/.ok" ]; then
  python -m pip install -q --user uv
  rm -rf "$venv"
  python -m uv venv --python 3.13 "$(cygpath -w $venv)"
  python -m uv pip install --python "$(cygpath -w $venv)/Scripts/python.exe" -q bpy==5.3.0
  touch "$venv/.ok"
fi
# Animated people (characters.py): free CC0 rig + clip library, downloaded once into C:\yt-cache\chars.
chars=/c/yt-cache/chars
if [ ! -f "$chars/lock.json" ]; then
  "$venv/Scripts/python.exe" "$here/characters.py" fetch "$(cygpath -w $chars)"
fi
export CHAR_LIB="$(cygpath -w $chars)"
set +e
v=$1; b=${2:-180}; shift; [ $# -gt 0 ] && shift
"$venv/Scripts/python.exe" "$here/render.py" "$v" --budget "$b" "$@"
code=$?
set -e
if [ $code = 3 ]; then
  echo "::error::3D render budget used; run the workflow again to continue (frames are cached on the runner)"
fi
exit $code
