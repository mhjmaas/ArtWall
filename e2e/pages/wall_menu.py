"""Browser test helpers for the menu at the end of the ledge."""

from __future__ import annotations

from playwright.sync_api import Locator, Page


def menu_button(page: Page) -> Locator:
    """Return the button that opens and closes the menu."""
    return page.get_by_role("button", name="Menu", exact=True)


def menu(page: Page) -> Locator:
    """Return the open menu."""
    return page.get_by_role("dialog", name="Menu", exact=True)


def open_menu(page: Page) -> Locator:
    """Open the menu."""
    menu_button(page).click()
    menu(page).wait_for()
    return menu(page)


def menu_panel(page: Page) -> Locator:
    """Return the menu also while it goes, when it is no dialog any more."""
    return page.locator(".menu-panel")


def curator_link(page: Page) -> Locator:
    """Return the row in the open menu that leads to the Curator's page."""
    return menu(page).get_by_role("link", name="Curator", exact=True)


def curator_part(page: Page) -> Locator:
    """Return all that the open menu has about the Curator, between two lines."""
    link = page.get_by_role("link", name="Curator", exact=True)
    return menu(page).locator(".menu-part").filter(has=link)


def rescan_button(page: Page) -> Locator:
    """Return the button in the open menu that scans the art root again."""
    return menu(page).get_by_role("button", name="Rescan art")


def rescan_from_menu(page: Page) -> None:
    """Scan the art root again, and close the menu."""
    open_menu(page)
    rescan_button(page).click()
    page.keyboard.press("Escape")


def choose_appearance(page: Page, name: str) -> None:
    """Choose Light, Dark, or Auto in the open menu."""
    menu(page).get_by_role("radio", name=name).check()


def group_choice(page: Page, name: str) -> Locator:
    """Return one of the choices of what to group the wall by, in the open menu."""
    groups = menu(page).get_by_role("radiogroup", name="Group the wall by")
    return groups.get_by_role("radio", name=name, exact=True)
