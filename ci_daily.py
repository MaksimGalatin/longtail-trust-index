# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Шаг ежедневного прогона в GitHub Actions: перечитать пулы прошлого снимка ровно один раз, когда ему ≥ 20 часов.
    python ci_daily.py survival"""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

from lti.collect import decode_json_strict

ROOT = Path(__file__).resolve().parent


CHECKPOINTS = (1.0, 6.0, 24.0)   # часы после снимка: «кривая смерти» новых пулов


def checkpoint_due() -> Path | None:
    """Ближайшая не снятая точка кривой (1, 6, 24 ч) для последнего снимка; допуск — до следующей точки."""
    snaps = sorted((ROOT / "data" / "snapshots").glob("*.json"))
    if not snaps:
        return None
    snap = snaps[-1]
    taken = dt.datetime.fromisoformat(decode_json_strict(snap.read_text(encoding="utf-8"))["taken_at"])
    age_h = (dt.datetime.now(dt.timezone.utc) - taken).total_seconds() / 3600
    done = [decode_json_strict(p.read_text(encoding="utf-8")).get("hours_later", 0) for p in (ROOT / "data" / "survival").glob(f"{snap.stem}_after_*.json")]
    for i, cp in enumerate(CHECKPOINTS):
        nxt = CHECKPOINTS[i + 1] if i + 1 < len(CHECKPOINTS) else 48.0
        if cp <= age_h < nxt and not any(cp * 0.8 <= h < nxt for h in done):
            return snap
    print(f"checkpoint: not due (snapshot {snap.name}, age {age_h:.1f} h, checks {sorted(done)})")
    return None


def survivals_due(min_age_h: float = 18.0, window_h: float = 72.0) -> list[Path]:
    """Все снимки последних трёх суток, которым уже не меньше 18 часов и у которых ещё нет замера в 18 часов и старше.
    Так ежедневный прогон перечитывает и вчерашний, и ночной снимок, а не только самый последний."""
    out = []
    now = dt.datetime.now(dt.timezone.utc)
    for snap in sorted((ROOT / "data" / "snapshots").glob("*.json")):
        taken = dt.datetime.fromisoformat(decode_json_strict(snap.read_text(encoding="utf-8"))["taken_at"])
        age_h = (now - taken).total_seconds() / 3600
        done = [decode_json_strict(p.read_text(encoding="utf-8")).get("hours_later", 0) for p in (ROOT / "data" / "survival").glob(f"{snap.stem}_after_*.json")]
        if min_age_h <= age_h <= window_h and not any(h >= min_age_h for h in done):
            out.append(snap)
    print(f"survival: due {[p.name for p in out]}")
    return out


def survival_due() -> Path | None:
    snaps = sorted((ROOT / "data" / "snapshots").glob("*.json"))
    if not snaps:
        return None
    snap = snaps[-1]
    taken = dt.datetime.fromisoformat(decode_json_strict(snap.read_text(encoding="utf-8"))["taken_at"])
    age_h = (dt.datetime.now(dt.timezone.utc) - taken).total_seconds() / 3600
    done = [decode_json_strict(p.read_text(encoding="utf-8")) for p in (ROOT / "data" / "survival").glob(f"{snap.stem}_after_*.json")]
    if age_h < 20 or any(d.get("hours_later", 0) >= 20 for d in done):
        print(f"survival: not due (snapshot {snap.name}, age {age_h:.1f} h, checks {[d.get('hours_later') for d in done]})")
        return None
    return snap


if __name__ == "__main__" and sys.argv[1:] in (["survival"], ["checkpoint"]):
    due = survivals_due() if sys.argv[1] == "survival" else [s for s in [checkpoint_due()] if s]
    for s in due:
        subprocess.run([sys.executable, "-X", "utf8", "-m", "lti.survival", str(s.relative_to(ROOT))], cwd=ROOT, check=True)
