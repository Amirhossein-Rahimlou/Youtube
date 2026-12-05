#!/usr/bin/env python3
"""Studio worker agent. One file, Python 3.10+ standard library only (psutil is used when installed).

Installed worker (no repository on the PC). The installer from the dashboard does all of this:
  python studio_worker.py enroll --server http://<controller>:8765 --join <join token> [--name render-pc]
  python studio_worker.py run          (runs until stopped; the installer starts it at log-on)
  python studio_worker.py status
The agent keeps its files in ~/.studio-worker (or STUDIO_WORKER_HOME): state.json (its worker token),
worker.env (API keys this PC may use, KEY=VALUE lines), work/ (the runtime and task folders), worker.log.
The controller sends the code it needs (the runtime bundle, updated by version, including a newer copy of this
file) and the folders of each task. Nothing else has to be copied to the PC.

Developer mode, inside a checkout of the repository (no download, runs the checkout's code):
  python -m studio worker --server http://<controller>:8765 --join <token> --name dev-pc

Loop: heartbeat every N s (hardware, live usage, installed tools, running task ids) -> update the runtime when
idle and the controller has a new version -> ask for the next task -> download its workspace and input files ->
run the command the controller built from its task kind registry (an argument list, never a shell string) ->
stream logs -> upload declared outputs -> report. A cancel request (or a lease lost to another worker) kills the
whole process tree.
"""
import argparse
import glob
import hashlib
import hmac
import io
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None

AGENT_VERSION = 2
SAFE = re.compile(r"^[A-Za-z0-9._/\- ]+$")
PROGRAMS = ("{py}", "{py_voice}", "bash")
MAX_UPLOAD = 200 * 2**20
# The installed agent runs hidden (pythonw.exe); child programs must not open console windows.
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}  # CREATE_NO_WINDOW


