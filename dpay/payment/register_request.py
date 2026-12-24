from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from dpay._internal.validation import byte_length, is_valid_ip, is_valid_url
from dpay.currency import Currency
from dpay.exceptions import DPayValueError
from dpay.money import Money
from dpay.payment.device_info import DeviceInfo
from dpay.payment.enums import TransactionType
from dpay.payment.invoice import InvoiceDetails
from dpay.payment.payer import Payer
from dpay.payment.payout_instruction import PayoutInstruction
from dpay.payment.return_urls import ReturnUrls
from dpay.webhook.event_type import WebhookEventType

if TYPE_CHECKING:
    from dpay.blik.registration import BlikAliasRegistration
    from dpay.card.recurring import CardRecurringRegistration
    from dpay.connect.requests import ConnectFee
    from dpay.recurring.registration import RecurringRegistration
    from dpay.webhook.target import WebhookTarget

# Whole string (fullmatch), ASCII digits
_PARTNER_PLATFORM = re.compile(r"[A-Z0-9]{1,64}")
_BLIK_CODE = re.compile(r"[0-9]{6}")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")
# Characters PHP trim() removes - the API trims strings the same way before validation
_TRIMMED = " \t\n\r\x00\x0b"
# Channels the API refuses as a direct ``channel``
_FORBIDDEN_CHANNELS = ("tester", "paypal", "installment", "paysafecard")


