"""Suggesting names in the form by what they are called in another language."""

from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, expect

from pages.detail import edit_button, opened_artwork
from pages.edit_form import box, button
from pages.language import speak


def options(page: Page) -> Locator:
    return page.get_by_role("listbox", name="Suggesties").get_by_role("option")


def expect_options(page: Page, *names: tuple[str, str | None]) -> None:
    """Expect these suggestions, each with the name that stands below it."""
    expect(options(page)).to_have_count(len(names))
    for number, (name, below) in enumerate(names):
        option = options(page).nth(number)
        expect(option).to_have_accessible_name(f"{name} {below}" if below else name)
        expect(option.locator(".line-below")).to_have_text([below] if below else [])


def test_a_name_in_another_language_finds_what_it_is_called_now(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Artwall is in Dutch, and the user types English words."""
    sidecar = art_root / "Albums" / "Dawn.json"
    told = {"tags": ["harbour master"], "language": "en"}
    sidecar.write_text(json.dumps(told), encoding="utf-8")
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        speak(page, "nl")
        edit_button(page).click()

        tags = box(page, "Tags")
        tags.fill("harb")
        # First what has the words on the screen. Nobody has a tag with just these.
        expect_options(
            page,
            ("harbour master", None),
            ("haven", "harbour"),
            ("Tag “harb” toevoegen", None),
        )
        expect(options(page).locator(".line-below")).to_have_attribute("lang", "en")

        # This is the tag, so there is no other to add, and Enter takes it.
        tags.fill("Harbour")
        expect_options(page, ("harbour master", None), ("haven", "harbour"))
        tags.press("Enter")
        expect(button(page, "Tag haven weghalen")).to_be_visible()
        expect(tags).to_have_value("")

        style = box(page, "Stijl")
        style.fill("Baroque")
        expect_options(page, ("Barok", "Baroque"))
        style.press("ArrowDown")
        style.press("Enter")
        expect(style).to_have_value("Barok")
