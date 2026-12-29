"""The Curator's notes on an artwork's label."""

from __future__ import annotations

from pages.curator_notes import (
    FOUND_IT,
    MATCH,
    NO_MATCH,
    curate_again,
    folds,
    notes,
    open_notes,
)
from pages.detail import label_of
from walk.place import Place, Visit
from walk.screens.artwork import OF_A_WORK, OF_THE_BEDROOM, to_artwork
from walk.screens.curator import OF_THE_MODEL, connected
from walk.stages import stage

NOTES = Place(
    "notes",
    stage,
    names=(
        *OF_THE_MODEL,
        *OF_A_WORK,
        *OF_THE_BEDROOM,
        # What the Curator wrote, which nobody translates yet.
        FOUND_IT,
        str(MATCH[-1][0][1]["description"]),
        str(NO_MATCH[-1][0][1]["notes"]),
        str(NO_MATCH[-1][0][1]["why_no_style"]),
        "The Blue Room",
        "Another room",
        "Other colours",
    ),
)


@NOTES.screen
def notes_before(visit: Visit) -> None:
    connected(visit)
    open_notes(to_artwork(visit))


@NOTES.screen
def notes_of_other_pictures(visit: Visit) -> None:
    connected(visit)
    open_notes(to_artwork(visit, "Victory"))


def _curated(visit: Visit, title: str, told: str) -> None:
    connected(visit)
    page = to_artwork(visit, title)
    open_notes(page)
    curate_again(page)
    label_of(page).get_by_text(told).first.wait_for()
    for more in folds(page).all():
        more.click()


@NOTES.screen
def notes_of_a_match(visit: Visit) -> None:
    visit.stage.model.script = MATCH
    _curated(visit, "Sunset", FOUND_IT)


@NOTES.screen
def notes_without_a_match(visit: Visit) -> None:
    visit.stage.model.script = NO_MATCH
    _curated(visit, "Poppies", "It considered")


@NOTES.screen
def notes_after_giving_up(visit: Visit) -> None:
    visit.stage.model.script = [[("save_details", {"verdict": "maybe"})]] * 5
    _curated(visit, "Saint-Tropez", "three times")


@NOTES.screen
def being_curated(visit: Visit) -> None:
    visit.stage.model.script, visit.stage.model.hold_before = MATCH, 1
    connected(visit)
    page = to_artwork(visit)
    open_notes(page)
    curate_again(page)
    notes(page).get_by_text("The Curator is looking at this work").wait_for()
