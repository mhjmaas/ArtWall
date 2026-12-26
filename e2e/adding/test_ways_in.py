"""Adding a picture from the menu and from an empty wall."""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add_button,
    choose,
    choose_folder,
    details,
    go_on,
    holds,
    hung,
    picture,
    plus,
    tools,
    wall_to_add_to,
)
from pages.curator_queue import telling
from pages.dropping import drop, on_disk
from pages.frames import frame_id, wall_with_frames
from pages.wall import artwork_link
from pages.wall_menu import menu, menu_button, open_menu
from support.fake_frame import FakeFrame
from support.folder_walls import (
    DESKTOP,
    LANDSCAPE_PHONE,
    PHONE,
    SMALL_PHONE,
    TABLET,
)
from support.scan_events import FAKE_SCAN_EVENTS


@pytest.mark.parametrize("screen", [PHONE, SMALL_PHONE, LANDSCAPE_PHONE])
def test_where_the_menu_stands_alone_it_starts_with_adding(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path, viewport=screen) as page:
        assert tools(page) == ["Menu"]
        buttons = open_menu(page).get_by_role("button")
        expect(buttons.nth(0)).to_have_text("Add a picture")
        expect(buttons.nth(1)).to_have_text("Open a random work")
        assert menu(page).evaluate("menu => menu.scrollHeight <= menu.clientHeight")
        first, second = buttons.nth(0).bounding_box(), buttons.nth(1).bounding_box()
        assert first and second
        assert first["width"] == second["width"]
        choose(page, buttons.nth(0), picture(800, 600))
        expect(hung(page)).to_be_visible()
        go_on(page)
        choose_folder(page, "Albums")
        page.get_by_label("Kind").select_option("Art")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()


def test_closing_the_choice_ends_at_the_menu_button(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path, viewport=PHONE) as page:
        with page.expect_file_chooser() as opened:
            open_menu(page).get_by_role("button", name="Add a picture").click()
        expect(menu(page)).to_have_count(0)
        opened.value.set_files([])
        expect(menu_button(page)).to_be_focused()


@pytest.mark.parametrize("width", [640, 700, 900, 1280])
def test_from_640px_wide_the_ledge_has_it_and_nothing_overlaps(
    browser: Browser, tmp_path: Path, tv: FakeFrame, width: int
) -> None:
    """Also with what is on the Frame, and how far the Curator is."""
    with wall_with_frames(browser, tmp_path, tv) as page:
        (work, *_) = page.request.get("/api/art").json()["items"]
        frame = frame_id(page, "Living Room Frame")
        sent = page.request.post(
            f"/api/art/{work['id']}/send", data={"frame": frame, "mat": None}
        )
        assert sent.ok, sent.text()
        page.set_viewport_size({"width": width, "height": 900})
        told = page.request.get("/api/curator/queue").json()
        telling(page, {**told, "state": "working", "done": 14920, "of": 73480})
        page.reload(wait_until="domcontentloaded")
        shows_all = width == 1280
        chip = page.get_by_role("link", name="Curating, 20%")
        expect(chip).to_be_visible(visible=shows_all)
        expect(page.locator(".on-frame-link")).to_be_visible(visible=width >= 900)
        expect(plus(page)).to_be_in_viewport(ratio=1)
        assert len(tools(page)) == 5
        edges = page.locator(".wall-ledge").evaluate(
            """(ledge) => [...ledge.children]
                .flatMap((one) => one.matches('.wall-tools') ? [...one.children] : [one])
                // The logo is on the wall now, and the field has its place.
                .filter((one) => getComputedStyle(one).visibility === 'visible')
                .map((one) => one.getBoundingClientRect())
                .filter(({ width }) => width > 0)
                .map(({ left, right }) => [left, right])"""
        )
        for (_, end), (start, _) in pairwise(edges):
            assert end <= start + 0.5
        assert edges[-1][1] <= width
        assert page.evaluate("document.documentElement.scrollWidth") == width
        search = page.get_by_role("searchbox").bounding_box()
        assert search and search["width"] >= 120
        open_menu(page)
        expect(menu(page).get_by_role("button", name="Add a picture")).to_have_count(0)


def empty_wall(page: Page) -> None:
    """Expect the words of an empty wall with both of its buttons."""
    wall = page.locator("#wall")
    expect(wall.get_by_role("heading")).to_have_text("This wall is still empty")
    expect(wall).to_contain_text(
        "Add your first picture here, or copy art into your art folder. "
        "Artwall notices that by itself."
    )
    expect(wall.get_by_role("button")).to_have_text(["Add a picture", "Rescan art"])


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE, LANDSCAPE_PHONE])
def test_the_first_picture_is_added_from_the_empty_wall(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    (tmp_path / "art").mkdir()
    with wall_to_add_to(
        browser, tmp_path / "art", tmp_path, has_art=False, viewport=screen
    ) as page:
        empty_wall(page)
        roomy = screen in (DESKTOP, TABLET)
        assert tools(page) == (["Add a picture", "Menu"] if roomy else ["Menu"])
        button = page.locator("#wall").get_by_role("button", name="Add a picture")
        expect(button).to_have_css("background-color", "rgb(22, 28, 26)")
        with page.expect_response("**/api/rescan"):
            page.locator("#wall").get_by_role("button", name="Rescan art").click()
        empty_wall(page)
        choose(page, button, picture(800, 600))
        go_on(page)
        choose_folder(page, "Your art folder itself")
        page.get_by_label("Kind").select_option("Art")
        add_button(page).click()
        expect(page.get_by_text("Added to your art folder.")).to_be_visible()
        page.get_by_role("link", name="Back to wall").click()
        artwork_link(page, "Harbor").wait_for()


def test_a_file_is_dropped_on_the_empty_wall(browser: Browser, tmp_path: Path) -> None:
    (tmp_path / "art").mkdir()
    with wall_to_add_to(browser, tmp_path / "art", tmp_path, has_art=False) as page:
        empty_wall(page)
        drop(page, on_disk(tmp_path / "desk", picture(800, 600)), (700, 300))
        expect(hung(page)).to_be_visible()
        go_on(page)
        expect(details(page)).to_be_visible()
        expect(holds(page)).to_have_count(0)


def test_other_walls_without_art_say_what_they_said(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.goto("/?q=zzz")
        page.get_by_role("heading", name="Nothing here matches all of that").wait_for()
        expect(page.locator("#wall").get_by_role("button")).to_have_text(
            ["Clear search and filters"]
        )


def test_the_first_scan_says_what_it_said(browser: Browser, tmp_path: Path) -> None:
    (tmp_path / "art").mkdir()
    with wall_to_add_to(browser, tmp_path / "art", tmp_path, has_art=False) as page:
        page.add_init_script(FAKE_SCAN_EVENTS)
        page.reload(wait_until="domcontentloaded")
        empty_wall(page)
        wall = page.locator("#wall")
        page.evaluate("tell({ status: 'scanning', scanned: 12 })")
        expect(wall.get_by_role("heading")).to_have_text("Hanging your art")
        expect(wall.get_by_role("button")).to_have_count(0)
        page.evaluate("tell({ status: 'failed', error: 'Art root is gone' })")
        expect(wall.get_by_role("heading")).to_have_text(
            "Your art could not be scanned"
        )
        expect(wall.get_by_role("button")).to_have_text(["Rescan art"])
