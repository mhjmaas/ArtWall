"""Browser coverage for the label growing into the panel with the mats, and back."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.detail import label_of
from pages.edit_move import (
    MOVING,
    moved_down,
    press_together,
    wait_until_still,
    watched_move,
)
from pages.frames import button, swatch
from pages.send_panel import SENT_MESSAGE, connect, tall_artwork
from support.fake_frame import FakeFrame
from support.numbered_walls import numbered_wall, wait_for_detail
from support.waiting import released, wait_until

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}
# The artwork glides apart from its frame, which takes another shape.
PICTURE = {
    "group(edit-artwork)",
    "group(edit-picture)",
    "group(edit-picture-shade)",
}


def panel_foot(page: Page) -> float:
    """Return how far down the panel with the mats ends."""
    panel = page.locator(".send-panel").bounding_box()
    assert panel
    return panel["y"] + panel["height"]


def test_the_label_grows_into_the_panel_and_back(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """It moves as the form does, with the buttons at the foot of the card."""
    with tall_artwork(browser, tmp_path, tv, viewport=DESKTOP, **MOVING) as page:
        label = label_of(page).bounding_box()
        assert label

        opening = watched_move(page, button(page, "Send to Frame").click)
        assert opening["old(edit-card)"] == {"edit-fade-out"}
        assert opening["new(edit-card)"] == {"edit-fade-in"}
        assert opening["old(edit-actions)"] == {"edit-actions-away", "edit-fade-out"}
        assert opening.keys() >= PICTURE
        expect(page.locator(".send-panel")).to_be_focused()
        # The mats were there already, so it grew to its full height.
        grown = panel_foot(page) - label["y"] - label["height"]
        assert grown > 0
        assert moved_down(page) == pytest.approx(grown, abs=1)

        swatch(page, "Wide").check()
        closing = watched_move(page, button(page, "Cancel").click)
        assert closing["old(edit-card)"] == {"edit-fade-out"}
        assert closing["new(edit-card)"] == {"edit-fade-in"}
        assert closing["new(edit-actions)"] == {"edit-actions-back", "edit-fade-in"}
        assert closing.keys() >= PICTURE
        expect(button(page, "Send to Frame")).to_be_focused()


def test_the_panel_that_closes_after_a_send_moves_too(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv, viewport=DESKTOP, **MOVING) as page:
        button(page, "Send to Frame").click()
        swatch(page, "Wide").check()
        wait_until_still(page)

        closing = watched_move(page, button(page, "Send now").click)
        assert closing["new(edit-card)"] == {"edit-fade-in"}
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()


def test_the_panel_opens_without_mats_that_take_long(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv, viewport=DESKTOP, **MOVING) as page:
        held: list[Route] = []
        page.route("**/api/sender?*", held.append)
        button(page, "Send to Frame").click()
        wait_until(page, lambda: len(held) == 1, "the mats")
        expect(page.get_by_text("Loading the mats…")).to_be_visible()
        released(page, held[0])
        expect(swatch(page, "None")).to_be_visible()


def test_the_panel_and_its_ledge_move_on_a_phone(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv, viewport=PHONE, **MOVING) as page:
        opening = watched_move(page, button(page, "Send to Frame").click)
        assert opening["new(edit-card)"] == {"edit-fade-in"}
        assert opening.keys() >= PICTURE
        closing = watched_move(page, button(page, "Cancel").click)
        assert closing["new(edit-card)"] == {"edit-fade-in"}


@pytest.mark.parametrize(
    "names",
    [("Next artwork", "Send to Frame"), ("Send to Frame", "Next artwork")],
    ids=["step first", "send first"],
)
def test_a_step_at_the_same_time_does_not_open_the_panel(
    browser: Browser, tmp_path: Path, tv: FakeFrame, names: tuple[str, str]
) -> None:
    """The panel was asked for with the artwork before."""
    with numbered_wall(browser, tmp_path, 3, viewport=DESKTOP, **MOVING) as page:
        connect(page, tv)
        page.locator("[data-artwork-id]").first.click()
        wait_for_detail(page, "Piece 000")
        button(page, "Send to Frame").wait_for()
        press_together(page, *names)
        wait_for_detail(page, "Piece 001")
        wait_until_still(page)
        expect(label_of(page)).to_be_visible()
        expect(page.locator(".send-panel")).to_have_count(0)


def test_the_form_goes_before_a_panel_that_waits(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv, viewport=DESKTOP, **MOVING) as page:
        page.route("**/api/sender?*", lambda _: None)
        press_together(page, "Send to Frame", "Add details")
        page.locator(".edit-form").wait_for()
        wait_until_still(page)
        button(page, "Cancel").click()
        expect(label_of(page)).to_be_visible()
        expect(page.locator(".send-panel")).to_have_count(0)
