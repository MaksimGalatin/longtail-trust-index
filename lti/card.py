# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Карточка 1200×630 для соцсетей (og:image) и готовый текст поста. Все числа берутся из подписанного снимка
и проверки выживаемости — те же, что на странице."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
BG, PAN, TX, MUT, RED, ACC = (11, 15, 20), (20, 27, 36), (236, 241, 246), (160, 176, 195), (248, 81, 73), (88, 166, 255)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    names = (["arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"])
    for n in names:
        for p in (n, f"C:/Windows/Fonts/{n}", f"/usr/share/fonts/truetype/dejavu/{n}"):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def headline(snap: dict[str, Any], surv: dict[str, Any] | None) -> list[tuple[str, str]]:
    nt, live = snap["new_tokens"], snap.get("clone_pressure_live") or {}
    rows = []
    if surv:
        dead, alive = (x.strip() for x in str(surv["trust_dead_vs_alive"]).split("vs"))
        rows.append((f"{surv['share_dead']:g}%", f"of {surv['pools_checked']} new Solana pools were dead {surv['hours_later']:g} hours later"))
        from .extra import by_trust
        top = next((x for x in by_trust(snap, surv) if x["group"] == "100"), None)
        if top and top["pools"] >= 5:
            rows.append((f"{top['dead']} of {top['pools']}", "pools with a PERFECT safety score were dead hours later: the usual checks did not see it coming"))
        else:
            rows.append((f"{dead} vs {alive}", "trust score of the pools that died vs those still alive: the usual checks did not see it coming"))
    rows.append((f"{nt['share_liquidity_under_10k']:g}%", f"of {nt['tokens_measured']} new tokens sit under $10k of liquidity"))
    if live.get("symbols_with_impostors") is not None:
        rows.append((f"{live['impostor_tokens_total']}", f"impostor tokens trade under {live['symbols_with_impostors']} of the top Solana tickers"))
    elif live.get("impostor_tokens_total") is not None:
        rows.append((f"{live['impostor_tokens_total']}", "impostor tokens trade under top Solana tickers"))
    return rows


def share_text(snap: dict[str, Any], surv: dict[str, Any] | None) -> str:
    if surv:
        dead, alive = (x.strip() for x in str(surv["trust_dead_vs_alive"]).split("vs"))
        return (f"{surv['share_dead']:g}% of {surv['pools_checked']} brand-new Solana pools were dead {surv['hours_later']:g} hours later, "
                f"and the ones that died had passed more of the usual safety checks ({dead} vs {alive}). "
                f"A signed, reproducible index on @coingecko_api data:")
    nt = snap["new_tokens"]
    return (f"{nt['share_liquidity_under_10k']:g}% of {nt['tokens_measured']} new Solana tokens sit under $10k of liquidity. "
            f"A signed, reproducible index on @coingecko_api data:")


def render(snap: dict[str, Any], surv: dict[str, Any] | None, out: Path) -> Path:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((56, 44), "Long-Tail Trust Index", font=_font(46, True), fill=TX)
    d.text((56, 104), f"The newest corner of Solana, measured · snapshot {snap['taken_at'][:16].replace('T', ' ')} UTC",
           font=_font(22), fill=MUT)
    y = 160
    for i, (big, small) in enumerate(headline(snap, surv)[:4]):
        d.rounded_rectangle((56, y, W - 56, y + 92), radius=14, fill=PAN)
        d.text((80, y + 18), big, font=_font(44, True), fill=RED if i < 2 else ACC)
        f = _font(22)
        words, line, lines = small.split(), "", []
        for w in words:  # перенос строки по ширине правой колонки
            t = (line + " " + w).strip()
            if d.textlength(t, font=f) > 760:
                lines.append(line); line = w
            else:
                line = t
        lines.append(line)
        for j, ln in enumerate(lines[:2]):
            d.text((360, y + 20 + j * 28 + (14 if len(lines) == 1 else 0)), ln, font=f, fill=TX)
        y += 104
    d.text((56, H - 46), "Data provided by CoinGecko · On-chain data provided by GeckoTerminal · signed Ed25519 + ML-DSA-87",
           font=_font(19), fill=MUT)
    im.save(out, optimize=True)
    return out


