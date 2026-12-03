/**
 * Tests for the TypeScript tools, using Node's built in test runner.
 * Run: npm test            (everything)
 *      npm run test:offline (skips calls to public APIs)
 */

import assert from "node:assert/strict";
import { test } from "node:test";

import * as tools from "./tools.js";

// vitalik.eth, a well known public address with a long history.
const KNOWN_ADDRESS = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045";
const skipNetwork = process.env.SKIP_NETWORK === "1";

test("checkAddress accepts a valid address and trims spaces", () => {
  assert.equal(tools.checkAddress(`  ${KNOWN_ADDRESS} `), KNOWN_ADDRESS);
});

test("checkAddress rejects bad addresses", () => {
  const badAddresses = ["", "hello", "0x123", KNOWN_ADDRESS + "00", KNOWN_ADDRESS.slice(2)];
  for (const bad of badAddresses) {
    assert.throws(() => tools.checkAddress(bad), /not a valid Ethereum address/);
  }
});

test("checkAddress explains ENS names", () => {
  assert.throws(() => tools.checkAddress("vitalik.eth"), /ENS name/);
});

test("weiToEth converts without rounding", () => {
  assert.equal(tools.weiToEth(10n ** 18n), "1");
  assert.equal(tools.weiToEth(1_500_000_000_000_000_000n), "1.5");
  assert.equal(tools.weiToEth(0n), "0");
  assert.equal(tools.weiToEth(1n), "0.000000000000000001");
});

test("getTokenPrice rejects unknown symbols", async () => {
  await assert.rejects(tools.getTokenPrice("NOTACOIN"), /not supported/);
});

test("getBalance for a known address", { skip: skipNetwork }, async () => {
  const result = await tools.getBalance(KNOWN_ADDRESS);
  assert.equal(result.network, "ethereum");
  assert.ok(Number(result.balance_eth) >= 0);
});

test("getRecentTransactions caps the limit at 10", { skip: skipNetwork }, async () => {
  const result = await tools.getRecentTransactions(KNOWN_ADDRESS, 500);
  assert.equal(result.transactions.length, tools.MAX_TRANSACTIONS);
  assert.ok(result.transactions[0].hash.startsWith("0x"));
});

test("getTokenPrice for ETH is positive", { skip: skipNetwork }, async () => {
  const result = await tools.getTokenPrice(" eth ");
  assert.equal(result.symbol, "ETH");
  assert.ok(result.price_usd > 0);
});
