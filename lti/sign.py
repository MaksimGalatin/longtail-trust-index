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


def _save_new_key(path: Path, data: bytes) -> bytes:
    """Write a new key in one step and return the key that is now on disk.

    The file appears at its final name only when it is complete, so a second start never reads an empty key.
    If two programs start together, the first file stays and both use it.
    """
    beside = path.with_name(f".{path.name}.{secrets.token_hex(8)}.tmp")
    fd = os.open(beside, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.link(beside, path)
        except FileExistsError:
            pass
        except OSError:              # this disk has no hard links
            if not path.exists():
                os.replace(beside, path)
    finally:
        beside.unlink(missing_ok=True)
    return path.read_bytes()


def _read_key(path: Path) -> bytes:
    raw = path.read_bytes()
    if len(raw) < 32:   # an empty or cut file would give everyone the same weak key
        raise ValueError(f"{path} is damaged: a signing key needs 32 bytes. Move this file away and start again.")
    return raw[:32]


def _seed() -> bytes:
    SEED.parent.mkdir(parents=True, exist_ok=True)
    if not SEED.exists():
        _save_new_key(SEED, secrets.token_bytes(32))
    return _read_key(SEED)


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
