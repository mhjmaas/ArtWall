"""Browser coverage for the fields of the metadata sources that are saved by leaving
them: what is on its way when the user goes, and what was not accepted."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Request, Route, expect

from pages.card_foot import page_ledge
from pages.edit_form import button, question, text
from pages.setup import open_part, part_button, title, way_up
from pages.sources import (
    LIMITS,
    OVERVIEW,
    WIKIDATA,
    add_source,
    fold,
    open_source,
    opened_sources,
    problems,
    stored_source,
    switch,
)
from pages.web_search import store_web_key, web_settings, web_switch
from support.fake_source import Museum
from support.fake_tavily import Tavily
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server
from support.waiting import released, wait_until

PER_MINUTE = "Requests per minute"
MET = "**/api/sources/the-met"
REFUSED = "Enter a number from 1 to 6,000."
CONTACT = "Email address, if you like"
WAYS: dict[str, Callable[[Page], object]] = {
    "up": lambda page: way_up(page, "All sources").click(),
    "ledge": lambda page: page.get_by_role("link", name="Back to the wall").click(),
    "part": lambda page: part_button(page, "Curator’s log").click(),
    "escape": lambda page: page.keyboard.press("Escape"),
    "back": lambda page: page.evaluate("history.back()"),
}


def open_limits(page: Page, name: str = "The Met") -> None:
    """Open a source with how often Artwall asks it."""
    open_source(page, name)
    fold(page, LIMITS).click()


def expect_left(page: Page, way: str) -> None:
    """Check that this way out led where it goes."""
    if way == "ledge":
        expect(page.locator("#wall")).to_be_visible()
    else:
        heading = "Curator’s log" if way == "part" else OVERVIEW
        expect(title(page)).to_have_text(heading)


@pytest.mark.parametrize("way", WAYS)
def test_a_refused_limit_keeps_the_user_and_is_then_asked_about(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    """Also when the way out is what the field is left for."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_limits(page)
        limit = text(page, PER_MINUTE)
        limit.fill("0")
        WAYS[way](page)
        expect(problems(page)).to_have_text(REFUSED)
        expect(limit).to_be_focused()
        expect(limit).to_have_value("0")
        expect(title(page)).to_have_text("The Met")
        expect(question(page)).to_have_count(0)

        # Seen by now, so it only has to be known that it goes.
        WAYS[way](page)
        expect(question(page)).to_contain_text("1 unsaved change")
        button(page, "Keep editing").click()
        expect(limit).to_have_value("0")
        WAYS[way](page)
        button(page, "Discard").click()
        expect_left(page, way)
        assert stored_source(page, "The Met")["per_minute"] == 4800


@pytest.mark.parametrize("way", WAYS)
def test_a_good_limit_is_stored_before_the_user_goes(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    """One that takes long says so, and does not ask."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_limits(page)
        held: list[Route] = []
        page.route(MET, held.append, times=1)
        text(page, PER_MINUTE).fill("120")
        WAYS[way](page)
        wait_until(page, lambda: bool(held), "the request for the limit")
        expect(page_ledge(page)).to_contain_text("Saving…")
        expect(title(page)).to_have_text("The Met")
        expect(question(page)).to_have_count(0)
        busy = {
            "up": way_up(page, "All sources"),
            "part": part_button(page, "Curator’s log"),
        }
        if way in busy:
            expect(busy[way]).to_have_attribute("aria-busy", "true")
        held[0].continue_()
        expect_left(page, way)
        assert stored_source(page, "The Met")["per_minute"] == 120


def test_whoever_does_not_want_to_wait_is_asked(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """And an answer that comes later leads nowhere."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_limits(page)
        held: list[Route] = []
        page.route(MET, held.append, times=1)
        text(page, PER_MINUTE).fill("120")
        way_up(page, "All sources").click()
        expect(page_ledge(page)).to_contain_text("Saving…")
        way_up(page, "All sources").click()
        expect(question(page)).to_be_visible()
        button(page, "Keep editing").click()
        released(page, held[0])
        expect(title(page)).to_have_text("The Met")
        expect(text(page, PER_MINUTE)).to_have_value("120")
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)


