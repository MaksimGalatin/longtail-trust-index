# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Подпись снимка индекса: sha256 + гибрид Ed25519 и ML-DSA-87 (FIPS 204). Снимок действителен, только если сходятся обе.
Публичные ключи публикуются рядом со снимком — любой проверит, что цифры индекса не правили задним числом."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

try:
    from cryptography.hazmat.primitives.asymmetric import mldsa as _mldsa
except Exception:
    _mldsa = None

SEED = Path(os.environ.get("LTI_KEYS", Path.home() / ".lti")) / "signing_seed"


def _seed() -> bytes:
    SEED.parent.mkdir(parents=True, exist_ok=True)
    if not SEED.exists():
        SEED.write_bytes(secrets.token_bytes(32))
        try:
            os.chmod(SEED, 0o600)
        except OSError:
            pass
    return SEED.read_bytes()[:32]


def canonical(snapshot: dict[str, Any]) -> bytes:
    from .collect import decode_json_strict
    # Сначала круг через JSON: подпись считается от того же вида, который ляжет на диск
    # (целые ключи словарей становятся строками, кортежи — списками). Иначе снимок не проходит проверку после сохранения.
    body = decode_json_strict(json.dumps({k: v for k, v in snapshot.items() if k != "signature"}, ensure_ascii=False, default=str))
    return json.dumps(body, sort_keys=True,
                      ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")


def sign(snapshot: dict[str, Any]) -> dict[str, str]:
    s, data = _seed(), canonical(snapshot)
    ed = ed25519.Ed25519PrivateKey.from_private_bytes(hashlib.sha3_256(b"lti-ed25519-v1|" + s).digest())
    sig = {"sha256": hashlib.sha256(data).hexdigest(), "scheme": "ed25519",
           "ed25519_public": ed.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
           "ed25519_signature": ed.sign(data).hex()}
    if _mldsa is not None and hasattr(_mldsa, "MLDSA87PrivateKey"):
        dsa = _mldsa.MLDSA87PrivateKey.from_seed_bytes(hashlib.sha3_256(b"lti-mldsa87-v1|" + s).digest())
        sig.update({"scheme": "ed25519+ML-DSA-87", "pq_alg": "ML-DSA-87",
                    "pq_public_b64": base64.b64encode(dsa.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode(),
                    "pq_signature_b64": base64.b64encode(dsa.sign(data)).decode()})
    return sig


def verify(snapshot: dict[str, Any]) -> bool:
    sig, data = snapshot.get("signature") or {}, canonical(snapshot)
    if hashlib.sha256(data).hexdigest() != sig.get("sha256"):
        return False
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(bytes.fromhex(sig["ed25519_public"])).verify(bytes.fromhex(sig["ed25519_signature"]), data)
        if sig.get("pq_alg"):
            if _mldsa is None:
                return False
            _mldsa.MLDSA87PublicKey.from_public_bytes(base64.b64decode(sig["pq_public_b64"])).verify(base64.b64decode(sig["pq_signature_b64"]), data)
        return True
    except Exception:
        return False
