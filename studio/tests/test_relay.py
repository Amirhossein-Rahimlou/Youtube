"""Shared-hosting relay: the real relay.php under PHP's built-in server, the controller connected to it, and a
one-file worker that knows only the relay address. Skipped when php is not installed."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

from studio import relay
from studio.tests.test_e2e import ADMIN, server  # noqa: F401  (fixture)
from studio.workers.agent import Api, Worker

pytestmark = pytest.mark.skipif(not shutil.which("php"), reason="php not installed")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture
def relayed(server, tmp_path):  # noqa: F811
    st, url, _ = server
    port = free_port()
    out = relay.setup(tmp_path / "data", f"http://127.0.0.1:{port}")
    cfg = relay.load(tmp_path / "data")
    php = subprocess.Popen(["php", "-S", f"127.0.0.1:{port}", "-t", str(out), str(out / "relay.php")],
                           env=dict(os.environ, PHP_CLI_SERVER_WORKERS="12"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
            break
        except OSError:
            time.sleep(0.1)
    r = relay.Relay(cfg["url"], cfg["key"], int(url.rsplit(":", 1)[1]), threads=4).start()
    assert r.connected.wait(10)
    yield st, cfg["url"], r, tmp_path
    r.stop.set()
    php.terminate()


def test_worker_and_dashboard_through_relay(relayed):
    st, rurl, r, tmp = relayed
    assert r.ping()["ok"]
    # wrong relay key is refused by relay.php
    with pytest.raises(urllib.error.HTTPError) as e:
        relay.Relay(rurl, "wrong", 1).ping()
    assert e.value.code == 401
    # dashboard: page and admin API through the relay
    assert b"STUDIO" in Api(rurl).call("GET", "/").upper()
    assert Api(rurl, ADMIN).call("GET", "/api/workers") == []

    # one-file worker that knows only the relay address: enroll, runtime bundle (multi-chunk), real task
    inst = tmp / "pc"
    inst.mkdir()
    agent = inst / "studio_worker.py"
    agent.write_bytes(Api(rurl).call("GET", "/install/agent.py"))
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env["STUDIO_PIP"] = "0"
    tok = Api(rurl, ADMIN).call("POST", "/api/workers/join-token", {})["token"]
    subprocess.run([sys.executable, "-I", str(agent), "--home", str(inst), "enroll", "--server", rurl, "--join", tok],
                   check=True, env=env, capture_output=True, timeout=60)
    tid = Api(rurl, ADMIN).call("POST", "/api/tasks", {"kind": "worker.selftest"})["id"]
    p = subprocess.run([sys.executable, "-I", str(agent), "--home", str(inst), "run", "--once"], env=env,
                       capture_output=True, text=True, timeout=180)
    t = Api(rurl, ADMIN).call("GET", f"/api/tasks/{tid}")
    assert t["status"] == "completed", (t, p.stdout, p.stderr)
    assert (inst / "work/pipeline/publish/upload.py").is_file()


def test_big_workspace_through_relay(relayed):
    st, rurl, r, tmp = relayed
    vdir = "videos/economics/003-costco-13-billion"
    w = Worker(rurl, tmp / "w.json", "pc-big", st.registry.join_token(), repo=tmp / "work", sync=True)
    w.heartbeat(full=True)
    st.queue.create("gates.final", {"video_dir": vdir, "channel": "economics"})
    task = w.api.call("GET", "/api/workers/next")["task"]
    t0 = time.time()
    w.fetch_workspace(task)  # about 23 MB: six relay chunks
    assert (tmp / "work" / vdir / "script.md").is_file()
    assert time.time() - t0 < 60
    leftovers = [f for f in (tmp / "data/relay/relay-data").rglob("*") if f.is_file() and f.name != ".htaccess"]
    assert leftovers == []
