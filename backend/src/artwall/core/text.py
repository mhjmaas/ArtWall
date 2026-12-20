"""Tidying text that a person typed or a file holds."""

from __future__ import annotations

import unicodedata


def tidy_name(name: str) -> str:
    """Return a name without surrounding or repeated spaces."""
    return " ".join(unicodedata.normalize("NFC", name).split())
