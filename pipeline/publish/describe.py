"""Build the YouTube description for a video from its publish.json, plan, sources and credits.

Usage: python3 pipeline/publish/describe.py <videoDir> <plan.json>   -> writes <videoDir>/build/description.txt

Chapters come from the rendered plan (chapter shots), so timestamps always match the cut.
"""
import json
import re
import sys
from pathlib import Path

LIMIT = 5000  # YouTube description limit (characters)


def stamp(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def build(vdir, plan):
    pub = json.loads((vdir / "publish.json").read_text())
    chapters = [(0, pub.get("cold_open", "Intro"))]
    for s in plan["shots"]:
        if s["kind"] == "chapter" and s["from"] - chapters[-1][0] >= 10:
            chapters.append((s["from"], s["props"].get("title", "Chapter")))
    sources = []
    for line in (vdir / "sources.md").read_text().splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 3 and re.match(r"https?://", cells[-1]) and cells[-1] not in [u for _, u in sources]:
            sources.append((cells[0], cells[-1]))
    credits = (vdir / "build/credits.md").read_text() if (vdir / "build/credits.md").exists() else ""
    credits = "\n".join(l for l in credits.splitlines() if not l.startswith("# ")).strip()
    parts = [pub["intro"], "Chapters\n" + "\n".join(f"{stamp(t)} {n}" for t, n in chapters),
             "Sources\n" + "\n".join(f"- {c}: {u}" for c, u in sources), "Credits\n" + credits, pub.get("disclaimer", "")]
    text = "\n\n".join(p for p in parts if p).strip()
    while len(text) > LIMIT and sources:  # drop sources from the end before anything else
        sources.pop()
        parts[2] = "Sources\n" + "\n".join(f"- {c}: {u}" for c, u in sources) + "\n(Full list in the pinned comment.)"
        text = "\n\n".join(p for p in parts if p).strip()
    return text, chapters


if __name__ == "__main__":
    vdir = Path(sys.argv[1])
    text, chapters = build(vdir, json.loads(Path(sys.argv[2]).read_text()))
    (vdir / "build").mkdir(exist_ok=True)
    (vdir / "build/description.txt").write_text(text + "\n")
    print(f"{len(text)} chars, {len(chapters)} chapters")
