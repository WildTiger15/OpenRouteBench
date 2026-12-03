/**
 * The OpenRouteBench wallet agent, built with the Vercel AI SDK.
 * Same tools, same prompt and same settings as python/agent.py.
 *
 * It works with any OpenAI compatible gateway: the base URL, key and model all
 * come from environment variables (the same .env file the Python agent uses).
 *
 * Run from the typescript folder:
 *   npm run agent -- "What is the balance of 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045?"
 *   npm run agent -- --model qwen/qwen3.6-plus "What is the price of ETH?"
 */

import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import { createOpenAICompatible } from "@ai-sdk/openai-compatible";
import { generateText, isStepCount, tool } from "ai";
import dotenv from "dotenv";
import { z } from "zod";

import * as tools from "./tools.js"; // tsx and Vercel both map .js to the .ts file

// Load ../.env (the project root), so both agents share one config file.
dotenv.config({ path: fileURLToPath(new URL("../.env", import.meta.url)), quiet: true });

const BASE_URL = process.env.LLM_BASE_URL ?? "https://openrouter.ai/api/v1";
const DEFAULT_MODEL = process.env.LLM_MODEL ?? "deepseek/deepseek-v4-flash";

const SYSTEM_PROMPT =
  "You answer questions about public Ethereum mainnet wallets. " +
  "Use the tools to look up balances, recent transactions and token prices. " +
  "Never guess a number: if you need data, call a tool. " +
  "If the question does not need any data, answer directly without a tool. " +
  "Answer in short plain sentences. " +
  "You can only read public data: never ask for a private key or seed phrase.";

// Stop runaway loops: question, tool calls, answer is normally 2 or 3 steps.
const MAX_STEPS = 5;

// Cap each reply. Without a cap, OpenRouter reserves credit for the model's
// full output limit (often 65,536 tokens) and can refuse the call.
const MAX_OUTPUT_TOKENS = 1000;

/** Run a tool, sending errors back to the model as text instead of crashing. */
async function safely<T>(run: () => Promise<T>) {
  try {
    return await run();
  } catch (error) {
    if (error instanceof tools.ToolError) return { error: error.message };
    throw error;
  }
}

// Each tool has a description and a zod schema. The AI SDK turns them into
// the JSON schema the model sees, and validates the model's arguments.
const agentTools = {
  get_balance: tool({
    description: "Get the current ETH balance of an Ethereum mainnet wallet address.",
    inputSchema: z.object({
      address: z.string().describe("The wallet address, 0x followed by 40 hex characters."),
    }),
    execute: ({ address }) => safely(() => tools.getBalance(address)),
  }),
  get_recent_transactions: tool({
    description:
      "Get the most recent transactions of an Ethereum mainnet wallet address, newest first.",
    inputSchema: z.object({
      address: z.string().describe("The wallet address, 0x followed by 40 hex characters."),
      limit: z
        .number()
        .int()
        .optional()
        .describe("How many transactions to return, from 1 to 10. Defaults to 5."),
    }),
    execute: ({ address, limit }) => safely(() => tools.getRecentTransactions(address, limit)),
  }),
  get_token_price: tool({
    description: "Get the current price in US dollars of a cryptocurrency by its ticker symbol.",
    inputSchema: z.object({
      symbol: z.string().describe("The ticker symbol, for example ETH, BTC or USDC."),
    }),
    execute: ({ symbol }) => safely(() => tools.getTokenPrice(symbol)),
  }),
};

/** Create a chat model pointed at the configured gateway. */
function makeModel(modelName: string) {
  const apiKey = process.env.LLM_API_KEY;
  if (!apiKey) {
    throw new Error("LLM_API_KEY is not set. Copy .env.example to .env and add your key.");
  }
  const gateway = createOpenAICompatible({ name: "gateway", baseURL: BASE_URL, apiKey, includeUsage: true });
  return gateway(modelName);
}

/** Answer one question. Returns the answer, every tool call made, and usage. */
export async function ask(question: string, modelName = DEFAULT_MODEL) {
  const start = performance.now();
  // generateText runs the whole loop for us: model, tool calls, tool results,
  // model again, until the model answers in text or MAX_STEPS is reached.
  const result = await generateText({
    model: makeModel(modelName),
    system: SYSTEM_PROMPT,
    prompt: question,
    tools: agentTools,
    stopWhen: isStepCount(MAX_STEPS),
    temperature: 0,
    maxOutputTokens: MAX_OUTPUT_TOKENS,
  });

  const toolCalls = result.steps.flatMap((step) =>
    step.toolCalls.map((call) => ({ name: call.toolName, args: call.input })),
  );
  // OpenRouter reports what it charged for each model call in the raw usage.
  const costUsd = result.steps.reduce((sum, step) => {
    const raw = step.usage.raw as { cost?: number } | undefined;
    return sum + (raw?.cost ?? 0);
  }, 0);

  return {
    answer: result.text,
    toolCalls,
    latencyMs: Math.round(performance.now() - start),
    tokensIn: result.totalUsage.inputTokens ?? 0,
    tokensOut: result.totalUsage.outputTokens ?? 0,
    costUsd,
  };
}

async function main() {
  const { values, positionals } = parseArgs({
    options: { model: { type: "string" } },
    allowPositionals: true,
  });
  const question = positionals.join(" ");
  if (!question) {
    console.error('Usage: npm run agent -- [--model name] "your question"');
    process.exit(1);
  }

  const modelName = values.model ?? DEFAULT_MODEL;
  const result = await ask(question, modelName);
  console.log(`Model:  ${modelName}`);
  for (const call of result.toolCalls) {
    console.log(`Tool:   ${call.name}(${JSON.stringify(call.args)})`);
  }
  console.log(`Answer: ${result.answer}`);
}

// Only run the command line when this file is run directly, not when imported.
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  main();
}
