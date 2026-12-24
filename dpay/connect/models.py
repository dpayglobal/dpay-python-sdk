"""Responses of the dpay Connect API. Unknown keys and unknown enum values never fail; ``raw`` is the body as
sent."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

from dpay._internal import fields
from dpay.money import Money
from dpay.payout.models import PageMeta

T = TypeVar("T")
_Model = TypeVar("_Model", bound="ConnectModel")


class ConnectModel:
    def __init__(self, raw: dict[str, Any]) -> None:
        self.raw = raw

    @classmethod
    def from_api(cls: type[_Model], data: dict[str, Any]) -> _Model:
        return cls(data)

    def _string(self, key: str) -> str:
        return fields.string(self.raw, key) or ""

    def _optional(self, key: str) -> str | None:
        return fields.string(self.raw, key)

    def _int(self, key: str) -> int:
        return fields.int_or_none(self.raw, key) or 0

    def _model(self, key: str, model: type[_Model]) -> _Model | None:
        data = fields.dict_or_none(self.raw, key)
        return None if data is None else model(data)

    def _models(self, key: str, model: type[_Model]) -> list[_Model]:
        return [model(item) for item in fields.objects(self.raw, key)]


class CursorPage(Generic[T]):
    """One page of a cursor list (onboardings, merchants, transactions, settlements), newest first."""

    def __init__(self, raw: dict[str, Any], items: list[T]) -> None:
        self.raw = raw
        self.items = items
        cursor = raw.get("next_cursor")
        # Pass it to the next ``list()`` call; ``None`` on the last page.
        self.next_cursor: str | None = cursor if isinstance(cursor, str) and cursor != "" else None

    @classmethod
    def from_api(cls, data: dict[str, Any], model: Callable[[dict[str, Any]], T]) -> CursorPage[T]:
        return cls(data, [model(item) for item in fields.objects(data, "data")])

    @property
    def has_more(self) -> bool:
        return self.next_cursor is not None


class Consent(ConnectModel):
    """One consent text shown to a new seller."""

    @property
    def id(self) -> int:
        """ID to pass in ``consents`` of ``onboarding.create()``. It changes with every new version of the
        text."""
        return self._int("id")

    @property
    def key(self) -> str:
        """Stable name, e.g. ``terms``, ``privacy``."""
        return self._string("key")

    @property
    def version(self) -> str:
        return self._string("version")

    @property
    def is_required(self) -> bool:
        return fields.flag(self.raw, "required")

    @property
    def title(self) -> str:
        return self._string("title")

    @property
    def content_markdown(self) -> str:
        return self._string("content_markdown")


class ConsentList(ConnectModel):
    """Consents for new sellers, required ones first."""

    @property
    def locale(self) -> str | None:
        return self._optional("locale")

    @property
    def audience(self) -> str | None:
        """``business`` or ``creators``."""
        return self._optional("audience")

    @property
    def items(self) -> list[Consent]:
        return self._models("data", Consent)


class NextAction(ConnectModel):
    """What the seller has to do next."""

    TYPE_CONTINUE_ONBOARDING = "continue_onboarding"
    TYPE_SIGN_CONNECT_SELLER_AGREEMENT = "sign_connect_seller_agreement"
    TYPE_AWAIT_CONNECT_ACTIVATION = "await_connect_activation"

    @property
    def type(self) -> str:
        """One of the ``TYPE_*`` constants; the list is open."""
        return self._string("type")

    @property
    def status(self) -> str:
        """Onboarding status, or a status of its own for the other types."""
        return self._string("status")

    @property
    def url(self) -> str | None:
        """Address to open for the seller; a secret link, do not log it. ``None`` when there is nothing to
        open."""
        return self._optional("url")

    @property
    def is_embeddable(self) -> bool:
        """Whether the address may be opened in an iframe on your registered domain."""
        return fields.flag(self.raw, "embeddable")

    @property
    def expires_at(self) -> str | None:
        """ISO 8601, ``None`` when the address does not expire or there is none."""
        return self._optional("expires_at")


class Invitation(ConnectModel):
    """Invitation of a representative or a beneficial owner of a company."""

    ROLE_REPRESENTATIVE = "representative"
    ROLE_BENEFICIAL_OWNER = "beneficial_owner"

    STATUS_PENDING = "pending"
    STATUS_CONTACT_VERIFIED = "contact_verified"
    STATUS_IDENTITY_IN_PROGRESS = "identity_in_progress"
    STATUS_IDENTITY_VERIFIED = "identity_verified"
    STATUS_COMPLETED = "completed"
    STATUS_EXPIRED = "expired"
    STATUS_CANCELLED = "cancelled"

    @property
    def invitation_id(self) -> int:
        return self._int("invitation_id")

    @property
    def role(self) -> str:
        return self._string("role")

    @property
    def external_ref(self) -> str | None:
        return self._optional("external_ref")

    @property
    def hosted_url(self) -> str:
        """Personal link of the invited person. It contains a secret token - do not log it."""
        return self._string("hosted_url")

    @property
    def status(self) -> str:
        """One of the ``STATUS_*`` constants; the list is open."""
        return self._string("status")

    @property
    def expires_at(self) -> str:
        """ISO 8601."""
        return self._string("expires_at")


class Onboarding(ConnectModel):
    """Onboarding of a seller - the fields every onboarding operation returns."""

    @property
    def id(self) -> int:
        """dpay account ID."""
        return self._int("id")

    @property
    def ref(self) -> str:
        """The partner's own reference of the seller."""
        return self._string("ref")

    @property
    def channel(self) -> str:
        """Channel key."""
        return self._string("channel")

    @property
    def status(self) -> str:
        """``OnboardingStatus``; the list is open."""
        return self._string("status")


