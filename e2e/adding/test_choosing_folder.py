"""The folder that a picture goes in, and what it is there."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.adding import (
    add,
    add_button,
    choose_folder,
    details,
    folder_button,
    folder_list,
    folder_row,
    go_on,
    mark,
    names_in_list,
    new_folder,
    picture,
    wall_to_add_to,
)
from pages.controls import expect_kind, kind_field, press_kind
from pages.wall import wait_for_artwork
from support.files import make_image
from support.folder_walls import PHONE

ROOT = "Your art folder itself"


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    for number, folder in enumerate(
        ["AI images", "By Style/Expressionism", "By Style/Rococo", "Top 10"]
    ):
        make_image(root / folder / f"Work {number}.png", (number, 20, 30))
    return root


def test_the_list_opens_with_a_mouse_and_changes_nothing_when_cancelled(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "AI images", "ai-image")
        add(page, picture(4032, 3024))
        go_on(page)
        expect(folder_button(page)).to_have_text("Choose a folder")
        folder_button(page).click()
        expect(folder_list(page).get_by_label("Find a folder")).to_be_focused()
        expect(details(page)).to_have_count(0)
        assert names_in_list(page) == [ROOT, "AI images", "By Style", "Top 10"]
        expect(folder_row(page, ROOT)).to_contain_text(
            "Its works hang without a heading"
        )
        expect(folder_row(page, "AI images")).to_have_text("AI images1AI images")
        expect(folder_row(page, "Top 10")).to_have_text("Top 101")
        # The arrow only opens and closes.
        arrow = folder_list(page).get_by_role("button", name="Show folders in By Style")
        arrow.click()
        assert "Rococo" in names_in_list(page)
        expect(page.get_by_role("button", name="Use this folder")).to_be_disabled()
        arrow.click()
        assert "Rococo" not in names_in_list(page)
        # Pressing it chooses it as well, and then says that it has no mark.
        folder_row(page, "By Style").click()
        expect(folder_row(page, "By Style")).to_contain_text("No mark")
        assert "Rococo" in names_in_list(page)
        page.get_by_role("button", name="Cancel").click()
        expect(folder_button(page)).to_have_text("Choose a folder")
        expect(folder_button(page)).to_be_focused()
        choose_folder(page, "By Style", "Expressionism")
        expect(folder_button(page)).to_have_text("By Style / Expressionism")


def test_the_list_works_with_keys_alone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        folder_button(page).press("Enter")
        search = page.get_by_label("Find a folder")
        search.press_sequentially("ROCO")
        # The folders can come after what is typed.
        expect(folder_row(page, "Rococo")).to_contain_text("By Style")
        assert names_in_list(page) == ["Rococo"]
        search.fill("no such")
        expect(folder_list(page)).to_contain_text("No folder is called “no such”.")
        search.press("Escape")
        expect(folder_button(page)).to_be_focused()
        folder_button(page).press("Enter")
        expect(folder_row(page, ROOT)).to_be_visible()
        search.press("ArrowDown")
        expect(folder_row(page, ROOT)).to_be_focused()
        page.keyboard.press("ArrowDown")
        expect(new_folder(page)).to_be_focused()
        page.keyboard.press("ArrowDown")
        page.keyboard.press("ArrowDown")
        expect(folder_row(page, "By Style")).to_be_focused()
        page.keyboard.press("Enter")
        page.keyboard.press("ArrowDown")
        expect(new_folder(page)).to_be_focused()
        page.keyboard.press("ArrowDown")
        expect(folder_row(page, "Expressionism")).to_be_focused()
        page.keyboard.press("ArrowUp")
        page.keyboard.press("ArrowUp")
        expect(folder_row(page, "By Style")).to_be_focused()
        page.get_by_role("button", name="Use this folder").press("Enter")
        expect(folder_button(page)).to_have_text("By Style")
        expect(folder_button(page)).to_be_focused()


def test_the_kind_follows_the_folder_or_has_to_be_chosen(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "AI images", "ai-image")
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "AI images")
        expect_kind(page, "AI image, as its folder")
        # Without a Curator there is nothing to say about it.
        expect(details(page)).not_to_contain_text("Curator")
        choose_folder(page, "Top 10")
        expect_kind(page, None)
        expect(details(page)).to_contain_text(
            "Nobody marked this folder yet, so say what this picture is."
        )
        press_kind(page, "Other")
        expect(details(page)).to_contain_text(
            "This is for this picture alone. The folder stays without a mark."
        )
        # Pressing it again takes it back.
        press_kind(page, "Other")
        expect_kind(page, None)


@pytest.mark.parametrize("window", [None, PHONE])
def test_what_is_missing_is_asked_one_at_a_time(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int] | None
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        if window:
            page.set_viewport_size(window)
        go_on(page)
        add_button(page).click()
        words = page.get_by_text("Choose a folder first.")
        expect(words).to_be_in_viewport(ratio=1)
        expect(words).to_have_css("font-weight", "700")
        expect(folder_button(page)).to_be_focused()
        expect(folder_button(page)).to_have_css("border-width", "3px")
        choose_folder(page, "Top 10")
        expect(words).to_have_count(0)
        add_button(page).click()
        words = page.get_by_text(
            "Choose what this picture is. Nobody marked its folder yet."
        )
        expect(words).to_be_in_viewport(ratio=1)
        expect(kind_field(page).get_by_role("button").first).to_be_focused()
        expect(kind_field(page)).to_have_attribute("data-wrong", "true")
        expect(kind_field(page)).to_have_accessible_description(
            "Choose what this picture is. Nobody marked its folder yet."
        )
        assert not list((art_root / "Top 10").glob("Harbor*"))


def test_back_keeps_the_folder_and_the_kind(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Top 10")
        press_kind(page, "Art")
        page.get_by_role("button", name="Back", exact=True).click()
        expect(page.get_by_text("Step 1 of 2")).to_be_visible()
        go_on(page)
        expect(folder_button(page)).to_have_text("Top 10")
        expect_kind(page, "Art")


def test_it_starts_with_the_folder_of_the_wall_or_the_last_one(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:

        def starts_with(path: str, folder: str, width: int = 800) -> None:
            page.goto(path)
            wait_for_artwork(page)
            add(page, picture(width, 600))
            go_on(page)
            expect(folder_button(page)).to_have_text(folder)

        starts_with("/?folder=By+Style%2FRococo", "By Style / Rococo")
        press_kind(page, "Art")
        add_button(page).click()
        expect(page.get_by_text("Added to “Rococo”")).to_be_visible()
        # Two folders are not one.
        two = "/?folder=Top+10&folder=AI+images"
        to_the_wall = page.get_by_role("link", name="Back to wall")
        # Another picture, because the first one hangs already.
        starts_with(two, "By Style / Rococo", 900)
        to_the_wall.click()
        starts_with("/?folder=Top+10", "Top 10", 900)
        to_the_wall.click()
        shutil.rmtree(art_root / "By Style" / "Rococo")
        starts_with("/", "Choose a folder", 900)
