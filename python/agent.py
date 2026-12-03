"""A LangChain tool calling agent that answers questions about Ethereum wallets.

It works with any OpenAI compatible gateway: the base URL, key and model all
come from config.py, so switching models is one environment variable.

Run from the project root:
    python python/agent.py "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
    python python/agent.py --model qwen/qwen3.6-plus "What is the price of ETH?"
"""

import argparse
import json
import sys

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

import config
import tools

SYSTEM_PROMPT = (
    "You answer questions about public Ethereum mainnet wallets. "
    "Use the tools to look up balances, recent transactions and token prices. "
    "Never guess a number: if you need data, call a tool. "
    "If the question does not need any data, answer directly without a tool. "
    "Answer in short plain sentences. "
    "You can only read public data: never ask for a private key or seed phrase."
)

# Turn the plain functions into LangChain tools. The name, the docstring and
# the type hints become the JSON schema the model sees.
TOOLS = [
    tool(tools.get_balance, parse_docstring=True),
    tool(tools.get_recent_transactions, parse_docstring=True),
    tool(tools.get_token_price, parse_docstring=True),
]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}

# Stop runaway loops: question, tool calls, answer is normally 2 or 3 steps.
MAX_STEPS = 5

# Cap the length of each reply. Without a cap, OpenRouter reserves credit for
# the model's full output limit (often 65,536 tokens) and can refuse the call.
MAX_OUTPUT_TOKENS = 1000


def make_model(model_name=None):
    """Create a chat model pointed at the configured gateway."""
    return ChatOpenAI(
        model=model_name or config.MODEL,
        base_url=config.BASE_URL,
        api_key=config.require_api_key(),
        temperature=0,  # same question, same answer, as far as the model allows
        max_tokens=MAX_OUTPUT_TOKENS,
        timeout=60,
    )


def run_tool(tool_call):
    """Run one tool the model asked for. Errors go back to the model as text."""
    selected = TOOLS_BY_NAME.get(tool_call["name"])
    if selected is None:
        return {"error": f"Unknown tool {tool_call['name']}"}
    try:
        return selected.invoke(tool_call["args"])
    except tools.ToolError as error:
        return {"error": str(error)}


def ask(question, model_name=None):
    """Answer one question. Returns the answer and every tool call made."""
    model = make_model(model_name).bind_tools(TOOLS)
    messages = [SystemMessage(SYSTEM_PROMPT), HumanMessage(question)]
    tool_calls_made = []

    for _ in range(MAX_STEPS):
        reply = model.invoke(messages)
        messages.append(reply)

        # No tool calls means the model has written its final answer.
        if not reply.tool_calls:
            return {"answer": reply.content, "tool_calls": tool_calls_made}

        # Run each requested tool and send the result back to the model.
        for call in reply.tool_calls:
            result = run_tool(call)
            tool_calls_made.append({"name": call["name"], "args": call["args"]})
            messages.append(ToolMessage(json.dumps(result), tool_call_id=call["id"]))

    return {"answer": "Sorry, I could not finish in time.", "tool_calls": tool_calls_made}


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # see hello.py: Windows consoles

    parser = argparse.ArgumentParser(description="Ask a question about a wallet.")
    parser.add_argument("question")
    parser.add_argument("--model", help="model name, overrides LLM_MODEL")
    args = parser.parse_args()

    result = ask(args.question, args.model)
    print(f"Model:  {args.model or config.MODEL}")
    for call in result["tool_calls"]:
        print(f"Tool:   {call['name']}({json.dumps(call['args'])})")
    print(f"Answer: {result['answer']}")


if __name__ == "__main__":
    main()
