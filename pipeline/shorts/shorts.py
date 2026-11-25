"""Shorts planner (docs/22): what to make next, a ready folder for it, and the posting calendar.

Usage:
  python3 pipeline/shorts/shorts.py next <channel>                       # next format + hook type + look (least recently used)
  python3 pipeline/shorts/shorts.py new <channel> <slug> [--parent <long video id>] [--format <id>] [--hook <type>]
  python3 pipeline/shorts/shorts.py calendar <channel>                   # Shorts vs long uploads, next free slots
  python3 pipeline/shorts/shorts.py candidates <channel> <long video id> # moments of a long video that can stand alone

Rules live in channels/<channel>/shorts.yaml (formats, hook types, length band, cadence, benchmark channels); the
gates in pipeline/review/short_gates.py enforce them. Nothing here is channel-specific: a new channel only needs its
own shorts.yaml (template: channels/candidates/<name>.shorts.yaml).
"""
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
LOOK_VARIANTS = {  # pipeline/render/src/film/look.ts
    "accent": ["marker", "cyan", "orange", "lime"], "paper": ["newsprint", "slate", "kraft"],
    "chapter": ["numeral", "slate", "band"], "ledger": ["stamps", "tally"], "number": ["center", "split", "tag"],
    "kinetic": ["slam", "focus", "type"], "photo": ["print", "plate"], "grade": ["neutral", "warm", "cool", "mono"],
}


def cfg(ch):
    p = ROOT / "channels" / ch / "shorts.yaml"
    if not p.exists():
        sys.exit(f"channels/{ch}/shorts.yaml missing: copy channels/candidates/<name>.shorts.yaml and fill it (docs/22 section 5)")
    return yaml.safe_load(p.read_text()) or {}


def shorts_of(ch):
    d = ROOT / "videos" / ch / "shorts"
    out = [x for x in d.iterdir() if (x / "short.json").exists()] if d.exists() else []
    return sorted(out, key=lambda x: int(re.match(r"(\d+)", x.name).group(1)) if re.match(r"\d+", x.name) else 0)


def jload(p, d=None):
    return json.loads(Path(p).read_text()) if Path(p).exists() else d


def h(s):
    return int(hashlib.sha1(s.encode()).hexdigest(), 16)


def next_choice(ch, slug=""):
    """Least recently used format and hook type, and a look that changes >= 5 of 8 slots from the last Short."""
    c, done = cfg(ch), shorts_of(ch)
    metas = [jload(d / "short.json", {}) for d in done]
    fmts = [f["id"] for f in c.get("formats", [])]
    last_used = {f: max([i for i, m in enumerate(metas) if m.get("format") == f], default=-1) for f in fmts}
    fmt = min(fmts, key=lambda f: (last_used[f], h(slug + f) % 97)) if fmts else None
    hooks = c.get("hook_types", ["number", "question", "contrast", "mid-action", "claim"])
    lh = {k: max([i for i, m in enumerate(metas) if m.get("hook_type") == k], default=-1) for k in hooks}
    fdef = next((f for f in c.get("formats", []) if f["id"] == fmt), {})
    pref = [k for k in fdef.get("hooks", []) if k in hooks] or hooks
    hook = min(pref, key=lambda k: (lh[k], h(slug + k) % 89))
    prev = (jload(done[-1] / "shots.json", {}) or {}).get("look", {}) if done else {}
    look, seed = {}, h(slug or str(len(done)))
    keys = list(LOOK_VARIANTS)
    change = set(sorted(keys, key=lambda k: h(f"{seed}{k}"))[:6])  # 6 of 8 slots change: G12 / S8d need >= 4
    for k in keys:
        opts = LOOK_VARIANTS[k]
        old = prev.get(k)
        cand = [o for o in opts if o != old] if k in change else opts
        look[k] = cand[seed % len(cand)] if k in change or not old else old
        seed //= 7
    return fmt, hook, look, fdef


def cmd_next(ch):
    fmt, hook, look, fdef = next_choice(ch)
    print(json.dumps({"format": fmt, "hook_type": hook, "look": look, "beats": fdef.get("beats", [])}, indent=1))


SCRIPT = """# Short {num}: {slug}

Status: draft. Format: {fmt} ({fname}). Hook type: {hook}. Parent: {parent}.
Target: {lo}-{hi} s, about {wlo}-{whi} words. Narration only is read by the voice; lines in [brackets] are visual cues.
Rules: docs/22 section 3. First sentence <= 14 words with the number, name or conflict. No greeting, no "did you know",
no subscribe line. The last line runs back into the first (loop). Every number has a row in sources.md.

---

## Short

{beats}
"""


