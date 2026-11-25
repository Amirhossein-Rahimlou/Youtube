"""Sound library: find licensed SFX and music first, synthesize only as a last resort.

Usage:
  python3 pipeline/audio/library.py scout            # search sources, write pipeline/audio/library.lock.json
  python3 pipeline/audio/library.py analyze [--force]  # measure songs (loudness shape, attack, presence) -> energy, roles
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
    # Owner feedback 2026-11-25: transitions sounded "bold" and the same sample played again and again. Keywords now
    # prefer soft/light takes, AVOID drops trailer-style hits from transition and texture ids, and scout keeps up to
    # VARIANTS takes per id so prepare_film.mjs can rotate them (gate G6f).
    "whoosh":     (["whoosh", "transition"], ["soft whoosh", "light whoosh", "quick whoosh", "air", "swoosh", "whoosh"], 2.5),
    "whoosh2":    (["whoosh", "transition"], ["air woosh", "soft", "gentle", "light", "swoosh", "whoosh"], 2.5),
    "whip":       (["swoosh", "whoosh"], ["small", "quick", "fast", "swoosh", "whip"], 1.5),
    "impact":     (["impact", "cinematic"], ["soft impact", "low", "thud", "deep impact", "impact"], 4),
    "hit":        (["hit", "impact"], ["soft", "thud", "knock", "hit", "punch"], 2),
    "riser":      (["cinematic", "transition", "suspense"], ["riser", "rising", "tension", "build"], 6),
    "stamp":      (["office", "hit", "paper"], ["stamp", "stapler", "thud", "hit"], 2),
    "paper":      (["paper"], ["paper slide", "paper", "page turn", "sheet"], 2.5),
    "page":       (["paper", "book"], ["page turn", "book page", "page"], 2.5),
    "typewriter": (["typewriter", "keyboard"], ["typewriter", "typing", "keyboard"], 4),
    "click":      (["click", "interface"], ["click", "select", "tap"], 1),
    "pop":        (["pop", "interface"], ["soft pop", "light pop", "pop", "bubble"], 1),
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
    "boom":       (["cinematic", "impact", "explosion"], ["low boom", "deep", "bass", "boom"], 5),
    # In-world (diegetic) sounds for film mode (docs/23): the scene's own sound carries the cut, not a whoosh.
    "alarm":      (["alarm", "emergency"], ["alarm beep", "warning", "alarm", "siren"], 3),
    "engine":     (["engine", "machine"], ["diesel engine", "generator", "engine", "machine"], 4),
    "explosion":  (["explosion", "cinematic"], ["distant explosion", "explosion", "blast"], 5),
    "rumble":     (["cinematic", "earthquake", "thunder"], ["rumble", "low rumble", "earthquake"], 5),
    "hiss":       (["air", "steam", "gas"], ["gas leak", "steam hiss", "hiss", "air release"], 3),
    "creak":      (["metal", "door"], ["metal creak", "creak", "metal"], 3),
    "beep":       (["beep", "technology", "interface"], ["beep", "monitor beep", "computer beep"], 1.5),
    "radio":      (["radio", "static"], ["radio static", "walkie talkie", "radio"], 3),
    "helicopter": (["helicopter", "aircraft"], ["helicopter", "rotor"], 5),
    "splash":     (["water", "splash"], ["water splash", "splash", "body splash"], 2),
    "waves":      (["sea", "water", "ocean"], ["sea waves", "ocean waves", "waves"], 5),
    "door":       (["door"], ["metal door", "door slam", "door"], 2),
}
VARIANTS = 5  # takes kept per effect id; the renderer rotates them so no take repeats within 20 s (G6f)
# Words that mark a trailer-style, attention-grabbing take. Allowed only for riser/boom/impact, never for the
# everyday transition and texture ids that fire dozens of times per video.
AVOID = ("trailer", "epic", "big ", "huge", "massive", "explosion", "heartbeat", "horror", "scream")
LOUD_OK = {"riser", "boom", "impact", "explosion", "rumble", "alarm"}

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
# Energy and roles (owner feedback 2026-11-20 on video 002: the songs were "too epic", too loud, and did not follow
# the story). Every song gets an energy 1-5 from its incompetech feel tags (refined by the measured attack rate once
# `analyze` ran), and every music cue gets a story role. A role only takes songs inside its energy window, and energy 5
# (full trailer/epic: Action + Epic + Driving ...) is never used: it fights an explanatory voice.
FEEL_ENERGY = {"action": 1.0, "epic": 1.0, "aggressive": 1.0, "intense": 0.5, "driving": 0.5, "calming": -0.5, "relaxed": -0.5}
ROLES = {  # role: (lowest energy, highest energy, what it is for)
    "hook":  (2, 4, "cold open: intrigue with a clear motif, before and under the first lines"),
    "bed":   (1, 2, "explanation: sparse and calm, the voice carries the video"),
    "build": (2, 3, "tension rising toward a reveal"),
    "peak":  (3, 4, "the big turn or reveal of the video; at most two per video"),
    "outro": (1, 3, "landing and call to action; the song ends with the video"),
}
MAX_ENERGY = 4
HOOK_FEEL = {"suspenseful", "mysterious", "driving", "grooving", "intense", "unnerving"}  # a hook needs motion or intrigue
# Auto-discovery from the incompetech catalog (scout): serious pieces whose feel fits a documentary bed.
DISCOVER_FEEL = {"calming", "mysterious", "somber", "suspenseful", "dark", "eerie", "mystical", "relaxed", "unnerving",
                 "grooving", "intense", "driving"}
DISCOVER_MAX = 70
# Catalog pieces that pass the feel filter but are genre pieces, not documentary score (first discovery run, 2026-11-20,
# picked "Zombie Chase", "Fairytale Waltz", "Club Diver", "Tenebrous Brothers Carnival"): skip by genre or title word.
DISCOVER_BAN_GENRE = {"horror", "holiday", "rock", "funk", "dub", "pop", "polka", "silent film score", "world",
                      "jazz", "blues", "children's", "comedy", "electronic dance", "disco", "reggae", "country"}
DISCOVER_BAN_WORD = {"zombie", "carnival", "waltz", "club", "dub", "polka", "fairytale", "horror", "dragon", "wizard",
                     "wizards", "toast", "hoodoo", "chase", "battle", "spooky", "halloween", "christmas", "party", "dance",
                     "funk", "disco", "chill", "bar", "game", "fight", "monster", "ghost", "mermaid", "bark"}


def feel_tags(feel):
    return {x.strip().lower() for x in re.split(r"[,/]", feel or "") if x.strip()}


def energy_of(song, attack_pct=None):
    """1 (still, ambient) .. 5 (trailer epic). attack_pct: the song's attack rate percentile in the library (0-1)."""
    e = 2 + sum(FEEL_ENERGY.get(t, 0) for t in feel_tags(song.get("feel")))
    if attack_pct is not None:
        e += 0.5 if attack_pct >= 0.8 else (-0.5 if attack_pct <= 0.2 else 0)
    return max(1, min(5, int(e + 0.5)))


