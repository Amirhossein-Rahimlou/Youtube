"""Model providers. Each one turns (model, system, prompt, schema) into text. Nothing else in the studio
talks to a model server directly, so a new runtime (vLLM, llama.cpp, a newer Ollama) is one class here.

- OllamaProvider: local Ollama (/api/generate, /api/tags, /api/ps).
- OpenAIProvider: any OpenAI-compatible endpoint. Local (llama.cpp server, LM Studio, vLLM) or cloud
  (OpenAI/ChatGPT API, used by the External AI Supervisor).
"""
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Completion:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0


class ProviderError(Exception):
    pass


def _post(url, body, headers=None, timeout=600):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ProviderError(f"HTTP {e.code}: {e.read()[:300].decode(errors='replace')}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
        raise ProviderError(f"unreachable: {e}") from None


def _get(url, headers=None, timeout=10):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ProviderError(f"HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
        raise ProviderError(f"unreachable: {e}") from None


class OllamaProvider:
    kind = "ollama"

    def __init__(self, name, base_url="http://127.0.0.1:11434", timeout_s=600, local=True, **_):
        self.name, self.base, self.timeout, self.local = name, base_url.rstrip("/"), timeout_s, local

    def complete(self, model, prompt, system=None, schema=None, temperature=0.2, ctx=8192, think=False, max_tokens=None):
        body = {"model": model, "prompt": prompt, "stream": False, "keep_alive": "10m",
                "options": {"temperature": temperature, "num_ctx": ctx}}
        if max_tokens:
            body["options"]["num_predict"] = max_tokens
        if system:
            body["system"] = system
        if schema is not None:
            body["format"] = schema
        # Qwen3.5 in some Ollama versions ignores `format` when thinking is off; the gateway validates anyway.
        body["think"] = bool(think)
        t = time.time()
        r = _post(f"{self.base}/api/generate", body, timeout=self.timeout)
        return Completion(r.get("response", ""), r.get("prompt_eval_count", 0), r.get("eval_count", 0), int((time.time() - t) * 1000))

    def models(self):
        return [m["name"] for m in _get(f"{self.base}/api/tags").get("models", [])]

    def loaded(self):
        try:
            return [{"name": m["name"], "vram_gb": round(m.get("size_vram", 0) / 1e9, 2)} for m in _get(f"{self.base}/api/ps").get("models", [])]
        except ProviderError:
            return []

    def unload(self, model):
        try:
            _post(f"{self.base}/api/generate", {"model": model, "keep_alive": 0}, timeout=30)
        except ProviderError:
            pass

    def health(self):
        try:
            return {"ok": True, "models": self.models(), "loaded": self.loaded()}
        except ProviderError as e:
            return {"ok": False, "error": str(e)}


class OpenAIProvider:
    kind = "openai"

    def __init__(self, name, base_url, api_key_env=None, timeout_s=300, local=False, price_in_per_m=0.0,
                 price_out_per_m=0.0, **_):
        import os
        self.name, self.base, self.timeout, self.local = name, base_url.rstrip("/"), timeout_s, local
        self.api_key_env = api_key_env
        self.price_in, self.price_out = float(price_in_per_m), float(price_out_per_m)
        self._env = os.environ

    @property
    def key(self):
        return (self._env.get(self.api_key_env) or "").strip() if self.api_key_env else ""

    def configured(self):
        return self.local or bool(self.key)

    def _headers(self):
        return {"Authorization": f"Bearer {self.key}"} if self.key else {}

    def complete(self, model, prompt, system=None, schema=None, temperature=0.2, ctx=None, think=False, max_tokens=None):
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        body = {"model": model, "messages": msgs, "temperature": temperature}
        if max_tokens:
            body["max_tokens"] = max_tokens
        if schema is not None:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "schema": schema}}
        t = time.time()
        r = _post(f"{self.base}/chat/completions", body, self._headers(), timeout=self.timeout)
        u = r.get("usage", {})
        return Completion(r["choices"][0]["message"]["content"] or "", u.get("prompt_tokens", 0), u.get("completion_tokens", 0),
                          int((time.time() - t) * 1000))

    def models(self):
        return [m["id"] for m in _get(f"{self.base}/models", self._headers()).get("data", [])]

    def loaded(self):
        return []

    def unload(self, model):
        pass

    def estimate_cost(self, tokens_in, tokens_out):
        return round(tokens_in / 1e6 * self.price_in + tokens_out / 1e6 * self.price_out, 6)

    def health(self):
        if not self.configured():
            return {"ok": False, "error": f"no key in {self.api_key_env}"}
        if not self.local:
            return {"ok": True, "note": "cloud endpoint not probed (probing is free but needs network)"}
        try:
            return {"ok": True, "models": self.models()}
        except ProviderError as e:
            return {"ok": False, "error": str(e)}


KINDS = {"ollama": OllamaProvider, "openai": OpenAIProvider}


def build(name, conf):
    kind = conf.get("kind", "ollama")
    if kind not in KINDS:
        raise ValueError(f"unknown provider kind {kind}")
    return KINDS[kind](name, **{k: v for k, v in conf.items() if k != "kind"})
