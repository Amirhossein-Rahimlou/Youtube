"""Cloud budget and ledger. Every paid request is written BEFORE it is sent (reason, task, local attempts,
estimated cost) and updated after (real tokens, cost, result). There is no other code path to a paid model.
"""
import time
from datetime import datetime, timezone

from studio.db import j


def month_start(now=None):
    d = datetime.fromtimestamp(now or time.time(), timezone.utc)
    return datetime(d.year, d.month, 1, tzinfo=timezone.utc).timestamp()


class Budget:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings

    @property
    def monthly(self):
        return float(self.settings.get("ai.cloud.monthly_budget_usd", 0) or 0)

    @property
    def per_call_max(self):
        return float(self.settings.get("ai.cloud.per_call_max_usd", 0.25) or 0)

    def spent(self):
        return float(self.db.scalar(
            "SELECT COALESCE(SUM(COALESCE(cost_usd, est_cost_usd)), 0) FROM cloud_ledger WHERE ts >= ? AND status IN ('sent','ok','failed')",
            (month_start(),)) or 0)

    def remaining(self):
        return round(self.monthly - self.spent(), 6)

    def allows(self, est):
        if self.monthly <= 0:
            return False, "cloud budget is 0 (set ai.cloud.monthly_budget_usd in Settings)"
        if est > self.per_call_max:
            return False, f"estimated ${est:.4f} is above the per-call limit ${self.per_call_max:.2f}"
        if est > self.remaining():
            return False, f"monthly budget exhausted (${self.spent():.4f} of ${self.monthly:.2f} spent)"
        return True, "ok"

    def open(self, capability, task_id, reason, local_attempts, provider, model, est, status="sent"):
        cur = self.db.execute(
            "INSERT INTO cloud_ledger(ts, capability, task_id, reason, local_attempts, provider, model, est_cost_usd, status) VALUES(?,?,?,?,?,?,?,?,?)",
            (time.time(), capability, task_id, reason, j(local_attempts), provider, model, est, status))
        return cur.lastrowid

    def close(self, lid, status, cost=None, tokens_in=None, tokens_out=None, result=None):
        self.db.execute("UPDATE cloud_ledger SET status=?, cost_usd=?, tokens_in=?, tokens_out=?, result=? WHERE id=?",
                        (status, cost, tokens_in, tokens_out, (result or "")[:4000], lid))

    def summary(self):
        rows = self.db.query("SELECT status, COUNT(*) n, COALESCE(SUM(COALESCE(cost_usd, est_cost_usd)),0) usd FROM cloud_ledger WHERE ts >= ? GROUP BY status",
                             (month_start(),))
        return {"monthly_budget_usd": self.monthly, "spent_usd": round(self.spent(), 4), "remaining_usd": round(self.remaining(), 4),
                "per_call_max_usd": self.per_call_max, "by_status": rows}
