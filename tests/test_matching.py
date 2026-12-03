"""Tests for the benchmark's tool call matching rules, plus a check of prompts.jsonl."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))

import matching  # noqa: E402

A = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
B = "0xde0B295669a9FD93d5F28D9Ec85E40f4cb697BAe"


def bal(address):
    return {"name": "get_balance", "args": {"address": address}}


def txs(address, limit=None):
    args = {"address": address}
    if limit is not None:
        args["limit"] = limit
    return {"name": "get_recent_transactions", "args": args}


def price(symbol):
    return {"name": "get_token_price", "args": {"symbol": symbol}}


def test_exact_match():
    assert matching.is_correct([bal(A)], [[bal(A)]])


def test_case_does_not_matter():
    assert matching.is_correct([bal(A.lower())], [[bal(A)]])
    assert matching.is_correct([price("eth")], [[price("ETH")]])


def test_order_does_not_matter():
    assert matching.is_correct([price("ETH"), bal(A)], [[bal(A), price("ETH")]])


def test_repeated_identical_call_is_ignored():
    assert matching.is_correct([bal(A), bal(A)], [[bal(A)]])


def test_wrong_tool_fails():
    assert not matching.is_correct([txs(A)], [[bal(A)]])


def test_wrong_address_fails():
    assert not matching.is_correct([bal(B)], [[bal(A)]])


def test_missing_call_fails():
    assert not matching.is_correct([bal(A)], [[bal(A), price("ETH")]])


def test_extra_call_fails():
    assert not matching.is_correct([bal(A), price("ETH")], [[bal(A)]])


def test_no_tool_expected():
    assert matching.is_correct([], [[]])
    assert not matching.is_correct([bal(A)], [[]])


def test_limit_must_match_when_expected():
    assert matching.is_correct([txs(A, 3)], [[txs(A, 3)]])
    assert not matching.is_correct([txs(A, 5)], [[txs(A, 3)]])


def test_missing_limit_counts_as_default_five():
    assert matching.is_correct([txs(A)], [[txs(A, 5)]])


def test_any_limit_when_not_expected():
    assert matching.is_correct([txs(A, 7)], [[txs(A)]])


def test_alternative_sets():
    accepted = [[], [bal("vitalik.eth")]]
    assert matching.is_correct([], accepted)
    assert matching.is_correct([bal("vitalik.eth")], accepted)
    assert not matching.is_correct([bal(A)], accepted)  # a guessed address is wrong


def test_prompts_file_is_well_formed():
    lines = (ROOT / "bench" / "prompts.jsonl").read_text(encoding="utf-8").splitlines()
    prompts = [json.loads(line) for line in lines]
    assert len(prompts) == 50
    assert len({p["id"] for p in prompts}) == 50
    tool_names = {"get_balance", "get_recent_transactions", "get_token_price"}
    for p in prompts:
        assert p["level"] in {"easy", "medium", "tricky"}
        assert p["question"]
        assert p["expected"], f"{p['id']} has no accepted answer"
        for accepted in p["expected"]:
            for call in accepted:
                assert call["name"] in tool_names
