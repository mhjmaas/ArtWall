"""Browser coverage for how the menu comes and goes."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import menu, menu_button, menu_panel, open_menu
from support.folder_walls import DESKTOP, LANDSCAPE_PHONE, PHONE, TABLET
from support.server import running_server
from support.waiting import next_frames, wait_until

# So long that a test can look at the menu while it moves.
SLOWLY = ":root { --duration-menu-open: 40s; --duration-menu-close: 40s; }"
# Where the menu at rest grows from.
ORIGIN = """(menu) => {
    const at = menu.getBoundingClientRect();
    const [x, y] = getComputedStyle(menu).transformOrigin.split(' ').map(parseFloat);
    return [at.x + x, at.y + y];
}"""


@contextmanager
def moving_wall(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    screen: dict[str, int] = DESKTOP,
    motion: str = "no-preference",
) -> Iterator[Page]:
    """Open the wall for a user who has nothing against movement."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=screen, reduced_motion=motion
        )
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        yield page


def movements(page: Page) -> int:
    """Return how many movements of the menu are under way."""
    count: int = menu_panel(page).evaluate("panel => panel.getAnimations().length")
    return count


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE, LANDSCAPE_PHONE])
def test_the_menu_grows_out_of_its_button(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with moving_wall(browser, art_root, tmp_path, screen) as page:
        page.add_style_tag(content=SLOWLY)
        open_menu(page)
        assert movements(page) == 3
        scale = float(menu(page).evaluate("menu => getComputedStyle(menu).scale"))
        assert 0.9 <= scale < 1

        menu(page).evaluate(
            "menu => menu.getAnimations().forEach((movement) => movement.finish())"
        )
        button = menu_button(page).bounding_box()
        assert button is not None
        middle = [
            button["x"] + button["width"] / 2,
            button["y"] + button["height"] / 2,
        ]
        assert menu(page).evaluate(ORIGIN) == pytest.approx(middle, abs=1)


def test_a_menu_that_goes_is_not_in_the_way(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It is closed at once for the user: what is under it can be pressed, and its
    button opens it again."""
    with moving_wall(browser, art_root, tmp_path) as page:
        open_menu(page)
        wait_until(page, lambda: movements(page) == 0, "a menu at rest")
        page.add_style_tag(content=SLOWLY)
        page.keyboard.press("Escape")

        panel = menu_panel(page)
        expect(panel).to_have_attribute("inert", "")
        expect(menu_button(page)).to_have_attribute("aria-expanded", "false")
        expect(menu_button(page)).to_be_focused()
        assert movements(page) == 3
        box = panel.bounding_box()
        assert box is not None
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        covers = "(menu, [x, y]) => menu.contains(document.elementFromPoint(x, y))"
        assert not panel.evaluate(covers, [x, y])

        menu_button(page).click()
        expect(menu_button(page)).to_have_attribute("aria-expanded", "true")
        expect(panel).not_to_have_attribute("inert", "")
        expect(panel).to_be_focused()

        page.keyboard.press("Escape")
        artwork_link(page, "Sunset One").click()
        page.get_by_role("heading", level=1, name="Sunset One").wait_for()
        expect(panel).to_have_count(0)


@pytest.mark.parametrize("way", ["Escape", "button", "outside", "keyboard"])
def test_every_way_of_closing_ends_without_the_menu(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    with moving_wall(browser, art_root, tmp_path) as page:
        open_menu(page)
        if way == "Escape":
            page.keyboard.press("Escape")
        elif way == "button":
            menu_button(page).click()
        elif way == "outside":
            page.mouse.click(5, 5)
        else:
            menu(page).get_by_role("link", name="Settings").focus()
            page.keyboard.press("Tab")
        expect(menu_panel(page)).to_have_count(0)


def test_with_reduced_motion_the_menu_is_there_and_gone_at_once(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with moving_wall(browser, art_root, tmp_path, motion="reduce") as page:
        open_menu(page)
        assert movements(page) == 0
        page.keyboard.press("Escape")
        next_frames(page)
        assert menu_panel(page).count() == 0
