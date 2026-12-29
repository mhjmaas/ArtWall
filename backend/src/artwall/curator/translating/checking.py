"""What Artwall checks of a translation before it keeps it. What it cannot tell, such as
whether a sentence was added or a meaning was turned around, only a reader can."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache
from typing import Literal

from artwall.curator.texts import MAX_ACCEPTED, plain
from artwall.curator.writing import as_written, called, named
from artwall.languages.lengths import differs_in_length
from artwall.languages.offered import ENGLISH, OFFERED
from artwall.languages.quotation_marks import without_quoted
from artwall.languages.telling import Stray, stray_in
from artwall.languages.words.together import WORDS, any_of
from artwall.languages.years import tells_of_many_years, wrong_years

Check = Literal["empty", "markup", "about the task", "language", "length", "years"]
_EMPTY = "It has no text in it."
_ABOUT_THE_TASK = (
    "It tells about the translation. Give the translated text and nothing else."
)
_MARKUP = "It has JSON or markup in it. Give the translated text and nothing else."
_LANGUAGE = "It is not all in {language}: {where}. Translate all of it."
_TOO_LONG = (
    "It is much longer than the original. Say exactly the same, and add nothing."
)
_TOO_SHORT = (
    "It is much shorter than the original. Say exactly the same, and leave nothing out."
)
_YEARS_MISSING = "It lacks {years}, which the original has."
_YEARS_ADDED = "It has {years}, which the original does not have."
# What a model leaves of its own way to call a tool, in any quotation marks.
_LEFT_OF_A_CALL = re.compile(
    r"[{\[]\s{0,9}[{\"'“”„]\s{0,9}\w{1,30}[\"'“”]\s{0,9}:"
    r"|[\"“”]\w{1,30}[\"“”]:\s{0,9}[\"“”]|</?\w{1,30}(?:=\w{1,30})?>"
)
# Bold, italic, code, a heading, a link, and an item of a list, as Markdown has them.
_MARKDOWN = re.compile(
    r"(?<![*\w])\*{1,3}[^\s*][^*\n]{0,300}\*|(?<!\w)__[^\s_][^_\n]{0,300}__|`"
    r"|^\s{0,3}#{1,6}\s|^\s{0,3}[-*]\s|\]\(",
    re.MULTILINE,
)
_NO_ANSWER = frozenset(
    ["null", "none", "nil", "nan", "n/a", "na", "undefined", "empty"]
)
"""What a program says in place of nothing."""
# How far a sentence that announces something goes: up to its colon, or its end.
_OPENING = re.compile(r"[^.:!?\n]{0,200}[.:!?\n]?")
_LAST_SENTENCE = 200


@dataclass(frozen=True)
class Refusal:
    """Why a translation is not kept."""

    check: Check
    why: str
    """In words for the model, which can correct it."""


@dataclass(frozen=True)
class Checked:
    """A translation that was looked at."""

    text: str
    """As it would be kept, with the quotation marks of its language."""
    refusal: Refusal | None = None


def checked(original: str, given: str, made_from: str, language: str) -> Checked:
    """Look at the translation of a description, the notes, or a sentence. It takes a
    moment for a long one, so call it in a thread."""
    text = as_written(plain_lines(given[:MAX_ACCEPTED]), language)
    if len(given) > MAX_ACCEPTED:
        return Checked(text, Refusal("length", _TOO_LONG))
    return Checked(text, _wrong_with(original, text, made_from, language))


def plain_lines(text: str) -> str:
    """Return a text without characters that cannot be shown, and with its
    paragraphs."""
    paragraphs = (plain(one) for one in text.splitlines())
    return "\n".join(one for one in paragraphs if one)


def _wrong_with(
    original: str, text: str, made_from: str, language: str
) -> Refusal | None:
    if is_no_answer(text):
        return Refusal("empty", _EMPTY)
    if any(
        one.search(text) and not one.search(original)
        for one in (_LEFT_OF_A_CALL, _MARKDOWN)
    ):
        return Refusal("markup", _MARKUP)
    if tells_about_the_task(original, text, language):
        return Refusal("about the task", _ABOUT_THE_TASK)
    stray = stray_in(text, language)
    if stray and not _has_too(original, stray, made_from):
        where = named([("The text", stray)])
        return Refusal(
            "language", _LANGUAGE.format(language=called(language), where=where)
        )
    writes_out = tells_of_many_years(original, made_from)
    if differs_in_length(original, text, writes_years_out=writes_out):
        is_long = len(text) > len(original)
        return Refusal("length", _TOO_LONG if is_long else _TOO_SHORT)
    years = wrong_years(original, text, made_from, language)
    if years == ([], []):
        return None
    why = [
        line.format(years=", ".join(map(str, those)))
        for line, those in (
            (_YEARS_MISSING, years.missing),
            (_YEARS_ADDED, years.added),
        )
        if those
    ]
    return Refusal("years", " ".join(why))


def is_no_answer(text: str) -> bool:
    """Tell whether a text has nothing in it to keep: no letter, or only the word of a
    program for nothing."""
    has_letter = any(map(str.isalpha, text))
    return not has_letter or text.strip(" .\"'“”‘’()[]<>").lower() in _NO_ANSWER


def _has_too(original: str, stray: Stray, made_from: str) -> bool:
    """Tell whether the original has words in the same third language, such as an
    inscription, which stay as they are."""
    if stray.language == made_from or not stray.sentence:
        return False
    theirs = stray_in(original, made_from)
    return theirs is not None and theirs.language == stray.language


def tells_about_the_task(original: str, text: str, language: str) -> bool:
    """Tell whether a text announces that it is a translation, or says that it cannot be
    translated, at its start or its end. An original that has such a word itself, as in
    "I translated the title", says it about something else."""
    words = _words_of(language)
    if any(one.search(original) for one in _translating_in_all()):
        return False
    if words.label.match(text) and not words.label.match(original):
        return True
    text = without_quoted(text)
    opening = _OPENING.match(text)
    start = opening[0] if opening else ""
    if words.translating.search(start) and (
        start.endswith(":") or words.announcing.match(start)
    ):
        return True
    end = text[-_LAST_SENTENCE:].rstrip()
    end = re.split(r"(?<=[.!?])\s", end)[-1]
    is_aside = end[:1] in ("(", "[", "*") or words.announcing.match(end) is not None
    return is_aside and words.translating.search(end) is not None


@dataclass(frozen=True)
class _Words:
    translating: re.Pattern[str]
    announcing: re.Pattern[str]
    label: re.Pattern[str]
    """The name of the language before a text, as in "Dutch: …"."""


@cache
def _words_of(language: str) -> _Words:
    """Return the words of a language and of English, in which the model is asked."""
    both = [
        writing
        for one in {language, ENGLISH}
        if (writing := WORDS[one].writing) is not None
    ]
    translating = any_of(*(one.translating for one in both))
    announcing = any_of(*(one.announcing for one in both))
    names = any_of(called(language), OFFERED[language], language)
    return _Words(
        re.compile(rf"(?<!\w)(?:{translating})(?!\w)", re.IGNORECASE),
        re.compile(rf"\W{{0,3}}(?:{announcing})(?!\w)", re.IGNORECASE),
        re.compile(rf"\W{{0,3}}(?:{names})\W{{0,3}}:", re.IGNORECASE),
    )


def _translating_in_all() -> list[re.Pattern[str]]:
    return [_words_of(code).translating for code, one in WORDS.items() if one.writing]
