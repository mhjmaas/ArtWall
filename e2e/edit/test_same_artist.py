"""The line below the artist: whether another name is of the same artist."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, ViewportSize, expect

from pages.detail import opened_artwork
from pages.edit_form import (
    any_form,
    box,
    button,
    open_form,
    text,
    wait_until_draft_is_kept,
)
from pages.edit_languages import edit
from pages.language import speak
from pages.same_artist import (
    BLUE_RAY,
    CANNOT_BE_UNDONE,
    DAWN,
    QUESTION,
    SUNSET,
    artists_of,
    expect_line,
    give_artists,
    line,
    type_artist,
)
from support.waiting import wait_until

BOSCH, JHERONIMUS = "Hieronymus Bosch", "Jheronimus Bosch"
RIJN, REMBRANDT = "Rembrandt van Rijn", "Rembrandt"
ASKS_RIJN = f"Same artist as {RIJN}?"
YES = "Yes, the same"
PHONE: ViewportSize = {"width": 390, "height": 844}


@contextmanager
def opened(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    window: ViewportSize | None = None,
    **artists: str,
) -> Iterator[Page]:
    """Open the page of Sunset One once the works have these artists."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        if window:
            page.set_viewport_size(window)
        give_artists(page, **artists)
        page.reload(wait_until="domcontentloaded")
        yield page


def save_form(page: Page, name: str = "Save details") -> None:
    button(page, name).click()
    expect(any_form(page)).to_have_count(0)


