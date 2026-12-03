# Changelog

## Milestone 4: the website (2026-12-03)

* The website is the Vercel app at https://openroutebench.vercel.app, not a separate Render service. It shows the results table (read from results/results.csv on GitHub, best value in each column in bold), the chart, the main findings and links, above the live demo.
* The demo keeps its safety rules: the key stays on the server, 5 questions per hour per visitor, a daily spend cap read from OpenRouter and three cheap models only. Locally the cap refused a question once the key had spent $0.59 that day, as intended.
* python/agent.py: ask() now returns latency, tokens and cost, and the command line prints them.
* A FastAPI site for Render was built and tested, then dropped to keep one host. It is in the git history (commits 5823e26 to f4c0c20) if it is ever needed.

## Milestone 3: the benchmark and the live demo (2026-12-03)

* bench/prompts.jsonl: 50 fixed prompts (20 easy, 18 medium, 12 tricky), each with the tool call sets that count as correct.
* bench/matching.py: matching rules (order and case ignored, missing limit means 5, no tool is a valid answer).
* bench/run_bench.py: runs every prompt on every model in an interleaved order with mocked tool results, one retry on retryable errors, failover to a backup model, a $2 budget cap and the real cost from OpenRouter.
* bench/score.py: accuracy by level, median and p95 latency, cost per 1,000 requests, and a three panel chart.
* Results (2026-12-03, 200 requests, $0.1978): all four models scored 96%. GLM 5.3 was fastest (1.93 s median), DeepSeek V4 Flash was cheapest ($0.12 per 1,000 requests). No errors, retries or failovers.
* Two runs were thrown away and their flaws fixed: an empty credit balance caused 402 failovers, and flat mock prices plus cut off replies scored as correct skewed accuracy.
* Live demo on Vercel (https://openroutebench.vercel.app): typescript/api/ask.ts plus a one page site, with a server side key, 5 questions per hour per visitor, a daily spend cap read from OpenRouter, and a short model allowlist. npm run dev runs the same thing locally.
* Price lookups are cached for 60 s in both languages after CoinGecko rate limits broke a test.

## Milestone 2: the TypeScript template (2026-12-02)

* typescript/tools.ts: the three read only tools ported from Python, same sources and errors. BigInt keeps wei exact.
* typescript/agent.ts: Vercel AI SDK agent (generateText with a step limit) using @ai-sdk/openai-compatible. Same prompt, settings and .env as the Python agent.
* typescript/tools.test.ts: 8 tests with the Node test runner; npm run test:offline skips network calls.
* Verified: the balance question works on deepseek/deepseek-v4-flash, and on qwen/qwen3.6-plus by changing only LLM_MODEL.

## Milestone 1: the Python agent (2026-12-02)

* python/tools.py: three read only tools. get_balance (PublicNode JSON RPC), get_recent_transactions (Blockscout), get_token_price (CoinGecko). Clear errors for bad addresses, ENS names and unknown symbols.
* python/agent.py: LangChain tool calling agent. Model, base URL and key come from config, so switching models is one flag.
* tests/test_tools.py: 16 tests, offline checks plus network tests against a known public address.
* Verified: the balance question works on deepseek/deepseek-v4-flash and qwen/qwen3.6-plus.
* Output capped at 1000 tokens per reply after OpenRouter refused an uncapped call (402).

## Milestone 0: primer and setup (2026-12-02)

* Plain language primer in docs/PRIMER.md.
* Repo basics: README stub, .env.example, .gitignore, MIT license.
* Gateway settings (base URL, model, key) read from environment variables.
* python/hello.py makes one OpenAI compatible call through OpenRouter. First real run: deepseek/deepseek-v4-flash answered "hello" through the DeepInfra provider.
