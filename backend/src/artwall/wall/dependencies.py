"""What the routes of the wall read from a request."""

from __future__ import annotations

from typing import Annotated

from fastapi import Query

from artwall.artworks.record import ArtworkKind, StatusFilter
from artwall.catalog.filters.active import ActiveFilters
from artwall.languages.asked import AskedLanguage


def active_filters(
    q: str = Query(""),
    folder: Annotated[list[str] | None, Query()] = None,
    collection: Annotated[list[str] | None, Query()] = None,
    artist: Annotated[list[str] | None, Query()] = None,
    year: Annotated[list[str] | None, Query()] = None,
    tag: Annotated[list[str] | None, Query()] = None,
    style: Annotated[list[str] | None, Query()] = None,
    kind: Annotated[list[ArtworkKind] | None, Query()] = None,
    status: Annotated[list[StatusFilter] | None, Query()] = None,
    favorite: bool | None = Query(None),
    title: str = Query(""),
    untranslated: Annotated[AskedLanguage | None, Query()] = None,
) -> ActiveFilters:
    """Read the search and the filters, which every result set request shares."""
    return ActiveFilters(
        query=q,
        folders=folder or [],
        collections=collection or [],
        artists=artist or [],
        years=year or [],
        tags=tag or [],
        styles=style or [],
        kinds=kind or [],
        statuses=status or [],
        favorite=favorite,
        title=title,
        untranslated=untranslated,
    )
