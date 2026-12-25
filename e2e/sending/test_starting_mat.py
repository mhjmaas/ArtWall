"""Browser coverage for the mat that a work starts with in the send panel."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.frames import (
    SCREENS,
    address,
    button,
    choice,
    fits,
    frame_id,
    frames_on,
    swatch,
    wall_with_frames,
)
from pages.send_panel import SENT_MESSAGE, open_panel, tall_artwork
from pages.wall import artwork_link
from support.fake_frame import FakeFrame
from support.numbered_walls import wait_for_detail
from support.waiting import next_frames, released, wait_until

SENDER = "**/api/sender?*"
WIDE_NAVY = {"type": "modernwide", "color": "navy"}


def expect_mat(page: Page, type_: str, color: str | None = None) -> None:
    """Check which type is chosen, and which color, or that there is none."""
    expect(swatch(page, type_)).to_be_checked()
    colors = page.get_by_role("group", name="Color").locator(":checked")
    if color:
        expect(swatch(page, color)).to_be_checked()
    else:
        expect(colors).to_have_count(0)


def open_work(page: Page, title: str, send: str = "Send to Frame") -> None:
    """Open an artwork from the wall, and its send panel."""
    artwork_link(page, title).click()
    wait_for_detail(page, title)
    button(page, send).click()
    swatch(page, "None").wait_for()


def send_wide_navy(page: Page, title: str) -> None:
    """Send a work with that mat, as another device does."""
    works = page.request.get("/api/art").json()["items"]
    (work,) = [one["id"] for one in works if one["title"] == title]
    frame = frame_id(page, "Living Room Frame")
    sent = page.request.post(
        f"/api/art/{work.replace(' ', '%20')}/send",
        data={"frame": frame, "mat": WIDE_NAVY},
    )
    assert sent.ok, sent.text()


def tell(page: Page, without_type: str | None = None, **changes: Any) -> None:
    """Change what the server tells of the mats of a Frame."""

    def answer(route: Route) -> None:
        response = route.fetch()
        told = response.json() | changes
        types = told["mat_types"]
        told["mat_types"] = [one for one in types if one["id"] != without_type]
        route.fulfill(response=response, json=told)

    page.route("**/api/sender?frame=*", answer)


def connect_meanwhile(page: Page, tv: FakeFrame) -> None:
    """Connect a Frame from the open panel, and come back to it."""
    button(page, "Connect your Frame").click()
    address(page).fill(tv.address)
    button(page, "Connect").click()
    expect(page.get_by_text("QE50LS03FAUXXN")).to_be_visible()
    page.get_by_role("link", name="Back to the artwork").click()
    # Only the Frame has this color, and not the sample.
    swatch(page, "Turquoise").wait_for()


@pytest.mark.parametrize(
    ("pick", "mat"), [("Sage", ("Wide", "Sage")), ("Thin", ("Thin", "Navy"))]
)
def test_a_work_that_fits_starts_with_none_and_a_pick_uses_the_remembered_mat(
    browser: Browser, tmp_path: Path, tv: FakeFrame, pick: str, mat: tuple[str, str]
) -> None:
    with wall_with_frames(browser, tmp_path, tv) as page:
        send_wide_navy(page, "Square")
        open_work(page, "Beach")
        expect_mat(page, "None")

        swatch(page, pick).check()

        expect_mat(page, *mat)


def test_without_a_frame_the_sample_follows_the_shape(
    browser: Browser, tmp_path: Path
) -> None:
    with wall_with_frames(browser, tmp_path) as page:
        open_work(page, "Beach")
        expect_mat(page, "None")
        swatch(page, "Navy").check()
        expect_mat(page, "Shadowbox", "Navy")


def test_a_start_that_comes_late_or_after_an_error_is_still_used(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv) as page:
        held: list[Route] = []
        page.route(SENDER, held.append)
        button(page, "Send to Frame").click()
        expect(page.get_by_text("Loading the mats…")).to_be_visible()
        released(page, held[0])
        expect_mat(page, "Shadowbox", "Polar")

        button(page, "Cancel").click()
        button(page, "Send to Frame").click()
        wait_until(page, lambda: len(held) == 2, "the mats once more")
        held[1].fulfill(status=502)
        expect(page.get_by_role("alert")).to_contain_text("could not be loaded")
        page.unroute(SENDER)
        button(page, "Try again").click()
        expect_mat(page, "Shadowbox", "Polar")


def test_an_untouched_panel_takes_the_start_of_a_frame_that_is_connected(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with wall_with_frames(browser, tmp_path) as page:
        tell(page, start_mat=WIDE_NAVY)
        open_work(page, "Tall Trees")
        expect_mat(page, "Shadowbox", "Polar")

        connect_meanwhile(page, tv)

        expect_mat(page, "Wide", "Navy")


def test_none_stays_chosen_when_a_frame_is_connected(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with wall_with_frames(browser, tmp_path) as page:
        open_work(page, "Tall Trees")
        swatch(page, "None").check()

        connect_meanwhile(page, tv)

        expect_mat(page, "None")
        button(page, "Send now").click()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()
        assert tv.uploads[0].mat == "none"


def test_a_color_can_be_chosen_when_the_new_frame_lacks_the_picked_type(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with wall_with_frames(browser, tmp_path) as page:
        tell(page, without_type="modernwide")
        open_work(page, "Tall Trees")
        swatch(page, "Wide").check()
        connect_meanwhile(page, tv)

        swatch(page, "Navy").check()

        expect_mat(page, "Shadowbox", "Navy")


def test_the_picture_keeps_its_size_when_a_frame_is_connected(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """The sample mats are as wide as those of a real Frame."""

    def heights(page: Page) -> list[float]:
        found = []
        for name in ("Thin", "Shadowbox", "Wide"):
            swatch(page, name).check()
            next_frames(page)
            screen = page.locator(".detail-picture [data-screen]").bounding_box()
            picture = page.get_by_role("img", name="Tall Trees").bounding_box()
            assert screen and picture
            found.append(picture["height"] / screen["height"])
        return found

    with wall_with_frames(browser, tmp_path) as page:
        page.emulate_media(reduced_motion="reduce")
        open_work(page, "Tall Trees")
        sample = heights(page)
        connect_meanwhile(page, tv)
        assert heights(page) == pytest.approx(sample, abs=0.01)


def test_send_again_starts_with_what_was_sent(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """Changing the type keeps the color that was picked."""
    with tall_artwork(browser, tmp_path, tv) as page:
        open_panel(page)
        swatch(page, "Navy").check()
        swatch(page, "Wide").check()
        expect_mat(page, "Wide", "Navy")
        button(page, "Send now").click()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()

        button(page, "Send again").click()

        expect_mat(page, "Wide", "Navy")
        swatch(page, "None").check()
        button(page, "Send now").click()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()
        button(page, "Send again").click()
        expect_mat(page, "None")


def test_another_frame_has_a_start_of_its_own(browser: Browser, tmp_path: Path) -> None:
    with (
        frames_on("Living Room Frame", "Bedroom Frame") as tvs,
        wall_with_frames(browser, tmp_path, *tvs) as page,
    ):
        open_work(page, "Tall Trees", "Send to Living Room Frame")
        swatch(page, "Wide").check()
        swatch(page, "Navy").check()
        button(page, "Send now").click()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()

        button(page, "Choose another Frame").click()
        choice(page).get_by_role("button", name="Bedroom").click()
        button(page, "Send to Bedroom Frame").click()

        expect_mat(page, "Shadowbox", "Polar")


def test_a_failed_send_leaves_the_mats_as_they_are(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv) as page:
        open_panel(page)
        swatch(page, "Navy").check()
        asked: list[Route] = []
        page.route(SENDER, asked.append)
        tv.refuses = {"send_image"}

        button(page, "Send now").click()

        expect(page.get_by_role("alert")).to_contain_text("refused the work")
        next_frames(page)
        expect_mat(page, "Shadowbox", "Navy")
        assert asked == []


@SCREENS
def test_a_tv_without_mats_says_so_and_shows_the_work_on_black(
    browser: Browser, tmp_path: Path, tv: FakeFrame, screen: dict[str, int]
) -> None:
    tv.mats = False
    with wall_with_frames(browser, tmp_path, tv, screen=screen) as page:
        artwork_link(page, "Tall Trees").click()
        wait_for_detail(page, "Tall Trees")
        button(page, "Send to Frame").click()
        line = "This Frame offers no mats, so the rest of its screen stays black."
        expect(page.get_by_text(line)).to_be_visible()
        fits(page)
        button(page, "Send now").click()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()
        assert tv.uploads[0].mat == "none"


def test_a_tv_that_has_not_told_its_mats_says_so(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with wall_with_frames(browser, tmp_path, tv) as page:
        tell(
            page,
            mats_status="unknown",
            mat_types=[],
            mat_colors=[],
            default_mat_type=None,
            start_mat=None,
        )
        artwork_link(page, "Tall Trees").click()
        wait_for_detail(page, "Tall Trees")
        button(page, "Send to Frame").click()
        line = "This Frame has not told its mats yet, so the work starts without one."
        expect(page.get_by_text(line)).to_be_visible()
        expect(button(page, "Send now")).to_be_enabled()
