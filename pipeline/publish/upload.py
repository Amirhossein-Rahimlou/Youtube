"""Upload a reviewed candidate to YouTube (private by default), with thumbnail and captions.

Usage: python3 pipeline/publish/upload.py <videoDir> <video.mp4> [--thumb thumb.png] [--srt captions.srt]
                                          [--privacy private|unlisted|public] [--render <release tag>]
Refuses to run unless the final gate passed (review/visual.json all pass, every axis >= 8) and the upload gates
U1-U22 passed (docs/21, metadata.py). --publish-at auto schedules the release at the channel's next slot.
Public needs a commercial narration licence in build/timeline.json (gate G4d). Writes <videoDir>/published.json.
"""
import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import metadata  # noqa: E402
import timing  # noqa: E402
import yt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


# YouTube wants multiples of 256 KB. At the home link's 0.2 Mbit/s an 8 MB chunk takes over 5 minutes and the write
# timed out on every try (002, 2026-11-20). Start at 2 MB, halve after a failure (floor 256 KB), grow back slowly.
CHUNK_MIN, CHUNK_START, CHUNK_MAX = 256 * 1024, 8 * 256 * 1024, 16 * 256 * 1024


def put_chunk(url, data, rng):
    """PUT one chunk with http.client (urllib treats YouTube's 308 'Resume Incomplete' as a redirect)."""
    u = urllib.parse.urlparse(url)
    c = http.client.HTTPSConnection(u.netloc, timeout=600)
    c.request("PUT", u.path + "?" + u.query, body=data,
              headers={"Authorization": f"Bearer {yt.token()}", "Content-Range": rng, "Content-Length": str(len(data))})
    r = c.getresponse()
    body = r.read()
    return r.status, dict(r.getheaders()), body


