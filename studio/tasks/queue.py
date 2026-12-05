"""Durable task queue in SQLite.

Statuses: pending (waiting for dependencies or not_before) -> queued -> assigned (leased to a worker) -> running
-> completed | failed | cancelled; retrying = a failed attempt waiting for its backoff, then queued again.

Guarantees:
- Unique id (uuid4) per task; idem_key makes create() return the existing task instead of a duplicate.
- A worker can only report on a task it holds with the current lease_token: a stale worker (one that was presumed
  dead and came back) gets 409 and its result is ignored, so a task never completes twice.
- Leases expire: a worker that stops heartbeating loses its tasks; they go to retrying and then to another worker.
- Everything is in the database, so a controller restart loses nothing; reap() at start-up fixes stale leases.
"""
import secrets
import time
import uuid

from studio.db import j, unj
from studio.tasks import kinds

STATUSES = ("pending", "queued", "assigned", "running", "completed", "failed", "retrying", "cancelled")
ACTIVE = ("assigned", "running")
OPEN = ("pending", "queued", "assigned", "running", "retrying")


class Conflict(Exception):
    pass


class Queue:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings

    # ----- helpers -----
    def get(self, tid):
        t = self.db.one("SELECT * FROM tasks WHERE id=?", (tid,))
        if t:
            for k, d in (("payload", {}), ("req", {}), ("depends_on", []), ("result", None)):
                t[k] = unj(t[k], d)
        return t

    def _set(self, tid, status, message="", by=None, **cols):
        cols["status"], cols["updated_at"] = status, time.time()
        sets = ", ".join(f"{k}=?" for k in cols)
        self.db.execute(f"UPDATE tasks SET {sets} WHERE id=?", (*cols.values(), tid))
        self.db.execute("INSERT INTO task_events(task_id, ts, status, worker_id, message) VALUES(?,?,?,?,?)",
                        (tid, time.time(), status, by, (message or "")[:2000]))

    def log(self, tid, lines):
        now = time.time()
        with self.db.tx():
            for line in lines[-500:]:
                self.db.execute("INSERT INTO task_logs(task_id, ts, line) VALUES(?,?,?)", (tid, now, str(line)[:4000]))

    # ----- create -----
    def create(self, kind, payload=None, channel=None, content_id=None, priority=50, depends_on=(), idem_key=None,
               not_before=None, req=None, max_attempts=None, timeout_s=None):
        spec = kinds.get(kind)
        payload = payload or {}
        if spec.argv:  # validate the payload now (unsafe paths fail at creation, not on a worker)
            spec.argv(payload)
        with self.db.tx():
            if idem_key:
                old = self.db.one("SELECT id FROM tasks WHERE idem_key=?", (idem_key,))
                if old:
                    return old["id"]
            tid = str(uuid.uuid4())
            now = time.time()
            r = dict(spec.req)
            r.update(req or {})
            r["where"] = spec.where
            self.db.execute(
                "INSERT INTO tasks(id, kind, channel, content_id, payload, req, status, priority, max_attempts, timeout_s, idem_key, depends_on, "
                "not_before, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tid, kind, channel, content_id, j(payload), j(r), "pending", priority, max_attempts or spec.max_attempts,
                 timeout_s or spec.timeout_s, idem_key, j(list(depends_on)), not_before, now, now))
            self.db.execute("INSERT INTO task_events(task_id, ts, status, message) VALUES(?,?,?,?)", (tid, now, "pending", "created"))
        self.promote()
        return tid

    # ----- state machine -----
    def promote(self):
        """pending/retrying -> queued when dependencies are completed and not_before has passed."""
        now = time.time()
        moved = 0
        with self.db.tx():
            for t in self.db.query("SELECT id, depends_on, not_before, status FROM tasks WHERE status IN ('pending','retrying')"):
                if t["not_before"] and t["not_before"] > now:
                    continue
                deps = unj(t["depends_on"], [])
                if deps:
                    st = {r["id"]: r["status"] for r in self.db.query(
                        f"SELECT id, status FROM tasks WHERE id IN ({','.join('?' * len(deps))})", deps)}
                    if any(st.get(d) in ("failed", "cancelled") or d not in st for d in deps):
                        self._set(t["id"], "cancelled", "a dependency failed or was cancelled", finished_at=now)
                        continue
                    if not all(st.get(d) == "completed" for d in deps):
                        continue
                self._set(t["id"], "queued", "ready")
                moved += 1
        return moved

    def assign(self, tid, worker_id):
        lease = float(self.settings.get("workers.lease_s", 90))
        with self.db.tx():
            t = self.db.one("SELECT status, attempts FROM tasks WHERE id=?", (tid,))
            if not t or t["status"] != "queued":
                raise Conflict(f"task {tid} is not queued")
            token = secrets.token_hex(16)
            self._set(tid, "assigned", f"attempt {t['attempts'] + 1}", worker_id, worker_id=worker_id, lease_token=token,
                      lease_until=time.time() + lease, attempts=t["attempts"] + 1, error=None)
        return token

    def _held(self, tid, worker_id, token, statuses):
        t = self.db.one("SELECT * FROM tasks WHERE id=?", (tid,))
        if not t or t["worker_id"] != worker_id or t["lease_token"] != token or t["status"] not in statuses:
            raise Conflict(f"task {tid} is not held by this worker")
        return t

    def start(self, tid, worker_id, token):
        with self.db.tx():
            self._held(tid, worker_id, token, ("assigned",))
            self._set(tid, "running", "started", worker_id, started_at=time.time(),
                      lease_until=time.time() + float(self.settings.get("workers.lease_s", 90)))

    def renew(self, worker_id, running):
        """Heartbeat: extend the leases of tasks the worker says it runs. Returns ids the worker must stop."""
        lease = float(self.settings.get("workers.lease_s", 90))
        stop = []
        with self.db.tx():
            held = self.db.query("SELECT id, lease_token, cancel_requested FROM tasks WHERE worker_id=? AND status IN ('assigned','running')", (worker_id,))
            for t in held:
                if t["id"] in running:
                    self.db.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() + lease, t["id"]))
                    if t["cancel_requested"]:
                        stop.append(t["id"])
            # Tasks the worker runs but no longer holds (reassigned while it was away): stop them.
            held_ids = {t["id"] for t in held}
            stop += [r for r in running if r not in held_ids]
        return stop

    def complete(self, tid, worker_id, token, result=None):
        with self.db.tx():
            t = self._held(tid, worker_id, token, ACTIVE)
            if t["cancel_requested"]:
                self._set(tid, "cancelled", "cancelled by the owner", worker_id, finished_at=time.time(), lease_token=None)
                return "cancelled"
            self._set(tid, "completed", "done", worker_id, finished_at=time.time(), result=j(result or {}), lease_token=None)
        self.promote()
        return "completed"

    def fail(self, tid, worker_id, token, error, retryable=True):
        with self.db.tx():
            self._held(tid, worker_id, token, ACTIVE)
            return self._fail(tid, error, retryable, worker_id)

    def _fail(self, tid, error, retryable=True, worker_id=None):
        t = self.db.one("SELECT * FROM tasks WHERE id=?", (tid,))
        now = time.time()
        if t["cancel_requested"]:
            self._set(tid, "cancelled", "cancelled by the owner", worker_id, finished_at=now, lease_token=None, error=error[:4000])
            return "cancelled"
        if retryable and t["attempts"] < t["max_attempts"]:
            backoff = min(60 * 2 ** (t["attempts"] - 1), 1800)
            p = unj(t["payload"], {})
            if worker_id:  # try another worker next time when there is one
                p.setdefault("_avoid", [])
                if worker_id not in p["_avoid"]:
                    p["_avoid"].append(worker_id)
            self._set(tid, "retrying", f"{error[:500]} (retry in {backoff}s)", worker_id, not_before=now + backoff, worker_id=None,
                      lease_token=None, lease_until=None, error=error[:4000], payload=j(p))
            return "retrying"
        self._set(tid, "failed", error[:500], worker_id, finished_at=now, lease_token=None, error=error[:4000])
        return "failed"

    def reap(self):
        """Expired leases (worker gone) and timeouts. Safe to call any time, including at start-up."""
        now = time.time()
        out = []
        with self.db.tx():
            for t in self.db.query("SELECT id, worker_id, status, started_at, timeout_s, lease_until FROM tasks WHERE status IN ('assigned','running')"):
                if t["lease_until"] and t["lease_until"] < now:
                    out.append((t["id"], self._fail(t["id"], f"worker {t['worker_id']} stopped answering (lease expired)", True, t["worker_id"])))
                elif t["status"] == "running" and t["started_at"] and now - t["started_at"] > t["timeout_s"]:
                    self.db.execute("UPDATE tasks SET cancel_requested=0 WHERE id=?", (t["id"],))
                    out.append((t["id"], self._fail(t["id"], f"timeout after {t['timeout_s']}s", True, t["worker_id"])))
        if out:
            self.promote()
        return out

    def unassign_stale(self, max_wait_s=120):
        """Dynamic rebalancing: an assigned task its worker has not started in time goes back to the queue."""
        now = time.time()
        n = 0
        with self.db.tx():
            for t in self.db.query("SELECT id, worker_id, updated_at, attempts FROM tasks WHERE status='assigned'"):
                if now - t["updated_at"] > max_wait_s:
                    self._set(t["id"], "queued", f"not started by {t['worker_id']}; back to the queue", t["worker_id"],
                              worker_id=None, lease_token=None, lease_until=None, attempts=max(0, t["attempts"] - 1))
                    n += 1
        return n

    # ----- owner actions -----
    def cancel(self, tid):
        with self.db.tx():
            t = self.db.one("SELECT status FROM tasks WHERE id=?", (tid,))
            if not t:
                raise KeyError(tid)
            if t["status"] in ("pending", "queued", "retrying"):
                self._set(tid, "cancelled", "cancelled by the owner", finished_at=time.time())
            elif t["status"] in ACTIVE:
                self.db.execute("UPDATE tasks SET cancel_requested=1, updated_at=? WHERE id=?", (time.time(), tid))
                self.db.execute("INSERT INTO task_events(task_id, ts, status, message) VALUES(?,?,?,?)",
                                (tid, time.time(), t["status"], "cancel requested; the worker stops it at its next heartbeat"))
        return self.get(tid)["status"]

    def retry(self, tid):
        with self.db.tx():
            t = self.db.one("SELECT status FROM tasks WHERE id=?", (tid,))
            if not t or t["status"] not in ("failed", "cancelled"):
                raise Conflict("only failed or cancelled tasks can be run again")
            self._set(tid, "pending", "run again by the owner", attempts=0, cancel_requested=0, worker_id=None,
                      lease_token=None, lease_until=None, not_before=None, finished_at=None, error=None)
        self.promote()

    # ----- controller-side execution -----
    def claim_controller(self, kinds_allowed=None):
        """The controller's own executor takes the next queued controller task."""
        rows = self.db.query("SELECT id, kind FROM tasks WHERE status='queued' AND json_extract(req, '$.where')='controller' "
                             "ORDER BY priority DESC, created_at LIMIT 20")
        for r in rows:
            if kinds_allowed and r["kind"] not in kinds_allowed:
                continue
            try:
                return r["id"], self.assign(r["id"], "controller")
            except Conflict:
                continue
        return None, None

    def counts(self):
        return {r["status"]: r["n"] for r in self.db.query("SELECT status, COUNT(*) n FROM tasks GROUP BY status")}
