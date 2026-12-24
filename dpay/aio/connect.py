from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from dpay._internal.requestor import AsyncRequestor
from dpay.aio._base import AsyncClientBase
from dpay.connect.config import ConnectConfig, mask_key
from dpay.connect.service import (
    AsyncActivationService,
    AsyncConnectPaymentService,
    AsyncConnectPayoutService,
    AsyncConnectRefundService,
    AsyncConsentService,
    AsyncInvitationService,
    AsyncMerchantService,
    AsyncOnboardingService,
)
from dpay.http.base import AsyncHttpClient
from dpay.http.httpx_client import HttpxAsyncHttpClient
from dpay.version import SDK_VERSION


class AsyncConnectClient(AsyncClientBase):
    """``dpay.connect.ConnectClient`` with coroutine methods; ``iterate*()`` are async iterators."""

    VERSION = SDK_VERSION

    def __init__(
        self,
        *,
        api_key: str | None = None,
        timeout: int | None = None,
        http_client: AsyncHttpClient | None = None,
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
        transport = self.config.http_client or HttpxAsyncHttpClient(self.config.timeout)
        self._transport = transport
        api = AsyncRequestor(self.config.base_urls, transport, self.config._authorization)

        self.consents = AsyncConsentService(api)
        self.onboarding = AsyncOnboardingService(api)
        self.invitations = AsyncInvitationService(api)
        self.activation = AsyncActivationService(api)
        self.merchants = AsyncMerchantService(api)
        self.payments = AsyncConnectPaymentService(api)
        self.refunds = AsyncConnectRefundService(api)
        self.payouts = AsyncConnectPayoutService(api)
