"""Read only tools that look up public data about an Ethereum wallet.

These are plain Python functions with no AI code in them. The agent turns
them into tools the model can call, and the benchmark reuses them as they are.

Safety: every tool only reads public data. Nothing here asks for, stores or
uses a private key or seed phrase, and nothing sends a transaction.

Data sources (all free, no key needed):
* Balances: a public Ethereum mainnet JSON RPC node (PublicNode by default).
* Transactions: the Blockscout explorer API. A node cannot list transactions
  by address, so we ask an explorer that has indexed the chain.
"""

import os
import re
from decimal import Decimal

import httpx

# Override with your own node if you like, for example an Alchemy or Infura URL.
RPC_URL = os.getenv("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com")
EXPLORER_URL = "https://eth.blockscout.com/api/v2"

MAX_TRANSACTIONS = 10

TIMEOUT_SECONDS = 15
WEI_PER_ETH = Decimal(10) ** 18

# An Ethereum address is "0x" followed by exactly 40 hexadecimal characters.
ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]{40}$")


class ToolError(Exception):
    """A problem the user should hear about in plain words (bad input, API down)."""


def check_address(address):
    """Return the address cleaned up, or raise ToolError if it is not valid."""
    address = str(address).strip()
    if address.endswith(".eth"):
        raise ToolError(
            f"'{address}' is an ENS name. Please give the 0x address instead."
        )
    if not ADDRESS_PATTERN.match(address):
        raise ToolError(
            f"'{address}' is not a valid Ethereum address. "
            "It should be 0x followed by 40 hexadecimal characters."
        )
    return address


def wei_to_eth(wei):
    """Convert wei (the smallest unit, an integer) to ETH as a plain string."""
    eth = Decimal(wei) / WEI_PER_ETH
    # normalize() drops trailing zeros; format with "f" avoids scientific notation.
    return format(eth.normalize(), "f")


def get_balance(address: str) -> dict:
    """Get the current ETH balance of an Ethereum mainnet wallet address.

    Args:
        address: The wallet address, 0x followed by 40 hex characters.
    """
    address = check_address(address)

    # JSON RPC: ask the node for the balance at the latest block.
    request = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eth_getBalance",
        "params": [address, "latest"],
    }
    try:
        response = httpx.post(RPC_URL, json=request, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as error:
        raise ToolError(f"Could not reach the Ethereum node: {error}") from error

    if "error" in data:
        raise ToolError(f"The Ethereum node returned an error: {data['error']}")

    # The node answers in hexadecimal wei, for example "0x5083639f65894ddc".
    wei = int(data["result"], 16)
    return {"address": address, "network": "ethereum", "balance_eth": wei_to_eth(wei)}


def get_recent_transactions(address: str, limit: int = 5) -> dict:
    """Get the most recent transactions of an Ethereum mainnet wallet address, newest first.

    Args:
        address: The wallet address, 0x followed by 40 hex characters.
        limit: How many transactions to return, from 1 to 10. Defaults to 5.
    """
    address = check_address(address)
    limit = max(1, min(int(limit), MAX_TRANSACTIONS))

    url = f"{EXPLORER_URL}/addresses/{address}/transactions"
    try:
        response = httpx.get(url, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        items = response.json().get("items", [])
    except httpx.HTTPError as error:
        raise ToolError(f"Could not reach the block explorer: {error}") from error

    transactions = []
    for item in items[:limit]:
        receiver = item.get("to") or {}  # "to" is empty when a contract is created
        transactions.append(
            {
                "hash": item["hash"],
                "time": item["timestamp"],
                "from": item["from"]["hash"],
                "to": receiver.get("hash"),
                "value_eth": wei_to_eth(item["value"]),
                "status": item.get("status"),
            }
        )
    return {"address": address, "network": "ethereum", "transactions": transactions}
