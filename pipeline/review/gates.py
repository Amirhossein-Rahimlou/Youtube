"""Quality gates. A video cannot be released until every blocker passes; a failed gate prints a revision list.

Usage:
  python3 pipeline/review/gates.py plan   <videoDir> <publicDir>              # before render (seconds)
  python3 pipeline/review/gates.py render <videoDir> <publicDir> <video.mp4>  # after render (+ review sheets)
  python3 pipeline/review/gates.py sheets <videoDir> <publicDir> <video.mp4>  # review sheets only
  python3 pipeline/review/gates.py final  <videoDir>                          # before showing the owner

Standards and the reason for every threshold: docs/10-production-system.md.
Writes <videoDir>/build/review/<stage>.md and .json. Exit code 1 = REJECTED, fix and re-run.
"""
import json
import re
import statistics as st
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline/assets"))
import licenses  # noqa: E402

OWN = {"number", "kinetic", "headline", "docket", "ledger", "chapter", "line", "bars", "map", "timeline", "quote", "endcard", "plan", "scene3d"}
DATA_KINDS = {"line", "bars", "timeline", "docket", "ledger", "map", "quote", "headline", "plan"}
FACT_KINDS = {"number", "line", "bars", "ledger", "docket", "headline", "quote", "timeline"}


class Report:
    def __init__(self, stage):
        self.stage, self.rows, self.fixes = stage, [], []

    def gate(self, gid, name, ok, value, target, fixes=(), blocker=True):
        self.rows.append({"id": gid, "name": name, "ok": bool(ok), "value": value, "target": target, "blocker": blocker})
        if not ok:
            self.fixes += [f"[{gid}] {x}" for x in (fixes or [f"{name}: {value} (target {target})"])]

    @property
    def passed(self):
        return all(r["ok"] for r in self.rows if r["blocker"])

    def write(self, vdir):
        out = vdir / "build/review"
        out.mkdir(parents=True, exist_ok=True)
        verdict = "PASS" if self.passed else "REJECTED"
        L = [f"# Review gates: {self.stage} - {verdict}", "", "| Gate | Check | Value | Target | Result |", "|---|---|---|---|---|"]
        for r in self.rows:
            res = "pass" if r["ok"] else ("FAIL" if r["blocker"] else "warn")
            L.append(f"| {r['id']} | {r['name']} | {r['value']} | {r['target']} | {res} |")
        if self.fixes:
            L += ["", "## Forced revisions (all must be fixed, then re-run)", ""] + [f"- {x}" for x in self.fixes]
        (out / f"{self.stage}.md").write_text("\n".join(L) + "\n")
        (out / f"{self.stage}.json").write_text(json.dumps({"stage": self.stage, "pass": self.passed, "gates": self.rows, "fixes": self.fixes}, indent=1))
        print("\n".join(L))


# ---------- core thresholds vs channel style (owner rule 2026-11-25) ----------
# The core keeps the rules every channel shares (sources, legal, loudness, no repetition). How a channel EDITS (shot
# cadence, which shot types dominate, how much 3D) is the channel's own business: channels/<name>/channel.yaml
# `edit:` overrides these defaults. The defaults are the explainer cadence of the benchmark channels (docs/11).
EDIT_DEFAULTS = {
    "mode": "explainer",        # explainer | film
    "median_shot_max": 4.0,     # G1a
    "long_shot_max": 6.5,       # G1b photo/clip
    "long_data_max": 9.0,       # G1b data and 3D shots
    "hook_shots_min": 9,        # G1d shots in the first 30 s
    "kinds_min": 9,             # G2a
    "top_kind_max": 0.35,       # G2c
    "triple_ok": ["photo", "clip"],  # G2b kinds that may run 3x in a row
    "scene3d_share_min": 0.0,   # G13a / G15a
    "graphics_share_max": 1.0,  # G15b kinetic/number/chapter/docket/... share of runtime
    "photo_share_max": 1.0,     # G15b photo/clip share of runtime
    "main_set_share_min": 0.0,  # G15c 3D shots inside the story's main set (one continuous world)
    "craft_from": 1,            # G16/G17 apply from this video number on (channel.yaml edit.craft_from)
}


# Effects that may run to 2.5 s: risers and booms, and the in-world (diegetic) sounds of film mode, which play
# under the scene rather than as punctuation (docs/23).
LONG_FX = ("riser", "boom", "fire", "explosion", "alarm", "engine", "rumble", "helicopter", "waves")


def edit_profile(vdir):
    prof = dict(EDIT_DEFAULTS)
    try:
        par = Path(vdir).resolve().parent
        short = par.name == "shorts"  # videos/<channel>/shorts/<id> (docs/22)
        chan = par.parent.name if short else par.name
        cy = ROOT / "channels" / chan / "channel.yaml"
        import yaml
        if cy.exists():
            prof.update((yaml.safe_load(cy.read_text(encoding="utf8")) or {}).get("edit") or {})
        sy = ROOT / "channels" / chan / "shorts.yaml"
        if short and sy.exists():  # a Short may override the channel's edit profile (shorts.yaml edit:)
            prof.update((yaml.safe_load(sy.read_text(encoding="utf8")) or {}).get("edit") or {})
        sj = Path(vdir) / "shots.json"  # a video made under an older channel profile keeps it (shots.json "edit")
        if sj.exists():
            prof.update({k: v for k, v in (json.loads(sj.read_text(encoding="utf8")).get("edit") or {}).items() if k != "note"})
    except Exception as e:  # never let a config read error silently relax a gate
        print(f"warning: channel edit profile not read ({e}); using core defaults")
    return prof


