"""Topic agent. Scoring is Python (the YouTube numbers from pipeline/research/research.py); the model only writes
angles and titles for topics that already passed the numbers.

Studio topic score (0-100) = research.py subtotal (demand 30 + proof 20 + gap 20 + RPM 10)
                           + assets 0-20 (15 when a Wikipedia article exists, else 5; the scout confirms later)
                           + performance boost from this channel's own data (studio/analytics.py, -10..+10)
A topic must also be high_potential (research.py bar) and >= scheduler.min_topic_score.
"""
import json
import re
import time

from studio.config import ROOT
from studio.db import j


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def used_slugs(ctx):
    return {p.name[4:] for p in ctx.videos.glob("[0-9][0-9][0-9]-*")} | {p.name[4:] for p in (ctx.videos / "shorts").glob("[0-9][0-9][0-9]-*")}


def ingest(db, channel, slug, fmt="long", root=ROOT, boost=0.0, assets=None):
    """Read research/topics/<slug>/data.json (written by a research.topic task) into the topic bank."""
    p = root / "research" / "topics" / slug / "data.json"
    d = json.loads(p.read_text())
    sc = d.get("score", {})
    if assets is None:
        assets = 15  # until the storyboard/scout step measures it
    total = (sc.get("subtotal") or 0) + assets + boost
    status = "candidate" if sc.get("high_potential") else "rejected"
    title = slug.replace("-", " ").title()
    db.execute("INSERT INTO topics(channel, slug, title, format, score, source, status, created_at) VALUES(?,?,?,?,?,?,?,?) "
               "ON CONFLICT(channel, slug, format) DO UPDATE SET score=excluded.score, source=excluded.source, "
               "status=CASE WHEN topics.status IN ('picked','used') THEN topics.status ELSE excluded.status END",
               (channel, slug, title, fmt, round(total, 1), j({"research": sc, "assets": assets, "boost": boost,
                                                                "competitor_titles": [v.get("title") for v in (d.get("videos") or [])[:5]]}),
                status, time.time()))
    return db.one("SELECT * FROM topics WHERE channel=? AND slug=? AND format=?", (channel, slug, fmt))


def best(db, channel, fmt, min_score):
    return db.one("SELECT * FROM topics WHERE channel=? AND format=? AND status='candidate' AND score>=? ORDER BY score DESC, created_at LIMIT 1",
                  (channel, fmt, min_score))


def seeds_to_research(ctx, db, limit=3):
    """Next seeds (channel studio.topic_seeds) that have no research yet. Returns [(slug, queries)]."""
    known = {r["slug"] for r in db.query("SELECT slug FROM topics WHERE channel=?", (ctx.id,))} | used_slugs(ctx)
    out = []
    for s in ctx.p["studio"].get("topic_seeds") or []:
        q = [s] if isinstance(s, str) else list(s.get("queries") or [s.get("title")])
        slug = slugify(q[0] if isinstance(s, str) else s.get("slug") or q[0])
        if slug in known:
            continue
        out.append((slug, q[:3]))
        if len(out) >= limit:
            break
    return out


def write_angles(gw, db, ctx, topic, task_id=None):
    src = json.loads(topic["source"] or "{}")
    comp = "\n".join(f"- {t}" for t in src.get("competitor_titles", []) if t)
    prompt = (f"{ctx.brief()}\nTopic: {topic['slug'].replace('-', ' ')}\nTop competing videos (do not copy their titles):\n{comp}\n"
              "Give up to 3 original angles. Each: a YouTube title under 70 characters that names a concrete number or "
              "stake, the angle in one sentence, and the first spoken line (hook).")
    taken = {(t or "").lower() for t in src.get("competitor_titles", [])}
    r = gw.run("topic.angles", prompt, task_id=task_id,
               check=lambda d: [f"title copies a competitor: {a['title']}" for a in d["angles"] if a["title"].lower() in taken])
    a = r.data["angles"][0]
    db.execute("UPDATE topics SET title=?, angle=?, source=? WHERE id=?",
               (a["title"], a["angle"], j({**src, "angles": r.data["angles"]}), topic["id"]))
    return r.data["angles"]