class OnboardingDetails(Onboarding):
    """Result of ``onboarding.get()``."""

    @property
    def next_action(self) -> NextAction | None:
        return self._model("next_action", NextAction)

    @property
    def invited(self) -> list[Invitation]:
        """People invited to this onboarding, oldest first."""
        return self._models("invited", Invitation)


class OnboardingFinalization(Onboarding):
    """Result of ``onboarding.finalize()``: what is missing and the next step."""

    @property
    def next_action(self) -> NextAction | None:
        return self._model("next_action", NextAction)

    @property
    def missing(self) -> list[str]:
        """Codes of missing data, e.g. ``bank.account_missing``, ``documents.required``; empty when complete.
        The list of codes is open."""
        return fields.strings(self.raw, "missing")

    @property
    def is_complete(self) -> bool:
        return fields.items(self.raw, "missing") == []


class OnboardingRepresentation(Onboarding):
    """Result of ``onboarding.update_representation()``."""

    @property
    def representation_mode(self) -> str:
        """``solo``, ``co_representative`` or ``proxy``."""
        return self._string("representation_mode")

    @property
    def requires_invitation_or_poa(self) -> bool:
        """Whether other representatives must be invited or a power of attorney uploaded."""
        return fields.flag(self.raw, "requires_invitation_or_poa")


class UploadedDocument(Onboarding):
    """Result of ``onboarding.upload_document()``."""

    @property
    def document_id(self) -> int:
        """ID of the stored file, e.g. for ``power_of_attorney_document_id`` of an invitation. It is not the
        ID of a regulated document."""
        return self._int("document_id")


class AddedBeneficiary(Onboarding):
    """Result of ``onboarding.add_beneficiary()``."""

    @property
    def beneficiary_uuid(self) -> str:
        """Store it - the API does not list beneficiaries, and ``remove_beneficiary()`` needs it."""
        return self._string("beneficiary_uuid")


class ActivationBank(ConnectModel):
    """Bank available for the activation payment or the account ownership check."""

    @property
    def bank_id(self) -> str:
        """Pass it to ``activation.start()`` or ``verify_owner()``."""
        return self._string("bank_id")

    @property
    def bank_name(self) -> str:
        return self._string("bank_name")

    @property
    def logo(self) -> str | None:
        return self._optional("logo")

    @property
    def country(self) -> str | None:
        return self._optional("country")

    @property
    def supports_sender_account(self) -> bool:
        return fields.flag(self.raw, "supports_sender_account")

    @property
    def supports_sole_trader_on_retail(self) -> bool:
        return fields.flag(self.raw, "supports_sole_trader_on_retail")

    @property
    def supports_retail(self) -> bool:
        return fields.flag(self.raw, "supports_retail")

    @property
    def supports_company(self) -> bool:
        return fields.flag(self.raw, "supports_company")


