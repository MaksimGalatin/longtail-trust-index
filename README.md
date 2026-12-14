# Long-Tail Trust Index — Solana

**How safe is the newest corner of Solana — measured, signed, and reproducible.**

Every snapshot takes the newest Solana pools from GeckoTerminal, reads each base token's mint account from Solana RPC, and scores it with four plain checks anyone can repeat. It also measures **clone pressure**: how many coins copy the tickers of the top Solana tokens, in CoinGecko's catalogue and in live trading pools. Every snapshot is saved with all raw answers and signed with **Ed25519 + ML-DSA-87** (post-quantum), so the published numbers cannot be quietly changed later.

Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com) · Solana JSON-RPC · MIT

Live site: https://maksimgalatin.github.io/longtail-trust-index/

<!-- RESULTS:START -->
## Latest snapshot

| measure | value |
|---|---|
| snapshot taken (UTC) | **2026-12-14T15:29:16+00:00** |
| new Solana tokens measured | **111** |
| mean trust score (0–100) | **77.7** |
| can still mint more supply | **0.0%** |
| can freeze holders' wallets | **0.0%** |
| liquidity under $1,000 | **21.6%** |
| buys but no sells (≥ 15 buys) | **0.0%** |
| Token-2022 mints | **89.2%** |
| CoinGecko coins / with a Solana address | **20,827 / 6,878** |
| top 250 Solana tokens whose ticker is copied | **37 (58 namesakes)** |
| impostor tokens in live pools, 24 top tickers | **142** |
| pools dead after 2.6 h | **18.9% of 111** |
| mean trust: dead vs alive | **88.1 vs 75.7** |

Signature: `ed25519+ML-DSA-87`, sha256 `e42b938894c08f44…` · Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com)
<!-- RESULTS:END -->

## The four checks (trust score = share passed, 0–100)

1. **Mint authority revoked** — nobody can print more supply. Source: Solana RPC `getAccountInfo` (jsonParsed).
2. **Freeze authority revoked** — nobody can freeze holders' wallets. Source: Solana RPC.
3. **Pool liquidity ≥ $10,000** — you can actually exit. Source: GeckoTerminal pool `reserve_in_usd`.
4. **Sells seen when there are ≥ 15 buys in 24 h** — no "you can buy but not sell" pattern. Source: GeckoTerminal pool transactions.

A high score is not a guarantee; a low score is a reason to look closer. Tokens whose data did not arrive are left out, never guessed.

## How Coingecko API is used

- `GET /coins/list?include_platform=true` — every CoinGecko coin with its Solana address; used to count namesakes of top tickers.
- `GET /coins/markets?category=solana-ecosystem` — the top Solana-ecosystem tokens by market cap; these are the tickers we protect.
- GeckoTerminal (CoinGecko onchain): `networks/solana/new_pools` — the newest pools with liquidity, FDV, volume and 24 h buys/sells; `search/pools?network=solana` — live pools trading under a top ticker; `networks/solana/pools/multi` — the same pools read again for the survival check.
- Every page shows Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com) next to the data, and every snapshot carries the same attribution.

## How Solana is used

- Solana JSON-RPC `getAccountInfo` (jsonParsed) on every new mint: mint authority, freeze authority, token program (SPL Token or Token-2022) and Token-2022 extensions, including whether the `tokenMetadata` update authority is still set.
- Look-alike tickers are folded to one skeleton (Cyrillic, Greek, zero-for-O, full-width) before comparing, so `USDС` and `B0NK` count as copies.

## Survival: does a low score predict a dead pool?

`python -m lti.survival data/snapshots/<snapshot>.json` reads the same pools again (30 per request) and reports how many lost ≥ 90 % of liquidity or fell under $100, and the mean trust score of dead vs alive pools. The result is signed too and shown on the site.

## Verify and reproduce

```bash
git clone https://github.com/MaksimGalatin/longtail-trust-index
cd longtail-trust-index
pip install -r requirements.txt               # only `cryptography` (>= 50 for ML-DSA)
python -m lti.verify docs/data/latest.json    # sha256 + Ed25519 + ML-DSA-87; keys must match keys/PUBLIC_KEYS.json
python run.py                                 # take your own snapshot (about 10–15 min on public rate limits)
python -m pytest -q                           # offline tests
```

No API key is needed. `.env.example` lists the optional settings.

## Screenshots

![overview](docs/screenshots/1_overview.png)
![clone pressure](docs/screenshots/2_clone_pressure.png)
![lowest-trust tokens](docs/screenshots/3_lowest-trust.png)
![live impostors](docs/screenshots/4_live.png)

## Limits, stated plainly

- Public endpoints are rate-limited; a snapshot covers the pools that answered.
- Four checks are deliberately simple and transparent. They do not detect every scam.
- "Impostor in live pools" means a different mint trades under the same (folded) ticker; some may be honest namesakes.

## Built during the hackathon

Repository and all code created on 14 December 2026, inside the hackathon window (from 1 December).

## License

MIT — see [LICENSE](LICENSE).
