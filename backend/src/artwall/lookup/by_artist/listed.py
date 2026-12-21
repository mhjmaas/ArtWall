"""What a source answers when it is asked for the works of an artist."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from artwall.artworks.search_text import searchable
from artwall.core.text import tidy_name

MAX_WORKS = 2_000
"""How many works by one artist are listed. More do not fit in a task."""


@dataclass(frozen=True)
class Listed:
    """The works that were listed, as the source has them."""

    works: Sequence[Any]
    total: int | None
    """How many works there are, or None when the source does not tell."""

    @property
    def complete(self) -> bool:
        """Whether these are all the works."""
        return self.total is not None and len(self.works) >= self.total


NOTHING = Listed((), 0)


def same_artist(one: str | None, other: str | None) -> bool:
    """Tell whether two names are of the same artist, whatever their letter case,
    spaces, and accents."""
    return bool(one and other) and artist_key(one or "") == artist_key(other or "")


def artist_key(name: str) -> str:
    """Return what the spellings of an artist's name have in common."""
    return searchable(tidy_name(name))
