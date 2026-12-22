"""What the Curator writes for the user, as plain text, and how sentences for it list
names."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from typing import Annotated

from pydantic import Field

MAX_NOTES = 600
Notes = Annotated[
    str,
    Field(
        max_length=MAX_NOTES,
        description="For the user, in plain words: what you found, and why.",
    ),
]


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
