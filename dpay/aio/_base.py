from __future__ import annotations

from types import TracebackType
from typing import TypeVar

from dpay.http.base import AsyncHttpClient

_Client = TypeVar("_Client", bound="AsyncClientBase")


class AsyncClientBase:
    """``async with`` and ``aclose()`` of the async clients."""

    _transport: AsyncHttpClient

    async def aclose(self) -> None:
        closer = getattr(self._transport, "aclose", None)
        if callable(closer):
            await closer()

    async def __aenter__(self: _Client) -> _Client:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()
