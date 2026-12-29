"""An art root that Artwall can only read, which each way in tells before a file is
chosen."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose,
    fill_in,
    folder_button,
    go_on_question,
    hung,
    label,
    picture,
    plus,
    received,
    wall_to_add_to,
)
from pages.dropping import drop, on_disk
from pages.kept_picture import titled, wait_until_kept
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.files import file_snapshot
from support.folder_walls import DESKTOP, PHONE

pytestmark = pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")

ONLY_READ = "Artwall can only read your art folder"
WHAT_TO_ALLOW = (
    "Give the user that runs Artwall permission to write in the folder. In Docker, also "
    "take “read_only” or “readonly” away from the art folder, and start Artwall again."
)
LOOK = "**/api/pictures-to-add/art-folder"


@pytest.fixture
def shut(art_root: Path) -> Iterator[Path]:
    """The art root, where Artwall may not write until a test allows it."""
    art_root.chmod(0o555)
    yield art_root
    art_root.chmod(0o755)


def open_wall(page: Page) -> None:
    """Open the wall anew, and wait until it knows whether Artwall can write."""
    with page.expect_response(LOOK):
        page.reload(wait_until="domcontentloaded")
    wait_for_artwork(page)


def expect_only_read(page: Page) -> None:
    expect(label(page).get_by_role("heading", level=1)).to_have_text(ONLY_READ)
    expect(label(page).get_by_role("alert")).to_contain_text(
        "It cannot add pictures until it may write there as well."
    )
    expect(label(page)).to_contain_text(WHAT_TO_ALLOW)


def try_again(page: Page) -> None:
    page.get_by_role("button", name="Try again").click()


def press_plus(page: Page) -> None:
    plus(page).click()


def press_in_menu(page: Page) -> None:
    open_menu(page).get_by_role("button", name="Add a picture").click()


@pytest.mark.parametrize(
    ("screen", "press"), [(DESKTOP, press_plus), (PHONE, press_in_menu)]
)
def test_a_press_says_so_and_trying_again_opens_the_choice(
    browser: Browser,
    shut: Path,
    tmp_path: Path,
    screen: dict[str, int],
    press: Callable[[Page], None],
) -> None:
    before = file_snapshot(shut)
    with wall_to_add_to(browser, shut, tmp_path, viewport=screen) as page:
        open_wall(page)
        choosers: list[object] = []
        page.on("filechooser", choosers.append)
        press(page)
        expect_only_read(page)
        with page.expect_response(LOOK):
            try_again(page)
        expect_only_read(page)
        assert choosers == []
        assert file_snapshot(shut) == before

        shut.chmod(0o755)
        choose(page, page.get_by_role("button", name="Try again"), picture(800, 600))
        expect(hung(page)).to_be_visible()


def test_a_dropped_file_waits_until_it_is_allowed(
    browser: Browser, shut: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, shut, tmp_path) as page:
        open_wall(page)
        desk = tmp_path / "desk"
        drop(page, on_disk(desk, picture(800, 600)), (700, 300))
        expect_only_read(page)
        # The next one takes its place.
        drop(page, on_disk(desk, picture(1600, 900, name="Boats.png")), (700, 300))
        expect_only_read(page)
        assert received(tmp_path / "data") == []
        shut.chmod(0o755)
        try_again(page)
        expect(label(page)).to_contain_text("It fits the Frame")


def test_the_empty_wall_says_so_too(browser: Browser, tmp_path: Path) -> None:
    root = tmp_path / "art"
    root.mkdir(mode=0o555)
    try:
        with wall_to_add_to(browser, root, tmp_path, has_art=False) as page:
            with page.expect_response(LOOK):
                page.reload()
            page.locator("#wall").get_by_role("button", name="Add a picture").click()
            expect_only_read(page)
            page.get_by_role("button", name="Cancel").click()
            expect(page.get_by_text("This wall is still empty")).to_be_visible()
    finally:
        root.chmod(0o755)


def test_a_file_dropped_before_that_is_known_is_not_sent(
    browser: Browser, shut: Path, tmp_path: Path
) -> None:
    """Artwall could still write when the wall opened."""
    shut.chmod(0o755)
    with wall_to_add_to(browser, shut, tmp_path) as page:
        open_wall(page)
        shut.chmod(0o555)
        drop(page, on_disk(tmp_path / "desk", picture(800, 600)), (700, 300))
        expect_only_read(page)
        assert received(tmp_path / "data") == []


def test_a_picture_from_before_is_offered_once_it_is_allowed(
    browser: Browser, shut: Path, tmp_path: Path
) -> None:
    shut.chmod(0o755)
    with wall_to_add_to(browser, shut, tmp_path) as page:
        add(page, picture(800, 600))
        fill_in(page, title="Dusk")
        wait_until_kept(page, titled("Dusk"))
        shut.chmod(0o555)
        page.once("dialog", lambda one: one.accept())
        page.goto("about:blank")
        with page.expect_response(LOOK):
            page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        plus(page).click()
        expect_only_read(page)
        shut.chmod(0o755)
        try_again(page)
        expect(go_on_question(page)).to_be_visible()
        answer(page, "Go on")
        # It is there once the folders are, and without it nothing is added.
        expect(folder_button(page)).to_contain_text("Albums")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()


def test_without_an_answer_it_says_that(
    browser: Browser, shut: Path, tmp_path: Path
) -> None:
    """Artwall has to start again for some of what helps."""
    with wall_to_add_to(browser, shut, tmp_path) as page:
        open_wall(page)
        plus(page).click()
        expect_only_read(page)
        page.route(LOOK, lambda one: one.abort())
        try_again(page)
        expect(label(page).get_by_role("alert")).to_contain_text(
            "Artwall does not answer."
        )
        page.keyboard.press("Escape")
        wait_for_artwork(page)