def plan_gates(vdir, pub):
    R = Report("plan")
    plan = json.loads((pub / "plan.json").read_text())
    edit = json.loads((vdir / "shots.json").read_text())
    src_by_id = {(s.get("id") or f"s{i + 1:03d}"): s for i, s in enumerate(edit["shots"])}
    shots = [s for s in plan["shots"] if s["kind"] != "endcard"]
    lens = [s["to"] - s["from"] for s in shots]
    runtime = sum(lens)

    # G9 high potential (docs/15): the topic was researched and clears the high-potential bar. Topics researched
    # before the bar existed (video 001) only warn.
    pubj = json.loads((vdir / "publish.json").read_text())
    tp = ROOT / "research/topics" / (pubj.get("topic") or re.sub(r"^\d+-", "", vdir.name)) / "data.json"
    sc = json.loads(tp.read_text()).get("score", {}) if tp.exists() else {}
    R.gate("G9", "Topic has high potential", sc.get("high_potential") is True,
           f"demand {sc.get('demand', '-')}/30, subtotal {sc.get('subtotal', '-')}" if sc else "no topic research",
           "high_potential in research/topics/<slug>/data.json (median top-10 >= 300k, >= 3 small-channel wins)",
           ["Pick another topic or angle and run Research (mode topic) again"], blocker="high_potential" in sc or not sc)

    # G0 learning loop: the edit is planned with a fresh read of the channel's own analytics (docs/10 stage 0).
    lf = ROOT / "research/channel/learn.json"
    if lf.exists():
        learn = json.loads(lf.read_text())
        from datetime import date
        age = (date.today() - date.fromisoformat(learn["date"])).days
        ids = [l["id"] for l in learn.get("lessons", [])]
        answered = (vdir / "lessons.md").read_text() if (vdir / "lessons.md").exists() else ""
        missing = [i for i in ids if not re.search(rf"\b{i}\b", answered)]
        R.gate("G0", "Lessons from published videos applied", age <= 14 and not missing,
               f"report {age} d old, {len(ids)} lessons, {len(missing)} unanswered" + (f" ({', '.join(missing)})" if missing else ""),
               "learn.json <= 14 days old; every lesson id answered in lessons.md")
    else:
        R.gate("G0", "Lessons from published videos applied", False, "no research/channel/learn.json",
               "run the Channel review workflow (mode learn) first")

    # G1 cadence: visuals change every 2-5 s, like the benchmark channels; data shots may hold longer.
    P = edit_profile(vdir)
    med = st.median(lens)
    R.gate("G1a", "Median shot length", med <= P["median_shot_max"], f"{med:.2f} s", f"<= {P['median_shot_max']} s ({P['mode']})")
    # 3D reconstructions move (camera, people, trails) and carry labels, so they may hold like data shots.
    long_ = [s for s in shots if (s["to"] - s["from"]) > (P["long_data_max"] if s["kind"] in DATA_KINDS | {"scene3d"} else P["long_shot_max"])]
    R.gate("G1b", "No over-long shot", not long_, f"{len(long_)} too long", f"photo/clip <= {P['long_shot_max']} s, data and 3D <= {P['long_data_max']} s",
           [f"{s['id']} ({s['kind']}) holds {s['to'] - s['from']:.1f} s: split it or add a second visual" for s in long_])
    short = [s for s in shots if (s["to"] - s["from"]) < 0.9]
    R.gate("G1c", "No flash-frame shots", not short, f"{len(short)} under 0.9 s", ">= 0.9 s", [f"{s['id']} is {s['to'] - s['from']:.2f} s" for s in short])
    first30 = [s for s in shots if s["from"] < 30]
    R.gate("G1d", "Hook density (first 30 s)", len(first30) >= P["hook_shots_min"], f"{len(first30)} shots", f">= {P['hook_shots_min']} shots in 0:00-0:30")
    R.gate("G1e", "First visual change", len(shots) > 1 and shots[1]["from"] <= 3.0, f"{shots[1]['from']:.1f} s" if len(shots) > 1 else "none", "<= 3.0 s")

    # G2 variety: no template look.
    kinds = [s["kind"] for s in shots]
    R.gate("G2a", "Distinct shot types", len(set(kinds)) >= P["kinds_min"], f"{len(set(kinds))}", f">= {P['kinds_min']}")
    runs = [(i, kinds[i]) for i in range(2, len(kinds)) if kinds[i] == kinds[i - 1] == kinds[i - 2] and kinds[i] not in P["triple_ok"]]
    R.gate("G2b", "No graphic type 3x in a row", not runs, f"{len(runs)} runs", "0", [f"{shots[i]['id']}: third '{k}' in a row" for i, k in runs])
    share = {k: sum(l for s, l in zip(shots, lens) if s["kind"] == k) / runtime for k in set(kinds)}
    top = max(share.items(), key=lambda kv: kv[1])
    R.gate("G2c", "No type dominates", top[1] <= P["top_kind_max"], f"{top[0]} {top[1] * 100:.0f}%", f"<= {P['top_kind_max'] * 100:.0f}% of runtime")
    # G15 film mode (channel edit.mode: film, owner 2026-11-25): the story plays inside one continuous 3D world;
    # photos and text cards are rare inserts, not the backbone.
    if P["mode"] == "film":
        sh3 = share.get("scene3d", 0)
        R.gate("G15a", "The film is the 3D world", sh3 >= P["scene3d_share_min"], f"{sh3 * 100:.0f}% scene3d",
               f">= {P['scene3d_share_min'] * 100:.0f}% of runtime", ["Turn photo/text beats into scene3d shots inside the set"])
        gfx = sum(v for k, v in share.items() if k in ("kinetic", "number", "docket", "headline", "ledger", "bars", "line", "quote", "timeline", "plan", "map", "logo"))
        ph = sum(v for k, v in share.items() if k in ("photo", "clip"))
        R.gate("G15b", "Photos and text cards are rare inserts", gfx <= P["graphics_share_max"] and ph <= P["photo_share_max"],
               f"graphics {gfx * 100:.0f}%, photos/clips {ph * 100:.0f}%",
               f"graphics <= {P['graphics_share_max'] * 100:.0f}%, photos/clips <= {P['photo_share_max'] * 100:.0f}%",
               ["Move the fact into the 3D scene (a label, a prop, a document on a desk) instead of a card"])
        sets3 = [src_by_id.get(s["id"], {}).get("props", {}).get("set") for s in shots if s["kind"] == "scene3d"]
        main = max(set(sets3), key=sets3.count) if sets3 else None
        ms = sets3.count(main) / len(sets3) if sets3 else 0
        R.gate("G15c", "One continuous world", ms >= P["main_set_share_min"], f"{ms * 100:.0f}% of 3D shots in {main}",
               f">= {P['main_set_share_min'] * 100:.0f}%", ["Keep the story inside the main set; other places are short establishing shots"])
    ins = [s["in"] for s in shots]
    cut_share = ins.count("cut") / len(ins)
    R.gate("G2d", "Transition mix", 0.5 <= cut_share <= 0.88, f"{cut_share * 100:.0f}% hard cuts", "50-88% cuts, rest motivated transitions")

    # G3 relevance: every visual shows what the narration says.
    nos = [s["id"] for s in shots if not s.get("shows")]
    R.gate("G3a", "Every shot states what it shows", not nos, f"{len(nos)} missing", "0", [f"{i}: add 'shows'" for i in nos])
    media = [s for s in shots if s["kind"] in ("photo", "clip", "logo")]
    nomatch = [s["id"] for s in media if s.get("match") not in ("exact", "related", "generic")]
    R.gate("G3b", "Every photo/clip/logo has a match level", not nomatch, f"{len(nomatch)} missing", "exact|related|generic", [f"{i}: set match" for i in nomatch])
    generic = sum(s["to"] - s["from"] for s in media if s.get("match") == "generic")
    R.gate("G3c", "Generic stock share", generic / runtime <= 0.15, f"{generic / runtime * 100:.0f}%", "<= 15% of runtime")
    specific = sum(s["to"] - s["from"] for s in shots if s["kind"] in OWN or s.get("match") == "exact")
    R.gate("G3d", "Subject-specific visuals", specific / runtime >= 0.65, f"{specific / runtime * 100:.0f}%", ">= 65% (real subject or our sourced data)")
    gen_named = [s["id"] for s in media if s.get("match") == "generic" and s["kind"] != "clip"]
    R.gate("G3e", "Generic only for footage", not gen_named, f"{len(gen_named)}", "0", [f"{i}: a photo/logo must be the exact subject" for i in gen_named])
    # A year on a number card must not get a thousands comma ("2,021" looked wrong on 001, review 2026-11-24).
    def _yr(pr):
        v = pr.get("value")
        return (isinstance(v, (int, float)) and 1800 <= v <= 2100 and float(v).is_integer() and not pr.get("decimals")
                and not pr.get("prefix") and not pr.get("suffix") and "year" not in pr)
    yrs = [i for i, e in src_by_id.items() if e.get("kind") == "number" and _yr(e.get("props") or {})]
    R.gate("G3g", "Years print as years", not yrs, f"{len(yrs)} unmarked", "0",
           [f"{i}: value looks like a year; set props.year true (prints 2021) or false (prints 2,021 for a count)" for i in yrs])
    # G3f no repeated footage: the same photo or clip twice within 3 minutes reads as filler (owner, 2026-11-20:
    # nothing may feel repeated). Logos and "@" assets inside data graphics are exempt.
    seen, rep = {}, []
    for s in plan["shots"]:
        if s["kind"] not in ("photo", "clip"):
            continue
        a = src_by_id.get(s["id"], {}).get("props", {})
        key = a.get("img") or a.get("video")
        if isinstance(key, str) and key.startswith("@"):
            if key in seen and s["from"] - seen[key][1] < 180:
                rep.append(f"{s['id']} repeats {key} from {seen[key][0]} ({s['from'] - seen[key][1]:.0f} s apart)")
            seen[key] = (s["id"], s["from"])
    R.gate("G3f", "No footage repeated within 3 minutes", not rep, f"{len(rep)} repeats", "0", rep)

    # G4 legal.
    lock = json.loads((pub / "assets.lock.json").read_text()) if (pub / "assets.lock.json").exists() else {}
    bad = []
    for aid in plan.get("assetsUsed", []):
        a = lock.get(aid)
        if not a:
            bad.append(f"{aid}: not in assets lock")
            continue
        bad += [f"{aid}: {p}" for p in licenses.check(a)]
    R.gate("G4a", "Every asset licensed for commercial use", not bad, f"{len(bad)} problems", "0", bad)
    alock = json.loads((pub / "audio.lock.json").read_text()) if (pub / "audio.lock.json").exists() else {"sfx": {}, "music": {}}
    abad = [f"{k}: {v.get('license')}" for grp in ("sfx", "music") for k, v in alock.get(grp, {}).items() if not licenses.classify(v.get("license", ""))[0]]
    R.gate("G4b", "Sound licenses", not abad and alock.get("music"), f"{len(abad)} problems", "0", abad or ["audio.lock.json missing"])
    cred = vdir / "build/credits.md"
    R.gate("G4c", "Credits file for the description", cred.exists() and "Music" in cred.read_text(), "present" if cred.exists() else "missing", "build/credits.md")
    # G4d: the licence of THIS narration (timeline.json, written by the voice step). Kokoro-82M is Apache-2.0;
    # ElevenLabs is commercial only on a paid plan. Old timelines without the field count as non-commercial.
    tlp = vdir / "build/timeline.json"
    tl = json.loads(tlp.read_text()) if tlp.exists() else {}
    voice_ok = tl.get("voice_license") == "commercial"
    R.gate("G4d", "Voice licensed for monetization", voice_ok,
           f"{tl.get('provider', 'elevenlabs')} {tl.get('model', '')}: {tl.get('voice_license', 'non-commercial (free ElevenLabs)')}",
           "commercial (Kokoro, or a paid ElevenLabs plan)", ["Voice the script again with voice.provider: kokoro (free, commercial) and re-render"], blocker=False)

    # G5 facts: every number on screen has a source.
    nofact = [sid for sid, s in src_by_id.items() if s.get("kind") in FACT_KINDS and not s.get("src")]
    R.gate("G5", "Every on-screen fact is sourced", not nofact, f"{len(nofact)} unsourced", "0", [f"{i}: add 'src' (row in sources.md)" for i in nofact])

    # G6 sound design.
    mins = plan["duration"] / 60
    spm = len(plan["sfx"]) / mins
    R.gate("G6a", "SFX density", 8 <= spm <= 32, f"{spm:.1f}/min", "8-32 per minute")
    # G6e: effects are short punctuation. No effect over 2.5 s, none under the voice longer than 1.5 s
    # except risers/booms, and the same effect never stacks within 0.3 s (owner feedback 2026-11-17).
    long_fx = [f"{x['id']}@{x['at']:.1f}s ({x.get('len', 8):.1f}s)" for x in plan["sfx"]
               if x.get("len", 8) > (2.5 if x["id"] in LONG_FX else 1.5)]
    last, stacked = {}, 0
    for x in sorted(plan["sfx"], key=lambda x: x["at"]):
        if x["at"] - last.get(x["id"], -9) < 0.3:
            stacked += 1
        last[x["id"]] = x["at"]
    R.gate("G6e", "SFX are short, never looped or stacked", not long_fx and not stacked,
           f"{len(long_fx)} too long, {stacked} stacked" + (f": {', '.join(long_fx[:4])}" if long_fx else ""),
           "<= 1.5 s each (risers 2.5 s), no repeats within 0.3 s")
    # G6f effects never sound repeated (owner feedback 2026-11-25: "the same transition sound again and again").
    # Each effect id has several takes (pipeline/audio/library.py VARIANTS); prepare_film.mjs rotates them.
    fx = sorted(plan["sfx"], key=lambda x: x["at"])
    seen, rep = {}, []
    for x in fx:
        key = f"{x['id']}-{x.get('v', 0)}"
        if x["at"] - seen.get(key, -99) < 20:
            rep.append(f"{key}@{x['at']:.1f}s")
        seen[key] = x["at"]
    from collections import Counter
    takes = Counter(f"{x['id']}-{x.get('v', 0)}" for x in fx)
    top_take, top_n = takes.most_common(1)[0] if takes else ("-", 0)
    ids = Counter(x["id"] for x in fx)
    few = [f"{i} ({n} uses, {len({x.get('v', 0) for x in fx if x['id'] == i})} takes)" for i, n in ids.items()
           if n >= 5 and len({x.get("v", 0) for x in fx if x["id"] == i}) < 3]
    share = top_n / max(1, len(fx))
    R.gate("G6f", "Effects never sound repeated", not rep and not few and share <= 0.12,
           f"{len(rep)} takes repeat within 20 s; most used take {top_take} {share * 100:.0f}%; {len(few)} ids with < 3 takes",
           "0 repeats within 20 s, no take > 12% of effects, >= 3 takes for any id used 5+ times",
           rep[:6] + few + ["Run the Sound library workflow (scout keeps 5 takes per id), then re-run produce"])
    R.gate("G6b", "Music changes with the story", len(plan["music"]) >= (4 if mins > 6 else 2), f"{len(plan['music'])} cues", ">= 4 cues (> 6 min)")
    R.gate("G6c", "Music drops before reveals", len(plan["drops"]) >= 3, f"{len(plan['drops'])}", ">= 3")
    chapters = kinds.count("chapter")
    R.gate("G6d", "Chapter breaks", chapters >= 3, f"{chapters}", ">= 3")
    # G8 length band (docs/10 section 3): 10-16 min earns more mid-rolls and matches the leaders. 8:00 is the hard
    # floor (R2); under 10 min is a warning (video 001 shipped at 8:12).
    R.gate("G8", "Target length 10-16 min", 10 <= mins <= 16, f"{mins:.1f} min", "10-16 min (script 1,500-2,400 words)",
           ["Lengthen the script: add a beat to the unravel or the aftermath, not padding"], blocker=False)

    # G7 design system: no default UI styling, no stray colors or fonts.
    issues = []
    for f in (ROOT / "pipeline/render/src/film").rglob("*.tsx"):
        t = f.read_text()
        if re.search(r"#[0-9a-fA-F]{3,6}\b", t):
            issues.append(f"{f.name}: raw hex color (use COLOR tokens)")
        for m in re.finditer(r"borderRadius:\s*([^,}]+)", t):
            if "50%" not in m.group(1):
                issues.append(f"{f.name}: rounded corners '{m.group(1).strip()}' (house style is hard edges)")
        if re.search(r"fontFamily:\s*[\"']", t):
            issues.append(f"{f.name}: literal font (use FONT tokens)")
    R.gate("G7", "Design system lint", not issues, f"{len(issues)} issues", "0", issues)

    music_gates(R, vdir, plan)
    score_gates(R, vdir, plan)
    look_gates(R, vdir, edit)
    gates_3d(R, vdir, plan, edit)
    import craft  # G16 animation craft, G17 retention (docs/23)
    if craft.video_number(vdir) >= P["craft_from"]:  # videos already in production keep the rules they were made under
        craft.craft_gates(R, vdir, plan, edit, P["mode"] == "film")
        craft.retention_gates(R, vdir)
        craft.reset_gate(R, plan, edit)

    # G10 story clock (Minute Zero, theme casefile): the channel promises "minute by minute", so the story clock
    # must move through the video: at least one stamp per 2 minutes of narration and one in the first 30 s.
    if plan.get("theme") == "casefile":
        clock = plan.get("clock") or []
        need = max(3, int(plan["narrationEnd"] // 120))
        early = bool(clock) and clock[0]["from"] <= 30
        R.gate("G10", "Story clock moves (minute by minute)", len(clock) >= need and early,
               f"{len(clock)} stamps, first at {clock[0]['from']:.0f}s" if clock else "0 stamps", f">= {need}, first <= 30 s",
               ["Add shots.json \"clock\" stamps [{at, label, sub}] at each time jump of the story"])
    return R



def music_gates(R, vdir, plan):
    """G11 music variety and fit (owner feedback 2026-11-20): every video has its own soundtrack. The opening song
    is new to the whole repo, at most half the songs repeat the previous video of the channel, no playful songs,
    the cold open is not the same length as last time, and no single song plays long enough to tire the ear."""
    sys.path.insert(0, str(ROOT / "pipeline/audio"))
    import music as M  # noqa: E402
    from library import BANNED  # noqa: E402
    mj = vdir / "music.json"
    if not mj.exists():
        R.gate("G11a", "Songs picked for this video", False, "no music.json", "music.json",
               ["Run python pipeline/audio/music.py pick <videoDir>"])
        return
    cues = json.loads(mj.read_text())["cues"]
    lib = M.songs()
    bad = [c["song"] for c in cues if c["song"] not in lib or lib[c["song"]]["title"] in BANNED
           or c["mood"] not in lib.get(c["song"], {}).get("moods", [c["mood"]])]
    R.gate("G11a", "Every song is licensed, serious, and fits its mood", not bad, f"{len(bad)} bad" + (f": {', '.join(bad)}" if bad else ""),
           "0 (no playful or comic songs)", [f"{b}: pick another song (music.py pick --force)" for b in bad])
    allv, prev = M.others(vdir)
    opener = cues[0]["song"] if cues else None
    used_open = sorted({d.parent.name + "/" + d.name for d in allv if M.video_songs(d) and M.video_songs(d)[0][1] == opener})
    R.gate("G11b", "Opening song is new", opener and not used_open, f"{opener}" + (f" (opened {', '.join(used_open)})" if used_open else ""),
           "never opened another video", ["music.py pick --force, or set a new \"song\" on the first cue"])
    mine = {c["song"] for c in cues}
    if prev:
        theirs = {s for _, s in M.video_songs(prev)}
        share = len(mine & theirs) / max(1, len(mine))
        R.gate("G11c", "Soundtrack differs from the previous video", share <= 0.5, f"{share:.0%} of songs shared with {prev.name}",
               "<= 50%", ["music.py pick --force"])
        a, b = plan["music"], M.cue_times(prev)
        mine_open = a[1]["from"] if len(a) > 1 else plan["duration"]
        their_open = b[1] if len(b) > 1 and b[1] is not None else None
        if their_open is not None:
            R.gate("G11d", "Cold-open music is not the same length as last time", abs(mine_open - their_open) >= 5,
                   f"{mine_open:.0f} s vs {their_open:.0f} s ({prev.name})", ">= 5 s apart",
                   ["Move the second music cue to another line of the cold open"])
    longest = max((c["to"] - c["from"] for c in plan["music"]), default=0)
    R.gate("G11e", "No song runs too long", longest <= 150, f"longest cue {longest:.0f} s", "<= 150 s",
           ["Split the longest stretch with a new cue at a story turn"])
    run = max((sum(1 for _ in g) for _, g in __import__("itertools").groupby(c["song"] for c in cues)), default=0)
    R.gate("G11f", "Next cue changes the song", run <= 1, f"{run} cues in a row on one song", "1", ["Give back-to-back cues different songs"])


def score_gates(R, vdir, plan):
    """G14 the score follows the story (owner feedback 2026-11-20 on 002: songs too epic and too loud for an
    explanation; the music must change with what the voice is saying). docs/10 section 5d."""
    sys.path.insert(0, str(ROOT / "pipeline/audio"))
    import music as M  # noqa: E402
    from library import MAX_ENERGY, ROLES, energy_of  # noqa: E402
    mj = vdir / "music.json"
    if not mj.exists():
        return
    cues, lib = json.loads(mj.read_text())["cues"], M.songs()
    bad = []
    for c in cues:
        song = lib.get(c["song"], {})
        e, role = song.get("energy") or energy_of(song), c.get("role")
        lo, hi, _ = ROLES.get(role, (0, -1, ""))
        if not (lo <= e <= hi) or e > MAX_ENERGY:
            bad.append(f"{c['song']} (energy {e}) as {role or 'no role'}")
    R.gate("G14a", "Song energy fits its story role", not bad, f"{len(bad)} misfits" + (f": {'; '.join(bad)}" if bad else ""),
           "bed 1-2, build 2-3, hook 2-4, peak 3-4, outro 1-3; never 5 (trailer epic)",
           [f"{b}: music.py pick --force, or set the cue's role" for b in bad])
    mus, end = plan["music"], plan["narrationEnd"]
    roles = [c.get("role") for c in mus]
    dur = lambda r: sum(max(0, min(c["to"], end) - c["from"]) for c in mus if c.get("role") == r)  # noqa: E731
    peaks = [c for c in mus if c.get("role") == "peak"]
    peak_ok = all(any(c["from"] <= d < c["to"] for d in plan["drops"]) for c in peaks)
    arc = bool(mus) and roles[0] == "hook" and roles[-1] == "outro" and 1 <= len(peaks) <= 2 and peak_ok
    calm = dur("bed") + dur("build")
    R.gate("G14b", "Music arc: hook, explanation bed, peak on a reveal, outro", arc and dur("bed") >= 0.25 * end and calm >= 0.5 * end and dur("peak") <= 0.25 * end,
           f"{' > '.join(r or '?' for r in roles)}; bed {dur('bed') / end:.0%}, bed+build {calm / end:.0%}, peak {dur('peak') / end:.0%}",
           "first hook, last outro, 1-2 peaks each holding a reveal; bed >= 25%, bed+build >= 50%, peak <= 25% of narration",
           ["Give the cue that holds the biggest reveal role \"peak\" and the explaining stretches role \"bed\" (music.py derives roles from reveal: true shots)"])
    words, _ = M.words_of(vdir)
    mid = [c for c in mus[1:] if any(w["s"] < c["from"] - 0.02 and w["e"] > c["from"] + 0.02 for w in words)]
    R.gate("G14c", "Music changes land in pauses", not mid, f"{len(mid)} cue changes mid-word", "0",
           [f"{c['track']} at {c['from']:.1f} s starts inside a word: move the cue anchor to a sentence start" for c in mid])
    noprof = [c["song"] for c in cues if not lib.get(c["song"], {}).get("profile")]
    R.gate("G14d", "Every song is measured (loudness shape, attack)", not noprof, f"{len(noprof)} unmeasured", "0",
           ["Run python pipeline/audio/library.py analyze, then music.py pick --force"])


def ebu_series(path):
    """[(t, momentary LUFS)] every 100 ms."""
    err = ff(["-i", str(path), "-vn", "-af", "ebur128"])
    return [(float(a), float(b)) for a, b in re.findall(r"t:\s*([\d.]+)\s+TARGET:.*?M:\s*(-?[\d.]+)", err)]


def mix_gates(R, vdir, pub, stem):
    """R8 measured music-under-voice balance: the narration file against the music stem (same timeline, no effects).
    Broadcast documentary practice keeps a music bed about 20-25 LU under dialogue; 002 sat about 8 LU under."""
    narr = vdir / "build/narration.mp3"
    if not stem.exists() or not narr.exists():
        R.gate("R8a", "Music stem measured", False, "no music stem", "out/music.wav", ["Render the music stem (props-music.json)"])
        return
    plan = json.loads((pub / "plan.json").read_text())
    import music as M  # noqa: E402  (sys.path set by score_gates' caller below)
    words, _ = M.words_of(vdir)
    v = dict((round(t, 1), m) for t, m in ebu_series(narr))
    mseries = [(round(t, 1), m) for t, m in ebu_series(stem)]
    vI = plan.get("voiceLufs", -16)
    starts = [w["s"] for w in words]
    import bisect

    def speaking(t):  # the momentary window (t-0.4, t) is mostly inside a word
        x = t - 0.2
        i = bisect.bisect_right(starts, x) - 1
        return i >= 0 and words[i]["s"] <= x <= words[i]["e"]
    under, alone = [], []
    for t, m in mseries:
        if t >= plan["narrationEnd"]:
            break
        vm = v.get(t)
        if vm is not None and speaking(t) and vm > vI - 10:
            under.append(vm - m)
        elif not speaking(t):
            alone.append(m)
    if not under:
        R.gate("R8a", "Music stem measured", False, "no speech frames", "narration + stem", [])
        return
    under.sort()
    med, p5 = under[len(under) // 2], under[len(under) // 20]
    R.gate("R8a", "Music sits under the voice (median)", med >= 18, f"{med:.1f} LU below the voice", ">= 18 LU",
           ["Lower LEVEL in prepare_film.mjs or pick calmer bed songs"])
    R.gate("R8b", "Music never crowds a word", p5 >= 10, f"{p5:.1f} LU (5th percentile)", ">= 10 LU",
           ["A loud passage sits under speech: move the cue, or pick a bed song with fewer attacks"])
    top = max(alone) if alone else -70
    R.gate("R8c", "Music in pauses stays below the voice level", top <= vI - 3, f"loudest {top:.1f} LUFS vs voice {vI:.1f}",
           "<= voice - 3 LU", ["Lower GAP_LIFT/SOLO_LIFT in prepare_film.mjs"])
    by = {}
    for c in plan["music"]:
        xs = [m for t, m in mseries if c["from"] + c.get("fin", 1) <= t < min(c["to"], plan["narrationEnd"]) and m > -60]
        if xs:
            by.setdefault(c.get("role"), []).extend(xs)
    medr = {r: st.median(x) for r, x in by.items()}
    if plan.get("format") == "short":  # a Short has no bed: hook, then the peak lifts over it (docs/22)
        ok = "hook" in medr and medr.get("peak", 99) - medr["hook"] >= 1
        target = "peak >= hook + 1 LU (Short)"
    else:
        ok = "bed" in medr and medr.get("peak", 99) - medr["bed"] >= 3 and medr.get("hook", 99) - medr["bed"] >= 2
        target = "peak >= bed + 3 LU, hook >= bed + 2 LU"
    R.gate("R8d", "Music follows the story (bed calm, hook and peak lift)", ok,
           ", ".join(f"{r} {x:.1f}" for r, x in sorted(medr.items())) + " LUFS", target,
           ["Check the cue roles in music.json and the LEVEL table in prepare_film.mjs"])


def sfx_gates(R, vdir, pub, stem):
    """R10 effects sit under the voice but stay audible (owner feedback 2026-11-25: transitions too "bold", the
    content got lost under them). Measured: the effects stem against the narration file, momentary loudness."""
    narr = vdir / "build/narration.mp3"
    if not stem.exists() or not narr.exists():
        R.gate("R10a", "Effects stem measured", False, "no effects stem", "out/sfx.wav", ["Render the effects stem (props-sfx.json)"])
        return
    plan = json.loads((pub / "plan.json").read_text())
    import music as M  # noqa: E402
    words, _ = M.words_of(vdir)
    import bisect
    starts = [w["s"] for w in words]

    def speaking(t):
        x = t - 0.2
        i = bisect.bisect_right(starts, x) - 1
        return i >= 0 and words[i]["s"] <= x <= words[i]["e"]
    v = dict((round(t, 1), m) for t, m in ebu_series(narr))
    sx = [(round(t, 1), m) for t, m in ebu_series(stem)]
    vI = plan.get("voiceLufs", -16)
    over = []  # voice minus effect, while a word is spoken and an effect is sounding
    for t, m in sx:
        if t >= plan["narrationEnd"] or m < -60:
            continue
        vm = v.get(t)
        if vm is not None and speaking(t) and vm > vI - 10:
            over.append(vm - m)
    over.sort()
    p5 = over[len(over) // 20] if over else 99
    worst = over[0] if over else 99
    R.gate("R10a", "Effects never cover a word", p5 >= 6 and worst >= 3,
           f"{p5:.1f} LU under the voice (5th percentile), closest {worst:.1f} LU", ">= 6 LU (5th pct), never closer than 3 LU",
           ["Lower SFX_LU in prepare_film.mjs for the loud ids, or move the effect into a pause"])
    # Presence: each effect's loudest momentary value; the median effect must still be heard.
    peaks = []
    for x in plan["sfx"]:
        ms = [m for t, m in sx if x["at"] <= t <= x["at"] + max(0.4, x.get("len", 1)) + 0.4]
        if ms:
            peaks.append(max(ms))
    med = st.median(peaks) if peaks else -99
    R.gate("R10b", "Effects are audible", med >= vI - 22, f"median effect {med:.1f} LUFS vs voice {vI:.1f}", ">= voice - 22 LU",
           ["Raise SFX_LU in prepare_film.mjs: effects must be felt on every transition, number and stamp"])


def judge_gate(R, vdir, pub, mp4):
    """R9 listening review of the music by Gemini (audio in, scores out). Blocks below 8/10; warns if unavailable."""
    sys.path.insert(0, str(ROOT / "pipeline/review"))
    import music_judge  # noqa: E402
    res = music_judge.judge(vdir, pub, mp4)
    if res.get("error"):
        R.gate("R9", "Music listening review (Gemini)", False, res["error"], "scores >= 8", ["Listen to the four clips in build/review/music-*.mp3 yourself"], blocker=False)
        return
    low = {k: x for k, x in res["scores"].items() if x < 8}
    R.gate("R9", "Music listening review (Gemini)", not low, json.dumps(res["scores"]), "every axis >= 8/10",
           [f"{k} {x}/10: {res.get('notes', {}).get(k, '')}" for k, x in low.items()])


# Look slots (pipeline/render/src/film/look.ts). Defaults = the look videos had before the look system.
LOOK_DEFAULT = {"accent": "marker", "paper": "newsprint", "chapter": "numeral", "ledger": "stamps", "number": "center",
                "kinetic": "slam", "photo": "print", "grade": "neutral"}


def look_of(vdir):
    sj = vdir / "shots.json"
    look = dict(LOOK_DEFAULT)
    if sj.exists():
        look.update(json.loads(sj.read_text()).get("look") or {})
    return look


def look_gates(R, vdir, edit):
    """G12 fresh look (owner feedback 2026-11-20): video 002 looked like a copy of 001 with another topic. Each video
    sets shots.json "look" so at least half of the look slots differ from the previous video of the channel."""
    sys.path.insert(0, str(ROOT / "pipeline/audio"))
    import music as M  # noqa: E402
    _, prev = M.others(vdir)
    if not prev:
        return
    mine, theirs = look_of(vdir), look_of(prev)
    same = [k for k in LOOK_DEFAULT if mine[k] == theirs[k]]
    diff = len(LOOK_DEFAULT) - len(same)
    R.gate("G12", "Look differs from the previous video", diff * 2 >= len(LOOK_DEFAULT),
           f"{diff}/{len(LOOK_DEFAULT)} slots differ from {prev.name}" + (f" (same: {', '.join(same)})" if same else ""),
           ">= 50% of look slots", [f"Set shots.json look.{k} to another variant (docs/10 section 5c)" for k in same])

def set_print(setj):
    """Fingerprint of a reconstruction set's built geometry (rooms, walls, exterior), rounded to 10 cm."""
    import hashlib
    r = lambda v: [round(float(x), 1) for x in v]
    geo = {"levels": [[lv.get("z"), [[r(p) for p in rm["poly"]] for rm in lv.get("rooms", [])], [r(w[:4]) for w in lv.get("walls", [])]]
                      for lv in setj.get("levels", [])],
           "exterior": [[r(p) for p in e.get("footprint", [])] for e in setj.get("exterior", [])]}
    return hashlib.sha1(json.dumps(geo, sort_keys=True).encode()).hexdigest()


def gates_3d(R, vdir, plan, edit):
    """G13 3D reconstructions (owner feedback 2026-11-20, docs/18): Minute Zero shows each case as a detailed 3D model
    built from real, published plans. Enough of the film is 3D, every set names its sources, and no set or camera
    move is reused whole from another video (props are elements and may repeat; buildings and moves may not)."""
    s3 = [(i, s) for i, s in enumerate(edit["shots"]) if s.get("kind") == "scene3d"]
    if plan.get("theme") != "casefile" and not s3:
        return
    by = {s["id"]: s for s in plan["shots"]}
    ids = [s.get("id") or f"s{i + 1:03d}" for i, s in s3]
    secs3 = sum(by[x]["to"] - by[x]["from"] for x in ids if x in by)
    share = secs3 / max(1.0, plan["narrationEnd"])
    if plan.get("theme") == "casefile":
        R.gate("G13a", "Enough 3D reconstruction", share >= 0.15 and len(s3) >= 8,
               f"{len(s3)} shots, {share:.0%} of runtime", ">= 8 shots and >= 15%",
               ["Turn plan/map beats inside the building into scene3d shots (docs/18)"])
    sets = sorted({s["props"]["set"] for _, s in s3 if s.get("props", {}).get("set")})
    nosrc = []
    mine = {}
    for sp in sets:
        f = vdir / sp
        if not f.exists():
            nosrc.append(f"{sp}: missing")
            continue
        j = json.loads(f.read_text())
        if not [x for x in j.get("sources", []) if x.get("url") or x.get("ref")]:
            nosrc.append(f"{sp}: no sources")
        mine[set_print(j)] = sp
    R.gate("G13b", "Every 3D set is built from named real sources", not nosrc, f"{len(sets)} sets, {len(nosrc)} without sources",
           "0", nosrc + ["Add \"sources\": [{url | ref, what}] naming the plans, reports and photos each set follows"])
    reused = []
    cams = {}
    for _, s in s3:
        cams.setdefault(json.dumps(s["props"].get("cam"), sort_keys=True), []).append(s.get("id"))
    dup_in = [v for v in cams.values() if len(v) > 1]
    for other in (ROOT / "videos").glob("*/*/sets/*.json"):
        if other.parent.parent.resolve() == vdir.resolve():
            continue
        try:
            fp = set_print(json.loads(other.read_text()))
        except Exception:
            continue
        if fp in mine:
            reused.append(f"{mine[fp]} = {other.relative_to(ROOT)}")
    for other in (ROOT / "videos").glob("*/*/shots.json"):
        if other.parent.resolve() == vdir.resolve():
            continue
        for s in json.loads(other.read_text()).get("shots", []):
            if s.get("kind") == "scene3d" and json.dumps(s["props"].get("cam"), sort_keys=True) in cams:
                reused.append(f"camera move of {s.get('id')} in {other.parent.name}")
    R.gate("G13c", "No 3D set or camera move reused whole", not reused and not dup_in,
           f"{len(reused)} reused, {len(dup_in)} repeated inside this video", "0",
           reused + [f"same camera: {', '.join(v)}" for v in dup_in] + ["Build this case's own set; vary camera paths"])
    # G13d-f living people (owner feedback 2026-11-25: 001's figures were static mannequins that slid through tables).
    # Film mode needs animated rigs; in every mode people walk around furniture and at a human speed on screen.
    sys.path.insert(0, str(ROOT / "pipeline" / "render3d"))
    import nav
    film = edit_profile(vdir)["mode"] == "film"
    dummies, hits, fast = [], [], []
    for sp in sets:
        f = vdir / sp
        if not f.exists():
            continue
        j = json.loads(f.read_text())
        if not j.get("actors"):
            continue
        if j.get("people", "rig") == "mannequin":
            dummies.append(f"{sp}: \"people\": \"mannequin\"")
        mine3 = []
        for i, s in s3:
            if s["props"].get("set") != sp or not s["props"].get("story"):
                continue
            sid = s.get("id") or f"s{i + 1:03d}"
            if sid in by:
                st = s["props"]["story"]
                mine3.append((sid, nav.secs(st[0]), nav.secs(st[-1]), round((by[sid]["to"] - by[sid]["from"]) * 30)))
        h, fa = nav.check(j, mine3)
        hits += [f"{sp}: {x}" for x in h]
        fast += fa
    if film:
        R.gate("G13d", "People are animated characters, not mannequins", not dummies, f"{len(dummies)} sets with mannequins", "0",
               dummies + ["Drop \"people\": \"mannequin\" so the set uses the rigged, animated characters (characters.py)"])
    R.gate("G13e", "Nobody walks through walls or furniture", not hits, f"{len(hits)} collisions", "0",
           hits[:12] + ["Move the key positions off the furniture, or add a door gap; nav.py routes around everything else"])
    R.gate("G13f", "People move at human speed on screen", not fast, f"{len(fast)} shots too fast", f"<= {nav.MAX_SPEED:.0f} m/s on screen",
           fast[:12] + ["Give the shot more screen time or a shorter story span (story time should run close to real time)"])


def ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-f", "null", "-"], capture_output=True, text=True).stderr


def render_gates(vdir, pub, mp4):
    R = Report("render")
    plan = json.loads((pub / "plan.json").read_text())
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,r_frame_rate,codec_type:format=duration", "-of", "json", str(mp4)]))
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    dur = float(probe["format"]["duration"])
    R.gate("R1", "Format", v["width"] == 1920 and v["height"] == 1080 and v["r_frame_rate"] == "30/1", f"{v['width']}x{v['height']} {v['r_frame_rate']}", "1920x1080 30fps")
    R.gate("R2", "Length (mid-roll ads)", dur >= 480, f"{dur / 60:.1f} min", ">= 8:00")
    end = plan["narrationEnd"]
    frz = ff(["-i", str(mp4), "-vf", "freezedetect=n=0.002:d=1.6", "-an"])
    frozen = [(float(a), float(b)) for a, b in re.findall(r"freeze_start: ([\d.]+)[\s\S]*?freeze_end: ([\d.]+)", frz)]
    frozen = [x for x in frozen if x[0] < end - 0.5]
    R.gate("R3", "No frozen picture", not frozen, f"{len(frozen)} freezes", "none >= 1.6 s", [f"static frame {a:.1f}-{b:.1f} s: add motion" for a, b in frozen])
    blk = ff(["-i", str(mp4), "-vf", "blackdetect=d=0.4:pix_th=0.08", "-an"])
    blacks = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", blk) if float(a) > 0.2]
    R.gate("R4", "No black gaps", not blacks, f"{len(blacks)}", "0", [f"black {a:.1f}-{b:.1f} s" for a, b in blacks])
    loud = ff(["-i", str(mp4), "-vn", "-af", "ebur128=peak=true"])
    I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)[-1])
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", loud)
    tp = float(tp[-1]) if tp else 0.0
    R.gate("R5a", "Loudness", -15.0 <= I <= -13.0, f"{I} LUFS", "-14 +/- 1 LUFS")
    R.gate("R5b", "True peak", tp <= -0.9, f"{tp} dBTP", "<= -1 dBTP")
    sil = ff(["-i", str(mp4), "-vn", "-af", "silencedetect=n=-45dB:d=1.2"])
    gaps = [(float(a), float(b)) for a, b in re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", sil)]
    gaps = [g for g in gaps if g[0] < end and not any(d - 1.5 < g[0] < d + 0.5 for d in plan["drops"])]
    R.gate("R6", "No dead air", not gaps, f"{len(gaps)} gaps", "none >= 1.2 s (except planned drops)", [f"silence {a:.1f}-{b:.1f} s" for a, b in gaps])
    sc = ff(["-i", str(mp4), "-vf", "scdet=threshold=8", "-an"])
    cuts = len(re.findall(r"lavfi\.scd\.time", sc))
    R.gate("R7", "Measured visual change rate", cuts / (end / 60) >= 12, f"{cuts / (end / 60):.1f}/min", ">= 12 per minute")
    sys.path.insert(0, str(ROOT / "pipeline/audio"))
    mix_gates(R, vdir, pub, mp4.parent / "music.wav")
    sfx_gates(R, vdir, pub, mp4.parent / "sfx.wav")
    judge_gate(R, vdir, pub, mp4)
    sheets(vdir, plan, mp4)
    return R


def sheets(vdir, plan, mp4):
    """One frame per shot (at 60%), labelled, 4x4 per sheet: the input of the visual review."""
    from PIL import Image, ImageDraw, ImageFont
    out = vdir / "build/review"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("sheet-*.jpg"):
        old.unlink()
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    shots = plan["shots"]
    tw, th = 480, 270
    for n in range(0, len(shots), 16):
        grp = shots[n:n + 16]
        img = Image.new("RGB", (4 * tw, 4 * (th + 28)), (15, 15, 15))
        d = ImageDraw.Draw(img)
        for i, s in enumerate(grp):
            t = s["from"] + (s["to"] - s["from"]) * 0.6
            fr = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(mp4), "-frames:v", "1", "-vf", f"scale={tw}:{th}", "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True).stdout
            x, y = (i % 4) * tw, (i // 4) * (th + 28)
            try:
                import io
                img.paste(Image.open(io.BytesIO(fr)), (x, y))
            except Exception:
                pass
            d.text((x + 4, y + th + 4), f"{s['id']} {s['kind']} {s['from']:.1f}s | {s.get('shows', '')}"[:52], fill=(255, 212, 59), font=font)
        img.save(out / f"sheet-{n // 16 + 1:02d}.jpg", quality=78)


THUMB_TICKS = ("readable_168", "no_collision", "bg_not_brand", "one_idea_each", "paid_off_60s")


def final_gates(vdir):
    """The visual review: a reviewer scores every sheet; any shot marked fail or any axis < 8 blocks release."""
    R = Report("final")
    for st_ in ("plan", "render"):
        p = vdir / f"build/review/{st_}.json"
        ok = p.exists() and json.loads(p.read_text())["pass"]
        R.gate(f"F-{st_}", f"{st_} gates passed", ok, "pass" if ok else "missing/failed", "pass")
    vp = vdir / "review/visual.json"
    if not vp.exists():
        R.gate("F-visual", "Visual review done", False, "missing", "review/visual.json", ["Run the visual review (docs/10 section 6) on build/review/sheet-*.jpg"])
        return R
    v = json.loads(vp.read_text())
    fails = [s for s in v.get("shots", []) if s.get("verdict") != "pass"]
    R.gate("F-shots", "Every shot passes visual review", not fails, f"{len(fails)} failed", "0", [f"{s['id']}: {s.get('note', '')}" for s in fails])
    low = {k: x for k, x in v.get("scores", {}).items() if x < 8}
    R.gate("F-scores", "Craft scores", not low and v.get("scores"), json.dumps(v.get("scores")), "every axis >= 8/10", [f"{k} scored {x}: {v.get('notes', {}).get(k, '')}" for k, x in low.items()])
    # Thumbnails (docs/13): the automatic gate T1-T12 passed and the reviewer ticked every manual check on the sheet.
    tp = vdir / "build/review/thumbs.json"
    tok = tp.exists() and json.loads(tp.read_text())["pass"]
    R.gate("F-thumbs", "Thumbnail gate passed", tok, "pass" if tok else "missing/failed", "build/review/thumbs.json pass",
           ["Run the Thumbnail workflow (docs/13) and fix the failing variants"])
    ticks = v.get("thumbs", {}).get("checks", {})
    open_ = [k for k in THUMB_TICKS if ticks.get(k) is not True]
    R.gate("F-thumb-review", "Thumbnail sheet reviewed", not open_, f"{len(THUMB_TICKS) - len(open_)}/{len(THUMB_TICKS)} ticked", "all ticked",
           [f"review/visual.json thumbs.checks.{k}: tick after checking thumbs-sheet.jpg" for k in open_])
    # Owner gate (docs/10 stage 11): the owner approved both the video and the picked thumbnail, in his own words.
    own = v.get("owner", {})
    miss = [k for k in ("video", "thumbnail") if not str(own.get(k, "")).startswith("approved")]
    R.gate("F-owner", "Owner approved video and thumbnail", not miss, json.dumps(own) if own else "not recorded", "owner.video and owner.thumbnail 'approved <date>'",
           [f"review/visual.json owner.{k}: show the owner and record 'approved <date>' only after he says so" for k in miss])
    return R


if __name__ == "__main__":
    stage, vdir = sys.argv[1], Path(sys.argv[2])
    if stage == "plan":
        rep = plan_gates(vdir, Path(sys.argv[3]))
    elif stage == "sheets":  # rebuild only the review sheets: gates.py sheets <videoDir> <publicDir> <video.mp4>
        sheets(vdir, json.loads((Path(sys.argv[3]) / "plan.json").read_text()), Path(sys.argv[4]))
        sys.exit(0)
    elif stage == "render":
        rep = render_gates(vdir, Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        rep = final_gates(vdir)
    rep.write(vdir)
    sys.exit(0 if rep.passed else 1)
