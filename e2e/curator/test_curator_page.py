"""Browser coverage for the Curator's page without a model."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.curator_model import PANEL, field, setup_choice
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_without_a_model_the_curator_offers_to_connect_one(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Everything else works without it. The way back leads to the wall."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        menu = open_menu(page)
        expect(menu.get_by_text("No model connected yet")).to_be_visible()
        menu.get_by_role("link", name="Open the Curator").click()

        expect(page).to_have_url(f"{base_url}/curator")
        expect(
            page.get_by_role("heading", name="The Curator has no model yet")
        ).to_be_visible()
        expect(
            page.get_by_text("Everything else in Artwall works without it.")
        ).to_be_visible()
        page.get_by_role("button", name="Connect a model").click()

        expect(setup_choice(page, PANEL)).to_have_attribute("aria-current", "page")
        expect(field(page, "Address")).to_be_visible()
        page.get_by_role("link", name="Back to the wall").click()
        expect(page).to_have_url(f"{base_url}/")
        wait_for_artwork(page)


def test_the_curator_page_has_an_address_of_its_own(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/curator", wait_until="domcontentloaded")
        expect(
            page.get_by_role("heading", name="The Curator has no model yet")
        ).to_be_visible()
        page.keyboard.press("Escape")
        expect(page).to_have_url(f"{base_url}/")
