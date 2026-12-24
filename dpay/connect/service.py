from __future__ import annotations

import builtins
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from typing import TypeVar, cast

from dpay._internal.requestor import AsyncRequestor, Requestor
from dpay.connect import ops
from dpay.connect.data import (
    ActivationData,
    BankAccountData,
    BeneficiaryData,
    CompanyData,
    IdentityData,
    InvitationData,
    NewOnboardingData,
    OwnerVerificationData,
)
from dpay.connect.models import (
    AccountFrame,
    ActivationBank,
    ActivationPayment,
    ActivationStatus,
    AddedBeneficiary,
    ConnectPayoutResult,
    ConnectRefund,
    ConnectRefundPreview,
    ConsentList,
    CursorPage,
    Invitation,
    Merchant,
    MerchantDetails,
    MerchantTransaction,
    Onboarding,
    OnboardingDetails,
    OnboardingFinalization,
    OnboardingRepresentation,
    OwnerVerification,
    Settlement,
    SettlementDetails,
    UploadedDocument,
)
from dpay.connect.requests import ConnectRefundRequest, DocumentUpload
from dpay.payment.models import RegisteredPayment
from dpay.payment.register_request import RegisterPaymentRequest

T = TypeVar("T")


def _iterate(fetch: Callable[[str | None], CursorPage[T]], cursor: str | None) -> Iterator[T]:
    """Items page by page; the next page is requested only when the caller gets to it."""
    while True:
        page = fetch(cursor)
        yield from page.items
        cursor = page.next_cursor
        if cursor is None:
            return


async def _aiterate(
    fetch: Callable[[str | None], Awaitable[CursorPage[T]]], cursor: str | None
) -> AsyncIterator[T]:
    while True:
        page = await fetch(cursor)
        for item in page.items:
            yield item
        cursor = page.next_cursor
        if cursor is None:
            return


class ConsentService:
    """Consents a new seller has to accept."""

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def list(self, channel: str | None = None) -> ConsentList:
        """Current consents for new sellers. Show them, then pass the accepted IDs in ``consents`` of
        ``onboarding.create()``.

        ``channel`` - your channel key; needed only when your channels have different consents.
        """
        return cast(ConsentList, self._api.execute(ops.consents(channel)))


class OnboardingService:
    """Onboarding of a seller: create a draft, fill in the data segments, then finalize and send the seller to
    ``next_action.url``.

    Segment data are dicts named by the API fields (``dpay.connect.CompanyData`` and others) and sent exactly
    as given: a missing key is not sent, ``None`` is sent as null. The API validates them and answers with
    ``InvalidRequestError`` (``field_errors``). Every update replaces the whole segment, so send all its
    fields each time.
    """

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def create(self, data: NewOnboardingData) -> Onboarding:
        """Creates a draft.

        ``partner_external_ref`` is your own reference of the seller: at most 128 letters, digits, ``.``,
        ``_``, ``-``. Repeating the same call after a network error ends with a validation error on ``email``,
        because the address is already taken - check with ``get()`` first and create again only after
        ``NotFoundError``.
        """
        return cast(Onboarding, self._api.execute(ops.create_onboarding(data)))

    def get(self, ref: str) -> OnboardingDetails:
        return cast(OnboardingDetails, self._api.execute(ops.get_onboarding(ref)))

    def list(self, per_page: int | None = None, cursor: str | None = None) -> CursorPage[Onboarding]:
        """One page of onboardings, newest first.

        ``per_page`` up to 200 (API default 50); ``cursor`` - ``next_cursor`` of the previous page.
        """
        return cast("CursorPage[Onboarding]", self._api.execute(ops.list_onboardings(per_page, cursor)))

    def iterate(self, per_page: int | None = None, cursor: str | None = None) -> Iterator[Onboarding]:
        """All onboardings page by page, newest first."""
        return _iterate(lambda position: self.list(per_page, position), cursor)

    def finalize(self, ref: str) -> OnboardingFinalization:
        """Checks what is missing and returns the next step. It changes nothing and can be repeated in every
        state."""
        return cast(OnboardingFinalization, self._api.execute(ops.finalize_onboarding(ref)))

    def update_company(self, ref: str, data: CompanyData) -> Onboarding:
        """Company data. With ``has_nip: False`` the seller becomes a natural person and company data are
        cleared."""
        return cast(Onboarding, self._api.execute(ops.update_segment(ref, "company", data)))

    def update_bank_account(self, ref: str, data: BankAccountData) -> Onboarding:
        """Payout account and business profile. Set the company segment first. ``turnover`` and
        ``avg_transaction_value`` in whole PLN."""
        return cast(Onboarding, self._api.execute(ops.update_segment(ref, "bank-account", data)))

    def update_identity(self, ref: str, data: IdentityData) -> Onboarding:
        """Identity of a natural person or a sole trader (not of a company representative).

        ``document_type``: 1 national ID card, 2 residence card, 3 passport.
        """
        return cast(Onboarding, self._api.execute(ops.update_segment(ref, "identity", data)))

    def update_representation(self, ref: str, is_representative: bool) -> OnboardingRepresentation:
        """Whether the person who fills in the onboarding may represent the company. Companies only."""
        operation = ops.update_representation(ref, is_representative)
        return cast(OnboardingRepresentation, self._api.execute(operation))

    def upload_document(self, ref: str, document: DocumentUpload) -> UploadedDocument:
        """Stores a document. Every call stores another file - do not repeat it blindly."""
        return cast(UploadedDocument, self._api.execute(ops.upload_document(ref, document)))

    def add_beneficiary(self, ref: str, data: BeneficiaryData) -> AddedBeneficiary:
        """Adds a beneficial owner of a company. The same PESEL replaces the entry, so the call can be
        repeated.

        ``document_type``: 1 national ID card, 4 passport (other values than in ``update_identity()``); the
        date is ``document_expiration``.
        """
        return cast(AddedBeneficiary, self._api.execute(ops.add_beneficiary(ref, data)))

    def remove_beneficiary(self, ref: str, uuid: str) -> Onboarding:
        """``uuid`` - ``AddedBeneficiary.beneficiary_uuid``."""
        return cast(Onboarding, self._api.execute(ops.remove_beneficiary(ref, uuid)))


