from __future__ import annotations

import json
from typing import Any, Callable, Dict, Optional

import pytest

from gyvar import Gyvar
from tests.conftest import KEY_ID, json_reply

ONE = {"id": "x_1", "status": "ok"}
LIST = {"data": [{"id": "x_1"}], "next_cursor": "next-1"}

# One row per public method. Each row names the exact request the SDK must send, and the value the
# method must return for the server reply. Every row is checked the same way.
ROUTES = [
    pytest.param(lambda g: g.whoami(), "GET", "/v1/whoami", None, None, json_reply(200, {"data": {"key_id": KEY_ID}}), {"key_id": KEY_ID}, id="whoami"),

    pytest.param(lambda g: g.transactions.list(limit=50, cursor="c1"), "GET", "/v1/transactions?limit=50&cursor=c1", None, None, json_reply(200, LIST), LIST, id="transactions.list"),
    pytest.param(lambda g: g.transactions.list(), "GET", "/v1/transactions", None, None, json_reply(200, LIST), LIST, id="transactions.list no params"),
    pytest.param(lambda g: g.transactions.get("t/1 2"), "GET", "/v1/transactions/t%2F1%202", None, None, json_reply(200, {"data": ONE}), ONE, id="transactions.get escapes id"),
    pytest.param(lambda g: g.transactions.get_by_reference("inv 881"), "GET", "/v1/transactions/reference/inv%20881", None, None, json_reply(200, {"data": ONE}), ONE, id="transactions.get_by_reference escapes"),

    pytest.param(lambda g: g.addresses.create(chain="base", reference="cust-1", label="Ama"), "POST", "/v1/addresses", {"chain": "base", "reference": "cust-1", "label": "Ama"}, None, json_reply(200, {"data": ONE}), ONE, id="addresses.create"),
    pytest.param(lambda g: g.addresses.list(limit=5), "GET", "/v1/addresses?limit=5", None, None, json_reply(200, LIST), LIST, id="addresses.list"),

    pytest.param(lambda g: g.balances.list(), "GET", "/v1/balances", None, None, json_reply(200, {"data": [{"asset": "USDT"}]}), [{"asset": "USDT"}], id="balances.list returns array"),

    pytest.param(lambda g: g.corridors.list(), "GET", "/v1/corridors", None, None, json_reply(200, {"data": [{"country": "GH"}]}), [{"country": "GH"}], id="corridors.list returns array"),
    pytest.param(lambda g: g.corridors.banks("GH"), "GET", "/v1/corridors/GH/banks", None, None, json_reply(200, {"data": [{"code": "044"}]}), [{"code": "044"}], id="corridors.banks"),

    pytest.param(lambda g: g.beneficiaries.list(limit=10, cursor="b"), "GET", "/v1/beneficiaries?limit=10&cursor=b", None, None, json_reply(200, LIST), LIST, id="beneficiaries.list"),
    pytest.param(lambda g: g.beneficiaries.get("ben_1"), "GET", "/v1/beneficiaries/ben_1", None, None, json_reply(200, {"data": ONE}), ONE, id="beneficiaries.get"),

    pytest.param(lambda g: g.checkout.orders.create({"amount": "25.00", "currency": "GHS"}, idempotency_key="ord-1"), "POST", "/v1/checkout/orders", {"amount": "25.00", "currency": "GHS"}, {"Idempotency-Key": "ord-1"}, json_reply(201, {"data": ONE}), ONE, id="checkout.orders.create with key"),
    pytest.param(lambda g: g.checkout.orders.create({"amount": "1.00", "currency": "GHS"}), "POST", "/v1/checkout/orders", {"amount": "1.00", "currency": "GHS"}, None, json_reply(201, {"data": ONE}), ONE, id="checkout.orders.create without key"),
    pytest.param(lambda g: g.checkout.orders.list(limit=3), "GET", "/v1/checkout/orders?limit=3", None, None, json_reply(200, LIST), LIST, id="checkout.orders.list"),
    pytest.param(lambda g: g.checkout.orders.get("ord_1"), "GET", "/v1/checkout/orders/ord_1", None, None, json_reply(200, {"data": ONE}), ONE, id="checkout.orders.get"),
    pytest.param(lambda g: g.checkout.orders.get_by_reference("order-1042"), "GET", "/v1/checkout/orders/reference/order-1042", None, None, json_reply(200, {"data": ONE}), ONE, id="checkout.orders.get_by_reference"),
    pytest.param(lambda g: g.checkout.orders.cancel("ord_1"), "POST", "/v1/checkout/orders/ord_1/cancel", None, None, json_reply(200, {"data": ONE}), ONE, id="checkout.orders.cancel"),

    pytest.param(lambda g: g.customers.create({"reference": "c-1", "type": "individual"}, idempotency_key="cus-1"), "POST", "/v1/customers", {"reference": "c-1", "type": "individual"}, {"Idempotency-Key": "cus-1"}, json_reply(201, {"data": ONE}), ONE, id="customers.create"),
    pytest.param(lambda g: g.customers.list(cursor="k"), "GET", "/v1/customers?cursor=k", None, None, json_reply(200, LIST), LIST, id="customers.list"),
    pytest.param(lambda g: g.customers.get("cus_1"), "GET", "/v1/customers/cus_1", None, None, json_reply(200, {"data": ONE}), ONE, id="customers.get"),
    pytest.param(lambda g: g.customers.get_by_reference("c-1"), "GET", "/v1/customers/reference/c-1", None, None, json_reply(200, {"data": ONE}), ONE, id="customers.get_by_reference"),
    pytest.param(lambda g: g.customers.update("cus_1", {"phone": "+233"}), "PATCH", "/v1/customers/cus_1", {"phone": "+233"}, None, json_reply(200, {"data": ONE}), ONE, id="customers.update sends PATCH"),

    pytest.param(lambda g: g.lightning.create_invoice({"amount_sat": 2100, "reference": "inv-1"}), "POST", "/v1/lightning/invoices", {"amount_sat": 2100, "reference": "inv-1"}, None, json_reply(201, {"data": ONE}), ONE, id="lightning.create_invoice"),

    pytest.param(lambda g: g.payouts.get("po_1"), "GET", "/v1/payouts/po_1", None, None, json_reply(200, {"data": ONE}), ONE, id="payouts.get"),

    pytest.param(lambda g: g.virtual_accounts.create({"customer_id": "cus_1", "currency": "NGN"}, idempotency_key="va-1"), "POST", "/v1/virtual-accounts", {"customer_id": "cus_1", "currency": "NGN"}, {"Idempotency-Key": "va-1"}, json_reply(201, {"data": ONE}), ONE, id="virtual_accounts.create"),
    pytest.param(lambda g: g.virtual_accounts.list(limit=2), "GET", "/v1/virtual-accounts?limit=2", None, None, json_reply(200, LIST), LIST, id="virtual_accounts.list"),
    pytest.param(lambda g: g.virtual_accounts.get("va_1"), "GET", "/v1/virtual-accounts/va_1", None, None, json_reply(200, {"data": ONE}), ONE, id="virtual_accounts.get"),
]


