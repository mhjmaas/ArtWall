"""What a source answers about one artwork."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TypedDict


class NamedArtist(TypedDict):
    """An artist of a work, as the readers of a source that marks languages tell one."""

    id: str | None
    """The item in Wikidata, when the source tells it."""
    names: Mapping[str, str]
    """By language, the one that shows first."""


@dataclass(frozen=True)
class SourceResult:
    """What a source tells about an artwork that may be the right one."""

    title: str | None
    artist: str | None
    year: int | None
    style: str | None
    description: str | None
    tags: tuple[str, ...]
    picture: str | None
    """The address of a picture to recognize it by."""
    link: str | None
    """The page about it, for people."""
    names: tuple[str, ...] = ()
    """Its titles in every language, when the source tells them."""
    titles: Mapping[str, str] = field(default_factory=dict)
    """Its titles by language, as far as the source marks that, the one that it shows
    first. in_languages.py tells which of them a work keeps."""
    descriptions: Mapping[str, str] = field(default_factory=dict)
    """Its descriptions by language, likewise."""
    artist_names: Mapping[str, str] = field(default_factory=dict)
    """The names of its artist by language, likewise."""
    artist_id: str | None = None
    """The item of its artist in Wikidata, when the source tells it."""
    details_id: str | None = None
    """What to ask its other details by, when the search did not ask for them."""
    wikidata_id: str | None = None
    """The item of the work in Wikidata, when the source tells it."""
    picture_not_shared: bool = False
    """Whether the source keeps the picture to its own page, because of its rights."""

    @property
    def every_title(self) -> tuple[str, ...]:
        """All that the source calls the work, the title that it shows first."""
        every = (self.title, *self.names, *self.titles.values())
        return tuple(dict.fromkeys(filter(None, every)))

    @property
    def every_artist_name(self) -> tuple[str, ...]:
        """All that it calls the artist, likewise."""
        every = (self.artist, *self.artist_names.values())
        return tuple(dict.fromkeys(filter(None, every)))
