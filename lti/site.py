# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Статический сайт индекса из подписанного снимка: один index.html + копия снимка, без сборщиков и JS-библиотек."""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from typing import Any

from .collect import decode_json_strict

CSS = """
pre{overflow-x:auto;max-width:100%}code{overflow-wrap:anywhere}
.callout{border-left:4px solid #f85149;padding:10px 14px;background:rgba(248,81,73,.08)}.charts{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px;margin:14px 0}
.thr{margin:8px 0 18px}.thr summary{cursor:pointer;font-weight:600}.thr .post{border-left:3px solid #2b3a4d;padding:6px 12px;margin:8px 0}
.pqv button{cursor:pointer;margin:6px 8px 6px 0;padding:9px 14px;border-radius:8px;border:1px solid #2b3a4d;background:#121821;color:inherit;font:inherit;font-weight:600}.pqv-out{margin-top:10px}.pqv-note{color:#9da7b3;font-size:14px}.pqv-verdict.ok{color:#3fb950;font-weight:700}.pqv-verdict.bad{color:#f85149;font-weight:700}.pqv-note{opacity:.75;font-size:.9em}
.share{cursor:pointer;background:#121821;color:var(--acc);font:inherit;display:inline-block;margin:6px 10px 6px 0;padding:9px 14px;border-radius:8px;border:1px solid #2b3a4d;text-decoration:none;font-weight:600}
:root{--bg:#0d1117;--card:#161b22;--line:#30363d;--fg:#e6edf3;--mute:#9da7b3;--ok:#3fb950;--bad:#f85149;--warn:#d29922;--acc:#58a6ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:1060px;margin:0 auto;padding:32px 20px 64px}a{color:var(--acc)}h1{font-size:2rem;margin:.2em 0}
h2{margin-top:2.2em;border-bottom:1px solid var(--line);padding-bottom:.3em}.mute{color:var(--mute)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:18px 0}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px}
.big{font-size:2.1rem;font-weight:700}.small{font-size:.9rem}
img{max-width:100%;height:auto}select,input{background:#161b22;color:#e6edf3;border:1px solid #30363d;border-radius:8px;padding:9px 12px;font:inherit}select{margin:0 14px 8px 6px}button:focus-visible,a:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #58a6ff;outline-offset:2px}nav.top{display:flex;flex-wrap:wrap;gap:8px 18px;margin:6px 0 18px}.tw{overflow-x:auto;-webkit-overflow-scrolling:touch}table{width:100%;border-collapse:collapse;font-size:.95rem}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line)}
th{color:var(--mute);font-weight:600}.bar{height:14px;background:var(--acc);border-radius:3px}
code{background:#1f2630;padding:.1em .35em;border-radius:4px;font-size:.9em}.pill{display:inline-block;padding:.1em .5em;border-radius:99px;font-size:.85em}
.p0{background:#3d1416;color:#ffa198}.p50{background:#3a2a0b;color:#f2cc60}.p100{background:#12301a;color:#7ee787}
footer{margin-top:48px;color:var(--mute);font-size:.9rem}
"""


from urllib.parse import quote
SITE = "https://maksimgalatin.github.io/longtail-trust-index/"
from .card import render as _card, share_text as _share, thread as _thread

def _e(x: Any) -> str:
    return html.escape(str(x))


def _pct(x: Any) -> str:
    return "—" if x is None else f"{x}%"


def _usd(x: Any) -> str:
    if x is None:
        return "—"
    return f"${x:,.0f}"


