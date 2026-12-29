"""Browser coverage for connecting a Frame, in the first-time setup and later."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.first_setup import first_visit, go_to, heading, press, summary_row
from pages.frames import (
    SCREENS,
    address,
    button,
    connection,
    fits,
    frames_on,
    name_field,
    open_frames,
    tile,
    wall_with_frames,
)


@SCREENS
def test_the_first_time_setup_connects_a_frame_and_tries_it(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with (
        frames_on('50" The Frame') as (tv,),
        first_visit(browser, art_root, tmp_path / "data", screen) as page,
    ):
        tv.answer = "wait"
        press(page, "Next")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        expect(page.get_by_text("The address is under IP settings.")).to_be_visible()
        expect(connection(page)).to_contain_text("Not connected yet")

        address(page).fill(tv.address)
        expect(connection(page)).to_contain_text('Found 50" The Frame')
        assert tv.questions == 0
        button(page, "Connect").click()
        expect(connection(page)).to_contain_text("Look at your TV")
        expect(page.get_by_role("img", name="Your TV asks whether")).to_be_visible()
        expect(button(page, "Skip for now")).to_be_visible()
        fits(page)

        tv.gate.set()
        expect(heading(page)).to_have_text("Your Frame is connected")
        expect(connection(page)).to_contain_text("QE50LS03FAUXXN")
        expect(name_field(page)).to_have_value('50" The Frame')
        expect(name_field(page)).to_be_focused()
        page.keyboard.type("Living Room Frame")
        page.keyboard.press("Enter")
        expect(page.get_by_text("“Now on the Living Room Frame”")).to_be_visible()

        button(page, "Show a work").click()
        button(page, "Take it off").click()
        expect(button(page, "Show a work")).to_be_visible()
        assert tv.sent == [] and tv.current == "SAM-S0001"
        fits(page)

        press(page, "Next")
        expect(heading(page)).to_have_text("Who does the work?")
        go_to(page, "ready")
        expect(summary_row(page, "Frame")).to_contain_text("Living Room Frame")
        page.get_by_role("button", name="Change Frame").click()
        expect(heading(page)).to_have_text("Your Frame is connected")


def test_what_goes_wrong_is_told_and_can_be_tried_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        frames_on('50" The Frame') as (tv,),
        first_visit(browser, art_root, tmp_path / "data") as page,
    ):
        press(page, "Next")
        address(page).fill("no address")
        address(page).press("Enter")
        expect(connection(page)).to_contain_text("such as 192.168.1.50")
        expect(address(page)).to_have_attribute("aria-invalid", "true")

        address(page).fill("127.0.0.1:9")
        expect(connection(page)).to_contain_text("Nothing answers at this address")

        tv.is_frame = False
        address(page).fill(tv.address)
        expect(connection(page)).to_contain_text("This TV is not a Frame")
        tv.is_frame, tv.power = True, "standby"
        button(page, "Try again").click()
        expect(connection(page)).to_contain_text("This Frame is asleep")

        tv.power, tv.answer = "on", "deny"
        button(page, "Try again").click()
        button(page, "Connect").click()
        expect(connection(page)).to_contain_text("The TV did not allow Artwall")
        tv.answer = "ignore"
        button(page, "Ask again").click()
        expect(connection(page)).to_contain_text("got no answer")
        tv.answer = "allow"
        button(page, "Ask again").click()
        expect(heading(page)).to_have_text("Your Frame is connected")


def test_the_question_can_be_stopped(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        frames_on('50" The Frame') as (tv,),
        first_visit(browser, art_root, tmp_path / "data") as page,
    ):
        tv.answer = "wait"
        press(page, "Next")
        address(page).fill(tv.address)
        button(page, "Connect").click()
        button(page, "Stop").click()

        expect(connection(page)).to_contain_text('Found 50" The Frame')
        tv.gate.set()
        assert page.request.get("/api/frames").json()["frames"] == []


def test_the_first_frame_in_artwall_setup_opens_its_settings(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on('50" The Frame') as (tv,),
        wall_with_frames(browser, tmp_path) as page,
    ):
        page.goto("/setup", wait_until="domcontentloaded")
        frames = page.get_by_role("button", name="Your Frames")
        expect(frames).to_contain_text("Not connected")
        frames.click()
        address(page).fill(tv.address)
        button(page, "Connect").click()

        expect(tile(page, '50" The Frame')).to_contain_text("Connected")
        expect(name_field(page)).to_be_focused()
        expect(page.get_by_text("favorite")).to_have_count(0)


def test_a_frame_with_a_new_address_is_followed(
    browser: Browser, tmp_path: Path
) -> None:
    """The TV's own ID tells that it is the same one."""
    with (
        frames_on("Hallway") as (moved,),
        frames_on("Hallway") as (tv,),
        wall_with_frames(browser, tmp_path, tv) as page,
    ):
        moved.accepted.add("Artwall")
        tv.device_id = "uuid:neighbors"
        open_frames(page)
        expect(tile(page, "Hallway")).to_contain_text("Does not answer")
        expect(connection(page)).to_contain_text("it may have a new address")

        address(page).fill(moved.address)

        expect(connection(page)).to_contain_text("the same TV, at its new address")
        expect(tile(page, "Hallway")).to_contain_text("Connected")
        expect(name_field(page)).to_have_value("Hallway")
        assert moved.questions == 0


def test_another_tv_at_a_new_address_becomes_a_frame_of_its_own(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Hallway", "Bedroom") as (hallway, bedroom),
        wall_with_frames(browser, tmp_path, hallway) as page,
    ):
        open_frames(page)
        address(page).fill(bedroom.address)
        expect(connection(page)).to_contain_text("This is not your Hallway")

        button(page, "Connect").click()

        expect(tile(page, "Bedroom")).to_have_attribute("aria-pressed", "true")
        expect(tile(page, "Hallway")).to_contain_text("Connected")
        tile(page, "Hallway").click()
        expect(address(page)).to_have_value(hallway.address)


def test_an_address_with_what_no_text_may_have_is_no_address(
    browser: Browser, tmp_path: Path
) -> None:
    """The server refuses it for another reason than how it is written."""
    with wall_with_frames(browser, tmp_path) as page:
        open_frames(page)
        address(page).fill("192.168.1.50\x07")
        address(page).press("Enter")
        expect(connection(page)).to_contain_text(
            "This is not an address Remove the characters that cannot be shown."
        )
        expect(address(page)).to_have_attribute("aria-invalid", "true")
        expect(button(page, "Try again")).to_have_count(0)
