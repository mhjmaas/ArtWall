"""Reading the items of Wikidata: works of art, and what they refer to."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from urllib.parse import quote

from artwall.lookup.source import WikidataSites
from artwall.lookup.wikidata.asking import value_at

PICTURE_WIDTH = 500
"""One of the widths that Commons keeps ready, at most 843 as for other sources."""
YEAR_PRECISION = 9
"""A date that is known to the year or better. A decade is no year."""

CREATOR = "P170"
INCEPTION = "P571"
MOVEMENT = "P135"
GENRE = "P136"
DEPICTS = "P180"
IMAGE = "P18"
KIND = "P31"
LANGUAGES = ("en", "mul")
"""For titles and names, before any other language that an item has."""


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
