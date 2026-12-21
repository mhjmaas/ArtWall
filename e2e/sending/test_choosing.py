"""Browser coverage for sending to one of several Frames, and the red dot."""

from __future__ import annotations

import re
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.frames import (
    SCREENS,
    button,
    choice,
    fits,
    frames_on,
    send_through_api,
    swatch,
    wall_with_frames,
)
from pages.wall import artwork_link
from support.fake_frame import ART_STORE_PICTURE
from support.numbered_walls import wait_for_detail
from support.waiting import released, wait_until


@SCREENS
def test_the_chevron_chooses_another_frame_and_sending_goes_there(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    with (
        frames_on("Living Room Frame", "Bedroom Frame") as (living_room, bedroom),
        wall_with_frames(
            browser, tmp_path, living_room, bedroom, screen=screen
        ) as page,
    ):
        send_through_api(page, "Bedroom Frame", "Square")
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        send = button(page, "Send to Living Room Frame")
        expect(send).to_contain_text("Send")
        fits(page)

        chevron = button(page, "Choose another Frame")
        chevron.click()
        rows = choice(page).get_by_role("button")
        expect(rows).to_have_count(2)
        expect(rows.nth(0)).to_have_attribute("aria-pressed", "true")
        expect(rows.nth(0)).to_contain_text("Nothing of yours yet")
        expect(rows.nth(1)).to_contain_text("Shows Square")
        fits(page)
        page.keyboard.press("Escape")
        expect(choice(page)).to_have_count(0)
        expect(chevron).to_be_focused()
        chevron.click()
        page.mouse.click(5, 5)
        expect(choice(page)).to_have_count(0)
        expect(send).to_be_visible()
        wait_for_detail(page, "Beach")

        page.keyboard.press("Tab")
        chevron.focus()
        page.keyboard.press("Enter")
        choice(page).wait_for()
        for _ in range(2):
            page.keyboard.press("Tab")
        expect(rows.nth(1)).to_be_focused()
        page.keyboard.press("Enter")

        expect(choice(page)).to_have_count(0)
        assert living_room.uploads == [] and len(bedroom.uploads) == 1
        button(page, "Send to Bedroom Frame").click()
        expect(page.get_by_role("heading", level=1)).to_have_text(
            "Send to the Bedroom Frame"
        )
        button(page, "Send now").click()

        expect(page.get_by_text("Now on the Bedroom Frame.")).to_be_visible()
        expect(button(page, "Send again to Bedroom Frame")).to_be_visible()
        dot = page.get_by_role("img", name="On the Bedroom Frame")
        expect(dot).to_be_in_viewport(ratio=1)
        fits(page)


def test_a_frame_that_is_off_does_not_hold_the_choice_back(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room Frame", "Bedroom Frame") as tvs,
        wall_with_frames(browser, tmp_path, *tvs) as page,
    ):
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        tvs[1].power = "standby"
        held = []
        page.route("**/check?*", held.append)
        button(page, "Choose another Frame").click()
        rows = choice(page).get_by_role("button")
        expect(rows).to_have_count(2)
        wait_until(page, lambda: len(held) == 2, "both checks")
        expect(rows.nth(1)).to_contain_text("Nothing of yours yet")
        for route in held:
            released(page, route)
        expect(rows.nth(1)).to_contain_text("Asleep")


def test_a_send_under_way_keeps_its_frame(browser: Browser, tmp_path: Path) -> None:
    with (
        frames_on("Living Room Frame", "Bedroom Frame") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        living_room.upload_gate = threading.Event()
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        button(page, "Send to Living Room Frame").click()
        button(page, "Send now").click()
        button(page, "Cancel").click()
        button(page, "Choose another Frame").click()
        choice(page).get_by_role("button", name=re.compile("Bedroom")).click()
        expect(button(page, "Send to Bedroom Frame")).to_be_visible()

        living_room.upload_gate.set()

        expect(page.get_by_text("Now on the Living Room Frame.")).to_be_visible()
        assert len(living_room.uploads) == 1 and bedroom.uploads == []


@pytest.mark.parametrize("width", [360, 390, 640, 768, 1000, 1180])
def test_the_ledge_has_room_for_the_name_of_a_frame(
    browser: Browser, tmp_path: Path, width: int
) -> None:
    screen = {"width": width, "height": 800}
    with (
        frames_on("Upstairs Living Room Frame", "Bedroom") as tvs,
        wall_with_frames(browser, tmp_path, *tvs, screen=screen) as page,
    ):
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        button(page, "Choose another Frame").wait_for()
        edge = 0.0
        controls = page.get_by_role("banner").locator("a, button")
        for control in controls.locator("visible=true").all():
            box = control.bounding_box()
            assert box and box["x"] >= edge - 0.5
            assert box["width"] >= 44 and box["height"] >= 44
            edge = box["x"] + box["width"]
        assert edge <= width
        if width < 768:
            words = page.locator(".send-words").locator("visible=true")
            whole = words.evaluate("(node) => node.scrollWidth <= node.clientWidth")
            assert whole, "Send is cut off"


def test_the_red_dot_is_by_what_a_frame_shows_and_goes_with_it(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room Frame", "Bedroom Frame") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        send_through_api(page, "Living Room Frame", "Beach")
        send_through_api(page, "Bedroom Frame", "Square")
        page.reload(wait_until="domcontentloaded")
        wall = page.locator("#wall")
        for title, frame in {"Beach": "Living Room", "Square": "Bedroom"}.items():
            link = wall.get_by_role("link", name=f"on the {frame} Frame")
            expect(link).to_have_accessible_name(re.compile(f"^{title}, "))
            expect(link.locator(".frame-dot")).to_be_visible()
        expect(wall.locator(".frame-dot")).to_have_count(2)

        on_ledge = page.get_by_role("link", name="On the Living Room Frame: Beach.")
        on_ledge.click()
        wait_for_detail(page, "Beach")
        dot = page.get_by_role("img", name="On the Living Room Frame")
        expect(dot).to_be_visible()

        living_room.current = ART_STORE_PICTURE
        page.reload(wait_until="domcontentloaded")
        wait_for_detail(page, "Beach")
        expect(button(page, "Send to Living Room Frame")).to_be_visible()
        expect(dot).to_have_count(0)


def test_a_mat_that_the_new_frame_has_too_stays_chosen(
    browser: Browser, tmp_path: Path
) -> None:
    """The panel shows the mats of the Frame that is connected meanwhile, and the
    way back from the setup leads to it."""
    with (
        frames_on("Living Room Frame") as (tv,),
        wall_with_frames(browser, tmp_path) as page,
    ):
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        button(page, "Send to Frame").click()
        expect(page.get_by_text("No Frame is connected yet")).to_be_visible()
        expect(button(page, "Send now")).to_have_count(0)
        swatch(page, "Wide").check()
        button(page, "Connect your Frame").click()
        page.get_by_label("Address of the TV").fill(tv.address)
        button(page, "Connect").click()
        expect(page.get_by_text("QE50LS03FAUXXN")).to_be_visible()

        page.get_by_role("link", name="Back to the artwork").click()

        expect(page.get_by_role("heading", level=1)).to_have_text(
            "Send to the Living Room Frame"
        )
        expect(swatch(page, "Wide")).to_be_checked()
        expect(swatch(page, "Burgundy")).to_have_count(1)
        expect(swatch(page, "Turquoise")).to_have_count(1)
        swatch(page, "Flexible").check()
        expect(page.get_by_text("may look different on the TV")).to_be_visible()
        swatch(page, "Burgundy").check()
        button(page, "Send now").click()
        expect(page.get_by_text("Now on the Living Room Frame.")).to_be_visible()
        assert tv.uploads[0].mat == "flexible_burgandy"
        page.go_back()
        page.locator("#wall").wait_for()
