"""Installed worker: the one-file agent runs from a folder with no repository, gets its code (runtime bundle) and
the task's folders from the controller, and runs a real task in a separate process."""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.error
from pathlib import Path

import pytest

from studio.tasks import kinds
from studio.workers import bundle
from studio.workers.agent import Api, Worker, extract
from studio.tests.test_e2e import ADMIN, server  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[2]


def standalone_env(home):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(STUDIO_WORKER_HOME=str(home), STUDIO_PIP="0")
    return env


def test_one_file_agent_installs_and_runs_without_repository(server, tmp_path):  # noqa: F811
    st, url, _ = server
    inst = tmp_path / "pc"           # what the installer makes: one file + its home
    inst.mkdir()
    # the installer downloads the agent from the controller, not from the repository
    agent = inst / "studio_worker.py"
    agent.write_bytes(Api(url).call("GET", "/install/agent.py"))
    assert b"class Worker" in agent.read_bytes()
    env = standalone_env(inst)

    tok = Api(url, ADMIN).call("POST", "/api/workers/join-token", {"name": "pc-installed"})
    # localhost is replaced by this PC's LAN address, so another PC can use the command
    assert "/install/worker.cmd?join=join_" in tok["install"]["windows_file"] and "127.0.0.1" not in tok["server"]
    r = subprocess.run([sys.executable, "-I", str(agent), "--home", str(inst), "enroll", "--server", url, "--join", tok["token"],
                        "--name", "pc-installed"], cwd=inst, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert json.loads((inst / "state.json").read_text())["name"] == "pc-installed"

    tid = Api(url, ADMIN).call("POST", "/api/tasks", {"kind": "worker.selftest"})["id"]
    # -I: isolated mode, so nothing from this repository can be imported by the agent process itself
    r = subprocess.run([sys.executable, "-I", str(agent), "--home", str(inst), "run", "--once"], cwd=inst, env=env,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    t = Api(url, ADMIN).call("GET", f"/api/tasks/{tid}")
    assert t["status"] == "completed", (t, r.stdout, r.stderr)
    assert t["result"]["outputs"]["cores"].isdigit()
    work = inst / "work"
    man = json.loads((work / ".studio-runtime.json").read_text())
    assert man["version"] == bundle.Runtime(st.root).version()
    assert (work / "pipeline/publish/upload.py").is_file() and (work / "channels").is_dir()
    assert not (work / "videos").exists() and not (work / ".git").exists()  # no project content without a task
    assert not any("node_modules" in f or f.endswith(".mp4") for f in man["files"])

    # an older agent file updates itself from the runtime and restarts into the new one
    agent.write_text(agent.read_text() + "\n# older copy\n")
    (work / ".studio-runtime.json").write_text(json.dumps({**man, "version": "old"}))
    tid = Api(url, ADMIN).call("POST", "/api/tasks", {"kind": "worker.selftest"})["id"]
    r = subprocess.run([sys.executable, "-I", str(agent), "--home", str(inst), "run", "--once"], cwd=inst, env=env,
                       capture_output=True, text=True, timeout=120)
    assert agent.read_bytes() == (ROOT / "studio/workers/agent.py").read_bytes(), r.stdout + r.stderr
    assert Api(url, ADMIN).call("GET", f"/api/tasks/{tid}")["status"] == "completed", r.stdout + r.stderr


def test_task_workspace_and_rules(server, tmp_path):  # noqa: F811
    st, url, _ = server
    vdir = "videos/economics/003-costco-13-billion"
    w = Worker(url, tmp_path / "w.json", "pc-ws", st.registry.join_token(), repo=tmp_path / "work", sync=True)
    w.heartbeat(full=True)
    tid = st.queue.create("gates.final", {"video_dir": vdir, "channel": "economics"})
    got = w.api.call("GET", "/api/workers/next")
    task = got["task"]
    assert task["id"] == tid and got["runtime"]
    assert task["run"]["argv"][:2] == ["{py}", "pipeline/review/gates.py"] and task["run"]["workspace"] == [vdir]
    w.fetch_workspace(task)
    assert (tmp_path / "work" / vdir / "script.md").is_file()
    assert not list((tmp_path / "work" / "videos").rglob("*.mp4"))
    # the workspace of a task needs its lease token
    with pytest.raises(urllib.error.HTTPError) as e:
        w.api.download(f"/api/workers/tasks/{tid}/workspace?token=wrong")
    assert e.value.code == 409
    # the runtime needs a worker token
    with pytest.raises(urllib.error.HTTPError) as e:
        Api(url).download("/api/workers/runtime")
    assert e.value.code == 401
    # a command that does not start with {py}, {py_voice} or bash is refused by the agent
    with pytest.raises(ValueError):
        w.substitute(["powershell", "-c", "x"])
    with pytest.raises(ValueError):
        kinds.run_spec("ai.script", {})


def test_extract_refuses_unsafe_members(tmp_path):
    def tar(name, kind=tarfile.REGTYPE):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            info = tarfile.TarInfo(name)
            info.type, info.size = kind, (0 if kind != tarfile.REGTYPE else 1)
            if kind == tarfile.SYMTYPE:
                info.linkname = "/etc/passwd"
            tf.addfile(info, io.BytesIO(b"x") if kind == tarfile.REGTYPE else None)
        return buf.getvalue()

    for bad in (tar("../evil"), tar("/abs"), tar("a/link", tarfile.SYMTYPE)):
        with pytest.raises(ValueError):
            extract(bad, tmp_path)
    with pytest.raises(ValueError):
        extract(tar("channels/x.yaml"), tmp_path, ["videos/a"])
    assert extract(tar("videos/a/b.json"), tmp_path, ["videos/a"]) == ["videos/a/b.json"]


def test_installer_files(server):  # noqa: F811
    st, url, _ = server
    a = Api(url)
    assert b"Register-ScheduledTask" in a.call("GET", "/install/worker.ps1")
    assert b"systemctl --user" in a.call("GET", "/install/worker.sh")
    cmd = a.call("GET", "/install/worker.cmd?join=join_abcdefghijklmnop&name=render-pc")
    assert b"-Join 'join_abcdefghijklmnop'" in cmd and b"/install/worker.ps1'" in cmd and b"\r\n" in cmd
    with pytest.raises(urllib.error.HTTPError):
        a.call("GET", "/install/worker.cmd?join=x';calc;'")
    ps1 = (ROOT / "studio/workers/install/worker.ps1").read_bytes()
    assert all(b < 128 for b in ps1), "worker.ps1 must stay ASCII (Windows PowerShell 5.1 reads it as ANSI)"
    if shutil.which("bash"):
        assert subprocess.run(["bash", "-n", str(ROOT / "studio/workers/install/worker.sh")]).returncode == 0
