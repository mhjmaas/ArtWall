"""Reading what a service answers, of which nothing can be trusted: every text is
without markup, and every address is one of the web."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from typing import Any

from artwall.lookup.results.found_text import (
    clean_line,
    clean_text,
    shortened,
    web_address,
)

MAX_TITLE = 300
MAX_CAPTION = 300
MAX_SNIPPET = 400
MAX_TEXT = 200_000
"""More than any page about a work has, so that matching words never has much to do."""


def shown(text: str) -> str:
    """Return a text without the characters that nobody sees, in which a page can hide
    words from people but not from a model."""
    return "".join(one for one in text if unicodedata.category(one) != "Cf")


def line(value: object, limit: int) -> str:
    """Return a text on a single line."""
    if not isinstance(value, str):
        return ""
    # Last, because an entity can stand for such a character as well.
    return shortened(shown(clean_line(value)), limit)


def words(value: object) -> str:
    """Return a longer text with its line breaks."""
    if not isinstance(value, str):
        return ""
    return shown(clean_text(value, MAX_TEXT))


def address(value: object) -> str | None:
    """Return an address of the web, or nothing."""
    return web_address(value) if isinstance(value, str) else None


def items(value: object) -> Iterator[dict[str, Any]]:
    """Return the objects of a list, or none when it is something else."""
    if isinstance(value, list):
        yield from (one for one in value if isinstance(one, dict))
