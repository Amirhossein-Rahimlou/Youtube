"""Sound library: find licensed SFX and music first, synthesize only as a last resort.

Usage:
  python3 pipeline/audio/library.py scout            # search sources, write pipeline/audio/library.lock.json
  python3 pipeline/audio/library.py fetch <outDir> [music.json]   # download to <outDir>/{sfx,music}; with
                                                                 # music.json only that video's songs

Sources (in order):
  SFX   Mixkit (Mixkit Sound Effects Free License: commercial use, no attribution), then ffmpeg synthesis.
  Music incompetech.com, Kevin MacLeod (CC BY 4.0, not in Content ID), credited in the description.
        Upgrade path: Epidemic Sound / Artlist subscription (channel whitelisting, zero claims).
The lock file pins the exact files, so every render uses the same reviewed sounds.
"""
import json
import os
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

# Music: a pool of several songs per mood, so no two videos open with the same song or share most of their
# soundtrack (owner feedback 2026-11-20: video 002 opened with the same song, same length, same feel as 001, and
# that opening song sounded playful). pipeline/audio/music.py picks songs per video; gates.py G11 checks them.
# (title, moods). All Kevin MacLeod, CC BY 4.0. Moods: tension, pulse, rise, dark, warm (reflective, never cheerful),
# resolve. scout() keeps only songs that download and whose incompetech "feel" is not in BANNED_FEEL.
SONGS = [
    ("Lightless Dawn", ["tension", "dark"]), ("Darkling", ["tension", "dark"]), ("Interloper", ["tension"]),
    ("Static Motion", ["tension", "pulse"]), ("Clenched Teeth", ["tension", "pulse"]), ("Decisions", ["tension"]),
    ("Unanswered Questions", ["tension", "dark", "warm"]), ("The Descent", ["tension", "dark"]),
    ("Gathering Darkness", ["tension", "dark"]), ("Oppressive Gloom", ["dark", "tension"]),
    ("Hitman", ["pulse"]), ("Volatile Reaction", ["pulse"]), ("Crypto", ["pulse", "tension"]), ("Stay the Course", ["pulse", "rise"]),
    ("Cipher", ["pulse", "tension"]), ("Movement Proposition", ["pulse"]), ("Aggressor", ["pulse"]),
    ("Exit the Premises", ["pulse"]), ("Ether Vox", ["pulse", "tension"]), ("Night on the Docks - Sax", ["tension", "pulse"]),
    ("Impact Prelude", ["rise"]), ("Impact Moderato", ["rise"]), ("Impact Allegretto", ["rise", "pulse"]),
    ("Impact Andante", ["rise", "resolve"]), ("Heroic Age", ["rise"]), ("Five Armies", ["rise", "tension"]),
    ("Prelude and Action", ["rise", "pulse"]), ("Ascending the Vale", ["rise", "resolve"]),
    ("Ossuary 6 - Air", ["dark"]), ("Ossuary 5 - Rest", ["dark", "resolve"]), ("Long Note Four", ["dark"]),
    ("Long Note Three", ["dark", "tension"]), ("Darkest Child", ["dark"]), ("Dark Fog", ["dark"]), ("Dark Times", ["dark", "warm"]),
    ("Clean Soul", ["warm", "resolve"]), ("Heartbreaking", ["warm"]), ("Ever Mindful", ["warm", "resolve"]),
    ("Healing", ["warm", "resolve"]), ("Bittersweet", ["warm"]), ("Lasting Hope", ["resolve", "warm"]),
    ("Impact Lento", ["resolve", "dark"]), ("Long Note One", ["resolve", "dark"]), ("Long Note Two", ["resolve", "dark"]),
]
MOODS = ["tension", "pulse", "rise", "dark", "warm", "resolve"]
# Never on these channels (serious documentary tone): playful, comic or happy songs. "Investigations" (pizzicato,
# light) opened videos 001 and 002 and the owner heard it as "fun"; it and the old cheerful "warm" picks are out.
BANNED = {"Investigations", "Wholesome", "Carefree", "Easy Lemon", "Inspired", "Spy Glass", "Sneaky Snitch",
          "Monkeys Spinning Monkeys", "Fluffing a Duck", "Hyperfun", "Pixel Peeker Polka - faster"}
BANNED_FEEL = {"bright", "bouncy", "humorous", "humor", "quirky", "playful", "silly", "comedy", "comedic", "goofy",
               "cheerful", "happy", "whimsical", "carefree", "uplifting", "fun", "light"}
# Songs videos 001 (economics) and 001 (stories) used before music.py existed: one fixed song per mood.
LEGACY = {"tension": "Investigations", "pulse": "Hitman", "rise": "Impact Prelude", "dark": "Ossuary 6 - Air",
          "warm": "Wholesome", "resolve": "Impact Lento"}


def song_id(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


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
    feels = {}
    try:  # incompetech catalog: title -> "feel" tags (Dark, Suspenseful, Bright, Humorous, ...)
        for p in json.loads(get("https://incompetech.com/music/royalty-free/pieces.json", timeout=60)):
            low = {k.lower(): v for k, v in p.items()}
            if low.get("title"):
                feels[low["title"].strip().lower()] = str(low.get("feel") or "")
        print(f"incompetech catalog: {len(feels)} pieces")
    except Exception as e:
        print(f"incompetech catalog not available ({e}); keeping the curated list without feel tags")
    for title, moods in SONGS:
        feel = feels.get(title.lower(), "")
        tags = {x.strip().lower() for x in re.split(r"[,/]", feel) if x.strip()}
        if title in BANNED or tags & BANNED_FEEL:
            print(f"music {title}: skipped (feel: {feel})")
            continue
        url = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.parse.quote(title) + ".mp3"
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
            urllib.request.urlopen(req, timeout=30)
        except Exception as e:
            print(f"music {title}: not found ({e})")
            continue
        lock["music"][song_id(title)] = {"url": url, "title": title, "moods": moods, "feel": feel, "source": "incompetech",
                                         "author": "Kevin MacLeod", "page": "https://incompetech.com", "license": "CC BY 4.0",
                                         "license_url": "https://creativecommons.org/licenses/by/4.0/"}
        print(f"music {title}: {', '.join(moods)} ({feel or 'no feel tag'})")
    for mood in MOODS:
        n = sum(mood in m["moods"] for m in lock["music"].values())
        print(f"mood {mood}: {n} songs")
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
    # Only the songs this video uses (music.json from pipeline/audio/music.py), cached on the runner.
    want = None
    if len(sys.argv) > 3:
        want = {c["song"] for c in json.loads(Path(sys.argv[3]).read_text())["cues"]}
    cache = Path(os.environ["ASSET_CACHE"]) / "music" if os.environ.get("ASSET_CACHE") else None
    for sid, it in lock["music"].items():
        if want is not None and sid not in want:
            continue
        dest = out / "music" / f"{sid}.mp3"
        try:
            if cache and (cache / f"{sid}.mp3").exists():
                dest.write_bytes((cache / f"{sid}.mp3").read_bytes())
            else:
                dest.write_bytes(get(it["url"], timeout=120))
                if cache:
                    cache.mkdir(parents=True, exist_ok=True)
                    (cache / f"{sid}.mp3").write_bytes(dest.read_bytes())
        except Exception as e:
            print(f"music {sid} failed: {e}")
            if want is not None:
                raise
    (out / "audio.lock.json").write_text(json.dumps(lock, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "scout":
        scout()
    else:
        fetch(Path(sys.argv[2]))
