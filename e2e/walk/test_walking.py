"""That the walk finds what is wrong with a real screen, tells all of it, and keeps the
pictures."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route

from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from walk.place import Place, Visit
from walk.stages import stage
from walk.walking import walk


def change_words(page: Page, **changes: str) -> None:
    """Have the page say something else in place of some of its Dutch words."""

    def changed(route: Route) -> None:
        response = route.fetch()
        script = response.text()
        for word, other in changes.items():
            script = script.replace(f'"{word}"', f'"{other}"')
        route.fulfill(response=response, body=script)

    page.route("**/assets/*.js", changed)


@pytest.mark.parametrize(
    ("word", "other", "found"),
    [
        (
            "Weergave",
            "Appearance",
            "in Nederlands at 390 and 1440: “Appearance” is the same as in English",
        ),
        (
            "Donker",
            "Buitengewoon donker",
            "in Nederlands at 1440: “Auto” is cut off",
        ),
    ],
    ids=["english", "too-long"],
)
def test_one_wrong_word_is_told_with_its_screen(
    browser: Browser, tmp_path: Path, word: str, other: str, found: str
) -> None:
    place = Place("wall", stage)

    @place.screen
    def open_the_menu(visit: Visit) -> None:
        change_words(visit.page, **{word: other})
        visit.page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(visit.page)
        open_menu(visit.page)

    assert walk(browser, place, tmp_path, tmp_path / "pictures") == [
        f"wall/open-the-menu {found}"
    ]
    assert sorted(one.name for one in (tmp_path / "pictures" / "wall").iterdir()) == [
        f"open-the-menu-{width}-{language}.jpg"
        for width in (1440, 390)
        for language in ("en", "nl")
    ]


def test_a_screen_that_is_not_reached_does_not_end_the_walk(
    browser: Browser, tmp_path: Path
) -> None:
    place = Place("wall", stage)

    @place.screen
    def nowhere(visit: Visit) -> None:
        visit.page.goto("/", wait_until="domcontentloaded")
        visit.page.get_by_text("Nobody says this").click(timeout=100)

    @place.screen_on_a_phone
    def the_wall(visit: Visit) -> None:
        visit.page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(visit.page)

    [told] = walk(browser, place, tmp_path, tmp_path / "pictures")

    assert told.startswith("wall/nowhere was not reached: ")
    assert {one.name for one in (tmp_path / "pictures" / "wall").iterdir()} == {
        "nowhere-not-there.jpg",
        "the-wall-390-en.jpg",
        "the-wall-390-nl.jpg",
    }
