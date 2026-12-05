"""External AI Supervisor: a provider-agnostic door to a strong cloud model (ChatGPT through the OpenAI API
today; any OpenAI-compatible service tomorrow, set in studio.yaml ai.models.cloud).

It is an expert that helps with ONE capability that local models could not do. It never runs the studio, never
sees more than that capability's prompt, and never acts: its answer goes back through the same schema checks.

Rules enforced here (no other code path reaches a paid model):
  - mode must be offline_first or hybrid, and the capability must allow the cloud;
  - an API key must exist in the environment variable named in the provider config;
  - the estimated cost must fit the per-call limit and the monthly budget;
  - the ledger row (reason, task, local attempts, estimate) is written before the request is sent.
"""
from studio.ai import providers, schema as js


class Supervisor:
    def __init__(self, gateway):
        self.gw, self.settings, self.budget = gateway, gateway.settings, gateway.budget
        self.block_reason = ""

    def _provider(self):
        conf = self.settings.get("ai.models.cloud") or {}
        if not conf.get("provider") or not conf.get("model"):
            return None, None, "no cloud model configured (ai.models.cloud)"
        try:
            p = self.gw.provider(conf["provider"])
        except KeyError as e:
            return None, None, str(e)
        if getattr(p, "local", False):
            return None, None, "ai.models.cloud points at a local provider"
        if hasattr(p, "configured") and not p.configured():
            return None, None, f"no API key in {getattr(p, 'api_key_env', '?')}"
        return p, conf["model"], ""

    def assist(self, cap, prompt, system=None, task_id=None, check=None, local_attempts=None, reason=""):
        mode = self.settings.get("ai.mode", "offline_first")
        if mode not in ("offline_first", "hybrid"):
            self.block_reason = f"AI mode {mode} does not allow cloud requests"
            return None
        if not cap.cloud_allowed:
            self.block_reason = f"capability {cap.name} never goes to the cloud"
            return None
        p, model, why = self._provider()
        if p is None:
            self.block_reason = why
            return None
        est_in = (len(prompt) + len(system or "")) // 3 + 50
        est = p.estimate_cost(est_in, cap.max_tokens) if hasattr(p, "estimate_cost") else 0.0
        ok, why = self.budget.allows(est)
        if not ok:
            self.block_reason = why
            self.budget.open(cap.name, task_id, reason, local_attempts or [], p.name, model, est, status="blocked")
            return None
        lid = self.budget.open(cap.name, task_id, reason, local_attempts or [], p.name, model, est)
        try:
            comp = p.complete(model, prompt, system=system, schema=cap.schema, temperature=cap.temperature, max_tokens=cap.max_tokens)
        except providers.ProviderError as e:
            self.budget.close(lid, "failed", cost=0.0, result=str(e))
            self.block_reason = f"cloud request failed: {e}"
            self.gw._record(cap.name, p.name, model, "CLOUD_ASSIST", False, 0, 0, 0, str(e), task_id)
            return None
        cost = p.estimate_cost(comp.tokens_in, comp.tokens_out) if hasattr(p, "estimate_cost") else 0.0
        try:
            data = js.coerce(js.extract_json(comp.text), cap.schema)
            errs = js.validate(data, cap.schema) or (list(check(data) or []) if check else [])
        except ValueError as e:
            data, errs = None, [str(e)]
        self.budget.close(lid, "ok" if not errs else "failed", cost, comp.tokens_in, comp.tokens_out, comp.text)
        self.gw._record(cap.name, p.name, model, "CLOUD_ASSIST", not errs, comp.latency_ms, comp.tokens_in, comp.tokens_out,
                        "; ".join(errs) if errs else None, task_id)
        if errs:
            self.block_reason = "cloud answer failed validation: " + "; ".join(errs[:5])
            return None
        from studio.ai.gateway import Result
        return Result(data=data, model=model, tier="cloud", cached=False, attempts=local_attempts or [], ledger_id=lid)
