"""Browser test helpers for the menu at the end of the ledge."""

from __future__ import annotations

from playwright.sync_api import Locator, Page


def menu_button(page: Page) -> Locator:
    """Return the button that opens and closes the menu."""
    return page.get_by_role("button", name="Wall settings")


def menu(page: Page) -> Locator:
    """Return the open menu."""
    return page.get_by_role("dialog", name="Wall settings")


def open_menu(page: Page) -> Locator:
    """Open the menu."""
    menu_button(page).click()
    menu(page).wait_for()
    return menu(page)


def rescan_from_menu(page: Page) -> None:
    """Scan the art root again, and close the menu."""
    open_menu(page).get_by_role("button", name="Rescan art").click()
    page.keyboard.press("Escape")


def choose_light(page: Page, name: str) -> None:
    """Choose a light in the open menu."""
    menu(page).get_by_role("radio", name=name).check()
