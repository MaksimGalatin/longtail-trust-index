# Data reference

Every file below is produced by `run.py` or `lti.survival` from public answers of CoinGecko, GeckoTerminal (CoinGecko onchain) and Solana JSON-RPC. Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com).

## `data/snapshots/<time>.json` and `data/latest.json` — signed snapshot

| field | meaning |
|---|---|
| `taken_at`, `finished_at` | UTC time the snapshot started and ended |
| `sources`, `method` | endpoints used and parameters (pages of new pools, top tokens, tickers checked) |
| `new_tokens` | aggregates over the base tokens of the newest Solana pools: `tokens_measured`, `trust_index_mean`, shares (%) of active mint / freeze authority, Token-2022, liquidity under $1k / $10k, buys without sells, `median_liquidity_usd`, `by_dex` |
| `new_token_rows[]` | one row per token: `mint`, `name`, `pool`, `dex`, `created`, `trust` (0–100), `mint_authority`, `freeze_authority` (true = still active), `reserve_usd`, `fdv_usd`, `volume_24h_usd`, `buys_24h`, `sells_24h`, `program` |
| `clone_pressure_coingecko` | CoinGecko coin list: tokens among the top Solana tokens whose ticker is reused by other coins (`most_cloned`) |
| `clone_pressure_live` | live GeckoTerminal pools trading under a top ticker with a different mint (`impostor_tokens_total`, `by_symbol`) |
| `raw` | every raw API answer the numbers were computed from |
| `signature` | `sha256` of the canonical body, Ed25519 and ML-DSA-87 signatures and public keys; check with `python -m lti.verify` |

**Trust score** = share of four checks passed: mint authority revoked, freeze authority revoked, liquidity ≥ $10,000, sells seen when there were ≥ 15 buys.

## `data/survival/<snapshot>_after_<h>h.json` — signed survival check

| field | meaning |
|---|---|
| `hours_later`, `checked_at` | when the same pools were read again |
| `rows[]` | `pool`, `trust`, `before` / `after` liquidity (USD), `dead` (lost ≥ 90 % of liquidity or fell under $100), `alive` (still ≥ $1,000) |
| `share_dead`, `share_alive`, `trust_dead_vs_alive` | aggregates; the site adds Wilson 95 % intervals and cuts by trust score and launchpad (`lti/extra.py`) |

## `docs/data/tokens.csv`

One line per token of the latest snapshot, the `new_token_rows` fields plus `dead_after_survival_check` (`True` / `False`, empty if the pool was not re-read).

## `docs/data/latest.canonical.json`, `latest.sig.json`, `keys/PUBLIC_KEYS.json`

The exact signed bytes, the signature, and the project's published public keys: what the in-browser check verifies.
