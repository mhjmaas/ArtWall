"""What the Curator writes for the user, as plain text, and how sentences for it list
names."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from typing import Annotated

from pydantic import Field

from artwall.lookup.found_text import shortened

MAX_NOTES = 600
Notes = Annotated[
    str,
    Field(
        max_length=MAX_NOTES,
        description="For the user, in plain words: what you found, and why.",
    ),
]
Reason = Annotated[
    str,
    Field(
        max_length=200,
        description="Only when not even the closest style in the lists fits: why, in"
        " a few plain words. Artwall adds it to your notes.",
    ),
]


def plain(text: str) -> str:
    """Return text on one line, without characters that cannot be shown."""
    shown = "".join(
        " " if unicodedata.category(character) in ("Cc", "Cs") else character
        for character in text
    )
    return " ".join(shown.split())


def whole_notes(other_title: str, notes: str, why_no_style: str = "") -> str:
    """Return the notes with what Artwall adds: what it says about another title, and
    why the work has no style, which is never cut off."""
    last = f" No style: {why_no_style}" if why_no_style else ""
    return shortened(f"{other_title} {notes}".strip(), MAX_NOTES - len(last)) + last


def listed(names: Sequence[str]) -> str:
    """Return names as a sentence lists them."""
    if len(names) < 3:
        return " and ".join(names)
    return f"{', '.join(names[:-1])}, and {names[-1]}"
