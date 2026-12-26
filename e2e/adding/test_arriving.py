"""What the Frame shows until the picture hangs in it: its mat, a window in the shape of
the picture, and how much of the picture is sent."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    FITS,
    WITH_A_MAT,
    add,
    hung,
    label,
    picture,
    screen,
    sending_bar,
    wall_to_add_to,
)
from pages.arriving import (
    daylight,
    hold_drawing,
    hold_reading,
    let_go,
    shape_of,
    window_in_mat,
)
from pages.connection import PREVIEW, SENDING, slowly
from pages.frames import wall_with_frames
from support.fake_frame import FakeFrame
from support.waiting import wait_until

BLACK = "rgb(0, 0, 0)"
POLAR = "rgb(238, 238, 234)"
READY = "Getting your picture ready…"
LARGE_TIFF = (1500, 1000)  # 4.5 MB


def test_the_mat_is_there_before_the_picture(page: Page) -> None:
    hold_reading(page)
    add(page, picture(2400, 3000))
    expect(screen(page)).to_have_css("background-color", POLAR)
    expect(label(page)).to_contain_text(READY)
    expect(window_in_mat(page)).to_have_count(0)
    expect(hung(page)).to_have_count(0)
    let_go(page)
    expect(hung(page)).to_be_visible()
    expect(screen(page)).to_have_css("background-color", POLAR)
    expect(label(page)).not_to_contain_text(READY)
    expect(window_in_mat(page)).to_have_count(0)


def test_the_window_has_the_place_of_the_picture(page: Page) -> None:
    hold_drawing(page)
    add(page, picture(2400, 3000))
    window = window_in_mat(page)
    expect(window).to_be_visible()
    before = window.bounding_box()
    let_go(page)
    expect(label(page)).to_contain_text(WITH_A_MAT)
    after = hung(page).bounding_box()
    assert before and after
    for side in ("x", "y", "width", "height"):
        assert after[side] == pytest.approx(before[side], abs=1)


def test_the_picture_fades_in_over_the_window(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(
        browser, art_root, tmp_path, reduced_motion="no-preference"
    ) as page:
        hold_drawing(page)
        add(page, picture(2400, 3000))
        expect(window_in_mat(page)).to_be_visible()
        screen(page).evaluate(
            """(screen) => screen.addEventListener("animationend", (event) => {
                if (event.target.matches("img")) {
                    window.behind = screen.querySelectorAll(".mat-window").length;
                }
            })"""
        )
        let_go(page)
        # It stays until the picture is there, and goes then.
        page.wait_for_function("window.behind !== undefined")
        assert page.evaluate("window.behind") == 1
        expect(window_in_mat(page)).to_have_count(0)


def test_the_mat_slides_off_a_picture_that_fits(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(
        browser, art_root, tmp_path, reduced_motion="no-preference"
    ) as page:
        hold_drawing(page)
        add(page, picture(1920, 1080))
        expect(window_in_mat(page)).to_be_visible()
        expect(screen(page)).to_have_css("background-color", POLAR)
        expect(daylight(page)).to_have_count(1)
        screen(page).evaluate(
            """(screen) => screen.addEventListener("transitionrun", (event) => {
                (window.moved ??= []).push(event.propertyName);
            })"""
        )
        let_go(page)
        expect(label(page)).to_contain_text(FITS)
        expect(screen(page)).to_have_css("background-color", BLACK)
        expect(screen(page)).to_have_css("--mat-width", "0%")
        assert "--mat-width" in page.evaluate("window.moved")
        expect(daylight(page)).to_have_count(0)
        expect(window_in_mat(page)).to_have_count(0)


@pytest.mark.parametrize("orientation", [1, 6])
def test_the_window_is_cut_while_a_tiff_is_sent(
    page: Page, tmp_path: Path, orientation: int
) -> None:
    previews: list[Route] = []
    page.route(PREVIEW, previews.append)
    exif = Image.Exif()
    exif[274] = orientation
    ratio = 1.5 if orientation == 1 else 1 / 1.5
    bar = sending_bar(page)

    def halfway() -> bool:
        return 5 < int(bar.get_attribute("aria-valuenow") or 0) < 95

    with slowly(page, 1_000_000):
        add(page, picture(*LARGE_TIFF, "TIFF", "Harbor.tif", exif=exif))
        wait_until(page, halfway, "a part to be sent")
        # On the mat, in the shape that the file tells, and not on the label as well.
        assert shape_of(bar) == pytest.approx(ratio, abs=0.02)
        expect(label(page).get_by_role("progressbar")).to_have_count(0)
        expect(label(page)).to_contain_text("Sending your picture, ")
        expect(window_in_mat(page)).to_have_count(0)
    expect(label(page)).to_contain_text("Making a preview…")
    expect(bar).to_have_count(0)
    assert shape_of(window_in_mat(page)) == pytest.approx(ratio, abs=0.02)
    wait_until(page, lambda: len(previews) == 1, "the page to ask for a preview")
    previews[0].continue_()
    expect(hung(page)).to_be_visible()


def test_a_frame_without_mats_waits_on_black(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    nothing = {
        "practice": False,
        "mat_types": [],
        "mat_colors": [],
        "default_mat_type": None,
        "mats_status": "none",
        "start_mat": None,
        "remembered_mat": None,
    }
    with wall_with_frames(browser, tmp_path, tv) as page:
        page.route("**/api/sender?frame=*", lambda route: route.fulfill(json=nothing))
        page.route(SENDING, lambda _: None)  # No answer comes.
        add(page, picture(*LARGE_TIFF, "TIFF", "Harbor.tif"))
        expect(screen(page)).to_have_css("background-color", BLACK)
        # Without a mat to cut, the label tells it.
        expect(label(page).get_by_role("progressbar")).to_have_count(1)
        expect(window_in_mat(page)).to_have_count(0)
