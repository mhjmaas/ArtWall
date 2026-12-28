"""Every part of Settings, but for the Frames and what the Curator has there."""

from __future__ import annotations

from playwright.sync_api import Page

from pages.lists import name_of, question, show, switch
from pages.setup import parts_menu
from pages.sources import LIMITS, READING, fill_in, fold, problems
from pages.starting_over import ask_to_start_over
from pages.web_search import service
from support.fake_source import Answer
from walk.place import Place, Visit
from walk.screens.artwork import OF_THE_BEDROOM
from walk.stages import stage

SETTINGS = Place("settings", stage)
SOURCES = Place("sources", stage, names=OF_THE_BEDROOM)


def to_settings(visit: Visit, part: str, ready: str = ".setup-card") -> Page:
    """Open a part of Settings at its address, until something in it is there."""
    page = visit.page
    page.goto(part, wait_until="domcontentloaded")
    page.locator(ready).first.wait_for()
    return page


@SETTINGS.screen_on_a_phone
def menu(visit: Visit) -> None:
    visit.page.goto("/setup", wait_until="domcontentloaded")
    parts_menu(visit.page).wait_for()


@SETTINGS.screen
def folders(visit: Visit) -> None:
    to_settings(visit, "/setup/folders", ".folders-summary")


@SETTINGS.screen
def folders_not_loaded(visit: Visit) -> None:
    visit.page.route("**/api/folders*", lambda route: route.fulfill(status=500))
    to_settings(visit, "/setup/folders", "[role=alert]")


def _lists(visit: Visit, name: str) -> Page:
    page = to_settings(visit, "/setup/lists", ".list-names")
    show(page, name)
    return page


@SETTINGS.screen
def styles(visit: Visit) -> None:
    _lists(visit, "Styles")


@SETTINGS.screen
def tags(visit: Visit) -> None:
    page = _lists(visit, "Tags")
    name_of(page, "Tags", "sea").click()
    switch(page).wait_for()


@SETTINGS.screen
def collections(visit: Visit) -> None:
    _lists(visit, "Collections")


@SETTINGS.screen
def removing_a_tag(visit: Visit) -> None:
    tags(visit)
    visit.page.get_by_role("button", name="Remove this tag").click()
    question(visit.page).wait_for()


@SETTINGS.screen
def combining_two_tags(visit: Visit) -> None:
    tags(visit)
    name = visit.page.get_by_role("textbox", name="Name", exact=True)
    name.fill("regattas")
    name.press("Enter")
    question(visit.page).wait_for()


@SETTINGS.screen
def starting_a_list_from_scratch(visit: Visit) -> None:
    page = _lists(visit, "Styles")
    page.get_by_role("button", name="Start from scratch").click()
    question(page).wait_for()


@SETTINGS.screen
def change_not_saved(visit: Visit) -> None:
    page = _lists(visit, "Tags")
    page.route("**/api/lists/tags", lambda route: route.fulfill(status=500))
    adding = page.get_by_role("textbox", name="Add a tag")
    adding.fill("kites")
    adding.press("Enter")
    page.get_by_text("The change could not be saved.").wait_for()


@SETTINGS.screen
def language(visit: Visit) -> None:
    to_settings(visit, "/setup/language", "[role=radiogroup]")


@SETTINGS.screen
def start_over(visit: Visit) -> None:
    to_settings(visit, "/setup/start-over")


@SETTINGS.screen
def asking_to_start_over(visit: Visit) -> None:
    start_over(visit)
    ask_to_start_over(visit.page).wait_for()


@SOURCES.screen
def overview(visit: Visit) -> None:
    to_settings(visit, "/sources", ".source-entries")


def _source(visit: Visit, name: str) -> Page:
    """Open a source with all of its settings."""
    page = to_settings(visit, f"/sources/{name}", ".source-about")
    for name_of_fold in (READING, LIMITS):
        if fold(page, name_of_fold).count():
            fold(page, name_of_fold).click()
    return page


@SOURCES.screen
def wikidata(visit: Visit) -> None:
    _source(visit, "wikidata")


@SOURCES.screen
def rijksmuseum(visit: Visit) -> None:
    _source(visit, "rijksmuseum")


@SOURCES.screen
def the_met(visit: Visit) -> None:
    _source(visit, "the-met")


@SOURCES.screen
def wikipedia(visit: Visit) -> None:
    _source(visit, "wikipedia")


@SOURCES.screen
def wikiart(visit: Visit) -> None:
    _source(visit, "wikiart")


@SOURCES.screen
def web_search_with_tavily(visit: Visit) -> None:
    _source(visit, "web-search")


@SOURCES.screen
def web_search_with_searxng(visit: Visit) -> None:
    page = _source(visit, "web-search")
    service(page, "Your own SearXNG").check(force=True)


@SOURCES.screen
def contact_address(visit: Visit) -> None:
    _source(visit, "contact")


@SOURCES.screen
def new_source(visit: Visit) -> None:
    to_settings(visit, "/sources/new", ".setup-card form")


@SOURCES.screen
def new_source_with_problems(visit: Visit) -> None:
    new_source(visit)
    visit.page.get_by_role("button", name="Add source").click()
    problems(visit.page).first.wait_for()


@SOURCES.screen
def new_source_that_works(visit: Visit) -> None:
    new_source(visit)
    fill_in(visit.page, visit.stage.museum)
    visit.page.get_by_role("button", name="Test source").click()
    visit.page.locator(".source-report").get_by_text("The Bedroom").wait_for()


@SOURCES.screen
def new_source_that_is_busy(visit: Visit) -> None:
    museum = visit.stage.museum
    working = museum.answers["/search"]
    museum.answers["/search"] = Answer({}, 429, {"Retry-After": "120"})
    new_source(visit)
    fill_in(visit.page, museum)
    visit.page.get_by_role("button", name="Test source").click()
    visit.page.locator(".source-report").get_by_text("busy").wait_for()
    museum.answers["/search"] = working


@SOURCES.screen
def sources_not_loaded(visit: Visit) -> None:
    visit.page.route("**/api/sources", lambda route: route.abort())
    to_settings(visit, "/sources", "[role=alert]")
