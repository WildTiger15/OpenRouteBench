"""Decide whether the tool calls a model made match what a prompt expected.

Rules, kept simple so anyone can check a result by hand:
* Order does not matter: calling get_balance then get_token_price is the same
  as the other way round.
* Exact repeats are ignored: calling the same tool with the same arguments
  twice is wasteful but not wrong.
* Every expected call must be made, and no other call may be made.
* Addresses and symbols are compared without caring about upper or lower case.
* get_recent_transactions with no "limit" in the expectation accepts any limit.
  A call that leaves out "limit" counts as the tool's default of 5.
"""

DEFAULT_LIMIT = 5


def normalize_call(call):
    """Turn one call into a comparable (name, args) tuple."""
    name = call["name"]
    args = call.get("args") or {}
    clean = {}
    if "address" in args:
        clean["address"] = str(args["address"]).strip().lower()
    if "symbol" in args:
        clean["symbol"] = str(args["symbol"]).strip().upper()
    if name == "get_recent_transactions":
        try:
            clean["limit"] = int(args.get("limit", DEFAULT_LIMIT))
        except (TypeError, ValueError):
            clean["limit"] = args.get("limit")
    return name, clean


def call_matches(actual, expected):
    """Does one actual call satisfy one expected call?"""
    actual_name, actual_args = normalize_call(actual)
    expected_name, expected_args = normalize_call(expected)
    if actual_name != expected_name:
        return False
    # No limit in the expectation means any limit is fine.
    if expected_name == "get_recent_transactions" and "limit" not in expected["args"]:
        actual_args = {k: v for k, v in actual_args.items() if k != "limit"}
        expected_args = {k: v for k, v in expected_args.items() if k != "limit"}
    return actual_args == expected_args


def unique_calls(calls):
    """Drop exact repeats, keeping the first of each."""
    seen = []
    result = []
    for call in calls:
        key = normalize_call(call)
        if key not in seen:
            seen.append(key)
            result.append(call)
    return result


def calls_match_one_set(actual_calls, expected_calls):
    """True if the actual calls are exactly the expected ones, in any order."""
    remaining = list(expected_calls)
    for call in unique_calls(actual_calls):
        match = next((e for e in remaining if call_matches(call, e)), None)
        if match is None:
            return False  # an extra or wrong call
        remaining.remove(match)
    return not remaining  # anything left was never called


def is_correct(actual_calls, accepted_sets):
    """True if the actual calls match any of the accepted sets."""
    return any(calls_match_one_set(actual_calls, expected) for expected in accepted_sets)
