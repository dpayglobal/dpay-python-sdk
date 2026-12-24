from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from dpay._internal.requestor import Requestor
from dpay.connect.config import ConnectConfig, mask_key
from dpay.connect.service import (
    ActivationService,
    ConnectPaymentService,
    ConnectPayoutService,
    ConnectRefundService,
    ConsentService,
    InvitationService,
    MerchantService,
    OnboardingService,
)
from dpay.http.base import HttpClient
from dpay.http.urllib_client import UrllibHttpClient
from dpay.version import SDK_VERSION


class ConnectClient:
    """Client of dpay Connect: a platform (partner) onboards sellers and operates on their behalf with its own
    API key. It is separate from ``DPayClient``, because a partner has no service name and no Secret Hash.

    Every seller is addressed by the partner's own reference (``ref``: letters, digits, ``.``, ``_``, ``-``).
    Keep references unique across all your channels. The mode (sandbox or live) follows the partner account,
    not the key prefix.

    The key is masked in ``repr()`` and cannot be pickled, but an ``ApiRequest`` given to a custom
    ``http_client`` carries it in the ``Authorization`` header - do not write that header to logs.
    """

    VERSION = SDK_VERSION

    def __init__(
        self,
        *,
        api_key: str | None = None,
        timeout: int | None = None,
        http_client: HttpClient | None = None,
        base_urls: Mapping[str, str] | None = None,
        **extra: Any,
    ) -> None:
        # First of all, so that no error raised below shows the key in the locals of a frame
        api_key = mask_key(api_key)
        options: dict[str, Any] = dict(extra)
        options["api_key"] = api_key
        options["timeout"] = timeout
        options["http_client"] = http_client
        options["base_urls"] = base_urls

        self.config = ConnectConfig.from_dict(options)
        transport = self.config.http_client or UrllibHttpClient(self.config.timeout)
        api = Requestor(self.config.base_urls, transport, self.config._authorization)

        self.consents = ConsentService(api)
        self.onboarding = OnboardingService(api)
        self.invitations = InvitationService(api)
        self.activation = ActivationService(api)
        self.merchants = MerchantService(api)
        self.payments = ConnectPaymentService(api)
        self.refunds = ConnectRefundService(api)
        self.payouts = ConnectPayoutService(api)
