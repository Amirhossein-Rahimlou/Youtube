"""Controller side of the shared-hosting relay (studio/relay/relay.php).

The owner has ordinary web hosting (PHP, a file manager), not a server: it cannot run the controller, and the
controller must stay on the owner's PC next to the local models. The relay file on the host is the meeting point.
Workers and browsers send their requests to the relay address; this module long-polls the relay with the relay
key, runs each request against the local controller server (http://127.0.0.1:<port>), and posts the answer back
in 4 MB chunks. Everything connects OUT: no router change, no tunnel, and the address never changes.

Setup: `python -m studio relay-setup --url https://studio.example.com` writes relay.php (with a new random key)
and .htaccess into studio/data/relay/ and remembers the address and key in studio/data/relay.json. Upload the two
files into an empty folder or subdomain, then `python -m studio serve` uses the relay by itself.
"""
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
CHUNK = 4 * 2**20
PASS_HEADERS = ("Authorization", "X-Worker-Token", "Content-Type", "Cookie", "Accept", "X-Forwarded-For")


def setup(data_dir, url):
    """Writes relay.php and .htaccess with a new key; returns the folder with the two files to upload."""
    data_dir = Path(data_dir)
    key = secrets.token_urlsafe(32)
    out = data_dir / "relay"
    out.mkdir(parents=True, exist_ok=True)
    (out / "relay.php").write_text((HERE / "relay" / "relay.php").read_text(encoding="utf-8").replace("__RELAY_KEY__", key),
                                   encoding="utf-8")
    (out / ".htaccess").write_text((HERE / "relay" / "htaccess").read_text(encoding="utf-8"), encoding="utf-8")
    cfg = data_dir / "relay.json"
    cfg.write_text(json.dumps({"url": url.rstrip("/"), "key": key}))
    try:
        cfg.chmod(0o600)
    except OSError:
        pass
    return out


def load(data_dir):
    p = Path(data_dir) / "relay.json"
    return json.loads(p.read_text()) if p.exists() else None


class Relay:
    def __init__(self, url, key, local_port, threads=4):
        self.url, self.key, self.local = url.rstrip("/"), key, f"http://127.0.0.1:{local_port}"
        self.threads = threads
        self.stop = threading.Event()
        self.connected = threading.Event()
        self.handled = 0

    def _relay(self, op, data=None, headers=None, timeout=60, method=None):
        h = {"X-Relay-Key": self.key, "User-Agent": "studio-relay/1"}
        h.update(headers or {})
        req = urllib.request.Request(f"{self.url}/__relay/{op}", data=data, headers=h, method=method or ("POST" if data is not None else "GET"))
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

    def ping(self):
        return json.loads(self._relay("ping", timeout=20))

    def start(self):
        for i in range(self.threads):
            threading.Thread(target=self._loop, daemon=True, name=f"relay-{i}").start()
        return self

    def _loop(self):
        delay = 2
        while not self.stop.is_set():
            try:
                if not self.connected.is_set():
                    self.ping()
                    if not self.connected.is_set():
                        self.connected.set()
                        print(f"relay: connected to {self.url}", flush=True)
                r = json.loads(self._relay("poll", timeout=45))
                delay = 2
                if r.get("request"):
                    self.handle(r["request"])
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    print("relay: the relay refused the key (upload the relay.php made by relay-setup again)", flush=True)
                else:
                    print(f"relay: HTTP {e.code}; retrying in {delay}s", flush=True)
                self.stop.wait(delay)
                delay = min(delay * 2, 60)
            except (urllib.error.URLError, OSError, ValueError) as e:
                print(f"relay: not reachable ({e}); retrying in {delay}s", flush=True)
                self.stop.wait(delay)
                delay = min(delay * 2, 60)

    def handle(self, req):
        rid = req["id"]
        body = self._relay("body?id=" + rid, timeout=600) if req.get("size") else None
        path = req.get("path") or "/"
        if not path.startswith("/"):
            path = "/" + path
        url = self.local + path + (("?" + req["query"]) if req.get("query") else "")
        headers = {k: v for k, v in (req.get("headers") or {}).items() if k in PASS_HEADERS}
        local = urllib.request.Request(url, data=body if req["method"] not in ("GET", "HEAD") else None,
                                       headers=headers, method=req["method"])
        try:
            with urllib.request.urlopen(local, timeout=600) as r:
                status, rh, data = r.status, r.getheaders(), r.read()
        except urllib.error.HTTPError as e:
            status, rh, data = e.code, e.headers.items(), e.read()
        except (urllib.error.URLError, OSError) as e:
            status, rh, data = 502, [("Content-Type", "application/json")], json.dumps({"detail": f"controller: {e}"}).encode()
        meta = json.dumps({"status": status, "headers": [[k, v] for k, v in rh]})
        n, pos = 0, 0
        while True:
            chunk = data[pos:pos + CHUNK]
            pos += len(chunk)
            last = pos >= len(data)
            q = urllib.parse.urlencode({"id": rid, "n": n, **({"last": 1} if last else {})})
            for attempt in range(4):
                try:
                    self._relay("respond?" + q, data=chunk, headers={"X-Relay-Meta": meta} if n == 0 else {}, timeout=300)
                    break
                except (urllib.error.URLError, OSError):
                    if attempt == 3:
                        raise
                    time.sleep(2 * (attempt + 1))
            n += 1
            if last:
                break
        self.handled += 1
