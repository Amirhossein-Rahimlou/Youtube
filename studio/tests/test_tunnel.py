"""Workers anywhere: tunnel address notices on a relay topic (a local server that speaks ntfy's publish and poll
protocol), signature checks, and a worker that follows the controller to its new address."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from studio import tunnel
from studio.tests.test_e2e import server  # noqa: F401  (fixture)
from studio.workers.agent import Worker


@pytest.fixture
def relay():
    msgs = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            topic = self.path.strip("/")
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            msgs.setdefault(topic, []).append({"event": "message", "time": int(time.time()), "message": body})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

        def do_GET(self):
            topic = self.path.split("?")[0].strip("/").removesuffix("/json")
            out = "\n".join(json.dumps(m) for m in msgs.get(topic, [])).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", msgs
    srv.shutdown()


class FakeTunnel:
    def __init__(self, rv, url):
        self.rv, self.url = rv, url


def test_worker_follows_controller_to_new_address(server, relay, tmp_path):  # noqa: F811
    st, url, _ = server
    relay_url, msgs = relay
    rv = tunnel.rendezvous(tmp_path / "data", relay_url)
    assert tunnel.rendezvous(tmp_path / "data")["key"] == rv["key"]  # made once
    st.tunnel = FakeTunnel(rv, "https://old-words.trycloudflare.com")
    w = Worker(url, tmp_path / "w.json", "far-pc", st.registry.join_token(), repo=tmp_path / "work")
    assert w.state["rendezvous"]["topic"] == rv["topic"]  # given at enrollment

    # a forged notice (wrong key) and an old valid one are ignored
    ts = int(time.time()) + 5
    forged = {"url": "https://evil.example", "ts": ts, "sig": tunnel.sign("wrong-key", "https://evil.example", ts)}
    msgs.setdefault(rv["topic"], []).append({"message": json.dumps(forged)})
    old = {"url": "https://older.trycloudflare.com", "ts": 1, "sig": tunnel.sign(rv["key"], "https://older.trycloudflare.com", 1)}
    msgs[rv["topic"]].append({"message": json.dumps(old)})
    assert not w.discover()

    # the controller publishes its new address; the worker, cut off for 90 s, finds and saves it
    time.sleep(1.1)
    tunnel.publish(rv, "https://new-words.trycloudflare.com")
    w.fail_since = time.time() - 100
    w.note_failure()
    assert w.api.server == "https://new-words.trycloudflare.com"
    assert json.loads((tmp_path / "w.json").read_text())["server"] == "https://new-words.trycloudflare.com"


def test_installer_uses_tunnel_address(server, tmp_path):  # noqa: F811
    from studio.tests.test_e2e import ADMIN
    from studio.workers.agent import Api
    st, url, _ = server
    st.tunnel = FakeTunnel(tunnel.rendezvous(tmp_path / "d"), "https://abc-def.trycloudflare.com")
    r = Api(url, ADMIN).call("POST", "/api/workers/join-token", {})
    assert r["server"] == "https://abc-def.trycloudflare.com"
    assert r["install"]["windows_file"].startswith("https://abc-def.trycloudflare.com/install/worker.cmd?join=")


def test_url_pattern():
    line = "2026-12-05T12:00:00Z INF |  https://brave-lion-sky-tree.trycloudflare.com                    |"
    assert tunnel.URL_RE.search(line).group(0) == "https://brave-lion-sky-tree.trycloudflare.com"
    assert tunnel.verify("k", {"url": "https://a.trycloudflare.com", "ts": 5, "sig": tunnel.sign("k", "https://a.trycloudflare.com", 5)})
    assert not tunnel.verify("k", {"url": "http://a", "ts": 5, "sig": tunnel.sign("k", "http://a", 5)})