@pytest.mark.parametrize("call, method, target, body, headers, reply, expect", ROUTES)
def test_route(make_client, call: Callable[[Gyvar], Any], method: str, target: str, body: Optional[Any], headers: Optional[Dict[str, str]], reply, expect):
    client, transport = make_client(lambda _c: reply)

    result = call(client)

    assert len(transport.calls) == 1, "exactly one HTTP request"
    sent = transport.calls[0]
    assert sent.method == method
    assert sent.url == f"https://api.gyvar.com{target}"
    assert sent.headers["X-Gyvar-Key"] == KEY_ID, "every /v1 call is signed with the key id"
    assert "X-Gyvar-Signature" in sent.headers

    if body is not None:
        assert json.loads(sent.body or b"null") == body
        assert sent.headers["Content-Type"] == "application/json"
    else:
        assert sent.body is None, "no body for this route"

    for name, value in (headers or {}).items():
        assert sent.headers[name] == value
    if not headers:
        assert "Idempotency-Key" not in sent.headers, "no idempotency header unless asked"

    assert result == expect


def test_my_egress_ip_is_unauthenticated(make_client):
    client, transport = make_client(lambda _c: json_reply(200, {"data": {"ip": "203.0.113.10"}}))

    assert client.my_egress_ip() == "203.0.113.10"
    assert transport.calls[0].url == "https://api.gyvar.com/api/ip"
    assert "X-Gyvar-Key" not in transport.calls[0].headers


def test_base_url_trailing_slashes_are_stripped(make_client):
    from tests.conftest import FakeTransport, PRIVATE_KEY
    from gyvar import Response

    transport = FakeTransport(respond=lambda _c: json_reply(200, {"data": {}}))
    client = Gyvar(key_id=KEY_ID, private_key=PRIVATE_KEY, base_url="https://staging.example.test//", transport=transport)

    client.whoami()

    assert transport.calls[0].url == "https://staging.example.test/v1/whoami"


def test_mode_reflects_the_key_handle():
    from tests.conftest import PRIVATE_KEY

    sandbox = Gyvar(key_id=KEY_ID, private_key=PRIVATE_KEY, transport=lambda *a: None)
    live = Gyvar(key_id="gyv_k_live_00000000000000000000000000000000", private_key=PRIVATE_KEY, transport=lambda *a: None)
    assert sandbox.mode == "sandbox"
    assert live.mode == "live"
