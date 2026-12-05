"""Learning from real channel performance (data only, no guessing).

Source: pipeline/learn/learn.py (YouTube Data + Analytics API) runs as a learn.channel task on a worker with the
channel's credentials and writes research/channel/<channel>/learn.json. ingest() loads it into the metrics table.

What is computed (every number needs a minimum sample, otherwise "not enough data" and no effect):
  - topic words that beat / trail the channel median (views), n >= 2 videos per word
  - Shorts vs long-form median views per day since publish, n >= 3 each
  - publish hour (ET) buckets, n >= 3 per bucket
  - CTR / average view % / 30 s hold vs targets (learn.py T)
Effects on planning:
  - topic_boost(): -10..+10 points on a topic's score from its words' measured performance
  - format_bias(): how many Shorts per long the cadence should hold, within 1..3, only with enough data
"""
import json
import re
import statistics
import time
from datetime import datetime

from studio.config import ROOT

MIN_WORD, MIN_FORMAT, MIN_HOUR = 2, 3, 3
STOP = set("the a an of and or to in on for is it its how why what this that with from by at as be are was were did does "
           "can cant can't will not no new one".split())


def ingest(db, channel, root=ROOT):
    p = root / "research" / "channel" / channel / "learn.json"
    if not p.exists():
        p = root / "research" / "channel" / "learn.json"
    if not p.exists():
        return 0
    d = json.loads(p.read_text())
    n = 0
    for v in d.get("videos", []):
        vid = v.get("id") or v.get("video_id")
        if not vid:
            continue
        secs = v.get("length_s") or v.get("seconds") or 0
        fmt = "short" if (v.get("format") == "short" or (secs and secs <= 180)) else "long"
        db.execute("INSERT OR REPLACE INTO metrics(video_id, channel, title, format, published_at, views, ctr, avg_pct, hold30, subs_per_1k, fetched_at) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                   (vid, channel, v.get("title"), fmt, v.get("published") or v.get("published_at"), v.get("views"), v.get("ctr"),
                    v.get("avg_view_pct", v.get("avg_pct")), v.get("hold30"), v.get("subs_per_1k"), time.time()))
        n += 1
    return n


def words(title):
    return {w for w in re.findall(r"[a-z0-9$]+", (title or "").lower()) if w not in STOP and len(w) > 2}


def _vpd(r):
    try:
        days = max((time.time() - datetime.fromisoformat(str(r["published_at"]).replace("Z", "+00:00")).timestamp()) / 86400, 1)
    except (ValueError, TypeError):
        return None
    return (r["views"] or 0) / days


def report(db, channel):
    rows = db.query("SELECT * FROM metrics WHERE channel=?", (channel,))
    out = {"videos": len(rows), "notes": []}
    if not rows:
        out["notes"].append("no published videos with data yet")
        return out
    longs = [r for r in rows if r["format"] == "long"]
    med = statistics.median([r["views"] or 0 for r in longs]) if longs else None
    w = {}
    for r in longs:
        for t in words(r["title"]):
            w.setdefault(t, []).append(r["views"] or 0)
    if med:
        out["topic_words"] = sorted(({"word": k, "n": len(v), "ratio": round(statistics.median(v) / med, 2)} for k, v in w.items() if len(v) >= MIN_WORD),
                                    key=lambda x: -x["ratio"])
    fm = {}
    for f in ("long", "short"):
        v = [x for x in (_vpd(r) for r in rows if r["format"] == f) if x is not None]
        fm[f] = {"n": len(v), "median_views_per_day": round(statistics.median(v), 1) if len(v) >= MIN_FORMAT else None}
    out["formats"] = fm
    hours = {}
    for r in rows:
        try:
            h = datetime.fromisoformat(str(r["published_at"]).replace("Z", "+00:00")).hour
        except (ValueError, TypeError):
            continue
        hours.setdefault(h, []).append(_vpd(r) or 0)
    out["publish_hours_utc"] = {h: round(statistics.median(v), 1) for h, v in sorted(hours.items()) if len(v) >= MIN_HOUR}
    for k, target in (("ctr", 4.0), ("avg_pct", 40.0), ("hold30", 70.0)):
        v = [r[k] for r in rows if r[k] is not None]
        out[k] = {"median": round(statistics.median(v), 2) if v else None, "target": target, "n": len(v)}
    return out


def topic_boost(db, channel, title):
    rep = report(db, channel)
    tw = {x["word"]: x for x in rep.get("topic_words", [])}
    hits = [tw[t]["ratio"] for t in words(title) if t in tw]
    if not hits:
        return 0.0
    r = statistics.median(hits)
    return round(max(-10.0, min(10.0, (r - 1.0) * 10)), 1)


def format_bias(db, channel, default_shorts_per_long=1):
    f = report(db, channel).get("formats", {})
    lo, sh = (f.get("long") or {}).get("median_views_per_day"), (f.get("short") or {}).get("median_views_per_day")
    if not lo or not sh:
        return default_shorts_per_long, "not enough data: keep the channel cadence"
    if sh > 2 * lo:
        return min(3, default_shorts_per_long + 1), f"Shorts earn {sh:.0f}/day vs long {lo:.0f}/day: one more Short per long"
    if sh < 0.5 * lo:
        return max(1, default_shorts_per_long - 1), f"Shorts earn {sh:.0f}/day vs long {lo:.0f}/day: fewer Shorts"
    return default_shorts_per_long, "formats perform alike: keep the cadence"
