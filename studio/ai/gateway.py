"""Model Gateway: the only way the studio calls a model.

run(capability, prompt) does, in order:
  1. Delegation decides the route (studio/ai/delegation.py).
  2. Cache: an identical request that succeeded before is answered from the database, no model call.
  3. Local tiers in order, on any Ollama/OpenAI-compatible endpoint that has the model (the controller's own,
     or a worker's that reported it in its heartbeat). One generation per endpoint at a time (VRAM).
     Every answer is parsed, coerced and validated against the capability schema, then the agent's own check.
     A failed answer gets `max_repairs` re-asks with the exact validation errors, then the next tier.
  4. Cloud (External AI Supervisor) only if the route allows it, the mode allows it and the budget allows it.
     Ledger first, call second.
  5. Otherwise LocalAIFailed (or NeedsOwner when the cloud was the answer but is not allowed): the task stops
     with the reason, nothing is hidden.
"""
import hashlib
import json
import threading
import time

from studio import log
from studio.ai import capabilities, delegation, providers, schema as js
from studio.ai.budget import Budget
from studio.db import j, unj

L = log.get("ai")


class LocalAIFailed(Exception):
    def __init__(self, capability, attempts, reason=""):
        super().__init__(f"{capability}: all local attempts failed. {reason}".strip())
        self.capability, self.attempts, self.reason = capability, attempts, reason


class NeedsOwner(Exception):
    def __init__(self, capability, reason, attempts=None):
        super().__init__(f"{capability}: needs the owner: {reason}")
        self.capability, self.reason, self.attempts = capability, reason, attempts or []


class Result(dict):
    @property
    def data(self):
        return self["data"]


_endpoint_locks = {}
_locks_guard = threading.Lock()


def _lock_for(key):
    with _locks_guard:
        return _endpoint_locks.setdefault(key, threading.Lock())


