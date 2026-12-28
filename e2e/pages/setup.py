"""Browser test helpers for Settings and its folders."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Frame, Locator, Page, expect

from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.folder_walls import DESKTOP
from support.server import running_server


@contextmanager
def opened_setup(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open Settings of a fresh server from the menu of the wall."""
    with running_server(art_root, data_dir) as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page).get_by_role("link", name="Settings").click()
        open_part(page, "Folders")
        folder_row(page, "Albums").wait_for()
        yield page


def parts_menu(page: Page | Frame) -> Locator:
    """Return the menu with the parts of Settings."""
    return page.get_by_role("navigation", name="Settings")


def part_button(page: Page | Frame, name: str) -> Locator:
    """Return the button of a part of Settings in the menu."""
    return parts_menu(page).get_by_role("button", name=name)


def way_up(page: Page | Frame, name: str) -> Locator:
    """Return the button at the top of the card, by what is a level up."""
    return page.locator(".setup-up").and_(page.get_by_role("button", name=name))


def open_part(page: Page | Frame, name: str) -> None:
    """Open a part of Settings. Where the menu is not beside it, that comes first."""
    title(page).or_(parts_menu(page)).first.wait_for()
    if not parts_menu(page).is_visible():
        page.get_by_role("button", name="Settings", exact=True).click()
    part_button(page, name).click()
    title(page).wait_for()


def part_card(page: Page | Frame) -> Locator:
    """Return the card with the part or the level that is open."""
    return page.locator(".setup-card")


def words(card: Locator) -> Locator:
    """Return what moves in a card when something else opens in it."""
    return card.locator(".setup-words")


def note_of_part(page: Page, part: str) -> Locator:
    """Return the note under the name of a part in the menu, by the ID of the part."""
    return page.locator(f'[data-part="{part}"] .setup-pick-words > span')


def words_on_ledge(page: Page) -> Locator:
    """Return what the ledge says beside the way out."""
    return page.locator(".setup-page .edit-count")


def the_way_up(page: Page) -> Locator:
    """Return the button at the top of the card, in any language."""
    return page.locator(".setup-up")


def title_line(page: Page) -> Locator:
    """Return the title with what stands beside it, such as a switch."""
    return part_card(page).locator(".setup-title")


def wait_until_foot_is_still(page: Page) -> None:
    """Wait until the card is drawn as high as it is."""
    page.wait_for_function(
        """() => {
            const card = document.querySelector('.setup-card');
            return card && getComputedStyle(card, '::before').bottom === '0px';
        }"""
    )


def cards_line(page: Page) -> dict[str, dict[str, float]]:
    """Return where the menu and the card are on the page, and the ledge in the
    window."""
    scrolled = page.evaluate("scrollY")
    found = {}
    for name, part, down in (
        ("menu", parts_menu(page), scrolled),
        ("card", part_card(page), scrolled),
        ("ledge", page.locator(".ledge"), 0),
    ):
        box = part.bounding_box()
        assert box, name
        found[name] = {
            "top": box["y"] + down,
            "bottom": box["y"] + box["height"] + down,
        }
    return found


def title(page: Page | Frame) -> Locator:
    """Return the title of the part or the level that is open."""
    return part_card(page).locator(".setup-title").get_by_role("heading")


def folder_row(page: Page, name: str) -> Locator:
    """Return the row of a folder in the list, by the name it shows."""
    return page.get_by_role("listitem").filter(has=page.get_by_text(name, exact=True))


def holds(page: Page, name: str) -> Locator:
    """Return the choice of what a folder holds."""
    return page.get_by_role("group", name=f"What {name} holds")


def mark(page: Page, name: str, kind: str) -> None:
    """Press one of the choices of what a folder holds."""
    holds(page, name).get_by_role("button").filter(has_text=kind).click()


def summary(page: Page) -> Locator:
    """Return the words that count the works of each kind."""
    return page.locator(".folders-summary")


def open_folder(page: Page, name: str) -> None:
    """Show the folders in a folder."""
    page.get_by_role("button", name=f"Show folders in {name}").click()
