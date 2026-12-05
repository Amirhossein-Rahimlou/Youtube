"""Reach the controller from anywhere: a free Cloudflare quick tunnel plus a signed address notice for workers.

Worker PCs are in other places and other networks; the controller PC sits behind a home router (often with
carrier NAT), so no port can be opened. `cloudflared tunnel --url http://127.0.0.1:<port>` connects OUT from the
controller to Cloudflare and gives a public https address (https://<words>.trycloudflare.com). No account, no
domain, no router change. Workers already only connect out, so nothing else changes.

A quick-tunnel address changes when cloudflared restarts. So the controller publishes every new address (and again
every 6 hours) as a signed notice on a relay topic (default https://ntfy.sh, free, plain HTTP). The topic name and
the HMAC key are random, made once, kept in studio/data/rendezvous.json, and given to each worker over its
authenticated heartbeat. A worker that cannot reach the controller for 90 s reads the topic, checks the signature
and the time, and switches to the new address. A forged notice is ignored, so nobody can redirect a worker and
catch its token.

Everything on the controller then faces the internet: the dashboard needs the admin token (keep the generated
one, 32 random characters), the worker API needs worker tokens, /install/* holds no project data.

Enable: `python -m studio serve --tunnel`, or server.tunnel: cloudflare in Settings.
"""
import hashlib
import hmac
import json
import os
import platform
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
RELEASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"


def sign(key, url, ts):
    return hmac.new(key.encode(), f"{url}|{int(ts)}".encode(), hashlib.sha256).hexdigest()


def verify(key, notice):
    try:
        good = sign(key, notice["url"], notice["ts"])
        return hmac.compare_digest(good, str(notice.get("sig", ""))) and notice["url"].startswith("https://")
    except (KeyError, TypeError, ValueError):
        return False


def rendezvous(data_dir, relay="https://ntfy.sh"):
    """Topic and key, made once per controller."""
    p = Path(data_dir) / "rendezvous.json"
    if p.exists():
        return json.loads(p.read_text())
    r = {"relay": relay.rstrip("/"), "topic": "studio-" + secrets.token_hex(16), "key": secrets.token_urlsafe(32)}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(r))
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass
    return r


def publish(rv, url, timeout=20):
    ts = int(time.time())
    body = json.dumps({"url": url, "ts": ts, "sig": sign(rv["key"], url, ts)}).encode()
    req = urllib.request.Request(f"{rv['relay']}/{rv['topic']}", data=body, method="POST",
                                 headers={"Title": "studio controller address", "Cache": "yes"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        r.read()


def binary(bin_dir):
    """cloudflared on PATH, else downloaded once into bin_dir from Cloudflare's GitHub releases."""
    found = shutil.which("cloudflared")
    if found:
        return found
    arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"
    name = f"cloudflared-windows-{arch}.exe" if os.name == "nt" else f"cloudflared-linux-{arch}"
    dest = Path(bin_dir) / ("cloudflared.exe" if os.name == "nt" else "cloudflared")
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"downloading {name}", flush=True)
        tmp = dest.with_suffix(".part")
        with urllib.request.urlopen(RELEASE + name, timeout=300) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(tmp, dest)
        dest.chmod(dest.stat().st_mode | stat.S_IEXEC)
    return str(dest)


class Tunnel:
    """Runs cloudflared, keeps it running, knows the current public address and publishes it."""

    def __init__(self, port, data_dir, relay="https://ntfy.sh"):
        self.port, self.data_dir = port, Path(data_dir)
        self.rv = rendezvous(self.data_dir, relay)
        self.url, self.proc = None, None
        self.ready = threading.Event()
        self.stop = threading.Event()
        self.last_publish = 0

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="tunnel").start()
        threading.Thread(target=self._republish, daemon=True, name="tunnel-notice").start()
        return self

    def _publish(self):
        if not self.url:
            return
        try:
            publish(self.rv, self.url)
            self.last_publish = time.time()
        except OSError as e:
            print(f"tunnel: address notice not sent ({e}); workers that lost the old address wait for the next one", flush=True)

    def _republish(self):
        while not self.stop.wait(300):
            if self.url and time.time() - self.last_publish > 6 * 3600:
                self._publish()

    def _loop(self):
        delay = 5
        while not self.stop.is_set():
            try:
                exe = binary(self.data_dir / "bin")
                kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
                self.proc = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}"],
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", **kw)
                for line in self.proc.stdout:
                    m = URL_RE.search(line)
                    if m and m.group(0) != self.url:
                        self.url = m.group(0)
                        print(f"tunnel: workers anywhere use {self.url}", flush=True)
                        self.ready.set()
                        self._publish()
                        delay = 5
                self.proc.wait()
                print(f"tunnel: cloudflared stopped (code {self.proc.returncode}); restarting in {delay}s", flush=True)
            except OSError as e:
                print(f"tunnel: {e}; retrying in {delay}s", flush=True)
            self.stop.wait(delay)
            delay = min(delay * 2, 300)

    def close(self):
        self.stop.set()
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
