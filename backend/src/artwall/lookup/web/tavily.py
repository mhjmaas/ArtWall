"""Searching with Tavily, as it answered on 2026-12-23.

One search costs one credit, also with the text of the pages and their pictures.
https://docs.tavily.com/documentation/api-reference/endpoint/search
"""

from __future__ import annotations

from typing import Any

from artwall.core.codes import told
from artwall.lookup.asking.client import Answered
from artwall.lookup.sources.source import Limits
from artwall.lookup.sources.stored_key import StoredKey
from artwall.lookup.web.exceptions import (
    CreditsSpentError,
    KeyRefusedError,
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
    words,
)
from artwall.lookup.web.service import ServiceClient, json_of
from artwall.lookup.web.words import has_all_words

NAME = "Tavily"
LIMITS = Limits(per_minute=60, at_once=1)
MAX_PAGES = 10


class Tavily:
    """Searches with the user's key."""

    def __init__(self, client: ServiceClient, site: str, key: str) -> None:
        self._client = client
        self._site = site
        self._headers = {"Authorization": f"Bearer {key}"}
        self._key = StoredKey(key)

    async def check(self) -> None:
        """Ask for something that uses no search, to know whether the key works.
        Raises ServiceError."""
        answer = await self._client.ask(
            "GET", f"{self._site}/usage", headers=self._headers
        )
        _refuse_problems(answer)

    async def search(self, words: str) -> Found:
        """Search the web. Raises ServiceError."""
        answer = await self._client.ask(
            "POST",
            f"{self._site}/search",
            headers=self._headers,
            body={
                "query": words,
                "search_depth": "basic",
                "max_results": MAX_PAGES,
                "include_images": True,
                "include_image_descriptions": True,
                "include_raw_content": "text",
            },
        )
        _refuse_problems(answer)
        # It can repeat the key, which must not be kept or shown.
        found = self._key.taken_out_of(json_of(answer))
        if not isinstance(found, dict) or not isinstance(found.get("results"), list):
            raise NotNowError(
                told("source-answer-unexpected", source=NAME),
                "Tavily did not answer as expected. Try again later.",
            )
        pages = [_page(one) for one in items(found["results"])]
        return Found(
            tuple(page for page in pages if page is not None)[:MAX_PAGES],
            _pictures(found.get("images")),
        )


def _refuse_problems(answer: Answered) -> None:
    if answer.status == 401:
        raise KeyRefusedError
    if answer.status in (432, 433):
        raise CreditsSpentError
    if answer.status != 200:
        raise NotNowError(
            told("tavily-has-problem"), "Tavily could not be reached. Try again later."
        )


def _page(result: dict[str, Any]) -> WebPage | None:
    page = address(result.get("url"))
    if page is None:
        return None
    text = words(result.get("raw_content"))
    return WebPage(
        address=page,
        title=line(result.get("title"), MAX_TITLE),
        snippet=line(result.get("content"), MAX_SNIPPET),
        text=text or None,
        pictures=_pictures(result.get("images"), text),
    )


def _pictures(images: object, text: str = "") -> tuple[WebPicture, ...]:
    """Return pictures with what Tavily says about them. It does not tell whether that
    is from the page, so it can only prove something when the page has its words."""
    if isinstance(images, list):
        images = [{"url": one} if isinstance(one, str) else one for one in images]
    pictures = []
    for one in items(images):
        found = address(one.get("url"))
        if found is not None:
            described = one.get("description") or one.get("title")
            caption = line(described, MAX_CAPTION)
            on_page = has_all_words(text, caption)
            pictures.append(WebPicture(found, caption, on_page))
    return tuple(pictures)
