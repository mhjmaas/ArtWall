"""Browser coverage for the Curator's page while it searches the web, and once the
searches of the month are used up."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.curator_queue import (
    curator_ready,
    now,
    progress,
    showing_steps,
    start_run,
)
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE
from support.waiting import wait_until

STEPS = [
    "Searched Wikidata and 3 other sources for “Karl Hagemeister Die Welle”",
    "Searched the web for “Karl Hagemeister Die Welle Bewegte See”",
    "Recognized the work in a picture on artvee.com",
    "Read a page on artvee.com",
]
READING = "Reading a page on mutualart.com"


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_page_follows_the_search(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum, screen) as (
        page,
        _,
    ):
        start_run(page)
        wait_until(
            page,
            lambda: page.request.get("/api/curator/queue").json()["busy"] != [],
            "a work that the Curator is busy with",
        )
        told = page.request.get("/api/curator/queue").json()
        assert told["web_spent_until"] is None
        doing = {"text": READING, "done": None, "of": None}
        showing_steps(page, told, STEPS, doing)
        page.goto("/curator", wait_until="domcontentloaded")
        for step in (*STEPS[-2:], READING):
            expect(now(page)).to_contain_text(step)
        assert page.evaluate("document.documentElement.scrollWidth") <= screen["width"]


def test_searches_that_are_used_up_are_told(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        start_run(page)
        told = page.request.get("/api/curator/queue").json()
        status = {**told, "state": "working", "web_spent_until": "2027-01-01"}

        def answer(route: Route) -> None:
            route.fulfill(
                headers={"Content-Type": "text/event-stream"},
                body=f"data: {json.dumps(status)}\n\n",
            )

        page.route("**/api/curator/queue/events", answer)
        page.goto("/curator", wait_until="domcontentloaded")
        expect(progress(page)).to_contain_text(
            "The web searches for this month are used up. The Curator goes on without"
            " them until 1 January. You can allow more under Metadata sources."
        )
