"""Stage 1: competitor and topic research with the YouTube Data API (and optional editing metrics).

Usage:
  CHANNEL=<channel> python3 pipeline/research/research.py competitors   # refresh channels/<channel>/competitors.yaml benchmark
  python3 pipeline/research/research.py topic "<slug>" "<query>" ["<query>" ...]   # validate one topic
  python3 pipeline/research/research.py niche <name> [<name> ...]   # channel launch gate, channels/candidates/<name>.yaml
  CHANNEL=<channel> python3 pipeline/research/research.py shorts        # Shorts benchmark of channels/<channel>/shorts.yaml (docs/22)
  CHANNEL=<channel> python3 pipeline/research/research.py shortstopic "<slug>" "<query>" [...]   # one standalone Short idea (S0)

CHANNEL (default economics) picks channels/<channel>/ for the RPM points and the competitor list.
Writes research/competitors/[<channel>/]{data.json,report.md} or research/topics/<slug>/{data.json,report.md}.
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
PASS = 75  # was 65 until video 001
# RPM fit points per channel (channels/<channel>/channel.yaml rpm_points): 10 finance/business/tech,
# 7 documentary/history/engineering, 6 true crime.
_cy = ROOT / "channels" / os.environ.get("CHANNEL", "economics") / "channel.yaml"
RPM_POINTS = int((re.search(r"^rpm_points:\s*(\d+)", _cy.read_text(), re.M) or [0, 10])[1]) if _cy.exists() else 10
API = "https://www.googleapis.com/youtube/v3/"
NOW = dt.datetime.now(dt.timezone.utc)


def token():
    data = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"].strip(), "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"].strip(), "grant_type": "refresh_token"}).encode()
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
    ch = os.environ.get("CHANNEL", "economics")
    handles = re.findall(r'"(@[^"]+)"', (ROOT / "channels" / ch / "competitors.yaml").read_text())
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
    # Priced In keeps research/competitors/; every other channel gets research/competitors/<channel>/.
    out = ROOT / "research/competitors" / ("" if ch == "economics" else ch)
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
    rpm = RPM_POINTS
    score = demand + proof + gap + rpm  # + asset availability (0-20) from the scout stage
    # High-potential bar (docs/15, lesson from video 001: QVC passed at 65 with only 227k median views).
    big = demand >= 22 and len(small_wins) >= 3
    out = ROOT / "research/topics" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({"date": NOW.date().isoformat(), "queries": queries, "videos": list(vids),
                                               "score": {"demand": demand, "proof": proof, "gap": gap, "rpm": rpm, "subtotal": score, "high_potential": big}}, indent=1))
    L = [f"# Topic research: {slug} ({NOW.date()})", "", f"Queries: {', '.join(queries)}", "",
         f"## Score (pass: {PASS} of 100 including asset availability, plus the high-potential bar)", "",
         f"High potential: **{'yes' if big else 'NO'}** (needs median top-10 views >= 300,000 and >= 3 small-channel wins). "
         "A topic without high potential is never produced, whatever the score.", "",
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


def niche(name):
    """Channel launch gate N1-N3 (docs/15): is the niche big enough before we build a channel for it?

    Reads channels/candidates/<name>.yaml (seed topics). Per seed: top long/medium videos of the last 2 years by
    views (2 search calls, about 200 quota units). Writes research/niches/<name>/{data.json,report.md}.
    """
    import yaml
    cfg = yaml.safe_load((ROOT / "channels/candidates" / f"{name}.yaml").read_text())
    after = (NOW - dt.timedelta(days=730)).isoformat().replace("+00:00", "Z")
    rows, allv = [], {}
    for seed in cfg["seeds"]:
        ids = []
        for dur in ("long", "medium"):
            r = yt("search", part="id", q=seed, type="video", order="viewCount", maxResults=25, publishedAfter=after, videoDuration=dur)
            ids += [i["id"]["videoId"] for i in r.get("items", [])]
        vids = sorted(videos(list(dict.fromkeys(ids))), key=lambda v: -v["views"])
        for v in vids:
            allv[v["id"]] = v
        top = [v["views"] for v in vids[:10]]
        rows.append({"seed": seed, "median_top10": st.median(top) if top else 0, "best": vids[0] if vids else None})
    chans, cids = {}, list({v["channel_id"] for v in allv.values()})
    for i in range(0, len(cids), 50):
        for c in yt("channels", part="statistics", id=",".join(cids[i:i + 50])).get("items", []):
            chans[c["id"]] = int(c["statistics"].get("subscriberCount", 0) or 0)
    for v in allv.values():
        v["subs"] = chans.get(v["channel_id"], 0)
    small = {}
    for v in allv.values():
        if v["subs"] < 500_000 and v["views"] >= 500_000:
            small.setdefault(v["channel_id"], v)
    strong = [r for r in rows if r["median_top10"] >= 300_000]
    n1 = len(strong) >= max(4, (len(rows) * 2 + 2) // 3)
    n2 = len(small) >= 5
    rpm = cfg.get("rpm_usd", [0, 0])
    n3 = rpm[0] >= 5
    ok = n1 and n2 and n3
    med = st.median([r["median_top10"] for r in rows]) if rows else 0
    out = ROOT / "research/niches" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({"date": NOW.date().isoformat(), "name": name, "pass": ok, "median_of_medians": med,
                                               "seeds": [{"seed": r["seed"], "median_top10": r["median_top10"], "best": r["best"]} for r in rows],
                                               "small_channel_hits": list(small.values())}, indent=1))
    L = [f"# Niche research: {cfg.get('title', name)} ({NOW.date()}): {'PASS' if ok else 'FAIL'}", "",
         f"{cfg.get('pitch', '')}", "", "| Gate | Check | Value | Target | |", "|---|---|---|---|---|",
         f"| N1 | Seed topics with high demand | {len(strong)}/{len(rows)} | >= 2/3 of seeds have median top-10 views >= 300k | {'pass' if n1 else 'FAIL'} |",
         f"| N2 | Small channels break out | {len(small)} channels | >= 5 channels under 500k subs with a 500k+ video (2 years) | {'pass' if n2 else 'FAIL'} |",
         f"| N3 | Pays enough | ${rpm[0]}-{rpm[1]} RPM | low end >= $5 | {'pass' if n3 else 'FAIL'} |",
         "", f"Median of seed medians: {med:,.0f} views.", "", "## Seeds", "", "| Median top-10 views | Seed | Best video |", "|---|---|---|"]
    for r in sorted(rows, key=lambda r: -r["median_top10"]):
        b = r["best"]
        L.append(f"| {r['median_top10']:,.0f} | {r['seed']} | " + (f"[{b['title'][:70]}](https://youtu.be/{b['id']}) ({b['views']:,}, {b['channel']})" if b else "-") + " |")
    L += ["", "## Small channels that broke out (the proof a new channel can win)", "", "| Views | Subs | Title | Channel |", "|---|---|---|---|"]
    for v in sorted(small.values(), key=lambda v: -v["views"])[:15]:
        L.append(f"| {v['views']:,} | {v['subs']:,} | [{v['title'][:70]}](https://youtu.be/{v['id']}) | {v['channel']} |")
    (out / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))
    return ok


# ---------------- Shorts (docs/22) ----------------

SHORT_MAX = 180  # YouTube counts vertical videos up to 3 minutes as Shorts (since 2024-10-15)


def shorts_cfg(ch):
    import yaml
    p = ROOT / "channels" / ch / "shorts.yaml"
    if not p.exists():
        p = ROOT / "channels" / "candidates" / f"{ch}.shorts.yaml"
    return yaml.safe_load(p.read_text()) or {}


def channel_shorts(handle, pages=2):
    """The channel's recent uploads that are Shorts (<= 3 min), newest first, with outlier scores."""
    r = yt("channels", part="snippet,statistics,contentDetails", forHandle=handle.lstrip("@"))
    if not r.get("items"):
        return None
    c = r["items"][0]
    uploads = c["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    for _ in range(pages):
        q = dict(part="contentDetails", playlistId=uploads, maxResults=50)
        if tok:
            q["pageToken"] = tok
        pl = yt("playlistItems", **q)
        ids += [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        tok = pl.get("nextPageToken")
        if not tok:
            break
    allv = videos(ids)
    sv = [v for v in allv if 0 < v["seconds"] <= SHORT_MAX]
    lv = [v for v in allv if v["seconds"] > SHORT_MAX]
    med = st.median([v["views"] for v in sv]) if sv else 0
    for v in sv:
        v["outlier"] = round(v["views"] / med, 2) if med else 0
        v.update(title_features(v["title"]))
    recent = [v for v in sv if v["days"] <= 90]
    return {"handle": handle, "id": c["id"], "title": c["snippet"]["title"], "subs": int(c["statistics"].get("subscriberCount", 0)),
            "shorts": sv, "median_views": med, "shorts_per_week": round(len(recent) / 13, 1),
            "share_of_uploads": round(len(sv) / max(1, len(allv)), 2), "long_median_views": st.median([v["views"] for v in lv]) if lv else 0,
            "median_seconds": st.median([v["seconds"] for v in sv]) if sv else 0}


def length_bands(vs):
    bands = [(0, 20), (21, 35), (36, 50), (51, 65), (66, 120), (121, SHORT_MAX)]
    out = []
    for a, b in bands:
        xs = [v["outlier"] for v in vs if a <= v["seconds"] <= b]
        out.append((f"{a}-{b} s", len(xs), round(st.median(xs), 2) if xs else 0))
    return out


def shorts():
    """Monthly Shorts benchmark per channel: who wins in our niche, how long, how often, which titles, how they cut."""
    ch = os.environ.get("CHANNEL", "economics")
    cfg = shorts_cfg(ch)
    handles = cfg.get("benchmark", [])
    chans, missing = [], []
    for h in handles:
        try:
            c = channel_shorts(h)
        except Exception as e:  # quota or network: keep the others
            print(f"{h}: {e}")
            c = None
        (chans if c and c["shorts"] else missing).append(c or h)
    missing = [m["handle"] if isinstance(m, dict) else m for m in missing]
    allv = [dict(v, subs=c["subs"], handle=c["handle"]) for c in chans for v in c["shorts"]]
    top = sorted(allv, key=lambda v: -v["outlier"])[:25]
    # Editing metrics of the best outliers (whole Short): cut rate, shot length, loudness, silence.
    if os.environ.get("EDIT_METRICS", "1") == "1":
        for v in top[:8]:
            v["edit"] = editing_metrics(v["id"], seconds=SHORT_MAX)
    out = ROOT / "research/shorts" / ch
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({"date": NOW.date().isoformat(), "channel": ch, "missing": missing,
                                               "channels": [{k: v for k, v in c.items() if k != "shorts"} for c in chans],
                                               "top": top, "videos": allv}, indent=1))
    feats = ["number", "question", "why_how"]
    win = [v for v in allv if v["outlier"] >= 2]
    rate = lambda vs, f: f"{sum(1 for v in vs if v[f]) / max(1, len(vs)):.0%}"
    edits = [v["edit"] for v in top if isinstance(v.get("edit"), dict) and "cuts_per_min" in v["edit"]]
    L = [f"# Shorts benchmark: {ch} ({NOW.date()})", "",
         f"{len(chans)} channels, {len(allv)} Shorts measured. Not found or no Shorts: {', '.join(missing) or 'none'}.", "",
         "## Channels", "", "| Channel | Subs | Shorts/week | Shorts share | Median Short views | Median long views | Median length |", "|---|---|---|---|---|---|---|"]
    for c in sorted(chans, key=lambda c: -c["median_views"]):
        L.append(f"| {c['title']} ({c['handle']}) | {c['subs']:,} | {c['shorts_per_week']} | {c['share_of_uploads']:.0%} | {c['median_views']:,.0f} | {c['long_median_views']:,.0f} | {c['median_seconds']:.0f} s |")
    L += ["", "## Length bands (median outlier score: views / the channel's median Short)", "", "| Length | Shorts | Median outlier |", "|---|---|---|"]
    L += [f"| {a} | {n} | {m} |" for a, n, m in length_bands(allv)]
    L += ["", "## Title patterns: winners (>= 2x channel median) vs all", "", "| Feature | Winners | All |", "|---|---|---|"]
    L += [f"| {f} | {rate(win, f)} | {rate(allv, f)} |" for f in feats]
    L.append(f"| median words | {st.median([v['words'] for v in win]) if win else '-'} | {st.median([v['words'] for v in allv]) if allv else '-'} |")
    if edits:
        L += ["", "## How the top outliers are cut (measured)", "",
              f"Cuts per minute median {st.median([e['cuts_per_min'] for e in edits])}, median shot {st.median([e['median_shot_s'] for e in edits if e['median_shot_s']])} s, "
              f"loudness median {st.median([e['integrated_lufs'] for e in edits if e['integrated_lufs'] is not None] or [0])} LUFS, silence median {st.median([e['silence_pct'] for e in edits])} %."]
    L += ["", "## Top 25 outliers (study these before writing a Short)", "", "| x median | Views | Length | Title | Channel |", "|---|---|---|---|---|"]
    for v in top:
        L.append(f"| {v['outlier']} | {v['views']:,} | {v['seconds']} s | [{v['title'][:70]}](https://youtube.com/shorts/{v['id']}) | {v['channel']} |")
    (out / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:30]))