def build_site(snap: dict[str, Any], survival: dict[str, Any] | None, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    (out / "data").mkdir(exist_ok=True)
    nt, cg, live = snap["new_tokens"], snap["clone_pressure_coingecko"], snap["clone_pressure_live"]
    hist = nt["trust_histogram"]
    total = max(1, sum(hist.values()))
    hist_rows = "".join(
        f'<tr><td>{_e(k)}/100</td><td style="width:70%"><div class="bar" style="width:{100 * v / total:.1f}%" '
        f'role="img" aria-label="{v} tokens"></div></td><td>{v}</td></tr>' for k, v in hist.items())
    cloned = "".join(
        f"<tr><td><b>{_e(x['symbol'])}</b></td><td>{_e(x['id'])}</td><td>{_e(x['impostors'])}</td>"
        f"<td class='small mute'>{_e(', '.join(x['examples']))}</td></tr>" for x in cg["most_cloned"][:12])
    live_rows = "".join(
        f"<tr><td><b>{_e(x['symbol'])}</b></td><td>{_e(x['impostor_tokens_in_live_pools'])}</td>"
        f"<td class='small mute'><code>{_e(x['real_address'][:6])}…{_e(x['real_address'][-4:])}</code></td></tr>"
        for x in live["by_symbol"][:15])
    worst = sorted(snap["new_token_rows"], key=lambda r: (r["trust"], -(r.get("volume_24h_usd") or 0)))[:12]
    worst_rows = "".join(
        f"<tr><td>{_e((r.get('name') or '')[:32])}</td><td><span class='pill {'p0' if r['trust'] <= 25 else 'p50' if r['trust'] < 75 else 'p100'}'>{r['trust']}</span></td>"
        f"<td>{'yes' if r['mint_authority'] else 'no'}</td><td>{'yes' if r['freeze_authority'] else 'no'}</td>"
        f"<td>{_usd(r.get('reserve_usd'))}</td><td>{_e(r.get('buys_24h'))}/{_e(r.get('sells_24h'))}</td></tr>"
        for r in worst)
    surv_html = ""
    rank_html = model_html = curve_html = ""
    if survival:
        surv_html = f"""
<h2 id="survival">Survival after {survival['hours_later']} hours</h2>
<p>The same {survival['pools_checked']} pools from snapshot <code>{_e(survival['snapshot'])}</code> were read again at
{_e(survival['checked_at'])}.</p>
<div class="grid">
<div class="card"><div class="big">{_pct(survival['share_dead'])}</div>lost ≥ 90% of liquidity or fell under $100</div>
<div class="card"><div class="big">{_pct(survival['share_alive'])}</div>still hold ≥ $1,000 of liquidity</div>
<div class="card"><div class="big">{_e(survival['trust_dead_vs_alive'])}</div>mean trust score: dead vs alive pools</div>
</div>"""
        from .extra import by_activity, by_launchpad, by_trust, svg_bars, wilson
        lp, tb = by_launchpad(snap, survival), by_trust(snap, survival)
        # кривая смерти: все проверки того же снимка (1, 2.6, 6, 24 ч…), каждая подписана
        sv_dir = Path(__file__).resolve().parents[1] / "data" / "survival"
        pts = sorted((decode_json_strict(p.read_text(encoding="utf-8")) for p in sv_dir.glob(Path(survival["snapshot"]).stem + "_after_*.json")),
                     key=lambda d: d["hours_later"])
        from .extra import survival_series, pump_migration
        _vs = [decode_json_strict(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).resolve().parents[1] / "data" / "survival").glob(f"{Path(survival['snapshot']).stem}_after_*.json"))]
        ser = survival_series(_vs)
        if ser["steps"]:
            st = ser["steps"][-1]
            when_html = (f"The same pools were read at {', '.join(f'{h:g} h' for h in ser['checks'])}. Dead at {st['from_h']:g} h: {st['dead_at_start']} of {st['pools']}; "
                         f"dead at {st['to_h']:g} h: {st['dead_at_end']}. Died in between: <b>{st['newly_dead']}</b>; came back to ≥ $1,000: <b>{ser['resurrected']}</b>. "
                         + ("Every death in this window happened in the first hours; nothing died later and nothing came back." if st['newly_dead'] == 0 and ser['resurrected'] == 0 else ""))
        else:
            when_html = "One survival check so far; the daily workflow adds the next one."
        from .extra import gt_vs_trust
        g = gt_vs_trust(snap, survival)
        gt_html = (f"Both scores were taken at the snapshot, before the outcome. Which one separates the {g['dead']} dead pools from the living among {g['pools']}? "
                   f"AUC (0.5 = coin flip, 1.0 = perfect): CoinGecko GT Score <b>{g['auc_gt_score']}</b>, our four checks <b>{g['auc_trust']}</b>, "
                   f"top-10 holders' share <b>{g['auc_top10']}</b>.") if g else (
                   "From the snapshot of 14 Dec 23:00 UTC on, every token's CoinGecko on-chain card (GT Score, holders, top-10 share, developer holding, honeypot flag) "
                   "is recorded at snapshot time, so it can be compared with survival without hindsight. Values read after a pool died would be unfair and are not used.")
        mig_html = "; ".join(f"{x['group']}: {x['dead_pct']:g}% of {x['pools']} dead (95% CI {x['ci_low']:g}–{x['ci_high']:g}%)" for x in pump_migration(snap, survival)) + "."
        _m = {x["group"]: x["dead_pct"] for x in pump_migration(snap, survival)}
        mig_note = (' A token that "graduates" from the pump.fun curve to its own PumpSwap pool is not safer: in this window migrated tokens died more often.'
                    if _m.get("migrated to PumpSwap", 0) > _m.get("on the pump.fun curve", 100) else "")
        from .extra import name_clusters, by_name_copy, copies_sentence, risky_extensions_share
        nc, rx = name_clusters(snap), risky_extensions_share(snap)
        _cp = by_name_copy(snap, survival)
        cp_dead = copies_sentence(_cp)
        from .model import evaluate as _model
        mdl = _model(snap, survival)
        sf = mdl["auc_single_feature"]
        model_html = f"""<h3>An early-warning score (to be re-tested)</h3>
<p>A three-feature logistic model (liquidity, buys, trust score) separates the pools that died from the survivors with a
leave-one-out AUC of <b>{mdl['auc_leave_one_out']:g}</b> on these {mdl['pools']} pools; buys alone reach {sf['log10 buys']:g},
liquidity alone {sf['log10 liquidity (USD)']:g}, the trust score alone {sf['trust score']:g}. This is <b>one {mdl['hours_later']:g}-hour window</b>:
the daily workflow re-tests it on the next snapshot before anyone should rely on it. Code: <code>lti/model.py</code>.</p>
<p>Calibration (out-of-sample predictions grouped, against what happened): """ + "; ".join(f"predicted {c['predicted']} → {c['pools']} pools, mean predicted {c['mean_predicted']:.0%}, actually dead {c['actual_dead']:.0%}" for c in mdl.get("calibration") or []) + """.</p>"""
        try:   # модель старого окна на новом окне, которого она не видела
            from .model import out_of_time as _oot
            _R = Path(__file__).resolve().parents[1] / "data"
            _vs = [decode_json_strict(p.read_text(encoding="utf-8")) for p in sorted((_R / "survival").glob("*.json"))]
            _by = {}
            for _v in _vs:
                _by.setdefault(_v["snapshot"], _v)
            _snaps = sorted(_by)
            if len(_snaps) >= 2:
                _a, _b = _snaps[-2], _snaps[-1]
                _o = _oot((decode_json_strict((_R / "snapshots" / _a).read_text(encoding="utf-8")), _by[_a]), (decode_json_strict((_R / "snapshots" / _b).read_text(encoding="utf-8")), _by[_b]))
                if _o:
                    model_html += f"<p><b>Out-of-time test:</b> trained on {_e(_o['trained_on'])}, tested on the later window {_e(_o['tested_on'])} ({_o['pools']} pools, {_o['dead']} dead): AUC <b>{_o['auc_out_of_time']:g}</b>. Without the pools that were already empty at the snapshot ({_o['pools_alive_at_start']} pools left): AUC <b>{_o['auc_alive_at_start']:g}</b>.</p>"
        except Exception:
            pass
        _dp = sorted((Path(__file__).resolve().parents[1] / "data" / "death").glob("*_death.json"))
        if _dp:
            _d = decode_json_strict(_dp[-1].read_text(encoding="utf-8"))
            model_html += f"""<h3>How they die</h3><p>Hourly GeckoTerminal candles of the {_d['dead_pools']} dead pools of the window {_e(_d['survival_file'].split('/')[-1].split('_')[0])}: in <b>{_d['types']['pulled']}</b> the price fell 90% or more within one hour; in the other <b>{_d['types']['bled']}</b> the hourly candles show no such fall{f" ({sum(1 for r in _d['rows'] if r['type'] == 'bled' and (r['after'] or 0) < 0.01)} of them ended with less than a cent of liquidity)" if _d.get("rows") else ""}. Most of these pools ({sum(1 for r in _d['rows'] if r['candles'] == 1)} of {_d['dead_pools']}) traded in a single hour, so candles cannot show a slow decline. Signed file: <code>data/death/</code>.</p>"""
        from .publish import launchpad_ranking as _rank
        rk = _rank(snap, survival)
        rank_html = ("<h3>Launchpad ranking (groups with 5+ pools, safest first by the upper bound of the death rate)</h3><ol>" +
                     "".join(f"<li><b>{_e(x['group'])}</b> — {x['dead_pct']:g}% dead of {x['pools']} (95% CI {x['ci_low']:g}–{x['ci_high']:g}%)</li>" for x in rk) +
                     "</ol>") if rk else ""
        curve_html = ""
        if pts:
            rows_c = "".join(f"<tr><td>{d['hours_later']:g} h</td><td>{d['pools_checked']}</td><td><b>{d['share_dead']:g}%</b></td><td>{d['share_alive']:g}%</td><td class='small mute'>{_e(d['checked_at'][:16].replace('T', ' '))} UTC</td></tr>" for d in pts)
            curve_html = f"""<h3>Death curve of one snapshot</h3>
<p class="small mute">The same pools re-read after the snapshot; each point is a signed file in <code>data/survival/</code>.</p>
<div class="tw"><table><thead><tr><th>after</th><th>pools</th><th>dead</th><th>still ≥ $1,000</th><th>checked</th></tr></thead><tbody>{rows_c}</tbody></table></div>"""
        k = sum(1 for r in survival["rows"] if r.get("dead"))
        from .extra import _join, alive_at_start
        _al = alive_at_start(survival)
        # вывод «балл 100 = ликвидность» верен, только пока остальные три проверки прошли все пулы окна
        _all3 = all(not x.get("mint_authority") and not x.get("freeze_authority") and not ((x.get("buys_24h") or 0) >= 15 and not x.get("sells_24h")) for x in _join(snap, survival))
        _why = ("Every pool here passed the authority and sell checks, so a perfect score simply means $10,000 or more of liquidity — " if _all3 else
                "Revoked authorities plus $10,000 of liquidity is ") + "exactly what a fresh rug looks like before the liquidity is pulled."
        lo, hi = wilson(k, len(survival["rows"]))
        top = next((x for x in tb if x["group"] == "100"), None)
        rows_lp = "".join(f"<tr><td>{_e(x['group'])}</td><td>{x['pools']}</td><td>{x['dead']}</td><td><b>{x['dead_pct']:g}%</b> <span class='mute small'>({x['ci_low']:g}–{x['ci_high']:g}%)</span></td></tr>" for x in lp)
        surv_html += f"""
<p>Share dead: <b>{survival['share_dead']:g}%</b>, 95% confidence interval <b>{lo:g}–{hi:g}%</b> (Wilson). Intervals are shown next to every share below, because some groups are small.</p>
<p class="callout"><b>Some of the dead were never alive.</b> {_al['empty_counted_dead']} of the {k} pools counted as dead already held under $100 when the snapshot was taken. Without them: <b>{_al['dead']} of {_al['pools_checked']}</b> pools died, <b>{_al['share_dead']:g}%</b> ({_al['ci'][0]:g}–{_al['ci'][1]:g}%).</p>
{"" if not top or top['dead_pct'] <= next((x['dead_pct'] for x in tb if x['group'] == '75–99'), 0) else f"<p class='callout'><b>A perfect score was the strongest warning sign.</b> {top['dead']} of the {top['pools']} pools that passed all four checks (trust 100) were dead {survival['hours_later']:g} hours later — {top['dead_pct']:g}% ({top['ci_low']:g}–{top['ci_high']:g}%), against {next((x['dead_pct'] for x in tb if x['group'] == '75–99'), 0):g}% for pools scoring 75–99. {_why}</p>"}
{curve_html}
{rank_html}
<h3>Where pools die: by launchpad and DEX</h3>
<div class="tw"><table><thead><tr><th>launchpad / DEX</th><th>pools</th><th>dead</th><th>share dead (95% CI)</th></tr></thead><tbody>{rows_lp}</tbody></table></div>
{model_html}
<h3>When they die</h3>
<p>{when_html}</p>
<h3>CoinGecko's GT Score against our four checks</h3>
<p>{gt_html}</p>
<h3>pump.fun: before and after migration</h3>
<p>{mig_html}{mig_note}</p>
<h3>Copies of the hype</h3>
<p>{nc['share_sharing_a_name']:g}% of the new tokens in this window share their name with another new token ({_e(", ".join(f"{n} ×{k}" for n, k in nc['top'][:5]))}).
{cp_dead} Dangerous Token-2022 extensions were rare in this window:
{_e(", ".join(f"{k} {v}" for k, v in rx['counts'].items()))} of {rx['tokens']} tokens. Painted market caps (FDV over 100× the pool's liquidity):
{sum(1 for r in snap['new_token_rows'] if (r.get('fdv_usd') or 0) > 100 * max(1.0, r.get('reserve_usd') or 0))} of {len(snap['new_token_rows'])}.</p>
<h3>Hype before the pull: by number of buys</h3>
<p class="small mute">Buys in the snapshot (24 h counter of a pool that is minutes old). A pool nobody trades keeps its liquidity, so "0 dead" there means "untouched", not "safe".</p>
<div class="charts">{svg_bars(tb, "Share dead by trust score")}{svg_bars(lp, "Share dead by launchpad / DEX")}{svg_bars(by_activity(snap, survival), "Share dead by buys")}</div>
"""
    sig = snap["signature"]
    share = _share(snap, survival)
    cmp_p = Path(__file__).resolve().parents[1] / "data" / "compare" / "top250_latest.json"
    compare_html = ""
    if cmp_p.exists():
        cmpd = decode_json_strict(cmp_p.read_text(encoding="utf-8"))
        (out / "data" / "top250_latest.json").write_text(json.dumps(cmpd, ensure_ascii=False), encoding="utf-8")
        ex = ", ".join(r["symbol"].upper() for r in cmpd["rows"] if r.get("mint_authority") and r.get("rank"))[:120]
        compare_html = f"""<h2>The standard safety check works backwards</h2>
<p>The same authority check on the {cmpd['top_tokens_with_solana_mint']} largest Solana tokens on CoinGecko
(signed, {_e(cmpd['taken_at'][:16].replace('T', ' '))} UTC): <b>{cmpd['share_mint_authority_active']:g}%</b> still have an active mint authority and
<b>{cmpd['share_freeze_authority_active']:g}%</b> a freeze authority — {_e(ex)}… Among the newest tokens both shares are
{nt['share_mint_authority_active']:g}% and {nt['share_freeze_authority_active']:g}%. A scanner that flags active authorities calls USDC dangerous and a two-hour-old memecoin safe.
Raw rows: <a href="data/top250_latest.json">data/top250_latest.json</a>.</p>"""
    posts = _thread(snap, survival, SITE)
    _card(snap, survival, out / "card.png")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Long-Tail Trust Index — Solana</title>
