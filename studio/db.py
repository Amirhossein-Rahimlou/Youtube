"""SQLite database of the studio (WAL mode). One file, no server process, easy to back up.

Why SQLite and not PostgreSQL + Redis: one controller writes, workers talk to it over HTTP, and the load is a
few writes per second at most. SQLite with WAL handles that with no extra service to install on a Windows PC.
The schema is versioned (MIGRATIONS); a newer version only adds, so an older backup can always be restored.
"""
import contextlib
import json
import sqlite3
import threading
import time
from pathlib import Path

MIGRATIONS = [
    # 1: core
    """
    CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE workers(
        id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL, os TEXT, hw TEXT, caps TEXT, metrics TEXT,
        status TEXT NOT NULL DEFAULT 'offline', enabled INTEGER NOT NULL DEFAULT 1, max_tasks INTEGER NOT NULL DEFAULT 1,
        last_seen REAL, enrolled_at REAL NOT NULL, note TEXT);
    CREATE TABLE enroll_tokens(token_hash TEXT PRIMARY KEY, created_at REAL NOT NULL, expires_at REAL NOT NULL, used_by TEXT);
    CREATE TABLE tasks(
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, channel TEXT, content_id INTEGER, payload TEXT NOT NULL DEFAULT '{}',
        req TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 50,
        attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL DEFAULT 3, timeout_s INTEGER NOT NULL DEFAULT 3600,
        idem_key TEXT UNIQUE, depends_on TEXT NOT NULL DEFAULT '[]', worker_id TEXT, lease_token TEXT, lease_until REAL,
        not_before REAL, created_at REAL NOT NULL, updated_at REAL NOT NULL, started_at REAL, finished_at REAL,
        result TEXT, error TEXT, cancel_requested INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX tasks_status ON tasks(status, priority);
    CREATE INDEX tasks_content ON tasks(content_id);
    CREATE TABLE task_events(id INTEGER PRIMARY KEY, task_id TEXT NOT NULL, ts REAL NOT NULL, status TEXT, worker_id TEXT, message TEXT);
    CREATE INDEX task_events_task ON task_events(task_id);
    CREATE TABLE task_logs(id INTEGER PRIMARY KEY, task_id TEXT NOT NULL, ts REAL NOT NULL, line TEXT NOT NULL);
    CREATE INDEX task_logs_task ON task_logs(task_id);
    CREATE TABLE artifacts(id TEXT PRIMARY KEY, task_id TEXT, name TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL,
        size INTEGER NOT NULL, created_at REAL NOT NULL);
    CREATE TABLE ai_calls(id INTEGER PRIMARY KEY, ts REAL NOT NULL, capability TEXT, provider TEXT, model TEXT, route TEXT,
        ok INTEGER, cache_hit INTEGER NOT NULL DEFAULT 0, latency_ms INTEGER, tokens_in INTEGER, tokens_out INTEGER,
        error TEXT, task_id TEXT);
    CREATE TABLE ai_cache(key TEXT PRIMARY KEY, capability TEXT, model TEXT, response TEXT NOT NULL, created_at REAL NOT NULL);
    CREATE TABLE capability_stats(capability TEXT NOT NULL, model TEXT NOT NULL, ok INTEGER NOT NULL DEFAULT 0,
        fail INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(capability, model));
    CREATE TABLE cloud_ledger(id INTEGER PRIMARY KEY, ts REAL NOT NULL, capability TEXT NOT NULL, task_id TEXT, reason TEXT NOT NULL,
        local_attempts TEXT NOT NULL, provider TEXT, model TEXT, est_cost_usd REAL NOT NULL, cost_usd REAL,
        tokens_in INTEGER, tokens_out INTEGER, status TEXT NOT NULL, result TEXT);
    CREATE TABLE channels(id TEXT PRIMARY KEY, name TEXT NOT NULL, profile TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
        updated_at REAL NOT NULL);
    CREATE TABLE topics(id INTEGER PRIMARY KEY, channel TEXT NOT NULL, slug TEXT NOT NULL, title TEXT, angle TEXT,
        format TEXT NOT NULL DEFAULT 'long', score REAL, source TEXT, status TEXT NOT NULL DEFAULT 'candidate',
        created_at REAL NOT NULL, UNIQUE(channel, slug, format));
    CREATE TABLE content(id INTEGER PRIMARY KEY, channel TEXT NOT NULL, slug TEXT NOT NULL, format TEXT NOT NULL,
        topic_id INTEGER, stage TEXT NOT NULL, status TEXT NOT NULL, video_dir TEXT, slot_date TEXT, publish_at TEXT,
        qa TEXT, fix_attempts INTEGER NOT NULL DEFAULT 0, note TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL,
        UNIQUE(channel, slug, format));
    CREATE TABLE approvals(id INTEGER PRIMARY KEY, content_id INTEGER NOT NULL, gate TEXT NOT NULL, requested_at REAL NOT NULL,
        decided_at REAL, decision TEXT, note TEXT);
    CREATE TABLE plan_slots(id INTEGER PRIMARY KEY, channel TEXT NOT NULL, slot_date TEXT NOT NULL, format TEXT NOT NULL,
        content_id INTEGER, state TEXT NOT NULL, reason TEXT, updated_at REAL NOT NULL, UNIQUE(channel, slot_date));
    CREATE TABLE metrics(video_id TEXT NOT NULL, channel TEXT NOT NULL, title TEXT, format TEXT, published_at TEXT,
        views INTEGER, ctr REAL, avg_pct REAL, hold30 REAL, subs_per_1k REAL, fetched_at REAL NOT NULL,
        PRIMARY KEY(video_id));
    CREATE TABLE research_cache(key TEXT PRIMARY KEY, url TEXT, body TEXT NOT NULL, fetched_at REAL NOT NULL);
    CREATE TABLE system_events(id INTEGER PRIMARY KEY, ts REAL NOT NULL, level TEXT NOT NULL, source TEXT NOT NULL, message TEXT NOT NULL);
    """,
]


