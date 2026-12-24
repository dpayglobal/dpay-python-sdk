from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import quote, urlencode

from dpay._internal import base_urls, fields
from dpay._internal.error_mapper import map_error
from dpay._internal.operation import Operation, decode_dict_or_fail
from dpay.connect import models, validation
from dpay.connect.requests import ConnectRefundRequest, DocumentUpload
from dpay.currency import Currency
from dpay.exceptions import ApiServerError, PaymentRejectedError
from dpay.http.models import ApiResponse
from dpay.payment.models import RegisteredPayment
from dpay.payment.register_request import RegisterPaymentRequest

_PARTNER_API = "/api/partner/v1"


def _partner(
    method: str,
    path: str,
    model: Callable[[dict[str, Any]], Any],
    *,
    query: Mapping[str, str | int | None] | None = None,
    body: Mapping[str, Any] | None = None,
) -> Operation:
    """Partner API request. Query parameters that are ``None`` are left out, an empty body is ``{}``."""
    encoded = urlencode({k: v for k, v in (query or {}).items() if v is not None}, quote_via=quote, safe="")
    return Operation(
        method,
        base_urls.PANEL,
        _PARTNER_API + path + (f"?{encoded}" if encoded else ""),
        lambda response: model(decode_dict_or_fail(response)),
        None if body is None else dict(body),
    )


def _onboarding(ref: str, suffix: str = "") -> str:
    return f"/onboarding/{validation.segment(ref, 'ref')}{suffix}"


def _merchant(ref: str, suffix: str = "") -> str:
    return f"/merchants/{validation.segment(ref, 'ref')}{suffix}"


def _page(
    path: str, model: Callable[[dict[str, Any]], Any], per_page: int | None, cursor: str | None
) -> Operation:
    return _partner(
        "GET",
        path,
        lambda data: models.CursorPage.from_api(data, model),
        query={"per_page": per_page, "cursor": cursor},
    )


def consents(channel: str | None) -> Operation:
    return _partner("GET", "/consents", models.ConsentList.from_api, query={"channel": channel})


def create_onboarding(data: Mapping[str, Any]) -> Operation:
    validation.new_ref(data)
    return _partner("POST", "/onboarding", models.Onboarding.from_api, body=data)


def get_onboarding(ref: str) -> Operation:
    return _partner("GET", _onboarding(ref), models.OnboardingDetails.from_api)


def list_onboardings(per_page: int | None, cursor: str | None) -> Operation:
    return _page("/onboarding", models.Onboarding.from_api, per_page, cursor)


def finalize_onboarding(ref: str) -> Operation:
    path = _onboarding(ref, "/finalize")
    return _partner("POST", path, models.OnboardingFinalization.from_api, body={})


def update_segment(ref: str, name: str, data: Mapping[str, Any]) -> Operation:
    return _partner("PATCH", _onboarding(ref, f"/{name}"), models.Onboarding.from_api, body=data)


def update_representation(ref: str, is_representative: bool) -> Operation:
    return _partner(
        "PATCH",
        _onboarding(ref, "/representation"),
        models.OnboardingRepresentation.from_api,
        body={"is_representative": is_representative},
    )


def upload_document(ref: str, document: DocumentUpload) -> Operation:
    path = _onboarding(ref, "/documents")
    return _partner("POST", path, models.UploadedDocument.from_api, body=document.to_api())


def add_beneficiary(ref: str, data: Mapping[str, Any]) -> Operation:
    return _partner("POST", _onboarding(ref, "/beneficiaries"), models.AddedBeneficiary.from_api, body=data)


def remove_beneficiary(ref: str, uuid: str) -> Operation:
    path = _onboarding(ref, f"/beneficiaries/{validation.segment(uuid, 'uuid')}")
    return _partner("DELETE", path, models.Onboarding.from_api)


def create_invitation(ref: str, data: Mapping[str, Any]) -> Operation:
    return _partner("POST", _onboarding(ref, "/invitations"), models.Invitation.from_api, body=data)


def list_invitations(ref: str) -> Operation:
    return _partner(
        "GET",
        _onboarding(ref, "/invitations"),
        lambda data: [models.Invitation.from_api(item) for item in fields.objects(data, "invitations")],
    )


def resend_invitation(ref: str, invitation_id: int) -> Operation:
    path = _onboarding(ref, f"/invitations/{validation.positive_id(invitation_id, 'id')}/resend")
    return _partner("POST", path, models.Invitation.from_api, body={})


def cancel_invitation(ref: str, invitation_id: int) -> Operation:
    path = _onboarding(ref, f"/invitations/{validation.positive_id(invitation_id, 'id')}")
    return _partner("DELETE", path, models.Invitation.from_api)


def activation_banks(ref: str, purpose: str | None) -> Operation:
    return _partner(
        "GET",
        _onboarding(ref, "/activation/banks"),
        lambda data: [models.ActivationBank.from_api(item) for item in fields.objects(data, "data")],
        query={"purpose": purpose},
    )


def start_activation(ref: str, data: Mapping[str, Any]) -> Operation:
    return _partner("POST", _onboarding(ref, "/activation"), models.ActivationPayment.from_api, body=data)