def roles_of(song):
    """Roles a song may play: its energy is inside the role's window (a hook also needs motion or intrigue)."""
    e = song.get("energy") or energy_of(song)
    out = [r for r, (lo, hi, _) in ROLES.items() if lo <= e <= hi and e <= MAX_ENERGY]
    if "hook" in out and not feel_tags(song.get("feel")) & HOOK_FEEL:
        out.remove("hook")
    return out


def moods_from_feel(tags):
    m = []
    if tags & {"suspenseful", "unnerving", "mysterious"}:
        m.append("tension")
    if tags & {"driving", "grooving"}:
        m.append("pulse")
    if tags & {"dark", "eerie"} or ("somber" in tags and "calming" not in tags):
        m.append("dark")
    if tags & {"somber", "calming"} and not tags & {"eerie", "unnerving"}:
        m.append("warm")
    if tags & {"calming", "relaxed", "mystical"}:
        m.append("resolve")
    if "intense" in tags and not tags & {"aggressive"}:
        m.append("rise")
    return m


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


_TITLES = []


def scout():
    lock = {"sfx": {}, "music": {}}
    cache, used = {}, set()
    prev_lock = json.loads(LOCK.read_text())["music"] if LOCK.exists() else {}
    for sid, (slugs, keys, maxs) in SFX.items():
        pool = []
        for s in slugs:
            if s not in cache:
                cache[s] = mixkit_page(s)
            pool += cache[s]
        picks = []
        for k in keys:
            for it in pool:
                t = it["title"].lower()
                if len(picks) >= VARIANTS:
                    break
                if (k.lower() in t and (not it["seconds"] or it["seconds"] <= maxs) and it["url"] not in used
                        and (sid in LOUD_OK or not any(a in t for a in AVOID))):
                    picks.append(it)
                    used.add(it["url"])
        if picks:
            pick = picks[0]
            lock["sfx"][sid] = {"url": pick["url"], "title": pick["title"], "source": "mixkit",
                                "page": f"https://mixkit.co/free-sound-effects/{slugs[0]}/",
                                "license": "Mixkit Sound Effects Free License", "license_url": "https://mixkit.co/license/#sfxFree",
                                "variants": [{"url": x["url"], "title": x["title"]} for x in picks]}
        else:
            lock["sfx"][sid] = {"source": "synth", "license": "own", "title": f"synthesized {sid}"}
        print(f"sfx {sid}: {lock['sfx'][sid].get('title')}")
    feels, genres = {}, {}
    try:  # incompetech catalog: title -> "feel" tags (Dark, Suspenseful, Bright, Humorous, ...)
        for p in json.loads(get("https://incompetech.com/music/royalty-free/pieces.json", timeout=60)):
            low = {k.lower(): v for k, v in p.items()}
            if low.get("title"):
                feels[low["title"].strip().lower()] = str(low.get("feel") or "")
                _TITLES.append(low["title"].strip())
                genres[low["title"].strip().lower()] = str(low.get("genre") or "").lower()
        print(f"incompetech catalog: {len(feels)} pieces")
    except Exception as e:
        print(f"incompetech catalog not available ({e}); keeping the curated list without feel tags")
    songs = list(SONGS)
    known = {t.lower() for t, _ in songs}
    found = []
    for low_title, feel in feels.items():
        tags = feel_tags(feel)
        genre = genres.get(low_title, "")
        if (low_title in known or not tags or tags & BANNED_FEEL or not tags <= DISCOVER_FEEL | {"epic", "action", "aggressive"}
                or any(g in genre for g in DISCOVER_BAN_GENRE) or set(re.findall(r"[a-z']+", low_title)) & DISCOVER_BAN_WORD):
            continue
        if energy_of({"feel": feel}) > MAX_ENERGY or not moods_from_feel(tags):
            continue
        found.append((len(tags & DISCOVER_FEEL), low_title, moods_from_feel(tags)))
    found.sort(key=lambda x: (-x[0], x[1]))
    titles = {t.lower(): t for t in _TITLES}
    for _, low_title, moods in found[:DISCOVER_MAX]:
        songs.append((titles.get(low_title, low_title.title()), moods))
    print(f"catalog discovery: {len(found)} serious pieces, trying {min(len(found), DISCOVER_MAX)}")
    for title, moods in songs:
        feel = feels.get(title.lower(), "") or prev_lock.get(song_id(title), {}).get("feel", "")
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
        if energy_of({"feel": feel}) > MAX_ENERGY:
            print(f"music {title}: skipped (energy 5, too epic for narration: {feel})")
            continue
        old_prof = prev_lock.get(song_id(title), {}).get("profile")
        lock["music"][song_id(title)] = {"url": url, "title": title, "moods": moods, "feel": feel, "source": "incompetech",
                                         "author": "Kevin MacLeod", "page": "https://incompetech.com", "license": "CC BY 4.0",
                                         "license_url": "https://creativecommons.org/licenses/by/4.0/"}
        if old_prof:
            lock["music"][song_id(title)]["profile"] = old_prof
        print(f"music {title}: {', '.join(moods)} ({feel or 'no feel tag'})")
    for m in lock["music"].values():
        m["energy"] = energy_of(m)
        m["roles"] = roles_of(m)
    for mood in MOODS:
        n = sum(mood in m["moods"] for m in lock["music"].values())
        print(f"mood {mood}: {n} songs")
    for role in ROLES:
        print(f"role {role}: {sum(role in m['roles'] for m in lock['music'].values())} songs")
    LOCK.write_text(json.dumps(lock, indent=1))
    analyze()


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
# Every take is normalized to the same loudness (not the same peak): a whoosh and a thud then mean the same thing at
# the same gain, and prepare_film.mjs sets each effect's level relative to the measured narration (SFX_LU there).
SFX_LUFS = -20.0
SFX_PEAK_DB = -3.0  # ceiling after loudness normalization


