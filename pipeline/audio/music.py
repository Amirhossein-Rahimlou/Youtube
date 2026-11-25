"""Score one video: pick a song per music cue that fits the story beat, and where in the song to start
(docs/10 sections 5b and 5d, gates G11 and G14).

Usage:
  python3 pipeline/audio/music.py pick <videoDir> [--force]   # writes <videoDir>/music.json (kept if it exists)

shots.json "music" cues name a mood (tension, pulse, rise, dark, warm, resolve) for colour, and may name a story
"role" (hook, bed, build, peak, outro; library.ROLES). Without a role the picker derives it: the first cue is the
hook, the last the outro, the one or two cues holding the most reveals are peaks, the cue before a peak builds, and
everything else is bed (explanation). A role only takes songs inside its energy window, so explanation never sits on
an epic track. A cue can force a song with "song": "<id>".
For each cue the picker prefers, in order:
  1. for the opening cue, a song that has never opened any video (every channel);
  2. a song the previous video of the same channel did not use;
  3. a song no other video used;
  4. a song not already used in this video.
Ties break on a hash of the video name, so the choice is stable and differs between videos.
With a measured song profile (library.py analyze) it also picks the start offset: bed starts at the calmest stretch,
build on a rising stretch, a peak lines the loudest moment of the song up with the reveal, and the outro is
back-timed so the song really ends when the video ends.
"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from library import BANNED, LEGACY, LOCK, MAX_ENERGY, ROLES, TARGET_LUFS, energy_of, roles_of, song_id  # noqa: E402

END_HOLD = 18  # seconds of end card after the narration (prepare_film.mjs)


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


def words_of(vdir):
    tl = vdir / "build/timeline.json"
    if not tl.exists():
        return [], 0.0
    t = json.loads(tl.read_text())
    return [w for s in t["sections"] for w in s.get("words", [])], float(t.get("duration", 0))


def anchor_all(words, ats, first_zero=False):
    """Times of "words here[+-sec]" anchors, searched forward like prepare_film.mjs. None when not found."""
    nw = [norm(w["w"]) for w in words]
    cur, out = 0, []
    for i, at in enumerate(ats):
        if isinstance(at, (int, float)):
            out.append(float(at))
            continue
        if first_zero and i == 0 and not at:
            out.append(0.0)
            continue
        m = re.match(r"^(.*?)([+-]\d+(?:\.\d+)?)?$", str(at or ""))
        phrase, off = m.group(1).strip(), float(m.group(2) or 0)
        if not phrase:
            out.append(off)
            continue
        need = [norm(x) for x in phrase.split()]
        for k in range(cur, len(nw) - len(need) + 1):
            if nw[k:k + len(need)] == need:
                cur = k
                lead = min(0.08, max(0.0, words[k]["s"] - words[k - 1]["e"])) if k else 0.08  # never back into the previous word
                out.append(max(0.0, words[k]["s"] - lead + off))
                break
        else:
            out.append(None)
    return out


def spans(vdir, edit):
    """[(from, to)] of every music cue (seconds), the reveal times, and the video length; empty without a timeline."""
    words, narr = words_of(vdir)
    if not words:
        return [], [], 0.0
    starts = anchor_all(words, [c.get("at", "") for c in edit.get("music", [])])
    total = narr + (edit.get("end_hold", 0.3) if edit.get("format") == "short" else END_HOLD)  # a Short has no end card (docs/22)
    sp = []
    for i, a in enumerate(starts):
        nxt = next((x for x in starts[i + 1:] if x is not None), total)
        sp.append((a if a is not None else 0.0, nxt))
    shots = edit.get("shots", [])
    st = anchor_all(words, [s.get("at") for s in shots], first_zero=True)
    reveals = [t for s, t in zip(shots, st) if s.get("reveal") and t is not None]
    return sp, reveals, total


def roles_for(cues, sp, reveals):
    """Story role per cue: explicit "role" wins; else hook / bed / build / peak / outro from the reveals."""
    n = len(cues)
    roles = ["bed"] * n
    if n:
        roles[0] = "hook"
    if n > 1:
        roles[-1] = "outro"
    if sp and n > 2:
        count = [sum(a <= r < b for r in reveals) for a, b in sp]
        mid = [i for i in range(1, n - 1) if count[i] > 0]
        # The climax: the cue with the most reveals (later wins a tie); a second peak only in a long video with a
        # second strong cluster, never next to the first.
        mid.sort(key=lambda i: (count[i], i), reverse=True)
        peaks = mid[:1]
        if sp[-1][1] > 8 * 60:
            peaks += [i for i in mid[1:] if count[i] >= 2 and abs(i - peaks[0]) > 1][:1]
        for i in peaks:
            roles[i] = "peak"
            if i - 1 >= 1 and roles[i - 1] == "bed":
                roles[i - 1] = "build"
    for i, c in enumerate(cues):
        if c.get("role") in ROLES:
            roles[i] = c["role"]
    return roles


def power_mean(xs):
    return 10 * math.log10(sum(10 ** (x / 10) for x in xs) / len(xs)) if xs else 0.0


def place(song, role, span, reveal_at):
    """Start offset in the song (s) and the loudness of the part that plays (LUFS, after normalization)."""
    prof = song.get("profile") or {}
    s, L = prof.get("s") or [], max(1, int(round(span)))
    if not s:
        return 0.0, TARGET_LUFS
    n = len(s)
    win = lambda k: s[k:k + min(L, n - k)] or s  # noqa: E731
    starts = list(range(0, max(1, n - min(L, n) + 1)))
    lead = next((k for k, x in enumerate(s) if x > -20), 0)  # skip a silent intro
    if role == "outro":
        k = max(0, n - L)  # back-time: the song ends with the video
    elif role == "peak" and reveal_at is not None:
        roll = [power_mean(s[j:j + 4]) for j in range(max(1, n - 3))]
        j = max(range(len(roll)), key=lambda j: roll[j])
        k = int(min(max(0, j - round(reveal_at)), max(0, n - L)))
    elif role == "build":
        k = max(starts, key=lambda k: (sum(win(k)[-5:]) / len(win(k)[-5:])) - (sum(win(k)[:5]) / len(win(k)[:5])))
    elif role == "bed":
        best = min(starts, key=lambda k: power_mean(win(k)))
        k = best if power_mean(win(best)) < power_mean(win(lead)) - 2 else lead
    else:
        k = lead
    return float(k), round(TARGET_LUFS + power_mean(win(k)), 1)


def pick(vdir, force=False):
    out = vdir / "music.json"
    edit = json.loads((vdir / "shots.json").read_text())
    cues = edit.get("music", [])
    lib = songs()
    sp, reveals, total = spans(vdir, edit)
    roles = roles_for(cues, sp, reveals)
    if out.exists() and not force:
        old = json.loads(out.read_text())["cues"]
        if (all(o["song"] in lib for o in old) and [c["mood"] for c in old] == [c["track"] for c in cues]
                and all(c.get("song") in (None, o["song"]) for c, o in zip(cues, old))
                and [o.get("role") for o in old] == roles
                and all(o.get("measured") == bool(lib[o["song"]].get("profile")) for o in old)):
            print(f"{out} kept ({len(old)} cues)")
            return old
    allv, prev = others(vdir)
    openers = {video_songs(d)[0][1] for d in allv if video_songs(d)}
    in_prev = {s for _, s in video_songs(prev)} if prev else set()
    in_any = {s for d in allv for _, s in video_songs(d)}
    chosen = []
    for i, c in enumerate(cues):
        mood, role = c["track"], roles[i]
        fits = lambda k, v: (v["title"] not in BANNED and role in (v.get("roles") or roles_of(v))  # noqa: E731
                             and (v.get("energy") or energy_of(v)) <= MAX_ENERGY)
        if c.get("song"):
            sid = c["song"]
        else:
            pool = [k for k, v in lib.items() if mood in v.get("moods", []) and fits(k, v)]
            if not pool:  # keep the energy rule, relax the colour
                pool = [k for k, v in lib.items() if fits(k, v)]
                print(f"note: no {mood} song for role {role}; using any {role} song")
            if not pool:
                raise SystemExit(f"no song for role {role} in {LOCK}; run the Sound library workflow")

            def score(k):
                s = 0
                if i == 0 and k in openers:
                    s += 100
                if k in in_prev:
                    s += 20
                if k in in_any:
                    s += 5
                s += 8 * sum(1 for x in chosen if x["song"] == k)
                s += 30 * (bool(chosen) and chosen[-1]["song"] == k)
                tie = int(hashlib.sha1(f"{vdir.name}:{i}:{k}".encode()).hexdigest()[:6], 16) / 0xFFFFFF
                return s + tie
            sid = min(pool, key=score)
        song = lib.get(sid, {})
        a, b = sp[i] if sp else (0.0, 0.0)
        r = next((x - a for x in reveals if a <= x < b), None)
        off, seg = place(song, role, b - a, r)
        chosen.append({"at": c.get("at", ""), "mood": mood, "role": role, "song": sid, "title": song.get("title", sid),
                       "energy": song.get("energy") or energy_of(song), "offset": off, "seg_lufs": seg,
                       "span": round(b - a, 1), "measured": bool(song.get("profile"))})
    out.write_text(json.dumps({"previous": prev.name if prev else None, "cues": chosen}, indent=1) + "\n")
    for c in chosen:
        print(f"{c['role']:6} {c['mood']:8} e{c['energy']} {c['title']:28} from {c['offset']:5.0f} s  {c['span']:5.0f} s  @ {str(c['at'])[:36]!r}")
    return chosen


def norm(w):
    return re.sub(r"[^a-z0-9$%.']", "", w.lower().replace("\u2019", "'")).rstrip(".")


def cue_times(vdir):
    """Start time of each music cue, found the way prepare_film.mjs anchors them (forward search in timeline.json)."""
    words, _ = words_of(vdir)
    if not words:
        return []
    return anchor_all(words, [c.get("at", "") for c in json.loads((vdir / "shots.json").read_text()).get("music", [])])


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "pick":
        raise SystemExit(__doc__)
    pick(Path(sys.argv[2]), "--force" in sys.argv)