def activation_status(ref: str, promo: str | None) -> Operation:
    path = _onboarding(ref, "/activation")
    return _partner("GET", path, models.ActivationStatus.from_api, query={"promo": promo})


def verify_owner(ref: str, data: Mapping[str, Any] | None) -> Operation:
    path = _onboarding(ref, "/activation/verify-owner")
    return _partner("POST", path, models.OwnerVerification.from_api, body=data or {})


def list_merchants(per_page: int | None, cursor: str | None) -> Operation:
    return _page("/merchants", models.Merchant.from_api, per_page, cursor)


def get_merchant(ref: str) -> Operation:
    return _partner("GET", _merchant(ref), models.MerchantDetails.from_api)


def list_transactions(ref: str, per_page: int | None, cursor: str | None) -> Operation:
    return _page(_merchant(ref, "/transactions"), models.MerchantTransaction.from_api, per_page, cursor)


def list_settlements(ref: str, per_page: int | None, cursor: str | None) -> Operation:
    return _page(_merchant(ref, "/settlements"), models.Settlement.from_api, per_page, cursor)


def get_settlement(ref: str, settlement_id: int, page: int | None, per_page: int | None) -> Operation:
    return _partner(
        "GET",
        _merchant(ref, f"/settlements/{validation.positive_id(settlement_id, 'id')}"),
        models.SettlementDetails.from_api,
        query={"page": page, "per_page": per_page},
    )


def account_frame(ref: str) -> Operation:
    return _partner("GET", _merchant(ref, "/account-frame"), models.AccountFrame.from_api)


def register_payment(ref: str, request: RegisterPaymentRequest, idempotency_key: str) -> Operation:
    headers = {
        "On-Behalf-Of": validation.segment(ref, "ref"),
        "Idempotency-Key": validation.registration_key(idempotency_key),
    }
    return Operation(
        "POST",
        base_urls.API_PAYMENTS,
        "/api/v1_0/payments/register",
        _parse_payment,
        request.to_connect_api(),
        headers=headers,
    )


def _parse_payment(response: ApiResponse) -> RegisteredPayment:
    data = decode_dict_or_fail(response)
    replay = (response.get_header("Idempotent-Replay") or "").lower() == "true"
    if data.get("error", False) is True or data.get("status", True) is False:
        raise PaymentRejectedError.from_api(data, replay)
    return RegisteredPayment.from_api(data, Currency.PLN, replay)


def create_refund(ref: str, request: ConnectRefundRequest, idempotency_key: str) -> Operation:
    headers = {
        "On-Behalf-Of": validation.segment(ref, "ref"),
        "Idempotency-Key": validation.operation_key(idempotency_key),
    }
    return Operation(
        "POST",
        base_urls.PANEL,
        "/api/v1/pbl/refund",
        _parse_refund,
        request.to_api(),
        raise_for_status=False,
        headers=headers,
    )


def _parse_refund(response: ApiResponse) -> models.ConnectRefund:
    data = _object(response)
    # The outcome of a refund, also a failed one (409), has an object under ``refund``; an error has ``false``
    if isinstance(data.get("refund"), dict) and (response.status < 300 or response.status == 409):
        return models.ConnectRefund.from_api(data)
    if response.status >= 400:
        raise map_error(response)
    raise _unexpected("Unexpected refund response", response)


def preview_refund(ref: str, request: ConnectRefundRequest) -> Operation:
    return Operation(
        "POST",
        base_urls.PANEL,
        "/api/v1/pbl/check-refund-availability",
        _parse_preview,
        request.to_api(),
        headers={"On-Behalf-Of": validation.segment(ref, "ref")},
    )


def _parse_preview(response: ApiResponse) -> models.ConnectRefundPreview:
    data = decode_dict_or_fail(response)
    if not isinstance(data.get("preview"), dict):
        raise _unexpected("Unexpected refund preview response", response)
    return models.ConnectRefundPreview.from_api(data)


def create_payout(ref: str, idempotency_key: str) -> Operation:
    return Operation(
        "POST",
        base_urls.PANEL,
        _PARTNER_API + _merchant(ref, "/payouts"),
        _parse_payout,
        {},
        raise_for_status=False,
        headers={"Idempotency-Key": validation.operation_key(idempotency_key)},
    )


def _parse_payout(response: ApiResponse) -> models.ConnectPayoutResult:
    data = _object(response)
    # A failed payout (409) has an object under ``payout``; an error has ``false`` there, or no such key
    failed_payout = response.status == 409 and isinstance(data.get("payout"), dict)
    if response.status >= 400 and not failed_payout:
        raise map_error(response)
    if not isinstance(data.get("status"), str):
        raise _unexpected("Unexpected payout response", response)
    return models.ConnectPayoutResult.from_api(data)


def _object(response: ApiResponse) -> dict[str, Any]:
    data = response.decode_json()
    return data if isinstance(data, dict) else {}


def _unexpected(message: str, response: ApiResponse) -> ApiServerError:
    """The API answered with a body the SDK cannot use - the outcome is not known."""
    return ApiServerError(message, response.status, None, {}, response.body)
