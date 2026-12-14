# SPDX-License-Identifier: MIT
"""Разрезы выживаемости, интервалы Уилсона и CSV считаются из подписанных файлов и сходятся с итогом."""
import csv
import io
import json
from pathlib import Path

from lti.extra import by_launchpad, by_trust, tokens_csv, wilson

ROOT = Path(__file__).resolve().parents[1]
SNAP = json.loads((ROOT / "data" / "latest.json").read_text(encoding="utf-8"))
SURV = json.loads(sorted((ROOT / "data" / "survival").glob("*.json"))[-1].read_text(encoding="utf-8"))


def test_wilson_known_values():
    assert wilson(0, 0) == (0.0, 0.0)
    lo, hi = wilson(21, 111)
    assert lo < 18.9 < hi and 12 <= lo <= 14 and 26 <= hi <= 28


def test_cuts_add_up_to_the_signed_survival_total():
    dead_total = sum(1 for r in SURV["rows"] if r["dead"])
    for cut in (by_launchpad(SNAP, SURV), by_trust(SNAP, SURV)):
        assert sum(x["pools"] for x in cut) == len(SURV["rows"]) and sum(x["dead"] for x in cut) == dead_total


def test_csv_has_one_row_per_token():
    rows = list(csv.DictReader(io.StringIO(tokens_csv(SNAP, SURV))))
    assert len(rows) == len(SNAP["new_token_rows"]) and rows[0]["mint"] == SNAP["new_token_rows"][0]["mint"]


def test_cuts_follow_the_snapshot_the_survival_check_belongs_to():
    newer = {**SNAP, "new_token_rows": [{**r, "pool": "other_" + r["pool"]} for r in SNAP["new_token_rows"]]}
    assert sum(x["pools"] for x in by_trust(newer, SURV)) == len(SURV["rows"])
