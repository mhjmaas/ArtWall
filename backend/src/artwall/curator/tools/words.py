"""The words and the names that the model searches for.

Their limits are told in words, and checked by hand: Code Mode shows only the words, and
a limit that Pydantic checks would use up the tries of the tool.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field, JsonValue

from artwall.core.codes import told
from artwall.curator.exceptions import CouldNotError
from artwall.curator.steps import CouldNot, Why
from artwall.lookup.results.found_text import shortened

MAX_WORDS = 200
NO_WORDS = Why(told("no-words"), "There are no words to look for.")
_LENGTH: dict[str, JsonValue] = {"minLength": 1, "maxLength": MAX_WORDS}
_AT_MOST = f"At most {MAX_WORDS} characters: Artwall leaves out the rest."
Words = Annotated[
    str,
    Field(
        json_schema_extra=_LENGTH,
        description=f"What to search for. {_AT_MOST}",
    ),
]
Artist = Annotated[
    str,
    Field(
        json_schema_extra=_LENGTH,
        description=f"The artist’s full name. {_AT_MOST}",
    ),
]


def fitting(words: str) -> str:
    """Return as many whole words as a source gets."""
    return shortened(words, MAX_WORDS).removesuffix("…")


def usable(words: str, could_not: CouldNot) -> str:
    """Return the words that a tool was given, as far as they fit, or refuse when there
    are none."""
    if not words.strip():
        raise CouldNotError(could_not, NO_WORDS)
    return fitting(words)
