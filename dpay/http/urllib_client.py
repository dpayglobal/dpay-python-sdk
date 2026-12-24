from __future__ import annotations

import http.client
import urllib.error
import urllib.request
from typing import Any

from dpay.exceptions import TransportError
from dpay.http._errors import carries_key, network_cause
from dpay.http.models import ApiRequest, ApiResponse

DEFAULT_TIMEOUT = 30


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class UrllibHttpClient:
    def __init__(self, timeout: int = DEFAULT_TIMEOUT) -> None:
        self._timeout = timeout

    def request(self, request: ApiRequest) -> ApiResponse:
        payload = request.body.encode("utf-8") if request.body is not None else None
        native = urllib.request.Request(
            request.url,
            data=payload,
            headers=dict(request.headers),
            method=request.method,
        )
        # urllib would send Authorization to the redirect target and turn a POST into a GET
        open_url = (
            urllib.request.build_opener(_NoRedirect).open if carries_key(request) else urllib.request.urlopen
        )
        try:
            try:
                with open_url(native, timeout=self._timeout) as response:
                    return ApiResponse(
                        response.status,
                        dict(response.headers.items()),
                        response.read().decode("utf-8", "replace"),
                    )
            except urllib.error.HTTPError as error:
                body = error.read().decode("utf-8", "replace")
                return ApiResponse(error.code, dict(error.headers.items()), body)
        except urllib.error.URLError as error:
            raise TransportError(f"HTTP request failed: {error.reason}") from network_cause(error, request)
        except (OSError, http.client.HTTPException) as error:
            # HTTPException: the connection was closed in the middle of the response
            raise TransportError(f"HTTP request failed: {error}") from network_cause(error, request)
