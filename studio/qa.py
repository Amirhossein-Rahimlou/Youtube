"""Quality control and automatic fix routing.

Script QA (before the owner sees a script), Python rules Q1-Q8 plus one small-model rubric (qa.hook):
  Q1 length   Q2 hook short and concrete   Q3 enough sources   Q4 every number in the narration is in sources.md
  Q5 open loops   Q6 no banned phrases (filler, advice, begging)   Q7 spoken-length sentences   Q8 cue density
  QH hook rubric (clarity, curiosity, stakes; mean >= 7)

Video QA reuses the existing gates (pipeline/review/gates.py, short_gates.py, metadata.py, thumb_gate.py): it reads
their JSON reports from build/review/ and maps each failed blocker to the stage that must fix it. The scorecard
below covers every criterion the owner listed (script, facts, hook, retention, audio, picture fit, editing,
captions, SEO, thumbnail). Fix attempts are capped (qa.max_fix_attempts); past the cap the content stops for the
owner, with the full report kept.
"""
import json
import re
from pathlib import Path

from studio.agents.script import numbers_in

BANNED = [r"\bin this video\b", r"\blet'?s dive in\b", r"\bsmash (that|the) like\b", r"\bdon'?t forget to subscribe\b",
          r"\bwithout further ado\b", r"\byou should (buy|sell|invest)\b", r"\bfinancial advice\b(?! is not| is not)",
          r"\bguaranteed returns?\b", r"\bbuckle up\b"]

# Gate id prefix -> stage that fixes it (the production stages of studio/orchestrator.py).
ROUTES = [
    (r"^G0$", "edit"), (r"^G[1-3]", "edit"), (r"^G4[abc]", "assets"), (r"^G4d", "voice"), (r"^G5$", "script"),
    (r"^G6", "edit"), (r"^G7$", "edit"), (r"^G8$", "script"), (r"^G9$", "topic"), (r"^G1[0-3]", "edit"),
    (r"^G14", "edit"), (r"^G1[5-6]", "edit"), (r"^G17", "script"),
    (r"^R[1-7]", "render"), (r"^R(8|9|10)", "edit"), (r"^U", "seo"), (r"^T", "thumbnail"),
    (r"^S0$", "topic"), (r"^S[1-9]|^S10", "edit"), (r"^SR", "render"), (r"^Q", "script"), (r"^QH$", "script"),
]

SCORECARD = {
    "script quality": ["Q1", "Q5", "Q7", "G8"], "fact accuracy": ["Q3", "Q4", "G5"], "hook": ["Q2", "QH", "G1d", "G1e", "G17a", "S2"],
    "retention": ["G17", "G1", "R7", "S3"], "audio": ["R5", "R6", "R8", "R9", "R10", "G4d", "G6", "G11", "G14"],
    "picture fit": ["G3", "G4a", "G13", "G15", "S5"], "editing": ["G2", "G12", "G16", "G7", "S8", "S10"],
    "captions": ["U", "S4"], "seo": ["U"], "thumbnail": ["T"],
}


def route_for(gate_id):
    for rx, stage in ROUTES:
        if re.match(rx, gate_id):
            return stage
    return "edit"


def split_script(text):
    """(narration paragraphs per section, cue count). Skips headers, cues and the status block."""
    sections, cues, cur = [], 0, None
    for l in text.splitlines():
        s = l.strip()
        if s.startswith("## "):
            cur = []
            sections.append(cur)
        elif re.match(r"^\[.*\]$", s):
            cues += 1
        elif s and cur is not None and not s.startswith("#"):
            cur.append(s)
    return sections, cues