def thread(snap: dict[str, Any], surv: dict[str, Any] | None, url: str) -> list[str]:
    """Тред для X из тех же чисел: каждый пост ≤ 280 знаков, ссылка и подпись данных в последнем."""
    nt, live = snap["new_tokens"], snap.get("clone_pressure_live") or {}
    cg = snap.get("clone_pressure_coingecko") or {}
    posts = [f"How safe is the newest corner of Solana? I measured {nt['tokens_measured']} brand-new tokens "
             f"({snap['taken_at'][:16].replace('T', ' ')} UTC) with four checks anyone can repeat. A thread 🧵"]
    if surv:
        dead, alive = (x.strip() for x in str(surv["trust_dead_vs_alive"]).split("vs"))
        posts.append(f"{surv['share_dead']:g}% of {surv['pools_checked']} new pools were dead {surv['hours_later']:g} hours later "
                     f"(lost ≥90% of liquidity or fell under $100). Only {surv['share_alive']:g}% still held $1,000+.")
        from .extra import by_trust
        top = next((x for x in by_trust(snap, surv) if x["group"] == "100"), None)
        if top and top["pools"] >= 5:
            posts.append(f"The surprise: {top['dead']} of the {top['pools']} pools with a PERFECT safety score (all four checks passed) were dead "
                         f"{surv['hours_later']:g} h later. Revoked authorities + $10k liquidity is exactly what a fresh rug looks like.")
        else:
            posts.append(f"The surprise: the pools that died had passed MORE of the usual safety checks than the survivors "
                         f"({dead} vs {alive} trust score). Revoked authorities are now the launchpad default.")
    if surv:
        from .extra import by_activity
        hot = next((x for x in by_activity(snap, surv) if x["group"] == "100+ buys"), None)
        if hot and hot["pools"] >= 5:
            posts.append(f"Hype is a warning sign too: {hot['dead']} of {hot['pools']} pools with 100+ buys in their first minutes were dead "
                         f"{surv['hours_later']:g} h later ({hot['dead_pct']:g}%, 95% CI {hot['ci_low']:g}–{hot['ci_high']:g}%).")
    try:
        from pathlib import Path as _P
        import json as _j
        cmpd = _j.loads((_P(__file__).resolve().parents[1] / "data" / "compare" / "top250_latest.json").read_text(encoding="utf-8"))
        posts.append(f"The standard check works backwards: {cmpd['share_mint_authority_active']:g}% of the {cmpd['top_tokens_with_solana_mint']} largest Solana tokens "
                     f"(USDC, USDT…) still have an active mint authority, vs {nt['share_mint_authority_active']:g}% of brand-new ones. Authorities don't measure safety.")
    except (OSError, ValueError, KeyError):
        pass
    posts.append(f"{nt['share_liquidity_under_10k']:g}% of new tokens sit under $10k of liquidity; median ${nt['median_liquidity_usd']:,.0f}. "
                 f"{nt['share_token2022']:g}% are Token-2022 mints.")
    if live.get("impostor_tokens_total") is not None:
        posts.append(f"Clone pressure: {live['impostor_tokens_total']} impostor tokens trade in live pools under "
                     f"{live.get('symbols_with_impostors', '?')} of the top Solana tickers. Check the mint, not the ticker.")
    posts.append(f"Every raw answer is published and the snapshot is signed (Ed25519 + ML-DSA-87): verify it in your browser. "
                 f"{url} Data by @coingecko_api & GeckoTerminal.")
    return [p if len(p) <= 280 else p[:277] + "…" for p in posts]
