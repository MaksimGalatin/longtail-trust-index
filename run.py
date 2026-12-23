# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Long-Tail Trust Index — один прогон: сбор → расчёт → подпись → сайт.

    python run.py                 # полный снимок (10 страниц новых пулов, 25 символов на самозванцев)
    python run.py --pages 3 --symbols 10
    python run.py --site-only     # пересобрать сайт из data/latest.json

Источники: CoinGecko API, GeckoTerminal (onchain-данные CoinGecko), Solana JSON-RPC. Ключи не нужны.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import time
from pathlib import Path

from lti import collect as C
from lti import index as I
from lti import sign as S
from lti.site import build_site

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def snapshot(pages: int, symbols: int) -> dict:
    started = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    cg = C.coingecko_solana()
    if not cg["solana_coins"] or not cg["top"]:
        raise SystemExit("CoinGecko did not answer; no snapshot written")
    pools = C.new_pools(pages)
    facts = {}
    for m in dict.fromkeys(p["mint"] for p in pools if p.get("mint")):
        f = C.mint_facts(m)
        if f:
            facts[m] = f
        time.sleep(0.15)
    searches = {}
    for t in cg["top"][:symbols]:
        sym = t["symbol"].upper()
        real = next((c["address"] for c in cg["solana_coins"] if c["id"] == t["id"]), None)
        if not real or sym in searches:
            continue
        searches[sym] = {"real_address": real, "pools": C.search_symbol_pools(sym)}
        time.sleep(3.5)
    nt = I.new_token_metrics(pools, facts)
    cards = {}   # карточка CoinGecko снимается сейчас, до исхода: иначе сравнение с выживаемостью было бы нечестным
    for r in nt["rows"]:
        c = C.token_card(r["mint"])
        if c:
            cards[r["mint"]] = c
        time.sleep(2.1)
    for r in nt["rows"]:
        r.update({f"cg_{k}": v for k, v in (cards.get(r["mint"]) or {}).items()})
    snap = {
        "name": "Long-Tail Trust Index — Solana",
        "version": 1,
        "taken_at": started.isoformat(),
        "finished_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "data_attribution": "Data provided by CoinGecko (https://www.coingecko.com) · On-chain data provided by GeckoTerminal (https://www.geckoterminal.com)",
        "sources": {
            "coingecko": ["/coins/list?include_platform=true", "/coins/markets?category=solana-ecosystem"],
            "geckoterminal": ["/networks/solana/new_pools", "/search/pools?network=solana", "/networks/solana/tokens/{mint}/info"],
            "solana_rpc": ["getAccountInfo (jsonParsed)"],
        },
        "method": {
            "trust_checks": ["mint authority revoked", "freeze authority revoked",
                             "pool liquidity >= $10,000", "sells seen in 24h when buys >= 15"],
            "pages_of_new_pools": pages, "top_symbols_checked_for_impostors": len(searches),
        },
        "new_tokens": {k: v for k, v in nt.items() if k != "rows"},
        "new_token_rows": [{k: r.get(k) for k in ("mint", "name", "dex", "created", "reserve_usd", "fdv_usd",
                                                   "volume_24h_usd", "buys_24h", "sells_24h", "program",
                                                   "mint_authority", "freeze_authority", "trust", "pool",
                                                   "cg_gt_score", "cg_holders", "cg_top10_pct", "cg_developer_pct", "cg_honeypot")}
                           for r in nt["rows"]],
        "clone_pressure_coingecko": I.clone_pressure_coingecko(cg),
        "clone_pressure_live": I.clone_pressure_live(searches),
        "raw": {"pools": pools, "mint_facts": facts, "searches": searches, "token_cards": cards},
    }
    snap["signature"] = S.sign(snap)
    return snap


def fill_readme(s: dict, surv: dict | None) -> None:
    nt, cg, lv = s["new_tokens"], s["clone_pressure_coingecko"], s["clone_pressure_live"]
    rows = [("snapshot taken (UTC)", s["taken_at"]),
            ("new Solana tokens measured", nt["tokens_measured"]),
            ("mean trust score (0–100)", nt["trust_index_mean"]),
            ("can still mint more supply", f"{nt['share_mint_authority_active']}%"),
            ("can freeze holders' wallets", f"{nt['share_freeze_authority_active']}%"),
            ("liquidity under $1,000", f"{nt['share_liquidity_under_1k']}%"),
            ("buys but no sells (≥ 15 buys)", f"{nt['share_buys_without_sells']}%"),
            ("Token-2022 mints", f"{nt['share_token2022']}%"),
            ("CoinGecko coins / with a Solana address", f"{cg['coingecko_total_coins']:,} / {cg['coingecko_solana_coins']:,}"),
            (f"top {cg['top_tokens']} Solana tokens whose ticker is copied", f"{cg['tokens_with_impostors']} ({cg['impostors_total']} namesakes)"),
            (f"impostor tokens in live pools, {lv['symbols_checked']} top tickers", lv["impostor_tokens_total"])]
    if surv:
        rows += [(f"pools dead after {surv['hours_later']} h", f"{surv['share_dead']}% of {surv['pools_checked']}"),
                 ("mean trust: dead vs alive", surv["trust_dead_vs_alive"])]
    block = "## Latest snapshot\n\n| measure | value |\n|---|---|\n" + "".join(f"| {k} | **{v}** |\n" for k, v in rows)
    block += f"\nSignature: `{s['signature'].get('scheme')}`, sha256 `{s['signature'].get('sha256', '')[:16]}…` · Data provided by [CoinGecko](https://www.coingecko.com) · On-chain data provided by [GeckoTerminal](https://www.geckoterminal.com)\n"
    r = ROOT / "README.md"; t = r.read_text(encoding="utf-8")
    a, b = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"
    r.write_text(t[:t.index(a) + len(a)] + "\n" + block + t[t.index(b):], encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=10)
    ap.add_argument("--symbols", type=int, default=25)
    ap.add_argument("--site-only", action="store_true")
    ap.add_argument("--recompute", help="пересчитать показатели из сырых ответов сохранённого снимка (без сети) и подписать")
    a = ap.parse_args()
    (DATA / "snapshots").mkdir(parents=True, exist_ok=True)
    if a.recompute:
        snap = C.decode_json_strict(Path(a.recompute).read_text(encoding="utf-8"))
        raw = snap["raw"]
        cg = {"coingecko_total_coins": snap["clone_pressure_coingecko"]["coingecko_total_coins"]}
        nt = I.new_token_metrics(raw["pools"], raw["mint_facts"])
        snap["new_tokens"] = {k: v for k, v in nt.items() if k != "rows"}
        snap["new_token_rows"] = [{k: r.get(k) for k in ("mint", "name", "dex", "created", "reserve_usd", "fdv_usd",
                                   "volume_24h_usd", "buys_24h", "sells_24h", "program", "mint_authority",
                                   "freeze_authority", "trust", "pool")} for r in nt["rows"]]
        snap["clone_pressure_live"] = I.clone_pressure_live(raw["searches"])
        snap["recomputed_at"] = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
        snap["signature"] = S.sign(snap)
        body = json.dumps(snap, ensure_ascii=False, indent=1)
        Path(a.recompute).write_text(body, encoding="utf-8"); (DATA / "latest.json").write_text(body, encoding="utf-8")
        print("recomputed", a.recompute, "valid signature:", S.verify(C.decode_json_strict(body)))
    elif not a.site_only:
        snap = snapshot(a.pages, a.symbols)
        name = snap["taken_at"].replace(":", "").replace("-", "")[:13] + "Z.json"
        body = json.dumps(snap, ensure_ascii=False, indent=1)
        (DATA / "snapshots" / name).write_text(body, encoding="utf-8")
        (DATA / "latest.json").write_text(body, encoding="utf-8")
        print("snapshot", name, "valid signature:", S.verify(C.decode_json_strict(body)))
    latest = C.decode_json_strict((DATA / "latest.json").read_text(encoding="utf-8"))
    survival = sorted((DATA / "survival").glob("*.json")) if (DATA / "survival").exists() else []
    surv = C.decode_json_strict(survival[-1].read_text(encoding="utf-8")) if survival else None
    build_site(latest, surv, ROOT / "docs")
    fill_readme(latest, surv)
    sig = latest["signature"]
    (ROOT / "keys").mkdir(exist_ok=True)
    (ROOT / "keys" / "PUBLIC_KEYS.json").write_text(json.dumps(
        {"scheme": sig.get("scheme"), "ed25519_public": sig.get("ed25519_public"),
         "pq_alg": sig.get("pq_alg"), "pq_public_b64": sig.get("pq_public_b64")}, indent=1), encoding="utf-8")
    nt = latest["new_tokens"]
    print(json.dumps({"tokens": nt["tokens_measured"], "trust_mean": nt["trust_index_mean"],
                      "mint_active_%": nt["share_mint_authority_active"],
                      "liq_under_1k_%": nt["share_liquidity_under_1k"],
                      "impostors_live": latest["clone_pressure_live"]["impostor_tokens_total"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