def script_gates(script_md, sources_md, fmt, conf, gw=None, task_id=None):
    rows = []

    def gate(gid, name, ok, value, target, blocker=True):
        rows.append({"id": gid, "name": name, "ok": bool(ok), "value": value, "target": target, "blocker": blocker})

    sections, cues = split_script(script_md)
    narration = "\n".join(p for s in sections for p in s)
    words = len(narration.split())
    minw = conf.get("min_words_short" if fmt == "short" else "min_words_long", 0)
    gate("Q1", "Length", words >= minw, words, f">= {minw} words")
    first = next((p for s in sections for p in s), "")
    hook_words = len(first.split())
    gate("Q2", "Hook short and concrete", 0 < hook_words <= conf.get("max_hook_words", 70) and (bool(numbers_in(first)) or "?" in first),
         f"{hook_words} words, number or question: {bool(numbers_in(first)) or '?' in first}", f"<= {conf.get('max_hook_words', 70)} words with a number or question")
    src_rows = [l for l in sources_md.splitlines() if l.startswith("|") and not re.match(r"^\|\s*-", l) and "Claim" not in l]
    gate("Q3", "Sources", len(src_rows) >= (2 if fmt == "short" else conf.get("min_sources", 5)), len(src_rows), f">= {conf.get('min_sources', 5)} rows")
    missing = sorted(n for n in numbers_in(narration) - numbers_in(sources_md) if len(n) > 1)
    gate("Q4", "Every number is in sources.md", not missing, ", ".join(missing[:8]) or "all found", "0 missing")
    if fmt != "short":
        with_q = sum(1 for s in sections[:-1] if any("?" in p for p in s))
        need = max(1, (len(sections) - 1) // 2)
        gate("Q5", "Open loops", with_q >= need, f"{with_q} of {max(len(sections) - 1, 0)} sections ask a question", f">= {need}")
    hits = [rx for rx in BANNED if re.search(rx, narration, re.I)]
    gate("Q6", "No filler, advice or begging", not hits, ", ".join(hits) or "none", "none")
    sents = [s for s in re.split(r"(?<=[.!?])\s+", narration) if s.strip()]
    avg = round(sum(len(s.split()) for s in sents) / max(len(sents), 1), 1)
    gate("Q7", "Spoken-length sentences", avg <= 20, avg, "<= 20 words on average")
    if fmt != "short":
        per = round(words / max(cues, 1), 1)
        gate("Q8", "Visual cue density", per <= 45, f"1 cue per {per} words", "<= 45 words per cue", blocker=False)
    if gw is not None and first:
        try:
            r = gw.run("qa.hook", f"Rate the opening of a YouTube documentary for a first-time viewer.\nOpening:\n\"{first[:700]}\"\n"
                                  "Scores 0-10: clarity (instantly clear what this is about), curiosity (a question you need answered), "
                                  "stakes (why it matters). `fix`: one concrete rewrite suggestion.", task_id=task_id).data
            mean = round((r["clarity"] + r["curiosity"] + r["stakes"]) / 3, 1)
            gate("QH", "Hook rubric (local model)", mean >= 7, f"{mean} ({r['fix'][:120]})", "mean >= 7")
        except Exception as e:  # the rubric is advisory when no model can answer
            gate("QH", "Hook rubric (local model)", False, f"not available: {str(e)[:120]}", "mean >= 7", blocker=False)
    passed = all(r["ok"] for r in rows if r["blocker"])
    return {"stage": "script", "pass": passed, "gates": rows,
            "fixes": [f"[{r['id']}] {r['name']}: {r['value']} (target {r['target']})" for r in rows if not r["ok"]]}


def read_reports(video_dir):
    out = {}
    for name in ("plan", "render", "upload", "thumbs", "final", "script"):
        p = Path(video_dir) / "build" / "review" / f"{name}.json"
        if p.exists():
            try:
                out[name] = json.loads(p.read_text())
            except ValueError:
                pass
    return out


def evaluate(reports):
    """Failed blockers, the stage to send the content back to (earliest in the pipeline wins), and the scorecard."""
    order = ["topic", "script", "voice", "assets", "edit", "render", "thumbnail", "seo"]
    failed = []
    for name, rep in reports.items():
        for g in rep.get("gates", []):
            if not g.get("ok") and g.get("blocker", True):
                failed.append({"report": name, **g, "route": route_for(g["id"])})
    card = {}
    all_gates = [g for rep in reports.values() for g in rep.get("gates", [])]
    for crit, prefixes in SCORECARD.items():
        gs = [g for g in all_gates if any(g["id"].startswith(p) for p in prefixes)]
        card[crit] = {"checked": len(gs), "failed": sum(1 for g in gs if not g.get("ok") and g.get("blocker", True)),
                      "status": "not checked yet" if not gs else ("pass" if all(g.get("ok") or not g.get("blocker", True) for g in gs) else "fail")}
    stage = min((f["route"] for f in failed), key=order.index, default=None)
    return {"pass": not failed, "failed": failed, "route_to": stage, "scorecard": card}
