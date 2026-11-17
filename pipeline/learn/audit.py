"""Channel audit against docs/12-channel-standards.md. Every standard is a tick box.

Usage: python3 pipeline/learn/audit.py <channel> [--out research/channel]
Writes <out>/audit.md and audit.json. Exit code 0 always; failed checks are listed as fixes.
Checks marked "manual" cannot be read through the API and stay on the owner's list until ticked in
channels/<channel>/manual-checks.yaml.
"""
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "publish"))
import yt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def dur_s(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def main():
    name = sys.argv[1]
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "research/channel"
    cfg = yaml.safe_load((ROOT / f"channels/{name}/channel.yaml").read_text())
    seo = yaml.safe_load((ROOT / f"channels/{name}/seo.yaml").read_text())
    manual_f = ROOT / f"channels/{name}/manual-checks.yaml"
    manual = yaml.safe_load(manual_f.read_text()) if manual_f.exists() else {}
    ch = yt.get("channels", part="snippet,brandingSettings,status,statistics,contentDetails", mine="true")["items"][0]
    sn, br, st = ch["snippet"], ch.get("brandingSettings", {}), ch.get("status", {})
    bch, img = br.get("channel", {}), br.get("image", {})
    ids = [i["contentDetails"]["videoId"] for i in yt.get("playlistItems", part="contentDetails",
           playlistId=ch["contentDetails"]["relatedPlaylists"]["uploads"], maxResults=50).get("items", [])]
    vids = yt.get("videos", part="snippet,status,contentDetails,statistics", id=",".join(ids))["items"] if ids else []
    public = [v for v in vids if v["status"]["privacyStatus"] == "public"]
    playlists = yt.get("playlists", part="snippet,contentDetails", mine="true", maxResults=50).get("items", [])
    in_playlist = set()
    for p in playlists:
        for it in yt.get("playlistItems", part="contentDetails", playlistId=p["id"], maxResults=50).get("items", []):
            in_playlist.add(it["contentDetails"]["videoId"])

    rows = []

    def check(cid, text, ok, value="", applies=True):
        rows.append({"id": cid, "check": text, "ok": bool(ok) if applies else None, "value": str(value)})

    desc = bch.get("description") or sn.get("description", "")
    kw = [k.lower() for k in seo.get("keywords", [])[1:6]]
    check("C1", "Name and handle set", sn.get("title") and sn.get("customUrl"), f"{sn.get('title')} {sn.get('customUrl')}")
    check("C2", "Channel description 300-1000 chars, niche keywords in the first 150", 300 <= len(desc) <= 1000 and sum(k in desc[:150].lower() for k in kw) >= 2, f"{len(desc)} chars")
    check("C3", "Channel keywords set (>= 5)", len(re.findall(r'"[^"]+"|\S+', bch.get("keywords", ""))) >= 5, bch.get("keywords", "")[:60])
    check("C4", "Country and default language set", bch.get("country") and (bch.get("defaultLanguage") or sn.get("defaultLanguage")), f"{bch.get('country')} {bch.get('defaultLanguage')}")
    check("C5", "Banner uploaded", img.get("bannerExternalUrl"), "set" if img.get("bannerExternalUrl") else "missing")
    check("C6", "Channel not made for kids", st.get("madeForKids") is False, st.get("madeForKids"))
    check("C7", "Trailer for new visitors", bch.get("unsubscribedTrailer"), bch.get("unsubscribedTrailer", "none"), applies=bool(public))
    check("C8", ">= 3 themed playlists", len(playlists) >= 3, f"{len(playlists)}", applies=len(public) >= 6)
    recent = [v for v in public if datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00")) > datetime.now(timezone.utc) - timedelta(days=28)]
    want = cfg.get("schedule", {}).get("long_per_week", 1) * 4
    check("C9", f"Upload cadence: >= {want} long videos in 28 days", len(recent) >= want, f"{len(recent)}", applies=bool(public))
    for cid, text in [("C10", "Profile picture is the brand mark"), ("C11", "Links: website / socials on the channel"),
                      ("C12", "Watermark (subscribe) set"), ("C13", "Phone verified (custom thumbnails, > 15 min)"),
                      ("C14", "AdSense linked / YPP application (at 1,000 subs + 4,000 h or 10M Shorts views)")]:
        rows.append({"id": cid, "check": text + " (manual)", "ok": bool(manual.get(cid)) , "value": "ticked" if manual.get(cid) else "owner to confirm"})

    for v in vids:
        s, vst, vid = v["snippet"], v["status"], v["id"]
        d = s.get("description", "")
        caps = yt.call("GET", f"{yt.DATA}/captions", params={"part": "snippet", "videoId": vid}, ok404=True)[0]
        pre = f"V[{vid}] "
        words = len(s["title"].split())
        check(pre + "V1", "Custom thumbnail (maxres present)", "maxres" in s.get("thumbnails", {}), "")
        check(pre + "V2", "Title <= 70 chars and <= 10 words", len(s["title"]) <= 70 and words <= 10, f"{len(s['title'])} chars, {words} words")
        check(pre + "V3", "Description has chapters from 0:00 and a sources list", "0:00" in d and "sources" in d.lower(), f"{len(d)} chars")
        check(pre + "V4", "Tags set", s.get("tags"), len(s.get("tags", [])))
        check(pre + "V5", "Captions track uploaded", caps.get("items"), len(caps.get("items", [])))
        check(pre + "V6", "Not made for kids", vst.get("madeForKids") is False, vst.get("madeForKids"))
        check(pre + "V7", "Long-form >= 8:00 (mid-roll ads)", dur_s(v["contentDetails"]["duration"]) >= 480, v["contentDetails"]["duration"])
        check(pre + "V8", "Default language set", s.get("defaultLanguage") or s.get("defaultAudioLanguage"), s.get("defaultAudioLanguage"))
        check(pre + "V9", "In a playlist", vid in in_playlist, "", applies=len(playlists) > 0 and vst["privacyStatus"] == "public")

    fails = [r for r in rows if r["ok"] is False]
    stats = ch.get("statistics", {})
    md = [f"# Channel audit: {sn.get('title')} ({datetime.now(timezone.utc):%Y-%m-%d})", "",
          f"Subscribers {stats.get('subscriberCount')}, views {stats.get('viewCount')}, videos {stats.get('videoCount')} "
          f"({len(public)} public). Standards: docs/12-channel-standards.md", "",
          f"**{sum(1 for r in rows if r['ok'])} / {sum(1 for r in rows if r['ok'] is not None)} ticked, {len(fails)} to fix.**", "",
          "| | Check | Value | Result |", "|---|---|---|---|"]
    md += [f"| {r['id']} | {r['check']} | {r['value']} | {'✅' if r['ok'] else ('—' if r['ok'] is None else '❌')} |" for r in rows]
    out.mkdir(parents=True, exist_ok=True)
    (out / "audit.md").write_text("\n".join(md) + "\n")
    (out / "audit.json").write_text(json.dumps({"date": f"{datetime.now(timezone.utc):%Y-%m-%d}", "checks": rows}, indent=1))
    print("\n".join(md[:6]))
    for r in fails:
        print(f"FIX {r['id']}: {r['check']} ({r['value']})")


if __name__ == "__main__":
    main()
