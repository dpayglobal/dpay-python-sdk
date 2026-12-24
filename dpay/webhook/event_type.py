from __future__ import annotations

from collections.abc import Iterable
from typing import Literal

from dpay.exceptions import DPayValueError

WebhookEventTypeValue = Literal[
    "payment.succeeded",
    "payment.failed",
    "payment.captured",
    "refund.succeeded",
    "refund.failed",
    "recurring_payment.activated",
    "recurring_payment.canceled",
    "recurring_payment.expired",
    "recurring_payment.declined",
    "payout.paid",
    "payout.failed",
    "merchant.updated",
    "reverification.submitted",
    "invitation.identity_verified",
    "invitation.completed",
    "invitation.signed",
    "authorization.revoked",
    "connect.seller_agreement.accepted",
    "partner_payout.paid",
    "partner_payout.declined",
    "webhook.test",
]


class WebhookEventType:
    PAYMENT_SUCCEEDED = "payment.succeeded"
    PAYMENT_FAILED = "payment.failed"
    PAYMENT_CAPTURED = "payment.captured"
    REFUND_SUCCEEDED = "refund.succeeded"
    REFUND_FAILED = "refund.failed"
    RECURRING_PAYMENT_ACTIVATED = "recurring_payment.activated"
    RECURRING_PAYMENT_CANCELED = "recurring_payment.canceled"
    RECURRING_PAYMENT_EXPIRED = "recurring_payment.expired"
    RECURRING_PAYMENT_DECLINED = "recurring_payment.declined"
    PAYOUT_PAID = "payout.paid"
    PAYOUT_FAILED = "payout.failed"
    MERCHANT_UPDATED = "merchant.updated"
    REVERIFICATION_SUBMITTED = "reverification.submitted"
    INVITATION_IDENTITY_VERIFIED = "invitation.identity_verified"
    INVITATION_COMPLETED = "invitation.completed"
    INVITATION_SIGNED = "invitation.signed"
    AUTHORIZATION_REVOKED = "authorization.revoked"
    CONNECT_SELLER_AGREEMENT_ACCEPTED = "connect.seller_agreement.accepted"
    PARTNER_PAYOUT_PAID = "partner_payout.paid"
    PARTNER_PAYOUT_DECLINED = "partner_payout.declined"
    WEBHOOK_TEST = "webhook.test"

    # Events a merchant endpoint can subscribe to and the Events API can filter on.
    MERCHANT = (
        PAYMENT_SUCCEEDED,
        PAYMENT_FAILED,
        PAYMENT_CAPTURED,
        REFUND_SUCCEEDED,
        REFUND_FAILED,
        RECURRING_PAYMENT_ACTIVATED,
        RECURRING_PAYMENT_CANCELED,
        RECURRING_PAYMENT_EXPIRED,
        RECURRING_PAYMENT_DECLINED,
        PAYOUT_PAID,
        PAYOUT_FAILED,
    )

    # Events sent only to the endpoints of a dpay Connect partner (which can also subscribe to every MERCHANT
    # event). They are not available in the Events API or in the ``webhook`` object of a request.
    PARTNER = (
        MERCHANT_UPDATED,
        REVERIFICATION_SUBMITTED,
        INVITATION_IDENTITY_VERIFIED,
        INVITATION_COMPLETED,
        INVITATION_SIGNED,
        AUTHORIZATION_REVOKED,
        CONNECT_SELLER_AGREEMENT_ACCEPTED,
        PARTNER_PAYOUT_PAID,
        PARTNER_PAYOUT_DECLINED,
    )

    # Events allowed in the ``webhook`` object of a payment registration.
    PAYMENT_REGISTRATION = (
        PAYMENT_SUCCEEDED,
        PAYMENT_FAILED,
        PAYMENT_CAPTURED,
        REFUND_SUCCEEDED,
        REFUND_FAILED,
        RECURRING_PAYMENT_ACTIVATED,
        RECURRING_PAYMENT_CANCELED,
        RECURRING_PAYMENT_EXPIRED,
        RECURRING_PAYMENT_DECLINED,
    )

    # Events allowed in the ``webhook`` object of a refund.
    REFUND = (REFUND_SUCCEEDED, REFUND_FAILED)

    # Events allowed in the ``webhook`` object of a card capture.
    CAPTURE = (PAYMENT_CAPTURED,)

    def __init__(self) -> None:
        raise DPayValueError("WebhookEventType is not instantiable")

    @staticmethod
    def assert_allowed(events: Iterable[str], allowed: Iterable[str], context: str) -> None:
        permitted = tuple(allowed)
        for event in events:
            if event not in permitted:
                raise DPayValueError(f'Event "{event}" is not allowed in the webhook object of {context}')
