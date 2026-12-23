# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Разрезы и точность: выживаемость по площадкам запуска и по корзинам оценки, доверительные интервалы Уилсона,
простые SVG-графики и выгрузка CSV. Всё считается из подписанного снимка и подписанной проверки выживаемости."""
from __future__ import annotations

import csv
import io
import math
from typing import Any


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95 % доверительный интервал доли k/n (Уилсон): честная погрешность на малых выборках."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(100 * max(0.0, c - h), 1), round(100 * min(1.0, c + h), 1))


def _snapshot_of(snap: dict[str, Any], surv: dict[str, Any]) -> dict[str, Any]:
    """Проверка выживаемости относится к своему снимку (surv["snapshot"]); если сайт уже показывает более новый,
    разрезы считаются по тому снимку, чьи пулы перечитывались, а не по новому."""
    from pathlib import Path
    from .collect import decode_json_strict
    pools = {r["pool"] for r in snap["new_token_rows"]}
    if any(s["pool"] in pools for s in surv["rows"]):
        return snap
    p = Path(__file__).resolve().parents[1] / "data" / "snapshots" / surv.get("snapshot", "")
    return decode_json_strict(p.read_text(encoding="utf-8")) if p.is_file() else snap


def _join(snap: dict[str, Any], surv: dict[str, Any]) -> list[dict[str, Any]]:
    snap = _snapshot_of(snap, surv)
    by_pool = {r["pool"]: r for r in snap["new_token_rows"]}
    return [{**by_pool[s["pool"]], **s} for s in surv["rows"] if s["pool"] in by_pool]


def _group(rows: list[dict[str, Any]], key) -> list[dict[str, Any]]:
    g: dict[str, list] = {}
    for r in rows:
        g.setdefault(key(r), []).append(r)
    out = []
    for k, rs in g.items():
        n, dead = len(rs), sum(1 for r in rs if r.get("dead"))
        lo, hi = wilson(dead, n)
        out.append({"group": k, "pools": n, "dead": dead, "dead_pct": round(100 * dead / n, 1), "ci_low": lo, "ci_high": hi})
    return sorted(out, key=lambda x: -x["pools"])


def by_launchpad(snap: dict[str, Any], surv: dict[str, Any]) -> list[dict[str, Any]]:
    return _group(_join(snap, surv), lambda r: r.get("dex") or "unknown")


def by_trust(snap: dict[str, Any], surv: dict[str, Any]) -> list[dict[str, Any]]:
    def b(r):
        t = r.get("trust") or 0
        return "100" if t >= 100 else ("75–99" if t >= 75 else ("50–74" if t >= 50 else "0–49"))
    order = {"100": 0, "75–99": 1, "50–74": 2, "0–49": 3}
    return sorted(_group(_join(snap, surv), b), key=lambda x: order[x["group"]])


def by_activity(snap: dict[str, Any], surv: dict[str, Any]) -> list[dict[str, Any]]:
    """Активность пула в момент снимка (покупки за 24 ч): живой спрос против пустых пулов."""
    def b(r):
        n = r.get("buys_24h") or 0
        return "0–14 buys" if n < 15 else ("15–99 buys" if n < 100 else "100+ buys")
    order = {"0–14 buys": 0, "15–99 buys": 1, "100+ buys": 2}
    return sorted(_group(_join(snap, surv), b), key=lambda x: order[x["group"]])


def svg_bars(rows: list[dict[str, Any]], title: str) -> str:
    """Горизонтальные столбцы «доля умерших» с полосой доверительного интервала; без внешних библиотек."""
    w, rh, left = 440, 32, 158
    h = 40 + rh * len(rows)
    sx = (w - left - 60) / 100
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{title}" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-width:440px">',
             f'<text x="0" y="18" fill="currentColor" font-size="14" font-weight="600">{title}</text>']
    for i, r in enumerate(rows):
        y = 34 + i * rh
        parts.append(f'<text x="0" y="{y + 15}" fill="currentColor" font-size="13">{r["group"]} ({r["pools"]})</text>')
        parts.append(f'<rect x="{left}" y="{y + 4}" width="{r["dead_pct"] * sx:.1f}" height="14" fill="#f85149" rx="3"/>')
        parts.append(f'<line x1="{left + r["ci_low"] * sx:.1f}" x2="{left + r["ci_high"] * sx:.1f}" y1="{y + 11}" y2="{y + 11}" stroke="currentColor" stroke-width="2"/>')
        parts.append(f'<text x="{left + max(r["dead_pct"], r["ci_high"]) * sx + 6:.1f}" y="{y + 15}" fill="currentColor" font-size="12">{r["dead_pct"]:g}%</text>')
    parts.append("</svg>")
    return "".join(parts)


def tokens_csv(snap: dict[str, Any], surv: dict[str, Any] | None) -> str:
    dead = {s["pool"]: s for s in (surv or {}).get("rows", [])}
    cols = ["mint", "name", "dex", "pool", "created", "trust", "mint_authority", "freeze_authority", "reserve_usd",
            "fdv_usd", "volume_24h_usd", "buys_24h", "sells_24h", "program", "dead_after_survival_check"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in snap["new_token_rows"]:
        s = dead.get(r["pool"])
        w.writerow([r.get(c) for c in cols[:-1]] + [("" if s is None else bool(s.get("dead")))])
    return buf.getvalue()


def _base_name(r: dict[str, Any]) -> str:
    return (r.get("name") or "").split(" / ")[0].strip().lower()


def name_clusters(snap: dict[str, Any]) -> dict[str, Any]:
    """Копии хайпа: сколько новых токенов делят одно имя в одном окне наблюдения."""
    from collections import Counter
    c = Counter(_base_name(r) for r in snap["new_token_rows"] if _base_name(r))
    dup = {n: k for n, k in c.items() if k > 1}
    n_dup = sum(dup.values())
    return {"tokens": len(snap["new_token_rows"]), "tokens_sharing_a_name": n_dup,
            "share_sharing_a_name": round(100 * n_dup / max(1, len(snap["new_token_rows"])), 1),
            "top": sorted(dup.items(), key=lambda x: -x[1])[:8]}


def by_name_copy(snap: dict[str, Any], surv: dict[str, Any]) -> list[dict[str, Any]]:
    from collections import Counter
    base = _snapshot_of(snap, surv)
    c = Counter(_base_name(r) for r in base["new_token_rows"])
    return _group(_join(snap, surv), lambda r: "copied name" if c.get(_base_name(r), 0) > 1 else "unique name")


def alive_at_start(surv: dict[str, Any], usd: float = 100.0) -> dict[str, Any]:
    """Замер без пулов, которые уже в снимке держали меньше $100: «смерть» такого пула — не событие, он был пуст до наблюдения."""
    rows = [r for r in surv["rows"] if (r.get("before") or 0) >= usd]
    dead = sum(1 for r in rows if r.get("dead"))
    lo, hi = wilson(dead, len(rows)) if rows else (0.0, 0.0)
    return {**surv, "rows": rows, "pools_checked": len(rows), "dead": dead, "share_dead": round(100 * dead / len(rows), 1) if rows else 0.0,
            "ci": (lo, hi), "empty_at_start": len(surv["rows"]) - len(rows),
            "empty_counted_dead": sum(1 for r in surv["rows"] if r.get("dead") and (r.get("before") or 0) < usd)}


def copies_sentence(groups: list[dict[str, Any]]) -> str:
    """Вывод о копиях строится из чисел: во втором окне он перевернулся, жёсткая фраза в шаблоне соврала бы."""
    g = {x["group"]: x for x in groups}
    c, u = g.get("copied name"), g.get("unique name")
    nums = "; ".join(f"{x['group']} {x['dead_pct']:g}% of {x['pools']} (95% CI {x['ci_low']:g}–{x['ci_high']:g}%)" for x in groups) + "."
    if not c or not u:
        return nums
    word = "more often" if c["dead_pct"] > u["dead_pct"] else "less often" if c["dead_pct"] < u["dead_pct"] else "equally often"
    overlap = c["ci_low"] <= u["ci_high"] and u["ci_low"] <= c["ci_high"]
    return f"Share dead: {nums} Copied names died {word} in this window" + (", but the intervals overlap: no proven difference." if overlap else ".")


def risky_extensions_share(snap: dict[str, Any]) -> dict[str, Any]:
    from collections import Counter
    mf = (snap.get("raw") or {}).get("mint_facts") or {}
    ext = Counter(e for v in mf.values() if v for e in (v.get("extensions") or []))
    risky = ("permanentDelegate", "transferHook", "transferFeeConfig", "nonTransferable", "defaultAccountState", "pausableConfig")
    return {"tokens": len(mf), "counts": {k: ext.get(k, 0) for k in risky}}



def survival_series(survs: list[dict[str, Any]]) -> dict[str, Any]:
    """Несколько замеров одних и тех же пулов: когда умирают (к какому замеру) и сколько «умерших» вернулись.
    Воскрешение — пул был мёртв в раннем замере и снова держит не меньше $1 000 в позднем."""
    if survs:   # серия — только замеры одного снимка (последнего переданного)
        snap_name = survs[-1].get("snapshot")
        survs = [v for v in survs if v.get("snapshot") == snap_name]
    survs = sorted(survs, key=lambda v: v.get("hours_later") or 0)
    if len(survs) < 2:
        return {"checks": [v.get("hours_later") for v in survs], "steps": [], "resurrected": 0, "resurrected_pools": []}
    steps, res_pools = [], []
    for a, b in zip(survs, survs[1:]):
        da = {r["pool"]: r for r in a["rows"]}
        db = {r["pool"]: r for r in b["rows"]}
        common = [p for p in da if p in db]
        newly_dead = [p for p in common if not da[p]["dead"] and db[p]["dead"]]
        back = [p for p in common if da[p]["dead"] and db[p]["alive"]]
        res_pools += back
        steps.append({"from_h": a["hours_later"], "to_h": b["hours_later"], "pools": len(common),
                      "newly_dead": len(newly_dead), "resurrected": len(back),
                      "dead_at_start": sum(1 for p in common if da[p]["dead"]), "dead_at_end": sum(1 for p in common if db[p]["dead"])})
    return {"checks": [v["hours_later"] for v in survs], "steps": steps, "resurrected": len(res_pools), "resurrected_pools": res_pools}


def pump_migration(snap: dict[str, Any], surv: dict[str, Any]) -> list[dict[str, Any]]:
    """pump.fun до и после миграции: пулы на кривой запуска (dex pump-fun) против уже переехавших в PumpSwap."""
    stage = {"pump-fun": "on the pump.fun curve", "pumpswap": "migrated to PumpSwap"}
    rows = [r for r in _join(snap, surv) if r.get("dex") in stage]
    return _group(rows, lambda r: stage[r["dex"]])


def badge_svg(label: str, value: str, color: str) -> str:
    """Значок в стиле shields: две плашки, текст без внешних шрифтов. Ширина считается по длине строк."""
    import html as _h
    lw, vw = 6 * len(label) + 12, 6 * len(value) + 12
    w = lw + vw
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="20" role="img" aria-label="{_h.escape(label)}: {_h.escape(value)}">'
            f'<title>{_h.escape(label)}: {_h.escape(value)}</title><rect width="{lw}" height="20" fill="#30363d"/>'
            f'<rect x="{lw}" width="{vw}" height="20" fill="{color}"/>'
            f'<g fill="#fff" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">'
            f'<text x="6" y="14">{_h.escape(label)}</text><text x="{lw + 6}" y="14">{_h.escape(value)}</text></g></svg>')


def trust_color(score: float | None) -> str:
    if score is None:
        return "#6e7681"
    return "#1a7f37" if score >= 75 else "#9a6700" if score >= 50 else "#cf222e"



def auc(scores_pos: list[float], scores_neg: list[float]) -> float | None:
    """Площадь под ROC через Манна–Уитни: доля пар (умерший, живой), где у умершего оценка выше (ничья — половина)."""
    if not scores_pos or not scores_neg:
        return None
    s = sum((1.0 if a > b else 0.5 if a == b else 0.0) for a in scores_pos for b in scores_neg)
    return round(s / (len(scores_pos) * len(scores_neg)), 3)


def gt_vs_trust(snap: dict[str, Any], surv: dict[str, Any]) -> dict[str, Any] | None:
    """Что лучше отделяет умершие пулы от живых: GT Score CoinGecko или четыре наши проверки.
    Оценки сняты в момент снимка, исход — в замере выживаемости. AUC 0,5 — не лучше монетки.
    Для «риска» берём обратную величину: низкая оценка должна означать смерть."""
    rows = [r for r in _join(snap, surv) if r.get("cg_gt_score") is not None]
    if len(rows) < 10:
        return None
    dead = [r for r in rows if r["dead"]]; live = [r for r in rows if not r["dead"]]
    return {"pools": len(rows), "dead": len(dead),
            "auc_gt_score": auc([-r["cg_gt_score"] for r in dead], [-r["cg_gt_score"] for r in live]),
            "auc_trust": auc([-r["trust"] for r in dead], [-r["trust"] for r in live]),
            "auc_top10": auc([r.get("cg_top10_pct") or 0 for r in dead], [r.get("cg_top10_pct") or 0 for r in live])}