def shortstopic(slug, queries):
    """Gate S0 for a standalone Short (not cut from one of our long videos): Shorts on this idea get views, and
    small channels win with it. Score 0-100, pass >= 70 (docs/22 section 4)."""
    ch = os.environ.get("CHANNEL", "economics")
    found = {}
    for q in queries:
        ids = [i["id"]["videoId"] for i in yt("search", part="id", q=q, type="video", videoDuration="short", maxResults=50,
                                              order="viewCount", publishedAfter=(NOW - dt.timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")).get("items", [])]
        for v in videos(ids):
            if 0 < v["seconds"] <= SHORT_MAX:
                found[v["id"]] = v
    vs = sorted(found.values(), key=lambda v: -v["views"])
    cids = list({v["channel_id"] for v in vs[:50]})
    subs = {}
    for i in range(0, len(cids), 50):
        for c in yt("channels", part="statistics", id=",".join(cids[i:i + 50])).get("items", []):
            subs[c["id"]] = int(c["statistics"].get("subscriberCount", 0))
    top20 = vs[:20]
    med = st.median([v["views"] for v in top20]) if top20 else 0
    small = [v for v in vs if subs.get(v["channel_id"], 1e9) < 100_000 and v["views"] >= 500_000]
    fresh = [v for v in top20 if v["days"] <= 90]
    demand = min(45, round(45 * med / 2_000_000))         # median top-20 Shorts views, full at 2M
    breakout = min(30, len(small) * 6)                     # small channels (< 100k subs) with a 500k+ Short
    recency = min(15, len(fresh) * 3)                      # the idea is still being served (last 90 days)
    fit = max(0, min(10, int(os.environ.get("FIT", "10"))))  # writer's judgement 0-10: does the idea sit in the channel's niche
    score = demand + breakout + recency + fit
    out = ROOT / "research/shorts-topics" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "data.json").write_text(json.dumps({"date": NOW.date().isoformat(), "channel": ch, "queries": queries, "score": score,
                                               "median_top20": med, "small_wins": small[:20], "videos": vs[:60]}, indent=1))
    L = [f"# Short idea: {slug} ({NOW.date()}): {score}/100 {'PASS' if score >= 70 else 'FAIL'}", "",
         f"Queries: {' | '.join(queries)}", "",
         f"| Part | Points | Basis |", "|---|---|---|",
         f"| Demand | {demand}/45 | median top-20 Shorts views {med:,.0f} (full at 2M) |",
         f"| Small-channel wins | {breakout}/30 | {len(small)} Shorts with 500k+ views from channels under 100k subs |",
         f"| Still served | {recency}/15 | {len(fresh)} of the top 20 are under 90 days old |",
         f"| Channel fit | {fit}/10 | {ch}, writer's judgement (FIT) |", "", "## Top 20", "", "| Views | Length | Title | Channel | Subs |", "|---|---|---|---|---|"]
    for v in top20:
        L.append(f"| {v['views']:,} | {v['seconds']} s | [{v['title'][:70]}](https://youtube.com/shorts/{v['id']}) | {v['channel']} | {subs.get(v['channel_id'], 0):,} |")
    (out / "report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))
    return score


if __name__ == "__main__":
    if sys.argv[1] == "competitors":
        competitors()
    elif sys.argv[1] == "shorts":
        shorts()
    elif sys.argv[1] == "shortstopic":
        sys.exit(0 if shortstopic(sys.argv[2], sys.argv[3:]) >= 70 else 1)
    elif sys.argv[1] == "niche":
        for n in sys.argv[2:]:
            try:
                niche(n)
            except Exception as e:  # quota or network: keep the other niches
                print(f"{n}: {e}")
    else:
        topic(sys.argv[2], sys.argv[3:])
