"""Post-publish analysis: learn from the last N videos before making the next one (docs/10 stage 0).

Usage: python3 pipeline/learn/learn.py <channel> [--last 5] [--out research/channel]
Writes <out>/learn.md and learn.json:
  - per video: views, CTR, average view %, 30-second hold, subscribers per 1,000 views, traffic sources
  - the retention curve, its steepest drops and its rewatch spikes, each mapped to the shot on screen
    (from the video's build/review/plan.json, found through videos/*/*/published.json)
  - lessons L1..Ln with a target; the next video must answer each one in its lessons.md (gate G0)
Needs the yt-analytics.readonly scope. Videos with no data yet (private, or < 48 h old) are listed and skipped.
"""
import json
import re
import statistics
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "publish"))
import yt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
# Targets for an education / business documentary channel (docs/12 section 3).
T = {"ctr": 4.0, "avg_pct": 40.0, "hold30": 70.0, "subs_per_1k": 3.0}


def dur_s(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def local_plans():
    out = {}
    for p in ROOT.glob("videos/*/*/published.json"):
        vid = json.loads(p.read_text()).get("video_id")
        plan = p.parent / "build/review/plan.json"
        if vid and plan.exists():
            out[vid] = (p.parent, json.loads(plan.read_text()))
    return out


def shot_at(plan, t):
    for s in plan["shots"]:
        if s["from"] <= t < s["to"]:
            return s
    return None


def analyse_curve(curve, length):
    """curve: [(ratio 0..1, audienceWatchRatio)]. Returns hold30, drops, spikes (seconds)."""
    if len(curve) < 10:
        return None, [], []
    xs = [c[0] * length for c in curve]
    ys = [c[1] * 100 for c in curve]
    hold30 = next((y for x, y in zip(xs, ys) if x >= 30), ys[-1])
    slopes = [(ys[i] - ys[i - 1]) / max(0.1, xs[i] - xs[i - 1]) for i in range(1, len(ys))]
    body = [s for x, s in zip(xs[1:], slopes) if x > 30] or slopes
    normal = statistics.median(body)
    drops = sorted([(xs[i], ys[i - 1] - ys[i]) for i, s in enumerate(slopes, 1)
                    if xs[i] > 15 and s < normal * 2.5 and ys[i - 1] - ys[i] >= 1.5], key=lambda d: -d[1])[:5]
    spikes = sorted([(xs[i], ys[i] - ys[i - 1]) for i in range(1, len(ys)) if ys[i] - ys[i - 1] >= 1.0], key=lambda d: -d[1])[:3]
    return hold30, drops, spikes


def main():
    name = sys.argv[1]
    last = int(sys.argv[sys.argv.index("--last") + 1]) if "--last" in sys.argv else 5
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "research/channel"
    if not any("yt-analytics" in s for s in yt.scopes()):
        sys.exit("Refresh token lacks yt-analytics.readonly (docs/02 step 8).")
    ch = yt.get("channels", part="contentDetails", mine="true")["items"][0]
    ids = [i["contentDetails"]["videoId"] for i in yt.get("playlistItems", part="contentDetails",
           playlistId=ch["contentDetails"]["relatedPlaylists"]["uploads"], maxResults=50).get("items", [])]
    vids = yt.get("videos", part="snippet,status,contentDetails,statistics", id=",".join(ids))["items"] if ids else []
    vids = [v for v in vids if v["status"]["privacyStatus"] == "public" and dur_s(v["contentDetails"]["duration"]) > 60][:last]
    plans = local_plans()
    today = date.today().isoformat()
    results, kind_loss, skipped = [], {}, []
    for v in vids:
        vid, length = v["id"], dur_s(v["contentDetails"]["duration"])
        start = v["snippet"]["publishedAt"][:10]
        base = dict(startDate=start, endDate=today, filters=f"video=={vid}")
        tot = yt.report(metrics="views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,shares,comments", **base)
        if not tot or not tot[0].get("views"):
            skipped.append(f"{vid} {v['snippet']['title']} (no analytics yet)")
            continue
        m = tot[0]
        ctr_rows = yt.report(metrics="videoThumbnailImpressions,videoThumbnailImpressionsClickRate", **base)
        curve_rows = yt.report(dimensions="elapsedVideoTimeRatio", metrics="audienceWatchRatio,relativeRetentionPerformance", **base)
        traffic = yt.report(dimensions="insightTrafficSourceType", metrics="views", sort="-views", **base)
        curve = [(r["elapsedVideoTimeRatio"], r["audienceWatchRatio"]) for r in curve_rows]
        hold30, drops, spikes = analyse_curve(curve, length)
        plan = plans.get(vid, (None, None))[1]
        def where(t):
            s = shot_at(plan, t) if plan else None
            return f"{int(t) // 60}:{int(t) % 60:02d}" + (f" {s['id']} {s['kind']} ({s['shows'][:50]})" if s else "")
        for t, d in drops:
            s = shot_at(plan, t) if plan else None
            if s:
                kind_loss.setdefault(s["kind"], []).append(d)
        rel = statistics.mean(r["relativeRetentionPerformance"] for r in curve_rows) if curve_rows else None
        results.append({
            "id": vid, "title": v["snippet"]["title"], "published": start, "length_s": length,
            "views": m["views"], "avg_view_pct": round(m["averageViewPercentage"], 1), "avg_view_s": m["averageViewDuration"],
            "ctr": round(ctr_rows[0]["videoThumbnailImpressionsClickRate"], 2) if ctr_rows else None,
            "impressions": ctr_rows[0]["videoThumbnailImpressions"] if ctr_rows else None,
            "hold30": round(hold30, 1) if hold30 is not None else None, "relative_retention": round(rel, 2) if rel else None,
            "subs_per_1k": round(1000 * m["subscribersGained"] / max(1, m["views"]), 2),
            "traffic": {r["insightTrafficSourceType"]: r["views"] for r in traffic[:5]},
            "drops": [{"at": where(t), "lost_pct": round(d, 1)} for t, d in drops],
            "spikes": [{"at": where(t), "gain_pct": round(d, 1)} for t, d in spikes],
        })

    lessons = []
    def lesson(area, finding, action):
        lessons.append({"id": f"L{len(lessons) + 1}", "area": area, "finding": finding, "action": action})
    if results:
        mean = lambda k: statistics.mean([r[k] for r in results if r.get(k) is not None] or [0])
        if any(r["ctr"] is not None for r in results) and mean("ctr") < T["ctr"]:
            lesson("packaging", f"CTR {mean('ctr'):.1f}% < {T['ctr']}%", "New thumbnail concept and title formula; test 3 titles with Test & Compare.")
        if mean("hold30") < T["hold30"]:
            lesson("hook", f"30-s hold {mean('hold30'):.0f}% < {T['hold30']}%", "Outcome in the first 5 s, no context before 0:20, >= 10 shots in the first 30 s.")
        if mean("avg_view_pct") < T["avg_pct"]:
            lesson("pacing", f"average view {mean('avg_view_pct'):.0f}% < {T['avg_pct']}%", "Cut the weakest beat; re-hook every 90 s; shorter chapter cards.")
        if mean("subs_per_1k") < T["subs_per_1k"]:
            lesson("conversion", f"{mean('subs_per_1k'):.1f} subs per 1k views < {T['subs_per_1k']}", "Mid-video promise of the next topic; end screen to the best performer.")
        for kind, ds in sorted(kind_loss.items(), key=lambda kv: -sum(kv[1])):
            if len(ds) >= 2:
                lesson("edit", f"'{kind}' shots sit under {len(ds)} of the steepest drops (-{sum(ds):.0f} pts)", f"Shorter '{kind}' shots, or replace them with another kind at those beats.")
        best = max(results, key=lambda r: r["avg_view_pct"])
        if best.get("spikes"):
            lesson("keep", f"rewatch spike in '{best['title'][:40]}' at {best['spikes'][0]['at']}", "Repeat that kind of moment in the next video.")
        src = {}
        for r in results:
            for k, n in r["traffic"].items():
                src[k] = src.get(k, 0) + n
        if src and max(src, key=src.get) == "YT_SEARCH":
            lesson("seo", "search is the main traffic source", "Keep search-led titles; add the exact search phrase in the first line of the description.")

    rec = {"date": today, "videos": results, "skipped": skipped, "targets": T, "lessons": lessons}
    out.mkdir(parents=True, exist_ok=True)
    (out / "learn.json").write_text(json.dumps(rec, indent=1))
    md = [f"# What the last {last} videos teach ({today})", "",
          "Targets: CTR >= 4%, 30-s hold >= 70%, average view >= 40%, >= 3 subs per 1,000 views.", ""]
    if results:
        md += ["| Video | Views | CTR | 30-s hold | Avg view | Subs/1k | Top traffic |", "|---|---|---|---|---|---|---|"]
        md += [f"| {r['title'][:45]} | {r['views']:,} | {r['ctr'] if r['ctr'] is not None else '-'}% | {r['hold30']}% | {r['avg_view_pct']}% | {r['subs_per_1k']} | {next(iter(r['traffic']), '-')} |" for r in results]
        for r in results:
            md += ["", f"## {r['title']}", "Drops: " + ("; ".join(f"{d['at']} -{d['lost_pct']}" for d in r["drops"]) or "none"),
                   "Rewatch spikes: " + ("; ".join(f"{s['at']} +{s['gain_pct']}" for s in r["spikes"]) or "none")]
    else:
        md += ["No public video with analytics yet. Lessons start after the first public upload (48 h of data)."]
    if skipped:
        md += ["", "Skipped: " + "; ".join(skipped)]
    md += ["", "## Lessons for the next video (answer each in videos/<channel>/<id>/lessons.md)", ""]
    md += [f"- **{l['id']} {l['area']}**: {l['finding']}. {l['action']}" for l in lessons] or ["- none yet"]
    (out / "learn.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