<meta name="description" content="How safe are freshly listed Solana tokens? A signed, reproducible index built on CoinGecko, GeckoTerminal and Solana RPC.">
<meta property="og:type" content="website"><meta property="og:url" content="{SITE}">
<meta property="og:title" content="Long-Tail Trust Index — Solana"><meta property="og:description" content="{_e(share)}">
<meta property="og:image" content="{SITE}card.png"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SITE}card.png">
<style>{CSS}</style></head><body><main>
<p class="mute small">Snapshot taken {_e(snap['taken_at'])} · Data provided by <a href="https://www.coingecko.com">CoinGecko</a> · On-chain data provided by <a href="https://www.geckoterminal.com">GeckoTerminal</a></p>
<h1>Long-Tail Trust Index — Solana</h1>
<p style="font-size:1.2rem;max-width:780px">We check the newest Solana tokens the way safety scanners do, come back hours later, and count which ones died. Every number is signed and can be recomputed.</p>
<nav class="top" aria-label="On this page"><a href="#survival">Which ones died</a><a href="#tokens">Browse every token</a><a href="#lookup">Look up one token</a><a href="#pqv">Check the signature</a></nav>
<p><a class="share" href="https://x.com/intent/tweet?text={quote(share)}&amp;url={quote(SITE)}">Share these numbers on X</a>
<a class="share" href="card.png" download="long-tail-trust-index.png">Download the summary card</a></p>
<details class="thr"><summary>Ready-made X thread from these numbers ({len(posts)} posts)</summary>
{"".join(f'<p class="post">{_e(x)}</p>' for x in posts)}
<button type="button" class="share" onclick="navigator.clipboard.writeText(document.getElementById('thr-raw').value).then(()=>this.textContent='Copied')">Copy the thread</button>
<textarea id="thr-raw" hidden>{_e((chr(10) * 2).join(posts))}</textarea></details>
<p>How safe is the newest corner of Solana? Every new token in the snapshot gets four plain checks anyone can repeat:
mint authority revoked, freeze authority revoked, at least $10,000 of liquidity, and sells seen when there were buys.
The index is the share of checks passed. The whole snapshot is signed, so the numbers cannot be changed afterwards.</p>

