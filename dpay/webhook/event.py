from __future__ import annotations

from typing import Any

from dpay.webhook.objects import (
    AuthorizationObject,
    ConnectSellerAgreementObject,
    InvitationObject,
    MerchantObject,
    PartnerPayoutObject,
    PaymentObject,
    PayoutObject,
    RecurringPaymentObject,
    RefundObject,
    ReverificationObject,
)


def _string(raw: dict[str, Any], key: str) -> str | None:
    value = raw.get(key)
    return value if isinstance(value, str) else None


class WebhookEvent:
    """Webhook event envelope: ``{id, type, api_version, created, livemode, service, [merchant_ref], data}``.

    ``data.object`` is available as a dict (``object``) and as a typed model of its kind: ``payment``,
    ``refund``, ``recurring_payment``, ``payout`` - amounts in minor units. Events sent only to a dpay Connect
    partner have ``merchant``, ``reverification``, ``authorization``, ``connect_seller_agreement``,
    ``invitation`` and ``partner_payout``.
    """

    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> WebhookEvent:
        return cls(data)

    @property
    def id(self) -> str:
        return _string(self.raw, "id") or ""

    @property
    def type(self) -> str:
        return _string(self.raw, "type") or ""

    @property
    def api_version(self) -> str | None:
        return _string(self.raw, "api_version")

    @property
    def created(self) -> str | None:
        """Event time in UTC (``YYYY-MM-DDTHH:MM:SSZ``) - not the delivery time, useless against replays."""
        return _string(self.raw, "created")

    @property
    def is_livemode(self) -> bool:
        return self.raw.get("livemode") is not False

    @property
    def service(self) -> str | None:
        """Service name, ``None`` for account events (payouts), partner events and test events."""
        return _string(self.raw, "service")

    @property
    def merchant_ref(self) -> str | None:
        """Reference of the seller (the ``ref`` of the Connect client), present only in events sent to a dpay
        Connect partner; ``None`` for the partner's own payouts and test events."""
        return _string(self.raw, "merchant_ref")

    @property
    def object(self) -> dict[str, Any]:
        data = self.raw.get("data")
        item = data.get("object") if isinstance(data, dict) else None
        return item if isinstance(item, dict) else {}

    @property
    def object_type(self) -> str | None:
        """``payment``, ``refund``, ``recurring_payment``, ``payout``, ``webhook_endpoint``, and for a dpay
        Connect partner also ``merchant``, ``reverification``, ``authorization``,
        ``connect_seller_agreement``, ``invitation``, ``partner_payout``."""
        return _string(self.object, "object")

    @property
    def payment(self) -> PaymentObject | None:
        """The ``payment`` object of payment.* events; ``None`` for other objects."""
        return PaymentObject.from_api(self.object) if self.object_type == "payment" else None

    @property
    def refund(self) -> RefundObject | None:
        """The ``refund`` object of refund.* events; ``None`` for other objects."""
        return RefundObject.from_api(self.object) if self.object_type == "refund" else None

    @property
    def recurring_payment(self) -> RecurringPaymentObject | None:
        """The ``recurring_payment`` object of recurring_payment.* events; ``None`` for other objects."""
        return (
            RecurringPaymentObject.from_api(self.object) if self.object_type == "recurring_payment" else None
        )

    @property
    def payout(self) -> PayoutObject | None:
        """The ``payout`` object of payout.* events; ``None`` for other objects."""
        return PayoutObject.from_api(self.object) if self.object_type == "payout" else None

    @property
    def merchant(self) -> MerchantObject | None:
        """The ``merchant`` object of merchant.updated events; ``None`` for other objects."""
        return MerchantObject.from_api(self.object) if self.object_type == "merchant" else None

    @property
    def reverification(self) -> ReverificationObject | None:
        """The ``reverification`` object of reverification.submitted events; ``None`` for other objects."""
        return ReverificationObject.from_api(self.object) if self.object_type == "reverification" else None

    @property
    def authorization(self) -> AuthorizationObject | None:
        """The ``authorization`` object of authorization.revoked events; ``None`` for other objects."""
        return AuthorizationObject.from_api(self.object) if self.object_type == "authorization" else None

    @property
    def connect_seller_agreement(self) -> ConnectSellerAgreementObject | None:
        """The ``connect_seller_agreement`` object of connect.seller_agreement.accepted events; ``None`` for
        other objects."""
        return (
            ConnectSellerAgreementObject.from_api(self.object)
            if self.object_type == "connect_seller_agreement"
            else None
        )

    @property
    def invitation(self) -> InvitationObject | None:
        """The ``invitation`` object of invitation.* events; ``None`` for other objects."""
        return InvitationObject.from_api(self.object) if self.object_type == "invitation" else None

    @property
    def partner_payout(self) -> PartnerPayoutObject | None:
        """The ``partner_payout`` object of partner_payout.* events; ``None`` for other objects."""
        return PartnerPayoutObject.from_api(self.object) if self.object_type == "partner_payout" else None


class EventPage:
    """One page of the Events API, newest events first.

    The API re-encodes the envelopes - do not verify webhook signatures on them.
    """

    def __init__(self, data: list[WebhookEvent], has_more: bool, next_starting_after: str | None) -> None:
        self.data = data
        self.has_more = has_more
        self.next_starting_after = next_starting_after

    @classmethod
    def from_api(cls, response: dict[str, Any]) -> EventPage:
        items = response.get("data")
        if isinstance(items, dict):
            items = list(items.values())
        if not isinstance(items, list):
            items = []
        events = [WebhookEvent.from_api(item) for item in items if isinstance(item, dict)]
        next_starting_after = response.get("next_starting_after")
        return cls(
            events,
            response.get("has_more", False) is True,
            next_starting_after if isinstance(next_starting_after, str) else None,
        )