class ActivationPayment(ConnectModel):
    """Result of ``activation.start()``."""

    @property
    def _data(self) -> dict[str, Any]:
        return fields.dict_or_none(self.raw, "data") or {}

    @property
    def redirect_url(self) -> str | None:
        """Address of the bank to open for the seller; ``None`` in the sandbox."""
        return fields.string(self._data, "redirect_url")

    @property
    def status(self) -> str:
        """``initiated``, ``pending``, in the sandbox ``simulated``; the list is open."""
        return fields.string(self._data, "status") or ""

    @property
    def amount(self) -> Money:
        return fields.decimal(self._data, "amount")

    @property
    def currency(self) -> str:
        return fields.currency(self._data)

    @property
    def promo_code(self) -> str | None:
        return fields.string(self._data, "promo_code")

    @property
    def is_simulated(self) -> bool:
        """True in the sandbox: no payment is made and the test account becomes active at once."""
        return fields.flag(self._data, "simulated")


class ActivationStatus(ConnectModel):
    """Result of ``activation.status()``."""

    @property
    def _data(self) -> dict[str, Any]:
        return fields.dict_or_none(self.raw, "data") or {}

    @property
    def status(self) -> str | None:
        """``initiated``, ``pending``, ``done``; ``None`` when there is no current attempt (also after a
        rejected or cancelled one)."""
        return fields.string(self._data, "status")

    @property
    def is_paid(self) -> bool:
        return fields.flag(self._data, "paid")

    @property
    def amount(self) -> Money:
        """Price after the discount."""
        return fields.decimal(self._data, "amount")

    @property
    def base_amount(self) -> Money:
        """Price without the discount."""
        return fields.decimal(self._data, "base_amount")

    @property
    def promo_code(self) -> str | None:
        return fields.string(self._data, "promo_code")

    @property
    def is_promo_applied(self) -> bool:
        return fields.flag(self._data, "promo_applied")

    @property
    def currency(self) -> str:
        return fields.currency(self._data)

    @property
    def sender_account_match(self) -> bool | None:
        """Whether the payment came from the declared account; ``None`` when not known."""
        return fields.bool_or_none(self._data, "sender_account_match")

    @property
    def owner_result(self) -> str | None:
        """``pending``, ``match``, ``manual``, ``reject``, ``failed``, or ``None``; the list is open."""
        return fields.string(self._data, "owner_result")

    @property
    def is_owner_confirmed(self) -> bool:
        return fields.flag(self._data, "owner_confirmed")

    @property
    def is_activated(self) -> bool:
        return fields.flag(self._data, "activated")

    @property
    def bank_id(self) -> str | None:
        return fields.string(self._data, "bank_id")

    @property
    def suggested_variant(self) -> str | None:
        """``AccountVariant``."""
        return fields.string(self._data, "suggested_variant")


class OwnerVerification(ConnectModel):
    """Result of ``activation.verify_owner()``."""

    @property
    def redirect_url(self) -> str | None:
        """Address of the bank to open for the seller."""
        return fields.string(fields.dict_or_none(self.raw, "data") or {}, "redirect_url")


class Merchant(ConnectModel):
    """Seller on the ``merchants.list()`` page."""

    @property
    def ref(self) -> str | None:
        """``None`` for a seller without your reference - such a seller cannot be used in other operations."""
        return self._optional("ref")

    @property
    def channel(self) -> str | None:
        return self._optional("channel")

    @property
    def status(self) -> str:
        """``OnboardingStatus``; the list is open."""
        return self._string("status")