<div class="grid">
<div class="card"><div class="big">{_e(nt['trust_index_mean'])}</div>mean trust score of {nt['tokens_measured']} new tokens (0–100)</div>
<div class="card"><div class="big">{_pct(nt['share_mint_authority_active'])}</div>can still mint more supply</div>
<div class="card"><div class="big">{_pct(nt['share_freeze_authority_active'])}</div>can freeze holders' wallets</div>
<div class="card"><div class="big">{_pct(nt['share_liquidity_under_1k'])}</div>have under $1,000 of liquidity</div>
<div class="card"><div class="big">{_pct(nt['share_buys_without_sells'])}</div>show buys but no sells (≥ 15 buys)</div>
<div class="card"><div class="big">{_pct(nt['share_token2022'])}</div>are Token-2022 mints</div>
</div>

<h2>What this snapshot says</h2>
<ul>
<li><b>Authority checks no longer separate good from bad.</b> {_pct(100 - (nt['share_mint_authority_active'] or 0))} of new tokens have the mint authority revoked and
{_pct(100 - (nt['share_freeze_authority_active'] or 0))} the freeze authority — launchpads do it by default. A scanner that only checks authorities calls almost everything "safe".</li>
<li><b>The risk moved to liquidity.</b> {_pct(nt['share_liquidity_under_10k'])} of new tokens sit in pools with less than $10,000, {_pct(nt['share_liquidity_under_1k'])} under $1,000;
median liquidity {_usd(nt['median_liquidity_usd'])}. Exiting a position is the real problem.</li>
<li><b>And to copies of famous tickers.</b> {live['impostor_tokens_total']} different tokens trade under the tickers of {live['symbols_checked']} top Solana tokens right now.</li>
</ul>

