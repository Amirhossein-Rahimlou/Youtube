"""Fetch the assets pinned in <videoDir>/assets.json, check their licenses, and prepare them for the render.

Usage: python3 pipeline/assets/fetch.py <videoDir> <publicDir>

assets.json: {"assets": {"<id>": {"pick": "commons:12345", "need": "qvc-studio" (default: id),
                                  "start": 3.0, "seconds": 8 (video only), "note": "why this one"}}}
The pick must be a candidate from build/scout/candidates.json (scout stage), so its license data comes
from the source API, not from memory. Images: max 2400 px wide JPG + a blurred backdrop copy.
Logos: PNG with transparency kept. Video: 1920x1080, 30 fps, no audio, house grade baked in.
Writes <publicDir>/assets.lock.json and <videoDir>/build/credits.md. Exits 1 on any license problem.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import licenses  # noqa: E402
from sources import UA, get_bytes, get_json, q  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

GRADE = "eq=contrast=1.08:saturation=0.82:gamma=0.97,colorbalance=rs=0.03:bs=-0.03:rh=0.02:bh=-0.04"


def download(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def probe_video(f):
    """Seconds of decodable video in f, or 0 if it has no video stream."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(f)], capture_output=True, text=True)
    try:
        return int(r.stdout.strip().split(",")[0]) / 30
    except ValueError:
        return 0


def fetch_clip(url, start, secs, f, src_dur=0):
    """Cut, scale and grade a clip. Streams the URL first; if the result has no usable video (broken stream,
    bad seek), downloads the whole file and cuts locally. A clip that still fails raises, so a bad asset stops
    the build here instead of 30 minutes into the render."""
    vf = f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,{GRADE},format=yuv420p"
    enc = ["-t", str(secs), "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(f)]
    need = 0.9 * (min(secs, src_dur - start) if src_dur > start else secs)
    try:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-user_agent", UA, "-ss", str(start), "-i", url] + enc, timeout=600)
        if f.exists() and probe_video(f) >= need:
            return
    except subprocess.TimeoutExpired:
        # A slow home link can stall the stream; a plain download of the file usually still gets through.
        print(f"  {f.name}: stream timed out, downloading the whole file", flush=True)
    tmp = f.with_suffix(".src")
    tmp.write_bytes(get_bytes(url, timeout=900))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(start), "-i", str(tmp)] + enc, check=True, timeout=600)
    tmp.unlink()
    got = probe_video(f)
    if got < need:
        raise RuntimeError(f"clip has {got:.1f} s of video after re-download")
    print(f"  {f.name}: re-downloaded and cut locally ({got:.1f} s)")


def fresh_url(c):
    """Pixabay image URLs (pixabay.com/get/...) expire about a day after the search, so ask the API again by id."""
    key = os.environ.get("PIXABAY_API_KEY")
    if c["source"] == "pixabay" and c["key"].startswith("pixabay:img") and key:
        hits = get_json("https://pixabay.com/api/?" + q({"key": key, "id": c["key"].split(":img")[1]})).get("hits", [])
        if hits:
            return hits[0]["largeImageURL"]
    return c["url"]


def cache_dir(pin, c):
    """Prepared files are kept in ASSET_CACHE (a folder that survives between runs on a self-hosted runner),
    keyed by the pick and cut, so a re-run does not download everything again."""
    root = os.environ.get("ASSET_CACHE")
    if not root:
        return None
    sig = json.dumps([pin.get("pick"), pin.get("start", 0), pin.get("seconds", 10), c["media"]])
    return Path(root) / hashlib.sha1(sig.encode()).hexdigest()[:16]


def short_credit(c):
    _, fam, attr, _ = licenses.classify(c["license"])
    who = (c.get("author") or "").split(",")[0][:40]
    if fam in ("pixabay", "pexels", "unsplash"):
        return f"{c['source'].title()}"
    if fam == "public-domain":
        return f"{who or c['source']} / public domain"
    return f"{who} / {c['license']}"


def prepare(aid, pin, c, entry, out):
    """Download one asset and write its render-ready file(s) into out; records file/bg in entry."""
    if c["media"] in ("image", "logo"):
        im = Image.open(io.BytesIO(get_bytes(fresh_url(c), timeout=120)))
        if c["media"] == "logo":
            im = im.convert("RGBA")
            im.thumbnail((1600, 1600))
            im.save(out / f"{aid}.png")
            entry.update(file=f"assets/{aid}.png")
        else:
            im = im.convert("RGB")
            im.thumbnail((2400, 2400))
            im.save(out / f"{aid}.jpg", quality=90)
            bg = im.resize((960, int(960 * im.height / im.width))).filter(ImageFilter.GaussianBlur(18))
            bg.save(out / f"{aid}.bg.jpg", quality=80)
            entry.update(file=f"assets/{aid}.jpg", bg=f"assets/{aid}.bg.jpg")
    else:
        start, secs = float(pin.get("start", 0)), float(pin.get("seconds", 10))
        fetch_clip(c["url"], start, secs, out / f"{aid}.mp4", float(c.get("duration") or 0))
        entry.update(file=f"assets/{aid}.mp4")


