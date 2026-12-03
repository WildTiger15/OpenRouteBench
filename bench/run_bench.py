"""Run every model on every prompt and record what happened.

For each prompt and model this records which tools were called, whether that
matched the expected calls, the latency, the tokens, the cost and which
upstream provider served it. Raw rows go to results/requests.csv; score.py
turns them into the summary table.

How it keeps the comparison fair:
* Every model gets the same system prompt, tool schemas and settings as the
  agents (temperature 0, 1000 output tokens max).
* Tool results are mocked: fixed fake data, no real blockchain calls. So the
  latency measures the model and gateway only, not a slow block explorer or
  CoinGecko's rate limit, and every model sees exactly the same data.
* Prompts run in an interleaved order (prompt 1 on every model, then prompt 2
  on every model...), so a slow minute on the network hits all models equally.

Reliability:
* Each model call is retried once if it fails in a way that might pass on a
  second try (timeout, rate limit, server error). A bad request is not retried.
* If it still fails, the whole question fails over to a backup model and the
  row is marked failover=True, so it never counts as the primary's answer.

Cost safety: the run stops once total spend reaches --budget (default $2), and
prints the total cost at the end.

Usage (from the project root):
    python bench/run_bench.py                     # all 50 prompts, 4 models
    python bench/run_bench.py --limit 2           # smoke test: first 2 prompts
    python bench/run_bench.py --models deepseek/deepseek-v4-flash
"""

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from langchain_core.utils.function_calling import convert_to_openai_tool

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))

import agent  # noqa: E402  (reuse the agent's exact prompt and tools)
import config  # noqa: E402
import matching  # noqa: E402
import tools  # noqa: E402

PROMPTS_FILE = ROOT / "bench" / "prompts.jsonl"
REQUESTS_FILE = ROOT / "results" / "requests.csv"

# One model per open weight family, each with tool calling support on OpenRouter.
MODELS = [
    "deepseek/deepseek-v4-flash",
    "qwen/qwen3.6-plus",
    "moonshotai/kimi-k2.6",
    "z-ai/glm-5.3",
]

# Where a question goes if its model fails twice in a row.
BACKUP_MODELS = {
    "deepseek/deepseek-v4-flash": "qwen/qwen3.6-plus",
    "qwen/qwen3.6-plus": "deepseek/deepseek-v4-flash",
    "moonshotai/kimi-k2.6": "deepseek/deepseek-v4-flash",
    "z-ai/glm-5.3": "deepseek/deepseek-v4-flash",
}
DEFAULT_BACKUP = "deepseek/deepseek-v4-flash"  # for any model not listed above

TOOL_SCHEMAS = [convert_to_openai_tool(t) for t in agent.TOOLS]
RETRY_WAIT_SECONDS = 2
# Errors worth retrying: timeouts, rate limits and server side failures.
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
REQUEST_TIMEOUT_SECONDS = 90

CSV_COLUMNS = [
    "run_date", "prompt_id", "level", "model", "served_by", "failover", "retries",
    "error", "correct", "tool_calls", "model_calls", "latency_s", "first_call_latency_s",
    "tokens_in", "tokens_out", "cost_usd", "providers", "finish_reason", "cut_off",
]


class ModelCallFailed(Exception):
    """A model call failed even after a retry."""


# ---- mocked tools: same input checks as the real tools, fixed fake data ----

# Realistic fixed prices. A flat fake price (say $1000 for every coin) made
# careful models distrust "USDC = $1000" and call the tool again, which
# punished them for noticing bad data.
MOCK_PRICES_USD = {
    "ETH": 1650.0, "BTC": 59000.0, "USDC": 1.0, "USDT": 1.0,
    "DAI": 1.0, "SOL": 140.0, "LINK": 12.0, "UNI": 7.5,
}

