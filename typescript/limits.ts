/**
 * Safety rules for the public demo, so strangers cannot drain the API key.
 *
 * 1. Only a short list of cheap models is allowed.
 * 2. Each visitor (by IP address) gets a few questions per hour.
 * 3. The whole demo stops for the day once the key has spent DAILY_BUDGET_USD.
 * 4. Inputs are checked and kept short before any model is called.
 *
 * The API key itself never leaves the server: the browser only talks to /api/ask.
 */

import { checkAddress, ToolError } from "./tools.js";

// Cheap models from the benchmark. Override with DEMO_MODELS="a,b,c".
export const ALLOWED_MODELS = (
  process.env.DEMO_MODELS ?? "deepseek/deepseek-v4-flash,z-ai/glm-5.3,qwen/qwen3.6-plus"
).split(",");

export const QUESTIONS_PER_HOUR = Number(process.env.QUESTIONS_PER_HOUR ?? 5);
export const DAILY_BUDGET_USD = Number(process.env.DAILY_BUDGET_USD ?? 0.5);
export const MAX_QUESTION_LENGTH = 300;

const HOUR_MS = 60 * 60 * 1000;

/** A limit was hit or the input was bad. `status` is the HTTP status to return. */
export class LimitError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

// ---- 1 and 4: check what the visitor sent ----

export function checkInput(body: unknown) {
  const { question, address, model } = (body ?? {}) as Record<string, unknown>;

  if (typeof model !== "string" || !ALLOWED_MODELS.includes(model)) {
    throw new LimitError(`Please pick one of: ${ALLOWED_MODELS.join(", ")}.`, 400);
  }
  if (typeof question !== "string" || !question.trim()) {
    throw new LimitError("Please type a question.", 400);
  }
  if (question.length > MAX_QUESTION_LENGTH) {
    throw new LimitError(`Please keep the question under ${MAX_QUESTION_LENGTH} characters.`, 400);
  }

  let cleanAddress = "";
  if (typeof address === "string" && address.trim()) {
    try {
      cleanAddress = checkAddress(address);
    } catch (error) {
      if (error instanceof ToolError) throw new LimitError(error.message, 400);
      throw error;
    }
  }
  return { question: question.trim(), address: cleanAddress, model };
}

// ---- 2: questions per hour per visitor ----
// Kept in memory: simple, but each server instance counts on its own, so a
// busy deployment with many instances is less strict. The daily budget below
// is the hard stop, because it asks OpenRouter what was really spent.

const recentQuestions = new Map<string, number[]>();

export function checkRateLimit(ip: string, now = Date.now()) {
  const times = (recentQuestions.get(ip) ?? []).filter((t) => now - t < HOUR_MS);
  if (times.length >= QUESTIONS_PER_HOUR) {
    const minutes = Math.ceil((HOUR_MS - (now - times[0])) / 60_000);
    throw new LimitError(
      `You have used your ${QUESTIONS_PER_HOUR} questions for this hour. Try again in ${minutes} minutes.`,
      429,
    );
  }
  times.push(now);
  recentQuestions.set(ip, times);
}

/** For tests: forget every visitor. */
export function resetRateLimits() {
  recentQuestions.clear();
}

// ---- 3: daily spend cap, read from OpenRouter itself ----

let budgetCache: { checkedAt: number; spentToday: number } | null = null;

export async function checkDailyBudget(apiKey: string, now = Date.now()) {
  // Ask at most every 15 seconds, to keep each question fast.
  if (!budgetCache || now - budgetCache.checkedAt > 15_000) {
    const response = await fetch("https://openrouter.ai/api/v1/key", {
      headers: { Authorization: `Bearer ${apiKey}` },
      signal: AbortSignal.timeout(5_000),
    });
    if (!response.ok) {
      throw new LimitError("The demo cannot check its budget right now. Please try later.", 503);
    }
    const data = await response.json();
    budgetCache = { checkedAt: now, spentToday: Number(data?.data?.usage_daily ?? 0) };
  }
  if (budgetCache.spentToday >= DAILY_BUDGET_USD) {
    throw new LimitError(
      "The demo has used today's budget. It resets at midnight UTC. " +
        "You can run the same agent yourself from the GitHub repo.",
      503,
    );
  }
}

/** The visitor's IP address, as Vercel reports it. */
export function visitorIp(request: Request) {
  return (
    request.headers.get("x-real-ip") ??
    request.headers.get("x-forwarded-for")?.split(",")[0].trim() ??
    "unknown"
  );
}
