# Long-Tail Trust Index — methodology

**Question.** How safe is the newest corner of Solana, measured with checks anyone can repeat, and do the usual checks predict which new pools die?

**Universe.** Base tokens of the newest Solana pools on GeckoTerminal (CoinGecko onchain), `networks/solana/new_pools`, 10 pages per snapshot; one row per token (deduplicated by mint).

**Four checks (trust score = share passed, 0–100).** Mint authority revoked; freeze authority revoked (both from `getAccountInfo` on the mint, Solana JSON-RPC); liquidity ≥ $10,000 (GeckoTerminal pool reserve); sells seen when there were ≥ 15 buys.

**Clone pressure.** CoinGecko `/coins/list?include_platform=true` and the top 250 of the `solana-ecosystem` category: how many coins reuse a top ticker, and how many live GeckoTerminal pools trade under a top ticker with a different mint.

**Survival.** The same pools are re-read later; *dead* = lost ≥ 90 % of liquidity or fell under $100; *alive* = still ≥ $1,000. Shares carry Wilson 95 % intervals; cuts by trust score, launchpad and buys must add up to the signed total (tested).

**Comparison with the largest tokens.** The same authority check on the 249 largest Solana tokens on CoinGecko (`getMultipleAccounts`), signed separately.

**Early-warning score.** Logistic regression on log liquidity, log buys and trust score, scored leave-one-out. One window only: it must be re-tested on the next snapshot before anyone relies on it.

**Integrity.** Every raw API answer is stored in the snapshot; the canonical body is hashed (SHA-256) and signed with Ed25519 and ML-DSA-87 (FIPS 204); keys are published in `keys/PUBLIC_KEYS.json`; a snapshot is valid only if both signatures verify and the keys match. The site re-checks this in the reader's browser.

**Limits.** Public endpoints rate-limit; a snapshot covers one window of new pools; small groups have wide intervals; an untraded pool "survives" because nobody touches it; authorities and liquidity are snapshots, not guarantees.

Data provided by CoinGecko (https://www.coingecko.com) · On-chain data provided by GeckoTerminal (https://www.geckoterminal.com).
