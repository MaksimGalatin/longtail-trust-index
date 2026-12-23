# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Выживаемость: те же пулы из старого снимка читаются заново через GeckoTerminal (до 30 пулов за запрос).

    python -m lti.survival data/snapshots/<снимок>.json

«Умер» — ликвидность упала на 90 % и больше или стала меньше $100. «Жив» — ликвидность не меньше $1 000.
"""
from __future__ import annotations

import datetime as dt
import json
import statistics
import sys
import time
from pathlib import Path

from . import collect as C
from .sign import sign

ROOT = Path(__file__).resolve().parents[1]


def run(path: str) -> dict:
    snap = C.decode_json_strict(Path(path).read_text(encoding="utf-8"))
    rows = [r for r in snap["new_token_rows"] if r.get("pool") and r.get("reserve_usd")]
    now = {}
    addrs = [r["pool"] for r in rows]
    for i in range(0, len(addrs), 30):
        d = C.get(f"{C.GT}/networks/solana/pools/multi/{','.join(addrs[i:i + 30])}") or {}
        for p in d.get("data") or []:
            a = p.get("attributes") or {}
            now[a.get("address")] = C._f(a.get("reserve_in_usd"))
        time.sleep(3.5)
    out = []
    for r in rows:
        if r["pool"] not in now:
            continue
        after = now[r["pool"]] or 0.0
        dead = after < 100 or after <= 0.1 * r["reserve_usd"]
        out.append({"pool": r["pool"], "trust": r["trust"], "before": r["reserve_usd"], "after": after,
                    "dead": dead, "alive": after >= 1000})
    taken = dt.datetime.fromisoformat(snap["taken_at"])
    checked = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    dead = [x for x in out if x["dead"]]; alive = [x for x in out if x["alive"]]
    mean = lambda xs: round(statistics.mean(x["trust"] for x in xs), 1) if xs else None
    res = {"snapshot": Path(path).name, "checked_at": checked.isoformat(),
           "hours_later": round((checked - taken).total_seconds() / 3600, 1),
           "pools_checked": len(out), "pools_not_returned": len(rows) - len(out),
           "share_dead": round(100 * len(dead) / len(out), 1) if out else None,
           "share_alive": round(100 * len(alive) / len(out), 1) if out else None,
           "trust_dead_vs_alive": f"{mean(dead)} vs {mean(alive)}",
           "data_attribution": "On-chain data provided by GeckoTerminal (https://www.geckoterminal.com)", "rows": out}
    res["signature"] = sign(res)
    d = ROOT / "data" / "survival"; d.mkdir(parents=True, exist_ok=True)
    (d / f"{Path(path).stem}_after_{res['hours_later']}h.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    r = run(sys.argv[1])
    print(json.dumps({k: v for k, v in r.items() if k not in ("rows", "signature")}, ensure_ascii=False))