class Gateway:
    def __init__(self, db, settings):
        self.db, self.settings = db, settings
        self.budget = Budget(db, settings)
        self._providers = {}
        self._installed = {}
        self._installed_at = 0

    # ----- providers and endpoints -----
    def provider(self, name):
        conf = self.settings.get(f"ai.providers.{name}")
        if conf is None:
            raise KeyError(f"provider {name} not configured")
        key = (name, j(conf))
        if key not in self._providers:
            self._providers[key] = providers.build(name, conf)
        return self._providers[key]

    def worker_endpoints(self):
        """Ollama servers on online workers (caps.ollama = {url, models}) reported by heartbeats."""
        out = []
        for w in self.db.query("SELECT name, caps FROM workers WHERE status='online' AND enabled=1"):
            o = (unj(w["caps"], {}) or {}).get("ollama") or {}
            if o.get("url"):
                out.append((f"worker:{w['name']}", providers.OllamaProvider(f"worker:{w['name']}", o["url"]), set(o.get("models", []))))
        return out

    def endpoints_for(self, tier):
        conf = self.settings.get(f"ai.models.{tier}") or {}
        model, pname = conf.get("model"), conf.get("provider")
        eps = []
        if pname:
            try:
                p = self.provider(pname)
                inst = self.installed_on(pname, p)
                if inst is None or model in inst:
                    eps.append((pname, p))
            except KeyError:
                pass
        if (self.settings.get(f"ai.providers.{pname}.kind") or "ollama") == "ollama":
            eps += [(n, p) for n, p, models in self.worker_endpoints() if model in models]
        return model, conf, eps

    def installed_on(self, pname, p):
        now = time.time()
        if now - self._installed_at > 60:
            self._installed, self._installed_at = {}, now
        if pname not in self._installed:
            try:
                self._installed[pname] = set(p.models()) if getattr(p, "local", False) else None
            except providers.ProviderError:
                self._installed[pname] = None  # unreachable is not "not installed": the call will report the real error
        return self._installed[pname]

    def installed_models(self):
        """Union of models on every local endpoint, or None when nothing could be checked."""
        found, checked = set(), False
        for pname, conf in (self.settings.get("ai.providers", {}) or {}).items():
            if conf.get("local", True):
                inst = self.installed_on(pname, self.provider(pname))
                if inst is not None:
                    checked = True
                    found |= inst
        for _, _, models in self.worker_endpoints():
            checked = True
            found |= models
        return found if checked else None

    # ----- the call -----
    def _key(self, cap, model, system, prompt):
        return hashlib.sha256(j([cap.name, model, system, prompt, cap.schema]).encode()).hexdigest()

    def _stat(self, capability, model, ok):
        col = "ok" if ok else "fail"
        self.db.execute(f"INSERT INTO capability_stats(capability, model, {col}) VALUES(?,?,1) "
                        f"ON CONFLICT(capability, model) DO UPDATE SET {col}={col}+1", (capability, model))

    def _record(self, cap, provider, model, route, ok, latency, tin, tout, err, task_id, cache_hit=False):
        self.db.execute("INSERT INTO ai_calls(ts, capability, provider, model, route, ok, cache_hit, latency_ms, tokens_in, tokens_out, error, task_id) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (time.time(), cap, provider, model, route, int(ok), int(cache_hit), latency, tin, tout, (err or "")[:500], task_id))

    def _parse(self, cap, text, check):
        data = js.coerce(js.extract_json(text), cap.schema)
        errs = js.validate(data, cap.schema)
        if not errs and check:
            errs = list(check(data) or [])
        return data, errs

    def run(self, capability, prompt, system=None, task_id=None, check=None, cloud_reason=None):
        cap = capabilities.get(capability)
        budget_ok = self.budget.monthly > 0
        route = delegation.decide(cap, self.settings, self.db, self.installed_models(), budget_ok)
        attempts = []
        cache_on = bool(self.settings.get("ai.cache", True))
        schema_hint = "\nAnswer with JSON only, matching this JSON Schema:\n" + json.dumps(cap.schema)
        full_prompt = prompt + schema_hint

        if route.cloud == "first":
            res = self._cloud(cap, full_prompt, system, task_id, check, attempts, cloud_reason or route.reason, route)
            if res is not None:
                return res

        for tier in route.tiers:
            model, conf, eps = self.endpoints_for(tier)
            if not eps:
                attempts.append({"tier": tier, "model": model, "error": "no endpoint has this model"})
                continue
            key = self._key(cap, model, system, full_prompt)
            if cache_on:
                hit = self.db.one("SELECT response FROM ai_cache WHERE key=?", (key,))
                if hit:
                    self._record(cap.name, "cache", model, route.route, True, 0, 0, 0, None, task_id, cache_hit=True)
                    return Result(data=unj(hit["response"]), model=model, tier=tier, route=route.route, cached=True, attempts=attempts)
            pname, prov = eps[0]
            p = full_prompt
            for n in range(1 + int(self.settings.get("ai.max_repairs", 1))):
                err, data, comp = None, None, None
                with _lock_for(pname):
                    try:
                        comp = prov.complete(model, p, system=system, schema=cap.schema, temperature=cap.temperature,
                                             ctx=conf.get("ctx", 8192), think=conf.get("think", False), max_tokens=cap.max_tokens)
                    except providers.ProviderError as e:
                        err = f"provider: {e}"
                if comp is not None:
                    try:
                        data, errs = self._parse(cap, comp.text, check)
                        err = "; ".join(errs[:8]) if errs else None
                    except ValueError as e:
                        err = f"parse: {e}"
                self._record(cap.name, pname, model, route.route, err is None, comp.latency_ms if comp else 0,
                             comp.tokens_in if comp else 0, comp.tokens_out if comp else 0, err, task_id)
                self._stat(cap.name, model, err is None)
                if err is None:
                    if cache_on:
                        self.db.execute("INSERT OR REPLACE INTO ai_cache(key, capability, model, response, created_at) VALUES(?,?,?,?,?)",
                                        (key, cap.name, model, j(data), time.time()))
                    return Result(data=data, model=model, tier=tier, route=route.route, cached=False, attempts=attempts)
                attempts.append({"tier": tier, "model": model, "endpoint": pname, "try": n + 1, "error": err,
                                 "answer": (comp.text[:600] if comp else None)})
                log.event(L, "local attempt failed", capability=cap.name, model=model, error=err)
                if err.startswith("provider:"):
                    break  # endpoint down: next tier, not a repair
                p = full_prompt + f"\n\nYour previous answer was rejected: {err}\nReturn corrected JSON only."

        if route.cloud in ("fallback", "first"):
            res = self._cloud(cap, full_prompt, system, task_id, check, attempts, cloud_reason or "local attempts failed", route)
            if res is not None:
                return res
            raise NeedsOwner(cap.name, self._cloud_block_reason, attempts)
        raise LocalAIFailed(cap.name, attempts, route.reason)

    _cloud_block_reason = ""

    def _cloud(self, cap, prompt, system, task_id, check, attempts, reason, route):
        """Returns a Result, or None when the cloud is not allowed (reason in self._cloud_block_reason)."""
        from studio.ai.supervisor import Supervisor
        sup = Supervisor(self)
        res = sup.assist(cap, prompt, system=system, task_id=task_id, check=check, local_attempts=attempts, reason=reason)
        if res is None:
            self._cloud_block_reason = sup.block_reason
            return None
        res["route"] = delegation.CLOUD_ASSIST
        return res
