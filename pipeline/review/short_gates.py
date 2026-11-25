"""Shorts gates (docs/22). A Short cannot be shown to the owner or uploaded until every blocker passes.

Usage:
  python3 pipeline/review/short_gates.py plan    <shortDir> <publicDir>              # before render
  python3 pipeline/review/short_gates.py render  <shortDir> <publicDir> <short.mp4>  # after render (+ review sheet)
  python3 pipeline/review/short_gates.py publish <shortDir> [--srt captions.srt]      # metadata, cadence, link to the long video
  python3 pipeline/review/short_gates.py final   <shortDir>                          # before the owner and the upload

A Short lives in videos/<channel>/shorts/<NNN-slug>/ with the same files as a long video (script.md, sources.md,
assets.json, shots.json with "format": "short", music.json, publish.json) plus short.json (format, hook type, parent
long video, loop line). The long-form gates that still make sense (licences, sources, sound, look, music variety,
design lint) run unchanged through gates.plan_gates; the gates that only fit a 10-minute film are replaced by the S
gates below. Every threshold and its source: docs/22-shorts-system.md.
Writes <shortDir>/build/review/<stage>.md and .json. Exit 1 = REJECTED.
"""
import argparse
import json
import re
import statistics as st
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "pipeline/audio"))
import gates as G  # noqa: E402

# Long-form gates that do not apply to a Short (replaced by S gates): lessons of long videos, topic (S0), cadence and hook density (S3),
# shot-type count and share (S3d/e), chapters, drops, cue count, length band, cold-open music length, the arc of a
# 10-minute score, 3D share of a film (S9), story clock density (S9).
LONG_ONLY = {"G0", "G3f", "G6f", "G9", "G1a", "G1b", "G1c", "G1d", "G1e", "G2a", "G2c", "G3d", "G6a", "G6b", "G6c", "G6d", "G8",
             "G11b", "G11d", "G14b", "G13a", "G10"}
REAL = {"photo", "clip", "scene3d", "map"}       # real pictures, footage, reconstructions, real geography
MOTION_HOOK = REAL | {"number", "plan", "docket", "headline", "line", "bars", "ledger"}
NUM_WORDS = re.compile(r"\b(hundred|thousand|million|billion|trillion|percent)\b", re.I)
GREETING = re.compile(r"^(hi|hey|hello|welcome|today|in this (video|short)|so,? today|let me tell you|did you know)\b", re.I)
CTA = re.compile(r"\b(subscribe|smash|like (this|the) video|comment below|hit the bell|follow for)\b", re.I)


def channel_of(sdir):
    return sdir.resolve().parent.parent.name


def cfg_of(sdir):
    p = ROOT / "channels" / channel_of(sdir) / "shorts.yaml"
    return yaml.safe_load(p.read_text()) or {} if p.exists() else {}


def num(d):
    m = re.match(r"(\d+)", d.name)
    return int(m.group(1)) if m else 0


def siblings(sdir):
    """Earlier Shorts of the same channel, oldest first."""
    me = sdir.resolve()
    return sorted([d for d in me.parent.iterdir() if d.is_dir() and d.resolve() != me and (d / "short.json").exists() and num(d) < num(me)], key=num)


def jload(p, default=None):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else default


def drop_long_only(R):
    R.rows = [r for r in R.rows if r["id"] not in LONG_ONLY]
    R.fixes = [f for f in R.fixes if not any(f.startswith(f"[{g}]") for g in LONG_ONLY)]


# ---------------------------------------------------------------- plan

