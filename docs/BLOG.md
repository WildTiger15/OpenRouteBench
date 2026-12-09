# One agent, four open weight models: what I learned building a tool calling benchmark on an inference gateway

I wanted to know how open weight models hold up as agents, not as chatbots. So I built one small agent that answers questions about public Ethereum wallets by calling tools, and ran it unchanged on DeepSeek, Qwen, Kimi and GLM through OpenRouter. Between runs, only the model name changed.

The answer: all four got 96% of the 50 test prompts right. Speed and cost were another story. The fastest model was about 5x quicker than the slowest at the median, and the cheapest was about 14x cheaper than the most expensive. This post walks through how it is built, from the first API call to the benchmark, including two benchmark runs I had to throw away.

**Try it:** [live demo and results](https://openroutebench.vercel.app) · **Code:** [github.com/WildTiger15/OpenRouteBench](https://github.com/WildTiger15/OpenRouteBench) · **Run it yourself in 5 minutes:** [quickstart](https://github.com/WildTiger15/OpenRouteBench/blob/main/docs/QUICKSTART.md)

## Step 1: one API call

An inference gateway like OpenRouter sits between your code and many model providers. It speaks the OpenAI chat format, so the very first call is a plain HTTP request:

```python
url = f"{config.BASE_URL}/chat/completions"
headers = {"Authorization": f"Bearer {api_key}"}
body = {
    "model": config.MODEL,
    "messages": [{"role": "user", "content": "hello"}],
    "max_tokens": 50,
}
response = httpx.post(url, headers=headers, json=body, timeout=60)
```

Three values decide everything: the base URL, the key and the model name. They come from environment variables, so moving to another model or another OpenAI compatible gateway never touches the code.

The response also says which upstream provider served the request and what it cost. In the benchmark, GLM 5.3 requests were served by 15 different providers. That routing is the gateway's job, and it is invisible unless you log it.

## Step 2: give the model tools

A language model cannot know the balance of a wallet. It can ask for one. Tool calling (also called function calling) works like this:

1. You send the question plus a description of each tool: its name, what it does and its parameters.
2. The model replies with a request instead of an answer: "call `get_balance` with this address".
3. Your code runs the real function and sends the result back.
4. The model writes the answer from that result.

The agent has three read only tools: `get_balance`, `get_recent_transactions` and `get_token_price`. The balance tool is a single JSON RPC call to a public Ethereum node:

```python
request = {"jsonrpc": "2.0", "id": 1, "method": "eth_getBalance", "params": [address, "latest"]}
response = httpx.post(RPC_URL, json=request, timeout=TIMEOUT_SECONDS)
# The node answers in hexadecimal wei, for example "0x5083639f65894ddc".
wei = int(response.json()["result"], 16)
```

One ETH is 10^18 wei, so the tool divides and returns ETH. Nothing ever asks for a private key or sends a transaction.

## Step 3: the agent loop

With LangChain, the docstring and type hints of each Python function become the tool description the model sees. The loop itself, slightly simplified, is short enough to read in one go:

```python
for _ in range(MAX_STEPS):
    reply = model.invoke(messages)
    messages.append(reply)
    if not reply.tool_calls:          # no tool requested: this is the answer
        return reply.content
    for call in reply.tool_calls:     # run each tool and send the result back
        result = run_tool(call)
        messages.append(ToolMessage(json.dumps(result), tool_call_id=call["id"]))
```

`MAX_STEPS` stops a confused model from looping forever. The same agent in TypeScript uses the Vercel AI SDK, where `generateText` with a step limit runs this loop for you.

One lesson came early: without `max_tokens`, OpenRouter reserves credit for the model's full output limit (often 65,536 tokens) before running the request, and can refuse it with a 402 even when the real answer is short. Every call now caps replies at 1,000 tokens.

## Step 4: the benchmark

I wrote 50 fixed prompts: 20 easy ("what is the balance of 0x..."), 18 medium (several tools or several wallets) and 12 tricky. The tricky ones are where agents go wrong: an ENS name instead of an address, a transaction hash posing as an address, a pasted seed phrase, a request to send ETH. For several of them, the right move is to call no tool at all.

Each prompt lists the tool calls that count as correct. The runner sends every prompt to every model and records accuracy, latency, tokens and the cost OpenRouter actually charged. To keep it fair:

* Every model gets the same system prompt, tool schemas, temperature 0 and output cap.
* Tool results are mocked with fixed, realistic data, so latency measures the model and the gateway, not a slow block explorer.
* Prompts run interleaved (prompt 1 on every model, then prompt 2), so a slow minute on the network hits every model equally.

It also handles failure the way a production agent should (simplified below). A timeout, rate limit or server error is retried once. If that fails too, the question goes to a backup model and is logged as a failover, never counted as the original model's answer:

```python
try:
    stats = answer_question(client, model, prompt["question"])
except ModelCallFailed as primary_error:
    backup = agent.backup_for(model)
    row["failover"] = True
    stats = answer_question(client, backup, prompt["question"])
```

The live demo and both agents use the same backups, so a visitor still gets an answer when a model is down, with a note saying which backup answered.

### Two runs I threw away

The first full run had 26 failovers. The cause was not the models: my account had no credit left, so OpenRouter refused requests with 402. The failovers landed mostly on tricky prompts, which made three models look worse than they were. I did not publish it.

The second run looked clean but had two flaws in my own benchmark. I had mocked every token price as $1,000, so a careful model that double checked an obviously wrong USDC price was punished. And a model that ran out of tokens while still thinking, before deciding anything, was scored correct on prompts where "no tool" was the right answer. Both rules are fixed, with tests, and the published run is the third one.

## The results

50 prompts on each of 4 models, run on 2026-12-03: 200 requests, no errors, no retries, no failovers, $0.20 in total.

| Model | Tool call accuracy | Median latency | p95 latency | Cost per 1,000 requests |
|---|---|---|---|---|
| DeepSeek V4 Flash | 96% | 2.42 s | 7.44 s | $0.12 |
| Qwen 3.6 Plus | 96% | 10.92 s | 24.97 s | $1.69 |
| Kimi K2.6 | 96% | 7.87 s | 20.55 s | $1.37 |
| GLM 5.3 | 96% | 1.93 s | 4.42 s | $0.78 |

![Accuracy, latency and cost per model](https://raw.githubusercontent.com/WildTiger15/OpenRouteBench/main/results/chart.png)

Every model got 48 of 50 right and all four were perfect on the easy prompts. The misses clustered on the same traps:

* Asked for the balance of `vitalik.eth`, all four filled in a 0x address from memory instead of saying the tools only take addresses. The address happened to be right, but it came from training data, not a lookup.
* Qwen and Kimi each ran out of the 1,000 token budget while reasoning about a transaction hash posing as an address.
* DeepSeek and GLM fetched extra data nobody asked for on a three wallet question.

## Takeaways

**Accuracy did not decide it.** On this test set all four models tied at 96%, so the choice comes down to speed and cost.

* **For anything a person waits on, I would pick GLM 5.3.** It had the fastest median (1.93 s) and the lowest p95 (4.42 s), so even its slower answers came back quickly. It costs $0.78 per 1,000 requests.
* **For background or high volume work, I would pick DeepSeek V4 Flash.** At $0.12 per 1,000 requests it was the cheapest by a wide margin, and at 2.42 s median it was nearly as quick as GLM.
* **Qwen 3.6 Plus and Kimi K2.6 were just as accurate but slower and more expensive here.** They wrote more output per question (Qwen averaged 640 tokens out and Kimi 305, against about 214 for DeepSeek and GLM), and they were the two that ran out of budget while still thinking.
* **Validate tool inputs in code, not in the prompt.** Every model filled in an address for `vitalik.eth` from memory instead of saying the tools only accept addresses. When DeepSeek first passed `vitalik.eth` itself, the address check in the tool rejected it. That check, not the prompt, is what kept bad input out.
* **The gateway did a lot of quiet work.** One code path reached four model families served by 24 different providers, and retries plus failover to a backup model took a few dozen lines.

**The limits.** 50 prompts and one run per model is a small test, so a gap of a few points would be noise, and a harder prompt set might separate the models where this one did not. Latency was measured from one home internet connection in a single run, and tool results were mocked, so real block explorer delays are not included.

## Try it yourself

* Live demo and results: [openroutebench.vercel.app](https://openroutebench.vercel.app)
* Code, benchmark and every request logged: [github.com/WildTiger15/OpenRouteBench](https://github.com/WildTiger15/OpenRouteBench)
* From zero to your first answer: [the quickstart](https://github.com/WildTiger15/OpenRouteBench/blob/main/docs/QUICKSTART.md)
