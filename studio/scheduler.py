"""Autonomous scheduler (rules, no model). Runs every scheduler.tick_seconds.

For every active channel:
  1. Plan publish slots for the next horizon_days from the channel cadence (default: long, short, long, short...),
     adjusted by measured performance (analytics.format_bias, only with enough data), max_per_day per channel.
  2. Fill each slot whose production must start now (slot date - lead_days[format]) with the best topic that passes
     the bar (score >= min_topic_score, high potential). No topic good enough = the slot stays open with the reason;
     the calendar is never filled with weak content.
  3. Ask for research when the topic bank is low (research.topic tasks for the channel's topic_seeds).
  4. Weekly learn.channel task (YouTube Analytics) for channels that have published videos.
Studio-wide:
  - Capacity: active productions <= min(max_active_productions, measured capacity). Capacity is the number of
    long-form-equivalents the online render workers finish per lead window, from measured render durations
    (defaults until measured: long 1.0 h, short 0.25 h).
  - Slots whose date passed without ready content are moved to the next free day (replanning, logged).
  - Priority across channels: earlier slot first, then the channel's measured median views (better earners first).
"""
import statistics
import time
from datetime import date, datetime, timedelta

from studio import analytics, channels
from studio.agents import topics
from studio.db import unj

DEFAULT_HOURS = {"long": 1.0, "short": 0.25}


def render_hours(db, fmt):
    rows = db.query("SELECT started_at, finished_at FROM tasks WHERE kind='render.video' AND status='completed' "
                    "AND json_extract(payload, '$.format')=? AND started_at IS NOT NULL ORDER BY finished_at DESC LIMIT 10",
                    ("short" if fmt == "short" else "long",))
    v = [(r["finished_at"] - r["started_at"]) / 3600 for r in rows if r["finished_at"]]
    return statistics.median(v) if v else DEFAULT_HOURS[fmt]


def capacity(st):
    """Productions the studio can carry right now (long-form equivalents)."""
    db, s = st.db, st.settings
    renderers = [w for w in db.query("SELECT caps, enabled FROM workers WHERE status='online' AND enabled=1")
                 if all(c in (unj(w["caps"], {}) or {}).get("list", []) for c in ("node", "ffmpeg", "bash"))]
    lead = float((s.get("scheduler.lead_days") or {}).get("long", 3))
    per_worker_per_lead = (24 * lead * 0.6) / max(render_hours(db, "long"), 0.1)  # 60 % duty: voice, scout, owner gates in between
    measured = int(len(renderers) * per_worker_per_lead)
    cap = int(s.get("scheduler.max_active_productions", 4))
    return min(cap, measured) if renderers else 0, {"render_workers": len(renderers), "hours_per_long": round(render_hours(db, "long"), 2),
                                                    "limit": cap, "measured": measured}


def active_productions(db):
    rows = db.query("SELECT format FROM content WHERE status IN ('active','waiting_owner','waiting_editor') AND stage NOT IN ('release','golive','published')")
    return sum(1.0 if r["format"] == "long" else 0.25 for r in rows)


def cadence_for(st, prof):
    base = prof["studio"].get("cadence") or st.settings.get("scheduler.default_cadence") or ["long", "short"]
    if base == ["long", "short"]:
        k, why = analytics.format_bias(st.db, prof["id"], 1)
        return ["long"] + ["short"] * k, why
    return list(base), "channel cadence"


def plan_slots(st, prof, today=None):
    db = st.db
    today = today or date.today()
    horizon = int(st.settings.get("scheduler.horizon_days", 7))
    pattern, why = cadence_for(st, prof)
    last = db.one("SELECT format FROM plan_slots WHERE channel=? ORDER BY slot_date DESC LIMIT 1", (prof["id"],))
    i = (pattern.index(last["format"]) + 1) % len(pattern) if last and last["format"] in pattern else 0
    made = 0
    for n in range(horizon):
        d = (today + timedelta(days=n)).isoformat()
        if db.one("SELECT 1 FROM plan_slots WHERE channel=? AND slot_date=?", (prof["id"], d)):
            continue
        db.execute("INSERT INTO plan_slots(channel, slot_date, format, state, reason, updated_at) VALUES(?,?,?,?,?,?)",
                   (prof["id"], d, pattern[i % len(pattern)], "open", why, time.time()))
        i += 1
        made += 1
    return made


def replan_missed(st, today=None):
    """A slot in the past whose content is not released moves to the next free day of the same channel."""
    db = st.db
    today = (today or date.today()).isoformat()
    moved = 0
    for s in db.query("SELECT * FROM plan_slots WHERE slot_date < ? AND state IN ('open','filled')", (today,)):
        if s["content_id"]:
            c = db.one("SELECT stage, status FROM content WHERE id=?", (s["content_id"],))
            if c and c["stage"] in ("golive", "published"):
                db.execute("UPDATE plan_slots SET state='done' WHERE id=?", (s["id"],))
                continue
            free = today
            while db.one("SELECT 1 FROM plan_slots WHERE channel=? AND slot_date=?", (s["channel"], free)):
                free = (date.fromisoformat(free) + timedelta(days=1)).isoformat()
            db.execute("UPDATE plan_slots SET slot_date=?, reason=?, updated_at=? WHERE id=?",
                       (free, f"moved from {s['slot_date']}: content not ready (stage {c['stage'] if c else '?'})", time.time(), s["id"]))
            db.execute("UPDATE content SET slot_date=? WHERE id=?", (free, s["content_id"]))
            moved += 1
        else:
            db.execute("UPDATE plan_slots SET state='skipped', reason=COALESCE(reason,'') || ' | passed with no content good enough' WHERE id=?", (s["id"],))
    return moved


