"""Adding a picture that Artwall had before: its work hangs already, or it is missing
and comes back."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    folder_button,
    go_on,
    label,
    leave_question,
    mark,
    picture,
    top_of_ledge,
    wall_to_add_to,
)
from pages.cropping import choice, crop_it
from pages.edit_form import box, button, origin, stored, text
from pages.known_pictures import (
    BLUE_RAY,
    DAWN,
    MISSING,
    ON_THE_WALL,
    describe,
    lose,
    missing_works,
    note,
    same_file,
    work_at,
)
from pages.wall import artwork_link, wait_for_titles
from support.files import file_snapshot
from support.folder_walls import LANDSCAPE_PHONE, PHONE, TABLET
from support.waiting import wait_until

SENDING = "**/api/pictures-to-add?*"
SAVING = "**/api/pictures-to-add/*/save"
sizes = pytest.mark.parametrize("window", [None, TABLET, PHONE, LANDSCAPE_PHONE])
Window = dict[str, int] | None


def fits_across(page: Page) -> bool:
    fits: bool = page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth"
    )
    return fits


@sizes
def test_a_picture_that_hangs_leads_to_its_work(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        describe(page, DAWN, artist="Clara Lindqvist", year=1924)
        before = file_snapshot(art_root)
        add(page, same_file(art_root, DAWN))
        if window:
            page.set_viewport_size(window)
        told = note(page, ON_THE_WALL)
        expect(told).to_contain_text("Artwall does not add it twice.")
        expect(told).to_contain_text("Clara Lindqvist, 1924")
        expect(told).to_contain_text("Albums")
        expect(told.locator("img")).to_have_js_property("complete", True)
        # It will not start with anything on the Frame.
        expect(label(page).get_by_text("Nothing is cut off")).to_have_count(0)
        expect(page.get_by_role("button", name="Next")).to_have_count(0)
        assert fits_across(page)
        page.get_by_role("link", name="Open the work").click()
        expect(page.get_by_role("heading", level=1, name="Dawn")).to_be_visible()
        expect(page.get_by_text("added already")).to_have_count(0)
        assert file_snapshot(art_root) == before
        page.go_back()
        expect(artwork_link(page, "Dawn")).to_be_visible()


@pytest.mark.parametrize("window", [None, PHONE])
def test_a_crop_of_it_hangs_beside_it(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    tall = picture(900, 1200, name="Tall.png")
    (art_root / "Albums/Tall.png").write_bytes(tall["buffer"])
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        describe(page, "Albums/Tall.png", title="Tall one")
        mark(page, "", "art")
        before = work_at(page, "Albums/Tall.png")
        add(page, tall)
        if window:
            page.set_viewport_size(window)
        crop_it(page)
        told = note(page, "The crop hangs beside it, as a work of its own.")
        expect(told).to_be_visible()
        expect(told.get_by_role("link", name="Open it")).to_be_visible()
        go_on(page)
        expect(note(page, ON_THE_WALL)).to_be_visible()
        # The crop is another work, so nothing is filled in.
        expect(text(page, "Title")).to_have_value("")
        choose_folder(page, "Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
        assert work_at(page, "Albums/Tall.png") == before
        assert work_at(page, "Albums/Tall (2).jpg")["width"] == 896


def test_open_it_asks_before_a_crop_is_lost(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    tall = picture(900, 1200, name="Tall.png")
    (art_root / "Albums/Tall.png").write_bytes(tall["buffer"])
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, tall)
        crop_it(page)
        page.get_by_role("link", name="Open it").click()
        expect(leave_question(page)).to_contain_text("Your crop is not kept.")
        answer(page, "Stay")
        expect(label(page)).to_be_visible()
        page.get_by_role("link", name="Open it").click()
        answer(page, "Leave")
        expect(page.get_by_role("heading", level=1, name="Tall")).to_be_visible()


@sizes
def test_a_missing_work_comes_back_with_its_details(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        describe(
            page,
            BLUE_RAY,
            title="Mine",
            style="Cubism",
            tags=["Regattas"],
            collections=["Top 10"],
        )
        add(page, lose(page, art_root, BLUE_RAY))
        if window:
            page.set_viewport_size(window)
        told = note(page, MISSING)
        expect(told).to_have_text(
            f"{MISSING}It was missing. Adding it brings the work back, with everything"
            " known about it."
        )
        assert fits_across(page)
        go_on(page)
        expect(note(page, MISSING)).to_be_visible()
        expect(text(page, "Title")).to_have_value("Mine")
        expect(box(page, "Style")).to_have_value("Cubism")
        assert origin(page, "Title") == "You"
        expect(button(page, "Remove tag Regattas")).to_be_visible()
        expect(folder_button(page)).to_have_text("Albums / Nested")
        text(page, "Year").fill("1931")
        assert fits_across(page)
        add_button(page).click()
        expect(page.get_by_text("It is back, in “Nested”.")).to_be_visible()
        work = stored(page)
        assert (work["title"], work["year"], work["tags"]) == (
            "Mine",
            1931,
            ["Regattas"],
        )
        assert missing_works(page) == 0


def test_leaving_what_was_only_stored_asks_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        describe(page, BLUE_RAY, title="Mine", kind="art")
        add(page, lose(page, art_root, BLUE_RAY))
        go_on(page)
        expect(page.get_by_label("Kind")).to_have_value("art")
        page.get_by_role("link", name="Back to wall").click()
        wait_for_titles(page, ["Dawn", "Sunset One"])
        assert missing_works(page) == 1


def test_a_crop_of_a_missing_work_starts_as_any_picture(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    tall = picture(900, 1200, name="Tall.png")
    (art_root / "Albums/Tall.png").write_bytes(tall["buffer"])
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        describe(page, "Albums/Tall.png", title="Tall one")
        add(page, lose(page, art_root, "Albums/Tall.png"))
        expect(note(page, MISSING)).to_be_visible()
        crop_it(page)
        expect(note(page, MISSING)).to_have_count(0)
        go_on(page)
        expect(text(page, "Title")).to_have_value("")
        expect(folder_button(page)).to_have_text("Choose a folder")
        # And back to the whole one, with what was typed since.
        text(page, "Year").fill("1931")
        page.get_by_role("button", name="Back", exact=True).click()
        choice(page, "Whole picture").check()
        go_on(page)
        expect(text(page, "Title")).to_have_value("Tall one")
        expect(text(page, "Year")).to_have_value("1931")
        expect(folder_button(page)).to_have_text("Albums")


@pytest.mark.parametrize("window", [None, PHONE])
def test_an_ai_image_says_why_it_is_one(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        mark(page, "Albums/Nested", "ai-image")
        chosen = lose(page, art_root, BLUE_RAY)
        (art_root / BLUE_RAY).parent.rmdir()
        add(page, chosen)
        if window:
            page.set_viewport_size(window)
        expect(note(page, "Its folder, “Nested”, is not there now.")).to_be_visible()
        go_on(page)
        choose_folder(page, "Albums")
        kind = page.get_by_label("Kind")
        expect(kind.locator("option").first).to_have_text("AI image")
        why = page.get_by_text("An AI image, because of the folder it was in before.")
        expect(why).to_be_visible()
        kind.select_option("Art")
        expect(why).to_have_count(0)
        kind.select_option("")
        add_button(page).click()
        expect(page.get_by_text("It is back, in “Albums”.")).to_be_visible()
        assert stored(page)["kind"] == "ai-image"


# A low window has a form that scrolls, and a high one has room to spare.
@pytest.mark.parametrize(
    "window",
    [None, {"width": 1440, "height": 1300}, {"width": 1280, "height": 680}, PHONE],
)
@pytest.mark.parametrize("field", ["Title", "Description"])
def test_an_answer_that_comes_late_moves_nothing_and_replaces_nothing(
    browser: Browser, art_root: Path, tmp_path: Path, window: Window, field: str
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        describe(page, BLUE_RAY, title="Mine", artist="Ada", tags=["Regattas", "Sea"])
        chosen = lose(page, art_root, BLUE_RAY)
        page.route(SENDING, held.append)
        add(page, chosen)
        if window:
            page.set_viewport_size(window)
        go_on(page)
        typed = text(page, field)
        typed.fill("Typed first")
        before = typed.bounding_box()
        held[0].continue_()
        expect(note(page, MISSING)).to_have_count(1)
        expect(box(page, "Artist")).to_have_value("Ada")
        after = typed.bounding_box()
        assert before and after
        assert after["y"] == pytest.approx(before["y"], abs=1)
        expect(typed).to_be_focused()
        expect(typed).to_have_value("Typed first")
        expect(text(page, "Title")).to_have_value(
            "Typed first" if field == "Title" else "Mine"
        )
        if window == PHONE:
            assert after["y"] < top_of_ledge(page)


def test_what_is_stored_is_shown_before_it_is_saved(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also when the user pressed "Add picture" before all of it arrived."""
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        mark(page, "Albums/Nested", "ai-image")
        chosen = lose(page, art_root, BLUE_RAY)
        page.route(SENDING, held.append)
        add(page, chosen)
        go_on(page)
        choose_folder(page, "Albums")
        add_button(page).click()
        wait_until(page, lambda: len(held) == 1, "the page to send the picture")
        held[0].continue_()
        expect(note(page, MISSING)).to_be_visible()
        expect(page.get_by_text("Not added yet.")).to_be_visible()
        expect(page.get_by_text("An AI image, because of")).to_be_visible()
        assert missing_works(page) == 1
        add_button(page).click()
        expect(page.get_by_text("It is back, in “Albums”.")).to_be_visible()


