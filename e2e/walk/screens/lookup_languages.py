"""Looking a work up whose texts are in both languages, with what is only there in the
other one."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page

from artwall.core.addresses import to_address
from pages.detail import edit_button
from pages.edit_form import any_form, button, open_form, stored
from pages.language import language_of
from pages.lookup_panel import fill_box, outcome, result_rows, use_sources
from walk.place import Place, Stage, Visit
from walk.screens.artwork import OF_THE_BEDROOM, to_artwork
from walk.stages import WORKS, stage

LILIES, LILIES_IN_DUTCH = "Water Lilies", "Waterlelies"
MUSEUMS = {
    "Art Institute of Chicago": "/search",
    "Cleveland Museum of Art": "/search",
    "The Met": "/search",
}


@contextmanager
def _in_english(tmp_path: Path) -> Iterator[Stage]:
    work = {"title": LILIES, "artist": "Claude Monet", "language": "en"}
    with stage(tmp_path, {**WORKS, "Coast/Lilies": work}) as opened:
        yield opened


LOOKUP_LANGUAGES = Place(
    "lookup-languages",
    _in_english,
    names=(
        LILIES,
        *OF_THE_BEDROOM,
        *MUSEUMS,
        # It is cut off beside the language, as any long origin is.
        "Van het Art Institute of Chicago",
    ),
)


LOOK_UP = {"en": "Look it up", "nl": "Opzoeken"}
USE_TITLE = {"en": "Use this title", "nl": "Deze titel gebruiken"}


def _look_up(visit: Visit, then: Callable[[Page], object]) -> None:
    """Look up a work with a title in both languages, in a form that was opened in the
    language of the page. After a switch it is opened anew."""
    use_sources(visit.page, visit.stage.museum, **MUSEUMS)
    page = to_artwork(visit, LILIES)
    address = f"/api/art/{to_address(stored(page)['id'])}"
    in_dutch = {"title": LILIES_IN_DUTCH, "language": "nl"}
    assert page.request.patch(address, data=in_dutch).ok

    def look_up() -> None:
        button(page, LOOK_UP[language_of(page)]).click()
        result_rows(page).nth(2).wait_for()
        then(page)

    def again() -> None:
        # Or it asks whether to go on with the edits.
        page.evaluate("localStorage.clear()")
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        edit_button(page).click()
        any_form(page).wait_for()
        look_up()

    open_form(page)
    look_up()
    visit.again = again


def _pick(page: Page) -> None:
    result_rows(page).first.get_by_role("button").click()
    fill_box(page).wait_for()


def _use(page: Page) -> None:
    _pick(page)
    button(page, USE_TITLE[language_of(page)]).click()
    outcome(page).wait_for()


@LOOKUP_LANGUAGES.screen
def searched_with_another_title(visit: Visit) -> None:
    """In Dutch, a line tells that the museums got the English one."""
    _look_up(visit, lambda page: None)


@LOOKUP_LANGUAGES.screen
def found_in_another_language(visit: Visit) -> None:
    """In Dutch, what the museum has says that it is in English."""
    _look_up(visit, _pick)


@LOOKUP_LANGUAGES.screen
def filled_in_in_another_language(visit: Visit) -> None:
    _look_up(visit, _use)


@LOOKUP_LANGUAGES.screen_on_a_phone
def found_in_another_language_on_a_phone(visit: Visit) -> None:
    """The form is not beside the results there, but a step back from them."""
    _look_up(visit, _pick)


@LOOKUP_LANGUAGES.screen_on_a_phone
def filled_in_in_another_language_on_a_phone(visit: Visit) -> None:
    _look_up(visit, _use)
