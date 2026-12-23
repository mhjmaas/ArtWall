"""Browser coverage for what goes along with the frame: the evening light and the
red dot."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, ViewportSize

from pages.detail import wait_for_details
from pages.edit_form import button
from pages.edit_move import MOVING
from pages.frames import button as visible_button
from pages.frames import frames_on, send_through_api, wall_with_frames
from pages.spotlight import assert_dot_goes_along, assert_light_goes_along
from pages.wall import artwork_link
from support.numbered_walls import numbered_wall, wait_for_detail

DESKTOP: ViewportSize = {"width": 1440, "height": 900}
PHONE: ViewportSize = {"width": 390, "height": 844}
EVENING = {**MOVING, "color_scheme": "dark"}


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_light_goes_along_with_the_frame(
    browser: Browser, tmp_path: Path, viewport: ViewportSize
) -> None:
    """From the wall to the page, to the form and the lookup, and all the way back."""
    with numbered_wall(browser, tmp_path, 12, viewport=viewport, **EVENING) as page:
        # No museum is asked anything.
        page.route("**/api/sources/*/search", lambda route: route.abort())
        opening = assert_light_goes_along(
            page, "zoom", artwork_link(page, "Piece 003").click
        )
        wait_for_detail(page, "Piece 003")
        wait_for_details(page)
        hung = page.locator(".detail-picture > .framed-picture").bounding_box()
        assert hung
        # It was on the way, where light that stays behind would be seen.
        assert opening[2] < hung["width"] - 5

        assert_light_goes_along(page, "edit", button(page, "Add details").click)
        assert_light_goes_along(page, "edit", button(page, "Look it up").click)
        page.get_by_role("region", name="Look it up").wait_for()
        assert_light_goes_along(page, "edit", lambda: page.keyboard.press("Escape"))
        assert_light_goes_along(page, "edit", button(page, "Cancel").click)
        assert_light_goes_along(page, "zoom", lambda: page.keyboard.press("Escape"))


def test_the_light_comes_closer_with_a_frame_opened_by_its_address(
    browser: Browser, tmp_path: Path
) -> None:
    """There is no zoom then, and both grow by the same motion."""
    with numbered_wall(browser, tmp_path, 3, viewport=DESKTOP, **EVENING) as page:
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")
        page.goto(urlsplit(page.url).path)
        wait_for_detail(page, "Piece 001")
        names = page.evaluate(
            """() => [['.detail-picture', null], ['.detail-hanging', '::before']]
                .map(([part, pseudo]) => getComputedStyle(
                    document.querySelector(part), pseudo).animationName)"""
        )
        assert names == ["detail-approach", "detail-approach"]


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_the_red_dot_goes_along_with_the_frame(
    browser: Browser, tmp_path: Path, viewport: ViewportSize
) -> None:
    """It stays beside the corner to the page, to the form, and all the way back."""
    with (
        frames_on("Living Room Frame") as (tv,),
        wall_with_frames(browser, tmp_path, tv, screen=dict(viewport)) as page,
    ):
        send_through_api(page, "Living Room Frame", "Beach")
        page.emulate_media(reduced_motion="no-preference")
        page.reload(wait_until="domcontentloaded")
        link = page.locator("#wall").get_by_role("link", name="on the Living Room")
        link.locator(".frame-dot").wait_for()

        assert_dot_goes_along(page, "zoom", link.click)
        wait_for_detail(page, "Beach")
        wait_for_details(page)
        edit = visible_button(page, "Add details")
        assert_dot_goes_along(page, "edit", edit.click)
        assert_dot_goes_along(page, "edit", button(page, "Cancel").click)
        assert_dot_goes_along(page, "zoom", lambda: page.keyboard.press("Escape"))
        # Its name would hold the next zoom, of another artwork that a Frame shows.
        link.locator(".frame-dot").wait_for()
        names = link.locator(".frame-dot").evaluate("(dot) => dot.style.cssText")
        assert names == ""
