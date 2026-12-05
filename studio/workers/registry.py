"""Worker registry on the controller: enrollment, authentication, heartbeats, offline detection.

Enrollment: the owner creates a one-time join token (dashboard Workers page or `python -m studio worker-token`),
valid 24 h. A new worker exchanges it for its own worker token. Only SHA-256 hashes of tokens are stored.
Requests carry `Authorization: Bearer <worker_id>.<token>`.
"""
import hashlib
import hmac
import secrets
import time
import uuid

from studio.db import j


def _h(s):
    return hashlib.sha256(s.encode()).hexdigest()


class AuthError(Exception):
    pass


class Registry:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings

    def join_token(self, hours=24):
        tok = "join_" + secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO enroll_tokens(token_hash, created_at, expires_at) VALUES(?,?,?)",
                        (_h(tok), time.time(), time.time() + hours * 3600))
        return tok

    def enroll(self, join_token, name, os_name=None, hw=None, caps=None):
        with self.db.tx():
            row = self.db.one("SELECT * FROM enroll_tokens WHERE token_hash=?", (_h(join_token),))
            if not row or row["used_by"] or row["expires_at"] < time.time():
                raise AuthError("join token invalid, used or expired")
            wid = str(uuid.uuid4())
            tok = secrets.token_urlsafe(32)
            base = name[:40]
            n = 1
            while self.db.one("SELECT 1 FROM workers WHERE name=?", (name,)):
                n += 1
                name = f"{base}-{n}"
            self.db.execute("INSERT INTO workers(id, name, token_hash, os, hw, caps, metrics, status, enrolled_at, last_seen) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (wid, name, _h(tok), os_name, j(hw or {}), j(caps or {}), j({}), "online", time.time(), time.time()))
            self.db.execute("UPDATE enroll_tokens SET used_by=? WHERE token_hash=?", (wid, _h(join_token)))
        self.db.event("workers", f"worker {name} enrolled")
        return wid, f"{wid}.{tok}", name

    def auth(self, bearer):
        try:
            wid, tok = bearer.split(".", 1)
        except (ValueError, AttributeError):
            raise AuthError("bad worker token") from None
        w = self.db.one("SELECT id, token_hash, enabled FROM workers WHERE id=?", (wid,))
        if not w or not hmac.compare_digest(w["token_hash"], _h(tok)):
            raise AuthError("unknown worker or wrong token")
        return wid

    def heartbeat(self, wid, hw=None, caps=None, metrics=None, os_name=None, max_tasks=None):
        cols = {"last_seen": time.time(), "status": "online"}
        if hw is not None:
            cols["hw"] = j(hw)
        if caps is not None:
            cols["caps"] = j(caps)
        if metrics is not None:
            cols["metrics"] = j(metrics)
        if os_name:
            cols["os"] = os_name
        if max_tasks:
            cols["max_tasks"] = int(max_tasks)
        was = self.db.scalar("SELECT status FROM workers WHERE id=?", (wid,))
        self.db.execute(f"UPDATE workers SET {', '.join(k + '=?' for k in cols)} WHERE id=?", (*cols.values(), wid))
        if was != "online":
            self.db.event("workers", f"worker {wid[:8]} back online")

    def mark_offline(self):
        limit = time.time() - float(self.settings.get("workers.offline_after_s", 60))
        rows = self.db.query("SELECT id, name FROM workers WHERE status='online' AND (last_seen IS NULL OR last_seen < ?)", (limit,))
        for w in rows:
            self.db.execute("UPDATE workers SET status='offline' WHERE id=?", (w["id"],))
            self.db.event("workers", f"worker {w['name']} offline (no heartbeat)", "warn")
        return [w["name"] for w in rows]

    def set_enabled(self, wid, enabled):
        self.db.execute("UPDATE workers SET enabled=? WHERE id=?", (1 if enabled else 0, wid))

    def set_max_tasks(self, wid, n):
        self.db.execute("UPDATE workers SET max_tasks=? WHERE id=?", (max(1, int(n)), wid))

    def revoke(self, wid):
        """Removes the worker's credentials. Its running tasks are requeued by the lease reaper."""
        self.db.execute("UPDATE workers SET token_hash='revoked', enabled=0, status='offline' WHERE id=?", (wid,))
