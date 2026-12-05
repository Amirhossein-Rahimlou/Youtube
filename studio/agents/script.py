"""Script agent (OPTIMIZED_LOCAL): writes script.md + sources.md drafts in the existing format (docs/10) with
small local models, by splitting the job so each model call is small and checkable.

  1. Facts      (Python + research.facts on the small model): Wikipedia/news text -> rule filter (sentences with
                numbers or years) -> chunks -> JSON facts. Python dedupes and numbers them; each keeps its URL.
  2. Outline    (script.outline, large model): sections that cite fact ids. Python checks the ids exist.
  3. Sections   (script.section, large model, one call per section): only that section's facts go in.
                Python checks length and that EVERY number in the narration is in those facts (no invented numbers).
  4. Assembly   (Python): script.md (headings, [cue] lines, status: draft awaiting owner approval) and sources.md.

The owner's script approval gate stays: the result is a draft, never auto-approved.
"""
import re
from pathlib import Path

from studio.research import Research, candidate_sentences, chunks

WPM = 153  # measured on Priced In 002
NUM_TOKEN = re.compile(r"\d[\d,.]*")


def norm_num(s):
    return s.replace(",", "").rstrip(".")


def numbers_in(text):
    return {norm_num(n) for n in NUM_TOKEN.findall(text) if norm_num(n)}


def words_to_numbers_ok(narration, facts):
    """Every digit-number in the narration must appear in the facts given for this section (years included)."""
    allowed = set()
    for f in facts:
        allowed |= numbers_in(" ".join(str(f.get(k, "")) for k in ("claim", "number", "date", "quote")))
    bad = [n for n in numbers_in(narration) if n not in allowed and len(n) > 1]
    return bad


def dedupe(facts):
    seen, out = set(), []
    for f in facts:
        key = re.sub(r"[^a-z0-9 ]", "", f["claim"].lower())
        key = " ".join(sorted(set(key.split())))[:160]
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    return out


def gather_facts(gw, research, topic_title, queries, task_id=None, max_sources=3, max_facts=40):
    docs = []
    for q in queries[:2]:
        for hit in research.wiki_search(q, n=3):
            if len(docs) >= max_sources:
                break
            if any(d["title"] == hit["title"] for d in docs):
                continue
            docs.append(research.wiki_text(hit["title"]))
    news = []
    try:
        news = research.news(topic_title, n=8)
    except Exception:  # news is optional
        pass
    facts = []
    for d in docs:
        sents = candidate_sentences(d["text"], limit=60)
        for ch in chunks("\n".join(sents), size=3000):
            r = gw.run("research.facts", f"Source: {d['title']}\nText:\n{ch}\n\nExtract up to 12 facts that contain a number or a date. "
                                         "Copy numbers exactly as written. Do not add anything that is not in the text.", task_id=task_id,
                       check=lambda data, ch=ch: [f"number {n} not in text" for f in data["facts"] for n in numbers_in(f.get("number", "")) if n not in numbers_in(ch)][:5])
            for f in r.data["facts"]:
                f["source"] = d["url"] or d["title"]
                facts.append(f)
    for n in news:
        facts.append({"claim": n["title"], "number": "", "date": n.get("date", ""), "quote": "", "source": n["url"]})
    facts = dedupe(facts)[:max_facts]
    for i, f in enumerate(facts):
        f["id"] = i
    return facts


def fb(feedback):
    return f"\nThe previous draft was rejected. Fix these points: {feedback}\n" if feedback else ""


def outline(gw, ctx, topic, facts, minutes, task_id=None, feedback=None):
    n_sections = max(4, min(9, round(minutes / 1.3)))
    lines = "\n".join(f"{f['id']}: {f['claim']}" for f in facts)
    prompt = (f"{ctx.brief()}\nVideo topic: {topic['title']}\nAngle: {topic.get('angle') or ''}\n"
              f"Plan a {minutes}-minute documentary script in {n_sections} sections. The first section is a cold open that "
              f"starts with the most surprising fact. Each section cites the fact ids it uses and ends with an open loop "
              f"(a question that makes the viewer stay), except the last.{fb(feedback)}\nFacts:\n{lines}")
    ids = {f["id"] for f in facts}
    return gw.run("script.outline", prompt, task_id=task_id,
                  check=lambda d: [f"unknown fact id {i}" for s in d["sections"] for i in s["fact_ids"] if i not in ids][:5]
                  + ([] if len(d["sections"]) >= 3 else ["too few sections"])).data


def section(gw, ctx, plan, sec, i, facts_by_id, words, prev_tail, task_id=None, feedback=None):
    fs = [facts_by_id[k] for k in sec["fact_ids"] if k in facts_by_id]
    flist = "\n".join(f"- {f['claim']}" + (f" ({f['number']})" if f.get("number") else "") for f in fs) or "- (no numbers; tell the story)"
    prompt = (f"{ctx.brief()}\nVideo: {plan['title']}\nSection {i + 1} of {len(plan['sections'])}: {sec['heading']}\n"
              f"Goal: {sec['goal']}\nPrevious section ended with: \"{prev_tail}\"\n"
              f"Write about {words} words of spoken narration: short sentences, concrete, no filler, no investment advice. "
              f"Use ONLY these facts; write numbers as digits exactly as given; never invent a number.{fb(feedback)}\nFacts:\n{flist}\n"
              + (f"End with this open loop: {sec['open_loop']}\n" if sec.get("open_loop") else "")
              + "Also give visual cues: for each, `before` is a short exact phrase from your narration where the visual "
                "starts, and `cue` says what is on screen (e.g. 'Kinetic text: ...', 'Map: ...', 'Photo: ...', 'Number: ...').")

    def check(d):
        errs = []
        n = len(d["narration"].split())
        if not (0.6 * words <= n <= 1.5 * words):
            errs.append(f"narration has {n} words, target {words}")
        bad = words_to_numbers_ok(d["narration"], fs)
        if bad:
            errs.append(f"numbers not in the facts: {', '.join(bad[:5])}")
        return errs
    return gw.run("script.section", prompt, task_id=task_id, check=check).data


