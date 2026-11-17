"""Sound library: find licensed SFX and music first, synthesize only as a last resort.

Usage:
  python3 pipeline/audio/library.py scout            # search sources, write pipeline/audio/library.lock.json
  python3 pipeline/audio/library.py fetch <outDir>   # download everything in the lock to <outDir>/{sfx,music}

Sources (in order):
  SFX   Mixkit (Mixkit Sound Effects Free License: commercial use, no attribution), then ffmpeg synthesis.
  Music incompetech.com, Kevin MacLeod (CC BY 4.0, not in Content ID), credited in the description.
        Upgrade path: Epidemic Sound / Artlist subscription (channel whitelisting, zero claims).
The lock file pins the exact files, so every render uses the same reviewed sounds.
"""
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

LOCK = Path(__file__).with_name("library.lock.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) PricedInPipeline/2.0"

# id -> (mixkit category slugs, preferred title keywords in order, max seconds)
SFX = {
    "whoosh":     (["whoosh", "transition"], ["cinematic whoosh fast transition", "fast whoosh transition", "whoosh"], 2.5),
    "whoosh2":    (["whoosh", "transition"], ["air woosh", "arrow whoosh", "swoosh", "whoosh"], 2.5),
    "whip":       (["swoosh", "whoosh"], ["fast", "swoosh", "whip"], 1.5),
    "impact":     (["impact", "cinematic"], ["cinematic impact", "deep impact", "boom", "impact"], 4),
    "hit":        (["hit", "impact"], ["punch", "hit", "thud"], 2),
    "riser":      (["cinematic", "transition", "suspense"], ["riser", "rising", "tension", "build"], 6),
    "stamp":      (["office", "hit", "paper"], ["stamp", "stapler", "thud", "hit"], 2),
    "paper":      (["paper"], ["paper slide", "paper", "page turn", "sheet"], 2.5),
    "page":       (["paper", "book"], ["page turn", "book page", "page"], 2.5),
    "typewriter": (["typewriter", "keyboard"], ["typewriter", "typing", "keyboard"], 4),
    "click":      (["click", "interface"], ["click", "select", "tap"], 1),
    "pop":        (["pop", "interface"], ["pop", "bubble", "light pop"], 1),
    "shutter":    (["camera"], ["camera shutter", "shutter", "camera"], 1.5),
    "cash":       (["cash-register", "money", "coins"], ["cash register", "register", "coins"], 3),
    "coins":      (["coins", "money"], ["coins", "coin"], 3),
    "tick":       (["clock", "click"], ["clock tick", "tick"], 2),
    "glitch":     (["glitch", "technology"], ["glitch", "static"], 2),
    "static":     (["tv", "static", "glitch"], ["tv static", "static", "noise"], 3),
    "gavel":      (["gavel", "hit", "wood"], ["gavel", "wood hit", "knock"], 2),
    "fire":       (["fire"], ["fire", "flame"], 6),
    "phone":      (["phone", "ringtone"], ["phone ring", "old phone", "ring"], 4),
    "notify":     (["notification", "interface"], ["notification", "alert"], 2),
    "boom":       (["cinematic", "impact", "explosion"], ["trailer", "boom", "bass"], 5),
}

# Music cues by mood. First track that downloads wins; all are Kevin MacLeod, CC BY 4.0.
MUSIC = {
    "tension": ["Investigations", "Lightless Dawn", "Spy Glass", "Darkling"],
    "pulse":   ["Hitman", "Volatile Reaction", "Crypto", "Stay the Course"],
    "rise":    ["Impact Prelude", "Impact Moderato", "Inspired", "Heroic Age"],
    "dark":    ["Ossuary 6 - Air", "Long Note Four", "Darkest Child", "Dark Fog"],
    "warm":    ["Wholesome", "Carefree", "Inspired", "Easy Lemon"],
    "resolve": ["Impact Lento", "Long Note One", "Clean Soul", "Lasting Hope"],
}


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def mixkit_page(slug):
    """All (title, preview_url, seconds) on one Mixkit category page."""
    try:
        html = get(f"https://mixkit.co/free-sound-effects/{slug}/").decode("utf8", "ignore")
    except Exception as e:
        print(f"  mixkit {slug}: {e}")
        return []
    urls = list(re.finditer(r"https://assets\.mixkit\.co/active_storage/sfx/(\d+)/\1-preview\.mp3", html))
    titles = list(re.finditer(r'item-grid-card__title[^>]*>\s*([^<]+?)\s*<', html))
    out = {}
    for m in urls:
        # Title: the closest card title before this URL.
        prev = [t for t in titles if t.start() < m.start()]
        title = prev[-1].group(1) if prev else ""
        tail = html[m.end():m.end() + 1500]
        dur = re.findall(r'(\d+):(\d\d)', tail)
        out[m.group(1)] = {"title": title.strip(), "url": m.group(0), "id": m.group(1),
                           "seconds": int(dur[0][0]) * 60 + int(dur[0][1]) if dur else 0}
    print(f"  mixkit {slug}: {len(out)} sounds")
    return list(out.values())


def scout():
    lock = {"sfx": {}, "music": {}}
    cache, used = {}, set()
    for sid, (slugs, keys, maxs) in SFX.items():
        pool = []
        for s in slugs:
            if s not in cache:
                cache[s] = mixkit_page(s)
            pool += cache[s]
        pick = None
        for k in keys:
            for it in pool:
                if k.lower() in it["title"].lower() and (not it["seconds"] or it["seconds"] <= maxs) and it["url"] not in used:
                    pick = it
                    break
            if pick:
                break
        if pick:
            used.add(pick["url"])
            lock["sfx"][sid] = {"url": pick["url"], "title": pick["title"], "source": "mixkit",
                                "page": f"https://mixkit.co/free-sound-effects/{slugs[0]}/",
                                "license": "Mixkit Sound Effects Free License", "license_url": "https://mixkit.co/license/#sfxFree"}
        else:
            lock["sfx"][sid] = {"source": "synth", "license": "own", "title": f"synthesized {sid}"}
        print(f"sfx {sid}: {lock['sfx'][sid].get('title')}")
    for mood, titles in MUSIC.items():
        for t in titles:
            url = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.parse.quote(t) + ".mp3"
            try:
                req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
                urllib.request.urlopen(req, timeout=30)
            except Exception:
                continue
            lock["music"][mood] = {"url": url, "title": t, "source": "incompetech", "author": "Kevin MacLeod",
                                   "page": "https://incompetech.com", "license": "CC BY 4.0",
                                   "license_url": "https://creativecommons.org/licenses/by/4.0/"}
            break
        print(f"music {mood}: {lock['music'].get(mood, {}).get('title', 'NONE')}")
    LOCK.write_text(json.dumps(lock, indent=1))


SYNTH = {  # last resort only
    "whoosh": "anoisesrc=color=pink:d=0.7,highpass=f=300,lowpass=f=4000,afade=t=in:d=0.3,afade=t=out:st=0.35:d=0.35",
    "impact": "sine=f=55:d=1.2,afade=t=out:st=0.05:d=1.1,volume=2",
    "riser": "anoisesrc=color=white:d=2,lowpass=f=2500,afade=t=in:d=1.9,volume=0.6",
    "tick": "sine=f=1400:d=0.06,afade=t=out:st=0.01:d=0.05",
    "pop": "sine=f=900:d=0.08,afade=t=out:st=0.01:d=0.07",
}


def synth(sid, dest):
    expr = SYNTH.get(sid) or SYNTH["pop"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", expr, str(dest)], check=True)


# Longest any effect may play in the mix (seconds). Effects are punctuation: one short hit, never a loop.
# Owner feedback 2026-11-17: a multi-second "tick tock" under every number was the most annoying thing in 001.
PLAY = {"tick": 0.18, "click": 0.2, "pop": 0.35, "shutter": 0.5, "whip": 0.6, "stamp": 0.6, "hit": 0.8,
        "notify": 0.8, "glitch": 0.8, "paper": 0.9, "page": 0.9, "whoosh": 1.0, "whoosh2": 1.0, "static": 1.0,
        "gavel": 1.0, "typewriter": 1.2, "cash": 1.2, "coins": 1.2, "impact": 1.5, "phone": 1.5, "riser": 1.8,
        "fire": 2.0, "boom": 2.5}
SFX_PEAK_DB = -3.0  # every effect normalized to the same peak, so no single file jumps out of the mix


def trim(path, sid):
    """Cut leading silence, keep at most PLAY[sid] seconds, fade the tail, and normalize the peak."""
    cap = PLAY.get(sid, 1.0)
    tmp = path.with_suffix(".tmp.mp3")
    af = (f"silenceremove=start_periods=1:start_threshold=-45dB,atrim=0:{cap},"
          f"afade=t=out:st={max(0.0, cap - 0.08):.2f}:d=0.08")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-af", af, "-ar", "44100", str(tmp)], check=True)
    peak = re.search(r"max_volume: (-?[\d.]+) dB", subprocess.run(
        ["ffmpeg", "-i", str(tmp), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr)
    gain = SFX_PEAK_DB - float(peak.group(1)) if peak else 0.0
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-af", f"volume={gain:.2f}dB", str(path)], check=True)
    tmp.unlink()
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return round(float(out or cap), 3)


def fetch(out):
    lock = json.loads(LOCK.read_text())
    (out / "sfx").mkdir(parents=True, exist_ok=True)
    (out / "music").mkdir(parents=True, exist_ok=True)
    for sid, it in lock["sfx"].items():
        dest = out / "sfx" / f"{sid}.mp3"
        try:
            if it.get("url"):
                dest.write_bytes(get(it["url"]))
            else:
                synth(sid, dest)
        except Exception as e:
            print(f"sfx {sid} failed ({e}); synthesizing")
            synth(sid, dest)
        it["seconds"] = trim(dest, sid)
        print(f"sfx {sid}: {it['seconds']} s")
    for mood, it in lock["music"].items():
        try:
            (out / "music" / f"{mood}.mp3").write_bytes(get(it["url"], timeout=120))
        except Exception as e:
            print(f"music {mood} failed: {e}")
    (out / "audio.lock.json").write_text(json.dumps(lock, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "scout":
        scout()
    else:
        fetch(Path(sys.argv[2]))