def plan_gates(sdir, pub):
    R = G.plan_gates(sdir, pub)  # licences, sources, relevance, sound, music, look, design lint
    drop_long_only(R)
    R.stage = "plan"
    cfg = cfg_of(sdir)
    plan = jload(pub / "plan.json")
    edit = jload(sdir / "shots.json")
    meta = jload(sdir / "short.json", {})
    shots = plan["shots"]
    lens = [s["to"] - s["from"] for s in shots]
    end = plan["narrationEnd"]
    runtime = sum(lens)

    R.gate("S-format", "shots.json is a Short", edit.get("format") == "short" and plan.get("format") == "short", edit.get("format", "missing"), '"format": "short"')

    # S0 the idea is proven: cut from a long video whose topic passed G9, or a standalone idea that passed shortstopic.
    parent = meta.get("parent")
    if parent:
        pdir = sdir.resolve().parent.parent / parent
        pp = jload(pdir / "publish.json", {})
        tp = ROOT / "research/topics" / (pp.get("topic") or re.sub(r"^\d+-", "", parent)) / "data.json"
        sc = (jload(tp, {}) or {}).get("score", {})
        R.gate("S0", "Idea proven (parent long video's topic)", pdir.exists() and sc.get("high_potential") is True,
               f"{parent}: " + ("high potential" if sc.get("high_potential") else "topic not proven" if sc else "no topic research"),
               "parent passed G9, or a standalone idea with research/shorts-topics/<slug> >= 70",
               ["Pick a moment from a proven long video, or run Research mode shortstopic"], blocker=pdir.exists())
    else:
        d = jload(ROOT / "research/shorts-topics" / meta.get("topic", "-") / "data.json", {})
        R.gate("S0", "Idea proven (standalone Short)", (d or {}).get("score", 0) >= 70, f"{(d or {}).get('score', 'no research')}/100",
               ">= 70 (research.py shortstopic)", ["short.json topic: run Research mode shortstopic with 2-4 queries"])

    # S1 length: 30-60 s Shorts have the best median in the space data (Revid 2026); the channel sets its band.
    lo, hi = cfg.get("length_s", [20, 58])
    R.gate("S1", "Length in the channel band", lo <= end <= hi and plan["duration"] <= 175,
           f"{end:.1f} s narration", f"{lo}-{hi} s (shorts.yaml length_s), hard cap 175 s",
           ["Cut lines that do not move the story" if end > hi else "Add the missing payoff beat"])

    # S2 hook: the swipe decision falls in the first 1-2 s (1of10, Shortimize 2026).
    words = [w for s in jload(sdir / "build/timeline.json")["sections"] for w in s["words"]]
    R.gate("S2a", "Voice starts at once", plan["firstWord"] <= 0.3, f"first word at {plan['firstWord']:.2f} s", "<= 0.3 s")
    R.gate("S2b", "Hook picture moves or shows the subject", shots[0]["kind"] in MOTION_HOOK, shots[0]["kind"],
           "photo, clip, 3D, map or a number/document graphic; never a title card, logo or kinetic text alone",
           ["Open on the real subject or the number"])
    hook = (edit.get("hook") or {}).get("text", "")
    R.gate("S2c", "Hook line readable on mute", 2 <= len(hook.split()) <= 7, f"'{hook}'" if hook else "missing",
           "shots.json hook.text, 2-7 words (the topic on mute)")
    body = (sdir / "script.md").read_text().split("\n## ", 1)[-1].split("\n", 1)[-1]  # narration starts at the first section
    script_lines = [l.strip() for l in body.splitlines() if l.strip() and not l.strip().startswith(("#", "[", ">"))]
    first = re.split(r"(?<=[.?!])\s", script_lines[0])[0] if script_lines else ""
    R.gate("S2d", "First sentence is short and concrete", 0 < len(first.split()) <= 14 and not GREETING.search(first),
           f"{len(first.split())} words: '{first[:60]}'", "<= 14 words, a number, name or conflict; no greeting or 'did you know'")
    R.gate("S2e", "First visual change", len(shots) > 1 and shots[1]["from"] <= 1.6, f"{shots[1]['from']:.1f} s" if len(shots) > 1 else "none", "<= 1.6 s")

    # S3 pace: something changes every 1-2 s (Shortimize); measured outliers in research/shorts/<channel>.
    med = st.median(lens)
    R.gate("S3a", "Median shot length", 0.9 <= med <= 2.6, f"{med:.2f} s", "0.9-2.6 s")
    slow = [s for s in shots if s["to"] - s["from"] > (5.5 if s["kind"] in {"scene3d", "map", "line", "bars", "plan"} else 4.0)]
    R.gate("S3b", "No shot holds too long", not slow, f"{len(slow)} too long", "<= 4 s (3D, map, chart <= 5.5 s)",
           [f"{s['id']} ({s['kind']}) holds {s['to'] - s['from']:.1f} s: split it" for s in slow])
    flash = [s for s in shots if s["to"] - s["from"] < 0.5]
    R.gate("S3c", "No flash frames", not flash, f"{len(flash)} under 0.5 s", ">= 0.5 s", [f"{s['id']}: {s['to'] - s['from']:.2f} s" for s in flash])
    kinds = [s["kind"] for s in shots]
    R.gate("S3d", "Shot types", len(set(kinds)) >= 4, f"{len(set(kinds))}", ">= 4")
    share = {k: sum(l for s, l in zip(shots, lens) if s["kind"] == k) / runtime for k in set(kinds)}
    topk = max(share.items(), key=lambda kv: kv[1])
    R.gate("S3e", "No type dominates", topk[1] <= 0.45 or topk[0] in REAL, f"{topk[0]} {topk[1]:.0%}", "<= 45% (real footage may lead)")

    # S4 captions: on-screen words are the main layer on mute.
    caps = plan.get("captions") or []
    covered = sum(c["to"] - c["from"] for c in caps)
    longcap = [c["t"] for c in caps if len(c["t"].split()) > 3 and not c.get("hi")]
    spelled = sorted({c["t"] for c in caps if NUM_WORDS.search(c["t"])})
    R.gate("S4a", "Captions cover the voice", caps and covered >= 0.85 * end, f"{len(caps)} cards, {covered / max(end, 1):.0%} of narration", ">= 85%")
    R.gate("S4b", "Caption cards are short", not longcap, f"{len(longcap)} over 3 words", "<= 3 words", longcap[:5])
    R.gate("S4c", "Numbers shown as figures", not spelled, ", ".join(spelled[:4]) or "ok", "every spoken number mapped (shots.json captions.map)",
           [f"captions.map: \"{t.lower()}\": \"<figure>\"" for t in spelled[:5]])

    # S5 real look (owner 2026-11-25: must look real, not AI-made): real pictures carry the Short.
    real = sum(l for s, l in zip(shots, lens) if s["kind"] in REAL) / runtime
    kin = sum(l for s, l in zip(shots, lens) if s["kind"] == "kinetic") / runtime
    need = cfg.get("real_share", 0.5)
    R.gate("S5a", "Real pictures carry the Short", real >= need, f"{real:.0%} photo/clip/3D/map", f">= {need:.0%} (shorts.yaml real_share)",
           ["Swap text cards for the real photo, footage, document or reconstruction"])
    R.gate("S5b", "Little text-only screen time", kin <= 0.2, f"{kin:.0%} kinetic", "<= 20%")

    # S6 ending: the last line hands back to the first (loop), no end card, no begging.
    last = shots[-1]
    R.gate("S6a", "No end card or outro", not any(s["kind"] in ("endcard", "chapter") for s in shots) and last["kind"] != "logo" and plan["duration"] - end <= 0.6,
           f"tail {plan['duration'] - end:.1f} s, last shot {last['kind']}", "no endcard or chapter, no logo at the end, <= 0.6 s after the last word")
    R.gate("S6b", "Loop line planned", len(meta.get("loop", "")) > 10, meta.get("loop", "missing")[:60],
           "short.json loop: how the last line runs back into the first")
    R.gate("S6c", "Fast ending", last["to"] - last["from"] <= 3.0, f"last shot {last['to'] - last['from']:.1f} s", "<= 3 s")
    beg = [l for l in script_lines if CTA.search(l)]
    R.gate("S6d", "No subscribe or like requests", not beg, f"{len(beg)} lines", "0 (a CTA costs retention; the related-video link does the work)", beg[:3])

    # S10 no repeated picture or effect take (long-form G3f/G6f, adapted): the last shot may return to the first
    # picture on purpose (the loop); a 40 s Short has too few effects for G6f's share rule.
    edit_by = {(x.get("id") or f"s{i + 1:03d}"): x for i, x in enumerate(edit["shots"])}
    key = lambda s: (edit_by.get(s["id"], {}).get("props") or {}).get("img") or (edit_by.get(s["id"], {}).get("props") or {}).get("video")  # noqa: E731
    seen, rep = {}, []
    for i, s in enumerate(shots):
        k = key(s)
        if s["kind"] in ("photo", "clip") and isinstance(k, str):
            if k in seen and not (i == len(shots) - 1 and seen[k] == 0):
                rep.append(f"{s['id']} repeats {k}")
            seen.setdefault(k, i)
    R.gate("S10a", "No picture repeated (except the loop shot)", not rep, f"{len(rep)} repeats", "0", rep)
    fx, last_at, frep = sorted(plan["sfx"], key=lambda x: x["at"]), {}, []
    for x in fx:
        k2 = f"{x['id']}-{x.get('v', 0)}"
        if x["at"] - last_at.get(k2, -99) < 20:
            frep.append(f"{k2}@{x['at']:.1f}s")
        last_at[k2] = x["at"]
    R.gate("S10b", "No effect take repeated within 20 s", not frep, f"{len(frep)}", "0", frep + (["Run the Sound library workflow (5 takes per id)"] if frep else []))

    # S7 voice pace: tight, never rushed.
    wps = len(words) / max(end, 1)
    R.gate("S7", "Voice pace", 2.4 <= wps <= 3.6, f"{wps * 60:.0f} words/min", "145-215 words/min")

    # S8 no repetition between Shorts (owner rule 2026-11-20 + YouTube inauthentic-content policy 2026-07-16).
    prev = siblings(sdir)
    if prev:
        p = jload(prev[-1] / "short.json", {})
        R.gate("S8a", "Format differs from the previous Short", meta.get("format") != p.get("format"), f"{meta.get('format')} after {p.get('format')}",
               "a different shorts.yaml format than the last Short", ["Pick the least recently used format (shorts.py next)"])
        R.gate("S8b", "Hook type differs from the previous Short", meta.get("hook_type") != p.get("hook_type"), f"{meta.get('hook_type')} after {p.get('hook_type')}", "different")
        sys.path.insert(0, str(ROOT / "pipeline/audio"))
        import music as M  # noqa: E402
        mine = M.video_songs(sdir)
        recent = {s for d in prev[-3:] for _, s in M.video_songs(d)}
        clash = [s for _, s in mine if s in recent]
        R.gate("S8c", "Songs not used by the last 3 Shorts", not clash, ", ".join(clash) or "fresh", "0 shared", ["music.py pick --force"])
        opens = [G.look_of(d) for d in prev[-1:]]
        mylook = G.look_of(sdir)
        same = [k for k in mylook if opens and mylook[k] == opens[0].get(k)]
        R.gate("S8d", "Look differs from the previous Short", len(same) * 2 <= len(mylook), f"{len(mylook) - len(same)}/{len(mylook)} slots differ", ">= 50%")
        seq = lambda pl: [s["kind"] for s in pl["shots"][:4]]  # noqa: E731
        pplan = jload(prev[-1] / "build/review/plan-shots.json")
        R.gate("S8e", "Opening shot sequence is new", not pplan or seq(plan) != pplan, " > ".join(seq(plan)), "first 4 shot types differ from the previous Short")
    (sdir / "build/review").mkdir(parents=True, exist_ok=True)
    (sdir / "build/review/plan-shots.json").write_text(json.dumps([s["kind"] for s in shots[:4]]))

    # S9 channel signature carried into the Short (Minute Zero: the story clock, a real 3D model when the case has one).
    if plan.get("theme") == "casefile":
        R.gate("S9a", "Story clock on screen", len(plan.get("clock") or []) >= 1 and plan["clock"][0]["from"] <= 3, f"{len(plan.get('clock') or [])} stamps", ">= 1, first <= 3 s")
        n3 = sum(1 for s in shots if s["kind"] == "scene3d")
        R.gate("S9b", "3D reconstruction in the Short", n3 >= 1, f"{n3} scene3d", ">= 1 when the parent video has a set", blocker=bool(parent and (sdir.resolve().parent.parent / parent / "sets").exists()))
    return R


