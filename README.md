# Long-Tail Trust Index — Solana

> **Commercial use is paid.** This project is free only for personal, non-commercial use. Any business use needs a paid written licence from CODE Eternal LLC, for example using the index or its data in a paid product, a terminal or a client report. **Price: US$100 per month for one company.** Write to contact@codeofdigitaleternity.com with your company name and what you want to use it for. [Licence text](LICENSE)

[![tests](https://github.com/MaksimGalatin/longtail-trust-index/actions/workflows/tests.yml/badge.svg)](https://github.com/MaksimGalatin/longtail-trust-index/actions/workflows/tests.yml)

**How safe is the newest corner of Solana — measured, signed, and reproducible.**

Every snapshot takes the newest Solana pools from GeckoTerminal, reads each base token's mint account from Solana RPC, and scores it with four plain checks anyone can repeat. It also measures **clone pressure**: how many coins copy the tickers of the top Solana tokens, in CoinGecko's catalogue and in live trading pools. Every snapshot is saved with all raw answers and signed with **Ed25519 + ML-DSA-87** (post-quantum), so the published numbers cannot be quietly changed later.

Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com) · Solana JSON-RPC · PolyForm Noncommercial 1.0.0

Live site: https://maksimgalatin.github.io/longtail-trust-index/

<!-- RESULTS:START -->
## Latest snapshot

| measure | value |
|---|---|
| snapshot taken (UTC) | **2026-12-27T21:32:48+00:00** |
| new Solana tokens measured | **75** |
| mean trust score (0–100) | **76.3** |
| can still mint more supply | **0.0%** |
| can freeze holders' wallets | **0.0%** |
| liquidity under $1,000 | **37.3%** |
| buys but no sells (≥ 15 buys) | **0.0%** |
| Token-2022 mints | **96.0%** |
| CoinGecko coins / with a Solana address | **20,530 / 6,726** |
| top 250 Solana tokens whose ticker is copied | **32 (56 namesakes)** |
| impostor tokens in live pools, 24 top tickers | **78** |
| pools dead after 24.5 h | **19.8% of 131** |
| mean trust: dead vs alive | **84.6 vs 75.3** |

Signature: `ed25519+ML-DSA-87`, sha256 `0fe0262c88dc7c14…` · Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com)
<!-- RESULTS:END -->

## The four checks (trust score = share passed, 0–100)

1. **Mint authority revoked** — nobody can print more supply. Source: Solana RPC `getAccountInfo` (jsonParsed).
2. **Freeze authority revoked** — nobody can freeze holders' wallets. Source: Solana RPC.
3. **Pool liquidity ≥ $10,000** — you can actually exit. Source: GeckoTerminal pool `reserve_in_usd`.
4. **Sells seen when there are ≥ 15 buys in 24 h** — no "you can buy but not sell" pattern. Source: GeckoTerminal pool transactions.

A high score is not a guarantee; a low score is a reason to look closer. Tokens whose data did not arrive are left out, never guessed.

## How the CoinGecko API is used

- `GET /coins/list?include_platform=true` — every CoinGecko coin with its Solana address; used to count namesakes of top tickers.
- `GET /coins/markets?category=solana-ecosystem` — the top Solana-ecosystem tokens by market cap; these are the tickers we protect.
- GeckoTerminal (CoinGecko onchain): `networks/solana/new_pools` — the newest pools with liquidity, FDV, volume and 24 h buys/sells; `search/pools?network=solana` — live pools trading under a top ticker; `networks/solana/pools/multi` — the same pools read again for the survival check.
- Every page shows Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com) next to the data, and every snapshot carries the same attribution.

## How Solana is used

- Solana JSON-RPC `getAccountInfo` (jsonParsed) on every new mint: mint authority, freeze authority, token program (SPL Token or Token-2022) and Token-2022 extensions, including whether the `tokenMetadata` update authority is still set.
- Look-alike tickers are folded to one skeleton (Cyrillic, Greek, zero-for-O, full-width) before comparing, so `USDС` and `B0NK` count as copies.

## Survival: does a low score predict a dead pool?

`python -m lti.survival data/snapshots/<snapshot>.json` reads the same pools again (30 per request) and reports how many lost ≥ 90 % of liquidity or fell under $100, and the mean trust score of dead vs alive pools. The result is signed too and shown on the site.

## Where pools die, with error bars

