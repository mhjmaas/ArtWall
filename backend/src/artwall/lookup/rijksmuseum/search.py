"""Searching the Rijksmuseum, which Artwall knows how to read.

Its search looks for a title and for an artist, but not for words that can be either,
and finds only works that have all the words. So Artwall asks for the words as a title
and as an artist, and for the first or last few as the artist with the rest as the
title, until such a pair finds something.

The search only tells the numbers of the works, in no order that helps. The details of
each are one more request.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import chain, zip_longest
from typing import Any
from urllib.parse import urlencode

from artwall.artworks.search_text import searchable
from artwall.core.codes import told
from artwall.lookup.client import SourceClient
from artwall.lookup.each import fetch_each
from artwall.lookup.exceptions import SourceError
from artwall.lookup.rijksmuseum.works import read_work

MAX_WORKS = 10
MOST_WORDS_IN_NAME = 4
"""As in "Jacob van der Neer"."""
PAINTING = {"type": "painting"}
"""Asked for first when there are many works, because the prints and photos of a
well-known work are many more than its painting."""

_NOT_ALONE = frozenset(
    [
        "a",
        "an",
        "and",
        "at",
        "by",
        "das",
        "de",
        "del",
        "den",
        "der",
        "des",
        "die",
        "di",
        "du",
        "een",
        "el",
        "en",
        "het",
        "in",
        "la",
        "le",
        "les",
        "of",
        "on",
        "ten",
        "ter",
        "the",
        "und",
        "van",
        "vom",
        "von",
        "with",
        "zu",
        "zum",
        "zur",
    ]
)
"""What is no artist and no title without other words."""
_AROUND = " ,;:.-–—|()\"'“”‘’"


@dataclass(frozen=True)
class Page:
    """What one page of the search tells."""

    numbers: list[str]
    total: int


async def search_rijksmuseum(
    client: SourceClient, site: str, words: str
) -> list[dict[str, Any]]:
    """Return up to ten works that have the words. Raises SourceError."""
    by_artist = await _numbers(client, site, creator=words)
    by_title = await _numbers(client, site, title=words)
    by_both: list[str] = []
    # Words that are the name of an artist have no title in them.
    for artist, title in () if by_artist else pairs_in(words):
        by_both = await _numbers(client, site, creator=artist, title=title)
        if by_both:
            break
    # In turns, because the words cannot tell which of them the user meant. Only one of
    # the first two has any.
    in_turns = chain.from_iterable(zip_longest(by_artist, by_both, by_title))
    numbers = list(dict.fromkeys(filter(None, in_turns)))
    return await works_with(client, site, numbers[:MAX_WORKS])


def pairs_in(words: str) -> Iterator[tuple[str, str]]:
    """Return what can be the artist and the title among the words, with the artist
    at the end first, which is how Artwall writes them in a lookup."""
    parts = words.split()
    for count in range(1, min(MOST_WORDS_IN_NAME, len(parts) - 1) + 1):
        for artist, title in (
            (parts[-count:], parts[:-count]),
            (parts[:count], parts[count:]),
        ):
            if title[-1].lower() == "by":
                title = title[:-1]
            pair = (" ".join(artist).strip(_AROUND), " ".join(title).strip(_AROUND))
            if all(map(_says_something, pair)):
                yield pair


def _says_something(text: str) -> bool:
    words = re.findall(r"[^\W_]+", searchable(text))
    return any(word not in _NOT_ALONE and not word.isdigit() for word in words)


async def _numbers(client: SourceClient, site: str, **asked: str) -> list[str]:
    """Return the numbers of up to ten works, with paintings first if there are more."""
    page = await page_at(client, search_address(site, **asked))
    numbers = page.numbers
    if page.total > MAX_WORKS:
        paintings = await page_at(client, search_address(site, **asked, **PAINTING))
        numbers = [*paintings.numbers, *numbers]
    return list(dict.fromkeys(numbers))[:MAX_WORKS]


def search_address(site: str, **asked: str) -> str:
    """Return the address that searches for a creator, a title, or a type."""
    return f"{site}/search/collection?{urlencode(asked)}"


async def page_at(client: SourceClient, address: str) -> Page:
    """Return a page of up to 100 works. Raises SourceError."""
    answer = await client.fetch(address, "search", usable=_is_page)
    if not isinstance(answer, dict) or not _is_page(answer):
        raise SourceError(
            "address",
            told("source-answer-unexpected", source="Rijksmuseum"),
            "The Rijksmuseum did not answer as expected. Try again later.",
            temporary=True,
        )
    return Page(
        [
            number[1]
            for item in answer.get("orderedItems") or []
            if isinstance(item, dict)
            and (number := re.search(r"/(\d+)$", str(item.get("id"))))
        ],
        answer["partOf"]["totalItems"],
    )


def _is_page(answer: object) -> bool:
    """Tell whether an answer is a page of works, also when it has none."""
    whole = answer.get("partOf") if isinstance(answer, dict) else None
    return (
        isinstance(answer, dict)
        and isinstance(answer.get("orderedItems") or [], list)
        and isinstance(whole, dict)
        and isinstance(whole.get("totalItems"), int)
    )


async def works_with(
    client: SourceClient, site: str, numbers: list[str]
) -> list[dict[str, Any]]:
    """Return the works with these numbers, without those that cannot be had."""
    addresses = [f"{site}/{number}?_profile=edm-framed" for number in numbers]
    return [read_work(answer) for answer in await fetch_each(client, addresses)]