def mock_tool(name, args):
    """Return a fixed result for a tool call, with the real tools' input checks."""
    try:
        if name == "get_balance":
            address = tools.check_address(args.get("address", ""))
            return {"address": address, "network": "ethereum", "balance_eth": "12.5"}
        if name == "get_recent_transactions":
            address = tools.check_address(args.get("address", ""))
            limit = max(1, min(int(args.get("limit", 5)), tools.MAX_TRANSACTIONS))
            fake = {
                "hash": "0x" + "ab" * 32,
                "time": "2026-12-01T12:00:00Z",
                "from": "0x" + "11" * 20,
                "to": address,
                "value_eth": "0.1",
                "status": "ok",
            }
            return {"address": address, "network": "ethereum", "transactions": [fake] * limit}
        if name == "get_token_price":
            symbol = str(args.get("symbol", "")).strip().upper()
            if symbol not in tools.COINGECKO_IDS:
                supported = ", ".join(tools.COINGECKO_IDS)
                raise tools.ToolError(f"'{symbol}' is not supported. Supported symbols: {supported}.")
            return {"symbol": symbol, "price_usd": MOCK_PRICES_USD[symbol], "source": "CoinGecko"}
        return {"error": f"Unknown tool {name}"}
    except (tools.ToolError, ValueError, TypeError) as error:
        return {"error": str(error)}


# ---- one model call, with one retry ----

def call_model(client, model, messages):
    """POST one chat completion. Retry once on any failure."""
    body = {
        "model": model,
        "messages": messages,
        "tools": TOOL_SCHEMAS,
        "temperature": 0,
        "max_tokens": agent.MAX_OUTPUT_TOKENS,
    }
    last_error = None
    for attempt in range(2):  # the first try, then one retry
        start = time.perf_counter()
        try:
            response = client.post(f"{config.BASE_URL}/chat/completions", json=body)
            seconds = time.perf_counter() - start
            data = response.json()
        except (httpx.HTTPError, ValueError) as error:  # timeout, dropped connection, bad JSON
            last_error = f"{type(error).__name__}: {error}"
        else:
            if response.status_code == 200 and data.get("choices"):
                return data, seconds, attempt
            # Keep only the message: the full error body can include account ids.
            message = (data.get("error") or {}).get("message", "no choices returned")
            last_error = f"HTTP {response.status_code}: {message}"[:300]
            # 400, 401, 402, 404... will fail the same way again, so skip the retry.
            if response.status_code not in RETRYABLE_STATUS and response.status_code != 200:
                break
        if attempt == 0:
            time.sleep(RETRY_WAIT_SECONDS)
    raise ModelCallFailed(last_error)


# ---- one question, start to finish ----

def answer_question(client, model, question):
    """Run the tool loop on one question with mocked tools. Returns stats."""
    messages = [
        {"role": "system", "content": agent.SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    stats = {
        "tool_calls": [], "model_calls": 0, "latency_s": 0.0, "first_call_latency_s": None,
        "tokens_in": 0, "tokens_out": 0, "cost_usd": 0.0, "retries": 0,
        "providers": set(), "finish_reason": None,
    }

    for _ in range(agent.MAX_STEPS):
        data, seconds, retries = call_model(client, model, messages)
        usage = data.get("usage") or {}
        stats["model_calls"] += 1
        stats["latency_s"] += seconds
        if stats["first_call_latency_s"] is None:
            stats["first_call_latency_s"] = seconds
        stats["retries"] += retries
        stats["tokens_in"] += usage.get("prompt_tokens") or 0
        stats["tokens_out"] += usage.get("completion_tokens") or 0
        stats["cost_usd"] += usage.get("cost") or 0.0
        stats["providers"].add(data.get("provider", "unknown"))

        choice = data["choices"][0]
        message = choice["message"]
        stats["finish_reason"] = choice.get("finish_reason")
        calls = message.get("tool_calls") or []
        if not calls:
            break  # the model answered in text: done

        # Keep the assistant turn, then answer each tool call with mock data.
        messages.append({"role": "assistant", "content": message.get("content") or "",
                         "tool_calls": calls})
        for call in calls:
            name = call["function"]["name"]
            try:
                args = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_unparsed": call["function"].get("arguments")}
            stats["tool_calls"].append({"name": name, "args": args})
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(mock_tool(name, args))})
    return stats