def console_python():
    """python.exe next to pythonw.exe (children need real stdout pipes); sys.executable elsewhere."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return sys.executable


def safe_rel(p):
    """A repository-relative path without traversal. Raises ValueError otherwise."""
    p = str(p).replace("\\", "/").strip()
    if not p or p.startswith("/") or ".." in p.split("/") or not SAFE.match(p) or ":" in p:
        raise ValueError(f"unsafe path {p!r}")
    return p


# ---------------------------------------------------------------- probe (hardware, usage, tools) ----
def _run(args, timeout=8):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout, **NOWIN).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def gpus():
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu", "--format=csv,noheader,nounits"])
    res = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 4:
            try:
                res.append({"name": parts[0], "vram_gb": round(float(parts[1]) / 1024, 1),
                            "vram_used_gb": round(float(parts[2]) / 1024, 1), "util_pct": float(parts[3])})
            except ValueError:
                pass
    return res


def ram_gb():
    if psutil:
        return round(psutil.virtual_memory().total / 2**30, 1)
    try:
        return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    except (ValueError, OSError, AttributeError):
        return 0


def hardware(work_dir="."):
    g = gpus()
    return {"cores": os.cpu_count() or 1, "ram_gb": ram_gb(), "gpu": bool(g), "gpus": [x["name"] for x in g],
            "vram_gb": max([x["vram_gb"] for x in g], default=0), "disk_gb": round(shutil.disk_usage(work_dir).total / 2**30, 1),
            "cpu": platform.processor() or platform.machine()}


def metrics(work_dir="."):
    m = {"disk_free_gb": round(shutil.disk_usage(work_dir).free / 2**30, 1)}
    if psutil:
        vm = psutil.virtual_memory()
        m.update(cpu_pct=psutil.cpu_percent(interval=0.3), ram_free_gb=round(vm.available / 2**30, 1), ram_pct=vm.percent)
    else:
        try:
            m["cpu_pct"] = round(os.getloadavg()[0] / (os.cpu_count() or 1) * 100, 1)
        except (OSError, AttributeError):
            m["cpu_pct"] = None
    g = gpus()
    if g:
        m["gpu_util_pct"] = max(x["util_pct"] for x in g)
        m["vram_free_gb"] = round(max(x["vram_gb"] - x["vram_used_gb"] for x in g), 1)
    return m


def ollama(url):
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.loads(r.read()).get("models", [])]
    except (OSError, ValueError):
        return None


def capabilities(ollama_url=None, advertise_ollama_url=None):
    """What is installed and usable here. Secrets are reported by NAME only, never by value."""
    have = ["python"]
    for tool, cap in (("ffmpeg", "ffmpeg"), ("node", "node"), ("npx", "npx"), ("git", "git"), ("bash", "bash"), ("blender", "blender")):
        if shutil.which(tool):
            have.append(cap)
    if os.name == "nt" and "bash" not in have and bash_path() != "bash":
        have.append("bash")
    env = os.environ
    if all(env.get(k) for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")):
        have.append("youtube_api")
    for k, cap in (("GEMINI_API_KEY", "gemini"), ("PIXABAY_API_KEY", "pixabay"), ("PEXELS_API_KEY", "pexels")):
        if env.get(k):
            have.append(cap)
    if env.get("STUDIO_NO_INTERNET") != "1":
        have.append("internet")
    caps = {"list": sorted(set(have))}
    if ollama_url:
        models = ollama(ollama_url)
        if models is not None:
            caps["list"].append("ollama")
            caps["ollama"] = {"url": advertise_ollama_url or ollama_url, "models": models}
    return caps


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
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, **NOWIN)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            time.sleep(3)
            if proc.poll() is None:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass


# ---------------------------------------------------------------- HTTP ----
class Api:
    def __init__(self, server, token=None):
        self.server, self.token = server.rstrip("/"), token

    def _open(self, method, path, body=None, raw=None, timeout=60):
        # X-Worker-Token too: some shared hosts drop Authorization before the relay sees it
        headers = {"Authorization": f"Bearer {self.token}", "X-Worker-Token": self.token} if self.token else {}
        headers["User-Agent"] = f"studio-worker/{AGENT_VERSION}"
        data = None
        if raw is not None:
            data, headers["Content-Type"] = raw, "application/octet-stream"
        elif body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        req = urllib.request.Request(self.server + path, data=data, headers=headers, method=method)
        return urllib.request.urlopen(req, timeout=timeout)

    def call(self, method, path, body=None, raw=None, timeout=60):
        with self._open(method, path, body, raw, timeout) as r:
            b = r.read()
            return json.loads(b) if r.headers.get("Content-Type", "").startswith("application/json") else b

    def download(self, path, timeout=1800):
        """(bytes, headers) of a GET."""
        with self._open("GET", path, timeout=timeout) as r:
            return r.read(), r.headers


def extract(data, dest, allowed_prefixes=None):
    """Extracts a gzip tar of regular files into dest. Refuses links, devices and paths outside dest.
    Returns the list of relative paths written."""
    dest = Path(dest)
    written = []
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        for m in tf.getmembers():
            if m.isdir():
                continue
            if not m.isfile():
                raise ValueError(f"refused tar member {m.name!r} (not a regular file)")
            rel = safe_rel(m.name)
            if allowed_prefixes and not any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in allowed_prefixes):
                raise ValueError(f"refused tar member {rel!r} (outside the task workspace)")
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".part")
            with tf.extractfile(m) as src, open(tmp, "wb") as out:
                shutil.copyfileobj(src, out)
            os.replace(tmp, target)
            written.append(rel)
    return written


def load_env_file(path):
    """KEY=VALUE lines (# comments). Values already in the environment win."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


# ---------------------------------------------------------------- worker ----
class Worker:
    """workspace: folder with the repository layout where tasks run. sync=True: the runtime comes from the
    controller (installed worker). sync=False: the workspace is a repository checkout (developer mode)."""

    def __init__(self, server, state_file=None, name=None, join=None, max_tasks=1, ollama_url=None, advertise_ollama=None,
                 repo=None, heartbeat_s=15, sync=False, self_update=False, pip=False):
        self.state_file = Path(state_file or Path.home() / ".studio-worker.json")
        self.repo = Path(repo or Path(__file__).resolve().parents[2])
        self.repo.mkdir(parents=True, exist_ok=True)
        self.max_tasks, self.heartbeat_s = max_tasks, heartbeat_s
        self.ollama_url, self.advertise_ollama = ollama_url, advertise_ollama
        self.sync, self.self_update, self.pip = sync, self_update, pip
        self.remote_runtime = None
        self.running = {}   # task id -> {"proc": Popen | None, "stop": Event}
        self.lock = threading.Lock()
        self.stop_all = threading.Event()
        state = json.loads(self.state_file.read_text()) if self.state_file.exists() else {}
        if state.get("server") and state["server"].rstrip("/") != server.rstrip("/") and not join:
            print(f"note: enrolled at {state['server']}, now using {server}", flush=True)
        self.api = Api(server, state.get("token"))
        if not state.get("token"):
            if not join:
                raise SystemExit("first run needs a join token (dashboard > Workers > Add a worker)")
            r = self.api.call("POST", "/api/workers/enroll", {
                "join_token": join, "name": name or platform.node() or "worker",
                "os": sys.platform, "hw": hardware(str(self.repo)), "caps": self.caps()})
            state = {"worker_id": r["worker_id"], "token": r["token"], "name": r["name"], "server": server.rstrip("/"),
                     "rendezvous": r.get("rendezvous"), "server_ts": int(time.time())}
            self.api.token = r["token"]
        self.state = state
        self.save_state()
        self.name = state.get("name")
        self.fail_since = None

    def save_state(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(self.state))
        try:
            os.chmod(self.state_file, 0o600)
        except OSError:
            pass

    # ----- finding the controller again after its tunnel address changed -----
    def discover(self):
        """Reads the signed address notices on the controller's relay topic. Switches to the newest valid address
        that is newer than the current one. Returns True when the address changed."""
        rv = self.state.get("rendezvous")
        if not rv:
            return False
        try:
            with urllib.request.urlopen(f"{rv['relay']}/{rv['topic']}/json?poll=1&since=24h", timeout=20) as r:
                lines = r.read().decode("utf-8", "replace").splitlines()
        except (OSError, ValueError, KeyError) as e:
            print(f"address relay not reachable: {e}", flush=True)
            return False
        best = None
        for line in lines:
            try:
                n = json.loads(json.loads(line).get("message", ""))
                good = hmac.new(rv["key"].encode(), f"{n['url']}|{int(n['ts'])}".encode(), hashlib.sha256).hexdigest()
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
            if hmac.compare_digest(good, str(n.get("sig", ""))) and str(n["url"]).startswith("https://"):
                if int(n["ts"]) > int(self.state.get("server_ts", 0)) and (not best or n["ts"] > best["ts"]):
                    best = n
        if not best or best["url"].rstrip("/") == self.api.server:
            return False
        self.api.server = best["url"].rstrip("/")
        self.state.update(server=self.api.server, server_ts=int(best["ts"]))
        self.save_state()
        print(f"controller moved: now {self.api.server}", flush=True)
        return True

    def note_failure(self):
        """Called after a failed call to the controller: after 90 s without contact, look for a new address."""
        now = time.time()
        if self.fail_since is None:
            self.fail_since = now
        elif now - self.fail_since > 90 and self.discover():
            self.fail_since = None

    def note_success(self, r):
        self.fail_since = None
        rv = r.get("rendezvous") if isinstance(r, dict) else None
        if rv and rv != self.state.get("rendezvous"):
            self.state["rendezvous"] = rv
            self.save_state()

    def caps(self):
        c = capabilities(self.ollama_url, self.advertise_ollama)
        c["agent"] = AGENT_VERSION
        return c

    # ----- runtime (code from the controller) -----
    @property
    def manifest_path(self):
        return self.repo / ".studio-runtime.json"

    def local_runtime(self):
        try:
            return json.loads(self.manifest_path.read_text())
        except (OSError, ValueError):
            return {}

    def needs_sync(self):
        return self.sync and self.remote_runtime and self.remote_runtime != self.local_runtime().get("version")

    def sync_runtime(self):
        """Downloads the runtime bundle, replaces the old code files, installs changed Python packages and, when the
        bundle carries a newer copy of this agent, restarts into it. Returns True when the agent file changed."""
        data, headers = self.api.download("/api/workers/runtime")
        version = headers.get("X-Runtime-Version", "")
        old = self.local_runtime()
        files = extract(data, self.repo)
        for rel in set(old.get("files", [])) - set(files):  # code files removed on the controller
            try:
                (self.repo / rel).unlink()
            except OSError:
                pass
        man = {"version": version, "files": sorted(files), "req": old.get("req"), "at": time.time()}
        req = self.repo / "studio/worker-requirements.txt"
        if self.pip and req.is_file():
            h = hashlib.sha256(req.read_bytes()).hexdigest()
            if h != old.get("req"):
                print("installing Python packages of the new runtime", flush=True)
                r = subprocess.run([console_python(), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(req)],
                                   capture_output=True, text=True, **NOWIN)
                if r.returncode == 0:
                    man["req"] = h
                else:
                    print("pip install failed (retried with the next runtime):\n" + (r.stdout + r.stderr)[-2000:], flush=True)
        self.manifest_path.write_text(json.dumps(man))
        self.remote_runtime = version
        print(f"runtime {version} ready ({len(files)} files)", flush=True)
        if self.self_update:
            new = self.repo / "studio/workers/agent.py"
            me = Path(__file__).resolve()
            if new.is_file() and new.read_bytes() != me.read_bytes():
                shutil.copyfile(new, me)
                return True
        return False

    def maybe_sync(self):
        """Updates the runtime only while no task runs (a sync replaces files a running task may use)."""
        if not self.needs_sync() or self.running:
            return
        try:
            if self.sync_runtime():
                print("agent updated; restarting", flush=True)
                self.stop_all.set()
                args = [sys.executable, str(Path(__file__).resolve())] + sys.argv[1:]
                if os.name == "nt":  # execv breaks arguments with spaces on Windows: start the new agent, then leave
                    subprocess.Popen(args, close_fds=True, creationflags=0x00000008 | 0x00000200)  # DETACHED, NEW_GROUP
                    os._exit(0)
                os.execv(sys.executable, args)
        except (urllib.error.URLError, OSError, ValueError, tarfile.TarError) as e:
            print(f"runtime update failed: {e}", flush=True)

    # ----- heartbeat -----
    def heartbeat(self, full=False):
        body = {"metrics": metrics(str(self.repo)), "running": list(self.running), "max_tasks": self.max_tasks, "os": sys.platform}
        if full:
            body.update(hw=hardware(str(self.repo)), caps=self.caps())
        r = self.api.call("POST", "/api/workers/heartbeat", body)
        self.note_success(r)
        if r.get("runtime"):
            self.remote_runtime = r["runtime"]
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
                if not isinstance(e, urllib.error.HTTPError):
                    self.note_failure()
            n += 1
            self.stop_all.wait(self.heartbeat_s)

    # ----- one task -----
    def substitute(self, args):
        if not args or args[0] not in PROGRAMS:
            raise ValueError(f"refused command {args[:1]!r}: only {', '.join(PROGRAMS)}")
        py = os.environ.get("STUDIO_PY", console_python())
        out = {"{py}": py, "{py_voice}": os.environ.get("STUDIO_PY_VOICE", py),
               "{out}": os.environ.get("STUDIO_OUT", str(Path.home() / "yt-out")).replace("\\", "/")}
        res = []
        for a in args:
            a = str(a)
            for k, v in out.items():
                a = a.replace(k, v)
            res.append(a)
        if res[0] == "bash":
            res[0] = bash_path()
        return res

    def fetch_workspace(self, task):
        dirs = [safe_rel(d) for d in task["run"].get("workspace") or []]
        if not dirs or not self.sync:
            return
        data, _ = self.api.download(f"/api/workers/tasks/{task['id']}/workspace?" + urllib.parse.urlencode({"token": task["lease_token"]}))
        extract(data, self.repo, dirs)

    def fetch_inputs(self, task):
        for rel in task["run"].get("inputs") or []:
            rel = safe_rel(rel)
            try:
                data = self.api.call("GET", "/api/workers/files?" + urllib.parse.urlencode({"path": rel}), timeout=600)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    continue  # optional input that the controller does not have
                raise
            dest = self.repo / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)

    def upload_outputs(self, task):
        tid, token, sent = task["id"], task["lease_token"], []
        for pattern in task["run"].get("outputs") or []:
            safe_rel(pattern.replace("*", "x"))
            for f in glob.glob(str(self.repo / pattern)):
                p = Path(f)
                if not p.is_file() or p.stat().st_size > MAX_UPLOAD:
                    continue
                rel = p.relative_to(self.repo).as_posix()
                self.api.call("PUT", f"/api/workers/tasks/{tid}/files?" + urllib.parse.urlencode({"token": token, "path": rel}),
                              raw=p.read_bytes(), timeout=1800)
                sent.append(rel)
        return sent

    def run_task(self, task):
        tid, token, run = task["id"], task["lease_token"], task.get("run") or {}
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
            if self.needs_sync() and len(self.running) == 1:  # no other task uses the code: safe to replace it
                self.sync_runtime()  # a new agent file waits for the next idle moment
            if not self.sync and os.environ.get("STUDIO_GIT_PULL", "1") == "1" and (self.repo / ".git").exists():
                subprocess.run(["git", "pull", "-q", "--ff-only"], cwd=self.repo, capture_output=True, timeout=300)
            args = self.substitute(run.get("argv") or [])
            self.fetch_workspace(task)
            self.fetch_inputs(task)
            env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1", CHANNEL=str(task.get("payload", {}).get("channel", "")),
                       PY=os.environ.get("STUDIO_PY", console_python()))
            secrets = set(run.get("secrets") or [])
            for k in list(env):  # pass through only the secrets this kind needs
                if any(k.endswith(s) for s in ("_KEY", "_TOKEN", "_SECRET")) and k not in secrets and not k.startswith("STUDIO_"):
                    env.pop(k)
            if self.sync:  # the runtime's Python is this venv: keep its Scripts/bin first on PATH
                env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
            kw = {"start_new_session": True} if os.name != "nt" else {"creationflags": 0x00000200 | 0x08000000}  # NEW_GROUP, NO_WINDOW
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
            sent = self.upload_outputs(task)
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
    def connect(self):
        """First heartbeat; waits for the controller (it may start after this PC) with backoff up to 60 s."""
        delay = 2
        while not self.stop_all.is_set():
            try:
                self.heartbeat(full=True)
                return
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    raise SystemExit("the controller refused this worker's token (revoked?). Install again with a new join token.")
                print(f"controller answered {e.code}; retrying in {delay}s", flush=True)
            except (urllib.error.URLError, OSError, ValueError) as e:
                print(f"controller not reachable ({e}); retrying in {delay}s", flush=True)
                self.note_failure()
            self.stop_all.wait(delay)
            delay = min(delay * 2, 60)

    def run(self, once=False):
        self.connect()
        if self.needs_sync():
            self.maybe_sync()
        threading.Thread(target=self.heartbeat_loop, daemon=True).start()
        print(f"worker {self.name} connected to {self.api.server}", flush=True)
        while not self.stop_all.is_set():
            got = False
            self.maybe_sync()
            if len(self.running) < self.max_tasks and not self.stop_all.is_set():
                try:
                    r = self.api.call("GET", "/api/workers/next")
                    if r.get("runtime"):
                        self.remote_runtime = r["runtime"]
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


