"""Browser coverage for the Frame and the card that move between the two steps."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    details,
    folder_button,
    folder_list,
    folder_row,
    hung,
    label,
    picture,
    use_folder,
    wall_to_add_to,
)
from pages.edit_form import button
from pages.edit_move import MOVING, press_together, wait_until_still, watched_move
from support.folder_walls import PHONE

CARD_CHANGES = {
    "old(edit-card)": {"edit-fade-out"},
    "new(edit-card)": {"edit-fade-in"},
}
FRAME = {"old(edit-artwork)", "new(edit-artwork)"}


@pytest.fixture
def moving(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """The first step with a picture, in a browser that moves things."""
    with wall_to_add_to(browser, art_root, tmp_path, **MOVING) as page:
        add(page, picture(1200, 900))
        expect(hung(page)).to_be_visible()
        yield page


def assert_card_changes(parts: dict[str, set[str]]) -> None:
    """Check that the Frame glides, and that one card grows into the other."""
    assert parts.keys() >= FRAME
    assert parts.items() >= CARD_CHANGES.items()


@pytest.mark.parametrize("screen", [None, PHONE])
def test_the_label_grows_into_the_details_and_back(
    moving: Page, screen: dict[str, int] | None
) -> None:
    """The Frame glides to its other place meanwhile."""
    if screen:
        moving.set_viewport_size({"width": screen["width"], "height": screen["height"]})
    assert_card_changes(watched_move(moving, button(moving, "Next").click))
    expect(details(moving)).to_be_visible()

    assert_card_changes(watched_move(moving, button(moving, "Back").click))
    expect(label(moving)).to_be_visible()


def test_the_list_of_folders_grows_out_of_the_form_and_back(moving: Page) -> None:
    button(moving, "Next").click()
    wait_until_still(moving)
    assert_card_changes(watched_move(moving, folder_button(moving).click))
    expect(folder_list(moving)).to_be_visible()

    folder_row(moving, "Albums").click()
    assert_card_changes(watched_move(moving, use_folder(moving).click))
    expect(folder_button(moving)).to_be_focused()
    expect(folder_button(moving)).to_contain_text("Albums")


def test_the_rest_of_a_crop_only_fades(moving: Page) -> None:
    """It stays on the wall around the first place of the Frame."""
    moving.get_by_text("Crop to 16:9").click()
    onward = watched_move(moving, button(moving, "Next").click)
    assert onward["old(edit-crop-rest)"] == {"edit-fade-out"}
    assert "new(edit-crop-rest)" not in onward

    back = watched_move(moving, button(moving, "Back").click)
    assert back["new(edit-crop-rest)"] == {"edit-fade-in"}
    assert "old(edit-crop-rest)" not in back


def test_going_back_just_before_adding_stays_with_what_is_saved(moving: Page) -> None:
    """The step waits a frame, and a picture that is being saved is not left."""
    button(moving, "Next").click()
    wait_until_still(moving)
    folder_button(moving).click()
    folder_row(moving, "Albums").click()
    use_folder(moving).click()
    wait_until_still(moving)
    details(moving).get_by_role("button", name="Art", exact=True).click()
    moving.route("**/api/**", lambda route: None)
    press_together(moving, "Back", "Add picture")
    wait_until_still(moving)
    expect(details(moving)).to_be_visible()


def test_the_steps_change_at_once_without_motion(page: Page) -> None:
    add(page, picture(1200, 900))
    expect(hung(page)).to_be_visible()
    page.evaluate(
        """() => {
            window.moves = 0;
            document.startViewTransition = () => { window.moves += 1; };
        }"""
    )
    button(page, "Next").click()
    expect(details(page)).to_be_visible()
    button(page, "Back").click()
    expect(label(page)).to_be_visible()
    assert page.evaluate("window.moves") == 0