def main():
    vdir, pub = Path(sys.argv[1]), Path(sys.argv[2])
    pins = json.loads((vdir / "assets.json").read_text())["assets"]
    cf = vdir / "build/scout/candidates.json"
    meta = vdir / "short.json"
    if not cf.exists() and meta.exists() and json.loads(meta.read_text()).get("parent"):
        # A Short cut from a long video uses the parent's scouted candidates (docs/22): same licence data, no new scout.
        cf = vdir.resolve().parent.parent / json.loads(meta.read_text())["parent"] / "build/scout/candidates.json"
    cands = json.loads(cf.read_text())
    out = pub / "assets"
    out.mkdir(parents=True, exist_ok=True)
    lock, problems, credits, stock = {}, [], [], []
    for aid, pin in pins.items():
        need = pin.get("need", aid)
        c = next((x for x in cands.get(need, []) if x["key"] == pin["pick"]), None)
        if not c:
            problems.append(f"{aid}: pick {pin['pick']} not in scout candidates for '{need}'")
            continue
        entry = {**c, "kind": "logo" if c["media"] == "logo" else c["media"], "nominative": True}
        issues = licenses.check(entry)
        if issues:
            problems.append(f"{aid}: " + "; ".join(issues))
            continue
        cdir = cache_dir(pin, c)
        if cdir and (cdir / "entry.json").exists():
            for f in cdir.iterdir():
                if f.name != "entry.json":
                    shutil.copy(f, out / f.name.replace("ASSET", aid))
            cached = json.loads((cdir / "entry.json").read_text())
            entry.update({k: v.replace("ASSET", aid) for k, v in cached.items()})
        else:
            try:
                prepare(aid, pin, c, entry, out)
            except Exception as e:
                problems.append(f"{aid}: download/convert failed: {e}")
                continue
            if cdir:
                cdir.mkdir(parents=True, exist_ok=True)
                for k in ("file", "bg"):
                    if entry.get(k):
                        src = pub / entry[k]
                        shutil.copy(src, cdir / src.name.replace(aid, "ASSET", 1))
                (cdir / "entry.json").write_text(json.dumps({k: entry[k].replace(f"assets/{aid}", "assets/ASSET", 1) for k in ("file", "bg") if entry.get(k)}))
        entry["credit_short"] = short_credit(c)
        lock[aid] = entry
        line = licenses.credit_line(c)
        if line and line not in credits:
            credits.append(line)
        if c["source"] in ("pixabay", "pexels") and c["source"].title() not in stock:
            stock.append(c["source"].title())
        print(f"{aid}: {c['key']} {c['license']}")
    # Sound credits from the audio lock (music needs attribution).
    alock = pub / "audio.lock.json"
    music = []
    if alock.exists():
        songs = json.loads(alock.read_text()).get("music", {})
        mj = vdir / "music.json"  # only the songs this video plays (pipeline/audio/music.py)
        ids = {c["song"] for c in json.loads(mj.read_text())["cues"]} if mj.exists() else set(songs)
        music = sorted({songs[i]["title"] for i in ids if i in songs})
    music_line = ("Music by Kevin MacLeod (incompetech.com), licensed under Creative Commons: By Attribution 4.0 License, "
                  "http://creativecommons.org/licenses/by/4.0/ : " + ", ".join(f'"{t}"' for t in music)) if music else ""
    (pub / "assets.lock.json").write_text(json.dumps(lock, indent=1))
    (vdir / "build").mkdir(exist_ok=True)
    md = ["# Credits (paste into the video description)", "", music_line] + \
         ["", "Sound effects: Mixkit (Mixkit Sound Effects Free License).", "", "Photos, logos and footage:"] + [f"- {c}" for c in credits] + \
         ([f"- Stock footage: {', '.join(stock)}"] if stock else []) + \
         ["", "Logos and trademarks belong to their owners and are shown only to identify the companies discussed."]
    (vdir / "build/credits.md").write_text("\n".join(md) + "\n")
    if problems:
        print("ASSET PROBLEMS:\n" + "\n".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main()
