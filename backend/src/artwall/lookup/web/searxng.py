"""Searching with the user's own SearXNG, as it answered on 2026-12-23.

It gives JSON only when the user added that to its settings, and answers with a page
that says 403 otherwise. https://docs.searxng.org/dev/search_api.html
"""

from __future__ import annotations

from collections.abc import Iterable
from itertools import zip_longest
from typing import Any

from artwall.core.codes import told
from artwall.lookup.asking.failing import TEMPORARY_STATUSES
from artwall.lookup.sources.source import Limits
from artwall.lookup.web.exceptions import (
    NothingThereError,
    NotJsonError,
    NotNowError,
)
from artwall.lookup.web.found import Found, WebPage, WebPicture
from artwall.lookup.web.reading_answers import (
    MAX_CAPTION,
    MAX_SNIPPET,
    MAX_TITLE,
    address,
    items,
    line,
)
from artwall.lookup.web.service import NoAnswerError, ServiceClient, json_of

NAME = "SearXNG"
# The search engines behind it block one that asks too often.
LIMITS = Limits(per_minute=10, at_once=1)
MAX_PAGES = 50
"""It can find hundreds of pictures, of which Artwall compares 40."""
CHECKED_WITH = "art"


class SearXNG:
    """Searches at the address that the user gave."""

    def __init__(self, client: ServiceClient, site: str) -> None:
        self._client = client
        self._site = site

    async def check(self) -> None:
        """Search for a word, to know whether it answers in a form that Artwall can
        read. Raises ServiceError."""
        try:
            await self._ask(CHECKED_WITH, "general")
        except NoAnswerError:
            raise NothingThereError from None

    async def search(self, words: str) -> Found:
        """Search for pages and for pictures, which together are one search. Raises
        ServiceError."""
        with_pictures = await self._ask(words, "images")
        general = await self._ask(words, "general")
        found = _found(
            list(items(general["results"])), list(items(with_pictures["results"]))
        )
        silent = general.get("unresponsive_engines") or with_pictures.get(
            "unresponsive_engines"
        )
        if silent and not (found.pages or found.pictures):
            # Which is no answer, and must not be kept as one.
            raise NotNowError(
                told("search-engines-silent"),
                "The search engines that your SearXNG asks did not answer."
                " Try again later.",
            )
        return found

    async def _ask(self, words: str, category: str) -> dict[str, Any]:
        answer = await self._client.ask(
            "GET",
            f"{self._site}/search",
            params={"q": words, "format": "json", "categories": category},
        )
        if answer.status in TEMPORARY_STATUSES:
            raise NotNowError(
                told("searxng-has-problem"),
                "Your SearXNG has a problem now. Try again later.",
            )
        found = json_of(answer) if answer.status == 200 else None
        if not isinstance(found, dict) or not isinstance(found.get("results"), list):
            raise NotJsonError
        return found


def _found(general: list[dict[str, Any]], images: list[dict[str, Any]]) -> Found:
    """Put the pictures with the pages that they are on. The first pages of both
    searches come first."""
    pages: dict[str, WebPage] = {}
    pictures: dict[str, list[WebPicture]] = {}
    without_page: list[WebPicture] = []
    for one in images:
        picture = address(one.get("img_src"))
        if picture is None:
            continue
        # The title is what a search engine says, so it proves nothing.
        shown = WebPicture(picture, line(one.get("title"), MAX_CAPTION))
        page = address(one.get("url"))
        if page is None:
            without_page.append(shown)
        else:
            pictures.setdefault(page, []).append(shown)
    for one in _in_turns(general, images):
        page = address(one.get("url"))
        if page is None or (page in pages and pages[page].snippet):
            continue
        pages[page] = WebPage(
            address=page,
            title=line(one.get("title"), MAX_TITLE),
            snippet=line(one.get("content"), MAX_SNIPPET),
            pictures=tuple(pictures.get(page, ())),
        )
    return Found(tuple(pages.values())[:MAX_PAGES], tuple(without_page[:MAX_PAGES]))


def _in_turns(
    some: Iterable[dict[str, Any]], others: Iterable[dict[str, Any]]
) -> list[dict[str, Any]]:
    pairs = zip_longest(some, others)
    return [one for pair in pairs for one in pair if one is not None]
