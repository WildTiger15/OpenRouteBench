# OpenRouteBench

A small open source starter kit and public benchmark for tool calling agents on open weight models.

**Status:** work in progress. The Python and TypeScript agents work (milestones 1 and 2). See [CHANGELOG.md](CHANGELOG.md).

## What it will include

1. **A tool calling agent** that answers questions about a public crypto wallet (balance, recent transactions) by calling read only tools. It never asks for, stores or uses a private key, and it never sends a transaction.
2. **One agent, any gateway.** The same agent runs on any OpenAI or Anthropic compatible API by changing only the base URL, the API key and the model name. Templates for LangChain (Python) and the Vercel AI SDK (TypeScript).
3. **A benchmark** of open weight models (DeepSeek, Qwen, Kimi, GLM) through OpenRouter, measuring latency, cost per 1,000 requests and tool call accuracy on a fixed set of {N} prompts.
4. **Docs:** a quickstart, a tutorial blog post and a results table.

## Try the first call

```bash
cp .env.example .env          # then put your key in .env
pip install -r requirements.txt
python python/hello.py
```

## Ask the agent

```bash
python python/agent.py "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
python python/agent.py --model qwen/qwen3.6-plus "What were the last 3 transactions of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
```

The agent prints which tool it called and the answer. To use another model, pass `--model` or set `LLM_MODEL`. To use another gateway, set `LLM_BASE_URL` and `LLM_API_KEY`.

## The same agent in TypeScript (Vercel AI SDK)

Needs Node 20 or newer. It reads the same `.env` file as the Python agent.

```bash
cd typescript
npm install
npm run agent -- "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
```

Switch models with only an environment variable, no code change:

```bash
LLM_MODEL=qwen/qwen3.6-plus npm run agent -- "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
```

It uses `@ai-sdk/openai-compatible`, so any OpenAI compatible gateway works here too.

## Run the benchmark

```bash
python bench/run_bench.py --limit 2   # smoke test: 2 prompts, about 1 cent
python bench/run_bench.py             # all 50 prompts on 4 models, stops at $2
python bench/score.py                 # writes results/results.md, results.csv, chart.png
```

`run_bench.py` sends each of the 50 prompts in [bench/prompts.jsonl](bench/prompts.jsonl) to each model with the agent's exact prompt and tools, and records which tools it called, the latency, the tokens and the cost. Tool results are mocked, so the numbers measure the model and the gateway, not the blockchain APIs. A failed call is retried once, then the question fails over to a backup model and is logged as a failover. See [results/results.md](results/results.md) for the latest numbers and how they were measured.

## Data sources (all free, read only, no key needed)

| Tool | What it reads | Source |
|------|---------------|--------|
| `get_balance` | ETH balance of an address | [PublicNode](https://ethereum-rpc.publicnode.com) Ethereum mainnet JSON RPC (`eth_getBalance`). Override with `ETH_RPC_URL`. |
| `get_recent_transactions` | Latest transactions of an address | [Blockscout](https://eth.blockscout.com) explorer API |
| `get_token_price` | USD price of ETH, BTC, USDC and a few others | [CoinGecko](https://www.coingecko.com) public API |

The tools never ask for, store or use a private key or seed phrase, and never send a transaction.

## Run the tests

```bash
pytest                    # everything, including calls to the public APIs
pytest -m "not network"   # offline tests only

cd typescript
npm test                  # TypeScript tools, including public API calls
npm run test:offline      # offline tests only
```

## Background

New to gateways, tool calling or wallets? Start with the [primer](docs/PRIMER.md).

## License

MIT
