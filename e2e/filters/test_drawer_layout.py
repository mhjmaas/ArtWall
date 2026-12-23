"""Browser coverage for how the filter drawer shares the screen with the wall."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.filter_drawer import (
    close_filters,
    drawer,
    folder,
    open_filters,
    open_library,
    option_names,
    show,
)
from pages.wall import wait_for_artwork, wait_for_titles
from pages.wall_steps import ROWS, scroll_to
from support.addresses import plain
from support.files import artwork_id_of, put_in
from support.folder_walls import DESKTOP, PHONE, TABLET, fill_folders
from support.waiting import next_frames, wait_until

LARGE = {"width": 1920, "height": 1080}
LANDSCAPE_PHONE = {"width": 844, "height": 390}
FIRST_VISIBLE = """() => {
    const links = [...document.querySelectorAll('#wall [data-artwork-id]')];
    const boxes = links.map((link) => [link, link.getBoundingClientRect()]);
    return boxes.filter(([, box]) => box.left + box.width / 2 >= 0)
        .sort(([, a], [, b]) => a.left - b.left || a.top - b.top)[0][0].ariaLabel;
}"""


@pytest.mark.parametrize(("screen", "rows"), [(DESKTOP, 2), (LARGE, 3), (TABLET, 4)])
def test_the_wall_shrinks_and_comes_back_to_the_same_artwork(
    browser: Browser, tmp_path: Path, screen: dict[str, int], rows: int
) -> None:
    """The chosen distance returns with the wall, at the artwork it was at."""
    with open_library(browser, tmp_path, {"": 200}, screen) as page:
        page.evaluate("localStorage.setItem('artwall-rows', '6')")
        page.reload()
        wait_for_artwork(page)
        scroll_to(page, 1200)
        page.wait_for_function("!document.querySelector('[data-empty-place]')")
        assert page.evaluate(ROWS) == 6
        kept = page.get_by_role("link", name=page.evaluate(FIRST_VISIBLE))
        place = kept.bounding_box()

        open_filters(page)
        assert page.evaluate(ROWS) == rows
        expect(kept).to_be_in_viewport()
        wall = page.locator("#wall").bounding_box()
        panel = drawer(page).bounding_box()
        assert wall is not None and panel is not None
        assert wall["height"] > 400 and panel["y"] >= wall["y"] + wall["height"]

        close_filters(page)
        assert page.evaluate(ROWS) == 6
        assert kept.bounding_box() == place
        assert page.evaluate("localStorage.getItem('artwall-rows')") == "6"


def test_a_close_wall_does_not_get_more_rows(browser: Browser, tmp_path: Path) -> None:
    """Two rows stay two on a large screen, where three would fit."""
    with open_library(browser, tmp_path, {"": 60}, LARGE) as page:
        page.evaluate("localStorage.setItem('artwall-rows', '2')")
        page.reload()
        wait_for_artwork(page)
        open_filters(page)
        assert page.evaluate(ROWS) == 2


def test_a_phone_gets_a_sheet_over_the_wall(browser: Browser, tmp_path: Path) -> None:
    """The sheet opens without the keyboard and shows one level at a time."""
    folders = {"Style/Cubism/Early": 1, "Style/Etching": 2, "Top 10": 3}
    with open_library(browser, tmp_path, folders, PHONE, has_touch=True) as page:
        panel = open_filters(page)
        expect(page.get_by_role("searchbox")).not_to_be_focused()
        box = panel.bounding_box()
        assert box == {"x": 0, "y": 0, "width": 390, "height": 844 - 72}
        expect(page.locator("main")).to_have_js_property("inert", True)

        page.get_by_role("tab", name="Folders").tap()
        page.get_by_role("button", name="Open Style").tap()
        assert option_names(page, "Folders in Style") == ["Cubism", "Etching"]
        assert page.get_by_role("list", name="Folders in Art root").count() == 0
        page.get_by_role("button", name="Open Cubism").tap()
        page.get_by_role("checkbox", name="Early").tap()
        expect(show(page)).to_have_text("Show 1 work")
        page.get_by_role("button", name="Style", exact=True).tap()
        page.get_by_role("button", name="Art root").tap()
        assert option_names(page, "Folders in Art root") == ["Style", "Top 10"]
        assert page.evaluate("document.documentElement.scrollWidth") == 390

        show(page).tap()
        wait_for_titles(page, ["Early 000"])
        expect(page.locator("main")).to_have_js_property("inert", False)
        page.get_by_role("button", name="Filters, 1 on").wait_for()


def test_a_phone_on_its_side_gets_a_sheet_too(browser: Browser, tmp_path: Path) -> None:
    """A low window has no room for the wall above the drawer."""
    with open_library(browser, tmp_path, {"A": 9, "B": 2}, LANDSCAPE_PHONE) as page:
        box = open_filters(page).bounding_box()
        assert box is not None and (box["y"], box["height"]) == (0, 390 - 72)
        folder(page, "B").check()
        expect(show(page)).to_have_text("Show 2 works")


def test_the_sheet_stays_above_an_on_screen_keyboard(
    browser: Browser, tmp_path: Path
) -> None:
    """The field and the options share what the keyboard leaves of the screen."""
    keyboard = """
        const viewport = Object.assign(new EventTarget(), {
            height: innerHeight, width: innerWidth, scale: 1, pageTop: 0, offsetTop: 0,
        });
        Object.defineProperty(window, 'visualViewport', { value: viewport });
        window.showKeyboard = (height) => {
            viewport.height = innerHeight - height;
            viewport.dispatchEvent(new Event('resize'));
        };
    """
    with open_library(browser, tmp_path, {"A": 3}, PHONE, has_touch=True) as page:
        page.add_init_script(keyboard)
        page.reload()
        wait_for_artwork(page)
        page.get_by_role("searchbox").tap()
        panel = drawer(page)
        panel.wait_for()
        page.evaluate("showKeyboard(340)")
        page.wait_for_function(
            "document.querySelector('#artwork-query').getBoundingClientRect().bottom"
            " <= innerHeight - 340"
        )
        box = panel.bounding_box()
        assert box is not None and (box["y"], box["height"]) == (0, 844 - 340 - 72)
        folder(page, "A").tap()
        expect(show(page)).to_be_in_viewport()
        page.evaluate("showKeyboard(0)")
        expect(panel).to_have_css("height", f"{844 - 72}px")


def test_covers_load_when_they_show_and_after_the_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """Covers wait for the wall's pictures, two at a time, and only load once."""
    fill_folders(tmp_path / "art", {"A": 30, "B": 130})
    for number in range(130):
        put_in(tmp_path / "art" / "B" / f"B {number:03d}.png", f"Theme {number}")
    themed = [artwork_id_of(one) for one in (tmp_path / "art" / "B").glob("*.png")]
    with open_library(browser, tmp_path, {}) as page:
        # The artwork chosen ahead of time may be one of the covers.
        page.route("**/api/art/random?*", lambda route: route.abort())
        page.reload()
        requests: list[str] = []
        page.on("request", lambda request: requests.append(request.url))
        assert not any("/api/art/options" in url for url in requests)
        page.wait_for_load_state("networkidle")
        requests.clear()

        held: list[Route] = []
        page.route("**/api/art/thumbnail*", held.append)

        def covers_held() -> list[Route]:
            return [
                route
                for route in held
                if any(one in plain(route.request.url) for one in themed)
            ]

        open_filters(page)
        wait_until(page, lambda: len(covers_held()) >= 2, "covers on their way")
        next_frames(page)
        # Two connections stay free for artwork that comes near.
        assert len(covers_held()) == 2
        page.unroute("**/api/art/thumbnail*")
        while held:
            held.pop().continue_()
        page.wait_for_function(
            "document.querySelectorAll('.option-cover img').length > 10"
        )
        # Each cover with artwork loads, however long its queue.
        page.wait_for_function(
            """() => document.querySelectorAll('.option-cover img').length ===
                document.querySelectorAll('.option-cover:not([data-empty])').length"""
        )
        covers = [url for url in requests if "/api/art/thumbnail" in url]
        shown = page.locator(".option-cover img").count()
        # Those of the list that show, and the few on the wall that were not loaded.
        assert shown <= len(covers) < 60
        assert len(covers) == len(set(covers))
        assert all("size=small" in url for url in covers)

        requests.clear()
        close_filters(page)
        open_filters(page)
        expect(page.locator(".option-cover img")).to_have_count(shown)
        next_frames(page)
        assert not any("/api/art/thumbnail" in url for url in requests)
