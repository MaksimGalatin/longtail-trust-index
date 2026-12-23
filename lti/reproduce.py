# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Воспроизводимость: каждое опубликованное число пересчитывается из строк подписанных файлов.
    python -m lti.reproduce        # код 0 — всё совпало; код 1 — хоть одно число разошлось
Проверяется: подпись каждого снимка и замера, оценка доверия каждой строки из её четырёх проверок,
сводка новых токенов и сводка каждого замера выживаемости."""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any

from .index import _share
from .sign import verify

ROOT = Path(__file__).resolve().parents[1]


def _trust(r: dict[str, Any]) -> int:
    checks = [not r.get("mint_authority"), not r.get("freeze_authority"), (r.get("reserve_usd") or 0) >= 10_000,
              not ((r.get("buys_24h") or 0) >= 15 and (r.get("sells_24h") or 0) == 0)]
    return round(100 * sum(checks) / len(checks))


def check_snapshot(s: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    if not verify(s):
        bad.append("snapshot signature does not verify")
    rows = s["new_token_rows"]
    for r in rows:
        if _trust(r) != r["trust"]:
            bad.append(f"trust of {r['mint'][:8]}… is {r['trust']}, recomputed {_trust(r)}")
    nt = s["new_tokens"]
    liq = [r["reserve_usd"] for r in rows if r.get("reserve_usd") is not None]
    want = {"tokens_measured": len(rows),
            "trust_index_mean": round(statistics.mean(r["trust"] for r in rows), 1) if rows else None,
            "share_mint_authority_active": _share([bool(r["mint_authority"]) for r in rows]),
            "share_freeze_authority_active": _share([bool(r["freeze_authority"]) for r in rows]),
            "share_token2022": _share([r["program"] == "token-2022" for r in rows]),
            "share_liquidity_under_1k": _share([(r.get("reserve_usd") or 0) < 1_000 for r in rows]),
            "share_liquidity_under_10k": _share([(r.get("reserve_usd") or 0) < 10_000 for r in rows]),
            "share_buys_without_sells": _share([(r.get("buys_24h") or 0) >= 15 and (r.get("sells_24h") or 0) == 0 for r in rows]),
            "median_liquidity_usd": round(statistics.median(liq), 2) if liq else None}
    for k, v in want.items():
        if k in nt and nt[k] != v:
            bad.append(f"new_tokens.{k} published {nt[k]}, recomputed {v}")
    return bad


def check_survival(v: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    if not verify(v):
        bad.append(f"{v['snapshot']} after {v['hours_later']} h: signature does not verify")
    rows = v["rows"]
    for r in rows:
        dead = (r["after"] or 0) < 100 or (r["after"] or 0) <= 0.1 * r["before"]
        if dead != r["dead"] or ((r["after"] or 0) >= 1000) != r["alive"]:
            bad.append(f"pool {r['pool'][:8]}…: dead/alive flag does not follow from before/after")
    dead = [x for x in rows if x["dead"]]; alive = [x for x in rows if x["alive"]]
    mean = lambda xs: round(statistics.mean(x["trust"] for x in xs), 1) if xs else None
    want = {"pools_checked": len(rows), "share_dead": round(100 * len(dead) / len(rows), 1) if rows else None,
            "share_alive": round(100 * len(alive) / len(rows), 1) if rows else None,
            "trust_dead_vs_alive": f"{mean(dead)} vs {mean(alive)}"}
    for k, w in want.items():
        if v.get(k) != w:
            bad.append(f"survival {v['hours_later']} h: {k} published {v.get(k)}, recomputed {w}")
    return bad


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    problems: list[str] = []
    n_s = n_v = 0
    from .collect import decode_json_strict
    for p in sorted((ROOT / "data" / "snapshots").glob("*.json")):
        problems += [f"{p.name}: {x}" for x in check_snapshot(decode_json_strict(p.read_text(encoding="utf-8")))]
        n_s += 1
    for p in sorted((ROOT / "data" / "survival").glob("*.json")):
        problems += [f"{p.name}: {x}" for x in check_survival(decode_json_strict(p.read_text(encoding="utf-8")))]
        n_v += 1
    for x in problems:
        print("MISMATCH", x)
    print(f"reproduce: {n_s} snapshot(s), {n_v} survival check(s), mismatches {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
