"""Download b-roll for a video from many free sources, based on scenes.json.

Usage: python3 pipeline/footage/fetch.py <videoDir> <outDir>

Scene fields in scenes.json:
  broll:   generic stock queries (people shopping, city at night ...)
  wiki:    real people, companies and places (photos of the actual subject)
  archive: historical footage queries (1980s television ...), public domain only

Sources are listed in docs/05-footage-sources.md. A source with a missing key is skipped.
Clips for one scene are taken in turn from each source, so the look mixes; video comes
before photos. Writes <outDir>/broll/*.mp4 (1920x1080, 8 s, no audio) and <outDir>/footage.json.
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
CLIPS_PER_SCENE = 4
UA = "PricedInPipeline/1.0 (YouTube education channel)"
VF = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p"


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def q(params):
    return urllib.parse.urlencode(params)


def strip_html(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def cand(cid, url, kind, credit, duration=99.0):
    return {"id": cid, "url": url, "kind": kind, "credit": credit, "duration": duration}


# ---------------- video sources ----------------

def pixabay_video(query):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    data = get_json("https://pixabay.com/api/videos/?" + q({"key": key, "q": query[:100], "video_type": "film", "per_page": 15, "safesearch": "true"}))
    out = []
    for h in data.get("hits", []):
        v = h.get("videos", {})
        f = v.get("medium") if (v.get("medium") or {}).get("width", 0) >= 1280 else v.get("large")
        if f and f.get("url"):
            out.append(cand(f"pixabay:{h['id']}", f["url"], "video", f"{h.get('user')} (Pixabay): {h.get('pageURL')}", h.get("duration", 0)))
    return out


def pexels_video(query):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    data = get_json("https://api.pexels.com/videos/search?" + q({"query": query, "orientation": "landscape", "size": "medium", "per_page": 15}), {"Authorization": key})
    out = []
    for v in data.get("videos", []):
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 1280]
        if not files:
            continue
        full_hd = sorted([f for f in files if f["width"] >= 1920], key=lambda f: f["width"])
        f = (full_hd or sorted(files, key=lambda f: -f["width"]))[0]
        out.append(cand(f"pexels:{v['id']}", f["link"], "video", f"{(v.get('user') or {}).get('name')} (Pexels): {v.get('url')}", v.get("duration", 0)))
    return out


def archive_video(query):
    """Internet Archive moving images with a public-domain license only."""
    s = get_json("https://archive.org/advancedsearch.php?" + q({
        "q": f"({query}) AND mediatype:movies AND licenseurl:*publicdomain*",
        "fl[]": "identifier", "rows": 8, "output": "json"}))
    out = []
    for doc in (s.get("response") or {}).get("docs", []):
        ident = doc["identifier"]
        try:
            meta = get_json(f"https://archive.org/metadata/{ident}")
        except Exception:
            continue
        files = [f for f in meta.get("files", []) if f.get("name", "").lower().endswith(".mp4") and int(f.get("size", 0) or 0) < 800_000_000]
        if not files:
            continue
        f = max(files, key=lambda f: int(f.get("height", 0) or 0))
        length = float(f.get("length", 0) or 0)
        url = f"https://archive.org/download/{ident}/{urllib.parse.quote(f['name'])}"
        out.append(cand(f"archive:{ident}", url, "video", f"Internet Archive (public domain): https://archive.org/details/{ident}", length or 60))
    return out


def wikimedia_video(query):
    return [c for c in wikimedia(query, "video") if c["kind"] == "video"]


# ---------------- photo sources ----------------

def wikimedia(query, filetype="bitmap"):
    data = get_json("https://commons.wikimedia.org/w/api.php?" + q({
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 12,
        "gsrsearch": f"{query} filetype:{filetype}", "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
        "iiurlwidth": 1920}))
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        if info.get("width", 0) < 1000 or info.get("width", 0) < info.get("height", 0):
            continue
        meta = info.get("extmetadata", {})
        lic = strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        artist = strip_html((meta.get("Artist") or {}).get("value", "")) or "Unknown"
        credit = f"{artist} ({lic}, Wikimedia Commons): {info.get('descriptionurl')}"
        if filetype == "video":
            out.append(cand(f"wiki:{p['pageid']}", info["url"], "video", credit, float(info.get("duration") or 30)))
        else:
            out.append(cand(f"wiki:{p['pageid']}", info.get("thumburl") or info["url"], "image", credit))
    return out


def openverse(query):
    """Openverse: CC-licensed images from many collections; commercial use and edits allowed only."""
    data = get_json("https://api.openverse.org/v1/images/?" + q({"q": query, "license_type": "commercial,modification", "page_size": 15, "aspect_ratio": "wide"}))
    out = []
    for r in data.get("results", []):
        if (r.get("width") or 0) < 1200:
            continue
        lic = f"CC {(r.get('license') or '').upper()} {r.get('license_version') or ''}".strip()
        out.append(cand(f"openverse:{r['id']}", r["url"], "image", f"{r.get('creator') or 'Unknown'} ({lic}, via Openverse): {r.get('foreign_landing_url')}"))
    return out


def unsplash(query):
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    if not key:
        return []
    data = get_json("https://api.unsplash.com/search/photos?" + q({"query": query, "orientation": "landscape", "per_page": 10, "client_id": key}))
    out = []
    for r in data.get("results", []):
        c = cand(f"unsplash:{r['id']}", r["urls"]["raw"] + "&w=1920&fm=jpg&q=85", "image",
                 f"{r['user']['name']} (Unsplash): {r['links']['html']}")
        c["ping"] = r["links"]["download_location"] + f"&client_id={key}"  # required by Unsplash guidelines
        out.append(c)
    return out


def pixabay_photo(query):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    data = get_json("https://pixabay.com/api/?" + q({"key": key, "q": query[:100], "image_type": "photo", "orientation": "horizontal", "min_width": 1920, "per_page": 10, "safesearch": "true"}))
    return [cand(f"pixabayimg:{h['id']}", h["largeImageURL"], "image", f"{h.get('user')} (Pixabay): {h.get('pageURL')}") for h in data.get("hits", [])]


def pexels_photo(query):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    data = get_json("https://api.pexels.com/v1/search?" + q({"query": query, "orientation": "landscape", "per_page": 10}), {"Authorization": key})
    return [cand(f"pexelsimg:{p['id']}", p["src"]["large2x"], "image", f"{p.get('photographer')} (Pexels): {p.get('url')}") for p in data.get("photos", [])]


def nasa(query):
    data = get_json("https://images-api.nasa.gov/search?" + q({"q": query, "media_type": "image"}))
    out = []
    for it in (data.get("collection") or {}).get("items", [])[:10]:
        d = (it.get("data") or [{}])[0]
        nid = d.get("nasa_id")
        if not nid:
            continue
        url = f"https://images-assets.nasa.gov/image/{urllib.parse.quote(nid)}/{urllib.parse.quote(nid)}~large.jpg"
        out.append(cand(f"nasa:{nid}", url, "image", f"NASA (public domain): https://images.nasa.gov/details/{nid}"))
    return out


# ---------------- clip building ----------------

def make_clip(c, tmp, dest):
    if c["kind"] == "image":
        req = urllib.request.Request(c["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            f.write(r.read())
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", str(tmp), "-t", str(CLIP_SECONDS), "-vf", VF,
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", str(dest)]
    else:
        # Read straight from the URL; ffmpeg seeks with HTTP ranges, so long archive films are not downloaded whole.
        dur = c["duration"]
        start = dur * 0.15 if dur > 60 else max(0.0, min(2.0, dur - CLIP_SECONDS - 0.5))
        cmd = ["ffmpeg", "-loglevel", "error", "-y", "-user_agent", UA, "-ss", f"{start:.1f}", "-i", c["url"],
               "-t", str(CLIP_SECONDS), "-an", "-vf", VF, "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", str(dest)]
    subprocess.run(cmd, check=True, timeout=300)
    if c.get("ping"):
        try:
            get_json(c["ping"])
        except Exception:
            pass


def main():
    video_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    (out / "broll").mkdir(parents=True, exist_ok=True)
    plan = json.loads((video_dir / "scenes.json").read_text())
    result, credits, used, tmp = {}, [], set(), out / "raw.bin"
    stats = {}

    for i, scene in enumerate(plan["scenes"]):
        b, w, a = scene.get("broll", []), scene.get("wiki", []), scene.get("archive", [])
        # Queues in priority order; one clip is taken from each queue in turn.
        plan_q = []
        for x in a:
            plan_q.append((archive_video, x))
        for x in w:
            plan_q += [(wikimedia, x), (openverse, x)]
        for x in b:
            plan_q += [(pixabay_video, x), (pexels_video, x)]
        for x in w:
            plan_q.append((wikimedia_video, x))
        for x in b[:1]:
            plan_q += [(unsplash, x), (pixabay_photo, x), (pexels_photo, x), (openverse, x)]
        for x in scene.get("nasa", []):
            plan_q.append((nasa, x))
        lists = []
        for fn, x in plan_q:
            try:
                res = [c for c in fn(x) if c["duration"] >= 5]
            except Exception as e:  # one failed source must not stop the render
                print(f"  {fn.__name__} failed for '{x}': {e}")
                res = []
            if res:
                lists.append(res)
        clips = []
        while len(clips) < CLIPS_PER_SCENE and any(lists):
            for lst in lists:
                if len(clips) >= CLIPS_PER_SCENE:
                    break
                while lst:
                    c = lst.pop(0)
                    if c["id"] in used:
                        continue
                    name = f"broll/s{i:02d}_{len(clips)}.mp4"
                    try:
                        make_clip(c, tmp, out / name)
                    except Exception as e:
                        print(f"  skip {c['id']}: {e}")
                        continue
                    used.add(c["id"])
                    clips.append(name)
                    src = c["id"].split(":")[0]
                    stats[src] = stats.get(src, 0) + 1
                    credits.append({"scene": i, "source": src, "credit": c["credit"]})
                    break
        result[str(i)] = clips
        print(f"scene {i:02d}: {len(clips)} clips ({', '.join(c['source'] for c in credits if c['scene'] == i)})")

    tmp.unlink(missing_ok=True)
    print("clips per source:", json.dumps(stats))
    result["credits"] = credits
    (out / "footage.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
