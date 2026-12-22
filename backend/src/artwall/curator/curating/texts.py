"""What the Curator writes for the user, as plain text, and how sentences for it list
names."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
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
MAX_REASON = 200
# With two reasons, so that there is room for the notes themselves.
MAX_EACH_REASON = 100
WhyNoStyle = Annotated[
    str,
    Field(
        max_length=MAX_REASON,
        description="Only when not even the closest style in the lists fits: why, in"
        " a few plain words. Artwall adds it to your notes.",
    ),
]
WhyNotTheSame = Annotated[
    str,
    Field(
        max_length=MAX_REASON,
        description="Only when Artwall recognized the work in a result, and you looked"
        " again and are sure that it is another work: why, in a few plain words, such"
        " as “The boats are on the other side”. Artwall adds it to your notes.",
    ),
]


def plain(text: str) -> str:
    """Return text on one line, without characters that cannot be shown."""
    shown = "".join(
        " " if unicodedata.category(character) in ("Cc", "Cs") else character
        for character in text
    )
    return " ".join(shown.split())


@dataclass(frozen=True)
class Added:
    """What Artwall adds after the notes of the Curator, which is never cut off."""

    recognized_in: str = ""
    """The source of a picture in which Artwall recognized the work, although the
    Curator found no match."""
    why_not_the_same: str = ""
    silent: Sequence[str] = ()
    """The sources that did not answer."""
    why_no_style: str = ""

    def sentences(self) -> list[str]:
        """Return it as the user reads it."""
        both = self.recognized_in and self.why_not_the_same and self.why_no_style
        most = MAX_EACH_REASON if both else MAX_REASON
        told = []
        if self.recognized_in:
            why = shortened(self.why_not_the_same, most)
            told.append(_recognized(self.recognized_in, why))
        if self.silent:
            told.append(_did_not_answer(self.silent))
        if self.why_no_style:
            told.append(f"No style: {shortened(self.why_no_style, most)}")
        return told


def whole_notes(other_title: str, notes: str, added: Added) -> str:
    """Return the notes with what Artwall says about another title before them, and
    what it adds after them."""
    last = "".join(f" {sentence}" for sentence in added.sentences())
    return shortened(f"{other_title} {notes}".strip(), MAX_NOTES - len(last)) + last


def _recognized(source: str, why: str) -> str:
    """Tell that Artwall and the Curator disagree, so that the user can look."""
    told = "Artwall recognized the work in a picture from"
    disagrees = (
        f"but the Curator disagrees: {why}{'' if why[-1] in '.!?…' else '.'}"
        if why
        else "but the Curator found no clear match and gave no reason."
    )
    return f"{told} {shortened(source, MAX_SOURCE_NAME)}, {disagrees}"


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
