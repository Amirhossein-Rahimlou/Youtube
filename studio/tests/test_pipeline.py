"""The whole production state machine for one long video, in a temporary copy of the channel folders.
The web (Wikipedia) and the models are test doubles; everything else is the real code path."""
import json
import re
import shutil
import time
from datetime import date

import pytest

from studio import scheduler
from studio.agents import topics
from studio.config import ROOT
from studio.orchestrator import Studio
from studio.research import Research
from studio.tests.test_queue import add_worker

TEXT = ("Acme Corporation was founded in 1950 in Ohio by an engineer. In 1975 Acme opened its first factory with 300 workers. "
        "By 1999 Acme had 12,000 employees across 9 states. In 2008 Acme borrowed $4 billion to buy a rival. "
        "In 2015 revenue reached $18 billion, a record for the company. In 2019 Acme closed 40 stores. "
        "In 2022 Acme's debt rose to $7 billion. In 2024 the share price fell 63 percent in one year. "
        "In 2025 Acme cut 2,500 jobs at its Ohio plant. Analysts said in 2026 that Acme had 14 months of cash left.")
SENTS = [s for s in re.split(r"(?<=\.)\s+", TEXT) if s]


def responder(body):
    props = (body.get("format") or {}).get("properties", {})
    if "facts" in props:  # like a good model: only sentences that are in the chunk it was given
        chunk = body["prompt"].split("Text:\n", 1)[1].split("\n\nExtract", 1)[0]
        return json.dumps({"facts": [{"claim": s, "number": " ".join(re.findall(r"\d[\d,]*", s)), "date": "", "quote": ""}
                                     for s in SENTS if s in chunk]})
    if "sections" in props:
        return json.dumps({"title": "Acme Had $18 Billion. Then It Ran Out of Cash", "sections": [
            {"heading": h, "goal": "explain this part of the story clearly", "fact_ids": [i, i + 1], "open_loop": "So what went wrong next?"}
            for i, h in enumerate(["Cold open", "The factory", "The loan", "The record", "The debt", "The end"])]})
    if "narration" in props and "cues" in props:
        nums = re.findall(r"\d[\d,]*", body["prompt"].split("Facts:")[1])[:2]
        para = " ".join(["The company grew fast and people trusted it." for _ in range(12)])
        narr = f"In {nums[0] if nums else '1950'} everything changed for Acme. Nobody saw it coming.\n\n{para}\n\n{para}\n\nBut why did it fail?"
        return json.dumps({"narration": narr, "cues": [{"before": "everything changed", "cue": "Kinetic text: everything changed"},
                                                       {"before": "The company grew", "cue": "Photo: Acme factory in Ohio"},
                                                       {"before": "why did it fail", "cue": "A strange old machine turning"}]})
    if "clarity" in props:
        return json.dumps({"clarity": 8, "curiosity": 8, "stakes": 7, "fix": "name the cash number first"})
    if "kind" in props:
        return json.dumps({"kind": "clip", "text": "", "search": "old factory machine"})
    if "angles" in props:
        return json.dumps({"angles": [{"title": "Acme Had $18 Billion. Then It Ran Out", "angle": "how debt beat a record year",
                                       "hook": "In 2015 Acme made a record. In 2026 it has 14 months of cash."}]})
    return "{}"


@pytest.fixture
def studio(studio_env, tmp_path, monkeypatch):
    db, settings, srv = studio_env
    root = tmp_path / "repo"
    shutil.copytree(ROOT / "channels", root / "channels")
    (root / "videos/economics").mkdir(parents=True)
    t = root / "research/topics/acme-collapse"
    t.mkdir(parents=True)
    (t / "data.json").write_text(json.dumps({"score": {"demand": 30, "proof": 20, "gap": 20, "rpm": 10, "subtotal": 80, "high_potential": True},
                                             "videos": [{"title": "The Fall of Acme"}]}))
    srv.models = ["qwen3.5:4b", "qwen3.5:9b"]
    srv.answers["qwen3.5:4b"] = responder
    srv.answers["qwen3.5:9b"] = responder
    monkeypatch.setattr(Research, "wiki_search", lambda self, q, n=5, lang="en": [{"title": "Acme Corporation", "snippet": ""}])
    monkeypatch.setattr(Research, "wiki_text", lambda self, title, lang="en", max_chars=20000: {"title": title, "url": "https://en.wikipedia.org/wiki/Acme", "text": TEXT})
    monkeypatch.setattr(Research, "news", lambda self, q, n=10: [])
    st = Studio(db_path=settings.get("server.db_path"), config=settings.path, root=root)
    add_worker(st.db, "r1", "render-pc", cores=16, ram=32, caps=("python", "bash", "node", "ffmpeg", "internet", "youtube_api"))
    yield st, root


