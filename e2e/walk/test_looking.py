"""What the walk finds on a page, and what it leaves alone."""

from __future__ import annotations

import pytest
from playwright.sync_api import Browser, Page

from walk.looking import WATCH_TYPING, look_at, problems

STYLE = """<style>
    body { font: 16px monospace; }
    button { width: 100px; padding: 0; border: 0; font: inherit; }
    .one-line { width: 120px; overflow: hidden; white-space: nowrap; }
    .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; }
</style>"""


@pytest.fixture
def page(browser: Browser) -> Page:
    return browser.new_page(viewport={"width": 390, "height": 844})


def found(
    page: Page,
    english: str,
    dutch: str,
    names: tuple[str, ...] = (),
    same: tuple[str, ...] = (),
) -> list[str]:
    """Compare two pages, which have these words in their bodies."""
    looked = []
    for language, body in (("en", english), ("nl", dutch)):
        page.set_content(
            f"<html lang={language}><title>{language}</title>{STYLE}{body}"
        )
        looked.append(look_at(page))
    return problems(*looked, names, same)


def test_all_english_that_is_left_is_told(page: Page) -> None:
    """Also what only a screen reader says, and what does not show now."""
    english = """<p>All art</p><a href="/" aria-label="Back to the wall">x</a>
        <input placeholder="Find a folder"><p hidden>Nothing yet</p>"""

    assert found(page, english, english.replace("All art", "Alle kunst")) == [
        "“Back to the wall” is the same as in English",
        "“Find a folder” is the same as in English",
        "“Nothing yet” is the same as in English",
        "“x” is the same as in English",
    ]


def test_names_and_numbers_are_left_alone(page: Page) -> None:
    body = """<p>Dawn, 1885</p><p>Wikidata, Dawn</p><p>1.204</p><p>Tags</p>
        <p>https://museum.example/search?q=boats</p><p>Dawn, artist unknown</p>
        <p>Dawning</p><p lang=en>The Bedroom of an artist</p>"""

    assert found(
        page, body, body.replace("lang=en", "lang=''"), ("Dawn", "Wikidata"), ("Tags",)
    ) == [
        "“Dawn, artist unknown” is the same as in English",
        "“Dawning” is the same as in English",
    ]


def test_what_a_field_starts_with_is_read_but_not_what_was_typed(page: Page) -> None:
    page.add_init_script(WATCH_TYPING)
    page.goto("data:text/html,<input value='boats by the sea'><input id=typed>")
    page.locator("#typed").fill("typed here")

    assert look_at(page).values == {"boats by the sea"}


@pytest.mark.parametrize(
    ("element", "problem"),
    [
        ("<p class=one-line>{}</p>", "“Bibliotheekkaarten” is cut off"),
        ("<p class=one-line><b>{}</b></p>", "“Bibliotheekkaarten” is cut off"),
        ("<button>{}</button>", "“Bibliotheekkaarten” is cut off"),
        (
            "<input style='width: 100px' placeholder='{}'>",
            "“Bibliotheekkaarten” is cut off",
        ),
        (
            "<select style='width: 100px'><option>{}</select>",
            "“Bibliotheekkaarten” is cut off",
        ),
        ("<p style='margin-left: 280px'>{}</p>", "“Bibliotheekkaarten” is cut off"),
    ],
)
def test_words_that_are_cut_off_are_told(
    page: Page, element: str, problem: str
) -> None:
    short, long = element.format("Cards"), element.format("Bibliotheekkaarten")

    assert found(page, short, long) == [problem]
    assert found(page, long.replace("kaarten", "carding"), long) == []


def test_what_only_now_has_to_be_scrolled_sideways_is_cut_off(page: Page) -> None:
    """Also where the word that no longer fits is the same in both languages."""
    row = """<div style='width: 200px; overflow: auto; white-space: nowrap'>
        <b>{}</b> <b>Auto</b></div>"""

    assert found(
        page, row.format("Dark"), row.format("Buitengewoon donker"), (), ("Auto",)
    ) == ["“Auto” is cut off"]
    assert (
        found(
            page,
            row.format("Extraordinarily dark"),
            row.format("Buitengewoon donker"),
            (),
            ("Auto",),
        )
        == []
    )


def test_the_open_tab_has_to_be_in_view_in_a_row_that_scrolls(page: Page) -> None:
    row = """<div style='width: 200px; overflow: auto; white-space: nowrap'>
        <b>{}</b> <b role=tab aria-selected=true>{}</b> <b>{}</b></div>"""

    assert found(
        page,
        row.format("Folders", "Artists", "Collections and tags"),
        row.format("Mappen", "Kunstenaars met heel veel", "Collecties en tags"),
    ) == ["“Kunstenaars met heel veel” is cut off"]


def test_a_button_with_more_lines_than_in_english_is_told(page: Page) -> None:
    button = "<button>{}</button><p style='width: 100px'>{}</p>"

    assert found(
        page,
        button.format("Try now", "Now"),
        button.format("Nu maar proberen", "Nu"),
    ) == ["“Nu maar proberen” needs 2 lines on its button, and English 1"]


def test_a_smaller_line_below_a_name_is_none_that_does_not_fit(page: Page) -> None:
    button = "<button><b>{}</b>{}</button>"
    below = "<small style='display: block'>Engels</small>"
    assert not found(page, button.format("Tag", ""), button.format("Haven", below))


def test_what_can_be_scrolled_to_or_is_only_heard_is_not_cut_off(page: Page) -> None:
    body = """<div style='width: 100px; overflow-x: auto; white-space: nowrap'>{}</div>
        <p class=sr-only>{}</p>"""

    assert (
        found(
            page,
            body.format("Cards " * 9, "All"),
            body.format("Kaarten " * 9, "Een heel lange zin"),
        )
        == []
    )
