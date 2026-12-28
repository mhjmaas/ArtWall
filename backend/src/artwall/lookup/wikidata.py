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

from artwall.core.codes import told
from artwall.lookup.exceptions import SourceError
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
    "Q15727816",  # painting series
)
"""What a result is an instance of. Add a kind here to find it too."""

ONLY_ART = "haswbstatement:" + "|".join(f"P31={kind}" for kind in KINDS_OF_ART)

CREATOR = "P170"
INCEPTION = "P571"
MOVEMENT = "P135"
GENRE = "P136"
DEPICTS = "P180"
IMAGE = "P18"
KIND = "P31"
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
    # A quote would make the kinds of art part of a phrase.
    unquoted = words.replace('"', " ")
    query = f"{unquoted} {ONLY_ART}"
    found = await fetch(
        api_address(
            api,
            action="query",
            list="search",
            srsearch=query,
            srnamespace=0,
            srlimit=MAX_WORKS,
            srprop="",
        ),
        "search",
        usable=answered,
    )
    hits = value_at(found, "query", "search")
    if not isinstance(hits, list):
        raise unexpected()
    ids = [
        title
        for hit in hits
        if isinstance(title := value_at(hit, "title"), str) and title.startswith("Q")
    ][:MAX_WORKS]
    return await works_of(fetch, sites, ids)


async def works_of(
    fetch: Fetch, sites: WikidataSites, ids: list[str]
) -> list[dict[str, Any]]:
    """Return the works of art among these items, in their order, in two requests."""
    if not ids:
        return []
    api = f"{sites.wikidata}/w/api.php"
    items = await entities_of(fetch, api, ids, "labels|claims", "details")
    works = [
        item
        for one in ids
        if isinstance(item := items.get(one), dict)
        and set(KINDS_OF_ART) & set(referred_ids(item, KIND))
    ]
    referred = unique(
        one
        for prop in (CREATOR, MOVEMENT, GENRE, DEPICTS)
        for item in works
        for one in referred_ids(item, prop)
    )[:MAX_NAMES]
    names = (
        await entities_of(fetch, api, referred, "labels", "names") if referred else {}
    )

    def named(item: dict[str, Any], prop: str) -> list[str]:
        return [label_of(names.get(one)) for one in referred_ids(item, prop)]

    return [
        {
            **own_details(item, sites),
            "artist": named(item, CREATOR),
            "style": named(item, MOVEMENT),
            "tags": [*named(item, GENRE), *named(item, DEPICTS)],
        }
        for item in works
    ]


def own_details(item: dict[str, Any], sites: WikidataSites) -> dict[str, Any]:
    """Return what a work tells itself, without the names of what it refers to."""
    return {
        "id": item.get("id"),
        "title": label_of(item),
        "names": _names(item),
        "year": _year(item),
        "picture": [
            f"{sites.commons}/wiki/Special:FilePath/{quote(file, safe='')}"
            f"?width={PICTURE_WIDTH}"
            for file in _texts(item, IMAGE)[:1]
        ],
        "link": f"{sites.wikidata}/wiki/{quote(str(item.get('id')), safe='')}",
    }


def api_address(api: str, **parameters: object) -> str:
    """Return the address of a request to the API."""
    return f"{api}?{urlencode({**parameters, 'format': 'json', 'formatversion': 2})}"


async def entities_of(
    fetch: Fetch, api: str, ids: list[str], props: str, label: str, *, keep: bool = True
) -> dict[str, Any]:
    """Return the items by their IDs, in one request. The answer is not kept for the
    next time when told so, because it can be long."""
    answer = await fetch(
        api_address(api, action="wbgetentities", ids="|".join(ids), props=props),
        label,
        usable=answered if keep else _not_kept,
    )
    entities = value_at(answer, "entities")
    if not isinstance(entities, dict):
        raise unexpected()
    return entities


def answered(answer: object) -> bool:
    """Tell whether Wikidata answered the question, rather than with an error."""
    return isinstance(answer, dict) and "error" not in answer


def _not_kept(_: object) -> bool:
    return False


def unexpected(who: str = "Wikidata") -> SourceError:
    """Tell that Wikidata, or a site like it, answered with an error, or with
    something else."""
    # They report faults of the moment in an answer that looks fine otherwise.
    return SourceError(
        "address",
        told("source-answer-unexpected", source=who),
        f"{who} did not answer as expected. Try again later.",
        temporary=True,
    )


def value_at(value: object, *path: str) -> object:
    """Return what is at a path of names, or None."""
    for name in path:
        value = value.get(name) if isinstance(value, dict) else None
    return value


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _values(item: dict[str, Any], prop: str) -> list[object]:
    """Return the values of an item's statements about a property."""
    return [
        value_at(statement, "mainsnak", "datavalue", "value")
        for statement in _list(value_at(item, "claims", prop))
    ]


def referred_ids(item: dict[str, Any], prop: str) -> list[str]:
    """Return the items that the statements refer to."""
    return [
        one
        for value in _values(item, prop)
        if isinstance(one := value_at(value, "id"), str) and one.startswith("Q")
    ]


def _texts(item: dict[str, Any], prop: str) -> list[str]:
    return [value for value in _values(item, prop) if isinstance(value, str)]


def label_of(item: object) -> str:
    """Return the label in English when there is one, or else in any language."""
    labels = value_at(item, "labels")
    if not isinstance(labels, dict):
        return ""
    preferred = [labels.get(language) for language in LANGUAGES]
    for label in [*preferred, *labels.values()]:
        if isinstance(text := value_at(label, "value"), str) and text.strip():
            return text
    return ""


def _names(item: object) -> list[str]:
    """Return the labels in every language, each once."""
    labels = value_at(item, "labels")
    texts = (
        value_at(label, "value")
        for label in (labels.values() if isinstance(labels, dict) else ())
    )
    return unique(text for text in texts if isinstance(text, str))


def _year(item: dict[str, Any]) -> list[str]:
    """Return the dates that are known to the year, such as +1888-10-00T00:00:00Z."""
    return [
        time
        for value in _values(item, INCEPTION)
        if isinstance(time := value_at(value, "time"), str)
        and isinstance(precision := value_at(value, "precision"), int)
        and precision >= YEAR_PRECISION
    ]


def unique(ids: Iterable[str]) -> list[str]:
    """Return texts, such as IDs, in their order, each once."""
    return list(dict.fromkeys(ids))