class MerchantBalance(ConnectModel):
    """Balance of a seller. Amounts may be zero or negative."""

    @property
    def transfer(self) -> Money:
        return fields.decimal(self.raw, "transfer")

    @property
    def paysafecard(self) -> Money:
        return fields.decimal(self.raw, "paysafecard")

    @property
    def total(self) -> Money:
        return fields.decimal(self.raw, "total")

    @property
    def currency(self) -> str:
        return fields.currency(self.raw)


class ConnectBalanceAmounts(ConnectModel):
    """Amounts of the Connect ledger in minor units (grosze)."""

    @property
    def currency(self) -> str:
        return fields.currency(self.raw)

    @property
    def pending_minor(self) -> int:
        return self._int("pending_minor")

    @property
    def available_minor(self) -> int:
        return self._int("available_minor")

    @property
    def delayed_minor(self) -> int:
        return self._int("delayed_minor")

    @property
    def reserved_minor(self) -> int:
        return self._int("reserved_minor")

    @property
    def refund_reserved_minor(self) -> int:
        return self._int("refund_reserved_minor")

    @property
    def payout_reserved_minor(self) -> int:
        return self._int("payout_reserved_minor")

    @property
    def is_simulated(self) -> bool:
        return fields.flag(self.raw, "is_simulated")


class ConnectBalance(ConnectModel):
    """Balance from on-behalf payments of a seller, separately for live and sandbox."""

    @property
    def status(self) -> str:
        return self._string("status")

    @property
    def currency(self) -> str:
        return fields.currency(self.raw)

    @property
    def live(self) -> ConnectBalanceAmounts | None:
        return self._model("live", ConnectBalanceAmounts)

    @property
    def sandbox(self) -> ConnectBalanceAmounts | None:
        return self._model("sandbox", ConnectBalanceAmounts)


class MerchantDetails(Merchant):
    """Result of ``merchants.get()``."""

    @property
    def balance(self) -> MerchantBalance | None:
        """``None`` for a seller who already had a dpay account and was linked to you - see
        ``connect_balance``."""
        return self._model("balance", MerchantBalance)

    @property
    def balance_status(self) -> str | None:
        """``connect_accounting_not_ready`` when ``balance`` is ``None`` for a linked seller."""
        return self._optional("balance_status")

    @property
    def connect_balance(self) -> ConnectBalance | None:
        """``None`` when the channel has no Connect commercial terms."""
        return self._model("connect_balance", ConnectBalance)


class MerchantTransaction(ConnectModel):
    """Ledger row of a seller.

    For a seller you onboarded the list also holds refunds, captures and balance charges: their ``payment_id``
    has a prefix (e.g. ``ZWROT-``, ``CAPTURE-``, ``CHARGE-``) and the value can be negative, so summing the
    values gives net movements, not sales. A refund of a Connect payment adds no row, it only raises
    ``refunded_amount_minor``.
    """

    # Expired or cancelled.
    STATUS_CANCELED = -1
    STATUS_CREATED = 0
    STATUS_PAID = 1
    STATUS_PROCESSING = 2
    STATUS_CAPTURED = 3

    @property
    def payment_id(self) -> str:
        """UUID of a payment, or a prefixed ID of another row."""
        return self._string("payment_id")

    @property
    def value(self) -> str:
        """Decimal string in major units, e.g. ``149.00``; can be negative. The API does not report the
        currency."""
        return fields.decimal_string(self.raw, "value")

    @property
    def status(self) -> int:
        """One of the ``STATUS_*`` constants."""
        return self._int("status")

    @property
    def payment_method(self) -> str:
        """Free text; ``0`` when no method was chosen."""
        return self._string("payment_method")

    @property
    def refunded_amount_minor(self) -> int:
        """Refunded amount in minor units (grosze), unlike ``value``."""
        return self._int("refunded_amount")

    @property
    def created_at(self) -> str | None:
        """``YYYY-MM-DD HH:MM:SS``, Polish time."""
        return self._optional("created_at")

    @property
    def paid_at(self) -> str | None:
        """``YYYY-MM-DD HH:MM:SS``, Polish time."""
        return self._optional("paid_at")