class RegisterPaymentRequest:
    def __init__(self, amount: Money, transaction_type: str, urls: ReturnUrls) -> None:
        TransactionType.assert_valid(transaction_type)
        self.amount = amount
        self.transaction_type = transaction_type
        self.urls = urls
        self.description: str | None = None
        self.custom: str | None = None
        self.payer: Payer | None = None
        self.accept_tos: bool | None = None
        self.channel: str | None = None
        self.credit_card: bool | None = None
        self.paysafecard: bool | None = None
        self.blik: bool | None = None
        self.installment: bool | None = None
        self.paypal: bool | None = None
        self.no_banks: bool | None = None
        self.phone_number: str | None = None
        self.currency_code: str | None = None
        self.partner_platform: str | None = None
        self.user_agent: str | None = None
        self.user_ip: str | None = None
        self.blik_code: str | None = None
        self.blik_alias: str | None = None
        self.register_blik_alias: BlikAliasRegistration | None = None
        self.recurring_registration: RecurringRegistration | None = None
        self.recurring_alias: str | None = None
        self.webhook: WebhookTarget | None = None
        self.reference: str | None = None
        self.alias_ipn_url: str | None = None
        self.no_delay: bool | None = None
        self.card_recurring: CardRecurringRegistration | None = None
        self.card_recurring_alias: str | None = None
        self.authorize_only: bool | None = None
        self.card_recurring_operation: str | None = None
        self.payout: PayoutInstruction | None = None
        self.billing_address: Mapping[str, Any] | None = None
        self.shipping_address: Mapping[str, Any] | None = None
        self.device_info: DeviceInfo | None = None
        self.products: Sequence[Mapping[str, Any]] | None = None
        self.efaktura: bool | None = None
        self.invoice: InvoiceDetails | None = None
        self.connect_fee: ConnectFee | None = None

    @classmethod
    def create(cls, amount: Money, transaction_type: str, urls: ReturnUrls) -> RegisterPaymentRequest:
        return cls(amount, transaction_type, urls)

    def with_description(self, description: str) -> RegisterPaymentRequest:
        self.description = description
        return self

    def with_custom(self, custom: str) -> RegisterPaymentRequest:
        self.custom = custom
        return self

    def with_payer(self, payer: Payer) -> RegisterPaymentRequest:
        self.payer = payer
        return self

    def with_accept_tos(self, accept_tos: bool) -> RegisterPaymentRequest:
        self.accept_tos = accept_tos
        return self

    def with_channel(self, channel: str) -> RegisterPaymentRequest:
        """Direct payment channel (bank or method ID, e.g. ``373`` for MB WAY), skipping the dpay gateway.

        A channel requires the payer's email and name (``with_payer``) and ``with_accept_tos()``; it cannot
        be tester, paypal, installment or paysafecard. An empty string is sent as before 0.3.0 and means
        no channel (the API turns it into null).
        """
        if channel in _FORBIDDEN_CHANNELS:
            raise DPayValueError(f'Channel "{channel}" cannot be used as a direct payment channel')
        self.channel = channel
        return self

    def with_credit_card(self, enabled: bool) -> RegisterPaymentRequest:
        self.credit_card = enabled
        return self

    def with_paysafecard(self, enabled: bool) -> RegisterPaymentRequest:
        self.paysafecard = enabled
        return self

    def with_blik(self, enabled: bool) -> RegisterPaymentRequest:
        self.blik = enabled
        return self

    def with_installment(self, enabled: bool) -> RegisterPaymentRequest:
        self.installment = enabled
        return self

    def with_paypal(self, enabled: bool) -> RegisterPaymentRequest:
        self.paypal = enabled
        return self

    def with_no_banks(self, disabled: bool) -> RegisterPaymentRequest:
        self.no_banks = disabled
        return self

    def with_phone_number(self, phone_number: str, currency_code: str) -> RegisterPaymentRequest:
        """Payer's phone (MB WAY ``+351...``, 9-15 characters).

        The currency must be the currency of the amount; since 0.3.0 ``currency_code`` is taken from
        the amount anyway (``Money.of(500, Currency.EUR)``).
        """
        if len(phone_number) < 9 or len(phone_number) > 15:
            raise DPayValueError("Phone number must be 9-15 characters")
        self._assert_amount_currency(currency_code)
        self.phone_number = phone_number
        self.currency_code = currency_code
        return self

    def with_currency_code(self, currency_code: str) -> RegisterPaymentRequest:
        """Sends ``currency_code`` explicitly.

        Optional since 0.3.0: a non-PLN amount sends its currency on its own. The code must be the
        currency of the amount.
        """
        self._assert_amount_currency(currency_code)
        self.currency_code = currency_code
        return self

    def with_partner_platform(self, partner_platform: str) -> RegisterPaymentRequest:
        if _PARTNER_PLATFORM.fullmatch(partner_platform) is None:
            raise DPayValueError("Partner platform must match ^[A-Z0-9]{1,64}$")
        self.partner_platform = partner_platform
        return self

    def with_blik_code(self, blik_code: str, user_agent: str, user_ip: str) -> RegisterPaymentRequest:
        if _BLIK_CODE.fullmatch(blik_code) is None:
            raise DPayValueError("BLIK code must be exactly 6 digits")
        if self.blik_alias is not None:
            raise DPayValueError("blik_code cannot be combined with blik_alias")
        self.blik_code = blik_code
        self.user_agent = user_agent
        self.user_ip = user_ip
        return self

    def with_blik_alias(self, alias_value: str, user_agent: str, user_ip: str) -> RegisterPaymentRequest:
        if (
            self.blik_code is not None
            or self.register_blik_alias is not None
            or self.recurring_registration is not None
            or self.recurring_alias is not None
        ):
            raise DPayValueError(
                "blik_alias cannot be combined with blik_code, alias registration or recurring payments"
            )
        self.blik_alias = alias_value
        self.user_agent = user_agent
        self.user_ip = user_ip
        return self

    def with_register_blik_alias(self, registration: BlikAliasRegistration) -> RegisterPaymentRequest:
        if self.blik_alias is not None:
            raise DPayValueError("register_blik_alias cannot be combined with blik_alias")
        self.register_blik_alias = registration
        return self

    def with_recurring_registration(self, registration: RecurringRegistration) -> RegisterPaymentRequest:
        """Registers a recurring payment together with this payment.

        Requires the customer's BLIK code (``with_blik_code``) and transaction type ``transfers``;
        the amount may be 0 (consent only) or an initial fee.
        """
        self.recurring_registration = registration
        return self

    def with_recurring_alias(self, alias: str) -> RegisterPaymentRequest:
        """Charges a registered recurring payment server-to-server (no BLIK code).

        Transaction type ``transfers``, amount above 0. The alias is appended to the checksum,
        binding the charge to that customer.
        """
        if alias == "" or byte_length(alias) > 128:
            raise DPayValueError("Recurring alias must be 1-128 characters")
        self.recurring_alias = alias
        return self

    def with_client_context(self, user_agent: str, user_ip: str) -> RegisterPaymentRequest:
        """Payer's user agent and IP for a recurring charge (optional there).

        BLIK code and alias payments set them in ``with_blik_code`` / ``with_blik_alias``.
        """
        if not is_valid_ip(user_ip):
            raise DPayValueError(f'Invalid user IP "{user_ip}"')
        self.user_agent = user_agent
        self.user_ip = user_ip
        return self

    def with_webhook(self, webhook: WebhookTarget) -> RegisterPaymentRequest:
        """Sends the events of this payment (and later of its refunds and recurring payment) to this URL too.

        Signed with the service's webhook secret. Not part of the checksum.
        """
        webhook.assert_events_allowed(WebhookEventType.PAYMENT_REGISTRATION, "a payment registration")
        self.webhook = webhook
        return self

    def with_reference(self, reference: str) -> RegisterPaymentRequest:
        """Your reference of the payment (max 64 characters), returned as ``references.merchant``."""
        reference = reference.strip(_TRIMMED)
        if reference == "" or len(reference) > 64 or _CONTROL_CHARACTERS.search(reference) is not None:
            raise DPayValueError("Reference must be 1-64 characters without control characters")
        self.reference = reference
        return self

    def with_alias_ipn_url(self, url: str) -> RegisterPaymentRequest:
        """Address of ``alias_update`` notifications (BLIK OneClick, recurring payments), max 500 chars."""
        if len(url) > 500 or not is_valid_url(url):
            raise DPayValueError(f'Invalid alias IPN URL "{url}"')
        self.alias_ipn_url = url
        return self

    def with_no_delay(self, no_delay: bool) -> RegisterPaymentRequest:
        self.no_delay = no_delay
        return self

    def with_card_recurring(self, registration: CardRecurringRegistration) -> RegisterPaymentRequest:
        if self.card_recurring_alias is not None:
            raise DPayValueError("register_card_recurring cannot be combined with card_recurring_alias")
        self.card_recurring = registration
        return self

    def with_card_recurring_alias(self, alias: str) -> RegisterPaymentRequest:
        if self.card_recurring is not None:
            raise DPayValueError("card_recurring_alias cannot be combined with register_card_recurring")
        self.card_recurring_alias = alias
        return self

    def with_authorize_only(self, authorize_only: bool) -> RegisterPaymentRequest:
        self.authorize_only = authorize_only
        return self

    def with_card_recurring_operation(self, operation: str) -> RegisterPaymentRequest:
        from dpay.card.enums import CardRecurringOperation

        CardRecurringOperation.assert_valid(operation)
        self.card_recurring_operation = operation
        return self

    def with_payout(self, payout: PayoutInstruction) -> RegisterPaymentRequest:
        self.payout = payout
        return self

    def with_billing_address(self, billing_address: Mapping[str, Any]) -> RegisterPaymentRequest:
        self.billing_address = billing_address
        return self

    def with_shipping_address(self, shipping_address: Mapping[str, Any]) -> RegisterPaymentRequest:
        self.shipping_address = shipping_address
        return self

    def with_device_info(self, device_info: DeviceInfo) -> RegisterPaymentRequest:
        self.device_info = device_info
        return self

    def with_products(self, products: Sequence[Mapping[str, Any]]) -> RegisterPaymentRequest:
        self.products = products
        return self

    def with_efaktura(self, invoice: InvoiceDetails | None = None) -> RegisterPaymentRequest:
        if self.transaction_type != TransactionType.TRANSFERS:
            raise DPayValueError('efaktura is allowed only for transactionType "transfers"')
        self.efaktura = True
        self.invoice = invoice
        return self

    def with_connect_fee(self, fee: ConnectFee) -> RegisterPaymentRequest:
        """Partner fee of this payment.

        Only for payments registered with ``ConnectClient`` - ``DPayClient`` rejects a request that carries
        it.
        """
        self.connect_fee = fee
        return self

    def to_api(self, service: str) -> dict[str, Any]:
        """Body of a merchant registration (``DPayClient``), without the checksum."""
        if self.connect_fee is not None:
            raise DPayValueError("A Connect fee can be used only with ConnectClient")
        return {"service": service, **self._body()}

    def to_connect_api(self) -> dict[str, Any]:
        """Body of an on-behalf registration (``ConnectClient``): no service and no checksum.

        Rejects what dpay Connect does not support; the choice of payment methods is checked by the API.
        """
        self._assert_connect_scope()
        body = self._body()
        if self.connect_fee is not None:
            fee = self.connect_fee.to_api()
            if not fee:
                raise DPayValueError("Connect fee needs an amount or an allocation")
            body["connect"] = fee
        return body

    def _body(self) -> dict[str, Any]:
        self._assert_recurring_combination()
        self._assert_direct_channel()
        self._assert_efaktura_combination()

        body: dict[str, Any] = {
            "value": self.amount.to_decimal(),
            "transactionType": self.transaction_type,
            "url_success": self.urls.success,
            "url_fail": self.urls.fail,
        }
        if self.urls.ipn is not None:
            body["url_ipn"] = self.urls.ipn

        if self.description is not None:
            body["description"] = self.description
        if self.custom is not None:
            body["custom"] = self.custom
        if self.payer is not None:
            if self.payer.email is not None:
                body["email"] = self.payer.email
            if self.payer.first_name is not None:
                body["client_name"] = self.payer.first_name
            if self.payer.last_name is not None:
                body["client_surname"] = self.payer.last_name
        if self.accept_tos is not None:
            body["accept_tos"] = self.accept_tos
        if self.channel is not None:
            body["channel"] = self.channel
        for key, flag in (
            ("creditcard", self.credit_card),
            ("paysafecard", self.paysafecard),
            ("blik", self.blik),
            ("installment", self.installment),
            ("paypal", self.paypal),
            ("nobanks", self.no_banks),
        ):
            if flag is not None:
                body[key] = int(flag)
        if self.phone_number is not None:
            body["phone_number"] = self.phone_number
        currency_code = self.currency_code
        if currency_code is None and self.amount.currency != Currency.PLN:
            # The API registers an amount without currency_code in PLN
            currency_code = self.amount.currency
        if currency_code is not None:
            body["currency_code"] = currency_code
        if self.partner_platform is not None:
            body["partner_platform"] = self.partner_platform
        if self.user_agent is not None:
            body["user_agent"] = self.user_agent
        if self.user_ip is not None:
            body["user_ip"] = self.user_ip
        if self.blik_code is not None:
            body["blik_code"] = self.blik_code
        if self.blik_alias is not None:
            body["blik_alias"] = self.blik_alias
        if self.register_blik_alias is not None:
            body["register_blik_alias"] = self.register_blik_alias.to_api()
        if self.recurring_registration is not None:
            body["recurring_registration"] = self.recurring_registration.to_api()
        if self.recurring_alias is not None:
            body["recurring_alias"] = self.recurring_alias
        if self.alias_ipn_url is not None:
            body["alias_ipn_url"] = self.alias_ipn_url
        if self.no_delay is not None:
            body["no_delay"] = self.no_delay
        if self.card_recurring is not None:
            body["register_card_recurring"] = self.card_recurring.to_api()
        if self.card_recurring_alias is not None:
            body["card_recurring_alias"] = self.card_recurring_alias
        if self.authorize_only is not None:
            body["authorize_only"] = self.authorize_only
        if self.card_recurring_operation is not None:
            body["card_recurring_operation"] = self.card_recurring_operation
        if self.payout is not None:
            body["payout"] = self.payout.to_api()
        if self.billing_address is not None:
            body["billing_address"] = dict(self.billing_address)
        if self.shipping_address is not None:
            body["shipping_address"] = dict(self.shipping_address)
        if self.device_info is not None:
            body["device_info"] = self.device_info.to_api()
        if self.products is not None:
            body["products"] = [dict(product) for product in self.products]
        if self.efaktura is not None:
            body["efaktura"] = self.efaktura
        if self.invoice is not None:
            body["invoice"] = self.invoice.to_api()
        if self.webhook is not None:
            body["webhook"] = self.webhook.to_api()
        if self.reference is not None:
            body["reference"] = self.reference

        return body

    def _assert_connect_scope(self) -> None:
        if self.amount.currency != Currency.PLN:
            raise DPayValueError("Payment amount must be in PLN - dpay Connect supports no other currency")
        if self.transaction_type != TransactionType.TRANSFERS:
            raise DPayValueError('dpay Connect supports only transactionType "transfers"')
        unsupported: list[tuple[str, object]] = [
            ("payout", self.payout),
            ("authorize_only", True if self.authorize_only else None),
            ("recurring_registration", self.recurring_registration),
            ("recurring_alias", self.recurring_alias),
            ("register_card_recurring", self.card_recurring),
            ("card_recurring_alias", self.card_recurring_alias),
            ("card_recurring_operation", self.card_recurring_operation),
        ]
        for field, value in unsupported:
            if value is not None:
                raise DPayValueError(f"{field} is not supported by dpay Connect")

    def _assert_amount_currency(self, currency_code: str) -> None:
        Currency.assert_valid(currency_code)
        if currency_code != self.amount.currency:
            raise DPayValueError(
                f'Currency code "{currency_code}" does not match the amount currency "{self.amount.currency}"'
                f' - create the amount with Money.of(..., "{currency_code}")'
            )

    def _assert_direct_channel(self) -> None:
        """MB WAY (mb_way_direct) needs channel ``373`` and the full device info; any direct channel needs
        the payer's email, name and the terms acceptance - otherwise the API answers 422."""
        has_channel = self.channel is not None and self.channel != ""
        if self.transaction_type == TransactionType.MB_WAY_DIRECT:
            if not has_channel:
                raise DPayValueError(
                    'transactionType "mb_way_direct" requires a channel (with_channel("373"))'
                )
            if self.device_info is None or self.device_info.browser_java_enabled is None:
                raise DPayValueError(
                    'transactionType "mb_way_direct" requires device info with browserJavaEnabled'
                    " (with_device_info)"
                )
        if not has_channel:
            return
        payer = self.payer
        if payer is None or payer.email is None or not payer.first_name or not payer.last_name:
            raise DPayValueError(
                "A direct channel requires the payer's email, first name and last name (with_payer)"
            )
        if self.accept_tos is None:
            raise DPayValueError("A direct channel requires the terms acceptance (with_accept_tos)")

    def _assert_efaktura_combination(self) -> None:
        if self.efaktura is None:
            return
        conflicts: list[tuple[str, object]] = [
            ("blik_code", self.blik_code),
            ("blik_alias", self.blik_alias),
            ("register_blik_alias", self.register_blik_alias),
            ("recurring_registration", self.recurring_registration),
            ("recurring_alias", self.recurring_alias),
            ("register_card_recurring", self.card_recurring),
            ("card_recurring_alias", self.card_recurring_alias),
        ]
        for field, value in conflicts:
            if value is not None:
                raise DPayValueError(f"efaktura cannot be combined with {field}")

    def _assert_recurring_combination(self) -> None:
        if self.recurring_registration is None and self.recurring_alias is None:
            return
        if self.recurring_registration is not None and self.recurring_alias is not None:
            raise DPayValueError("recurring_registration cannot be combined with recurring_alias")
        if self.transaction_type != TransactionType.TRANSFERS:
            raise DPayValueError('Recurring payments require transactionType "transfers"')
        conflicts: list[tuple[str, object]] = [
            ("blik_alias", self.blik_alias),
            ("register_blik_alias", self.register_blik_alias),
            ("register_card_recurring", self.card_recurring),
            ("card_recurring_alias", self.card_recurring_alias),
        ]
        if self.recurring_registration is not None:
            # An empty channel is no channel (the API turns "" into null)
            conflicts.append(("channel", None if self.channel == "" else self.channel))
            if self.blik_code is None:
                raise DPayValueError(
                    "recurring_registration requires the customer's BLIK code (with_blik_code)"
                )
        else:
            conflicts.append(("blik_code", self.blik_code))
            if self.amount.minor <= 0:
                raise DPayValueError("A recurring charge requires an amount above 0")
        for field, value in conflicts:
            if value is not None:
                raise DPayValueError(f"{field} cannot be combined with a recurring payment")
