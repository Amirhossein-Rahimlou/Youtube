"""Scout: search every allowed source for each asset a video needs and build review sheets.

Usage: python3 pipeline/assets/scout.py <videoDir> [need-id ...]

Input  <videoDir>/scout.json: {"needs": [{"id": "qvc-studio", "media": "image|logo|video", "q": ["QVC studio", ...],
                                          "sources": ["commons", ...] (optional), "note": "what the shot must show"}]}
Output <videoDir>/build/scout/<id>.jpg   numbered contact sheet (thumbnail, source, license, size)
       <videoDir>/build/scout/candidates.json   every candidate with full license data, by need id

A reviewer (AI or human) looks at each sheet and pins the right candidate into assets.json
("pick": "commons:12345"). Candidates whose license fails licenses.py are dropped before the sheet is made,
so anything on a sheet is legal to use. Rule: if a real, exact-match asset exists, it must be picked over stock.
"""
import io
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import licenses  # noqa: E402
import sources  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

PER_NEED = 24
TW, TH = 400, 225


def fetch_thumb(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": sources.UA})
        with urllib.request.urlopen(req, timeout=25) as r:
            im = Image.open(io.BytesIO(r.read())).convert("RGB")
        im.thumbnail((TW, TH))
        return im
    except Exception:
        return None


def search(need):
    media = need.get("media", "image")
    adapters = [sources.BY_NAME[n] for n in need["sources"]] if need.get("sources") else sources.ADAPTERS[media]
    seen, out = set(), []
    for query in need["q"]:
        for fn in adapters:
            try:
                res = fn(query, media=media)
            except Exception as e:
                print(f"  {fn.__name__}('{query}') failed: {e}")
                continue
            for c in res:
                if c["key"] in seen:
                    continue
                ok, *_rest = licenses.classify(c["license"])
                if not ok:
                    continue
                if media == "video" and c["duration"] and c["duration"] < 3:
                    continue
                seen.add(c["key"])
                c["query"] = query
                out.append(c)
    # Interleave sources so one source does not fill the sheet.
    by_src = {}
    for c in out:
        by_src.setdefault(c["source"], []).append(c)
    mixed = []
    while any(by_src.values()) and len(mixed) < PER_NEED:
        for lst in by_src.values():
            if lst and len(mixed) < PER_NEED:
                mixed.append(lst.pop(0))
    return mixed


def sheet(need, cands, path):
    cols = 6
    rows = max(1, (len(cands) + cols - 1) // cols)
    W, H = cols * TW, rows * (TH + 44) + 50
    img = Image.new("RGB", (W, H), (20, 20, 20))
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 16)
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 22)
    except Exception:
        font = big = ImageFont.load_default()
    d.text((10, 12), f"{need['id']}: {need.get('note', '')}"[:150], fill=(255, 210, 0), font=big)
    thumbs = list(ThreadPoolExecutor(8).map(lambda c: fetch_thumb(c["thumb"]), cands))
    for i, (c, t) in enumerate(zip(cands, thumbs)):
        x, y = (i % cols) * TW, 50 + (i // cols) * (TH + 44)
        if t:
            img.paste(t, (x + (TW - t.width) // 2, y + (TH - t.height) // 2))
        d.rectangle([x, y, x + 34, y + 26], fill=(255, 210, 0))
        d.text((x + 4, y + 4), str(i), fill=(0, 0, 0), font=font)
        dur = f" {c['duration']:.0f}s" if c["media"] == "video" else ""
        d.text((x + 4, y + TH + 2), f"{c['source']} {c['width']}x{c['height']}{dur}"[:44], fill=(230, 230, 230), font=font)
        d.text((x + 4, y + TH + 22), f"{c['license']} | {c['title']}"[:44], fill=(150, 150, 150), font=font)
    img.save(path, quality=80)


def main():
    vdir = Path(sys.argv[1])
    only = set(sys.argv[2:])
    needs = json.loads((vdir / "scout.json").read_text())["needs"]
    out = vdir / "build" / "scout"
    out.mkdir(parents=True, exist_ok=True)
    cpath = out / "candidates.json"
    allc = json.loads(cpath.read_text()) if cpath.exists() else {}
    for need in needs:
        if only and need["id"] not in only:
            continue
        cands = search(need)
        allc[need["id"]] = cands
        sheet(need, cands, out / f"{need['id']}.jpg")
        print(f"{need['id']}: {len(cands)} candidates ({', '.join(sorted({c['source'] for c in cands}))})")
    cpath.write_text(json.dumps(allc, indent=1))


if __name__ == "__main__":
    main()
