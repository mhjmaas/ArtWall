"""Browser coverage for the motion between the parts of Settings and their levels: from
which side the words come, and what stays where it is."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.setup import (
    open_part,
    part_button,
    part_card,
    parts_menu,
    title,
    wait_until_foot_is_still,
    way_up,
    words,
)
from pages.setup_motion import (
    card_height,
    drawn_ends,
    frozen,
    glides,
    moving_page,
    note_glides,
)
from pages.sources import ADD, OVERVIEW, WIKIDATA, opened_sources, row
from support.folder_walls import DESKTOP, PHONE
from support.waiting import next_frames, released, wait_until


def test_words_come_from_where_the_part_is(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(
        browser, art_root, tmp_path, reduced_motion="no-preference"
    ) as page:
        moving_page(page)
        # The card is higher once it has the sources, and only then its foot can glide.
        row(page, WIKIDATA).wait_for()
        next_frames(page)
        # Neither the first look nor a reload moves.
        assert frozen(page) == {"way": "none", "opacity": "1", "times": {}}
        menu = parts_menu(page).bounding_box()

        open_part(page, "Curator’s log")
        found = frozen(page)
        assert (found["way"], found["opacity"]) == ("0px 20px", "0")
        assert found["times"]["setup-words"] == 300
        assert found["times"]["ink"] == 250
        # The foot starts where it was.
        assert found["times"]["surface"] == 300

        open_part(page, "Metadata sources")
        assert frozen(page)["way"] == "0px -20px"

        # What is on its way can be pressed at once.
        row(page, WIKIDATA).click(force=True)
        expect(title(page)).to_have_text(WIKIDATA)
        found = frozen(page)
        assert found["way"] == "44px"
        assert found["times"]["setup-words"] == found["times"]["setup-up"] == 350

        way_up(page, "All sources").click(force=True)
        expect(title(page)).to_have_text(OVERVIEW)
        assert frozen(page)["way"] == "-44px"
        assert parts_menu(page).bounding_box() == menu


def test_on_a_phone_the_menu_and_its_parts_are_levels(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(
        browser, art_root, tmp_path, PHONE, reduced_motion="no-preference"
    ) as page:
        moving_page(page)
        assert frozen(page)["times"] == {}
        way_up(page, "Settings").click()
        part_button(page, "Your Frames").wait_for()
        assert frozen(page)["way"] == "-44px"
        part_button(page, "Your Frames").click(force=True)
        expect(title(page)).to_have_text("Your Frame")
        assert frozen(page)["way"] == "44px"
        assert page.evaluate("document.documentElement.scrollWidth") == PHONE["width"]


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_nothing_moves_with_reduced_motion(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        row(page, WIKIDATA).click()
        way_up(page, "All sources").wait_for()
        # An animation without a duration is over at once.
        assert page.evaluate(
            "document.getAnimations().every((one) => one.playState === 'finished')"
        )
        assert (
            words(part_card(page)).evaluate(
                "(words) => getComputedStyle(words).translate"
            )
            == "none"
        )


def test_the_foot_of_the_card_glides_to_its_new_height(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """And on to that of what was still loading, however long that takes."""
    with opened_sources(
        browser, art_root, tmp_path, reduced_motion="no-preference"
    ) as page:
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        note_glides(page)
        before = card_height(page)
        held: list[Route] = []
        page.route("**/api/lists", held.append, times=1)
        open_part(page, "Styles, tags and collections")
        wait_until(page, lambda: bool(held), "the request for the lists")
        wait_until_foot_is_still(page)
        # As high as the menu, with only a word that it is loading.
        low = card_height(page)
        released(page, held[0])
        page.get_by_role("list", name="Styles").wait_for()
        wait_until_foot_is_still(page)

        found = glides(page)
        assert found[0][0] == before
        assert low in [end for _, end in found]
        assert found[-1][0] < found[-1][1] == card_height(page)
        assert not errors


def test_only_what_is_drawn_of_the_card_glides(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The card itself has its new height at once: Safari jerks the words in a card that
    changes its height while they move."""
    with opened_sources(
        browser, art_root, tmp_path, reduced_motion="no-preference"
    ) as page:
        moving_page(page)
        # The card grows once the sources are there, a moment after its title.
        row(page, WIKIDATA).wait_for()
        before = part_card(page).bounding_box()
        assert before
        part_card(page).get_by_role("button", name=ADD).click()
        expect(title(page)).to_have_text("New source")

        found = drawn_ends(page)
        start = before["y"] + before["height"]
        assert found["card"] > start + 40
        assert found["surface"] == pytest.approx(start, abs=0.1)
        # The buttons come along with it, and no words show under them.
        assert found["foot"] == pytest.approx(start, abs=0.1)
        assert found["words"] == pytest.approx(found["foot_start"], abs=0.1)
