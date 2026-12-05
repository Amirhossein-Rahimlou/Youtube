import time

import pytest

from studio import allocation
from studio.db import j
from studio.tasks.queue import Conflict, Queue


def add_worker(db, wid, name, cores=4, ram=8, vram=0, caps=("python", "internet"), status="online", cpu=10, max_tasks=1):
    db.execute("INSERT INTO workers(id, name, token_hash, os, hw, caps, metrics, status, enabled, max_tasks, enrolled_at, last_seen) "
               "VALUES(?,?,?,?,?,?,?,?,1,?,?,?)",
               (wid, name, "x", "linux", j({"cores": cores, "ram_gb": ram, "vram_gb": vram, "gpu": vram > 0}),
                j({"list": list(caps)}), j({"cpu_pct": cpu, "ram_free_gb": ram * 0.7, "disk_free_gb": 100}), status, max_tasks, time.time(), time.time()))


def test_lifecycle_idempotency_and_stale_worker(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    a = q.create("worker.selftest", {}, idem_key="k1")
    assert q.create("worker.selftest", {}, idem_key="k1") == a  # no duplicate
    assert q.get(a)["status"] == "queued"
    tok = q.assign(a, "w1")
    q.start(a, "w1", tok)
    with pytest.raises(Conflict):
        q.complete(a, "w1", "wrong-token")
    with pytest.raises(Conflict):
        q.complete(a, "w2", tok)
    assert q.complete(a, "w1", tok, {"x": 1}) == "completed"
    with pytest.raises(Conflict):  # never completes twice
        q.complete(a, "w1", tok)
    ev = [e["status"] for e in db.query("SELECT status FROM task_events WHERE task_id=? ORDER BY id", (a,))]
    assert ev == ["pending", "queued", "assigned", "running", "completed"]


def test_dependencies_and_cascade(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    a = q.create("worker.selftest", {})
    b = q.create("worker.selftest", {}, depends_on=[a])
    assert q.get(b)["status"] == "pending"
    tok = q.assign(a, "w1")
    q.start(a, "w1", tok)
    q.complete(a, "w1", tok)
    assert q.get(b)["status"] == "queued"
    c = q.create("worker.selftest", {}, max_attempts=1)
    d = q.create("worker.selftest", {}, depends_on=[c])
    tok = q.assign(c, "w1")
    q.start(c, "w1", tok)
    assert q.fail(c, "w1", tok, "boom") == "failed"
    q.promote()
    assert q.get(d)["status"] == "cancelled"


def test_retry_backoff_and_avoid(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    a = q.create("render.video", {"video_dir": "videos/economics/009-x"})
    tok = q.assign(a, "w1")
    q.start(a, "w1", tok)
    assert q.fail(a, "w1", tok, "exit 1") == "retrying"
    t = q.get(a)
    assert t["not_before"] > time.time() and t["payload"]["_avoid"] == ["w1"]
    db.execute("UPDATE tasks SET not_before=? WHERE id=?", (time.time() - 1, a))
    q.promote()
    tok = q.assign(a, "w2")
    q.start(a, "w2", tok)
    assert q.fail(a, "w2", tok, "exit 1") == "failed"  # max_attempts 2 for render
    q.retry(a)
    assert q.get(a)["status"] == "queued" and q.get(a)["attempts"] == 0


def test_lease_expiry_moves_task_and_timeout(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    a = q.create("worker.selftest", {})
    tok = q.assign(a, "dead")
    q.start(a, "dead", tok)
    db.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() - 1, a))
    out = q.reap()
    assert out == [(a, "failed")]  # selftest has max_attempts 1
    b = q.create("research.topic", {"slug": "x-y", "queries": ["x y"]})
    tok = q.assign(b, "w1")
    q.start(b, "w1", tok)
    db.execute("UPDATE tasks SET started_at=? WHERE id=?", (time.time() - 99999, b))
    assert q.reap()[0][1] == "retrying"
    assert "timeout" in q.get(b)["error"]
    # the old holder is told to stop at its next heartbeat
    assert q.renew("w1", [b]) == [b]


def test_cancel_running_and_queued(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    a = q.create("worker.selftest", {})
    assert q.cancel(a) == "cancelled"
    b = q.create("worker.selftest", {})
    tok = q.assign(b, "w1")
    q.start(b, "w1", tok)
    assert q.cancel(b) == "running"
    assert q.renew("w1", [b]) == [b]
    assert q.fail(b, "w1", tok, "stopped", False) == "cancelled"


def test_unsafe_payload_rejected_at_creation(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    for bad in ("../../etc", "/abs/path", "videos/x;rm -rf /", "C:\\x"):
        with pytest.raises(ValueError):
            q.create("voice.generate", {"video_dir": bad})


def test_allocation_matches_weight_to_class(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    add_worker(db, "weak", "laptop", cores=2, ram=4, caps=("python", "internet", "youtube_api"))
    add_worker(db, "strong", "desktop", cores=16, ram=32, caps=("python", "internet", "youtube_api", "bash", "node", "ffmpeg"))
    add_worker(db, "gpu", "gpu-box", cores=8, ram=32, vram=12, caps=("python", "bash", "node", "blender", "ffmpeg"))
    light = q.create("research.topic", {"slug": "a-b", "queries": ["a"]})
    heavy = q.create("render.video", {"video_dir": "videos/economics/010-x"})
    gpu = q.create("render.3d", {"video_dir": "videos/stories/003-x"})
    out = allocation.dispatch(db, q)
    res = {t: w for t, w, _ in out}
    assert res[light] == "laptop" and res[heavy] == "desktop" and res[gpu] == "gpu-box"


def test_allocation_hard_limits_and_dynamic_load(studio_env):
    db, settings, _ = studio_env
    q = Queue(db, settings)
    add_worker(db, "a", "a", cores=16, ram=32, caps=("python", "bash", "node", "ffmpeg"), cpu=95)
    add_worker(db, "b", "b", cores=16, ram=32, caps=("python", "bash", "node", "ffmpeg"), cpu=5)
    t = q.create("render.video", {"video_dir": "videos/economics/010-x"})
    assert allocation.dispatch(db, q)[0][1] == "b"  # less loaded box wins
    t2 = q.create("research.topic", {"slug": "a-b", "queries": ["a"]})
    r = allocation.dispatch(db, q)
    assert r[0][1] is None and "missing internet" in r[0][2]  # nobody has the caps: stays queued with the reason
    assert q.get(t2)["status"] == "queued"
    db.execute("UPDATE workers SET status='offline' WHERE id='b'")
    t3 = q.create("render.video", {"video_dir": "videos/economics/011-x"})
    assert {t: w for t, w, _ in allocation.dispatch(db, q)}[t3] == "a"  # a is busy only by CPU, still eligible
    assert q.get(t)["worker_id"] == "b"
    _ = t3
