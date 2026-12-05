"""AI Delegation Gateway: decides WHERE a capability runs, before any model is called.

Routes:
  LOCAL            the capability fits a local model tier; try local tiers in order.
  OPTIMIZED_LOCAL  too hard for one local call, but the agent can split it (smaller prompts, rules in Python,
                   strict JSON). The agent does the split; the gateway runs each piece LOCAL.
  CLOUD_ASSIST     local cannot do it with acceptable confidence; only THIS capability may go to the External AI
                   Supervisor, and only if the mode and the budget allow it.

Inputs: capability complexity vs model power, installed models, measured success rate per (capability, model),
AI mode, and the cloud budget. All rules, no model call.
"""
from dataclasses import dataclass, field

from studio.ai.capabilities import DEFAULT_POWER

LOCAL, OPTIMIZED_LOCAL, CLOUD_ASSIST = "LOCAL", "OPTIMIZED_LOCAL", "CLOUD_ASSIST"
MODES = ("fully_offline", "offline_first", "hybrid", "cloud_fallback_disabled")
MIN_SAMPLES = 5        # successes + failures before measured confidence overrides the static rule
MIN_SUCCESS = 0.5      # below this, the model is skipped for the capability


@dataclass
class Route:
    route: str
    tiers: list = field(default_factory=list)   # local tiers to try, in order
    cloud: str = "never"                         # never | fallback | first
    reason: str = ""


def tier_power(settings, tier):
    return int(settings.get(f"ai.models.{tier}.power", DEFAULT_POWER.get(tier, 1)) or 1)


def local_tiers(settings):
    """Local tiers ordered weakest to strongest (cheapest first)."""
    tiers = [t for t, m in (settings.get("ai.models", {}) or {}).items()
             if (settings.get(f"ai.providers.{m.get('provider')}.local", True))]
    return sorted(tiers, key=lambda t: tier_power(settings, t))


def success_rate(db, capability, model):
    r = db.one("SELECT ok, fail FROM capability_stats WHERE capability=? AND model=?", (capability, model)) if db else None
    if not r or r["ok"] + r["fail"] < MIN_SAMPLES:
        return None
    return r["ok"] / (r["ok"] + r["fail"])


def decide(cap, settings, db=None, installed=None, budget_ok=None):
    """installed: set of model names available on some local endpoint (None = unknown, assume installed)."""
    mode = settings.get("ai.mode", "offline_first")
    if mode not in MODES:
        mode = "offline_first"
    cloud_possible = cap.cloud_allowed and mode in ("offline_first", "hybrid")
    tiers, why = [], []
    for t in local_tiers(settings):
        model = settings.get(f"ai.models.{t}.model")
        if installed is not None and model not in installed:
            why.append(f"{t} ({model}) not installed")
            continue
        if tier_power(settings, t) < cap.complexity - (1 if cap.decomposable else 0):
            why.append(f"{t} power {tier_power(settings, t)} < complexity {cap.complexity}")
            continue
        sr = success_rate(db, cap.name, model)
        if sr is not None and sr < MIN_SUCCESS:
            why.append(f"{t} measured success {sr:.0%}")
            continue
        tiers.append(t)
    # Start at the capability's preferred tier when it is usable (skip weaker ones that would waste a call).
    if cap.tier in tiers:
        tiers = tiers[tiers.index(cap.tier):]
    if tiers:
        strongest = max(tier_power(settings, t) for t in tiers)
        route = OPTIMIZED_LOCAL if (cap.decomposable and strongest < cap.complexity) else LOCAL
        cloud = "never"
        if cloud_possible:
            cloud = "first" if (mode == "hybrid" and cap.cloud_preferred and budget_ok) else "fallback"
        return Route(route, tiers, cloud, "; ".join(why) or f"fits local tier {tiers[0]}")
    if cloud_possible:
        return Route(CLOUD_ASSIST, [], "first", "no local tier can do it: " + "; ".join(why))
    return Route(LOCAL, [], "never", "no local tier can do it and cloud is not allowed: " + "; ".join(why))
