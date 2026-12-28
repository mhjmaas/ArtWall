"""Browser coverage for adding a style to the lists from the edit form."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page, expect

from pages.detail import label_of, opened_artwork
from pages.edit_form import box, button, form, open_form
from support.waiting import wait_until

CALM: dict[str, Any] = {"reduced_motion": "reduce"}
PHONE: dict[str, Any] = {
    **CALM,
    "viewport": {"width": 390, "height": 844},
    "has_touch": True,
    "is_mobile": True,
}


def styles(page: Page) -> dict[str, int]:
    """Return the styles of the lists, with how many works have each."""
    found = page.request.get("/api/lists").json()["styles"]
    return {one["name"]: one["count"] for one in found}


def test_a_style_that_is_typed_but_not_chosen_is_no_new_style(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_artwork(browser, art_root, tmp_path / "data", **CALM) as page:
        open_form(page)
        box(page, "Style").fill("Tonalism")
        expect(page.get_by_role("option", name="Add style “Tonalism”")).to_be_visible()

        button(page, "Save details").click()

        expect(form(page)).to_contain_text("Choose a style from the list, or none.")
        assert "Tonalism" not in styles(page)


def test_a_new_style_that_is_too_long_says_so_at_its_field(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    long = "x" * 101
    with opened_artwork(browser, art_root, tmp_path / "data", **CALM) as page:
        open_form(page)
        box(page, "Style").fill(long)
        page.get_by_role("option", name=f"Add style “{long}”").click()

        expect(form(page).locator(".edit-problem")).to_have_text(
            "The style could not be added. Use at most 100 characters."
        )
        expect(box(page, "Style")).to_have_value(long)


def test_choosing_to_add_a_style_adds_it_to_the_list(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It is in the list at once, also when the form is not saved."""
    with opened_artwork(browser, art_root, tmp_path / "data", **PHONE) as page:
        open_form(page)
        box(page, "Style").fill("tonalism ")
        page.get_by_role("option", name="Add style “tonalism”").click()

        expect(box(page, "Style")).to_have_value("tonalism")
        expect(form(page).locator(".edit-problem")).to_have_count(0)
        # The field has it before the list does.
        wait_until(page, lambda: styles(page).get("tonalism") == 0, "it in the list")

        button(page, "Save details").click()

        expect(label_of(page)).to_contain_text("tonalism")
        assert styles(page)["tonalism"] == 1
