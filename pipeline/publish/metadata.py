"""Upload gates U1-U22 and the final upload metadata (docs/21).

Usage: python3 pipeline/publish/metadata.py <videoDir> [--thumb thumb.png] [--srt captions.srt] [--mp4 video.mp4]
Reads publish.json, build/description.txt (describe.py), the channel's seo.yaml `upload:` block and the topic
research. Writes build/upload-meta.json (the exact snippet/status sent to YouTube), build/upload-checklist.md
(the Studio steps no API can do) and build/review/upload.md/.json. Exit 1 = a blocker failed; upload.py refuses.
"""
import argparse
import json
import re
import struct
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline/review"))
from gates import Report  # noqa: E402

STOP = {"a", "an", "the", "of", "in", "on", "to", "and", "or", "for", "is", "it", "its", "it's", "how", "why", "what",
        "with", "at", "by", "from", "this", "that", "was", "were", "be", "then", "just", "did", "does", "do"}
CLICKBAIT = ["you won't believe", "shocking", "gone wrong", "must watch", "not clickbait", "insane", "mind blowing",
             "mind-blowing", "omg", "exposed!!", "100% real", "watch till the end", "watch until the end"]
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿️]")
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]



def channel_of(vdir):
    """videos/<channel>/<id>, or videos/<channel>/shorts/<id> for a Short (docs/22)."""
    vdir = Path(vdir).resolve()
    return vdir.parent.parent.name if vdir.parent.name == "shorts" else vdir.parent.name

def words(s):
    return [w for w in re.findall(r"[a-z0-9$%.']+", s.lower()) if w not in STOP]


