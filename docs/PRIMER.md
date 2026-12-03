# Primer: the ideas behind OpenRouteBench

One page, plain words. Read this first if any term in the README is new.

## 1. What an inference gateway is

An AI model runs on someone's GPUs. Many companies host the same open model (for example DeepSeek), each at a different price and speed, and any of them can be slow or down at a given moment.

An **inference gateway** sits in front of all of them. You send one request to one address with one API key. The gateway picks a provider (usually the cheapest healthy one), forwards your request, and sends back the answer. If a provider fails, it can retry on another one. OpenRouter is an example: one key gives you hundreds of models from dozens of providers.

## 2. OpenAI compatible APIs, and why the base URL is enough

OpenAI's chat API became the shared format that almost everyone copies. A request is a POST to `{base URL}/chat/completions` with a JSON body like:

```json
{ "model": "deepseek/deepseek-v4-flash",
  "messages": [{ "role": "user", "content": "hello" }] }
```

and a header `Authorization: Bearer {API key}`.

An API is **OpenAI compatible** when it accepts exactly that shape and answers in exactly OpenAI's shape. So the code does not care who is on the other end. To switch from OpenAI to OpenRouter (or any other compatible gateway) you change three values:

| Setting  | OpenAI example              | OpenRouter example              |
|----------|-----------------------------|---------------------------------|
| base URL | `https://api.openai.com/v1` | `https://openrouter.ai/api/v1`  |
| API key  | `sk-...`                    | `sk-or-v1-...`                  |
| model    | `gpt-...`                   | `deepseek/deepseek-v4-flash`    |

Anthropic has its own format (the Messages API). Many gateways accept both formats, which is why this project says "OpenAI or Anthropic compatible".

## 3. Tool calling (function calling)

A model only produces text. It cannot look up a wallet balance by itself. **Tool calling** lets it ask your code to do that:

1. You send the question plus a list of tools, each with a name, a description and a JSON schema for its arguments (for example `get_balance(address)`).
2. Instead of answering, the model replies with a **tool call**: "please run `get_balance` with `address = 0xabc...`".
3. Your code runs the real function and sends the result back as a new message.
4. The model reads the result and writes the final answer in plain words.

The model decides *whether* to call a tool, *which* one, and *with what arguments*. Getting those three right is what this project calls **tool call accuracy**.

## 4. Open weight models

An **open weight** model is one whose trained weights are published, so anyone can host it. That is why many providers can sell the same model and why a gateway can shop around for price. This project tests four families:

* **DeepSeek** (DeepSeek, China)
* **Qwen** (Alibaba)
* **Kimi** (Moonshot AI)
* **GLM** (Zhipu, listed as z ai on OpenRouter)

## 5. Measuring speed

* **Latency:** time from sending the request to having the full answer.
* **Time to first token (TTFT):** time until the first piece of the answer arrives when streaming. It is what a user feels as "it started responding".
* **Median (p50):** half of the requests were faster than this. It is the typical case.
* **p95:** 95 out of 100 requests were faster than this. It shows the slow tail, which is what makes users give up.

Fair measuring means: same prompts for every model, same machine and network, same settings, timing the whole round trip, and reporting both median and p95 instead of a single lucky run.

## 6. How cost per token works

Models read and write **tokens** (pieces of words, roughly 3 to 4 characters of English each). Providers charge a price per million input tokens and a different, usually higher, price per million output tokens:

```
cost of one request = input tokens × input price + output tokens × output price
```

Tool calling adds tokens, because the tool descriptions and tool results are sent as input. **Cost per 1,000 requests** is the average cost of one request in the benchmark, times 1,000. It is easier to compare than tiny per request numbers.

## 7. Wallets, addresses, balances and transactions

* A **blockchain** (for example Ethereum, or Base, which runs on top of it) is a public shared ledger. Anyone can read it.
* An **address** is a public account id, like `0x` followed by 40 hexadecimal characters. Knowing an address lets you read its balance and history. It does not let you move funds.
* A **private key** (or the **seed phrase** it comes from) is what signs transactions and moves funds. This project never asks for one, never stores one and never sends transactions. Everything is read only.
* A **balance** is stored on chain in the smallest unit, **wei**: 1 ETH = 1,000,000,000,000,000,000 wei (10 to the 18th). You read it with a JSON RPC call named `eth_getBalance` sent to a public node, then divide by 10 to the 18th.
* A **transaction** moves value from one address to another. Nodes are not built to answer "list the last 5 transactions for this address", so for history we use a free **block explorer API**, a service that indexes the chain by address.