class InvitationService:
    """Invitations of the other representatives and beneficial owners of a company."""

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def create(self, ref: str, data: InvitationData) -> Invitation:
        """Invites a person by e-mail and SMS.

        With your own ``external_ref`` a repeated call returns the existing invitation (also a cancelled or
        expired one) and sends nothing; without it every call invites again.
        """
        return cast(Invitation, self._api.execute(ops.create_invitation(ref, data)))

    def list(self, ref: str) -> builtins.list[Invitation]:
        """All invitations of the onboarding, oldest first."""
        return cast("builtins.list[Invitation]", self._api.execute(ops.list_invitations(ref)))

    def resend(self, ref: str, id: int) -> Invitation:
        """Sends the invitation again and extends it. At most once a minute: earlier the API answers with a
        ``RateLimitError`` without ``retry_after``."""
        return cast(Invitation, self._api.execute(ops.resend_invitation(ref, id)))

    def cancel(self, ref: str, id: int) -> Invitation:
        return cast(Invitation, self._api.execute(ops.cancel_invitation(ref, id)))


class ActivationService:
    """Activation payment of a new seller and the check of the account owner.

    When the API answers 503 (``ApiServerError``), send the seller to ``next_action.url`` of the onboarding
    instead.
    """

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def banks(self, ref: str, purpose: str | None = None) -> list[ActivationBank]:
        """Banks for the activation payment, or for ``verify_owner()`` with
        ``BankPurpose.ACCOUNT_OWNERSHIP``."""
        return cast("list[ActivationBank]", self._api.execute(ops.activation_banks(ref, purpose)))

    def start(self, ref: str, data: ActivationData) -> ActivationPayment:
        """Starts the activation payment. A repeated call resumes the open attempt (and then ignores another
        bank or promo code), so it does not charge twice."""
        return cast(ActivationPayment, self._api.execute(ops.start_activation(ref, data)))

    def status(self, ref: str, promo: str | None = None) -> ActivationStatus:
        """``promo`` - promo code to preview the price with; an unknown code is ignored."""
        return cast(ActivationStatus, self._api.execute(ops.activation_status(ref, promo)))

    def verify_owner(self, ref: str, data: OwnerVerificationData | None = None) -> OwnerVerification:
        """Starts a check of the account owner at the bank. Every call opens a new session.

        Without ``data`` the bank and the variant of the activation payment are used.
        """
        return cast(OwnerVerification, self._api.execute(ops.verify_owner(ref, data)))