def run_controller(st):
    for _ in range(20):
        tid, tok = st.queue.claim_controller()
        if not tid:
            return
        st._exec(tid, tok)


def finish_worker_task(st, kind, files=None, result=None):
    t = st.db.one("SELECT id FROM tasks WHERE kind=? AND status='queued' ORDER BY created_at DESC", (kind,))
    assert t, f"no queued {kind}"
    tok = st.queue.assign(t["id"], "r1")
    st.queue.start(t["id"], "r1", tok)
    for rel, text in (files or {}).items():
        p = st.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    st.queue.complete(t["id"], "r1", tok, result or {})
    st.after_task(st.queue.get(t["id"]))


def content(st):
    return st.db.one("SELECT * FROM content ORDER BY id DESC")


def approve(st, gate):
    a = st.db.one("SELECT id FROM approvals WHERE gate=? AND decided_at IS NULL", (gate,))
    assert a, f"no open {gate} approval"
    st.approve(a["id"], "approve")


def test_long_video_from_topic_to_published(studio):
    st, root = studio
    topics.ingest(st.db, "economics", "acme-collapse", "long", root, assets=15)
    st.settings.set("scheduler.default_cadence", ["long"])
    rep = scheduler.tick(st, date.today())
    assert rep["started"] and rep["started"][0][2] == "acme-collapse", rep
    c = content(st)
    assert c["status"] == "waiting_owner" and c["video_dir"].startswith("videos/economics/001-acme-collapse")
    # no second production for the same channel and day; other channels without topics wait with a reason
    assert any("topic_seeds" in w[2] or "researching" in w[2] for w in rep["waiting"] if w[0] == "stories")

    approve(st, "topic")
    run_controller(st)  # ai.script
    d = root / c["video_dir"]
    script = (d / "script.md").read_text()
    assert "Status: DRAFT" in script and "## Cold open" in script and "[Kinetic text: everything changed.]" in script
    assert "wikipedia.org" in (d / "sources.md").read_text()
    run_controller(st)  # qa.script
    c = content(st)
    assert c["stage"] == "script_ok" and c["status"] == "waiting_owner", c
    qa = json.loads((d / "build/review/script.json").read_text())
    assert qa["pass"] and {g["id"] for g in qa["gates"]} >= {"Q1", "Q2", "Q4", "QH"}

    approve(st, "script")
    finish_worker_task(st, "voice.generate", {f"{c['video_dir']}/build/timeline.json": "{}"})
    run_controller(st)  # ai.storyboard
    sb = json.loads((d / "storyboard.json").read_text())
    assert {s["kind"] for s in sb["shots"]} >= {"kinetic", "photo", "clip"}
    assert json.loads((d / "scout.json").read_text())["needs"]
    finish_worker_task(st, "assets.scout")
    assert content(st)["status"] == "waiting_editor"
    (d / "shots.json").write_text("{}")
    (d / "assets.json").write_text("{}")
    scheduler.tick(st, date.today())
    assert content(st)["stage"] == "render"

    # render with a failed loudness gate: QA sends it back to render, once
    bad = {"stage": "render", "pass": False, "gates": [{"id": "R5a", "name": "Loudness", "ok": False, "blocker": True, "value": -18, "target": -14}]}
    finish_worker_task(st, "render.video", {f"{c['video_dir']}/build/review/render.json": json.dumps(bad)})
    run_controller(st)  # qa.video
    c = content(st)
    assert c["stage"] == "render" and c["fix_attempts"] == 1
    good = {"stage": "render", "pass": True, "gates": [{"id": "R5a", "name": "Loudness", "ok": True, "blocker": True}]}
    finish_worker_task(st, "render.video", {f"{c['video_dir']}/build/review/render.json": json.dumps(good)})
    run_controller(st)
    assert content(st)["stage"] == "final"
    approve(st, "final")
    finish_worker_task(st, "publish.upload_private", {f"{c['video_dir']}/published.json": "{}"})
    c = content(st)
    assert c["stage"] == "release" and c["status"] == "waiting_owner"  # public release needs the owner by default
    approve(st, "publish")
    t = st.db.one("SELECT payload FROM tasks WHERE kind='publish.golive'")
    assert json.loads(t["payload"])["video_dir"] == c["video_dir"]
    finish_worker_task(st, "publish.golive")
    assert content(st)["stage"] == "published"
    # model use was local only, and the cache answered repeated prompts
    assert st.db.scalar("SELECT COUNT(*) FROM cloud_ledger") == 0
    assert st.db.scalar("SELECT COUNT(*) FROM ai_calls WHERE route='CLOUD_ASSIST'") == 0