# ---------------------------------------------------------------- render

def render_gates(sdir, pub, mp4):
    R = G.Report("render")
    plan = jload(pub / "plan.json")
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,r_frame_rate,codec_type:format=duration", "-of", "json", str(mp4)]))
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    dur = float(probe["format"]["duration"])
    end = plan["narrationEnd"]
    R.gate("SR1", "Vertical format", v["width"] == 1080 and v["height"] == 1920 and v["r_frame_rate"] == "30/1", f"{v['width']}x{v['height']} {v['r_frame_rate']}", "1080x1920 30fps")
    R.gate("SR2", "Counts as a Short", dur <= 179, f"{dur:.1f} s", "<= 3:00 (vertical)")
    frz = G.ff(["-i", str(mp4), "-vf", "freezedetect=n=0.002:d=1.0", "-an"])
    frozen = [(float(a), float(b)) for a, b in re.findall(r"freeze_start: ([\d.]+)[\s\S]*?freeze_end: ([\d.]+)", frz)]
    R.gate("SR3", "No frozen picture", not frozen, f"{len(frozen)} freezes", "none >= 1.0 s", [f"static {a:.1f}-{b:.1f} s" for a, b in frozen])
    blk = G.ff(["-i", str(mp4), "-vf", "blackdetect=d=0.2:pix_th=0.08", "-an"])
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", blk)
    R.gate("SR4", "No black frames (the first frame is the cover in the feed)", not blacks, f"{len(blacks)}", "0", [f"black {a}-{b} s" for a, b in blacks])
    loud = G.ff(["-i", str(mp4), "-vn", "-af", "ebur128=peak=true"])
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)[-1])
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", loud)
    tp = float(tp[-1]) if tp else 0.0
    R.gate("SR5a", "Loudness", -15.0 <= I <= -13.0, f"{I} LUFS", "-14 +/- 1 LUFS")
    R.gate("SR5b", "True peak", tp <= -0.9, f"{tp} dBTP", "<= -1 dBTP")
    sil = G.ff(["-i", str(mp4), "-vn", "-af", "silencedetect=n=-45dB:d=0.6"])
    gaps = [(float(a), float(b)) for a, b in re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", sil) if float(a) < end]
    R.gate("SR6", "No dead air", not gaps, f"{len(gaps)} gaps", "none >= 0.6 s", [f"silence {a:.1f}-{b:.1f} s" for a, b in gaps])
    sc = G.ff(["-i", str(mp4), "-vf", "scdet=threshold=8", "-an"])
    cuts = len(re.findall(r"lavfi\.scd\.time", sc))
    R.gate("SR7", "Measured visual change rate", cuts / (end / 60) >= 25, f"{cuts / (end / 60):.0f}/min", ">= 25 per minute")
    G.mix_gates(R, sdir, pub, mp4.parent / "music.wav")
    G.sfx_gates(R, sdir, pub, mp4.parent / "sfx.wav")
    sheet(sdir, plan, mp4)
    return R


def sheet(sdir, plan, mp4):
    """Every shot at 60 %, 8 per row, vertical, labelled: the input of the visual review."""
    from PIL import Image, ImageDraw, ImageFont
    import io
    out = sdir / "build/review"
    out.mkdir(parents=True, exist_ok=True)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 14)
    except Exception:
        font = ImageFont.load_default()
    shots = plan["shots"]
    tw, th, cols = 216, 384, 8
    rows = (len(shots) + cols - 1) // cols
    img = Image.new("RGB", (cols * tw, rows * (th + 40)), (15, 15, 15))
    d = ImageDraw.Draw(img)
    for i, s in enumerate(shots):
        t = s["from"] + (s["to"] - s["from"]) * 0.6
        fr = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={tw}:{th}",
                             "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True).stdout
        x, y = (i % cols) * tw, (i // cols) * (th + 40)
        try:
            img.paste(Image.open(io.BytesIO(fr)), (x, y))
        except Exception:
            pass
        d.text((x + 3, y + th + 3), f"{s['id']} {s['kind']} {s['from']:.1f}s", fill=(255, 212, 59), font=font)
        d.text((x + 3, y + th + 20), s.get("shows", "")[:30], fill=(220, 220, 220), font=font)
    img.save(out / "sheet-01.jpg", quality=80)


# ---------------------------------------------------------------- publish

def published_shorts(chdir, days=30):
    out = []
    for d in (chdir / "shorts").glob("*/published.json") if (chdir / "shorts").exists() else []:
        p = jload(d)
        t = p.get("publish_at") or p.get("uploaded_at")
        if t:
            out.append(datetime.fromisoformat(t.replace("Z", "+00:00")))
    longs = []
    for d in chdir.glob("*/published.json"):
        p = jload(d)
        t = p.get("publish_at") or p.get("uploaded_at")
        if t:
            longs.append(datetime.fromisoformat(t.replace("Z", "+00:00")))
    cut = datetime.now(timezone.utc) - timedelta(days=days)
    return [t for t in out if t >= cut], [t for t in longs if t >= cut]


def describe(sdir, pub, parent_url):
    """Short description: hook sentence with the keyword, the full story, sources, credits, 1-2 hashtags."""
    import describe as D
    lines = [pub.get("description", "").strip()]
    if parent_url:
        lines += ["", f"Full story: {parent_url}"]
    src = D.sources_of(sdir) if (sdir / "sources.md").exists() else []
    if src:
        lines += ["", "Sources"] + [f"{c}: {u}" for c, u in src[:8]]
    cred = D.credits_of(sdir)
    if cred:
        lines += ["", "Credits", cred]
    tags = " ".join(pub.get("hashtags", []))
    if tags:
        lines += ["", tags]
    return "\n".join(lines).strip()


def publish_gates(sdir, srt=None):
    sys.path.insert(0, str(ROOT / "pipeline/publish"))
    R = G.Report("upload")
    cfg = cfg_of(sdir)
    pub = jload(sdir / "publish.json", {})
    meta = jload(sdir / "short.json", {})
    chdir = sdir.resolve().parent.parent
    title, kw = pub.get("title", ""), pub.get("keyword", "")
    R.gate("SU1", "Title length", 15 <= len(title) <= 60, f"{len(title)} chars", "15-60 (shows in full over the Short)")
    R.gate("SU2", "Keyword in the title", bool(kw) and kw.lower().split()[0] in title.lower(), kw or "missing", "publish.json keyword, its main word in the title")
    bad = [c for c in "<>|" if c in title] + (["!"] if "!" in title else []) + re.findall(r"\b[A-Z]{6,}\b", title)
    R.gate("SU3", "Title is clean", not bad, ", ".join(bad) or "clean", "no < > | !, no shouting words")
    hooktext = (jload(sdir / "shots.json", {}).get("hook") or {}).get("text", "")
    R.gate("SU3b", "Title adds to the hook line", title.lower().strip(" .?") != hooktext.lower().strip(" .?"), "different" if title.lower() != hooktext.lower() else "same",
           "the title is not a copy of the on-screen hook (two chances to stop the scroll)")
    olds = [jload(d / "publish.json", {}).get("title", "") for d in siblings(sdir)[-10:]]
    w = lambda t: set(re.findall(r"[a-z0-9]+", t.lower())) - {"the", "a", "an", "of", "to", "in", "is", "and", "for", "on", "this", "that", "why", "how"}  # noqa: E731
    sim = max(((len(w(title) & w(o)) / max(1, len(w(title))), o) for o in olds if o), default=(0, ""))
    R.gate("SU4", "Title not a template of recent Shorts", sim[0] <= 0.5, f"{sim[0]:.0%} shared with '{sim[1][:40]}'", "<= 50% words shared with the last 10 Shorts")
    hts = pub.get("hashtags", [])
    R.gate("SU5", "Hashtags", 1 <= len(hts) <= 2 and all(h.startswith("#") and " " not in h for h in hts), " ".join(hts) or "none",
           "1-2 topic hashtags (Metricool 2026: Shorts with hashtags got ~10% fewer views; one topic tag keeps search)")
    d0 = pub.get("description", "")
    R.gate("SU6", "Description opens with the keyword", bool(kw) and kw.lower() in d0.lower()[:150], d0[:60] or "missing", "publish.json description: 1-2 sentences, keyword first 150 chars")
    ac = pub.get("altered_content")
    R.gate("SU7", "Altered or synthetic content decided", isinstance(ac, dict) and isinstance(ac.get("value"), bool), json.dumps(ac) if ac else "missing", "publish.json altered_content {value, reason}")
    src = (sdir / "sources.md").read_text() if (sdir / "sources.md").exists() else ""
    R.gate("SU8", "Sources", len(re.findall(r"https?://", src)) >= 1, f"{len(re.findall(r'https?://', src))} links", ">= 1 link in sources.md")
    # The bridge to the money: a Short sends viewers to the long video through the related-video link (AIR 2026:
    # 0.04% to 0.5% conversion with the link). Release a Short only when its long video is public.
    parent = meta.get("parent")
    ppub = jload(chdir / parent / "published.json", {}) if parent else {}
    rel = pub.get("related_video") or (ppub.get("url") if ppub else "")
    R.gate("SU9", "Related video is a public long video", bool(rel) and (not parent or ppub.get("privacy") == "public" or bool(ppub.get("publish_at"))),
           rel or "missing", "parent published (public or scheduled); set as Related video in Studio",
           ["Publish the long video first, or set publish.json related_video to the channel's best long video"], blocker=bool(parent))
    shorts30, longs30 = published_shorts(chdir)
    cad = cfg.get("cadence", {})
    mx, share = cad.get("per_month", [4, 10])[1], cad.get("max_share", 0.55)
    s_share = (len(shorts30) + 1) / max(1, len(shorts30) + 1 + len(longs30))
    R.gate("SU10", "Cadence: not too many Shorts", len(shorts30) + 1 <= mx and s_share <= share,
           f"{len(shorts30) + 1} Shorts / {len(longs30)} long in 30 days ({s_share:.0%})", f"<= {mx} a month and <= {share:.0%} of uploads (AIR 2026: > 55% hurts long-form)",
           ["Hold this Short for next month or publish a long video first"], blocker=True)
    if srt:
        n = len(re.findall(r"-->", Path(srt).read_text()))
        R.gate("SU11", "Caption file", n >= 3, f"{n} cues", ">= 3")
    desc = describe(sdir, pub, rel)
    R.gate("SU12", "Description size", 0 < len(desc.encode()) <= 5000 and "<" not in desc and ">" not in desc, f"{len(desc.encode())} bytes", "1-5000 bytes")
    up = (yaml.safe_load((chdir.parent.parent / "channels" / chdir.name / "seo.yaml").read_text()) or {}).get("upload", {})
    m = {"snippet": {"title": title, "description": desc, "tags": pub.get("tags", [])[:10], "categoryId": up.get("category_id", "27"),
                     "defaultLanguage": "en", "defaultAudioLanguage": "en"},
         "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True, "license": "youtube",
                    "publicStatsViewable": True, "containsSyntheticMedia": bool((ac or {}).get("value"))}}
    (sdir / "build").mkdir(exist_ok=True)
    (sdir / "build/description.txt").write_text(desc + "\n")
    (sdir / "build/upload-meta.json").write_text(json.dumps(m, indent=1, ensure_ascii=False) + "\n")
    (sdir / "build/upload-checklist.md").write_text(CHECKLIST.format(title=title, rel=rel or "the channel's best long video"))
    return R, m, pub, {"slots_utc": cad.get("slots_utc", []), "playlist": cfg.get("playlist")}


