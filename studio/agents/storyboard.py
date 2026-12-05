"""Storyboard agent: turns the [visual cues] of an approved script.md into
  - storyboard.json  ordered shot plan (anchor phrase, shot kind, text, search query), for the edit step
  - scout.json       the asset needs (image | video | logo) that pipeline/assets/scout.py searches for

Rules first: cue prefixes seen in every script so far ("Kinetic text:", "Map:", "Photo:", "Ledger:", ...) map to
shot kinds in Python. Only cues no rule matches go to the small model (storyboard.cue, complexity 1), one cue per
call, cached. The edit step (shots.json props and asset picks from the scout sheets) is not automated yet.
"""
import json
import re
from pathlib import Path

from studio.agents.topics import slugify

RULES = [  # (regex on the cue prefix, kind, media for scout or None)
    (r"^(kinetic( text)?|text on screen|key line|black|headline text|disclaimer)", "kinetic", None),
    (r"^(title card|chapter|end card)", "chapter", None),
    (r"^(number|counter|clock|big number)", "number", None),
    (r"^(map( animation)?|globe)", "map", None),
    (r"^(ledger)", "ledger", None),
    (r"^(document header|docket|memo|press release|court filing)", "docket", None),
    (r"^(quote( card)?)", "quote", None),
    (r"^(timeline|calendar)", "timeline", None),
    (r"^(bar chart|bars?|comparison bars|ring chart|chart|grid)", "bars", None),
    (r"^(diagram|floor plan|cross-section|plan)", "plan", None),
    (r"^(split screen)", "photo", "image"),
    (r"^(line chart|stock line)", "line", None),
    (r"^(logo|two logos)", "logo", "logo"),
    (r"^(photo|archive photo|portrait|still)", "photo", "image"),
    (r"^(stock( footage)?|clip|footage|b-roll|archive footage|video)", "clip", "video"),
]

CUE = re.compile(r"^\[([^\]]+)\]\s*$")


def parse_cues(script_text):
    """[(anchor, cue)] where anchor = first words of the next narration paragraph."""
    lines = [l.strip() for l in script_text.splitlines()]
    out, pending = [], []
    for l in lines:
        m = CUE.match(l)
        if m:
            pending.append(m.group(1).strip())
        elif l and not l.startswith(("#", "Status:", "Target:", "Lines in", "Every number", "---")):
            anchor = " ".join(l.split()[:6])
            out += [(anchor, c) for c in pending]
            pending = []
    out += [("", c) for c in pending]
    return out


def rule_kind(cue):
    head = cue.split(":", 1)[0].strip().lower()
    for rx, kind, media in RULES:
        if re.match(rx, head):
            return kind, media
    return None, None


SKIP = re.compile(r"^(pause|beat|silence)\b", re.I)


def build(gw, video_dir, task_id=None, film_mode=False):
    """film_mode (channel edit.mode == film): unmatched cues describe the continuous 3D world (docs/18), so they
    become scene3d shots by rule, with no model call and no scout need."""
    d = Path(video_dir)
    cues = parse_cues((d / "script.md").read_text(encoding="utf-8"))
    shots, needs, ruled, modeled = [], {}, 0, 0
    for anchor, cue in cues:
        if SKIP.match(cue):
            continue
        kind, media = rule_kind(cue)
        if not kind and film_mode:
            kind, media = "scene3d", None
        text = cue.split(":", 1)[1].strip() if ":" in cue else cue
        search = text
        if kind:
            ruled += 1
        else:
            r = gw.run("storyboard.cue", f"Visual cue from a documentary script: \"{cue}\"\n"
                                         "Pick the shot kind. `text` = words shown on screen (empty for photo/clip). "
                                         "`search` = a short stock/archive search query for photo, clip or logo.", task_id=task_id).data
            kind, text, search = r["kind"], r.get("text") or text, r.get("search") or text
            media = {"photo": "image", "clip": "video", "logo": "logo"}.get(kind)
            modeled += 1
        shot = {"at": anchor, "kind": kind, "cue": cue, "text": text}
        if media:
            nid = slugify(search)[:40] or f"need-{len(needs) + 1}"
            if nid not in needs:
                needs[nid] = {"id": nid, "media": media, "q": [search[:80]], "note": cue[:120]}
            shot["need"] = nid
        shots.append(shot)
    (d / "storyboard.json").write_text(json.dumps({"shots": shots}, indent=1, ensure_ascii=False), encoding="utf-8")
    scout = d / "scout.json"
    if scout.exists():  # never overwrite needs the editor added; merge new ones in
        old = json.loads(scout.read_text())
        have = {n["id"] for n in old.get("needs", [])}
        old["needs"] += [n for k, n in needs.items() if k not in have]
        scout.write_text(json.dumps(old, indent=1, ensure_ascii=False), encoding="utf-8")
    else:
        scout.write_text(json.dumps({"needs": list(needs.values())}, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"shots": len(shots), "needs": len(needs), "by_rule": ruled, "by_model": modeled}
