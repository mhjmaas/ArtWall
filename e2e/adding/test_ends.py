"""Browser coverage for the motion where adding a picture ends: on the page of the work,
or back at the wall without it."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    go_on,
    hung,
    picture,
    wall_to_add_to,
)
from pages.controls import press_kind
from pages.detail import label_of
from pages.edit_form import button
from pages.edit_move import MOVING, moved_down, wait_until_still, watched_move
from pages.wall import artwork_link
from pages.zoom import moved, watched_zoom

COMES_BACK = {"edit-actions-back", "edit-fade-in"}


@pytest.fixture
def moving(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """The first step with a picture, in a browser that moves things."""
    with wall_to_add_to(browser, art_root, tmp_path, **MOVING) as page:
        add(page, picture(1200, 900))
        expect(hung(page)).to_be_visible()
        yield page


def fill_in_all(page: Page) -> None:
    """Fill in what adding needs, and wait until nothing moves."""
    go_on(page)
    wait_until_still(page)
    choose_folder(page, "Albums")
    wait_until_still(page)
    press_kind(page, "Art")


def test_the_form_becomes_the_label_of_the_work(moving: Page) -> None:
    """The buttons under it come along with its foot, and the card that tells that it
    was added comes up after them."""
    fill_in_all(moving)
    form = moving.locator(".edit-form").bounding_box()
    saving = watched_move(moving, add_button(moving).click)
    assert saving["old(edit-card)"] == {"edit-fade-out"}
    assert saving["new(edit-card)"] == {"edit-fade-in"}
    assert saving["new(edit-actions)"] == COMES_BACK
    assert saving["new(edit-added)"] == {"added-card-comes"}
    # The picture glides by itself, so that the frame can take its shape.
    assert {"old(edit-artwork)", "new(edit-artwork)"} <= saving.keys()
    assert {"old(edit-picture)", "new(edit-picture)"} <= saving.keys()
    label = label_of(moving).bounding_box()
    assert form and label
    shrunk = form["y"] + form["height"] - label["y"] - label["height"]
    assert shrunk > 0
    assert moved_down(moving) == pytest.approx(shrunk, abs=1)
    expect(moving.get_by_text("Added to “Albums”")).to_be_visible()
    expect(moving.get_by_role("main")).to_be_focused()


def test_the_card_goes_on_the_way_back_to_the_wall(moving: Page) -> None:
    """By itself, beside the label that shrinks. It makes room for the form with the
    buttons above it."""
    fill_in_all(moving)
    watched_move(moving, add_button(moving).click)
    editing = watched_move(moving, button(moving, "Add details").click)
    assert editing["old(edit-added)"] == editing["old(edit-actions)"]
    closing = watched_move(moving, button(moving, "Cancel").click)
    assert closing["new(edit-added)"] == COMES_BACK
    seen = watched_zoom(moving, moving.get_by_role("link", name="Back to wall").click)
    assert moved(seen, "::view-transition-old(zoom-added)") == {"added-card-goes"}
    assert moved(seen, "::view-transition-old(zoom-label)") == {"zoom-label-shrink"}
    expect(artwork_link(moving, "Harbor")).to_be_visible()


def test_a_crop_moves_with_its_frame(moving: Page) -> None:
    """What was cut off of it must not show on the way."""
    moving.get_by_text("Crop to 16:9").click()
    fill_in_all(moving)
    saving = watched_move(moving, add_button(moving).click)
    assert {"old(edit-artwork)", "new(edit-artwork)"} <= saving.keys()
    assert not [part for part in saving if "edit-picture" in part]


@pytest.mark.parametrize("way", ["cancel", "back", "second step", "question"])
def test_leaving_steps_back_to_the_wall(moving: Page, way: str) -> None:
    """The Frame recedes, and has no place on the wall to go to."""

    def leave() -> None:
        if way == "back":
            moving.go_back()
        elif way == "second step":
            moving.keyboard.press("Escape")
        elif way == "question":
            answer(moving, "Leave")
        else:
            button(moving, "Cancel").click()

    if way == "second step":
        go_on(moving)
        wait_until_still(moving)
    elif way == "question":
        moving.get_by_text("Crop to 16:9").click()
        button(moving, "Cancel").click()
    seen = watched_zoom(moving, leave)
    assert "zoom-leave" in moved(seen, "::view-transition-old(zoom-artwork)")
    assert not moved(seen, "::view-transition-new(zoom-artwork)")
    assert moved(seen, "::view-transition-old(zoom-label)") == {"zoom-label-shrink"}
    assert "camera" in moved(seen, "::view-transition-new(root)")
    expect(artwork_link(moving, "Dawn")).to_be_visible()
