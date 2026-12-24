from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from dpay._internal import client_options
from dpay._internal.base_urls import BaseUrls
from dpay._internal.secret import SecretStr
from dpay.exceptions import DPayValueError

KNOWN_OPTIONS = ("api_key", "timeout", "http_client", "base_urls")

_API_KEY = re.compile(r"dp_(live|test)_[0-9A-Za-z]{36}")


def mask_key(value: Any) -> Any:
    """The key as a string that does not show itself in ``repr()``, tracebacks and pickles."""
    return SecretStr(value) if isinstance(value, str) else value


class ConnectConfig:
    """Configuration of the dpay Connect client. The API key is not readable from it."""

    def __init__(self, api_key: str, timeout: int, http_client: Any, base_urls: BaseUrls) -> None:
        self.timeout = timeout
        self.http_client = http_client
        self.base_urls = base_urls
        # Value of the Authorization header, for the requestor only
        self._authorization = SecretStr("Bearer " + api_key)

    @classmethod
    def from_dict(cls, options: Mapping[str, Any]) -> ConnectConfig:
        options = {name: mask_key(value) if name == "api_key" else value for name, value in options.items()}
        client_options.assert_known(options, KNOWN_OPTIONS)

        api_key = options.get("api_key")
        if not isinstance(api_key, str) or _API_KEY.fullmatch(api_key) is None:
            raise DPayValueError(
                'Option "api_key" is required and must be a dpay Connect API key'
                " (dp_live_... or dp_test_..., 44 characters)"
            )
        return cls(
            api_key,
            client_options.read_timeout(options),
            client_options.read_http_client(options),
            client_options.read_base_urls(options),
        )
