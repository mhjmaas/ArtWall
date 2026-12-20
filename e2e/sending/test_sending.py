"""Browser coverage for choosing a mat and sending an artwork."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, FloatRect, Locator, Page, Route, expect

from pages.detail import label_of, opened_artwork
from support.numbered_walls import numbered_wall, wait_for_detail

PRACTICE_MESSAGE = (
    "Practice send finished. No TV was contacted, because no Frame is connected yet."
)
FRAME = ".detail-picture .picture-opening"


def box_of(locator: Locator) -> FloatRect:
    """Return where a visible element is on the screen."""
    box = locator.bounding_box()
    assert box is not None
    return box


def button(page: Page, name: str) -> Locator:
    """Return the visible button with exactly this name."""
    return page.get_by_role("button", name=name, exact=True)


def swatch(page: Page, name: str) -> Locator:
    """Return the radio button of a mat type or color."""
    return page.get_by_role("radio", name=name, exact=True)


def open_panel(page: Page) -> None:
    """Open the choice of a mat."""
    button(page, "Send to Frame").click()
    swatch(page, "None").wait_for()


def wait_until_held(page: Page, held: list[Route], count: int = 1) -> None:
    """Wait until this many sends are on their way."""
    for _ in range(100):
        if len(held) >= count:
            return
        page.wait_for_timeout(25)
    raise AssertionError("Expected a send")


@contextmanager
def tall_artwork(browser: Browser, tmp_path: Path, **options: object) -> Iterator[Page]:
    """Open an artwork that is three by four."""
    (tmp_path / "art").mkdir()
    Image.new("RGB", (300, 400), (190, 80, 45)).save(tmp_path / "art" / "Tall.png")
    options.setdefault("reduced_motion", "reduce")
    with opened_artwork(
        browser, tmp_path / "art", tmp_path / "data", link_title="Tall", **options
    ) as page:
        yield page


def test_mat_is_shown_around_the_whole_artwork_and_sent(
    browser: Browser, tmp_path: Path
) -> None:
    """What the page shows is what is sent, and the result says it was practice."""
    with tall_artwork(browser, tmp_path) as page:
        open_panel(page)
        expect(page.get_by_role("heading", level=1)).to_have_text("Send to Frame")
        expect(page.get_by_role("region", name="Send to Frame")).to_be_focused()
        assert label_of(page).count() == 0
        expect(swatch(page, "None")).to_be_checked()
        assert page.get_by_role("group", name="Color").locator(":checked").count() == 0

        # Without a mat the TV leaves the rest of its screen black.
        frame, picture = page.locator(FRAME), page.get_by_role("img", name="Tall")
        expect(frame).to_have_css("background-color", "rgb(0, 0, 0)")
        screen, bare = box_of(frame), box_of(picture)
        assert screen["width"] / screen["height"] == pytest.approx(16 / 9, abs=0.01)
        assert bare["height"] == pytest.approx(screen["height"], abs=1)
        assert bare["width"] / bare["height"] == pytest.approx(3 / 4, abs=0.01)

        swatch(page, "Navy").check()
        expect(swatch(page, "Shadowbox")).to_be_checked()
        expect(frame).to_have_css("background-color", "rgb(39, 52, 74)")
        matted = box_of(picture)
        assert matted["height"] == pytest.approx(screen["height"] * 0.88, abs=1)
        assert matted["width"] / matted["height"] == pytest.approx(3 / 4, abs=0.01)
        middle = screen["x"] + screen["width"] / 2
        assert matted["x"] + matted["width"] / 2 == pytest.approx(middle, abs=1)

        with page.expect_request("**/send") as sent:
            button(page, "Send now").click()
        assert sent.value.post_data_json == {
            "mat": {"type": "shadowbox", "color": "navy"}
        }
        expect(page.get_by_text(PRACTICE_MESSAGE)).to_be_in_viewport()
        expect(page.get_by_role("heading", level=1)).to_have_text("Tall")
        expect(button(page, "Send to Frame")).to_be_focused()
        expect(frame).to_have_css("background-color", "rgb(39, 52, 74)")
        assert "Living Room" not in page.content()
        assert page.locator(".detail-hanging .send-dot").count() == 0


def test_cancel_restores_the_artwork(browser: Browser, tmp_path: Path) -> None:
    """The artwork hangs in its own shape again, without the mat."""
    with tall_artwork(browser, tmp_path) as page:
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
        expect(swatch(page, "None")).to_be_checked()


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
def test_changing_the_mat_moves_only_when_motion_is_welcome(
    browser: Browser, tmp_path: Path, motion: str
) -> None:
    """The artwork makes room for the mat, or is simply there."""
    with tall_artwork(browser, tmp_path, reduced_motion=motion) as page:
        open_panel(page)
        swatch(page, "Wide").check()
        moving = page.locator(FRAME).evaluate("(node) => node.getAnimations().length")
        assert (moving == 0) == (motion == "reduce")


def test_failed_send_keeps_the_mat_and_can_be_tried_again(
    browser: Browser, tmp_path: Path
) -> None:
    """Pressing more than once sends once, and a failure loses nothing."""
    with tall_artwork(browser, tmp_path) as page:
        held: list[Route] = []
        page.route("**/send", held.append)
        open_panel(page)
        swatch(page, "Sage").check()
        button(page, "Send now").dblclick()
        wait_until_held(page, held)
        expect(button(page, "Sending…")).to_have_attribute("aria-busy", "true")
        expect(swatch(page, "Navy")).to_be_disabled()
        button(page, "Sending…").click()
        page.wait_for_timeout(100)
        assert len(held) == 1

        held[0].fulfill(status=502, json={"detail": "The Frame does not answer."})
        expect(page.get_by_role("alert")).to_contain_text("The Frame does not answer.")
        expect(swatch(page, "Sage")).to_be_checked()
        assert page.get_by_text("Practice send").count() == 0

        button(page, "Try again").click()
        wait_until_held(page, held, 2)
        held[1].continue_()
        expect(page.get_by_text(PRACTICE_MESSAGE)).to_be_visible()


def test_mats_that_fail_to_load_can_be_asked_for_again(
    browser: Browser, tmp_path: Path
) -> None:
    """Nothing can be sent before the mats are known."""
    with tall_artwork(browser, tmp_path) as page:
        page.route("**/api/sender", lambda route: route.fulfill(status=502))
        button(page, "Send to Frame").click()
        expect(page.get_by_role("alert")).to_contain_text("mats could not be loaded")
        expect(button(page, "Send now")).to_be_disabled()
        page.unroute("**/api/sender")
        button(page, "Try again").click()
        swatch(page, "Thin").check()
        expect(button(page, "Send now")).to_be_enabled()


def test_send_goes_on_when_the_panel_or_the_artwork_is_left(
    browser: Browser, tmp_path: Path
) -> None:
    """Its result shows with the artwork it is about, and nowhere else."""
    wide = {"width": 1440, "height": 900}
    with numbered_wall(browser, tmp_path, 3, viewport=wide) as page:
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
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
        expect(page.get_by_text(PRACTICE_MESSAGE)).to_be_visible()
        expect(screen).to_have_css("background-color", "rgb(39, 52, 74)")

        open_panel(page)
        assert page.get_by_text("Practice send").count() == 0
        button(page, "Send now").click()
        wait_until_held(page, held, 2)
        button(page, "Next artwork").click()
        wait_for_detail(page, "Piece 001")
        label_of(page).wait_for()
        with page.expect_response("**/send"):
            held[1].continue_()
        page.wait_for_timeout(100)
        assert page.get_by_text("Practice send").count() == 0

        open_panel(page)
        button(page, "Send now").click()
        wait_until_held(page, held, 3)
        page.get_by_role("link", name="Back to wall").click()
        page.locator("#wall").wait_for()
        held[2].continue_()
        page.wait_for_timeout(100)
        assert errors == []


def test_keys_stay_with_the_panel_while_it_is_open(
    browser: Browser, tmp_path: Path
) -> None:
    """Arrows choose among the swatches, and Escape closes one thing at a time."""
    with numbered_wall(browser, tmp_path, 3) as page:
        page.locator("[data-artwork-id]").first.click()
        wait_for_detail(page, "Piece 000")
        button(page, "Send to Frame").focus()
        page.keyboard.press("Enter")
        swatch(page, "None").wait_for()
        page.keyboard.press("ArrowRight")
        page.keyboard.press("Tab")
        expect(swatch(page, "None")).to_be_focused()
        page.keyboard.press("ArrowRight")
        expect(swatch(page, "Thin")).to_be_checked()
        page.keyboard.press("Tab")
        expect(swatch(page, "Polar")).to_be_focused()
        page.keyboard.press("ArrowRight")
        expect(swatch(page, "Warm")).to_be_checked()
        assert "Piece_000" in page.url

        page.keyboard.press("Escape")
        wait_for_detail(page, "Piece 000")
        expect(button(page, "Send to Frame")).to_be_focused()
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 001")
        page.keyboard.press("Escape")
        page.locator("#wall").wait_for()


@pytest.mark.parametrize("width", [360, 390, 640, 768, 820, 1180])
def test_ledge_has_room_for_sending_on_small_screens(
    browser: Browser, tmp_path: Path, width: int
) -> None:
    """Every control is whole, beside the others, and at least 44px for a finger."""
    viewport = {"width": width, "height": 800}
    with numbered_wall(browser, tmp_path, 3, viewport=viewport) as page:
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
        expect(page.get_by_text(PRACTICE_MESSAGE)).to_be_in_viewport(ratio=1)