def channel_rank(db, cid):
    v = [r["views"] for r in db.query("SELECT views FROM metrics WHERE channel=? AND format='long'", (cid,)) if r["views"] is not None]
    return statistics.median(v) if v else 0


def tick(st, today=None):
    db, s = st.db, st.settings
    today = today or date.today()
    channels.sync(db, st.root)
    report = {"planned": 0, "started": [], "waiting": [], "research": [], "moved": replan_missed(st, today)}
    profs = channels.active(db)
    for p in profs:
        report["planned"] += plan_slots(st, p, today)
        # weekly analytics where the channel has a YouTube id and published videos
        if p.get("channel_id") and (p["history"]["long"] or p["history"]["shorts"]):
            wk = datetime.now().strftime("%G-W%V")
            st.queue.create("learn.channel", {"channel": p["id"]}, channel=p["id"], idem_key=f"learn:{p['id']}:{wk}", priority=20)
    cap, cap_info = capacity(st)
    report["capacity"] = cap_info
    load = active_productions(db)
    min_score = float(s.get("scheduler.min_topic_score", 75))
    lead = s.get("scheduler.lead_days") or {"long": 3, "short": 1}
    ranks = {p["id"]: channel_rank(db, p["id"]) for p in profs}
    slots = db.query("SELECT * FROM plan_slots WHERE state='open' AND slot_date >= ? ORDER BY slot_date", (today.isoformat(),))
    slots.sort(key=lambda x: (x["slot_date"], -ranks.get(x["channel"], 0)))
    per_day = {}
    for slot in slots:
        prof = next((p for p in profs if p["id"] == slot["channel"]), None)
        if not prof:
            continue
        start_by = date.fromisoformat(slot["slot_date"]) - timedelta(days=int(lead.get(slot["format"], 2)))
        if start_by > today:
            continue
        key = (slot["channel"], slot["slot_date"])
        if per_day.get(key, 0) >= int(prof["studio"].get("max_per_day", 1)):
            continue
        cost = 1.0 if slot["format"] == "long" else 0.25
        if load + cost > cap:
            reason = "no render worker online" if cap == 0 else f"studio at capacity ({load:g} of {cap} productions)"
            db.execute("UPDATE plan_slots SET reason=?, updated_at=? WHERE id=?", (reason, time.time(), slot["id"]))
            report["waiting"].append((slot["channel"], slot["slot_date"], reason))
            continue
        top = topics.best(db, slot["channel"], slot["format"], min_score)
        if not top and slot["format"] == "short":
            top = topics.best(db, slot["channel"], "long", min_score)  # a Short can cut down a proven long topic
            if top:
                top = topics.ingest(db, slot["channel"], top["slug"], "short", st.root) if (st.root / "research/topics" / top["slug"] / "data.json").exists() else None
        if not top:
            ctx = channels.ChannelContext(prof, st.root)
            seeds = topics.seeds_to_research(ctx, db)
            # Seeds already researched (research/topics/<slug>/data.json) are read, not researched again (API quota).
            fresh = []
            for slug, queries in seeds:
                if (st.root / "research/topics" / slug / "data.json").exists():
                    topics.ingest(db, slot["channel"], slug, "long", st.root, analytics.topic_boost(db, slot["channel"], slug.replace("-", " ")), 15)
                else:
                    fresh.append((slug, queries))
            seeds = fresh
            for slug, queries in seeds:
                st.queue.create("research.topic", {"slug": slug, "queries": queries, "channel": slot["channel"], "format": "long"},
                                channel=slot["channel"], idem_key=f"research:{slot['channel']}:{slug}", priority=30)
                report["research"].append(slug)
            reason = f"no topic >= {min_score:g} yet; researching {len(seeds)} seeds" if seeds else \
                "no topic good enough and no seeds left: add studio.topic_seeds in the channel's channel.yaml"
            db.execute("UPDATE plan_slots SET reason=?, updated_at=? WHERE id=?", (reason, time.time(), slot["id"]))
            report["waiting"].append((slot["channel"], slot["slot_date"], reason))
            continue
        cid = st.new_content(slot["channel"], top, slot["format"], slot["slot_date"])
        db.execute("UPDATE plan_slots SET content_id=?, state='filled', reason=?, updated_at=? WHERE id=?",
                   (cid, f"topic {top['slug']} score {top['score']}", time.time(), slot["id"]))
        per_day[key] = per_day.get(key, 0) + 1
        load += cost
        report["started"].append((slot["channel"], slot["slot_date"], top["slug"]))
    # Content waiting for the editor moves on by itself once shots.json + assets.json appear.
    for c in db.query("SELECT id FROM content WHERE status='waiting_editor'"):
        st.check_editor(c["id"])
    db.event("scheduler", f"tick: planned {report['planned']}, started {len(report['started'])}, waiting {len(report['waiting'])}, "
                          f"research {len(report['research'])}, moved {report['moved']}")
    st._last_schedule = report
    return report
