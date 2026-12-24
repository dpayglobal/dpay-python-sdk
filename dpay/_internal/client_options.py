"""Options common to the merchant client and the Connect client: ``timeout``, ``http_client``,
``base_urls``."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from dpay._internal.base_urls import BaseUrls
from dpay._internal.php import is_php_int
from dpay.exceptions import DPayValueError

DEFAULT_TIMEOUT = 30


def assert_known(options: Mapping[str, Any], known: Iterable[str]) -> None:
    allowed = tuple(known)
    for key in options:
        if key not in allowed:
            raise DPayValueError(f'Unknown option "{key}"')


def read_timeout(options: Mapping[str, Any]) -> int:
    timeout = options.get("timeout")
    timeout = DEFAULT_TIMEOUT if timeout is None else timeout
    if not is_php_int(timeout) or timeout < 1:
        raise DPayValueError('Option "timeout" must be a positive integer')
    return int(timeout)


def read_http_client(options: Mapping[str, Any]) -> Any:
    http_client = options.get("http_client")
    if http_client is not None and not callable(getattr(http_client, "request", None)):
        raise DPayValueError('Option "http_client" must implement HttpClient')
    return http_client


def read_base_urls(options: Mapping[str, Any]) -> BaseUrls:
    overrides = options.get("base_urls")
    overrides = {} if overrides is None else overrides
    if not isinstance(overrides, Mapping):
        raise DPayValueError('Option "base_urls" must be a mapping')
    normalized: dict[str, str] = {}
    for host, url in overrides.items():
        if not isinstance(url, str) or url == "":
            raise DPayValueError("Base URLs must be non-empty strings")
        normalized[str(host)] = url
    return BaseUrls(normalized)
