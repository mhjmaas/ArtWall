"""Browser coverage for fetching the titles and artists that works from before a switch
lack, which is offered below the choice of the language in Settings."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.language import choice_of, speak
from pages.setup import title
from pages.translations import button_in, match_as_before, translations_box
from pages.wall import wait_for_artwork
from support.fake_wikidata import Wikidata, open_wikidata
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server
from support.waiting import wait_until

FETCH = "Titels en kunstenaars ophalen"


@contextmanager
def with_matches(
    browser: Browser,
    tmp_path: Path,
    *titles: str,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[tuple[Page, Wikidata, str]]:
    """Open an Artwall in English, with matches from before for its works."""
    for number, name in enumerate(titles):
        make_image(tmp_path / "art" / f"{name}.png", (40 * number, 90, 160))
    data_dir = tmp_path / "data"
    with (
        open_wikidata() as wikidata,
        running_server(tmp_path / "art", data_dir, wikidata.base) as url,
    ):
        page = browser.new_page(base_url=url, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        # As the works hang.
        match_as_before(page, data_dir, wikidata, sorted(titles))
        pace = {"per_minute": 6_000, "at_once": 1}
        assert page.request.put("/api/sources/wikidata", data=pace).ok
        yield page, wikidata, url


def open_language(page: Page) -> None:
    page.goto("/setup/language", wait_until="domcontentloaded")
    title(page).wait_for()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_one_press_gives_the_works_their_names_on_every_page(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Without a model. What is left stays offered to the Curator."""
    works = ("The Bridge", "The Harvest", "The Quay")
    with with_matches(browser, tmp_path, *works, screen=screen) as (page, _, url):
        wall = browser.new_page(base_url=url, viewport=DESKTOP)
        wall.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(wall)
        open_language(page)
        expect(translations_box(page)).to_have_count(0)

        choice_of(page, "Nederlands").check()

        box = translations_box(page)
        expect(box).to_contain_text(
            "De teksten bij 3 werken zijn nog niet in het Nederlands."
        )
        expect(box).to_contain_text(
            "Beschrijvingen blijven in het Engels, want die kan alleen de Curator"
            " vertalen."
        )
        button_in(page, FETCH).click()

        # The notes are still in English, and one title is not known in Dutch.
        expect(button_in(page, FETCH)).to_have_count(0)
        expect(box).to_contain_text("tot de Curator ze vertaalt")
        for name in ("De brug", "De oogst", "The Quay"):
            expect(wall.get_by_role("link", name=name).first).to_be_visible()
        items = page.request.get("/api/art").json()["items"]
        assert {one["artist"] for one in items} == {"Rembrandt van Rijn"}

        button_in(page, "Model verbinden").click()
        expect(title(page)).to_have_text("Het model van de Curator")


def test_following_and_stopping_it(browser: Browser, tmp_path: Path) -> None:
    """With the keyboard alone, also after going back to English."""
    with with_matches(browser, tmp_path, "The Harvest", "The Mill") as (
        page,
        wikidata,
        _,
    ):
        speak(page, "nl")
        wikidata.broken = True
        open_language(page)
        button_in(page, FETCH).focus()
        page.keyboard.press("Enter")

        box = translations_box(page)
        expect(box).to_contain_text(
            "Artwall haalt titels en kunstenaars op in het Nederlands."
        )
        expect(box).to_contain_text("0 van 2 werken zijn klaar.")
        wait_until(page, lambda: bool(wikidata.requests), "the source to be asked")
        # The button that had the focus is gone, and what came in its place is next.
        expect(box).to_be_focused()

        choice_of(page, "English").check()
        expect(box).to_contain_text("Artwall is fetching titles and artists in Dutch.")
        expect(box).to_contain_text("0 of 2 works are done.")

        button_in(page, "Stop").focus()
        page.keyboard.press("Enter")

        expect(box).to_have_count(0)
        choice_of(page, "Nederlands").check()
        expect(button_in(page, FETCH)).to_be_visible()


def test_a_press_that_failed_does_not_take_the_focus_later(
    browser: Browser, tmp_path: Path
) -> None:
    """Such as when somebody else orders it, while this user is elsewhere."""
    with with_matches(browser, tmp_path, "The Harvest") as (page, wikidata, _):
        speak(page, "nl")
        wikidata.broken = True
        open_language(page)
        page.route("**/api/translations", lambda route: route.fulfill(status=500))
        button_in(page, FETCH).click()
        expect(translations_box(page).get_by_role("alert")).to_be_visible()
        dutch = choice_of(page, "Nederlands")
        dutch.focus()

        order = page.request.post("/api/translations", data={"language": "nl"})

        assert order.ok
        expect(button_in(page, "Stoppen")).to_be_visible()
        expect(dutch).to_be_focused()


def test_who_only_uses_english_sees_nothing_of_it(
    browser: Browser, tmp_path: Path
) -> None:
    with with_matches(browser, tmp_path, "The Harvest") as (page, _, _):
        with page.expect_response("**/api/translations/events"):
            open_language(page)

        expect(choice_of(page, "English")).to_be_checked()
        assert not page.request.get("/api/translations").json()["is_offered"]
        expect(translations_box(page)).to_have_count(0)