<h2>Trust score distribution</h2>
<div class="tw"><table aria-label="Trust score distribution"><thead><tr><th>score</th><th>share</th><th>tokens</th></tr></thead><tbody>{hist_rows}</tbody></table></div>

<h2>Lowest-trust new tokens right now</h2>
<div class="tw"><table><thead><tr><th>pool</th><th>trust</th><th>mint authority</th><th>freeze authority</th><th>liquidity</th><th>buys/sells 24h</th></tr></thead>
<tbody>{worst_rows}</tbody></table></div>
{surv_html}
<h2>Clone pressure: how many coins copy a top Solana ticker</h2>
<p>CoinGecko lists <b>{cg['coingecko_total_coins']:,}</b> coins; <b>{cg['coingecko_solana_coins']:,}</b> have a Solana address.
Of the top {cg['top_tokens']} Solana-ecosystem tokens by market cap, <b>{cg['tokens_with_impostors']}</b> share their ticker
(after Unicode look-alike folding) with at least one other coin — <b>{cg['impostors_total']}</b> namesakes in total.</p>
<div class="tw"><table><thead><tr><th>ticker</th><th>real coin</th><th>namesakes</th><th>examples</th></tr></thead><tbody>{cloned}</tbody></table></div>

<h2>Live impostors in trading pools</h2>
<p>GeckoTerminal pool search for {live['symbols_checked']} top tickers: <b>{live['impostor_tokens_total']}</b> different tokens
that are not the real mint trade under the same ticker on Solana right now.</p>
<div class="tw"><table><thead><tr><th>ticker</th><th>impostor tokens in live pools</th><th>real mint</th></tr></thead><tbody>{live_rows}</tbody></table></div>