class _Totals(ConnectModel):
    """Amounts as decimal strings in major units, e.g. ``120.00``."""

    @property
    def net(self) -> str:
        return fields.decimal_string(self.raw, "net")

    @property
    def fee(self) -> str:
        return fields.decimal_string(self.raw, "fee")

    @property
    def gross(self) -> str:
        return fields.decimal_string(self.raw, "gross")


class Settlement(_Totals):
    """Settlement of a seller. Amounts are decimal strings in major units, e.g. ``120.00``."""

    @property
    def id(self) -> int:
        return self._int("id")

    @property
    def state(self) -> int:
        """0 waiting, 1 processed, -1 failure (``dpay.PayoutState``)."""
        return self._int("state")

    @property
    def currency(self) -> str:
        return fields.currency(self.raw)

    @property
    def created_at(self) -> str | None:
        """``YYYY-MM-DD HH:MM:SS``, Polish time."""
        return self._optional("created_at")

    @property
    def exported_at(self) -> str | None:
        """When the transfer was sent to the bank; ``None`` until then."""
        return self._optional("exported_at")

    @property
    def type(self) -> str | None:
        """``standard``, ``direct`` or ``paysafecard``; only in ``merchants.settlement()``, ``None`` on the
        list."""
        return self._optional("type")

    @property
    def is_declined(self) -> bool | None:
        """Only in ``merchants.settlement()``; ``None`` on the list."""
        declined = fields.int_or_none(self.raw, "declined")
        return None if declined is None else declined == 1


class SettlementSummary(_Totals):
    """Totals of the whole settlement, not of the returned page. Amounts are decimal strings in major
    units."""

    @property
    def count(self) -> int:
        return self._int("count")


class SettlementTransaction(_Totals):
    """Payment in a settlement. Amounts are decimal strings in major units."""

    @property
    def payment_id(self) -> str | None:
        return self._optional("payment_id")

    @property
    def date(self) -> str | None:
        """``YYYY-MM-DD HH:MM:SS``, Polish time."""
        return self._optional("date")

    @property
    def service_id(self) -> int | None:
        return fields.int_or_none(self.raw, "service_id")

    @property
    def service_name(self) -> str | None:
        return self._optional("service_name")

    @property
    def custom(self) -> str | None:
        return self._optional("custom")

    @property
    def ipksef(self) -> str | None:
        return self._optional("ipksef")


class SettlementDetails(ConnectModel):
    """Result of ``merchants.settlement()``: header, totals and one page of payments."""

    @property
    def settlement(self) -> Settlement:
        return self._model("settlement", Settlement) or Settlement({})

    @property
    def summary(self) -> SettlementSummary:
        return self._model("summary", SettlementSummary) or SettlementSummary({})

    @property
    def transactions(self) -> list[SettlementTransaction]:
        """Empty on a page past the end."""
        return self._models("transactions", SettlementTransaction)

    @property
    def meta(self) -> PageMeta:
        """The next page exists when ``meta.has_more``."""
        return PageMeta.from_api(fields.dict_or_none(self.raw, "meta") or {})


class AccountFrame(ConnectModel):
    """Address of the seller account view to embed in an iframe on your registered domain."""

    @property
    def embed_url(self) -> str:
        """Contains a secret token and works for a short time. Every call returns a new one - do not store
        it."""
        return self._string("embed_url")

    @property
    def expires_at(self) -> str:
        """ISO 8601."""
        return self._string("expires_at")


class ConnectRefundMissing(ConnectModel):
    """Money missing to execute a refund, in minor units (grosze). Zeros when nothing is missing."""

    @property
    def seller_missing_minor(self) -> int:
        return self._int("seller_missing_minor")

    @property
    def operator_missing_minor(self) -> int:
        return self._int("operator_missing_minor")


