"""Offline tests for the demo's safety limits."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))

import limits  # noqa: E402

ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"
MODEL = limits.ALLOWED_MODELS[0]


@pytest.fixture(autouse=True)
def clean_state():
    limits.reset_rate_limits()
    limits.reset_budget_cache()


def test_good_input_is_cleaned():
    assert limits.check_input("  Balance?  ", f" {ADDRESS} ", MODEL) == ("Balance?", ADDRESS, MODEL)


def test_address_is_optional():
    assert limits.check_input("Price of ETH?", "", MODEL)[1] == ""


@pytest.mark.parametrize("question, address, model", [
    ("Balance?", ADDRESS, "openai/gpt-expensive"),  # model not on the list
    ("   ", ADDRESS, MODEL),                          # empty question
    ("x" * 301, ADDRESS, MODEL),                      # too long
    ("Balance?", "vitalik.eth", MODEL),               # not a 0x address
])
def test_bad_input_is_refused(question, address, model):
    with pytest.raises(limits.LimitError) as error:
        limits.check_input(question, address, model)
    assert error.value.status == 400


def test_rate_limit_per_visitor_and_per_hour():
    for _ in range(limits.QUESTIONS_PER_HOUR):
        limits.check_rate_limit("1.1.1.1", now=1000)
    with pytest.raises(limits.LimitError) as error:
        limits.check_rate_limit("1.1.1.1", now=1001)
    assert error.value.status == 429
    limits.check_rate_limit("2.2.2.2", now=1001)               # another visitor is fine
    limits.check_rate_limit("1.1.1.1", now=1000 + 60 * 60 + 1)  # an hour later is fine


def test_daily_budget_stops_the_demo():
    with pytest.raises(limits.LimitError) as error:
        limits.check_daily_budget("key", now=0, fetch=lambda key: limits.DAILY_BUDGET_USD)
    assert error.value.status == 503


def test_budget_is_cached_for_a_few_seconds():
    calls = []

    def fetch(key):
        calls.append(key)
        return 0.01

    limits.check_daily_budget("key", now=0, fetch=fetch)
    limits.check_daily_budget("key", now=5, fetch=fetch)
    limits.check_daily_budget("key", now=20, fetch=fetch)
    assert len(calls) == 2
