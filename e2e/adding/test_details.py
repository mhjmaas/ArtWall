"""The details of a picture that is added: filling them in, the name that its file gets
from them, and looking them up."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, FilePayload, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    details,
    go_on,
    leave_question,
    mark,
    picture,
    saved_as,
    told_picture,
    wall_to_add_to,
)
from pages.edit_form import box, button, origin, origins, stored, text
from pages.lookup_panel import fill_box, look_up_bedroom, panel, use_sources
from pages.wall import wait_for_artwork
from support.fake_source import Museum
from support.folder_walls import LANDSCAPE_PHONE, PHONE, TABLET
from support.told import told
from support.waiting import wait_until

SENDING = "**/api/pictures-to-add?*"
SAVING = "**/api/pictures-to-add/*/save"


def start(page: Page, chosen: FilePayload) -> None:
    """Choose a picture, and go on to a folder that is marked as art."""
    mark(page, "", "art")
    add(page, chosen)
    go_on(page)
    choose_folder(page, "Albums")


@pytest.mark.parametrize("window", [None, TABLET, PHONE, LANDSCAPE_PHONE])
def test_an_empty_form_is_enough(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int] | None
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        add(page, picture(800, 600))
        if window:
            page.set_viewport_size(window)
        go_on(page)
        choose_folder(page, "Albums")
        expect(text(page, "Title")).to_have_attribute("placeholder", "No title yet")
        for field in (box(page, "Artist"), text(page, "Year")):
            expect(field).to_have_value("")
            expect(field).to_have_attribute("placeholder", "Unknown")
        assert origin(page, "Title") is None
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        add_button(page).click()
        expect(page.get_by_role("heading", level=1, name="Harbor")).to_be_visible()


def test_the_form_starts_with_what_the_picture_tells(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page, told_picture("At Sea", "Ada Painter", "boats;quay"))
        expect(text(page, "Title")).to_have_value("At Sea")
        expect(box(page, "Artist")).to_have_value("Ada Painter")
        expect(text(page, "Year")).to_have_value("")
        expect(button(page, "Remove tag quay")).to_be_visible()
        assert origin(page, "Title") == "Your file"
        assert origin(page, "Year") is None
        expect(saved_as(page)).to_have_text("Ada Painter - At Sea.jpg")

        text(page, "Title").fill("Nocturne: Blue")
        text(page, "Year").fill("1931")
        button(page, "Remove tag quay").click()
        box(page, "Tags").fill("dusk")
        box(page, "Tags").press("Enter")
        assert origin(page, "Title") == "You"
        expect(saved_as(page)).to_have_text("Ada Painter - Nocturne - Blue (1931).jpg")

        # Back and on again keeps all of it.
        page.get_by_role("button", name="Back", exact=True).click()
        go_on(page)
        expect(text(page, "Title")).to_have_value("Nocturne: Blue")
        expect(button(page, "Remove tag dusk")).to_be_visible()
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()

        work = stored(page)
        assert work["filename"] == "Ada Painter - Nocturne - Blue (1931).jpg"
        assert (work["title"], work["year"]) == ("Nocturne: Blue", 1931)
        assert work["tags"] == ["boats", "dusk"]
        assert work["removed_tags"] == ["quay"]
        # The edit form shows the same.
        button(page, "Edit").click()
        expect(text(page, "Title")).to_have_value("Nocturne: Blue")
        expect(origins(page)).to_have_text(
            [
                "From: Its folder",
                "From: You",
                "From: You",
                "From: Your file",
                "From: Your file, You",
            ]
        )


def test_what_arrives_late_never_replaces_what_was_typed(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, held.append)
        start(page, told_picture("At Sea", "Ada Painter", "boats;quay"))
        text(page, "Title").fill("Mine")
        box(page, "Tags").fill("dusk")
        box(page, "Tags").press("Enter")
        wait_until(page, lambda: len(held) == 1, "the page to send the picture")
        held[0].continue_()
        expect(box(page, "Artist")).to_have_value("Ada Painter")
        expect(text(page, "Title")).to_have_value("Mine")
        for tag in ("boats", "quay", "dusk"):
            expect(button(page, f"Remove tag {tag}")).to_be_visible()


def test_saving_before_it_arrived_clears_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The user never saw what the picture tells, so did not leave it out."""
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, held.append)
        start(page, told_picture("At Sea", "Ada Painter", "boats"))
        box(page, "Tags").fill("dusk")
        box(page, "Tags").press("Enter")
        add_button(page).click()
        expect(add_button(page)).to_have_text("Saving…")
        wait_until(page, lambda: len(held) == 1, "the page to send the picture")
        held[0].continue_()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        work = stored(page)
        assert (work["title"], work["artist"]) == ("At Sea", "Ada Painter")
        assert work["tags"] == ["boats", "dusk"]
        assert work["removed_tags"] == []


