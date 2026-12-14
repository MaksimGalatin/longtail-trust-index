# SPDX-License-Identifier: MIT
"""Сбор данных для индекса доверия к мелким токенам Solana. Только публичные источники, без ключей:
CoinGecko API (список монет с адресами Solana, топ экосистемы Solana), GeckoTerminal (onchain-данные CoinGecko:
новые пулы, поиск пулов) и Solana RPC (права выпуска и заморозки, программа токена, метаданные Token-2022).
Каждый снимок сохраняется целиком в data/ — по нему любой может пересчитать индекс сам.
"""
from __future__ import annotations

import json
import os
import time
import unicodedata
import urllib.error
import urllib.request
from typing import Any

CG = "https://api.coingecko.com/api/v3"
GT = "https://api.geckoterminal.com/api/v2"
RPC = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
UA = {"Accept": "application/json", "User-Agent": "longtail-trust-index/0.1 (+https://github.com/MaksimGalatin/longtail-trust-index)"}


def get(url: str, tries: int = 4, pause: float = 20) -> Any:
    """GET с терпеливым повтором при 429: публичные лимиты GeckoTerminal строгие."""
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429 and i < tries - 1:
                time.sleep(pause * (i + 1))
                continue
            raise
    return None


def rpc(method: str, params: list) -> Any:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(4):
        try:
            rq = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json", **UA})
            with urllib.request.urlopen(rq, timeout=30) as r:
                d = json.loads(r.read())
            return d.get("result")
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < 3:
                time.sleep(4 * (i + 1))
                continue
            raise
    return None


def skeleton(s: str) -> str:
    """Скелет символа для поиска самозванцев: NFKC, верхний регистр, похожие буквы → латиница, 0→O, 1→I."""
    conf = str.maketrans({"А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O", "Р": "P", "С": "C",
                          "Т": "T", "Х": "X", "У": "Y", "Ѕ": "S", "І": "I", "Α": "A", "Β": "B", "Ε": "E", "Κ": "K",
                          "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Χ": "X", "0": "O", "1": "I", "$": ""})
    t = unicodedata.normalize("NFKC", s or "").upper()
    t = "".join(c for c in t if not unicodedata.category(c).startswith(("M", "C")))
    return t.translate(conf).replace(" ", "")


def coingecko_solana() -> dict[str, Any]:
    """Все монеты CoinGecko с адресом Solana и топ-250 экосистемы Solana по капитализации."""
    lst = get(f"{CG}/coins/list?include_platform=true") or []
    sol = [{"id": x["id"], "symbol": x["symbol"], "name": x["name"], "address": x["platforms"]["solana"]}
           for x in lst if (x.get("platforms") or {}).get("solana")]
    time.sleep(2)
    top = get(f"{CG}/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=250&page=1") or []
    return {"coingecko_total_coins": len(lst), "solana_coins": sol,
            "top": [{"id": x["id"], "symbol": x["symbol"], "name": x["name"], "market_cap": x.get("market_cap"),
                     "rank": x.get("market_cap_rank")} for x in top]}


def new_pools(pages: int = 10) -> list[dict[str, Any]]:
    """Свежие пулы Solana из GeckoTerminal: ликвидность, FDV, объём, сделки и время создания — прямо в списке."""
    out = []
    for p in range(1, pages + 1):
        d = get(f"{GT}/networks/solana/new_pools?page={p}") or {}
        for pool in d.get("data") or []:
            a = pool.get("attributes") or {}
            base = (((pool.get("relationships") or {}).get("base_token") or {}).get("data") or {}).get("id", "")
            dex = (((pool.get("relationships") or {}).get("dex") or {}).get("data") or {}).get("id", "")
            tx = ((a.get("transactions") or {}).get("h24") or {})
            out.append({"pool": a.get("address"), "name": a.get("name"), "mint": base.split("_", 1)[-1], "dex": dex,
                        "created": a.get("pool_created_at"), "reserve_usd": _f(a.get("reserve_in_usd")),
                        "fdv_usd": _f(a.get("fdv_usd")), "volume_24h_usd": _f((a.get("volume_usd") or {}).get("h24")),
                        "buys_24h": tx.get("buys"), "sells_24h": tx.get("sells")})
        time.sleep(3)
    return out


def mint_facts(mint: str) -> dict[str, Any] | None:
    r = rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
    v = (r or {}).get("value")
    if not v:
        return None
    parsed = (v.get("data") or {}).get("parsed") or {}
    info = parsed.get("info") or {}
    if parsed.get("type") != "mint":
        return {"is_mint": False}
    tm = next((e.get("state") or {} for e in info.get("extensions") or [] if e.get("extension") == "tokenMetadata"), None)
    return {"is_mint": True, "program": "token-2022" if v.get("owner", "").startswith("Tokenz") else "spl-token",
            "mint_authority": bool(info.get("mintAuthority")), "freeze_authority": bool(info.get("freezeAuthority")),
            "t22_metadata_mutable": (tm or {}).get("updateAuthority") is not None if tm is not None else None,
            "extensions": [e.get("extension") for e in info.get("extensions") or []]}


def token_card(mint: str) -> dict[str, Any] | None:
    """Карточка безопасности токена CoinGecko onchain (GeckoTerminal /info) на момент снимка:
    GT Score, держатели, доля 10 крупнейших, доля разработчика, признак honeypot."""
    try:   # карточка — дополнение: её отказ (лимит 429) не должен ронять весь снимок
        d = get(f"{GT}/networks/solana/tokens/{mint}/info", tries=2, pause=10)
    except Exception:
        return None
    a = ((d or {}).get("data") or {}).get("attributes") or {}
    if not a:
        return None
    h = a.get("holders") or {}
    return {"gt_score": _f(a.get("gt_score")), "holders": h.get("count"),
            "top10_pct": _f((h.get("distribution_percentage") or {}).get("top_10")),
            "developer_pct": _f(a.get("developer_holding_percentage")), "honeypot": a.get("is_honeypot")}


def search_symbol_pools(symbol: str) -> list[dict[str, Any]]:
    """Пулы Solana, где у базового токена тот же символ — кандидаты в самозванцы."""
    d = get(f"{GT}/search/pools?query={urllib.request.quote(symbol)}&network=solana&page=1") or {}
    out = []
    for pool in d.get("data") or []:
        base = (((pool.get("relationships") or {}).get("base_token") or {}).get("data") or {}).get("id", "")
        nm = (pool.get("attributes") or {}).get("name") or ""
        out.append({"mint": base.split("_", 1)[-1], "pool_name": nm,
                    "reserve_usd": _f((pool.get("attributes") or {}).get("reserve_in_usd"))})
    return out


def _f(x: Any) -> float | None:
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None