def cmd_new(ch, slug, parent=None, fmt=None, hook=None):
    c = cfg(ch)
    done = shorts_of(ch)
    n = (int(re.match(r"(\d+)", done[-1].name).group(1)) + 1) if done else 1
    f2, h2, look, fdef = next_choice(ch, slug)
    fmt, hook = fmt or f2, hook or h2
    fdef = next((f for f in c.get("formats", []) if f["id"] == fmt), fdef)
    d = ROOT / "videos" / ch / "shorts" / f"{n:03d}-{slug}"
    if d.exists():
        sys.exit(f"{d} exists")
    d.mkdir(parents=True)
    pdir = ROOT / "videos" / ch / parent if parent else None
    if pdir and not pdir.exists():
        sys.exit(f"parent {pdir} not found")
    lo, hi = c.get("length_s", [20, 58])
    beats = "\n\n".join(f"[{b}]" for b in fdef.get("beats", ["hook", "build", "payoff", "loop line"]))
    (d / "script.md").write_text(SCRIPT.format(num=n, slug=slug, fmt=fmt, fname=fdef.get("name", ""), hook=hook, parent=parent or "none (standalone)",
                                               lo=lo, hi=hi, wlo=int(lo * 2.6), whi=int(hi * 3.0), beats=beats))
    (d / "short.json").write_text(json.dumps({"format": fmt, "hook_type": hook, "parent": parent, "topic": None if parent else slug,
                                              "moment": "", "loop": "", "series": None}, indent=1) + "\n")
    (d / "shots.json").write_text(json.dumps({"format": "short", "look": look, "hook": {"text": "", "to": 2.6},
                                              "captions": {"map": {}, "hi": []}, "music": [{"at": "", "track": fdef.get("music", "pulse"), "role": "hook"}],
                                              "shots": []}, indent=1) + "\n")
    (d / "publish.json").write_text(json.dumps({"title": "", "keyword": "", "description": "", "hashtags": c.get("hashtags", [])[:1],
                                                "related_video": "", "tags": [], "altered_content": {"value": False, "reason": ""}}, indent=1) + "\n")
    for f in ("sources.md", "assets.json"):
        if pdir and (pdir / f).exists():
            shutil.copy(pdir / f, d / f)  # the Short reuses the parent's research and picked assets; prune unused rows
    if not (d / "sources.md").exists():
        (d / "sources.md").write_text("| Claim | Source |\n|---|---|\n")
    print(f"created {d.relative_to(ROOT)}: format {fmt}, hook {hook}, look {look}")


def cmd_calendar(ch):
    c = cfg(ch)
    cad = c.get("cadence", {})
    now = datetime.now(timezone.utc)
    cut = now - timedelta(days=30)

    def when(p):
        t = p.get("publish_at") or p.get("uploaded_at")
        return datetime.fromisoformat(t.replace("Z", "+00:00")) if t else None
    shorts = [w for w in (when(jload(d / "published.json", {}) or {}) for d in shorts_of(ch)) if w and w >= cut]
    longs = [w for w in (when(jload(p, {})) for p in (ROOT / "videos" / ch).glob("*/published.json")) if w and w >= cut]
    lo, hi = cad.get("per_month", [4, 10])
    share = len(shorts) / max(1, len(shorts) + len(longs))
    print(f"{ch}: {len(shorts)} Shorts and {len(longs)} long videos in the last 30 days (Shorts {share:.0%} of uploads)")
    print(f"target {lo}-{hi} Shorts a month, at most {cad.get('max_share', 0.55):.0%} of uploads; room for {max(0, hi - len(shorts))} more")
    sys.path.insert(0, str(ROOT / "pipeline/publish"))
    import metadata
    t, slots = now + timedelta(hours=cad.get("min_gap_hours", 20)), []
    for _ in range(4):
        s = metadata.next_slot(cad.get("slots_utc", []), t)
        if not s:
            break
        slots.append(s.strftime("%a %Y-%m-%d %H:%M UTC"))
        t = s + timedelta(minutes=1)
    print("next Short slots: " + (", ".join(slots) or "none: set shorts.yaml cadence.slots_utc"))
    unl = [d.name for d in sorted((ROOT / "videos" / ch).glob("[0-9]*")) if (d / "published.json").exists()
           and not any((jload(s / "short.json", {}) or {}).get("parent") == d.name for s in shorts_of(ch))]
    print("long videos with no Short yet: " + (", ".join(unl) or "none"))


def cmd_candidates(ch, parent):
    """Moments that can stand alone: script lines with a number, a name or a turn, scored by how much they carry."""
    p = ROOT / "videos" / ch / parent / "script.md"
    say = [l.strip() for l in p.read_text().splitlines() if l.strip() and not l.startswith(("#", "[", "Status", "Target", "Lines", "Every", "---"))]
    rows = []
    for i, l in enumerate(say):
        s = 0
        s += 3 if re.search(r"\b(billion|million|percent|thousand|\d)", l, re.I) else 0
        s += 2 if re.search(r"\b(but|instead|never|only|secret|strange|nobody|wrong|mistake|first|last)\b", l, re.I) else 0
        s += 2 if "?" in l else 0
        s += 1 if len(l.split()) <= 22 else 0
        rows.append((s, i, l))
    for s, i, l in sorted(rows, key=lambda r: -r[0])[:15]:
        print(f"{s}  line {i:3d}: {l[:140]}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "next":
        cmd_next(a[1])
    elif a[0] == "new":
        kw = {k.lstrip("-"): v for k, v in zip(a[3::2], a[4::2])}
        cmd_new(a[1], a[2], kw.get("parent"), kw.get("format"), kw.get("hook"))
    elif a[0] == "calendar":
        cmd_calendar(a[1])
    elif a[0] == "candidates":
        cmd_candidates(a[1], a[2])
    else:
        sys.exit(__doc__)