def test_a_contact_address_that_fails_stays_and_can_be_left_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(browser, art_root, tmp_path, PHONE) as page:
        open_source(page, "Your contact address")
        page.route("**/api/lookup/contact", lambda route: route.abort())
        contact = page.get_by_label(CONTACT)
        contact.fill("me@example.org")
        way_up(page, "All sources").click()
        expect(problems(page)).to_contain_text("This could not be saved.")
        expect(contact).to_be_focused()
        expect(contact).to_have_value("me@example.org")

        page.unroute("**/api/lookup/contact")
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)
        expect(question(page)).to_have_count(0)
        stored = page.request.get("/api/lookup/contact").json()
        assert stored == {"address": "me@example.org"}


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_a_refused_limit_is_never_folded_away(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Folding leaves the field, and the answer comes after that."""
    with opened_sources(browser, art_root, tmp_path, screen) as page:
        open_limits(page)
        text(page, PER_MINUTE).fill("0")
        fold(page, LIMITS).click()
        expect(problems(page)).to_have_text(REFUSED)
        expect(problems(page)).to_be_visible()
        fold(page, LIMITS).click()
        expect(fold(page, LIMITS)).to_have_attribute("aria-expanded", "true")
        text(page, PER_MINUTE).fill("4800")
        expect(problems(page)).to_have_count(0)
        expect(text(page, PER_MINUTE)).to_be_visible()


def test_the_last_choice_wins_over_one_that_is_still_saved(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also when it is what was stored before both."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_limits(page)
        limit = text(page, PER_MINUTE)
        held: list[Route] = []
        page.route(MET, held.append, times=1)
        limit.fill("30")
        button(page, "Restore the defaults").click()
        wait_until(page, lambda: bool(held), "the request for the limit")
        with page.expect_response(MET) as restored, page.expect_response(MET):
            released(page, held[0])
        assert restored.value.ok
        wait_until(
            page,
            lambda: stored_source(page, "The Met")["per_minute"] == 4800,
            "the default to be stored",
        )
        expect(limit).to_have_value("4800")

        at_once = page.get_by_role("combobox", name="At the same time")
        held.clear()
        page.route(MET, held.append, times=1)
        at_once.select_option("2")
        at_once.select_option("1")
        wait_until(page, lambda: bool(held), "the request for the first choice")
        released(page, held[0])
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)
        assert stored_source(page, "The Met")["at_once"] == 1

        open_source(page, "Your contact address")
        contact = page.get_by_label(CONTACT)
        contact.fill("me@example.org")
        contact.press("Enter")
        expect(page_ledge(page)).to_contain_text("Contact address saved.")
        held.clear()
        page.route("**/api/lookup/contact", held.append, times=1)
        contact.fill("")
        contact.press("Enter")
        contact.fill("me@example.org")
        contact.press("Enter")
        wait_until(page, lambda: bool(held), "the request to remove it")
        released(page, held[0])
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)
        stored = page.request.get("/api/lookup/contact").json()
        assert stored == {"address": "me@example.org"}


def test_the_name_of_a_header_settles_the_problem_of_its_value(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        add_source(page, museum)
        open_limits(page, "Museum")
        value = text(page, "Its value")
        value.fill("x")
        value.press("Enter")
        expect(problems(page)).to_have_text("Enter the name of the header too.")
        name = text(page, "Extra header, if it asks for one")
        name.fill("From")
        with page.expect_response("**/api/sources/*"):
            name.press("Enter")
        expect(problems(page)).to_have_count(0)
        expect(value).to_have_attribute("aria-invalid", "false")
        way_up(page, "All sources").click()
        expect(title(page)).to_have_text(OVERVIEW)
        museum_now = stored_source(page, "Museum")
        assert (museum_now["header_name"], museum_now["header_value"]) == ("From", "x")


def test_the_switch_of_web_search_waits_for_its_limits(
    browser: Browser, art_root: Path, tmp_path: Path, tavily: Tavily
) -> None:
    """Each answer has all of the settings, so a late one would undo the other."""
    with running_server(art_root, tmp_path / "data", tavily=tavily.base) as url:
        page = browser.new_page(base_url=url)
        store_web_key(page)
        page.goto("/sources/web-search", wait_until="domcontentloaded")
        held: list[tuple[Route, object]] = []

        def answer_later(route: Route) -> None:
            held.append((route, route.fetch()))

        page.route("**/api/web-search/limits", answer_later)
        per_work = text(page, "Searches for one work")
        per_work.fill("5")
        per_work.press("Enter")
        wait_until(page, lambda: bool(held), "the answer about the limits")
        sent: list[str] = []

        def note(request: Request) -> None:
            # The next random work may load its thumbnail meanwhile.
            if "/api/web-search" in request.url:
                sent.append(request.url)

        page.on("request", note)
        web_switch(page).click()
        # Long enough for a request to have started, to show that none does.
        page.wait_for_timeout(200)
        assert sent == []
        route, answer = held[0]
        with page.expect_response("**/api/web-search/enabled"):
            route.fulfill(response=answer)  # type: ignore[arg-type]
        expect(web_switch(page)).not_to_be_checked()
        expect(per_work).to_have_value("5")
        stored = web_settings(page)
        assert (stored["enabled"], stored["per_work"]) == (False, 5)


def test_changes_by_hand_are_asked_about_once_the_limit_is_stored(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The limit does not wait for the answer."""
    with opened_sources(browser, art_root, tmp_path) as page:
        open_limits(page)
        fold(page, "How Artwall reads it").click()
        text(page, "Name").fill("Typed")
        text(page, PER_MINUTE).fill("90")
        page.keyboard.press("Escape")
        expect(question(page)).to_contain_text("1 unsaved change")
        assert stored_source(page, "The Met")["per_minute"] == 90
        button(page, "Discard").click()
        expect(title(page)).to_have_text(OVERVIEW)
        open_part(page, "Metadata sources")
        expect(switch(page, WIKIDATA)).to_be_checked()
