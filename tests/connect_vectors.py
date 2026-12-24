"""Reader and runner of tests/fixtures/connect_vectors.json - cases of the dpay Connect client shared by all dpay
SDKs (format: ``_format`` in the file).

The file is a byte-for-byte copy of the PHP SDK ``tests/Fixtures/connect_vectors.json``. All keys, ids and people
in it are invented.
"""

from __future__ import annotations

import base64
import inspect
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from dpay import (
    AccessDeniedError,
    ApiError,
    ApiRequest,
    ApiResponse,
    ApiServerError,
    AuthenticationError,
    CardRecurringRegistration,
    ConnectClient,
    ConnectFee,
    ConnectRefundRequest,
    DocumentUpload,
    DPayValueError,
    InvalidRequestError,
    Money,
    NotFoundError,
    Payer,
    PaymentRejectedError,
    PayoutInstruction,
    PayoutPosition,
    RateLimitError,
    RecurringRegistration,
    RegisteredPayment,
    RegisterPaymentRequest,
    ReturnUrls,
    SignatureVerificationError,
    WebhookTarget,
    connect,
)
from dpay.aio import AsyncConnectClient
from dpay.connect.models import ConnectModel
from dpay.payout.models import PageMeta
from dpay.testing import MockAsyncHttpClient, MockHttpClient

DATA: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "connect_vectors.json").read_text("utf-8")
)

API_KEY: str = DATA["api_key"]
API_KEYS: dict[str, list[str]] = DATA["api_keys"]
CASES: list[dict[str, Any]] = DATA["cases"]
WEBHOOKS: dict[str, Any] = DATA["webhooks"]

ERRORS: dict[str, type[Exception]] = {
    "value_error": DPayValueError,
    "api_error": ApiError,
    "authentication_error": AuthenticationError,
    "access_denied_error": AccessDeniedError,
    "not_found_error": NotFoundError,
    "invalid_request_error": InvalidRequestError,
    "rate_limit_error": RateLimitError,
    "api_server_error": ApiServerError,
    "payment_rejected_error": PaymentRejectedError,
    "signature_verification_error": SignatureVerificationError,
}

# Helpers of the models, compared through ``expect.derived``
DERIVED = {
    "is_final": "is_final",
    "is_succeeded": "is_succeeded",
    "is_failed": "is_failed",
    "is_pending": "is_pending",
    "is_idempotent_replay": "is_idempotent_replay",
    "is_paid": "is_paid",
    "is_inline_processing": "is_internal_processing",
    "is_simulated": "is_simulated",
    "is_complete": "is_complete",
    "has_more": "has_more",
    "redirect_url": "redirect_url",
}

# Properties named differently than the API field; every other property has the name of its field
RENAMED: dict[type[Any], dict[str, str]] = {
    connect.ConsentList: {"items": "data"},
    connect.Consent: {"is_required": "required"},
    connect.NextAction: {"is_embeddable": "embeddable"},
    connect.ActivationPayment: {"is_simulated": "simulated"},
    connect.ActivationStatus: {
        "is_paid": "paid",
        "is_promo_applied": "promo_applied",
        "is_owner_confirmed": "owner_confirmed",
        "is_activated": "activated",
    },
    connect.MerchantTransaction: {"refunded_amount_minor": "refunded_amount"},
    connect.Settlement: {"is_declined": "declined"},
    connect.ConnectRefundPreview: {"refund_status": "status"},
    connect.ConnectPayoutResult: {"is_simulated": "simulated"},
}

# Models whose fields are wrapped in one key of the response
WRAPPED: dict[type[Any], str] = {
    connect.ActivationPayment: "data",
    connect.ActivationStatus: "data",
    connect.OwnerVerification: "data",
    connect.ConnectRefund: "refund",
    connect.ConnectRefundPreview: "preview",
}


def name_of(item: dict[str, Any]) -> str:
    return str(item["name"])


def snake_case(name: str) -> str:
    return re.sub(r"(?<=[a-z])([A-Z])", r"_\1", name).lower()


def properties(model: type[Any]) -> list[str]:
    return [
        name
        for name, _ in inspect.getmembers(model, lambda member: isinstance(member, property))
        if not name.startswith("_")
    ]


def to_api(value: Any) -> Any:
    """What the typed accessors give, in the shape of the API response."""
    if isinstance(value, Money):
        return value.minor / 100
    if isinstance(value, list):
        return [to_api(item) for item in value]
    if isinstance(value, connect.CursorPage):
        return {"data": to_api(value.items), "next_cursor": value.next_cursor}
    if isinstance(value, PageMeta):
        return dict(vars(value))
    if isinstance(value, RegisteredPayment):
        return {"transactionId": value.transaction_id, "msg": value.message}
    if isinstance(value, ConnectModel):
        renamed = RENAMED.get(type(value), {})
        data = {renamed.get(name, name): to_api(getattr(value, name)) for name in properties(type(value))}
        wrapper = WRAPPED.get(type(value))
        return data if wrapper is None else {wrapper: data}
    return value