def run_one(client, model, prompt):
    """Answer one prompt with one model, failing over to the backup if needed."""
    row = {"prompt_id": prompt["id"], "level": prompt["level"], "model": model,
           "served_by": model, "failover": False, "error": ""}
    try:
        stats = answer_question(client, model, prompt["question"])
    except ModelCallFailed as primary_error:
        backup = BACKUP_MODELS.get(model, DEFAULT_BACKUP)
        row["failover"] = True
        row["served_by"] = backup
        print(f"  failover: {model} failed ({primary_error}); trying {backup}")
        try:
            stats = answer_question(client, backup, prompt["question"])
        except ModelCallFailed as backup_error:
            row["error"] = f"primary: {primary_error} | backup: {backup_error}"[:500]
            row.update(correct="", tool_calls="", model_calls=0, latency_s="",
                       first_call_latency_s="", tokens_in=0, tokens_out=0, cost_usd=0.0,
                       providers="", finish_reason="", retries="", cut_off="")
            return row

    # A reply cut off by the output cap before calling any tool never made a
    # decision, so it is wrong, even where "no tool" was the expected answer.
    cut_off = stats["finish_reason"] == "length" and not stats["tool_calls"]
    correct = False if cut_off else matching.is_correct(stats["tool_calls"], prompt["expected"])
    row.update(
        correct=correct,
        cut_off=cut_off,
        tool_calls=json.dumps(stats["tool_calls"]),
        model_calls=stats["model_calls"],
        latency_s=round(stats["latency_s"], 3),
        first_call_latency_s=round(stats["first_call_latency_s"], 3),
        tokens_in=stats["tokens_in"],
        tokens_out=stats["tokens_out"],
        cost_usd=stats["cost_usd"],
        providers="|".join(sorted(stats["providers"])),
        finish_reason=stats["finish_reason"],
        retries=stats["retries"],
    )
    return row


def load_prompts(limit=None):
    lines = PROMPTS_FILE.read_text(encoding="utf-8").splitlines()
    prompts = [json.loads(line) for line in lines if line.strip()]
    return prompts[:limit] if limit else prompts


def main():
    # line_buffering: show each result as it happens, even when output goes to a file.
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    parser = argparse.ArgumentParser(description="Run the OpenRouteBench benchmark.")
    parser.add_argument("--models", help="comma separated model names (default: all 4)")
    parser.add_argument("--limit", type=int, help="only run the first N prompts")
    parser.add_argument("--budget", type=float, default=2.0, help="stop at this spend in USD")
    parser.add_argument("--out", default=str(REQUESTS_FILE), help="where to write the rows")
    args = parser.parse_args()

    models = args.models.split(",") if args.models else MODELS
    prompts = load_prompts(args.limit)
    run_date = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    headers = {"Authorization": f"Bearer {config.require_api_key()}"}

    print(f"Running {len(prompts)} prompts x {len(models)} models through {config.BASE_URL}")
    print(f"Budget: ${args.budget:.2f}\n")

    rows = []
    total_cost = 0.0
    stopped_early = False
    with httpx.Client(headers=headers, timeout=REQUEST_TIMEOUT_SECONDS) as client:
        for prompt in prompts:
            for model in models:
                row = run_one(client, model, prompt)
                row["run_date"] = run_date
                rows.append(row)
                total_cost += float(row["cost_usd"] or 0)
                mark = "ok " if row["correct"] is True else ("ERR" if row["error"] else "no ")
                print(f"{prompt['id']} {mark} {model:<28} {row['latency_s']}s  ${total_cost:.4f} total")
                if total_cost >= args.budget:
                    stopped_early = True
                    break
            if stopped_early:
                print(f"\nBudget of ${args.budget:.2f} reached, stopping early.")
                break

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nWrote {len(rows)} rows to {out}")
    print(f"Total cost of this run: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
