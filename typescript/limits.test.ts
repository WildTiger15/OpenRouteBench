/** Offline tests for the demo's safety rules. */

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

import * as limits from "./limits.js";

const ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045";
const MODEL = limits.ALLOWED_MODELS[0];

beforeEach(() => limits.resetRateLimits());

test("accepts a normal question", () => {
  const input = limits.checkInput({ question: " What is the balance? ", address: ADDRESS, model: MODEL });
  assert.deepEqual(input, { question: "What is the balance?", address: ADDRESS, model: MODEL });
});

test("address is optional", () => {
  assert.equal(limits.checkInput({ question: "Price of ETH?", model: MODEL }).address, "");
});

test("rejects models that are not on the list", () => {
  assert.throws(
    () => limits.checkInput({ question: "hi", model: "some/expensive-model" }),
    (e: limits.LimitError) => e.status === 400 && /pick one of/.test(e.message),
  );
});

test("rejects empty and very long questions", () => {
  assert.throws(() => limits.checkInput({ question: "  ", model: MODEL }), /type a question/);
  const long = "a".repeat(limits.MAX_QUESTION_LENGTH + 1);
  assert.throws(() => limits.checkInput({ question: long, model: MODEL }), /under 300/);
});

test("rejects a bad address before calling any model", () => {
  assert.throws(
    () => limits.checkInput({ question: "balance?", address: "0x123", model: MODEL }),
    (e: limits.LimitError) => e.status === 400,
  );
});

test("allows a few questions per hour per visitor, then says when to come back", () => {
  const now = Date.now();
  for (let i = 0; i < limits.QUESTIONS_PER_HOUR; i++) limits.checkRateLimit("1.2.3.4", now);
  assert.throws(
    () => limits.checkRateLimit("1.2.3.4", now),
    (e: limits.LimitError) => e.status === 429 && /60 minutes/.test(e.message),
  );
  limits.checkRateLimit("5.6.7.8", now); // a different visitor is not affected
  limits.checkRateLimit("1.2.3.4", now + 61 * 60 * 1000); // an hour later it works again
});

test("reads the visitor IP from Vercel's headers", () => {
  const request = new Request("https://x.test", { headers: { "x-forwarded-for": "9.9.9.9, 10.0.0.1" } });
  assert.equal(limits.visitorIp(request), "9.9.9.9");
});
