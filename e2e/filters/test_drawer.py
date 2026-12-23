"""Browser coverage for finding filters in the drawer above the ledge."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.filter_drawer import (
    collection,
    drawer,
    favorites,
    folder,
    open_filters,
    open_library,
    open_tab,
    option_names,
    show,
)
from pages.wall import artwork_link, wait_for_titles
from support.files import put_in
from support.folder_walls import DESKTOP, PHONE, fill_folders, heading_words


def focused(page: Page) -> str:
    """Return the accessible name of what has the keyboard."""
    name: str = page.evaluate(
        "document.activeElement.ariaLabel ?? document.activeElement.textContent"
    )
    return name


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_hundreds_of_options_are_listed_and_found(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Only options near the screen are in the page, and all can be reached."""
    folders = {f"Artists/Artist {number}": 1 for number in range(1, 301)}
    fill_folders(tmp_path / "art", {"Albums": 2})
    names = [f"Theme {number}" for number in range(1, 401)]
    put_in(tmp_path / "art" / "Albums" / "Albums 000.png", *names)
    put_in(tmp_path / "art" / "Albums" / "Albums 001.png", "Theme 7", "Theme 42")
    with open_library(browser, tmp_path, folders, screen) as page:
        open_filters(page)
        expect(page.get_by_role("tab", name="Collections")).to_have_text(
            "Collections400"
        )
        expect(page.get_by_role("tab", name="Folders")).to_have_text("Folders302")
        assert option_names(page, "Collections")[:4] == [
            "Theme 7",
            "Theme 42",
            "Theme 1",
            "Theme 2",
        ]
        assert page.locator(".option").count() < 70
        page.get_by_role("button", name="Most works first").click()
        assert option_names(page, "Collections")[:2] == ["Theme 1", "Theme 2"]

        collection(page, "Theme 1").focus()
        page.keyboard.press("End")
        assert focused(page) == "Theme 400"
        expect(collection(page, "Theme 400")).to_be_in_viewport()
        page.keyboard.press("Space")
        expect(show(page)).to_have_text("Show 1 work")
        page.get_by_role("button", name="Clear").click()

        folder(page, "Artists/Artist 1").focus()
        page.keyboard.press("End")
        assert focused(page) == "Artist 300"
        assert page.locator(".option").count() < 70

        search = page.get_by_role("searchbox")
        search.fill("ARTIST 29")
        expect(page.get_by_role("tab", name="Folders")).to_have_text("Folders13")
        found = option_names(page, "Folders")
        assert found[:4] == ["Artist 29", "Artist 129", "Artist 229", "Artist 290"]
        expect(show(page)).to_have_text("Show 13 works")
        expect(page.get_by_role("tab", name="Collections")).to_have_text(
            "Collections0"
        )
        open_tab(page, "Collections")
        page.get_by_text("No collections match “ARTIST 29”").wait_for()


def test_the_drawer_works_from_the_keyboard(browser: Browser, tmp_path: Path) -> None:
    """Arrows move through options, folders, and tabs without moving the wall."""
    folders = {"Style/Cubism/Early": 1, "Style/Cubism/Late": 1, "Style/Etching": 2}
    with open_library(browser, tmp_path, {**folders, "Top 10": 9}) as page:
        page.get_by_role("searchbox").focus()
        drawer(page).wait_for()
        page.get_by_role("tab", name="Collections").focus()
        page.keyboard.press("ArrowDown")
        assert focused(page).startswith("Folders")
        page.get_by_role("searchbox").focus()
        page.keyboard.press("ArrowDown")
        assert focused(page) == "Style"
        page.keyboard.press("ArrowRight")
        assert focused(page) == "Cubism"
        page.keyboard.press("ArrowRight")
        page.keyboard.press("ArrowDown")
        assert focused(page) == "Late"
        page.keyboard.press("Space")
        expect(show(page)).to_have_text("Show 1 work")
        page.keyboard.press("ArrowLeft")
        assert focused(page) == "Cubism"
        expect(folder(page, "Style/Cubism")).to_have_js_property("indeterminate", True)
        page.keyboard.press("ArrowLeft")
        assert focused(page) == "Style"
        page.keyboard.press("End")
        assert focused(page) == "Top 10"
        assert page.locator(".wall-scroller").evaluate("(wall) => wall.scrollLeft") == 0

        # A link to a folder starts beside it, and choosing others stays there.
        page.goto("/?folder=Style/Cubism")
        open_filters(page)
        open_tab(page, "Folders")
        page.get_by_role("searchbox").focus()
        page.keyboard.press("ArrowDown")
        assert focused(page) == "Style"
        page.keyboard.press("ArrowRight")
        assert focused(page) == "Cubism"
        page.keyboard.press("Space")
        expect(show(page)).to_have_text("Show 13 works")
        assert focused(page) == "Cubism"
        page.keyboard.press("Space")
        token = page.get_by_role("button", name="Remove filter Style / Cubism")
        token.focus()
        page.keyboard.press("Enter")
        expect(token).to_have_count(0)
        # The count before stays until the new one has loaded.
        expect(show(page)).to_have_text("Show 13 works")
        assert focused(page) == "Show 13 works"
        page.keyboard.press("Enter")
        assert focused(page) == "Filters"
        open_filters(page)
        page.get_by_role("checkbox", name="Cubism").check()

        page.get_by_role("searchbox").fill("late")
        page.keyboard.press("Escape")
        drawer(page).wait_for(state="detached")
        assert focused(page) == "Filters, 1 on"
        expect(page.get_by_role("searchbox")).to_have_value("late")


