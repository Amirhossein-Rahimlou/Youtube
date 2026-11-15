"""Download b-roll for a video from Pexels, based on the `broll` queries in scenes.json.

Usage: python3 pipeline/footage/fetch.py <videoDir> <outDir>
Needs PEXELS_API_KEY. Writes <outDir>/broll/*.mp4 (1920x1080, 8 s, no audio)
and <outDir>/footage.json: {"<scene index>": ["broll/s03_0.mp4", ...], "credits": [...]}.
Without a key it writes an empty footage.json, and the render falls back to graphics only.
"""
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

CLIP_SECONDS = 8
CLIPS_PER_SCENE = 3


def search(query, key):
    url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "landscape", "size": "medium", "per_page": 15})
    req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "pricedin-pipeline"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read()).get("videos", [])


def best_file(video):
    files = [f for f in video.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 1280]
    if not files:
        return None
    # Smallest file that is at least 1920 wide, else the widest one.
    full_hd = sorted([f for f in files if f["width"] >= 1920], key=lambda f: f["width"])
    return (full_hd or sorted(files, key=lambda f: -f["width"]))[0]


def main():
    video_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    (out / "broll").mkdir(parents=True, exist_ok=True)
    key = os.environ.get("PEXELS_API_KEY")
    plan = json.loads((video_dir / "scenes.json").read_text())
    result, credits, used = {}, [], set()
    if not key:
        print("PEXELS_API_KEY missing: rendering without b-roll")
        (out / "footage.json").write_text(json.dumps({"credits": []}))
        return
    tmp = out / "raw.mp4"
    for i, scene in enumerate(plan["scenes"]):
        clips = []
        for query in scene.get("broll", []):
            try:
                videos = search(query, key)
            except Exception as e:  # one failed search must not stop the render
                print(f"search failed for '{query}': {e}")
                continue
            for v in videos:
                if len(clips) >= CLIPS_PER_SCENE:
                    break
                if v["id"] in used or v.get("duration", 0) < 5:
                    continue
                f = best_file(v)
                if not f:
                    continue
                name = f"broll/s{i:02d}_{len(clips)}.mp4"
                try:
                    urllib.request.urlretrieve(f["link"], tmp)
                    start = max(0.0, min(2.0, v["duration"] - CLIP_SECONDS - 0.5))
                    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(start), "-i", str(tmp),
                                    "-t", str(CLIP_SECONDS), "-an",
                                    "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30",
                                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", str(out / name)], check=True)
                except Exception as e:
                    print(f"download failed for video {v['id']}: {e}")
                    continue
                used.add(v["id"])
                clips.append(name)
                credits.append({"scene": i, "query": query, "pexels_id": v["id"], "url": v.get("url"),
                                "author": (v.get("user") or {}).get("name")})
            if len(clips) >= CLIPS_PER_SCENE:
                break
        result[str(i)] = clips
        print(f"scene {i:02d}: {len(clips)} clips")
    tmp.unlink(missing_ok=True)
    result["credits"] = credits
    (out / "footage.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
