"""Set the gated thumbnail on a video that is already uploaded (docs/13).

Usage: python pipeline/publish/set_thumb.py <videoDir> <thumbs dir with thumb-<id>.png> [--id <variant>]
Uses the picked variant from build/review/thumbs.json unless --id is given; the variant must have passed the
thumbnail gate. Records the change in published.json ("thumbnail" and "thumbnail_history").
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import yt  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vdir"), ap.add_argument("tdir"), ap.add_argument("--id", default="")
    a = ap.parse_args()
    vdir = Path(a.vdir)
    gate = json.loads((vdir / "build/review/thumbs.json").read_text())
    vid_id = a.id or gate["pick"]
    v = next((x for x in gate["variants"] if x["id"] == vid_id), None)
    if not v or not v["pass"]:
        sys.exit(f"thumbnail {vid_id} did not pass the thumbnail gate (build/review/thumbs.md)")
    pub_path = vdir / "published.json"
    pub = json.loads(pub_path.read_text())
    png = Path(a.tdir) / f"thumb-{vid_id}.png"
    r, _ = yt.call("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={pub['video_id']}",
                   raw=png.read_bytes(), headers={"Content-Type": "image/png"}, ok404=True)
    if "error" in r:
        sys.exit(f"thumbnail failed: {r['error']}")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pub.setdefault("thumbnail_history", []).append({"id": vid_id, "set": now})
    pub["thumbnail"] = vid_id
    pub_path.write_text(json.dumps(pub, indent=1))
    print(f"thumbnail {vid_id} set on {pub['url']}")


if __name__ == "__main__":
    main()
