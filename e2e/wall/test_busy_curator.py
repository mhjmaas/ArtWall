"""Browser coverage for a wall that loads while the Curator keeps publishing."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread
from urllib.request import Request, urlopen

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link, first_heading
from support.numbered_walls import numbered_wall, wait_for_detail

# A load takes three answers after each other, so one of them always comes after the
# next snapshot.
ANSWER_MS = 500
PUBLISH_SECONDS = 1.0


def slow_down(page: Page) -> None:
    """Make every answer take a while, as through a slow connection."""
    session = page.context.new_cdp_session(page)
    session.send("Network.enable")
    session.send(
        "Network.emulateNetworkConditions",
        {
            "offline": False,
            "latency": ANSWER_MS,
            "downloadThroughput": -1,
            "uploadThroughput": -1,
        },
    )


@contextmanager
def publishing(address: str) -> Iterator[None]:
    """Publish a snapshot again and again, by giving an artwork another title."""
    stop = Event()

    def publish() -> None:
        count = 0
        while not stop.wait(PUBLISH_SECONDS):
            count += 1
            body = json.dumps({"title": f"Title {count}"}).encode()
            headers = {"Content-Type": "application/json"}
            urlopen(Request(address, body, headers, method="PATCH")).close()

    thread = Thread(target=publish)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()


@pytest.mark.parametrize("start", ["wall", "artwork"])
def test_the_wall_loads_between_snapshots_that_come_fast(
    browser: Browser, tmp_path: Path, start: str
) -> None:
    """The wall shows what it has, and goes on to the latest snapshot."""
    with numbered_wall(browser, tmp_path, 200) as page:
        found = page.request.get("/api/art", params={"offset": 150, "limit": 2})
        opened, changed = found.json()["items"]
        base_url = page.url.rstrip("/")
        slow_down(page)
        with publishing(f"{base_url}/api/art/{changed['id']}"):
            if start == "wall":
                page.goto("/", wait_until="domcontentloaded")
                expect(artwork_link(page, "Piece 000")).to_be_visible()
            else:
                page.goto(f"/artwork/{opened['id']}", wait_until="domcontentloaded")
                wait_for_detail(page, "Piece 150")
                page.get_by_role("link", name="Back to wall").click()
                expect(artwork_link(page, "Piece 150")).to_be_in_viewport()

        last = page.request.get(f"/api/art/{changed['id']}").json()["title"]
        if start == "artwork":
            expect(artwork_link(page, last)).to_be_visible()


def test_a_grouped_wall_loads_between_them_too(
    browser: Browser, tmp_path: Path
) -> None:
    """The server works its groups out again for every snapshot."""
    with numbered_wall(browser, tmp_path, 200) as page:
        changed = page.request.get("/api/art?offset=150&limit=1").json()["items"][0]
        base_url = page.url.rstrip("/")
        page.evaluate("localStorage.setItem('artwall-group', 'artist')")
        slow_down(page)
        with publishing(f"{base_url}/api/art/{changed['id']}"):
            page.goto("/", wait_until="domcontentloaded")
            expect(artwork_link(page, "Piece 000")).to_be_visible()
            expect(first_heading(page)).to_have_text("Artist unknown")