@pytest.mark.parametrize("window", [None, PHONE])
def test_a_field_that_is_not_right_holds_it_up(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int] | None
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page, picture(800, 600))
        if window:
            page.set_viewport_size(window)
        year = text(page, "Year")
        year.fill("3000")
        add_button(page).click()
        words = page.get_by_text("Use a whole number from 1 to 2100.")
        expect(words).to_be_in_viewport(ratio=1)
        expect(year).to_be_focused()
        year.fill("1931")
        expect(words).to_have_count(0)

        # What only the server finds stands at the field too.
        problem = {
            **told("style-not-in-list"),
            "loc": ["body", "style"],
            "type": "details",
        }
        page.route(
            SAVING, lambda one: one.fulfill(status=422, json={"detail": [problem]})
        )
        add_button(page).click()
        words = "Choose a style from the list, or none."
        expect(details(page).get_by_text(words)).to_be_in_viewport()
        expect(box(page, "Style")).to_be_focused()
        assert not list(art_root.rglob("Harbor*"))
        page.unroute(SAVING)
        text(page, "Description").fill("A harbor.")
        box(page, "Style").fill("Cubism")
        box(page, "Style").press("Tab")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()


def test_nothing_changes_while_it_is_saved(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SAVING, held.append)
        start(page, picture(800, 600))
        text(page, "Title").fill("Dusk")
        before = text(page, "Title").evaluate(
            "(one) => getComputedStyle(one).borderColor"
        )
        add_button(page).click()
        wait_until(page, lambda: len(held) == 1, "the page to save")
        for field in (
            text(page, "Title"),
            box(page, "Artist"),
            text(page, "Year"),
            box(page, "Style"),
            text(page, "Description"),
            box(page, "Tags"),
        ):
            expect(field).not_to_be_editable()
        expect(text(page, "Title")).not_to_have_css("border-color", before)
        held[0].continue_()
        expect(page.get_by_role("heading", level=1, name="Dusk")).to_be_visible()


@pytest.mark.parametrize("window", [None, PHONE])
def test_looking_it_up(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    window: dict[str, int] | None,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        start(page, picture(800, 600, name="The Bedroom.png"))
        if window:
            page.set_viewport_size(window)
        text(page, "Title").fill("Bedroom")
        button(page, "Look it up").click()
        if window:
            expect(details(page)).to_have_count(0)
            page.get_by_role("button", name="Back", exact=True).click()
            expect(button(page, "Look it up")).to_be_focused()
        else:
            form, found = details(page).bounding_box(), panel(page).bounding_box()
            assert form and found
            assert (form["width"], found["width"]) == (400, 344)
            assert found["x"] - form["x"] - form["width"] == pytest.approx(34, abs=1)
            button(page, "Close lookup").click()
        look_up_bedroom(page)
        button(page, "Use everything found").click()
        expect(text(page, "Title")).to_have_value("The Bedroom")
        expect(saved_as(page)).to_have_text("Vincent van Gogh - The Bedroom (1889).png")
        fill_box(page).get_by_role("button", name="Undo all").click()
        expect(text(page, "Title")).to_have_value("Bedroom")
        button(page, "Use everything found").click()
        text(page, "Year").fill("1890")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        work = stored(page)
        assert work["origins"]["title"]["name"] == "Museum"
        assert work["origins"]["year"] == {"type": "user"}
        # The artist, the year, the style, and the description are all there.
        assert work["curation_status"] == "checked-by-you"


def test_the_sources_open_over_it_and_all_stays(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        start(page, picture(800, 600))
        text(page, "Title").fill("Bedroom")
        button(page, "Look it up").click()
        for way in ("link", "Back"):
            page.get_by_role("link", name="Sources").click()
            expect(details(page)).to_be_hidden()
            assert page.url.endswith("/sources")
            if way == "link":
                page.get_by_role("link", name="Back to your picture").click()
            else:
                page.go_back()
            expect(text(page, "Title")).to_have_value("Bedroom")
            expect(panel(page)).to_be_visible()
        # The way forward leads to Settings again, also from the first step.
        page.get_by_role("button", name="Back", exact=True).click()
        page.go_forward()
        expect(page.get_by_role("link", name="Back to your picture")).to_be_visible()
        expect(page.get_by_text("Step 1 of 2")).to_be_hidden()
        page.go_back()
        expect(page.get_by_text("Step 1 of 2")).to_be_visible()
        go_on(page)
        expect(text(page, "Title")).to_have_value("Bedroom")
        page.get_by_role("link", name="Back to wall").click()
        answer(page, "Leave")
        wait_for_artwork(page)
        assert page.url.endswith("/")


def test_escape_asks_before_what_was_typed_is_lost(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page, picture(800, 600))
        text(page, "Title").fill("Dusk")
        for focused in (text(page, "Title"), page.get_by_role("main")):
            focused.focus()
            page.keyboard.press("Escape")
            expect(leave_question(page)).to_be_visible()
            page.keyboard.press("Escape")
            expect(leave_question(page)).to_have_count(0)
            expect(text(page, "Title")).to_have_value("Dusk")
        text(page, "Title").fill("")
        text(page, "Title").press("Escape")
        wait_for_artwork(page)
