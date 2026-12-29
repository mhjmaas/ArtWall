"""What tells an artist, an entry of the lists, or one that is only proposed apart, what
such a name lacks in a language, and what the Curator made of that."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, NamedTuple

from artwall.artworks.starter_lists import EntryType, ListName
from artwall.languages.offered import NOT_KNOWN


class ListedKey(NamedTuple):
    """An artist, or an entry of the lists."""

    list_name: EntryType
    entry_id: int


Source = Literal["suggestion", "proposal"]


class ProposedKey(NamedTuple):
    """An entry that the Curator proposes and nobody added yet, by its first name."""

    source: Source
    list_name: ListName
    name_key: str


EntryKey = ListedKey | ProposedKey


class Original(NamedTuple):
    """A text to translate."""

    text: str
    language: str
    """That of the text, which can be not known."""


@dataclass(frozen=True)
class LackingName:
    """An entry without a name in a language, or without the sentence about it."""

    key: EntryKey
    kind: EntryType
    name: str
    """The one to translate, or when only something else is missing, the one that it has
    in the language."""
    language: str
    """That of this name, which can be not known."""
    about: str = ""
    """What belongs in it, for one of the lists."""
    lacks_name: bool = True
    sentence: Original | None = None
    """What belongs in it, when that is missing too and asked for."""
    reason: Original | None = None
    """Why the Curator proposes it, likewise."""

    @property
    def is_done(self) -> bool:
        """Whether nothing of it is missing."""
        return not (self.lacks_name or self.sentence or self.reason)


@dataclass(frozen=True)
class GivenName:
    """What the Curator made of an entry in a language. None is what it did not give, or
    was not asked for."""

    of: LackingName
    name: str | None = None
    language_told: str = NOT_KNOWN
    """The language of the name that it has, when that was not known."""
    sentence: str | None = None
    reason: str | None = None
