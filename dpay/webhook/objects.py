"""Typed ``data.object`` models of webhook events. Amounts in minor units, times in UTC (ISO 8601)."""

from __future__ import annotations

from typing import Any

from dpay._internal.fields import currency as _currency
from dpay._internal.fields import dict_or_none as _dict_or_none
from dpay._internal.fields import int_or_none as _int_or_none
from dpay._internal.fields import money as _money
from dpay._internal.fields import string as _string
from dpay.money import Money
from dpay.webhook.failure import Failure


def _failure(data: dict[str, Any]) -> Failure | None:
    failure = _dict_or_none(data, "failure")
    return None if failure is None else Failure.from_api(failure)


class PaymentObject:
    """The ``payment`` object of payment.* events. Amounts in minor units of ``currency``."""

    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_SUCCEEDED = "succeeded"
    STATUS_CAPTURED = "captured"
    STATUS_FAILED = "failed"
    STATUS_REVERSED = "reversed"
    STATUS_CHARGED_BACK = "charged_back"

    SEQUENCE_FIRST = "first"
    SEQUENCE_SUBSEQUENT = "subsequent"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> PaymentObject:
        return cls(data)

    @property
    def id(self) -> str:
        """Payment ID - the transactionId of the registration."""
        return _string(self.raw, "id") or ""

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def currency(self) -> str:
        return _currency(self.raw)

    @property
    def amount(self) -> Money:
        return _money(self.raw, "amount", self.currency)

    @property
    def amount_refunded(self) -> Money:
        return _money(self.raw, "amount_refunded", self.currency)

    @property
    def amount_captured(self) -> Money:
        """Total captured from a card pre-authorisation."""
        return _money(self.raw, "amount_captured", self.currency)

    @property
    def description(self) -> str | None:
        return _string(self.raw, "description")

    @property
    def created(self) -> str | None:
        return _string(self.raw, "created")

    @property
    def paid_at(self) -> str | None:
        """``None`` until the payment is paid."""
        return _string(self.raw, "paid_at")

    @property
    def payment_method(self) -> dict[str, Any] | None:
        """``{type, <type>: {details}}``, e.g. ``{"type": "blik", "blik": {"flow": "code"}}``.

        ``None`` while unknown.
        """
        return _dict_or_none(self.raw, "payment_method")

    @property
    def payment_method_type(self) -> str | None:
        """blik, card, bank_transfer, twisto, multibanco, blik_pay_later, mb_way, paypal, paypo or paysafecard
        (``payment_method.type``)."""
        return _string(self.payment_method or {}, "type")

    @property
    def failure(self) -> Failure | None:
        """Decline reason in payment.failed."""
        return _failure(self.raw)

    @property
    def is_recurring(self) -> bool:
        return _dict_or_none(self.raw, "recurring") is not None

    @property
    def recurring_alias(self) -> str | None:
        """Alias of the recurring payment (BLIK or card) this payment belongs to."""
        return _string(_dict_or_none(self.raw, "recurring") or {}, "alias")

    @property
    def recurring_registration(self) -> str | None:
        """ID of the payment that registered the recurring payment."""
        return _string(_dict_or_none(self.raw, "recurring") or {}, "registration")

    @property
    def recurring_sequence(self) -> str | None:
        """``first`` (the registration payment) or ``subsequent`` (a charge)."""
        return _string(_dict_or_none(self.raw, "recurring") or {}, "sequence")

    @property
    def merchant_reference(self) -> str | None:
        """Your ``reference`` from the registration."""
        return _string(_dict_or_none(self.raw, "references") or {}, "merchant")

    @property
    def provider_reference(self) -> str | None:
        """Transaction ID at the provider (BLIK, card processor), if available."""
        return _string(_dict_or_none(self.raw, "references") or {}, "provider")

    @property
    def custom(self) -> str | None:
        return _string(self.raw, "custom")


class RefundObject:
    """The ``refund`` object of refund.* events."""

    STATUS_SUCCEEDED = "succeeded"
    STATUS_FAILED = "failed"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> RefundObject:
        return cls(data)

    @property
    def id(self) -> str | None:
        """Refund ID (``ZWROT-...``, for a dpay Connect refund the UUID of ``ConnectRefund.id``); ``None`` for
        a refund rejected before it was created."""
        return _string(self.raw, "id")

    @property
    def payment(self) -> str | None:
        """ID of the refunded payment."""
        return _string(self.raw, "payment")

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def currency(self) -> str:
        return _currency(self.raw)

    @property
    def amount(self) -> Money:
        return _money(self.raw, "amount", self.currency)

    @property
    def created(self) -> str | None:
        return _string(self.raw, "created")

    @property
    def succeeded_at(self) -> str | None:
        return _string(self.raw, "succeeded_at")

    @property
    def failure(self) -> Failure | None:
        """Rejection reason in refund.failed, e.g. ``refund_window_expired``."""
        return _failure(self.raw)


