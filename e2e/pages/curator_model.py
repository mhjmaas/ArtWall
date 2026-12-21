"""Browser test helpers for the Curator's model in Artwall setup, and the Curator."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page

from pages.setup import opened_setup
from support.folder_walls import DESKTOP

PANEL = "Curator’s model"


@contextmanager
def opened_model(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the Curator's model in Artwall setup of a fresh server."""
    with opened_setup(browser, art_root, data_dir, screen) as page:
        setup_choice(page, PANEL).click()
        field(page, "Address").wait_for()
        yield page


def setup_choice(page: Page, name: str) -> Locator:
    """Return the button of a part of Artwall setup, at the side."""
    return page.get_by_role("navigation", name="Artwall setup").get_by_role(
        "button", name=name
    )


def field(page: Page, name: str) -> Locator:
    """Return a field of the model's settings, by its label."""
    return page.get_by_label(name, exact=True)


def connect(page: Page, address: str, model: str) -> None:
    """Fill in the address and the model, which are saved as they are left."""
    field(page, "Address").fill(address)
    field(page, "Model").fill(model)
    field(page, "Model").press("Tab")


def result(page: Page) -> Locator:
    """Return what the test of the model found."""
    return page.get_by_role("status").filter(has=page.get_by_role("list"))


def result_line(page: Page, name: str) -> Locator:
    """Return one line of the test's result."""
    return result(page).get_by_role("listitem").filter(has_text=name)
