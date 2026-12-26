"""Browser coverage for choosing a mat and sending an artwork."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, FloatRect, Locator, Route, expect

from pages.detail import label_of
from pages.frames import button, swatch
from pages.send_panel import (
    SENT_MESSAGE,
    connect,
    open_panel,
    tall_artwork,
    wait_until_held,
)
from support.addresses import plain
from support.fake_frame import FakeFrame
from support.numbered_walls import numbered_wall, piece_id, wait_for_detail
from support.waiting import released

FRAME = ".detail-picture .picture-opening"


def box_of(locator: Locator) -> FloatRect:
    """Return where a visible element is on the screen."""
    box = locator.bounding_box()
    assert box is not None
    return box


def test_mat_is_shown_around_the_whole_artwork_and_sent(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """What the page shows is what is sent, and the result names the Frame.

    A tall work that does not fit 16:9 starts with Shadowbox in Polar.
    """
    with tall_artwork(browser, tmp_path, tv) as page:
        open_panel(page)
        title = "Send to the Living Room Frame"
        expect(page.get_by_role("heading", level=1)).to_have_text(title)
        expect(page.get_by_role("region", name=title)).to_be_focused()
        assert label_of(page).count() == 0
        # A tall work starts with Shadowbox in Polar, not with "None".
        expect(swatch(page, "Shadowbox")).to_be_checked()
        expect(swatch(page, "Polar")).to_be_checked()

        # The mat is around the whole artwork.
        frame, picture = page.locator(FRAME), page.get_by_role("img", name="Tall")
        expect(frame).to_have_css("background-color", "rgb(232, 230, 231)")
        screen, matted = box_of(frame), box_of(picture)
        assert screen["width"] / screen["height"] == pytest.approx(16 / 9, abs=0.01)
        assert matted["height"] == pytest.approx(screen["height"] * 0.78, abs=1)
        assert matted["width"] / matted["height"] == pytest.approx(3 / 4, abs=0.01)
        middle = screen["x"] + screen["width"] / 2
        assert matted["x"] + matted["width"] / 2 == pytest.approx(middle, abs=1)

        swatch(page, "Navy").check()
        expect(frame).to_have_css("background-color", "rgb(39, 53, 74)")
        matted = box_of(picture)
        assert matted["height"] == pytest.approx(screen["height"] * 0.78, abs=1)
        assert matted["width"] / matted["height"] == pytest.approx(3 / 4, abs=0.01)
        assert matted["x"] + matted["width"] / 2 == pytest.approx(middle, abs=1)

        with page.expect_request("**/send") as sent:
            button(page, "Send now").click()
        assert sent.value.post_data_json["mat"] == {
            "type": "shadowbox",
            "color": "navy",
        }
        expect(page.get_by_text(SENT_MESSAGE)).to_be_in_viewport()
        expect(page.get_by_role("heading", level=1)).to_have_text("Tall")
        expect(button(page, "Send again")).to_be_focused()
        expect(frame).to_have_css("background-color", "rgb(39, 53, 74)")
        dot = page.get_by_role("img", name="On the Living Room Frame")
        expect(dot).to_be_visible()
        assert [one.mat for one in tv.uploads] == ["shadowbox_navy"]


def test_cancel_restores_the_artwork(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """The artwork hangs in its own shape again, without the mat."""
    with tall_artwork(browser, tmp_path, tv) as page:
        frame = page.locator(FRAME)
        before = box_of(frame)
        open_panel(page)
        swatch(page, "Wide").check()
        button(page, "Cancel").click()
        label_of(page).wait_for()
        assert box_of(frame) == before
        assert box_of(page.get_by_role("img", name="Tall")) == before
        expect(button(page, "Send to Frame")).to_be_focused()
        open_panel(page)
        # A tall work starts with Shadowbox in Polar again.
        expect(swatch(page, "Shadowbox")).to_be_checked()
        expect(swatch(page, "Polar")).to_be_checked()


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_changing_the_mat_moves_only_when_motion_is_welcome(
    browser: Browser, tmp_path: Path, tv: FakeFrame, motion: str
) -> None:
    """The artwork makes room for the mat, or is simply there."""
    with tall_artwork(browser, tmp_path, tv, reduced_motion=motion) as page:
        open_panel(page)
        swatch(page, "Wide").check()
        moving = page.locator(FRAME).evaluate("(node) => node.getAnimations().length")
        assert (moving == 0) == (motion == "reduce")


def test_mats_that_fail_to_load_can_be_asked_for_again(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """Nothing can be sent before the mats are known."""
    with tall_artwork(browser, tmp_path, tv) as page:
        page.route("**/api/sender?*", lambda route: route.fulfill(status=502))
        button(page, "Send to Frame").click()
        expect(page.get_by_role("alert")).to_contain_text("mats could not be loaded")
        expect(button(page, "Send now")).to_be_disabled()
        page.unroute("**/api/sender?*")
        button(page, "Try again").click()
        swatch(page, "Thin").check()
        expect(button(page, "Send now")).to_be_enabled()


def test_send_goes_on_when_the_panel_or_the_artwork_is_left(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """Its result shows with the artwork it is about, and nowhere else."""
    wide = {"width": 1440, "height": 900}
    with numbered_wall(browser, tmp_path, 3, viewport=wide) as page:
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        connect(page, tv)
        held: list[Route] = []
        page.route("**/send", held.append)
        page.locator("[data-artwork-id]").first.click()
        wait_for_detail(page, "Piece 000")
        open_panel(page)
        swatch(page, "Navy").check()
        button(page, "Send now").click()
        wait_until_held(page, held)
        button(page, "Cancel").click()
        label_of(page).wait_for()
        screen = page.locator(".detail-picture [data-screen]")
        assert screen.count() == 0
        held[0].continue_()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_visible()
        expect(screen).to_have_css("background-color", "rgb(39, 53, 74)")

        button(page, "Send again").click()
        expect(page.get_by_text("Now on the")).to_have_count(0)
        button(page, "Send now").click()
        wait_until_held(page, held, 2)
        button(page, "Next artwork").click()
        wait_for_detail(page, "Piece 001")
        label_of(page).wait_for()
        released(page, held[1])
        assert page.get_by_text("Now on the").count() == 0

        open_panel(page)
        button(page, "Send now").click()
        wait_until_held(page, held, 3)
        page.get_by_role("link", name="Back to wall").click()
        page.locator("#wall").wait_for()
        released(page, held[2])
        assert errors == []


def test_keys_stay_with_the_panel_while_it_is_open(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """Arrows choose among the swatches, and Escape closes one thing at a time."""
    with numbered_wall(browser, tmp_path, 3) as page:
        connect(page, tv)
        page.locator("[data-artwork-id]").first.click()
        wait_for_detail(page, "Piece 000")
        button(page, "Send to Frame").focus()
        page.keyboard.press("Enter")
        swatch(page, "Shadowbox").wait_for()
        # A work that does not fit starts with Shadowbox in Polar.
        expect(swatch(page, "Shadowbox")).to_be_checked()
        expect(swatch(page, "Polar")).to_be_checked()
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Tab")
        expect(swatch(page, "Shadowbox")).to_be_focused()
        page.keyboard.press("ArrowRight")
        expect(swatch(page, "Wide")).to_be_checked()
        page.keyboard.press("Tab")
        expect(swatch(page, "Polar")).to_be_focused()
        page.keyboard.press("ArrowRight")
        expect(swatch(page, "Warm")).to_be_checked()
        expect(page.get_by_role("group", name="Color")).to_contain_text("Warm")
        assert piece_id(tmp_path, 0) in plain(page.url)

        page.keyboard.press("Escape")
        wait_for_detail(page, "Piece 000")
        expect(button(page, "Send to Frame")).to_be_focused()
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 001")
        page.keyboard.press("Escape")
        page.locator("#wall").wait_for()


@pytest.mark.parametrize("width", [360, 390, 640, 768, 820, 1180])
def test_ledge_has_room_for_sending_on_small_screens(
    browser: Browser, tmp_path: Path, tv: FakeFrame, width: int
) -> None:
    """Every control is whole, beside the others, and at least 44px for a finger."""
    viewport = {"width": width, "height": 800}
    with numbered_wall(browser, tmp_path, 3, viewport=viewport) as page:
        connect(page, tv)
        page.locator("[data-artwork-id]").nth(1).click()
        page.locator("main .detail-label").wait_for()
        ledge = page.get_by_role("banner")

        def names_in_a_row() -> list[str]:
            controls = ledge.locator("a, button").locator("visible=true").all()
            boxes = [box_of(control) for control in controls]
            edge = 0.0
            for box in boxes:
                assert box["x"] >= edge
                assert box["width"] >= 44 and box["height"] >= 44
                assert box["y"] >= box_of(ledge)["y"]
                assert box["y"] + box["height"] <= viewport["height"]
                edge = box["x"] + box["width"]
            assert edge <= width
            return [
                control.get_attribute("aria-label") or control.inner_text().strip()
                for control in controls
            ]

        assert names_in_a_row() == [
            "Back to wall",
            "Previous artwork",
            "Next artwork",
            "Favorite",
            "Send to Frame",
            *(["Random work"] if width >= 640 else []),
        ]
        open_panel(page)
        assert names_in_a_row() == ["Cancel", "Send now"]
        swatch(page, "Black").check()
        button(page, "Send now").click()
        expect(page.get_by_text(SENT_MESSAGE)).to_be_in_viewport(ratio=1)
