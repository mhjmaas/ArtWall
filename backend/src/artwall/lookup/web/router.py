"""HTTP routes for web search: its settings, and trying it out. Only the Curator uses
what it finds."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from artwall.core.form_input import validated
from artwall.lookup.leaving import unless_left
from artwall.lookup.web.exceptions import (
    KeyRefusedError,
    NotConnectedError,
    NothingThereError,
    NotJsonError,
    ServiceError,
    UnreadableWebSearchError,
    WebSearchError,
)
from artwall.lookup.web.found import Found
from artwall.lookup.web.schemas import (
    ConnectionInput,
    EnabledInput,
    LimitsInput,
    TestInput,
)
from artwall.lookup.web.search import WebSearch
from artwall.lookup.web.sites import site_of

RESULTS: dict[type[ServiceError], str] = {
    KeyRefusedError: "refused",
    NotJsonError: "no-json",
    NothingThereError: "nothing-there",
}
"""What the form tells apart. Anything else says nothing about the key or address."""


@contextmanager
def _problems() -> Iterator[None]:
    try:
        yield
    except NotConnectedError as error:
        raise HTTPException(409, str(error)) from error
    except UnreadableWebSearchError as error:
        raise HTTPException(500, str(error)) from error
    except OSError as error:
        raise HTTPException(
            500, "The settings of web search could not be stored."
        ) from error


def create_web_search_router(web: WebSearch) -> APIRouter:
    """Build the routes. Only checking and testing contact a service."""
    router = APIRouter(prefix="/api/web-search", tags=["web search"])

    def shown() -> dict[str, Any]:
        """Return the settings without the key, and how much was searched."""
        settings = web.settings.get()
        return {
            "enabled": settings.enabled,
            "engine": settings.engine,
            "has_key": settings.key is not None,
            "key_refused": settings.key_refused,
            "address": settings.address,
            "per_work": settings.per_work,
            "per_month": settings.per_month,
            "used_this_month": web.count.used(settings.engine),
            "starts_again": web.count.starts_again().isoformat(),
        }

    @router.get("")
    def read() -> dict[str, Any]:
        """Return the settings of web search."""
        with _problems():
            return shown()

    @router.put("/connection")
    async def check(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Try a key or an address. One that works is stored in place of what was
        there, and web search is switched on. Others change nothing."""
        given = validated(ConnectionInput, payload)
        result, message = "accepted", ""
        with _problems():
            try:
                await web.check(given.engine, given.credential)
            except ServiceError as error:
                result, message = RESULTS.get(type(error), "unknown"), str(error)
            return {
                "result": result,
                "message": message,
                "web_search": await run_in_threadpool(shown),
            }

    @router.delete("/connection")
    def remove() -> dict[str, Any]:
        """Remove the key or the address, and switch web search off, which needs it."""
        with _problems():
            web.settings.disconnect()
            return shown()

    @router.put("/enabled")
    def switch(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Switch web search on or off."""
        with _problems():
            web.settings.switch(validated(EnabledInput, payload).enabled)
            return shown()

    @router.put("/limits")
    def limit(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Store how much the Curator may search."""
        limits = validated(LimitsInput, payload)
        with _problems():
            web.set_limits(limits.per_work, limits.per_month)
            return shown()

    @router.post("/test")
    async def test(request: Request, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Search for words, and tell what came of it. It counts as one search."""
        words = validated(TestInput, payload).words
        works, first = True, None
        with _problems():
            try:
                found = await unless_left(request, web.test(words))
            except (NotConnectedError, UnreadableWebSearchError):
                raise
            except WebSearchError as error:
                works, message = False, str(error)
            else:
                message, first = _report(words, found)
            return {
                "works": works,
                "message": message,
                "first": first,
                "web_search": await run_in_threadpool(shown),
            }

    return router


def _report(words: str, found: Found) -> tuple[str, dict[str, str] | None]:
    """Tell the title and the website of the first page."""
    if not found.pages:
        return f"It answers, but found nothing for “{words}”. Try other words.", None
    page = found.pages[0]
    site, title = site_of(page.address), page.title or "Untitled"
    return f"It works. First page: {title}, on {site}.", {"title": title, "site": site}
