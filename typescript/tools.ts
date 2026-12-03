/**
 * Read only tools that look up public data about an Ethereum wallet.
 * A direct port of python/tools.py: same data sources, same results, same errors.
 *
 * Safety: every tool only reads public data. Nothing here asks for, stores or
 * uses a private key or seed phrase, and nothing sends a transaction.
 *
 * Data sources (all free, no key needed):
 * - Balances: a public Ethereum mainnet JSON RPC node (PublicNode by default).
 * - Transactions: the Blockscout explorer API.
 * - Prices: the CoinGecko public API.
 */

const RPC_URL = process.env.ETH_RPC_URL ?? "https://ethereum-rpc.publicnode.com";
const EXPLORER_URL = "https://eth.blockscout.com/api/v2";
const PRICE_URL = "https://api.coingecko.com/api/v3/simple/price";

const TIMEOUT_MS = 15_000;
export const MAX_TRANSACTIONS = 10;
const WEI_PER_ETH = 10n ** 18n;

// CoinGecko's free API allows only a few quick calls before it answers
// 429 Too Many Requests. Prices barely move in a minute, so we reuse them.
const PRICE_CACHE_MS = 60_000;
const priceCache = new Map<string, { fetchedAt: number; price: number }>();

// An Ethereum address is "0x" followed by exactly 40 hexadecimal characters.
const ADDRESS_PATTERN = /^0x[0-9a-fA-F]{40}$/;

// CoinGecko looks coins up by id, not ticker symbol, so we keep a short map.
const COINGECKO_IDS: Record<string, string> = {
  ETH: "ethereum",
  BTC: "bitcoin",
  USDC: "usd-coin",
  USDT: "tether",
  DAI: "dai",
  SOL: "solana",
  LINK: "chainlink",
  UNI: "uniswap",
};

/** A problem the user should hear about in plain words (bad input, API down). */
export class ToolError extends Error {}

/** Return the address cleaned up, or throw ToolError if it is not valid. */
export function checkAddress(address: string): string {
  const cleaned = String(address).trim();
  if (cleaned.endsWith(".eth")) {
    throw new ToolError(`'${cleaned}' is an ENS name. Please give the 0x address instead.`);
  }
  if (!ADDRESS_PATTERN.test(cleaned)) {
    throw new ToolError(
      `'${cleaned}' is not a valid Ethereum address. ` +
        "It should be 0x followed by 40 hexadecimal characters.",
    );
  }
  return cleaned;
}

/** Convert wei (the smallest unit) to ETH as a plain string, with no rounding. */
export function weiToEth(wei: bigint): string {
  // BigInt keeps every digit; a normal number would lose precision past 2^53.
  const whole = wei / WEI_PER_ETH;
  const fraction = (wei % WEI_PER_ETH).toString().padStart(18, "0").replace(/0+$/, "");
  return fraction ? `${whole}.${fraction}` : `${whole}`;
}

/** fetch with a timeout, turning network failures into a ToolError. */
async function fetchJson(url: string, what: string, init?: RequestInit): Promise<any> {
  let response: Response;
  try {
    response = await fetch(url, { ...init, signal: AbortSignal.timeout(TIMEOUT_MS) });
  } catch (error) {
    throw new ToolError(`Could not reach the ${what}: ${error}`);
  }
  if (response.status === 429) {
    throw new ToolError(`The ${what} is busy (rate limited). Try again in a minute.`);
  }
  if (!response.ok) {
    throw new ToolError(`Could not reach the ${what}: HTTP ${response.status}`);
  }
  return response.json();
}

/** Get the current ETH balance of an Ethereum mainnet wallet address. */
export async function getBalance(address: string) {
  address = checkAddress(address);

  // JSON RPC: ask the node for the balance at the latest block.
  const data = await fetchJson(RPC_URL, "Ethereum node", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: 1,
      method: "eth_getBalance",
      params: [address, "latest"],
    }),
  });
  if (data.error) {
    throw new ToolError(`The Ethereum node returned an error: ${JSON.stringify(data.error)}`);
  }

  // The node answers in hexadecimal wei, for example "0x5083639f65894ddc".
  const wei = BigInt(data.result);
  return { address, network: "ethereum", balance_eth: weiToEth(wei) };
}

/** Get the most recent transactions of an Ethereum mainnet wallet address, newest first. */
export async function getRecentTransactions(address: string, limit = 5) {
  address = checkAddress(address);
  limit = Math.max(1, Math.min(Math.trunc(limit), MAX_TRANSACTIONS));

  const data = await fetchJson(`${EXPLORER_URL}/addresses/${address}/transactions`, "block explorer");
  const items: any[] = data.items ?? [];

  const transactions = items.slice(0, limit).map((item) => ({
    hash: item.hash,
    time: item.timestamp,
    from: item.from.hash,
    to: item.to?.hash ?? null, // "to" is empty when a contract is created
    value_eth: weiToEth(BigInt(item.value)),
    status: item.status ?? null,
  }));
  return { address, network: "ethereum", transactions };
}

/** Get the current price in US dollars of a cryptocurrency by its ticker symbol. */
export async function getTokenPrice(symbol: string) {
  symbol = String(symbol).trim().toUpperCase();
  const coinId = COINGECKO_IDS[symbol];
  if (!coinId) {
    const supported = Object.keys(COINGECKO_IDS).join(", ");
    throw new ToolError(`'${symbol}' is not supported. Supported symbols: ${supported}.`);
  }

  // Reuse a recent price if we have one.
  const cached = priceCache.get(symbol);
  if (cached && Date.now() - cached.fetchedAt < PRICE_CACHE_MS) {
    return { symbol, price_usd: cached.price, source: "CoinGecko" };
  }

  const url = `${PRICE_URL}?ids=${coinId}&vs_currencies=usd`;
  const data = await fetchJson(url, "price service");
  const price = data[coinId]?.usd;
  if (price === undefined) {
    throw new ToolError(`The price service did not return a price for ${symbol}.`);
  }
  priceCache.set(symbol, { fetchedAt: Date.now(), price });
  return { symbol, price_usd: price, source: "CoinGecko" };
}
