"""Fetch the assets pinned in <videoDir>/assets.json, check their licenses, and prepare them for the render.

Usage: python3 pipeline/assets/fetch.py <videoDir> <publicDir>

assets.json: {"assets": {"<id>": {"pick": "commons:12345", "need": "qvc-studio" (default: id),
                                  "start": 3.0, "seconds": 8 (video only), "note": "why this one"}}}
The pick must be a candidate from build/scout/candidates.json (scout stage), so its license data comes
from the source API, not from memory. Images: max 2400 px wide JPG + a blurred backdrop copy.
Logos: PNG with transparency kept. Video: 1920x1080, 30 fps, no audio, house grade baked in.
Writes <publicDir>/assets.lock.json and <videoDir>/build/credits.md. Exits 1 on any license problem.
"""
import io
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import licenses  # noqa: E402
from sources import UA, get_bytes  # noqa: E402
from PIL import Image, ImageFilter  # noqa: E402

GRADE = "eq=contrast=1.08:saturation=0.82:gamma=0.97,colorbalance=rs=0.03:bs=-0.03:rh=0.02:bh=-0.04"


def download(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def short_credit(c):
    _, fam, attr, _ = licenses.classify(c["license"])
    who = (c.get("author") or "").split(",")[0][:40]
    if fam in ("pixabay", "pexels", "unsplash"):
        return f"{c['source'].title()}"
    if fam == "public-domain":
        return f"{who or c['source']} / public domain"
    return f"{who} / {c['license']}"


def main():
    vdir, pub = Path(sys.argv[1]), Path(sys.argv[2])
    pins = json.loads((vdir / "assets.json").read_text())["assets"]
    cands = json.loads((vdir / "build/scout/candidates.json").read_text())
    out = pub / "assets"
    out.mkdir(parents=True, exist_ok=True)
    lock, problems, credits = {}, [], []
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
        try:
            if c["media"] in ("image", "logo"):
                im = Image.open(io.BytesIO(get_bytes(c["url"], timeout=120)))
                if c["media"] == "logo":
                    im = im.convert("RGBA")
                    im.thumbnail((1600, 1600))
                    f = out / f"{aid}.png"
                    im.save(f)
                    entry.update(file=f"assets/{aid}.png")
                else:
                    im = im.convert("RGB")
                    im.thumbnail((2400, 2400))
                    f = out / f"{aid}.jpg"
                    im.save(f, quality=90)
                    bg = im.resize((960, int(960 * im.height / im.width))).filter(ImageFilter.GaussianBlur(18))
                    bg.save(out / f"{aid}.bg.jpg", quality=80)
                    entry.update(file=f"assets/{aid}.jpg", bg=f"assets/{aid}.bg.jpg")
            else:
                f = out / f"{aid}.mp4"
                start, secs = float(pin.get("start", 0)), float(pin.get("seconds", 10))
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-user_agent", UA, "-ss", str(start), "-i", c["url"], "-t", str(secs), "-an",
                                "-vf", f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,{GRADE},format=yuv420p",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(f)], check=True, timeout=600)
                entry.update(file=f"assets/{aid}.mp4")
        except Exception as e:
            problems.append(f"{aid}: download/convert failed: {e}")
            continue
        entry["credit_short"] = short_credit(c)
        lock[aid] = entry
        line = licenses.credit_line(c)
        if line:
            credits.append(line)
        print(f"{aid}: {c['key']} {c['license']}")
    # Sound credits from the audio lock (music needs attribution).
    alock = pub / "audio.lock.json"
    music_credits = []
    if alock.exists():
        for mood, m in json.loads(alock.read_text()).get("music", {}).items():
            music_credits.append(f'"{m["title"]}" Kevin MacLeod (incompetech.com), licensed under Creative Commons: By Attribution 4.0 License, http://creativecommons.org/licenses/by/4.0/')
    (pub / "assets.lock.json").write_text(json.dumps(lock, indent=1))
    (vdir / "build").mkdir(exist_ok=True)
    md = ["# Credits (paste into the video description)", "", "Music:"] + [f"- {m}" for m in sorted(set(music_credits))] + \
         ["", "Sound effects: Mixkit (Mixkit Sound Effects Free License).", "", "Photos, logos and footage:"] + [f"- {c}" for c in credits] + \
         ["", "Logos and trademarks belong to their owners and are shown only to identify the companies discussed."]
    (vdir / "build/credits.md").write_text("\n".join(md) + "\n")
    if problems:
        print("ASSET PROBLEMS:\n" + "\n".join(problems))
        sys.exit(1)


if __name__ == "__main__":
    main()
