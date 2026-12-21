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


@dataclass(frozen=True)
class Choices:
    """The parts to look at, and those of them to do all over again."""

    parts: frozenset[Part]
    again: frozenset[Part] = field(default_factory=frozenset)

    def as_words(self) -> list[str]:
        """Return the choices as the queue keeps them: a part, or a part to do all
        over again, as one word each."""
        return sorted({*self.parts, *(f"{_AGAIN}{part}" for part in self.again)})


# All of it, all over again: what the first run and "Curate again" do.
EVERYTHING = Choices(frozenset(PARTS), frozenset(PARTS))


def chosen(parts: Iterable[Part], *, again: bool) -> Choices:
    """Return the choices of a user: these parts, all again or only where they are
    missing."""
    parts = frozenset(parts)
    return Choices(parts, parts if again else frozenset())


def from_words(words: Collection[str]) -> Choices:
    """Return the choices that the queue kept, combined: a part to do all over
    again wins over the same part where it is missing."""
    again = {word.removeprefix(_AGAIN) for word in words if word.startswith(_AGAIN)}
    parts = {word for word in words if not word.startswith(_AGAIN)}
    return Choices(
        frozenset(part for part in PARTS if part in parts | again),
        frozenset(part for part in PARTS if part in again),
    )
