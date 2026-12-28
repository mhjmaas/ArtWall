"""Browser test helpers for the first-time setup without any art."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from playwright.sync_api import FilePayload, Page, expect

from pages.adding import add_button, choose, go_on, holds, label, make_folder, picture
from pages.first_setup import heading, press, step_count, summary_row


def choose_first(page: Page, chosen: FilePayload | None = None) -> None:
    """Choose a picture in the step with the folders or the last one."""
    button = page.get_by_role("button", name="Add a picture")
    choose(page, button, chosen or picture(800, 600))
    label(page).wait_for()


def add_first(page: Page, folder: str = "Paintings", kind: str = "Art") -> None:
    """Add a picture to a new folder, from the choice of a file on."""
    choose_first(page)
    go_on(page)
    make_folder(page, folder)
    holds(page, kind).click()
    add_button(page).click()


def path_of(page: Page) -> str:
    return urlsplit(page.url).path


def expect_empty_step(page: Page, count: str = "Step 2 of 7") -> None:
    expect(heading(page)).to_have_text("Your art folder is empty")
    expect(step_count(page)).to_have_text(count)
    assert path_of(page) == "/first-setup"


def cancel(page: Page) -> None:
    page.get_by_role("button", name="Cancel").click()


def to_the_end(page: Page) -> None:
    """Skip every step but the last one."""
    press(page, "Skip for now")
    expect(heading(page)).to_have_text("Do you have a Frame TV?")
    press(page, "Skip for now")
    expect(heading(page)).to_have_text("Who does the work?")
    press(page, "Skip for now")
    press(page, "Next")
    expect(heading(page)).to_have_text("How do you want to sort it?")
    press(page, "Next")


def expect_empty_end(page: Page, text: str) -> None:
    expect(heading(page)).to_have_text("Your wall is ready")
    expect(summary_row(page, "Art")).to_contain_text("No pictures yet")
    expect(page.get_by_text(text)).to_be_visible()
    actions = page.locator(".first-setup-actions").get_by_role("button")
    expect(actions).to_have_text(["Add a picture", "Go to the wall"])
    expect(actions.first).to_have_class(re.compile("button-filled"))
    expect(page.get_by_text("New art? Add it from the wall")).to_have_count(0)