def assemble(plan, sections, facts, topic, minutes):
    out = [f"# {plan['title']}", "",
           "Status: DRAFT written by the local studio, awaiting owner approval (docs/10 human gate 2)",
           f"Target: {minutes} minutes at about {WPM} words per minute. Narration only is read by the voice.",
           "Lines in [brackets] are visual cues for the render stage, not narration. No investment advice.",
           "Every number has a row in sources.md.", "", "---", ""]
    t = 0.0
    for sec, body in zip(plan["sections"], sections):
        out.append(f"## {sec['heading']} ({int(t // 60)}:{int(t % 60):02d})")
        out.append("")
        narr = body["narration"].strip()
        paras = [p.strip() for p in re.split(r"\n\s*\n", narr) if p.strip()]
        cues = list(body.get("cues", []))
        for p in paras:
            for c in [c for c in cues if c["before"].lower() in p.lower()]:
                out += [f"[{c['cue'].strip().rstrip('.')}.]", ""]
                cues.remove(c)
            out += [p, ""]
        for c in cues:  # anchors the model misquoted: keep the cue at the section end for the editor
            out += [f"[{c['cue'].strip().rstrip('.')}.]", ""]
        t += len(narr.split()) / WPM * 60
    src = ["# Sources and fact check", "", "Every number in the script, with its source. Facts were extracted from the",
           "listed pages by the local model and number-checked against the page text; recheck before the voice step.", "",
           "| # | Claim | Value | Source |", "|---|-------|-------|--------|"]
    used = {i for s in plan["sections"] for i in s["fact_ids"]}
    for f in facts:
        if f["id"] in used:
            src.append(f"| {f['id']} | {f['claim'].replace('|', '/')} | {(f.get('number') or f.get('date') or '').replace('|', '/')} | {f['source']} |")
    return "\n".join(out).rstrip() + "\n", "\n".join(src) + "\n", round(t / 60, 1)


def write_long(gw, db, settings, ctx, topic, video_dir, task_id=None, feedback=None):
    minutes = (ctx.p.get("format") or {}).get("long_form_minutes", [10, 12])[0]
    research = Research(db, settings)
    queries = [topic["title"]] + [topic["slug"].replace("-", " ")]
    facts = gather_facts(gw, research, topic["title"], queries, task_id)
    if len(facts) < 8:
        raise RuntimeError(f"only {len(facts)} facts found for {topic['slug']}: not enough for a documentary")
    plan = outline(gw, ctx, topic, facts, minutes, task_id, feedback)
    by_id = {f["id"]: f for f in facts}
    words = int(minutes * WPM / len(plan["sections"]))
    bodies, tail = [], "(start of video)"
    for i, s in enumerate(plan["sections"]):
        b = section(gw, ctx, plan, s, i, by_id, words, tail, task_id, feedback)
        bodies.append(b)
        tail = b["narration"].strip().split(".")[-2][-160:] if "." in b["narration"] else b["narration"][-160:]
    script, sources, est = assemble(plan, bodies, facts, topic, minutes)
    d = Path(video_dir)
    ctx.check_path(d.relative_to(ctx.root) if d.is_absolute() else d)
    d.mkdir(parents=True, exist_ok=True)
    (d / "script.md").write_text(script, encoding="utf-8")
    (d / "sources.md").write_text(sources, encoding="utf-8")
    return {"video_dir": str(d.relative_to(ctx.root)), "minutes_est": est, "facts": len(facts), "sections": len(plan["sections"])}


def write_short(gw, db, settings, ctx, topic, video_dir, task_id=None, feedback=None):
    research = Research(db, settings)
    facts = gather_facts(gw, research, topic["title"], [topic["title"]], task_id, max_sources=1, max_facts=12)
    flist = "\n".join(f"- {f['claim']}" for f in facts[:8])
    r = gw.run("script.short", f"{ctx.brief()}\nWrite a 45-60 second YouTube Short about: {topic['title']}.\n"
                               f"First line is the hook (under 2 seconds to say). Use only these facts, digits exactly as given:{fb(feedback)}\n{flist}",
               task_id=task_id, check=lambda d: [f"number {n} not in facts" for n in words_to_numbers_ok(d["narration"], facts[:8])][:3]).data
    d = Path(video_dir)
    ctx.check_path(d.relative_to(ctx.root) if d.is_absolute() else d)
    d.mkdir(parents=True, exist_ok=True)
    (d / "script.md").write_text(f"# {topic['title']}\n\nStatus: DRAFT written by the local studio, awaiting owner approval\n\n---\n\n"
                                 f"## Hook\n\n{r['hook']}\n\n## Body\n\n{r['narration']}\n\n## Payoff\n\n{r['payoff']}\n", encoding="utf-8")
    (d / "sources.md").write_text("# Sources\n\n| Claim | Source |\n|---|---|\n" + "".join(f"| {f['claim']} | {f['source']} |\n" for f in facts[:8]), encoding="utf-8")
    return {"video_dir": str(d.relative_to(ctx.root)), "facts": len(facts)}
