"""HTTP server of the controller: worker API, dashboard API, dashboard page.

Run: python -m studio serve   (then open http://<controller>:8765 and log in with the admin token)
Admin token: STUDIO_ADMIN_TOKEN (environment or studio/.env). If unset, one is generated at first start and
saved to studio/data/admin_token (owner-only file permissions); the path is printed, the token never is.
"""
import fnmatch
import hashlib
import hmac
import os
import re
import secrets
import socket
import time
import uuid
from pathlib import Path

from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse

from studio import analytics, channels, scheduler
from studio.config import load_dotenv
from studio.db import unj
from studio.orchestrator import Studio, machine
from studio.tasks import kinds
from studio.tasks.queue import Conflict
from studio.workers import bundle
from studio.workers.registry import AuthError

HERE = Path(__file__).parent
INSTALL = HERE.parent / "workers" / "install"
AGENT = HERE.parent / "workers" / "agent.py"
REPO_READ = ("videos/", "research/", "channels/")
MANUAL_KINDS = {"research.topic", "research.competitors", "learn.channel", "voice.generate", "assets.scout", "render.video", "render.3d",
                "gates.final", "worker.selftest", "maint.backup", "maint.cleanup", "analytics.ingest", "ai.storyboard"}


def admin_token(root):
    load_dotenv()
    tok = os.environ.get("STUDIO_ADMIN_TOKEN", "").strip()
    if tok:
        return tok
    p = root / "studio/data/admin_token"
    if p.exists():
        return p.read_text().strip()
    p.parent.mkdir(parents=True, exist_ok=True)
    tok = secrets.token_urlsafe(24)
    p.write_text(tok)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    print(f"admin token created in {p} (keep it private)", flush=True)
    return tok


