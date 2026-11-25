"""Animation craft (G16) and audience retention (G17) gates. Owner request 2026-11-25: the 3D animation must look
professional and the story must keep viewers watching. Rules and their sources: docs/23-craft-and-retention.md.

G16 reads shots.json camera moves (scene3d) and the sets; G17 reads script.md markers:
  <!-- stakes -->        what is at stake, said in the first ~15 s
  <!-- open: id -->     a question the viewer now wants answered (open loop)
  <!-- close: id -->    where that question is answered
  <!-- rehook -->        a section ending that turns the viewer toward the next question
"""
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

KILLERS = ["welcome back", "welcome to", "in this video", "before we begin", "before we start", "let's get started",
           "let's get into it", "hey guys", "subscribe", "like and subscribe", "smash that", "without further ado"]
GOODBYE = ["thanks for watching", "thank you for watching", "see you next time", "see you in the next", "goodbye", "bye for now"]


# ---------------- camera geometry ----------------
def cam_ends(cam):
    """(pos0, at0, pos1, at1) of a scene3d camera move."""
    o = cam.get("orbit")
    if o:
        c = o["center"]
        ps = []
        for d in o["deg"]:
            a = math.radians(d)
            ps.append([c[0] + o["radius"] * math.cos(a), c[1] + o["radius"] * math.sin(a), o["height"]])
        return ps[0], c, ps[1], c
    a = cam["from"]
    b = cam.get("to", a)
    return a["pos"], a["at"], b["pos"], b["at"]


def _d(p, q):
    return math.dist(p, q)


def scale_of(cam):
    p0, a0, p1, a1 = cam_ends(cam)
    mid = [(x + y) / 2 for x, y in zip(p0, p1)]
    at = [(x + y) / 2 for x, y in zip(a0, a1)]
    d = _d(mid, at) * 32 / max(10, cam.get("lens", 32))  # longer lens = tighter framing
    return "close" if d < 6 else "medium" if d < 20 else "wide"  # metres at a 32 mm lens: a person fills / reads / is a dot


def yaw(cam):
    p0, a0, p1, a1 = cam_ends(cam)
    return math.degrees(math.atan2(a0[1] - p0[1], a0[0] - p0[0])), math.degrees(math.atan2(a1[1] - p1[1], a1[0] - p1[0]))


