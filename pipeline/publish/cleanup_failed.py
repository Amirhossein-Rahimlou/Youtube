"""Delete the empty video entries that interrupted uploads leave in YouTube Studio.

Usage: python pipeline/publish/cleanup_failed.py <videoDir> [--delete]
Lists the channel's uploads with the same title as publish.json. A video is removed only when it is not the
video recorded in published.json and YouTube never received its file (uploadStatus is not "processed").
Without --delete it only prints what it would remove.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import yt  # noqa: E402


def main():
    vdir = Path(sys.argv[1])
    delete = "--delete" in sys.argv
    title = json.loads((vdir / "publish.json").read_text())["title"]
    keep = json.loads((vdir / "published.json").read_text())["video_id"]
    ch = yt.get("channels", part="contentDetails", mine="true")["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    items = yt.get("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50).get("items", [])
    ids = [i["contentDetails"]["videoId"] for i in items]
    vids = yt.get("videos", part="snippet,status,processingDetails", id=",".join(ids)).get("items", []) if ids else []
    for v in vids:
        st = v["status"].get("uploadStatus")
        same = v["snippet"]["title"] == title
        print(f"{v['id']}  {st:10}  {v['snippet']['title'][:60]}{'  (keep: published.json)' if v['id'] == keep else ''}")
        if same and v["id"] != keep and st != "processed":
            if delete:
                r, _ = yt.call("DELETE", f"{yt.DATA}/videos", params={"id": v["id"]}, ok404=True)
                print(f"  deleted {v['id']}" if "error" not in r else f"  delete failed: {r}")
            else:
                print(f"  would delete {v['id']} (empty upload)")


if __name__ == "__main__":
    main()
