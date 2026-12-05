"""Studio core: the Local AI Controller. Owns the database, the queue, the workers, the model gateway, the channel
profiles, the production state machine of every content item, and the autonomous scheduler.

Decisions are made by rules in Python (this file and scheduler.py); models are called only inside the agents for
the capabilities in studio/ai/capabilities.py. Background loop (every few seconds): offline detection, lease reaper,
dependency promotion, rebalancing, dispatch to workers, and the controller's own executor for controller tasks.
"""
import shutil
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from studio import analytics, channels, log, qa
from studio.agents import script as script_agent
from studio.agents import storyboard, topics
from studio.ai.gateway import Gateway, LocalAIFailed, NeedsOwner
from studio.allocation import dispatch
from studio.config import ROOT, Settings
from studio.db import DB, j, unj
from studio.research import Research
from studio.tasks.queue import Queue
from studio.workers.registry import Registry

L = log.get("core")

# Production state machine. stage -> (task kind | gate, next stage). "gate:<name>" waits for the owner
# (approvals table) unless the channel removed that gate from studio.human_gates; "wait:editor" waits for files.
LONG = [
    ("topic", "gate:topic", "script"),
    ("script", "ai.script", "script_qa"),
    ("script_qa", "qa.script", "script_ok"),
    ("script_ok", "gate:script", "voice"),
    ("voice", "voice.generate", "storyboard"),
    ("storyboard", "ai.storyboard", "scout"),
    ("scout", "assets.scout", "edit"),
    ("edit", "wait:editor", "render"),
    ("render", "render.video", "video_qa"),
    ("video_qa", "qa.video", "final"),
    ("final", "gate:final", "upload"),
    ("upload", "publish.upload_private", "release"),
    ("release", "gate:publish", "golive"),
    ("golive", "publish.golive", "published"),
]
SHORT = [(s, ("ai.short_script" if k == "ai.script" else k), n) for s, k, n in LONG]
STAGE_ORDER = [s for s, _, _ in LONG] + ["published"]
QA_STAGE_TO_PIPELINE = {"topic": "topic", "script": "script", "voice": "voice", "assets": "scout", "edit": "edit",
                        "render": "render", "thumbnail": "render", "seo": "render"}


def machine(fmt):
    return {s: (k, n) for s, k, n in (SHORT if fmt == "short" else LONG)}


