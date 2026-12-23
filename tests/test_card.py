# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Карточка для соцсетей и текст поста берут числа из подписанного снимка, а не из головы."""
import json
from pathlib import Path

from PIL import Image

from lti.card import render, share_text

ROOT = Path(__file__).resolve().parents[1]


def test_card_and_share_text_use_snapshot_numbers(tmp_path):
    snap = json.loads((ROOT / "data" / "latest.json").read_text(encoding="utf-8"))
    surv = json.loads(sorted((ROOT / "data" / "survival").glob("*.json"))[-1].read_text(encoding="utf-8"))
    p = render(snap, surv, tmp_path / "card.png")
    assert Image.open(p).size == (1200, 630)
    t = share_text(snap, surv)
    assert f"{surv['share_dead']:g}%" in t and str(surv["pools_checked"]) in t and "@coingecko_api" in t


def test_thread_posts_fit_x_and_carry_attribution():
    from lti.card import thread
    snap = json.loads((ROOT / "data" / "latest.json").read_text(encoding="utf-8"))
    surv = json.loads(sorted((ROOT / "data" / "survival").glob("*.json"))[-1].read_text(encoding="utf-8"))
    posts = thread(snap, surv, "https://maksimgalatin.github.io/longtail-trust-index/")
    assert 4 <= len(posts) <= 10 and all(len(p) <= 280 for p in posts)
    assert "@coingecko_api" in posts[-1] and f"{surv['share_dead']:g}%" in posts[1]
