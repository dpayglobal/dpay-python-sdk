from __future__ import annotations

import copy
import dataclasses
import json
import pickle
import traceback
from collections.abc import Callable
from typing import Any

import pytest

from dpay import (
    ApiRequest,
    ApiResponse,
    AuthenticationError,
    ConnectClient,
    DPayClient,
    DPayValueError,
    TransportError,
    connect,
)
from dpay._internal import base_urls
from dpay.aio import AsyncConnectClient, AsyncDPayClient
from dpay.testing import MockAsyncHttpClient, MockHttpClient

KEY = "dp_test_ExampleKeyExampleKeyExampleKey000001"

PAGES = (
    {"data": [{"ref": "a"}, {"ref": "b"}], "next_cursor": "c1"},
    {"data": [{"ref": "c"}], "next_cursor": None},
)


def test_minimal_config() -> None:
    config = ConnectClient(api_key=KEY).config
    assert config.timeout == 30
    assert config.http_client is None
    assert config.base_urls.resolve(base_urls.PANEL) == "https://panel.dpay.pl"
    assert config.base_urls.resolve(base_urls.API_PAYMENTS) == "https://api-payments.dpay.pl"


def test_full_config() -> None:
    http = MockHttpClient()
    client = ConnectClient(
        api_key=KEY, timeout=5, http_client=http, base_urls={"panel": "https://mock.example/"}
    )
    assert client.config.timeout == 5
    assert client.config.http_client is http
    assert client.config.base_urls.resolve(base_urls.PANEL) == "https://mock.example"


@pytest.mark.parametrize("client", [ConnectClient, AsyncConnectClient])
@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({}, '"api_key" is required'),
        ({"api_key": 123}, '"api_key" is required'),
        ({"api_key": KEY.encode()}, '"api_key" is required'),
        ({"api_key": KEY, "service": "MyShop"}, 'Unknown option "service"'),
        ({"api_key": KEY, "timeout": 0}, '"timeout"'),
        ({"api_key": KEY, "http_client": object()}, '"http_client"'),
        ({"api_key": KEY, "base_urls": {"sandbox": "https://x.example"}}, "sandbox"),
    ],
)
def test_invalid_options(client: Any, options: dict[str, Any], message: str) -> None:
    with pytest.raises(DPayValueError, match=message) as error:
        client(**options)
    assert "ExampleKey" not in str(error.value)


@pytest.mark.parametrize("client", [ConnectClient, AsyncConnectClient])
def test_invalid_key_is_not_in_the_error(client: Any) -> None:
    with pytest.raises(DPayValueError) as error:
        client(api_key=KEY + "x")
    assert "ExampleKey" not in _recorded(error.value)


def _recorded(error: BaseException) -> str:
    """The traceback with the locals of every SDK frame, as error trackers record it."""
    assert error.__traceback__ is not None
    # Without the frame of the test, whose locals hold the text searched for
    trace = error.__traceback__.tb_next
    assert trace is not None
    return "".join(traceback.TracebackException(type(error), error, trace, capture_locals=True).format())


def _objects(root: object) -> list[object]:
    """Everything reachable from the object through attributes and containers."""
    found: dict[int, object] = {}
    pending = [root]
    while pending:
        item = pending.pop()
        if id(item) in found or isinstance(item, type) or callable(item):
            continue
        found[id(item)] = item
        if isinstance(item, dict):
            pending += [*item.keys(), *item.values()]
        elif isinstance(item, (list, tuple, set)):
            pending += item
        elif hasattr(item, "__dict__"):
            pending.append(vars(item))
    return list(found.values())


def test_key_is_not_visible_in_any_object() -> None:
    http = MockHttpClient()
    http.queue_json(200, PAGES[1])
    client = ConnectClient(api_key=KEY, http_client=http)
    client.merchants.list()

    objects = _objects(client)
    assert any(isinstance(item, ApiRequest) for item in objects)
    assert "ExampleKey" not in "".join(repr(item) for item in objects)
    assert "ExampleKey" not in repr(vars(http.last_request)) + repr(client) + f"{client}"
    assert "ExampleKey" not in repr(dataclasses.asdict(http.last_request))
    # The request really carries the key
    assert http.last_request.headers["Authorization"] == "Bearer " + KEY


@pytest.mark.parametrize("dump", [pickle.dumps, lambda item: pickle.dumps(item, 0)])
def test_client_and_request_cannot_be_pickled(dump: Callable[[object], bytes]) -> None:
    http = MockHttpClient()
    http.queue_json(200, PAGES[1])
    client = ConnectClient(api_key=KEY, http_client=http)
    client.merchants.list()
    for item in (client, client.config, http.last_request):
        with pytest.raises(TypeError) as error:
            dump(item)
        assert "ExampleKey" not in str(error.value)


def test_copied_client_keeps_the_key() -> None:
    client = copy.deepcopy(ConnectClient(api_key=KEY, http_client=MockHttpClient()))
    http = client.config.http_client
    http.queue_json(200, PAGES[1])
    client.merchants.list()
    assert http.last_request.headers["Authorization"] == "Bearer " + KEY
    assert "ExampleKey" not in repr(http.last_request)


