"""Searching Wikidata, which Artwall knows how to read: three requests at most.

1. The full-text search finds items whose labels, in any language, or descriptions
   have the words, limited to kinds of art.
2. One request has the details of all of them.
3. One more has the names of what the details refer to: artists, movements, genres,
   and what a work depicts.

What is found becomes a record with the fields of the built-in source's mapping, so
that it is read and cleaned like the answer of any other source.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Protocol
from urllib.parse import quote, urlencode

from artwall.lookup.client import SourceError
from artwall.lookup.source import WikidataSites

MAX_WORKS = 5
MAX_NAMES = 50
"""As many items as Wikidata answers for in one request."""
PICTURE_WIDTH = 500
"""One of the widths that Commons keeps ready, at most 843 as for other sources."""
YEAR_PRECISION = 9
"""A date that is known to the year or better. A decade is no year."""

KINDS_OF_ART = (
    "Q3305213",  # painting
    "Q11060274",  # print
    "Q18761202",  # woodblock print
    "Q93184",  # drawing
    "Q838948",  # work of art
)
"""What a result is an instance of. Add a kind here to find it too."""

CREATOR = "P170"
INCEPTION = "P571"
MOVEMENT = "P135"
GENRE = "P136"
DEPICTS = "P180"
IMAGE = "P18"
LANGUAGES = ("en", "mul")
"""For titles and names, before any other language that an item has."""


class Fetch(Protocol):
    """Returns the JSON at an address, in the turn and manner of the source, and
    keeps it for the next time when it is usable."""

    async def __call__(
        self, address: str, label: str, *, usable: Callable[[object], bool]
    ) -> object: ...


async def search_wikidata(
    fetch: Fetch, sites: WikidataSites, words: str
) -> list[dict[str, Any]]:
    """Return up to five works of art that have the words, in Wikidata's order.

    The requests hold the words and nothing else about the artwork.
    """
    api = f"{sites.wikidata}/w/api.php"
    statements = "|".join(f"P31={kind}" for kind in KINDS_OF_ART)
    # A quote would make the kinds of art part of a phrase.
    unquoted = words.replace('"', " ")
    query = f"{unquoted} haswbstatement:{statements}"
    found = await fetch(
        _address(
            api,
            action="query",
            list="search",
            srsearch=query,
            srnamespace=0,
            srlimit=MAX_WORKS,
            srprop="",
        ),
        "search",
        usable=_answered,
    )
    hits = _at(found, "query", "search")
    if not isinstance(hits, list):
        raise _unexpected()
    ids = [
        title
        for hit in hits
        if isinstance(title := _at(hit, "title"), str) and title.startswith("Q")
    ][:MAX_WORKS]
    if not ids:
        return []
    items = await _entities(fetch, api, ids, "labels|claims", "details")
    works = [item for one in ids if isinstance(item := items.get(one), dict)]
    referred = _unique(
        one
        for prop in (CREATOR, MOVEMENT, GENRE, DEPICTS)
        for item in works
        for one in _ids(item, prop)
    )[:MAX_NAMES]
    names = await _entities(fetch, api, referred, "labels", "names") if referred else {}

    def named(item: dict[str, Any], prop: str) -> list[str]:
        return [_label(names.get(one)) for one in _ids(item, prop)]

    return [
        {
            "id": item.get("id"),
            "title": _label(item),
            "artist": named(item, CREATOR),
            "year": _year(item),
            "style": named(item, MOVEMENT),
            "tags": [*named(item, GENRE), *named(item, DEPICTS)],
            "picture": [
                f"{sites.commons}/wiki/Special:FilePath/{quote(file, safe='')}"
                f"?width={PICTURE_WIDTH}"
                for file in _texts(item, IMAGE)[:1]
            ],
            "link": f"{sites.wikidata}/wiki/{quote(str(item.get('id')), safe='')}",
        }
        for item in works
    ]


def _address(api: str, **parameters: object) -> str:
    return f"{api}?{urlencode({**parameters, 'format': 'json', 'formatversion': 2})}"


async def _entities(
    fetch: Fetch, api: str, ids: list[str], props: str, label: str
) -> dict[str, Any]:
    """Return the items by their IDs, in one request."""
    answer = await fetch(
        _address(api, action="wbgetentities", ids="|".join(ids), props=props),
        label,
        usable=_answered,
    )
    entities = _at(answer, "entities")
    if not isinstance(entities, dict):
        raise _unexpected()
    return entities


def _answered(answer: object) -> bool:
    """Tell whether Wikidata answered the question, rather than with an error."""
    return isinstance(answer, dict) and "error" not in answer


def _unexpected() -> SourceError:
    """Tell that Wikidata answered with an error, or with something else."""
    return SourceError(
        "address", "Wikidata did not answer as expected. Try again later."
    )


def _at(value: object, *path: str) -> object:
    for name in path:
        value = value.get(name) if isinstance(value, dict) else None
    return value


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _values(item: dict[str, Any], prop: str) -> list[object]:
    """Return the values of an item's statements about a property."""
    return [
        _at(statement, "mainsnak", "datavalue", "value")
        for statement in _list(_at(item, "claims", prop))
    ]


def _ids(item: dict[str, Any], prop: str) -> list[str]:
    """Return the items that the statements refer to."""
    return [
        one
        for value in _values(item, prop)
        if isinstance(one := _at(value, "id"), str) and one.startswith("Q")
    ]


def _texts(item: dict[str, Any], prop: str) -> list[str]:
    return [value for value in _values(item, prop) if isinstance(value, str)]


def _label(item: object) -> str:
    """Return the label in English when there is one, or else in any language."""
    labels = _at(item, "labels")
    if not isinstance(labels, dict):
        return ""
    preferred = [labels.get(language) for language in LANGUAGES]
    for label in [*preferred, *labels.values()]:
        if isinstance(text := _at(label, "value"), str) and text.strip():
            return text
    return ""


def _year(item: dict[str, Any]) -> list[str]:
    """Return the dates that are known to the year, such as +1888-10-00T00:00:00Z."""
    return [
        time
        for value in _values(item, INCEPTION)
        if isinstance(time := _at(value, "time"), str)
        and isinstance(precision := _at(value, "precision"), int)
        and precision >= YEAR_PRECISION
    ]


def _unique(ids: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(ids))
