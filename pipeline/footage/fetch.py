"""Download b-roll for a video from several free sources, based on scenes.json.

Usage: python3 pipeline/footage/fetch.py <videoDir> <outDir>

Sources (each is used only when available):
  - Pixabay videos   (secret PIXABAY_API_KEY)   for the scene's `broll` queries
  - Pexels videos    (secret PEXELS_API_KEY)    for the scene's `broll` queries
  - Wikimedia Commons photos (no key)           for the scene's `wiki` queries: real people,
    companies and places. Photos become 8-second clips; the render adds the camera move.

Clips for one scene are taken in turn from each source, so the look mixes.
Writes <outDir>/broll/*.mp4 (1920x1080, 8 s, no audio) and <outDir>/footage.json:
{"<scene index>": ["broll/s03_0.mp4", ...], "credits": [...]}.
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

CLIP_SECONDS = 8
CLIPS_PER_SCENE = 3
UA = "PricedInPipeline/1.0 (YouTube education channel; contact via channel page)"
SCALE = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def download(url, path):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r, open(path, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)


# Each provider returns candidates: {"id", "url", "kind": "video"|"image", "duration", "credit"}

def pixabay(query):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    data = get_json("https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": key, "q": query[:100], "video_type": "film", "per_page": 15, "safesearch": "true"}))
    out = []
    for h in data.get("hits", []):
        v = h.get("videos", {})
        f = v.get("medium") if (v.get("medium") or {}).get("width", 0) >= 1280 else v.get("large")
        if not f or not f.get("url"):
            continue
        out.append({"id": f"pixabay:{h['id']}", "url": f["url"], "kind": "video", "duration": h.get("duration", 0),
                    "credit": f"{h.get('user')} (Pixabay): {h.get('pageURL')}"})
    return out


def pexels(query):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    data = get_json("https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "landscape", "size": "medium", "per_page": 15}), {"Authorization": key})
    out = []
    for v in data.get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 1280]
        if not files:
            continue
        full_hd = sorted([f for f in files if f["width"] >= 1920], key=lambda f: f["width"])
        f = (full_hd or sorted(files, key=lambda f: -f["width"]))[0]
        out.append({"id": f"pexels:{v['id']}", "url": f["link"], "kind": "video", "duration": v.get("duration", 0),
                    "credit": f"{(v.get('user') or {}).get('name')} (Pexels): {v.get('url')}"})
    return out


def wikimedia(query):
    params = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 12,
        "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata",
        "iiurlwidth": 1920,
    }
    data = get_json("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params))
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        if info.get("width", 0) < 1000 or info.get("width", 0) < info.get("height", 0):
            continue  # skip small and portrait images
        meta = info.get("extmetadata", {})
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        artist = (meta.get("Artist") or {}).get("value", "")
        artist = re.sub(r"<[^>]+>", "", artist).strip()
        out.append({"id": f"wiki:{p['pageid']}", "url": info.get("thumburl") or info["url"], "kind": "image",
                    "duration": 99, "credit": f"{artist or 'Unknown'} ({lic}, Wikimedia Commons): {info.get('descriptionurl')}"})
    return out


def make_clip(cand, tmp, dest):
    download(cand["url"], tmp)
    if cand["kind"] == "image":
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", str(tmp), "-t", str(CLIP_SECONDS),
               "-vf", f"{SCALE},fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", str(dest)]
    else:
        start = max(0.0, min(2.0, cand["duration"] - CLIP_SECONDS - 0.5))
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-ss", str(start), "-i", str(tmp), "-t", str(CLIP_SECONDS), "-an",
               "-vf", f"{SCALE},fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", str(dest)]
    subprocess.run(cmd, check=True)


def main():
    video_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    (out / "broll").mkdir(parents=True, exist_ok=True)
    plan = json.loads((video_dir / "scenes.json").read_text())
    active = [n for n, k in [("pixabay", "PIXABAY_API_KEY"), ("pexels", "PEXELS_API_KEY")] if os.environ.get(k)]
    print("stock sources:", ", ".join(active) or "none", "+ wikimedia")
    providers = {"pixabay": pixabay, "pexels": pexels, "wikimedia": wikimedia}
    result, credits, used, tmp = {}, [], set(), out / "raw.bin"

    for i, scene in enumerate(plan["scenes"]):
        # Candidate queues, one per (source, query); taken in turn so sources alternate.
        queues = []
        for q in scene.get("wiki", []):
            queues.append(("wikimedia", q))
        for q in scene.get("broll", []):
            for src in active:
                queues.append((src, q))
        lists = []
        for src, q in queues:
            try:
                lists.append([c for c in providers[src](q) if c["duration"] >= 5])
            except Exception as e:  # one failed search must not stop the render
                print(f"  {src} search failed for '{q}': {e}")
        clips = []
        while len(clips) < CLIPS_PER_SCENE and any(lists):
            for lst in lists:
                if len(clips) >= CLIPS_PER_SCENE:
                    break
                while lst:
                    cand = lst.pop(0)
                    if cand["id"] in used:
                        continue
                    name = f"broll/s{i:02d}_{len(clips)}.mp4"
                    try:
                        make_clip(cand, tmp, out / name)
                    except Exception as e:
                        print(f"  skip {cand['id']}: {e}")
                        continue
                    used.add(cand["id"])
                    clips.append(name)
                    credits.append({"scene": i, "source": cand["id"].split(":")[0], "credit": cand["credit"]})
                    break
        result[str(i)] = clips
        print(f"scene {i:02d}: {len(clips)} clips ({', '.join(c['source'] for c in credits if c['scene'] == i)})")

    tmp.unlink(missing_ok=True)
    result["credits"] = credits
    (out / "footage.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
