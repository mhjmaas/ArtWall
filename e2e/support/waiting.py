"""Waiting for what a page does, instead of for a fixed time."""

from __future__ import annotations

import time
from collections.abc import Callable

from playwright.sync_api import Page, Request, Response, Route

# What a page waits for at most, in milliseconds, instead of Playwright's 30 seconds:
# a test that waits for what never comes fails in seconds.
WAIT_MS = 5_000

NEXT_FRAMES = """(count) => new Promise((resolve) => {
    const step = (left) =>
        left === 0 ? resolve() : requestAnimationFrame(() => step(left - 1));
    step(count);
})"""


def next_frames(page: Page, count: int = 2) -> None:
    """Let the page draw this many frames, so that what it already has is shown."""
    page.evaluate(NEXT_FRAMES, count)


def handled(page: Page, response: Response) -> None:
    """Wait until the page has the whole answer and has shown what follows from it."""
    response.finished()
    next_frames(page)


def answered(page: Page, request: Request) -> None:
    """Wait until a request has its answer and the page has handled it.

    A request that the page gave up on gets no answer, and then the page only draws
    its next frames.
    """
    response = request.response()
    if response is None:
        next_frames(page)
    else:
        handled(page, response)


def released(page: Page, route: Route) -> None:
    """Let a held request go on, and wait until the page has handled its answer."""
    route.continue_()
    answered(page, route.request)


def wait_until(page: Page, done: Callable[[], bool], what: str) -> None:
    """Wait until something that the test collects from the page is there.

    Playwright hands routes and events to a test only while it waits, so this waits
    in short steps.
    """
    deadline = time.monotonic() + WAIT_MS / 1000
    while not done():
        if time.monotonic() > deadline:
            raise AssertionError(f"Expected {what}")
        page.wait_for_timeout(20)


def snapshot_of(page: Page) -> int:
    """Return the number of the catalog snapshot that the server has now."""
    snapshot: int = page.request.get("/api/scan/status").json()["snapshot"]
    return snapshot