def test_script_qa_failure_loops_with_feedback_then_blocks(studio):
    st, root = studio
    st.settings.set("qa.max_fix_attempts", 1)
    st.settings.set("qa.script.min_words_long", 99999)  # impossible: forces failures
    topics.ingest(st.db, "economics", "acme-collapse", "long", root, assets=15)
    st.settings.set("scheduler.default_cadence", ["long"])
    scheduler.tick(st, date.today())
    approve(st, "topic")
    run_controller(st)
    run_controller(st)
    c = content(st)
    assert c["stage"] in ("script", "script_qa") and c["fix_attempts"] == 1
    t = st.db.one("SELECT payload FROM tasks WHERE kind='ai.script' ORDER BY created_at DESC")
    assert "Q1" in json.loads(t["payload"])["feedback"]
    run_controller(st)
    run_controller(st)
    c = content(st)
    assert c["status"] == "blocked" and "owner" in c["note"]


def test_isolation_between_channels(studio):
    st, root = studio
    from studio import channels
    channels.sync(st.db, root)
    ctx = channels.ChannelContext(channels.get(st.db, "economics"), root)
    with pytest.raises(channels.IsolationError):
        ctx.check_path("videos/stories/001-gardner-heist/script.md")
    with pytest.raises(channels.IsolationError):
        ctx.check_path("pipeline/render/src/index.ts")
    assert ctx.check_path("videos/economics/001-x/script.md")
    assert "Priced In" in ctx.brief() and "Minute Zero" not in ctx.brief()


def test_no_render_worker_means_no_new_production(studio):
    st, root = studio
    st.db.execute("UPDATE workers SET status='offline'")
    topics.ingest(st.db, "economics", "acme-collapse", "long", root, assets=15)
    rep = scheduler.tick(st, date.today())
    assert not rep["started"] and any("no render worker" in w[2] for w in rep["waiting"])


def test_weak_topic_is_never_produced(studio):
    st, root = studio
    (root / "research/topics/acme-collapse/data.json").write_text(json.dumps({"score": {"subtotal": 40, "high_potential": True}}))
    topics.ingest(st.db, "economics", "acme-collapse", "long", root, assets=15)
    rep = scheduler.tick(st, date.today())
    assert not [s for s in rep["started"] if s[0] == "economics"]


def test_missed_slot_moves_forward(studio):
    st, root = studio
    topics.ingest(st.db, "economics", "acme-collapse", "long", root, assets=15)
    scheduler.tick(st, date.today())
    c = content(st)
    st.db.execute("UPDATE plan_slots SET slot_date='2020-01-01' WHERE content_id=?", (c["id"],))
    assert scheduler.replan_missed(st, date.today()) == 1
    assert st.db.scalar("SELECT slot_date FROM plan_slots WHERE content_id=?", (c["id"],)) >= date.today().isoformat()
