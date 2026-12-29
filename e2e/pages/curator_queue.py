"""Browser test helpers for the Curator's page while it works through the queue."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page, Route, expect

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


def picture_in_frame(page: Page) -> dict[str, float]:
    """Return the size of the picture of the work that it is at, once it is there,
    and how much wider and higher its frame is."""
    picture = now(page).locator(".queue-frame img")
    expect(picture).to_have_js_property("complete", True)
    size: dict[str, float] = picture.evaluate(
        """(image) => {
            const picture = image.getBoundingClientRect();
            const frame = image.parentElement.getBoundingClientRect();
            return {
                width: picture.width,
                height: picture.height,
                aside: frame.width - picture.width,
                above: frame.height - picture.height,
            };
        }"""
    )
    return size


def showing_steps(
    page: Page,
    status: dict[str, Any],
    steps: list[dict[str, Any]],
    doing: dict[str, Any] | None,
    failed: Sequence[dict[str, Any]] = (),
) -> None:
    """Have the page hear, from its next visit on, that the Curator is at the first
    work that it is busy with in this status, after these steps, of which some
    failed."""
    busy, *others = status["busy"]
    taken = [{"told": step, "failed": step in failed} for step in steps]
    changed = {**busy, "steps": taken, "doing": doing}
    telling(page, {**status, "busy": [changed, *others]})


def telling(page: Page, status: dict[str, Any]) -> None:
    """Have the page hear this status of the queue, from its next visit on."""

    def answer(route: Route) -> None:
        route.fulfill(
            headers={"Content-Type": "text/event-stream"},
            body=f"data: {json.dumps(status)}\n\n",
        )

    page.unroute("**/api/curator/queue/events")
    page.route("**/api/curator/queue/events", answer)


def chip(page: Page) -> Locator:
    """Return the words about the Curator on the ledge of the wall."""
    return page.locator(".curating-chip")


def try_again(page: Page) -> Locator:
    """Return the buttons that translate once more what did not work, in any
    language."""
    return progress(page).locator(".queue-problems button")


def no_model_page(page: Page, status: dict[str, Any]) -> None:
    """Open the Curator's page while the queue tells that there is no model."""
    telling(page, status)
    page.goto("/curator", wait_until="domcontentloaded")
    page.get_by_text("Connect a model", exact=True).wait_for()


def an_order(**more: Any) -> dict[str, Any]:
    """Return how far a large order for Dutch is, at its works unless told otherwise."""
    return {
        "leads": "translating",
        "translating": {
            "language": "nl",
            "step": "works",
            "is_order": True,
            "works": 73_480,
            "done": 12_480,
            "to_do": 61_000,
            "failed": 3,
            "without_title": 41,
            "names": 6_500,
            "names_done": 6_500,
            "seconds_left": 5 * 24 * 60 * 60,
            "after_that": [],
            **more,
        },
    }


# Stands in for the events of the queue, so that a test says when each one comes.
TOLD_BY_THE_TEST = """(() => {
    const Real = window.EventSource;
    window.EventSource = function (address, options) {
        if (!String(address).endsWith("/api/curator/queue/events")) {
            return new Real(address, options);
        }
        const source = { readyState: 1, close() {} };
        window.tellQueue = (status) =>
            source.onmessage({ data: JSON.stringify(status) });
        return source;
    };
    window.EventSource.CLOSED = Real.CLOSED;
})()"""


def tell(page: Page, status: dict[str, Any]) -> None:
    """Have the open page hear this status of the queue now. The page needs
    TOLD_BY_THE_TEST as an init script."""
    page.wait_for_function("window.tellQueue !== undefined")
    page.evaluate("(status) => window.tellQueue(status)", status)
