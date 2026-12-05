"""Resource-aware task allocation (pure Python, no model).

Each worker reports hardware (cores, RAM, GPU, VRAM, disk) and live usage (CPU %, RAM free, disk free, GPU use)
in its heartbeat. From that:

  power  = cores + 0.5 * RAM GB + 3 * VRAM GB (static strength)
  class  = weak (< 16) | medium (< 32) | strong (>= 32); "gpu" when VRAM >= 4 GB

A task's weight (light | medium | heavy | gpu) maps to the class it suits best. The dispatcher assigns each queued
task (highest priority first) to the eligible worker with the best score:

  fit       -10 per class step away from the ideal (a download should not take the render box);
            heavy work on a GPU box counts half a step (it fits, but a plain strong box keeps the GPU free)
  headroom  +10 * free CPU share + 5 * free RAM share
  load      -6 per task already running there
  sticky    tasks marked sticky (or with keep_local outputs before them) must run where the content's files are

Hard limits (never broken): required caps installed, RAM/VRAM/disk minimums, OS, enabled, free slot,
and workers that just failed the same task are avoided when another worker can take it.
With equal priority the most constrained task (GPU, then heavy) is placed first.
Re-scored on every tick with fresh heartbeat numbers, so allocation follows real load.
"""
from studio.db import unj

CLASS_ORDER = ["weak", "medium", "strong", "gpu"]
IDEAL = {"light": "weak", "medium": "medium", "heavy": "strong", "gpu": "gpu"}


def power(hw):
    return (hw.get("cores") or 1) + 0.5 * (hw.get("ram_gb") or 0) + 3 * (hw.get("vram_gb") or 0)


def worker_class(hw):
    if (hw.get("vram_gb") or 0) >= 4:
        return "gpu"
    p = power(hw)
    return "weak" if p < 16 else "medium" if p < 32 else "strong"


def eligible(w, req, running_n, avoid=(), sticky_worker=None):
    """Return (ok, reason)."""
    hw, m, caps = w["hw"], w["metrics"], w["caps"]
    if not w["enabled"] or w["status"] != "online":
        return False, "offline or disabled"
    if running_n >= (w.get("max_tasks") or 1):
        return False, "no free slot"
    if sticky_worker and w["id"] != sticky_worker:
        return False, "content files are on another worker"
    have = set(caps.get("list", []))
    missing = [c for c in req.get("caps", []) if c not in have]
    if missing:
        return False, "missing " + ",".join(missing)
    if req.get("os") and req["os"] != w.get("os"):
        return False, "os"
    if (hw.get("ram_gb") or 0) < req.get("ram_gb", 0):
        return False, "RAM too small"
    if req.get("ram_gb") and m.get("ram_free_gb") is not None and m["ram_free_gb"] < req["ram_gb"] * 0.5:
        return False, "RAM busy"
    if req.get("gpu") or req.get("weight") == "gpu":
        if not hw.get("gpu"):
            return False, "no GPU"
    if (hw.get("vram_gb") or 0) < req.get("vram_gb", 0):
        return False, "VRAM too small"
    if req.get("disk_gb") and (m.get("disk_free_gb") or 0) < req["disk_gb"]:
        return False, "disk full"
    if w["id"] in avoid:
        return False, "failed this task before"
    return True, ""


def score(w, req, running_n):
    cls = worker_class(w["hw"])
    ideal = IDEAL.get(req.get("weight", "light"), "weak")
    dist = abs(CLASS_ORDER.index(cls) - CLASS_ORDER.index(ideal))
    # A GPU box is also a strong CPU box: heavy work fits, but a plain strong box is preferred (keeps the GPU free).
    if ideal == "strong" and cls == "gpu":
        dist = 0.5
    m = w["metrics"]
    cpu_free = 1 - min(max((m.get("cpu_pct") or 0) / 100, 0), 1)
    ram_free = (m.get("ram_free_gb") or 0) / max(w["hw"].get("ram_gb") or 1, 1)
    return -10 * dist + 10 * cpu_free + 5 * ram_free - 6 * running_n + power(w["hw"]) / 100


def load_workers(db):
    out = []
    for w in db.query("SELECT * FROM workers"):
        w["hw"], w["metrics"], w["caps"] = unj(w["hw"], {}), unj(w["metrics"], {}), unj(w["caps"], {})
        out.append(w)
    return out


def running_counts(db):
    return {r["worker_id"]: r["n"] for r in db.query(
        "SELECT worker_id, COUNT(*) n FROM tasks WHERE status IN ('assigned','running') AND worker_id IS NOT NULL GROUP BY worker_id")}


def sticky_worker_for(db, task):
    """The worker that holds the content's local files (from an earlier keep_local task), if the kind is sticky."""
    from studio.tasks import kinds
    spec = kinds.get(task["kind"])
    if not spec.sticky or not task.get("content_id"):
        return None
    r = db.one("SELECT worker_id FROM tasks WHERE content_id=? AND status='completed' AND kind IN ('render.video','render.3d') "
               "AND worker_id IS NOT NULL ORDER BY finished_at DESC LIMIT 1", (task["content_id"],))
    return r["worker_id"] if r else None


def pick(workers, req, running, avoid=(), sticky=None):
    best, best_s, reasons = None, None, {}
    for w in workers:
        ok, why = eligible(w, req, running.get(w["id"], 0), avoid, sticky)
        if not ok:
            reasons[w["name"]] = why
            continue
        s = score(w, req, running.get(w["id"], 0))
        if best is None or s > best_s:
            best, best_s = w, s
    if best is None and avoid:
        # Only the worker(s) that failed before can run it: allow them rather than starve the task.
        return pick(workers, req, running, (), sticky)
    return best, reasons


def dispatch(db, queue, limit=50):
    """Assign queued worker tasks. Returns [(task_id, worker_name | None, reason)]."""
    workers = load_workers(db)
    running = running_counts(db)
    out = []
    rows = db.query("SELECT id, kind, req, payload, content_id, priority FROM tasks WHERE status='queued' "
                    "AND json_extract(req, '$.where')='worker' ORDER BY priority DESC, created_at LIMIT ?", (limit,))
    # Same priority: the most constrained task picks first (GPU, then heavy), so scarce boxes go to work that needs them.
    scarcity = {"gpu": 0, "heavy": 1, "medium": 2, "light": 3}
    rows.sort(key=lambda t: (-t["priority"], scarcity.get(unj(t["req"], {}).get("weight", "light"), 3)))
    for t in rows:
        req, payload = unj(t["req"], {}), unj(t["payload"], {})
        w, reasons = pick(workers, req, running, payload.get("_avoid", []), sticky_worker_for(db, t))
        if not w:
            out.append((t["id"], None, "; ".join(f"{k}: {v}" for k, v in reasons.items()) or "no workers"))
            continue
        try:
            queue.assign(t["id"], w["id"])
            running[w["id"]] = running.get(w["id"], 0) + 1
            out.append((t["id"], w["name"], "assigned"))
        except Exception as e:  # raced with a cancel
            out.append((t["id"], None, str(e)))
    return out
