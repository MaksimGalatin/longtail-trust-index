# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Как умирают пулы: часовые свечи GeckoTerminal (onchain-данные CoinGecko) каждого умершего пула.
«Выдернули» — в одной часовой свече цена упала на 90 % и больше (минимум ≤ 10 % открытия): ликвидность забрали разом.
«Угасание» — такого обвала в одной свече нет, пул вытек постепенно.
    python -m lti.death data/survival/<замер>.json"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path
from typing import Any

from . import collect as C
from .sign import sign

ROOT = Path(__file__).resolve().parents[1]


def classify(candles: list[list[float]]) -> dict[str, Any]:
    """candles: [ts, open, high, low, close, volume] по часам. Возвращает тип смерти и худшую часовую свечу."""
    worst = None
    for c in candles:
        o, l = float(c[1] or 0), float(c[3] or 0)
        if o > 0:
            drop = 1 - l / o
            if worst is None or drop > worst["drop"]:
                worst = {"ts": int(c[0]), "drop": round(drop, 4)}
    if not worst:
        return {"type": "unknown", "worst_hour_drop": None}
    return {"type": "pulled" if worst["drop"] >= 0.9 else "bled", "worst_hour_drop": worst["drop"], "worst_hour_ts": worst["ts"]}


def run(surv_path: str) -> dict[str, Any]:
    v = C.decode_json_strict(Path(surv_path).read_text(encoding="utf-8"))
    out = []
    for r in [x for x in v["rows"] if x["dead"]]:
        try:
            d = C.get(f"{C.GT}/networks/solana/pools/{r['pool']}/ohlcv/hour?aggregate=1&limit=48&currency=usd", tries=5, pause=25) or {}
        except Exception:
            d = {}
        rows = (((d.get("data") or {}).get("attributes") or {}).get("ohlcv_list")) or []
        out.append({"pool": r["pool"], "trust": r["trust"], "before": r["before"], "after": r["after"], **classify(rows), "candles": len(rows)})
        time.sleep(2.2)
    kinds = {k: sum(1 for x in out if x["type"] == k) for k in ("pulled", "bled", "unknown")}
    res = {"survival_file": Path(surv_path).name, "checked_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
           "dead_pools": len(out), "types": kinds,
           "method": "hourly GeckoTerminal candles of each dead pool; 'pulled' = one hour where the low is ≤10% of the open; 'bled' = no such hour",
           "data_attribution": "On-chain data provided by GeckoTerminal (https://www.geckoterminal.com)", "rows": out}
    res["signature"] = sign(res)
    p = ROOT / "data" / "death" / f"{Path(surv_path).stem}_death.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    r = run(sys.argv[1])
    print(json.dumps({k: v for k, v in r.items() if k not in ("rows", "signature")}, ensure_ascii=False))
