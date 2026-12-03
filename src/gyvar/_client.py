"""The Gyvar client. Resources map one-to-one onto /v1 routes.

Money-moving routes (transfers, payout creation, cancellation and re-routing, buy orders, Lightning
payments, beneficiary creation and deletion, account lookup) are intentionally not wrapped here.
Payment links are console-only in v1 and are not wrapped either.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional, cast

from ._signing import load_seed, sign_request

DEFAULT_BASE_URL = "https://api.gyvar.com"
DEFAULT_TIMEOUT_SECONDS = 30.0

_KEY_ID_PATTERN = re.compile(r"^gyv_k_(live|sandbox)_")


@dataclass(frozen=True)
class Response:
    status: int
    body: bytes


Transport = Callable[[str, str, Dict[str, str], Optional[bytes]], Response]


def _urllib_transport(
    method: str, url: str, headers: Dict[str, str], body: Optional[bytes]
) -> Response:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=DEFAULT_TIMEOUT_SECONDS) as response:
            return Response(status=response.status, body=response.read())
    except urllib.error.HTTPError as err:
        return Response(status=err.code, body=err.read())


class GyvarError(Exception):
    """Raised for any non-2xx response.

    `code` is the stable contract; `message` is prose and may change. Branch on `code`.
    """

    def __init__(self, status: int, code: str, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details: Dict[str, Any] = details or {}

    @property
    def observed_ip(self) -> Optional[str]:
        """Set on ip_not_allowed: the address the server saw. Add it to the key's allowlist."""
        value = self.details.get("observed_ip")
        return value if isinstance(value, str) else None


def _parse_body(raw: bytes, status: int) -> Any:
    if not raw:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        preview = raw[:200].decode("utf-8", errors="replace")
        raise GyvarError(
            status, "invalid_response", f"Response was not JSON (HTTP {status}).", {"body_preview": preview}
        ) from exc


def _error_envelope(raw: bytes) -> Dict[str, Any]:
    try:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _query(params: Mapping[str, Any]) -> str:
    present = {k: v for k, v in params.items() if v is not None}
    return "?" + urllib.parse.urlencode(present) if present else ""


def _escape(value: str) -> str:
    return urllib.parse.quote(str(value), safe="")