class Studio:
    def __init__(self, db_path=None, config=None, root=ROOT):
        log.setup()
        self.root = Path(root)
        self.settings = Settings(None, config)
        self.db = DB(db_path or self.settings.path_setting("server.db_path"))
        self.settings.db = self.db
        self.settings.reload()
        self.queue = Queue(self.db, self.settings)
        self.registry = Registry(self.db, self.settings)
        self.gw = Gateway(self.db, self.settings)
        self.research = Research(self.db, self.settings)
        self._stop = threading.Event()
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="controller")
        self._inflight = set()
        self._last = {}
        channels.sync(self.db, self.root)

    # ===== background loop =====
    def tick_fast(self):
        self.registry.mark_offline()
        self.queue.reap()
        self.queue.unassign_stale()
        self.queue.promote()
        dispatch(self.db, self.queue)
        self.run_controller_tasks()

    def loop(self):
        from studio import scheduler
        self.queue.reap()  # restart recovery
        while not self._stop.is_set():
            try:
                self.tick_fast()
                now = time.time()
                if now - self._last.get("sched", 0) >= float(self.settings.get("scheduler.tick_seconds", 300)):
                    self._last["sched"] = now
                    scheduler.tick(self)
                if now - self._last.get("backup", 0) >= 86400:
                    self._last["backup"] = now
                    self.queue.create("maint.backup", idem_key="backup:" + time.strftime("%Y-%m-%d"), priority=10)
                    self.queue.create("maint.cleanup", idem_key="cleanup:" + time.strftime("%Y-%m-%d"), priority=5)
            except Exception:
                log.event(L, "loop error", 40, error=traceback.format_exc()[-1500:])
                self.db.event("core", traceback.format_exc()[-500:], "error")
            self._stop.wait(3)

    def start(self):
        threading.Thread(target=self.loop, daemon=True, name="studio-loop").start()

    def stop(self):
        self._stop.set()
        self._pool.shutdown(wait=False, cancel_futures=True)

    # ===== controller task executor =====
    def run_controller_tasks(self):
        while len(self._inflight) < 2:
            tid, token = self.queue.claim_controller()
            if not tid:
                return
            self._inflight.add(tid)
            self._pool.submit(self._exec, tid, token)

    def _exec(self, tid, token):
        try:
            self.queue.start(tid, "controller", token)
            t = self.queue.get(tid)
            handler = getattr(self, "do_" + t["kind"].replace(".", "_"))
            result = handler(t) or {}
            self.queue.complete(tid, "controller", token, result)
            self.after_task(self.queue.get(tid))
        except NeedsOwner as e:
            self.queue.log(tid, [f"needs owner: {e.reason}"] + [str(a)[:300] for a in e.attempts])
            self.queue.fail(tid, "controller", token, f"NeedsOwner: {e.reason}", retryable=False)
            self.block(self.queue.get(tid), f"local AI could not do {e.capability}; cloud not allowed: {e.reason}")
        except LocalAIFailed as e:
            self.queue.log(tid, [str(a)[:300] for a in e.attempts])
            st = self.queue.fail(tid, "controller", token, str(e), retryable=True)
            if st == "failed":
                self.block(self.queue.get(tid), str(e))
        except Exception as e:
            self.queue.log(tid, traceback.format_exc().splitlines()[-30:])
            try:
                st = self.queue.fail(tid, "controller", token, f"{type(e).__name__}: {e}", retryable=True)
                if st == "failed":
                    self.block(self.queue.get(tid), f"{type(e).__name__}: {e}")
            except Exception:
                pass
        finally:
            self._inflight.discard(tid)

    # ----- handlers (one per controller kind) -----
    def _content(self, t):
        c = self.db.one("SELECT * FROM content WHERE id=?", (t["content_id"],))
        if not c:
            raise RuntimeError("content not found")
        ctx = channels.ChannelContext(channels.get(self.db, c["channel"]), self.root)
        return c, ctx

    def do_ai_topics(self, t):
        ctx = channels.ChannelContext(channels.get(self.db, t["channel"]), self.root)
        top = self.db.one("SELECT * FROM topics WHERE id=?", (t["payload"]["topic_id"],))
        return {"angles": topics.write_angles(self.gw, self.db, ctx, top, t["id"])}

    def do_ai_script(self, t):
        c, ctx = self._content(t)
        top = self.db.one("SELECT * FROM topics WHERE id=?", (c["topic_id"],))
        return script_agent.write_long(self.gw, self.db, self.settings, ctx, dict(top), self.root / c["video_dir"], t["id"],
                                       feedback=t["payload"].get("feedback"))

    def do_ai_short_script(self, t):
        c, ctx = self._content(t)
        top = self.db.one("SELECT * FROM topics WHERE id=?", (c["topic_id"],))
        return script_agent.write_short(self.gw, self.db, self.settings, ctx, dict(top), self.root / c["video_dir"], t["id"],
                                        feedback=t["payload"].get("feedback"))

    def do_qa_script(self, t):
        c, ctx = self._content(t)
        d = self.root / c["video_dir"]
        rep = qa.script_gates((d / "script.md").read_text(encoding="utf-8"), (d / "sources.md").read_text(encoding="utf-8"),
                              c["format"], self.settings.get("qa.script", {}), self.gw, t["id"])
        (d / "build/review").mkdir(parents=True, exist_ok=True)
        (d / "build/review/script.json").write_text(j(rep), encoding="utf-8")
        return rep

    def do_ai_storyboard(self, t):
        c, ctx = self._content(t)
        film = (ctx.p.get("edit") or {}).get("mode") == "film"
        return storyboard.build(self.gw, self.root / c["video_dir"], t["id"], film_mode=film)

    def do_qa_video(self, t):
        c, _ = self._content(t)
        return qa.evaluate(qa.read_reports(self.root / c["video_dir"]))

    def do_analytics_ingest(self, t):
        return {"rows": analytics.ingest(self.db, t["channel"], self.root)}

    def do_maint_backup(self, t):
        return {"file": str(self.db.backup(self.settings.path_setting("server.backups_dir"), int(self.settings.get("server.backup_keep", 14))))}

    def do_maint_cleanup(self, t):
        """Old task logs (> 30 days), artifacts of finished content older than 30 days, stale AI cache (> 90 days)."""
        cut = time.time() - 30 * 86400
        self.db.execute("DELETE FROM task_logs WHERE ts < ?", (cut,))
        self.db.execute("DELETE FROM ai_cache WHERE created_at < ?", (time.time() - 90 * 86400,))
        removed = 0
        for a in self.db.query("SELECT id, path FROM artifacts WHERE created_at < ?", (cut,)):
            p = Path(a["path"])
            if p.exists() and self.settings.path_setting("server.artifacts_dir") in p.parents:
                p.unlink()
                removed += 1
            self.db.execute("DELETE FROM artifacts WHERE id=?", (a["id"],))
        tmp = self.root / "studio/data/tmp"
        if tmp.exists():
            for p in tmp.iterdir():
                if p.stat().st_mtime < time.time() - float(self.settings.get("workers.temp_keep_hours", 24)) * 3600:
                    shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink()
        return {"artifacts_removed": removed}

    # ===== production state machine =====
    def new_content(self, channel, topic, fmt, slot_date=None):
        ctx = channels.ChannelContext(channels.get(self.db, channel), self.root)
        vdir = ctx.next_video_dir(topic["slug"], fmt).relative_to(self.root).as_posix()
        now = time.time()
        with self.db.tx():
            cur = self.db.execute("INSERT INTO content(channel, slug, format, topic_id, stage, status, video_dir, slot_date, created_at, updated_at) "
                                  "VALUES(?,?,?,?,?,?,?,?,?,?)", (channel, topic["slug"], fmt, topic["id"], "topic", "active", vdir, slot_date, now, now))
            cid = cur.lastrowid
            self.db.execute("UPDATE topics SET status='picked' WHERE id=?", (topic["id"],))
        self.db.event("production", f"{channel}: new {fmt} '{topic['slug']}' for {slot_date}")
        self.enter(cid, "topic")
        return cid

    def gates_for(self, channel):
        return set(channels.get(self.db, channel)["studio"].get("human_gates") or [])

    def enter(self, cid, stage, feedback=None):
        """Put content into a stage and create what that stage needs."""
        c = self.db.one("SELECT * FROM content WHERE id=?", (cid,))
        m = machine(c["format"])
        if stage == "published":
            self.db.execute("UPDATE content SET stage='published', status='done', updated_at=? WHERE id=?", (time.time(), cid))
            self.db.execute("UPDATE topics SET status='used' WHERE id=?", (c["topic_id"],))
            return
        kind, nxt = m[stage]
        self.db.execute("UPDATE content SET stage=?, status='active', updated_at=? WHERE id=?", (stage, time.time(), cid))
        if kind.startswith("gate:"):
            gate = kind[5:]
            ch = channels.get(self.db, c["channel"])["studio"]
            if gate == "publish":
                # Public release: the owner approves unless BOTH the studio-wide switch is off and the channel opted in.
                auto = bool(ch.get("auto_publish")) and not self.settings.get("publishing.require_owner_approval", True)
            else:
                auto = gate not in self.gates_for(c["channel"])
            if auto:
                return self.enter(cid, nxt)
            if not self.db.one("SELECT 1 FROM approvals WHERE content_id=? AND gate=? AND decided_at IS NULL", (cid, gate)):
                self.db.execute("INSERT INTO approvals(content_id, gate, requested_at) VALUES(?,?,?)", (cid, gate, time.time()))
            self.db.execute("UPDATE content SET status='waiting_owner' WHERE id=?", (cid,))
            return
        if kind == "wait:editor":
            self.db.execute("UPDATE content SET status='waiting_editor', note=? WHERE id=?",
                            ("needs shots.json and assets.json (edit step: storyboard.json + scout sheets)", cid))
            self.check_editor(cid)
            return
        payload = {"video_dir": c["video_dir"], "format": c["format"], "channel": c["channel"]}
        if feedback:
            payload["feedback"] = feedback
        attempt = c["fix_attempts"]
        prio = 60 if c["format"] == "short" else 50
        self.queue.create(kind, payload, channel=c["channel"], content_id=cid, priority=prio,
                          idem_key=f"content:{cid}:{stage}:{attempt}")

    def check_editor(self, cid):
        c = self.db.one("SELECT * FROM content WHERE id=?", (cid,))
        d = self.root / c["video_dir"]
        if c["stage"] == "edit" and (d / "shots.json").exists() and (d / "assets.json").exists():
            self.enter(cid, "render")
            return True
        return False

    def approve(self, aid, decision, note=""):
        a = self.db.one("SELECT * FROM approvals WHERE id=?", (aid,))
        if not a or a["decided_at"]:
            raise ValueError("approval not open")
        self.db.execute("UPDATE approvals SET decided_at=?, decision=?, note=? WHERE id=?", (time.time(), decision, note, aid))
        c = self.db.one("SELECT * FROM content WHERE id=?", (a["content_id"],))
        m = machine(c["format"])
        if decision == "approve":
            self.enter(c["id"], m[c["stage"]][1])
        elif decision == "revise":
            back = {"topic": "topic", "script_ok": "script", "final": "edit", "release": "final"}.get(c["stage"], c["stage"])
            self.db.execute("UPDATE content SET fix_attempts=fix_attempts+1 WHERE id=?", (c["id"],))
            self.enter(c["id"], back, feedback=note or None)
        else:  # reject
            self.db.execute("UPDATE content SET status='cancelled', note=?, updated_at=? WHERE id=?", (note or "rejected by the owner", time.time(), c["id"]))
            self.db.execute("UPDATE topics SET status='rejected' WHERE id=?", (c["topic_id"],))
            self.db.execute("UPDATE plan_slots SET content_id=NULL, state='open', reason='content rejected' WHERE content_id=?", (c["id"],))

    def block(self, t, reason):
        if t and t.get("content_id"):
            self.db.execute("UPDATE content SET status='blocked', note=?, updated_at=? WHERE id=?", (reason[:1000], time.time(), t["content_id"]))
            self.db.event("production", f"content {t['content_id']} blocked: {reason[:300]}", "warn")

    def resume(self, cid):
        """Owner action: run the current stage again after a block."""
        c = self.db.one("SELECT * FROM content WHERE id=?", (cid,))
        self.db.execute("UPDATE content SET fix_attempts=fix_attempts+1 WHERE id=?", (cid,))
        self.enter(cid, c["stage"])

    def after_task(self, t):
        """Moves content forward when its stage task completes, and ingests research/analytics outputs."""
        if t["status"] != "completed":
            return
        if t["kind"] == "research.topic":
            slug = t["payload"]["slug"]
            boost = analytics.topic_boost(self.db, t["channel"], slug.replace("-", " "))
            try:
                assets = 15 if self.research.wiki_search(slug.replace("-", " "), n=1) else 5
            except Exception:
                assets = 10
            top = topics.ingest(self.db, t["channel"], slug, t["payload"].get("format", "long"), self.root, boost, assets)
            if top and top["status"] == "candidate":
                self.queue.create("ai.topics", {"topic_id": top["id"]}, channel=t["channel"], idem_key=f"angles:{top['id']}", priority=40)
            return
        if t["kind"] == "learn.channel":
            self.queue.create("analytics.ingest", {}, channel=t["channel"], idem_key=f"ingest:{t['id']}")
            return
        if not t.get("content_id"):
            return
        c = self.db.one("SELECT * FROM content WHERE id=?", (t["content_id"],))
        m = machine(c["format"])
        kind, nxt = m[c["stage"]]
        if kind != t["kind"]:
            return  # an old task of an earlier stage
        res = t["result"] or {}
        if t["kind"] in ("qa.script", "qa.video") and not res.get("pass"):
            limit = int(self.settings.get("qa.max_fix_attempts", 3))
            if c["fix_attempts"] >= limit:
                self.db.execute("UPDATE content SET status='blocked', qa=?, note=? WHERE id=?",
                                (j(res), f"QA failed {limit} times; owner review needed", c["id"]))
                return
            self.db.execute("UPDATE content SET fix_attempts=fix_attempts+1, qa=? WHERE id=?", (j(res), c["id"]))
            if t["kind"] == "qa.script":
                return self.enter(c["id"], "script", feedback="; ".join(res.get("fixes", []))[:1500])
            back = QA_STAGE_TO_PIPELINE.get(res.get("route_to") or "edit", "edit")
            return self.enter(c["id"], back, feedback="; ".join(f"[{f['id']}] {f['name']}" for f in res.get("failed", []))[:1500])
        if t["kind"] in ("qa.script", "qa.video"):
            self.db.execute("UPDATE content SET qa=? WHERE id=?", (j(res), c["id"]))
        self.enter(c["id"], nxt)

    # ===== status =====
    def overview(self):
        q = self.queue.counts()
        workers = self.db.query("SELECT status, COUNT(*) n FROM workers GROUP BY status")
        return {
            "channels": self.db.scalar("SELECT COUNT(*) FROM channels WHERE active=1"),
            "tasks": q, "active_tasks": sum(q.get(s, 0) for s in ("queued", "assigned", "running", "retrying")),
            "workers": {r["status"]: r["n"] for r in workers},
            "content": {r["status"]: r["n"] for r in self.db.query("SELECT status, COUNT(*) n FROM content GROUP BY status")},
            "produced": self.db.scalar("SELECT COUNT(*) FROM content WHERE stage IN ('final','upload','release','golive','published')"),
            "published": self.db.scalar("SELECT COUNT(*) FROM content WHERE stage='published'"),
            "errors_24h": self.db.scalar("SELECT COUNT(*) FROM system_events WHERE level IN ('error','warn') AND ts > ?", (time.time() - 86400,)),
            "failed_tasks": q.get("failed", 0),
            "approvals_open": self.db.scalar("SELECT COUNT(*) FROM approvals WHERE decided_at IS NULL"),
            "ai": self.ai_status(brief=True),
        }

    def ai_status(self, brief=False):
        from studio.ai.delegation import tier_power
        models = {t: {**m, "power": tier_power(self.settings, t)} for t, m in (self.settings.get("ai.models") or {}).items()}
        out = {"mode": self.settings.get("ai.mode"), "models": models, "budget": self.gw.budget.summary()}
        prov = {}
        for name, conf in (self.settings.get("ai.providers") or {}).items():
            try:
                prov[name] = self.gw.provider(name).health()
            except Exception as e:
                prov[name] = {"ok": False, "error": str(e)}
        out["providers"] = prov
        out["worker_endpoints"] = [{"name": n, "models": sorted(m)} for n, _, m in self.gw.worker_endpoints()]
        if not brief:
            out["calls_24h"] = self.db.query("SELECT capability, route, model, SUM(ok) ok, COUNT(*) n, SUM(cache_hit) cached, "
                                             "CAST(AVG(latency_ms) AS INTEGER) avg_ms FROM ai_calls WHERE ts > ? GROUP BY capability, route, model",
                                             (time.time() - 86400,))
            out["ledger"] = self.db.query("SELECT * FROM cloud_ledger ORDER BY id DESC LIMIT 50")
            from studio.ai import capabilities, delegation
            inst = self.gw.installed_models()
            out["capabilities"] = [{"name": c.name, "complexity": c.complexity, "tier": c.tier, "note": c.note,
                                    "route": vars(delegation.decide(c, self.settings, self.db, inst, self.gw.budget.monthly > 0))}
                                   for c in capabilities.CAPS.values()]
        return out


def unjson_rows(rows, *cols):
    for r in rows:
        for c in cols:
            r[c] = unj(r.get(c), {})
    return rows
