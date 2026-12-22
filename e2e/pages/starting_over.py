"""Browser test helpers for starting over in Artwall setup."""

from __future__ import annotations

from playwright.sync_api import Frame, Locator, Page

from pages.curator_model import setup_choice

SETTINGS_TOO = "Also remove settings and keys"


def open_start_over(page: Page) -> None:
    """Open the part of Artwall setup where it is asked for."""
    setup_choice(page, "Start over").click()
    page.get_by_role("heading", name="What goes").wait_for()


def ask_to_start_over(page: Page | Frame) -> Locator:
    """Press the button of the panel, and return the question that it asks."""
    page.get_by_role("region", name="Start over").get_by_role(
        "button", name="Start over"
    ).click()
    return page.get_by_role("alertdialog")