{compare_html}
<h2>Verify it yourself</h2>
<p>Download the snapshot: <a href="data/latest.json">data/latest.json</a>. It contains every raw answer from CoinGecko,
GeckoTerminal and Solana RPC, the computed numbers and a hybrid signature: <b>{_e(sig.get('scheme'))}</b>,
sha256 <code>{_e(sig.get('sha256', '')[:16])}…</code>.</p>
<pre><code>git clone https://github.com/MaksimGalatin/longtail-trust-index
cd longtail-trust-index && pip install -r requirements.txt
python -m lti.verify docs/data/latest.json   # both Ed25519 and ML-DSA-87 must verify
python run.py                                 # take your own snapshot</code></pre>
<p><b>Or check it right here, without installing anything.</b> Your browser downloads the exact signed bytes
(<a href="data/latest.canonical.json">latest.canonical.json</a>) and the signature (<a href="data/latest.sig.json">latest.sig.json</a>) and verifies them itself:
SHA-256 and Ed25519 with the browser's built-in WebCrypto, ML-DSA-87 (FIPS 204) with the open
<a href="https://github.com/paulmillr/noble-post-quantum">@noble/post-quantum</a> library. Our server takes no part in the check.
The second button corrupts one byte of the post-quantum signature to show that the snapshot is then rejected.</p>
<h2 id="lookup">Look up one token</h2>
<p>Paste a mint address or a name from this snapshot: <input id="q" type="text" placeholder="mint or name" style="width:min(520px,100%);padding:8px" aria-label="mint or name">
<span id="qr" style="display:block;margin-top:8px" aria-live="polite"></span></p>
<script>
fetch("data/latest.json").then(r=>r.json()).then(s=>{{const rows=s.new_token_rows,el=document.getElementById("q"),out=document.getElementById("qr");
el.oninput=()=>{{const v=el.value.trim().toLowerCase();if(v.length<3){{out.textContent="";return;}}
const r=rows.find(x=>x.mint.toLowerCase()===v)||rows.find(x=>(x.name||"").toLowerCase().includes(v));
out.textContent=r?(r.name+" · trust "+r.trust+"/100 · mint authority "+(r.mint_authority?"ACTIVE":"revoked")+" · freeze "+(r.freeze_authority?"ACTIVE":"revoked")+" · liquidity $"+Math.round(r.reserve_usd||0).toLocaleString()+" · "+r.dex):"not in this snapshot";}};}});
</script>
<p>Embed the headline numbers on your site or in an article: <code>&lt;iframe src="{SITE}embed.html" width="100%" height="300" style="border:0" title="Long-Tail Trust Index"&gt;&lt;/iframe&gt;</code> (<a href="embed.html">preview</a>).</p>
<p>Badge for your README: <img src="badge.svg" alt="Long-Tail Trust Index badge" height="20"> <code>![LTI]({SITE}badge.svg)</code>; every token has one too: <code>t/&lt;mint&gt;.svg</code>.
Static JSON API: <code>t/&lt;mint&gt;.json</code> — trust score, the four checks, survival and the snapshot's signature hash.</p>
<p>Every token has its own page: <code>t/&lt;mint&gt;.html</code> (for example <a href="t/{_e(snap['new_token_rows'][0]['mint'])}.html">the first one</a>).
Subscribe: <a href="feed.json">JSON Feed</a> · the X thread as text: <a href="thread.md">thread.md</a> · methodology: <a href="METHODOLOGY.pdf">PDF</a> · <a href="https://github.com/MaksimGalatin/longtail-trust-index/blob/main/METHODOLOGY.md">Markdown</a>.</p>
<p>All rows as CSV: <a href="data/tokens.csv">data/tokens.csv</a> (one line per token, with the survival result) · field reference: <a href="https://github.com/MaksimGalatin/longtail-trust-index/blob/main/DATA.md">DATA.md</a>.</p>
<div id="pqv" class="pqv"></div>
<script src="pqverify.js"></script>
<script>PQVerify.mount(document.getElementById("pqv"), {{canonical: "data/latest.canonical.json", signature: "data/latest.sig.json",
  pinned: "https://raw.githubusercontent.com/MaksimGalatin/longtail-trust-index/main/keys/PUBLIC_KEYS.json", pinnedLabel: "keys/PUBLIC_KEYS.json in the GitHub repository",
  fields: ["taken_at", "new_tokens.tokens_measured", "new_tokens.share_liquidity_under_10k", "clone_pressure_live.impostor_tokens_total"]}});</script>

