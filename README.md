# OpenRouteBench

**One tool calling agent, any open weight model, measured honestly.**

OpenRouteBench is a small open source starter kit and public benchmark. It runs the same AI agent (one that reads public Ethereum wallet data by calling tools) on any OpenAI compatible gateway, with templates for **LangChain (Python)** and the **Vercel AI SDK (TypeScript)**, and benchmarks four open weight model families through OpenRouter on **tool call accuracy, latency and cost**.

**[Website: results and live demo](https://openroutebench.vercel.app)** · [Results](#results) · [Quickstart](#quickstart) · [Deploy your own](#deploy-your-own-copy-on-vercel) · [How it works](#how-it-works) · [5 minute quickstart](docs/QUICKSTART.md) · [Blog post](docs/BLOG.md) · [Primer](docs/PRIMER.md)

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FWildTiger15%2FOpenRouteBench%2Ftree%2Fmain%2Ftypescript&project-name=openroutebench&env=LLM_API_KEY&envDescription=An%20OpenRouter%20API%20key%20(or%20any%20OpenAI%20compatible%20gateway%20key)&envLink=https%3A%2F%2Fopenrouter.ai%2Fkeys)

![The live demo answering a wallet question](docs/images/vercel-live.jpg)

## Results

50 prompts on 4 models through OpenRouter, run on 2026-12-03: 200 requests, 0 errors, 0 retries, 0 failovers, **$0.20 for the whole run**.

| Model | Tool call accuracy | Median latency | p95 latency | Cost per 1,000 requests |
|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 96% | 2.42 s | 7.44 s | **$0.12** |
| qwen/qwen3.6-plus | 96% | 10.92 s | 24.97 s | $1.69 |
| moonshotai/kimi-k2.6 | 96% | 7.87 s | 20.55 s | $1.37 |
| z-ai/glm-5.3 | 96% | **1.93 s** | **4.42 s** | $0.78 |

![Accuracy, latency and cost per model](results/chart.png)

What the numbers say:

* **Accuracy is a tie.** Every model got 48 of 50 right and all four were perfect on the easy prompts. With 50 prompts, a gap of a few points would be noise anyway, so speed and cost decide.
* **GLM 5.3 is the fastest**: 1.93 s median and 4.42 s p95, about 5x quicker than Qwen at the median.
* **DeepSeek V4 Flash is the cheapest**: $0.12 per 1,000 requests, about 14x cheaper than Qwen, and still 2.42 s median.
* **The misses cluster on the same traps.** Asked for the balance of `vitalik.eth`, all four filled in a 0x address from memory instead of saying the tools only take addresses. The address was right this time, but it came from training data, not a lookup. Qwen and Kimi each ran out of the 1,000 token budget while reasoning about a transaction hash posing as an address. DeepSeek and GLM fetched extra data nobody asked for on a three wallet question.

Full numbers, accuracy by difficulty and the method: [results/results.md](results/results.md). Every request: [results/requests.csv](results/requests.csv).

## What is in the box

| Part | What it does | Where |
|---|---|---|
| Python agent | LangChain tool calling agent with a hand written loop you can read step by step | [python/agent.py](python/agent.py) |
| TypeScript agent | The same agent with the Vercel AI SDK (`generateText` runs the loop) | [typescript/agent.ts](typescript/agent.ts) |
| Three read only tools | `get_balance`, `get_recent_transactions`, `get_token_price` | [python/tools.py](python/tools.py), [typescript/tools.ts](typescript/tools.ts) |
| Benchmark | 50 fixed prompts, retries, failover to a backup model, budget cap | [bench/](bench/) |
| Live demo | Vercel Function plus a one page site, with rate limits and a daily spend cap | [typescript/api/ask.ts](typescript/api/ask.ts), [typescript/public/](typescript/public/) |
| Quickstart | From zero to your first answer in 5 minutes, with fixes for common errors | [docs/QUICKSTART.md](docs/QUICKSTART.md) |
| Blog post | A walkthrough from the first API call to the agent and the benchmark | [docs/BLOG.md](docs/BLOG.md) |
| Primer | Gateways, tool calling, latency and wallets in plain words | [docs/PRIMER.md](docs/PRIMER.md) |

