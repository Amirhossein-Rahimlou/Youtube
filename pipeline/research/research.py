"""Stage 1: competitor and topic research with the YouTube Data API (and optional editing metrics).

Usage:
  python3 pipeline/research/research.py competitors              # refresh competitor benchmark
  python3 pipeline/research/research.py topic "<slug>" "<query>" ["<query>" ...]   # validate one topic

Writes research/competitors/{data.json,report.md} or research/topics/<slug>/{data.json,report.md}.
Needs YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN. Quota: competitors ~60 units,
topic ~100 units per query (search.list). The free quota is 10,000 units a day.

Editing metrics (cuts per minute, shot length, loudness) need the video file. They are measured with
yt-dlp + ffmpeg when YouTube allows the download from the runner; otherwise the report says so and the
benchmark falls back to docs/11-competitor-benchmark.md.
"""
import datetime as dt
import json
import os
import re
import statistics as st
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://www.googleapis.com/youtube/v3/"
NOW = dt.datetime.now(dt.timezone.utc)


def token():
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"], "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data, timeout=30) as r:
        return json.loads(r.read())["access_token"]


TOKEN = None


def yt(path, **params):
    global TOKEN
    TOKEN = TOKEN or token()
    req = urllib.request.Request(API + path + "?" + urllib.parse.urlencode(params), headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def iso_seconds(d):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    dd, h, mi, s = (int(x or 0) for x in m.groups())
    return dd * 86400 + h * 3600 + mi * 60 + s


def videos(ids):
    out = []
    for i in range(0, len(ids), 50):
        r = yt("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for v in r.get("items", []):
            pub = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
            days = max(1, (NOW - pub).days)
            views = int(v["statistics"].get("viewCount", 0))
            out.append({"id": v["id"], "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"],
                        "channel_id": v["snippet"]["channelId"], "published": v["snippet"]["publishedAt"][:10],
                        "days": days, "views": views, "views_per_day": round(views / days),
                        "likes": int(v["statistics"].get("likeCount", 0)), "comments": int(v["statistics"].get("commentCount", 0)),
                        "seconds": iso_seconds(v["contentDetails"]["duration"])})
    return out


def channel(handle):
    r = yt("channels", part="snippet,statistics,contentDetails", forHandle=handle.lstrip("@"))
    if not r.get("items"):
        return None
    c = r["items"][0]
    uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in yt("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50).get("items", [])]
    vids = [v for v in videos(ids) if v["seconds"] > 180]  # long-form only
    med = st.median([v["views"] for v in vids]) if vids else 0
    for v in vids:
        v["outlier"] = round(v["views"] / med, 2) if med else 0
    return {"handle": handle, "id": c["id"], "title": c["snippet"]["title"], "subs": int(c["statistics"].get("subscriberCount", 0)),
            "median_views": med, "median_minutes": round(st.median([v["seconds"] for v in vids]) / 60, 1) if vids else 0,
            "uploads_per_month": round(len([v for v in vids if v["days"] <= 90]) / 3, 1), "videos": vids}


# ---------------- editing metrics (best effort) ----------------

def editing_metrics(video_id, seconds=240):
    """Download the first minutes at 360p and measure cut rate, shot length, loudness, music/silence."""
    tmp = Path("/tmp/yt") / video_id
    tmp.mkdir(parents=True, exist_ok=True)
    f = tmp / "v.mp4"
    try:
        subprocess.run(["yt-dlp", "-q", "-f", "18/best[height<=360]", "--download-sections", f"*0-{seconds}", "-o", str(f),
                        f"https://www.youtube.com/watch?v={video_id}"], check=True, timeout=300, capture_output=True)
    except Exception as e:
        return {"error": f"download blocked: {str(e)[:120]}"}
    log = subprocess.run(["ffmpeg", "-i", str(f), "-vf", "scdet=threshold=10", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    cuts = [float(x) for x in re.findall(r"lavfi\.scd\.time: ([\d.]+)", log)]
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)]).strip() or seconds)
    shots = [b - a for a, b in zip([0] + cuts, cuts + [dur])]
    loud = subprocess.run(["ffmpeg", "-i", str(f), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)
    sil = subprocess.run(["ffmpeg", "-i", str(f), "-af", "silencedetect=n=-40dB:d=0.4", "-f", "null", "-"], capture_output=True, text=True).stderr
    silence = sum(float(x) for x in re.findall(r"silence_duration: ([\d.]+)", sil))
    first30 = [c for c in cuts if c <= 30]
    return {"measured_seconds": round(dur), "cuts_per_min": round(len(cuts) / dur * 60, 1),
            "median_shot_s": round(st.median(shots), 2) if shots else None, "max_shot_s": round(max(shots), 1) if shots else None,
            "cuts_first_30s": len(first30), "integrated_lufs": float(lufs[-1]) if lufs else None,
            "silence_pct": round(silence / dur * 100, 1)}


# ---------------- reports ----------------

def title_features(t):
    return {"words": len(t.split()), "number": bool(re.search(r"\d", t)), "question": "?" in t,
            "why_how": bool(re.match(r"(why|how)\b", t, re.I)), "colon_or_dash": bool(re.search(r"[:|\-–]", t))}


def competitors():
    handles = re.findall(r'"(@[^"]+)"', (ROOT / "channels/economics/competitors.yaml").read_text())
    chans, missing = [], []
    for h in handles:
        try:
            c = channel(h)
        except Exception as e:
            c = None
            print(f"{h}: {e}")
        (chans.append(c) if c else missing.append(h))
    allv = [dict(v, subs=c["subs"]) for c in chans for v in c["videos"]]
    outliers = sorted([v for v in allv if v["outlier"] >= 2.5], key=lambda v: -v["outlier"])[:30]
    measure = os.environ.get("MEASURE_EDITING", "1") == "1"
    for v in outliers[:8] if measure else []:
        v["editing"] = editing_metrics(v["id"])
    out = ROOT / "research/competitors"
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({"date": NOW.date().isoformat(), "channels": chans, "outliers": outliers, "missing": missing}, indent=1))
    L = [f"# Competitor benchmark ({NOW.date()})", "", "| Channel | Subs | Median views | Median length | Uploads/month |", "|---|---|---|---|---|"]
    for c in sorted(chans, key=lambda c: -c["median_views"]):
        L.append(f"| {c['title']} | {c['subs']:,} | {c['median_views']:,.0f} | {c['median_minutes']} min | {c['uploads_per_month']} |")
    if missing:
        L += ["", f"Not resolved: {', '.join(missing)}"]
    L += ["", "## Outlier videos (views at least 2.5x the channel median)", "", "| x | Views | Min | Title | Channel |", "|---|---|---|---|---|"]
    for v in outliers:
        L.append(f"| {v['outlier']} | {v['views']:,} | {v['seconds'] // 60} | [{v['title']}](https://youtu.be/{v['id']}) | {v['channel']} |")
    tf = [title_features(v["title"]) for v in outliers]
    if tf:
        L += ["", "## Title patterns in outliers", ""]
        for k in ["number", "question", "why_how", "colon_or_dash"]:
            L.append(f"- {k}: {sum(t[k] for t in tf) * 100 // len(tf)}%")
        L.append(f"- median words: {st.median(t['words'] for t in tf)}")
    ed = [v for v in outliers if v.get("editing") and "error" not in v["editing"]]
    L += ["", "## Editing metrics (first 4 minutes, measured)", ""]
    if ed:
        L += ["| Video | Cuts/min | Median shot | Cuts in first 30 s | LUFS | Silence % |", "|---|---|---|---|---|---|"]
        for v in ed:
            e = v["editing"]
            L.append(f"| {v['title'][:50]} | {e['cuts_per_min']} | {e['median_shot_s']} s | {e['cuts_first_30s']} | {e['integrated_lufs']} | {e['silence_pct']} |")
    else:
        errs = {v["editing"]["error"][:60] for v in outliers if v.get("editing")}
        L.append("Not measured on this run (" + ("; ".join(errs) or "disabled") + "). Use docs/11-competitor-benchmark.md.")
    (out / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:40]))