# Calls


def _refund(data: dict[str, Any]) -> ConnectRefundRequest:
    amount = _money(data) if "value_minor" in data else None
    request = ConnectRefundRequest.create(data["transaction_id"], amount)
    if "reason" in data:
        request.with_reason(data["reason"])
    for item in data.get("item_refunds", []):
        request.with_item_refund(item["item_ref"], Money.pln(item["amount_minor"]))
    assert set(data) <= {"transaction_id", "value_minor", "currency", "reason", "item_refunds"}
    return request


def _money(data: dict[str, Any]) -> Money:
    return Money.of(data["value_minor"], data.get("currency", "PLN"))


def _fee(data: dict[str, Any]) -> ConnectFee:
    assert set(data) <= {"fee_amount_minor", "fee_allocation"}
    fee = ConnectFee.create(Money.pln(data["fee_amount_minor"]) if "fee_amount_minor" in data else None)
    for item in data.get("fee_allocation", []):
        fee.with_allocation(
            item["item_ref"], Money.pln(item["paid_amount_minor"]), Money.pln(item["fee_gross_minor"])
        )
    return fee


def _payment(data: dict[str, Any]) -> RegisterPaymentRequest:
    urls = ReturnUrls(data["url_success"], data["url_fail"], data.get("url_ipn"))
    request = RegisterPaymentRequest.create(_money(data), data["transactionType"], urls)
    setters: dict[str, Callable[[Any], object]] = {
        "description": request.with_description,
        "custom": request.with_custom,
        "reference": request.with_reference,
        "email": lambda value: request.with_payer(Payer.create().with_email(value)),
        "creditcard": request.with_credit_card,
        "blik_code": lambda value: request.with_blik_code(value, data["user_agent"], data["user_ip"]),
        "authorize_only": request.with_authorize_only,
        "recurring_alias": request.with_recurring_alias,
        "card_recurring_alias": request.with_card_recurring_alias,
        "card_recurring_operation": request.with_card_recurring_operation,
        "recurring_registration": lambda value: request.with_recurring_registration(
            RecurringRegistration.create(value["label"], value["model"], value["terms_url"])
        ),
        "register_card_recurring": lambda value: request.with_card_recurring(
            CardRecurringRegistration.create(value["label"])
        ),
        "webhook": lambda value: request.with_webhook(WebhookTarget(value["url"], value.get("events", []))),
        "payout": lambda value: request.with_payout(
            PayoutInstruction.create(
                [
                    PayoutPosition(item["iban"], item["title"], Money.pln(item["amount_minor"]))
                    for item in value["positions"]
                ]
            )
        ),
        "connect": lambda value: request.with_connect_fee(_fee(value)),
    }
    read = {"value_minor", "currency", "transactionType", "url_success", "url_fail", "url_ipn"}
    for key in [key for key in data if key not in read | {"user_agent", "user_ip"}]:
        setters[key](data[key])
    return request


def _document(data: dict[str, Any]) -> DocumentUpload:
    contents = base64.b64decode(data["content_base64"], validate=True)
    if "document_id" in data:
        return DocumentUpload.regulated(data["document_id"], data["filename"], contents)
    return DocumentUpload.create(data["document_type"], data["subject"], data["filename"], contents)


def _arguments(call: dict[str, Any]) -> dict[str, Any]:
    arguments = dict(call["args"])
    if "request" in arguments:
        build = _payment if call["service"] == "payments" else _refund
        arguments["request"] = build(arguments["request"])
    if "document" in arguments:
        arguments["document"] = _document(arguments["document"])
    return arguments


def _queue(case: dict[str, Any], transport: MockHttpClient) -> None:
    for exchange in case["exchanges"]:
        response = exchange["response"]
        body = response["raw_body"] if "raw_body" in response else json.dumps(response["body"])
        transport.queue(ApiResponse(response["status"], response["headers"], body))


def run(case: dict[str, Any]) -> tuple[Any, list[ApiRequest]]:
    """Result (or the raised error) and the requests of the case on ``ConnectClient``."""
    transport = MockHttpClient()
    _queue(case, transport)
    client = ConnectClient(api_key=API_KEY, http_client=transport)
    call = case["call"]
    try:
        # Building the request is a part of the call: some arguments are refused there
        result = getattr(getattr(client, call["service"]), snake_case(call["method"]))(**_arguments(call))
        if inspect.isgenerator(result):
            result = list(result)
    except Exception as error:
        result = error
    return result, transport.requests


