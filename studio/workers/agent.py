"""Studio worker: runs on any Windows or Linux PC with a checkout of this repository.

  python -m studio worker --server http://<controller>:8765 --join <join token> --name render-pc
  (after the first run the credentials are saved in ~/.studio-worker.json; then only --server is needed)

Loop: heartbeat every N s (hardware, live usage, installed tools, running task ids) -> ask for the next task ->
download its input files -> run the command built from studio/tasks/kinds.py -> stream logs -> upload outputs ->
report. A cancel request (or a lease lost to another worker) kills the whole process tree.
"""
import glob
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from studio.tasks import kinds
from studio.workers import probe

ROOT = Path(__file__).resolve().parents[2]


class Api:
    def __init__(self, server, token=None):
        self.server, self.token = server.rstrip("/"), token

    def call(self, method, path, body=None, raw=None, timeout=60):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        data = None
        if raw is not None:
            data, headers["Content-Type"] = raw, "application/octet-stream"
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        req = urllib.request.Request(self.server + path, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b = r.read()
            return json.loads(b) if r.headers.get("Content-Type", "").startswith("application/json") else b


def bash_path():
    if os.name == "nt":
        for p in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files\Git\usr\bin\bash.exe"):
            if os.path.exists(p):
                return p
    return shutil.which("bash") or "bash"


def kill_tree(proc):
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            time.sleep(3)
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass


class Worker:
    def __init__(self, server, state_file=None, name=None, join=None, max_tasks=1, ollama_url=None, advertise_ollama=None,
                 repo=ROOT, heartbeat_s=15):
        self.state_file = Path(state_file or Path.home() / ".studio-worker.json")
        self.repo = Path(repo)
        self.max_tasks, self.heartbeat_s = max_tasks, heartbeat_s
        self.ollama_url, self.advertise_ollama = ollama_url, advertise_ollama
        self.running = {}   # task id -> {"proc": Popen | None, "stop": Event}
        self.lock = threading.Lock()
        self.stop_all = threading.Event()
        state = json.loads(self.state_file.read_text()) if self.state_file.exists() else {}
        self.api = Api(server, state.get("token"))
        if not state.get("token"):
            if not join:
                raise SystemExit("first run needs --join <token> (dashboard > Workers > New join token)")
            r = self.api.call("POST", "/api/workers/enroll", {
                "join_token": join, "name": name or platform.node() or "worker",
                "os": sys.platform, "hw": probe.hardware(str(self.repo)), "caps": self.caps()})
            state = {"worker_id": r["worker_id"], "token": r["token"], "name": r["name"], "server": server}
            self.state_file.write_text(json.dumps(state))
            try:
                os.chmod(self.state_file, 0o600)
            except OSError:
                pass
            self.api.token = r["token"]
        self.name = state.get("name")

    def caps(self):
        return probe.capabilities(self.ollama_url, self.advertise_ollama)

    # ----- heartbeat -----
    def heartbeat(self, full=False):
        body = {"metrics": probe.metrics(str(self.repo)), "running": list(self.running), "max_tasks": self.max_tasks, "os": sys.platform}
        if full:
            body.update(hw=probe.hardware(str(self.repo)), caps=self.caps())
        r = self.api.call("POST", "/api/workers/heartbeat", body)
        for tid in r.get("stop", []):
            with self.lock:
                t = self.running.get(tid)
            if t:
                t["stop"].set()
                if t.get("proc"):
                    kill_tree(t["proc"])

    def heartbeat_loop(self):
        n = 0
        while not self.stop_all.is_set():
            try:
                self.heartbeat(full=(n % 20 == 0))  # full probe every ~5 min, metrics every beat
            except (urllib.error.URLError, OSError, ValueError) as e:
                print(f"heartbeat failed: {e}", flush=True)
            n += 1
            self.stop_all.wait(self.heartbeat_s)

    # ----- one task -----
    def substitute(self, args):
        py = os.environ.get("STUDIO_PY", sys.executable)
        out = {"{py}": py, "{py_voice}": os.environ.get("STUDIO_PY_VOICE", py),
               "{out}": os.environ.get("STUDIO_OUT", str(Path.home() / "yt-out")).replace("\\", "/")}
        res = []
        for a in args:
            for k, v in out.items():
                a = a.replace(k, v)
            res.append(a)
        if res and res[0] == "bash":
            res[0] = bash_path()
        return res

    def fetch_inputs(self, spec, payload):
        for rel in (spec.inputs(payload) if spec.inputs else []):
            rel = kinds.safe_rel(rel)
            try:
                data = self.api.call("GET", "/api/workers/files?" + urllib.parse.urlencode({"path": rel}), timeout=600)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    continue  # optional input that the controller does not have
                raise
            dest = self.repo / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

    def upload_outputs(self, tid, token, spec, payload):
        sent = []
        for pattern in (spec.outputs(payload) if spec.outputs else []):
            for f in glob.glob(str(self.repo / pattern)):
                p = Path(f)
                if not p.is_file() or p.stat().st_size > 200 * 2**20:
                    continue
                rel = p.relative_to(self.repo).as_posix()
                self.api.call("PUT", f"/api/workers/tasks/{tid}/files?" + urllib.parse.urlencode({"token": token, "path": rel}),
                              raw=p.read_bytes(), timeout=1800)
                sent.append(rel)
        return sent

    def run_task(self, task):
        tid, token, spec, payload = task["id"], task["lease_token"], kinds.get(task["kind"]), task["payload"]
        stop = self.running[tid]["stop"]
        logbuf, last_flush = [], time.time()

        def flush():
            nonlocal logbuf, last_flush
            if logbuf:
                try:
                    self.api.call("POST", f"/api/workers/tasks/{tid}/log", {"token": token, "lines": logbuf})
                except (urllib.error.URLError, OSError):
                    pass
                logbuf, last_flush = [], time.time()

        try:
            self.api.call("POST", f"/api/workers/tasks/{tid}/start", {"token": token})
            if os.environ.get("STUDIO_GIT_PULL", "1") == "1" and (self.repo / ".git").exists():
                subprocess.run(["git", "pull", "-q", "--ff-only"], cwd=self.repo, capture_output=True, timeout=300)
            self.fetch_inputs(spec, payload)
            args = self.substitute(spec.argv(payload))
            env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", CHANNEL=str(payload.get("channel", "")))
            for k in list(env):  # pass through only the secrets this kind needs
                if any(k.endswith(s) for s in ("_KEY", "_TOKEN", "_SECRET")) and k not in spec.secrets and not k.startswith("STUDIO_"):
                    env.pop(k)
            kw = {"start_new_session": True} if os.name != "nt" else {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            proc = subprocess.Popen(args, cwd=self.repo, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace", **kw)
            self.running[tid]["proc"] = proc
            outputs = {}
            deadline = time.time() + task["timeout_s"]
            for line in proc.stdout:
                line = line.rstrip()
                logbuf.append(line)
                if line.startswith("STUDIO_OUTPUT "):
                    k, _, v = line[len("STUDIO_OUTPUT "):].partition("=")
                    outputs[k] = v
                if len(logbuf) >= 50 or time.time() - last_flush > 5:
                    flush()
                if stop.is_set() or time.time() > deadline:
                    kill_tree(proc)
            proc.wait()
            flush()
            if stop.is_set():
                self.api.call("POST", f"/api/workers/tasks/{tid}/fail", {"token": token, "error": "stopped (cancelled or reassigned)", "retryable": False})
                return
            if time.time() > deadline:
                raise RuntimeError(f"timeout after {task['timeout_s']}s")
            if proc.returncode != 0:
                raise RuntimeError(f"exit code {proc.returncode}")
            sent = self.upload_outputs(tid, token, spec, payload)
            self.api.call("POST", f"/api/workers/tasks/{tid}/complete", {"token": token, "result": {"files": sent, "outputs": outputs}})
            if os.environ.get("STUDIO_KEEP_WORK") != "1":
                shutil.rmtree(self.repo / "pipeline/render/out/tmp", ignore_errors=True)
        except Exception as e:  # report every failure; the controller decides about retries
            flush()
            try:
                self.api.call("POST", f"/api/workers/tasks/{tid}/fail", {"token": token, "error": f"{type(e).__name__}: {e}"[-3000:], "retryable": True})
            except (urllib.error.URLError, OSError):
                pass  # the lease will expire and the controller requeues it
        finally:
            with self.lock:
                self.running.pop(tid, None)

    # ----- main loop -----
    def run(self, once=False):
        self.heartbeat(full=True)
        threading.Thread(target=self.heartbeat_loop, daemon=True).start()
        print(f"worker {self.name} connected to {self.api.server}", flush=True)
        while not self.stop_all.is_set():
            got = False
            if len(self.running) < self.max_tasks:
                try:
                    r = self.api.call("GET", "/api/workers/next")
                    task = r.get("task")
                    if task:
                        got = True
                        with self.lock:
                            self.running[task["id"]] = {"proc": None, "stop": threading.Event()}
                        th = threading.Thread(target=self.run_task, args=(task,), daemon=True)
                        th.start()
                        if once:
                            th.join()
                            return
                except (urllib.error.URLError, OSError, ValueError) as e:
                    print(f"poll failed: {e}", flush=True)
            if once and not got:
                return
            self.stop_all.wait(1 if got else 5)
