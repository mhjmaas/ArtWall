"""Browser coverage for the Curator's queue: its page, the wall meanwhile, and
curating more art."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.curator_queue import (
    curator_ready,
    ledge,
    now,
    progress,
    start_run,
    telling,
)
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.told import told
from support.waiting import wait_until

LONG_TITLE = (
    "Arrival of Emperor Franz Joseph and Empress Elisabeth of Austria in Venice in 1856"
)


def test_the_curator_starts_shows_what_it_does_and_pauses(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, fake):
        page.goto("/curator", wait_until="domcontentloaded")
        expect(
            page.get_by_role("heading", name="The Curator has not started yet")
        ).to_be_visible()

        ledge(page).get_by_role("button", name="Start curating").click()

        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "The Curator is working"
        )
        expect(progress(page)).to_contain_text("0 of 3 works")
        expect(now(page)).to_contain_text("Now looking at")
        expect(now(page)).to_contain_text("Searched Museum for “Sunset One”")
        expect(now(page).get_by_text("Also at work")).to_be_visible()

        ledge(page).get_by_role("button", name="Pause").click()
        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "The Curator is pausing"
        )
        fake.gate.set()
        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "The Curator is paused"
        )
        expect(progress(page)).to_contain_text("2 of 3 works")
        expect(progress(page).get_by_role("link", name="Curated 2")).to_be_visible()
        just_done = progress(page).get_by_role("list", name="Just done")
        expect(just_done.get_by_role("link")).to_have_count(2)

        ledge(page).get_by_role("button", name="Continue").click()
        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "Everything is curated"
        )
        progress(page).get_by_role("link", name="Curated 3").click()

        wait_for_artwork(page)
        expect(page).to_have_url(f"{page.url.split('?')[0]}?status=curated")


def test_a_work_that_is_done_opens_in_the_page_itself(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum, held=False) as (
        page,
        _,
    ):
        start_run(page)
        # The wall had a search that the work does not match.
        page.goto("/curator?q=nothing", wait_until="domcontentloaded")
        expect(progress(page)).to_contain_text("3 of 3 works")
        page.evaluate("window.samePage = true")
        just_done = progress(page).get_by_role("list", name="Just done")

        just_done.get_by_role("link").first.click()
        back = page.get_by_role("link", name="Back to wall")
        expect(back).to_be_visible()
        page.go_back(wait_until="commit")
        expect(progress(page)).to_contain_text("3 of 3 works")

        just_done.get_by_role("link").first.click()
        back.click()
        expect(page.locator("#wall [data-artwork-id]")).to_have_count(3)
        assert urlsplit(page.url)[2:4] == ("/", "")
        assert page.evaluate("window.samePage")


def test_the_wall_shows_the_progress_on_the_ledge_and_in_the_menu(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        start_run(page)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)

        chip = page.get_by_role("link", name="Curating, 0%")
        expect(chip).to_be_visible()
        expect(open_menu(page)).to_contain_text("0 of 3 works")
        page.keyboard.press("Escape")

        chip.click()
        expect(
            page.get_by_role("heading", name="The Curator is working")
        ).to_be_visible()


def test_on_a_phone_it_shows_the_first_work_and_how_many_more(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum, screen=PHONE) as (
        page,
        _,
    ):
        start_run(page)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        expect(page.get_by_role("link", name="Curating, 0%")).to_be_hidden()
        expect(open_menu(page)).to_contain_text("0 of 3 works")
        page.goto("/curator", wait_until="domcontentloaded")

        expect(now(page)).to_contain_text("and 1 more at the same time")
        expect(now(page).get_by_text("Also at work")).to_be_hidden()
        expect(ledge(page).get_by_role("button", name="Pause")).to_be_visible()
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= PHONE["width"]


def test_on_a_tablet_the_progress_fits(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum, screen=TABLET) as (
        page,
        _,
    ):
        start_run(page)
        page.goto("/curator", wait_until="domcontentloaded")

        expect(progress(page)).to_contain_text("0 of 3 works")
        expect(now(page).get_by_text("Also at work")).to_be_visible()
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= TABLET["width"]


@pytest.mark.parametrize("screen", [DESKTOP, TABLET], ids=["desktop", "tablet"])
def test_long_titles_of_the_other_works_stay_on_the_label(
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
            lambda: len(page.request.get("/api/curator/queue").json()["busy"]) == 2,
            "two works that the Curator is busy with",
        )
        status = page.request.get("/api/curator/queue").json()
        first, other = status["busy"]
        looking = f"Looking at the picture of “{LONG_TITLE}” from Museum"
        at = told("looking-at-result", title=LONG_TITLE, source="Museum")
        doing = {"told": at, "done": None, "of": None}
        other = {**other, "title": LONG_TITLE, "doing": doing}
        telling(page, {**status, "busy": [first, other]})
        page.goto("/curator", wait_until="domcontentloaded")

        row = now(page).get_by_role("listitem").filter(has_text=looking)
        row_box = row.bounding_box()
        assert row_box is not None
        for words in (LONG_TITLE, looking):
            box = row.get_by_text(words, exact=True).bounding_box()
            assert box is not None
            assert box["width"] > row_box["width"] / 2
            assert box["x"] + box["width"] <= row_box["x"] + row_box["width"] + 1


def test_when_the_model_does_not_answer_it_says_so_and_tries_again_now(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(
        browser, art_root, tmp_path / "data", museum, held=False, broken="error"
    ) as (page, fake):
        start_run(page)
        page.goto("/curator", wait_until="domcontentloaded")
        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "The model does not answer"
        )
        expect(progress(page)).to_contain_text("Artwall tries again every minute.")
        expect(progress(page)).to_contain_text("0 of 3 works")

        fake.broken = None
        ledge(page).get_by_role("button", name="Try again now").click()

        expect(progress(page).get_by_role("heading", level=1)).to_have_text(
            "Everything is curated"
        )


def test_curating_more_art_later_asks_first(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        nested = {"folder": "Albums/Nested", "kind": "other"}
        assert page.request.put("/api/folders/mark", data=nested).ok
        assert page.request.post("/api/curator/queue/pause").ok
        start_run(page)
        page.goto("/setup", wait_until="domcontentloaded")
        page.get_by_role("button", name="Show folders in Albums").click()

        page.get_by_role("group", name="What Nested holds").get_by_role(
            "button", name="Art"
        ).click()

        question = page.get_by_text("Curate 1 more work?")
        expect(question).to_be_visible()
        page.get_by_role("button", name="Curate them").click()
        expect(question).to_be_hidden()
        waiting = page.request.get("/api/curator/queue").json()["counts"]["waiting"]
        assert waiting == 3


def test_works_that_wait_for_wikiart_are_told_with_the_time(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_ready(browser, art_root, tmp_path / "data", museum) as (page, _):
        start_run(page)
        told = page.request.get("/api/curator/queue").json()

        def waiting(route: Route) -> None:
            """Tell that some of the works wait until 15:40."""
            at = page.evaluate("new Date(2026, 11, 21, 15, 39, 30).getTime() / 1000")
            status = {
                **told,
                "state": "working",
                "counts": {**told["counts"], "waiting": 3},
                "wikiart": {"works": 2, "again_at": at, "per_hour": 400},
            }
            route.fulfill(
                headers={"Content-Type": "text/event-stream"},
                body=f"data: {json.dumps(status)}\n\n",
            )

        page.route("**/api/curator/queue/events", waiting)
        page.goto("/curator", wait_until="domcontentloaded")

        expect(progress(page)).to_contain_text(
            "2 works wait for WikiArt. It answers 400 times an hour, and Artwall tries"
            " again at 15:40. The Curator does other works meanwhile."
        )
