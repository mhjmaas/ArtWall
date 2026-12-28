"""Browser coverage for the logo on pages without art: on the wall or the ledge."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, FloatRect, Locator, expect

from pages.first_setup import first_visit, go_to, heading, ledge, logo, press
from pages.wall import ledge_logo, painted_logo
from support.folder_walls import DESKTOP, PHONE, TABLET, open_folders
from support.server import running_server

# The smallest window with the logo on the wall. The words need all of its height.
LOW = {"width": 1024, "height": 640}


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


@pytest.mark.parametrize("screen", [DESKTOP, LOW])
def test_the_logo_stays_on_the_wall_above_the_words(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", screen) as page:
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(logo(page)).to_have_count(1)
        expect(ledge(page).get_by_role("img", name="Artwall")).to_have_count(0)
        painted = _box(logo(page))
        assert (painted["x"], painted["y"]) == (64, 46)

        for step in (
            "language",
            "folders",
            "frame",
            "model",
            "sources",
            "lists",
            "ready",
        ):
            go_to(page, step)
            heading(page).wait_for()
            question = _box(heading(page))
            assert question["y"] >= painted["y"] + painted["height"] + 24
            assert _box(logo(page)) == painted


def test_a_phone_has_the_logo_on_the_ledge_of_the_first_step(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", PHONE) as page:
        go_to(page, "language")
        expect(ledge(page).get_by_role("img", name="Artwall")).to_be_visible()
        expect(logo(page)).to_have_count(1)

        press(page, "Next")

        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(logo(page)).to_have_count(0)


@pytest.mark.parametrize("address", ["/setup/folders", "/curator"])
@pytest.mark.parametrize("width", [1920, 1616])
def test_the_logo_is_in_the_corner_beside_the_cards(
    browser: Browser, art_root: Path, tmp_path: Path, address: str, width: int
) -> None:
    with running_server(art_root, tmp_path / "data") as base_url:
        screen = {"width": width, "height": 900}
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.goto(address, wait_until="domcontentloaded")
        expect(logo(page)).to_have_count(1)
        painted = _box(logo(page))
        assert (painted["x"], painted["y"]) == (64, 46)
        for card in page.locator(".label-card").all():
            assert _box(card)["x"] > painted["x"] + painted["width"]


@pytest.mark.parametrize("address", ["/setup/folders", "/curator"])
@pytest.mark.parametrize(
    "screen", [DESKTOP, LOW, TABLET, {"width": 640, "height": 800}]
)
def test_the_logo_is_on_the_ledge_before_the_way_back(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    address: str,
    screen: dict[str, int],
) -> None:
    """The cards leave the corner no room."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.goto(address, wait_until="domcontentloaded")
        expect(logo(page)).to_have_count(1)
        on_ledge = _box(page.locator(".wall-ledge").get_by_role("img", name="Artwall"))
        back = _box(page.get_by_role("link", name="Back to the wall"))
        assert on_ledge["x"] + on_ledge["width"] + 10 <= back["x"]


@pytest.mark.parametrize("address", ["/setup", "/curator"])
def test_a_phone_keeps_the_ledge_for_the_way_back(
    browser: Browser, art_root: Path, tmp_path: Path, address: str
) -> None:
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=PHONE)
        page.goto(address, wait_until="domcontentloaded")
        page.get_by_role("link", name="Back to the wall").wait_for()
        expect(logo(page)).to_have_count(0)


@pytest.mark.parametrize("address", ["/setup/folders", "/curator"])
@pytest.mark.parametrize(
    ("width", "scrolled"), [(1920, False), (1440, True), (1024, True), (820, True)]
)
def test_the_logo_stays_in_place_when_another_page_opens(
    browser: Browser, tmp_path: Path, address: str, width: int, scrolled: bool
) -> None:
    """The corner and the ledge have one place for it each, on every page."""
    screen = {"width": width, "height": 1000}
    with open_folders(browser, tmp_path, {"By Style": 60}, screen) as page:
        on_wall = painted_logo(page)
        if scrolled:
            page.keyboard.press("PageDown")
            on_wall = ledge_logo(page).get_by_role("img", name="Artwall")
        expect(on_wall).to_be_visible()
        before = _box(on_wall)
        page.goto(address, wait_until="domcontentloaded")
        expect(logo(page)).to_have_count(1)
        assert _box(logo(page)) == pytest.approx(before, abs=0.5)
