# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Расчёт показателей индекса из сохранённого снимка — без сети, любой пересчитает сам.

Индекс доверия свежего токена (0..100) — доля пройденных простых проверок, каждая объяснена:
  1. право выпуска отозвано (нельзя допечатать токены);
  2. право заморозки отозвано (нельзя заморозить кошельки держателей);
  3. ликвидность пула не меньше $10 000;
  4. за 24 часа были не только покупки, но и продажи (нет признака «купить можно, продать нельзя»).
"""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from typing import Any

from .collect import skeleton


def _share(xs: list[bool]) -> float | None:
    return round(100 * sum(xs) / len(xs), 1) if xs else None


def new_token_metrics(pools: list[dict[str, Any]], facts: dict[str, dict[str, Any]]) -> dict[str, Any]:
    # Один токен — одна строка: у токена бывает несколько пулов, берём самый глубокий (по ликвидности).
    best: dict[str, dict[str, Any]] = {}
    for p in pools:
        m = p.get("mint")
        if m and (m not in best or (p.get("reserve_usd") or 0) > (best[m].get("reserve_usd") or 0)):
            best[m] = p
    rows = []
    for p in best.values():
        f = facts.get(p["mint"]) or {}
        if not f.get("is_mint"):
            continue
        checks = {
            "mint_renounced": not f["mint_authority"],
            "freeze_renounced": not f["freeze_authority"],
            "liquidity_10k": (p.get("reserve_usd") or 0) >= 10_000,
            "has_sells": not ((p.get("buys_24h") or 0) >= 15 and (p.get("sells_24h") or 0) == 0),
        }
        rows.append({**p, **f, "checks": checks, "trust": round(100 * sum(checks.values()) / len(checks))})
    liq = [r["reserve_usd"] for r in rows if r.get("reserve_usd") is not None]
    return {
        "pools_seen": len(pools),
        "tokens_measured": len(rows),
        "trust_index_mean": round(statistics.mean(r["trust"] for r in rows), 1) if rows else None,
        "share_mint_authority_active": _share([r["mint_authority"] for r in rows]),
        "share_freeze_authority_active": _share([r["freeze_authority"] for r in rows]),
        "share_token2022": _share([r["program"] == "token-2022" for r in rows]),
        "share_t22_metadata_mutable": _share([bool(r.get("t22_metadata_mutable")) for r in rows if r["program"] == "token-2022"]),
        "share_liquidity_under_1k": _share([(r.get("reserve_usd") or 0) < 1_000 for r in rows]),
        "share_liquidity_under_10k": _share([(r.get("reserve_usd") or 0) < 10_000 for r in rows]),
        "share_buys_without_sells": _share([not r["checks"]["has_sells"] for r in rows]),
        "median_liquidity_usd": round(statistics.median(liq), 2) if liq else None,
        "trust_histogram": dict(sorted(Counter(r["trust"] for r in rows).items())),
        "by_dex": dict(Counter(r.get("dex") for r in rows).most_common(8)),
        "rows": rows,
    }


def clone_pressure_coingecko(cg: dict[str, Any]) -> dict[str, Any]:
    """Сколько ДРУГИХ монет CoinGecko на Solana носят тот же (по скелету) символ, что топ-токен экосистемы."""
    by_skel: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in cg["solana_coins"]:
        by_skel[skeleton(c["symbol"])].append(c)
    out = []
    for t in cg["top"]:
        same = [c for c in by_skel.get(skeleton(t["symbol"]), []) if c["id"] != t["id"]]
        out.append({"symbol": t["symbol"].upper(), "id": t["id"], "rank": t.get("rank"), "impostors": len(same),
                    "examples": [c["id"] for c in same[:5]]})
    out.sort(key=lambda x: -x["impostors"])
    return {"top_tokens": len(out), "tokens_with_impostors": sum(1 for x in out if x["impostors"]),
            "impostors_total": sum(x["impostors"] for x in out), "most_cloned": out[:15],
            "coingecko_solana_coins": len(cg["solana_coins"]), "coingecko_total_coins": cg["coingecko_total_coins"]}


def clone_pressure_live(searches: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Живые пулы GeckoTerminal: сколько разных токенов с тем же символом, кроме настоящего, торгуются на Solana."""
    out = []
    for sym, s in searches.items():
        real = s["real_address"]
        fakes = {p["mint"] for p in s["pools"]
                 if p["mint"] != real and skeleton((p.get("pool_name") or "").split(" / ")[0]) == skeleton(sym)}
        out.append({"symbol": sym, "real_address": real, "impostor_tokens_in_live_pools": len(fakes),
                    "examples": sorted(fakes)[:3]})
    out.sort(key=lambda x: -x["impostor_tokens_in_live_pools"])
    return {"symbols_checked": len(out), "symbols_with_impostors": sum(1 for x in out if x["impostor_tokens_in_live_pools"]),
            "impostor_tokens_total": sum(x["impostor_tokens_in_live_pools"] for x in out), "by_symbol": out}
