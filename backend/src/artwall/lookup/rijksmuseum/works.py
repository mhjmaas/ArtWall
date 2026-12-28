"""Reading how the Rijksmuseum tells about a work, in the Europeana Data Model.

It has most texts in English and Dutch, but many lesser-known works only have Dutch
ones. Checked with its answers on 2026-12-23. https://data.rijksmuseum.nl/docs/

It names the artist of a work that is only attributed to them like any other, so
Artwall cannot tell the difference.
"""

from __future__ import annotations

import re
from typing import Any

from artwall.artworks.search_text import name_key
from artwall.languages.offered import NOT_KNOWN, main_part
from artwall.lookup.result import NamedArtist

PICTURE_EDGE = 843
"""As large as the pictures of other sources. The whole ones can be many megabytes."""
MOST_YEARS = 10
"""Of a longer time, such as 1860 - 1912, the first year is not that of the work."""
MOST_WORDS_IN_TAG = 4
"""What a work shows can be a whole sentence, which is no tag."""

_LANGUAGES = ("en", "", "nl")
"""In this order, with "" for a text that does not tell its language."""
_SKOS = "http://www.w3.org/2004/02/skos/core#"
_NOBODY = frozenset(("anonymous", "anoniem", "unknown", "onbekend"))
_SOMEBODY = "historical persons"
"""Said of most portraits, next to the name."""
_WHOLE_PICTURE = "/full/max/"
_DUTCH_PAGE = "/nl/collectie/object/"
_ENGLISH_PAGE = "/en/collection/object/"
_FIRST_OF_NAME = re.compile(r"\s*\(I\)$")
"""Only the museum adds this, as in "Utagawa Hiroshige (I)". A second one of the same
name keeps the number, because that is somebody else."""


def read_work(answer: dict[str, Any]) -> dict[str, Any]:
    """Return a work with the fields of the source's mapping. What is not as expected
    is left out."""
    work = answer.get("aggregatedCHO")
    work = work if isinstance(work, dict) else {}
    titles, others = _texts(work.get("title")), _texts(work.get("alternative"))
    descriptions = _texts(work.get("description"))
    creators = [one for one in _list(work.get("creator")) if _names_of(one)]
    artists = [_names_of(one) for one in creators]
    return {
        "title": _best(titles),
        "titles": _by_language(titles),
        "names": [text for texts in (titles, others) for _, text in texts],
        "artist": [names[0] for names in artists],
        "artists": [
            NamedArtist(id=None, names=_by_language(_called(one))) for one in creators
        ],
        "every_artist_name": [name for names in artists for name in names],
        "year": _year(_best(_texts(work.get("created")))),
        "description": _best(descriptions),
        "descriptions": _by_language(descriptions),
        "tags": [
            tag for one in _list(work.get("subject")) if (tag := _tag_of(one)) != ""
        ],
        "picture": _address(answer.get("isShownBy")).replace(
            _WHOLE_PICTURE, f"/full/!{PICTURE_EDGE},{PICTURE_EDGE}/"
        ),
        "link": _address(answer.get("isShownAt")).replace(_DUTCH_PAGE, _ENGLISH_PAGE),
    }


def _names_of(creator: object) -> list[str]:
    """Return the name of an artist, with other spellings of it after that. None for
    an artist whom nobody knows."""
    names = _texts(_labels(creator, "prefLabel"))
    name = _best(_called(creator))
    if not name or name_key(name) in _NOBODY:
        return []
    others = [text for _, text in (*names, *_texts(_labels(creator, "altLabel")))]
    return [name, *others]


def _called(creator: object) -> list[tuple[str, str]]:
    """Return the name of an artist in each language."""
    return [
        (language, _FIRST_OF_NAME.sub("", name))
        for language, name in _texts(_labels(creator, "prefLabel"))
    ]


def _tag_of(subject: object) -> str:
    """Return who or what a work shows, or nothing when that is not fit for a tag.

    The museum describes it with Iconclass, as in "dog", "bread, loaf", "head-gear:
    turban", "weapons (+ war)", and "historical persons - BB - woman".
    """
    is_person = isinstance(subject, dict) and subject.get("type") == "edm:Agent"
    texts = _texts(_labels(subject, "prefLabel"))
    if is_person:
        return _best(texts)
    label = next((text for language, text in texts if language == "en"), "")
    if " - " in label or ";" in label or label == _SOMEBODY:
        return ""
    plain = re.sub(r"\s*\([^()]*\)", "", label)
    # The last part is the most exact, and of other words for it one is enough.
    tag = re.split(r",| ~ ", plain.rpartition(": ")[2])[0].strip()
    return tag if len(tag.split()) <= MOST_WORDS_IN_TAG else ""


def _year(text: str) -> str:
    """Return when a work was made, or nothing when that is a long time."""
    years = [int(year) for year in re.findall(r"(?<!\d)\d{3,4}(?!\d)", text)]
    return "" if years and max(years) - min(years) > MOST_YEARS else text


def _labels(thing: object, kind: str) -> object:
    return thing.get(_SKOS + kind) if isinstance(thing, dict) else None


def _address(thing: object) -> str:
    """Return the address of a thing, which is either only that or has more."""
    address = thing.get("id") if isinstance(thing, dict) else thing
    return address if isinstance(address, str) else ""


def _best(texts: list[tuple[str, str]]) -> str:
    """Return the text in the first language that there is."""
    for wanted in _LANGUAGES:
        for language, text in texts:
            if language == wanted:
                return text
    return ""


def _by_language(texts: list[tuple[str, str]]) -> dict[str, str]:
    """Return the first text in each language, the one that is best first."""
    found: dict[str, str] = {}
    for wanted in (*_LANGUAGES, *(language for language, _ in texts)):
        for language, text in texts:
            if language == wanted:
                found.setdefault(main_part(language) or NOT_KNOWN, text)
    return found


def _texts(value: object) -> list[tuple[str, str]]:
    """Return every text with its language. JSON-LD writes them in several ways: as
    {"en": "…"}, as {"@language": "en", "@value": "…"}, as only the text, and as lists
    of those."""
    if isinstance(value, str):
        return [("", value)]
    if isinstance(value, list):
        return [found for one in value for found in _texts(one)]
    if not isinstance(value, dict):
        return []
    if "@value" in value:
        text, language = value["@value"], value.get("@language")
        known = language if isinstance(language, str) else ""
        return [(known, text)] if isinstance(text, str) else []
    return [
        (language, text)
        for language, texts in value.items()
        for text in _list(texts)
        if isinstance(text, str)
    ]


def _list(value: object) -> list[object]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]