def test_a_folder_includes_the_folders_inside_it(
    browser: Browser, tmp_path: Path
) -> None:
    """Folders around and inside a selected one show how they relate to it."""
    long = "A very long folder name that goes on about the collection " * 3
    folders = {"Style/Cubism/Early": 1, f"Style/{long.strip()}": 2, "Top 10": 1}
    with open_library(browser, tmp_path, folders) as page:
        open_filters(page)
        folder(page, "Style/Cubism/Early").check()
        expect(folder(page, "Style")).to_have_js_property("indeterminate", True)
        folder(page, "Style").check()
        expect(show(page)).to_have_text("Show 3 works")
        # The folder inside needs no filter of its own any more.
        assert page.get_by_role("button", name="Remove filter").count() == 1

        early = folder(page, "Style/Cubism/Early")
        expect(early).to_be_checked()
        expect(early).to_be_disabled()
        early.press("Space")
        expect(early).to_be_checked()
        expect(show(page)).to_have_text("Show 3 works")
        assert page.get_by_text("All included", exact=True).count() == 2
        assert page.evaluate("document.documentElement.scrollWidth") == 1440

        page.get_by_role("button", name="Remove filter Style").click()
        expect(early).not_to_be_checked()


def test_tokens_show_and_remove_the_active_filters(
    browser: Browser, tmp_path: Path
) -> None:
    """Tokens that do not fit are counted, and can all be listed."""
    names = ["Impressionism", "Cubism", "Expressionism", "Abstract Expressionism"]
    folders = {f"Style/{name}": 1 for name in names}
    address = "/?" + "&".join(f"folder=Style/{name}" for name in names)
    with open_library(browser, tmp_path, folders, path=address) as page:
        tokens = page.get_by_role("search").get_by_role("button")
        # The field is wider at the start of the wall, where the ledge has no logo.
        expect(tokens).to_have_text(["Impressionism", "Cubism", "Expressionism", "+1"])
        page.get_by_role("button", name="Filters, 4 on").wait_for()
        tokens.first.click()
        expect(tokens).to_have_text(["Cubism", "Expressionism", "+1"])
        assert drawer(page).count() == 0

        page.get_by_role("button", name="Show all 3 filters").click()
        listed = page.get_by_role("group", name="Active filters").get_by_role("button")
        assert listed.count() == 3
        listed.last.click()
        expect(tokens).to_have_text(["Cubism", "Expressionism"])

        search = page.get_by_role("searchbox")
        search.press("Backspace")
        expect(tokens).to_have_text(["Cubism"])
        expect(show(page)).to_have_text("Show 1 work")
        search.fill("no such words")
        expect(show(page)).to_have_text("Show 0 works")
        search.fill("")
        expect(show(page)).to_have_text("Show 1 work")
        search.fill("cub")
        page.get_by_role("button", name="Clear", exact=True).click()
        expect(search).to_have_value("")
        expect(show(page)).to_have_text("Show 4 works")
        page.wait_for_url("**/")


def test_favorites_stand_apart_and_narrow_the_collections(
    browser: Browser, tmp_path: Path
) -> None:
    """Favorites intersects with the collections, which are alternatives."""
    fill_folders(tmp_path / "art", {"A": 3})
    put_in(tmp_path / "art" / "A" / "A 000.png", "Sea", "Favorites")
    put_in(tmp_path / "art" / "A" / "A 001.png", "Sky")
    with open_library(browser, tmp_path, {"A": 3}) as page:
        for item in page.request.get("/api/art").json()["items"][1:]:
            page.request.put(f"/api/art/{item['id']}/favorite", data={"favorite": True})
        open_filters(page)
        assert option_names(page, "Collections") == ["Favorites", "Sea", "Sky"]
        collection(page, "Sea").check()
        collection(page, "Sky").check()
        expect(show(page)).to_have_text("Show 2 works")
        favorites(page).check()
        wait_for_titles(page, ["A 001"])
        expect(page.locator(".favorites-option .option-count")).to_have_text("2")
        assert "Sidecar" not in page.locator("body").inner_text()


def test_a_kind_or_status_of_a_newer_artwall_is_left_out(
    browser: Browser, tmp_path: Path
) -> None:
    """A tab can still be open from before an update."""

    def answer(route: Route) -> None:
        response = route.fetch()
        options = response.json()
        for group in ("kinds", "statuses"):
            options[group].insert(0, {"name": "from-later", "count": 1})
        route.fulfill(response=response, json=options)

    with open_library(browser, tmp_path, {"A": 2, "B": 1}) as page:
        page.route("**/api/art/options", answer)
        open_filters(page)
        open_tab(page, "Kind and status")
        expect(page.get_by_role("checkbox", name="Other")).to_be_visible()
        expect(page.get_by_text("from-later")).to_have_count(0)


def test_failed_options_can_be_loaded_again(browser: Browser, tmp_path: Path) -> None:
    """An error says what failed, and the search works meanwhile."""
    with open_library(browser, tmp_path, {"A": 2, "B": 1}) as page:
        page.route("**/api/art/options", lambda route: route.fulfill(status=500))
        page.get_by_role("searchbox").fill("B 0")
        page.get_by_role("alert").get_by_text("could not be loaded").wait_for()
        wait_for_titles(page, ["B 000"])
        page.unroute("**/api/art/options")
        page.get_by_role("button", name="Try again").click()
        page.get_by_role("tab", name="Folders").wait_for()
        expect(page.get_by_role("alert")).to_have_count(0)
        assert heading_words(page) == [["B", "matching “B 0”", "1 work"]]
        artwork_link(page, "B 000").click()
        page.get_by_role("heading", level=1, name="B 000").wait_for()
