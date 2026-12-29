"""A catalog that is busy, as while a large scan is published."""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest


def failing_with(code: int) -> sqlite3.OperationalError:
    """Return what SQLite raises for one of its codes."""
    error = sqlite3.OperationalError("The words of SQLite, which say nothing here")
    error.sqlite_errorcode = code
    return error


def busy_for(
    patch: pytest.MonkeyPatch,
    store: type,
    method: str,
    times: int = 2,
    code: int = sqlite3.SQLITE_BUSY,
) -> list[int]:
    """Have a method find the database busy so many times, or fail with another code of
    SQLite, and then work. Return a list that has a number for each time that is
    left."""
    real = getattr(store, method)
    left = [*range(times)]

    def locked(self: Any, *args: Any, **kwargs: Any) -> Any:
        if left:
            left.pop()
            raise failing_with(code)
        return real(self, *args, **kwargs)

    patch.setattr(store, method, locked)
    return left
