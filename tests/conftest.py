from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

import pytest

from gyvar import Gyvar, Response

KEY_ID = "gyv_k_sandbox_00000000000000000000000000000000"
# The published test seed: bytes 0x00..0x1f.
PRIVATE_KEY = base64.b64encode(bytes(range(32))).decode("ascii")


@dataclass
class Call:
    method: str
    url: str
    headers: Dict[str, str]
    body: Optional[bytes]


@dataclass
class FakeTransport:
    """Records every request and answers with whatever the test chooses."""

    respond: Callable[[Call], Response]
    calls: List[Call] = field(default_factory=list)

    def __call__(self, method: str, url: str, headers: Dict[str, str], body: Optional[bytes]) -> Response:
        call = Call(method=method, url=url, headers=dict(headers), body=body)
        self.calls.append(call)
        return self.respond(call)


def json_reply(status: int, payload: Any) -> Response:
    import json

    return Response(status=status, body=json.dumps(payload).encode("utf-8"))


def raw_reply(status: int, text: str) -> Response:
    return Response(status=status, body=text.encode("utf-8"))


@pytest.fixture
def make_client():
    def _make(respond: Callable[[Call], Response]):
        transport = FakeTransport(respond=respond)
        client = Gyvar(key_id=KEY_ID, private_key=PRIVATE_KEY, transport=transport)
        return client, transport

    return _make