def test_key_is_not_in_api_errors() -> None:
    http = MockHttpClient()
    http.queue_json(401, {"message": "Unauthenticated."})
    with pytest.raises(AuthenticationError) as error:
        ConnectClient(api_key=KEY, http_client=http).merchants.get("seller-1")
    assert "ExampleKey" not in _recorded(error.value)


async def test_key_is_not_in_errors_of_the_async_client() -> None:
    http = MockAsyncHttpClient()
    http.queue_json(401, {"message": "Unauthenticated."})
    with pytest.raises(AuthenticationError) as error:
        await AsyncConnectClient(api_key=KEY, http_client=http).merchants.get("seller-1")
    assert "ExampleKey" not in _recorded(error.value)


NO_SERVER = {"panel": "http://127.0.0.1:1", "api_payments": "http://127.0.0.1:1"}


def test_key_is_not_in_a_network_error() -> None:
    with pytest.raises(TransportError) as error:
        ConnectClient(api_key=KEY, base_urls=NO_SERVER).merchants.get("seller-1")
    recorded = _recorded(error.value)
    assert "Authorization" in recorded
    assert "ExampleKey" not in recorded


async def test_key_is_not_in_a_network_error_of_the_async_client() -> None:
    async with AsyncConnectClient(api_key=KEY, base_urls=NO_SERVER) as client:
        with pytest.raises(TransportError) as error:
            await client.merchants.get("seller-1")
    recorded = _recorded(error.value)
    assert "Authorization" in recorded
    assert "ExampleKey" not in recorded


def test_key_is_not_in_an_error_of_a_custom_http_client() -> None:
    class _Broken:
        def request(self, request: ApiRequest) -> ApiResponse:
            headers = dict(request.headers)
            raise TransportError(f"timeout after {len(headers)} headers")

    with pytest.raises(TransportError) as error:
        ConnectClient(api_key=KEY, http_client=_Broken()).merchants.get("seller-1")
    recorded = _recorded(error.value)
    assert "Authorization" in recorded
    assert "ExampleKey" not in recorded


def test_iterate_fetches_pages_lazily() -> None:
    http = MockHttpClient()
    for page in PAGES:
        http.queue_json(200, page)
    merchants = ConnectClient(api_key=KEY, http_client=http).merchants.iterate()
    assert http.requests == []

    seen = []
    for merchant in merchants:
        seen.append((merchant.ref, len(http.requests)))
    assert seen == [("a", 1), ("b", 1), ("c", 2)]


async def test_async_iterate_fetches_pages_lazily() -> None:
    http = MockAsyncHttpClient()
    for page in PAGES:
        http.queue_json(200, page)
    merchants = AsyncConnectClient(api_key=KEY, http_client=http).merchants.iterate()
    assert http.requests == []

    seen = []
    async for merchant in merchants:
        seen.append((merchant.ref, len(http.requests)))
    assert seen == [("a", 1), ("b", 1), ("c", 2)]


async def test_async_clients_close_the_transport() -> None:
    class _Closable(MockAsyncHttpClient):
        closed = 0

        async def aclose(self) -> None:
            self.closed += 1

    http = _Closable()
    async with AsyncConnectClient(api_key=KEY, http_client=http) as client:
        assert isinstance(client, AsyncConnectClient)
    async with AsyncDPayClient(service="MyShop", secret_hash="secret123", http_client=http):
        pass
    assert http.closed == 2


def test_finalization_has_the_next_step() -> None:
    http = MockHttpClient()
    http.queue_json(
        200,
        {
            "ref": "shop-1",
            "status": "in_progress",
            "missing": [],
            "next_action": {
                "type": "continue_onboarding",
                "status": "in_progress",
                "url": "https://panel.example/continue/opaque",
                "embeddable": True,
                "expires_at": "2026-12-31T10:00:00+01:00",
            },
        },
    )
    result = ConnectClient(api_key=KEY, http_client=http).onboarding.finalize("shop-1")
    assert result.is_complete
    assert result.next_action is not None
    assert result.next_action.type == connect.NextAction.TYPE_CONTINUE_ONBOARDING
    assert result.next_action.url == "https://panel.example/continue/opaque"
    assert result.next_action.is_embeddable


@pytest.mark.parametrize(
    "body", ["{}", "[]", '{"data":null,"missing":null,"next_action":[]}', '{"data":"x"}']
)
def test_models_accept_unexpected_bodies(body: str) -> None:
    for name in connect.__all__:
        model = getattr(connect, name)
        if isinstance(model, type) and issubclass(model, connect.models.ConnectModel):
            raw = json.loads(body)
            item: Any = model.from_api(raw if isinstance(raw, dict) else {})
            for attribute in dir(item):
                getattr(item, attribute)


def test_merchant_client_sends_no_authorization() -> None:
    http = MockHttpClient()
    http.queue_json(200, {})
    DPayClient(service="MyShop", secret_hash="secret123", http_client=http).payments.details("tx-1")
    assert "Authorization" not in http.last_request.headers
