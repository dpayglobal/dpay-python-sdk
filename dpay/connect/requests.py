from __future__ import annotations

import base64
from typing import Any

from dpay.connect.validation import pln
from dpay.money import Money


class ConnectFee:
    """Partner fee of one on-behalf payment - ``RegisterPaymentRequest.with_connect_fee()``. Amounts in
    PLN."""

    def __init__(self, amount: Money | None = None) -> None:
        """``amount`` - gross fee charged to the seller instead of the agreed rate; ``None`` keeps the agreed
        rate."""
        self.amount = None if amount is None else pln(amount, "Connect fee amount")
        self._allocation: list[dict[str, Any]] = []

    @classmethod
    def create(cls, amount: Money | None = None) -> ConnectFee:
        return cls(amount)

    def with_allocation(self, item_ref: str, paid_amount: Money, fee_gross: Money) -> ConnectFee:
        """Splits the payment and the fee between items of the order.

        Needed when your terms refund the fee per item; the paid amounts must add up to the payment and the
        fees to the gross fee. ``item_ref`` - your reference of the item, unique in the payment.
        """
        self._allocation.append(
            {
                "item_ref": item_ref,
                "paid_amount_minor": pln(paid_amount, "Allocated amount").minor,
                "fee_gross_minor": pln(fee_gross, "Allocated fee").minor,
            }
        )
        return self

    def to_api(self) -> dict[str, Any]:
        """Empty when neither the amount nor the allocation is set."""
        data: dict[str, Any] = {}
        if self.amount is not None:
            data["fee_amount_minor"] = self.amount.minor
        if self._allocation:
            data["fee_allocation"] = [dict(item) for item in self._allocation]
        return data


class ConnectRefundRequest:
    """Refund of an on-behalf payment, for ``refunds.create()`` and ``refunds.preview()``."""

    def __init__(self, transaction_id: str, amount: Money | None = None) -> None:
        """``transaction_id`` - ``RegisteredPayment.transaction_id``; ``amount`` in PLN, ``None`` refunds
        everything not refunded yet."""
        self.transaction_id = transaction_id
        self.amount = None if amount is None else pln(amount, "Refund amount")
        self.reason: str | None = None
        self._item_refunds: list[dict[str, Any]] = []

    @classmethod
    def create(cls, transaction_id: str, amount: Money | None = None) -> ConnectRefundRequest:
        return cls(transaction_id, amount)

    def with_reason(self, reason: str) -> ConnectRefundRequest:
        self.reason = reason
        return self

    def with_item_refund(self, item_ref: str, amount: Money) -> ConnectRefundRequest:
        """Part of the refund that belongs to one item.

        Only for payments registered with a fee allocation (``ConnectFee.with_allocation()``); the items must
        add up to the refund.
        """
        self._item_refunds.append(
            {"item_ref": item_ref, "amount_minor": pln(amount, "Item refund amount").minor}
        )
        return self

    def to_api(self) -> dict[str, Any]:
        body: dict[str, Any] = {"transaction_id": self.transaction_id}
        if self.amount is not None:
            body["value"] = self.amount.to_decimal()
        if self.reason is not None:
            body["reason"] = self.reason
        if self._item_refunds:
            body["item_refunds"] = [dict(item) for item in self._item_refunds]
        return body


class DocumentUpload:
    """Document for ``onboarding.upload_document()``: PDF, PNG, JPG or TIFF, up to 5 MB."""

    TYPE_POWER_OF_ATTORNEY = "power_of_attorney"
    TYPE_ID_CARD = "id_card"
    TYPE_PASSPORT = "passport"
    TYPE_BENEFICIAL_OWNER_DOC = "beneficial_owner_doc"
    TYPE_KRS = "krs"
    TYPE_CEIDG = "ceidg"
    TYPE_OTHER = "other"

    def __init__(self, classification: dict[str, Any], filename: str, contents: bytes) -> None:
        self._classification = classification
        self.filename = filename
        self.contents = contents

    @classmethod
    def create(cls, document_type: str, subject: str, filename: str, contents: bytes) -> DocumentUpload:
        """``document_type`` - one of the ``TYPE_*`` constants; ``subject`` - whom or what the document
        concerns, up to 64 characters; ``filename`` with the extension, which decides the file type;
        ``contents`` - raw bytes of the file (not base64)."""
        return cls({"document_type": document_type, "subject": subject}, filename, contents)

    @classmethod
    def regulated(cls, document_id: int, filename: str, contents: bytes) -> DocumentUpload:
        """A document required for a regulated activity. ``document_id`` - ID of the required document,
        received from dpay (not ``UploadedDocument.document_id``)."""
        return cls({"document_id": document_id}, filename, contents)

    def to_api(self) -> dict[str, Any]:
        return {
            **self._classification,
            "filename": self.filename,
            "content_base64": base64.b64encode(self.contents).decode("ascii"),
        }
