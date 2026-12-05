import json

import pytest

from studio.ai import capabilities, delegation, schema
from studio.ai.gateway import Gateway, LocalAIFailed, NeedsOwner

GOOD_HOOK = json.dumps({"clarity": 8, "curiosity": 7, "stakes": 6, "fix": "name the number earlier"})


def test_extract_json_variants():
    assert schema.extract_json('<think>hmm {"a":1}</think>\nHere: ```json\n{"a": 2}\n```') == {"a": 2}
    assert schema.extract_json('Sure! {"a": {"b": "}"}} trailing') == {"a": {"b": "}"}}
    with pytest.raises(ValueError):
        schema.extract_json("no json here")


def test_validate_and_coerce():
    cap = capabilities.get("qa.hook")
    v = schema.coerce({"clarity": "12", "curiosity": 5, "stakes": -1, "fix": "x", "extra": 1}, cap.schema)
    assert v == {"clarity": 10, "curiosity": 5, "stakes": 0, "fix": "x"}
    assert schema.validate(v, cap.schema) == []
    assert schema.validate({"clarity": 1}, cap.schema)


def test_delegation_routes(studio_env):
    db, settings, _ = studio_env
    hook = capabilities.get("qa.hook")
    r = delegation.decide(hook, settings, db, {"qwen3.5:4b", "qwen3.5:9b"})
    assert r.route == "LOCAL" and r.tiers == ["small", "large"] and r.cloud == "fallback"
    # A complexity-5 capability cannot run on power-3 local models: cloud first in offline_first.
    diag = capabilities.get("supervisor.diagnose")
    assert delegation.decide(diag, settings, db, {"qwen3.5:9b"}).route == "CLOUD_ASSIST"
    # Fully offline never routes to the cloud.
    settings.set("ai.mode", "fully_offline")
    r = delegation.decide(diag, settings, db, {"qwen3.5:9b"})
    assert r.cloud == "never" and r.tiers == []
    # A stronger local model makes it local without code changes.
    settings.set("ai.models.large.power", 5)
    assert delegation.decide(diag, settings, db, {"qwen3.5:9b"}).tiers == ["large"]
    # Section writing is decomposable: power 2 is enough for OPTIMIZED_LOCAL.
    settings.set("ai.models.large.power", 2)
    r = delegation.decide(capabilities.get("script.section"), settings, db, {"qwen3.5:9b"})
    assert r.route == "OPTIMIZED_LOCAL"
    # Measured failure rate removes a model.
    db.execute("INSERT INTO capability_stats VALUES('qa.hook','qwen3.5:4b',1,9)")
    assert "small" not in delegation.decide(hook, settings, db, {"qwen3.5:4b", "qwen3.5:9b"}).tiers


def test_gateway_local_cache_and_repair(studio_env):
    db, settings, srv = studio_env
    srv.models = ["qwen3.5:4b", "qwen3.5:9b"]
    srv.answers["qwen3.5:4b"] = ["not json at all", GOOD_HOOK]  # first answer bad, repair works
    gw = Gateway(db, settings)
    r = gw.run("qa.hook", "Rate this hook: ...")
    assert r.data["clarity"] == 8 and r["tier"] == "small" and not r["cached"]
    n = len(srv.calls)
    r2 = gw.run("qa.hook", "Rate this hook: ...")
    assert r2["cached"] and len(srv.calls) == n  # no model call
    assert db.scalar("SELECT COUNT(*) FROM ai_calls WHERE ok=0") == 1
    assert db.scalar("SELECT COUNT(*) FROM cloud_ledger") == 0


def test_gateway_falls_back_to_larger_local_then_blocks_cloud_without_budget(studio_env, monkeypatch):
    db, settings, srv = studio_env
    monkeypatch.setenv("TEST_CLOUD_KEY", "sk-test-123456789")
    srv.models = ["qwen3.5:4b", "qwen3.5:9b"]
    srv.answers["qwen3.5:4b"] = ["bad"]
    srv.answers["qwen3.5:9b"] = [GOOD_HOOK]
    gw = Gateway(db, settings)
    assert gw.run("qa.hook", "p1")["tier"] == "large"
    srv.answers["qwen3.5:9b"] = ["bad"]
    with pytest.raises(NeedsOwner) as e:
        gw.run("qa.hook", "p2")
    assert "budget is 0" in e.value.reason
    assert db.scalar("SELECT COUNT(*) FROM cloud_ledger WHERE status='blocked'") == 1


def test_gateway_cloud_assist_with_budget_is_ledgered(studio_env, monkeypatch):
    db, settings, srv = studio_env
    monkeypatch.setenv("TEST_CLOUD_KEY", "sk-test-123456789")
    settings.set("ai.cloud.monthly_budget_usd", 5)
    srv.models = ["qwen3.5:4b", "qwen3.5:9b"]
    srv.answers["qwen3.5:4b"] = ["bad"]
    srv.answers["qwen3.5:9b"] = ["bad"]
    srv.answers["gpt-4.1"] = [GOOD_HOOK]
    r = Gateway(db, settings).run("qa.hook", "p3", task_id="t1")
    assert r["route"] == "CLOUD_ASSIST" and r.data["clarity"] == 8
    row = db.one("SELECT * FROM cloud_ledger")
    assert row["status"] == "ok" and row["task_id"] == "t1" and row["cost_usd"] > 0
    assert len(json.loads(row["local_attempts"])) >= 2  # the local results are recorded


def test_gateway_cloud_disabled_mode_raises_local_failed(studio_env, monkeypatch):
    db, settings, srv = studio_env
    monkeypatch.setenv("TEST_CLOUD_KEY", "sk-test-123456789")
    settings.set("ai.cloud.monthly_budget_usd", 5)
    settings.set("ai.mode", "cloud_fallback_disabled")
    srv.models = ["qwen3.5:4b", "qwen3.5:9b"]
    srv.answers["qwen3.5:4b"] = ["bad"]
    srv.answers["qwen3.5:9b"] = ["bad"]
    with pytest.raises(LocalAIFailed):
        Gateway(db, settings).run("qa.hook", "p4")
    assert db.scalar("SELECT COUNT(*) FROM cloud_ledger") == 0


def test_settings_refuse_secrets(studio_env):
    _, settings, _ = studio_env
    with pytest.raises(ValueError):
        settings.set("ai.providers.supervisor.api_key", "x")