def resumable_upload(mp4, meta):
    parts = ",".join(k for k in ("snippet", "status", "recordingDetails", "localizations") if k in meta)
    """Chunked resumable upload. The session URL is saved next to the file, so a run that times out on a slow
    home connection continues from the last byte YouTube confirmed instead of starting again."""
    size = os.path.getsize(mp4)
    sess_file = Path(mp4 + ".session.json")
    url, start = None, 0
    if sess_file.exists():
        sess = json.loads(sess_file.read_text())
        if sess.get("size") == size and time.time() - sess.get("created", 0) < 5 * 86400:
            st, h, body = put_chunk(sess["url"], b"", f"bytes */{size}")
            if st in (200, 201):
                sess_file.unlink()
                return json.loads(body)
            if st == 308:
                url = sess["url"]
                start = int(h.get("Range", h.get("range", "bytes=0--1")).split("-")[-1]) + 1
                print(f"resuming upload at {start / 1e6:.0f} of {size / 1e6:.0f} MB")
    if not url:
        _, h = yt.call("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=" + parts + "&notifySubscribers=true",
                       body=meta, headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
        url = h["Location"]
        sess_file.write_text(json.dumps({"url": url, "size": size, "created": time.time()}))
    t0, sent0 = time.time(), start
    chunk, fails = CHUNK_START, 0
    with open(mp4, "rb") as f:
        while True:
            f.seek(start)
            data = f.read(chunk)
            end = start + len(data) - 1
            try:
                st, h, body = put_chunk(url, data, f"bytes {start}-{end}/{size}")
            except (OSError, http.client.HTTPException) as e:
                fails += 1
                chunk = max(CHUNK_MIN, chunk // 2)
                print(f"  chunk at {start / 1e6:.1f} MB failed ({e}); try {fails}, next chunk {chunk // 1024} KB", flush=True)
                if fails >= 40:
                    sys.exit("upload interrupted; run the workflow again to resume")
                time.sleep(min(120, 10 * fails))
                # Part of the failed chunk may have landed: ask YouTube where to continue.
                try:
                    st, h, body = put_chunk(url, b"", f"bytes */{size}")
                    if st in (200, 201):
                        sess_file.unlink(missing_ok=True)
                        return json.loads(body)
                    if st == 308:
                        rg = h.get("Range", h.get("range"))
                        start = int(rg.split("-")[-1]) + 1 if rg else 0
                except (OSError, http.client.HTTPException):
                    pass
                continue
            if st in (200, 201):
                sess_file.unlink(missing_ok=True)
                return json.loads(body)
            if st != 308:
                sys.exit(f"upload failed: {st} {body[:300]}")
            fails = max(0, fails - 1)
            chunk = min(CHUNK_MAX, chunk * 2) if fails == 0 else chunk
            rg = h.get("Range", h.get("range"))
            start = int(rg.split("-")[-1]) + 1 if rg else 0
            mbps = (start - sent0) * 8 / 1e6 / max(1, time.time() - t0)
            left = (size - start) * 8 / 1e6 / max(mbps, 0.01) / 60
            print(f"  {start / 1e6:.1f}/{size / 1e6:.0f} MB, {mbps:.2f} Mbit/s, about {left:.0f} min left", flush=True)


def add_to_playlist(vid, title):
    """Every video goes into one channel playlist (docs/21 section 5): binge path, playlist search ranking."""
    page, pl = "", None
    while pl is None:
        res = yt.get("playlists", part="snippet", mine="true", maxResults=50, **({"pageToken": page} if page else {}))
        pl = next((p["id"] for p in res.get("items", []) if p["snippet"]["title"] == title), None)
        page = res.get("nextPageToken")
        if not page:
            break
    if not pl:
        return f"playlist '{title}' not found: run the Channel setup workflow, then add the video by hand"
    r, _ = yt.call("POST", f"{yt.DATA}/playlistItems?part=snippet", ok404=True,
                   body={"snippet": {"playlistId": pl, "resourceId": {"kind": "youtube#video", "videoId": vid}}})
    return f"added to playlist '{title}'" if "error" not in r else f"playlist add failed ({r['error']})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_dir"), ap.add_argument("mp4")
    ap.add_argument("--thumb"), ap.add_argument("--srt"), ap.add_argument("--render", default="")
    ap.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    ap.add_argument("--publish-at", default="", help="'auto' = next channel slot (seo.yaml upload.slots_utc), or an ISO time in UTC")
    ap.add_argument("--min-hours", type=float, default=20, help="with --publish-at auto: earliest slot this many hours away")
    a = ap.parse_args()
    vdir = Path(a.video_dir)
    # One Google account per channel (docs/15 2b): the token must belong to this video's channel, so a missing
    # per-channel secret can never upload a Minute Zero video to Priced In.
    chan = metadata.channel_of(vdir)
    short = vdir.resolve().parent.name == "shorts"
    cy = (ROOT / "channels" / chan / "channel.yaml").read_text()
    want = (re.search(r'^channel_id:\s*"?([A-Za-z0-9_-]*)', cy, re.M) or [None, ""])[1]
    mine = [c["id"] for c in yt.get("channels", part="id", mine="true").get("items", [])]
    if not want or want not in mine:
        sys.exit(f"Wrong YouTube account: channels/{chan}/channel.yaml channel_id={want or '(empty)'}, "
                 f"token belongs to {mine}. Check the YOUTUBE_*_{chan.upper()} secrets.")
    r = subprocess.run([sys.executable, str(ROOT / "pipeline/review" / ("short_gates.py" if short else "gates.py")), "final", str(vdir)])
    if r.returncode:
        sys.exit("Final gate failed: fix the review before uploading.")
    tl = json.loads((vdir / "build/timeline.json").read_text())
    if (a.privacy == "public" or a.publish_at) and tl.get("voice_license") != "commercial":
        sys.exit("G4d: this narration is not licensed for commercial use. Upload private, or voice it again with Kokoro.")
    # Upload gates U1-U22 (docs/21): title, description, tags, settings, files. The metadata sent is the one checked.
    if short:  # Short gates SU1-SU12 (docs/22): title, hashtags, link to the long video, cadence
        sys.path.insert(0, str(ROOT / "pipeline/review"))
        import short_gates  # noqa: E402
        R, meta, pub, up = short_gates.publish_gates(vdir, a.srt)
        up["default_playlist"] = up.get("playlist")
    else:
        R, meta, pub, up = metadata.check(vdir, a.thumb, a.srt, a.mp4)
    R.write(vdir)
    if not R.passed:
        sys.exit("Upload gates failed (build/review/upload.md): fix the metadata before uploading.")
    meta["status"]["privacyStatus"] = a.privacy
    if a.publish_at:
        # Scheduled release: YouTube needs privacy private plus publishAt; it goes public by itself at that time.
        if a.publish_at == "auto" and "slots_et" in up:
            # Long videos: release timing gate U23 (timing.py); the upload itself counts as finished now.
            when, _ = timing.best_slot(vdir, up, datetime.now(timezone.utc) + timedelta(hours=a.min_hours),
                                       {"uploaded_at": datetime.now(timezone.utc).isoformat()})
            if when is None:
                sys.exit("U23: no channel slot in the next 6 weeks passes the timing checks")
        elif a.publish_at == "auto":
            when = metadata.next_slot(up["slots_utc"], datetime.now(timezone.utc) + timedelta(hours=a.min_hours))
        else:
            when = datetime.fromisoformat(a.publish_at.replace("Z", "+00:00"))
        if when - datetime.now(timezone.utc) < timedelta(hours=2):
            sys.exit("publishAt must be >= 2 h away: HD processing and the copyright check need the time (docs/21 section 6).")
        meta["status"].update(privacyStatus="private", publishAt=when.strftime("%Y-%m-%dT%H:%M:%SZ"))
        print(f"scheduled for {meta['status']['publishAt']} (UTC)")
    res = resumable_upload(a.mp4, meta)
    vid = res["id"]
    print(f"Uploaded https://youtu.be/{vid} ({a.privacy})")
    notes = []
    if a.thumb:
        t, _ = yt.call("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                       raw=Path(a.thumb).read_bytes(), ok404=True,
                       headers={"Content-Type": "image/jpeg" if a.thumb.lower().endswith((".jpg", ".jpeg")) else "image/png"})
        notes.append("thumbnail set" if "error" not in t else f"thumbnail failed ({t['error']}): verify the channel phone number (docs/03 step 7)")
    if a.srt:
        boundary = "pricedin-srt"
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
                + json.dumps({"snippet": {"videoId": vid, "language": "en", "name": "English", "isDraft": False}})
                + f"\r\n--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n").encode() \
            + Path(a.srt).read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        c, _ = yt.call("POST", "https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet",
                       raw=body, headers={"Content-Type": f"multipart/related; boundary={boundary}"}, ok404=True)
        notes.append("captions uploaded" if "error" not in c else f"captions failed ({c['error']})")
    pl_title = pub.get("playlist") or up.get("default_playlist")
    manual = ("related_video", "checks_clear", "pinned_comment") if short else ("checks_clear", "end_screen", "cards", "test_compare", "pinned_comment")
    if pl_title:
        notes.append(add_to_playlist(vid, pl_title))
    rec = {"video_id": vid, "url": f"https://youtu.be/{vid}", "privacy": a.privacy, "render": a.render,
           "title": pub["title"], "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "notes": notes,
           "publish_at": meta["status"].get("publishAt", ""), "playlist": pl_title or "",
           "format": "short" if short else "long", "manual": {k: False for k in manual}}
    (vdir / "published.json").write_text(json.dumps(rec, indent=1) + "\n")
    print("\n".join(notes))


if __name__ == "__main__":
    main()