def test_an_artist_gets_a_name_in_dutch_for_all_works(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A new one, and then the English one again."""
    works = {"SunsetOne": BOSCH, "Dawn": BOSCH}
    with opened(browser, art_root, tmp_path, **works) as page:
        speak(page, "nl")
        edit(page)
        asks = f"Dezelfde kunstenaar als {BOSCH}?"
        both = "Alle 2 werken krijgen deze naam in het Nederlands."
        box(page, "Kunstenaar").fill(JHERONIMUS)
        # Not while the name is typed.
        expect(line(page)).to_have_text("")
        box(page, "Kunstenaar").press("Tab")
        expect_line(page, asks, "Ja, dezelfde")

        button(page, "Ja, dezelfde").focus()
        # A key that is held repeats, which does not take the yes back.
        for _ in range(4):
            page.keyboard.down("Enter")
        page.keyboard.up("Enter")
        expect_line(page, both, "Ongedaan maken")
        expect(button(page, "Ongedaan maken")).to_be_focused()
        button(page, "Ongedaan maken").press("Enter")
        expect_line(page, asks, "Ja, dezelfde")
        button(page, "Ja, dezelfde").click()
        assert set(artists_of(page).values()) == {BOSCH, None}
        save_form(page, "Opslaan")

        assert artists_of(page) == {
            SUNSET: JHERONIMUS,
            DAWN: JHERONIMUS,
            BLUE_RAY: None,
        }

        edit(page)
        type_artist(page, BOSCH, "Kunstenaar")
        expect_line(
            page,
            f"Artwall noemt deze kunstenaar in het Nederlands {JHERONIMUS}.",
            "Deze naam gebruiken",
        )
        button(page, "Deze naam gebruiken").click()
        expect_line(page, both, "Ongedaan maken")
        save_form(page, "Opslaan")
        assert artists_of(page)[DAWN] == BOSCH


def test_two_artists_become_one_in_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    works = {"SunsetOne": RIJN, "Dawn": RIJN, "BlueRay": REMBRANDT}
    with opened(browser, art_root, tmp_path, **works) as page:
        open_form(page)
        type_artist(page, REMBRANDT)
        expect_line(page, ASKS_RIJN, YES)
        button(page, YES).click()
        expect_line(
            page,
            "They become one artist, and 1 more work gets this name."
            f" {CANNOT_BE_UNDONE}",
            "Undo",
        )
        # Another name is another question, and nobody said yes to that.
        type_artist(page, "Rembrandt Harmensz.")
        expect_line(page, ASKS_RIJN, YES)
        button(page, YES).click()
        expect_line(page, "All 2 works get this name in English.", "Undo")
        type_artist(page, REMBRANDT)
        expect_line(page, ASKS_RIJN, YES)

        button(page, YES).click()
        expect(button(page, "Undo")).to_be_visible()
        save_form(page)

        expect(page.get_by_text("Details saved.")).to_have_text(
            f"Details saved. {REMBRANDT} and {RIJN} are one artist now."
        )
        assert set(artists_of(page).values()) == {REMBRANDT}


def test_leaving_the_line_alone_changes_this_work_only(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    works = {"SunsetOne": "Claude Monet", "Dawn": "Claude Monet"}
    with opened(browser, art_root, tmp_path, **works) as page:
        open_form(page)
        type_artist(page, "Édouard Manet")
        expect_line(page, "Same artist as Claude Monet?", YES)
        # Nor does a yes that was taken back.
        button(page, YES).click()
        button(page, "Undo").click()
        save_form(page)
        assert artists_of(page) == {
            SUNSET: "Édouard Manet",
            DAWN: "Claude Monet",
            BLUE_RAY: None,
        }


def test_there_is_nothing_to_ask_without_another_artist(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened(browser, art_root, tmp_path, Dawn=RIJN) as page:
        open_form(page)
        # Nobody made this one yet, so nothing is even asked.
        asked: list[Route] = []
        page.route(QUESTION, asked.append)
        type_artist(page, RIJN)
        text(page, "Year").fill("1642")
        save_form(page)

        open_form(page)
        # No artist is no other name, and neither is the one that it had.
        type_artist(page, "")
        type_artist(page, RIJN)
        # Without an answer, the work can be saved all the same.
        assert not asked
        type_artist(page, REMBRANDT)
        wait_until(page, lambda: len(asked) == 1, "the page to ask")
        asked[0].abort()
        expect(line(page)).to_have_text("")
        save_form(page)
        assert artists_of(page)[SUNSET] == REMBRANDT


@pytest.mark.parametrize("window", [None, PHONE, {"width": 800, "height": 700}])
@pytest.mark.parametrize("field", ["Style", "Description"])
def test_the_line_moves_no_field_in_which_the_user_types(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    window: ViewportSize | None,
    field: str,
) -> None:
    held: list[Route] = []
    works = {"SunsetOne": RIJN, "Dawn": RIJN}
    is_slow = True

    def answer_late(route: Route) -> None:
        # The page asks again when it hears of another snapshot.
        if is_slow:
            held.append(route)
        else:
            route.continue_()

    with opened(browser, art_root, tmp_path, window, **works) as page:
        page.route(QUESTION, answer_late)
        open_form(page)
        with page.expect_request(QUESTION):
            type_artist(page, REMBRANDT)
        typed = box(page, field) if field == "Style" else text(page, field)
        typed.fill("Baroque")
        before = typed.bounding_box()

        is_slow = False
        for route in held:
            route.continue_()

        expect_line(page, ASKS_RIJN, YES)
        after = typed.bounding_box()
        assert before and after
        assert after["y"] == pytest.approx(before["y"], abs=1)
        expect(typed).to_be_focused()


def test_what_changed_meanwhile_is_asked_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Somebody gave the name to another work, so now it is about two artists. The page
    does not know that yet when the user saves."""
    works = {"SunsetOne": RIJN, "Dawn": RIJN}
    with opened(browser, art_root, tmp_path, **works) as page:
        open_form(page)
        type_artist(page, REMBRANDT)
        button(page, YES).click()
        expect(button(page, "Undo")).to_be_visible()

        held: list[Route] = []
        page.route("**/api/art/~*", held.append, times=1)
        button(page, "Save details").click()
        wait_until(page, lambda: len(held) == 1, "the page to save")
        give_artists(page, BlueRay=REMBRANDT)
        held[0].continue_()

        problem = "This artist changed meanwhile, so nothing was saved."
        expect(page.get_by_text(problem)).to_be_visible()
        expect(box(page, "Artist")).to_be_focused()
        expect_line(page, ASKS_RIJN, YES)
        assert artists_of(page)[SUNSET] == RIJN
        button(page, YES).click()
        expect(page.get_by_text(problem)).to_have_count(0)
        expect(line(page)).to_contain_text(CANNOT_BE_UNDONE)
        save_form(page)
        assert set(artists_of(page).values()) == {REMBRANDT}


def test_a_yes_stays_with_edits_that_were_not_saved(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    works = {"SunsetOne": RIJN, "Dawn": RIJN}
    with opened(browser, art_root, tmp_path, **works) as page:
        open_form(page)
        type_artist(page, REMBRANDT)
        button(page, YES).click()
        expect(button(page, "Undo")).to_be_visible()
        wait_until_draft_is_kept(page)

        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        button(page, "Go on").click()

        expect_line(page, "All 2 works get this name in English.", "Undo")
        save_form(page)
        assert artists_of(page)[DAWN] == REMBRANDT