CHECKLIST = """# Studio steps for the Short "{title}"

YouTube has no API for these. Tick them in published.json `manual`.

1. * related_video: Studio > Content > Shorts > this Short > Details > Related video: {rel}
   (desktop only). This link is the bridge from the Short to the long video, where the money is.
2. * checks_clear: Details > Checks: copyright and ad suitability "No issues found" (a claimed Short over 1 min can be blocked).
3. pinned_comment: pin one question that the long video answers.
4. Reply to the first comments within the first hour.
"""


# ---------------------------------------------------------------- final

def final_gates(sdir):
    R = G.Report("final")
    for st_ in ("plan", "render"):
        p = jload(sdir / f"build/review/{st_}.json")
        R.gate(f"F-{st_}", f"{st_} gates passed", bool(p and p["pass"]), "pass" if p and p["pass"] else "missing/failed", "pass")
    v = jload(sdir / "review/visual.json")
    if not v:
        R.gate("F-visual", "Visual review done", False, "missing", "review/visual.json", ["Review build/review/sheet-01.jpg and the 720p preview (docs/22 section 7)"])
        return R
    fails = [s for s in v.get("shots", []) if s.get("verdict") != "pass"]
    R.gate("F-shots", "Every shot passes visual review", not fails, f"{len(fails)} failed", "0", [f"{s['id']}: {s.get('note', '')}" for s in fails])
    low = {k: x for k, x in v.get("scores", {}).items() if x < 8}
    R.gate("F-scores", "Craft scores", not low and v.get("scores"), json.dumps(v.get("scores")), "every axis >= 8/10 (hook, pace, captions, real look, sound, loop)")
    own = v.get("owner", {})
    R.gate("F-owner", "Owner approved the Short", str(own.get("video", "")).startswith("approved"), json.dumps(own) if own else "not recorded",
           "owner.video 'approved <date>' only after the owner says so")
    return R


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["plan", "render", "publish", "final"])
    ap.add_argument("sdir"), ap.add_argument("pub", nargs="?"), ap.add_argument("mp4", nargs="?")
    ap.add_argument("--srt")
    a = ap.parse_args()
    sdir = Path(a.sdir)
    if a.stage == "plan":
        rep = plan_gates(sdir, Path(a.pub))
    elif a.stage == "render":
        rep = render_gates(sdir, Path(a.pub), Path(a.mp4))
    elif a.stage == "publish":
        rep = publish_gates(sdir, a.srt)[0]
    else:
        rep = final_gates(sdir)
    rep.write(sdir)
    sys.exit(0 if rep.passed else 1)
