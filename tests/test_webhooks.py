from __future__ import annotations

import hashlib
import hmac

import pytest

from gyvar import WebhookSignatureError, verify_webhook

SECRET = "whsec_test_0123456789abcdef"
BODY = b'{"id":"evt_1","type":"deposit.success"}'
NOW = 1756543200


def header_for(ts: int, body: bytes, secret: str = SECRET) -> str:
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def test_valid_signature_returns_the_parsed_event():
    event = verify_webhook(secret=SECRET, signature_header=header_for(NOW, BODY), body=BODY, now=NOW)
    assert event["id"] == "evt_1"


def test_str_body_is_accepted_as_well_as_bytes():
    event = verify_webhook(secret=SECRET, signature_header=header_for(NOW, BODY), body=BODY.decode(), now=NOW)
    assert event["type"] == "deposit.success"


def test_either_secret_during_rotation_is_accepted():
    old = hmac.new(b"whsec_old", f"{NOW}.".encode() + BODY, hashlib.sha256).hexdigest()
    current = header_for(NOW, BODY).split(",")[1]
    header = f"t={NOW},v1={old},{current}"
    assert verify_webhook(secret=SECRET, signature_header=header, body=BODY, now=NOW)["id"] == "evt_1"


def test_tampered_body_is_rejected():
    with pytest.raises(WebhookSignatureError):
        verify_webhook(
            secret=SECRET,
            signature_header=header_for(NOW, BODY),
            body=BODY.replace(b"evt_1", b"evt_2"),
            now=NOW,
        )


def test_wrong_secret_is_rejected():
    with pytest.raises(WebhookSignatureError, match="No signature matched"):
        verify_webhook(secret=SECRET, signature_header=header_for(NOW, BODY, "whsec_other"), body=BODY, now=NOW)


def test_timestamp_outside_five_minutes_is_rejected():
    with pytest.raises(WebhookSignatureError, match="outside the tolerance window"):
        verify_webhook(secret=SECRET, signature_header=header_for(NOW - 301, BODY), body=BODY, now=NOW)


def test_malformed_header_is_rejected():
    with pytest.raises(WebhookSignatureError, match="Malformed"):
        verify_webhook(secret=SECRET, signature_header="nope", body=BODY, now=NOW)


def test_non_numeric_timestamp_is_rejected():
    with pytest.raises(WebhookSignatureError, match="Bad timestamp"):
        verify_webhook(secret=SECRET, signature_header="t=abc,v1=00", body=BODY, now=NOW)
