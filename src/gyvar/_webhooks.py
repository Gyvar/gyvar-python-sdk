"""Verification for webhooks sent by Gyvar.

The header looks like `t=<unix seconds>,v1=<hex>[,v1=<hex>]`. Each v1 value is an HMAC-SHA256
over `<t>.<raw body>`, keyed with the whole whsec_ secret, prefix included. Two v1 values appear
during a secret rotation, and either one is accepted.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Optional, Union

WEBHOOK_SIGNATURE_HEADER = "X-Gyvar-Signature"
WEBHOOK_TOLERANCE_SECONDS = 5 * 60


class WebhookSignatureError(Exception):
    """Raised when a webhook fails verification. Respond with a 4xx and do not process it."""


def verify_webhook(
    *,
    secret: str,
    signature_header: str,
    body: Union[bytes, str],
    now: Optional[int] = None,
    tolerance_seconds: int = WEBHOOK_TOLERANCE_SECONDS,
) -> Any:
    """Verifies the signature and returns the parsed event.

    Verify the raw body before you parse it: an unverified body is attacker input. Pass the
    exact bytes received, not a re-serialised dict.
    """
    parts = [p.strip() for p in signature_header.split(",")]
    ts = next((p[2:] for p in parts if p.startswith("t=")), None)
    sigs = [p[3:] for p in parts if p.startswith("v1=")]
    if not ts or not sigs:
        raise WebhookSignatureError("Malformed signature header.")
    try:
        secs = int(ts)
    except ValueError as exc:
        raise WebhookSignatureError("Bad timestamp in signature header.") from exc

    current = int(time.time()) if now is None else now
    if abs(secs - current) > tolerance_seconds:
        raise WebhookSignatureError("Signature timestamp is outside the tolerance window.")

    body_bytes = body.encode("utf-8") if isinstance(body, str) else body
    expected = hmac.new(
        secret.encode("utf-8"), ts.encode("ascii") + b"." + body_bytes, hashlib.sha256
    ).hexdigest()
    if not any(hmac.compare_digest(candidate.lower(), expected) for candidate in sigs):
        raise WebhookSignatureError("No signature matched.")

    return json.loads(body_bytes.decode("utf-8"))
