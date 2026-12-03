"""Milestone 0 check: send "hello" to one model through the gateway.

This uses a plain HTTP request on purpose, so you can see exactly what an
OpenAI compatible API call looks like. Later files use LangChain, which sends
this same request for you.

Run from the project root:  python python/hello.py
"""

import sys
import time

import httpx

import config

# Windows consoles default to cp1252, which cannot print emoji or non Latin
# text that models often reply with. Force UTF-8 so printing never crashes.
sys.stdout.reconfigure(encoding="utf-8")


def say_hello():
    api_key = config.require_api_key()

    url = f"{config.BASE_URL}/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"}
    body = {
        "model": config.MODEL,
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 50,  # keep the test cheap
    }

    start = time.perf_counter()
    response = httpx.post(url, headers=headers, json=body, timeout=60)
    seconds = time.perf_counter() - start

    if response.status_code != 200:
        raise SystemExit(f"Request failed ({response.status_code}): {response.text}")

    data = response.json()
    answer = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})

    print(f"Gateway:  {config.BASE_URL}")
    print(f"Model:    {data.get('model', config.MODEL)}")
    # OpenRouter reports which upstream provider actually served the request.
    print(f"Provider: {data.get('provider', 'not reported')}")
    print(f"Answer:   {answer.strip()}")
    print(f"Latency:  {seconds:.2f} s")
    print(f"Tokens:   {usage.get('prompt_tokens')} in, {usage.get('completion_tokens')} out")
    if "cost" in usage:
        print(f"Cost:     ${usage['cost']:.8f}")


if __name__ == "__main__":
    say_hello()