async def run_async(case: dict[str, Any]) -> tuple[Any, list[ApiRequest]]:
    """The same on ``AsyncConnectClient``."""
    transport = MockAsyncHttpClient()
    _queue(case, transport)
    client = AsyncConnectClient(api_key=API_KEY, http_client=transport)
    call = case["call"]
    try:
        result = getattr(getattr(client, call["service"]), snake_case(call["method"]))(**_arguments(call))
        if inspect.isasyncgen(result):
            result = [item async for item in result]
        else:
            result = await result
    except Exception as error:
        result = error
    return result, transport.requests


# Checks


def assert_same(expected: Any, actual: Any, path: str) -> None:
    """Strict JSON equality: ``True`` is not 1, ``"1"`` is not 1, ``{}`` is not ``[]``."""
    assert type(actual) is type(expected), f"{path}: {actual!r} is not {expected!r}"
    if isinstance(expected, dict):
        assert set(actual) == set(expected), path
        for key, value in expected.items():
            assert_same(value, actual[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert len(actual) == len(expected), path
        for index, value in enumerate(expected):
            assert_same(value, actual[index], f"{path}[{index}]")
    else:
        assert actual == expected, path


def assert_subset(expected: Any, actual: Any, path: str) -> None:
    """Compares only the expected keys of objects; lists must have the same length. PLN numbers are compared by
    value (12 and 12.0), everything else strictly."""
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path}: {actual!r}"
        for key, value in expected.items():
            assert key in actual, f"{path}.{key} has no accessor"
            assert_subset(value, actual[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list), f"{path}: {actual!r}"
        assert len(actual) == len(expected), path
        for index, value in enumerate(expected):
            assert_subset(value, actual[index], f"{path}[{index}]")
    elif type(expected) in (int, float) and isinstance(actual, float):
        assert actual == expected, path
    else:
        assert_same(expected, actual, path)


def assert_requests(case: dict[str, Any], requests: list[ApiRequest]) -> None:
    exchanges = case["exchanges"]
    assert len(requests) == len(exchanges)
    for index, (exchange, request) in enumerate(zip(exchanges, requests, strict=True)):
        expected = exchange["request"]
        path = f"request {index}"
        assert_same(expected["method"], request.method, path)
        url = urlsplit(request.url)
        assert (url.scheme, url.netloc, url.path) == ("https", expected["host"], expected["path"])
        query = parse_qsl(url.query, keep_blank_values=True, strict_parsing=url.query != "")
        assert_same(expected["query"], dict(query), f"{path} query")
        assert len(query) == len(expected["query"])
        assert not request.url.endswith("?")

        headers = {name.lower(): str(value) for name, value in request.headers.items()}
        assert headers["authorization"] == "Bearer " + API_KEY
        assert headers["accept"] == "application/json"
        connect_headers = {
            name: headers[name.lower()]
            for name in ("On-Behalf-Of", "Idempotency-Key")
            if name.lower() in headers
        }
        assert_same(expected["headers"], connect_headers, f"{path} headers")
        if expected["body"] is None:
            assert request.body is None
            assert "content-type" not in headers
        else:
            assert request.body is not None
            assert_same(expected["body"], json.loads(request.body), f"{path} body")
            assert headers["content-type"] == "application/json"


def assert_error(expected: dict[str, Any], error: Any) -> None:
    assert isinstance(error, Exception), f"Expected an error, got {error!r}"
    # The class itself: ``api_error`` is not one of its subclasses
    assert type(error) is ERRORS[expected["class"]], repr(error)
    assert API_KEY not in str(error) + repr(error)
    if not isinstance(error, ApiError):
        # Nothing more to compare: the text of local errors is not shared by the SDKs
        assert set(expected) == {"class"}
        return
    actual = {
        "class": expected["class"],
        "status": error.http_status,
        "code": error.error_code,
        "message": error.message,
        "fields": error.field_errors,
        "transaction_id": error.transaction_id,
        "retry_after": getattr(error, "retry_after", None),
        "is_idempotent_replay": getattr(error, "is_idempotent_replay", False),
    }
    for key, value in expected.items():
        assert_same(value, actual[key], key)


def assert_result(expect: dict[str, Any], result: Any) -> None:
    if isinstance(result, Exception):
        raise result
    expected = expect["result"]
    actual = to_api(result)
    if isinstance(result, list) and isinstance(expected, dict):
        (wrapper,) = expected
        assert wrapper in ("data", "invitations")
        actual = {wrapper: actual}
    assert_subset(expected, actual, "result")
    model = result.meta if isinstance(result, connect.SettlementDetails) else result
    for name, value in expect.get("derived", {}).items():
        assert_same(value, getattr(model, DERIVED[name]), name)


def check(case: dict[str, Any], result: Any, requests: list[ApiRequest]) -> None:
    expect = case["expect"]
    if "error" in expect:
        assert_error(expect["error"], result)
    else:
        assert_result(expect, result)
    assert_requests(case, requests)
