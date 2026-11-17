"""Upload a reviewed candidate to YouTube (private by default), with thumbnail and captions.

Usage: python3 pipeline/publish/upload.py <videoDir> <video.mp4> [--thumb thumb.png] [--srt captions.srt]
                                          [--privacy private|unlisted|public] [--render <release tag>]
Refuses to run unless the final gate passed (review/visual.json all pass, every axis >= 8).
Public needs voice_license: commercial in the channel config (gate G4d). Writes <videoDir>/published.json.
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
import yt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video_dir"), ap.add_argument("mp4")
    ap.add_argument("--thumb"), ap.add_argument("--srt"), ap.add_argument("--render", default="")
    ap.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    a = ap.parse_args()
    vdir = Path(a.video_dir)
    r = subprocess.run([sys.executable, str(ROOT / "pipeline/review/gates.py"), "final", str(vdir)])
    if r.returncode:
        sys.exit("Final gate failed: fix the review before uploading.")
    chan = yaml.safe_load((vdir.parents[1].parent / "channels" / vdir.parent.name / "channel.yaml").read_text())
    if a.privacy == "public" and chan.get("voice_license") != "commercial":
        sys.exit("G4d: voice is on a non-commercial ElevenLabs plan. Upload private/unlisted, or upgrade first.")
    pub = json.loads((vdir / "publish.json").read_text())
    desc = (vdir / "build/description.txt").read_text()
    meta = {"snippet": {"title": pub["title"][:100], "description": desc[:5000], "tags": pub.get("tags", []),
                        "categoryId": pub.get("category_id", "27"), "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": a.privacy, "selfDeclaredMadeForKids": False, "embeddable": True}}
    size = os.path.getsize(a.mp4)
    _, h = yt.call("POST", "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                   body=meta, headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    with open(a.mp4, "rb") as f:
        res, _ = yt.call("PUT", h["Location"], raw=f, headers={"Content-Type": "video/mp4", "Content-Length": str(size)})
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
