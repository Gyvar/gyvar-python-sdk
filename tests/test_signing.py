from __future__ import annotations

import base64
import hashlib

import pytest

from gyvar import canonical_string, load_seed, sign_request

# Conformance vector. This is the one the Gyvar signing guide publishes and the server pins in
# gyvar-api/internal/modules/apikey/signing_vector_test.go. If this test fails, the server's
# vector has changed (or ours has), and every integration built on the published vector breaks.
VECTOR_KEY_ID = "gyv_k_sandbox_00000000000000000000000000000000"
VECTOR_BODY = b'{"chain":"base","reference":"customer-123"}'
VECTOR_TIMESTAMP = 1756543200
VECTOR_NONCE = "000102030405060708090a0b0c0d0e0f"
VECTOR_SEED = bytes(range(32))
VECTOR_PUBLIC_KEY_B64 = "A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg="
VECTOR_BODY_HASH = "efbab3e3f2c0f586b7865ca1b5a2b33f76ab4835dbc7481bf773c6e873b77bbf"
VECTOR_SIGNATURE_B64 = (
    "YnynkTY23CmhX+pdO3jl2OM+qOxp9wp3oyVjV8KSVMxkEf6T+8y22L9D1YisXuuV3kC0UH/Z7L2SPIIjj8PCBQ=="
)


def test_body_hash_matches_the_published_vector():
    assert hashlib.sha256(VECTOR_BODY).hexdigest() == VECTOR_BODY_HASH


def test_canonical_string_matches_the_published_layout():
    canonical = canonical_string("post", "/v1/addresses", VECTOR_BODY_HASH, "1756543200", VECTOR_NONCE, VECTOR_KEY_ID)
    assert canonical == f"POST\n/v1/addresses\n{VECTOR_BODY_HASH}\n1756543200\n{VECTOR_NONCE}\n{VECTOR_KEY_ID}"


def test_sign_request_reproduces_the_published_signature():
    headers = sign_request(
        method="POST",
        uri="/v1/addresses",
        body=VECTOR_BODY,
        key_id=VECTOR_KEY_ID,
        seed=VECTOR_SEED,
        timestamp=VECTOR_TIMESTAMP,
        nonce=VECTOR_NONCE,
    )
    assert headers["X-Gyvar-Key"] == VECTOR_KEY_ID
    assert headers["X-Gyvar-Timestamp"] == "1756543200"
    assert headers["X-Gyvar-Nonce"] == VECTOR_NONCE
    assert headers["X-Gyvar-Signature"] == VECTOR_SIGNATURE_B64


def test_published_public_key_matches_the_seed():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization

    public = Ed25519PrivateKey.from_private_bytes(VECTOR_SEED).public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw
    )
    assert base64.b64encode(public).decode("ascii") == VECTOR_PUBLIC_KEY_B64


def test_load_seed_accepts_the_32_byte_seed():
    assert load_seed(base64.b64encode(VECTOR_SEED).decode("ascii")) == VECTOR_SEED


def test_load_seed_accepts_the_64_byte_form_and_keeps_the_seed():
    full = base64.b64encode(VECTOR_SEED + b"\xaa" * 32).decode("ascii")
    assert load_seed(full) == VECTOR_SEED


def test_load_seed_rejects_other_lengths():
    with pytest.raises(ValueError, match="32-byte seed"):
        load_seed(base64.b64encode(b"\x00" * 31).decode("ascii"))


def test_each_request_gets_a_fresh_nonce_and_unix_seconds():
    a = sign_request(method="GET", uri="/v1/whoami", body=b"", key_id=VECTOR_KEY_ID, seed=VECTOR_SEED)
    b = sign_request(method="GET", uri="/v1/whoami", body=b"", key_id=VECTOR_KEY_ID, seed=VECTOR_SEED)
    assert a["X-Gyvar-Nonce"] != b["X-Gyvar-Nonce"]
    assert len(a["X-Gyvar-Timestamp"]) == 10
