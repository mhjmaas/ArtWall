"""Browser coverage for telling what the form took from a result, and undoing it."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.edit_form import box, button, count, text
from pages.edit_move import MOVING, wait_until_still
from pages.lookup_panel import (
    fill_box,
    filled_flashes,
    look_up_bedroom,
    opened_lookup_form,
    result,
)
from support.fake_source import BEDROOM, Museum
from support.folder_walls import DESKTOP, PHONE

ADD = {"edit": "Add details"}


def test_everything_from_a_result_is_undone_at_once(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Fields get back what they had, and only the tags of the result go."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        box(page, "Artist").fill("Ada")
        box(page, "Tags").fill("mine")
        box(page, "Tags").press("Enter")
        look_up_bedroom(page)
        told = fill_box(page)
        button(page, "Add tag beds").click()
        expect(told).to_contain_text("1 tag added from Museum. Not saved yet.")
        expect(button(page, "Undo all")).to_have_count(0)
        button(page, "Use everything found").click()
        expect(told).to_contain_text("5 fields filled in and 1 tag added from Museum.")
        expect(box(page, "Artist")).to_have_value("Vincent van Gogh")

        button(page, "Undo all").click()
        expect(told).to_be_focused()
        expect(told).to_contain_text("Nothing filled in yet.")
        expect(told).not_to_contain_text("Not saved yet.")
        expect(text(page, "Title")).to_have_value("Sunset One")
        expect(box(page, "Artist")).to_have_value("Ada")
        expect(button(page, "Remove tag beds")).to_have_count(0)
        expect(button(page, "Remove tag mine")).to_be_visible()
        expect(count(page)).to_have_text("2 changes, not saved yet")


def test_another_result_does_not_count_what_the_first_one_filled(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Undoing the second one brings back the values of the first."""
    other = {**BEDROOM, "id": 2, "title": "Another room", "date_start": 1890}
    museum.answers["/search"] = {"data": [BEDROOM, other]}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        look_up_bedroom(page)
        button(page, "Use everything found").click()
        result(page, "Another room").click()
        told = fill_box(page)
        expect(told).to_contain_text("Nothing of this result filled in yet.")
        button(page, "Use everything found").click()
        expect(told).to_contain_text("2 fields filled in from Museum.")
        button(page, "Undo all").click()
        expect(text(page, "Title")).to_have_value("The Bedroom")
        expect(text(page, "Year")).to_have_value("1889")
        expect(button(page, "Undo title")).to_be_visible()


def test_nothing_of_a_result_comes_back_after_undoing_it(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Not even from under a value that another result filled in later."""
    other = {**BEDROOM, "id": 2, "title": "Another room"}
    museum.answers["/search"] = {"data": [BEDROOM, other]}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        look_up_bedroom(page)
        button(page, "Use everything found").click()
        result(page, "Another room").click()
        button(page, "Use this title").click()
        result(page, "The Bedroom").click()
        button(page, "Undo all").click()
        expect(text(page, "Title")).to_have_value("Another room")
        expect(text(page, "Year")).to_have_value("")
        button(page, "Undo title").click()
        expect(text(page, "Title")).to_have_value("Sunset One")


# Holds what lights up, which is gone when it is over.
HOLD_LIGHT = ".found-flash { animation-play-state: paused !important }"


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_only_what_was_just_filled_in_lights_up(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    """Not when the form comes back, and not when an older value does."""
    other = {**BEDROOM, "id": 2, "title": "Another room"}
    museum.answers["/search"] = {"data": [BEDROOM, other]}
    options = {"screen": screen, **ADD, **MOVING}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **options) as page:
        wait_until_still(page)
        look_up_bedroom(page)
        wait_until_still(page)
        expect(filled_flashes(page)).to_have_count(0)
        held = page.add_style_tag(content=HOLD_LIGHT)
        button(page, "Use everything found").click()
        expect(filled_flashes(page)).to_have_count(5)
        if screen == PHONE:
            button(page, "Look again").click()
            wait_until_still(page)
            button(page, "Back").click()
            wait_until_still(page)
            expect(button(page, "Undo year")).to_be_visible()
        else:
            held.evaluate("(style) => style.remove()")
        expect(filled_flashes(page)).to_have_count(0)

        if screen == DESKTOP:
            page.add_style_tag(content=HOLD_LIGHT)
            result(page, "Another room").click()
            button(page, "Use this title").click()
            expect(filled_flashes(page)).to_have_count(1)
            page.evaluate(
                "document.getAnimations().forEach((motion) => motion.finish())"
            )
            expect(filled_flashes(page)).to_have_count(0)
            button(page, "Undo title").click()
            expect(text(page, "Title")).to_have_value("The Bedroom")
            expect(filled_flashes(page)).to_have_count(0)
