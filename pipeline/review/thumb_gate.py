"""Thumbnail gate (docs/13-thumbnail-standard.md): checks every rendered variant and builds a review sheet.

Usage: python pipeline/review/thumb_gate.py <videoDir> <dir with thumb-<id>.png>
Writes <videoDir>/build/review/thumbs.json, thumbs.md and thumbs-sheet.jpg (each variant at full size, at the
mobile Home size of 320 px and at the Suggested size of 168 px). Exits 1 if the picked variant fails or fewer than
3 variants pass. The picked variant is publish.json "thumbnail_pick" (default: the first one).
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]

STOP = set("a an the of to in on for and or but is it its was why how what who when it's wasn't not this that".split())
BG_OK = {"teal", "navy", "orange", "purple"}
MIN_FONT = 110  # px at 1280 wide: about 9 px cap height on a 168 px Suggested thumbnail


def words(lines):
    return [w for line in lines for w in line["t"].split()]


def font_px(t, width, cap):
    # Same fit as Thumb.tsx: Inter Tight 900 caps with stroke, about 0.72 em per character.
    return min(cap, int(width / (max(1, len(t)) * 0.72)))


def sizes(v):
    lines = v.get("lines", [])
    if v.get("layout") == "versus":
        return [font_px(l["t"], 1180, 190) for l in lines[:1]]
    cap = 165 if len(lines) >= 3 else 215
    return [font_px(l["t"], 560, cap) for l in lines[:3]]


def numbers(text):
    out = []
    for m in re.finditer(r"\$?(\d+(?:\.\d+)?)\s*([BMK%]|billion|million)?", text, re.I):
        out.append(float(m.group(1)))
    return out


def lum(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def tokens(text):
    return {x.lower().strip("()$.,!?:;'\"\u2019") for x in text.split()} - STOP - {""}


def rivals(vdir):
    """Top 10 competitor titles (by views) and the topic words from research/topics/<slug>/data.json (docs/10 stage 2)."""
    pub = json.loads((vdir / "publish.json").read_text())
    slug = pub.get("topic") or re.sub(r"^\d+-", "", vdir.name)
    p = ROOT / "research/topics" / slug / "data.json"
    if not p.exists():
        return [], set()
    d = json.loads(p.read_text())
    vids = sorted(d.get("videos", []), key=lambda x: -x.get("views", 0))[:10]
    topic = set().union(*[tokens(q) for q in d.get("queries", [])]) if d.get("queries") else set()
    return [x["title"] for x in vids], topic | {w.rstrip("s") for w in topic}


def check(v, png, title, facts, comp=([], set())):
    rows = []

    def row(cid, name, ok, value, target):
        rows.append({"id": cid, "name": name, "ok": bool(ok), "value": str(value), "target": target})

    im = Image.open(png)
    a = np.asarray(im.convert("RGB")).astype(float)
    row("T1", "Size and format", im.size == (1280, 720) and png.stat().st_size < 2_000_000,
        f"{im.size[0]}x{im.size[1]}, {png.stat().st_size // 1024} KB", "1280x720 PNG under 2 MB")
    w = words(v.get("lines", []))
    row("T2", "Overlay text is short", 1 <= len(w) <= 4, f"{len(w)} words: {' '.join(w)}", "1-4 words")
    tw = {x.lower().strip("$.,!?") for x in w} - STOP
    shared = tw & ({x.lower().strip("()$.,!?") for x in title.split()} - STOP)
    row("T3", "Text adds to the title instead of repeating it", len(shared) <= 1, f"shared: {sorted(shared) or 'none'}", "<= 1 shared word")
    bad = [n for n in numbers(" ".join(w)) if not any(abs(f - n) <= max(0.05 * f, 0.15) for f in facts)]
    row("T4", "Every number is in the sources", not bad, f"unsourced: {bad or 'none'}", "0 unsourced numbers")
    fs = sizes(v)
    row("T5", "Readable on a phone", fs and min(fs) >= MIN_FONT, f"smallest line {min(fs) if fs else 0} px", f">= {MIN_FONT} px at 1280 wide")
    subjects = 1 + (1 if v.get("rival") else 0)
    row("T6", "One focal subject (two for versus)", v.get("hero") and subjects <= (2 if v.get("layout") == "versus" else 1),
        f"{subjects} subject(s), layout {v.get('layout', 'hero')}", "hero: 1, versus: 2")
    g = np.abs(np.diff(lum(a), axis=1))
    edges = (g[590:, 1050:] > 25).mean()
    row("T7", "Bottom-right corner is free for the duration badge", edges <= 0.002,
        f"{edges:.2%} edge pixels", "<= 0.2% edge pixels in x > 1050, y > 590")
    L = lum(a) / 255
    row("T8", "Strong light/dark contrast (grayscale test)", L.std() >= 0.18, f"RMS contrast {L.std():.2f}", ">= 0.18")
    rg, yb = a[..., 0] - a[..., 1], 0.5 * (a[..., 0] + a[..., 1]) - a[..., 2]
    colorful = np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
    row("T9", "Saturated, not grey", colorful >= 40, f"colourfulness {colorful:.0f}", ">= 40 (Hasler-Suesstrunk)")
    mx, mn = a.max(-1), a.min(-1)
    sat = (mx - mn) / (mx + 1e-6)
    white = (mn > 225) & (sat < 0.12)
    black = mx < 28
    red = (a[..., 0] > 170) & (a[..., 1] < 70) & (a[..., 2] < 70)
    yt = (white | black | red).mean()
    row("T10", "Stands out from YouTube's red/white/black interface", yt <= 0.35, f"{yt:.0%} of pixels", "<= 35%")
    # T12: the packaging must differ from the top videos on the topic (docs/10 stage 2). Topic words (e.g. "qvc")
    # are allowed; two other shared words with one competitor title means we copied their hook.
    titles, topic = comp
    mine = tokens(" ".join(w)) - topic
    echo = [(t, sorted(mine & (tokens(t) - topic))) for t in titles]
    echo = [(t, s) for t, s in echo if len(s) >= 2]
    row("T12", "Differs from the top competitor videos", not echo,
        f"echoes '{echo[0][0][:50]}' ({', '.join(echo[0][1])})" if echo else f"checked against {len(titles)} titles" if titles else "no topic research found",
        "<= 1 shared word (topic words excluded) with each top-10 title")
    row("T11", "House style (palette and layout from the Thumb component)", v.get("bg", "teal") in BG_OK and v.get("layout", "hero") in ("hero", "versus"),
        f"bg {v.get('bg', 'teal')}, layout {v.get('layout', 'hero')}", f"bg in {sorted(BG_OK)}")
    return rows


def main():
    vdir, tdir = Path(sys.argv[1]), Path(sys.argv[2])
    pub = json.loads((vdir / "publish.json").read_text())
    title = pub["title"]
    facts = numbers((vdir / "sources.md").read_text() + " " + pub.get("intro", ""))
    variants = pub.get("thumbnails", [])
    comp = rivals(vdir)
    pick = pub.get("thumbnail_pick") or (variants[0]["id"] if variants else "")
    out, md = [], [f"# Thumbnail gate (docs/13): {vdir.name}", "", f"Title: {title}", f"Picked: {pick}", ""]
    for v in variants:
        png = tdir / f"thumb-{v['id']}.png"
        rows = check(v, png, title, facts, comp) if png.exists() else [{"id": "T0", "name": "rendered", "ok": False, "value": "missing", "target": "png"}]
        ok = all(r["ok"] for r in rows)
        out.append({"id": v["id"], "pass": ok, "checks": rows})
        md += [f"## {v['id']}: {'PASS' if ok else 'FAIL'}", "", "| | Check | Value | Target | |", "|---|---|---|---|---|"]
        md += [f"| {r['id']} | {r['name']} | {r['value']} | {r['target']} | {'pass' if r['ok'] else 'FAIL'} |" for r in rows] + [""]
    passing = [o["id"] for o in out if o["pass"]]
    video_ok = pick in passing and len(passing) >= 3
    md += [f"Variants passing: {len(passing)} (need >= 3 for Test & Compare). Picked variant passes: {pick in passing}.",
           f"**{'PASS' if video_ok else 'FAIL'}**"]
    rdir = vdir / "build/review"
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "thumbs.json").write_text(json.dumps({"pick": pick, "pass": video_ok, "variants": out}, indent=1))
    (rdir / "thumbs.md").write_text("\n".join(md) + "\n")
    # Review sheet: full size, mobile Home (320 px) and Suggested (168 px), as the viewer sees them.
    ims = [(v["id"], Image.open(tdir / f"thumb-{v['id']}.png").convert("RGB")) for v in variants if (tdir / f"thumb-{v['id']}.png").exists()]
    if ims:
        sheet = Image.new("RGB", (1280 + 40 + 320 + 40 + 168 + 40, len(ims) * 760), (24, 24, 24))
        d = ImageDraw.Draw(sheet)
        for i, (vid, im) in enumerate(ims):
            y = i * 760
            sheet.paste(im, (0, y))
            sheet.paste(im.resize((320, 180), Image.LANCZOS), (1320, y))
            sheet.paste(im.resize((168, 94), Image.LANCZOS), (1680, y))
            d.text((1320, y + 200), f"{vid}{'  (picked)' if vid == pick else ''}", fill=(255, 212, 59))
        sheet.save(rdir / "thumbs-sheet.jpg", quality=85)
    print("\n".join(md))
    sys.exit(0 if video_ok else 1)


if __name__ == "__main__":
    main()
