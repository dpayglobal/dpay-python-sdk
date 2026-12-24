from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from dpay import (
    ConnectClient,
    ConnectFee,
    ConnectRefundRequest,
    Currency,
    DocumentUpload,
    DPayClient,
    DPayValueError,
    Money,
    RegisterPaymentRequest,
    ReturnUrls,
    TransactionType,
    WebhookEventType,
    WebhookTarget,
)
from dpay.connect import CompanyData
from dpay.testing import MockHttpClient

KEY = "dp_test_ExampleKeyExampleKeyExampleKey000001"
EUR = Money.of(100, Currency.EUR)


def _request() -> RegisterPaymentRequest:
    return RegisterPaymentRequest.create(
        Money.pln(10000),
        TransactionType.TRANSFERS,
        ReturnUrls("https://shop.example/ok", "https://shop.example/fail", "https://shop.example/ipn"),
    )


def test_connect_body_has_no_service_and_carries_the_fee() -> None:
    fee = (
        ConnectFee.create(Money.pln(500))
        .with_allocation("item-1", Money.pln(6000), Money.pln(300))
        .with_allocation("item-2", Money.pln(4000), Money.pln(200))
    )
    body = _request().with_connect_fee(fee).to_connect_api()
    assert "service" not in body
    assert "checksum" not in body
    assert body["value"] == "100.00"
    assert body["connect"] == {
        "fee_amount_minor": 500,
        "fee_allocation": [
            {"item_ref": "item-1", "paid_amount_minor": 6000, "fee_gross_minor": 300},
            {"item_ref": "item-2", "paid_amount_minor": 4000, "fee_gross_minor": 200},
        ],
    }


def test_zero_fee_is_sent() -> None:
    assert ConnectFee.create(Money.pln(0)).to_api() == {"fee_amount_minor": 0}


def test_merchant_client_rejects_the_fee() -> None:
    http = MockHttpClient()
    client = DPayClient(service="MyShop", secret_hash="secret123", http_client=http)
    with pytest.raises(DPayValueError, match="A Connect fee can be used only with ConnectClient"):
        client.payments.register(_request().with_connect_fee(ConnectFee.create(Money.pln(500))))
    assert http.requests == []


def test_merchant_body_is_unchanged() -> None:
    connect_body = _request().to_connect_api()
    body = _request().to_api("MyShop")
    assert body == {"service": "MyShop", **connect_body}
    assert next(iter(body)) == "service"


@pytest.mark.parametrize(
    ("call", "field"),
    [
        (lambda: ConnectFee.create(EUR), "Connect fee amount"),
        (lambda: ConnectFee.create().with_allocation("item-1", EUR, Money.pln(1)), "Allocated amount"),
        (lambda: ConnectFee.create().with_allocation("item-1", Money.pln(1), EUR), "Allocated fee"),
        (lambda: ConnectRefundRequest.create("tx", EUR), "Refund amount"),
        (lambda: ConnectRefundRequest.create("tx").with_item_refund("item-1", EUR), "Item refund amount"),
    ],
)
def test_foreign_currency_is_rejected(call: Callable[[], object], field: str) -> None:
    with pytest.raises(DPayValueError, match=f"^{field} must be in PLN"):
        call()


def test_refund_request() -> None:
    assert ConnectRefundRequest.create("tx").to_api() == {"transaction_id": "tx"}
    request = (
        ConnectRefundRequest.create("tx", Money.pln(2550))
        .with_reason("Zwrot towaru")
        .with_item_refund("item-1", Money.pln(2550))
    )
    assert request.to_api() == {
        "transaction_id": "tx",
        "value": "25.50",
        "reason": "Zwrot towaru",
        "item_refunds": [{"item_ref": "item-1", "amount_minor": 2550}],
    }


def test_document_upload_encodes_the_contents() -> None:
    document = DocumentUpload.create(DocumentUpload.TYPE_KRS, "company", "krs.pdf", b"%PDF\x00")
    assert document.to_api() == {
        "document_type": "krs",
        "subject": "company",
        "filename": "krs.pdf",
        "content_base64": "JVBERgA=",
    }
    assert DocumentUpload.regulated(7, "licence.pdf", b"%PDF").to_api() == {
        "document_id": 7,
        "filename": "licence.pdf",
        "content_base64": "JVBERg==",
    }


_REFUND = ConnectRefundRequest.create("tx")
REJECTED: dict[str, tuple[Callable[[ConnectClient], object], str]] = {
    "ref with a line feed": (lambda c: c.merchants.get("seller-1\n"), "^ref must be non-empty"),
    "unicode ref": (lambda c: c.merchants.get("seller-\u0661"), "^ref must be non-empty"),
    "dots in the path": (lambda c: c.onboarding.get(".."), "^ref must be non-empty"),
    "ref of another type": (lambda c: c.merchants.get(1), "^ref must be non-empty"),  # type: ignore[arg-type]
    "On-Behalf-Of": (lambda c: c.refunds.preview("a\r\nX: 1", _REFUND), "^ref must be non-empty"),
    "uuid": (lambda c: c.onboarding.remove_beneficiary("a", "x/y"), "^uuid must be non-empty"),
    "bool id": (lambda c: c.merchants.settlement("a", True), "^id must be a positive integer"),
    "id of another type": (
        lambda c: c.invitations.cancel("a", "7"),  # type: ignore[arg-type]
        "^id must be a positive integer",
    ),
    "registration key": (lambda c: c.payments.register("a", _request(), "x\ny"), "1-190 printable"),
    "refund key with a line feed": (lambda c: c.refunds.create("a", _REFUND, "key\n"), "1-100 characters"),
    "payout key": (lambda c: c.payouts.create("a", "k\u0661"), "1-100 characters"),
}


@pytest.mark.parametrize(("call", "message"), REJECTED.values(), ids=REJECTED.keys())
def test_invalid_arguments_send_nothing(call: Callable[[ConnectClient], object], message: str) -> None:
    http = MockHttpClient()
    with pytest.raises(DPayValueError, match=message):
        call(ConnectClient(api_key=KEY, http_client=http))
    assert http.requests == []


def test_typed_data_are_sent_as_given() -> None:
    http = MockHttpClient()
    client = ConnectClient(api_key=KEY, http_client=http)
    company: CompanyData = {"has_nip": True, "nip": "5252825300", "apartment_number": None}
    http.queue_json(200, {})
    client.onboarding.update_company("seller-1", company)
    assert http.last_request_body == company

    http.queue_json(200, {"beneficiary_uuid": "b-1"})
    client.onboarding.add_beneficiary("seller-1", {"first_name": "Beata", "bo_ownership_percent": 40.5})
    assert http.last_request_body == {"first_name": "Beata", "bo_ownership_percent": 40.5}


def test_given_data_is_not_changed() -> None:
    http = MockHttpClient()
    http.queue_json(201, {})
    data: Any = {"partner_external_ref": "a", "channel": None}
    ConnectClient(api_key=KEY, http_client=http).onboarding.create(data)
    assert data == {"partner_external_ref": "a", "channel": None}
    assert http.last_request_body == data


@pytest.mark.parametrize("event", WebhookEventType.PARTNER)
def test_partner_events_are_refused_where_the_api_does_not_offer_them(event: str) -> None:
    http = MockHttpClient()
    merchant = DPayClient(service="MyShop", secret_hash="secret123", http_client=http)
    with pytest.raises(DPayValueError):
        WebhookTarget("https://shop.example/hook", [event])
    with pytest.raises(DPayValueError):
        merchant.events.list(types=[event])
    assert http.requests == []