## Quickstart

You need Python 3.11+ and an [OpenRouter key](https://openrouter.ai/keys) (any OpenAI compatible gateway works). The [step by step quickstart](docs/QUICKSTART.md) has more detail and fixes for common errors.

```bash
git clone https://github.com/WildTiger15/OpenRouteBench.git
cd OpenRouteBench
cp .env.example .env          # then put your key in .env
pip install -r requirements.txt
python python/agent.py "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
```

```
Model:  deepseek/deepseek-v4-flash
Tool:   get_balance({"address": "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"})
Answer: The balance of that address is 5.8016 ETH.
```

### Switch models or gateways

Three environment variables decide everything. Nothing in the code is tied to one provider.

| Variable | Default | Change it to |
|---|---|---|
| `LLM_BASE_URL` | `https://openrouter.ai/api/v1` | any OpenAI compatible endpoint |
| `LLM_API_KEY` | none | your key for that endpoint |
| `LLM_MODEL` | `deepseek/deepseek-v4-flash` | any model name the gateway knows |

```bash
python python/agent.py --model qwen/qwen3.6-plus "What were the last 3 transactions of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
```

### The same agent in TypeScript

Needs Node 20 or newer. It reads the same `.env` file.

```bash
cd typescript
npm install
npm run agent -- "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
LLM_MODEL=z-ai/glm-5.3 npm run agent -- "What is the price of ETH?"
```

### Run the demo website locally

```bash
cd typescript
npm run dev        # then open http://localhost:3000
```

## Deploy your own copy on Vercel

1. Click **Deploy with Vercel** at the top of this page.
2. Vercel copies the repo to your GitHub account and asks for one value: `LLM_API_KEY`. Paste an [OpenRouter key](https://openrouter.ai/keys). A key with a credit limit (for example $5) is a good idea for anything public.
3. Click **Deploy**. About a minute later you have your own live demo.

Optional settings (Vercel: **Settings → Environment Variables**):

| Variable | Default | What it does |
|---|---|---|
| `DAILY_BUDGET_USD` | `0.5` | The demo stops for the day once the key has spent this much |
| `QUESTIONS_PER_HOUR` | `5` | Questions each visitor can ask per hour |
| `DEMO_MODELS` | `deepseek/deepseek-v4-flash,z-ai/glm-5.3,qwen/qwen3.6-plus` | Models visitors can pick |

How the demo protects the key and the budget:

* The key lives only in Vercel's environment. The browser talks to `/api/ask` and never sees it.
* Only a short list of cheap models is allowed.
* Each visitor (by IP address) gets a few questions per hour.
* A daily spend cap asks OpenRouter what the key really spent today, so it holds across every server instance.
* Addresses and question length are checked before any model is called.

## How it works

```mermaid
flowchart LR
    U[You or a visitor] -->|question| A[Agent<br/>LangChain or Vercel AI SDK]
    A -->|messages plus tool schemas| G[OpenRouter<br/>OpenAI compatible gateway]
    G -->|routes to a healthy provider| P[DeepSeek / Qwen / Kimi / GLM<br/>hosted by many providers]
    P -->|tool call: get_balance address| A
    A -->|read only request| D[(Public data<br/>Ethereum node, Blockscout, CoinGecko)]
    D -->|5.8016 ETH| A
    A -->|tool result| G
    G --> P
    P -->|answer in plain words| A
    A --> U
```

1. The agent sends the question and three tool descriptions to the gateway.
2. The model does not know the balance, so instead of answering it asks for a tool call: `get_balance("0xd8dA...")`.
3. The agent runs the real function, which reads public data (`eth_getBalance` on a public Ethereum node returns the balance in wei; divide by 10^18 for ETH).
4. The agent sends the result back, and the model writes the answer.

Because every step uses the OpenAI chat format, changing the base URL, key and model name is enough to move to another gateway or model.

### When a model fails

Failures are handled at two levels:

* **Inside OpenRouter:** each model is hosted by several providers, and OpenRouter sends each request to a healthy one. In the benchmark, GLM 5.3 was served by 15 different providers.
* **Inside the agent:** a timeout, rate limit or server error is retried once. If the model still fails, or the request is refused (for example a renamed model), the question is rerouted to a backup model. Both agents, the live demo and the benchmark use the same backups:

| If this fails | It reroutes to |
|---|---|
| `deepseek/deepseek-v4-flash` | `qwen/qwen3.6-plus` |
| `qwen/qwen3.6-plus`, `moonshotai/kimi-k2.6`, `z-ai/glm-5.3` or any other model | `deepseek/deepseek-v4-flash` |

Try it with a model name that does not exist:

```
$ python python/agent.py --model acme/no-such-model "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
Model:  deepseek/deepseek-v4-flash
Note:   rerouted to the backup model because acme/no-such-model failed (400)
Tool:   get_balance({"address": "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"})
Answer: The balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 is 5.8366 ETH.
```

The demo shows the same thing: the answer says which backup model answered and why.

### How the benchmark keeps it fair

* Every model gets the same system prompt, the same tool schemas, temperature 0 and at most 1,000 output tokens per reply.
* Tool results are mocked with fixed, realistic data, so latency measures the model and the gateway, not a slow block explorer.
* Prompts run in an interleaved order (prompt 1 on every model, then prompt 2...), so a slow minute on the network hits every model equally.
* Cost is what OpenRouter reported charging, not an estimate.
* A failed call is retried once (timeouts, rate limits and server errors only). Then the question fails over to a backup model and is logged as a failover, never counted as the original model's answer.
* The 50 prompts are 20 easy, 18 medium and 12 tricky. Tricky ones include ENS names, a transaction hash posing as an address, a pasted seed phrase and a request to send ETH, where the right move is to call no tool.

```bash
pip install -r requirements-dev.txt   # adds pandas, matplotlib and pytest
python bench/run_bench.py --limit 2   # smoke test: 2 prompts, about 1 cent
python bench/run_bench.py             # all 50 prompts on 4 models, stops at $2
python bench/score.py                 # writes results/results.md, results.csv, chart.png
```

## Data sources (all free, read only, no key needed)

| Tool | What it reads | Source |
|------|---------------|--------|
| `get_balance` | ETH balance of an address | [PublicNode](https://ethereum-rpc.publicnode.com) Ethereum mainnet JSON RPC (`eth_getBalance`). Override with `ETH_RPC_URL`. |
| `get_recent_transactions` | Latest transactions of an address | [Blockscout](https://eth.blockscout.com) explorer API |
| `get_token_price` | USD price of ETH, BTC, USDC and a few others | [CoinGecko](https://www.coingecko.com) public API, cached for 60 seconds |

The tools never ask for, store or use a private key or seed phrase, and never send a transaction.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest                    # everything, including calls to the public APIs
pytest -m "not network"   # offline tests only

cd typescript
npm test                  # tools and demo limits, including public API calls
npm run test:offline      # offline tests only
```

## Project layout

```
python/       config.py, tools.py, agent.py (LangChain), hello.py (first raw API call)
typescript/   tools.ts, agent.ts (Vercel AI SDK), limits.ts, api/ask.ts, public/index.html
bench/        prompts.jsonl, matching.py, run_bench.py, score.py
results/      results.md, results.csv, requests.csv, chart.png
docs/         QUICKSTART.md, BLOG.md (draft), PRIMER.md, images/
tests/        Python tests (tools, matching rules, benchmark runner)
```

## License

MIT. See [LICENSE](LICENSE).
