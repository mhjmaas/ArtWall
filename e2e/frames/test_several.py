"""Browser coverage for several Frames in Artwall setup: adding, the favorite, and
removing."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.frames import (
    SCREENS,
    address,
    button,
    connection,
    fits,
    frames_on,
    name_field,
    open_frames,
    screen_ratio,
    send_through_api,
    tile,
    wall_with_frames,
)


@SCREENS
def test_adding_another_frame_keeps_the_favorite(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    with (
        frames_on("Living Room", "Bedroom") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, screen=screen) as page,
    ):
        send_through_api(page, "Living Room", "Beach")
        open_frames(page)
        expect(tile(page, "Living Room").get_by_role("img")).to_have_accessible_name(
            "Shows Beach"
        )
        shape = screen_ratio(tile(page, "Living Room"))
        assert shape == pytest.approx(16 / 9, abs=0.02)
        button(page, "Add a Frame").click()
        expect(tile(page, "New Frame")).to_contain_text("Not connected yet")
        button(page, "Do not add it").click()
        expect(tile(page, "New Frame")).to_have_count(0)

        button(page, "Add a Frame").click()
        address(page).fill(living_room.address)
        expect(connection(page)).to_contain_text("It is your Living Room.")
        address(page).fill(bedroom.address)
        button(page, "Connect").click()

        expect(tile(page, "Bedroom")).to_have_attribute("aria-pressed", "true")
        star = page.get_by_role("img", name="Favorite")
        expect(tile(page, "Living Room").locator(star)).to_be_visible()
        expect(page.get_by_text("Send goes to the Living Room now.")).to_be_visible()
        fits(page)

        button(page, "Make it the favorite").click()
        expect(page.get_by_text("This is your favorite")).to_be_visible()
        expect(tile(page, "Bedroom").locator(star)).to_be_visible()
        expect(star.locator("visible=true")).to_have_count(1)


def test_a_frame_that_is_not_to_be_added_is_not_asked_any_more(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room", "Bedroom") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room) as page,
    ):
        bedroom.answer = "wait"
        open_frames(page)
        button(page, "Add a Frame").click()
        address(page).fill(bedroom.address)
        button(page, "Connect").click()
        expect(tile(page, "New Frame")).to_contain_text("Allow Artwall?")

        with page.expect_response("**/api/frames/stop"):
            button(page, "Do not add it").click()
        bedroom.gate.set()

        expect(button(page, "Add a Frame")).to_be_visible()
        assert len(page.request.get("/api/frames").json()["frames"]) == 1


def test_names_and_works_that_stay_are_saved_as_they_change(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room", "Bedroom") as tvs,
        wall_with_frames(browser, tmp_path, *tvs) as page,
    ):
        open_frames(page)
        for refused, why in (("", "Give it a name."), ("bedroom", "Another Frame has this name.")):
            name_field(page).fill(refused)
            name_field(page).press("Enter")
            expect(page.get_by_text(why)).to_be_visible()
        name_field(page).fill("Kitchen Frame")
        name_field(page).press("Tab")
        expect(tile(page, "Kitchen Frame")).to_be_visible()
        keep = page.get_by_role("combobox", name="Works that stay on the TV")
        expect(keep).to_have_value("20")
        with page.expect_response("**/keep"):
            keep.select_option("All")

        page.reload(wait_until="domcontentloaded")
        page.get_by_role("button", name="Your Frames").click()
        expect(name_field(page)).to_have_value("Kitchen Frame")
        expect(keep).to_have_value("all")


def test_removing_the_favorite_asks_and_says_what_follows(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room", "Bedroom") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        for title in ("Beach", "Square", "Tall Trees"):
            send_through_api(page, "Living Room", title)
        open_frames(page)
        button(page, "Remove the Living Room").click()
        question = page.get_by_role("alertdialog", name="Remove the Living Room?")
        expect(question).to_contain_text("3 works that Artwall sent are still on it.")
        expect(question).to_contain_text("The Bedroom becomes your favorite.")
        button(page, "Cancel").click()
        expect(button(page, "Remove the Living Room")).to_be_focused()

        button(page, "Remove the Living Room").click()
        button(page, "Remove it and the 2 works").click()

        expect(tile(page, "Living Room")).to_have_count(0)
        expect(name_field(page)).to_have_value("Bedroom")
        expect(page.get_by_text("favorite")).to_have_count(0)
        assert living_room.sent == [living_room.current]


def test_a_frame_that_cannot_be_reached_keeps_the_works(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Living Room") as (tv,),
        wall_with_frames(browser, tmp_path, tv) as page,
    ):
        send_through_api(page, "Living Room", "Beach")
        tv.device_id = "uuid:neighbors"
        open_frames(page)
        expect(connection(page)).to_contain_text("This Frame does not answer")
        expect(button(page, "Show a work")).to_have_count(0)

        button(page, "Remove the Living Room").click()
        expect(page.get_by_role("alertdialog")).to_contain_text(
            "The TV cannot be reached, so 1 work that Artwall sent stays on it."
        )
        button(page, "Remove it").click()
        expect(connection(page)).to_contain_text("Not connected yet")
        assert len(tv.sent) == 1
