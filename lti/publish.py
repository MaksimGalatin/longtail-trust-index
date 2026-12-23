# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Дополнительные выходы сайта из тех же подписанных файлов: тред файлом, лента JSON Feed, рейтинг площадок,
сравнение двух последних снимков, страница каждого токена. Ничего не считается заново «из головы»."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://maksimgalatin.github.io/longtail-trust-index/"
ATTR = ('Data provided by <a href="https://www.coingecko.com">CoinGecko</a> · On-chain data provided by '
        '<a href="https://www.geckoterminal.com">GeckoTerminal</a>')
e = html.escape


def launchpad_ranking(snap: dict[str, Any], surv: dict[str, Any] | None, min_pools: int = 5) -> list[dict[str, Any]]:
    """Площадки с достаточной выборкой, от самой «живучей» к самой смертельной, по нижней границе интервала доли живых."""
    if not surv:
        return []
    from .extra import by_launchpad
    rows = [x for x in by_launchpad(snap, surv) if x["pools"] >= min_pools]
    return sorted(rows, key=lambda x: (x["ci_high"], x["dead_pct"]))


def day_over_day(snaps: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Что изменилось между двумя последними снимками (в процентных пунктах)."""
    if len(snaps) < 2:
        return None
    a, b = snaps[-2]["new_tokens"], snaps[-1]["new_tokens"]
    keys = ["trust_index_mean", "share_liquidity_under_1k", "share_liquidity_under_10k", "share_token2022", "median_liquidity_usd"]
    return {"from": snaps[-2]["taken_at"], "to": snaps[-1]["taken_at"],
            "changes": {k: {"before": a.get(k), "after": b.get(k), "delta": round((b.get(k) or 0) - (a.get(k) or 0), 2)} for k in keys}}


def json_feed(snaps: list[dict[str, Any]], survs: list[dict[str, Any]]) -> dict[str, Any]:
    items = [{"id": f"snapshot-{s['taken_at']}", "url": SITE, "date_published": s["taken_at"],
              "title": f"Snapshot {s['taken_at'][:16].replace('T', ' ')} UTC — {s['new_tokens']['tokens_measured']} new Solana tokens",
              "content_text": (f"Trust index mean {s['new_tokens']['trust_index_mean']}; under $10k liquidity "
                               f"{s['new_tokens']['share_liquidity_under_10k']}%; Token-2022 {s['new_tokens']['share_token2022']}%. Signed Ed25519 + ML-DSA-87.")}
             for s in snaps]
    items += [{"id": f"survival-{v['snapshot']}-{v['hours_later']}", "url": SITE, "date_published": v["checked_at"],
               "title": f"Survival after {v['hours_later']:g} h — {v['share_dead']:g}% of {v['pools_checked']} pools dead",
               "content_text": f"Same pools as snapshot {v['snapshot']}; still ≥ $1,000: {v['share_alive']:g}%. Signed."} for v in survs]
    items.sort(key=lambda x: x["date_published"], reverse=True)
    return {"version": "https://jsonfeed.org/version/1.1", "title": "Long-Tail Trust Index — Solana", "home_page_url": SITE,
            "feed_url": SITE + "feed.json", "description": "Signed snapshots and survival checks of the newest Solana tokens. "
            "Data provided by CoinGecko · On-chain data provided by GeckoTerminal.", "items": items}


def token_page(r: dict[str, Any], snap: dict[str, Any], dead: bool | None) -> str:
    checks = [("mint authority revoked", not r.get("mint_authority")), ("freeze authority revoked", not r.get("freeze_authority")),
              ("liquidity ≥ $10,000", (r.get("reserve_usd") or 0) >= 10_000),
              ("sells seen when there were ≥ 15 buys", not ((r.get("buys_24h") or 0) >= 15 and not (r.get("sells_24h") or 0)))]
    li = "".join(f"<li>{'✔' if ok else '✘'} {e(n)}</li>" for n, ok in checks)
    fate = "" if dead is None else (f"<p><b>{'Dead' if dead else 'Still alive'}</b> at the survival check (lost ≥ 90 % of liquidity or under $100 = dead).</p>")
    name = e(r.get("name") or r["mint"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name} — trust {r.get('trust')}/100 · Long-Tail Trust Index</title>
<meta name="description" content="{name}: trust {r.get('trust')}/100 in the signed snapshot of {e(snap['taken_at'][:16])} UTC.">
<style>body{{font:16px/1.55 system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 18px;background:#0b0f14;color:#e6edf3}}a{{color:#58a6ff}}code{{word-break:break-all}}</style></head><body>
<p><a href="../index.html">← Long-Tail Trust Index</a></p><h1>{name}</h1>
<p>Mint <code>{e(r['mint'])}</code> · pool on {e(r.get('dex') or '?')} · created {e(str(r.get('created'))[:16])}</p>
<p style="font-size:28px"><b>Trust {r.get('trust')}/100</b></p><ul>{li}</ul>{fate}
<p>Liquidity ${(r.get('reserve_usd') or 0):,.0f} · 24 h buys / sells {r.get('buys_24h')} / {r.get('sells_24h')} · program {e(str(r.get('program')))}</p>
<p style="color:#9fb0c3;font-size:14px">From the signed snapshot {e(snap['taken_at'])}. A high score is not a safety guarantee: in our first window (14 Dec 2026, 15:29 UTC) 11 of 12 perfect-score pools were dead within hours, in the second 3 of 3. {ATTR}.</p></body></html>"""


def write_all(snap: dict[str, Any], surv: dict[str, Any] | None, out: Path, thread_posts: list[str]) -> dict[str, int]:
    from .collect import decode_json_strict
    snaps = [decode_json_strict(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data" / "snapshots").glob("*.json"))]
    survs = [decode_json_strict(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data" / "survival").glob("*.json"))]
    (out / "thread.md").write_text("\n\n".join(thread_posts) + "\n", encoding="utf-8")
    (out / "feed.json").write_text(json.dumps(json_feed(snaps, survs), ensure_ascii=False, indent=1), encoding="utf-8")
    dod = day_over_day(snaps)
    (out / "data" / "day_over_day.json").write_text(json.dumps(dod, ensure_ascii=False, indent=1), encoding="utf-8")
    dead = {s["pool"]: bool(s.get("dead")) for s in (surv or {}).get("rows", [])}
    (out / "t").mkdir(exist_ok=True)
    n = 0
    from .extra import badge_svg, trust_color
    sig = (snap.get("signature") or {}).get("sha256")
    for r in snap["new_token_rows"]:
        (out / "t" / f"{r['mint']}.html").write_text(token_page(r, snap, dead.get(r["pool"])), encoding="utf-8")
        d = dead.get(r["pool"])
        api = {"mint": r["mint"], "name": r.get("name"), "dex": r.get("dex"), "pool": r.get("pool"), "created": r.get("created"),
               "trust": r.get("trust"), "checks": {"mint_authority_revoked": not r.get("mint_authority"), "freeze_authority_revoked": not r.get("freeze_authority"),
               "liquidity_at_least_10k": (r.get("reserve_usd") or 0) >= 10_000,
               "sells_seen_with_many_buys": not ((r.get("buys_24h") or 0) >= 15 and not (r.get("sells_24h") or 0))},
               "liquidity_usd": r.get("reserve_usd"), "program": r.get("program"),
               "survival": None if d is None else {"dead": d, "hours_later": (surv or {}).get("hours_later")},
               "snapshot_taken_at": snap.get("taken_at"), "snapshot_sha256": sig,
               "data_attribution": "Data provided by CoinGecko (https://www.coingecko.com) · On-chain data provided by GeckoTerminal (https://www.geckoterminal.com)"}
        (out / "t" / f"{r['mint']}.json").write_text(json.dumps(api, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "t" / f"{r['mint']}.svg").write_text(badge_svg("LTI trust", f"{r.get('trust')}/100" + (" · dead" if d else ""), trust_color(r.get("trust")) if not d else "#cf222e"), encoding="utf-8")
        n += 1
    nt = snap["new_tokens"]
    val = f"{nt['tokens_measured']} new tokens" + (f" · {surv['share_dead']:g}% dead in {surv['hours_later']:g} h" if surv else "")
    (out / "badge.svg").write_text(badge_svg("Long-Tail Trust Index", val, "#cf222e" if surv and surv["share_dead"] >= 10 else "#9a6700"), encoding="utf-8")
    return {"token_pages": n, "feed_items": len(json_feed(snaps, survs)["items"]), "snapshots": len(snaps)}
