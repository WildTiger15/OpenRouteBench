"""Offline tests for the website: the real model is swapped for a fake one."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from web import app as web_app  # noqa: E402

ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
MODEL = web_app.limits.ALLOWED_MODELS[0]
client = TestClient(web_app.app)


@pytest.fixture(autouse=True)
def fake_world(monkeypatch):
    """No real model, no real budget check, a fresh rate limit and a fake key."""
    web_app.limits.reset_rate_limits()
    monkeypatch.setattr(web_app.config, "API_KEY", "test-key")
    monkeypatch.setattr(web_app.limits, "check_daily_budget", lambda key: None)
    asked = []

    def fake_ask(question, model):
        asked.append((question, model))
        return {"answer": "It holds 5.8 ETH.", "tool_calls": [{"name": "get_balance", "args": {"address": ADDRESS}}],
                "latency_ms": 1200, "tokens_in": 900, "tokens_out": 40, "cost_usd": 0.0002}

    monkeypatch.setattr(web_app.agent, "ask", fake_ask)
    return asked


def test_home_page_and_health():
    assert "OpenRouteBench" in client.get("/").text
    assert client.get("/healthz").json() == {"ok": True}
    assert client.get("/results/chart.png").status_code == 200


def test_results_come_from_the_committed_files():
    data = client.get("/api/results").json()
    assert len(data["models"]) == 4
    assert data["run_date"]
    assert {"model", "accuracy_pct", "median_latency_s", "cost_per_1000_usd"} <= set(data["models"][0])


def test_settings_list_only_allowed_models():
    assert client.get("/ask").json()["models"] == web_app.limits.ALLOWED_MODELS


def test_question_is_answered_with_address_attached(fake_world):
    response = client.post("/ask", json={"question": "Balance?", "address": ADDRESS, "model": MODEL})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "It holds 5.8 ETH."
    assert body["toolCalls"][0]["name"] == "get_balance"
    assert body["costUsd"] == 0.0002
    assert fake_world == [(f"Balance?\nWallet address: {ADDRESS}", MODEL)]


def test_bad_input_never_reaches_the_model(fake_world):
    response = client.post("/ask", json={"question": "Balance?", "model": "openai/gpt-expensive"})
    assert response.status_code == 400
    assert fake_world == []


def test_rate_limit_returns_429():
    for _ in range(web_app.limits.QUESTIONS_PER_HOUR):
        assert client.post("/ask", json={"question": "Hi", "model": MODEL}).status_code == 200
    response = client.post("/ask", json={"question": "Hi", "model": MODEL})
    assert response.status_code == 429
    assert "questions for this hour" in response.json()["error"]


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(web_app.config, "API_KEY", None)
    response = client.post("/ask", json={"question": "Hi", "model": MODEL})
    assert response.status_code == 500
    assert "LLM_API_KEY" in response.json()["error"]


def test_model_failure_hides_details(monkeypatch):
    def broken(question, model):
        raise RuntimeError("upstream said: secret account details")

    monkeypatch.setattr(web_app.agent, "ask", broken)
    response = client.post("/ask", json={"question": "Hi", "model": MODEL})
    assert response.status_code == 502
    assert "secret" not in response.text
