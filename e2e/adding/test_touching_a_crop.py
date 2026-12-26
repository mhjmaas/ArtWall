"""Moving and zooming the picture behind the Frame with fingers, checked by the file that is
saved."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    label,
    wall_to_add_to,
)
from pages.cropping import (
    TALL,
    Fingers,
    at,
    choice,
    crop_it,
    four_colors,
    is_at,
    the_crop,
    zooms_to,
)
from support.folder_walls import PHONE
from support.waiting import next_frames


@pytest.fixture
def phone(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """The wall on a screen that takes fingers. The plus is only there where there is
    room, so it is a large one."""
    with wall_to_add_to(browser, art_root, tmp_path, has_touch=True) as page:
        yield page


def test_one_finger_drags(phone: Page, art_root: Path) -> None:
    add(phone, four_colors(TALL))
    phone.set_viewport_size(PHONE)
    crop_it(phone)
    fingers = Fingers(phone)
    start, end = at(phone, 0.5, 0.5), at(phone, 0.5, 0.2)
    fingers.down(start)
    fingers.glide([start], [end])
    fingers.leave()
    next_frames(phone)
    assert phone.evaluate("scrollY") == 0
    is_at(phone, art_root, 0.5, 0.2)


def test_two_fingers_zoom_and_move(phone: Page, art_root: Path) -> None:
    add(phone, four_colors(TALL))
    crop_it(phone)
    fingers = Fingers(phone)
    start = [at(phone, 0.4, 0.5), at(phone, 0.6, 0.5)]
    # Twice as far from each other, around another middle.
    end = [at(phone, 0.35, 0.4), at(phone, 0.75, 0.4)]
    fingers.down(*start)
    fingers.glide(start, end)
    fingers.leave()
    zooms_to(phone, "2.0 times")
    assert phone.evaluate("[scrollY, visualViewport.scale]") == [0, 1]
    is_at(phone, art_root, 0.55, 0.4)


def test_nothing_jumps_when_one_of_two_fingers_is_lifted(
    phone: Page, art_root: Path
) -> None:
    add(phone, four_colors(TALL))
    crop_it(phone)
    fingers = Fingers(phone)
    start = [at(phone, 0.4, 0.5), at(phone, 0.6, 0.5)]
    end = [at(phone, 0.3, 0.5), at(phone, 0.7, 0.5)]
    fingers.down(*start)
    fingers.glide(start, end)
    fingers.lift_second(end[1])
    # The other one goes on from there.
    fingers.glide([end[0]], [at(phone, 0.4, 0.6)])
    fingers.leave()
    zooms_to(phone, "2.0 times")
    is_at(phone, art_root, 0.6, 0.6)


def test_a_double_tap_zooms_in_there(phone: Page, art_root: Path) -> None:
    add(phone, four_colors(TALL, (0.3, 0.5)))
    crop_it(phone)
    fingers = Fingers(phone)
    spot = at(phone, 0.3, 0.5)
    fingers.tap(spot)
    fingers.tap(spot)
    zooms_to(phone, "2.0 times")
    assert phone.evaluate("visualViewport.scale") == 1
    is_at(phone, art_root, 0.3, 0.5)


def test_elsewhere_the_page_scrolls(phone: Page) -> None:
    add(phone, four_colors((800, 1100)))
    phone.set_viewport_size({"width": 390, "height": 500})
    crop_it(phone)
    fingers = Fingers(phone)
    heading = label(phone).get_by_role("heading", level=1).bounding_box()
    assert heading
    start = (heading["x"] + 20, heading["y"] + 5)
    end = (start[0], start[1] - 120)
    fingers.down(start)
    fingers.glide([start], [end])
    fingers.leave()
    phone.wait_for_function("scrollY > 50")
    # Nothing holds the page once the picture is whole again.
    choice(phone, "Whole picture").check()
    expect(the_crop(phone)).to_have_count(0)
    phone.evaluate("scrollTo(0, 0)")
    phone.mouse.move(*at(phone, 0.5, 0.5))
    phone.mouse.wheel(0, 100)
    phone.wait_for_function("scrollY > 50")