class ConnectRefund(ConnectModel):
    """Result of ``refunds.create()``.

    A failed refund is a result too, not an exception: check ``is_failed``. While ``is_pending``, repeat the
    identical request with the same key to refresh the status, or wait for the refund.succeeded /
    refund.failed event.
    """

    STATUS_SUCCEEDED = "succeeded"
    STATUS_FAILED = "failed"
    STATUS_PENDING_FUNDING = "pending_funding"
    STATUS_SUBMITTED = "submitted"
    STATUS_PENDING_RECONCILIATION = "pending_reconciliation"
    STATUS_RESERVED = "reserved"

    @property
    def _refund(self) -> dict[str, Any]:
        return fields.dict_or_none(self.raw, "refund") or {}

    @property
    def id(self) -> str:
        """Equal to the refund ID in refund.* events."""
        return fields.string(self._refund, "id") or ""

    @property
    def status(self) -> str:
        """One of the ``STATUS_*`` constants; the list is open."""
        return fields.string(self._refund, "status") or ""

    @property
    def missing(self) -> ConnectRefundMissing | None:
        """What is missing while the status is ``pending_funding``."""
        data = fields.dict_or_none(self._refund, "missing")
        return None if data is None else ConnectRefundMissing(data)

    @property
    def is_succeeded(self) -> bool:
        return self.status == ConnectRefund.STATUS_SUCCEEDED

    @property
    def is_failed(self) -> bool:
        return self.status == ConnectRefund.STATUS_FAILED

    @property
    def is_final(self) -> bool:
        return self.is_succeeded or self.is_failed

    @property
    def is_pending(self) -> bool:
        """The outcome is not known yet - also for a status this SDK version does not know."""
        return not self.is_final


class ConnectRefundPlanItem(ConnectModel):
    """Item of a refund plan (only with the ``item_allocated`` policy). Amounts in minor units (grosze)."""

    @property
    def item_ref(self) -> str:
        return self._string("item_ref")

    @property
    def amount_minor(self) -> int:
        return self._int("amount_minor")

    @property
    def fee_refund_gross_minor(self) -> int:
        return self._int("fee_refund_gross_minor")

    @property
    def fee_refund_vat_minor(self) -> int:
        return self._int("fee_refund_vat_minor")

    @property
    def fee_refund_net_minor(self) -> int:
        return self._int("fee_refund_net_minor")

    @property
    def cumulative_refunded_minor(self) -> int:
        return self._int("cumulative_refunded_minor")

    @property
    def cumulative_fee_refunded_minor(self) -> int:
        return self._int("cumulative_fee_refunded_minor")


class ConnectRefundPlan(ConnectModel):
    """How a refund would be financed. Amounts in minor units (grosze); further fields are in ``raw``."""

    @property
    def model(self) -> str:
        """``marketplace`` or ``isv``."""
        return self._string("model")

    @property
    def currency(self) -> str:
        return fields.currency(self.raw)

    @property
    def refund_policy(self) -> str:
        """``retain``, ``proportional`` or ``item_allocated``."""
        return self._string("refund_policy")

    @property
    def refund_minor(self) -> int:
        """Amount of this refund."""
        return self._int("refund_minor")

    @property
    def fee_refund_net_minor(self) -> int:
        return self._int("fee_refund_net_minor")

    @property
    def fee_refund_vat_minor(self) -> int:
        return self._int("fee_refund_vat_minor")

    @property
    def fee_refund_gross_minor(self) -> int:
        """Part of the seller fee returned with this refund."""
        return self._int("fee_refund_gross_minor")

    @property
    def fee_tax_code(self) -> str | None:
        return self._optional("fee_tax_code")

    @property
    def seller_fee_adjustment_minor(self) -> int:
        """Zero or negative."""
        return self._int("seller_fee_adjustment_minor")

    @property
    def seller_funding_minor(self) -> int:
        """Part paid by the seller; with ``operator_funding_minor`` it adds up to ``refund_minor``."""
        return self._int("seller_funding_minor")

    @property
    def operator_funding_minor(self) -> int:
        """Part paid by the partner."""
        return self._int("operator_funding_minor")

    @property
    def cumulative_refunded_minor(self) -> int:
        """Refunded so far, this refund included."""
        return self._int("cumulative_refunded_minor")

    @property
    def cumulative_fee_refunded_minor(self) -> int:
        return self._int("cumulative_fee_refunded_minor")

    @property
    def cumulative_fee_vat_refunded_minor(self) -> int:
        return self._int("cumulative_fee_vat_refunded_minor")

    @property
    def item_refunds(self) -> list[ConnectRefundPlanItem]:
        """Empty outside the ``item_allocated`` policy."""
        return self._models("item_refunds", ConnectRefundPlanItem)


