from __future__ import annotations

import platform
import re
from typing import Any

from dpay._internal.base_urls import BaseUrls
from dpay._internal.checksum import ChecksumCalculator
from dpay._internal.error_mapper import map_error
from dpay._internal.operation import Operation
from dpay._internal.php import php_json_encode
from dpay._internal.secret import SecretStr
from dpay.config import Config
from dpay.exceptions import DPayValueError, TransportError
from dpay.http.base import AsyncHttpClient, HttpClient
from dpay.http.models import ApiRequest, ApiResponse
from dpay.version import SDK_VERSION

USER_AGENT = f"dpay-python-sdk/{SDK_VERSION} python/{platform.python_version()}"

_HEADER_NAME = re.compile(r"[A-Za-z0-9-]+")
_HEADER_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


class _RequestorBase:
    def __init__(self, base_urls: BaseUrls, authorization: SecretStr | None = None) -> None:
        """``authorization`` - value of the ``Authorization`` header. It is added here and not passed in an
        operation, so that the partner key never becomes a value recorded in a traceback frame."""
        self.base_urls = base_urls
        self._authorization = authorization

    def build_request(self, operation: Operation) -> ApiRequest:
        url = self.base_urls.resolve(operation.host) + operation.path
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        for name, value in operation.headers.items():
            # Names and values must not carry line breaks - no header injection
            if _HEADER_NAME.fullmatch(name) is None or _HEADER_CONTROL_CHARACTERS.search(value) is not None:
                raise DPayValueError(f'Invalid request header "{name}"')
            headers[name] = value
        if self._authorization is not None:
            headers["Authorization"] = self._authorization
        encoded: str | None = None
        if operation.body is not None:
            headers["Content-Type"] = "application/json"
            try:
                encoded = php_json_encode(operation.body)
            except (TypeError, ValueError) as error:
                raise TransportError("Unable to encode request body as JSON") from error
        return ApiRequest(operation.method, url, headers, encoded)

    def finish(self, operation: Operation, response: ApiResponse) -> Any:
        if operation.raise_for_status and response.status >= 400:
            raise map_error(response)
        return operation.parse(response)


class Requestor(_RequestorBase):
    def __init__(
        self, base_urls: BaseUrls, http_client: HttpClient, authorization: SecretStr | None = None
    ) -> None:
        super().__init__(base_urls, authorization)
        self.http_client = http_client

    def execute(self, operation: Operation) -> Any:
        response = self.http_client.request(self.build_request(operation))
        return self.finish(operation, response)


class AsyncRequestor(_RequestorBase):
    def __init__(
        self, base_urls: BaseUrls, http_client: AsyncHttpClient, authorization: SecretStr | None = None
    ) -> None:
        super().__init__(base_urls, authorization)
        self.http_client = http_client

    async def execute(self, operation: Operation) -> Any:
        response = await self.http_client.request(self.build_request(operation))
        return self.finish(operation, response)


class ApiRequestor(Requestor):
    """Requests of the merchant client, signed with the service's Secret Hash."""

    def __init__(self, config: Config, http_client: HttpClient) -> None:
        super().__init__(config.base_urls, http_client)
        self.config = config
        self.checksum = ChecksumCalculator(config.secret_hash)

    @property
    def service(self) -> str:
        return self.config.service


class AsyncApiRequestor(AsyncRequestor):
    def __init__(self, config: Config, http_client: AsyncHttpClient) -> None:
        super().__init__(config.base_urls, http_client)
        self.config = config
        self.checksum = ChecksumCalculator(config.secret_hash)

    @property
    def service(self) -> str:
        return self.config.service
