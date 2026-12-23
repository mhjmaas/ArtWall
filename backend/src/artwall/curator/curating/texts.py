"""What the Curator writes for the user, as plain text, and how sentences for it list
names."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Annotated

from pydantic import Field, JsonValue

from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.lookup.found_text import shortened

MAX_NOTES = 600
MAX_ACCEPTED = 10_000
"""How long a text may be to be shortened at all. That is many times what any of them
holds, so a longer one comes from a model that repeats itself, and its start may tell
nothing."""
TOO_LONG = (
    f"One of your texts is much too long. Each has at most {MAX_ACCEPTED:,} characters."
    " Say it briefly, and save the details again."
)


def _about(characters: int) -> dict[str, JsonValue]:
    """Tell the model how long a text may be, which Artwall shortens when it is longer.
    A limit that Pydantic checks would refuse it, and use up the tries of the tool."""
    return {"maxLength": characters}


# Of the sources that the notes name, so that there is room for the rest.
MOST_SOURCES = 3
MAX_SOURCE_NAME = 40
Notes = Annotated[
    str,
    Field(
        json_schema_extra=_about(MAX_NOTES),
        description="For the user, in plain words: what you found, and why. Leave out"
        " which sources did not answer, because Artwall adds that itself.",
    ),
]
WEB_IS_SPENT = "The web searches for this month were used up, so this work is worth curating again."
MAX_REASON = 200
# With two reasons, so that there is room for the notes themselves.
MAX_EACH_REASON = 100
WhyNoStyle = Annotated[
    str,
    Field(
        json_schema_extra=_about(MAX_REASON),
        description="Only when not even the closest style in the lists fits: why, in"
        " a few plain words. Artwall adds it to your notes.",
    ),
]
WhyNotTheSame = Annotated[
    str,
    Field(
        json_schema_extra=_about(MAX_REASON),
        description="Only when Artwall recognized the work in a result, and you looked"
        " again and are sure that it is another work: why, in a few plain words, such"
        " as “The boats are on the other side”. Artwall adds it to your notes.",
    ),
]


WhyAnother = Annotated[
    str,
    Field(
        json_schema_extra=_about(MAX_REASON),
        description="In a few plain words, such as “Same place, other boats”.",
    ),
]
MAX_BELONGS = 300
WhatBelongs = Annotated[
    str,
    Field(
        json_schema_extra=_about(MAX_BELONGS),
        description="One sentence, as you would say it.",
    ),
]
# Where a sentence can end: not after an initial or before a small letter or a number, as
# in "J. M. W. Turner" and "c. 1885". Each run of dots is read once, because a model can
# write thousands.
_SENTENCE_ENDS = re.compile(
    r"(?<![.!?…])(?<!\b\w)[.!?…]++[”’\"')]*+(?=\s++[^\s\d])(?!\s++[a-zß-öø-ÿ])"
)
_LAST_WORD = re.compile(r"\w+\Z")
# What ends with a dot and does not end a sentence. "No." is not here, because it can be
# an answer, and before a number it ends none already.
_ABBREVIATIONS = frozenset(
    "ca cf dr etc inv jr mr mrs ms mt nr prof sr st ste vol vs".split()
)
_LONGEST_ABBREVIATION = 4


def refuse_when_endless(texts: Iterable[str | None]) -> None:
    """Refuse texts that are too long to be shortened."""
    if any(text and len(text) > MAX_ACCEPTED for text in texts):
        raise RefusedError(NOT_ACCEPTED, TOO_LONG)


def fitted(text: str, limit: int) -> str:
    """Return what fits of a text: whole sentences, or whole words when the sentences
    that fit are less than half of what does."""
    if len(text) <= limit:
        return text
    ends = [
        one.end()
        for one in _SENTENCE_ENDS.finditer(text)
        if one.end() <= limit and not _is_abbreviated(text, one.start())
    ]
    if ends and 2 * ends[-1] >= limit:
        return text[: ends[-1]]
    return shortened(text, limit) if limit > 1 else ""


def _is_abbreviated(text: str, dot: int) -> bool:
    """Tell whether the word before a dot is an abbreviation, such as "Mrs."."""
    word = _LAST_WORD.search(text[max(0, dot - _LONGEST_ABBREVIATION - 1) : dot])
    return word is not None and word[0].lower() in _ABBREVIATIONS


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

    not_confirmed: str = ""
    """That no picture confirmed the match, and why."""
    recognized_in: str = ""
    """The source of a picture in which Artwall recognized the work, although the
    Curator found no match."""
    why_not_the_same: str = ""
    silent: Sequence[str] = ()
    """The sources that did not answer."""
    why_no_style: str = ""
    web_is_spent: bool = False
    """The web was not searched, because the searches of the month are used up."""

    def sentences(self) -> list[str]:
        """Return it as the user reads it."""
        both = self.recognized_in and self.why_not_the_same and self.why_no_style
        most = MAX_EACH_REASON if both else MAX_REASON
        told = [self.not_confirmed] if self.not_confirmed else []
        if self.recognized_in:
            why = fitted(self.why_not_the_same, most)
            told.append(_recognized(self.recognized_in, why))
        if self.silent:
            told.append(_did_not_answer(self.silent))
        if self.web_is_spent:
            told.append(WEB_IS_SPENT)
        if self.why_no_style:
            told.append(f"No style: {fitted(self.why_no_style, most)}")
        return told


def whole_notes(other_title: str, notes: str, added: Added) -> str:
    """Return the notes with what Artwall says about another title before them, and
    what it adds after them. Only the notes themselves are shortened."""
    around = [other_title, *added.sentences()]
    room = MAX_NOTES - sum(len(text) + 1 for text in around if text)
    texts = [other_title, fitted(notes, room), *added.sentences()]
    return " ".join(text for text in texts if text)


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