def craft_gates(R, vdir, plan, edit, film):
    shots = [(s.get("id") or f"s{i + 1:03d}", s) for i, s in enumerate(edit["shots"])]
    by = {s["id"]: s for s in plan["shots"]}
    pos = {sid: i for i, (sid, _) in enumerate(shots)}
    s3 = [(sid, s) for sid, s in shots if s.get("kind") == "scene3d" and s.get("props", {}).get("cam")]
    if not s3:
        return
    dur = lambda sid: (by[sid]["to"] - by[sid]["from"]) if sid in by else 4.0
    # G16a: the camera always moves (a slow push, drift or orbit); a dead-still frame reads as a freeze
    still = []
    for sid, s in s3:
        cam = s["props"]["cam"]
        p0, a0, p1, a1 = cam_ends(cam)
        moved = _d(p0, p1) + _d(a0, a1) >= 0.3 or (cam.get("orbit") and abs(cam["orbit"]["deg"][1] - cam["orbit"]["deg"][0]) >= 3)
        if not moved and not (cam.get("hold") and dur(sid) <= 3.0):
            still.append(f"{sid}: camera does not move")
    R.gate("G16a", "3D camera always moves", not still, f"{len(still)} still shots", "0",
           still[:10] + ["Give every 3D shot a slow push, drift, crane or orbit (a lock-off only as \"hold\" up to 3 s)"])
    # G16b: shot scale varies like a film: wides to place us, mediums for action, close-ups for people and clues
    sc = [scale_of(s["props"]["cam"]) for _, s in s3]
    runs = [s3[i][0] for i in range(len(sc) - 5) if len(set(sc[i:i + 6])) < 2]
    near = sum(1 for x in sc if x != "wide") / len(sc)
    close = sc.count("close") / len(sc)
    need, needc = (0.5, 0.2) if film else (0.0, 0.0)
    R.gate("G16b", "Shot scale varies (wide, medium, close)", not runs and near >= need and close >= needc,
           f"{near:.0%} medium/close ({close:.0%} close), {len(runs)} runs of 6 same-scale shots",
           f">= {need:.0%} medium/close and >= {needc:.0%} close; no 6 in a row at one scale",
           [f"from {r}: six 3D shots at one scale" for r in runs[:6]] + ["Cut wide, then medium on the action, then close on the person or the clue"])
    # G16c: screen direction (180-degree rule) between back-to-back 3D shots of the same place
    flips = []
    for (ia, a), (ib, b) in zip(s3, s3[1:]):
        if pos[ib] != pos[ia] + 1 or a["props"].get("set") != b["props"].get("set") or b["props"].get("cam", {}).get("cross"):
            continue
        _, ta0, _, ta1 = cam_ends(a["props"]["cam"])
        _, tb0, _, _ = cam_ends(b["props"]["cam"])
        if _d(ta1[:2], tb0[:2]) > 15:
            continue
        ya, yb = yaw(a["props"]["cam"])[1], yaw(b["props"]["cam"])[0]
        if abs((yb - ya + 180) % 360 - 180) > 150:
            flips.append(f"{ia} -> {ib}: camera jumps across the action ({abs((yb - ya + 180) % 360 - 180):.0f} deg)")
    R.gate("G16c", "Screen direction kept between shots", not flips, f"{len(flips)} axis jumps", "0",
           flips[:8] + ["Stay on one side of the action, or mark a deliberate crossing with cam \"cross\": true"])
    # G16d: lens variety (wide establishing lenses and longer portrait lenses)
    lenses = sorted({s["props"]["cam"].get("lens", 32) for _, s in s3})
    R.gate("G16d", "Lens variety", len(s3) < 8 or len(lenses) >= 3, f"{len(lenses)} lenses {lenses}", ">= 3 focal lengths",
           ["Use wide lenses (18-28) for places, normal (32-40) for action, long (50-85) for faces and clues"])
    # G16e: film mode tells the story through people: most 3D shots show someone at work, moving or reacting
    if film:
        sys.path.insert(0, str(ROOT / "pipeline" / "render3d"))
        import nav
        sets, tracks, withp, total = {}, {}, 0, 0
        for sid, s in s3:
            sp = s["props"].get("set")
            if sp not in sets:
                f = vdir / sp
                sets[sp] = json.loads(f.read_text()) if f.exists() else {}
                tracks[sp] = [(a, nav.actor_track(sets[sp], a)) for a in sets[sp].get("actors", [])]
            st = s["props"].get("story")
            if not st or not tracks[sp]:
                continue
            total += 1
            t = (nav.secs(st[0]) + nav.secs(st[-1])) / 2
            _, a0, _, a1 = cam_ends(s["props"]["cam"])
            at = [(x + y) / 2 for x, y in zip(a0, a1)]
            zs = {l["id"]: l.get("z", 0) for l in sets[sp].get("levels", [])}
            for a, tr in tracks[sp]:
                x, y, lv, _, _, k = nav.place(tr, t)
                if not k.get("hide") and math.hypot(x - at[0], y - at[1]) < 30 and abs(zs.get(lv, 0) - at[2]) < 8:
                    withp += 1
                    break
        share = withp / total if total else 0
        # G16f: lighting is motivated and the air has depth (practical lights per lived-in deck, thin haze)
        dark = []
        for sp, j in sets.items():
            if not j.get("actors"):
                continue
            lit = {p.get("level") for p in j.get("practicals", [])}
            used = {k.get("level") for a in j["actors"] for k in a["keys"] if k.get("level")}
            dark += [f"{sp}: no practical light on level {lv}" for lv in sorted(used - lit)]
            if not j.get("haze"):
                dark.append(f"{sp}: no haze")
        R.gate("G16f", "Motivated light and atmosphere", not dark, f"{len(dark)} problems", "0",
               dark[:8] + ["Add set \"practicals\" (floodlights, tubes, screens) on every level people use, and \"haze\""])
        R.gate("G16e", "People drive the 3D shots", total == 0 or share >= 0.5, f"{share:.0%} of {total} story shots show a person",
               ">= 50%", ["Aim more shots at the crew: who is where, doing what, at that minute"])


# ---------------- script retention ----------------
def script_words(text):
    """Narration words in order, with the markers at their word positions: (words, [(index, kind, id)])."""
    body = text.split("\n---\n", 1)[1] if "\n---\n" in text else text
    body = re.sub(r"\[[^\]]*\]", " ", body, flags=re.S)
    words, marks = [], []
    for line in body.splitlines():
        if line.lstrip().startswith("#"):
            continue
        for tok in re.split(r"(<!--.*?-->)", line):
            m = re.match(r"<!--\s*(stakes|open|close|rehook)\s*:?\s*([\w-]*)\s*-->", tok)
            if m:
                marks.append((len(words), m.group(1), m.group(2)))
            elif not tok.startswith("<!--"):
                words += tok.split()
    return words, marks


