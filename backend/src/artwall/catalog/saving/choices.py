"""What the Curator is to look at when it curates a work: the parts of the work,
and of those, which it does all over again rather than only where they are
missing."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from typing import Literal, get_args

# The details from the sources are the title, artist, year, and description.
Part = Literal["details", "style", "tags", "collections"]
PARTS: tuple[Part, ...] = get_args(Part)
_AGAIN = "again:"
# An Artwall that does not know this word passes over it and does the part all over
# again, so it is no other structure of the catalog.
_KEEPS_FOUND = "keeps-found:"


@dataclass(frozen=True)
class Choices:
    """The parts to look at, and those of them to do all over again."""

    parts: frozenset[Part]
    again: frozenset[Part] = field(default_factory=frozenset)
    keeps_found: frozenset[Part] = field(default_factory=frozenset)
    """Those of them where a value that a user took from a source stays, because nobody
    asked to look at the work again."""

    @property
    def is_everything(self) -> bool:
        """Tell whether it looks at all parts, all over again."""
        return self.again >= frozenset(PARTS)

    def only(self, parts: Collection[Part]) -> Choices:
        """Return the choices for some of the parts."""
        return Choices(
            self.parts & frozenset(parts),
            self.again & frozenset(parts),
            self.keeps_found & frozenset(parts),
        )

    def combined_with(self, other: Choices) -> Choices:
        """Return what both ask for together. All over again wins."""
        asked_again = (self.again - self.keeps_found) | (
            other.again - other.keeps_found
        )
        return Choices(
            self.parts | other.parts,
            self.again | other.again,
            (self.keeps_found | other.keeps_found) - asked_again,
        )

    def as_words(self) -> list[str]:
        """Return the choices as the queue keeps them: a part, or a part to do all
        over again, as one word each."""
        return sorted(
            {
                *self.parts,
                *(f"{_AGAIN}{part}" for part in self.again),
                *(f"{_KEEPS_FOUND}{part}" for part in self.keeps_found),
            }
        )


# All of it, all over again: what the first run and "Curate again" do.
EVERYTHING = Choices(frozenset(PARTS), frozenset(PARTS))
# The same for new art with values that a user took from a source while adding it.
FIRST_LOOK = Choices(frozenset(PARTS), frozenset(PARTS), frozenset(PARTS))


def chosen(parts: Iterable[Part], *, again: bool) -> Choices:
    """Return the choices of a user: these parts, all again or only where they are
    missing."""
    parts = frozenset(parts)
    return Choices(parts, parts if again else frozenset())


def from_words(words: Collection[str]) -> Choices:
    """Return the choices that the queue kept, combined: a part to do all over
    again wins over the same part where it is missing."""
    again = {word.removeprefix(_AGAIN) for word in words if word.startswith(_AGAIN)}
    keeps_found = {
        word.removeprefix(_KEEPS_FOUND)
        for word in words
        if word.startswith(_KEEPS_FOUND)
    }
    return Choices(
        frozenset(part for part in PARTS if part in {*words, *again}),
        frozenset(part for part in PARTS if part in again),
        frozenset(part for part in PARTS if part in keeps_found),
    )