def lan_ips():
    """This PC's IPv4 addresses, home-network ones first (192.168.x, then 10.x, then 172.16-31.x). A VPN adapter
    can own the default route, so the route's address is only one candidate. No packet is sent."""
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        found += [a[4][0] for a in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
    except OSError:
        pass

    def rank(ip):
        o = [int(x) for x in ip.split(".")]
        if o[0] == 192 and o[1] == 168:
            return 0
        if o[0] == 10:
            return 1
        if o[0] == 172 and 16 <= o[1] <= 31:
            return 2
        return 3

    ips = [ip for ip in dict.fromkeys(found) if not ip.startswith(("127.", "169.254.", "0."))]
    return sorted(ips, key=rank) or ["127.0.0.1"]


def lan_ip():
    return lan_ips()[0]


def public_url(settings, request, tunnel=None):
    """The controller URL a worker PC uses: the tunnel address when a tunnel runs (workers anywhere), else
    server.public_url when set, else the address the browser used, with localhost replaced by a LAN address."""
    if tunnel is not None and tunnel.url:
        return tunnel.url
    url = str(os.environ.get("STUDIO_PUBLIC_URL") or settings.get("server.public_url", "") or "").strip().rstrip("/")
    if url:
        return url
    host, port = request.url.hostname or "127.0.0.1", request.url.port
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        host = lan_ip()
    return f"{request.url.scheme}://{host}" + (f":{port}" if port else "")


def create_app(studio=None, start_loop=True):
    st = studio or Studio()
    app = FastAPI(title="Studio controller", docs_url=None, redoc_url=None)
    app.state.st = st
    ADMIN = admin_token(st.root)
    art_dir = st.settings.path_setting("server.artifacts_dir")
    runtime = bundle.Runtime(st.root)

    def rendezvous_info():
        """Where a worker finds the controller's new address after a tunnel restart (only with a tunnel)."""
        t = getattr(st, "tunnel", None)
        return dict(t.rv) if t is not None else None

    if start_loop:
        @app.on_event("startup")
        def _start():
            st.start()

        @app.on_event("shutdown")
        def _stop():
            st.stop()

    # ---------- auth ----------
    def admin(request: Request):
        tok = request.cookies.get("studio_admin") or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not tok or not hmac.compare_digest(tok, ADMIN):
            raise HTTPException(401, "admin login required")
        return True

    def worker(request: Request):
        try:
            tok = request.headers.get("Authorization", "").removeprefix("Bearer ").strip() or request.headers.get("X-Worker-Token", "").strip()
            return st.registry.auth(tok)
        except AuthError as e:
            raise HTTPException(401, str(e))

    failed_logins = {}  # client address -> recent failure times (the dashboard may face the internet)

    @app.post("/api/login")
    def login(request: Request, response: Response, body: dict = Body(...)):
        ip = request.client.host if request.client else "?"
        if ip in ("127.0.0.1", "::1"):  # behind the local HTTPS proxy: the real client is in the proxy header
            ip = request.headers.get("X-Forwarded-For", "").split(",")[-1].strip() or ip
        now = time.time()
        recent = [t for t in failed_logins.get(ip, []) if now - t < 600]
        if len(recent) >= 5:
            raise HTTPException(429, "too many wrong tokens; wait 10 minutes")
        if not hmac.compare_digest(str(body.get("token", "")), ADMIN):
            failed_logins[ip] = recent + [now]
            raise HTTPException(401, "wrong token")
        failed_logins.pop(ip, None)
        response.set_cookie("studio_admin", ADMIN, httponly=True, samesite="strict", max_age=30 * 86400)
        return {"ok": True}

    @app.post("/api/logout")
    def logout(response: Response):
        response.delete_cookie("studio_admin")
        return {"ok": True}

    @app.get("/", response_class=HTMLResponse)
    def page():
        return (HERE / "dashboard.html").read_text(encoding="utf-8")

    @app.get("/api/health")
    def health():
        return {"ok": True, "time": time.time()}

    # ---------- worker API ----------
    @app.post("/api/workers/enroll")
    def enroll(body: dict = Body(...)):
        try:
            wid, tok, name = st.registry.enroll(body.get("join_token", ""), str(body.get("name", "worker")), body.get("os"), body.get("hw"), body.get("caps"))
        except AuthError as e:
            raise HTTPException(401, str(e))
        return {"worker_id": wid, "token": tok, "name": name, "rendezvous": rendezvous_info()}

    @app.post("/api/workers/heartbeat")
    def heartbeat(body: dict = Body(...), wid=Depends(worker)):
        st.registry.heartbeat(wid, body.get("hw"), body.get("caps"), body.get("metrics"), body.get("os"), body.get("max_tasks"))
        return {"stop": st.queue.renew(wid, list(body.get("running") or [])), "runtime": runtime.version(),
                "rendezvous": rendezvous_info()}

    @app.get("/api/workers/next")
    def next_task(wid=Depends(worker)):
        st.queue.promote()
        from studio.allocation import dispatch
        dispatch(st.db, st.queue)
        t = st.db.one("SELECT id FROM tasks WHERE worker_id=? AND status='assigned' ORDER BY priority DESC, updated_at LIMIT 1", (wid,))
        if not t:
            return {"task": None, "runtime": runtime.version()}
        full = st.queue.get(t["id"])
        task = {k: full[k] for k in ("id", "kind", "payload", "timeout_s", "lease_token", "attempts", "channel", "content_id")}
        try:
            task["run"] = kinds.run_spec(full["kind"], full["payload"])
        except (KeyError, ValueError) as e:  # a bad payload fails the task here, not on the worker
            st.queue.fail(full["id"], wid, full["lease_token"], f"bad task: {e}", False)
            return {"task": None, "runtime": runtime.version()}
        return {"task": task, "runtime": runtime.version()}

    @app.get("/api/workers/runtime")
    def w_runtime(wid=Depends(worker)):
        version, data = runtime.get()
        return Response(data, media_type="application/gzip", headers={"X-Runtime-Version": version})

    @app.get("/api/workers/tasks/{tid}/workspace")
    def w_workspace(tid: str, token: str, wid=Depends(worker)):
        t = held(tid, wid, token)
        dirs = kinds.run_spec(t["kind"], st.queue.get(tid)["payload"])["workspace"]
        return Response(bundle.workspace_tar(st.root, dirs), media_type="application/gzip")

    def held(tid, wid, token):
        t = st.db.one("SELECT worker_id, lease_token, status, kind FROM tasks WHERE id=?", (tid,))
        if not t or t["worker_id"] != wid or t["lease_token"] != token or t["status"] not in ("assigned", "running"):
            raise HTTPException(409, "task not held by this worker")
        return t

    @app.post("/api/workers/tasks/{tid}/start")
    def t_start(tid: str, body: dict = Body(...), wid=Depends(worker)):
        try:
            st.queue.start(tid, wid, body.get("token"))
        except Conflict as e:
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.post("/api/workers/tasks/{tid}/log")
    def t_log(tid: str, body: dict = Body(...), wid=Depends(worker)):
        held(tid, wid, body.get("token"))
        st.queue.log(tid, [str(x) for x in (body.get("lines") or [])][:500])
        return {"ok": True}

    @app.post("/api/workers/tasks/{tid}/complete")
    def t_complete(tid: str, body: dict = Body(...), wid=Depends(worker)):
        try:
            res = st.queue.complete(tid, wid, body.get("token"), body.get("result"))
        except Conflict as e:
            raise HTTPException(409, str(e))
        st.after_task(st.queue.get(tid))
        return {"status": res}

    @app.post("/api/workers/tasks/{tid}/fail")
    def t_fail(tid: str, body: dict = Body(...), wid=Depends(worker)):
        try:
            res = st.queue.fail(tid, wid, body.get("token"), str(body.get("error", "failed")), bool(body.get("retryable", True)))
        except Conflict as e:
            raise HTTPException(409, str(e))
        if res == "failed":
            st.block(st.queue.get(tid), f"task {tid[:8]} failed: {str(body.get('error'))[:300]}")
        return {"status": res}

    @app.put("/api/workers/tasks/{tid}/files")
    async def t_file(tid: str, request: Request, token: str, path: str, wid=Depends(worker)):
        t = held(tid, wid, token)
        try:
            rel = kinds.safe_rel(path)
        except ValueError as e:
            raise HTTPException(400, str(e))
        full = st.queue.get(tid)
        spec = kinds.get(t["kind"])
        allowed = spec.outputs(full["payload"]) if spec.outputs else []
        if not any(fnmatch.fnmatch(rel, p) for p in allowed):
            raise HTTPException(403, f"{rel} is not an output of {t['kind']}")
        data = await request.body()
        if len(data) > 200 * 2**20:
            raise HTTPException(413, "file too large")
        aid = str(uuid.uuid4())
        dest = art_dir / tid / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        repo_path = st.root / rel
        repo_path.parent.mkdir(parents=True, exist_ok=True)
        repo_path.write_bytes(data)
        st.db.execute("INSERT INTO artifacts(id, task_id, name, path, sha256, size, created_at) VALUES(?,?,?,?,?,?,?)",
                      (aid, tid, rel, str(dest), hashlib.sha256(data).hexdigest(), len(data), time.time()))
        return {"id": aid}

    @app.get("/api/workers/files")
    def w_file(path: str, wid=Depends(worker)):
        try:
            rel = kinds.safe_rel(path)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not rel.startswith(REPO_READ):
            raise HTTPException(403, "only videos/, research/ and channels/ files")
        p = st.root / rel
        if not p.is_file():
            raise HTTPException(404, "not found")
        return FileResponse(p, media_type="application/octet-stream")

    # ---------- dashboard API ----------
    A = Depends(admin)

    @app.get("/api/overview")
    def overview(_=A):
        o = st.overview()
        o["resources"] = [{"name": w["name"], "status": w["status"], **unj(w["metrics"], {})} for w in st.db.query("SELECT name, status, metrics FROM workers")]
        o["events"] = st.db.query("SELECT * FROM system_events ORDER BY id DESC LIMIT 30")
        o["schedule"] = getattr(st, "_last_schedule", None)
        return o

    @app.get("/api/channels")
    def list_channels(_=A):
        channels.sync(st.db, st.root)
        out = []
        for p in channels.active(st.db) + [unj(r["profile"]) for r in st.db.query("SELECT profile FROM channels WHERE active=0")]:
            cid = p["id"]
            out.append({"id": cid, "name": p["name"], "niche": p["niche"], "language": p["language"], "active": p["studio"]["active"],
                        "studio": p["studio"], "history": {k: len(v) for k, v in p["history"].items()},
                        "content": {r["status"]: r["n"] for r in st.db.query("SELECT status, COUNT(*) n FROM content WHERE channel=? GROUP BY status", (cid,))},
                        "topics": st.db.scalar("SELECT COUNT(*) FROM topics WHERE channel=? AND status='candidate'", (cid,)),
                        "next_slots": st.db.query("SELECT slot_date, format, state, reason FROM plan_slots WHERE channel=? AND slot_date >= date('now') ORDER BY slot_date LIMIT 7", (cid,))})
        return out

    @app.get("/api/channels/{cid}")
    def channel(cid: str, _=A):
        try:
            p = channels.get(st.db, cid)
        except KeyError:
            raise HTTPException(404, "no such channel")
        return {"profile": p, "topics": st.db.query("SELECT id, slug, title, angle, format, score, status FROM topics WHERE channel=? ORDER BY score DESC LIMIT 50", (cid,)),
                "content": st.db.query("SELECT * FROM content WHERE channel=? ORDER BY id DESC LIMIT 50", (cid,)),
                "slots": st.db.query("SELECT * FROM plan_slots WHERE channel=? ORDER BY slot_date DESC LIMIT 30", (cid,)),
                "performance": analytics.report(st.db, cid)}

    @app.post("/api/channels/{cid}/studio")
    def channel_set(cid: str, body: dict = Body(...), _=A):
        try:
            channels.set_studio(cid, body["key"], body["value"], st.root)
        except (ValueError, KeyError, FileNotFoundError) as e:
            raise HTTPException(400, str(e))
        channels.sync(st.db, st.root)
        return channels.get(st.db, cid)["studio"]

    @app.get("/api/workers")
    def workers(_=A):
        rows = st.db.query("SELECT id, name, os, hw, caps, metrics, status, enabled, max_tasks, last_seen, enrolled_at FROM workers ORDER BY name")
        from studio.allocation import power, worker_class
        for w in rows:
            w["hw"], w["caps"], w["metrics"] = unj(w["hw"], {}), unj(w["caps"], {}), unj(w["metrics"], {})
            w["class"], w["power"] = worker_class(w["hw"]), round(power(w["hw"]), 1)
            w["running"] = st.db.query("SELECT id, kind, channel, status, started_at FROM tasks WHERE worker_id=? AND status IN ('assigned','running')", (w["id"],))
            w["free_slots"] = max(0, w["max_tasks"] - len(w["running"])) if w["status"] == "online" else 0
        return rows

    @app.post("/api/workers/join-token")
    def join(request: Request, body: dict = Body(default={}), _=A):
        name = re.sub(r"[^A-Za-z0-9_-]", "", str((body or {}).get("name") or ""))[:40]
        tok, url = st.registry.join_token(), public_url(st.settings, request, getattr(st, 'tunnel', None))
        q = f"join={tok}" + (f"&name={name}" if name else "")
        n = f" --name {name}" if name else ""
        port = request.url.port
        others = [f"{request.url.scheme}://{ip}" + (f":{port}" if port else "") for ip in lan_ips()]
        return {"token": tok, "expires_hours": 24, "server": url, "other_addresses": [u for u in others if u != url],
                "install": {
                    "windows_file": f"{url}/install/worker.cmd?{q}",
                    "windows_powershell": f"& ([scriptblock]::Create((irm {url}/install/worker.ps1))) -Server {url} -Join {tok}"
                                          + (f" -Name {name}" if name else ""),
                    "linux": f"curl -fsSL {url}/install/worker.sh | sh -s -- --server {url} --join {tok}{n}"}}

    # ---------- installer (no login: these files hold no project data; enrollment needs a join token) ----------
    @app.get("/install/agent.py")
    def i_agent():
        return FileResponse(AGENT, media_type="text/x-python", filename="studio_worker.py")

    @app.get("/install/worker.ps1")
    def i_ps1():
        return PlainTextResponse((INSTALL / "worker.ps1").read_text(encoding="utf-8"))

    @app.get("/install/worker.sh")
    def i_sh():
        return PlainTextResponse((INSTALL / "worker.sh").read_text(encoding="utf-8"))

    @app.get("/install/worker.cmd")
    def i_cmd(request: Request, join: str, name: str = ""):
        if not re.fullmatch(r"join_[A-Za-z0-9_-]{10,80}", join) or not re.fullmatch(r"[A-Za-z0-9_-]{0,40}", name):
            raise HTTPException(400, "bad join token or name")
        url = public_url(st.settings, request, getattr(st, 'tunnel', None))
        text = (INSTALL / "worker.cmd").read_text(encoding="utf-8").replace("__SERVER__", url).replace("__JOIN__", join).replace("__NAME__", name)
        return Response(text.replace("\r\n", "\n").replace("\n", "\r\n"), media_type="application/octet-stream",
                        headers={"Content-Disposition": 'attachment; filename="install-studio-worker.cmd"'})

    @app.post("/api/workers/{wid}")
    def worker_set(wid: str, body: dict = Body(...), _=A):
        if "enabled" in body:
            st.registry.set_enabled(wid, bool(body["enabled"]))
        if "max_tasks" in body:
            st.registry.set_max_tasks(wid, body["max_tasks"])
        return {"ok": True}

    @app.post("/api/workers/{wid}/revoke")
    def worker_revoke(wid: str, _=A):
        st.registry.revoke(wid)
        return {"ok": True}

    @app.get("/api/tasks")
    def tasks(status: str = "", kind: str = "", channel: str = "", limit: int = 100, _=A):
        q, a = "SELECT id, kind, channel, content_id, status, priority, attempts, max_attempts, worker_id, created_at, updated_at, started_at, finished_at, error FROM tasks WHERE 1=1", []
        for col, v in (("status", status), ("kind", kind), ("channel", channel)):
            if v:
                q += f" AND {col}=?"
                a.append(v)
        rows = st.db.query(q + " ORDER BY updated_at DESC LIMIT ?", (*a, min(limit, 500)))
        names = {w["id"]: w["name"] for w in st.db.query("SELECT id, name FROM workers")}
        for r in rows:
            r["worker"] = names.get(r["worker_id"], r["worker_id"])
        return {"tasks": rows, "counts": st.queue.counts()}

    @app.get("/api/tasks/{tid}")
    def task(tid: str, _=A):
        t = st.queue.get(tid)
        if not t:
            raise HTTPException(404, "no such task")
        t.pop("lease_token", None)
        t["events"] = st.db.query("SELECT ts, status, worker_id, message FROM task_events WHERE task_id=? ORDER BY id", (tid,))
        t["log"] = [r["line"] for r in st.db.query("SELECT line FROM (SELECT id, line FROM task_logs WHERE task_id=? ORDER BY id DESC LIMIT 400) ORDER BY id", (tid,))]
        t["artifacts"] = st.db.query("SELECT name, size, sha256 FROM artifacts WHERE task_id=?", (tid,))
        t["ai_calls"] = st.db.query("SELECT capability, model, route, ok, cache_hit, latency_ms, error FROM ai_calls WHERE task_id=? ORDER BY id", (tid,))
        return t

    @app.post("/api/tasks/{tid}/cancel")
    def cancel(tid: str, _=A):
        try:
            return {"status": st.queue.cancel(tid)}
        except KeyError:
            raise HTTPException(404, "no such task")

    @app.post("/api/tasks/{tid}/retry")
    def retry(tid: str, _=A):
        try:
            st.queue.retry(tid)
        except Conflict as e:
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.post("/api/tasks")
    def create_task(body: dict = Body(...), _=A):
        if body.get("kind") not in MANUAL_KINDS:
            raise HTTPException(400, f"kind must be one of {sorted(MANUAL_KINDS)}")
        try:
            tid = st.queue.create(body["kind"], body.get("payload") or {}, channel=body.get("channel"), priority=int(body.get("priority", 50)))
        except (ValueError, KeyError) as e:
            raise HTTPException(400, f"bad payload: {e}")
        return {"id": tid}

    @app.get("/api/ai")
    def ai(_=A):
        return st.ai_status()

    @app.post("/api/ai/model")
    def ai_model(body: dict = Body(...), _=A):
        tier = body.get("tier")
        if tier not in (st.settings.get("ai.models") or {}):
            raise HTTPException(400, "unknown tier")
        for k in ("provider", "model", "power", "ctx", "think", "vram_gb"):
            if k in body:
                st.settings.set(f"ai.models.{tier}.{k}", body[k])
        return st.settings.get(f"ai.models.{tier}")

    @app.get("/api/calendar")
    def calendar(days: int = 14, _=A):
        slots = st.db.query("SELECT s.*, c.stage, c.status AS content_status, c.slug, c.video_dir FROM plan_slots s LEFT JOIN content c ON c.id=s.content_id "
                            "WHERE s.slot_date >= date('now', '-3 day') AND s.slot_date <= date('now', ?) ORDER BY s.slot_date, s.channel", (f"+{int(days)} day",))
        content = st.db.query("SELECT id, channel, slug, format, stage, status, slot_date, video_dir, fix_attempts, note, updated_at FROM content "
                              "WHERE status NOT IN ('done','cancelled') ORDER BY slot_date")
        approvals = st.db.query("SELECT a.*, c.channel, c.slug, c.format, c.video_dir, c.stage FROM approvals a JOIN content c ON c.id=a.content_id "
                                "WHERE a.decided_at IS NULL ORDER BY a.requested_at")
        return {"slots": slots, "content": content, "approvals": approvals}

    @app.get("/api/content/{cid}")
    def content(cid: int, _=A):
        c = st.db.one("SELECT * FROM content WHERE id=?", (cid,))
        if not c:
            raise HTTPException(404, "no such content")
        c["qa"] = unj(c["qa"])
        c["tasks"] = st.db.query("SELECT id, kind, status, attempts, updated_at, error FROM tasks WHERE content_id=? ORDER BY created_at", (cid,))
        c["approvals"] = st.db.query("SELECT * FROM approvals WHERE content_id=? ORDER BY id", (cid,))
        c["stages"] = list(machine(c["format"]).keys())
        d = st.root / c["video_dir"]
        c["files"] = sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and "build/scout" not in p.as_posix())[:200] if d.exists() else []
        return c

    @app.get("/api/content/{cid}/file")
    def content_file(cid: int, path: str, _=A):
        c = st.db.one("SELECT video_dir FROM content WHERE id=?", (cid,))
        if not c:
            raise HTTPException(404)
        try:
            rel = kinds.safe_rel(path)
        except ValueError as e:
            raise HTTPException(400, str(e))
        p = st.root / c["video_dir"] / rel
        if not p.is_file() or p.suffix.lower() not in (".md", ".json", ".txt", ".srt"):
            raise HTTPException(404, "only text files are shown here")
        return Response(p.read_text(encoding="utf-8", errors="replace"), media_type="text/plain; charset=utf-8")

    @app.post("/api/approvals/{aid}")
    def approve(aid: int, body: dict = Body(...), _=A):
        if body.get("decision") not in ("approve", "revise", "reject"):
            raise HTTPException(400, "decision: approve | revise | reject")
        try:
            st.approve(aid, body["decision"], str(body.get("note", ""))[:2000])
        except ValueError as e:
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.post("/api/content/{cid}/resume")
    def resume(cid: int, _=A):
        st.resume(cid)
        return {"ok": True}

    @app.post("/api/content/{cid}/cancel")
    def cancel_content(cid: int, _=A):
        st.db.execute("UPDATE content SET status='cancelled', note='cancelled by the owner', updated_at=? WHERE id=?", (time.time(), cid))
        for t in st.db.query("SELECT id FROM tasks WHERE content_id=? AND status IN ('pending','queued','assigned','running','retrying')", (cid,)):
            st.queue.cancel(t["id"])
        st.db.execute("UPDATE plan_slots SET content_id=NULL, state='open', reason='content cancelled' WHERE content_id=?", (cid,))
        return {"ok": True}

    @app.get("/api/settings")
    def settings_get(_=A):
        return {"effective": st.settings.data, "overrides": {r["key"]: unj(r["value"]) for r in st.db.query("SELECT key, value FROM settings")}}

    @app.post("/api/settings")
    def settings_set(body: dict = Body(...), _=A):
        key = str(body.get("key", ""))
        if not key or key.split(".")[0] not in ("ai", "scheduler", "workers", "qa", "publishing"):
            raise HTTPException(400, "key must start with ai., scheduler., workers., qa. or publishing.")
        if key == "ai.mode" and body.get("value") not in ("fully_offline", "offline_first", "hybrid", "cloud_fallback_disabled"):
            raise HTTPException(400, "unknown AI mode")
        try:
            st.settings.set(key, body.get("value"))
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"key": key, "value": st.settings.get(key)}

    @app.delete("/api/settings/{key}")
    def settings_reset(key: str, _=A):
        st.settings.reset(key)
        return {"key": key, "value": st.settings.get(key)}

    @app.post("/api/scheduler/tick")
    def sched(_=A):
        return scheduler.tick(st)

    @app.post("/api/backup")
    def backup(_=A):
        return {"file": str(st.db.backup(st.settings.path_setting("server.backups_dir"), int(st.settings.get("server.backup_keep", 14))))}

    return app
