"""Browser test helpers for the form with an artwork's details."""

from __future__ import annotations

from typing import Any

from playwright.sync_api import Locator, Page, expect

# Stands in for an on-screen keyboard: showKeyboard(height) opens one.
KEYBOARD = """
    const viewport = Object.assign(new EventTarget(), {
        height: innerHeight, width: innerWidth, scale: 1, pageTop: 0, offsetTop: 0,
    });
    Object.defineProperty(window, 'visualViewport', { value: viewport });
    window.showKeyboard = (height) => {
        viewport.height = innerHeight - height;
        viewport.dispatchEvent(new Event('resize'));
    };
"""


def button(page: Page, name: str) -> Locator:
    """Return the button with exactly this name."""
    return page.get_by_role("button", name=name, exact=True)


def box(page: Page, name: str) -> Locator:
    """Return a field that suggests names."""
    return page.get_by_role("combobox", name=name, exact=True)


def text(page: Page, name: str) -> Locator:
    """Return a plain field."""
    return page.get_by_role("textbox", name=name, exact=True)


def origins(page: Page) -> Locator:
    """Return the words of every field that tell where its value came from."""
    return page.locator(".edit-origin")


def origin(page: Page, field: str) -> str | None:
    """Return where the form says that a value came from, if it does."""
    shown = page.locator(".edit-field", has_text=field).first
    names = shown.locator(origins(page)).all_inner_texts()
    return names[0].replace("From:", "").strip() if names else None


def origin_of_title(page: Page) -> Locator:
    """Return the words beside the title about where it came from, in any language."""
    return page.locator(".edit-row-title .edit-field").first.locator(origins(page))


def origin_of_description(page: Page) -> Locator:
    """Return the same for the description."""
    described = page.locator(".edit-field", has=page.locator("textarea"))
    return described.locator(origins(page))


def any_form(page: Page) -> Locator:
    """Return the form for details, in any language."""
    return page.locator(".edit-form")


def title_field(page: Page) -> Locator:
    """Return the field of the title, in any language."""
    return page.locator(".edit-row-title input").first


def description_field(page: Page) -> Locator:
    """Return the field of the description, in any language."""
    return any_form(page).locator("textarea")


def told_languages(page: Page) -> Locator:
    """Return what tells a screen reader that it is in another language."""
    return any_form(page).locator("[lang]")


def saved_elsewhere(page: Page) -> Locator:
    """Return what somebody else saved in a field, or what was found for it."""
    return page.locator(".found-value")


def wait_until_draft_is_kept(page: Page) -> None:
    """Wait until the browser keeps the edits for when the page goes away."""
    page.wait_for_function("Object.keys(localStorage).some(key => /draft/.test(key))")


def form(page: Page) -> Locator:
    """Return the form with its heading."""
    return page.get_by_role("region", name="Edit details")


def count(page: Page) -> Locator:
    """Return the words about unsaved changes."""
    return page.locator(".edit-count")


def question(page: Page) -> Locator:
    """Return the question about unsaved changes."""
    return page.get_by_role("alertdialog", name="Leave without saving?")


def open_form(page: Page, name: str = "Edit") -> None:
    """Turn the label into the form."""
    button(page, name).click()
    expect(form(page)).to_be_focused()


def stored(page: Page) -> dict[str, Any]:
    """Return what the catalog has about the artwork that is open."""
    artwork_id = page.evaluate(
        "decodeURIComponent(location.pathname.replace('/artwork/', ''))"
    )
    detail: dict[str, Any] = page.request.get(f"/api/art/{artwork_id}").json()
    return detail


def suggested_names(page: Page) -> list[tuple[str, str | None]]:
    """Return what the open list suggests, in order, each with the name in another
    language that stands below it, if one does."""
    found: list[list[str | None]] = page.get_by_role("option").evaluate_all(
        """(options) => options.map((option) => [
            option.firstChild.textContent,
            option.querySelector(".line-below")?.textContent ?? null,
        ])"""
    )
    return [(name or "", below) for name, below in found]
