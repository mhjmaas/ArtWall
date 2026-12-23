"""Browser coverage for the contact address that some sources receive."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.setup import way_up
from pages.sources import entry, open_source, opened_sources, receivers
from support.folder_walls import DESKTOP, PHONE
from support.waiting import released, wait_until

CONTACT = "Your contact address"


def stored(page: Page) -> str | None:
    """Return the address that the server has."""
    address: str | None = page.request.get("/api/lookup/contact").json()["address"]
    return address


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_contact_address_is_checked_and_saved(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        open_source(page, CONTACT)
        expect(receivers(page)).to_have_text(
            "Wikidata, Art Institute of Chicago and Wikipedia."
        )
        contact = page.get_by_label("Email address, if you like")
        contact.fill("art lover")
        contact.press("Enter")
        expect(contact).to_have_attribute("aria-invalid", "true")
        expect(
            page.get_by_text("Enter an email address, such as you@example.org.")
        ).to_be_visible()
        contact.fill("art.lover@example.org")
        contact.press("Tab")
        expect(contact).to_have_attribute("aria-invalid", "false")
        expect(page.get_by_text("Contact address saved.")).to_be_visible()
        assert stored(page) == "art.lover@example.org"
        way_up(page, "All sources").click()
        expect(entry(page, CONTACT)).to_contain_text("art.lover@example.org")

        page.go_forward()
        page.reload()
        expect(contact).to_have_value("art.lover@example.org")
        contact.fill("")
        contact.press("Enter")
        expect(page.get_by_text("Contact address removed.")).to_be_visible()
        assert stored(page) is None


def test_contact_address_typed_before_the_stored_one_arrives_stays(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        open_source(page, CONTACT)
        held: list[Route] = []
        page.route("**/api/lookup/contact", held.append, times=1)
        page.reload()
        contact = page.get_by_label("Email address, if you like")
        contact.fill("art.lover@example.org")
        wait_until(page, lambda: bool(held), "the request for the stored address")
        released(page, held[0])
        expect(contact).to_have_value("art.lover@example.org")
        contact.press("Enter")
        expect(page.get_by_text("Contact address saved.")).to_be_visible()
