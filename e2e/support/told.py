"""What the server tells a user: a code with its values."""

from __future__ import annotations

from typing import Any


def told(code: str, **values: object) -> dict[str, Any]:
    """Return a code as the server writes it."""
    return {"code": code, "values": values}


def refusal(code: str, **values: object) -> dict[str, Any]:
    """Return the answer to a request that was refused for this reason."""
    return {"detail": told(code, **values)}
