"""Local checks of Connect arguments - only those where the API would answer misleadingly or not at all.
Everything else is validated by the API."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from dpay._internal.php import is_php_int
from dpay.currency import Currency
from dpay.exceptions import DPayValueError
from dpay.money import Money

_MAX_NEW_REF_LENGTH = 128
# Whole string (fullmatch), ASCII only
_SEGMENT = re.compile(r"[A-Za-z0-9._-]+")
_REGISTRATION_KEY = re.compile(r"[\x20-\x7e]{1,190}")
_OPERATION_KEY = re.compile(r"[A-Za-z0-9_.:-]{1,100}")
# Characters PHP trim() removes - the API trims the registration key the same way
_TRIMMED = " \t\n\r\x00\x0b"


def segment(value: Any, field: str) -> str:
    """A value placed in the URL path or in ``On-Behalf-Of``.

    The API accepts other characters when an onboarding is created, but cannot find such a seller later; ``.``
    and ``..`` would be removed from the URL path.
    """
    if not isinstance(value, str) or _SEGMENT.fullmatch(value) is None or value in (".", ".."):
        raise DPayValueError(f'{field} must be non-empty and contain only letters, digits, ".", "_" and "-"')
    return value


def new_ref(data: Mapping[str, Any]) -> None:
    """Checks ``partner_external_ref`` of a new onboarding."""
    if len(segment(data.get("partner_external_ref"), "partner_external_ref")) > _MAX_NEW_REF_LENGTH:
        raise DPayValueError(f"partner_external_ref must be at most {_MAX_NEW_REF_LENGTH} characters")


def positive_id(value: Any, field: str) -> str:
    if not is_php_int(value) or value < 1:
        raise DPayValueError(f"{field} must be a positive integer")
    return str(value)


def registration_key(key: Any) -> str:
    """Idempotency key of a payment registration: 1-190 printable ASCII characters, spaces around it removed
    as the API removes them."""
    trimmed = key.strip(_TRIMMED) if isinstance(key, str) else ""
    if _REGISTRATION_KEY.fullmatch(trimmed) is None:
        raise DPayValueError("Idempotency key must be 1-190 printable ASCII characters")
    return trimmed


def operation_key(key: Any) -> str:
    """Idempotency key of a refund or a payout."""
    if not isinstance(key, str) or _OPERATION_KEY.fullmatch(key) is None:
        raise DPayValueError(
            'Idempotency key must be 1-100 characters: letters, digits, "_", ".", ":" and "-"'
        )
    return key


def pln(amount: Money, field: str) -> Money:
    if amount.currency != Currency.PLN:
        raise DPayValueError(f"{field} must be in PLN - dpay Connect supports no other currency")
    return amount
