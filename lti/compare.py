# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Те же четыре проверки, но для топ-250 токенов экосистемы Solana по капитализации CoinGecko: различает ли
«стандартная проверка безопасности» (права выпуска и заморозки) зрелые токены и новые. Результат подписывается.
    python -X utf8 -m lti.compare"""
from __future__ import annotations

import datetime as dt
import json
import time
from pathlib import Path
from typing import Any

from . import collect as C
from . import sign as S

ROOT = Path(__file__).resolve().parents[1]


def run() -> dict[str, Any]:
    top = C.get(f"{C.CG}/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=250&page=1") or []
    addr = {x["id"]: x["address"] for x in C.decode_json_strict((ROOT / "data" / "coingecko_solana_coins.json").read_text(encoding="utf-8"))
            if isinstance(x, dict) and x.get("address")}
    if not addr:  # старый формат файла: platforms.solana
        addr = {x["id"]: (x.get("platforms") or {}).get("solana") for x in C.decode_json_strict((ROOT / "data" / "coingecko_solana_coins.json").read_text(encoding="utf-8"))}
    rows = [{"id": x["id"], "symbol": x["symbol"], "rank": x.get("market_cap_rank"), "mint": addr.get(x["id"])} for x in top]
    rows = [r for r in rows if r["mint"]]
    for i in range(0, len(rows), 100):   # getMultipleAccounts: 100 счетов за запрос
        chunk = rows[i:i + 100]
        res = C.rpc("getMultipleAccounts", [[r["mint"] for r in chunk], {"encoding": "jsonParsed"}])
        for r, v in zip(chunk, (res or {}).get("value") or []):
            parsed = ((v or {}).get("data") or {}).get("parsed") or {}
            info = parsed.get("info") or {}
            r["is_mint"] = parsed.get("type") == "mint"
            r["mint_authority"] = bool(info.get("mintAuthority"))
            r["freeze_authority"] = bool(info.get("freezeAuthority"))
            r["program"] = "token-2022" if (v or {}).get("owner", "").startswith("Tokenz") else "spl-token"
        time.sleep(1)
    m = [r for r in rows if r.get("is_mint")]
    share = lambda k: round(100 * sum(1 for r in m if r.get(k)) / max(1, len(m)), 1)
    out = {"name": "top250_vs_new", "taken_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
           "data_attribution": "Data provided by CoinGecko (https://www.coingecko.com) · Solana JSON-RPC getMultipleAccounts",
           "top_tokens_with_solana_mint": len(m),
           "share_mint_authority_active": share("mint_authority"), "share_freeze_authority_active": share("freeze_authority"),
           "rows": m}
    out["signature"] = S.sign(out)
    return out


if __name__ == "__main__":
    r = run()
    d = ROOT / "data" / "compare"
    d.mkdir(parents=True, exist_ok=True)
    (d / "top250_latest.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in r.items() if k not in ("rows", "signature")}, ensure_ascii=False),
          "valid signature:", S.verify(r))
