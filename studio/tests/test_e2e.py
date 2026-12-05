"""End to end over real HTTP: controller server + real worker processes running a real subprocess task."""
import json
import socket
import threading
import time
import urllib.error

import pytest
import uvicorn

from studio.orchestrator import Studio
from studio.server.app import create_app
from studio.workers.agent import Api, Worker

ADMIN = "test-admin-token-123456"


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def server(studio_env, monkeypatch, tmp_path):
    db, settings, _ = studio_env
    monkeypatch.setenv("STUDIO_ADMIN_TOKEN", ADMIN)
    monkeypatch.setenv("STUDIO_GIT_PULL", "0")
    st = Studio(db_path=settings.get("server.db_path"), config=settings.path)
    app = create_app(st, start_loop=False)
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield st, f"http://127.0.0.1:{port}", tmp_path
    srv.should_exit = True
    th.join(5)


def test_worker_runs_real_task_and_failover(server):
    st, url, tmp = server
    admin = Api(url, ADMIN)
    w1 = Worker(url, tmp / "w1.json", "pc-one", st.registry.join_token(), heartbeat_s=1)
    w1.heartbeat(full=True)
    tid = admin.call("POST", "/api/tasks", {"kind": "worker.selftest"})["id"]
    w1.run(once=True)
    w1.stop_all.set()
    t = admin.call("GET", f"/api/tasks/{tid}")
    assert t["status"] == "completed", t
    assert t["result"]["outputs"]["cores"].isdigit()
    assert any("STUDIO_OUTPUT" in l for l in t["log"])
    workers = admin.call("GET", "/api/workers")
    assert workers[0]["name"] == "pc-one" and "python" in workers[0]["caps"]["list"]

    # A second worker takes a task and dies before finishing: the lease expires and pc-one finishes it.
    w2 = Worker(url, tmp / "w2.json", "pc-two", st.registry.join_token(), heartbeat_s=1)
    w2.heartbeat(full=True)
    st.registry.set_enabled(w1_id := st.db.scalar("SELECT id FROM workers WHERE name='pc-one'"), False)
    tid2 = st.queue.create("worker.selftest", {}, max_attempts=3)
    got = w2.api.call("GET", "/api/workers/next")["task"]
    assert got["id"] == tid2
    w2.api.call("POST", f"/api/workers/tasks/{tid2}/start", {"token": got["lease_token"]})
    st.db.execute("UPDATE tasks SET lease_until=? WHERE id=?", (time.time() - 1, tid2))
    st.db.execute("UPDATE workers SET last_seen=? WHERE name='pc-two'", (time.time() - 3600,))
    st.registry.mark_offline()
    assert st.queue.reap()[0] == (tid2, "retrying")
    with pytest.raises(urllib.error.HTTPError) as e:  # the dead worker comes back: its result is refused
        w2.api.call("POST", f"/api/workers/tasks/{tid2}/complete", {"token": got["lease_token"], "result": {}})
    assert e.value.code == 409
    st.db.execute("UPDATE tasks SET not_before=? WHERE id=?", (time.time() - 1, tid2))
    st.registry.set_enabled(w1_id, True)
    w1.stop_all.clear()
    w1.run(once=True)
    w1.stop_all.set()
    t2 = st.queue.get(tid2)
    assert t2["status"] == "completed" and t2["worker_id"] == w1_id and t2["attempts"] == 2


def test_worker_auth_and_file_rules(server):
    st, url, tmp = server
    with pytest.raises(urllib.error.HTTPError) as e:
        Api(url, "nope.nope").call("GET", "/api/workers/next")
    assert e.value.code == 401
    with pytest.raises(urllib.error.HTTPError) as e:  # join tokens are single use
        tok = st.registry.join_token()
        Api(url).call("POST", "/api/workers/enroll", {"join_token": tok, "name": "a"})
        Api(url).call("POST", "/api/workers/enroll", {"join_token": tok, "name": "b"})
    assert e.value.code == 401
    w = Worker(url, tmp / "w.json", "pc", st.registry.join_token())
    for bad in ("../studio/data/admin_token", "studio/config/studio.yaml", "/etc/passwd"):
        with pytest.raises(urllib.error.HTTPError) as e:
            w.api.call("GET", "/api/workers/files?path=" + bad)
        assert e.value.code in (400, 403)
    assert w.api.call("GET", "/api/workers/files?path=channels/economics/channel.yaml").startswith(b"# Channel identity")
    # a worker can only upload the declared outputs of a task it holds
    tid = st.queue.create("worker.selftest", {})
    t = w.api.call("GET", "/api/workers/next")["task"]
    with pytest.raises(urllib.error.HTTPError) as e:
        w.api.call("PUT", f"/api/workers/tasks/{tid}/files?token={t['lease_token']}&path=channels/economics/channel.yaml", raw=b"x")
    assert e.value.code == 403


def test_dashboard_api_requires_admin_and_works(server):
    st, url, _ = server
    with pytest.raises(urllib.error.HTTPError) as e:
        Api(url).call("GET", "/api/overview")
    assert e.value.code == 401
    a = Api(url, ADMIN)
    o = a.call("GET", "/api/overview")
    assert o["channels"] >= 0 and "ai" in o
    chans = a.call("GET", "/api/channels")
    assert {"economics", "stories"} <= {c["id"] for c in chans}
    ai = a.call("GET", "/api/ai")
    assert {c["name"] for c in ai["capabilities"]} >= {"script.section", "qa.hook"}
    with pytest.raises(urllib.error.HTTPError) as e:
        a.call("POST", "/api/settings", {"key": "ai.providers.supervisor.api_key", "value": "sk-x"})
    assert e.value.code == 400
    assert a.call("POST", "/api/settings", {"key": "ai.mode", "value": "fully_offline"})["value"] == "fully_offline"
    page = a.call("GET", "/")
    assert b"STUDIO" in page
    assert json.loads(json.dumps(a.call("GET", "/api/calendar")))["approvals"] == []
