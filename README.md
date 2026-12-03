# OpenRouteBench

A small open source starter kit and public benchmark for tool calling agents on open weight models.

**Status:** work in progress. Milestone 0 (setup) is underway. See [CHANGELOG.md](CHANGELOG.md).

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

## Background

New to gateways, tool calling or wallets? Start with the [primer](docs/PRIMER.md).

## License

MIT
