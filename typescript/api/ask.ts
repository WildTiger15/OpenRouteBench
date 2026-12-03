/**
 * The live demo's only endpoint, deployed as a Vercel Function.
 *
 *   GET  /api/ask   the allowed models and limits (the page uses this)
 *   POST /api/ask   { question, address?, model }  ->  answer, tool calls, latency, cost
 *
 * The API key is read from the server's environment and never sent to the browser.
 */

import { ask } from "../agent.js";
import * as limits from "../limits.js";

function json(body: unknown, status = 200) {
  return Response.json(body, { status, headers: { "cache-control": "no-store" } });
}

async function handlePost(request: Request) {
  const apiKey = process.env.LLM_API_KEY;
  if (!apiKey) {
    return json({ error: "The demo is not set up yet: LLM_API_KEY is missing on the server." }, 500);
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return json({ error: "Send JSON: { question, address, model }." }, 400);
  }

  try {
    const input = limits.checkInput(body);
    limits.checkRateLimit(limits.visitorIp(request));
    await limits.checkDailyBudget(apiKey);

    const question = input.address
      ? `${input.question}\nWallet address: ${input.address}`
      : input.question;
    const result = await ask(question, input.model);
    return json({ model: input.model, ...result });
  } catch (error) {
    if (error instanceof limits.LimitError) {
      return json({ error: error.message }, error.status);
    }
    console.error(error);
    return json({ error: "The model or a data source failed. Please try again." }, 502);
  }
}

export default {
  async fetch(request: Request) {
    if (request.method === "GET") {
      return json({
        models: limits.ALLOWED_MODELS,
        questionsPerHour: limits.QUESTIONS_PER_HOUR,
        maxQuestionLength: limits.MAX_QUESTION_LENGTH,
      });
    }
    if (request.method === "POST") return handlePost(request);
    return json({ error: "Use GET or POST." }, 405);
  },
};
