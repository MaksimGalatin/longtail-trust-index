# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Offline tests: no network. They pin the math of the index, the look-alike folding, the signature and the site."""
import copy
import json

from lti import index as I
from lti import sign as S
from lti.collect import skeleton
from lti.site import build_site


def _pool(mint, reserve, buys=0, sells=0, name="X / SOL"):
    return {"pool": "p" + mint, "name": name, "mint": mint, "dex": "raydium", "created": "2026-12-14T00:00:00Z",
            "reserve_usd": reserve, "fdv_usd": 1.0, "volume_24h_usd": 1.0, "buys_24h": buys, "sells_24h": sells}


def _facts(mint_auth, freeze_auth, program="spl-token"):
    return {"is_mint": True, "program": program, "mint_authority": mint_auth, "freeze_authority": freeze_auth,
            "t22_metadata_mutable": None, "extensions": []}


def test_skeleton_folds_lookalikes():
    assert skeleton("USDС") == skeleton("USDC")        # Cyrillic С
    assert skeleton("B0NK") == skeleton("BONK")        # zero for O
    assert skeleton("ＷＩＦ") == skeleton("WIF")        # full-width
    assert skeleton("SOL") != skeleton("SOLA")


def test_trust_score_is_share_of_checks():
    pools = [_pool("a", 50_000, 30, 10), _pool("b", 500, 40, 0), _pool("c", 20_000, 5, 0)]
    facts = {"a": _facts(False, False), "b": _facts(True, True, "token-2022"), "c": _facts(False, True)}
    m = I.new_token_metrics(pools, facts)
    by = {r["mint"]: r["trust"] for r in m["rows"]}
    assert by == {"a": 100, "b": 0, "c": 75}
    assert m["tokens_measured"] == 3
    assert m["share_mint_authority_active"] == 33.3
    assert m["share_buys_without_sells"] == 33.3       # only "b": 40 buys, 0 sells; "c" has too few buys to judge
    assert m["share_token2022"] == 33.3
    assert m["trust_histogram"] == {0: 1, 75: 1, 100: 1}


def test_token_with_many_pools_counts_once_by_deepest_pool():
    pools = [_pool("a", 500), _pool("a", 80_000, 30, 5), _pool("a", 2_000)]
    m = I.new_token_metrics(pools, {"a": _facts(False, False)})
    assert m["tokens_measured"] == 1 and m["pools_seen"] == 3
    assert m["rows"][0]["reserve_usd"] == 80_000 and m["rows"][0]["trust"] == 100


def test_non_mints_are_left_out_not_guessed():
    m = I.new_token_metrics([_pool("a", 10), _pool("z", 10)], {"a": _facts(False, False), "z": {"is_mint": False}})
    assert m["tokens_measured"] == 1


def test_clone_pressure_counts_namesakes_except_the_real_coin():
    cg = {"coingecko_total_coins": 10,
          "solana_coins": [{"id": "usd-coin", "symbol": "usdc"}, {"id": "fake-usdc", "symbol": "usdс"},
                           {"id": "bonk", "symbol": "bonk"}],
          "top": [{"id": "usd-coin", "symbol": "usdc", "rank": 1}, {"id": "bonk", "symbol": "bonk", "rank": 2}]}
    r = I.clone_pressure_coingecko(cg)
    assert r["tokens_with_impostors"] == 1 and r["impostors_total"] == 1
    assert r["most_cloned"][0]["symbol"] == "USDC"


def test_live_impostors_exclude_real_mint():
    s = {"BONK": {"real_address": "REAL", "pools": [{"mint": "REAL", "pool_name": "Bonk / SOL"},
                                                     {"mint": "F1", "pool_name": "B0NK / SOL"},
                                                     {"mint": "F2", "pool_name": "OTHER / SOL"}]}}
    assert I.clone_pressure_live(s)["impostor_tokens_total"] == 1


