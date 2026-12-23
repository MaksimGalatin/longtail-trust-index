# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Воспроизводимость ловит подмену: изменённое число в сводке или строке даёт расхождение."""
import copy
import glob
import json

from lti.extra import badge_svg, pump_migration, survival_series
from lti.reproduce import check_snapshot, check_survival

SNAP = json.load(open(sorted(glob.glob("data/snapshots/*.json"))[-1], encoding="utf-8"))
SURVS = [json.load(open(p, encoding="utf-8")) for p in sorted(glob.glob("data/survival/*.json"))]


def test_published_numbers_reproduce():
    assert check_snapshot(SNAP) == [] and all(check_survival(v) == [] for v in SURVS)


def test_tampering_is_caught():
    s = copy.deepcopy(SNAP); s["new_tokens"]["trust_index_mean"] = 99.9
    assert any("trust_index_mean" in x or "signature" in x for x in check_snapshot(s))
    s = copy.deepcopy(SNAP); s["new_token_rows"][0]["trust"] = 1
    assert any("trust of" in x for x in check_snapshot(s))
    v = copy.deepcopy(SURVS[-1]); v["share_dead"] = 1.0
    assert any("share_dead" in x for x in check_survival(v))


def test_series_migration_badge():
    first = [v for v in SURVS if v["snapshot"] == "20261214T1529Z.json"]
    ser = survival_series(first)
    assert ser["checks"] == sorted(ser["checks"]) and all(st["pools"] > 0 for st in ser["steps"])
    mig = pump_migration(SNAP, SURVS[-1])
    last = SURVS[-1]["snapshot"]   # серия — все замеры одного, последнего снимка; их число растёт каждый день
    assert survival_series(SURVS)["checks"] == sorted(v["hours_later"] for v in SURVS if v["snapshot"] == last)
    assert {x["group"] for x in mig} <= {"on the pump.fun curve", "migrated to PumpSwap"}
    svg = badge_svg("LTI", "5/10", "#000")
    assert svg.startswith("<svg") and "LTI: 5/10" in svg


def test_auc_and_gt_vs_trust():
    from lti.extra import auc, gt_vs_trust
    assert auc([3, 4], [1, 2]) == 1.0 and auc([1], [1]) == 0.5 and auc([], [1]) is None
    s = copy.deepcopy(SNAP)
    for i, r in enumerate(s["new_token_rows"]):
        r["cg_gt_score"] = float(i % 7) * 10
        r["cg_top10_pct"] = 50.0
    v = SURVS[-1]
    g = gt_vs_trust(s, v)
    assert g is None or (0 <= g["auc_gt_score"] <= 1 and 0 <= g["auc_trust"] <= 1)
