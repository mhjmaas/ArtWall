"""The Curator's page and its part of the menu in Dutch."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page

from artwall.core.codes import told
from pages.curator_queue import curator_ready, start_run, telling
from pages.language import speak, words_in
from pages.wall import wait_for_artwork
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE
from support.waiting import wait_until

# Names, which are the same in both. So is that of the model.
SAME = {"Artwall", "Curator", "Dawn", "Sunset One"}


def busy_with(work: dict[str, Any]) -> dict[str, Any]:
    """Return a work with a step that worked, one that did not, and what is next."""
    slow = told("source-slow", source="Rijksmuseum")
    failed = told("source-not-searched", source="Rijksmuseum", why=slow)
    return {
        **work,
        "minutes": 3,
        "steps": [
            {"told": told("details-read", title="Dawn"), "failed": False},
            {"told": failed, "failed": True},
        ],
        "doing": {
            "told": told("comparing-with-artist", artist="Klee"),
            "done": 120,
            "of": 245,
        },
    }


def words_of(page: Page, screen: dict[str, int]) -> set[str]:
    """Return the words of the Curator's page and of its row in the menu, which both
    have to fit."""
    page.goto("/curator", wait_until="domcontentloaded")
    page.locator(".queue-progress").wait_for()
    found = words_in(page.locator(".curator-page"))
    assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]
    page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)
    page.get_by_role("button", name="Menu").click()
    return found | words_in(page.locator(".menu-part").first)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_in_dutch_no_english_is_left(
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
        status: dict[str, Any] = {}

        def is_busy() -> bool:
            status.update(page.request.get("/api/curator/queue").json())
            return len(status["busy"]) == 2

        wait_until(page, is_busy, "the Curator to be busy with two works")
        [first, second] = status["busy"]
        states: dict[str, dict[str, Any]] = {
            "working": {
                "busy": [busy_with(first), {**second, "doing": None}],
                "seconds_left": 4 * 24 * 60 * 60,
                "seconds_a_work": 6,
                "wikiart": {"works": 1, "again_at": 1_800_000_000, "per_hour": 400},
                "web_spent_until": "2027-01-01",
            },
            "lost": {"busy": []},
            "paused": {"busy": []},
            "done": {"busy": []},
        }
        english = {}
        for state, more in states.items():
            telling(page, {**status, **more, "state": state})
            english[state] = words_of(page, screen)
        speak(page, "nl")
        for state, more in states.items():
            telling(page, {**status, **more, "state": state})
            left = words_of(page, screen) & english[state]
            assert {one for one in left - SAME if "fake-vl" not in one} == set(), state