<h2 id="tokens">Every token, filterable</h2>
<p><label>Launchpad / DEX <select id="fDex" aria-label="launchpad filter"><option value="">all</option></select></label>
<label>Minimum trust <select id="fTrust" aria-label="minimum trust"><option value="0">any</option><option value="50">50+</option><option value="75">75+</option><option value="100">100</option></select></label>
<span id="fCount" class="small mute"></span></p>
<div class="tw"><table id="fTable" tabindex="0"><thead><tr><th>token</th><th>dex</th><th>trust</th><th>liquidity</th><th>CoinGecko GT score</th></tr></thead><tbody></tbody></table></div>
<script>
fetch("data/latest.json").then(r=>r.json()).then(s=>{{const rows=s.new_token_rows,dex=document.getElementById("fDex"),tr=document.getElementById("fTrust"),tb=document.querySelector("#fTable tbody"),cnt=document.getElementById("fCount");
[...new Set(rows.map(r=>r.dex))].sort().forEach(d=>{{const o=document.createElement("option");o.value=o.textContent=d;dex.appendChild(o);}});
const esc=x=>String(x??"").replace(/[&<>"]/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}})[c]);
const draw=()=>{{const f=rows.filter(r=>(!dex.value||r.dex===dex.value)&&r.trust>=+tr.value);cnt.textContent=f.length+" of "+rows.length+" tokens";
tb.innerHTML=f.slice(0,200).map(r=>"<tr><td><a href='t/"+esc(r.mint)+".html'>"+esc((r.name||"").split(" / ")[0])+"</a></td><td>"+esc(r.dex)+"</td><td>"+r.trust+"</td><td>$"+Math.round(r.reserve_usd||0).toLocaleString()+"</td><td>"+(r.cg_gt_score==null?"–":r.cg_gt_score.toFixed(1))+"</td></tr>").join("");}};
dex.onchange=tr.onchange=draw;draw();}});
</script>
<p>Press kit, key findings and how to cite: <a href="press.html">press.html</a>. Data license: CC BY-NC 4.0 (code: PolyForm Noncommercial 1.0.0). Commercial use needs a paid licence: <a href="mailto:contact@codeofdigitaleternity.com">contact@codeofdigitaleternity.com</a>. Citation: <a href="https://github.com/MaksimGalatin/longtail-trust-index/blob/main/CITATION.cff">CITATION.cff</a>.</p>
<h2>How to read this index</h2>
<ul>
<li><b>Trust score</b> (0–100) is four on-chain checks at the moment of the snapshot: mint authority revoked, freeze authority revoked, liquidity ≥ $10,000, sells seen when there were many buys. It describes the token's settings, not its future.</li>
<li><b>Dead</b> means the pool lost at least 90 % of its liquidity or holds under $100 when it is read again. <b>Alive</b> means at least $1,000.</li>
<li>Every percentage comes with its count ("21 of 111") and, for groups, a 95 % Wilson interval. When two intervals overlap, the difference is a lead, not a finding.</li>
<li>One snapshot is one window of time on one day. The daily workflow adds a snapshot and a survival check every day; quote a number with its date.</li>
<li>Every number can be recomputed from the raw answers in the signed files: <code>python -m lti.reproduce</code> does it and fails if any published number differs.</li>
</ul>
<h2>Method and limits</h2>
<ul>
<li>New tokens: base tokens of the newest Solana pools on GeckoTerminal ({snap['method']['pages_of_new_pools']} pages).</li>
<li>Authorities come from <code>getAccountInfo</code> on the mint (Solana JSON-RPC), not from any third-party label.</li>
<li>Four checks are simple on purpose: a high score is not a guarantee, a low score is a reason to look closer.</li>
<li>Ticker folding maps look-alikes (Cyrillic, Greek, zero-for-O, full-width) to one skeleton before comparing.</li>
<li>Public endpoints have rate limits; tokens whose data did not arrive are left out, never guessed.</li>
<li>Pools are not independent: one creator can launch many. In the first window 6 of the 12 perfect-score pools were named BDOG and 2 STEVE. The intervals treat pools as independent, so they are too narrow.</li>
</ul>
<footer>Data provided by <a href="https://www.coingecko.com">CoinGecko</a> · On-chain data provided by <a href="https://www.geckoterminal.com">GeckoTerminal</a> · Solana JSON-RPC · Built by Maksim Galatin (CODE Eternal LLC) for the
CoinGecko × Superteam “Long Tail” hackathon · <a href="https://github.com/MaksimGalatin/longtail-trust-index">source</a></footer>
</main></body></html>
"""
    (out / "index.html").write_text(page, encoding="utf-8")
    _press(snap, survival, out)
    (out / "data" / "latest.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    from .extra import tokens_csv
    (out / "data" / "tokens.csv").write_text(tokens_csv(snap, survival), encoding="utf-8")
    # встраиваемая карточка: маленькая самостоятельная страница для <iframe> на чужих сайтах и в статьях
    from .card import headline
    cells = "".join(f'<div class="c"><b>{_e(a)}</b><span>{_e(b)}</span></div>' for a, b in headline(snap, survival))
    from .publish import write_all, launchpad_ranking, day_over_day
    write_all(snap, survival, out, posts)
    (out / "embed.html").write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Long-Tail Trust Index — embed</title><style>body{{margin:0;font:14px/1.4 system-ui,sans-serif;background:#0b0f14;color:#e6edf3}}
.w{{padding:14px}}.h{{font-weight:700;font-size:16px}}.m{{color:#9fb0c3;font-size:12px}}.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin:10px 0}}
.c{{background:#141b24;border-radius:8px;padding:10px}}.c b{{display:block;font-size:22px;color:#f85149}}a{{color:#58a6ff}}</style></head><body><div class="w">
<div class="h">Long-Tail Trust Index — Solana</div><div class="m">snapshot {_e(snap['taken_at'][:16].replace('T', ' '))} UTC · signed Ed25519 + ML-DSA-87</div>
<div class="g">{cells}</div><div class="m">Data provided by <a href="https://www.coingecko.com" target="_blank" rel="noopener">CoinGecko</a> · On-chain data provided by
<a href="https://www.geckoterminal.com" target="_blank" rel="noopener">GeckoTerminal</a> · <a href="{SITE}" target="_blank" rel="noopener">full index and raw data</a></div></div></body></html>""", encoding="utf-8")
    # подписанные байты и подпись отдельно — их проверяет браузер читателя (static/pqverify.js)
    from .sign import canonical as _canonical
    (out / "data" / "latest.canonical.json").write_bytes(_canonical(snap))
    (out / "data" / "latest.sig.json").write_text(json.dumps(snap["signature"], ensure_ascii=False), encoding="utf-8")
    shutil.copyfile(Path(__file__).with_name("static") / "pqverify.js", out / "pqverify.js")
    shutil.copyfile(Path(__file__).with_name("static") / "noble-ml-dsa-0.8.0.js", out / "noble-ml-dsa-0.8.0.js")
    shutil.copyfile(out / "index.html", out / "404.html")
    return out / "index.html"



def _press(snap, survival, out):
    """Пресс-кит: главные выводы с числами из подписанных файлов, как цитировать, лицензия данных."""
    nt = snap["new_tokens"]
    facts = [f"{nt['tokens_measured']} new Solana tokens in the latest snapshot ({snap['taken_at'][:16].replace('T', ' ')} UTC); mean trust score {nt['trust_index_mean']}."]
    if survival:
        facts.append(f"{survival['share_dead']:g}% of {survival['pools_checked']} pools were dead {survival['hours_later']:g} hours after the snapshot they were taken from.")
    items = "".join(f"<li>{_e(x)}</li>" for x in facts)
    html_ = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Long-Tail Trust Index — press kit</title><style>{CSS}body{{margin:0;font:16px/1.55 system-ui,sans-serif;background:#0b0f14;color:#e6edf3}}main{{max-width:860px;margin:0 auto;padding:24px}}a{{color:#7cc4ff}}</style></head><body><main>
<h1>Press kit — Long-Tail Trust Index</h1>
<h2>Key findings (live, from the signed files)</h2><ul>{items}
<li>In the first window, 11 of the 12 pools that passed all four standard safety checks were dead within 2.6 hours (91.7%, 95% CI 64.6–98.5%).</li>
<li>Every death in that window happened in the first hours: nothing died between 2.6 and 7 hours, and nothing came back.</li>
<li>Among the 249 largest Solana tokens on CoinGecko, 75% still have an active mint authority — the standard check works backwards.</li></ul>
<h2>How to cite</h2><p>“Long-Tail Trust Index, Maksim Galatin (CODE Eternal LLC), {snap['taken_at'][:10]}. Data provided by CoinGecko and GeckoTerminal.” — <a href="https://github.com/MaksimGalatin/longtail-trust-index/blob/main/CITATION.cff">CITATION.cff</a></p>
<h2>Use the data</h2><p>Data: CC BY-NC 4.0. Code: PolyForm Noncommercial 1.0.0. Commercial use needs a paid licence: contact@codeofdigitaleternity.com. Raw signed files: <a href="data/latest.json">latest.json</a>, <a href="data/tokens.csv">tokens.csv</a>, <a href="feed.json">JSON Feed</a>, <a href="badge.svg">badge</a>, <a href="embed.html">embed</a>.
Every number can be recomputed with <code>python -m lti.reproduce</code>.</p>
<p><a href="index.html">← back to the index</a></p></main></body></html>"""
    (out / "press.html").write_text(html_, encoding="utf-8")
