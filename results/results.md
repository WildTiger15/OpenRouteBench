# OpenRouteBench results

Run: 2026-12-03 01:33 UTC. 50 prompts per model, through OpenRouter. Total cost of the run: $0.1978.

| Model | Tool call accuracy | Median latency | p95 latency | Cost per 1,000 requests | Errors | Failovers |
|---|---|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 96.0% | 2.42 s | 7.44 s | $0.12 | 0.0% | 0.0% |
| qwen/qwen3.6-plus | 96.0% | 10.92 s | 24.97 s | $1.69 | 0.0% | 0.0% |
| moonshotai/kimi-k2.6 | 96.0% | 7.87 s | 20.55 s | $1.37 | 0.0% | 0.0% |
| z-ai/glm-5.3 | 96.0% | 1.93 s | 4.42 s | $0.78 | 0.0% | 0.0% |

## Accuracy by difficulty

| Model | Easy | Medium | Tricky | Cut off before deciding | Avg tokens in | Avg tokens out | Providers seen |
|---|---|---|---|---|---|---|---|
| deepseek/deepseek-v4-flash | 100.0% | 94.4% | 91.7% | 0 | 1426 | 214 | DeepInfra, Relace, StreamLake, Venice |
| qwen/qwen3.6-plus | 100.0% | 100.0% | 83.3% | 1 | 1372 | 640 | Alibaba |
| moonshotai/kimi-k2.6 | 100.0% | 100.0% | 83.3% | 1 | 794 | 305 | Chutes, CoreWeave, Crusoe, DeepInfra, Inceptron, Moonshot AI, SiliconFlow |
| z-ai/glm-5.3 | 100.0% | 94.4% | 91.7% | 0 | 1031 | 213 | Cloudflare, Cohere, Decart, Friendli, Inceptron, InferenceNet, Makora, Modal, ModelRun, Pearl Research, Relace, River, Tenstorrent, Together, Wafer |

![Results chart](chart.png)

## How these were measured

* Every model got the same system prompt, the same three tool schemas, temperature 0 and at most 1,000 output tokens per reply. Each model ran with its default settings on OpenRouter, including any built in reasoning.
* Tool results were mocked with fixed data, so latency measures the model and the gateway, not the blockchain APIs.
* Prompts ran in an interleaved order across models, one request at a time.
* Latency is the time for the whole question (every model call in the tool loop), measured from one home internet connection. Cost is what OpenRouter reported charging.
* Accuracy only counts questions the model answered itself. Errors and failovers are reported separately. A reply cut off by the 1,000 token cap before any tool call counts as wrong, even where no tool was expected, because the model never decided.
* Mocked prices are realistic fixed values (for example USDC at $1), so a careful model is not punished for distrusting impossible data.
* Per request data: [requests.csv](requests.csv). Matching rules: [bench/matching.py](../bench/matching.py).

Limits: 50 prompts is a small test set and one run per model, so a difference of a few points is within noise. Latency depends on the network and on which provider OpenRouter picked at that moment.