# ---------------------------------------------------------------- installed-worker command line ----
def home(arg=None):
    return Path(arg or os.environ.get("STUDIO_WORKER_HOME") or Path.home() / ".studio-worker")


def _log_to(path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and p.stat().st_size > 5 * 2**20:
        os.replace(p, p.with_suffix(".old.log"))
    f = open(p, "a", buffering=1, encoding="utf-8", errors="replace")
    sys.stdout = sys.stderr = f
    print(f"--- {time.strftime('%Y-%m-%d %H:%M:%S')} agent {AGENT_VERSION} start", flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="studio_worker.py", description="Studio worker agent")
    ap.add_argument("--home", help="folder for state, keys, work files and log (default ~/.studio-worker)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("enroll", help="join the controller once with a join token")
    e.add_argument("--server", required=True)
    e.add_argument("--join", required=True)
    e.add_argument("--name")
    r = sub.add_parser("run", help="run until stopped")
    r.add_argument("--server", help="default: the server this worker enrolled at")
    r.add_argument("--max-tasks", type=int, default=int(os.environ.get("STUDIO_MAX_TASKS", "1")))
    r.add_argument("--ollama", default=os.environ.get("STUDIO_OLLAMA_URL"), help="local Ollama URL to offer for model work")
    r.add_argument("--advertise-ollama", default=os.environ.get("STUDIO_ADVERTISE_OLLAMA"), help="LAN URL of that Ollama")
    r.add_argument("--log", help="append output to this file (the installer uses <home>/worker.log)")
    r.add_argument("--once", action="store_true")
    sub.add_parser("status", help="show enrollment and runtime")
    a = ap.parse_args(argv)

    h = home(a.home)
    h.mkdir(parents=True, exist_ok=True)
    state_file, work = h / "state.json", h / "work"
    load_env_file(h / "worker.env")

    if a.cmd == "enroll":
        if state_file.exists():
            state_file.unlink()  # a new join token means a new identity
        w = Worker(a.server, state_file, a.name, a.join, repo=work, sync=True)
        print(f"enrolled as {w.name} at {a.server}")
        return
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    if a.cmd == "status":
        rt = {}
        try:
            rt = json.loads((work / ".studio-runtime.json").read_text())
        except (OSError, ValueError):
            pass
        print(json.dumps({"home": str(h), "enrolled": bool(state.get("token")), "name": state.get("name"), "server": state.get("server"),
                          "runtime": rt.get("version"), "agent": AGENT_VERSION, "caps": capabilities()["list"]}, indent=1))
        return
    if a.log:
        _log_to(a.log)
    server = a.server or state.get("server")
    if not server or not state.get("token"):
        raise SystemExit("not enrolled: run the installer again with a join token")
    Worker(server, state_file, max_tasks=a.max_tasks, ollama_url=a.ollama, advertise_ollama=a.advertise_ollama,
           repo=work, sync=True, self_update=True, pip=os.environ.get("STUDIO_PIP", "1") == "1").run(once=a.once)


if __name__ == "__main__":
    main()
