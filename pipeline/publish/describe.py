"""Build the YouTube description and the pinned comment for a video (upload standard, docs/21).

Usage: python3 pipeline/publish/describe.py <videoDir> <plan.json>
   -> <videoDir>/build/description.txt and <videoDir>/build/pinned-comment.txt

Order (docs/21 section 3): hook with the main keyword in the first 150 characters, summary, chapters, next video /
playlist, subscribe link, sources, credits, disclaimer, hashtags. Chapters come from the rendered plan, so the
timestamps always match the cut. YouTube counts the limit in bytes (5,000), not characters, so every size check
here is in UTF-8 bytes. When the text is too long, it is shortened in this order, never dropping a licence credit:
sources move to the pinned comment (at least 3 stay), then credits are compacted, then grouped by licence.
"""
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 4900  # bytes; YouTube allows 5,000, the margin covers Studio's own line-break handling
COMMENT_LIMIT = 9500  # characters; YouTube comments allow 10,000
MIN_SOURCES = 3



def channel_of(vdir):
    """videos/<channel>/<id>, or videos/<channel>/shorts/<id> for a Short (docs/22)."""
    vdir = Path(vdir).resolve()
    return vdir.parent.parent.name if vdir.parent.name == "shorts" else vdir.parent.name

def nbytes(s):
    return len(s.encode("utf-8"))


def stamp(t):
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def channel_upload(vdir):
    seo = yaml.safe_load((ROOT / "channels" / channel_of(vdir) / "seo.yaml").read_text()) or {}
    return seo.get("upload", {}), seo


def chapters_of(pub, plan):
    ch = [(0, pub.get("cold_open", "Intro"))]
    for s in plan["shots"]:
        if s["kind"] == "chapter" and s["from"] - ch[-1][0] >= 10:
            ch.append((s["from"], s["props"].get("title", "Chapter")))
    # The last chapter must also last >= 10 s (YouTube drops all chapters otherwise).
    end = max((s["to"] for s in plan["shots"]), default=0)
    while len(ch) > 1 and end - ch[-1][0] < 10:
        ch.pop()
    return ch


def sources_of(vdir):
    """(claim, url) for every source link in the sources.md table; links may sit anywhere in the last cell."""
    out, seen = [], set()
    for line in (vdir / "sources.md").read_text().splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        urls = [u.rstrip(".,;)") for u in re.findall(r"https?://\S+", cells[-1])]
        new = [u for u in urls if u not in seen]
        if new:
            seen.update(new)
            out.append((cells[0], " ; ".join(new)))
    return out


CREDIT = re.compile(r'^- "(?P<title>.*)" by (?P<author>.*?), (?P<lic>(?:CC|Public|PD)[^(]*?)\s*\((?P<licurl>https?://[^)]*)\) - (?P<url>\S+)\s*$')


def credits_of(vdir):
    p = vdir / "build/credits.md"
    lines = [l for l in p.read_text().splitlines() if not l.startswith("# ")] if p.exists() else []
    return "\n".join(lines).strip()


def compact_credits(text):
    """One short line per item: author, licence, source link (title dropped; the link names the file)."""
    out = []
    for l in text.splitlines():
        m = CREDIT.match(l)
        out.append(f"- {m['author']} ({m['lic'].strip()}): {m['url']}" if m else l)
    return "\n".join(out)


def grouped_credits(text):
    """Last resort: authors grouped by licence; the full credit lines go to the pinned comment."""
    groups, rest = {}, []
    for l in text.splitlines():
        m = CREDIT.match(l)
        if m:
            url = m["licurl"].replace("http://", "https://").rstrip("/") + "/"
            g = groups.setdefault((m["lic"].strip(), url), [])
            if m["author"] not in g:
                g.append(m["author"])
        else:
            rest.append(l)
    lines = [l for l in rest if l.strip()]
    for (lic, url), authors in groups.items():
        lines.append(f"- {lic} ({url}): {', '.join(authors)}")
    lines.append("Every image with its link and licence: see the pinned comment.")
    return "\n".join(lines)


def build(vdir, plan):
    pub = json.loads((vdir / "publish.json").read_text())
    up, seo = channel_upload(vdir)
    chapters = chapters_of(pub, plan)
    sources = sources_of(vdir)
    credits = credits_of(vdir)
    # Topic hashtag(s) from publish.json first, then the channel's; 3 at most (all 3 then show above the title).
    tags = []
    for h in (pub.get("hashtags") or []) + (up.get("hashtags") or []):
        h = "#" + re.sub(r"[^A-Za-z0-9_]", "", h.lstrip("#"))
        if h.lower() not in [t.lower() for t in tags] and len(h) > 1:
            tags.append(h)
    tags = tags[:3]

    nxt = []
    if pub.get("next_video"):
        nxt.append(f"▶ Watch next: {pub['next_video']}")
    if pub.get("playlist_url"):
        nxt.append(f"▶ Full series: {pub['playlist_url']}")
    sub = up.get("subscribe", "")

    def assemble(src_list, cred, note=""):
        parts = [
            pub["intro"].strip(),
            "Chapters\n" + "\n".join(f"{stamp(t)} {n}" for t, n in chapters),
            "\n".join(nxt),
            sub.strip(),
            ("Sources\n" + "\n".join(f"- {c}: {u}" for c, u in src_list) + note) if src_list else "",
            ("Credits\n" + cred) if cred else "",
            pub.get("disclaimer", "").strip(),
            " ".join(tags),
        ]
        return "\n\n".join(p for p in parts if p).strip()

    # Keep the most of both: full credits with all sources, else fewer sources (>= 5) before shorter credits,
    # then compact credits, then credits grouped by licence; never fewer than MIN_SOURCES unless nothing else fits.
    full_sources = list(sources)
    note = "\n(Full source list in the pinned comment.)"
    text, credit_mode = None, "full"
    for credit_mode, cred, floor in (("full", credits, 5), ("compact", compact_credits(credits), 5),
                                     ("grouped", grouped_credits(credits), MIN_SOURCES), ("grouped", grouped_credits(credits), 1)):
        for n in range(len(full_sources), min(floor, len(full_sources)) - 1, -1):
            t = assemble(full_sources[:n], cred, note if n < len(full_sources) else "")
            if nbytes(t) <= LIMIT:
                text, sources = t, full_sources[:n]
                break
        if text:
            break
    moved = len(sources) < len(full_sources)

    # Pinned comment: the question that starts the comments, then everything that did not fit.
    comment = [pub.get("pinned_question", "").strip()]
    if moved:
        comment.append("Sources\n" + "\n".join(f"- {c}: {u}" for c, u in full_sources))
    if credit_mode != "full":
        comment.append("Image credits\n" + "\n".join(l for l in credits.splitlines() if l.startswith("- ")))
    comment = "\n\n".join(c for c in comment if c)[:COMMENT_LIMIT]
    info = {"bytes": nbytes(text), "chapters": len(chapters), "sources_in_description": len(sources),
            "sources_total": len(full_sources), "credit_mode": credit_mode, "hashtags": tags}
    return text, comment, info


if __name__ == "__main__":
    vdir = Path(sys.argv[1])
    text, comment, info = build(vdir, json.loads(Path(sys.argv[2]).read_text()))
    (vdir / "build").mkdir(exist_ok=True)
    (vdir / "build/description.txt").write_text(text + "\n")
    (vdir / "build/pinned-comment.txt").write_text(comment + "\n")
    print(json.dumps(info))
