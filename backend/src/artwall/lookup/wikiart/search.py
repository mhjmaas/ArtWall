"""Searching WikiArt, which Artwall knows how to read: three requests at most.

1. The search finds works by the words in their title and artist. It knows no style
   and no page.
2. One request for each of the two closest results has the rest. Another result gets
   it when somebody chooses that one, because WikiArt answers only 400 times an hour.

What is found becomes a record with the fields of the source's mapping, so that it is
read and cleaned like the answer of any other source.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from typing import Any, Protocol, TypeGuard
from urllib.parse import quote, urlencode

from artwall.artworks.search_text import name_key
from artwall.core.codes import told
from artwall.lookup.exceptions import SourceError

MAX_WORKS = 10
MAX_DETAILED = 2
"""How many results get their details at once."""
# The markup in descriptions, such as [i]…[/i] and [url href=…]…[/url]. Other words
# in brackets, such as [sic], are part of the text.
_MARKUP = re.compile(
    r"\[/?(?:i|b|u|s|url|p|br|quote|list|li|\*|size|color|center|h[1-6]|sup|sub)"
    r"(?:[ =][^\]]*)?\]",
    re.IGNORECASE,
)


class Fetch(Protocol):
    """Returns the JSON at an address, in the turn and manner of the source, and
    keeps it for the next time when it is usable."""

    async def __call__(
        self, address: str, label: str, *, usable: Callable[[object], bool]
    ) -> object: ...


async def search_wikiart(fetch: Fetch, site: str, words: str) -> list[dict[str, Any]]:
    """Return up to ten works, those that are closest to the words first. The first
    two have their details, unless those cannot be had now."""
    answer = await fetch(
        api_address(site, "PaintingSearch", term=words), "search", usable=has_works
    )
    works = works_in(answer)
    closest = sorted(works, key=lambda work: _distance(words, work))[:MAX_WORKS]

    async def detailed(work: dict[str, Any]) -> dict[str, Any]:
        found = found_work(work)
        try:
            return {**found, **await wikiart_details(fetch, site, work["id"])}
        except SourceError:
            # It still is a result to recognize, and choosing it asks again.
            return found

    return [
        *await asyncio.gather(*map(detailed, closest[:MAX_DETAILED])),
        *map(found_work, closest[MAX_DETAILED:]),
    ]


async def wikiart_details(fetch: Fetch, site: str, work_id: str) -> dict[str, Any]:
    """Return what only the details of a work have. The artist is not among it,
    because the details write the name the other way round."""
    work = await fetch(
        api_address(site, "Painting", id=work_id), "details", usable=_is_work
    )
    if not isinstance(work, dict) or not _is_work(work):
        raise unexpected()
    page = [work.get("artistUrl"), work.get("url")]
    return {
        "details_id": None,
        "style": work.get("styles"),
        "tags": [
            _spelled(tag)
            for name in ("genres", "tags")
            for tag in _list(work.get(name))
            if isinstance(tag, str)
        ],
        "description": _MARKUP.sub("", str(work.get("description") or "")),
        "link": f"{site}/en/{'/'.join(quote(str(part), safe='') for part in page)}"
        if all(page)
        else None,
    }


def works_in(answer: object) -> list[dict[str, Any]]:
    """Return the works in an answer. Raises SourceError when it is something else."""
    if not has_works(answer):
        raise unexpected()
    return [
        work
        for work in answer["data"]
        if isinstance(work, dict) and isinstance(work.get("id"), str)
    ]


def found_work(work: dict[str, Any]) -> dict[str, Any]:
    """Return what the search tells about a work."""
    return {
        "details_id": work["id"],
        "title": work.get("title"),
        "artist": work.get("artistName"),
        "year": work.get("completitionYear"),
        "picture": work.get("image"),
    }


def _distance(words: str, work: dict[str, Any]) -> tuple[float, float]:
    """Return how far a work is from the words: first by the words that it lacks,
    and then by the words of its title that nobody asked for."""
    asked = _words(words)
    title = _words(work.get("title"))
    has = title | _words(work.get("artistName"))
    return (
        len(asked - has) / max(1, len(asked)),
        len(title - asked) / max(1, len(title)),
    )


def _words(text: object) -> set[str]:
    return set(re.findall(r"\w+", name_key(text))) if isinstance(text, str) else set()


def api_address(site: str, what: str, **parameters: str) -> str:
    """Return the address of a request, with pictures of up to 500px."""
    query = urlencode({**parameters, "imageFormat": "Blog"})
    return f"{site}/en/api/2/{what}?{query}"


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _spelled(tag: str) -> str:
    """Return a tag as people write it. WikiArt joins the words of some, such as
    houses-and-buildings, but self-portrait is a word."""
    return tag.replace("-", " ") if tag.count("-") > 1 else tag


def has_works(answer: object) -> TypeGuard[dict[str, list[object]]]:
    """Tell whether an answer has a list of works, rather than an error."""
    return isinstance(answer, dict) and isinstance(answer.get("data"), list)


def _is_work(answer: object) -> bool:
    return isinstance(answer, dict) and "title" in answer


def unexpected() -> SourceError:
    """Tell that WikiArt answered with an error, or with something else."""
    # It reports faults of the moment in an answer that looks fine otherwise.
    return SourceError(
        "address",
        told("source-answer-unexpected", source="WikiArt"),
        "WikiArt did not answer as expected. Try again later.",
        temporary=True,
    )
