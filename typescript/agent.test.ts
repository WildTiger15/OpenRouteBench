// Offline tests for the agent's failover. Fake attempts stand in for the model.
import assert from "node:assert/strict";
import { test } from "node:test";

import { backupFor, DEFAULT_BACKUP, withFailover } from "./agent.js";

/** An attempt that fails for the models in `broken` and answers for the rest. */
function fakeAttempt(broken: Record<string, unknown>, asked: string[]) {
  return async (model: string) => {
    asked.push(model);
    if (model in broken) throw broken[model];
    return `answer from ${model}`;
  };
}

/** Roughly what the AI SDK throws after its retry: a RetryError around an APICallError. */
const retryError = (statusCode: number) =>
  Object.assign(new Error("user_id secret-account-123 failed"), {
    name: "AI_RetryError",
    lastError: Object.assign(new Error("Service Unavailable"), { statusCode }),
  });

test("a working model answers without failover", async () => {
  const asked: string[] = [];
  const out = await withFailover("z-ai/glm-5.3", fakeAttempt({}, asked));
  assert.deepEqual(asked, ["z-ai/glm-5.3"]);
  assert.equal(out.result, "answer from z-ai/glm-5.3");
  assert.equal(out.failover, false);
});

test("a failed model is rerouted to its backup", async () => {
  const asked: string[] = [];
  const out = await withFailover("z-ai/glm-5.3", fakeAttempt({ "z-ai/glm-5.3": retryError(503) }, asked));
  assert.deepEqual(asked, ["z-ai/glm-5.3", "deepseek/deepseek-v4-flash"]);
  assert.equal(out.servedBy, "deepseek/deepseek-v4-flash");
  assert.equal(out.failover, true);
  assert.equal(out.failedModelError, "z-ai/glm-5.3 failed (503)"); // the status only, no account details
});

test("an unknown model falls back to the default backup", async () => {
  assert.equal(backupFor("acme/no-such-model"), DEFAULT_BACKUP);
  assert.equal(backupFor("deepseek/deepseek-v4-flash"), "qwen/qwen3.6-plus");
});

test("when the backup fails too, the error is thrown", async () => {
  const broken = { "deepseek/deepseek-v4-flash": retryError(503), "qwen/qwen3.6-plus": retryError(502) };
  await assert.rejects(withFailover("deepseek/deepseek-v4-flash", fakeAttempt(broken, [])));
});