def tag_cost(tags):
    """YouTube's count: a tag with a space is wrapped in quotes, and the commas between tags count."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


def png_or_jpg_size(p):
    b = Path(p).read_bytes()[:64 * 1024]
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    i = 2
    while i < len(b) - 9:  # JPEG: walk the segments to the frame header
        if b[i] != 0xFF:
            i += 1
            continue
        m, ln = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return w, h
        i += 2 + ln
    return 0, 0


def srt_end(p):
    ts = re.findall(r"--> (\d+):(\d+):(\d+)[,.](\d+)", Path(p).read_text(errors="ignore"))
    if not ts:
        return 0, 0
    h, m, s, ms = map(int, ts[-1])
    return len(ts), h * 3600 + m * 60 + s + ms / 1000


def next_slot(slots, after):
    """First channel slot (e.g. 'Tue 18:00' UTC) at least `after` from now."""
    best = None
    for s in slots:
        d, hm = s.split()
        hh, mm = map(int, hm.split(":"))
        for k in range(15):
            day = (after + timedelta(days=k)).replace(hour=hh, minute=mm, second=0, microsecond=0)
            if WEEKDAYS[day.weekday()] == d and day >= after:
                best = day if best is None or day < best else best
                break
    return best


def check(vdir, thumb=None, srt=None, mp4=None):
    R = Report("upload")
    pub = json.loads((vdir / "publish.json").read_text())
    seo = yaml.safe_load((ROOT / "channels" / channel_of(vdir) / "seo.yaml").read_text()) or {}
    up = seo.get("upload", {})
    dpath = vdir / "build/description.txt"
    desc = dpath.read_text().strip() if dpath.exists() else ""
    title, kw = pub.get("title", ""), pub.get("keyword", "").strip()
    tags = pub.get("tags", [])
    tp = ROOT / "research/topics" / (pub.get("topic") or re.sub(r"^\d+-", "", vdir.name)) / "data.json"
    comp = json.loads(tp.read_text()).get("videos", []) if tp.exists() else []

    # ---- Title ----
    R.gate("U1", "Title length", 30 <= len(title) <= 70, f"{len(title)} chars", "30-70 (best 45-60: not cut on mobile or in search)")
    R.gate("U1b", "Title words", len(title.split()) <= 10, f"{len(title.split())} words", "<= 10 (V2)")
    R.gate("U2", "Main keyword set", bool(kw), kw or "missing", "publish.json keyword: the exact phrase people search",
           ["Add publish.json keyword (from research/topics/<slug>/report.md queries)"])
    head = words(kw)[:1]
    R.gate("U2b", "Keyword's main word early in the title", bool(head) and head[0] in " ".join(words(title[:45])),
           f"'{head[0] if head else '-'}' in the first 45 chars", "the topic word (company, person, event) leads the title",
           [f"Put '{head[0] if head else kw}' in the first 45 characters of the title"])
    bad = [c for c in "<>#|" if c in title] + EMOJI.findall(title) + [p for p in CLICKBAIT if p in title.lower()]
    caps = [w for w in re.findall(r"\b[A-Z]{6,}\b", title)]
    R.gate("U3", "Title is clean", not bad and not caps and title.count("!") == 0 and title == title.strip(),
           f"forbidden {bad}, all-caps words {caps}" if bad or caps else "clean",
           "no < > # |, emoji, '!', clickbait phrases or shouting words (acronyms <= 5 letters are fine)")
    sim = max(((len(set(words(title)) & set(words(v["title"]))) / max(1, len(set(words(title)))), v["title"]) for v in comp[:10]),
              default=(0, ""))
    R.gate("U4", "Title is our own (not a top-10 copy)", sim[0] <= 0.6, f"{sim[0]:.0%} shared with '{sim[1][:50]}'" if comp else "no topic research",
           "<= 60% of title words shared with any top-10 title", blocker=bool(comp))
    alts = pub.get("title_tests", [])
    alt_ok = len(alts) >= 2 and len({a.lower() for a in alts + [title]}) == len(alts) + 1 and all(30 <= len(a) <= 70 and "<" not in a and ">" not in a for a in alts)
    R.gate("U5", "Two alternative titles for Test & Compare", alt_ok, f"{len(alts)} alternatives", "2 distinct, 30-70 chars")

    # ---- Description ----
    b = len(desc.encode())
    R.gate("U6", "Description size", 0 < b <= 5000 and "<" not in desc and ">" not in desc, f"{b} bytes", "1-5000 bytes, no < >",
           ["Run pipeline/publish/describe.py"] if not b else None)
    first = desc[:150].lower()
    fw = " ".join(words(first))
    kw_in = bool(kw) and all(w[:5] in fw for w in words(kw))
    R.gate("U7", "Keyword in the first 150 characters", kw_in, first[:80] + "...", f"every word of '{kw}' (word stems)",
           [f"Rewrite publish.json intro so '{kw}' is in its first sentence"])
    lazy = [p for p in ("in this video", "hey guys", "welcome back", "http") if p in first]
    R.gate("U7b", "Opening is a hook, not filler or a link", not lazy, ", ".join(lazy) or "ok", "no 'in this video', greetings or links in the first 150 chars")
    stamps = re.findall(r"^(?:(\d+):)?(\d{1,2}):(\d{2}) (.+)$", desc, re.M)
    secs = [int(h or 0) * 3600 + int(m) * 60 + int(s) for h, m, s, _ in stamps]
    ch_ok = len(secs) >= 3 and secs[0] == 0 and all(b2 - a2 >= 10 for a2, b2 in zip(secs, secs[1:]))
    long_lbl = [n for *_, n in stamps if len(n) > 50]
    R.gate("U8", "Chapters valid", ch_ok and not long_lbl, f"{len(secs)} chapters, first {secs[0] if secs else '-'} s", ">= 3, first 0:00, ascending, each >= 10 s, labels <= 50 chars")
    src = desc.split("\nSources\n", 1)[1].split("\n\n", 1)[0] if "\nSources\n" in desc else ""
    links = re.findall(r"https?://\S+", src)
    R.gate("U9", "Sources linked in the description", len(links) >= 3, f"{len(links)} links after 'Sources'", ">= 3 (rest in the pinned comment)")
    cred = (vdir / "build/credits.md")
    cred_ok = True
    if cred.exists():
        authors = re.findall(r'^- ".*" by (.*?), (?:CC|Public|PD)', cred.read_text(), re.M)
        missing = [a for a in authors if a not in desc]
        cred_ok = not missing
        R.gate("U10", "Every licensed asset credited in the description", cred_ok, f"{len(authors) - len(missing)}/{len(authors)} authors", "all (CC BY needs attribution)",
               [f"credit missing for {a}" for a in missing[:5]])
        R.gate("U10b", "Music credited", "Music" not in cred.read_text() or "Music" in desc, "ok" if "Music" in desc else "missing", "music licence line in the description")
    sub = up.get("subscribe", "").split("\n")[-1].strip()
    R.gate("U11", "Subscribe link", bool(sub) and sub in desc, "present" if sub and sub in desc else "missing", "seo.yaml upload.subscribe in the description")
    has_next = bool(pub.get("next_video") or pub.get("playlist_url"))
    R.gate("U11b", "Watch-next link", has_next and ("▶" in desc), "present" if has_next else "missing", "publish.json next_video or playlist_url (session time)",
           ["Set publish.json next_video to the channel's best related video (or playlist_url for the first videos)"], blocker=False)
    hts = re.findall(r"(?<![\w&/])#[A-Za-z0-9_]+", desc)
    R.gate("U12", "Hashtags", 2 <= len(hts) <= 3 and "#" not in title, f"{len(hts)}: {' '.join(hts)}", "2-3, relevant, none in the title (more than 3 dilutes; > 60 voids all)")
    must = up.get("disclaimer_must_contain", "")
    R.gate("U13", "Disclaimer", not must or must.lower() in desc.lower(), "present" if must.lower() in desc.lower() else "missing", f"contains '{must}'")

    # ---- Tags ----
    low = [t.lower() for t in tags]
    rivals = {v.get("channel", "").lower() for v in comp if v.get("channel")}
    topic = set(words(title + " " + kw))  # the subject itself (Nvidia on a video about Nvidia) is fine
    stolen = [t for t in tags if t.lower() in rivals and not set(words(t)) <= topic]
    R.gate("U14", "Tags", 8 <= len(tags) <= 15 and tag_cost(tags) <= 450 and len(set(low)) == len(low),
           f"{len(tags)} tags, {tag_cost(tags)}/500", "8-15, unique, <= 450 of 500 (YouTube counts quotes and commas)")
    R.gate("U14b", "First tag is the main keyword", bool(low) and kw.lower() == low[0], low[0] if low else "-", kw)
    R.gate("U14c", "No other channel's name as a tag", not stolen, ", ".join(stolen) or "none", "misleading metadata breaks the spam policy")

    # ---- Settings ----
    R.gate("U15", "Category set for the channel", bool(up.get("category_id")), up.get("category_id", "missing"), "seo.yaml upload.category_id")
    ac = pub.get("altered_content")
    R.gate("U16", "Altered or synthetic content decided", isinstance(ac, dict) and isinstance(ac.get("value"), bool) and len(ac.get("reason", "")) > 10,
           json.dumps(ac) if ac else "missing", "publish.json altered_content {value, reason}: true when a realistic scene could be taken for real footage",
           ["Decide altered_content (docs/21 section 5): 3D or AI scenes that look real = true; charts, maps, labelled reconstructions = false"])
    R.gate("U17", "Playlist chosen", (pub.get("playlist") or up.get("default_playlist")) in [p["title"] for p in seo.get("playlists", [])],
           pub.get("playlist") or up.get("default_playlist") or "missing", "a playlist title from seo.yaml")
    R.gate("U18", "Pinned-comment question", len(pub.get("pinned_question", "")) > 15, pub.get("pinned_question", "missing")[:60],
           "publish.json pinned_question: one open question that viewers can answer (starts the comments)", blocker=False)
    sl = up.get("slots_et") or up.get("slots_utc", [])
    R.gate("U19", "Publish slots set", bool(sl), ", ".join(sl) + (" ET" if up.get("slots_et") else " UTC") if sl else "missing", "seo.yaml upload.slots_et (US Eastern)")

    # ---- Files ----
    if thumb:
        w, h = png_or_jpg_size(thumb)
        size = Path(thumb).stat().st_size
        R.gate("U20", "Thumbnail file", (w, h) == (1280, 720) and size < 2 * 1024 * 1024, f"{w}x{h}, {size // 1024} KB", "1280x720, < 2 MB (API limit)")
    if srt:
        n, end = srt_end(srt)
        dur = None
        if mp4:
            try:
                dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp4]).strip())
            except Exception:
                dur = None
        ok = n >= 20 and (dur is None or abs(dur - end) < 30)
        R.gate("U21", "Captions cover the video", ok, f"{n} cues, last at {end:.0f} s" + (f" of {dur:.0f} s" if dur else ""), ">= 20 cues, ends within 30 s of the video end")
    meta = {"snippet": {"title": title, "description": desc, "tags": tags, "categoryId": up.get("category_id", "27"),
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True,
                       "license": up.get("license", "youtube"), "publicStatsViewable": True,
                       "containsSyntheticMedia": bool((ac or {}).get("value"))},
            "recordingDetails": {"recordingDate": datetime.now(timezone.utc).strftime("%Y-%m-%dT00:00:00Z")}}
    if pub.get("localizations"):
        meta["localizations"] = pub["localizations"]
        bad_loc = [k for k, v in pub["localizations"].items() if not v.get("title") or len(v["title"]) > 100 or len(v.get("description", "").encode()) > 5000]
        R.gate("U22", "Translated titles valid", not bad_loc, ", ".join(bad_loc) or f"{len(pub['localizations'])} languages", "title <= 100 chars, description <= 5000 bytes")
    return R, meta, pub, up


CHECKLIST = """# Studio steps for {title}

