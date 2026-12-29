"""A catalog that is busy, as while a large scan is published."""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest


def busy_for(
    patch: pytest.MonkeyPatch, store: type, method: str, times: int = 2
) -> list[int]:
    """Have a method find the database locked so many times, and then work. Return a list
    that has a number for each time that is left."""
    real = getattr(store, method)
    left = [*range(times)]

    def locked(self: Any, *args: Any, **kwargs: Any) -> Any:
        if left:
            left.pop()
            raise sqlite3.OperationalError("database is locked")
        return real(self, *args, **kwargs)

    patch.setattr(store, method, locked)
    return left
