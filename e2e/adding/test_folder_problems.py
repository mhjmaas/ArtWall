"""What is wrong with the folder of a picture, or with the drive that all art is on."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.adding import (
    add,
    add_button,
    choose_folder,
    fill_in,
    folder_button,
    folder_list,
    go_on,
    hung,
    label,
    names_in_list,
    picture,
    received,
    wall_to_add_to,
)
from pages.connection import SAVING, SENDING, expect_not_added
from support.files import file_snapshot, make_image
from support.folder_walls import DESKTOP, LANDSCAPE_PHONE, PHONE, SMALL_PHONE, TABLET
from support.waiting import wait_until

# As the server says them, which the tests of the API check.
SHUT = (
    "Artwall cannot write in “Albums”. Choose another folder, or allow it and try "
    "again."
)
FULL = (
    "The disk with “Albums” is full. Make room on it and try again, or choose a folder "
    "on another disk."
)
AWAY = (
    "Your art folder is empty now, so its drive may not be connected. Check that, and "
    "try again."
)


@pytest.mark.parametrize("window", [DESKTOP, PHONE])
@pytest.mark.parametrize(
    ("status", "kind", "message"),
    [(409, "folder-shut", SHUT), (507, "folder-full", FULL)],
)
def test_a_problem_stands_by_the_folder_until_another_one_is_chosen(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    window: dict[str, int],
    status: int,
    kind: str,
    message: str,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(
            SAVING,
            lambda route: route.fulfill(
                status=status, json={"detail": {"kind": kind, "message": message}}
            ),
        )
        add(page, picture(800, 600))
        page.set_viewport_size(window)
        fill_in(page, title="Boats")
        add_button(page).click()
        words = page.get_by_text(message, exact=True)
        expect(words).to_be_in_viewport(ratio=1)
        expect_not_added(page)
        expect(folder_button(page)).to_be_focused()
        expect(folder_button(page)).to_have_accessible_description(message)
        expect(page.get_by_role("alert")).to_have_count(0)
        expect(folder_button(page)).to_have_css("border-width", "3px")
        expect(page.get_by_label("Title")).to_have_value("Boats")
        page.unroute(SAVING)
        choose_folder(page, "Albums", "Nested")
        expect(words).to_have_count(0)
        expect(page.get_by_label("Kind")).to_have_value("art")
        add_button(page).click()
        expect(page.get_by_text("Added to “Nested”.")).to_be_visible()


def test_a_folder_that_is_gone_is_not_in_the_list(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums", "Nested")
        page.get_by_label("Kind").select_option("Art")
        shutil.rmtree(art_root / "Albums/Nested")
        with page.expect_response("**/pictures-to-add/folders"):
            add_button(page).click()
        expect_not_added(page)
        folder_button(page).click()
        expect(folder_list(page).get_by_role("button", name="Albums")).to_be_visible()
        assert "Nested" not in names_in_list(page)
        use = page.get_by_role("button", name="Use this folder")
        expect(use).to_have_attribute("aria-disabled", "true")


def test_an_empty_art_folder_is_told_right_after_choosing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    away = tmp_path / "away"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        (art_root / "Albums").rename(away)
        before = file_snapshot(art_root)
        add(page, picture(800, 600))
        told = label(page).get_by_role("alert")
        expect(told.get_by_role("heading", level=1)).to_have_text(
            "Your art folder is empty now"
        )
        expect(told).to_contain_text(
            "Artwall knows the art that hung here, and finds none of it. Check that the "
            "drive with your art is connected, and try again."
        )
        expect(told).to_contain_text(
            "Until then it adds nothing, so that your picture does not end up in the "
            "wrong place."
        )
        expect(hung(page)).to_be_visible()
        expect(page.get_by_role("button", name="Next")).to_have_count(0)
        again = page.get_by_role("button", name="Try again")
        for window in (SMALL_PHONE, PHONE, TABLET, LANDSCAPE_PHONE, DESKTOP):
            page.set_viewport_size(window)
            expect(again).to_be_in_viewport(ratio=1)
        again.click()
        expect(told).to_be_visible()
        assert received(tmp_path / "data") == []
        assert file_snapshot(art_root) == before
        away.rename(art_root / "Albums")
        again.click()
        expect(told).to_have_count(0)
        # Its folders are back as well.
        fill_in(page)
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()


def test_a_drive_that_comes_back_has_its_folders_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    away = tmp_path / "away"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        fill_in(page)
        (art_root / "Albums").rename(away)
        with page.expect_response("**/pictures-to-add/folders"):
            add_button(page).click()
        expect(page.get_by_text(AWAY, exact=True)).to_be_visible()
        expect_not_added(page)
        away.rename(art_root / "Albums")
        choose_folder(page, "Albums", "Nested")
        add_button(page).click()
        expect(page.get_by_text("Added to “Nested”.")).to_be_visible()


def test_an_art_folder_that_turns_out_to_be_empty_later(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The user went on before the server could refuse the picture."""
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, held.append)
        add(page, picture(800, 600))
        fill_in(page)
        wait_until(page, lambda: len(held) == 1, "the picture to be sent")
        shutil.rmtree(art_root / "Albums")
        held[0].continue_()
        page.unroute(SENDING)
        words = page.get_by_text(AWAY, exact=True)
        expect(words).to_have_role("alert")
        expect(folder_button(page)).to_have_css("border-width", "3px")
        expect_not_added(page)
        make_image(art_root / "Albums" / "Dawn.jpg", (205, 120, 90))
        choose_folder(page, "Your art folder itself")
        expect(words).to_have_count(0)
        add_button(page).click()
        expect(page.get_by_text("Added to your art folder.")).to_be_visible()
