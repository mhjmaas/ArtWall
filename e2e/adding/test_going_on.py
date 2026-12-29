"""Going on with a picture after the page went away by itself."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from PIL import Image
from playwright.sync_api import Browser, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose,
    choose_folder,
    details,
    folder_button,
    go_on,
    go_on_question,
    holds,
    hung,
    label,
    leave_question,
    make_folder,
    mark,
    picture,
    plus,
    received,
    told_picture,
    wall_to_add_to,
)
from pages.connection import PREVIEW
from pages.controls import expect_kind, press_kind
from pages.cropping import crop_it, four_colors, the_crop
from pages.edit_form import box, button, origin, stored, text
from pages.kept_picture import (
    change_kept,
    expect_nothing_offered,
    go_away,
    kept,
    place_of,
    titled,
    wait_until_kept,
)
from pages.lookup_panel import look_up_bedroom, use_sources
from pages.wall import wait_for_artwork
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.waiting import wait_until


@pytest.mark.parametrize("window", [None, TABLET, PHONE])
@pytest.mark.parametrize("way", ["plus", "address"])
def test_everything_is_as_it_was(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    way: str,
    window: dict[str, int] | None,
) -> None:
    if way == "address" and window == PHONE:
        pytest.skip("The same as on a tablet")
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        add(page, told_picture("At Sea", "Ada Painter", "boats;quay"))
        crop_it(page)
        the_crop(page).focus()
        for key in ("+", "+", "+", "ArrowRight", "ArrowDown"):
            page.keyboard.press(key)
        go_on(page)
        choose_folder(page, "Albums", "Nested")
        cropped = place_of(page)
        text(page, "Title").fill("Dusk")
        box(page, "Artist").fill("")
        button(page, "Remove tag quay").click()
        box(page, "Tags").fill("night")
        box(page, "Tags").press("Enter")
        text(page, "Year").fill("1901")
        text(page, "Description").fill("A quay at night.")
        box(page, "Collections").fill("Harbors")
        box(page, "Collections").press("Enter")
        press_kind(page, "Other")
        wait_until_kept(page, lambda one: one["form"]["draft"]["kind"] == "other")
        if way == "address":
            page.once("dialog", lambda one: one.accept())
            page.reload(wait_until="domcontentloaded")
        else:
            go_away(page)
            if window == PHONE:
                # The plus has no room there yet.
                page.set_viewport_size(TABLET)
            plus(page).click()
        if window:
            page.set_viewport_size(window)

        expect(go_on_question(page)).to_contain_text("You chose it just now.")
        expect(button(page, "Go on")).to_be_focused()
        expect(button(page, "Go on")).to_be_in_viewport(ratio=1)
        assert urlsplit(page.url).path == "/add"
        answer(page, "Go on")
        expect(page.get_by_text("Step 2 of 2")).to_be_visible()
        expect(hung(page)).to_be_visible()
        assert place_of(page) == cropped
        expect(text(page, "Title")).to_have_value("Dusk")
        expect(box(page, "Artist")).to_have_value("")
        expect(button(page, "Remove tag boats")).to_be_visible()
        expect(button(page, "Remove tag night")).to_be_visible()
        expect(button(page, "Remove tag quay")).to_have_count(0)
        expect_kind(page, "Other")
        expect(folder_button(page)).to_have_text("Albums / Nested")
        assert origin(page, "Title") == "You"
        page.get_by_role("button", name="Back", exact=True).click()
        expect(page.get_by_role("radio", name="Crop to 16:9")).to_be_checked()
        go_on(page)

        add_button(page).click()
        expect(page.get_by_text("Added to “Nested”")).to_be_visible()
        work = stored(page)
        assert (work["title"], work["artist"], work["kind"]) == ("Dusk", None, "other")
        assert (work["year"], work["description"]) == (1901, "A quay at night.")
        assert work["collections"] == ["Harbors"]
        assert (work["tags"], work["removed_tags"]) == (["boats", "night"], ["quay"])
        with Image.open(art_root / work["relative_path"]) as image:
            assert image.width * 9 == image.height * 16
        assert kept(page) is None


def test_the_first_step_comes_back_with_the_right_crop(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, four_colors((1800, 2400)))
        crop_it(page)
        the_crop(page).focus()
        page.keyboard.press("Shift+ArrowDown")
        cropped = place_of(page)
        wait_until_kept(page, lambda one: one["crop"]["crop"]["y"] > 0.5)
        go_away(page)
        plus(page).click()
        answer(page, "Go on")
        expect(page.get_by_text("Step 1 of 2")).to_be_visible()
        expect(hung(page)).to_be_visible()
        assert place_of(page) == cropped
        # It is a change as before.
        button(page, "Cancel").click()
        expect(leave_question(page)).to_be_visible()
        answer(page, "Leave")
        wait_for_artwork(page)
        expect_nothing_offered(page)


@pytest.mark.parametrize(
    ("minutes", "words"),
    [(0.2, "just now"), (1, "1 minute ago"), (10, "10 minutes ago")],
)
def test_it_tells_when_it_was_chosen(
    browser: Browser, art_root: Path, tmp_path: Path, minutes: float, words: str
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        go_away(page)
        change_kept(
            page, chosenAt=page.evaluate("Date.now()") - int(minutes * 60_000) - 2000
        )
        plus(page).click()
        expect(go_on_question(page)).to_contain_text(f"You chose it {words}.")


@pytest.mark.parametrize(
    ("chosen", "words"),
    [
        ("2026-05-06T09:10:00", "5 hours ago"),
        ("2026-05-05T23:10:00", "yesterday"),
        ("2026-05-03T09:10:00", "3 days ago"),
    ],
)
def test_it_tells_the_hour_or_the_day(
    browser: Browser, art_root: Path, tmp_path: Path, chosen: str, words: str
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        go_away(page)
        change_kept(page, chosenAt=page.evaluate("(day) => +new Date(day)", chosen))
        page.clock.set_fixed_time("2026-05-06T14:30:00")
        plus(page).click()
        expect(go_on_question(page)).to_contain_text(f"You chose it {words}.")


def test_dropping_it_opens_the_choice_of_a_file(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        text(page, "Title").fill("Dusk")
        wait_until_kept(page, titled("Dusk"))
        go_away(page)
        plus(page).click()
        choose(
            page,
            go_on_question(page).get_by_role("button", name="Drop it"),
            picture(1600, 900, name="Boats.png"),
        )
        expect(label(page)).to_contain_text("It fits the Frame")
        go_on(page)
        expect(text(page, "Title")).to_have_value("")
        wait_until(page, lambda: len(received(data)) == 1, "only the new one there")


def test_closing_that_choice_leaves_a_button_for_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        go_away(page)
        plus(page).click()
        with page.expect_file_chooser():
            answer(page, "Drop it")
        choose(page, button(page, "Choose a picture"), picture(800, 600))
        expect(hung(page)).to_be_visible()
        button(page, "Cancel").click()
        wait_for_artwork(page)
        wait_until(
            page, lambda: received(tmp_path / "data") == [], "none on the server"
        )


def test_leaving_the_question_keeps_the_picture(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        go_away(page)
        plus(page).click()
        expect(go_on_question(page)).to_be_visible()
        page.go_back()
        wait_for_artwork(page)
        expect(go_on_question(page)).to_have_count(0)
        # The way forward asks again, and so does the plus.
        page.go_forward()
        expect(go_on_question(page)).to_be_visible()
        page.go_back()
        wait_for_artwork(page)
        plus(page).click()
        answer(page, "Go on")
        expect(hung(page)).to_be_visible()


def test_a_found_value_keeps_its_source(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        text(page, "Title").fill("Bedroom")
        look_up_bedroom(page)
        button(page, "Use everything found").click()
        wait_until_kept(page, titled("The Bedroom"))
        go_away(page)
        plus(page).click()
        answer(page, "Go on")
        expect(text(page, "Title")).to_have_value("The Bedroom")
        expect(details(page)).to_contain_text("Museum")
        # It is there once the folders are, and without it nothing is added.
        expect(folder_button(page)).to_contain_text("Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        assert stored(page)["origins"]["title"]["name"] == "Museum"


def test_a_new_folder_and_what_it_holds_come_back(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        make_folder(page, "Harbors", "Albums")
        holds(page, "Art").click()
        wait_until_kept(page, lambda one: one["holds"] == "art")
        go_away(page)
        plus(page).click()
        answer(page, "Go on")
        expect(folder_button(page)).to_have_text("Albums / Harbors")
        expect(holds(page, "Art")).to_have_attribute("aria-pressed", "true")
        add_button(page).click()
        expect(page.get_by_text("Added to “Harbors”")).to_be_visible()


@pytest.mark.parametrize("new", [False, True])
def test_a_folder_that_is_gone_is_left_empty(
    browser: Browser, art_root: Path, tmp_path: Path, new: bool
) -> None:
    """So is a new one, when the folder that it was to be made in is gone."""
    (art_root / "Empty").mkdir()
    path = "Empty/Harbors" if new else "Empty"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        if new:
            make_folder(page, "Harbors", "Empty")
        else:
            choose_folder(page, "Empty")
        wait_until_kept(page, lambda one: (one["folder"] or {}).get("path") == path)
        go_away(page)
        (art_root / "Empty").rmdir()
        plus(page).click()
        answer(page, "Go on")
        expect(folder_button(page)).to_have_text("Choose a folder")


def test_a_crop_is_asked_about_before_its_preview_is_there(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        crop_it(page)
        wait_until_kept(page, lambda one: one["crop"]["isOn"])
        page.route(PREVIEW, held.append)
        go_away(page)
        plus(page).click()
        answer(page, "Go on")
        button(page, "Cancel").click()
        expect(leave_question(page)).to_contain_text("Your crop is not kept.")
        answer(page, "Stay")
        wait_until(page, lambda: len(held) == 1, "the page to ask for the preview")
        held[0].continue_()
        expect(page.get_by_role("radio", name="Crop to 16:9")).to_be_checked()


def test_each_tab_only_forgets_its_own(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        wall_to_add_to(browser, art_root, tmp_path) as wall,
        # Two tabs share what the browser keeps only in one context.
        browser.new_context(base_url=wall.url, viewport=DESKTOP) as tabs,
    ):
        page, other = tabs.new_page(), tabs.new_page()
        for tab in (page, other):
            tab.goto("/")
            wait_for_artwork(tab)
        add(page, picture(800, 600))
        wait_until_kept(page)
        first = kept(page)["id"]
        # Going on there, while it is still open here.
        plus(other).click()
        drop = go_on_question(other).get_by_role("button", name="Drop it")
        choose(other, drop, picture(900, 600))
        wait_until_kept(other, lambda one: one["id"] != first)
        second = kept(other)["id"]
        button(page, "Cancel").click()
        wait_for_artwork(page)
        assert kept(page)["id"] == second
