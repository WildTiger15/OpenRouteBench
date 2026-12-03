# Changelog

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
