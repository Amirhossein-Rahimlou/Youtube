"""Pick the songs for one video so that no two videos sound alike (docs/10 section 5b, gate G11).

Usage:
  python3 pipeline/audio/music.py pick <videoDir> [--force]   # writes <videoDir>/music.json (kept if it exists)

shots.json "music" cues name a mood (tension, pulse, rise, dark, warm, resolve) or force a song with "song": "<id>".
For each cue the picker takes a song of that mood from pipeline/audio/library.lock.json and prefers, in order:
  1. for the opening cue, a song that has never opened any video (every channel);
  2. a song the previous video of the same channel did not use;
  3. a song no other video used;
  4. a song not already used in this video.
Ties break on a hash of the video name, so the choice is stable and differs between videos.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from library import BANNED, LEGACY, LOCK, song_id  # noqa: E402


def songs():
    return json.loads(LOCK.read_text())["music"]


def video_songs(vdir):
    """[(mood, song id)] in cue order: music.json if present, else the legacy one-song-per-mood table."""
    mj = vdir / "music.json"
    if mj.exists():
        return [(c["mood"], c["song"]) for c in json.loads(mj.read_text())["cues"]]
    sj = vdir / "shots.json"
    if not sj.exists():
        return []
    cues = json.loads(sj.read_text()).get("music", [])
    return [(c["track"], song_id(LEGACY.get(c["track"], c["track"]))) for c in cues]


def num(vdir):
    m = re.match(r"(\d+)", vdir.name)
    return int(m.group(1)) if m else 0


def others(vdir):
    """Every other video in the repo (all channels), and the previous video of the same channel (or None)."""
    vdir = vdir.resolve()
    allv = [d for d in (ROOT / "videos").glob("*/*") if d.is_dir() and (d / "shots.json").exists() and d.resolve() != vdir]
    same = sorted([d for d in allv if d.parent.resolve() == vdir.parent and num(d) < num(vdir)], key=num)
    return allv, (same[-1] if same else None)


def pick(vdir, force=False):
    out = vdir / "music.json"
    edit = json.loads((vdir / "shots.json").read_text())
    cues = edit.get("music", [])
    lib = songs()
    if out.exists() and not force:
        old = json.loads(out.read_text())["cues"]
        if all(o["song"] in lib for o in old) and [c["mood"] for c in old] == [c["track"] for c in cues] and all(c.get("song") in (None, o["song"]) for c, o in zip(cues, old)):
            print(f"{out} kept ({len(old)} cues)")
            return old
    allv, prev = others(vdir)
    openers = {video_songs(d)[0][1] for d in allv if video_songs(d)}
    in_prev = {s for _, s in video_songs(prev)} if prev else set()
    in_any = {s for d in allv for _, s in video_songs(d)}
    chosen = []
    for i, c in enumerate(cues):
        mood = c["track"]
        if c.get("song"):
            sid = c["song"]
        else:
            pool = [k for k, v in lib.items() if mood in v.get("moods", []) and v["title"] not in BANNED]
            if not pool:
                raise SystemExit(f"no song for mood {mood} in {LOCK}; run the Sound library workflow")

            def score(k):
                s = 0
                if i == 0 and k in openers:
                    s += 100
                if k in in_prev:
                    s += 20
                if k in in_any:
                    s += 5
                s += 8 * sum(1 for x in chosen if x["song"] == k)
                tie = int(hashlib.sha1(f"{vdir.name}:{i}:{k}".encode()).hexdigest()[:6], 16) / 0xFFFFFF
                return s + tie
            sid = min(pool, key=score)
        chosen.append({"at": c.get("at", ""), "mood": mood, "song": sid, "title": lib.get(sid, {}).get("title", sid)})
    out.write_text(json.dumps({"previous": prev.name if prev else None, "cues": chosen}, indent=1) + "\n")
    for c in chosen:
        print(f"{c['mood']:8} {c['title']}  @ {c['at'][:40]!r}")
    return chosen


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "pick":
        raise SystemExit(__doc__)
    pick(Path(sys.argv[2]), "--force" in sys.argv)


def norm(w):
    return re.sub(r"[^a-z0-9$%.']", "", w.lower().replace("\u2019", "'")).rstrip(".")


def cue_times(vdir):
    """Start time of each music cue, found the way prepare_film.mjs anchors them (forward search in timeline.json)."""
    tl = vdir / "build/timeline.json"
    if not tl.exists():
        return []
    words = [w for s in json.loads(tl.read_text())["sections"] for w in s.get("words", [])]
    nw = [norm(w["w"]) for w in words]
    cur, out = 0, []
    for c in json.loads((vdir / "shots.json").read_text()).get("music", []):
        at = c.get("at", "")
        if isinstance(at, (int, float)):
            out.append(float(at))
            continue
        m = re.match(r"^(.*?)([+-]\d+(?:\.\d+)?)?$", str(at))
        phrase, off = m.group(1).strip(), float(m.group(2) or 0)
        if not phrase:
            out.append(off)
            continue
        need = [norm(x) for x in phrase.split()]
        for k in range(cur, len(nw) - len(need) + 1):
            if nw[k:k + len(need)] == need:
                cur = k
                out.append(max(0.0, words[k]["s"] - 0.08 + off))
                break
        else:
            out.append(None)
    return out