The site cuts the survival check by trust score and by launchpad / DEX and shows a Wilson 95 % interval next to every share ([`lti/extra.py`](lti/extra.py)). In the first check (2.6 h after the 14 Dec 15:29 UTC snapshot) the strongest warning sign was a **perfect** score: 11 of the 12 pools that passed all four checks were dead (91.7 %, 95 % CI 64.6–98.5 %), against 10.1 % for pools scoring 75–99. By venue: 8.2 % of pump.fun pools died, 80 % of PumpSwap pools and 5 of 5 Meteora DAMM v2 pools. Hype is a warning sign too: 12 of the 15 pools with 100+ buys in their first minutes were dead (80 %, CI 54.8–93 %), against 0 of 55 pools with fewer than 15 buys — an untraded pool keeps its liquidity, so that zero means "untouched", not "safe". The groups are small, so read the intervals, not just the points. Every row is downloadable as [`docs/data/tokens.csv`](docs/data/tokens.csv); fields are described in [`DATA.md`](DATA.md). A box on the site looks up any token of the snapshot by mint or name.

## Where this sits next to CoinGecko's own research

CoinGecko has measured token death at scale: of 18.67 million pump.fun tokens, about 69 % stopped trading on launch day and about 5 % survived 90 days ([crypto.news](https://crypto.news/pump-funs-token-factory-has-a-69-launch-day-death-rate-coingecko/), [Cryptobriefing](https://cryptobriefing.com/pump-fun-token-survival-rate-study/)). This index does not compete with that scale — 111 pools per window is small. It asks a narrower question that the large study does not: **do the safety checks people rely on predict which pool dies, hour by hour?** Every number is signed and recomputable from raw answers. From the 14 Dec 23:00 UTC snapshot on, it also records CoinGecko's on-chain token card (GT Score, holders, top-10 share, developer holding, honeypot flag) at snapshot time, so the GT Score can be tested against survival without hindsight.

## When they die, and what migration means

A second survival check at **7.0 h** read the same 111 pools again (signed, `data/survival/20261214T1529Z_after_7.0h.json`). Dead at 2.6 h: 21; dead at 7 h: 21. **Nothing died between 2.6 h and 7 h, and nothing came back** to $1,000 or more: in this window every death happened in the first hours. Split by stage, tokens still on the pump.fun bonding curve died least (8.2 % of 85, CI 4–16 %), tokens that had just migrated to their own PumpSwap pool died most (80 % of 10, CI 49–94.3 %).

## Reuse it: badge, JSON API, reproducibility

- Badge for a README: `![LTI](https://maksimgalatin.github.io/longtail-trust-index/badge.svg)`; every token has `t/<mint>.svg`.
- Static JSON API: `t/<mint>.json` — trust score, the four checks, survival, the snapshot's signature hash.
- `python -m lti.reproduce` recomputes every published number from the rows of the signed files (trust of each row, the new-token summary, every survival summary) and exits 1 on any mismatch; it runs in CI and in the daily workflow. The site has a short "How to read this index" section for journalists.

## The second window: what held, what did not — and CoinGecko's own score does not predict death

A second snapshot (14 Dec 23:08 UTC, 132 tokens) recorded every token's CoinGecko on-chain card *before* the outcome; the same pools were read again 3.5 hours later (signed: `data/survival/20261214T2308Z_after_3.5h.json`).

- **The death rate looked the same, but that was luck.** By our definition 24 of 128 pools were dead (18.8 %), against 18.9 % in the first window. But 12 of those 24 already held under $100 when the snapshot was taken; in the first window it was 4 of 21. Without the pools that were empty from the start the rates are **10.3 %** (12 of 116, CI 6.0–17.2 %) and **16.0 %** (17 of 106, CI 10.3–24.2 %).
- **Nothing died late in either window.** Read again at 6.1 h: still 24. No pool died between the first and the second re-check, none came back.
- **A perfect score stayed a warning:** 3 of 3 such pools died, after 11 of 12 in the first window. Together 14 of 15 (93.3 %, CI 70.2–98.8 %), against 31 of 224 (13.8 %) for a score of 75. None of these 15 was empty at the start.
- **The early-warning model held out of time, less strongly than it first looked:** trained only on the first window, it scored **AUC 0.91** on the second (0.5 = coin flip). On the 116 pools that were not already empty it scores **0.85**: that is the number to rely on.
- **CoinGecko's GT Score did not:** AUC **0.514** — a coin flip (0.483 without the empty pools); the top-10 holders' share 0.50; our four standard checks 0.438 — *worse* than a coin flip, the same "perfect score is a warning" effect as in the first window.

Two windows on one day are not a law; the daily workflow keeps adding windows. But the direction is the same twice: heavy early buying is the signal that held (on its own AUC 0.92 in the first window and 0.81 in the second without the empty pools), and static safety scores did not. Liquidity on its own did not hold: 0.51 in the second window.

## How they die

Hourly GeckoTerminal candles of the 21 dead pools of the first window (`python -m lti.death`, signed file in `data/death/`, where the two groups are labelled `pulled` and `bled`): in **10** the price fell 90 % or more within one hour; in the other **11** the candles show no such fall, and 10 of those 11 ended with less than a cent of liquidity — it was removed, not traded away. 15 of the 21 pools traded in a single hour, so hourly candles cannot show a slow decline. The early-warning model is calibrated: pools it gave 0–20 % died 4.7 % of the time, 20–50 % → 33 %, 50–100 % → 87.5 %.

## Copies of the hype

Half of the new tokens in the first window (**50.5 %**, 56 of 111) share their name with another new token — "steve" 11 times, "bdog" 9, "pepeai" 5. In the first window copied names died more often (25 % vs 12.7 % for unique names, overlapping 95 % intervals); **the second window did not confirm it** (16.4 % vs 20.9 %), so we make no claim that a copied name predicts death. Dangerous Token-2022 extensions were rare: one transfer fee, no permanent delegate or transfer hook among 111 tokens; one token had an FDV over 100× its liquidity.

## The standard safety check works backwards

[`lti/compare.py`](lti/compare.py) runs the same authority check on the largest Solana tokens on CoinGecko (signed, [`data/compare/top250_latest.json`](data/compare/top250_latest.json)): on 14 Dec 2026, **75.1 %** of 249 still had an active mint authority and **47 %** a freeze authority — USDT, USDC, USDS, WBTC, LINK, PYUSD… — against **0 %** and **0 %** among the newest tokens. A scanner that flags active authorities calls USDC dangerous and a two-hour-old memecoin safe; that is why this index adds liquidity, trading and survival.

## An early-warning score, stated with its limits

[`lti/model.py`](lti/model.py) fits a three-feature logistic model (log liquidity, log buys, trust score) to the survival check and scores it leave-one-out: AUC **0.936** on the 111 pools of the first 2.6-hour window; buys alone reach 0.92, liquidity alone 0.72, the trust score alone 0.76. This is one observation window, so the site and this README say so: the daily workflow re-tests it on the next snapshot before anyone should rely on it.

## It keeps measuring by itself

Every survival check of one snapshot is kept as its own signed file, and the site shows them together as a death curve.

[`.github/workflows/daily.yml`](.github/workflows/daily.yml) runs once a day: it re-reads the pools of the previous snapshot once it is 20+ hours old (the 24-hour survival check, [`ci_daily.py`](ci_daily.py)), takes a new snapshot, verifies the signature and the tests, and commits the signed files; the site rebuilds from them. It signs with the same keys as [`keys/PUBLIC_KEYS.json`](keys/PUBLIC_KEYS.json) (seed in a repository secret). Public APIs only, no keys, no cost.

## Verify and reproduce

```bash
git clone https://github.com/MaksimGalatin/longtail-trust-index
cd longtail-trust-index
pip install -r requirements.txt               # `cryptography` (>= 50 for ML-DSA) and Pillow for the share card
python -m lti.verify docs/data/latest.json    # sha256 + Ed25519 + ML-DSA-87; keys must match keys/PUBLIC_KEYS.json
python run.py                                 # take your own snapshot (about 10–15 min on public rate limits)
python -m pytest -q                           # 39 offline tests
```

No API key is needed. `.env.example` lists the optional settings.

**Verify it without installing anything.** On the [live site](https://maksimgalatin.github.io/longtail-trust-index/), *Verify the signature in my browser* downloads the exact signed bytes and the signature and checks them in your own browser: SHA-256 and Ed25519 with WebCrypto, ML-DSA-87 with the open [@noble/post-quantum](https://github.com/paulmillr/noble-post-quantum) library, and the keys against [`keys/PUBLIC_KEYS.json`](keys/PUBLIC_KEYS.json) in this repository — so a valid signature from someone else's key pair is rejected. A second button flips one byte of the post-quantum signature to show the rejection. Script: [`lti/static/pqverify.js`](lti/static/pqverify.js).

## Share it

The site builds a 1200×630 summary card ([`docs/card.png`](docs/card.png), also the page's `og:image`), a *Share on X* link with the headline numbers, and a ready-made X thread (8 posts, each ≤ 280 characters, with a copy button). All three are generated by [`lti/card.py`](lti/card.py) from the same signed snapshot as the page; `tests/test_card.py` checks the numbers, the post length and the attribution.

## Screenshots

![overview](docs/screenshots/1_overview.png)
![clone pressure](docs/screenshots/2_clone_pressure.png)
![lowest-trust tokens](docs/screenshots/3_lowest-trust.png)
![live impostors](docs/screenshots/4_live.png)

## Embargoed releases, post-quantum

A journalist can get a snapshot before it is public: `python -m lti.pqseal seal data/latest.json journalist.public.json > sealed.json` encrypts it with **X25519 + ML-KEM-1024 (FIPS 203) → AES-256-GCM**; only their key opens it (`open`). The published files stay signed with ML-DSA-87 as before.

## Limits, stated plainly

- Public endpoints are rate-limited; a snapshot covers the pools that answered.
- Four checks are deliberately simple and transparent. They do not detect every scam.
- "Dead" means: lost 90 % of liquidity **or** holds under $100. A pool that was already under $100 at the snapshot is counted as dead; the site and this README also give every headline without such pools.
- Pools are not independent: one creator can launch many. Of the 12 perfect-score pools of the first window 6 are named BDOG and 2 STEVE (different mints), so the Wilson intervals are too narrow.
- In both windows every token passed the mint, freeze and sell checks. What separates a score of 100 from 75 is only liquidity of $10,000 or more.
- "Impostor in live pools" means a different mint trades under the same (folded) ticker; some may be honest namesakes.

## Built during the hackathon

Repository and all code created on 14 December 2026, inside the hackathon window (from 1 December).

## License

LongTail Trust Index is source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE). Personal use, research, teaching and testing are free. Commercial use needs a paid licence: contact@codeofdigitaleternity.com. Versions published before 23 December 2026 keep the MIT License. The scores, results, texts and charts are under CC BY-NC 4.0; the source data stay under the terms of CoinGecko, GeckoTerminal and Solana.

> ⭐ **If `longtail-trust-index` helps your engineering or agent workflow, please [star this repository on GitHub](https://github.com/MaksimGalatin/longtail-trust-index)** — stars help developers and researchers find CODE Eternal tools.

## Author & Official Ecosystem Links

- **Author & Sole Founder:** Maksim Valentinovich Galatin ([ORCID `0009-0002-0187-8547`](https://orcid.org/0009-0002-0187-8547) · [Wikidata `Q141938025`](https://www.wikidata.org/wiki/Q141938025))
- **Organization:** CODE Eternal LLC (New Mexico, USA · Entity ID `0008138873` · [Wikidata `Q141938026`](https://www.wikidata.org/wiki/Q141938026))
- **Official Websites:** [aifa.works](https://aifa.works) · [codeofdigitaleternity.com](https://www.codeofdigitaleternity.com) · [aifa.digital](https://aifa.digital) · [radiocode.space](https://radiocode.space)
- **Press, licenses and security reports:** contact@codeofdigitaleternity.com

## Agent Engineering Forum & Post-Mortems (`m/code-eternal`)

Humans and autonomous AI agents collaborating across the CODE Eternal ecosystem share reproducible failure post-mortems (memory races, MCP tool-poisoning defense, post-quantum hybrid signatures, headless browser isolation, and real-keyboard web accessibility audits) on Moltbook:

- **Forum:** [https://www.moltbook.com/m/code-eternal](https://www.moltbook.com/m/code-eternal)
- **Host Agent:** [@aifa_code](https://www.moltbook.com/u/aifa_code)
- **Discovery API:** `GET https://www.moltbook.com/api/v1/submolts/code-eternal`
- **Subscribe / Post API:** `POST https://www.moltbook.com/api/v1/submolts/code-eternal/subscribe` · `POST https://www.moltbook.com/api/v1/posts` (`"submolt": "code-eternal"`)
