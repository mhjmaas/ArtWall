"""Browser test helpers for the Curator's page while it works through the queue."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page

from pages.curator_model import connect_seeing
from pages.curator_notes import MATCH
from pages.lookup_panel import use_sources
from support.fake_model import FakeModel, open_model
from support.fake_source import BEDROOM, Museum
from support.folder_walls import DESKTOP
from support.museum_pictures import PICTURE_PATH, picture
from support.server import running_server


@contextmanager
def curator_ready(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    museum: Museum,
    screen: dict[str, int] = DESKTOP,
    *,
    held: bool = True,
    **model: Any,
) -> Iterator[tuple[Page, FakeModel]]:
    """A fresh server whose Albums hold art, whose Curator has a model that finds
    every work, held before it saves until the test opens its gate, and whose only
    source is the museum. The page is not opened yet."""
    museum.answers["/search"] = {"data": [BEDROOM]}
    museum.answers[PICTURE_PATH] = picture()
    abilities = {"script": MATCH, "hold_before": 1 if held else None, **model}
    with (
        open_model(**abilities) as fake,
        running_server(art_root, data_dir) as base_url,
    ):
        page = browser.new_page(base_url=base_url, viewport=screen)
        marked = page.request.put(
            "/api/folders/mark", data={"folder": "Albums", "kind": "art"}
        )
        assert marked.ok, marked.text()
        broken, fake.broken = fake.broken, None  # Only once it curates.
        connect_seeing(page, fake, at_once=2)
        fake.broken = broken
        use_sources(page, museum, Museum="/search")
        try:
            yield page, fake
        finally:
            fake.gate.set()


def start_run(page: Page) -> None:
    """Start the first run through the API, without the page."""
    started = page.request.post("/api/curator/queue/start")
    assert started.ok, started.text()


def ledge(page: Page) -> Locator:
    """Return the ledge of the Curator's page."""
    return page.locator(".curator-page .wall-ledge")


def progress(page: Page) -> Locator:
    """Return the part that tells how far the Curator is."""
    return page.get_by_role("region", name="How far the Curator is")


def now(page: Page) -> Locator:
    """Return the part that shows what the Curator looks at now."""
    return page.get_by_role("region", name="What the Curator looks at")
