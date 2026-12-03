# Project Plan: OpenRouteBench

## What this is (read first)

OpenRouteBench is a small open source starter kit plus a public benchmark, built to show developer relations skills for an AI inference gateway (a service that gives developers one OpenAI and Anthropic compatible API and routes requests to the cheapest healthy provider of open weight models).

1. **A tool calling agent** that answers questions about a crypto wallet ("what is this wallet's balance?", "what were its last 5 transactions?") by calling tools that read a public blockchain endpoint. Read only, no private keys, no transactions sent.
2. **The same agent runs on any OpenAI or Anthropic compatible API** by changing only the base URL, API key and model name. Templates for **LangChain (Python)** and the **Vercel AI SDK (TypeScript)**.
3. **A benchmark** of open weight models (DeepSeek, Qwen, Kimi, GLM) through OpenRouter on latency, cost per 1,000 requests and tool call accuracy over a fixed 50 prompt test set, with retries and failover to a backup provider.
4. **Developer content:** a quickstart, a blog post tutorial (first API call to deployed agent), a results table, and a short demo video.

Repository: https://github.com/WildTiger15/OpenRouteBench.git (already created and public). Clone it and do all work there; push after each milestone.

Website: a public site on Render that shows the results table and chart, links to the quickstart and blog, and has a small live demo where a visitor picks a model and asks a wallet question.

Deadline: the application closes December 7, 2026 at 10:00 AM. Milestones 0 to 5 must be done and public before then.

## Ground rules for Claude Code (follow strictly)

* Ship the minimum public version first (milestones 0 to 5) by December 6, then improve. After each milestone, run it, show me the output, and wait for me to say continue.
* Never invent numbers. Every benchmark number (latency, cost, accuracy, number of prompts) must come from a real run and be written to results/results.md and a results.csv. Use placeholders in curly braces until then.
* Read only blockchain access. Never ask for, store or use a private key or seed phrase. Use a free public endpoint (for example a public Base or Ethereum mainnet RPC, or a free block explorer API) and say which in the README.
* Never commit API keys. Read them from environment variables and provide .env.example.
* Keep costs tiny: cap the benchmark spend (for example under $5) and print the total cost at the end of each run.
* Keep code simple and readable: plain variable names, small functions, short comments. The examples are meant for other developers to copy, so clarity beats cleverness.
* No hyphens in prose I write (README, blog), except "co-op".
* I will be asked about this in an interview. After each milestone, explain every file in plain words: what an OpenAI compatible API is, base URLs, tool calling, how routing and failover work, how I measured latency and cost fairly, and how a wallet balance is read from the chain.
* Commit and push to https://github.com/WildTiger15/OpenRouteBench throughout every milestone, following the commit rules below. The repo is public.
* The live demo must protect my API key and budget: the key stays on the server only, rate limit each visitor (for example 5 questions per hour per IP address), cap total daily spend, and only allow a short list of cheap models.

## Commit rules (follow strictly)

The commit history is part of the portfolio, so it must show real, steady progress.

* Commit small and often: one logical change per commit (for example "add get_balance tool", then "add tests for get_balance", then "handle invalid addresses"). Never one giant commit per milestone. Aim for roughly 4 to 10 commits per milestone.
* Every commit must leave the project working: run the tests before committing.
* Use clear commit messages in this format: `type(scope): short summary`, where type is one of feat, fix, test, docs, refactor, chore, bench, ci. Example: `feat(agent): add LangChain tool calling agent with OpenRouter config`. Add a short body explaining why when the change is not obvious.
* Commit benchmark results separately from code, with the run date, models and prompt count in the message (for example `bench(results): run 50 prompts on 4 models, 2026-12-05`).
* Never commit secrets, .env files, large raw logs or anything over a few MB. Keep .gitignore up to date.
* Push to GitHub after every commit or at least after every few commits, so progress is visible.
* At the end of each milestone: make a final commit `chore(milestone): complete milestone N`, create a git tag `milestone-N` (for example `milestone-1`), push the tag, and add a short entry to CHANGELOG.md saying what was finished.
* After each milestone, show me `git log --oneline` for that milestone so I can review the commits.

## Tech stack

* Python 3.11+: LangChain (langchain-openai), httpx, pandas for results.
* TypeScript: Vercel AI SDK with the OpenAI compatible provider, Node 20.
* OpenRouter as the gateway for open weight models (one API key, OpenAI compatible).
* Public blockchain data: web3.py or a plain JSON RPC call for balances; a free explorer API for recent transactions.
* GitHub Actions: runs unit tests and a small smoke test (2 prompts) on every push, without secrets where possible.

## Folder structure

