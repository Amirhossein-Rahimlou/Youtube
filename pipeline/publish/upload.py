"""Upload a reviewed candidate to YouTube (private by default), with thumbnail and captions.

Usage: python3 pipeline/publish/upload.py <videoDir> <video.mp4> [--thumb thumb.png] [--srt captions.srt]
                                          [--privacy private|unlisted|public] [--render <release tag>]
Refuses to run unless the final gate passed (review/visual.json all pass, every axis >= 8).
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
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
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
        _, h = yt.call("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_dir"), ap.add_argument("mp4")
    ap.add_argument("--thumb"), ap.add_argument("--srt"), ap.add_argument("--render", default="")
    ap.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    a = ap.parse_args()
    vdir = Path(a.video_dir)
    # One Google account per channel (docs/15 2b): the token must belong to this video's channel, so a missing
    # per-channel secret can never upload a Minute Zero video to Priced In.
    cy = (ROOT / "channels" / vdir.parent.name / "channel.yaml").read_text()
    want = (re.search(r'^channel_id:\s*"?([A-Za-z0-9_-]*)', cy, re.M) or [None, ""])[1]
    mine = [c["id"] for c in yt.get("channels", part="id", mine="true").get("items", [])]
    if not want or want not in mine:
        sys.exit(f"Wrong YouTube account: channels/{vdir.parent.name}/channel.yaml channel_id={want or '(empty)'}, "
                 f"token belongs to {mine}. Check the YOUTUBE_*_{vdir.parent.name.upper()} secrets.")
    r = subprocess.run([sys.executable, str(ROOT / "pipeline/review/gates.py"), "final", str(vdir)])
    if r.returncode:
        sys.exit("Final gate failed: fix the review before uploading.")
    tl = json.loads((vdir / "build/timeline.json").read_text())
    if a.privacy == "public" and tl.get("voice_license") != "commercial":
        sys.exit("G4d: this narration is not licensed for commercial use. Upload private, or voice it again with Kokoro.")
    pub = json.loads((vdir / "publish.json").read_text())
    desc = (vdir / "build/description.txt").read_text()
    meta = {"snippet": {"title": pub["title"][:100], "description": desc[:5000], "tags": pub.get("tags", []),
                        "categoryId": pub.get("category_id", "27"), "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": a.privacy, "selfDeclaredMadeForKids": False, "embeddable": True}}
    res = resumable_upload(a.mp4, meta)
    vid = res["id"]
    print(f"Uploaded https://youtu.be/{vid} ({a.privacy})")
    notes = []
    if a.thumb:
        t, _ = yt.call("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                       raw=Path(a.thumb).read_bytes(), headers={"Content-Type": "image/png"}, ok404=True)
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
    rec = {"video_id": vid, "url": f"https://youtu.be/{vid}", "privacy": a.privacy, "render": a.render,
           "title": pub["title"], "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "notes": notes}
    (vdir / "published.json").write_text(json.dumps(rec, indent=1) + "\n")
    print("\n".join(notes))


if __name__ == "__main__":
    main()
