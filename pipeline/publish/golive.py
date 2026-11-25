"""Release a private upload: final checks, metadata refresh, scheduled (or immediate) release, pinned comment (docs/21).

Usage:
  python pipeline/publish/golive.py <videoDir> [--when auto|now|<ISO UTC>] [--dry-run]
  python pipeline/publish/golive.py <videoDir> --comment      # after the video is public: post the pinned comment

Release needs, in order: owner approval (F-owner) and a commercial narration licence (G4d); YouTube finished HD
processing; the Studio steps marked * in build/upload-checklist.md ticked in published.json `manual`; the upload
gates U1-U22 still pass. Then it re-sends title, description, tags and settings (so a video uploaded before a rule
existed gets the current standard), and sets publishAt to the channel's next slot (`auto`, the default) or
publishes now. YouTube cannot pin a comment through the API: pin it in Studio (checklist step 5).
"""
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import metadata  # noqa: E402
import yt  # noqa: E402
import timing  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = ("checks_clear", "end_screen", "cards", "test_compare")


def pub_next(vdir):
    return json.loads((vdir / "publish.json").read_text()).get("next_video", "")


def post_comment(vdir, rec):
    text = (vdir / "build/pinned-comment.txt").read_text().strip() if (vdir / "build/pinned-comment.txt").exists() else ""
    if not text:
        sys.exit("build/pinned-comment.txt is empty: run describe.py")
    if rec.get("comment_id"):
        sys.exit(f"comment already posted ({rec['comment_id']})")
    v = yt.get("videos", part="snippet,status", id=rec["video_id"])["items"][0]
    if v["status"]["privacyStatus"] != "public":
        sys.exit("the video is not public yet: run --comment after the release time")
    r, _ = yt.call("POST", f"{yt.DATA}/commentThreads?part=snippet", ok404=True, body={"snippet": {
        "channelId": v["snippet"]["channelId"], "videoId": rec["video_id"],
        "topLevelComment": {"snippet": {"textOriginal": text}}}})
    if "error" in r:
        sys.exit(f"comment failed ({r['error']}): the token needs the youtube.force-ssl scope (docs/02 step 8)")
    rec["comment_id"] = r["id"]
    print(f"comment posted: {r['id']}. Pin it in Studio > Comments (three dots > Pin).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vdir"), ap.add_argument("--when", default="auto"), ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--comment", action="store_true")
    a = ap.parse_args()
    vdir = Path(a.vdir)
    pp = vdir / "published.json"
    rec = json.loads(pp.read_text())
    if a.comment:
        post_comment(vdir, rec)
        pp.write_text(json.dumps(rec, indent=1) + "\n")
        return

    problems = []
    r = subprocess.run([sys.executable, str(ROOT / "pipeline/review/gates.py"), "final", str(vdir)], capture_output=True)
    if r.returncode:
        problems.append("final gate (F-owner and review) not passed: build/review/final.md")
    tl = json.loads((vdir / "build/timeline.json").read_text())
    if tl.get("voice_license") != "commercial":
        problems.append("G4d: narration not licensed for commercial use")
    v = yt.get("videos", part="status,processingDetails,contentDetails,snippet", id=rec["video_id"])["items"]
    if not v:
        sys.exit(f"video {rec['video_id']} not found on this account")
    v = v[0]
    if v["status"].get("uploadStatus") != "processed" or v.get("processingDetails", {}).get("processingStatus") not in (None, "succeeded"):
        problems.append(f"YouTube still processing ({v['status'].get('uploadStatus')})")
    if v["contentDetails"].get("definition") != "hd":
        problems.append("HD version not ready yet: wait, then run again")
    nv = re.search(r"(?:youtu\.be/|v=)([A-Za-z0-9_-]{11})", pub_next(vdir))
    if nv:
        it = yt.get("videos", part="status", id=nv[1]).get("items", [])
        if not it or it[0]["status"]["privacyStatus"] != "public":
            problems.append(f"publish.json next_video {nv[1]} is not public: viewers would hit a dead link")
    man = rec.get("manual", {})
    # Test & Compare is locked on new channels ("You need more history to access this feature"): record that as
    # "unavailable" (with the date seen) instead of ticking a step that was never done.
    ok = lambda k: man.get(k) is True or (k == "test_compare" and str(man.get(k, "")).startswith("unavailable"))
    problems += [f"Studio step not ticked: published.json manual.{k} (build/upload-checklist.md)" for k in REQUIRED if not ok(k)]
    R, meta, pub, up = metadata.check(vdir)
    R.write(vdir)
    if not R.passed:
        problems.append("upload gates failed: build/review/upload.md")

    now = datetime.now(timezone.utc)
    if a.when == "now":
        meta["status"]["privacyStatus"] = "public"
    else:
        # Release timing gate U23 (pipeline/publish/timing.py): auto = first channel slot (ET) that passes every check.
        if a.when == "auto":
            when, skipped = timing.best_slot(vdir, up, now, rec)
            for line in skipped:
                print("  " + line)
            if when is None:
                problems.append("U23 no channel slot in the next 6 weeks passes the timing checks")
                when = now + timedelta(days=1)
        else:
            when = datetime.fromisoformat(a.when.replace("Z", "+00:00"))
            problems += timing.problems_for(when, vdir, up, now, rec, explicit=True)
        print(f"release time: {timing.et_label(when)} ({when:%Y-%m-%d %H:%M} UTC)")
        meta["status"].update(privacyStatus="private", publishAt=when.strftime("%Y-%m-%dT%H:%M:%SZ"))
    print(json.dumps({"release": meta["status"].get("publishAt", "now"), "problems": problems}, indent=1))
    if problems:
        sys.exit("Not released. Fix the items above and run again.")
    if a.dry_run:
        return
    body = {"id": rec["video_id"], "snippet": meta["snippet"], "status": meta["status"]}
    parts = "snippet,status" + (",localizations" if "localizations" in meta else "")
    if "localizations" in meta:
        body["localizations"] = meta["localizations"]
    res, _ = yt.call("PUT", f"{yt.DATA}/videos?part={parts}", body=body)
    rec.update(privacy=res["status"]["privacyStatus"], publish_at=res["status"].get("publishAt", ""), title=res["snippet"]["title"],
               released_at=now.isoformat(timespec="seconds"))
    pp.write_text(json.dumps(rec, indent=1) + "\n")
    print(f"released: {rec['url']} {'public now' if a.when == 'now' else 'scheduled ' + rec['publish_at']}")


if __name__ == "__main__":
    main()