class ConnectRefundPreview(ConnectModel):
    """Result of ``refunds.preview()``. Nothing is ordered or reserved."""

    @property
    def _preview(self) -> dict[str, Any]:
        return fields.dict_or_none(self.raw, "preview") or {}

    @property
    def can_request(self) -> bool:
        return fields.flag(self._preview, "can_request")

    @property
    def reason(self) -> str | None:
        """Why the refund cannot be ordered now, e.g. ``REFUND_IN_PROGRESS``; the list is open."""
        return fields.string(self._preview, "reason")

    @property
    def funding_status(self) -> str | None:
        """``sufficient``, or ``pending_funding`` when the refund would wait for money - see ``missing``."""
        return fields.string(self._preview, "funding_status")

    @property
    def missing(self) -> ConnectRefundMissing | None:
        data = fields.dict_or_none(self._preview, "missing")
        return None if data is None else ConnectRefundMissing(data)

    @property
    def plan(self) -> ConnectRefundPlan | None:
        """``None`` when ``can_request`` is false."""
        data = fields.dict_or_none(self._preview, "plan")
        return None if data is None else ConnectRefundPlan(data)

    @property
    def refund_id(self) -> str | None:
        """ID of the refund already in progress."""
        return fields.string(self._preview, "refund_id")

    @property
    def refund_status(self) -> str | None:
        """Status of the refund already in progress."""
        return fields.string(self._preview, "status")


class ConnectPayout(ConnectModel):
    """Payout ordered with an idempotency key."""

    STATUS_SUCCEEDED = "succeeded"
    STATUS_SUBMITTED = "submitted"
    STATUS_PENDING_RECONCILIATION = "pending_reconciliation"
    STATUS_FAILED = "failed"

    @property
    def id(self) -> str:
        return self._string("id")

    @property
    def status(self) -> str:
        """One of the ``STATUS_*`` constants; the list is open."""
        return self._string("status")

    @property
    def amount(self) -> str:
        """Decimal string in major units, e.g. ``90.00``."""
        return fields.decimal_string(self.raw, "amount")

    @property
    def currency(self) -> str:
        return fields.currency(self.raw)

    @property
    def account(self) -> str | None:
        """Masked account number of the seller."""
        return self._optional("account")


class ConnectPayoutResult(ConnectModel):
    """Result of ``payouts.create()``. The API has two answers, depending on the terms of the seller's
    channel:

    - with a payout object: ``payout`` is set, and a failed payout is a result too, not an exception - check
      ``is_failed``;
    - without it: ``status`` is ``queued`` or ``in_progress``, with ``message`` and (when queued)
      ``available``.
    """

    @property
    def status(self) -> str:
        """``success``, ``pending``, ``error``, ``queued`` or ``in_progress``; the list is open. For a payout
        object see its own status."""
        return self._string("status")

    @property
    def payout(self) -> ConnectPayout | None:
        return self._model("payout", ConnectPayout)

    @property
    def available(self) -> MerchantBalance | None:
        """Balance ordered for payout; only in the answer without a payout object."""
        return self._model("available", MerchantBalance)

    @property
    def message(self) -> str | None:
        return self._optional("message")

    @property
    def is_simulated(self) -> bool:
        """Sandbox answer without a payout object: no transfer is made."""
        return fields.flag(self.raw, "simulated")

    @property
    def is_succeeded(self) -> bool:
        payout = self.payout
        return payout is not None and payout.status == ConnectPayout.STATUS_SUCCEEDED

    @property
    def is_failed(self) -> bool:
        payout = self.payout
        return payout is not None and payout.status == ConnectPayout.STATUS_FAILED

    @property
    def is_final(self) -> bool:
        return self.is_succeeded or self.is_failed

    @property
    def is_pending(self) -> bool:
        """Accepted, the outcome is not known yet - also for a status this SDK version does not know."""
        return not self.is_final
