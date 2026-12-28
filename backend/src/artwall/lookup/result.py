"""What a source answers about one artwork."""

from __future__ import annotations

from dataclasses import dataclass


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
    details_id: str | None = None
    """What to ask its other details by, when the search did not ask for them."""
    wikidata_id: str | None = None
    """The item of the work in Wikidata, when the source tells it."""
    picture_not_shared: bool = False
    """Whether the source keeps the picture to its own page, because of its rights."""
