"""Tests for the read only wallet tools.

Tests marked "network" call real public APIs. Run only the offline ones with:
    pytest -m "not network"
"""

from decimal import Decimal

import pytest

import tools

# vitalik.eth, a well known public address with a long history.
KNOWN_ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"


# ---- address checks (offline) ----

def test_check_address_accepts_valid_address():
    assert tools.check_address(f"  {KNOWN_ADDRESS} ") == KNOWN_ADDRESS


@pytest.mark.parametrize(
    "bad_address",
    [
        "",
        "hello",
        "0x123",  # too short
        KNOWN_ADDRESS + "00",  # too long
        "0xZZdA6BF26964aF9D7eEd9e03E53415D37aA96045",  # not hexadecimal
        KNOWN_ADDRESS[2:],  # missing 0x
    ],
)
def test_check_address_rejects_bad_addresses(bad_address):
    with pytest.raises(tools.ToolError, match="not a valid Ethereum address"):
        tools.check_address(bad_address)


def test_check_address_explains_ens_names():
    with pytest.raises(tools.ToolError, match="ENS name"):
        tools.check_address("vitalik.eth")


def test_wei_to_eth():
    assert tools.wei_to_eth(10**18) == "1"
    assert tools.wei_to_eth(1_500_000_000_000_000_000) == "1.5"
    assert tools.wei_to_eth(0) == "0"


# ---- get_balance ----

def test_get_balance_rejects_bad_address_before_calling_network():
    with pytest.raises(tools.ToolError):
        tools.get_balance("not an address")


@pytest.mark.network
def test_get_balance_for_known_address():
    result = tools.get_balance(KNOWN_ADDRESS)
    assert result["address"] == KNOWN_ADDRESS
    assert result["network"] == "ethereum"
    assert Decimal(result["balance_eth"]) >= 0


# ---- get_recent_transactions ----

@pytest.mark.network
def test_get_recent_transactions_returns_requested_count():
    result = tools.get_recent_transactions(KNOWN_ADDRESS, limit=3)
    transactions = result["transactions"]
    assert len(transactions) == 3
    for tx in transactions:
        assert tx["hash"].startswith("0x")
        assert Decimal(tx["value_eth"]) >= 0
    # Newest first.
    times = [tx["time"] for tx in transactions]
    assert times == sorted(times, reverse=True)


@pytest.mark.network
def test_get_recent_transactions_caps_limit_at_ten():
    result = tools.get_recent_transactions(KNOWN_ADDRESS, limit=500)
    assert len(result["transactions"]) == tools.MAX_TRANSACTIONS


def test_get_recent_transactions_rejects_bad_address():
    with pytest.raises(tools.ToolError):
        tools.get_recent_transactions("0x123")


# ---- get_token_price ----

def test_get_token_price_rejects_unknown_symbol():
    with pytest.raises(tools.ToolError, match="not supported"):
        tools.get_token_price("NOTACOIN")


@pytest.mark.network
def test_get_token_price_for_eth_is_positive():
    result = tools.get_token_price(" eth ")
    assert result["symbol"] == "ETH"
    assert result["price_usd"] > 0


def test_get_token_price_uses_cache_within_a_minute(monkeypatch):
    # Pretend ETH was fetched just now; no network call should happen.
    monkeypatch.setitem(tools._price_cache, "ETH", (tools.time.monotonic(), 1234.5))
    monkeypatch.setattr(tools.httpx, "get", lambda *a, **k: pytest.fail("called the API"))
    assert tools.get_token_price("eth")["price_usd"] == 1234.5


def test_get_token_price_explains_rate_limit(monkeypatch):
    monkeypatch.setattr(tools, "_price_cache", {})
    monkeypatch.setattr(tools.httpx, "get", lambda *a, **k: tools.httpx.Response(429))
    with pytest.raises(tools.ToolError, match="rate limited"):
        tools.get_token_price("BTC")