class RecurringPaymentObject:
    """The ``recurring_payment`` object of recurring_payment.* events.

    Identified by the registration payment.
    """

    STATUS_PENDING = "pending"
    STATUS_ACTIVE = "active"
    STATUS_CANCELED = "canceled"
    STATUS_EXPIRED = "expired"
    STATUS_DECLINED = "declined"

    CANCELED_BY_MERCHANT = "merchant"
    CANCELED_BY_CUSTOMER = "customer"
    CANCELED_BY_DPAY = "dpay"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> RecurringPaymentObject:
        return cls(data)

    def _terms(self) -> dict[str, Any]:
        return _dict_or_none(self.raw, "terms") or {}

    @property
    def id(self) -> str:
        """ID of the registration payment."""
        return _string(self.raw, "id") or ""

    @property
    def alias(self) -> str | None:
        """The alias you charge the recurring payment with."""
        return _string(self.raw, "alias")

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def canceled_by(self) -> str | None:
        """merchant, customer or dpay when canceled; ``None`` in other states."""
        return _string(self.raw, "canceled_by")

    @property
    def payment_method(self) -> dict[str, Any] | None:
        return _dict_or_none(self.raw, "payment_method")

    @property
    def payment_method_type(self) -> str | None:
        return _string(self.payment_method or {}, "type")

    @property
    def model(self) -> str | None:
        """Recurring model: A, M or O (BLIK)."""
        return _string(self._terms(), "model")

    @property
    def frequency(self) -> str | None:
        """e.g. ``1M``."""
        return _string(self._terms(), "frequency")

    @property
    def limit_amount(self) -> int | None:
        """Single charge limit in minor units."""
        return _int_or_none(self._terms(), "limit_amount")

    @property
    def total_limit_amount(self) -> int | None:
        """Total limit in minor units."""
        return _int_or_none(self._terms(), "total_limit_amount")

    @property
    def starts_on(self) -> str | None:
        """YYYY-MM-DD."""
        return _string(self._terms(), "starts_on")

    @property
    def expires_on(self) -> str | None:
        """YYYY-MM-DD."""
        return _string(self._terms(), "expires_on")

    @property
    def created(self) -> str | None:
        return _string(self.raw, "created")


class PayoutObject:
    """The ``payout`` object of payout.* events (account events, without a service)."""

    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_FAILED = "failed"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> PayoutObject:
        return cls(data)

    @property
    def id(self) -> str:
        """Payout ID - the ``withdraw_id`` of ``payouts.details()``."""
        return _string(self.raw, "id") or ""

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def currency(self) -> str:
        return _currency(self.raw)

    @property
    def amount(self) -> Money:
        """Net payout amount."""
        return _money(self.raw, "amount", self.currency)

    @property
    def fee(self) -> Money:
        return _money(self.raw, "fee", self.currency)

    @property
    def bank_account_last4(self) -> str | None:
        """Last 4 digits of the destination account."""
        return _string(_dict_or_none(self.raw, "bank_account") or {}, "last4")

    @property
    def created(self) -> str | None:
        return _string(self.raw, "created")

    @property
    def paid_at(self) -> str | None:
        return _string(self.raw, "paid_at")

    @property
    def failure(self) -> Failure | None:
        """In payout.failed: ``payout_failed``, ``provider_code`` tells what happened to the funds."""
        return _failure(self.raw)


class MerchantObject:
    """The ``merchant`` object of merchant.updated events (dpay Connect partner)."""

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> MerchantObject:
        return cls(data)

    @property
    def id(self) -> str:
        """The partner's reference of the seller, equal to ``WebhookEvent.merchant_ref``."""
        return _string(self.raw, "id") or ""

    @property
    def status(self) -> str | None:
        """Onboarding status (``dpay.connect.OnboardingStatus``); the list is open."""
        return _string(self.raw, "status")

    @property
    def channel(self) -> str | None:
        """Channel key."""
        return _string(self.raw, "channel")


class ReverificationObject:
    """The ``reverification`` object of reverification.submitted events (dpay Connect partner)."""

    STATUS_SUBMITTED = "submitted"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> ReverificationObject:
        return cls(data)

    @property
    def id(self) -> str:
        return _string(self.raw, "id") or ""

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")


class AuthorizationObject:
    """The ``authorization`` object of authorization.revoked events (dpay Connect partner): the seller
    withdrew all consents. It has no ID."""

    STATUS_REVOKED = "revoked"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> AuthorizationObject:
        return cls(data)

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def revoked_at(self) -> str | None:
        return _string(self.raw, "revoked_at")


class ConnectSellerAgreementObject:
    """The ``connect_seller_agreement`` object of connect.seller_agreement.accepted events (dpay Connect
    partner)."""

    STATUS_ACCEPTED = "accepted"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> ConnectSellerAgreementObject:
        return cls(data)

    @property
    def id(self) -> str:
        return _string(self.raw, "id") or ""

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def channel(self) -> str | None:
        """Channel key; may be an empty string."""
        return _string(self.raw, "channel")

    @property
    def accepted_at(self) -> str | None:
        return _string(self.raw, "accepted_at")


class InvitationObject:
    """The ``invitation`` object of invitation.* events (dpay Connect partner).

    Decide by the event type: invitation.signed usually carries the status ``completed``.
    """

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> InvitationObject:
        return cls(data)

    @property
    def id(self) -> str | None:
        """Your ``external_ref`` of the invitation (not its numeric ID); ``None`` when it was created without
        one."""
        return _string(self.raw, "id")

    @property
    def role(self) -> str | None:
        """``representative`` or ``beneficial_owner``."""
        return _string(self.raw, "role")

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")


class PartnerPayoutObject:
    """The ``partner_payout`` object of partner_payout.* events: a payout of the partner itself, without
    ``merchant_ref``."""

    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_DECLINED = "declined"

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> PartnerPayoutObject:
        return cls(data)

    @property
    def id(self) -> str:
        return _string(self.raw, "id") or ""

    @property
    def status(self) -> str | None:
        return _string(self.raw, "status")

    @property
    def currency(self) -> str:
        return _currency(self.raw)

    @property
    def amount(self) -> Money:
        return _money(self.raw, "amount", self.currency)

    @property
    def paid_at(self) -> str | None:
        return _string(self.raw, "paid_at")
