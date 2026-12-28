"""Shared fixtures for the browser tests: the art root, the browser, and a museum.
Each test starts its own server with support.server. Helpers that are not fixtures
are in pages/ and support/."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from support.fake_searxng import SearXNG, open_searxng
from support.fake_source import Museum, open_museum
from support.fake_tavily import Tavily, open_tavily
from support.fake_wikiart import WikiArt, open_wikiart
from support.files import make_image
from support.waiting import WAIT_MS


@pytest.fixture(autouse=True)
def isolate_curator_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep a developer's .env model connection out of isolated tests."""
    for name in (
        "CURATOR_MODEL_ADDRESS",
        "CURATOR_MODEL_NAME",
        "CURATOR_MODEL_API_KEY",
    ):
        # The server inherits these empty values instead of loading a real model.
        monkeypatch.setenv(name, "")
    yield


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    make_image(root / "Albums" / "Sunset_One.jpg", (190, 80, 45))
    make_image(root / "Albums" / "Nested" / "Blue-Ray.png", (35, 80, 160))
    make_image(root / "Albums" / "Dawn.jpg", (205, 120, 90))

    make_image(root / ".hidden.jpg", (1, 1, 1))
    make_image(root / ".private" / "secret.png", (2, 2, 2))
    make_image(root / "thumbnails" / "cached.jpg", (3, 3, 3))
    make_image(root / ".thumbnails" / "cached.png", (4, 4, 4))
    make_image(root / "Thumbs" / "cached.webp", (5, 5, 5))
    (root / "notes.txt").write_text("not an artwork", encoding="utf-8")
    return root


@pytest.fixture
def museum() -> Iterator[Museum]:
    """Run a museum API on this computer."""
    with open_museum() as museum:
        yield museum


@pytest.fixture
def wikiart() -> Iterator[WikiArt]:
    """Run WikiArt on this computer."""
    with open_wikiart() as wikiart:
        yield wikiart


@pytest.fixture
def tavily() -> Iterator[Tavily]:
    """Run Tavily on this computer."""
    with open_tavily() as tavily:
        yield tavily


@pytest.fixture
def searxng() -> Iterator[SearXNG]:
    """Run a SearXNG on this computer."""
    with open_searxng() as searxng:
        yield searxng


PAGE_DEFAULTS = {"reduced_motion": "reduce", "locale": "en-GB"}


def set_defaults(browser: Browser) -> None:
    """Make the browser's new pages and contexts speak English, ask for reduced motion,
    and wait at most WAIT_MS.

    A new Artwall starts in the language of the browser, which would otherwise be that
    of the computer. A test of that asks for another one with locale="nl-NL".

    Then the wall jumps and artworks open at once, and a test need not wait for
    movement. A test of the movement itself asks for it with
    reduced_motion="no-preference" or page.emulate_media.
    """
    make_page, make_context = browser.new_page, browser.new_context

    def new_page(*args: Any, **options: Any) -> Page:
        options = PAGE_DEFAULTS | options
        page = make_page(*args, **options)
        page.context.set_default_timeout(WAIT_MS)
        return page

    def new_context(*args: Any, **options: Any) -> BrowserContext:
        options = PAGE_DEFAULTS | options
        context = make_context(*args, **options)
        context.set_default_timeout(WAIT_MS)
        return context

    browser.new_page = new_page  # type: ignore[method-assign]
    browser.new_context = new_context  # type: ignore[method-assign]


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    """Provide a shared headless Chromium instance when available."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except PlaywrightError as error:
            pytest.skip(f"Chromium is not available: {error}")
        else:
            set_defaults(browser)
            yield browser
            browser.close()


@pytest.fixture(autouse=True)
def close_browser_pages(request: pytest.FixtureRequest) -> Iterator[None]:
    """Close pages with long-lived connections after each browser test."""
    if "browser" not in request.node.fixturenames:
        yield
        return
    browser = request.getfixturevalue("browser")
    yield
    for context in browser.contexts:
        for page in context.pages:
            page.close()
