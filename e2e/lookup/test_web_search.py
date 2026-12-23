"""Browser coverage for web search among the metadata sources: both services, what the
form tells about a key or an address, the limits, and trying it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.edit_form import button, count, question, text
from pages.web_search import (
    address_field,
    key_field,
    service,
    store_web_key,
    web_box,
    web_row,
    web_settings,
    web_switch,
)
from support.fake_searxng import SearXNG
from support.fake_tavily import KEY, Tavily, tavily_page
from support.folder_walls import DESKTOP, PHONE
from support.server import NOWHERE, running_server


@contextmanager
def opened(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    screen: dict[str, int] = DESKTOP,
    tavily: str = NOWHERE,
    *,
    with_key: bool = False,
) -> Iterator[Page]:
    """Open the metadata sources of a fresh server."""
    with running_server(art_root, tmp_path / "data", tavily=tavily) as url:
        page = browser.new_page(base_url=url, viewport=screen)
        if with_key:
            store_web_key(page)
        page.goto("/sources", wait_until="domcontentloaded")
        web_row(page).wait_for()
        yield page


def heading(page: Page) -> None:
    expect(page.get_by_role("heading", level=2, name="Web search")).to_be_visible()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_adding_tavily(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    tavily: Tavily,
    screen: dict[str, int],
) -> None:
    with opened(browser, art_root, tmp_path, screen, tavily.base) as page:
        expect(page.get_by_text("When no source has it")).to_be_visible()
        expect(web_row(page)).to_contain_text("Off, only for the Curator")
        expect(web_switch(page)).not_to_be_checked()

        # Without a key, the switch leads to where it goes.
        web_switch(page).click()
        heading(page)
        expect(web_switch(page)).not_to_be_checked()
        expect(service(page, "Tavily")).to_be_checked()
        expect(page.get_by_role("link", name="Get your key")).to_have_attribute(
            "href", "https://app.tavily.com/home"
        )
        expect(web_box(page)).to_contain_text("No key yet")
        expect(
            page.get_by_text(
                "Words such as the artist and the title go to Tavily. Your pictures"
                " never do."
            )
        ).to_be_visible()

        key_field(page).fill(KEY)
        # Without leaving the field.
        expect(web_box(page)).to_contain_text("Your key works")
        expect(web_box(page)).to_contain_text(
            "When no source has a work, the Curator may search 3 times for it, and 900"
            " times a month."
        )
        expect(web_switch(page)).to_be_checked()
        expect(web_row(page)).to_contain_text("Tavily, only for the Curator")
        expect(key_field(page)).to_have_value("")
        expect(key_field(page)).to_have_attribute("placeholder", "A key is stored")
        assert page.evaluate("document.documentElement.scrollWidth") <= screen["width"]
        assert tavily.searches == []

        web_switch(page).click()
        expect(web_row(page)).to_contain_text("Off, only for the Curator")
        button(page, "Remove the stored key").click()
        expect(web_box(page)).to_contain_text("No key yet")
        assert web_settings(page)["has_key"] is False


def test_a_key_that_is_refused_can_be_corrected(
    browser: Browser, art_root: Path, tmp_path: Path, tavily: Tavily
) -> None:
    with opened(browser, art_root, tmp_path, tavily=tavily.base) as page:
        web_row(page).click()
        key_field(page).fill("tvly-wrong")
        key_field(page).press("Enter")
        expect(web_box(page)).to_contain_text("Tavily does not accept this key")
        expect(web_box(page)).to_contain_text("It starts with tvly-.")
        expect(key_field(page)).to_have_value("tvly-wrong")
        expect(key_field(page)).to_have_attribute("aria-invalid", "true")
        expect(web_switch(page)).not_to_be_checked()

        key_field(page).fill(KEY)
        expect(web_box(page)).to_contain_text("Your key works")


def test_a_tavily_that_cannot_be_reached_can_be_tried_again(
    browser: Browser, art_root: Path, tmp_path: Path, tavily: Tavily
) -> None:
    tavily.status = 500
    with opened(browser, art_root, tmp_path, tavily=tavily.base) as page:
        web_row(page).click()
        key_field(page).fill(KEY)
        key_field(page).press("Enter")
        expect(web_box(page)).to_contain_text("The key is not checked yet")
        expect(web_box(page)).to_contain_text("Tavily could not be reached.")
        tavily.status = None
        button(page, "Try again").click()
        expect(web_box(page)).to_contain_text("Your key works")


def test_a_key_that_stopped_working_is_told(
    browser: Browser, art_root: Path, tmp_path: Path, tavily: Tavily
) -> None:
    with opened(browser, art_root, tmp_path, tavily=tavily.base, with_key=True) as page:
        tavily.refuses = True
        web_row(page).click()
        button(page, "Test search").click()
        expect(web_box(page)).to_contain_text("Tavily does not accept this key")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_your_own_searxng(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    searxng: SearXNG,
    screen: dict[str, int],
) -> None:
    searxng.gives_json = False
    with opened(browser, art_root, tmp_path, screen) as page:
        web_row(page).click()
        service(page, "Your own SearXNG").check()
        expect(web_box(page)).to_contain_text("No address yet")
        expect(page.get_by_text("SearXNG is a search engine that you")).to_be_visible()
        expect(
            page.get_by_text("go to the search engines that your SearXNG asks")
        ).to_be_visible()

        address_field(page).fill(searxng.base)
        address_field(page).press("Enter")
        expect(web_box(page)).to_contain_text(
            "SearXNG answers, but not in a form Artwall can read"
        )
        expect(web_box(page)).to_contain_text("Add json under formats")
        expect(web_switch(page)).not_to_be_checked()

        address_field(page).fill(NOWHERE)
        address_field(page).press("Enter")
        expect(web_box(page)).to_contain_text("Nothing answers at this address")

        address_field(page).fill("192.168.1.20:8080")
        address_field(page).press("Enter")
        expect(page.get_by_text("Enter a complete address")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth") <= screen["width"]


def test_a_searxng_that_works_takes_the_place_of_tavily(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    tavily: Tavily,
    searxng: SearXNG,
) -> None:
    with opened(browser, art_root, tmp_path, tavily=tavily.base, with_key=True) as page:
        web_row(page).click()
        service(page, "Your own SearXNG").check()
        # Only looking changes nothing.
        expect(web_row(page)).to_contain_text("Tavily, only for the Curator")
        expect(text(page, "Searches in a month")).to_have_value("")
        expect(text(page, "Searches in a month")).not_to_be_editable()
        assert web_settings(page)["engine"] == "tavily"

        address_field(page).fill(searxng.base)
        address_field(page).press("Enter")
        expect(web_box(page)).to_contain_text("Your SearXNG answers")
        expect(web_row(page)).to_contain_text("Your SearXNG, only for the Curator")
        # Tavily's count is not told while it is not in use, rather than a wrong one.
        service(page, "Tavily").check()
        expect(page.get_by_text("Tavily gives 1,000 a month for free.")).to_be_visible()
        expect(page.get_by_text("used this month")).to_have_count(0)
        service(page, "Your own SearXNG").check()
        expect(text(page, "Searches in a month")).to_be_editable()
        expect(page.get_by_text("Your own SearXNG has no limit.")).to_be_visible()

        page.reload(wait_until="domcontentloaded")
        web_row(page).click()
        expect(address_field(page)).to_have_value(searxng.base)


def test_going_back_to_tavily_does_not_store_the_address(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    tavily: Tavily,
    searxng: SearXNG,
) -> None:
    """The way back leaves the field, which otherwise checks what is in it, and one
    that works would take the place of the key."""
    with opened(browser, art_root, tmp_path, tavily=tavily.base, with_key=True) as page:
        web_row(page).click()
        service(page, "Your own SearXNG").check()
        address_field(page).fill(searxng.base)
        service(page, "Tavily").check()
        expect(web_box(page)).to_contain_text("Your key works")
        # Long enough for a check to have started, to show that none does.
        page.wait_for_timeout(400)
        assert searxng.asked == []
        assert web_settings(page)["has_key"] is True


def test_the_limits_are_saved_and_asked_about(
    browser: Browser, art_root: Path, tmp_path: Path, tavily: Tavily
) -> None:
    with opened(browser, art_root, tmp_path, tavily=tavily.base, with_key=True) as page:
        web_row(page).click()
        expect(page.get_by_text("Your key stays on your Artwall")).to_be_visible()
        per_work, per_month = (
            text(page, name)
            for name in ("Searches for one work", "Searches in a month")
        )
        expect(per_work).to_have_value("3")
        expect(per_month).to_have_value("900")
        expect(
            page.get_by_text("0 used this month, counted by Artwall. It starts again")
        ).to_be_visible()

        per_work.fill("11")
        button(page, "Save web search").click()
        expect(page.get_by_text("Enter a whole number from 1 to 10.")).to_be_visible()
        expect(per_work).to_be_focused()
        per_work.fill("5")
        per_month.fill("")
        expect(count(page)).to_contain_text("2 changes")
        button(page, "Save web search").click()
        expect(count(page)).to_have_text("Web search saved.")
        stored = web_settings(page)
        assert (stored["per_work"], stored["per_month"]) == (5, None)

        # Leaving for another source or the wall asks first.
        per_month.fill("100")
        page.get_by_role("button", name="Wikidata").click()
        question(page).get_by_role("button", name="Keep editing").click()
        expect(per_month).to_have_value("100")
        page.keyboard.press("Escape")
        question(page).get_by_role("button", name="Keep editing").click()
        page.get_by_role("button", name="Wikidata").click()
        question(page).get_by_role("button", name="Discard").click()
        expect(
            page.get_by_role("heading", level=2, name="Wikidata", exact=True)
        ).to_be_visible()
        web_row(page).click()
        expect(per_month).to_have_value("")


def test_trying_it_counts_as_one_search(
    browser: Browser, art_root: Path, tmp_path: Path, tavily: Tavily
) -> None:
    tavily.pages = [tavily_page("https://www.art.salon/1", "Die Welle by Hagemeister")]
    with opened(browser, art_root, tmp_path, tavily=tavily.base) as page:
        web_row(page).click()
        button(page, "Test search").click()
        expect(page.get_by_text("Enter your key first.")).to_be_visible()

        key_field(page).fill(KEY)
        expect(web_box(page)).to_contain_text("Your key works")
        expect(page.get_by_text("A test counts as one search.")).to_be_visible()
        button(page, "Test search").click()
        expect(
            page.get_by_text(
                "It works. First page: Die Welle by Hagemeister, on art.salon."
            )
        ).to_be_visible()
        expect(
            page.get_by_text("1 used this month, counted by Artwall")
        ).to_be_visible()
        assert tavily.words == ["die welle hagemeister"]
