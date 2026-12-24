from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from dpay._internal import client_options
from dpay._internal.base_urls import BaseUrls
from dpay.exceptions import DPayValueError

KNOWN_OPTIONS = ("service", "secret_hash", "timeout", "http_client", "base_urls")

DEFAULT_TIMEOUT = client_options.DEFAULT_TIMEOUT


class Config:
    def __init__(
        self,
        service: str,
        secret_hash: str,
        timeout: int,
        http_client: Any,
        base_urls: BaseUrls,
    ) -> None:
        self.service = service
        self.secret_hash = secret_hash
        self.timeout = timeout
        self.http_client = http_client
        self.base_urls = base_urls

    @classmethod
    def from_dict(cls, options: Mapping[str, Any]) -> Config:
        client_options.assert_known(options, KNOWN_OPTIONS)

        service = options.get("service")
        if not isinstance(service, str) or service == "":
            raise DPayValueError('Option "service" is required and must be a non-empty string')

        secret_hash = options.get("secret_hash")
        if not isinstance(secret_hash, str) or secret_hash == "":
            raise DPayValueError('Option "secret_hash" is required and must be a non-empty string')

        return cls(
            service,
            secret_hash,
            client_options.read_timeout(options),
            client_options.read_http_client(options),
            client_options.read_base_urls(options),
        )