def topic(slug, queries):
    after = (NOW - dt.timedelta(days=730)).isoformat().replace("+00:00", "Z")
    ids = []
    for qq in queries:
        for order in ("viewCount", "relevance"):
            r = yt("search", part="id", q=qq, type="video", order=order, maxResults=25, publishedAfter=after, videoDuration="medium")
            ids += [i["id"]["videoId"] for i in r.get("items", [])]
            r = yt("search", part="id", q=qq, type="video", order=order, maxResults=25, publishedAfter=after, videoDuration="long")
            ids += [i["id"]["videoId"] for i in r.get("items", [])]
    vids = {v["id"]: v for v in videos(list(dict.fromkeys(ids)))}.values()
    vids = sorted(vids, key=lambda v: -v["views"])
    # Channel sizes for the outlier test
    chans = {}
    cids = list({v["channel_id"] for v in vids})
    for i in range(0, len(cids), 50):
        for c in yt("channels", part="statistics", id=",".join(cids[i:i + 50])).get("items", []):
            chans[c["id"]] = int(c["statistics"].get("subscriberCount", 0) or 0)
    for v in vids:
        v["subs"] = chans.get(v["channel_id"], 0)
        v["views_per_sub"] = round(v["views"] / v["subs"], 2) if v["subs"] else 0
    top = list(vids)[:10]
    med_top = st.median([v["views"] for v in top]) if top else 0
    small_wins = [v for v in vids if v["subs"] < 500_000 and v["views_per_sub"] >= 1.0 and v["views"] >= 50_000]
    recent_big = [v for v in vids if v["days"] <= 60 and v["views"] >= 100_000]
    demand = 30 if med_top >= 1_000_000 else 22 if med_top >= 300_000 else 15 if med_top >= 100_000 else 8 if med_top >= 30_000 else 2
    proof = min(20, len(small_wins) * 5)
    gap = 20 if len(recent_big) <= 1 else 12 if len(recent_big) <= 3 else 5 if len(recent_big) <= 6 else 0
    rpm = 10  # business/finance niche; adjust per channel
    score = demand + proof + gap + rpm  # + asset availability (0-20) from the scout stage
    out = ROOT / "research/topics" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({"date": NOW.date().isoformat(), "queries": queries, "videos": list(vids),
                                               "score": {"demand": demand, "proof": proof, "gap": gap, "rpm": rpm, "subtotal": score}}, indent=1))
    L = [f"# Topic research: {slug} ({NOW.date()})", "", f"Queries: {', '.join(queries)}", "",
         "## Score (pass: 65 of 100 including asset availability)", "",
         f"| Demand | Small-channel proof | Gap / freshness | RPM fit | Subtotal (of 80) |", "|---|---|---|---|---|",
         f"| {demand}/30 (median top-10 views {med_top:,.0f}) | {proof}/20 ({len(small_wins)} wins) | {gap}/20 ({len(recent_big)} big videos in 60 days) | {rpm}/10 | **{score}** |",
         "", "Asset availability (0-20) is added after the scout stage: 20 if every named subject has a real, licensed photo or logo.",
         "", "## Existing videos on this topic (top 25 by views)", "", "| Views | Subs | Days | Min | Title | Channel |", "|---|---|---|---|---|---|"]
    for v in list(vids)[:25]:
        L.append(f"| {v['views']:,} | {v['subs']:,} | {v['days']} | {v['seconds'] // 60} | [{v['title']}](https://youtu.be/{v['id']}) | {v['channel']} |")
    L += ["", "## What the reviewer must decide from this table", "",
          "- Angle: which question do the top videos NOT answer? Our title must promise that.",
          "- Packaging: title words and thumbnail ideas used by the top 3; ours must be clearly different.",
          "- Length: median length of the top 10 is the target length band."]
    (out / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    if sys.argv[1] == "competitors":
        competitors()
    else:
        topic(sys.argv[2], sys.argv[3:])
