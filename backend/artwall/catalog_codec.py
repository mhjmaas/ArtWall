"""Serialization helpers for catalog values."""

from __future__ import annotations

import json


def string_list(value: str) -> tuple[str, ...]:
    """Decode a catalog JSON string list."""
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid string list in catalog") from error
    if not isinstance(parsed, list) or not all(
        isinstance(item, str) for item in parsed
    ):
        raise ValueError("Invalid string list in catalog")
    return tuple(parsed)