```
openroutebench/
  OpenRouteBench.md  README.md  CHANGELOG.md  .env.example  .gitignore  LICENSE
  python/
    agent.py          the LangChain tool calling agent
    tools.py          get_balance, get_recent_transactions, get_token_price (read only)
    config.py         base URL, model name, keys from environment
  typescript/
    agent.ts          the same agent with the Vercel AI SDK
  bench/
    prompts.jsonl     50 fixed test prompts with the expected tool and arguments
    run_bench.py      runs every model on every prompt, with retries and failover
    score.py          tool call accuracy, latency (median and p95), cost per 1,000 requests
  results/
    results.md  results.csv  chart.png
  docs/
    QUICKSTART.md     from zero to first answer in under 5 minutes
    BLOG.md           the tutorial post
  tests/
  web/
    app.py            small FastAPI server: serves the site and a /ask endpoint for the live demo
    static/           index.html (results table, chart, links), demo.html, style.css
  render.yaml         Render blueprint for the web service
  .github/workflows/ci.yml
```

## Milestones

### Milestone 0: primer and setup (2 hours)
* One page plain language primer: what an inference gateway is, OpenAI compatible APIs and why changing the base URL is enough, tool calling (function calling), open weight models (DeepSeek, Qwen, Kimi, GLM), what latency, time to first token and p95 mean, how cost per token works, and basics of wallets, addresses, balances and transactions on a blockchain.
* Create the repo, .env.example and README stub. Get an OpenRouter key working with one test call.
* Done when: one model answers "hello" through OpenRouter and the primer exists.

### Milestone 1: the Python agent (MVP)
* tools.py: get_balance(address), get_recent_transactions(address, limit), get_token_price(symbol). Read only, with clear errors for bad addresses.
* agent.py: LangChain agent that picks the right tool and answers in plain words. Model and base URL come from config, so switching models is one line.
* Tests for each tool with a known public address.
* Done when: "What is the balance of <address>?" works on 2 different models.

### Milestone 2: the TypeScript template (MVP)
* agent.ts with the Vercel AI SDK and the same three tools.
* Done when: the same question works in TypeScript with only the environment variables changed.

### Milestone 3: the benchmark (MVP)
* prompts.jsonl: 50 prompts across easy, medium and tricky cases, each with the expected tool and arguments (including a few where no tool should be called).
* run_bench.py: run each model on each prompt; record latency, tokens in and out, cost, and whether the tool call matched. Retry once on errors, then fail over to a backup model and log it.
* score.py: per model, tool call accuracy, median and p95 latency, cost per 1,000 requests, error and failover rate. Write results.md, results.csv and a simple chart.
* Done when: results.md has real numbers for 4 models.

### Milestone 4: Render website (MVP, before December 6)
* web/app.py: a small FastAPI app that serves a clean one page site: what OpenRouteBench is, the results table and chart from results/, links to the GitHub repo, quickstart and blog, and a "Try it" demo box.
* The demo: the visitor pastes a public wallet address, picks one of 2 or 3 cheap models, asks a question, and sees the answer, which tool was called, and the latency and cost of that request.
* Safety: API key only in Render environment variables, per visitor rate limit, daily spend cap, input checks on the address, and a friendly message when limits are hit.
* render.yaml blueprint so the service deploys from the GitHub repo. Use Render's free tier if possible and say in the README that the first load can be slow when it wakes up.
* Done when: the site is live at a public onrender.com address, the demo works, and the link is in the README.

### Milestone 5: docs and publish (MVP, before December 6)
* QUICKSTART.md: clone, set two environment variables, run one command, get an answer.
* BLOG.md: a tutorial that walks from the first API call to a working agent and the benchmark, with honest takeaways (which model I would pick for what, and the limits of a 50 prompt test).
* README: what it is, quickstart, results table, chart, how to swap in any OpenAI compatible gateway.
* Record a 60 to 90 second demo video and link it.
* Publish the blog on dev.to or Medium and post a short summary on LinkedIn.
* Done when: the repo, blog and video are public and a stranger can run it in 5 minutes.

### Milestone 6: polish (after applying)
* CI with GitHub Actions (tests plus a 2 prompt smoke test).
* A third template (CrewAI or LlamaIndex).
* A deploy guide (for example on Render or Vercel).

## Resume lines to fill (from results only, never guess)

* Built an open source starter kit that runs the same tool calling agent (reads wallet balances and transactions from a public blockchain endpoint) on any OpenAI or Anthropic compatible API, with templates for LangChain and the Vercel AI SDK
* Benchmarked DeepSeek, Qwen, Kimi and GLM through OpenRouter on latency, cost per 1,000 requests and tool call accuracy over a fixed {N} prompt test set ({best model} reached {A}% tool call accuracy at {C} per 1,000 requests), with retries and failover to a backup provider
* Wrote a step by step quickstart and blog post (from first API call to a deployed agent) and a short demo video, all public

## Cut order if time runs out before December 7

Cut in this order and tell me what was cut so I do not claim it: the demo video, the live demo box on the website (keep the results site), the TypeScript template (keep Python), the failover logic (keep retries), get_token_price. Never cut the Python agent, the benchmark with real numbers, the quickstart or the public repo.

## Things I must do myself

* Create the OpenRouter account and add a few dollars of credit.
* Create the Render account, connect the GitHub repo, and add the API key as an environment variable.
* Run the benchmark and check that the numbers make sense.
* Write the blog post's opening and takeaways in my own words.
* Be able to explain every number and every design choice without notes.
