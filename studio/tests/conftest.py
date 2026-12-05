"""Test fixtures. The model servers here are small HTTP servers that speak the real Ollama and OpenAI wire
protocols, so the gateway code under test is the same code that talks to a real Ollama."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from studio.config import Settings  # noqa: E402
from studio.db import DB  # noqa: E402


class ModelServer:
    """answers: dict model -> list of response texts (consumed in order; last one repeats)."""

    def __init__(self):
        self.answers, self.models, self.calls = {}, [], []
        srv = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, obj, code=200):
                b = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path == "/api/tags":
                    return self._send({"models": [{"name": m} for m in srv.models]})
                if self.path == "/api/ps":
                    return self._send({"models": []})
                if self.path.endswith("/models"):
                    return self._send({"data": [{"id": m} for m in srv.models]})
                self._send({}, 404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                srv.calls.append((self.path, body))
                model = body.get("model")
                q = srv.answers.get(model)
                if not q:
                    return self._send({"error": "model not found"}, 404)
                if callable(q):
                    text = q(body)
                else:
                    text = q.pop(0) if len(q) > 1 else q[0]
                if self.path == "/api/generate":
                    return self._send({"response": text, "prompt_eval_count": 100, "eval_count": 50})
                if self.path.endswith("/chat/completions"):
                    return self._send({"choices": [{"message": {"content": text}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 500}})
                self._send({}, 404)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()


@pytest.fixture
def model_server():
    s = ModelServer()
    yield s
    s.close()


@pytest.fixture
def studio_env(tmp_path, model_server, monkeypatch):
    conf = yaml.safe_load((ROOT / "studio/config/studio.yaml").read_text())
    conf["server"]["db_path"] = str(tmp_path / "studio.db")
    conf["server"]["artifacts_dir"] = str(tmp_path / "artifacts")
    conf["server"]["backups_dir"] = str(tmp_path / "backups")
    conf["ai"]["providers"]["ollama"]["base_url"] = model_server.url
    conf["ai"]["providers"]["supervisor"]["base_url"] = model_server.url + "/v1"
    conf["ai"]["providers"]["supervisor"]["api_key_env"] = "TEST_CLOUD_KEY"
    p = tmp_path / "studio.yaml"
    p.write_text(yaml.safe_dump(conf))
    monkeypatch.setenv("STUDIO_CONFIG", str(p))
    db = DB(conf["server"]["db_path"])
    settings = Settings(db, p)
    yield db, settings, model_server
    db.close()