class DB:
    def __init__(self, path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, isolation_level=None, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.lock = threading.RLock()
        self._tx_depth = 0
        self.migrate()

    def migrate(self):
        with self.lock:
            v = self.conn.execute("PRAGMA user_version").fetchone()[0]
            for i, sql in enumerate(MIGRATIONS[v:], start=v + 1):
                self.conn.executescript("BEGIN;" + sql + f"; PRAGMA user_version={i}; COMMIT;")

    @contextlib.contextmanager
    def tx(self):
        """Write transaction. Nested calls join the outer transaction."""
        with self.lock:
            if self._tx_depth:
                self._tx_depth += 1
                try:
                    yield self
                finally:
                    self._tx_depth -= 1
                return
            self.conn.execute("BEGIN IMMEDIATE")
            self._tx_depth = 1
            try:
                yield self
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            finally:
                self._tx_depth = 0

    def execute(self, sql, args=()):
        with self.lock:
            return self.conn.execute(sql, args)

    def query(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def one(self, sql, args=()):
        with self.lock:
            r = self.conn.execute(sql, args).fetchone()
            return dict(r) if r else None

    def scalar(self, sql, args=()):
        with self.lock:
            r = self.conn.execute(sql, args).fetchone()
            return r[0] if r else None

    def event(self, source, message, level="info"):
        self.execute("INSERT INTO system_events(ts, level, source, message) VALUES(?,?,?,?)",
                     (time.time(), level, source, str(message)[:2000]))

    def backup(self, backups_dir, keep=14):
        """Online backup (consistent while the server runs). Keeps the newest `keep` files."""
        d = Path(backups_dir)
        d.mkdir(parents=True, exist_ok=True)
        dest = d / time.strftime("studio-%Y%m%d-%H%M%S.db")
        with self.lock:
            out = sqlite3.connect(str(dest))
            self.conn.backup(out)
            out.close()
        files = sorted(d.glob("studio-*.db"))
        for old in files[:-keep] if keep > 0 else []:
            old.unlink()
        return dest

    def close(self):
        self.conn.close()


def j(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def unj(s, default=None):
    if s is None or s == "":
        return default
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return default
