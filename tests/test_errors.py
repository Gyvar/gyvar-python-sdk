from __future__ import annotations

import pytest

from gyvar import GyvarError
from tests.conftest import json_reply, raw_reply

# Every code the API contract lists. If the server adds one, add it here.
CONTRACT_CODES = [
    "missing_signature_headers", "bad_timestamp", "clock_skew", "bad_nonce", "nonce_replayed",
    "signature_invalid", "key_not_found", "key_revoked", "key_disabled", "key_expired",
    "ip_not_allowed", "project_unavailable", "rate_limited",
    "unsupported_chain", "acceptance_unavailable", "project_paused", "address_limit_reached",
    "not_found", "invalid_cursor", "capability_required",
]


@pytest.mark.parametrize("code", CONTRACT_CODES)
def test_contract_code_surfaces_with_its_code_and_status(make_client, code):
    client, _ = make_client(lambda _c: json_reply(403, {"status_code": 403, "message": f"prose for {code}", "details": {"code": code}}))

    with pytest.raises(GyvarError) as info:
        client.whoami()

    assert info.value.code == code
    assert info.value.status == 403
    assert str(info.value) == f"prose for {code}"


def test_ip_not_allowed_exposes_the_observed_address(make_client):
    client, _ = make_client(lambda _c: json_reply(403, {"message": "nope", "details": {"code": "ip_not_allowed", "observed_ip": "198.51.100.7"}}))

    with pytest.raises(GyvarError) as info:
        client.whoami()

    assert info.value.observed_ip == "198.51.100.7"


def test_error_without_a_code_falls_back_to_http_error(make_client):
    client, _ = make_client(lambda _c: json_reply(500, {"message": "boom"}))

    with pytest.raises(GyvarError) as info:
        client.whoami()

    assert info.value.code == "http_error"
    assert info.value.status == 500


def test_non_json_error_page_is_a_gyvar_error_with_the_real_status(make_client):
    client, _ = make_client(lambda _c: raw_reply(502, "<html><body>Bad Gateway</body></html>"))

    with pytest.raises(GyvarError) as info:
        client.whoami()

    assert info.value.status == 502
    assert info.value.code == "http_error"


def test_empty_error_body_is_a_gyvar_error_with_the_real_status(make_client):
    client, _ = make_client(lambda _c: raw_reply(503, ""))

    with pytest.raises(GyvarError) as info:
        client.whoami()

    assert info.value.status == 503
    assert info.value.code == "http_error"


def test_200_with_non_json_body_is_invalid_response_not_a_decode_error(make_client):
    client, _ = make_client(lambda _c: raw_reply(200, "<html>maintenance</html>"))

    with pytest.raises(GyvarError) as info:
        client.whoami()

    assert info.value.code == "invalid_response"
    assert info.value.status == 200


def test_200_with_empty_body_returns_none(make_client):
    client, _ = make_client(lambda _c: raw_reply(200, ""))

    assert client.whoami() is None


def test_my_egress_ip_failed_lookup_raises_ip_lookup_failed(make_client):
    client, _ = make_client(lambda _c: raw_reply(500, "nope"))

    with pytest.raises(GyvarError) as info:
        client.my_egress_ip()

    assert info.value.code == "ip_lookup_failed"


def test_my_egress_ip_non_json_200_is_invalid_response(make_client):
    client, _ = make_client(lambda _c: raw_reply(200, "not json"))

    with pytest.raises(GyvarError) as info:
        client.my_egress_ip()

    assert info.value.code == "invalid_response"


def test_bad_key_id_is_refused_before_any_request(make_client):
    from gyvar import Gyvar
    from tests.conftest import PRIVATE_KEY

    with pytest.raises(ValueError, match="gyv_k_live_ or gyv_k_sandbox_"):
        Gyvar(key_id="sk_live_nope", private_key=PRIVATE_KEY, transport=lambda *a: None)
