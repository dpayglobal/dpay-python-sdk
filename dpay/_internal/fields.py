"""Tolerant readers of API objects, shared by the webhook objects and the Connect models: a missing field or
a value of another type gives ``None`` or a default, never an exception."""

from __future__ import annotations

from typing import Any

from dpay._internal.php import is_php_float, is_php_int
from dpay.currency import Currency
from dpay.money import Money


def string(data: dict[str, Any], key: str) -> str | None:
    value = data.get(key)
    if isinstance(value, str):
        return value
    return str(value) if is_php_int(value) else None


def int_or_none(data: dict[str, Any], key: str) -> int | None:
    value = data.get(key)
    return value if is_php_int(value) else None


def dict_or_none(data: dict[str, Any], key: str) -> dict[str, Any] | None:
    value = data.get(key)
    return value if isinstance(value, dict) else None


def currency(data: dict[str, Any]) -> str:
    """``currency`` of the object, PLN when missing or invalid."""
    value = data.get("currency")
    return value if isinstance(value, str) and Currency.is_valid(value) else Currency.PLN


def money(data: dict[str, Any], key: str, currency_code: str) -> Money:
    """Amount in minor units (an integer in the payload); 0 when missing."""
    return Money.of(int_or_none(data, key) or 0, currency_code)


def flag(data: dict[str, Any], key: str) -> bool:
    """True only for the JSON value ``true``."""
    return data.get(key) is True


def bool_or_none(data: dict[str, Any], key: str) -> bool | None:
    value = data.get(key)
    return value if isinstance(value, bool) else None


def items(data: dict[str, Any], key: str) -> list[Any] | None:
    """The list under ``key`` (the values of an object sent in place of a list)."""
    value = data.get(key)
    if isinstance(value, dict):
        return list(value.values())
    return value if isinstance(value, list) else None


def objects(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    return [item for item in items(data, key) or [] if isinstance(item, dict)]


def strings(data: dict[str, Any], key: str) -> list[str]:
    return [item for item in items(data, key) or [] if isinstance(item, str)]


def decimal(data: dict[str, Any], key: str) -> Money:
    """Amount sent as a JSON number in major units, in the ``currency`` of the same object; 0 when missing."""
    code = currency(data)
    return Money.try_from_api_number(data.get(key), code) or Money(0, code)


def decimal_string(data: dict[str, Any], key: str) -> str:
    """Decimal amount in major units, as a string.

    The API sends it as a string, but not under every condition - a JSON number is written with 2 decimal
    places. ``0.00`` when missing.
    """
    value = data.get(key)
    if is_php_int(value) or is_php_float(value):
        return Money.from_api_number(value, Currency.PLN).to_decimal()
    return value if isinstance(value, str) and value != "" else "0.00"
