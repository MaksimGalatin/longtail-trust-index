# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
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


def test_checkpoint_logic_picks_the_right_point(monkeypatch, tmp_path):
    import ci_daily as C
    import datetime as dt
    snaps = tmp_path / "data" / "snapshots"; surv = tmp_path / "data" / "survival"
    snaps.mkdir(parents=True); surv.mkdir(parents=True)
    taken = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=6.5)).isoformat()
    (snaps / "S.json").write_text(json.dumps({"taken_at": taken}), encoding="utf-8")
    monkeypatch.setattr(C, "ROOT", tmp_path)
    assert C.checkpoint_due() is not None                       # 6.5 h: точка 6 h ещё не снята
    (surv / "S_after_6.5h.json").write_text(json.dumps({"hours_later": 6.5}), encoding="utf-8")
    assert C.checkpoint_due() is None                           # снята — повторно не снимаем


def test_activity_cut_adds_up():
    from lti.extra import by_activity
    cut = by_activity(SNAP, SURV)
    assert sum(x["pools"] for x in cut) == len(SURV["rows"])


def test_model_reports_honest_out_of_sample_numbers():
    from lti.model import evaluate
    m = evaluate(SNAP, SURV)
    assert m["pools"] == len(SURV["rows"]) and 0.5 <= m["auc_leave_one_out"] <= 1.0 and "re-tested" in m["caveat"]


def test_top250_comparison_is_signed_and_sane():
    from lti import sign as S
    p = ROOT / "data" / "compare" / "top250_latest.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    assert S.verify(d) and d["top_tokens_with_solana_mint"] >= 200 and 0 <= d["share_mint_authority_active"] <= 100


def test_publish_outputs(tmp_path):
    from lti.publish import day_over_day, json_feed, launchpad_ranking, token_page
    assert day_over_day([SNAP]) is None
    two = day_over_day([SNAP, {**SNAP, "new_tokens": {**SNAP["new_tokens"], "trust_index_mean": SNAP["new_tokens"]["trust_index_mean"] + 1}}])
    assert two["changes"]["trust_index_mean"]["delta"] == 1.0
    assert json_feed([SNAP], [SURV])["items"] and all(x["pools"] >= 5 for x in launchpad_ranking(SNAP, SURV))
    assert "Trust" in token_page(SNAP["new_token_rows"][0], SNAP, True)


def test_name_copies_and_extensions():
    from lti.extra import by_name_copy, name_clusters, risky_extensions_share
    nc = name_clusters(SNAP)
    assert 0 <= nc["share_sharing_a_name"] <= 100 and sum(x["pools"] for x in by_name_copy(SNAP, SURV)) == len(SURV["rows"])
    assert risky_extensions_share(SNAP)["tokens"] == len(SNAP["raw"]["mint_facts"])


def test_copies_sentence_follows_the_numbers():
    from lti.extra import copies_sentence
    g = lambda n, p, lo, hi: {"group": n, "dead_pct": p, "pools": 60, "ci_low": lo, "ci_high": hi}
    assert "less often" in copies_sentence([g("unique name", 20.9, 12.9, 32.1), g("copied name", 16.4, 9.2, 27.6)])
    assert "more often" in copies_sentence([g("unique name", 12.7, 6.3, 24), g("copied name", 25, 15.5, 37.7)])
    assert "overlap" not in copies_sentence([g("unique name", 5, 2, 9), g("copied name", 60, 45, 70)])


def _window(name, hours):
    d = ROOT / "data"
    return (json.loads((d / "snapshots" / f"{name}.json").read_text(encoding="utf-8")),
            json.loads((d / "survival" / f"{name}_after_{hours}h.json").read_text(encoding="utf-8")))


def test_pools_empty_at_start_are_reported():
    """Числа README и карточки конкурса: доли без пулов, которые были пусты уже в снимке."""
    from lti.extra import alive_at_start
    a, b = alive_at_start(_window("20261214T1529Z", "7.0")[1]), alive_at_start(_window("20261214T2308Z", "6.1")[1])
    assert (a["dead"], a["pools_checked"], a["share_dead"], a["empty_counted_dead"]) == (17, 106, 16.0, 4)
    assert (b["dead"], b["pools_checked"], b["share_dead"], b["empty_counted_dead"]) == (12, 116, 10.3, 12)


def test_out_of_time_auc_with_and_without_empty_pools():
    from lti.model import out_of_time
    o = out_of_time(_window("20261214T1529Z", "2.6"), _window("20261214T2308Z", "3.5"))
    assert o["auc_out_of_time"] == 0.91 and o["pools_alive_at_start"] == 116 and 0.84 <= o["auc_alive_at_start"] <= 0.86
