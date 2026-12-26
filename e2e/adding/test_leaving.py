"""Leaving a picture that is being added: when Artwall asks, and what stays."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    details,
    fill_in,
    go_on,
    label,
    leave_question,
    mark,
    picture,
    received,
    told_picture,
    wall_to_add_to,
)
from pages.connection import SAVING, SENDING, slowly
from pages.controls import press_kind
from pages.cropping import crop_it
from pages.edit_form import box, button, text
from pages.lookup_panel import result, use_sources, words
from pages.wall import artwork_link, wait_for_artwork
from support.fake_source import Museum
from support.folder_walls import PHONE
from support.waiting import wait_until

CROP = "Your crop is not kept."
DETAILS = "What you filled in is not kept."
ON_ITS_WAY = "It has not arrived yet."


def at_the_wall(page: Page) -> None:
    wait_for_artwork(page)
    assert urlsplit(page.url).path == "/"


def wait_until_dropped(page: Page, tmp_path: Path) -> None:
    data = tmp_path / "data"
    wait_until(page, lambda: received(data) == [], "the server to drop the picture")


WAYS: dict[str, Callable[[Page], None]] = {
    "Wall": lambda page: page.get_by_role("link", name="Back to wall").click(),
    "Back": lambda page: page.evaluate("history.back()"),
    "Escape": lambda page: page.keyboard.press("Escape"),
}


@pytest.mark.parametrize("way", WAYS)
def test_what_only_came_from_the_picture_is_no_change(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    """And neither is a folder that the user chose."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, told_picture("At Sea", "Ada Painter", "boats"))
        go_on(page)
        expect(text(page, "Title")).to_have_value("At Sea")
        choose_folder(page, "Albums")
        WAYS[way](page)
        at_the_wall(page)
        wait_until_dropped(page, tmp_path)


def crop(page: Page) -> None:
    page.get_by_role("button", name="Back", exact=True).click()
    crop_it(page)


def add_tag(page: Page) -> None:
    box(page, "Tags").fill("dusk")
    box(page, "Tags").press("Enter")


