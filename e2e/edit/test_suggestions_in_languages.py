"""Suggesting names in the form by what they are called in another language."""

from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.detail import edit_button, opened_artwork
from pages.edit_form import box, button, suggested_names
from pages.language import speak
from support.waiting import wait_until

MASTER = [("harbour master", None)]


def expect_suggested(page: Page, *names: tuple[str, str | None]) -> None:
    """Wait for these suggestions, each with the name that stands below it."""
    wait_until(page, lambda: suggested_names(page) == [*names], f"{names}")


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
        expect_suggested(
            page,
            *MASTER,
            ("haven", "harbour"),
            ("Tag “harb” toevoegen", None),
        )
        # A screen reader hears both, each in its own language.
        haven = page.get_by_role("option", name="haven harbour", exact=True)
        expect(haven.get_by_text("harbour", exact=True)).to_have_attribute("lang", "en")

        # This is the tag, so there is no other to add, and Enter takes it.
        tags.fill("Harbour")
        expect_suggested(page, *MASTER, ("haven", "harbour"))
        tags.press("Enter")
        expect(button(page, "Tag haven weghalen")).to_be_visible()
        expect(tags).to_have_value("")

        # The work has it now, so neither name offers to add another one.
        tags.fill("Harbour")
        expect_suggested(page, *MASTER)
        tags.fill("haven")
        expect_suggested(page)
        tags.fill("")

        style = box(page, "Stijl")
        style.fill("Baroque")
        expect_suggested(page, ("Barok", "Baroque"))
        style.press("ArrowDown")
        style.press("Enter")
        expect(style).to_have_value("Barok")
