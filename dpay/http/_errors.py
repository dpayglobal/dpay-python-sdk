from __future__ import annotations

from typing import TypeVar

from dpay.http.models import ApiRequest

_Error = TypeVar("_Error", bound=BaseException)


def carries_key(request: ApiRequest) -> bool:
    return any(name.lower() == "authorization" for name in request.headers)


def network_cause(error: _Error, request: ApiRequest) -> _Error:
    """The network error to chain to ``TransportError``.

    The frames of the HTTP library hold the bytes sent, headers included, and error trackers record the locals
    of every chained exception - for a request with a partner key the tracebacks are dropped.
    """
    if carries_key(request):
        seen: set[int] = set()
        pending: list[BaseException | None] = [error]
        while pending:
            current = pending.pop()
            if current is None or id(current) in seen:
                continue
            seen.add(id(current))
            current.__traceback__ = None
            pending += [current.__cause__, current.__context__]
            # urllib.error.URLError keeps the socket error in ``reason``
            reason = getattr(current, "reason", None)
            pending.append(reason if isinstance(reason, BaseException) else None)
    return error
