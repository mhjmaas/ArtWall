"""Adding a picture that hangs already, in another file."""

from __future__ import annotations

import time
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    details,
    file,
    go_on,
    leave_question,
    plus,
    top_of_ledge,
)
from pages.alike import (
    ALIKE,
    CHECKING,
    HARBOR,
    MAY_HAVE,
    TALL,
    other_file,
    undo,
    use,
    wait_for_prints,
    wall_with_paintings,
    work_there,
)
from pages.cropping import crop_it
from pages.edit_form import box, button, origin, stored, text
from pages.kept_picture import go_away, titled, wait_until_kept
from pages.known_pictures import ON_THE_WALL, describe, note, same_file, work_at
from pages.lookup_panel import look_up_bedroom, use_sources
from support.fake_source import Museum
from support.folder_walls import LANDSCAPE_PHONE, PHONE, TABLET
from support.paintings import as_jpeg, painting
from support.told import refusal
from support.waiting import wait_until

Window = dict[str, int] | None
sizes = pytest.mark.parametrize("window", [None, TABLET, PHONE, LANDSCAPE_PHONE])


def fits_across(page: Page) -> bool:
    fits: bool = page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth"
    )
    return fits


@sizes
def test_the_work_is_told_in_both_steps_and_blocks_nothing(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(page, HARBOR, title="The Harbor", artist="Anna Vos", year=1931)
        add(page, other_file())
        if window:
            page.set_viewport_size(window)
        told = note(page, MAY_HAVE)
        expect(told).to_contain_text("You can add this one too, as a work of its own.")
        expect(told).to_contain_text("The HarborAnna Vos, 1931Museum")
        expect(told.locator("img")).to_have_js_property("complete", True)
        assert fits_across(page)
        go_on(page)
        expect(note(page, MAY_HAVE)).to_be_visible()
        expect(text(page, "Title")).to_have_value("")
        assert fits_across(page)
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        assert stored(page)["title"] == "IMG 1"


def test_only_three_works_are_told_each_with_its_own_ways(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path, copies=3) as page:
        add(page, other_file())
        expect(note(page, MAY_HAVE).get_by_role("group")).to_have_count(3)
        expect(page.get_by_role("button", name="Use its details")).to_have_count(3)
        expect(page.get_by_role("link", name="Open it")).to_have_count(3)
        use(page, "Harbor").click()
        # Only one is used at a time.
        expect(page.get_by_role("button", name="Use its details")).to_have_count(0)
        expect(undo(page, "Harbor")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.get_by_role("button", name="Use its details")).to_have_count(3)


@pytest.mark.parametrize("window", [None, PHONE])
def test_its_details_are_used_and_saved_with_their_origins(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        details_of_it = {
            "title": "The Harbor",
            "artist": "Anna Vos",
            "year": 1931,
            "style": "Cubism",
            "description": "Boats.",
            "tags": ["Regattas"],
            "collections": ["Top 10"],
        }
        describe(page, HARBOR, **details_of_it, kind="ai-image")
        add(page, other_file())
        if window:
            page.set_viewport_size(window)
        # From the first step already.
        use(page, "The Harbor").click()
        go_on(page)
        expect(text(page, "Title")).to_have_value("The Harbor")
        expect(box(page, "Style")).to_have_value("Cubism")
        expect(button(page, "Remove tag Regattas")).to_be_visible()
        expect(button(page, "Remove from Top 10")).to_be_visible()
        expect(page.get_by_text("From you").first).to_be_visible()
        assert fits_across(page)
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        work = stored(page)
        assert {name: work[name] for name in details_of_it} == details_of_it
        assert (work["kind"], work["folder"]) == ("art", "Albums")


def test_a_value_that_was_looked_up_keeps_its_source(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        add(page, other_file(3))
        go_on(page)
        choose_folder(page, "Albums")
        text(page, "Title").fill("Bedroom")
        look_up_bedroom(page)
        button(page, "Use everything found").click()
        button(page, "Close lookup").click()
        text(page, "Year").fill("1931")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        first = stored(page)
        assert first["origins"]["title"]["name"] == "Museum"

        wait_for_prints(page, tmp_path)
        page.goto("/")
        add(page, file(as_jpeg(painting(3), quality=60), "IMG_2.jpg"))
        use(page, first["title"]).click()
        go_on(page)
        expect(page.get_by_text("From Museum").first).to_be_visible()
        # Its folder is the one that was used last.
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        second = stored(page)
        assert second["id"] != first["id"]
        assert second["origins"] == first["origins"]
        assert second["origins"]["year"] == {"type": "user"}


def test_a_value_that_the_picture_told_too_takes_the_origin_of_the_work(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    exif = Image.Exif()
    exif[270] = "The Harbor"
    content = BytesIO()
    painting(1).save(content, "JPEG", quality=60, exif=exif)
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(page, HARBOR, title="The Harbor")
        add(page, file(content.getvalue(), "IMG_1.jpg"))
        go_on(page)
        expect(text(page, "Title")).to_have_value("The Harbor")
        use(page, "The Harbor").click()
        expect(page.get_by_text("From you").first).to_be_visible()
        undo(page, "The Harbor").click()
        assert origin(page, "Title") == "Your file"
        use(page, "The Harbor").click()
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        assert stored(page)["origins"]["title"] == {"type": "user"}


def test_undo_brings_back_what_was_there_but_not_over_what_was_typed_since(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(
            page,
            HARBOR,
            title="The Harbor",
            artist="Anna Vos",
            description="Boats.",
            tags=["Regattas", "Sea"],
            collections=["Top 10"],
        )
        add(page, other_file())
        go_on(page)
        text(page, "Title").fill("Mine")
        text(page, "Year").fill("1901")
        box(page, "Tags").fill("Fog")
        box(page, "Tags").press("Enter")
        use(page, "The Harbor").click()
        expect(text(page, "Title")).to_have_value("The Harbor")
        # What the work does not have stays, and names are added.
        expect(text(page, "Year")).to_have_value("1901")
        for name in ("Fog", "Regattas", "Sea"):
            expect(button(page, f"Remove tag {name}")).to_be_visible()
        text(page, "Description").fill("Two boats.")
        button(page, "Remove tag Sea").click()
        undo(page, "The Harbor").click()
        expect(text(page, "Title")).to_have_value("Mine")
        expect(box(page, "Artist")).to_have_value("")
        expect(text(page, "Description")).to_have_value("Two boats.")
        expect(button(page, "Remove tag Fog")).to_be_visible()
        expect(button(page, "Remove tag Regattas")).to_have_count(0)
        expect(button(page, "Remove from Top 10")).to_have_count(0)
        expect(use(page, "The Harbor")).to_be_visible()


def test_a_double_click_uses_its_details_once(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        add(page, other_file())
        use(page, "Harbor").dblclick()
        expect(undo(page, "Harbor")).to_be_visible()


def test_a_crop_of_the_very_same_file_can_use_its_details(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(page, TALL, title="A tower", collections=["Top 10"])
        add(page, same_file(art_root, TALL, "Tall.jpg"))
        expect(note(page, ON_THE_WALL)).to_be_visible()
        expect(page.get_by_role("button", name="Use its details")).to_have_count(0)
        crop_it(page)
        use(page, "A tower").click()
        go_on(page)
        expect(text(page, "Title")).to_have_value("A tower")
        expect(undo(page, "A tower")).to_be_visible()
        expect(note(page, MAY_HAVE)).to_have_count(0)
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        work = stored(page)
        assert (work["title"], work["collections"]) == ("A tower", ["Top 10"])
        assert work["id"] != work_at(page, TALL)["id"]


def test_open_it_asks_when_something_was_changed(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        add(page, other_file())
        use(page, "Harbor").click()
        way = work_there(page, "Harbor").get_by_role("link", name="Open it")
        way.click()
        expect(leave_question(page)).to_contain_text("What you filled in is not kept.")
        answer(page, "Stay")
        undo(page, "Harbor").click()
        way.click()
        expect(page.get_by_role("heading", level=1, name="Harbor")).to_be_visible()


# A low window has a form that scrolls, and a high one has room to spare.
@pytest.mark.parametrize(
    "window",
    [None, {"width": 1440, "height": 1300}, {"width": 1280, "height": 680}, PHONE],
)
@pytest.mark.parametrize("field", ["Title", "Description"])
def test_it_comes_late_without_moving_the_field(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window, field: str
) -> None:
    held: list[Route] = []
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        page.route(ALIKE, held.append)
        add(page, other_file())
        if window:
            page.set_viewport_size(window)
        go_on(page)
        typed = text(page, field)
        typed.fill("Typed first")
        before = typed.bounding_box()
        wait_until(page, lambda: len(held) == 1, "the page to ask")
        held[0].continue_()
        expect(note(page, MAY_HAVE)).to_have_count(1)
        after = typed.bounding_box()
        assert before and after
        assert after["y"] == pytest.approx(before["y"], abs=1)
        expect(typed).to_be_focused()
        expect(typed).to_have_value("Typed first")
        if window == PHONE:
            assert after["y"] < top_of_ledge(page)


@sizes
def test_a_long_wait_is_told_until_the_work_is_found(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    held: list[Route] = []
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        page.route(ALIKE, held.append)
        add(page, other_file())
        if window:
            page.set_viewport_size(window)
        wait_until(page, lambda: len(held) == 1, "the page to ask")
        asked = time.monotonic()
        told = note(page, CHECKING)
        expect(told).to_be_visible()
        # A short wait is not told. The page asked a moment before the test saw it.
        assert time.monotonic() - asked > 1.5
        # It asks again after an answer without works, and the words stay.
        held[0].fulfill(json={"works": [], "done": False})
        wait_until(page, lambda: len(held) == 2, "the page to ask again")
        expect(told).to_be_visible()
        go_on(page)
        expect(told).to_be_visible()
        assert fits_across(page)
        held[1].continue_()
        expect(note(page, MAY_HAVE)).to_be_visible()
        expect(page.get_by_text(CHECKING)).to_have_count(0)


@pytest.mark.parametrize("window", [None, {"width": 1280, "height": 680}, PHONE])
@pytest.mark.parametrize("fails", [False, True])
def test_the_words_come_and_go_without_moving_the_field(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window, fails: bool
) -> None:
    held: list[Route] = []
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        page.route(ALIKE, held.append)
        add(page, other_file(9))
        if window:
            page.set_viewport_size(window)
        go_on(page)
        typed = text(page, "Description")
        typed.fill("Typed first")
        before = typed.bounding_box()
        expect(note(page, CHECKING)).to_have_count(1)
        during = typed.bounding_box()
        if fails:
            held[0].fulfill(status=404, json=refusal("picture-gone"))
        else:
            held[0].fulfill(json={"works": [], "done": True})
        expect(page.get_by_text(CHECKING)).to_have_count(0)
        after = typed.bounding_box()
        assert before and during and after
        assert during["y"] == pytest.approx(before["y"], abs=1)
        assert after["y"] == pytest.approx(before["y"], abs=1)
        expect(typed).to_be_focused()
        expect(page.get_by_text(MAY_HAVE)).to_have_count(0)


def test_saving_does_not_wait_for_it_and_nothing_comes_later(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        page.route(ALIKE, held.append)
        add(page, other_file())
        go_on(page)
        choose_folder(page, "Albums")
        wait_until(page, lambda: len(held) == 1, "the page to ask")
        expect(note(page, CHECKING)).to_be_visible()
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        expect(details(page)).to_have_count(0)
        expect(page.get_by_text(CHECKING)).to_have_count(0)
        expect(page.get_by_text(MAY_HAVE)).to_have_count(0)


def test_a_page_that_went_away_goes_on_with_its_details(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        describe(page, HARBOR, title="The Harbor", collections=["Top 10"])
        add(page, other_file())
        use(page, "The Harbor").click()
        go_on(page)
        wait_until_kept(page, titled("The Harbor"))
        go_away(page)
        plus(page).click()
        answer(page, "Go on")
        expect(text(page, "Title")).to_have_value("The Harbor")
        undo(page, "The Harbor").click()
        expect(text(page, "Title")).to_have_value("")
        expect(button(page, "Remove from Top 10")).to_have_count(0)


def test_nothing_is_said_of_a_new_picture(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_with_paintings(browser, art_root, tmp_path) as page:
        with page.expect_response(ALIKE) as answered:
            add(page, other_file(9))
        assert answered.value.json() == {"works": [], "done": True}
        go_on(page)
        expect(page.get_by_text(MAY_HAVE)).to_have_count(0)