def test_signature_detects_any_change(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "SEED", tmp_path / "seed")
    snap = {"name": "t", "new_tokens": {"trust_index_mean": 42.0}}
    snap["signature"] = S.sign(snap)
    assert S.verify(snap)
    bad = copy.deepcopy(snap); bad["new_tokens"]["trust_index_mean"] = 43.0
    assert not S.verify(bad)
    if snap["signature"].get("pq_alg"):
        pq = copy.deepcopy(snap)
        b = bytearray(__import__("base64").b64decode(pq["signature"]["pq_signature_b64"])); b[10] ^= 1
        pq["signature"]["pq_signature_b64"] = __import__("base64").b64encode(bytes(b)).decode()
        assert not S.verify(pq)                         # only the post-quantum part was touched


def test_signature_survives_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "SEED", tmp_path / "seed")
    snap = {"histogram": {0: 1, 75: 2}, "rows": [(1, 2)]}      # int keys and tuples change type in JSON
    snap["signature"] = S.sign(snap)
    assert S.verify(json.loads(json.dumps(snap)))


def test_site_builds_from_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "SEED", tmp_path / "seed")
    pools = [_pool("a", 50_000, 30, 10), _pool("b", 500, 40, 0)]
    m = I.new_token_metrics(pools, {"a": _facts(False, False), "b": _facts(True, True)})
    snap = {"taken_at": "2026-12-14T00:00:00+00:00", "data_attribution": "Data by CoinGecko",
            "method": {"pages_of_new_pools": 1}, "new_tokens": {k: v for k, v in m.items() if k != "rows"},
            "new_token_rows": m["rows"],
            "clone_pressure_coingecko": {"coingecko_total_coins": 1, "coingecko_solana_coins": 1, "top_tokens": 0,
                                         "tokens_with_impostors": 0, "impostors_total": 0, "most_cloned": []},
            "clone_pressure_live": {"symbols_checked": 0, "impostor_tokens_total": 0, "by_symbol": []}}
    snap["signature"] = S.sign(snap)
    page = build_site(snap, None, tmp_path / "site").read_text(encoding="utf-8")
    assert "Data provided by" in page and "https://www.coingecko.com" in page and "https://www.geckoterminal.com" in page and "Long-Tail Trust Index" in page
    assert json.loads((tmp_path / "site" / "data" / "latest.json").read_text(encoding="utf-8"))["signature"]


def test_one_flipped_byte_in_the_post_quantum_signature_is_rejected():
    """Снимок принимается, только если верны ОБЕ подписи: порча одного байта ML-DSA-87 при целой Ed25519 — отказ."""
    import base64
    import copy
    import json
    from pathlib import Path

    from lti import sign as S
    snap = json.loads((Path(__file__).resolve().parents[1] / "data" / "latest.json").read_text(encoding="utf-8"))
    assert S.verify(snap)
    if snap["signature"].get("scheme") != "ed25519+ML-DSA-87":
        return  # без ML-DSA в этой сборке OpenSSL проверять нечего
    bad = copy.deepcopy(snap)
    raw = bytearray(base64.b64decode(bad["signature"]["pq_signature_b64"]))
    raw[100] ^= 0x01
    bad["signature"]["pq_signature_b64"] = base64.b64encode(bytes(raw)).decode()
    assert not S.verify(bad)


def test_site_publishes_the_exact_signed_bytes_for_browser_check():
    """Браузер проверяет подпись по data/latest.canonical.json — это должны быть ровно подписанные байты."""
    import hashlib
    import json
    from pathlib import Path

    from lti import sign as S
    d = Path(__file__).resolve().parents[1] / "docs"
    snap = json.loads((d / "data" / "latest.json").read_text(encoding="utf-8"))
    raw = (d / "data" / "latest.canonical.json").read_bytes()
    sig = json.loads((d / "data" / "latest.sig.json").read_text(encoding="utf-8"))
    assert raw == S.canonical(snap)
    assert hashlib.sha256(raw).hexdigest() == sig["sha256"] == snap["signature"]["sha256"]
    assert (d / "pqverify.js").read_bytes() == (Path(__file__).resolve().parents[1] / "lti" / "static" / "pqverify.js").read_bytes()