CHANGES: dict[str, tuple[Callable[[Page], None], str]] = {
    "crop": (crop, CROP),
    "type": (lambda page: text(page, "Year").fill("1901"), DETAILS),
    "clear": (lambda page: text(page, "Title").fill(""), DETAILS),
    "tag": (add_tag, DETAILS),
    "kind": (lambda page: press_kind(page, "Other"), DETAILS),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_change_is_asked_about(
    browser: Browser, art_root: Path, tmp_path: Path, change: str
) -> None:
    make, told = CHANGES[change]
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        add(page, told_picture("At Sea", "Ada Painter", "boats"))
        go_on(page)
        choose_folder(page, "Albums")
        make(page)
        for leave in WAYS.values():
            page.get_by_role("main").focus()
            leave(page)
            expect(leave_question(page)).to_contain_text(told)
            expect(button(page, "Stay")).to_be_focused()
            page.keyboard.press("Escape")
            expect(leave_question(page)).to_have_count(0)
            assert urlsplit(page.url).path == "/add"
        assert len(received(tmp_path / "data")) == 1
        page.evaluate("history.back()")
        answer(page, "Leave")
        at_the_wall(page)
        wait_until_dropped(page, tmp_path)
        page.go_forward()
        at_the_wall(page)


def test_found_values_are_asked_about(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        add(page, picture(800, 600, name="The Bedroom.png"))
        go_on(page)
        button(page, "Look it up").click()
        words(page).fill("Bedroom")
        words(page).press("Enter")
        result(page, "The Bedroom").click()
        button(page, "Fill the 5 empty fields").click()
        page.get_by_role("link", name="Back to wall").click()
        expect(leave_question(page)).to_contain_text(DETAILS)
        answer(page, "Stay")
        expect(text(page, "Title")).to_have_value("The Bedroom")


def test_the_first_step_tells_of_the_details_too(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Going back to it without a crop, there is none to lose."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        text(page, "Title").fill("Dusk")
        page.get_by_role("button", name="Back", exact=True).click()
        button(page, "Cancel").click()
        expect(leave_question(page)).to_contain_text(DETAILS)
        answer(page, "Stay")
        expect(button(page, "Cancel")).to_be_focused()
        crop_it(page)
        button(page, "Cancel").click()
        expect(leave_question(page)).to_contain_text(CROP)
        answer(page, "Leave")
        at_the_wall(page)


def test_undoing_every_change_leaves_nothing_to_ask(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    asked: list[str] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.on("dialog", lambda one: (asked.append(one.type), one.accept()))
        add(page, picture(800, 600))
        crop_it(page)
        page.get_by_role("radio", name="Whole picture").check(force=True)
        go_on(page)
        text(page, "Title").fill("Dusk")
        text(page, "Title").fill("")
        page.reload(wait_until="domcontentloaded")
        assert asked == []


def test_closing_the_tab_asks_while_something_is_lost(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    asked: list[str] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.on("dialog", lambda one: (asked.append(one.type), one.accept()))
        add(page, picture(800, 600))
        go_on(page)
        text(page, "Title").fill("Dusk")
        page.reload(wait_until="domcontentloaded")
        assert asked == ["beforeunload"]


def test_the_question_has_its_place(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        crop_it(page)
        button(page, "Cancel").click()
        asked, foot = leave_question(page), page.locator(".card-foot")
        expect(asked).to_be_visible()
        over, under = asked.bounding_box(), foot.bounding_box()
        assert over and under
        assert over["x"] == pytest.approx(under["x"], abs=1)
        assert over["width"] == pytest.approx(under["width"], abs=1)
        lost = asked.get_by_text(CROP)
        for window in (PHONE, {"width": 320, "height": 568}):
            page.set_viewport_size(window)
            # The question moves from the card to the ledge.
            expect(foot).to_have_count(0)
            expect(asked).to_be_visible()
            ledge = page.locator(".adding-ledge").bounding_box()
            over = asked.bounding_box()
            assert over and ledge
            assert over["y"] + over["height"] <= ledge["y"]
            for name in ("Stay", "Leave"):
                expect(button(page, name)).to_be_in_viewport(ratio=1)
            expect(lost).to_be_visible(visible=window == PHONE)


@pytest.mark.parametrize("window", [None, PHONE])
def test_staying_goes_on_sending_it(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int] | None
) -> None:
    large = picture(1500, 1000, "BMP", "Harbor.bmp")  # 4.5 MB
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        with slowly(page, 400_000):
            add(page, large)
            if window:
                page.set_viewport_size(window)
            fill_in(page)
            add_button(page).click()
            expect(add_button(page)).to_have_text("Saving…")
            page.evaluate("history.back()")
            expect(leave_question(page)).to_contain_text(ON_ITS_WAY)
            answer(page, "Stay")
            expect(add_button(page)).to_have_text("Saving…")
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()


@pytest.mark.parametrize("reply", ["Leave", "Stay"])
def test_it_waits_for_the_answer_when_it_arrives_meanwhile(
    browser: Browser, art_root: Path, tmp_path: Path, reply: str
) -> None:
    held: list[Route] = []
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, held.append)
        add(page, picture(800, 600))
        fill_in(page)
        add_button(page).click()
        expect(add_button(page)).to_have_text("Saving…")
        page.get_by_role("link", name="Back to wall").click()
        expect(leave_question(page)).to_contain_text(ON_ITS_WAY)
        # Closing the tab asks too, in the words of the browser.
        assert page.evaluate(
            "!dispatchEvent(new Event('beforeunload', { cancelable: true }))"
        )
        with page.expect_response(SENDING):
            held[0].continue_()
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        # Long enough for a save that did not wait for the answer.
        page.wait_for_timeout(300)
        expect(leave_question(page)).to_be_visible()
        assert not (art_root / "Albums/Harbor.png").exists()
        answer(page, reply)
        if reply == "Stay":
            expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
            return
        at_the_wall(page)
        wait_until_dropped(page, tmp_path)
        # The same, to see that nothing is added.
        page.wait_for_timeout(300)
        assert not (art_root / "Albums/Harbor.png").exists()


def test_nothing_asks_once_it_is_being_saved(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    asked: list[str] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.on("dialog", lambda one: (asked.append(one.type), one.accept()))
        page.route(SAVING, held.append)
        add(page, picture(800, 600))
        fill_in(page, title="Dusk")
        add_button(page).click()
        wait_until(page, lambda: len(held) == 1, "the page to save")
        page.evaluate("history.back()")
        at_the_wall(page)
        held[0].continue_()
        expect(artwork_link(page, "Dusk")).to_be_visible()
        assert asked == []


def test_a_failed_save_is_asked_about_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        fill_in(page, title="Dusk")
        page.route(SAVING, lambda one: one.abort())
        add_button(page).click()
        expect(add_button(page)).to_have_text("Try again")
        page.get_by_role("link", name="Back to wall").click()
        expect(leave_question(page)).to_contain_text(DETAILS)
        answer(page, "Stay")
        page.unroute(SAVING)
        add_button(page).click()
        expect(page.get_by_role("heading", level=1, name="Dusk")).to_be_visible()


def test_going_back_past_the_sources_asks_at_the_form(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        add(page, picture(800, 600))
        go_on(page)
        text(page, "Title").fill("Bedroom")
        button(page, "Look it up").click()
        page.get_by_role("link", name="Sources").click()
        expect(details(page)).to_be_hidden()
        page.evaluate("history.go(-2)")
        expect(leave_question(page)).to_contain_text(DETAILS)
        answer(page, "Stay")
        expect(text(page, "Title")).to_have_value("Bedroom")
        assert urlsplit(page.url).path == "/add"
        page.evaluate("history.back()")
        answer(page, "Leave")
        at_the_wall(page)
        expect(label(page)).to_have_count(0)
