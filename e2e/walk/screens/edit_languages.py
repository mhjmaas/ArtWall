"""The form with details whose texts are in another language than the form, or were
typed before a switch."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, Route

from pages.adding import add, go_on, told_picture
from pages.detail import edit_button
from pages.edit_form import button, open_form, text
from walk.place import Place, Stage, Visit
from walk.screens.artwork import to_artwork
from walk.screens.wall import to_wall
from walk.stages import WORKS, stage

BOATS: dict[str, Any] = {
    "artist": "Vincent van Gogh",
    "year": 1888,
    "title": "Fishing Boats on the Beach at Saintes-Maries",
    "description": "Four boats lie on the beach, and others are at sea.",
    "language": "en",
}
AT_THE_MUSEUM = {
    "type": "source",
    "name": "Art Institute of Chicago",
    "link": "https://www.artic.edu/artworks/1",
}
BY_THE_CURATOR = {"type": "curator", "link": "https://www.wikidata.org/wiki/Q1"}


@contextmanager
def _in_english(tmp_path: Path) -> Iterator[Stage]:
    with stage(tmp_path, {**WORKS, "Coast/Boats": BOATS}) as opened:
        yield opened


EDIT_LANGUAGES = Place(
    "edit-languages",
    _in_english,
    names=(
        BOATS["title"],
        BOATS["description"],
        # These two are cut off beside the title on a phone, as any long origin is.
        AT_THE_MUSEUM["name"],
        "Zo gelaten door de Curator",
        *("Ada Painter", "boats", "Ada Painter - Boats on a beach.jpg"),
    ),
)


def _to_boats(visit: Visit) -> Page:
    return to_artwork(visit, str(BOATS["title"]))


def _nothing() -> None:
    pass


def _again(
    visit: Visit,
    then: Callable[[], object] = _nothing,
    before: Callable[[], object] = _nothing,
) -> None:
    """Open the form anew in the language that the page has then."""

    def open_again() -> None:
        before()
        # Or it asks whether to go on with the edits.
        visit.page.evaluate("localStorage.clear()")
        visit.page.once("dialog", lambda dialog: dialog.accept())
        visit.page.reload(wait_until="domcontentloaded")
        edit_button(visit.page).click()
        visit.page.locator(".edit-form").wait_for()
        then()

    visit.again = open_again


def _changed(page: Page, **texts: dict[str, Any]) -> None:
    """Show the texts of a work with other origins than an edit can give them."""

    def fulfill(route: Route) -> None:
        work = route.fetch().json()
        for part, facts in texts.items():
            work["origins"][part] = facts["origin"]
            work["texts"][part] |= facts.get("texts", {})
        route.fulfill(body=json.dumps(work), content_type="application/json")

    page.route("**/api/art/~*", fulfill)


@EDIT_LANGUAGES.screen
def texts_in_english(visit: Visit) -> None:
    """In Dutch, the title and the description tell that they are in English."""
    texts = {"origin": AT_THE_MUSEUM}
    _changed(visit.page, title=texts, description=texts)
    open_form(_to_boats(visit))
    _again(visit)


@EDIT_LANGUAGES.screen
def texts_that_the_curator_made(visit: Visit) -> None:
    """In the language of the page, each time from the other one."""
    title = {"language": "en", "made_from": "nl", "kept": True}
    description = {**title, "kept": False}
    _changed(
        visit.page,
        title={"origin": BY_THE_CURATOR, "texts": title},
        description={"origin": BY_THE_CURATOR, "texts": description},
    )
    open_form(_to_boats(visit))

    def into_dutch() -> None:
        for facts in (title, description):
            facts |= {"language": "nl", "made_from": "en"}

    _again(visit, before=into_dutch)


@EDIT_LANGUAGES.screen
def emptied_texts(visit: Visit) -> None:
    """In Dutch, the title that comes shows in grey, and a line tells that the English
    description stays."""

    def empty() -> None:
        visit.page.locator(".edit-row-title input").first.fill("")
        visit.page.locator(".edit-form textarea").fill("")

    open_form(_to_boats(visit))
    empty()
    _again(visit, empty)


@EDIT_LANGUAGES.screen
def typed_before_a_switch(visit: Visit) -> None:
    """The form goes on in the language that it was opened in."""
    page = _to_boats(visit)
    open_form(page)
    text(page, "Title").fill("Boats on a beach")
    text(page, "Description").fill("Four boats.")


@EDIT_LANGUAGES.screen
def draft_from_before_a_switch(visit: Visit) -> None:
    """The question names the language in which the changes were made."""
    typed_before_a_switch(visit)
    page = visit.page
    page.wait_for_function("Object.keys(localStorage).some(key => /draft/.test(key))")

    def ask() -> None:
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        edit_button(page).click()
        page.get_by_role("alertdialog").wait_for()

    ask()
    visit.again = ask


@EDIT_LANGUAGES.screen
def picture_begun_before_a_switch(visit: Visit) -> None:
    page = to_wall(visit)
    add(page, told_picture("At sea", "Ada Painter", "boats"))
    go_on(page)
    text(page, "Title").fill("Boats on a beach")
    text(page, "Description").fill("Four boats.")


@EDIT_LANGUAGES.screen
def several_languages_stay(visit: Visit) -> None:
    """A description that is there in more languages than one."""
    page = _to_boats(visit)
    facts = {"language": "en", "others": ["de", "fr"]}
    _changed(page, description={"origin": {"type": "user"}, "texts": facts})
    page.reload(wait_until="domcontentloaded")
    button(page, "Edit").click()

    def empty() -> None:
        page.locator(".edit-form textarea").fill("")

    empty()
    _again(visit, empty)
