"""Having the Curator translate one work, in its notes. The work only has German texts,
so it lacks something in every language of the walk."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page

from artwall.core.addresses import to_address
from pages.curator_notes import (
    notes,
    open_notes,
    translate_button,
    waits_for_translation,
)
from pages.edit_form import stored
from pages.language import language_of, speak
from walk.place import Place, Stage, Visit
from walk.screens.artwork import to_artwork
from walk.screens.curator import OF_THE_MODEL, connected
from walk.stages import WORKS, stage

SHORE = "Boote am Ufer"
DESCRIPTION = "Das ist der Hafen, und die Boote sind auf dem Wasser."


@contextmanager
def _in_german(tmp_path: Path) -> Iterator[Stage]:
    work = {
        "title": SHORE,
        "artist": "August Macke",
        "description": DESCRIPTION,
        "language": "de",
    }
    with stage(tmp_path, {**WORKS, "Coast/Shore": work}) as opened:
        yield opened


TRANSLATING = Place(
    "translating-a-work", _in_german, names=(*OF_THE_MODEL, SHORE, DESCRIPTION)
)


def _to_notes(visit: Visit) -> Page:
    """Open the notes on a work that the user looked at, in an Artwall that was in
    another language before, with a Curator that does not begin."""
    connected(visit)
    page = to_artwork(visit, SHORE)
    assert page.request.post("/api/curator/queue/pause").ok
    address = f"/api/art/{to_address(stored(page)['id'])}"
    assert page.request.patch(address, data={"year": 1913}).ok
    speak(page, "nl")
    speak(page, "en")
    open_notes(page)
    return page


@TRANSLATING.screen
def translation_offered(visit: Visit) -> None:
    translate_button(_to_notes(visit), "en").wait_for()


@TRANSLATING.screen
def translation_not_asked_for(visit: Visit) -> None:
    visit.page.route("**/api/translations/work", lambda route: route.abort())
    page = _to_notes(visit)
    translate_button(page, "en").click()
    notes(page).get_by_text("could not be asked for").wait_for()


@TRANSLATING.screen
def waits_for_its_translation(visit: Visit) -> None:
    page = _to_notes(visit)

    def ask() -> None:
        language = language_of(page)
        translate_button(page, language).click()
        waits_for_translation(page, language).wait_for()

    visit.again = ask
    ask()
