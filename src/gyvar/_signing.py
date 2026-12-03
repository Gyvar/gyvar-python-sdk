"""Ed25519 request signing for the Gyvar /v1 API.

The canonical string is six lines joined by a newline, with no trailing newline:

    METHOD (upper-cased)
    request target, path and query exactly as sent
    lower-case hex sha256 of the raw body bytes
    timestamp (unix seconds)
    nonce (fresh per request)
    key id

Sign its UTF-8 bytes and send the standard base64 of the 64-byte signature.
"""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
from typing import Dict, Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

HEADER_KEY = "X-Gyvar-Key"
HEADER_TIMESTAMP = "X-Gyvar-Timestamp"
HEADER_NONCE = "X-Gyvar-Nonce"
HEADER_SIGNATURE = "X-Gyvar-Signature"


def load_seed(private_key_b64: str) -> bytes:
    """Reads the key the way gyvar-keygen prints it: base64 of the 32-byte seed.

    A 64-byte seed||public form is also accepted, and its first 32 bytes are the seed.
    """
    raw = base64.b64decode(private_key_b64.strip(), validate=True)
    if len(raw) not in (32, 64):
        raise ValueError(
            "Gyvar private key must be base64 of a 32-byte seed (or 64-byte seed||public)."
        )
    return raw[:32]


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_string(
    method: str, uri: str, body_hash: str, timestamp: str, nonce: str, key_id: str
) -> str:
    return "\n".join([method.upper(), uri, body_hash, timestamp, nonce, key_id])


def sign_request(
    *,
    method: str,
    uri: str,
    body: bytes,
    key_id: str,
    seed: bytes,
    timestamp: Optional[int] = None,
    nonce: Optional[str] = None,
) -> Dict[str, str]:
    """Returns the four signing headers for one request.

    Call once per request. Never reuse a nonce.
    """
    ts = str(int(time.time()) if timestamp is None else timestamp)
    nonce_value = nonce if nonce is not None else secrets.token_hex(16)
    canonical = canonical_string(method, uri, sha256_hex(body), ts, nonce_value, key_id)
    signature = Ed25519PrivateKey.from_private_bytes(seed).sign(canonical.encode("utf-8"))
    return {
        HEADER_KEY: key_id,
        HEADER_TIMESTAMP: ts,
        HEADER_NONCE: nonce_value,
        HEADER_SIGNATURE: base64.b64encode(signature).decode("ascii"),
    }