YouTube has no API for these. Do them in YouTube Studio > Content > the video, in this order. Tick them in
published.json `manual` (golive.py refuses to publish until the ones marked * are ticked).

1. * checks_clear: Details > Checks: copyright and ad suitability both say "No issues found". Wait for the
   check to finish (up to 30 min after HD processing). A claim = do not publish; tell the producer.
2. * end_screen: Editor > End screen: "Best for viewer" video element + Subscribe element, over the last 15-20 s
   (the end card in our render leaves that space free). Use the template "Ours" after the first time.
3. * cards: Editor > Cards: 1-2 cards at the re-hook moments ({cards}) to {next}. Never in the first 30 s.
4. * test_compare (write "unavailable <date>" while Studio says the channel needs more history): Details > Thumbnail > Test & Compare: upload the 3 thumbnail variants (build thumbs/), and the
   2 alternative titles if title testing is offered: {alts}.
5. pinned_comment: after golive.py posts the comment, open Comments, find it, three dots > Pin.
6. ad_breaks (only once the channel is in YPP): Details > Monetization > Ad breaks: mid-rolls at the chapter
   starts only ({chapters}); none inside a sentence.
7. settings_once: Details > Show more: Allow automatic chapters OFF (ours are written), Featured places OFF,
   Automatic concepts OFF, Allow embedding ON, Publish to subscriptions feed and notify ON,
   Shorts remixing ON (free reach), Comments ON with "Hold potentially inappropriate for review".
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vdir"), ap.add_argument("--thumb"), ap.add_argument("--srt"), ap.add_argument("--mp4")
    a = ap.parse_args()
    vdir = Path(a.vdir)
    R, meta, pub, up = check(vdir, a.thumb, a.srt, a.mp4)
    R.write(vdir)
    (vdir / "build/upload-meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n")
    stamps = re.findall(r"^((?:\d+:)?\d{1,2}:\d{2}) ", meta["snippet"]["description"], re.M)
    (vdir / "build/upload-checklist.md").write_text(CHECKLIST.format(
        title=pub["title"], alts=" / ".join(pub.get("title_tests", [])) or "-", next=pub.get("next_video") or "the best related video",
        cards=", ".join(stamps[2:4]) or "the middle chapters", chapters=", ".join(stamps[1:]) or "-"))
    sys.exit(0 if R.passed else 1)


if __name__ == "__main__":
    main()
