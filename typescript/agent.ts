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

// If a model fails (it is down, overloaded, renamed, or the request is refused),
// the question is rerouted to its backup. Same map as python/agent.py.
export const BACKUP_MODELS: Record<string, string> = {
  "deepseek/deepseek-v4-flash": "qwen/qwen3.6-plus",
  "qwen/qwen3.6-plus": "deepseek/deepseek-v4-flash",
  "moonshotai/kimi-k2.6": "deepseek/deepseek-v4-flash",
  "z-ai/glm-5.3": "deepseek/deepseek-v4-flash",
};
export const DEFAULT_BACKUP = "deepseek/deepseek-v4-flash"; // for any model not listed above

export function backupFor(modelName: string) {
  return BACKUP_MODELS[modelName] ?? DEFAULT_BACKUP;
}

/** A short reason for a failed call: the HTTP status if there is one. Never the error body. */
function failureReason(error: unknown) {
  // After its retries the AI SDK wraps the last error in a RetryError.
  const last = (error as { lastError?: unknown })?.lastError ?? error;
  const status = (last as { statusCode?: number })?.statusCode;
  return status ? String(status) : ((last as Error)?.name ?? "error");
}

/**
 * Run `attempt` on the model, and on its backup if the model fails.
 * Returns the result plus which model answered.
 */
export async function withFailover<T>(modelName: string, attempt: (model: string) => Promise<T>) {
  try {
    const result = await attempt(modelName);
    return { result, servedBy: modelName, failover: false, failedModelError: "" };
  } catch (error) {
    const backup = backupFor(modelName);
    if (backup === modelName) throw error;
    const result = await attempt(backup);
    return {
      result,
      servedBy: backup,
      failover: true,
      failedModelError: `${modelName} failed (${failureReason(error)})`,
    };
  }
}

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

function requireApiKey() {
  const apiKey = process.env.LLM_API_KEY;
  if (!apiKey) {
    throw new Error("LLM_API_KEY is not set. Copy .env.example to .env and add your key.");
  }
  return apiKey;
}

/** Create a chat model pointed at the configured gateway. */
function makeModel(modelName: string) {
  const apiKey = requireApiKey();
  const gateway = createOpenAICompatible({ name: "gateway", baseURL: BASE_URL, apiKey, includeUsage: true });
  return gateway(modelName);
}

/**
 * Answer one question, rerouting to a backup model if the first one fails.
 * Returns the answer, every tool call made, usage, and which model answered.
 */
export async function ask(question: string, modelName = DEFAULT_MODEL) {
  requireApiKey(); // a missing key is not a model failure: stop here, do not reroute
  const start = performance.now();
  const { result, ...served } = await withFailover(modelName, (model) => answerWith(question, model));
  return { ...result, ...served, latencyMs: Math.round(performance.now() - start) };
}

/** Run the tool calling loop on one model. Gateway errors are thrown. */
async function answerWith(question: string, modelName: string) {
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
    maxRetries: 1, // retry a failed call once, then reroute to the backup model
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
  console.log(`Model:  ${result.servedBy}`);
  if (result.failover) {
    console.log(`Note:   rerouted to the backup model because ${result.failedModelError}`);
  }
  for (const call of result.toolCalls) {
    console.log(`Tool:   ${call.name}(${JSON.stringify(call.args)})`);
  }
  console.log(`Answer: ${result.answer}`);
}

// Only run the command line when this file is run directly, not when imported.
if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  main();
}