class MerchantService:
    """Accounts of your sellers: balance, ledger, settlements.

    Needs the seller's authorization - without it the API answers with ``AccessDeniedError``.
    """

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def list(self, per_page: int | None = None, cursor: str | None = None) -> CursorPage[Merchant]:
        """One page of sellers you onboarded, newest first. Sellers linked with an existing dpay account are
        not listed.

        ``per_page`` up to 200 (API default 50); ``cursor`` - ``next_cursor`` of the previous page.
        """
        return cast("CursorPage[Merchant]", self._api.execute(ops.list_merchants(per_page, cursor)))

    def iterate(self, per_page: int | None = None, cursor: str | None = None) -> Iterator[Merchant]:
        """All sellers page by page, newest first."""
        return _iterate(lambda position: self.list(per_page, position), cursor)

    def get(self, ref: str) -> MerchantDetails:
        return cast(MerchantDetails, self._api.execute(ops.get_merchant(ref)))

    def transactions(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> CursorPage[MerchantTransaction]:
        """One page of the seller's ledger, newest first: payments and, for sellers you onboarded, also
        refunds, captures and balance charges (see ``MerchantTransaction``)."""
        operation = ops.list_transactions(ref, per_page, cursor)
        return cast("CursorPage[MerchantTransaction]", self._api.execute(operation))

    def iterate_transactions(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> Iterator[MerchantTransaction]:
        return _iterate(lambda position: self.transactions(ref, per_page, position), cursor)

    def settlements(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> CursorPage[Settlement]:
        """One page of settlements, newest first.

        For a linked seller ``settlements()``, ``settlement()`` and ``account_frame()`` raise ``ApiError``
        (HTTP 409) with the ``error_code`` ``CONNECT_ACCOUNTING_NOT_READY``.
        """
        operation = ops.list_settlements(ref, per_page, cursor)
        return cast("CursorPage[Settlement]", self._api.execute(operation))

    def iterate_settlements(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> Iterator[Settlement]:
        return _iterate(lambda position: self.settlements(ref, per_page, position), cursor)

    def settlement(
        self, ref: str, id: int, page: int | None = None, per_page: int | None = None
    ) -> SettlementDetails:
        """One settlement with a page of its payments.

        Unlike the lists it is paged by number: ``page`` from 1, ``per_page`` up to 500 (API default 100).
        """
        return cast(SettlementDetails, self._api.execute(ops.get_settlement(ref, id, page, per_page)))

    def account_frame(self, ref: str) -> AccountFrame:
        """Mints a new address of the embedded account view; call it each time you render the page."""
        return cast(AccountFrame, self._api.execute(ops.account_frame(ref)))


class ConnectPaymentService:
    """Payments registered on behalf of a seller."""

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def register(self, ref: str, request: RegisterPaymentRequest, idempotency_key: str) -> RegisteredPayment:
        """Registers a payment for the seller.

        The request is the same ``RegisterPaymentRequest`` as in ``DPayClient``, limited to PLN,
        transactionType ``transfers``, BLIK and online transfers; ``with_connect_fee()`` sets your fee for
        this payment.

        The idempotency key (1-190 printable ASCII characters, per seller) decides whether the buyer is
        charged twice:

        - after a network error (``TransportError``) or a 5xx (``ApiServerError``) repeat the call with the
          same key and the same data - an already registered payment is returned with
          ``is_idempotent_replay``;
        - ``ApiError`` (HTTP 409) with the code ``PAYMENT_IN_PROGRESS`` or ``PAYMENT_PENDING_RECONCILIATION``
          means that the outcome is not known yet - check the payment before you use another key;
        - a declined payment (``PaymentRejectedError``) is replayed for the same key, so a new attempt needs a
          new key.

        The SDK never repeats a request on its own.
        """
        operation = ops.register_payment(ref, request, idempotency_key)
        return cast(RegisteredPayment, self._api.execute(operation))


class ConnectRefundService:
    """Refunds of payments registered on behalf of a seller.

    As of this version the API executes them only in the sandbox; for a live payment it answers with
    ``InvalidRequestError`` and the code ``CONNECT_LIVE_REFUND_NOT_READY``.
    """

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def create(self, ref: str, request: ConnectRefundRequest, idempotency_key: str) -> ConnectRefund:
        """Orders a refund, or returns the current state of the one ordered with this key.

        A failed refund is returned, not raised - check ``ConnectRefund.is_failed``. While it is pending,
        after a network error (``TransportError``) and after a 5xx repeat the call with the same key and the
        same request. A changed amount or reason under the same key is a conflict
        (``REFUND_IDEMPOTENCY_CONFLICT``), and leaving the amount out is not the same as giving the full
        amount. The SDK never repeats a request on its own.

        ``idempotency_key`` - 1-100 characters: letters, digits, ``_``, ``.``, ``:``, ``-``; unique across all
        your sellers.
        """
        return cast(ConnectRefund, self._api.execute(ops.create_refund(ref, request, idempotency_key)))

    def preview(self, ref: str, request: ConnectRefundRequest) -> ConnectRefundPreview:
        """Shows how the refund would be financed, without ordering it."""
        return cast(ConnectRefundPreview, self._api.execute(ops.preview_refund(ref, request)))


class ConnectPayoutService:
    """Payouts of the balance of a seller."""

    def __init__(self, api: Requestor) -> None:
        self._api = api

    def create(self, ref: str, idempotency_key: str) -> ConnectPayoutResult:
        """Orders a payout of the whole available balance to the seller's account on file.

        A failed payout is returned, not raised - check ``ConnectPayoutResult.is_failed``. After a network
        error (``TransportError``) or a 5xx repeat the call with the same key: when the seller's channel has
        Connect terms, the same payout is returned with its current status. Other sellers have no such
        protection - the API ignores the key there, and a repeat after the first payout has finished orders
        another one. A new attempt after a failed payout needs a new key. The SDK never repeats a request on
        its own.

        ``idempotency_key`` - 1-100 characters: letters, digits, ``_``, ``.``, ``:``, ``-``; unique across all
        your sellers.
        """
        return cast(ConnectPayoutResult, self._api.execute(ops.create_payout(ref, idempotency_key)))


class AsyncConsentService:
    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def list(self, channel: str | None = None) -> ConsentList:
        return cast(ConsentList, await self._api.execute(ops.consents(channel)))


class AsyncOnboardingService:
    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def create(self, data: NewOnboardingData) -> Onboarding:
        return cast(Onboarding, await self._api.execute(ops.create_onboarding(data)))

    async def get(self, ref: str) -> OnboardingDetails:
        return cast(OnboardingDetails, await self._api.execute(ops.get_onboarding(ref)))

    async def list(self, per_page: int | None = None, cursor: str | None = None) -> CursorPage[Onboarding]:
        return cast("CursorPage[Onboarding]", await self._api.execute(ops.list_onboardings(per_page, cursor)))

    def iterate(self, per_page: int | None = None, cursor: str | None = None) -> AsyncIterator[Onboarding]:
        return _aiterate(lambda position: self.list(per_page, position), cursor)

    async def finalize(self, ref: str) -> OnboardingFinalization:
        return cast(OnboardingFinalization, await self._api.execute(ops.finalize_onboarding(ref)))

    async def update_company(self, ref: str, data: CompanyData) -> Onboarding:
        return cast(Onboarding, await self._api.execute(ops.update_segment(ref, "company", data)))

    async def update_bank_account(self, ref: str, data: BankAccountData) -> Onboarding:
        return cast(Onboarding, await self._api.execute(ops.update_segment(ref, "bank-account", data)))

    async def update_identity(self, ref: str, data: IdentityData) -> Onboarding:
        return cast(Onboarding, await self._api.execute(ops.update_segment(ref, "identity", data)))

    async def update_representation(self, ref: str, is_representative: bool) -> OnboardingRepresentation:
        operation = ops.update_representation(ref, is_representative)
        return cast(OnboardingRepresentation, await self._api.execute(operation))

    async def upload_document(self, ref: str, document: DocumentUpload) -> UploadedDocument:
        return cast(UploadedDocument, await self._api.execute(ops.upload_document(ref, document)))

    async def add_beneficiary(self, ref: str, data: BeneficiaryData) -> AddedBeneficiary:
        return cast(AddedBeneficiary, await self._api.execute(ops.add_beneficiary(ref, data)))

    async def remove_beneficiary(self, ref: str, uuid: str) -> Onboarding:
        return cast(Onboarding, await self._api.execute(ops.remove_beneficiary(ref, uuid)))


class AsyncInvitationService:
    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def create(self, ref: str, data: InvitationData) -> Invitation:
        return cast(Invitation, await self._api.execute(ops.create_invitation(ref, data)))

    async def list(self, ref: str) -> builtins.list[Invitation]:
        return cast("builtins.list[Invitation]", await self._api.execute(ops.list_invitations(ref)))

    async def resend(self, ref: str, id: int) -> Invitation:
        return cast(Invitation, await self._api.execute(ops.resend_invitation(ref, id)))

    async def cancel(self, ref: str, id: int) -> Invitation:
        return cast(Invitation, await self._api.execute(ops.cancel_invitation(ref, id)))


class AsyncActivationService:
    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def banks(self, ref: str, purpose: str | None = None) -> list[ActivationBank]:
        return cast("list[ActivationBank]", await self._api.execute(ops.activation_banks(ref, purpose)))

    async def start(self, ref: str, data: ActivationData) -> ActivationPayment:
        return cast(ActivationPayment, await self._api.execute(ops.start_activation(ref, data)))

    async def status(self, ref: str, promo: str | None = None) -> ActivationStatus:
        return cast(ActivationStatus, await self._api.execute(ops.activation_status(ref, promo)))

    async def verify_owner(self, ref: str, data: OwnerVerificationData | None = None) -> OwnerVerification:
        return cast(OwnerVerification, await self._api.execute(ops.verify_owner(ref, data)))


class AsyncMerchantService:
    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def list(self, per_page: int | None = None, cursor: str | None = None) -> CursorPage[Merchant]:
        return cast("CursorPage[Merchant]", await self._api.execute(ops.list_merchants(per_page, cursor)))

    def iterate(self, per_page: int | None = None, cursor: str | None = None) -> AsyncIterator[Merchant]:
        return _aiterate(lambda position: self.list(per_page, position), cursor)

    async def get(self, ref: str) -> MerchantDetails:
        return cast(MerchantDetails, await self._api.execute(ops.get_merchant(ref)))

    async def transactions(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> CursorPage[MerchantTransaction]:
        operation = ops.list_transactions(ref, per_page, cursor)
        return cast("CursorPage[MerchantTransaction]", await self._api.execute(operation))

    def iterate_transactions(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> AsyncIterator[MerchantTransaction]:
        return _aiterate(lambda position: self.transactions(ref, per_page, position), cursor)

    async def settlements(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> CursorPage[Settlement]:
        operation = ops.list_settlements(ref, per_page, cursor)
        return cast("CursorPage[Settlement]", await self._api.execute(operation))

    def iterate_settlements(
        self, ref: str, per_page: int | None = None, cursor: str | None = None
    ) -> AsyncIterator[Settlement]:
        return _aiterate(lambda position: self.settlements(ref, per_page, position), cursor)

    async def settlement(
        self, ref: str, id: int, page: int | None = None, per_page: int | None = None
    ) -> SettlementDetails:
        return cast(SettlementDetails, await self._api.execute(ops.get_settlement(ref, id, page, per_page)))

    async def account_frame(self, ref: str) -> AccountFrame:
        return cast(AccountFrame, await self._api.execute(ops.account_frame(ref)))


class AsyncConnectPaymentService:
    """The idempotency key follows the rules of ``ConnectPaymentService.register()``: after a network error or
    a 5xx repeat with the same key and the same data, after a decline use a new key."""

    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def register(
        self, ref: str, request: RegisterPaymentRequest, idempotency_key: str
    ) -> RegisteredPayment:
        operation = ops.register_payment(ref, request, idempotency_key)
        return cast(RegisteredPayment, await self._api.execute(operation))


class AsyncConnectRefundService:
    """The idempotency key follows the rules of ``ConnectRefundService.create()``: while the refund is
    pending, after a network error or a 5xx repeat with the same key and the same request."""

    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def create(self, ref: str, request: ConnectRefundRequest, idempotency_key: str) -> ConnectRefund:
        return cast(ConnectRefund, await self._api.execute(ops.create_refund(ref, request, idempotency_key)))

    async def preview(self, ref: str, request: ConnectRefundRequest) -> ConnectRefundPreview:
        return cast(ConnectRefundPreview, await self._api.execute(ops.preview_refund(ref, request)))


class AsyncConnectPayoutService:
    """The idempotency key follows the rules of ``ConnectPayoutService.create()``: after a network error or a
    5xx repeat with the same key - for some sellers the API ignores it."""

    def __init__(self, api: AsyncRequestor) -> None:
        self._api = api

    async def create(self, ref: str, idempotency_key: str) -> ConnectPayoutResult:
        return cast(ConnectPayoutResult, await self._api.execute(ops.create_payout(ref, idempotency_key)))
