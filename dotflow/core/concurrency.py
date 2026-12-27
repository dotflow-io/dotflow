"""Concurrency limits"""

from __future__ import annotations

from dotflow.core.exception import InvalidConcurrencyLimit


def validate_limit(name: str, value: int | None) -> int | None:
    """Accept None or a positive integer."""
    if value is None:
        return None

    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise InvalidConcurrencyLimit(name=name, value=value)

    return value
