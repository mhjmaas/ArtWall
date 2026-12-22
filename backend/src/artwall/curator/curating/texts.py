"""What the Curator writes for the user, as plain text, and how sentences for it list
names."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from typing import Annotated

from pydantic import Field

from artwall.lookup.found_text import shortened

MAX_NOTES = 600
# Of the sources that the notes name, so that there is room for the rest.
MOST_SOURCES = 3
MAX_SOURCE_NAME = 40
Notes = Annotated[
    str,
    Field(
        max_length=MAX_NOTES,
        description="For the user, in plain words: what you found, and why. Leave out"
        " which sources did not answer, because Artwall adds that itself.",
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


def whole_notes(
    other_title: str,
    notes: str,
    why_no_style: str = "",
    silent: Sequence[str] = (),
) -> str:
    """Return the notes with what Artwall adds: what it says about another title, and
    what is never cut off, which is which sources did not answer, and why the work has
    no style."""
    last = f" {_did_not_answer(silent)}" if silent else ""
    last += f" No style: {why_no_style}" if why_no_style else ""
    return shortened(f"{other_title} {notes}".strip(), MAX_NOTES - len(last)) + last


def _did_not_answer(sources: Sequence[str]) -> str:
    """Tell that the work can be worth another run, briefly however many sources there
    are and whatever they are called."""
    names = [shortened(name, MAX_SOURCE_NAME) for name in sources[:MOST_SOURCES]]
    if len(sources) > MOST_SOURCES:
        names.append("others")
    return f"{listed(names)} did not answer, so this work is worth curating again."


def listed(names: Sequence[str]) -> str:
    """Return names as a sentence lists them."""
    if len(names) < 3:
        return " and ".join(names)
    return f"{', '.join(names[:-1])}, and {names[-1]}"