def trim(path, sid):
    """Cut leading silence, keep at most PLAY[sid] seconds, fade the tail, and normalize the peak."""
    cap = PLAY.get(sid, 1.0)
    tmp = path.with_suffix(".tmp.mp3")
    af = (f"silenceremove=start_periods=1:start_threshold=-45dB,atrim=0:{cap},"
          f"afade=t=out:st={max(0.0, cap - 0.08):.2f}:d=0.08")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(path), "-af", af, "-ar", "44100", str(tmp)], check=True)
    peak = re.search(r"max_volume: (-?[\d.]+) dB", subprocess.run(
        ["ffmpeg", "-i", str(tmp), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr)
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", subprocess.run(  # last match = the summary, not a running value
        ["ffmpeg", "-i", str(tmp), "-af", "apad=pad_dur=0.5,ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr)
    if I and float(I[-1]) > -70:
        gain = SFX_LUFS - float(I[-1])
        if peak:
            gain = min(gain, SFX_PEAK_DB - float(peak.group(1)))
    else:
        gain = SFX_PEAK_DB - float(peak.group(1)) if peak else 0.0
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(tmp), "-af", f"volume={gain:.2f}dB", str(path)], check=True)
    tmp.unlink()
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    return round(float(out or cap), 3)


# ---------- music analysis and loudness (docs/10 section 5d) ----------
TARGET_LUFS = -16.0  # every song file is normalized to this integrated loudness at fetch; mix levels count from here
# A static "pocket" for the voice: cut the songs where speech intelligibility lives (1-4 kHz), so the bed can sit
# under the narration without masking consonants. Broadcast mixers do this with EQ before they touch the fader.
POCKET = "equalizer=f=1200:t=q:w=1.0:g=-2,equalizer=f=2800:t=q:w=1.2:g=-4"
EBU = re.compile(r"t:\s*([\d.]+)\s+TARGET:.*?M:\s*(-?[\d.]+)\s+S:\s*(-?[\d.]+)")


def ebur(path, af=""):
    """[(t, momentary, short-term)] every 100 ms and the integrated loudness of an audio file."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", (af + "," if af else "") + "ebur128",
                          "-f", "null", "-"], capture_output=True, text=True, errors="ignore").stderr
    rows = [(float(a), float(b), float(c)) for a, b, c in EBU.findall(err)]
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return rows, (float(I[-1]) if I else -70.0)


def profile(path):
    """Loudness shape of a song: per-second short-term loudness relative to its integrated loudness, attack rate
    (onsets per minute: drums, stabs, busy writing) and presence (level in the voice band)."""
    rows, I = ebur(path)
    if not rows:
        return None
    dur = rows[-1][0]
    s, k = [], 0
    for t, _, S in rows:
        if t >= k + 1:
            s.append(round(max(S, I - 30) - I))
            k += 1
    jumps = attacks(path, I)
    _, band = ebur(path, "highpass=f=1000,lowpass=f=4000")
    return {"I": round(I, 1), "len": round(dur, 1), "s": s, "attack": round(jumps / max(dur / 60, 0.1), 1),
            "presence": round(band - I, 1)}


def attacks(path, I):
    """Onsets: 20 ms frames that jump >= 6 dB above the quietest of the previous 100 ms and reach I - 20 dB."""
    import array
    import math
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = array.array("h", pcm[: len(pcm) // 2 * 2])
    n, db = 160, []
    for i in range(0, len(a) - n, n):
        seg = a[i:i + n]
        db.append(10 * math.log10(sum(x * x for x in seg) / n / 32768 ** 2 + 1e-12))
    floor, count, last = I - 20, 0, -99
    for k in range(5, len(db)):
        if db[k] >= floor and db[k] - min(db[k - 5:k]) >= 6 and k - last >= 5:
            count, last = count + 1, k
    return count


def song_file(sid, it, dest=None):
    """The original song file (runner cache first). Returns a path."""
    cache = Path(os.environ["ASSET_CACHE"]) / "music" if os.environ.get("ASSET_CACHE") else None
    if cache and (cache / f"{sid}.mp3").exists():
        return cache / f"{sid}.mp3"
    data = get(it["url"], timeout=120)
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
        (cache / f"{sid}.mp3").write_bytes(data)
        return cache / f"{sid}.mp3"
    dest = dest or Path(os.environ.get("RUNNER_TEMP", "/tmp")) / f"song-{sid}.mp3"
    dest.write_bytes(data)
    return dest


def analyze(force=False):
    """Profile every song in the lock that has no profile yet, then re-rate energy with the measured attack rate."""
    lock = json.loads(LOCK.read_text())
    for sid, it in lock["music"].items():
        if it.get("profile") and not force:
            continue
        try:
            it["profile"] = profile(song_file(sid, it))
            p = it["profile"] or {}
            print(f"profile {sid}: I {p.get('I')} LUFS, {p.get('len')} s, attack {p.get('attack')}/min, presence {p.get('presence')} dB")
        except Exception as e:
            print(f"profile {sid} failed: {e}")
    attacks = sorted(it["profile"]["attack"] for it in lock["music"].values() if it.get("profile"))
    for it in lock["music"].values():
        pct = None
        if it.get("profile") and len(attacks) >= 5:
            pct = sum(a <= it["profile"]["attack"] for a in attacks) / len(attacks)
        it["energy"] = energy_of(it, pct)
        it["roles"] = roles_of(it)
    LOCK.write_text(json.dumps(lock, indent=1))


def normalize(src, dest):
    """Song to TARGET_LUFS with the voice pocket cut, peak-limited. Returns the gain applied in dB."""
    _, I = ebur(src)
    gain = TARGET_LUFS - I
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-af",
                    f"volume={gain:.2f}dB,{POCKET},alimiter=limit=0.9:level=false", "-ar", "44100", "-b:a", "256k", str(dest)], check=True)
    return round(gain, 2)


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
        # Extra takes: sfx/<id>-<k>.mp3, k = 0..n-1 (take 0 is the file above). The renderer rotates them.
        vs = it.get("variants") or []
        for k, vv in enumerate(vs):
            vd = out / "sfx" / f"{sid}-{k}.mp3"
            try:
                vd.write_bytes(get(vv["url"]))
                vv["seconds"] = trim(vd, sid)
            except Exception as e:
                print(f"sfx {sid}-{k} failed ({e}); using take 0")
                vd.write_bytes(dest.read_bytes())
                vv["seconds"] = it["seconds"]
        it["n"] = max(1, len(vs))
        if not vs:
            (out / "sfx" / f"{sid}-0.mp3").write_bytes(dest.read_bytes())
    # Only the songs this video uses (music.json from pipeline/audio/music.py), cached on the runner.
    want = None
    if len(sys.argv) > 3:
        want = {c["song"] for c in json.loads(Path(sys.argv[3]).read_text())["cues"]}
    for sid, it in lock["music"].items():
        if want is not None and sid not in want:
            continue
        dest = out / "music" / f"{sid}.mp3"
        try:
            # Every song plays from a file normalized to TARGET_LUFS with the voice pocket cut (section 5d), so the
            # mix levels in prepare_film.mjs mean the same thing for a quiet piano piece and a dense orchestra.
            it["norm_gain"] = normalize(song_file(sid, it, out / "music" / f"{sid}.orig.mp3"), dest)
            print(f"music {sid}: normalized {it['norm_gain']:+.1f} dB to {TARGET_LUFS} LUFS")
            (out / "music" / f"{sid}.orig.mp3").unlink(missing_ok=True)
        except Exception as e:
            print(f"music {sid} failed: {e}")
            if want is not None:
                raise
    (out / "audio.lock.json").write_text(json.dumps(lock, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "scout":
        scout()
    elif sys.argv[1] == "analyze":
        analyze("--force" in sys.argv)
    else:
        fetch(Path(sys.argv[2]))