class Gyvar:
    """Entry point. Build one per key and reuse it: the client holds no per-request state."""

    def __init__(
        self,
        *,
        key_id: str,
        private_key: str,
        base_url: str = DEFAULT_BASE_URL,
        transport: Optional[Transport] = None,
    ) -> None:
        if not _KEY_ID_PATTERN.match(key_id):
            raise ValueError("key_id must start with gyv_k_live_ or gyv_k_sandbox_.")
        self._key_id = key_id
        self._seed = load_seed(private_key)
        self._base_url = base_url.rstrip("/")
        self._transport: Transport = transport or _urllib_transport

        self.transactions = Transactions(self)
        self.addresses = Addresses(self)
        self.balances = Balances(self)
        self.corridors = Corridors(self)
        self.beneficiaries = Beneficiaries(self)
        self.checkout = Checkout(self)
        self.customers = Customers(self)
        self.lightning = Lightning(self)
        self.payouts = Payouts(self)
        self.virtual_accounts = VirtualAccounts(self)

    @property
    def mode(self) -> str:
        """'live' or 'sandbox', read from the key id. The server enforces it either way."""
        return "live" if self._key_id.startswith("gyv_k_live_") else "sandbox"

    def whoami(self) -> Optional[Dict[str, Any]]:
        """Confirms the key authenticates and reports which key it is. Moves nothing."""
        return self._one_dict("GET", "/v1/whoami")

    def my_egress_ip(self) -> str:
        """The address the server sees for this machine. Unauthenticated: no key is sent."""
        response = self._transport("GET", f"{self._base_url}/api/ip", {}, None)
        if not 200 <= response.status < 300:
            raise GyvarError(response.status, "ip_lookup_failed", f"GET /api/ip returned {response.status}")
        body = _parse_body(response.body, response.status) or {}
        data = body.get("data") or {}
        return str(data.get("ip", ""))

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Any:
        """Signs and sends one request and returns the parsed body.

        `path` must include the query string: that exact string is signed and sent. This is
        internal; resource methods are the public surface.
        """
        raw_body = b"" if body is None else json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        all_headers = sign_request(
            method=method, uri=path, body=raw_body, key_id=self._key_id, seed=self._seed
        )
        if headers:
            all_headers.update(headers)
        if raw_body:
            all_headers["Content-Type"] = "application/json"

        response = self._transport(method, self._base_url + path, all_headers, raw_body or None)
        if not 200 <= response.status < 300:
            envelope = _error_envelope(response.body)
            details = envelope.get("details") or {}
            raw_code = details.get("code")
            code = raw_code if isinstance(raw_code, str) else "http_error"
            prose = envelope.get("message")
            message = prose if isinstance(prose, str) and prose else f"Request failed with HTTP {response.status}"
            raise GyvarError(response.status, code, message, details)
        return _parse_body(response.body, response.status)

    def _one(self, method: str, path: str, body: Any = None, headers: Optional[Dict[str, str]] = None) -> Any:
        """Single objects arrive wrapped in { data }. Unwraps them, returning None for an empty body."""
        envelope = self.request(method, path, body, headers)
        return envelope.get("data") if isinstance(envelope, dict) else None

    def _one_dict(self, method: str, path: str, body: Any = None, headers: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
        return cast(Optional[Dict[str, Any]], self._one(method, path, body, headers))

    def _one_list(self, method: str, path: str, body: Any = None, headers: Optional[Dict[str, str]] = None) -> Optional[List[Any]]:
        return cast(Optional[List[Any]], self._one(method, path, body, headers))

    def _page(self, path: str, params: Mapping[str, Any]) -> Dict[str, Any]:
        result = self.request("GET", path + _query(params))
        return result if isinstance(result, dict) else {"data": []}


class _Resource:
    def __init__(self, client: Gyvar) -> None:
        self._client = client


def _idem(key: Optional[str]) -> Optional[Dict[str, str]]:
    return {"Idempotency-Key": key} if key else None


class Transactions(_Resource):
    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Dict[str, Any]:
        """Keyset-paginated feed of inbound and outbound transactions, newest first."""
        return self._client._page("/v1/transactions", {"limit": limit, "cursor": cursor})

    def get(self, transaction_id: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/transactions/{_escape(transaction_id)}")

    def get_by_reference(self, reference: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/transactions/reference/{_escape(reference)}")


class Addresses(_Resource):
    def create(self, *, chain: str, reference: Optional[str] = None, label: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Addresses are per chain, never per asset. `reference` is the idempotency key."""
        body = {"chain": chain, "reference": reference, "label": label}
        return self._client._one_dict("POST", "/v1/addresses", {k: v for k, v in body.items() if v is not None})

    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Dict[str, Any]:
        return self._client._page("/v1/addresses", {"limit": limit, "cursor": cursor})


class Balances(_Resource):
    def list(self) -> Optional[List[Any]]:
        """One entry per asset."""
        return self._client._one_list("GET", "/v1/balances")


class Corridors(_Resource):
    def list(self) -> Optional[List[Any]]:
        """Live payout corridors."""
        return self._client._one_list("GET", "/v1/corridors")

    def banks(self, country: str) -> Optional[List[Any]]:
        return self._client._one_list("GET", f"/v1/corridors/{_escape(country)}/banks")


class Beneficiaries(_Resource):
    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Dict[str, Any]:
        return self._client._page("/v1/beneficiaries", {"limit": limit, "cursor": cursor})

    def get(self, beneficiary_id: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/beneficiaries/{_escape(beneficiary_id)}")


class CheckoutOrders(_Resource):
    def create(self, body: Dict[str, Any], *, idempotency_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Creates a store order. Pass an idempotency key so a retry cannot create a second one."""
        return self._client._one_dict("POST", "/v1/checkout/orders", body, _idem(idempotency_key))

    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Dict[str, Any]:
        return self._client._page("/v1/checkout/orders", {"limit": limit, "cursor": cursor})

    def get(self, order_id: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/checkout/orders/{_escape(order_id)}")

    def get_by_reference(self, reference: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/checkout/orders/reference/{_escape(reference)}")

    def cancel(self, order_id: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("POST", f"/v1/checkout/orders/{_escape(order_id)}/cancel")


class Checkout(_Resource):
    def __init__(self, client: Gyvar) -> None:
        super().__init__(client)
        self.orders = CheckoutOrders(client)


class Customers(_Resource):
    def create(self, body: Dict[str, Any], *, idempotency_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Receive capability. `type` is 'individual' or 'business'."""
        return self._client._one_dict("POST", "/v1/customers", body, _idem(idempotency_key))

    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Dict[str, Any]:
        return self._client._page("/v1/customers", {"limit": limit, "cursor": cursor})

    def get(self, customer_id: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/customers/{_escape(customer_id)}")

    def get_by_reference(self, reference: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/customers/reference/{_escape(reference)}")

    def update(self, customer_id: str, patch: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Partial update: send only the fields that change."""
        return self._client._one_dict("PATCH", f"/v1/customers/{_escape(customer_id)}", patch)


class Lightning(_Resource):
    def create_invoice(self, body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Single-use invoice. `reference` is required and is the idempotency key."""
        return self._client._one_dict("POST", "/v1/lightning/invoices", body)


class Payouts(_Resource):
    def get(self, payout_id: str) -> Optional[Dict[str, Any]]:
        """Status only. Creating, cancelling and re-routing payouts are not part of this SDK."""
        return self._client._one_dict("GET", f"/v1/payouts/{_escape(payout_id)}")


class VirtualAccounts(_Resource):
    def create(self, body: Dict[str, Any], *, idempotency_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Needs the virtual_accounts capability. `currency` is required and never defaulted."""
        return self._client._one_dict("POST", "/v1/virtual-accounts", body, _idem(idempotency_key))

    def list(self, *, limit: Optional[int] = None, cursor: Optional[str] = None) -> Dict[str, Any]:
        return self._client._page("/v1/virtual-accounts", {"limit": limit, "cursor": cursor})

    def get(self, account_id: str) -> Optional[Dict[str, Any]]:
        return self._client._one_dict("GET", f"/v1/virtual-accounts/{_escape(account_id)}")
