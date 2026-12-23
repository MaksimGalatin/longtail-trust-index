# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Ранний сигнал: вероятность, что новый пул умрёт к проверке выживаемости. Логистическая регрессия на трёх
признаках из снимка (ликвидность, покупки, оценка доверия), проверка «оставь один» на тех же пулах.
Это одно окно наблюдения: модель обязана пройти проверку на следующем снимке, прежде чем ей верить."""
from __future__ import annotations

import math
from typing import Any

import numpy as np

from .extra import _join

FEATURES = ("log10 liquidity (USD)", "log10 buys", "trust score")


def _x(r: dict[str, Any]) -> list[float]:
    return [math.log10(1 + (r.get("reserve_usd") or 0)), math.log10(1 + (r.get("buys_24h") or 0)), (r.get("trust") or 0) / 100]


def _fit(Z: np.ndarray, y: np.ndarray, l2: float = 1.0, it: int = 3000, lr: float = 0.1) -> np.ndarray:
    Xb = np.c_[np.ones(len(Z)), Z]
    w = np.zeros(Xb.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-Xb @ w))
        w -= lr * (Xb.T @ (p - y) / len(y) + l2 * np.r_[0, w[1:]] / len(y))
    return w


def _auc(score: np.ndarray, y: np.ndarray) -> float:
    pos, neg = score[y == 1], score[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    return float(np.mean([(p > n) + 0.5 * (p == n) for p in pos for n in neg]))


def evaluate(snap: dict[str, Any], surv: dict[str, Any]) -> dict[str, Any]:
    rows = _join(snap, surv)
    X = np.array([_x(r) for r in rows], dtype=float)
    y = np.array([1.0 if r.get("dead") else 0.0 for r in rows])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    loo = np.empty(len(y))
    for i in range(len(y)):
        m = np.ones(len(y), bool)
        m[i] = False
        w = _fit(Z[m], y[m])
        loo[i] = 1 / (1 + np.exp(-(w[0] + Z[i] @ w[1:])))
    w = _fit(Z, y)
    # калибровка: предсказанная вероятность смерти (вне выборки) против фактической доли умерших в той же корзине
    cal = []
    for lo, hi in ((0, 0.2), (0.2, 0.5), (0.5, 1.01)):
        m = (loo >= lo) & (loo < hi)
        if m.any():
            cal.append({"predicted": f"{lo:.0%}–{min(hi, 1):.0%}", "pools": int(m.sum()), "mean_predicted": round(float(loo[m].mean()), 3),
                        "actual_dead": round(float(y[m].mean()), 3)})
    return {"calibration": cal, "pools": int(len(y)), "dead": int(y.sum()), "hours_later": surv.get("hours_later"),
            "auc_leave_one_out": round(_auc(loo, y), 3),
            "auc_single_feature": {f: round(_auc(Z[:, k], y), 3) for k, f in enumerate(FEATURES)},
            "weights_standardized": {f: round(float(w[k + 1]), 2) for k, f in enumerate(FEATURES)},
            "caveat": "one observation window; must be re-tested on the next snapshot (out of time) before it is trusted"}


def out_of_time(old: tuple[dict, dict], new: tuple[dict, dict]) -> dict[str, Any] | None:
    """Настоящая проверка: модель обучена на старом окне, оценивается на НОВОМ окне, которого не видела.
    auc_alive_at_start — то же, но без пулов, пустых уже в снимке: их «смерть» угадать нетрудно, и она завышает оценку."""
    ra, rb = _join(*old), _join(*new)
    if len(ra) < 20 or len(rb) < 20:
        return None
    Xa = np.array([_x(r) for r in ra], dtype=float); ya = np.array([1.0 if r.get("dead") else 0.0 for r in ra])
    Xb = np.array([_x(r) for r in rb], dtype=float); yb = np.array([1.0 if r.get("dead") else 0.0 for r in rb])
    if ya.sum() == 0 or yb.sum() == 0 or yb.sum() == len(yb):
        return None
    mu, sd = Xa.mean(0), Xa.std(0) + 1e-9
    w = _fit((Xa - mu) / sd, ya)
    p = 1 / (1 + np.exp(-(w[0] + ((Xb - mu) / sd) @ w[1:])))
    al = np.array([(r.get("before") or 0) >= 100 for r in rb], bool)
    return {"trained_on": old[1].get("snapshot"), "tested_on": new[1].get("snapshot"), "pools": int(len(yb)), "dead": int(yb.sum()),
            "auc_out_of_time": round(_auc(p, yb), 3), "pools_alive_at_start": int(al.sum()), "auc_alive_at_start": round(_auc(p[al], yb[al]), 3)}
