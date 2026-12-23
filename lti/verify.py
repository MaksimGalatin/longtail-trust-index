# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""python -m lti.verify <snapshot.json> — проверяет sha256, Ed25519 и ML-DSA-87 и сверяет ключи с опубликованными в keys/PUBLIC_KEYS.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .sign import verify

PINNED = Path(__file__).resolve().parents[1] / "keys" / "PUBLIC_KEYS.json"


def check(path: str) -> dict:
    from .collect import decode_json_strict
    snap = decode_json_strict(Path(path).read_text(encoding="utf-8"))
    sig = snap.get("signature") or {}
    res = {"file": path, "signature_valid": verify(snap), "scheme": sig.get("scheme")}
    if PINNED.exists():
        pin = decode_json_strict(PINNED.read_text(encoding="utf-8"))
        res["keys_match_published"] = (sig.get("ed25519_public") == pin.get("ed25519_public")
                                       and sig.get("pq_public_b64") == pin.get("pq_public_b64"))
    res["ok"] = res["signature_valid"] and res.get("keys_match_published", True)
    return res


if __name__ == "__main__":
    r = check(sys.argv[1] if len(sys.argv) > 1 else "data/latest.json")
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r["ok"] else 1)
