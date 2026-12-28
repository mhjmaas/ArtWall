"""Texts of the Curator as plain text that is short enough, and how sentences for it
list names."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from artwall.core.sentences import sentence_ends
from artwall.lookup.results.found_text import shortened

MAX_REASON = 200
"""How long a reason may be, such as why a result is another work."""
MAX_ACCEPTED = 10_000
"""How long a text may be to be shortened at all. That is many times what any of them
holds, so a longer one comes from a model that repeats itself, and its start may tell
nothing."""
MAX_SOURCE_NAME = 40
"""How much the notes tell of the name of a source."""


def fitted(text: str, limit: int) -> str:
    """Return what fits of a text: whole sentences, or whole words when the sentences
    that fit are less than half of what does."""
    if len(text) <= limit:
        return text
    ends = [end for end in sentence_ends(text) if end <= limit]
    if ends and 2 * ends[-1] >= limit:
        return text[: ends[-1]]
    return shortened(text, limit) if limit > 1 else ""


def plain(text: str) -> str:
    """Return text on one line, without characters that cannot be shown."""
    shown = "".join(
        " " if unicodedata.category(character) in ("Cc", "Cs") else character
        for character in text
    )
    return " ".join(shown.split())


def listed(names: Sequence[str]) -> str:
    """Return names as a sentence lists them."""
    if len(names) < 3:
        return " and ".join(names)
    return f"{', '.join(names[:-1])}, and {names[-1]}"
