"""Bringing the stored sources of an older Artwall to the present structure.

`docs/adr/0005-updates-keep-the-users-data.md` tells what an update has to do. A step
works on plain JSON and keeps its own copy of what it adds, so that it still does the
same when the sources that Artwall starts with change again.
"""

from __future__ import annotations

from typing import Any

from artwall.artworks.search_text import name_key
from artwall.lookup.sources.source import server_of, web_url

_MUSEUMS_OF_FIRST = ("art-institute-of-chicago", "the-met")
"""The museums that the first structure started with."""

_CLEVELAND = {
    "id": "cleveland-museum-of-art",
    "name": "Cleveland Museum of Art",
    "search_address": "https://openaccess-api.clevelandart.org/api/artworks/"
    "?q={query}&limit=10&fields=title,creators,creation_date_earliest,"
    "description,images,url",
    "results_path": "data",
    "details_address": "",
    "fields": {
        "title": "title",
        "artist": "creators[].description",
        "year": "creation_date_earliest",
        "description": "description",
        "picture": "images.web.url",
        "link": "url",
    },
}


def _with_cleveland(sources: Any) -> Any:
    """Add the Cleveland Museum of Art after the museums that Artwall started with.

    Not for a user who removed those museums or already has this one. It is off when
    those are, so that an update never asks a museum for a user who wants none.
    """
    places = [
        place for place, one in enumerate(sources) if one["id"] in _MUSEUMS_OF_FIRST
    ]
    if not places or any(map(_is_cleveland, sources)):
        return sources
    enabled = any(sources[place]["enabled"] for place in places)
    after = max(places) + 1
    return [*sources[:after], {**_CLEVELAND, "enabled": enabled}, *sources[after:]]


def _is_cleveland(source: Any) -> bool:
    """Tell whether a user added the museum, or gave its name to another source."""
    if name_key(source["name"]) == name_key(str(_CLEVELAND["name"])):
        return True
    addresses = (source["search_address"], _CLEVELAND["search_address"])
    own, clevelands = map(web_url, map(str, addresses))
    return bool(own and clevelands) and server_of(own) == server_of(clevelands)


STEPS = (_with_cleveland,)
"""The step away from each structure since the first."""