@pytest.mark.parametrize("holds", ["Art", None])
def test_a_folder_inside_the_empty_one_keeps_its_own_mark(
    browser: Browser, art_root: Path, tmp_path: Path, holds: str | None
) -> None:
    (art_root / "Box/Ai").mkdir(parents=True)
    robot = picture(400, 300, name="Robot.png")
    (art_root / "Box/Ai/Robot.png").write_bytes(robot["buffer"])
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "other")
        mark(page, "Box/Ai", "ai-image")
        add(page, lose(page, art_root, "Box/Ai/Robot.png"))
        go_on(page)
        choose_folder(page, "Box")
        if holds:
            page.get_by_role("button", name=holds, exact=True).click()
        expect(page.get_by_text("An AI image, because of")).to_be_visible()
        add_button(page).click()
        expect(page.get_by_text("It is back, in “Box”.")).to_be_visible()
        assert stored(page)["kind"] == "ai-image"


def test_a_file_that_turned_up_meanwhile_is_not_added_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        chosen = lose(page, art_root, BLUE_RAY)
        add(page, chosen)
        go_on(page)
        choose_folder(page, "Albums")
        page.get_by_label("Kind").select_option("Art")
        text(page, "Title").fill("Not for that work")
        (art_root / BLUE_RAY).write_bytes(chosen["buffer"])
        assert page.request.post("/api/rescan").ok
        add_button(page).click()
        expect(page.get_by_text("It was added already.")).to_be_visible()
        expect(page.get_by_role("heading", level=1, name="Blue Ray")).to_be_visible()


def test_a_work_that_went_missing_meanwhile_is_told_before_it_comes_back(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        chosen = same_file(art_root, BLUE_RAY)
        describe(page, BLUE_RAY, title="Mine", artist="Ada", kind="art")
        page.route(SENDING, held.append)
        add(page, chosen)
        go_on(page)
        choose_folder(page, "Albums")
        text(page, "Year").fill("1931")
        wait_until(page, lambda: len(held) == 1, "the page to send the picture")
        held[0].continue_()
        # It says so above the form, where "Next" was pressed already.
        expect(note(page, ON_THE_WALL)).to_be_visible()
        expect(page.get_by_role("link", name="Open it")).to_be_visible()
        lose(page, art_root, BLUE_RAY)
        page.get_by_label("Kind").select_option("Art")
        add_button(page).click()
        expect(
            page.get_by_text("What Artwall knows about this picture changed just now.")
        ).to_be_visible()
        expect(note(page, MISSING)).to_be_visible()
        expect(text(page, "Title")).to_have_value("Mine")
        expect(text(page, "Year")).to_have_value("1931")
        add_button(page).click()
        expect(page.get_by_text("It is back, in “Albums”.")).to_be_visible()
        assert stored(page)["artist"] == "Ada"
