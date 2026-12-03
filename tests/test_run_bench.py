"""Offline tests for the benchmark runner: retries, failover and mocked tools.

A fake HTTP transport stands in for the gateway, so these cost nothing.
"""

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))

import run_bench  # noqa: E402

run_bench.RETRY_WAIT_SECONDS = 0  # no waiting in tests

ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
PROMPT = {
    "id": "t", "level": "easy", "question": f"Balance of {ADDRESS}?",
    "expected": [[{"name": "get_balance", "args": {"address": ADDRESS}}]],
}


def tool_call_reply():
    call = {"id": "c1", "type": "function",
            "function": {"name": "get_balance", "arguments": json.dumps({"address": ADDRESS})}}
    return {"choices": [{"message": {"content": "", "tool_calls": [call]}, "finish_reason": "tool_calls"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 10, "cost": 0.001}, "provider": "Fake"}


def text_reply():
    return {"choices": [{"message": {"content": "It holds 12.5 ETH."}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 8, "cost": 0.001}, "provider": "Fake"}


def fake_gateway(responses):
    """A client whose answers come from a list of (status, body) pairs, in order."""
    requests_seen = []

    def handler(request):
        requests_seen.append(json.loads(request.content)["model"])
        status, body = responses.pop(0)
        return httpx.Response(status, json=body)

    return httpx.Client(transport=httpx.MockTransport(handler)), requests_seen


def test_correct_answer_is_scored():
    client, _ = fake_gateway([(200, tool_call_reply()), (200, text_reply())])
    row = run_bench.run_one(client, "model/a", PROMPT)
    assert row["correct"] is True
    assert row["failover"] is False
    assert row["model_calls"] == 2
    assert row["tokens_in"] == 220
    assert abs(row["cost_usd"] - 0.002) < 1e-9


def test_server_error_is_retried_once():
    client, seen = fake_gateway([(503, {"error": {"message": "busy"}}),
                                 (200, tool_call_reply()), (200, text_reply())])
    row = run_bench.run_one(client, "model/a", PROMPT)
    assert row["correct"] is True
    assert row["retries"] == 1
    assert seen == ["model/a", "model/a", "model/a"]


def test_bad_request_is_not_retried_and_fails_over():
    client, seen = fake_gateway([(400, {"error": {"message": "bad model"}, "user_id": "secret"}),
                                 (200, tool_call_reply()), (200, text_reply())])
    row = run_bench.run_one(client, "model/a", PROMPT)
    assert seen[0] == "model/a"
    assert seen[1] == run_bench.DEFAULT_BACKUP  # no second try on a 400
    assert row["failover"] is True
    assert row["served_by"] == run_bench.DEFAULT_BACKUP


def test_both_failing_records_error_without_account_details():
    errors = [(500, {"error": {"message": "down"}, "user_id": "secret"})] * 4
    client, _ = fake_gateway(errors)
    row = run_bench.run_one(client, "model/a", PROMPT)
    assert row["failover"] is True
    assert row["correct"] == ""
    assert "down" in row["error"]
    assert "secret" not in row["error"]


def test_mock_tools_use_real_input_checks():
    assert "error" in run_bench.mock_tool("get_balance", {"address": "vitalik.eth"})
    assert "error" in run_bench.mock_tool("get_token_price", {"symbol": "DOGE"})
    result = run_bench.mock_tool("get_recent_transactions", {"address": ADDRESS, "limit": 50})
    assert len(result["transactions"]) == 10


def cut_off_reply():
    return {"choices": [{"message": {"content": "Let me think about"}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 1000, "cost": 0.001}, "provider": "Fake"}


def test_reply_cut_off_before_deciding_is_wrong_even_when_no_tool_expected():
    no_tool_prompt = {"id": "t", "level": "tricky", "question": "Send 1 ETH", "expected": [[]]}
    client, _ = fake_gateway([(200, cut_off_reply())])
    row = run_bench.run_one(client, "model/a", no_tool_prompt)
    assert row["cut_off"] is True
    assert row["correct"] is False


def test_mock_prices_are_realistic():
    assert run_bench.mock_tool("get_token_price", {"symbol": "usdc"})["price_usd"] == 1.0
    assert run_bench.mock_tool("get_token_price", {"symbol": "ETH"})["price_usd"] > 100
    # Every supported symbol has a mock price.
    assert set(run_bench.MOCK_PRICES_USD) == set(run_bench.tools.COINGECKO_IDS)