def video_number(vdir):
    m = re.match(r"(\d+)", Path(vdir).name)
    return int(m.group(1)) if m else 0


def retention_gates(R, vdir):
    sp = Path(vdir) / "script.md"
    if not sp.exists():
        return
    words, marks = script_words(sp.read_text(encoding="utf8"))
    n = len(words)
    if n < 200:
        return
    stakes = [i for i, k, _ in marks if k == "stakes"]
    R.gate("G17a", "Stakes in the first 15 seconds", bool(stakes) and stakes[0] <= 40,
           f"first stakes at word {stakes[0]}" if stakes else "no <!-- stakes --> marker", "<= word 40 (~15 s)",
           ["Say what is at stake (lives, money, a mystery) in the first two sentences and mark it <!-- stakes -->"])
    opened = {}
    closed = set()
    bad = []
    for i, k, x in marks:
        if k == "open":
            opened.setdefault(x, i)
        elif k == "close":
            if x not in opened:
                bad.append(f"close '{x}' at word {i} was never opened")
            closed.add(x)
    bad += [f"'{x}' opened at word {i} is never answered" for x, i in opened.items() if x not in closed]
    R.gate("G17b", "Open loops: questions planted and paid off", len(opened) >= 3 and not bad,
           f"{len(opened)} loops, {len(bad)} problems", ">= 3 loops, every one answered",
           bad[:8] + ["Plant questions the viewer wants answered (<!-- open: id -->) and pay them off later (<!-- close: id -->)"])
    events = sorted([0] + [i for i, k, _ in marks if k in ("stakes", "open", "rehook")] + [int(n * 0.9)])
    gaps = [(a, b) for a, b in zip(events, events[1:]) if b - a > 300]
    R.gate("G17c", "A re-hook at least every 2 minutes", not gaps, f"{len(gaps)} long stretches", "<= 300 words (~2 min) between hooks",
           [f"words {a}-{b} ({(b - a) / 150:.1f} min) without a new question or re-hook" for a, b in gaps[:8]]
           + ["End each section on a turn: answer one question, open the next (<!-- rehook --> or <!-- open: id -->)"])
    head = " ".join(words[:150]).lower()
    tail = " ".join(words[-80:]).lower()
    kill = [k for k in KILLERS if k in head] + [g for g in GOODBYE if g in tail]
    R.gate("G17d", "No retention killers (intro filler, goodbyes)", not kill, f"{len(kill)} found", "0",
           kill + ["Start in the story, end on the last image or an open question pointing to the next video"])
    sents = [len(x.split()) for x in re.split(r"(?<=[.!?])\s+", " ".join(words)) if x.strip()]
    mean = sum(sents) / len(sents)
    longest = max(sents)
    R.gate("G17e", "Spoken-length sentences", mean <= 17 and longest <= 32, f"mean {mean:.1f}, longest {longest} words", "mean <= 17, max <= 32",
           ["Split long sentences; one idea per sentence reads better aloud"])


def reset_gate(R, plan, edit):
    """G17f: something visibly changes at least every 40 s (shot type, place, level or shot scale)."""
    src = {(s.get("id") or f"s{i + 1:03d}"): s for i, s in enumerate(edit["shots"])}

    def sig(s):
        e = src.get(s["id"], {})
        pr = e.get("props", {})
        look = pr.get("look", {})
        return (s["kind"], pr.get("set"), tuple(look.get("levels") or ()), scale_of(pr["cam"]) if pr.get("cam") else None)

    shots = [s for s in plan["shots"] if s["kind"] != "endcard"]
    flat, start = [], 0
    for i in range(1, len(shots) + 1):
        if i == len(shots) or sig(shots[i]) != sig(shots[start]):
            if shots[i - 1]["to"] - shots[start]["from"] > 40:
                flat.append(f"{shots[start]['id']}-{shots[i - 1]['id']}: {shots[i - 1]['to'] - shots[start]['from']:.0f} s with no visual reset")
            start = i
    R.gate("G17f", "A visual reset at least every 40 s", not flat, f"{len(flat)} flat stretches", "<= 40 s",
           flat[:8] + ["Change place, level, shot scale or shot type at least every 40 s"])
