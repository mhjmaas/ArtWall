"""What a page says and how its words fit, and what is wrong with that in another
language than English."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generic, TypeVar

from playwright.sync_api import Page

from pages.language import READ_OUT

WATCH_TYPING = """
    window.walkTyped = new WeakSet();
    addEventListener('input', ({ target }) => window.walkTyped.add(target), true);
"""
"""Runs in a page before its own scripts, so that look_at knows what was typed."""

LOOK = Path(__file__).with_name("looking.js").read_text(encoding="utf-8")

T = TypeVar("T")

_ADDRESS = re.compile(r"\w+://\S+")
_LETTER = re.compile(r"[^\W\d_]")


class ByElement(Generic[T]):
    """What was seen of the elements of a page: each by its number, and by the way to
    it."""

    def __init__(self, seen: Iterable[tuple[tuple[str, str], T]]) -> None:
        self.at = [(place, one) for place, one in seen]
        self._by_number = {number: one for (number, _), one in self.at}
        self._by_way = {way: one for (_, way), one in self.at}

    def get(self, place: tuple[str, str]) -> T | None:
        """Return what was seen of an element in another language."""
        number, way = place
        return self._by_number.get(number, self._by_way.get(way))


@dataclass(frozen=True)
class Looked:
    """What a page shows in one language, in a window of one width."""

    texts: frozenset[str]
    """Every text and every name for screen readers, also of what is not shown now."""
    values: frozenset[str]
    """What stands in its fields without being typed there."""
    cut: ByElement[str]
    """The texts that do not show as a whole."""
    buttons: ByElement[tuple[str, int]]
    """The words of each button, and on how many lines they are."""


@dataclass
class Found:
    """What was found, with the widths of the window where it is so."""

    widths: dict[str, list[int]] = field(default_factory=dict)

    def add(self, width: int, *problems: str) -> None:
        """Add what is wrong at a width."""
        for problem in problems:
            at = self.widths.setdefault(problem, [])
            if width not in at:
                at.append(width)

    def lines(self) -> list[str]:
        """Return each problem in a line of its own."""
        return [
            f"at {' and '.join(map(str, widths))}: {problem}"
            for problem, widths in self.widths.items()
        ]


def look_at(page: Page) -> Looked:
    """Read what a page says, and measure how that fits."""
    seen: dict[str, Any] = page.evaluate(LOOK, READ_OUT)
    return Looked(
        texts=frozenset(seen["texts"]),
        values=frozenset(seen["values"]),
        cut=ByElement((tuple(place), text) for place, text in seen["cut"]),
        buttons=ByElement(
            (tuple(place), (text, lines)) for place, text, lines in seen["buttons"]
        ),
    )


def _more_than(names: set[str]) -> Callable[[str], bool]:
    """Return what tells whether a text says more than these names, addresses, and
    numbers."""
    # The longest first, because a name can be a part of another one.
    known = sorted(filter(str.strip, names), key=len, reverse=True)
    either = "|".join(map(re.escape, known)) or "$^"
    pattern = re.compile(rf"(?<!\w)(?:{either})(?!\w)")
    return lambda text: bool(_LETTER.search(pattern.sub(" ", _ADDRESS.sub(" ", text))))


def problems(
    english: Looked,
    other: Looked,
    names: Iterable[str],
    same: Iterable[str],
    names_in_forms: Iterable[str] = (),
) -> list[str]:
    """Return what is wrong with a page in another language, beside the same page in
    English: words that are English still, and words that do not fit.

    The names are those of works, folders, files, and sources, which hang elsewhere in
    another language, so nobody can tell whether they fit as in English. The same words
    are those that both languages have. An open form also has names of the language that
    it was opened in.
    """
    names, same = set(names), set(same)
    says_something = _more_than(names)
    left = sorted(
        {
            *filter(_more_than(names | same), english.texts & other.texts),
            *filter(
                _more_than({*names, *same, *names_in_forms}),
                english.values & other.values,
            ),
        }
    )
    told = [f"“{text}” is the same as in English" for text in left]
    for place, text in other.cut.at:
        if english.cut.get(place) is None and says_something(text):
            told.append(f"“{text}” is cut off")
    for place, (text, lines) in other.buttons.at:
        in_english = english.buttons.get(place)
        if in_english and lines > in_english[1] and says_something(text):
            told.append(
                f"“{text}” needs {lines} lines on its button, and English"
                f" {in_english[1]}"
            )
    return told
