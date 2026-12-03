# Quickstart: from zero to your first answer in 5 minutes

You will clone the repo, set two environment variables and ask a tool calling agent about a real Ethereum wallet.

## What you need

* Python 3.11 or newer (`python --version`)
* Git
* An OpenRouter API key. Sign up at [openrouter.ai](https://openrouter.ai), add a few dollars of credit, and create a key at [openrouter.ai/keys](https://openrouter.ai/keys). One question costs well under a cent.

## 1. Clone and install (2 to 4 minutes)

```bash
git clone https://github.com/WildTiger15/OpenRouteBench.git
cd OpenRouteBench
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. Set two environment variables

| Variable | What to put there |
|---|---|
| `LLM_API_KEY` | your OpenRouter key (starts with `sk-or-`) |
| `LLM_MODEL` | the model to use, for example `deepseek/deepseek-v4-flash` |

The easiest way is a `.env` file, which git ignores so the key never gets committed:

```bash
cp .env.example .env               # Windows PowerShell: Copy-Item .env.example .env
```

Open `.env` and replace `sk-or-v1-your-key-here` with your key. `LLM_MODEL` is already set to DeepSeek V4 Flash, the cheapest model in the benchmark.

## 3. Ask a question

```bash
python python/agent.py "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
```

You should see something like this (the balance and the numbers change over time):

```
Model:  deepseek/deepseek-v4-flash
Tool:   get_balance({"address": "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"})
Answer: The balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 is 5.8016 ETH.
Took 2.02 s, 1517 tokens in, 157 out, cost $0.000169
```

The `Tool:` line is the interesting part. The model did not know the balance, so it asked the agent to call `get_balance`, the agent read the real number from a public Ethereum node, and the model wrote the answer from that.

## 4. Try more

```bash
# A question that needs two tools: the balance and the ETH price
python python/agent.py "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 in US dollars?"

# Another model, same code: only the name changes
python python/agent.py --model z-ai/glm-5.3 "What were the last 3 transactions of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"

# A question that needs no tool at all
python python/agent.py "What is a wallet address?"
```

## Use another gateway

Nothing in the code is tied to OpenRouter. Any OpenAI compatible endpoint works: set `LLM_BASE_URL` in `.env` to its base URL, and `LLM_API_KEY` and `LLM_MODEL` to that gateway's key and model name.

## Something went wrong?

| You see | What it means |
|---|---|
| `LLM_API_KEY is not set` | `.env` is missing or still has the placeholder. Run the command from the repo root. |
| `401` | The key is wrong or was deleted. Make a new one at openrouter.ai/keys. |
| `402` | The account is out of credit. Add a few dollars. |
| The answer says the address is not valid | Addresses start with `0x` and have 40 hexadecimal characters. ENS names like `vitalik.eth` are not supported. |
| The answer says the price service is busy | CoinGecko's free API allows only a few lookups a minute. Wait a minute and try again. |

## Next steps

* The same agent in TypeScript with the Vercel AI SDK: see [the README](../README.md#the-same-agent-in-typescript).
* Run the benchmark yourself: `python bench/run_bench.py --limit 2` costs about a cent.
* Read how it all works in plain words: [PRIMER.md](PRIMER.md).
