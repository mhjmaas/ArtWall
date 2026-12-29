"""Every part of Settings, but for the Frames and what the Curator has there."""

from __future__ import annotations

from playwright.sync_api import Page

from pages.edit_form import text
from pages.language import language_choice
from pages.lists import name_of, names, question, show, switch
from pages.setup import part_card, parts_menu, summary
from pages.sources import (
    LIMITS,
    READING,
    WIKIDATA,
    about,
    fill_in,
    fold,
    problems,
    report,
    row,
)
from pages.starting_over import SETTINGS_TOO, ask_to_start_over
from pages.web_search import key_field, service, store_web_key, web_box
from pages.wikiart import enter_keys, keys_box, store_keys
from support.fake_source import Answer
from walk.place import Place, Visit
from walk.screens.artwork import OF_THE_BEDROOM
from walk.stages import stage

SETTINGS = Place("settings", stage)
SOURCES = Place(
    "sources",
    stage,
    # And what The Met calls the fields of its answers.
    names=(
        *OF_THE_BEDROOM,
        "title",
        "objectIDs",
        "artistDisplayName",
        "objectBeginDate",
        "primaryImageSmall",
        "objectURL",
        "tags[].term",
    ),
)


def to_settings(visit: Visit, address: str) -> Page:
    """Open a part of Settings at its address."""
    visit.page.goto(address, wait_until="domcontentloaded")
    part_card(visit.page).wait_for()
    return visit.page


@SETTINGS.screen_on_a_phone
def menu(visit: Visit) -> None:
    visit.page.goto("/setup", wait_until="domcontentloaded")
    parts_menu(visit.page).wait_for()


@SETTINGS.screen
def folders(visit: Visit) -> None:
    summary(to_settings(visit, "/setup/folders")).wait_for()


@SETTINGS.screen
def folders_not_loaded(visit: Visit) -> None:
    visit.page.route("**/api/folders*", lambda route: route.fulfill(status=500))
    to_settings(visit, "/setup/folders").get_by_role("alert").wait_for()


def _lists(visit: Visit, name: str) -> Page:
    page = to_settings(visit, "/setup/lists")
    names(page, "Styles").wait_for()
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
    language_choice(to_settings(visit, "/setup/language")).wait_for()


@SETTINGS.screen
def start_over(visit: Visit) -> None:
    to_settings(visit, "/setup/start-over")


@SETTINGS.screen
def asking_to_start_over(visit: Visit) -> None:
    start_over(visit)
    ask_to_start_over(visit.page).wait_for()


@SETTINGS.screen
def asking_to_start_over_with_the_settings(visit: Visit) -> None:
    start_over(visit)
    visit.page.get_by_role("checkbox", name=SETTINGS_TOO).check()
    ask_to_start_over(visit.page).wait_for()


@SOURCES.screen
def overview(visit: Visit) -> None:
    row(to_settings(visit, "/sources"), WIKIDATA).wait_for()


def _source(visit: Visit, name: str) -> Page:
    """Open a source with all of its settings."""
    page = to_settings(visit, f"/sources/{name}")
    about(page).first.wait_for()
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
    text(to_settings(visit, "/sources/new"), "Name").wait_for()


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
    report(visit.page).get_by_text("The Bedroom").wait_for()


@SOURCES.screen
def new_source_that_is_busy(visit: Visit) -> None:
    museum = visit.stage.museum
    working = museum.answers["/search"]
    museum.answers["/search"] = Answer({}, 429, {"Retry-After": "120"})
    try:
        new_source(visit)
        fill_in(visit.page, museum)
        visit.page.get_by_role("button", name="Test source").click()
        report(visit.page).get_by_text("busy").wait_for()
    finally:
        museum.answers["/search"] = working


@SOURCES.screen
def sources_not_loaded(visit: Visit) -> None:
    visit.page.route("**/api/sources", lambda route: route.abort())
    to_settings(visit, "/sources").get_by_role("alert").wait_for()


@SOURCES.screen
def wikiart_keys_refused(visit: Visit) -> None:
    page = _source(visit, "wikiart")
    enter_keys(page, access="wrong")
    keys_box(page).get_by_text("does not accept these keys").wait_for()


@SOURCES.screen
def wikiart_with_keys(visit: Visit) -> None:
    store_keys(visit.page)
    page = _source(visit, "wikiart")
    keys_box(page).get_by_text("Your keys are stored").wait_for()


@SOURCES.screen
def web_search_key_refused(visit: Visit) -> None:
    page = _source(visit, "web-search")
    key_field(page).fill("tvly-wrong")
    key_field(page).press("Enter")
    web_box(page).get_by_text("does not accept this key").wait_for()


@SOURCES.screen
def web_search_with_a_key(visit: Visit) -> None:
    store_web_key(visit.page)
    page = _source(visit, "web-search")
    web_box(page).get_by_text("Your key works").wait_for()
